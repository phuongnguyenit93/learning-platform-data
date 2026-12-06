# Distinguishing a Proxy Cache from a Full Upstream Mirror

> **Chapter:** Proxy and Cache. **Module:** `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS` — learn to operate Sonatype Nexus Repository to distribute Maven, npm, and Docker artifacts using hosted/proxy/group repositories, CI/CD integration, storage, permissions, backups, and incident handling.

## 1. Why Does This Distinction Matter?

A team deploys Sonatype Nexus Repository internally, creates `maven-central-proxy` pointing to Maven Central, and announces: “From now on the company has a **full copy of Maven Central**. Even if the Internet goes down, every Java dependency will still download.” That is a **false assumption** that can cause major build or environment-recovery failures.

**A Nexus proxy repository is fundamentally an on-demand cache:** when a client requests an artifact, Nexus checks its cache; if absent, Nexus queries the upstream repository, receives the data, stores it locally, and returns it to the client. It **does not automatically download every package and version** in the upstream merely because a proxy URL was configured. Content never requested yet may be completely absent from the Nexus server.

For example, if a team only downloaded `org.slf4j:slf4j-api:2.0.16`, Nexus caches those corresponding files—which does not prove it cached every version of `org.slf4j:slf4j-api`, all other Maven Central dependencies, or the metadata needed for every query type.

**Lesson goal:** learners verify “what is actually cached,” understand when upstream access is required, and select the right solution when business requirements demand offline builds, multi-region distribution, or disaster recovery.

After this lesson, learners will be able to:

1. Compare proxy caches, hosted repos, group repositories, full mirrors, content replication, and backups.
2. Explain cache misses, cache hits, metadata TTL, component TTL, and negative cache (404).
3. Verify with Maven, npm, and Docker that “downloaded once” **is not** “holds the entire upstream repository.”
4. Evaluate impact when upstream slows down or disconnects, when a new version appears, or when upstream content changes.
5. Design cache warming around fixed dependency sets, monitor cache effectiveness, and write CI/CD runbooks.

## 2. Actual Retrieval Model: On-Demand

```mermaid
flowchart TD
    C["Maven / npm / Docker client"] --> G["Nexus group repository"]
    G --> P["Nexus proxy repository"]
    P --> Q{"Content cached and valid?"}
    Q -- "Yes" --> H["Serve from local cache"]
    Q -- "Absent / needs upstream check" --> U["Remote registry (upstream)"]
    U --> E{"Upstream has content?"}
    E -- "Yes" --> S["Nexus fetches, caches, and returns to client"]
    E -- "No (404)" --> N["Negative cache: remember Not Found per TTL"]
    S --> C
    H --> C
    N --> C
```

Production systems also enforce authentication, authorization, format-specific metadata rules, cache validation, and upstream blocking policies. This diagram illustrates the **core idea**: content enters the cache **upon an eligible request**, not via a job that automatically syncs the whole upstream.

### 2.1. Cache Layers to Distinguish

| Layer | Managed By | What Is Cached? | Key Limitation to Remember |
| --- | --- | --- | --- |
| Maven/Gradle local cache | Client or CI runner | Resolved artifacts, POMs, module metadata | Builds from this cache can pass even when Nexus is down |
| npm local cache | npm client/runner | Tarballs and metadata per npm mechanics | Does not prove the matching tarball resides on Nexus |
| Docker image cache | Docker Engine/container runtime | Pulled image layers/manifests | Another node or CPU architecture may lack layers |
| **Nexus proxy cache** | Nexus Repository | Artifacts and metadata previously requested from an upstream | Does not cover every upstream artifact or version |
| Upstream/CDN cache | Registry provider | Content cached at CDN edges | Outside your organization's ownership or backup policy |

Running a Maven build on a developer machine with a full `~/.m2/repository` might send **zero requests to Nexus**. To measure server caching, use a runner with a clean isolated local cache and inspect Nexus request logs or upstream metrics.

### 2.2. Lifecycle of an Artifact Passing Through a Proxy

1. **Unrequested:** `maven-central-proxy` exists, yet does not hold `com.google.guava:guava:33.2.1-jre`. That is a **cache miss**.
2. **Client queries:** Maven requests from `maven-public`; Nexus routes through `maven-central-proxy` when prior members do not match.
3. **Upstream returns data:** the proxy fetches required assets, writes them to the blob store and metadata, and serves the client.
4. **Another client requests the same content:** if cache policy still considers it valid, Nexus serves from local storage, saving bandwidth and network reliance.
5. **TTL expires:** Nexus may recheck upstream to detect version or metadata updates. TTL expiration **does not delete cached binaries**.
6. **Cleanup:** unused artifacts may be purged per retention rules, shrinking the cache; the next access may need to re-fetch them.

A proxy repository is **not the system of record** for upstream-owned content. If your organization builds and publishes an internal package, **hosted** is the authoritative target; proxies are gateways/caches for external content.

## 3. Comparing Proxy Cache vs. Full Mirror

In daily work, the word “mirror” is sometimes used loosely: a **Maven mirror** is a client URL rewrite rule; a **Nexus proxy** is an on-demand caching proxy; a **full mirror** is a replica maintained against an explicit coverage target. Do not treat these terms as synonyms.

| Criterion | Typical Nexus Proxy Cache | Full Upstream Mirror |
| --- | --- | --- |
| How content enters | On client demand | Via bulk sync/replication covering the entire source scope |
| Initial contents | Usually empty or minimal | Requires copying the full committed scope upfront |
| Guarantees every version available? | **No**; only items downloaded/cached and not yet cleaned up | Only after defining scope, syncing, and verifying completeness |
| Upstream releases new version | Typically noticed only upon client query or metadata refresh | Requires change-sync pipeline and latency bounds |
| Upstream loses connectivity | Some cached items remain servable; uncached items fail | Can serve the entire synced scope if mirror and metadata stay up |
| Storage and bandwidth | Grows only with accessed content | Can be huge, storing many never-used items |
| Licensing and upstream policy | Follows access terms, rate limits, and distribution rules | Must verify bulk-copying and redistribution rights separately |
| Role in DR | Cache cushions outages to a **limited** extent | Even a full content copy **is not equivalent to config/DB backups and DR** |
| Measuring completeness | Test each required artifact set | Compare manifests/counts/digests across versions/snapshots/architectures |

Example: an upstream holds one million packages, while 30 company pipelines use only 850 package versions. The Nexus proxy holds roughly **those 850 accessed items**, not one million. Even within those 850, unrequested metadata, classifiers, architectures, or layers may still be absent. Counts are illustrative, **not technical limits of Nexus**.

### 3.1. Hosted, Group, and Proxy Do Not Replace One Another

| Repository Type | Meaning | Proper Usage |
| --- | --- | --- |
| **Hosted** | Nexus directly stores artifacts published by the organization | `maven-releases`, `npm-hosted`, `docker-hosted` |
| **Proxy** | Nexus queries external registries and caches on demand | `maven-central-proxy`, `npmjs-proxy`, `dockerhub-proxy` |
| **Group** | Unified read endpoint combining multiple same-format repositories | `maven-public`, `npm-group`, `docker-group` |

A group combining proxy and hosted **does not turn the proxy into a full mirror**. If an artifact is absent from both hosted and proxy cache, Nexus must still contact upstream. Groups are also not backups of their members' contents.

## 4. TTL: Even Cached Items May Need Upstream Checks

Cache settings on a **proxy repository** affect when Nexus rechecks the source. Sonatype defines them in **minutes**, and values must be interpreted in your exact version and format.

| Configuration | Mechanism | Illustrative / Documented Default |
| --- | --- | --- |
| **Maximum Component Age** | Minutes before Nexus checks whether a cached component changed remotely | Commonly **1440 minutes (24 hours)** |
| **Maximum Metadata Age** | Minutes Nexus retains metadata (version lists, indexes) before checking updates | Per policy; specified in **minutes** |
| **Negative Cache / Not Found Cache TTL** | Minutes Nexus remembers an upstream “artifact absent” result | Commonly **1440 minutes (24 hours)** |
| **Blocked** | Prevents the proxy from sending outbound requests to remote | Existing cache may still be readable per state/policy |
| **Auto Blocking Enabled** | When remote is unhealthy, Nexus pauses new remote calls and probes periodically | Cached content remains servable; missing items do not magically appear |

Special note: per Sonatype docs, for **component metadata**, Nexus uses the **greater** of Maximum Component Age and Maximum Metadata Age when deciding to recheck. Thus lowering one parameter alone may not refresh metadata immediately if the other remains large.

### 4.1. What Do `0` and `-1` Mean?

- **Maximum Component Age = 0**: Nexus checks for upstream changes on every applicable request. This increases traffic and upstream dependence; it does **not** download the entire upstream repo.
- **Maximum Component Age = -1**: disables rechecking already-cached components under this mechanism. Useful when upstream is truly immutable, though it keeps stale copies if the source allows redeployments.
- **Maximum Metadata Age**: tune according to format behavior and version guidance; do not assume `-1` means the exact same thing across all fields.
- **Negative Cache**: setting TTL too long keeps returning 404 after a new version publishes; disabling or cutting it too low spikes futile requests and risks upstream rate limits.

**TTL is not retention.** TTL governs **freshness** revalidation; cleanup/retention governs **content deletion**. A file past its TTL still consumes disk. Conversely, a file deleted by cleanup must be re-fetched even if metadata cache hasn't expired.

### 4.2. Example: Negative Cache Causing “Published Yet Still 404”

1. At 09:00, a client requests `com.acme:pricing-core:2.0.0` via a proxy pointing to an internal upstream; upstream lacks it and returns 404.
2. The proxy caches “Not Found” for a 24-hour TTL.
3. At 09:10, a pipeline publishes `2.0.0` to the hosted upstream.
4. At 09:15, the client retries **through the proxy** and may still receive 404 from negative cache, even though querying the hosted repo directly shows the artifact.
5. Only after TTL expiration or an approved **Invalidate Cache** does the next query recheck upstream and retrieve the artifact.

In a lab, you can pre-configure a short TTL for quick observation. In production, never drop all negative caches to 0 just to “fix” one package: evaluate publish cadence, rate limits, and upstream behavior.

## 5. Invalidate Cache Is Neither Full Re-Download Nor Cache Deletion

In Nexus, a repository's **Invalidate Cache** action expires cache-age timers and clears **negative cache**; on subsequent requests, Nexus rechecks the remote per policy. Per Sonatype documentation, this action **does not re-download all components and does not delete cached component data**.

| Action | What It Does | What It Does Not Do |
| --- | --- | --- |
| **Invalidate Cache** | Expires metadata/component cache age, clears Not Found cache; next requests refresh as needed | Does not prefetch the whole upstream; does not delete cached binaries |
| **Rebuild Index** | Synchronizes repository contents with the **search index** | Does not download upstream artifacts; does not restore the blob store |
| **Cleanup policy** | Selects and deletes components/assets matching rules | Does not ensure cache covers the entire upstream |
| **Compact blob store** | Reclaims soft-deleted space per backend/task support | Does not build mirrors or fetch new remote content |
| **Content replication** | Subject to licensing/architecture, pre-fetches newly published content across configured instances | Does not replicate all config/databases or provide full DR |

**Correct order for stale metadata errors:** verify the artifact exists upstream → inspect proxy URL/negative cache and TTL → run Invalidate Cache on the exact repo if justified → re-query via a clean client → inspect logs. Never click **Rebuild Index** or delete components merely because one client gets `404`.

Note that invalidating a **group repository** can cascade to member repositories; check exact blast radius in your version's docs and change policy. Prefer targeting only the relevant repository when possible to avoid outbound traffic spikes.

## 6. Maven Example: Cached vs. Never-Requested Dependencies

Suppose Nexus has:

```text
maven-public           (group)
  |- maven-releases     (hosted, internal)
  |- maven-central-proxy (proxy -> https://repo.maven.apache.org/maven2/)
```

Maven users/CI configure `settings.xml` to mirror to `maven-public`:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <url>https://nexus.example.internal/repository/maven-public/</url>
      <mirrorOf>external:*</mirrorOf>
    </mirror>
  </mirrors>
</settings>
```

If Nexus requires login, add `<server><id>nexus-maven-public</id>` with a **read-only** credential under `<servers>` matching the mirror ID; use a secret manager and never commit tokens to source control.

### 6.1. Warming One Chosen Dependency

In a lab with upstream connectivity and configured Maven/Nexus, use a **dedicated** local cache to force Maven to send actual requests:

```bash
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/maven-cache-probe-A \
  dependency:get \
  -Dartifact=org.slf4j:slf4j-api:2.0.16 \
  -Dtransitive=false
```

Expected outcome: Maven downloads the matching POM/JAR through Nexus; `maven-central-proxy` caches the requested assets. Confirm in **Nexus Browse/Repository** and request logs or metrics rather than relying solely on build exit code.

Next, create a second clean local cache and repeat to observe a cache hit:

```bash
mvn -B -s ./ci-settings.xml \
  -Dmaven.repo.local=/tmp/maven-cache-probe-B \
  dependency:get \
  -Dartifact=org.slf4j:slf4j-api:2.0.16 \
  -Dtransitive=false
```

When cache conditions permit, Nexus serves from its local cache; metadata/remote conditional checks may still occur per TTL. The second run uses a **different client cache** to avoid mistaking runner Maven cache for Nexus cache.

### 6.2. Testing Never-Accessed Content

Pick Maven coordinates that **truly exist upstream yet have never been pulled through the proxy** in the lab (confirm on the source first by an appropriate method). When **disconnecting upstream in the lab only** or setting `Blocked` on the lab proxy, try fetching those coordinates with a clean Maven cache. Even if Nexus already holds thousands of other artifacts, the **uncached** coordinates cannot be guaranteed to download.

Do not jump to conclusions from arbitrary errors: `401/403` may be RBAC; `404` may be bad coordinates or negative cache; `5xx` may be an unavailable upstream/storage fault. To prove a proxy is not a full mirror, first prove the artifact genuinely exists at the origin with matching format, version, and endpoint.

### 6.3. Dynamic Versions and SNAPSHOTs Depend Even More on Metadata

For Maven `1.5.0-SNAPSHOT` or version ranges, clients need fresh metadata to know which snapshot build/version is current. A proxy may cache an old POM/JAR while remaining **unaware** of newer snapshots if metadata has not refreshed or upstream is unreachable. Pin release versions for production builds and record full dependency manifests/lockfiles; never use `LATEST`, broad version ranges, or floating SNAPSHOTs assuming proxy cache guarantees reproducible builds.

## 7. npm: Metadata, Tarballs, and Lockfiles Are Three Checkpoints

A Nexus npm proxy does not automatically hold “every version of a package” just because a client ran `npm view <package>`. Package metadata may be cached while individual version tarballs are fetched only when that exact version is installed or packed.

Example:

```bash
# Requires an npm group: npm-hosted + npmjs-proxy.
npm view lodash version \
  --registry=https://nexus.example.internal/repository/npm-group/

# Download a specific version tarball via Nexus.
npm pack lodash@4.17.21 \
  --registry=https://nexus.example.internal/repository/npm-group/ \
  --pack-destination /tmp
```

`npm view` typically checks metadata. `npm pack` downloads the tarball and thereby warms that asset—yet only for that exact package/version. If transitive dependencies were never installed, running `npm pack` on one package **does not mean** the full dependency graph is cached for offline `npm ci`.

### Common Pitfalls

1. `package-lock.json` contains `resolved` and `integrity` fields; `resolved` URLs may point to an older registry. Passing `--registry` alone does not always route every tarball through Nexus. Audit lockfiles and client settings.
2. npm metadata caches under its own TTL; a newly published upstream version missing from proxy responses may involve metadata/negative caching.
3. An npm build passing via **npm client cache** does not prove Nexus cached the tarballs.
4. Distinguish `npm-hosted` (where the org publishes internal packages) from `npmjs-proxy` (caching the public npm registry); `npm-group` only aggregates queries.
5. If authentication is required, issue credentials scoped to the group/proxy endpoint; never print auth tokens from `.npmrc` into logs.

**A meaningful offline test:** on a clean runner, warm the entire dependency tree from a locked `package-lock.json` via Nexus, then re-install on another clean host while **only upstream** is disconnected. If the pipeline fails on an unwarmed package/tarball, that demonstrates cache boundaries rather than abnormal behavior.

## 8. Docker: Caching One Tag Does Not Mirror All Images

A Nexus Docker proxy caches manifests and layers accessed via the Docker Registry API. A tag like `busybox:1.36` can reference a manifest list/image index pointing to multiple architecture-specific manifests and layers. An `amd64` node pulling cleanly **does not guarantee** layers for `arm64` or other tags/versions are cached.

```mermaid
flowchart TD
    CL["docker pull by tag"] --> DP["Nexus Docker proxy"]
    DP --> IM["Manifest / image index"]
    IM --> AR["Per-architecture manifests"]
    AR --> L["Requested layer blobs"]
    L --> C["Only requested bytes are cached"]
```

On Nexus 3.83+ with **path-based routing** configured and valid certificates, an image reference might look like:

```bash
docker login nexus.example.internal
docker pull nexus.example.internal/dockerhub-proxy/library/busybox:1.36

# Inspect digest of the pulled image.
docker image inspect \
  nexus.example.internal/dockerhub-proxy/library/busybox:1.36 \
  --format '{{json .RepoDigests}}'
```

This example **does not work automatically merely by creating a Docker proxy**: proper routing/TLS and Docker Hub mapping must be configured. With port/subdomain connectors, image syntax differs. Never pass Maven/npm-style `/repository/dockerhub-proxy/` paths as a Docker registry URL unless dedicated rewrite/routing rules are configured.

### Tags, Digests, and Caching

| Entity | Nature | Risk If Relying Only on Proxy |
| --- | --- | --- |
| Tag `busybox:1.36` | Reference name upstream can reassign per policy | Same tag name can resolve to different digests over time |
| Manifest/image index digest | Content-addressed hash identifier | If target architecture manifest is uncached, offline pulls fail |
| Layer digest | Identifies one layer blob | Nexus stores only layers actually requested/downloaded |
| Multi-platform image | Collection of per-arch manifests/layers | Warming `amd64` does not warm `arm64` |

For production, record approved digests and prefer deploying via `image@sha256:<digest>` where policy permits. When testing cache coverage, test every required architecture, not just one tag on one workstation. Artifact/image cleanup must account for manifests/layers still referenced by digests at runtime.

## 9. What Happens If the Upstream Loses Connectivity?

This is the clearest test separating **caching** from **full replication**.

| Scenario | What Can a Typical Proxy Cache Do? | What Is Not Guaranteed |
| --- | --- | --- |
| Upstream reachable; artifact uncached | Fetches from remote, caches, and returns to client | Low latency like a cache hit |
| Upstream reachable; cache valid | Serves from cache per policy | Entire dependency tree already cached |
| Upstream down; artifact cached | Under Nexus-permitted conditions, can still serve cached bytes (especially with auto-block/blocked) | Metadata or fresh validation checks may not always succeed |
| Upstream down; artifact uncached | Cannot retrieve bytes from remote | Cannot conjure nonexistent data into an artifact |
| Upstream down; client needs new snapshot/version | May serve previously cached copy if metadata/URL/policy permit | Cannot discover or download unretrieved remote builds |
| Proxy ran cleanup or incomplete restore | May need to re-fetch | Offline availability even if previously downloaded once |
| Company's own Nexus/DB/blob store down | Clients may retain local Maven/npm/Docker caches | Proxy cannot serve while the instance/endpoint is unavailable |

**Auto Blocking Enabled** in Nexus pauses upstream calls when a remote is unavailable; Sonatype documents that cached content continues to be served. This optimizes away repeated calls to a failing source—**it is not a tool that converts a proxy into a full replica**. Binary availability still depends on actual state, backend storage, metadata, and client queries. Validate with lab outage tests on specific artifacts.

If the goal is “all dependencies needed by 15 services must still build during an outage,” state that requirement explicitly and test the **exact dependency list, plugins, runtime architectures, and lockfiles**, rather than claiming “Maven Central is fully mirrored.”

## 10. Content Replication: Proactive Cache Warming, Still Neither Full Mirror Nor DR

Sonatype offers **Content Replication** for eligible licensed Nexus Repository entitlements. It instructs a **target proxy repository** to proactively download content **newly published** to a **source hosted repository** on another Nexus instance, instead of waiting for the first client request. This reduces latency when distributing artifacts across geographic regions.

Important prerequisites highlighted by Sonatype:

- **Source is hosted** and **target is proxy**, both on Nexus instances with supported licensing/features.
- Both instances must run the **same Nexus Repository version** and use **PostgreSQL**, per replication documentation.
- Requires sufficient networking, roles/credentials, and supported formats—not just checking a box on any proxy.
- Scope can be filtered via **Asset Name Matcher** and managed via pre-fetch task schedules.
- **Content existing before replication was enabled is not automatically synced in full**, unless requested through normal proxy pulls.
- **Does not replace disaster recovery:** replication transfers eligible content, not full Nexus internal databases or configuration; dedicated backup/restore or DR architecture is still required.

```mermaid
flowchart LR
    CI["CI publishes release"] --> SH["Nexus A: hosted (source)"]
    SH --> RT["Replication task: list new assets"]
    RT --> TP["Nexus B: target proxy"]
    TP --> C["Team in region B"]
    C --> TP
```

**Distinguish three things often conflated:**

1. **Standard Nexus proxy:** client requests first → target downloads afterward (lazy/on-demand).
2. **Content Replication:** source gets new content → target pre-fetches per tasks/rules; does not automatically guarantee full history or config sync.
3. **Full mirror/DR:** requires **explicit scope definition**, full data sync/reconciliation, database/config/secret recovery, RPO/RTO testing, access controls, and legal redistribution rights.

Even Content Replication requires storage capacity at the target, task monitoring, and separate cleanup; deletions on the source do not necessarily propagate as matching deletions on the target proxy. Never cite Content Replication as proof of an “identical full copy” of the origin.

## 11. How to Proactively Ensure Dependency Availability

Most organizations **do not actually need a full mirror** of Maven Central/npmjs/Docker Hub; they need **the approved set of artifacts used by their builds** to remain available. Sound design starts from manifests and SLOs:

### 11.1. Controlled Dependency-Set Cache Warming Workflow

1. **Define scope:** gather service lists and release versions, `pom.xml`/`settings.xml`, Gradle lockfiles, `package-lock.json`, and Docker image digests required for deployment. Include Maven plugins, build tools, npm transitive tarballs, and target architectures.
2. **Pin inputs:** use fixed versions/checksums/digests and store build manifests. Avoid dynamic dependencies where warming today fails to guarantee tomorrow's build.
3. **Route through Nexus:** on clean runners/containers using the **exact group/proxy endpoints**, run full builds/downloads so the server caches all assets.
4. **Observe:** track upstream requests and cached assets, logging warm state per module/image; verify checksums/digests against build records.
5. **Test without upstream:** in a lab, disconnect **only the upstream** while keeping Nexus and its blob store running, and rerun with fresh client caches using the exact inputs. Expand scope/mechanisms for anything that fails.
6. **Operate continuously:** re-warm after lockfile updates, new releases, or new platforms; monitor cleanup so offline-critical items are not purged.

**Narrowly scoped cache warming** ensures readiness for defined pipelines, yet **is not a full upstream copy**. Guaranteeing a full mirror requires formal bulk sync/replication, legal rights, completeness checks, and ongoing synchronization.

### 11.2. Storage Economics Estimate

Suppose an upstream hosts 5 TB of data while the company uses 60 GB across active releases. Building a full mirror consumes far more storage and bandwidth than on-demand cache warming. Still, that 60 GB needs room for metadata, Docker architectures/layers, checksums, rollback versions, and growth.

Both 5 TB and 60 GB here are **purely illustrative placeholders**, not official registry sizes. Base decisions on real inventories and usage measurements, not a single estimated figure.

## 12. Security and Integrity Do Not Automatically Come from Caching

A proxy centralizes traffic, yet does not automatically ensure upstream dependencies are safe, licensed, or immutable.

- **Upstream mutability:** if an upstream permits overwriting a tag/package and cache policies refresh, later bytes can differ. Pin digests/checksums and retain release manifests where integrity matters.
- **Metadata drift:** version lists, npm dist-tags, and Docker tags can change; TTLs only delay visibility, without verifying safety of changes.
- **Dependency confusion:** when a group mixes internal hosted repos and public proxies, enforce namespace/scope/group ordering/role controls so identically named packages are never pulled from untrusted external sources.
- **Malicious packages:** a cache happily stores malicious packages fetched from upstream. Vulnerability scanning, license checks, quarantine, and Repository Firewall (where licensed/integrated) must be designed separately.
- **TLS and upstream auth:** configure truststores, outbound tokens, and network routes properly; never disable SSL checks to silence `PKIX` proxy errors.
- **Permissions:** consumers typically need only read access through groups; CI publishers write to hosted. Never grant proxy/blob admin rights broadly or reuse Nexus outbound tokens as client download tokens.
- **Source terms:** never bulk-mirror public registries or vendor repositories if terms of service, rate limits, and redistribution rights forbid it.

**Never confuse cache with backup:** take consistent database and blob store backups and test restores, since Nexus holds internal hosted data that cannot be re-fetched upstream. High availability and content replication never replace tested backups.

## 13. Observing and Operating a Proxy Cache

To verify caching helps and stays within operational bounds, track:

| Metric Group | Operational Meaning | Signals to Investigate |
| --- | --- | --- |
| Cache hit/miss by endpoint and format | Share of requests served without re-fetching | Sudden miss spike after cleanup, URL changes, or new nodes |
| Outbound requests and bandwidth | Upstream dependency level | Spike after invalidation; `429` rate limits |
| Client/build latency | Network and cache impact | Slow builds on new artifacts or metadata refreshes |
| `404`/Negative Cache | Missing items or remembered 404s | Newly published version still returning Not Found |
| `502/503/504`/Auto Block | Upstream, gateway, or Nexus unavailability | Remote Unavailable, retry loops, outages |
| Disk/blob store usage | Cached binary and metadata footprint | Rapid growth, soft-quota warnings, near-full disk |
| Cleanup/compact tasks | Artifact lifecycle and space reclamation | Critical cached releases deleted; disk not dropping after soft delete |
| Build reproducibility | Real readiness of dependency set | Builds failing upstream-offline tests |

Sonatype exposes metrics at `/service/metrics/data` and via request logs, though exact hit/miss ratios may need derivation from incoming vs. outgoing traffic per endpoint. Never claim a 100% cache hit ratio just from component counts visible in the UI.

### 13.1. Production Monitoring Checklist

- Confirm remote URLs, `Online/Auto Blocked/Blocked` state, and upstream network paths.
- Alert on rising upstream errors, anomalous negative caches, rising cache misses, low disk space, and failed cleanups.
- Log timestamps/parameters whenever changing `Maximum Component Age`, `Maximum Metadata Age`, or `Not Found Cache TTL`.
- Whenever invalidating, document **which repo, why, and when**, and watch upstream load afterward.
- Protect binaries/metadata required for rollbacks, retain release manifests, and verify backup/restore procedures.

## 14. Typical Troubleshooting Table

| Symptom | Likely Cause | Safe Investigation Step |
| --- | --- | --- |
| Newly created proxy downloads slowly | Cold cache; every first request hits upstream | Warm needed set via clean runner, measure outbound/latency |
| Upstream down; one dependency works while another fails | One was cached, the other missing or needs fresh metadata | Check Browse/logs per artifact and proxy status; do not treat cache as full mirror |
| Version just published upstream yet Nexus returns `404` | Negative cache holding Not Found; stale metadata | Verify version upstream, check TTL, invalidate exact proxy if needed |
| Client keeps getting old version | Metadata/component TTL too long or mutable tag | Compare upstream, check Maximum Metadata/Component Age and content digest |
| Search misses artifact even though downloads succeed | Search index lag or different endpoint | Check Browse/direct download; do not confuse Rebuild Index with fetching |
| `401` or `403` on download | Client lacks group read rights or wrong proxy outbound credentials | Separate client→Nexus vs. Nexus→upstream; check realm/roles/secrets |
| `5xx` or timeouts on cache miss | Upstream unavailable, gateway/TLS/proxy or blob store fault | Check auto-block state, logs, upstream health, and disk |
| Docker proxy has tag yet fails pull on one architecture | Missing manifest/layers for that platform or routing error | Check digest/index/architecture and Docker routing |
| `npm ci` still contacts registry directly | Lockfile `resolved` points upstream or inconsistent registry config | Audit lockfile/.npmrc, trace runner requests and npm group |
| Offline build fails after cleanup | Cached assets were purged | Review cleanup policy, re-warm exact versions, update runbook |
| Invalidate Cache did not shrink disk | Invalidation does not delete cached binaries | Use proper cleanup/compaction if space must be reclaimed |
| Enabled Content Replication yet history missing | Replication mainly processes new assets | Warm/prefetch historical items intentionally; do not call it full sync |

**Investigation order:** client cache/settings → group membership/privileges → proxy cache state/TTL → upstream URL/auth/network → blob store/cleanup → manifests/checksums. Never wipe caches indiscriminately, disable TLS, or grant global anonymous read just to “make tests pass.”

## 15. Hands-On Exercise: Proving a Proxy Cache Is Not a Full Mirror

**Lab environment:** a running Nexus Repository 3 instance, a Maven proxy to Maven Central and a group containing it, lab admin access, a runner with Maven, and two separate Maven cache directories. To test **deterministic negative caching**, use a **separate lab upstream** running a hosted Maven repo under your control—never touch production repositories.

### Experiment A — Cold Cache and Warm Cache

1. Create `maven-central-proxy-lab` and `maven-public-lab` if absent; verify Remote Storage URL and blob store.
2. Create `ci-settings.xml` mirroring to `maven-public-lab` with read permissions as needed.
3. Pick coordinates existing on Maven Central that the proxy **has not cached**, run `mvn dependency:get` with fresh local Maven cache A; record logs and duration.
4. Repeat with fresh local cache B; inspect Nexus Browse, request logs/metrics, and outbound calls. Expected: server cache serves already-fetched content; conditional upstream checks may still occur if TTL requires.
5. In the **lab**, block outbound traffic strictly from proxy to upstream (or set `Blocked` on the lab repo), then test the warmed coordinates with fresh local cache C.
6. Pick different coordinates **existing upstream yet unwarmed** and test with fresh local cache D while upstream remains blocked. There is no reason an uncached entry should download cleanly.
7. Restore upstream and retest. **Never use 401/403/404 from invalid coordinates** as evidence of a cache miss.

### Experiment B — Negative Cache with TTL

1. On your **dedicated lab hosted Maven upstream**, choose nonexistent coordinates, e.g., `com.acme.lab:cache-probe:0.1.0`.
2. Point the lab proxy to that hosted upstream; request the GAV from a client, recording the 404 and timestamp. Confirm negative cache is enabled and check its TTL (temporarily set short for lab use).
3. Publish that exact GAV to the hosted upstream using the lab publisher account.
4. Confirm direct upstream URL serves the artifact. Then re-query through the proxy; it **may continue returning 404** until TTL expires or cache is invalidated.
5. Run **Invalidate Cache on that exact lab proxy**, then re-query and verify the artifact and checksum.
6. Record conclusion: “404 caching can hide new versions; invalidation does not equal a full mirror.”

### Experiment C — Evaluating Completeness for a Release

1. Gather locked dependency manifests for a Java app, an npm package lockfile, and Docker image digests needed for a lab deployment.
2. Run build/pulls through Nexus with **fresh client caches**, recording which modules and assets actually pass through the proxy.
3. Disconnect upstream in the lab only while keeping Nexus running. Use clean runners/nodes to rebuild/download the exact same inputs.
4. For multi-arch Docker, test required architectures; for Maven, include plugins; for npm, check all transitive tarballs.
5. Record every missing item and why, then design cache warming or controlled hosted storage if business/licensing rules allow.

### Acceptance Form

| Code | PASS Condition | Evidence |
| --- | --- | --- |
| `PRX-01` | Accurately explains hosted/proxy/group/full mirror | Diagram and comparison table |
| `PRX-02` | Verifies cold vs. warm server cache | Two clean client caches and Nexus logs/metrics |
| `PRX-03` | Proves unwarmed artifacts are not guaranteed offline | Upstream-blocked lab results with verified coordinates |
| `PRX-04` | Interprets TTL, negative cache, auto-block correctly | Lab config/screenshots and timeline |
| `PRX-05` | Uses Invalidate Cache purposefully | Before/after 404 and upstream re-query; no binary deletion |
| `PRX-06` | Identifies Maven/npm/Docker limitations | Dependencies/plugins, tarballs/lockfiles, manifests/layers |
| `PRX-07` | States limits of content replication and DR | Source/target scope report, uncopied data noted |
| `PRX-08` | Has retention/backup and monitoring plan | Manifests, alerts, cleanup policy, and offline test results |

### Self-Check Questions

1. Why does creating `maven-central-proxy` not give the company a full copy of Maven Central?
2. Why does a Maven build succeeding with an existing `~/.m2/repository` fail to prove Nexus cache is warm?
3. How do `Maximum Component Age`, `Maximum Metadata Age`, and `Not Found Cache TTL` affect things differently?
4. When a GAV was just published to a hosted upstream, why might the proxy still return 404?
5. Does `Invalidate Cache` delete all cached binaries or re-download the entire upstream?
6. Why does pulling a Docker image on `amd64` not guarantee offline pulls work on `arm64`?
7. How does Sonatype Content Replication differ from an on-demand proxy, and why is it still not DR?
8. If a company needs only 120 artifacts to build 10 services offline, what should be verified instead of mirroring the entire public registry?

**Completion criteria:** the learner can explain proxy cache boundaries using lab evidence, determine the exact artifact set available during an upstream outage, and propose warming/caching/replication/backup mechanisms aligned with operational goals.

## 16. Official References

- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): definitions of proxy, hosted, group, and on-demand caching behavior.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maximum Component Age, Maximum Metadata Age, negative cache TTL, auto-blocking, and remote configuration.
- [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, Rebuild Index, and scope across groups/members.
- [Sonatype — Repository Management](https://help.sonatype.com/en/repository-management.html): remote proxy statuses and administrative permissions.
- [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): cache warming, proxy node cloning, request metrics, and proxy architecture.
- [Sonatype — Content Replication](https://help.sonatype.com/en/content-replication.html) and [Content Replication Pattern](https://help.sonatype.com/en/content-replication-pattern.html): pre-fetching new content, prerequisites, history limits, and DR.
- [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html), [Blob Stores](https://help.sonatype.com/en/blob-stores.html), [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): retention, compaction, and data protection.
- [Apache Maven — Using Mirrors](https://maven.apache.org/guides/mini/guide-mirror-settings.html): a Maven mirror is an endpoint selector, not a mechanism to replicate an entire repository.
