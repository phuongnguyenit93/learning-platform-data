# Evaluating Availability When the Upstream Repository Loses Connectivity

## 1. Context and Objectives

In build and release pipelines, **Sonatype Nexus Repository** typically serves as the shared access point for dependencies and artifacts. Nexus can operate **hosted repositories** for internal packages, **proxy repositories** to fetch and cache content from an *upstream repository*, or **group repositories** to expose a unified read endpoint for Maven, npm, Docker/OCI, and other formats supported by the running version.

Proxies reduce upstream load and limit dependence on external network links, yet **a proxy cache is not a complete offline replica**. If Maven Central, an npm registry, or an upstream Docker registry loses connectivity, Nexus may still serve certain requests while others fail or stall. Outcomes depend on cached assets, metadata, refresh policies, connection status, and how clients resolve dependencies.

This lesson in the **Proxy and Cache** chapter helps learners:

1. Distinguish **cache hits**, **cache misses**, **fresh cache**, and **cache needing revalidation** during an upstream outage.
2. Assess artifact reachability by **repository, package format, and actual cached state**, rather than assuming availability just because Nexus is up.
3. Understand the impact of **Content Maximum Age**, **Metadata Maximum Age**, and **negative cache** in Nexus Repository 3.
4. Design controlled tests to measure build success rates when an upstream is temporarily unreachable.
5. Build incident-mitigation procedures, protect artifact integrity, and recover once the upstream comes back online.

Examples throughout assume Nexus is reached at <code>https://nexus.example.internal</code> with proxies such as <code>maven-central-proxy</code>, <code>npm-proxy</code>, and <code>dockerhub-proxy</code>. **Repository names, addresses, and paths here are illustrative only**; adapt them to your actual instance, edition, and formats.

## 2. How Is a Request Through a Nexus Proxy Processed?

A Nexus proxy does not simply forward every request straight to the Internet. It uses content stored in the **blob store**, metadata in the database, and associated cache state.

~~~mermaid
flowchart TD
    C["Maven / npm / Docker / CI"] --> G["Nexus group or proxy endpoint"]
    G --> P["Nexus proxy: check asset and cache state"]
    P --> H{"Can data be served directly from cache?"}
    H -- "Yes" --> R["Return stored content"]
    H -- "No / must recheck" --> U{"Is upstream reachable?"}
    U -- "Yes" --> V["Fetch / check metadata or content"]
    V --> S["Update cache if needed and return to client"]
    U -- "No" --> F["Error / delay / handle per cache and policy"]
    R --> C
    S --> C
    F --> C
~~~

This diagram shows **conceptual decision flow**. Nexus internals vary by version, repository type, and request; never assume a stored object is **always** returned successfully when the upstream disconnects. Some requests must revalidate metadata or require missing files; cache entries may also have expired past their refresh window.

### Key Terms to Remember

| Term | Meaning | Example |
|---|---|---|
| **Upstream** | Remote source the proxy connects to | Maven Central, npm registry, Docker registry |
| **Warm cache** | Content already fetched through the proxy prior to the outage | JAR <code>slf4j-api-2.0.16.jar</code> previously downloaded by CI |
| **Cold cache** | Content never stored in the proxy | New package version never requested yet |
| **Cache hit** | Nexus can satisfy the request from cached data | Re-requesting an already-stored binary |
| **Cache miss** | Required content is absent from cache | Pulling a newly requested image/tag |
| **Freshness** | Still valid under revalidation policy | Metadata not yet due for refresh |
| **Stale** | Due for revalidation under policy | Maven or npm metadata needing re-verification |
| **Negative cache** | Remembers a not-found result for a set window | Upstream previously returned 404 for a nonexistent version |
| **Availability** | Ability to serve accurate requests in a timely manner | 95/100 dependency requests from the CI network succeed |

A **cache hit** cannot be inferred from a single HTTP 200 response. Nexus can return 200 after **contacting the upstream**; to prove offline serving capability, test with the upstream unreachable and inspect relevant logs/metrics.

## 3. Distinguishing Three Cache Layers in the Build Pipeline

When Maven or npm installs a dependency cleanly, that does not guarantee Nexus can serve it during an upstream outage. Clients maintain **their own local caches**.

~~~text
Developer / CI runner
  ├─ Maven ~/.m2/repository
  ├─ npm local cache
  └─ Docker daemon image/layer store
                 |
                 v
        Nexus group / proxy
          ├─ Metadata cache
          └─ Stored blobs/assets
                 |
                 v
        Maven Central / npm / Docker upstream
~~~

If a CI runner already has a JAR in <code>~/.m2</code>, a build can pass **without sending a single request to Nexus**. If a Docker daemon already holds an image locally, running a container may skip pulling entirely. This is completely different from a Nexus proxy having a warm cache.

**When testing Nexus availability during an upstream outage**, you must:

1. Control or isolate client caches.
2. Prove requests actually hit the **target Nexus proxy/group endpoint**.
3. Confirm Nexus cannot reach the upstream during the test.
4. Verify bytes, checksums, or digests of the received content.

Conversely, if your goal is measuring **overall pipeline completion capability**, you may include client-cache benefits—provided you **report findings separately per layer**.

## 4. Four Critical States When Upstream Loses Connectivity

Suppose an upstream is unreachable during a test window. Different situations produce different outcomes:

| State in Nexus | Scenario | Servability |
|---|---|---|
| **Binary and required metadata cached, not yet due for recheck** | Client downloads a familiar Maven release JAR | Usually servable from cache while Nexus and storage are healthy |
| **Binary cached, yet metadata or cache requires revalidation** | Client resolves dynamic versions/snapshots, npm package metadata, or Docker tags | **Depends on version/policy**; may return stale data, try upstream, or fail |
| **Partially cached** | Maven POM is cached while JAR is missing, or Docker has some layers without the manifest | Cannot guarantee client completion; likely fails |
| **Uncached** | Never-downloaded new version/tarball/image | Generally cannot be served from proxy while upstream is completely unavailable |

Maven example:

~~~text
com.example:catalog-api:2.4.0
  POM cached: Yes
  JAR cached: No
  Maven metadata needed: Depends on resolution mode
  Upstream: Disconnected

Conclusion: this dependency cannot be treated as "fully cached";
consumers may fail to download the JAR.
~~~

**Rule:** evaluate the **complete set of assets required by the workload**, not just a component name or an entry in the Nexus Search UI.

### Disconnection Is Not the Only Failure Mode

Distinguish among:

- Upstream genuinely down (service unresponsive).
- Nexus DNS failing to resolve the upstream hostname.
- Invalid TLS certificate or untrusted CA.
- Corporate firewall/proxy blocking outbound traffic.
- Upstream rate-limiting or returning 401/403 due to expired tokens.
- An administrator turning off **Online** on the Nexus proxy.
- Nexus online while its blob store or database fails.

**Turning off repository Online** tests something different from an **upstream outage**: when the repository is offline, Nexus refuses requests even for cached items. To assess offline availability properly, simulate **an unreachable upstream while Nexus, the proxy repository, and storage remain operational**.

## 5. Three Cache Settings to Inspect in Nexus

In Nexus Repository 3 administration, proxy repository settings typically include **Maximum component age**, **Maximum metadata age**, and **Negative cache / Not found cache**. Exact menu labels and units vary by version and format; consult documentation for your running instance.

### 5.1 Content/Component Maximum Age

This defines how long Nexus waits before **considering refreshing/rechecking cached content** according to format rules. It is not a schedule for deleting objects from the blob store.

For example, organizations often configure a high component age for immutable Maven releases to minimize upstream checks; for registries with mutable content/tags, setting it too high can expose clients to stale data.

**Do not assume increasing cache ages always increases availability.** If a request requires fresh metadata or an uncached package, a long cache age cannot conjure that artifact into existence. Values `0`, `-1`, and defaults carry version-specific semantics; never treat them as a “permanent offline mode” without consulting official documentation.

### 5.2 Metadata Maximum Age

Metadata describes available versions, dependencies, or tags. Examples:

- <code>maven-metadata.xml</code> for Maven snapshots and version lists.
- npm package metadata (packument) listing versions, dist-tags, and tarball URLs.
- Manifests/tags and related descriptors in Docker/OCI registries.

Metadata age governs **freshness** and discovery of newly published upstream versions. When upstream is down, cached metadata can allow certain requests to keep working, yet **uncached payloads remain cache misses**. For Maven snapshots or npm dist-tags, stale metadata can point to a version **no longer the latest**; document that risk clearly.

### 5.3 Negative Cache

Negative cache prevents Nexus from repeatedly forwarding lookups to upstream after confirming an item **does not exist** (typically HTTP 404) during the configured TTL.

Example:

~~~text
09:00  CI requests foo:9.9.9 -> upstream returns 404
09:01  CI retries -> Nexus may serve negative cache
09:05  Foo 9.9.9 is published upstream
09:06  Client may still get "not found" until TTL expires
~~~

Timestamps above are illustrative. **Negative cache does not cache successful artifacts.** It cannot help serve an uncached version during an upstream outage. When investigating “version just published yet Nexus still returns 404,” check TTLs and supported **invalidate cache** workflows rather than deleting metadata or blobs directly.

| Setting | Primary Problem Solved | Risk If Adjusted Uncontrolled |
|---|---|---|
| Component age | Reduces frequency of content rechecks/re-downloads | Too high: stale content if upstream permits overwrites |
| Metadata age | Balances freshness against metadata cache reuse | Too high: stale version lists/dist-tags/snapshots |
| Negative cache TTL | Cuts repeated queries for nonexistent resources | Holds stale not-found results after new versions appear |

Cache parameters govern **freshness**, and do not replace **checksum, signature, provenance, and immutability** verification.

## 6. Proxy Remote Status, Retries, and HTTP Errors

Nexus Repository tracks remote connection health; in many versions, a proxy can become **auto-blocked** after consecutive upstream failures and then periodically probe for recovery per policy. UI status strings and icons vary by version and repository type.

Avoid confusion:

| Status | Operational Meaning | Guarantees Cached Artifacts Are Readable? |
|---|---|---|
| **Proxy online, upstream healthy** | Nexus can use cache or query upstream | Not guaranteed if assets/metadata/permissions have issues |
| **Proxy online, upstream unreachable** | Nexus accepts requests; remote does not respond | **Depends on asset and cache state**, not guaranteed for all requests |
| **Remote auto-blocked** | Nexus limits outbound connection attempts per protection rules | Cached response behavior must be verified experimentally |
| **Repository set Offline / Online unchecked** | Nexus repository itself is unavailable for normal serving | Never use this to simulate an upstream outage |
| **Blob store/database error** | Nexus cannot read stored data | Even warm caches may fail to serve |

Client → Nexus HTTP status codes are triage signals, **insufficient alone to pinpoint root cause**:

| Client Outcome | Initial Possibilities to Check |
|---|---|
| 200/206 | Content served; verify exact bytes and whether upstream was contacted |
| 401/403 | Client permissions in Nexus or upstream/proxy auth; inspect logs and realms |
| 404 | Missing asset, negative cache, wrong URL/group, or other policy |
| 429 | Rate limit at upstream/gateway; inspect headers and context |
| 500/502/503/504 | Nexus, gateway, remote, timeout, or backend fault; correlate logs |
| Timeout | Client–Nexus, Nexus–upstream, or storage backend stall |

When an upstream errors while Nexus holds a cached object, depending on the request, format, and cache policy, Nexus may or may not serve it. **Do not infer availability from configuration docs alone without empirical testing.**

## 7. Evaluating by Artifact Format

### 7.1 Maven Releases: Test POMs, JARs, and Transitive Dependencies

Immutable Maven releases are usually cache-friendly; however, a single build can require many previously unrequested POMs, JARs, and plugins.

~~~text
com.example:catalog-client:1.3.0
  ├─ catalog-client-1.3.0.pom
  └─ catalog-client-1.3.0.jar

Transitive dependencies:
  ├─ org.slf4j:slf4j-api:2.x (POM + JAR)
  └─ org.example:another-lib:1.x (POM + JAR)

Build plugins:
  └─ maven-compiler-plugin and plugin dependencies
~~~

Each node can be an **independent cache hit or cache miss**. Warming only one JAR while forgetting plugins, parent POMs, or transitive dependencies will still break clean-runner builds during an upstream outage.

**Proper testing:** use an isolated Maven local repository, point explicitly to the Nexus endpoint, and run builds/resolution in isolation. Record the dependency tree and plugin resolution. Distinguish plugin repositories from dependency repositories when auditing mirrors/settings.

### 7.2 Maven Snapshots and Dynamic Versions

Maven snapshots rely on metadata and unique timestamps/build numbers; dynamic versions or ranges require metadata to select the right candidate. When upstream disconnects:

- If the client already knows an **exact timestamped asset** and Nexus holds both its POM and JAR, some accesses may continue.
- If the client must fetch fresh metadata to locate the latest snapshot, refresh paths can error or return stale data depending on policy.
- If upstream just published a new snapshot that never passed through Nexus, the proxy **cannot invent** that new build.

Because snapshots are mutable, **never rely on snapshots to guarantee offline builds**. For reproducible releases, use approved releases with recorded checksums and exact coordinates; snapshots belong in development/QA workflows governed by clear policies.

### 7.3 npm: Package Metadata, Dist-Tags, and Tarballs

An <code>npm install</code> does more than download tarballs. npm relies on package metadata to resolve semver ranges, dist-tags, and dependency graphs.

For example, `left-pad` might have a fixed-version tarball cached while package metadata cache is stale; a client querying `latest` may require metadata refresh. During an upstream outage, requests may fail to pick up new versions or error depending on settings.

Evaluate piece by piece:

1. Is package metadata (packument) cached in Nexus and usable?
2. Is the tarball for the **exact version** present in the blob store?
3. Are all transitive and optional dependencies present?
4. Do <code>package-lock.json</code>/<code>npm-shrinkwrap.json</code> lock exact versions and integrity hashes?
5. Is the npm client's registry URL pointing to Nexus rather than directly to the public registry?

A good lockfile limits version drift and aids reproducibility, yet **does not pre-download tarballs**. Warm the entire locked dependency graph and verify on a clean runner.

### 7.4 Docker/OCI: Manifests, Configs, and Layer Blobs

A Docker image consists of a manifest or OCI index, config blob, and multiple layers. A cache might hold certain layers while lacking the manifest or a newly referenced digest from upstream.

~~~text
myapp:2.4.0
  manifest/index digest  (required to resolve image)
  ├─ config blob digest
  ├─ layer digest A
  └─ layer digest B
~~~

Distinguish clearly:

- **Tag:** label such as <code>2.4.0</code> or <code>latest</code>, which can be reassigned if the registry permits.
- **Manifest/index digest:** content identifier; multi-platform indexes differ from single-platform manifests.
- **Blob/layer digest:** individual image pieces, never a substitute for the manifest/index.

A `docker pull` succeeding on a machine that already has the image/layers proves nothing about Nexus proxy warming. Pull through Nexus's **Docker proxy connector** from a clean Docker client or test daemon with a separate image store. For exact reproducibility, pin digests and test matching target platforms.

The **Docker Registry API** uses HTTP 401 challenge/Bearer token flows even on valid pulls; never judge whether a cached image can be pulled solely from `curl -I /v2/`.

## 8. Group Repositories Can Mask Upstream Issues

Many organizations configure Maven clients to read solely from `maven-public`, a group combining internal hosted repos and a Maven Central proxy. When Maven Central goes down, a build might still pass because:

- Internal artifacts come from **hosted**, independent of upstream.
- Public dependencies already sit in **proxy cache**.
- Maven's local cache already holds the files and skips contacting Nexus.

Document group members, ordering, and scope explicitly. Overlapping coordinates across members can obscure results; never test a group and conclude a **specific proxy** works offline.

~~~mermaid
flowchart LR
    C["Maven CI client"] --> G["maven-public (group)"]
    G --> H["maven-releases (hosted)"]
    G --> P["maven-central-proxy (proxy)"]
    P --> U["Maven Central (upstream DOWN)"]
    H --> R["Internal artifacts still served"]
    P --> S["Warm cache: depends on freshness and assets"]
    P --> F["Cache miss: cannot download from upstream"]
~~~

**Tests should cover two layers:** test the **direct proxy** to measure raw cache capability, then test the **group endpoint** to reflect real CI/CD client experience. Both complement each other and are not interchangeable.

## 9. Preparing a Safe Outage Experiment

Never cut production Nexus Internet access or alter global DNS just to test caching. Run tests in **lab/staging** with a dedicated Nexus proxy and test upstream, or an approved firewall block scoped **strictly to the Nexus → upstream path**.

### Checklist of Details to Lock Down

| Item | Questions |
|---|---|
| **Nexus version** | Which release/edition is running? Where are cache settings and proxy statuses? |
| **Endpoints** | Which proxy, hosted, and group repos will be tested? Exact HTTP(S) URLs? |
| **Upstream** | Host/port, authentication, rate limits, or corporate egress proxy? |
| **Storage** | Are data directory, database, and blob store healthy with free capacity? |
| **Credentials** | Which user reads from Nexus; does the account have read rights on target repos? |
| **Cache configuration** | Component age, metadata age, negative cache TTL, and current values? |
| **Workload** | Artifact set from lockfiles, Maven dependency trees, or image digest lists? |
| **Test controls** | Outage duration, rollback steps for upstream block, change authority, and monitoring? |

Select at least two test artifacts:

- **Asset A — cached:** an immutable release with exact version/path and SHA-256 confirmed by downloading through Nexus before the outage.
- **Asset B — uncached:** a different version/path existing on upstream, **never yet downloaded by this proxy**, designated to test a cache miss.

Ideally also include:

- **Asset C — metadata needing refresh:** snapshot/version list or npm package metadata past its refresh window.
- **Asset D — negative cached:** a initially nonexistent path created afterward on the test upstream to inspect TTL behavior.

Avoid using private packages or production credentials as demo payloads unnecessarily.

## 10. Step 1: Establish a Baseline Before Isolating Upstream

### Ensure Nexus Actually Uses the Test Upstream

In the Nexus Repository admin UI, confirm the proxy repo is **Online**, Remote storage URL is accurate, storage health is good, and no errors appear. Record cache parameters, test timestamps, and client routes.

For a Maven test proxy, select a known fixed release asset path:

~~~bash
# URLs are illustrative; substitute an asset present on your test upstream.
PROXY_BASE="https://nexus.example.internal/repository/maven-central-proxy"
WARM_PATH="org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar"
WARM_URL="$PROXY_BASE/$WARM_PATH"

mkdir -p ./proxy-outage-test

curl --fail --show-error --silent \
  --output ./proxy-outage-test/warm-before.jar \
  "$WARM_URL"

sha256sum ./proxy-outage-test/warm-before.jar
~~~

Before running, verify the illustrative version actually exists on the chosen upstream. If the repository is private, supply credentials safely per organizational policy; never embed passwords in URLs or logs. Confirm the downloaded file is a valid JAR rather than an HTML login page.

**Prove Nexus cached the artifact:** inspect request logs, proxy asset/component entries, or relevant metrics. An HTTP 200 via proxy shows a successful download, yet on the first run Nexus may have just pulled it from upstream.

### Save Baseline Evidence

~~~yaml
test_run:
  nexus_version: "VERIFY_ACTUAL"
  repository: "maven-central-proxy"
  warm_asset: "org/slf4j/slf4j-api/2.0.16/slf4j-api-2.0.16.jar"
  warm_sha256: "SHA256_FROM_ACTUAL_COMMAND"
  upstream_reachable_before: true
  cold_asset: "OTHER_VERSION_CONFIRMED_UNCACHED"
  component_age_minutes: "ACTUAL_VALUE"
  metadata_age_minutes: "ACTUAL_VALUE"
  negative_cache_ttl_minutes: "ACTUAL_VALUE"
  test_environment: "STAGING"
~~~

This is a **result record template**, not a Nexus config file. Never guess TTLs or checksums from artifact names. If Nexus uses a group, also record group members and which proxy actually handled the request.

## 11. Step 2: Isolate Upstream While Keeping Nexus Running

Perform one of these options in the **lab**:

1. Stop a team-owned mock/test upstream server.
2. Apply a firewall/network policy **blocking egress only** from test Nexus to the exact upstream host/port.
3. Point to a test proxy/gateway returning errors/timeouts upstream without touching the client → Nexus path.

Before and after, verify:

- Nexus UI/API and repository endpoints remain reachable from clients.
- Nexus DB and blob store remain healthy.
- Upstream host is unreachable **from Nexus's runtime environment**, not just from the tester's laptop.
- Client caches are isolated or direct HTTP tools are used instead of relying on Maven/npm/Docker local caches.
- **Immediate rollback** of the upstream block is ready when the test finishes.

Never **toggle the repository Offline** as a substitute for simulating a remote outage. That changes the availability of Nexus itself and prevents observing warm-cache behavior during an upstream link loss.

## 12. Step 3: Compare Warm Cache and Cold Cache

### Retest the Warm Asset

~~~bash
curl --show-error --silent \
  --output ./proxy-outage-test/warm-during.jar \
  --write-out 'HTTP %{http_code}\n' \
  "$WARM_URL"

sha256sum ./proxy-outage-test/warm-during.jar
~~~

Mark **PASS** only if HTTP status shows proper asset delivery, the file downloads intact, and SHA-256 **matches baseline**. If 401/403/5xx or an HTML error body returns, never count it as a valid JAR just because <code>sha256sum</code> computes a hash.

In Bash, compare exact bytes after verifying HTTP success:

~~~bash
cmp -s \
  ./proxy-outage-test/warm-before.jar \
  ./proxy-outage-test/warm-during.jar
~~~

Exit code 0 means identical bytes. If it fails, check endpoints, cache freshness, reverse proxies/CDNs, whether upstream content changed, and other cache layers.

### Test the Uncached Asset

Using a **cold asset** URL prepared independently prior to the outage:

~~~bash
COLD_URL="https://nexus.example.internal/repository/maven-central-proxy/REPLACE_WITH_COLD_ASSET_PATH"

curl --show-error --silent \
  --output ./proxy-outage-test/cold-response.bin \
  --write-out 'HTTP %{http_code}\n' \
  "$COLD_URL"
~~~

Requests typically fail to retrieve the full artifact because Nexus cannot fetch from upstream. Inspect body/status and logs to distinguish **not found, upstream unreachable, timeout, auth failure**, and negative caching. Never treat HTTP 404 as proof the artifact does not exist upstream while the upstream is isolated.

### Measure When Cache Reaches Refresh Age

Another test is adjusting cache ages **in the test environment** or waiting past the configured refresh window, then re-requesting assets/metadata while upstream remains down. Record actual behavior, as outcomes vary by content type, Nexus version, and TTL controls.

**Never alter production TTLs for ad-hoc experiments without approval**, especially for snapshots, npm dist-tags, and mutable Docker tags.

## 13. Step 4: Test Maven Builds on a Clean Runner

Beyond single-asset checks, test a multi-dependency/plugin build. Specify an isolated Maven local repo to avoid workstation caches:

~~~bash
# Assumes settings-nexus.xml mirrors/resolves strictly through the tested Nexus.
mvn -B -ntp -s settings-nexus.xml \
  -Dmaven.repo.local=./proxy-outage-test/m2-clean \
  dependency:go-offline
~~~

This fetches many declared project plugins and dependencies. **<code>dependency:go-offline</code> does not guarantee every dynamic plugin, classifier, or custom build step is pre-resolved.** Follow up with an actual build/verify run:

~~~bash
mvn -B -ntp -s settings-nexus.xml \
  -Dmaven.repo.local=./proxy-outage-test/m2-clean \
  verify
~~~

**Important clarification:** <code>mvn -o</code> is **Maven client offline mode**, requiring files in the local Maven repository; it is **not** a test of Nexus proxy serving during an upstream outage. To measure Nexus cache, clients must still talk to Nexus while their local repo is isolated.

If the build fails, record the first unresolved package/plugin, exact URL/client response, proxy status, and cache condition; separate uncached files from stale metadata needing refresh.

## 14. Step 5: Measure npm and Docker Under Realistic Workloads

### npm with Lockfile and Isolated Cache

In a test workspace with a trusted <code>package-lock.json</code>, point the registry URL to the **Nexus npm proxy/group** using an isolated cache:

~~~bash
npm ci \
  --registry="https://nexus.example.internal/repository/npm-proxy/" \
  --cache="./proxy-outage-test/npm-clean-cache" \
  --prefer-online
~~~

Note: npm configuration may define scope-specific registries in <code>.npmrc</code>; verify every dependency hits the Nexus endpoint. Depending on npm version, <code>--prefer-online</code> adjusts client cache revalidation; the goal here is forcing the client to contact the registry instead of trusting stale local cache. **Never run <code>npm cache clean --force</code> on a shared workstation** solely for a test.

Measure installed package count, missing tarballs, metadata errors, and runtime.

### Docker with Isolated Image Cache

With a configured Docker proxy connector/hostname, an example:

~~~bash
docker pull "docker-proxy.example.internal/library/alpine:3.20"
~~~

Image name, host, and tag are illustrative. For a valid test, use a fresh image store or isolated daemon/runner, ensuring the **tag/manifest + all required layers** were pulled through Nexus during baseline. If the Docker daemon already cached the image locally, success says nothing about Nexus.

For multi-architecture images, specify the target platform (e.g., amd64/arm64); one tag can point to a **manifest list/index** covering multiple platform manifests. A warm cache for amd64 **does not prove** arm64 layers are cached.

If the registry requires Bearer tokens, verify realms and auth flow under your Nexus config; an initial HTTP 401 challenge is not necessarily an error.

## 15. Test Matrix and Evaluation Criteria

A test must conclude per **request category**, not merely “Nexus alive/dead”:

| Test Case | Preparation | PASS Criterion |
|---|---|---|
| Warm Maven release JAR | Bytes and SHA-256 recorded pre-outage | Exact JAR retrieved, hash matches |
| Warm Maven POM | POM cached | Valid POM downloaded, coordinates/deps intact |
| Cold Maven artifact | Absent from proxy cache, present on test upstream | Failure accurately recorded, never mislabeled a cache hit |
| New Maven build on clean runner | All dependencies/plugins route via Nexus | Build/verify passes during upstream isolation when assets suffice |
| Stale Maven snapshot metadata | Snapshot cached, upstream unreachable | Actual served metadata/assets recorded; never claim fresh unverified |
| npm package with lockfile | Package + transitive tarballs warmed | <code>npm ci</code> succeeds, integrity valid |
| Docker exact manifest digest | Manifest, config, layers warmed | Pull succeeds from clean client, digest matches |
| Uncached new Docker tag | Upstream has tag, never pulled via proxy | Expected failure recorded and categorized |
| Negative cache | Test path previously returned 404 | Distinguish TTL-held 404 from post-invalidate/expiry behavior |
| Upstream recovery | Remove egress block / restore test upstream | Cold artifact downloads cleanly, proxy status recovers |

### Suggested Metrics

**Outage request servability rate**:

~~~text
Availability (%) =
  100 × (valid test requests succeeded with accurate content)
        / (total valid test requests)
~~~

**Outage build completion rate**:

~~~text
Offline-upstream build success (%) =
  100 × (CI builds completed during upstream isolation)
        / (total CI builds executed in test)
~~~

These are **empirical metrics**, not automatic Nexus SLAs. Document workload sample, duration, Nexus version, TTL conditions, cache warm ratio, endpoints, client cache state, and topology. A high score across 10 cherry-picked requests does **not** prove every organizational build survives an upstream outage.

Also monitor:

- P50/P95/P99 download latency, including timeouts.
- HTTP status codes per repo/format/path and remote attempt counts.
- Cache hit/miss counters from logs/metrics where exposed by deployment.
- Uncached needed assets (*coverage gaps*).
- Blob store growth and downloads expanding cache size.
- Outage detection time, auto-block duration, and recovery time after upstream returns.

## 16. Ways to Improve Servability During Upstream Outages

### 16.1 Pin Versions, Use Lockfiles, and Enforce Immutability

CI builds using pinned versions, dependency lockfiles, and checksums make it far easier to **warm the entire dependency graph** than using version ranges, <code>latest</code>, <code>SNAPSHOT</code>, or mutable image tags. This also reduces supply chain risk.

**Do not treat a proxy cache as your sole trusted store for releases.** If critical artifacts need long-term retention or strict immutability, consider copying/promoting approved versions into an **internal hosted repository** with origin, license, and checksum verification. Hosted serves organization-managed artifacts without needing upstream access for those assets.

### 16.2 Purposeful Cache Warming

Ahead of major releases, run a job while upstreams are healthy to:

1. Resolve Maven/Gradle dependencies through Nexus using a clean local cache.
2. Run <code>npm ci</code> with lockfiles against the Nexus registry.
3. Pull exact required Docker manifests/indexes and platform layers.
4. Inventory actual downloaded assets/digests and verify checksums.
5. Rehearse with test upstream isolated to confirm **zero cache misses**.

**Prewarming does not sync the entire upstream.** Versions released after prewarming or previously unhit optional dependencies will still be absent.

### 16.3 Design Sensible Cache Expiration

Common trade-offs:

| Priority | Consideration | Cost |
|---|---|---|
| Snapshot/tag freshness | Refresh metadata frequently | Higher upstream dependence during refreshes |
| Immutable release readability | Cache content long enough per policy | Requires checksum verification and immutability assurance |
| Reduce not-found traffic | Enable negative cache with fitting TTL | Newly published versions may return temporary 404s |
| Fail fast on remote faults | Reasonable timeouts, monitoring, and auto-blocking | Too short a timeout risks false failures on slow upstreams |

No single TTL is optimal for all Maven/npm/Docker repositories. Tailor by content type and update cadence; validate against your Nexus version and monitor outcomes.

### 16.4 Define Availability Tiers by Business Need

Classify workloads:

- **Deployment & rollback critical:** release artifacts must be guaranteed via hosted repos or verified caches, backed up and restorable.
- **Routine builds:** can tolerate delays on brand-new dependencies during upstream outages.
- **Experimental snapshots/nightlies:** accept higher freshness variance with clear disruption notices.

Nexus proxies are only one layer; you still need sound storage, database, backup/restore, read RBAC, TLS, rate-limit management, and CI runner availability.

## 17. Runbook for a Real Upstream Outage

### Detection

Common signals:

- Multiple CI jobs fail dependency resolution or image pulls simultaneously.
- Nexus proxies log remote connection errors, timeouts, or auto-blocked status.
- **Previously downloaded** artifacts still work while new versions fail.
- Maven Central/npm/Docker upstream reports an outage or egress links drop.

**Verify Nexus itself is healthy first:** UI/API, database, blob store, ingress networking, and account access. Do not blame upstream when Nexus itself cannot read its cache.

### Impact Triage

1. Record affected proxy repositories, upstream URLs, and failure window.
2. Separate requests by **hosted vs. proxy vs. group** and Maven/npm/Docker format.
3. Distinguish **cache misses** from **metadata refreshes**, 401/403 permissions, 404 negative caches, and storage errors.
4. Identify which pipelines can rely on pinned/cached artifacts and which require new dependencies.
5. Assess using **internal hosted** repos for approved artifacts instead of switching URLs to unvetted sources.

### Stabilizing the Service

- Prevent infinite retry loops across thousands of CI jobs that overload Nexus and upstream.
- Pause jobs requiring **uncached** dependencies or adjust release windows; never globally rewrite TTLs during an emergency.
- Keep Nexus endpoints stable for clients; do not reorder group members or open anonymous access just to “keep builds green.”
- Never disable TLS verification, point to untrusted mirrors, or skip checksum verification.
- Coordinate with network/DBA teams on DNS, CAs, firewalls, outbound proxies, quotas, and timeouts.

### Recovery and Verification

1. Restore Nexus → upstream connectivity under change control.
2. Confirm proxies return to healthy remote status without auth/TLS errors.
3. Re-read a **warm asset** and fetch a **cold asset** that failed during the outage.
4. Verify updated snapshot/npm metadata if workloads require it; when invalidating cache, use only Nexus-supported admin actions.
5. Re-run Maven verify, npm ci, and Docker pull on clean runners for the affected dependency sets.
6. Check checksums/digests and logs to ensure no wrong artifacts entered via cache/group changes.
7. Document timeline, impact, cache coverage, root cause, and preventive actions.

**Avoid “wiping the whole proxy cache and re-downloading” as a first response.** If upstream remains unstable, wiping destroys your ability to serve warm content. Deleting blob store files directly can also corrupt metadata consistency and lose data.

## 18. Common Errors and Diagnostic Reasoning

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Some JARs work, others return 502/504 | Warm cache vs. upstream miss/refresh | Test exact JAR/POM, remote request logs, TTLs |
| Maven CI passes on laptop yet fails on clean runner | Laptop holds local Maven cache | Use isolated <code>-Dmaven.repo.local</code>, trace requests to Nexus |
| Maven POM downloads yet JAR fails | POM cached, JAR uncached or blob error | Test individual assets and storage/logs |
| Snapshots do not update after upstream recovers | Metadata TTL, negative cache, or Maven client cache | Compare Nexus/upstream metadata, client update policy |
| npm returns old copy despite new upstream publish | Stale packument/dist-tag, TTL, or client cache | Inspect <code>npm view</code>, lockfile, registry URL |
| Docker pull fails while another host works | Other host had local images/layers; proxy lacks manifest/layers | Test on clean daemon, record tag/digest/platform |
| Proxy returns 404 though upstream has package | Active negative cache, wrong URL, or package absent upstream | Check TTL, invalidate per UI/docs, and retry |
| Nexus reports auto-blocked | Remote/TLS/DNS/rate-limit/network failure | Inspect proxy status and logs, fix connectivity root cause |
| All cached assets fail to read | Repository Offline, permissions, DB/blob store, or ingress fault | Check Online state, RBAC, backend storage, and HTTP codes |
| Cache grows rapidly and fills disk | Over-aggressive prewarming or unbounded retention | Measure blob store, supported cleanup policy, and compaction |

**Analyzing per asset + cache state + request origin** is always far more useful than merely asking “Does Nexus have caching enabled?”.

## 19. Capstone Practice Scenario: Maven and Docker During an Upstream Outage

**Context:** a team uses Nexus for Java CI and container deployments. Nexus hosts:

~~~text
maven-central-proxy  -> Maven Central
maven-releases       -> internal hosted
maven-public         -> group(maven-releases, maven-central-proxy)
dockerhub-proxy      -> Docker Hub
~~~

Last week, runners downloaded <code>slf4j-api</code>, several Maven plugins, and base image <code>alpine</code>. Today, connectivity from Nexus to Maven Central and Docker Hub drops.

**Requirements:**

1. Prove Nexus still serves internal hosted artifacts.
2. Test a warm release JAR through the proxy; compare SHA-256 before and during the outage.
3. Test an **uncached** plugin/dependency using a clean Maven local repository runner.
4. Test a Docker image with fully warm manifests/layers and an uncached new image/tag on a test daemon.
5. Record success counts, HTTP codes, latencies, cache states, and causes.
6. Evaluate whether to prioritize prewarming, digest pinning, internal hosted repos, or TTL tuning.
7. After upstream recovers, confirm cold package pulls succeed with matching checksums.

**Completion criteria:**

- Clearly separate **Nexus health** from **upstream health**.
- Provide evidence showing which exact assets Nexus served from cache.
- Explicitly note **one succeeding asset does not represent an entire build**.
- Explain cache misses and stale metadata from actual state rather than misinterpreting 404 as “absent upstream.”
- Cause zero production disruption and delete no real data during testing.

### Self-Check Questions

1. Why can a Maven build that ran on a laptop still succeed when the Nexus proxy lacks a warm cache?
2. How does a cache hit differ from a cache miss and stale metadata?
3. If a Maven POM is cached while its JAR is uncached, what happens when the upstream goes down?
4. Why should you not uncheck Online on a Nexus proxy to simulate an upstream outage?
5. When does negative cache reduce load, and when can it cause stale 404s?
6. Why does npm with a lockfile still require prewarming transitive tarballs?
7. Why is the existence of Docker layers insufficient to guarantee an image can pull via Nexus?
8. Does a Docker tag cached for amd64 guarantee arm64 builds succeed? Why?
9. During an outage, when should you promote artifacts to internal hosted rather than waiting on a proxy?
10. Which criteria justify concluding “outage availability meets the team's requirements”?

## 20. Availability Assessment Checklist

- [ ] Identified exact **Nexus version/edition**, proxy/group/hosted repos, and upstreams.
- [ ] Recorded Content/Component Maximum Age, Metadata Maximum Age, and Negative Cache TTL.
- [ ] Kept **Nexus repository Online** during testing; isolated only the upstream link in an authorized environment.
- [ ] Prepared **warm assets**, **cold assets**, and **metadata needing refresh** beforehand.
- [ ] Separated **client local caches** from **Nexus proxy caches**.
- [ ] Re-downloaded warm artifacts and verified SHA-256 or OCI manifest digests.
- [ ] Verified full Maven POMs/JARs/plugins/transitive dependencies, npm tarballs/metadata, or Docker manifests/layers.
- [ ] Tested both direct proxy and group endpoints to validate real CI/CD behavior.
- [ ] Logged HTTP statuses, latencies, cache hits/misses/remote errors, and per-workload results.
- [ ] Recognized actual proxy limits: missing caches cannot synthesize artifacts while upstream is down.
- [ ] Prepared an outage runbook, prewarming/immutable-release/backup plan, and recovery criteria.
- [ ] Restored upstream connectivity, verified cold artifacts and metadata, without reckless cache deletion.

## 21. Conclusion

**A Nexus proxy can keep build pipelines running when an upstream loses connectivity, but only for content and metadata genuinely servable under current cache state and policies.** Availability is not a binary “on/off” switch on a proxy. It depends on **cache coverage, freshness, artifact types, Nexus version, networking, DB/blob store health, and client behavior**.

Accurate evaluation requires controlled testing: **warm beforehand → isolate upstream while keeping Nexus online → retest with clean clients → verify checksums/digests → test cold assets and metadata → restore upstream**. By combining pinned versions, dependency-graph prewarming, hosted storage for critical artifacts, and cache hit/miss monitoring, DevOps teams can limit outage blast radius without sacrificing artifact integrity or traceability.
