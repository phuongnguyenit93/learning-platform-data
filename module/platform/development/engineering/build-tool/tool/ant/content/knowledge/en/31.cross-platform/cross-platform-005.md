# Controlling Execute Permissions, Symbolic Links, and Line Endings in Cross-Platform Builds with Apache Ant

An Apache Ant build that runs smoothly on Linux can fail immediately on Windows, or produce a ZIP package whose scripts Linux users cannot run after extraction. Sometimes the root cause is not Java code at all, but three file properties:

1. **Execute permission**: whether the operating system permits a file to be run as a program or script.
2. **Symbolic link (symlink)**: a path that references another path, which may reside inside or outside the directory being packaged.
3. **Line endings**: LF versus CRLF, which significantly affects shell scripts and several command-line tools.

In the **Build Tool Ant** module, **Cross-Platform** topic, this lesson explains how to identify and control all three properties while preparing, copying, and packaging distributions. The examples prioritize standard Ant mechanisms while highlighting boundaries imposed by the operating system, filesystem, and extraction tools.

## 1. Why Does the Same File Behave Differently?

### 1.1. Execute Permissions Differ from File Contents

On Unix-like systems such as Linux and macOS, access permissions are commonly expressed across three user classes: owner, group, and others. Each class can have read (`r`), write (`w`), and execute (`x`) permissions.

Example:

~~~text
-rw-r--r--  run.sh     # 644: read/write for owner, read for group and others
-rwxr-xr-x  run.sh     # 755: rwx for owner, r-x for group and others
~~~

If `run.sh` has valid contents but lacks the `x` permission, running `./run.sh` typically fails with `Permission denied`. Running `sh run.sh` or `bash run.sh` may still succeed if the shell has read permission, because in that case the **shell** is the program being executed directly.

On Windows, NTFS primarily uses ACLs and different launch rules. POSIX mode `755` does not map directly to execute permissions for a `.cmd`/`.bat` file the way it does on Unix. Consequently, `chmod` operations are mainly meaningful in Unix environments or inside metadata of certain archive formats.

### 1.2. A Symlink Is a Pointer, Not a Copy

Example on Unix:

~~~text
releases/
  app-1.2.0/
  app-1.3.0/
current -> releases/app-1.3.0
~~~

`current` is a link path. When accessing `current`, the system resolves the target resource it points to. If `releases/app-1.3.0` is deleted or moved, `current` becomes a **dangling symlink** (*broken link*).

In a distribution package, symlink behavior also depends on how files are copied and archived:

- Preserving symlinks: the distribution must store link metadata, and the target path must remain valid after extraction.
- Copying target contents: links are dereferenced into regular files or directories, which can increase package size.
- Skipping symlinks: linked data may disappear from the artifact.

Never assume that all Ant tasks, version control systems, and archive extractors handle symlinks identically.

### 1.3. LF and CRLF Differ at the Byte Level

A line of text can end with:

| Style | Characters | Bytes | Commonly Seen In |
|---|---|---|---|
| **LF** | `\n` | `0A` | Unix, Linux, modern macOS, shell scripts |
| **CRLF** | `\r\n` | `0D 0A` | Many Windows text files, `.bat`/`.cmd` scripts |
| **CR** | `\r` | `0D` | Legacy formats, rare in modern projects |

A shell script starting with `#!/bin/sh` but saved with CRLF can cause Unix to search for an interpreter named `/bin/sh\r`. Typical symptoms are `bad interpreter` or `/bin/sh^M: no such file or directory`. Simply adding `+x` **will not fix** that line-ending error.

Conversely, many Windows tools handle LF fine; however, traditional batch scripts are commonly distributed with CRLF to avoid edge-case differences across tool versions.

## 2. Responsibility Map in an Ant Pipeline

A cross-platform pipeline should separate **source files** from **published artifacts**:

~~~text
src/ and scripts/               Git checkout on each OS
       |
       v
<copy> into build/staging/      Create a staging copy for packaging
       |
       v
<fixcrlf>                       Normalize line endings of text files
       |
       v
<chmod> (Unix)                  Grant execute permissions to scripts in staging
       |
       v
<zip> / <tar>                   Package and declare permission metadata if supported
       |
       v
Verify on target system         Extract, inspect links, and run scripts
~~~

Order matters: a content-rewriting operation such as `<fixcrlf>` may recreate the file, so set execute permissions **after** normalizing text whenever possible. Applying transformations in a staging directory keeps packaged copies consistent without modifying source files tracked by Git.

Quick reference table:

| Concern | Appropriate Mechanism | Limitations to Remember |
|---|---|---|
| Grant execute permission to `.sh` on Unix | `<chmod>` task or Git file mode convention | Depends on OS and filesystem; post-extraction permissions may differ |
| Declare modes inside ZIP/TAR | `<zipfileset filemode="...">` or `<tarfileset mode="...">` | Archive metadata does not guarantee every extractor on every platform applies it |
| Create symlinks | `<symlink>`, or an OS-specific deployment step | Depends on environment support and link-creation privileges |
| Normalize EOL | `<fixcrlf>`, `.gitattributes` | Apply only to text files; never alter binaries |
| Verify distribution | Post-extraction tests on target operating systems | Must match the actual release environment version and configuration |

## 3. Managing Execute Permissions with `<chmod>`

Ant provides the `<chmod>` task to change permissions on operating systems that support the `chmod` command, typically Unix-like systems.

Simple example:

~~~xml
<target name="make-script-executable">
    <chmod file="build/staging/bin/start.sh"
           perm="755"
           osfamily="unix"/>
</target>
~~~

In this example:

- `file` specifies the target file path.
- `perm="755"` sets `rwxr-xr-x` permissions.
- `osfamily="unix"` scopes the operation to compatible OSes; do not expect an equivalent POSIX effect on Windows.

You can target multiple scripts inside a directory:

~~~xml
<target name="set-unix-permissions">
    <chmod dir="build/staging"
           includes="bin/**/*.sh"
           perm="755"
           osfamily="unix"/>
</target>
~~~

If the input directory contains both code and data, choose precise patterns. Never grant `755` indiscriminately to configuration files, private keys, reports, or sensitive files. For an internal-only script, `700` or `750` may be more appropriate; permissions must reflect actual access needs.

### File Permissions vs. Directory Permissions

For directories on Unix, the `x` permission grants **traversal/access** to entries when their names are known. The `r` permission allows listing directory contents, subject to other permissions and conditions. A packaged directory with mode `644` can prevent users from entering it even if files inside appear readable.

In a typical distribution:

~~~text
build/staging/                      755 (directory)
build/staging/bin/                  755 (directory)
build/staging/bin/run.sh            755 (script)
build/staging/config/               755 (directory)
build/staging/config/app.properties 644 (config file)
~~~

These values are **examples**, not a universal security policy for all data types. Files holding secret keys may require far stricter modes and generally should not be bundled in distribution archives at all.

### Git Can Track the Executable Bit

In a Git repository, regular file modes normally appear as `100644` or `100755`. On Unix systems, you can run:

~~~bash
chmod +x scripts/start.sh
git add scripts/start.sh
git ls-files --stage scripts/start.sh
~~~

When working in an environment that does not manage POSIX executable bits directly, you can set the bit in the Git index:

~~~bash
git update-index --chmod=+x scripts/start.sh
git ls-files --stage scripts/start.sh
~~~

The expected mode for an executable script in the index is `100755`. This is metadata stored by Git; on Windows, checking out the file does not guarantee it receives POSIX permissions as on Linux. Therefore, still verify on the target environment or set modes explicitly when building archives.

## 4. Recording Modes in ZIP/TAR Archives During Packaging

Running `chmod` before creating a ZIP may not be enough on its own, because copying, zipping, and extracting handle metadata differently. Apache Ant can record Unix file modes on ZIP entries using `<zipfileset>`.

Example separating regular files and executable scripts into two **non-overlapping groups**:

~~~xml
<target name="package-zip">
    <mkdir dir="dist"/>

    <zip destfile="dist/application.zip">
        <!-- Regular files: 644. Directories: 755. -->
        <zipfileset dir="build/staging"
                    excludes="bin/**/*.sh"
                    filemode="644"
                    dirmode="755"/>

        <!-- Shell scripts: 755. -->
        <zipfileset dir="build/staging"
                    includes="bin/**/*.sh"
                    filemode="755"
                    dirmode="755"/>
    </zip>
</target>
~~~

`filemode` and `dirmode` are octal Unix permission modes. Here, regular files receive `644`, directories receive `755`, and shell scripts receive `755`. Splitting into disjoint sets avoids accidentally marking every file executable.

For TAR archives, `<tarfileset>` also supports declaring modes:

~~~xml
<target name="package-tar">
    <mkdir dir="dist"/>

    <tar destfile="dist/application.tar">
        <tarfileset dir="build/staging"
                    excludes="bin/**/*.sh"
                    mode="644"/>

        <tarfileset dir="build/staging"
                    includes="bin/**/*.sh"
                    mode="755"/>
    </tar>
</target>
~~~

**Directory entry** modes and symlink handling can depend on the task, Ant version, and archive format; when using TAR for Unix distribution, verify directory modes after extraction as well. Do not assume that because an archive holds proper metadata, Windows or any arbitrary extractor will restore that metadata identically.

Note: actual execution still depends on other conditions, such as the filesystem not being mounted with `noexec` and parent directories having sufficient traversal permissions.

## 5. Creating and Managing Symbolic Links

### 5.1. Absolute vs. Relative Symlinks

Suppose a release directory has:

~~~text
dist/
  releases/
    app-1.3.0/
  current -> releases/app-1.3.0
~~~

`releases/app-1.3.0` is **relative** to the location of `dist/current`. When moving the entire `dist` folder to another machine, a relative link can remain functional if the internal structure stays intact.

By contrast, a link such as:

~~~text
current -> /home/developer/builds/app-1.3.0
~~~

is an absolute link tied to the build machine and is generally unsuitable for distribution. A Linux absolute path also has no equivalent meaning on Windows.

### 5.2. The `<symlink>` Task in Ant

Ant provides `<symlink>` to manage symbolic links on supported systems. Example creating `current` pointing to a release:

~~~xml
<target name="link-current" depends="stage"
        if="is.unix">
    <symlink action="single"
             link="build/current"
             resource="releases/app-1.3.0"
             overwrite="true"/>
</target>
~~~

To use `if="is.unix"`, define the property beforehand:

~~~xml
<condition property="is.unix">
    <os family="unix"/>
</condition>
~~~

This is a **configuration pattern for environments supporting symlinks**, not a guarantee that every machine can create links. How `resource` is resolved and whether relative link targets are preserved must be verified for your Ant/JDK version and filesystem. In real packaging pipelines, choose a target path that makes sense in the final deployed layout.

On Windows, creating symlinks can depend on process privileges, Developer Mode, filesystem type, and how tools interact with the filesystem. If a distribution must run across all platforms, replacing symlinks with a configuration file pointing to the current version or a post-install directory selector is often easier to maintain.

### 5.3. Copying Symlinks Is Not Like Copying Regular Files

`<copy>` and FileSet scanners can treat links differently depending on platform and settings. Common outcomes:

- **Follow the link** and copy the target's contents.
- **Do not follow** and omit the link from the file set.
- **Preserve the link** if the underlying mechanism and target format genuinely support it.

Do not assume `<copy>` preserves symlinks. The `followsymlinks` attribute on certain FileSets or DirectoryScanners controls whether scanning traverses links, which is **not** a guarantee that symlinks are stored as symlinks in the artifact.

When packaging as ZIP, verify whether the packager stores symlink entry types properly and whether the target extractor restores them. If a workflow strictly requires preserving symlinks, TAR with controlled creation/extraction on Unix is typically a candidate to consider, though real behavior must still be verified.

### 5.4. Four Risks to Watch For

| Risk | Symptom | Mitigation |
|---|---|---|
| Broken link | `No such file or directory` when accessing `current` | Check target path after copying/extracting and verify link-creation order. |
| Link cycle | Paths point to each other; directory scans fail or loop | Avoid self-referential structures; scope scans explicitly. |
| Link pointing outside build dir | Package accidentally bundles external files or varies by build machine | Do not follow links outside staging; scan only approved sources for artifacts. |
| Lack of Windows support | Checkout turns link into a plain file, or symlink creation fails | Use a supported environment, or provide a symlink-free alternative. |

Symlinks and hard links are two distinct concepts. Hard links reference the same underlying data object within a single filesystem via a different mechanism; the guidance here applies to **symbolic links**.

## 6. Normalizing Line Endings with `<fixcrlf>`

Ant provides `<fixcrlf>` to convert line endings in **text files**. This is appropriate when scripts in a repository are checked out across different platforms yet the distribution requires a specific EOL format.

### 6.1. Specifying EOL by Script Type

~~~xml
<target name="normalize-line-endings">
    <!-- Shell scripts: LF. -->
    <fixcrlf srcdir="build/staging/bin"
             includes="**/*.sh"
             eol="lf"
             eof="remove"
             tab="asis"
             fixlast="true"
             encoding="UTF-8"/>

    <!-- Windows batch: CRLF. -->
    <fixcrlf srcdir="build/staging/bin"
             includes="**/*.bat,**/*.cmd"
             eol="crlf"
             eof="remove"
             tab="asis"
             fixlast="true"
             encoding="UTF-8"/>
</target>
~~~

Meaning of each attribute:

| Attribute | Role |
|---|---|
| `srcdir` | Source directory containing the files to process |
| `includes` | Selects only files matching the desired group |
| `eol="lf"` | Converts line endings to LF |
| `eol="crlf"` | Converts line endings to CRLF |
| `eol="asis"` | Preserves existing line endings |
| `eof="remove"` | Removes legacy end-of-file markers if present (distinct from the trailing newline) |
| `tab="asis"` | Preserves tabs, avoiding unnecessary rewrites |
| `fixlast="true"` | Appends a line ending after the final line if missing |
| `encoding="UTF-8"` | Reads contents using the specified encoding |

Here `eof` refers to legacy EOF characters such as `Ctrl+Z`, **not** stripping the final newline at the end of a file. For files using an encoding other than UTF-8, specify the actual source encoding instead of assuming UTF-8.

Use `<fixcrlf>` **only on text files**. Never run it on `.jar`, `.zip`, `.class`, images, fonts, binary certificates, or every file in a directory via an overly broad pattern. Modifying bytes in a binary file can corrupt data without the packaging task raising an obvious error.

### 6.2. Example of a CRLF Failure in a Shell Script

File `scripts/start.sh`:

~~~sh
#!/bin/sh
echo "Starting application"
~~~

If the file contains `0D 0A` bytes and is run directly on Linux, the error may look like:

~~~text
./start.sh: /bin/sh^M: bad interpreter: No such file or directory
~~~

To fix this, normalize EOL in staging and then grant the executable bit:

~~~xml
<target name="prepare-shell-script">
    <mkdir dir="build/staging/bin"/>
    <copy file="scripts/start.sh"
          tofile="build/staging/bin/start.sh"/>

    <fixcrlf srcdir="build/staging/bin"
             includes="start.sh"
             eol="lf"
             fixlast="true"/>

    <chmod file="build/staging/bin/start.sh"
           perm="755"
           osfamily="unix"/>
</target>
~~~

These two operations address **two separate causes**: `fixcrlf` removes `\r` from the shebang line; `chmod` enables direct execution on Unix.

## 7. Combining Git `.gitattributes` with Ant

Git can normalize line endings on commit/checkout, though behavior also depends on user configuration and repository contents. Use `.gitattributes` to state conventions explicitly by file type:

~~~gitattributes
# Let Git detect text vs. binary files where appropriate.
* text=auto

# Unix scripts and text config files distributed with LF.
*.sh text eol=lf
*.xml text eol=lf
*.properties text eol=lf

# Windows scripts.
*.bat text eol=crlf
*.cmd text eol=crlf

# Do not convert line endings on binary files.
*.jar binary
*.zip binary
*.png binary
*.jpg binary
*.class binary
~~~

This convention reduces accidental content drift between machines. However:

- `.gitattributes` acts during Git checkout/add operations; it does not automatically fix files copied or generated by other tools.
- Files added to the repository before the rules were introduced may require an intentional index normalization pass and diff review.
- Ant `<fixcrlf>` remains useful to guarantee staging outputs match expectations regardless of checkout state.
- Line endings in the repository and permissions inside an archive are independent axes. A file with proper LF endings yet missing its executable bit still may not run.

Do not rely on `git config --global core.autocrlf` as the sole solution for a shared repository, as it depends on per-user configuration and cannot express extension-specific rules cleanly.

## 8. Complete `build.xml` Illustrating the End-to-End Workflow

Suppose a project distributes two scripts and one configuration file:

~~~text
portable-demo/
├── build.xml
├── scripts/
│   ├── start.sh
│   └── start.cmd
├── config/
│   └── app.properties
└── build/                      # Created during build
~~~

Sample file contents:

`scripts/start.sh`:

~~~sh
#!/bin/sh
echo "Application started on Unix"
~~~

`scripts/start.cmd`:

~~~bat
@echo off
echo Application started on Windows
~~~

`config/app.properties`:

~~~properties
app.name=portable-demo
~~~

`build.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="portable-demo" default="dist" basedir=".">

    <property name="build.dir" location="build"/>
    <property name="stage.dir" location="${build.dir}/staging"/>
    <property name="dist.dir" location="dist"/>

    <target name="prepare">
        <mkdir dir="${stage.dir}/bin"/>
        <mkdir dir="${stage.dir}/config"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="stage" depends="prepare">
        <!-- Staging copy for distribution without altering source files. -->
        <copy todir="${stage.dir}/bin">
            <fileset dir="scripts"
                     includes="*.sh,*.cmd"/>
        </copy>

        <copy todir="${stage.dir}/config">
            <fileset dir="config"
                     includes="*.properties"/>
        </copy>
    </target>

    <target name="normalize-eol" depends="stage">
        <fixcrlf srcdir="${stage.dir}/bin"
                 includes="**/*.sh"
                 eol="lf"
                 eof="remove"
                 tab="asis"
                 fixlast="true"
                 encoding="UTF-8"/>

        <fixcrlf srcdir="${stage.dir}/bin"
                 includes="**/*.cmd"
                 eol="crlf"
                 eof="remove"
                 tab="asis"
                 fixlast="true"
                 encoding="UTF-8"/>
    </target>

    <target name="unix-permissions" depends="normalize-eol">
        <!-- Applies POSIX permissions on compatible operating systems. -->
        <chmod file="${stage.dir}/bin/start.sh"
               perm="755"
               osfamily="unix"/>
    </target>

    <target name="dist" depends="unix-permissions">
        <zip destfile="${dist.dir}/portable-demo.zip">
            <!-- Set archive mode for regular files. -->
            <zipfileset dir="${stage.dir}"
                        excludes="bin/**/*.sh"
                        filemode="644"
                        dirmode="755"/>

            <!-- Record execute mode for shell scripts in ZIP. -->
            <zipfileset dir="${stage.dir}"
                        includes="bin/**/*.sh"
                        filemode="755"
                        dirmode="755"/>
        </zip>

        <echo message="Created: ${dist.dir}/portable-demo.zip"/>
    </target>

</project>
~~~

From the `portable-demo` directory, run:

~~~bash
ant dist
~~~

When sources or scripts change, Ant creates or updates staging and the ZIP according to each task's up-to-date logic. To avoid accidentally reusing stale artifacts during release verification, clean outputs first:

~~~xml
<target name="clean">
    <delete dir="build"/>
    <delete dir="dist"/>
</target>
~~~

Then run:

~~~bash
ant clean dist
~~~

This example **does not create symlinks** because it targets multiple operating systems. When a Unix target requires symlinks for deployment, create the link in an environment-appropriate step and verify the link afterward. That avoids making a cross-platform ZIP depend on the target extractor's ability to restore symbolic links.

## 9. Post-Build Verification Across Operating Systems

### On Linux or macOS

Inspect permissions and symlink status:

~~~bash
ls -l build/staging/bin/start.sh
ls -l build/current
test -L build/current && echo "is symlink"
readlink build/current
~~~

To check whether a file contains CRLF, inspect the raw bytes:

~~~bash
od -An -tx1 build/staging/bin/start.sh
~~~

In the output, LF endings show byte `0a`; CRLF endings show `0d 0a`. Where `file` is available, this command also typically identifies line-ending styles:

~~~bash
file build/staging/bin/start.sh
~~~

Test the script:

~~~bash
./build/staging/bin/start.sh
~~~

On `Permission denied`, check the `x` bit and parent directory permissions; on interpreter errors with `^M`, check EOL; if the script runs yet reports `command not found`, inspect script logic and runtime environment instead of assuming a file-mode bug.

To evaluate the archive, **extract it into a clean directory** and re-check permissions, EOL, and links on the extracted files. Permissions in staging do not guarantee permissions at the extracted destination.

### On Windows PowerShell

Inspect files and output location:

~~~powershell
Get-ChildItem .\build\staging\bin
Get-Item .\dist\portable-demo.zip
cmd /c .\build\staging\bin\start.cmd
~~~

For a symlink recognized by Windows, view link details:

~~~powershell
Get-Item .\build\current | Format-List FullName,LinkType,Target
~~~

If the path does not exist or checkout converted the link into plain contents, query results will differ. When encountering access-denied errors on Windows, inspect ACLs and system policies rather than applying Unix `chmod 755` assumptions everywhere.

To inspect EOL, check raw bytes or use an editor showing LF/CRLF indicators. Never open binary files in an editor configured to rewrite line endings automatically.

### Inspecting a ZIP on the Receiving End

You can list entries using JDK/ZIP tools:

~~~bash
jar tf dist/portable-demo.zip
~~~

`jar tf` primarily lists **entry names**; it does not prove executable modes were restored or symlinks preserved. To verify permissions, inspect archive metadata with an appropriate tool or extract using the exact tool end users run and measure permissions afterward.

## 10. Isolating Root Causes When Errors Occur

| Message / Symptom | Common Cause | Action to Take |
|---|---|---|
| `./start.sh: Permission denied` | Missing `x` bit, missing parent directory traversal permission, or `noexec` mount | Check `ls -l`, parent directories, and mount options; apply proper mode. |
| `/bin/sh^M: bad interpreter` | Script uses CRLF | Normalize to LF with `fixcrlf` or Git rules. |
| `start.cmd` behaves differently on Windows | Wrong line endings/encoding or incompatible batch command | Check CRLF, encoding, and shell version. |
| `current: No such file or directory` even though link is visible | Dangling symlink or missing target after copy | Check `readlink` and target location in the distribution. |
| Symlink turned into a regular file | Checkout/copy/archive tool did not preserve symlinks | Identify which step altered the file type; adjust pipeline or avoid relying on links. |
| `<symlink>` fails on Windows | Insufficient privileges or missing symlink support | Check process privileges, OS policy, and non-symlink alternatives. |
| Script works in staging but fails after unzip | Mode was not stored or not preserved during extraction | Declare `filemode`, test with the target extractor, or set permissions post-install. |
| Artifact corrupted after EOL processing | `fixcrlf` applied to binary files or wrong encoding | Restrict `includes` strictly to text files and restore artifact from clean source. |
| Works on one machine, fails on another | Differences in OS, shell, Git checkout, JDK, filesystem, or extractor | Compare EOL bytes, file modes, and links on both machines before touching Java code. |

Multiple errors can occur simultaneously. For example, `start.sh` may both lack the `x` bit and have CRLF endings. Fixing one issue and rerunning will expose the remaining one. Inspect each property systematically rather than renaming files or blindly rerunning builds.

## 11. Organizing Repositories and CI to Prevent Issues

### Separate Scripts by Platform

A clean layout:

~~~text
scripts/
  unix/
    start.sh
    stop.sh
  windows/
    start.cmd
    stop.cmd
config/
  app.properties
build/
  staging/
dist/
~~~

Define explicit EOL rules for each group and execute platform-specific tasks only where appropriate. There is no need to force POSIX `755` permissions on a Windows script that is never run as a Unix shell script.

### Avoid Depending on Symlinks Unnecessarily

For instance, selecting a current version can be handled through a `current-version.properties` config file rather than a `current` symlink when distributing across platforms with varying symlink support. If symlinks are genuinely required at deployment, document the creation step explicitly in the target environment.

### Normalize at Both Source and Artifact Layers

Git protections and build protections complement each other:

- `.gitattributes` defines repository storage and checkout conventions.
- `<fixcrlf>` guarantees staged scripts have the expected EOL.
- `<chmod>` handles execute bits on Unix.
- `<zipfileset>`/`<tarfileset>` record packaging metadata.
- Post-extraction checks verify what users actually receive.

### Run Verification on Target Operating Systems

For projects supporting both Linux and Windows, building successfully on one machine is not enough to prove the cross-platform pipeline works. At a minimum, run the actual scripts after fetching the build artifact and extracting it on each corresponding OS. On macOS or other Unix environments, also watch for differences in filesystem behavior, `stat` tools, shell builtins, and execution policies.

## 12. Practice Exercises

### Exercise 1 — Missing Execute Permission

On Linux/macOS, create a file `run.sh` containing:

~~~sh
#!/bin/sh
echo "OK"
~~~

Observe the difference between:

~~~bash
chmod 644 run.sh
./run.sh

chmod 755 run.sh
./run.sh
~~~

Next, configure an Ant target using `<chmod>` to apply `755` in staging. Explain why `sh run.sh` can succeed even when `./run.sh` fails.

### Exercise 2 — Wrong Line Endings

Create a copy of `run.sh` with CRLF endings. Observe how the Unix shell handles the shebang line. Add `<fixcrlf eol="lf">` and rerun. Determine whether the failure was caused by permissions, EOL, or both.

### Exercise 3 — Relative Symlinks

In an environment supporting symlinks, create:

~~~text
dist/
  releases/
    1.0/
      readme.txt
  current -> releases/1.0
~~~

Move the entire `dist` directory to another path and inspect `current`. Change the link to point to an absolute path from the original location and compare behaviors. Note when the link breaks.

### Exercise 4 — Extracting on the Target Platform

Package `run.sh` using `<zipfileset filemode="755">`. Extract it with the actual tool used in your project, then run `ls -l` and execute the file. Compare against a package without `filemode` set. Observe the distinction between *metadata stored inside an archive* and *file permissions after extraction*.

## 13. Conclusion

When building cross-platform distributions with Apache Ant, treat **file contents** and **file metadata** as separate concerns. Execute permissions let scripts run cleanly on Unix; symlinks require careful relative paths and filesystem support; and LF/CRLF must match each script type and consumer. A durable workflow is: pick clean source files, copy to staging, normalize EOL, apply appropriate permissions, package with explicit metadata, and verify on target environments.

### References

- [Apache Ant Manual — Chmod task](https://ant.apache.org/manual/Tasks/chmod.html)
- [Apache Ant Manual — FixCRLF task](https://ant.apache.org/manual/Tasks/fixcrlf.html)
- [Apache Ant Manual — Symlink task](https://ant.apache.org/manual/Tasks/symlink.html)
- [Apache Ant Manual — Zip task](https://ant.apache.org/manual/Tasks/zip.html)
- [Apache Ant Manual — Tar task](https://ant.apache.org/manual/Tasks/tar.html)
- [Git documentation — gitattributes](https://git-scm.com/docs/gitattributes)
