# Managing Versions, Filenames, and Release Identifiers

When using Apache Ant to package an application, producing a new JAR or ZIP file is only part of the release process. The development team also needs to know which version that artifact belongs to, which build produced it, which source revision it came from, and whether it is the exact file that was tested.

If every build writes to the same filename such as `application.jar`, a new artifact can overwrite an old one. If the filename and metadata inside the JAR are inconsistent, recipients will also have trouble identifying which build is in use. A clear version and filename convention enables controlled storage, traceability, comparison, and release.

This lesson explains how to construct release identifiers in Ant, name artifacts, write metadata into the manifest, distinguish product versions from build numbers and source revisions, generate checksums, and organize outputs so releases can be traced over the long term.

## 1. Distinguishing Identifier Types

An artifact typically carries multiple pieces of identifying information. A single value should not be used to represent all of them.

| Identifier | Meaning | Example |
|---|---|---|
| Product version | Functional version of the product | `2.4.0` |
| Pre-release identifier | Release status prior to a stable release | `2.5.0-rc.1` |
| Build number | Sequence number of the build in CI or the release system | `1042` |
| Build ID | Unique identifier of a single run | `ci-1042` |
| SCM revision | Source code commit or revision used for the build | `a1b2c3d4e5f6` |
| Build timestamp | Time the artifact was created | `20261112-163000` |
| Artifact filename | Name of the file distributed or stored | `sample-2.4.0-ci-1042.jar` |
| Checksum | File content verification digest | SHA-256 digest |

For example, two artifacts may share the same product version `2.4.0` but be built from different commits and therefore have different build IDs. Conversely, a single build can produce multiple artifact types such as an application JAR, a documentation ZIP, and a test bundle; each file has its own name while referencing the same product version and SCM revision.

Decide which information should appear in the filename, which should reside in the manifest, and which should be stored in release metadata. Filenames should be short, stable, and readable; manifests or metadata can hold more detailed information.

## 2. Choosing a Product Versioning Convention

A widely used convention is Semantic Versioning (SemVer):

```text
MAJOR.MINOR.PATCH[-PRERELEASE][+BUILD]
```

Examples:

| Version | Common meaning |
|---|---|
| `1.0.0` | First stable release |
| `1.1.0` | Backward-compatible feature addition |
| `1.1.1` | Backward-compatible bug fix |
| `2.0.0` | Major change that may break compatibility |
| `2.0.0-alpha.1` | Alpha pre-release |
| `2.0.0-beta.2` | Second beta release |
| `2.0.0-rc.1` | First release candidate |
| `2.0.0+build.1042` | Build metadata for version `2.0.0` |

Under SemVer, increment `MAJOR` for incompatible API changes, increment `MINOR` for backward-compatible functionality additions, and increment `PATCH` for backward-compatible bug fixes. The pre-release segment distinguishes unstable builds; build metadata adds identifying information without affecting SemVer precedence.

SemVer is a product version management convention, not an automatic feature of Ant. Ant simply stores and inserts version strings into filenames or metadata according to the configuration you write.

### Choosing a Convention That Fits the Project

Not every project needs full SemVer. An internal application might use `2026.11` or `release-2026-q4`. What matters is:

- The same rule is used consistently across teams.
- A version is never reused for different contents.
- There is a way to determine which revision an artifact was built from.
- Stable releases and experimental builds can be distinguished.
- The version in the filename matches the version in metadata.

Once version `2.4.0` has been published, you should not change the artifact contents and continue using the same name and version. Release a new version or a new build identifier according to project policy.

## 3. Declaring Versions and Build Identifiers in Ant

Ant properties are well suited for storing release configuration values. Example:

```xml
<project name="sample-app" default="package" basedir=".">

    <property file="release.properties"/>

    <property name="app.name" value="sample-app"/>
    <property name="release.version" value="0.1.0-SNAPSHOT"/>
    <property name="build.number" value="local"/>
    <property name="build.id" value="local"/>
    <property name="scm.revision" value="unknown"/>

    <property name="dist.dir" location="dist"/>
    <property name="classes.dir" location="build/classes"/>

    <property
        name="artifact.id"
        value="${release.version}-${build.id}"/>

</project>
```

Meaning of the properties:

- `app.name`: product or module name.
- `release.version`: product version.
- `build.number`: build sequence number.
- `build.id`: unique identifier for the run.
- `scm.revision`: source code revision.
- `artifact.id`: string used to construct the artifact name.

The `release.properties` file can hold default configuration managed with the project:

```properties
app.name=sample-app
release.version=2.4.0
build.number=1042
build.id=ci-1042
scm.revision=a1b2c3d4e5f6
```

When running:

```bash
ant package
```

Ant loads the values from the file and uses them in the build. Callers can pass user properties to override a value for a run:

```bash
ant -Drelease.version=2.5.0-rc.1 -Dbuild.id=ci-1088 package
```

User properties from the command line take precedence over regular properties loaded in the build file. Ant properties are immutable: a subsequent `<property>` declaration does not overwrite a value that has already been set. Therefore, load property files and set defaults in an intentional order.

### Do Not Use One Property for Multiple Meanings

Do not combine product version, build number, and revision into a single property and use that string everywhere. Keeping them separate allows you to:

- Change the build ID without changing the product version.
- Write the revision into the manifest without making filenames overly long.
- Use the same product version across multiple artifact types from one build.
- Generate reports or metadata where each field can be queried individually.

## 4. Naming Versioned Artifacts

An artifact name should contain the application name, version, and when needed, a build identifier:

```text
<app-name>-<release-version>[-<build-id>].<extension>
```

Examples:

```text
sample-app-2.4.0.jar
sample-app-2.4.0-ci-1042.jar
sample-app-2.5.0-rc.1-ci-1088.jar
sample-app-2.4.0-docs.zip
```

Some naming principles:

- Use lowercase letters and hyphens so filenames are readable across operating systems.
- Avoid spaces, control characters, and unnecessary characters.
- Keep the extension accurately reflecting the artifact format.
- Place the version in a consistent position for sorting or searching.
- Include the build ID in the name only when needed to distinguish builds of the same product version.
- Do not use `latest` as the sole identifier of a release.

Valid filename characters differ across operating systems. If artifacts move between Windows, Linux, and other storage systems, restrict versions and build IDs to a simple character set such as ASCII letters, digits, dots, hyphens, and underscores.

### Constructing Filenames With Properties

Complete example:

```xml
<property name="app.name" value="sample-app"/>
<property name="release.version" value="2.4.0"/>
<property name="build.id" value="ci-1042"/>

<property
    name="artifact.file"
    value="${app.name}-${release.version}-${build.id}.jar"/>

<echo message="Artifact: ${artifact.file}"/>
```

The value of `artifact.file` is constructed from previously declared properties. Place component properties before combined properties so Ant can substitute values properly.

## 5. Including the Version in JAR and ZIP Names

The `jar` and `zip` tasks accept the output path via the `destfile` attribute. You can construct that path using properties:

```xml
<property name="app.name" value="sample-app"/>
<property name="release.version" value="2.4.0"/>
<property name="build.id" value="ci-1042"/>
<property name="dist.dir" location="dist"/>
<property
    name="jar.file"
    location="${dist.dir}/${app.name}-${release.version}-${build.id}.jar"/>

<target name="package">
    <mkdir dir="${dist.dir}"/>
    <jar
        destfile="${jar.file}"
        basedir="build/classes"/>
</target>
```

After running `ant package`, the artifact is named:

```text
dist/sample-app-2.4.0-ci-1042.jar
```

If an additional ZIP package is needed:

```xml
<property
    name="source.zip"
    location="${dist.dir}/${app.name}-${release.version}-${build.id}-sources.zip"/>

<target name="package-sources">
    <zip destfile="${source.zip}">
        <fileset dir="src">
            <include name="**/*"/>
        </fileset>
    </zip>
</target>
```

Artifacts from the same release can share the version and build ID while using suffixes describing the package type, such as `-sources`, `-docs`, or `-tests`.

## 6. Writing Release Information Into the Manifest

Filenames can be changed during upload or storage. Therefore, the application JAR should include metadata inside the manifest so recipients can identify the version even if the file is renamed.

The manifest is located at:

```text
META-INF/MANIFEST.MF
```

The `jar` task allows adding attributes using the nested `<manifest>` element:

```xml
<jar
    destfile="${jar.file}"
    basedir="build/classes">
    <manifest>
        <attribute
            name="Implementation-Title"
            value="${app.name}"/>
        <attribute
            name="Implementation-Version"
            value="${release.version}"/>
        <attribute
            name="Implementation-Vendor"
            value="Example Engineering"/>
        <attribute
            name="Build-Number"
            value="${build.number}"/>
        <attribute
            name="Build-Id"
            value="${build.id}"/>
        <attribute
            name="SCM-Revision"
            value="${scm.revision}"/>
    </manifest>
</jar>
```

Commonly used fields:

| Manifest attribute | Purpose |
|---|---|
| `Implementation-Title` | Product or module name |
| `Implementation-Version` | Implementation version |
| `Implementation-Vendor` | Publishing or owning organization |
| `Specification-Version` | Specification/API version if defined by the project |
| `Build-Number` | Build number |
| `Build-Id` | Build run identifier |
| `SCM-Revision` | Source code revision |

Fields such as `Build-Number`, `Build-Id`, and `SCM-Revision` are custom project metadata. Java does not natively define their semantics; applications or release tools must read them according to an agreed convention.

`Implementation-Version` is a familiar field in Java manifests. Applications can read package information via `Package.getImplementationVersion()` when the manifest and packaging provide suitable metadata. Do not assume every classloader or every execution method returns this value; test it on the actual artifact.

### Executable JAR

If the JAR needs to run directly via `java -jar`, add `Main-Class`:

```xml
<manifest>
    <attribute name="Main-Class" value="com.example.Main"/>
    <attribute name="Implementation-Title" value="${app.name}"/>
    <attribute name="Implementation-Version" value="${release.version}"/>
    <attribute name="Build-Id" value="${build.id}"/>
</manifest>
```

`Main-Class` specifies the class containing the `main` method; version and build metadata fields serve artifact identification. They have different purposes but can coexist in the manifest.

## 7. Recording the Source Revision in the Artifact

The product version indicates the product release, but does not necessarily pinpoint the exact commit that built the artifact. In CI workflows, storing the SCM revision enables traceability back to source code.

Ant Core does not manage Git commits natively. If the build environment has Git, you can invoke `git` using the `exec` task:

```xml
<target name="read-scm-revision">
    <exec
        executable="git"
        failonerror="true"
        outputproperty="scm.revision">
        <arg value="rev-parse"/>
        <arg value="--short=12"/>
        <arg value="HEAD"/>
    </exec>
</target>
```

This target places the Git command output into the `scm.revision` property. Then, the packaging target can depend on it:

```xml
<target name="package" depends="read-scm-revision">
    <jar destfile="${jar.file}" basedir="build/classes">
        <manifest>
            <attribute name="Implementation-Version" value="${release.version}"/>
            <attribute name="SCM-Revision" value="${scm.revision}"/>
        </manifest>
    </jar>
</target>
```

The example assumes the build is running in a Git working tree and the Git executable is in `PATH`. If the build may run from a source archive without Git metadata, supply the revision from CI via `-Dscm.revision=...` or use a controlled value like `unknown`; do not let a Git invocation target break a valid packaging process in environments lacking repository metadata.

If you also need to record the working tree state, you can retrieve additional information from Git and record it in metadata. Official release artifacts should generally be built from an identified commit or tag, with a clean source tree per project policy.

## 8. Build Number and Timestamp

Build numbers are typically assigned by CI to distinguish runs. Example:

```bash
ant -Drelease.version=2.4.0 -Dbuild.number=1042 -Dbuild.id=ci-1042 package
```

The build number does not replace the product version. Multiple builds can share the same product version with different build IDs; this is useful for snapshots or internal testing.

If a timestamp is needed for diagnostics, Ant has the `tstamp` task:

```xml
<target name="set-build-time">
    <tstamp>
        <format
            property="build.timestamp"
            pattern="yyyyMMdd-HHmmss"/>
    </tstamp>
</target>
```

You can then write the timestamp into the manifest:

```xml
<attribute name="Build-Time" value="${build.timestamp}"/>
```

Timestamps are useful during investigation but should not always be the sole component of a version. They make filenames change every second and can make two artifacts built from the same source harder to compare. For reproducible builds, store timestamps in external metadata or the manifest when policy permits; avoid embedding unnecessary time data in artifact contents if byte-for-byte reproducibility is required.

## 9. Generating Checksums to Verify Artifacts

After packaging, you can generate checksums so recipients can verify that the downloaded file has the same contents as the released file.

Example using SHA-256:

```xml
<target name="checksum" depends="package">
    <checksum
        file="${jar.file}"
        algorithm="SHA-256"
        fileext=".sha256"/>
</target>
```

The `checksum` task creates a checksum file alongside the JAR, for example:

```text
dist/
├── sample-app-2.4.0-ci-1042.jar
└── sample-app-2.4.0-ci-1042.jar.sha256
```

Checksums help detect content alteration or corruption during transfer. They do not prove who released the file and do not replace digital signatures. If origin authentication is needed, use an artifact signing workflow with separate key management.

You can also capture the digest into a property to print to logs or write to metadata:

```xml
<checksum
    file="${jar.file}"
    algorithm="SHA-256"
    property="artifact.sha256"/>
<echo message="SHA-256: ${artifact.sha256}"/>
```

When using `fileext`, the task writes the digest to a file. When using `property`, the task stores the digest in a property. Choose the approach that fits your project's distribution and storage workflow.

## 10. Organizing the Release Directory

An output structure can organize artifacts by version:

```text
dist/
└── 2.4.0/
    ├── sample-app-2.4.0-ci-1042.jar
    ├── sample-app-2.4.0-ci-1042.jar.sha256
    ├── sample-app-2.4.0-ci-1042-sources.zip
    └── release-info.properties
```

The `release-info.properties` file can store machine-readable information:

```properties
app.name=sample-app
release.version=2.4.0
build.number=1042
build.id=ci-1042
scm.revision=a1b2c3d4e5f6
artifact=sample-app-2.4.0-ci-1042.jar
```

Benefits:

- Artifacts of the same version reside in one easy-to-find location.
- Multiple package formats can be released together.
- Checksums are stored next to artifacts.
- Metadata can be consumed by deployment scripts or release management systems.

If storing multiple builds of the same version, create directories by build ID or include the build ID in filenames to avoid overwriting. An official artifact repository should keep artifacts under immutable identifiers rather than updating contents under the same path.

## 11. Avoiding Overwriting Released Artifacts

During development, overwriting `dist/application.jar` may be convenient. But for release artifacts, overwriting the same name makes it difficult to determine which file was tested or distributed.

You can check whether the output already exists before creating the artifact:

```xml
<target name="check-artifact-name">
    <available file="${jar.file}" property="artifact.already.exists"/>
    <fail
        if="artifact.already.exists"
        message="Artifact already exists: ${jar.file}. Use a different build ID or a new version."/>
</target>

<target name="package" depends="check-artifact-name">
    <mkdir dir="${dist.dir}"/>
    <jar destfile="${jar.file}" basedir="${classes.dir}"/>
</target>
```

The `check-artifact-name` target prevents overwriting an already existing file in the current workspace. This is not a distributed locking mechanism: if two concurrent builds both check and write to a shared directory, a race condition can still occur. CI should use a separate workspace or output directory per job, or let the artifact repository enforce uniqueness on publish.

### Do Not Use Aliases as Primary Identifiers

Names like `latest.jar`, `stable.jar`, or `current.zip` may be convenient for links, but they can point to different contents over time. Keep names with version and build ID as primary identifiers. If you create an alias, treat it as a mutable secondary pointer.

## 12. Complete Release Build File Example

The following example combines version, build ID, manifest, optional SCM revision, and checksum:

```xml
<project name="sample-app" default="release" basedir=".">

    <property file="release.properties"/>

    <property name="app.name" value="sample-app"/>
    <property name="release.version" value="0.1.0-SNAPSHOT"/>
    <property name="build.number" value="local"/>
    <property name="build.id" value="local"/>
    <property name="scm.revision" value="unknown"/>

    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>
    <property
        name="artifact.file"
        location="${dist.dir}/${app.name}-${release.version}-${build.id}.jar"/>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac
            srcdir="src"
            destdir="${classes.dir}"
            includeantruntime="false"
            encoding="UTF-8"/>
    </target>

    <target name="check-artifact-name">
        <available file="${artifact.file}" property="artifact.already.exists"/>
        <fail
            if="artifact.already.exists"
            message="Artifact already exists: ${artifact.file}"/>
    </target>

    <target name="package" depends="compile,check-artifact-name">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${artifact.file}" basedir="${classes.dir}">
            <manifest>
                <attribute name="Implementation-Title" value="${app.name}"/>
                <attribute name="Implementation-Version" value="${release.version}"/>
                <attribute name="Build-Number" value="${build.number}"/>
                <attribute name="Build-Id" value="${build.id}"/>
                <attribute name="SCM-Revision" value="${scm.revision}"/>
            </manifest>
        </jar>
    </target>

    <target name="checksum" depends="package">
        <checksum
            file="${artifact.file}"
            algorithm="SHA-256"
            fileext=".sha256"/>
    </target>

    <target name="release" depends="checksum">
        <echo message="Release version: ${release.version}"/>
        <echo message="Build ID: ${build.id}"/>
        <echo message="SCM revision: ${scm.revision}"/>
        <echo message="Artifact: ${artifact.file}"/>
    </target>

</project>
```

Run the build with release configuration:

```bash
ant -Drelease.version=2.4.0 -Dbuild.number=1042 -Dbuild.id=ci-1042 release
```

Expected output:

```text
dist/
├── sample-app-2.4.0-ci-1042.jar
└── sample-app-2.4.0-ci-1042.jar.sha256
```

This example sets `scm.revision` to `unknown` by default. In CI, pass the real revision:

```bash
ant -Drelease.version=2.4.0 -Dbuild.number=1042 -Dbuild.id=ci-1042 -Dscm.revision=a1b2c3d4e5f6 release
```

If the project wants to obtain the revision directly from Git, you can add a `read-scm-revision` target as shown earlier and make `package` depend on it. Choose a single source of revision per build so the manifest, metadata, and logs do not drift apart.

## 13. Inspecting Artifacts After Packaging

After building, check at least:

1. The filename contains the correct app name, release version, and build ID.
2. The manifest has `Implementation-Version` matching the chosen version.
3. The revision and build number are recorded accurately if required by the project.
4. The artifact did not overwrite an existing release.
5. The checksum was generated from the exact final file.
6. Commands to run or test the artifact work in the appropriate environment.

You can view the manifest using:

```bash
jar xf dist/sample-app-2.4.0-ci-1042.jar META-INF/MANIFEST.MF
```

Or list archive contents:

```bash
jar tf dist/sample-app-2.4.0-ci-1042.jar
```

When extracting the manifest for inspection, pay attention to the current directory because `jar xf` creates files in the workspace. You can use a temporary directory to avoid mixing inspection metadata into the source tree.

To verify checksums, use an OS-appropriate tool such as `sha256sum` on many Linux distributions or `Get-FileHash` in PowerShell:

```powershell
Get-FileHash .\dist\sample-app-2.4.0-ci-1042.jar -Algorithm SHA256
```

The digest value must match the contents of the checksum file created by Ant.

## 14. Common Mistakes

| Symptom | Possible cause | How to resolve |
|---|---|---|
| JAR still has the old name | `destfile` does not use the version property or properties were combined in wrong order | Check properties before declaring `artifact.file` |
| Filename and manifest have different versions | Two values were declared separately instead of from one property | Share `release.version` for both filename and `Implementation-Version` |
| Build ID does not appear | CI command did not pass the property or used wrong property name | Check `-Dbuild.id=...` and log values before packaging |
| Revision is `unknown` | Build did not receive revision from CI or Git | Pass `scm.revision` or run a target to read revision in a Git working tree |
| Old artifact was overwritten | Builds used the same name and output directory | Add build ID or check file existence before creating |
| Checksum mismatch | Checksum generated before artifact changed or checking wrong file | Generate checksum after final packaging step and verify exact path |
| Filename incompatible with OS | Build ID or version contains special characters | Normalize strings used in filenames |
| Manifest has no version | `jar` task does not declare manifest attributes | Add nested `<manifest>` and `Implementation-Version` |
| Two concurrent builds conflict | Both write to one output directory | Use separate workspaces or a publish mechanism that enforces uniqueness |

## 15. Release Management Principles

- Use a meaningful versioning convention and apply it consistently.
- Separate product version, build number, build ID, SCM revision, and timestamp.
- Use shared properties for filenames and manifests to avoid mismatched information.
- Name artifacts with versions; do not use alias names in place of primary identifiers.
- Store enough metadata to trace an artifact back to its source revision and build run.
- Generate checksums after the artifact is finalized.
- Do not overwrite published artifacts; each release should have an immutable identifier.
- Use separate workspaces or output directories when running parallel builds.
- Keep time information in a metadata role when reproducible builds are needed.
- Inspect the actual artifact before distributing.

## 16. Takeaways

- Product version indicates the application's development level; build ID distinguishes individual artifact creation runs.
- SCM revision identifies the source commit or revision used.
- Ant properties assemble components into filenames and release metadata.
- `destfile` in `jar` or `zip` tasks can use properties to create versioned artifact names.
- The manifest can store `Implementation-Title`, `Implementation-Version`, build number, build ID, and revision.
- The `exec` task can invoke Git to read the revision if the build environment has Git.
- The `tstamp` task creates timestamps; timestamps should be supplemental metadata rather than sole identifiers.
- The `checksum` task can create SHA-256 files to verify artifact contents.
- Versioned names and build IDs prevent overwriting; aliases like `latest` should only be convenience references.

A clear release process must answer three questions: which product version does the artifact belong to, which revision was it built from, and which build run produced it. When this information is managed consistently across properties, filenames, manifests, and checksums, artifact storage, distribution, and traceability become far more reliable.
