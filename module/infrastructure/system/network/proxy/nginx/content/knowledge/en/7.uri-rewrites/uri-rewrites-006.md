# Preserving, Replacing, and Stripping Query Strings When Changing URIs

## 1. Context and objectives

An HTTP request typically consists of a **path** and a **query string**. For example:

~~~http
GET /legacy/products/42?lang=vi&page=2 HTTP/1.1
Host: app.example.test
~~~

Here:

- The path is `/legacy/products/42`.
- The query string is `lang=vi&page=2`, located after the question mark `?`.
- `&` separates parameter pairs in the common representation; parameter order, duplicate parameter names, and percent-encoding can carry meaning for the application.

When Nginx changes the URI from `/legacy/products/42` to `/products/42`, the system needs a specific decision: **keep** `lang=vi&page=2`, **overwrite** it with a new query string, or **drop** it completely? Choosing wrongly can lose search filters, cause caches to generate pointless variants, alter backend routing, or leak sensitive tokens to unintended destinations.

This lesson belongs to the **URI and rewrite** chapter of the **NETWORK_PROXY_NGINX** module. Nginx can act as a web server, reverse proxy, TLS/HTTPS termination point before backends, and load balancer via `upstream`. Modifying paths and queries can occur in `server`, `location`, before `proxy_pass`, when redirecting from an old virtual host to a new one, or when serving cached, WebSocket, and gRPC routes.

After this lesson, learners can:

1. Distinguish `$request_uri`, `$uri`, `$args`, `$is_args`, and how they change during request processing.
2. Write `rewrite` rules to keep the original query, add new parameters, replace the query entirely, or strip the query.
3. Write `return` for HTTP redirects with explicit query policies, understanding how it differs from `rewrite`.
4. Distinguish **internal** changes inside Nginx from **3xx** redirect responses seen by the client.
5. Coordinate URI rewrites with `proxy_pass` and test real requests, avoiding security and caching bugs.

## 2. Split the request into path and query before writing rules

A request URI typically has the form:

~~~text
/legacy/products/42?lang=vi&page=2
└────────────────┘ └──────────────┘
       path          query string
~~~

The query string **does not include the leading `?`** when accessed via Nginx's `$args` variable. For the URI above:

~~~text
$request_uri = /legacy/products/42?lang=vi&page=2
$uri         = /legacy/products/42
$args        = lang=vi&page=2
$is_args     = ?
~~~

Suppose another request is `/legacy/products/42` without a query:

~~~text
$request_uri = /legacy/products/42
$uri         = /legacy/products/42
$args        = (empty string)
$is_args     = (empty string)
~~~

Summary table of variables:

| Variable | Value/meaning | When to use |
|---|---|---|
| `$request_uri` | **Original** request URI, including path and query as sent by the client | Preserving the full original URL when redirecting to another hostname; audit logging |
| `$uri` | **Current** path normalized by Nginx, which may change after rewrites/internal redirects; excludes query | Building targets from processed paths, checking paths |
| `$document_uri` | Equivalent variable to `$uri` | Some existing configs use this name |
| `$args` | **Current** query string, without `?`; can change during processing | Appending current query to target URLs, controlled logging |
| `$query_string` | Equivalent to `$args` | Alias name, often seen in PHP configurations |
| `$is_args` | `?` if current query is non-empty; otherwise empty string | Joining URLs without creating a trailing `?` |
| `$arg_page` | Value of a parameter named `page` in the query as parsed by Nginx | Simple conditions or policies; watch out for duplicate parameters and encoding |

Example joining a fixed path with the current query:

~~~nginx
return 302 /products/42$is_args$args;
~~~

It produces `/products/42?lang=vi&page=2` when the query has content and `/products/42` when the query is empty.

**Important note:** `$request_uri` retains the original URI throughout request processing, even after Nginx performs internal rewrites. Conversely, `$uri` and `$args` reflect the state currently being processed at the time of evaluation. This matters especially if a request passes through multiple rewrite rules before returning a redirect or reaching the backend.

### 2.1. Why not simply concatenate `$uri?$args`?

The expression below:

~~~nginx
return 302 /new/$uri?$args;
~~~

can create an invalid concatenated path (because `$uri` already starts with `/`) or a stray `?` when the query is empty. If you only want to keep the current query on a fixed target, use:

~~~nginx
return 302 /new$is_args$args;
~~~

If you want to preserve both original path and query when changing hostnames, use:

~~~nginx
return 301 https://canonical.example.test$request_uri;
~~~

With this redirect, source and destination must be designed so **they do not bounce back and forth causing a loop**; the destination domain must serve valid HTTPS.

## 3. Two ways to change a URI: internal rewrite vs. client redirect

### 3.1. Internal rewrite

Example:

~~~nginx
location = /old {
    rewrite ^/old$ /new last;
}
~~~

With `GET /old?lang=vi`:

~~~text
Client calls:           /old?lang=vi
Nginx rewrites:         /new?lang=vi
Client still sees URL:  /old?lang=vi
New Location:           (no Location header from this rule)
~~~

`last` stops the current rewrite pass and tells Nginx to re-search for a `location` for the new URI. The client is not notified of any URL change; the request remains a single request inside Nginx.

### 3.2. External redirect

Example:

~~~nginx
location = /old {
    return 301 /new$is_args$args;
}
~~~

Nginx returns to the client:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new?lang=vi
~~~

The client can send a **second request** to `/new?lang=vi` if it follows the redirect. Depending on configuration, Nginx may generate an absolute URL in the `Location` header instead of keeping it relative; what to inspect is the actual host, path, and query returned.

| Property | Internal rewrite | HTTP redirect |
|---|---|---|
| Does the client see the new URL? | No | Yes, via the `Location` header |
| Must the client send a second request? | No | To reach the destination, the client must follow the redirect |
| Uses `rewrite ... last` / `break` | Yes | Not the primary way; use `return` or `rewrite ... redirect/permanent` |
| Risk of method change when client follows redirect? | No, as there is no external redirect | Possibly, depending on 301/302/307/308 and client |
| Suitable for | Changing internal routes, keeping public URLs stable | Canonical URL changes, hostname changes, HTTPS, relocating public URLs |

From here on, clearly distinguish **"the query Nginx sends to the backend"** from **"the query on the URL the browser is asked to visit next"**.

## 4. Query behavior of the `rewrite` directive

Common syntax:

~~~nginx
rewrite regex replacement [flag];
~~~

For instance, `regex` matches the URI, `replacement` is the new path, and `flag` can be `last`, `break`, `redirect`, or `permanent`. The flags have different meanings: `last` searches for a location again, `break` stops rewrites in the current context, `redirect` issues a temporary redirect (302), and `permanent` issues a permanent redirect (301).

When `replacement` contains a new query string, Nginx has an easily overlooked rule: **the original query is normally appended to the new query**, unless a trailing `?` at the end of `replacement` explicitly suppresses appending.

### 4.1. Preserve the original query

~~~nginx
rewrite ^/old/(.*)$ /new/$1 last;
~~~

Request:

~~~text
/old/item-42?lang=vi&page=2
~~~

After internal rewrite:

~~~text
/new/item-42?lang=vi&page=2
~~~

`replacement` contains no question mark, so the existing query is kept. `$1` is a capture from the path matching the regular expression, not a query variable. Be careful with encoded characters and overly broad regex patterns when constructing URIs from captures.

### 4.2. Add new parameters while keeping the original query

~~~nginx
rewrite ^/old/(.*)$ /new/$1?source=legacy last;
~~~

Request:

~~~text
/old/item-42?lang=vi&page=2
~~~

After internal rewrite:

~~~text
/new/item-42?source=legacy&lang=vi&page=2
~~~

Nginx treats `source=legacy` as the new query in `replacement`, **then appends** the previous query afterward. This can be useful for tagging migration sources while keeping pagination/language.

However, if the original query already had `source=other`, the target may end up with **two `source` parameters**. Different backends/frameworks handle duplicate parameters differently, so automatic appending must be controlled, especially for authorization parameters, filters, or cache keys.

### 4.3. Replace the entire query with new parameters

Place an additional `?` **at the end of `replacement`**:

~~~nginx
rewrite ^/old/(.*)$ /new/$1?source=legacy? last;
~~~

Result with the old request:

~~~text
/old/item-42?lang=vi&page=2
          |
          v
/new/item-42?source=legacy
~~~

The first question mark opens the `source=legacy` query. **The trailing question mark** is special `rewrite` directive syntax to **prevent appending the old query**; it is not an empty-named parameter sent to the backend.

This is the pattern to use when you want to **overwrite** the old query—for instance, when the new endpoint only accepts new parameters and must not retain old URL parameters.

### 4.4. Strip the entire query

To keep the rewritten path while completely dropping the query:

~~~nginx
rewrite ^/old/(.*)$ /new/$1? last;
~~~

Example:

~~~text
/old/item-42?session=demo&lang=vi
          |
          v
/new/item-42
~~~

The trailing question mark in `replacement` **does not leave an empty query attached**; it tells Nginx to discard the existing query. Use this pattern when you do not want to carry old tokens or obsolete parameters to the new endpoint.

### 4.5. Outcome prediction matrix

Suppose the client sends `GET /old/book?id=7&lang=vi`; the rules below are **separate options**, not placed simultaneously on the same route:

| Rewrite rule | Internal URI after rewrite |
|---|---|
| `rewrite ^/old/(.*)$ /new/$1 last;` | `/new/book?id=7&lang=vi` |
| `rewrite ^/old/(.*)$ /new/$1?source=migration last;` | `/new/book?source=migration&id=7&lang=vi` |
| `rewrite ^/old/(.*)$ /new/$1?source=migration? last;` | `/new/book?source=migration` |
| `rewrite ^/old/(.*)$ /new/$1? last;` | `/new/book` |

Three distinct operations:

1. **Preserve:** put no new query in `replacement`.
2. **Append:** put a new query, letting Nginx append the old query.
3. **Overwrite or drop:** put a trailing `?` at the end of `replacement` to stop appending the old query.

A common mistake is thinking `?source=migration` always **replaces** the existing query. In `rewrite`, without a trailing `?`, it normally **prepends/appends** and can create duplicate keys.

## 5. With `return`, the query must be written explicitly

`return` is commonly used for fixed redirects and short responses. Unlike `rewrite`, **`return` has no rule that automatically appends the old query to the replacement in the same way**. The URL in `return` must explicitly include whatever query you want sent to the client.

Suppose the client visits:

~~~text
/old?lang=vi&page=2
~~~

The following statements are independent choices:

| Goal | Statement | Expected `Location` |
|---|---|---|
| Keep query on new path | `return 302 /new$is_args$args;` | `/new?lang=vi&page=2` |
| Set new query, drop old query | `return 302 /new?source=migration;` | `/new?source=migration` |
| Drop query completely | `return 302 /new;` | `/new` |
| Keep original path/query, change hostname | `return 301 https://canonical.example.test$request_uri;` | `https://canonical.example.test/old?lang=vi&page=2` |

Note: on the last row, the path remains `/old` because `$request_uri` contains the **entire original URI**. If you want to change **both hostname and path**, build the new path and append the appropriate query part, for example:

~~~nginx
location = /old {
    return 301 https://canonical.example.test/new$is_args$args;
}
~~~

If the query was already altered internally by an earlier rewrite, `$args` is the **current** query; `$request_uri` remains the **original** URI. Do not mix the two variables without checking when they are evaluated.

### 5.1. Empty queries and queries with special characters

Example:

~~~nginx
return 302 /search$is_args$args;
~~~

With `/go` (no query), the result is `/search`. With `/go?q=nginx%20proxy&sort=asc`, the result is `/search?q=nginx%20proxy&sort=asc` without needing a manual `?`.

If you manually write `/search?$args`, the URL gets a trailing `?` even when the query is empty. Most clients handle an empty question mark predictably, but using `$is_args$args` is cleaner in intent and avoids unnecessary differences in caches/logs.

Do not decode and reassemble queries yourself via naive string slicing, because `%26` (percent-encoded `&`), `%3F`, plus signs, Unicode characters, and repeated parameters can alter semantics.

## 6. Standalone configuration example: one backend, four rewrite policies

This is a complete configuration for a lab environment. Nginx listens on port `8080`, while an HTTP backend is expected on `127.0.0.1:9000` that returns/logs the request path and query for learners to inspect.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream demo_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name rewrite.example.test;

        # 1. Keep query intact.
        location = /keep {
            rewrite ^/keep$ /target last;
        }

        # 2. Add source=nginx, keep original query.
        location = /append {
            rewrite ^/append$ /target?source=nginx last;
        }

        # 3. Keep only new query; drop original query.
        location = /replace {
            rewrite ^/replace$ /target?source=nginx? last;
        }

        # 4. Strip old query.
        location = /drop {
            rewrite ^/drop$ /target? last;
        }

        # External redirect options for comparison.
        location = /redirect-keep {
            return 302 /target$is_args$args;
        }

        location = /redirect-replace {
            return 302 /target?source=nginx;
        }

        location = /redirect-drop {
            return 302 /target;
        }

        # All "last" rewrites above re-select this location.
        location = /target {
            proxy_pass http://demo_backend;
            proxy_set_header Host $host;

            # Headers strictly for observation in a learning environment.
            proxy_set_header X-Lab-Original-URI $request_uri;
            proxy_set_header X-Lab-Current-URI $uri;
            proxy_set_header X-Lab-Current-Args $args;
        }

        location / {
            return 404;
        }
    }
}
~~~

Explanation:

- `location =` ensures an **exact** match, preventing accidental matches on `/keep-extra` or `/replace-now`.
- Each `rewrite ... last` changes the URI **internally** and requests location re-selection; here the final location is `= /target`.
- Inside `location = /target`, `proxy_pass http://demo_backend;` has **no URI part**, so the backend receives the current path of the request (here `/target`) and the post-rewrite query.
- The `return 302` directives only send `Location` to the client; the first request **does not hit the backend**. The client must follow the redirect to reach `/target`.
- The `X-Lab-*` headers are staging inspection aids. They can leak original URIs/queries containing tokens or private data, so **remove them before moving to production**.

### 6.1. Expected results table

For requests to port 8080:

| Original request | Nginx behavior | URI backend receives or Location |
|---|---|---|
| `/keep?tag=a` | Internal rewrite | Backend: `/target?tag=a` |
| `/append?tag=a` | Internal rewrite | Backend: `/target?source=nginx&tag=a` |
| `/replace?tag=a` | Internal rewrite | Backend: `/target?source=nginx` |
| `/drop?tag=a` | Internal rewrite | Backend: `/target` |
| `/redirect-keep?tag=a` | HTTP 302 | `Location: /target?tag=a` |
| `/redirect-replace?tag=a` | HTTP 302 | `Location: /target?source=nginx` |
| `/redirect-drop?tag=a` | HTTP 302 | `Location: /target` |

These are **routing/URI** outcomes, not guarantees of the backend's response status. If the backend on port 9000 is not running, internal rewrite requests can receive 502 even though Nginx rewrote correctly. Conversely, requests returning a 302 redirect at Nginx can succeed without the backend running.

### 6.2. Verify with curl

After placing the configuration file in the right context, check syntax:

~~~bash
nginx -t
nginx -T
~~~

If Nginx is managed by systemd and configuration review is complete:

~~~bash
sudo systemctl reload nginx
~~~

Test each policy, keeping the right `Host` to select the virtual host:

~~~bash
curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/keep?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/append?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/replace?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/drop?tag=a'
~~~

For `return`, no backend is needed to inspect the `Location` header:

~~~bash
curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/redirect-keep?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/redirect-replace?tag=a'

curl -i -H 'Host: rewrite.example.test' \
  'http://127.0.0.1:8080/redirect-drop?tag=a'
~~~

By default `curl` does not follow redirects unless `-L` is added. This is very helpful: learners see the status and `Location` of the first request. Enable `-L` only when testing the entire redirect chain; set `--max-redirs` to avoid loops.

The sample outputs illustrate the preserved path/query; Nginx may emit an absolute `Location` depending on `absolute_redirect`, `server_name_in_redirect`, and `port_in_redirect` settings.

## 7. `rewrite`, `proxy_pass`, and changing the URI before reaching the backend

### 7.1. Trailing `/` on `proxy_pass` changes the path, not automatically stripping query

Suppose:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Client calls `/api/users?active=1`. In a normal prefix location without rewrites, Nginx replaces the `/api/` prefix with `/` and forwards:

~~~text
Public URL: /api/users?active=1
Backend:    /users?active=1
~~~

The trailing `/` on the `proxy_pass` URL dictates **how the path part is replaced**; it does not mean the query is dropped. Do not confuse this with `?` in a `rewrite` replacement.

If instead:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

then the proxy has no URI part; in simple cases, the backend receives `/api/users?active=1`.

### 7.2. Rewrite changes query then proxies

Example:

~~~nginx
location /catalog/ {
    rewrite ^/catalog/(.*)$ /items/$1?view=compact? break;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Client calls:

~~~text
/catalog/book?sort=price&page=2
~~~

The `rewrite` rule changes the internal URI and **overwrites** the query:

~~~text
/items/book?view=compact
~~~

`break` stops processing rewrite directives in the current context and continues handling the request in the active location; `proxy_pass` here has **no URI part**, so the backend receives the modified URI. This is an explicit way to control both path and query before proxying.

**`last` vs. `break`:**

- `last`: re-searches for a location with the new URI. If another location has further rewrites, a rewrite chain or loop can occur.
- `break`: keeps the current processing location, does not re-select a location just because of this rewrite; suited for continuing directly to this location's `proxy_pass`.

When a URI is changed with `rewrite ... break`, pairing it with `proxy_pass` **having a URI part** follows special rules: the URI part of `proxy_pass` may be ignored so the rewritten URI is used. Avoid relying on normal prefix substitution in that situation; if you intentionally changed the path via rewrite, use `proxy_pass` without a URI and check the actual URI at the backend.

### 7.3. Use `return` when the target is a new public URL

To redirect an old URL to a new HTTPS site while keeping the query:

~~~nginx
location = /old-search {
    return 301 https://www.example.test/search$is_args$args;
}
~~~

To redirect while **dropping the query**:

~~~nginx
location = /old-search {
    return 301 https://www.example.test/search;
}
~~~

To keep only a new query:

~~~nginx
location = /old-search {
    return 301 https://www.example.test/search?source=legacy;
}
~~~

The blocks above are **three independent options**; do not declare three `location = /old-search` blocks together in the same `server`.

With HTTPS, the target hostname must have valid DNS and certificates. When redirecting hosts or enforcing HTTPS on an Nginx sitting behind a TLS-terminating CDN/load balancer, understand the request path to avoid redirect loops between edge and origin.

## 8. `try_files`, internal redirects, and query strings

Besides `rewrite`, Nginx can change URIs **internally** via `try_files`, `index`, `error_page`, or certain modules. A common example for apps using a front controller:

~~~nginx
location / {
    try_files $uri $uri/ /index.php?$query_string;
}
~~~

Here Nginx tries the file/directory from the URI first; if missing, it transfers internally to `/index.php` and passes the existing query via `$query_string`. Once transferred, the application can use that query to serve content.

A form with a new query:

~~~nginx
location / {
    try_files $uri $uri/ /index.php?route=default&$args;
}
~~~

This form only makes sense if the backend understands `route=default` and you accept appending the existing query. Do not assume the query string on a `try_files` fallback follows the same special trailing-`?` rule as `rewrite`; **each directive has its own syntax and mechanics**.

These snippets illustrate only fallback routing; a real PHP system needs proper FastCGI configuration and execution controls. Do not route every request to PHP based solely on simplified examples, especially where upload security or directory traversal concerns exist.

## 9. Queries are application data, not just raw substrings

### 9.1. Duplicate parameters and parameter order

Example:

~~~text
/search?tag=nginx&tag=proxy&sort=desc
~~~

App A may treat the two `tag` keys as a list; App B may take only the first or last `tag`; WAF filters and caches may interpret them differently. When rewriting:

~~~nginx
rewrite ^/legacy-search$ /search?tag=nginx last;
~~~

request `/legacy-search?tag=proxy` can become `/search?tag=nginx&tag=proxy`. That is a real duplicate key. Specify clearly:

- Is a parameter allowed to appear multiple times?
- If not, which value wins and at **which layer** is it resolved?
- Does the cache key distinguish order or duplicate values?
- Do the backend, auth layers, WAF, and CDN interpret them identically?

If complex normalization is needed, it should usually happen in the application or a URL processing layer with a proper parser rather than trying to build it all using string-concatenating regex rules in Nginx.

### 9.2. Percent-encoding, plus signs, and empty queries

The following URLs can differ in interpretation:

~~~text
/search?q=a+b
/search?q=a%20b
/search?q=a%2Bb
/search?q=a%26b
~~~

A plus sign can represent a space in form URL encoding; `%2B` represents a literal plus via percent-encoding. `%26` is a literal `&` **inside a parameter value**, not a parameter delimiter. Splitting queries manually by naive string cutting or inconsistent decoding can alter routes and signatures.

`$args` provides the query string in its current form inside Nginx; it **does not replace a full URL parser, validator, and encoder**.

### 9.3. Stripping queries to protect data: right purpose, right place

When redirecting from an old URL containing `token` to a public endpoint, you may want to drop the query:

~~~nginx
location = /legacy-callback {
    return 302 /login;
}
~~~

This prevents the old token from appearing in the destination URL `/login`; however, the token was **already present in the initial request**, potentially in Nginx logs, CDN logs, or the `Referrer` under certain conditions. Stripping the query on redirect does not mean the data was never recorded.

Put tokens in appropriate headers/cookies or use dedicated authentication flows whenever possible, configure logging deliberately, and limit the lifetime of sensitive credentials.

### 9.4. Avoiding open redirects and host injection

Do not construct redirect URLs from an arbitrary client-supplied host when there is a fixed canonical domain:

~~~nginx
# Do not use if the goal is redirecting to a fixed host.
return 301 https://$http_host$request_uri;
~~~

If the `Host` header is controlled or improperly filtered, the response can redirect to an unintended hostname. When canonicalizing, use a fixed, verified hostname:

~~~nginx
return 301 https://app.example.test$request_uri;
~~~

Every redirect rule must also be checked for loops: if the target host also redirects back to the source host, clients may never reach content.

## 10. Impact on HTTP methods, HTTPS, caching, WebSocket, and gRPC

### 10.1. 301/302 redirects differ from internal rewrites for POST

`rewrite ... last` or `break` continues processing the **same request** inside Nginx; it does not make the client issue a new GET request. Conversely, `return 301` or `return 302` can cause some clients to switch POST to GET when following the redirect.

| Redirect code | Semantics | Impact on POST/body |
|---|---|---|
| 301 | Permanent | Some clients convert POST to GET |
| 302 | Temporary | Some clients convert POST to GET |
| 307 | Temporary | Requires preserving method and body per standard semantics |
| 308 | Permanent | Requires preserving method and body per standard semantics |

For APIs with POST/PUT, do not assume clients will automatically follow 301/302 while keeping the payload. If method-preserving redirects are genuinely required, evaluate 307/308 with supported clients; usually it is simpler to update clients to call the right endpoint directly.

### 10.2. Cache keys and queries

Suppose two requests:

~~~text
/items?sort=asc
/items?sort=desc
~~~

If `sort` affects content and Nginx strips the query before proxying or the cache uses a key that ignores `sort`, users can receive wrong data. Conversely, keeping marketing parameters that do not affect content in the cache key reduces hit ratio and inflates storage.

Evaluate together:

- Which query parameters affect backend content?
- Which URI/query does `proxy_cache_key` use—before or after rewrite?
- Is any personal, session, or authenticated data being cached?
- Do the CDN and Nginx normalize queries using the same policy?

In Nginx, a common cache key uses `$request_uri` and therefore includes the original query, whereas `$uri$is_args$args` expresses the **current** URI and query. Do not change cache keys without testing HIT/MISS behavior, user partitioning, and response header compatibility.

### 10.3. WebSocket and gRPC

WebSocket uses an upgrade handshake and bidirectional connection; gRPC has its own path/method structure over HTTP/2. An external 301/302 redirect from a rewrite rule can prevent clients from connecting, even when regular browser GETs work.

If Nginx acts as a reverse proxy for WebSocket/gRPC:

- Prefer configuring clients to call the exact path and hostname directly.
- Use internal rewrites or protocol-aware routing rules when needed, verifying methods, headers, paths, and timeouts.
- Do not assume adding/stripping queries is harmless for authentication, routing, tracing, or request metadata.
- For `grpc_pass`, verify gRPC method paths and statuses/trailers using a real gRPC client rather than just `curl -I`.

### 10.4. TLS termination and `X-Forwarded-Proto`

If Nginx sits behind a TLS-terminating CDN, Nginx may see `$scheme=http` even though the external client uses HTTPS. When generating redirect URLs, do not infer the public scheme solely from `$scheme` in multi-proxy topologies. Place redirect rules at the edge or use information passed across a clearly defined trust boundary. Do not blindly trust `X-Forwarded-Proto` from external clients.

## 11. Systematic observation, diagnostics, and testing

### 11.1. Controlled path and query logging

In a test environment, you can observe pre-/post-rewrite values:

~~~nginx
http {
    log_format uri_lab
        'method=$request_method raw="$request_uri" '
        'current_uri="$uri" args="$args" '
        'status=$status upstream="$upstream_addr" '
        'location="$sent_http_location" rt=$request_time';

    access_log /var/log/nginx/uri-lab.log uri_lab;

    # Declare server blocks or include server files here.
}
~~~

This is a **structural snippet** to add to an existing `http` block; do not nest `http` inside `http`. Nginx writes variable values when the log entry is generated; `$uri`/`$args` can reflect post-rewrite state, while `$request_uri` remains the original URI.

**Do not copy this verbose log format verbatim to production** if queries contain tokens, emails, private data, or auth parameters. Collect only necessary fields, protect file permissions, and limit log retention.

### 11.2. Matrix-based testing

| Test group | Sample request | Result to observe |
|---|---|---|
| No query | `/keep` | Backend `/target`, no unexpected `?` |
| Preserve query | `/keep?x=1&y=2` | Backend `/target?x=1&y=2` |
| Append query | `/append?x=1` | Backend `/target?source=nginx&x=1` |
| Duplicate parameter | `/append?source=user` | Backend may receive two `source` parameters |
| Overwrite query | `/replace?x=1` | Backend receives only `source=nginx` |
| Strip query | `/drop?x=1` | Backend `/target` |
| Redirect keeping query | `/redirect-keep?x=1` | HTTP 302, `Location` header includes `x=1` |
| Redirect dropping query | `/redirect-drop?x=1` | HTTP 302, `Location` no longer has `x=1` |
| Encoded query | `/keep?q=a%26b` | Backend receives appropriately represented query |
| POST | `POST /redirect-keep?x=1` | Check whether client follows redirect and whether method/body change |

### 11.3. When `nginx -t` passes but routing is wrong

`nginx -t` validates syntax, not what content the backend receives. When encountering 404/502 errors or broken search data, diagnose in order:

1. Run `nginx -T` to confirm the exact `server`, `location`, and all loaded `rewrite`/`return` rules; remember output may contain secrets.
2. Send representative requests without enabling `curl -L` first when investigating redirects.
3. Compare `$request_uri` (original), `$uri`/`$args` (current), status, and `Location`.
4. If proxying, check backend logs or an echo endpoint to see the **actual method, path, and query received**.
5. Check whether caching, auth, rate limiting, or a CDN altered behavior.
6. If multiple rewrites exist, check `last`/`break` and location matching order to spot loops or unintended query overwrites.

In staging, consider enabling `rewrite_log on;` with `error_log` at `notice` level to observe rewrite activity. Enable it selectively, as detailed logs increase volume and can record sensitive URIs.

### 11.4. Troubleshooting and fix table

| Symptom | Possibility | Remediation |
|---|---|---|
| Parameter appears twice | `rewrite` adds a new query without trailing `?` | Put trailing `?` on replacement if overwriting is intended |
| Query disappears | `rewrite ...?` or `return` failed to append `$args` | Pick a query preservation policy and fix the rule |
| New URL has stray `?` | Concatenated `?$args` when query was empty | Use `$is_args$args` |
| Redirects to right host but old path | Used `$request_uri` when a new path was needed | Combine fixed target path + desired query |
| Backend receives different path | Trailing `/` on `proxy_pass`, `rewrite`, `last`/`break` | Trace path at backend and effective config |
| Request falls into wrong location | Prefix/regex/location matching | Use `nginx -T` and check specific request path |
| Query changes after internal redirect | Multiple rewrite phases or another directive altered args | Log current variables and trace processing chain |
| GET works while POST fails | Client fails to follow redirect or converts method | Try 307/308 or update client URL |
| Cache serves stale/wrong data | Cache key omits query that affects content | Test query variants and auth handling |
| Post-deploy behavior differs from staging | Different binary/modules, CDN, TLS, config includes | Compare environments and reload process |

## 12. Applied exercises

### Exercise 1 — Preserve query while changing path

Client sends `GET /v1/orders?id=10&lang=vi`. Requirement: rewrite internally to `/v2/orders?id=10&lang=vi`, without returning 3xx to the client.

**Suggested answer:**

~~~nginx
rewrite ^/v1/orders$ /v2/orders last;
~~~

Because replacement has no new query, the old query is preserved. An appropriate location/backend must exist to handle `/v2/orders`.

### Exercise 2 — Append `source` and spot duplicates

Client sends `/old?q=nginx&source=mobile`, rule:

~~~nginx
rewrite ^/old$ /search?source=migration last;
~~~

**Question:** What is the final query and what is the risk?

**Suggested answer:** `source=migration&q=nginx&source=mobile`, containing two `source` values. Backends may parse this differently depending on parser. If `source` must always be `migration`, put a trailing `?` on the replacement and handle retaining individual needed parameters in the application layer.

### Exercise 3 — Replace the entire query and strip the query

From `/legacy/list?page=3&sort=price`, write two separate rules:

1. To `/items?view=compact`.
2. To `/items` with no query left.

**Suggested answer:**

~~~nginx
# Option 1
rewrite ^/legacy/list$ /items?view=compact? last;

# Option 2, used instead of Option 1
rewrite ^/legacy/list$ /items? last;
~~~

These are **mutually exclusive** options; do not stack them on the same route. The trailing question mark in the replacement governs dropping the original query.

### Exercise 4 — Preserve query in a 301 redirect

User calls `http://old.example.test/docs/intro?lang=vi`; want to redirect to `https://new.example.test/guide/intro?lang=vi` and return 301.

**Hint:**

~~~nginx
location = /docs/intro {
    return 301 https://new.example.test/guide/intro$is_args$args;
}
~~~

DNS/TLS for the target hostname must work, and HTTPS on the source hostname (if HTTPS requests arrive there) also needs a valid certificate before returning the redirect.

### Exercise 5 — Check rewrite paired with `proxy_pass`

Configuration:

~~~nginx
location /catalog/ {
    rewrite ^/catalog/(.*)$ /items/$1?view=grid? break;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Which path and query will the backend receive for `GET /catalog/42?sort=new`?

**Suggested answer:** `/items/42?view=grid` in standard cases. The trailing `?` dropped `sort=new`; `break` kept processing inside the location containing `proxy_pass`. If the backend needs `sort`, design a different rule.

### Exercise 6 — Analyze two query variables

In a rewrite chain, `/old?x=1` is internally rewritten to `/new?y=2`. A later location uses:

~~~nginx
return 302 https://canonical.example.test$request_uri;
~~~

**Question:** Does `Location` contain query `x=1` or `y=2`?

**Suggested answer:** `$request_uri` uses the original URI, so the URL contains `/old?x=1`. If you want the canonical URL built from the current URI/query, construct the URL from `$uri$is_args$args` or a fixed target path plus those variables.

### Exercise 7 — Design an API policy

An old API accepts `/v1/submit?token=...` via POST; the new API takes the token in a header and must not forward the query. Propose how to handle this at the reverse proxy.

**Hint:** Do not automatically use `301` to redirect POST and carry the query to a new host. Prefer updating clients to call the new endpoint directly, migrating tokens to a backend-supported auth mechanism, and limiting token logging. If internal routing is needed, use a rewrite that deliberately strips the query, ensure the backend receives credentials over the new channel, and test method/body, access policies, caching, and logging before deployment.

## 13. Takeaways

- A URI consists of **path** and **query**. `$request_uri` is the original URI, while `$uri` and `$args` show the current URI/query state after processing steps.
- In `rewrite`, a replacement without a new query normally **preserves the original query**; if replacement has a new query, the old query **is appended** unless replacement ends with `?`.
- `rewrite ... /new?fixed=1? last;` **overwrites the query** to `fixed=1`; `rewrite ... /new? last;` **strips the query**.
- In `return`, preserving the query requires **explicitly writing** `$is_args$args` or using `$request_uri` when keeping both original path and query; do not expect Nginx to auto-append the old query.
- `last` searches for a location again, `break` keeps the current location, while `return`/3xx redirects make the client issue a new request if it follows.
- `proxy_pass` with a URI part alters paths under its own rules; do not confuse `/` in `proxy_pass` with `?` in `rewrite`.
- Queries can carry sensitive data, duplicate keys, and percent-encoded values. Align behavior across proxy, cache, backend, auth, and logging.
- Always run `nginx -t`, then test cases with/without queries, duplicate queries, POST, redirects, and actual URIs received by the backend; **valid syntax does not prove rewrite results are right**.

Good rewrite design starts from a mapping table of **URI before → URI after → query policy**. When each case is documented and verified with real requests, changing routes for virtual hosts, reverse proxies, and backends becomes easier to operate while preventing dropped parameters or unintended data leaks.
