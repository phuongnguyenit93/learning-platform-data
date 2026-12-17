# SPA Routing and Avoiding Returning HTML for Missing Resources

Single Page Applications (SPAs) commonly use a client-side router to navigate between screens without reloading the entire page. When a user opens a URL such as `/projects/42` directly or refreshes that page, the browser sends a request to Nginx. This URL may not correspond to a real file or directory on the server, even though it is a valid route inside the application. Nginx needs to return `index.html` so the SPA's JavaScript can boot and handle the route.

Problems arise when an overly broad fallback is used. If a JavaScript, CSS, image, or font file is missing and Nginx returns `index.html` for it as well, the browser receives HTML where it expects a static asset. The request may carry HTTP 200, masking the deployment failure; the application then reports MIME type errors, chunk loading failures, or a blank screen. A sound SPA configuration must distinguish **client-handled routes**, **backend-handled APIs**, and **static assets that must exist on disk**.

This lesson belongs to the **Static Content** chapter of the **NETWORK_PROXY_NGINX** module. You will practice configuring Nginx to serve SPA builds, history-mode routing, separating APIs/assets, returning proper 404s for missing resources, managing deployment caches, and testing with `curl` and Developer Tools.

After this lesson, you will be able to:
- Explain why refreshing an SPA route can return 404 if Nginx lacks a fallback.
- Configure `try_files` so valid client routes receive `index.html`.
- Isolate API prefixes and asset directories from the SPA fallback.
- Ensure missing JS/CSS/image/font files return HTTP 404 instead of HTML with HTTP 200.
- Set appropriate caching for the HTML shell and content-hashed asset files.
- Diagnose MIME errors, stale caches, missing build files, and wrong deployment paths.

## 1. Why Do SPAs Need a Web Server Fallback?

### 1.1. Client-Side Routing and History Mode

An SPA typically loads an initial HTML shell, after which JavaScript initializes the router. The router inspects the pathname and renders the corresponding view. For example:

| URL | Application-Handled Route |
|---|---|
| `/` | Home page |
| `/projects` | Project list |
| `/projects/42` | Project details |
| `/settings/profile` | Profile settings |

When navigating via internal links, JavaScript can use the History API to update the URL without issuing a full-page HTTP request. However, when a user pastes `/projects/42` into the address bar, opens a bookmark, or refreshes, the browser sends a new HTTP request to Nginx.

If Nginx looks for `/projects/42` inside the document root and does not find it, it returns 404. The server does not inherently know this is a valid route inside the JavaScript application.

### 1.2. Request Flow When Refreshing a Route

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant N as Nginx
    participant F as Filesystem
    participant A as SPA application
    B->>N: GET /projects/42
    N->>F: Look for file /projects/42
    F-->>N: No matching file
    N->>F: Use fallback /index.html
    F-->>N: index.html
    N-->>B: 200 text/html
    B->>B: Load JS/CSS and initialize SPA
    B->>A: Router handles /projects/42
    A-->>B: Render project screen
~~~

The fallback only enables the browser to receive the application so the router can run. It does not prove the route exists or that the user is authorized to view it. The router and backend must still handle invalid routes, authentication, and authorization.

### 1.3. Hash Routing and History Routing

Two common URL styles:

- **Hash routing:** the route sits after `#`, such as `/#/projects/42`. The fragment is never sent in HTTP requests, so the server typically receives only `/`. This style rarely requires server-side rewrites.
- **History routing:** the route sits in the pathname, such as `/projects/42`. URLs are cleaner and easier to share, but the server must fall back to the HTML shell for valid application routes.

This lesson focuses on history routing, as that is the case requiring SPA routing in Nginx.

## 2. Three Types of Requests That Must Be Distinguished

Nginx must not handle every URL with the same fallback. Identify request groups based on prefixes and the application's URL contract.

| Group | Example | Correct Behavior When Not Found |
|---|---|---|
| SPA route | `/projects/42` | Return `index.html` for the client router to handle |
| API | `/api/projects/42` | Forward to backend; backend decides 404/401/403 |
| Static asset | `/assets/app.a81c2.js` | Return file if present; HTTP 404 if missing |
| Root static file | `/favicon.ico`, `/robots.txt` | Return file or 404 |
| Health endpoint | `/healthz` | Return defined health status |

If an API request is converted into HTML, clients may fail with JSON parse errors or content-type errors. If an asset is converted into HTML, browsers may refuse to execute the script or stylesheet. Therefore, API routes and static assets require dedicated locations before defining the SPA fallback.

## 3. try_files and the Fallback Mechanism

### 3.1. Basic Syntax

The `try_files` directive checks paths sequentially:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

Nginx does the following in order:

1. Checks for a file matching `$uri` inside the document root.
2. Checks for a directory matching `$uri/`.
3. If neither matches, performs an internal redirect to `/index.html`.

The internal redirect occurs inside Nginx; the browser keeps the open URL, such as `/projects/42`. Nginx serves the HTML shell content at that URL so the SPA router reads the original pathname.

For applications using only files and not needing URLs matching real directories, the shorter form can be used:

~~~nginx
location / {
    try_files $uri /index.html;
}
~~~

The form with `$uri/` fits when the application has real directories that should be served via index files. Choose based on your build layout and URL conventions.

### 3.2. The Final Parameter of try_files

The last parameter can be a URI for internal redirect or an error status code. Example:

~~~nginx
location ^~ /assets/ {
    try_files $uri =404;
}
~~~

If the file does not exist, Nginx immediately returns 404. Meanwhile:

~~~nginx
location / {
    try_files $uri $uri/ /index.html;
}
~~~

hands requests matching neither a file nor directory to the SPA shell. These two behaviors solve two different URL categories.

### 3.3. Do Not Use a Global Fallback for Every 404 Error

An error-prone configuration is:

~~~nginx
# Do not apply globally across all site requests:
error_page 404 /index.html;
~~~

This can convert 404s from APIs, images, downloads, or other endpoints into HTML. Moreover, an `error_page` rule can affect many locations outside the intended SPA route scope.

Prefer placing the fallback inside the exact location serving client routes. Put APIs and assets in separate locations, using `try_files ... =404` for static resources.

## 4. Complete Nginx Configuration for an SPA

Suppose the build is deployed at `/srv/www/portal/current` with the structure:

~~~text
/srv/www/portal/current/
├── index.html
├── favicon.ico
├── robots.txt
└── assets/
    ├── app.8f31a2.js
    ├── app.12bc09.css
    └── logo.7aa201.svg
~~~

Sample configuration:

~~~nginx
upstream portal_api {
    server 10.50.0.21:8080;
    server 10.50.0.22:8080;
}

server {
    listen 80;
    server_name portal.example.test;

    root /srv/www/portal/current;
    index index.html;

    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }

    location ^~ /api/ {
        proxy_pass http://portal_api;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location = /index.html {
        try_files $uri =404;
        add_header Cache-Control "no-cache" always;
        add_header X-Content-Type-Options "nosniff" always;
    }

    location ^~ /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=31536000, immutable";
        add_header X-Content-Type-Options "nosniff" always;
    }

    location = /favicon.ico {
        try_files $uri =404;
    }

    location = /robots.txt {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

This is an HTTP example illustrating routing. For HTTPS deployments, configure appropriate listeners/certificates for the domain. Replace hostnames, backend IPs, and document root with your environment's values.

### 4.1. Why Does the API Location Use ^~?

`location ^~ /api/` selects this prefix and prevents Nginx from evaluating regex locations afterward. This ensures API requests are not hijacked away from the backend by a file-extension regex or another rule.

`proxy_pass http://portal_api;` has no URI after the hostname, so it preserves the request URI according to `proxy_pass` rules without URI. If written as:

~~~nginx
location ^~ /api/ {
    proxy_pass http://portal_api/;
}
~~~

Nginx replaces the `/api/` prefix with `/` when forwarding upstream. For example, `/api/projects/42` becomes `/projects/42`. Choose the form matching the routes the backend actually exposes.

The prefix `/api/` does not match the exact URL `/api` lacking a trailing slash. If clients may call both forms, declare an exact location as well, such as `location = /api { return 308 /api/; }`, or proxy `/api` directly according to the backend contract. Skipping this case lets `/api` fall through to the SPA fallback.

### 4.2. Why Does the Assets Location Use ^~?

With `location ^~ /assets/`, every request under the assets prefix is handled in this location without competing regex locations taking over. `try_files $uri =404;` guarantees missing build files do not fall through to the SPA fallback.

Use one-year caching and `immutable` only when filenames include content hashes or versions that never mutate across builds. If filenames are fixed like `/assets/app.js`, browsers can retain stale contents too long; in that case, use shorter cache lifetimes or omit `immutable`.

### 4.3. The index.html Location and Caching

`index.html` typically references specific bundle filenames for a given build. When a new release is deployed, HTML must be revalidated so browsers pick up the new asset list. `Cache-Control: no-cache` allows storing a copy while requiring revalidation before reuse; if you want to avoid storing HTML at all, consider `no-store` per policy.

`add_header` in locations follows specific inheritance rules: when a location declares `add_header`, parent `add_header` directives are not automatically inherited cumulatively. When adding security/cache headers at the `server` context, inspect locations that declare their own `add_header` to ensure headers are not dropped.

## 5. Returning Proper 404s for Missing Assets

### 5.1. Errors Caused by an Overly Broad Fallback

Suppose the HTML references:

~~~html
<script src="/assets/app.8f31a2.js"></script>
<link rel="stylesheet" href="/assets/app.12bc09.css">
~~~

If the JS file was deleted during deployment while Nginx applies the SPA fallback to every request, the request:

~~~http
GET /assets/app.8f31a2.js HTTP/1.1
~~~

may receive:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
~~~

The actual body is `index.html`, not JavaScript. The browser may report an error such as "expected a JavaScript module script but the server responded with a MIME type of text/html", fail to load modules, or throw chunk errors.

The danger is that HTTP 200 fools simple uptime checks into thinking the file loaded successfully. Logs and monitoring must distinguish asset URLs, status codes, and content types.

### 5.2. Using try_files to Preserve Correct Semantics

~~~nginx
location ^~ /assets/ {
    try_files $uri =404;
}
~~~

Desired outcomes:

- Asset exists: Nginx returns the file with the appropriate MIME type.
- Asset does not exist: Nginx returns HTTP 404.
- No internal redirect to `/index.html`.
- Browsers and monitoring immediately detect missing build files.

If the build places some resources at root, declare exact locations for them or a regex limiting known extensions:

~~~nginx
location ~* \.(?:js|mjs|css|map|png|jpe?g|gif|svg|ico|webp|avif|woff2?|ttf|eot)$ {
    try_files $uri =404;
}
~~~

Use this regex only when all listed extensions are genuinely static resources for the site. Regex locations are evaluated after standard prefix locations, except prefixes with `^~`; inspect matching order if your configuration has multiple regexes. Keeping assets inside `/assets/` remains the easiest pattern to control.

### 5.3. Never Let APIs Receive HTML Fallback

For example, an API call to a non-existent route:

~~~http
GET /api/orders/unknown HTTP/1.1
Accept: application/json
~~~

The request must reach the backend and receive an API response, such as a JSON 404. If the API falls through to `index.html`, the client receives HTML while attempting to parse JSON, causing confusing frontend errors.

Declare `location ^~ /api/` before considering SPA fallbacks and ensure the backend follows a consistent API error contract. Never use a server-wide `error_page 404 /index.html` to fix SPA refreshes.

## 6. MIME Types and Browser Protection Headers

### 6.1. MIME Types Must Match File Types

Nginx uses MIME type tables to map extensions to `Content-Type`. Typically the main configuration includes:

~~~nginx
http {
    include       mime.types;
    default_type  application/octet-stream;

    # Other servers and upstreams...
}
~~~

Verify that responses for `.js`, `.css`, `.svg`, and `.woff2` carry appropriate MIME types. If a file exists yet returns `application/octet-stream` or the wrong type, inspect `mime.types`, actual file extensions, and `types` blocks in relevant contexts.

Do not "fix" asset errors by forcing all responses to `text/html` or JavaScript. MIME types must describe actual content.

### 6.2. X-Content-Type-Options nosniff

The header:

~~~nginx
add_header X-Content-Type-Options "nosniff" always;
~~~

instructs browsers not to MIME-sniff certain content types when MIME mismatches occur. This surfaces configuration mistakes clearly and reduces MIME-sniffing risks. This header does not turn HTML into JavaScript; if the server returns the wrong content, fix the routing and files.

### 6.3. Do Not Use default_type to Mask Fallback Bugs

If an asset is missing and Nginx returns `index.html`, changing `default_type` does not address the root cause. The body is still HTML. Fix the location and `try_files` so missing static files return 404; only then verify the MIME types of files that actually exist.

## 7. Caching HTML and Versioned Assets

### 7.1. HTML Shell and Hashed Assets Have Different Lifecycles

An SPA build typically produces:

- `index.html`: fixed name, changes on each new release.
- Content-hashed JS/CSS: filename changes whenever content changes.
- Images/fonts: may be hashed or fixed-name depending on the build.

| Resource | Appropriate Cache Policy |
|---|---|
| `index.html` | `no-cache` or short revalidation policy |
| Content-hashed JS/CSS | `public, max-age=31536000, immutable` |
| Fixed files like favicon | Short/medium cache depending on change frequency |
| API responses | Per the API's own cache policy |
| Missing asset 404 | Do not cache long-term; check deployment/CDN first |

`immutable` is only valid when the same URL always represents identical content. Never use one year for unhashed filenames.

### 7.2. Cache Example for Hashed Assets

~~~nginx
location ^~ /assets/ {
    try_files $uri =404;
    add_header Cache-Control "public, max-age=31536000, immutable";
}
~~~

### 7.3. Cache Example for index

~~~nginx
location = /index.html {
    try_files $uri =404;
    add_header Cache-Control "no-cache" always;
}
~~~

Do not confuse `no-cache` with `no-store`: `no-cache` lets browsers store the response but requires revalidation before reuse; `no-store` forbids storing the response. Choose according to content and security policies.

### 7.4. Avoid Deployments Where HTML Points to Deleted Assets

A common scenario:

1. Browser loads `index.html` from build A.
2. Deployment of build B replaces the directory and deletes build A's assets.
3. An old browser tab or CDN still holds build A's HTML.
4. Browser requests `/assets/app-A.hash.js`, which has already been deleted.
5. If Nginx falls back to build B's index, the browser gets HTML with the wrong MIME; if it returns 404, the error is detected cleanly.

To minimize version-transition failures, retain previously released assets for a grace period, deploy immutable release directories, and switch the `current` symlink atomically. CDN caches must be purged/revalidated per policy. The application can also display an update/reload prompt when old chunks fail to load.

## 8. Nginx Location Matching Order

Nginx selects locations by rules, not simply "top-to-bottom":

1. Exact match `location = /path` wins immediately.
2. Nginx finds the longest prefix location.
3. If the longest prefix has `^~`, regex locations are not evaluated.
4. Without `^~`, Nginx evaluates regex locations in declaration order; the first match wins.
5. If no regex matches, the longest prefix is used.

Example:

~~~nginx
location = /index.html {
    add_header Cache-Control "no-cache" always;
}

location ^~ /api/ {
    proxy_pass http://portal_api;
}

location ^~ /assets/ {
    try_files $uri =404;
}

location / {
    try_files $uri $uri/ /index.html;
}
~~~

For `/api/missing`, prefix `/api/` handles the request. For `/assets/missing.js`, prefix `/assets/` returns 404. For `/projects/42`, `location /` performs the fallback. For `/index.html`, the exact location applies the dedicated cache policy.

If you add regex locations for file extensions, verify they do not capture routes the application needs to handle. Run `nginx -T` to inspect the full configuration after includes, not just a single snippet.

## 9. Limiting Fallback to an Application Namespace

If the same domain serves an SPA, static docs, downloads, and APIs, falling back on all of `/` may be too broad. Consider mounting the SPA under a dedicated prefix:

~~~nginx
location ^~ /app/api/ {
    proxy_pass http://portal_api/;
}

location ^~ /app/assets/ {
    try_files $uri =404;
}

location = /app/index.html {
    try_files $uri =404;
    add_header Cache-Control "no-cache" always;
}

location /app/ {
    try_files $uri $uri/ /app/index.html;
}
~~~

This example assumes the build is actually deployed under `/app/` and root/paths are organized accordingly. If the build emits absolute asset URLs like `/assets/...`, configure the bundler's base path so URLs match the deployment prefix. Do not copy this snippet verbatim if the app is built for root `/`.

Another option is using a separate subdomain for the SPA, such as `portal.example.test`, with the API on `api.example.test`. Separating hosts clarifies routing and cache policies, though CORS, cookie domains, and authentication must be configured accordingly.

### 9.1. When Is Root-Wide Fallback Appropriate?

Fallback at `location /` is usually appropriate when the domain serves only one SPA, APIs have a dedicated prefix, assets are grouped in a dedicated directory, and root static files are explicitly declared. If the same host also serves documentation sites, file downloads, or multiple applications, restrict the namespace so 404s from those services are not turned into the SPA shell.

### 9.2. Non-Existent Routes in an SPA

Nginx does not know the JavaScript router's list of routes. Therefore, a URL absent from the client router still receives HTTP 200 and `index.html`; the router then renders a "Not Found" view. This is normal behavior for purely client-side SPAs.

If SEO, crawlers, or monitoring require real HTTP 404s for unknown routes, consider server-side rendering (SSR), prerendering, or a route-aware routing layer. Valid routes cannot be inferred solely from the existence of `index.html`.

## 10. Common Misconfigurations

| Configuration / Issue | Consequence | Fix |
|---|---|---|
| Server-wide SPA fallback via `error_page 404` | Missing APIs/assets receive HTML | Scope fallback inside the SPA location |
| No fallback for history routes | Refreshing valid routes returns 404 | Use `try_files` falling back to `index.html` |
| Assets inside the fallback location | Missing JS/CSS receives HTML 200 | Isolate `/assets/`, use `try_files $uri =404` |
| API has no dedicated location | API routes can receive HTML shell | Route `/api/` to backend |
| HTML cached too long | Browsers hold old manifest/build | Revalidate `index.html` |
| `immutable` on fixed filenames | Browsers hold stale assets after deploy | Use only for content-hashed URLs |
| Wrong `root` or deploy path | Many files appear missing | Check document root and read permissions |
| Wrong MIME type | Browsers reject modules/scripts or stylesheets | Check `mime.types` and response headers |
| Overly broad regex | Some SPA routes treated as files | Restrict extensions or use assets prefix |
| Deploy deletes old assets immediately | Open tabs fail to load chunks | Retain old assets per retention policy |

### 10.1. root and alias Are Not the Same

`root` appends the URI to the document root. For example, with `root /srv/www/portal/current;`, `/assets/app.js` looks for `/srv/www/portal/current/assets/app.js`.

`alias` replaces the location prefix with the specified path. Example:

~~~nginx
location /assets/ {
    alias /srv/www/shared-assets/;
}
~~~

When using `alias`, carefully check trailing slashes on both the prefix and alias path, because `alias` replaces the URI prefix with the physical path. The static file handler still returns 404 if the aliased file does not exist. If combining `try_files` with `alias`, test physical paths in a real environment rather than copying syntax verbatim from a `root` location. For simple SPAs, keeping one unified document root is usually easier to manage.

## 11. Testing with curl and Browser Tools

### 11.1. Test an SPA Route

~~~bash
curl -i https://portal.example.test/projects/42
~~~

Expected: HTTP 200, `Content-Type: text/html`, and body is the SPA shell. The address bar URL remains `/projects/42`; Nginx does not redirect the browser to `/index.html`.

### 11.2. Test an Existing Asset

~~~bash
curl -i https://portal.example.test/assets/app.8f31a2.js
~~~

Expected: HTTP 200 and an appropriate JavaScript MIME type. The body must be JS content, not HTML.

### 11.3. Test a Missing Asset

~~~bash
curl -i https://portal.example.test/assets/does-not-exist.js
~~~

Expected: HTTP 404. The body must not be `index.html`. This is the most important test to catch overly broad fallbacks.

### 11.4. Test an API Route

~~~bash
curl -i https://portal.example.test/api/orders/not-found
~~~

Expected: request reaches the API backend and returns a response conforming to the backend contract, such as JSON 404. If the response is the HTML shell, check location matching and `proxy_pass`.

### 11.5. Test Cache Headers

~~~bash
curl -I https://portal.example.test/index.html
curl -I https://portal.example.test/assets/app.8f31a2.js
~~~

Expected: HTML has `Cache-Control: no-cache`; hashed asset has a long `max-age` and `immutable`. Use exact filenames present in the build.

### 11.6. Validate Nginx Configuration

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` validates syntax and required file references. `nginx -T` prints the loaded configuration after includes so you can inspect actual locations, regex order, and inherited directives. After tests pass, reload using your environment's service manager, e.g.:

~~~bash
sudo systemctl reload nginx
~~~

If Nginx runs in a container, use the container/process reload mechanism instead of `systemctl`.

### 11.7. Inspecting in Developer Tools

In the browser's Network tab:

- Open a deep route directly and refresh.
- Verify the document request returns the HTML shell.
- Verify JS/CSS have appropriate status codes and MIME types.
- Request a fake asset URL to confirm 404.
- Verify API responses return proper JSON/status codes.
- Disable cache in DevTools and retry to rule out stale cached copies.
- Check the Console for MIME errors, failed chunks, or router initialization JS errors.

Do not test only the home page `/`; deep routes and missing assets expose the vast majority of SPA fallback bugs.

## 12. Practice Exercises and Self-Check

1. Why might opening `/projects/42` directly return 404 even though navigating to it from the home page works?
2. Explain the difference between hash routing and history routing from the perspective of requests sent to Nginx.
3. Write an SPA location using `try_files` to fall back to `/index.html`.
4. A route `/settings/profile` is not a real file. Describe the steps Nginx takes to handle this request.
5. Why can placing `try_files $uri $uri/ /index.html` in `location /` cause problems when a JS file is missing?
6. Write a `/assets/` location so existing files are served and missing files return 404.
7. Write an `/api/` location proxying to a backend and explain the difference between `proxy_pass http://backend;` and `proxy_pass http://backend/;`.
8. A request `/api/orders/42` returns `index.html`. Which parts of the location configuration should be checked?
9. Explain why HTTP 200 with `Content-Type: text/html` for a `.js` URL is a routing bug, not a JavaScript source bug.
10. Why should `index.html` have `Cache-Control: no-cache` while content-hashed assets can be cached for one year?
11. When should `immutable` not be used?
12. Explain the role of `^~` in the `/api/` and `/assets/` locations.
13. A regex location matches all `.json` files. What could happen to an SPA route ending in `.json`?
14. Why can server-level `error_page 404 /index.html` mask API and asset errors?
15. Nginx returns 404 for a JS file that exists in the build. How do you check `root`, `alias`, read permissions, and deploy path?
16. The browser reports MIME type `text/html` when loading a JavaScript module. How do you use `curl` to find the cause?
17. A tab was opened during build A, but deployment has switched to build B. Why keep old assets for a grace period?
18. Design a test matrix covering a valid route, non-existent route, existing asset, missing asset, successful API call, API 404, favicon, and `index.html` caching.
19. If an SPA is mounted under `/app/`, how must bundler base path, asset URLs, and Nginx locations be aligned?
20. Why should health endpoints have their own location instead of using the SPA fallback?
21. Use `nginx -T` to identify which location handles `/assets/missing.js`; explain the relevant matching rules.
22. Configure one SPA domain and one API subdomain. Which CORS/cookie issues must be checked?
23. A CDN serves an old `index.html` after deployment. How should cache keys, revalidation, and purging be checked?
24. Write `curl` commands to test an SPA route, existing asset, missing asset, API 404, and cache headers.
25. Explain how to configure Nginx so valid client routes receive the HTML shell while non-existent static resources always return 404.

When completing the lab, record the **request URL**, **selected location**, **file on disk**, **HTTP status**, **Content-Type**, **Cache-Control**, and **actual body received**. These details reveal whether a request was handled as an SPA route, API, or static asset, and catch cases where Nginx mistakenly returns HTML for a missing resource.
