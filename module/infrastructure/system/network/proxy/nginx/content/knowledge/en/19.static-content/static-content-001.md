# Serving Static Files Directly and Its Relationship with Reverse Proxy

## 1. Nginx's Role When Serving Static Content

A website typically has two groups of content:

- **Static files:** HTML, CSS, JavaScript, images, fonts, PDFs, and files pre-generated on the filesystem or storage.
- **Dynamic content:** APIs, pages rendered based on user data, database queries, logins, shopping carts, or transaction processing.

Nginx can read static files directly from the filesystem and return them to the client without forwarding requests through the backend application. For dynamic content, Nginx typically acts as a reverse proxy to forward requests to one or more upstreams.

```text
                       Client
                          |
                          v
                    Nginx :443
                          |
             +------------+------------+
             |                         |
       Request /assets/...       Request /api/...
             |                         |
             v                         v
       Static file handler        Reverse proxy
             |                         |
             v                         v
    /srv/www/site/public/       Application upstream
    CSS, JS, images, fonts       API / business logic
             |                         |
             +------------+------------+
                          |
                          v
                       Response
```

Serving static files directly reduces requests hitting the backend, avoids consuming application workers or database connections for file read operations, and leverages sendfile, cache headers, conditional requests, and range requests. The backend can focus on dynamic business logic.

This lesson belongs to the **Static Content** chapter of the NETWORK_PROXY_NGINX module. The module practices using Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; while also extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of the backend.

### Learning Objectives

After this lesson, you will be able to:

1. Configure Nginx to serve files directly using `root` and `alias`.
2. Understand how Nginx combines a URI with a filesystem path.
3. Predict the location selection result when static paths and proxy paths coexist.
4. Use `try_files`, `index`, and named locations to serve files or forward requests to the backend.
5. Distinguish SPA fallbacks from fallbacks to a server-side application.
6. Configure MIME types, cache headers, conditional requests, and range requests.
7. Apply compression and appropriate file delivery optimizations.
8. Protect sensitive files, hidden directories, and filesystem paths.
9. Investigate 403/404 errors, file permissions, logs, and reverse proxy behavior.

## 2. Static Content and Reverse Proxy Solve Two Different Types of Requests

A virtual host can serve static files and proxy dynamic content within the same server block.

| Request | Typically Appropriate Handling | Example |
|---|---|---|
| /assets/app.css | Read directly from the filesystem | Pre-built CSS |
| /images/logo.svg | Read directly from the filesystem | Logo |
| /downloads/manual.pdf | Read directly or via internal storage | Downloadable document |
| /api/orders | Reverse proxy to backend | Business API |
| /login | Reverse proxy or application-rendered | Authentication |
| /dashboard | Static SPA shell or backend-rendered | Dynamic UI |

A static request usually only requires Nginx to locate the file, have read permission, and return the response. A dynamic request requires a healthy backend, an upstream connection, application processing, and potentially access to databases or other services.

You should not proxy every request just because the application has a backend. If a CSS file already resides in the public directory, routing it through the backend usually adds extra hops, application load, and latency. Conversely, you should not serve private files directly just because the files exist on disk. Files requiring authentication or authorization checks should go through the application, or use a controlled internal redirect mechanism such as `X-Accel-Redirect`.

## 3. root: Appending the URI to the Document Root

The `root` directive sets the root directory used to construct the filesystem path. Nginx appends the request URI to the `root` value.

Example:

```nginx
server {
    listen 80;
    server_name www.example.test;

    root /srv/www/site/public;
    index index.html;
}
```

If a client requests:

```http
GET /images/logo.svg HTTP/1.1
Host: www.example.test
```

Nginx looks for the file:

```text
/srv/www/site/public/images/logo.svg
```

Conceptual formula:

```text
filesystem path = root + request URI
/srv/www/site/public + /images/logo.svg
= /srv/www/site/public/images/logo.svg
```

`root` can be placed in contexts supported by the directive such as `http`, `server`, or `location`. Placing it at `server` typically lets locations share a common document root; specific locations can set a different `root` when needed.

### 3.1. Example Directory Structure

```text
/srv/www/site/
└── public/
    ├── index.html
    ├── favicon.ico
    ├── assets/
    │   ├── app.8f31c2.css
    │   └── app.2a9d11.js
    ├── images/
    │   └── logo.svg
    └── downloads/
        └── guide.pdf
```

With `root /srv/www/site/public`, the URI `/images/logo.svg` maps to `/srv/www/site/public/images/logo.svg`. Nginx needs traverse permissions on parent directories and read permission on the file. Even if the path is correct, a worker process without read permission can still return 403.

`root` is a filesystem path, not a public URL. If files live on remote object storage or a CDN, you must design an appropriate origin/storage integration or reverse proxy; `root` does not fetch files over HTTP by itself.

## 4. alias: Replacing the Location Prefix

`alias` maps a location to a different directory or file. Unlike `root`, `alias` **replaces the part of the URI that matched the location** with the alias path.

Example:

```nginx
location /media/ {
    alias /srv/cdn/media/;
}
```

The request `/media/products/item-01.jpg` is mapped to:

```text
/srv/cdn/media/products/item-01.jpg
```

Comparison:

| Request URI | With root /srv/www/site/public | With alias on /media/ |
|---|---|---|
| /media/a.jpg | /srv/www/site/public/media/a.jpg | /srv/cdn/media/a.jpg |
| /media/2026/a.jpg | /srv/www/site/public/media/2026/a.jpg | /srv/cdn/media/2026/a.jpg |

Use `alias` when the URL prefix does not match the directory structure on disk, or when you need to map a URL namespace to a separate directory.

### 4.1. Trailing Slashes Must Be Consistent

For a prefix location pointing to a directory, both sides are typically written with a trailing slash:

```nginx
location /media/ {
    alias /srv/cdn/media/;
}
```

This makes the replaced prefix clear. A mismatched trailing slash can produce unexpected paths or cause errors when Nginx appends the remaining URI segment.

### 4.2. alias with Regex Locations

If using `alias` inside a regex location, the configuration must capture the path portion and reference that capture in `alias`:

```nginx
location ~ ^/users/(?<user_id>[0-9]+)/files/(.+)$ {
    alias /srv/user-files/$user_id/$2;
}
```

This example only illustrates the capture technique; during implementation, verify the pattern, capture names, access permissions, and path normalization behavior. For simple structures, prefix locations are usually easier to read and less error-prone.

Do not swap `root` for `alias` by guesswork. Determine which part of the URI is kept and which part is replaced, then verify with a concrete request.

## 5. location Matching: How Nginx Chooses Where to Handle a Request

Within the same server block, Nginx uses a location selection algorithm. Picking the wrong location can send static files to the backend, look up API routes on the filesystem, or bypass file protection rules.

Common forms:

| Syntax | Meaning |
|---|---|
| location = /path | Exact URI match |
| location ^~ /prefix/ | Priority prefix; if selected, skips regex matching |
| location /prefix/ | Standard prefix |
| location ~ regex | Case-sensitive regex |
| location ~* regex | Case-insensitive regex |
| location / | Broadest prefix, typically used as fallback |

General selection process:

1. Nginx checks exact locations with the equals sign modifier.
2. If none match, it finds the longest matching prefix.
3. If the longest prefix has the `^~` modifier, use that prefix and do not evaluate regexes.
4. If `^~` is absent, Nginx evaluates regex locations in declaration order; the first matching regex is selected.
5. If no regex matches, the longest prefix found earlier is used.

Example:

```nginx
location = /healthz {
    return 200 "ok\n";
}

location /assets/ {
    root /srv/www/site/public;
}

location ~* \.(?:css|js|png|jpg|svg)$ {
    expires 1h;
}

location / {
    proxy_pass http://app_pool;
}
```

The request `/assets/app.css` can be handled by the extension-based regex because the `/assets/` prefix does not use `^~`. If you want the assets prefix to take precedence over other regexes, you can use `location ^~ /assets/`; however, you must consider security regexes such as blocking hidden files. An overly broad `^~` can prevent deny regexes from being evaluated.

### 5.1. Why Does location Matching Matter for Static Content?

Suppose you have:

```nginx
location /api/ {
    proxy_pass http://app_pool;
}

location / {
    root /srv/www/site/public;
    try_files $uri $uri/ =404;
}
```

The request `/api/orders` enters `location /api/` and is proxied. The request `/assets/app.css` enters `location /` and is looked up in the document root.

If you add a regex location handling `.css`, `.js`, `.jpg` extensions, the regex can be chosen instead of prefix `/` unless a prefix uses `^~`. When there are multiple static, proxy, deny, and cache rules, review the entire set of locations rather than reading a single block in isolation.

## 6. try_files: Checking Files Before Falling Back

The `try_files` directive checks in order for the existence of files/directories relative to the active `root` or `alias`. If none are found, Nginx can internally redirect to a URI, transfer to a named location, or return a status code.

Static-only example:

```nginx
server {
    root /srv/www/site/public;

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Meaning:

- Try the file corresponding to `$uri`.
- If it does not exist, try the directory `$uri/`.
- If neither exists, return 404.

Static combined with backend example:

```nginx
location / {
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_pool;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

Nginx serves existing files directly. If the URI does not correspond to a file or directory, the request is transferred internally to the named location `@application`, where Nginx proxies to the backend.

### 6.1. Separating Assets So Missing Files Do Not Fall Through to the Backend

A practical configuration should isolate asset paths:

```nginx
location /assets/ {
    root /srv/www/site/public;
    try_files $uri =404;
}

location /api/ {
    proxy_pass http://app_pool;
}

location / {
    root /srv/www/site/public;
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_pool;
}
```

If `/assets/missing.css` does not exist, Nginx returns 404 immediately. This prevents the backend from receiving a broken static file request and accidentally returning application HTML with status 200.

`try_files` does not authenticate users or enforce business authorization by itself. It only checks file/directory paths and chooses the next action.

### 6.2. try_files and Internal Redirects

The last parameter of `try_files` can be a URI, a named location, or a status code. When falling back to another URI, Nginx can perform an internal redirect and re-select a location for the new URI.

This also relates to `index`: when a directory request resolves to an index file, Nginx can internally redirect to the index URI and then select the matching location again.

## 7. index and Handling Directory Requests

When a client requests a directory such as `/`, Nginx can return an index file if configured:

```nginx
server {
    root /srv/www/site/public;
    index index.html index.htm;
}
```

A request for `/` looks for an index file in the document root. A request for `/docs/` can look for:

```text
/srv/www/site/public/docs/index.html
/srv/www/site/public/docs/index.htm
```

If there is no index file and `autoindex` is off, Nginx typically does not display a file listing; directory requests can return 403. Do not enable directory listing just to mask a missing index error.

### 7.1. Directory Slashes and Redirects

Nginx typically normalizes directory requests with a trailing slash when index handling is needed. If a user accesses `/docs` while the actual directory is `docs/`, Nginx can redirect to `/docs/` to keep URLs consistent. Verify redirects and canonical URLs, especially when the application generates relative links.

### 7.2. autoindex

`autoindex` can generate a directory listing of files:

```nginx
location /public-downloads/ {
    root /srv/www/site;
    autoindex on;
}
```

Enable it only when directory listing is an intentionally requested feature. Otherwise, keep `autoindex off` to avoid accidentally exposing filenames, directory structures, or backup files.

## 8. Combining Static Content and Reverse Proxy in One Virtual Host

Complete example:

```nginx
upstream app_pool {
    server 127.0.0.1:9000;
    server 127.0.0.1:9001;
}

server {
    listen 80;
    server_name app.example.test;

    root /srv/www/app/public;
    index index.html;

    # Pre-built assets: serve only existing files.
    location /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }

    # API always goes to the application.
    location /api/ {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Existing files are served directly; dynamic routes fall back to the backend.
    location / {
        try_files $uri $uri/ @application;
    }

    location @application {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Processing flow:

- `/assets/app.js`: Nginx looks up the file in `/srv/www/app/public/assets/app.js`; missing files return 404.
- `/api/orders`: `location /api/` is selected and the request goes to the upstream.
- `/about.html`: if the file exists, Nginx returns it directly.
- `/account/profile`: if no file or directory exists, Nginx transfers to the named location `@application`.

This pattern separates static assets, APIs, and dynamic routes. In production deployments, TLS frontends can be added to the HTTPS server; static file serving does not require a separate reverse proxy mechanism.

### 8.1. proxy_pass With URI and Without URI

In the HTTP proxy, a trailing URI in `proxy_pass` affects how Nginx forwards paths. For example:

```nginx
location /api/ {
    proxy_pass http://app_pool;
}
```

Nginx passes the request URI to the upstream while preserving the corresponding URI path. On the other hand:

```nginx
location /api/ {
    proxy_pass http://app_pool/;
}
```

replaces the `/api/` prefix with `/` according to `proxy_pass` rules in a prefix location. This can alter the route the backend receives. When static fallback uses a named location, the proxy configuration must also be checked against the URI the application expects.

## 9. SPA Fallback and Server-Side Fallback

Two types of fallback are frequently confused.

### 9.1. Single Page Application (SPA)

An SPA may have only a single HTML shell file; a browser-side router handles paths such as `/users/42` or `/settings`.

```nginx
server {
    root /srv/www/spa/dist;
    index index.html;

    location /api/ {
        proxy_pass http://api_pool;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

If `/users/42` is not a real file/directory, Nginx returns the contents of `/index.html`; browser JavaScript reads the URL and renders the route. APIs need a dedicated location so `/api/...` requests do not receive the HTML shell.

### 9.2. Server-Side Application

If the route `/users/42` requires the backend to query data and render the response, use a named location proxy fallback:

```nginx
location / {
    try_files $uri $uri/ @application;
}

location @application {
    proxy_pass http://app_pool;
}
```

Do not use an `/index.html` fallback for a server-side application if routes must be handled by the backend. Conversely, do not proxy every SPA route to the backend if the static shell is pre-built and the browser router is responsible.

## 10. MIME Types and Content-Type

When returning a file, Nginx must send an appropriate `Content-Type`. For example, CSS is `text/css`, JavaScript uses an appropriate JavaScript MIME type, PNG is `image/png`, and SVG is `image/svg+xml`.

Configuration typically includes:

```nginx
http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
}
```

The `mime.types` file maps extensions to MIME types. If no mapping exists, `default_type` is used. The path to the MIME types file depends on the package; verify the file installed with Nginx.

| Extension | Example Content-Type |
|---|---|
| .html | text/html |
| .css | text/css |
| .js | application/javascript or appropriate JavaScript MIME |
| .json | application/json |
| .svg | image/svg+xml |
| .png | image/png |
| .jpg | image/jpeg |
| .pdf | application/pdf |
| .woff2 | font/woff2 |

If the browser downloads a file instead of rendering it, or rejects JavaScript due to MIME type, check the `Content-Type` response header, the `mime.types` file, and `default_type`. Do not fix this by setting all files to `text/plain`.

## 11. Conditional Requests, ETag, and Range

The Nginx static file handler supports HTTP mechanisms that save bandwidth.

### 11.1. Last-Modified and If-Modified-Since

Static responses typically include `Last-Modified`. Browsers send `If-Modified-Since` when checking whether a file has changed. If the file has not changed, Nginx can return `304 Not Modified` without resending the full body.

### 11.2. ETag and If-None-Match

`ETag` is a validator representing a version of a representation. Clients send `If-None-Match`; if the ETag still matches, the server can return 304. ETag can be enabled/disabled with the `etag` directive as needed, though you should not disable it simply out of unfamiliarity with the header.

### 11.3. Range Requests

A client can request only part of a file:

```http
GET /downloads/video.mp4 HTTP/1.1
Range: bytes=0-1023
```

The server can return `206 Partial Content` with `Content-Range`. Range requests are useful for resuming downloads, media seeking, and fetching large files. The static handler can process range requests directly.

| Response | Common Meaning |
|---|---|
| 200 OK | Returns the full representation |
| 206 Partial Content | Returns the requested byte range |
| 304 Not Modified | Client may use its cached copy |
| 416 Range Not Satisfiable | Range is invalid or outside the representation size |

Use `curl -I` to inspect headers; use `curl` with a `Range` header to test range behavior. Do not treat a 200 status as proof that all conditional/range requests are handled properly.

## 12. Cache Headers for Static Assets

Nginx can set cache policies via HTTP response headers. Browser/CDN caching differs from Nginx proxy caching: headers instruct clients and intermediaries on storing responses, whereas `proxy_cache` is Nginx's mechanism for caching responses from upstreams.

### 12.1. Fingerprinted Asset Filenames

Built files with a hash in their filename, for example:

```text
app.8f31c2.css
vendor.2a9d11.js
logo.4e91aa.svg
```

When content changes, the build generates a new filename. Existing URLs never change their content, so they can be cached long-term:

```nginx
location /assets/ {
    try_files $uri =404;
    add_header Cache-Control "public, max-age=31536000, immutable";
}
```

`immutable` hints that the browser does not need to revalidate the file during its freshness lifetime if the URL has not changed. Apply long caching only when filenames are genuinely versioned/fingerprinted and the build/deploy pipeline supports it.

### 12.2. HTML Entry Points Typically Need Revalidation

`index.html` usually points to new asset filenames after each deployment. If HTML is cached too long, browsers may continue referencing old files that have already been deleted.

Example:

```nginx
location = /index.html {
    add_header Cache-Control "no-cache";
}
```

`no-cache` allows storing the response but requires revalidation before reusing the cached copy; it differs from `no-store`, which instructs caches not to store the response at all. For sensitive content, policies may require `private` or `no-store` depending on data requirements.

### 12.3. expires and add_header

The `expires` directive can generate `Expires` and `Cache-Control: max-age=...`:

```nginx
location ~* \.(?:css|js|png|jpg|svg|woff2)$ {
    expires 7d;
}
```

You can use `add_header Cache-Control` for finer-grained policy control. Avoid producing multiple conflicting `Cache-Control` headers by combining `expires` and `add_header` without understanding the output. `add_header` also follows inheritance rules: parent-level values are inherited only when the current block defines no `add_header` directives of its own; inspect the effective configuration if common headers exist at the `server` or `http` level.

Do not set `public, immutable` on responses containing private user data. Cache policies must reflect access controls and content mutability.

## 13. Compression and File Delivery Optimization

### 13.1. Dynamic gzip

Nginx can compress eligible responses using gzip:

```nginx
http {
    gzip on;
    gzip_vary on;
    gzip_min_length 1024;
    gzip_types
        text/css
        application/javascript
        application/json
        image/svg+xml;
}
```

HTML is typically handled by the gzip module when enabled. `gzip_types` adds other MIME types. Compression reduces bandwidth for text-based assets at the cost of CPU; JPEG/PNG images, videos, or already compressed files rarely benefit much.

`gzip_vary on` adds `Vary: Accept-Encoding` to responses so caches distinguish compressed and uncompressed representations.

### 13.2. gzip_static

If the build pipeline pre-generates `.gz` files alongside original files, the `gzip_static` module can serve the pre-compressed copies:

```nginx
location /assets/ {
    gzip_static on;
    try_files $uri =404;
}
```

`ngx_http_gzip_static_module` may need to be compiled or loaded separately depending on the package. Do not assume this directive is always available. The compressed copy must match the original file exactly and be deployed together with it.

### 13.3. sendfile and tcp_nopush

Common optimizations for static delivery:

```nginx
http {
    sendfile on;
    tcp_nopush on;
}
```

- `sendfile on` allows Nginx to use the operating system's `sendfile` mechanism to transfer file data more efficiently under supported conditions.
- `tcp_nopush on` can optimize how headers and file data are packetized when combined with `sendfile` on supported platforms.

These are not a substitute for performance testing. Behavior depends on OS, filesystem, storage, TLS, file sizes, and network path.

### 13.4. open_file_cache

For workloads with many static files and high access frequency, consider caching metadata and file descriptors:

```nginx
http {
    open_file_cache max=10000 inactive=30s;
    open_file_cache_valid 60s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;
}
```

These values are examples only. This cache stores open file information and lookup errors per Nginx's mechanism; it is not an HTTP content cache like `proxy_cache`. Consider file updates, atomic deployments, and metadata validity intervals.

## 14. Protecting the Filesystem and Non-Public Content

Serving files directly means Nginx can read paths that the configuration permits mapping to. Restrict the document root to an explicitly designed `public` directory.

### 14.1. Do Not Set the Document Root to the Source/Project Directory

Do not set the document root to a project directory that also contains `.env`, configuration files, source code, backups, or private data.

Create a separate `public` directory:

```text
/srv/www/app/
├── .env
├── config/
├── private/
└── public/
    ├── index.html
    └── assets/
```

and configure:

```nginx
root /srv/www/app/public;
```

Only content intended to be public should reside inside the document root.

### 14.2. Blocking Hidden Files and Backup Files

Example:

```nginx
# Block hidden file/directory paths, except .well-known.
location ~ /\.(?!well-known) {
    deny all;
}

# Block common backup extensions.
location ~* \.(?:bak|old|orig|swp|sql|env)$ {
    deny all;
}
```

Regexes must be reviewed alongside ordering and other locations. If a prefix location uses `^~`, Nginx may skip deny regexes; avoid creating a broad `^~` prefix that causes protection rules to be bypassed. Do not rely solely on regexes: the safest practice remains keeping secrets and backups out of the document root altogether.

### 14.3. autoindex and Private Files

Keep directory listing off unless explicitly required:

```nginx
autoindex off;
```

For private files, do not expose public URLs pointing directly to the data directory. One pattern is having the backend authenticate the user and return an `X-Accel-Redirect` header to an internal location:

```nginx
location /_protected_files/ {
    internal;
    alias /srv/private-files/;
}
```

The backend sends `X-Accel-Redirect: /_protected_files/report.pdf` only after verifying authorization. Direct client requests to `/_protected_files/report.pdf` will not be served because the location has `internal`. Nginx reads the file after the internal redirect and sends it to the client.

This mechanism lets the backend retain access control decisions while Nginx handles large file transfers. Ensure internal headers can only be generated by trusted backends and path mapping cannot access files outside the permitted area.

### 14.4. Filesystem Permissions and Symlinks

Nginx worker processes need:

- Execute/traverse permission on each parent directory.
- Read permission on the file.
- Appropriate permissions under SELinux/AppArmor or equivalent protection mechanisms.
- Available and accessible mount/storage paths.

When encountering 403, inspect permissions on every path component using `namei -l /srv/www/app/public/assets/app.css` and check the Nginx error log. Do not fix it with `chmod -R 777`; grant least-privilege permissions to the Nginx user/group.

If the application allows file uploads or symlinks in public areas, assess the risk of symlinks pointing outside the document root. Nginx provides the `disable_symlinks` directive to restrict symlink handling in supported scenarios; evaluate filesystem and performance impact before enabling it.

## 15. Logging and Diagnosing Static Content Errors

A basic access log shows which status a file request returned and how long it took:

```nginx
log_format static_diag
    '$remote_addr "$request" status=$status '
    'bytes=$body_bytes_sent request_time=$request_time '
    'referer="$http_referer" user_agent="$http_user_agent"';

access_log /var/log/nginx/static_access.log static_diag;
error_log  /var/log/nginx/error.log warn;
```

Avoid logging cookies, authorization tokens, or unnecessary private data. For static assets, logging file contents is rarely needed.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| 404 | File does not exist, wrong root/alias, rewritten URI | Check URI, document root, and filesystem path |
| 403 | Missing read/traverse permission, directory missing index, deny rule, or SELinux/AppArmor | Error log, `namei -l`, security policy |
| CSS/JS downloads instead of rendering | Wrong MIME type or unsuitable `default_type` | Response `Content-Type`, `mime.types` |
| API returns index HTML | SPA fallback applies to `/api/` | Create a separate `/api/` location |
| Static file goes to backend | Regex/location matching or `try_files` fallback | `nginx -T`, upstream log, and location precedence |
| File does not update after deploy | Browser/CDN cache or non-fingerprinted URL | `Cache-Control`, `ETag`, versioned asset name |
| Repeated 304 | Normal conditional revalidation or unexpected validator behavior | `ETag`, `Last-Modified`, request headers |
| Download resume does not work | `Range` header ignored by a layer or unsupported response | `Range`, `Content-Range`, status 206/416 |
| 502/504 | Request fell into reverse proxy or backend failed | Upstream address/status/time and error log |
| Hidden file is accessible | Deny regex bypassed by location precedence or file placed in public root | Check `^~`, regex order, and document root |

### Investigation Workflow

1. Use `nginx -T` to confirm the effective server block, `root`, `alias`, `location`, and includes.
2. Identify which location is selected for the failing URI.
3. Compute the filesystem path according to `root` or `alias` rules.
4. Check whether the file exists and whether the Nginx worker has read/traverse permissions.
5. Check `Content-Type`, cache headers, `ETag`, `Last-Modified`, and `Range` for browser-related issues.
6. If the request was proxied, inspect upstream address/status/time and backend logs.
7. Reload only after `nginx -t` succeeds.

`nginx -t` verifies syntax and that the configuration can be loaded; it does not prove that every file exists, all filesystem permissions are correct, or the backend is healthy.

## 16. Lab: Static Files and API in the Same Virtual Host

This lab creates a public directory, a small Node.js backend, and Nginx as a static server/reverse proxy. The commands below are practice instructions and were not executed on a live environment while authoring this lesson.

### 16.1. Create the Directory Tree and Static Files

```bash
mkdir -p /tmp/nginx-static-lab/public/assets
mkdir -p /tmp/nginx-static-lab/media

cat > /tmp/nginx-static-lab/public/index.html <<'EOF'
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Nginx static lab</title>
  <link rel="stylesheet" href="/assets/site.css">
</head>
<body>
  <h1>Nginx serves static files</h1>
  <p>CSS is read directly from the filesystem.</p>
  <p><a href="/api/hello">Call backend API</a></p>
</body>
</html>
EOF

cat > /tmp/nginx-static-lab/public/assets/site.css <<'EOF'
body { font-family: sans-serif; margin: 2rem; }
h1 { color: #245; }
EOF

printf 'media file from alias\n' > /tmp/nginx-static-lab/media/example.txt
```

In this lab, the `public` directory is the document root. The `media` directory resides outside the public root to demonstrate `alias`.

### 16.2. Run the Dynamic Backend

Open a terminal and run the Node.js backend on port 19000:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "application/json" });
  res.end(JSON.stringify({
    backend: "application",
    path: req.url,
    message: "response from reverse proxy"
  }) + "\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("application backend on 127.0.0.1:19000");
});
'
```

This backend is only for testing proxy routes. It has no authentication, database, or production logic.

### 16.3. Nginx Configuration

Place the following server block inside the `http` context:

```nginx
server {
    listen 127.0.0.1:18080;
    server_name static-lab.test;

    root /tmp/nginx-static-lab/public;
    index index.html;

    location /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=3600";
    }

    location /media/ {
        alias /tmp/nginx-static-lab/media/;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location / {
        try_files $uri $uri/ @application;
    }

    location @application {
        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
    }
}
```

In the lab:

- `/` is served via `index.html`.
- `/assets/site.css` is served directly by Nginx.
- `/media/example.txt` is mapped via `alias`.
- `/api/hello` is forwarded to the Node.js backend.
- `/unknown/route` has no file so it falls back to the named location `@application`.

### 16.4. Validate and Reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Reload only when `nginx -t` succeeds. If a port is already in use, change both Nginx and the backend consistently. If Nginx runs in a container, `127.0.0.1` inside the container does not automatically point to the host or another container.

### 16.5. Test Static, Alias, and Proxy

```bash
curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/assets/site.css

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/media/example.txt

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/api/hello

curl -i -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/unknown/route
```

Observations:

- HTML/CSS/media return content from the filesystem.
- API and unknown routes return JSON from the backend.
- `/assets/missing.css` must return 404 because the assets location does not fall back to the application.

### 16.6. Check Cache, MIME, and Range

```bash
curl -I -H 'Host: static-lab.test' \
  http://127.0.0.1:18080/assets/site.css

curl -i -H 'Host: static-lab.test' \
  -H 'Range: bytes=0-9' \
  http://127.0.0.1:18080/assets/site.css
```

Inspect `Content-Type`, `Cache-Control`, `Last-Modified`, `ETag` if returned, and the Range status. A short CSS file can return `206 Partial Content` if the range is valid.

To test conditional requests, copy the `ETag` from the response and send:

```bash
curl -i -H 'Host: static-lab.test' \
  -H 'If-None-Match: "ETAG_VALUE_FROM_RESPONSE"' \
  http://127.0.0.1:18080/assets/site.css
```

Replace `ETAG_VALUE_FROM_RESPONSE` with the actual value. If the validator still matches and the request does not ask for a different representation, the response can be `304 Not Modified`.

### 16.7. Clean Up the Lab

Stop the Node.js backend with `Ctrl+C`. Remove only the lab server block, run `nginx -t`, then reload the valid configuration. Delete the test directories you created only after no configuration still references them; do not modify or delete out-of-scope production configurations.

## 17. Self-Check Exercises

### Exercise 1 — root Mapping

With `root /srv/www/site/public`, what file does the request `/images/a.png` map to?

**Answer:** `/srv/www/site/public/images/a.png`, because Nginx appends the URI to `root`.

### Exercise 2 — alias Mapping

With:

```nginx
location /media/ {
    alias /srv/cdn/media/;
}
```

where does the request `/media/a.jpg` map to?

**Answer:** `/srv/cdn/media/a.jpg`; `alias` replaces the `/media/` prefix with `/srv/cdn/media/`.

### Exercise 3 — try_files

What does `try_files $uri $uri/ =404` do when a file does not exist?

**Answer:** tries the file, tries the directory, then returns 404 if neither exists.

### Exercise 4 — API and SPA Fallback

An SPA uses `try_files $uri $uri/ /index.html`. Why is a separate `/api/` location needed?

**Answer:** so API requests are not returned the SPA's HTML shell when the API URI is not a file on the filesystem.

### Exercise 5 — Missing Static File

`/assets/missing.js` does not exist. Why should the assets location return 404 instead of falling back to the backend?

**Answer:** to prevent the backend from returning HTML or a dynamic response with status 200 for a missing asset URL, making deployment or cache errors clearly detectable.

### Exercise 6 — Location Precedence

The prefix `/assets/` and a regex ending in `.css` both match. Can the regex be selected?

**Answer:** yes, if the prefix does not use `^~`; after finding the longest prefix, Nginx evaluates regexes in declaration order. `^~` prevents the regex step.

### Exercise 7 — Cache Policy

Should `public, max-age=31536000, immutable` be set on an SPA's `index.html`?

**Answer:** usually no. The HTML entry point can change after deployment and reference new assets; `no-cache` is typically used for revalidation. Long caching is better suited for fingerprinted asset filenames.

### Exercise 8 — MIME Type

CSS is returned with `Content-Type: application/octet-stream`. What should be checked?

**Answer:** `mime.types`, the `types` directive, and `default_type`; do not assign all files to the same MIME type.

### Exercise 9 — 403 When the File Exists

The file exists on disk, yet Nginx returns 403. Which causes should be checked?

**Answer:** file read permissions, parent directory traverse permissions, a directory missing an index file, deny rules, and SELinux/AppArmor.

### Exercise 10 — Private File

A report file may only be downloaded by logged-in users. Should the file be placed in the public root relying only on a hard-to-guess URL?

**Answer:** no. Have the backend authenticate and authorize the request, then stream the file or issue `X-Accel-Redirect` to an internal location.

### Exercise 11 — Conditional Request

A client sends `If-None-Match` matching the current `ETag`. Which response can be returned?

**Answer:** `304 Not Modified`, allowing the client to reuse the cached representation.

### Exercise 12 — Range Request

A client sends `Range: bytes=0-99`. What is the typical success status?

**Answer:** `206 Partial Content`, accompanied by `Content-Range` for the returned byte range.

## 18. Checklist and References

Before deploying static content alongside a reverse proxy, verify:

- [ ] `root` points to the proper public directory; no source code, secrets, backups, or private data live inside the document root.
- [ ] `alias` is used when replacing a URL prefix; trailing slashes and actual filesystem paths are verified.
- [ ] Exact, prefix, `^~`, and regex location precedence are understood.
- [ ] Assets have a dedicated location and missing files return an appropriate 404.
- [ ] APIs have a dedicated location and are not swallowed by an SPA fallback.
- [ ] `try_files` falls back to the intended target: status, SPA index, or named proxy location.
- [ ] `index` and `autoindex` are appropriate; directory listing is not enabled unintentionally.
- [ ] MIME types, `Content-Type`, `ETag`, `Last-Modified`, and `Range` behave properly.
- [ ] Cache policies distinguish fingerprinted assets, HTML entry points, and private data.
- [ ] Compression applies only to appropriate MIME types; the `gzip_static` module is verified if used.
- [ ] `sendfile`, `open_file_cache`, and other optimizations are measured with realistic workloads.
- [ ] Hidden files, backup files, and sensitive directories are not public.
- [ ] Nginx workers have least-privilege permissions to read/traverse the filesystem.
- [ ] If using `X-Accel-Redirect`, the location has `internal` and the backend only emits the header after authorization.
- [ ] Logs provide sufficient diagnostics without exposing tokens, cookies, or sensitive content.
- [ ] `nginx -t` passes before reload; behavior has been verified with an actual client.

Official references:

- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `root`, `alias`, `location`, `try_files`, `index`, `sendfile`, `open_file_cache`.
- [Nginx — Serving Static Content](https://docs.nginx.com/nginx/admin-guide/web-server/serving-static-content/): configuring `root` and `alias` to serve files.
- [Nginx — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `expires` and `add_header`.
- [Nginx — ngx_http_gzip_module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html): compressing responses with gzip.
- [Nginx — ngx_http_gzip_static_module](https://nginx.org/en/docs/http/ngx_http_gzip_static_module.html): serving pre-compressed gzip files.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): reverse proxy and `X-Accel-Redirect`.
- [MDN — HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching): cache-control, validators, and revalidation.
- [MDN — Range requests](https://developer.mozilla.org/en/docs/Web/HTTP/Guides/Range_requests): partial content and resuming downloads.

**Key takeaway:** Nginx can serve existing files itself using `root` or `alias`, while forwarding dynamic requests to upstreams via reverse proxy. `location` determines what handles a request; `try_files` determines whether a file exists and where to fall back; cache headers, MIME types, ranges, and filesystem permissions ensure content is delivered accurately, fast, and securely. Good design clearly separates public assets, APIs, and dynamic routes so each request type follows the right processing path.
