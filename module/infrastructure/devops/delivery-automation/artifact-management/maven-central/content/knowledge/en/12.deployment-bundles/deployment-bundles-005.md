# Checking Coordinate, Filename, and Version Consistency Across the Entire Bundle

A deployment bundle can contain many files, yet all of them must describe **the exact same release**. If the POM states `org.acme.libs:vector-core:1.2.0` while the directory is `1.2.1`, or the JAR is named `vector-core-1.2.0.jar` while the signature file was created for different content, consumers can download the wrong file or fail to verify the artifact. Central Publisher Portal inspects bundle structure and required components before allowing publishing.

Within the **Deployment Bundles** chapter of the **DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL** module, this lesson guides consistency verification from GAV coordinates to Maven Repository Layout paths, filenames, classifiers, extensions, POM, versions, checksums, and signatures. Examples use an illustrative JVM library; when releasing for real, substitute your project's verified GAV and artifact list.

## 1. What Is a Bundle and Why Must the Whole Bundle Be Checked?

A **deployment bundle** is an archive containing the components and accompanying files required for a release. Central Publisher Portal accepts archives in common formats such as ZIP or TAR.GZ; the internal structure must follow Maven Repository Layout. One archive can contain multiple components, yet each component must sit under its exact `groupId/artifactId/version` branch.

A bundle is not an arbitrary ZIP containing source code and build outputs. Upon extraction, the Portal must find files at paths Maven/Gradle can resolve from coordinates. If the archive wraps everything in an extra outer directory not in the layout, has wrong filenames, or lacks metadata, validation can fail.

Checks must answer simultaneously:

- Do the POM, path, and filenames share the same GAV?
- Do filenames have the right extensions and classifiers?
- Do all files belonging to the same release share the same version?
- Do the main artifact, sources, Javadoc, and secondary files have accurate contents?
- Do checksums and signatures match each original file?
- Does the bundle have complete metadata and contain no unexpected files?

**Do not check files individually and conclude the bundle is valid.** Consistency is confirmed only when the entire directory tree, filenames, contents, and verification files align.

## 2. From GAV to Maven Repository Layout Paths

Standard coordinates of a component are:

~~~text
groupId:artifactId:version
~~~

Suppose the example library has GAV:

~~~text
org.acme.libs:vector-core:1.2.0
~~~

Maven converts `groupId` to a path by replacing dots `.` with slashes `/`:

~~~text
org.acme.libs  ->  org/acme/libs
~~~

Then append `artifactId` and `version`:

~~~text
<repository-root>/
  org/acme/libs/
    vector-core/
      1.2.0/
        vector-core-1.2.0.pom
        vector-core-1.2.0.jar
~~~

General rule:

~~~text
<groupId with dots replaced by slashes>/<artifactId>/<version>/
    <artifactId>-<version>.<extension>
~~~

If the artifact has a classifier:

~~~text
<groupId path>/<artifactId>/<version>/
    <artifactId>-<version>-<classifier>.<extension>
~~~

Example:

| GAV / attribute | Value |
| --- | --- |
| groupId | `org.acme.libs` |
| groupId path | `org/acme/libs` |
| artifactId | `vector-core` |
| version | `1.2.0` |
| main extension | `jar` |
| classifier | None for main JAR; `sources` or `javadoc` for secondary artifacts |

With this GAV, the version directory must be `1.2.0`, not `v1.2.0`, `1.2`, `1.2.0-release`, or any value differing from the POM. Filenames use a hyphen between `artifactId` and `version`; do not prepend `groupId` to the filename per Maven Repository Layout rules.

Maven Repository Layout also governs the placement of POMs, classified artifacts, `.asc` signatures, and checksums. See [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html).

## 3. Checking Filenames: Extension and Classifier

An artifact file is identified by multiple attributes: `groupId`, `artifactId`, `version`, `classifier` (if any), and `extension`. In Maven filenames, the classifier appears after `version` and before `extension`.

For `vector-core:1.2.0`, valid example names are:

| Filename | Classifier | Extension | Role |
| --- | --- | --- | --- |
| `vector-core-1.2.0.jar` | None | `jar` | Main binary |
| `vector-core-1.2.0.pom` | None | `pom` | Maven metadata |
| `vector-core-1.2.0-sources.jar` | `sources` | `jar` | Source code |
| `vector-core-1.2.0-javadoc.jar` | `javadoc` | `jar` | API documentation |
| `vector-core-1.2.0-tests.jar` | `tests` | `jar` | Test artifact if intentionally published by the project |
| `vector-core-1.2.0-linux-x86_64.jar` | `linux-x86_64` | `jar` | Platform variant if published by the project |

Some common invalid names:

| Wrong name | Reason |
| --- | --- |
| `vector-core.jar` | Missing version |
| `vector-core-1.2.jar` | Version does not match release |
| `vector-core-sources-1.2.0.jar` | Classifier in wrong position |
| `vector-core-1.2.0.jar.sources` | Extension/classifier does not follow Maven layout |
| `org.acme.libs-vector-core-1.2.0.jar` | Putting groupId into filename breaks standard layout |
| `vector-core-1.2.0-v2.jar` | `v2` is parsed as classifier; if meant as version, name and directory are wrong |

Do not infer classifiers from folder names or JAR contents. They must be intentionally declared/attached in the publication. A new classifier also does not create a new version: `vector-core-1.2.0-sources.jar` still belongs to the same GAV `org.acme.libs:vector-core:1.2.0`.

## 4. Comparing the POM with Paths and Artifact Names

The POM is metadata carrying its own coordinates. For the main artifact `vector-core-1.2.0.jar`, the corresponding POM is `vector-core-1.2.0.pom` in the same version directory. Inside the POM, GAV values must match the path:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>org.acme.libs</groupId>
    <artifactId>vector-core</artifactId>
    <version>1.2.0</version>
    <packaging>jar</packaging>
    <name>Vector Core</name>
    <description>Core vector operations for JVM applications.</description>
    <url>https://example.org/vector-core</url>
</project>
~~~

The example above illustrates only coordinate-related fields; real POMs must include other required metadata such as licenses, developers, and SCM per Central requirements.

Check these four layers:

1. **Path:** `org/acme/libs/vector-core/1.2.0/`.
2. **POM filename:** `vector-core-1.2.0.pom`.
3. **POM contents:** `groupId=org.acme.libs`, `artifactId=vector-core`, `version=1.2.0`.
4. **Artifact filenames:** every file for the component must carry `vector-core-1.2.0` and an appropriate classifier/extension.

If any of the four layers diverges, consumers may find the right path yet receive a POM describing different coordinates, or tools may fail to locate the artifact for a declared dependency. Do not merely rename a file to match the folder if the POM or binary was actually built from another version; fix the version configuration source and regenerate the entire publication.

## 5. Release Versions Must Be Consistent

A release version must be uniform across:

- `version` in the POM.
- Version directory name in the bundle.
- POM and main artifact filenames.
- Sources/Javadoc and classifier artifact filenames.
- `.asc` signature and checksum sidecar filenames for each file.
- Release tag, release notes, and version configured in Maven/Gradle.
- Build/provenance records stored for the release.

For example, if the release is `1.2.0`, do not mix `1.2.0`, `1.2.0-SNAPSHOT`, and `1.2.1` in the same file set merely because files were created in different build steps.

**Maven Central does not accept release versions ending in `-SNAPSHOT`.** SNAPSHOTs are for development versions and use separate storage rules in snapshot-enabled repositories. When preparing a release, set a fixed version, not a dynamic or snapshot version.

Consistent example:

~~~text
POM version:                 1.2.0
Version directory:           1.2.0/
Main JAR:                    vector-core-1.2.0.jar
Sources JAR:                 vector-core-1.2.0-sources.jar
Javadoc JAR:                 vector-core-1.2.0-javadoc.jar
Git release tag:             vector-core-1.2.0
~~~

A classic failure mode is generating the POM before bumping the version while rebuilding the JAR afterward. Whenever the version changes, regenerate the POM, artifacts, signatures, and checksums from the same source/build state. Never reuse old `.asc` or checksum files for new files even if filenames did not change.

## 6. Complete Bundle Structure for One Component

For a standard JAR library, Central requires the POM, main JAR, sources JAR, and Javadoc JAR. Every published artifact must have GPG/PGP signatures and checksums per requirements. The example below illustrates a minimal set for component `org.acme.libs:vector-core:1.2.0`:

~~~text
bundle.zip
└── org/
    └── acme/
        └── libs/
            └── vector-core/
                └── 1.2.0/
                    ├── vector-core-1.2.0.pom
                    ├── vector-core-1.2.0.pom.asc
                    ├── vector-core-1.2.0.pom.md5
                    ├── vector-core-1.2.0.pom.sha1
                    ├── vector-core-1.2.0.jar
                    ├── vector-core-1.2.0.jar.asc
                    ├── vector-core-1.2.0.jar.md5
                    ├── vector-core-1.2.0.jar.sha1
                    ├── vector-core-1.2.0-sources.jar
                    ├── vector-core-1.2.0-sources.jar.asc
                    ├── vector-core-1.2.0-sources.jar.md5
                    ├── vector-core-1.2.0-sources.jar.sha1
                    ├── vector-core-1.2.0-javadoc.jar
                    ├── vector-core-1.2.0-javadoc.jar.asc
                    ├── vector-core-1.2.0-javadoc.jar.md5
                    └── vector-core-1.2.0-javadoc.jar.sha1
~~~

For components with `packaging=pom` such as a BOM or parent POM, there is no main JAR; the sources/Javadoc requirement applies to projects with packaging other than `pom`. If a publication contains multiple modules, each component must have its own `groupId/artifactId/version` directory and file set per its coordinates.

Central requires `.md5` and `.sha1`; `.sha256` and `.sha512` are supported but optional per current requirements documentation. Each published original file requires a corresponding `.asc` signature file. `.asc` files do not need checksum sidecars; checksum files also do not need `.asc` signature files. See [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/).

## 7. Checking Signatures and Checksums Against Exact Files

Every signature and checksum must correspond to the **exact byte contents** of its file. A filename can look right while the signature still fails if the JAR was rebuilt after signing.

Example pairs:

~~~text
vector-core-1.2.0.jar       <-> vector-core-1.2.0.jar.asc
vector-core-1.2.0.jar       <-> vector-core-1.2.0.jar.md5
vector-core-1.2.0.jar       <-> vector-core-1.2.0.jar.sha1

vector-core-1.2.0.pom      <-> vector-core-1.2.0.pom.asc
vector-core-1.2.0.pom      <-> vector-core-1.2.0.pom.md5
vector-core-1.2.0.pom      <-> vector-core-1.2.0.pom.sha1
~~~

Repeat similarly for sources, Javadoc, and any other secondary artifacts.

### 7.1. Checking Checksums

Checksum sidecars contain the hex digest of the file's checksum. Recompute from the original file and compare against `.md5`/`.sha1` contents. Linux example:

~~~bash
md5sum vector-core-1.2.0.jar
sha1sum vector-core-1.2.0.jar
sha256sum vector-core-1.2.0.jar
~~~

The recomputed value must match the value in the corresponding sidecar. SHA-256 can be used additionally for internal checks even when SHA-256 sidecars are not mandatory. Never use the checksum of another similarly named file or copy sidecars from an earlier build.

### 7.2. Checking PGP Signatures

Example:

~~~bash
gpg --verify vector-core-1.2.0.jar.asc vector-core-1.2.0.jar
gpg --verify vector-core-1.2.0.pom.asc vector-core-1.2.0.pom
~~~

A valid signature is meaningful only when the public key/fingerprint is verified as belonging to the right publisher. Also check the fingerprint publication source per project policy. Do not see `Good signature` and conclude the artifact is safe or definitely built from expected sources; a signature proves the file matches the signing key, not replacing provenance and review.

If any original file is edited after generating signatures/checksums, regenerate signatures and checksums for the new file. Never modify the POM, JAR, or sources/Javadoc after the signing step.

## 8. Multiple Components in the Same Bundle

One upload can contain multiple components. For example, a project releases two modules:

~~~text
org.acme.libs:vector-core:1.2.0
org.acme.libs:vector-adapter:1.2.0
~~~

Structure:

~~~text
org/
└── acme/
    └── libs/
        ├── vector-core/
        │   └── 1.2.0/
        │       ├── vector-core-1.2.0.pom
        │       ├── vector-core-1.2.0.jar
        │       └── ...
        └── vector-adapter/
            └── 1.2.0/
                ├── vector-adapter-1.2.0.pom
                ├── vector-adapter-1.2.0.jar
                └── ...
~~~

Each component has its own `artifactId` and set of POM/artifact/signature/checksum files. Do not place both JARs in the same version folder under a shared name, and do not use one POM as metadata for multiple distinct `artifactId`s.

With multi-module builds, check whether modules share a uniform version by design or have independent versions. If `vector-core` is `1.2.0` while `vector-adapter` is `2.0.0`, the structure must reflect each version accurately. Do not grab one global version variable and apply it to everything if actual publications use different versions.

An archive can contain multiple components, which does not mean every component must share the same `artifactId` or `version`. The requirement is that each individual branch is valid and all metadata/files of that branch are consistent.

## 9. Checking the Archive Before Upload

Central Publisher Portal supports archives such as ZIP and TAR.GZ. Per current upload documentation, the archive limit is **1 GB**; each publishing request uploads one archive, and an archive can contain multiple components. The archive must be extractable and follow Maven Repository Layout. See [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/).

### 9.1. Checking Format and Extractability

For ZIP:

~~~bash
unzip -t bundle.zip
unzip -Z1 bundle.zip
~~~

For TAR.GZ:

~~~bash
tar -tzf bundle.tar.gz
~~~

Verify:

- Archive opens cleanly and is not corrupted.
- Size is below the limit published by the Portal.
- Top-level path inside is `groupId` with dots replaced by slashes; no unnecessary wrapper directories.
- No path traversal, absolute paths, or out-of-release files.
- Every component sits in its exact `artifact`/`version` branch.

### 9.2. Checking the Extracted File List

Extract into a clean staging directory, then list:

~~~bash
find staging -type f -print | sort
~~~

Compare the list against the expected release manifest. Do not blindly use `target/` or `build/` as the bundle root; they often contain test reports, temp files, logs, debug files, or outputs from other plugins. Copy only the exact files to publish according to an allowlist.

If the archive has an extra folder like `release/`, `dist/`, or `bundle/` outside the `groupId` path, check whether upon extraction the Portal sees the `groupId` path directly under the root. An archive can extract cleanly yet still have an invalid structure.

## 10. Checking the POM and Artifact Contents

Beyond filenames, inspect internal metadata:

- Does the POM have the right GAV and packaging?
- Does the POM have `name`, `description`, `url`, licenses, developers, and SCM per Central requirements?
- Are dependencies in the POM sufficient for users to resolve transitive dependencies?
- Does the Sources JAR contain source code matching the binary?
- Does the Javadoc JAR contain documentation for the published API?
- Does the main JAR contain expected classes/packages and no secret files or accidental build outputs?
- Do artifact classifiers accurately describe variants and match consumption documentation?

Suggested inspection commands:

~~~bash
jar tf staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.jar
jar tf staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0-sources.jar
jar tf staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0-javadoc.jar
~~~

To read the extracted POM, use:

~~~bash
sed -n '1,220p' staging/org/acme/libs/vector-core/1.2.0/vector-core-1.2.0.pom
~~~

If a JAR/ZIP is generated from user data or complex build scripts, also inspect nested archive contents and resources. A valid filename does not guarantee valid contents.

## 11. Pre-Submission Check Workflow for Central Publisher Portal

Preflight checks can be split into gates:

~~~mermaid
flowchart TD
    A["Lock GAV and release version"] --> B["Generate POM and artifacts"]
    B --> C["Generate sources/Javadoc and secondary artifacts"]
    C --> D["Sign each original file and generate checksums"]
    D --> E["Arrange files per Maven Repository Layout"]
    E --> F["Check POM, paths, filenames, and version"]
    F --> G{"All consistent?"}
    G -- "No" --> X["Stop, fix configuration, and rebuild bundle"]
    G -- "Yes" --> H["Inspect archive and file list"]
    H --> I["Upload archive to Central Portal"]
    I --> J["Monitor Validation Results"]
    J --> K{"Validation passed?"}
    K -- "No" --> X
    K -- "Yes" --> L["Publish Component"]
    L --> M["Verify published artifacts"]
~~~

Practical preflight checklist:

1. Lock `groupId`, `artifactId`, `version`, and confirm the namespace permits that `groupId`.
2. Generate the POM from the exact release configuration.
3. Generate the main JAR, sources JAR, Javadoc JAR, and defined secondary artifacts.
4. Inspect POM contents, especially GAV and required metadata.
5. Generate `.asc` signatures and `.md5`, `.sha1` checksums for required files.
6. Match each original file against its corresponding sidecars.
7. Place everything under the exact `groupId/artifactId/version` path.
8. Verify the archive extracts cleanly and the file list matches the manifest.
9. Upload only archives that passed preflight.
10. Read Validation Results in the Portal; address every error before submitting a new deployment.

Portal validation does not replace internal checks. If validation fails, read the errors, fix source/build/publication, and create a new bundle. Never manually patch a few files inside an old archive without regenerating related checksums/signatures.

## 12. Differences Between the Maven Plugin and Hand-Built Bundles

If using `central-publishing-maven-plugin`, the plugin can generate checksums for files in the bundle; plugin documentation notes it generates supported checksums by default. However, the plugin **does not generate every prerequisite** for a valid bundle: the project must still configure sources/Javadoc generation, GPG/PGP signing, and required POM metadata. See [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/).

If using Gradle or packaging the archive yourself, responsibility for verifying files rests on the project's build pipeline. Do not assume a publishing plugin will auto-fix artifact names, auto-sync versions, or auto-populate valid POM content. Inspect exactly which files the publish task generates and which files actually enter the archive.

Some build plugins may generate checksums for `.asc` signature files themselves; these extra checksum files are generally unnecessary for Maven Central and inflate file counts. Review outputs to avoid superfluous files, yet never omit required checksums of original artifacts. See [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/).

## 13. Common Errors and Remedies

| Symptom | Possible cause | Remedy |
| --- | --- | --- |
| Portal cannot find component in archive | Wrong `groupId/artifactId/version` folder or extra wrapper directory | Inspect extracted tree and compare against Maven Repository Layout |
| POM coordinates do not match path | Build used a different version/group than folder name | Fix GAV configuration source and regenerate POM/bundle |
| Missing sources or Javadoc | Source/docs plugin did not run or artifact not attached | Configure build to produce right classifiers then regenerate signatures/checksums |
| Missing `.md5` or `.sha1` | Required sidecars not generated for original files | Generate accurate checksums for every published file |
| Invalid signature | File edited after signing, wrong file signed, or wrong key | Rebuild, re-sign, and verify fingerprint |
| Wrong classifier name | Classifier placed after extension or mismatched publication | Use `artifactId-version-classifier.extension` pattern |
| `-SNAPSHOT` present in release | Version not switched to release | Lock release version and rebuild everything |
| One component in multi-module bundle fails | Module has incomplete own GAV or sidecars | Inspect each component independently against manifest |
| Bundle too large or unopenable | Archive exceeds limit or ZIP/TAR.GZ corrupted | Check size, recreate archive, and run test command |
| Unwanted files in bundle | Packaged entire `target/`/`build/` or workspace | Use a clean staging directory, copy via allowlist |
| POM in bundle older than JAR | POM not regenerated after version change | Generate POM and artifacts from the same release state |
| Sidecars exist yet hashes mismatch | Original file rebuilt after checksums | Recompute checksums and re-sign after contents stabilize |

## 14. Practice Exercise and Self-Check Questions

**Exercise.** A team is preparing to release `com.acme.platform:vector-client:2.3.0`. The current bundle contains these files:

~~~text
com/acme/platform/vector-client/2.3.0/
  vector-client-2.3.0.pom
  vector-client-2.3.0.jar
  vector-client-2.3.0-sources.jar
  vector-client-2.3.1-javadoc.jar
  vector-client-2.3.0.jar.asc
  vector-client-2.3.0.pom.asc
  vector-client-2.3.0.jar.sha1
  vector-client-2.3.0.pom.sha1
~~~

Perform the following:

1. Find inconsistencies between the POM, directory, and filenames.
2. List required files still missing per Central requirements.
3. Verify whether the version in the POM and JAR contents belong to the same release.
4. Regenerate sources/Javadoc if needed, then generate signatures and checksums for each original file.
5. Create a bundle manifest and verify every path, filename, and sidecar.
6. Confirm the archive extracts cleanly and has no extra wrapper directory.
7. Write a `PASS/FAIL` preflight report with concrete evidence.

**Question 1.** For GAV `org.acme.libs:vector-core:1.2.0`, does the repository path start with `org.acme/libs` or `org/acme/libs`?

**Answer:** `org/acme/libs`. Maven converts every dot in `groupId` into a slash.

**Question 2.** Which version and classifier does `vector-core-1.2.0-sources.jar` belong to?

**Answer:** Version `1.2.0`, classifier `sources`, extension `jar`. It is still an auxiliary artifact belonging to the same GAV as the main JAR.

**Question 3.** Is it necessary to generate `vector-core-1.2.0.jar.asc.sha1`?

**Answer:** No per current Central requirements. `.asc` files do not need checksum sidecars; checksum files also do not need `.asc` signatures. Original files such as JAR/POM/sources/Javadoc need corresponding signatures and checksums.

**Question 4.** The POM specifies version `2.3.0`, yet the folder and JAR are both `2.3.1`. Can you just edit the POM to match?

**Answer:** You should not. Determine the actual intended release, then regenerate the POM, JAR, sources/Javadoc, signatures, and checksums from the same version/source. Editing a single file alone does not prove the binary was built from that release.

**Question 5.** Is a bundle containing two modules with different versions valid?

**Answer:** It can be. Each component has its own `groupId/artifactId/version` branch and its own files must be consistent. It is not mandatory for every component in the archive to share the same version if the project designs independent versioning.

**Question 6.** Does `central-publishing-maven-plugin` guarantee all required files like sources, Javadoc, and signatures are generated automatically?

**Answer:** No. The plugin can generate checksums for files in the bundle, yet the build must still be configured to produce sources/Javadoc, signatures, and required POM metadata.

---

## Official References

- [Sonatype — Publishing by Uploading a Bundle](https://central.sonatype.org/publish/publish-portal-upload/)
- [Sonatype — Publishing Requirements](https://central.sonatype.org/publish/requirements/)
- [Sonatype — Publishing by Using the Maven Plugin](https://central.sonatype.org/publish/publish-portal-maven/)
- [Sonatype — Reducing Publishing Usage](https://central.sonatype.org/publish/reducing-publishing-usage/)
- [Sonatype — Immutability of Published Components](https://central.sonatype.org/publish/requirements/immutability/)
- [Apache Maven — Repository Layout](https://maven.apache.org/repository/layout.html)
- [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html)

Central rules can change; before each release, consult the official Requirements and Upload pages. GAV examples in this lesson are illustrative only and do not represent existing artifacts.

**Operational principle:** Lock a single GAV and a single release state, generate all files from the same source, lay them out per Maven Repository Layout, and verify POM/path/filename/version along with signatures/checksums before uploading. A bundle is ready only when every component and its sidecars are consistent.
