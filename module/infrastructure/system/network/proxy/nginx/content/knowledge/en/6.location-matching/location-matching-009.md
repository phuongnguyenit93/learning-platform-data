# Impact of the Trailing Slash on Paths

## 1. Why Can One `/` Character Change the Outcome?

In Nginx, `/api` and `/api/` look nearly identical, yet they are **two different paths**. A trailing slash directly affects how Nginx chooses a `location` block, how `proxy_pass` builds the URI sent to a backend, how static files are mapped via `root`/`alias`, and even whether a 301 redirect response is emitted.

For instance, a user sends one of two requests:

~~~http
GET /api HTTP/1.1
Host: app.example.test
~~~

~~~http
GET /api/ HTTP/1.1
Host: app.example.test
~~~

Nginx may:

- Handle both directly, yet in **two different locations**.
- Automatically return **301** from `/api` to `/api/` in certain proxy configurations.
- Turn `/api/users` into `/users` when proxying to the backend, or keep `/api/users` intact.
- Look up files in two different directories when using `root` and `alias`.

This lesson belongs to the **Location** chapter of the **NETWORK_PROXY_NGINX** module. Scenarios are framed within using Nginx as a web server and reverse proxy for virtual hosts, upstreams, load balancing, and TLS/HTTPS; the lesson also connects to caching, WebSocket, gRPC, access permissions, rate limiting, logging, and troubleshooting.

After this lesson, readers should be able to:

1. Distinguish URIs with a trailing `/` from URIs without a trailing `/` and how prefix matching works.
2. Explain when Nginx automatically redirects from `/api` to `/api/`.
3. Predict the actual URI sent to the backend when `proxy_pass` has or omits a URI part.
4. Compute exact file paths when using `root` and `alias`.
5. Choose accurate endpoint handling, avoid redirect loops, and prevent accidentally changing request methods.
6. Self-verify with `nginx -t`, `nginx -T`, `curl`, and logs.

## 2. Distinguishing Trailing Slashes in URI, Location, and proxy_pass

Consider three strings that all contain `/`, each carrying a different meaning:

| Position of `/` | Example | Primary Impact |
|---|---|---|
| **At the end of client-sent URI** | `GET /api/` vs. `GET /api` | Two distinct URIs; affects location matching and backend routes |
| **At the end of location name** | `location /api/` vs. `location /api` | Changes the set of URIs matched by prefix |
| **At the end of proxy_pass URL** | `proxy_pass http://backend/;` vs. `proxy_pass http://backend;` | Changes whether Nginx replaces the URI prefix before sending upstream |

The trailing character of the **URL in `proxy_pass`** is especially easy to confuse. `http://backend` has no URI part; `http://backend/` has `/` as its URI part. The two directives differ in their upstream URI construction algorithm, even though both send traffic to server `backend`.

Additionally, the hostname and port in `proxy_pass` must not be confused with the path. In:

~~~nginx
proxy_pass http://api_backend:9000/;
~~~

`api_backend` is the host name, `9000` is the port, and the `/` after the port is the target URI part.

## 3. Trailing Slash in Prefix Locations

### 3.1. `location /api` Matches More Broadly Than Many Think

Without `=` or a regular expression, a `location` like the following is normally a **prefix location**:

~~~nginx
location /api {
    return 200 "matched /api\n";
}
~~~

The string `/api` is a prefix of every URI starting with those characters. Therefore it can match all of:

- `/api`
- `/api/`
- `/api/users`
- `/apiv2`
- `/api-v2`

`/apiv2` matching is not a parser bug. Prefix matching compares character strings; it **does not treat `/` as a "directory" boundary on its own**.

This can cause severe incidents if you write:

~~~nginx
location /admin {
    # Routing or access control rules
}
~~~

assuming it applies only to `/admin` and its sub-paths. It can also match `/administrator`. To clearly target both `/admin` and `/admin/...`, separate exact match and a prefix with a trailing `/`.

### 3.2. `location /api/` Matches Sub-Paths

~~~nginx
location /api/ {
    return 200 "matched /api/\n";
}
~~~

Prefix `/api/` matches:

- `/api/`
- `/api/users`
- `/api/v1/orders`

It **is not a prefix of** `/api`, `/apiv2`, or `/api-v2`.

If both are present:

~~~nginx
location = /api {
    return 200 "exact /api\n";
}

location /api/ {
    return 200 "prefix /api/\n";
}
~~~

then `/api` is handled by the exact location, while `/api/` and all child URIs are handled by the prefix location. This is an explicit, predictable model when managing both a root endpoint and its subtree.

### 3.3. Location Selection Rules to Remember

Nginx's `location` selection process has steps and exceptions. In common cases:

1. `location = /api` is an **exact match** and is chosen immediately when the URI matches identically.
2. Nginx finds the **longest prefix location** among matching candidates.
3. If the longest prefix has `^~`, Nginx stops testing regexes at that configuration level.
4. If not prevented by the rule above, Nginx checks `location ~` and `location ~*` in declaration order; a matching regex can take precedence over the remembered prefix.
5. If no regex matches, Nginx uses the longest prefix found.

Example:

~~~nginx
location /api/ {
    return 200 "prefix\n";
}

location ~ \.json$ {
    return 200 "regex json\n";
}
~~~

A request `/api/users.json` can enter the **regex location** even though `/api/` also matches. To shield the subtree from regexes at this level:

~~~nginx
location ^~ /api/ {
    return 200 "api subtree\n";
}
~~~

`^~` does not change trailing `/` matching: it only affects the regex check step after a matching prefix has been selected.

> **Scope limit of examples:** When nested locations or complex rewrite structures exist, evaluate the full rules according to the running Nginx context. Do not infer every case solely from block appearance order in the file.

### 3.4. Visual Check Table

Assuming we look strictly at **string matching** of the two prefixes, before exact/regex, rewrites, and auto redirects:

| URI | `location /api` | `location /api/` |
|---|:---:|:---:|
| `/api` | Yes | No |
| `/api/` | Yes | Yes |
| `/api/users` | Yes | Yes |
| `/api/v1/users` | Yes | Yes |
| `/apiv2` | Yes | No |
| `/api-v2` | Yes | No |
| `/API/` | No | No |

Regular prefix locations are case-sensitive on common operating systems such as Linux; platform differences exist in path matching. In a Linux learning environment, treat `/API` and `/api` as two different URIs unless an explicit transformation config exists.

## 4. Why Does `/api` Sometimes Automatically Redirect to `/api/` with Code 301?

### 4.1. Proxy Case with Auto Redirect

Nginx has a **special rule**: when a prefix location **ends with `/`** and the request is handled by one of the upstream-type directives such as `proxy_pass`, `fastcgi_pass`, `uwsgi_pass`, `scgi_pass`, `memcached_pass`, or `grpc_pass`, a request to that exact prefix **missing the trailing `/`** can receive a **301** response adding the `/`.

Example:

~~~nginx
events {}

http {
    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

With this config, when a request targets `/api`, Nginx typically emits a redirect to `/api/` under the special rule of prefix locations using `proxy_pass`; `/api/` requests go to the backend. The redirect occurs inside Nginx, **without needing the backend to return 301**.

In many cases, the reply looks like:

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://api.example.test:8080/api/
~~~

This illustrates the response form; whether the URL is absolute or relative, as well as scheme, hostname, and port, also depends on directives such as `absolute_redirect`, `server_name_in_redirect`, `port_in_redirect`, and the proxy environment.

Distinguish carefully:

- **Request `/api` with location `/api/` + `proxy_pass`**: triggers the special redirect rule described.
- **Request `/api` with location `/api/` using only `return` or static serving**: do not assume the same auto 301 mechanism; results depend on other locations and modules.
- **Request `/api/`**: already has the slash, so no redirect is needed just to append it.

If a physical directory is served via the static/index module, directory-name redirects may also occur; that is a **separate processing path**. Do not assume every 301 response appending `/` comes from the same mechanism.

### 4.2. Why Can Auto 301 Cause API Bugs?

Browsers normally follow redirects for GET; however, clients calling APIs via POST, PUT, or gRPC/WebSocket may not follow redirects automatically or may change methods unexpectedly.

Example:

~~~http
POST /api HTTP/1.1
Content-Type: application/json

{"name":"Lan"}
~~~

If Nginx returns **301 /api/**, some clients switch POST to GET when following the redirect. The request body can be dropped, and the backend fails to receive the intended operation.

Therefore, **do not treat auto 301 as a safe normalization mechanism for all request types**. For API endpoints with non-GET methods, decide explicitly:

- Return 308 to indicate a permanent redirect preserving method and body per standards, while verifying clients follow redirects.
- Handle `/api` as its own endpoint if it is a valid route.
- Return 404 or an intentional API response if the slashless route is invalid.
- Ensure clients call the exact URL directly, especially for WebSocket and gRPC.

### 4.3. Overriding with an Exact Location

To proactively replace the auto redirect with 308:

~~~nginx
location = /api {
    return 308 /api/$is_args$args;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

`$is_args` evaluates to `?` if the current query string is non-empty, otherwise an empty string. `$args` holds the query string. Thus:

- `/api` → `/api/`
- `/api?lang=vi` → `/api/?lang=vi`

Using `return 308` requires an Nginx version supporting that status code and compatible client policies. Whether clients follow redirects is not guaranteed. To drop the query or redirect to the primary HTTPS host, specify the target explicitly per design, such as a trusted absolute URL.

A variant handling both `/api` and `/api/` directly without redirecting is:

~~~nginx
location = /api {
    proxy_pass http://127.0.0.1:9000;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Here the backend needs corresponding routes (or Nginx needs consistent URI transformation rules). **The two locations will not automatically turn `/api` into `/api/` on the backend** when using `proxy_pass` without a URI part.

## 5. The `/` in `proxy_pass`: Preserving or Replacing the Upstream Path

### 5.1. Preserving the Prefix

Suppose:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

The URL `http://127.0.0.1:9000` **has no URI part**. In simple configs without rewrites, Nginx normally sends the upstream URI matching what the client requested:

~~~text
Client:   GET /api/users?active=1
Nginx:    location /api/
Backend:  GET /api/users?active=1
~~~

Suitable when the backend is designed with routers starting with `/api/`.

### 5.2. Stripping the Prefix

Add a trailing `/` to the URL in `proxy_pass`:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Now the URL has **target URI `/`**. In a regular prefix location, Nginx replaces the matched URI part `/api/` with `/`:

~~~text
Client:   GET /api/users?active=1
Prefix:       /api/
Replaced by:  /
Backend:  GET /users?active=1
~~~

This is a common way to expose a public API under `/api/` while the backend only defines a `/users` router.

### 5.3. Replacing with a New Prefix

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/v1/;
}
~~~

When the client calls `/api/users`, the upstream URI becomes `/v1/users`. The rule is **replace the exact matched prefix with the URI part in `proxy_pass`**; the trailing portion after the prefix is preserved.

Conversely, if you forget the trailing `/` on the replacement URI:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/v1;
}
~~~

then for `/api/users`, the result can be **`/v1users`**. This is a classic string concatenation mistake and is usually **not caught by `nginx -t`**, because the syntax is completely valid.

### 5.4. Comparison Table of Four Configurations

The scenarios below assume prefix location `/api/` matches `/api/users?id=7`, with no rewrites and no variables/regexes in `proxy_pass`:

| `proxy_pass` Directive | URI Backend Receives | Meaning |
|---|---|---|
| `http://backend` | `/api/users?id=7` | Preserves public prefix |
| `http://backend/` | `/users?id=7` | Strips `/api/` |
| `http://backend/v1/` | `/v1/users?id=7` | Changes `/api/` to `/v1/` |
| `http://backend/v1` | `/v1users?id=7` | Missing `/`; easily breaks routes |

**Important limitation:** These are prefix-location rules in standard cases. When `rewrite ... break` changes the URI inside a location, variables appear in `proxy_pass`, regex/named locations are used, or other URI changes occur, how Nginx constructs the upstream URI has exceptions. Do not apply the table above mechanically to all configs. When the location's URI part to replace cannot be determined, Nginx documentation also prohibits placing a URI part normally in `proxy_pass` within certain regex/named location contexts.

### 5.5. Do Not Arbitrarily Use `location /api` to Fix a `proxy_pass` Bug

An unpredictable example:

~~~nginx
location /api {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

The prefix is only `/api`, so `/api/users` has **remainder `/users`**. Replacing the prefix with `/` can produce a URI with double slashes at the join, while this location also captures `/apiv2`. Nginx URI normalization or backend handling can mask the bug, making testing a single request insufficient.

Preferred pattern when mapping a subtree:

~~~nginx
location = /api {
    return 308 /api/$is_args$args;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Now both the prefix and replacement end with `/`. The configuration is clearer and does not mistakenly catch `/api-v2`.

## 6. Complete Example: Public `/api/`, Backend Serving at `/`

Below is a standalone Nginx file for a hands-on Linux environment. An HTTP backend runs at `127.0.0.1:9000`; in real deployments, ensure the backend is running and host names, ports, and network paths match reality.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream api_backend {
        server 127.0.0.1:9000;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name app.example.test;

        # Handle /api specifically; avoid auto 301 for POST.
        location = /api {
            return 308 /api/$is_args$args;
        }

        # Public /api/users -> backend /users.
        location /api/ {
            proxy_pass http://api_backend/;

            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }

        # Prevent /api-v2 from falling into /api route.
        location / {
            return 404;
        }
    }
}
~~~

With this example:

| Request | Expected Handling |
|---|---|
| `GET /api` | 308 to `/api/` |
| `GET /api?x=1` | 308 to `/api/?x=1` |
| `GET /api/` | Proxied to backend URI `/` |
| `GET /api/users` | Proxied to backend URI `/users` |
| `GET /api/users?x=1` | Proxied to backend URI `/users?x=1` |
| `GET /api-v2` | 404 via fallback location |
| `GET /apix` | 404 via fallback location |

The 200/404/500 outcomes of actually proxied requests depend on the backend. The table only predicts **selected location, redirect, and upstream URI**. In practice, returning 308 may not suit some API clients; you can adjust exact-location handling or update clients to send canonical URLs from the start.

Note `Host` and `X-Forwarded-Proto`: if Nginx sits behind a TLS-terminating load balancer, `$scheme` can be `http` even when the browser visits HTTPS. Design trusted sources for forwarded headers according to actual topology, avoiding backend HTTPS redirect loops caused by receiving the wrong scheme.

## 7. `root` and `alias`: How Does `/` Change File Paths?

This section covers cases where Nginx directly serves static files, documentation, or an SPA.

### 7.1. `root` Preserves the URI Part in the File Path

~~~nginx
location /docs/ {
    root /srv/site;
}
~~~

A request `/docs/intro.pdf` maps to:

~~~text
root        = /srv/site
URI         = /docs/intro.pdf
File path   = /srv/site/docs/intro.pdf
~~~

With `root`, Nginx appends the matching URI to the root path. Do not assume the `/docs/` prefix will be removed.

### 7.2. `alias` Replaces the Location Prefix

~~~nginx
location /docs/ {
    alias /srv/documents/;
}
~~~

The request `/docs/intro.pdf` maps to:

~~~text
location      = /docs/
alias         = /srv/documents/
URI remainder = intro.pdf
File path     = /srv/documents/intro.pdf
~~~

Because `alias` replaces the prefix, **if the location ends with `/`, the alias directory should normally also end with `/`**. Forgetting the trailing slash on `alias` can misconcatenate the filename string, e.g., into `/srv/documentsintro.pdf`.

Regex locations using `alias` have specific capture and substitution requirements; do not apply the simple prefix concatenation from the example above to all regex locations.

### 7.3. Comparison Table of `root` and `alias`

For the same request `GET /media/photo.png`:

| Configuration | Path Nginx Looks Up |
|---|---|
| `location /media/ { root /var/www; }` | `/var/www/media/photo.png` |
| `location /media/ { alias /mnt/images/; }` | `/mnt/images/photo.png` |
| `location /media/ { alias /mnt/images; }` | Risks concatenating into `/mnt/imagesphoto.png` |

In real configurations, `try_files`, rewrites, the `index` directive, permissions, and filesystem layout all affect the final outcome. Do not merely swap `root` for `alias` to fix a 404 without recalculating the file path.

### 7.4. When a Request Misses the Trailing Slash on a Directory Path

Suppose you have:

~~~nginx
location /docs/ {
    root /srv/site;
    index index.html;
}
~~~

URI `/docs` **does not match prefix `/docs/`**. It may be handled by another location or default static serving mechanisms. If the request points to an actual directory on disk, Nginx/the static module may redirect to the URL with a slash; however, **you cannot infer solely from `location /docs/` that there is always a redirect like `proxy_pass`**.

If the intent is for all clients to use `/docs/`, declare explicitly:

~~~nginx
location = /docs {
    return 301 /docs/$is_args$args;
}

location /docs/ {
    root /srv/site;
    index index.html;
    try_files $uri $uri/ =404;
}
~~~

`try_files` checks file/directory existence per active rules; when a directory has an index, an internal redirect to the index file can occur. Thus test `/docs`, `/docs/`, `/docs/intro.pdf`, nonexistent paths, and worker permissions together.

## 8. Original URI, Normalized URI, and Double Slashes

### 8.1. What Does the Client Send and What Does Nginx Use to Select a Location?

Nginx selects a location based on the URI processed/normalized according to engine rules (including necessary percent-encoding decoding, resolving special path segments, and optionally collapsing consecutive slashes via `merge_slashes`). Four variables often need distinguishing:

| Variable | Description |
|---|---|
| `$request_uri` | Original request URI including query string, e.g., `/api//users?x=1` |
| `$uri` | Current URI normalized or modified by Nginx during processing; excludes query string |
| `$args` | Current query string, without `?` |
| `$is_args` | `?` when query string is non-empty, otherwise empty string |

Standard default configs have `merge_slashes on;`, collapsing consecutive `/` characters **when normalizing the URI for processing**. This does not mean `$request_uri` itself turns into the collapsed string. If a backend application distinguishes `/a//b` and `/a/b`, verify the proxy path and actual URI mechanism rather than inferring from location matching.

### 8.2. Double Slashes Are Not Always Handled Identically

Example:

~~~text
GET /api//users?x=1
~~~

Nginx may use the slash-collapsed URI to select the location, yet when `proxy_pass` has no URI part and nothing modified the URI, the upstream can receive the URI as sent by the client. With `proxy_pass` having a URI part, prefix substitution happens against the normalized URI. Details depend on how Nginx is processing the request, rewrites, and version.

The practical takeaway is to explicitly test requests with:

- `/api` and `/api/`;
- `/api//users`;
- `/api/../admin` or encoded paths when required by security policy;
- `/api/users?x=1`.

Do not use the result of a single `curl` command to assert that every backend or client normalizes URLs identically. With `curl`, the `--path-as-is` flag is useful for testing special URIs that the tool might otherwise normalize before sending.

## 9. Testing Behavior with `nginx` and `curl`

### 9.1. Verify Configuration Before Applying

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` validates configuration syntax and essential referenced files.
- `nginx -T` prints loaded configuration files, useful for finding multiple `location`s, regexes, or `proxy_pass` entries across different `include` files.

Neither command **simulates all requests**, proves the backend is running, or confirms the final URI the application actually receives. After checking, reload using your environment's Nginx management method, e.g.:

~~~bash
sudo systemctl reload nginx
~~~

Then inspect service status and logs for any errors. These commands are operational examples on systemd-based Linux systems and do not imply every machine has the same permissions or service name.

### 9.2. Send Requests to the Right Virtual Host

Suppose the config listens on port 8080 on the test machine. Pass the Host header to pick the right `server`:

~~~bash
curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api'

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/?x=1'

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/users?x=1'

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api-v2'
~~~

The first command shows the 308 and `Location` from the section 6 example config. Proxied commands require a real running backend; if the backend is unavailable it may return 502, which **does not mean** the location was not selected.

To inspect the first redirect, avoid `-L` on the initial test. After confirming `Location` is right, use `curl -L` in redirect-chain tests to detect loops.

### 9.3. Check POST Method and Query

~~~bash
curl -i -X POST \
  -H 'Host: app.example.test' \
  -H 'Content-Type: application/json' \
  --data '{"name":"Lan"}' \
  'http://127.0.0.1:8080/api?source=lab'
~~~

If the exact location returns 308, the expected response is a redirect to `/api/?source=lab`. That command **does not by itself prove the body reached the backend**. To verify POST redirects with supporting clients, configure the client to follow redirects and check backend logs to confirm method/body arrived intact. For POST operations that write data, test in staging or against a suitable mock backend to avoid repeating mutations.

### 9.4. Test Double Slashes and Special Paths

~~~bash
curl --path-as-is -i \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api//users?x=1'
~~~

Compare response/logs with `/api/users?x=1`. If the backend has a path-echo endpoint, use it to see which URI was actually received. Without one, inspect backend logs or create a test service that logs request paths.

### 9.5. Logging to Cross-Check URIs and Responses

A log format for test environments:

~~~nginx
http {
    log_format route_debug
        'host=$host raw="$request_uri" normalized="$uri" '
        'status=$status upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'location="$sent_http_location" rt=$request_time';

    access_log /var/log/nginx/route-debug.log route_debug;

    # Insert server/upstream here or include the corresponding files.
}
~~~

**Do not insert a second `http` block inside an existing `http`**; the example only shows where `log_format` and `access_log` belong.

- `raw` shows the URI sent by the client.
- `normalized` shows the current value of `$uri` when logged; this value may have been altered by rewrites/internal redirects.
- `upstream` shows the backend address if proxied.
- `location` here is **the outgoing `Location` response header** during a redirect, not the selected `location` block name.

Nginx does not automatically provide a simple standard log variable printing the matched location block name. To distinguish routes in staging, temporarily set marker headers in specific locations or check backend logs. Avoid exposing internal route names via debug headers in production unless needed.

## 10. Impact on TLS, WebSocket, gRPC, Caching, and Access Control

### 10.1. TLS/HTTPS and Canonical URLs

Trailing slashes belong to the **URI path**, not the hostname. When a proxy enforces HTTPS/canonical hosts, redirect design can simultaneously switch scheme, host, and append the slash:

~~~nginx
location = /api {
    return 308 https://api.example.test/api/$is_args$args;
}
~~~

However, when Nginx sits behind a TLS-terminating CDN/load balancer, check topology before enforcing HTTPS at the origin. If the edge keeps sending HTTP to the origin and the origin unconditionally redirects, a loop can occur. Use fixed destination hosts or verified trusted sources; avoid building redirect targets from arbitrary client-sent hosts.

### 10.2. WebSocket

WebSocket clients normally require an HTTP Upgrade handshake at the exact URL. An unexpected 301/308 from `/ws` to `/ws/` might not be followed automatically by libraries. Align the URL called by clients with the active location, such as `/ws/`, and configure Upgrade/Connection headers and timeouts per backend needs. Some WebSocket clients use paths without a trailing slash; in that case you can support exact `/ws` without redirecting or adjust the client URL.

### 10.3. gRPC

Nginx can forward gRPC via `grpc_pass`. Trailing slashes in prefix locations also relate to auto 301 behavior when a slash is missing. However, gRPC clients should not be expected to handle 301 redirects like browsers. gRPC URLs and method paths follow a structured format, so design routes and verify real requests instead of mechanically adding slashes to RPC paths.

### 10.4. Caching, Rate Limits, and Access Control

If `/api` is handled by an exact location while `/api/` enters a prefix location, **per-location configuration directives can differ**:

- `proxy_cache` and cache keys may be applied only in the prefix location.
- `limit_req`/`limit_conn` may have different contexts or inheritance levels.
- `allow`/`deny`, `auth_basic`, and `auth_request` may not apply identically to exact and prefix locations.
- A request redirected by Nginx does not always reach the backend or share the same logging/metrics as proxied requests.

When separating exact and prefix locations, audit all policies applied to both; do not accidentally let `/api` bypass access controls intended for `/api/`. If returning 308 without processing data, evaluate whether the initial redirect needs separate auth/rate limits and avoid leaking internal details.

With caching, if `proxy_pass` strips `/api/` while `proxy_cache_key` uses `$request_uri`, two requests to the same backend endpoint can generate different cache keys depending on the public path. That may be right or wrong per policy; test HIT/MISS and authenticated content partitioning thoroughly.

## 11. Common Mistakes and Root-Cause Investigation

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| `/api/users` works yet `/api` returns 301 | Auto redirect of prefix `location /api/` using `proxy_pass` | Check `Location`, add exact location if needed |
| `/api-v2` reaches `/api`'s backend | Prefix `location /api` matches too broadly | Switch to `location /api/` and handle `= /api` separately |
| Backend receives `/users` instead of `/api/users` | Trailing `/` after host in `proxy_pass` | Check exact `proxy_pass` line in `nginx -T` |
| Backend receives `/v1users` | Missing trailing slash in `proxy_pass http://backend/v1;` | Use `/v1/` when joining a subtree |
| Backend receives path with `//` | Prefix and replacement URI join incompatibly or client sent double slashes | Check prefix, `merge_slashes`, original request, and upstream path |
| `/docs/file.pdf` returns 404 | `root` and `alias` map to different paths | Compute real path, verify permissions |
| `/docs` fails while `/docs/` works | No exact handler, static location does not match `/docs` | Add exact location or valid canonical policy |
| `POST /api` fails while `POST /api/` succeeds | Client does not follow 301 or switches method | Call the exact URI directly, consider 308/separate route |
| JSON request hits regex route | `location ~ \.json$` prioritized over regular prefix | Use `^~` if routing rules permit |
| Cache or auth differs between two URLs | Exact/prefix have different policy configs | Check inheritance and all related locations |
| `nginx -t` passes yet routing fails | Config is syntactically valid with wrong URI mapping | Use `curl`, upstream logs, and matrix testing |

If you see a 301 from `/api` with no `return 301` in the file, remember **the auto-redirect rule for prefix locations with `proxy_pass`**. If you see 404 from the backend, immediately compare the public URL with the URI the backend actually received to distinguish location selection bugs from `proxy_pass` concatenation bugs.

## 12. Practice Exercises and Suggested Answers

### Exercise 1 — Prefix Matching

Given:

~~~nginx
location /admin {
    return 200 "A";
}

location /admin/ {
    return 200 "B";
}

location = /admin {
    return 200 "C";
}
~~~

Determine the results for `/admin`, `/admin/`, `/admin/users`, and `/administrator`, assuming no regex locations interfere.

**Suggested Answer:**

- `/admin` → exact location returns `C`.
- `/admin/` and `/admin/users` → longer prefix `/admin/` returns `B`.
- `/administrator` → prefix `/admin` returns `A`. This shows `location /admin` can be overly broad if used for access control.

### Exercise 2 — Predicting Upstream URI

Given two options:

~~~nginx
location /catalog/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

~~~nginx
location /catalog/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

A client calls `GET /catalog/items?page=2`. Which URI does the backend receive?

**Suggested Answer:** Option one sends `/catalog/items?page=2`; option two sends `/items?page=2` in the simple case without rewrites. These two blocks are separate alternatives and must not be declared as duplicates in the same server.

### Exercise 3 — Spotting a Slash Mistake in a Replacement URI

~~~nginx
location /old/ {
    proxy_pass http://127.0.0.1:9000/new;
}
~~~

A client calls `/old/data`. What path can reach the backend?

**Suggested Answer:** `/newdata`, because `/new` replaces `/old/` and the remainder is `data`. To get `/new/data`, configure `proxy_pass http://127.0.0.1:9000/new/;`.

### Exercise 4 — Choosing POST Handling

A client sends `POST /orders`, yet Nginx has `location /orders/` with `proxy_pass`, causing a 301 to `/orders/`. Should you rely solely on the redirect?

**Suggested Answer:** Do not assume API clients will follow 301 while preserving method/body. You can update the client URL; handle `= /orders` separately; or return 308 when a permanent redirect is truly intended and compatibility is tested. Ensure both routes do not allow unintended duplicate business execution.

### Exercise 5 — Computing File Paths

With `GET /download/manual.pdf`, compute the real path in both options:

~~~nginx
location /download/ {
    root /srv/www;
}
~~~

~~~nginx
location /download/ {
    alias /srv/files/;
}
~~~

**Suggested Answer:** `/srv/www/download/manual.pdf` for root; `/srv/files/manual.pdf` for alias.

### Exercise 6 — Designing a Test Matrix

A system has public prefix `/api/`, while the backend only serves `/users` and `/health`, needs to preserve POST bodies, enable TLS, cache public GETs, and rate-limit the API.

**Task:** Propose at least six URI/method tests and explain where to inspect.

**Hint:** Test `GET /api`, `GET /api/`, `GET /api/users?active=1`, `POST /api/users`, `GET /api-v2`, `GET /api//health`, `GET /API/health`, and HTTPS paths with hostname/SNI. Observe status/`Location`, URI/method at the backend, cache HIT/MISS, rate-limit policy, access logs, and error logs. Check query strings, access permissions, and proxy/app redirect loops if redirects occur.

## 13. Technical Summary

- **`/api` and `/api/` are different**; prefix `location /api` also catches `/apiv2`, whereas `location /api/` cleanly scopes the subtree.
- **Prefix locations ending with `/` and using upstream directives like `proxy_pass` have an auto 301 redirect rule** when the URI lacks the slash. Add an exact location when controlling redirect status or HTTP methods.
- **`proxy_pass http://backend;` preserves the prefix** in standard cases; **`proxy_pass http://backend/;` replaces the location prefix with `/`**. Trailing `/` in target URIs must be designed carefully.
- **`root` appends the URI to root**, whereas **`alias` replaces the location prefix with the alias path**. When an alias prefix ends with `/`, the alias directory should also end with `/`.
- **Location matching, URI normalization, regex, rewrites, and `proxy_pass`** are related yet distinct steps; when routing fails, inspect both the public URL and upstream URI.
- **For WebSocket, gRPC, and POST/PUT APIs**, do not assume every client handles redirects like a browser. For caching and access control, review exact and prefix locations together.
- **`nginx -t` only validates configuration; `curl` and logs confirm behavior**. Always test paths with and without slashes, query strings, non-GET methods, and names resembling the prefix.

The safest practice is writing explicit routes and mappings per path, testing with representative requests, and only then reloading the serving configuration. A slash in the right place prevents unexpected 301s, backend 404/502s, and security discrepancies between endpoints.
