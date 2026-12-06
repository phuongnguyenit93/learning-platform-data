# Validating Cache Policies After Configuration Changes or Nexus Repository Upgrades

## 1. Lesson Objectives and Context

In build and release pipelines, **Sonatype Nexus Repository** typically sits between Maven, Gradle, npm, Docker, and upstream registries to **cache artifacts**, reducing network traffic, improving stability, and governing dependency sources. Effective caching, however, does not automatically mean returning the newest data at every instant. After **changing a Remote Storage URL, TTLs, access permissions, Group members, or upgrading Nexus**, DevOps teams must verify actual cache behavior rather than merely confirming values saved in the UI.

This lesson belongs to the **Proxy and Cache** chapter. Its direct focus is **validating cache policies after configuration changes or upgrades** of Nexus Repository:

1. Distinguish **component cache**, **metadata cache**, **negative/not-found cache**, **client cache**, and **upstream/CDN cache**.
2. Understand **Maximum Component Age**, **Maximum Metadata Age**, **Not Found Cache TTL**, **Blocked**, and **Auto Blocking Enabled**.
3. Capture pre-change baselines; build a test matrix covering **cache hit, miss, refresh, negative cache, upstream outage, and Group**.
4. Distinguish **Invalidate Cache** from **Rebuild Index**, **cleanup**, deleting blobs, or clearing client-machine caches.
5. Select appropriate Maven, npm, and Docker test cases; correlate responses against upstream request counts and timestamps.
6. Assess Nexus version impacts, manage production change approvals, monitor post-rollout, and prepare rollback plans.

> **Scope:** Guidance applies primarily to **self-hosted Nexus Repository 3**, with configuration semantics grounded in Sonatype documentation as of **2026-11-30**. **Nexus One UI** is the default interface starting with the **3.98.x** line; button/menu labels may differ from **Classic UI**, other editions, and older releases. Always check release notes and settings on your **live instance**.

## 2. Multi-Layer Model: Why “Downloading a File” Does Not Prove Caching Works

```mermaid
flowchart LR
    C["Maven / npm / Docker client"] --> LC["Client-side cache"]
    LC --> G["Nexus Group"]
    G --> H["Nexus Hosted"]
    G --> P["Nexus Proxy: metadata + component cache"]
    P --> U["Upstream registry / CDN"]
    P --> NEG["Not-found (negative) cache"]
```

This diagram is a **conceptual model**; Groups do not necessarily exist for every format, and clients need not hit the network when local caches satisfy requests. For Group-enabled formats, clients normally read from the Group, whereas validating specific proxy cache policies requires observing both the **Proxy member** and the upstream.

| Layer | What It Stores | Common Failure Modes | How to Verify |
|---|---|---|---|
| **Client cache** | Maven `~/.m2`, npm cache, local Docker layers/manifests | Client returns stale data **without calling Nexus** | Use a fresh test environment/cache and trace requests reaching Nexus |
| **Nexus Group** | Aggregated endpoint; merged metadata/caches per format | Group metadata omits member updates, wrong member order | Query both Group and Proxy member; inspect Group members |
| **Proxy component cache** | Downloaded artifact/binary payloads and component records | Stale binaries or overly frequent revalidation | Compare checksums and upstream request counts over time |
| **Proxy metadata cache** | Version lists, Maven `maven-metadata.xml`, npm packuments, format metadata | New upstream version missing from client view | Use a **canary version** and compare upstream/Proxy/Group metadata |
| **Negative cache** | “Not found” results from upstream | Newly published package keeps returning `404` due to prior miss | Query nonexistent key → publish upstream → test before/after TTL |
| **Upstream/CDN** | Origin registry metadata and binaries | CDN serves stale data or rate limits skew tests | Compare directly with upstream using logs and auth-compliant checks |

**Three independent questions** when validating:

- Can known-existing artifacts be downloaded? (**availability and access control**)
- Does Nexus **contact upstream** when cache must refresh, and avoid contacting it while still valid? (**TTL/hit-miss policy**)
- Do returned items match expected **bytes/metadata/versions** under policy? (**correctness and reproducibility**)

A single `HTTP 200` cannot answer all three. Even when a client receives `200`, the response might come from client cache, Nexus Proxy cache, or upstream; headers like `Age` or `X-Cache` are not guaranteed to appear or survive consistently across all versions, formats, and reverse proxies.

## 3. Cache Policy Fields to Read Accurately

Per [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) and [Repository Types](https://help.sonatype.com/en/repository-types.html), these fields are critical for a **Proxy repository**:

| Field | Meaning | What to Watch During Testing |
|---|---|---|
| **Maximum Component Age** | **Minutes** cached component content may be used before **considering rechecking upstream** | Current docs note **1440 minutes** default; `0` checks on every request; `-1` disables checking for upstream component redeployments |
| **Maximum Metadata Age** | **Minutes** before Nexus rechecks metadata against upstream | Lower values surface new versions faster at the cost of higher outbound traffic |
| **Not Found Cache Enabled** | Whether upstream **404 Not Found** responses are cached | Do not toggle carelessly in production; prevents amplification of bad lookups |
| **Not Found Cache TTL** | **Minutes** to retain miss/404 entries in negative cache | Documented default **1440 minutes (24 hours)**; tune to new-publish cadence |
| **Blocked** | Manually blocks the Proxy from sending outbound requests to remote | Local cache may still serve depending on content and conditions |
| **Auto Blocking Enabled** | Automatically pauses calls when remote is unavailable, retrying periodically | Distinguish auto-block from TTL; cold misses fail even while warm cache works |

### 3.1. Component Age Is Not a File-Deletion Timer

If **Maximum Component Age = 1440**, Nexus can serve a cached component **without re-querying upstream for changes** until cache age exceeds that threshold. That does **not** mean Nexus deletes the binary from the blob store after 1440 minutes. When due, Nexus can **revalidate** using conditional HTTP requests and continue serving the local file if unchanged, depending on upstream and format.

For most **immutable releases**, avoiding frequent rechecks reduces load. Setting component age to `-1` means **never querying upstream to detect redeployed binaries**, which is appropriate only when you explicitly decide not to pick up modifications at the same coordinates and accept stale-content risks. Conversely, setting `0` across every Proxy can trigger request storms and rate limiting.

### 3.2. Metadata Age Differs from Component Age

**Maximum Metadata Age** governs **version listings**, npm metadata, and similar descriptors. One easily missed detail in Sonatype documentation: for **component metadata**, Nexus uses the **greater of Maximum Component Age and Maximum Metadata Age** before rechecking upstream. Consequently, lowering metadata age to 5 minutes while leaving component age at 24 hours **does not guarantee all metadata types** recheck after 5 minutes.

For example, a cached Maven release **`1.4.0`** can keep returning the exact cached JAR while `maven-metadata.xml` refreshes to show `1.5.0`. These behaviors serve **different goals** and do not contradict each other. Separate **new-version discovery** from **old-version byte revalidation** in your test matrix.

### 3.3. Negative Cache Is Not a Network Failure

When a client requests an **unpublished** upstream artifact, upstream may return `404` and Nexus caches it per **Not Found Cache TTL**. If the artifact is published **after that miss**, the Proxy can continue returning `404` during the TTL window. This differs from:

- `401` when the client fails to authenticate to Nexus.
- `403` due to read privileges/content selectors or upstream authorization.
- `429` due to upstream rate limits.
- `5xx` due to upstream or gateway faults.

Never lump all HTTP errors into **negative cache**. Test negative caching using a **canary package or version you are authorized to create on a test registry**, rather than firing thousands of bogus URLs at Maven Central or Docker Hub.

### 3.4. Blocked and Auto Blocking Enabled

When a Proxy is set **Blocked**, Nexus sends zero outbound requests to the remote. With **Auto Blocking Enabled**, Nexus pauses remote calls when the remote is unavailable and probes periodically to reopen. Already-cached artifacts can keep downloading; **newly requested uncached artifacts** will fail. Thus testing only with warm artifacts can mask a network outage.

Never use **Blocked** as a substitute for security policy filtering or Nexus RBAC restrictions. Check networking, TLS, remote credentials, and read permissions as well.

## 4. Distinguishing Operations Commonly Lumped Together as “Clear Cache”

[Repository Actions](https://help.sonatype.com/en/repository-actions.html) clearly defines **Invalidate Cache**:

- Expires cached **Maximum Metadata Age** and **Maximum Component Age** timers so subsequent requests can check upstream.
- **Clears negative/not-found cache entries**, helping pick up versions published upstream after an earlier miss.
- **Does not delete component binaries** and **does not immediately re-download all components**.
- Invalidating a **Group repository** can affect member Proxy/Hosted caches and Group-held metadata, carrying a **broader blast radius** than invalidating one individual Proxy.

| Action | What It Does | Deletes Cached Binaries? | When to Use |
|---|---|---|---|
| **Invalidate Cache** | Expires metadata/component cache, clears negative cache; refreshes on next request | **No**, per Sonatype docs | After upstream/TTL changes, stale metadata, or resolved 404s |
| **Rebuild Index** | Synchronizes **search index** with repository contents | **Not** an upstream cache refresh mechanism | When Search/Browse index is out of sync, per supported scope |
| **Cleanup Policy** | Selects/deletes components by lifecycle rules | **Can remove assets/data** per policy and tasks | Retention management; never for testing TTLs |
| **Compact Blob Store** | Processes marked blobs and reclaims storage per capabilities | Irreversibly affects deleted data | Planned maintenance; completely different from invalidation |
| **Clear local Maven/npm/Docker cache** | Deletes data on the **client** | No direct effect on Nexus blobs | Removing client-side noise while verifying network paths |
| **Restart Nexus** | Restarts the service | Does not guarantee metadata refresh or clearing persisted caches | Only when config/upgrades require restart; never a default refresh action |

> **Warning:** Never delete `blob store`, databases, `/nexus-data`, cache folders, or run compaction just to “prove cache changed.” Destructive actions can corrupt repositories and lose unrecoverable artifacts. When only TTL expiry is needed, use the supported, scoped **Invalidate Cache** action under change approval.

## 5. Changes That Mandate Re-Running Cache Tests

| Change Type | Primary Risk | Mandatory Test Cases |
|---|---|---|
| **Maximum Component Age** | Over-frequent component revalidation or missed expected updates | Warm hit, TTL expiry, checksums, upstream request count |
| **Maximum Metadata Age** | New versions hidden or excessive upstream queries | New canary metadata, before/after TTL, Group merged metadata |
| **Negative Cache TTL** | Newly published items stay 404 or misses trigger rate limits | 404 → publish canary → before/after TTL |
| **Remote Storage URL** | Proxy hits wrong upstream; checksum/namespace mismatch | Warm/cold artifacts, URL/upstream logs, metadata, auth |
| **Remote auth / CA / HTTP proxy** | Cold misses fail while warm hits mask network faults | Test uncached artifact, `401/403/407/5xx`, TLS handshake |
| **Blocked / Auto Blocking** | Fails to recover once remote returns | Warm vs. cold, health/retry intervals |
| **Group members and order** | Wrong artifact selected or stale merged metadata | Compare Group vs. each member, checksums, version lists |
| **Nexus upgrade or format/plugin update** | Altered cache algorithms, headers, metadata parsing | Maven/npm/Docker regression per release notes |
| **PCCS / Repository Firewall policy** | Versions filtered from metadata or waivers not reflected | Check policies, metadata, invalidation, and minimum cache window |
| **Cleanup/retention** | Tested cache gets purged, forcing re-downloads | Inspect usage/storage and cleanup task logs |
| **Chained Proxy / proxy nodes** | Multi-tier caches under one URL, stale intermediate tier | Measure each tier and origin; end-to-end metadata/hit/miss tests |

For the **Nexus Repository 3.90.4** upgrade, release notes highlight highly relevant fixes: Maven Groups honoring the lowest `metadataMaxAge` across proxy members; npm Groups updating metadata when **Policy-Compliant Component Selection** filters versions; npm proxies handling ETags properly so tarballs return `304`; and npm Invalidate Cache avoiding browser timeouts. Such fixes illustrate why post-upgrade testing must verify **runtime behavior**, not merely confirm UI fields kept their old numbers. See [3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html).

Newer lines (such as **3.96.x, 3.97.x**) add improvements for npm metadata and **chained proxies**, so always inspect the release notes **for your exact target upgrade build**, including **Known Issues & Upgrade Guidance**. Do not assume every recent feature exists on every 3.x release.

## 6. Preflight: Capture Baseline Before Changing Settings or Upgrading

To prove a **cache policy changed properly**, you first need the **prior** behavior. A baseline separates upgrade effects from pre-existing upstream or client issues.

### 6.1. Capture Configuration Snapshots

Record for **each tested Proxy**:

| Data Group | Fields to Record |
|---|---|
| Version | Nexus version/build, edition/license, change date, relevant plugin/format versions |
| Repository | `name`, `format`, `type=proxy`, online state, Remote Storage URL (secrets redacted) |
| TTLs | Maximum Component Age, Maximum Metadata Age, Negative Cache enabled and TTL, **in minutes** |
| Network | Blocked, Auto Blocking, TLS truststore/remote certs, outbound HTTP proxy, timeouts/retries |
| Upstream | Registry type, URL, authentication mode, ETag/Last-Modified support |
| Group | Group name, member order, any Hosted member with overlapping coordinates |
| Security | Anonymous access, read roles, content selectors, Firewall/PCCS if present |
| Storage | Blob store, cleanup policies, related tasks, free capacity and quota risks |
| Observability | Nexus request/access logs, proxy logs, upstream request logs/metrics, CI build/test |

Normally admins open `Settings → Repositories` and pick the **exact Proxy** to view settings. UI layout differs between Nexus One and Classic; **do not** conclude a repository is unsupported just because a button moved after an upgrade. You can query `GET /service/rest/v1/repositories` to list existing repositories; that endpoint returns **the repository summary list**, not necessarily every TTL field. To inspect full details via REST, consult Swagger docs **for your exact instance and format** with read-only permissions. Never save HTTP auth passwords, upstream tokens, or truststore secrets in baseline records.

### 6.2. Define the Change and Expected Behavior Before Running

Example proposal on a **staging Proxy**:

| Parameter | Before | After | Objective |
|---|---:|---:|---|
| Maximum Component Age | 1440 min | 1440 min | Keep revalidation low for immutable releases |
| Maximum Metadata Age | 1440 min | 30 min | Discover new versions faster |
| Negative Cache TTL | 1440 min | 5 min | Expire stale 404s quickly after publishing |
| Auto Blocking | Enabled | Enabled | Leverage warm cache during upstream faults |

Values **30/5** are **illustrative staging assumptions**, not universal recommendations across all formats/upstreams. For certain component metadata, refresh timing still obeys the greater of Component Age and Metadata Age; verify with real canary metadata. Setting negative TTL too low on high-volume Maven Central/Docker Hub proxies can inflate upstream queries if clients repeatedly poll nonexistent versions.

### 6.3. Choose Canaries—Never Test on Sensitive Production Artifacts

Set up an **organization-controlled staging upstream**, such as a Maven Hosted repo on a source instance and Maven Proxy on the target. Define at least:

| Canary | Initial State | Why Needed |
|---|---|---|
| A — **immutable release** | `com.acme.cachetest:client:1.0.0` exists upstream, already cached in Proxy | Tests warm hit/TTL/component checksum |
| B — **new version** | `1.0.1` absent initially, published upstream after baseline | Tests Maximum Metadata Age |
| C — **negative cache** | `1.0.2` absent initially, requested to receive 404, then published | Tests Not Found Cache TTL or Invalidate Cache |
| D — **cold artifact** | `com.acme.cachetest:probe:1.0.0` exists upstream, absent from Proxy | Tests upstream connectivity and cold miss |
| E — **existing cached artifact under outage** | A remains in Proxy, upstream temporarily blocked under control | Tests Blocked/Auto Blocking |

**Never deliberately redeploy** a release used by real consumers just to test “bytes changed under the same version.” To test that behavior, use a staging repository **configured to allow redeployments** with synthetic coordinates, recording before/after checksums; production Maven releases should stay immutable. For mutable npm or Docker tags, test under their format-specific rules.

## 7. Repeatable Cache Test Matrix

A smoke/regression suite should include **at least eight cases**. For each case, record **inputs, timestamps, responses, checksums, upstream request count, and conclusion**:

| ID | Setup | Action | Expectation |
|---|---|---|---|
| **T01 Warm hit** | A cached, TTL active | GET A twice | Identical bytes/hash; zero unnecessary binary fetches from upstream |
| **T02 TTL expiry** | A past configured component age | GET A | Upstream revalidation per policy; if unchanged, content matches A |
| **T03 New metadata** | Publish B upstream post-baseline | GET Proxy/Group metadata past TTL | B appears per format refresh behavior |
| **T04 Negative hit** | Request C before upstream has it; get 404 | Re-request C within negative TTL | Continues returning 404 without querying upstream; log timestamp |
| **T05 Negative refresh** | Publish C upstream | Wait out TTL or invalidate **specific Proxy**, then GET C | Switches to new content if roles/upstream valid |
| **T06 Cold miss** | D uncached on Proxy | GET D from Proxy | Outbound request occurs; D downloads and caches cleanly |
| **T07 Upstream unavailable** | A warm, another D uncached; remote blocked under control | GET warm/cold | Warm may serve from cache; cold may fail—not a policy bug |
| **T08 Group routing** | Group has Proxy + Hosted | GET metadata/artifact via Group then member | Follows member order/permissions; does not confuse Hosted with Proxy |
| **T09 Auth/Firewall** | Policy/role changed | Request with authorized and denied accounts | Permits/denies properly; `403` is not confused with cached `404` |
| **T10 Client cache isolation** | Stale local cache on Maven/npm/Docker client | Run from fresh test environment and old machine | Separates Nexus behavior from client caches |

**Expectation does not mean “strictly 1 unconditional upstream GET”**: Nexus may issue conditional `If-None-Match`/`If-Modified-Since` requests returning `304 Not Modified`, coalesce concurrent requests, or apply format-specific handling. Observe **total request counts, request types, and transferred bytes** rather than rigidly counting every download as a full unconditional GET.

### 7.1. Test Status Definitions

| Status | Definition | Acceptable Post-Upgrade? |
|---|---|---|
| `PASS` | Matches approved config expectations with full evidence | Yes |
| `FAIL` | Violates expectations after ruling out client/upstream faults | No; requires fix/rollback |
| `INCONCLUSIVE` | Cannot determine response source, missing upstream logs, or race condition | Not yet; retest required |
| `BLOCKED` | Lacked permission to create canaries, view logs, or safe environment | Not yet; never guess outcome |
| `NOT_APPLICABLE` | Case does not apply to format/edition/change scope | Skippable only with approved justification |

Run each case **before and after** configuration changes; post-change data alone cannot prove the change caused an observed difference.

## 8. Read-Only Checks on a Maven Proxy: Verifying Bytes and Metadata

Suppose the setup is:

```text
Nexus:  https://nexus.example.internal
Proxy:  maven-canary-proxy
Group:  maven-canary-public
Controlled upstream: org's staging Maven registry
groupId: com.acme.cachetest
artifactId: client
```

Do not treat this hostname as a live endpoint. **Prepare the canary upstream** and read permissions before running. Unix command examples:

```bash
export NEXUS_BASE='https://nexus.example.internal'
export PROXY_NAME='maven-canary-proxy'
export GROUP_NAME='maven-canary-public'
export MAVEN_PATH='com/acme/cachetest/client'

# 1. Read metadata from Proxy (real GET, not just HEAD).
curl --silent --show-error --location \
  --dump-header proxy-headers.txt \
  --output proxy-maven-metadata.xml \
  --write-out 'proxy metadata HTTP=%{http_code}; time=%{time_total}s\n' \
  "$NEXUS_BASE/repository/$PROXY_NAME/$MAVEN_PATH/maven-metadata.xml"

# 2. Read metadata from Group to spot member/merge differences.
curl --silent --show-error --location \
  --dump-header group-headers.txt \
  --output group-maven-metadata.xml \
  --write-out 'group metadata HTTP=%{http_code}; time=%{time_total}s\n' \
  "$NEXUS_BASE/repository/$GROUP_NAME/$MAVEN_PATH/maven-metadata.xml"

# 3. Read immutable artifact A from Proxy.
curl --fail --silent --show-error --location \
  --output client-1.0.0.jar \
  --write-out 'component HTTP=%{http_code}; bytes=%{size_download}\n' \
  "$NEXUS_BASE/repository/$PROXY_NAME/$MAVEN_PATH/1.0.0/client-1.0.0.jar"
sha256sum client-1.0.0.jar
```

`sha256sum` can be replaced with `shasum -a 256` on macOS or `Get-FileHash` on Windows. Use **HTTPS and an authorized read account** when anonymous reads are disabled; these examples assume the canary environment permits reads under network/policy rules. When auth is required, never put passwords in URLs or shell history; use controlled secret managers or curl credential configs.

**Always record:** HTTP code, timestamp, repository name, downloaded bytes, SHA-256, metadata version list, and observed upstream request count. Never infer a cache hit from fast download timing: fast local networks or CDNs can give similar speeds.

### 8.1. Establishing a Warm-Hit Baseline

1. On the canary upstream, confirm `client:1.0.0` exists and its origin hash is recorded in the release manifest.
2. Perform the first GET via Proxy to populate cache if not cached. Record outbound traffic.
3. Perform a second GET **before TTL expires**. Compare hashes and verify no unnecessary outbound binary fetches occurred.
4. Test with a separate Maven client using a clean local repo so workstation cache does not hide requests.
5. Do not clean the blob store between the two GETs. Invalidating in between invalidates the **warm hit** test.

### 8.2. Checking New Version Metadata

For Maven, version metadata typically resides at:

```text
com/acme/cachetest/client/maven-metadata.xml
```

After publishing `client:1.0.1` to the **canary upstream**, record the publish time. Read metadata directly from upstream to confirm `1.0.1` is listed, then query Proxy and Group:

- **Within TTL:** old metadata may continue to be served depending on settings and metadata type.
- **Past TTL:** metadata is expected to revalidate; if upstream shows `1.0.1` while Proxy does not, check component/metadata max age, Group merging, and remote URL/connectivity.
- **After Invalidate Cache on that exact Proxy (in staging):** the next request has an opportunity to fetch updated metadata. It does not automatically download JARs for all versions.

Never use `mvn dependency:get` with a fixed version alone to claim the **version list** updated: that command can download directly by path even if the metadata index hasn't refreshed. Verify both metadata and new assets.

### 8.3. Testing Negative Cache with a Post-404 Canary Publish

**Prerequisite:** staging Maven upstream can publish canary version `1.0.2` after confirming it initially does not exist.

```bash
# Pre-publish: assumes 1.0.2 is absent upstream.
curl --silent --show-error \
  --output /dev/null \
  --write-out 'before publish: HTTP=%{http_code}\n' \
  "$NEXUS_BASE/repository/$PROXY_NAME/$MAVEN_PATH/1.0.2/client-1.0.2.pom"
```

Record the `404` and timestamp. **Afterward**, the upstream owner publishes `1.0.2` and verifies it **directly on upstream**. Re-query the same path through Proxy:

- Within **negative TTL**, `404` may persist due to the not-found cache.
- Once TTL expires or after an approved **Invalidate Cache** on the **staging Proxy**, GET must return the new POM if upstream/auth/path are valid.
- If `404` persists, do not immediately slash TTL to `0`: verify publishing fully completed, Group members, read roles, upstream-tier caches, and format paths.

To reduce false positives, test **another brand-new path never requested before**. If that fresh path downloads while previously queried `1.0.2` stays 404, evidence points strongly toward negative caching; still corroborate with logs, upstream checks, and policies.

## 9. Testing Impact When Upstream Loses Connectivity

In **staging** with an organization-controlled remote, you can trigger a controlled outage or temporarily set the Proxy to **Blocked** under a change ticket. Never deliberately block production upstreams just to observe behavior:

1. Pre-download artifact A into Proxy; record digest and timestamp.
2. Prepare artifact D **present only upstream**, never fetched through Proxy.
3. Create the controlled outage/Blocked state for the test window.
4. GET A (warm cache) and D (cold miss).
5. Record HTTP statuses, headers, upstream request counts, Auto Blocking state, and service errors.
6. Restore remote/uncheck Blocked, wait for system auto-block health checks if applicable, then GET D to verify recovery.
7. Confirm no unplanned permission or cleanup changes occurred.

Warm caches **may** continue serving during upstream outages, yet not every format, manifest, and endpoint is guaranteed to survive offline (for example, upstream-dependent metadata or expired auth tokens). Seeing warm objects serve while cold misses fail is **expected Proxy behavior**, not proof of a broken cache.

For strict offline operational requirements, relying on Proxy cache alone never guarantees the full dependency graph and Docker layers are cached. Validate with a **full offline build/deploy scenario** using prefetched artifacts and organizational policies.

## 10. Specific Testing for npm Proxies and npm Groups

Do not copy Maven commands verbatim to npm: npm relies on **package metadata/packuments**, `dist-tags`, version lists, and tarballs, while the npm client maintains its own **local cache**.

### 10.1. Pick Two Distinct Test Goals

| Goal | Test Data | Failure Modes After TTL Change / Upgrade |
|---|---|---|
| **Metadata freshness** | `npm view @acme/cache-test versions --json`, `dist-tags`, and packument metadata | New version or `latest` stays stale despite upstream update |
| **Tarball availability/integrity** | `npm pack` or `npm install` into a clean folder, verify digests | Metadata lists version while tarball returns 404, corrupts, or fails auth |

Staging npm registry Group example:

```bash
export NPM_REGISTRY='https://nexus.example.internal/repository/npm-canary-all/'

# Inspect versions/metadata without assuming npm auto-clears cache.
npm view '@acme/cache-test' versions --json --registry="$NPM_REGISTRY"
npm view '@acme/cache-test' dist-tags --json --registry="$NPM_REGISTRY"

# Download tarball of an authorized published canary version.
npm pack '@acme/cache-test@1.0.0' \
  --registry="$NPM_REGISTRY" \
  --pack-destination=.
```

**Note:** `@acme/cache-test` is illustrative; the package **must exist** and your CI/token must hold read access. If private packages require authentication, use an ephemeral `.npmrc` inside a protected CI workspace rather than putting tokens on command lines or in commits. Avoid printing `.npmrc` contents to logs.

To isolate local cache **without wiping the user's entire cache**:

```bash
mkdir -p ./npm-canary-cache
npm view '@acme/cache-test' versions --json \
  --registry="$NPM_REGISTRY" \
  --cache=./npm-canary-cache \
  --prefer-online
```

`--prefer-online` governs only the **npm client's** fetch policy; it does not force Nexus Proxy to ignore TTLs. npm CLI versions vary in caching specifics; record npm version and compare upstream request counts before/after.

### 10.2. npm Dist-Tag Change Scenario

On an **authorized staging upstream**, publish `1.0.1` and update the `latest` tag per procedure. Verify directly against the **upstream registry** first (bypassing Nexus), then query the npm Proxy and npm Group. Group metadata should reflect the change **within the chosen TTL bounds**, subject to PCCS caveats if enabled. When new metadata appears while tarball downloads fail, troubleshoot **tarball cache**, **permissions**, **upstream URL**, or **client cache** separately.

After upgrading Nexus, check [3.90.4 release notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html): fixes for npm **ETag 304**, npm Group cache invalidation, and npm Invalidate Cache show how metadata/HTTP caching behavior can shift across patch releases. Never rely solely on an `ETag` or `304` header as a universal indicator: proxies, CDNs, or Nexus versions may revalidate differently.

## 11. Specific Testing for Docker Proxies and Docker Groups

Docker/OCI relies on the registry protocol, **manifests**, **image tags**, and **digests**. A tag like `stable` can move to a new manifest upstream; a digest `sha256:...` points to immutable digest-addressed content. Layer and manifest caching differs fundamentally from Maven metadata.

| Subject | Characteristic | What to Verify |
|---|---|---|
| **Manifest by tag** | Tag may change upstream per policy | Within matching TTL, do Group/Proxy return the new manifest/digest? |
| **Manifest by digest** | Content identifier bound to digest | Pulls exact content; digest consistent |
| **Layers/blobs** | Cached individually by digest | Pulling new images succeeds when layers were uncached |
| **Registry auth** | `docker login`, token realms/challenges, custom host/port | Valid `401` challenge vs. real credential error |
| **Client Docker cache** | Local images/layers may already exist | Use fresh canary tags or isolated test client/runner |

Canary Registry V2 example with **illustrative hostnames**:

```bash
export DOCKER_PULL_REGISTRY='registry-canary.example.internal'
export TEST_IMAGE='team/cache-test'
export TEST_TAG='v1'

# Log in using the mechanism provisioned by your CI platform.
# Example omits tokens; CI should pass --password-stdin from a secret manager.

# Inspect manifest of an existing image on the canary registry.
docker manifest inspect "$DOCKER_PULL_REGISTRY/$TEST_IMAGE:$TEST_TAG"

# Run pull on an authorized staging runner.
docker pull "$DOCKER_PULL_REGISTRY/$TEST_IMAGE:$TEST_TAG"
```

To observe **mutable tag caching**, use only a dedicated `cache-probe` test tag permitted to mutate upstream. Record **before and after manifest digests** when moving the upstream tag; confirm Proxy/Group refreshes per policy. Never overwrite production release tags. To verify offline blob/cache readiness, ensure **all multi-arch manifests/layers** for target architectures are pulled; testing from `linux/amd64` never proves `linux/arm64` layers exist.

Do not interpret `401` from `curl -I` on `/v2/` as a Docker Proxy failure: registries return an **authentication challenge** per spec. Inspect `docker login`, `manifest inspect`, and `docker pull` outcomes using an authorized account; verify connector/reverse-proxy URLs, TLS trust, Docker Bearer Token Realm, and upstream auth. `HTTP 404` for a new image may reflect missing tags, negative cache, auth/namespace mapping, or wrong registry endpoint.

In newer Nexus lines supporting the **OCI repository type**, distinguish Docker vs. OCI formats in UI/REST, review release notes and tooling used, and avoid assuming all cache settings behave identically between Docker and OCI.

## 12. PCCS / Repository Firewall Complicates Metadata Verification

If the instance runs **Sonatype Repository Firewall** and **Policy-Compliant Component Selection (PCCS)**, metadata delivered to clients can be **filtered to hide non-compliant versions**. When a version exists upstream yet **does not appear via Proxy/Group**, at least two causes apply:

1. **Cache freshness:** metadata has not refreshed or negative cache still holds a miss.
2. **Policy filtering:** the version is stripped by PCCS, quarantined, or policy evaluation has its own cache window.

[Policy-Compliant Component Selection](https://help.sonatype.com/en/policy-compliant-component-selection.html) states PCCS enforces a **5-minute minimum cache duration** for metadata evaluation, even when Maximum Metadata Age is below 5 or `0`. After modifying waivers or policies, **invalidate cache** on the affected repository or wait at least 5 minutes, and validate behavior on your exact version.

Thus, if a version remains hidden after lowering metadata age to `0`, **do not** immediately blame broken caching. Check:

- Did upstream publish the package/version and respond properly?
- Are PCCS/Firewall policies filtering, warning, or quarantining it?
- Was a waiver added or policy updated without propagation yet?
- What metadata do Nexus Proxy vs. Group receive?
- Does your running release include relevant npm Group/PCCS bug fixes?

**Never “quick-fix” by disabling Repository Firewall/Policy** in production just to pass a canary test; doing so alters security boundaries. Use compliant canary packages and review policies or waivers through formal approval.

## 13. Proper Cache Observability: Logs, Counters, and Timing

To separate **client → Nexus requests** from **Nexus → upstream requests**, capture data on **both sides**. Client-side logs alone are insufficient when other proxies or CDNs sit in the path.

| Metric | Source | Interpretation |
|---|---|---|
| Request rate to Nexus | Reverse proxy/Nexus request logs or metrics | Client load shifts post-rollout |
| Outbound request rate to upstream | Upstream/CDN logs, egress proxy, HTTP client metrics if supported | Whether cache reduces upstream hits |
| Upstream 2xx/304/404/429/5xx | Remote access logs or telemetry | Freshness, revalidation, misses, throttling |
| Cache hits/misses or bytes served | Metrics supported by version/format | Cache efficiency; read exact metric semantics |
| Metadata/artifact p50/p95 latency | Client/HTTP timings | Refresh overhead, though affected by network/size |
| Nexus resource usage | JVM memory, CPU, storage IOPS, network, file descriptors | Risk of setting TTLs too low |
| Remote blocked/auto-block events | Nexus status/logs | Separates upstream outages from cache TTLs |
| Package availability/integrity | GET, Maven/npm/Docker canary checksums and versions | Payload accuracy |

### 13.1. Simple Formula to Measure Offload Efficiency

When you capture **client request count** and **corresponding upstream request count for a workload**, you can estimate:

```text
Cache request offload ratio
  = 1 - (upstream requests for workload / client requests for workload)
```

Example: 100 client requests and 12 upstream requests ⇒ **88% request offload** under that count. This is **not an official cache-hit metric**: one client request can trigger multiple upstream calls or be counted differently; prefer native monitoring metrics where available and document methodology clearly.

Compare **outbound upstream bytes** as well, because `304` revalidations increase request counts without re-downloading full tarballs or JARs. Evaluating **request count, bytes, freshness, and latency** together avoids falsely labeling a policy “bad” merely because request counts rose.

### 13.2. Safe Logging

Never log `Authorization` headers, bearer tokens, Basic credentials, cookies, private remote credentials, `.npmrc` files, or Docker configs holding secrets. For asset URLs, retain **non-sensitive canary paths**, repo types, and HTTP status codes. Use correlation IDs/timestamps to match client and upstream logs; across multi-node Nexus setups behind load balancers, log node/region to prevent confusion.

Never leave verbose trace/debug logging enabled indefinitely in production; it fills storage, burns CPU, and risks exposing secrets. When needed, time-box it under a change ticket with explicit storage and log-deletion rules.

## 14. Safe Change Execution Process

Treat a TTL adjustment or upgrade as a governed change with explicit **acceptance and rollback criteria**:

```mermaid
flowchart TD
    A["Check version + snapshot current config"] --> B["Select canaries and capture baseline"]
    B --> C["Assess risk/TTLs, get change approval"]
    C --> D["Apply on staging or canary rollout"]
    D --> E["Run T01–T10 and measure upstream"]
    E --> F{"Expectations met?"}
    F -->|Yes| G["Scheduled production rollout"]
    F -->|No| H["Halt rollout, rollback/investigate"]
    G --> I["Monitor and archive post-change record"]
```

**Before the change:**

1. Read release notes, Known Issues, compatibility, and rollback plan for the target build; take a **consistent** database/blob store backup prior to upgrading per Sonatype docs.
2. Back up **current settings** for each Proxy (Remote URL, TTLs, auth mode, TLS, members, Blocked) while **never exporting secrets** into tickets.
3. Review upstream rate limits and registry terms; anticipate request spikes from lowering TTLs or invalidating Groups.
4. Pick Maven/npm/Docker canaries covering workload needs, including warm/cold, new versions, and negative caches.
5. Define **pass/fail thresholds**, approvers, monitoring window, and config restoration steps.

**During the change:**

1. Apply to staging first; if production needs updates, roll out one Proxy/small group at a time.
2. Record **before/after** values, timestamps, and Nexus version/build.
3. Verify settings saved and read back accurately without being overwritten by profiles/automation.
4. Run **Invalidate Cache only when needed** and remember Group invalidation affects members and can spike upstream traffic. Do not invalidate entire Groups automatically after every change.
5. Run identical tests (same names, accounts, paths, criteria) before and after; avoid changing multiple parameters simultaneously so root causes stay clear.

**After the change:**

1. Run format-appropriate smoke tests and confirm expected freshness and hit/miss behavior.
2. Compare p95 latency, error rates, upstream requests/bytes, and auto-block events; monitor across at least one full relevant TTL cycle when feasible.
3. Test Maven/npm/Docker consumers from production-like runners with controlled local caches.
4. Verify no unintended shifts in repository permissions, upload/cleanup policies, or artifact checksums.
5. Close the change only with evidence, or roll back and log an incident.

### 14.1. Rollback Has Limitations

**Rolling back TTL config** restores prior numeric settings, yet **does not undo cache states** created during testing (such as new negative cache entries, refreshed metadata, or artifacts already pulled into the Proxy). Therefore:

- Restore TTLs/Remote URL/Blocked to approved baseline values.
- If stale behavior persists, consider **scoped Invalidate Cache** so the next lookup checks upstream, without treating it as a “binary revert.”
- If an upstream change caused identical GAVs to point to different bytes, assess provenance risk; cache invalidation **does not delete stored binaries** and may fail to “remove wrong artifacts.” Follow formal repair/remediation procedures.
- After an **application upgrade**, downgrading to an older version may be unsupported if database schemas migrated. Roll back applications/data strictly per **official version-specific guidance**, never by copying blobs/databases back arbitrarily.

Never assume restarting Nexus or toggling a TTL from 30 to 5 forces all metadata to update immediately; test and observe real TTLs and invalidations.

## 15. Post-Change / Post-Upgrade Troubleshooting Matrix

| Symptom | Hypothesis to Check | Proper Remediation / Measurement |
|---|---|---|
| Old Maven release downloads very fast while upstream has newer version | Client local cache or component not due for revalidation | Check GAV, hash, component age, local `~/.m2`, and upstream history; immutable releases do not necessarily need changes |
| New Maven version exists upstream yet Proxy `maven-metadata.xml` misses it | Metadata Age, component metadata uses max(Component Age, Metadata Age) | Compare upstream/Proxy XML, timestamps, TTLs; controlled revalidation |
| Proxy metadata shows new version, Group does not | Group metadata merge/cache, member order, version bug | Compare each member, Group, permissions, and release notes; consider scoped invalidation |
| Querying unpublished version gave 404 and **keeps returning 404 post-publish** | Negative-cache TTL still active | Check 404 history; wait out TTL or run approved Proxy invalidation, never delete blobs |
| Every unknown-package lookup spikes upstream hits | Negative cache disabled or TTL too low | Restore fitting policy and watch rate limits |
| Upstream returns `200` yet Nexus returns `401/403` | Nexus users/roles, upstream credentials, proxy auth, or PCCS | Separate client→Nexus vs. Nexus→upstream; inspect realms/policies/HTTP codes |
| Warm JAR downloads, cold JAR fails | Remote blocked, auto-block, firewall, TLS, upstream outage | Inspect remote status, outbound connectivity, Proxy logs, and cold canary |
| Nexus cannot pull after CA change | Truststore/HTTPS cert or remote URL changed | Inspect certificate chain, hostname, and trusted CAs; never disable TLS |
| Upstream returns `429 Too Many Requests` | Component/metadata TTL too low, negative cache off, broad invalidation | Reduce query frequency, tune policy, and monitor traffic/rate limits |
| npm `latest` unchanged after publish | Packument/metadata cache, npm client cache, PCCS filter | Compare npm metadata across upstream/Proxy/Group and tokens; check 5-min PCCS window |
| npm tarball re-downloads too often | Conditional revalidation misbehaving, ETag/remote behavior, or older Nexus build | Inspect `304`/bytes/upstream headers, release notes, and format rules |
| Docker `pull` returns `401` on `/v2/` | May be valid auth challenge, not TTL | Check registry hostname, login, token realm, client logs |
| New Docker tag unseen while old digest pulls fine | Manifest tag cache and local client layers | Compare upstream/Proxy manifest digests and refresh timing via canary runner |
| Search API/Browse misses asset while direct path GET works | Search index out of sync or UI read permission | Distinguish **Rebuild Index** from **Invalidate Cache**; test actual URL/file |
| Disk I/O spikes after TTL change | Cache misses, revalidations, background tasks, or cleanup | Check requests/bytes, CPU, storage IOPS, and task schedules |
| Upstream gets zero requests after TTL expires | Client never sent request, remote blocked, proxy auth, or Group routed to Hosted | Measure Nexus ingress and egress, check Group members and client cache |
| Post-TTL-rollback output still differs from before | Cache refreshed/missed during test, upstream changed, client cache unreset | Do not assume config rollback reverts cache state; track origin/bytes and remediation plan |
| New region/node behaves differently post-upgrade | Chained Proxy, proxy node cache, inconsistent rollout config | Record node/region, test identical URL per route, and diff configs |

### 15.1. Notes on Distinguishing HTTP Error Codes

- `200`: content returned—does **not** by itself prove a cache hit or freshness.
- `304`: revalidation succeeded **without re-transmitting the payload**; depends on upstream/HTTP conditional semantics.
- `401`: usually auth challenge or credentials; for Docker Registry V2, inspect protocol flow.
- `403`: missing privileges or policy filtering, not necessarily caching.
- `404`: genuinely absent upstream, negative cache, or wrong URL/format path.
- `407`: intermediate HTTP proxy requires authentication.
- `429`: upstream/client rate limited; often caused by overly frequent polling.
- `5xx`: application, gateway, or upstream fault; inspect blocked/auto-block and routing.

Comparing HTTP codes across **client, Nexus, and upstream** is best practice. Reverse proxies/CDNs in front can rewrite status codes; never infer root cause from a single status line.

## 16. Hands-On Exercise: Upgrading Nexus and Lowering Metadata TTL

**Scenario:** an organization runs self-hosted Nexus Repository 3 for two consumer groups:

- Maven builds pull dependencies through `maven-public`, where `maven-internal-proxy` points to another team's upstream Maven Hosted repo.
- npm builds pull dependencies through `npm-all`, where `npm-upstream-proxy` caches a controlled upstream registry.
- Container builds use `docker-pull-group` with a Docker Proxy member.

Operations plans to **upgrade staging Nexus**, while lowering the Maven Proxy's **Maximum Metadata Age** from **1440 to 30 minutes** and **Not Found Cache TTL** from **1440 to 5 minutes** so new packages surface faster. **Maximum Component Age remains 1440 minutes**. You must prove these changes do not cause uncontrolled outbound traffic spikes or privilege leaks.

### Task A — Design the Baseline

1. Record pre/post-upgrade Nexus versions/builds, edition, Proxy names, and Group members.
2. Save current TTLs, Remote Storage URLs, Blocked/Auto Blocking state, upstream auth/CA, and Firewall policies if present.
3. Select Maven canaries A/B/C/D per Section 6; pin A's sha256 pre-change.
4. Capture client requests, upstream requests/bytes, `404/429/5xx`, latencies, and storage usage over a representative window.
5. On runners with separate Maven/npm/Docker client caches, record client versions and cache-isolation methods.

### Task B — Answer Before Testing

1. After changing metadata age 1440 → 30 while keeping component age 1440, will **all metadata types** definitely refresh after 30 minutes? Why?
2. After hitting `com.acme.cachetest:client:1.0.2` pre-publish and getting 404, must you **delete the blob store** for the Proxy to see the new version?
3. Does a `1.0.0.jar` downloading fast while upstream is offline prove the cache preloaded the full dependency graph?
4. How can running Invalidate Cache on a **Group** have a much wider blast radius than invalidating one Proxy member?
5. Do `mvn -U` or npm `--prefer-online` force Nexus to ignore configured TTLs?

### Task C — Run Controlled Validation

1. Run T01, T03, T04/T05, T06, and T08 pre-upgrade; record responses/hashes/upstream counts.
2. Execute the upgrade **on staging** per plan; verify service/DB health and config consistency.
3. Update TTLs on the **exact Proxy** upon approval. Log change timestamps and read back configuration.
4. Test new B and negative-cache C using the **404 → upstream publish → Proxy retest** sequence.
5. Compare Proxy vs. Group metadata without overlooking unmerged Group metadata.
6. Run npm metadata/tarball and Docker manifest/pull canaries against exact registry endpoints without admin credentials.
7. Measure outbound requests/bytes and error rates against baseline.
8. Only invalidate the scoped Proxy if justified, logging the action; never delete cache blobs or databases.

### Task D — Evaluate Results

Suppose post-upgrade observations show:

| Test | Measured Result | Initial Assessment |
|---|---|---|
| A release JAR | Hash unchanged, 200 via Proxy | Content intact; check upstream request counts to confirm caching |
| B new version | Present upstream, not yet visible in Group | May still sit within TTL or max(component, metadata); insufficient to mark FAIL |
| C negative | 404 pre-publish, 404 post-publish, turns 200 after invalidate | Matches negative-cache hypothesis; correlate request logs |
| D cold | 200 while upstream online | Proves outbound path works at test time |
| npm latest | New version listed yet tarball returns 403 | Investigate auth/policy; **do not** assume TTL |
| Docker `/v2/` | Returns `401` challenge | Likely valid auth negotiation; test via Docker client |
| Upstream traffic | Jumps sharply when negative TTL lowered due to nonexistent version queries | Adjust TTL to workload or curb bad queries at source |

Mark **PASS/FAIL/INCONCLUSIVE** per item against numeric criteria; never mark the whole change PASS just because one JAR returned `200`.

### Guiding Answers for Task B

1. **Not guaranteed.** Sonatype documents that component metadata may wait for the **greater** of Component Age and Metadata Age. Test per metadata type.
2. **No.** Wait out negative TTL or run supported **Invalidate Cache** on that exact Proxy; this never deletes binaries.
3. **No.** One warm JAR is a single asset; POMs, transitive dependencies, metadata, or other Docker layers may still be cold.
4. Group invalidation affects Group metadata and **associated members**, potentially triggering broad outbound revalidation.
5. **No.** Client flags primarily affect **client caches**; Nexus Proxy still enforces its own policies.

**Completion criteria:** before/after baselines documented, records of GAVs/paths, TTLs, checksums, upstream request counts, warm/cold/negative/Group tests, Firewall/auth signals, and justified rollout/rollback decisions. The learner can explain why **shorter TTLs** do not always mean instant freshness across everything and why **Invalidate Cache ≠ Delete Cached Components**.

## 17. Post-Change Cache Validation Report Template

| Field | Suggested Entry |
|---|---|
| Change ID | Upgrade / cache-settings ticket |
| Environment | `staging` / `production` and node/region |
| Nexus version before → after | Build verified from instance |
| Edition/plugin/format | Components affecting Proxy |
| Proxy and Group | Names, formats, member order |
| Upstream | Origin URL stripped of credentials |
| TTL before/after | Component, Metadata, Negative; values in **minutes** |
| Blocked/Auto Blocking | Status, start/end timestamps |
| Cache invalidation | Action, when, **exact repository**, member scope |
| Canary | Package/GAV/tag/digest and upstream owner |
| Results T01–T10 | PASS/FAIL/INCONCLUSIVE/BLOCKED and rationale |
| Hashes/metadata | SHA-256 and version lists/manifest digests |
| HTTP/network | Client/Nexus/upstream HTTP codes, request counts, outbound bytes |
| Performance | Before/after p95 latency and system resources |
| Security/permissions | PCCS/Firewall/role test results |
| Rollback | Executed or not, config values, and recovery limits |
| Sign-off | Approver, date/time, links to redacted evidence/logs |

### Production Checklist

- [ ] Read release notes and Known Issues for the target Nexus upgrade build.
- [ ] Captured pre-change baseline including TTLs, upstream URLs, Group members, and networking.
- [ ] Explicitly verified **minutes** for Component Age, Metadata Age, and Negative Cache TTL.
- [ ] Accounted for component metadata behavior using **max(Component Age, Metadata Age)**.
- [ ] Selected valid canaries without forcing 404s or redeployments on production releases.
- [ ] Tested warm hits, cold misses, new metadata, negative caching, and Group routing.
- [ ] Tested at least one real client (Maven/npm/Docker) from a cache-isolated environment.
- [ ] Distinguished `401/403/404/429/5xx` and monitored outbound upstream requests.
- [ ] Confirmed **Invalidate Cache** does not delete binaries and can affect Group members.
- [ ] Never used Rebuild Index, cleanup, blob compaction, or restarts as substitutes for invalidation.
- [ ] Checked PCCS/Firewall and minimum cache durations if enabled.
- [ ] Compared latency, error rates, upstream bytes, and storage impact against baseline.
- [ ] Defined config rollback, backup/upgrade plan, and authorized approvers.
- [ ] Stored tickets/reports free of tokens, secrets, cookies, or Authorization headers.

## 18. Official References

1. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maximum Component Age, Maximum Metadata Age, Negative Cache TTL, Blocked/Auto Blocking, and upstream settings.
2. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): how Proxies cache content, distinguishing Hosted, Proxy, and Group.
3. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache semantics, impact on Group members, difference from Rebuild Index.
4. [Sonatype — Policy-Compliant Component Selection](https://help.sonatype.com/en/policy-compliant-component-selection.html): metadata caching, 5-minute minimum, and post-policy/waiver invalidation.
5. [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): multi-tier caching, proxy nodes, negative cache, and freshness.
6. [Sonatype — Self-Hosted Nexus Repository 2026 Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): version milestones, format changes, and upgrade guidance.
7. [Sonatype — 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html): fixes for Maven Group metadata, npm invalidation, and npm ETag/304.
8. [Sonatype — 3.96.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html): npm metadata changes and chained proxy support.
9. [Sonatype — 3.97.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-97-0-release-notes.html): chained proxy improvements and compatibility notes.
10. [Apache Maven — Repository Metadata](https://maven.apache.org/repositories/metadata.html): `maven-metadata.xml`, release/snapshot metadata.
11. [npm CLI — npm view](https://docs.npmjs.com/cli/commands/npm-view/): reading package metadata from registries; verify against exact npm version.
12. [Docker — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): manifests, layers, and registry authentication mechanisms.

**Takeaway:** After changing configurations or upgrading Nexus Repository, never evaluate caching solely by “download succeeded.” Verify **Component Age, Metadata Age, Negative Cache TTL, and Blocked/Auto Blocking**, comparing **upstream → Proxy → Group → client** with canaries, checksums, metadata, and real request counts. **Invalidate Cache** expires cached ages/404s so the next request checks the origin, **without deleting binaries**. Thorough validation requires a baseline, test matrix, observed telemetry, PASS/FAIL outcomes, and safe rollout/rollback plans.
