# 404 Errors Caused by root, alias, try_files, and Upstream Forwarding Paths

## 1. Understanding the True Origin of HTTP 404

HTTP 404 Not Found indicates that the requested resource could not be found under the current processing rules. When Nginx acts as a web server or reverse proxy, the same 404 status can arise in several places:

- Nginx looks for a static file via `root` or `alias`, yet the actual path does not exist.
- `try_files` checks candidates and then transfers to a fallback URI that lacks a matching handler or file.
- `index` redirects a directory request to an index URI, yet the index file is missing or the new location handles it incorrectly.
- `proxy_pass` forwards the request to the backend with a path different from what the API expects; the backend returns 404.
- The backend has the right route, yet the application cannot find the corresponding record or endpoint.
- An internal redirect or `rewrite` sends the request to a different location than expected.

Do not fix every 404 by immediately changing `root`, adding a `/index.html` fallback, or altering backend routes. First determine whether the 404 comes from Nginx serving local files or from the upstream returning it. Only then trace the URI mapping to the filesystem path or the URI sent to the backend.

This lesson belongs to the **Troubleshooting** chapter of the `NETWORK_PROXY_NGINX` module. The module covers Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and error diagnostics in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish 404 caused by Nginx reading files from 404 returned by an upstream.
2. Calculate filesystem paths produced by `root` and `alias`.
3. Read candidate order and internal redirects in `try_files`.
4. Inspect the impact of `index`, trailing slashes, and location matching.
5. Determine the actual URI sent upstream via `proxy_pass`.
6. Use access logs, error logs, and diagnostic variables to find root causes.
7. Build tests to reproduce errors and verify fixes do not break other routes.
8. Apply safe remediation workflows for static content and reverse proxies.

## 2. Classifying 404 Before Editing Configuration

An identical 404 page in a browser is insufficient to identify the failing component. Combine status, access logs, error logs, and backend logs.

### 2.1. Signs of a Filesystem 404 at Nginx

When Nginx serves local files, the error log typically contains a message like:

```text
open() "/srv/www/site/assets/app.css" failed (2: No such file or directory)
```

This message indicates Nginx tried to open a filesystem path but did not find the file. The path in the log is crucial evidence: compare it with the actual file location inside the image/container or host.

If the log records:

```text
open() "/srv/www/site/assets/app.css" failed (13: Permission denied)
```

this is an access permission error, typically leading to 403 rather than a missing-file error. Do not change `root` when the actual cause is that the worker user lacks read permission on the file or traverse permission on a parent directory.

### 2.2. Signs of a 404 from Upstream

When Nginx proxies a request and the backend returns 404, the access log typically shows:

- `$status` equals `404`: final status Nginx sent to the client.
- `$upstream_status` has value `404`: the upstream returned 404 for that exchange.
- `$upstream_addr` shows the peer address called.
- Backend logs record the corresponding request path/method.

For example, a log line may show:

```text
status=404 upstream_status=404 upstream_addr=10.0.2.15:8080
```

In this case, Nginx likely forwarded the request successfully; the backend could not find the route or resource. Check the URI actually received by the backend, the application base path, rewrites, and route tables before editing `root`/`alias`.

### 2.3. Signs of 404 from Fallback or Internal Redirect

If the error log has no failed `open()` on the initial path yet the response is still 404, check:

- Which final candidate `try_files` selected.
- Whether the fallback URI is handled by a different location.
- Whether `index` triggered an internal redirect to an index URI.
- Whether `rewrite` or `error_page` transferred the request to another URI.
- Whether an SPA fallback points to an index file that actually exists.
- Whether an exact or regex location intercepted the request before the intended fallback.

An internal redirect can change the current URI while the original request remains the URI sent by the client. Compare `$request_uri` with `$uri` to spot this difference.

### 2.4. Quick Differentiation Table

| Indicator | High Probability | Next Check |
|---|---|---|
| Error log has `open() ... failed (2: No such file or directory)` | Local file does not exist at the path Nginx computed | Check `$request_filename`, `root`, `alias`, volume |
| Error log has `Permission denied` | File/directory permissions or security policy | Worker user, mode/owner, SELinux/AppArmor |
| `$status=404`, `$upstream_status=404` | Backend returned 404 | URI/method/`Host` sent upstream and backend logs |
| `$status=404`, `$upstream_status` empty | Likely handled locally by Nginx or internal redirect | `try_files`, `index`, `error_page`, `location` |
| `$status` not 404 yet page looks like 404 | Frontend renders an error view itself | Check actual status and body |
| 404 appears only on one hostname | Wrong virtual host or default server | `Host` header, SNI, `server_name`, listener |
| 404 appears only with `/path/` or `/path` | Slash boundary, `index`, or proxy URI | Compare both requests and upstream URI |

Do not treat an empty `$upstream_status` as absolute proof that the upstream was never called: internal redirects, multiple proxy attempts, or log formatting can complicate the value. Use it alongside error logs and backend logs.

## 3. Calculating File Paths from root

`root` sets the base directory used to construct file paths. Nginx appends the request URI to the `root` value, preserving the URI segment after normalization according to request-processing rules.

Example:

```nginx
server {
    listen 80;
    server_name app.example.test;

    root /srv/www/site;

    location /assets/ {
        try_files $uri =404;
    }
}
```

For request:

```text
GET /assets/app.css
```

the file path Nginx checks is:

```text
/srv/www/site/assets/app.css
```

Expressed as:

```text
filesystem path = root + normalized URI
               = /srv/www/site + /assets/app.css
               = /srv/www/site/assets/app.css
```

### 3.1. Common Mistake: root Already Includes the URI Segment Also Present in location

Suppose the actual file lives at:

```text
/srv/www/site/assets/app.css
```

This configuration is prone to error:

```nginx
location /assets/ {
    root /srv/www/site/assets;
}
```

Nginx still appends the entire URI `/assets/app.css` to `root`, producing:

```text
/srv/www/site/assets/assets/app.css
```

The `assets` segment is duplicated, so the file is not found. There are two ways to fix this depending on your desired structure:

**Option 1: Set root to the parent directory of the URI**

```nginx
server {
    root /srv/www/site;

    location /assets/ {
        try_files $uri =404;
    }
}
```

**Option 2: Use alias to replace the /assets/ prefix with the target directory**

```nginx
location /assets/ {
    alias /srv/www/site/assets/;
}
```

For request `/assets/app.css`, the `alias` above maps to `/srv/www/site/assets/app.css`. Clearly distinguish these two mappings before swapping directives.

### 3.2. root Can Be Set in server or location

`root` can be declared in `http`, `server`, or `location`. If a `location` does not declare its own `root`, it inherits the value from the parent context.

When debugging, do not just look for the `root` line closest to the request in one file. Configuration may be split across multiple include files, and a `location` can override a `server`-context value. Run `nginx -T` in a protected environment to inspect the configuration actually loaded.

Useful variables:

- `$document_root`: `root` or `alias` value applied to the request in the current context.
- `$request_filename`: filesystem path constructed from the URI and active `root`/`alias` config.
- `$uri`: current normalized URI, which may change after `rewrite`/internal redirects.
- `$request_uri`: original URI from the client, including the query string.

### 3.3. Checking Files in the Exact Running Environment

A file may exist on a developer's machine yet be missing in the production container because:

- Docker build failed to `COPY` the assets directory into the image.
- A volume mount overwrote a directory already inside the image with an empty host directory.
- The deployment pipeline omitted static artifacts.
- Filename casing differs between Windows/macOS and Linux.
- A symlink points to a location that does not exist inside the container.
- A new release directory lacks the asset referenced by the served HTML.

Inspect the filesystem inside the exact running container/pod or release. For example:

```bash
docker exec nginx-edge ls -l /srv/www/site/assets/app.css
docker exec nginx-edge ls -ld /srv/www/site /srv/www/site/assets
```

Substitute your system's container name and paths. If Nginx runs in Kubernetes, check the image, `volumeMount`, ConfigMap/PersistentVolume, and the specific pod receiving requests. Do not inspect only a directory on the node or in the build workspace.

## 4. Distinguishing root and alias

Both directives specify where Nginx looks for files, but they map URIs differently.

### 4.1. root Appends the Entire URI

Configuration:

```nginx
location /images/ {
    root /data/www;
}
```

Request:

```text
/images/logo.png
```

Resulting path:

```text
/data/www/images/logo.png
```

Nginx keeps the `/images/` prefix in the URI appended to `root`.

### 4.2. alias Replaces the Matched Location Prefix

Configuration:

```nginx
location /images/ {
    alias /data/www/image-store/;
}
```

Request:

```text
/images/logo.png
```

Resulting path:

```text
/data/www/image-store/logo.png
```

The URI portion matching prefix location `/images/` is replaced by the `alias` path. The remainder `logo.png` is appended to the alias path.

| Request URI | Directive | Resulting Path |
|---|---|---|
| `/images/logo.png` | `root /data/www;` | `/data/www/images/logo.png` |
| `/images/logo.png` | `alias /data/www/image-store/;` | `/data/www/image-store/logo.png` |
| `/downloads/a.zip` | `root /srv/files;` | `/srv/files/downloads/a.zip` |
| `/downloads/a.zip` | `alias /mnt/archive/;` inside `location /downloads/` | `/mnt/archive/a.zip` |

### 4.3. Trailing Slashes Must Be Consistent

With prefix locations and `alias`, trailing `/` usage must be checked carefully:

```nginx
location /images/ {
    alias /data/www/image-store/;
}
```

This is a clean form: `location` ends with `/` and the `alias` path also ends with `/`. Request `/images/logo.png` maps to `/data/www/image-store/logo.png`.

If `location` and the `alias` path disagree on trailing slashes, concatenating the remainder can produce wrong paths. When hitting 404, write out the exact prefix substitution instead of randomly adding/removing slashes.

With prefix locations ending in a slash combined with certain `proxy`/`fastcgi`/`grpc` directives, Nginx also has special handling for requests matching the prefix without a trailing slash: it may return a 301 redirect adding the slash. Test `/images` and `/images/` explicitly rather than testing only child paths.

### 4.4. alias in Regex Locations

When using `alias` inside a regex location, the configuration must use capture groups to specify which part of the URI joins the filesystem path:

```nginx
location ~ ^/user-files/(.+\.(?:png|jpg))$ {
    alias /data/user-files/$1;
}
```

Request `/user-files/avatar.png` maps to `/data/user-files/avatar.png`. Capture group `$1` holds the filename matched by the regex.

If the regex lacks an appropriate capture or references `$1` mistakenly, the path can be wrong or invalid. For regex locations, inspect the pattern, captures, and final value; avoid overly broad regexes on sensitive directories.

### 4.5. When to Use root vs. alias?

- Use `root` when the filesystem layout mirrors the URI, e.g., URI `/assets/a.css` corresponds to file `root/assets/a.css`.
- Use `alias` when a URI prefix maps to a different filesystem directory, e.g., `/downloads/a.zip` maps to `/mnt/archive/a.zip`.
- Use an exact location for a single fixed file if that makes routing clearer.
- Do not use `alias` to paper over an unclear directory layout; document the mapping explicitly and verify access permissions.

## 5. Reading and Fixing try_files

`try_files` checks candidates sequentially relative to the `root` or `alias` active in the location. The first existing candidate handles the request. If no candidate exists, the final parameter acts as an internal redirect URI, a named location, or a status code depending on syntax.

### 5.1. Basic Operation

Example:

```nginx
server {
    root /srv/www/site;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

For request `/docs/guide.html`, Nginx checks in order:

1. File `/srv/www/site/docs/guide.html`.
2. Directory `/srv/www/site/docs/guide.html/`.
3. If no candidate matches, return status 404.

In this example, `=404` is the final outcome when neither file nor directory is found. It is neither a filename nor a fallback URI.

### 5.2. SPA Fallback and Hiding API 404s

Single-page applications often need to return `index.html` for frontend routes managed by a client-side router:

```nginx
server {
    root /srv/www/site;

    location ^~ /api/ {
        proxy_pass http://api_backend;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

If request `/dashboard` is neither a file nor a directory, Nginx internally redirects to `/index.html`. The browser receives the HTML shell, and JavaScript handles the `/dashboard` route.

A common mistake is applying the SPA fallback to the API as well:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Without a dedicated API location, a request like `/api/orders` can hit the fallback and return HTML index with status 200 instead of an API 404. This produces confusing frontend errors because the client expects JSON yet receives HTML.

Separate routes clearly:

- APIs have their own location proxying to the upstream.
- Static assets are served from the filesystem.
- Only frontend routes use the `index.html` fallback.
- Admin/private paths have their own ACLs and must never fall back to public content.

Use `^~` for the API prefix when needed to prevent general regex locations from capturing API requests before the intended proxy location.

### 5.3. Fallback to a Named Location

`try_files` can transfer requests to a named location:

```nginx
server {
    root /srv/www/site;

    location / {
        try_files $uri $uri/ @application;
    }

    location @application {
        proxy_pass http://app_backend;
    }
}
```

Nginx checks for a file and directory first. If absent, it internally transfers to `@application` to proxy the request. Named locations are not public URIs that clients can request directly.

This pattern is helpful when a server both serves existing static files and forwards remaining routes to an application. Verify the backend receives the expected URI and method; do not assume a named-location fallback automatically strips prefixes or rewrites paths.

### 5.4. try_files Does Not Query Upstreams

`try_files` checks local files or directories based on `root`/`alias`. It does not send a request to the backend to ask whether a route exists.

The following config does not check the upstream API:

```nginx
location /api/ {
    try_files $uri =404;
    proxy_pass http://api_backend;
}
```

Here `try_files` can terminate with 404 before `proxy_pass` ever executes, because Nginx looks for a local file. For API routes, normally proxy directly:

```nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}
```

If conditional fallback between static files and a backend is required, design the processing order explicitly and test each branch. Do not insert `try_files` mechanically into every location.

### 5.5. How to Inspect Each Candidate

To debug `try_files`:

1. Record the URI sent by the client and the current URI.
2. Identify the active `root`/`alias` in the selected location.
3. Write out each filesystem candidate in exact order.
4. Check those files/directories inside the running container or host.
5. Check whether the final parameter is a status code, URI, or named location.
6. If it is a fallback URI, inspect the location selected after the internal redirect.
7. If it is a named location, inspect the handler inside that named location.

Do not change the final candidate to `/index.html` just to silence 404s. Doing so can hide missing asset deployments or cause APIs to return HTML violating their contract.

## 6. Checking index and Trailing Slashes

`index` handles directory requests by searching for one of the configured index files. This directive is commonly used alongside `root` to serve home pages or directory indexes.

### 6.1. index Triggers an Internal Redirect

Example:

```nginx
server {
    root /srv/www/site;
    index index.html index.htm;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

When a client requests `/docs/` and `/srv/www/site/docs` exists, Nginx checks `index.html` then `index.htm` inside that directory. If `index.html` is found, the request is processed via the corresponding index URI; location matching may run again for that index URI.

If no index file exists, Nginx does not synthesize a page. Depending on configuration and other modules, the request can result in 403/404. Check the error log and file existence rather than assuming a directory's existence suffices.

### 6.2. Distinguishing /docs and /docs/

A trailing slash affects directory handling:

| Request | What to Check |
|---|---|
| `/docs` | Whether it redirects to `/docs/`; whether URI maps to file or directory |
| `/docs/` | Whether the `index` directive finds an index file |
| `/docs/index.html` | Whether the index file is directly accessible |
| `/docs/missing.html` | Whether Nginx returns expected 404 or hits another fallback |

If a URI matches a directory yet lacks a trailing slash, Nginx normally issues a redirect to add the slash before processing `index`. Inspect the redirect status and `Location` header; do not assume 301 vs. 302 without checking your configuration/version.

### 6.3. Alias and Index Must Be Evaluated Together

If a location uses `alias` for a directory, verify the index file sits under the actual alias path. Example:

```nginx
location /manual/ {
    alias /srv/docs/current/;
    index index.html;
}
```

Request `/manual/` needs `/srv/docs/current/index.html`. If the file was actually deployed to `/srv/docs/current/manual/index.html`, the directory layout does not match.

When `alias` and `index` appear together, trace the original URI, the alias path, and the index URI after internal redirect. A new location may be selected when Nginx processes the index URI; if that new location has a different `root`, the path checked may change.

### 6.4. Autoindex Is Not a Cure-All for 404s

`autoindex on` generates a directory listing when no index file is found in eligible cases. It does not fix a wrong `root`/`alias` or missing files. Do not enable `autoindex` on private directories just to inspect quickly because it can leak filenames and directory structure.

In production, enable `autoindex` only when directory listings are an explicitly designed feature protected by appropriate ACLs/auth.

## 7. URIs Sent Upstream via proxy_pass

When Nginx acts as a reverse proxy, 404 can occur because the backend receives a different URI than the application defines. The key factor is whether `proxy_pass` includes a URI part after the upstream address.

### 7.1. proxy_pass Without a URI

Example:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

For request:

```text
/api/orders/42?expand=items
```

Nginx passes the request URI to the upstream under `proxy_pass` rules without a URI suffix. Normally, when no `rewrite` alters the URI, the backend receives `/api/orders/42?expand=items`.

If the backend only defines route `/orders/42`, it may return 404 because it still receives the `/api` prefix. Check backend logs to confirm the actual path received.

### 7.2. proxy_pass With a URI to Replace the Prefix

Example:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

For request `/api/orders/42?expand=items`, the URI prefix matching `location /api/` is replaced by `/` in `proxy_pass`. The backend normally receives:

```text
/orders/42?expand=items
```

This is standard when the public API has an `/api` prefix while the backend application is mounted at root.

Example replacing the prefix with another base path:

```nginx
location /api/ {
    proxy_pass http://api_backend/internal/;
}
```

Request `/api/orders/42` is forwarded as `/internal/orders/42`. If the backend lacks route `/internal/orders/42`, it returns 404 even though Nginx connected to the upstream successfully.

### 7.3. proxy_pass Comparison Table

Assume the location is `/api/` and the client requests `/api/orders/42?expand=items`:

| Configuration | URI Backend Typically Receives |
|---|---|
| `proxy_pass http://api_backend;` | `/api/orders/42?expand=items` |
| `proxy_pass http://api_backend/;` | `/orders/42?expand=items` |
| `proxy_pass http://api_backend/internal/;` | `/internal/orders/42?expand=items` |

This rule applies to standard prefix locations without URI-altering `rewrite` directives and without variables in `proxy_pass`. If the URI was modified via `rewrite` or `proxy_pass` is built dynamically with variables, processing rules differ; check proxy module documentation and verify the request target received by the backend.

### 7.4. Slash Boundary on /api and /api/

If the configuration only defines:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

request `/api/` matches the location, whereas `/api` does not match prefix `/api/` in the same way. For prefix locations ending with a slash and using proxy handlers, Nginx can automatically return a 301 for requests matching the prefix without a trailing slash.

Test both URIs:

```bash
curl -i http://127.0.0.1/api
curl -i http://127.0.0.1/api/
curl -i http://127.0.0.1/api/orders/42
```

Inspect the `Location` header, status, and actual URI received by the backend. If the API contract requires `/api` and `/api/` to behave differently, declare an exact location or intentional redirect instead of relying on implicit behavior.

## 8. Using Nginx Logs and Variables to Find Wrong Paths

When status 404 does not clarify the cause, add diagnostic fields to the access log in a test environment. These variables help reconcile requests with the filesystem and upstream:

- `$request_uri`: original URI sent by client, including query string.
- `$uri`: current normalized URI; can change via rewrites/internal redirects.
- `$document_root`: active `root`/`alias` value.
- `$request_filename`: file path Nginx computed for the request.
- `$status`: final status Nginx sent to the client.
- `$upstream_addr`: backend address called.
- `$upstream_status`: status from upstream.
- `$upstream_response_time`: upstream response time.

### 8.1. Creating a Debug Access Log

Declare `log_format` in the `http` context:

```nginx
http {
    log_format path_debug
        '$time_iso8601 request_id=$request_id '
        'host=$host server=$server_name '
        'method=$request_method request_uri="$request_uri" uri="$uri" '
        'root="$document_root" filename="$request_filename" '
        'status=$status upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time" '
        'cache=$upstream_cache_status';

    access_log /var/log/nginx/path-debug.log path_debug;
}
```

Ensure `log_format` is not nested inside `server` or `location`. Within `server`/`location` blocks, separate `access_log` directives can be chosen if needed. Validate config with `nginx -t` before reloading.

Example log line:

```text
request_uri="/assets/missing.css" uri="/assets/missing.css"
root="/srv/www/site" filename="/srv/www/site/assets/missing.css"
status=404 upstream_addr="-" upstream_status="-"
```

This indicates the request was handled locally with no upstream status for that request.

Another example:

```text
request_uri="/api/missing" uri="/api/missing"
status=404 upstream_addr="127.0.0.1:18082" upstream_status="404"
```

This indicates the backend returned 404. Open the backend logs and confirm the URI it received.

### 8.2. Recording Paths After Internal Redirects

If `try_files` transfers `/dashboard` to `/index.html`, `$request_uri` can still hold `/dashboard` while the current `$uri` changes to `/index.html`. Depending on log timing and handler, path variables reflect the context processing the request at the end of execution.

To understand the full flow:

1. Record the initial request URI.
2. Determine the initial location selected from the normalized URI.
3. Check which internal redirect URI the final `try_files` parameter or `index` produces.
4. Identify the new location handling the URI after redirect.
5. Cross-reference the final request filename and final status.

Do not rely solely on `$request_filename` in an access log to infer every candidate `try_files` checked; that variable reflects the current filename in the final context, not the list of all candidates.

### 8.3. When Custom Error Pages Mask the 404 Source

`error_page` configurations can transfer a status to another URI. With proxying, `proxy_intercept_errors on` allows Nginx to handle certain error responses from upstream via `error_page` instead of passing the raw response body back to the client.

Example:

```nginx
location /api/ {
    proxy_intercept_errors on;
    error_page 404 /errors/not-found.json;
    proxy_pass http://api_backend;
}

location = /errors/not-found.json {
    root /srv/www/site;
    internal;
}
```

In this scenario, the client may receive an error body served by Nginx even though the upstream originally returned 404. When investigating, compare `$upstream_status` with `$status` and backend logs. Ignoring `proxy_intercept_errors`/`error_page` can make you mistake a custom error page for an initial filesystem error.

Custom error pages must be checked to ensure the target file exists and does not create an internal redirect loop. Do not use error pages to turn backend errors into status 200 unless that is an explicitly designed contract.

## 9. Step-by-Step Investigation Workflow

When a URL returns 404, follow this sequence to avoid trial-and-error edits.

### Step 1: Record the Exact Request

Record completely:

- Scheme: HTTP or HTTPS.
- `Host` header and SNI if HTTPS.
- Method.
- Path and query string.
- HTTP version.
- Routing-relevant headers such as `Authorization`, `Origin`, or `Accept`.
- Timestamp and request ID if available.

The same path with a different hostname can enter a different server block. The same hostname with a different trailing slash can hit a different location or upstream URI.

### Step 2: Confirm the Virtual Host

Use `curl` sending the `Host` header when testing HTTP:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1/assets/app.css
```

For HTTPS, use the hostname URL and `--resolve` to preserve SNI:

```bash
curl -i \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/certs/test-ca.crt \
  https://app.example.test/assets/app.css
```

Inspect `server_name`, listeners, and `default_server`. If an unrecognized hostname hits the default server, the outcome can be 404 even if the file exists in another virtual host.

### Step 3: Identify the Selected Location

Read the loaded config via `nginx -T` in a protected environment. Check:

- Whether an exact location matches.
- Which longest prefix is selected.
- Whether a `^~` prefix blocks regexes.
- Which regex location matches first.
- Whether any `rewrite` or internal redirect occurs.

Use route markers or access logs in a test environment if needed to confirm the specific location.

### Step 4: If Serving Files, Compute the Filesystem Path

Write out the mapping:

```text
root /srv/www/site + URI /assets/app.css
= /srv/www/site/assets/app.css

alias /srv/www/image-store/ with location /images/
and URI /images/logo.png
= /srv/www/image-store/logo.png
```

Then check the file inside the right container/pod, distinguishing a missing file from read permission errors. Check symlinks, volume mounts, case-sensitive filenames, and release artifacts.

### Step 5: If try_files or index Is Used, Trace Internal Redirects

List candidates in order and verify whether files exist. If the final candidate is a URI or named location, open the corresponding handler and inspect the new location. For SPAs, ensure APIs have their own location so API errors do not fall back to `index.html`.

### Step 6: If Proxying, Verify the URI the Backend Receives

Compare `proxy_pass` with and without a URI suffix. Check backend access logs, `Host` header, and method. If possible, call the backend directly from the same network as Nginx using the exact path to see if it returns 404.

### Step 7: Inspect Rewrites and Error Handling

Check `rewrite`, `try_files`, `index`, `error_page`, and `proxy_intercept_errors`. An internal redirect or custom error page can make the final response differ from where the error first occurred.

### Step 8: Make a Small Change, Re-Test, Compare

Fix exactly one cause, run `nginx -t`, reload per procedure, then re-send the original request. Run additional regression tests for adjacent routes such as `/api`, `/api/`, `/assets`, `/assets/`, and another hostname.

## 10. Lab: Distinguishing Local 404 from Upstream 404

The lab builds an Nginx web server with static assets, an alias directory, an SPA fallback, and a small API backend. The two types of 404 will produce distinct log entries.

### 10.1. Preparing Directories

Create the layout:

```text
/srv/www/site/
  index.html
  assets/
    app.css
/srv/docs/current/
  index.html
/srv/www/image-store/
  logo.txt
```

File contents can be simple:

```text
/srv/www/site/index.html: frontend shell
/srv/www/site/assets/app.css: body { color: black; }
/srv/docs/current/index.html: documentation home
/srv/www/image-store/logo.txt: image-store fixture
```

If using Docker, mount these directories into the Nginx container at the exact paths. Create files inside the test container or in the mounted host directory; do not create them only somewhere the container cannot see.

### 10.2. Creating the Mock Backend

Example Node.js backend listening on loopback port 18082:

```javascript
const http = require("node:http");

http.createServer((req, res) => {
  console.log(req.method, req.url);

  if (req.url === "/orders/42") {
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end('{"id":42,"status":"ok"}');
  }

  res.writeHead(404, { "Content-Type": "application/json" });
  res.end(JSON.stringify({ error: "route_not_found", path: req.url }));
}).listen(18082, "127.0.0.1");
```

The backend returns 200 for `/orders/42` and 404 for remaining paths. Terminal output shows the URI forwarded by Nginx.

### 10.3. Nginx Configuration

```nginx
upstream app_backend {
    server 127.0.0.1:18082;
}

server {
    listen 127.0.0.1:18081;
    server_name app.example.test;

    root /srv/www/site;
    index index.html;

    location ^~ /api/ {
        proxy_pass http://app_backend/;
    }

    location /manual/ {
        alias /srv/docs/current/;
        index index.html;
    }

    location /images/ {
        alias /srv/www/image-store/;
    }

    location ^~ /assets/ {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Configuring `proxy_pass` with a trailing `/` URI strips the `/api/` prefix when forwarding to the backend. Thus, `/api/orders/42` becomes `/orders/42`. The API location uses `^~` to avoid generic regex locations catching API requests. The SPA fallback applies only to remaining routes.

In this lab, Nginx and the Node backend run in the same network namespace on one machine. If running in two containers, do not use `127.0.0.1` to reach the backend container; use the backend's DNS service name and port on the Docker network.

### 10.4. Testing Successful Routes

Test static asset:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/assets/app.css
```

Expected: HTTP 200 and CSS content.

Test alias:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/images/logo.txt
```

Expected: HTTP 200 and fixture content from `/srv/www/image-store/logo.txt`.

Test alias directory index:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/manual/
```

Expected: HTTP 200 and documentation home content.

Test SPA fallback:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/dashboard
```

Expected: HTTP 200 and frontend shell from `index.html`.

Test API:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/api/orders/42
```

Expected: HTTP 200 and JSON from backend. Backend terminal logs `GET /orders/42`.

### 10.5. Producing Both Types of 404 for Comparison

Local 404: request a nonexistent file:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/assets/missing.css
```

Expected: HTTP 404, access log shows status 404 and empty or hyphen `upstream_status`. With `try_files`, Nginx checks candidates in file-test mode and does not necessarily log `open() failed` for every missing candidate; use `request_filename` and `root` config to identify the path. If a direct static handler attempts to open a missing file, the error log may record `open() failed`.

Upstream 404: request an API route absent on the backend:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:18081/api/missing
```

Expected: HTTP 404 with JSON `route_not_found`. Backend logs `GET /missing`; Nginx access log shows `upstream_status` 404 and corresponding `upstream_addr`.

Compare both outcomes to verify the status is identical while the source differs.

### 10.6. Testing Path Boundaries and Cleaning Up the Lab

Send additional requests:

```bash
curl -i http://127.0.0.1:18081/api
curl -i http://127.0.0.1:18081/api/
curl -i http://127.0.0.1:18081/manual
curl -i http://127.0.0.1:18081/manual/
```

Record redirects, statuses, and paths received by the backend. After the lab, stop the test backend, remove the server block and fixture files you created, run `nginx -t`, and reload a valid configuration. Do not delete or alter files belonging to shared or production environments.

## 11. Easily Overlooked Causes

### 11.1. Hostnames and Default Server

A file may exist and `root` may be correct, yet requests still return 404 because the client lands in a different server block. Check `Host` header, SNI, listener, and `server_name`. When multiple configuration files are included, do not rely on filenames or filename order to guess the final server block; inspect `nginx -T` and test with the actual hostname.

### 11.2. Case-Sensitive Filenames

Linux filenames are case-sensitive. `App.css` is not `app.css`. Developers using case-insensitive filesystems may not notice the issue until deploying to Linux. Check exact filenames in the image/release and maintain lowercase conventions for asset URLs where appropriate.

### 11.3. Permissions and Symlinks

Permission errors usually appear as 403 with `Permission denied`. Check worker user, execute/traverse permissions on all parent directories, ACLs, SELinux/AppArmor, and symlink targets. Do not solve with `chmod 777`; grant minimum read/traverse permissions to the worker and keep private keys/secrets outside public directories.

A symlink can point to a path that exists on the host yet does not exist inside the container. Check symlink targets from inside the exact container/pod.

### 11.4. Volume Mounts and Desynchronized Releases

If HTML references `/assets/app.abc123.css` while the new release only contains `app.def456.css`, Nginx returns 404 for the old asset. This often happens when frontend and static files are deployed non-atomically or HTML is cached longer than asset retention.

Retain versioned/hashed assets while old HTML is still served. Deploy assets before HTML referencing new assets; when rolling back, ensure assets from the prior release remain present.

### 11.5. Cached 404s

If proxy cache stores a 404 response, the backend may already be fixed while clients still receive 404 from cache until the entry expires or is purged per deployment procedures.

Check:

- Whether `$upstream_cache_status` is `HIT`.
- Whether the cache key includes host and necessary URI/query.
- Whether `proxy_cache_valid 404` or backend `Cache-Control`/`Expires` caused the 404 response to be cached.
- Whether a cache zone is shared across virtual hosts without differentiating tenant/host in the key.
- Whether a CDN or other cache layer sits in front of Nginx.

Example configuration that intentionally caches 404s:

```nginx
http {
    proxy_cache_path /var/cache/nginx/api
        keys_zone=api_cache:10m
        max_size=100m;

    server {
        location /api/ {
            proxy_cache api_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 30s;
            proxy_pass http://api_backend;
        }
    }
}
```

This example must follow valid context structure: `proxy_cache_path` in `http`, while `proxy_cache` and `proxy_cache_valid` sit in `location`/`server`. If a 404 response is cached for 30 seconds, fixing the backend immediately will not guarantee the next request reaches the upstream. Use cache status logs to confirm. Only bypass/purge cache via controlled procedures; do not wipe the entire production cache as an arbitrary debugging step.

### 11.6. Rewrites and error_page

A `rewrite` can change the URI before proxying or internal redirect. An `error_page` can alter where the error body is generated. When a client receives 404, locate every `rewrite`, `try_files`, `index`, and `error_page` that could affect that route.

If `proxy_intercept_errors` is enabled, compare the upstream status with the final status. If using `error_page` for multiple statuses, verify the error handler URI exists and does not fall into a location creating a loop.

### 11.7. Host Header to Upstream

Some backends route based on the `Host` header. Nginx by default can send `Host` matching the upstream host; `proxy_set_header Host $host;` changes this to the hostname requested by the client.

If the backend only serves `api.internal` while Nginx sends `app.example.test`, the backend may return 404 even with the right path. Inspect the `Host` actually received by the backend in logs; configure `Host` per the application contract and test both public and upstream hostnames.

## 12. Self-Check Exercises

1. **root:** Which file does request `/assets/app.css` with `root /srv/www/site` map to?  
   **Answer:** `/srv/www/site/assets/app.css`.

2. **alias:** With `location /images/` and `alias /data/image-store/`, where does request `/images/logo.png` point?  
   **Answer:** `/data/image-store/logo.png`; `alias` replaces the matched location prefix.

3. **try_files:** In `try_files $uri $uri/ =404;`, what does the final parameter mean?  
   **Answer:** If no candidate exists, Nginx returns 404.

4. **SPA fallback:** Why should `/index.html` not be used as a blanket fallback for APIs?  
   **Answer:** Missing API routes would return frontend HTML with status 200, masking the JSON 404 the client expects.

5. **proxy_pass:** With `location /api/` and `proxy_pass http://backend/;`, what path does the backend normally receive for `/api/orders/42`?  
   **Answer:** `/orders/42`; the `/api/` prefix is replaced by `/` in `proxy_pass`.

6. **Upstream 404:** What signs indicate the backend returned 404?  
   **Answer:** `$upstream_status` shows 404, `$upstream_addr` shows the peer, and backend logs record the corresponding request.

7. **Local 404:** What does error log `open() failed (2: No such file or directory)` indicate?  
   **Answer:** Nginx computed a filesystem path but did not find the file there.

8. **Index:** Why can an existing directory still fail to serve a default page?  
   **Answer:** Missing configured index file, wrong path/permissions, or an internal redirect to another location.

9. **Cache:** The backend route is fixed, yet Nginx still returns 404. Which variable should you check?  
   **Answer:** `$upstream_cache_status`, along with cache key, TTL, and fronting cache layers.

10. **Host:** Why can a file exist yet the request still return 404?  
    **Answer:** The request may have entered a different virtual host/default server than the server block containing the file.

## 13. Checklist and Official References

Before concluding and fixing a 404 error, check:

- [ ] Recorded exact scheme, `Host`/SNI, method, path, query, and HTTP version.
- [ ] Confirmed the request enters the right virtual host and listener.
- [ ] Distinguished final status from upstream status.
- [ ] Checked error logs for `open() failed`, `No such file`, or `Permission denied`.
- [ ] Calculated the path from `root` or `alias` instead of guessing.
- [ ] Checked inherited and overridden `root`/`alias` across include files.
- [ ] Verified the file inside the exact container/pod/release serving requests.
- [ ] Verified case-sensitive filenames, symlinks, volume mounts, and parent directory permissions.
- [ ] Listed `try_files` candidates in exact order.
- [ ] Checked internal redirect URIs and the location selected after redirect.
- [ ] Checked index files and directory trailing slashes.
- [ ] APIs have dedicated locations and do not fall into the SPA fallback.
- [ ] Verified the URI received by the backend after `proxy_pass`/`rewrite`.
- [ ] Checked the `Host` header and method actually received by the backend.
- [ ] Checked `proxy_intercept_errors` and `error_page` if configured.
- [ ] Checked cache status, cache key, and negative-cache TTL if responses may be cached.
- [ ] Re-ran the original request and regression tests for adjacent paths after fixing.
- [ ] Ran `nginx -t` before reloading and monitored logs after the change.

Official references:

- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `root`, `alias`, `try_files`, `index`, `error_page`, and request filename variables.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, `proxy_intercept_errors`, `proxy_set_header`, and proxy caching.
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): virtual host selection and request processing.
- [Nginx — Configuring logging](https://nginx.org/en/docs/http/ngx_http_log_module.html): access logs, `log_format`, and logging variables.
- [Nginx — Serving static content](https://nginx.org/en/docs/beginners_guide.html#static): `root` configuration and serving static files.

**Key takeaway:** When encountering 404, first determine whether the response came from Nginx's filesystem, an internal redirect, an upstream, or a cache. For local files, compute the exact path from `root`/`alias` and trace `try_files`/`index`. For reverse proxies, verify the URI and `Host` received by the backend after `proxy_pass`. Use access logs, error logs, and backend logs to prove the cause before editing configuration.
