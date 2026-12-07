"""
Bundle the QGIS colormap export files in ``qgis/`` into one QGIS style XML
file, so that all colormaps can be added to QGIS in one go with
*Settings > Style Manager > Import/Export > Import Item(s)*.

Each file becomes a gradient color ramp of the same name. The color stops are
placed by their data values, as in the QGIS export, so a ramp looks the same
in QGIS as the matching ``cmg.<name>`` colormap in Matplotlib. The ramps are
tagged ``cmglaciology`` in the Style Manager.

Run it again whenever a colormap is added to or changed in ``qgis/``, so that
``qgis/cmglaciology.xml`` stays in step; the tests check this.

Examples
--------
    python scripts/qgis2style.py                     # all of qgis/ -> qgis/cmglaciology.xml
    python scripts/qgis2style.py -o my_ramps.xml     # write elsewhere
    python scripts/qgis2style.py qgis/speed.txt      # selected files only
"""

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

repo_dir = Path(__file__).parent.parent.absolute()
qgis_dir = repo_dir / "qgis"
default_output = qgis_dir / "cmglaciology.xml"
default_tag = "cmglaciology"


def read_qgis_colormap(filename):
    """
    Read a colormap exported from a QGIS raster layer.

    Rows of a QGIS export are ``value,red,green,blue,alpha,label``; the label
    is ignored. Returns the stop positions scaled to ``[0, 1]`` and an
    ``(n, 4)`` integer array of RGBA colors in ``[0, 255]``.
    """
    data = np.loadtxt(
        filename, skiprows=2, delimiter=",", usecols=(0, 1, 2, 3, 4), ndmin=2
    )
    values = data[:, 0]
    positions = (values - values.min()) / (values.max() - values.min())
    return positions, data[:, 1:].round().astype(int)


def _color(rgba):
    return ",".join(str(c) for c in rgba)


def colorramp_element(name, positions, colors, tags=""):
    """
    Return a ``<colorramp>`` element for a QGIS gradient color ramp.

    The first and last colors are the ramp's end colors; the ones in between
    are its stops, written as ``position;r,g,b,a`` separated by ``:``.
    """
    props = {
        "color1": _color(colors[0]),
        "color2": _color(colors[-1]),
        "discrete": "0",
        "rampType": "gradient",
        "stops": ":".join(
            f"{p:.8g};{_color(c)}" for p, c in zip(positions[1:-1], colors[1:-1])
        ),
    }
    ramp = ET.Element("colorramp", type="gradient", name=name, tags=tags, favorite="0")
    # Current QGIS reads the Option map; the prop elements are the older form
    option_map = ET.SubElement(ramp, "Option", type="Map")
    for key, value in props.items():
        ET.SubElement(option_map, "Option", type="QString", name=key, value=value)
    for key, value in props.items():
        ET.SubElement(ramp, "prop", k=key, v=value)
    return ramp


def qgis2style(paths, tags=default_tag):
    """
    Return a QGIS style document with one gradient color ramp per file.
    """
    style = ET.Element("qgis_style", version="2")
    ET.SubElement(style, "symbols")
    colorramps = ET.SubElement(style, "colorramps")
    for path in paths:
        positions, colors = read_qgis_colormap(path)
        colorramps.append(
            colorramp_element(Path(path).stem, positions, colors, tags=tags)
        )
    ET.indent(style)
    return "<!DOCTYPE qgis_style>\n" + ET.tostring(style, encoding="unicode") + "\n"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "files",
        nargs="*",
        type=Path,
        metavar="FILE",
        help=f"QGIS colormap export file(s) to bundle (default: all *.txt in {qgis_dir}).",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=default_output,
        metavar="XML",
        help="QGIS style file to write (default: %(default)s).",
    )
    parser.add_argument(
        "--tag",
        default=default_tag,
        help="Tag given to the color ramps in the Style Manager; empty for none (default: %(default)s).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    paths = args.files or sorted(qgis_dir.glob("*.txt"))
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise SystemExit(f"File(s) not found: {', '.join(missing)}")
    if not paths:
        raise SystemExit(f"No colormap files found in {qgis_dir}")
    args.output.write_text(qgis2style(paths, tags=args.tag), encoding="utf-8")
    print(
        f"{len(paths)} color ramp(s) -> {args.output}: {', '.join(path.stem for path in paths)}"
    )


if __name__ == "__main__":
    main()
