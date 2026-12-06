# Distinguishing a Maven Component from Its Associated Assets

## 1. Why Distinguish Between Component and Asset?

When operating Sonatype Nexus Repository for Java projects and CI/CD pipelines, administrators often encounter two screens or APIs showing different numbers: **component count** and **asset count**. A single library version may count as just one component while being stored across multiple `.pom`, `.jar`, `-sources.jar`, `-javadoc.jar`, checksum, and signature files. Confusing the two concepts can lead to mistakes:

- Assuming the repository holds more library versions than it actually does because you counted files.
- Concluding a package is missing when you see a POM without a JAR file, or vice versa.
- Accidentally deleting an entire version by issuing a component delete instead of inspecting assets.
- Confusing checksum, metadata, or classifier errors with a missing dependency.
- Miscalculating storage capacity and backup/retention scope when administering hosted, proxy, and group repositories.

This is foundational knowledge for the **Maven Repositories** chapter in the Nexus Repository operations module. This lesson explains how to identify a component, locate assets belonging to that component, and use this knowledge when publishing artifacts from Maven or downloading through Nexus.

**Objectives after this lesson:**

1. Describe the **one Maven component → many related assets** relationship.
2. Explain **GAV** coordinates and the roles of `extension`, `classifier`, and `packaging`.
3. Accurately classify POM, JAR, sources, Javadoc, checksums, signatures, and `maven-metadata.xml`.
4. Read Maven2 path structures and values in the Nexus UI/REST API.
5. Explain how hosted/proxy/group repositories and SNAPSHOTs affect actual file counts.
6. Diagnose missing assets, wrong classifiers, metadata errors, and delete/update behaviors.

> **Rule of thumb:** In Nexus, a **component** is the logical entity identifying a Maven package version by GAV; an **asset** is a specific file of that version or another file stored in the repository. One component can contain multiple assets. Not every Maven metadata file is a separate component.

## 2. Easily Confused Terms: Maven Artifact vs. Nexus Component/Asset

In the Maven ecosystem, the term **artifact** can refer to a specific published file (e.g., `sdk-1.4.0.jar`), or more broadly to a dependency with coordinates that Maven resolves and downloads. In Nexus Repository, two conceptual layers are distinguished:

| Concept | Management-level meaning | Illustrative identifier |
|---|---|---|
| **Maven component (Nexus)** | A package unit at **one version**; a collection of related files | `com.acme.payments:payment-sdk:1.4.0` |
| **Maven asset (Nexus)** | A single file with a path in the repository | `payment-sdk-1.4.0.jar` |
| **Maven coordinate (GAV)** | Logical coordinates of the component | `groupId` + `artifactId` + `version` |
| **Artifact variant** | A file with the same GAV but a different extension/classifier | `payment-sdk-1.4.0-sources.jar` |
| **Maven repository metadata** | Data helping Maven discover versions/snapshots | `maven-metadata.xml` |
| **Nexus repository** | Repository storing and distributing components/assets | `maven-releases`, `maven-central-proxy` |

Sonatype identifies a **Maven component** by its **Group ID, Artifact ID, Version (GAV)**. Files sharing the same GAV—such as the POM, JAR, and source JAR—belong to the same logical component group in Nexus. The actual asset count may be higher or lower depending on packaging and what was published or cached by a proxy.

**Note:** Component identity in the UI and REST API **is scoped per repository**. If the same GAV appears in two hosted repositories or in both a hosted and a proxy repository, do not assume they share the same physical stored copy or identical bytes; verify the repository, path, and checksum.

## 3. GAV Is the Identity of a Maven Component

Consider a hypothetical Java library:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
</project>
~~~

Logical identity in Maven:

~~~text
groupId    = com.acme.payments
artifactId = payment-sdk
version    = 1.4.0

GAV       = com.acme.payments:payment-sdk:1.4.0
~~~

Nexus displays the component with the corresponding fields:

~~~text
format     = maven2
group      = com.acme.payments
name       = payment-sdk
version    = 1.4.0
repository = maven-releases
~~~

The `repository` line identifies **which repository holds this copy**. The same GAV can exist across different repositories; never treat GAV alone as a globally unique key across the entire Nexus instance.

### 3.1. Attributes easily confused with component identity

| Attribute | Example | Purpose | Creates a different GAV component? |
|---|---|---|---|
| `groupId` | `com.acme.payments` | Package namespace, mapped to directories | **Yes**, if groupId changes |
| `artifactId` | `payment-sdk` | Package name | **Yes**, if artifactId changes |
| `version` | `1.4.0` | Logical version | **Yes**, if version changes |
| `packaging` | `jar`, `pom`, `war` | Determines output type and build/publish behavior | Usually **no**, when GAV stays the same |
| `extension` | `jar`, `pom`, `war` | File extension of the downloaded/uploaded asset | **No**: it is a file variant |
| `classifier` | `sources`, `javadoc`, `tests` | Distinguishes variants within the same version | **No**: it is a file variant |
| Checksum/digest | SHA-1, SHA-256, MD5... | Verifies the content of a file | **No** |
| Signature | `.asc` file | Detached signature of an asset | **No** |
| Repository name | `maven-releases` | Hosted/proxy repository where the asset resides | Does not change GAV; **changes stored copy/source** |

`packaging`, `type`, and `extension` are not always a 1-to-1 mapping. For example, a project with `packaging=pom` usually publishes only a POM, while other packaging types produce `.war`, `.ear`, or attach multiple files. The Maven resolver uses the dependency's `type`/`classifier` to pick the asset via the appropriate handler; do not assume every GAV must have a `.jar`.

### 3.2. Diagram of one component and multiple assets

~~~mermaid
flowchart TD
  C["Component: com.acme.payments:payment-sdk:1.4.0"]
  C --> P["payment-sdk-1.4.0.pom"]
  C --> J["payment-sdk-1.4.0.jar"]
  C --> S["payment-sdk-1.4.0-sources.jar"]
  C --> D["payment-sdk-1.4.0-javadoc.jar"]
  C -. "accompanying files, if published" .-> K[".sha1 / .md5 / .asc / other checksums"]
~~~

**A component does not automatically have every file shown in the diagram.** A library with only a POM, or a POM and JAR, can still be valid; source/Javadoc JARs are optional attached artifacts depending on the build configuration. The presence of checksum/signature files also depends on the tooling, publishing workflow, and repository policies.

## 4. Reading Asset Paths in the Maven2 Layout

The Maven2 repository layout maps logical coordinates to URLs. For a release version, the basic structure is:

~~~text
<repository-root>/<groupId as path>/<artifactId>/<version>/
    <artifactId>-<version>[-classifier].<extension>
~~~

Rule: dots in `groupId` are converted into `/` characters.

Example for GAV `com.acme.payments:payment-sdk:1.4.0`:

~~~text
https://nexus.example.org/repository/maven-releases/
  com/acme/payments/payment-sdk/1.4.0/
    payment-sdk-1.4.0.pom
    payment-sdk-1.4.0.jar
    payment-sdk-1.4.0-sources.jar
    payment-sdk-1.4.0-javadoc.jar
~~~

How to read each path:

| URL/path suffix | Related GAV | Extension | Classifier |
|---|---|---|---|
| `payment-sdk-1.4.0.pom` | `com.acme.payments:payment-sdk:1.4.0` | `pom` | None |
| `payment-sdk-1.4.0.jar` | Same GAV | `jar` | None |
| `payment-sdk-1.4.0-sources.jar` | Same GAV | `jar` | `sources` |
| `payment-sdk-1.4.0-javadoc.jar` | Same GAV | `jar` | `javadoc` |
| `payment-sdk-1.4.0-tests.jar` | Same GAV, if build produces a test JAR | `jar` | `tests` |
| `payment-sdk-1.4.0.pom.sha1` | POM checksum, if present | Separate checksum file | Not an artifact variant to add as a dependency |
| `payment-sdk-1.4.0.jar.asc` | JAR signature, if present | Signature file | Not a classifier `asc` |

**Distinguish two types of properties:**

- An **asset** can carry a `checksum` field in Nexus REST API metadata, such as `checksum.sha1`, even if no corresponding `.sha1` file is displayed where you are looking.
- A **checksum file** `payment-sdk-1.4.0.jar.sha1` is a resource with its own path if stored/served, not the hash field itself in JSON. Do not count versions by counting checksum files.

The paths above are illustrative; always configure HTTP/TLS endpoints and permissions according to the environment you operate. In Nexus, the server stores asset contents in a **blob store** and metadata in the appropriate datastore; the Maven path is a **logical access path**, which does not mean a file with that directory structure exists on the blob store filesystem.

## 5. Role of Each Common File

### 5.1. POM: describes dependencies and how Maven uses the component

The `.pom` file is the published POM for the component. It can contain:

- GAV, name, description, license, and project metadata.
- Dependency list and dependency management versions.
- Parent, modules, or other declarations used by the Maven model.
- `packaging` to specify the primary output.

Abbreviated example:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <packaging>jar</packaging>
  <dependencies>
    <dependency>
      <groupId>org.slf4j</groupId>
      <artifactId>slf4j-api</artifactId>
      <version>2.0.13</version>
    </dependency>
  </dependencies>
</project>
~~~

When an application declares a dependency on `payment-sdk:1.4.0`, Maven typically needs the **POM** to construct the dependency graph, while downloading the **JAR** for the bytecode. The POM does not contain the JAR's bytecode.

Not every Maven component has a main JAR. For example, parent POMs and BOMs use `packaging=pom`. If a BOM only has `billing-bom-1.0.0.pom`, not seeing `billing-bom-1.0.0.jar` is **normal**.

### 5.2. Main JAR: packaged bytecode or resources

`payment-sdk-1.4.0.jar` is the primary binary asset of a component with `jar` packaging. A version can publish a JAR file **without** source/Javadoc attachments; Maven can still consume the JAR as long as metadata/dependencies are valid.

Do not use the JAR size to estimate the storage footprint of the entire component. POM, source JAR, Javadoc, checksums, and other assets also consume storage or cache resources.

### 5.3. Sources JAR and Javadoc JAR: same GAV, different classifier

Attachments are typically produced by their corresponding build plugins:

~~~text
payment-sdk-1.4.0.jar          # main artifact
payment-sdk-1.4.0-sources.jar  # Java sources for IDE inspection and navigation
payment-sdk-1.4.0-javadoc.jar  # API documentation
~~~

In Maven dependency coordinates, a classifier can be requested directly. Example describing the source JAR:

~~~xml
<dependency>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
  <type>jar</type>
  <classifier>sources</classifier>
</dependency>
~~~

This is an **asset variant** of the same GAV, not a different component version. Normally IDEs/Maven plugins handle downloading sources/Javadoc automatically; you do not need to declare a source JAR as an application dependency in a production project.

### 5.4. Checksums and signatures: verifying per-file content

`.sha1`, `.md5`, or other checksum files may accompany artifacts/metadata depending on the repository and client. Hashes in the Nexus REST API are typically attached **per asset**, for example:

~~~json
{
  "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.jar",
  "checksum": {
    "sha1": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "md5": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  }
}
~~~

The hex strings above are **illustrative values only**, not real checksums. Checksums detect altered/corrupted bytes, but **MD5 and SHA-1 are not sufficient security proof against tampering** by an active adversary. For provenance and integrity with security requirements, supplement with modern hashes like SHA-256, cryptographic signatures, trusted publishing workflows, and source control policies.

An `.asc` signature (if present) is an auxiliary file associated with an artifact, verified against the publisher's keys and policies. Nexus Repository stores/distributes artifacts; application-level vulnerability detection and license compliance also involve capabilities such as Sonatype Lifecycle and do not automatically follow from a valid checksum.

### 5.5. Maven metadata is not an extra component version

`maven-metadata.xml` helps Maven discover versions, release info, and timestamped SNAPSHOT builds:

~~~text
com/acme/payments/payment-sdk/
    maven-metadata.xml
    maven-metadata.xml.sha1         # if provided
    1.4.0/
        payment-sdk-1.4.0.pom
        payment-sdk-1.4.0.jar

com/acme/payments/payment-sdk/1.5.0-SNAPSHOT/
    maven-metadata.xml             # snapshot metadata inside the version directory
    ...
~~~

This metadata is **different from `payment-sdk-1.4.0.pom`** and does not create a new GAV version. Under the Maven model, repository metadata consists of files Maven processes during resolution/discovery. In Nexus, metadata files may be stored/served as assets and managed according to format-specific rules; do not assume every `maven-metadata.xml` is listed as a member asset of a specific GAV component.

**Consequence:** If the REST API lists more assets than the sum of assets attached to each returned component, that may be due to repository-level metadata or pagination. Do not assume data is corrupted based solely on raw addition.

## 6. SNAPSHOT: Same Base Version, Changing File Paths

For release `1.4.0`, the directory name and filename usually match the version. For SNAPSHOTs, Maven separates:

- **base version:** e.g., `1.5.0-SNAPSHOT`, usually the directory name.
- **timestamped effective version:** e.g., `1.5.0-20261130.030405-2`, recorded in filenames when publishing unique SNAPSHOTs.
- **metadata:** `maven-metadata.xml`, indicating the corresponding build timestamp/version for Maven to resolve.

Example:

~~~text
com/acme/payments/payment-sdk/1.5.0-SNAPSHOT/
    maven-metadata.xml
    payment-sdk-1.5.0-20261130.030405-2.pom
    payment-sdk-1.5.0-20261130.030405-2.jar
    payment-sdk-1.5.0-20261130.030405-2-sources.jar
    payment-sdk-1.5.0-20261130.033015-3.pom
    payment-sdk-1.5.0-20261130.033015-3.jar
~~~

This illustrates **multiple publishes**; actual files depend on unique SNAPSHOT settings, plugins, and retention policies. Do not try to infer component counts by counting timestamped snapshot filenames: Nexus has its own rules for identifying components and managing snapshots via metadata/versions. When investigating, inspect the GAV reported by Nexus, the metadata, asset paths, and publish timestamps.

**Common mistake:** A user requests `1.5.0-SNAPSHOT`, opens the URL `payment-sdk-1.5.0-SNAPSHOT.jar` directly, and gets a 404 because the repository stores timestamped files. The Maven resolver relies on metadata to find the right filename; read `maven-metadata.xml` rather than guessing URLs.

## 7. Component/Asset Relationships in Hosted, Proxy, and Group Repositories

~~~mermaid
flowchart TB
  CI["CI: mvn deploy"] --> H["Hosted: maven-releases"]
  H --> BC["Component GAV"]
  BC --> AP["POM asset"]
  BC --> AJ["JAR asset"]
  BC --> AS["Sources / Javadoc assets"]
  UP["Maven Central"] --> P["Proxy: maven-central-proxy"]
  P --> PC["Cached component"]
  PC --> PA["Fetched/cached assets"]
  H --> G["Group: maven-public"]
  P --> G
  G --> DEV["Developer / Maven resolve"]
~~~

### 7.1. Hosted: publishing can create multiple assets for one component

In a Maven deploy for a `jar` project, the pipeline typically uploads the POM and main JAR, followed by any attached artifacts produced by the build. Depending on plugins, the operation may involve multiple HTTP requests, checksums, and metadata updates. When a request fails mid-way, inspect **each individual asset** rather than relying solely on a "deploy started" log line.

If the `sources` JAR is missing, the reason may simply be that the Maven Source Plugin was not configured to generate/attach the asset; there is no need to create another component.

### 7.2. Proxy: caches only what is requested and eligible

A Maven proxy pointing upstream may behave as follows:

1. First, a client requests the POM → Nexus downloads and caches the POM.
2. Next, a client requests the JAR → Nexus downloads and caches the JAR.
3. Later, an IDE requests sources → only then does Nexus download sources if available upstream.

Therefore, at any given point in time, a component can exist in the proxy while its **cached asset list is incomplete** compared to all files upstream. Do not expect a proxy to fetch every javadoc/source/checksum for a version just because a client resolved the POM.

Some metadata files have different refresh/cache schedules from artifact files. Upstream proxy failures, negative caching, and permissions can cause the POM to succeed while the JAR fails, or vice versa.

### 7.3. Group: unified read endpoint, does not create a new version

A Group `maven-public` may place hosted before proxy. When a client sends a GET to the group, Nexus queries its members to locate the asset. This **does not turn one GAV into two components just because a group exists**. When you need to determine where data actually resides, inspect the hosted/proxy members and source paths.

If the same GAV exists in both hosted and proxy with different contents, group order and metadata rules can affect resolution results. Therefore, avoid **duplicate GAVs with differing contents** across repositories served by a group.

| Situation | Expected behavior | Verification step |
|---|---|---|
| Hosted has POM + JAR | One GAV with its published assets | UI/REST on the hosted repo |
| Proxy only cached the POM | Component/assets may appear incomplete | Proxy URL; test requesting the JAR directly |
| Group GET returns the JAR | Client receives bytes from one member | Which member served it, and the JAR checksum |
| Group has multiple members with the same GAV | Risk of source conflict | Group order, namespace policy, checksum |
| Hosted later publishes a sources JAR | Adds an asset variant to the existing version if deployment policy allows | Inspect assets in the component and publish permissions |

## 8. Viewing Components and Assets in the Nexus UI

Depending on whether you use the Nexus One UI or Classic UI, menu labels may vary slightly. General workflow:

1. Open **Browse** and select a specific Maven repository such as `maven-releases` or `maven-central-proxy`; you can view a group to inspect the read path, but prioritize members when investigating stored data.
2. Locate namespace `com.acme.payments`, artifact `payment-sdk`, version `1.4.0`.
3. Select the component or version to inspect **Group, Name, Version** and the **assets** list.
4. Click each asset to verify filename, path, extension, classifier, size, checksum, and download URL (displayed fields depend on UI/permissions/version).
5. Compare what Maven requests with the actual assets: `.pom`, `.jar`, `-sources.jar`, snapshot metadata.
6. When a group view shows confusing results, trace into the hosted or proxy members to determine the source or cached origin.

UI Search can query by component coordinates or asset files. Do not compare counts in the UI if filters/pagination differ or if different repositories are selected.

### 8.1. Self-check question in the UI

Suppose the UI reports:

~~~text
Repository: maven-releases
Component:  com.acme.payments : payment-sdk : 1.4.0
Assets:
  payment-sdk-1.4.0.pom
  payment-sdk-1.4.0.jar
  payment-sdk-1.4.0-sources.jar
  payment-sdk-1.4.0-javadoc.jar
~~~

Correct conclusions:

- Number of components under inspection: **1**.
- Number of assets belonging to the component in this list: **4**.
- The `sources` and `javadoc` files do not turn the version into `1.4.0-sources` or `1.4.0-javadoc`.
- There is not yet enough information to state whether checksum assets or repository metadata are stored or whether signature files exist; check the API/UI or actual paths.

## 9. Querying via REST API: Two Listing Levels

Nexus Repository provides separate REST endpoints for components and assets. The illustrative paths below use an internal administrative address; replace the base URL/repo with your real configuration and use credentials with appropriate **read** permissions.

### 9.1. Listing components in a repository

~~~http
GET /service/rest/v1/components?repository=maven-releases
~~~

Example using `curl`:

~~~bash
# Prompts for password if only username is provided.
# Do not put tokens or passwords directly in CI command logs.
curl --fail-with-body --user "$NEXUS_USER" \
  'https://nexus.example.org/service/rest/v1/components?repository=maven-releases'
~~~

**Abbreviated** illustrative response, retaining key fields:

~~~json
{
  "items": [
    {
      "id": "opaque-component-id",
      "repository": "maven-releases",
      "format": "maven2",
      "group": "com.acme.payments",
      "name": "payment-sdk",
      "version": "1.4.0",
      "assets": [
        {
          "id": "opaque-pom-asset-id",
          "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.pom",
          "maven2": {
            "extension": "pom",
            "groupId": "com.acme.payments",
            "artifactId": "payment-sdk",
            "version": "1.4.0"
          }
        },
        {
          "id": "opaque-jar-asset-id",
          "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.jar",
          "maven2": {
            "extension": "jar",
            "groupId": "com.acme.payments",
            "artifactId": "payment-sdk",
            "version": "1.4.0"
          }
        }
      ]
    }
  ],
  "continuationToken": null
}
~~~

IDs are opaque identifiers issued by Nexus and **should not be constructed by concatenating GAV**; the `opaque-...` values in the example are not valid API IDs for live requests. The `assets` field shows the component → asset relationship. When a classifier is present, the asset's `maven2` metadata may also include `classifier`. An asset can also include `downloadUrl`, `contentType`, `checksum`, and other fields depending on the endpoint/deployment.

**Pagination:** the endpoint returns `items` and `continuationToken`. When the token is not `null`, fetch subsequent pages with that token to obtain the full list. **Do not use the item count on the first page as the total component count**. Likewise, do not assume results are sorted by name or version.

You can use the detail endpoint:

~~~http
GET /service/rest/v1/components/{id}
~~~

### 9.2. Listing assets independently

~~~http
GET /service/rest/v1/assets?repository=maven-releases
~~~

~~~bash
curl --fail-with-body --user "$NEXUS_USER" \
  'https://nexus.example.org/service/rest/v1/assets?repository=maven-releases'
~~~

Abbreviated response:

~~~json
{
  "items": [
    {
      "id": "opaque-pom-asset-id",
      "repository": "maven-releases",
      "format": "maven2",
      "path": "com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.pom",
      "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0.pom",
      "checksum": {
        "sha1": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      },
      "maven2": {
        "extension": "pom",
        "groupId": "com.acme.payments",
        "artifactId": "payment-sdk",
        "version": "1.4.0"
      }
    }
  ],
  "continuationToken": null
}
~~~

`/assets` is especially useful when locating a file by path or checking checksums/download URLs. `/components` is useful when evaluating a version and **its related files**. Detail endpoint for an asset:

~~~http
GET /service/rest/v1/assets/{id}
~~~

Both endpoints are paginated. For large repositories, use the **Search components/assets** API to filter rather than paging through every repository. Exact search parameter names and accessibility depend on the Nexus version; check the Swagger/API Reference directly on your running Nexus instance.

### 9.3. Cross-checking API results against a file download request

An actual client request:

~~~http
GET /repository/maven-releases/com/acme/payments/payment-sdk/1.4.0/payment-sdk-1.4.0-sources.jar
~~~

To troubleshoot, check:

1. Does `repository` in the API result match the requested hosted/proxy member?
2. Does `assets[].path` match the `-sources.jar` file?
3. Is `maven2.classifier` equal to `sources` and `extension` equal to `jar` (if those fields are present)?
4. Does the asset have a valid `downloadUrl`, and does the client account have read permission?
5. Is the client going through a **group** or directly hitting the member repository, and is anything cached on the client?

Do not use an admin account for a job that only needs to list or read. Avoid exposing passwords/tokens on the command line in logs, screenshots, or documentation.

## 10. Connection to Maven Builds and Publishing

### 10.1. One Maven deploy command can create multiple assets

For a project with `packaging=jar` and `distributionManagement` pointing to hosted:

~~~xml
<distributionManagement>
  <repository>
    <id>nexus-releases</id>
    <url>https://nexus.example.org/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-snapshots</id>
    <url>https://nexus.example.org/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
~~~

Maven build/publish:

~~~bash
mvn -B clean deploy
~~~

`deploy` uploads the artifact, POM, and attachments (if any) to the remote hosted repository via the Maven Deploy Plugin and build lifecycle. `mvn install` only installs the artifact into the **local Maven repository** in the lifecycle and does not publish to Nexus hosted. If CI runs `install` successfully without running `deploy`, Nexus will not have any new assets.

In production environments, use a service account and CI secret management; the `nexus-releases` ID in `distributionManagement` must match a `<server>` entry in Maven settings to supply deploy credentials.

### 10.2. How are sources and Javadoc produced?

The Maven JAR Plugin creates the main JAR in a standard workflow. To publish source/Javadoc JARs, configure the appropriate plugins, such as `maven-source-plugin` and `maven-javadoc-plugin`, bound to the appropriate lifecycle phase. These plugins attach assets with their corresponding classifiers.

Example snippet to attach sources:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-source-plugin</artifactId>
      <version>3.3.1</version>
      <executions>
        <execution>
          <id>attach-sources</id>
          <goals>
            <goal>jar-no-fork</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

This is an **example** whose plugin/JDK compatibility with your current build must be verified. If the project uses a release plugin or custom source-control workflow, place the execution in the right lifecycle phase so artifacts are attached before `deploy`.

**For immutable releases:** once `1.4.0` is published without a sources JAR, hosted policies may reject adding/overwriting files for the same version depending on deployment settings. Check the deployment policy and release standards; do not permanently enable release overwrites just for a one-off fix. You may need to cut a new version or follow an approved remediation plan.

### 10.3. Which dependency coordinates does Maven use to download assets?

Normal dependency example:

~~~xml
<dependency>
  <groupId>com.acme.payments</groupId>
  <artifactId>payment-sdk</artifactId>
  <version>1.4.0</version>
</dependency>
~~~

Maven typically fetches the POM to read dependency metadata and downloads the JAR when needed. To inspect individual assets via the Maven Dependency Plugin (with an appropriate mirror configured):

~~~bash
# Fetch the main artifact; the artifact parameter can include packaging/classifier
mvn -B dependency:get -Dartifact=com.acme.payments:payment-sdk:1.4.0

# Only try this if sources.jar has been published
mvn -B dependency:get -Dartifact=com.acme.payments:payment-sdk:1.4.0:jar:sources
~~~

If sources do not exist, the second command may fail even though the component and main JAR are completely valid. A `404` on the `sources` classifier **does not prove** the library version is missing.

## 11. Lifecycle Management: Deleting a Component vs. Deleting an Asset

The Nexus REST API provides operations on individual components or individual assets. Before running cleanup, know what each operation affects:

| Target | Logical scope | Risk if misunderstood |
|---|---|---|
| **Component** | One GAV/version and its associated assets in a repository | Deletes the JAR/POM/sources of a version actively used by CD |
| **Asset** | A specific file/path | Leaves a component missing a required file or causes inconsistent metadata |
| **Maven metadata** | Info helping locate versions/SNAPSHOTs | Resolver cannot find snapshots/latest even though binary files remain |
| **Cleanup policy** | Removes data based on configured criteria | Deletes releases needed for rollback or keeps unused files |
| **Blob store** | Stores bytes and auxiliary data | Manual deletion can corrupt data and indexes across multiple repositories |

Do not directly edit the database/blob store or delete files on the filesystem to "adjust asset counts." Use Sonatype-supported administration and cleanup mechanisms; verify impacts on repositories and consumers. Cleanup tasks may require an additional blob store compaction step to reclaim disk space depending on Nexus version/configuration.

**Operational note:** Source or Javadoc assets may see fewer downloads during deployment, yet remain critical for IDEs, incident investigation, and audits. Cleanup and retention should follow deliberate policies, not just download counts.

### 11.1. Do not treat component count as a storage metric

Component `A` has a 2 KB POM and a 20 KB JAR; component `B` has a 12 KB POM and a 700 MB WAR. Both count as one logical component, yet their storage sizes differ dramatically. For capacity planning, measure asset/blob sizes, versions, checksums, and cached data rather than only counting components.

For proxies, assets are cached on demand and subject to metadata refresh/negative caching; file counts fluctuate with client usage patterns. For hosted repositories, publishing additional attached assets increases storage consumption without adding new GAV versions.

## 12. Troubleshooting by Component and Asset

| Symptom | Correct interpretation | What to check |
|---|---|---|
| Nexus shows the component, yet Maven reports JAR not found | Component may only have a POM, or JAR was not published/cached | `assets[]` and `downloadUrl` for `.jar`; `packaging` |
| Maven builds fine, but IDE fails to download sources | Missing `sources` classifier, not missing component | Look for `-sources.jar` and Source Plugin config |
| `.jar` exists, yet dependency tree is wrong | Wrong/missing POM or Maven is using different metadata | Compare actual POM and dependency graph |
| GET `maven-metadata.xml` returns 404 | Metadata file/negative cache/upstream issue, not necessarily all versions missing | Metadata URL, proxy TTL, upstream, and request logs |
| Guessed SNAPSHOT path returns 404 | Remote file uses timestamped snapshot | Read `maven-metadata.xml` and actual file path |
| Two repos share the same GAV with different checksums | Different sources/publishes, risk of non-reproducibility | Member repo, group order, content, and provenance |
| Nexus API only shows POM on proxy | Proxy hasn't cached JAR or client hasn't requested it | Request JAR with a client; inspect request/upstream logs |
| `/components` and `/assets` counts differ | One component has multiple assets; separate metadata/pagination | Page through all results and classify assets |
| Maven deploy succeeds for POM, fails on JAR | Multiple HTTP uploads, partial failure | Maven Deploy Plugin logs, permissions, deployment policy, path |
| Deleting a component makes sources/JAR disappear | Component-level operation affects all attached assets | Check operation scope and backups |
| JAR downloads, yet checksum does not match | Different bytes, stale cache, or altered/corrupted content | Compare asset checksum, check upstream and publisher; don't blindly disable validation |

### 12.1. Practical investigation examples

**Scenario A — Maven reports `Could not find artifact ...:jar:1.4.0`**

1. Identify the exact `repository/group` the client uses. Check Maven settings and mirrors; do not assume from a guessed URL.
2. Query `/components` for GAV `com.acme.payments:payment-sdk:1.4.0` in the corresponding member repository.
3. Inspect `assets[]`: are both `.pom` and `.jar` present? If only the POM exists, check `packaging` and publish logs.
4. If both exist, test a direct GET on the JAR using the consumer's identity; inspect 401/403/404/5xx codes.
5. Cross-check local cache `~/.m2/repository`, upstream proxy, and Maven logs to pinpoint where the failure occurs.

**Scenario B — One component has six assets; are there six versions?**

No. GAV is the version identity. Read the filenames to identify the POM, main JAR, sources, javadoc, checksums, or other attachments. Count versions by grouping on GAV **within the scope of a repository**, not by counting files.

**Scenario C — POM and JAR in hosted have different checksums from the proxy**

If the same GAV has different binaries, review the source and policies protecting namespaces, group order, and immutable releases. Do not pick a file based on "whichever is newer" without provenance standards. Best practice is establishing rules against overlapping public and internal GAVs while controlling publishing paths.

## 13. Hands-On Lab: Inventorying a Maven Component

### 13.1. Environment and sample data

Suppose a lab Nexus Repository 3 instance has these repositories:

~~~text
maven-releases      (hosted)
maven-central-proxy (proxy)
maven-public        (group)
~~~

One component in `maven-releases`:

~~~text
com.acme.payments:payment-sdk:1.4.0

payment-sdk-1.4.0.pom
payment-sdk-1.4.0.jar
payment-sdk-1.4.0-sources.jar
payment-sdk-1.4.0-javadoc.jar
~~~

**Task 1 — Classification:**

| File | New component? | Asset? | Notes |
|---|---|---|---|
| `payment-sdk-1.4.0.pom` | No | Yes | POM describing the same GAV |
| `payment-sdk-1.4.0.jar` | No | Yes | Main artifact |
| `payment-sdk-1.4.0-sources.jar` | No | Yes | Classifier `sources` |
| `payment-sdk-1.4.0-javadoc.jar` | No | Yes | Classifier `javadoc` |
| `maven-metadata.xml` | No | May be stored/served as a metadata asset | Not a new GAV version |
| `payment-sdk-1.4.0.jar.sha1` | No | May exist as a separate checksum file | Does not replace the JAR's `checksum` in the REST response |

**Task 2 — Verification via UI/REST:**

1. Browse `maven-releases` via **Browse/Search**, confirming `Group`, `Name`, and `Version`.
2. Retrieve the component JSON from the list or get-by-id API, and record the GAV's asset count.
3. Read `/assets` separately for the same repository; filter by path. Watch for pagination and metadata.
4. Test downloading the POM/JAR using a read-only account; check the source JAR if needed.
5. Check `maven-public` to understand the group download path and identify which member actually serves the file.

**Task 3 — An intentional lab failure:**

Create a Maven project with `packaging=pom` under a different GAV and publish it to the lab hosted repo. Observe that a component **can be valid without a JAR**. Next, try downloading the JAR for those coordinates to confirm that a "file not found" error **does not mean** "the component does not exist."

### 13.2. Result worksheet

| Field | Value for learner to record |
|---|---|
| Actual repository | ... |
| GAV | ... |
| Nexus-assigned Component ID | ... |
| Asset count in component | ... |
| List of `path`/classifier/extension | ... |
| Has POM? Has main JAR? | ... |
| Has sources/Javadoc? | ... |
| Checksum/signature files if any | ... |
| Snapshot metadata/versions if any | ... |
| Fully traversed pagination? | ... |
| Which assets did the client download? | ... |
| Log/API/screenshot evidence | ... |

**PASS** if the learner accurately identifies **one component by GAV and its associated assets**, explains the POM-only case, does not confuse metadata with artifacts, and demonstrates JAR/source download paths from the right hosted/proxy/group repository.

## 14. Quick Takeaways

1. **Maven component in Nexus = one GAV (per repository).** GroupId + ArtifactId + Version form the logical identity.
2. **Asset = one file with a path/download URL.** The same GAV can have POM, JAR, sources, Javadoc, checksums, or signatures.
3. **Classifier and extension select files within the same component**, without creating a new version.
4. **BOMs/parent POMs may have no main JAR**; that is normal behavior.
5. **`maven-metadata.xml` differs from a version's POM**: it helps Maven discover releases and SNAPSHOTs.
6. **Proxies can cache an incomplete set of assets** because clients only request files they need.
7. **A Group is a unified read path**, not a publish target and not a place that duplicates bytes by default.
8. **Deleting a component differs from deleting an asset** and can severely impact pipelines/deployments.
9. **Count components to understand package/version counts; count/measure assets and blobs to understand data and storage usage.**

## Official References

- [Sonatype: Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html) — definitions of component, asset, and hosted/proxy/group repositories.
- [Sonatype: How Components are Defined within Nexus Repository](https://help.sonatype.com/en/nexus-repository-component-definitions.html) — Maven components based on GAV and multiple files per component.
- [Sonatype: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven repository principles and Browse/Search usage.
- [Sonatype: Components API](https://help.sonatype.com/en/components-api.html) — listing/reading components, `assets` structure, and pagination.
- [Sonatype: Assets API](https://help.sonatype.com/en/assets-api.html) — listing/reading assets, `path`, checksum, and download URLs.
- [Sonatype: API Reference](https://help.sonatype.com/en/api-reference.html) — REST API reference by running Nexus version.
- [Apache Maven: Repository Layout](https://maven.apache.org/repository/layout.html) — mapping coordinates to paths, classifiers, extensions, and SNAPSHOTs.
- [Apache Maven: Repository Metadata](https://maven.apache.org/repositories/metadata.html) — meaning of `maven-metadata.xml` and metadata levels.
- [Apache Maven: Artifacts](https://maven.apache.org/repositories/artifacts.html) — GAV, classifier, extension, and baseVersion.

*All organization names, GAVs, paths, JSON responses, and checksums in the examples are illustrative; when applying in practice, verify your exact Nexus version, repository format, read/write permissions, Maven/CI configuration, and retention policies.*
