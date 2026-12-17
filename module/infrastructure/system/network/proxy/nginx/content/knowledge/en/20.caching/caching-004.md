# Cache Keys and the Role of Scheme, Host, URI, and Query String

## 1. Why Does a Cache Need a Precise Identifying Key?

A reverse proxy cache stores responses so they can be returned for equivalent requests without calling the backend again. Before storing or looking up a response, Nginx needs to determine which previous request shares the same cache object as the current request. This identifier is called the **cache key**.

A cache key can be conceptualized as a function:

\[
K = f(\text{scheme}, \text{host}, \text{URI}, \text{query}, \text{other representation dimensions})
\]

If two requests produce the same key, Nginx can share a single cache entry. Therefore, every attribute that can alter the response must be represented in the key or handled via an appropriate cache variation/bypass mechanism.

For example, a website serves two hosts:

- `shop.example.test/products`
- `admin.example.test/products`

Both proxy to an upstream `app_backend`, but the backend returns different interfaces depending on Host. If the cache key only contains the `/products` path, one host's response can be mistakenly served to the other host. This is a semantic cache collision and can become a data leak.

Conversely, if the key contains unnecessary or constantly changing attributes, the cache becomes fragmented: many entries hold identical content, the hit ratio drops, and capacity is wasted.

The goal of this lesson is to design cache keys such that:
- Two requests share an entry only when they can genuinely receive the same representation.
- Important dimensions such as scheme, host, URI, and query string are not omitted.
- Secrets or unnecessary user identifiers are not placed in the key.
- Cache poisoning, cross-host collision, and cache fragmentation are avoided.
- Keys can be verified via logs, response headers, and a request matrix.

## 2. Nginx's Cache Key in Proxy Cache

### 2.1. Default value

With `proxy_cache`, Nginx's default key is:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

The three components mean:

| Component | Meaning |
|---|---|
| `$scheme` | The scheme Nginx is processing, typically `http` or `https` |
| `$proxy_host` | The upstream host and port determined from `proxy_pass` |
| `$request_uri` | The original request URI, including path and query string if present |

For example, the request:

~~~text
https://shop.example.test/products?id=42&lang=vi
~~~

if proxied to `http://catalog_backend`, conceptually generates a key similar to:

~~~text
httpscatalog_backend/products?id=42&lang=vi
~~~

The string above only illustrates variable concatenation; the actual key depends on the upstream host/port resolved from `proxy_pass` configuration and the request's variable values.

An easily missed detail: **the default uses `$proxy_host`, not `$host`**. If multiple virtual hosts proxy to the same upstream name and the backend generates responses based on the client Host, the default key may fail to distinguish those hosts.

### 2.2. A key is the identity of a representation

Treat the cache key as the identity of a reusable response, not merely a URL string for convenient lookup.

Two requests should share the same key only when the response can be shared across all relevant dimensions, such as:
- Same scheme if the backend generates absolute URLs or redirects differently for HTTP/HTTPS.
- Same host if site/tenant or routing depends on Host.
- Same URI and query if path/filter/pagination/locale alters content.
- Same language/compression/format variant if the representation depends on request headers.
- Same public/private status compliant with the cache policy.

Not every header needs to be placed directly in the key. For content negotiation, the `Vary` response header can describe request headers that cause representations to differ. For authentication/cookies, you usually bypass or avoid caching instead of turning tokens into key components.

### 2.3. A cache key is not access control

A cache key distinguishes entries; it does not authenticate users, check permissions, or protect private data on behalf of the backend.

For example, adding `$cookie_session` to the key might create separate entries per session yet still fails to resolve all risks:
- Session tokens can be exposed in logs/debug output or cache metadata.
- Each token creates a separate cache object, increasing cardinality.
- A token may expire while the cache object still exists.
- The backend may return responses dependent on permissions that change over time.
- An unauthenticated request may still create an entry if bypass logic is flawed.

For personal content, account pages, shopping carts, or responses with `Authorization` or session cookies, an explicit caching policy must be defined. Generally, bypass cache for authenticated requests and prevent private/no-store responses from being stored, unless there is a dedicated, verified cache design.

## 3. Scheme: Distinguishing HTTP and HTTPS

### 3.1. Why can scheme alter the response?

The scheme is the protocol part of the URL:
- `http://shop.example.test/item/42`
- `https://shop.example.test/item/42`

Even with the same host, path, and query, the response can differ:
- The backend generates absolute URLs according to scheme.
- The application returns a redirect to HTTP or HTTPS.
- Cookie flags or embedded content depend on HTTPS.
- Security or routing policies differ between the two schemes.

If scheme is omitted from the cache key while the response depends on scheme, a response generated from HTTP could be served to an HTTPS request or vice versa.

### 3.2. $scheme reflects the connection Nginx is handling

When Nginx directly terminates TLS, `$scheme` usually accurately reflects the client request's `http` or `https`.

However, in an architecture like:

~~~text
Browser --HTTPS--> Load balancer --HTTP--> Nginx --HTTP--> Backend
~~~

Nginx receives an HTTP connection from the load balancer, so `$scheme` at Nginx may be `http` even though the client initially used HTTPS. If the backend generates responses based on the external scheme, a cache key based on `$scheme` at Nginx may not represent the original scheme.

In that case:
- Configure the load balancer to send original scheme info under an explicit contract.
- Trust forwarded scheme only from a controlled proxy/load balancer.
- Block or overwrite forwarded headers arbitrarily sent by clients.
- Normalize the trusted scheme before using it in the cache key.
- Test both HTTP and HTTPS end-to-end across the full path.

Do not put a header like `X-Forwarded-Proto` from a client directly into the key if the sender is not verified as trusted. If clients can arbitrarily set that header, they can create bogus cache variants or cause the backend to receive the wrong scheme.

### 3.3. Example: TLS terminated at Nginx

~~~nginx
server {
    listen 80;
    server_name shop.example.test;

    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://catalog_backend;

        proxy_cache catalog_cache;
        proxy_cache_key "$scheme|$host|$request_uri";
    }
}
~~~

In the HTTPS server, `$scheme` is `https`. HTTP requests are redirected before entering the cached location, so the two schemes do not share entries.

This is an illustrative pattern for distinguishing scheme. TLS certificates, cache zones, upstreams, and cache storage policies must be fully declared in a real environment.

## 4. Host: Distinguishing Virtual Host and Upstream Host

### 4.1. Three host variables are not the same

Nginx has several variables that are frequently confused:

| Variable | Meaning | When to Use |
|---|---|---|
| `$host` | Host determined by Nginx from request line/Host header or server name | Distinguishing the virtual host the request targets |
| `$http_host` | Raw `Host` header value received from the client, which may include port or be absent | When original header value is needed; must be handled carefully |
| `$proxy_host` | Host and port of upstream inferred from `proxy_pass` | Identifying upstream in the default key |

Example:

~~~nginx
upstream catalog_backend {
    server 10.10.0.20:8080;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://catalog_backend;
        proxy_set_header Host $host;
    }
}
~~~

For a request to `shop.example.test`, `$host` represents the request host; `$proxy_host` represents the upstream name `catalog_backend` per proxy config. They serve two different purposes.

### 4.2. When multiple virtual hosts share an upstream

Suppose:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache shared_cache;
    }
}

server {
    listen 443 ssl;
    server_name outlet.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache shared_cache;
    }
}
~~~

The backend receives different Host values and returns per-tenant content. If two requests have the same path/query while the key only uses `$scheme$proxy_host$request_uri`, they can collide on the same cache entry because `$proxy_host` is `shared_app`.

How to distinguish hosts:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Now `shop.example.test` and `outlet.example.test` have separate keys. Apply this only if client host is truly a dimension determining the representation; if the application intentionally serves identical content across multiple aliases, a controlled canonical host can be used to intentionally share cache.

### 4.3. Host must be validated at the virtual host

Adding `$host` to the key does not replace `server_name` and default server configuration. An Nginx server receiving an invalid or unexpected Host can still create cache entries under that host if the request is processed.

You should:
- Declare specific `server_name` values for each site.
- Have a default server handle invalid Hosts per policy.
- Do not use overly broad wildcards if the application does not support arbitrary tenants.
- Verify the Host forwarded to the backend has the same meaning as the Host used in the key.
- Do not trust arbitrary `X-Forwarded-Host` if the application uses that header to build URLs or route tenants.

Host poisoning can cause the cache to store redirects, absolute URLs, or content generated from a requester-supplied host. Cache keys must be bound to hosts accepted by the virtual host policy.

`$host` does not include the port in the authority. If the application genuinely creates differing representations by public port, include a validated/canonicalized port in the key. `$http_host` can include the port, but it is a client-sent header value; do not use it directly without validation and handling unknown hosts.

## 5. URI: Original Path, Normalized Path, and Rewrite

### 5.1. $request_uri and $uri differ

| Variable | Content |
|---|---|
| `$request_uri` | Original URI sent by client, including path and query string; unchanged during request processing |
| `$uri` | Current normalized URI without query string; can change via rewrite or internal redirect |
| `$args` | Current query string of the request |
| `$is_args` | `?` if args exist, empty string otherwise |

For example, the client sends:

~~~text
/catalog/../products/42?lang=vi
~~~

Nginx normalizes the URI for location processing; `$uri` can become the normalized path `/products/42`, while `$request_uri` keeps the original URI `/catalog/../products/42?lang=vi`.

If the cache key uses `$request_uri`, different URL spellings can create different keys even though they normalize to the same resource. Using `$uri` can group normalized URIs, but ensure no meaningful response dimension is lost.

### 5.2. Rewrites can change $uri

~~~nginx
location /old-products/ {
    rewrite ^/old-products/(.*)$ /products/$1 last;
}

location /products/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;
    proxy_cache_key "$scheme|$host|$uri$is_args$args";
}
~~~

After an internal redirect, `$uri` is the current path `/products/...`; `$args` retains the current query string if unchanged. A key using `$uri$is_args$args` represents the current path along with the current query string.

This is a design choice. If the response depends on the original URL or rewrites have conditional logic, the key must reflect the exact identity used by the backend. Do not pick `$uri` simply because it is shorter than `$request_uri`.

### 5.3. Avoid accidentally dropping the query string

The configuration:

~~~nginx
proxy_cache_key "$scheme|$host|$uri";
~~~

contains no query string. Because `$uri` lacks args, two requests:

~~~text
/products?category=book
/products?category=hardware
~~~

will share the same key if scheme and host match. If the backend returns different product lists per category, the cache can return the wrong content.

If the query string is meaningful, use `$request_uri` or append `$is_args$args` to the current URI:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

or:

~~~nginx
proxy_cache_key "$scheme|$host|$uri$is_args$args";
~~~

Do not append `$args` after `$request_uri`, as `$request_uri` already includes the query string; doing so duplicates the query and creates unnecessary keys.

## 6. Query String: Every Parameter That Can Affect the Response

### 6.1. Each different query string can be a different cache key

With `$request_uri`, the query string is preserved verbatim in the key. Therefore, the following requests generate different keys:

~~~text
/search?q=nginx&page=1
/search?q=nginx&page=2
/search?q=nginx&lang=vi
/search?q=nginx&lang=en
~~~

This is generally correct if `page`, `lang`, and `q` alter the response.

Do not strip query strings merely to boost the cache hit ratio if the backend uses queries to select content, access permissions, sort order, filters, or data versions.

### 6.2. Parameter ordering can fragment the cache

The following URLs may mean the same thing to the application:

~~~text
/search?q=nginx&lang=vi&page=1
/search?page=1&lang=vi&q=nginx
~~~

However, the URI strings differ, so a key containing `$request_uri` will differ. Nginx does not automatically sort/canonicalize query parameters to map these two URLs to the same key.

If canonicalization is needed:
- Identify the list of meaningful parameters and rules for handling duplicates.
- Normalize in the application or a specialized layer that understands the semantics.
- Preserve encoding, empty values, `+` signs, percent-encoding, and ordering if the backend treats them as meaningful.
- Strip only tracking parameters proven not to affect the response.
- Test requests with repeated parameters and missing values.

Do not use a simple regex to remove query params from `$args` without understanding how Nginx and the backend parse queries. `?id=1&id=2` can be interpreted differently across frameworks.

### 6.3. Tracking queries and business parameters

Some parameters are commonly tracking:
- `utm_source`
- `utm_medium`
- `utm_campaign`
- `gclid`

Some parameters can alter content:
- `page`
- `q`
- `sort`
- `filter`
- `category`
- `locale`
- `currency`
- `format`
- `preview`

There is no universal rule that all `utm_*` are always safe to drop or all other parameters must be kept. Verify whether the backend uses that parameter for redirects, analytics side effects, experiments, locale, personalization, or the response body.

If you want multiple tracking URLs to share one cache entry, construct a canonical cache key by stripping the exact approved set of tracking params while still forwarding requests according to application semantics. Key canonicalization must not alter the response content returned for that request.

### 6.4. Query strings can contain sensitive data

Do not put passwords, access tokens, reset tokens, or personal data in URLs if avoidable. Query strings can appear in:
- Browser history.
- Access logs.
- Reverse proxy logs.
- Monitoring/tracing.
- Cache keys and cache metadata.

If a query contains a token making the response private, bypass caching and handle security in the application. Having a token in the key does not turn the cache into a secure store for authentication data.

## 7. Request Headers and Response Variation

### 7.1. One URL can generate multiple representations

Even identical scheme, host, URI, and query may not suffice to identify a response. The backend may return different representations based on request headers:

- `Accept-Language`: language.
- `Accept`: content format.
- `Accept-Encoding`: gzip/br/identity if supported by the architecture.
- Application-defined tenant or API version header.
- Feature flag or device class header if the backend genuinely uses them to vary the response.

If the backend varies responses by a header yet neither the cache key nor cache variation expresses that dimension, different requests can share a cache entry.

### 7.2. Using Vary when the backend declares the right variant dimension

An HTTP response can send the `Vary` header to indicate which request headers make representations differ. Example:

~~~http
Vary: Accept-Language
~~~

Nginx proxy cache processes `Vary` to store corresponding variants. When the backend returns `Vary: Accept-Language`, requests with different languages create separate variants. If a response has `Vary: *`, it is not cached.

Example configuration:

~~~nginx
location /docs/ {
    proxy_pass http://docs_backend;

    proxy_cache docs_cache;
    proxy_cache_key "$scheme|$host|$request_uri";
}
~~~

The backend must send `Vary: Accept-Language` if the body genuinely changes with that header. You do not need to manually concatenate every header into the key when `Vary` already accurately describes the variation and Nginx processes this header.

### 7.3. gzip and Accept-Encoding

If content is compressed according to `Accept-Encoding`, the response must declare the corresponding variation. With the Nginx gzip module, you can enable:

~~~nginx
gzip on;
gzip_vary on;
~~~

`gzip_vary on` adds `Vary: Accept-Encoding` when appropriate so intermediate caches distinguish compressed and uncompressed representations.

Do not blindly add `$http_accept_encoding` to the key in every configuration. First determine which layer compresses content and whether responses already have accurate `Vary`; creating redundant variants fragments the cache.

### 7.4. Custom headers without Vary

Suppose the backend alters content based on an `X-Tenant` header, but the response does not send `Vary: X-Tenant`. A key containing only scheme/host/URI will not distinguish tenants if requests share the same host.

There are two approaches:
1. Fix the backend to emit `Vary: X-Tenant` accurately per semantics.
2. Normalize the tenant into a controlled variable and include that variable in the cache key.

Illustrative example of the second approach:

~~~nginx
map $http_x_tenant $cache_tenant {
    default "";
    tenant-a tenant-a;
    tenant-b tenant-b;
}

server {
    location /catalog/ {
        proxy_pass http://catalog_backend;
        proxy_cache catalog_cache;
        proxy_cache_key "$scheme|$host|$cache_tenant|$request_uri";
    }
}
~~~

The map accepts only the two listed tenants; other values become an empty string. In a real deployment, requests with invalid tenants must be rejected or bypassed, rather than letting an empty value cause multiple unidentified tenants to share cache. The tenant header must also be authenticated at the backend/gateway; the cache key is not an authentication mechanism.

Place `map` in the `http` context, at the same level as `server`; do not place `map` inside `server` or `location`.

## 8. Cookie, Authorization, and Personal Content

### 8.1. Why shouldn't private responses be cached like public content?

An endpoint can return differing results based on:
- Login cookie.
- Bearer token in `Authorization`.
- User role/permissions.
- Shopping cart or account state.
- Subscription/entitlement.
- Tenant derived from session.

If user A's request creates a cache entry and user B shares the key, private responses can leak. Simply adding a cookie or token to the key does not automatically solve authorization, expiry, invalidation, and cardinality issues.

### 8.2. Bypassing cache for authenticated requests

Example of a cautious policy:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_cache app_cache;
    proxy_cache_key "$scheme|$host|$request_uri";

    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache       $http_authorization $cookie_session;
}
~~~

The two directives have different effects:

| Directive | Effect |
|---|---|
| `proxy_cache_bypass` | Do not read/use cache for requests matching the condition |
| `proxy_no_cache` | Do not save the current response to cache when the condition matches |

Use both so authenticated requests do not receive public cache entries and responses generated from authenticated requests are not written to the shared cache.

`$cookie_session` is an example session cookie name; replace it with the application's actual cookie. If the application uses another cookie name, tokens in other headers, or a custom auth mechanism, update the conditions accordingly.

### 8.3. Respecting Cache-Control and Set-Cookie

The backend may send cache directives such as:
- `Cache-Control: private`
- `Cache-Control: no-store`
- `Cache-Control: no-cache`
- `Set-Cookie`

By default, Nginx proxy cache processes cache-control response headers according to module policy. Do not use `proxy_ignore_headers` to ignore `Cache-Control`, `Set-Cookie`, or `Vary` merely to increase the hit ratio without evaluating security impacts.

If a public endpoint needs caching yet the backend sometimes returns `Set-Cookie`, determine whether that cookie is truly needed and whether the response is shareable. Do not strip cookie headers or force-cache personal responses with a blanket configuration.

### 8.4. Using cache bypass for sensitive endpoints

You can separate public and private locations to keep policies easy to control:

~~~nginx
location /assets/ {
    proxy_pass http://app_backend;
    proxy_cache public_cache;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 10m;
}

location /account/ {
    proxy_pass http://app_backend;
    proxy_cache off;
}
~~~

This is a simple approach if account endpoints should never pass through the proxy cache. For complex applications, identify private routes by API contract and response headers; do not rely solely on path names if public/private endpoints can change.

## 9. Designing Cache Keys with Clear Separation

### 9.1. A common pattern for multi-virtual-host websites

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

This pattern separates by:
- Request scheme at Nginx.
- Host determined by Nginx.
- Original URI with query string.

The delimiter helps operators read logical keys more easily. A cache key is an identifier string; delimiters do not substitute for choosing the right components and do not automatically canonicalize URLs.

### 9.2. Using a canonical host when multiple aliases share identical content

Multiple domain aliases may serve one site and want to share cache. In that case, replace `$host` with a canonical variable mapped from an allowlisted host list:

~~~nginx
map $host $cache_host {
    default "";
    shop.example.test shop.example.test;
    www.shop.example.test shop.example.test;
    outlet.example.test outlet.example.test;
}

server {
    location / {
        proxy_pass http://catalog_backend;
        proxy_cache catalog_cache;
        proxy_cache_key "$scheme|$cache_host|$request_uri";
    }
}
~~~

In this example, `shop.example.test` and `www.shop.example.test` can share a canonical key. `outlet.example.test` retains its own key.

The map does not reject unknown hosts by itself; `default ""` only produces an empty value. The virtual host/default server must still reject or handle disallowed hosts. Do not allow an unknown host to be proxied to the backend and share an empty cache key with valid hosts.

Place `map` in the `http` context, alongside `server` blocks.

### 9.3. When to use $proxy_host in the key?

Keep `$proxy_host` in the key if cache identity is tied to the upstream service and client host does not change the response. For example, an internal API with a single public host or aliases already canonicalized beforehand.

Use `$host` or `$cache_host` when the backend selects tenant/site by client Host and multiple hosts may proxy to one upstream name.

Do not swap `$proxy_host` for `$host` out of habit. Determine which host the backend uses to choose content, redirects, tenants, and absolute URLs.

### 9.4. Should the HTTP method be included in the key?

Nginx proxy cache by default caches only `GET` and `HEAD`; other methods are not cached unless explicitly enabled via `proxy_cache_methods`.

If intentionally caching `POST` or other methods:
- The key needs to distinguish methods using `$request_method`.
- The request body must be considered if the body alters the response.
- Idempotency semantics and request permissions must be established.
- Do not enable general POST caching merely by adding the method to the list.

Example key with method:

~~~nginx
proxy_cache_key "$scheme|$host|$request_method|$request_uri";
~~~

This key still **does not contain the request body**. Two POST requests with the same method/URI yet different bodies can collide on the same key. Cache body-bearing methods only with a complete, tested canonical request identity design; in most websites/APIs, keeping caching limited to GET/HEAD is safer.

### 9.5. Distinguishing query parameters from request body

GET typically passes filters/searches via the query string, so `$request_uri` can distinguish those requests. POST typically passes data in the body; `$request_uri` does not contain the body.

Do not assume a key containing `$request_uri` suffices for every method. If the response depends on the body while the body is unrepresented in the key, cache collision will occur. Standard design is not caching POST or turning operations into GET resources with clear URI/query identities.

## 10. Complete Configuration for Caching by Scheme, Host, and URI

### 10.1. Declaring cache zone and upstream

`proxy_cache_path` is declared in the `http` context. It specifies where cache files are stored and the shared memory zone storing metadata:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=CATALOG:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    upstream catalog_backend {
        server 10.10.0.20:8080;
        server 10.10.0.21:8080;
    }

    # server blocks declared here
}
~~~

Parameter meanings:
- `/var/cache/nginx/catalog`: cache directory on the filesystem; Nginx needs appropriate read/write permissions.
- `levels=1:2`: splits into subdirectories to prevent one directory from holding too many files.
- `keys_zone=CATALOG:100m`: shared memory zone named `CATALOG`, holding cache metadata.
- `max_size=5g`: disk cache size limit enforced by the cache manager.
- `inactive=60m`: entries not accessed within this period may be evicted.
- `use_temp_path=off`: writes temporary files within the same cache tree instead of a separate temp directory.

`inactive` is not the TTL for every response. Freshness duration still depends on `Cache-Control`, `Expires`, `proxy_cache_valid`, and related cache directives.

### 10.2. Virtual host public caching by host

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://catalog_backend;
        proxy_set_header Host $host;

        proxy_cache CATALOG;
        proxy_cache_key "$scheme|$host|$request_uri";
        proxy_cache_valid 200 10m;
        proxy_cache_valid 404 1m;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
~~~

This configuration:
- Selects cache zone `CATALOG`.
- Distinguishes scheme, host, and original URI with query.
- Caches status 200 responses for 10 minutes and 404 for 1 minute per configured rules.
- Adds a header to observe cache status.

`X-Cache-Status` is useful in labs and diagnostics; consider whether to keep this header in public production. TLS certificate and default server configurations must be added per environment.

### 10.3. Two virtual hosts sharing upstream but keeping separate keys

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache CATALOG;
        proxy_cache_key "$scheme|$host|$request_uri";
    }
}

server {
    listen 443 ssl;
    server_name outlet.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache CATALOG;
        proxy_cache_key "$scheme|$host|$request_uri";
    }
}
~~~

Both hosts proxy to `shared_app`, yet each host has its own key. If the backend does not distinguish host and both aliases genuinely serve the same representation, a canonical host can be used to share the cache. This decision must be based on the application's content contract.

## 11. Verifying Cache Keys with Live Requests

### 11.1. Observing MISS and HIT

Suppose Nginx returns the header:

~~~http
X-Cache-Status: MISS
~~~

Send the same request a second time:

~~~http
X-Cache-Status: HIT
~~~

You can test with curl:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1/products?id=42&lang=vi'

curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1/products?id=42&lang=vi'
~~~

The first call is typically `MISS`, and the next can be `HIT` if the response is cacheable, finished writing, not yet expired, and not bypassed. A `MISS` is not necessarily an error; the response may have been declined from caching due to headers or status.

### 11.2. Matrix changing one component at a time

| Attempt | Scheme | Host | URI/query | Expectation when key includes all three |
|---|---|---|---|---|
| A | https | shop.example.test | `/item?id=1` | Entry A |
| B | https | shop.example.test | `/item?id=1` | May HIT A |
| C | http | shop.example.test | `/item?id=1` | Entry distinct from A |
| D | https | outlet.example.test | `/item?id=1` | Entry distinct from A |
| E | https | shop.example.test | `/item?id=2` | Entry distinct from A |
| F | https | shop.example.test | `/item?id=1&lang=vi` | Entry distinct from A |
| G | https | shop.example.test | `/item?lang=vi&id=1` | Different URI; usually a distinct entry |

The matrix assumes the backend allows cacheable requests and responses. If HTTP redirects before reaching the cached location, the HTTP test will observe the redirect rather than a cache entry of HTTPS.

### 11.3. Testing hosts with the same upstream

You can send the same path to two virtual hosts by setting different Host headers:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1/products?id=42'

curl -sS -D - -o /dev/null \
  -H 'Host: outlet.example.test' \
  'http://127.0.0.1/products?id=42'
~~~

If the backend generates differing content per host, the two requests must not share an entry. Inspect both the response body or a known tenant marker, not just `X-Cache-Status`.

### 11.4. Testing scheme and TLS termination

If Nginx terminates TLS directly, test HTTP and HTTPS separately. If TLS terminates at a load balancer, run tests through that load balancer and check which scheme Nginx actually observes.

Do not only check the variable in config; confirm forwarded headers sent by the load balancer are sanitized and only trusted sources can supply them.

### 11.5. Testing query strings

Try:
- Changing a query parameter that alters the response.
- Reordering two parameters.
- Omitting a parameter.
- Sending repeated parameters.
- Sending empty values and percent-encoded characters.
- Sending a tracking query proposed for exclusion from the key.

Compare response bodies and cache status. If two requests yield different content yet the second returns `HIT` from the first entry, the key is missing a representation dimension.

### 11.6. Common cache statuses

| `$upstream_cache_status` | General Meaning |
|---|---|
| `MISS` | No matching entry found; Nginx calls upstream if request is eligible for caching |
| `HIT` | Response retrieved from cache |
| `BYPASS` | Request configured to bypass cache read |
| `EXPIRED` | Entry exceeded freshness; Nginx needs to fetch new response or revalidate per policy |
| `STALE` | Nginx served old entry per configured stale policy |
| `UPDATING` | Nginx is updating entry; request served with old entry when config allows |
| `REVALIDATED` | Entry confirmed still valid via conditional revalidation |

These are proxy cache statuses, not HTTP statuses from the backend. A request might fail to cache a response even after calling upstream; inspect response headers, status, bypass/no-cache conditions, and backend logs.

## 12. Cache Poisoning and Key Design Mistakes

### 12.1. Uncontrolled Host

If requests with an arbitrary Host are proxied and the backend uses Host to generate absolute URLs, an attacker can cause a response containing their chosen host to be cached. Subsequent requests could receive wrong redirects/links.

Prevention:
- Use explicit `server_name` and default server.
- Reject invalid hosts.
- Use allowlisted canonical hosts if needed.
- Ensure the Host forwarded to the backend matches the host in the key.

### 12.2. Response-altering headers omitted from variation

If the backend varies responses by `X-Tenant`, `X-Forwarded-Proto`, or a locale header without emitting `Vary`, the cache can return another tenant/language/scheme's response.

Prevention:
- Fix the backend to emit appropriate `Vary` when it is an HTTP representation variation.
- Or include a normalized/allowlisted variable in the key.
- Strip or overwrite forwarded headers from untrusted clients.
- Do not put arbitrary headers into the key without understanding cardinality impact.

### 12.3. Dropping meaningful query parameters

If the key only uses `$uri` or drops `page`, `locale`, `currency`, `preview` while the backend uses them, different responses can collide onto one entry.

Prevention:
- Use `$request_uri` when the full query string is part of resource identity.
- Canonicalize only a parameter set proven not to affect the response.
- Test duplicate parameters, ordering, and encoding.
- Do not assume tracking parameters are always harmless.

### 12.4. Caching personal responses

If a response depends on cookies or Authorization while the cache key does not distinguish users, the cache can serve personal data to other requests.

Prevention:
- Bypass cache reads for requests with auth/session.
- Do not store responses from requests with auth/session.
- Respect `private`, `no-store`, `Set-Cookie`.
- Use an explicitly designed isolated cache if business logic genuinely requires caching personal data.

### 12.5. Do not put everything into the key

Adding every request header, cookie, and variable to the key is not a safe solution. It creates:
- Very high cache cardinality.
- Many objects never reused.
- Difficult purging/invalidation.
- Unpredictable hit ratios.
- Risk of storing tokens or sensitive data in cache metadata/logs.

Put only dimensions that genuinely determine the representation and have been normalized into the key. Dimensions unsuitable for caching should use bypass/no-cache.

## 13. Controlled Query String Normalization

### 13.1. Identify canonical identity before writing map/rewrite

Before stripping query parameters, answer:
1. Does the backend read that parameter?
2. Does the parameter change body, status, redirect, or headers?
3. Does the parameter affect authorization, experiments, locale, or currency?
4. Can the parameter appear multiple times?
5. How does the backend parse order/encoding/empty values?
6. When the cache key strips the parameter, how is the original request still forwarded?

Only when the answers prove the parameter does not affect the representation should it be excluded from the cache key.

### 13.2. Do not use $uri to pretend to canonicalize queries

`$uri` removes the query string completely. It is not a sorted or filtered version of the query. To retain selected query parameters, construct a canonical variable using a parser/logic that understands the semantics, or handle it in the application/specialized gateway.

### 13.3. Tracking parameters and canonical URLs

A website may receive URLs:

~~~text
/products/42?utm_source=newsletter&id=42
/products/42?utm_source=search&id=42
~~~

If `utm_source` serves analytics only and does not affect the response, you may want a canonical cache key omitting tracking parameters. However, you cannot simply delete the `utm_source` substring via an arbitrary regex: the parameter may appear at different positions, have encoded values, or occur repeatedly.

A better option is normalizing against an application-confirmed parameter list and testing encoding/duplicate cases. Without safe canonical logic, keeping `$request_uri` is more predictable.

## 14. Cache Keys and Configuration Changes

### 14.1. Changing the key shifts the cache space

When changing `proxy_cache_key`, Nginx looks up entries under the new key. Old entries do not automatically convert to the new key; they may remain on disk until evicted by cache management or purged via a corresponding solution.

Therefore, after a key change:
- Expect cold/miss spikes initially.
- Monitor disk usage and inactive entries.
- Have a purge plan if old content must be removed.
- Do not manually delete the cache directory while Nginx is using it without a safe procedure.

### 14.2. Changing upstream while keeping the key

If switching the backend from `catalog_v1` to `catalog_v2` while keeping keys as `$host|$request_uri`, old cache entries can still be served if responses remain fresh. When a backend version alters representations, consider a namespace/version component in the key or purge/invalidate cache during rollout.

Example:

~~~nginx
proxy_cache_key "catalog-v2|$scheme|$host|$request_uri";
~~~

Version namespaces are useful during major schema/representation changes. Do not increment versions arbitrarily because every change creates a fresh cache space and reduces reuse.

### 14.3. Cache keys do not replace freshness and invalidation

The key answers "which entry does this response belong to?". Freshness answers "is the entry still allowed to be used?". Invalidation answers "when must an entry be evicted because data changed?".

An accurate key can still return stale data if TTL is too long or purging is wrong. Conversely, a short TTL does not fix a key collision. The two concerns must be designed separately.

## 15. Methods, Bodies, and Other Request Dimensions

### 15.1. GET and HEAD are the two default proxy cache methods

Nginx proxy cache by default allows caching only `GET` and `HEAD` request methods. The list can be configured via `proxy_cache_methods`, but adding methods does not make the cache key any more complete.

`proxy_cache_convert_head` is on by default to handle HEAD compatibly with GET in cache. If changing this behavior, check how HEAD/GET clients share or separate entries per application requirements.

### 15.2. POST with body cannot rely on URI alone

Two POST requests can share:
- Scheme.
- Host.
- URI and query string.
- Method.

Yet have different bodies and receive different backend results. Because the body is absent from `$request_uri`, standard URL keys cannot distinguish those two requests.

If business logic needs to cache a body-bearing operation, define a request identity covering the body safely, with size limits and canonicalization. Do not append raw bodies into keys in general configs. Most APIs should avoid proxy caching POST unless specially designed.

### 15.3. Cookies are not always a suitable cache dimension

Cookies can contain:
- Authentication sessions.
- Themes or preferences.
- Locales.
- A/B test buckets.
- Tracking identifiers.

If a cookie only contains tracking that does not affect the response, putting the whole cookie in the key fragments the cache. If a cookie holds a session or permissions, public URL caching risks data leakage. If a cookie changes theme/locale, explicit variation or appropriate bypass is required.

Classify cookies by their impact on the response rather than inserting the entire Cookie header into the key.

### 15.4. Forwarded headers and client IP

Backends occasionally vary responses by `X-Forwarded-For`, `X-Real-IP`, GeoIP, or device hints. If content is truly personalized by IP, a shared cache key may be inappropriate.

Do not mechanically add IP to the key:
- NAT can put many users behind one IP.
- IPs can change when clients switch networks.
- GeoIP can change or get updated.
- Per-IP keys create huge numbers of entries.
- Forwarded IPs can be spoofed unless restricted to trusted proxies.

For responses personalized by user/device/location, generally bypass cache or cache by a normalized public classification, such as low-cardinality, controlled locale or device class.

## 16. Practice Exercises with Suggested Answers

### Exercise 1 — Two hosts, one upstream

`shop.example.test` and `outlet.example.test` both proxy to `shared_app`. The backend returns different catalogs by Host, yet the key is `$scheme$proxy_host$request_uri`.

**Hint:** Both hosts can collide on the same key because `$proxy_host` is identical. Use `$host` or an allowlisted canonical host in the key.

### Exercise 2 — Scheme after TLS termination

Browsers access HTTPS at a load balancer; the load balancer forwards HTTP to Nginx. Nginx uses `$scheme` in the key.

**Hint:** Nginx may see the scheme as HTTP. Pass the original scheme from a trusted load balancer, sanitize client forwarded headers, and normalize the scheme variable before use.

### Exercise 3 — Omitting query string

Cache key is `$scheme|$host|$uri`. The backend returns different results for `?page=1` and `?page=2`.

**Hint:** `$uri` contains no args so both requests share the same key. Use `$request_uri` or `$uri$is_args$args`.

### Exercise 4 — Reordered query parameters

Two requests have `?q=nginx&lang=vi` and `?lang=vi&q=nginx`, which the backend treats as equivalent.

**Hint:** `$request_uri` preserves string order, so it can create two entries. To share cache, canonicalize the query using logic that understands duplicates, encoding, empty values, and backend semantics.

### Exercise 5 — Vary by language

The backend returns Vietnamese or English content per `Accept-Language`, and sends `Vary: Accept-Language`.

**Hint:** Nginx proxy cache handles Vary to store corresponding representations. No need to manually concatenate the header into the key if Vary is accurate and not ignored.

### Exercise 6 — Tenant header without Vary

The backend uses `X-Tenant` to select data without sending Vary.

**Hint:** Fix the backend to send `Vary: X-Tenant` or normalize the tenant via an allowlist map and include that variable in the key. The header must be authenticated; invalid values must be rejected/bypassed.

### Exercise 7 — Logged-in user

Requests with `Authorization` or session cookies call `/account`. Cache key contains only scheme/host/URI.

**Hint:** Bypass cache reads and prevent storing responses using both `proxy_cache_bypass` and `proxy_no_cache`. Preferably separate private endpoints from public cache if no dedicated cache design exists.

### Exercise 8 — Caching POST

Two POSTs share the same URL but have different bodies. The key includes `$request_method` without the body.

**Hint:** Collision still occurs. Do not cache POST generically; if mandatory, design a complete identity based on body and application semantics.

### Exercise 9 — Tracking parameter

`utm_source` does not affect the response yet creates many distinct cache entries.

**Hint:** You can canonicalize the key to exclude the tracking parameter after verifying the backend does not use it for responses/redirects/experiments. Do not strip query params with simple regexes without handling encoding and duplicates.

### Exercise 10 — Verifying keys

An initial request returns MISS; a second returns HIT. Then host and query are changed yet HIT is still returned.

**Hint:** Verify which variables are actually used in the key, whether the cache zone is shared across virtual hosts, whether requests hit the expected location, and whether response bodies are being wrongly shared. Test one dimension at a time and record status/body.

## 17. Checklist Before Enabling Proxy Cache

- **Representation:** Which attributes cause the backend to return different content?
- **Scheme:** Does Nginx terminate TLS directly? If TLS is at a load balancer, how is the original scheme passed and trusted?
- **Host:** Does the backend use client Host or upstream host to select site/tenant?
- **Virtual host:** Are unknown hosts rejected by a default server?
- **URI:** Use original URI `$request_uri` or current URI `$uri`? Are there rewrites/internal redirects?
- **Query:** Does the query string change responses? Are there duplicates, ordering, encoding, or tracking parameters?
- **Headers:** Does the backend vary by `Accept-Language`, `Accept-Encoding`, tenant, or custom headers? Is `Vary` correct?
- **Cookie/auth:** Do requests have Authorization/session? Are both bypass read and no-cache write configured?
- **Method/body:** Cache only GET/HEAD or other methods? If body affects response, does identity represent the body?
- **Key cardinality:** Does the key include unnecessary volatile variables, tokens, or entire cookies?
- **Cache policy:** Are response status, `Cache-Control`, `Expires`, `Set-Cookie`, TTL, and freshness appropriate?
- **Observability:** Are `$upstream_cache_status` and appropriate logs available for investigation?
- **Validation:** Tested identical requests, different hosts, different schemes, different queries, Vary, auth, and rewrites?
- **Change management:** When changing keys or backend versions, have cold cache, purge, and invalidation been planned?

## 18. Summary

1. **A cache key identifies a reusable representation.** Two requests with the same key must genuinely be able to receive the same response.
2. **Nginx proxy cache's default key is `$scheme$proxy_host$request_uri`.** It includes scheme, upstream host, and original URI with query string.
3. **`$host`, `$http_host`, and `$proxy_host` have different meanings.** Use the host matching how the backend's virtual hosts/tenants select content.
4. **`$scheme` reflects the connection Nginx processes.** If TLS terminates at a load balancer, the scheme observed at Nginx may differ from the external scheme.
5. **`$request_uri` preserves original path and query; `$uri` is the current normalized URI without query.** Pick the variable based on routing and response identity.
6. **Query ordering and encoding can cause cache fragmentation.** Canonicalize only after understanding duplicates, encoding, empty values, and backend semantics.
7. **Header variation requires `Vary` or a normalized key dimension.** Do not ignore variation by locale, tenant, encoding, or forwarded headers.
8. **A cache key is not access control.** Requests with Authorization/session generally need read bypass and personal response storage prevention.
9. **Methods/bodies require separate consideration.** URI-based keys do not distinguish bodies of two different POST requests.
10. **Verify with a request matrix.** Vary one dimension at a time across scheme, host, URI, query, headers, and auth; compare both cache status and response body.

A good cache key is not the longest key. It is the key that accurately represents every dimension causing the response to differ, while removing unnecessary dimensions according to a verified rule. When designing keys for Nginx, start from how the backend produces representations, then choose appropriate scheme, host, URI, query, and variation so caching shares in the right places and isolates in the right places.

**Official references:**

- [Nginx proxy module — proxy_cache_key and cache behavior](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx proxy module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path)
- [Nginx variables — request URI, host and scheme](https://nginx.org/en/docs/varindex.html)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9110 — HTTP Semantics, Vary and representation metadata](https://www.rfc-editor.org/rfc/rfc9110)
