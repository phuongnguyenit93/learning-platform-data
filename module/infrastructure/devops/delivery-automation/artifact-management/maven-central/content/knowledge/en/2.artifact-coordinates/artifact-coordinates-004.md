# Mapping Coordinates to Paths Using Maven Repository Layout

When an application declares a dependency `groupId:artifactId:version` (GAV), Maven or Gradle must locate the corresponding files in the repository. **Maven Repository Layout** defines how coordinates translate into consistent directory paths and filenames. Understanding this rule helps read library download URLs, inspect a Maven Central release, diagnose `artifact not found` errors, and reconcile artifacts published by CI/CD pipelines.

This lesson belongs to the **Artifact Identification** section of the JVM library distribution workflow to Maven Central. Coordinates below are **hypothetical examples**, used to illustrate path structure; they do not imply those libraries have actually been published.

## 1. GAV Coordinates and Each Component's Role

A JVM library is typically identified by three components:

| Component | Example | Meaning for paths |
| --- | --- | --- |
| `groupId` | `com.example.telemetry` | Identifies group/organization; dots (`.`) are converted into slashes (`/`). |
| `artifactId` | `metrics-client` | Artifact name; preserved as one directory level and as the filename prefix. |
| `version` | `1.4.2` | Distributed version; serves as the next directory level and the next segment of filenames. |

Example GAV:

```text
com.example.telemetry:metrics-client:1.4.2
```

Colons are used solely to **separate coordinates in dependency declarations**; they never appear in repository paths. `groupId` also does not automatically prove namespace ownership: when publishing to Maven Central, publishers must still satisfy namespace verification and dedicated publishing requirements.

To distinguish different files of the same version, an artifact may also carry:

- **`extension`**: file format, such as `jar`, `pom`, `aar`, or `war`.
- **`classifier`** (optional): suffix added to filename, commonly `sources`, `javadoc`, or `tests`.

`classifier` and `extension` affect **the filename**, without changing the three directory levels derived from GAV. `type` or `packaging` configurations in Maven can map to specific extensions/classifiers; therefore do not assume every artifact kind has a suffix identical to its `type` name.

## 2. Mapping Formula for a Standard Release

For a fixed release version, the relative path under Maven Repository Layout is:

```text
<groupId: replace "." with "/">/<artifactId>/<version>/<artifactId>-<version>[-<classifier>].<extension>
```

In this formula, the `[-<classifier>]` portion appears only when the file has a classifier.

Applying this to `com.example.telemetry:metrics-client:1.4.2`:

1. Convert `groupId`: `com.example.telemetry` → `com/example/telemetry`.
2. Append `artifactId` and `version`: `com/example/telemetry/metrics-client/1.4.2/`.
3. Construct filename: `metrics-client-1.4.2.jar` for the main JAR.
4. Append the relative path to the repository base URL.

Resulting path:

```text
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.jar
```

If using Maven Central's base URL `https://repo.maven.apache.org/maven2/`, the URL **illustrating how the segments join** is:

```text
https://repo.maven.apache.org/maven2/com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.jar
```

This illustrative URL may return `404` because the GAV used is hypothetical. What matters is the **URL assembly rule**, not the existence of the example artifact.

> **Note:** Replace dots **only within `groupId`** with `/`. Do not replace dots in `version`, do not split `artifactId` on hyphens, and never insert colons into paths.

## 3. One GAV Can Produce Multiple Files in the Same Directory

Inside the same `1.4.2/` directory, a typical JAR release can include:

```text
com/example/telemetry/metrics-client/
├── maven-metadata.xml
└── 1.4.2/
    ├── metrics-client-1.4.2.pom
    ├── metrics-client-1.4.2.jar
    ├── metrics-client-1.4.2-sources.jar
    ├── metrics-client-1.4.2-javadoc.jar
    ├── metrics-client-1.4.2.pom.asc
    ├── metrics-client-1.4.2.jar.asc
    ├── metrics-client-1.4.2-sources.jar.asc
    └── metrics-client-1.4.2-javadoc.jar.asc
```

This is an **example layout**, not a guarantee that every repository or every release type contains all listed files. Beyond these files, repositories may serve checksums with corresponding extensions.

| File | Relative path under version directory | Purpose |
| --- | --- | --- |
| POM | `metrics-client-1.4.2.pom` | Describes project, coordinates, license, developers, and published dependencies. |
| Main JAR | `metrics-client-1.4.2.jar` | Contains compiled code or resources of a Java/Kotlin library. |
| Sources JAR | `metrics-client-1.4.2-sources.jar` | Lets IDEs and users view source code for the release. |
| Documentation JAR | `metrics-client-1.4.2-javadoc.jar` | Provides packaged API documentation. |
| Signature | `<filename>.asc` | Detached OpenPGP signature for the signed file; used to verify authenticity/integrity against a trusted key. |

A POM can exist without a main JAR, such as for artifacts with `packaging=pom` publishing a BOM or parent POM. Hence, the absence of `artifactId-version.jar` is **not enough** to conclude the entire coordinate is broken; inspect `packaging` and the requested artifact type.

### Comparing Paths With Classifiers

Still using one GAV, selecting multiple files:

```text
# Main JAR (no classifier)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.jar

# Sources (classifier = sources, extension = jar)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2-sources.jar

# Documentation (classifier = javadoc, extension = jar)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2-javadoc.jar

# POM (extension = pom, no classifier)
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.pom
```

There is no separate `sources/` or `javadoc/` directory in standard Maven Repository Layout. All files in this example sit together under `1.4.2/`.

## 4. Where Does Metadata Live and What Is It Used For?

Besides per-version files, a Maven repository usually has `maven-metadata.xml` at the **artifact** level:

```text
com/example/telemetry/metrics-client/maven-metadata.xml
```

Metadata here can supply available versions and details like `latest`, `release`, or update timestamps. It helps tools look up version info. Meanwhile, to fetch the specific POM of version `1.4.2`, tools enter the version directory:

```text
com/example/telemetry/metrics-client/1.4.2/metrics-client-1.4.2.pom
```

**Distinguish the two locations:** `maven-metadata.xml` at the artifact level describes the version list/summary; `artifactId-version.pom` at the version level describes that specific release itself.

Ordinary applications should declare explicit release versions for better build reproducibility. Regardless of metadata, a dependency using a fixed version still maps directly to the exact version directory per the rule above.

## 5. Distinguishing Releases and SNAPSHOTs

For a **release** such as `1.4.2`, the version directory name and the version segment inside filenames are identical:

```text
.../metrics-client/1.4.2/metrics-client-1.4.2.jar
```

For a **SNAPSHOT** in a snapshot-enabled repository, the declared version may be `1.4.3-SNAPSHOT`. When the repository stores timestamped snapshots, the **directory name** keeps the base version `1.4.3-SNAPSHOT`, whereas the **filename** contains the snapshot version resolved from metadata:

```text
.../metrics-client/1.4.3-SNAPSHOT/
    metrics-client-1.4.3-20261130.043012-2.jar
```

In this example, the timestamp and build number are illustrative only. Maven uses metadata inside the snapshot directory to locate the actual file. Some repositories may use non-timestamped snapshots; never deduce snapshot filenames purely by mechanical string substitution.

**Maven Central is a release repository**: do not publish `-SNAPSHOT` versions to Maven Central's release repository. When testing development builds, use an appropriate snapshot repository; when releasing to Central, pick a fixed release version and re-prepare the POM, signatures, and required release files.

## 6. Maven and Gradle Use the Same Mapping Rules

In Maven, dependencies are declared in XML:

```xml
<dependency>
    <groupId>com.example.telemetry</groupId>
    <artifactId>metrics-client</artifactId>
    <version>1.4.2</version>
</dependency>
```

In Gradle Kotlin DSL, the equivalent configuration is:

```kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("com.example.telemetry:metrics-client:1.4.2")
}
```

Both tools understand the same coordinates. When accessing a Maven-compatible repository, they look up the POM and required artifacts following Maven Repository Layout. The POM specifies which transitive dependencies must be resolved; the JAR filename alone does not supply that information.

On the publishing side, Maven or Gradle plugins produce a set of artifacts matching configured project coordinates. Publishing to Maven Central must also ensure a verified namespace, proper POM metadata, signatures, and verified release contents. **A valid path is only a necessary condition**, not a guarantee that Central will accept the release automatically.

## 7. Quick Ways to Verify an Artifact Before and After Publishing

Suppose a publishing configuration declares `com.example.telemetry:metrics-client:1.4.2`. You can check sequentially:

1. **Cross-check POM:** `groupId`, `artifactId`, and `version` in the POM must specify the exact intended coordinates (accounting for inheritance from `parent`).
2. **Compute path:** expect directory `com/example/telemetry/metrics-client/1.4.2/` and POM file `metrics-client-1.4.2.pom`.
3. **Cross-check distribution files:** for `jar` libraries, confirm the main JAR and, where applicable, `sources`/`javadoc` JARs reside in the same version directory with exact names.
4. **Check signatures:** detached `.asc` signatures must pair with the exact signed files; the `.asc` suffix is appended **after** the full filename.
5. **Check repository and access:** if the dependency manager returns `404`, inspect repository URL, GAV, and publish/sync status before concluding the artifact is lost.
6. **Test consuming the version:** use Maven/Gradle to declare the newly published release GAV and verify tools download and resolve dependencies cleanly.

### Common Mistakes

| Symptom | Common mistake | Fix |
| --- | --- | --- |
| `404` on artifact URL | Leaving `com.example.telemetry` intact in path | Convert to `com/example/telemetry`. |
| `sources` file not found | Creating a `sources/` subdirectory | Place `metrics-client-1.4.2-sources.jar` directly inside `1.4.2/`. |
| Version mismatch | Directory `1.4.2/` yet JAR named `metrics-client-1.4.3.jar` | For releases, align versions across POM, path, and filename. |
| Cannot download POM | Uploading only the main JAR | Publish POM with matching coordinates and filename. |
| Confusing namespace with Java package | Inferring `groupId` from package structure inside the JAR | Read `groupId` from publishing/POM config; the two naming systems can differ. |
| Snapshot not found by fixed name | Assuming `...-SNAPSHOT.jar` is always the physical filename | Read snapshot metadata in a snapshot-enabled repository. |

## 8. Practice Mapping Coordinates Yourself

Given the following hypothetical library:

```text
groupId    = dev.team.platform
artifactId = cache-api
version    = 0.9.0
classifier = javadoc
extension  = jar
```

Compute: (a) relative path of the documentation JAR, (b) POM path, and (c) artifact-level metadata path.

<details>
<summary>Answer and explanation</summary>

```text
(a) dev/team/platform/cache-api/0.9.0/cache-api-0.9.0-javadoc.jar
(b) dev/team/platform/cache-api/0.9.0/cache-api-0.9.0.pom
(c) dev/team/platform/cache-api/maven-metadata.xml
```

Because `dev.team.platform` becomes `dev/team/platform`, all files of version `0.9.0` reside under the same directory. Only the documentation file carries the `-javadoc` classifier suffix; artifact-level metadata sits outside the version directory.

</details>

The core takeaway when operating Maven Central is that **GAV coordinates determine the directory hierarchy**, while **classifier and extension determine file variants** inside that directory. Using this rule, you can precompute paths, compare against release bundles, and pinpoint where to inspect whenever Maven, Gradle, or CI/CD encounters library distribution errors.
