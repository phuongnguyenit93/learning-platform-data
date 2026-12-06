# Creating a Group as a Shared Dependency Download Endpoint in Sonatype Nexus Repository

## Lesson Objectives

In a DevOps environment with multiple Java projects, Maven builds routinely consume **internal** libraries, **external** libraries, and occasionally active **SNAPSHOT** builds at the same time. If every project configures a long list of repository URLs individually, managing dependency sources, access permissions, caching, and infrastructure changes quickly drifts out of sync.

This lesson in the **Maven Repositories** chapter guides you through creating a **Maven group repository** in **Sonatype Nexus Repository** as a shared dependency read endpoint—covering hosted/proxy/group structure, `settings.xml` configuration, CI/CD testing, and troubleshooting.

After this lesson, you will be able to:

1. Explain why a Maven group standardizes the dependency and Maven plugin download endpoint across multiple pipelines.
2. Design a repository layout combining **release**, **snapshot**, **Maven Central proxy**, and **group** repositories suited for development/production environments.
3. Create a Maven group through the Nexus UI, select members, and verify resolution order.
4. Point Maven clients to the group endpoint via `settings.xml` without breaking artifact publishing paths.
5. Distinguish issues caused by Maven mirrors, snapshot policies, local caches, proxy/upstream, permissions, or member repositories.
6. Write test scenarios verifying Maven dependency downloads from a shared endpoint, including upstream outages or overlapping coordinates.

> **Version scope:** Examples illustrate the **Maven 2 repository** model in Nexus Repository 3. Screen names, repository attributes, cache operations, and authentication mechanisms may vary by version/edition. Check the UI or documentation of your running version before applying in production.

## 1. The Problem: Multiple Maven Sources, One Read Endpoint

Suppose a company builds three Java applications:

- Application A uses the JAR `vn.example.platform:common-utils:2.3.0` published by the platform team.
- Application B requires `org.apache.commons:commons-lang3:3.14.0` from Maven Central.
- Application C in the dev environment uses `vn.example.platform:common-utils:2.4.0-SNAPSHOT`.

If each hosted/proxy URL is configured separately in every `pom.xml`, changing the Nexus hostname or restricting direct Internet access later requires editing dozens of projects. Lacking a unified endpoint also makes it difficult to confirm where builds are actually resolving dependencies from.

**Solution:** create a read group repository such as `maven-public` containing the Maven hosted release repository and Maven proxy; create an additional `maven-dev` group when development builds need to resolve hosted snapshots.

```mermaid
flowchart LR
    D["Maven developer/CI production"]
    T["Maven development build"]
    P["Group: maven-public"]
    G["Group: maven-dev"]
    HR["Hosted: maven-releases"]
    HS["Hosted: maven-snapshots"]
    PX["Proxy: maven-central-proxy"]
    UP["Maven Central"]

    D -->|"resolve dependencies / plugins"| P
    T -->|"resolve including snapshots"| G
    P --> HR
    P --> PX
    G --> HS
    G --> HR
    G --> PX
    PX -->|"cache miss / refresh per policy"| UP
```

A build only needs to know the **read group URL**; Nexus locates content across the appropriate members. Binary payloads remain in the hosted repository or proxy cache, while metadata/components/assets are managed by Nexus under the Maven format. A group does not maintain a separate duplicate copy of every JAR across its members.

### 1.1. Hosted, proxy, and group have distinct roles

| Repository type | Role | Examples in this lesson | What do clients normally do? |
| --- | --- | --- | --- |
| **Hosted** | Stores JARs/POMs published by the organization | `maven-releases`, `maven-snapshots` | CI **deploys** artifacts to hosted; other builds **download** |
| **Proxy** | Accesses/caches external repositories | `maven-central-proxy` | Maven reads dependencies via Nexus; proxy fetches from upstream when needed |
| **Group** | Aggregates the **read** path across multiple member Maven repositories | `maven-public`, `maven-dev` | Maven uses **one URL** to resolve dependencies and plugins |

A standard configuration is **publish to hosted, read via group**. Using a group as the `mvn deploy` endpoint is not a recommended default; if writing through a group is supported in a specific version, verify the conditions and target write member rather than inferring it from read capability.

### 1.2. Benefits and limitations

Common benefits:

- Reduces URLs that must be configured in `settings.xml` and CI.
- Simplifies swapping upstreams without modifying every `pom.xml`.
- Standardizes where builds pull Maven libraries and plugins.
- Leverages the proxy cache to cut down repeated downloads from Maven Central.
- Supports building read groups aligned with development/production policies.
- Centralizes access control, networking, monitoring, and artifact protection rules on a shared service.

Limitations to keep in mind:

- A group **does not guarantee** dependencies are trustworthy and does not replace vulnerability scanning tools.
- A group does not automatically pin dependency versions or prevent a release from being overwritten.
- A proxy does not mirror all of Maven Central; uncached artifacts may still require Internet access.
- When members hold the same coordinate/path with differing bytes, verify resolution order and checksums to avoid pulling the wrong file.
- If Nexus or the group goes down, all builds sharing that endpoint can be affected together.

## 2. Designing Before Creating Repositories

For an organization using both releases and snapshots, a recommended layout:

| Repository name | Maven 2 type | Version policy | Purpose |
| --- | --- | --- | --- |
| `maven-releases` | hosted | **Release** | Publish target for stable enterprise releases |
| `maven-snapshots` | hosted | **Snapshot** | Publish target for active development builds |
| `maven-central-proxy` | proxy | **Release** or matching upstream config | Fetches/caches approved public dependencies |
| `maven-public` | group | Read releases | Group for official CI builds: releases + proxy |
| `maven-dev` | group | **Mixed** when both snapshots and releases are needed | Dev group: snapshots + releases + proxy |

Names are examples and can follow internal conventions. Your Nexus version determines the exact available **Version policy** (Release/Snapshot/Mixed), **Layout policy**, and **Deployment policy** options. For release-only read groups, avoid adding snapshot sources to prevent accidental dependence on unstable builds.

### 2.1. Principle of separating read and write flows

```mermaid
flowchart TB
    APP["Application build CI"]
    REL["Internal JAR/POM release job"]
    SNAP["SNAPSHOT publish job"]
    GROUP["Shared Maven group (read)"]
    HOSTR["Hosted releases"]
    HOSTS["Hosted snapshots"]
    PROXY["Maven Central proxy"]

    APP -->|"Maven dependency/plugin resolution"| GROUP
    GROUP --> HOSTR
    GROUP --> HOSTS
    GROUP --> PROXY
    REL -->|"mvn deploy release"| HOSTR
    SNAP -->|"mvn deploy snapshot"| HOSTS
```

In the diagram, `GROUP` can represent `maven-public` or `maven-dev`; `maven-public` **does not** contain snapshots. The diagram shows logical roles only.

### 2.2. Avoiding name and version collisions

A Maven artifact is primarily identified by:

```text
groupId:artifactId:version[:packaging[:classifier]]
```

Examples:

```text
vn.example.platform:common-utils:2.3.0
org.apache.commons:commons-lang3:3.14.0
```

When members share the same `groupId/artifactId/version` path with differing contents, the group can serve an unintended source depending on resolution behavior, member order, caching, and Nexus version. Therefore:

- Use an internal `groupId` controlled by the organization, avoiding accidental collisions with public namespaces.
- Enforce rules preventing arbitrary replacement of published releases; distinguish SNAPSHOTs.
- Pin dependency versions for reproducibility, enforce BOM/lock strategies, and record checksums.
- Test potentially overlapping artifacts before changing group ordering.
- Assess **dependency confusion** risks when combining hosted and public proxy repos; a group does not verify package trustworthiness on its own.

## 3. Prerequisites Before Configuration

The practice environment requires:

1. A running Nexus Repository instance with repository administration privileges.
2. A local HTTP endpoint for lab use or HTTPS with valid DNS/certificates for shared environments.
3. Network access to Maven Central or another upstream per organizational policy, if testing proxy caching.
4. A compatible Maven client installed; verify with `mvn -version`.
5. A sample Maven project with a `pom.xml` and a public release dependency to test downloading.
6. At least two accounts or roles: a dependency **reader** and a **CI publisher** for hosted repos if publishing is tested.

Examples in this lesson use:

```text
Nexus HTTPS: https://nexus.example.internal

Hosted release URL:
https://nexus.example.internal/repository/maven-releases/

Hosted snapshot URL:
https://nexus.example.internal/repository/maven-snapshots/

Proxy Maven Central URL:
https://nexus.example.internal/repository/maven-central-proxy/

Release read group URL:
https://nexus.example.internal/repository/maven-public/

Development read group URL:
https://nexus.example.internal/repository/maven-dev/
```

These hostnames are illustrative. Replace them with the actual endpoints exposed by your Nexus instance; do not assume this DNS name exists.

### 3.1. Notes on lab vs. production environments

Labs may use localhost and disposable artifacts; production requires TLS, runner-trusted certificates, metadata/blob backups, adequate storage, least-privilege access control, logging, and monitoring. Never use admin tokens for daily builds. A group URL working on a laptop does not prove CI runners in another subnet have valid DNS, TLS, and routing.

## 4. Step 1 — Create Maven Hosted Repositories for Releases and Snapshots

In Nexus Repository 3, open the **Repositories** administration area and choose to create a **Maven 2 (hosted)** repository. Exact menu labels depend on your version.

### 4.1. Hosted release

Configure fields matching:

| Attribute | Illustrative value | Meaning |
| --- | --- | --- |
| Name | `maven-releases` | Upload target for internal releases |
| Maven version policy | Release | Rejects snapshot versions |
| Layout policy | Strict, if aligned with org rules | Catches paths violating standard Maven layout |
| Deployment policy | Disable redeploy, when appropriate | Prevents overwriting published releases |
| Blob store | Selected supported backend | Stores JAR/POM contents |
| Cleanup policy | Per approved release retention | Prevents deleting versions still needed for rollback |

**Disable redeploy** helps enforce release immutability. Verify exact conditions and field labels in your running Nexus version; do not treat this setting as the sole integrity control. CI permissions must still be scoped per repository.

### 4.2. Hosted snapshot

Create `maven-snapshots` as **Maven 2 (hosted)** with Version policy set to **Snapshot**. Snapshots are typically updated on each build using Maven snapshot metadata/timestamps. Deployment and retention policies should differ from releases:

- Development build jobs publish snapshots using scoped permissions.
- Production groups do not include hosted snapshots.
- Retain snapshots long enough for debugging and testing while cleaning up to avoid unbounded growth.
- Never use snapshots as production release identifiers requiring exact long-term redeployment.

**Important distinction:** a dependency whose version ends in `-SNAPSHOT` is not automatically downloaded by Maven just because the group contains a snapshot repo. It also depends on the Maven client's repository configuration and snapshot policies; Section 8 shows how to verify this.

## 5. Step 2 — Create a Proxy to Maven Central

Select **Maven 2 (proxy)** from the repository type list.

| Attribute | Example value |
| --- | --- |
| Name | `maven-central-proxy` |
| Remote storage | `https://repo.maven.apache.org/maven2/` |
| Version policy | Release or matching upstream config |
| Blob store | Valid blob store with planned capacity |
| Cache/metadata age | Per version and freshness expectations |
| HTTP/HTTPS connectivity | Aligned with DNS, outbound proxy, firewall, and org certificates |

**How proxy works:** when Maven requests `org.apache.commons:commons-lang3:3.14.0`, Nexus checks cached content and metadata. If absent or stale, the proxy requests upstream, serves the client, and caches per policy.

Common misconceptions to avoid:

- Creating a proxy does not pre-download Maven Central into Nexus.
- A cached JAR does not guarantee metadata for every version is up to date.
- When upstream fails, uncached artifacts cannot be downloaded.
- Negative caching/unexpired metadata can delay visibility of newly published upstream artifacts; adjust TTLs only with justification and verification.
- Never downgrade proxy URLs to HTTP or disable TLS verification to bypass connection errors.
- Review terms of use and approved dependency source policies for your organization.

**Quick check:** use the proxy URL to request a known public JAR (from an authorized network). Then repeat through the group in the next section. If the proxy URL works while the group fails, inspect membership, permissions, and formats.

## 6. Step 3 — Create a Maven Group as the Shared Read Endpoint

This is the core step of the lesson.

### 6.1. Creating the group for release builds

In the Nexus administration UI:

1. Open **Repositories** and click **Create repository**.
2. Select **Maven 2 (group)**.
3. Name it `maven-public`.
4. Choose a **Maven version policy** suitable for release flows and other attributes per your Nexus version.
5. In **Member repositories**, add `maven-releases` and `maven-central-proxy` (in the approved order).
6. Save the configuration and note the group URL displayed by Nexus.
7. Using a read account, test downloading **an internal library** and **a public library** through that group URL.

Example URL:

```text
https://nexus.example.internal/repository/maven-public/
```

The group resolves requests across members without storing duplicate copies of every JAR. If you remove `maven-releases` from members, artifacts residing only in that hosted repo become unreachable through the group even though the hosted blobs remain intact.

### 6.2. Creating a group for development needing snapshots

Repeat for group `maven-dev`, adding members:

```text
maven-snapshots       (hosted)
maven-releases        (hosted)
maven-central-proxy   (proxy)
```

Select a Version policy appropriate for reading both releases and snapshots (typically **Mixed** if offered by your Nexus version). Order members according to real needs and test for path/version collisions.

**Checkpoint:** never add `maven-snapshots` to `maven-public` just because a production project is failing on a snapshot dependency. If production needs that code, cut a proper tested release or fix the packaging workflow rather than silently widening the group.

### 6.3. Group membership can alter build outcomes

If two members share:

```text
com/example/shared/1.0.0/shared-1.0.0.jar
```

with different checksums, requests through the group lack context to know which copy is "right." Member ordering and format-specific resolution/caching rules must be audited. For Maven metadata (especially version/snapshot listings), merging behavior can be more complex than serving a single static file.

Never reorder group members in production without running dependency and checksum regression tests. For internal vs. public packages, avoid coordinate collisions by design.

## 7. Step 4 — Configure Maven `settings.xml` to Point to the Group

A Maven project already inherits default repositories (Central) from the Maven Super POM. To centralize resolution across many projects, configure a **mirror** in developer/CI `settings.xml`.

### 7.1. Mirror example for release builds

Create a `settings.xml` for release pipelines or configure `~/.m2/settings.xml` on a test machine. Minimal contents:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Explanation:

- **`id`** is the mirror identifier. If the mirror requires authentication, the matching `<server>` in settings must have the **exact same `id`**.
- **`mirrorOf=external:*`** routes applicable external repositories—typically including Central and remote plugin repositories—to the Nexus group. Do not blindly apply the same rule to file/localhost repositories or special exceptions without checking.
- **`url`** points to the **read group**; CI builds and developers share one consistent endpoint.
- This file does not define where releases are deployed. Publishing uses separate configuration.

**Understand precisely:** a mirror only **rewrites the URL Maven chooses for an already known repository**. It does not declare snapshot repositories, enable SNAPSHOT resolution, or cover non-Maven tools (such as Gradle, which uses its own repository config).

If you want to mirror every repository known to Maven, `mirrorOf=*` has broader scope. Consider special repositories and trust policies before switching; `external:*` is usually a safer starting point for consolidating external sources.

### 7.2. When the group requires authentication

Maven stores credentials in a `<server>` entry whose `id` matches the **mirror ID**. Environment variables supplied by CI at runtime can be used:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <servers>
    <server>
      <id>nexus-maven-public</id>
      <username>${env.NEXUS_READ_USERNAME}</username>
      <password>${env.NEXUS_READ_TOKEN}</password>
    </server>
  </servers>

  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

`NEXUS_READ_USERNAME` and `NEXUS_READ_TOKEN` are illustrative variable names. CI must populate secrets before running Maven; never commit real values to Git and avoid dumping `settings.xml` or CI environment variables to logs. If using Maven password encryption or pipeline secret injection, follow your organization's supported standard. Specific token/realm behavior should be verified against your Nexus authentication setup.

**Common mistake:** setting `<server><id>maven-releases</id></server>` while the mirror has `id=nexus-maven-public`. Maven will not match that credential to the mirror URL merely because both sit on the same server.

### 7.3. Where is Maven `settings.xml` applied?

Maven supports global and user settings. In CI, pass an explicit file:

```bash
mvn --settings ci-settings.xml --batch-mode verify
```

This is an illustrative command requiring a real project `pom.xml` and settings file. Using a CI-managed settings file keeps runners consistent rather than depending on `~/.m2/settings.xml` baked into runner images or hosts.

When Maven runs inside a container, ensure the settings file and credentials are mounted/injected into the **container executing Maven**, not left only on the host or Nexus server.

## 8. Step 5 — Handling Snapshots Correctly

Maven **does not look solely at the group name** to decide whether to fetch snapshots. Maven also relies on repository declarations, `<snapshots><enabled>...` policies, and metadata.

### 8.1. Why does a build still report missing snapshots after adding the snapshot member?

A project declares:

```xml
<dependency>
  <groupId>vn.example.platform</groupId>
  <artifactId>common-utils</artifactId>
  <version>2.4.0-SNAPSHOT</version>
</dependency>
```

Nexus `maven-dev` includes `maven-snapshots`, yet the Maven client only knows about default Central, which has snapshots disabled. Mirroring Central to the group **does not turn on snapshot policy** on the underlying repository definition. The build may still skip requesting snapshots.

A dedicated Maven development profile can declare repositories with snapshots enabled:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <profiles>
    <profile>
      <id>nexus-dev</id>
      <repositories>
        <repository>
          <id>nexus-dev-dependencies</id>
          <url>https://nexus.example.internal/repository/maven-dev/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots>
            <enabled>true</enabled>
            <updatePolicy>always</updatePolicy>
          </snapshots>
        </repository>
      </repositories>
      <pluginRepositories>
        <pluginRepository>
          <id>nexus-dev-plugins</id>
          <url>https://nexus.example.internal/repository/maven-dev/</url>
          <releases><enabled>true</enabled></releases>
          <snapshots><enabled>true</enabled></snapshots>
        </pluginRepository>
      </pluginRepositories>
    </profile>
  </profiles>
  <activeProfiles>
    <activeProfile>nexus-dev</activeProfile>
  </activeProfiles>
</settings>
```

This is an **independent development configuration**, not a block to paste verbatim into a settings file whose production mirror points to `maven-public`. If you declare a snapshot repository while also keeping an `external:*` mirror pointing to a **snapshot-free** group, the mirror can redirect snapshot requests to the production group and fail the build.

Consistent approach: for dev pipelines, use a settings profile **with snapshots enabled and the right group endpoint**; if using a mirror, that mirror must point to the dev group. For production pipelines, maintain a release-only policy and keep snapshot profiles inactive.

**Use `updatePolicy=always` carefully:** this option illustrates checking for fresh snapshots; frequent metadata checks increase traffic and upstream reliance. Pick an update policy suited to your project lifecycle.

### 8.2. Snapshots have metadata and timestamps

A version such as `2.4.0-SNAPSHOT` can be published as timestamped artifacts and version metadata. Maven clients need the POM, JAR, and matching `maven-metadata.xml`. When a snapshot fails to resolve:

1. Confirm the artifact was published to the **snapshot hosted** repo, not merely sitting in a CI workspace.
2. Confirm the dev group includes the snapshot hosted repo.
3. Verify Maven repository snapshot resolution is enabled.
4. Check metadata, local Maven cache, and permissions.
5. Only use `-U` to ask Maven to check updates per Maven rules; do not treat it as a cure-all for Nexus errors.

### 8.3. Do not pull snapshots into production lightly

Release pipelines need traceable, reproducible dependencies. If production reads mutable snapshots over time, dependency bytes can change across builds even when the source commit stays identical. Maintain a release versioning workflow, run tests, and retain artifacts long enough for rollbacks.

## 9. Step 6 — Configuring a Separate Publish Path for CI Releases

A common point of confusion is **Maven group for downloads** versus **Maven hosted for publishing**. When releasing internal libraries, `mvn deploy` uses the target defined in `distributionManagement` (or equivalent plugin configuration).

Example in a library project's `pom.xml`:

```xml
<distributionManagement>
  <repository>
    <id>nexus-maven-releases</id>
    <url>https://nexus.example.internal/repository/maven-releases/</url>
  </repository>
  <snapshotRepository>
    <id>nexus-maven-snapshots</id>
    <url>https://nexus.example.internal/repository/maven-snapshots/</url>
  </snapshotRepository>
</distributionManagement>
```

Maven selects `repository` for release versions and `snapshotRepository` for SNAPSHOT versions per Maven rules. These elements belong inside `<project>` in the POM; the snippet above is not a complete POM.

Publish credentials are declared in settings using **server IDs matching `distributionManagement.repository.id`**, for example:

```xml
<servers>
  <server>
    <id>nexus-maven-releases</id>
    <username>${env.NEXUS_PUBLISH_USERNAME}</username>
    <password>${env.NEXUS_PUBLISH_TOKEN}</password>
  </server>
  <server>
    <id>nexus-maven-snapshots</id>
    <username>${env.NEXUS_SNAPSHOT_USERNAME}</username>
    <password>${env.NEXUS_SNAPSHOT_TOKEN}</password>
  </server>
</servers>
```

This snippet is part of an actual `settings.xml` and must be merged into your existing settings file. Never grant Nexus admin privileges to publishers; restrict publishing to the target hosted repository and separate publish credentials from read-only accounts.

### 9.1. Verifying a successful publish

After running the publish pipeline:

- Use UI/API/supported GET endpoints to confirm the new version exists in the hosted repo.
- Using a **read-only** account, download from the corresponding **group** on another machine/runner.
- Compare `sha256` (or a supported checksum) against the artifact built by CI to confirm identical bytes.
- Record the traceability chain `commit → CI run → Maven coordinates → artifact checksum → deployment`.

Using the local file in the publisher's `target/` directory as proof of download success is a weak test; it fails to verify permissions, group membership, or blob retrieval from a consuming runner.

## 10. Step 7 — Testing the Group Endpoint from a Maven Client

Each group should be tested with representative packages from both **hosted** and **proxy** members. You can start with HTTP requests and then run a real Maven client to verify full dependency resolution.

### 10.1. Verifying a public dependency read URL

Test command using a known public artifact:

```bash
curl --fail --location \
  --output commons-lang3-3.14.0.jar \
  "https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.jar"
```

Next, compute the checksum:

```bash
sha256sum commons-lang3-3.14.0.jar
```

`curl` only confirms a single asset downloads through the group; it **does not prove Maven resolved all POMs, transitive dependencies, and plugin metadata**. If the endpoint requires auth, inject credentials securely rather than passing tokens directly on command lines captured by shell history and logs.

### 10.2. Using Maven with a separate local repository for testing

Select `ci-settings.xml` from Section 7 and an isolated test cache directory:

```bash
mvn --batch-mode --update-snapshots \
  --settings ci-settings.xml \
  -Dmaven.repo.local=./.m2-group-smoke \
  org.apache.maven.plugins:maven-dependency-plugin:3.6.1:get \
  -Dartifact=org.apache.commons:commons-lang3:3.14.0 \
  -Dtransitive=false
```

Plugin and dependency versions are illustrative test targets and should be pinned for clear comparison. The command uses Bash syntax; on PowerShell, put it on one line or use PowerShell's line continuation character.

Verify:

1. Maven actually downloads the plugin and JAR via the group mirror rather than silently using a stale cache.
2. When uncached on the proxy, Nexus contacts upstream per config and caches the content appropriately.
3. Re-run the command and observe request counts/latency to evaluate proxy or local Maven caching.
4. Download an **internal** artifact present only in `maven-releases` to verify the hosted member.
5. For `maven-dev`, test a published snapshot and verify its version/timestamp.

**Important:** re-running without clearing the local Maven cache may let Maven serve from `.m2` on the runner without touching Nexus. To measure proxy caching, use an isolated Maven cache directory or inspect live requests in Nexus—never clear production caches just to measure.

### 10.3. Building a real project

The final verification should run a project with pinned dependencies:

```bash
mvn --batch-mode --settings ci-settings.xml \
  -Dmaven.repo.local=./.m2-project-test \
  clean verify
```

`clean verify` assumes a project with valid POM and plugins; this is a sample command, and not every project runs identical tests. Inspect logs to confirm Maven uses the Nexus mirror while verifying no secrets leak in pipeline logs.

Do not treat a passing `curl` against the group as sufficient sign-off for Maven integration; Maven also downloads POMs, plugins, metadata, and transitive dependencies.

## 11. Access Control for Groups and Hosted Repositories

A shared group URL still requires controlling who can access what.

| Principal | Where accessed | Permissions to verify |
| --- | --- | --- |
| Developer | `maven-public` or `maven-dev` | Read approved dependencies |
| CI build | Environment-specific group | Read-only; no upload/delete rights |
| CI release publisher | `maven-releases` | Publish to the release repository only, no admin rights |
| CI snapshot publisher | `maven-snapshots` | Publish snapshots within scoped repository |
| Deployment process | Approved group or hosted repo | Read releases by version and checksum |
| Nexus admin | Repository/role/policy administration | Controlled, audited change privileges |

In Nexus, how privileges are evaluated when accessing a **group** versus a **direct member** can depend on version, role definitions, content selectors, and endpoints. Therefore:

- Test **GET on the group URL** with a read account.
- Test **GET on the hosted URL** with the same account if policies require separation.
- Test **PUT/publish** with the read-only account to confirm rejection.
- Test publishing to hosted with the CI publisher credentials.
- Confirm the publisher account cannot modify group members, add users, alter roles, or delete blobs outside scope.

Do not assume a group name implies security. TLS, dedicated service accounts, and secret rotation remain configuration and operational responsibilities.

## 12. Member Order, Caching, and Reproducibility

### 12.1. A group can return different contents when membership changes

Suppose the same Maven coordinate `com.example:utils:1.0.0` exists in both hosted and proxy with two JARs having different checksums. Reordering or changing members can change which artifact clients receive.

When applying changes:

1. Record the current member list, order, and prior configuration.
2. Inventory packages/versions at risk of collision.
3. Test in staging with a Maven client, checking checksums and metadata.
4. Compare the **dependency tree**, versions, and actual bytes—not just HTTP 200.
5. Apply changes during a maintenance window if needed and monitor CI failures.
6. Keep a rollback configuration ready, noting that local/proxy caches may take time to refresh.

### 12.2. Maven local cache and proxy cache are separate layers

```mermaid
flowchart LR
    MV["Maven client"]
    LOC["Maven local repository (~/.m2/repository)"]
    GR["Nexus Maven group"]
    PX["Nexus proxy cache"]
    UP["Maven Central"]
    MV -->|"check artifacts first"| LOC
    MV -->|"if download/metadata check needed"| GR
    GR --> PX
    PX -->|"cache miss/refresh"| UP
```

Actual behavior depends on `updatePolicy`, cache state, and Maven coordinates. Therefore:

- Maven finding a JAR in local cache may send zero requests to Nexus.
- Nexus proxy cache may hold the JAR while metadata awaits refresh per policy.
- A Nexus group does not eliminate the need to manage CI runner caches.
- `mvn -U` prompts Maven to check updates per Maven rules, yet does not prove upstream or permissions are fixed.
- Maven also caches failed downloads via `.lastUpdated` or repository metadata; inspect exact logs and test with an isolated cache when diagnosing.

### 12.3. A group supports—but does not guarantee—reproducible builds

Ensuring the same commit produces the same artifact requires controlling:

- Dependency and plugin versions, avoiding unnecessary version ranges or indeterminism.
- BOM/parent POMs, JDK toolchain, profile configuration, and repository settings.
- Immutable release versions; deliberate snapshot usage locked down prior to redeployments.
- Checksums or artifact provenance at release time.
- Build pipeline definitions and versioned dependency state.

Using a group centralizes sources, but does not replace the controls above.

## 13. Operational Observability and Acceptance Criteria

Once a group enters service, monitor:

| Metric / check | Purpose |
| --- | --- |
| Success rate and HTTP `4xx/5xx` by endpoint | Detect permission, path/name, backend, or upstream errors |
| p50/p95 Maven dependency download latency | Measure performance from representative runners |
| Plugin and POM resolution time | Catch issues missed when testing only JAR downloads |
| Upstream fetches / proxy cache hit behavior | Track reliance on Maven Central and cache effectiveness |
| Proxy blob and hosted storage growth | Forecast capacity, retention, and cleanup needs |
| Name/path or version collisions | Prevent pulling unintended artifacts across members |
| TLS/certificate, DNS, reverse proxy errors | Ensure runners can reliably reach the shared endpoint |
| Restore drill verification | Confirm recovery of hosted releases and metadata |
| Negative permission test results | Prevent readers or publishers from gaining excess access |

**Example acceptance criterion:** "From a production CI runner, running `mvn verify` with settings pointing to `maven-public` downloads a pinned hosted dependency and a pinned public dependency with matching baseline checksums; read-only jobs cannot publish; and the group does not serve prohibited snapshots."

Such a criterion yields concrete technical evidence beyond simply seeing the group listed in the UI.

## 14. Troubleshooting Common Issues

| Symptom | Causes to inspect | Appropriate check |
| --- | --- | --- |
| Maven still hits Central directly | Settings file not picked up, `mirrorOf` mismatch, running inside another container | Check `--settings`, effective settings, repository URL logs, and network path |
| `401 Unauthorized` / `403 Forbidden` | Wrong credentials, `server.id` doesn't match mirror id, insufficient role/privilege | Verify real identity and group read permission; never swap in admin |
| `404 Not Found` via group | Wrong GAV/path, missing member, version policy, or unpublished artifact | Compare hosted/proxy and group URLs, Maven metadata |
| Internal release not found | Deployed to wrong hosted repo or group missing release hosted member | Check Maven coordinates, `distributionManagement`, members, and checksum |
| SNAPSHOT fails to resolve | Snapshots disabled in Maven; production group excludes snapshots; stale metadata | Inspect repository profile, dev group, snapshot metadata, `-U` as needed |
| Maven plugin fails while dependencies succeed | Different plugin repository/mirror or permission expectation | Check `pluginRepositories`, mirrors, plugin POM/JAR download logs |
| First download slow, subsequent fast | Proxy cache miss/upstream fetch or Maven local cache | Measure on an isolated local cache and check Nexus request logs |
| Wrong JAR returned | Overlapping GAV between hosted/proxy, overwritten release, differing caches | Compare checksums, member order, source logs, immutability policies |
| TLS error or `PKIX path building failed` | Java truststore doesn't trust CA/cert chain, hostname mismatch | Verify CA/certs, runner JDK, reverse proxy, and valid chain |
| Upstream down yet some builds pass | Some dependencies cached, others uncached | Inspect cache hits/misses, timeouts, network egress |
| UI search shows package yet Maven fails | Search index, path, permissions, metadata, or blob issue | Test actual GET on POM/JAR, inspect status codes and logs |

### 14.1. Runbook: pipeline cannot resolve a dependency

Suppose CI reports:

```text
Could not find artifact
vn.example.platform:common-utils:jar:2.3.0
```

Check in order:

1. **Coordinates:** do version, packaging, classifier, and groupId/artifactId match the published artifact?
2. **Client:** is CI using the right `settings.xml` and group? What URL do Maven logs show?
3. **Repository:** does the release hosted repo actually contain the JAR/POM at the exact asset path?
4. **Group:** is that hosted repo in the member list? Does policy allow releases?
5. **Permissions:** can the read account access the group and that asset?
6. **Cache:** did the local cache record a failed download? Is metadata/negative cache stale?
7. **Storage:** if metadata exists yet download fails, inspect the blob backend and Nexus logs via supported procedures.
8. **Outcome:** after fixing, re-download with Maven using an isolated cache and verify the checksum.

Never manually delete files inside the blob store or edit the database to "put a JAR into the group." Always manage artifacts via hosted repositories and supported publish workflows.

### 14.2. Runbook: Nexus group works while upstream is down

If Maven Central temporarily loses connectivity:

- Dependencies **already in the proxy cache** can still be served depending on cache/metadata policies.
- Uncached dependencies or metadata will fail to download.
- A group does not hold a full replica of upstream to guarantee all offline builds.
- Collect proxy logs, HTTP statuses, timeouts, and network/TLS traces; review CI retry/backoff and release plans.
- Never add unapproved public upstreams as a quick fix without reviewing supply-chain policies.

## 15. Hands-On Exercises

### Exercise 1 — Designing groups for two environments

A team has `maven-releases`, `maven-snapshots`, and `maven-central-proxy`. Development needs snapshots, while production must not use snapshots.

**Task:** specify the groups and members for each environment, and identify CI's upload URLs.

**Suggested answer:** `maven-public` includes releases + central proxy; `maven-dev` includes snapshots + releases + central proxy. Maven releases deploy to hosted `maven-releases`; snapshots deploy to `maven-snapshots`. Clients read from their respective group, with dev enabling Maven snapshot policy.

### Exercise 2 — Mirror configured yet SNAPSHOT fails to download

Maven `settings.xml` contains:

```xml
<mirror>
  <id>nexus</id>
  <mirrorOf>external:*</mirrorOf>
  <url>https://nexus.example.internal/repository/maven-dev/</url>
</mirror>
```

The build needs `common-utils:2.4.0-SNAPSHOT` and Maven cannot find it. The group already includes `maven-snapshots`.

**Question:** why can it still fail, and where do you fix it?

**Suggested answer:** the Maven client must declare a repository/policy permitting snapshots; a mirror only redirects endpoints already known to Maven and does not enable snapshots automatically. Check `repositories`/`pluginRepositories` profiles, snapshot metadata, credentials, and local cache. Configure dev builds to enable snapshots and target the dev group rather than adding snapshots to the production group just to silence the error.

### Exercise 3 — Checking read/write permissions

A CI runner uses a build-only `ci-reader` account, yet discovers it can run `mvn deploy` into `maven-releases`.

**Question:** what is wrong, and what changes are required?

**Suggested answer:** the read-only account has excessive write privileges. Separate `ci-reader` and `ci-publisher` roles/credentials, narrow repository privileges, use dedicated secrets, and verify publishing with the reader is rejected while the publisher lacks Nexus admin rights.

### Exercise 4 — Overlapping coordinates between hosted and proxy

Hosted has `com.example:shared:1.0.0` with checksum A; the proxy cache holds the same coordinates with checksum B. Both repositories belong to the same group.

**Question:** what must be done before the group is used for releases?

**Suggested answer:** determine the approved source, test resolution behavior by version and member order, eliminate namespace overlap, lock release immutability, and verify checksums. Never assume the group always picks hosted or whichever is newer without verifying.

### Exercise 5 — Measuring proxy effectiveness across pipelines

A team claims "simply creating `maven-public` will cut build times by 50%."

**Task:** design a quantitative benchmark.

**Suggested answer:** pick a representative Maven project, run it on comparable runners, measure build/dependency download times with an isolated local cache; observe cold vs. warm proxy caches, upstream request counts/bytes, p50/p95 latency, and error rates. Compare results under equivalent conditions. A group simplifies endpoints; performance depends on proxy caching, network, storage, local Maven caches, and concurrent load.

### Exercise 6 — Service recovery after an incident

Backups preserved the `maven-public` configuration, yet the `maven-releases` blob store was lost. The group UI still displays all members.

**Question:** can CI still download all internal releases? What must a proper backup plan protect?

**Suggested answer:** no guarantee; group configuration does not store JAR/POM bytes. Consistently back up and restore blobs, metadata/datastore, and Nexus configuration per supported procedures, then test with Maven from a clean runner and verify checksums on critical releases.

## 16. Pre-Adoption Checklist for Maven Groups in CI/CD

| Item | What to confirm |
| --- | --- |
| Repository types | Hosted releases/snapshots, proxy, and Maven group use supported formats |
| Upstream | Valid Maven Central/proxy URL, DNS/TLS/egress, and matching cache policies |
| Member list | `maven-public` contains release + proxy; `maven-dev` adds snapshot if needed |
| Version policy | Release-only for production; snapshots intentionally enabled for development |
| Member order | Reviewed for GAV collisions and resolution rules |
| Client mirror | `settings.xml` points to the right group endpoint and Maven actually reads it |
| Plugins | Plugin dependencies also resolve through approved sources |
| Credentials | `server.id` matches mirror/deploy targets; secrets live in CI, not Git |
| Publish | `distributionManagement` points to hosted instead of group |
| Least privilege | Readers cannot publish; publishers only have rights on target hosted repos |
| Integrity | Versions/checksums recorded and releases tested from a different runner |
| Cache | Distinguished Maven local cache, Nexus proxy cache, and upstream |
| Failure paths | Tested missing snapshots, 401/403, 404, TLS errors, and upstream downtime |
| Lifecycle | Release retention/backups cover rollback needs; cleanup spares active data |
| Recovery | Restore drill executed confirming JARs/POMs download intact |
| Ownership | Assigned owner for the Maven repository suite, monitoring, and runbooks |

## 17. Summary

**A Maven group in Sonatype Nexus Repository serves as a shared read endpoint for dependencies and plugins served across multiple member Maven repositories.** A common topology combines **hosted releases**, **hosted snapshots**, a **Maven Central proxy**, and at least one **group** for clients.

To implement it properly, align group membership by environment, configure `settings.xml`/mirrors so Maven downloads through the group, enable snapshot policies only where actually required, and keep `mvn deploy`'s `distributionManagement` pointed to hosted repositories. After creating the group, test from CI using a real Maven client, verify POMs/JARs/plugins and checksums, and validate permissions, caching, and recoverability.

A shared endpoint reduces operational overhead when multiple development teams use Nexus; its reliability depends on **proper membership, consistent versioning, release policies, security controls, and disciplined operations**.
