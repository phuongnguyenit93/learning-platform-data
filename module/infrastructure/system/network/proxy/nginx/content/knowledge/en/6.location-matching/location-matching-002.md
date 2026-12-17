# Exact-Match Location Using the `=` Sign in Nginx

In the **Location** chapter of the **NETWORK_PROXY_NGINX** module, `location =` is used to select handling for **exactly one URI path** inside an HTTP virtual host. This is a very useful technique when Nginx serves static web content and acts as a reverse proxy: an endpoint such as `/health` can be answered directly by Nginx, while other `/api/` paths are forwarded to an `upstream` for load balancing. Selecting the right `location` also affects TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend diagnostics.

Shortest example:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /health {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        return 404 "not found\n";
    }
}
```

When a request has the path `/health`, Nginx selects the `location = /health` block and returns HTTP 200. Requests for `/health/`, `/healthz`, or `/api/health` **do not match** that block.

After this lesson, learners will be able to:

- Write and read the syntax `location = /path { ... }`.
- Distinguish exact match from prefix, `^~`, regular expressions `~`/`~*`, and fallback `location /`.
- Predict the selected `location` for paths with trailing `/`, uppercase/lowercase letters, and query strings.
- Configure special endpoints such as `/health`, `/robots.txt`, `/favicon.ico`, `/api/ping`, or `/metrics`.
- Verify results using `nginx -t` and `curl`, while recognizing cases where rewrites/internal redirects alter subsequent processing steps.

## 1. Syntax and Meaning of the `=` Sign

```nginx
location = /duong-dan {
    # Valid directives inside location
}
```

In this structure:

| Component | Meaning |
|---|---|
| `location` | Declares a rule for selecting the handler block for an HTTP request |
| `=` | Modifier requiring an **exact match** against the normalized URI |
| `/duong-dan` | Path pattern to match |
| `{ ... }` | Directives applied when the `location` block is selected |

Example:

```nginx
location = /api/ping {
    return 200 "pong\n";
}
```

For a request to `/api/ping`, Nginx stops searching for a `location` immediately upon finding this exact match. The `=` sign is **syntax of the `location` directive**, not a comparison operator written inside the URI name.

**Context requirement:** `location` blocks for HTTP URI handling are normally declared inside an HTTP `server` (and in certain nested cases permitted by Nginx). Do not declare `location` directly at the `http` or `events` level.

```nginx
http {
    server {
        listen 8080;

        location = /health {
            return 200 "OK\n";
        }
    }
}
```

Exact match means **exactly matching the path Nginx uses for location matching**, not necessarily matching the entire URL as a human reads it.

## 2. Which Part of the Request Does Exact Match Compare Against?

When receiving an HTTP request, Nginx selects a `server` from the listening address/port and host name before or during the request processing stages. Nginx then uses the **normalized URI path** to look up a `location`.

Look at these illustrative requests:

```http
GET /health HTTP/1.1
Host: app.example.test

GET /health?verbose=1 HTTP/1.1
Host: app.example.test

GET /health/ HTTP/1.1
Host: app.example.test
```

If Nginx has `location = /health`:

| Request URI | Matches `location = /health`? | Explanation |
|---|---|---|
| `/health` | **Yes** | Path matches exactly |
| `/health?verbose=1` | **Yes** | Query string does not participate in `location` selection |
| `/health?verbose=0&x=1` | **Yes** | Path is still `/health` |
| `/health/` | **No** | Extra trailing `/` |
| `/healthz` | **No** | Longer path |
| `/api/health` | **No** | Different path |
| `/HEALTH` | **Normally no on Linux** | Uppercase/lowercase differs |
| `/` | **No** | Path is root |

### 2.1. Query Strings Do Not Participate in Location Matching

In `/health?verbose=1`:

- `/health` is the URI path, used to choose the `location`.
- `verbose=1` is the query string, accessible via variables like `$args` or `$arg_verbose` without changing the path match result.

```nginx
location = /health {
    default_type text/plain;
    return 200 "path=/health args=$args\n";
}
```

Both `/health` and `/health?verbose=1` execute the same block, though the value of `$args` differs.

The URL fragment portion, such as `#section1` in a browser, is normally not sent over the HTTP request to Nginx, so it also does not participate in `location` matching.

### 2.2. The URI Is Normalized Before Comparison

According to Nginx's HTTP location matching model, matching relies on the **normalized** URI, including decoding percent-encoding (`%XX`), resolving `.` and `..` segments, and potentially merging consecutive `/` characters when `merge_slashes` is enabled (the default).

Therefore, you should not look at a raw path string in a log line and conclude with certainty that it must have entered a different `location`: the path after normalization may differ from the string the client originally sent.

Conceptual example:

```text
Raw request-target: /a/../health
Normalized URI:    /health
Location candidate: location = /health
```

In a specific system, behavior also depends on valid request-targets and URI-modifying directives. Security layers, backend applications, and CDNs may normalize paths differently; when verifying path-based access control, test encoded variants as well.

Do not turn off `merge_slashes` to "fix" routing without understanding its impact on URIs and access control rules.

### 2.3. Case Sensitivity

In common Linux deployments:

- `location = /health` matches `/health`.
- `location = /health` does not match `/Health` or `/HEALTH`.

Some platforms with case-insensitive filesystems differ in how Nginx matches prefix strings, so when strict accuracy is required across multiple platforms, verify the behavior in the runtime environment. The `~*` modifier is used for **case-insensitive regular expressions**, which is a different `location` type and does not carry the priority of an exact match.

## 3. Priority Order: Why Does `=` Beat Prefix and Regex?

Nginx selects a location for a request using priority rules. For a configuration that only has `location` blocks **at the same level within an HTTP `server`**, this can be understood in the following order:

1. Check `location = path`. **If the path matches completely, stop searching.**
2. If there is no exact match, find the **longest prefix** among prefix-type locations.
3. If the longest prefix has `^~`, do not test regular expressions at this search level.
4. Otherwise, test regex locations (`~`, `~*`) in declaration order; choose the **first matching regex**.
5. If no regex matches, use the **longest prefix** found.

```mermaid
flowchart TD
    S["Normalized URI path"] --> E{"Exact match location = ?"}
    E -->|Yes| EX["Select exact location; stop searching"]
    E -->|No| P["Remember longest matching prefix"]
    P --> Q{"Does longest prefix have ^~?"}
    Q -->|Yes| PX["Select that prefix"]
    Q -->|No| R{"Does any regex match in declaration order?"}
    R -->|Yes| RX["Select first matching regex"]
    R -->|No| PL["Select longest prefix"]
```

Rules for **nested locations** have additional details on how traversal and regex evaluation happen per level; the diagram above illustrates sibling location blocks to build foundational intuition. In all cases, an exact match at the level under evaluation has very high priority.

### 3.1. Direct Comparison Example

```nginx
server {
    listen 8080;

    location = /assets/logo.svg {
        return 200 "EXACT\n";
    }

    location ^~ /assets/ {
        return 200 "PREFIX CARET\n";
    }

    location ~ \.svg$ {
        return 200 "REGEX\n";
    }

    location / {
        return 200 "FALLBACK\n";
    }
}
```

Expected results:

| Request Path | Response | Why |
|---|---|---|
| `/assets/logo.svg` | `EXACT` | `=` matches identically; regex and `^~` are not tested further |
| `/assets/logo.svg?size=2` | `EXACT` | Query string does not change the matched path |
| `/assets/icon.svg` | `PREFIX CARET` | Prefix `^~ /assets/` beats regex `\.svg$` |
| `/other/icon.svg` | `REGEX` | Not under `/assets/`, regex `\.svg$` matches |
| `/assets/logo.svg/` | `PREFIX CARET` | Extra `/` prevents exact match; still under prefix `/assets/` |
| `/about` | `FALLBACK` | Only the general prefix `/` matches |

**Declaration order in the file does not let a regex defeat an exact match.** Even if `location ~ \.svg$` is written before `location = /assets/logo.svg`, the exact location is still selected for `/assets/logo.svg`.

### 3.2. Comparison Table of Location Types

| Declaration | Match Type | Characteristics |
|---|---|---|
| `location = /api/ping` | Exact | Only the matching path; stops upon match |
| `location /api/` | Prefix | Matches `/api/` and paths starting with `/api/` |
| `location ^~ /api/` | Priority prefix | When this is the longest prefix, skips regex checks at that evaluation level |
| `location ~ \.php$` | Case-sensitive regex | Can match paths ending with `.php` |
| `location ~* \.(png|jpg)$` | Case-insensitive regex | Can match `.PNG` or `.jpg` extensions |
| `location /` | General prefix | Fallback for many URIs when no higher-priority rule matches |

Be careful: `location /status` is a **prefix**, so it can also match `/status-old`. If you want only the single `/status` endpoint, `location = /status` expresses the intent more accurately.

## 4. Practical Scenario 1: Backend-Independent Health Check Endpoint

A reverse proxy serving an API sometimes needs an endpoint to verify **Nginx is receiving HTTP requests** without waiting on the backend. Use an exact location:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream api_backend {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location = /health {
            default_type text/plain;
            return 200 "nginx ok\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://api_backend;
        }

        location / {
            return 404 "not found\n";
        }
    }
}
```

Key elements:

- `/health` matches exactly and returns a result directly from Nginx.
- `/api/users` belongs to prefix `/api/` and is proxied to `api_backend`.
- `/healthz` or `/health/` does not hit the health endpoint and falls into the fallback in this example.
- Because the `/health` response does not call an upstream, it only reflects the **health of the HTTP listener on Nginx**, not proof that both backends are ready.

If a load balancer needs to check the backends as well, design a dedicated readiness endpoint suited to the system's semantics. Do not treat an HTTP 200 from Nginx as a guarantee that the entire application is working.

### 4.1. Test Matrix

Once Nginx has loaded the configuration properly and backends are running on the specified ports, try:

```bash
# Send the right Host if DNS is not modified.
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/health
curl -i -H 'Host: app.example.test' 'http://127.0.0.1:8080/health?verbose=1'

# These two paths do not match the exact health endpoint:
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/health/
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/healthz
```

Expected status codes for the four requests are **200**, **200**, **404**, and **404**, assuming no other server sharing the same `listen` interferes and the fallback block matches the example.

**Note:** `curl -H 'Host: ...'` selects the virtual host name for an HTTP request sent to IP `127.0.0.1`; it does not verify actual DNS. With HTTPS, SNI and TLS certificates also matter.

## 5. Practical Scenario 2: Special-Casing One Request Within an API Group

Suppose an API has many routes under `/api/`, but `/api/ping` needs to go to a specialized check backend or return directly.

```nginx
http {
    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location = /api/ping {
            proxy_set_header Host $host;
            proxy_pass http://api_backend;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Request-Source nginx-api;
            proxy_pass http://api_backend;
        }
    }
}
```

Both blocks have `proxy_pass`, yet their headers differ:

- `/api/ping` enters the **exact location**, where `X-Request-Source` is absent in the example.
- `/api/ping/` or `/api/orders` enters the **prefix location** `/api/`.
- `/api/ping?check=1` still enters the exact location.

This is also an example of **configuration scope**: a directive written inside one location applies only within that location and corresponding child contexts according to the directive's rules; it does not automatically "spill over" to sibling locations.

### 5.1. Pay Special Attention to the `/` on `proxy_pass`

`location =` decides **which request is handled where**. Then, the `proxy_pass` syntax decides **the URI forwarded to the backend**.

Prefix location example:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

In the simple case without URI rewrites, Nginx replaces the matched prefix `/api/` with `/`. The request `/api/users` is typically forwarded to the backend as path `/users`.

If written as:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

then `proxy_pass` has no URI after the hostname, so in the simple case the backend receives the original path `/api/users`.

For an exact location:

```nginx
location = /api/ping {
    proxy_pass http://api_backend/ping;
}
```

the request `/api/ping` is forwarded to URI `/ping` on the upstream in this case.

URI replacement rules with `proxy_pass` have special cases with rewrites, variables, and named/regex locations; check those separately. A trailing `/` on `proxy_pass` **does not make an exact location match any additional requests**.

## 6. Trailing Slash: `/api` and `/api/` Are Two Different Paths

For exact locations:

```nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Behavior:

| Request | Selected Block | Expected Result |
|---|---|---|
| `/api` | `location = /api` | Returns HTTP 301 redirect to `/api/` |
| `/api/` | `location /api/` | Proxied to upstream |
| `/api/users` | `location /api/` | Proxied to upstream |
| `/api-old` | Neither of the two blocks above | Uses another location or fallback handling |

With a prefix location ending in `/` and certain forwarding directives like `proxy_pass`, Nginx can automatically return **301** for the corresponding path missing the trailing `/`. However, using `location = /api` to explicitly define the desired behavior lets anyone reading the configuration immediately see what happens.

If the API truly wants `/api` and `/api/` to behave differently, you can place one exact block for `/api` and another exact block for `/api/`:

```nginx
location = /api {
    return 200 "API root without slash\n";
}

location = /api/ {
    return 200 "API root with slash\n";
}
```

Do not assume these two paths are equivalent just because a browser or upper-layer framework might automatically redirect or normalize one of them.

## 7. Practical Scenario 3: Static Files with Fixed Names

Certain files at the website root can be handled with exact locations to apply dedicated policies.

### 7.1. `/robots.txt`

```nginx
server {
    listen 8080;
    server_name static.example.test;

    location = /robots.txt {
        default_type text/plain;
        return 200 "User-agent: *\nDisallow: /private/\n";
    }

    location / {
        root /srv/site;
        try_files $uri $uri/ =404;
    }
}
```

`/robots.txt` receives fixed content, while other URIs are processed via the filesystem. The request `/robots.txt?ref=1` still enters the exact location because the query is not part of the matched path.

### 7.2. `/favicon.ico`

```nginx
server {
    listen 8080;
    server_name static.example.test;

    root /srv/site/public;

    location = /favicon.ico {
        access_log off;
        log_not_found off;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

In this context, Nginx looks up `/srv/site/public/favicon.ico` according to the active `root` mechanism. The configuration can reduce access logs and file-not-found error logs specifically for the favicon. The actual file still needs to exist and have appropriate read permissions to return a successful response.

This is **special-casing a single URI**. It does not "enable caching for all images." To configure cache lifetimes, you also have to consider `expires`, `Cache-Control`, proxy cache, or the corresponding content delivery mechanism.

## 8. Practical Scenario 4: Endpoint Accessible Only from Permitted Locations

For `/metrics` used to collect statistics, you can restrict clients by IP:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /metrics {
        allow 127.0.0.1;
        allow ::1;
        deny all;

        stub_status;
        access_log off;
    }

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

This example assumes Nginx was built with **`ngx_http_stub_status_module`**. It restricts access to `/metrics` to IPv4/IPv6 loopback, while other requests are forwarded to the backend.

Two points to grasp:

1. **Exact location** identifies the exact path subject to this `allow`/`deny` policy. If `location /metrics` were written instead, URIs like `/metrics-old` could also fall into that prefix.
2. **The client address Nginx sees** may be the IP of an upstream reverse proxy or load balancer in front of it. If Nginx sits behind a trusted proxy, configure real client IP handling appropriately for your trust model rather than relying on arbitrary client-sent headers.

`/metrics?format=json` will also enter the exact `/metrics` location; query parameters themselves do not create a different access context.

If stronger protection such as authentication, TLS/mTLS, or network policy is required, implement those layers depending on the environment. Exact matching helps **narrow route scope**, not replace authentication mechanisms.

## 9. When Is `location =` Not Enough?

### 9.1. Exact Match Does Not Match a Group of URIs

If you want all paths under `/api/`, use a prefix:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

If you want all `.jpg`/`.png` filenames matching a pattern, you can use a regex:

```nginx
location ~* \.(jpg|png)$ {
    root /srv/site;
}
```

If you want `/logo.png` specifically to always be handled directly without being picked up by a regex, use an exact location:

```nginx
location = /logo.png {
    root /srv/site;
}
```

These types serve **different kinds of requirements**. Do not duplicate hundreds of exact locations for URIs that can be safely grouped with a prefix or another rule.

### 9.2. Exact Match Does Not Check the HTTP Method

Configuration:

```nginx
location = /health {
    return 200 "ok\n";
}
```

evaluates the **URI**, and does not restrict it to `GET` on its own. When method restriction is needed, use an appropriate mechanism; note that `return` sends a response before the request is forwarded to a backend.

An explicit control example:

```nginx
location = /health {
    if ($request_method !~ ^(GET|HEAD)$) {
        return 405;
    }

    default_type text/plain;
    return 200 "ok\n";
}
```

This is a way to use `if` with `return` inside a location for a simple condition. Do not generalize that every directive is safe or valid inside `if`.

### 9.3. An Initial Exact Match Does Not Guarantee the Final Handler

A request that initially selects `location = /` can subsequently undergo an **internal redirect** due to `index`, `try_files`, `rewrite ... last`, or `error_page`. When the internal URI changes, Nginx can search for a `location` again.

Example:

```nginx
server {
    listen 8080;
    root /srv/site;

    location = / {
        index index.html;
    }

    location = /index.html {
        add_header X-Route exact-index always;
    }
}
```

If `/srv/site/index.html` exists, the `index` mechanism can transfer handling internally from URI `/` to `/index.html`; Nginx then selects a new location for path `/index.html`. Looking only at the first location is not enough to determine the entire processing chain.

Similarly:

```nginx
location = /legacy {
    rewrite ^ /new-route last;
}

location = /new-route {
    return 200 "new route\n";
}
```

The request `/legacy` matches the initial exact location, but `rewrite ... last` creates a new URI and triggers another location selection. Do not confuse this with `rewrite ... break`, which continues processing differently.

### 9.4. An Exact Location Does Not Determine the Virtual Host

Two different HTTP `server` blocks can both declare:

```nginx
server {
    listen 8080;
    server_name a.example.test;

    location = /health {
        return 200 "A\n";
    }
}

server {
    listen 8080;
    server_name b.example.test;

    location = /health {
        return 200 "B\n";
    }
}
```

With the same IP/port, Nginx selects the matching virtual host first, and only then selects a `location` inside that server. The `Host` header or HTTPS host selection mechanisms can produce different results even for identical paths.

### 9.5. Exact Location Does Not Distinguish Queries for Cache Keys

If `/items?id=1` and `/items?id=2` enter the same `location = /items`, that **does not mean they always share the same cache entry**. Cache key determination lives in the cache configuration, such as `proxy_cache_key`, and by default usually accounts for the request URI and related components. Route matching and cache keys are two independent concepts.

## 10. Self-Contained Lab: Observing the Match Order

To observe directly, use an Nginx configuration file serving on port 8080. Each `location` block returns a distinct string so no backend is needed. Example:

```nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        default_type text/plain;

        location = /api/ping {
            return 200 "EXACT\n";
        }

        location ^~ /api/ {
            return 200 "PREFIX_CARET\n";
        }

        location ~ \.ping$ {
            return 200 "REGEX\n";
        }

        location / {
            return 200 "FALLBACK\n";
        }
    }
}
```

**Requirement:** port 8080 is not occupied by another process. This is a complete standalone file configuration, not a fragment embedded inside an existing `http` block.

If the configuration is saved at `/absolute-path/nginx-lab.conf` (replace with a real path), you can check syntax with:

```bash
nginx -t -c /duong-dan-that/nginx-lab.conf
```

`nginx -t` only tests the configuration; it **does not start** the test Nginx instance. To run the `curl` commands below, you need to start an Nginx instance with this file or load it into the test instance in use. Avoid starting another instance competing for the same port.

After Nginx has actually loaded the configuration, try:

```bash
curl -sS http://127.0.0.1:8080/api/ping
curl -sS 'http://127.0.0.1:8080/api/ping?check=1'
curl -sS http://127.0.0.1:8080/api/ping/
curl -sS http://127.0.0.1:8080/other.ping
curl -sS http://127.0.0.1:8080/about
```

| Test Command (Path) | Expected Output | Explanation |
|---|---|---|
| `/api/ping` | `EXACT` | Exact match |
| `/api/ping?check=1` | `EXACT` | Query does not affect location matching |
| `/api/ping/` | `PREFIX_CARET` | Not exact; belongs to `/api/` prefix |
| `/other.ping` | `REGEX` | Regex `\.ping$` matches |
| `/about` | `FALLBACK` | Only `/` prefix matches |

**Try further:** reorder the `location` blocks (without changing their contents), re-test, and request `/api/ping` again. The result is still `EXACT` because file order does not override the priority of `=`.

You can add `location = /api/ping/ { return 200 "EXACT_SLASH\n"; }` to see `/api/ping/` special-cased as its own URI. Do not keep two exact blocks with the same path in the same HTTP server.

## 11. Checking and Troubleshooting Deployments

### 11.1. Verify Syntax Before Applying

```bash
nginx -v 2>&1
nginx -t
nginx -T
```

- `nginx -v` identifies the binary/version being invoked.
- `nginx -t` checks syntax and required resources to open.
- `nginx -T` tests and prints the loaded configuration from the main file and `include` files, helping spot duplicate locations, misplaced files, or unexpected routes.

`nginx -T` may print sensitive configuration data. Review/redact sensitive details before sharing for diagnostics.

When you actually want to apply changes and `nginx -t` succeeds, use the reload method appropriate for your service:

```bash
nginx -s reload
```

If the service uses `-c` or `-p`, check/reload the right instance and parameters; do not assume the binary in `PATH` is the running Nginx binary serving traffic.

### 11.2. Symptom and Cause Matrix

| Symptom | Possibilities to Check |
|---|---|
| `/health` works but `/health/` returns 404 | Expected if only `location = /health` exists |
| `/health?x=1` runs the same handler as `/health` | Expected because query does not participate in location matching |
| `/api/ping` enters the `\.ping$` regex handler | Exact block does not exist in the **selected server**, or URI was rewritten, or the configuration was not actually loaded |
| `/api/ping/` enters the `/api/` prefix | Expected: extra slash prevents exact match |
| Error log reports `duplicate location` | Two identical exact locations may be declared at the same level/server or included twice |
| Error log reports `"location" directive is not allowed here` | `location` block placed in the wrong context, e.g., outside HTTP `server` |
| `/health` returns 200 while backend API fails with 502/504 | Nginx endpoint replies directly without checking upstream health |
| A different hostname gives a different result for the same path | Check `listen`/`server_name`/default server and SNI for HTTPS |
| A seemingly different path still matches | Check URI normalization, percent-encoding, `merge_slashes`, rewrites/internal redirects |
| Headers/cache/access policy not applied as expected | Check the exact location handling the request and directive inheritance rules |

### 11.3. Logging to Observe Routing

In a test environment, you can log both the raw request-target and the URI Nginx is processing:

```nginx
http {
    log_format route_debug
        '$remote_addr "$request" request_uri="$request_uri" '
        'uri="$uri" status=$status';

    server {
        listen 8080;
        access_log /var/log/nginx/route-debug.log route_debug;

        location = /health {
            return 200 "ok\n";
        }

        location / {
            return 404 "fallback\n";
        }
    }
}
```

`$request_uri` typically reflects the original request URI with the query string; `$uri` reflects the current normalized URI and can change after internal redirects. Comparing both variables helps explain situations where the initial request and selected location differ from guesses based on the raw URL.

Log paths must have proper write permissions. In production, consider sensitive data that may appear in query strings, log volume, and data retention policies.

### 11.4. Do Not Use Exact Match as a Sole Security Solution

In a reverse proxy, a sensitive endpoint can be exposed if a policy is applied only to `location = /admin`, while paths like `/admin/` or `/admin/settings` are proxied through `location /` unprotected.

Incorrect example for **intending to protect an entire URI group**:

```nginx
location = /admin {
    deny all;
}

location / {
    proxy_pass http://127.0.0.1:9000;
}
```

This configuration denies `/admin` specifically, but does not automatically deny `/admin/` or `/admin/settings`. If you want to block or require authentication for **an entire area**, design the policy on an appropriate prefix, including cases missing the trailing slash.

Location matching, backend authentication/authorization, proxy access control, and backend URI normalization must work together. Do not rely on a single exact route to protect an entire resource tree.

## 12. Knowledge Self-Check

**Question 1.** Given `location = /ready`, does the request `/ready?detail=1` match?  
**Answer:** Yes, because the query string does not participate in `location` selection.

**Question 2.** Why does `/ready/` not enter `location = /ready`?  
**Answer:** The trailing `/` is part of the path; the two paths are different.

**Question 3.** Inside the same HTTP server with `location = /img/logo.png`, `location ^~ /img/`, and `location ~ \.png$`, where does the request `/img/logo.png` go?  
**Answer:** Exact location; the search stops immediately.

**Question 4.** `location = /health` returns 200 when the backend API is down. Is this a contradiction?  
**Answer:** No. If the exact location returns a response directly from Nginx, it does not need to connect to the backend. It is an HTTP liveness endpoint for the proxy, not an application readiness check.

**Question 5.** Can `location = /admin` be used to automatically protect all `/admin/...` URIs?  
**Answer:** No. An exact location covers only the exact matching path; sub-paths need separate rules or policies.

**Question 6.** A request initially matches `location = /`, yet the log later records `$uri` as `/index.html`. Is this necessarily a routing error?  
**Answer:** No. `index` or an internal redirect can change the URI and trigger a new `location` search.

**Question 7.** Why does swapping the order of regex and exact blocks in the file usually not change the result for the exact path?  
**Answer:** Because exact match has the highest priority according to the location selection algorithm at the level under evaluation.

## 13. Summary

`location = /path` is a tool for identifying **a single distinct HTTP path**, well-suited for health, favicon, robots, metrics, or special API endpoints. When an exact match exists, Nginx prioritizes this location before prefixes and regexes. Matching operates on the normalized URI path; **query strings do not participate**, though trailing `/`, letter case, and internal redirects can cause results to differ from expectations.

In web server and reverse proxy practice, combine exact locations with proper `server_name`/`listen`, appropriate prefix routing, upstream/TLS configuration, and complete access policies. Verify with `nginx -t`, `curl`, and access/error logs to confirm each request genuinely reaches its intended handler.

## References

- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [NGINX — Variables: `$request_uri` and `$uri`](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables)
