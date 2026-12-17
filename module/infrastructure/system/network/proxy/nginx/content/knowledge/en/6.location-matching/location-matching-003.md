# Prefix Locations and ^~ Prefix Locations in Nginx

In Nginx, `server_name` decides which virtual host handles a hostname, while `location` decides **how a request URI is handled** inside the selected virtual host. Some configurations look completely reasonable yet behave unexpectedly: a request for `/assets/app.js` enters `location ~* \.js$` instead of `location /assets/`, or `location ^~ /api/` fails to prevent a regex from "capturing" a URI located deeper under `/api/v2/`.

The root cause is usually misunderstanding **regular prefix locations** and **prefix locations with `^~`**. Both forms match the beginning of a URI, yet they interact with regexes very differently.

This lesson belongs to the **Location** chapter of the `NETWORK_PROXY_NGINX` module. Within the scope of practicing Nginx as a web server and reverse proxy, it connects location selection with static content, `proxy_pass` to upstreams, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging. We focus on **HTTP Nginx location matching rules**; the `stream` module for TCP/UDP proxying has a different structure.

After learning, you will be able to:

- Distinguish `location /path/` from `location ^~ /path/` based on the **location selection algorithm**, not merely syntax.
- Predict the outcome when prefix, `^~` prefix, exact, and regex locations can all match a URI.
- Explain why the **longest prefix** still matters even when a shorter `^~` prefix exists.
- Check the impact of trailing `/`, query strings, URI normalization, and internal redirects.
- Write, test, and troubleshoot configurations for static file serving, reverse proxying, caching, and path-based access control.

## 1. Placing the Four Location Forms in the Same Picture

An Nginx configuration commonly includes the following forms:

```nginx
server {
    listen 8080;
    server_name nginx-lab.example;

    location = /health {
        return 200 "exact\n";
    }

    location ^~ /assets/ {
        return 200 "prefix ^~\n";
    }

    location /api/ {
        return 200 "prefix thường\n";
    }

    location ~* \.(css|js)$ {
        return 200 "regex không phân biệt hoa/thường\n";
    }
}
```

| Syntax | Matching Style | Meaning | Interaction with Regex |
| --- | --- | --- | --- |
| `location = /health` | **Exact**: matches entire URI | Matches only the `/health` path after Nginx normalizes the URI for location selection | Stops immediately on match; does not check regexes |
| `location /api/` | **Regular prefix**: URI begins with `/api/` | Can match `/api/users`, `/api/v1/orders` | Even when longest prefix, Nginx can still select a matching regex |
| `location ^~ /assets/` | **Prefix with `^~`**: still a prefix match | Can match `/assets/a.css`, `/assets/img/logo.svg` | If it is the **longest prefix**, Nginx skips the regex check at the corresponding selection level |
| `location ~ \.php$` | **Case-sensitive regex** | Matches URIs satisfying the PCRE expression | First matching regex wins if the regex evaluation step runs |
| `location ~* \.(css\|js)$` | **Case-insensitive regex** | Matches URIs ending in .css/.js regardless of case | Same as regular regex, but case-insensitive |

The `^~` symbol is **a prefix modifier**, not a regular expression operator. Do not confuse it with the `^` start-of-string anchor in regex or the `~` symbol that begins a regex location.

To analyze accurately, always assume the request has entered **a specific `server` block**. Two `location` blocks in two different virtual hosts do not compete directly with each other. `server_name`/`listen` are evaluated in an earlier step.

## 2. The Location Selection Algorithm at the Basic Level

For locations declared directly inside the same `server` block without nesting, Nginx's selection is usually described by these steps:

1. Check `location = ...`. If an exact location matches the full URI, **select it immediately** and stop searching.
2. Find all **prefix** locations that can match the URI, including regular prefixes and `^~` prefixes. **Remember the longest prefix**.
3. If the longest prefix is marked with `^~`, **select that prefix** without continuing to test regexes at the same level.
4. If the longest prefix is a regular prefix (or there is no matching prefix), evaluate regex locations in **declaration order**, selecting the **first matching regex** if one matches.
5. If no regex matches, fall back to the **remembered longest prefix**. If no configured location matches, Nginx applies the default handling of the active server/module; in practice, `location /` is commonly declared as an explicit fallback.

```mermaid
flowchart TD
    A["Normalized URI in selected server"] --> B{"Exact location = match?"}
    B -->|Yes| X["Select exact, stop"]
    B -->|No| C["Find longest prefix<br/>(regular or ^~)"]
    C --> D{"Does longest prefix have ^~?"}
    D -->|Yes| P["Select ^~ prefix; skip regex"]
    D -->|No| E{"First matching regex?"}
    E -->|Yes| R["Select regex"]
    E -->|No| F["Select longest prefix<br/>if any"]
```

You can remember the order in one line:

**Exact → longest prefix → if longest prefix has `^~`, select immediately; otherwise, first matching regex → fall back to longest prefix.**

The decisive point is **"the longest prefix"**, not "the mere presence of any matching `^~` prefix disables regexes for the whole branch." When multiple prefixes match, Nginx must choose the longest prefix before examining the `^~` property.

> The main examples in this lesson place locations directly under `server` to clarify the algorithm. Nginx also supports **nested locations**, and regex selection across nested levels can follow more complex rules. Do not infer a global order for all nesting levels solely from this simple table; test specifically when designing nested configurations.

## 3. Regular Prefix: Matches the Start of the URI, Not Necessarily the Final Winner

Simple syntax:

```nginx
location /images/ {
    # Serve or handle all URIs starting with /images/
}
```

This prefix matches:

- `/images/logo.png`;
- `/images/2026/banner.jpg`;
- `/images/`;
- `/images/a.css?rev=7`, because the query part does not participate in location matching.

It does not match:

- `/image/logo.png` (different prefix name);
- `/images` (missing trailing `/`);
- `/images-old/logo.png` (does not start with the exact string `/images/`).

### 3.1. A Longer Prefix Beats a Shorter Prefix Unless Overridden by Regex

```nginx
server {
    listen 8080;

    location / {
        return 200 "root\n";
    }

    location /app/ {
        return 200 "app\n";
    }

    location /app/admin/ {
        return 200 "admin\n";
    }
}
```

With no regexes, therefore:

| URI | Matching Prefixes | Result |
| --- | --- | --- |
| `/` | `/` | `root` |
| `/app/users` | `/`, `/app/` | `app` |
| `/app/admin/list` | `/`, `/app/`, `/app/admin/` | `admin` |
| `/application` | `/` | `root` |

Nginx does not pick the prefix declared first. It selects the **longest matching prefix**; the order in which regular prefixes are written does not change the outcome in this example.

### 3.2. Regex Can Beat the Longest Regular Prefix

Add:

```nginx
location /app/ {
    return 200 "app prefix\n";
}

location ~* \.(css|js)$ {
    return 200 "static extension regex\n";
}
```

For `/app/main.js`, Nginx remembers `/app/` as the longest prefix, and then still checks regexes. The regex `~* \.(css|js)$` matches, so the **regex is selected**, even though `/app/` matched earlier.

For `/app/profile`, the regex does not match, so Nginx falls back to `/app/`. This is the core behavior of a **regular prefix**: it is a **remembered candidate**, not necessarily the final location.

## 4. Prefix with `^~`: Skips Regex When It Is the Longest

Syntax:

```nginx
location ^~ /assets/ {
    return 200 "assets prefix ^~\n";
}
```

It still matches the start of the URI just like `location /assets/`. The `^~` modifier changes the **next step of the algorithm**: if `/assets/` is the longest matching prefix, Nginx **does not test competing regexes at the same level**, even if a regex was declared before that location in the file.

Example:

```nginx
server {
    listen 8080;

    location ^~ /assets/ {
        return 200 "assets ^~\n";
    }

    location ~* \.(css|js)$ {
        return 200 "regex extension\n";
    }

    location / {
        return 200 "fallback\n";
    }
}
```

| URI | Longest Prefix | Is Regex Tested? | Final Location |
| --- | --- | --- | --- |
| `/assets/app.js` | `^~ /assets/` | No | `^~ /assets/` |
| `/assets/theme.CSS` | `^~ /assets/` | No | `^~ /assets/` |
| `/assets/logo.png` | `^~ /assets/` | No | `^~ /assets/` |
| `/files/app.js` | `/` | Yes | `~* \.(css\|js)$` |
| `/files/readme.txt` | `/` | Yes, no match | `/` |

Here, `^~` is useful when you want every request in an area to be handled consistently by a prefix location, such as a directory containing **controlled static assets**. However, it is **not a security directive** and does not block requests by itself; it only alters location selection.

### 4.1. Crucial Pitfall: A `^~` Prefix Matches, But Is Not the Longest Prefix

Look at three locations:

```nginx
server {
    listen 8080;

    location ^~ /api/ {
        return 200 "api ^~\n";
    }

    location /api/v2/ {
        return 200 "api v2 prefix thuong\n";
    }

    location ~* \.json$ {
        return 200 "regex json\n";
    }
}
```

With the request `/api/v2/users.json`:

- `^~ /api/` matches, because the URI starts with `/api/`.
- `/api/v2/` **also matches and is longer**, so **this is the longest prefix**.
- The longest prefix **does not have `^~`**, so Nginx proceeds to check regexes.
- `~* \.json$` matches, therefore the **regex is selected**.

With `/api/v1/users.json`:

- `/api/v2/` does not match;
- `^~ /api/` is the longest prefix;
- Regexes are skipped, so **`^~ /api/`** is selected.

This is a frequent reasoning error: **`^~` does not "lock" the entire URI tree beneath it if a longer prefix exists at the same selection level**.

If `/api/v2/` also needs to avoid regexes, design that location explicitly:

```nginx
location ^~ /api/ {
    # Handle remaining API branches
}

location ^~ /api/v2/ {
    # Handle API v2 branch specifically and also skip regex
}
```

Using `^~` on both is only necessary if you genuinely want the longer branch **not** to be affected by regexes. Do not automatically add `^~` to every location without understanding the needs for file handling, caching, access permissions, and rewrites.

### 4.2. Exact Still Beats `^~`

```nginx
location = /assets/health {
    return 200 "exact health\n";
}

location ^~ /assets/ {
    return 200 "assets ^~\n";
}
```

`/assets/health` matches both forms, yet **exact wins**. `^~` does not mean "higher priority than `=`."

## 5. Complete Lab: Determining Locations for Ten URIs

This is a test configuration **requiring no backend or static files**, because each location directly returns a descriptive string. Place the blocks below inside a `server` under the `http` context of a test Nginx instance and make sure no other server contends for the address/port; port 8080 is used to avoid needing port 80 privileges.

```nginx
server {
    listen 8080;
    server_name location-lab.example;

    location = /assets/ping {
        add_header X-Selected-Location "exact-assets-ping" always;
        return 200 "exact-assets-ping\n";
    }

    location ^~ /assets/ {
        add_header X-Selected-Location "caret-assets" always;
        return 200 "caret-assets\n";
    }

    location /assets/private/ {
        add_header X-Selected-Location "plain-private" always;
        return 200 "plain-private\n";
    }

    location /public/ {
        add_header X-Selected-Location "plain-public" always;
        return 200 "plain-public\n";
    }

    location ~* \.(css|js)$ {
        add_header X-Selected-Location "regex-static-ext" always;
        return 200 "regex-static-ext\n";
    }

    location / {
        add_header X-Selected-Location "root-fallback" always;
        return 200 "root-fallback\n";
    }
}
```

Since every location returns text, you can read the `X-Selected-Location` header to know for certain which location handled the request. Adding `add_header` in these locations is strictly for the lab; in production systems, pay attention to the **group inheritance rules** of `add_header` when declaring response security headers at the `server` or `http` level.

Predictions:

| Request URI | Longest Prefix | Regex Step | Result |
| --- | --- | --- | --- |
| `/assets/ping` | Not checked after exact | Skipped | `exact-assets-ping` |
| `/assets/app.js` | `^~ /assets/` | Not checked | `caret-assets` |
| `/assets/theme.CSS?ver=2` | `^~ /assets/` | Not checked | `caret-assets` |
| `/assets/logo.svg` | `^~ /assets/` | Not checked | `caret-assets` |
| `/assets/private/file.txt` | `/assets/private/` (longer plain) | Yes, no match | `plain-private` |
| `/assets/private/file.js` | `/assets/private/` (longer plain) | Yes, match | `regex-static-ext` |
| `/public/app.js` | `/public/` | Yes, match | `regex-static-ext` |
| `/public/readme.txt` | `/public/` | Yes, no match | `plain-public` |
| `/other/app.css` | `/` | Yes, match | `regex-static-ext` |
| `/assets2/app.js` | `/` (does not match `/assets/`) | Yes, match | `regex-static-ext` |

Notably, three requests deserve attention:

- `/assets/app.js` picks `^~ /assets/` even though the `.js` regex could match too.
- `/assets/private/file.js` picks the **regex**, because `/assets/private/` is a longer prefix without `^~`.
- `/assets/ping` picks **exact**, even though it also starts with `/assets/`.

Having these three cases together in one configuration tests whether you understand the **decision order** rather than merely memorizing "`^~` is stronger than regex."

### 5.1. Test Directly with curl

Assuming the lab Nginx has loaded the configuration and is listening on `127.0.0.1:8080`:

```bash
# Check configuration, then reload using the method suited to the lab environment
sudo nginx -t
sudo nginx -s reload

# Exact
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/ping

# ^~ longest prefix
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/app.js

# Regular prefix longer than ^~, regex wins
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/private/file.js

# Regular prefix longer than ^~, regex does not match
curl -i -H 'Host: location-lab.example' \
  http://127.0.0.1:8080/assets/private/file.txt

# Regular prefix, with regex match
curl -i -H 'Host: location-lab.example' \
  'http://127.0.0.1:8080/public/app.js?rev=7'
```

In the response, observe `X-Selected-Location` and the body. The same configuration can produce different results from predictions if the actual request hits a different Nginx instance, another vhost, or has its URI/Host modified by a proxy layer in front; verify the right `listen` and `server_name` first.

## 6. Boundary Cases of Prefix Matching

### 6.1. `/api` and `/api/` Are Two Different Prefixes

Look at:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

`/api/users` begins with `/api/` so it matches; `/api` **does not** begin with `/api/` so it does not match this prefix. With a prefix location ending with `/` and using certain forwarding directives like `proxy_pass`, Nginx also has a **301 redirect** behavior from the corresponding path **without a trailing `/`** to the version with `/`. For example, a request to `/api` can receive a `301` to `/api/`, unless a dedicated exact location handles `/api`. Therefore, do not conclude that every `/api` request will automatically be handled by `location /`.

If you need an explicit rule, declare an exact match:

```nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Code `308` preserves the method according to modern HTTP redirect semantics, useful when you do not want `POST` changed to `GET` by the client; however, clients must support it appropriately and you still must weigh the impact of redirects on active APIs.

Similarly, `location /api` **can** match `/apiculture` or `/api-v2` as well, because it matches leading character strings and **does not check path segment boundaries**. If you only want the `/api/` namespace, use a prefix with a trailing `/` and add an exact location where needed.

### 6.2. Query Strings Do Not Determine Location

For:

```text
GET /assets/app.js?version=3&theme=dark HTTP/1.1
```

Nginx selects the location based on the **URI path portion**, here `/assets/app.js`, not on `?version=3&theme=dark`. The following two requests are evaluated with the same location path:

```text
/assets/app.js?version=1
/assets/app.js?version=99
```

Query strings can still affect cache keys, upstream requests, the application, or other directives, yet they **do not change prefix/regex location matching by URI path**.

### 6.3. The URI Used for Matching Is Normalized

When searching for a location, Nginx operates on the **normalized URI**: decoding certain percent-encodings, resolving `.` and `..` path segments, and by default merging consecutive `/` slashes when `merge_slashes on` is active.

Example:

```text
/assets//app.js
/assets/./app.js
/assets/css/../app.js
```

In the default configuration, these forms can all lead to the same URI used for location selection: `/assets/app.js`. Consequently, do not infer location merely by searching raw strings in the request line.

Two variables commonly used when debugging:

| Variable | Content | Note |
| --- | --- | --- |
| `$request_uri` | Original request URI as received by Nginx, usually including query string | Used to compare data sent by the client; retains query part |
| `$uri` / `$document_uri` | Current normalized URI, which may change due to rewrite/internal redirect | Close to the path being used in processing phases, excluding query string |

If operating with `merge_slashes off` or complex rewrites, inspect separately. Turning off `merge_slashes` can affect security/routing and should not be done merely to "fix" a poorly understood location.

### 6.4. Case Sensitivity and File Extensions

`location /assets/` is a literal prefix match according to Nginx's URI handling; on common Linux platforms, `/Assets/app.js` **differs** from `/assets/app.js`. Meanwhile `location ~* \.js$` uses a **case-insensitive** regex, so it can match both `.js` and `.JS`. With `location ~ \.js$`, the regex is case-sensitive by default.

Do not rely on the operating system or filesystem ignoring case in Linux production deployments. To ensure reliable paths, use consistent casing in URLs and test directly on the actual platform running Nginx.

## 7. Distinguishing Location Matching from root, alias, and proxy_pass

Selecting a location **is only the first step**. Directives inside that location decide where the resource is returned from.

### 7.1. `^~` Does Not Automatically Build File Paths

```nginx
server {
    listen 8080;
    server_name static.example.test;

    location ^~ /assets/ {
        root /srv/www;
        try_files $uri =404;
    }
}
```

The request `/assets/app.css` is looked up at:

```text
/srv/www/assets/app.css
```

Because `root` appends the URI to the root directory. If you want to store assets at `/srv/static-files/app.css`, use `alias` with the appropriate mapping:

```nginx
location ^~ /assets/ {
    alias /srv/static-files/;
}
```

Then `/assets/app.css` maps to `/srv/static-files/app.css`. Pay attention to trailing `/` on both the prefix location and the alias path to avoid misconcatenating paths. In both cases, **`^~` only governs location selection**, does not replace the `root`/`alias` mechanism, and does not grant filesystem permissions.

### 7.2. `^~` Does Not Determine the URI Sent to Upstream

API example:

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

With the request `/api/users` and no rewrite, the backend normally receives the URI `/api/users` because `proxy_pass` here **has no URI part**.

Conversely:

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Here `proxy_pass` has the URI part `/`, so Nginx replaces the matched location prefix with the declared URI; the backend normally receives `/users`. The `/` after the upstream address is a critical difference.

Both configurations have the **same location matching algorithm**; the URI sent to the backend depends on `proxy_pass` syntax and any related rewrites, **not** on whether `^~` is present.

### 7.3. Static and API Deployment Example

Suppose Nginx serves a static frontend and proxies `/api/` requests to a backend pool. The example sits in the `http` context; paths and upstreams are lab values that must be prepared before running:

```nginx
upstream app_pool {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
    keepalive 16;
}

server {
    listen 8080;
    server_name nginx-lab.example;

    root /srv/nginx-lab/public;

    # These assets are generated by a trusted build process.
    location ^~ /assets/ {
        try_files $uri =404;
        add_header Cache-Control "public, max-age=3600";
    }

    # API is routed to backend; keeps /api/ in the upstream URI.
    location ^~ /api/ {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Example regex handler for PHP files outside the two ^~ areas.
    location ~ \.php$ {
        return 403;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Routing behavior:

| URI | Expected Location | Action |
| --- | --- | --- |
| `/assets/app.css` | `^~ /assets/` | Reads static file via `root` |
| `/api/users` | `^~ /api/` | Proxies to `app_pool` |
| `/api/report.php` | `^~ /api/` | Proxies to backend API; PHP regex is not checked |
| `/index.html` | `/` | Reads static file |
| `/other/report.php` | `~ \.php$` | Returns 403 |

Very important security analysis: in the example, `/assets/report.php` also belongs to `^~ /assets/`, so the `~ \.php$` regex **has no chance to block it**. This is only acceptable if the `/assets/` tree genuinely contains only vetted public build files. If the directory contains source code, configs, user uploads, or private data, `^~` can expose file contents via static serving. Keep non-public data **outside the document root** and apply control rules directly inside the active processing path.

Likewise, security or caching headers declared at `server` may need to be redeclared in a location if that location has its own `add_header`, due to `add_header`'s special inheritance rules. Choosing the right location and returning the right headers are **two separate checks**.

## 8. Impact on Access Control, Uploads, WebSocket, gRPC, and Caching

### 8.1. `^~` Can Disable a Regex Rule You Thought Protected the Entire Site

Consider:

```nginx
server {
    listen 8080;
    root /srv/www/public;

    # Intended to forbid reading files whose names start with a dot.
    location ~ /\. {
        return 403;
    }

    location ^~ /uploads/ {
        try_files $uri =404;
    }
}
```

With `/uploads/.env`, `^~ /uploads/` is the longest prefix and **skips the `~ /\.` regex**. If this file actually sits under the document root and the worker can read it, it risks being returned to the client. The configuration above **does not adequately protect** the uploads directory.

Safe design direction: store uploaded files in an appropriate repository, separate public and private data, block sensitive files **inside the exact location serving the content**, and test requests to paths containing dots, suspicious extensions, encoded paths, and nested paths. Avoid relying on a general protective regex when `^~` prefixes could shadow it.

### 8.2. A Security Regex Can Beat a Regular Prefix

If you use a regular prefix:

```nginx
location /uploads/ {
    root /srv/www;
}

location ~ \.php$ {
    return 403;
}
```

A request for `/uploads/shell.php` has the prefix `/uploads/`, yet the `\.php$` regex can win. Changing the prefix to `^~ /uploads/` alters this behavior. In design decisions, evaluate the **purpose of the regex** before changing modifiers: a regex may be an application handler or a file protection rule.

### 8.3. ACME Challenge Area and Dotfile-Blocking Regex

Some sites use the `/.well-known/acme-challenge/` path to prove domain ownership to ACME. Example:

```nginx
location ^~ /.well-known/acme-challenge/ {
    root /srv/acme-webroot;
    try_files $uri =404;
}

location ~ /\. {
    return 403;
}
```

Here, `^~` allows requests to the **specific ACME branch** to be served without being caught by the dotfile-blocking regex. With the `root` configuration above, `/.well-known/acme-challenge/TOKEN` looks up `/srv/acme-webroot/.well-known/acme-challenge/TOKEN`. This directory should only hold publicly allowed challenge tokens; any out-of-scope paths must remain subject to appropriate protection policies.

### 8.4. API, WebSocket, gRPC, and Rate Limiting

For an API gateway:

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location ^~ /ws/ {
    proxy_pass http://127.0.0.1:9001;
    # Appropriate Upgrade and Connection configuration must be added for HTTP/1.1 WebSocket.
}

location ^~ /grpc/ {
    # Illustrates rule placement only; grpc_pass config
    # requires an appropriate gRPC backend and service URI.
    grpc_pass grpc://127.0.0.1:50051;
}
```

In these locations, `^~` helps ensure requests under the longest prefix follow the designated handler instead of being caught earlier by a generic regex. However, each protocol still requires its corresponding configuration:

- Traditional WebSocket needs proper upgrade headers, HTTP version, and timeouts.
- gRPC typically uses HTTP/2 and `grpc_pass`; gRPC route paths are usually `/package.Service/Method`. If the `/grpc/` prefix does not match the URI sent by the client, the location will not be selected.
- `limit_req`, `limit_conn`, authentication, ACLs, caching, or logging must be applied in the **location actually selected** or properly inherited according to the specific directive.
- If a longer sub-prefix or an internal redirect routes the request to another location, the final policy may differ from expectations.

Do not convert prefixes to `^~` en masse under the rationale of "speed optimization" without knowing what existing regexes do. The clearest effect of `^~` is **changing the processing path**, impacting correctness and safety.

## 9. Internal Redirect: Location Can Be Selected Again

After Nginx selects an initial location, mechanisms such as `rewrite ... last`, `try_files` with a URI fallback, or `error_page` can trigger an **internal redirect**, causing Nginx to re-run location selection with the new URI.

Example:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location ^~ /app/ {
        try_files $uri /index.html;
    }

    location = /index.html {
        add_header X-Final-Location "index-exact" always;
    }
}
```

Suppose `/srv/site/public/app/missing-page` does not exist, while `/srv/site/public/index.html` exists:

1. Client sends `/app/missing-page`; the longest prefix is `^~ /app/`.
2. `try_files` tests the file by `$uri` and does not find it.
3. The `/index.html` fallback triggers an internal redirect to the new URI.
4. Nginx **selects the location again**, and this time exact `= /index.html` is used.

Therefore, the statement "`^~` guarantees the request stays in one location from start to finish" is **false**. It only governs skipping the regex round **during the location selection pass where that `^~` prefix wins**. You must inspect rewrite steps and internal redirects to understand the final handler, headers, access policy, and cache.

Similarly:

```nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location ^~ /new/ {
    return 200 "new location\n";
}
```

With `rewrite ... last`, the URI can be rewritten and Nginx searches for a location again. By contrast, `rewrite ... break` has different semantics: it stops rewrite processing in the current context and normally continues processing inside that location rather than forcing a new location lookup. Use the right flag for your routing goal.

## 10. How to Observe Which Location Is Actually Selected

### 10.1. Using a Dedicated Response Header in a Lab Environment

The simplest method is like the lab in section 5: in each location, set a different `X-Selected-Location` value and use `curl -i`. This is a visual check from the **final response**, useful when no backend is needed.

However, if the response undergoes an internal redirect to another location, the header in the initial location may **no longer appear**. This itself is a helpful clue for finding the cause of rerouting.

### 10.2. Using Logs to Distinguish Original URI and Final URI

Example in the `http` context:

```nginx
log_format loc_trace
    'host="$host" request_uri="$request_uri" current_uri="$uri" '
    'status=$status upstream="$upstream_addr" rt=$request_time';

access_log /var/log/nginx/location-trace.log loc_trace;
```

`$request_uri` usually preserves the URI sent by the client; `$uri` shows the URI being processed after normalization/rewrite/internal redirect steps. If the two values differ in the log, investigate the URI processing steps instead of checking only the initial prefix table.

Nginx does not have a built-in general-purpose access-log variable called **"final selected location"** to print automatically in all cases. When observation is needed, you can:

- Set different test headers or marker variables across locations in the lab.
- Cross-check `$request_uri`, `$uri`, `$status`, and `$upstream_addr`.
- Inspect error logs or debug logs when supported by the build and configuration; avoid enabling debug logs in production unless necessary.
- Read `nginx -T` to see the effective loaded configuration, including `include` files.

### 10.3. Test Cases Must Include Negative Cases

If you only test `/assets/a.js`, you might miss a bug with `/assets/private/a.js` caused by a longer sub-prefix. A smoke test suite should include:

| Test Group | Sample URI | Question to Answer |
| --- | --- | --- |
| Exact vs. `^~` | `/assets/ping` | Does exact win? |
| `^~` vs. regex | `/assets/app.js` | Is the regex skipped? |
| Sub-prefix longer than parent `^~` | `/assets/private/app.js` | Is the regex evaluated again? |
| Longer sub-prefix, regex does not match | `/assets/private/readme.txt` | Does the longest regular prefix win? |
| Regular prefix vs. regex | `/public/app.css` | Does the regex win? |
| Query string | `/assets/app.js?v=2` | Does the query change the location? |
| Missing trailing slash | `/api` vs. `/api/` | Is there a different redirect/route? |
| Special URI forms | `/assets//app.js` | What effect does URI normalization have? |
| Sensitive content | `/assets/.env`, `/uploads/test.php` | Is the protection policy shadowed by `^~`? |
| Internal redirect | `/app/unknown` → `/index.html` | What is the final location? |

## 11. Common Configuration Mistakes and How to Handle Them

| Symptom | Possible Explanation | Diagnostic Direction |
| --- | --- | --- |
| `location /assets/` is declared yet `/assets/app.js` hits `.js` regex | Regular prefix does not prevent regex | Use `^~` if skipping regex is desired and safety policies have been checked |
| `^~ /api/` exists yet `/api/v2/a.json` hits `.json` regex | `/api/v2/` is a **longer** regular prefix, so regex is still tested | Inspect all matching prefixes; configure the longer branch purposefully |
| Request `/api` does not enter `/api/` | Not the same prefix string; with forwarding prefix ending in slash there may be an auto redirect | Add exact `= /api` or test/check 301 and actual handler |
| `/assets-old/a.js` unexpectedly enters `/assets` location | Prefix without trailing slash matches similar names | Change prefix to `/assets/` if a namespace boundary is needed |
| Blocking dotfiles via regex yet `/uploads/.env` is still returned | `^~ /uploads/` wins and shadows protective regex | Build policy directly inside the upload area, separate data from document root |
| Regex still executes despite `^~` being set | Longer prefix, different server, or internal redirect | Read `nginx -T`, verify Host/port, final location marker, and URI rewrite |
| Adding `^~` causes PHP/API endpoints to stop working | Previously active regex handler was skipped | Determine location intent, consider routing to backend via prefix and keeping deny rules |
| Request with `?download=1` still enters the same location | Query string is not used for location selection | Use application logic or appropriate directives if branching by query is required |
| URL matches location but returns 404 | Wrong `root`/`alias`, missing file, wrong upstream URI, or try_files fallback | Check path mapping, `proxy_pass`, error log, and internal redirect |
| URL matches location but returns 502/504 | Backend proxy failure, timeout, or network issue | Check upstream and error log; do not assume `^~` caused it |
| Security header disappears at new location | `add_header` in locations has specific inheritance rules | Check all response headers and configuration levels |
| `nginx -t` reports duplicate location | Duplicate/conflicting declarations in the same server in an unsupported way | Read included files, merge or split locations purposefully |

In a system with multiple reverse proxies in front, the backend may observe a URI after rewrites or `proxy_pass` prefix replacement, not necessarily the path sent by the client. Troubleshooting requires separating **location selection** and **URI transformation** into two distinct steps.

## 12. Self-Check Questions and Answers

**Question 1.** Given `location /api/` and `location ~ \.json$`, a client calls `/api/users.json`. Assuming no other exact or prefix location, which location is selected?

**Answer:** Regex `~ \.json$`. `/api/` is a regular prefix, so regexes are still tested and can win.

**Question 2.** Change `location /api/` to `location ^~ /api/`. The client still calls `/api/users.json`. Result?

**Answer:** If `^~ /api/` is the longest prefix, Nginx skips regexes and selects `^~ /api/`.

**Question 3.** Given `location ^~ /api/`, `location /api/v2/`, and `location ~ \.json$`, where does `/api/v2/users.json` go?

**Answer:** Regex. The prefix `/api/v2/` is longer than `^~ /api/`, but is a regular prefix, so Nginx still checks regexes and selects the matching regex.

**Question 4.** Given `location = /assets/app.js` and `location ^~ /assets/`, where does `/assets/app.js` go?

**Answer:** Exact `= /assets/app.js` always wins because it matches the entire URI.

**Question 5.** Does `location ^~ /static/` match `/static` or `/static-old/a.css`?

**Answer:** No. Neither string starts with the exact prefix `/static/`. If `/static` needs handling, add an appropriate exact location.

**Question 6.** Do `location ^~ /uploads/` and `location ~ /\.` prevent clients from downloading `/uploads/.env`?

**Answer:** Not guaranteed. `^~ /uploads/` can win, skip the dotfile-blocking regex, and serve the file if the handler can read it. Control data and access rights inside the right handler.

**Question 7.** A request `/app/missing` begins handling in `location ^~ /app/`, then `try_files` falls back to `/index.html`. Is a header from `/app/` guaranteed to appear in the final response?

**Answer:** No. The fallback can create an internal redirect and Nginx selects another location for `/index.html`. Check the final handler and corresponding header rules.

**Question 8.** Why can `proxy_pass http://backend;` and `proxy_pass http://backend/;` produce different upstream URIs even when both locations are `^~ /api/`?

**Answer:** The URI part of `proxy_pass` determines whether Nginx replaces the location prefix or preserves the original URI in standard cases. `^~` only affects location selection, not upstream URI replacement rules.

**Question 9.** Two locations `location /a/` and `location ^~ /a/b/` both match `/a/b/c.js`, plus a `.js` regex exists. Which location wins?

**Answer:** `^~ /a/b/` is the longest prefix, so the regex is skipped.

**Question 10.** Two locations `location ^~ /a/` and `location /a/b/` both match `/a/b/c.js`, plus a `.js` regex exists. Which location wins?

**Answer:** `/a/b/` is longer but is a regular prefix, so Nginx evaluates the regex; the `.js` regex wins if it matches.

## 13. Applying This When Designing Real Nginx Configurations

Before adding `^~`, answer four questions in exact order:

1. **Which URIs will match the prefix?** Consider trailing `/`, queries, normalization, and deeper branches.
2. **Is there any longer prefix?** Only the longest prefix decides whether regexes are skipped.
3. **What are the regexes doing?** Regexes may handle extensions, rewrites, sensitive file blocking, or backend routing; skipping them can alter processing paths and security policies.
4. **After selecting the location, where does the request go?** Check `root`/`alias`, `proxy_pass`, `try_files`, rewrites/internal redirects, headers, caching, and access permissions.

Use `location /path/` when you want to match a namespace while still allowing matching regexes to be chosen. Use `location ^~ /path/` when you intentionally want to keep all URIs belonging to **that longest prefix** in the same handler, after checking its impact on regexes and potentially served data. For explicit exact endpoints like health checks, `location = /health` is usually the most predictable.

A reliable location configuration should be verified with a **URI → expected location table**, real test requests, and logs after reloading. The rule "**longest prefix first, then inspect `^~`**" is key to avoiding confusion in Nginx reverse proxies, static serving, and multi-backend routing.

## Reference Documentation

- [Nginx — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx — Beginner’s guide: Serving static content and proxying](https://nginx.org/en/docs/beginners_guide.html)
- [Nginx — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — ngx_http_rewrite_module: rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
