# Serving Stale Content and Background Updates When Appropriate

## 1. Why Should Stale Cache Sometimes Be Served?

In the **NETWORK_PROXY_NGINX** module, Nginx can cache responses from the backend to lower latency and reduce application load. When a cache entry exceeds its fresh lifetime, Nginx must decide whether it may serve an old response while refreshing or when the origin encounters an error.

For example, a public catalog page might tolerate data that is tens of seconds old so users can still browse the page when the backend is busy. In that case, Nginx can return the stale response immediately while sending a refresh request to the backend in the background. Users do not have to wait for that refresh to complete.

```text
                    Client
                       |
                       v
                 NGINX cache
                       |
              +--------+--------+
              |                 |
          Cache fresh       Cache stale
              |                 |
              v                 v
          Return HIT       Return stale
                                |
                                +----> Background refresh
                                           |
                                           v
                                      Application
```

This approach increases availability and lowers latency during backend slowdowns. However, stale responses may contain outdated information. Enable it only when business logic tolerates that staleness and the duration, conditions, and allowed data types are clearly defined.

This lesson focuses on two policies:

- **Stale while revalidate:** serve a stale response while the cache refreshes data.
- **Stale if error:** serve a stale response when a fresh response cannot be obtained due to upstream errors.

These two policies can coordinate with Nginx proxy cache via **proxy_cache_use_stale**, **proxy_cache_background_update**, **proxy_cache_revalidate**, and HTTP caching headers.

After this lesson, learners will be able to:

1. Distinguish fresh, stale, expired, and evicted cache entries.
2. Explain stale-while-revalidate and stale-if-error.
3. Configure Nginx to return stale responses during background cache updates.
4. Configure stale fallback when upstream times out or returns errors.
5. Understand the role of ETag, Last-Modified, and HTTP 304 during cache updates.
6. Distinguish cache lock on miss from background update on stale entries.
7. Select data types, TTLs, and stale windows aligned with business risk.
8. Test cache statuses STALE, UPDATING, HIT, EXPIRED, and MISS using curl.

## 2. Fresh, Stale, Expired, and Inactive

### 2.1. Fresh response

A cache entry is **fresh** when it remains within the freshness lifetime defined by HTTP headers or cache configuration. Caches can return that response without asking the origin.

For example, origin returns:

```http
Cache-Control: public, s-maxage=30
ETag: "catalog-v7"
```

For shared caches, **s-maxage=30** specifies a 30-second freshness lifetime. During this window, Nginx can return the cached response if the request matches the cache key and no bypass conditions apply.

### 2.2. Stale response

After the freshness lifetime ends, the entry becomes **stale**. The old body may still reside in cache storage, yet the cache cannot automatically treat it as fresh.

A stale entry is used only when policy permits, such as:

- The origin is being called to update and policy allows stale-while-revalidate.
- The origin fails and policy allows stale-if-error.
- Nginx is configured to permit serving stale under specific error conditions.

Without an appropriate stale policy, Nginx must fetch a fresh response or return an upstream error to the client.

### 2.3. Expired does not mean deleted

A stale entry can still exist on disk. Nginx can use it to revalidate or serve stale when conditions allow.

The **inactive** directive parameter in **proxy_cache_path** controls how long an entry goes unaccessed before the cache manager evicts it. This is not a freshness TTL and is not the maximum bound of a stale window.

| Concept | Meaning | Still on disk? |
| --- | --- | --- |
| Fresh | Within permitted duration without revalidating | Yes |
| Stale | Freshness expired; served only if policy permits | Yes |
| Expired | Entry expired freshness and must be revalidated/refreshed before reuse as fresh | Yes |
| Inactive | Entry unaccessed for configured period and eligible for eviction | Maybe |
| Evicted | Removed from cache storage, e.g., due to size limit or inactivity | No |

### 2.4. Timeline example

Suppose a response has a 10-second shared-cache TTL:

```text
0s             10s                    40s
|---------------|----------------------|
       FRESH             STALE
                         |
                         +-- may allow stale-while-revalidate
                         +-- may allow stale-if-error
                         +-- or wait on origin if policy disallows stale
```

If stale-while-revalidate allows 30 seconds, the cache can serve the stale copy within that window while a refresh runs. If stale-if-error allows 60 seconds, the cache can serve the old copy during a longer error window. These windows are separate policies and do not automatically extend initial freshness.

## 3. Two Different Stale Policies

### 3.1. Stale-while-revalidate

**Stale-while-revalidate** lets caches return an old response while sending an update request to the origin in the background.

Basic flow:

1. Cache entry exceeds freshness.
2. Client sends a request matching the cache key.
3. Cache returns the stale response immediately if policy allows.
4. A refresh request is sent upstream in the background.
5. When upstream returns a new response or 304, the cache entry updates.
6. Subsequent requests receive the new response once the update finishes.

Example header:

```http
Cache-Control: public, s-maxage=10, stale-while-revalidate=30
```

In this example, the response stays fresh for 10 seconds in shared cache. Afterward, the cache can serve the stale response within a 30-second revalidation window depending on semantics and cache implementation support.

Key point: the client receiving the stale response does not wait for the refresh to complete. In return, the client may receive outdated data within the permitted window.

### 3.2. Stale-if-error

**Stale-if-error** lets caches serve an old response when a fresh response cannot be fetched due to origin errors.

Example:

```http
Cache-Control: public, s-maxage=10, stale-if-error=120
```

After 10 seconds, the entry is stale. If the origin times out or returns errors under supported conditions, the cache can return the old copy within the 120-second stale-if-error window.

Stale-if-error does not mean always returning stale when the backend is slow. If the origin still returns a valid response within timeout limits, the cache receives the new response. If the origin errors yet the entry was evicted or never existed, there is no stale body to fall back to.

### 3.3. Comparison

| Criterion | Stale-while-revalidate | Stale-if-error |
| --- | --- | --- |
| Trigger | Cache needs to refresh a stale entry | Origin errors when cache tries to fetch fresh copy |
| Goal | Reduce latency during refresh | Maintain availability during origin errors |
| Client behavior | Can receive stale immediately while background update runs | Receives stale when fresh fetch fails |
| Backend | Still called to refresh | Called; error triggers fallback |
| Risk | Displays outdated data during refresh window | Data may be stale for the duration of origin failure |
| Business question | Can stale data be tolerated briefly during refresh? | Can old data be tolerated when the backend fails? |

### 3.4. Both can be used together

A public response can declare both extensions:

```http
Cache-Control: public, s-maxage=10,
              stale-while-revalidate=30,
              stale-if-error=120
```

This expresses two separate stale windows:

- While refreshing, stale may be served within the stale-while-revalidate window.
- On upstream error, stale may be served within the stale-if-error window.

Support depends on Nginx version, CDN, and cache implementation. In Nginx, verify your running version and explicitly configure stale conditions via **proxy_cache_use_stale**. Do not assume every cache layer interprets extensions identically.

## 4. How Does Nginx Update Cache in the Background?

### 4.1. proxy_cache_background_update

The directive:

```nginx
proxy_cache_background_update on;
```

allows launching a background subrequest to update an expired cache entry while the client receives a stale response.

This directive is effective when the cache holds a stale entry and policy permits serving stale during updates. In Nginx, it is commonly paired with:

```nginx
proxy_cache_use_stale updating;
proxy_cache_background_update on;
```

**updating** allows serving stale responses while another request is updating the entry. **proxy_cache_background_update on** lets the update run in the background instead of forcing the client request to wait.

If no cache entry exists, it is a cold miss. There is no stale response to return; clients must wait for upstream or receive an error.

### 4.2. proxy_cache_use_stale

This directive defines situations in which Nginx is permitted to serve a stale response:

```nginx
proxy_cache_use_stale
    error timeout invalid_header updating
    http_500 http_502 http_503 http_504;
```

Common conditions:

- **error:** error communicating with upstream.
- **timeout:** upstream timeout.
- **invalid_header:** upstream returned invalid headers.
- **updating:** another request is updating the cache entry.
- **http_500**, **http_502**, **http_503**, **http_504:** upstream returned the corresponding HTTP status.

Declare only appropriate conditions. For example, a system wanting stale only on upstream timeouts and 5xx errors can omit other conditions.

Stale configuration is a data decision. Do not enable every condition across all routes without evaluating the correctness of old responses.

### 4.3. proxy_cache_revalidate

If a cache entry has validators, Nginx can send conditional requests when the entry goes stale:

```nginx
proxy_cache_revalidate on;
```

Nginx uses **ETag** with **If-None-Match** or **Last-Modified** with **If-Modified-Since** when matching metadata exists.

If origin returns 304 Not Modified, Nginx retains the old body and updates freshness metadata. If origin returns 200, Nginx replaces the entry with the new representation.

Revalidation saves bandwidth when content is unchanged, yet still requires a request to origin. It does not replace stale-while-revalidate: one controls how representations are checked, the other controls serving stale during refreshes.

### 4.4. proxy_cache_lock

**proxy_cache_lock on** coalesces concurrent requests when a cache key has no entry yet. One request is selected to fetch data and populate cache; other requests wait per lock limits instead of all calling origin simultaneously.

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

Cache lock is especially useful on **cold misses**. Background updates handle **stale entries**. The two mechanisms complement each other rather than replacing one another.

### 4.5. Distinguishing the directives

| Directive | Role |
| --- | --- |
| proxy_cache_use_stale updating | Permits returning stale while entry is updating |
| proxy_cache_background_update on | Runs refresh in background and returns stale to client |
| proxy_cache_revalidate on | Uses validators to verify stale representations |
| proxy_cache_lock on | Reduces multiple requests populating one entry on cold miss |
| proxy_cache_valid | Sets fallback freshness by status when upstream provides no suitable duration |
| proxy_cache_path inactive=... | Evicts entries unaccessed for long periods; does not set stale TTL |

## 5. Conditions for Nginx to Serve Stale

### 5.1. A prior cache entry must exist

Stale responses exist only if Nginx already stored a valid response earlier. If the first request for a key arrives while the backend is down, Nginx cannot invent an old response.

Therefore, stale policies do not replace health checks, retries, upstream redundancy, or application error handling.

### 5.2. Responses must be cache-eligible

Nginx needs a cache zone and caching configured on the location:

```nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:20m
    max_size=2g
    inactive=1h;

location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;
}
```

Responses with **Cache-Control: private**, **no-store**, **Set-Cookie**, or other cache-preventing headers typically create no cache entry by default. Inspect response semantics and your Nginx configuration.

Do not use **proxy_ignore_headers** to ignore Cache-Control or Set-Cookie merely to force caching. Doing so can turn personal responses into shared cache entries.

### 5.3. Cache keys must distinguish representations

If responses vary by tenant, language, host, query, or authorization, cache keys and Vary must separate corresponding representations.

Stale responses carry the exact same cache key risks as fresh responses. With a flawed key, Nginx can return old data belonging to another user or tenant.

### 5.4. Stale windows must be bounded per business logic

Some Nginx directives permit stale when error conditions occur, without every configuration having a standalone duration argument in the directive itself. **stale-while-revalidate** and **stale-if-error** extensions in Cache-Control can express finite stale windows when supported by the implementation.

Do not confuse **inactive** with a stale window: inactive governs eviction of unaccessed entries. Verify exact behavior for your deployed Nginx version and CDN, and test around time boundaries.

### 5.5. Which data is suitable?

More commonly suitable:

- Public landing pages and documentation.
- Catalogs, editorial content, and read pages where delayed freshness is acceptable.
- Non-sensitive metadata with explicit update timestamps.
- Responses servable temporarily during backend disruptions.

Avoid or design specially:

- Payment and transaction status.
- Access permissions, memberships, and sessions.
- Balances, limits, or financial data.
- Inventory when sales decisions depend on immediate accuracy.
- Per-user or per-tenant responses if shared cache is not properly partitioned.

## 6. Designing TTLs and Stale Windows

### 6.1. Freshness and stale windows are two distinct intervals

Example:

```http
Cache-Control: public, s-maxage=20,
              stale-while-revalidate=30,
              stale-if-error=180
```

Interpretation:

- First 20 seconds: response is fresh in shared cache.
- After freshness: while a refresh is running, cache can serve stale within a 30-second window.
- If origin errors, cache can serve stale within a 180-second error window, per implementation and policy.

Stale-while-revalidate and stale-if-error do not add up into one single TTL. They apply to different scenarios.

### 6.2. Choosing TTLs by rate of change

| Content Type | Illustrative Fresh TTL | Stale Policy to Consider |
| --- | --- | --- |
| Public documentation pages | 5–15 minutes | Short stale-while-revalidate |
| Article listings | 30–60 seconds | Few minutes of stale-if-error |
| Marketing pages | 1–5 minutes | stale-while-revalidate and stale-if-error |
| Product pricing | Very short or no shared-cache | Stale only if business logic accepts |
| Payment status | No shared-cache | Do not serve stale |
| Access permissions | No shared-cache | Do not serve stale |

Numbers are starting points for testing only. Use measured freshness requirements, update frequency, and consequences of serving stale data to choose real values.

### 6.3. Stale age and update timestamps

For stale responses, observe:

- Age of the response when served to clients.
- Timestamp when origin generated the representation.
- Refresh start and completion times.
- Number of failed refreshes.
- Stale response ratio by route.
- Rate of stale responses exceeding business-allowed windows.

Metadata such as **Last-Modified**, **ETag**, or an application header **X-Data-Version** can be returned to aid diagnostics. Do not expose sensitive internal info via public headers.

### 6.4. Avoiding synchronized TTLs

If many cache keys are created simultaneously with the same TTL, they can go stale together. TTL jitter at a controllable layer, staggered warmup, or cache locking can reduce thundering herds.

In multi-edge CDNs, one cache node refreshing does not mean every edge refreshed. Monitor origin load after purges or deployments.

## 7. Designing Origin Responses for Safe Refreshes

### 7.1. Return explicit Cache-Control

Origins should explicitly state whether responses are shared-cacheable and for how long:

```http
Cache-Control: public, s-maxage=20,
              stale-while-revalidate=30,
              stale-if-error=180
ETag: "catalog-v17"
Last-Modified: Tue, 09 Dec 2026 08:30:00 GMT
```

If a response must not be shared, use private or no-store appropriately. Do not send a broad stale policy for personal routes.

### 7.2. Stable validators

ETags should represent the representation version. If the backend generates a new ETag on every request despite an unchanged body, revalidation always returns 200 and wastes 304 benefits.

ETags can be derived from data versions, representation hashes, or equivalent stable validators.

### 7.3. Handling 304 properly

On receiving a conditional request, the backend returns 304 if the representation is unchanged:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v17"
Cache-Control: public, s-maxage=20
```

304 carries no new response body. The cache keeps the stored body and updates metadata from the 304 response. When data changes, the backend returns 200 with the new body and validators.

### 7.4. Do not use stale to mask data errors

Stale responses are intentional fallbacks only. If the backend continuously returns corrupted data while still emitting HTTP 200, stale-if-error will not trigger.

You need health checks, application metrics, data validation, and alerting to catch wrong content. A successful HTTP status does not guarantee data accuracy.

## 8. Configuring Nginx stale-while-revalidate and stale-if-error

The example below targets public catalog content:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:50m
        max_size=2g
        inactive=1h
        use_temp_path=off;

    upstream catalog_backend {
        server 127.0.0.1:3202;
    }

    server {
        listen 8080;
        server_name catalog.lab.test;

        location /catalog/ {
            proxy_pass http://catalog_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_cache catalog_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 20s;

            proxy_cache_revalidate on;
            proxy_cache_lock on;
            proxy_cache_lock_timeout 5s;
            proxy_cache_lock_age 10s;

            proxy_cache_use_stale
                error timeout invalid_header updating
                http_500 http_502 http_503 http_504;

            proxy_cache_background_update on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

If this file is included inside an existing **http** block, do not nest another http block. **proxy_cache_path** must be in the http context; **proxy_cache** and proxy directives in the example belong inside location.

### 8.1. Meaning of the configuration

- **proxy_cache catalog_cache:** enables the cache zone.
- **proxy_cache_key:** distinguishes scheme, host, and full URI including query.
- **proxy_cache_valid 200 20s:** fallback freshness for 200 responses if upstream provides no other freshness policy.
- **proxy_cache_revalidate on:** uses ETag/Last-Modified when entries go stale.
- **proxy_cache_lock on:** limits concurrent requests filling one key on cold miss.
- **proxy_cache_use_stale:** permits stale while updating or upon listed errors.
- **proxy_cache_background_update on:** runs background refresh while clients get stale responses.
- **X-Cache-Status:** allows observing cache status in responses.

### 8.2. Origin headers still matter

If upstream returns Cache-Control, Expires, or X-Accel-Expires, Nginx uses them per module cache rules. For example, **s-maxage** from upstream can dictate shared cache freshness instead of fallback TTL.

Responses with private, no-store, Set-Cookie, or invalid Vary may not be cached by default. Do not assume proxy_cache_valid always overrides origin policies.

### 8.3. Dedicated configuration for synchronous stale-if-error

If you want requests to wait for upstream results and serve stale only after upstream fails, omit background update in that location:

```nginx
location = /catalog-error {
    proxy_pass http://catalog_backend;

    proxy_cache catalog_cache;
    proxy_cache_key "$scheme$host$request_uri";
    proxy_cache_revalidate on;

    proxy_cache_use_stale
        error timeout http_500 http_502 http_503 http_504;

    add_header X-Cache-Status $upstream_cache_status always;
}
```

In this configuration, Nginx attempts to fetch/revalidate a fresh response. If upstream triggers an allowed error condition and a stale entry remains usable, Nginx returns the old response. Clients wait until Nginx determines upstream errored or timed out.

### 8.4. Stale does not replace upstream timeouts

Configure separate timeouts for upstream connections and responses:

```nginx
proxy_connect_timeout 2s;
proxy_send_timeout 5s;
proxy_read_timeout 5s;
```

These directives belong to the HTTP proxy module. Excessively long timeouts make clients wait long before stale-if-error can trigger; overly short timeouts can trigger stale even when the backend is processing validly.

Choose timeouts based on tail latency, network behavior, and client wait tolerance.

## 9. Observing Cache Status and Refreshes

### 9.1. Common statuses

You can record:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

| Status | Typical Meaning |
| --- | --- |
| MISS | No matching cache entry; Nginx calls upstream |
| HIT | Response served from cache while fresh |
| EXPIRED | Entry exceeded freshness and Nginx is fetching new response |
| STALE | Nginx returned old response per stale policy |
| UPDATING | Old response returned while another request is updating |
| REVALIDATED | Entry confirmed still valid via conditional request |
| BYPASS | Request skipped cache per configured conditions |

Exact values depend on processing flow and version. An initial request triggering a background refresh may report STALE; another arriving while the update runs may report UPDATING.

### 9.2. Access log for refreshes

Log example:

```nginx
log_format cache_refresh
    'request="$request" status=$status '
    'cache=$upstream_cache_status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time"';

access_log /var/log/nginx/cache-refresh.log cache_refresh;
```

Place **log_format** in the http context. Logs let you compare client response time against upstream refresh time. For stale responses, the HTTP status returned to the client can still be 200 because Nginx serves the cached body, even while the background refresh hits 503.

### 9.3. Tracking stale ratios

Recommended metrics:

- Total HIT, MISS, STALE, UPDATING, and EXPIRED responses.
- Stale response ratio by route.
- Data age at the time served to clients.
- Background refresh durations.
- Count of failed upstream refreshes.
- Ratio of 304 vs. 200 during revalidation.
- Origin request rate and latency.
- Cache capacity, eviction, and disk usage.

If stale responses rise persistently, it can signal the backend is failing or refreshes cannot keep up. Do not treat a high stale ratio as success merely because users still get HTTP 200.

## 10. Lab: Testing Background Updates and Stale Fallback

The lab uses Nginx, Node.js, and curl on Linux. The backend binds strictly to loopback. The lab includes two separate cached routes to test stale-while-revalidate and stale-if-error.

### 10.1. Lab diagram

```text
curl
 |
 v
NGINX 127.0.0.1:18082
 |
 +---- /catalog/ ------> cache + background refresh
 |
 +---- /catalog-error -> cache + stale-if-error
 |
 v
Node.js 127.0.0.1:3202
```

| Component | Address |
| --- | --- |
| Nginx | 127.0.0.1:18082 |
| Backend | 127.0.0.1:3202 |
| Cache directory | /var/cache/nginx/stale-lab |
| Host | stale.lab.test |

### 10.2. Create the Node.js backend

Create **server.js**:

```javascript
const http = require("node:http");

let version = 1;
let failMode = false;
let delayMs = 0;

const sleep = (ms) =>
  new Promise((resolve) => setTimeout(resolve, ms));

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/admin/bump") {
    version += 1;
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("version=" + version + "\n");
    return;
  }

  if (url.pathname === "/admin/fail") {
    failMode = url.searchParams.get("enabled") === "1";
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("failMode=" + failMode + "\n");
    return;
  }

  if (url.pathname === "/admin/delay") {
    const requested = Number(url.searchParams.get("ms") || 0);
    delayMs = Math.max(0, Math.min(requested, 10000));
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("delayMs=" + delayMs + "\n");
    return;
  }

  if (url.pathname === "/catalog" ||
      url.pathname === "/catalog-error") {
    if (delayMs > 0) {
      await sleep(delayMs);
    }

    if (failMode) {
      res.writeHead(503, {
        "Content-Type": "text/plain",
        "Cache-Control": "no-store",
        "Retry-After": "2"
      });
      res.end("backend temporarily unavailable\n");
      return;
    }

    const etag = '"catalog-v' + version + '"';

    res.setHeader(
      "Cache-Control",
      "public, s-maxage=3, stale-while-revalidate=20, stale-if-error=60"
    );
    res.setHeader("ETag", etag);
    res.setHeader("Content-Type", "application/json");

    if (req.headers["if-none-match"] === etag) {
      res.writeHead(304);
      res.end();
      return;
    }

    res.writeHead(200);
    res.end(JSON.stringify({
      version,
      generatedAt: new Date().toISOString()
    }));
    return;
  }

  res.writeHead(404, { "Cache-Control": "no-store" });
  res.end("not found\n");
});

server.listen(3202, "127.0.0.1", () => {
  console.log("stale lab backend listening on 127.0.0.1:3202");
});
```

Run the backend:

```bash
node server.js
```

The **/admin/** endpoints are called strictly on loopback in the lab; never expose them to real networks. They mutate simulated state to test refreshes and errors.

### 10.3. Create cache directory

```bash
sudo mkdir -p /var/cache/nginx/stale-lab
```

Grant write permissions to the exact Nginx user/group on your lab system. Do not use chmod 777; check worker user and filesystem permissions before modifying.

### 10.4. Configure Nginx

Create a file included inside the http context:

```nginx
proxy_cache_path /var/cache/nginx/stale-lab
    levels=1:2
    keys_zone=stale_lab:10m
    max_size=100m
    inactive=30m
    use_temp_path=off;

upstream stale_lab_backend {
    server 127.0.0.1:3202;
}

server {
    listen 127.0.0.1:18082;
    server_name stale.lab.test;

    location = /catalog-error {
        proxy_pass http://stale_lab_backend;

        proxy_cache stale_lab;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_revalidate on;
        proxy_cache_valid 200 3s;

        proxy_cache_use_stale
            error timeout http_500 http_502 http_503 http_504;

        add_header X-Cache-Status $upstream_cache_status always;
    }

    location /catalog {
        proxy_pass http://stale_lab_backend;

        proxy_cache stale_lab;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_revalidate on;
        proxy_cache_valid 200 3s;

        proxy_cache_lock on;
        proxy_cache_lock_timeout 5s;
        proxy_cache_lock_age 10s;

        proxy_cache_use_stale
            error timeout updating
            http_500 http_502 http_503 http_504;

        proxy_cache_background_update on;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

If this file is already included inside the http context, do not add a nested http block. **proxy_cache_path** must sit in the http context. The **/catalog-error** route omits background update to observe synchronous stale-if-error; the **/catalog** route enables background update to test stale-while-revalidate.

### 10.5. Validate and reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Reload only when **nginx -t** succeeds. Verify Nginx binds to 127.0.0.1:18082 and the backend binds to 127.0.0.1:3202.

### 10.6. Warm cache for the catalog route

Initial call:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Expect **X-Cache-Status: MISS**, body with version 1.

Call again immediately:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Expect **HIT**. Nginx returns the cached body without calling the backend.

### 10.7. Reproduce stale-while-revalidate

Bump the version and make the backend slow:

```bash
curl --noproxy '*' http://127.0.0.1:3202/admin/bump
curl --noproxy '*' 'http://127.0.0.1:3202/admin/delay?ms=3000'
sleep 4
```

Once the old entry goes stale, call Nginx and measure duration:

```bash
curl --noproxy '*' -i \
  -w '\ntime_total=%{time_total}\n' \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Expect Nginx to return the old-version body quickly while the refresh runs in the background. Header may show **STALE** or the corresponding update status depending on request timing.

Call again immediately while the backend is still delayed:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Expect a stale response served while the update is underway; **$upstream_cache_status** may show **UPDATING**. If the backend finishes before the second call, status may already be HIT.

Wait for the backend refresh to complete:

```bash
sleep 4
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Expect the new response with incremented version. If the backend returned 304 because validators still matched, the old body is retained and freshness metadata updated; in this lab the version increased so the backend returns 200 with the new representation.

Reset delay back to 0 after testing:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/delay?ms=0'
```

### 10.8. Reproduce stale-if-error

Warm cache separately for **/catalog-error**:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog-error
```

Call again to confirm HIT. Then enable backend error mode and wait for the shared TTL to expire:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=1'
sleep 4
```

Call again via Nginx:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog-error
```

The backend returns 503, yet Nginx can return the old cached body with a successful status and **X-Cache-Status: STALE**, because the route permits stale when upstream returns 503.

Restore the backend:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=0'
```

Wait for cache refresh or call again so Nginx fetches a fresh response. Do not leave error mode enabled after finishing the lab.

### 10.9. Test cold miss when backend errors

Re-enable backend error mode after the stale-if-error test above:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=1'
```

Then request a cache key never previously stored:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  'http://stale.lab.test:18082/catalog?new-key=1'
```

Expect the upstream error to be returned because there is no stale entry for the new key. This proves stale fallback works only when cache already holds a matching old response.

Restore the backend after testing:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=0'
```

### 10.10. Observe logs and cache status

If access logging is configured, cross-check:

- First request: MISS.
- Next fresh request: HIT.
- Stale request triggering refresh: STALE.
- Request arriving during active refresh: UPDATING.
- Stale response used on backend error: STALE.
- After successful refresh: HIT or REVALIDATED depending on outcome.

Do not rely on a single header. Compare body versions, response times, backend logs, and Nginx access/error logs to verify refreshes actually occurred.

## 11. Troubleshooting Stale and Background Update Issues

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Stale requests still wait on backend | Background update disabled or updating disallowed | proxy_cache_background_update, proxy_cache_use_stale updating |
| No stale response on backend error | No prior cache entry, entry evicted, or error status disallowed | Warm cache first, inspect cache key and error conditions |
| Nginx always MISS | Response non-cacheable, key changes, or wrong cache zone | Cache-Control, Set-Cookie, Vary, cache key |
| Stale served too long | Broad stale policy or unbounded window | Cache-Control stale extensions, Nginx version, and live testing |
| Backend still receives many requests on cold miss | Cache lock disabled or differing keys | proxy_cache_lock, request URI and query |
| Background update produces no 304 | Backend lacks validators or ETag changes constantly | If-None-Match, If-Modified-Since, and ETag |
| Client receives 503 despite old response | Status 503 not in stale conditions or response uncacheable | proxy_cache_use_stale, error log, and response headers |
| Nginx returns wrong-tenant stale | Cache key missing tenant/response-altering header | Cache key, Vary, Authorization, and cookies |
| Stale response contains sensitive content | Private route shared-cached or wrong header-ignore policy | private, no-store, Set-Cookie, proxy_ignore_headers |
| Background refreshes fail continuously | Backend error, too low timeout, or unstable validators | Upstream status/time, error log, ETag |
| Cache entry disappears before fallback | Entry evicted, inactive, or insufficient capacity | max_size, inactive, disk usage |
| X-Cache-Status absent | Request stopped at browser/CDN or header scope inapplicable | DevTools, CDN status, selected location |

### 11.1. Investigation workflow

1. Identify the route and cache key of the request.
2. Confirm a cache entry was previously created via a successful MISS request.
3. Cross-check freshness TTL and when the entry became stale.
4. Check whether proxy_cache_use_stale includes the corresponding condition.
5. For background updates, confirm both proxy_cache_background_update on and updating.
6. Verify whether the backend receives refresh requests and returns 200, 304, or errors.
7. Read $upstream_cache_status, $upstream_status, and $upstream_response_time.
8. Check whether the entry was evicted or excluded from caching by response headers.
9. Test with a fresh cache key to distinguish stale fallback from cold miss.

### 11.2. Observation commands

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/cache-refresh.log
sudo find /var/cache/nginx/stale-lab -type f
```

Log/cache paths depend on configuration. **nginx -T** can display internal configurations; review before sharing.

## 12. Risks and Operational Principles

### 12.1. Stale data can lead to wrong decisions

Stale policies must follow business requirements, not just latency. An article page can tolerate 30 seconds of staleness; access permissions or payment statuses usually cannot.

Explicitly define:

- Which data is permitted to serve stale.
- Maximum allowed staleness.
- Which error conditions trigger fallback.
- Whether the client displays data update timestamps.
- Who monitors stale ratios and refresh failures.

### 12.2. Do not let stale mask a backend outage

Stale keeps services running briefly, yet does not replace alerts. If the backend is down for long, cache can continue serving stale data and hide an incident if you look only at HTTP 200.

Configure alerts when stale ratios spike, refreshes fail continuously, or data age exceeds business thresholds.

### 12.3. Cache keys and access control

Stale responses have the exact same data-partitioning requirements as fresh responses. Do not shared-cache personal, tenant-specific, or authenticated responses unless keys and policies are verified.

Do not put Authorization tokens or sensitive cookies into cache keys just to partition them; doing so can leak secrets in logs and generate huge entry counts. Prefer private routes, cache bypass/no-cache, or keys derived from authenticated, gateway-normalized identities.

### 12.4. Background refreshes still consume resources

Background updates are not free. They send requests to upstream and consume connections, CPU, and bandwidth. When many keys go stale simultaneously, background refreshes can generate heavy load.

Combine:

- TTL jitter at a controllable layer.
- Cache lock and concurrency limits.
- Rate limits or queues at the backend.
- Controlled warmup of hot URL lists.
- Monitoring refresh latency and upstream request rates.

### 12.5. Controlling stale windows

Do not use **inactive** as a stale limit. Use stale extensions when supported by the cache implementation and verify actual Nginx/CDN behavior. If strict data age guarantees are needed, application-level version/expiry validation may be required instead of relying solely on reverse proxy caching.

### 12.6. Deployment and invalidation

When deploying:

- Versioned URLs fit immutable assets.
- Purge by URL/tag/prefix if supported by your cache provider.
- Avoid purging the entire cache at once if the origin cannot handle cold misses.
- Warm hot routes in batches.
- Keep stale policies restricted to eligible data.
- Monitor cache status and backend load after deployment.

## 13. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Stale means the cache was deleted | False: stale entries can still reside in storage |
| inactive is the stale TTL | False: inactive controls eviction of unaccessed entries |
| proxy_cache_background_update on alone enables returning stale | Requires a policy permitting stale when updating, usually via proxy_cache_use_stale updating |
| proxy_cache_lock and background update are the same | False: lock mainly coalesces cold misses; background update refreshes stale entries |
| Stale-if-error activates on every backend status | Only policy-permitted conditions trigger it |
| Cache can return stale even without a prior HIT | False: requires an existing valid cached entry |
| 304 revalidation means backend was not called | False: origin still receives a conditional request |
| When Nginx returns stale, backend is not called | False: background refresh still calls upstream |
| HTTP 200 from Nginx means backend is healthy | False: response may be stale cache |
| Stale-while-revalidate and stale-if-error are one policy | False: one governs refresh, one governs errors |
| Longer stale gives free availability | False: freshness degrades and backend outages can be masked |
| One cache status proves the whole path | False: cross-check body/version, backend logs, and other cache layers |

## 14. Practice Exercises

### Exercise 1 — Distinguish two stale policies

Explain the difference between stale-while-revalidate and stale-if-error. Provide one scenario with a slow backend and one with a backend returning 503.

### Exercise 2 — Read Cache-Control

Given the response:

```http
Cache-Control: public, s-maxage=20,
              stale-while-revalidate=30,
              stale-if-error=180
ETag: "catalog-v17"
```

Draw the timeline for fresh, stale-while-revalidate, and stale-if-error. Explain why the two stale windows do not form a single cumulative TTL.

### Exercise 3 — Configure Nginx

Write a configuration for a catalog route using proxy cache, background update, stale on updating, timeouts, and 5xx. Explain every condition in proxy_cache_use_stale.

### Exercise 4 — Cold miss and stale entry

Reproduce two cases: backend goes down after warming cache, and backend is down before the first request. Explain why only the first case can fall back to stale.

### Exercise 5 — ETag and 304

Create a backend returning a stable ETag. Let the cache entry go stale and observe the conditional request. Change the data version and explain when origin returns 304 vs. 200.

### Exercise 6 — Background refresh

Increase backend latency to several seconds. Observe how fast clients receive the stale response vs. when the refresh completes. Record STALE, UPDATING, and HIT.

### Exercise 7 — Choose data eligible for stale

Propose stale policies for public docs, product catalogs, inventory, user profiles, and payment status. State the consequences when stale data is served.

### Exercise 8 — Monitor stale ratios

Design a log format and metrics to track STALE/UPDATING ratios, response age, and failed refresh counts. Propose alert thresholds.

### Exercise 9 — Diagnose non-falling-back cache

Nginx returns 503 even though an old cache entry still exists on disk. List possible causes and an inspection procedure covering stale conditions, cache keys, eviction, and response headers.

### Acceptance Criteria

- Distinguish fresh, stale, expired, and inactive.
- Explain stale-while-revalidate and stale-if-error.
- Correctly configure proxy_cache_use_stale updating and proxy_cache_background_update on.
- Distinguish background update from cache lock and revalidation.
- Understand the roles of ETag, Last-Modified, and 304.
- Explain why cold misses cannot serve stale.
- Choose stale policies by data type and freshness bounds.
- Observe STALE, UPDATING, HIT, MISS, and EXPIRED via headers/logs.
- Diagnose failed stale fallbacks and avoid using stale to hide prolonged outages.

## 15. Official References

- [NGINX Proxy Module — proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale): conditions allowing stale responses.
- [NGINX Proxy Module — proxy_cache_background_update](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_background_update): background cache updates.
- [NGINX Proxy Module — proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate): revalidation via validators.
- [NGINX Proxy Module — proxy_cache_lock](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_lock): coalescing requests on cache miss.
- [NGINX Proxy Module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): cache zone, capacity, and inactive.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate and stale-if-error.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, stale responses, and cache semantics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional requests, validators, and 304.
