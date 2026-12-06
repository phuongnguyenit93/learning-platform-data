# Tuning Caches Based on Freshness and Source Stability

> **Chapter:** Performance  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — learn to operate Sonatype Nexus Repository to manage, distribute, and control artifacts across build and release pipelines, including hosted/proxy/group repositories, Maven, npm, Docker registry, retention policies, access control, CI/CD, backup, and troubleshooting.

## Learning Objectives

After this lesson, you will be able to:
1. Explain how cache freshness differs from retention/cleanup and cache eviction.
2. Distinguish Maximum Component Age, Maximum Metadata Age, and Negative Cache TTL.
3. Choose cache ages based on artifact immutability and upstream metadata update frequency.
4. Balance freshness, cache hit ratio, outbound requests, and upstream rate-limiting risk.
5. Recognize caching impacts across proxy repositories, group repositories, and client package managers.
6. Use Invalidate Cache at the right time and understand which data is affected.
7. Design before/after measurements, resolve stale caches, and avoid load spikes caused by invalidation.

## 1. What Is Cache Freshness?

A Nexus proxy repository stores content fetched from a remote repository to serve subsequent requests. When a request arrives, Nexus checks its local cache; if the content is present and still valid per cache settings, Nexus can serve it from local storage. When the cache needs revalidation, Nexus contacts upstream to verify/update according to format semantics.

Cache freshness answers the question: **Should Nexus continue trusting cached data, or ask upstream to check for changes?** This differs from retention:

| Concept | Question | Mechanism |
| --- | --- | --- |
| Cache freshness | When should upstream be checked for newer components/metadata? | Maximum Component Age, Maximum Metadata Age |
| Negative cache | How long should a "not found" result be kept before asking upstream again? | Not Found Cache TTL |
| Retention/cleanup | Which components are kept or deleted from the repository? | Cleanup policy/task |
| Blob storage compaction | When is physical disk space reclaimed after content is deleted? | Compact blob store |
| Client cache | How long does the package manager/OS keep its own local copy? | Maven, Gradle, npm, Docker, or other client settings |

Lowering Maximum Component Age does not delete cached components; it causes Nexus to check the remote earlier on the next request. Conversely, cleanup policies remove content based on retention conditions, not as a metadata refresh mechanism.

## 2. Three Key Cache Settings on Proxy Repositories

Nexus provides critical cache settings on proxy repositories:

| Setting | Applies To | Meaning |
| --- | --- | --- |
| Maximum Component Age | Cached components/files | Maximum age before Nexus checks the remote to see if the component was redeployed/changed |
| Maximum Metadata Age | Metadata such as package indexes, version lists, or format metadata files | Wait time before fetching fresh metadata from the remote |
| Not Found Cache TTL | Non-existent component results (404) | How long to retain a "not found" result before retrying the remote |

Values are entered in **minutes**. For example, `1440` minutes equals 24 hours. A common default across many proxy repositories is 1440 minutes, though actual configuration should be verified per repository, version, and format.

### 2.1. Maximum Component Age

This setting controls when Nexus checks the remote for an already-cached component. Per Sonatype documentation:

- A positive value, e.g., `1440`: only queries the remote when the cached component is older than the configured minutes.
- `0`: requires checking the remote on every component request, increasing outbound requests and potentially reducing cache benefits.
- `-1`: disables remote rechecks for redeployed components; content is treated as immutable under policy assumptions.

The `-1` value is only suitable when upstream strictly enforces immutability and the organization accepts not automatically detecting content replaced at the same coordinates. Do not use it for sources or repositories that allow overwriting the same path/version when freshness is required.

### 2.2. Maximum Metadata Age

Metadata changes more frequently than binary artifacts. For instance, Maven `maven-metadata.xml`, npm package metadata, or version lists update whenever upstream publishes a new release.

Lowering Maximum Metadata Age makes Nexus check metadata more often, surfacing new versions sooner at the cost of more requests to the remote. Raising the value reduces outbound traffic while increasing the window during which stale metadata may be served.

Sonatype documentation notes that for component metadata, Nexus uses the greater of Maximum Component Age and Maximum Metadata Age before rechecking. Therefore, lowering metadata age alone while component age remains very large may not yield the expected refresh behavior when metadata is governed by that rule. Check behavior for your exact format and current version.

### 2.3. Negative Cache (Not Found Cache)

When a client requests a package/version that does not exist yet, upstream may return 404. Nexus can cache the Not Found result to avoid repeatedly calling upstream for the same component.

Negative caching is helpful when:
- Consumers repeatedly request non-existent coordinates.
- Build tools retry failed lookups multiple times for an invalid package/version.
- Public upstreams enforce rate limits or protection against excessive requests.

However, negative caching can delay a newly published upstream version from appearing immediately through the proxy. When upstreams release frequently, lowering Not Found TTL shortens the wait; in exchange, requests for missing coordinates generate more outbound traffic.

Negative cache TTL is independent of Maximum Component Age and Metadata Age. Tune it based on new-package polling patterns and 404 request rates rather than setting it to the minimum by default.

## 3. Source Stability Determines Cache Age

Cache policies should be based on actual upstream behavior, not just format names:

| Source Type | Characteristics | Caching Direction |
| --- | --- | --- |
| Immutable release repository | A version/path is never overwritten | Long component age or `-1` may make sense; metadata age matched to release cadence |
| Mutable snapshot repository | Same snapshot coordinate can point to newer builds | More frequent component/metadata rechecks |
| Public package registry | Release packages usually immutable; metadata updates | Component age longer than metadata age in many cases |
| Internal staging feed | New versions appear frequently; indexes update continuously | Lower metadata age and negative TTL as needed |
| Unstable vendor repository | Content/metadata may change or be pulled | Appropriate rechecks, digest pinning, and internal mirroring of critical artifacts |
| Rate-limited/flaky upstream | Remote requests are expensive or failure-prone | Longer cache if freshness policy permits; monitor stale risk |

Do not assume public registries are always immutable or every internal repository is mutable. Verify deployment policies, versioning rules, metadata update cadence, and upstream agreements.

### 3.1. Immutable Artifacts and Mutable Metadata

For Maven, as an example:

- The release JAR/POM for `org.example:payment-api:2.4.1` should not change after publish.
- `maven-metadata.xml` changes when new versions are published or snapshot metadata updates.

In this case, component caches can be kept longer while refreshing metadata more often. However, exact behavior depends on how Nexus applies both age values and Maven/group metadata caching. Test directly with your active repository topology.

### 3.2. Snapshots and Prereleases

Snapshots can change frequently, so `Maximum Component Age = -1` can cause clients to keep receiving stale content under the cache policy. If downstream builds need fresh snapshots quickly, consider lower component/metadata ages and inspect how the format represents timestamped snapshots.

For prereleases or internal feeds, check both metadata version indexes and binary downloads. A version appearing in the index before its assets are fully available can cause consumer download failures.

## 4. Balancing Freshness and Performance

Every time a cache needs revalidation or metadata fetch, an outbound request may occur. Overly short policies increase:

- Requests to upstream and risk of rate limiting.
- Build latency when requests wait on the remote.
- Dependency on upstream availability/DNS/TLS.
- Load on Nexus, the network, and remote services.

Overly long policies increase:

- Delay before new versions become visible.
- Duration during which stale metadata is served.
- Risk of missing content changes on mutable sources.
- Duration stale 404 responses persist after a component is published.

Evaluate the trade-off:

~~~mermaid
flowchart TD
    A["Choose cache age"] --> B{"Upstream immutable?"}
    B -->|Yes| C["Longer component age"]
    B -->|No / unclear| D["More frequent component rechecks"]
    C --> E{"Metadata changes often?"}
    D --> E
    E -->|Yes| F["Lower metadata age as needed"]
    E -->|No| G["Keep metadata age longer"]
    F --> H["Measure cache hits, remote requests, freshness delay"]
    G --> H
    H --> I["Adjust per baseline and upstream limits"]
~~~

Do not optimize solely for cache hit ratio. A high cache hit ratio where new versions fail to appear within the required release window may miss requirements. Conversely, a metadata age of `0` can trigger request storms on busy feeds.

## 5. Sample Initial Configuration Matrix

The following table is only an experimental starting point, not a mandatory default:

| Proxy Type | Component Age | Metadata Age | Negative TTL | Rationale |
| --- | ---: | ---: | ---: | --- |
| Public Maven release | Long, or `-1` if immutability is guaranteed | 60–1440 min depending on version discovery needs | Based on 404 rate; usually doesn't need to be very low | Stable binary releases; metadata updates |
| Maven snapshots | 0–60 min where fresh snapshots are needed fast | 0–60 min | Low if snapshots are freshly produced | Snapshots can change continuously |
| npm public proxy | Longer for immutable tarballs | Lower if new versions/dist-tags must appear fast | 15–60 min depending on package churn | Package metadata/dist-tags change often |
| Internal staging feed | Low, matching release cadence | Low | Low | Versions are published frequently |
| Unstable/rate-limited upstream | Longer if staleness is acceptable | Tuned to freshness requirements | Avoid rapid 404 retries | Reduce remote dependency and request storms |

Before deploying, confirm which settings are supported on your specific format/repository. The examples above do not imply every format uses all three settings with identical semantics.

## 6. Negative Cache and New Versions Not Appearing

A common scenario:

1. CI job A queries `com.acme:shared-lib:3.1.0` before the release is published.
2. Upstream returns 404; Nexus caches the Not Found result.
3. The release pipeline publishes `3.1.0` to upstream.
4. CI job B continues querying via the proxy and still gets 404 until the negative cache expires or is invalidated.

Resolution:
- Confirm the component exists directly at upstream.
- Check the repository Not Found cache TTL and when the cache entry was written.
- Use **Invalidate Cache** when an immediate refresh is needed per runbook, or wait for the TTL to expire.
- Verify consumer queries via the proxy after invalidation.

Do not reduce TTLs across the entire proxy just to fix one package publish race if a narrower invalidation suffices. Also review pipeline ordering so consumer builds do not query packages before publishing finishes.

## 7. Invalidate Cache: Intentional Refreshing

Repository Actions → **Invalidate Cache** expires cache ages for components/metadata, purges the Not Found cache, and refreshes group member metadata/caches as described by Sonatype.

Important points:

- Invalidate Cache does not immediately re-download all components.
- It does not delete cached components from local storage.
- Content is rechecked/re-fetched when the next request arrives.
- Invalidating a group repository can affect its proxy/hosted members and cached data such as Maven metadata.

Therefore, invalidation is an action requesting a refresh on next access, not a storage clear or repository cleanup.

### 7.1. When Should You Invalidate?

- A new version was published, yet the proxy still returns Not Found.
- Upstream metadata changed and a release pipeline needs to see it immediately.
- After an approved upstream change, metadata must be forced to recheck.
- Investigating a confirmed stale cache state.

Do not run invalidation on a tight recurring schedule without data. Many concurrent consumers after an invalidation can trigger a wave of cache misses and heavy outbound fetches.

### 7.2. Group Cache and Member Repositories

Group endpoints can cache merged metadata or reflect member behavior. Invalidating a group can impact member caches; read Sonatype's description and assess scope before acting.

With Maven, merged metadata at the group level can cause situations where a proxy member refreshed yet the group still returns old metadata. Identify whether the stale cache lives in the proxy, the group, or the Maven client before invalidating.

## 8. Measuring Cache Hits/Misses and Outbound Load

Before making changes, collect a baseline:

| Metric | Usage |
| --- | --- |
| Inbound requests | Number of client requests hitting Nexus |
| Outbound/upstream requests | Number of requests Nexus sends to remotes |
| Cache hits/misses | Ratio of requests served from cache vs requiring upstream |
| Inbound/outbound bytes | Volume downloaded/uploaded through the proxy |
| Metadata refresh count | Frequency of metadata revalidation |
| 404/negative-cache hits | Frequency of lookups for non-existent components |
| Latency p50/p95/p99 | Consumer latency and remote fetch latency |
| Upstream errors/rate limits | Timeouts, 429s, 5xx, or DNS/TLS failures |

Not every cache hit/miss metric is exposed out of the box in every Nexus version. Sonatype provides instructions for calculating cache hits/misses in proxy-node architectures from inbound/outbound metrics on the metrics endpoint. If an instance does not expose the metric directly, it can be inferred from request logs, proxy logs, or edge telemetry, provided the calculation method and limitations are documented.

Estimated hit ratio formula:

\[\text{Hit Ratio} = \frac{\text{Requests served from cache}}{\text{Total eligible requests}} \times 100\%\]

Do not use total inbound requests as the denominator if outbound metrics cover other request types or one client request triggers multiple remote calls. Define matching request sets before comparing.

## 9. Cache Settings by Ecosystem

### 9.1. Maven

Maven requires separating component artifacts from metadata. Release JARs/POMs are typically immutable; `maven-metadata.xml` and SNAPSHOT metadata can change when new versions or snapshots are published.

Check:
- Maven proxy `Maximum Component Age` and `Maximum Metadata Age`.
- Whether upstream snapshot policy permits redeploying the same snapshot coordinate.
- Whether a group directly contains proxy members.
- Whether the Maven client has its own metadata cache or offline mode enabled.
- After refreshing, run `mvn -U` on a test client to actively check updates on the Maven side; `-U` does not replace Nexus cache invalidation.

**Version warning:** Sonatype release notes document an issue in Nexus Repository 3.90.0–3.92.x where some flat Maven groups with proxy repositories as direct members could serve cached merged `maven-metadata.xml` indefinitely even when proxy metadata age was `0`. Documentation lists upgrading to 3.93.0 as the fix, with invalidating the group cache via the appropriate API as an interim workaround. Check the release notes for your exact version before assuming this is the root cause.

### 9.2. npm

npm has package metadata, version lists, and dist-tags like `latest`; tarballs are normally immutable content for a specific version. If metadata age is too long, newly published versions or dist-tags may not appear even though the package exists.

Test using `npm view` through the proxy/group and download the exact version. Right after publishing, check upstream first, then inspect the negative cache or metadata cache on the proxy/group. Do not assume running `npm cache clean` on the client clears the Nexus cache.

### 9.3. NuGet

NuGet proxies involve metadata/search and package content flows. A cached 404 package/version can stay hidden after upstream receives the package. Check the source URL, v2/v3 endpoints, and Not Found TTL.

### 9.4. Docker/OCI

Docker registries use manifests, tag lists, and blobs/layers. Tags can be mutable; content-addressed digests are stable. Separate refresh requirements for tags/manifests from caching immutable blob layers when evaluating behavior by repository format/version.

### 9.5. PyPI, Go, and Raw

PyPI has project/version metadata and wheels/sdists; Go has module version metadata and module zips; Raw typically lacks standard metadata resolution. Specific cache settings and applicability depend on the repository recipe. Test each format with a real client rather than applying one Maven matrix across all formats.

## 10. Relationship Between Nexus Cache and Client Cache

Requests can pass through multiple cache layers:

~~~mermaid
flowchart LR
    C["Maven/npm/Docker client cache"] --> N["Nexus group"]
    N --> P["Nexus proxy cache"]
    P --> U["Remote upstream"]
~~~

Clearing or refreshing one layer does not automatically refresh the others. For example:

- Maven local repositories may hold artifacts/metadata per local cache policy.
- The npm client maintains its own content-addressable cache.
- The Docker daemon stores image layers and tag mappings locally.
- The Nexus proxy maintains component/metadata/negative caches.
- An HTTP proxy/CDN in front of Nexus may cache additional responses.

When investigating stale results, check which layer served the data. Test from a clean client/workspace or query the authorized endpoint directly to rule out local caching. Do not wipe all production caches before pinpointing the source of staleness.

## 11. Controlled Cache Setting Changes

Recommended workflow:

1. Select one proxy repository and record its current values.
2. Determine whether upstream has immutable releases, mutable snapshots, or high metadata churn.
3. Collect baseline request rates, hits/misses, latency, 404s, outbound traffic, and rate limits.
4. Form a hypothesis: e.g., reducing metadata age surfaces new releases faster.
5. Change one parameter at a time on the test repository.
6. Wait for the cache age to take effect or intentionally invalidate the cache.
7. Test using the exact package client and a pinned version.
8. Measure outbound requests, latency, freshness delay, and error rates after the change.
9. If upstream becomes overloaded or freshness fails to improve, roll back to the old value.
10. Document owner, rationale, scope, timestamp, and review date.

### 11.1. Avoiding Refresh Storms

When multiple repositories/clients need fresh metadata simultaneously, setting ages too low or invalidating everything at once can trigger request bursts to upstream. Reduce risk by:

- Piloting on one proxy first and rolling out in batches.
- Never bulk-invalidating all repositories during peak build hours.
- Monitoring 429/5xx responses and remote latency.
- Configuring client timeouts/retries with backoff.
- Keeping metadata ages sufficiently long for stable sources.
- Ordering pipelines so upstream/internal packages finish publishing before consumers resolve them.

## 12. Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| New package not yet visible | Metadata age or negative cache still active | Confirm at upstream, check TTL, and invalidate as needed |
| Nexus returns old component | Long component age on a source allowing redeploy | Verify upstream digest and component age |
| Builds slow down after lowering metadata age | Nexus queries upstream more frequently | Measure outbound rate, latency, and cache hits/misses |
| Upstream returns 429 | Refreshing too often or many simultaneous client misses | Raise age appropriately, reduce bursts, check upstream policy |
| Persistent 404 after publish | Negative cache or wrong repository/source | Check Not Found TTL, path/version, and hosted/group topology |
| Invalidation does not immediately re-fetch files | Invalidation only expires cache; next request triggers refresh | Send a test request and inspect proxy logs |
| Group returns stale metadata | Group merged metadata/client cache or version-specific bug | Check group members, invalidate group/client cache; check release notes |
| Local Maven still resolves old version | Maven local metadata/cache/offline mode | Test in clean workspace or `mvn -U` |
| Proxy downloads fail while upstream is down | Cache miss or cache requiring revalidation | Check cached components, stale policy, and upstream health |
| Sudden drop in cache hit ratio | Mass invalidation, new node, cleanup, or key diversity | Correlate tasks, traffic, and warm-up state |

### 12.1. Runbook When a New Version Does Not Appear

1. Confirm the package/version exists directly at upstream via a client or independent check.
2. Identify the Nexus proxy/group endpoint the consumer calls.
3. Check Negative Cache TTL and metadata/component ages.
4. Check group membership and merged metadata for Maven/npm.
5. Use **Invalidate Cache** on the exact repository if immediate refresh is required.
6. Issue a test request after invalidation to trigger the fetch.
7. Verify the returned component and asset; record outbound requests and latency.
8. If still stale, check client caches and version-specific bugs/release notes.

## 13. Hands-On Lab: Choosing Cache Ages for Stable vs Volatile Sources

**Context:** Nexus has two proxy repositories: `maven-central-proxy` pointing to a public Maven release repository, and `team-snapshot-proxy` pointing to an internal snapshot feed. Developers complain new snapshot versions appear slowly, while the public upstream enforces request limits.

### Task A — Measure Current State
1. Record Maximum Component Age, Maximum Metadata Age, and Not Found Cache TTL for both proxies.
2. Collect 7 days of inbound/outbound requests, latency, 404s, and remote errors.
3. Pick one immutable release and one mutable snapshot as test fixtures.
4. Record the upstream publish timestamp and when the Nexus proxy returns the new version.

### Task B — Propose Policies
1. Keep long component caching for immutable release sources if redeploy prevention is guaranteed.
2. Set metadata age according to public repository discovery needs, balancing upstream rate limits.
3. Set lower component/metadata ages and negative TTLs for the snapshot feed when rapid freshness is required.
4. Explain the trade-offs across request volume, latency, and stale windows.
5. Do not apply a single set of values to both sources.

### Task C — Verify
1. Publish a new version to the test upstream snapshot feed.
2. Query via the proxy before TTL expiration and observe behavior.
3. Perform **Invalidate Cache** in the lab.
4. Re-send the request and observe the metadata fetch.
5. Compare against a pre-existing local client cache vs a clean workspace.
6. Compute hit ratio/outbound ratio per the lab's metric definitions.
7. Simulate upstream 429/timeouts and re-tune the ages.

### Task D — Rollout and Rollback
1. Select one pilot proxy.
2. Change one cache setting at a time.
3. Monitor through at least one representative build/release cycle.
4. Compare freshness delay, upstream request rate, 404s, and latency.
5. If targets are missed, restore original values.
6. Record final settings and review owner.

### Acceptance Report

| Field | Data to Record |
| --- | --- |
| Nexus version/edition | Actual version |
| Proxy repository | Name, format, remote URL |
| Source stability | Immutable/mutable, release/snapshot |
| Cache settings | Component age, metadata age, negative TTL (minutes) |
| Baseline | Inbound/outbound, hits/misses, latency, 404s, 429s |
| Freshness target | Maximum time until new version is visible |
| Change | Before/after values and rationale |
| Invalidation | Repository, timestamp, and refresh-triggering request |
| Verification | Client, version, metadata, and artifact digest |
| Result | Freshness delay, upstream load, error rate |
| Rollback | Old values, owner, and trigger conditions |

### Self-Assessment Questions
1. How does cache freshness differ from retention and cleanup?
2. What behavior does Maximum Component Age control?
3. How does Maximum Metadata Age affect version discovery?
4. What do values `-1` and `0` mean for Maximum Component Age?
5. Which requests does negative caching reduce, and what stale behavior can it cause?
6. Why do immutable releases and snapshots need different cache policies?
7. When can a low metadata age significantly increase upstream requests?
8. Does Invalidate Cache delete already-downloaded components?
9. Why can group metadata caching differ from caching on a proxy member?
10. How must the denominator and scope of cache hit ratio be defined?
11. How do you rule out client-local caching when investigating stale results?
12. What must be measured before/after changing cache ages to verify effectiveness?

## 14. Key Takeaways

- Cache age decides **when Nexus re-queries upstream**; cleanup/retention decides which content is deleted from the repository.
- Maximum Component Age applies to cached components; Maximum Metadata Age applies to metadata; Negative Cache TTL stores Not Found results.
- Values are in minutes. Component age `0` forces a remote check on every request; `-1` disables component rechecks as documented.
- Immutable sources suit longer component caches; metadata may need faster refreshes; snapshot/mutable feeds need shorter freshness windows.
- Overly low metadata ages or negative TTLs can raise outbound requests, latency, and risk of upstream rate limiting.
- Invalidate Cache expires cache ages and purges the Not Found cache; it does not delete local components or immediately re-download until the next request.
- Inspect proxy, group, and client caches separately; group caches or local clients can keep serving stale results after a proxy refreshes.
- Measure hits/misses, inbound/outbound traffic, freshness delay, 404s, 429s, and latency before/after changes; roll out incrementally and keep a rollback plan.

## References

- [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html)
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html)
- [Sonatype — Repository Actions / Invalidate Cache](https://help.sonatype.com/en/repository-actions.html)
- [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html)
- [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html)
- [Sonatype — Nexus Repository 3.90.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-90-0-release-notes.html)
