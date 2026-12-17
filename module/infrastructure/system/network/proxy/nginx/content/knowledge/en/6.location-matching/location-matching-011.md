# Internal Redirects and Re-Selecting `location` in Nginx

In the **Location** chapter of the **NETWORK_PROXY_NGINX** module, finding a `location` block **is not necessarily the end of the routing process**. While processing an HTTP request, Nginx can perform an **internal redirect**: altering the URI being processed or jumping to a named location, and then continuing that request in another processing context. With an internal redirect to a URI, Nginx **searches for a `location` again** based on the new URI.

This knowledge is especially important when building Nginx as a web server and reverse proxy: returning `index.html`, serving SPA apps, using `try_files`, switching error pages, rewriting URLs, falling back to backends, coordinating upstreams, load balancing, and pinpointing exactly where TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, or logging take effect.

Example:

```nginx
server {
    listen 8080;

    location = /old {
        rewrite ^ /new last;
    }

    location = /new {
        return 200 "Đang xử lý tại /new\n";
    }
}
```

Client sends `GET /old`. Nginx first selects `location = /old`; the `rewrite ... last` line changes the URI to `/new` and triggers **re-selecting `location`**. The result is the response produced by `location = /new`. The client does not receive HTTP 301/302 and does not have to send another request itself.

After this lesson, you will be able to:

- Distinguish internal redirects, external redirects, and subrequests.
- Describe the process of re-selecting a `location` when the URI changes.
- Recognize common triggers such as `index`, `try_files`, `rewrite ... last`, `error_page`, and `X-Accel-Redirect`.
- Distinguish `rewrite ... last` from `rewrite ... break` and jumping to `location @name`.
- Predict changes in `$uri`, `$request_uri`, and query strings.
- Spot redirect loops, inspect access logs and error logs, and build a lab reproducing the behavior.

## 1. One Request Can Be Processed by Multiple Locations Sequentially

When Nginx receives an HTTP request, it chooses the matching virtual host from the listening socket and host name, and then selects a `location` for the current URI. Normal selection checks exact matches (`=`), prefixes (`^~` or regular prefixes), and regexes (`~`, `~*`) according to priority rules.

An **internal redirect** can take one request through steps like these:

```mermaid
flowchart TD
    A["Client: GET /old"] --> B["Select server by listen/Host"]
    B --> C["Search location for URI /old"]
    C --> D["location = /old"]
    D --> E["rewrite to /new with last"]
    E --> F["Update current URI"]
    F --> G["Search location for URI /new again"]
    G --> H["location = /new"]
    H --> I["Generate HTTP response for client"]
```

On each re-lookup by URI, Nginx applies the `location` selection rules to the **current URI**, without being locked to the initially chosen block. A `location =` may win on the first pass, yet after an internal redirect the request is still evaluated anew against the new path.

There are two types of internal transfer to distinguish:

1. **Internal redirect to a regular URI**, such as `/index.html` or `/new`: updates the URI, then re-runs matching `location` lookup.
2. **Transfer to a named location**, such as `@app`: jumps straight to the named location's config, **without re-running the URI-based location selection algorithm** in the usual way.

An internal redirect still belongs to **the same client-side request**. It does not open a new HTTP connection from the client to Nginx, even though the final handler may open an upstream connection to proxy the request to a backend.

## 2. Internal Redirect Differs from External Redirect and Subrequest

These concepts are easily confused because all relate to redirecting processing.

| Mechanism | Who Executes the Next Step? | Does Client Receive 3xx and Send New Request? | Example |
|---|---|---|---|
| Internal redirect to URI | Nginx | No | `rewrite ^ /new last;`; `try_files ... /index.html;` |
| Internal redirect to named location | Nginx | No | `try_files ... @app;`; `error_page 404 = @fallback;` |
| External redirect | Client following `Location` header | Yes, if client chooses to follow redirect | `return 301 /new;` |
| Subrequest | Nginx creates a secondary processing request inside the parent request | Does not trigger a new client request | `auth_request`, `mirror`, or related internal mechanisms |

### 2.1. External Redirect Asks the Client to Go to a New URL

```nginx
location = /old {
    return 301 /new;
}
```

The client receives a 301 response with a `Location` header. Browsers normally send a **new HTTP request** to `/new`. You can verify with `curl -i` (to see only the 301) and `curl -i -L` (to follow the redirect).

Conversely:

```nginx
location = /old {
    rewrite ^ /new last;
}
```

Nginx continues processing inside the current request. The client is still requesting `/old`, yet the final handler can live inside `location = /new`.

**Consequence:** If `/new` behaves identically under both mechanisms, the visible body may look the same, yet the HTTP request count, response status, and URL the client sees in the address bar are different.

### 2.2. Subrequest Does Not Mean Changing the Parent Request's URI

A module such as `auth_request` can issue a subrequest to an authorization endpoint, and then return to processing the main request. That is an auxiliary task with its own context; do not use the term internal redirect to describe every subrequest.

Likewise, a request Nginx sends out to a backend via `proxy_pass` is an **upstream request**, not automatically an internal redirect. Internal redirects happen only when directives or modules perform internal redirection via their corresponding mechanism.

## 3. `$request_uri`, `$uri`, and `$args` During Processing

To diagnose internal redirects, distinguish the **URI sent by the client** from the **URI Nginx is processing**.

| Variable | Practical Meaning | Can Change on Internal Redirect? |
|---|---|---|
| `$request_uri` | Initial request URI, normally including original path and query string | Normally retains original request value |
| `$uri` | Current normalized URI, **excluding query string** | Yes |
| `$document_uri` | Another name for `$uri` | Yes |
| `$args` | Current query string, without leading `?` | Possibly, if rewrite/transfer alters args |
| `$arg_name` | Value of query parameter named `name` (if present) | Depends on current args |

Suppose the client requests:

```http
GET /legacy/item?id=42 HTTP/1.1
Host: app.example.test
```

If Nginx executes:

```nginx
location = /legacy/item {
    rewrite ^ /api/item last;
}

location = /api/item {
    default_type text/plain;
    return 200 "original=$request_uri current=$uri args=$args\n";
}
```

With this example, the expected response looks like:

```text
original=/legacy/item?id=42 current=/api/item args=id=42
```

The `rewrite` line adds no new query, so the original query is preserved in this case. If a rewrite replaces the query or `try_files` uses a destination URI with `?`, the `$args` value can change. Do not use `$request_uri` instead of `$uri` when you need the **final processing path**.

### 3.1. Request URI and Normalized URI

Nginx performs location matching on the normalized URI according to its mechanism, including resolving `.`/`..` segments, percent-encoding, and merging consecutive `/` slashes when `merge_slashes on` (the default).

Therefore, the raw path in the request does not always match `$uri` even before an internal redirect. When debugging sensitive paths, verify both normalization rules and rewrites; another proxy layer, CDN, or backend may also normalize paths in its own way.

Query strings like `?id=42` **do not participate** in `location` selection, yet can be forwarded to the backend, logs, or cache keys depending on configuration.

## 4. `rewrite ... last`: Change URI and Search for Location Again

The `rewrite` directive belongs to the HTTP rewrite module. Inside an HTTP `location`, the `last` flag tells Nginx to end the current rewrite chain and **start a new location search pass** for the rewritten URI.

Example:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /v1/profile {
        rewrite ^ /v2/profile last;
    }

    location = /v2/profile {
        default_type text/plain;
        return 200 "profile-v2\n";
    }

    location / {
        return 404;
    }
}
```

Processing flow:

1. Request `/v1/profile` selects `location = /v1/profile`.
2. `rewrite ^ /v2/profile last;` changes the current URI to `/v2/profile`.
3. Nginx searches for a `location` again.
4. `location = /v2/profile` is selected and returns `200 profile-v2`.

Even though `location = /v1/profile` won on the first match pass, it does not retain control after `last`.

### 4.1. `rewrite ... last` Differs from `rewrite ... break`

This is an important practical distinction:

| Flag | After a Successful Rewrite Inside a Location | Commonly Observed Outcome |
|---|---|---|
| `last` | Ends current rewrite set and re-runs `location` lookup for the new URI | Can execute another location's handler |
| `break` | Stops executing further rewrite directives, **staying inside the current location** | Subsequent directives continue in the already-selected location |
| `redirect` | Returns external redirect (normally 302) when replacement qualifies | Client may send a new request |
| `permanent` | Returns external redirect 301 | Client may send a new request |

The two configs below illustrate different outcomes.

**Using `last`:**

```nginx
server {
    listen 8080;

    location = /old {
        rewrite ^ /new last;
    }

    location = /new {
        return 200 "NEW LOCATION\n";
    }
}
```

Request `/old` is handled by `location = /new`.

**Using `break`:**

```nginx
server {
    listen 8080;

    location = /old {
        rewrite ^ /new break;
        return 200 "STILL IN OLD LOCATION; uri=$uri\n";
    }

    location = /new {
        return 200 "NEW LOCATION\n";
    }
}
```

Request `/old` continues running in the `location = /old` context and returns the line starting with `STILL IN OLD LOCATION`, even though `$uri` changed to `/new`.

Using `break` does not mean the URI stays unchanged: the difference is **not actively triggering a new location search at that rewrite step**. Subsequent directives or other mechanisms can still trigger an internal redirect later.

### 4.2. When Combined with `proxy_pass`

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://backend;
}
```

In this example, request `/legacy/users` is rewritten to `/api/users` and continues inside the same location. `proxy_pass` has no URI component after the hostname; Nginx can forward the modified URI to the backend.

Avoid writing a config with `rewrite ... break` assuming the URI part of `proxy_pass http://backend/some-prefix/;` always applies via initial prefix replacement. When the URI has been changed inside the location and processing continues with `break`, `proxy_pass` rules have an exception: the URI component specified in `proxy_pass` can be ignored and the entire modified URI forwarded.

To keep configs accurate, choose a clean pattern and verify the URI the backend actually receives.

## 5. `try_files`: Check Files, Then Potentially Internal Redirect

`try_files` is a very common directive in web servers, PHP apps, and SPAs. It checks the existence of files or directories under the active `root`/`alias`.

Example:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location = /index.html {
        add_header X-Route "exact-index" always;
    }
}
```

Step-by-step explanation:

1. Nginx receives a URI, e.g., `/products/42`, and selects `location /`.
2. `try_files` tests object `$uri` on the filesystem.
3. If absent, it tests directory `$uri/`.
4. If all file/directory check options miss, the final argument `/index.html` creates an **internal redirect to that URI**.
5. Nginx searches for a `location` again, and can select `location = /index.html`.

**Common point of confusion:** When `try_files` finds a file/directory among the tested arguments, Nginx continues processing in the **current context**. There is no rule saying "every successful file check must re-run location lookup." However, another module handling a directory or file afterward, such as `index`, can still cause an internal redirect at the next step.

### 5.1. The Last Argument of `try_files` Has Multiple Forms

| Final Form | Meaning |
|---|---|
| `/index.html` | When no preceding file/directory is found, internal redirect to URI `/index.html` |
| `/index.php?$args` | Internal redirect to `/index.php`, carrying the current query |
| `@backend` | Jumps directly to named location `@backend` |
| `=404` | Ends with HTTP 404 if no matching target is found |
| `=403` | Returns HTTP 403 if no matching target is found |

Example for API/static web:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        root /srv/site/public;

        location / {
            try_files $uri $uri/ @app;
        }

        location @app {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }
    }
}
```

If a file is found, Nginx serves it under the current configuration. If not, the request goes to `@app` to be proxied. Inside a **named location**, `proxy_pass` should use the form without a URI (`http://app_backend`), because ordinary prefix-location URI replacement does not apply to named locations.

### 5.2. Avoiding SPA Loops When Falling Back to a Missing File

Familiar SPA configuration:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Works normally when `index.html` actually exists and is accessible. If the new URI `/index.html` re-enters `location /`, yet the `index.html` file itself **does not exist**, `try_files` will transfer to `/index.html` again. This can cause an internal redirect loop and Nginx returns 500.

To detect this early and establish a clean fallback, separate an exact location for the target file:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location = /index.html {
        try_files /index.html =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

When `index.html` is missing, the exact location returns 404 instead of redirecting repeatedly to the same URI. This config is only one logic-protection option; ensure `root`, file read permissions, and SPA serving policies fit the application.

## 6. `index`: Entering a Directory, Redirecting to an Index File

Another example needing no `rewrite`:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location = / {
        index index.html;
    }

    location = /index.html {
        add_header X-Location "exact-index" always;
    }
}
```

Suppose `/srv/site/public/index.html` exists. With request `/`:

1. Nginx selects `location = /`.
2. The `index` module looks up a matching index file in the directory.
3. Nginx can perform an **internal redirect to `/index.html`**.
4. Location lookup runs again and selects `location = /index.html`.

Thus, a directive like `index index.html;` can cause the final request to be served by a **different location** from the initial block. If the file does not exist, handling also depends on other config settings like autoindex, 403 error, or fallbacks.

Do not confuse `index` with `try_files`. `index` specifically searches for index files for directory URIs; `try_files` checks explicit files/directories and only transfers to the final URI/named location when earlier checks fail.

## 7. `error_page`: Handling Errors via Another Location

`error_page` lets you select a URI or named location to serve an error page or perform a fallback. Example:

```nginx
server {
    listen 8080;
    root /srv/site;

    error_page 404 /errors/404.html;

    location / {
        try_files $uri =404;
    }

    location = /errors/404.html {
        internal;
    }
}
```

Suppose `/srv/site/errors/404.html` exists. When a request file lookup fails:

1. `try_files ... =404` causes the request to generate a 404 error.
2. `error_page 404 /errors/404.html;` triggers an **internal redirect** to the error page URI.
3. Nginx searches for a `location` again for `/errors/404.html`.
4. The exact location with `internal;` allows using the target URL during internal processing; direct external client requests to that URI are denied per the `internal` policy.

In standard `error_page 404 /errors/404.html;` form, the HTTP status still reflects the original 404 error code, even though the body comes from a separate file. To **intentionally change the status**, you can use `error_page 404 =200 /some-uri;` when appropriate for the application's requirements.

### 7.1. When Handling Errors from Upstream

With HTTP reverse proxying, Nginx normally forwards error statuses from the backend by default. For Nginx to apply `error_page` to HTTP error responses received from upstream, configure `proxy_intercept_errors on;` in the appropriate scope:

```nginx
http {
    upstream api_pool {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        error_page 502 503 504 = @unavailable;

        location /api/ {
            proxy_intercept_errors on;
            proxy_pass http://api_pool;
        }

        location @unavailable {
            default_type application/json;
            return 503 '{"error":"service temporarily unavailable"}';
        }
    }
}
```

In the example above, errors in the list `502`, `503`, `504` are handled by Nginx via the named location when conditions match; the final response gets status **503** from `return 503`.

Do not interpret `proxy_intercept_errors on;` as a mechanism that fixes timeouts or brings the backend back up. It is a way to pick a response/fallback. Check error logs, upstream status, connect times, and response times to investigate the real cause.

### 7.2. HTTP Status and Method After Error Redirect

When `error_page` internally redirects to a **regular URI**, requests using methods other than `GET`/`HEAD` may have their method changed by Nginx to `GET` for the error-page handling step as described in module documentation. Therefore, do not use an `error_page` path assuming the original body/method are always passed intact to the new handler.

When a fallback needs to preserve method and URI, a named location is usually more suitable because transfer jumps straight to the handler; still verify how the backend handles method, body, and headers.

## 8. Named Location: `location @app`

A named location takes the form:

```nginx
location @fallback {
    # Handling configuration when invoked by internal redirect
}
```

It has no path starting with `/` for clients to call directly. Nginx **does not select `@fallback` via regular URI matching**; only supported internal mechanisms transfer to a named location.

Example:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location / {
        try_files $uri $uri/ @fallback;
    }

    location @fallback {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

For request `/products/42` without a matching file or directory, `try_files` transfers to `@fallback`, where the request is proxied to the backend.

Difference from target URI `/index.html`:

- **Redirect to URI:** Nginx updates `$uri` accordingly and **searches for a location again** by URI.
- **Redirect to named location:** Nginx jumps straight to the `@fallback` context, normally **keeping the current URI** so the backend processes the original path.

Named locations are declared inside HTTP `server`. They are not used to write a new virtual host and are not an HTTP endpoint clients can reach at URL `/@fallback`.

### 8.1. Named Location Is Not an External Redirect

```nginx
location = /old {
    error_page 418 = @special;
    return 418;
}

location @special {
    return 200 "handled internally\n";
}
```

Request `/old` can enter `@special` via `error_page`. The client does not receive an HTTP 301/302 redirect; the final status and body come from the named handler per configuration.

Note: `418` in this example is a simulated code to trigger the fallback branch, carrying no real backend error meaning.

## 9. `X-Accel-Redirect`: Upstream Can Request an Internal Redirect

An HTTP backend can return an `X-Accel-Redirect` header asking Nginx to transfer processing internally to another URI. This is a common pattern where the application handles authentication/authorization and hands off file delivery to Nginx.

Concise example:

```nginx
server {
    listen 8080;
    root /srv/private-data;

    location /download/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location /protected-files/ {
        internal;
        alias /srv/private-data/;
    }
}
```

Suppose the backend verifies download permission and returns a response with header:

```http
X-Accel-Redirect: /protected-files/report.pdf
```

When Nginx processes this header under an appropriate config, the request transfers internally to URI `/protected-files/report.pdf` and Nginx selects the corresponding location to read the file. Clients should not be allowed to read the file directly at that URI without passing through the control flow; `internal;` blocks direct external requests to the protected location.

**Safety note:** Allow only trusted backends to issue `X-Accel-Redirect` into planned file zones. The application must verify access rights and avoid letting users control paths arbitrarily. `alias` placement, file read permissions, and symlink policies must also be reviewed.

The `X-Accel-Redirect` header can be ignored with an appropriate `proxy_ignore_headers X-Accel-Redirect;` setting. Hence, check both proxy config and actual upstream responses if a file download flow does not behave as expected.

## 10. Internal Redirect Loops and Safety Limits

Because an internal redirect can restart `location` selection, a misconfiguration can create a **logical infinite loop**.

Intentional error example:

```nginx
server {
    listen 8080;

    location = /a {
        rewrite ^ /b last;
    }

    location = /b {
        rewrite ^ /a last;
    }
}
```

Path:

```text
/a → location = /a → rewrite /b
   → location = /b → rewrite /a
   → location = /a → ...
```

Nginx caps the number of internal redirects (normally at most **10**) to keep one request from running forever. When the limit is exceeded, the request normally ends with **500 Internal Server Error** and the error log shows a message like:

```text
rewrite or internal redirection cycle
```

Loops can also happen in SPA configs:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

If `/index.html` does not exist or is not found under the right `root`, the request can repeatedly loop back to the fallback. The fix is verifying the real file/directory, adding a valid stopping point like `=404` in an exact location, or redesigning the fallback.

Do not fix this by raising limits or disabling error checks; fix the redirection chain so it **has a terminating point**.

## 11. Location Priority Rules Still Hold on Re-Lookup

Suppose the configuration is:

```nginx
server {
    listen 8080;

    location = /original {
        rewrite ^ /files/report.pdf last;
    }

    location ^~ /files/ {
        return 200 "FILE PREFIX\n";
    }

    location ~ \.pdf$ {
        return 200 "PDF REGEX\n";
    }

    location / {
        return 200 "DEFAULT\n";
    }
}
```

Request `/original`:

1. Matches exact `location = /original`.
2. Rewrites URI to `/files/report.pdf` with `last`.
3. Re-runs the location matching algorithm.
4. Longest prefix `^~ /files/` is selected; regex `\.pdf$` is not applied at that search level.
5. Returns `FILE PREFIX`.

If `location ^~ /files/` is changed to `location /files/`, regex `\.pdf$` can win on the new lookup pass and return `PDF REGEX`.

**Key message:** Each location lookup for a new URI follows the priorities of that **new URI**. Do not use the lookup order of the original URI to predict the final handler.

With nested locations, searching has more per-level detail than the example above. When a configuration has nested locations and regexes, evaluate each level and test directly.

## 12. Standalone Lab: Observing Internal Redirects via Responses

The following lab needs no backend or static files. Each handler returns a distinct string, making it easy to identify execution flow with `curl`.

Save the content to `nginx-lab.conf` in a test directory, substituting real paths when running:

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        default_type text/plain;

        # A. Change URI and re-select location.
        location = /old {
            rewrite ^ /new last;
        }

        location = /new {
            return 200 "NEW LOCATION uri=$uri\n";
        }

        # B. Change URI yet stay in old location.
        location = /break-demo {
            rewrite ^ /new break;
            return 200 "BREAK LOCATION uri=$uri\n";
        }

        # C. error_page transfers to internal URI.
        location = /error-demo {
            error_page 418 =200 /fallback;
            return 418;
        }

        location = /fallback {
            internal;
            return 200 "INTERNAL FALLBACK uri=$uri\n";
        }

        # D. Jump directly into named location.
        location = /named-demo {
            error_page 418 = @named_handler;
            return 418;
        }

        location @named_handler {
            return 200 "NAMED LOCATION uri=$uri\n";
        }

        # E. External redirect for comparison.
        location = /external {
            return 302 /new;
        }

        location / {
            return 404 "NO MATCH\n";
        }
    }
}
```

### 12.1. Test and Run

First check syntax with the right Nginx binary and saved file:

```bash
nginx -t -c /duong-dan-thuc-te/nginx-lab.conf
```

`nginx -t` **does not start** the instance. To observe results, run a test Nginx instance with this config or load it into an existing test instance, ensuring port `127.0.0.1:18080` is free. If running a separate instance, also check prefix, PID path, and log paths to avoid colliding with a live Nginx instance.

Once the config is loaded, run:

```bash
curl -i http://127.0.0.1:18080/old
curl -i http://127.0.0.1:18080/break-demo
curl -i http://127.0.0.1:18080/error-demo
curl -i http://127.0.0.1:18080/named-demo
curl -i http://127.0.0.1:18080/fallback
curl -i http://127.0.0.1:18080/external
```

| Test Path | Expected Primary Result | Reason |
|---|---|---|
| `/old` | `200 NEW LOCATION uri=/new` | `last` triggers re-selecting `location = /new` |
| `/break-demo` | `200 BREAK LOCATION uri=/new` | `break` preserves old context even though URI changed |
| `/error-demo` | `200 INTERNAL FALLBACK uri=/fallback` | `error_page ... =200` transfers internally and changes status |
| `/named-demo` | `200 NAMED LOCATION uri=/named-demo` | Direct jump to `@named_handler`, URI unchanged |
| `/fallback` directly | `404` | `location = /fallback` has `internal;` |
| `/external` | `302` and `Location` header | External redirect, client decides whether to follow |

Also run:

```bash
curl -i -L http://127.0.0.1:18080/external
```

This follows the external redirect from `/external` to `/new` to contrast with internal redirect `/old`. For `/old`, `curl -i` shows no intermediate 301/302 response.

### 12.2. Experiment with Flag Switching

Change one line:

```nginx
rewrite ^ /new last;
```

to:

```nginx
rewrite ^ /new break;
```

inside a location that has a valid handler. Run `nginx -t` and reload the test config. Observe which location handles the request at the end. Only toggle flags and handling conditions in a test environment; avoid leaving a location that has only a rewrite and no final handler in an unpredictable state.

## 13. Logging and Identifying the Final Location

### 13.1. Log Both Original URI and Current URI

Sample configuration:

```nginx
http {
    log_format route_trace
        '$remote_addr "$request" request_uri="$request_uri" '
        'uri="$uri" args="$args" status=$status '
        'upstream_status="$upstream_status"';

    server {
        listen 8080;
        access_log /var/log/nginx/route-trace.log route_trace;

        location = /old {
            rewrite ^ /new last;
        }

        location = /new {
            return 200 "OK\n";
        }
    }
}
```

For request `/old?x=1`, an access log entry can show:

```text
request_uri="/old?x=1" uri="/new" args="x=1" status=200
```

Log variables are evaluated at log-writing time; `$uri` usually reflects the current/final URI after earlier changes. **This log does not automatically record the full chain of intermediate locations**, so tracing steps requires combining config inspection, error logs, and testing.

In systems with multiple upstreams or multiple backend attempts, `$upstream_status` can contain multiple values according to Nginx formatting rules. Do not assume one status entry corresponds to one internal redirect.

### 13.2. Using Diagnostic Headers in Test Environments

```nginx
location = /new {
    add_header X-Final-Handler "new" always;
    return 200 "OK\n";
}
```

If `/old` rewrites to `/new` and returns `X-Final-Handler: new`, you have extra evidence that the final location is that handler. However, `add_header` has its own inheritance rules, and an internal redirect can change config context; do not treat this header as sole proof across all systems.

### 13.3. Error Log for Loops and File Issues

When encountering 500 or unwanted routing:

- Look for `rewrite or internal redirection cycle`.
- Check `root`, `alias`, permissions, and target files of `index`/`try_files`.
- Check where `error_page` is declared and whether the error page itself can trigger the same error.
- Check whether `rewrite` uses `last` or `break` and which regexes can be matched on the next pass.
- Check `include`s to prevent an unexpected rewrite or error_page from being loaded.
- Cross-check upstream data when responses pass through `proxy_pass` or `X-Accel-Redirect`.

If you truly need to observe each rewrite step, Nginx builds supporting the corresponding debug features can enable `rewrite_log on;` with an appropriate log level in a controlled environment. Do not leave verbose logging on long-term in high-load production systems without evaluating impact.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Once `location =` wins, the request cannot enter another location." | Exact match only ends that search pass; a later internal redirect can trigger a re-lookup |
| "`rewrite ... last` is an HTTP 301/302." | It is an internal URI change and location re-lookup; external redirects use `return 301/302` or redirect/permanent flags |
| "`rewrite ... break` keeps the URI unchanged." | The URI can change, yet processing stays inside the current location context |
| "Every successful `try_files` re-selects a location." | When a checked file/directory exists, processing usually continues in the current context; the final URI triggers a redirect only when checks fail |
| "`location @app` matches URL `/@app`." | Named locations are invoked only via supported internal mechanisms |
| "`$request_uri` always equals `$uri`." | `$request_uri` is the original URI, while `$uri` is the current/normalized URI |
| "`error_page` only serves error HTML without changing execution path." | It can internally redirect to a URI or named location |
| "When backend returns 404, Nginx always runs `error_page`." | With proxying, `proxy_intercept_errors` and handling configuration determine this |
| "`X-Accel-Redirect` is an HTTP redirect received by the client." | It is a mechanism for Nginx to transfer handling internally when the header is accepted |
| "Nginx returns 500 on SPA fallback, so just add retries." | Must eliminate URI cycles or ensure the fallback file exists and is served properly |

## 15. Application Exercises

### Exercise 1: Predict Handler When Using `last`

```nginx
location = /start {
    rewrite ^ /photo.jpg last;
}

location / {
    return 200 "PREFIX\n";
}

location ~ \.jpg$ {
    return 200 "REGEX\n";
}
```

**Question:** What string does `GET /start` return?

**Answer:** `REGEX`. The request first enters exact `/start`, then `last` changes URI to `/photo.jpg`; on the new location lookup pass, regex `\.jpg$` beats prefix `/`.

### Exercise 2: Change One Word to Keep the Initial Context

Configuration:

```nginx
location = /old {
    rewrite ^ /new last;
    return 200 "OLD\n";
}

location = /new {
    return 200 "NEW\n";
}
```

**Question:** To make request `/old` continue running `return 200 "OLD\n";` in the initial location, what should change?

**Answer:** Change the `last` flag to `break`. `break` keeps processing inside the current location after the rewrite.

### Exercise 3: Named Location and URI

```nginx
location / {
    try_files $uri @app;
}

location @app {
    return 200 "uri=$uri request_uri=$request_uri\n";
}
```

**Question:** If request `/not-present?q=1` finds no file, does it run a new location lookup for URI `/@app`?

**Answer:** No. Nginx jumps directly to named location `@app`; the current URI generally remains `/not-present`, while `$request_uri` still represents the original request including query string.

### Exercise 4: Distinguish `index` and `try_files`

**Question:** Nginx finds directory `/` in `try_files $uri $uri/ /index.html;`. Can you conclude for certain that the request will never undergo location re-selection?

**Answer:** No. `try_files` can stop checking at the directory, yet the `index` module at the next step can internally redirect to the index file, causing Nginx to search for a location again.

### Exercise 5: Spot the Loop

```nginx
server {
    listen 8080;
    root /srv/site;

    location / {
        try_files $uri /index.html;
    }
}
```

**Question:** If `/srv/site/index.html` does not exist, what error can a URI with no matching file cause?

**Answer:** Falling back to `/index.html` re-enters `location /` and falls back again, leading to an internal redirection cycle and 500. Check `root`/file or create an `=404` stopping point in the fallback file's exact location.

### Exercise 6: Proxy Error and Final Status

**Question:** When a backend returns 503 and you want a named location to return custom error JSON from Nginx, which components are required?

**Answer:** Configure `error_page 503 = @unavailable;` in an appropriate context, enable `proxy_intercept_errors on;` for the HTTP proxy, and create `location @unavailable` returning JSON with the desired status code. Then test real requests and logs to verify the fallback triggers in the right cases.

## 16. Checklist for Tracing a Request Flow with Internal Redirects

When diagnosing requests hitting the wrong endpoint, answer in order:

1. **What did the client send?** Record method, path, query, and required Host/SNI.
2. **Which virtual host received the request?** Check `listen`, `server_name`, TLS, and default server.
3. **What was the initial URI normalized to?** Compare `$request_uri` and `$uri`.
4. **What was the first location?** Check `=`, prefixes, `^~`, and regexes.
5. **Was there a directive creating an internal redirect?** Look for `index`, `try_files`, `rewrite ... last`, `error_page`, `X-Accel-Redirect`, and related mechanisms.
6. **Is the target a URI or a named location?** A URI requires re-selecting a location; a named location jumps straight to the handler.
7. **Were method or args altered?** Pay special attention to error handling and rewrite queries.
8. **What policy does the final location apply?** Check `proxy_pass`, `root`/`alias`, cache, access control, limits, headers, and logs.
9. **Is there a loop or stopping point?** Ensure every error/fallback branch terminates cleanly.
10. **Has the behavior been tested?** Use `nginx -t`, `curl -i`, access/error logs, and observe the upstream if any.

**Remember:** An internal redirect is part of **internal processing inside Nginx**. When the target is a URI, Nginx can update the current URI and re-select a `location`; when the target is `@named_location`, Nginx jumps straight to that handler. Grasping this distinction helps predict routing, configure safe fallbacks, and pinpoint causes of 404, 500, 502/504, or endpoints receiving the wrong policy.

## References

- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX: ngx_http_core_module — location, try_files, internal, index](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files)
- [NGINX: ngx_http_rewrite_module — rewrite and flags](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
- [NGINX: ngx_http_core_module — error_page](https://nginx.org/en/docs/http/ngx_http_core_module.html#error_page)
- [NGINX: ngx_http_proxy_module — proxy_intercept_errors and proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_intercept_errors)
