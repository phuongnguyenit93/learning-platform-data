# Extracting, Inspecting Contents, and Protecting the Target Location During Extraction

In Apache Ant, the `<unzip>` task extracts entries from a ZIP file into a directory on the filesystem. This is a common step when preparing libraries, unpacking artifacts, staging resources, or generating inputs for subsequent build steps.

Extraction looks simple: specify a ZIP file and a destination directory. However, an archive can contain hundreds of entries, nested paths, identically named files, absolute paths, or crafted paths designed to write outside the destination directory. A safe buildfile must therefore control the archive source, the subset of entries extracted, the overwrite policy, the staging directory, and the post-extraction result.

## 1. The `unzip` and `expand` Tasks

Ant provides the `<unzip>` task to extract ZIP files. `<expand>` is an equivalent task alias for archive expansion; in buildfiles, `<unzip>` is usually more readable when the source is a ZIP file.

Basic syntax:

```xml
<target name="extract-library">
    <mkdir dir="build/dependencies" />

    <unzip
        src="downloads/library.zip"
        dest="build/dependencies" />
</target>
```

Two primary attributes:

| Attribute | Meaning |
|---|---|
| `src` | ZIP file to extract |
| `dest` | Root directory receiving the extracted entries |

If the archive contains `lib/core.jar`, Ant writes that entry to `build/dependencies/lib/core.jar`. Paths inside the archive are preserved relative to `dest`.

The extraction task does not automatically decide whether a library is safe or suitable for the project. The buildfile must specify which archives are allowed, which entries are extracted, and what must exist afterward.

## 2. Understanding Paths Inside an Archive

A ZIP stores entries with relative path names, typically using `/` for directory hierarchy. Example:

```text
library.zip
├── README.txt
├── lib/
│   ├── core.jar
│   └── logging.jar
└── config/
    └── defaults.properties
```

When extracted into `build/dependencies`, the resulting tree is:

```text
build/dependencies/
├── README.txt
├── lib/
│   ├── core.jar
│   └── logging.jar
└── config/
    └── defaults.properties
```

The `dest` directory is the destination root. Paths in the archive are appended to this root preserving relative structure. Therefore, verify whether the archive includes an unexpected top-level directory. For example, an archive might contain `library-2.0/lib/core.jar`; in that case, output lands under `dest/library-2.0/` rather than directly under `dest/lib/`.

Do not guess archive structure solely from the ZIP filename. An archive named `library.zip` is not guaranteed to contain a `lib` folder; define the paths the buildfile expects and verify them after extraction.

## 3. Extracting Only Required Entries

The `<unzip>` task supports file selection patterns via `patternset`. This lets you extract only necessary parts of an archive, such as JARs and configuration files:

```xml
<unzip src="downloads/application.zip" dest="build/application">
    <patternset>
        <include name="lib/**/*.jar" />
        <include name="config/**/*.properties" />
        <exclude name="**/samples/**" />
        <exclude name="**/private/**" />
    </patternset>
</unzip>
```

Patterns are matched against entry names inside the archive:

- `lib/**/*.jar` selects JARs under the `lib` branch.
- `config/**/*.properties` selects properties files in the config branch.
- `**/samples/**` and `**/private/**` exclude unneeded branches.

Multiple `include` and `exclude` elements can be used. Include patterns form the candidate set; exclude patterns filter matching entries out of the result. `*` matches within a single path segment, whereas `**` spans multiple directory levels.

If you need only a few known files, select their exact paths. Pattern filtering reduces the volume of written data and limits the risk of introducing unnecessary files into the target directory. However, `patternset` is only a content filter; it does not replace destination-path protections when handling untrusted archives.

## 4. Controlling Overwrites with `overwrite`

When extracting into a directory that already contains files, an archive entry may collide with an existing file's path. The `overwrite` attribute controls whether existing destination files are overwritten.

Example allowing destination files to be replaced:

```xml
<unzip
    src="downloads/application.zip"
    dest="build/application"
    overwrite="true" />
```

Example avoiding unconditional overwrites:

```xml
<unzip
    src="downloads/application.zip"
    dest="build/application"
    overwrite="false" />
```

When predictable behavior across environments is required, set `overwrite` explicitly instead of relying on an Ant version's default. `overwrite="true"` allows replacing identically named files at the destination. When overwrite is disabled, Ant applies task update rules and timestamps to decide whether to rewrite existing files.

Do not set `overwrite="true"` mechanically to solve every conflict. If the destination directory holds user-created data or artifacts from a prior release, overwriting can destroy content. Using a fresh staging directory per build is generally easier to control than extracting directly into an active working directory.

## 5. Preserving Modification Times

The `preservelastmodified` attribute controls whether entry modification timestamps from the archive are preserved when writing to the filesystem:

```xml
<unzip
    src="downloads/source-bundle.zip"
    dest="build/source-bundle"
    preservelastmodified="true" />
```

Preserving timestamps can be useful if subsequent steps rely on modification times to decide whether to reprocess files. If there is no specific requirement, use the task default or configure explicitly per the build workflow.

Timestamps do not prove content accuracy or trustworthiness. When verifying that an archive is the expected release, check its checksum or digital signature from a trusted distribution channel before extracting.

## 6. Inspecting Contents After Extraction

After extracting, verify that the files or directories required by subsequent build steps actually appeared. Ant provides the `available` task to check for a file or directory and set a property if it exists.

```xml
<target name="extract-and-check">
    <mkdir dir="build/staging/library" />

    <unzip
        src="downloads/library.zip"
        dest="build/staging/library"
        overwrite="true" />

    <available
        file="build/staging/library/lib/core.jar"
        type="file"
        property="library.core.present" />

    <available
        file="build/staging/library/config/defaults.properties"
        type="file"
        property="library.config.present" />

    <fail
        unless="library.core.present"
        message="Archive is missing lib/core.jar" />

    <fail
        unless="library.config.present"
        message="Archive is missing config/defaults.properties" />
</target>
```

This target confirms two mandatory files are present. If either is missing, `fail` stops the build with a clear message, preventing compilation or runtime steps from failing later with obscure errors.

You can check directories using `type="dir"`, or check a marker file that the archive must supply. When you only need to know whether a path exists, `available` is simple and readable.

### Checking Entry Counts

To ensure a file set is non-empty, you can use a resource collection and the `resourcecount` task after extraction:

```xml
<resourcecount property="extracted.jar.count">
    <fileset dir="build/staging/library">
        <include name="lib/**/*.jar" />
    </fileset>
</resourcecount>
```

`resourcecount` creates a property holding the count of matching resources. Because `unless` only tests whether a property exists, you cannot use `unless="extracted.jar.count"` directly to prove the count is greater than 0. To check numeric values, use `<condition>` with a comparison:

```xml
<condition property="has.library.jars">
    <not>
        <equals arg1="${extracted.jar.count}" arg2="0" />
    </not>
</condition>

<fail
    unless="has.library.jars"
    message="Archive did not provide any library JARs." />
```

Here, `condition` sets `has.library.jars` only when the count is non-zero. This illustrates the distinction between checking property existence and checking property value in Ant.

## 7. Using a Staging Directory to Protect Target Locations

Do not extract newly downloaded archives directly into source directories, active release directories, or directories shared by multiple processes. A malformed or badly structured archive can leave partial files, overwrite existing content, or expose unverified data to downstream steps.

A safer workflow is:

1. Create a dedicated staging directory under a project-controlled build directory.
2. Extract the archive into staging.
3. Verify required paths and contents.
4. Only after verification succeeds, move or copy selected files to the final target location.

Example:

```xml
<property name="archive.file" value="downloads/sdk.zip" />
<property name="stage.dir" value="build/staging/sdk" />
<property name="install.dir" value="build/tools/sdk" />

<target name="prepare-sdk-stage">
    <delete dir="${stage.dir}" />
    <mkdir dir="${stage.dir}" />

    <unzip
        src="${archive.file}"
        dest="${stage.dir}"
        overwrite="true" />

    <available
        file="${stage.dir}/bin/compiler.jar"
        type="file"
        property="sdk.compiler.present" />

    <fail
        unless="sdk.compiler.present"
        message="SDK archive is incomplete: bin/compiler.jar is missing." />
</target>

<target name="install-sdk" depends="prepare-sdk-stage">
    <mkdir dir="${install.dir}" />
    <copy todir="${install.dir}">
        <fileset dir="${stage.dir}" />
    </copy>
</target>
```

`stage.dir` is a temporary build-managed directory; `install.dir` receives data only after verification passes. In this example, `delete` targets only the dedicated staging path. Never set `stage.dir` to a source directory or a target directory containing data that must be preserved.

If replacing an entire active installation, design a separate switchover step: prepare and thoroughly verify the new version, preserve or maintain rollback capability for the old version, and only then switch the active location. A `delete` followed by `move` does not provide an atomic transaction; if the move fails after deletion, the old version may be lost.

## 8. Protecting Destination Paths Against Zip Slip

An untrusted archive may contain entry names such as:

```text
../../outside.txt
```

If a tool concatenates this name onto the destination directory without validating the normalized path, the extracted entry can escape `dest`. This vulnerability is commonly known as *Zip Slip* or archive path traversal.

When extracting untrusted archives:

- Use a supported version of Apache Ant with extraction path protections. Modern Ant versions enforce checks preventing archive entries from escaping the destination directory; exact behavior and attributes depend on the version.
- If your Ant version provides the `allowFilesToEscapeDest` attribute, keep its safe default of `false`; never enable it for external archives.
- Do not extract archives of unknown origin using outdated Ant versions lacking security patches.
- Extract into an isolated staging directory; do not set `dest` to the repository root, home directory, or live deployment directory.
- Do not rely on `patternset` as the sole protection. Filename filtering does not replace canonical path checks.
- After extraction, move only verified files to the final location.

Some legacy archives may store absolute paths or drive letters. Ant provides compatibility options such as `stripAbsolutePathSpec` in supported versions, though stripping absolute prefixes does not replace traversal checks like `../`. Read documentation for your exact Ant version before altering path-handling options; never enable options allowing writes outside the destination directory to work around archive errors.

If an application writes its own Java extraction logic instead of using Ant tasks, it must normalize each entry path, resolve it under the destination directory, and verify that the resulting canonical path stays inside the destination directory before writing. Simply scanning input strings for `..` is insufficient due to separators, absolute paths, encodings, and OS differences.

## 9. Verifying Archive Sources Before Extraction

Extraction safety begins with the archive source. For artifacts downloaded over a network or received externally, verify origin and integrity before calling `<unzip>`.

A common approach is comparing SHA-256 against a checksum obtained from a trusted distribution channel:

```xml
<checksum
    file="downloads/sdk.zip"
    algorithm="SHA-256"
    property="sdk.archive.sha256" />

<echo message="SDK archive SHA-256: ${sdk.archive.sha256}" />
```

The `checksum` task computes the file's digest. To verify, compare that digest against an expected value delivered via a trusted channel; merely computing and printing the checksum does not prove the archive is valid.

For example, when the expected value is supplied via command line or CI configuration:

```xml
<condition property="sdk.archive.valid">
    <equals
        arg1="${sdk.archive.sha256}"
        arg2="${expected.sha256}"
        casesensitive="false" />
</condition>

<fail
    unless="sdk.archive.valid"
    message="SDK archive checksum does not match the expected value." />
```

Place this verification step before the extraction target. For digitally signed artifacts, verifying the signature and publisher identity also provides proof of origin, whereas a standalone checksum only confirms contents match the expected digest.

## 10. Preserving Target Layout and Avoiding Nested Multi-Level Extraction

A common mistake occurs when the archive already contains a root folder while the buildfile creates another folder of the same name at the destination:

```text
archive.zip
└── sdk-4.0/
    ├── bin/
    └── lib/
```

If extracted into `build/sdk-4.0`, the result becomes:

```text
build/sdk-4.0/sdk-4.0/bin/
build/sdk-4.0/sdk-4.0/lib/
```

This can cause downstream targets looking for `build/sdk-4.0/bin` to fail. Check beforehand whether the archive has a wrapping root directory or direct entries. Choose `dest` matching that structure, or use task-supported patterns/mappers to pull the proper branch.

Do not attempt to fix archive structure by manually moving whole subdirectories unless you have confirmed it is the sole root folder. An archive may hold multiple valid branches; an overly broad move can destroy the desired structure.

## 11. Complete Buildfile Example

The following example simulates installing a toolkit package from a ZIP. The buildfile computes the checksum, verifies the digest, extracts into staging, validates two mandatory files, and only then copies to the build's installation directory.

```xml
<project name="safe-unpack" default="install-package">

    <property name="archive.file" value="downloads/toolkit.zip" />
    <property name="stage.dir" value="build/staging/toolkit" />
    <property name="install.dir" value="build/tools/toolkit" />

    <!-- This value must be supplied from a trusted distribution source. -->
    <property name="expected.sha256" value="replace-with-published-digest" />

    <target name="verify-archive">
        <checksum
            file="${archive.file}"
            algorithm="SHA-256"
            property="archive.sha256" />

        <condition property="archive.checksum.valid">
            <equals
                arg1="${archive.sha256}"
                arg2="${expected.sha256}"
                casesensitive="false" />
        </condition>

        <fail
            unless="archive.checksum.valid"
            message="Toolkit archive checksum is invalid." />
    </target>

    <target name="stage-package" depends="verify-archive">
        <delete dir="${stage.dir}" />
        <mkdir dir="${stage.dir}" />

        <unzip
            src="${archive.file}"
            dest="${stage.dir}"
            overwrite="true"
            preservelastmodified="true">
            <patternset>
                <include name="bin/**" />
                <include name="lib/**/*.jar" />
                <include name="config/*.properties" />
                <exclude name="**/samples/**" />
            </patternset>
        </unzip>

        <available
            file="${stage.dir}/bin/tool-launcher.jar"
            type="file"
            property="tool.launcher.present" />

        <available
            file="${stage.dir}/lib/core.jar"
            type="file"
            property="tool.core.present" />

        <fail
            unless="tool.launcher.present"
            message="Toolkit archive is missing bin/tool-launcher.jar." />

        <fail
            unless="tool.core.present"
            message="Toolkit archive is missing lib/core.jar." />
    </target>

    <target name="install-package" depends="stage-package">
        <mkdir dir="${install.dir}" />
        <copy todir="${install.dir}" overwrite="true">
            <fileset dir="${stage.dir}" />
        </copy>
    </target>

</project>
```

The `expected.sha256` value in the example is only a placeholder; it must be replaced with the actual digest provided by the publisher over a trusted channel. The buildfile must never treat that placeholder string as a valid checksum.

Targets execute in sequence:

1. `verify-archive` computes SHA-256 and fails the build on mismatch.
2. `stage-package` creates a fresh staging directory and extracts the selected branches.
3. `available` verifies required JARs are present.
4. `fail` halts the build if required components are missing from the archive.
5. `install-package` copies data only after staging completes and verification succeeds.

This example does not replace using a patched Ant version when extracting untrusted archives. It adds source verification, content restriction, and output layout checks to avoid passing an incomplete or wrong-version package downstream.

## 12. Common Extraction Errors

| Symptom | Common Cause | Resolution |
|---|---|---|
| Files not found after extraction | Archive has an extra root folder or unexpected layout | Check entry names and adjust verification paths/`dest` |
| Stale files remain at destination | Overwrite policy or timestamps skipped existing files | Set `overwrite` explicitly or use a fresh staging directory |
| Unwanted files appear | Patternset too broad or archive contains extra branches | Tighten includes/excludes and inspect archive layout |
| Build continues despite missing required files | Missing mandatory output validation step | Use `available` combined with `fail` before next target |
| Install target mixes data from prior runs | Extracted repeatedly into same directory without cleaning staging | Use dedicated staging and recreate it before each extraction |
| Risk of writing outside target directory | Archive contains traversal paths or Ant is outdated | Update Ant, retain default escape protections, and extract in staging |
| Build loses target data on failed update | Deleted old version before verifying new version | Prepare and verify new version first; keep old version until switchover succeeds |
| Cannot verify archive authenticity | Computed checksum without comparing to trusted value | Compare digest against independently published value or verify signature |
| Target files have unexpected timestamps | Timestamp preservation off or filesystem rounding | Use `preservelastmodified` if needed and do not rely on timestamps as proof of content |

When investigating failures, inspect the source archive, entry paths, actual destination directory, overwrite policy, and post-extraction verification steps. If path traversal is suspected, stop testing on directories containing important data; use isolated staging and an up-to-date Ant version.

## 13. Controlled Extraction Workflow in Ant

When adding an extraction step to a buildfile, follow this sequence:

1. Identify the ZIP source and verify its distribution origin.
2. Verify checksum or signature if the archive comes from an external source.
3. Use a maintained Ant version with protections preventing entries from escaping `dest`.
4. Choose a dedicated staging directory inside a project-controlled build area.
5. Use `patternset` to extract only required branches and file extensions.
6. Configure `overwrite` and `preservelastmodified` with an explicit policy.
7. Verify mandatory files, directories, or resource counts after extraction.
8. Move or copy only verified contents to the final destination.
9. Preserve rollback capability for old contents if installation replaces an active directory.

`<unzip>` performs extraction; `patternset` limits extracted entries; `overwrite` and `preservelastmodified` govern how results are written. Using staging, archive verification, and output validation protects target directories from missing data, name collisions, and malicious archive paths.