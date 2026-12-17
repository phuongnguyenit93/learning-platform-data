# URL Canonicalization and Avoiding Redirect Loops

In an Nginx architecture, the same resource can be accessed through multiple URLs: `http://www.example.test/products`, `https://example.test/products`, `https://example.test/products/`, or an older path like `/v1/products`. Guiding users to a single canonical URL keeps links and caches consistent, but if Nginx, CDNs, load balancers, and backends redirect out of sync, clients can get trapped in a **redirect loop**.

This lesson belongs to the **URI and rewrite** section of the **NETWORK_PROXY_NGINX** module. It focuses on two goals: **deliberately choosing a canonical URL** and **proving that redirect chains terminate**. Examples tie into Nginx acting as a web server or reverse proxy, virtual hosts, locations, upstreams, TLS/HTTPS, caching, WebSocket/gRPC, and logging as needed.

After this lesson, you can:

- Distinguish **internal URI normalization** from **HTTP redirects that make clients send new requests**.
- Choose `301`, `302`, `307`, or `308` matching permanence and HTTP method requirements.
- Use `return`, `rewrite`, `last`, `break`, `try_files`, and key URL variables without causing loops.
- Design domain, HTTPS, and trailing-slash rules converging on **one canonical target**.
- Detect loops between Nginx and CDNs, TLS terminators, or backends; trace redirects via `curl` and access/error logs.
- Protect paths, query strings, `Host` headers, and API requests when enforcing URL policies.

## 1. What is a canonical URL and why define it first?

An HTTP(S) URL has these parts:

~~~text
scheme://authority/path?query#fragment

https://app.example.test:443/catalog/items?page=2#reviews
  |          |          |          |             |
scheme    hostname     port       path         query   fragment
~~~

In practice, `authority` can include host and port. The `fragment` (part after `#`) is normally processed client-side by browsers and **is not sent in the HTTP request target**, so Nginx cannot read `#reviews` from an ordinary HTTP request to write server-side rewrite rules.

A canonical URL convention typically decides:

| Component | Example policy | Reason |
|---|---|---|
| Scheme | Use only `https` for public websites | Connections are protected by TLS |
| Hostname | Use only `app.example.test`, redirect `www.app.example.test` to it | One primary domain name for public URLs |
| Port | Omit `:443` from standard HTTPS canonical URLs | Avoid redundant representations |
| Path | Keep `/catalog/items`; add slashes only on defined routes | Avoid unintended routing changes |
| Case sensitivity | Do not blindly force lowercase on all paths | Paths can be case-sensitive |
| Query | Preserve when changing host/scheme; modify queries only intentionally | Avoid losing filters, callbacks, or signatures |
| Old URLs | Redirect `/v1/catalog` to the active route with a clear target | Maintain old links without creating duplicate content sources |

Do not equate "canonicalization" with converting every URL into its shortest form. For example, `/Products` and `/products` can be two distinct backend routes. Query `?page=1&sort=name` may not be equivalent to `?sort=name&page=1` when an application uses URL signatures or handles repeated parameters. A trailing slash can determine routing or how browsers resolve relative URLs.

**Design principle:** write down a target mapping function, such as:

~~~text
http://www.app.example.test/docs/x?lang=vi
                  |
                  v
https://app.example.test/docs/x?lang=vi
~~~

And guarantee that the target URL **is already canonical**: when a client sends that URL back, Nginx and the backend do not redirect back to the old form or to another canonical form.

## 2. Internal URI normalization is not an HTTP redirect

### 2.1. Nginx normalizes URIs for location matching

When Nginx receives a request, it parses the URI and uses the processed form to select a `location`. That process can include decoding applicable percent-encoded characters, resolving `.` and `..` segments, and merging consecutive `/` characters if `merge_slashes on` (the default).

For example, the client sends:

~~~http
GET /docs//guides/../intro.html?lang=vi HTTP/1.1
Host: app.example.test
~~~

The URI used for location matching can be normalized to the equivalent path `/docs/intro.html`; this **does not automatically generate status 301/308**. Browsers do not necessarily change the URL in the address bar.

Variables to distinguish:

| Variable | Meaning | Key reminder |
|---|---|---|
| `$request_uri` | **Original** request URI sent by client, usually including query string | Suitable for keeping original path/query during simple host/scheme redirects |
| `$uri` | Current normalized URI; can change after rewrites/internal redirects | Does not include query string |
| `$args` | **Current** query string | Can change if a rewrite updates the query part |
| `$is_args` | `?` when query string is present, or empty string | Used to assemble `$uri$is_args$args` when needed |
| `$scheme` | Scheme seen by Nginx on the current connection/request | Behind upstream TLS offload, internal Nginx may see `http` |
| `$host` | Effective host determined by Nginx from request line, `Host` header, and server fallback | Not a security allowlist; can be influenced by client |
| `$http_host` | Value of the received `Host` header, if present | May include port and client-supplied input |

For a simple redirect to a fixed hostname, `$request_uri` usually preserves the original path and query:

~~~nginx
return 308 https://app.example.test$request_uri;
~~~

Conversely, `$uri$is_args$args` represents the **currently effective** URI, which may differ from the original request after rewrites. Do not blindly swap `$request_uri` for `$uri` in host/scheme migration rules without checking encoding and query effects.

### 2.2. External redirects vs. internal redirects

Two distinct processing flows:

~~~mermaid
flowchart TD
    A["Client requests /old"] --> B{"Nginx processes rules"}
    B -->|"HTTP redirect"| C["Nginx returns 301/302/307/308 and Location"]
    C --> D["Client sends new request to target URL"]
    D --> E["Nginx/backend processes next request"]
    B -->|"Internal redirect"| F["Nginx changes URI or jumps to named location"]
    F --> G["Re-find matching config and process internally"]
    G --> H["One final HTTP response to client"]
~~~

- **External redirect:** Nginx sends a 3xx response with a `Location` header; the client decides whether to follow it. It can alter scheme, hostname, port, path, and query. Each redirect step is a new HTTP request.
- **Internal redirect:** Nginx routes to another URL within the current request, e.g., `rewrite ... last` or `try_files ... /index.html`. The client does not receive 3xx solely because Nginx changed its internal URI.
- **Rewrite with `break`:** can alter the URI to continue processing inside the current location without re-selecting a location like `last`.

One request can undergo multiple internal transitions before receiving a final response. An internal redirect loop usually yields a **500** error at Nginx; a 3xx loop causes browsers to report "too many redirects" or `curl` to exceed its redirect limit.

## 3. Choosing a redirect code: 301, 302, 307, or 308?

| HTTP Code | Nature | Method/body when client follows | When to use |
|---|---|---|---|
| `301 Moved Permanently` | Permanent move | Clients historically may switch POST to GET in some cases | Moving old GET paths or changing to a settled canonical URL |
| `302 Found` | Temporary move | Clients may switch POST to GET per common behavior | Testing or temporary redirection for traditional web clients |
| `307 Temporary Redirect` | Temporary move | Must preserve method/body per HTTP semantics if auto-followed | APIs needing PUT/POST preserved during temporary move |
| `308 Permanent Redirect` | Permanent move | Must preserve method/body per HTTP semantics if auto-followed | Long-term canonical HTTPS/domain with non-GET requests |

**There is no guarantee every client follows redirects automatically.** HTTP libraries, gRPC clients, WebSocket clients, or API tools differ in redirect policies. For POST, PUT, or large uploads, following 307/308 may require the client to replay the body; test real clients, especially when request bodies cannot be re-sent.

`301`/`308` are cacheable redirects remembered by browsers. While testing URL policies, test with temporary responses before making them permanent; if a faulty 301/308 is deployed, browsers may keep following the cached redirect even after the server is fixed.

## 4. `return` and `rewrite`: using the right tool for the job

### 4.1. `return` for explicit targets

For redirecting an entire hostname or scheme, `return` is typically concise and easy to verify:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;

    return 308 https://app.example.test$request_uri;
}
~~~

This configuration listens only on **HTTP port 80**. If the request is `http://www.app.example.test/orders?page=2`, Nginx returns `Location: https://app.example.test/orders?page=2`. When the new request hits HTTPS port 443, it must be served directly in the canonical virtual host; do not repeat the identical redirect rule there.

You can write `return 301 ...;` if compatibility and method needs align, or `return 302 ...;` during testing.

### 4.2. `rewrite` for pattern-based path changes via regex

For legacy URLs with many subpaths:

~~~nginx
location ^~ /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 last;
}
~~~

The client sends `GET /legacy/orders?page=2`. Nginx updates the current URI to `/api/orders`, preserves the query string when the rewrite specifies no new query, and via `last` **re-selects a location**; the client may still see only one final HTTP response.

If the goal is informing the client of the new URL, use a redirect:

~~~nginx
location ^~ /legacy/ {
    rewrite ^/legacy/(.*)$ https://app.example.test/api/$1 permanent;
}
~~~

The `permanent` flag produces **301**, while `redirect` produces **302**. When code **308** is needed, `return 308 ...` is usually clearer for fixed targets; for dynamic multi-branch targets, organize a controlled `map`/variable config then invoke `return`.

If a rewrite changes the URI while a backend expects the post-rewrite path, check interactions with `proxy_pass`: `proxy_pass http://backend;` and `proxy_pass http://backend/;` do not always transmit the same URI. When rewriting with `break` inside a proxy location, the URI part of `proxy_pass` can behave differently from normal prefix locations. Log the URI at the backend while testing.

### 4.3. Flags `last`, `break`, `redirect`, and `permanent`

| Flag | Primary effect | Generates HTTP 3xx? |
|---|---|---|
| `last` | Stops current rewrite set; continues by **re-searching location** for new URI | No |
| `break` | Stops current rewrite set; continues within currently processing location config | No |
| `redirect` | Sends temporary redirect, typically 302 | Yes |
| `permanent` | Sends permanent redirect 301 | Yes |

Do not mistake `last` for "final, do nothing else." In Nginx, `last` can start another location-matching pass. This is one of the common sources of internal loops.

An example changing an internal URI just to select a different API handler:

~~~nginx
server {
    listen 8080;

    location ^~ /v1/ {
        rewrite ^/v1/(.*)$ /api/$1 last;
    }

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Request `/v1/items` passes through location `/v1/` then reaches `/api/`. The URL in the browser stays `/v1/items` if neither backend nor Nginx issues an external redirect. If the system's goal is removing `/v1/` URLs completely from public links, consider an external redirect rather than an internal rewrite.

## 5. Query string rules during redirects

Queries are part of public URLs and can contain pagination, search terms, tokens, or signatures.

### 5.1. Change host/scheme without losing the query

Use:

~~~nginx
return 308 https://app.example.test$request_uri;
~~~

For example, `/search?q=nginx&page=2` goes to `https://app.example.test/search?q=nginx&page=2`.

If you accidentally use:

~~~nginx
return 308 https://app.example.test$uri;
~~~

then `?q=nginx&page=2` is **not automatically added**, because `$uri` excludes the query. When you specifically want the current URI with its query:

~~~nginx
return 308 https://app.example.test$uri$is_args$args;
~~~

In that case, verify whether the URI was already normalized or rewritten beforehand; it will not necessarily match the raw path string sent by the client.

### 5.2. `rewrite` has a default query-appending rule

Suppose:

~~~nginx
location /old-search {
    rewrite ^/old-search$ /search last;
}
~~~

Request `/old-search?q=nginx` rewrites internally to `/search?q=nginx`. When replacement contains only a path, Nginx keeps existing arguments per rewrite rules.

When replacement declares a new query, Nginx can **append the old parameters after the new parameters**:

~~~nginx
rewrite ^/old-search$ /search?source=legacy last;
~~~

With request `/old-search?q=nginx`, the result can be `/search?source=legacy&q=nginx`.

To **drop the old query** during rewrite, place a question mark at the end of `replacement` to stop appending old parameters:

~~~nginx
rewrite ^/old-search$ /search? last;
~~~

Do not strip queries automatically for login callbacks, signed links, or API URLs: changing, dropping, or reordering parameters can break backend logic.

### 5.3. Avoid arbitrary path re-encoding

Characters like `%2F`, `%20`, `+`, Unicode letters, and duplicate slashes may be processed differently by Nginx and the backend. Use `$uri` when you **want the normalized path**, and use `$request_uri` when you **want to preserve the original request target** in standard host/scheme redirects. For signed URLs, test the byte-for-byte path/query the client actually sends; do not assume two "similar-looking" URLs are equivalent for signatures or routing.

## 6. One-way hostname and HTTPS canonicalization

An easily verifiable policy:

1. `http://app.example.test/...` → `https://app.example.test/...`.
2. `http://www.app.example.test/...` → `https://app.example.test/...`.
3. `https://www.app.example.test/...` → `https://app.example.test/...`.
4. `https://app.example.test/...` → **final content**, no further redirects.
5. Unexpected hosts → **rejected at the default virtual host**, not reflected into redirect URLs.

### 6.1. Sample configuration for ports 80/443

The following example shows **`server` blocks placed inside `http`**. Certificate `app.crt` must be valid for both the canonical name and `www` if the same cert file is shared. In practice, substitute paths/resources for your real environment.

~~~nginx
# HTTP: allowed names go straight to the canonical URL.
server {
    listen 80;
    server_name app.example.test www.app.example.test;

    return 308 https://app.example.test$request_uri;
}

# HTTP: unexpected names do not reach the website/backend.
server {
    listen 80 default_server;
    server_name _;

    return 444;
}

# HTTPS: "www" alias only redirects to canonical.
server {
    listen 443 ssl;
    server_name www.app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    return 308 https://app.example.test$request_uri;
}

# HTTPS: canonical URL, serves content or proxies.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location = /health {
        default_type text/plain;
        return 200 "ok\n";
    }

    location /api/ {
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_pass http://127.0.0.1:9000;
    }

    location / {
        root /srv/www/app;
        index index.html;
        try_files $uri $uri/ =404;
    }
}
~~~

**You must also design a proper HTTPS default server for the environment.** On port 443, certificate selection occurs during the TLS handshake before any HTTP `Host` exists. Nginx supports `ssl_reject_handshake on;` on supported versions to reject unexpected SNI at the default listener; if unavailable, provide a fallback certificate and handling strategy. Never assume the HTTP port 80 default server governs HTTPS port 443 connections.

A separate example for the TLS default server when supported by your version:

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_reject_handshake on;
}
~~~

If using IPv6, configure corresponding `listen [::]:80` and `listen [::]:443 ssl` directives with an appropriate default server for each listen group. The same applies when multiple IP addresses exist on the same host.

### 6.2. Why not put the same redirect in the HTTPS canonical server?

A classic misconfiguration:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Wrong: already-HTTPS requests still redirect to themselves.
    return 308 https://app.example.test$request_uri;
}
~~~

The client requests `https://app.example.test/orders`. Nginx returns `308 Location: https://app.example.test/orders`, the client requests the same URL again, and receives the same response. This is a **self-redirect loop**. Although obvious in isolation, it can happen indirectly when a redirect snippet is included in both port 80 and 443 servers.

### 6.3. Do not redirect unfamiliar Hosts back to whatever Host the client supplied

Avoid catch-all rules like:

~~~nginx
server {
    listen 80 default_server;
    return 301 https://$host$request_uri;
}
~~~

`$host` is influenced by the client's request; when used in `Location` inside a default server, the target URL can become an unauthorized hostname. For a website with a fixed canonical name, place redirects inside permitted `server_name` blocks and hardcode the target hostname as above. If a multi-tenant system requires dynamic host routing, enforce a verified allowlist/map; never treat every client-supplied `Host` as a valid tenant.

### 6.4. Using ports 8080/8443 in a lab environment

Since lab HTTPS often listens on `8443`, the destination URL must include that port:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;
    return 308 https://app.example.test:8443$request_uri;
}
~~~

If you redirect to `https://app.example.test$request_uri`, clients default to port 443, not 8443. Do not change redirect status codes when the issue is simply a **wrong target port**; inspect `Location` and listeners.

## 7. Normalizing trailing slashes without bidirectional redirects

`/docs` and `/docs/` can carry different semantics. Deciding whether to use a trailing slash must follow application behavior:

- For directory-style pages or documentation routes, `/docs/` may be chosen.
- For an API resource `/orders/42`, keeping it without a trailing slash may be preferred.
- For multi-route sites, do not force slashes on every URI with an overly broad regex, as that can affect file extensions, APIs, queries, and signed URLs.

### 7.1. Redirect a specific path to canonical form

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /docs {
        return 308 /docs/;
    }

    location /docs/ {
        root /srv/www;
        index index.html;
    }
}
~~~

In Nginx, when `return` uses a local URI starting with `/`, whether the `Location` header is absolute or relative can be influenced by `absolute_redirect`, `server_name_in_redirect`, and `port_in_redirect`. Test the actual returned header instead of assuming clients always see the literal string `/docs/`. If an immutable canonical hostname/scheme/port is needed, provide the full URL:

~~~nginx
location = /docs {
    return 308 https://app.example.test/docs/;
}
~~~

**Note:** paths arriving from clients with queries such as `/docs?lang=vi` must be tested directly to verify the redirect rule preserves the query as intended. With `return ... /docs/` containing a static URL, do not assume the query is always preserved automatically; a clearer pattern is:

~~~nginx
location = /docs {
    return 308 https://app.example.test/docs/$is_args$args;
}
~~~

### 7.2. Avoid blindly rewriting missing trailing segments

An error-prone rule is a regex that says "add a slash to any path lacking a trailing slash":

~~~nginx
# Example REQUIRING CAUTION, do not apply broadly to APIs/files:
rewrite ^(.+[^/])$ $1/ permanent;
~~~

It can turn `/logo.png` into `/logo.png/`, change `/api/orders/42` into a URL the backend does not recognize, or conflict when the backend strips slashes.

Instead, define explicit routes that require trailing slashes and leave others untouched. If the backend already owns slash rules, Nginx should generally **forward URIs consistently** and let the backend decide, avoiding multiple layers fighting over the path.

### 7.3. Automatic slash redirects by Nginx

In some prefix locations ending with `/` that use `proxy_pass`, `fastcgi_pass`, or similar handlers, Nginx may automatically return a **301 adding a slash** when a client accesses the exact path without a slash. For example, location `/api/` can turn `/api` into `/api/` unless an exact location overrides it.

To change that behavior, define an exact location:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Default behavior may differ in status code compared to an explicit `308`. To ensure APIs support POST/PUT, test with real methods and bodies; do not test GET alone.

## 8. Common redirect loop patterns

### 8.1. Self-redirect loop

~~~nginx
location / {
    return 301 https://app.example.test$request_uri;
}
~~~

If this location serves right on `https://app.example.test`, every already-canonical request still receives 301. Fix it by placing the HTTPS upgrade rule on the **HTTP listener** or an alias virtual host, and letting the HTTPS canonical server serve content.

### 8.2. Two rules redirecting back and forth

~~~text
Nginx: /docs     -> /docs/
Backend: /docs/  -> /docs
Nginx: /docs     -> /docs/
...
~~~

The cause is usually Nginx and the backend enforcing conflicting path standards. Pick **one owner** for canonicalization or align both rules so every layer converges on a single target. You cannot truly fix this by increasing the client's redirect limit.

### 8.3. HTTP/HTTPS loops behind a CDN or load balancer

This bug occurs particularly often when Nginx sits **behind a TLS terminator**:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant L as TLS terminator / Load balancer
    participant N as Origin Nginx HTTP
    C->>L: GET https://app.example.test/
    L->>N: GET http://origin/ (internal HTTP)
    N-->>L: 308 Location: https://app.example.test/
    L-->>C: 308 Location: https://app.example.test/
    C->>L: GET https://app.example.test/ (loop)
~~~

The client always uses HTTPS, yet Nginx in the back sees the connection from the load balancer over HTTP, so `$scheme` at Nginx is `http`. If Nginx redirects **every request it sees over HTTP** to the public HTTPS URL, the client's new request returns to the load balancer, arrives at Nginx over internal HTTP again, and gets the exact same redirect.

The fix depends on architecture:

1. **Prefer one place responsible for HTTPS redirects.** If the load balancer receives public HTTP/HTTPS and already redirects HTTP→HTTPS, configure origin Nginx to accept trusted HTTP from the load balancer and **serve the already-canonicalized request** rather than redirecting on internal `$scheme`.
2. Ensure the backend knows the public scheme via headers set by a **trusted proxy**, such as `X-Forwarded-Proto: https`, if the backend generates URLs or checks HTTPS.
3. If the origin genuinely must decide redirects itself, design a mechanism to read the public scheme from a **restricted and trusted proxy source**. Never trust arbitrary `X-Forwarded-Proto` headers sent directly by Internet clients, as they can be forged.
4. Separately check any path where requests **bypass the load balancer** (if one exists); prevent exposing an unprotected public HTTP path merely because the origin trusts forwarded headers.

Example when Nginx is the **edge TLS terminator** proxying to an HTTP backend:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location / {
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

At this **HTTPS edge**, `$scheme` is `https`, so the backend can use the forwarded proto safely when trusting only that edge proxy. If the backend keeps redirecting to HTTPS regardless of headers while receiving internal HTTP, a loop can still occur. Inspect the backend's HTTPS enforcement configuration.

### 8.4. Loop between two hostnames

~~~text
https://www.app.example.test/x
  -> https://app.example.test/x
  -> https://www.app.example.test/x
  -> ...
~~~

Nginx redirects www→non-www while the backend redirects non-www→www. Pick one canonical hostname, update both Nginx and the application's domain settings, and check callback URLs, cookie domains, reverse proxy configs, and `Location` sources.

### 8.5. Loop from internal path processing inside Nginx

A loop that does not even require the client to receive multiple 3xx responses:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /old/$1 last;
}
~~~

The URI after rewrite remains in the same location and matches the same regex, causing Nginx to continuously rewrite/reprocess the URI until hitting the limit. Nginx limits URI modifications during rewrites (commonly documented as 10 cycles), and can return 500 with a **rewrite or internal redirection cycle** message.

Fix by moving the target URI outside the old rule's scope:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

This assumes the backend serves `/new/...`. Crucially, `/new/...` does not re-trigger the `/old/` rule.

## 9. Internal redirect loops with `try_files`, `index`, and `error_page`

### 9.1. SPA fallback when `index.html` is missing

Common SPA config:

~~~nginx
location / {
    root /srv/www/app;
    try_files $uri $uri/ /index.html;
}
~~~

If `/srv/www/app/index.html` exists, frontend routes like `/dashboard` transfer internally to the HTML entry point. However, if `index.html` is missing, the `/index.html` fallback re-enters `location /` and keeps falling back to itself. Nginx can return 500 due to an internal redirection cycle.

An option that surfaces a missing file clearly:

~~~nginx
server {
    listen 8080;
    root /srv/www/app;

    location = /index.html {
        try_files /index.html =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

When `index.html` is absent, the exact location returns 404 instead of looping internally forever. When the file exists, Nginx serves it normally. Also check worker read permissions and how deployment creates the file.

### 9.2. `error_page` pointing back into an error path

A configuration like:

~~~nginx
error_page 404 /notfound.html;
~~~

can fail if `/notfound.html` does not exist and processing it triggers 404 again or a similar redirect mechanism. Ensure error-handling targets **genuinely exist** or have a decisive terminal fallback. For a custom handler, use a named location or exact location designed to return a terminal response; test the case where the error page file is deleted.

### 9.3. Internal loops vs. HTTP 3xx loops

| Symptom | External redirect loop | Internal redirect loop |
|---|---|---|
| Client sees | Multiple 301/302/307/308 responses with changing or repeating `Location` | Usually a single final response, often 500 |
| Requests hitting server | Multiple new requests if client follows redirects | One request going through multiple internal steps |
| Investigation tools | `curl -L -v`, `Location` headers, per-request logs | Error log, `rewrite_log`, `$uri`/`$request_uri`, `try_files`/`error_page` config |
| Fix | Align canonical URLs across all tiers | Ensure every internal redirect reaches a terminal branch without re-entering itself |

Never raise or disable limits to mask a loop. Identify which branch returns the request to a prior state.

## 10. Redirects and reverse proxies: avoid losing URI, Host, and scheme

When Nginx proxies to an upstream, three layers can alter URLs:

- **Client** sends the public URL and may follow 3xx.
- **Nginx** picks `server`/`location`, may rewrite or redirect, then forwards to the backend.
- **Backend** may emit `Location` headers for login, slashes, domain, or HTTP→HTTPS.

Consequently, a loop may appear only when the backend is invoked: Nginx itself has no 3xx in its config, yet the backend returns a `Location` pointing back to a URL that Nginx/edge redirects again.

### 10.1. Controlling the Host and scheme seen by the backend

Reverse proxy example on canonical HTTPS:

~~~nginx
location / {
    proxy_http_version 1.1;
    proxy_set_header Host              $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Host  $host;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

    proxy_pass http://127.0.0.1:9000;
}
~~~

The application must have appropriate **trusted proxies** configuration. If it does not trust the right proxy, it may always think requests arrive over HTTP and issue repeated HTTPS redirects. If it trusts **every** forwarded header from the Internet, clients can spoof host/scheme and trigger bad URLs or open redirects. A sound configuration restricts proxy sources, applies a domain allowlist in the application, and sets consistent headers across the chain.

### 10.2. Distinguishing client URLs from backend URIs

In a normal prefix location:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

URL `/api/orders?page=2` is normally forwarded to the backend with path `/api/orders?page=2` assuming no rewrite alters the URI.

If instead you use:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

then in a prefix location, `/api/` can be replaced by `/`, so the backend receives `/orders?page=2`. If the backend then redirects `/orders` to `/api/orders`, an unwanted redirect occurs. When combining `rewrite ... break` or regex/named locations, check `proxy_pass` URI replacement rules carefully; do not apply a single naive formula across all contexts.

### 10.3. `proxy_redirect` can rewrite `Location` from the backend

Nginx provides `proxy_redirect` to adjust `Location` (and related redirect headers) returned by the backend. For instance, if the app returns a `Location` using an internal hostname, Nginx can map it to the public hostname when appropriate.

However, rewriting `Location` in Nginx is an **extra transformation**; if backend and edge enforce differing canonical rules simultaneously, it can make redirect chains harder to follow. Prefer configuring the backend to know the right public URL first, and use `proxy_redirect` only with clear justification while testing real responses.

## 11. WebSocket, gRPC, caching, and access control during URL canonicalization

### 11.1. Not all WebSocket and gRPC clients follow redirects

WebSocket typically starts with an HTTP upgrade handshake; clients use `ws://` or `wss://`. A 301/308 returned before the upgrade step may be handled differently across clients, and some libraries do not follow redirects automatically. For public WebSockets, provide the **canonical `wss://` endpoint** directly in client config, and configure proper `Upgrade` and `Connection` headers in the proxy location.

gRPC typically runs over HTTP/2 with POST and specific client rules. Do not assume gRPC clients follow 301/302/308 and replay bodies properly. Configure the authority/TLS endpoint and `grpc_pass` correctly upfront; when relocating a public endpoint, plan compatibility and test real SDKs.

### 11.2. Caches can store redirects

301/308 responses can be stored by browsers or intermediary caches. With `proxy_cache`, Nginx can also be configured to cache redirect responses from upstream when appropriate. A cached faulty redirect can persist even after the backend is fixed, depending on cache keys/TTLs and cache policy.

When diagnosing, inspect three angles:

1. Was the `Location` target generated by the backend or by Nginx `return`/`rewrite`?
2. Is a browser/CDN/proxy cache holding onto an old redirect?
3. Does the new URL route back to the same endpoint or get canonicalized a second time elsewhere?

When rolling out permanent canonical URL changes, avoid enabling aggressive caching too early and maintain an invalidation plan.

### 11.3. Access control and rate limiting run on the actual execution path

A client-side redirect produces a **new request**. `limit_req`, `auth_request`, `allow`/`deny`, caching, and logging for the follow-up request apply according to the virtual host/location selected for that new request. Internal redirects can also change the effective location.

If a private path redirects to a public path or vice versa, ensure **every path reaching sensitive resources** enforces appropriate controls. Never treat canonicalization rules as authentication.

## 12. Diagnosing loops with `curl`, logs, and path modeling

### 12.1. Verify syntax, loaded config, and listeners

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and certain startup resources, while `nginx -T` shows loaded include files and helps locate multiple `return`/`rewrite` rules affecting one URL. The second command can display sensitive configuration data; share only vetted output.

Once the config is valid, use your environment's reload mechanism, e.g., `sudo systemctl reload nginx` under systemd. A successful reload does not prove redirect logic is loop-free, so run functional tests right after.

### 12.2. Inspect a single response before letting `curl` follow redirects

~~~bash
curl -v -o /dev/null \
  'http://app.example.test/docs?lang=vi'
~~~

Check status and `Location`. If the redirect looks right, trace the chain with a cap:

~~~bash
curl -sS -L -D - -o /dev/null \
  --max-redirs 10 \
  'http://app.example.test/docs?lang=vi'
~~~

This prints response header blocks across the hops traversed. `--max-redirs 10` stops execution when a chain does not converge; it is not a server fix. Add `-v` for connection and request details. Note that `curl -I` sends HEAD, to which backends sometimes respond differently from GET; for bugs appearing only on POST or uploads, test safely with the real method and body in a test environment.

In a lab, override DNS while keeping Host and SNI intact:

~~~bash
curl -v \
  --resolve app.example.test:8080:127.0.0.1 \
  --resolve app.example.test:8443:127.0.0.1 \
  'http://app.example.test:8080/docs'
~~~

To test an automatic transition to lab HTTPS port 8443, configure `Location` with `:8443` and run `-L` accordingly. When HTTPS uses a test-CA certificate, pass `--cacert /path/to/test-ca.pem`; `-k` should only be used temporarily to skip cert checks while isolating routing bugs. TLS certificate errors differ from redirect loops.

### 12.3. Log enough data to locate where redirects originate

Define in `http`:

~~~nginx
log_format url_trace
    'remote=$remote_addr host="$host" scheme="$scheme" '
    'request="$request" original="$request_uri" uri="$uri" '
    'status=$status location="$sent_http_location" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';
~~~

Apply in the corresponding server:

~~~nginx
access_log /var/log/nginx/url-trace.log url_trace;
~~~

Meaning:

| Field | Used to check |
|---|---|
| `$request_uri` | Path and query the client sent at the start of the request |
| `$uri` | Current URI at log time, possibly altered by internal redirects |
| `$scheme`, `$host` | Scheme/host from Nginx's perspective on that request |
| `$status` | Final status, including 301/308 or 500 error |
| `$sent_http_location` | `Location` header Nginx sent to client, if any |
| `$upstream_addr` | Whether the request reached a backend |
| `$upstream_status` | Upstream status, distinguishing backend redirects from Nginx redirects |
| `$request_time` | Request processing time at Nginx |

If `status=308` while `upstream_addr=-`, Nginx likely returned the redirect before calling the backend. If `status=302` and `upstream_status=302`, inspect which `Location` the backend emitted and whether Nginx modified it with `proxy_redirect`. Logs do not always identify the exact directive file generating the redirect; correlate with the full config.

To see specific rewrites, temporarily enable in a test environment:

~~~nginx
rewrite_log on;
error_log /var/log/nginx/error.log notice;
~~~

`rewrite_log on` logs rewrite activity at `notice` level. When investigating an internal redirect cycle, the error log can report the cycle and URI being processed. Afterward, revert log levels appropriately to avoid excess volume.

**Log privacy:** URLs and query strings can contain access tokens, confirmation codes, or sensitive data. In live deployments, maintain log filtering/protection policies, restrict read permissions, and omit full queries unless operationally required.

### 12.4. Test matrix before enabling permanent 301/308

For the policy in Section 6, build a table:

| Initial request | Desired result | What to verify |
|---|---|---|
| `http://app.example.test/a?x=1` | Single redirect to `https://app.example.test/a?x=1` | Scheme changes, path/query preserved |
| `http://www.app.example.test/a?x=1` | Single redirect to canonical host and HTTPS | Does not hop through multiple sequential host changes |
| `https://www.app.example.test/a` | Redirect to `https://app.example.test/a` | Valid certificate presented before HTTP redirect |
| `https://app.example.test/a` | Final content or status, **no redirect to that same URL** | No self-loop |
| Unexpected Host | Rejected at default virtual host | Host not reflected into `Location` |
| `/docs` and `/docs/` | One chosen canonical form | No ping-pong |
| `/api/orders` with POST | Method and body preserved when redirect is genuinely needed | Client/SDK supports 307/308 |
| WebSocket `wss://...` | Upgrade handshake at right endpoint | Client not stuck on redirect before upgrade |
| gRPC HTTPS/HTTP2 | Connects directly to canonical endpoint | Not relying on 301/308 |

Every row must verify the **final destination**, not just the status of the first hop. If hop count exceeds design, find the root cause before enabling permanent redirects.

## 13. Troubleshooting patterns and verifiable design principles

| Symptom | Possible cause | Remediation |
|---|---|---|
| Browser reports too many redirects | Two or more tiers bouncing URLs back and forth | Record the entire `Location` chain; designate one canonical owner |
| `curl -L` hits `--max-redirs` | Redirect cycle or overly long chain | Inspect headers per hop; identify repeating URL |
| Public HTTPS loops to HTTPS | TLS offload: origin Nginx sees `$scheme=http` | Perform HTTP→HTTPS at edge, configure trusted forwarded proto |
| 301/308 persists after fixing server | Browser or CDN cached the old redirect | Test with a clean client, inspect cache policy, invalidate cache |
| Backend redirects non-www → www, Nginx does the reverse | Two layers picked conflicting canonical hosts | Standardize domain across Nginx and backend |
| `/docs` ↔ `/docs/` | Two opposing trailing-slash rules | Assign path canonicalization ownership to one layer |
| 500 and log reports internal redirection cycle | `rewrite last`/`try_files`/`error_page` looping internally | Fix target or add an explicit terminal branch |
| URL loses query | Used `$uri` instead of `$request_uri` or forgot `$is_args$args` | Determine whether original URI or current URI is needed |
| Backend path changes unexpectedly | `proxy_pass` has URI or rewrite before proxy | Log actual URI received by backend; check trailing `/` |
| 301 response points to strange hostname | Default server redirects using `$host`/`$http_host` | Restrict hostnames and use a fixed canonical host |
| POST becomes GET after redirect | Client handles 301/302 historically | Use 307/308 where appropriate and test clients |
| API/WebSocket/gRPC fails to follow redirect | SDK/protocol does not follow redirects like browsers | Point clients directly to canonical endpoint |

During code review, ask:

1. Does this rule run on an **HTTP listener**, HTTPS listener, a specific location, or the backend?
2. Does it return **3xx to the client** or perform an **internal rewrite**?
3. Are requests to the target URL guaranteed not to match **the exact same rule** again?
4. Does the rule alter **Host, scheme, port, path, query, HTTP method, or body** unintentionally?
5. Does any CDN, load balancer, application framework, or cache enforce an opposite rule?
6. Can the final destination be verified with a deterministic `curl` command and log set?

Answering these six questions for every major redirect substantially improves catching loops and URL data loss prior to deployment.

## 14. Hands-on exercises and self-check

**Exercise 1 — Canonical chain:** Write a policy for `http://www.app.example.test/a?lang=vi`, `https://www.app.example.test/a?lang=vi`, and `https://app.example.test/a?lang=vi` so every path terminates at **one canonical URL**. State clearly which listeners return 308 and which returns content.

**Exercise 2 — Distinguish URL variables:** Predict the difference between `return 308 https://app.example.test$uri;` and `return 308 https://app.example.test$request_uri;` when the client sends `/search?q=nginx&page=2`.

**Exercise 3 — Keep and drop queries:** Write three internal rules for `/old-search?q=x` to: keep the query; add `source=legacy`; and strip the old query. Verify on a test Nginx via `$uri`/`$args` logs.

**Exercise 4 — Rewrite flags:** Explain why `rewrite ^/v1/(.*)$ /v2/$1 last;` can enter `location /v2/`, whereas `break` does not automatically do so. Give an example where `last` causes an internal redirect cycle.

**Exercise 5 — Loop through TLS terminator:** Browser uses HTTPS, load balancer sends HTTP to origin Nginx; origin always returns `308 https://app.example.test$request_uri;`. Draw at least two request rounds and propose how to place redirect responsibility at the right layer.

**Exercise 6 — Trailing slash:** Backend redirects `/docs/` to `/docs`, while Nginx redirects `/docs` to `/docs/`. Identify which change on one side makes the chain terminate, and why a catch-all slash-adding regex should not be applied to all files/APIs.

**Exercise 7 — SPA internal loop:** With `try_files $uri $uri/ /index.html;` and a missing `index.html`, explain why 500 can occur. Create an exact location to return a clear 404.

**Exercise 8 — Proxy URL:** With `location /api/`, compare `proxy_pass http://backend;` and `proxy_pass http://backend/;`. Verify the actual URI the backend receives for `/api/orders?page=2` and potential redirects if the backend expects a different path.

**Exercise 9 — Untrusted Host:** Why should `return 301 https://$http_host$request_uri;` not be used in a default server? Rewrite it using a fixed canonical hostname and a catch-all rejecting unfamiliar hosts.

**Exercise 10 — API clients:** When a client POSTs to an old route, among 301/302/307/308 which should be chosen when method and body must be preserved? Give another reason a client still might not follow the redirect automatically.

**Exercise 11 — Real diagnostics:** Suppose `curl -L` traverses four steps: 308 from Nginx, 302 from backend, 301 from CDN, and 308 back to the starting URL. Use `$sent_http_location`, `$upstream_status` logs, and `curl -v` to classify where each hop originates and redesign one canonical target.

**Exercise 12 — Extension:** One site serves static files, APIs, WebSocket, and gRPC behind the same Nginx. State which endpoints can tolerate redirects during a hostname change and which should require clients to connect straight to the target URL; explain the differences by HTTP method and protocol.

During practice, build a table **Initial URL → each status/Location → Final URL**, alongside **Host/SNI**, **scheme seen by each layer**, **backend contacted**, and **error code** if any. Mark a canonicalization rule as correct only when the final target serves the intended content and requests to that target do not redirect again.
