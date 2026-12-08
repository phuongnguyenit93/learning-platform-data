# Managing Timestamps, Element Ordering, and Archive Metadata in Apache Ant

## 1. Why Are Archives a Crucial Part of Reproducible Builds?

A build is called **reproducible** when the same source code, the same input data, and the same tool configuration produce **the exact same sequence of bytes** at the output. With Apache Ant, successful compilation and identical contents inside files are not enough to guarantee two `.zip`, `.jar`, `.war`, `.ear`, or `.tar` files are identical.

Suppose two runs both package:

```text
release.zip
├── README.md
├── config/app.properties
└── lib/core.jar
```

Even when the contents of all three files are unchanged, the SHA-256 hash of `release.zip` can still differ. The cause usually lies in **metadata per element (archive entry)** or how the archive byte stream is written:

| Source of Divergence | Typical Symptom | Control Direction |
| --- | --- | --- |
| Modification time (mtime) | Same contents, but timestamps stored in ZIP/JAR change | Set a fixed timestamp for entries |
| Entry ordering | Same file list, but positions inside ZIP/TAR differ | Sort inputs by deterministic rules |
| Entry paths and names | Sometimes `./config/a.txt`, other times `config/a.txt` | Normalize relative paths and prefixes |
| Duplicate entries | Two `fileset`s both produce `config/app.properties` | Detect and reject duplicates |
| File permissions | Unix modes `0644`/`0755` differ | Declare permissions on `zipfileset`/`tarfileset` |
| User and group | TAR header records different UID/GID or user names | Pin UID, GID, username, and group |
| Format-specific metadata | JAR manifest, ZIP comment, extra fields, Zip64 | Generate metadata from static configuration |
| Archiving toolchain | Different Ant/JDK version, compression level, or header writing | Pin tool versions and compression parameters |

Key distinction:

- **Identical after extraction** means the unpacked files are identical.
- **Byte-identical archive** means all headers, metadata, entry order, compressed data, and trailing records are identical.
- **Reproducible builds** require the second condition when the archive itself is the distributed artifact compared via checksums, signatures, or software supply-chain traceability.

The sections below focus on Ant's built-in tasks and resource collections, then combine them into a verifiable packaging configuration.

## 2. Timestamps: Values Stored in Archives Differ from File Times on Disk

### 2.1. ZIP/JAR Stores Timestamps at Two-Second Resolution

`<zip>` and `<jar>` use the ZIP format; JAR is essentially a ZIP variant with specific manifest rules. DOS-style timestamps in ZIP have a **2-second** resolution. For example, a source timestamp at an odd second may be rounded when stored in an archive.

Ant provides the `roundup` attribute for the ZIP family of tasks:

| Setting | Meaning | Notes |
| --- | --- | --- |
| `roundup="true"` (default) | Rounds timestamp up to the next even two-second mark | Helps avoid some unnecessary repackaging due to mtime checks |
| `roundup="false"` | Rounds down to the even two-second mark | If source mtime still drives update checks, the archive may be seen as out of date on the next run |

`roundup` **does not turn arbitrary timestamps into fixed timestamps**. It only determines rounding direction. For deterministic output bytes, you must specify the timestamp written for every entry.

Beyond resolution, there is also **timezone**. Some ZIP writers/extractors interpret times in local time, whereas other tools apply timezone conversion. Thus, two machines at the exact same UTC instant but with different timezone configurations can still produce or display different metadata. When verifying reproducibility across machines, unify the Java/Ant process timezone, typically to UTC.

### 2.2. Preferred Approach Since Ant 1.10.2: `modificationtime`

Since **Apache Ant 1.10.2**, ZIP-family tasks support `modificationtime` to assign **the same modification timestamp to all written entries**. The value can be:

- Milliseconds since the Unix epoch `1970-01-01T00:00:00Z`.
- An ISO 8601 timestamp string, ideally with an explicit timezone such as `Z`.

Simple example:

```xml
<zip destfile="build/release.zip"
     basedir="payload"
     modificationtime="2024-01-01T00:00:00Z"
     roundup="false"
     update="false"/>
```

In this example, every newly written entry receives the same selected mtime. `2024-01-01T00:00:00Z` lies on an even two-second boundary so rounding direction does not affect it. Choose a value valid for traditional ZIP formats (avoid dates before 1980), meaningful for the release process, and always passed consistently.

A common convention in the reproducible builds ecosystem is `SOURCE_DATE_EPOCH`, which represents a release instant in **seconds** since the Unix epoch. Careful: when passing a numeric value to `modificationtime`, Ant expects **milliseconds**; you must multiply seconds by 1,000. Do not copy the raw seconds value into a numeric `modificationtime`, or the resulting date will be near 1970.

Using a fixed timestamp for metadata **does not mean** discarding release version information. Versions should be recorded in the artifact name, manifest, or metadata files generated from deterministic inputs, rather than implicitly using the build machine's clock.

### 2.3. Legacy Ant: Normalizing mtime on a Copy Before Packaging

If the Ant version lacks `modificationtime`, you can create a staging directory, copy files into it, and use `<touch>` to set mtimes before packaging:

```xml
<target name="stage-legacy">
    <delete dir="build/stage" quiet="true"/>
    <mkdir dir="build/stage"/>

    <copy todir="build/stage">
        <fileset dir="payload"/>
    </copy>

    <!-- 2024-01-01T00:00:00Z, in milliseconds -->
    <touch millis="1704067200000">
        <fileset dir="build/stage"/>
    </touch>
</target>

<target name="zip-legacy" depends="stage-legacy">
    <delete file="build/release.zip" quiet="true"/>
    <zip destfile="build/release.zip"
         basedir="build/stage"
         roundup="false"
         update="false"
         duplicate="fail"/>
</target>
```

Operating on a copy avoids altering source file mtimes that dependency-checking systems or IDEs may rely on. `<touch>` depends on the filesystem's ability to store mtime; maintain the same timezone and verify time precision when deploying across operating systems. This approach also addresses only timestamps, not entry ordering and other metadata.

### 2.4. Entry Timestamps Are Not the ZIP File's Own Timestamp

The operating system also stores an mtime on the **outer `release.zip` file itself**. This value is usually the wall-clock time when Ant wrote the file. Two ZIP files can have identical SHA-256 hashes even if the mtimes of the ZIP files on disk differ. When evaluating reproducibility, compare the **byte contents of the artifact** and the metadata **inside** it; do not draw conclusions from the output file's "Date modified" column.

## 3. Controlling Element Ordering in Archives

### 3.1. Identical File Sets Can Still Differ in Order

ZIP and TAR store entries sequentially in a byte stream. Suppose two archives both contain these three names:

```text
config/app.properties
lib/core.jar
README.md
```

If the actual order is `README.md → lib/core.jar → config/app.properties` on run one and `config/app.properties → README.md → lib/core.jar` on run two, the overall artifacts can have different hashes even though extracting them yields identical contents.

File discovery order can depend on resource collections, directory scanners, declaration order of `fileset`s, or how existing archives are merged. Do not rely on incidental filesystem ordering when byte-level reproducibility is the goal.

### 3.2. Using `<sort>` with the `name` Comparator

Ant supports `<sort>` on resource collections and a name comparator from the namespace `org.apache.tools.ant.types.resources.comparators`. The `<zip>` task accepts nested resource collections.

```xml
<zip destfile="build/release.zip"
     modificationtime="2024-01-01T00:00:00Z"
     duplicate="fail">
    <sort xmlns:rcmp="antlib:org.apache.tools.ant.types.resources.comparators">
        <fileset dir="payload" includes="**/*"/>
        <rcmp:name/>
    </sort>
</zip>
```

`<sort>` orders resources by name instead of depending on the order returned by the source. Maintain consistent relative path formatting, because the names used for sorting can change if `basedir`, `prefix`, or path mappers change. If a small list requires a fixed business order, `<filelist>` is also an option to declare ordering explicitly.

When merging multiple ZIP/JAR archives, pay attention to both the order of **input archives** and the order of **entries within each archive**. Simply sorting outer `*.zip` filenames does not mean the extracted/merged entries inside are normalized.

### 3.3. Normalizing Names and Input Scope

A reproducible packaging configuration typically has:

1. A defined input root directory, such as `payload/`, so entries use relative paths.
2. Explicit `includes`/`excludes` rules to avoid accidentally pulling in temp files, logs, IDE files, or artifacts from a previous run.
3. Entry names using ZIP-style paths with `/` separators, containing no absolute paths or build-host-specific details.
4. A clear policy for handling duplicate entry names.

Example:

```xml
<zip destfile="build/release.zip" duplicate="fail">
    <sort xmlns:rcmp="antlib:org.apache.tools.ant.types.resources.comparators">
        <fileset dir="payload"
                 includes="**/*"
                 excludes="**/*.tmp,**/*.log,**/.DS_Store"
                 followsymlinks="false"/>
        <rcmp:name/>
    </sort>
</zip>
```

`followsymlinks="false"` prevents accidentally traversing symbolic links inside a `fileset`. If the product genuinely requires symbolic links, design packaging and verification specifically for them: link support in ZIP differs from TAR and depends on consuming tools.

**Duplicate entry names:** for `<zip>` and `<jar>`, the default value of `duplicate` is `add`, meaning multiple entries with the same path may be retained. Different ZIP readers may handle duplicate entries differently. When building release artifacts, `duplicate="fail"` is generally safer than `preserve` (keep the first) or `add` (add all).

## 4. Normalizing Metadata Beyond Timestamps

### 4.1. What Do the Formats Store?

| Format | Notable Metadata | Handling in Ant |
| --- | --- | --- |
| ZIP | Entry name, mtime, compression method, Unix permissions (if written), comment, extra fields, Zip64 | `<zip>`, `<zipfileset>`, and ZIP task attributes |
| JAR | ZIP metadata plus `META-INF/MANIFEST.MF`; may add service descriptors, index | `<jar>` inherits most ZIP capabilities; manage the manifest |
| WAR/EAR | ZIP/JAR metadata plus application layout, descriptors, libraries | `<war>`/`<ear>`; control packaging tree and metadata similarly |
| TAR | Mtime, name, permissions, UID/GID, username/group, entry type, header format | `<tar>` and `<tarfileset>` |
| TAR.GZ | Everything in TAR plus gzip stream encoding | Normalize TAR first; pin compression settings and tool version |

**Note on permissions:** plain `basedir`/`fileset` does not guarantee carrying Unix permissions from the source OS into a ZIP as intended. For files needing the execute bit, declare modes explicitly via `<zipfileset>` or `<tarfileset>`.

### 4.2. Declaring Explicit Permissions for ZIP

```xml
<zip destfile="build/app.zip"
     modificationtime="2024-01-01T00:00:00Z"
     duplicate="fail"
     encoding="UTF8">
    <zipfileset dir="payload/bin"
                prefix="bin"
                includes="**/*"
                filemode="755"
                dirmode="755"/>
    <zipfileset dir="payload/config"
                prefix="config"
                includes="**/*"
                filemode="644"
                dirmode="755"/>
</zip>
```

Here, executables in `bin/` receive mode `755`, configuration files in `config/` receive mode `644`, and directories are assigned `755`. `filemode` and `dirmode` are **three-digit** octal strings. Ensure non-overlapping sources do not emit identical entry names; the snippet above illustrates permissions and prefixes, while a complete build still needs unified entry ordering, inputs, and rebuild conditions.

If there is no requirement to preserve empty directories or directory metadata, `filesonly="true"` on `<zip>` can omit directory entries and reduce sources of variation. Conversely, do not use that option if directory entries or empty directories are part of the product.

### 4.3. Other Metadata Affecting Bytes

- **Entry name encoding:** For ZIPs containing Vietnamese or non-ASCII names, set `encoding="UTF8"` and keep UTF-8 flags consistent. Differences in encoding or Unicode extra fields can change archive bytes even when displayed names look identical.
- **Comment:** If using the ZIP `comment` attribute, its content must be fixed, without embedding timestamps, hostnames, or builders.
- **Compression:** Keep `compress`, `level`, `keepcompression`, and Ant/JDK versions constant. Identical input data does not guarantee identical compressed streams across every library version.
- **Zip64:** `zip64Mode` affects extended headers. `never` is suitable only when you are certain the archive stays within classic ZIP limits; `as-needed` is safer for large archives, provided it is configured consistently.
- **Merging archives:** `<zipfileset src="...">` or `<zipgroupfileset>` can carry over source entry metadata. Control the input archives themselves as well as permissions, compression, and duplicate policies.
- **JAR manifest:** Avoid writing `Build-Time`, builder username, checkout path, unpinned commit IDs, or current wall-clock values. Manifest ordering, line endings, and content affect JAR bytes. `<jar>` can generate a default manifest, so pin Ant/JDK when comparing across machines.

## 5. Complete Example: Creating a ZIP with Stable Inputs and Metadata

Suppose the project has this structure:

```text
demo/
├── build.xml
└── payload/
    ├── README.txt
    ├── config/
    │   └── app.properties
    └── data/
        └── sample.csv
```

The goal is to create `build/output/release.zip`; identical `payload/` contents will produce identical output bytes when run in a pinned Ant/JDK environment. This example uses **Ant 1.10.2 or later**.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="reproducible-zip" default="dist" basedir=".">
    <property name="payload.dir" location="payload"/>
    <property name="output.dir" location="build/output"/>
    <property name="archive.mtime" value="2024-01-01T00:00:00Z"/>

    <target name="dist">
        <mkdir dir="${output.dir}"/>

        <!-- Force rewriting the artifact each time to avoid incremental
             decisions based on the old ZIP file's mtime. -->
        <delete file="${output.dir}/release.zip" quiet="true"/>

        <zip destfile="${output.dir}/release.zip"
             modificationtime="${archive.mtime}"
             roundup="false"
             update="false"
             filesonly="true"
             duplicate="fail"
             whenempty="fail"
             encoding="UTF8"
             useLanguageEncodingFlag="true"
             createUnicodeExtraFields="never"
             level="6"
             zip64Mode="never">

            <sort xmlns:rcmp="antlib:org.apache.tools.ant.types.resources.comparators">
                <fileset dir="${payload.dir}"
                         includes="**/*"
                         excludes="**/*.tmp,**/*.log,**/.DS_Store"
                         followsymlinks="false"/>
                <rcmp:name/>
            </sort>
        </zip>
    </target>
</project>
```

Run in the directory containing `build.xml`:

```bash
ant -version
ant dist
```

Deliberate choices in this configuration:

1. `payload.dir` fixes the root directory; `output.dir` sits outside `payload` so the artifact does not package itself.
2. `modificationtime` pins internal timestamps; `roundup="false"` pairs with an even two-second boundary.
3. `<sort>` with `<rcmp:name/>` sorts resources by name.
4. `duplicate="fail"` fails early if duplicate entry paths occur.
5. `filesonly="true"` omits directory entries when the product does not need them; change this policy if empty directories must be stored.
6. `encoding="UTF8"` and the Unicode options clarify entry-name conventions.
7. `level="6"` fixes the compression level; `zip64Mode="never"` applies only to this small data example. For large packages, pick an appropriate and consistent Zip64 policy.
8. `<delete>` before `<zip>` forces artifact recreation. Otherwise, the "target is up to date" check could cause Ant to skip rewriting, masking metadata configuration changes.

If executable permissions must be preserved, you can replace input selection with `zipfileset` elements specifying `filemode`. In that case, re-evaluate entry ordering and directory metadata; do not apply `filesonly="true"` if the structure requires directory entries.

## 6. Applying to JAR, WAR, and EAR

`<jar>` inherits the ZIP mechanism, so it also supports `modificationtime` (since Ant 1.10.2) and related attributes. For JARs, in addition to `.class` files, you must manage `META-INF/MANIFEST.MF`.

Illustrative example:

```xml
<target name="package-jar">
    <mkdir dir="build/libs"/>
    <delete file="build/libs/demo.jar" quiet="true"/>

    <jar destfile="build/libs/demo.jar"
         modificationtime="2024-01-01T00:00:00Z"
         roundup="false"
         duplicate="fail"
         update="false"
         index="false"
         encoding="UTF8">
        <manifest>
            <attribute name="Main-Class" value="demo.Main"/>
            <attribute name="Implementation-Version" value="1.0.0"/>
        </manifest>
        <sort xmlns:rcmp="antlib:org.apache.tools.ant.types.resources.comparators">
            <fileset dir="build/classes" includes="**/*.class"/>
            <rcmp:name/>
        </sort>
    </jar>
</target>
```

This assumes `build/classes` was produced by a compilation step with stable inputs. If `.class` bytes differ due to the JDK, compiler, classpath order, or generated source code, ZIP normalization alone cannot make the JARs match. `Implementation-Version` must come from a fixed release value. Keep the same Ant/JDK versions because default manifests or tool-generated metadata can change between versions.

For `<war>` and `<ear>`, the same principles apply: pin timestamps and the ordering of components, descriptors, dependencies, manifests, permissions, and encoding settings. Note that specific structures such as `WEB-INF/` or `META-INF/application.xml` must be preserved; do not arbitrarily strip directory entries or alter paths just to achieve matching hashes.

## 7. TAR: Owner Metadata and Permissions Require Special Handling

TAR can store username, group, UID/GID, and mode, in addition to mtime. In Ant, `<tarfileset>` lets you declare these values:

```xml
<tar destfile="build/output/release.tar"
     longfile="posix"
     compression="none">
    <tarfileset dir="build/stage"
                prefix="release"
                username="root"
                group="root"
                uid="0"
                gid="0"
                filemode="644"
                dirmode="755"/>
</tar>
```

This example assumes `build/stage` is a staging directory whose mtimes have already been normalized. `username` differs from `uid` and `group` differs from `gid`: declare both pairs when consistent metadata is required. Executable files need a separate `tarfileset` using `filemode="755"`, while excluding them from the `644` group so they do not appear twice.

Unlike the ZIP task family, `<tar>` has no corresponding `modificationtime` attribute in the task documentation. A practical approach is to copy into staging and run `<touch>` before building the TAR. `longfile="posix"` selects PAX handling for long paths; keep this choice consistent across builds. If producing `.tar.gz`, also account for gzip stream metadata and compression behavior.

In particular, Ant `<tar>` can emit the same entry name multiple times if resource collections overlap. Setting permissions per group does not automatically guarantee unique names; design mutually exclusive groups and inspect entry order in the output TAR.

## 8. Verifying Reproducibility Using Checksums and Metadata

Suppose you saved the `build.xml` example from Section 5 and have the `payload/` directory. Run packaging twice and capture the hash immediately after each run:

**On Linux/macOS:**

```bash
ant dist
sha256sum build/output/release.zip

ant dist
sha256sum build/output/release.zip
```

On macOS, if `sha256sum` is unavailable, you can use `shasum -a 256 build/output/release.zip`.

**On PowerShell (Windows):**

```powershell
ant dist
Get-FileHash -Algorithm SHA256 build/output/release.zip

ant dist
Get-FileHash -Algorithm SHA256 build/output/release.zip
```

Both hash values must match. For a stronger check, build from **two separate clean checkout directories** at the same revision, with the same Ant/JDK versions and inputs; then compare hashes. Re-running twice in the same directory is insufficient to detect dependencies on checkout paths or leftover files from previous builds.

You can list entries using standard tools:

```bash
# List in the order entries appear in the ZIP
unzip -Z -1 build/output/release.zip

# Details on timestamps, method, and size (varies by unzip version)
unzip -l build/output/release.zip

# For JAR
jar tf build/libs/demo.jar

# For TAR
tar -tvf build/output/release.tar
```

These commands are primarily for inspection; they do not replace byte comparison. If hashes differ, use binary analysis tools such as `zipinfo -v` or `diffoscope`, when available, to pinpoint whether the difference is in timestamps, entry order, extra fields, manifest, or compressed data.

### Root-Cause Isolation Table

| Symptom | First Cause to Inspect | Fix |
| --- | --- | --- |
| Hash changes on every build, unpacked contents unchanged | Entry mtime uses current clock; dynamically generated metadata | Use `modificationtime`, remove dynamic timestamps from manifests |
| Hash differs between machine A and B | Timezone, Ant/JDK version, encoding, compression behavior | Keep build environment consistent; inspect individual entries |
| Entry list matches, order differs | Source ordering or merging multiple filesets/archives | Use `<sort>` by name; control merge source order |
| Scripts lose execute permissions | Used plain `fileset`, or unzip did not restore mode | Declare `zipfileset filemode`/`tarfileset filemode`; check extractor |
| Ant does not recreate archive after config changes | Incremental mtime check deems artifact up to date | Delete artifact before packaging or redesign dependencies |
| Two entries have the same name | Overlapping sources; ZIP default `duplicate="add"` | Set `duplicate="fail"` and eliminate overlaps |
| TAR differs despite identical mtimes | UID/GID, user/group, mode, order, long-file header | Pin `tarfileset` fields and TAR format |
| ZIP differs only for large packages | Zip64/extra fields handling | Pin `zip64Mode` according to needs and tool version |

## 9. Limitations to Understand

**Controlling archive metadata is a necessary condition, not the entirety of reproducible builds.** Every byte of input files must still be stable. For instance: Java compilation can depend on JDK version; config files may embed absolute paths; code generators may write the current time; unpinned dependencies may be downloaded; line endings may differ between Windows and Linux.

Also do not confuse `update="false"` with "always rebuild from scratch." Under Ant's incremental mechanism, an existing artifact may still be treated as up to date; that is why the reproducible packaging example deletes the artifact before creating it. ZIP entry timestamps having two-second resolution also make mtime comparisons more sensitive.

For byte comparison **across multiple machines**, a reliable pipeline must simultaneously unify:

1. **Inputs:** same revision, dependencies, and generated files prior to packaging.
2. **Archive contents:** same path list, contents, order, and duplicate-entry rules.
3. **Archive metadata:** same mtime, permissions, owner/group (for TAR), manifest, encoding, extra fields, and Zip64 policy.
4. **Tools:** same Ant version, JDK, compression libraries, compression options, and timezone.
5. **Process:** package from a clean state, then compare artifact checksums.

## 10. Self-Check Exercises

1. Create the three files in `payload/` as in Section 5 and run `ant dist` twice. Record the SHA-256 hashes.
2. Modify only the **mtime of a source file** (without changing its content), then run `ant dist`. With fixed `modificationtime` and an identical environment, the ZIP hash is expected to remain unchanged.
3. Add a new file to `payload/config/`, repackage, and observe the entry list. The hash must change because **the input set changed**.
4. Create two `zipfileset`s mapping to the same entry name and test `duplicate="fail"`. Observe the error to see why early conflict detection matters.
5. Create a JAR with a manifest recording the current time; compare hashes between two builds. Replace that field with a fixed value while normalizing timestamps and ordering, then test again.

Core takeaway of this lesson: in Apache Ant, treat **an archive as a data structure with metadata and ordering**, not just "a bag of files." A reproducible artifact requires both stable **content bytes** and a stable **archive representation**.

## References

- [Apache Ant — Zip task](https://ant.apache.org/manual/Tasks/zip.html): `modificationtime`, `roundup`, `duplicate`, encoding, compression, Zip64.
- [Apache Ant — Jar task](https://ant.apache.org/manual/Tasks/jar.html): JAR manifest and attributes inherited from ZIP.
- [Apache Ant — ZipFileSet](https://ant.apache.org/manual/Types/zipfileset.html): `filemode`, `dirmode`, `prefix`, `fullpath`.
- [Apache Ant — Resources](https://ant.apache.org/manual/Types/resources.html): `<sort>` and the `name` comparator.
- [Apache Ant — Touch task](https://ant.apache.org/manual/Tasks/touch.html): modifying mtime on files or resource collections.
- [Apache Ant — Tar task](https://ant.apache.org/manual/Tasks/tar.html) and [TarFileSet](https://ant.apache.org/manual/Types/tarfileset.html): ownership metadata, permissions, and TAR headers.
- [Reproducible Builds — Archive metadata](https://reproducible-builds.org/docs/archives/): common sources of divergence in archive metadata.
