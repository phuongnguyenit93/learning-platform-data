# Restricting Destination Paths for Delete, Sync, and Extraction in Apache Ant

> **Topic:** Build Tool Ant  
> **Section:** Build Security  
> **Goal:** Allow operations capable of deleting, overwriting, or unpacking files to operate only within **build-owned output directories**, while identifying boundary escapes via `..`, absolute paths, symbolic links, Windows junctions, and filenames inside archives.

## 1. Problem: A Wrong Path Can Destroy Data Outside the Build

Apache Ant routinely interacts directly with the filesystem. A single Ant command can delete thousands of files, synchronize a directory tree, or extract an archive immediately after reading properties in `build.xml`. If a destination property is misconfigured, the operation can spill into source directories, parent workspaces, or another path on disk.

Three operations require special control:

- **`<delete>`:** deletes files, directory trees, or filesets; `<delete dir="..."/>` is a recursive form with broad impact.
- **`<sync>`:** copies source resources into `todir` **and deletes destination files that do not match the source set**. It is not merely equivalent to `copy`.
- **`<unzip>`, `<unjar>`, `<unwar>`, `<untar>`:** extracts archives into `dest`. Not only the `dest` path, but **the path of every entry inside the archive** must be examined.

Common scenarios:

```xml
<!-- Risk: wrong property or passing -Dbuild.dir=.. -->
<delete dir="${build.dir}"/>

<!-- Risk: todir accidentally points into source; sync deletes "extra" files. -->
<sync todir="${site.dir}">
    <fileset dir="generated-site"/>
</sync>

<!-- Risk: untrusted archive, or dest points to the wrong location. -->
<unzip src="downloaded.zip" dest="${extract.dir}"/>
```

If `site.dir` accidentally points to `src/main/resources`, `sync` can delete resources tracked in Git that do not exist in `generated-site`. If `build.dir` is set to `.` or `..`, `delete` can wipe out sources or parent directories.

**Core principle:** define an output zone permitted for writes/deletes, compute destination paths explicitly, validate paths before every dangerous operation, and reject any path outside that zone. For untrusted data or destructive operations, checks must be enforced at both **the application level** and **the operating system permission level**.

## 2. Classifying Data and Ownership Boundaries

A repository layout can be organized as follows:

```text
ant-safe-io/
├── build.xml
├── src/                         # source: do not delete, do not sync-overwrite
├── site-source/                 # static site source
├── archives/
│   └── site-assets.zip          # controlled input archive
├── tools/
│   ├── CheckDestination.java    # checks destination before operation
│   └── CheckArchive.java        # checks ZIP entry names/limits
└── build/
    └── ant-owned/               # contains only build-managed data
        ├── scratch/             # zone whose contents may be deleted
        ├── site/                # zone used for sync
        └── unpacked/            # zone used for extraction
```

Classification by permission level:

| Directory or Resource | Who Owns It? | Allowed as Target of delete/sync/unzip Writes? |
|---|---|---|
| `src/`, `site-source/` | Developers/Git | No |
| `build.xml`, `tools/` | Developers/Git | No |
| `archives/` | Input source; stored in Git or downloaded with verification | Do not overwrite via output operations |
| `build/ant-owned/scratch/` | Build process | `delete` only for contents within this zone |
| `build/ant-owned/site/` | Build process | `sync` targeting only this zone |
| `build/ant-owned/unpacked/` | Build process | Controlled extraction operations only |
| Repository parent directory, `HOME`, shared temp directory | Outside build ownership | No |

Splitting destination zones gives each operation a **single allowed path**. Using one shared `build.dir` value for every operation makes it harder to notice when one target accidentally deletes another target's artifacts.

### 2.1. Combining Necessary Restrictions

Defense can be pictured in layers:

```mermaid
flowchart TD
    A["Path source/property"] --> B["Normalize path"]
    B --> C{"Matches allowlist?"}
    C -->|No| X["Report error, stop build"]
    C -->|Yes| D{"Any symlink, junction, or invalid target?"}
    D -->|Yes| X
    D -->|No| E["Inspect input data"]
    E --> F{"Safe to proceed?"}
    F -->|No| X
    F -->|Yes| G["delete / sync / unzip"]
    G --> H["Observe and verify output"]
```

No single step replaces all the others:

- A `fileset` with `includes` restricts only **selected files**; it does not validate which directory `dir` or `todir` points to.
- A property like `output.dir=build/output` does not stop a caller from passing `-Doutput.dir=..`.
- A `<fail>` checking raw strings cannot reliably detect normalized paths or symbolic links.
- Even when the destination path is valid, an archive containing `../outside.txt` or a symlink inside the destination remains a separate hazard.

## 3. Understanding Exact Behavior of the Three Ant Tasks

### 3.1. `delete`: Difference Between `dir` and `fileset`

Ant has two common forms:

```xml
<!-- Deletes the entire directory tree, including the root directory -->
<delete dir="build/ant-owned/scratch"/>

<!-- Selects files by filter; does not delete the whole tree the same way -->
<delete includeEmptyDirs="true">
    <fileset dir="build/ant-owned/scratch"
             includes="**/*"/>
</delete>
```

According to Ant documentation, `<delete dir="x"/>` is broadly recursive; it does not apply fileset default excludes and can follow symbolic links. Therefore, **do not use `delete dir` with a path that could contain symlinks or be controlled by unvalidated inputs**.

With `<fileset>`:

- `includes="**/*"` selects contents relative to the fileset root.
- `followsymlinks="false"` prevents following symbolic links while scanning the fileset.
- `defaultexcludes="false"` allows including files normally skipped by default excludes; use only inside a genuinely build-owned area.
- `includeEmptyDirs="true"` cleans empty subdirectories as well.
- `removeNotFollowedSymlinks="true"` requests deleting the unfollowed link itself where supported by the task, rather than traversing into the pointed path.
- `failonerror="true"` stops the build if required data fails to delete.

Distinguish **deleting a link file** from **deleting the contents the link points to**. The latter can touch data outside the build area. For Windows junctions, detection depends on the Ant version and Java/Windows environment; do not assume every junction behaves identically to a Unix symbolic link.

### 3.2. `sync`: Destination Is Treated as a Mirror of the Source

```xml
<sync todir="build/ant-owned/site">
    <fileset dir="site-source"/>
</sync>
```

Suppose the source directory contains:

```text
site-source/
├── index.html
└── app.css
```

While the destination currently contains:

```text
build/ant-owned/site/
├── index.html
├── old.css
└── private-note.txt
```

After `sync`, files such as `old.css` and `private-note.txt` **can be deleted** because they are not in the source set. This is `sync`'s intended behavior, so `todir` must be an area whose entire content may be replaced.

Specifically, if the source `fileset` excludes a file, `sync` does not automatically preserve the corresponding file at the destination. To keep a group of destination files, Ant provides `<preserveintarget>`:

```xml
<sync todir="build/ant-owned/site">
    <fileset dir="site-source"/>
    <preserveintarget>
        <include name="cache/**"/>
    </preserveintarget>
</sync>
```

`preserveintarget` is only a retention rule **inside the destination tree itself**. It does not protect when the entire `todir` points to the wrong location. Do not use retention rules to turn a source directory or user directory into a sync target.

### 3.3. `unzip`: Check Both `dest` and Each Entry's Path

In a ZIP archive, an entry may carry names like:

```text
assets/logo.svg
assets/site.css
../outside.txt
../../config/secret.txt
/absolute/path.txt
C:\outside.txt
```

Names like `../outside.txt` attempt to escape the extraction directory; this vulnerability class is commonly known as **Zip Slip** or archive path traversal. Absolute paths, `\` characters, Windows drive prefixes, UNC paths, and renaming mappers must all be considered.

Recent Ant versions provide control attributes:

```xml
<unzip src="archives/site-assets.zip"
       dest="build/ant-owned/unpacked"
       stripAbsolutePathSpec="true"
       allowFilesToEscapeDest="false"/>
```

- `allowFilesToEscapeDest="false"`: forbids entries from escaping the destination. Supported since **Ant 1.10.4**.
- `stripAbsolutePathSpec="true"`: strips leading slash/backslash prefixes from entry names per Ant rules. Since Ant 1.10.4, its default is `true`.
- `overwrite="true"` is `unzip`'s default, so existing files at the destination can be overwritten.

**Distinguish the two policies:** `stripAbsolutePathSpec="true"` can turn a slash-prefixed name into a relative path after stripping the prefix. If the requirement is **rejecting archives with invalid names**, rather than merely preventing files from leaving `dest`, scan and reject invalid entries **before** calling `unzip`.

This Ant component also does not automatically enforce total uncompressed size limits, entry counts, CPU bounds, or guard against every race condition involving symbolic links already present at the destination. Untrusted archives require additional validation policies and a privilege-restricted execution environment.

## 4. Path Pitfalls to Recognize

### 4.1. `..`, `.`, and Absolute Paths

Strings may refer to the same location or lie outside the intended directory:

```text
build/ant-owned/site
build/ant-owned/../site
build/ant-owned/site/../../../../src
.
..
/home/ci/workspace
C:\Users\Public
\\server\share
```

Do not use string prefix checks:

```java
// Wrong: "/workspace/project-backup" also starts with "/workspace/project".
if (candidate.toString().startsWith("/workspace/project")) {
    // ...
}
```

Instead, use `Path` and `normalize()`, then `Path.startsWith(...)` to compare by **path components**:

```java
Path root = Path.of("/workspace/project/build/ant-owned")
                .toAbsolutePath().normalize();
Path dest = Path.of("/workspace/project/build/ant-owned/site")
                .toAbsolutePath().normalize();

if (!dest.startsWith(root) || dest.equals(root)) {
    throw new IllegalArgumentException("Destination is not an owned child");
}
```

The rule above handles lexical path cases like `..`, but is **not enough** to defend against symbolic links. If `site` is a symlink pointing to `/etc`, the string path appears inside `root` while the actual operation can access other data.

Moreover, if an operation's target must be **one fixed directory**, checking `equals(expectedDestination)` is stricter than a general `startsWith(root)` check. This lesson uses an explicit destination allowlist per operation.

### 4.2. Symbolic Links and Windows Junctions

Suppose:

```text
project/
└── build/
    └── ant-owned/
        └── site -> /home/user/documents
```

If an operation writes to `build/ant-owned/site` and follows the link, data is actually written outside the build zone. It is equally dangerous if a **subdirectory** inside `site` is replaced with a link pointing outside and `sync` or `unzip` writes into it.

Key precautions:

1. Check **every existing component** from project root to destination to detect symlinks/junctions.
2. Check **existing items inside the destination tree** before running the operation.
3. Do not follow symlinks when scanning resource collections unless truly needed, e.g. `followsymlinks="false"`.
4. Use a fresh output directory inside an isolated workspace when running in CI with external sources/archives.
5. Do not grant build tasks write access to sensitive data outside the output zone.

Checking before acting creates a **TOCTOU** time window: another process could swap a path between check time and Ant's write/delete. No simple XML preflight eliminates this race completely. For potentially adversarial inputs, isolate via OS accounts, containers, mounts, filesystem permissions, or descriptor-safe file operations.

### 4.3. Properties Can Be Overridden from the Command Line

Ant generally gives command-line user properties precedence over properties declared in `build.xml`:

```bash
ant -Doutput.dir=.. dangerous-target
```

Therefore:

```xml
<property name="output.dir" location="build/ant-owned"/>
```

is not proof that `output.dir` will always hold a safe value. A user can pass `-Doutput.dir=...`; an external script can also load properties from an untrusted file.

If the project must accept customizable paths, every path must be verified against an allow policy. If customization is unnecessary, use fixed directories and reject normalized values that do not match the permitted path.

## 5. Policy: An Allowlist of Three Distinct Paths

Let us establish:

| Operation Name | Sole Allowed Relative Path |
|---|---|
| `clean` | `build/ant-owned/scratch` |
| `sync` | `build/ant-owned/site` |
| `unpack` | `build/ant-owned/unpacked` |

Intent:

- `clean` may delete the **contents** of `scratch`.
- `sync` may only make `site` a mirror of `site-source`.
- `unpack` may only extract archives into `unpacked`.
- No operation may accept `build/ant-owned`, `build`, or repository root as its target.
- Any parameter override shifting a destination off the allowlist fails the build.
- If the destination path or an element inside it is detected as a symlink pointing elsewhere, the build halts before writing/deleting.

Properties can be declared in Ant to avoid repetition:

```xml
<property name="owned.root" location="build/ant-owned"/>
<property name="scratch.dir" location="${owned.root}/scratch"/>
<property name="site.dest" location="${owned.root}/site"/>
<property name="unpack.dest" location="${owned.root}/unpacked"/>
```

However, those properties only make **configuration readable**. Actual safety enforcement is performed by an independent validator that knows the exact three allowed paths.

## 6. Writing a Destination Validator in Java

Because Ant core does not provide a generic “destination must stay inside allowed root” attribute across all tasks, a small Java helper can validate before side-effecting operations.

The example uses **JDK 17+** and the Java source-file launcher: `java tools/CheckDestination.java ...` executes the source directly without compiling a class into `build/` prior to safety checks.

Create `tools/CheckDestination.java`:

```java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Map;

public final class CheckDestination {

    private static final Map<String, String> ALLOWED = Map.of(
        "clean", "build/ant-owned/scratch",
        "sync", "build/ant-owned/site",
        "unpack", "build/ant-owned/unpacked"
    );

    private CheckDestination() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: CheckDestination <project-root> <operation> <dest>"
            );
        }

        String relative = ALLOWED.get(args[1]);
        if (relative == null) {
            throw new IllegalArgumentException(
                "Unknown operation: " + args[1]
            );
        }

        Path project = Path.of(args[0]).toAbsolutePath().normalize();
        Path projectReal = project.toRealPath();

        Path expected = project.resolve(relative).normalize();
        Path actual = Path.of(args[2]).toAbsolutePath().normalize();

        // Reject changing destination even if it still sits inside build/.
        if (!actual.equals(expected)) {
            throw new IOException(
                "Rejected " + args[1] + " destination: " + actual
                + "; expected: " + expected
            );
        }

        // Check by Path components, not by string prefix.
        if (!actual.startsWith(project) || actual.equals(project)) {
            throw new IOException("Destination outside project");
        }

        // Reject symlinks or paths escaping root
        // across components that already exist on disk.
        Path current = project;
        for (Path segment : project.relativize(expected)) {
            current = current.resolve(segment);
            if (Files.isSymbolicLink(current)) {
                throw new IOException("Symbolic link in path: " + current);
            }
            if (Files.exists(current, LinkOption.NOFOLLOW_LINKS)) {
                if (!Files.isDirectory(
                        current, LinkOption.NOFOLLOW_LINKS)) {
                    throw new IOException(
                        "Existing path is not a directory: " + current
                    );
                }
                if (!current.toRealPath().startsWith(projectReal)) {
                    throw new IOException(
                        "Physical path escaped project: " + current
                    );
                }
            }
        }

        // Inspect existing contents inside the destination area.
        // Do not use FOLLOW_LINKS; reject any discovered link.
        if (Files.isDirectory(expected, LinkOption.NOFOLLOW_LINKS)) {
            Files.walkFileTree(expected, new SimpleFileVisitor<>() {
                @Override
                public FileVisitResult preVisitDirectory(
                        Path dir, BasicFileAttributes attrs)
                        throws IOException {
                    checkItem(dir, projectReal);
                    return FileVisitResult.CONTINUE;
                }

                @Override
                public FileVisitResult visitFile(
                        Path file, BasicFileAttributes attrs)
                        throws IOException {
                    checkItem(file, projectReal);
                    return FileVisitResult.CONTINUE;
                }
            });
        }

        System.out.println(
            "SAFE DESTINATION: " + args[1] + " => " + actual
        );
    }

    private static void checkItem(Path item, Path projectReal)
            throws IOException {
        if (Files.isSymbolicLink(item)) {
            throw new IOException("Link inside destination: " + item);
        }
        if (!item.toRealPath().startsWith(projectReal)) {
            throw new IOException("Path escaped project: " + item);
        }
    }
}
```

### 6.1. What Does This Validator Guarantee?

1. Accepts exactly three arguments: project root, operation name, destination path.
2. Each operation has one fixed destination in the `ALLOWED` table.
3. Compares paths after `toAbsolutePath().normalize()`.
4. Uses `toRealPath()` on existing paths to detect pointing elsewhere.
5. Rejects symlinks along path components leading to the destination and inside the existing destination tree.
6. On failure, the Java launcher returns a non-`0` exit code so Ant can halt.

Example running directly on a developer machine from repository root:

```bash
java tools/CheckDestination.java . sync build/ant-owned/site
```

A forbidden input:

```bash
java tools/CheckDestination.java . sync src/main/resources
```

The second command must be rejected because the path is not `build/ant-owned/site`.

### 6.2. Limitations to Understand

This is a **preflight guard for an operator-controlled workspace**, not a sandbox or defense against actors capable of modifying the filesystem concurrently. On Windows, junctions/reparse points differ from symbolic links and must be verified on the exact runtime used. If access rights and build data are genuinely adversarial, add OS-level sandboxing and separate execution accounts.

More importantly: a guard cannot protect if `build.xml` itself or helper code is modified by an untrusted source and then CI runs it with high privileges. CI must treat build scripts from pull requests as executable code, use minimal tokens, and withhold permissions to delete/send data outside the workspace.

## 7. Validating Archives Before Extraction

Even when `unpack.dest` is valid, the entry list inside the ZIP still needs checking. For ZIP sources that are not fully trusted, a straightforward policy can **reject**:

- Empty names, absolute paths, Windows drive prefixes, `\` characters, and `:` characters in names.
- `.` and `..` path components.
- Duplicate entry names after normalization (including case differences when Windows must be supported).
- Archives with too many entries or excessively large declared total uncompressed size.
- Filenames containing control characters or violating project naming conventions.

Create `tools/CheckArchive.java`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Enumeration;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;

public final class CheckArchive {
    private static final int MAX_ENTRIES = 5_000;
    private static final long MAX_ARCHIVE_BYTES = 64L * 1024 * 1024;
    private static final long MAX_ENTRY_BYTES = 64L * 1024 * 1024;
    private static final long MAX_TOTAL_BYTES = 256L * 1024 * 1024;

    private CheckArchive() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: CheckArchive <zip-path>"
            );
        }

        Path zipPath = Path.of(args[0]).toAbsolutePath().normalize();
        if (!Files.isRegularFile(zipPath)) {
            throw new IOException("Archive missing: " + zipPath);
        }
        if (Files.size(zipPath) > MAX_ARCHIVE_BYTES) {
            throw new IOException("Archive is too large");
        }

        long total = 0;
        int count = 0;
        Set<String> names = new HashSet<>();

        try (ZipFile archive = new ZipFile(zipPath.toFile())) {
            Enumeration<? extends ZipEntry> entries = archive.entries();

            while (entries.hasMoreElements()) {
                ZipEntry entry = entries.nextElement();
                count++;
                if (count > MAX_ENTRIES) {
                    throw new IOException("Too many ZIP entries");
                }

                String name = entry.getName();
                if (name.isEmpty()
                        || name.startsWith("/")
                        || name.indexOf('\\') >= 0
                        || name.indexOf(':') >= 0
                        || name.chars().anyMatch(c -> c < 32)) {
                    throw new IOException("Rejected ZIP name: " + name);
                }

                for (String component : name.split("/")) {
                    if (".".equals(component) || "..".equals(component)) {
                        throw new IOException(
                            "Traversal component: " + name
                        );
                    }
                }

                Path normalized = Path.of(name).normalize();
                if (normalized.isAbsolute() || normalized.startsWith("..")) {
                    throw new IOException("Unsafe ZIP path: " + name);
                }

                // Conservative duplicate-name rule for Windows compatibility.
                String key = normalized.toString().toLowerCase(Locale.ROOT);
                if (!names.add(key)) {
                    throw new IOException("Duplicate ZIP entry: " + name);
                }

                if (!entry.isDirectory()) {
                    long size = entry.getSize();
                    if (size < 0 || size > MAX_ENTRY_BYTES
                            || size > MAX_TOTAL_BYTES - total) {
                        throw new IOException(
                            "Entry size outside limit: " + name
                        );
                    }
                    total += size;
                }
            }
        }

        System.out.println(
            "ARCHIVE ACCEPTED: " + count
            + " entries, declared size=" + total
        );
    }
}
```

**Scope note:** the illustrative code scans **ZIP metadata** to apply initial bounds. It does not verify signatures or download integrity, does not guarantee extracted streams will consume only their declared byte counts, and does not validate complex traits such as ZIP symlinks, Unicode normalization, or other archive formats. For external files, combine source/checksum verification, sandbox resource limits, and application-level content verification.

If the archive comes from the network, accept it only from an explicit source, verify its SHA-256 digest or signature per release procedures, and never trust a file merely because its name ends in `.zip`.

## 8. Buildfile with Guards for Each Operation

Create `build.xml` at the project root:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-safe-io"
         default="safe-workflow"
         basedir=".">

    <!-- Three independent output zones. -->
    <property name="owned.root" location="build/ant-owned"/>
    <property name="scratch.dir" location="${owned.root}/scratch"/>
    <property name="site.dest" location="${owned.root}/site"/>
    <property name="unpack.dest" location="${owned.root}/unpacked"/>

    <!-- Guard running before delete. -->
    <target name="guard-clean">
        <exec executable="java" failonerror="true">
            <arg value="${basedir}/tools/CheckDestination.java"/>
            <arg value="${basedir}"/>
            <arg value="clean"/>
            <arg value="${scratch.dir}"/>
        </exec>
    </target>

    <!-- Clean scratch contents, keeping the root directory. -->
    <target name="clean-scratch" depends="guard-clean">
        <delete includeEmptyDirs="true"
                removeNotFollowedSymlinks="true"
                failonerror="true"
                verbose="true">
            <fileset dir="${scratch.dir}"
                     includes="**/*"
                     followsymlinks="false"
                     defaultexcludes="false"
                     erroronmissingdir="false"/>
        </delete>
    </target>

    <!-- Guard running before sync. -->
    <target name="guard-sync">
        <exec executable="java" failonerror="true">
            <arg value="${basedir}/tools/CheckDestination.java"/>
            <arg value="${basedir}"/>
            <arg value="sync"/>
            <arg value="${site.dest}"/>
        </exec>
    </target>

    <!-- Sync only into the build-owned site zone. -->
    <target name="sync-site" depends="guard-sync">
        <sync todir="${site.dest}"
              verbose="true"
              failonerror="true">
            <fileset dir="site-source"
                     followsymlinks="false"
                     erroronmissingdir="true"/>
        </sync>
    </target>

    <!-- Guard running before extraction. -->
    <target name="guard-unpack">
        <exec executable="java" failonerror="true">
            <arg value="${basedir}/tools/CheckDestination.java"/>
            <arg value="${basedir}"/>
            <arg value="unpack"/>
            <arg value="${unpack.dest}"/>
        </exec>
    </target>

    <!-- Scan entry names and declared sizes of each ZIP entry. -->
    <target name="check-archive">
        <exec executable="java" failonerror="true">
            <arg value="${basedir}/tools/CheckArchive.java"/>
            <arg value="${basedir}/archives/site-assets.zip"/>
        </exec>
    </target>

    <!-- Extract only after both guards succeed. -->
    <target name="unpack-assets"
            depends="guard-unpack,check-archive">
        <unzip src="archives/site-assets.zip"
               dest="${unpack.dest}"
               overwrite="true"
               stripAbsolutePathSpec="true"
               allowFilesToEscapeDest="false"/>
    </target>

    <!-- Illustrative entry point, does not touch the source tree. -->
    <target name="safe-workflow"
            depends="clean-scratch,sync-site,unpack-assets">
        <echo message="Safe output operations completed."/>
    </target>

</project>
```

This layout attaches a dedicated guard target via `depends` to every action. If a caller tries overriding a property:

```bash
ant -Dsite.dest=src/main/resources sync-site
```

`guard-sync` compares the received destination against the allowlisted path `build/ant-owned/site` and errors before `<sync>` deletes or copies anything.

**Note:** the buildfile demonstrates I/O commands; to run it end-to-end, create the Java source files and input directories/ZIP as described in the layout. If `site-source` is missing, `erroronmissingdir="true"` fails the sync target, preventing syncing against an empty source set and wiping the destination unintentionally.

### 8.1. Why Must the Guard Be Attached to the Exact Target?

This configuration is sound:

```xml
<target name="sync-site" depends="guard-sync">
    <sync todir="${site.dest}">
        <fileset dir="site-source"/>
    </sync>
</target>
```

The following configuration is insufficient:

```xml
<target name="safe-check" depends="guard-sync"/>
<target name="sync-site">
    <sync todir="${site.dest}">
        <fileset dir="site-source"/>
    </sync>
</target>
```

Because a user can invoke `ant sync-site` directly, bypassing `safe-check` in the dependency path. A safety rule must sit **directly on the execution path of the operation**, not solely on an umbrella target.

The same applies to `clean-scratch` and `unpack-assets`.

### 8.2. Why Is There No Single `clean` Target Deleting All of Build?

`build/ant-owned` holds different types of outputs. Deleting the shared root reduces control and can accidentally delete reports, caches, or artifacts used by another step. `clean-scratch` cleans only `scratch` contents; if `site` or `unpacked` needs cleaning, define **a separate policy, guard, and target**.

For systems permitting `clean-all`, implement it as an explicit task in a trusted environment with a fixed target list, rather than wiring a user-supplied property into `delete dir`.

### 8.3. When Is `delete dir` Acceptable?

`<delete dir="..."/>` can still be acceptable for an isolated directory created entirely by the build, provided **the path is verified**, contains no symlinks/junctions, no untrusted process modifies the filesystem concurrently, and the root directory itself does not need to be preserved.

However, for paths originating from external configuration, `fileset followsymlinks="false"` and link checks usually provide clearer boundaries. Choosing `fileset` does not eliminate all risk: the guard still needs to verify `fileset dir` itself and physical paths.

## 9. Scenarios to Block and Expected Outcomes

The following table can serve as a test suite when building a real pipeline. Never run hazardous cases against user data directories; create a **temporary fixture** repository.

| Scenario | Example Config/Input | Expected Result |
|---|---|---|
| Valid clean destination | `build/ant-owned/scratch` | Only scratch contents are processed |
| Accidental clean of repo root | `-Dscratch.dir=.` | Guard rejects, nothing deleted |
| Accidental clean of parent dir | `-Dscratch.dir=..` | Guard rejects |
| Similar-prefix destination | `build/ant-owned/site-backup` | Guard rejects as outside allowlist |
| Sync into source | `-Dsite.dest=src/main/resources` | Guard rejects |
| Sync with missing source | Delete/rename `site-source` in fixture | Build fails before sync wipes destination |
| Destination is outward symlink | `site` points elsewhere | Guard rejects |
| Symlink inside destination | `site/assets` points elsewhere | Guard rejects |
| Archive contains `../outside.txt` | Entry inside ZIP | Archive scanner rejects |
| Archive has absolute name | Entry `/outside.txt` | Archive scanner rejects |
| Archive has too many entries | Exceeds `MAX_ENTRIES` | Archive scanner rejects |
| ZIP too large | Exceeds per-file or total declared size limit | Archive scanner rejects |
| Normal archive | Entries `assets/logo.svg`, `index.html` | Extracted into unpacked zone |
| Guard bypassed | Calling side-effecting target directly without `depends` | Fix dependency; must not be considered safe design |

A fixture test procedure can run in order:

1. Create a temporary tree with `site-source`, `archives/site-assets.zip`, and the three target zones.
2. Place a “sentinel” file **outside** `build/ant-owned`.
3. Run the valid command and verify the sentinel is unchanged.
4. Use `-D...` to point each destination outside the allowlist; commands must fail **before writing/deleting**.
5. Create a symlink inside the fixture's destination zone; the guard must detect and reject it.
6. Test input ZIPs with traversal names or oversized limits; archive preflight must halt.
7. Re-run with valid inputs and verify generated artifacts appear in the right destination.

When testing deletions, place sentinels only inside isolated fixture directories and never use important files. The goal is proving boundaries hold without creating real risk.

## 10. Subtle Issues: String Checks, Normalization, and Physical Paths

There are three distinct levels of control:

| Method | What It Checks | What It Cannot Guarantee Alone |
|---|---|---|
| `String.startsWith(...)` | Character prefix | Directory boundaries, `..`, symlinks |
| `Path.toAbsolutePath().normalize()` + `Path.startsWith()` | Component-wise lexical boundary, `.` and `..` | Symlinks, junctions, path changes after check |
| `Path.toRealPath()` on existing paths | Existing physical path, many link types | Non-existent destination, race conditions, OS permissions |

Consequently, a new non-existent path must be checked across **every existing ancestor**. Calling `toRealPath()` on the full `dest` before creating the directory will throw because `dest` does not exist yet; ignoring that error and allowing everything is unsafe too.

Additional subtleties:

- **Case sensitivity:** Linux is usually case-sensitive; Windows usually is not. If policy must support both, check collisions at the archive/input layer.
- **UNC/network shares:** A path may reside on another share or mount even if it looks normal; verify physical targets and restrict permissions.
- **Mounts/bind mounts:** Not every redirection appears as `Files.isSymbolicLink`. Malicious mounts or filesystem configs outside build control require OS-level protections.
- **Hard links:** Multiple names can point to the same inode; link controls and permissions still matter on overwrites.
- **Absolute paths created by mappers:** A mapper can rename ZIP entries to another location. Never use untrusted mappers; if a custom mapper is used, validate post-mapping paths.
- **Filename validity across OSes:** Names valid on Linux can fail or behave ambiguously on Windows. Portable filename conventions reduce cross-platform build risks.

Never claim that “normalizing the path” makes an I/O operation completely safe. Lexical checking is the first layer, not the whole policy.

## 11. If Custom Destination Paths Must Be Accepted from Users

Some builds must accept a destination directory from CI or the command line, such as an artifact output path. There are three policies:

### Policy A: Fixed Destinations — Recommended for Delete/Sync Operations

```text
clean  -> build/ant-owned/scratch
sync   -> build/ant-owned/site
unpack -> build/ant-owned/unpacked
```

No customizable destination parameter. Even if an Ant property is overridden, the guard verifies against the fixed path.

### Policy B: Child Destination Inside an Allowed Root

For example, permitting multiple build IDs under `build/ant-owned/jobs/<id>`. Validate:

- `id` belongs to an allowed character set (e.g., ASCII letters/digits/hyphens/underscores).
- `id` is non-empty, contains no `.`, `..`, path separators, or absolute paths.
- After `normalize()`, the entire destination is a **direct child** or at the exact permitted depth under root.
- No symlinks/junctions or redirecting ancestors exist.
- Delete commands cannot receive the root itself.
- Build ID does not collide with another job's output zone.

Using `dest.startsWith(root)` alone is insufficient if the user can select `root` itself or sensitive directories inside `root`. Validate the path structure and exact directory depth.

### Policy C: Completely Arbitrary Destinations — Avoid for Destructive Operations

If writing to an arbitrary path is required, it is very hard to guarantee the program will not delete or overwrite user data. In that case, separate **artifact generation** from **delete/sync**: generate artifacts inside a validated build zone, then use a separate copy/publish step with appropriate constraints and privileges.

Never share a single parameter like `-Doutput.root=/anything` across `delete`, `sync`, and `unzip`.

## 12. Safety in CI/CD

CI frequently runs builds on machines with multiple workspaces, caches, or artifact directories. Good configuration limits blast radius when a buildfile has bugs.

### 12.1. Use a Separate Workspace per Job

```text
ci-runner/
├── job-101/
│   └── repo/build/ant-owned/
├── job-102/
│   └── repo/build/ant-owned/
└── shared-cache/                # build job has no delete permission
```

Each job has its own sources and output zones. Never let `sync` share one `todir` between two jobs, as each can delete files the other just created.

### 12.2. Run with Least Privilege

- Use non-administrator/non-root accounts whenever possible.
- Do not mount personal home directories, SSH keys, tokens, or Production data into verification jobs that do not need them.
- Restrict write permissions to the dedicated workspace and permitted artifact paths.
- Supply secrets only to gated release steps, never to Ant jobs processing untrusted sources.
- For untrusted archives, use containers or sandboxes limiting network, disk space, CPU, and memory.

**Preflight does not replace permissions.** When a build process lacks permission to delete external directories, the impact of a mistake is sharply bounded even if a guard fails.

### 12.3. Observe Before Acting

`verbose="true"` on certain tasks shows which files are processed, but it is **not a dry-run**: the operation still makes real changes. Ant core provides no universal “preview all changes, write nothing” flag across `delete`, `sync`, and `unzip`.

To inspect projected impact before syncing or deleting, list source/destination entries in a separate script, compare on a fixture, and log; only then run the real operation on the controlled zone. For critical changes, output to a fresh staging directory first and publish/promote only after inspecting artifacts.

### 12.4. Recommended Workflow

```mermaid
flowchart TD
    A["Checkout in isolated workspace"] --> B["Initialize pinned toolchain"]
    B --> C["Verify ownership and destinations"]
    C --> D["Inspect archive/sources"]
    D --> E{"Preflight passed?"}
    E -->|No| X["Fail CI"]
    E -->|Yes| F["Ant delete / sync / unzip in owned dir"]
    F --> G["Verify artifacts"]
    G --> H{"Artifacts valid?"}
    H -->|No| X
    H -->|Yes| I["Store or publish artifacts in separate step"]
```

With unreviewed code, build jobs must treat `build.xml`, scripts, and Java helpers inside the repo as executable code. Blocking paths solely via a Java snippet in the same repo is insufficient if an actor can edit that Java snippet itself.

## 13. Configurations to Avoid and Safer Alternatives

| Risky Configuration | Why Is It Dangerous? | Safer Approach |
|---|---|---|
| `<delete dir="."/>` | Deletes repository root | Clean only build zone with allowlist |
| `<delete dir="${output.dir}"/>` with free-form property | CLI can change destination | Preflight checks exact destination |
| `<sync todir="src/main/resources">` | Can delete source files absent from sync source | Sync into `build/ant-owned/site` |
| `<sync todir="${dest}">` without checking source | Empty fileset can wipe destination data | `erroronmissingdir="true"` and input checks |
| `<unzip dest="${basedir}">` | Overwrites repository files | Extract into isolated staging zone |
| Filtering entries only via `patternset` | File filters do not replace post-mapping path checks | Add metadata checks and escape protection |
| Using only `Path.normalize()` | Fails to detect symlinks | Check physical paths, links, and OS permissions |
| Using `quiet="true"` for mandatory deletions | Can hide deletion failures | `failonerror="true"` and proper logging |
| Treating `verbose="true"` as a preview | Command still writes/deletes for real | Use custom dry-runs or staging |
| Sharing one directory across jobs | Races, jobs delete each other's outputs | Dedicated workspace per job |
| Trusting archives by filename extension | ZIP can contain abnormal entries | Scan entries, verify source, limit resources |

An easily overlooked detail: in Ant, `<delete>` and `<sync>` can finish executing before any post-check target runs. Therefore, checking paths **after** the task completes has zero preventive value; guard steps must be wired via `depends` or run before the task inside the target itself.

## 14. Exercises

### Exercise 1: Test Misconfigured Destinations Safely with a Fixture

Create the example repository with isolated output zones. Run in sequence:

```bash
# Valid
ant -f build.xml clean-scratch

# Must be rejected
ant -f build.xml -Dscratch.dir=.. clean-scratch

# Must be rejected
ant -f build.xml -Dsite.dest=src/main/resources sync-site

# Must be rejected
ant -f build.xml -Dunpack.dest=. unpack-assets
```

Record the error messages from the helper and Ant's exit codes. Verify no source files were altered in the fixture.

### Exercise 2: Verify Physical Paths

In a temporary workspace, create `build/ant-owned/site` as a symbolic link pointing to another test directory. Run `sync-site` and observe the guard rejecting before Ant syncs. Next, test a symbolic link **located inside** `site` if the OS permits.

Use only test directories you created; never use real user directories.

### Exercise 3: Create a ZIP with Traversal Names

Create a fixture ZIP containing a normal entry `assets/image.txt` and an invalid entry `../outside.txt`. Run `check-archive` to confirm it rejects the archive. Then fix the archive to contain only valid names and observe the preflight outcome change.

On Windows, add a case with backslashes or drive letters to see why portable naming rules are necessary.

### Exercise 4: Compare `sync` and `copy` Behavior

Create two files at the destination: one present in the source, one present only at the destination. Run `copy` and `sync` on **two separate fixture copies**, then compare remaining files. Explain when to use `copy` instead of `sync` to avoid unintended data deletion.

### Exercise 5: Add Per-Job Policies for Multiple Jobs

Suppose a pipeline has jobs `job-a` and `job-b`. Design output paths for each job under `build/ant-owned/jobs/`, disallowing any job from choosing `..`, `jobs/` itself, or the other job's name. Explain how to check path components, ownership, and collisions.

### Completion Criteria

After the exercises, learners should be able to explain:

- The difference between deleting a directory tree with `delete dir` versus deleting via `fileset`.
- Why `sync` can delete destination files even when the author only expected copying.
- The two extraction boundaries: **destination `dest`** and **name/path of each archive entry**.
- The roles of `normalize()`, `toRealPath()`, symlink checks, and exact allowlists.
- Why path validation must run **before** the operation and cannot replace operating system permissions.

## 15. References

- [Apache Ant Manual — Delete](https://ant.apache.org/manual/Tasks/delete.html): `dir`/`fileset` forms, `failonerror`, symlinks, and related attributes.
- [Apache Ant Manual — Sync](https://ant.apache.org/manual/Tasks/sync.html): destination data deleted if not selected by source; `preserveintarget`.
- [Apache Ant Manual — Unzip / Untar / Unjar](https://ant.apache.org/manual/Tasks/unzip.html): `dest`, `stripAbsolutePathSpec`, `allowFilesToEscapeDest`, and mappers.
- [Apache Ant Manual — FileSet](https://ant.apache.org/manual/Types/fileset.html): patterns, default excludes, and `followsymlinks`.
- [Oracle Java — Path](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html): `normalize()`, `toRealPath()`, and `startsWith()`.
- [Oracle Java — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): symlink checks, walking directory trees, and file attributes.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): traversal risks and prevention practices.

**Principle for real projects:** establish output zones with clear ownership, bind each Ant operation to its **exact permitted destination**, and verify links/physical paths and data sources before running. In environments with untrusted data, add operating-system-level restrictions so a configuration error or race cannot turn into deletions, overwrites, or extractions outside the workspace.
