# Normalizing Line Endings with fixcrlf

Operating systems and tools may save line-ending characters using different conventions. A text file created on Windows typically uses the CRLF pair, whereas many tools on Linux and Unix use LF. Some older formats use CR. When the same project is edited across multiple environments, this difference can cause Git to display changes on almost every line, making diffs hard to read or causing text-processing tools to behave inconsistently.

Apache Ant provides the `fixcrlf` task to normalize line-ending characters in text files. This task can convert between CR, LF, and CRLF, and also offers options for handling tabs and DOS-style EOF characters. When given the right file scope and encoding configuration, `fixcrlf` helps builds produce uniformly formatted text content.

## 1. What Are CR, LF, and CRLF?

Line endings in text files are not always the same single byte. There are three common forms:

| Form | Character | Byte Value | Common Environment |
|---|---|---|---|
| CR | Carriage Return (`\r`) | `0D` | Some legacy formats, classic Mac convention |
| LF | Line Feed (`\n`) | `0A` | Linux, Unix, and many modern developer tools |
| CRLF | Carriage Return + Line Feed (`\r\n`) | `0D 0A` | Windows |

Example of a text line `Hello` terminated in different ways:

```text
CR:    Hello\r
LF:    Hello\n
CRLF:  Hello\r\n
```

In actual files, these characters are stored as control bytes. Editors often display the text identically, but byte-comparison tools or version control systems detect the difference.

If a file has its first line ending in CRLF and its second line ending in LF, it has mixed line endings. This can happen when multiple tools append to the same file or when content is combined from different sources.

## 2. What Does the fixcrlf Task Do?

`fixcrlf` reads text files in a source directory, parses the lines, and writes them using the chosen line-ending rule. The task can also handle tabs and special DOS-style EOF characters.

Basic syntax:

```xml
<fixcrlf srcdir="src" eol="lf" />
```

This example processes selected files in the `src` directory and converts line endings to LF. When `destdir` is omitted, the task updates files in place inside the source directory. Because this rewrites files, make sure that directory contains editable inputs.

To keep the source untouched and write results to another directory, specify `destdir`:

```xml
<fixcrlf
    srcdir="src"
    destdir="build/normalized"
    eol="lf" />
```

With `destdir`, Ant writes normalized versions into the destination directory while preserving the relative directory structure of the processed files. This suits workflows where you want a clean input copy for packaging or inspection without modifying the original contents in `src`.

## 3. Selecting Line-Ending Style with eol

The `eol` attribute determines the output line-ending style. Common values:

| Value | Result |
|---|---|
| `lf` | Every line ends with LF (`0A`) |
| `crlf` | Every line ends with CRLF (`0D 0A`) |
| `cr` | Every line ends with CR (`0D`) |
| `asis` | Preserves existing line-ending conventions |

Example normalizing source code to LF:

```xml
<fixcrlf
    srcdir="src/main/java"
    destdir="build/normalized-sources"
    includes="**/*.java"
    eol="lf" />
```

Example normalizing batch files or text files intended for Windows environments to CRLF:

```xml
<fixcrlf
    srcdir="scripts"
    destdir="build/windows-scripts"
    includes="**/*.bat,**/*.cmd,**/*.txt"
    eol="crlf" />
```

`asis` is useful when you want `fixcrlf` to adjust another option without converting line endings. If the goal is to eliminate mixed endings and enforce a single convention across the entire file, explicitly choose `lf`, `crlf`, or `cr`.

## 4. Restricting Processed Files

Do not apply `fixcrlf` indiscriminately across an entire project directory. This task is intended for text content; binary files such as JARs, ZIPs, images, PDFs, or encrypted data are not suitable targets for line-ending conversion.

The `includes` and `excludes` attributes help bound the scope:

```xml
<fixcrlf
    srcdir="project"
    destdir="build/normalized"
    includes="**/*.java,**/*.xml,**/*.properties,**/*.md"
    excludes="**/generated/**,**/vendor/**"
    eol="lf" />
```

Here Ant processes only the listed extensions while skipping auto-generated directories and third-party code. Patterns `*` and `**` follow Ant's path-matching rules: `*` matches within a single path segment, while `**` spans multiple directory levels.

A dedicated target makes the normalization step explicit:

```xml
<target name="normalize-text">
    <fixcrlf
        srcdir="src"
        destdir="build/normalized"
        includes="**/*.java,**/*.xml,**/*.properties"
        excludes="**/generated/**"
        eol="lf" />
</target>
```

Using an explicit list of extensions helps avoid corrupting binary data. If a directory mixes text and binary files, specify explicit includes instead of scanning everything by default.

## 5. Handling Tabs with the tab Attribute

Besides line endings, `fixcrlf` can also normalize tab characters. The `tab` attribute accepts:

| Value | Behavior |
|---|---|
| `asis` | Preserves existing tabs |
| `add` | Converts suitable spaces into tab characters |
| `remove` | Expands tab characters into spaces |

The `tablength` attribute defines the tab width used during conversion. For example, expanding tabs to spaces with a width of 4:

```xml
<fixcrlf
    srcdir="src"
    destdir="build/normalized"
    includes="**/*.java"
    eol="lf"
    tab="remove"
    tablength="4" />
```

When `tab="remove"`, tabs in the content are replaced with the number of spaces needed to reach the next tab stop according to the configured width. Conversely, `tab="add"` collapses appropriate sequences of spaces into tabs. Conversions may alter visual alignment when tools display tabs with different widths.

If the project already has its own code-formatting conventions, do not enable tab conversion merely because you are normalizing line endings. Use `tab="asis"` or omit changing tabs to preserve current indentation.

## 6. Handling DOS-Style EOF Characters

Some text files following older DOS conventions may contain a Ctrl-Z (`0x1A`) character at the end of the file to mark EOF. This character is distinct from CR, LF, and CRLF; it is not a line ending.

The `eof` attribute controls how DOS-style EOF markers are handled:

| Value | Behavior |
|---|---|
| `asis` | Preserves the existing EOF character state |
| `add` | Adds a DOS-style EOF character |
| `remove` | Removes the DOS-style EOF character |

Example removing Ctrl-Z markers from processed text files:

```xml
<fixcrlf
    srcdir="legacy"
    destdir="build/legacy-normalized"
    includes="**/*.txt"
    eol="crlf"
    eof="remove" />
```

Do not confuse `eof` with adding or removing a trailing newline on the last line. `eof` refers to the DOS EOF marker, whereas `eol` controls line-ending characters. For modern projects that do not use Ctrl-Z markers, `eof="asis"` can usually be kept or the attribute omitted.

## 7. Input and Output Encoding

Normalizing line endings is not solely about CR and LF bytes. The task also has to read and write text using an appropriate encoding. If sources use UTF-8 while the task reads with a different default encoding, Vietnamese or non-ASCII characters may become garbled when rewritten.

Two attributes to pay attention to:

- `encoding`: encoding used to read source files.
- `outputencoding`: encoding used to write result files. If omitted, output encoding generally follows the chosen input encoding.

Example reading and writing UTF-8:

```xml
<fixcrlf
    srcdir="src"
    destdir="build/normalized"
    includes="**/*.properties,**/*.xml,**/*.md"
    eol="lf"
    encoding="UTF-8"
    outputencoding="UTF-8" />
```

If source files have differing encodings, do not force all of them through a single configuration without checking their origin. Split them into separate processing groups with their own encodings. When you only want to convert CRLF to LF while preserving character content, declare an encoding that matches the actual data.

## 8. Preserving File Modification Times

When the task rewrites files, modification timestamps can change. If the build workflow needs to preserve original timestamps, use the `preservelastmodified` attribute:

```xml
<fixcrlf
    srcdir="src"
    destdir="build/normalized"
    includes="**/*.txt"
    eol="lf"
    preservelastmodified="true" />
```

Preserving timestamps helps when incremental steps or external tools rely on modification times to identify files needing processing. However, timestamps do not prove identical content; if integrity verification is needed, compare contents or checksums in a separate step.

## 9. Complete Buildfile Example

The following example creates a directory containing normalized text files. Sources live in `src`; outputs are written to `build/normalized`. Java, XML, properties, and Markdown files are converted to LF, keeping existing tabs and using UTF-8.

```xml
<project name="normalize-text-files" default="normalize">

    <property name="source.dir" value="src" />
    <property name="normalized.dir" value="build/normalized" />

    <target name="clean-normalized">
        <delete dir="${normalized.dir}" />
    </target>

    <target name="normalize" depends="clean-normalized">
        <mkdir dir="${normalized.dir}" />

        <fixcrlf
            srcdir="${source.dir}"
            destdir="${normalized.dir}"
            includes="**/*.java,**/*.xml,**/*.properties,**/*.md"
            excludes="**/generated/**,**/vendor/**"
            eol="lf"
            tab="asis"
            eof="asis"
            encoding="UTF-8"
            outputencoding="UTF-8"
            preservelastmodified="true" />
    </target>

</project>
```

When run:

```shell
ant normalize
```

Ant deletes the old output directory, recreates the destination directory, and writes the selected text files with LF line endings. The `generated` and `vendor` directories are skipped. Original sources remain in `src` because `destdir` points to a separate location.

If you want to normalize files directly inside the source directory, `destdir` can be omitted, in which case the task overwrites files in place. Do this only when in-place modification is intended and changes are tracked properly in your workflow.

## 10. When Should You Use fixcrlf?

`fixcrlf` fits build steps that need to produce text files with a specific line-ending convention, such as:

- Normalizing source code before creating an archive.
- Normalizing scripts before releasing to a target environment.
- Cleaning up text files generated from diverse sources.
- Producing a copy with uniform line endings for testing or comparison.
- Converting legacy files with CR or CRLF to LF.

If the goal is solely to govern how Git handles line endings on checkout and commit, `.gitattributes` can be configured instead. Git and `fixcrlf` operate at different stages: Git manages how content is stored and checked out in the repository, whereas `fixcrlf` is an active build step that reads and writes files per Ant configuration. A project can use both, but should establish a unified convention to prevent the two tools from repeatedly converting back and forth.

## 11. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Git shows nearly every line as changed | File has line endings differing from repo convention or mixed CRLF/LF | Choose one consistent `eol` style and apply it in a controlled manner |
| Vietnamese characters are garbled after running the task | Read `encoding` mismatches actual file encoding or output encoding is unsuitable | Identify source encoding and declare matching `encoding`/`outputencoding` |
| Binary files are altered or corrupted | Include pattern also selected binary data | Restrict `includes` to text extensions and exclude binary directories |
| Files keep their old line-ending style | `eol="asis"` was used or files were not in the selected set | Choose `lf`, `crlf`, or `cr`, and verify include/exclude patterns |
| Tabs in source code alter alignment | `tab="add"` or `tab="remove"` converted tabs and spaces | Use `tab="asis"` if only line endings should change |
| Ctrl-Z character appears at end of file | File uses a DOS-style EOF marker | Use `eof="remove"` if removing this marker is required |
| Source files modified unexpectedly | `destdir` was omitted, so the task wrote results in place | Declare `destdir` to preserve original sources |
| Build skips certain files | Include pattern did not match or file was excluded | Check relative paths and pattern lists |

When troubleshooting, inspect the selected file list, output line-ending style, read/write encodings, tab options, and EOF settings in turn. If content becomes distorted, compare a source file with its result at the byte level to pinpoint the exact change.

## 12. Workflow for Normalizing Line Endings in a Buildfile

When adding `fixcrlf` to a project, follow this sequence:

1. Determine the line-ending convention required for output: LF, CRLF, or CR.
2. Identify the exact set of text files to process; exclude binaries and out-of-scope directories.
3. Choose how output is written: use `destdir` to create a separate normalized copy, or omit `destdir` if in-place modification is needed.
4. Set `eol` explicitly; do not use `asis` when the goal is unifying all files onto one style.
5. Specify input and output encodings to preserve character contents.
6. Adjust `tab` and `eof` only when the project has specific requirements for those formats.
7. Run the target on a representative set of files and compare the output to verify both line endings and character content match expectations.

`fixcrlf` lets Ant control how text files are written during a build. Selecting the right scope, `eol` style, and encoding normalizes line endings while preserving the file's essential content.