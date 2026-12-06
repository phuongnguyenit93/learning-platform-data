# Understanding Component and Metadata Cache Expiration in Nexus Repository

## 1. Context: Why Hasn't a New Artifact Appeared Yet?

**Sonatype Nexus Repository** is commonly deployed as a single access point for Maven, Gradle, npm, Docker, and other artifact ecosystems. Nexus **proxy repositories** download and store copies of content from a **remote repository** (upstream) to reduce latency, bandwidth usage, and external requests.

The benefits of caching also raise operational questions:

- A new version was just published upstream, yet CI downloading through Nexus still receives `404 Not Found`.
- `maven-metadata.xml` or the version list remains stale, even though the new artifact exists on the remote.
- A Docker tag was updated on the upstream registry, yet `docker pull` via Nexus still returns the old manifest.
- Nexus still serves an old JAR even though the upstream overwrote the same version.
- An administrator clicks **Invalidate Cache**, yet blob store disk usage does not decrease.

These behaviors can involve **two primary cache expiration settings**: **Maximum component age** and **Maximum metadata age**. To handle missing-artifact scenarios completely, you also need to understand **Negative Cache / Not Found Cache TTL**. These are **per-proxy-repository** settings, not retention or backup mechanisms.

### Learning Objectives

After this lesson, the reader will be able to:

1. Distinguish *component*, *metadata*, and *not-found results* in the cache.
2. Explain the meaning of `-1`, `0`, and positive values measured in **minutes**.
3. Predict when Nexus serves a cached copy versus when it revalidates or re-queries the remote.
4. Configure appropriate expiration settings for Maven releases, Maven snapshots, npm, and Docker.
5. Choose between **waiting for TTL expiration**, **Invalidate Cache**, adjusting configuration, or investigating client caches instead of manually deleting data.

> **Scope:** This lesson focuses on **Nexus Repository 3 proxy repositories** within the scope of artifact storage and distribution operations for CI/CD. Exact behavior may depend on format, Nexus version, remote server, group repository, and client. Suggested values are **starting points for measurement**, not mandatory optimal settings for every organization.

## 2. Request Path Diagram

```mermaid
flowchart LR
    C["Maven / Gradle / npm / Docker"] --> G["Nexus group<br/>e.g., maven-public"]
    G --> H["Nexus hosted<br/>maven-releases"]
    G --> P["Nexus proxy<br/>maven-central"]
    P --> CACHE[("Cache: blobs, metadata,<br/>not-found records")]
    P -->|"Miss / needs revalidation"| U["Upstream registry"]
    U -->|"Component, metadata,<br/>404, or error"| P
```

For a **proxy repository**:

1. The client sends a request to Nexus (possibly through a group).
2. Nexus checks whether the corresponding content or status is already cached.
3. If a valid cache entry exists according to settings and format rules, Nexus can return the data **without sending a request to the upstream**.
4. If the content is not yet cached or has reached the age where rechecking is required, Nexus may contact the remote to fetch a new copy or **revalidate** stored data.
5. Nexus serves the client from the cache when appropriate and updates the cache state.

**“Expiration” does not mean “automatic file deletion” or “immediate background re-download.”** Revalidation typically occurs when a relevant request arrives after the age limit; Nexus does not necessarily scan and re-download every artifact proactively the moment a TTL expires.

### Three Data Types to Distinguish

| Type | Examples | Question the Cache Answers |
|---|---|---|
| **Component / artifact content** | JAR/POM, npm tarball, Docker manifest or layer (depending on format classification) | “Does the stored component need to check the remote to see if it changed?” |
| **Metadata** | Maven `maven-metadata.xml`, npm version list, format-specific index/manifest info | “Does the version list / package attributes need to be refreshed?” |
| **Negative result** | Remote returned `404` for a version name or path | “Should we ask the remote again about something previously confirmed not to exist?” |

Do not rely solely on file extensions to assume which items count as components versus metadata across all formats. Nexus applies **format-specific handling**—for example, Maven metadata can be affected by interactions between both cache age settings. When exact diagnosis is needed, check the request URL and documentation for the running format/release.

## 3. Maximum Component Age

**Maximum component age** is the maximum number of minutes Nexus allows a **cached component** to exist before *checking whether the upstream has a modified version of that content*, when an eligible request arrives.

For example, a Maven proxy has stored `com/acme/lib/1.2.0/lib-1.2.0.jar`. If the remote always publishes **immutable** releases, rechecking the JAR contents on every download adds little value while increasing HTTP overhead and risking rate limits.

### Special Values

| Value | Meaning | When to Consider |
|---|---|---|
| `-1` | **Do not check remote for redeployed versions of an already-cached component**; prefer serving the stored copy | Immutable releases, digest-pinned/immutable artifacts; accepts that anomalous overwrites will not be automatically detected |
| `0` | **Check for component changes on every eligible request** | Short-term investigation or upstreams that allow redeployments; adds network load |
| `60` | After roughly 60 minutes of cache age, the next request may trigger a remote check | Internal repos where overwrites are possible and high freshness is needed |
| `1440` | One day (24 hours) | Common default for proxies with mutable content |

**Note:** `-1` does not mean Nexus *never downloads new components*. When a client requests an **uncached component** and metadata/negative cache allow discovering it, Nexus can still download the new component from upstream. `-1` only disables rechecking **already-stored content** in case the upstream redeployed at the same coordinates.

### Timeline Example

Suppose Maximum component age is **60 minutes**:

```text
09:00  Client A downloads app-1.0.jar for the first time
       → Nexus fetches from remote, caches it, and returns to client.

09:15  Client B requests the same URL again
       → Cache is still within age limit; stored copy is typically returned.

09:35  Upstream overwrites app-1.0.jar (not recommended for releases).
       → Nexus does not detect this immediately just because upstream changed.

10:01  Client C requests the same URL
       → 60-minute component age has elapsed; request may
         trigger check/revalidation with remote.
       → If a change is detected, Nexus can fetch the new copy.
```

The timestamps above illustrate the check condition, **not a guarantee** that a network request fires at exactly 10:01. The remote may or may not support conditional requests, Nexus may encounter network errors, and certain metadata types follow combined rules.

### What Value Should You Set?

For **immutable Maven releases**, Sonatype documentation recommends `-1` to avoid checking already-cached content. For an upstream that **allows redeployments**, choose a positive number of minutes or `0` based on stale-data tolerance and request volume. For **mutable Docker tags**, keeping cached copies forever is unsuitable if users must always receive new content under the same tag; conversely, images referenced by digest naturally fit the immutable model.

Sources: [How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 4. Maximum Metadata Age

**Maximum metadata age** defines the duration, in **minutes**, that Nexus may use **cached metadata** before querying the upstream for updated version/package information when a relevant request arrives.

Metadata usually determines which **new versions clients can see**, whereas components are the payload downloaded for those versions. Thus you may see cases where:

- Nexus can download a new JAR if given its direct URL, yet the version list in `maven-metadata.xml` is still old.
- An npm client does not yet see a new dist-tag or version because the metadata cache has not refreshed.
- A Docker client has not picked up a new manifest/tag under the proxy's caching rules.

### Special Values

| Value | Meaning | Risks / Trade-offs |
|---|---|---|
| `-1` | **Do not automatically check upstream for new metadata** | May never discover new versions, so rarely appropriate for updated repositories |
| `0` | Check metadata on every eligible request | High freshness, but costly round-trips and easy to hit remote rate limits |
| `5`, `15`, or `60` | Allow metadata to stay cached for the specified minutes | Balances freshness against performance |
| `1440` | 24 hours, common default configuration | Fewer requests, but discovering new versions can lag by up to roughly a day |

**Key distinction:**

> Component age primarily answers: **“Has the content of an already-cached version changed?”**
>
> Metadata age answers: **“Are there new version/package entries or metadata changes on the upstream?”**

Nexus documentation notes an important exception to remember: **for component metadata, Nexus honors the greater of Maximum component age and Maximum metadata age before rechecking**. Therefore, do not assume setting metadata age = `0` always refreshes **every metadata URL** on every read if component age remains high. Inspect the specific path and format, and test behavior on your running instance.

Examples:

| Component Age | Metadata Age | Remarks |
|---|---|---|
| `-1` | `1440` | Good for immutable release proxies: never revalidate old JARs, periodically check for new versions |
| `-1` | `0` | Do not revalidate cached components, but check new-version metadata very frequently |
| `1440` | `0` | Component metadata may not update as expected due to the **greater-age** rule |
| `60` | `60` | Bounds the stale window to roughly one hour across related cache paths |
| `0` | `0` | Maximizes freshness via frequent checks, but increases requests and latency |

This is a model for **selection and testing**, not a strict real-time arithmetic formula: `-1` is a sentinel value (disabling component rechecks), not a negative age used directly in ordinary subtraction.

### Example: New Version Published, Yet CI Does Not See It

Suppose a Maven proxy has metadata age = **1440 minutes**:

```text
Monday 08:00   Nexus fetches version list from upstream: 1.0, 1.1.
Monday 09:30   Upstream publishes version 1.2.
Monday 10:00   CI requests metadata via Nexus.
                  Nexus may return valid cached metadata (without 1.2).
Tuesday 08:05  CI requests metadata via Nexus again.
                  Metadata age has expired → Nexus can revalidate.
                  If upstream is reachable, version 1.2 appears.
```

Do not conclude “the repository is broken” just because a new version does not appear within a **valid metadata cache window**. If internal release requirements demand immediate visibility, choose a lower TTL for the internal proxy, or use **Invalidate Cache** on that exact proxy for one-off handling. Also check the **negative cache** if version 1.2 was previously requested and returned 404.

Sources: [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html), [Repository Types](https://help.sonatype.com/en/repository-types.html).

## 5. Negative Cache: Not Found Cache Enabled and TTL

The cache does not only hold artifacts that **exist**. When an upstream returns **404 Not Found** for a path or component, Nexus can store a *negative cache entry*: recording “not found at the time of check” and avoiding re-querying the remote for matching requests during the configured window.

Settings commonly found in a proxy repository:

- **Not Found Cache Enabled**: whether to cache not-found results.
- **Not Found Cache TTL**: minutes to retain a 404 result; **1440 minutes (24 hours)** is a common default.

### Practical Example

```text
10:00  CI requests com.acme:lib:2.0.0 (not yet on upstream).
       Upstream returns 404; Nexus stores negative cache entry.

10:05  Release team publishes com.acme:lib:2.0.0 to upstream.

10:10  CI retries the exact same path.
       Nexus may continue returning 404 from negative cache.

10:15  Operator runs Invalidate Cache on that specific proxy.
       Negative cache is cleared.

10:16  CI retries and Nexus can query upstream,
       retrieving the artifact if metadata/URL, permissions, and upstream are valid.
```

If negative TTL = 1440 and no manual invalidation is run, the not-found result can persist until the TTL expires, **even though the artifact already exists on the upstream**.

### Do Not Confuse with Component/Metadata Age

| Cache Type | What Is Known | When Is It Rechecked? |
|---|---|---|
| Component | Content that **already exists** in the proxy | Per component age; `-1` may skip checking redeployments |
| Metadata | Version/index info that **already exists** | Per metadata age and relevant format rules |
| Negative | Path/component **previously not found** | Per Not Found Cache TTL or upon invalidation |

**Important point:** negative caching is designed to reduce repeated requests for nonexistent items, helping prevent rate limiting. Do not disable negative caching across an entire proxy just to work around one newly published version; instead, invalidate the specific repository or choose a lower TTL when an internal upstream genuinely updates frequently.

Do not assume 401, 403, timeouts, or 5xx errors are cached the same way as 404. Those errors require investigating authentication, proxy networking, or remote health. If Nexus is **Blocked** or **Auto-blocked**, fetching new content from upstream is also affected even after TTLs expire.

Sources: [How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting), [Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html).

## 6. Summary Comparison Table

| Property | Maximum Component Age | Maximum Metadata Age | Not Found Cache TTL |
|---|---|---|---|
| Scope | **Proxy repository** | **Proxy repository** | **Proxy repository** (when negative cache is enabled) |
| What does it cache? | Previously downloaded components | Downloaded metadata/indexes/version lists | Conclusion that remote returned 404 |
| Unit | Minutes | Minutes | Minutes |
| Common default | `1440` | `1440` | `1440` |
| `0` | Check component changes on each eligible request | Check metadata frequently | Check UI/release behavior; use official disable/invalidate if negative caching must be bypassed |
| `-1` | Do not revalidate cached components | Do not revalidate metadata for new versions | Do not assume identical semantics to the other two fields |
| Upon expiration | Revalidates when a relevant request arrives | Re-queries upstream to update metadata on relevant request | Allows re-querying previously 404 paths |
| Does NOT mean | Deleting components from the blob store | Deleting metadata from storage | Deleting actual artifacts |
| Impact if too low | More requests, latency, higher risk of upstream rate limits | Increased upstream queries, higher cost | Repeated 404 queries |
| Impact if too high | Delayed detection of redeployed same version/tag | Delayed visibility of new versions | Delayed visibility of newly added assets that previously 404'd |

### Operational Rules

1. **Do not use cache age as a cleanup policy.** These fields govern proxy data freshness, not storage reclamation scheduling.
2. **Do not change all three TTLs at once without measuring a baseline.** Changing them simultaneously makes it hard to pinpoint the cause if rate limits or latency increase.
3. **Do not default all repositories to `0`.** Nexus performance depends heavily on reducing upstream requests.
4. **Do not use `-1` for metadata where new versions appear frequently**, unless intentional and backed by another refresh mechanism.
5. **Always check client and group caches.** Even after Nexus refreshes, Maven/Gradle/npm/Docker clients or group metadata can introduce observed delays.

## 7. Impact on Maven, npm, and Docker

### 7.1. Maven and Gradle: Releases vs. Snapshots

For immutable Maven releases (e.g., `com.acme:orders-sdk:3.2.0`), re-fetching the same JAR just to check if upstream overwrote it is usually wasteful. Meanwhile, Maven metadata indicates whether a **new version 3.3.0** has appeared.

A configuration pattern typically suitable for **Maven Central or immutable release upstreams**:

```text
Maximum Component Age = -1
Maximum Metadata Age  = 1440
Not Found Cache TTL   = 1440 (if appropriate)
```

This does **not** mean new releases only appear every 24 hours: TTL governs the validity of *already-cached* data; if a path has never been cached and is not negatively cached, a request can still fetch it fresh.

For **Maven snapshots** on a frequently updated internal upstream, metadata age can be shorter—such as 5–15 minutes, or `0` in fast, high-capacity environments. Snapshots use `maven-metadata.xml` to map the logical version `1.0-SNAPSHOT` to a timestamp/build number. If metadata is stale, clients may keep using an older build even though a newer one was published.

However, separate **the two cache layers**:

- **Nexus proxy** decides upstream revalidation based on cache age.
- **Maven client** has its own update policy / local repository cache; `mvn -U` forces checking snapshots and missing releases on the Maven side, but does not force Nexus to ignore proxy TTLs.
- **Gradle client** caches changing modules; Gradle typically caches changing dependencies for up to 24 hours by default; `--refresh-dependencies` requests re-checking, but does not force the upstream to bypass Nexus policies.

Examples for verification after tuning Nexus:

```bash
# Maven: force recheck of snapshots/metadata on the client side.
mvn -U -B dependency:resolve

# Gradle: request refresh of dependency metadata on the client side.
./gradlew --refresh-dependencies dependencies \
  --configuration runtimeClasspath
```

Do not use these commands to fix wrong URLs, missing read permissions, a Blocked proxy repo, or an unexpired Nexus negative cache. If you manage client builds, avoid forcing every pipeline to run `-U` or `--refresh-dependencies` unconditionally; doing so degrades performance and increases request load.

Sources: [Gradle Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html), [Maven Settings Reference](https://maven.apache.org/settings.html).

### 7.2. npm: Package Metadata and Tarballs

In npm, distinguish between:

- A package's metadata, containing its version list and `dist-tags` such as `latest`.
- The tarball content of a specific version, cached as a component.

For example, `@acme/ui-kit@2.3.0` is already in the tarball cache, and upstream publishes `2.4.0` and moves `latest` to `2.4.0`. If metadata age is still valid, a client running `npm view @acme/ui-kit version` via Nexus may not yet see `2.4.0`. Lowering **metadata age** helps surface new version info faster; reducing component age across all tarballs is a separate change and usually unnecessary if versions are immutable.

To test the read path through the proxy/group repository:

```bash
npm view @acme/ui-kit version \
  --registry=https://nexus.example.com/repository/npm-group/

npm view @acme/ui-kit dist-tags \
  --registry=https://nexus.example.com/repository/npm-group/
```

These commands are illustrative: `@acme/ui-kit` may not exist; real endpoints, permissions, and packages are required. The npm client also has its own cache, so when results do not update, distinguish client/CDN caches, Nexus metadata cache, and upstream.

**Do not change the remote URL of a long-running npm proxy repository just to “reset cache.”** Sonatype warns that changing the remote URL after creation can cause hard-to-diagnose 404s; if you truly must switch upstreams, plan to create a new proxy and update groups/clients through proper change control.

### 7.3. Docker: Mutable Tags, Immutable Digests

With Docker, a **tag** (e.g., `myteam/api:latest`) can move to a new manifest, whereas a **digest** identifies specific content. If a project uses mutable tags and must see new images quickly, choose suitable expiration values for Docker proxy manifest/metadata requests.

```text
Upstream Docker Registry
    app:latest   -> sha256:AAA (09:00)
    app:latest   -> sha256:BBB (10:00)

Nexus Docker proxy
    tag/manifest cache may still return AAA
    until a request triggers revalidation.
```

If metadata age is set too low, Nexus may send excessive GET requests to Docker Hub and hit **HTTP 429 rate limits**, especially when many CI runners pull images simultaneously. Sonatype provides guidance on using a metadata age around `1440` and component age `-1` when reducing Docker Hub requests is necessary; this configuration fits scenarios that **prioritize traffic reduction** and rely on infrequently changing images/tags, not when every mutable tag must update immediately.

For production environments, prefer **pinning images by digest** to avoid deploying the wrong build when a tag changes. Tag freshness and digest pickup should be tested on the actual Docker proxy and client you use.

**Do not treat Docker like a normal Maven URL:** the Docker client talks to the Registry `/v2/` API over a Nexus-supported hostname/port or path routing, not by arbitrarily appending image names to a Raw/Maven URL.

Sources: [DockerHub and Quay.io returning 429 due to rate limits](https://support.sonatype.com/hc/en-us/articles/32093607704723-DockerHub-and-Quay-io-returning-429-due-to-rate-limits), [Handling request rate limiting from Docker Hub](https://support.sonatype.com/hc/en-us/articles/33993902899731-Handling-request-rate-limiting-from-Docker-Hub).

## 8. Configuring and Inspecting Cache in the Nexus UI

### 8.1. Changing TTLs in a Proxy Repository

General procedure in Nexus Repository 3:

1. Open the administration area **Settings / Repositories** or **Administration → Repositories**, depending on Classic UI / Nexus One UI and version.
2. Open the **proxy repository** that actually connects to the upstream in question, e.g., `maven-central`. Do not edit the `maven-public` group expecting member proxy TTLs to change automatically.
3. Inspect the **Storage / Cache** section (section name varies by UI). Locate **Maximum component age**, **Maximum metadata age**, **Not found cache enabled**, and **Not found cache TTL**.
4. Record the prior values, remote URL, repository format, **Online** state, **Blocked / Auto Blocking** status if any, and list of groups containing the repository.
5. Select appropriate values, save, and verify the active configuration reflects the change.
6. Measure client and upstream behavior afterward; do not rely solely on a UI screenshot.

**Choosing where to make changes:**

- If only Maven Central is missing a new version: edit the corresponding **Maven proxy**.
- If only an npm upstream has stale metadata: edit the corresponding **npm proxy**.
- If multiple proxies fail connections simultaneously: beyond TTLs, check **instance-wide HTTP outbound proxy**, DNS, TLS, authentication, and upstream health.
- If errors only occur through a **group repository**, check group member order, permissions, aggregated metadata, and member caches; do not assume a single proxy is at fault.

### 8.2. Invalidate Cache: Expires Freshness, Does Not Delete Artifacts

Nexus provides an **Invalidate Cache** action for repositories. According to Sonatype, this action:

- **Expires** the cache age values for components and metadata so eligible subsequent requests **recheck the remote**.
- Clears stored **not-found cache entries** for the targeted repository.
- **Does not delete downloaded binary components**, and does not cause Nexus to immediately re-download every file upon clicking the button.
- On a **group repository**, affects relevant members and the group's aggregated metadata cache; hence its blast radius is broader than invalidating a single proxy.

```mermaid
flowchart TD
    A["New version not yet visible via Nexus"] --> B{"Does upstream actually have the version?"}
    B -->|"No / unverified"| U["Verify upstream, URL, and permissions"]
    B -->|"Yes"| C{"Was there a prior 404 for this version/path?"}
    C -->|"Yes"| N["Check negative cache TTL;<br/>invalidate specific proxy if needed"]
    C -->|"No / unknown"| M["Check metadata age,<br/>component age, and proxy status"]
    N --> E["Retry via Nexus"]
    M --> E
    E --> F{"Result updated?"}
    F -->|"Yes"| OK["Check client cache and document"]
    F -->|"No"| G["Check group, network,<br/>auth, blocked state, client cache"]
```

**Operational trade-off:** Invalidate Cache forces subsequent accesses to recheck the upstream, causing spikes in requests and latency. With Docker Hub or rate-limited public registries, avoid invalidating large groups or multiple proxies simultaneously over a single package. Prefer targeting **only the affected proxy**, outside peak build hours if the impact is significant.

### 8.3. When Should You Not Invalidate Cache?

| Scenario | Is Invalidate Appropriate? | Why |
|---|---|---|
| Upstream just published a new version, proxy still holds old metadata | **May be appropriate** after verifying upstream | Expires cache age for the next request |
| Request for new version gets 404 due to negative cache | **May be appropriate** | Clears stored not-found record |
| Old JAR artifacts need to be removed to reclaim blob store space | **No** | Requires cleanup policy/tasks and compaction per procedure |
| CI uses wrong credentials and gets 401/403 | **No** | TTLs do not grant permissions |
| Upstream host unreachable, proxy auto-blocked | **Does not solve root cause** | Must fix connectivity, TLS, or remote health |
| Docker Hub returning 429 due to rate limits | **Usually no** | Can increase requests and prolong the outage |
| Client reads from local Maven cache without querying Nexus | **Insufficient** | Must check client cache/update policy |

Sources: [Repository Actions](https://help.sonatype.com/en/repository-actions.html), [How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting).

## 9. A Hands-On Lab Measuring TTL Impact

### 9.1. Lab Prerequisites

Test on a **test proxy repository**; never modify a production proxy serving the whole enterprise arbitrarily. You need:

- Nexus Repository 3 and a proxy repository pointing to an upstream where you are allowed to publish new versions, such as an internal hosted Maven repo or test registry.
- Permissions to view/edit proxy cache settings and view necessary logs/metrics.
- A component with controllable versions, e.g., `vn.example.lab:cache-demo:1.0.0` and a new version `1.1.0`.
- A test host with `curl`; Maven or Gradle if you want to verify resolution.
- A **baseline** capturing TTL values, request times, upstream request counts (if telemetry is available), and HTTP status codes prior to changes.

**Do not use Maven Central or Docker Hub as an upstream to practice publishing new versions.** Public systems have their own policies and are not under your administrative control. On production, only measure authorized artifacts and avoid sending unbounded load requests.

### 9.2. Experiment Design

Assume **`cache-demo:1.0.0`** is already in the proxy cache and you control a private upstream:

| Phase | Component Age | Metadata Age | Not Found TTL | Expected Action |
|---|---|---|---|---|
| A: baseline | `-1` | `1440` | `1440` | Download old component, observe cache hit and version list |
| B: new version | `-1` | `1440` | `1440` | Publish `1.1.0` to upstream, observe client before TTL expires |
| C: metadata refresh | `-1` | `0` | `1440` | Re-check version list per request; record upstream request count |
| D: negative cache | `-1` | `0` | `1440` | Request a nonexistent version, then publish it and observe 404 |
| E: invalidate | Keep unchanged | Keep unchanged | Keep unchanged | Invalidate the specific proxy, retry the old 404 request and metadata |
| F: restore | Original values | Original values | Original values | Restore baseline settings and save results |

**Note on Test C:** metadata age `0` does not guarantee every metadata asset refreshes immediately in every format, due to the component age interaction described earlier. Run the relevant request and refine your hypothesis using observed data. Do not treat this table as an exact HTTP request-count forecast.

### 9.3. Directly Observing a Maven Metadata URL

Assume the proxy's remote is configured and Nexus allows reading the URL:

```text
https://nexus.example.com/repository/maven-lab-proxy/vn/example/lab/cache-demo/maven-metadata.xml
```

Create test variables in Bash:

```bash
export NEXUS_BASE='https://nexus.example.com'
export REPO_NAME='maven-lab-proxy'
export METADATA_PATH='vn/example/lab/cache-demo/maven-metadata.xml'

METADATA_URL="${NEXUS_BASE%/}/repository/${REPO_NAME}/${METADATA_PATH}"

# For anonymous read, omit --user.
# For a private repository, NEXUS_USER and NEXUS_TOKEN must be supplied from a secret store.
curl --fail --silent --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --output /tmp/maven-metadata-from-nexus.xml \
  --write-out 'http=%{http_code} total_time=%{time_total}s\n' \
  "$METADATA_URL"
```

Open the downloaded XML file and inspect the available version list:

```xml
<!-- Illustrative snippet inside maven-metadata.xml, not a complete file -->
<versioning>
  <versions>
    <version>1.0.0</version>
    <version>1.1.0</version>
  </versions>
</versioning>
```

**How to interpret results:**

1. The first GET may cause Nexus to fetch from upstream and return metadata.
2. A second GET within the TTL may use the cache; **a shorter response time alone does not prove a cache hit**, because network, JVM, CDN, or upstream latency vary.
3. After upstream publishes a new version, retry and record the time/state when the version appears.
4. After Invalidate Cache, retry the same URL and compare the XML; if still stale, check other caches or upstream causes.
5. To prove Nexus contacted the upstream, inspect **outbound request logs/metrics** or logs on the upstream you control (ensuring no credentials are saved in reports). Do not rely only on the client HTTP status code.

Do not run the command above against a nonexistent metadata path, as it will create a negative cache entry and skew the experiment. Ensure the upstream and target artifact exist appropriately before testing.

### 9.4. Experimenting with Negative Cache

1. Pick coordinates that truly do not exist on upstream, e.g., `cache-demo:1.2.0`.
2. Send a request from a client through Nexus and confirm upstream returned 404 (if logs are available).
3. Publish `1.2.0` to the upstream **without changing the repository URL**.
4. Resend the exact same request and record the HTTP status: if still 404, verify Not Found Cache TTL and metadata cache.
5. Click **Invalidate Cache** on the test proxy and repeat the request. If Nexus retrieves the new content, record the transition.
6. Restore original TTLs and clean up test artifacts using supported cleanup mechanisms—do not delete blob files directly.

Avoid deliberately generating 404s across large sets of real packages during peak hours, as such testing can increase request traffic and add noise to measurements.

## 10. Choosing TTLs Based on Business Goals and Load

There is no single set of values right for every proxy. Determine your **freshness SLO** (how soon new versions must appear), **upstream immutability**, **network latency**, and **query limits**.

| Scenario | Component Age | Metadata Age | Negative TTL | Rationale |
|---|---:|---:|---:|---|
| Immutable Maven releases over the Internet | `-1` | `1440` | `1440` | Optimizes traffic; accepts up to metadata delay for new versions |
| Internal Maven releases, new builds several times/hour | `-1` | `5`–`15` or `0` | `5`–`15` depending on frequency | Version content does not change, metadata needs fast updates |
| Proxy to frequently updated internal snapshots | Try `5`–`60` | Try `5`–`15` | Try `5`–`15` | Must test timestamped metadata and client cache in practice |
| Immutable npm packages with updating dist-tags | `-1` or long TTL | Try `15`–`60` | Match publish cadence | Tarballs never change, but version/tag info can change |
| Docker Hub with many CI runners | `-1` for immutable cached content | ~`1440` per rate-limit guidance | Consider `1440` | Reduces requests; prefer pinning image digests |
| Lab needing instant visibility of new versions | `0` if redeployed, or `-1` if immutable | `0` | Short TTL or invalidate | Increases traffic; do not copy blindly into production |

Values in this table are **starting examples**, not universal defaults or mandatory Sonatype configurations. In particular, mutable Docker tags, npm metadata, and NuGet query caches may have additional format-specific cache categories/TTLs. Consult documentation and logs for your running release and test with realistic workloads before applying.

### Freshness vs. Cost Trade-Off

Suppose 100 runners request the same metadata every minute:

```text
If every request must revalidate (TTL = 0):
  Can generate many upstream requests/round-trips.

If metadata age = 60 minutes:
  Nexus can serve many requests from valid cache.

If upstream enforces strict rate limits:
  Too short a TTL raises the risk of HTTP 429.

If projects need instant internal releases:
  Too long a TTL delays visibility of new versions.
```

Actual request counts also depend on revalidation capabilities, concurrent request coalescing, per-URL/format caching, clients, and remotes. This is a **qualitative** example, not a literal formula saying “100 runners = exactly 100 upstream requests.”

### A Short Decision Flow

```mermaid
flowchart TD
    A["Choose proxy cache policy"] --> B{"Can existing components<br/>be overwritten?"}
    B -->|"No"| C["Component age = -1"]
    B -->|"Yes"| D["Positive component age<br/>or 0 if continuous checks needed"]
    C --> E{"How soon must new versions<br/>be visible?"}
    D --> E
    E -->|"Immediately / minutes"| F["Short metadata age or 0<br/>and measure requests"]
    E -->|"1-day delay acceptable"| G["Metadata age around 1440"]
    F --> H{"Risk of 404 negative cache?"}
    G --> H
    H -->|"Yes"| I["Set Not Found TTL to publish cadence<br/>or invalidate specific proxy when needed"]
    H -->|"Low"| J["Keep negative cache to protect upstream"]
    I --> K["Measure workload, logs, rate limits;<br/>roll back if harmful"]
    J --> K
```

If you lack data about an upstream, **keep defaults and measure behavior first** before tuning TTLs. Adjusting caches reactively after an isolated incident without observation can significantly increase operational cost.

## 11. Symptom-Based Troubleshooting Checklist

| Symptom | Hypothesis to Check | Appropriate Action |
|---|---|---|
| New version missing from Maven metadata | Metadata age still valid, group metadata, or not yet published upstream | Verify upstream, metadata cache, group; invalidate specific proxy if needed |
| Old component served even though upstream overwrote same version | Component age `-1` or long TTL | Verify immutability policy; if redeploy is allowed, adjust TTL under change control |
| Continues returning 404 after artifact is published | Negative cache TTL or wrong URL/permissions | Verify path and real upstream; invalidate specific proxy once verified |
| Maven build uses old snapshot | Maven local cache, proxy metadata, group, snapshot metadata | Try `mvn -U`, inspect Nexus Browse and proxy cache |
| Gradle does not see new snapshot | Gradle changing-dependency cache + proxy metadata | `--refresh-dependencies` to test client; check metadata in Nexus |
| npm `latest` has not changed | npm packument/dist-tag metadata still cached | Check npm proxy metadata age, registry URL, and client cache |
| Docker `latest` stays old | Tag/manifest caching in Docker proxy or client | Check digest, metadata/component age; pin using digest |
| Docker Hub returns `429 Too Many Requests` | Metadata age too short, excessive revalidation, unauthenticated upstream | Increase TTL reasonably, use upstream credentials, inspect request rate |
| Proxy `Blocked` or auto-blocked | Remote unreachable or health check failed | Fix network/TLS/remote; cached data may still be served |
| GET returns 401/403 | Wrong credentials/privileges | Fix authentication/authorization, do not change TTLs |
| Blob store usage did not drop after invalidate | Invalidate does not delete content | Use cleanup/compaction per storage runbook |
| Error only happens through a group | Member order, group metadata, member upstream | Check each proxy member, hosted repo, and group cache |
| TTL expired yet metadata still stale | Client did not query Nexus, remote returned stale data, format rule, or another cache | Measure requests to Nexus/upstream, check CDNs and format policies |

### Layered Investigation Process to Avoid Misdiagnosis

1. **Client:** Which URL is actually called? Is a local cache or lockfile pinning the version? Which **version/digest** is Maven/Gradle/npm/Docker requesting?
2. **Group:** Does it contain the right proxy? Is a hosted repo ordered ahead of the proxy? Could group metadata be unrefreshed?
3. **Proxy:** Check component age, metadata age, negative cache, online/blocked status, remote URL, and read permissions.
4. **Upstream:** Does the package/version exist, is metadata updated, is it returning `404`/`429`/`5xx`, or does it require credentials?
5. **Network:** Check DNS, TLS, corporate HTTP proxy, timeouts, and whether CDN/reverse-proxy layers have their own caches.
6. **Evidence:** Compare results across client, Nexus proxy, and upstream (if permitted), correlating request timestamps and outbound request logs before deciding to invalidate.

Seeing a “stale package” **does not automatically prove** Maximum metadata age must be reduced. The cause could be a version locked in a lockfile, the remote publishing to the wrong registry, the Maven client not updating metadata, or a Docker tag intentionally pointing to the same digest.

## 12. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| “Component age = -1 stops downloading new versions.” | It mainly skips checking whether **already-cached components** were redeployed; metadata can still update and uncached versions still download. |
| “Metadata age = 0 guarantees every metadata updates every time.” | Nexus has format-specific metadata rules and interacts with component age; verify against the exact URL. |
| “TTL expiration deletes files from the blob store.” | TTL only governs revalidation eligibility, not cleanup. |
| “Invalidate Cache deletes all JARs/images, risking data loss.” | Invalidate only expires cache age and clears not-found cache; it does not delete stored binaries. |
| “Invalidating a group only affects the group screen.” | It can refresh member proxy caches and group metadata; its blast radius is broad. |
| “404 after publishing means Nexus lacks read permissions.” | It may be negative cache, wrong URL, or stale metadata; check HTTP codes and permissions separately. |
| “To see a new build, just run `mvn -U`.” | `-U` affects the Maven client; Nexus proxy and upstream still follow their own cache policies. |
| “Shorter cache is always better.” | Short TTLs can increase latency, bandwidth usage, and upstream throttling/429 errors. |
| “Docker tag and image digest are the same thing.” | A tag can be reassigned to different manifests; a digest identifies specific content. |
| “Changing a TTL on a group changes TTLs on member proxies.” | Cache age fields belong to each individual proxy repository, not as a group-level override. |

## 13. Reinforcement Exercises

### Scenario A — Immutable Maven Releases

A Maven proxy to a public repository serves 500 CI jobs/day. Releases are never redeployed, while upstream publishes new versions several times a day. You want to minimize rechecks of old JARs while still updating metadata at least daily.

**Suggested approach:** Consider component age = `-1`, metadata age = `1440`; keep a reasonable negative cache. Verify the version list and compare request counts before and after.

### Scenario B — Internal Snapshots Must Appear Within 5 Minutes

An internal upstream hosted Maven repo frequently publishes snapshots. The internal Nexus proxy currently has metadata age = `1440`, and downstream CI wants new snapshots within 5 minutes.

**Suggested approach:** Check Nexus metadata cache, Maven/Gradle client update policies, and negative cache. Test metadata age = `5` or lower depending on performance; verify results for the specific format and tasks.

### Scenario C — Request Triggered 404 Before Publishing

At 09:00 a proxy cached a 404 for version `2.0.0` with Not Found TTL = `1440`. At 09:05 upstream published this version; at 09:10 CI still gets 404.

**Suggested approach:** Likely **negative cache**. Verify upstream actually has the version and endpoint is correct, then invalidate the specific proxy or wait out the TTL; do not wipe the entire blob store.

### Scenario D — Docker Hub Starts Returning 429

A team runs hundreds of Docker builds daily; the Docker proxy metadata age is set to `0` and operations repeatedly invalidates the group because image tags update slowly.

**Suggested approach:** Reduce excessive revalidation; raise metadata TTL appropriately, configure valid upstream credentials, pin images by digest, and only invalidate purposefully. Measure outbound request rates/errors instead of lowering TTLs further.

### Scenario E — Cache Expired, Yet Files Did Not Disappear

An administrator changed component age from 1440 to 5 minutes, and an hour later blob store disk usage has not dropped.

**Suggested approach:** Working as designed; component age is not a deletion/compaction policy. To reclaim space, use cleanup policies and appropriate storage tasks.

### Scenario F — Snapshot Is Correct on Proxy, Wrong on Client

Nexus Browse and HTTP GET show the new metadata, yet the Gradle consumer still builds with an older snapshot.

**Suggested approach:** Inspect Gradle's changing-dependency cache, dependency locking, and resolution configuration; use `--refresh-dependencies` for testing rather than rushing to change Nexus TTLs.

## 14. Practical Application Checklist

### Before Making Changes

- [ ] Identify the exact **proxy** repository and the groups using it.
- [ ] Record the remote URL, repository format, Blocked/Online status, and current cache configuration.
- [ ] Verify upstream genuinely has the component/version/metadata; do not infer from old client output.
- [ ] Define the freshness target: new metadata within 5 minutes, 1 hour, or 24 hours.
- [ ] Confirm upstream immutability/redeploy policy and rate-limit sensitivity.
- [ ] Check client-side caches and the risk of 404 negative cache entries.

### During Changes

- [ ] Adjust one TTL intentionally at a time, recording before/after values.
- [ ] Avoid setting `0` or disabling negative cache system-wide over a minor incident.
- [ ] If invalidation is needed, target the **exact proxy** and weigh group impact.
- [ ] Monitor HTTP status codes, latency, outbound requests, 429 errors, and build failures.

### After Changes

- [ ] Test metadata resolution and artifact downloads through the Nexus proxy/group.
- [ ] Verify existing components remain readable and new components are retrieved properly from remote.
- [ ] Verify end-to-end behavior on the relevant Maven/Gradle/npm/Docker client.
- [ ] Compare upstream request counts, response times, and rate-limit behavior before/after.
- [ ] Roll back settings if latency or upstream load rises unacceptably.
- [ ] Save measurements and TTL decisions in the operations runbook.

### Key Takeaways

**Maximum Component Age** controls when to recheck **already-cached content**; **Maximum Metadata Age** controls when to refresh **package/version listings**; **Negative Cache TTL** defines how long to keep **not-found** results. In Nexus Repository, cache-age expiration and **Invalidate Cache** are not artifact deletion mechanisms. Choose TTLs based on immutability, freshness needs, CI scale, and upstream quotas; investigate sequentially client → group → proxy → upstream before intervening.

### References

1. [Sonatype – Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html): Maximum component age, Maximum metadata age, Negative Cache, and HTTP settings.
2. [Sonatype Support – How should I configure Proxy Repository Cache setting?](https://support.sonatype.com/hc/en-us/articles/115010182627-How-should-I-configure-Proxy-Repository-Cache-setting): TTL semantics, `-1`/`0` values, and examples by immutability.
3. [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): proxy caching mechanics and hosted/group roles.
4. [Sonatype – Repository Actions](https://help.sonatype.com/en/repository-actions.html): Invalidate Cache, group members, and impact on binary cache.
5. [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html): repository management and member order.
6. [Sonatype Support – Handling request rate limiting from Docker Hub](https://support.sonatype.com/hc/en-us/articles/33993902899731-Handling-request-rate-limiting-from-Docker-Hub): TTL considerations when Docker upstreams return 429.
7. [Gradle – Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): client caching and changing dependencies.
8. [Apache Maven – Settings Reference](https://maven.apache.org/settings.html): update policies and Maven client configuration.
