# Understanding groupId, artifactId, version, classifier, and extension Coordinates in Maven Repositories

## 1. Objectives and Context

In the **Sonatype Nexus Repository** artifact management system, a JAR file is not identified solely by a name like `orders-client.jar`. Maven requires a **set of coordinates** to locate the exact library, version, and file variant during a build. Those coordinates also determine the artifact storage path inside a `maven2` repository in Nexus.

In the **Maven Repositories** chapter, this lesson focuses on five fields:

**`groupId`, `artifactId`, `version`, `classifier`, and `extension`.**

After this lesson, you will be able to explain the role of each field, translate coordinates into artifact paths, distinguish the main JAR from the POM, source JAR, and test JAR, read dependencies in `pom.xml`, spot confusion between `packaging`/`type`/`extension`, understand SNAPSHOT artifacts, and apply these coordinates when managing Hosted/Proxy/Group repositories, read/write permissions, and CI/CD in Nexus.

> **Consistent sample scenario:** the development team publishes a Java library named `orders-client` to the organization's Maven Hosted repository. Backend applications download this library from a Maven Group; at the same time, the Group can include a Maven Proxy to fetch external libraries. All domains, paths, versions, and checksums in the examples are illustrative data.

## 2. What Are Maven Coordinates?

**GAV** is the triplet that identifies a **module at a specific version**:

```text
groupId:artifactId:version

com.acme.platform:orders-client:1.4.2
```

To select a **specific artifact file** attached to the same module, Maven also evaluates **classifier** (which may be absent) and **extension**. The five-attribute set can be referred to as **GAVCE**:

```text
(groupId, artifactId, version, classifier?, extension)

(com.acme.platform, orders-client, 1.4.2, <none>,  jar)
(com.acme.platform, orders-client, 1.4.2, sources, jar)
(com.acme.platform, orders-client, 1.4.2, javadoc, jar)
(com.acme.platform, orders-client, 1.4.2, <none>,  pom)
```

| Attribute | Required in artifact identification? | Example | Meaning |
|---|---|---|---|
| **`groupId`** | Yes | `com.acme.platform` | Namespace/group owning the library; usually follows reverse domain name |
| **`artifactId`** | Yes | `orders-client` | Module or product name within the group |
| **`version`** | Yes | `1.4.2`, `1.5.0-SNAPSHOT` | Specific version published or requested for download |
| **`classifier`** | No | `sources`, `javadoc`, `tests` | Distinguishes **variants** attached to the same GAV |
| **`extension`** | Yes at file level | `jar`, `pom`, `war`, `zip` | File suffix/type of the artifact, excluding the dot |

Therefore:

- **Having the same GAV is not enough to uniquely identify every file**: the same GAV can have a JAR, POM, source JAR, and javadoc JAR.
- **Different classifiers are variants**, not different versions; `1.4.2-sources.jar` still belongs to **version `1.4.2`**.
- **Extension is different from classifier**: `jar` is the file type; `sources` is the variant label.
- **The Nexus repository name is not part of the coordinates**. The same coordinates can be found across Hosted, Proxy, or Group repositories, while repository configuration and access permissions determine where the client actually retrieves them from.

Apache Maven describes these attributes in [Maven Artifacts](https://maven.apache.org/repositories/artifacts.html) and naming conventions in [Naming Conventions](https://maven.apache.org/guides/mini/guide-naming-conventions.html).

## 3. Understanding Each Field Precisely

### 3.1. groupId: owning group and namespace

`groupId` usually comes from a domain name managed by the organization, written in reverse:

```text
com.acme.platform
org.apache.commons
io.example.services
```

An organization can divide this by product or team: `com.acme.billing`, `com.acme.identity`. Using group names with clear ownership helps prevent dependency conflicts and simplifies repository permission control. **This convention is not proof of domain ownership**: operators still need organizational policies for namespaces.

Maven converts dots in `groupId` into forward slashes in repository paths:

```text
groupId: com.acme.platform
path:    com/acme/platform/
```

In multi-module projects, child modules can inherit `groupId` from the parent POM; not seeing a `groupId` tag in the current XML snippet **does not mean** the artifact lacks a groupId. Inspect the **effective POM** when verification is needed.

### 3.2. artifactId: module name

`artifactId` identifies a component within the group:

```text
com.acme.platform:orders-api
com.acme.platform:orders-client
com.acme.platform:orders-bom
```

These three examples share the same `groupId` but have different `artifactId` values, meaning they are **three different modules**. Artifact names should be stable, recognizable, and follow consistent conventions such as lowercase letters and hyphens. **Do not equate `artifactId` with the final JAR filename** when a project configures `finalName` or a special packaging plugin: the file in the build output directory may be renamed, but the published path in the Maven repository layout still relies on the deployed coordinates.

### 3.3. version: release identifier

`version` distinguishes different releases of the same group/artifact:

```text
com.acme.platform:orders-client:1.4.0
com.acme.platform:orders-client:1.4.1
com.acme.platform:orders-client:1.4.2
com.acme.platform:orders-client:1.5.0-SNAPSHOT
```

Versions like `1.4.2` are typically **releases** and should be managed as immutable. The `-SNAPSHOT` suffix is a Maven convention for versions under active development: the same logical version name can point to a newer build published later. This affects caching, metadata, dependency updates, and retention policies in Nexus.

Do not use simple string comparison order to determine the latest version: Maven has its own version comparison rules, and certain pre-release labels can lead to non-intuitive behavior. For reproducible builds, choose fixed release versions and verify checksums/artifact provenance.

### 3.4. classifier: selecting a variant within the same GAV

A classifier is an **optional string** placed after the version in the filename, separated by a hyphen (`-`). Common values include:

| Classifier | Sample file | Purpose |
|---|---|---|
| *None* | `orders-client-1.4.2.jar` | Main JAR containing commonly used classes/resources |
| `sources` | `orders-client-1.4.2-sources.jar` | Attached source code for IDE lookup |
| `javadoc` | `orders-client-1.4.2-javadoc.jar` | Java API documentation generated by Javadoc |
| `tests` | `orders-client-1.4.2-tests.jar` | Attached JAR containing test classes if published by the project |
| `linux-x86_64` | `orders-client-1.4.2-linux-x86_64.jar` | Example of platform-specific customization, **exists only if created by the publisher** |

**Simply declaring a classifier does not make Nexus automatically generate the corresponding variant.** A Maven build plugin must **create and attach** the file to be published. The classifier is selected during download; if the repository does not have `-sources.jar`, requesting the `sources` classifier can return `404` even though the main JAR downloads fine.

### 3.5. extension: physical file suffix

`extension` indicates the file extension of the stored file:

```text
orders-client-1.4.2.jar
orders-client-1.4.2.pom
orders-client-1.4.2-sources.jar
orders-web-1.4.2.war
release-bundle-1.4.2.zip
```

In the first three filenames, `orders-client-1.4.2-sources.jar` has classifier `sources`, while its extension is still `jar`. `orders-client-1.4.2.pom` is the **POM metadata file** for the same GAV, with extension `pom`. An extension can consist of multiple parts, such as `tar.gz`, if supported by the artifact and publish/resolve tools; do not blindly split off only the last segment of the filename.

**Note:** `extension` in artifact coordinates is the file suffix. The phrase **Maven build extension** used in `pom.xml` to refer to plugins/extensions that augment the build process is a different concept, even though it uses the same English word.

## 4. Converting Coordinates into Maven Repository Paths

A standard Maven repository follows the layout rules described in [Maven Repository Layout](https://maven.apache.org/repository/layout.html):

```text
<groupId with . replaced by />/<artifactId>/<baseVersion>/
    <artifactId>-<resolvedVersion>[-<classifier>].<extension>
```

For a **release**, `baseVersion` and `resolvedVersion` are normally identical. The path corresponding to the coordinates:

```text
groupId    = com.acme.platform
artifactId = orders-client
version    = 1.4.2
classifier = (none)
extension  = jar
```

Will be:

```text
com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.jar
```

An **illustrative** download URL through a Nexus repository:

```text
https://nexus.example.internal/repository/maven-public/com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.jar
```

Split into two parts:

- **Repository base URL**: `https://nexus.example.internal/repository/maven-public/`.
- **Maven layout path**: `com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.jar`.

Changing the base URL from `maven-public` to `maven-releases` can change the **read source** without changing GAVCE or the artifact path structure—provided the repository is configured compatibly and actually contains or resolves the artifact.

### 4.1. Same GAV, multiple files

Suppose the pipeline publishes the main JAR, POM, sources, and javadoc:

```text
repository root
└── com/
    └── acme/
        └── platform/
            └── orders-client/
                └── 1.4.2/
                    ├── orders-client-1.4.2.jar
                    ├── orders-client-1.4.2.pom
                    ├── orders-client-1.4.2-sources.jar
                    └── orders-client-1.4.2-javadoc.jar
```

There may also be checksums, signatures, and metadata served by the publishing tool or repository; do not assume these four files are the entire contents. In Nexus, the Browse and Search views may group assets/components differently from how files are stored on disk; **never manually edit blob store directories** to construct a Maven layout.

### 4.2. Conversion table from GAVCE to filename

| Base coordinates | Classifier | Extension | Filename in the `1.4.2/` directory |
|---|---|---|---|
| `com.acme.platform:orders-client:1.4.2` | None | `jar` | `orders-client-1.4.2.jar` |
| Same GAV | None | `pom` | `orders-client-1.4.2.pom` |
| Same GAV | `sources` | `jar` | `orders-client-1.4.2-sources.jar` |
| Same GAV | `javadoc` | `jar` | `orders-client-1.4.2-javadoc.jar` |
| Same GAV | `tests` | `jar` | `orders-client-1.4.2-tests.jar` |
| Same GAV | `dist` | `zip` | `orders-client-1.4.2-dist.zip` |

The last row is a custom variant: it can only be resolved if the publisher **actually published that file**, not auto-generated by Maven or Nexus.

### 4.3. Parsing a filename back into coordinates

Example file:

```text
com/acme/platform/orders-client/1.4.2/orders-client-1.4.2-sources.jar
```

This yields `groupId=com.acme.platform`, `artifactId=orders-client`, `version=1.4.2`, `classifier=sources`, `extension=jar`. You must rely on **both the path and metadata**, because splitting a standalone filename on `-` is error-prone when `artifactId` or `version` contains hyphens. For SNAPSHOTs, timestamps and build numbers are also present, making guessing from filenames even less reliable.

## 5. Coordinates in POM: How to Declare a Dependency

Example of an application using `orders-client:1.4.2`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.apps</groupId>
  <artifactId>checkout-service</artifactId>
  <version>2.0.0</version>

  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>orders-client</artifactId>
      <version>1.4.2</version>
    </dependency>
  </dependencies>
</project>
```

Because `type` defaults to `jar` and there is no classifier, Maven resolves the main JAR along with the POM metadata needed to determine transitive dependencies. **Three fields in the POM are sufficient for a standard JAR dependency**, but that does not mean Maven only needs a single physical JAR file.

### 5.1. Requesting a source JAR using classifier

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.4.2</version>
  <classifier>sources</classifier>
  <type>jar</type>
</dependency>
```

Maven will look for the `orders-client-1.4.2-sources.jar` variant. In practice, IDEs and tooling normally download sources automatically through their own mechanisms; you typically **do not add a sources JAR to the compile classpath** if the application needs executable code. The XML snippet above is used to **illustrate coordinates**, not as a recommended production dependency configuration.

### 5.2. Test JAR and type handler

If the producer attaches a **test JAR** using the Maven Jar Plugin, the consumer can declare:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.4.2</version>
  <type>test-jar</type>
  <scope>test</scope>
</dependency>
```

According to Maven's default type handler, `type=test-jar` normally maps to **extension `jar`** and **classifier `tests`**. That means Maven requests `orders-client-1.4.2-tests.jar`, not a file ending in `.test-jar`. This is a clear example showing that **`type` does not always match `extension`**.

**Note:** `scope=test` here controls the consumer's test classpath. `scope` **is not a classifier** and does not produce the `-tests.jar` file; the producer must publish the test JAR beforehand.

## 6. Distinguishing packaging, type, classifier, and extension

This is the most error-prone area when Maven cannot find an artifact in Nexus:

| Term | Where does it appear? | What does it control? | Examples |
|---|---|---|---|
| **`packaging`** | `project/packaging` in the **producer**'s POM | Which build lifecycle/plugins create the main artifact and how it is packaged | `jar`, `war`, `pom`, `maven-plugin` |
| **`type`** | `dependency/type` in the **consumer**'s POM | Maven selects an artifact handler, deriving the extension and sometimes the classifier | `jar`, `pom`, `test-jar` |
| **`classifier`** | Dependency or plugin-attached artifact | Selects a variant within the same GAV | `sources`, `tests` |
| **`extension`** | Artifact file coordinates and Maven repository layout | Determines the file suffix in the repository | `jar`, `pom`, `war` |

### 6.1. Packaging is how a project is built

Producer:

```xml
<groupId>com.acme.platform</groupId>
<artifactId>orders-client</artifactId>
<version>1.4.2</version>
<packaging>jar</packaging>
```

`packaging=jar` uses the appropriate lifecycle to build the main JAR. If the `packaging` tag is omitted, Maven defaults to `jar`. However, packaging **is not part of GAV** and **does not automatically replace extension** in artifact coordinates.

A project with `packaging=war` normally produces a `.war` file; a project with `packaging=pom` normally publishes only a POM (e.g., parent/BOM). A project with `packaging=maven-plugin` produces a plugin JAR, even though the string `maven-plugin` is not the plugin file's extension.

### 6.2. Type is how a consumer requests an artifact

Example of a POM dependency:

```xml
<dependency>
  <groupId>com.acme.platform</groupId>
  <artifactId>platform-bom</artifactId>
  <version>2.3.0</version>
  <type>pom</type>
  <scope>import</scope>
</dependency>
```

In practice, a BOM with `scope=import` must be placed **inside `dependencyManagement`**, not in the regular `dependencies` list:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>2.3.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Maven requests the `platform-bom-2.3.0.pom` file and imports the managed dependency versions defined in the BOM; it does not look for a regular JAR for a BOM. A Parent POM also uses extension `pom`, but is declared with `<parent>`, which is a **different** role from a BOM dependency.

### 6.3. Examples of common type mappings

| Consumer declaration | Usually resolved extension | Default classifier | Example file |
|---|---|---|---|
| `type` omitted | `jar` | None | `orders-client-1.4.2.jar` |
| `<type>jar</type>` | `jar` | None | `orders-client-1.4.2.jar` |
| `<type>pom</type>` | `pom` | None | `platform-bom-2.3.0.pom` |
| `<type>war</type>` | `war` | None | `orders-web-1.4.2.war` |
| `<type>test-jar</type>` | `jar` | `tests` | `orders-client-1.4.2-tests.jar` |
| `<type>jar</type>` + `<classifier>sources</classifier>` | `jar` | `sources` | `orders-client-1.4.2-sources.jar` |

These are common Maven Core mappings. Maven plugins/extensions can contribute additional artifact handlers; therefore, when encountering an unfamiliar `type`, check the toolchain and documentation rather than assuming the type string is always the extension.

### 6.4. The POM file is a separate artifact

For GAV `com.acme.platform:orders-client:1.4.2`, the POM is published as:

```text
orders-client-1.4.2.pom
```

The POM describes the project and dependency graph; the JAR contains bytecode. Maven normally needs **both the binary artifact and the POM** to resolve transitive dependencies. A manually uploaded JAR missing its POM—or having a POM with incorrect metadata—can cause the symptom "the JAR downloads directly, yet transitive dependencies or downstream builds still fail."

## 7. SNAPSHOT: Logical Version Differs from Stored Filename

During development, teams typically publish `1.5.0-SNAPSHOT` before releasing `1.5.0`. Maven distinguishes:

- **baseVersion**: the logical version in requests and the repository directory, e.g., `1.5.0-SNAPSHOT`.
- **resolvedVersion**: for a timestamped SNAPSHOT, the filename can contain the build timestamp and build number, e.g., `1.5.0-20261130.031522-4`.

Example layout after a deploy:

```text
com/acme/platform/orders-client/1.5.0-SNAPSHOT/
├── maven-metadata.xml
├── orders-client-1.5.0-20261130.031522-4.jar
├── orders-client-1.5.0-20261130.031522-4.pom
└── orders-client-1.5.0-20261130.031522-4-sources.jar
```

The timestamp and build number above are **illustrative only**. Maven uses `maven-metadata.xml` to determine which snapshot corresponds to the logical version, instead of guessing the latest build by sorting filenames. Metadata can include mappings by extension and classifier, so the main JAR, POM, and sources each have their corresponding timestamp/build number entries.

| Question | Release | SNAPSHOT |
|---|---|---|
| Version in POM | `1.4.2` | `1.5.0-SNAPSHOT` |
| Repository directory | `1.4.2/` | `1.5.0-SNAPSHOT/` |
| Artifact filename | Usually matches version | May contain timestamp/build number |
| Can a new build be published for the same version? | Should be immutable; use anti-redeploy policies | Usually allows updates within policy limits |
| Where CI normally publishes | Maven Hosted releases | Maven Hosted snapshots |
| Retention | Retain released versions per policy | Usually clean up old snapshots in a controlled way |

For reproducible builds, **do not depend on a floating SNAPSHOT version** if exact artifact bytes must be pinned. Use fixed release versions, checksums, and build provenance data. Nexus cleanup, proxy caching, Maven update policy, and local caches can all affect which snapshot build is downloaded.

## 8. From Coordinates to Hosted, Proxy, and Group Structure in Nexus

Nexus uses the **`maven2`** repository format to serve Maven/Gradle and clients using the Maven layout. With this format, a common design is:

| Nexus repository | Type | Artifacts / tasks | Permissions |
|---|---|---|---|
| `maven-releases` | Hosted | `orders-client:1.4.2` and approved releases | CI publishes within scope; consumers are usually read-only |
| `maven-snapshots` | Hosted | `orders-client:1.5.0-SNAPSHOT` | CI snapshot publish; shorter retention |
| `maven-central` | Proxy | Caches artifacts from Maven Central | Read; manage upstream per policy |
| `maven-public` | Group | Consumption endpoint combining Hosted and Proxy | Developer/CI dependency-read |

```mermaid
flowchart LR
    CI["CI publish"] -->|"deploy GAV + files"| H["Hosted: maven-releases / snapshots"]
    DEV["Developer / CI build"] -->|"resolve GAVCE"| G["Group: maven-public"]
    G --> H
    G --> P["Proxy: maven-central"]
    P -->|"cache miss"| U["Maven Central upstream"]
```

**Distinguish coordinates from access URLs:** the client requests `com.acme.platform:orders-client:1.4.2`, and repository configuration determines which Group is traversed. Coordinates do not contain passwords, hostnames, ports, blob stores, or cleanup policies.

**Note on Group member order:** if multiple members hold the same GAVCE with different contents, resolution results may depend on group/cache configuration. This creates risks of non-reproducible builds and **dependency confusion**. Enforcing namespace rules, member ordering, write permissions, checksums, and overwrite-prevention policies helps mitigate this risk.

### 8.1. Version policy and deployment policy

When creating a Hosted Maven repository, operators verify:

- **Version policy** matching release/snapshot/mixed if supported by the Nexus version. Hosted releases and snapshots are usually separated for clearer governance.
- **Deployment policy** specifying whether overwrites are allowed. Production releases should be protected so a published coordinate cannot silently change.
- **Blob store** with sufficient capacity and an appropriate backup policy; the Group is an access endpoint, while artifacts are stored in Hosted or Proxy caches.
- **Cleanup policy** dedicated to snapshots/cached artifacts, avoiding accidental deletion of releases still in use.

Verify these options **in the running Nexus instance UI and documentation for that version**, as display labels and policies may vary across releases.

### 8.2. Required permissions by role

| Role | Action | Recommended scope |
|---|---|---|
| Developer | Download dependencies | `browse/read` on required Group/Hosted repositories |
| Build job | Download dependencies | `read` on approved endpoints, credentials from CI secret store |
| Release publish job | Deploy POM/JAR and attached artifacts | Appropriate `add`/`edit` on Maven Hosted releases |
| Snapshot publish job | Publish `-SNAPSHOT` versions | Write permissions on Maven Hosted snapshots |
| Administrator | Create repositories, adjust cleanup/permissions | Separately controlled administrative role |

Do not use the Nexus `admin` account for all CI/CD jobs. Artifact write permissions are separate from privileges to edit repository configurations, modify roles, or delete blob stores.

## 9. Configuring the Maven Client to Resolve via Group

Maven typically accesses repositories via `settings.xml` or POM configuration. Example of setting a Group mirror in a `settings-nexus.xml` file for a staging environment:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`mirrorOf=*` is a simple example that routes many repositories through Nexus; production setups may need exclusions. For a Group requiring authentication, provide a `<server>` whose `id` matches `mirror/id` with credentials retrieved from a secure secret mechanism.

### 9.1. Resolving the main JAR with the Maven Dependency Plugin

The command below **does not require an existing project** if the tool and plugin can be downloaded:

```bash
mvn -s ./settings-nexus.xml -U \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.platform:orders-client:1.4.2 \
  -Dtransitive=false
```

Meaning:

- `-s` selects the test environment settings file.
- `-U` instructs Maven to check for updates according to Maven's update mechanism, especially relevant for snapshots.
- `-Dartifact` specifies GAV (the plugin defaults to packaging `jar`).
- `-Dtransitive=false` tests only the requested artifact; when omitted, the plugin may also download transitive dependencies.

Plugin version `3.11.0` is an example from Maven documentation at the time of writing; choose a plugin version approved by your organization and available in the actual repository. When using Maven Central via a mirror, verify in the logs that URLs actually access the **Nexus Group**, rather than relying solely on exit code 0.

### 9.2. Resolving a sources JAR by GAV and classifier

The Maven Dependency Plugin uses the syntax:

```text
groupId:artifactId:version[:packaging[:classifier]]
```

Because classifier comes after packaging in **this plugin's specific syntax**, the correct example is:

```bash
mvn -s ./settings-nexus.xml \
  org.apache.maven.plugins:maven-dependency-plugin:3.11.0:get \
  -Dartifact=com.acme.platform:orders-client:1.4.2:jar:sources \
  -Dtransitive=false
```

This command requests the artifact with **classifier=sources, extension=jar**. See [dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html). **Do not assume the exact `groupId:artifactId:version:jar:sources` ordering applies to every other tool**: Gradle syntax, other Maven plugins, REST APIs, or cache key formats may differ.

### 9.3. Checking over HTTP to distinguish network vs. coordinate errors

If the artifact already exists and you have read permission, test a **read-only** URL:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code}\n' \
  'https://nexus.example.internal/repository/maven-public/com/acme/platform/orders-client/1.4.2/orders-client-1.4.2.pom'
```

If the repository requires authentication, use a read-only account/secret manager or curl's interactive password prompt. Never pass passwords directly on the command line or store token-bearing output in logs. `401` may indicate unauthenticated access; `403` usually indicates insufficient permissions; `404` may mean the artifact does not exist yet or the path is wrong. One successful URL does not prove all classifier variants have been published.

## 10. Publishing GAV and Artifacts via Maven CI/CD

Producers normally declare coordinates at the project level and Nexus Hosted targets in `distributionManagement`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.4.2</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.internal/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.internal/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

When running:

```bash
mvn -B -DskipTests=false clean deploy
```

Maven uses the project's coordinates and deployment configuration to publish the **POM** along with the main artifact; attachment plugins such as sources/javadoc add files with the same GAV and their respective classifiers. `version=1.4.2` uses `repository`; `version=1.5.0-SNAPSHOT` prefers `snapshotRepository` if configured.

Example `settings.xml` for a publish job using credentials from environment variables:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_PUBLISH_USER}</username>
      <password>${env.NEXUS_PUBLISH_TOKEN}</password>
    </server>
  </servers>
</settings>
```

The environment variable names above are **illustrative only**; ensure the runner does not print secret values to build logs, does not commit interpolated config files, and grants least-privilege repository permissions. `<id>` must match between `distributionManagement` and `settings.xml` so Maven picks the right credentials.

### 10.1. Publishing sources and javadoc

The Maven Sources Plugin/Javadoc Plugin can be configured to **attach** source and javadoc JARs to the project's GAV; the typical output is:

```text
orders-client-1.4.2.jar
orders-client-1.4.2.pom
orders-client-1.4.2-sources.jar
orders-client-1.4.2-javadoc.jar
```

Do not manually name a file `orders-client-1.4.2-sources.jar` and assume Maven/Nexus will automatically recognize classifier `sources` if uploaded via an API without providing proper metadata. Prefer the standard deploy flow so plugins and metadata stay consistent.

### 10.2. Uploading a JAR built outside Maven

When a project does not use a Maven build, the Maven Deploy Plugin provides the `deploy-file` goal to upload a file with explicitly declared coordinates. Example **for test repositories only**:

```bash
mvn org.apache.maven.plugins:maven-deploy-plugin:3.1.4:deploy-file \
  -Durl=https://nexus.example.internal/repository/maven-staging/ \
  -DrepositoryId=nexus-staging \
  -DgroupId=com.acme.tools \
  -DartifactId=cli-helper \
  -Dversion=0.2.0 \
  -Dpackaging=jar \
  -Dfile=./dist/cli-helper.jar \
  -DgeneratePom=true
```

A matching `server/id=nexus-staging` and credentials must be provided in settings. `generatePom=true` creates a minimal POM; it **cannot infer the full dependency graph** of the packaged software. For applications with dependencies, provide an accurate POM rather than accepting empty metadata. The plugin version in this example is an illustrative milestone; verify a compatible and approved plugin version in your deployment environment.

## 11. Inspecting Artifacts in Nexus and Verifying Consistency

In the Nexus Repository UI, use **Browse** to navigate repositories and standard paths; use **Search** by `groupId`, `artifactId`, `version`, and attributes supported by the current version. Each view may display assets and components differently, so check both metadata and actual files.

For GAV `com.acme.platform:orders-client:1.4.2`:

1. Search for the component by `groupId`, `artifactId`, and `version`.
2. Open the asset list: confirm the POM, main JAR, and required classifiers are present.
3. Check the download URL of the **correct Hosted/Group** and permission status.
4. Compare artifact checksums against pipeline output or stored SBOM/provenance records.
5. If using a snapshot, check `maven-metadata.xml`, baseVersion, and the currently resolved timestamp.
6. Check release/snapshot policies and publish history if duplicate coordinates with differing contents are detected.

In Nexus, artifacts may be stored in a blob store without a directory tree resembling Maven URLs. **Do not manually edit the blob store or database to change filenames/GAVs**: doing so can corrupt indexes/metadata/checksums and cause resolution failures. To publish a new version, update the POM/version and redeploy via a supported client/API.

### 11.1. Why does a POM exist without a JAR?

An artifact with `packaging=pom` such as a parent POM or BOM **is not required** to have a JAR. However, if a project has `packaging=jar` and only a POM appears in the repository, inspect the deploy pipeline, plugins, and upload permissions. Do not conclude "the artifact is broken" merely because a JAR is absent when packaging is genuinely `pom`.

### 11.2. Why is the main JAR present while sources are missing?

The `sources` classifier is optional. If the producer did not attach a source JAR, there is no `-sources.jar` to download, even when the main release GAV is valid. A `404` on the sources URL in this situation is different from a missing repository or wrong `groupId`.

## 12. Common Coordinate Errors and How to Diagnose Them

| Symptom | Attributes to check | Remediation |
|---|---|---|
| Maven reports `Could not find artifact` | Wrong `groupId`/`artifactId`/`version`; repository or read permission | Check effective POM, Browse/Search, Group URL, Maven logs |
| Cannot resolve sources | `classifier=sources` but file not published | Check attach plugin and `-sources.jar` asset |
| `test-jar` looked up as `.test-jar` | Confusing `type` with `extension` | Use proper Maven type handler; confirm `jar` + classifier `tests` |
| Wrong `jar`/`war` selected | Dependency `type` mismatches actual artifact | Check producer `packaging`, consumer `type`, and file URL |
| JAR downloads but transitive dependencies are missing | Missing/wrong POM or only direct file downloaded | Inspect `.pom` and dependency metadata; don't check only `.jar` |
| Snapshot downloads stale build | Metadata, Maven local cache, update policy, proxy cache | Check `-U`, `maven-metadata.xml`, timestamp, Group member/upstream |
| Second release deploy rejected | Deployment policy disallows redeploy or duplicate GAVCE | Create a new version; do not overwrite published releases |
| Publishing snapshot to Hosted release fails | `-SNAPSHOT` mismatches version policy | Check `distributionManagement/snapshotRepository` and target |
| `401 Unauthorized` | Credentials/token, Maven `server/id`, realm | Verify settings/secrets, instance, and auth requirements |
| `403 Forbidden` | Missing `read`/`add`/`edit` or restricted role | Check privileges on the target Hosted/Group; do not grant full admin |
| Build succeeds yet no requests hit Nexus | Maven resolves from local cache or another source | Check effective settings, mirror selection, `-X` when needed |
| Same GAV has different checksums across environments | Overwritten release, group precedence, different proxy caches | Identify source, checksum/provenance; restrict mutable releases |
| Artifact is in the wrong directory | Manual upload with wrong layout or wrong path name | Redeploy with a proper Maven plugin/API; do not edit blobs manually |
| Raw repository has JAR but Maven cannot resolve | Raw format does not build Maven POM/metadata/layout | Use `maven2` repository format and publish proper coordinates |

When troubleshooting, record the **full GAVCE**, repository URL and type, Nexus version, Maven/plugin version, HTTP status, logs (with secrets masked), relevant POMs, and timestamps. Only retry after distinguishing **coordinate**, **permission**, **metadata/cache**, **network**, and **storage policy** errors.

### Example: same GAV, two different requests

```text
com.acme.platform:orders-client:1.4.2:jar
    -> orders-client-1.4.2.jar

com.acme.platform:orders-client:1.4.2:jar:sources
    -> orders-client-1.4.2-sources.jar
```

This is the syntax of the **Maven Dependency Plugin**, not two version values. If the main JAR succeeds and sources fail, check the classifier before suspecting `groupId` or `artifactId`.

## 13. Hands-On Lab: Analyzing and Publishing Java Libraries

**Scenario:** a company has three Maven modules:

- `com.acme.billing:invoice-api:2.1.0`, published as a release.
- `com.acme.billing:invoice-client:2.2.0-SNAPSHOT`, built multiple times a day.
- `com.acme.platform:platform-bom:5.0.0`, providing unified dependency versions.

The DevOps team has Nexus Hosted `maven-releases`, `maven-snapshots`, Proxy `maven-central`, and Group `maven-public`. Developers download libraries via the Group; release/snapshot pipelines write to their respective Hosted repositories.

### Task A — Interpret coordinates and paths

1. Write the `groupId`, `artifactId`, and `version` of the three modules.
2. Find the release JAR path of `invoice-api:2.1.0`.
3. Find the source JAR path of `invoice-api:2.1.0` (if the producer attaches sources).
4. Find the POM path of `platform-bom:5.0.0`; explain why a BOM is not required to have a JAR.
5. Given a file `invoice-client-2.2.0-20261130.031522-4-tests.jar` in the `2.2.0-SNAPSHOT/` directory, determine its baseVersion, resolvedVersion, classifier, and extension.

### Task B — Choose the right POM dependency

An application wants to use the main JAR of `invoice-api`:

```xml
<dependency>
  <groupId>com.acme.billing</groupId>
  <artifactId>invoice-api</artifactId>
  <version>2.1.0</version>
</dependency>
```

To import the BOM:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>com.acme.platform</groupId>
      <artifactId>platform-bom</artifactId>
      <version>5.0.0</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>
```

Explain why the two declarations use different `type` and `scope` values. Try replacing `type=pom` of the BOM with `jar` in a staging environment and predict the error that may occur.

### Task C — Test via Nexus

1. Verify that Maven `settings.xml` actually mirrors dependency resolution through `maven-public`.
2. Use `dependency:get` to download the main JAR `invoice-api:2.1.0`; record the URL/HTTP logs.
3. Use the plugin syntax with `:jar:sources` to download the source JAR; if absent, record **not published** rather than assuming the GAV is wrong.
4. Read `maven-metadata.xml` of `invoice-client:2.2.0-SNAPSHOT` to determine the newly published snapshot timestamp.
5. Verify which Hosted repository CI publishes each module to, write permissions, and deployment policies; do not run deploy directly against a production repository during this lab.
6. Draft a retention plan: releases should be protected, snapshots can be cleaned up per approved policy; verify backup/restore with the appropriate DB and blob store.

### Answer Key

| Question | Result |
|---|---|
| A2 | `com/acme/billing/invoice-api/2.1.0/invoice-api-2.1.0.jar` |
| A3 | `com/acme/billing/invoice-api/2.1.0/invoice-api-2.1.0-sources.jar` |
| A4 | `com/acme/platform/platform-bom/5.0.0/platform-bom-5.0.0.pom` |
| A5 | `baseVersion=2.2.0-SNAPSHOT`; `resolvedVersion=2.2.0-20261130.031522-4`; `classifier=tests`; `extension=jar` |
| B | Regular JAR uses default type `jar`; BOM requires `type=pom` and `scope=import` inside `dependencyManagement` |
| C | Read via Group; publish releases/snapshots to respective Hosted repos; verify metadata, checksums, roles, and policies |

**Passing criteria:** the learner identifies the GAVCE of an asset, constructs and reverse-parses Maven layout paths, explains source/test variants and snapshot timestamps, and distinguishes coordinate errors from repository, credential, or policy errors.

## 14. Practical Project Application Checklist

- [ ] `groupId` follows a managed namespace; `artifactId` is stable and accurately describes the module.
- [ ] `version` clearly indicates release vs. `-SNAPSHOT`; mutable releases are not used outside approved policies.
- [ ] Understand that the main JAR uses an empty classifier; sources/javadoc/tests are **variants** that the producer must publish.
- [ ] Distinguish `project.packaging`, `dependency.type`, and physical `extension`; understand `test-jar -> jar + tests`.
- [ ] When a BOM/parent is needed, look for the `.pom` file and configure `type=pom`/`scope=import` in the right place.
- [ ] Derive Maven layout URLs from GAVCE and vice versa; read metadata for SNAPSHOTs.
- [ ] Maven clients resolve through valid Nexus Group/Hosted repositories without silently pulling from other sources.
- [ ] CI publishes to the appropriate Hosted releases/snapshots repositories; separate read/write credentials and do not use `admin`.
- [ ] Verified POM, JAR, checksums, attached artifacts, and transitive dependencies using a real client.
- [ ] Configured appropriate cleanup, retention, and backups; retain logs/evidence for post-upgrade troubleshooting.

## 15. References

1. [Apache Maven — Maven Artifacts](https://maven.apache.org/repositories/artifacts.html): GAV model, classifier, extension, type handler, and baseVersion.
2. [Apache Maven — Maven Repository Layout](https://maven.apache.org/repository/layout.html): mapping coordinates to paths and SNAPSHOT notes.
3. [Apache Maven — Naming Conventions](https://maven.apache.org/guides/mini/guide-naming-conventions.html): groupId/artifactId/version conventions.
4. [Maven Dependency Plugin — dependency:get](https://maven.apache.org/plugins/maven-dependency-plugin/get-mojo.html): syntax `groupId:artifactId:version[:packaging[:classifier]]`.
5. [Maven Dependency Plugin — Copying Specific Artifacts](https://maven.apache.org/plugins/maven-dependency-plugin/examples/copying-artifacts.html): configuring `artifactItem`, `type`, and `classifier`.
6. [Sonatype Nexus Repository — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): Maven repositories and version-appropriate administrative operations.
7. [Sonatype Nexus Repository — Repository Types](https://help.sonatype.com/en/repository-types.html): Hosted, Proxy, Group, and artifact flows.
8. [Sonatype Nexus Repository — Repository Management](https://help.sonatype.com/en/repository-management.html): repository policies, uploads, retention, and operations.

**Key takeaway:** **GAV (`groupId:artifactId:version`)** identifies the module/version; **classifier** distinguishes variants such as `sources`, `javadoc`, or `tests`; **extension** specifies the file type such as `jar`, `pom`, or `war`. Combining all five fields lets Maven locate the exact asset in the Maven layout; combined with Nexus repository types, metadata, permissions, and policies, this enables CI/CD to publish and resolve artifacts consistently, securely, and traceably.
