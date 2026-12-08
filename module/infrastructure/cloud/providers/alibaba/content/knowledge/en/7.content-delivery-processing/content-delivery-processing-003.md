# Purge, Prefetch, and Handling Changed Content on Alibaba Cloud CDN

> **Chapter:** Content Delivery and Processing
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Context:** Building and operating applications on Alibaba Cloud across accounts, permissions, VPC, ECS, OSS, databases, containers, serverless, and event integration; practicing secure, scalable, observable, and cost-controlled infrastructure.

An online store keeps product images in Object Storage Service (OSS) and delivers them via Alibaba Cloud CDN. The content team replaces `products/sku-001.jpg`, yet customers still see the old image. During another software launch, initial users download the installer slowly because the CDN has no copy near them yet. These two situations require different actions: **purge (refresh/invalidate cache)** when content at the same URL has changed, and **prefetch (warm up cache)** when proactively preloading content expected to receive traffic.

You should not purge the entire site after every deploy, nor prefetch every file after every purge. Understanding **URLs, cache keys, expiration policies, origin behavior, POP tiers, and execution timing** is essential to update accurately without overloading systems or inflating costs.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Describe `HIT`/`MISS`, cache TTL, origin fetch, and Alibaba Cloud CDN's L1/L2 hierarchy.
2. Distinguish **URL purge**, **directory purge**, **regex purge**, **forced purge**, and **URL prefetch**.
3. Decide when **not** to purge, when to purge before prefetching, and when to use hashed filenames.
4. Perform operations in the CDN console and APIs (`RefreshObjectCaches`, `PushObjectCache`, `DescribeRefreshTasks`).
5. Verify that new content actually exists at the origin, CDN POP, and browser; interpret `X-Cache`, `Age`, `ETag`, and `Last-Modified`.
6. Design CI/CD/OSS workflows that manage quotas, RAM permissions, origin traffic costs, retries, and rollbacks.
7. Handle dynamic content updates, deleted files, signed URLs, query parameters, image processing, and stale HTML caches.

## 2. Path of a Request Through the CDN

Alibaba Cloud CDN places **Points of Presence (POPs)** between users and the origin server (**origin**), such as an OSS bucket, ECS, ALB, or another HTTP server. The CDN can use an L1 cache tier close to users and a more centralized L2 tier:

```mermaid
flowchart LR
    Client["Browser / Mobile App"] -->|"HTTPS GET"| L1["CDN L1 POP near user"]
    L1 -->|"MISS / stale"| L2["CDN L2 cache / origin-pull"]
    L2 -->|"MISS / expired"| Origin["Origin: OSS / ECS / ALB"]
    Origin -->|"New file + headers"| L2
    L2 -->|"Content"| L1
    L1 -->|"Response + cache headers"| Client
```

For cache-eligible static resources:

- **HIT:** the relevant cache tier holds a valid copy and can return the response without hitting the origin.
- **MISS:** no valid copy exists matching the cache key or policy; the CDN fetches from the next tier or origin.
- **Stale/expired:** the copy has expired and may need re-fetching or conditional validation with the origin.
- **Origin fetch:** the CDN actively requests the resource from OSS/ECS/ALB to populate or refresh its copy.
- **Browser cache:** the cache on the user's device, **separate** from the CDN cache. Purging the CDN does not clear caches stored in browsers, service workers, corporate proxies, or mobile apps.

An HTML page or image request can traverse multiple caches. Thus, "I purged it, yet I still see the old image" does not prove the CDN task failed. The origin may still be old, the URL may differ, the request may bypass the CDN, or the browser may still be serving its local copy.

### 2.1. Cache Keys Matter More Than Displayed URLs

A **cache key** is the internal identifier the CDN uses to distinguish copies. It is typically built from hostname, path, and configured request components, but can be altered by **URL rewrites, parameter filtering, query-string processing, or custom cache-key rules**.

For example:

```text
https://cdn.example.com/images/banner.jpg
https://cdn.example.com/images/banner.jpg?v=2
https://cdn.example.com/images/banner.jpg?size=small
```

These three URLs **do not necessarily** produce three distinct cache keys. If a rule ignores query strings, `?v=2` will not force the CDN to fetch a new version. Conversely, if query strings remain in the key, variants become independent cache objects.

In particular, with OSS image processing (`x-oss-process=image/...`), ignoring image-processing parameters can cause different dimensions to share one cached object. When purging or prefetching, use the URL **matching the cache key after rewrite/filtering/URL signing**, not an arbitrary link copied from a browser.

## 3. Distinguishing Purge, Prefetch, and TTL

| Mechanism | Action at CDN | When Is the Origin Called? | Best Fit |
|---|---|---|---|
| **Natural TTL expiration** | Cache expires automatically per policy | On next request after expiry, depending on revalidation | Non-urgent file updates |
| **URL purge** | Invalidates/removes cache for specific object | **On the next access** after purge completes | Updating a file under the same name |
| **Directory purge** | Marks cache under prefix as expired (soft by default) | On next access; may revalidate | Replacing many files inside one directory |
| **Regex purge** | Marks objects matching expression as expired (soft by default) | On next access | Targeting multiple paths sharing a pattern |
| **Forced purge** | Deletes cache within supported scope without keeping old copy for 304 checks | Next access must fetch from origin | Critical updates, removing violating content |
| **URL prefetch** | CDN **proactively pulls file** from origin into cache tiers | **Immediately when task executes** | Large downloads, traffic-concentrated events |

**Purge is not prefetch.** After a purge, most content is re-fetched from the origin only when a user requests it; after a prefetch, the CDN can preload content into appropriate cache tiers ahead of user arrivals. However, Alibaba Cloud CDN prioritizes prefetching into **L2 origin-pull nodes** by default: it does not guarantee every L1 POP across the network will return `HIT` on the very first request.

**Prefetch does not replace purging an old cache** when releasing a file under the same name. If an old copy is still valid, purge by cache key first, confirm completion, and only then prefetch hot files that need warming.

## 4. Decision Table: What to Do After Content Changes?

| Scenario | Recommended Strategy | Why |
|---|---|---|
| Adding a new file at a brand-new URL | **No purge needed**; prefetch if heavy traffic is imminent | No old cache to clear |
| Deploying `app.a1b2c3.js`, `app.d4e5f6.css` (hashed names) | Prefer **no purge**; warm a few large files if needed | URL changes with content |
| Overwriting `/images/banner.jpg` at the same path | **URL purge** after new origin is ready; prefetch as needed | Old cached copy could still be served |
| Changing hundreds of images under `/campaign/2026/` | Consider **directory purge**, or exact URL list | Large update scope; assess origin load |
| Releasing large installer `/download/release-2.zip` | **Prefetch URL** after upload and origin `200` verification | Reduces origin pressure at download launch |
| HTML `/index.html` updates reference to new hashed JS | **Purge HTML only** or use short TTL for HTML; long TTL for hashed assets | Prevents clients from loading stale HTML manifest |
| API with frequently changing personal info | **Do not public-cache** unless explicitly designed; use `no-store`/proper rules | Purging is insufficient to prevent dynamic data leaks |
| Deleting violating file that must no longer be served | Delete/block at origin, run **URL purge/forced purge**, and apply blocking controls | Purging while origin still serves the file causes CDN to re-fetch it |
| Cache rules changed while content stayed the same | Wait for config propagation; purge only if stale cached headers/content must change | Purging does not make config changes propagate faster |
| Old content has very short TTL and can wait | Let TTL expire without submitting a task | Avoids extra origin fetches and saves quota |

**Key rule:** Content-hashed URLs are the best way to avoid mass invalidation. Avoid publishing a new file while letting clients reference the old URL: "upload succeeded" does not by itself deliver a consistent release.

## 5. Cache-Control and Choosing a Versioning Strategy

### 5.1. Configuring TTL by Content Type

Illustrative HTTP headers:

```http
# Hashed asset files whose bytes never change under the published URL
Cache-Control: public, max-age=31536000, immutable

# HTML entrypoint or manifest changing per release
Cache-Control: public, max-age=60

# Response containing private info, unsuitable for public CDN cache
Cache-Control: private, no-store
```

These are HTTP caching patterns; **actual caching duration on Alibaba Cloud CDN also depends on cache TTL rules, rule priority, response headers, and domain settings**. Never assume the CDN uses `max-age` verbatim if override rules exist. `max-age` also affects browsers; changing CDN cache does not clear browsers that already received `immutable`.

**Only use `immutable` for files genuinely immutable under their URL.** If you modify `app.a1b2c3.js` today while keeping the same name, browsers that cached it may not revalidate even after a CDN purge.

### 5.2. Releasing with Content-Hashed Filenames

Suppose the previous version was:

```text
/index.html → /static/app.8f7a.js
/static/app.8f7a.js
```

New version:

```text
/index.html → /static/app.4b21.js
/static/app.4b21.js
```

Safe sequence:

1. Build new assets and verify checksums.
2. Upload **new assets first**, without overwriting old assets.
3. Verify the origin returns `200` with accurate bytes and `Content-Type` for the new files.
4. Optionally prefetch hot/large files of the new release (no need to purge new hashed files).
5. Update `index.html` or manifest to reference the new assets.
6. Run a URL purge on the HTML/manifest only if its cache is not yet expired and immediate update is required.
7. Monitor error rates, asset `404`s, CDN cache metrics, and user telemetry.
8. Retain old assets for a reasonable rollback window; deleting them too early breaks users holding cached old HTML.

### 5.3. Can Version Parameters Be Used?

`/banner.jpg?v=2` works **only if** the CDN cache key retains parameter `v` and all cache layers are configured consistently. If the CDN enables **ignore parameters**, rewrites, or special rules, `v=1` and `v=2` may share the same cached copy. Content hashes in filenames are more reliable than query-string versioning in most build pipelines.

## 6. URL Purge, Directory Purge, Regex, and Force

### 6.1. URL Purge: Exact Single or Few Files

For live CDN URLs:

```text
https://cdn.example.com/images/banner.jpg
https://cdn.example.com/static/app.js
```

URL purge invalidates matching cached copies on the CDN; once the task completes, new requests pull fresh data from the origin and re-cache it. Browsers that already hold the old file may still serve from browser cache.

**Choose URL purge** when you know the exact list of modified files, minimizing origin fetches and avoiding accidental sweeps of other directories.

### 6.2. Directory Purge: Multiple Files Under a Prefix

Example:

```text
https://cdn.example.com/campaign/2026/
```

When choosing **Directory**, the URL must end with `/`. The task covers files and subdirectories beneath that prefix. The Console uses **soft purge** for directories: the edge marks old copies as expired and may then send `If-Modified-Since` or `If-None-Match` conditional requests to the origin.

If the origin returns `304 Not Modified` when a file changed without updating its metadata/ETag accurately, the CDN may retain the old copy. When guaranteed byte replacement is required, consider a narrowly scoped **forced purge** and fix origin metadata/ETag generation.

### 6.3. Regex Purge: Use Supported Patterns Only

Regex purge supports only a subset of syntax, such as `[0-9]`, `[a-z]`, `[^/]*`, `.*`, per CDN documentation. Do not assume full PCRE support. Because this operation has broad scope and low quotas, verify matching URLs carefully beforehand.

### 6.4. Force Purge vs. Soft Purge

The `RefreshObjectCaches` API provides `Force=true` for **directory**, **regex**, and **IgnoreParams**. When enabled, POPs delete cached copies instead of marking them expired for revalidation. With `ObjectType=File` (URL purge), the API already deletes the resource directly, so `Force` adds no extra effect there.

| Option | ETag/Last-Modified Handling on Next Request | Risk |
|---|---|---|
| **Soft purge** | May send conditional fetch; origin can return `304` | If origin metadata is wrong, content may remain stale |
| **Force purge** | Forces re-fetch of content since cache is deleted | Sudden origin load spike; many MISS requests |
| **TTL expiration only** | Cache refreshes automatically per rules | No guarantee of immediate content change |

Note: **Force is not an available button in every console form mode**; documentation directs using the API/SDK when forced deletion is needed. Tasks execute **asynchronously**—receiving HTTP 200 from the API does not mean changes have propagated everywhere instantly.

## 7. Prefetch: Selective Cache Warming

**Prefetch** is a mechanism where the CDN **pulls** content from the origin into cache; the application/OSS does not push bytes directly to POPs.

Example selected URLs:

```text
https://cdn.example.com/download/client-2.4.0.zip
https://cdn.example.com/videos/launch-hero.mp4
https://cdn.example.com/campaign/landing-cover.webp
```

Specify **the full file URL on the accelerated domain** configured in the CDN. Never enter a direct OSS bucket URL or a directory like `/campaign/`.

Before running:

1. The origin must hold the new version, returning **HTTP 200** and exact bytes.
2. Check redirects: prefetch may fail on certain redirect codes or non-redirect-following configs; use the final URL directly returning `200`.
3. If using a private OSS bucket, verify origin access authorization so the CDN can fetch the file. **Never put an OSS presigned URL/temporary token into `ObjectPath`.**
4. Confirm URL signing/cache keys and query parameters match CDN config.
5. Select only files expected to receive heavy post-release traffic or large files likely to cause load spikes.
6. Limit batch sizes and monitor origin bandwidth, requests, latency, and `5xx`.

**You cannot prefetch an entire directory**: Alibaba Cloud CDN supports prefetching **specific file URLs** only. To warm many files, generate a URL manifest from build artifacts or object lists and submit bounded batches.

### 7.1. Prefetch Does Not Guarantee HIT at Every L1

The CDN uses tiered caching; prefetch primarily warms the **L2/origin-pull cache** by default. First-time users at an L1 POP without a copy may still see an L1 `MISS`, though the file is fetched faster from L2 and avoids hitting OSS/ECS.

Evaluate prefetch using **task status, origin bandwidth, user latency, and cache hit ratio over time**, rather than a single `curl -I` from one machine.

## 8. Lab 1 — Purging an Updated Product Image

### 8.1. Environment

You need an Alibaba Cloud account authorized for lab use, a domain configured on Alibaba Cloud CDN with an active CNAME, and a readable origin (OSS or ECS). Use a URL you control, such as:

```text
https://cdn.example.com/lab/product/banner.jpg
```

`cdn.example.com` is an example only and must be replaced with your actual lab accelerated domain. Use non-sensitive files and control costs; never purge production URLs without approval.

### 8.2. Step 1 — Verify the Old Version at Origin and CDN

1. Upload image version A to the origin and verify the object path and `Content-Type`.
2. Request it via the CDN domain so a POP caches it if needed.
3. Record `ETag`/`Last-Modified`/`Age`/`X-Cache` (if present), body checksum, or visual marker.
4. Confirm the domain actually CNAMEs to the CDN; hitting the origin directly does not test the CDN cache.
5. Create image version B clearly distinct from A and update **the exact same object path** at the origin.
6. Verify the origin now returns version B—do not rely solely on an OSS console upload-success message.

Before purging, confirm the origin returns the new version. If the origin still serves A, purging simply causes the CDN to re-fetch A.

### 8.3. Step 2 — Submit a URL Purge via Console

1. Open **Alibaba Cloud CDN console → Purge and Prefetch**.
2. Choose **Purge** and **URL**.
3. Enter the full accelerated domain URL, e.g., `https://cdn.example.com/lab/product/banner.jpg`.
4. Verify hostname, path, and query/cache key; use percent-encoded URLs for non-ASCII characters.
5. Submit and **record the task ID or record**. Submitted tasks cannot be canceled.
6. Under **Records/Operation Records**, wait for completion; network-wide propagation typically takes **5–6 minutes**, though actual times vary.

**Do not replace `https://cdn.example.com/...` with `https://my-bucket.oss-.../...`**: purging operates on the CDN domain/cache, not inside the OSS bucket.

### 8.4. Step 3 — Verify the Result

```bash
# Sample URL - replace hostname/path with an actual CDN domain you own
curl -I 'https://cdn.example.com/lab/product/banner.jpg'

# Compare bytes against new version (download lab non-sensitive file only)
curl -fsSL 'https://cdn.example.com/lab/product/banner.jpg' \
  -o banner-from-cdn.jpg
sha256sum banner-from-cdn.jpg
```

Observations:

- The body/checksum must match **version B** after purge completes and the request fetches new data.
- `X-Cache: MISS` on the first request after purge is normal; subsequent requests may show HIT at the queried POP.
- `Age` may reset or drop, though by itself it does not prove correct bytes.
- Browsers may retain version A via browser cache. Test with an incognito window or cleared local cache.
- If `X-Cache` is absent, verify CNAME and request path; do not jump to concluding the CDN is off or purge failed.

### 8.5. Step 4 — Test the No-Purge Case

Upload a new image with a hashed filename, such as `banner.91bc2.webp`, then update HTML to reference this URL. Because no cache existed for the new URL, **no URL purge is needed for the new image**. Only refresh cached HTML/manifests if needed.

## 9. Lab 2 — Prefetching a Hot File Before a Campaign

**Scenario:** a product is about to open downloads for a large installer `client-2.4.0.zip` on the CDN. Many concurrent downloads are expected at launch time.

1. Upload the package to the origin at a **new** URL, verifying size and checksum.
2. Verify the CDN can fetch from the origin with `HTTP 200`. If using a private OSS bucket, configure valid origin permissions.
3. Open **CDN console → Purge and Prefetch → Prefetch**.
4. Paste the file URL, not a directory path: `https://cdn.example.com/download/client-2.4.0.zip`.
5. Submit and track **Records**, which can take roughly **5–30 minutes** depending on file size and origin.
6. Observe origin request/bandwidth impact, queue state, and post-launch accesses.
7. Publish the link only after content and permissions are verified ready; a "created" task does not guarantee all L1 POPs are warm.

**Do not purge a brand-new URL that has no prior version.** If updating an existing file at the same name, verify the purge finishes before prefetching that URL. Running them in reverse order can prefetch stale content before the old cache is cleared.

## 10. Automating with APIs and Alibaba Cloud CLI

Four **Alibaba Cloud CDN** APIs:

| API | Function | Output |
|---|---|---|
| `RefreshObjectCaches` | Purge file/directory/regex/IgnoreParams | `RefreshTaskId` |
| `PushObjectCache` | Prefetch file URLs | `PushTaskId` |
| `DescribeRefreshTasks` | Check purge/prefetch status by ID, URL, or filters | `Tasks.CDNTask[].Status` |
| `DescribeRefreshQuota` | Check remaining quota | Helps govern submission volume |

The commands below are **illustrative syntax** for Alibaba Cloud CLI and are not executed here. Replace domains and profiles, and verify CLI/API versions before production use.

### 10.1. Purge a File

```bash
aliyun cdn RefreshObjectCaches \
  --ObjectType File \
  --ObjectPath 'https://cdn.example.com/lab/product/banner.jpg' \
  --profile lab-cdn
```

`ObjectType=File` is the default if omitted, but specifying it explicitly avoids confusion with `Directory`. When accepted, the response resembles:

```json
{
  "RefreshTaskId": "704222901",
  "RequestId": "D61E4801-EAFF-4A63-AAE1-FBF6CE1CFD1C"
}
```

Receiving `RefreshTaskId` **does not mean every POP has updated**; poll status and verify content.

### 10.2. Forced Purge for a Directory

```bash
aliyun cdn RefreshObjectCaches \
  --ObjectType Directory \
  --ObjectPath 'https://cdn.example.com/lab/product/' \
  --Force true \
  --profile lab-cdn
```

`Force=true` helps when you must not preserve old copies via conditional `304` responses. **Never run this on the domain root URL** unless a full-site refresh is genuinely required and origin load/quotas have been assessed.

### 10.3. Prefetch a File URL

```bash
aliyun cdn PushObjectCache \
  --ObjectPath 'https://cdn.example.com/download/client-2.4.0.zip' \
  --profile lab-cdn
```

The response includes `PushTaskId` and `RequestId`. If the URL requires incompatible authentication, the origin returns `403/404`, or an unsupported redirect occurs, the task may fail. Never append secret credentials to query strings just to bypass CDN/OSS auth.

### 10.4. Checking Task Status

```bash
aliyun cdn DescribeRefreshTasks \
  --TaskId '704222901' \
  --profile lab-cdn
```

This operation supports querying by ID or URL. Common statuses include `Refreshing`, `Complete`, `Failed`, and occasionally `Timeout`/`Canceled` per API specs. The API queries **the past three days** by default; store IDs and outcomes in your pipeline/observability system.

When querying many tasks, **do not poll too aggressively**: `DescribeRefreshTasks` typically enforces a rate limit of **5 calls/sec/user**; consider `DescribeRefreshTaskById` for high-volume polling. Automation must implement retry caps, backoff, and timeouts—never loop indefinitely if the origin or CDN is overloaded.

### 10.5. Example RAM Policy Scoped to a CDN Domain

To grant a RAM user/role purge/prefetch and task-status read permissions for `cdn.example.com` under example account `1234567890123456`:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "cdn:RefreshObjectCaches",
        "cdn:PushObjectCache",
        "cdn:DescribeRefreshTasks",
        "cdn:DescribeRefreshQuota"
      ],
      "Resource": "acs:cdn:*:1234567890123456:domain/cdn.example.com"
    }
  ]
}
```

This is a **template that must be checked against the official RAM authorization reference for each API**, especially if a query/quota action requires `Resource: "*"` or a different scope. In production, build custom policies from official API docs and test `ALLOW/DENY` permissions before use; never attach account-wide CDN admin rights if a pipeline serves a single domain.

**Prefer RAM roles + STS temporary credentials** in CI/CD. Never hardcode AccessKeys into scripts, repositories, YAML, or logs. Separate release-pipeline roles from permissions that alter domain configurations unless strictly required.

## 11. Quotas, Task Limits, and Origin Impact

Default quotas published by Alibaba Cloud CDN at the time of writing; **check Quota Center before running**, as limits vary by account and plan:

| Operation Type | Notable Default Limits |
|---|---|
| URL purge | Up to **10,000 URLs/account/day**, **1,000 URLs/request** |
| Directory purge | Up to **100 directories/request**, **100 directories/domain/minute**; check account quota |
| Regex purge | Up to **20 expressions/account/day**, syntax and request limits |
| URL prefetch | Up to **1,000 URLs/account/day**, **100 URLs/request** |
| Prefetch queue | Up to **100,000 queued URLs** per account |
| Purge/prefetch API rate | Typically **50 calls/sec/user**, plus per-minute domain quotas |
| Reference execution time | Purge ~**5–6 minutes**; prefetch ~**5–30 minutes** |

These values are not guaranteed SLAs. If higher quotas are needed, review approval procedures in **Quota Center** and plan well ahead of events.

**Resource and cost impacts:**

- CDN purge/prefetch task submission generally **does not carry a separate operation fee**.
- However, every origin fetch can incur **OSS request/traffic**, ECS/ALB egress, bandwidth, or network charges depending on origin type.
- Prefetching large volumes of files generates **proactive** requests that can overload the origin right before an event.
- Purging entire directories/sites causes subsequent requests to MISS, spiking origin fetches.
- Workflows spanning multiple Regions/POPs and large files must evaluate peak concurrency rather than guessing costs from an arbitrary "fixed POP count".

### 11.1. Rough Origin Load Estimation

Suppose a 100 MiB file URL is pulled 30 times from the origin across origin-pull nodes during a prefetch run. Theoretical body-only traffic is:

```text
100 MiB × 30 = 3000 MiB ≈ 2.93 GiB
```

This is a **mathematical illustration**, not Alibaba Cloud CDN's fixed fetch count. Actual pulls depend on the L1/L2 cache topology, prefetch regions, traffic, node distribution, cache hits, and domain policies. To forecast costs, use real origin telemetry and OSS/ECS/traffic unit rates in the target Region.

## 12. CI/CD Workflow for Releasing Changed Content

A reliable pipeline does not just fire an API call and declare "deploy done". Each boundary must be verified:

```mermaid
flowchart TD
    A["Build + test + version manifest"] --> B["Upload/replace origin"]
    B --> C{"Origin has new bytes\nHTTP 200 + valid checksum?"}
    C -->|"No"| X["Stop, do not purge/prefetch"]
    C -->|"Yes"| D{"URL/cache key changed?"}
    D -->|"Yes"| E["No purge needed for new URLs"]
    D -->|"No"| F{"Old cache unexpired\nand needs early update?"}
    F -->|"Yes"| G["Purge changed URLs/directories"]
    F -->|"No"| H["Wait for TTL or check cache"]
    G --> I["Wait for task completion"]
    E --> J{"Hot files need cache warm?"}
    H --> J
    I --> J
    J -->|"Yes"| K["Selectively prefetch file URLs"]
    J -->|"No"| L["Verify CDN/body/headers"]
    K --> M["Wait for task + measure origin load"]
    M --> L
    L --> N{"New bytes, URL/signature,\napp smoke test pass?"}
    N -->|"Yes"| O["Release links/traffic + monitor"]
    N -->|"No"| P["Isolate origin/CDN/browser,\nrollback per playbook"]
```

### 12.1. Change Manifest as Input

Drive tasks from a build/release-generated change list (never scan every object and purge blindly):

```json
{
  "release": "2026-11-29-r1",
  "acceleratedDomain": "cdn.example.com",
  "updatedSameUrl": [
    "/index.html",
    "/images/banner.jpg"
  ],
  "newImmutableFiles": [
    "/static/app.91bc2.js",
    "/download/client-2.4.0.zip"
  ],
  "prefetchCandidates": [
    "/download/client-2.4.0.zip"
  ]
}
```

The pipeline must:

1. **Validate allowlisted domains, paths, and schemes** before calling APIs. Only purge URLs belonging to owned accelerated domains; never allow arbitrary external input to become purge targets.
2. **Publish to the origin first**; verify checksums and MIME types. On OSS, never expose incomplete multipart uploads publicly.
3. **Classify cache keys:** same URL, new hashed name, ignored query params, hot files.
4. **Purge precisely** the `updatedSameUrl` entries requiring early updates; do not wipe cached old hashed assets if rollback still needs them.
5. **Wait on tasks** by ID; on `Failed`/`Timeout`, investigate and apply bounded retries—never proceed to prefetch unconditionally.
6. **Prefetch selectively** after the origin is healthy and related purges have completed.
7. **Verify bytes/headers** on CDN URLs across regions; record results and total origin fetches.
8. **Release/canary** and monitor response statuses, cache hit ratios, origin bandwidth, latency, and `5xx`.
9. **Rollback:** point manifest/HTML/URLs back to stable versions; purge HTML/manifests if needed. Never rely on recovering deleted copies from cache.

### 12.2. Responsible Retries

When APIs report quota exceeded, queue full, or rate limits, do not hammer in a tight loop. Record task IDs and distinguish states:

- **Task submission failed:** API rejected the call; fix authorization, quotas, or URLs, or retry with backoff on transient errors.
- **Task accepted and Refreshing:** wait—do not submit duplicates without clear reason.
- **Task Complete:** the task finished; inspect actual content and browser behavior if users still see stale files.
- **Task Failed/Timeout:** check origin `200`, cache key, CDN config, queue, permissions, and cost before deciding whether to resubmit.

Enforce per-batch limits and circuit-breakers if origin error rates climb. Never run a domain-wide purge to "fix" a single-file issue.

## 13. OSS Automatic Purge and Content Change Events

With an OSS origin, you can enable **automatic cache purge** from the OSS console to refresh the CDN when objects change, subject to Alibaba Cloud's supported conditions and features. This suits frequently uploaded content, provided you understand its limitations:

- The OSS bucket and accelerated CDN domain must belong to **the same Alibaba Cloud account** to use this integration per docs.
- Automatic purges triggered by OSS **do not appear or query like standard tasks** in the CDN console/`DescribeRefreshTasks`.
- Automatic triggering **does not guarantee every task succeeds or finishes at a deterministic time**.
- If your release pipeline requires strict confirmation of task success, invoke the explicit purge API and poll by task ID.
- The task refreshes **CDN cache only**; it does not solve browser caching, app-level CDN key rewrites, or other data sources.

For an application uploading images/videos to OSS via Spring Boot:

1. Upload and verify the object (plus any processed image variants).
2. Write the change event to a log/release table with object key + version/checksum.
3. Map **object key → actual CDN URL**, accounting for path rewrites, URL signing, and query-string image processing.
4. If the URL already existed, decide on purge per policy; if it uses a new hash URL, skip purging.
5. Prefetch only hot files/variants and wait until the origin serves valid content.
6. Monitor failed tasks and duplicate events so repeated uploads do not trigger hundreds of identical purges.

If automating via OSS event notifications, EventBridge, or Function Compute, enforce **idempotency, deduplication, retry/backoff, and concurrency limits**. Scope triggers strictly to the target bucket/prefix; never grant an event consumer role purge rights across all domains when only one domain is needed.

## 14. Emergency Content Removal and Security Considerations

Suppose an image containing personal data was accidentally uploaded to `/public/report.pdf`. Deleting the object in OSS **is not enough**, because CDN POPs or browsers may still hold cached copies. Emergency remediation requires multiple layers:

1. Block new access at the origin and verify the file is deleted or restricted (bucket ACL/RAM policy/URL signing).
2. Apply CDN **URL blocking** or access-control mechanisms if the incident demands immediate cutoff; verify product capabilities and side effects.
3. Purge the **exact URL/cache key**, using forced purge on the required scope if soft purge risks keeping old copies via `304`.
4. Wait for completion and verify from multiple clients/POPs that sensitive bytes are no longer served.
5. Revoke signed URLs/tokens and account for browser/service worker/third-party proxies and already-downloaded copies; CDN purging **cannot recall content already delivered to user devices**.
6. Document timeline, affected objects, remediation actions, and notifications per your organization's incident process.

**Never rely on URL purging to protect an API containing personal account information.** Prevention belongs in the cache policy: never public-cache responses depending on cookies, bearer tokens, sessions, or sensitive data unless a rigorously audited cache key and isolation design exists.

## 15. Troubleshooting Common Failures

| Symptom | Possible Cause | Verification Steps |
|---|---|---|
| Purge API returns success but users still see old version | Task still running, browser cache, stale origin, wrong cache key | Check task ID/`Complete`, verify origin directly, and `curl` CDN |
| Directory soft purge ran, yet bytes remain old | Origin returns `304` despite unchanged metadata/ETag | Check `ETag`/`Last-Modified`; try URL purge or controlled forced directory purge |
| Prefetch task succeeded yet `X-Cache: MISS` | Prefetched to L2; L1 POP cold, different key, or expired | Check task, origin fetches, and regional HITs; do not judge from a single MISS |
| `X-Cache` header missing | Request bypassed CDN or header disabled by config | Check CNAME and DNS path to CDN; do not rely solely on the header |
| `banner.jpg?v=2` still shows old image | CDN ignores query params or browser cached it | Check cache-key and parameter rules; prefer hashed filenames |
| OSS resized image returns original | `x-oss-process` stripped from cache key | Check parameter filtering and image-processing URL |
| Prefetch `Failed` on private OSS bucket | CDN lacks origin permission, redirect/`403`, missing object | Check origin access permissions, `200` status, and use CDN URL |
| Prefetch completed yet users get `404` | Origin upload incomplete or wrong URL/path | Confirm actual object, path rewrite, and region/hostname |
| API returns `QuotaExceeded.Refresh` or `QuotaExceeded.Preload` | Daily quota exceeded or too many tasks | Check Quota Center, use smaller batches, request quota increase via process |
| API returns `TooManyRequests` / queue full | High call frequency or backlog | Apply backoff, monitor task/queue, stop duplicate submissions |
| Deleted file from OSS yet users can still download | POP/browser/proxy holds cached copy | Block at origin and edge, purge, check client cache, execute incident process |
| New HTML references non-existent assets | Wrong deploy order or origin out of sync | Upload assets first, publish HTML afterward |
| Enabled new cache rule yet purge didn't help | Config still deploying or misconfigured rule | Wait for config success; inspect cache rules/origin headers |
| Origin traffic spiked after purge | Overly broad purge caused concentrated MISSes | Narrow scope, rate-limit releases, prefetch hot files reasonably |
| Stale version appears in one browser only | Browser cache, service worker, or app cache | Compare with `curl`/incognito to isolate cache layer |

### 15.1. Six-Step Diagnostic Flow

1. **Is the URL right?** Accelerated domain, path, case, scheme, percent-encoding, query params.
2. **Is the origin right?** New data present, HTTP `200`, valid checksum, accurate ETag/Last-Modified.
3. **Is the cache key right?** Rewrites, ignored params, URL signing, image processing, content-encoding variants.
4. **Is the task right?** Purge vs. prefetch, File/Directory/Regex, task ID, `Refreshing`/`Complete`/`Failed`.
5. **What is the CDN serving?** CNAME, `X-Cache`, `Age`, response bytes across multiple regions.
6. **Is the client holding local cache?** Browser, service worker, app, proxy; verify URL versioning strategy.

Never fix an origin `403` error by casually flipping an OSS bucket to public. Properly configuring origin access permissions is the required solution.

## 16. Comprehensive Lab Exercise

**Scenario:** A team operates a Spring Boot e-commerce app on ECS, storing product images in OSS and accelerating delivery via Alibaba Cloud CDN. An upcoming campaign replaces `banner.jpg` in place, ships new hashed JavaScript files, and launches a 150 MiB installer package. Requirements: minimize stale content delivered to users, avoid overloading OSS, and maintain visibility into task status.

**Tasks:**

1. Diagram the path from browser through CDN L1/L2 to OSS; mark where browser cache differs from CDN cache.
2. Author a manifest listing the in-place updated URL, new hashed assets, and URLs to prefetch.
3. Explain which files require purging, which do not, and why prefetch is unnecessary for every file.
4. Create/upload the new versions to the origin and verify `HTTP 200`, `Content-Type`, and checksums before any CDN task.
5. Run a **URL purge** for `banner.jpg` and HTML/manifest if needed; record task IDs and observe `Complete`.
6. Invoke **prefetch** for the 150 MiB installer after the origin is ready; monitor origin fetches.
7. Use `curl -I` and checksums to compare CDN responses against the origin, recording `X-Cache`/`Age`/`ETag`.
8. Simulate a misconfigured cache key with ignored query strings (in a lab where config changes are allowed); fix via hashed filenames or proper rules.
9. Draft a rollback plan for HTML/manifest, retaining old assets and bounding purge scope.
10. Write a RAM policy for the release role restricted to purge/prefetch and task reads on the lab domain; verify least privilege.
11. Estimate origin fetches generated by the large file and describe rate/quota/cost controls.
12. Propose an automated mechanism driven by OSS events or CI/CD with idempotency, monitoring, and alerting.

**Reference Test Matrix:**

| ID | Task | Expected Result |
|---|---|---|
| P1 | Origin lacks new image yet purge request is submitted | **Process failure**; must publish to origin first |
| P2 | Origin has B, URL purge on same-name A, task Complete | CDN returns B after propagation and re-request |
| P3 | New hashed assets never cached before | No purge required |
| P4 | Prefetch a file URL returning `200` | Task completes; origin fetches may occur |
| P5 | Prefetch a directory URL ending with `/` | Not supported |
| P6 | Browser already cached image A | May still see A even though CDN already serves B |
| P7 | CDN ignores `?v=2` | Query versioning may not create a new key |
| P8 | Forced directory purge in lab, with verified permissions and origin | Does not retain old cache via `304`; measurable origin load increase |
| P9 | API role lacks `cdn:PushObjectCache` | Prefetch is denied |
| P10 | Request uses wrong domain URL or quota full | Submission fails, logs error, does not retry infinitely |

**Passing criteria:** Accurately explain purge/prefetch/TTL; select exact URLs and cache keys; prove new origin state before task submission; verify task status; distinguish CDN vs. browser caches; provide a cost and rollback plan; never touch production outside authorized scope.

### Self-Check Questions

1. **Does purge automatically push the new file to all POPs?** No; it invalidates old cache, and fresh data is generally fetched upon subsequent requests.
2. **Does prefetch delete an old cached copy at the same filename?** Do not treat prefetch as a replacement for purge; evaluate cache keys and purge when stale copies exist.
3. **Why can a Complete prefetch still result in an L1 MISS?** CDN prefetch primarily warms L2/origin-pull tiers; L1 may not hold a copy yet.
4. **Does changing query `?v=2` always avoid purging?** No; the CDN may ignore parameters or rewrite to the same key.
5. **After purging the CDN, do browsers automatically drop old files?** No.
6. **Can you prefetch all of `/downloads/` in one call?** No; prefetch takes a list of specific file URLs.
7. **How does forced purge differ from directory soft purge?** Forced deletes cached objects rather than revalidating via ETag/Last-Modified.
8. **If the origin is not updated yet, will purging cause the CDN to return new content?** No; the CDN will simply pull the old content from the origin again.
9. **Are purge and prefetch always completely free of cost?** Submitting CDN tasks carries no separate fee, but origin fetches can incur traffic/request charges.
10. **What operation fits new hashed files?** Typically no purge is needed; prefetch optionally if files are hot and origin needs protection.

## 17. Official Alibaba Cloud Documentation

The links below are key references for Alibaba Cloud **CDN**. **DCDN/ESA** have distinct features, consoles, and APIs; do not blindly apply CDN API parameters to other products. Verify quotas and updates for your Region/account before production runs.

1. [CDN — Purge and prefetch resources](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-prefetch-resources): URL/directory/regex/Force mechanics, console workflows, billing, and verification.
2. [CDN — Purge and prefetch FAQ](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-warm-up-related-faq): when to purge/prefetch, new releases, OSS origins, and config changes.
3. [CDN API — RefreshObjectCaches](https://www.alibabacloud.com/help/en/cdn/developer-reference/api-cdn-2018-05-10-refreshobjectcaches): `ObjectPath`, `ObjectType`, `Force`, quotas, and `RefreshTaskId`.
4. [CDN API — PushObjectCache](https://www.alibabacloud.com/help/en/cdn/developer-reference/api-cdn-2018-05-10-pushobjectcache): prefetch, `WithHeader`, queues, origin fetch, and `PushTaskId`.
5. [CDN API — DescribeRefreshTasks](https://www.alibabacloud.com/help/en/cdn/developer-reference/api-cdn-2018-05-10-describerefreshtasks): task statuses, `file`/`directory`/`preload` types, filters, and query limits.
6. [CDN — Cache troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/cache-troubleshooting): `X-Cache`, CNAME, cache headers, cache hits, and stale content.
7. [CDN — Purge and prefetch troubleshooting](https://www.alibabacloud.com/help/en/cdn/user-guide/refresh-and-preload-troubleshooting): queues, quotas, AccessDenied, cache keys, and troubleshooting.
8. [CDN — Manage quotas](https://www.alibabacloud.com/help/en/cdn/user-guide/quota-management): task limits and quota increase requests.
9. [CDN — Cache overview](https://www.alibabacloud.com/help/en/cdn/user-guide/what-is-caching): L1/L2 tiering and origin fetch.
10. [CDN — Scripts for refresh and prefetch](https://www.alibabacloud.com/help/en/cdn/user-guide/run-scripts-to-refresh-and-prefetch-content): batch automation with SDKs and status polling.

**Conclusion:** For static content on Alibaba Cloud, **versioned/hashed URLs are the default choice to minimize purging**; only purge stale cache keys that must refresh ahead of TTL, and only prefetch files where preloading brings tangible benefit. Always **publish to origin first → verify → purge selectively → wait for completion → prefetch if needed → verify CDN and client**, while governing RAM permissions, origin load, and costs.
