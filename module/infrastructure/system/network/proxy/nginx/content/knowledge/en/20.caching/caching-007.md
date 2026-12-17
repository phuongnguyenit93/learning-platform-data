# Distinguishing proxy_cache_bypass from proxy_no_cache

## 1. Why Is It Necessary to Distinguish These Two Directives?

An Nginx reverse proxy can cache responses from upstream to serve subsequent requests faster and reduce backend load. However, some requests must not read cached data—such as requests asking for the latest content or carrying authentication credentials. There are also responses that must never be stored, such as personal data or session-dependent content.

Nginx provides two similarly named directives:

- `proxy_cache_bypass` decides **whether to skip reading/retrieving a response from the cache for the current request**.
- `proxy_no_cache` decides **whether to prevent a response received from upstream from being written to the cache**.

One directive controls the cache read path; the other controls the cache write path. They address two different points in the request/response lifecycle.

```mermaid
flowchart TD
    R["Request arrives at Nginx"]
    B{"proxy_cache_bypass<br/>condition true?"}
    H["Read cache by cache key"]
    HIT{"Cache HIT?"}
    U["Send request to upstream"]
    N{"proxy_no_cache<br/>condition true?"}
    S["Check other cache rules<br/>and store response if permitted"]
    D["Return response to client"]
    R --> B
    B -->|Yes| U
    B -->|No| H
    H --> HIT
    HIT -->|Yes| D
    HIT -->|No / MISS| U
    U --> N
    N -->|Yes| D
    N -->|No| S
    S --> D
```

This lesson belongs to the **Caching** chapter of the **NETWORK_PROXY_NGINX** module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; extending into caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

**Learning objectives:**

- Accurately explain the difference between cache lookup/read and cache storage/write.
- Predict request behavior when enabling only one of the two directives or both.
- Write conditions using Nginx variables and `map` to bypass caching in a controlled manner.
- Avoid storing personal responses or credentialed responses in shared caches.
- Verify results via `$upstream_cache_status` and repeated requests.
- Diagnose cache HIT, MISS, BYPASS, and stale data scenarios.

## 2. Where the Two Directives Sit in the Cache Lifecycle

A request passing through a reverse proxy cache typically follows these steps:

1. Nginx receives the request and computes the cache key.
2. Nginx evaluates `proxy_cache_bypass` conditions.
3. If not bypassed, Nginx looks up the cache key for a usable response.
4. On a valid cache HIT, Nginx returns the cached response.
5. If bypassed or cache MISS/expired, Nginx forwards the request to upstream.
6. Upon receiving the response, Nginx evaluates `proxy_no_cache` conditions.
7. If storage is not forbidden and the response passes all other cache rules, Nginx writes the response to cache.
8. Nginx returns the response to the client.

`proxy_cache_bypass` is evaluated before using any cached response. `proxy_no_cache` is evaluated when deciding whether to save the received response. Therefore, `no_cache` cannot force Nginx to go upstream if the request is already served by a cache HIT.

### Two questions to ask yourself

- **Is reading already-cached data allowed?** If not, use `proxy_cache_bypass`.
- **Is storing the response just fetched from upstream allowed?** If not, use `proxy_no_cache`.

Do not pick a directive merely because its name contains "cache". Determine whether the behavior you need to block is reading or writing.

## 3. Behavior Comparison Table

Suppose a location has `proxy_cache` enabled and both directives' conditions are evaluated independently:

| `proxy_cache_bypass` | `proxy_no_cache` | Behavior |
| --- | --- | --- |
| Inactive | Inactive | Nginx can read cache; if upstream is needed, response can be stored if eligible |
| Active | Inactive | Skips cache lookup, fetches response from upstream; response can still be stored |
| Inactive | Active | Nginx can still return cache HIT; if upstream must be called, new response is not stored |
| Active | Active | Skips cache lookup and does not store upstream response |

This is the core takeaway of the lesson:

**`proxy_cache_bypass` is not synonymous with `proxy_no_cache`.** Using only bypass still allows upstream responses to update/populate the cache. Using only no-cache still allows Nginx to return an already-cached response.

### Case-by-case examples

**Bypass only:** a request carries a header asking to skip cache. Nginx goes to upstream for a fresh response. Without a `proxy_no_cache` condition and if the response is eligible, the new response can still be saved. Subsequent requests may receive that newly stored response.

**No-cache only:** a request triggers a write-prevention condition. If the cache key already holds a valid response, Nginx can still return that response without calling upstream. On a cache MISS requiring upstream, the new response will not be written to cache.

**Using both:** the request goes to upstream and its response is not stored. This is generally the right choice for requests carrying session/cookie/Authorization or requiring no shared cache usage.

## 4. How Directive Conditions Are Evaluated

Both `proxy_cache_bypass` and `proxy_no_cache` accept one or more parameters. Parameters can be strings or Nginx variables.

If **at least one** parameter is non-empty and not the string `0`, the condition evaluates to true:

- `""`: inactive.
- `0`: inactive.
- `1`: active.
- `no-cache`: active.
- An empty variable: inactive.
- A variable with a non-empty, non-`0` value: active.

Example:

```nginx
proxy_cache_bypass $http_cache_control;
proxy_no_cache $http_cache_control;
```

If a request contains any non-empty `Cache-Control` header, both conditions activate. This syntax is quite broad: it bypasses on any Cache-Control value, including directives that might not warrant bypassing. In practice, use `map` to activate only for directives your caching policy cares about.

### Distinguishing variable values from conditional expressions

Neither directive accepts `if (...)` syntax. Normally we create a Boolean variable via `map` in the `http` context and pass that variable into the directives.

Example:

```nginx
map $http_cache_control $skip_cache {
    default 0;
    ~*no-cache 1;
}
```

In location:

```nginx
proxy_cache_bypass $skip_cache;
proxy_no_cache $skip_cache;
```

`map` returns `0` when unmatched and `1` when matched. This keeps conditions readable, reusable, and avoids using `if` solely to control caching.

## 5. proxy_cache_bypass: Do Not Retrieve Responses from Cache

The `proxy_cache_bypass` directive defines conditions under which Nginx does not take a response from the cache for the current request.

Syntax:

```nginx
proxy_cache_bypass string ...;
```

This directive can be declared in `http`, `server`, or `location`.

Example bypassing when a client sends a custom header:

```nginx
location /catalog/ {
    proxy_cache catalog_cache;
    proxy_cache_bypass $http_x_skip_cache;

    proxy_pass http://catalog_backend;
}
```

Requests:

```bash
curl -i http://example.test/catalog/items
curl -i -H "X-Skip-Cache: 1" http://example.test/catalog/items
```

The second request has `$http_x_skip_cache` equal to `1`, so it does not use the cache. Nginx fetches the response from upstream.

**However, the response fetched from upstream can still be stored.** If you do not want a bypassed request's response to become a cache entry, add `proxy_no_cache` with the corresponding condition.

### Bypass does not delete cache entries

`proxy_cache_bypass` is not a cache purge/invalidation command. It neither deletes cache files nor invalidates existing cache entries. It only causes the current request not to read from the cache.

Example:

1. The cache currently holds version A.
2. A bypass request goes upstream and receives version B.
3. If response B is cacheable, it can be stored under that key.
4. If response B is not stored, old cache A can remain intact.
5. The next non-bypassing request may receive A again if the old entry is still valid.

If the goal is to delete or invalidate a cache key, you need a purge/invalidation mechanism supported by your version/edition/module or your system's cache key/versioning strategy. Do not use `proxy_cache_bypass` expecting it to erase old data.

## 6. proxy_no_cache: Do Not Store Responses in Cache

The `proxy_no_cache` directive specifies conditions under which Nginx will not save a response received from upstream into the cache.

Syntax:

```nginx
proxy_no_cache string ...;
```

This directive can also be declared in `http`, `server`, or `location`.

Example forbidding caching when upstream marks a response private:

```nginx
location /profile/ {
    proxy_cache app_cache;
    proxy_no_cache $upstream_http_x_private;

    proxy_pass http://app_backend;
}
```

If upstream returns `X-Private: 1`, `$upstream_http_x_private` has a non-empty/non-0 value, so Nginx does not store this response.

However, this condition is only known after Nginx calls upstream. If the cache already holds a valid response for that key and the request does not bypass, Nginx can return a cache HIT without calling upstream to see `X-Private`. Thus, you cannot rely solely on a response header to protect a URL that already has a shared cache entry when requests need to be excluded upfront.

### Not storing differs from not reading

`proxy_no_cache` does not stop Nginx from reading the cache. Nor does it delete old cache entries. If you need to protect per-user data, base the bypass decision on request attributes inspectable before cache lookup, and simultaneously forbid storing that request's response.

## 7. When to Use Separately vs. Both Together?

| Scenario | Bypass | No-cache | Reason |
| --- | --- | --- | --- |
| Client requests origin refresh, while new response is allowed to refresh cache | Yes | No | Reads origin, then can store new version |
| Request carries session cookie or Authorization | Yes | Yes | Do not read shared cache and do not store identity-bound response |
| Upstream response marked private after calling origin, while request cannot already HIT cache | Not strictly | Yes | Prevents storing response upon receipt |
| Personal endpoint always needing per-user data | Yes | Yes | Protects both cache lookup and cache storage |
| Normal public, cacheable content | No | No | Uses cache per normal TTL and cache policy |
| A request needing to skip cache yet wanting to update public entry | Yes | No | Use only when response is truly public and cache writing is intended |

### Safety rule for personal content

If a response depends on cookies, sessions, tokens, or user identity, do not put that response into a shared cache. Common pattern:

```nginx
proxy_cache_bypass $http_authorization $cookie_session;
proxy_no_cache     $http_authorization $cookie_session;
```

This configuration uses the Authorization header value and a cookie named `session` to trigger both conditions. If the application uses a different cookie name, replace `$cookie_session` accordingly. It assumes every request with Authorization/session must go to origin and must not be written to shared cache.

At the application, return `Cache-Control: private` or `Cache-Control: no-store` for personal responses as required. Nginx respects response cache directives like `private`, `no-cache`, `no-store`, and other cache-control headers by default. Bypass/no-cache directives are an extra policy layer at the reverse proxy; they do not replace proper cache semantics from the origin.

## 8. Combining map to Handle Request Cache-Control and Credentials

A practical configuration can recognize:

- Clients sending `Cache-Control: no-cache`, `no-store`, or `max-age=0`.
- Legacy clients sending `Pragma: no-cache`.
- Requests carrying `Authorization`.
- Requests with session cookies.

Place the `map` blocks in the `http` context:

```nginx
map $http_cache_control $skip_cache_control {
    default 0;
    ~*no-cache 1;
    ~*no-store 1;
    ~*max-age=0 1;
}

map $http_pragma $skip_cache_pragma {
    default 0;
    ~*no-cache 1;
}

map $http_authorization $skip_cache_authorization {
    default 1;
    ""      0;
}

map $cookie_session $skip_cache_session {
    default 1;
    ""      0;
}
```

Then, inside the cached location:

```nginx
location /content/ {
    proxy_cache public_cache;

    proxy_cache_bypass
        $skip_cache_control
        $skip_cache_pragma
        $skip_cache_authorization
        $skip_cache_session;

    proxy_no_cache
        $skip_cache_control
        $skip_cache_pragma
        $skip_cache_authorization
        $skip_cache_session;

    proxy_pass http://content_backend;
}
```

Nginx evaluates every parameter of each directive. As long as one variable equals `1`, the corresponding condition activates.

### Why use map instead of passing headers directly?

If you write:

```nginx
proxy_cache_bypass $http_cache_control;
proxy_no_cache $http_cache_control;
```

every request with any Cache-Control header bypasses and skips storage, even `max-age=600` or directives that do not warrant skipping cache under policy. `map` flags only the specific values the system intends to handle.

Regexes in this example illustrate simple policies; applications may need a full Cache-Control parser if handling multiple directives, quoted values, or complex rules. Do not treat a simple regex as a full RFC parser.

### Caution with cookies

`$cookie_session` is the Nginx variable corresponding to a cookie named `session`. If the application uses `sid`, `session_id`, or another auth cookie, substitute the exact name. Do not mechanically bypass caching on every cookie if the site uses analytics/preference cookies that do not personalize responses; pick actual credential cookies and test routes.

For personal content, protecting cache in both directions matters more than optimizing a few cache HITs.

## 9. Cache Zone, Cache Key, and Directive Placement

The bypass/no-cache directives only take effect within an already-configured proxy cache pipeline. You must declare a cache zone with `proxy_cache_path` in the `http` context and enable that zone in `location` with `proxy_cache`.

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:10m
        max_size=1g
        inactive=60m
        use_temp_path=off;

    server {
        listen 8080;
        location /public/ {
            proxy_cache public_cache;
            proxy_cache_valid 200 10m;
            proxy_pass http://content_backend;
        }
    }
}
```

- `proxy_cache_path` declares disk cache storage and shared memory metadata zone.
- `keys_zone=public_cache:10m` sets the zone name and metadata capacity.
- `max_size=1g` caps disk cache size; the cache manager can delete least-used entries to stay within limits.
- `inactive=60m` evicts entries not accessed within that timeframe, regardless of whether entries are still fresh per TTL.
- `proxy_cache public_cache` enables the cache zone for the location.
- `proxy_cache_valid 200 10m` sets a 10-minute TTL for status 200 responses if response headers/cache policy do not specify otherwise.

The cache directory must exist or Nginx must have permissions to create it per configuration/package; the worker user needs appropriate read/write permissions. Verify owner/permissions before reloading.

### Cache key determines which responses are treated as the same object

By default, Nginx uses a cache key equivalent to:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

The cache key typically includes scheme, upstream proxy host name, and full URI including query string. Two requests with the same key can share a cache entry.

**Cookies and Authorization do not automatically become part of the default cache key.** If a response depends on the user yet the cache key fails to distinguish users, there is a risk of serving one person's data to another if the response enters shared cache.

Do not solve this by arbitrarily adding all cookies or tokens into the cache key. Tokens can explode cache entry counts, leave sensitive traces in metadata/keys, and create operational headaches. For personal responses, usually bypass cache and forbid storage with both directives, while having the origin emit appropriate Cache-Control.

## 10. Other Cache Rules Still Apply

`proxy_no_cache` is not the only condition determining whether a response is saved. Nginx also evaluates upstream cache-control headers and related directives.

By default, Nginx does not cache responses meeting conditions such as:

- Response contains `Set-Cookie`.
- `Vary: *`.
- `Cache-Control: private`.
- `Cache-Control: no-cache`.
- `Cache-Control: no-store`.
- `X-Accel-Expires`, `Expires`, or `Cache-Control` specifying lifetimes/cacheability per their semantics.

Some headers can be ignored with `proxy_ignore_headers`. This alters how Nginx respects upstream caching policies; do not add `proxy_ignore_headers Cache-Control Set-Cookie Vary;` merely to boost the HIT ratio. Ignoring these headers can cause private or non-cacheable data to be saved.

### `proxy_cache_bypass` does not replace origin Cache-Control

The origin should describe response cacheability itself:

- Cacheable public content: use an appropriate TTL, e.g., `Cache-Control: public, max-age=60` if accurate for the application.
- Personal/private content: use `Cache-Control: private` or `no-store` as required.
- Content requiring revalidation before use: use `no-cache` or appropriate validators such as ETag/Last-Modified.

Nginx can supplement policy with `proxy_cache_bypass` and `proxy_no_cache`, yet the application must still emit headers reflecting the true nature of the data.

### Distinguishing HTTP no-cache, no-store, and Nginx's proxy_no_cache directive

The names look alike but are not the same concept:

| Component | Meaning |
| --- | --- |
| Request `Cache-Control: no-cache` | Client asks caches not to use an old response without revalidating with the origin |
| Request `Cache-Control: no-store` | Client asks caches not to store request/response per HTTP caching semantics |
| Response `Cache-Control: private` | Response intended for one user's private cache, not shared caches |
| Response `Cache-Control: no-store` | Caches must not store the response |
| Nginx `proxy_no_cache` | Configuration condition instructing Nginx not to store upstream response in proxy cache |
| Nginx `proxy_cache_bypass` | Configuration condition instructing Nginx not to retrieve response from proxy cache |

HTTP `no-cache` does not mean "never store under any circumstances"; it typically requires revalidation before reuse. Conversely, `no-store` forbids storage. Nginx's `proxy_no_cache` directive is an Nginx configuration condition, not an alias for HTTP Cache-Control.

## 11. Observing Cache via the `$upstream_cache_status` Variable

To know whether Nginx served a response from cache or called upstream, you can add a diagnostic header:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Common values:

| Value | Meaning |
| --- | --- |
| `MISS` | No matching cache entry found; Nginx had to fetch from upstream |
| `HIT` | Response served from cache |
| `BYPASS` | Request skipped cache due to bypass conditions |
| `EXPIRED` | Cache entry expired; Nginx fetched new response from upstream |
| `STALE` | Nginx served old response per appropriate stale configuration |
| `UPDATING` | Old response returned while another request updates the cache |
| `REVALIDATED` | Entry revalidated with upstream and reused |

Not every request returns the same value; status depends on cache state and enabled directives. Diagnostic headers are useful in labs, yet can reveal internal cache state. In production, expose only to environments/audiences needing visibility or remove after verification.

`X-Cache-Status` is not a mandatory HTTP caching header. It is a header added by Nginx configuration to assist diagnostics.

## 12. Lab: Verifying the Difference via Cache Hits and Origin Counter

This lab uses a Node.js origin returning a request sequence number to show when Nginx calls upstream. A single cache key is shared across anonymous and credentialed requests to demonstrate why you must both bypass **and** avoid storing personal responses.

> The lab intentionally has the origin return cacheable responses so learners can observe both directives' effects. Do not emit such public responses for personal data in production. Real applications must send Cache-Control `private`/`no-store` for sensitive data.

### Step 1 — Create the origin server

Create `origin.js`:

```javascript
const http = require("node:http");

let requestCount = 0;

http.createServer((req, res) => {
  requestCount += 1;

  const cookie = req.headers.cookie || "";
  const hasSession = /(?:^|;\s*)session=/.test(cookie);
  const viewer = req.headers.authorization
    ? "authenticated-user"
    : hasSession
      ? "session-user"
      : "anonymous";

  res.writeHead(200, {
    "Content-Type": "text/plain; charset=utf-8",
    "X-Origin-Request": String(requestCount)
  });

  res.end(
    "origin-request=" + requestCount + "\n" +
    "viewer=" + viewer + "\n" +
    "path=" + req.url + "\n"
  );
}).listen(9200, "127.0.0.1", () => {
  console.log("Cache lab origin listening on 127.0.0.1:9200");
});
```

The origin neither logs nor echoes cookie/token values. It only reflects the viewer category so learners can see which request generated the response.

Run:

```bash
node origin.js
```

### Step 2 — Prepare the cache directory

Example on Linux:

```bash
sudo mkdir -p /var/cache/nginx/cache-lab
sudo chown -R www-data:www-data /var/cache/nginx/cache-lab
```

The Nginx worker user may differ from `www-data` depending on distribution. Verify the `user` directive and directory permissions before use. If Nginx runs in a container, use an appropriate volume/path for the container.

### Step 3 — Configure Nginx

Place the `map` blocks and `proxy_cache_path` in the `http` context. Add the server into an included site file:

```nginx
http {
    proxy_cache_path /var/cache/nginx/cache-lab
        keys_zone=cache_lab:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    map $http_cache_control $skip_cache_control {
        default 0;
        ~*no-cache 1;
        ~*no-store 1;
        ~*max-age=0 1;
    }

    map $http_pragma $skip_cache_pragma {
        default 0;
        ~*no-cache 1;
    }

    map $http_authorization $skip_cache_authorization {
        default 1;
        "" 0;
    }

    map $cookie_session $skip_cache_session {
        default 1;
        "" 0;
    }

    upstream cache_lab_origin {
        server 127.0.0.1:9200;
    }

    server {
        listen 127.0.0.1:8088;
        server_name localhost;

        location / {
            proxy_pass http://cache_lab_origin;

            proxy_cache cache_lab;
            proxy_cache_key "$scheme$proxy_host$request_uri";
            proxy_cache_valid 200 30s;

            proxy_cache_bypass
                $skip_cache_control
                $skip_cache_pragma
                $skip_cache_authorization
                $skip_cache_session;

            proxy_no_cache
                $skip_cache_control
                $skip_cache_pragma
                $skip_cache_authorization
                $skip_cache_session;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

If the main configuration file already has `http {}`, do not create a second `http` block; just add the directives in their proper contexts inside the existing block. Do not include `mime.types` or create duplicate upstream names if they already exist in another lab. Listener `127.0.0.1:8088` is strictly for the local machine.

### Step 4 — Validate configuration and reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

Only reload when `nginx -t` succeeds. Ensure the Node.js origin is listening on port 9200 and Nginx can connect to that address.

### Step 5 — Test MISS and HIT

Send an anonymous request twice:

```bash
curl -i http://127.0.0.1:8088/demo
curl -i http://127.0.0.1:8088/demo
```

Expected results:

- First request has `X-Cache-Status: MISS`, body has `origin-request=1`.
- Second request has `X-Cache-Status: HIT`, body still has `origin-request=1`.
- Origin terminal increments the counter only once for these two requests.

### Step 6 — Test bypass and no-cache working together

Send a request asking to skip cache:

```bash
curl -i -H "Cache-Control: no-cache" http://127.0.0.1:8088/demo
curl -i http://127.0.0.1:8088/demo
```

Expected results:

- The request with `Cache-Control: no-cache` returns `X-Cache-Status: BYPASS` and the origin counter increments.
- The next anonymous request can still return `HIT` with the old cached content (`origin-request=1`), because the bypassed request's response was not stored and the old cache entry was not purged.

This observation proves `proxy_cache_bypass` does not delete old cache entries, while `proxy_no_cache` prevents that request's new response from overwriting the cache.

### Step 7 — Verify credentials neither read from nor write to shared cache

Send a request with a session cookie:

```bash
curl -i -H "Cookie: session=alice" http://127.0.0.1:8088/demo
curl -i http://127.0.0.1:8088/demo
```

The request with session must be `BYPASS` and its body must show `viewer=session-user`. The subsequent anonymous request still receives the old cached HIT, not the session-user response.

Try similarly with Authorization:

```bash
curl -i -H "Authorization: Bearer lab-token" http://127.0.0.1:8088/demo
```

The request with Authorization must bypass cache and its response must not be stored. The token is just a dummy string for lab use; do not put real tokens into terminal history or docs.

### Step 8 — Test Pragma and no-store conditions

```bash
curl -i -H "Pragma: no-cache" http://127.0.0.1:8088/demo
curl -i -H "Cache-Control: no-store" http://127.0.0.1:8088/demo
curl -i -H "Cache-Control: max-age=0" http://127.0.0.1:8088/demo
```

Each request must trigger its corresponding map, show status BYPASS, and not write its response into cache because both directives share the conditions.

### Step 9 — Test `proxy_cache_bypass` alone

In the lab environment, temporarily remove the `proxy_no_cache` block from the location, keep `proxy_cache_bypass`, then validate config and reload. Refresh cache state by waiting for TTL expiry or using a separate cache directory for this test:

```bash
curl -i http://127.0.0.1:8088/bypass-only
curl -i -H "Cache-Control: no-cache" http://127.0.0.1:8088/bypass-only
curl -i http://127.0.0.1:8088/bypass-only
```

The second request must reach origin. Because `proxy_no_cache` is absent, the new origin response can be stored; the third request can HIT the new content. Restore `proxy_no_cache` after the test.

### Step 10 — Test `proxy_no_cache` alone

Keep `proxy_no_cache` while temporarily removing the `proxy_cache_bypass` block, validate config, and reload. Create a cache HIT first, then send a request with Cache-Control:

```bash
curl -i http://127.0.0.1:8088/no-cache-only
curl -i -H "Cache-Control: no-cache" http://127.0.0.1:8088/no-cache-only
```

The second request can still HIT the old cache and the origin counter does not increment, because `proxy_no_cache` does not block cache reading. If cache is MISS and the request must call origin, the new response will not be stored. Restore both directives after the test.

**Finishing the lab:** stop the Node.js origin, remove the test site if no longer needed, delete the cache directory once Nginx stops using it, and run `nginx -t` after reverting. Never leave lab endpoints public on production machines.

## 13. Troubleshooting When bypass or no-cache Does Not Work as Expected

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| Request has header yet still returns HIT | `proxy_cache_bypass` not declared, map does not match, or directive in wrong location | Check `nginx -T`, map output, and whether request hits that location |
| Bypass request calls origin yet response still appears in cache | Only `proxy_cache_bypass` configured, missing matching `proxy_no_cache` | Pair the same condition into `proxy_no_cache` if response must not be stored |
| Request with `proxy_no_cache` still returns old data | `proxy_no_cache` only blocks writes, not cache lookups | Add `proxy_cache_bypass` for requests needing to reach origin |
| Personal response returned to wrong user | Shared cache key does not separate users and personal response got cached | Bypass by credential/session and simultaneously prevent storage; set Cache-Control private/no-store at origin |
| Cache always MISS | Response ineligible for caching, status lacks TTL, key varies, or cache directory/zone error | Check cache status, `proxy_cache_valid`, response headers, cache key, and error log |
| `Cache-Control: no-cache` request still HITs | Nginx does not automatically turn every request Cache-Control into a bypass condition | Map request headers to variables and use `proxy_cache_bypass` per policy |
| Response with Set-Cookie still cached | Header ignored via `proxy_ignore_headers` or wrong cache policy | Remove unnecessary ignore rules; check upstream response and cache policy |
| Bypass request does not remove old entry | Bypass is not purge/invalidation | Use an appropriate purge/versioned key mechanism or wait for TTL/inactive policy |
| `X-Cache-Status` does not appear | Header not added on response path, hidden, or overridden by `add_header` inheritance | Inspect actual response and locations declaring their own `add_header` |
| Map fails to recognize session cookie | Actual cookie has a different name or is not sent to the endpoint | Check cookie name and use the exact `$cookie_<name>` variable |

### Isolation sequence

1. Confirm the location actually has `proxy_cache` enabled and uses the right cache zone.
2. Check the cache key and `$upstream_cache_status`.
3. Confirm bypass conditions are evaluated before cache lookup.
4. Confirm no-cache conditions are evaluated on the response received from upstream.
5. Inspect request headers, cookies, and map output; remember empty variables or value `0` do not activate directives.
6. Check `Cache-Control`, `Set-Cookie`, `Vary`, and any `proxy_ignore_headers` on the response path.
7. Run `nginx -t`, reload, then repeat the exact request to compare results.

Do not draw conclusions solely from the response body. Compare `X-Cache-Status`, `X-Origin-Request`, origin logs, and cache key to know whether Nginx read cache, called upstream, or wrote a new response.

## 14. Self-Check Exercises and Suggested Answers

**Exercise 1.** At which step of the cache lifecycle do `proxy_cache_bypass` and `proxy_no_cache` differ?

*Hint:* Bypass controls reading/retrieving a response from cache; no-cache controls storing a response received from upstream.

**Exercise 2.** A request triggers bypass without triggering no-cache. What can Nginx do with the response fetched from origin?

*Hint:* It can still store the response if the response and cache policy permit.

**Exercise 3.** A request triggers no-cache without triggering bypass. If the cache already has a HIT entry, can Nginx return that entry?

*Hint:* Yes. No-cache does not prevent cache lookup; it only blocks storing the response if upstream must be called.

**Exercise 4.** Why do requests carrying session cookies usually require both directives?

*Hint:* Bypass prevents reading another user's response from shared cache; no-cache prevents personal responses from being written to shared cache.

**Exercise 5.** Does a directive condition receiving value `0` activate?

*Hint:* No. A condition activates when at least one parameter is non-empty and different from the string `0`.

**Exercise 6.** Does `proxy_cache_bypass` delete old cache entries?

*Hint:* No. It only skips reading cache for the current request; purge/invalidation is a separate mechanism.

**Exercise 7.** Upstream returns `X-Private: 1`, and Nginx uses `proxy_no_cache $upstream_http_x_private`. Why is request-based bypass still needed in some cases?

*Hint:* Response headers exist only after calling upstream. A cache HIT can be served before Nginx ever sees that header.

**Exercise 8.** Why is the default cache key unsafe for personal responses depending on cookies?

*Hint:* Cookies are not automatically part of the default cache key; multiple users can share one key if the URL is the same.

**Exercise 9.** Request sends `Cache-Control: no-cache` yet still receives HIT. What should be checked?

*Hint:* Verify map/header conditions and `proxy_cache_bypass`; do not assume Nginx automatically bypasses every request merely because Cache-Control is present.

**Exercise 10.** Why should `Cache-Control`, `Set-Cookie`, and `Vary` not be ignored via `proxy_ignore_headers` just to increase the cache hit ratio?

*Hint:* Doing so can cause private responses, cookie-bearing responses, or non-shareable responses to be cached, creating data leaks or wrong representations.

**Exercise 11.** When is using only `proxy_no_cache` sufficient?

*Hint:* When the request is still allowed to read cache and you only need to prevent storing the response just fetched from upstream. You must be certain a prior cache HIT cannot return wrong data.

**Exercise 12.** The lab shows a bypassed request receiving `origin-request=2`, yet the next anonymous request receives `origin-request=1`. Explain.

*Hint:* The bypassed request called origin, yet no-cache prevented storing the new response; the old cache entry was not purged, so the next anonymous request still HIT the old entry.

## 15. Deployment Checklist and Conclusion

- [ ] Confirm the location enables the right `proxy_cache` and references the right cache zone.
- [ ] Define explicitly which requests may read cache and which responses may be stored.
- [ ] Use `proxy_cache_bypass` for requests not permitted to use existing cache entries.
- [ ] Use `proxy_no_cache` for upstream responses not permitted to be written to cache.
- [ ] Pair both conditions for requests with Authorization, session cookies, or personal data.
- [ ] Set accurate Cache-Control at origin: `public` for shareable content; `private`/`no-store` for personal data as required.
- [ ] Inspect cache keys; do not assume cookies or Authorization are automatically included in the default key.
- [ ] Use `map` in the `http` context to build clear conditions; check empty variables and value `0`.
- [ ] Do not use `proxy_ignore_headers` to ignore upstream cache policies without fully assessing impact.
- [ ] Do not confuse bypass with purge/invalidation; define separately how to delete or version cache entries.
- [ ] Observe `$upstream_cache_status`, origin logs, and response headers during testing.
- [ ] Check cache directory, worker permissions, TTL, and size limits.
- [ ] Run `nginx -t` before reloading; test normal, bypass, credentialed, and cache HIT requests.

**Conclusion:** `proxy_cache_bypass` controls whether Nginx may retrieve a response from cache for the current request; `proxy_no_cache` controls whether a response received from upstream may be stored in cache. Using only bypass can still write a new response; using only no-cache can still return an existing cache HIT. When requests carry credentials or responses depend on the user, both directives are generally needed to block both the read and write paths, while the origin must emit Cache-Control accurately reflecting the data. Bypass does not delete old entries, and the default cache key does not automatically isolate sessions/cookies. Verify policies using cache status and repeated requests prior to deployment.

### Official References

- [NGINX — ngx_http_proxy_module: `proxy_cache_bypass`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_bypass): conditions to skip cache lookup.
- [NGINX — ngx_http_proxy_module: `proxy_no_cache`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_no_cache): conditions not to save responses to cache.
- [NGINX — ngx_http_proxy_module: `proxy_cache_path`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): cache zone, metadata, size, and inactive time.
- [NGINX — ngx_http_proxy_module: `proxy_cache_key`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_key): how to define cache keys.
- [NGINX — ngx_http_proxy_module: `proxy_ignore_headers`](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ignore_headers): response headers controlling proxy cache.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): semantics of `Cache-Control`, shared cache, `private`, `no-cache`, and `no-store`.
