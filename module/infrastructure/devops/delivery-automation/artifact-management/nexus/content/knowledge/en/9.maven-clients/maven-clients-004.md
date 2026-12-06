# Configuring `distributionManagement` for Releases and Snapshots in Maven

## 1. Problem Statement: One Project, Two Publishing Targets

In a build and release pipeline using **Sonatype Nexus Repository**, Maven has two distinct needs: **reading published dependencies** and **pushing the project's artifacts** to a shared repository. A project may read libraries through a Nexus group repository such as `maven-public`, while needing to publish official releases to `maven-releases` and development builds to `maven-snapshots`.

The **`<distributionManagement>`** element in `pom.xml` specifies the **Maven deploy destination**. In a typical deployment setup, it contains:

- **`<repository>`**: the target used to publish **releases**, such as version `1.2.0`.
- **`<snapshotRepository>`**: the target used to publish **snapshots**, such as version `1.3.0-SNAPSHOT`.

The Maven Deploy Plugin reads the project's Maven coordinates and selects the target from this configuration during the `deploy` phase. The primary selection rule is the **project version** (including an inherited version or one computed from configuration), not the Git branch name or an arbitrary filename.

**Learning outcomes:** after this lesson, you will be able to:

1. Configure a POM with both release and snapshot targets using properly formatted NXRM3 URLs.
2. Bind the matching `server.id` in `settings.xml` to each `distributionManagement` repository; use secrets securely.
3. Predict the deploy destination for different project versions, including when `snapshotRepository` is omitted.
4. Run and verify `mvn deploy` in development and CI/CD environments.
5. Distinguish publish configuration from download/mirror configuration, Nexus policies, and error scenarios.

> **Assumptions in examples:** Nexus Repository **3** is running over HTTPS with two **maven2 (hosted)** repositories named `maven-releases` and `maven-snapshots`. Hostnames, accounts, and artifact coordinates are illustrative; verify the URLs, Maven/Java versions, permissions, and policies of your instance before use.

## 2. Separating Dependency Reading and Publishing Flows

```mermaid
flowchart LR
    DEV["Developer / CI Maven"] -->|"resolve dependency"| G["maven-public<br/>maven2 group"]
    G --> R["maven-releases<br/>hosted"]
    G --> S["maven-snapshots<br/>hosted"]
    G --> P["maven-central<br/>proxy"]
    P --> U["Maven Central upstream"]
    DEV -->|"mvn deploy - version 1.2.0"| R
    DEV -->|"mvn deploy - version 1.3.0-SNAPSHOT"| S
```

| Configuration Component | Purpose | Typical Location |
|---|---|---|
| `distributionManagement.repository` | URL and ID of the **release publish target** | `pom.xml` or parent POM |
| `distributionManagement.snapshotRepository` | URL and ID of the **snapshot publish target** | `pom.xml` or parent POM |
| `settings.servers.server` | Credentials/transport config for the endpoint with matching ID | `~/.m2/settings.xml` or CI file passed via `-s` |
| `settings.mirrors` | Redirects **dependency/plugin reads** to the Nexus group | User/CI `settings.xml` |
| `repositories` and `pluginRepositories` | Describes **download** sources for dependencies/plugins | POM or Maven settings profile |
| Nexus hosted repository | Accepts/stores releases or snapshots per version policy | Nexus admin UI/API |
| Nexus group repository | Provides a single read URL aggregating hosted/proxy members | Nexus admin UI/API |

**Core point:** `<distributionManagement>` **does not replace** `<repositories>`, `<pluginRepositories>`, or `<mirrors>`. A project can build normally when only downloading dependencies from Maven Central yet still fail to deploy due to missing URLs, permissions, or publish credentials.

Use **hosted** repositories as publish destinations in this lesson. A **proxy** fetches content from upstream, and a **group** is normally a read gateway. Certain other formats support writable groups in specific Nexus versions, but do not assume a Maven group is a valid deploy target.

## 3. Preparing Two Hosted Maven Repositories in Nexus

### 3.1. Server-Side Configuration

The Nexus administrator navigates to **Repositories** and confirms:

| Property | Release Repo | Snapshot Repo |
|---|---|---|
| Name (example) | `maven-releases` | `maven-snapshots` |
| Format / Type | `maven2 / hosted` | `maven2 / hosted` |
| Maven Version Policy | **Release** | **Snapshot** |
| Layout Policy | Typically **Strict** for standard Maven | Typically **Strict** for standard Maven |
| Deployment Policy | Typically **Disable redeploy** to preserve release immutability | Chosen per organizational snapshot policy |
| Typical access URL | `https://nexus.example.com/repository/maven-releases/` | `https://nexus.example.com/repository/maven-snapshots/` |
| Storage | Blob store with sufficient capacity and healthy status | Blob store with sufficient capacity and healthy status |

Field names, UI placement, and options may vary by version/edition or deployment model. These two hosted repositories are common defaults provided by Sonatype; you must still verify that the repositories actually exist, are Online, and that public URLs are properly routed by any reverse proxy.

**Why separate them?** Releases (e.g., `1.2.0`) serve stable deployments and should be treated as immutable once published. Snapshots (e.g., `1.3.0-SNAPSHOT`) are in-development builds that can be deployed repeatedly with metadata and timestamped builds so Maven resolves the latest build. The two types require different retention mechanisms and write permissions.

### 3.2. Build Account Permissions

The CI account should only have the permissions it needs:

- Read dependencies via `maven-public` or hosted/proxy per policy.
- Add artifacts to `maven-snapshots` for development branches.
- Allow publishing to `maven-releases` only from a controlled release process, ideally using separate credentials or CI variables protected by branch/tag.
- Restrict `edit`/`delete` on the release repository; exact privileges depend on how Maven writes metadata and repository policies.

Nexus privileges are typically named by format, repository, and action, such as `nx-repository-view-maven2-maven-releases-add`. Do not grant `nx-admin` to a pipeline just to work around a 403 error. Use a test account and verify permissions in staging during setup.

## 4. Configuring `distributionManagement` in `pom.xml`

### 4.1. Complete POM for a Test Project

Create or edit `pom.xml` at the Maven project root as in the following example:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <groupId>vn.example.platform</groupId>
  <artifactId>orders-client</artifactId>
  <version>1.3.0-SNAPSHOT</version>
  <packaging>jar</packaging>

  <distributionManagement>
    <repository>
      <id>nexus-releases</id>
      <name>Company Maven Releases</name>
      <url>https://nexus.example.com/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
      <id>nexus-snapshots</id>
      <name>Company Maven Snapshots</name>
      <url>https://nexus.example.com/repository/maven-snapshots/</url>
    </snapshotRepository>
  </distributionManagement>
</project>
```

Explanation of key fields:

| Field | Meaning |
|---|---|
| `groupId: vn.example.platform` | Logical artifact namespace; maps to directory `vn/example/platform/` in Maven layout |
| `artifactId: orders-client` | Artifact name |
| `version: 1.3.0-SNAPSHOT` | Marker telling Maven this is a snapshot |
| `packaging: jar` | Primary artifact type; POMs use `pom`, applications may use `war`, etc. |
| `repository.id: nexus-releases` | Key Maven uses to find matching credentials in `settings.xml` |
| `snapshotRepository.id: nexus-snapshots` | Separate credential key for the snapshot target |
| `url` | Endpoint of the **hosted repository**, not the `/service/rest/v1/` API or a group repository |

Note that `<id>` **does not have to match the Nexus repository name**. Maven uses the ID as a lookup key against `<server><id>...`, while the URL determines the network address. Choosing readable IDs, such as `nexus-releases` and `nexus-snapshots`, reduces the risk of mixing up credentials.

If your organization uses a custom context path or reverse proxy, take the exact URL from the Nexus configuration; for example, `https://nexus.example.com/nexus/repository/maven-releases/` may be valid with context path `/nexus`. **Do not copy legacy NXRM2 URLs** like `/nexus/content/repositories/releases/` into a default NXRM3 POM.

### 4.2. How Does Maven Choose the Target?

With the configuration in section 4.1, Maven Deploy Plugin selects:

| Project version | Classification | Target of `mvn deploy` |
|---|---|---|
| `1.3.0-SNAPSHOT` | Snapshot | `snapshotRepository` → `maven-snapshots` |
| `1.3.0` | Release | `repository` → `maven-releases` |
| `2.0.0-RC1` | Release per snapshot suffix rule | `repository`; `RC` does not automatically make it a snapshot |
| `2.1.0-SNAPSHOT` | Snapshot | `snapshotRepository` → `maven-snapshots` |

Selection is based on the version **Maven sees in the effective project**, including inherited versions or versions computed by CI before running deploy. Switching from branch `develop` to `main` **does not automatically change** `1.3.0-SNAPSHOT` to `1.3.0`.

If `<snapshotRepository>` is omitted, Maven may fall back to `<repository>` for snapshots. When `repository` is a Nexus hosted repository with Version Policy **Release**, this upload is usually rejected. Always **declare both targets explicitly** when the organization separates releases and snapshots.

```mermaid
flowchart TD
    M["mvn deploy"] --> V{"Does project version<br/>have -SNAPSHOT suffix?"}
    V -->|"Yes"| S["distributionManagement.snapshotRepository"]
    V -->|"No"| R["distributionManagement.repository"]
    S --> HS["maven-snapshots (hosted)"]
    R --> HR["maven-releases (hosted)"]
```

**Nexus policy is an independent check:** if the POM version is `1.3.0-SNAPSHOT` but the `snapshotRepository` URL mistakenly points to `maven-releases`, Maven still picks the snapshot configuration, yet Nexus rejects it due to version policy or deployment policy. The check order should be **version → Maven-selected target → URL → Nexus policy**.

### 4.3. Snapshots Stored with Timestamps and Metadata

During normal snapshot deployment, a declared `1.3.0-SNAPSHOT` build can be stored as assets containing a timestamp and build number, for example:

```text
vn/example/platform/orders-client/1.3.0-SNAPSHOT/
  orders-client-1.3.0-20261130.030000-1.jar
  orders-client-1.3.0-20261130.030000-1.pom
  maven-metadata.xml
```

The timestamp and build number in the example are not fixed literal values. Maven and Nexus maintain metadata so consumers declaring `1.3.0-SNAPSHOT` locate the concrete build. **Do not manually construct timestamped URLs** in dependency POMs; rely on the Maven resolver and verify snapshot update policies on clients.

Releases have a more stable path structure:

```text
vn/example/platform/orders-client/1.3.0/
  orders-client-1.3.0.jar
  orders-client-1.3.0.pom
```

To preserve exact repeatability of released builds, forbid redeploying releases and govern versions via a release workflow. For snapshots, cleanup policies must account for retained build count, retention duration, and debugging needs for older builds.

Sources: [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html), [Repository Types](https://help.sonatype.com/en/repository-types.html), [Apache Maven Deploy Plugin – Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html).

## 5. Keeping Credentials Outside `pom.xml`

### 5.1. `settings.xml` Using Matching `server.id`

Never place usernames, tokens, or passwords in `pom.xml`, because POMs are routinely committed to Git and published alongside artifacts. Use a user-specific `~/.m2/settings.xml` or a temporary settings file generated by CI from secrets; Maven supports passing this file with `-s`.

Minimal example using environment variables provided by the CI system:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_RELEASE_USER}</username>
      <password>${env.NEXUS_RELEASE_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_SNAPSHOT_USER}</username>
      <password>${env.NEXUS_SNAPSHOT_TOKEN}</password>
    </server>
  </servers>
</settings>
```

Maven supports `${env.VARIABLE_NAME}` expressions in user settings. The variables `NEXUS_RELEASE_USER`, `NEXUS_RELEASE_TOKEN`, `NEXUS_SNAPSHOT_USER`, and `NEXUS_SNAPSHOT_TOKEN` must actually be supplied by the environment; they are not built-in Nexus credentials. Tokens can be used as passwords under authentication mechanisms supported by the instance.

**ID matching rule:**

```text
pom.xml:
  distributionManagement.repository.id         = nexus-releases
  distributionManagement.snapshotRepository.id = nexus-snapshots

settings.xml:
  servers.server[id=nexus-releases]            = release credentials
  servers.server[id=nexus-snapshots]           = snapshot credentials
```

IDs do not need to match the account name or URL, but **IDs must match exactly**. If using a single credential for both targets, you can define two `<server>` entries with the two distinct IDs referencing the same secret variables, or use aliases on supported Maven versions. For clear lab comparisons and separation of privileges, the example uses two servers.

### 5.2. Separating Deploy Credentials and Mirror Credentials

If the `maven-public` Nexus group requires authentication, the client may need an **additional** server entry whose ID matches the mirror ID:

```xml
<mirrors>
  <mirror>
    <id>nexus-public</id>
    <mirrorOf>*</mirrorOf>
    <url>https://nexus.example.com/repository/maven-public/</url>
  </mirror>
</mirrors>
```

The snippet above is a **fragment** inside `<settings>`, not a standalone file. If the group disallows anonymous reads, add `<server><id>nexus-public</id>...` with appropriate read permissions. Mirrors only redirect **dependency/plugin reads**; they do not replace deploy URLs in `distributionManagement`. If `mirrorOf=*`, ensure the group provides all dependencies and Maven plugins required by the project.

### 5.3. How to Protect Secrets During CI Runs

- Store credentials in the secret/credential store of Jenkins, GitHub Actions, GitLab CI, or an equivalent system; restrict secret read access by branch/tag and environment.
- Inject secrets at job runtime (generate a short-lived `settings.xml` or use environment interpolation) and remove sensitive files when the job finishes.
- Never place tokens in `distributionManagement.url`, CLI arguments, or logs; avoid running debug modes that could expose sensitive configuration.
- Prefer separate credentials for snapshots and releases; grant release publish permissions only to jobs with appropriate review/approval gates.
- With newer Maven versions that enforce **credential repository origin** restrictions, verify server and mirror origins/hosts against current Maven documentation; do not disable this protection just to work around mismatched IDs.

Sources: [Apache Maven – Settings Reference](https://maven.apache.org/settings.html), [Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html), [Deploying over HTTP, FTP and SSH](https://maven.apache.org/guides/mini/guide-deployment-transports.html).

## 6. Hands-On Snapshot and Release Publishing

### 6.1. Before Running

On the development machine or CI agent:

1. Verify `mvn -version` and the Java version in use; ensure the project builds cleanly.
2. Check that both hosted Maven repositories exist, are Online, and use the right version policies.
3. Prepare `settings.xml` with matching server IDs and environment variables for publish accounts.
4. Confirm you are not reusing a previously published release version; choose isolated test coordinates in staging.
5. Inspect `pom.xml` or the effective POM: `groupId`, `artifactId`, `version`, `packaging`, and `distributionManagement`.
6. Ensure Maven can download dependencies/plugins to build; if restricted to internal access, ensure the mirror/group serves all required components.

Example command to inspect the effective POM (without putting credentials in the POM):

```bash
mvn -B help:effective-pom -Doutput=target/effective-pom.xml
```

`target/effective-pom.xml` lets you inspect the actual `distributionManagement` after Maven applies inheritance, plugin configuration, and profiles. For multi-module projects, inspect the effective POM of the **module to be published**. The output path requires a writable directory; some plugins create the target directory automatically, otherwise create `target` beforehand.

### 6.2. Pushing a Snapshot to Nexus

Keep the project version:

```xml
<version>1.3.0-SNAPSHOT</version>
```

Run from the project root directory:

```bash
# Build + test + publish command; CI settings supplies secrets by server.id.
mvn -B -ntp -s /path/to/ci-settings.xml clean deploy
```

With Maven Deploy Plugin properly configured, the publish destination is:

```text
https://nexus.example.com/repository/maven-snapshots/
```

Maven output usually includes `Uploading to nexus-snapshots: ...` and `BUILD SUCCESS` upon completion. Do not rely solely on `BUILD SUCCESS` while ignoring the target repository info, because other plugins or goals can be configured to skip deployment.

A snapshot typically creates JAR/POM assets with timestamped versions and build numbers, plus metadata. The goal is to verify that a consumer requesting `vn.example.platform:orders-client:1.3.0-SNAPSHOT` receives the exact build pointed to by Maven metadata.

### 6.3. Publishing a Release

In a controlled release process, update the project version to **`1.3.0`** using an appropriate version management tool (synchronizing parent/child versions in multi-module projects). Keep `distributionManagement` unchanged.

Example version snippet after updating:

```xml
<version>1.3.0</version>
```

After verifying the source commit/tag, dependencies, and tests, run again:

```bash
mvn -B -ntp -s /path/to/ci-settings.xml clean deploy
```

This time Maven selects:

```text
https://nexus.example.com/repository/maven-releases/
```

Nexus should reject any attempt to re-upload the same release GAV if the deployment policy is **Disable redeploy**. That protects release immutability—it is not a reason to grant extra `edit` privileges or enable redeploy just to "make CI pass on re-run."

If a release build fails after partially uploading some modules, inspect which artifacts already exist and review release policy before retrying. A multi-module Maven reactor does not inherently guarantee atomic transactions across the entire deploy. The release process needs a recovery path or a new version release per organizational policy.

## 7. Verifying Artifacts Were Published to the Right Place

### 7.1. Checking in Nexus Browse

Open **Browse** in Nexus and verify:

| Check | Snapshot | Release |
|---|---|---|
| Repository | `maven-snapshots` | `maven-releases` |
| Maven GAV | `vn.example.platform:orders-client:1.3.0-SNAPSHOT` | `vn.example.platform:orders-client:1.3.0` |
| Assets | JAR, POM, `maven-metadata.xml` as expected | JAR, POM, and appropriate metadata |
| Actual version | Typically includes timestamp/build number | Typically fixed version `1.3.0` |
| Evidence | Valid version/metadata, resolvable from Maven | Same JAR/POM re-downloadable, matching checksums |

Do not judge solely by seeing a JAR file. Maven consumers also need the POM to resolve transitive dependencies; snapshots need valid metadata to locate the timestamped build.

### 7.2. Directly Downloading a Release

Assuming a real release JAR exists in the hosted repository, its URL is:

```text
https://nexus.example.com/repository/maven-releases/vn/example/platform/orders-client/1.3.0/orders-client-1.3.0.jar
```

You can use `curl` to download the **exact bytes** from Nexus. In this example, secrets are supplied via the environment and the built Maven source file exists:

```bash
RELEASE_URL='https://nexus.example.com/repository/maven-releases/vn/example/platform/orders-client/1.3.0/orders-client-1.3.0.jar'

curl --fail --silent --show-error \
  --user "$NEXUS_READ_USER:$NEXUS_READ_TOKEN" \
  --output /tmp/orders-client-1.3.0-from-nexus.jar \
  --write-out 'download_http=%{http_code}\n' \
  "$RELEASE_URL"

sha256sum \
  target/orders-client-1.3.0.jar \
  /tmp/orders-client-1.3.0-from-nexus.jar
```

Both SHA-256 checksums must match if the source file is the exact artifact deployed, unmodified after packaging. If the artifact is signed or includes classifiers (sources/javadoc), verify the corresponding assets as well. Do not use this direct URL example for timestamped snapshots: let the Maven resolver handle snapshot metadata.

### 7.3. Resolving via a Fresh Maven Client

Real verification should run on a **clean Maven client or workspace** to avoid false positives from artifacts still sitting in `~/.m2/repository`. In a consumer project, declare:

```xml
<dependencies>
  <dependency>
    <groupId>vn.example.platform</groupId>
    <artifactId>orders-client</artifactId>
    <version>1.3.0</version>
  </dependency>
</dependencies>
```

With `settings.xml` routing downloads via `maven-public` and having read permission, run:

```bash
mvn -B -ntp -U -s /path/to/consumer-settings.xml dependency:resolve
```

The consumer needs matching `<repositories>` or `<mirrors>` to download the dependency. For snapshots, in addition to the group containing `maven-snapshots`, **the Maven client must enable snapshots on the corresponding repository**; many repository definitions disable snapshots by default. Thus, "snapshot visible in Browse" does not guarantee clients can download it if client resolution config blocks snapshots.

Testing with `-U` asks Maven to check for snapshot/metadata updates when needed, but does not replace ensuring the right repository, read permissions, URL, and cache policy.

## 8. Usage in Multi-Module Projects and CI/CD

### 8.1. Declaring Once in the Parent POM

Example structure:

```text
platform-parent/
├── pom.xml                 # packaging pom, distributionManagement
├── orders-client/
│   └── pom.xml             # module A
└── inventory-client/
    └── pom.xml             # module B
```

`<distributionManagement>` **can be inherited** from the parent POM. When multiple modules share the same publishing repositories, defining it in the parent avoids duplicating URLs and reduces configuration drift. Still, verify each module's effective POM and actual version: a child module can override settings or use a different version.

Example essential section in a parent POM:

```xml
<packaging>pom</packaging>
<modules>
  <module>orders-client</module>
  <module>inventory-client</module>
</modules>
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
```

The snippet above is **only a fragment** placed inside `<project>` of the parent POM; it does not replace required elements such as `modelVersion`, `groupId`, `artifactId`, and `version`. A Maven reactor may deploy both the parent POM and child modules, so the account must have permissions on the target repositories for all applicable modules.

### 8.2. Release Branching in a Pipeline

A typical CI/CD workflow:

```mermaid
flowchart TD
    SRC["Source commit"] --> BUILD["Compile, unit test, integration test"]
    BUILD --> POLICY{"Version and release conditions"}
    POLICY -->|"x.y.z-SNAPSHOT, development branch"| SNAP["Deploy snapshot<br/>Nexus maven-snapshots"]
    POLICY -->|"x.y.z, approved tag"| REL["Deploy release<br/>Nexus maven-releases"]
    POLICY -->|"not releasable"| STOP["Stop before deploy phase"]
    SNAP --> VERIFY["Verify GAV, POM, checksum, resolve"]
    REL --> VERIFY
```

Principles:

- **Automated snapshot CI:** uses `-SNAPSHOT` project versions and credentials restricted to snapshot writes.
- **Release CI:** runs only when branch/tag/approval gates pass, source version **has no** `-SNAPSHOT` suffix, and the account has release write permissions.
- **Both:** run mandatory build/tests prior to publishing, prevent secret variables from leaking into logs, and record GAV coordinates, commit, and Nexus URL in reports.
- **Separation of permissions:** checking only the branch to pick a URL is not enough; Maven still selects based on **version**. The pipeline must validate both version and policy before running `deploy`.

Illustrative shell step in a CI job already configured with Java/Maven and secrets:

```bash
# NEXUS_* variables must be securely provisioned by CI before invoking Maven.
# This settings file belongs to the job, outside the source repository.
mvn -B -ntp -s /opt/ci/secrets/maven-settings.xml clean deploy
```

The file path above is an example only. If CI does not have a settings file at that path, the command will fail; use the actual path generated/provisioned by CI. Never print the full contents of a secret-containing settings file during debugging.

### 8.3. When CI Needs to Override POM Destinations

Maven Deploy Plugin provides these parameters:

| Parameter | Meaning |
|---|---|
| `-DaltDeploymentRepository=id::url` | General alternate deployment target |
| `-DaltReleaseDeploymentRepository=id::url` | Alternate target for release builds |
| `-DaltSnapshotDeploymentRepository=id::url` | Alternate target for snapshot builds |

Example when a temporary staging snapshot target is needed:

```bash
mvn -B -ntp -s /path/to/ci-settings.xml clean deploy \
  -DaltSnapshotDeploymentRepository=nexus-staging-snapshots::https://nexus.example.com/repository/maven-staging-snapshots/
```

In this example, the **hosted repository** `maven-staging-snapshots` must exist and `settings.xml` must contain server ID `nexus-staging-snapshots` with appropriate permissions. The `id::url` syntax applies to Maven Deploy Plugin **3.x and newer**; legacy 2.x docs used `id::layout::url`. Avoid overusing overrides because they make release URLs harder to govern; the POM or parent POM should be the primary configuration source, with CI overrides reserved for well-controlled cases.

**Modern Maven note:** recent Maven versions enforce credential origin restrictions, and Maven Deploy Plugin 4.x adds further checks when overriding URLs. If you encounter origin-related warnings or refusals, consult documentation for your exact version; never forward credentials to unfamiliar hosts or disable protection mechanisms.

Sources: [Maven Deploy Plugin – deploy:deploy parameters](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html), [Maven Deploy Plugin – Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html).

## 9. Troubleshooting by Symptom

### 9.1. Common Error Matrix

| Symptom in Maven/Nexus | Likely Cause | What to Check |
|---|---|---|
| `Deployment failed: repository element was not specified` or `repository is missing` | Missing `distributionManagement.repository` and no override target | Inspect effective POM/parent POM and Deploy Plugin |
| `401 Unauthorized` | Wrong/missing credentials or `server.id` mismatch | Compare POM ID with `settings.xml`, token, and realm |
| `403 Forbidden` | User authenticates but lacks required add/edit privileges | Check role on the target hosted repo; do not grant admin |
| `404 Not Found` | Wrong hostname/context path/repository name, deleted/offline repo | Check current URL and Nexus/reverse proxy routing |
| `400 Bad Request` / version policy error | `-SNAPSHOT` sent to Release repo or vice versa | Inspect Maven version and both URLs in `distributionManagement` |
| `400/409` when redeploying a release | Disable redeploy policy or coordinates already exist | Identify published version; use a new release process |
| `405 Method Not Allowed` | Target is a proxy/group or reverse proxy blocks HTTP PUT | Publish to maven2 hosted; check gateway |
| `PKIX path building failed` | Java/Maven does not trust Nexus certificate | Install proper CA/truststore, check TLS; do not disable verification |
| `No plugin found` / cannot resolve dependencies | Mirror/group lacks plugin or network blocked | Check `maven-public`, `mirrorOf`, and read permissions |
| Snapshot not found despite successful deploy | Consumer has snapshots disabled, metadata cache, wrong group | Check snapshot download policy and group membership; try `-U` |
| Deploy used release repo instead of snapshot | Actual version lacks `-SNAPSHOT` | Check effective project version and version-bumping scripts |
| Release missing despite `BUILD SUCCESS` | Deploy goal skipped, `-Dskip...`, or wrong server/URL | Check `Uploading to ...` log, goals, and Nexus Browse |
| Multi-module only shows partial modules | Module build/deploy failed, skipped, custom config, permissions, policy | Check reactor summary and effective POM per module |

### 9.2. Step-by-Step Investigation Procedure

1. **Check the actual version:** confirm snapshot vs. release, even if CI modified the version.
2. **Check the endpoint:** locate `Uploading to ...` in logs; confirm the hosted Maven URL format is valid.
3. **Check credential ID:** match the ID in `distributionManagement` or `alt*DeploymentRepository` against the ID in the settings file Maven is actually using.
4. **Check Nexus permissions and policies:** the account needs publish privileges, the hosted Version Policy must accept the version, and Deployment Policy must permit writes.
5. **Check network/TLS:** DNS, reverse proxy, truststore, firewall, and HTTP logs if requests never reach Nexus.
6. **Verify the artifact:** Browse, POM/metadata, and re-download checksums. For snapshots, verify client update/metadata behavior.

HTTP status codes can be altered by proxy layers, so the status seen in Maven is only a starting point. Save logs by request timestamp and repository/path; **never attach Authorization headers, tokens, or passwords** to tickets.

## 10. Three Practical Scenarios

### Scenario A: Snapshot Version Deployed to Release Repo

**Situation:** POM has `<version>2.0.0-SNAPSHOT</version>`; `distributionManagement` declares only `<repository>` pointing to `maven-releases`.

**Problem:** Maven has no dedicated snapshot target, so it falls back to the release URL, where Nexus Version Policy rejects snapshots.

**Fix:** add `<snapshotRepository>` pointing to `maven-snapshots`; supply credentials matching its ID and retry `mvn deploy` with the snapshot version. Do not switch `maven-releases` to Mixed just to avoid editing the POM when the organization intentionally separates the two artifact types.

### Scenario B: Release Upload Succeeds First Time, Fails on Second Run

**Situation:** pipeline for tag `v2.0.0` already published `2.0.0`; re-running `mvn deploy` returns `400/409` due to a no-redeploy policy.

**Resolution:** verify the artifact and checksums already exist and check whether the pipeline ran twice. For immutable releases, do not casually enable redeploy. If the artifact truly needs fixing, publish a **new version** through the organizational release process, or handle rollback/withdrawal through an authorized administrative procedure.

### Scenario C: Dependency Download Works, Publishing Fails

**Situation:** `mvn package` succeeds via mirror `nexus-public`; `mvn deploy` fails with `401` on `nexus-snapshots`.

**Likely cause:** mirror ID and deploy server ID are different. `settings.xml` contains credentials for `nexus-public` but lacks `nexus-snapshots`, or the snapshot secret was not provisioned by CI.

**Fix:** add or correct the corresponding server entry ID, and verify secrets in the right environment alongside publish roles. Keep the mirror for reading; avoid changing `mirrorOf` to "redirect" the deploy flow.

## 11. Checklist Before Moving to CI/CD

### POM and Version

- [ ] `groupId`, `artifactId`, `version`, and `packaging` are accurate and consistent across parent/modules.
- [ ] `distributionManagement.repository` points to **maven2 hosted Release**.
- [ ] `distributionManagement.snapshotRepository` points to **maven2 hosted Snapshot**.
- [ ] Repository IDs are clear and match `settings.xml` exactly.
- [ ] Project version matches branch/workflow: snapshots include `-SNAPSHOT`, releases do not.

### Nexus and Permissions

- [ ] Both repositories actually exist, are Online, and have matching Maven Version Policy and Deployment Policy.
- [ ] CI snapshot/release jobs have appropriate credentials with least-privilege scopes.
- [ ] Blob store has capacity, healthy status, and no maintenance tasks interfering with writes.
- [ ] HTTPS, DNS, reverse proxy, and CA/truststore have been verified.
- [ ] Download mirrors/groups are not confused with publish destinations.

### Testing and Acceptance

- [ ] Snapshot build/test/deploy succeeds and artifacts appear in `maven-snapshots`.
- [ ] Release build/test/deploy succeeds into `maven-releases` using an unused GAV.
- [ ] Maven logs show the expected target repository and completion status.
- [ ] POM/JAR/metadata can be re-downloaded; checksums/digests (if applicable) match the build output.
- [ ] Consumer in a clean workspace resolves the release; snapshot consumer has snapshot policy enabled and resolves the snapshot.
- [ ] CI logs and reports contain no secrets; release permissions are restricted to authorized jobs.

## 12. Knowledge Check Questions

**Question 1.** Why should you not use the `maven-public` (group) URL in `distributionManagement.repository`?

**Hint:** A group is an aggregated read endpoint. The standard publish destination is a hosted repository with dedicated version/deployment policies.

**Question 2.** A POM has `<version>4.0.0-SNAPSHOT</version>` and declares only `<repository>`. Will Maven always fail immediately because `snapshotRepository` is missing?

**Hint:** Not necessarily; Deploy Plugin can fall back to `repository` for snapshots. Failures usually surface on Nexus if the target only accepts releases. Therefore, declare both explicitly when repositories are separated.

**Question 3.** `distributionManagement.snapshotRepository.id` is `team-snapshot`, while settings only has `server.id = nexus-snapshots`. What error typically occurs?

**Hint:** Maven cannot find credentials for ID `team-snapshot`, so the server may return 401/403 even though the URL is right.

**Question 4.** CI is running on branch `main`, yet the Maven project version is still `5.0.0-SNAPSHOT`. Which target does deploy choose?

**Hint:** The snapshot repository, because Maven's version determines classification. The branch is only a signal for CI policy.

**Question 5.** Why is a single direct JAR download not sufficient to prove Maven consumers will work?

**Hint:** Maven also reads the POM, metadata, and transitive dependencies; snapshots require updated metadata to locate the timestamped build.

### Key Takeaways

- `distributionManagement.repository` is the **release** target; `snapshotRepository` is the **snapshot** target.
- Maven decides based on **project version**, specifically the `-SNAPSHOT` suffix.
- `settings.xml` stores authentication credentials; `server.id` must match the **distributionManagement repository ID**.
- Mirrors/groups serve **downloads**; hosted release/snapshot repositories serve **publishing**.
- Nexus policies independently check **accepted versions** and **redeploy permissions/ability**; a valid POM still fails if server policy rejects it.
- CI should publish snapshots frequently, publish releases through a gated workflow, and verify via POM/metadata/checksums.

### References

1. [Apache Maven – Deploy Plugin Usage](https://maven.apache.org/plugins/maven-deploy-plugin/usage.html).
2. [Apache Maven – Deploy Plugin Parameters](https://maven.apache.org/plugins/maven-deploy-plugin/deploy-mojo.html).
3. [Apache Maven – Settings Reference](https://maven.apache.org/settings.html).
4. [Apache Maven – Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html).
5. [Apache Maven – Security and Deployment Settings](https://maven.apache.org/guides/mini/guide-deployment-security-settings.html).
6. [Sonatype – Maven Repositories](https://help.sonatype.com/en/maven-repositories.html).
7. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html).
