# Routing Errors Caused by Overlapping Locations or Overly Broad Regexes

In Nginx, two `location` blocks can match the same URI, yet only one block is chosen for handling on each location lookup pass. If an administrator misunderstands priority, a request for `/api/users.json` can enter a `.json` file handler, `/uploads/.env` can slip past a dotfile-blocking regex, or `/admin-guide` can accidentally be forwarded to an admin backend. Worse yet, routing bugs do not always produce 404: a request can **return 200 from the wrong backend or resource**, making them harder to catch than syntax errors.

This lesson belongs to the **Location** chapter of the `NETWORK_PROXY_NGINX` module. The module's goal is practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, while extending to caching, WebSocket, gRPC, access control, rate limiting, logging, and pre-backend diagnostics. In this lesson, every example serves one core question: **Why does a request enter the wrong location, how do you accurately predict the outcome, and how do you fix the config without opening unintended access paths?**

After learning, you will be able to:

- Identify the selected location when exact, prefixes, `^~`, and multiple regexes all match one URI.
- Spot regexes missing `^`/`$` anchors, unescaped dots, unsuitable `~*` flags, and misordered regexes.
- Distinguish **location selection** errors from **file mapping**, **upstream URI**, and **internal redirect** errors.
- Explain security risks when an unexpectedly chosen location drops blocking, authentication, or rate-limiting rules.
- Build test-case matrices, and use `nginx -T`, `nginx -t`, `curl`, response markers, and logs to verify actual handling.

## 1. First, Remember the Location Selection Algorithm Accurately

Nginx chooses a `server` block based on listening address/port and hostname info, and then selects a `location` within that server context. To focus on overlap bugs, the examples below assume locations are declared **directly inside the same `server`**. When using nested locations, per-level regex evaluation adds details, requiring analysis of the real structure.

For this simple layout, the selection rules are:

1. If a `location = /path` matches the normalized URI **exactly**, Nginx selects it immediately.
2. Otherwise, Nginx finds and remembers the **longest prefix** among regular prefixes and `^~` prefixes.
3. If the **longest prefix** has `^~`, Nginx selects it without checking competing regexes at that level.
4. If the longest prefix lacks `^~`, Nginx tests `location ~ ...` and `location ~* ...` **in declaration order**, choosing the first matching regex.
5. If no regex matches, Nginx uses the **remembered longest prefix** if one exists.

```mermaid
flowchart TD
    A["Request reaches selected virtual host"] --> B["Normalize URI path"]
    B --> C{"Exact location = match?"}
    C -->|Yes| D["Select exact"]
    C -->|No| E["Find longest prefix"]
    E --> F{"Does longest prefix have ^~?"}
    F -->|Yes| G["Select ^~ prefix"]
    F -->|No| H{"First matching regex?"}
    H -->|Yes| I["Select regex"]
    H -->|No| J["Select longest prefix"]
```

| Location Form | Example | Selection Mechanism | Typical Misconception |
| --- | --- | --- | --- |
| Exact | `location = /health` | Matches whole URI, stops search | Thinking query string `?x=1` stops exact from matching |
| Regular prefix | `location /api/` | Remembered if longest match, yet can be replaced by regex | Assuming prefixes always take priority over regexes |
| `^~` prefix | `location ^~ /api/` | Skips regexes **when it is itself the longest prefix** | Assuming a shorter `^~` locks all child URIs |
| Case-sensitive regex | `location ~ \.json$` | Tested in order if regex step runs | Assuming a more specific regex automatically beats an earlier regex |
| Case-insensitive regex | `location ~* \.(css\|js)$` | Same as `~`, but case-insensitive | Using `~*` too broadly, matching unintended URIs |

**Nginx does not choose locations strictly top-to-bottom across all blocks.** Declaration order matters primarily **among regexes that can match together**. Exact and prefix locations follow different rules.

During diagnostics, ask two separate questions: **"Which location was selected?"** and **"What did that location do next?"** The right location can still return 404 due to wrong `root`; the wrong location can still return 200 if another backend accepts the request.

## 2. Mistake 1: Prefix Missing a Path Boundary

### 2.1. `/api` Also Matches `/apiculture`

A prefix normally matches **leading characters of the URI**; it does not understand directory-name boundaries on its own.

```nginx
server {
    listen 8080;

    location /api {
        proxy_pass http://127.0.0.1:9000;
    }

    location / {
        root /srv/web/public;
    }
}
```

Prefix `/api` can match all of:

- `/api`;
- `/api/users`;
- `/api-v2/users`;
- `/apiculture/index.html`.

This causes a bug if the original intent was sending only the `/api/` namespace to the backend. A public page `/apiculture/index.html` can be misrouted into the API.

**Fix:** define an explicit boundary and handle the root path separately:

```nginx
location = /api {
    return 308 /api/;
}

location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location / {
    root /srv/web/public;
}
```

Using `^~` in the example keeps generic regexes from encroaching on the API. If avoiding regexes is not required, `location /api/` can also work. Deciding whether to use `^~` should be based on active regexes, not merely to fix a trailing `/`.

**Note:** with `location /api/` ending in `/` and using `proxy_pass` or corresponding upstream handlers, Nginx can automatically send **301** from `/api` to `/api/` if no controlling exact location exists. Exact `= /api` lets operators control redirect rules intentionally. When redirecting an API with POST/PUT, assess method, body, and client behavior; do not change live user-facing routes recklessly.

### 2.2. Overly Broad Prefix on Admin Paths

```nginx
location /admin {
    proxy_pass http://127.0.0.1:9100;
}
```

This location can match `/admin`, `/admin/users`, **and `/admin-guide`**. If the admin backend and public web have different authentication policies, this routing bug can carry real-world consequences.

A tighter organization:

```nginx
location = /admin {
    return 308 /admin/;
}

location ^~ /admin/ {
    # Add appropriate authentication/authorization mechanisms.
    proxy_pass http://127.0.0.1:9100;
}
```

Trailing `/` characters and exact locations are part of the **URL contract**, not cosmetic details. Decide clearly which URLs belong to the admin namespace before placing proxies.

## 3. Mistake 2: Regular Prefix "Hijacked" by an Extension Regex

Suppose you have an API handler and a regex serving `.json`/`.js` files:

```nginx
server {
    listen 8080;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location ~* \.(json|js)$ {
        root /srv/web/public;
    }
}
```

Request `/api/users.json` matches prefix `/api/`. However, because it is a **regular prefix**, Nginx keeps testing regexes. `~* \.(json|js)$` matches, so **the regex is selected**; Nginx attempts to read `/srv/web/public/api/users.json` instead of calling the API backend.

Users may see **404**, or if a file of that name happens to exist, receive unintended data. The static-asset regex becomes an alternate route shadowing the API.

### Fix When the Entire API Namespace Must Go to Upstream

```nginx
location ^~ /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.(json|js)$ {
    root /srv/web/public;
}
```

Now, if `^~ /api/` is the longest prefix, regexes will not be evaluated for `/api/users.json`.

**Yet a trap remains:** if a longer `location /api/v2/` without `^~` is added later, `/api/v2/users.json` can enter the regex again. Always analyze **every prefix that can match**, not just a single `^~` on a parent.

### Case with a Longer Child Prefix

```nginx
location ^~ /api/ {
    return 200 "api ^~\n";
}

location /api/v2/ {
    return 200 "api v2 prefix\n";
}

location ~* \.json$ {
    return 200 "regex json\n";
}
```

| URI | Longest Prefix | Is Regex Checked? | Result |
| --- | --- | --- | --- |
| `/api/users.json` | `^~ /api/` | No | `api ^~` |
| `/api/v2/users` | `/api/v2/` | Yes, no match | `api v2 prefix` |
| `/api/v2/users.json` | `/api/v2/` | Yes, matches | `regex json` |

If `/api/v2/` must also skip regexes, use `location ^~ /api/v2/` in the corresponding design. Also inspect **nested locations** if your real config uses them, because per-level search rules apply.

## 4. Mistake 3: Regex Without Proper Boundaries and Anchors

A regex can match **a segment anywhere inside the URI** if position is not constrained. Characters like `.`, `*`, `+`, `?`, or `|` carry regex syntax meaning, unlike literal path strings.

### 4.1. Missing `^`: Capturing Paths with "admin" in the Middle

```nginx
# Too broad: 'admin' appears anywhere in the URI.
location ~* admin {
    proxy_pass http://127.0.0.1:9100;
}
```

This regex can match `/admin/users`, yet also matches `/public/admin-guide.html`, `/docs/admin-intro`, and even `/foo/notadmin`. If regexes run and it matches ahead of others, it can misroute requests to the admin backend.

To accept only the namespace:

```nginx
location ~* ^/admin(?:/|$) {
    proxy_pass http://127.0.0.1:9100;
}
```

Meaning:

- `^` forces matching from the start of the URI.
- `/admin` is the desired path name.
- `(?:/|$)` requires either `/` or end-of-URI immediately after `admin`, excluding `/admin-guide`.

Still, if the rule describes a fixed namespace, an **exact + `/admin/` prefix** config is normally easier to control than a regex. Beyond routing, admin endpoints still need authentication, authorization, and proper safeguards.

### 4.2. Missing `$`: `\.php` Also Matches `.php.jpg`

```nginx
# Example unintended broad regex:
location ~ \.php {
    proxy_pass http://127.0.0.1:9000;
}
```

Pattern `\.php` looks for ".php" at any position; thus `/uploads/photo.php.jpg` can match too. If the intent is only paths ending with `.php`, at minimum use:

```nginx
location ~ \.php$ {
    # Handler for genuine .php files, if architecture requires.
}
```

**`$` fixes only part of the issue.** `/uploads/shell.php` still ends with `.php`. Never make arbitrary uploaded files executable; the safe solution is separating upload storage from execution zones, blocking disallowed paths, and executing code only at explicitly designated endpoints.

### 4.3. Unescaped Dot: `.` Matches Any Single Character

```nginx
# Wrong if you want a literal dot before "json":
location ~ .json$ {
    return 200 "matched\n";
}
```

In regex, `.` means **any single character** (per engine rules), so that pattern can match `/reportXjson` rather than only `/report.json`.

```nginx
# Require a literal dot:
location ~ \.json$ {
    return 200 "json\n";
}
```

When using `location ~*`, matching is normally **case-insensitive**; `.JS` or `.Json` files can also be caught. Use `~` when case sensitivity is required by application policy.

### 4.4. Overextending with `.*`

For example, `location ~* ^/api.*` matches unintended branches such as `/api-v2` and `/apiculture`. For namespaces, use a prefix with a trailing slash (`/api/`) or a bounded regex `^/api(?:/|$)`.

The broader a regex is, the harder it becomes to predict when new sites or locations are added to the same server. Specify the **allowed URL set** first and then pick the pattern, rather than starting with `.*` and trying to exclude exceptions incrementally.

## 5. Mistake 4: Regex Order Lets a Generic Handler Beat a Specialized Handler

Nginx evaluates regexes **in declaration order**, choosing the **first matching** regex if the regex step runs. Length or "specificity" of a regex **does not automatically give it priority**.

```nginx
server {
    listen 8080;

    location ~* \.(json|js|css)$ {
        return 200 "generic extension\n";
    }

    location ~ ^/api/reports/[^/]+\.json$ {
        return 200 "report api\n";
    }

    location / {
        return 200 "fallback\n";
    }
}
```

With `GET /api/reports/daily.json`:

- Longest prefix is `/`, without `^~`.
- Generic regex `\.(json|js|css)$` appears **first** and matches.
- Nginx selects the generic regex and **does not continue** to the report regex below.

Swapping the order of the two regexes can fix one case:

```nginx
# Specific regex first
location ~ ^/api/reports/[^/]+\.json$ {
    return 200 "report api\n";
}

# Broad regex later
location ~* \.(json|js|css)$ {
    return 200 "generic extension\n";
}
```

However, for APIs with diverse formats and paths, rather than relying on increasingly fragile regex ordering, choose stable prefixes:

```nginx
location ^~ /api/reports/ {
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.(json|js|css)$ {
    root /srv/web/public;
}
```

Which approach to take depends on your URL contract. If a longer child prefix exists, you must still check `^~` rules as in section 3.

**Note on included files:** regexes can reside across multiple `conf.d/*.conf` or `include` files. The effective order is the order Nginx loads configuration contents, not necessarily alphabetical guesses from a file manager. Use `nginx -T` to view the merged configuration in load order and avoid relying on unmanaged file ordering.

## 6. Mistake 5: Using `^~` Also Shadows Access-Control Regexes

`^~` can fix regexes mis-capturing APIs, yet if used carelessly, it can also **skip regexes blocking sensitive content**.

### 6.1. Dotfiles in Static or Upload Areas

```nginx
server {
    listen 8080;
    root /srv/www/public;

    # Author wants to block files/paths containing segments starting with a dot.
    location ~ /\. {
        return 403;
    }

    # Author wants all uploads spared from extension regex interference.
    location ^~ /uploads/ {
        try_files $uri =404;
    }
}
```

When requesting `/uploads/.env`:

1. Prefix `^~ /uploads/` matches and is the longest prefix.
2. Nginx skips the regex step, including `location ~ /\.`.
3. `try_files` attempts to read the file under the document root. If it exists and is readable, it can be returned to the client.

This is a **file-exposure risk**, not just a routing bug. Do not treat a site-wide protective regex as your sole barrier if `^~` prefixes exist.

Safer design practices:

- Place secrets, `.env`, source code, and backup files **outside the document root**.
- Separate **private uploads** from public serving areas; when download is needed, serve files through an app checking permissions or a controlled internal mechanism.
- If `^~ /uploads/` must serve public files, put only **vetted/sanitized files** in that tree and apply blocking rules directly inside the active handler.
- Test names like `.env`, `.git/config`, `backup.sql`, `photo.php`, and URL variants per policy.

Example blocking an entire private area directly at the prefix:

```nginx
location ^~ /private-uploads/ {
    return 403;
}
```

This is an illustrative snippet only; if authorized downloads are needed, design an appropriate application flow. Adding another `location ~ ...` lower down **does not** fix the issue on its own when `^~` already blocked regex checks.

### 6.2. Even a Valid Exception Requires Scope Control

When ACME HTTP-01 uses `/.well-known/acme-challenge/`, a narrow prefix prevents dotfile regexes from intercepting it:

```nginx
location ^~ /.well-known/acme-challenge/ {
    root /srv/acme-webroot;
    try_files $uri =404;
}

location ~ /\. {
    return 403;
}
```

In the example, `/.well-known/acme-challenge/TOKEN` looks up `/srv/acme-webroot/.well-known/acme-challenge/TOKEN`. Only public challenge tokens should be placed in that area. The goal is a **narrow exception**, not exposing all of `/.well-known/` as an arbitrary public directory.

### 6.3. Rate Limiting and Authentication Also Bind to the Selected Location

Suppose you have:

```nginx
# Structure illustration only; limit_req_zone must be defined in http {}.
location /api/ {
    limit_req zone=api_rate burst=10 nodelay;
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.json$ {
    root /srv/web/public;
}
```

If `/api/users.json` enters the `\.json$` regex, the `limit_req` setting placed **only in `location /api/`** does not apply as intended. Similarly, another location holding `auth_basic`, `allow`/`deny`, or custom logging can be bypassed when the wrong handler is chosen.

Do not rely on a single path-based access-control layer for truly sensitive data; the application/backend must continue enforcing proper authentication and authorization. When updating location rules, re-check controls on the **final handler** and related inheritance rules.

## 7. Mistake 6: Selecting the Right Location, Yet `proxy_pass` Rewrites the URI Wrongly

A configuration that looks like "misrouting" may actually be **the right location, yet the upstream receives a different path** due to `proxy_pass` syntax.

### 7.1. Trailing Slash Changes Prefix Replacement

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

With `/api/users` and no rewrites, the upstream normally receives `/api/users` because `proxy_pass` here **has no URI component**.

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

With the same request `/api/users`, in a regular prefix location, `/api/` is replaced by the `/` URI component of `proxy_pass`, so the upstream normally receives `/users`.

| Configuration | Client URI | Typical Upstream URI |
| --- | --- | --- |
| `location /api/` + `proxy_pass http://backend;` | `/api/users` | `/api/users` |
| `location /api/` + `proxy_pass http://backend/;` | `/api/users` | `/users` |
| `location /api/` + `proxy_pass http://backend/v1/;` | `/api/users` | `/v1/users` |

Behavior is also affected by rewrites, variables in `proxy_pass`, and normalized URIs. When receiving 404 from the backend, inspect **the actual URI the backend receives** before altering location matching.

### 7.2. Regex Location Plus `proxy_pass` with a URI Is an Invalid Combination

Inside a regex location, Nginx cannot identify a fixed URI prefix to replace under the `proxy_pass` mechanism. Hence, `proxy_pass` in a regex location normally must **have no URI component**:

```nginx
# Invalid example, shown only to illustrate the error:
# location ~ ^/api/(.*)$ {
#     proxy_pass http://127.0.0.1:9000/;
# }
# Nginx may report: "proxy_pass" cannot have URI part
# in location given by regular expression ...
```

Valid example for regex routing:

```nginx
location ~ ^/api/[a-z0-9-]+$ {
    proxy_pass http://127.0.0.1:9000;
}
```

Although valid, the regex above is usually harder to maintain than prefix `/api/` if all paths in the namespace go to the same backend. When you want to rewrite the URI inside a regex location, design explicit rewrites/variables per documentation rather than assuming Nginx will strip a prefix.

**How to diagnose:** run `nginx -t` to catch invalid directive combinations; use backend echo/URL logs to spot URI discrepancies without confusing them with location selection.

## 8. Mistake 7: Internal Redirects Make Nginx Select a Location Again

Location selection does not necessarily happen only once. `rewrite ... last`, `try_files` with a fallback URI, `error_page`, or other internal redirect mechanisms can change the URI and trigger a new location lookup.

SPA example:

```nginx
server {
    listen 8080;
    root /srv/spa/public;

    location /app/ {
        try_files $uri /index.html;
    }

    location = /index.html {
        add_header X-Handler "index-exact" always;
    }

    location ~* \.js$ {
        add_header X-Handler "javascript-regex" always;
        try_files $uri =404;
    }
}
```

Suppose `/srv/spa/public/app/missing` does not exist while `/srv/spa/public/index.html` exists:

1. `/app/missing` is first handled in `location /app/`.
2. `try_files` finds no file matching `$uri`.
3. Fallback `/index.html` triggers an **internal redirect**.
4. Nginx searches for a location again; exact `= /index.html` becomes the final handler.

If the request is `/app/app.js`, regex `\.js$` can beat prefix `/app/` **before** `try_files` steps in the prefix ever run. Thus an SPA failing to load a JS bundle can stem from either **regex precedence** or **file paths**.

```nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location ^~ /new/ {
    return 200 "new handler\n";
}
```

With `rewrite ... last`, Nginx can re-select a location after the URI changes. `rewrite ... break` has different semantics: it stops the active rewrite cycle and continues in the current context in corresponding cases. Distinguish them before attempting to fix location bugs.

**Consequence:** markers or response headers attached to the initial location may not appear in the final response. When diagnosing, compare `$request_uri` against `$uri` and trace what generated the internal redirect.

## 9. Mistake 8: Mixing Many Regexes into One Server Without a URL Contract

Suppose you want a reverse proxy serving an SPA, an API, and WebSocket:

```nginx
# Error-prone pattern as configuration grows over time:
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}

location /ws/ {
    proxy_pass http://127.0.0.1:9001;
}

location ~* \.(js|css|json)$ {
    root /srv/spa/public;
}

location ~* ^/(api|ws|admin) {
    proxy_pass http://127.0.0.1:9999;
}
```

The locations above compete in several ways:

- `/api/users.json` can enter the extension regex instead of the API.
- `/ws/config.json` can enter the file regex instead of the WebSocket backend.
- Regex `^/(api|ws|admin)` also matches `/apiculture` and `/admin-guide` for lack of URL boundaries.
- If two regexes match, the regex **declared first** wins when the regex pass runs.
- For real WebSocket traffic, picking `/ws/` must also be paired with proper HTTP/1.1 Upgrade or equivalent config, timeouts, and request headers.

### 9.1. Moving from "Catch-All Regexes" to Clear Namespaces

The example below separates API, WebSocket, and static content by namespace. It is an illustrative skeleton—substitute hostnames, upstreams, real files, and security policies when deploying:

```nginx
upstream api_pool {
    server 127.0.0.1:9000;
    server 127.0.0.1:9002;
    keepalive 16;
}

# In http {}, before server:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;
    server_name app.example.test;

    root /srv/spa/public;

    # Route API keeping /api/ prefix.
    location ^~ /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # WebSocket HTTP/1.1 Upgrade.
    location ^~ /ws/ {
        proxy_pass http://127.0.0.1:9001;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }

    # Serve only publicly built assets.
    location ^~ /assets/ {
        try_files $uri =404;
    }

    # Fallback for SPA pages.
    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Key takeaways:

- API and WebSocket paths **have `/` boundaries**, avoiding overly broad regexes.
- `^~` prevents future same-level regexes from hijacking these namespaces, **provided no longer prefix alters the condition**.
- No file-extension regex arbitrarily routes requests to another backend.
- Static content is restricted to the public build tree; secrets, private uploads, and runtime files stay outside the document root.
- Locations need appropriate authentication, ACLs, rate limits, cache policies, and logging along the chosen path.
- If using gRPC, design around real RPC URIs (typically `/package.Service/Method`) and configure `grpc_pass`/HTTP/2 accordingly; an arbitrary `/grpc/` prefix will not match every RPC automatically.

Routing bugs often result from adding locations feature-by-feature without maintaining a **responsibility table for each URL namespace**.

## 10. Lab Reproducing Multiple Overlapping Bugs in One Server

Lab examples use **one virtual host and port 8080**, requiring no backend or static files, because every location returns text. This isolates the location-matching algorithm cleanly.

### 10.1. Lab Configuration

Place the snippet below inside the `http` context of a test Nginx instance, e.g., in a site file `include`d from `nginx.conf`:

```nginx
server {
    listen 8080;
    server_name routing-lab.example;

    location = /api {
        add_header X-Route "exact-api" always;
        return 200 "exact-api\n";
    }

    location ^~ /api/ {
        add_header X-Route "api-caret" always;
        return 200 "api-caret\n";
    }

    location /api/v2/ {
        add_header X-Route "api-v2-plain" always;
        return 200 "api-v2-plain\n";
    }

    location ^~ /assets/ {
        add_header X-Route "assets-caret" always;
        return 200 "assets-caret\n";
    }

    location /assets/raw/ {
        add_header X-Route "assets-raw-plain" always;
        return 200 "assets-raw-plain\n";
    }

    location /admin/ {
        add_header X-Route "admin-plain" always;
        return 200 "admin-plain\n";
    }

    location ~* \.(json|js|css)$ {
        add_header X-Route "regex-extension" always;
        return 200 "regex-extension\n";
    }

    location ~* admin {
        add_header X-Route "regex-admin-wide" always;
        return 200 "regex-admin-wide\n";
    }

    location / {
        add_header X-Route "root" always;
        return 200 "root\n";
    }
}
```

Here, `X-Route` is solely a lab marker. Do not rely on it as an authentication mechanism or assume Nginx always provides a default variable named `$location`. In real configurations, if an internal redirect occurs, markers from the initial handler may disappear from the final response.

### 10.2. URI → Location Prediction Table

| Request URI | Longest Prefix or Exact | Regex Checked? | Expected `X-Route` |
| --- | --- | --- | --- |
| `/api` | Exact `= /api` | No | `exact-api` |
| `/api/users.json` | `^~ /api/` | No | `api-caret` |
| `/api/v2/users` | `/api/v2/` | Yes, no match | `api-v2-plain` |
| `/api/v2/users.json` | `/api/v2/`, longer than `^~ /api/` | Yes, matches extension | `regex-extension` |
| `/assets/app.js` | `^~ /assets/` | No | `assets-caret` |
| `/assets/raw/app.js` | `/assets/raw/`, longer than `^~ /assets/` | Yes, matches extension | `regex-extension` |
| `/assets/raw/readme.txt` | `/assets/raw/` | Yes, no match | `assets-raw-plain` |
| `/admin/users` | `/admin/` | Yes, matches `admin` regex | `regex-admin-wide` |
| `/docs/admin-guide` | `/` | Yes, matches `admin` regex | `regex-admin-wide` |
| `/apiculture/info` | `/` | Yes, no match | `root` |
| `/public/app.JS` | `/` | Yes, matches case-insensitive `~*` | `regex-extension` |
| `/unknown` | `/` | Yes, no match | `root` |

Three notable cases:

1. `/api/v2/users.json` still hits the regex despite `^~ /api/`; prefix `/api/v2/` is **longer** and therefore decides whether regexes run.
2. `/docs/admin-guide` is captured by `~* admin` even though the URL is not under `/admin/`.
3. `/assets/raw/app.js` hits the extension handler because the regular child prefix is longer than `^~ /assets/`.

### 10.3. Testing with curl

Once the configuration is placed in the lab instance, validate and apply using your current management workflow:

```bash
sudo nginx -t
sudo nginx -s reload
```

Reload only when syntax is valid and you have confirmed the right instance. Then:

```bash
# API v1 remains covered by ^~
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/api/users.json

# API v2 has a longer regular prefix; regex can win
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/api/v2/users.json

# Regex containing 'admin' accidentally catches docs URL
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/docs/admin-guide

# ^~ assets overridden by longer child prefix
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/assets/raw/app.js

# Exact /api
curl -i -H 'Host: routing-lab.example' \
  http://127.0.0.1:8080/api
```

Inspect `X-Route` and the response body. If the result differs from the table, inspect `nginx -T` to check for other locations, other included files, or competing server blocks; also verify port, hostname, and upstream proxies in front. A config with multiple regexes or virtual hosts may not match lab assumptions.

### 10.4. Troubleshooting Exercise

Starting from the lab configuration, propose changes so that:

- Every `/api/v2/...` URI enters the API v2 handler, including `.json` extensions.
- Every `/assets/raw/...` URI enters the raw handler, including `.js`.
- URI `/docs/admin-guide` is no longer captured by the admin regex, while `/admin/users` is still handled by an explicit admin handler.

One way to fix it:

```nginx
# Replace regular child prefixes with ^~ prefixes to block regexes:
location ^~ /api/v2/ {
    return 200 "api v2\n";
}

location ^~ /assets/raw/ {
    return 200 "assets raw\n";
}

# For admin, use a namespace instead of the ~* admin regex.
location = /admin {
    return 308 /admin/;
}

location ^~ /admin/ {
    return 200 "admin\n";
}

# Remove the old location ~* admin; keep the extension regex
# if it still serves URLs that genuinely need it.
```

These are **replacements** for the corresponding blocks in the lab, not duplicate location names added to the existing config. When removing the admin regex, ensure any other endpoints previously relying on it are routed appropriately under the new URL contract.

## 11. Diagnosing Routing Bugs in Production Systems

### 11.1. Collect Information Layer by Layer

During diagnosis, follow this order:

1. **Nginx instance, IP:port, and hostname:** identify which server block receives the request (`listen`, `server_name`, SNI if HTTPS).
2. **URI used to select location:** distinguish raw URI from normalized URI, check for rewrites/internal redirects.
3. **Location candidates:** list exact, all matching prefixes (pick longest), and regexes in order. Note which prefix carries `^~`.
4. **Action of winning location:** `root`/`alias`, `try_files`, `proxy_pass`/`grpc_pass`, `return`, access control, caching, rate limits, and headers.
5. **Downstream/upstream outcome:** check status, file path, URI/Host received by backend, and error logs.
6. **Side effects when editing:** neighboring requests, sensitive files, trailing-slash paths, HTTP methods, queries, and WebSocket/gRPC endpoints.

Do not edit a regex before confirming whether the request even entered that regex. An API 404 may come from the backend missing `/api/` because `proxy_pass` has a trailing slash; a 502 may come from a down backend despite choosing the right location.

### 11.2. Commands to Read Configuration

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

- `nginx -t` checks syntax, key config references, and certain directive/context errors before reloading.
- `nginx -T` prints the configuration and included files, showing regex ordering and which server block contains each location.
- `nginx -V` confirms version, built modules, and default config paths. If the machine has multiple binaries/instances, verify which instance receives traffic.

These commands do not prove a URI returns the right response; HTTP testing is required.

### 11.3. Logging to Distinguish Original URI and Processed URI

In `http`, configure a lab diagnostic log:

```nginx
log_format route_trace
    'host="$host" request_uri="$request_uri" uri="$uri" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" rt=$request_time';

access_log /var/log/nginx/route-trace.log route_trace;
```

Meaningful fields:

| Field | Information | Purpose |
| --- | --- | --- |
| `$host` | Effective Host of request | Verify expected virtual host |
| `$request_uri` | Original URI including query string | See what the client actually sent |
| `$uri` | Current normalized URI, changeable by internal redirects | Detect requests that were rewritten or changed location |
| `$status` | Final response status code | Does not identify the selected location by itself |
| `$upstream_addr` | Contacted backend address | Separate local replies from proxied traffic |
| `$upstream_status` | Status from upstream if any | Separate upstream errors from Nginx-generated errors |
| `$request_time` | Request processing duration | Useful when misrouting slows down or switches backends |

Nginx **does not have a standard general-purpose access-log variable `$location`** printing the final location name directly. To verify in a lab, set an `X-Route` marker or observable signal in each handler paired with logs. For reverse proxies, inspect backend logs/echo endpoints to verify the URI and headers **actually received by the backend**.

### 11.4. URI Normalization Can Alter Matching Outcomes

Nginx selects locations using the processed/normalized URI, including decoding certain percent-encodings, resolving `.`/`..`, and by default merging consecutive `/` slashes when `merge_slashes on`.

Thus `/api//v2/users` can be evaluated equivalently to `/api/v2/users` under default settings. Query string `?page=2` does not participate in location matching, though it still affects upstream/cache depending on configuration. Specifically test cases such as:

```text
/api/v2/users.json
/api/v2/users.json?page=2
/api//v2/users.json
/api/./v2/users.json
/api/v1/../v2/users.json
```

Do not use the raw `$request_uri` string as sole proof that a location must match those exact bytes. Also do not disable normalization or alter `merge_slashes` merely to dodge an unexamined routing bug.

### 11.5. Observing Regexes and CPU

Regexes are evaluated after prefixes according to the algorithm. If there are many broad regexes, each request must scan through relevant regexes until a pattern matches or none remain. A complex regex against large inputs can also increase CPU cost, depending on the expression and PCRE behavior.

However, **observing high latency does not prove regexes are the cause**: measure CPU, backend latency, connection count, logging, and request volume. Optimization should begin by **reducing overlap and URL ambiguity**, limiting unnecessary regexes, and benchmarking before/after on representative traffic.

## 12. Typical Error Table and Verification Steps

| Symptom | Possible Cause | Test / Fix Direction |
| --- | --- | --- |
| `/api/users.json` returns a file or 404 instead of backend | Extension regex beat regular `/api/` prefix | Find longest prefix; set `^~` if needed; check marker/upstream |
| `/api/v2/users.json` still hits regex despite `^~ /api/` | `/api/v2/` is longer yet lacks `^~` | Audit all prefixes; configure child branch as intended |
| `/docs/admin-guide` proxied to admin backend | Regex `~* admin` lacks anchor/boundary | Replace with exact + `/admin/` or regex `^/admin(?:/|$)` |
| `/uploads/photo.php.jpg` enters PHP handler | Regex `\.php` missing `$` | Anchor extension properly; block execution in uploads |
| `/uploads/.env` is served | `^~ /uploads/` shadowed dotfile-blocking regex | Move sensitive files outside document root; control in actual handler |
| Exact endpoint works yet neighboring URLs fail | `location =` matches only the whole URI | Add prefix or exact for intended URLs; test trailing slashes |
| Backend receives `/users` instead of `/api/users` | `proxy_pass` has `/` URI component | Check trailing slash and upstream logs |
| `nginx -t` fails on proxy inside regex location | Invalid `proxy_pass` with URI part inside regex location | Remove URI part or use valid prefix/rewrite |
| SPA returns HTML instead of JS or JS returns 404 | Extension regex/`try_files`/fallback picked another handler | Inspect final URI, real handler, root, and file paths |
| `/api` returns 301 instead of entering API backend | Prefix `/api/` with proxy handler ending in slash | Test `curl -i`; define exact `= /api` if needed |
| Some requests bypass rate limiting or auth | Request entered a regex/location lacking that rule | Recompute winning location; enforce policies on final handler and backend |
| JSON-specific regex never runs | Generic regex earlier in file matched first | Reorder or use appropriate namespace prefix |
| HTTPS host is right yet routing fails | May be hitting another virtual host via SNI/Host or listen | Check server_name, port, SNI before inspecting locations |
| Edited file yet outcome did not change | Not reloaded, file not included, testing another instance | `nginx -T`, `nginx -t`, reload right instance and retest |

## 13. Self-Check with Answers

**Question 1.** Given `location /api/` and `location ~* \.json$`, where does `/api/users.json` go?

**Answer:** Regex `\.json$`, because prefix `/api/` is a regular prefix and regexes are tested after remembering the longest prefix.

**Question 2.** Change to `location ^~ /api/`, but add `location /api/v2/`. Can `/api/v2/users.json` still hit the regex?

**Answer:** Yes. `/api/v2/` is longer than `^~ /api/` and is a regular prefix, so regexes are tested. If the regex matches, the regex wins.

**Question 3.** Does regex `~* admin` match `/docs/admin-manual`?

**Answer:** Potentially yes, because it lacks a `^` anchor and `/` or `$` boundaries. If Nginx reaches the regex pass and this pattern is the first matching regex, it is selected.

**Question 4.** Why is `location ~ \.php` riskier than `location ~ \.php$` when routing files?

**Answer:** A pattern without `$` can match `/image.php.jpg` as well. Even a pattern with `$` must restrict where code executes; uploaded `.php` files can still match.

**Question 5.** Both `location ^~ /uploads/` and regex `location ~ /\.` exist. Is `/uploads/.env` guaranteed to be blocked by the regex?

**Answer:** No. If `^~ /uploads/` is the longest prefix, Nginx skips regexes. Protect data and upload handling directly on the active execution route.

**Question 6.** Two regexes both match. If the second one looks "more specific," does it automatically beat the first one?

**Answer:** No. When the regex pass executes, Nginx chooses the **first matching** regex in configuration order.

**Question 7.** `location /api/ { proxy_pass http://backend/; }` receives `GET /api/orders`. What URI does the backend normally see?

**Answer:** `/orders` when the URI replacement rule for ordinary prefix locations applies. To preserve `/api/orders`, consider the no-URI form `proxy_pass http://backend;`, and verify rewrites and actual logs.

**Question 8.** `curl` returns 404 for `/api/users`. Is that enough to conclude a regex hijacked it?

**Answer:** No. The right API location may have been selected while the backend returned 404 due to wrong URI, missing route, or backend error. Inspect the real handler, upstream, and logs.

**Question 9.** Request `/app/missing` enters `location /app/`, then `try_files` transfers internally to `/index.html`. Are all response headers from `/app/` guaranteed to remain?

**Answer:** No. The internal redirect can cause Nginx to select a new location for `/index.html` and apply the final handler's header set per inheritance rules.

**Question 10.** Why is a test-case table with only ordinary valid requests insufficient?

**Answer:** Overlap bugs appear on boundary cases such as `/apiculture`, `/api` without slash, URIs with dots, `.php.jpg`, `.env`, query strings, and child branches longer than `^~`. Test both permitted URLs and URLs that must be rejected or never proxied.

## 14. Method for Designing Low-Overlap Locations

When building a new virtual host, use this sequence:

1. **Map out URLs first:** group endpoints by domain and namespace; pinpoint exact `/api/`, `/assets/`, `/ws/`, `/admin/`, and special paths.
2. **Prefer exact or clear prefixes:** exact for unique endpoints, trailing-`/` prefixes for namespaces. Use regexes only when variable patterns are genuinely needed.
3. **Check every longer prefix:** a parent `^~` does not guarantee regexes are skipped if a longer child prefix is a regular prefix.
4. **Tighten regexes:** use anchors, escaped dots, path boundaries, proper case flags, and order regexes by actual precedence.
5. **Place access controls on active handlers:** do not rely on a protective regex shadowed by `^~`; keep sensitive data outside public directories.
6. **Verify URI after routing:** distinguish `proxy_pass` with/without URI, `root`/`alias`, and internal redirects.
7. **Build test cases before reloading:** for each namespace, test normal URLs, child paths, file extensions, missing slashes, invalid URIs, and similar-looking URLs.
8. **Verify end-to-end:** `nginx -t`, `nginx -T`, `curl`, access/error logs, and backend logs. After changes, compare before/after behavior on neighboring paths that could also be affected.

Do not judge an Nginx config merely because one endpoint works. With overlapping locations, bugs usually hide in **another similar-looking endpoint** or **an unusual request routed somewhere it should never reach**. When you consistently trace exact, longest prefix, `^~`, regex order, and then inspect behavior inside the selected handler, troubleshooting and fixing errors stays systematic even across reverse proxies with multiple backends, caching, and access policies.

## References

- [Nginx — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [Nginx — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — ngx_http_rewrite_module: rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
