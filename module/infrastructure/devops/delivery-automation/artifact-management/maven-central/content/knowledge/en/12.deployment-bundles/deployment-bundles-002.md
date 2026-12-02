# Organizing Bundle Paths Following Maven Repository Layout

When preparing to release a JVM library to Maven Central, a team does not merely build a JAR and POM; they must also organize them in a path structure that Maven and compatible tools can understand. This standard structure is called **Maven Repository Layout**. It maps artifact coordinates into directories and filenames so tools can locate the right POM, JAR, classifiers, signatures, and metadata in a repository.

A deployment bundle with multiple modules or multiple artifact types must preserve this structure. If every file is dumped into a flat folder, renamed arbitrarily, or missing required metadata, repository clients may fail to locate the artifact even though the file sits inside the bundle. This lesson covers the rules for mapping GAV to paths, arranging releases and snapshots, organizing auxiliary files, and inspecting the bundle before release.

## 1. What Is Maven Repository Layout?

Maven Repository Layout is the directory and filename convention inside a Maven repository. For a standard artifact, the path is built from:

1. Group ID, converting dots to slashes to create directory levels.
2. Artifact ID, creating the module directory.
3. Version, creating the version directory.
4. Filename, consisting of artifact ID, version, classifier (if any), and extension.

General rule:

~~~text
<repository-root>/
  <groupId-as-path>/
    <artifactId>/
      <version>/
        <artifactId>-<version>[-<classifier>].<extension>
~~~

Example GAV:

~~~text
org.example.tools:date-kit:1.2.0
~~~

Main artifact path:

~~~text
org/example/tools/date-kit/1.2.0/date-kit-1.2.0.jar
~~~

POM path:

~~~text
org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom
~~~

The domain and coordinates above are illustrative examples. The key point is that each GAV component has a defined position; Maven uses both position and metadata to locate artifacts requested by dependencies.

## 2. Converting GAV to Paths

### 2.1. Group ID into Directories

Group IDs are usually named after a reversed domain name, for example:

| Group ID | Group path |
| --- | --- |
| org.example | org/example |
| com.acme.platform | com/acme/platform |
| io.github.devname | io/github/devname |

Each dot in the group ID becomes a slash. Do not leave literal dots inside the group path segment. Other parts of the coordinates are not transformed by this rule.

### 2.2. Artifact ID and Version

After the group directories comes the artifact ID directory, followed by the version directory. Example:

~~~text
com/acme/platform/date-kit/1.2.0/
~~~

Do not merge the artifact ID and version into a single directory like `date-kit-1.2.0`. Version must be a separate level so repository clients can list or look up releases of the same module.

### 2.3. Artifact Filename

Filenames follow the convention:

~~~text
<artifactId>-<version>[-<classifier>].<extension>
~~~

The classifier is an optional segment used to distinguish variants of the same module/version. The extension reflects the actual file format.

For `date-kit` version `1.2.0`:

| Variant | Filename |
| --- | --- |
| Main JAR | date-kit-1.2.0.jar |
| POM | date-kit-1.2.0.pom |
| Source JAR | date-kit-1.2.0-sources.jar |
| Javadoc JAR | date-kit-1.2.0-javadoc.jar |
| Test JAR with classifier tests | date-kit-1.2.0-tests.jar |

Not every module has all of the variants above. The bundle should contain only artifacts actually built and declared in the publication.

## 3. Classifier and Extension: Two Distinct Concepts

A classifier distinguishes variants of an artifact; an extension indicates the stored file format. For example, `sources` is a classifier, while `jar` is an extension. Together they produce the filename `date-kit-1.2.0-sources.jar`.

| Attribute | Example | Role |
| --- | --- | --- |
| GAV | org.example.tools:date-kit:1.2.0 | Identifies module and version |
| Classifier | sources, javadoc, tests | Distinguishes variants of the same GAV |
| Extension | jar, pom, zip | File format |

In Maven dependencies, `type` is the requested artifact type and is mapped by Maven to an extension/classifier via an artifact handler. Therefore, do not assume `type` always equals `extension` in every case. For example, `test-jar` is typically mapped to a JAR with classifier `tests`.

Example path:

~~~text
org/example/tools/date-kit/1.2.0/
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
├── date-kit-1.2.0-javadoc.jar
└── date-kit-1.2.0-tests.jar
~~~

Variants sharing the same group, artifact, and version belong in the same version directory. Do not create separate directories named `sources` or `javadoc` when following standard Maven Repository Layout.

## 4. Organizing a Complete Release Bundle

A typical Java library release can include the POM, main JAR, source JAR, Javadoc JAR, signatures, and checksums. Example directory tree in a repository:

~~~text
repository/
└── org/
    └── example/
        └── tools/
            └── date-kit/
                ├── maven-metadata.xml
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.pom.asc
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0.jar.asc
                    ├── date-kit-1.2.0-sources.jar
                    ├── date-kit-1.2.0-sources.jar.asc
                    ├── date-kit-1.2.0-javadoc.jar
                    └── date-kit-1.2.0-javadoc.jar.asc
~~~

This is an abbreviated example. A repository may store additional checksums such as `.sha256` or other metadata depending on the publishing mechanism and service. Detached signature files usually keep the artifact filename and append `.asc`; for example, `date-kit-1.2.0.jar.asc`.

### Role of Each File

- **POM:** describes GAV, packaging, project metadata, and dependencies; this is key information for Maven/Gradle to understand the module.
- **Main JAR:** contains the library's bytecode and runtime resources.
- **Sources JAR:** contains source code matching the binary, usually with classifier `sources`.
- **Javadoc JAR:** contains HTML API documentation, usually with classifier `javadoc`.
- **`.asc` signature:** enables recipients to verify artifact contents using a public key.
- **Checksums:** help verify whether downloaded data matches provided hash values.
- **`maven-metadata.xml`:** provides information about versions and/or snapshots within the directory scope represented by that metadata.

Not all auxiliary files are required for every module type. However, the published artifact set must remain consistent with publication configuration and Maven Central process requirements.

## 5. Where Do the POM and Metadata Live?

The POM for a version resides inside the version directory and uses the name `artifact-version.pom`. Example:

~~~text
org/example/tools/date-kit/1.2.0/date-kit-1.2.0.pom
~~~

Module version metadata usually resides at the artifact directory level:

~~~text
org/example/tools/date-kit/maven-metadata.xml
~~~

The metadata file can list published release versions along with repository-managed details. Abbreviated example content:

~~~xml
<metadata>
    <groupId>org.example.tools</groupId>
    <artifactId>date-kit</artifactId>
    <versioning>
        <versions>
            <version>1.1.0</version>
            <version>1.2.0</version>
        </versions>
        <release>1.2.0</release>
    </versioning>
</metadata>
~~~

This is an illustrative structure, not an actual metadata file from a specific repository. Repositories manage metadata in their own way; do not manually fabricate or edit release metadata in a repository managed by Central.

A POM can reference a parent POM, BOM, or other dependencies. Those POMs are separate artifacts with their own coordinates and paths. The `date-kit` module's POM referencing a BOM does not mean a copy of the BOM must be embedded inside `date-kit/1.2.0`; consumer tools resolve the BOM coordinates against configured repositories.

## 6. Releases and SNAPSHOTs Have Different Paths

A release version is a stable version, such as `1.2.0`. A snapshot version is a development version, such as `1.3.0-SNAPSHOT`. These two forms are organized and have metadata updated differently.

### 6.1. Release

For release `1.2.0`, the version path remains exact:

~~~text
org/example/tools/date-kit/1.2.0/
├── date-kit-1.2.0.pom
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
└── date-kit-1.2.0-javadoc.jar
~~~

Releases must be immutable: never change released artifact contents under the same coordinates. To fix bugs, release a new version such as `1.2.1`. Immutability keeps GAV-pinned dependencies reproducible and keeps signatures/checksums meaningful.

### 6.2. SNAPSHOT

Snapshots use a base version ending in `-SNAPSHOT`, such as `1.3.0-SNAPSHOT`. In a repository supporting snapshots, actual files may be stored with a timestamp and build number:

~~~text
org/example/tools/date-kit/1.3.0-SNAPSHOT/
├── maven-metadata.xml
├── date-kit-1.3.0-20261130.061500-4.pom
└── date-kit-1.3.0-20261130.061500-4.jar
~~~

The timestamp and build number above are illustrative only. Snapshot metadata maps the base version `1.3.0-SNAPSHOT` to the specific unique snapshot files deployed. Unique snapshot configuration ensures multiple deploys do not overwrite the same physical filename.

Consumers usually declare the base version `1.3.0-SNAPSHOT`; Maven reads snapshot metadata to determine the specific timestamped copy to download. Therefore, when packaging a snapshot repository, do not merely rename timestamped files to `-SNAPSHOT` and drop metadata.

### 6.3. Do Not Mix Snapshots with Maven Central Releases

Snapshots are typically stored in a separate snapshot repository during development. The release publishing workflow to Maven Central uses stable versions, not `-SNAPSHOT` builds. Do not put a snapshot folder into a release bundle expecting it to be treated as a release version.

## 7. Multi-Module: Each Module Has Its Own Path

A multi-module Maven project can produce multiple artifacts sharing a `groupId` with different `artifactId`s:

~~~text
com/acme/platform/
├── platform-api/
│   └── 2.0.0/
│       ├── platform-api-2.0.0.pom
│       └── platform-api-2.0.0.jar
├── platform-core/
│   └── 2.0.0/
│       ├── platform-core-2.0.0.pom
│       └── platform-core-2.0.0.jar
└── platform-bom/
    └── 2.0.0/
        └── platform-bom-2.0.0.pom
~~~

Each module has its own POM and path per its own GAV. The BOM has `pom` packaging, so it normally has only a POM and related metadata/signature files, without a main JAR.

If a module has `sources` or `javadoc` classifiers, those files sit inside that module's corresponding version directory. Do not place `platform-core`'s source JAR into `platform-api`'s folder merely because they belong to the same project.

### Parent POM and BOM

Both a parent POM and a BOM are POM-type artifacts, yet their roles differ:

- A parent POM is declared in a child POM's `<parent>` section to inherit configuration.
- A BOM is imported inside `dependencyManagement` to share a catalog of dependency versions.

Each POM still has its own coordinates and is stored following Maven Repository Layout. A child POM only references the parent/BOM coordinates; it does not require copying parent/BOM files into the child artifact's directory.

## 8. Organizing a Deployment Bundle Without Breaking Layout

When creating a staging directory or bundle to pass to the upload step, preserve relative paths starting from the repository root. Example:

~~~text
central-bundle/
└── org/
    └── example/
        └── tools/
            └── date-kit/
                └── 1.2.0/
                    ├── date-kit-1.2.0.pom
                    ├── date-kit-1.2.0.jar
                    ├── date-kit-1.2.0-sources.jar
                    ├── date-kit-1.2.0-javadoc.jar
                    └── corresponding signature and checksum files
~~~

`central-bundle` is the repository root of the example bundle; `org/example/...` is the artifact path. When creating a ZIP archive for a bundle-accepting tool, follow the exact root structure required by that tool. Do not add an extra folder level or drop the first group level.

### Do Not Flatten Files

Do not organize a bundle like this:

~~~text
central-bundle/
├── date-kit-1.2.0.pom
├── date-kit-1.2.0.jar
├── date-kit-1.2.0-sources.jar
└── date-kit-1.2.0-javadoc.jar
~~~

A flat structure no longer represents `groupId`, `artifactId`, and `version` in the paths. Some manual upload operations may allow picking individual files, yet repository clients cannot use Maven Repository Layout to derive coordinates from this structure.

### Do Not Embed Transitive Dependencies in a Regular Release Bundle

A POM declares dependencies by coordinates; Maven/Gradle downloads transitive dependencies from repositories at consumption time. A standard library's release bundle only needs to contain artifacts published by that publication. Only create a repository mirror or offline bundle containing transitive dependencies when specifically required and when provenance, licenses, and versions for the entire artifact set are properly managed.

## 9. Checking Paths and Filenames Before Publishing

Before submitting a bundle to Central, check these conditions automatically or manually:

1. Group ID is converted into the right directory path.
2. Artifact ID and version form two separate directory levels.
3. POM and JAR names match `artifactId`/`version` exactly.
4. Classifiers appear before the extension and are not omitted.
5. Every signature and checksum file references the exact original file.
6. Modules in a multi-module project have separate directories.
7. BOMs/parent POMs are not expected to have a JAR when packaging is `pom`.
8. Releases and snapshots are not mixed together.
9. No stray files, secrets, logs, or build outputs outside the publication are included.
10. The bundle root is at the right level so upload tools read standard Maven paths.

### Directory Tree Verification Example

Suppose the publication is:

~~~text
com.acme.platform:runtime-api:2.1.0
~~~

Expected POM path:

~~~text
com/acme/platform/runtime-api/2.1.0/runtime-api-2.1.0.pom
~~~

Expected JAR path:

~~~text
com/acme/platform/runtime-api/2.1.0/runtime-api-2.1.0.jar
~~~

Expected source JAR path:

~~~text
com/acme/platform/runtime-api/2.1.0/runtime-api-2.1.0-sources.jar
~~~

If the directory tree has `runtime-api/2.1.0-sources/` or `runtime-api-2.1.0/` instead of two separate `artifact`/`version` levels, the structure does not follow convention.

### Checking Directly on the Repository

After release, you can verify the corresponding path on Maven Central Repository. For the example coordinates, the base path is:

~~~text
https://repo.maven.apache.org/maven2/com/acme/platform/runtime-api/2.1.0/
~~~

Check the POM, main JAR, and published classifiers. Search pages or indexes can lag behind the repository, so direct URL checks are useful to confirm files are available.

## 10. Common Errors and Remedies

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Maven cannot find artifact even though file is in bundle | Wrong `groupId` path or wrong `artifact`/`version` level | Re-map GAV to standard path and check repository root |
| POM not recognized | POM name does not match `artifactId-version` or placed in wrong folder | Place POM inside version folder named `artifactId-version.pom` |
| IDE cannot download sources | Missing `sources` classifier or wrong filename | Check `date-kit-version-sources.jar` under same GAV |
| Javadoc does not appear | Missing `javadoc` classifier or empty Javadoc JAR | Check archive and `javadoc` classifier path |
| Signature cannot be verified | Signature belongs to another file, artifact was altered, or wrong `.asc` name | Verify each signature/file pair after bundle completion |
| Release version overwritten | Reused the same GAV for different content | Bump version and publish a new release |
| Snapshot does not update | Snapshot metadata missing or timestamp name mismatch | Check `maven-metadata.xml` and snapshot deploy workflow |
| BOM flagged as missing JAR | BOM uses `pom` packaging | Check POM; do not require a main JAR |
| Multi-module artifacts mixed | Shared output directory or flattened bundle | Create separate paths per each module's GAV |
| Upload succeeded yet dependency fails to resolve | Wrong root layout, missing POM, or unsynced metadata | Check repository path and POM of declared coordinates |

When troubleshooting, trace in order **GAV → group/artifact/version paths → filename/classifier/extension → POM and metadata → signatures/checksums → repository state**. Do not merely rename a single file if directories and metadata remain inconsistent.

## 11. Practice Exercises

### Exercise 1: Converting GAV to Path

Given coordinates:

~~~text
org.example.logging:log-api:3.1.0
~~~

**Question:** Write the relative paths of the POM and JAR.

**Answer:**

~~~text
org/example/logging/log-api/3.1.0/log-api-3.1.0.pom
org/example/logging/log-api/3.1.0/log-api-3.1.0.jar
~~~

### Exercise 2: Identifying Classifiers

A module has GAV `com.acme:codec:2.0.0` and also publishes a source JAR and Javadoc JAR.

**Question:** What are the two additional filenames?

**Answer:**

~~~text
codec-2.0.0-sources.jar
codec-2.0.0-javadoc.jar
~~~

Both files reside inside `com/acme/codec/2.0.0/` alongside the POM and main JAR.

### Exercise 3: Distinguishing POM Packaging

An artifact has coordinates `com.acme:platform-bom:2.0.0` and `pom` packaging.

**Question:** Is `platform-bom-2.0.0.jar` required in the bundle?

**Answer:** No. A BOM is normally published as a POM. The main file is `platform-bom-2.0.0.pom`; signatures/checksums and related metadata may accompany it.

### Exercise 4: Spotting a Broken Bundle

A bundle contains `date-kit-1.2.0.jar` and `date-kit-1.2.0.pom` directly at the root directory, with no `group`/`artifact`/`version` directories.

**Question:** Why is this structure unsuitable and how should it be fixed?

**Answer:** The structure flattened the paths and no longer represents GAV. Files must be placed under the `groupId` path with dots replaced by slashes, followed by `artifactId/version`, while keeping conventional filenames.

### Exercise 5: Snapshot Timestamps

A snapshot repository stores actual builds with timestamps and build numbers inside the `1.3.0-SNAPSHOT` folder.

**Question:** Why can you not simply rename the file to `1.3.0-SNAPSHOT.jar` and delete the metadata?

**Answer:** Snapshot metadata maps the base version to the actual timestamp/build-number filename. Deleting metadata leaves tools without the information needed to find the right snapshot build.

### Exercise 6: Checking a Multi-Module Bundle

A project has `platform-api`, `platform-core`, and `platform-bom`, all at version `2.0.0`.

**Question:** Where should each module be placed and what main artifact type does the BOM module need?

**Answer:** Each module has its own directory under `groupId/artifactId/2.0.0`. `platform-api` and `platform-core` can have POM/JAR and corresponding classifiers; `platform-bom` with `pom` packaging usually has a POM and does not need a main JAR.

A deployment bundle passes requirements when **every artifact is placed at the exact path derived from its GAV, classifier, and extension**, POM/metadata/signatures accompany the exact files, and structure is preserved from staging to repository. Following Maven Repository Layout enables Maven, Gradle, and consumers to locate, download, and verify JVM libraries consistently.
