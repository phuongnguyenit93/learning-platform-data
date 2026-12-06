# Configuring Version Policy, Layout Policy, and Content Type Validation

> **Chapter:** Maven Repositories  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — operating Sonatype Nexus Repository to manage, distribute, and control artifacts across the build/release pipeline; covering hosted, proxy, group, Maven, npm, Docker registries, CI/CD integration, retention policies, access control, backups, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the **version policy** of a Maven 2 repository in Nexus and choose `RELEASE`, `SNAPSHOT`, or `MIXED` based on artifact lifecycle.
2. Explain **layout policy** `STRICT` and `PERMISSIVE`, and recognize paths conforming to Maven conventions.
3. Distinguish **strict content type validation** from layout checks, version checks, checksums, and security scanning.
4. Configure a pair of Maven hosted repositories for releases/snapshots, connect a Maven client, and test the path from CI to Nexus.
5. Diagnose common publish or resolution failures caused by wrong policies, paths, MIME types, permissions, or endpoints.

## 1. Context: What Does a Maven 2 Repository in Nexus Manage?

Nexus Repository organizes repositories by **format** and **type**. For Maven:

- **Format `maven2`:** follows the Maven 2 repository structure, including package coordinates, POMs, JARs/WARs, and metadata.
- **Hosted:** where CI or authorized developers **publish** internal artifacts.
- **Proxy:** an access/caching endpoint to an upstream Maven repository, such as Maven Central.
- **Group:** a **read** endpoint combining multiple member Maven hosted/proxy repositories.

These are orthogonal dimensions: a Maven repository can still be hosted, proxy, or group. The policies in this lesson help Nexus handle **Maven artifacts** according to their proper lifecycle and layout. They do not replace access control, retention, backups, or security scanning.

Organizational example:

| Example name | Format | Type | Purpose |
| --- | --- | --- | --- |
| `maven-releases` | `maven2` | Hosted | CI publishes stable releases |
| `maven-snapshots` | `maven2` | Hosted | CI publishes development builds |
| `maven-central-proxy` | `maven2` | Proxy | Caches dependencies from Maven Central |
| `maven-public` | `maven2` | Group | Developers/CI download dependencies through a single URL |

**Operational scope:** Specific setup steps focus on **Maven 2 hosted** repositories because that is where upload acceptance policies apply most directly. Depending on the Nexus version/edition and recipe, some fields also appear on proxy/group repositories, but do not assume every repository shares identical upload behavior.

## 2. How Does Maven Identify and Organize Artifacts?

Maven identifies packages using **coordinates**:

~~~text
groupId : artifactId : version [: packaging / extension] [: classifier]

Example:
com.example.platform : pricing-client : 1.7.0
~~~

Suppose the artifact is a JAR with group `com.example.platform`, artifact `pricing-client`, and version `1.7.0`. Standard Maven 2 layout uses these paths:

~~~text
com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.pom
com/example/platform/pricing-client/maven-metadata.xml
~~~

For classifier variants such as `sources`:

~~~text
com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0-sources.jar
~~~

**Breakdown of each part:**

1. `groupId` turns dots into forward slashes in the path: `com.example.platform` → `com/example/platform`.
2. `artifactId` forms the package directory: `pricing-client`.
3. `version` forms the version directory: `1.7.0`.
4. Filenames follow `artifactId-version[-classifier].extension`.
5. POMs and metadata tell Maven about dependencies, available versions, and how to resolve artifacts; checksums may accompany files to verify integrity.

Therefore, **merely having a `.jar` file on a server is not enough** for Maven to treat it as a valid package. The repository must match the format, path layout, and metadata Maven expects.

### For SNAPSHOTs, filenames may include timestamps

When a project uses version `1.8.0-SNAPSHOT`, standard Maven deploy typically generates unique snapshots containing a timestamp and build number:

~~~text
com/example/platform/pricing-client/1.8.0-SNAPSHOT/
  pricing-client-1.8.0-20261130.023000-1.jar
  pricing-client-1.8.0-20261130.023000-1.pom
  maven-metadata.xml
~~~

This is a structural example, **not a filename to construct manually**. The Maven Deploy Plugin coordinates metadata to map the logical `1.8.0-SNAPSHOT` version to the actual snapshot file. Timestamps, build numbers, and auxiliary files depend on tool configuration.

## 3. Version Policy: RELEASE, SNAPSHOT, and MIXED

**Version policy** defines which class of versions a Maven repository accepts. This is how active development data is separated from released data.

| Version policy | Suited for | Expected examples | Unsuitable cases |
| --- | --- | --- | --- |
| **RELEASE** | Released versions with stable identities | `1.7.0`, `2.0.1`, `3.0.0-rc1` if treated by the org as non-SNAPSHOT | `1.8.0-SNAPSHOT` |
| **SNAPSHOT** | Mutable development builds | `1.8.0-SNAPSHOT` | `1.7.0` |
| **MIXED** | Deliberately accepting both releases and snapshots | Both `1.7.0` and `1.8.0-SNAPSHOT` | Unsuitable when separating permissions, retention, and immutability by lifecycle |

The UI may display `Release`, `Snapshot`, `Mixed`, while the API typically uses `RELEASE`, `SNAPSHOT`, `MIXED`. Always verify the actual configuration on your running Nexus version.

### 3.1. RELEASE

Choose `RELEASE` for repositories holding stable artifacts consumed by other teams as dependencies or deployed by CD. For example:

~~~text
com.example.platform:pricing-client:1.7.0
com.example.platform:pricing-client:2.0.0
~~~

In a sound workflow, published releases are treated as **immutable**: a given version coordinate must return the exact same content over time. Achieving this requires **adding deployment/write policy**, access permissions, and matching CI controls; **version policy RELEASE alone does not prohibit overwriting a release**.

### 3.2. SNAPSHOT

Choose `SNAPSHOT` for active development builds published frequently by CI:

~~~text
com.example.platform:pricing-client:1.8.0-SNAPSHOT
~~~

SNAPSHOT content can change between builds and produce multiple timestamped snapshots. That is useful for integration testing, yet requires dedicated retention/cleanup to avoid filling the blob store and bloating metadata. When cutting a stable release, the pipeline switches the version to `1.8.0` and publishes to the release repository.

**Key reminder:** Maven clients apply snapshot and metadata update policies; if a team fails to receive a new build, the cause may be Maven local cache/update policy, metadata, or repository group configuration rather than Nexus version policy alone.

### 3.3. MIXED

`MIXED` accepts both releases and snapshots. It can be helpful for test sandboxes or legacy systems whose workflows have not yet separated the two artifact streams. However, for production CI/CD, most teams maintain **two separate hosted repositories** to:

- Clearly restrict who may publish releases.
- Apply shorter retention to snapshots than releases.
- Enforce different deployment policies across the two streams.
- Reduce the risk of pipelines accidentally consuming development builds in stable environments.
- Simplify troubleshooting, backups, and storage allocation per lifecycle.

`MIXED` **is not** a mechanism that promotes SNAPSHOTs into RELEASEs, nor does it make versions "more stable."

### 3.4. Version policy and Maven version are not the same thing

| Concept | Where is it defined? | Example |
| --- | --- | --- |
| **Project version** | `pom.xml` or Maven build configuration | `1.8.0-SNAPSHOT` |
| **Repository version policy** | Repository configuration in Nexus | `SNAPSHOT` |
| **Deployment/write policy** | Storage settings of the hosted repository | Allow writes, write once only, or read-only |
| **Retention/cleanup policy** | Procedures and artifact cleanup tasks | Keep snapshots per approved duration or criteria |

If Maven `pom.xml` still ends in `-SNAPSHOT` while CI deploys to a `RELEASE` repository, Nexus can reject the upload for violating version policy. You cannot fix this properly by renaming the repository: fix the version or target the right endpoint.

## 4. Layout Policy: STRICT and PERMISSIVE

**Layout policy** governs how strictly uploads must follow the **Maven 2 path layout**.

| Layout policy | Interpretation | Usage recommendation |
| --- | --- | --- |
| **STRICT** | Requires contents/paths to conform to standard Maven 2 layout | Best default for new Maven repositories, especially CI hosted repos |
| **PERMISSIVE** | Allows paths that do not strictly follow Maven layout per recipe support | Only when compatibility with a verified legacy source or workflow is needed |

### 4.1. What makes a path "layout-compliant"?

Standard path for coordinates `com.example.platform:pricing-client:1.7.0`:

~~~text
/repository/maven-releases/com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
~~~

Paths that **are not** standard Maven 2 artifact paths for those coordinates:

~~~text
/repository/maven-releases/shared/pricing-client.jar
/repository/maven-releases/com.example.platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
/repository/maven-releases/com/example/platform/pricing-client/latest/pricing-client.jar
~~~

In these examples, `shared/` omits GAV coordinates, `com.example.platform` was not converted to slash-separated directories, and `latest` is not the actual declared artifact version.

The standard Maven Deploy Plugin generates proper layouts from the POM. Manual uploads via `curl`, file copy scripts, or custom pipelines are much more prone to generating bad paths.

### 4.2. What does STRICT help with?

- Reduces the chance of arbitrary, non-Maven files landing in a hosted repository.
- Keeps endpoints aligned with how Maven and Gradle locate POMs/JARs/metadata.
- Catches pipelines generating malformed paths early rather than letting errors surface downstream.

However, `STRICT` **does not guarantee** that the POM is semantically valid XML, that the JAR is safe, that the version follows release standards, or that all dependencies resolve cleanly. It focuses on **layout**, not every aspect of content quality.

### 4.3. When is PERMISSIVE used?

Some legacy repositories hold Maven assets at non-standard paths or rely on older publishing tools that do not strictly adhere to Maven 2 layout. Within the scope supported by Nexus, permissive mode can preserve compatibility.

Switching to `PERMISSIVE` broadens what non-standard paths may be accepted or served, yet Maven clients still need **resolvable coordinates and metadata**. Permissive mode does not repair broken POMs, generate missing metadata, or turn a malformed layout into standard Maven artifacts.

For new systems, prefer **fixing the pipeline to publish with proper Maven protocols and GAV** before relaxing layout policy. If legacy data requires an exception, isolate it in a dedicated repository and document the rationale.

### 4.4. Layout policy vs. repository format

A Maven 2 hosted repo with strict layout is completely different from a Raw hosted repo:

- Maven 2 strict expects GAV coordinates and Maven layout.
- Raw lets you manage HTTP files under arbitrary paths without acting as a full Maven registry.

Changing `STRICT` to `PERMISSIVE` **does not convert a Maven repository into Raw** or make it speak npm or Docker registry protocols.

## 5. Strict Content Type Validation: Checking Uploaded Content Types

**Strict Content Type Validation** is a setting that validates uploaded content types (where offered by the Nexus recipe/version), usually located under the repository's **Storage** section. When enabled, Nexus verifies that the media type of uploaded data matches rules/formats expected for the asset.

Its purpose is to reduce the risk of a client uploading mismatched content into a repository—for example, a file named `.jar` whose actual content type is incompatible. Specific implementation and accepted MIME types depend on **Nexus version and format**; verify behavior through tests on your target instance.

### 5.1. Distinguishing four validation layers

| Mechanism | What does it check? | What does it **not** replace? |
| --- | --- | --- |
| **Version policy** | Does the version match the allowed release/snapshot group? | Overwrite prevention, security scanning |
| **Layout policy** | Does the asset follow the required Maven path/layout? | MIME type checks, byte inspection |
| **Strict Content Type Validation** | Does the uploaded content type match the repository/asset rules? | Full POM parsing, malware scanning, signatures |
| **Checksums/digests and signatures** | Content integrity and/or publisher authenticity per verification method | Version/layout policies or access control |

**Strict content type validation is not a malware scanner, SBOM generator, or dependency vulnerability analyzer.** Supply-chain security requires layering dependency/image scanning, signature verification, provenance, and approval gates.

### 5.2. Common Maven content types

| Asset | Role | Commonly seen content types (for reference) |
| --- | --- | --- |
| `.pom` | Project metadata and POM XML dependencies | XML (`application/xml`, `text/xml` depending on client/system) |
| `.jar`, `.war` | Binary/ZIP-structured artifacts per packaging type | Often `application/java-archive`, `application/zip`, or `application/octet-stream` depending on tooling |
| `maven-metadata.xml` | Version listings and snapshot info | XML |
| Checksum files | Supports artifact hash verification | Plain text or system-accepted MIME type |

Values in this table are **illustrative examples of encountered MIME types**, not an official Nexus allowlist per file suffix. Standard Maven clients/upload tools normally send compatible transfer types automatically.

### 5.3. Handling content type errors

Suppose a custom HTTP pipeline sends an upload with the wrong `Content-Type` header or uploads a file whose content does not match its declared type. With strict validation enabled, Nexus can reject the request. Exact HTTP codes and messages vary by version and route.

Troubleshooting steps:

1. Capture the **URL, upload method, filename, HTTP status, and error message from Nexus**.
2. Verify the file is genuinely a valid Maven JAR/POM/metadata file per pipeline requirements.
3. Inspect the MIME type sent by the client, whether an intermediate proxy alters headers, and the request path.
4. Prefer standard `mvn deploy` or properly configured `mvn deploy:deploy-file` instead of hand-crafted HTTP uploads.
5. If an exception seems needed, investigate why the MIME type mismatches and test adjustments in a **lab** repository before altering production policies.

**Do not immediately turn off strict validation upon seeing HTTP 4xx:** the error might actually stem from version policy, layout, permissions, group membership, or an already-existing version. Only change settings after confirming the root cause.

## 6. Designing Policies for Releases and Snapshots

A typical Sonatype Nexus Repository setup uses two Maven 2 hosted repositories:

| Setting | `maven-releases` | `maven-snapshots` |
| --- | --- | --- |
| Format / Type | Maven 2 / Hosted | Maven 2 / Hosted |
| Version policy | **RELEASE** | **SNAPSHOT** |
| Layout policy | **STRICT** | **STRICT** |
| Strict Content Type Validation | Enabled when appropriate and supported; test with Maven client | Enabled when appropriate and supported; test with Maven client |
| Deployment/write policy | **Disallow overwrites** after initial publish | May allow updates/snapshots per CI workflow |
| Blob store | Durable backend with adequate capacity | Backend sized for write throughput and retention |
| Cleanup | Retain releases for support/rollback lifecycles | Retain snapshots on a shorter window |
| Publish permissions | Restricted to authorized release pipelines/accounts | Development CI per repository/project |
| Read permissions | Authorized consumers/CD | Integration CI/developers as needed |

**Note:** **Deployment policy** UI labels (e.g., Allow redeploy, Disable redeploy, Read-only) and REST API **writePolicy** values (e.g., `ALLOW`, `ALLOW_ONCE`, `DENY`) may display differently across versions. `ALLOW_ONCE` prevents overwriting existing content at the same path; verify both metadata and snapshot behavior in your live environment.

### 6.1. Four control layers working together

~~~mermaid
flowchart LR
    A["CI Maven build"] --> B["Determine version from POM"]
    B --> C{"Repository version policy"}
    C -->|Matching RELEASE / SNAPSHOT| D{"Layout policy"}
    C -->|Mismatch| X["Reject deploy"]
    D -->|Valid path| E{"Content type validation"}
    D -->|Invalid layout| X
    E -->|Accepted content| F{"Permissions and deployment/write policy"}
    E -->|Invalid content| X
    F -->|Write permitted| G["Maven hosted + blob / metadata"]
    F -->|Unauthorized or overwrite blocked| X
~~~

This diagram illustrates **the policy checks an upload must satisfy**; it does not depict Nexus's fixed internal evaluation order. Nexus may check authentication/authorization before other validations; the first error returned depends on the request path.

### 6.2. Configuring in the administration UI

Menu labels may vary by version, yet the workflow is typically:

1. Open **Repositories** in Nexus administration and create **Maven 2 (hosted)**.
2. Choose a clear role-based name, such as `maven-releases`.
3. Select **Version policy = Release** and **Layout policy = Strict**.
4. Under storage, select the blob store, set deployment policy to disallow overwrites, and enable content type validation where available and appropriate.
5. Save, confirm the repository is online, and verify its URL, CI roles/privileges, and retention policy.
6. Create `maven-snapshots` similarly, selecting **Snapshot** and a deployment policy matching your dev workflow.
7. Create Maven proxy/group repositories for dependency resolution if needed, then configure members and priority order.

**Do not choose `maven2 (group)` as an upload target**: groups primarily serve a unified read URL. Pipelines must deploy to the appropriate hosted repository.

### 6.3. REST API configuration example to understand fields

Some Nexus Repository 3 versions expose repository management REST APIs such as `POST /service/rest/v1/repositories/maven/hosted`. The following JSON is an **illustrative configuration sample**; check the API/Swagger schema of your **running Nexus version** before executing:

~~~json
{
  "name": "maven-releases",
  "online": true,
  "storage": {
    "blobStoreName": "default",
    "strictContentTypeValidation": true,
    "writePolicy": "ALLOW_ONCE"
  },
  "maven": {
    "versionPolicy": "RELEASE",
    "layoutPolicy": "STRICT"
  }
}
~~~

`storage.strictContentTypeValidation` controls content type checks; `maven.versionPolicy` and `maven.layoutPolicy` are two independent policies. Exact payload structures and additional/changed fields depend on the live API. Never send this request to production without verifying repository names, blob stores, permissions, and configuration change procedures.

## 7. Configuring the Maven Client to Publish to the Right Hosted Repository

### 7.1. Maven project declaring publish targets

Example in a library's `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.platform</groupId>
  <artifactId>pricing-client</artifactId>
  <version>1.7.0</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <url>https://nexus.example.com/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <url>https://nexus.example.com/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
~~~

Maven uses `<repository>` when the version is a release and `<snapshotRepository>` for SNAPSHOTs. The **ID** in `distributionManagement` links to **server credentials** in CI's Maven `settings.xml`; replace example URLs for your environment.

### 7.2. Credentials and dependency download mirror

Illustrative `settings.xml` snippet for CI:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>CI_USER_FROM_SECRET</username>
      <password>CI_TOKEN_FROM_SECRET</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>CI_USER_FROM_SECRET</username>
      <password>CI_TOKEN_FROM_SECRET</password>
    </server>
  </servers>
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

These are **placeholders**, not real credentials. Pipelines must inject credentials safely from a secret manager into the build environment rather than committing real passwords/tokens into `settings.xml` in Git. If mirrors/private repositories require authentication, also configure a matching `server` for ID `nexus-public` (per policy).

**Clear distinction:**

- `distributionManagement`: **deploy/publish** target into Maven **hosted**.
- `mirror`: dependency **resolve/download** target, typically through a Maven **group**.
- The version in the POM dictates whether Maven chooses the release or snapshot deployment endpoint.
- Nexus enforces version policy/layout/content type, while write permission is governed by roles/privileges and deployment policy.

### 7.3. Publishing from CI

For release `1.7.0`:

~~~bash
mvn -B -s /path/to/ci-settings.xml clean deploy
~~~

To test a SNAPSHOT, change the project version to `1.8.0-SNAPSHOT` inside a controlled release/versioning flow and run the same command. The Maven Deploy Plugin will choose `snapshotRepository` if configured.

To verify the dependency can be downloaded from the Maven group:

~~~bash
mvn -B -U -s /path/to/ci-settings.xml \
  dependency:get \
  -Dartifact=com.example.platform:pricing-client:1.7.0
~~~

`-U` instructs Maven to actively check for updates on snapshots and certain dependency states; actual resolution still depends on mirrors, metadata, local caches, and client policy. Testing from another pipeline/host avoids mistaking a locally cached `~/.m2/repository` hit for a live download.

### 7.4. Read-only checks without deploying

In an environment with appropriate read permissions, verify the published artifact URL:

~~~bash
curl -fI \
  https://nexus.example.com/repository/maven-releases/com/example/platform/pricing-client/1.7.0/pricing-client-1.7.0.jar
~~~

A successful HTTP response indicates the endpoint can serve the asset at that path; to validate artifact integrity thoroughly, perform an **actual download**, verify its checksum per workflow, and resolve it with Maven in another project. Private repositories require passing credentials via a secure method.

## 8. Policy Test Scenarios in a Lab Environment

To confirm configurations work, create dedicated test repositories with a least-privilege CI account. Do not intentionally publish invalid data or modify policies directly on production.

| Test case | Repo and policy | Action | Expected result |
| --- | --- | --- | --- |
| **A — Valid release** | `maven-releases` / RELEASE, STRICT | `mvn deploy` `1.7.0` for the first time | Publish succeeds if authorized and artifact is valid |
| **B — Snapshot to release repo** | `maven-releases` / RELEASE | Attempt deploying `1.8.0-SNAPSHOT` to release URL | Rejected by version policy |
| **C — Valid snapshot** | `maven-snapshots` / SNAPSHOT, STRICT | `mvn deploy` `1.8.0-SNAPSHOT` | Publish succeeds if configured properly |
| **D — Release to snapshot repo** | `maven-snapshots` / SNAPSHOT | Attempt deploying `1.7.0` to snapshot URL | Rejected by version policy |
| **E — Non-standard path** | Maven hosted / STRICT | Use a test tool to upload an asset at a non-Maven path | May be rejected by layout policy |
| **F — Invalid MIME type** | Hosted with strict content validation enabled | Upload a lab asset with mismatched content type or content | May be rejected by the version's validation mechanism |
| **G — Overwrite release** | Hosted / `ALLOW_ONCE` | Republish the same existing asset path with different content | Blocked by write/deployment policy |
| **H — Download via group** | `maven-public` / Maven group | Resolve published GAV with Maven from a fresh client | Fetches artifact from the matching hosted member |

**To intentionally test B and D:** run against a lab repository or temporarily override `distributionManagement` in a test project, since Maven normally routes to `repository` or `snapshotRepository` based on version. Sending a version to the "wrong" endpoint does not happen by default when running `mvn deploy` on a properly configured POM.

**When evaluating E and F:** "may be rejected" reflects that checks depend on recipe/version, how the request is sent, and asset payload. Record exact error details and compare against live settings rather than assuming how the server inspects bytes, extensions, or headers before verifying.

### What should a test record capture?

- Nexus version and repository format/type.
- Active version/layout/content validation/deployment policies.
- Publish command, Maven version, POM version, and target URL.
- HTTP status, Maven/Nexus logs, checksum, and stored GAV.
- Post-publish download behavior, including from a clean CI runner.
- For SNAPSHOTs, how metadata and timestamped files were generated.

This separates **policy errors** from client, network, or credential failures.

## 9. Common Errors and Root-Cause Analysis

| Symptom | Causes to check | Remediation |
| --- | --- | --- |
| `mvn deploy` of `-SNAPSHOT` rejected at release repo | Version policy is RELEASE or wrong URL | Check POM version, `distributionManagement`, and target hosted |
| Release upload to snapshot repo rejected | SNAPSHOT version policy | Use release endpoint or fix versioning workflow |
| HTTP 4xx when uploading custom path | Violates Maven layout, wrong content type, or other policy | Check actual path, MIME/headers, server message, and use standard Maven plugin |
| Second publish of same release version rejected | `ALLOW_ONCE`/Disable redeploy or asset already exists | Increment version to publish a new build; avoid overwriting releases |
| JAR exists in Nexus yet Maven fails to resolve GAV | File sits in Raw or broken layout/POM/metadata | Confirm `maven2` format, coordinates, filename, POM, and URL |
| `401 Unauthorized` | Client unauthenticated, missing server ID, or wrong token | Check `settings.xml`, CI secrets, authentication realm |
| `403 Forbidden` | Account lacks corresponding write/read privilege | Check repository roles/privileges; do not grant blanket admin rights |
| `404 Not Found` resolving via group | Missing artifact, group missing member, wrong URL/GAV, or stale metadata/cache | Inspect hosted directly, group members, Maven local cache, and proxy |
| Stale SNAPSHOT still used | Client cache/update policy, `maven-metadata.xml`, or snapshot version | Check metadata, clean runner, and Maven update policy |
| Content type validation message | Client sent wrong MIME type, wrong file type, or proxy altered headers | Check file, extension, request headers; test standard tool in lab |
| Slow Nexus publishes or write errors | Blob store full, DB/metadata error, directory permissions, or storage I/O | Measure filesystem/inodes, Nexus logs, and backend health |

**Distinguishing error groups:**

- `401/403` usually indicates authentication/permissions, not version policy.
- `404` during dependency downloads usually points to paths, GAV, members, or metadata.
- A `400/409/4xx` during deploy can stem from validation or write policies; **read the exact message** instead of hardcoding a status to one policy.
- HTTP statuses can be altered by reverse proxies, authentication layers, and Nexus versions.

### Prioritized diagnostic workflow

1. **Capture the exact request:** Maven command, POM version, URL, repository name, HTTP status, response, and timestamp.
2. **Verify format/type:** must be `maven2 + hosted` for deploy targets; resolve targets may be `maven2 + group`.
3. **Check version policy:** release or snapshot? Did Maven select the right `distributionManagement` block?
4. **Check layout:** does the path match groupId/artifactId/version and standard naming?
5. **Check content type:** are MIME/headers/files valid? Is Strict Content Type Validation enabled?
6. **Check deployment settings:** does the account have rights? Is the repo `ALLOW_ONCE` or read-only? Does the asset already exist?
7. **Check metadata/cache/storage:** are POM/metadata published, do blob/database have space, and are group members right?
8. **Retry in a controlled manner** in a lab or clean runner and save logs for comparison.

Never "make it work" by simultaneously switching version policy to MIXED, layout to PERMISSIVE, disabling content validation, and allowing overwrites; doing so masks the real root cause and widens risk across the release pipeline.

## 10. Integrating with CI/CD and Long-Term Operations

The three core policies deliver maximum value when tied to a **release workflow**.

### 10.1. A consistent build – publish – deploy flow

~~~mermaid
flowchart LR
    Git["Git commit"] --> CI["CI: test / package"]
    CI --> V{"POM version"}
    V -->|Release| RH["Maven RELEASE hosted"]
    V -->|SNAPSHOT| SH["Maven SNAPSHOT hosted"]
    RH --> GR["Maven read group"]
    SH --> GR
    PR["Maven upstream"] --> PX["Maven proxy"]
    PX --> GR
    GR --> CL["CI consumer / developer"]
    RH --> CD["CD pulls selected release"]
~~~

In this example, CI picks the repository by version; consumers typically download via the group. CD should record **GAV, checksum, and commit/build ID** to deploy the exact tested build.

### 10.2. Access control and security

- Separate CI accounts publishing releases from accounts publishing snapshots when policy requires it.
- Grant upload privileges only to the target hosted repositories; developers/CD receive read access as needed.
- Store tokens in CI's secret manager, avoiding printing headers or credentials in logs.
- Use HTTPS, validate certificates and proxies, and reject insecure protocols per org policy.
- Use dependency/SBOM scanning, artifact signing, or provenance verification where supply-chain controls apply.

**Selecting RELEASE + STRICT + strict content validation does not prove an artifact is vulnerability-free.**

### 10.3. Capacity, retention, and backups

- SNAPSHOTs generate continuous churn, requiring cleanup policies and monitoring of metadata/blob growth.
- RELEASEs are retained longer; `ALLOW_ONCE` plus versioning supports reliable rollbacks.
- Proxy caches need separate policies; a group is not a full replica of all members.
- Backups must be consistent between **database/metadata and blob store**, verified with restore drills. Copying JAR files or blobs alone does not guarantee full repository recovery.
- Plan storage and inodes across hosted/proxy repos, databases, logs, and temp files. When Nexus cleanup logically removes assets, reclaiming physical blob space may require a storage-specific compaction task.

### 10.4. When should policies be changed?

Changing policies on an active repository can affect pipelines, metadata, and existing artifacts. For example, switching from MIXED to RELEASE blocks future snapshots but **does not automatically move or delete existing stored snapshots**. Likewise, switching PERMISSIVE to STRICT does not automatically fix legacy paths.

When tightening policies, a safer procedure is:

1. Inventory the repository, stored versions, clients, and endpoints in use.
2. Define target policies, clients needing updates, and legacy data needing retention.
3. Test on a new hosted repository in the lab.
4. Update `distributionManagement`/credentials and CI flows to the new target; update read groups as needed.
5. Migrate or republish artifacts via supported mechanisms; never copy/edit files directly in the blob store.
6. Monitor publish/resolve errors and keep a configuration rollback plan ready.

## 11. Hands-On Lab: Lifecycle-Based Maven Repository Controls

**Context:** A team builds the library `com.example.platform:pricing-client`. Development branches produce daily SNAPSHOTs; the release pipeline publishes `1.7.0`, `1.8.0` for multiple consuming services. Nexus also proxies Maven Central for CI.

**Tasks:**

1. Design three endpoints: Maven release hosted, snapshot hosted, and download group. Specify format/type for each.
2. Choose version, layout, content validation, and deployment policies for both hosted repositories; explain retention rules.
3. Configure `distributionManagement` in the POM and `servers` in Maven settings so CI publishes each type properly.
4. Publish `pricing-client:1.7.0` and `pricing-client:1.8.0-SNAPSHOT` in a lab; inspect paths/POM/metadata after upload.
5. Execute two negative tests in **lab repositories**: send a SNAPSHOT to the release repository and a non-standard path to a strict repository. Capture HTTP responses and logs.
6. From a clean runner, resolve `pricing-client:1.7.0` through the Maven group, recording the checksum and build ID.
7. Explain why a content type error should not be resolved by disabling every policy at once.

### Configuration worksheet

| Property | Hosted release | Hosted snapshot | Read group |
| --- | --- | --- | --- |
| Format | ? | ? | ? |
| Type | ? | ? | ? |
| Version policy | ? | ? | Per recipe/config; not a publish target |
| Layout policy | ? | ? | Per recipe/config; member sources must align |
| Strict content validation | ? | ? | Verify per feature/version |
| Deployment/write policy | ? | ? | Normally do not publish to groups |
| CI URL | ? | ? | Resolve/download |

**Reference answer:** Release: `maven2 + hosted + RELEASE + STRICT`, content type validation enabled where supported, with overwrite-prevention policy. Snapshot: `maven2 + hosted + SNAPSHOT + STRICT`, allowing snapshot publishing per dev workflow. Group: `maven2 + group`, reading from both hosted repos and the configured Maven proxy. Auth/URLs/blob stores/retention depend on the environment.

### Self-assessment questions

1. Does `RELEASE` alone prevent overwriting `1.7.0`? What additional policy is needed?
2. Which repository should `1.8.0-SNAPSHOT` be deployed to? Why might filenames include timestamps?
3. What is the difference between a path violating Maven layout and a file having an incompatible MIME type?
4. Why does permissive layout not automatically repair metadata or let Maven resolve arbitrarily placed files?
5. If `mvn deploy` returns `401`, should you check version policy or credentials first?
6. Why can strict content type validation never replace signature checks and vulnerability scanning?
7. Why does changing the version policy of a live repository not automatically move old artifacts to a new repository?
8. Why should CI publish to hosted yet download dependencies through a group?

## 12. Key Takeaways

- **Version policy** (`RELEASE`, `SNAPSHOT`, `MIXED`) governs which Maven version classes a repository accepts; separate releases and snapshots when permissions, retention, and immutability differ.
- **Layout policy** (`STRICT`, `PERMISSIVE`) controls adherence to Maven 2 path layout; STRICT fits most new repositories.
- **Strict Content Type Validation** checks uploaded content types per product capability; it does not replace security scanning, signature checks, or full POM/JAR semantic validation.
- **Deployment/write policy** and permissions govern overwrite/publish rules; RELEASE alone does not guarantee immutable artifacts.
- **CI publishes to the right Maven hosted repo and clients resolve via a Maven group**; check POM version, `distributionManagement`, `settings.xml`, URLs, permissions, and metadata when errors occur.
- Policies must work alongside cleanup, capacity planning, monitoring, backups, and publish/download testing to ensure a trustworthy build/release pipeline.
