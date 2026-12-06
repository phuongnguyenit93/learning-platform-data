# Understanding Negative Cache When an Artifact Does Not Yet Exist

## Lesson Objectives

Sonatype Nexus Repository serves as a centralized access point for Maven, npm, Docker, and many artifact formats in CI/CD. When Nexus **proxies** an external registry, not every request finds a package. If the upstream returns a “not found” result, Nexus can remember that result so it **does not have to re-query the upstream on repeated requests**. This mechanism is called **negative cache**, commonly named **Not Found Cache (NFC)** in the Nexus UI.

Negative caching protects upstreams from futile requests, reduces latency, and limits rate-limiting exposure. However, it also creates a confusing situation: **an artifact just published to the upstream can still return 404 through the Nexus proxy** until the “not found” entry expires or the cache is properly invalidated.

This lesson belongs to the **Proxy and Cache** chapter of the Sonatype Nexus Repository operations module. After completing it, you will be able to:

- Explain the caching lifecycle of a **not-found result**, distinguishing it from caching existing binaries and metadata.
- Locate **Not Found Cache Enabled** and **Not Found Cache TTL**, and understand default values and tuning trade-offs.
- Distinguish Nexus **proxy**, **hosted**, and **group** repositories, caches in Maven/npm/Docker clients, and caches in external proxies/CDNs.
- Diagnose “upstream has the artifact, yet Nexus still returns 404” using an evidence-based verification sequence.
- Use **Invalidate Cache** with the right scope (UI or REST API) without deleting artifacts or touching the blob store/database directly.
- Design TTL policies and runbooks balancing performance, version freshness, and supply chain safety.
- Test the scenario: missing artifact → publish upstream → visible via Nexus in a test environment.

> **Scope:** Nexus Repository 3.x, focused on *proxy repositories*. Sonatype documents Not Found Cache fields with a default value of **1,440 minutes (24 hours)**; actual defaults can be altered by configuration or version. Conceptual and API instructions below should be verified against your running Nexus instance. Do not equate every HTTP 404 error with negative caching.

## 1. What Is Negative Cache?

### 1.1. “Found” vs. “Not Found” Cache

A Nexus proxy repository sits between clients and a remote registry:

~~~mermaid
flowchart LR
    Client["CI / Maven / npm / Docker"] --> Group["Nexus read group (optional)"]
    Group --> Proxy["Nexus proxy repository"]
    Proxy --> Remote["Upstream registry"]
    Proxy --> Pos["Positive cache: existing content/metadata"]
    Proxy --> Neg["Negative cache: not-found results"]
~~~

When a client requests an artifact, the proxy has these conceptual cases:

| Case | What Does the Proxy Do? | Result for Client |
|---|---|---|
| Asset is in cache and still valid | Serves stored data; may check for updates per policy | Typically returns content successfully |
| Asset not cached, no active “not found” entry | Queries upstream per configured URL/format | Returns upstream result and may cache it |
| Upstream reports **not found**, NFC enabled | Records negative result for the TTL duration | Client sees “not found” |
| Same request repeated within NFC window | Can return “not found” **without re-querying upstream** | Client continues seeing “not found” |
| NFC entry expires or is invalidated | Permits rechecking upstream | If published, can now fetch the new content |

**Definition:** Negative cache is **a record that a previous request found no content at the remote source**, not “a broken artifact” saved as a JAR, tarball, or Docker layer file. Its goal is to avoid repeating upstream calls for the same request over a set period.

Do not assume Nexus uses one identical cache key format across all protocols: URL representations, metadata details, requests, and assets can differ across Maven, npm, Docker, and Nexus versions. During troubleshooting, inspect the **specific proxy repository and exact path** requested by the client.

### 1.2. Why Is Negative Caching Beneficial?

Build systems can request the same nonexistent package thousands of times:

- A CI branch keeps requesting a misspelled dependency version.
- Dependency scanners or plugins probe many unpublished versions.
- Many runners execute concurrently on the same commit, generating identical requests.
- A public registry rejects an invalid version coordinate.

If **every** request were forwarded upstream, the system would incur repeated connections, TLS handshakes, latency, and network cost. Remote registries might enforce rate limits or block unusual traffic. NFC helps prevent part of this overhead.

### 1.3. The Downside: A 404 Result Can Become Stale

When an artifact **did not exist at query time**, the “not found” response was accurate. If the artifact **is published afterward**, the prior negative entry may keep causing clients to see 404.

It is essential to **distinguish “did not exist on first query” from “does not exist right now.”** Negative cache cannot automatically know the instant a remote publishes a new version.

## 2. Timeline Example: 404 After Publishing

Suppose a setup includes:

- **Upstream**: A partner Nexus Maven hosted repo, e.g., `https://upstream.example.org/repository/releases/`.
- **Downstream proxy**: `maven-partner-proxy` on the company's Nexus pointing to the upstream.
- **Read group**: `maven-company`, containing `maven-partner-proxy` and other approved members.
- **Artifact**: `com.example.partner:integration-client:4.2.0`.
- **Not Found Cache TTL**: `1440` minutes — hypothetical setting matching documented defaults.

### 2.1. Timeline

| Example Time | Event | Observation |
|---|---|---|
| **09:00** | CI A requests `integration-client:4.2.0` via group. Artifact is not yet on upstream. | Remote returns 404; proxy can record a negative cache entry |
| **09:05** | Partner publishes `4.2.0` to upstream successfully. | Upstream now has the POM/JAR |
| **09:07** | CI B requests the exact same artifact via the same Nexus proxy. | May still get 404 because old NFC entry has not expired |
| **09:10** | Admin verifies upstream has artifact and proxy holds NFC; runs approved targeted cache invalidation. | Proxy NFC is purged; next request can query upstream |
| **09:11** | CI retries with controlled client cache. | If URL/permissions/metadata are valid, POM/JAR downloads |
| **Without invalidation** | Wait until NFC entry expires per TTL. | New requests after expiration can recheck upstream |

~~~mermaid
sequenceDiagram
    participant CI as CI Maven client
    participant Group as Nexus Maven group
    participant Proxy as Nexus maven-partner-proxy
    participant Remote as Maven hosted upstream
    CI->>Group: GET integration-client-4.2.0.pom
    Group->>Proxy: Resolve artifact
    Proxy->>Remote: GET POM (not yet published)
    Remote-->>Proxy: 404 Not Found
    Note over Proxy: NFC records the not-found result
    Proxy-->>Group: Not found
    Group-->>CI: 404
    Note over Remote: 09:05: published successfully
    CI->>Group: GET same POM second time
    Group->>Proxy: Resolve same request
    Note over Proxy: Negative cache TTL still active
    Proxy-->>Group: Not found (no need to query upstream)
    Group-->>CI: 404
    Note over Proxy: TTL expires or controlled cache invalidation
    CI->>Group: Retry when client allows querying
    Group->>Proxy: Resolve POM
    Proxy->>Remote: GET new POM
    Remote-->>Proxy: 200 + POM
    Proxy-->>Group: POM
    Group-->>CI: 200
~~~

**Note:** This is an explanatory model and does not assert every format and version performs these exact steps request-for-request. Clients also maintain **their own caches**; metadata, access permissions, CDNs, and group merging can also affect visibility timing. Timings in the table are **not** a guarantee that an artifact always appears immediately after an invalidation.

### 2.2. Answering “Just Published, Why Still 404?”

Separate two propositions:

1. **Upstream currently has version 4.2.0**: prove via GET on the exact URL with a read-authorized identity, or via publish logs plus a read-back from the origin.
2. **Nexus proxy/group currently returns version 4.2.0**: prove via GET on the exact endpoint CI uses.

If (1) succeeds and (2) fails, **NFC is a strong hypothesis to investigate**, though not the only possible conclusion. The proxy could point to the wrong upstream, the group could be missing the member, roles/content selectors could block access, metadata could be stale, the remote could be failing, or Maven could be caching the prior failure locally.

## 3. Three Commonly Confused Cache Policies

In **proxy repository** configuration, Sonatype distinguishes at least three groups of options:

| Option | What Is Cached/Evaluated? | Primary Effect | Relevant to New Artifacts? |
|---|---|---|---|
| **Maximum component age** | Previously fetched content/components | After expiration, Nexus can check remote if content changed | Mainly checks existing items; useful for mutable image tags |
| **Maximum metadata age** | Cached version metadata, index/package info | After expiration, can refresh version lists and resolution | Critical when remote frequently gets **new versions** |
| **Negative Cache Enabled + TTL** | **Not found** results from prior remote queries | Delays re-asking the same nonexistent request | Critical when an artifact **transitions from missing to present** |

Sonatype documentation notes:

- **Default Not Found Cache TTL: 1,440 minutes (24 hours)**; entered in **minutes**.
- **Maximum metadata age = 0** means checking for new metadata frequently as needed; **-1** can prevent checking for new versions. `-1` is **not** an appropriate default for upstreams with frequent releases.
- For immutable Maven releases, **Maximum component age = -1** avoids rechecking existing content; do not apply this reasoning blindly to sources with mutable tags or content.
- Exact defaults and format/version interpretations should be checked on your instance, especially when running Docker proxies and upstreams with mutable tags.

Sources: [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) and [How should I configure Proxy Repository Cache setting](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting).

### 3.1. Do Not Use Maximum Metadata Age as a Substitute for NFC TTL

For instance, `Maximum metadata age = 10` minutes **does not mean** every 404 vanishes in 10 minutes. If a specific asset request is already in the Not Found Cache with a longer TTL, it may keep returning not found. Conversely, if only metadata is stale, lowering NFC will not refresh the version list in metadata.

### 3.2. Do Not Use Maximum Component Age to Fix an Artifact That Never Existed

That field targets **revalidating content already cached successfully**. If a client has never retrieved version 4.2.0, the issue usually lies in **metadata discovery**, **NFC**, upstream availability, or the request path. Diagnose layer by layer rather than reflexively setting all cache fields to `0`.

### 3.3. Negative Cache Is Not “Client Remembers Previous 404”

Maven can record failed downloads in its local repository, Gradle has a dependency metadata cache, npm has a client cache, and Docker caches layers/manifests. Thus **a client repeatedly reporting 404 does not by itself prove Nexus NFC is still active**.

A proper test uses the exact coordinates and endpoint over HTTP, comparing against a clean client or isolated cache. Do not wipe local caches across hundreds of CI runners just to troubleshoot one suspected stale artifact.

## 4. Which Repository Holds the Negative Cache?

### 4.1. Proxies Hold NFC

Sonatype states clearly in troubleshooting guides: **group repositories do not have their own Not Found Cache; Not Found Cache belongs to the proxy repositories that are members of the group**. Accordingly:

- `maven-partner-proxy` can cache a remote “not found” response.
- `maven-company` is a group providing a unified endpoint for clients, **not** an independent NFC across all members.
- `maven-releases` hosted receives pipeline-published artifacts; a 404 on a hosted repo may simply mean the asset was never uploaded or permissions/paths are wrong—not NFC from another proxy.

If a group contains multiple upstream proxies, each proxy has its own NFC configuration. The same artifact name may appear or fail across different members depending on content and permissions.

### 4.2. Example of Two Different Read Paths

~~~mermaid
flowchart TD
    Maven["Maven client"] --> Group["maven-company (group)"]
    Group --> Host["maven-internal-releases (hosted)"]
    Group --> PX1["maven-central-proxy"]
    Group --> PX2["maven-partner-proxy"]
    PX1 --> Public["Maven Central"]
    PX2 --> Partner["Partner Maven hosted"]
    PX1 -.-> NFC1["PX1's own Not Found Cache"]
    PX2 -.-> NFC2["PX2's own Not Found Cache"]
~~~

**Key points to remember:**

- Publishing **directly into a hosted member** differs from publishing to a **remote watched by a proxy member**. The remote-publish-after-initial-404 case is the classic NFC scenario.
- If an artifact is already in a hosted repo on the same instance, yet the group is missing that member or a content selector denies it, **invalidating proxy NFC will not fix** missing group membership or permissions.
- A **group can cache/merge its own metadata** depending on format; invalidating a group can also impact related member caches. Do not label every stale metadata symptom as NFC.

### 4.3. Why You Should Not “Clear All Caches”

Invalidating cache on a **specific proxy** has a narrow blast radius. Invalidating a **group** can cascade to group members and trigger rechecking of stale metadata; high-traffic proxies in particular will send extra requests upstream.

Nexus **does not delete cached binaries** during a standard Invalidate Cache; Sonatype describes the action as expiring cached metadata/component ages and **purging the Not Found Cache**. Still, it **creates revalidation load remotely**, so scope it properly and monitor traffic afterward.

Source: [Repository Actions](https://help.sonatype.com/en/repository-actions.html).

## 5. Diagnosing 404s by Artifact Format

### 5.1. Maven: Watch GAV, POM/JAR, and Metadata

Suppose CI requests:

~~~text
groupId:    com.example.partner
artifactId: integration-client
version:    4.2.0
~~~

Maven repository layout:

~~~text
com/example/partner/integration-client/4.2.0/
  integration-client-4.2.0.pom
  integration-client-4.2.0.jar

artifactId level:
com/example/partner/integration-client/maven-metadata.xml
~~~

A read-only test from a host authorized to reach Nexus:

~~~bash
NEXUS="https://nexus.example.org"
PROXY="maven-partner-proxy"
GROUP="maven-company"
PATH_TO_POM="com/example/partner/integration-client/4.2.0/integration-client-4.2.0.pom"

curl -sS -o /dev/null -w 'proxy_http=%{http_code}\n' \
  "$NEXUS/repository/$PROXY/$PATH_TO_POM"

curl -sS -o /dev/null -w 'group_http=%{http_code}\n' \
  "$NEXUS/repository/$GROUP/$PATH_TO_POM"
~~~

This example contains no passwords and assumes read permissions allow the request; if auth is required, supply **read-only credentials** securely and never record tokens in URLs or logs.

**When analyzing:**

1. Confirm GAV and Maven path from the actual POM—do not guess hyphens or versions.
2. Verify the **upstream** actually has the POM/JAR with an authorized test, or evidence from the upstream owner.
3. Test the **proxy directly**, then the **group**: if the proxy returns 200 while the group returns 404, inspect group membership, rules, permissions, and metadata rather than blaming NFC prematurely.
4. Inspect `artifactId`-level metadata when using version ranges/`latest`, and `-SNAPSHOT`-level metadata when resolving snapshot timestamps.
5. Check local Maven cache and client update policy.

Example:

~~~bash
# Run in a Maven project configured with a valid mirror to Nexus.
# -U tells Maven to check for updated SNAPSHOT / metadata dependencies.
mvn -B -ntp -U -s settings.xml dependency:resolve
~~~

`mvn -U` **cannot force Nexus to bypass NFC**. It governs checking behavior in the Maven client; if the proxy returns 404 from an active negative cache, Maven can still report the artifact missing. Use a dedicated local repository when you need to isolate runner cache effects:

~~~bash
mvn -B -ntp -U -s settings.xml \
  -Dmaven.repo.local=./.m2-nfc-test dependency:resolve
~~~

Only use an authorized test directory; never delete shared `~/.m2` caches on CI runners.

### 5.2. npm: Package Metadata, Scopes, and Dist-Tags

The npm client typically relies on registry metadata to locate versions and tarballs. Suppose an internal package is published to an upstream npm registry proxied by Nexus via `npm-partner-proxy`.

If CI queries a version **before it is published**, an npm request to upstream may return Not Found. The proxy's negative cache may store that state. After publishing, you may need to verify both **package metadata** and the **tarball** at its specific URL.

Example query from a client using a Nexus registry:

~~~bash
npm view @acme/checkout-utils@2.0.0 version \
  --registry=https://nexus.example.org/repository/npm-company/
~~~

**Do not assume every npm “No matching version found” error is NFC.** The package might exist while the version is hidden by stale metadata, the `latest` dist-tag hasn't moved, the package was unpublished/quarantined, the token lacks permissions, the upstream returned `429`, or a lockfile pins an older version.

To distinguish, inspect:

- The actual registry in `.npmrc` or CI environment variables.
- Package metadata at the proper endpoint and the tarball URL advertised in that metadata.
- Scoped package names (such as `@acme/checkout-utils`); when constructing HTTP URLs manually, URL-encode characters per protocol instead of guessing paths from display names.
- `npm ci` relies on the lockfile; publishing a new version **does not automatically update an existing lockfile**.
- Local npm cache, upstream/CDN caches, and Nexus proxy cache can all refresh on different schedules.

**A good strategy:** use `npm view` to verify whether the registry/Nexus sees the version, then run `npm ci` on a workspace with an updated lockfile and a clean/controlled runner. Do not delete tarballs in the blob store to “force” npm to re-download.

### 5.3. Docker/OCI: Nonexistent Tag vs. Reassigned Tag

With a Docker proxy, clients request manifests by tag or digest. If upstream did not have tag `payments-api:2.1.0` on the first query, depending on format/endpoint, the proxy may cache a not-found result as supported. Once the tag appears, distinguish:

- **Tag previously did not exist**: closer to a negative cache scenario.
- **Tag already existed and was updated to point to a new digest**: primarily governed by **Maximum component age** and manifest caching behavior—do not focus only on NFC.
- **Manifest exists but layers fail to download**: could be permissions, storage, upstream, digest/manifest, or protocol—not necessarily NFC.
- **Image resides in an internal hosted repo**: do not mechanically apply public proxy NFC rules.

Example read operation (authorized environments only):

~~~bash
# The Docker registry host/port through Nexus depends on your
# Docker connector or reverse proxy configuration; illustrative only.
docker pull docker.nexus.example.org/library/sample:2.1.0
~~~

When logs report `manifest unknown` or `not found`, record the **registry host, repository path, tag/digest, timestamp, and identity**, then verify upstream. Never tamper directly with storage buckets holding layers. For production, pin images by **digest** when exact reproducibility of an approved build is required.

## 6. Diagnostic Workflow: “Upstream Has It, Yet Nexus Still Returns 404”

### 6.1. Gather Evidence Before Touching Cache

A concise seven-question runbook:

1. Which client reported the error: Maven, Gradle, npm, Docker, or an HTTP script? What are the **timestamp** and **exact request**?
2. Is the accessed Nexus URL a **group**, **proxy**, or **hosted** repository? If a group, which member should actually hold the artifact?
3. Did the upstream publish succeed? Can you **read back the POM/JAR/package manifest** from upstream using an authorized account?
4. Does the same artifact return 404 via the **direct proxy**, or only via the group?
5. Does that proxy have **Not Found Cache Enabled**, what is its TTL in minutes, and did the first miss happen before or after the publish?
6. Does the client have its own failure cache or use `--offline`, a stale lockfile, wrong version, or wrong repository ID?
7. Are there signs of other issues: `401/403`, routing rules, content selectors, group member order, TLS/upstream outages, firewall/quarantine, or remote rate limits?

Without proof that the upstream actually has the artifact, do not claim Nexus is “falsely holding a 404.” A publish might still be in flight, rejected, or uploaded to the wrong registry.

### 6.2. Decision Flowchart

~~~mermaid
flowchart TD
    Start["Client reports artifact not found"] --> Path{"Correct GAV/package/tag and Nexus URL?"}
    Path -->|No| FixPath["Fix coordinates, repo endpoint, or client config"]
    Path -->|Yes| Origin{"Origin upstream/hosted confirms artifact exists?"}
    Origin -->|No| Publish["Check publish logs, permissions, version, and true origin"]
    Origin -->|Yes| Kind{"Is request going through a Nexus proxy?"}
    Kind -->|No| Group["Check hosted/group membership, RBAC, metadata"]
    Kind -->|Yes| Direct{"Does direct proxy still report not found?"}
    Direct -->|No| Group
    Direct -->|Yes| NFC{"NFC enabled and signs of miss prior to publish?"}
    NFC -->|Yes| Invalidate["Consider invalidating specific proxy / TTL after approval"]
    NFC -->|Unclear| Other["Check metadata cache, upstream, auth, routing, logs"]
    Invalidate --> Check["Retest from an isolated client cache"]
    Other --> Check
    Group --> Check
    Check --> Result{"POM/JAR/package/manifest and client resolution succeed?"}
    Result -->|Yes| Done["Record results, update runbook and metrics"]
    Result -->|No| Escalate["Deep investigation, escalate to Platform/Sonatype if needed"]
~~~

### 6.3. Cause Differentiation Table

| Signal | Definitely NFC? | What to Verify |
|---|---|---|
| Upstream published right after a 404, proxy still 404 | **Higher likelihood** | NFC enabled/TTL, time of first miss, path, and logs |
| Proxy 200, yet group 404 | **Insufficient** | Group members, permissions, group metadata, routing/selectors |
| Hosted has artifact, not yet in group | **No** | Add/adjust member after review, verify read path |
| Maven still fails, GET same POM via proxy returns 200 | **No longer proxy NFC for that path** | `.m2`, `.lastUpdated`, mirrors, and client policies |
| `npm view` says version missing, upstream metadata stale | **Insufficient** | Dist-tag, metadata age, lockfile, upstream publish |
| Nexus returns `401/403` | **Do not conclude NFC** | Tokens, auth realms, roles, content selectors |
| Gateway returns `502/504` | **Do not conclude NFC** | Network, upstream proxy, TLS, timeouts |
| Upstream returns `429` | **Do not conclude NFC** | Rate limits, retry policy, and traffic pacing |
| Old Docker tag still resolves to old digest | **Likely positive content cache** | Maximum component age, manifest/registry protocol |
| Cache invalidated, real upstream still 404 | **Not an active old NFC record as root cause** | Not yet published, wrong URL, permissions/upstream |

HTTP `404` is merely a **client-side symptom**; auth or proxy policies sometimes surface the same root problem under different status codes. Diagnosis must rely on multiple observation points, not a single log line.

## 7. Configuring Not Found Cache in Nexus

### 7.1. Open the Right Proxy Repository

With an account holding repository administration permissions:

1. Open **Settings → Repositories** (Classic UI menu paths may differ by version).
2. Select the target **proxy repository**, e.g., `maven-partner-proxy`; do not confuse it with the `maven-company` group.
3. Inspect **Negative Cache**: `Not Found Cache Enabled` and `Not Found Cache TTL` (in **minutes**).
4. Record the current values alongside **Maximum metadata age** / **Maximum component age** to understand the full lifecycle.
5. If a policy change is needed, document the reason, owner, upstream load impact, rollback plan, and test before saving.

The value `1440` minutes is Sonatype's documented default, not a guarantee that every organization runs 24 hours. Operators must **read the actual configured value**; a previous reduction from 1,440 to 15 minutes might have been a deliberate decision to support a partner pipeline.

### 7.2. Considerations When Lowering TTL

If a proxy targets a frequently updated internal or partner hosted repo, waiting 24 hours may violate SLAs. You can evaluate a **smaller TTL**—such as 5, 15, or 30 minutes—in a test environment per business requirements.

These are **example parameters to measure**, not universal optima:

| Upstream Type | Behavior | Policy Direction |
|---|---|---|
| Large public registry, many nonexistent lookups | Frequent repeated requests; rate-limit risk | Keep NFC enabled and TTL sufficiently long unless clearly justified |
| Internal/partner publishing new versions continuously | Many artifacts queried before appearing | Lower TTL carefully or improve publish/consumer synchronization |
| Registry with low rate limits or expensive links | Every miss adds round-trips and cost | Avoid overly low TTLs and curb futile requests |
| Pipelines needing artifacts immediately after publish | Freshness outweighs some cache hits | Design post-publish triggers, readiness checks, and selective invalidation |
| Unreliable upstream | Risk of 404s due to abnormal upstream/routing issues | Fix upstream/policies first; do not disable NFC arbitrarily |

**Trade-off:** A short TTL shrinks the stale-404 window but increases upstream request load. A long TTL reduces upstream requests but delays newly published artifacts after a prior miss. Do not disable NFC across an entire registry just because one package appeared late; understand request volume, dependency patterns, and SLAs.

### 7.3. Security and Provenance Considerations

Never build an automatic fallback that “on 404, disables cache or switches to another public registry.” Bypassing Nexus can:

- Circumvent package source controls and Repository Firewall/intake policies.
- Cause clients to download an identically named package from an unapproved source (**dependency confusion**).
- Break package/digest traceability and create divergence between dev, CI, and production.
- Leak internal package names to external registries.

If an internal library is missing from Nexus, first verify the **publish pipeline and true origin**, rather than adding a public fallback in Maven/npm/Docker clients.

## 8. Refreshing Safely via Scoped Invalidate Cache

### 8.1. Actual Effect of Invalidate Cache

According to Sonatype, **Invalidate Cache**:

- Marks cached values tied to **Maximum metadata age** and **Maximum component age** as stale so the next request can recheck upstream.
- **Clears/purges the Not Found Cache** of the relevant proxy repository.
- **Does not delete cached binary/component files** in the blob store.
- Can apply to relevant members if run on a **group**; thus a group with many proxies can generate significant upstream HTTP traffic on subsequent reads.

**Do not confuse** this with `Cleanup Policy`, component deletion, `Compact Blob Store`, or rebuilding search indexes. Those operations have different purposes and risks, and **are not standard fixes for stale 404s caused by NFC**.

### 8.2. UI Procedure

Recommended workflow during an incident:

1. Confirm evidence: upstream has the artifact, path is correct, and proxy NFC may hold the negative entry.
2. Select the relevant **proxy repository** under **Settings → Repositories**.
3. Run **Invalidate Cache** on that exact proxy using an authorized account under approved change procedures.
4. Record the timestamp and affected repository.
5. Retry GET for the **exact path** on the proxy/group, then run the Maven/npm/Docker client with a controlled cache.
6. Monitor upstream request rates, 429/5xx errors, and other pipelines after the refresh.

When a group has multiple members, invalidating the **target proxy** is usually the narrower action. Only invalidate the group if group metadata or multiple members truly need refreshing and the broader impact is accepted.

### 8.3. REST API for Approved Automation

The Nexus REST API provides:

~~~http
POST /service/rest/v1/repositories/{repositoryName}/invalidate-cache
~~~

This endpoint applies to a **proxy or group**, per Nexus API reference. Example using `curl` to invalidate **a clearly identified proxy**:

~~~bash
NEXUS="https://nexus.example.org"
TARGET_REPOSITORY="maven-partner-proxy"

# This command mutates cache state: run only after approval.
# curl -u specifies username only so it can prompt interactively;
# never embed passwords/tokens in URLs or source code.
curl -sS -u ops-repository-admin -X POST \
  -o /dev/null -w 'invalidate_http=%{http_code}\n' \
  "$NEXUS/service/rest/v1/repositories/$TARGET_REPOSITORY/invalidate-cache"
~~~

Do not run this command against production during training without authorization and change approval. Success HTTP codes vary by endpoint/version; verify status and response against your API instance rather than **declaring success just because the command ran**. On 401/403, check API permissions; on 404, verify the repository name and API base path.

**In CI automation:** do not hand out Nexus admin tokens to all project pipelines. If post-publish invalidation is needed, use a dedicated protected workflow restricted to approved repository names, rate-limited, and audited. Often a better pattern is having consumers wait for **readiness proof from upstream and Nexus** rather than invalidating cache on every build.

### 8.4. Post-Invalidation Caveats

- Requests after invalidation can still return 404 if the upstream lacks the content or paths/permissions are wrong.
- Maven/Gradle/npm clients may still cache prior failures and avoid making a new request; verify with an isolated test client.
- Group metadata may refresh on a different schedule depending on format and settings; compare direct proxy vs. group.
- During peak hours, invalidating multiple groups/proxies can spike outbound requests. Scope carefully and monitor impact.
- If an artifact is quarantined/blocked by a security policy, **invalidation must never be used to bypass the block**.

## 9. Operational Design to Prevent Negative Cache CI Disruptions

### 9.1. Do Not Let Consumers Run Before Producers Publish

For internal or partner-controlled upstreams, even optimal cache tuning cannot save an out-of-order pipeline.

~~~mermaid
flowchart TD
    Build["Producer build + test"] --> Publish["Publish to upstream hosted"]
    Publish --> Verify["Read-back from upstream with read-only account"]
    Verify --> Ready{"POM/JAR/manifest actually ready?"}
    Ready -->|No| Wait["Investigate publish, hold consumer trigger"]
    Ready -->|Yes| ProxyCheck["Check via Nexus proxy/group"]
    ProxyCheck --> ProxyReady{"Readable via proxy?"}
    ProxyReady -->|No| Diagnose["Check NFC/TTL/metadata/permissions; controlled invalidate"]
    Diagnose --> ProxyCheck
    ProxyReady -->|Yes| Consume["Trigger CI consumer"]
    Consume --> Record["Record GAV/digest/checksum and outcome"]
~~~

If both systems are on the **same Nexus instance**, consider having clients read a group containing the **hosted member** directly instead of publishing to an upstream and re-proxying unnecessarily. If a partner controls the upstream, establish a version/path handoff protocol and confirm publication completes before fanning out CI jobs.

### 9.2. Set SLAs Based on Source Volatility

A cache policy should not be picked by intuition (“shorter is fresher”). For example:

- **Public Maven releases**: versions are typically immutable; default NFC is sensible when builds contain typos.
- **Partner Maven releases**: partner releases 20 times/day and CI often polls early; lower TTLs may be needed, after measuring outbound load.
- **Public npm**: package metadata/dist-tags change; coordinate NFC with metadata max age and supply chain policies.
- **Docker proxies**: tags can be mutable; check component cache age for existing tags, not just NFC.

Maintain an inventory table per proxy: owner, remote URL, format, max-age parameters, NFC enabled/TTL, request volume, 404/429/5xx rates, and handling steps when upstream publishes new packages.

### 9.3. Avoid Retry Spam

If CI is missing a package due to NFC, retrying every second across hundreds of runners **is unlikely to surface it any faster** within the TTL window. It just floods Nexus with traffic and bloats logs. Use bounded exponential backoff in legitimate workflows, distinguish transient failures from wrong versions/paths, and stop after an SLA-defined wait. When reliable publication events exist, trigger consumers from those events instead of polling blindly.

## 10. Monitoring and Meaningful Alert Signals

### 10.1. Metrics Worth Recording

| Metric Group | Purpose | Observation Source |
|---|---|---|
| HTTP status by repository/format | Detect abnormal 404 spikes | Nexus access/request logs, reverse proxy/ingress |
| Outbound requests to upstream | Confirm whether proxy re-queries remote, spot retries/rate limits | Nexus outbound logs/metrics, network telemetry |
| 429/5xx/timeout rates | Detect upstream overload or network faults | HTTP telemetry and logs |
| Time from publish to first successful proxy read | Measure actual freshness against SLA | Producer CI events + consumer tests |
| Manual invalidation frequency | Spot ill-suited TTLs or consumers polling before publish | Audit/change logs |
| Cache invalidations by group | Assess multi-proxy blast radius | Repository management audit |
| Metadata/component/NFC TTLs | Correlate incidents with cache policies | Nexus repository config snapshots |
| Nexus vs. CI client cache hits | Separate runner cache from server cache | CI build logs and monitoring |

Do not assume every Nexus version exposes a built-in metric named `negative_cache_hits`. If no public counter exists, gather evidence from **logs, request timelines**, and discrepancies between direct upstream and proxy responses. Time-box and authorize verbose debug logging because logs may capture package names, internal URLs, or sensitive metadata.

### 10.2. Alerts Smarter Than “Every 404 Is an Incident”

A high 404 rate can stem from typos in application dependencies; not every 404 means Nexus is broken. Useful alerts combine conditions:

- An artifact **confirmed published** yet **continuously failing via proxy** beyond the TTL/SLA window.
- Sudden new 404s immediately after modifying group members, proxy URLs, or auth policies.
- Upstream starting to return 429/5xx after lowering TTLs or invalidating large groups.
- Multiple CI release jobs blocked even though the package exists upstream with valid permissions.

Segment request rates by endpoint and team so routine “normal not found” noise does not mask critical release 404s.

## 11. Troubleshooting Scenarios

### Scenario A — New Partner Maven Artifact Still Returns 404 on Proxy

**Context:** Partner published `com.example.partner:integration-client:4.2.0` at 09:05. CI had requested it earlier at 09:00 and received 404. `maven-partner-proxy` has Not Found Cache TTL = 1,440 minutes.

**Reasoning:** NFC is a plausible candidate because the “not found” request occurred prior to publication. Subsequent proxy requests returning 404 during the TTL window are expected.

**Runbook:** verify upstream via authorized POM/JAR GET; check proxy config and logs; test proxy directly; with sufficient evidence, invalidate the **target proxy** under change approval; retest with an isolated Maven cache; if still 404, inspect metadata, group membership, and roles.

### Scenario B — Maven POM Present on Proxy, Missing via Group

**Context:** GET POM through `maven-partner-proxy` returns 200, while GET for the same POM through `maven-company` returns 404.

**Reasoning:** This cannot be blamed directly on proxy NFC holding a negative entry **for that same path**, since the proxy already returned the POM. Check **group membership, content selectors, group metadata, routing rules, and permissions**.

**Runbook:** compare member lists, ordering, and permissions using the same identity as CI; if only group metadata is stale, consider invalidating the **group** after impact review. Do not run cleanup or delete blobs.

### Scenario C — npm Package Just Published, Lockfile Unchanged

**Context:** Version `@acme/checkout-utils@2.0.0` exists upstream and the proxy already returns updated metadata, yet `npm ci` still installs `1.9.0`.

**Reasoning:** `package-lock.json` likely pins 1.9.0. This is not an NFC issue if `npm view ...@2.0.0` via Nexus already succeeds.

**Runbook:** inspect semver ranges, lockfile, registry in `.npmrc`, and selected version; update dependencies/lockfile through code review and run CI tests. Do not invalidate the whole registry unnecessarily.

### Scenario D — Existing Docker Tag Still Resolves to Old Manifest

**Context:** Upstream moved the `stable` tag to a new digest. The Nexus Docker proxy still serves the old digest; there was no prior 404.

**Reasoning:** This points to **positive component caching/staleness**, not negative caching. Check maximum component age, upstream, registry manifests, and your organization's immutable-tag policy.

**Runbook:** verify upstream digest via approved tools, review Docker proxy caching policy, and consider scoped invalidation; for release environments, prefer digest-pinned deployments to avoid mutable-tag surprises.

### Scenario E — CI Runs `mvn -U` and Still Gets 404

**Context:** A developer reports adding `-U`, yet CI still fails with `Could not find artifact`.

**Reasoning:** `-U` instructs the **Maven client** to check updates per policy; it does not force the Nexus proxy to ignore NFC. Additionally, the client might be querying the wrong group/version or lack permissions.

**Runbook:** test HTTP GET for the exact POM/JAR against the proxy; check upstream and TTLs; if NFC is confirmed, invalidate the specific proxy per procedure; then re-run `-U` with an isolated cache to separate server and client layers.

### Scenario F — High 404 Volume Caused by a Misspelled Package

**Context:** A module POM lists dependency `org.example:utilitiy:3.1` instead of `org.example:utility:3.1`. All CI runners repeatedly request the misspelled name.

**Reasoning:** This is a case where negative caching **is helping**, because repeatedly querying upstream will never produce the artifact.

**Runbook:** fix the coordinates, open a PR, and lock the right version. Do not lower TTLs, disable caching, or add public registries just to silence 404s.

## 12. Hands-On Exercise: Reproducing Negative Cache in Staging

### 12.1. Preparing an Authorized Environment

Execute this exercise only in **Nexus staging/test**, never affecting production:

- A **Maven hosted upstream** `maven-upstream-test` where test uploads are allowed.
- A **downstream Maven proxy** `maven-upstream-proxy` pointing to the upstream URL. You can use two Nexus instances or a single test system with approved proxy/remote configuration; avoid proxy loops or endpoint conflicts.
- A **Maven group** `maven-training-read` containing the downstream proxy.
- A dedicated nonexistent artifact, e.g., `org.example.training:nfc-demo:0.0.7`.
- A test publish account restricted to writing to the hosted upstream; a consumer account restricted to reading via proxy/group.
- Recorded **NFC Enabled/TTL**, max component age, max metadata age, and start timestamp.

### 12.2. Hands-On Steps

**Step 1 — Confirm the artifact is absent upstream.** Query the exact POM/JAR using the hosted URL and verify you get Not Found (not 401/403). Avoid approximate name searches.

**Step 2 — Trigger the first miss through the proxy.** Use HTTP GET or a test Maven client with an isolated cache to request the exact POM:

~~~bash
PROXY_BASE="https://nexus-staging.example.org/repository/maven-upstream-proxy"
ARTIFACT_PATH="org/example/training/nfc-demo/0.0.7/nfc-demo-0.0.7.pom"

curl -sS -o /dev/null -w 'first_proxy_http=%{http_code}\n' \
  "$PROXY_BASE/$ARTIFACT_PATH"
~~~

Save the timestamp and response. If the proxy does not return 404, check whether the upstream already had the package, auth permissions, or test config before continuing. **Do not assume every 404 automatically creates an NFC entry**: verify the request actually reached the remote, NFC status, and logs.

**Step 3 — Publish the artifact via a supported method.** Use `mvn deploy`, `maven-deploy-plugin`, or Gradle `maven-publish` to the test hosted upstream. Do not copy POM/JAR files directly into the blob store directory. Record the commit/version and publish completion.

**Step 4 — Verify the upstream now has the artifact.** GET the POM/JAR directly from upstream using an authorized account, confirming HTTP 200 and checksum if needed.

**Step 5 — Re-query via proxy within TTL.** Use the same URL and compare statuses; with NFC enabled and within the TTL window, you may observe the not-found result again even though upstream now holds the artifact. If not reproduced, the initial request may not have triggered NFC, the cache may have expired/invalidated, or the endpoint may be handled differently by format/version. Record real observations—do not alter logs to fit expectations.

**Step 6 — Test Invalidate Cache on the specific proxy.** Obtain staging admin permission, invalidate `maven-upstream-proxy`, then re-query the same POM/JAR. Verify GET through the group using the consumer identity.

**Step 7 — Compare client cache.** How do Maven `-U` or a fresh test cache behave compared to direct HTTP GET? Record both proxy and group requests.

**Step 8 — Optimization discussion.** Suppose 100 runners per minute request a nonexistent version: how do a 5-minute TTL and a 1,440-minute TTL differ in upstream checks and artifact wait time? Do not fabricate exact request counts; explain how request rate, cache keys, client concurrency, and TTL govern traffic.

### 12.3. Result Submission Table

| Test Step | Expected Logic | Observed Result |
|---|---|---|
| Upstream before publish | 404 accurate because package does not exist | Record HTTP/time |
| First proxy request | May return 404 and record NFC | Record HTTP/log |
| Upstream after publish | 200 with valid POM/JAR | Record HTTP/checksum |
| Proxy after publish, before TTL | May remain 404 due to NFC | Record HTTP/time |
| Proxy after invalidate | Readable if no other error exists | Record HTTP/time |
| Group after invalidate | Consumer reads correct version | Record HTTP/time |
| Maven cache test | Resolves via exact Nexus endpoint | Record command/output |
| Impact on upstream | Did requests rise upon cache refresh? | Record logs/metrics |

**Conclusion standard:** only report “reproduced negative cache” when supported by a timeline, proof the upstream had the package, and the corresponding state transition upon expiration/invalidation. Never assume all future 404s share this single cause.

## 13. Review Questions

**Q1. How does negative cache differ from positive cache?**  
Negative cache stores a *not-found result* instead of successful content/metadata. Its TTL avoids re-querying the remote for the configured duration.

**Q2. Does NFC live on a Nexus group or proxy?**  
Per Sonatype documentation, NFC belongs to **proxy repositories**; groups do not have their own NFC. Invalidating a group can affect member caches.

**Q3. What is the default Not Found Cache TTL?**  
Sonatype documents **1,440 minutes / 24 hours**, though operators must inspect the actual configured value.

**Q4. Why might `mvn -U` still encounter 404?**  
`-U` governs Maven client update checks and does not force a Nexus proxy to bypass an active NFC entry.

**Q5. Should NFC be disabled system-wide?**  
There is no general reason to do so. Disabling or slashing TTLs increases upstream requests, cost, and rate-limit risk; tune per proxy based on publication requirements.

**Q6. What should you do when upstream returns 200 but the group returns 404?**  
Compare direct proxy vs. group, members, permissions, content selectors, and metadata; do not immediately invalidate all of Nexus.

**Q7. Does Invalidate Cache delete cached artifacts?**  
Sonatype documents that it **does not delete cached binaries**. It expires cache ages and purges NFC so subsequent requests can recheck upstream.

**Q8. If a Docker tag changed its digest but always existed previously, is that definitely NFC?**  
No. That is primarily **positive component cache/manifest staleness** and mutable tag behavior.

**Q9. Why can a 404 also be a security signal?**  
If clients automatically fall back from Nexus to public registries upon seeing 404, they can bypass policies and raise dependency confusion risks.

**Q10. Can NFC be fixed by deleting blobs in the data directory?**  
No. Deleting blobs directly can break database↔blob consistency and delete artifacts in use; use authorized UI/REST **Invalidate Cache** instead.

## 14. Operational Checklist

- [ ] Record **repository name, format, type, and upstream URL**; distinguish group/proxy/hosted.
- [ ] Verify exact GAV/package/tag/digest, repository endpoint, and client identity.
- [ ] Confirm **upstream has the artifact** via an authorized read, not just publish logs.
- [ ] Inspect **Not Found Cache Enabled/TTL**, Maximum metadata age, and Maximum component age.
- [ ] Distinguish genuine 404s, active NFC entries, stale metadata, and client caches.
- [ ] For groups, test the same path via the **direct proxy member** to narrow scope.
- [ ] Do not use `mvn -U` or `npm cache clean` as a substitute for checking server NFC.
- [ ] Never directly delete/modify the blob store or database to “fix cache.”
- [ ] Only **Invalidate Cache** on the specific proxy with evidence and approval; understand group impact if targeting a group.
- [ ] After invalidating, retest the POM/JAR/npm metadata/Docker manifest with a controlled client/cache.
- [ ] Monitor outbound requests, HTTP 429/5xx, latency, and CI failures after changes.
- [ ] Design **producer publish → verify → consumer resolve**, minimizing consumer polling before publication.
- [ ] Assign owners and periodic review dates for per-proxy TTLs; avoid global TTL cuts over a single incident.
- [ ] Archive records including timestamps, endpoints, Nexus version, NFC state, before/after HTTP status, and change decisions.

## Official References

1. [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): **Not Found Cache Enabled**, **Not Found Cache TTL** (default 1,440 minutes), and repository configuration sections.
2. [Sonatype Support — How should I configure Proxy Repository Cache setting](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting): distinguishing maximum component age, maximum metadata age, negative cache, and invalidation effects.
3. [Sonatype — Repository Actions](https://help.sonatype.com/en/repository-actions.html): **Invalidate Cache** for proxy/group, NFC purging, metadata/component cache, and group member impact.
4. [Sonatype Support — Repository: Troubleshooting Artifact Download Failures](https://support.sonatype.com/hc/en-us/articles/23865666617747-Repository-Troubleshooting-Artifact-Download-Failures): proxy-only NFC and other 404 causes such as group membership, permissions, and metadata.
5. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group behavior and proxy caching.
6. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): `POST /v1/repositories/{repositoryName}/invalidate-cache` in the REST API.
7. [Sonatype — Scaling with Proxy Nodes](https://help.sonatype.com/en/scaling-with-proxy-nodes.html): cache considerations across proxy nodes and upstreams.
8. [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html): remote/local Maven repositories and dependency resolution behavior.
9. [npm — Configuring npm](https://docs.npmjs.com/cli/v10/using-npm/config): registries, caching, and npm client configuration.
10. [Docker — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): manifests, blobs, HTTP responses, and error codes in the Docker registry protocol.
