# Case-Sensitive and Case-Insensitive Regular Expression Locations

## 1. Why Does Nginx Need Regular Expression Locations?

When Nginx receives an HTTP request, it selects a `server` block based on the listening address/port and host name, and then selects a matching `location` block based on the URI path to decide how to handle it. An application often has varied paths: `/api/users`, `/images/logo.PNG`, `/assets/site.css`, or `/reports/2026.pdf`. Pure prefix matching is sometimes not enough to express these path groups.

**Regular expression (regex) locations** allow matching path structures, such as "every file ending in .css or .js" or "paths `/api/v1/users` where the version consists of digits." Nginx has two key regex syntaxes:

- `location ~ <regex>`: **case-sensitive**.
- `location ~* <regex>`: **case-insensitive**.

For example, `location ~ \.css$` matches `/site.css` but does not match `/site.CSS`. Changing it to `location ~* \.css$` matches both. This is a subtle difference that easily causes bugs when configuring static assets, cache headers, API routing, or access control.

This lesson belongs to the **Location** chapter of the `NETWORK_PROXY_NGINX` module. When practicing Nginx as a web server, reverse proxy, virtual host, `upstream`, load balancer, TLS/HTTPS, caching, and WebSocket/gRPC handling, understanding location matching rules ensures requests reach the right backend or handler.

**Learning Objectives**

After this lesson, you will be able to:

1. Write regex locations with `~` and `~*`, explaining match results for URIs with differing letter case.
2. Use `^`, `$`, `\.`, groups `(...)`, character classes, and quantifiers in common patterns.
3. Determine selection order among `=`, prefix, `^~`, and regex locations.
4. Predict when a regex overrides a regular prefix and why regex declaration order in the file matters.
5. Test using `return` configurations and `curl` before using `root`, `alias`, or `proxy_pass`.
6. Avoid mistakes leading to wrong routes, requests sent to the wrong backend, or unintended access policies.

## 2. Location Syntax and Meaning of Symbols

Inside a `server` block, Nginx typically permits these forms:

```nginx
location = /healthz { ... }           # Exact URI match
location /images/ { ... }             # URI prefix match
location ^~ /private/ { ... }         # Priority prefix when it is the longest prefix
location ~ \.css$ { ... }             # Case-sensitive regex
location ~* \.(css|js)$ { ... }       # Case-insensitive regex
```

The symbols carry specific meanings:

| Syntax | Match Type | Characteristics |
|---|---|---|
| `location = /path` | Exact match | If URI matches exactly, Nginx stops searching for a location |
| `location /path` | Prefix | URI starts with `/path`; Nginx remembers the longest prefix |
| `location ^~ /path/` | Special prefix | If this is the **longest matching prefix**, skips regex checks at that matching level |
| `location ~ <regex>` | Case-sensitive regex | `A` and `a` are distinct |
| `location ~* <regex>` | Case-insensitive regex | `A` and `a` are matched case-insensitively by the regex engine |
| `location @name` | Named location | Used for internal redirection, not selected directly via normal URIs |

Note: `~*` is **a location modifier**, not a multiplication sign or wildcard symbol. `^~` is a modifier for a **prefix**, not a regex starting with `^`. The `^` in `^/api/` is a **start-of-string anchor**, completely different from the `^~` following the `location` keyword.

Nginx regex locations use a regular expression library from the **PCRE/PCRE2** family depending on how Nginx was built. The patterns below use standard PCRE-compatible syntax. Do not assume Nginx regexes behave identically to shell globs, prefix `location`s, or regex syntax in every other programming language.

### Direct Comparison of `~` and `~*`

```nginx
location ~ \.CSS$ {
    return 200 "case-sensitive\n";
}

location ~* \.css$ {
    return 200 "case-insensitive\n";
}
```

If no exact or `^~` prefix blocks the regex step, Nginx evaluates regexes **in declaration order**:

- `/style.CSS` matches both patterns, so the **first regex** (`~ \.CSS$`) wins.
- `/style.css` does not match the first regex due to lowercase, but matches the second (`~*`).
- `/style.CsS` does not match the first regex, but matches the second.
- `/style.CSS.map` does not match because the `$` symbol requires `CSS` or `css` to be at the end of the URI.

Therefore, **the result does not depend solely on the modifier**: when multiple regexes can match, their order determines which location is used.

## 3. Which Part of the Request Does Regex Match Against?

Nginx uses the **normalized URI** to find a location. In principle, normalization can include decoding percent-encoded characters (`%XX`), resolving `.` and `..` path segments, and merging consecutive slashes when `merge_slashes` is enabled.

Suppose the request is:

```http
GET /assets/main.CSS?version=2&debug=1 HTTP/1.1
Host: example.test

```

Regex locations evaluate the URI path portion, which here is `/assets/main.CSS`. The part after `?` is the **query string** and does not participate in normal location selection. Thus:

- `location ~* \.css$` **matches** the request above, even though the original URI has `?version=2&debug=1`.
- `location ~* debug` **does not match** just because the query contains `debug=1`.
- `location ~ \.css$` **does not match** because the actual path ends with `.CSS`.

This differs from explicitly using the `$request_uri` variable in a regex of another directive: `$request_uri` can include the query, whereas normal `location` matching relies on the **normalized URI**.

### The Current URI Can Change

If a directive such as `rewrite` or `try_files` triggers an **internal redirect**, Nginx may search for a location again based on the new URI. In that case, the final location is not necessarily the one that matched first.

Distinguish:

- `$request_uri`: original URI sent by the client, usually preserved for tracing.
- `$uri`: current URI Nginx is processing, which can change after a rewrite/internal redirect.

When debugging routing, inspect both variables in access logs to understand why a request appears to "enter the wrong location."

### Operating System Effects

On Linux, standard string-based prefix matching is case-sensitive. On some operating systems such as macOS/Cygwin, Nginx has specific rules for prefixes on case-insensitive filesystems. However, for **regex locations**, the `~` or `~*` modifier remains the explicit way to specify case sensitivity of the expression.

Do not confuse differences between filenames `Photo.JPG` and `photo.jpg` on disk with differences in Nginx **URI matching**: file serving outcomes also depend on the filesystem and how `root`/`alias` are used.

## 4. Order in Which Nginx Selects a Location

In basic configurations where locations are placed directly at the same level within a `server`, the decision model is as follows:

1. Check **exact-match locations** (`=`). If there is a match, use that location immediately.
2. Search **prefix locations** and remember the **longest** matching prefix.
3. If the longest prefix has the `^~` modifier, use it and **do not scan regexes**.
4. Otherwise, scan **regex locations** in **the order they appear in the configuration**. The first matching regex is selected.
5. If no regex matches, use the remembered longest prefix.

This model covers the examples in this lesson. With nested locations and other location types in newer versions, the search has additional details; when a system is complex, check the exact nested context rather than mechanically applying a global order.

```mermaid
flowchart TD
    A["Receive request and normalized URI"] --> B{"Matches location = ?"}
    B -->|Yes| X["Select exact location"]
    B -->|No| C["Find longest prefix"]
    C --> D{"Does longest prefix have ^~ ?"}
    D -->|Yes| Y["Select ^~ prefix"]
    D -->|No| E["Scan regexes in declaration order"]
    E --> F{"Any regex match?"}
    F -->|Yes| Z["Select first matching regex"]
    F -->|No| G["Use longest prefix"]
```

**Two common misconceptions:**

- "Nginx always chooses the longest prefix, so a regex cannot beat a prefix." False: a regular prefix is **remembered**, and then regexes can still be tried and selected.
- "`~*` always takes precedence over `~` because it matches more broadly." False: there is no separate precedence between these two modifiers; the **first matching regex** in declaration order wins.

### Example of a Prefix Overridden by a Regex

```nginx
location /assets/ {
    return 200 "prefix assets\n";
}

location ~* \.css$ {
    return 200 "regex css\n";
}
```

The request `/assets/site.css` matches prefix `/assets/`, yet also matches the regex. Because the prefix is just a regular prefix, Nginx chooses **regex css**.

If you replace the prefix with:

```nginx
location ^~ /assets/ {
    return 200 "protected prefix assets\n";
}
```

then `/assets/site.css` uses the **`^~` prefix**, not overridden by the CSS regex.

Note the "longest prefix" condition: `^~` is not an absolute choice if a longer prefix also matches, and nested configurations have their own evaluation order. When you want a path never to be accidentally caught by broader rules, design both the prefix and any child branches clearly.

## 5. Hands-On Configuration: Seeing Which Location Is Selected

Instead of using real files and backends, we make each location return a distinct string using `return` for direct observation.

The blocks below form **a complete `server` configuration** to place inside Nginx's `http` context, such as a file included from `/etc/nginx/conf.d/` if your installation uses that layout. The example listens on `127.0.0.1:8080` for testing on the Nginx machine itself; choose another port if 8080 is in use by another service.

```nginx
server {
    listen 127.0.0.1:8080;
    server_name location.test;

    # Exact match always stops searching if the URI matches identically.
    location = /healthz {
        default_type text/plain;
        return 200 "exact-health\n";
    }

    # Protect both the root path and the branch underneath.
    location = /private {
        return 403;
    }

    location ^~ /private/ {
        return 403;
    }

    # Regular prefix: matching regexes can still override it.
    location /assets/ {
        default_type text/plain;
        return 200 "prefix-assets\n";
    }

    # Regex 1: only uppercase .CSS extension matching the pattern.
    location ~ \.CSS$ {
        default_type text/plain;
        return 200 "regex-case-sensitive\n";
    }

    # Regex 2: .css or .js in any case.
    location ~* \.(css|js)$ {
        default_type text/plain;
        return 200 "regex-case-insensitive\n";
    }

    # Fallback prefix.
    location / {
        default_type text/plain;
        return 200 "fallback\n";
    }
}
```

This is an **illustrative configuration for learning location matching**. It does not proxy to a backend, does not depend on the filesystem, and does not configure TLS. In real deployment modules, locations can replace `return` directives with resource serving, reverse proxying, caching mechanisms, or appropriate access control.

After creating the configuration in a location loaded by Nginx, run on the **Nginx host**:

```bash
sudo nginx -t
sudo nginx -s reload
```

Only reload after `nginx -t` reports success. Verify the listener:

```bash
sudo ss -ltnp | grep ':8080'
```

Example request:

```bash
curl -i -H 'Host: location.test' \
  http://127.0.0.1:8080/assets/site.CSS
```

The expected result is HTTP 200 with body `regex-case-sensitive`, because regex `~ \.CSS$` appears before regex `~* \.(css|js)$`.

### Prediction Table

The following outcomes are based on the **exact sample configuration** above, with no rewrites or other configurations interfering:

| Request URI | Selected Location | Result |
|---|---|---|
| `/healthz` | `= /healthz` | `exact-health` |
| `/healthz?file=.CSS` | `= /healthz` | `exact-health`; query does not change location |
| `/Healthz` | `/` | `fallback` |
| `/assets/guide.txt` | `/assets/` | `prefix-assets` |
| `/assets/site.css` | `~* \.(css\|js)$` | `regex-case-insensitive` |
| `/assets/site.CSS` | `~ \.CSS$` | `regex-case-sensitive` |
| `/assets/site.CsS` | `~* \.(css\|js)$` | `regex-case-insensitive` |
| `/script.JS` | `~* \.(css\|js)$` | `regex-case-insensitive` |
| `/script.js.map` | `/` | `fallback` |
| `/private/secret.css` | `^~ /private/` | HTTP 403 |
| `/private` | `= /private` | HTTP 403 |
| `/photos/cat.jpg` | `/` | `fallback` |

In the table, the `\|` symbol in the regex column is an escaped `|` so Markdown does not split the table column; the real configuration uses `(css|js)` as shown in the code block.

Test it yourself with a group of commands:

```bash
curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.css'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.CSS'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.CsS'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/private/secret.css'

curl -sS -i -H 'Host: location.test' \
  'http://127.0.0.1:8080/healthz?file=.CSS'
```

Use `-i` to see status, headers, and body. If the response differs from the table, first check whether the request is entering the right `server` by `Host` and the right address/port; avoid wrongly concluding that regexes behave differently from the documentation.

## 6. Regex Order Can Completely Change the Outcome

Two regex locations can both match `/assets/site.CSS`:

```nginx
location ~ \.CSS$ {
    return 200 "A-sensitive\n";
}

location ~* \.(css|js)$ {
    return 200 "B-insensitive\n";
}
```

With this order, Nginx selects **A-sensitive** for `/assets/site.CSS`.

Swap their positions:

```nginx
location ~* \.(css|js)$ {
    return 200 "B-insensitive\n";
}

location ~ \.CSS$ {
    return 200 "A-sensitive\n";
}
```

Now the same URI returns **B-insensitive** because the case-insensitive regex matched first. The second regex no longer gets a chance to be selected.

This leads to two deployment rules:

1. Place **more specific** regexes above general regexes when both can match.
2. If a path must have a **dedicated policy that cannot be overridden**, consider an exact location or `^~` prefix at the appropriate position and test sub-paths.

For instance, if a general regex for `.php` or `.css` files appears before a path-specific rule, location selection can change the handling backend, cache headers, or permission checks. The issue is not a single uppercase/lowercase character, but the **entire location selection algorithm**.

## 7. Regex Components You Should Know

Regex locations commonly use the following constructs:

| Symbol | Meaning | Example |
|---|---|---|
| `^` | Start-of-URI anchor | `^/api/` |
| `$` | End-of-URI anchor | `\.css$` |
| `\.` | Literal dot | `logo\.png` |
| `.` | Any single character per regex rules | `a.c` can match `abc` |
| `(a\|b)` | Alternation between two groups | `\.(jpg\|png)$` |
| `(?:...)` | Non-capturing group | `\.(?:css\|js)$` |
| `[0-9]` | One ASCII digit from 0 to 9 | `v[0-9]` |
| `+` | Repeat one or more times | `[0-9]+` |
| `*` | Repeat zero or more times | `[a-z]*` |
| `?` | Optional / quantifier 0 or 1 | `jpe?g` |
| `(...)` | Capture group referenceable later | `([0-9]+)` |

In the table examples, `\|` is escaped for Markdown table syntax. In **Nginx configurations**, patterns are written with a normal `|`, such as `(css|js)`.

### 7.1. Always Escape the Dot in File Extensions

```nginx
# Wrong intent if a literal dot is required:
location ~* .png$ {
    return 200 "too-broad\n";
}

# More accurate:
location ~* \.png$ {
    return 200 "png-only\n";
}
```

In the first pattern, `.` in regex means any single character, so it can unexpectedly match strings without a dot. The second pattern uses `\.` to indicate a literal dot.

To accept multiple image extensions:

```nginx
location ~* \.(jpe?g|png|webp|gif)$ {
    expires 7d;
    add_header Cache-Control "public";
}
```

This is an example of matching URI extensions to set cache headers. Choose caching policies according to actual content, resource versioning, and security requirements; do not apply `public` to private content.

### 7.2. Bound a Route Prefix Using Anchors

```nginx
location ~ ^/api/v[0-9]+/users(?:/|$) {
    return 200 "api-users-case-sensitive\n";
}
```

The pattern requires the path to start with `/api/v`, followed by at least one digit, then `/users`, followed by `/` or the end of the URI.

| URI | Match? | Why |
|---|---|---|
| `/api/v1/users` | Yes | Correct prefix and end of URI |
| `/api/v12/users/42` | Yes | Slash after `users` |
| `/api/v1/usersXYZ` | No | After `users` is `X`, not slash/end of string |
| `/API/v1/users` | No | `~` is case-sensitive |
| `/api/vA/users` | No | `A` is not in `[0-9]` |

Change the modifier from `~` to `~*` so `/API/V1/Users` can also match, because the pattern is evaluated case-insensitively. Whether an API route should accept mismatched casing is an API design decision; many systems intentionally enforce case sensitivity to reduce ambiguity.

### 7.3. Groups and Captures

A regex location can extract data from the URI using captures. Example:

```nginx
location ~ ^/reports/(?<report_id>[0-9]+)\.pdf$ {
    default_type text/plain;
    return 200 "report_id=$report_id\n";
}
```

`(?<report_id>...)` creates a **named capture** called `report_id`; a request for `/reports/123.pdf` produces body `report_id=123` in the example.

When using captures to build file paths or upstream parameters, tightly constrain the pattern and validate the input. A regex with captures does not guarantee the file exists, provide authentication, or replace access permission checks.

**Syntax note:** if a pattern has quantifiers with curly braces such as `[0-9]{1,3}`, wrap the entire regex in quotes in the Nginx configuration file so the parser does not interpret the curly braces as block syntax. Example:

```nginx
location ~ "^/reports/[0-9]{1,3}\.pdf$" {
    return 200 "report-pattern\n";
}
```

## 8. Using Regex Locations with Reverse Proxy and Upstream

Nginx can choose a backend based on a group of regex paths, such as a versioned API path:

```nginx
# Inside the http context:
upstream api_pool {
    server 127.0.0.1:9000;
}

server {
    listen 127.0.0.1:8080;
    server_name api.test;

    # Accept /api/v1/..., /API/V2/... via case-insensitive regex.
    location ~* ^/api/v[0-9]+/ {
        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location / {
        return 404;
    }
}
```

The example assumes a backend is actually listening at `127.0.0.1:9000`. Without a backend, Nginx may load a valid configuration but return `502 Bad Gateway` when requests hit the API route.

**Special rule for `proxy_pass`:** when a `location` is declared with a **regex**, Nginx cannot determine a URI prefix to replace in the usual way. Therefore, the form of `proxy_pass` **without a URI after the host/upstream** is the appropriate choice:

```nginx
# Inside a regex location:
proxy_pass http://api_pool;
```

Do not add a `/` like `proxy_pass http://api_pool/;` expecting automatic prefix stripping; adding a URI this way does not fit `proxy_pass` rules in regex locations and can cause `nginx -t` to fail. If you genuinely need to rewrite the path, design an explicit rewrite or mapping, verify the URI received by the backend, and avoid assuming prefix-location behavior.

Regex locations can also be used in caching, WebSocket, or gRPC configurations, provided you follow the directives for the corresponding protocol. For example, WebSocket needs proper Upgrade/Connection headers and timeouts; gRPC uses `grpc_pass` rather than `proxy_pass` for standard gRPC traffic.

### When Should You Avoid Regex for Routing?

If there is only a fixed prefix like `/api/`, the form:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

is usually easier to understand. Regexes add matching overhead and interact with location ordering. Only choose regex when you genuinely need to express URI structure or multiple path groups.

## 9. Combining Regex with `root` and `alias`

When Nginx acts as a web server, a regex location can serve files based on extension, yet **matching a URI** and **finding a file on disk** are two different things.

Example:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name files.test;

    root /srv/www;

    location ~* \.(png|jpg|jpeg)$ {
        try_files $uri =404;
    }
}
```

A request for `/images/LOGO.PNG` can enter the case-insensitive regex location. On Linux, however, if only `/srv/www/images/logo.png` exists, Nginx may return `404` because **filenames on disk are case-sensitive**. The `~*` modifier does not lowercase characters in the path or search for differently cased files.

If using `alias` inside a regex location, pay close attention to how the path is constructed. Nginx documentation recommends using captures in the regex to specify the file path:

```nginx
location ~ ^/downloads/(?<file_id>[a-z0-9_-]+)\.pdf$ {
    alias /srv/reports/$file_id.pdf;
}
```

With the request `/downloads/report_01.pdf`, capture `$file_id` is `report_01`. The expected corresponding file is `/srv/reports/report_01.pdf`, if it exists and the worker has read permissions. The pattern here restricts characters to letters, digits, underscores, and hyphens to prevent clients from injecting arbitrary slashes or `..` into the capture.

If you need to serve a simple static directory, a prefix location with `root` or `alias` is usually easier to read than a regex. Especially, do not use a broad extension regex to implicitly allow downloading sensitive content from internal directories.

## 10. Caution When Placing Regexes for Access Control

Location matching can become part of your access policy, so wrong ordering can have consequences bigger than returning the wrong CSS.

For example, if you want requests under `/private/` to always be blocked:

```nginx
location = /private {
    return 403;
}

location ^~ /private/ {
    return 403;
}

location ~* \.(css|js|png)$ {
    # Illustrates a public resource policy only.
    root /srv/public;
}
```

Because `/private/` is the longest matching `^~` prefix for `/private/report.png`, the `.png` regex does not override the blocking rule. The exact location `= /private` additionally handles the path without a trailing slash.

However, **location matching does not replace application-level authorization**. In real systems, check bypass paths, equivalent routes, normalized URIs, internal redirects, and all routes to the backend. Additional authentication, authorization, or upstream-layer policies may be needed.

Another situation: configuring regex `location ~* \.(jpg|png)$` alongside prefix `location /uploads/`. If the regular prefix places some restriction rule there, yet the regex is chosen, **the restriction in the prefix may not apply as the author expected**. When consolidating policies, place them at the appropriate level or prioritize the prefix with `^~`, testing with varied paths and letter cases.

## 11. Debugging Workflow When a Regex Location Matches Incorrectly

When a request hits the wrong backend or Nginx applies the wrong headers/cache:

**Step 1 — Check which configuration Nginx is actually using.**

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` checks validity; `nginx -T` prints the entire configuration after includes. In environments with multiple config files, include order can affect regex order. Do not guess order from filenames without viewing the actual loaded output. Only run `nginx -T` in authorized environments since configs may contain deployment details.

**Step 2 — Confirm the right virtual host.**

```bash
curl -v -H 'Host: location.test' \
  'http://127.0.0.1:8080/assets/site.CSS'
```

If `Host` does not match the intended `server_name`, Nginx may pick another default server for the address/port, rendering the location table you are looking at irrelevant for the request.

**Step 3 — Use responses to pinpoint the exact location selected.**

In a test environment, replace handlers with distinct `return 200 "name\n";` responses as in section 5. When you cannot replace handlers, use distinct headers or access logs per location, while checking inheritance rules for log/header directives so you do not draw false conclusions.

**Step 4 — Recompute the order using the algorithm.**

Ask:

1. Is there an exact `=` location matching the URI?
2. What is the longest prefix; does it have `^~`?
3. If regexes are evaluated, which regex appears **first and matches first**?
4. What normalized URI is being matched, and is there an internal redirect?
5. Does the pattern escape dots and use sufficiently tight anchors?

**Step 5 — Distinguish a location selection error from a handling error inside the location.**

- Receiving `404` may be because `try_files` cannot find a file, even when the right location matched.
- Receiving `502` may be because the backend is down, even though the regex routed the request properly into `proxy_pass`.
- Receiving unexpected cache headers may be due to regex order, `add_header` configuration, or directive inheritance.
- Receiving an unexpected redirected URL may be due to `rewrite`/internal redirect and a subsequent location selection.

You cannot conclude a regex matched wrongly solely from a status code. You need to observe the handler actually executed and the request path.

### Common Error Table

| Symptom | Possibility | How to Verify |
|---|---|---|
| `/style.CSS` does not enter `~ \.css$` | Case-sensitive regex | Compare `~` vs. `~*` |
| `/style.css` is caught earlier by a generic regex | First matching regex wins | Inspect regex order in `nginx -T` |
| `/assets/site.css` does not enter `/assets/` | Regular prefix overridden by regex | Consider `^~` if preserving prefix is needed |
| `/private/report.png` hits public image rule | Private policy not prioritized properly | Exact and `^~`; test URIs with and without slash |
| `/file.css.map` matches unexpectedly | Pattern missing `$` or unescaped `.` | Use `\.css$` if exact extension is needed |
| Regex does not match when URL has a query | Confusing query with path or another pattern | Location evaluates the normalized URI path |
| `~*` matches yet file still returns 404 | Filename on disk differs in case | Check `root`/`alias` and real file |
| After `rewrite` request enters another location | Internal redirect triggers re-selection | Log both `$uri` and `$request_uri` |
| `nginx -t` errors on `proxy_pass` with URI in regex | Invalid `proxy_pass` form for regex location | Use `proxy_pass http://upstream;`, separate rewrite if needed |

## 12. Practice Exercises

### Exercise 1 — Predict Case Sensitivity

Given:

```nginx
location ~ \.jpg$ {
    return 200 "A\n";
}

location ~* \.jpg$ {
    return 200 "B\n";
}

location / {
    return 200 "C\n";
}
```

Assume no other exact or `^~` prefix matches. Predict:

| URI | Result |
|---|---|
| `/a.jpg` | `A` |
| `/a.JPG` | `B` |
| `/a.JpG` | `B` |
| `/a.jpeg` | `C` |
| `/a.jpg?size=2` | `A` |

Explanation: `~ \.jpg$` only matches lowercase `.jpg` as written and is declared first. `~*` catches the uppercase/mixed-case variants that missed the first regex. Queries are not used to select locations.

### Exercise 2 — Find the Request Overridden by Regex

```nginx
location /api/ {
    return 200 "api-prefix\n";
}

location ~* \.json$ {
    return 200 "json-regex\n";
}
```

What does `/api/items.json` return? If you want every path under `/api/` to always use the prefix instead of file extension regexes, how do you fix it?

**Answer:** the request returns `json-regex`. You can change the prefix to `location ^~ /api/` so Nginx skips regexes when it is the longest matching prefix. Also check nested locations and longer prefixes if the real configuration is complex.

### Exercise 3 — Fix an Overly Broad Regex

Someone writes:

```nginx
location ~* .css {
    return 200 "css\n";
}
```

Why might this pattern mistakenly match URIs that are not CSS files? Fix it to match only URIs ending in `.css`, case-insensitively.

**Answer:** an unescaped `.` matches any character and the pattern lacks an end anchor. Use `location ~* \.css$`.

### Exercise 4 — Regex Ordering

Two locations:

```nginx
location ~* \.(png|jpg)$ {
    return 200 "general-images\n";
}

location ~ ^/avatars/.+\.png$ {
    return 200 "avatars\n";
}
```

Which location does `/avatars/user.png` enter? What must be done if you want it to enter the `avatars` location?

**Answer:** it enters `general-images` because the first case-insensitive regex matched. Place the `^/avatars/...` regex before the general regex, or use a `^~ /avatars/` prefix if all content under that prefix should be handled consistently without needing a regex.

### Exercise 5 — Regex with `.json` Extension and Query

Given:

```nginx
location ~* \.json$ {
    return 200 "json\n";
}
```

Does `/api/products.json?page=2` match? Does `/api/products?format=json` match?

**Answer:** the first request **matches**, because the URI path ends with `.json`. The second request **does not match**, because `json` appears only in the query.

### Exercise 6 — Regex Location and Reverse Proxy

A configuration:

```nginx
location ~* ^/api/v[0-9]+/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

What is the problem?

**Answer:** inside a regex location, `proxy_pass` should not include a **URI part** after the upstream address, because Nginx cannot determine a prefix to replace under the normal rules. Use `proxy_pass http://127.0.0.1:9000;` or design an explicit rewrite/routing scheme and verify the URI received by the backend.

## 13. Key Takeaways and Official Documentation

- `~` is a **case-sensitive regex**; `~*` is a **case-insensitive regex**.
- Nginx matches locations against the **normalized URI path**; **query strings do not decide** normal locations.
- `=` matches exactly and terminates searching. The longest prefix with `^~` can skip regexes. Remaining regexes are evaluated **in order of appearance**, and the **first matching regex** wins.
- Regular prefixes can be overridden by regexes. The order of `~`/`~*` matters more than which regex matches a broader set of URIs.
- Use `\.` for a literal dot, `$` to anchor the end of the URI, and `^` to anchor the start of the URI; test case variants and sub-paths.
- Inside a regex location acting as a reverse proxy, use `proxy_pass` **without a trailing URI**, and handle rewrites separately when needed.
- A successful regex match does not prove a file exists or a backend is healthy. Distinguish location selection errors, file errors, upstream errors, and access permissions.

To examine semantics and edge cases further, consult the official Nginx documentation:

- [ngx_http_core_module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): syntax, URI normalization, exact/prefix/regex search order, and `alias`.
- [ngx_http_proxy_module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): URI forwarded upstream and `proxy_pass` restrictions inside regex locations.

When unsure where a request will land, the most reliable approach is to **read the loaded configuration, apply the matching order accurately, and write `curl` tests for specific URIs**. This avoids silent routing bugs in Nginx when systems have multiple virtual hosts, backends, caches, and access rules.
