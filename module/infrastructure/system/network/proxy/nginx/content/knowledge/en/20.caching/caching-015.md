# Checking for Cache Poisoning, Domain Mixing, and User Data Mixing Risks

Nginx's proxy cache stores upstream responses to serve subsequent requests faster. Caching works properly when every request sharing a cache key can safely receive the exact same response throughout the storage window. If a response actually depends on Host, tenant, cookies, Authorization, forwarded headers, or another parameter—yet the cache key fails to distinguish that input—the cache can serve content to the wrong recipient. Attackers can exploit this mismatch to poison the cache, causing other users to receive links, redirects, content, or data not meant for them.

This lesson belongs to the **Caching** chapter of the **NETWORK_PROXY_NGINX** module. You will inspect cache keys and response-altering inputs, isolate virtual hosts, handle Host and forwarded headers via allowlists, separate public data from per-user data, and test poisoning and cache collision scenarios.

After this lesson, you will be able to:
- Explain cache poisoning and cache collision in a reverse proxy.
- Analyze Nginx's default cache key and identify when Host or request variants are missing.
- Distinguish `$host`, `$http_host`, `$server_name`, and `$proxy_host`.
- Detect unkeyed inputs omitted from the cache key that still influence the response.
- Normalize Host and forwarded headers via allowlists before forwarding to the backend.
- Identify risks of mixing tenants, users, schemes, paths, queries, and HTTP methods.
- Design cache keys consistent with how the backend processes requests.
- Build a test matrix proving responses are not mixed across domains or identities.

## 1. What Are Cache Poisoning and Cache Collision?

### 1.1. Cache collision

Cache collision occurs when two semantically distinct requests produce the same cache key. For example, two domains proxy to the same upstream group with the same URI:

~~~http
GET /offers HTTP/1.1
Host: shop-a.example.test
~~~

~~~http
GET /offers HTTP/1.1
Host: shop-b.example.test
~~~

If the two domains' responses differ while the cache key relies solely on scheme, upstream host, and URI, both responses can share a single cache entry. Users visiting shop B could receive shop A's page.

### 1.2. Cache poisoning

Cache poisoning is when a request causes the cache to store unsafe or context-mismatched content, which other users' requests subsequently receive. The poisoning input is typically a header, query parameter, path, or host that the backend uses to generate the response, while the cache key fails to represent that input.

For example, the backend uses `X-Forwarded-Host` to build absolute links:

~~~http
GET /reset-password HTTP/1.1
Host: app.example.test
X-Forwarded-Host: attacker.example
~~~

If Nginx forwards the client-supplied header verbatim and the backend builds links from that header, the response can contain links pointing to an attacker-controlled domain. If that response is cached under a key containing only the canonical domain and URI, other users can receive the poisoned link.

### 1.3. Cache poisoning differs from cache deception

- **Poisoning:** an attacker causes the cache to store a manipulated response, and others receive that content.
- **Deception:** an attacker causes a URL containing non-public data to be mistaken for a cacheable resource, such as an account path resembling a static file.
- **Collision:** two distinct requests map to the same cache key; collision can lead to poisoning or data leakage.

All three stem from disagreements between cache and application over URLs, headers, identity, or response scope. Never enable caching merely because an endpoint returns HTTP 200 or has a static-looking file extension.

### 1.4. Core invariant

For every cache entry, ensure:

1. The cache key distinguishes all inputs capable of altering the response; or
2. Inputs omitted from the key have been normalized/stripped and can no longer affect the response; or
3. Identity-dependent requests/responses are bypassed or excluded from shared cache storage.

If you cannot prove one of these conditions, disable caching on that endpoint until the response contract is clear.

## 2. Understanding Nginx's Default Cache Key

### 2.1. Default components

When using `proxy_cache`, Nginx's default cache key is:

~~~nginx
$scheme$proxy_host$request_uri
~~~

Meaning:
- `$scheme`: request scheme such as `http` or `https`.
- `$proxy_host`: host and port of the proxy_pass/upstream target per configuration.
- `$request_uri`: original request URI, including path and query string.

Easily missed point: `$proxy_host` describes the proxy target, not the hostname the user sent to the virtual host. If multiple domains proxy to the same upstream name and share a cache zone, the default cache key may fail to separate content by external domain.

For instance, two server blocks both using `proxy_pass http://catalog_backend;` and the same URI `/offers` can share identical default key components even if each domain returns different branding or content.

### 2.2. When must client hostname be added?

If the response depends on the public domain accessed by the user, the cache key must include a validated/normalized hostname. Example:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

This separates responses by scheme, host, and URI. However, `$host` still derives from request info when Nginx resolves the host; virtual hosts must be controlled and disallowed Hosts rejected. Do not arbitrarily add host to the key and assume all poisoning is solved.

### 2.3. Why not use $http_host mechanically?

- `$http_host` reflects the request's Host header and can include ports or arbitrary client-sent values.
- `$host` is the host value Nginx derives from the request line/Host header, falling back to server name; generally more appropriate for routing/keys after validating hosts.
- `$server_name` is the configured server name of the handling server block; useful for canonicalizing aliases to one virtual host, yet may not accurately represent individual hostnames if one server block serves multiple aliases.
- `$proxy_host` is the hostname/port of the upstream target, not the public hostname accessed by the client.

No variable validates domains on its own. An allowlist of `server_name`/default server plus a canonical host map determines which domains are accepted.

### 2.4. Cache keys must reflect content, not every header

Do not include all request headers in the key. That spawns excessive cache variants, drops the hit ratio, and risks putting sensitive data into cache paths or logs. Include only data dimensions verified to alter the response, such as:
- Scheme if HTTP and HTTPS yield different content or redirects.
- Canonical host if multiple domains have differing content.
- URI with query string if queries affect results.
- Locale or API version if it is public content cacheable per controlled variant.

For Authorization, session cookies, tenant identity, or access permissions, the safe default is bypassing lookup and avoiding storage, as covered in the authenticated-request exclusion lesson.

## 3. Domain Mixing Across Virtual Hosts

### 3.1. Example of two domains sharing an upstream

~~~nginx
proxy_cache_path /var/cache/nginx/shared
    keys_zone=shared_cache:50m
    max_size=1g
    inactive=30m;

upstream catalog_backend {
    server 10.70.0.21:8080;
}

server {
    listen 443 ssl;
    server_name shop-a.example.test shop-b.example.test;

    location / {
        proxy_pass http://catalog_backend;
        proxy_cache shared_cache;
        proxy_cache_valid 200 5m;
    }
}
~~~

This example shows a single server block serving two aliases and one upstream. If the application uses Host to choose branding or tenant, the two domains return different content. The default cache key may fail to separate them because the upstream target is identical.

### 3.2. Separating cache by canonical host

Use `map` in the `http` context to map allowed domains to canonical names:

~~~nginx
http {
    map $host $canonical_cache_host {
        default "";
        shop-a.example.test shop-a.example.test;
        shop-b.example.test shop-b.example.test;
        www.shop-a.example.test shop-a.example.test;
    }
}
~~~

Then use the canonical variable in the cache key:

~~~nginx
proxy_cache_key "$scheme|$canonical_cache_host|$request_uri";
~~~

This separates responses by scheme, host, and URI. Two aliases of the same site can share a canonical host if they genuinely serve identical content. Two different tenants must have different canonical values.

### 3.3. Rejecting disallowed Hosts

The map returns an empty string for Hosts outside the allowlist. Inside the server block, you can reject requests lacking a canonical host:

~~~nginx
if ($canonical_cache_host = "") {
    return 444;
}
~~~

`if` is used here strictly to `return`. Simultaneously configure a default server on the listener to handle hostnames not matching `server_name`; never let unidentified requests fall into a cached virtual host. With HTTPS, the default server also needs appropriate TLS configuration to handle handshakes and requests per deployment policy.

Another way to organize this is a dedicated server block with `listen ... default_server` and `server_name _;` to close connections or return errors for unrecognized Hosts. `server_name _;` is merely a non-special dummy name; default behavior comes from the `default_server` flag on listen.

### 3.4. Use canonical host for both key and upstream

If the backend selects tenants by Host, send the validated value rather than forwarding an arbitrary Host:

~~~nginx
proxy_set_header Host $canonical_cache_host;
proxy_set_header X-Forwarded-Host $canonical_cache_host;
~~~

When the backend generates absolute URLs or redirects, the Host/forwarded host it receives must be a valid domain. The same canonical host should be used consistently in both the cache key and upstream requests. If the cache key uses domain A while the backend processes under domain B—or vice versa—collisions can still occur.

Do not canonicalize two distinct domains to one value merely because they resolve to the same IP. Merge aliases only when content, permissions, cookies, and tenant policies are identical.

## 4. Forwarded Headers and Unkeyed Inputs

### 4.1. Why are forwarded headers dangerous?

Backends or frameworks may use the following headers to build URLs, redirects, cookies, or content:

- `X-Forwarded-Host`
- `X-Forwarded-Proto`
- `X-Forwarded-Port`
- `Forwarded`
- `X-Forwarded-Prefix`
- `X-Original-URL`
- `X-Rewrite-URL`

If a client sends one of these headers and Nginx forwards it untouched to the backend, the backend may trust an untrusted value. If the response depends on that header while the cache key omits that input, an attacker can generate an abnormal response and cause other users to receive it.

For example, the backend uses `X-Forwarded-Proto` to generate `https://...` or `http://...` redirects. If the proxy forwards a client-controlled value, responses can get the wrong scheme. Similarly, `X-Forwarded-Prefix` can cause asset or callback URLs to be generated with attacker-chosen paths.

### 4.2. Overwrite headers with Nginx-verified values

For a public virtual host with a canonical host, proxy config can reset headers:

~~~nginx
proxy_set_header Host              $canonical_cache_host;
proxy_set_header X-Forwarded-Host  $canonical_cache_host;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Port  $server_port;
proxy_set_header X-Forwarded-For   $remote_addr;
proxy_set_header Forwarded         "";
proxy_set_header X-Original-URL    "";
proxy_set_header X-Rewrite-URL     "";
~~~

Unneeded headers are cleared from upstream requests using empty strings. Keep only headers the backend genuinely needs and derive them from values determined by a trusted proxy.

At an edge receiving direct client requests, this example sets `X-Forwarded-For` to `$remote_addr` to avoid preserving client-spoofed chains. If Nginx sits behind a load balancer, configure the real IP module strictly with trusted proxy CIDRs; after resolving the real client address, pass the processed value to the backend. Never pick arbitrary elements from X-Forwarded-For as client identity.

### 4.3. Do not trust forwarded headers from the Internet

Do not use `$http_x_forwarded_host`, `$http_x_forwarded_proto`, or `$http_forwarded` as sources of truth in cache keys or upstream routing if requests arrive directly from clients. Those headers are trustworthy only when controlled by a preceding proxy within a defined trust boundary and Nginx verifies requests actually come from that proxy.

If a load balancer/CDN sits in front, determine precisely which headers it overwrites, which it appends, which IP ranges are trusted, and how requests bypassing the CDN are handled. Never treat a header's name as proof of origin.

### 4.4. Unkeyed inputs

An **unkeyed input** is an input that influences the response yet is unrepresented in the cache key or cache variant. Examples:
- Host/forwarded host used to build absolute URLs.
- Locale header altering response language.
- Header selecting tenant or API version.
- Origin header altering content or CORS responses.
- Query parameter read by the backend yet stripped from the cache key.
- Cookie or identity changing account data.

When uncovering an unkeyed input, do not rush to dump the entire value into the key. Decide whether that response should be cached at all. For identity, session cookies, and permissions, bypass/no-cache is generally safer. For locale or public variants with a finite value set, you can canonicalize and include the variant in the key once tested.

## 5. Query String, Path, and Method Must Be Consistent

### 5.1. Keep query strings in the cache key

`$request_uri` includes path and query string. If you write a custom key using `$uri` and omit args, two requests can collide:

~~~http
GET /search?q=nginx HTTP/1.1
~~~

~~~http
GET /search?q=apache HTTP/1.1
~~~

If the backend returns different results yet the key uses only `$uri`, the second request can receive the first request's search results.

Example key preserving queries:

~~~nginx
proxy_cache_key "$scheme|$canonical_cache_host|$request_uri";
~~~

If certain query parameters must be dropped under a cache contract, prove the backend also ignores them and that parameter order/duplicates are handled consistently. Do not strip queries solely to raise hit ratios before knowing how the application uses them.

### 5.2. Query normalization and parameter pollution

Two URIs can be treated equivalently or differently by the backend depending on framework:

~~~text
/search?a=1&b=2
/search?b=2&a=1
/search?a=1&a=2
/search?a=2
~~~

Do not automatically sort or merge query parameters in the cache key if upstream still distinguishes order or repeated values. Conversely, if the proxy canonicalizes yet the backend does not canonicalize identically, cache poisoning can occur.

Check:
- Are query parameters order-sensitive?
- Are repeated parameters handled by first value, last value, or all values?
- At which layer are `%2F`, `%2e`, `+` signs, and Unicode characters decoded?
- Does the backend ignore unknown parameters or still use them?
- Do cache and backend share identical canonicalization rules?

### 5.3. Path normalization

Nginx provides `$uri` normalized during processing, while `$request_uri` keeps the original request URI including args. Paths containing duplicate slashes, dot segments, or percent-encoding can be normalized differently between proxy and backend.

Do not mix a canonical path in the cache key with a differently forwarded upstream path without verifying. If the application has multiple alias paths for one resource, establish one clear canonical rule, redirect, or normalize consistently at the same layer.

### 5.4. HTTP method and request body

Nginx proxy cache by default caches only GET and HEAD. Do not enable caching for POST or other methods merely to improve performance. POST can carry a body altering results while the body is absent from the default cache key. If another method must be cached, design idempotency semantics, a key representing all body/inputs, and protections; normally leave data-modifying methods uncached.

~~~nginx
proxy_cache_methods GET HEAD;
~~~

This configuration restricts cache scope to GET/HEAD. It does not replace checking whether the endpoint is truly public and whether responses depend on identity.

## 6. Separating Cache by User and Tenant

### 6.1. Personal data must not use shared cache

URLs such as `/profile`, `/orders`, `/billing`, or `/settings` normally return data by session or Authorization. Do not try to cache them by adding tokens into the cache key. The safe approach is disabling shared cache on private locations:

~~~nginx
location ^~ /private/ {
    proxy_cache off;
    proxy_pass http://application_backend;
}
~~~

If a URL under a public namespace can return different content based on credentials, credentialed requests must bypass lookup and corresponding responses must not be stored. Use both `proxy_cache_bypass` and `proxy_no_cache` as covered in the login-exclusion lesson.

### 6.2. Tenant headers must be authenticated

Some applications select tenants via a header such as `X-Tenant-ID`. If clients can arbitrarily set that header and the backend uses it to pick data, caching risks mixing tenants or granting unauthorized tenant access.

Do not directly use an arbitrary header as a cache key or upstream identity. First authenticate the tenant at the gateway/backend, establish trusted header sources, and strip client-sent headers if needed. For private per-tenant data, prefer cache off or bypass/no-cache for authenticated requests.

If content is genuinely public per tenant and the tenant is verified, you can canonicalize the tenant into a finite value set and place it in the key:

~~~nginx
map $http_x_tenant_id $public_tenant {
    default "";
    tenant-a tenant-a;
    tenant-b tenant-b;
}

proxy_cache_key "$scheme|$canonical_cache_host|$public_tenant|$request_uri";
~~~

This example fits only when the tenant ID is verified prior to cache lookup or supplied strictly by a trusted proxy. Map only constrains values; it does not authenticate the sender's permissions. If tenant is derived from a token or session, do not use a client-sent value directly to select cache entries. If `$public_tenant` is empty, reject the request or bypass and prevent storage; never let all invalid tenants share a key with an empty tenant segment.

### 6.3. Locale and public variants

Locale can be a valid cache variant if content does not depend on users:

~~~nginx
map $http_accept_language $public_locale {
    default en;
    ~*^vi vi;
    ~*^en en;
}
~~~

You can then add `$public_locale` to the cache key. However, this simple map example only classifies a few Accept-Language values; production apps need language negotiation rules matching the backend. Do not put entire long header strings into the key when only a few locales are supported.

If the backend uses `Vary: Accept-Language`, Nginx handles Vary by default to create cache variants per listed header. Responses with `Vary: *` are not cached by Nginx. Do not configure ignoring Vary if the response actually varies by that header. Even so, Vary does not replace authorization or tenant identity controls.

## 7. Sample Configuration: Host Allowlist and Safe Public Cache

The example below illustrates a cache zone shared across multiple virtual hosts. The cache key includes scheme, canonical host, and URI; requests with Authorization or Cookies are bypassed; responses with Set-Cookie are not stored. Private endpoints disable caching.

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=2g
        inactive=30m
        use_temp_path=off;

    map $host $canonical_cache_host {
        default "";
        app.example.test app.example.test;
        www.example.test app.example.test;
        shop.example.test shop.example.test;
    }

    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }

    upstream public_origin {
        server 10.80.0.21:8080;
        server 10.80.0.22:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.test www.example.test;

        ssl_certificate     /etc/nginx/tls/app.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app.key;

        if ($canonical_cache_host = "") {
            return 444;
        }

        location ^~ /public/ {
            proxy_pass http://public_origin;

            proxy_set_header Host              $canonical_cache_host;
            proxy_set_header X-Forwarded-Host  $canonical_cache_host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Port  $server_port;
            proxy_set_header Forwarded         "";
            proxy_set_header X-Original-URL    "";
            proxy_set_header X-Rewrite-URL     "";

            proxy_cache public_cache;
            proxy_cache_key "$scheme|$canonical_cache_host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 5m;
            proxy_cache_lock on;

            proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
            proxy_no_cache
                $skip_cache_auth
                $skip_cache_cookie
                $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location ^~ /private/ {
            proxy_cache off;
            proxy_pass http://public_origin;
        }

        location ^~ /auth/ {
            proxy_cache off;
            proxy_pass http://public_origin;
        }
    }

    server {
        listen 443 ssl default_server;
        server_name _;
        ssl_certificate     /etc/nginx/tls/default.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/default.key;
        return 444;
    }
}
~~~

Backend addresses, hostnames, and certificate paths are illustrative only. If adding virtual host `shop.example.test`, declare its corresponding server block and certificate; the canonical host map already includes a dedicated value for that domain. The default server must be configured appropriately for the environment's TLS listener.

### 7.1. Why does the cache key use canonical host?

`$canonical_cache_host` accepts only allowlisted values. Two aliases of the same application share one canonical value; domains for different tenants get distinct values. Both the cache key and the Host sent upstream use the exact same value, preventing cases where the cache splits by one domain while the backend processes under another.

### 7.2. Why not add forwarded headers to the key?

The config resets or clears forwarded headers that the backend might use to build responses. Consequently, clients cannot alter content via an unkeyed forwarded header. If the backend needs another forwarded header, determine a trusted value and overwrite it; never forward client input verbatim.

### 7.3. Configuration alone does not make an endpoint public

The `/public/` prefix is merely a URL convention. The backend must still guarantee responses are identical across all users. If responses depend on permissions, authenticated tenants, cookies, or tokens, move the endpoint to a private location or add matching bypass/no-cache conditions.

## 8. Testing Cache Keys and Poisoning Risks

Testing must verify both cache status and actual received body. Use non-sensitive test data and a dedicated lab cache zone.

### 8.1. Comparing two hostnames

Send the same path to two domains with differing content:

~~~bash
curl -i --resolve shop-a.example.test:443:192.0.2.10 \
  https://shop-a.example.test/offers

curl -i --resolve shop-b.example.test:443:192.0.2.10 \
  https://shop-b.example.test/offers
~~~

Replace the illustrative IP with your lab address. Expectations:
- Host A and Host B route to the right virtual hosts.
- Cache key contains canonical host or an equivalent validated host value.
- A's response is never returned to B.
- Repeating each URL can generate separate HITs in the right host variant.

If two aliases are intentionally canonicalized to the same host, verify they genuinely share identical content and access policies.

### 8.2. Testing a Host outside the allowlist

~~~bash
curl -i --resolve attacker.example:443:192.0.2.10 \
  https://attacker.example/offers
~~~

Expectation: the request does not enter a cached virtual host; the default server rejects or closes the connection per configuration. If the default server's certificate does not match the test hostname, the TLS client may fail verification before receiving HTTP response 444; use an appropriate lab certificate and inspect error/access logs to confirm the default server handled the request. Never disable TLS verification to conclude production is safe.

### 8.3. Testing spoofed forwarded headers

~~~bash
curl -i https://app.example.test/public/catalog \
  -H "X-Forwarded-Host: attacker.example" \
  -H "X-Forwarded-Proto: http" \
  -H "Forwarded: host=attacker.example;proto=http"
~~~

Expectations:
- Backend receives only the Nginx-set canonical host and scheme.
- Response contains no absolute URLs or redirects pointing to `attacker.example`.
- Spoofed requests neither create separate cache entries nor poison responses for normal requests.

Inspect backend logs/test endpoints to verify upstream header values. Checking response status alone is insufficient.

### 8.4. Testing different queries and repeated parameters

~~~bash
curl -i "https://app.example.test/public/search?q=nginx"
curl -i "https://app.example.test/public/search?q=apache"
curl -i "https://app.example.test/public/search?a=1&b=2"
curl -i "https://app.example.test/public/search?b=2&a=1"
curl -i "https://app.example.test/public/search?a=1&a=2"
~~~

Expectation: if the backend returns different content, the cache key must also distinguish those requests or the endpoint must bypass caching. If the backend canonicalizes queries, prove the cache and backend rules align.

### 8.5. Testing Authorization, cookies, and tenants

~~~bash
curl -i https://app.example.test/public/catalog \
  -H "Authorization: Bearer test-user-A"

curl -i https://app.example.test/public/catalog \
  -H "Authorization: Bearer test-user-B"

curl -i https://app.example.test/public/catalog \
  -H "Cookie: sessionid=test-session-A"

curl -i https://app.example.test/public/catalog \
  -H "Cookie: sessionid=test-session-B"
~~~

Expectation: requests carrying Authorization or Cookie bypass lookup and responses are not stored. For tenant headers, use backend-verified test tenants; never use fake IDs to assume authorization was tested.

### 8.6. Test matrix

| Variant | Request A | Request B | What Must Be Proven |
|---|---|---|---|
| Host | shop-a | shop-b | Do not share responses if content differs |
| Scheme | HTTP | HTTPS | Key or canonical redirect handled consistently |
| Forwarded host | canonical | attacker-supplied | Backend trusts only proxy-set value |
| Query | q=nginx | q=apache | Differing responses do not collide in key |
| Query order | a=1&b=2 | b=2&a=1 | Cache and backend share canonicalization rules |
| Authorization | user A | user B | Both bypass shared cache |
| Cookie | session A | session B | No mixing of responses across sessions |
| Tenant | tenant A | tenant B | Cache only verified tenant variants or disable cache |
| Unknown Host | allowed | unknown | Invalid hosts cannot enter cacheable vhosts |

After each request pair, repeat requests A and B to inspect HIT/MISS/BYPASS and compare bodies. Cache status is just a signal; the decisive criterion is accurate content and proper sharing scope.

## 9. Safe Logging and Cache Key Observability

You can log cache status, canonicalized host, and URI path to investigate collisions without logging credentials:

~~~nginx
log_format cache_key_audit
    'host="$host" canonical="$canonical_cache_host" '
    'uri="$uri" status=$status '
    'cache="$upstream_cache_status" '
    'upstream="$upstream_addr" '
    'request_time=$request_time';

access_log /var/log/nginx/cache-key-audit.log cache_key_audit;
~~~

Useful fields:
- `$host`: host Nginx used to process the request.
- `$canonical_cache_host`: host after allowlist map.
- `$uri`: normalized URI path without query string.
- `$upstream_cache_status`: HIT, MISS, BYPASS, EXPIRED, STALE, UPDATING, or REVALIDATED.
- `$upstream_addr`: upstream receiving the request when proxied.
- `$status` and `$request_time`: HTTP status and processing time.

Do not log `$http_authorization`, `$http_cookie`, tokens, session IDs, or full request headers. Query strings can contain emails, reset tokens, or personal data; if queries must be logged for debugging, redact sensitive parameters in the app/log pipeline rather than logging raw `$request_uri`.

Cache keys should not be printed to logs if they contain tenant identifiers or sensitive values. Logging sanitized canonical categories or classification flags is safer. Do not use raw cache keys as metric labels, as cardinality can grow unboundedly.

### 9.1. Inspecting live configuration

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and file references. `nginx -T` prints the loaded configuration after includes, helping verify:
- Which server block is the default server.
- Which hostnames belong to each virtual host.
- Which cache zone and cache key apply.
- Which locations enable or disable proxy cache.
- Which headers are overwritten or cleared.
- Whether any `proxy_ignore_headers` or broad cache configs alter policy.

After changes, reload per environment deployment procedures. Do not inspect a single snippet in isolation if other includes or locations can override behavior.

## 10. Troubleshooting Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Domain B receives HTML/branding of Domain A | Cache key missing host or canonical map merges wrong aliases | Compare cache keys, host map, and per-domain responses |
| Request with unknown Host enters cached vhost | Loose default server or server_name Host handling | `nginx -T`, test Host outside allowlist |
| Response has links to attacker domain | Backend trusts client-sent X-Forwarded-Host/Forwarded | Check upstream headers and absolute URLs in body |
| Redirect uses wrong scheme | X-Forwarded-Proto not overwritten by proxy | Check client scheme, TLS termination, and upstream headers |
| Search query A gets query B's results | Cache key omits query string or normalizes wrongly | Compare `$request_uri` and `$uri` in key |
| Repeated-param query yields different content yet shares key | Cache/backend handle duplicate parameters differently | Test query ordering and repeated parameters |
| User A and B receive identical data | Cached private endpoint or missing bypass/no-cache | Check Authorization, cookies, tenant, and location |
| Locales mixed up | Response varies by Accept-Language without variant separation | Check Vary or canonical locale key |
| Single alias creates too many cache entries | Host not canonicalized per alias policy | Audit canonical host map |
| Cache status always MISS | Volatile key, TTL/response headers, or upstream disallows caching | Inspect key inputs, Cache-Control, Set-Cookie, and logs |
| Foreign header has no effect on backend | Nginx already overwrote or cleared the header | Check proxy_set_header configs and backend logs |

If poisoning or data mixing is discovered, act in order:
1. Disable caching on the affected location or enable bypass while investigating.
2. Identify affected cache keys/hosts/variants.
3. Purge cache entries via a controlled mechanism or rotate cache zone/path if needed.
4. Fix host allowlists, forwarded headers, cache keys, and cache scope.
5. Re-test with independent domains, queries, and identities.
6. Audit CDNs, browsers, and other cache layers; fixing Nginx does not delete entries stored elsewhere.

Do not merely purge and re-enable caching with the same policy. Without fixing the underlying collision/unkeyed input, responses can be poisoned again.

## 11. Checklist Before Enabling Shared Cache

1. Are domains restricted via server_name and default server?
2. Does the cache key contain canonical host when responses depend on public hostname?
3. Are aliases merged only when content and access policies are truly identical?
4. Do backends receive Host and forwarded headers explicitly set by Nginx?
5. Can clients pass X-Forwarded-Host, X-Forwarded-Proto, or Forwarded through to the backend?
6. Are there headers influencing responses that are absent from the cache key or Vary?
7. Is the query string retained in the key when the backend uses queries to generate responses?
8. Do cache and backend share identical rules for duplicate queries, encoding, and path normalization?
9. Is caching enabled for methods beyond GET/HEAD? If so, have bodies and idempotency been evaluated?
10. Is per-user/session/tenant data bypassed or set to cache off?
11. Are tenant headers authenticated before use in keys or routing?
12. Are locales or public variants canonicalized to a finite value set?
13. Does the backend emit Vary, Cache-Control, and Set-Cookie with accurate semantics?
14. Are Vary or Cache-Control accidentally ignored via proxy_ignore_headers?
15. Do logs record tokens, cookies, sensitive queries, or raw cache keys?
16. Have two hostnames, two queries, two users, and one invalid Host been tested?
17. Have actual received bodies been inspected after both MISS and HIT?
18. Is there a procedure to purge old cache and audit CDN/browser caches upon detecting poisoning?

## 12. Practice and Self-Check Exercises

1. Distinguish cache poisoning, cache collision, and cache deception.
2. State Nginx proxy cache's default cache key and explain each variable.
3. Why doesn't `$proxy_host` substitute for public hostname in multi-virtual-host systems?
4. Compare `$host`, `$http_host`, `$server_name`, and `$proxy_host`.
5. Two domains proxy to one upstream group with the same URI. When can the default cache key mix content?
6. Write a `proxy_cache_key` containing scheme, canonical host, and request URI.
7. Why is adding the raw Host header to the cache key insufficient to prevent Host poisoning?
8. Design a canonical host allowlist map for two domains and one alias.
9. Configure a default server to reject disallowed Hosts. Why doesn't `server_name _;` alone make a server block the default?
10. Backend builds absolute URLs from X-Forwarded-Host. How can an attacker manipulate responses if the proxy forwards the header verbatim?
11. Write `proxy_set_header` directives to overwrite Host, X-Forwarded-Host, and X-Forwarded-Proto.
12. Why shouldn't `$http_x_forwarded_host` from Internet requests be trusted?
13. Explain unkeyed input and give four examples that can alter responses.
14. Why is `$request_uri` preferable to `$uri` when query strings affect responses?
15. Backend handles `a=1&a=2` differently from `a=2`. What is the risk if the cache key strips queries?
16. Why must proxy and backend canonicalize paths/queries consistently?
17. Why shouldn't proxy caching be enabled for POST just to raise the hit ratio?
18. An application selects tenants via X-Tenant-ID. What authentication and caching policies are required?
19. When can public content be cached per tenant or locale?
20. What does Vary: Accept-Language help with, and why does Vary not replace authorization?
21. Design a test with shop-a and shop-b on the same IP proving caches do not mix.
22. Write a curl test sending a spoofed X-Forwarded-Host and verify the backend does not trust that value.
23. Two different queries receive the same body even though the backend returns differing results. Which cache key components need checking?
24. Reading access logs containing canonical host and upstream_cache_status. How do you spot collisions without logging tokens/cookies?
25. When cache poisoning is discovered, why is purging cache alone without fixing the collision source insufficient?

Upon finishing the lab, record the **input hostname**, **canonical host**, **tested URI/query**, **forwarded headers**, **cache status**, **upstream**, **HTTP status**, and **received body**. Use dummy test credentials and tenants; never record real tokens or session IDs in reports. The goal is to prove every response is cached within the right domain, right public variant, and right sharing scope.
