# Revalidating Content with proxy_cache_revalidate

In the **NETWORK_PROXY_NGINX** module, Nginx can store responses from the backend in proxy cache to reduce latency and the number of requests sent to the application. When a cache entry's freshness time expires, Nginx needs to determine whether the stored representation still matches the current content at the backend.

The **proxy_cache_revalidate on;** directive enables revalidating expired cache entries via conditional requests. Nginx uses validators stored from the prior response to send **If-None-Match** and/or **If-Modified-Since** to upstream:

- If content has not changed, the backend returns **304 Not Modified**. Nginx retains the cached body, updates metadata/freshness appropriately, and can serve that body to the client.
- If content has changed, the backend returns **200 OK** with the new representation. Nginx updates the cache entry with the new response.
- If the backend errors or times out, whether an old response can be served depends on a separate stale policy.

This mechanism fits public content that changes periodically, such as catalogs, article lists, product metadata, manifests, or documentation. Nginx still verifies freshness, yet avoids re-downloading the entire response body when the backend confirms content is unchanged.

This lesson focuses on **expired cache entry lifecycles, ETag, Last-Modified, conditional requests, 304/200 responses, and how to observe revalidation**. Content connects to **proxy_cache**, upstream, cache keys, Cache-Control, logging, timeouts, and reverse proxy operations.

After this lesson, you will be able to:

- Explain why expired cache entries need revalidation.
- Distinguish freshness lifetime from validators.
- Describe ETag and Last-Modified, and how they are used in conditional requests.
- Configure **proxy_cache_revalidate on;** in the right context.
- Explain the flow of **If-None-Match**, **If-Modified-Since**, **304 Not Modified**, and **200 OK**.
- Distinguish revalidation between Nginx and upstream from conditional requests between client and Nginx.
- Combine revalidation with **Cache-Control**, **proxy_cache_valid**, **proxy_cache_lock**, and stale policies.
- Observe **REVALIDATED**, **EXPIRED**, **HIT**, upstream status, and latency.
- Identify unstable validators, wrong Last-Modified timestamps, wrong cache keys, and personalized responses.
- Build an Nginx lab with a backend emitting ETag/Last-Modified to test both unchanged and modified content.

## 1. Why Revalidate Cache?

A cache entry involves two distinct concepts:

- **Freshness:** how long a response is permitted to be reused without asking upstream.
- **Validator:** information used to ask upstream whether the stored representation still corresponds to current content.

For example, the backend returns a catalog:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT

{"items":[{"id":42,"name":"Keyboard"}]}
```

Nginx caches the response. Within 60 seconds of freshness, matching requests can be served from cache. When the entry expires, Nginx asks the backend whether the catalog changed.

Without revalidation enabled, Nginx typically must send a request fetching a new representation from upstream once the cache entry goes stale. Even if the backend still has the exact same content, the entire body may have to be transferred again.

When enabled:

```nginx
proxy_cache_revalidate on;
```

Nginx can send conditional requests based on stored validators. The backend returns 304 if content is unchanged; the cached old body continues to be used.

### 1.1. Processing flow

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx proxy cache
    participant B as Backend
    C->>N: GET /catalog
    Note over N: Cache entry expired
    N->>B: GET + If-None-Match / If-Modified-Since
    alt Representation unchanged
        B-->>N: 304 Not Modified + headers
        Note over N: Keep cached body, update metadata
        N-->>C: 200 + old cached body
    else Representation changed
        B-->>N: 200 OK + new body + validators
        Note over N: Replace cache entry with new response
        N-->>C: 200 + new body
    end
```

The diagram shows a client request to a cacheable URL. The client does not necessarily see the 304 response from upstream. Once Nginx holds the cached body, Nginx can return the full response to the client after upstream confirms 304.

### 1.2. Revalidation is not unconditional refreshing

Revalidation does not mean Nginx re-downloads the body on every request. The goal is querying upstream with validators:

- Unchanged → 304, reuse cached body.
- Changed → 200, receive new body.
- No validator → cannot conditionally validate with that validator; upstream may have to send the full representation.
- Backend error → handled via timeout/error/stale policy, never automatically treating stale data as indefinitely valid.

### 1.3. Revalidation does not replace caching

**proxy_cache_revalidate** matters only when the location uses a cache zone. It does not create a cache path, enable **proxy_cache**, determine cache keys, or set freshness lifetimes on its own.

Configuration needs a cache zone and a location using that zone:

```nginx
proxy_cache_path /var/cache/nginx/public
    keys_zone=public_cache:20m;

server {
    location /catalog/ {
        proxy_cache public_cache;
        proxy_cache_revalidate on;
        proxy_pass http://catalog_backend;
    }
}
```

The response must also satisfy Nginx caching conditions and have an appropriate freshness policy.

## 2. Freshness and Validators Are Two Different Things

Freshness answers: **can the cache entry still be used immediately without asking upstream?**

Validators answer: **if the entry is stale, can the backend confirm the stored content is still accurate?**

| Concept | Example | Role |
|---|---|---|
| Freshness lifetime | Cache-Control: max-age=60 | Duration response stays fresh |
| Shared-cache freshness | Cache-Control: s-maxage=300 | Freshness for shared caches per HTTP semantics |
| Nginx fallback TTL | proxy_cache_valid 200 5m | Cache duration by status when needed |
| ETag | "catalog-v42" | Validator identifying representation |
| Last-Modified | HTTP date | Validator by modification timestamp |
| Conditional request | If-None-Match, If-Modified-Since | Asks upstream whether content changed |
| 304 | 304 Not Modified | Confirms representation unchanged |
| 200 | 200 OK with body | Supplies new representation |

An entry may still exist on disk yet be stale. Stale does not mean the cache file was deleted; it only means the entry can no longer be served as fresh without checking per policy.

### 2.1. Fresh entry: no revalidation needed

Suppose a response has:

```http
Cache-Control: public, max-age=30
ETag: "v1"
```

During the freshness window, Nginx can return HIT without sending a request to the backend. **proxy_cache_revalidate on;** does not turn every HIT into an upstream call.

### 2.2. Stale entry: eligible for revalidation

After 30 seconds, freshness expires. If an ETag or Last-Modified was stored and revalidation is enabled, Nginx can send validators upstream to check whether content is still current.

### 2.3. Inactive is not freshness

In **proxy_cache_path**, **inactive** defines how long a cache entry goes unaccessed before the cache manager can evict it. It is not a response TTL and does not replace max-age, s-maxage, or proxy_cache_valid.

```nginx
proxy_cache_path /var/cache/nginx/public
    keys_zone=public_cache:20m
    inactive=1h
    max_size=2g;
```

A response may expire freshness after 30 seconds while the entry remains available for revalidation. Conversely, an entry unaccessed for an hour can be evicted per the inactive policy even if validators remain useful.

## 3. ETag: Validator by Representation

**ETag (Entity Tag)** is a validator generated by the origin server to identify a version of a representation. An ETag is typically an opaque string in a response header:

```http
ETag: "catalog-v42"
```

Clients/proxies do not need to understand what internal meaning the string encodes. They send the validator back in conditional requests.

### 3.1. ETag changes when content changes

| Representation | ETag |
|---|---|
| Catalog version 42 | "catalog-v42" |
| Catalog version 43 | "catalog-v43" |
| Catalog version 44 | "catalog-v44" |

When Nginx has stored "catalog-v42", it can send:

```http
If-None-Match: "catalog-v42"
```

If the backend currently has a representation matching that ETag, it returns 304. If the current ETag is "catalog-v43", the backend returns 200 with new content and a new ETag.

### 3.2. Strong ETag and weak ETag

Strong ETag example:

```http
ETag: "abc123"
```

Weak ETag example:

```http
ETag: W/"abc123"
```

A strong validator indicates representations match under strong comparison rules. A weak validator allows two representations to be treated as semantically equivalent even if not byte-for-byte identical.

For GET/HEAD and If-None-Match, HTTP uses weak comparison per conditional GET semantics. The backend must generate validators consistent with the representation; do not arbitrarily strip the W/ prefix or compare strings haphazardly.

### 3.3. ETags must remain stable across requests

The backend should not generate random ETags per request if the representation has not changed. If ETags change continuously:

- Conditional requests rarely match.
- The backend must keep sending full 200 bodies.
- Revalidation loses effectiveness.
- Post-revalidation cache hit efficiency drops.

ETags can be derived from a content hash, revision number, or object version, as long as they change precisely when the representation changes and remain stable when content is unchanged.

### 3.4. ETags must reflect representation variants

If responses vary by Accept-Encoding, language, or another representation dimension, the validator must correspond to that representation. The backend needs to emit accurate Vary headers and generate ETags with consistent semantics.

```http
Vary: Accept-Encoding
ETag: "catalog-gzip-v42"
```

Do not arbitrarily reuse the same validator across representations with differing content if doing so causes conditional responses to validate the wrong data.

## 4. Last-Modified: Validator by Timestamp

The backend can return:

```http
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

When the cache entry goes stale, Nginx can send:

```http
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

The backend compares the current modification time against the validator timestamp:

- If the representation has not been modified since that time, return 304.
- If modified, return 200 with new body and new Last-Modified.

### 4.1. Time precision

HTTP-date generally has one-second resolution. Two changes occurring within the same second can be difficult to distinguish using Last-Modified alone. Thus, for frequently changing content or when finer validation is required, ETag is typically more helpful.

### 4.2. Clocks and timestamps

Last-Modified should reflect a reasonable modification time. If the backend has clock skew, future timestamps, or unchanging mtimes, conditional validation can behave unexpectedly.

Common issues:

- Multiple backends have skewed clocks.
- Files change while timestamps remain unchanged.
- Deploys preserve mtime despite content changes.
- Backend clocks jump backward or forward.
- Timestamp resolution is coarser than data change frequency.

Use NTP/time synchronization across nodes and test timestamps after deployments.

### 4.3. Last-Modified is not cache expiration time

Last-Modified describes when a representation was modified at the origin. It does not set TTL. Freshness is governed by Cache-Control, Expires, or other cache policies.

Do not use Last-Modified in place of max-age or proxy_cache_valid.

## 5. Conditional Requests: If-None-Match and If-Modified-Since

When revalidating, Nginx uses validators saved in the cache entry to send conditional requests to upstream.

### 5.1. If-None-Match

If the cache entry has an ETag:

```http
If-None-Match: "catalog-v42"
```

The backend compares the validator against the current representation. If matching per HTTP semantics for GET/HEAD, the backend can return 304.

### 5.2. If-Modified-Since

If the cache entry has Last-Modified:

```http
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

The backend checks whether the content has been modified after that timestamp. If not, return 304.

### 5.3. When both ETag and Last-Modified are present

The backend may send both validators in the response:

```http
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

Nginx can use both If-None-Match and If-Modified-Since when revalidating. Under HTTP semantics, when If-None-Match is present, it takes precedence over If-Modified-Since when evaluating conditional GET/HEAD. The backend must evaluate conditions properly instead of returning 304 based solely on one header while ignoring the higher-precedence validator.

### 5.4. Conditional requests send no body on 304

A GET with conditional headers is still a GET. If the backend confirms the representation is unchanged, the 304 response carries no new response body. Nginx reuses the previously stored body.

This saves bandwidth between Nginx and upstream, especially for large responses.

### 5.5. 304 is not an error

304 Not Modified is a successful result of a conditional request. It is neither a normal URL-changing redirect nor an error response.

In Nginx logs, you may see upstream status 304 while the final status returned to the client is 200 with the cached body. That is normal when Nginx revalidates a cache entry.

## 6. Configuring proxy_cache_revalidate

Directive:

```nginx
proxy_cache_revalidate on;
```

- Context: http, server, location.
- Values: on or off.
- Default: off.
- Available since Nginx 1.5.7.

This directive enables conditional revalidation for expired cache entries. It does not replace proxy_cache and helps only when responses are stored with validators such as ETag or Last-Modified.

### 6.1. Minimal configuration

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:20m
        max_size=2g
        inactive=1h
        use_temp_path=off;

    upstream catalog_backend {
        server 10.20.0.11:8080;
    }

    server {
        listen 80;
        server_name catalog.example.test;

        location /catalog/ {
            proxy_cache catalog_cache;
            proxy_cache_revalidate on;
            proxy_cache_valid 200 30s;
            proxy_pass http://catalog_backend;
        }
    }
}
```

This is an illustrative configuration. Production needs suitable cache keys, logging, TLS, upstream security, and bypass/no-cache policies for non-shareable requests.

### 6.2. Freshness supplied by the backend

The backend can return:

```http
Cache-Control: public, max-age=30
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

Nginx uses appropriate freshness from upstream. Once expired, with proxy_cache_revalidate on, Nginx can send validators.

### 6.3. Freshness set by Nginx

If upstream omits appropriate freshness headers, duration can be set by status:

```nginx
proxy_cache_valid 200 30s;
proxy_cache_revalidate on;
```

proxy_cache_valid does not create ETag or Last-Modified. If the backend supplies no validator, Nginx has no basis for conditional validation on that response and must fetch a new response normally upon staleness.

### 6.4. Do not cache responses forbidden from storage

Nginx by default does not cache responses with certain directives/headers such as Cache-Control: private, no-cache, no-store, Set-Cookie, or Vary: * per proxy cache rules.

HTTP no-cache semantically permits storage while requiring revalidation before reuse; however, Nginx proxy cache by default does not store responses bearing the no-cache directive. Do not assume merely enabling proxy_cache_revalidate on makes Nginx store all no-cache responses.

Do not disable Cache-Control, Set-Cookie, or Vary with proxy_ignore_headers just to force caching. Doing so can break personal data boundaries.

## 7. How Does the Backend Handle 304 and 200?

The backend generates validators and decides whether a representation has changed.

### 7.1. Initial response: 200

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Content-Length: 42

{"version":42,"items":["keyboard","mouse"]}
```

Nginx stores status, headers, body, and required metadata for the cache entry.

### 7.2. Conditional request: unchanged content

Nginx sends:

```http
GET /catalog HTTP/1.1
If-None-Match: "catalog-v42"
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

The backend still has the same representation and returns:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=30
```

Nginx retains the old body, updates metadata appropriately, and can return the body to the client. Upstream does not need to re-send the JSON body.

### 7.3. Conditional request: changed content

If the catalog changes, the backend returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "catalog-v43"
Last-Modified: Wed, 02 Dec 2026 11:30:00 GMT
Content-Length: 48

{"version":43,"items":["keyboard","mouse","stand"]}
```

Nginx updates the cache entry with the new response. Subsequent requests within the freshness period can HIT and receive version 43.

### 7.4. 304 must match valid validators

The backend must not return 304 to every conditional request without comparing validators. If content changed yet the backend still returns 304, Nginx keeps using the old body and users receive stale data longer than expected.

If ETag or Last-Modified is generated incorrectly, revalidation can confirm the wrong representation. Testing backend validator logic is just as important as enabling the Nginx directive.

### 7.5. Metadata headers in 304

304 carries no body yet can carry metadata needed to update the cache, such as ETag, Cache-Control, Expires, Date, and related headers per HTTP semantics. The backend must emit valid 304 responses.

Do not assume Nginx automatically knows the new TTL if the backend omits freshness metadata or no fallback policy exists.

## 8. Upstream 304 vs. Client-Facing Responses

There are two distinct conditional relationships:

1. **Nginx ↔ upstream:** Nginx asks the backend whether the stored cache entry is still current.
2. **Client ↔ Nginx:** a client can send validators to ask Nginx whether the representation the client previously received has changed.

Do not conflate these two loops.

### 8.1. Revalidation between Nginx and upstream

Nginx uses validators in cache metadata to send If-None-Match or If-Modified-Since. The backend returns 304 or 200. Nginx updates the cache entry.

### 8.2. Client conditional requests

A browser can send:

```http
If-None-Match: "catalog-v42"
```

to ask the proxy/origin whether the representation the client already holds is still current. Nginx can handle conditional responses per HTTP semantics based on existing responses/cache or forward requests per configuration.

That is the validator held by the client, not necessarily the validator Nginx uses to revalidate cache. Do not assume a client request header is proof that Nginx revalidated upstream.

### 8.3. Why might a client receive 304 while upstream also uses 304?

A client holding its own cached copy can receive 304 from Nginx to continue using its local copy. Meanwhile, Nginx may also have just revalidated its cache entry with upstream.

Conversely, if the client sends no conditional header and Nginx successfully revalidated upstream, Nginx typically returns the full response from cache to the client. Inspect actual access logs and responses for final status codes.

## 9. Cache Status and Logs to Verify Revalidation

The $upstream_cache_status variable supplies cache status. When an expired cache entry is confirmed valid by a successful conditional request, status is typically REVALIDATED.

```nginx
http {
    log_format cache_revalidate
        'time="$time_iso8601" '
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/cache-revalidate.log cache_revalidate;
}
```

### 9.1. Statuses to recognize

| Status | Interpretation |
|---|---|
| MISS | No matching cache entry; request fetches response from upstream |
| HIT | Response served from fresh cache |
| EXPIRED | Cache entry expired and needs re-handling with upstream |
| REVALIDATED | Upstream confirmed cache entry still valid, typically via 304 |
| BYPASS | Request skipped cache lookup per configured conditions |
| STALE | Old response served per stale policy |
| UPDATING | May serve stale response during cache update |
| - | No applicable cache status or cache not used |

Exact values should be cross-checked against version and actual scenario. Do not infer from the status name alone that the backend returned 304; inspect $upstream_status.

### 9.2. Final status and upstream status differ

Example of a successful revalidation:

```text
status=200 cache="REVALIDATED" upstream_status="304"
```

Meaning:

- Upstream returned 304 because representation did not change.
- Nginx used the stored cached body.
- Client received HTTP 200 with the full representation.

This is the expected result. Do not treat upstream status 304 as an error.

### 9.3. Response changed

Example:

```text
status=200 cache="EXPIRED" upstream_status="200"
```

Entry went stale, backend returned a new representation via 200, and Nginx updated the cache. Cache status can depend on flow details; confirm via body/ETag and verify the next request produces HIT.

### 9.4. Not seeing REVALIDATED

Possible reasons:

- Entry has not gone stale yet so requests are HIT.
- Response lacks ETag/Last-Modified.
- proxy_cache_revalidate is not enabled in the effective location.
- Requests are bypassing cache.
- Response is not cached due to Cache-Control, Set-Cookie, or Vary.
- Cache key changed so Nginx created a new entry instead of revalidating the old one.
- Backend does not return 304 even when validators match.
- Entry was evicted from cache due to inactive/eviction.

### 9.5. Controlled logging

Do not log tokens, cookies, Authorization, or bodies just to verify revalidation. Logging cache status, upstream status, peer, request ID, and latency usually suffices to trace the flow.

## 10. Combining Revalidation with Cache Lock

When an entry expires and multiple concurrent requests arrive, many requests may try to revalidate the same cache key simultaneously. This creates a load spike on the backend.

proxy_cache_lock helps limit concurrent upstream requests creating/updating a cache entry:

```nginx
location /catalog/ {
    proxy_cache catalog_cache;
    proxy_cache_revalidate on;

    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;

    proxy_pass http://catalog_backend;
}
```

### 10.1. Cache lock does not replace revalidation

- proxy_cache_revalidate controls how stale entries are checked via conditional requests.
- proxy_cache_lock coordinates multiple requests needing the same cache key to avoid duplicate upstream requests.

The two directives solve different problems and can work together.

### 10.2. Lock timeout and age

proxy_cache_lock_timeout limits how long a request waits for the cache lock. Once exceeded, the request may be allowed upstream per directive behavior; that response is not necessarily used to update the cache the way the lock-holding request does.

proxy_cache_lock_age limits how long one request can hold responsibility for creating a cache entry before Nginx lets another request attempt an update. Tune values based on actual backend response times.

Do not set timeouts too low if the backend legitimately has slow responses; nor too high if clients require low latency.

### 10.3. Cache lock and stale serving

Stale policies can be combined so some requests keep receiving the old copy during updates:

```nginx
proxy_cache_lock on;
proxy_cache_background_update on;
proxy_cache_use_stale updating;
```

Understand freshness and stale-content risks clearly. Use only for public responses tolerant of staleness; do not apply arbitrarily to accounts, balances, payments, or access permissions.

## 11. Revalidation and Stale-on-Error Are Separate Policies

Revalidation asks the backend whether the stored response is still accurate. Stale-on-error decides whether Nginx is permitted to serve an old response when upstream fails.

```nginx
proxy_cache_revalidate on;

proxy_cache_use_stale
    error
    timeout
    updating
    http_500
    http_502
    http_503
    http_504;
```

### 11.1. Backend returns 304

This confirms content is unchanged. Nginx uses the old cached body and updates metadata.

### 11.2. Backend returns 200

New content is returned and replaces the old cache entry.

### 11.3. Backend times out or connection fails

Revalidation cannot complete. Nginx can return the stale response if the stale policy allows and the cache entry still exists. Without stale permission or an entry, the request may receive a gateway error.

### 11.4. Backend returns 500/503

Stale policy can permit serving an old response under declared conditions. This is an availability/freshness decision, not a successful revalidation outcome.

### 11.5. Do not use stale for data requiring immediate accuracy

Financial data, balances, access permissions, high-accuracy inventory, or transaction states should not receive stale data merely to avoid 502 errors. Classify by business impact.

## 12. Cache-Control and proxy_cache_valid

Revalidation occurs only after a cache entry is stored and later becomes stale. Therefore, set freshness accurately.

### 12.1. Cache-Control from upstream

```http
Cache-Control: public, max-age=60
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

Nginx uses appropriate freshness directives from upstream. Upon expiration, with proxy_cache_revalidate on, Nginx can send validators.

### 12.2. s-maxage for shared cache

```http
Cache-Control: public, max-age=30, s-maxage=120
```

Under HTTP semantics, s-maxage applies to shared caches. When designing, distinguish browser freshness from shared proxy cache freshness, and verify behavior on your running Nginx version/config.

### 12.3. proxy_cache_valid as fallback

```nginx
proxy_cache_valid 200 30s;
proxy_cache_revalidate on;
```

This sets cache duration by status when no higher-precedence freshness information exists. It does not generate validators. For effective revalidation, the backend still needs to emit ETag or Last-Modified.

### 12.4. Setting TTL too short

A 1-second TTL can cause constant revalidation, raising backend request rates. If content changes every few minutes, a TTL of tens of seconds or minutes may fit better.

### 12.5. Setting TTL too long

Too long a TTL allows data to sit stale for long periods before revalidation runs. Revalidation begins only after an entry expires freshness; it does not check for changes while the entry remains fresh.

Choose TTL based on freshness requirements and backend cost, not solely on wanting fewer requests.

## 13. Cases Where Revalidation Is Ineffective

### 13.1. Backend sends no validators

If the response lacks ETag or Last-Modified, Nginx has no corresponding validator to send. When the cache entry expires, upstream normally has to return a fresh representation.

Solution: add validators at the backend if representation versions can be reliably determined.

### 13.2. ETag changes on every request

A backend generating random/time-now ETags on every GET causes every conditional request to appear changed. Nginx continuously downloads 200 bodies.

Solution: bind ETags to representation version/content, not request processing time.

### 13.3. Last-Modified fails to update

A file or database record changes yet Last-Modified stays the same. The backend may return 304 while actual content changed.

Solution: manage modification timestamps accurately, sync clocks, and prefer ETag when higher precision is required.

### 13.4. Cache-Control prevents Nginx from storing

Responses with private, no-cache, no-store, Set-Cookie, or Vary: * may not be cached by Nginx by default. With no stored entry, there is nothing to revalidate.

Solution: determine whether the response is truly public; fix cache policies at the backend instead of broadly ignoring headers.

### 13.5. Unstable cache keys

If the cache key varies by an unnecessary request header, Nginx keeps creating new entries and never reuses old ones.

Conversely, if the key omits host, tenant, query, or representation dimensions, wrong responses may be served. Keys must be both stable and accurately partitioned.

### 13.6. Cache entry evicted

If an entry is dropped due to inactive, max_size, disk pressure, or cleanup, subsequent requests become MISS instead of revalidating. This is not a validator bug.

### 13.7. Backend fails to implement conditional semantics properly

The backend may ignore If-None-Match, compare Last-Modified inaccurately, or return 304 erroneously. Test the backend directly with curl before blaming Nginx.

## 14. Production Reference Configuration

The example below illustrates a public catalog route. The backend emits ETag/Last-Modified and cache policies; Nginx enables revalidation, cache locking, and status logging.

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:50m
        max_size=5g
        inactive=2h
        use_temp_path=off;

    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    upstream catalog_backend {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
    }

    log_format catalog_cache
        'time="$time_iso8601" '
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'response_time="$upstream_response_time" '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        http2 on;
        server_name catalog.example.test;

        ssl_certificate /etc/nginx/tls/catalog/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/catalog/privkey.pem;

        access_log /var/log/nginx/catalog-cache.log catalog_cache;

        location /catalog/ {
            proxy_cache catalog_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_revalidate on;
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 60s;
            proxy_cache_min_uses 1;

            proxy_cache_lock on;
            proxy_cache_lock_timeout 5s;
            proxy_cache_lock_age 10s;

            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_pass http://catalog_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /account/ {
            proxy_cache off;
            proxy_set_header Host $host;
            proxy_pass http://catalog_backend;
            add_header Cache-Control "private, no-store" always;
        }
    }
}
```

### 14.1. Why are cached routes restricted?

Only /catalog/ has shared cache enabled. /account/ disables caching. Do not enable server-wide caching and hope every new route carries accurate response headers.

### 14.2. Why bypass both Cookie and Authorization?

Even a route named public can return personalized content if the backend uses sessions/tokens. Bypassing both lookup and storage for requests with cookies/authorization is a conservative policy. Relax only when backend owners prove responses do not depend on those credentials.

### 14.3. Why preserve Cache-Control from the backend?

The backend understands business data and can vary cache policy per object. Nginx should respect cacheability/freshness headers unless a clearly designed and reviewed cache contract dictates otherwise.

### 14.4. Do not cache personal responses merely because they have an ETag

An ETag does not turn a private response into a public one. A profile with an ETag can still contain personal data. Revalidation verifies representation, not authorization.

## 15. Lab: Nginx Revalidating ETag and Last-Modified

This lab sets up a small Python backend emitting ETag and Last-Modified based on file contents. Nginx caches the response for a few seconds and revalidates when the entry goes stale.

**Objectives:**

- Initial request receives 200 from backend and creates a cache entry.
- Immediate follow-up request gets HIT without calling backend.
- After TTL expires, Nginx sends If-None-Match/If-Modified-Since.
- If the file is unchanged, backend returns 304 and Nginx retains cached body.
- If the file changed, backend returns 200 with new body and validators.
- Access logs show cache status and upstream status.

**Requirements:** Linux lab with Nginx proxy cache, Python 3, and curl. Use loopback, frontend port 18080, backend port 19000, and directory /tmp/nginx-revalidate-lab. Do not use production Nginx PIDs, cache paths, or ports.

### 15.1. Create directory and content

```bash
mkdir -p /tmp/nginx-revalidate-lab/backend
mkdir -p /tmp/nginx-revalidate-lab/cache
mkdir -p /tmp/nginx-revalidate-lab/logs

cat > /tmp/nginx-revalidate-lab/backend/catalog.txt <<'EOF'
Catalog version 1
Keyboard
Mouse
EOF
```

This content is public test data containing no personal information.

### 15.2. Create the Python backend with ETag and Last-Modified

Save `/tmp/nginx-revalidate-lab/backend.py`:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from email.utils import formatdate, parsedate_to_datetime
from hashlib import sha256
from datetime import timezone
import time

ROOT = Path("/tmp/nginx-revalidate-lab/backend")
FILE = ROOT / "catalog.txt"

class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.handle_catalog(send_body=False)

    def do_GET(self):
        self.handle_catalog(send_body=True)

    def handle_catalog(self, send_body):
        if self.path.split("?", 1)[0] != "/catalog.txt":
            self.send_error(404)
            return

        body = FILE.read_bytes()
        stat = FILE.stat()

        etag = '"' + sha256(body).hexdigest() + '"'
        last_modified = formatdate(stat.st_mtime, usegmt=True)

        inm = self.headers.get("If-None-Match")
        ims = self.headers.get("If-Modified-Since")

        not_modified = False

        if inm is not None:
            candidates = [item.strip() for item in inm.split(",")]
            not_modified = "*" in candidates or etag in candidates
        elif ims is not None:
            try:
                since = parsedate_to_datetime(ims)
                modified = parsedate_to_datetime(last_modified)
                if since.tzinfo is None:
                    since = since.replace(tzinfo=timezone.utc)
                not_modified = modified <= since
            except (TypeError, ValueError, OverflowError):
                not_modified = False

        print(
            time.strftime("%Y-%m-%d %H:%M:%S"),
            self.command,
            self.path,
            "If-None-Match=" + str(inm),
            "If-Modified-Since=" + str(ims),
            "result=" + ("304" if not_modified else "200"),
            flush=True,
        )

        if not_modified:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Last-Modified", last_modified)
            self.send_header("Cache-Control", "public, max-age=5")
            self.end_headers()
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", etag)
        self.send_header("Last-Modified", last_modified)
        self.send_header("Cache-Control", "public, max-age=5")
        self.end_headers()

        if send_body:
            self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("backend:", fmt % args, flush=True)

HTTPServer(("127.0.0.1", 19000), Handler).serve_forever()
```

The backend uses SHA-256 of the body to produce a stable ETag. Last-Modified comes from the file's mtime. When body is unchanged, validators remain constant; when the file changes, ETag changes and mtime is typically updated.

This is an illustrative lab server and does not implement all production ETag/HTTP conditional rules (such as weak validators, complex multiple entity tags, and all methods). Use basic GET/HEAD to observe revalidation.

### 15.3. Run the backend

Open a dedicated terminal:

```bash
python3 /tmp/nginx-revalidate-lab/backend.py
```

The backend binds strictly to 127.0.0.1:19000. Keep the terminal open to watch request logs and conditional headers.

### 15.4. Configure Nginx

Save `/tmp/nginx-revalidate-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-revalidate-lab/nginx.pid;
error_log /tmp/nginx-revalidate-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    proxy_cache_path /tmp/nginx-revalidate-lab/cache
        levels=1:2
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    upstream validator_backend {
        server 127.0.0.1:19000;
    }

    log_format revalidate_lab
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /tmp/nginx-revalidate-lab/logs/access.log revalidate_lab;

    server {
        listen 127.0.0.1:18080;
        server_name revalidate-lab.local;

        location = /catalog.txt {
            proxy_cache lab_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_revalidate on;
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 5s;
            proxy_cache_lock on;

            proxy_pass http://validator_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

The backend sends Cache-Control: public, max-age=5, giving responses a 5-second freshness. proxy_cache_revalidate on enables Nginx to re-query the backend when the entry goes stale.

### 15.5. Validate and start lab Nginx

```bash
nginx -t \
  -c /tmp/nginx-revalidate-lab/nginx.conf \
  -p /tmp/nginx-revalidate-lab/
```

If configuration is valid and the loopback port is free:

```bash
nginx \
  -c /tmp/nginx-revalidate-lab/nginx.conf \
  -p /tmp/nginx-revalidate-lab/
```

nginx -t only validates syntax; it does not start the instance. Use the exact -c and -p flags when starting/reloading/stopping to avoid affecting production Nginx.

### 15.6. First request: MISS and 200

```bash
curl -i http://127.0.0.1:18080/catalog.txt
```

Expected results:

- Client receives HTTP 200.
- X-Cache-Status header shows MISS.
- Body is Catalog version 1.
- Response has ETag, Last-Modified, and Cache-Control.
- Backend log records GET request with no conditional validators.

### 15.7. Immediate follow-up request: HIT

```bash
curl -i http://127.0.0.1:18080/catalog.txt
```

Within the 5-second freshness window, expected result is HIT. Backend receives no additional request for the same cache key.

### 15.8. Wait for freshness expiry and revalidate

Wait longer than 5 seconds:

```bash
sleep 6
curl -i http://127.0.0.1:18080/catalog.txt
```

If the file has not changed:

- Nginx sends a conditional request to the backend.
- Backend logs show If-None-Match and/or If-Modified-Since.
- Backend returns 304.
- Nginx keeps the old cached body.
- Client still receives Catalog version 1 content.
- Access log typically shows cache status REVALIDATED and upstream status 304.

This is the key test confirming proxy_cache_revalidate works.

### 15.9. Modify backend content

In another terminal, update the file:

```bash
cat > /tmp/nginx-revalidate-lab/backend/catalog.txt <<'EOF'
Catalog version 2
Keyboard
Mouse
Monitor
EOF
```

Wait for the old entry's freshness to expire:

```bash
sleep 6
curl -i http://127.0.0.1:18080/catalog.txt
```

The new ETag differs from the old ETag. The backend returns 200 with version 2 body. Nginx replaces the cache entry with the new representation.

The next request within the freshness period can be HIT and return version 2.

### 15.10. Cross-check backend logs

Observe the Python terminal. A typical sequence of results:

```text
GET /catalog.txt If-None-Match=None If-Modified-Since=None result=200
GET /catalog.txt If-None-Match="..." If-Modified-Since=... result=304
GET /catalog.txt If-None-Match="..." If-Modified-Since=... result=200
```

Meaning:

- First call: no cache entry yet, so fetched 200 body.
- Second call after expiry while content unchanged: validator matched so backend returned 304.
- Subsequent call after file changed: old validator mismatched, backend returned 200 with new body.

Actual output may differ in header order or whether Nginx sends one/both validators depending on available validators.

### 15.11. Read Nginx access logs

```bash
tail -n 30 /tmp/nginx-revalidate-lab/logs/access.log
```

Compare:

- status: final status sent to client.
- cache: cache status.
- upstream_status: status returned by backend.
- upstream_time: upstream exchange time.

A successful revalidation can show status=200, cache="REVALIDATED", and upstream_status="304".

### 15.12. Disable revalidation temporarily to compare

In a copy of the lab config, change:

```nginx
proxy_cache_revalidate off;
```

Run nginx -t, reload the exact lab instance, clear lab cache or use a fresh cache key, then repeat the test. When the entry goes stale, Nginx must fetch a new response rather than using conditional revalidation via this mechanism; the backend may return 200 with body even though content did not change.

Restore proxy_cache_revalidate on; after comparing. Never modify production configs for this experiment.

### 15.13. Stop the lab

Stop the exact Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-revalidate-lab/nginx.conf \
  -p /tmp/nginx-revalidate-lab/
```

Terminate the Python backend in the lab terminal. Confirm both processes stopped before cleaning cache/files. Do not use the default stop command to stop production Nginx.

## 16. Diagnosing Revalidation Errors

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| Stale cache always re-downloads 200 body | Backend lacks validators or does not support conditional GET | Check ETag/Last-Modified and backend logs |
| Never see REVALIDATED | Entry not yet stale, bypassed, no validators, or non-cacheable response | Cache status, TTL, headers, key |
| Backend returns 304 yet Nginx does not use old body | No matching cache entry or flow is not cache revalidation | Check MISS/HIT, cache key, upstream status |
| Backend returns 304 even though content changed | Buggy ETag/Last-Modified logic | Test validators directly, check deploy/mtime |
| ETag changes constantly despite unchanged body | ETag generated randomly or per request | Use stable representation-based hash/version |
| Last-Modified is in the future | Clock skew or wrong timestamp | Sync time, inspect backend |
| Last-Modified unchanged after deploy | Deploy preserved mtime or backend did not update metadata | Check file/database timestamps, ETag |
| Always MISS | Cache key varies, cache zone error, or non-cacheable response | Log key dimensions, headers, permissions |
| Always BYPASS | Bypass condition always true | Log map variables and request headers |
| Private response gets REVALIDATED | Personal route entered shared cache | Disable caching, bypass Cookie/Auth, check Cache-Control |
| Upstream timeout during revalidation | Slow backend or network failure | Connect/read timeouts, upstream health, stale policy |
| Stale unused on backend error | Stale conditions not enabled or no entry exists | proxy_cache_use_stale, cache state |
| Cache HIT yet data outdated | Entry still fresh or invalidation/versioning not triggered | TTL, cache key, deploy/version |
| 304 has unexpected TTL | Backend did not send appropriate freshness metadata | Cache-Control/Expires/X-Accel-Expires in 304 |
| Client receives unexpected 304 | Client sent conditional headers or response semantics at client-facing layer | Inspect request/response headers and status |
| REVALIDATED yet client gets wrong old body | Backend validator confirmed erroneously or key lacks dimension | Backend validator, Vary, host/tenant/query |
| Cache entry becomes MISS after a while | Entry hit inactive eviction, max_size cleanup, or disk pressure | Cache path, inactive, disk/manager logs |

### 16.1. Test the backend directly with curl

Send an initial request to obtain the ETag:

```bash
curl -i http://127.0.0.1:19000/catalog.txt
```

Copy the ETag from the response and send a conditional request:

```bash
curl -i \
  -H 'If-None-Match: "etag-from-first-response"' \
  http://127.0.0.1:19000/catalog.txt
```

If content is unchanged, the backend should return 304. If it still returns 200, inspect the conditional request implementation. Replace the illustrative value with the real ETag received from the first call.

### 16.2. Test Last-Modified directly

```bash
curl -i \
  -H 'If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT' \
  http://127.0.0.1:19000/catalog.txt
```

Use the exact Last-Modified from the backend response, not an assumed date. If content has not changed since that timestamp, the backend can return 304.

### 16.3. Inspect effective Nginx configuration

```bash
nginx -T
```

Confirm:

- proxy_cache is enabled in the effective location.
- proxy_cache_revalidate on; is applied.
- Cache key is stable.
- No proxy_cache_bypass is always true.
- No proxy_no_cache prevents storing responses.
- Responses are not excluded by Cache-Control/Set-Cookie/Vary.
- proxy_ignore_headers does not unintentionally disable backend policies.

nginx -T output can contain internal hostnames, credentials, or secrets; share only within trusted scopes and redact sensitive info.

## 17. Practice Exercises with Answers

### Exercise 1. Freshness and validator

A response has Cache-Control: max-age=60 and ETag: "v1". How do the two headers' roles differ?

**Answer:** max-age defines freshness lifetime; ETag is a validator used to ask the backend whether the representation still matches that version once the cache entry goes stale.

### Exercise 2. Cache HIT

A second request arrives after 10 seconds with a 60-second TTL. Does Nginx need to revalidate?

**Answer:** No. The entry is still fresh and can return HIT. proxy_cache_revalidate on; matters only when a stale entry needs revalidation.

### Exercise 3. Upstream 304

Nginx sends If-None-Match: "v1" and the backend returns 304. Which body is sent to the client?

**Answer:** Nginx sends the body already stored in the cache entry; upstream does not need to send a new body.

### Exercise 4. Upstream 200

The backend receives an old validator yet content has changed. What must it return?

**Answer:** Return 200 along with the new representation and new validator. Nginx updates the cache entry.

### Exercise 5. Missing ETag and Last-Modified

Can proxy_cache_revalidate on; generate validators by itself?

**Answer:** No. Nginx needs validators saved from the upstream response. Without ETag/Last-Modified, conditional validation based on those two validators cannot happen.

### Exercise 6. Random ETag

The backend generates a random ETag on every GET even when the body is unchanged. Outcome?

**Answer:** Validators do not match, so the backend usually has to return 200 and the body again. Revalidation saves no bandwidth. ETags must remain stable per representation.

### Exercise 7. Last-Modified and precision

Two changes happen within the same second. Might Last-Modified fail to distinguish them?

**Answer:** Possibly. HTTP-date generally has one-second resolution. ETag is usually better when precise version/content validation is required.

### Exercise 8. Is 304 an error?

Upstream status log shows 304. Is the backend failing?

**Answer:** No. 304 is the successful result of conditional GET/HEAD when the representation has not changed.

### Exercise 9. Client status 200, upstream status 304

Why do the two statuses differ?

**Answer:** Upstream confirmed the old cached body remains valid with 304; Nginx uses the stored body and can return a full 200 response to a client that sent no conditional request.

### Exercise 10. No-cache

The backend returns Cache-Control: no-cache. Does enabling proxy_cache_revalidate on; automatically make Nginx store that response?

**Answer:** Do not assume so. Nginx proxy cache by default does not cache responses with Cache-Control no-cache. Design an appropriate caching policy without ignoring headers just to force storage.

### Exercise 11. Set-Cookie

A response has an ETag yet also contains Set-Cookie. Can it be placed in shared cache by default?

**Answer:** No. Nginx does not cache responses with Set-Cookie by default. ETag does not turn a personal response into public content.

### Exercise 12. Wrong cache key

Two tenants share a URI yet have different content. Cache key contains only URI. Risk?

**Answer:** Cross-tenant cache leakage. Separate tenants using a verified dimension or bypass shared cache for private data.

### Exercise 13. Cache lock

Many concurrent requests revalidate one entry simultaneously. Which directive reduces duplicate upstream requests?

**Answer:** proxy_cache_lock on; alongside appropriate timeout/age.

### Exercise 14. Backend timeout

Revalidation gets no response due to a backend timeout. Does proxy_cache_revalidate automatically permit serving stale?

**Answer:** No. Stale-on-error is a separate policy configured via proxy_cache_use_stale and its corresponding conditions.

### Exercise 15. Response changed yet ETag remained old

The backend changed the body while keeping the same ETag. What can Nginx end up doing?

**Answer:** The backend can erroneously return 304 when comparing that ETag, causing Nginx to keep serving the old body. This is a backend validator bug.

### Exercise 16. Entry evicted

A cache entry was deleted by inactive/max_size. Can Nginx revalidate that entry?

**Answer:** No. There is no cached body/metadata left to revalidate; the request becomes MISS and must fetch a new response.

### Exercise 17. s-maxage

A response has max-age=30, s-maxage=120. What do the two values distinguish?

**Answer:** max-age applies normal freshness for private caches; s-maxage targets shared caches per HTTP semantics. Verify policies at each cache layer.

### Exercise 18. Revalidation and authorization

A profile has a valid ETag. Should it be shared-cached and then revalidated?

**Answer:** Not by default. Validators only verify representations; they do not authenticate users. Profiles need bypass/disabled shared cache and private/no-store policies.

## 18. proxy_cache_revalidate Deployment Checklist

### Cache and Freshness

- [ ] Cache zone declared with proxy_cache_path.
- [ ] Effective location enables proxy_cache.
- [ ] proxy_cache_revalidate on; placed in the right context.
- [ ] Freshness defined via Cache-Control/Expires or proxy_cache_valid.
- [ ] Distinguished TTL from inactive.
- [ ] Cache key is stable and separates host/query/representation properly.
- [ ] Responses are genuinely permitted to be stored per backend/Nginx policies.

### Validators and Backend

- [ ] Backend emits stable ETag or accurate Last-Modified.
- [ ] Validators change when representations change.
- [ ] Backend handles If-None-Match properly.
- [ ] Backend handles If-Modified-Since properly.
- [ ] When unchanged, backend returns valid 304 without body.
- [ ] When changed, backend returns 200 with new body and validators.
- [ ] 304 carries metadata needed to update freshness.
- [ ] Backend clocks synchronized if using Last-Modified.

### Data Protection

- [ ] Private/account/payment routes do not use shared cache.
- [ ] Requests with Cookie/Authorization are bypassed and not stored per policy.
- [ ] Private, no-store, Set-Cookie, and Vary: * responses are handled properly.
- [ ] proxy_ignore_headers is not used arbitrarily to disable cache protections.
- [ ] ETag is not treated as authorization.
- [ ] Stale permitted only for data tolerant of staleness.

### Operations and Testing

- [ ] Tested MISS then HIT before TTL expires.
- [ ] Tested stale entry and upstream 304.
- [ ] Tested modified content and upstream 200.
- [ ] Observed REVALIDATED, upstream_status=304, and client response body.
- [ ] Tested backend without validators.
- [ ] Tested backend timeout and stale policy if used.
- [ ] Cache lock tuned to actual concurrency/latency.
- [ ] Logs include cache status, upstream status, peer, and latency.
- [ ] Sensitive tokens/cookies/bodies are not logged.
- [ ] Ran nginx -t and reloaded the right instance.
- [ ] Verified actual responses after changes.

## 19. Summary

**proxy_cache_revalidate on;** enables Nginx to revalidate freshness-expired cache entries via conditional requests to upstream. ETag is sent via If-None-Match; Last-Modified is sent via If-Modified-Since. When the backend returns 304, Nginx keeps the cached body and updates metadata. When the backend returns 200, Nginx replaces the cache entry with the new representation.

Revalidation does not enable caching by itself, generate validators, or replace freshness policies. You need proxy_cache, an accurate cache key, an appropriate TTL, and a backend emitting stable validators. proxy_cache_lock helps limit concurrent updates to a single key; proxy_cache_use_stale is a separate policy for backend error or updating scenarios.

Do not confuse upstream 304 with an HTTP error or a client-facing 304. Logs can show upstream status 304 while Nginx returns 200 with the cached body to the client. Nor should you treat ETag as personal data protection: responses dependent on user, cookie, token, or tenant still need shared cache bypassed/disabled.

A solid deployment tests both branches: **when content is unchanged, upstream confirms 304 and Nginx uses the old body; when content changes, upstream returns 200 and the cache updates**. Monitor cache status, upstream status, validators, and real bodies to prove revalidation works properly.

## References

- [NGINX — ngx_http_proxy_module: proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate)
- [NGINX — ngx_http_proxy_module: proxy_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache)
- [NGINX — ngx_http_proxy_module: proxy_cache_valid](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_valid)
- [NGINX — ngx_http_proxy_module: proxy_cache_lock](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_lock)
- [NGINX — ngx_http_proxy_module: proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale)
- [RFC 9110 — HTTP Semantics: Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
