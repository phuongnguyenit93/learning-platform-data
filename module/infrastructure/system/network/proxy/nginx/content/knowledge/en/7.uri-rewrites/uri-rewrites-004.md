# Rewrite Syntax, Capture Groups, and Replacements in Nginx

## 1. What problem does URI rewriting solve?

In a website, the URL a user sends does not always match the path that Nginx or the backend should process. After an application upgrade, legacy paths like `/old-products/42` may need to route to `/products/42`; an old API at `/api/v1/orders` might need to reach a new handler; or an old domain may need to tell browsers that a resource has moved.

Nginx provides the **`rewrite`** directive to evaluate a URI with a **regular expression (regex)** and construct a **replacement URI**. Depending on the control flag, Nginx can continue internal processing or return an HTTP redirect response to the client. Key rules:

- **Internal rewrite:** changes the URI Nginx processes without the browser automatically seeing the URL change in the address bar.
- **External redirect:** returns HTTP 301 or 302 with a `Location` header; the client may send an additional request to the new URL.
- **Regex capture:** extracts part of the source URI using capture groups and reuses it in the replacement string.
- **Query string:** parameters after `?` are generally preserved during a rewrite, unless the replacement string directs them to be modified or dropped.

Within the `NETWORK_PROXY_NGINX` module, this knowledge connects directly to configuring Nginx as a web server and reverse proxy via `server`, `location`, `upstream`, load balancing, and TLS/HTTPS. An incorrect rewrite rule can cause 404 errors, route requests to the wrong backend, lose queries, or create loops. It also affects caching, WebSocket/gRPC, access control, rate limiting, and logging if those features depend on the URI.

**Lesson objective:** Learners can read and write the `rewrite` directive, use numbered and named capture groups, predict the URI after replacement, choose the appropriate flag, verify HTTP responses with `curl`, and isolate common errors.

## 2. Distinguishing the original URI, current URI, and query string

Suppose the client sends:

```http
GET /legacy/items/42?lang=vi&page=2 HTTP/1.1
Host: shop.example.test

```

Three variables commonly used when examining rewrites:

| Variable | Meaning in the request above |
|---|---|
| `$request_uri` | `/legacy/items/42?lang=vi&page=2` — original URI sent by client, including query string |
| `$uri` | `/legacy/items/42` — current URI processed by Nginx, excluding query |
| `$args` | `lang=vi&page=2` — current query string part, without `?` |

`rewrite` evaluates the **current normalized URI**, in principle corresponding to the path portion represented by `$uri`. It does not directly match the query string part. If the URI changes via rewrite or internal redirect, `$uri` may change; `$request_uri` remains useful for tracing the original request.

For example, if rewritten from `/legacy/items/42` to `/products/42`, after internal processing:

```text
$request_uri = /legacy/items/42?lang=vi&page=2
$uri         = /products/42
$args        = lang=vi&page=2
```

Nginx can still return HTTP 200 at the URL the user requested. The browser only changes the displayed address when it receives and follows an **HTTP redirect**.

**Why distinguish them?** When using `proxy_pass` or `try_files`, the internal target often depends on the URI currently being processed; meanwhile, access logs need `$request_uri` to know what the user originally requested.

### URIs are normalized before matching

Nginx can normalize paths by decoding applicable percent-encoded characters, resolving `.` and `..` path segments, and collapsing consecutive slashes depending on `merge_slashes`. Therefore, when designing patterns, check the **actual URI Nginx uses for matching**, especially with encoded characters or unusual paths. Do not treat a successful regex match as proof that the original URL was safe or authorized.

## 3. Full syntax of the rewrite directive

Syntax in the Nginx HTTP rewrite module:

```nginx
rewrite regex replacement [flag];
```

Components:

| Component | Role |
|---|---|
| `rewrite` | Directive name |
| `regex` | Regular expression testing the current URI |
| `replacement` | Replacement value; may contain literal text, Nginx variables, or capture groups |
| `[flag]` | Optional flag controlling further processing, new location lookup, or returning a redirect |
| `;` | Terminating character for the directive in the configuration file |

Example:

```nginx
rewrite ^/old/([0-9]+)$ /new/$1 last;
```

How to read in order:

1. `^/old/`: the URI must start with `/old/`.
2. `([0-9]+)`: captures one or more digits, creating the **first capture group**.
3. `$`: ends immediately after the digit group.
4. `/new/$1`: constructs the new URI, inserting the captured digit string at `$1`.
5. `last`: stops the currently running rewrite directive group, then initiates a search for a **location matching the new URI**.

Examples:

```text
/old/7           -> /new/7
/old/1024        -> /new/1024
/old/ABC         -> no match
/old/42/details  -> no match
```

The regex applies only when a request enters a processing path containing that directive. For example, a `rewrite` placed inside `location /old/` does not affect a request to `/images/logo.png` if that request never enters that location.

**Context:** `rewrite` can be configured in `server`, `location`, and `if` contexts supported by the HTTP rewrite module. Directives at the `server` and `location` levels participate in different processing phases; an Nginx configuration file is not a script executed top-to-bottom for all modules.

## 4. Writing regexes properly: anchors, groups, and special characters

Common PCRE symbols in `rewrite`:

| Symbol | Function | Example |
|---|---|---|
| `^` | Anchors the start of the URI string | `^/old/` |
| `$` | Anchors the end of the URI string | `/([0-9]+)$` |
| `[0-9]` | One ASCII digit | `/v[0-9]` |
| `+` | One or more times | `[0-9]+` |
| `*` | Zero or more times | `[a-z]*` |
| `?` | Preceding character/group is optional | `jpe?g` |
| `\.` | Literal dot | `\.html$` |
| `.` | Any single character per regex rules | `a.c` |
| `(...)` | Numbered capture group | `([a-z0-9-]+)` |
| `(?:...)` | Non-capturing group | `(?:jpg\|png)` |
| `(?<name>...)` | Named capture group | `(?<id>[0-9]+)` |

In the regex column of the Markdown table, `\|` represents `|` so the table does not split into extra columns. In Nginx configuration, use a normal `|` such as `(?:jpg|png)`.

### 4.1. Anchor both start and end when an exact match is needed

```nginx
rewrite ^/old/([0-9]+)$ /new/$1 last;
```

Compare with a pattern missing `$`:

```nginx
rewrite ^/old/([0-9]+) /new/$1 last;
```

The second pattern can match **part** of `/old/42/details`. If the replacement drops the trailing part, the request may be sent to an unintended route. When transforming an exact route, use `^` and `$` deliberately.

### 4.2. Escape dots when matching file extensions

```nginx
# A dot in regex matches any character: usually too broad.
rewrite ^/old/(.+).html$ /new/$1 last;

# A literal dot must be written \.
rewrite ^/old/(.+)\.html$ /new/$1 last;
```

To constrain an ID or slug, prefer an explicit character set over uncontrolled `.*` or `.+`:

```nginx
rewrite ^/post/([a-z0-9-]+)$ /articles/$1 last;
```

This pattern only accepts slugs with ASCII lowercase letters, digits, and `-`. It does not automatically match `/post/Hello` because regexes are case-sensitive by default.

### 4.3. Case sensitivity in rewrite

The `location ~`/`location ~*` modifiers are **location selection** syntax, not modifiers placed after the `rewrite` keyword. Regexes in `rewrite` are case-sensitive by default. If case-insensitivity is needed, a PCRE inline flag such as `(?i)` can be used:

```nginx
rewrite (?i)^/legacy/([a-z0-9-]+)$ /new/$1 last;
```

Then forms like `/legacy/test` and `/LEGACY/TEST` can both match. Choose an explicit URL policy; many APIs intentionally treat uppercase and lowercase as distinct.

### 4.4. Regexes with curly braces in Nginx config

Quantifiers like `{1,3}` contain curly braces that can confuse the Nginx parser into treating them as block syntax if written bare. When needed, wrap **the entire pattern in quotes**:

```nginx
rewrite "^/old/([0-9]{1,3})$" /new/$1 last;
```

The pattern accepts one to three digits. Quotes keep the expression as a single configuration parameter; they do not alter the regex rules themselves.

## 5. Numbered capture groups: `$1` through `$9`

Parentheses **capture data** and are numbered by the order of opening parentheses from left to right. Captured data can be referenced using `$1`, `$2`, ..., `$9` in the replacement string.

Example with two groups:

```nginx
rewrite ^/old/([a-z]+)/([0-9]+)$ /new/$1/id/$2 last;
```

With request `/old/books/42`:

```text
Regex:       ^/old/([a-z]+)/([0-9]+)$
Group $1:    books
Group $2:    42
Replacement: /new/$1/id/$2
Result URI:  /new/books/id/42
```

Prediction table:

| Original URI | Capture groups | New URI |
|---|---|---|
| `/old/books/42` | `$1=books`, `$2=42` | `/new/books/id/42` |
| `/old/users/7` | `$1=users`, `$2=7` | `/new/users/id/7` |
| `/old/BOOKS/42` | Does not match `[a-z]+` | Not rewritten |
| `/old/books/42/details` | Does not match `$` | Not rewritten |

### 5.1. Non-capturing groups avoid shifting numbering

Look at:

```nginx
rewrite ^/old/(book|movie)/([0-9]+)$ /new/$1/$2 last;
```

`$1` is the type `book`/`movie`, and `$2` is the numeric ID. If you only need an alternation group without consuming a capture index, use `(?:...)`:

```nginx
rewrite ^/old/(?:book|movie)/([0-9]+)$ /new/$1 last;
```

Now `$1` is the ID number. This is useful when a regex is long and you want to avoid accidentally shifting capture group numbers during edits.

### 5.2. Do not rely on `$1` from an older regex across multiple steps

Numeric captures can be overwritten when another regex check is evaluated during request processing or when Nginx re-selects a location. Therefore, **use `$1`/`$2` directly in the replacement** of the directive that created the capture, or use named capture groups for values needing stable, readable references.

Do not treat `$1` as a "permanent variable storing the client's ID" across all rewrites and locations in a request. They are capture results tied to regex evaluation per Nginx mechanics.

## 6. Named capture groups: `(?<name>...)`

When there are multiple capture groups, meaningful names reduce reliance on numeric order:

```nginx
rewrite ^/docs/(?<lang>vi|en)/(?<slug>[a-z0-9-]+)$ /library/$lang/$slug last;
```

Examples:

```text
/docs/vi/nginx-basics -> /library/vi/nginx-basics
/docs/en/reverse-proxy -> /library/en/reverse-proxy
/docs/fr/nginx         -> no match because lang is only vi or en
/docs/vi/Hello         -> no match because slug is restricted to lowercase
```

In the expression:

- `(?<lang>vi|en)` names the capture `lang`.
- `(?<slug>[a-z0-9-]+)` names the capture `slug`.
- `$lang` and `$slug` are substituted with the captured values when constructing the new URI.

Named capture groups are useful when the replacement uses multiple values; however, avoid naming them the same as another Nginx variable with a different meaning in the same configuration. A capture name is just a way to access a regex result, **not validated data**. The pattern must be sufficiently strict for the real use case, especially when the value goes into a file path, business route, or proxy.

Another example capturing an ID format:

```nginx
rewrite ^/product/(?<product_id>[0-9]+)$ /catalog/items/$product_id last;
```

For the request `/product/501`, the URI after rewrite is `/catalog/items/501`.

## 7. The replacement string: new URI, variables, and question marks

The `replacement` parameter can contain:

- A fixed URI string: `/new-page`.
- Numbered captures: `/products/$1`.
- Named captures: `/library/$lang/$slug`.
- Nginx variables supported by the directive: e.g., `$host` or `$scheme` in an appropriate redirect configuration.
- A new query string: `/search?q=$1`.

Distinguish the **URI path** portion from the **query string**. For internal rewrites, Nginx processes the replacement string under specific rules regarding preserving or appending arguments from the previous request.

### 7.1. Preserving the old query string by default

```nginx
rewrite ^/old$ /new last;
```

For request `/old?lang=vi&page=2`, Nginx changes the path to `/new` and **keeps the query** `lang=vi&page=2`:

```text
Original request: /old?lang=vi&page=2
New URI:          /new
New query:        lang=vi&page=2
Logical URL:      /new?lang=vi&page=2
```

At this point `$uri=/new` and `$args=lang=vi&page=2`. `$request_uri` still retains the original value for tracing.

### 7.2. Adding a new query: the old query may be appended

```nginx
rewrite ^/old$ /new?source=legacy last;
```

With request `/old?lang=vi`, the result is usually:

```text
/new?source=legacy&lang=vi
```

When the replacement contains new arguments, Nginx by default **appends the original arguments afterward**. This can easily produce duplicate parameter names, such as `source=legacy&source=user`. Backends can resolve duplicate values in different ways; when designing routes, decide explicitly whether to retain old parameters.

### 7.3. A trailing `?` in replacement drops the old query

```nginx
rewrite ^/old$ /new? last;
```

A trailing question mark at the end of the replacement signals not to append old arguments, so `/old?lang=vi` is processed with URI `/new` and an empty query.

If you want to **create new arguments without appending old arguments**, write:

```nginx
rewrite ^/old$ /new?source=legacy? last;
```

The trailing `?` character is the signal suppressing appending old arguments; it is not retained as a trailing empty parameter in the processed URI. The logical result is `/new?source=legacy`.

### 7.4. Summary table of argument rules

Suppose the original request is `/old?x=1` and the regex matches `^/old$`:

| Replacement | Resulting logical URI and query |
|---|---|
| `/new` | `/new?x=1` |
| `/new?from=old` | `/new?from=old&x=1` |
| `/new?` | `/new` (old query dropped) |
| `/new?from=old?` | `/new?from=old` (old query not appended) |

This must be tested when the backend uses query tokens, pagination, filters, or cache keys. Do not assume `rewrite` drops the query merely because the replacement does not contain `?`.

**Note on redirect URLs:** When redirecting to a browser, inspect the actual `Location` header Nginx returns rather than inferring only from the internal URI. Returning redirects also involves configuration rules around hostname, scheme, and port.

## 8. Four common flags: `last`, `break`, `redirect`, `permanent`

These four flags control the **next step after the regex matches and the replacement is built**:

| Flag | Primary effect | Does browser receive an HTTP redirect? |
|---|---|---|
| `last` | Stops the current rewrite directive set, re-searches location for the new URI | No |
| `break` | Stops the current rewrite directive set, continues processing within the current location config | No |
| `redirect` | Returns a temporary redirect, usually HTTP **302** | Yes |
| `permanent` | Returns a permanent redirect, HTTP **301** | Yes |

If no flag is given, Nginx can continue running remaining rewrite directives in the same processing set; when the URI has changed, location re-selection can also participate per module rules. When explicit behavior is desired, **specifying the intended flag** is usually easier to read and less error-prone.

### 8.1. `last`: move to a new location inside Nginx

```nginx
location = /old {
    rewrite ^/old$ /new last;
}

location = /new {
    default_type text/plain;
    return 200 "handled-by-new-location\n";
}
```

The client requests `/old`; Nginx changes the URI to `/new`, **searches for a location again**, and runs the handler of `location = /new`. The client sees one HTTP 200 response, with no HTTP redirect caused by `last`.

A common case: routing an old API version to a new processing route within the same Nginx.

### 8.2. `break`: stay in the current location

```nginx
location /legacy-api/ {
    rewrite ^/legacy-api/(.*)$ /api/$1 break;

    proxy_pass http://127.0.0.1:9000;
    proxy_set_header Host $host;
}
```

With request `/legacy-api/orders`:

- The current URI changes to `/api/orders`.
- `break` stops the active rewrite group.
- Nginx **continues inside `location /legacy-api/`** and uses the `proxy_pass` config there.
- The backend at `127.0.0.1:9000` receives the modified URI according to the applicable proxy behavior, assuming the backend exists and is running.

This example uses `proxy_pass` **without a trailing URI part after the host** for clear path control. When rewriting with `break` inside a proxied location, Nginx has special rules regarding the upstream URI; do not infer from simple prefix-stripping `proxy_pass http://backend/;` examples.

**Common pitfall:** `break` stops processing remaining **rewrite module** directives in the current set. Because `return` also belongs to the rewrite module, do not place `return` immediately after `rewrite ... break` assuming `return` will definitely run. To observe `break`, use a content handler like `proxy_pass` or properly configured file serving.

### 8.3. `redirect` and `permanent`: notify the client

```nginx
location = /moved-temporarily {
    rewrite ^/moved-temporarily$ /new-page redirect;
}

location = /moved-permanently {
    rewrite ^/moved-permanently$ /new-page permanent;
}
```

If the regex matches:

- `redirect` returns a **302 Found** response with `Location` pointing to the new URL.
- `permanent` returns **301 Moved Permanently** with the corresponding `Location`.

These are **two separate requests at the HTTP level** when the client actually follows the redirect: the first request gets 301/302; the second is sent by the client to the new address. Thus logs, caches, and HTTP method behavior can differ from an internal rewrite.

Nginx often constructs an absolute URL in the `Location` header based on server redirect settings; hostname/port details may depend on `absolute_redirect`, `server_name_in_redirect`, and `port_in_redirect`. When inspecting, check the full header rather than assuming `Location` is always a relative path.

### 8.4. Redirecting to an absolute URL

```nginx
rewrite ^/old-docs/(.*)$ https://docs.example.test/new/$1 permanent;
```

When the replacement begins with an absolute URL using `http://` or `https://`, Nginx treats it as a client-facing redirect per rewrite module rules. The `permanent` flag applies code 301 in the case above. For cross-host redirects, consider using a fixed, controlled hostname rather than assembling addresses from client-supplied headers.

**Distinction from `return`:** If you only want to redirect a fixed path, `return 301 https://docs.example.test/new-page;` is usually simpler and clearer than `rewrite`. `rewrite` shines when regex and captures are needed to dynamically build the target path.

## 9. When rewrite runs: server and location phases

Nginx does not read all directives line-by-line and execute them like a shell script. The rewrite module operates during HTTP processing phases:

```text
Client request
     │
     ▼
Receive request line, headers
     │
     ▼
Process server-level rewrites (if any)
     │
     ▼
Find location for current URI
     │
     ▼
Process location-level rewrites
     │
     ├── last and URI changed ──> Find new location
     │                               │
     │                               └─> May run further rewrites
     │
     ├── break ─────────────────> Keep current location config
     │
     └── redirect/permanent ────> Return 302/301 to client
     │
     ▼
Content handler: return, static file, proxy_pass, ...
     │
     ▼
HTTP response and access log
```

This conceptual diagram omits other phases such as access, precontent, and other module processing. In practice there may be multiple location-lookup cycles when the URI changes; **Nginx caps the number of rewrite/internal redirect iterations** to avoid infinite loops, and excessive looping can result in HTTP **500**.

### Loop caused by `last` returning to the same location

Example **not to deploy**:

```nginx
location /download/ {
    rewrite ^/download/(.*)$ /download/new/$1 last;
}
```

The request `/download/file.pdf` can successively become:

```text
/download/file.pdf
/download/new/file.pdf
/download/new/new/file.pdf
/download/new/new/new/file.pdf
...
```

Because the new URI still starts with `/download/`, Nginx picks the old location again and runs the rewrite. After several internal redirect cycles, the protection limit can be hit and Nginx returns HTTP 500.

The fix is to design the target URI to go to a route **not caught again by the old rule**, or use `break` if you truly want to continue serving content inside the selected location:

```nginx
location /download/ {
    rewrite ^/download/(.*)$ /files/$1 last;
}

location /files/ {
    root /srv/www;
}
```

This example assumes the target file exists under the corresponding path. If the file is missing or permissions are insufficient, 403/404 may be returned, which is a file-serving issue rather than necessarily a rewrite bug.

## 10. Full lab exercise: observing the result of each rewrite

To avoid depending on an external backend or real files, most examples below use `return 200` for the target URI. Only a single `server` block is used, listening on `127.0.0.1:8080` for easy local testing.

**Configuration note:** The `server` directives below must reside inside Nginx's `http` block. On many Linux systems, files in `/etc/nginx/conf.d/` are already included inside `http`; do not nest another `http` block inside a file already included at that level. Do not overwrite production configurations.

```nginx
server {
    listen 127.0.0.1:8080;
    server_name rewrite.test;
    default_type text/plain;

    # Shared target, displaying current URI and original URI.
    location = /new {
        return 200 "handler=new\nuri=$uri\nrequest_uri=$request_uri\nargs=$args\n";
    }

    # Keep old query string.
    location = /old {
        rewrite ^/old$ /new last;
    }

    # Drop old query string.
    location = /old-drop-query {
        rewrite ^/old-drop-query$ /new? last;
    }

    # Add new query and append old query.
    location = /old-add-query {
        rewrite ^/old-add-query$ /new?from=legacy last;
    }

    # Redirect returned to client.
    location = /old-redirect {
        rewrite ^/old-redirect$ /new redirect;
    }

    location = /old-permanent {
        rewrite ^/old-permanent$ /new permanent;
    }

    # Capture digit group then transfer to new location.
    location ~ ^/v1/items/([0-9]+)$ {
        rewrite ^/v1/items/([0-9]+)$ /v2/items/$1 last;
    }

    location ~ ^/v2/items/(?<item_id>[0-9]+)$ {
        return 200 "handler=v2\nid=$item_id\nuri=$uri\nrequest_uri=$request_uri\nargs=$args\n";
    }

    location / {
        return 404 "route-not-found\n";
    }
}
```

### 10.1. Verify configuration and sockets

After loading the `server` block into an authorized test Nginx environment:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep ':8080'
```

Reload only when `nginx -t` succeeds. If port 8080 is already in use, replace it with an available test port and adjust the `curl` URLs accordingly.

### 10.2. Test internal rewrite preserving arguments

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old?x=1'
```

Expected body:

```text
handler=new
uri=/new
request_uri=/old?x=1
args=x=1
```

This shows `last` routed to the `/new` handler. The client received HTTP 200, not a 301/302 redirect.

### 10.3. Test dropping and adding arguments

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-drop-query?x=1'

curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-add-query?x=1'
```

For the first request, `args=` is empty. For the second, `args=from=legacy&x=1`. `$request_uri` in both still reflects the original URL sent by the client.

### 10.4. Test captures and the new location

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/v1/items/42?source=web'
```

Expected body output:

```text
handler=v2
id=42
uri=/v2/items/42
request_uri=/v1/items/42?source=web
args=source=web
```

The numeric capture group `$1` from the regex in `rewrite` was immediately used to build `/v2/items/42`. After `last`, Nginx searched for a location again; the target location used the **named capture `item_id`** from its new regex to produce `id=42`.

### 10.5. Test redirects without automatically following

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-redirect?x=1'

curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-permanent?x=1'
```

Look for status **302** and **301**, along with the `Location` header—for example, a URL pointing to `/new?x=1` after Nginx constructs the redirect address. The actual host/port in the header depends on how Nginx constructs redirects; if running over loopback with `Host: rewrite.test`, do not assume other clients on the Internet can reach that hostname.

With `curl -L`, curl follows redirects and may issue additional requests; that is useful for testing the final destination, but obscures the initial redirect response. First run `curl -i` without `-L`.

### 10.6. Prediction table before running

| Request | Nginx behavior | Expected status |
|---|---|---|
| `/old?x=1` | Internal rewrite to `/new`, preserves `x=1` | 200 |
| `/old-drop-query?x=1` | Internal rewrite to `/new`, drops `x=1` | 200 |
| `/old-add-query?x=1` | To `/new`, query `from=legacy&x=1` | 200 |
| `/v1/items/42?source=web` | Captures `42`, goes to `/v2/items/42` | 200 |
| `/v1/items/ABC` | Digit regex fails to match, enters fallback | 404 |
| `/old-redirect?x=1` | Temporary HTTP redirect | 302 |
| `/old-permanent?x=1` | Permanent HTTP redirect | 301 |

These responses assume the exact sample configuration; if Nginx picks a different virtual host due to a `Host` mismatch or another config on the same address/port, verify before interpreting results.

## 11. Rewrite in reverse proxy and load balancing

A real-world system often wants to keep a public URL while sending requests to a different path on the backend. For example, legacy apps call `/legacy-api/orders`, while the new backend handles `/api/orders`.

You can configure:

```nginx
upstream api_pool {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 80;
    server_name api.example.test;

    location /legacy-api/ {
        rewrite ^/legacy-api/(.*)$ /api/$1 break;

        proxy_pass http://api_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

`upstream` and `server` in the example belong to the `http` context. Addresses `10.0.0.11` and `10.0.0.12` are illustrative and require real backends to verify.

- `break` preserves the **currently processing location** and uses the proxy configuration inside it.
- `proxy_pass http://api_pool;` has no URI suffix, avoiding confusion with prefix-stripping mechanics.
- `upstream` lets Nginx distribute matching connections/requests across multiple backends.
- The old query string is kept by default, so `/legacy-api/orders?limit=10` becomes an upstream request at `/api/orders?limit=10` under this configuration.

Remember that **rewrite does not validate requests** and does not guarantee the backend route exists. If the backend is down or the protocol is wrong, Nginx can return `502`/`504` even when the regex matched properly.

### Avoid confusion with `proxy_pass` having a URI

Nginx has specific rules for replacing URI parts in `proxy_pass http://backend/;` for **prefix locations**. When combining `rewrite ... break` and proxying in the same location, some forms with a URI in `proxy_pass` will not perform "prefix stripping" as you might imagine. For **regex locations**, Nginx also restricts using a URI in `proxy_pass` because no prefix to replace can be determined.

Choose one clear strategy: route with a prefix and `proxy_pass`, or rewrite explicitly then proxy, and **verify the actual URI the backend receives**. When regex/captures are unnecessary, simply using a prefix location with `proxy_pass` is often simpler.

## 12. Rewrite and redirects when deploying HTTPS

When migrating an entire site from HTTP to HTTPS or changing domain names, complex regexes are usually unnecessary.

Example in the HTTP server:

```nginx
server {
    listen 80;
    server_name old.example.test;

    return 301 https://new.example.test$request_uri;
}
```

`$request_uri` keeps the original path and query; `return 301` passes the new URL directly and is easy to understand and verify. The HTTPS destination must have valid certificates/TLS configured before deployment.

For redirects that only alter paths with captures, `rewrite` is helpful:

```nginx
server {
    listen 80;
    server_name old.example.test;

    location ~ ^/docs/([a-z0-9-]+)$ {
        rewrite ^/docs/([a-z0-9-]+)$ https://new.example.test/guides/$1 permanent;
    }
}
```

Request `/docs/nginx?lang=vi` redirects to the corresponding target URL; inspect the `Location` header to confirm query arguments are kept or removed as required.

**HTTP method consideration:** HTTP 301/302 can cause some clients to change the request method when following a redirect. If business logic requires preserving method and body, 307/308 carry better semantics, though `rewrite` does not offer 307/308 flags. You can use `return 307 ...;` or `return 308 ...;` when supported by your Nginx version and appropriately configured.

Do not construct arbitrary host redirects using `$http_host` or client-controlled query parameters; doing so can create open redirects or generate URLs outside the intended domain.

## 13. Common errors and diagnostics

| Symptom | Possible cause | How to check |
|---|---|---|
| URI does not change | Regex does not match, request enters wrong `location`, case mismatch in pattern | `curl -v`, `nginx -T`, `$uri`, `$request_uri` |
| ID missing from new URI | Group `(...)` fails to capture, wrong `$1`/`$2` index | Check group order, anchors, test specific sample URI |
| Query lost unexpectedly | Replacement ends with `?` or another rewrite altered args | Compare `$args` before/after, check replacement |
| Query duplicated | Replacement adds args while Nginx appends old args | Use trailing `?` when wanting to prevent appending args |
| `last` sends request to unexpected location | Nginx re-searches location using new URI | Compare location rules for post-rewrite URI |
| `break` does not jump to target location | `break` keeps current location by design | Use `last` if wanting to select a new location |
| Client does not see URL change | Internal rewrite, no HTTP 301/302 | Need `redirect`/`permanent` or `return` |
| HTTP 500 and log mentions rewrite cycle | New URI still matches old rule, causing loop | Trace URI sequence per iteration; fix pattern/target |
| HTTP 404 after rewrite | File/handler at new URI missing or wrong route | Check `try_files`, `root`, target location |
| HTTP 502/504 after proxy rewrite | Backend error, timeout, or wrong upstream URI | Check `proxy_pass`, backend, upstream logs |
| `nginx -t` fails when regex has `{...}` | Parser interprets braces as config block syntax | Wrap regex in quotes |
| Redirect points to wrong host or scheme | Improper redirect/Host/proxy/TLS setup | Read actual `Location`, `server_name`, and proxy chain |

### 13.1. View the loaded configuration

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` validates configuration; `nginx -T` also prints the merged config from all included files. When there are multiple servers/locations, know **which block** a request enters, because a rewrite in one location does not affect a request handled completely in another location.

### 13.2. Log original URI, new URI, and upstream

Place `log_format` in the `http` context:

```nginx
log_format rewrite_diag
    '$remote_addr "$request" status=$status '
    'request_uri="$request_uri" uri="$uri" args="$args" '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';
```

Declare in the `server` to monitor:

```nginx
access_log /var/log/nginx/rewrite_diag.log rewrite_diag;
```

With an internal rewrite, in the final request access log, `$request_uri` shows the original URL, while `$uri` can show the modified URI. If a backend is called, upstream variables help separate rewrite errors from upstream errors.

Log paths must fit the OS, write permissions, and real environment. Do not indiscriminately log tokens, credentials, or queries containing sensitive data in production.

### 13.3. Rewrite log for step-by-step analysis

You can enable rewrite module logging at an appropriate configuration level:

```nginx
rewrite_log on;
```

To see rewrite details, `error_log` needs to be set to **notice** or more verbose in an appropriate context, such as a test environment's `server`:

```nginx
error_log /var/log/nginx/error.log notice;
```

`rewrite_log on;` is used when observing regex checks and URI rewrites. Once diagnostics are done, turn off extra logging to avoid excessive log growth. Under high traffic, consider the I/O impact.

### 13.4. Always inspect the HTTP response before following redirects

```bash
curl -i -H 'Host: rewrite.test' \
  'http://127.0.0.1:8080/old-redirect?x=1'
```

If you want to follow redirects, add `-L`; however, inspect the 301/302 and `Location` on the first request beforehand. For HTTPS, `curl -v` also reveals the TLS handshake, hostname, and certificate verification errors.

## 14. Self-check exercises

### Exercise 1 — Two capture groups

Given configuration:

```nginx
rewrite ^/store/([a-z]+)/([0-9]+)$ /catalog/$1/id/$2 last;
```

**Question:** What URI and query will `/store/books/37?ref=mail` be processed with?

**Answer:** `/catalog/books/id/37?ref=mail`. Group `$1=books`, `$2=37`; query `ref=mail` is preserved by default.

### Exercise 2 — Add a parameter without keeping the old query

Requirement: `/old?from=user` moves internally to `/new?from=legacy`, without producing `from=legacy&from=user`. Which replacement should be written?

**Answer:**

```nginx
rewrite ^/old$ /new?from=legacy? last;
```

The trailing question mark at the end of the replacement prevents appending the old query.

### Exercise 3 — Choosing `last` or `break`

Inside `location /legacy/` there is a `proxy_pass`. You want to change the URI from `/legacy/x` to `/api/x` and then **immediately use the proxy configuration in the current location**, without selecting another `/api/` location. Which flag do you use?

**Answer:** `break`; for example `rewrite ^/legacy/(.*)$ /api/$1 break;`. If `last` is used, Nginx will re-select a location for the new URI, potentially entering another location or fallback.

### Exercise 4 — Identifying a loop

Given:

```nginx
location /download/ {
    rewrite ^/download/(.*)$ /download/new/$1 last;
}
```

**Question:** Why can `/download/file.pdf` return HTTP 500?

**Answer:** The rewritten URI still falls under the `/download/` prefix, causing the request to re-enter the same location, rewrite repeatedly, and exceed the internal loop limit. Adjust the target URI or processing approach.

### Exercise 5 — Named capture groups

Given:

```nginx
rewrite ^/docs/(?<lang>vi|en)/(?<slug>[a-z0-9-]+)$ /library/$lang/$slug last;
```

**Question:** What does `/docs/vi/nginx-proxy` become, and does `/docs/fr/nginx-proxy` match?

**Answer:** The first URI becomes `/library/vi/nginx-proxy`. The second does not match, because `fr` is not in `vi|en`.

### Exercise 6 — Redirects vs. browser URL

**Question:** When permanently moving an old site to a new domain so clients update their URLs, should you use internal `rewrite ... last` or a 301 redirect?

**Answer:** Use HTTP 301, such as `return 301 https://new.example.test$request_uri;` when only changing the host, or `rewrite ... permanent` if regex capture is needed. `last` only changes the URI processed internally by Nginx.

### Exercise 7 — Regex with quantifiers

Someone wrote the regex `^/old/([0-9]{1,3})$` unquoted and `nginx -t` reported a syntax error. How do you fix it?

**Answer:** Wrap the entire regex in quotes: `rewrite "^/old/([0-9]{1,3})$" /new/$1 last;`. Then re-run `nginx -t` and test a few valid and invalid URIs.

## 15. Takeaways and references

- `rewrite regex replacement [flag];` matches the **current URI** with regex and builds a replacement URI/URL.
- `(...)` creates numbered capture groups used as `$1`–`$9`; `(?<name>...)` creates named groups used as `$name`. Watch anchors, escaped dots, and capture order.
- By default, the old query is preserved. A replacement with a new query typically appends the old query; add `?` at the **end of replacement** to prevent appending.
- `last` searches for a new location for the new URI; `break` keeps the current processing location; `redirect` returns 302; `permanent` returns 301.
- Internal rewrites do not automatically change the URL in the browser; HTTP redirects generate a response asking the client to switch addresses.
- When rewriting before a reverse proxy, check both the **URI sent to the backend**, `proxy_pass` rules, and routing in any new location.
- When diagnosing, compare `$request_uri`, `$uri`, `$args`, `Location`, and upstream logs rather than looking at a single HTTP status code.

Official documentation to verify semantic details and Nginx versions:

- [ngx_http_rewrite_module — rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite): arguments, flags, query appending, processing order, and loop limits.
- [ngx_http_core_module — location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): location selection based on the current URI.
- [ngx_http_proxy_module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): rules for passing URIs to upstream.

A proper rewrite must satisfy all three conditions: **the regex matches the exact route to change, the replacement produces the exact URI/query, and the flag directs the request to the right next step**. Running `curl` tests for normal URIs, URIs with queries, and non-matching URIs is a simple way to verify all three.
