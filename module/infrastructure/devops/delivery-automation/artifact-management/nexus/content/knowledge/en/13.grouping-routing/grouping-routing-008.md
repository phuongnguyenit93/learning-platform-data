# Verifying the Actual Artifact Source Instead of Only Checking the Group URL

## 1. Why Is the Group URL Insufficient to Conclude Origin?

Nexus Repository allows bundling multiple repositories of the same format into a **group repository**, so Maven, npm, Docker, and other clients use one stable URL. For instance, consumers download dependencies via `maven-public` without knowing whether a library came from internal hosted storage or a proxy to Maven Central.

This creates a blind spot during investigations: **clients see only the group URL**, while behind the scenes Nexus can locate the artifact across different members. If the same GAV exists in both hosted and proxy, or a proxy serves a stale cached copy, merely checking the group URL or observing HTTP 200 **does not prove the actual data source**.

This lesson belongs to the **Grouping and Routing** chapter of the Sonatype Nexus Repository operations module. Its goal is to determine with solid evidence which member repository served an artifact, whether the request came from cache or upstream, and whether received bytes match the intended release.

After this lesson, you can:

1. Explain how Nexus resolves artifacts according to group member order.
2. Distinguish client-called URLs, group repositories, hosted members, proxy members, and upstreams.
3. Investigate using request logs, outbound request logs, Search/Components/Assets APIs, and group configuration.
4. Verify assets by path, GAV, timestamp, and checksum/digest.
5. Distinguish cache hits, cache misses, negative caching, and metadata refreshes.
6. Identify the limits of each piece of evidence and avoid over-inferring from a single HTTP status code.
7. Investigate same-coordinate collisions across hosted/proxy repositories and design appropriate routing rules.

> **Principle:** A group URL tells you the **entry point into Nexus**. It does not tell you **which member supplied the bytes**. To prove origin, correlate group configuration, individual member contents, request logs, and asset checksums.

## 2. Request Path Model Through a Group

A group combines repositories of the same format (hosted, proxy, or another group) into one URL. When a request hits the group, Nexus searches members in **configured order** and returns the first valid match according to format mechanics.

Example:

~~~text
Client
  |
  | GET /repository/maven-public/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
  v
Nexus group: maven-public
  |
  +-- 1. maven-releases       (hosted)
  |
  +-- 2. maven-snapshots      (hosted)
  |
  +-- 3. maven-central-proxy  (proxy)
          |
          +-- local proxy cache
          |
          +-- Maven Central (upstream, when needed)
~~~

If `maven-releases` holds that exact asset, the request can be served from the first matching hosted member. Otherwise, Nexus moves to subsequent members. Upon reaching a proxy, Nexus checks its local cache; only when needed and permitted does the proxy query upstream.

~~~mermaid
flowchart TD
  A["Client calls group URL"] --> B["Nexus receives request"]
  B --> C["Traverse members in configured order"]
  C --> D{"Can current member serve path?"}
  D -->|Yes, hosted| H["Return asset from hosted"]
  D -->|Yes, proxy cache hit| P["Return asset from proxy cache"]
  D -->|Yes, proxy cache miss or stale| U["Proxy checks upstream per cache policy"]
  U -->|Upstream returns content| R["Store in cache and return content"]
  U -->|Upstream errors or not found| N["Apply error or negative cache if enabled"]
  D -->|No match| E["Try next member"]
  E --> C
~~~

This diagram shows conceptual investigation logic. Formats have distinct metadata and lookup rules; do not assume all formats resolve paths identically to Maven.

### 2.1. Three Addresses to Distinguish

| Address | Meaning | Does it identify the member? |
|---|---|---|
| `https://nexus.example.org/repository/maven-public/...` | Group URL called by the client | No |
| `https://nexus.example.org/repository/maven-releases/...` | Direct URL to a hosted member | Yes, if requests actually go through this endpoint |
| `https://repo.maven.apache.org/maven2/...` | Upstream URL accessed by a proxy | Upstream only, not the URL called by clients using the group |

A successful download through `maven-public` proves only that **the group endpoint returned a successful response for that request**. It does not prove the artifact sits in hosted or was freshly fetched from Maven Central.

## 3. Group Member Order Influences Results

In the Nexus UI, group configuration lists members in order. Sonatype documentation confirms **when searching for a component in a group, Nexus returns the first match**. Ordering can also affect effective metadata. A common best practice is placing local hosted repositories ahead of proxies so Nexus locates internal artifacts quickly and avoids remote lookups when an internal copy exists.

~~~text
maven-public
  1. maven-releases
  2. maven-snapshots
  3. maven-central-proxy
~~~

If Maven coordinates `com.acme.billing:billing-sdk:1.4.0` appear in both `maven-releases` and the proxy, member order can cause hosted to be chosen first. Still, **reading order alone cannot prove where a specific historical request got its bytes**: configuration may have changed, assets may have been cached, metadata may have refreshed, and requested paths may differ.

### 3.1. Same GAV Across Multiple Members Demands Investigation

| Hosted | Proxy | Possible meaning |
|---|---|---|
| Has GAV, proxy does not | Hosted is typically the first candidate if ordered ahead | Internal source likely prioritized |
| Lacks GAV, proxy has cache | Proxy can serve from cache | Check cache and checksum |
| Hosted and proxy share GAV, hashes match | Both hold identical bytes at inspection time | Does not prove which member served historical requests |
| Hosted and proxy share GAV, hashes differ | Source collision or dependency substitution risk | Check member order, request history, and deployed copy |
| Hosted has POM without JAR, proxy has both | Outcomes vary by exact requested path | Investigate per asset, not just overall GAV |
| Member offline or missing permissions | Member may not serve requests as expected | Check repository status and permissions |

Avoid letting hosted and proxy hold the same coordinates with different bytes. For internal Maven releases, use namespaces that avoid upstream collisions, put hosted first, and enforce immutable release policies.

## 4. Capturing the Actual Request Sent by the Client

When an issue occurs, record:

- Exact timestamp, timezone, and clock skew across client, reverse proxy, and Nexus.
- HTTP method, full URL, query parameters, and path.
- Configured client repository URL: group or direct member.
- Status code, bytes received, response time, and User-Agent.
- Client/service account identity (never log secrets).
- Artifact coordinates, classifier/extension, or Docker image tag/digest.
- Whether client caches could interfere (Maven local, Gradle cache, npm cache, Docker daemon cache).

Maven request example:

~~~http
GET /repository/maven-public/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
Host: nexus.example.org
User-Agent: Apache-Maven/...
~~~

If a client reads from `~/.m2/repository` or Gradle cache without calling Nexus during that build, Nexus request logs will show no entry. Distinguish **client local cache** from **Nexus proxy cache**.

### 4.1. Group URLs Are Not Blob Store Paths

Never inspect blob store filesystem directories to infer URLs or members. Nexus stores bytes and metadata using its own internal storage layout. `/repository/<group>/...` is a client-facing endpoint; a member asset URL is a logical access path, not a physical file path inside the blob store.

## 5. Using request.log to Locate Inbound Requests

Nexus logs HTTP requests to `<data-dir>/log/request.log` and rotated archives. Typical fields include timestamp, client IP, authenticated user (per configuration), User-Agent, HTTP status, bytes returned, and elapsed time.

Illustrative log line:

~~~text
10.20.3.15 - ci-reader [30/Nov/2026:10:14:22 +0700] "GET /repository/maven-public/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar HTTP/1.1" 200 28412 42
~~~

Values are fabricated; actual formatting varies by version and configuration. From this line you can establish the client called the **group path**, received HTTP 200, received a byte count, and saw a response duration. **You cannot conclude from this line alone which member served the asset.**

### 5.1. Searching Requests on Linux

Substitute your real data directory:

~~~bash
grep -F '/repository/maven-public/com/acme/billing/billing-sdk/1.4.0/' \
  /opt/sonatype-work/nexus3/log/request.log

# Also inspect rotated or compressed logs in the log directory
ls -lh /opt/sonatype-work/nexus3/log/
~~~

When searching historical logs, check compressed archives and retention. Never assume logs always go back far enough or retain every field if request logging was customized.

### 5.2. Correlating with Reverse Proxies / Load Balancers

If clients connect via an external hostname, reverse proxies may keep separate logs. Compare:

1. External request URI.
2. Route/backend chosen by the proxy.
3. Upstream URL called by the reverse proxy.
4. Matching request in Nexus.
5. Response status/bytes and latency.

A request may terminate at a CDN, cache, or reverse proxy before ever reaching Nexus. If Nexus lacks a corresponding log entry, inspect upstream caches and front proxies before concluding Nexus failed to log.

## 6. outbound-request.log: Determining Whether a Proxy Called Upstream

Nexus provides an outbound request log to aid investigating upstream requests. Sonatype documents `outbound-request.log` under `<data-dir>/log/`, recording timestamp, user, method, URL, status, bytes, and response time; this log is useful when a proxy contacts a remote repository.

Illustrative example:

~~~text
[30/Nov/2026:10:14:22 +0700] user=anonymous method=GET
url=https://repo.maven.apache.org/maven2/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar
status=200 bytesReceived=28412 elapsed=180ms
~~~

Exact format varies by version and logging config. The goal is checking whether the proxy sent an upstream request at the time of the client request.

| Observation | Appropriate interpretation | What it does NOT prove |
|---|---|---|
| Inbound group request exists, no matching outbound request | Could be hosted hit or proxy cache hit; or log fell outside retention window | Does not separate hosted hit from cache hit |
| Outbound request to Maven Central matches path/time | Proxy contacted upstream around that window | Correlate status and bytes to confirm tie to client response |
| Outbound returned 404 | Upstream lacked the path at that time or route/policy failed | Does not prove hosted also lacks it |
| Outbound returned 401/403 | Upstream auth/policy or proxy credential issue | Not automatically a client-to-Nexus credential failure |
| Outbound timed out / 5xx | Connectivity or upstream issue | Valid cache may still serve other requests |
| No outbound log, yet response was 200 | Could be cache hit, hosted hit, or missing log coverage | Do not conclude solely from absence of log entries |

**Absence of an outbound log is insufficient proof that hosted served the artifact.** A proxy cache hit also makes zero upstream requests.

## 7. Distinguishing Cache Hit, Cache Miss, and Metadata Refresh

Proxy repositories cache remote content. Nexus checks its cache first; if content is present and still valid per cache settings, the proxy serves from cache. If missing or due for refresh, the proxy queries upstream.

Key settings:

- **Maximum Component Age:** how long component content can be served before revalidating with remote.
- **Maximum Metadata Age:** how long metadata/indexes/version lists remain valid before refreshing from remote.
- **Negative Cache:** caches "not found" results to cut repeated upstream lookups; duration and status depend on configuration.

~~~mermaid
flowchart TD
  A["Request reaches proxy member via group"] --> B{"Asset already cached?"}
  B -->|Yes| C{"Component cache still valid?"}
  C -->|Yes| D["Serve from local cache"]
  C -->|No| E["Check upstream"]
  B -->|No| E
  E --> F{"Upstream succeeds?"}
  F -->|Yes| G["Store or refresh cache, serve client"]
  F -->|Not found| H["Apply negative cache if enabled"]
  F -->|Timeout or error| I["Return error or handle per cache state"]
~~~

This reflects operational understanding; live behavior depends on format, cache headers, proxy configuration, and version.

### 7.1. Negative Cache Causing Newly Published Files to Return 404

Suppose `billing-sdk:1.4.0` did not exist upstream yet. The first proxy lookup got 404 and cached a negative entry. If upstream publishes the file right afterward, the proxy may keep serving the cached negative result until the negative cache expires.

Investigation:

1. Confirm whether requests hit the right proxy member.
2. Inspect the proxy's remote URL and outbound request logs.
3. Verify the file exists upstream via a trusted channel.
4. Check negative cache and Maximum Metadata/Component Age.
5. If appropriate, have an administrator run **Invalidate Cache** on the repository per version guidance.
6. Retest and verify new outbound/cache requests.

**Invalidate Cache** does not delete every cached component. Sonatype documents that it expires certain cache ages, clears negative caches, and refreshes metadata; cached components are not deleted from local storage.

### 7.2. Metadata Can Cause Clients to Pick Another Version

In Maven, `maven-metadata.xml` lists versions or timestamped SNAPSHOTs. In npm, registry metadata holds versions/tags/dist details. In Docker, tags point to manifest digests. Fetching metadata through a group and fetching the binary file can be two separate lookups.

Always record **both metadata requests and binary requests**, with timestamps and endpoints. Inspecting only the final JAR will not explain why the resolver picked that version.

## 8. Using Search/Components/Assets APIs at the Member Level

The REST Search API locates components and assets per repository. When the goal is identifying which source stores an artifact, query **each candidate member repository**, not just the group.

### 8.1. Searching for a Component in a Specific Repository

Maven GAV example:

~~~http
GET /service/rest/v1/search?repository=maven-releases&group=com.acme.billing&name=billing-sdk&version=1.4.0
~~~

Another query for the proxy:

~~~http
GET /service/rest/v1/search?repository=maven-central-proxy&group=com.acme.billing&name=billing-sdk&version=1.4.0
~~~

The Search API returns component info including repository, format, group, name, version, and associated assets (per format/version). Paginate through all pages using `continuationToken` before concluding nothing matched.

### 8.2. Searching for Specific Assets

~~~http
GET /service/rest/v1/search/assets?repository=maven-releases&group=com.acme.billing&name=billing-sdk&version=1.4.0
~~~

Query the proxy via the same endpoint by substituting the repository name. Check:

- Which member appears in `repository`.
- Whether `path` matches the classifier/extension requested by the client.
- Which endpoint `downloadUrl` points to.
- Which checksum algorithm is returned.
- Whether component ID/asset ID belong to the right repository.

Truncated sample response showing common fields:

~~~json
{
  "items": [
    {
      "repository": "maven-releases",
      "format": "maven2",
      "path": "com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
      "downloadUrl": "https://nexus.example.org/repository/maven-releases/com/acme/billing/billing-sdk/1.4.0/billing-sdk-1.4.0.jar",
      "checksum": {
        "sha1": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }
  ],
  "continuationToken": null
}
~~~

Values are illustrative. APIs vary by version in fields/checksums returned; do not assume SHA-256 is always present. The Search API relies on the version's search backend/index. If search lags behind live state, check the direct path and index status per guidance; never delete caches or blobs to force search updates.

### 8.3. Group Download URLs in Search Results Do Not Show Storage Location

Some APIs/versions generate download URLs using a group endpoint to respect group-only permissions. A search result showing a group URL **does not identify which member stores the bytes**. Read the `repository` field and query members directly. To verify a group client's response, download the same asset and compare its digest against each member.

### 8.4. Access Permissions When Querying Members

Search UI/API require search privileges and appropriate repository view permissions. Users with group privileges can access transitive member content **when requests go through the group**; direct member requests fail if the user lacks separate member rights.

- Use an investigative account with minimal read permissions across the members to compare.
- Distinguish `401/403` from "not found."
- Never embed admin tokens in scripts or command lines.
- If a consumer account holds only group privileges, never conclude a member is empty just because direct API calls return 403.

## 9. Reading Group Configuration and Member Status

In the Nexus UI:

1. Open **Settings → Repositories** (labels may vary between UIs).
2. Select the group, e.g., `maven-public`.
3. Record format, URL, status, and **Member Repositories in order**.
4. Open each member to inspect type, URL, online/offline state, remote URL (if proxy), cache settings, and routing rules.
5. Save configuration evidence from the investigation time; current settings may differ from settings during a historical request.

| Setting | Role during investigation |
|---|---|
| Group members/order | Defines the order Nexus searches |
| Member format/type | Distinguishes hosted/proxy/group |
| Member status | Online/offline member or unavailable remote proxy |
| Proxy remote URL | Identifies the real upstream |
| Maximum Component Age | Artifact content caching |
| Maximum Metadata Age | Metadata/version listing caching |
| Negative Cache | Not-found result caching |
| Routing Rule | Restricts proxy remote requests |
| Permissions | Defines client/operator access to group/members |

Never judge solely by name. `maven-central-proxy` could have its remote URL changed or be offline; inspect the actual configuration.

## 10. Routing Rules Apply to Proxies, Not Group Member Selection

Routing Rules in Nexus Repository 3 apply to **proxy repositories**. There are two modes:

- **ALLOW:** permits request paths matching conditions.
- **BLOCK:** blocks request paths matching conditions.

Rules use regular expressions tailored to format paths. A proxy member can have an attached routing rule; the rule affects remote requests through that proxy regardless of which group holds it.

Conceptual policy example:

~~~text
Proxy: maven-central-proxy
Mode: BLOCK
Matcher: internal namespace paths must not be fetched from Central
~~~

Never copy untested regexes into production: format-specific paths, leading slashes, case sensitivity, and regex performance all matter. Sonatype warns regexes can be resource-intensive and in extreme cases cause ReDoS; for complex dependency governance, consider Repository Firewall policies.

### 10.1. Distinguishing the Tools

| Question | Responsible mechanism |
|---|---|
| Which member does Nexus try first? | Group member order |
| May the proxy call upstream for this path? | Routing Rule attached to the proxy |
| Is the proxy cache still valid? | Cache age / negative cache |
| Can the user read the group endpoint? | RBAC / privileges |
| Does the artifact violate security policy? | Repository Firewall or corresponding policy tool |
| Do the bytes match the genuine release? | Digest / build record / signature verification |

Routing Rules do not alter group order. Group order does not automatically block remote paths if a proxy is still allowed to call upstream.

## 11. Evidence Matrix for Determining Origin

No single field in every group response proves origin across all formats and versions. Combine multiple independent pieces of evidence:

| Evidence | Hosted hit | Proxy cache hit | Proxy upstream fetch |
|---|---|---|---|
| Inbound `request.log` URL | Group or direct hosted | Group or direct proxy | Group or direct proxy |
| Group configuration | Hosted is an eligible member | Proxy is an eligible member | Proxy is an eligible member |
| Per-member asset search | Asset exists in hosted | Asset exists in proxy | After fetch, asset appears in proxy |
| Matching outbound request log | No outbound needed | No outbound needed | Usually shows remote request |
| Bytes/hash | Matches internal release | Matches proxy cache hash | Matches cached/served remote bytes |
| Strongest evidence | Member search + download/hash | Proxy asset + cache evidence checks | Correlate inbound/outbound path/time/status + hash |

**Timestamp caveat:** A current asset search shows only what is stored right now. It does not guarantee that member served a historical request if group config, caches, or assets changed since. For historical incidents, rely on logs, backups, audits, or deployment records captured at the time.

## 12. Real-World Scenarios

### 12.1. Maven: Both Hosted and Central Hold the Same GAV

**Symptom:** an app resolves `com.acme.billing:billing-sdk:1.4.0` through `maven-public`. The team believes the internal artifact was used, yet suspects Maven fetched Central's copy.

Workflow:

1. Capture request URL and timestamp from Maven logs or Nexus `request.log`.
2. Check `maven-public`'s member order at request time.
3. Query `maven-releases` and `maven-central-proxy` for the same GAV.
4. Compare POM/JAR per asset, SHA-256, and SCM metadata.
5. Check `outbound-request.log` for requests to Maven Central during that time window.
6. Correlate path, method, time window, and response status.
7. Conclude origin once evidence aligns. If both members hold the same GAV with different hashes, treat as a collision needing remediation.

**Do not conclude** just because hosted sits first in the group: it might lack the specific classifier asset requested by the client while the proxy holds that asset. Each path/asset can yield a different outcome.

### 12.2. SNAPSHOT: POM and JAR May Resolve via Metadata

A client requests `1.4.0-SNAPSHOT`. Maven reads `maven-metadata.xml` to pick the timestamped snapshot. If group and members hold differing metadata, the resolver can pick an unexpected filename or timestamp.

Trace every request:

- Metadata request to the group.
- Metadata inside each hosted/proxy member.
- Request for the matching timestamped JAR.
- Outbound requests if the proxy refreshed metadata.
- Digest of the JAR downloaded by the client.

Do not inspect only the version directory or construct a snapshot URL manually without timestamps.

### 12.3. npm: Metadata and Tarball

npm clients typically fetch package metadata first and then fetch the tarball from the URL inside metadata. Metadata and tarball are separate requests subject to different cache ages and member outcomes. Record package/version, registry URL, metadata response, tarball URL/integrity fields, tarball request, inbound/outbound logs, and tarball hash.

Do not infer a tarball came from upstream just because metadata shows a public URL: Nexus can serve proxied metadata with rewritten URLs or client registry routing.

### 12.4. Docker: Tag, Manifest, and Layers

Docker clients request a manifest/tag, then fetch the config and multiple layer blobs. Every request must be treated as part of a chain; groups/proxies can resolve manifests and blobs across separate lookups.

Collect image path/tag, manifest digest, media type/platform, sequence of manifest/config/blob requests, connector/reverse-proxy mapping, and layer digests. **A successful tag response does not prove the origin of every layer.** For multi-platform images, an image index points to per-architecture manifests; verify by deployed digest.

## 13. Invalidate Cache: When to Use It?

Sonatype provides **Invalidate Cache**. It expires Maximum Metadata Age / Maximum Component Age values and clears negative cache entries so the proxy checks remote on the next access. Documentation also notes it does not remove cached components from local storage.

| Symptom | Consider invalidating? | Reason |
|---|---|---|
| Upstream just published yet proxy still returns not found | Yes, after verifying remote/cache | Negative cache or stale metadata age |
| Group returns stale metadata | Possibly; assess member impact | Group invalidation can affect member metadata caches |
| Cached JAR has wrong checksum or tampering suspected | Do NOT treat invalidation as a byte fix | Preserve evidence, locate source, handle incident |
| Hosted contains bad release | No | Invalidating proxy cache does not change hosted |
| Search index missing results | Not necessarily | May require index rebuild/repair |
| Upstream experiencing outage | Not by default | Invalidation triggers remote requests and surfaces errors |

Before acting in production:

1. Verify target repository and group/member scope.
2. Save current logs and checksums.
3. Identify the cache symptom: metadata age, component age, or not-found cache.
4. Perform controlled refresh if warranted.
5. Check outbound logs, metadata, and returned byte digests afterward.

Never delete blobs manually, wipe caches on the filesystem, or run index rebuilds as a substitute for cache invalidation.

## 14. Ordered Investigation Checklist

1. **Freeze client evidence:** GAV/package/image, URL, timestamp, HTTP status, and received file hash.
2. **Rule out local cache:** inspect Maven/Gradle/npm/Docker caches; prove requests reached Nexus.
3. **Locate inbound endpoint:** `request.log` / reverse proxy logs show the exact group/member URL.
4. **Read group configuration:** member list/order, status, and change history.
5. **Inspect every member:** hosted/proxy/child groups via Search/Components/Assets API or Browse.
6. **Inspect proxies:** remote URL, cache age, negative cache, online/blocked status, and outbound logs.
7. **Verify content:** path/classifier/version/digest; Docker manifests/indexes; npm tarball integrity.
8. **Check permissions/routing:** account, group/member privileges, proxy routing rules.
9. **Conclude with stated confidence:** clearly note what is proven vs. what logs cannot prove.
10. **Remediate under change control:** adjust group order/namespaces/policies/caches with before/after evidence.

### 14.1. Incident Record Template

~~~yaml
incident:
  id: "ARTIFACT-SOURCE-EXAMPLE-001"
  observedAt: "2026-11-30T10:14:22+07:00"
  client:
    tool: "Maven"
    url: "https://nexus.example.org/repository/maven-public/..."
    userAgent: "Apache-Maven"
    status: 200
    receivedSha256: "ACTUAL_SHA256_FROM_INVESTIGATION"
  component:
    format: "maven2"
    coordinate: "com.acme.billing:billing-sdk:1.4.0"
    asset: "billing-sdk-1.4.0.jar"
  group:
    name: "maven-public"
    membersAtObservedTime:
      - "maven-releases"
      - "maven-snapshots"
      - "maven-central-proxy"
  candidateSource:
    repository: "maven-releases"
    evidence:
      - "member search result"
      - "asset digest comparison"
      - "request/outbound log correlation"
  conclusion:
    status: "verified"
    confidence: "high"
    notes: "Replace with collected evidence."
~~~

This is an internal investigation template, not a Nexus API payload. Never record tokens, passwords, or private keys. Mark `verified` only when evidence aligns—not merely because an asset currently resides in one member.

## 15. Hands-on Lab: Identifying Maven Origin Through a Group

**Lab environment:**

~~~text
maven-public (group)
  1. maven-releases (hosted)
  2. maven-snapshots (hosted)
  3. maven-central-proxy (proxy)

GAV:
com.acme.training:origin-lab:0.1.0
~~~

Never use production repositories or overwrite real versions.

### Part A — Inspect Baseline State

1. Request POM and JAR from the group endpoint.
2. Record timestamp, status, bytes, and checksum for each file.
3. In the Nexus UI, record `maven-public` member order.
4. Query the Search API for the GAV inside each member separately.
5. Compare paths, checksums, and metadata.
6. Read `request.log`; if a proxy lookup occurred, correlate with `outbound-request.log`.

### Part B — Test Hosted Before Proxy

1. Publish the lab component solely to `maven-releases`.
2. Confirm API/Browse shows the asset in hosted.
3. Download via the group and compare checksums with hosted.
4. Explain why member content + order + checksum is stronger proof than just seeing HTTP 200 from the group.

### Part C — Test Proxy Cache

1. Choose a test artifact available on an allowed upstream.
2. Request it via `maven-central-proxy` for the first time; save outbound logs and checksum.
3. Request it again; compare request/outbound logs to observe whether a new upstream call occurred.
4. Check Maximum Component Age / Maximum Metadata Age and explain the behavior.
5. Never clear caches or alter production policies just to force a cache miss.

### Part D — Test Same-GAV Collision in Lab (If Test Upstream Permits)

Never push real company GAVs to public upstreams. Using dedicated lab coordinates, observe how the group picks a member when two sources hold the same component/path. Compare checksums to spot differing bytes. Clean up test configs per lab procedures.

### PASS Criteria

| Criterion | PASS when learner... |
|---|---|
| Group | Accurately reads member list and order |
| Request evidence | Analyzes inbound requests without inferring origin from group URL |
| Proxy | Distinguishes cache hit/miss from upstream fetch |
| API | Queries assets per specific member and handles pagination |
| Integrity | Compares checksums/hashes of exact assets |
| Routing | Explains Routing Rules apply to proxies, not changing group order |
| Troubleshooting | Picks appropriate cache invalidation or group/permission fixes |
| Conclusion | States confidence level and evidence limitations |

## 16. Self-Check Questions

1. **A client downloads from `maven-public`; can you conclude the artifact came from `maven-releases`?** No; inspect members and evidence.
2. **Which member does Nexus select when multiple hold the same component?** Follows member order, returning the first match per group/format rules.
3. **Does hosted being first guarantee historical requests came from hosted?** No; you need config and logs from that time, and specific paths may differ.
4. **What does `request.log` tell you?** Inbound requests, user/IP, URL, status, bytes, and response time depending on config.
5. **Does missing outbound log entries prove a hosted hit?** No; a proxy cache hit also makes no upstream request.
6. **What does `outbound-request.log` help investigate?** Requests from Nexus to remotes/upstreams, status, and response times.
7. **Why might a proxy return 404 even after upstream just published?** Negative caching or stale metadata age, aside from path/permission errors.
8. **What does a Routing Rule decide?** Whether a path is allowed or blocked when a proxy accesses remote.
9. **Do Routing Rules change group order?** No.
10. **Should you query the Search API on the group or members?** Either works, but proving storage location requires querying each member.
11. **Does Invalidate Cache delete cached components?** Not per functional behavior; it expires cache ages and negative cache, refreshing metadata.
12. **Can two assets under the same GAV produce different results?** Yes; hosted may hold the POM without the JAR while the proxy serves the JAR.
13. **Does a Docker tag returning 200 identify the source of all layers?** No; compare manifest/index digests and layer requests.
14. **If a search result shows a group download URL, is the asset stored in the group?** No; inspect the `repository` field and query members.
15. **When is an origin conclusion high-confidence?** When request logs, group config at the time, member contents, outbound/cache evidence, and digests all align.

## Official Sonatype References

- [Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group, permissions via groups, and member order.
- [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): member ordering and metadata effects.
- [Repository Manager Concepts](https://help.sonatype.com/en/repository-manager-concepts.html): avoiding duplicate proxies, group usage, and performance.
- [Search API](https://help.sonatype.com/en/search-api.html): searching components/assets, repository filters, and pagination.
- [API Reference](https://help.sonatype.com/en/api-reference.html): schemas/endpoints for your running version.
- [Logging](https://help.sonatype.com/en/logging.html): `request.log`, `outbound-request.log`, audit logs.
- [Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, negative cache, metadata, and search index.
- [Routing Rules](https://help.sonatype.com/en/routing-rules.html): BLOCK/ALLOW, regexes, and proxy repository attachment.
- [Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html): viewing repository type, format, status, and Browsing content.
- [Auditing](https://help.sonatype.com/en/auditing.html): history of config and asset/component changes when auditing is enabled.

*Paths, repository names, GAVs, timestamps, response logs, and checksums in this lesson are examples. Log fields, Search APIs, and edition capabilities may vary by Nexus version. When investigating production, verify against documentation/API Reference on the exact instance and record evidence as of the request time.*
