# Handling Spaces, Unicode, and Case Sensitivity in Filenames with Apache Ant

## 1. Why Are Filenames a Cross-Platform Build Issue?

A Java project using **Apache Ant** can build cleanly on a developer's machine yet fail when moved to Windows, Linux, macOS, or another CI runner. Sometimes the root cause is not Java or dependencies, but how files are named and referenced:

- Paths containing **spaces**, such as `Dự án thử nghiệm/Mã nguồn/App.java`, get split into multiple arguments when passed through a shell.
- Names with **Unicode**, such as `Tài nguyên/Cấu hình tiếng Việt.txt`, are read or written with the wrong encoding, or two visually identical names actually consist of different Unicode code points.
- Names differing in **case**, such as `Config.xml` and `config.xml`, may be treated as two distinct files on one filesystem while colliding on another.

Ant supports paths directly via XML task attributes, such as in `<javac>`, `<copy>`, `<fileset>`, `<jar>`, and `<exec>`. However, cross-platform portability also depends on the filesystem, shell, JDK, external tools, and how the project organizes filenames.

**Goal of this guide:** establish a consistent approach so Ant accurately references filenames containing spaces or Unicode, and catches case-sensitivity issues early when switching environments.

### Three Layers to Distinguish

| Layer | Example | Rule to Remember |
| --- | --- | --- |
| **XML and Ant attributes** | `<copy file="Tài liệu hướng dẫn.txt" .../>` | An XML attribute value is a single string; spaces do not automatically split it into multiple arguments. |
| **External process commands/arguments** | `ant -f "Dự án ví dụ/build.xml"`, `<exec>` | Shells have quoting rules; Ant `<arg value>` / `<arg file>` can pass each argument separately. |
| **Filesystem** | `README.md` vs. `Readme.md` | The storage system determines case sensitivity and Unicode handling. |

A common mistake is trying to "fix" at the XML layer a problem that actually occurs when passing through a shell, or assuming that changing Java source encoding automatically fixes how the filesystem resolves filenames. Always inspect the right layer.

## 2. Naming and Path Conventions to Reduce Errors

Before writing tasks, align on a few conventions:

1. Use **one exact spelling** for each path across source code, resources, scripts, and build files. Do not rely on the filesystem "figuring out" case differences.
2. Prefer stable names; never create two files differing only by letter case or Unicode normalization form.
3. For user-supplied filenames, **support spaces and Unicode** using proper path/argument APIs rather than forcing users to rename files to avoid bugs.
4. Use `/` in relative paths within `build.xml` and Ant patterns, even on Windows. Ant/Java handles filesystem separators in standard file tasks.
5. Derive paths from `${basedir}` or properties declared with `location`; avoid manually concatenating strings with `;`, `:`, or `\` when the tool already provides path data types.
6. Restrict filenames and directory names that conflict with supported platforms; for example, Windows also has reserved device names, disallowed characters, and specific restrictions on trailing spaces and dots.

**Important:** Windows commonly uses case-insensitive filesystems, Linux commonly uses case-sensitive filesystems, and macOS offers different options depending on the volume. This is a **property of the filesystem/volume**, not an immutable rule of the OS name. Therefore, never make checks assuming "if it is Windows, it is always case-insensitive."

## 3. How Ant Handles Spaces in Built-in Tasks

Start with a project where directory names, source folders, and output files all contain spaces or Vietnamese characters:

```text
Dự án Ant/
├── build.xml
├── Mã nguồn/
│   └── vn/
│       └── demo/
│           └── App.java
└── Tài nguyên/
    └── Cấu hình mặc định.txt
```

Contents of `Mã nguồn/vn/demo/App.java`:

```java
package vn.demo;

public class App {
    public static void main(String[] args) {
        System.out.println("Xin chào từ Apache Ant");
    }
}
```

Create `build.xml` and **save the file as UTF-8**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="unicode-path-demo" default="package" basedir=".">

    <!-- location: resolves a relative path to an absolute path -->
    <property name="source.dir" location="Mã nguồn"/>
    <property name="resources.dir" location="Tài nguyên"/>
    <property name="classes.dir" location="build output/classes"/>
    <property name="dist.dir" location="Bản phát hành"/>

    <target name="clean">
        <delete dir="${basedir}/build output"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${source.dir}"
               destdir="${classes.dir}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"/>
    </target>

    <target name="copy-resources" depends="compile">
        <copy todir="${classes.dir}">
            <fileset dir="${resources.dir}" casesensitive="true">
                <include name="**/*.txt"/>
            </fileset>
        </copy>
    </target>

    <target name="package" depends="copy-resources">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/Ứng dụng thử.jar"
             basedir="${classes.dir}"
             encoding="UTF-8">
            <manifest>
                <attribute name="Main-Class" value="vn.demo.App"/>
            </manifest>
        </jar>
    </target>

</project>
```

From the parent directory of the project, run:

```bash
ant -f "./Dự án Ant/build.xml" clean package
java -jar "./Dự án Ant/Bản phát hành/Ứng dụng thử.jar"
```

With a suitable JDK (e.g., JDK 17+) and an Ant version supporting `<javac>`'s `release` attribute, this compiles the Java class, copies resources, and packages the JAR. Directory names containing spaces work seamlessly because `<mkdir>`, `<javac>`, `<copy>`, and `<jar>` receive paths through **XML attributes**, rather than splitting strings on whitespace like a shell.

Key points to understand in this example:

- `<property ... location="Mã nguồn"/>` resolves the relative path against the project's `basedir` and stores an absolute path. `<property ... value="Mã nguồn"/>` only stores the literal string; using `location` makes the intent "this is a path" explicit.
- `<copy todir="${classes.dir}">` passes the full directory name, including spaces and Unicode characters, as a single value.
- `<fileset>` uses relative paths inside its root `dir`; the `**/*.txt` pattern uses `/` and needs no extra quoting.
- `encoding="UTF-8"` on `<javac>` controls **source code content encoding**, not filename quoting. Those are two separate concerns.
- `encoding="UTF-8"` on `<jar>` relates to encoding **entry names inside the ZIP/JAR**. Very old ZIP readers or extractors that do not properly support UTF-8 may still display entry names incorrectly.
- `<delete>` deletes the exact specified directories. In other projects, always inspect the `clean` target before running it, as it may delete unrecoverable outputs.

### Do Not Insert Quotes into Ant Path Values

Approach **to avoid**:

```xml
<!-- Quotes may become literal characters inside the path -->
<property name="source.dir" value="&quot;Mã nguồn&quot;"/>
<javac srcdir="${source.dir}" destdir="build/classes"/>
```

Correct approach:

```xml
<property name="source.dir" location="Mã nguồn"/>
<javac srcdir="${source.dir}"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false"/>
```

In XML syntax, `"` simply delimits the **attribute value**; the quotes are not forwarded to the filesystem. Quote only when invoking commands from a shell, or when the **data format itself** genuinely requires quote characters.

## 4. Quoting Properly When Invoking `ant` from a Shell

Even when `build.xml` is written properly, the terminal invocation itself can break because of spaces.

Broken example in Bash:

```bash
# The shell splits the path into multiple tokens
ant -f ./Dự án Ant/build.xml clean package
```

Correct approach in Bash and typically PowerShell as well:

```bash
ant -f "./Dự án Ant/build.xml" clean package
```

When passing a property via `-D`, keep the **entire parameter** as one argument:

```bash
ant -f "./Dự án Ant/build.xml" \
  "-Dinput.file=./Dữ liệu khách hàng/đơn hàng 01.csv" package
```

This path must be consumed by tasks in `build.xml` and resolved against the agreed working directory or `basedir`. In PowerShell, you can put the command on a single line to avoid line-continuation syntax differences:

```powershell
ant -f "./Dự án Ant/build.xml" "-Dinput.file=./Dữ liệu khách hàng/đơn hàng 01.csv" package
```

**Distinction:** quotes in a terminal command tell the shell to preserve an argument; the quotes are not part of the filename Ant searches for.

When writing a batch file, Bash script, or PowerShell script that invokes Ant, use quoting syntax appropriate for **that shell**. For example, in Bash you typically use `"$variable"` for a path variable, whereas in PowerShell you use `"$variable"` or cmdlets with `-LiteralPath` when manipulating files with special characters. Do not copy-paste one shell's escaping rules verbatim into another shell.

## 5. Passing Filenames with Spaces Through `<exec>`

Built-in Ant tasks already handle paths for you. When calling an external program with `<exec>`, the key is **separating each argument**. Ant provides the `<arg>` element for this.

Suppose you need to run a JAR and pass a data filename:

```xml
<property name="input.file"
          location="Dữ liệu khách hàng/đơn hàng 01.csv"/>

<target name="run-tool" depends="package">
    <exec executable="java"
          dir="${basedir}"
          failonerror="true">
        <arg value="-jar"/>
        <arg file="${dist.dir}/Ứng dụng thử.jar"/>
        <arg value="--input"/>
        <arg file="${input.file}"/>
    </exec>
</target>
```

This example assumes the target program accepts the `--input` option; the `App` class above only prints a greeting and does not process this flag. The key takeaway is that Ant passes four separate arguments to the external process:

```text
argv[0] = -jar
argv[1] = <absolute path>/Bản phát hành/Ứng dụng thử.jar
argv[2] = --input
argv[3] = <absolute path>/Dữ liệu khách hàng/đơn hàng 01.csv
```

The filename in `argv[3]` is **not split** at spaces. Both `<arg file="..."/>` and `<arg value="..."/>` create a single argument; the `file` attribute additionally resolves the path to an appropriate absolute filename.

Error-prone approach:

```xml
<!-- Avoid combining options and paths into one string -->
<arg line="--input ${input.file}"/>
```

With `line`, Ant must parse a command string into tokens. When `${input.file}` contains spaces, parsing can produce the wrong number of arguments or force extra quoting rules. In particular, **do not** use `<arg value="--input ${input.file}"/>` if the tool expects two separate arguments: that passes **one** argument containing a space.

**Practical rule:** each option or path gets its own `<arg>`. Prefer `<java>` when running a Java class or JAR directly via Ant's API, and only use `<exec>` when an external process is genuinely needed. Avoid building long shell strings via `cmd /c` or `sh -c` unless shell behavior is explicitly required; going through a shell introduces another layer of escaping.

### Paths in Classpaths: Use `<path>` and `classpathref`

Classpaths are typically joined with `;` on Windows and `:` on Unix-like systems. Joining them manually makes it easy to use the wrong separator and breaks when entries contain spaces.

```xml
<path id="app.classpath">
    <pathelement location="${classes.dir}"/>
    <fileset dir="lib">
        <include name="**/*.jar"/>
    </fileset>
</path>

<target name="run-main" depends="compile">
    <java classname="vn.demo.App"
          fork="true"
          failonerror="true"
          classpathref="app.classpath"/>
</target>
```

This example assumes the `lib/` directory exists; if no libraries are needed, `<fileset dir="lib">` can be omitted. Ant automatically builds an appropriate classpath for the JVM. If an external tool requires the classpath as a string, use `<pathconvert>` with the appropriate `targetos` for the target system rather than concatenating manually.

## 6. Unicode in Filenames: Distinguish It from Content Encoding

Unicode can appear in several different places:

| Location | Example | How to Handle |
| --- | --- | --- |
| `build.xml` contents | `location="Tài nguyên"` | Save XML as UTF-8 and declare `encoding="UTF-8"`. |
| Directory/file **names** on filesystem | `Đề kiểm tra/đầu vào.csv` | Pass via path attributes and file APIs; verify the environment actually supports those names. |
| `.java` file contents | `System.out.println("Xin chào");` | Explicitly set `<javac encoding="UTF-8"/>` if sources are saved as UTF-8. |
| Properties file contents | `welcome=Xin chào` | Load using a reader with the matching encoding; see `<loadproperties>`. |
| Entry names inside ZIP/JAR | `Cấu hình mặc định.txt` | Specify UTF-8 for ZIP/JAR and test with the recipient's extraction tools. |
| Text printed by an external program | `Đã xử lý: ...` | Use the actual output encoding when Ant reads stdout/stderr; this is independent of filenames. |

### Reading UTF-8 Properties Properly

If a project has a UTF-8 properties configuration file, for example:

```text
config/
└── cấu hình build.properties
```

it can be loaded like this:

```xml
<loadproperties srcFile="config/cấu hình build.properties"
                encoding="UTF-8"/>
```

This is where `<loadproperties>` should be distinguished from using `<property file="...">` without specifying the data encoding. For Vietnamese text data, specify the encoding explicitly and standardize the convention across the development team.

### Unicode Paths Do Not Guarantee Correct Terminal Display

If Ant successfully opens a Unicode file yet the terminal prints garbled characters, it may simply be a **log display encoding** issue; conversely, a properly displayed log line does not prove the filesystem opened the right file. When troubleshooting:

1. Check that the file exists with the exact actual name using a Unicode-aware tool.
2. Inspect the command and arguments passed by the script.
3. Check the stdout/stderr charset if an external tool generates text.
4. Change terminal or output encoding only after confirming it is the actual cause.

For `<exec>`, the `outputencoding` attribute can be set to the encoding **the process actually writes** (such as UTF-8). It controls how output is read, not how filenames are "fixed" on disk. Across different JDKs and operating systems, how Unicode is passed to native programs can also vary; the most reliable approach remains using Unicode-capable tasks/APIs and minimizing intermediate shell layers.

## 7. Unicode Normalization: Two Visually Identical Names Can Differ in Bytes

Unicode allows a single visible character to be represented by multiple code point sequences. For example, **é** can be:

- **NFC**: a single code point `U+00E9` (`é`).
- **NFD**: the letter `e` (`U+0065`) followed by a combining acute accent `U+0301` (`e\u0301`).

Two filenames `Café.txt` created in these two ways may look identical, yet their Unicode sequences differ. Some filesystems normalize or treat them as equivalent; others can store them as two separate names.

**Therefore, avoid creating two paths that differ only in Unicode normalization form.** For software-generated filenames, standardize on one normalization form (typically NFC) before creating names; meanwhile, preserve the exact actual name when accessing externally supplied files. Batch-renaming files automatically can break links or Git paths if references are not updated.

A short Python snippet makes this observable:

```python
import unicodedata

nfc_name = "Caf\u00e9.txt"
nfd_name = "Cafe\u0301.txt"

print(nfc_name == nfd_name)  # False
print(unicodedata.normalize("NFC", nfc_name)
      == unicodedata.normalize("NFC", nfd_name))  # True
```

This is a **string-level** check. It does not guarantee the current filesystem will store both names as two separate files, because on-disk matching is governed by the filesystem itself. Ant does not automatically convert every path you supply to a single normalization form. A visually identical path can fail to locate a file if the input and the on-disk name use different normalization forms and the filesystem does not treat them as equivalent.

## 8. Case Sensitivity: Ant Rules and Filesystem Rules

Suppose a repository contains the reference:

```xml
<copy file="config/Settings.xml"
      tofile="build output/Settings.xml"/>
```

while on disk the file is actually `config/settings.xml`.

- On a **case-sensitive** filesystem, `Settings.xml` and `settings.xml` are two different paths; the task can fail reporting a missing source file.
- On a **case-insensitive** filesystem, the mismatched casing may still locate the file, causing the bug to surface only when CI runs on a different volume.

In Java builds, this difference also affects package names, class names, and resources. For instance, code calling `getResource("/Config.json")` should not depend on the archive containing `config.json` with a lowercase `c`. Inside a ZIP/JAR, entry names are exact strings and lookups are case-sensitive in ways that differ from on-disk lookups.

### What Does `casesensitive` in `<fileset>` Actually Do?

Ant supports the `casesensitive` attribute on certain pattern-based groups, for example:

```xml
<fileset dir="${resources.dir}" casesensitive="true">
    <include name="**/*.txt"/>
</fileset>
```

By default, `<fileset>` matches patterns case-sensitively. With the configuration above, `hướng dẫn.txt` matches `*.txt`, whereas `HƯỚNG DẪN.TXT` does not match the `.txt` suffix under pattern rules.

If you set `casesensitive="false"`:

```xml
<fileset dir="${resources.dir}" casesensitive="false">
    <include name="**/*.txt"/>
</fileset>
```

the pattern matches both `.TXT` and `.txt`. However:

- This attribute **only controls pattern matching**; it does not make the filesystem case-insensitive.
- It **does not** guarantee that `<copy file="config/Settings.xml">` will find `settings.xml` on every machine.
- It **does not** resolve the situation where two distinct files on Linux collide inside the same directory on Windows.
- Turning on `casesensitive="false"` everywhere can mask naming bugs. Use it only when requirements genuinely allow casing variations (such as accepting both `.jpg` and `.JPG` extensions).

The safe rule is to fix references so they **match the exact name stored in Git**, and run CI checks on a case-sensitive filesystem.

## 9. Detecting Name Collisions Directly in Git

A project can accidentally contain two paths such as:

```text
src/main/resources/Config.json
src/main/resources/config.json
```

or two names differing only by Unicode NFC/NFD. They can coexist in the Git index even when checking them out on certain filesystems causes trouble.

To catch this early, inspect the **list of files tracked by Git** rather than only scanning checked-out files. For example, create `tools/check-portable-names.py`:

```python
#!/usr/bin/env python3
import subprocess
import sys
import unicodedata


def portable_key(path: str) -> str:
    # Compare each path component using NFC + Unicode casefold.
    components = path.split("/")
    return "/".join(
        unicodedata.normalize(
            "NFC",
            unicodedata.normalize("NFC", part).casefold(),
        )
        for part in components
    )


def main() -> int:
    try:
        raw = subprocess.check_output(
            ["git", "ls-files", "-z"],
            stderr=subprocess.PIPE,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Cannot read Git index: {error}", file=sys.stderr)
        return 2

    seen = {}
    conflicts = 0

    try:
        paths = [
            entry.decode("utf-8")
            for entry in raw.split(b"\0")
            if entry
        ]
    except UnicodeDecodeError:
        print("Git index contains a filename that cannot be decoded as UTF-8",
              file=sys.stderr)
        return 2

    for path in paths:
        key = portable_key(path)
        previous = seen.get(key)
        if previous is None:
            seen[key] = path
        elif previous != path:
            print("NAME COLLISION:")
            print(f"  {previous}")
            print(f"  {path}")
            conflicts += 1

    if conflicts:
        print(f"FAIL: detected {conflicts} conflicting path pair(s)")
        return 1

    print(f"PASS: {len(paths)} Git path(s) have no conflicts "
          "under NFC + casefold")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

Run from the repository root:

```bash
python3 tools/check-portable-names.py
```

Windows may use `python` or `py -3` depending on how Python is installed. The tool prints `PASS` with exit code `0`, prints `FAIL` and exit code `1` when a conflicting pair is found, or returns `2` if the Git index cannot be read. Because it uses `git ls-files -z`, the script handles spaces in path names and even newlines if any appear in filenames. It assumes Git paths are stored in UTF-8, matching the project's chosen Unicode naming convention.

**Scope and limitations of this checker:**

- `NFC + casefold` is a **conservative preventive rule**. It catches many collisions on case-insensitive filesystems, including Unicode names that are often overlooked.
- It can be stricter than the actual name comparison of some filesystems; its goal is a **shared project naming standard**, not an exact simulation of Windows, Linux, or macOS.
- This script inspects **only Git-tracked files**. It does not check build outputs, symlinks, file permissions, reserved device names, or every Windows naming restriction. If official multi-filesystem support is required, add dedicated checks for those constraints.
- Incorrect casing in references must still be verified by building/testing in a case-sensitive environment; a collision detector cannot automatically find every mistyped path in code.

CI can run the script before invoking Ant. If you want to attach it to an Ant target, configure the runner's Python executable explicitly:

```xml
<property name="python.command" value="python3"/>

<target name="check-filenames">
    <exec executable="${python.command}"
          dir="${basedir}"
          failonerror="true">
        <arg file="${basedir}/tools/check-portable-names.py"/>
    </exec>
</target>
```

On Windows runners lacking a `python3` command, specify `-Dpython.command=python` (if `python` is installed). Ant does not install Python or Git itself; this check is a **helper tool**, not a built-in feature of `<javac>`.

## 10. Renaming a File in Git When Only Case Changes

When you need to rename `readme.md` to `README.md`, simply renaming via a file manager is sometimes not recorded by Git as expected on a case-insensitive filesystem. A reliable technique is using an intermediate name:

```bash
git mv docs/readme.md docs/readme.__rename__.md
git mv docs/readme.__rename__.md docs/README.md
```

Afterward, inspect the staged changes with `git status` and update all references in `build.xml`, scripts, documentation, or code to `docs/README.md`. This example assumes the original file and `docs/` directory exist; the intermediate name must not already be in use.

Do not place two files with the same case-insensitive path into the same project just to serve two different name spellings. On filesystems that do not support both names simultaneously, checking out or writing one of them can fail or overwrite data.

## 11. Do Not Let Copying or Packaging Hide Bad Filenames

Ant patterns and name transformations can make errors harder to notice:

```xml
<!-- Matches both .txt and .TXT, yet output names stay as on disk -->
<copy todir="${dist.dir}">
    <fileset dir="${resources.dir}" casesensitive="false">
        <include name="**/*.txt"/>
    </fileset>
</copy>
```

If the goal is a stable release, decide the **exact** resource names permitted. For instance, a file `Cấu hình.txt` in the project should have one canonical spelling in code and in runtime lookup paths.

In `<zip>`/`<jar>`, distinguish three things:

- **External archive path:** `Bản phát hành/Ứng dụng thử.jar`. Ant must open this exact file path on the filesystem.
- **Entry names inside the archive:** `Cấu hình mặc định.txt`. The packager and extractor must agree on entry name encoding (prefer UTF-8).
- **Entry contents:** bytes of XML, JSON, properties, Java classes, or images. Each has its own encoding rules; never transform binary contents as text.

Example of creating a resource ZIP with Ant:

```xml
<zip destfile="${dist.dir}/Tài nguyên phát hành.zip"
     basedir="${resources.dir}"
     encoding="UTF-8"/>
```

When in doubt, run `jar tf` to inspect entry names or extract a copy into an isolated directory to verify. Even when names **display correctly** in an archive viewer, still verify that the target system can actually reopen the entry.

## 12. Designing a Testable Cross-Platform Build

A sound workflow for an Ant project consists of four stages:

```text
Git repository
    |
    +-- Consistent filenames (exact casing, normalized Unicode)
    |
    v
Path checks (pre-build)
    |
    +-- Detect NFC/casefold collisions in the Git index
    +-- Verify required input files
    |
    v
Ant clean -> compile -> copy resources -> package
    |
    +-- location attributes, fileset, path, javac encoding
    +-- exec passing each arg separately when needed
    |
    v
Verify output on target environments
    |
    +-- Open JAR/ZIP, verify entry list
    +-- Run smoke test / access exact resources
```

### Verifying Required Input Files

Ant can use `<available>` and `<fail>` to fail immediately when a resource is missing:

```xml
<target name="check-inputs">
    <available file="${resources.dir}/Cấu hình mặc định.txt"
               property="required.config.exists"/>

    <fail unless="required.config.exists"
          message="Missing resource: Cấu hình mặc định.txt"/>
</target>
```

To ensure this target actually runs, add it to the dependency chain—for example, change `depends="compile"` on `copy-resources` to `depends="check-inputs,compile"`.

Note: `<available>` checks whether the **filesystem finds** the path; it does not enforce exact letter casing. It can PASS on a case-insensitive volume and FAIL on another if the name in XML has the wrong case. Keep standard naming conventions and verify on a case-sensitive filesystem.

### Illustrative CI Snippet

Whether using Jenkins, GitHub Actions, GitLab CI, or self-hosted runners, the idea is:

```bash
# Run at the repository root; Python and Git must be available
python3 tools/check-portable-names.py

# Ant project sits in a directory containing spaces
ant -f "./Dự án Ant/build.xml" clean package

# Inspect the final JAR
jar tf "./Dự án Ant/Bản phát hành/Ứng dụng thử.jar"
```

CI should stop if the collision detector or Ant exits with a non-zero status. Across multi-machine CI, standardize JDK, Ant, and dependencies so toolchain mismatches are not confused with filename issues. A run on Linux with a case-sensitive filesystem typically catches casing mismatches overlooked elsewhere; add Windows/macOS runs depending on your deployment targets.

## 13. Common Symptoms and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `ant -f` reports `build.xml` not found when folder has spaces | Path was split into tokens by the shell | Quote the entire path argument in the terminal command. |
| `<exec>` works with `data.csv` but fails with `đơn hàng 01.csv` | Arguments concatenated in `<arg line>` or passed through `sh -c`/`cmd /c` | Use one `<arg value>`/`<arg file>` per argument; avoid intermediate shells. |
| `<javac>` reports illegal characters in source | `.java` content encoding mismatches compiler setting | Save sources with a consistent encoding and specify `encoding` explicitly. |
| Accented properties file has garbled text | Loaded with wrong charset | Use a properties loader that specifies the proper encoding. |
| Console logs display Vietnamese characters incorrectly | Console/stdout charset differs from data | Check output stream charset; do not blindly rename files. |
| Build PASSes on Windows but misses `Config.json` on Linux | Actual filename is `config.json` | Fix references and Git filename character-for-character; run CI on a case-sensitive filesystem. |
| `<fileset includes="**/*.txt">` skips `README.TXT` | Pattern matching is case-sensitive | Use canonical names/extensions; only set `casesensitive="false"` if all casings are intentionally allowed. |
| Two visually identical names, yet one is not found | NFC/NFD mismatch | Inspect Unicode code points, normalize inputs cleanly, and rename consistently. |
| Checkout on another machine reports file collision | Two names differ only by case or normalization on a case-insensitive filesystem | Detect via the Git index, pick one canonical name, and update references. |
| Names inside JAR appear garbled in an extraction tool | Tool handles ZIP/JAR entry name encoding differently | Use UTF-8 when creating the archive and test with a standards-compliant extractor. |
| `<copy>` or `<delete>` targets the wrong path | Quotes manually added to property or path resolved against wrong base | Use `location`, check `basedir`, and avoid treating quotes as path characters. |

## 14. Practice Exercises: Verifying Through Controlled Changes

**Experiment A — Spaces:** create the exact `Dự án Ant` structure and run `clean package` from the parent directory. Rename the directory to `Dự án Ant có dấu cách` and repeat with the `-f` argument properly quoted. Compare with the result when shell quotes are intentionally omitted.

**Experiment B — Unicode:** rename `Cấu hình mặc định.txt` to another Vietnamese name and update the reference in `build.xml`. Check the resource name inside the JAR using `jar tf`. Next, put Unicode strings in the Java file and verify the output when running `java -jar`; keep in mind that filenames and file contents travel through two separate encoding mechanisms.

**Experiment C — Case sensitivity:** on a case-sensitive filesystem, place a file `Tài nguyên/Config.txt` and change the pattern/reference to `Config.txt` and then `config.txt`. Observe the difference. On a case-insensitive filesystem, test the Git path scanner instead of trying to create two files differing only by case.

**Experiment D — NFC/NFD:** use the Python snippet in Section 7 to construct two visually similar strings; confirm that plain string comparison returns `False` while comparison after NFC normalization returns `True`. You do not need to create two conflicting files on your machine's filesystem.

**Experiment E — External process arguments:** use a Java program that prints each element of `args[]`; invoke it via `<exec>` with `<arg value>`/`<arg file>` and the path `đầu vào 01.txt`. Verify that the **entire filename appears inside a single `args[]` element**.

### Self-Check Questions

1. Why does `<copy file="Tài liệu.txt">` not require manual quotes, whereas `ant -f "./Dự án Ant/build.xml"` in a terminal does?
2. How does `<arg line="--input đường dẫn có dấu cách.csv">` differ from using `<arg value="--input"/>` and `<arg file="...">`?
3. Does `encoding="UTF-8"` on `<javac>` affect whether the filesystem matches `README.txt` and `readme.txt`?
4. How can two visually identical Unicode filenames have different code points? What does NFC normalization do?
5. Does `casesensitive="false"` on `<fileset>` make Windows and Linux share the same filesystem rules?
6. Why should a collision checker read the Git index rather than only scanning the checked-out working directory?

## 15. Implementation Takeaways

In Apache Ant, **spaces** are handled cleanly when paths are passed directly to built-in tasks and properly quoted when invoked from a shell. **Unicode** requires distinguishing XML encoding, file content encoding, filesystem filenames, and archive entry names; no single encoding attribute fixes all four. **Case sensitivity** and **normalization** depend on filesystem rules, so standardize repository naming, scan for collisions, and run builds on target environments.

A genuinely cross-platform build is one where paths are referenced consistently, every argument is passed accurately, and filesystem discrepancies are caught by automated checks before release.
