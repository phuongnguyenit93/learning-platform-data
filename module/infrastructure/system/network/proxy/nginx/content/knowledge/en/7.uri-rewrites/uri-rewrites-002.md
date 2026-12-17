# External Redirects vs. Internal Request Routing

## 1. Goals and context

In the **URI and rewrite** chapter of the **NETWORK_PROXY_NGINX** module, a URL can change in two very different ways:

- **External redirect:** Nginx returns an HTTP 3xx status code and a `Location` header to tell the client to make a new request to another URL. Browsers usually update the displayed URL.
- **Internal redirect/rewrite:** Nginx changes the URI or switches to another `location` **within the same request processing flow**, typically without sending a 3xx code to the client. The URL the user sees remains the original URL.

Distinguishing these two mechanisms is fundamental to operating Nginx as a web server, reverse proxy, virtual host, and upstream router. When deploying TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging, understanding which URI the client sent, which URI Nginx is currently processing, and which URI the backend receives helps prevent redirect loops, lost query strings, and routing errors.

**Expected outcomes:** Learners correctly use `return`, `rewrite` with `last`/`break`, `try_files`, `index`, and `error_page`; explain the impact on URL, status, query string, method, and `location` selection; and verify with `curl` instead of guessing from configuration.

Target examples:

- User opens `/old-docs` and is sent to the new `/docs`: requires an **external redirect**.
- User opens `/users/42` while Nginx actually serves `/index.html` of an SPA: requires **internal routing**.
- Client calls `/api/v1/orders`, and Nginx rewrites it to `/v2/orders` before sending it to the backend: that is an **internal URI transformation** at the proxy, not necessarily a client-facing redirect.

## 2. Following the request flow

```text
                           CLIENT
                             |
                       GET /old-page
                             |
                             v
                           NGINX
                             |
                   +---------+----------+
                   |                    |
            External redirect     Internal routing
                   |                    |
          HTTP 301/302/307/308     rewrite / try_files /
          Location: /new-page     index / error_page
                   |                    |
          Client sends request     Nginx re-selects location
          GET /new-page            or transfers to handler
                   |                    |
          Client URL changes       Client URL stays the same
                   |                    |
                   +---------+----------+
                             |
                       Return content
```

| Criterion | External redirect | Internal routing |
| --- | --- | --- |
| Immediate result | Client receives a 3xx response and `Location` | Nginx continues processing the request, usually returning a final 200/403/404/... |
| Additional request | Client must issue a new request if it chooses to follow `Location` | Does not require the client to send a new request |
| URL in browser | Usually changes when the client follows the redirect | Preserves the URL sent by the client |
| Control rules | Client decides whether to follow the redirect | Nginx decides the next `location`/handler |
| Impact on method | Depends on the 3xx code and client behavior | Usually preserves method with `rewrite`/`try_files`, with exceptions for `error_page` |
| Examples | HTTP → HTTPS, old URL → canonical URL | SPA fallback, try file then proxy, rewrite path before proxying |

Distinguish between a **3xx response sent by Nginx** and a 3xx response from the backend forwarded by Nginx. Both can cause the client to redirect; check access logs, headers, and configuration to identify the source of the redirect.

## 3. Directive for external redirects: `return`

### 3.1. Basic structure

```nginx
location = /old-guide {
    return 301 /guide;
}
```

When the client requests `/old-guide`, Nginx returns HTTP 301 with `Location` pointing to `/guide` (depending on configuration, Nginx may generate an absolute-URL `Location`). The client decides whether to send a follow-up request to the new path. Nginx does not serve the content of `/guide` in the same request because of the command above.

For redirects with an explicit target, `return` is usually easier to read than `rewrite` because no regular expression is needed.

Example of redirecting from HTTP to HTTPS:

```nginx
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}
```

`$request_uri` is the original URI sent by the client, including the query string. The URL `http://app.example.com/products?id=42` is directed to `https://app.example.com/products?id=42`. The target domain should be a verified hostname, not taken directly from a client-controlled parameter.

### 3.2. Choosing 301, 302, 307, or 308

| Code | Nature | Method behavior when client follows redirect | Common scenario |
| --- | --- | --- | --- |
| **301 Moved Permanently** | Permanent redirect | Some clients may change POST to GET when following the redirect | Path permanently moved to canonical URL |
| **302 Found** | Temporary redirect | Some clients may change POST to GET | Testing, temporary destination change |
| **307 Temporary Redirect** | Temporary | Client must preserve method and body when following the redirect per standard | Temporarily moving an API with POST/PUT |
| **308 Permanent Redirect** | Permanent | Client must preserve method and body when following the redirect per standard | Permanently moving an endpoint that must preserve method |

Codes 301/302 do not guarantee that the original method/body will be kept when the client automatically follows the redirect. For write APIs, choose 307/308 when method and body must be preserved; still consider whether the client is authorized and whether the body should be re-sent to the target. Nginx supports 308 as a redirect code since version 1.13.0; check the installed version when deploying on older systems.

Do not use permanent 301/308 to test a route that may soon change, because clients and caches can remember the redirect. During development, usually use 302 or 307 first; switch to permanent codes once the URL policy is stable.

### 3.3. Absolute and relative `Location` headers

In many configurations, when writing `return 301 /new-path;`, Nginx may emit an absolute `Location` by default. Directives such as `absolute_redirect`, `server_name_in_redirect`, and `port_in_redirect` affect how Nginx constructs `Location` for generated redirects. Therefore, **inspect the actual header** using `curl -i`; do not assume the `Location` format solely from a leading `/` in the configuration.

## 4. The `rewrite` directive and flags

Syntax:

```nginx
rewrite regex replacement [flag];
```

Nginx matches the regular expression against the current URI and replaces it with `replacement`. `regex` can use capture groups, referenced as `$1`, `$2`,... in the replacement. The trailing flag decides whether to continue processing inside Nginx or send a redirect to the client.

| Flag | Behavior |
| --- | --- |
| `last` | Stops the current rewrite group and **searches for a location again** using the new URI |
| `break` | Stops the current rewrite group and **keeps the currently processing location** |
| `redirect` | Returns an external redirect with code **302**, if the replacement produces a redirect |
| `permanent` | Returns an external redirect with code **301**, if the replacement produces a redirect |
| No flag | Continues running rewrite directives in the current group in order; then proceeds per module mechanics |

Do not confuse `last` with "permanent redirect"; that flag name only describes **how internal rewrite processing works**.

Example of a redirect with a dynamic URL pattern:

```nginx
location ~ ^/articles/([0-9]+)/?$ {
    rewrite ^/articles/([0-9]+)/?$ /blog/$1 permanent;
}
```

When requesting `/articles/42`, the client receives a 301 to `/blog/42`. If the problem is simply changing a single fixed URL, using `return` is simpler and easier to test.

**Regex note:** The URI is normalized by Nginx before `location` lookup; do not write regexes assuming unprocessed dots, `%XX` sequences, or raw slashes from the raw request. See Section 8 to distinguish `$request_uri` and `$uri`.

## 5. Minimal lab: comparing external redirect and internal rewrite

### 5.1. Preparation

Use an Nginx instance running on a lab machine, with `curl` and permission to edit configuration files. The test commands use port `8088` on `127.0.0.1` to avoid affecting production servers. In the example, the configuration file sits in the `http` context, such as a file included by `http { ... }`. Confirm the include location with `sudo nginx -T` instead of guessing your distribution's directory layout.

Add the following configuration to a file included by Nginx under `http`:

```nginx
server {
    listen 127.0.0.1:8088 default_server;
    server_name rewrite.lab.test;
    default_type text/plain;

    # A: Client receives 302 and a new URL.
    location = /external-old {
        return 302 http://rewrite.lab.test:8088/external-new$is_args$args;
    }

    location = /external-new {
        add_header X-Lab-Handler external-target always;
        return 200 "EXTERNAL TARGET\n";
    }

    # B: URI is changed inside Nginx; search for location again.
    location /legacy/ {
        rewrite ^/legacy/(.*)$ /modern/$1 last;
    }

    location /modern/ {
        add_header X-Lab-Handler internal-target always;
        return 200 "INTERNAL TARGET\nuri=$uri\nargs=$args\nrequest_uri=$request_uri\n";
    }

    # Does not match any case above.
    location / {
        return 404 "NO MATCH\n";
    }
}
```

Explanation:

- `location = /external-old` matches only that exact path and explicitly returns code 302.
- `$is_args$args` appends the query string if the request has a query; `$is_args` is `?` when parameters exist and empty when none exist.
- Request `/legacy/widget?color=blue` is **internally** changed to `/modern/widget?color=blue` by `rewrite ... last`; Nginx looks up `location /modern/` again.
- `$request_uri` records the original URI in the request; `$uri` reflects the normalized URI that can change during rewrites; `$args` is the current query.
- `return 200` inside `/modern/` is only an output point for observation. In practice, the final handler could be static files or `proxy_pass` to a backend.

Check syntax and reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

If the system does not use systemd, `sudo nginx -s reload` can be used when Nginx is already running. If port 8088 is already in use, pick another port across **all** commands and configuration in the lab.

### 5.2. Test the external redirect

Use `curl -i` to see headers and body, without `-L` on the first test:

```bash
curl --noproxy '*' -i \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old?campaign=summer'
```

Key output:

```http
HTTP/1.1 302 Moved Temporarily
Location: http://rewrite.lab.test:8088/external-new?campaign=summer
```

Other headers may vary. There is no `EXTERNAL TARGET` body yet because the client has only received a redirect instruction.

Have curl follow `Location` using `-L`:

```bash
curl --noproxy '*' -i -L --max-redirs 5 \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old?campaign=summer'
```

The output will contain **two responses** in sequence: 302 first, then 200 from `/external-new`, with `X-Lab-Handler: external-target` and body `EXTERNAL TARGET`. In a browser, the URL normally changes to `/external-new?campaign=summer`.

### 5.3. Test internal routing

```bash
curl --noproxy '*' -i \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/legacy/widget?color=blue'
```

Expected result:

```http
HTTP/1.1 200 OK
X-Lab-Handler: internal-target

INTERNAL TARGET
uri=/modern/widget
args=color=blue
request_uri=/legacy/widget?color=blue
```

The response has no 302/301 and does not require `curl -L`. The client sent **one** request to `/legacy/widget`, and Nginx routed internally to the `/modern/` handler. The browser's displayed URL remains `/legacy/widget?color=blue`.

You can use `curl -v` to clearly distinguish requests:

```bash
curl --noproxy '*' -v \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/legacy/widget?color=blue'
```

In the trace there will be one request line for `/legacy/widget?color=blue`; the URI `/modern/widget` is an internal processing path and does not appear as a new HTTP request sent by curl.

## 6. `last` and `break`: re-select location or not?

Neither of these flags generates an HTTP 3xx redirect, but they decide how Nginx chooses the next handler.

### 6.1. `last`: the new URI goes through `location` selection

```nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    root /srv/www;
    try_files $uri =404;
}
```

The client requests `/old/manual.pdf`; Nginx changes the URI to `/new/manual.pdf` and re-selects `location /new/`. The corresponding file is looked up under `/srv/www/new/manual.pdf`. The client does not see the new URI if Nginx serves the file successfully.

If the new URI again matches a rewrite leading back to the old URI, a loop can occur. Nginx limits the number of rewrite iterations that trigger location re-selection (typically up to 10 cycles); exceeding the limit can return HTTP 500 and log a cycle error in the error log.

### 6.2. `break`: keep the current handler

Suppose a backend at `127.0.0.1:3000` accepts the API at `/v2/...`, while clients still call `/old-api/...`:

```nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /v2/$1 break;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_pass http://127.0.0.1:3000;
}
```

With request `GET /old-api/orders?id=5`:

1. `rewrite` changes the internal URI to `/v2/orders` and keeps the query `id=5`.
2. `break` ends the current set of rewrite directives and does **not** look for another `location /v2/`.
3. The current `proxy_pass` sends the request to the backend at `http://127.0.0.1:3000/v2/orders?id=5`.
4. The client URL remains `/old-api/orders?id=5`.

In this `break` example, `proxy_pass` has **no URI part after the upstream address**. This is the appropriate way to write it when the URI has just been rewritten and continues processing in the current proxy location. When using `proxy_pass` with a URI part alongside `rewrite ... break`, special processing rules apply: the URI in `proxy_pass` may be ignored and Nginx sends the modified URI; test explicitly before using in production.

### 6.3. Side-by-side comparison

| Case | Flag | Next handler |
| --- | --- | --- |
| `rewrite ^/a/(.*)$ /b/$1 last;` | `last` | Re-selects location for `/b/...` |
| `rewrite ^/a/(.*)$ /b/$1 break;` | `break` | Continues in the current location with the new URI |
| `rewrite ^/a/(.*)$ /b/$1 redirect;` | `redirect` | Returns 302 to client |
| `rewrite ^/a/(.*)$ /b/$1 permanent;` | `permanent` | Returns 301 to client |

Do not put `return` after `rewrite ... break` as if `break` were a simple sequential jump: `break` stops execution of rewrite module directives in the current set. To observe the modified URI, use an appropriate static/proxy handler or configure an example with `last` as in Section 5.

## 7. Other internal routing mechanisms besides `rewrite`

### 7.1. `try_files`: check files then switch to a fallback URI

For SPA applications, routes like `/app/users/42` are handled by client-side JavaScript, but Nginx needs to return the same `index.html` file when no matching file is found.

Example:

```nginx
location /app/ {
    root /srv/nginx-lab;
    index index.html;
    try_files $uri $uri/ /app/index.html;
}
```

Condition: `/srv/nginx-lab/app/index.html` must actually exist and Nginx must have read permission.

- `$uri`: test a file matching the URI.
- `$uri/`: test a directory matching the URI.
- `/app/index.html`: the last parameter is the **fallback URI**; Nginx performs an internal transfer to this URI if the prior checks find nothing.

Request `/app/users/42` can receive the contents of `index.html` with HTTP 200 while the URL remains `/app/users/42`. When the fallback file is missing or the path is misconfigured, an internal redirect loop may appear; check `root`, file permissions, and `error.log`.

For a directory serving only static files, replace the SPA fallback with `=404`:

```nginx
location /assets/ {
    root /srv/nginx-lab;
    try_files $uri =404;
}
```

Do not route all API 404s to the SPA page, because API clients may receive HTTP 200 HTML instead of a resource error.

### 7.2. `index` can also trigger an internal redirect

```nginx
location /docs/ {
    root /srv/nginx-lab;
    index index.html;
}
```

When `/docs/` points to a directory containing `index.html`, the index module can create an internal redirect to `/docs/index.html`. The new URI may match another location, depending on configuration. This is not an HTTP 301/302, but how Nginx internally selects a file.

### 7.3. `error_page` transfers to a URI or named location

Custom error page:

```nginx
error_page 404 /errors/not-found.html;

location = /errors/not-found.html {
    root /srv/nginx-lab;
    internal;
}
```

Nginx can transfer internally to `/errors/not-found.html` when encountering a 404 within the configuration scope; the status code sent to the client remains 404 unless the directive is configured to override the code. `internal` prevents clients from calling this location directly from outside.

When `error_page` transfers to a new **URI**, Nginx can convert the method of a non-GET/HEAD request to GET before processing that URI. This is an important exception when comparing internal routing with external redirects.

You can transfer processing into a named location for proxy fallback:

```nginx
location /media/ {
    root /srv/nginx-lab;
    try_files $uri @media_backend;
}

location @media_backend {
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:3000;
}
```

If the media file exists, Nginx serves the file. Otherwise, it transfers internally to `@media_backend` without the client receiving a 3xx. A named location is an internal control target inside Nginx; the client cannot directly request a URI named `@media_backend` as a public path. With `proxy_pass` inside a named location, avoid declaring an additional URI part, as this is not a location type where a URI prefix can be determined for replacement.

## 8. Query strings and URI variables: the most error-prone area

### 8.1. `$request_uri`, `$uri`, and `$args`

| Variable | Meaning |
| --- | --- |
| `$request_uri` | The **original** full URI as sent by the client, including query string; typically unchanged during internal rewrites |
| `$uri` | The **currently processed** normalized URI, which can change through rewrites/internal redirects; does not contain query |
| `$args` | The current query string, which can be modified during processing |
| `$is_args` | `?` if a query string is currently present, otherwise an empty string |
| `$scheme` | The scheme Nginx sees for the direct request (usually `http` or `https`) |

Suppose the client sends `/legacy/item?color=blue` and Nginx internally rewrites it to `/modern/item`:

```text
$request_uri = /legacy/item?color=blue
$uri         = /modern/item
$args        = color=blue
$is_args     = ?
```

**Be careful when a proxy/load balancer sits in front:** `$scheme` reflects the connection to Nginx, not necessarily the original scheme at the client if TLS was terminated at another proxy. Design header forwarding and trusted proxy lists properly instead of making assumptions.

### 8.2. `rewrite` preserves the old query string by default

Example:

```nginx
rewrite ^/lookup$ /search?source=legacy last;
```

If the original request is `/lookup?q=nginx`, Nginx normally appends the old query, resulting in `/search?source=legacy&q=nginx`.

To drop all old query parameters in `rewrite`, add a `?` at the end of the replacement:

```nginx
rewrite ^/lookup$ /search?source=legacy? last;
```

The new URI is `/search` and the new query contains only `source=legacy`. The trailing `?` here is `rewrite` control syntax; it is not a character shown in the final URL.

To **preserve the original query** when using `return`:

```nginx
return 302 https://app.example.com/new-path$is_args$args;
```

To preserve both path and query:

```nginx
return 301 https://app.example.com$request_uri;
```

Do not accidentally write `?fixed=1$is_args$args`, because if a query already exists, this produces two `?` characters. If the target already has a fixed query and needs the original query appended, join with `&` when parameters exist, or write appropriately controlled logic.

### 8.3. Do not confuse proxy path changes with browser redirects

Example:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

When a client calls `/api/users`, the backend normally receives `/users` due to `proxy_pass` URI prefix replacement. **This is not an HTTP redirect** and does not change the URL in the browser. If you omit the trailing `/` after the upstream:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

the backend normally receives the original URI `/api/users` (assuming no prior rewrite). The two configurations differ by a single slash yet noticeably affect the backend path.

For a URI rewritten with `break` inside a proxy location, revisit the rules in Section 6.2 and test real URLs rather than mechanically applying the two cases above.

## 9. Distinguishing redirects, rewrites, and errors using `curl`

### 9.1. Inspect the first response

```bash
curl -i --noproxy '*' \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old'
```

Observe status 302 and the `Location` header. If you only view the body after another tool automatically follows redirects, it is easy to mistake it for internal routing by Nginx.

### 9.2. Follow redirects in a controlled way

```bash
curl -v -L --max-redirs 5 --noproxy '*' \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old'
```

`-L` tells curl to send another request to the URL in `Location`. `--max-redirs` caps redirect hops to detect loops and prevent infinite execution.

For APIs using POST, do not carelessly use `curl -X POST -L` to "prove POST is preserved": method behavior across 301/302 has its own rules, and `-X` can mask the method curl would actually use. To test properly, send a request with a body (e.g., `--data`), choose the redirect code deliberately, and inspect the request at the backend/trace.

### 9.3. Verify an internal rewrite

```bash
curl -i --noproxy '*' \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/legacy/item?id=42'
```

If the lab configuration is correct, the final response is 200 with `uri=/modern/item` while `request_uri=/legacy/item?id=42`. There is no `Location` header and no new HTTP request from the client.

### 9.4. Symptom matrix

| Observed symptom | Interpretation |
| --- | --- |
| `301/302/307/308` and `Location` header | Redirect to client, unless inspecting a response processed by a special intermediary |
| One 200 response, URL stays `/legacy/...` while `/modern/...` handler serves content | Internal rewrite with location re-selection |
| One 200 response for an SPA route not existing on disk | Likely `try_files` fallback to index |
| 500 error, error log mentions internal redirect or rewrite cycle | Likely a loop across locations/URIs |
| Backend receives a path different from the public URL | Check `rewrite`, `proxy_pass` with URI, `try_files`, and location |
| HTTP → HTTPS redirect repeats | Check multiple proxies, scheme headers, and HTTPS enforcement logic in both Nginx and backend |

HTTP 200 alone **does not** prove whether a rewrite occurred or not. To be certain, combine configuration, request line, headers, logging, and target handler checks.

## 10. Logging and loop diagnostics

In the `http` context, you can define a log format to inspect the incoming URI and post-processing URI:

```nginx
log_format rewrite_lab
  '$remote_addr "$request" status=$status '
  'original="$request_uri" current="$uri" args="$args" '
  'upstream="$upstream_addr" upstream_status="$upstream_status"';
```

In the `server` being tested:

```nginx
access_log /var/log/nginx/rewrite-lab-access.log rewrite_lab;
```

`$request_uri` reflects the original request, while `$uri` when logged typically shows the current URI after rewrites or internal redirects. With `error_page` or named locations, correlate logs, configuration, and actual state to identify the final handler. If the system has data protection rules, avoid accidentally logging queries containing tokens or sensitive data.

Check directly on the host:

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Log paths may vary by distribution and configuration. `nginx -T` prints all included configuration and may contain sensitive data; share only sanitized excerpts.

### 10.1. External loops and internal loops

- **External loop:** Nginx or the backend repeatedly returns 301/302 pointing to URLs that lead back to one another. `curl -L --max-redirs 5` detects this via multiple requests and an exceeded-limit error.
- **Internal loop:** `rewrite`/`try_files`/`index`/`error_page` causes Nginx to repeatedly re-select a URI or location within the same request. Users usually see HTTP 500, and the error log warns of an internal redirection/rewrite cycle.

The two loop types have different fixes. For external loops, check `Location` targets, HTTPS rules, and proxy headers. For internal loops, inspect `last`, fallback URIs, target files, and location matching order; do not try to "fix" it by increasing timeouts.

### 10.2. Configuration pitfalls

1. **Using `last` when needing to keep the proxy location:** The new URI may match a different location, preventing the expected `proxy_pass` from running.
2. **Using `break` when needing to switch locations:** Nginx stays in the current handler, so configuration for the target URI is not applied.
3. **SPA fallback missing `index.html`:** `try_files ... /index.html` can lead to a cycle or 500 error.
4. **Adding `return 301` too early:** Clients/caches can remember the destination for a long time; makes reverting or re-testing the old path difficult.
5. **Forgetting the query string:** `return` does not automatically append the query if the manually written target URL omits the appropriate variables.
6. **Using user input as a redirect URL:** For example, `return 302 $arg_next;` with an unvalidated parameter can become an **open redirect**. Only allow targets from an allowlist or use trusted fixed destinations.
7. **Using `$host` directly to redirect to a canonical domain:** Host from the request can be manipulated by the client if not properly constrained. For canonical redirects, prefer a fixed hostname like `https://app.example.com$request_uri`.
8. **Calling `rewrite ... permanent` to migrate a POST API that must keep its method:** The `permanent` flag produces 301. If method preservation semantics are required, use 307/308 via `return` and verify client compatibility.

## 11. Comprehensive lab exercise

In a lab environment (do not apply directly to production), complete the following tasks using syntax-checked configuration files and recorded `curl` outputs.

### Task 1 — Temporary and permanent redirects

Configure `/docs-old` to return 302 to `/docs`, then switch it to 301. Both times, use `curl -i` to record status and `Location`, then `-L` to observe the next request. Explain why 301 can be cached longer and should not be used for a test route that is still changing frequently.

### Task 2 — Internal rewrite using regex

Configure `/legacy/users/42?view=full` to rewrite to `/modern/users/42?view=full` via `rewrite ... last`. Print `$request_uri`, `$uri`, and `$args` in the final handler. Prove that the client only sent one request to the legacy URL.

### Task 3 — Comparing `last` and `break`

Create two locations handling `/old-api/orders`:

- One flow using `last` with an executing `location /v2/`.
- One flow using `break` and `proxy_pass` directly in the original location.

Explain which handler executes and which URI the backend receives. You may run a small HTTP backend on port 3000 logging the path to verify. The two flows should use **two different prefixes** so they do not create a routing conflict.

### Task 4 — SPA fallback

Prepare `/srv/nginx-lab/app/index.html`. Test `/app/index.html`, `/app/users/42`, and `/assets/missing.js`. The SPA route should return the index contents when no matching file exists, while missing static assets must return 404.

### Task 5 — Loop investigation

Intentionally create a rule where the new URI matches the same prior rewrite, only in the lab. Record the status and error log; restore the rule immediately after gathering evidence. Compare this with an alternating 302 redirect loop between two URLs traced using `curl -L --max-redirs 5`.

### Acceptance criteria

- Distinguish a 3xx response with `Location` from an internal rewrite returning the final response without requiring a new request.
- Correctly explain 301/302/307/308 codes and their consequences for methods when clients follow redirects.
- Know when to choose `return` for fixed-URL redirects and `rewrite` when regex/URI modification is needed.
- Demonstrate that `last` re-selects `location`, whereas `break` keeps the current location.
- Use `$request_uri`, `$uri`, and `$args` properly and intentionally preserve or adjust queries.
- Know how to verify `try_files`, `index`, `error_page`, and named locations; find loop causes in logs.
- Support findings strictly with configuration and actual `curl` outputs, not relying on displayed URLs or a single 200 code.

## 12. References

- [NGINX: ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html) — `return`, `rewrite`, `last`, `break`, `redirect`/`permanent` flags.
- [NGINX: ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — `location`, `try_files`, `error_page`, URI variables, `internal`.
- [NGINX: ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_pass` URI and rewrites in proxied locations.
- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html) — virtual host and location selection.
- [curl manual](https://curl.se/docs/manpage.html) — `-i`, `-v`, `-L`, `--max-redirs`, `--resolve` for testing.
