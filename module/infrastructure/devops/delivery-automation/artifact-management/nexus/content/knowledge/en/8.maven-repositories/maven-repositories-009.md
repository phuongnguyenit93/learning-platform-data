# Understanding Path Structure and maven-metadata.xml

## Lesson Objectives

In Sonatype Nexus Repository, a Maven artifact may appear as compact coordinates like `io.acme.platform:billing-sdk:2.7.1`, yet Maven, Gradle, and CI actually exchange files over **URLs following the Maven repository layout**. Alongside JAR/POM files, Maven also reads `maven-metadata.xml` to discover versions, identify timestamped SNAPSHOT builds, and resolve Maven plugin command prefixes.

After this lesson in the **Maven Repositories** chapter, you will be able to:

- Map `groupId`, `artifactId`, `version`, `classifier`, and `extension` to exact URLs in Nexus.
- Distinguish a version's POM, repository `maven-metadata.xml`, and metadata cached by Maven inside `.m2`.
- Read and explain all **three metadata levels: G (groupId), A (artifactId), and V (SNAPSHOT version)**.
- Trace a resolution flow from Maven client → Nexus group → hosted/proxy → upstream.
- Configure read endpoints, publish endpoints, and Nexus Maven policies; diagnose `401/403/404` errors, stale SNAPSHOTs, and unrefreshed metadata.
- Verify and resolve issues using Nexus-supported operations without directly editing the database, blob store, or metadata files on the filesystem.

> **Reference versions:** This lesson uses the modern Maven repository layout (`maven2`/`default`) and Nexus Repository 3.x. Domains like `nexus.example.org`, coordinates `io.acme.platform`, and timestamps below are **hypothetical examples**. UI, caching, and maintenance tasks vary by Nexus version; consult documentation for your running version before making production changes.

## 1. A Maven Repository Is a Structured Path Space

A Maven repository can be a **remote repository** served over HTTP(S) (such as Nexus) or a **local repository** on a developer/CI machine (typically `~/.m2/repository`). Maven uses coordinates and layout rules to locate files to fetch; repository URL paths **do not match arbitrary directory names inside Nexus's blob store**.

### 1.1. Artifact coordinates

| Component | Function | Example |
|---|---|---|
| `groupId` | Namespace of the organization or library group | `io.acme.platform` |
| `artifactId` | Module/package name inside the namespace | `billing-sdk` |
| `version` | Requested version | `2.7.1` or `2.8.0-SNAPSHOT` |
| `packaging` / `type` | How the artifact is produced and handled | `jar`, `pom`, `war` |
| `classifier` (optional) | Variant under the same GAV | `sources`, `javadoc`, `tests` |
| Extension | File extension of the **actual file** | `.jar`, `.pom`, `.war` |

Coordinates are commonly called **GAV** (`groupId:artifactId:version`) or **GAVCE** when including classifier and extension. `packaging` does not always equal extension; plugins may declare a `type` mapping to a different extension/classifier. Always inspect Maven configuration and actual artifacts before guessing filenames for special types.

Example in `pom.xml`:

~~~xml
<dependency>
  <groupId>io.acme.platform</groupId>
  <artifactId>billing-sdk</artifactId>
  <version>2.7.1</version>
</dependency>
~~~

By default, Maven requires the JAR to compile and the POM to learn dependencies/transitive dependencies (unless the artifact type dictates otherwise).

### 1.2. Release path construction formula

For standard Maven coordinates:

~~~text
groupPath = groupId.replace(".", "/")

<repo-base>/<groupPath>/<artifactId>/<version>/
    <artifactId>-<version>[-<classifier>].<extension>
~~~

Suppose Nexus exposes the read endpoint:

~~~text
https://nexus.example.org/repository/maven-public/
~~~

Substituting `groupId=io.acme.platform`, `artifactId=billing-sdk`, `version=2.7.1`:

~~~text
https://nexus.example.org/repository/maven-public/
    io/acme/platform/billing-sdk/2.7.1/
    billing-sdk-2.7.1.jar
~~~

The lines above wrap for readability; the **actual HTTP URL must be continuous**:

~~~text
https://nexus.example.org/repository/maven-public/io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.jar
~~~

The directory structure can contain:

~~~text
io/acme/platform/billing-sdk/
├── maven-metadata.xml
├── 2.7.0/
│   ├── billing-sdk-2.7.0.jar
│   └── billing-sdk-2.7.0.pom
└── 2.7.1/
    ├── billing-sdk-2.7.1.pom
    ├── billing-sdk-2.7.1.jar
    ├── billing-sdk-2.7.1-sources.jar
    ├── billing-sdk-2.7.1-javadoc.jar
    ├── billing-sdk-2.7.1.jar.sha1
    └── billing-sdk-2.7.1.jar.asc
~~~

`.sha1`, `.md5`, `.sha256`, or `.asc` signature files **may** appear depending on package source, publish policy, and tooling; **not every artifact** is required to have this exact file set. A POM can be the primary artifact for `packaging=pom` (parent POM, BOM) and **have no JAR**; when checking a POM, request `.pom` instead of assuming every GAV has a `.jar`.

**Rule to avoid mistakes:** Filenames follow `artifactId-version[-classifier].extension`; directory paths convert dots in `groupId` to `/`, followed by `artifactId` and the **version directory**. Preserve exact casing across every segment; most storage backends and HTTP URLs are case-sensitive.

### 1.3. Comparing Maven remote paths and Nexus blob storage

~~~mermaid
flowchart LR
    Maven["Maven / Gradle client"] -->|"GET /repository/maven-public/io/.../billing-sdk-2.7.1.jar"| Group["Nexus Maven group"]
    Group --> Hosted["Internal Maven hosted"]
    Group --> Proxy["External Maven proxy"]
    Proxy --> Central["Maven Central / upstream"]
    Hosted --> Storage["Nexus metadata database + blob store"]
    Proxy --> Storage
~~~

The `/repository/<repo-name>/...` HTTP path is the **Maven interface**. Nexus's blob store backend uses its own addressing and metadata; a `.jar` URL does not map directly to a physical filename under `blobs`. Never delete, rename, or manually write blob files to manage Maven artifacts.

## 2. What Is `maven-metadata.xml`?

`maven-metadata.xml` is an XML file holding **repository-level information used for version discovery and resolution**. Maven and compatible tools consume it automatically. Per Apache Maven, it differs from an artifact with GAV coordinates; users never declare a direct dependency on `maven-metadata.xml`.

**Do not confuse these XML files:**

| File | Scope | Contents | Purpose |
|---|---|---|---|
| `billing-sdk-2.7.1.pom` | **One version** of a project | GAV, dependencies, packaging, dependencyManagement, plugin configs... | Resolves dependency graph and builds the project |
| `maven-metadata.xml` | **A G, A, or V directory** in a repository | Version catalog, SNAPSHOT mappings, plugin prefixes | Discovers versions and artifact locations |
| `maven-metadata-<repo-id>.xml` in local repo | **Local cache per repository ID** | Remote metadata cached by Maven | Supports resolution and update policies on the build host |
| `maven-metadata-local.xml` in local repo | **Metadata for locally installed artifacts** (if present) | Local install info | Supports resolver on that machine |

The filename `maven-metadata.xml` repeats across a Maven repository because **its directory position defines its meaning**. Apache Maven defines three levels: **G**, **A**, and **V**. <https://maven.apache.org/repositories/metadata.html>

## 3. Three Levels of `maven-metadata.xml`: G, A, V

### 3.1. G-level — groupId: mapping Maven plugin prefixes

Location:

~~~text
<repo-base>/io/acme/platform/maven-metadata.xml
~~~

This level primarily serves **plugin prefix resolution**: mapping a command like `mvn acme:lint` to the actual Maven plugin `artifactId` within configured `pluginGroups`. Illustrative metadata:

~~~xml
<metadata>
  <groupId>io.acme.platform</groupId>
  <plugins>
    <plugin>
      <name>Acme Quality Maven Plugin</name>
      <prefix>acme</prefix>
      <artifactId>acme-maven-plugin</artifactId>
    </plugin>
  </plugins>
</metadata>
~~~

Unlike A-level metadata, G-level metadata **is not responsible for listing all artifacts** under a `groupId`. When simply consuming the `billing-sdk` JAR, you may never need G-level metadata.

For Maven to discover internal group plugins by short prefix, `settings.xml` can declare:

~~~xml
<pluginGroups>
  <pluginGroup>io.acme.platform</pluginGroup>
</pluginGroups>
~~~

This is specific to plugin prefixes. Maven can still invoke any plugin via full coordinates without prefix discovery. A path can overlap in meaning between G-level and A-level if `groupId` and `artifactId` naming overlaps; design namespaces cleanly to prevent surprises.

### 3.2. A-level — groupId + artifactId: discovering versions

Location:

~~~text
<repo-base>/io/acme/platform/billing-sdk/maven-metadata.xml
~~~

Example when a Maven group endpoint serves both releases and SNAPSHOTs from appropriate members:

~~~xml
<metadata>
  <groupId>io.acme.platform</groupId>
  <artifactId>billing-sdk</artifactId>
  <versioning>
    <latest>2.8.0-SNAPSHOT</latest>
    <release>2.7.1</release>
    <versions>
      <version>2.7.0</version>
      <version>2.7.1</version>
      <version>2.8.0-SNAPSHOT</version>
    </versions>
    <lastUpdated>20261130031522</lastUpdated>
  </versioning>
</metadata>
~~~

Meaning:

| XML element | Interpretation |
|---|---|
| `groupId`, `artifactId` | Identifies the GA coordinates of the catalog |
| `versions/version` | Versions advertised by metadata as discoverable in that repository |
| `latest` | "Latest" value per metadata state and publish/update order; **can be a SNAPSHOT** |
| `release` | Release value advertised by metadata, without `-SNAPSHOT` suffix |
| `lastUpdated` | Metadata update timestamp in UTC `yyyyMMddHHmmss` format |

**Never use `latest` or `release` as a way to pin production dependencies.** These values can shift with publishes, caches, proxy/group state, and version selection strategies; `latest` also does not guarantee "highest SemVer version." Prefer declaring **explicit versions**, tightly controlling version ranges, and pinning plugin versions in builds.

A Maven hosted repository accepting only **Release** will not necessarily contain `-SNAPSHOT` entries like the example above. A-level metadata seen at a **group** may be **aggregated/merged from multiple members** rather than a single file manually uploaded into the group.

### 3.3. V-level — SNAPSHOT version: mapping to timestamped builds

Location:

~~~text
<repo-base>/io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml
~~~

When CI publishes `2.8.0-SNAPSHOT`, repositories normally store artifacts with **specific timestamped versions**. Example from the 5th deploy at 03:15:22 UTC on 2026-11-30:

~~~text
io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/
├── maven-metadata.xml
├── billing-sdk-2.8.0-20261130.031522-5.pom
├── billing-sdk-2.8.0-20261130.031522-5.jar
└── billing-sdk-2.8.0-20261130.031522-5-sources.jar
~~~

Corresponding V-level metadata:

~~~xml
<metadata>
  <groupId>io.acme.platform</groupId>
  <artifactId>billing-sdk</artifactId>
  <version>2.8.0-SNAPSHOT</version>
  <versioning>
    <snapshot>
      <timestamp>20261130.031522</timestamp>
      <buildNumber>5</buildNumber>
    </snapshot>
    <lastUpdated>20261130031522</lastUpdated>
    <snapshotVersions>
      <snapshotVersion>
        <extension>jar</extension>
        <value>2.8.0-20261130.031522-5</value>
        <updated>20261130031522</updated>
      </snapshotVersion>
      <snapshotVersion>
        <extension>pom</extension>
        <value>2.8.0-20261130.031522-5</value>
        <updated>20261130031522</updated>
      </snapshotVersion>
      <snapshotVersion>
        <classifier>sources</classifier>
        <extension>jar</extension>
        <value>2.8.0-20261130.031522-5</value>
        <updated>20261130031522</updated>
      </snapshotVersion>
    </snapshotVersions>
  </versioning>
</metadata>
~~~

Important fields:

- Outer `version` is the **baseVersion** `2.8.0-SNAPSHOT`, which remains the **directory name**.
- `snapshot.timestamp` uses UTC `yyyyMMdd.HHmmss`, and `buildNumber` is the incremental build/deploy number.
- `snapshotVersions` lets the resolver pick the **exact value per extension and classifier**; JAR, POM, and sources can have different update timestamps/values.
- `updated` and `lastUpdated` use `yyyyMMddHHmmss` (UTC).
- Metadata describes only the builds/variants currently advertised by the repository; older timestamped files may linger until retention cleans them up.

**Very common confusion:** Maven clients declare `2.8.0-SNAPSHOT`, yet download `billing-sdk-2.8.0-20261130.031522-5.jar`. The **directory** is still named `2.8.0-SNAPSHOT`. Do not look for a remote snapshot JAR by guessing `billing-sdk-2.8.0-SNAPSHOT.jar`; read the V-level metadata.

Release `2.7.1` **needs no V-level metadata** because its file path derives directly from GAV. Legacy repositories or non-unique snapshot setups may use non-timestamped SNAPSHOT filenames; do not treat those as the modern design default.

### 3.4. Quick comparison of the three levels

| Level | Path after repository base | Key contents |
|---|---|---|
| **G** | `io/acme/platform/maven-metadata.xml` | `plugins/plugin[]`: plugin prefix → artifactId |
| **A** | `io/acme/platform/billing-sdk/maven-metadata.xml` | `versioning/versions[]`, `latest`, `release`, `lastUpdated` |
| **V** | `io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml` | `snapshot` and `snapshotVersions[]` → timestamped files |

These definitions and XML examples are based on [Maven Metadata](https://maven.apache.org/repositories/metadata.html) and [Maven Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html).

## 4. How Does the Maven Client Resolve Releases vs. SNAPSHOTs?

### 4.1. Resolving a fixed-version release

Example dependency `io.acme.platform:billing-sdk:2.7.1`:

1. Maven reads `pom.xml`, `settings.xml`, repository definitions, and the dependency graph.
2. Maven checks local cache; if remote fetch is needed, it applies mirrors/rules and determines the target URL.
3. Maven requests the POM to resolve transitive dependencies, then requests the JAR (or required extension).
4. The Nexus group searches hosted/proxy members; if routed to proxy, Nexus can fetch from upstream and cache.
5. Maven stores results in the local repository so subsequent builds reuse them per update policy and cache state.

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant Maven as Maven resolver
    participant Local as Local .m2 cache
    participant Group as Nexus Maven group
    participant Member as Hosted/Proxy member
    participant Up as Upstream registry
    CI->>Maven: mvn verify
    Maven->>Local: Look for cached POM/JAR
    alt Remote fetch needed
        Maven->>Group: GET .../2.7.1/billing-sdk-2.7.1.pom
        Group->>Member: Resolve across members
        opt Proxy cache miss
            Member->>Up: Fetch POM/JAR
            Up-->>Member: Payload
        end
        Member-->>Group: Payload
        Group-->>Maven: POM/JAR
        Maven->>Local: Cache payload
    end
    Maven-->>CI: Build result
~~~

For **pinned release versions**, repository paths are determined directly. A-level metadata may be used for **version discovery/version ranges** or related tasks, but not every fixed-release request begins by downloading `maven-metadata.xml`.

### 4.2. Resolving a SNAPSHOT

When a dependency is `2.8.0-SNAPSHOT`, the resolver needs to identify which timestamped build the repository currently advertises (unless cached state and update policy allow reusing the existing copy):

~~~mermaid
sequenceDiagram
    participant M as Maven/CI
    participant L as Local metadata cache
    participant N as Nexus group
    M->>L: Valid SNAPSHOT metadata in cache?
    alt Update needed
        M->>N: GET .../2.8.0-SNAPSHOT/maven-metadata.xml
        N-->>M: snapshotVersions jar/pom + timestamp
        M->>L: Update local metadata
    end
    M->>N: GET .../2.8.0-SNAPSHOT/billing-sdk-2.8.0-20261130.031522-5.pom
    N-->>M: POM
    M->>N: GET .../2.8.0-SNAPSHOT/billing-sdk-2.8.0-20261130.031522-5.jar
    N-->>M: JAR
~~~

This diagram illustrates the basic flow without showing every cache hit or multi-classifier fetch. `updatePolicy` and caches on **both the Maven client and Nexus proxy/group** can cause the same SNAPSHOT coordinate to keep pointing to an older timestamp.

**Avoid SNAPSHOTs for deployments requiring exact repeatability.** If production must redeploy the exact tested build, use a stable release version or record the exact timestamped snapshot/checksum under an approved workflow; in practice, prefer immutable releases with overwrite protection.

### 4.3. Maven's local repository maintains its own metadata

On CI/developer machines, Maven may store:

~~~text
~/.m2/repository/io/acme/platform/billing-sdk/
├── maven-metadata-nexus-read.xml
├── 2.7.1/
│   ├── billing-sdk-2.7.1.jar
│   ├── billing-sdk-2.7.1.pom
│   └── _remote.repositories
└── 2.8.0-SNAPSHOT/
    ├── maven-metadata-nexus-read.xml
    └── downloaded snapshot files
~~~

The `nexus-read` suffix in `maven-metadata-nexus-read.xml` comes from the **repository ID** seen by the resolver (which may be a mirror ID), **not** necessarily the Nexus hosted repo's name. Local files like `_remote.repositories`, `.lastUpdated`, or `maven-metadata-local.xml` support local caching/tracking. They **must not** be uploaded to a Maven hosted repository.

When testing the Nexus read path, a runner with a warm `.m2` cache can succeed without hitting Nexus. Tests must use an isolated local cache or inspect HTTP logs to verify the server actually served the artifact.

## 5. How Nexus Hosted, Proxy, and Group Affect Metadata

### 5.1. Hosted repository: internal publish source

Nexus Maven hosted receives client-published artifacts and maintains content/metadata. Typical setup:

| Repository | Type | Version Policy | Purpose |
|---|---|---|---|
| `maven-releases` | Maven 2 hosted | **Release** | Stable published JARs/POMs |
| `maven-snapshots` | Maven 2 hosted | **Snapshot** | Active development builds published repeatedly |
| `maven-experimental` | Maven 2 hosted | **Mixed** when justified | Experimental or special compatibility needs |

Per Sonatype, **Release**, **Snapshot**, and **Mixed** are the three Maven version policy options. For layout policy:

- **Strict**: preferred default for Maven builds and layout-compliant clients.
- **Permissive**: accepts non-standard paths from special tools/sources; enable only when a real need is verified.

Separating releases and snapshots helps govern retention, publish permissions, and content mutability. Production releases should enforce **no overwriting of published versions** where supported by repository format and policies.

Use `mvn deploy`/plugins or a compatible client to publish. **Never copy JARs/POMs directly into blob directories**, as Nexus must maintain metadata and internal references. Maven metadata is updated during client deploys; Nexus offers an official repair task for corrupted hosted metadata when necessary.

### 5.2. Proxy repository: metadata is cached too

A `maven-central` proxy handles client requests and contacts Maven Central or upstream on cache misses. For `maven-metadata.xml`, **Nexus's cache age/update policy** can cause clients to see stale metadata even when running `mvn -U`.

In proxy configuration, check:

- Remote storage URL, upstream DNS/TLS/auth, and repository status.
- **Metadata max age** and cache invalidation; do not equate it with binary cache age.
- Negative cache / Not Found Cache: a missing artifact lookup can be cached and affect subsequent retries.
- Maven version policy and layout policy matching upstream.
- Upstream error patterns, content changes, and integrated supply-chain policies if active.

Proxy caching does not turn external dependencies into internally approved artifacts. If using Repository Firewall or other policy tools, verify protection scope before adding a proxy into production groups.

### 5.3. Group repository: unified read URL, metadata can be merged

A Maven group like `maven-public` can have members:

~~~text
maven-public (group)
├── maven-releases (hosted)
├── maven-snapshots (hosted)
└── maven-central (proxy)
~~~

Maven clients only configure a single **read URL**. However, `maven-metadata.xml` served at the group URL can be **aggregated/merged** by Nexus from its members' metadata. Consequently, XML seen through the group does not necessarily match any single hosted or proxy XML verbatim.

**Member ordering is an architectural decision:** if the same coordinates/version appear across multiple members, administrators must test which content gets selected to avoid dependency confusion and internal/public namespace collisions.

An important version-specific issue to be aware of:

> Sonatype documented that in Nexus Repository **3.90.x–3.92.x**, a Maven group containing a **proxy as a direct member** could retain stale merged `maven-metadata.xml` without revalidating upstream, missing new SNAPSHOTs. This was fixed in **3.93.0**. If running an affected version, review the release notes and plan an upgrade; Sonatype's workaround is running **Invalidate cache** on the group after upstream deploys. Never delete blobs or edit metadata directly. See [Nexus 3.92.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-92-0-release-notes.html).

### 5.4. Observable states to distinguish

| State | Meaning and implication |
|---|---|
| Component appears in Nexus Search | Database/index knows the component; does not prove Maven clients can fetch every asset |
| POM/JAR visible in Nexus Browse | Stored/cached in that repo; actual access permissions may differ |
| GET A-level metadata returns 200 | Metadata is served at endpoint; does not guarantee a specific version has POM/JAR |
| GET V-level metadata returns 200 | Resolver has SNAPSHOT mapping; timestamped binary could still fail |
| `mvn verify` passes on an old runner | May have served entirely from local `.m2` cache |
| Publish to hosted succeeds | Artifact was accepted, yet group/CI consumers remain subject to caching and permissions |

## 6. Configuring the Maven Client: Read via Group, Write to Hosted

### 6.1. Mirroring the read endpoint

Example `settings.xml` for CI:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>nexus-read</id>
      <mirrorOf>external:*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`external:*` mirrors remote repositories external to the local host; effective mirror coverage still depends on resolver/settings and declared repositories. Test effective configuration with special plugins and dependencies before rolling out organization-wide. If all traffic must traverse Nexus, combine with network rules and permissions to prevent CI from bypassing mirrors.

Example CI Maven command:

~~~bash
mvn -B -ntp -s settings.xml verify
~~~

### 6.2. Declaring the hosted endpoint for publishing

In a project's `pom.xml`:

~~~xml
<project>
  <!-- groupId, artifactId, version, and other build fields -->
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
~~~

This is an illustrative POM snippet, **not a complete standalone buildable POM**. Maven automatically selects `repository` or `snapshotRepository` based on project version during `deploy`.

In `settings.xml` generated by the runner **only on authorized publish jobs**, declare credentials by ID:

~~~xml
<settings>
  <servers>
    <server>
      <id>nexus-releases</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
    <server>
      <id>nexus-snapshots</id>
      <username>${env.NEXUS_USER}</username>
      <password>${env.NEXUS_TOKEN}</password>
    </server>
  </servers>
</settings>
~~~

This **illustrates Maven reading environment variables**, containing no real secrets. IDs must match `distributionManagement`; use separate tokens/identities for snapshots and releases where feasible to limit blast radius. In production, merge mirrors and servers into a single valid CI-managed settings file. Never commit tokens to Git, never grant publish rights to pull-request jobs, and never print `settings.xml` containing secrets in logs.

Example:

~~~text
PR / test job:
  read Maven group; run mvn verify
  no publish permissions

Integration job:
  read Maven group; version 2.8.0-SNAPSHOT
  publish to maven-snapshots if workflow allows

Protected release job:
  build/test/scan per release gates
  version 2.7.1 (no -SNAPSHOT)
  publish to maven-releases, verify URL and checksum
~~~

Nexus is responsible for **authenticating and storing** artifacts. The Maven Deploy Plugin is responsible for **sending** POM/JAR/metadata. CI is responsible for **when and under which identity** publishing runs.

### 6.3. Impact of concurrent metadata and client uploads

Multiple CI jobs publishing concurrently to the same `artifactId` or `-SNAPSHOT` can create races on metadata, version ordering, or deploy state. Never rely on manually merging/editing `maven-metadata.xml`. For releases, enforce immutable versions and serialize publishing steps when needed. For SNAPSHOTs, use supported Maven/Gradle clients, monitor `mvn deploy` status, inspect metadata post-upload, and throttle concurrency on release branches if collisions occur.

## 7. Safe Workflow for Verifying URLs and Metadata

### 7.1. Pre-computing expected paths

Suppose you need to verify release `io.acme.platform:billing-sdk:2.7.1`:

~~~text
Repository base:
https://nexus.example.org/repository/maven-public/

A-level metadata:
io/acme/platform/billing-sdk/maven-metadata.xml

POM:
io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.pom

JAR:
io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.jar
~~~

For SNAPSHOT `2.8.0-SNAPSHOT`, read:

~~~text
io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml
~~~

Then extract `snapshotVersions` matching the desired `jar`, `pom`, or classifier to derive the **timestamped filename** instead of guessing build numbers.

### 7.2. Using HTTP GET to isolate failures

Example from a machine authorized to access Nexus (assuming public read or configured auth):

~~~bash
NEXUS_BASE="https://nexus.example.org/repository/maven-public"

# Read version catalog
curl -fsS \
  "$NEXUS_BASE/io/acme/platform/billing-sdk/maven-metadata.xml"

# Check release POM; -I can also be used if endpoint permits HEAD
curl -fsS \
  "$NEXUS_BASE/io/acme/platform/billing-sdk/2.7.1/billing-sdk-2.7.1.pom"

# Read snapshot mapping
curl -fsS \
  "$NEXUS_BASE/io/acme/platform/billing-sdk/2.8.0-SNAPSHOT/maven-metadata.xml"
~~~

If Nexus requires authentication, use a **read-only** service account and your environment's secure credential method; never put passwords in URLs, command history, or logs. Do not stream a binary JAR to a terminal via `curl`; use Maven or save to a controlled test directory.

To test the real resolver with an **isolated** local cache, invoke Maven Dependency Plugin with `-Dmaven.repo.local` pointing to a fresh test path:

~~~bash
mvn -B -ntp -U -s settings.xml \
  -Dmaven.repo.local=./.m2-test \
  dependency:get \
  -Dartifact=io.acme.platform:billing-sdk:2.7.1 \
  -Dtransitive=false
~~~

This illustrates **GET via the Nexus resolver** without wiping a developer's real working cache. Clean up `.m2-test` after testing per CI policies. Restricted repository permissions or missing upstream dependencies can cause the command to fail; cross-check Nexus logs and responses.

### 7.3. Cross-checking metadata against actual content

When Maven reports a missing version, check in order:

1. Are `groupId`, `artifactId`, `version`, and extension/classifier exact?
2. Are the group URL and repository ID in `settings.xml` right? Did `mirrorOf` match?
3. Does A-level metadata list the requested version? If not, was the release actually published to a readable member?
4. For SNAPSHOTs, does V-level metadata have `snapshotVersions` matching the requested POM/JAR?
5. Fetch the exact POM/JAR URL directly. HTTP 200 on metadata **does not guarantee** every asset exists.
6. Check local `.m2` and `.lastUpdated`, Nexus proxy/group cache, negative cache, metadata age, and upstream status.
7. Check permissions and HTTP status codes; invalidate caches or run maintenance tasks only after identifying the root cause.

### 7.4. Distinguishing error codes

| Indicator | Likely causes to check | Primary owner |
|---|---|---|
| `401 Unauthorized` | Missing/expired credentials, mirror pointing to wrong endpoint, login rejected | CI/secret owner + Nexus |
| `403 Forbidden` | Account lacks read or publish privilege on target repo | Nexus RBAC + CI |
| `404` fetching POM | Wrong GAV/version, group missing member, absent upstream, or negative cache | Developer + Nexus |
| `404` only on JAR | `packaging=pom` artifact, missing binary, or wrong classifier/extension | Developer/publisher + Nexus |
| A-level metadata lists version, V-level metadata 404 | Incomplete SNAPSHOT publish, routed through non-snapshot repo, cache | Publisher + Nexus |
| V-level metadata has timestamp yet JAR fails to download | Incomplete upload, inconsistent cache, blob backend error | Nexus/platform + publisher |
| Fresh build still pulls stale SNAPSHOT | Maven local update policy, Nexus metadata cache, or version-specific bug | CI + Nexus |
| `checksum`/`integrity` mismatch | Altered content, corrupted download, overwritten publish, or storage corruption | Publisher + Nexus + security |
| `mvn deploy` succeeds, other clients don't see it | Wrong group, cache, member order, access policy | CI publish + Nexus |

A `404` from Nexus may originate from an upstream `404`, a missing group member, or an access restriction. Never alter POMs or bump versions blindly before verifying **which repository is being queried with which account**.

## 8. Fixing Stale or Inconsistent Metadata

### 8.1. Do not reflexively delete blobs or hand-upload XML

Metadata updates span clients, Nexus repository management, and proxy/group caches. Manually editing `maven-metadata.xml` in the blob store or database can corrupt asset relationships and cause future uploads to break. Even manually uploading XML over HTTP outside compatible clients/flows can overwrite valid version entries.

Intervention order **from lowest risk to highest risk**:

1. Read metadata and assets at their live URLs; compare across member repos and upstream.
2. Check **Nexus version** and known issues, especially Maven group/proxy metadata bugs.
3. On the Maven client, check `updatePolicy`, `.m2`, `.lastUpdated` files, and test with an isolated cache or `-U`.
4. On Nexus proxy/group, inspect `metadataMaxAge`, negative caching, and perform **Invalidate Cache** per documentation for your version.
5. If a **Maven hosted** repo genuinely has corrupted `maven-metadata.xml`, inspect the **Repair - Rebuild Maven repository metadata (maven-metadata.xml)** task and run it **manually** per runbook after backups and impact assessment.
6. If assets/metadata remain unrecoverable, investigate publish logs, repository state, database/blob consistency, and engage Sonatype Support based on severity.

Sonatype notes that **Repair - Rebuild Maven repository metadata** is intended for **corrupted maven-hosted** repositories, not as a routine maintenance task across all Maven repositories. The task rebuilds metadata and checks `.md5`/`.sha1` checksums within its filter scope; never run it instance-wide blindly to fix a **group/proxy cache** issue. <https://help.sonatype.com/en/tasks.html>

### 8.2. Diagnostic example: snapshot published yet invisible

**Context:** Pipeline A deploys `billing-sdk:2.8.0-SNAPSHOT` to hosted. Pipeline B reads through `maven-public` yet still gets yesterday's timestamp.

~~~mermaid
flowchart TD
    A["CI A deploys SNAPSHOT"] --> Hosted["Nexus maven-snapshots hosted"]
    Hosted --> Group["Nexus maven-public group"]
    Group --> Cache["Maven B local .m2"]
    Cache --> Build["CI B resolves dependency"]
    Check{"Where is B seeing stale metadata?"} -->|Local stale| Refresh["Test -U / isolated cache"]
    Check -->|Group stale| Nexus["Check group cache, proxy, Nexus version"]
    Check -->|Hosted incomplete| Publish["Inspect mvn deploy log and XML assets"]
    Refresh --> Recheck["Verify snapshot URL and timestamp"]
    Nexus --> Recheck
    Publish --> Recheck
~~~

Step-by-step:

1. Read V-level metadata **directly** from `maven-snapshots` and note the latest `snapshotVersions` per extension.
2. Read the **same path** through `maven-public`. If hosted is fresh while group is stale, inspect group members/caches/known issues.
3. If group is fresh yet CI B remains stale, test `-U` or an isolated local repository; check effective settings and mirrors.
4. If metadata lists a fresh JAR timestamp yet GET JAR fails, inspect incomplete publishes, asset/logs, and storage integrity. **Never copy a binary manually into the blob store**.
5. After resolution, add a smoke test verifying both metadata and POM/JAR rather than checking only an HTTP 200 status endpoint.

### 8.3. Avoiding risks from dynamic versions

- Pin dependency and Maven plugin versions in `pom.xml`; avoid uncontrolled dynamic ranges in release builds.
- Release artifacts should be immutable. To fix a published release, cut a new version and update consumers.
- For SNAPSHOTs, set retention thoughtfully so active asynchronous CI/CD pipelines do not lose needed builds.
- When multiple member repos share a GAV, never rely on `latest` to infer a trusted source: verify group order, provenance, signatures/checksums, and upstream policies.
- CI should log exact resolved coordinates and timestamped SNAPSHOTs/digests when traceability is required.

## 9. Hands-On Exercises

### Exercise 1 — From coordinates to URLs

Given:

~~~text
repo-base  = https://nexus.example.org/repository/maven-public/
groupId    = org.acme.shared
artifactId = auth-client
version    = 4.1.3
classifier = sources
extension  = jar
~~~

Write the URLs for the **POM**, **main JAR**, **sources JAR**, and **A-level metadata**.

**Answer:**

~~~text
POM:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/4.1.3/auth-client-4.1.3.pom

JAR:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/4.1.3/auth-client-4.1.3.jar

Sources:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/4.1.3/auth-client-4.1.3-sources.jar

A-level metadata:
https://nexus.example.org/repository/maven-public/org/acme/shared/auth-client/maven-metadata.xml
~~~

### Exercise 2 — Understanding SNAPSHOT versions in metadata

Given base version `auth-client:4.2.0-SNAPSHOT` and V-level metadata:

~~~xml
<snapshotVersions>
  <snapshotVersion>
    <extension>jar</extension>
    <value>4.2.0-20261130.090012-8</value>
    <updated>20261130090012</updated>
  </snapshotVersion>
</snapshotVersions>
~~~

Identify the **directory** and **selected JAR filename**, and explain why Maven may not download a file literally named `auth-client-4.2.0-SNAPSHOT.jar`.

**Suggested answer:** Directory `org/acme/shared/auth-client/4.2.0-SNAPSHOT/`, timestamped JAR filename `auth-client-4.2.0-20261130.090012-8.jar`. `4.2.0-SNAPSHOT` is the dependency's baseVersion; V-level metadata maps it to the exact timestamped filename.

### Exercise 3 — Metadata differs between hosted and group

CI publishes a new SNAPSHOT; `maven-snapshots` shows timestamp `-9`, `maven-public` only shows `-8`, and the Maven client keeps using `-8`. Describe:

1. Which URLs to read for comparison.
2. Why `.jar` or `maven-metadata.xml` must never be deleted directly from the blob store.
3. How to isolate client local cache vs. group cache vs. hosted metadata issues.
4. Which Nexus versions Sonatype confirmed for this bug, and which version fixed it?
5. What test confirms the fix worked?

**Suggested answer:** Compare V-level metadata on hosted vs. group, test with an isolated local cache and `-U`, and check group members/cache/known issue. Versions 3.90.x–3.92.x can retain stale merged metadata when a group directly includes a proxy; fixed in 3.93.0. Afterward, verify updated version metadata and re-download the snapshot's POM/JAR using CI credentials.

### Exercise 4 — Spot flaws in a publish policy

A Maven project has version `4.3.0-SNAPSHOT`, yet `distributionManagement.repository` points to `maven-releases` with no `snapshotRepository` declared. The publish job uses a shared admin token; after running `mvn deploy`, an operator wants to copy JAR files directly into the blob store to fix errors.

Propose fixes: add `snapshotRepository`, create a service account scoped to snapshot writes, separate release tokens, preserve proper version policies, never touch blobs directly, and verify V-level metadata after publishing.

## 10. Maven Repository Operations Checklist

- [ ] Names and URLs for Maven hosted, proxy, and group are clear; group members/ordering are approved.
- [ ] Releases and SNAPSHOTs are separated by version policy and matching publish permissions.
- [ ] Layout policy fits clients, preferring **Strict** for standard Maven usage.
- [ ] CI reads via group and publishes to hosted; `server.id` in settings matches `distributionManagement`.
- [ ] `groupId/artifactId/version/file` paths follow Maven layout; POM, JAR, and required classifiers are tested.
- [ ] All three metadata levels (G/A/V) are clearly distinguished; timestamped SNAPSHOT filenames are derived from V-level.
- [ ] Metadata caches on Maven clients and Nexus proxy/group are monitored with runbook-guided invalidation.
- [ ] `latest`/`release` are never used alone to pin production deployments; explicit versions are pinned.
- [ ] Procedures cover duplicate version publishes, stale SNAPSHOTs, missing POM/JAR, and GAV collisions across members.
- [ ] Never edit blobs/DB directly; hosted metadata repair runs only after confirming corruption and taking backups.
- [ ] Run Maven smoke tests with real CI service accounts; check both metadata and binaries through live endpoints.
- [ ] SNAPSHOT cleanup does not delete builds still needed for testing or rollbacks; releases are retained per policy.

## References

- [Apache Maven — Repository Layout](https://maven.apache.org/repositories/layout.html): rules mapping coordinates to paths.
- [Apache Maven — Maven Metadata](https://maven.apache.org/repositories/metadata.html): the three G/A/V levels and metadata meanings.
- [Apache Maven — Maven Repository Metadata Model](https://maven.apache.org/ref/3-LATEST/maven-repository-metadata/repository-metadata.html): schema, `versioning`, `snapshotVersions`, UTC timestamps.
- [Sonatype — Maven Repositories](https://help.sonatype.com/en/maven-repositories.html): hosted/proxy/group, release/snapshot/mixed, strict/permissive, Maven config.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maven repository configuration fields.
- [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html): **Repair - Rebuild Maven repository metadata** task.
- [Sonatype — Nexus Repository 3.92.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-92-0-release-notes.html): Maven group merged metadata issue fixed in 3.93.0.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): mirrors, pluginGroups, servers, and IDs.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): Maven lifecycle, `verify`, and `deploy`.
