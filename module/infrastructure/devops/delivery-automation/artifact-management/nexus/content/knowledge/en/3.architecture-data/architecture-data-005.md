# Reading Proxy Download Flows and Hosted Publish Flows

## 1. Objectives and Architectural Context

In build and release pipelines, Nexus Repository typically handles two data flows moving in opposite directions:

- **Consumption flow (download/resolve):** developers or CI request dependencies; a Nexus **proxy** checks its cache and, when needed, queries an **upstream** such as Maven Central, the npm registry, or a container registry.
- **Production flow (publish/deploy/push):** pipelines produce artifacts and **write to a hosted repository** so other teams or environments can consume them.

Both flows can use the same Nexus instance, yet they differ in **target endpoint, permissions, data operations, failure points, and verification**. Understanding them helps operate hosted/proxy/group repositories, Maven, npm, and Docker registries; design CI/CD, retention, access control, backups, and troubleshooting.

After this lesson, you will be able to read a diagram or request log to answer: which repository received the request, whether it went upstream, where bytes and metadata are stored, when the client receives the result, what conditions cause a publish rejection, and what to check when builds fail.

### 1.1. Component Map

| Component | Role when reading data | Role when writing data |
|---|---|---|
| **Client** | Maven, npm, Docker CLI, or CI agent requesting packages/images | Pipeline or publisher account sending new artifacts |
| **Group repository** | Provides a shared read endpoint; searches artifacts across member list per format’s ordering/supported mechanism | Not a direct publish target |
| **Proxy repository** | Represents an upstream; returns cached assets or fetches assets from remote and caches them | Not where pipelines publish internal builds |
| **Hosted repository** | Serves artifacts stored or released by the organization | Receives upload/publish/push when permissions and repository rules allow |
| **Metadata and blob storage** | Looks up components/assets and reads file contents | Writes metadata, content, and links needed for subsequent downloads |
| **AuthN/AuthZ, policy** | Checks read permissions; security integrations may evaluate requests going to proxy | Checks write permissions and format, version, and redeploy constraints |

In Nexus, a **component** represents a software unit per package format (such as a Maven package with group/artifact/version), while an **asset** is a file or object managed by a repository (such as `.pom`, `.jar`, a metadata file, or an npm tarball). Multiple assets can belong to the same component. Typically, Nexus manages **metadata/indexes in a database** and **binary content in a blob store**; exact implementation and data layout depend on version and format.

Example logical diagram:

~~~mermaid
flowchart LR
    subgraph Consumer["Read flow"]
      C["Developer / CI"] --> G["Group (optional)"]
      G --> P["Proxy"]
      G --> H["Hosted"]
      P <--> U["Public upstream"]
    end
    subgraph Publisher["Write flow"]
      B["Build / CI publisher"] --> H
    end
    P <--> S["Metadata and blob store"]
    H <--> S
~~~

> **Key takeaway:** A library download request through a **group** may be served by **hosted** or **proxy** depending on configured members and order. Conversely, a **publish** command must target the appropriate **hosted** repository; do not point publish commands at a group or proxy endpoint.

## 2. Proxy Download Flow: Step-by-Step

Suppose Maven needs to download the dependency `org.slf4j:slf4j-api:2.0.13`. Organization setup:

- `maven-public`: group for clients.
- `maven-releases`: hosted containing libraries released by the organization.
- `maven-central-proxy`: proxy pointing to Maven Central.
- Group `maven-public` includes hosted and proxy members in administrator-defined order.

The client requests a Maven-style asset path:

~~~http
GET /repository/maven-public/org/slf4j/slf4j-api/2.0.13/slf4j-api-2.0.13.pom HTTP/1.1
Host: nexus.example.org
~~~

This is an **illustrative URL**. A single Maven command may issue many additional requests such as `.jar`, checksums, metadata, or plugins.

### 2.1. Sequence Diagram: Cache Hit and Cache Miss

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Maven / CI
    participant G as Nexus group
    participant P as Nexus proxy
    participant M as Metadata / blob store
    participant U as Maven Central (upstream)

    C->>G: GET artifact / metadata
    G->>P: Resolve via matching member
    P->>M: Look up metadata and cache
    alt Cache hit, stored copy is servable
        M-->>P: Asset data
        P-->>G: Cached content
        G-->>C: 200 + content
    else Cache miss or upstream check required
        P->>U: Request asset / check metadata
        alt Upstream has content
            U-->>P: Asset + response info
            P->>M: Write cache / update metadata
            P-->>G: Asset data
            G-->>C: 200 + content
        else Upstream lacks content or errors
            U-->>P: 404 / upstream error
            P-->>G: Appropriate error result
            G-->>C: Unable to retrieve asset
        end
    end
~~~

The diagram illustrates the **logical** flow. The system may stream downloads and process cache/metadata in multiple internal steps; do not assume Nexus must finish downloading the entire file before sending the first byte to the client.

### 2.2. Reading Each Stage of a Request

**Step 1 — Client reaches Nexus.** Maven determines the registry/repository from `settings.xml`, `pom.xml`, or build config. From Maven’s perspective, the `maven-public` URL is the dependency source; the client does not need to know whether Nexus queries hosted or upstream.

**Step 2 — Authentication and routing.** If the endpoint requires login, Nexus authenticates the account/token, checks read permission, and routes the request to the group. The group checks members matching the format/configuration. If a hosted member already provides the asset and takes priority, the request can finish at hosted **without touching the proxy**.

**Step 3 — Proxy checks cache.** If the request reaches the proxy, Nexus checks whether a matching asset exists and whether cache/metadata state allows serving it immediately. A **cache hit** saves an upstream call; a **cache miss** can trigger a network query.

**Step 4 — Proxy communicates with upstream.** Nexus connects to the configured upstream, potentially using separate upstream credentials. Credentials for **client → Nexus** and **Nexus → upstream** are two independent relationships. Many metadata types have revalidation intervals; not every client call to Nexus generates an HTTP request to upstream.

**Step 5 — Receive, store, respond.** For valid content, the proxy updates metadata and cache, then returns data to the client. Subsequent requests for the same asset can use the cached copy. Inbound control policies (if Repository Firewall is integrated) may evaluate newly proxied components.

**Step 6 — Client continues the build.** Maven keeps its own local cache at `~/.m2/repository`; npm also has a client cache. Therefore, rerunning a build without seeing new requests on Nexus **does not prove** whether Nexus caching worked: the client may have used its local cache.

### 2.3. Distinguishing Four Data States

| State | What does the client receive? | Upstream contacted? | Operational meaning |
|---|---|---|---|
| Asset exists in **hosted member** and selected by group | Internal artifact | No | Component is served from hosted |
| Proxy has valid **positive cache** | Cached asset | Usually no need to redownload content; metadata may be checked per policy | Fast response, reduced external network dependency |
| Proxy **cache miss** | Success after fetch or upstream error | Potentially yes | Depends on upstream, DNS, TLS, rate limits, and network firewall |
| Proxy has **negative cache** for not-found result | May return “not found” before retrying upstream | Usually not during negative cache TTL | Package just appeared upstream, yet client still gets 404 until negative cache expires/clears |

**Positive cache** is successfully retrieved content/metadata; **negative cache** records non-existent lookup results for a configured duration to avoid repeatedly querying upstream. Options such as *maximum component age*, *maximum metadata age*, and *negative cache TTL* carry different semantics by format/version. Do not assume “cache TTL expired” means Nexus immediately deletes the downloaded artifact.

**Note on network errors:** when upstream is slow or unreachable, some cached content can still be served. Exact behavior depends on request type, metadata/cache state, and Nexus version; you cannot assume every cache hit succeeds while upstream is offline.

## 3. Hosted Publish Flow: Step-by-Step

Moving in the opposite direction from downloading libraries, this flow starts with **artifacts produced by the pipeline**: JARs, npm packages, or Docker images. The organization needs to write them to hosted to release by version and reuse during deployment.

Maven example:

~~~text
Source code -> compile -> test -> package -> artifact
                                     |
                                     v
                             Maven deploy
                                     |
                                     v
                   Nexus hosted: maven-releases
                                     |
                                     v
                   Client/CD downloads same version
~~~

### 3.1. Publish Sequence Diagram

~~~mermaid
sequenceDiagram
    autonumber
    participant CI as CI / publisher
    participant N as Nexus hosted
    participant A as AuthN / AuthZ
    participant S as Metadata / blob store
    participant CD as Client / CD

    CI->>CI: Build, test, and package
    CI->>N: Send artifact + metadata + credentials
    N->>A: Authenticate and check write permission
    alt Unauthorized or invalid
        A-->>N: Deny
        N-->>CI: 401 / 403 / validation error
    else Authorized
        A-->>N: Allow
        N->>N: Validate format, version, redeploy policy
        alt Duplicate version disallowed from overwrite
            N-->>CI: Conflict / invalid deploy error
        else Publish allowed
            N->>S: Store content and metadata
            S-->>N: Confirm write
            N-->>CI: Success result
            CD->>N: GET artifact by version
            N->>S: Read published file
            S-->>N: Content
            N-->>CD: Artifact
        end
    end
~~~

Key checkpoints:

1. **Authentication:** the publisher provides credentials/tokens via CI secrets, never hardcoded in source.
2. **Write permission:** the target hosted repository must grant appropriate upload permissions; `read` permission on a group does not permit `deploy`.
3. **Format validation:** the package must conform to the repository’s format (Maven/npm/Docker); you cannot send an arbitrary JAR via an unsupported method and expect metadata to match automatically.
4. **Versioning and overwrite rules:** many organizations make releases immutable, meaning an existing version cannot be overwritten. The *deployment policy* on hosted can reject redeploys.
5. **Persisting metadata and content:** a publish is only considered successful when Nexus returns success for that protocol. In Maven, a single deploy may upload **multiple files** (POM, JAR, checksums, and metadata); mid-sequence errors require checking each asset’s state.
6. **Consumption verification:** after publishing, try resolving/pulling back the exact expected coordinates or digest via the consumer read endpoint.

### 3.2. Why Not Publish Through Group or Proxy?

A **group** is a consolidation point for reads. If clients wrote to a group, Nexus would lack a clear contract for deciding which hosted member to write to and how to handle version conflicts. A **proxy** mirrors upstream content; if pipelines “pushed releases” into a proxy, locally built content would break cache provenance. Thus the right flow is:

~~~text
READ / DOWNLOAD:  developer, CI, CD -> group / proxy / hosted
WRITE / PUBLISH:  CI publisher -> specific hosted
~~~

This split also defines the permission boundary: consuming build accounts typically only need read/browse; publisher accounts need write access to a specific hosted repo; only operator accounts have permission to modify repository configurations.

## 4. Reading Both Flows Across Maven, npm, and Docker

They share the same logical architecture, yet each format has its own protocol, metadata structure, and version semantics. Succeeding at downloading a `.jar` does not prove `.pom` or checksums are available; pushing a Docker layer does not prove the final manifest has been published.

### 4.1. Maven: Coordinates, POM, JAR, Snapshot, and Release

Maven identifies a dependency by `groupId:artifactId:version`, with optional packaging/classifier. Example:

~~~text
org.example:billing-api:1.4.0

Hosted path (illustrative):
/repository/maven-releases/org/example/billing-api/1.4.0/
  billing-api-1.4.0.pom
  billing-api-1.4.0.jar
~~~

A Maven proxy may have to resolve dependency metadata, parent POMs, transitive dependencies, plugins, and checksums concurrently. A group can include hosted repos for internal libraries and a proxy to Maven Central for public libraries.

Download configuration via group in `settings.xml`:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.org/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

Publish configuration to hosted in `pom.xml`:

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

In `settings.xml`, `<server><id>nexus-releases</id>...</server>` and `nexus-snapshots` must match the IDs used during deploy; use environment variables / secret injection in CI to supply credentials. Running `mvn -B deploy` executes build/test phases prior to deploy per the Maven lifecycle, assuming appropriate project and build configuration.

**Releases** typically use fixed versions (like `1.4.0`) and forbid overwrites to ensure reproducibility. **Snapshots** use `-SNAPSHOT` versions with build-time metadata; the system can store timestamped/build-numbered snapshots with separate retention policies. Do not apply a single redeploy rule to both without considering audit and operational needs.

### 4.2. npm: Package Metadata, Tarball, and Dist-Tag

An `npm install`/`npm ci` request typically involves:

- Package **metadata**: list of versions, dependencies, `dist-tags`, and tarball URLs.
- **Tarball** `.tgz`: actual package content.
- **Lockfile** `package-lock.json`: records pinned versions and `integrity`; may contain previously recorded registry/tarball URLs.

Example `.npmrc` for download flow:

~~~ini
registry=https://nexus.example.org/repository/npm-all/
~~~

For packages with a lockfile, CI commonly runs:

~~~bash
npm ci
~~~

Example publishing to hosted using a dedicated endpoint:

~~~bash
npm publish --registry=https://nexus.example.org/repository/npm-hosted/
~~~

npm tokens must be provided by CI as secrets, scoped to the hosted registry. For scoped packages, `@team` can be routed to hosted or group depending on consumption/release workflows; verify scoped registry settings carefully.

**Common pitfall:** being able to inspect metadata via `npm view` on a group does not prove the tarball is downloaded/cached. Conversely, a lockfile may point to an old registry URL: when migrating to Nexus, check the default registry, scoped registries, and the URLs actually called by the client. A `dist-tag` like `latest` is a mutable label; using pinned versions and lockfiles makes builds more reproducible.

### 4.3. Docker/OCI: Manifests and Layer Blobs

Docker registries differ from Maven/npm in that clients interact with the Registry V2/OCI API, typically following this sequence:

**Pull from proxy:**

1. The Docker client connects to Nexus’s registry endpoint (appropriate host/port/TLS).
2. The client requests the manifest by image name and tag or digest.
3. The registry returns the manifest; the client requests config/layer blobs by digest not yet in its local cache.
4. The Nexus proxy checks cached data and fetches any missing manifests/blobs from upstream when needed.

**Push to hosted:**

1. CI builds the image and applies the target tag such as `registry.example.org:5001/team/billing:1.4.0`.
2. The client runs `docker login` against the registry endpoint designated for publishing.
3. The Docker client checks whether blobs already exist; uploads required blobs per the registry protocol.
4. The client pushes the manifest; once accepted, the image/tag can be pulled by consumers.
5. CD should prefer **digest** references when immutable content identification is needed; tags can change targets depending on configuration/workflow.

Illustrative example, assuming Nexus has a Docker hosted connector configured at `registry.example.org:5001` and a proxy connector at `registry.example.org:5002`:

~~~bash
# Read an external image via Docker proxy (if namespace/routing is configured properly)
docker pull registry.example.org:5002/library/alpine:3.20

# Publish a team-built image to Docker hosted
docker build -t billing:1.4.0 .
docker tag billing:1.4.0 registry.example.org:5001/team/billing:1.4.0
docker login registry.example.org:5001
docker push registry.example.org:5001/team/billing:1.4.0

# Verify pulling the image back from hosted
docker pull registry.example.org:5001/team/billing:1.4.0
~~~

These are **illustrative addresses and deployment forms**, not default settings. Docker endpoints depend on connectors, reverse proxies, context paths, SSL/TLS, and how Nexus maps repositories. Do not append `/repository/docker-hosted/` to Docker CLI commands by guessing from Maven/npm URLs; many deployments use a dedicated host or port for the Docker registry. Group/proxy support, path routing, or namespaces must also be verified against the running version and deployment.

## 5. Tracking Data: Cache, Metadata, Blobs, and Retention Policies

To analyze failures or storage usage, distinguish **artifacts visible to clients** from **data stored by Nexus**.

| Data type | Which flow does it appear in? | What to observe? |
|---|---|---|
| **Component metadata** | Resolve and publish | Name, version, format, repository, relationship with assets |
| **Asset metadata** | Both | Path, checksum/digest, size, creation/lookup timestamps, format-specific attributes |
| **Content blobs** | Fetched via proxy or uploaded to hosted | Size, checksum, availability, and readability |
| **Proxy cache** | Resolve via proxy | Cache hit/miss, metadata refresh, negative cache, and upstream |
| **Maven/npm metadata** | Format-specific resolve/publish | Version, timestamp, dist-tag, auxiliary files, and consistency |
| **Audit/request logs** | Both | Timestamp, repo, method, path, response code, principal, upstream (if any) |

Not everything named “metadata” lives only in the database. Certain format metadata (such as `maven-metadata.xml`) is simultaneously an **asset** served over HTTP. Likewise, Docker blobs are identified by digest, while the manifest links those digests to form an image.

### 5.1. Hosted and Proxy Have Different Lifecycles

- **Hosted:** the organization decides when to release and when to clean up old artifacts. For critical releases, consider immutable retention, backups, and retention long enough for rollback; avoid deleting artifacts still deployed by CD.
- **Proxy:** authoritative content lives upstream; Nexus’s cached copy reduces external dependency and improves performance. Proxy cleanup must balance disk space against the ability to build when upstream is offline. Purging cache and re-fetching may pull altered metadata or content depending on the ecosystem.
- **Group:** is an aggregation layer for reads; actual cleanup/storage policies attach to member repositories and their associated blob stores, not an independent copy of every artifact in the group.
- **Storage reclamation:** logically deleting assets/components or running a cleanup policy may not immediately free blob disk space. Version-appropriate storage maintenance tasks may be required; always verify retained data and recovery plans before cleaning up.

### 5.2. Backup and Restore Are More Than Copying One Directory

To reliably recover an artifact repository, account for **consistency between the database and blob stores**, repository configs, connection/auth settings, and dependent resources. Backup methods vary by edition/version/storage type—for instance, coordinated snapshots or Sonatype-supported backup workflows. Never assume hot-copying blob stores alone suffices for a successful restore. Rehearse restores in a test environment and verify resolving from proxy cache and pulling/deploying from hosted under proper permissions.

## 6. Permissions and Safety Across Each Path

The two access paths require distinct permission boundaries:

| Actor | Target permissions | Example |
|---|---|---|
| Developer/CI resolver | Read permission on required repositories/groups | `maven-public`, `npm-all`, Docker proxy/group |
| CI publisher | Add or write permission on the **target hosted repo**; may need read permission to verify | `maven-releases`, `npm-hosted`, `docker-hosted` |
| CI/CD deployer or runtime | Permission to pull released artifacts/images | Hosted/group/registry serving deployments |
| Repository admin | Administer upstream config, group members, permissions, blob stores, cleanup | Dedicated account, audit logged |

In Nexus, permissions typically attach to **privileges/roles** scoped by repository and actions such as browse/read/add/edit/delete; exact privilege names vary by ecosystem and version. Never grant `delete` or `edit` to a publisher if it only needs to publish new versions. To block redeploys, configure the policy on hosted and verify it via controlled testing.

Regarding dependency security, **Repository Firewall** (if licensed and integrated) can evaluate and quarantine **new** components entering through a proxy. It does not replace Nexus read/write permissions, nor does it automatically guarantee all previously cached artifacts are safe. **Sonatype Lifecycle** focuses on evaluating dependencies in application context and policies across CI/CD stages; those checks often run in the pipeline before publish. Thus a pipeline might receive a package from a proxy yet still be blocked by Lifecycle at the release gate.

## 7. Reading a Request Log: Finding the Right Path and Failure Point

When troubleshooting, picture a request log entry as containing:

~~~text
timestamp | client / service account | method | repository | path
          | status | bytes | duration | correlation/request id (if available)
~~~

Actual log entries and field names depend on version, format, logging configuration, and reverse proxy. Three **illustrative** lines (not a default log format):

~~~text
10:12:03 GET  maven-public   .../slf4j-api-2.0.13.jar   200  68KB
10:12:06 GET  npm-all        /some-package              404  -
10:13:22 PUT  maven-releases .../billing-api-1.4.0.jar  403  -
~~~

How to read them:

- Line 1: the client retrieved the JAR via the group. To tell whether it was served from hosted or proxy, examine member repositories, request traces, cache state, or related admin info; a `200` status **does not by itself prove a cache hit**.
- Line 2: `404` may be caused by a wrong package/version, missing upstream entry, or negative cache; if the client called a different URL/registry than expected, the request might not appear in Nexus logs at all.
- Line 3: the publisher was rejected when writing to hosted; inspect principal, privileges, and deployment policy. `403` usually relates to permissions or access controls, though you cannot conclude the exact single cause without inspecting full response/log details.

### 7.1. Symptom-Based Diagnostic Table

| Symptom | Priority checkpoints | What to clarify |
|---|---|---|
| Build generates no requests on Nexus at all | Client cache, `settings.xml`, `.npmrc`, Docker image cache, actual URL | Did the client hit local cache or call a different registry? |
| Only the first download is very slow | Upstream, DNS, TLS, timeout, bandwidth, cache miss | Are requests going upstream and fetching many assets? |
| Package just appeared upstream yet Nexus returns `404` | Proxy URL, negative cache TTL, metadata cache, repo group members | Is a not-found result currently cached? |
| Group pulls wrong version/source | Member order, same coordinates across multiple members, upstream/proxy | Which member actually served the asset? |
| Client receives `401`/`403` | AuthN/AuthZ, token, read/add privileges, reverse proxy, quarantine integration | Is it an auth/permission error or a policy gate? |
| Proxy `5xx` or timeout | Upstream connectivity, rate limits, certificates, Nexus health | Did it fail at client → Nexus or Nexus → upstream? |
| `mvn deploy` fails when release already exists | Target hosted repo, deployment policy, version, edit privilege | Are redeploys of an immutable version blocked? |
| `npm publish` goes to the wrong repo | `--registry`, `publishConfig.registry`, scope, token | Is the client targeting hosted or a group? |
| `docker push` uploads layers but image cannot be pulled | Manifest push step, registry connector/TLS, tag/digest, permissions | Was the manifest accepted and does the tag exist? |
| Storage grows rapidly across builds | Blob store, version/snapshot counts, cleanup, proxy cache | How much is hosted vs. proxy, and has cleanup reclaimed space? |

### 7.2. Concise Yet Evidence-Backed Investigation Sequence

1. **Confirm the client and action:** Maven `dependency:get` or `deploy`? npm `ci` or `publish`? Docker `pull` or `push`?
2. **Confirm the actual endpoint:** hostname, scheme, port, repository, group/hosted/proxy, overrides, HTTP proxy, and scoped registries.
3. **Verify identity:** who sent the request, corresponding read/add/edit permissions, token validity; for proxies, also independent upstream access credentials.
4. **Trace the specific asset:** coordinates/path/digest, response status, timestamp, Nexus/reverse proxy logs, client cache, and server cache.
5. **Distinguish partial success:** Maven deploy may have uploaded the POM while the JAR failed; npm may read metadata yet fail fetching the tarball; Docker may upload blobs while the manifest was never pushed.
6. **Choose the least disruptive action:** fix bad URLs/permissions, inspect cache TTL and connectivity before purging cache or altering redeploy policies. If cache invalidation is required, understand its impact on upstream and builds.
7. **Reproducible retry:** test with the exact version/digest from a clean client/runner and document the root cause rather than stopping at “the retry worked.”

## 8. Hands-On Exercise Reading Both Flows

This exercise uses sample repositories `maven-public`, `maven-central-proxy`, and `maven-releases`, along with a Maven client holding appropriate permissions. Admin privileges are not required to observe client-generated requests, though confirming hit/miss requires permission to view Nexus operational metrics or logs.

### Part A — Download Through Proxy and Trace the Path

**Setup:** Maven `settings.xml` points to `maven-public`; the group includes member `maven-central-proxy`; the test dependency is not yet cached on either client or Nexus per lab assumptions.

~~~bash
mvn -s settings.xml -B dependency:get -Dartifact=org.slf4j:slf4j-api:2.0.13
~~~

Observe the paths Maven requests (POM, JAR, and related metadata). Record the first run and subsequent runs:

| Run | Client cached? | Nexus proxy cached? | Expected behavior |
|---|---|---|---|
| 1 | No | No | Likely fetches from upstream and populates cache |
| 2 | Yes | Yes | May not call Nexus because Maven uses `~/.m2` |
| 3 | No (different client) | Yes | Likely served from Nexus cache without redownloading asset |
| 4 | No | Cache/metadata expired or negative cache active | May revalidate upstream or return cached negative result per config |

**Expected takeaway:** only claim a “proxy cache hit” with supporting observations from the Nexus side, never infer it solely from execution speed. In production, do not arbitrarily clear shared caches just to reproduce a cache miss case.

### Part B — Publish to Hosted and Verify Consumption

**Setup:** a demo Maven project whose `distributionManagement` points to `maven-releases`, using a release version that does not yet exist, publisher credentials with write permission, and a passing build/test pipeline.

~~~bash
mvn -s settings.xml -B deploy
~~~

Verify:

1. Maven reports success at the deploy step and shows the target repository is hosted.
2. Nexus Browser/REST API (if permitted) shows expected assets such as POM, JAR, and metadata/checksums.
3. A **read-only** client resolves the exact coordinates/version via group or hosted.
4. Attempting to publish **the same version again** matches the behavior predicted by hosted’s deployment policy (test in a non-production environment to avoid affecting active releases).

**Expected takeaway:** a single deploy command issues multiple HTTP transactions; do not equate “one file uploaded” with “a complete, consumable release.”

### Part C — Compare Docker Pull and Push

If the system already has Docker proxy and hosted connectors configured, trace manifest and blob requests during a `docker pull` via proxy; then build/push a demo image with a dedicated tag to hosted. Record HTTP operations at the registry level and verify pulling back by **digest** when immutability must be confirmed. Cross-check results against checkpoints: login, TLS/port, blob store capacity, and tag overwrite rules.

## 9. Conclusion Through Two Operational Questions

**“When a client downloads a dependency, where do the bytes come from?”** Trace **read endpoint → group/members → proxy cache or hosted → upstream if needed → client**. Check client caches, metadata, and negative caches before concluding a root cause.

**“When a pipeline publishes, where did the artifact go and can it be downloaded back?”** Trace **pipeline → hosted endpoint → auth/permissions → validation/deployment policy → metadata and blob store → consumer resolving/pulling the exact version or digest**. A build is truly release-ready only when it is both published to the right place and consumable as expected.

## References

- [Sonatype Nexus Repository Documentation](https://help.sonatype.com/en/nexus-repository.html) — repository manager architecture, formats, administration, and operations.
- [Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted, proxy, and group.
- [Sonatype Nexus Repository: Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven repository principles.
- [Sonatype Nexus Repository: npm Repositories](https://help.sonatype.com/en/npm-repositories.html) — npm registries via Nexus.
- [Sonatype Nexus Repository: Docker Repositories](https://help.sonatype.com/en/docker-repositories.html) — Docker registries, connectors, and registry workflows.
- [Apache Maven: Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html) and [Maven Settings Reference](https://maven.apache.org/settings.html).
- [npm CLI: Configuring npm](https://docs.npmjs.com/cli/v11/configuring-npm/) and [Docker Distribution HTTP API V2](https://distribution.github.io/distribution/spec/api/).

*Repository names, hosts, ports, versions, permissions, and CLI commands in examples are illustrative. Exact cache behavior, access controls, format support, and API paths must be verified against the deployed edition and version of Nexus Repository.*
