# Balancing Data Freshness Against Upstream Call Volume

> **Chapter:** Proxy and Cache  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and govern artifacts across build and release pipelines, covering hosted/proxy/group repositories, Maven, npm, Docker registries, access control, retention policies, CI/CD integration, backups, and incident handling.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **data freshness**, **cache hits/misses**, **cache lifetime/age**, **negative cache**, and upstream revalidation requirements in a Nexus proxy repository.
2. Distinguish **metadata** caching from **artifact/component** caching and other caching layers in Maven, npm, Docker clients, reverse proxies, or upstream registries.
3. Choose TTL/expiration strategies for release dependencies, snapshots, npm dist-tags, and Docker tags/digests based on volatility, freshness targets, and upstream traffic limits.
4. Roughly quantify the trade-off between **staleness windows** and upstream requests/bytes using a measurement model with explicit assumptions.
5. Execute lab tests covering warm/cold caches, upstream metadata updates, cached 404s, upstream interruptions, and determine when invalidation is appropriate.
6. Diagnose why new artifacts have not appeared or why clients still pull old builds without arbitrarily deleting blob stores, loosening permissions, or weakening supply chain controls.

## 1. The Problem: Fast, Stable, or Freshest?

Nexus Repository offers three familiar repository types:

- **Hosted:** stores internal artifacts published by CI, such as Maven JARs, npm packages, or Docker images.
- **Proxy:** fronts a same-format upstream and can store fetched content/metadata to serve future requests.
- **Group:** provides a unified read endpoint over **same-format** hosted/proxy repos; group requests resolve across the appropriate members.

When 200 runners download a Maven library through a Nexus group, the proxy dramatically cuts Maven Central hits by sharing a common cache. Yet caching introduces a question: **when a new version appears or metadata changes upstream, how soon do Nexus users see it?**

Conversely, if every request hits the upstream, users see updates sooner at the cost of:

- Higher outbound network traffic, latency, and transient network/upstream errors.
- Risk of hitting registry rate limits, quotas, or egress charges.
- Repeated metadata exchanges even for immutable artifact content.
- Larger blast radius when the upstream is slow, under maintenance, or failing.

**A good balance does not mean always picking the shortest or longest TTL.** The goal is aligning policies with artifact characteristics, the cost of stale data, and load capacity, then validating with real measurements.

## 2. First Distinguish Four Cache Layers

A package download request rarely travels straight from client to upstream. For example:

~~~mermaid
flowchart LR
    C["Maven / npm / Docker client"] --> L["Client local cache / lockfile"]
    L -->|"Needs remote access"| G["Nexus group (read endpoint)"]
    G --> P["Nexus proxy repository"]
    G --> H["Nexus hosted repository"]
    P --> M["Metadata cache"]
    P --> B["Cached components / blobs"]
    P --> N["Negative cache"]
    P -->|"When recheck / fetch needed"| U["Upstream registry"]
~~~

**Note:** The metadata/component/negative boxes in the diagram depict logical cache responsibilities; they do not assert Nexus stores them in three separate directories or queries them in a fixed sequence. Internal implementation and per-format behavior vary by version and edition.

| Layer | Data Held | Why Does It Matter? |
| --- | --- | --- |
| **Client local cache** | JAR/POM in `~/.m2/repository`, npm cache/lockfile, local Docker images | Client may never call Nexus even after Nexus has new data |
| **Nexus metadata cache** | Version/package/tag listings or proxy indexes per format capability | Stale metadata can prevent discovering newly published versions |
| **Nexus component/content cache** | Binary payloads fetched by the proxy (JARs, tarballs, manifests/layers) | Saves bandwidth and improves availability on repeat pulls |
| **Nexus negative cache** | Records confirming content was **not found** upstream for a set period | Reduces repeated queries for missing paths/packages; can temporarily hide newly published content |

DNS caches, corporate HTTP proxies, CDNs, reverse proxies, and upstream's own cache layers may also sit in the path. **Seeing an old artifact is not proof that Nexus is at fault** until these layers are separated.

### Cache Hit and Cache Miss

- **Hit:** needed data is present and servable under policy; no full payload re-download from upstream is needed.
- **Miss:** the proxy lacks the needed data or cannot use the existing cache entry; must fetch/query upstream if policy allows.
- **Revalidation:** the proxy queries upstream to check whether cached metadata/content remains current. Some protocols support conditional requests; do not assume all formats share the exact same mechanism.
- **Negative hit:** the proxy returns not-found using a cached negative result instead of asking upstream every time.

A fast proxy response **does not mean** the upstream is healthy or that every metadata entry is up to date.

## 3. Which Part Needs to Be “Fresh”? Metadata Differs from Artifact Bytes

When saying “fresh cache,” specify whether you mean **version lists, tag mappings, manifests, or package bytes**.

### 3.1. Metadata Can Change Frequently

Examples:

- **Maven:** `maven-metadata.xml` lists versions and snapshot info; SNAPSHOT metadata can update continuously.
- **npm:** package metadata holds version lists and dist-tags such as `latest` and `next`; a dist-tag can move to another version without altering bytes of existing published versions.
- **Docker:** tag `image:stable` can be reassigned to a different manifest; resolving the tag via the registry API can yield a different digest over time.

Such metadata usually needs revalidation policies matched to its expected change frequency.

### 3.2. Content Identified Immutably Changes Rarely

Strictly managed Maven release GAVs, non-reused npm package versions, and **digest-pinned** images are far more stable than mutable aliases.

| Request | Volatility | Cache Mindset |
| --- | --- | --- |
| Maven release JAR `com.example:lib:1.2.0` | Expected immutable if repo blocks redeployments | Prioritize efficient caching and checksum checks; never trade away integrity |
| Maven snapshot `1.3.0-SNAPSHOT` | Metadata/specific builds can update many times | Metadata needs higher freshness than releases depending on pipeline |
| npm `@example/ui-kit@2.4.0` | Fixed version per release contract | Keep verified copy intact; pin via lockfile/integrity |
| npm dist-tag `@example/ui-kit@next` | Alias that can move often | Watch metadata updates and npm client cache |
| Docker `inventory-api:latest` | Tag can point to different digests | Never treat a tag as an immutable artifact |
| Docker `inventory-api@sha256:...` | Digest identifies exact manifest content | Ideal for pinning deployments; registry still needs to retain the data |

**Important:** “Expected immutability” is an **operational contract**, not proof that every upstream prevents overwrites. If an upstream alters bytes under the same coordinates/version, caching can leave clients holding different copies; that is an integrity and release-governance issue, not something to fix solely by lowering TTLs.

## 4. Cache Configuration Groups to Know in Nexus

For proxy repositories, Nexus Repository 3 exposes options per format/recipe. Field names and availability can vary by **version/edition**; always check the UI or REST API schema of your live instance.

| Configuration Concept | Role | Impact If Set Too Low | Impact If Set Too High |
| --- | --- | --- | --- |
| **Maximum metadata age** | Max time metadata is considered fresh enough before rechecking per format rules | Frequent upstream checks, higher latency/rate-limit risk | Version/tag metadata stays stale longer |
| **Maximum component age** | Cache age for content/components before Nexus may re-evaluate, per recipe | Higher upstream activity, slower downloads | Hard to detect unexpected upstream changes if content is mutable |
| **Negative cache / TTL** | How long “not found” results are remembered | Repeated 404s for the same path, higher upstream requests | Newly published packages/versions keep returning 404 temporarily |
| **Remote storage URL** | Actual upstream address of the proxy | — | Wrong URL breaks cache-miss downloads |
| **HTTP/HTTPS, credentials, trust** | How Nexus connects and authenticates to upstream | Not a pure freshness variable | Auth/TLS errors easily mistaken for cache bugs |
| **Blob store, cleanup** | Storage location and cached content lifecycle | Frequent cleanup purges → more misses/re-downloads | Cache bloats, consuming disk space |

“Maximum ... age” fields are **time-based policies**, not guarantees that “at second N every client instantaneously sees the new build.” Real freshness also depends on when the next request arrives, Maven/npm/Docker client caching, proxy/group rules, upstream behavior, and successful revalidation.

**Never use TTLs as a security enforcement mechanism.** Security scanning, signature verification, SBOMs, and provenance are separate layers that must be integrated independently.

### 4.1. How a Download Traverses the Cache

~~~mermaid
flowchart TD
    A["Client requests asset / metadata"] --> B{"Can Nexus proxy serve from cache?"}
    B -->|"Yes, still eligible"| C["Return data from cache"]
    B -->|"Absent or must recheck"| D{"Is remote upstream reachable?"}
    D -->|Yes| E["Check / fetch per format protocol"]
    E --> F{"Upstream returns content?"}
    F -->|Yes| G["Update cache, return result"]
    F -->|Not found| H["Return 404, may record negative cache"]
    D -->|No| I["Return error or handle per active cache/format mechanism"]
~~~

This diagram is a mental model. Nexus **does not guarantee** an uncached request succeeds during an upstream failure; behavior for cached items needing revalidation also depends on version, format, and status. **Run outage tests** in a lab instead of assuming automatic offline fallback.

### 4.2. The Freshness vs. Availability Trade-Off

Long cache lifetimes yield higher hit ratios and lower upstream dependence, yet:

- New metadata or moved tags reach clients more slowly.
- Newly published packages can temporarily return 404 while negative cache remains valid.
- Cache is not a substitute for immutable mirrors, backups, or disaster recovery plans.

Very short lifetimes spot changes sooner, yet whenever the upstream glitches, revalidation requests may fail. **Operational resilience requires multiple layers**: hosted repos for internal artifacts, pinned versions/digests, well-tuned caches, bounded retries, and upstream monitoring.

## 5. Choosing Policies for Maven, npm, and Docker Characteristics

There is no single optimal TTL across all formats. The table below is **decision guidance**, not default settings or fixed minute counts recommended by Sonatype.

| Workload | Most Critical Freshness | Design Approach |
| --- | --- | --- |
| **Maven Central release proxy** | New versions appearing in metadata; cached release JARs expected immutable | Cache components effectively; keep metadata fresh enough for release cadence and CI SLO |
| **Maven snapshot proxy** (if actually proxying a supported SNAPSHOT source) | `maven-metadata.xml` and timestamped snapshots | Target shorter metadata updates; measure load and verify client update policies |
| **npm public proxy** | Version lists and `latest`/`next` dist-tags | Measure new-version discovery lag; avoid mutable dist-tags in release builds |
| **Docker registry proxy** | Tag → manifest/digest mapping; digest-addressed layers rarely change | Pin digests for CD; account for rate limits, TLS/auth, and Registry API endpoints |
| **Internal build artifacts** | CI-published builds available immediately in hosted | Read directly from hosted or group; avoid routing through external proxy upstreams |
| **Release/production CI** | Reproducibility and traceability over “always latest” | Pin GAV/version/digest/lockfiles; avoid time-dependent dependency resolution |

### 5.1. Maven: Client Cache Can Mask Nexus Changes

Maven uses a local repository at `~/.m2/repository` and an **update policy** for metadata/snapshots. Even if Nexus rechecked upstream and sees a new version, the Maven client may still skip requesting metadata under its own client policy.

For example, a snapshot updates yet CI keeps using the old build. Investigate **both sides**:

- Maven `settings.xml` and active repositories/mirrors/groups.
- Local cache, update policy, `maven-metadata.xml`, and a `mvn -U` run on a **clean** runner.
- Nexus proxy/hosted metadata, cache age, upstream URL, and group members.
- GAV coordinates, specific timestamped snapshot, and checksums.

**Do not blindly raise or lower Nexus metadata TTLs** when the root cause is a local Maven cache or a group missing the required repository.

### 5.2. npm: Dist-Tags Are Aliases, Not Versions

Suppose `@example/ui-kit@2.4.0-dev.16` is published, and the upstream `next` dist-tag just moved to `2.4.0-dev.17`. The Nexus npm proxy might not reflect the new metadata yet, while the npm client also has its own cache and lockfiles affecting resolution.

For stable builds, pin exact versions and use `npm ci` with lockfiles. Do not mistake an unchanged `npm view ... dist-tags` output for a corrupt package tarball; the **metadata alias** may simply be stale in one cache layer.

### 5.3. Docker: Tags Differ from Digests

Tag-based pulls such as `example/api:stable` can resolve to a different manifest after upstream moves the tag. Digest references like `example/api@sha256:...` bind strictly to specific content.

Docker clients also require a dedicated **registry endpoint** via host/port/connector/reverse proxy rather than a Maven endpoint like `/repository/maven-public/`. If the registry proxy has wrong hostnames, token realms, TLS, or Registry API routing, errors may have nothing to do with TTLs.

**CD recommendation:** record digests after build/push, deploy by digest, and retain those exact images long enough for rollbacks. Tag freshness remains convenient for dev exploration, not for governing production artifacts.

## 6. Quantifying the Trade-Off: Upstream Request Model

Assume a **hypothetical lab example**:

- 50 independent clients query **the same metadata key** once per minute.
- Total observation window is 60 minutes.
- Without a shared cache, every request hits the upstream.
- If the Nexus proxy uses a 10-minute metadata TTL under steady traffic, one successful check serves subsequent requests within each window.
- Simplifying assumptions: no concurrent revalidation races, no cache eviction, no client caches, no configuration changes.

**Without caching**:

~~~text
50 clients × 60 requests/client/hour = 3,000 upstream requests/hour
~~~

**With a shared cache and an idealized 10-minute TTL**:

~~~text
60 minutes / 10 minutes ≈ 6 revalidations/hour/key

Request reduction in this example:
1 - (6 / 3,000) = 99.8%
~~~

**This is a model estimate, not a live Nexus measurement.** Actual Nexus behavior depends on real TTLs, concurrency, distinct keys, client caching, upstream conditional requests, and errors. Real data must come from Nexus logs/metrics, reverse proxy/egress logs, or upstream registry telemetry where visible.

### 6.1. What Does a Longer TTL Trade Off?

In this simplified model, with steady requests and no manual invalidation:

- The window during which stale metadata may be observed after an upstream change is **roughly up to the TTL** from the last valid cache check, *assuming* upstream/clients add no extra delay and revalidation succeeds.
- 5-minute TTL → more frequent upstream checks, yet new metadata is discovered sooner.
- 30-minute TTL → fewer upstream checks, yet update lag can last longer.
- TTL of 0 (if supported with corresponding semantics by the recipe) does not automatically ensure *every* client request hits upstream or bypasses client caches.

Total delay to see a new build can include:

~~~text
Time from upstream change to client visibility
  ≈ wait for Nexus revalidation window
  + wait for client re-request / local cache expiry
  + upstream / CDN / propagation delay
  + retry delays when a layer errors
~~~

Components can overlap rather than sum linearly; the formula simply highlights that **no single TTL governs end-to-end freshness**.

### 6.2. Another Cost Dimension: Bytes vs. Request Counts

A tiny metadata revalidation costs far less bandwidth than downloading a massive Docker layer. Therefore, do not optimize **total request count** alone while overlooking:

- Which upstream requests are metadata/manifests vs. large blob downloads?
- Byte hit ratio vs. request hit ratio?
- P95/p99 latency for cold misses vs. revalidations?
- Requests hitting `429 Too Many Requests`, `5xx`, or timeouts?
- Whether cache growth fills disks and triggers frequent cleanups and re-downloads?

A sound design trims requests and bytes where it matters while meeting the business **freshness SLO**.

## 7. Configuration Workflow in Nexus (Without Depending on UI Screenshots)

Menu labels can vary across releases. For an approved Maven/npm/Docker **proxy repository**:

1. Verify **format + type**: the proxy must match the client ecosystem; the read group must include same-format members.
2. Confirm **remote storage URL**, TLS, upstream credentials (if needed), HTTP proxy/firewall, and reachability.
3. Inspect the repository's **Caching** section: locate fields equivalent to **Maximum metadata age** and **Maximum component age** if provided by the recipe.
4. Check **Negative Cache**, enabled state, and corresponding TTL if present.
5. Record the **time unit shown in the live UI/API**, current defaults, and valid bounds; never guess whether a field uses seconds or minutes.
6. Verify blob store, cleanup/retention, read permissions, and capacity monitoring schedule.
7. Change **one parameter at a time** in a lab; measure upstream requests/bytes, discovery time for new versions/tags, and cache-miss errors.
8. Roll out to production with a change record, rollback plan, post-change monitoring, and review schedule.

### Illustrative Policy Matrix (Not Default Numbers)

| Workload | Team Freshness Target | Decision to Validate |
| --- | --- | --- |
| Internal Maven snapshots | “CI gets new metadata within minutes” | Is a proxy really needed? If hosted holds the build, check Maven client/group first; if proxying a snapshot source, test short metadata age |
| Public Maven releases | “Reproducible builds with low upstream load” | Pin versions, cache components effectively; align metadata age with release discovery needs |
| npm `next` in lab | “See dist-tag changes within an acceptable window” | Tune metadata policy if available, while isolating npm local cache/lockfiles |
| Production Docker | “Run the exact approved image” | Use digests; tag TTL is not the primary safety control |
| Resilience during upstream faults | “Critical artifacts stay distributable” | Measure warm cache, standby mirrors/backups, run outage tests; never assume cache guarantees offline builds |

**Do not invent universal defaults.** Choose parameters based on your live Nexus version, upstream rate limits, request volumes, and release requirements.

## 8. Testing Cache from Clients in a Lab Environment

The goal is observing **upstream updates and each cache layer** without touching production repositories. Use a team-controlled test upstream/registry to publish intentional new versions/tags. Avoid testing by overwriting a real release.

### 8.1. Stages of a Test Case

~~~text
T0:    Cache lacks test key; client requests -> cold miss
T1:    Client repeats request -> likely hit / served from cache
T2:    Upstream publishes new version/tag or creates previously absent key
T3:    Client re-queries before TTL expires -> may still see old metadata/404
T4:    Revalidation window reached -> expects new data if upstream is healthy
T5:    Record request counts, bytes, statuses, latency, and time new build appeared
~~~

Milestones are conceptual; do not assume Nexus returns 304 or identical HTTP status codes across all formats. Test using **real clients**, adding raw HTTP checks only when needed.

### 8.2. Maven: Testing from an Isolated Local Repository

Configure the environment-appropriate Maven group URL in a dedicated lab settings file:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-lab</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.com/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

If the group is private, add a `server` with matching ID `nexus-lab` and credentials injected from CI secrets; never commit tokens to Git.

On Linux/macOS, from a lab Maven workspace:

~~~bash
SETTINGS_FILE=/secure/path/nexus-lab-settings.xml
LOCAL_REPO="$(mktemp -d)"

# Every test key must exist in a controlled group member/upstream.
mvn -B -ntp -U -s "$SETTINGS_FILE" \
  -Dmaven.repo.local="$LOCAL_REPO" \
  org.apache.maven.plugins:maven-dependency-plugin:3.7.1:get \
  -Dartifact=com.example.lab:cache-demo:1.0.0
~~~

- First run: local cache is empty; Maven calls Nexus if config is valid.
- Next run with the **same local repo**: Maven may skip Nexus due to local caching. That is a **client hit**, not proof of a proxy hit.
- To compare two Nexus requests, use **two fresh local repos** or a suitable HTTP client while watching Nexus logs; never wipe default `~/.m2`.
- For SNAPSHOT versions, check Maven update policy, timestamped metadata, and `-U`; if only one client caches an old build, changing Nexus TTLs will not fix it.

To observe 404 negative caching, pick **nonexistent lab coordinates**, attempt resolution, and log timestamp/status. Publish those coordinates to your controlled upstream, then retest from fresh local repos over time. Remember Maven also caches failed downloads in `.lastUpdated`; use fresh local repos to separate that from Nexus negative cache.

### 8.3. npm: Distinguishing Package Version from Dist-Tag

Suppose the lab upstream hosts package `@example/cache-demo`:

~~~bash
# View dist-tags metadata via Nexus group/proxy.
npm view @example/cache-demo dist-tags \
  --registry=https://nexus.example.com/repository/npm-all/

# View fixed version via Nexus read endpoint.
npm view @example/cache-demo@1.0.0 version \
  --registry=https://nexus.example.com/repository/npm-all/
~~~

Run commands from a lab client with appropriately scoped registry/token permissions. After upstream moves `next` or publishes `1.0.1`, compare Nexus responses directly against upstream **only if organizational policy permits**. Never run `npm install` with a pinned lockfile to test whether a dist-tag updated: the lockfile keeps npm from re-resolving the alias.

### 8.4. Docker: Comparing Tag and Digest

With a TLS/auth-configured Docker proxy endpoint:

~~~bash
docker login docker-proxy.example.com

# Inspect manifest via the lab registry endpoint.
docker buildx imagetools inspect docker-proxy.example.com/lab/cache-demo:stable
~~~

If Buildx is unavailable, use an OCI/Docker tool approved by your ops team. Once the lab upstream reassigns `stable`, record when Nexus exposes the new digest. For `@sha256:...` references, confirm the old digest remains pullable while retained.

Remember Docker Registry APIs, token auth, reverse proxies, and remote registries introduce distinct behaviors; `401`, `429`, or TLS errors may not be TTL issues.

## 9. Negative Cache: Why Does a Newly Published Package Still Return 404?

This scenario is especially prone to misinterpretation:

1. At 10:00, a CI runner queries `cache-demo:1.0.1` which **does not yet exist** on the remote.
2. The Nexus proxy receives not found and can **store a negative result** per policy.
3. At 10:02, upstream publishes `1.0.1`.
4. At 10:03, a new runner queries through Nexus and still receives 404 from negative cache.
5. Only after the negative entry expires, is properly invalidated, or policy permits rechecking will subsequent requests see the new artifact.

**Diagnose in order:**

- Is the artifact **genuinely published and reachable upstream**? Check paths and metadata, not just a green pipeline status.
- Is the client hitting the right proxy/group member with the right GAV/package/version?
- Is the 404 coming from **Nexus negative cache**, **Maven/npm local cache**, or **upstream**/remote auth?
- What is the configured negative cache TTL, and when did the first request occur?
- Is **targeted invalidation** warranted in the lab, or should you wait out the window to spare upstream load?

**Never disable negative caching globally just to fix one lab package.** When many CI jobs query misspelled versions or broken dependency graphs, negative caching shields the upstream from thousands of wasted requests.

If an upstream returns `401`, `403`, `429`, `5xx`, or malformed error responses, do not assume Nexus caches them identically to 404. Read logs and verify behavior for your exact format and version.

## 10. When Is Cache Invalidation the Right Choice?

**Cache invalidation** tells Nexus to mark parts of its cache state for revalidation; depending on action and version, it affects metadata/negative entries and increases subsequent upstream queries. **Never equate invalidation with deleting the blob store or running cleanup.**

| Scenario | Priority Action | When to Consider Invalidation? |
| --- | --- | --- |
| Upstream just published a brand-new version, Nexus still 404s | Verify upstream and client local cache first | When freshness SLO matters and negative cache is confirmed as the cause |
| npm dist-tag moved, Nexus still serves old metadata | Check alias/URL/client cache and metadata age | When evidence confirms proxy metadata is stale |
| Docker tag returns old digest | Check Docker client/registry endpoint and tag policy | When tag mapping must update in a fitting environment; production CD still pins digests |
| TLS errors or upstream `401/429` | Fix certificates, credentials, quotas, or timeouts | Invalidation cannot fix upstream errors |
| Blob store nearing full | Cleanup/retention via supported Nexus tasks | Invalidation cannot replace blob cleanup |
| Suspected release artifact overwritten upstream | Halt, investigate integrity and provenance | Do not merely invalidate to “get new bytes”; treat as a supply chain incident |

Safe workflow:

1. Capture logs/metrics, recording repository, format, path/GAV, timestamp, and upstream status.
2. Pinpoint the exact stale layer: client, proxy metadata, negative cache, Docker tag, or another CDN.
3. Use Nexus's equivalent of **Invalidate cache** on the exact repository, or the version-supported REST API. Be aware of scope; assess blast radius beforehand.
4. When necessary, run during an appropriate window and watch upstream request rates/rate limits afterward.
5. Retest from a **fresh client**, verify exact version, checksum/digest, and update operational docs.

**Never delete files directly in the blob store or database** to force Nexus to forget an artifact; doing so corrupts metadata-to-bytes consistency. Avoid running repeated invalidations during an upstream outage.

## 11. Observing and Measuring Cache Effectiveness

A sound policy must be measurable. Before changing TTLs, collect at least one representative build cycle/day as a baseline, broken down by format and repository.

| Metric | What You Want to Know | Alert / Investigate When |
| --- | --- | --- |
| **Upstream request rate** (req/min by host/format) | How much upstream pressure does Nexus absorb? | Spikes abnormally after TTL/cleanup changes |
| **Bytes downloaded from upstream** | How much bandwidth does the proxy save? | Repeated cold misses re-downloading large blobs |
| **Cache hit/miss** (if telemetry available) | Is content actually being reused? | Hit ratio drops while workload stays constant |
| **Metadata freshness lag** | How long from upstream change until clients see it via Nexus? | Exceeds team-defined SLO |
| **Negative cache hits / repeated 404s** | Are bad paths spamming or is a new version blocked? | Persistent 404s after verified publish |
| **Upstream errors / 429 / 5xx / latency** | Is the remote slow or throttling? | Rate limits or p95/p99 spikes |
| **Nexus blob store and filesystem** | Is cache filling disks? | Low free space/inodes; aggressive cleanups |
| **CI build failures by GAV/repository** | Are dependency errors decreasing? | Multiple jobs failing due to stale/missing metadata |
| **Cold vs. warm download time** | Latency benefit of caching | Warm fast while cold consistently fails |

Not every metric is exposed under identical names across all Nexus editions. Combine access logs, request logs, reverse proxies, CI telemetry, network egress data, and your Nexus version's built-in monitoring. Never log credentials or private tokens into measurement pipelines.

### 11.1. Setting Verifiable SLOs

Example **hypothetical internal targets**:

- New npm versions in the lab registry become visible through Nexus within **15 minutes** in 95% of tests.
- Maven release builds **do not** use version ranges or unpinned SNAPSHOTs in production.
- Upstream rate limits **do not** cause mass failures during peak CI hours.
- Proxies hold enough capacity and cleanup never removes artifacts required for builds or rollbacks.

Once SLOs are set, change one parameter at a time (metadata age, negative TTL, cleanup cadence), repeat tests, and compare **freshness lag, upstream requests, bytes, p95 latency, and error rates**.

### 11.2. A Multi-Objective Optimization Problem

Do not optimize cache hit ratio in isolation. Too long a TTL achieves high hit ratios with stale data; too short a TTL improves freshness while risking upstream `429` throttling that breaks CI.

A simple evaluation:

~~~text
Policy A: Short metadata TTL
  + Spots new versions/tags sooner in testing
  - Increases revalidation and upstream dependency

Policy B: Long metadata TTL
  + Fewer upstream calls
  - Delays visibility of metadata updates

Policy C: Differentiated TTLs by format/source + pinned versions for production
  + Allocates freshness where metadata needs it while keeping builds stable
  + Cuts reliance on mutable aliases/tags in CD
  - Requires intentional measurement and config governance
~~~

This is a trade-off framework, not an absolute ranking; optimal choices depend on workload, Nexus version capabilities, and upstream behavior.

## 12. Supply Chain Safety and Reproducibility

Caching protects performance, **not artifact origin trustworthiness**.

- **Upstream trust:** proxy only approved registries. Enforce HTTPS/certificates and credentials; never fall back to plain HTTP or skip TLS checks just to boost cache hits.
- **Dependency confusion:** when groups combine internal hosted repos and public proxies, enforce namespace rules, ordering, and resolution controls for overlapping names. Do not assume “already cached” prevents external name-squatting.
- **Immutability:** for Maven/npm releases, pin exact versions, disable redeployments where appropriate, and enforce checksums/lockfiles/signatures per policy; for Docker, deploy by digest.
- **Security response:** if an upstream yanks a compromised artifact, long TTLs can retain old bytes; maintain emergency revocation/quarantine and consumer notification procedures. Lowering TTLs is no substitute for CVE scanning, SBOMs, or signature verification.
- **Reproducibility:** pair CI with lockfiles, dependency graphs, Maven GAVs, checksums/digests, and build provenance. Never ask production to fetch “always latest” when the goal is reproducing a tested release.
- **Offline availability:** a cache only holds what was downloaded and retained. Protect core artifacts with hosted repos, retention rules, tested backup/restore, and contingency plans rather than relying on an accidentally warmed proxy.

Especially when Nexus serves Maven/npm/Docker artifacts for CI/CD, a good cache policy must support **both fast builds and exact auditability of what was built and deployed**.

## 13. Hands-On Exercise: Tuning TTLs Against Empirical SLOs

**Context:** A company runs Nexus serving many CI runners. A Maven group combines internal releases and a Maven Central proxy; an npm group combines hosted and an npm proxy; a Docker proxy serves base images. Teams report “newly published packages aren't showing up” while upstream requests and rate limits are spiking.

### Task A — Map the Data Flows

Create a table covering each request type:

| Request | Caches / Sources to Inspect | Artifacts / Metadata to Observe |
| --- | --- | --- |
| Maven build needs new release | Maven local, Nexus group, Maven proxy metadata | GAV, POM/JAR, version list |
| npm `next` just moved | npm local/lockfile, Nexus npm proxy/group | Package metadata, dist-tag, and tarball version |
| Docker `stable` just changed | Local images, Docker proxy, upstream registry | Tag mapping, manifest/index digest |
| Previously 404 GAV now published | Maven local failure cache, Nexus negative cache | Request timestamp, 404, new version/path |
| Docker CD needs exact production build | Registry and release manifest | Exact digest, never the `latest` alias |

### Task B — Measure Baseline

1. Inspect the lab proxy's **format/type**, remote URL, current metadata/component age, and negative cache TTL; record **exact units** shown in the UI.
2. Prepare a controllable lab upstream and two independent clients to eliminate client-cache bias.
3. Run at least one cold miss followed by multiple warm requests for the same key; log request counts, bytes, and latency at Nexus/upstream.
4. Publish a new version or update an alias/tag **in the lab only**, measuring how long until Nexus surfaces the change.
5. Query a nonexistent key first, then publish it later; measure how long negative caching keeps returning 404.
6. Simulate an upstream outage in the lab, recording which requests still succeed vs. fail; never claim offline guarantees without testing.

### Task C — Change Policy Under Control

- Pick two test configurations differing in metadata age while **holding all other variables constant**.
- Repeat tests with identical client counts, artifact sets, and observation windows.
- Compare discovery speed for new content, upstream request counts/bytes, download durations, and errors.
- Test changing **negative cache TTL separately** if the primary issue is 404s prior to publishing.
- Propose configurations for Maven releases, npm metadata, and Docker tags with SLOs, trade-offs, and rollback plans.

### Record Template

| Field | What to Record |
| --- | --- |
| Nexus version/edition | Exact version tested |
| Proxy repository | Name, format, remote URL, parent group |
| Policy | Metadata age, component age, negative TTL, units |
| Client | Maven/npm/Docker version, local cache configuration |
| Key | GAV/package/dist-tag/image:tag/digest |
| Timestamps | T0 first query, T1 upstream publish, T2 visible via Nexus |
| Performance | Upstream request counts/bytes, hit/miss if measurable, p95 latency |
| Results | Freshness lag, error rate, SLO met/missed |
| Action | Keep/tune policy, targeted invalidation, rollback |

### Self-Assessment Questions

1. Why might a newly published Maven dependency not appear to a Maven client **even when Nexus TTL is not the cause**?
2. What purpose does negative cache serve, and why can it cause a new package to keep returning 404?
3. Why should you not set a tiny metadata age on every repository just to stay “always up to date”?
4. What is the difference between caching version/tag metadata and caching JARs, npm tarballs, or Docker layers?
5. Why does moving an npm `latest` dist-tag not change the bytes of older package versions?
6. How do tag-based and digest-based Docker pulls differ for production CD?
7. If an upstream is returning 429, how can invalidating an entire proxy make matters worse?
8. If hit ratio is high yet CI still pulls old packages, what additional metrics should you inspect?
9. Why is directly deleting blob files to “refresh cache” dangerous?
10. When an upstream overwrites a release, is a low TTL enough to solve the integrity issue?
11. Is a warm cache a backup? When upstream disconnects, which requests can still fail?
12. Why must you track upstream bytes transferred separately from upstream request counts?

## 14. Key Takeaways

- **Freshness** and **upstream traffic** are competing goals that must be balanced. Long TTLs cut rechecks yet delay metadata/tag updates; short TTLs improve freshness yet risk load and rate limits.
- **Metadata, component, and negative caches serve distinct purposes.** A 404 can remain cached in negative cache even after the upstream publishes the new package.
- **Maven, npm, and Docker each maintain separate client caches.** Pinpoint the stale layer before modifying Nexus parameters.
- **There is no universal optimal TTL.** Set workload SLOs matched to your Nexus version, and measure upstream requests/bytes, freshness lag, and error rates before making changes.
- **Pin versions/digests for releases:** Maven release GAVs, npm lockfiles/integrity, and Docker digests protect reproducibility even as metadata or aliases shift.
- **Use targeted invalidation**, never delete blobs/databases directly, and never expect invalidation to fix credential/TLS/rate-limit faults or replace backups.
- A caching strategy is successful when **CI/CD is both fast and reliable while knowing with precision which artifacts were downloaded and deployed**.
