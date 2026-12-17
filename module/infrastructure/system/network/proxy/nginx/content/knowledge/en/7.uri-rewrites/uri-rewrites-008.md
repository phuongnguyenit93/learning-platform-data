# Scope of `if` and Risks to Verify Inside `location`

In the **URI and rewrite** chapter of the **NETWORK_PROXY_NGINX** module, the `if` directive helps Nginx make decisions based on HTTP method, variables, headers, or URI. However, `if` belongs to the **HTTP rewrite module**, not a general-purpose control statement like `if/else` in programming languages. Especially when used inside `location`, it interacts with request processing mechanics and other modules' configurations, creating risks even when the config looks reasonable.

This lesson focuses on **the scope of `if` and how to verify configuration safety inside `location`**. This forms the foundation when operating Nginx as a web server and reverse proxy via virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; it also helps design caching, WebSocket, gRPC, access control, rate limiting, logging, and backend error diagnostics.

After this lesson, you can:

- Identify valid contexts for `if` and the condition forms supported by Nginx.
- Use `if` for verified simple responses or redirects.
- Explain why wrapping proxy, static files, headers, caching, or access control inside `if` can yield unpredictable behavior.
- Distinguish `rewrite ... last` and `rewrite ... break`, and spot internal redirect loops.
- Use `map`, `location`, `try_files`, and dedicated directives when they fit better.
- Test both true and false branches using `nginx -t`, `curl`, and logs.

## 1. `if` is a rewrite module directive

Basic structure:

```nginx
if (condition) {
    # Directives allowed in this context
}
```

In Nginx's model, `if` can be placed inside **HTTP `server`** or **HTTP `location`**. It evaluates the condition when Nginx processes the request. If true, applicable directives inside the branch execute.

Example in HTTP `server`:

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        if ($request_method = TRACE) {
            return 405;
        }

        location / {
            return 200 "OK\n";
        }
    }
}
```

Example in `location`:

```nginx
server {
    listen 8080;

    location = /health {
        if ($request_method = TRACE) {
            return 405;
        }

        default_type text/plain;
        return 200 "healthy\n";
    }
}
```

In the second example, `TRACE /health` receives 405; `GET /health` is handled by `return 200`. This pattern is easy to verify because the conditional branch **terminates the request with `return`**.

**Core principle:** Do not assume that because `proxy_pass`, `try_files`, or `add_header` can appear inside `location`, all of them can be placed inside an `if` within a location. Nginx defines the **allowed context for each directive individually**. Some directives are rejected immediately during syntax checking; others allow the context yet require verifying runtime behavior and inheritance.

## 2. `if` inside `location` differs from ordinary conditional statements

Nginx processes HTTP across phases such as rewrite, location selection, access control, content handling, response filtering, and logging. The rewrite module's `if` participates in this pipeline.

```mermaid
flowchart TD
    R["HTTP Request"] --> S["Select HTTP server"]
    S --> L["Find location by URI"]
    L --> I{"if condition?"}
    I -->|True| B["Execute configured rewrite/return"]
    I -->|False| H["Continue processing location"]
    B --> Q{"Returned or rewrite last?"}
    Q -->|return| X["Send HTTP response"]
    Q -->|rewrite last| L2["Change URI and re-search location"]
    Q -->|other| H
    L2 --> L
    H --> C["Content handler, proxy, file, response"]
```

This diagram shows common branches, not the full internal processing order of Nginx.

When an `if` sits inside a `location`, Nginx can use an **internal location configuration** for the conditional branch. This affects how certain modules retrieve settings at execution time. You cannot safely assume directives inside the true branch merely "append" onto the parent context like sequential statements.

Three questions must always be checked:

1. **Valid in syntax/context?** Check `Syntax` and `Context` for each directive.
2. **Which phase does it run in?** Rewrite, access, content, and header filter phases do not work like a sequential function.
3. **What is the final request behavior?** Is there a `return`, internal redirect, proxy, file read, or fallback?

That is why explicitly tested conditions that only execute `return` are far easier to maintain than an `if` trying to alter multiple content-handling directives.

## 3. Supported condition forms

| Condition | Purpose | Example |
|---|---|---|
| Variable test | True/false by value | `if ($arg_debug)` |
| `=` | String equality | `if ($request_method = TRACE)` |
| `!=` | String inequality | `if ($scheme != https)` |
| `~` | Case-sensitive regex | `if ($uri ~ ^/api/)` |
| `~*` | Case-insensitive regex | `if ($http_user_agent ~* bot)` |
| `!~`, `!~*` | Regex does not match | `if ($request_method !~ ^(GET|HEAD)$)` |
| `-f`, `!-f` | Regular file test | `if (-f $request_filename)` |
| `-d`, `!-d` | Directory test | `if (-d $request_filename)` |
| `-e`, `!-e` | Path existence test | `if (-e $request_filename)` |
| `-x`, `!-x` | File executable test | `if (-x $request_filename)` |

### 3.1. Truthy and falsy values

In modern Nginx, a single-variable condition is considered false when the variable is **empty** or `0`. Other strings are generally considered true.

```nginx
location = /debug {
    if ($arg_verbose) {
        return 200 "verbose enabled\n";
    }

    return 200 "verbose disabled\n";
}
```

| Request | `$arg_verbose` value | Expected result |
|---|---|---|
| `/debug` | Empty | Disabled |
| `/debug?verbose=1` | `1` | Enabled |
| `/debug?verbose=0` | `0` | Disabled |
| `/debug?verbose=true` | `true` | Enabled |
| `/debug?verbose=` | Empty | Disabled |

If logic depends on a specific value, prefer explicit comparison like `if ($arg_verbose = 1)` to minimize ambiguity.

### 3.2. No ordinary `else` syntax

Nginx has no `else` in the style of C, JavaScript, or Python:

```nginx
# Not valid Nginx configuration syntax:
# if ($arg_mode = a) {
#     ...
# } else {
#     ...
# }
```

Nginx also does not natively support `&&` and `||` operators like programming languages. To group multiple conditions, consider `map` at the `http` level, multiple virtual hosts, or separate locations. Do not nest arbitrary `if` blocks as if writing a scripting language.

### 3.3. File checks with `if` have limitations

`-f`/`-d`/`-e` tests depend on filesystem paths and permissions. `$request_filename` is derived from the URI and active `root`/`alias`; results can differ from expectations if Nginx already rewrote the URI.

If the goal is *"serve file if it exists; otherwise call app"*, `try_files` fits better because it directly describes the file-check sequence and fallback.

## 4. Using `if` with `return` for simple conditions

A straightforward case is rejecting requests by method at a specific endpoint:

```nginx
server {
    listen 8080;

    location = /health {
        if ($request_method !~ ^(GET|HEAD)$) {
            return 405;
        }

        default_type text/plain;
        return 200 "ok\n";
    }
}
```

Expected behavior:

- `GET /health`: 200 with body `ok`.
- `HEAD /health`: 200, no body sent per HTTP HEAD.
- `POST /health`: 405.
- `GET /health?details=1`: still selects exact location `/health`; queries do not affect location matching.
- `GET /health/`: does not match this exact location; behavior depends on other locations.

This example illustrates the directive. In real APIs, also review `OPTIONS` policy, `Allow` header, and client HTTP contract requirements.

Another example:

```nginx
location = /experiment {
    if ($arg_block = 1) {
        return 403;
    }

    return 200 "experiment ok\n";
}
```

The query parameter `block` tests the condition, **not as a security mechanism**. Clients can modify the value freely; never substitute this kind of check for backend authentication or authorization.

### Why not use `if` to redirect an old hostname?

When domains are separated by `server_name`, you can use:

```nginx
server {
    listen 80;
    server_name old.example.test;
    return 301 https://new.example.test$request_uri;
}
```

This states the goal directly. Avoid putting `if ($host = old.example.test)` in every location just to redirect a hostname. Hardcoding the target domain also reduces the risk of redirecting based on client-supplied `Host` values.

If TLS terminates at an upstream load balancer, Nginx may see `$scheme` as `http` even when the client uses HTTPS. An `if ($scheme != https)` condition placed without context can trigger a redirect loop. Base such rules on proxy architecture and configured trusted headers.

## 5. `rewrite` inside `if`: distinguishing `last` and `break`

`rewrite` modifies the URI via regular expression. Two key flags:

| Flag | Behavior after rewrite in location | Risk to check |
|---|---|---|
| `last` | Ends rewrite chain, searches for a new `location` for the new URI | May enter another location or loop |
| `break` | Stops further rewrite directives, continues in current location | URI may have changed while content handler did not |
| `redirect` | Returns a temporary external redirect | Client sends a new request if it follows |
| `permanent` | Returns a 301 external redirect | Client-side permanent redirect |

Example with `last`:

```nginx
server {
    listen 8080;

    location = /legacy {
        if ($arg_version = 2) {
            rewrite ^ /v2 last;
        }

        return 200 "legacy\n";
    }

    location = /v2 {
        return 200 "version 2\n";
    }
}
```

`GET /legacy?version=2` rewrites internally to URI `/v2`, then Nginx selects `location = /v2`. The client does not see HTTP 301/302. Query strings are usually kept when the replacement omits a new query; this can also affect forwarded requests and cache keys.

Example with `break`:

```nginx
server {
    listen 8080;

    location = /old {
        if ($arg_mode = new) {
            rewrite ^ /new break;
        }

        return 200 "CURRENT LOCATION; uri=$uri\n";
    }

    location = /new {
        return 200 "NEW LOCATION\n";
    }
}
```

With `/old?mode=new`, the current URI becomes `/new`, yet processing stays in `/old`, so the response comes from the old location's `return`.

**`break` does not mean keeping the original URI**; it means that particular rewrite does not trigger a new location search. Another directive afterward can still generate an internal redirect.

### 5.1. `rewrite ... last` loop

Dangerous configuration:

```nginx
server {
    listen 8080;

    location /loop/ {
        if ($arg_retry = 1) {
            rewrite ^ /loop/ last;
        }

        return 200 "OK\n";
    }
}
```

`GET /loop/item?retry=1` enters prefix `/loop/`, changes URI to `/loop/`, and looks up the same location again. Since `retry=1` remains in the query, the condition stays true.

Nginx limits internal redirects to avoid infinite loops. Requests can end with **500 Internal Server Error** and a log message like `rewrite or internal redirection cycle`.

The solution is designing a target path with a stopping condition that does not return to the old condition. Do not raise retries or timeouts to mask a routing loop.

### 5.2. Rewrite and `proxy_pass`

In an HTTP reverse proxy:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://backend;
}
```

Request `/legacy/users` can be proxied with current URI `/api/users`. If `proxy_pass` adds a URI part like `http://backend/prefix/`, prefix replacement has an **exception** when the URI was rewritten with `break` in the same location: the URI part specified in `proxy_pass` may be ignored.

Therefore, verify the exact URI received at the backend. Do not assume from the `proxy_pass` string alone that it always overwrites paths by a single formula in every rewrite scenario.

## 6. Biggest risk: using `if` to control content handlers

Inside a location, Nginx handles proxying, file reading, response headers, caching, and access control through distinct modules. Placing them in `if` branches easily creates surprising interactions.

### 6.1. Selecting `proxy_pass` by wrapping two conditional branches

Pattern to avoid:

```nginx
# Illustrates an approach that should not be applied:
#
# location /api/ {
#     if ($http_x_canary = 1) {
#         proxy_pass http://canary_backend;
#         proxy_set_header X-Canary yes;
#     }
#
#     proxy_pass http://main_backend;
# }
```

Directives have specific contexts, and certain directives inside `if in location` may be accepted without behaving like "enter branch then skip everything outside" in a sequential program. Never rely on line order to deduce which upstream gets chosen.

A better design is **computing an upstream selection variable with `map`** or separating explicit routes. Then keep one `proxy_pass` and all needed headers inside the location.

### 6.2. Headers and inheritance rules

Example requiring testing:

```nginx
location /api/ {
    add_header X-Base "api" always;

    if ($arg_debug = 1) {
        add_header X-Debug "enabled" always;
    }

    return 200 "OK\n";
}
```

Some directives like `add_header` permit the `if in location` context, yet **inheritance does not always mean additive merging**. Moreover, a response may be generated after an internal redirect in another location. Test both with and without `?debug=1`, inspecting all response headers with `curl -i`.

If a consistent set of headers must apply to every request, prefer declaring them in a stable context; use variables generated by `map` when values need to vary.

### 6.3. `root`, `alias`, and file checks

If the goal is finding a file or falling back to a backend, use `try_files`:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location / {
        try_files $uri $uri/ @app;
    }

    location @app {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

If a matching file or directory exists, Nginx continues in the current context. If all checks fail, it transfers to the named location `@app`. This mechanism is far more purpose-built than using `if (-f $request_filename)` and placing `proxy_pass`, `root`, or `alias` inside branches.

### 6.4. Caching, rate limiting, and authentication

Directives like `proxy_cache_path`, `limit_req_zone`, and `limit_conn_zone` are typically declared in `http`; directives applying them sit in `server`/`location` per their contexts. Do not put entire suites of these directives inside `if` to "enable when condition is true."

For authorized resources, do not use client-supplied headers or query parameters as access checks. Use the backend, `auth_request`, or an auth module aligned with your trust model, alongside `allow`/`deny`, rate limits, and TLS.

## 7. `map` replaces conditional logic when values are reused

`map` belongs to the `http` context. It creates variables from input values, allowing location directives to stay clean and consistent.

### 7.1. Choosing primary or canary upstream

```nginx
http {
    upstream main_backend {
        server 127.0.0.1:9001;
    }

    upstream canary_backend {
        server 127.0.0.1:9002;
    }

    map $http_x_canary $chosen_backend {
        default main_backend;
        1       canary_backend;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://$chosen_backend;
        }
    }
}
```

One `proxy_pass` applies consistently; the variable merely selects the backend. This example relies on declared upstream names; if variables hold dynamic hostnames outside declared groups, review Nginx's resolver/DNS rules. Also control who can send the `X-Canary` header, as client-supplied headers are not a security control.

### 7.2. WebSocket: `map` is usually simpler than `if`

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_read_timeout 1h;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

No need to wrap `proxy_set_header` in `if ($http_upgrade)`. The system still requires a backend supporting WebSockets, proper client handshakes, and timeouts suited for long-lived connections.

### 7.3. Cache: bypass and no-store via variable

```nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2 keys_zone=api_cache:10m inactive=10m max_size=1g;

    map $http_authorization $skip_cache {
        default 1;
        ''      0;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_cache api_cache;
            proxy_cache_bypass $skip_cache;
            proxy_no_cache $skip_cache;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

`proxy_cache_bypass` controls reading from cache; `proxy_no_cache` controls writing responses to cache. Real systems must also evaluate cookies, access rights, response headers, cache keys, and HTTP methods. This example illustrates **context and variable usage**, not a complete production cache policy.

## 8. Use `location` instead of conditions checking URI

If the condition is essentially *"request goes to a certain path"*, use the location matching algorithm directly.

```nginx
server {
    listen 8080;

    location = /health {
        return 200 "proxy alive\n";
    }

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location / {
        return 404;
    }
}
```

No need to write `if ($uri = /health)` inside `location /`. `location = /health` matches exact path `/health` and still matches `/health?x=1` because queries do not participate in location matching.

### 8.1. Protecting a group of paths

If the goal is blocking an entire admin area:

```nginx
server {
    listen 8080;

    location = /admin {
        return 403;
    }

    location ^~ /admin/ {
        return 403;
    }

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

This covers both `/admin` and subpaths starting with `/admin/`. Using only `if ($uri = /admin)` leaves `/admin/settings` unprotected. In real deployments, test normalized URIs and ensure the backend still enforces corresponding authorization.

### 8.2. When conditions by HTTP method are needed

Two patterns carry different semantics:

```nginx
location = /health {
    if ($request_method !~ ^(GET|HEAD)$) {
        return 405;
    }
    return 200 "ok\n";
}
```

```nginx
location /reports/ {
    limit_except GET {
        deny all;
    }
    proxy_pass http://127.0.0.1:9000;
}
```

The first pattern returns 405 conditionally; the second uses `limit_except` with the access module, typically returning 403 when the method is disallowed. Inside `limit_except GET`, HEAD is also permitted per Nginx rules. Choose based on status requirements, access control, and application handling.

## 9. Rewrites can send requests to a different location

When `rewrite ... last` runs, Nginx re-searches for a location using the new URI. Example:

```nginx
server {
    listen 8080;

    location = /legacy {
        if ($arg_migrate = 1) {
            rewrite ^ /api/v2 last;
        }
        return 200 "legacy\n";
    }

    location /api/ {
        if ($request_method = TRACE) {
            return 405;
        }

        proxy_pass http://127.0.0.1:9000;
    }
}
```

With `GET /legacy?migrate=1`:

1. Exact `location = /legacy` is selected.
2. Condition is true; rewrites to `/api/v2`.
3. `last` causes Nginx to re-select a location.
4. Prefix `/api/` is chosen and logic in the new location runs.
5. An upstream request to the backend may be issued.

Thus check not only the initial location, but whether the **target location** has adequate access controls, proxy headers, cache policy, timeouts, and authentication. A rewrite changing the route can expose an unintended path to a resource if backend and Nginx enforce different rules.

Common diagnostic variables:

| Variable | Meaning |
|---|---|
| `$request_uri` | Original request URI, usually including query string |
| `$uri` | Current normalized URI path; can change via rewrite/internal redirect |
| `$args` | Current query string |
| `$request_method` | HTTP method of the request |
| `$upstream_addr` | Upstream address contacted, if any |

Do not use `$uri` and `$request_uri` interchangeably.

## 10. Self-contained lab: testing conditional branches

This lab runs HTTP on loopback `127.0.0.1:18080`. Handlers return responses straight from Nginx, requiring no backend.

```nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        default_type text/plain;

        location = /health {
            if ($request_method !~ ^(GET|HEAD)$) {
                return 405;
            }
            return 200 "healthy\n";
        }

        location = /flags {
            if ($arg_debug = 1) {
                return 200 "debug=on\n";
            }
            return 200 "debug=off\n";
        }

        location = /legacy {
            if ($arg_to = new) {
                rewrite ^ /new last;
            }
            return 200 "legacy\n";
        }

        location = /new {
            return 200 "new handler; uri=$uri\n";
        }

        location / {
            return 404 "not found\n";
        }
    }
}
```

Suppose the file is saved at `/opt/lab/nginx-if.conf`. Before running, test:

```bash
nginx -t -c /opt/lab/nginx-if.conf
```

`nginx -t` **only validates configuration**; it does not start Nginx. To test with `curl`, start or load the file into the appropriate test instance. Avoid sharing ports, PIDs, or prefixes with a running Nginx instance.

Once the instance listens on `127.0.0.1:18080`:

```bash
curl -i http://127.0.0.1:18080/health
curl -i -X TRACE http://127.0.0.1:18080/health
curl -I http://127.0.0.1:18080/health

curl -i http://127.0.0.1:18080/flags
curl -i 'http://127.0.0.1:18080/flags?debug=1'
curl -i 'http://127.0.0.1:18080/flags?debug=0'

curl -i http://127.0.0.1:18080/legacy
curl -i 'http://127.0.0.1:18080/legacy?to=new'
curl -i http://127.0.0.1:18080/new
```

| Request | Status | Expected body or result |
|---|---|---|
| GET `/health` | 200 | `healthy` |
| TRACE `/health` | 405 | Handled by `return 405` branch |
| HEAD `/health` | 200 | No HTTP body |
| GET `/flags` | 200 | `debug=off` |
| GET `/flags?debug=1` | 200 | `debug=on` |
| GET `/flags?debug=0` | 200 | `debug=off` |
| GET `/legacy` | 200 | `legacy` |
| GET `/legacy?to=new` | 200 | `new handler; uri=/new` |
| GET `/new` | 200 | `new handler; uri=/new` |

Also test `/health/`: it does not match exact `/health`. In this lab it enters the fallback and gets 404.

When changing configuration, run `nginx -t`, reload the right test instance, and re-run the test matrix. Two branches both returning 200 do not prove the same handler executed; inspect bodies, headers, and URIs.

## 11. Diagnosing errors when using `if` in `location`

### 11.1. Distinguish syntax errors from runtime errors

| Symptom | Possibility | Verification method |
|---|---|---|
| `directive is not allowed here` | Directive does not support `if in location` context | Read directive's `Context` docs, move to valid level |
| `unknown directive` | Typo or module absent/not loaded | Check `nginx -V`, modules, and spelling |
| Header appears in only one branch | Inheritance rules or differing contexts | `curl -i` with and without condition |
| `rewrite ... last` routes wrong | New URI matches another location | Log `$uri`/`$request_uri`, test new route |
| 500 and `internal redirection cycle` | Looping rewrite or fallback lacking stop condition | Trace URI sequence after each rewrite |
| `proxy_pass` sends wrong URI | Rewrite + URI part of `proxy_pass` | Log path on backend side |
| Request bypasses auth or rate limit | Internal redirect reached a location without the policy | Check both source and target URIs |
| Requests differing only by query hit wrong cache | Improper cache key/bypass | Inspect key, cookies, auth, and response headers |
| WebSocket handshake fails | Upgrade/Connection headers or HTTP version | Check `map`, location, and backend |
| Backend returns 502/504 | Upstream error, connection failure, or timeout | Error log, upstream address/time, and target service |

A configuration can pass `nginx -t` yet still misprocess requests at runtime. Therefore, test every `if` for at least **condition true, condition false, boundary paths, and error cases**.

### 11.2. Use logs to trace URIs

Illustrative configuration snippet, declared inside `http`:

```nginx
log_format rewrite_trace
    '$remote_addr "$request" '
    'request_uri="$request_uri" uri="$uri" args="$args" '
    'status=$status upstream="$upstream_addr"';

access_log /var/log/nginx/rewrite-trace.log rewrite_trace;
```

`$request_uri` shows the original URI; `$uri` is the current URI when the log entry is written, potentially rewritten. A single access log line does not record every intermediate location. When needed, combine test response headers, error logs, and `rewrite_log on;` in a controlled environment.

Watch log write permissions, sensitive data in query strings, and performance impact when verbose logging is enabled.

### 11.3. Verify the exact binary and loaded configuration

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
nginx -T
```

`nginx -T` helps inspect the main file and all `include`s, though it can print sensitive config data. If the service uses `-c`, `-p`, or runs inside a container, verify the right binary and startup flags.

Once `nginx -t` succeeds and you want to apply config in an appropriate environment:

```bash
nginx -s reload
```

After reloading, still send requests and verify actual status, headers, URI, and backend.

## 12. Solution selection table

| Need | Mechanism to consider | Watch out for |
|---|---|---|
| Return 405 when method is TRACE on one route | Simple `if` + `return 405` | Test GET/HEAD/TRACE |
| Redirect old hostname to new hostname | Dedicated HTTP `server_name` + `return 301` | TLS, Host, and target URL |
| Match one fixed path | `location = /path` | Do not confuse `/path` with `/path/` |
| Separate API and WebSocket | Separate locations | Proxy headers and timeouts |
| Pick upstream from variable | `map` + one `proxy_pass` | Trusted header source, resolver/URI |
| Set header for WebSocket | `map $http_upgrade` | Backend supports upgrade |
| Check file then fall back to backend | `try_files` + `@named_location` | `root`/`alias` and file permissions |
| Rate limit requests by IP | `limit_req_zone` and `limit_req` | Context and real client IP |
| Skip cache when Authorization present | `map` + `proxy_cache_bypass`/`proxy_no_cache` | Not a complete cache policy |
| Authenticate sensitive resources | Backend, `auth_request`, or auth module | Never trust self-set query/headers |
| Conditional URI rewrite | `rewrite ... last/break` | Loops and target location |
| Restrict methods by permission | `limit_except` + access/auth module | 403 vs. 405 status differences |

## 13. Applied exercises

### Exercise 1. Result of a variable condition

```nginx
location = /check {
    if ($arg_debug = 1) {
        return 200 "DEBUG\n";
    }

    return 200 "NORMAL\n";
}
```

**Question:** What do `/check`, `/check?debug=1`, `/check?debug=0`, and `/check/` receive?

**Answer:** The first three URIs receive `NORMAL`, `DEBUG`, and `NORMAL` respectively. `/check/` does not match the exact location, so its outcome depends on remaining locations.

### Exercise 2. Spotting a loop

```nginx
location /api/ {
    if ($arg_rewrite = 1) {
        rewrite ^ /api/ last;
    }
    proxy_pass http://127.0.0.1:9000;
}
```

**Question:** What problem can `GET /api/items?rewrite=1` encounter?

**Answer:** The new URI `/api/` selects the same location again, the query still contains `rewrite=1`, so the condition stays true and creates an internal redirect loop, likely returning 500.

### Exercise 3. Protecting a group of URIs

**Question:** Why is `if ($uri = /admin) { return 403; }` insufficient to block all admin URLs?

**Answer:** It only checks the exact URI `/admin`. URI `/admin/settings` does not equal `/admin`. You need a location/policy covering the whole route tree and backend permission checks.

### Exercise 4. Difference between `last` and `break`

```nginx
location = /old {
    rewrite ^ /new break;
    return 200 "old handler; uri=$uri\n";
}

location = /new {
    return 200 "new handler\n";
}
```

**Question:** Which handler does `/old` enter? What changes if `last` is used?

**Answer:** With `break`, the request continues inside `/old` even though `$uri` becomes `/new`. With `last`, Nginx re-searches for a location and can enter `location = /new`.

### Exercise 5. WebSocket configuration

**Question:** Need to check `$http_upgrade` and set the `Connection` header. Should you use `if` inside the location?

**Answer:** You can avoid `if` by using `map $http_upgrade $connection_upgrade` in `http`; use `proxy_set_header Connection $connection_upgrade;` and `proxy_set_header Upgrade $http_upgrade;` inside the WebSocket location.

### Exercise 6. Refactoring file serving

**Question:** What should replace an `if (-f $request_filename)` conditional chain and proxy fallback?

**Answer:** Use `try_files $uri $uri/ @backend;` with a named location `@backend`. This is the built-in mechanism for file/directory checks and fallback.

### Exercise 7. Why is `nginx -t` not enough?

**Answer:** `-t` validates syntax/contexts and some configuration resources; it does not prove headers are right in every branch, rewrites do not loop, policies cannot be bypassed, or the backend receives the exact URI. Runtime testing is mandatory.

## 14. Review checklist for `if` inside `location`

When editing a config containing `if`, verify in order:

1. **Valid context:** Is `if` inside HTTP `server`/`location`? Do child directives support `if in location`?
2. **Branch intent:** Does the branch only do a simple `return`/rewrite or attempt to swap an entire handler?
3. **Variable source:** Method, URI, query, header, or client IP? Can the client forge the value?
4. **Truthiness and regex:** Are empty/`0` values, case sensitivity, and pattern writing accurate?
5. **URI change:** Using `last` or `break`? Does the new URI re-enter the same condition?
6. **Final location:** Are auth, cache, rate limits, logging, and proxy headers preserved?
7. **Backend:** Are path, query, method, `Host`, and forwarding headers correct?
8. **Protocol:** Are HTTPS, WebSocket, and gRPC configured properly at the final handler?
9. **Testing:** Did you run `nginx -t` and test true/false branches, boundary paths, and error requests?
10. **Observability:** Do logs capture original URI, current URI, status, and upstream for investigation?

## 15. Conclusion

The `if` directive in Nginx is part of the **HTTP rewrite module**. When used inside `location`, it should serve short, predictable, easily verifiable conditions—especially when branches terminate with `return`. It does not replace dedicated routing, auth, static file, caching, and rate-limiting mechanisms.

For reverse proxies fronting multiple backends, a stable design places `map` and `upstream` in `http`, separates `location` blocks by path, keeps proxy handlers in a clean context, and verifies all internal redirects. Syntax checking is the starting step; **testing both conditional branches at runtime** is what confirms actual behavior.

## References

- [NGINX — ngx_http_rewrite_module: if](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#if)
- [NGINX — ngx_http_rewrite_module: rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
- [NGINX — ngx_http_core_module: location and try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [NGINX — ngx_http_map_module: map](https://nginx.org/en/docs/http/ngx_http_map_module.html#map)
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
