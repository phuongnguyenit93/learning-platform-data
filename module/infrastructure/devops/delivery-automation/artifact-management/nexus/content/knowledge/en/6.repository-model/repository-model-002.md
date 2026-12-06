# Proxy: accessing and caching artifacts from upstream repositories

> **Chapter:** Repository model
> **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS`
> **Scope:** Sonatype Nexus Repository used to manage and distribute artifacts in build/release workflows. This lesson focuses on the **proxy repository** type: connecting to upstream sources, caching dependencies/artifacts, controlling cache refresh intervals, and integrating Maven, npm, and Docker into CI/CD.

## 1. Learning objectives

After this lesson, you can:

1. Explain the differences among **proxy**, **hosted**, and **group repositories**, and identify where proxy fits in the software supply chain.
2. Describe the **cache miss → fetch upstream → store in cache → cache hit** flow and the roles of metadata, artifact bytes, and blob stores.
3. Configure proxy parameters: remote storage URL, blob store, upstream authentication, TLS, **Maximum Component Age**, **Maximum Metadata Age**, **Negative Cache TTL**, and **auto-blocking**.
4. Set up Maven, npm, and Docker to download dependencies or images through Nexus.
5. Troubleshoot newly published dependencies not appearing, upstream outages, stale caches, HTTP 401/403/404/429/5xx errors, and storage capacity issues.
6. Identify security and availability limits of caches, combining proxies with version controls, permissions, dependency verification, and backups.

## 2. What is a proxy repository?

A **proxy repository** is a repository in Nexus that fronts a **remote repository**. When a build tool requests an artifact, Nexus checks its cached data. If suitable content is absent or must be revalidated according to cache policy, Nexus contacts the upstream repository, retrieves the data, and serves it to the client. Downloaded content is stored in Nexus storage so subsequent requests can reuse it.

For example, a Java project depends on `org.apache.commons:commons-lang3:3.14.0`. Instead of letting every Jenkins runner or developer workstation connect directly to Maven Central, the DevOps team configures a Maven proxy in Nexus pointing to the public repository. Builds use the internal Nexus URL to download artifacts.

Key concepts to distinguish:

| Term | Meaning in this lesson | Examples |
| --- | --- | --- |
| **Upstream / remote repository** | Origin repository queried by the proxy when data is needed | Maven Central, npm registry, Docker Hub, partner artifact repository |
| **Nexus proxy repository** | Format-specific intermediary configured with a remote URL and cache | `maven-central-proxy`, `npmjs-proxy`, `dockerhub-proxy` |
| **Client / downstream** | Tool sending requests to Nexus | Maven, Gradle, npm, Docker CLI, CI pipeline |
| **Artifact / component** | Package or output the client needs to download | JAR/POM, npm tarball, Docker image manifest/layer |
| **Metadata** | Descriptive package info, versions, indexes, relationships, or manifests by format | `maven-metadata.xml`, npm package metadata, Docker manifest |
| **Blob store** | Storage backend holding asset bytes managed by Nexus | File blob store or Nexus-supported storage |
| **Cache hit** | Content can be served from cache in its current state | CI re-downloads an already cached JAR |
| **Cache miss** | Content is absent/unavailable in cache and requires contacting upstream if permitted | First-time download of an npm package version |

### Comparison of the three repository types

| Type | Role | Where does the authoritative copy live in typical designs? | Used for publishing internal artifacts? |
| --- | --- | --- | --- |
| **Hosted** | Organization stores and distributes self-managed artifacts | Nexus hosted stores published artifacts | **Yes**; CI/CD or authorized users push to hosted |
| **Proxy** | Accesses and caches content from an external source | Upstream holds the original release; Nexus holds a cache | **Not a normal publish target** |
| **Group** | Provides a single read endpoint across multiple same-format repositories | Hosted/proxy members determine content | Used for **reading**; publish to the corresponding hosted repository |

A project typically reads from a group containing both proxies and hosted repositories. For example, `maven-public` includes `maven-releases`, `maven-snapshots`, and `maven-central-proxy`. Maven pipelines fetch dependencies through the group, while deploying internal JARs to `maven-releases` or `maven-snapshots`.

**A proxy is not a full mirror of the upstream.** Nexus generally downloads only requested items; if a package has never been requested or required data is not cached, an upstream outage can still cause builds to fail.

## 3. Request flow architecture and cache data

```mermaid
flowchart LR
    DEV["Developer workstation / CI"] -->|"GET dependency"| GROUP["Nexus group (optional)"]
    GROUP --> PROXY["Nexus proxy"]
    HOST["Internal hosted"] --> GROUP
    PROXY --> CHECK{"Cache still valid?"}
    CHECK -->|"Yes"| LOCAL["Metadata + blob store"]
    LOCAL --> PROXY
    CHECK -->|"No / needs refresh"| REMOTE["Upstream repository"]
    REMOTE -->|"Metadata + artifact bytes"| PROXY
    PROXY -->|"Store data by format"| LOCAL
    PROXY -->|"Artifact/metadata"| GROUP
    GROUP -->|"Response"| DEV
```

This is a logical diagram. Depending on format and timing, Nexus may validate metadata differently from artifact files, issue HTTP conditional requests, or skip contacting upstream entirely based on cache TTL. Not **every cache hit** sends an outbound request to the Internet.

### 3.1. First download: cache miss

Suppose a Maven client requests `commons-lang3-3.14.0.jar` for the first time:

1. Maven calls the Nexus URL, possibly a group endpoint.
2. Nexus identifies the matching proxy and checks its cache and relevant metadata.
3. If the asset is missing and the proxy is allowed to contact the remote, Nexus sends a request to upstream.
4. If upstream returns valid content and policies permit it, Nexus stores the bytes in the blob store and descriptive info/references in the metadata store.
5. Nexus serves the content to Maven. Subsequent calls can reuse the cache while valid.

### 3.2. Subsequent download: cache hit

When another runner downloads the same version, Nexus can serve the cached content. Effectiveness depends on format, TTL state, local caches of Maven/npm/Docker themselves, and Nexus policies. A dependency already present in the client's local cache **generates no request to Nexus**, so Nexus cache hit efficiency cannot be measured solely by counting successful builds.

### 3.3. Expired cache: upstream revalidation

When cached content exceeds its cache age, Nexus may query upstream to check whether metadata/files changed. Upstream may return new content, confirm nothing changed, or return an error. Exact behavior depends on format, HTTP conditions, cache settings, and Nexus version.

**Key takeaway:** caching reduces network traffic and external dependency in many cases, but does not by itself guarantee artifact immutability. An upstream that allows overwriting the same coordinates/version can cause consistency issues between builds at different times. Combine caching with version pinning, checksums, digests, and non-overwrite release policies.

### 3.4. Sequence diagram of the processing flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client / CI
    participant N as Nexus proxy
    participant S as Metadata + blob store
    participant U as Upstream
    C->>N: GET artifact A
    N->>S: Check cache / TTL state
    alt Cache can serve
        S-->>N: Content A
        N-->>C: 200 + A
    else Not cached or needs revalidation
        N->>U: GET / conditional request
        alt Upstream returns content
            U-->>N: 200 + artifact/metadata
            N->>S: Save content + metadata
            N-->>C: 200 + A
        else Upstream confirms unchanged
            U-->>N: 304 (if applicable)
            S-->>N: Cached A
            N-->>C: 200 + A
        else Upstream lacks content
            U-->>N: 404
            N->>S: Record negative cache if enabled
            N-->>C: 404
        end
    end
```

This flow illustrates cache decision logic rather than every exact HTTP request across all formats. Docker, npm, and Maven have distinct asset and metadata types; a single client dependency or image pull may trigger multiple HTTP requests.

## 4. Three cache mechanisms to understand clearly

Nexus lets you tune proxy repository caching using settings with distinct effects. **The standard unit for all three fields below is minutes.**

| Setting | Applies to | Meaning | Example |
| --- | --- | --- | --- |
| **Maximum Component Age** | Cached files/components | How long before Nexus checks remote to see if the component changed | `1440` = 24 hours |
| **Maximum Metadata Age** | Version/index metadata | How long before refreshing metadata from remote | `60` = 1 hour |
| **Negative Cache / Not Found Cache TTL** | Missing content results | Temporarily remembers not-found responses to avoid repeated upstream queries | `30` = 30 minutes |

**Note:** Sonatype documents that for **component metadata**, Nexus may apply the **greater value** between Maximum Component Age and Maximum Metadata Age to determine revalidation timing. Consequently, setting a very low metadata age alongside a very high component age does not guarantee all metadata types refresh as frequently as expected. Test with the actual format and consult version-specific documentation.

### 4.1. Maximum Component Age

For stable release libraries, bytes for a given version should ideally never change. If the upstream enforces strong immutability conventions, keeping component cache ages long reduces remote traffic.

- `1440` minutes: checks stale content after 24 hours, for example.
- `0`: may force Nexus to check for changes on every matching request; increases upstream traffic.
- `-1`: in supported configurations/versions, disables rechecking for redeployed components.

**Do not set `0` across all repositories without measuring load:** concurrent Maven/npm/CI runs can spike upstream requests, causing timeouts, rate-limiting, or hard Internet dependency. When release immutability is required, rely on version pinning, policies, and digest verification rather than expecting TTL alone to guarantee integrity.

### 4.2. Maximum Metadata Age

Metadata changes far more often than artifact files: upstream may publish new versions, change npm dist-tags, update snapshot metadata, or alter index listings.

For example, a Maven project depending on `1.2-SNAPSHOT` may need fresh metadata to see a newly published snapshot build; an npm client resolving the `latest` dist-tag needs current package metadata. If metadata TTL is high, Nexus may continue serving stale metadata.

Optimize per scenario:

- **Immutable releases:** cache metadata relatively long if version lists rarely change.
- **Snapshots or frequently updated internal remotes:** choose a TTL matching release cadence and freshness needs; some repositories may require invalidation after publish.
- **Rate-limited public sources:** avoid unnecessary refreshes.

### 4.3. Negative cache: caching “not found” responses

Suppose at 10:00 a pipeline requests `com.acme:billing-sdk:2.5.0` through the proxy before upstream publishes it, returning `404`. If negative caching is enabled with a 30-minute TTL, repeated requests may keep receiving “not found” from Nexus until the negative cache expires. Upstream might publish at 10:05, yet clients still see missing artifacts until the negative cache clears.

This mechanism helps prevent misspelled or non-existent package/version requests from hammering remote registries, especially public registries with connection limits. When a new version is published upstream but Nexus still returns `404`:

1. Verify upstream **actually has** the package/version and the URL/format is correct.
2. Check whether the proxy repository is blocked/offline or whether negative cache is active.
3. Run **Invalidate Cache** on the specific repository when immediate refresh is needed; consider the impact on other workloads.
4. Check group metadata and client-side caches if clients still see stale information.

**Invalidate Cache does not delete all cached artifacts.** It marks cached entries stale and clears negative cache entries so the next request checks the remote again; it does not pre-fetch assets or wipe blobs.

### 4.4. Illustrative timeline

| Time | Request | Cache state | Expected result |
| --- | --- | --- | --- |
| 09:00 | First `GET lib:1.0` | Miss | Nexus queries upstream and caches content on success |
| 09:05 | Second `GET lib:1.0` | Content still valid | Served from cache per policy |
| 09:10 | `GET lib:1.1` (unpublished) | Miss, upstream `404` | Returns `404` and records negative cache if enabled |
| 09:12 | Upstream publishes `lib:1.1` | Negative cache may still be valid | Client may still see `404` |
| 09:15 | Admin invalidates the proxy | Negative cache cleared/expired | Next request is allowed to query remote |
| 09:16 | `GET lib:1.1` | Cache miss and remote has data | Nexus fetches, caches, and returns `1.1` |

This timeline assumes healthy upstream and network connectivity; Maven/npm/Gradle local client caches must also be factored in when observing results.

## 5. Setting up a proxy repository in Nexus

### 5.1. Preparation before creation

At a minimum, you need to know:

- **Format:** Maven 2, npm, Docker, or another format supported by Nexus. Each format's proxy understands its respective metadata/API.
- **Remote storage URL:** official endpoint of the upstream registry/repository, with proper TLS and path configuration.
- **Blob store:** where cached data will be written; requires sufficient capacity and backup/retention aligned with policy.
- **Upstream access mechanism:** public, token, basic authentication, or internal CA/certificates.
- **Client access method:** direct proxy URL or group URL; for Docker, design connectors, hostnames/ports, or path routing per version.
- **Cache policies:** metadata freshness, component immutability, negative TTL, auto-blocking.
- **User permissions:** who can read packages via the proxy, and who can modify URLs, credentials, cache, or blocked state.

In the Nexus Repository 3 admin UI, navigate to **Settings → Repositories → Create Repository**, then choose the format and **proxy** type. Exact screens differ between Nexus Classic and Nexus One UI and across versions; the core principle remains configuring name, remote storage, blob store, and proxy settings.

### 5.2. Sample configurations by format

| Repository | Type / format | Sample remote storage | Client read URL |
| --- | --- | --- | --- |
| `maven-central-proxy` | Maven 2 / proxy | `https://repo.maven.apache.org/maven2/` | `https://nexus.example.internal/repository/maven-central-proxy/` |
| `npmjs-proxy` | npm / proxy | `https://registry.npmjs.org` | `https://nexus.example.internal/repository/npmjs-proxy/` |
| `dockerhub-proxy` | Docker / proxy | `https://registry-1.docker.io`, Docker Index = **Use Docker Hub** | Dedicated configured Docker registry endpoint |
| `maven-partner-proxy` | Maven 2 / proxy | Partner repository URL, possibly requiring auth | Via internal Maven group if appropriate |

**Do not treat the remote URL as the URL clients use.** The remote URL is accessed by **Nexus** from the server side. Clients download from the **Nexus proxy/group** URL. Verify outbound firewalls, DNS, corporate HTTP proxies, certificate chains, and Nexus server TLS policies when the remote is an external Internet service.

### 5.3. Practical configuration workflow

1. Create `maven-central-proxy` and select **Maven 2 (proxy)**.
2. Set `Remote storage` to the approved Maven Central URL and select a blob store.
3. Select version/layout policies matching the upstream; Maven Central typically uses Release with Strict layout.
4. Set cache ages and negative TTL based on needs and upstream capacity; enable auto-blocking to curb repeated requests during outages.
5. Save and verify repository status (online, available, auto-blocked, or unavailable).
6. If using a group, add the proxy to the Maven group alongside valid hosted repositories; control **member order** and package names.
7. Configure a Maven client to point to the group or proxy endpoint, resolve a known dependency, and repeat from a different runner.
8. Inspect logs, upstream requests, cache, and metadata to verify behavior; confirm client accounts hold least-privilege permissions.

**For npm:** Sonatype advises against changing the `Remote storage URL` of an active npm proxy because stale cached metadata/references can trigger `404` errors. When switching upstreams, create a new npm proxy and migrate group membership/client configs according to a migration plan.

### 5.4. Authenticated upstreams and internal certificates

If the remote requires credentials:

- Store credentials in the proxy's HTTP authentication settings and a secret management system; restrict who can view or edit them.
- Use a read-only upstream service account if supported.
- When remotes use an internal CA or custom certificates, configure the Sonatype-supported truststore rather than blindly disabling TLS verification.
- Distinguish `401` returned by upstream from `401` when clients call Nexus: these are two independent authentication realms.
- If the organization requires an outbound HTTP proxy, configure server-level network proxy settings via Nexus's supported mechanism; never blindly replace the remote URL with the HTTP proxy URL.

## 6. Maven: proxying dependencies through Nexus

### 6.1. Recommended model

```text
maven-releases       hosted   <- CI publishes internal releases
maven-snapshots      hosted   <- CI publishes internal snapshots
maven-central-proxy  proxy    <- Proxy to Maven Central
maven-public         group    <- Build endpoint reading the members above
```

In Maven, `settings.xml` can configure a mirror to route dependency requests through Nexus:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
```

Test run:

```bash
mvn -B -s settings.xml dependency:resolve
```

- `mirrorOf=*` redirects matching remote repository requests through the Nexus mirror. The group must include all permitted upstreams so plugins and dependencies resolve.
- If the group requires authentication, declare a `<server>` whose `id` matches `nexus-maven` in settings and inject credentials from CI secrets; never commit passwords.
- When running `mvn deploy`, internal artifacts must **publish to a Maven hosted repository** via `distributionManagement` and dedicated deploy credentials. A mirror is a **dependency read** configuration, not a publish destination.
- Use a real, valid package/version to test caching. Run multiple times with a **fresh client local repository** if you want to observe proxy behavior rather than hitting local `~/.m2/repository` cache.

### 6.2. Snapshots and metadata

Maven snapshots are a special case because `maven-metadata.xml` and snapshot coordinates update on each publish. If a proxy points to an **internal remote Nexus** publishing snapshots, metadata max age and negative cache can delay visibility for downstream pipelines. Tune TTL to match release cadence or purposefully invalidate after publish; also check how groups merge metadata.

Do not assume a release artifact changed simply because new metadata appeared; for releases, immutable versions and disabling arbitrary redeploys are far more reliable principles.

## 7. npm: package metadata and tarballs via proxy

### 7.1. Registry configuration for installation

Create `npmjs-proxy` pointing to `https://registry.npmjs.org` and an `npm-group` combining the proxy with `npm-hosted`. In the Node.js project:

```ini
# .npmrc used for download/install
registry=https://nexus.example.internal/repository/npm-group/
```

Then run:

```bash
npm ci
```

`npm ci` uses the lockfile and validates project constraints; combined with `integrity` hashes in the lockfile, it detects package content discrepancies. However, `resolved` fields in lockfiles may hardcode specific registry URLs, and registry/auth settings in the environment must remain compatible; do not assume changing `registry=...` alone rewrites every locked URL.

If projects use scoped internal packages like `@acme/*`, plan scope registry mappings, hosted repositories, and group member order to avoid name collisions with the public registry.

### 7.2. Metadata differs from tarballs

The npm client typically fetches **package metadata** to select versions/dist-tags, then downloads **tarballs**. Several situations can arise:

- New metadata has not refreshed, so npm does not see a recently released version even though the tarball exists upstream.
- A tarball is cached, but metadata points to stale or incompatible URLs, causing download failures.
- Metadata refreshed, but the new tarball is not cached yet, requiring Nexus to contact upstream.
- The client lockfile holds `resolved` URLs or local cache; changing Nexus TTL does not resolve client-side state.

When `404` occurs after an upstream changes URLs, Sonatype recommends creating a new npm proxy rather than editing the remote URL of an existing cached proxy. Separate migration steps and verify `npm ci` on a clean workspace before cutting over production.

### 7.3. Publishing internal npm packages

To release `@acme/client@1.0.0`, CI configures `publishConfig.registry` or `npm publish --registry` pointing to **npm hosted** with credentials limited to required publish permissions. The npm group/proxy serves as the read endpoint. An npm proxy cache should never be treated as a publishing mechanism for internal packages.

## 8. Docker: caching registry images and distinguishing tags vs. digests

A Docker proxy reduces repeated layer/manifest downloads from external registries when multiple runners share base images. The API differs from Maven/npm: Docker clients interact with a **registry endpoint**, and you cannot assume `/repository/docker-proxy/` works like a Maven/npm URL across all configurations.

### 8.1. Configuring a Docker Hub proxy

Example:

- Format/type: **Docker (proxy)**.
- Repository name: `dockerhub-proxy`.
- Remote storage: `https://registry-1.docker.io`.
- Docker Index: **Use Docker Hub**.
- Blob store: chosen backend.
- Client route: hostname, port connector, or path-based routing supported by your Nexus version.

Assuming a reverse proxy or connector maps `docker-proxy.example.internal` as the Docker pull endpoint:

```bash
docker login docker-proxy.example.internal
docker pull docker-proxy.example.internal/library/alpine:3.20
```

**This is a routing example**, and not every Nexus mapping preserves `library/...` identically; the image name used by the Docker client must match your actual connector/routing setup.

### 8.2. Tags can change; digests pin content

`alpine:3.20` is a **tag**. While many registries maintain stable tags, never assume tags are immutable. A digest formatted as `sha256:...` identifies exact manifest/image content; CI/CD pipelines should record digests of verified images.

Prefer referencing production images by approved digest, for example:

```text
docker-proxy.example.internal/library/alpine@sha256:<actual-digest>
```

The digest above is a placeholder, not a pullable hash. For multi-platform images, understand the difference between the index/manifest list digest and per-architecture manifest digests. Digest pinning does not replace provenance verification, signature checks, or CVE assessments.

### 8.3. Limits and failure modes

- Base images never pulled through Nexus will be unavailable when upstream is unreachable.
- Docker Hub enforces specific authentication, rate limits, and APIs; misconfigured Docker Index or credentials can fail even when DNS and TLS work.
- Docker proxy is a **pull** path. CI must push internal images to **Docker hosted** using a dedicated endpoint and write permissions.
- Caching metadata/manifests differs from caching layers: "having pulled an image once" does not guarantee every platform manifest or layer is cached.
- Registry HTTP settings, TLS certificates, and port routing must be exact, especially behind ingress or reverse proxies.

## 9. Caching during upstream unavailability

### 9.1. Auto-blocking and blocked states

Nexus includes **Auto Blocking** for proxies: when upstream becomes unreachable, Nexus temporarily stops sending requests to the remote and periodically retests per product behavior. While blocked, **already cached content can still be served**; uncached content cannot be retrieved from upstream.

Distinguish common repository statuses:

| Status / condition | Operational meaning | Action |
| --- | --- | --- |
| `Online - Remote Available` | Connected to upstream successfully | Check cache/TTL if clients still see stale versions |
| `Online - Ready to Connect` | Proxy ready but connectivity not yet confirmed in current cycle | Request a known artifact and observe status |
| `Online - Remote Auto Blocked and Unavailable` | Proxy auto-blocked because remote is unreachable | Inspect DNS, TLS, firewall, remote status, and retest interval |
| `Online - Remote Manually Blocked` | Admin manually blocked outbound connections | Confirm reason for block; cached assets may remain usable |
| `Online - Remote Unavailable` | Cannot connect, not yet/not auto-blocked | Check upstream connectivity/auth errors and logs |
| `Offline - Repository Offline` | Repository placed offline | Verify admin action; clients may be unable to read the repository |

Status labels may vary across UI versions. Never confuse **Nexus server online status** with **upstream availability**.

### 9.2. Scenario: two teams depending on one external repository

Team A downloaded `commons-lang3:3.14.0` through the proxy before Maven Central suffered an outage. Team B needs `commons-lang3:3.13.0`, which was never pulled through the proxy, and its Maven runner has an empty local cache.

In many cases, Team A continues reading its cached version; Team B fails because Nexus must query upstream for the uncached version. **A proxy cache is not a backup or a full offline mirror of the upstream repository**. If building completely offline without Internet access is required, plan to prefetch/warm caches for approved dependencies, validate via offline build tests, and maintain appropriate internal storage/distribution.

### 9.3. Policies for reproducible builds

To reduce point-in-time dependence on upstreams:

1. Pin dependency versions and image digests to the extent supported by each ecosystem.
2. Use lockfiles and integrity/checksum checks; avoid `latest` or unconstrained version ranges in releases.
3. Govern permitted upstream sources through controlled proxies and groups.
4. Store release builds in **hosted** and record provenance, SBOMs, and test results.
5. Maintain retention for release/rollback artifacts; consider keeping critical dependencies that must survive upstream deprecation.
6. Test builds and restores from caches/backends under restricted network conditions, documenting limits.

## 10. Security and supply-chain governance via proxy

### 10.1. Proxies increase control but do not automatically scan for malware

A Nexus proxy gives an organization a centralized control point to manage access endpoints and cache dependencies, eliminating direct Internet connections from hundreds of runners. This supports version tracking, role controls, access auditing, and integration with inspection services **when configured**.

**Caching does not make upstream packages trustworthy.** If an upstream is compromised or a public package contains malware, proxying does not inherently detect or block it. Complementary controls include dependency review, SCA/vulnerability scanning, SBOM generation, version/digest pinning, signature/provenance verification, and post-release vulnerability monitoring.

### 10.2. Least-privilege access and identity separation

- **Client → Nexus:** developer workstations and CI runners need **read/browse** access scoped to appropriate repositories/groups per policy. Never grant admin privileges to build accounts.
- **Nexus → Upstream:** when private remotes require authentication, use a dedicated read-only upstream credential protected inside Nexus.
- **CI → Hosted:** internal publishing accounts need deploy rights only to specific hosted repositories. Avoid reusing upload credentials for public dependency downloads when unnecessary.
- **Admin:** restrict permissions to modify remote URLs, blob stores, cache settings, cleanup, and roles; these changes have wide blast radius.

### 10.3. Repository Firewall and quarantined components

In deployments **with Sonatype Repository Firewall configured**, a newly requested proxy component can be evaluated against policy and placed in **quarantine**, preventing clients from downloading it until review/waiver workflows complete. This capability depends on edition/licensing and integration; base Nexus Repository does not provide it by default.

Do not assume every `403` means misconfigured permissions. With Firewall enabled, a policy-violating package can be blocked even when the client account holds repository read privileges. Inspect evaluation results and quarantine logs when the service is active; waiving a policy violation is a tracked risk-acceptance decision, not routine technical troubleshooting.

### 10.4. Dependency confusion and colliding names

When `maven-public` or `npm-group` combines internal hosted repositories with public proxies, packages sharing names/versions across members can resolve unexpectedly depending on order and format rules. Practices to apply:

- Use organization-owned namespaces/scopes, such as Maven `com.acme` or npm `@acme`.
- Restrict upstream sources added to groups; govern member order and routing rules where available.
- Pin dependencies and verify content/origin in pipelines.
- Control internal hosted publish permissions and reserve public package names where warranted.

**Group order is part of the design**, not a standalone security defense against dependency confusion.

## 11. Capacity, performance, retention, and backup

### 11.1. Why caches grow over time

Every time a project downloads a new version or Docker pulls uncached layers, the blob store grows. Metadata, indexes, logs, and background tasks also consume space. As pipelines pull various versions, proxy caches keep expanding even if current code no longer references older packages.

Operational metrics to monitor:

| Metric category | Questions to answer |
| --- | --- |
| Blob store usage and disk/inodes | Is the cache approaching storage budgets, and how fast is it growing? |
| Request counts / cache indicators, upstream traffic | Is upstream load decreasing, or are misses/refreshes abnormally high? |
| Download/publish latency and HTTP errors | Is slowness caused by Nexus, network, upstream, or client caches? |
| Proxy status: blocked/available/offline | Is upstream reachable and permitted? |
| Scheduled task failures | Are cleanup/compact/reconcile tasks running properly for this version/backend? |
| CPU, RAM, I/O, database latency | Are cache hits still slow due to backend bottlenecks? |

Not every edition/version exposes a direct cache hit-rate metric. Where unavailable, correlate access logs, client requests, upstream traffic, and observability tools rather than inferring a hit rate from build counts.

### 11.2. Cleanup policies vs. cache invalidation

| Action | Purpose | Use to fix "just published but client still sees 404"? |
| --- | --- | --- |
| **Invalidate Cache** | Marks metadata/component cache stale and clears negative cache so next request checks upstream | **Potentially**, after verifying root cause |
| **Cleanup Policy + task** | Identifies and removes cached artifacts no longer needed per policy | **No**; this is lifecycle/capacity management |
| **Blob compaction / space reclamation** | Reclaims logically deleted bytes per supported storage backend | **No**; storage maintenance task |
| **Rebuild search index** | Repairs/syncs UI/API search results with repository data | **No** for fetching newly published uncached versions |
| **Delete entire repository/cache** | High-impact change that loses cached data and causes upstream spikes | Not appropriate for normal TTL issues |

**Cache invalidation does not delete stored assets** and does not trigger a "re-download everything" job. To reclaim disk space, configure cleanup policies and appropriate storage tasks; logical deletion does not always immediately free physical disk space.

### 11.3. Should proxies be backed up?

Although proxies are caches and in principle many artifacts can be re-fetched from remotes, enterprise operations face three risks:

1. An upstream deletes/yanks a component, migrates registries, or shuts down; the cached copy may be the last usable artifact.
2. Losing the cache forces many pipelines to re-download simultaneously, causing traffic spikes, rate-limiting, and slow recovery.
3. Metadata and blobs must stay consistent; partial restores can show packages in the UI while downloads fail.

Backup policies must distinguish **authoritative hosted artifacts owned by the organization** from **proxy caches that may or may not be reproducible**. Design retention and backups for dependencies critical to rollbacks or offline builds. For external databases/blob stores, back them up consistently alongside Nexus state via supported procedures; never manually edit blobs or databases.

## 12. Error scenarios and investigation guide

| Symptom | Likely cause | Priority action |
| --- | --- | --- |
| `404` right after upstream publishes package | Negative cache TTL active, stale metadata/group, wrong URL/version | Confirm package exists upstream, check TTL, invalidate exact repository, test clean client cache |
| `404` only on npm after changing remote URL | Old npm proxy metadata/tarball URLs incompatible with new remote | Create a new npm proxy per Sonatype guidance and run a verified group/client migration |
| `401 Unauthorized` from Nexus | Missing/invalid client credentials, auth realm, endpoint | Check client account and read privileges; never print tokens to logs |
| `401/403` when Nexus queries remote | Expired upstream credentials, insufficient permissions, or upstream policy | Check remote auth, TLS, allowlists, and logs |
| `403` on a specific package | Missing privilege or Repository Firewall quarantine | Use logs and reports to distinguish permission denial from policy quarantine |
| `429 Too Many Requests` | Upstream rate limit or token/quota exhaustion | Reduce excessive refreshes, check Docker Hub/npm quotas, stagger concurrent jobs |
| `502/503/504` or timeout | DNS, TLS, outbound proxy, firewall, or upstream outage | Verify Nexus → upstream path, online/blocked status, logs, and timeouts |
| Remote auto-blocked | System detected upstream unavailability | Check connectivity and retest mechanism; fix root cause instead of hastily disabling auto-blocking |
| New Maven snapshot not appearing | Metadata TTL, negative cache, or group metadata merge | Verify remote directly, check proxy/group TTLs, selectively invalidate, review version release notes |
| Docker base image pull fails | Docker index, registry route, auth/TLS, uncached tag/manifest | Check connector/path routing, remote Docker Index, digest, platform, and logs |
| Cache hits are still slow | Disk I/O, DB/metadata, server overload, Nexus → client network | Measure each hop, storage latency, CPU/RAM, concurrency, and client caching |
| Disk stays full after cleanup | Logical deletion without blob compaction, log growth, or other full backend | Check supported cleanup/compaction tasks and storage usage |
| Client misses new version even though proxy has it | Local Maven/npm/Gradle cache, lockfile, dist-tag, group metadata | Test from clean client cache, inspect `resolved`/index/metadata and group member order |

### Ordered troubleshooting workflow

1. **Reproduce with exact coordinates:** package name, version, client URL, repo/group, timestamp, and HTTP status.
2. **Verify upstream:** does the artifact exist upstream? What does upstream return from Nexus's network?
3. **Verify Nexus proxy:** online/auto-blocked/blocked status, remote URL, TLS/auth, cache/negative TTL, request logs.
4. **Verify group:** members, order, metadata, and any version collision between hosted and proxy.
5. **Verify client:** Maven local cache, npm lockfile/`resolved`, Docker tag/digest, and registry route.
6. **Take the smallest corrective action:** fix auth/routing or invalidate the targeted cache; avoid manually deleting repositories or metadata.
7. **Monitor after fixing:** confirm an initial successful request and subsequent hit; review logs, metrics, and upstream impact.

## 13. Lab exercise: building a Maven proxy and observing cache behavior

**Prerequisites:** A lab/learning Nexus Repository 3 instance, repository administration privileges, outbound connectivity to Maven Central, a machine with Maven installed, and sufficient storage. Examples use `nexus.example.internal`; replace with your real URL.

### Part A — Create proxy and group

1. Go to **Settings → Repositories → Create Repository → maven2 (proxy)**.
2. Name it `maven-central-proxy`, set Remote storage to `https://repo.maven.apache.org/maven2/`, and pick a blob store and appropriate version/layout policies.
3. Record initial Maximum Component Age, Maximum Metadata Age, and Not Found Cache TTL; in the lab you can use `1440`/`60`/`30` minutes to observe behavior, verifying version-specific behavior.
4. Create a Maven group `maven-public` and add `maven-central-proxy` as a member alongside any internal hosted repositories.
5. Verify the proxy status allows remote connections.

### Part B — Resolve dependencies through Nexus

Create a small Maven project or use an existing one declaring `org.apache.commons:commons-lang3:3.14.0`. Use `settings.xml` from Section 6 to point the client to `maven-public`.

```bash
mvn -B -s settings.xml dependency:resolve
```

Record client logs, Nexus HTTP requests (if logging/observability is enabled), and components visible in Browse. Run a second time with a **clean Maven local repository** if you want to observe an independent Nexus request; reusing `~/.m2` lets Maven satisfy the build locally without hitting Nexus.

### Part C — Observe negative caching

Request a non-existent coordinate, such as `com.acme.training:nonexistent-demo:0.0.0-lab`, and observe `404` responses during the negative TTL window. Never use a coordinate name that might genuinely appear on a public registry for lab testing. After invalidating cache, verify via appropriate logs whether the subsequent request queries upstream again.

**Note:** do not invalidate caches on shared production proxies purely for practice. Invalidation can trigger traffic spikes to remotes when multiple clients simultaneously re-fetch dependencies.

### Part D — Controlled upstream outage test

In the lab environment, temporarily block upstream connectivity or use an isolated test proxy. Compare two requests:

- An artifact already cached and eligible to serve.
- An artifact never requested through the proxy.

Observe results and auto-blocking status, then restore connectivity. Document **which conditions allow cache serving and which remain upstream-dependent**. Never test by altering DNS/firewall rules on a production Nexus instance.

### Result table to submit

| Test request | Client local cache | Expected Nexus cache | Result | Takeaway |
| --- | --- | --- | --- | --- |
| Valid dependency, first run | Clean | Miss | Fill after testing | When upstream is contacted |
| Valid dependency, second run | Clean | Hit or revalidate per TTL | Fill after testing | Nexus cache vs. client cache |
| Non-existent dependency, repeated | Clean | Negative cache | Fill after testing | Why `404` can be cached |
| Cached artifact during upstream failure | Clean | Available | Fill after testing | Depends on cache, auto-block, and TTL state |
| Uncached artifact during upstream failure | Clean | Unavailable | Fill after testing | Proxy limits when offline |

## 14. CI/CD application scenarios

### Scenario 1: Newly published npm release not visible

The UI team publishes `@acme/design-kit@2.3.0` to an upstream registry at 14:05. A pipeline reading through the npm proxy still gets `404` at 14:07. Negative TTL is 30 minutes.

**Analysis:** verify the package upstream and check the endpoint; if present upstream, inspect negative cache, metadata cache, and group settings. Controlled invalidation of the specific proxy/group allows the next request to check remote; also check npm lockfiles and client caches. If the package belongs internally to the organization, evaluate publishing to a **hosted repository** rather than indirectly through an external registry.

### Scenario 2: Docker Hub rate-limiting during peak build hours

Dozens of runners simultaneously pull base images from Docker Hub. Nexus Docker proxy is configured, yet builds keep contacting remote frequently and returning `429`.

**Analysis:** verify all runners actually use the Nexus registry endpoint; check routing/image names, metadata cache, tag/digest and platform variations, and upstream credentials/quotas. Caching layers via proxy reduces repeat pulls, but differing tags, digests, or platforms increase misses. Combine digest pinning, build staggering, and valid upstream credentials; never assume raising `Max Component Age` alone solves quota exhaustion.

### Scenario 3: Maven pipeline loses dependencies during an upstream network outage

Nexus remains reachable from Jenkins, but a partner repository goes down. Dependency `partner-sdk:1.2.0` was previously pulled through the proxy; `partner-sdk:1.3.0` was not.

**Analysis:** check cached state per version and remote blocked status. Version `1.2.0` may remain usable; uncached `1.3.0` may fail resolution. To improve build/rollback independence from upstream outages, plan retention for critical versions, provenance approvals, and recovery testing from internal storage.

## 15. Checklist for a shared proxy repository

- [ ] **Correct format and URL:** Maven/npm/Docker proxy pointing to an organization-approved official remote.
- [ ] **Verified network path:** DNS, outbound firewall/HTTP proxy, TLS trust, certificates, and upstream credentials verified from the Nexus server.
- [ ] **Clear blob store:** capacity, I/O, cleanup, retention, and backups planned per requirements.
- [ ] **Understood cache ages:** component, metadata, and negative TTLs distinguished; unit in minutes and rationale documented.
- [ ] **Observed auto-blocking:** alerting on remote unavailable and clarity on what cached content remains servable.
- [ ] **Well-designed group:** same-format members, intentional order, internal namespaces protected against public collisions.
- [ ] **Proper client config:** Maven mirrors, npm registry/lockfiles, Docker connectors/registry routes; tested on clean client caches.
- [ ] **Separated publishing:** CI pushes internal artifacts to hosted; proxy serves upstream content only.
- [ ] **Least-privilege permissions:** client read identities and upstream read identities separated; admin/publish restricted.
- [ ] **Dependency governance:** SCA/SBOM, checksums/digests, policies/quarantine applied where licensed and integrated.
- [ ] **Real observability:** request logs, 4xx/5xx errors, upstream quotas, disk/DB/I/O, cleanup tasks, and download latency.
- [ ] **Upstream outage plan:** cache limits understood, offline/recovery paths tested for critical dependencies.
- [ ] **Stale/404 runbook:** check upstream → negative/metadata cache → group → client cache before invalidating.
- [ ] **No manual blob/database edits:** use Nexus-supported UI/API and scheduled tasks only.

## 16. Official references

Consult current Sonatype Nexus Repository documentation to verify version/edition-specific configuration fields:

1. [Repository Types](https://help.sonatype.com/en/repository-types.html) — proxy, hosted, group concepts; cache flow; component/metadata age.
2. [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — remote storage, auto-blocking, Maximum Component Age, Maximum Metadata Age, and Negative Cache TTL.
3. [Repository Actions](https://help.sonatype.com/en/repository-actions.html) — Invalidate Cache, negative cache, indexing, and administrative actions.
4. [Maven Repositories](https://help.sonatype.com/en/maven-repositories.html) — Maven Central proxy, version/layout policies, hosted and group.
5. [Configuring npm](https://help.sonatype.com/en/configuring-npm.html) and [npm Registry](https://help.sonatype.com/en/npm-registry.html) — registry configuration, npm groups, notes on changing remote URLs.
6. [Proxy Repository for Docker](https://help.sonatype.com/en/proxy-repository-for-docker.html) — Docker Hub remote storage, Docker Index, and routing.
7. [Repository Management](https://help.sonatype.com/en/repository-management.html) — repository status, endpoints, blob stores.
8. [Firewall Quarantine](https://help.sonatype.com/en/firewall-quarantine.html) — how policy/quarantine works with appropriate products and licenses.

## 17. Summary

A proxy repository turns Nexus into a centrally managed access point for dependencies and images: it **fetches upstream content on demand**, **caches it for reuse**, **enforces TTL/negative cache policies**, and **reduces external network reliance** across pipelines. Practical value comes from configuring formats and remotes properly, understanding cache boundaries, separating hosted publishing from proxy downloads, and applying appropriate security controls.

When a build fails, distinguish between **upstream lacking the artifact**, **Nexus holding stale metadata or negative cache**, **a blocked proxy**, **group misrouting**, or **client-side caching**. Identifying the exact failing layer restores builds faster and avoids disrupting other teams sharing the artifact platform.
