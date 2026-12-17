# Difference Between Original URI, Normalized URI, and Post-Rewrite URI in Nginx

## 1. Why Can One Request Have Multiple URIs?

In Nginx, the URI that the client **originally sends**, the URI **normalized for location matching**, and the URI **being processed after a rewrite or internal redirect** can differ. Distinguishing these three states helps avoid misconfiguring file paths, forwarding wrong API routes, creating redirect loops, or applying access control and caching in the wrong place.

For the **NETWORK_PROXY_NGINX** module, this knowledge is foundational when practicing web servers, virtual hosts, locations, upstreams, load balancing, reverse proxies, TLS/HTTPS, and advanced cases such as WebSocket, gRPC, caching, logging, rate limiting, or pre-backend diagnostics.

Suppose a client requests:

~~~http
GET /old/../catalog//items/42?lang=vi&view=full HTTP/1.1
Host: shop.example.test
~~~

You can picture three states:

| State | Example | Meaning |
| --- | --- | --- |
| **Original URI** | **/old/../catalog//items/42?lang=vi&view=full** | Request target received by Nginx, including path and query string. |
| **Normalized URI** | **/catalog/items/42** | Path normalized by Nginx, used during location matching (assuming **merge_slashes on**). |
| **Post-transfer URI** | For example **/products/42** | Current path if configuration **rewrite**, **try_files**, or internal redirect mechanisms move the request to another URI. |

**Note:** the example above illustrates Nginx-side behavior when receiving that exact request target; browsers, clients, or upstream proxies in front may normalize URLs before sending. The third state **occurs only if configuration requests it**. Not every request undergoes a rewrite or internal redirect.

After this lesson, you will be able to explain how **$request_uri** differs from **$uri**, predict the selected location, control query strings, and know which URI reaches the backend after **proxy_pass**.

## 2. From URL to the Components Nginx Reads

Look at the full URL:

~~~text
https://api.example.test:443/v1/../catalog//items?id=42&lang=vi#reviews
~~~

Components:

| Component | Value | Key Point to Remember |
| --- | --- | --- |
| Scheme | **https** | Relates to the protocol the client uses. |
| Host and port | **api.example.test:443** | Contributes to virtual host selection together with the listening socket. |
| Original path | **/v1/../catalog//items** | Requested path portion. |
| Query | **id=42&lang=vi** | Request parameters; does not directly participate in location matching. |
| Fragment | **reviews** | Processed on the client side; normally not sent to Nginx in an HTTP request. |

In HTTP/1.1 origin-form, the request line normally contains **path and query**, without scheme, host, or fragment:

~~~http
GET /v1/../catalog//items?id=42&lang=vi HTTP/1.1
Host: api.example.test
~~~

With HTTP/2 or HTTP/3, path and query typically sit in the **:path** pseudo-header. Wire representation differs, yet the concepts of original URI, normalized URI, and current URI remain meaningful during Nginx processing.

**The query string is not part of the URI path used to choose a location.** Two requests **/catalog/items?id=42** and **/catalog/items?id=43** normally select the same location, though the application or cache may return different content.

## 3. Three URI States in the Request Lifecycle

~~~mermaid
flowchart TD
    A["Client sends path + query"]
    B["Nginx receives original URI<br/>$request_uri"]
    C["Nginx normalizes path<br/>initial $uri"]
    D["Select virtual host and location"]
    E{"Processing config"}
    F["URI unchanged<br/>file / proxy / return"]
    G["rewrite / try_files / index<br/>internal redirect"]
    H["Current URI updated<br/>new $uri"]
    I["May re-select location"]
    J["Return response or forward upstream"]
    A --> B --> C --> D --> E
    E --> F --> J
    E --> G --> H --> I --> D
~~~

**State 1 – Original URI:** Nginx keeps the original request-target data. The HTTP variable **$request_uri** describes the original request URI with arguments. In normal scenarios, internal rewrites do not change this value.

**State 2 – Normalized URI:** Nginx normalizes the path portion for internal operations, especially location selection. The **$uri** variable (also aliased as **$document_uri**) represents the *current* processed URI path; on the initial match pass it normally corresponds to the normalized path.

**State 3 – Post-transfer URI:** After **rewrite**, **try_files**, **index**, **error_page**, or other internal redirects, **$uri** can change. Some transfer types trigger a new location lookup, while others continue inside the old location. The URI sent to the backend can differ still further, depending on **proxy_pass** and configuration.

Points to distinguish: **$request_uri** describes the original request; **$uri** describes the current URI state; **the URI the backend receives** is the result of forwarding rules. No single variable always substitutes for all three meanings.

## 4. Important Nginx Variables

| Variable | Content | Can Change During Internal Processing? |
| --- | --- | --- |
| **$request_uri** | Original request URI, including path and query string. | Normally preserved. |
| **$uri** | Currently processed URI path, normalized. | Can change via rewrite/internal redirect. |
| **$document_uri** | Alias for **$uri**. | Same behavior as **$uri**. |
| **$args** | Current query string, excluding **?**. | Can change if config modifies query. |
| **$query_string** | Equivalent to **$args**. | Same behavior as **$args**. |
| **$arg_lang** | Value of query parameter named **lang**, if present. | Depends on current query. |
| **$is_args** | **?** when current query is non-empty, otherwise empty string. | Depends on current query. |
| **$request_filename** | File path Nginx computes from current URI and active root/alias. | Can change when URI/location/root changes. |
| **$document_root** | Active root/alias value applied. | Depends on current location config. |
| **$upstream_addr** | Actual upstream address tried when proxying to backend. | Meaningful only when upstream activity occurs. |

Suppose Nginx receives:

~~~http
GET /catalog/items?id=42&lang=vi HTTP/1.1
Host: api.example.test
~~~

If no rewrite/internal redirect has altered the URI or query, the values are usually:

~~~text
$request_uri   /catalog/items?id=42&lang=vi
$uri           /catalog/items
$args          id=42&lang=vi
$arg_lang      vi
$is_args       ?
~~~

When rewriting the path to **/products/items** while preserving the query:

~~~text
$request_uri   /catalog/items?id=42&lang=vi
$uri           /products/items
$args          id=42&lang=vi
~~~

Do not use **$request_uri** to infer the *current* location if the request underwent an internal redirect. Conversely, if you need to preserve the client-sent URI for tracing, logging only **$uri** in access logs can lose the original context.

## 5. How Is a URI Normalized?

When deciding a location, Nginx uses the normalized URI path. Operations involved can include:

1. Decoding **%XX** escape sequences in the URI according to processing rules.
2. Resolving **.** and **..** path segments.
3. Collapsing consecutive **/** slashes into a single slash when **merge_slashes** is enabled (usually the default).

Illustrative examples:

| Path Nginx Receives | Normalized Path Commonly Used for Location Selection | Condition |
| --- | --- | --- |
| **/docs/./intro.html** | **/docs/intro.html** | Resolves **.** segment. |
| **/docs/v1/../intro.html** | **/docs/intro.html** | Resolves **..** segment. |
| **/api//v1///users** | **/api/v1/users** | **merge_slashes on**. |
| **/items/%41BC** | **/items/ABC** | Character **%41** represents **A**. |
| **/catalog/items?lang=vi** | **/catalog/items** | Query stripped from path during location selection. |

Not every encoded sequence or request-target is valid. Nginx may reject syntactically invalid or abnormal requests; do not assume every URL transforms according to the table. Outcomes also depend on whether a client/proxy already processed the path before Nginx received it.

### 5.1. Why Does `merge_slashes` Affect Locations?

~~~nginx
http {
    merge_slashes on;

    server {
        listen 8080;

        location /api/ {
            return 200 "api";
        }

        location / {
            return 200 "fallback";
        }
    }
}
~~~

With **merge_slashes on**, a request with path **/api//users** is normally normalized to **/api/users**, matching **location /api/**. For URLs with multiple slashes—especially when locations protect paths or forward to backends—understand the normalization rules and verify real behavior.

Do not disable **merge_slashes** merely to "keep the URL verbatim" without reviewing impacts on routing, access permissions, and upstreams. Cases requiring a verbatim request-target must be explicitly designed at the forwarding layer and tested.

### 5.2. Testing Exact Request Paths

Some HTTP clients automatically strip **.** and **..** before sending. To test paths not yet normalized by the client in a lab environment, curl provides:

~~~bash
curl --path-as-is -i \
  -H 'Host: demo.example.test' \
  'http://127.0.0.1:8080/docs/./v1/../intro.html'
~~~

**--path-as-is** tells curl to keep path segments it would otherwise normalize; it is not a flag disabling Nginx normalization. Inspect actual requests and logs rather than drawing conclusions from the URL printed in the terminal.

## 6. Location Is Selected by Normalized URI Path

Nginx selects an HTTP **server** from the listening address/port and host name, and then selects a **location** by the current URI path. Standard algorithm at the same location level:

1. **location = /path** takes priority immediately if matched exactly.
2. Otherwise, pick the **longest prefix** matching.
3. If the longest prefix has **^~**, do not test same-level regexes.
4. Otherwise, test regex locations in declaration order; the first matching regex is selected.
5. If no regex matches, use the longest prefix.

Example:

~~~nginx
server {
    listen 8080;
    server_name demo.example.test;

    location = /health {
        return 200 "exact";
    }

    location ^~ /static/ {
        return 200 "static prefix";
    }

    location /api/ {
        return 200 "api prefix";
    }

    location ~* \.png$ {
        return 200 "image regex";
    }

    location / {
        return 200 "fallback";
    }
}
~~~

| Request Target | URI Path Used for Matching | Winning Location | Why |
| --- | --- | --- | --- |
| **/health?verbose=1** | /health | **= /health** | Query does not participate in selection. |
| **/static//logo.png** | /static/logo.png | **^~ /static/** | Normalized; priority prefix wins. |
| **/api/users?page=2** | /api/users | **/api/** | Longest prefix not overridden by another regex. |
| **/api/photo.png?size=64** | /api/photo.png | **~* \.png$** | Regex matches and /api/ lacks ^~. |
| **/docs/../health** | /health | **= /health** | .. segment resolved. |

The table assumes **merge_slashes on** and requests sent verbatim to Nginx. Nested location configurations or named locations have additional rules; you do not need them to see that location matching depends on the **current normalized URI**, not the raw **$request_uri** string.

## 7. Rewrite Changes the Current URI and Can Re-Select Location

**rewrite** from the rewrite module uses regular expressions to modify the URI being processed. Two commonly used flags are:

- **last**: stops processing the current rewrite directive set and starts **a new location search pass** for the changed URI.
- **break**: stops processing rewrite directives in the current set while **continuing in the currently executing location configuration**, without triggering a new location search just from this flag.

### 7.1. `rewrite ... last`

~~~nginx
server {
    listen 8080;
    server_name demo.example.test;
    root /srv/www;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /docs/$1 last;
    }

    location /docs/ {
        try_files $uri =404;
    }
}
~~~

Client sends:

~~~http
GET /legacy/guide.html?lang=vi HTTP/1.1
Host: demo.example.test
~~~

Sequence:

1. **$request_uri** holds **/legacy/guide.html?lang=vi**.
2. Initial **$uri** is **/legacy/guide.html**; Nginx selects location **/legacy/**.
3. Rewrite changes URI path to **/docs/guide.html**.
4. Flag **last** instructs Nginx to select a location again; location **/docs/** is selected.
5. If the file exists and permissions are valid, **try_files** allows serving **/srv/www/docs/guide.html**.
6. Query **lang=vi** is usually kept when the rewrite replacement has no new query part and does not request dropping the query.

Afterward:

~~~text
$request_uri = /legacy/guide.html?lang=vi
$uri         = /docs/guide.html
$args        = lang=vi
~~~

Even though the client may still see URL **/legacy/guide.html?lang=vi**, Nginx uses the new path to look up the file. This is an **internal redirect**, unlike a 301/302 redirect that causes the client to send a new request.

### 7.2. `rewrite ... break`

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name demo.example.test;

        location /public-api/ {
            rewrite ^/public-api/(.*)$ /internal/$1 break;

            proxy_set_header Host $host;
            proxy_pass http://app_pool;
        }
    }
}
~~~

With request **/public-api/users?id=42**, the current URI becomes **/internal/users**, yet Nginx continues processing inside location **/public-api/**. When **proxy_pass** contains no URI part and the request URI was modified, Nginx forwards the modified URI per proxy rules. In this simple scenario, the backend receives path **/internal/users?id=42**.

If you replace **break** with **last**, Nginx searches for a new location for **/internal/users**; without a matching proxy location, the request can hit another branch and return 404. That is why choosing **last/break** must consider the full location tree, not just the replacement string.

### 7.3. Query String in Rewrite

In rewrite, the replacement can contain **?**:

~~~nginx
location /search-old {
    # Add new parameter. Normally original query is still appended.
    rewrite ^/search-old$ /search?source=legacy last;
}
~~~

A client calling **/search-old?q=nginx** typically produces the post-rewrite URI:

~~~text
Current path:    /search
Current query:   source=legacy&q=nginx
Original URI:    /search-old?q=nginx
~~~

To **avoid appending the original query**, place a trailing **?** at the end of the replacement:

~~~nginx
location /search-clean {
    rewrite ^/search-clean$ /search?source=clean? last;
}
~~~

Then the post-rewrite query is **source=clean** instead of automatically appending the prior request's query. This is syntax specific to the rewrite directive; do not apply this question-mark rule arbitrarily to other directives.

**Checkpoint:** path and query are two independent parts. Rewrite can change the path, the query, or both, while **$request_uri** still records the initial request target.

## 8. Internal Redirects from try_files, index, and error_page

**rewrite** is not the only directive that can change the current URI and make Nginx search for a location again.

### 8.1. `try_files`: Check Files, Then Fall Back

~~~nginx
server {
    listen 8080;
    root /srv/spa;

    location / {
        try_files $uri $uri/ /index.html?$args;
    }
}
~~~

If a client sends **/dashboard/settings?theme=dark** without a matching file or directory:

1. Nginx tries looking up a file at **$uri** and directory at **$uri/** in the current context.
2. Finding neither, it performs an internal redirect to the final URI **/index.html** with the corresponding query explicitly passed via **?$args**.
3. Nginx can re-select a location for **/index.html** and serve **/srv/spa/index.html**.
4. The client still sees the original URL; browser-side SPA routing can read **/dashboard/settings** to render the appropriate view.

When the log is written at the end of the request, **$request_uri** can be **/dashboard/settings?theme=dark**, while **$uri** can be **/index.html**. **try_files** does not necessarily change the URI if a file candidate exists: it is essential to distinguish **looking up files in the current context** from **redirecting to the final URI**.

### 8.2. `index`: Directory Path Leading to an Index File

~~~nginx
server {
    listen 8080;
    root /srv/www;
    index index.html;

    location /docs/ {
        # Directives handling directories and files.
    }
}
~~~

With **GET /docs/**, if **/srv/www/docs/index.html** exists, the index module can generate an internal redirect to **/docs/index.html**. That URI may then undergo location matching again, so an **.html** regex location or exact location can take part in handling the final request.

Do not assume **/docs/** and **/docs/index.html** are always handled by the same location or the same policy.

### 8.3. `error_page`: Transferring Handling When an Error Occurs

~~~nginx
server {
    listen 8080;
    root /srv/www;

    error_page 404 /errors/not-found.html;

    location /files/ {
        try_files $uri =404;
    }

    location = /errors/not-found.html {
        internal;
    }
}
~~~

When **/files/missing.pdf** does not exist, Nginx can perform an internal redirect to **/errors/not-found.html** to generate the error body. **$request_uri** still represents the original URI; **$uri** during error-page serving can be the error page's URI.

The **internal** directive restricts direct client access to this location; it still permits internal redirects from error_page or supported mechanisms. error_page configuration can alter how content or status codes are returned depending on syntax; here it illustrates transferring to an error page with status 404.

### 8.4. Named Location: Switching Branch Without Changing URI Path

~~~nginx
http {
    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        root /srv/www;

        location / {
            try_files $uri @app;
        }

        location @app {
            proxy_pass http://app_pool;
        }
    }
}
~~~

When the file does not exist, **try_files** transfers processing to named location **@app**. **@app** is an **internal configuration routing name**, not a URI sent by the client. Unlike redirecting to a new URI like **/index.html**, transferring to a named location normally preserves the current URI and query; what changes is the set of directives handling the request.

Do not use **proxy_pass** with a replacement URI part inside a named location because Nginx has no ordinary location prefix to determine what to replace. Using **proxy_pass http://app_pool;** (with no trailing URI) matches the goal of preserving the request URI.

## 9. URI Received by Upstream: A Separate Layer from `$uri`

Nginx can select the right location yet send the backend a different path from what the client called, depending on **proxy_pass**.

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        # No trailing URI part after upstream name.
        location /api/ {
            proxy_pass http://api_pool;
        }

        # Trailing "/" URI at the end.
        location /gateway/ {
            proxy_pass http://api_pool/;
        }
    }
}
~~~

For non-rewritten requests and prefix locations:

| Client Sends | Location | proxy_pass | Backend Normally Receives |
| --- | --- | --- | --- |
| **/api/users?active=1** | /api/ | **http://api_pool** | **/api/users?active=1** |
| **/api/v1/orders/7** | /api/ | **http://api_pool** | **/api/v1/orders/7** |
| **/gateway/users?active=1** | /gateway/ | **http://api_pool/** | **/users?active=1** |
| **/gateway/v1/orders/7** | /gateway/ | **http://api_pool/** | **/v1/orders/7** |

**proxy_pass without a URI part** typically forwards the original request URI if the URI has not been modified. If the URI was modified by a rewrite/internal redirect, Nginx may forward the modified URI in normalized form.

**proxy_pass with a URI part** in a prefix location replaces the normalized URI segment matching the location with the URI in the proxy_pass target. Thus **/gateway/users** usually becomes **/users** when there is a trailing **/**. The query string is preserved in the standard table scenarios.

### Case Where Normalized URI and Upstream URI Differ

Suppose a client sends a request with path **/gateway//users?lang=vi**, Nginx has **merge_slashes on**, and uses:

~~~nginx
location /gateway/ {
    proxy_pass http://api_pool/;
}
~~~

Nginx can match the normalized path **/gateway/users**, and then forward **/users?lang=vi** to the backend. The original request and the path the backend receives differ because **both normalization and `proxy_pass` prefix replacement** occurred.

Do not apply the table's reasoning mechanically when using **regex locations**, **named locations**, **variables in `proxy_pass`**, or **`rewrite ... break`**. Some cases prohibit putting a URI part in proxy_pass; others have distinct URI replacement rules. When a backend reports 404, inspect **the actual path the backend receives** before modifying location matching.

### 9.1. Reverse Proxy, WebSocket, and gRPC

Path principles remain important beyond ordinary HTTP APIs:

- **WebSocket:** the initial handshake request carries a URI. Location and proxy_pass decide the handshake target; after upgrading the connection, the data stream is no longer a sequence of normal HTTP requests for Nginx to re-select locations.
- **gRPC:** methods are represented in HTTP/2 **:path**, e.g., **/package.Service/Method**. Incorrect forwarding or routing can cause the backend not to find the method, even when TLS/HTTP/2 connectivity works.
- **Cache:** if a key inappropriately uses the original URI, current URI, or forwarded URI, requests that ought to differ may share a cache object, or identical content may be stored as multiple entries.

Do not assume HTTP proxy directives handle URIs identically to **grpc_pass**; consult the respective module documentation when designing gRPC routing.

## 10. Tracing with Logs: Knowing Which Variable Is Evaluated When

An easy source of misunderstanding: **access logs are usually written when the request completes**, so the logged **$uri** value may already be the final URI after multiple processing steps. Logs do not automatically show each intermediate step.

Illustrative log configuration:

~~~nginx
http {
    log_format uri_trace
        'host="$host" request="$request" '
        'request_uri="$request_uri" current_uri="$uri" '
        'args="$args" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'request_time=$request_time upstream_time="$upstream_response_time"';

    access_log /var/log/nginx/uri-trace.log uri_trace;

    server {
        listen 8080;
        server_name trace.example.test;
        root /srv/www;

        location /old/ {
            rewrite ^/old/(.*)$ /new/$1 last;
        }

        location /new/ {
            try_files $uri =404;
        }
    }
}
~~~

With **/old/guide.html?lang=vi**, a log line after the request can show:

~~~text
request_uri="/old/guide.html?lang=vi"
current_uri="/new/guide.html"
args="lang=vi"
~~~

Looking only at **current_uri**, it is easy to assume the client requested **/new/guide.html** directly. To reconstruct the original request, log **$request_uri** or **$request** alongside appropriate metadata.

### 10.1. Test Commands in the Lab Environment

~~~bash
# Check syntax and configuration resources before reloading.
sudo nginx -t

# View actually loaded configuration, including included files.
sudo nginx -T

# After nginx -t succeeds, reload when authorized.
sudo nginx -s reload

# Send URI to verify routing.
curl -i -H 'Host: trace.example.test' \
  'http://127.0.0.1:8080/old/guide.html?lang=vi'
~~~

**nginx -T** can display sensitive configuration contents; share only reviewed output. Log paths, sudo privileges, and service management tools vary across distributions or containers.

To observe the rewrite process in finer detail, in a test environment you can enable rewrite module logging and set error_log to an appropriate level:

~~~nginx
server {
    listen 8080;
    rewrite_log on;
    error_log /var/log/nginx/rewrite-debug.log notice;

    location /old/ {
        rewrite ^/old/(.*)$ /new/$1 last;
    }
}
~~~

Disable verbose logging after diagnosing to reduce log volume and avoid retaining unnecessary request data. For complex systems, external tracing/metrics tools and backend access logs also help confirm the final URI.

## 11. Security and Correctness When the URI Changes

URI discrepancies do not just create 404s. They also affect security mechanisms and correctness:

### 11.1. Access Rules Must Match the Final Handler

If a location uses **rewrite ... last** to jump to another location, the request is re-evaluated under the configuration of the subsequently selected location. Do not assume access control directives placed in the initial location still protect resources served from the final location.

Example to examine:

~~~nginx
server {
    listen 8080;

    location /private-old/ {
        rewrite ^/private-old/(.*)$ /private/$1 last;
    }

    location /private/ {
        auth_basic "Restricted";
        auth_basic_user_file /etc/nginx/.htpasswd;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

In this example, location **/private/** itself must apply appropriate protection because the request transferred there. When designing **allow/deny**, **auth_basic**, **limit_req**, **limit_conn**, caching, and access conditions, evaluate the real behavior of rewrite chains, internal redirects, and location selection.

### 11.2. Avoid Assuming Client-Sent Paths Are Safe

Patterns like **..**, repeated slashes, or **%XX** characters can make the normalized path differ from the raw string. If another component (backend, WAF, CDN) decodes/normalizes differently from Nginx, routing and access rules can be interpreted inconsistently.

When enforcing path-based authorization:

- Identify which URI is used as the check basis and at which layer.
- Ensure consistent policies between the reverse proxy and the application.
- Test encoded path variants, slashes, and requests passing through rewrites.
- Avoid directly concatenating client-input URIs into file paths without proper validation rules.

### 11.3. Cache Keys Must Reflect Response Variants

For example, requests **/items?lang=vi** and **/items?lang=en** can select the same location and the same **$uri = /items**, yet return content in different languages. If a custom cache key uses only **$uri**, both requests can unintentionally share one cached object.

When a URI is rewritten, decide whether the cache key should use the original URI, post-rewrite URI, or another logical identifier based on actual endpoint behavior. Also inspect cookies, authorization, varying headers, and bypass/no-store policies so private data is never cached by mistake.

## 12. Comprehensive Hands-On Exercise: Tracing All Three URI Types

Suppose Nginx sits in front of an HTTP backend at **127.0.0.1:3000**, serving a website and an API. Place the following test configuration in an environment where Nginx changes are allowed:

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format trace_uri
        'request_uri="$request_uri" uri="$uri" '
        'args="$args" upstream="$upstream_addr" status=$status';

    upstream app_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name lab.example.test;
        root /srv/lab;
        index index.html;
        access_log /var/log/nginx/trace-uri.log trace_uri;

        # Change path and search for a new location.
        location /old/ {
            rewrite ^/old/(.*)$ /docs/$1 last;
        }

        # Read file in docs directory if it exists.
        location /docs/ {
            try_files $uri =404;
        }

        # Redirect internally to a new URI when file is absent.
        location /app/ {
            try_files $uri /index.html?$args;
        }

        # Strip /api/ prefix before sending to backend.
        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://app_pool/;
        }

        # Use exact location, independent of query.
        location = /health {
            default_type text/plain;
            return 200 "ok";
        }
    }
}
~~~

Assume **/srv/lab/docs/guide.html** and **/srv/lab/index.html** exist, and no other location rules override them. Examine the results:

| Original Request | Initial URI Path | Post-Processing URI / Expected Target | Response Source |
| --- | --- | --- | --- |
| **/health?detail=1** | /health | /health | Nginx returns **ok** directly. |
| **/old/guide.html?lang=vi** | /old/guide.html | **/docs/guide.html** | File **/srv/lab/docs/guide.html** if present. |
| **/app/dashboard?theme=dark** | /app/dashboard | **/index.html** | File **/srv/lab/index.html** if fallback succeeds. |
| **/api/users?active=1** | /api/users | Backend receives **/users?active=1** | HTTP backend. |
| **/docs/guide.html?v=2** | /docs/guide.html | /docs/guide.html | Direct static file. |
| **/docs/missing.html** | /docs/missing.html | No file; ends with **404** | Nginx returns error. |

For the API request, the URI the backend receives differs from Nginx's current URI due to how **proxy_pass** is written; Nginx itself does not necessarily need a rewrite to change the prefix. For file requests, the query does not become part of the filename.

### 12.1. Testing

~~~bash
sudo nginx -t

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/health?detail=1'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/old/guide.html?lang=vi'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/app/dashboard?theme=dark'

curl -i -H 'Host: lab.example.test' \
  'http://127.0.0.1:8080/api/users?active=1'
~~~

Check the access log after the requests finish. If an outcome differs from your prediction, first inspect **nginx -T** to confirm the entire config, then distinguish wrong location, missing file, permissions, or backend-returned errors. For setups logging to stdout/stderr instead of files, read logs via your operational platform's mechanism.

### 12.2. Self-Check Questions

1. Why is **$request_uri** not always equal to **$uri** even before any rewrite?
2. Why does **/health?detail=1** still match **location = /health**?
3. After **rewrite ... last**, under what condition will Nginx search for a location again?
4. How does **rewrite ... break** differ from **last** when the location contains **proxy_pass**?
5. Why can **try_files $uri /index.html?$args** cause **$uri** in the access log to be **/index.html**?
6. When using **proxy_pass http://app_pool/** inside **location /api/**, what path does the backend receive for **/api/users?active=1**?
7. When transferring to **location @app**, does the name **@app** become a URI visible to the client?
8. If a cache key contains only **$uri**, what issue can occur for requests differing in query?
9. If a rewrite moves a request from a location with an ACL to another location, which access control policies must be reviewed?

## 13. Common Error Scenarios

| Symptom | Possible URI-Related Cause | How to Verify |
| --- | --- | --- |
| Client calls **/old/** yet log records **/new/** | **$uri** changed after rewrite or internal redirect. | Log both **$request_uri** and **$uri**. |
| Request enters wrong location despite similar-looking URL | Normalized URI differs from raw URI, or regex/prefix priority differs from expected. | Check **merge_slashes**, regexes, exact match, and actual request. |
| Backend returns 404 for **/api/users** | Wrong handling of keeping/stripping URI prefix in **proxy_pass**. | Inspect upstream access logs and both proxy_pass forms (with/without URI). |
| SPA always returns index.html | **try_files** fallback applies to more paths than expected. | Check file candidates and exact/priority locations. |
| Internal redirect loop occurs, returning 500 | Rewrite or fallback repeatedly leads back to old URI/location. | Inspect error log and rewrite/try_files/error_page chain. |
| Query gets duplicated or lost | Rewrite replacement adds/drops query unexpectedly. | Check **?** in rewrite and **$args** values. |
| Auth/rate-limit rules fail to run as expected | Internal redirect transferred into a different context. | Check phases/modules and policies at the final handling location. |
| Cache returns wrong content variant | Key omits query/headers or uses URI from wrong stage. | Inspect cache key, bypass, headers, and actual URI. |
| File reports 404/403 even though path is right on host | **root/alias** or file permissions differ from expected. | Compare **$request_filename**, error logs, and disk path. |
| Different URIs observed across Nginx and backend | Nginx normalized, rewrote, or proxy_pass replaced prefix. | Log request target at both proxy and backend to compare. |

Nginx limits the number of internal redirects to prevent infinite loops; when the limit is exceeded, requests can terminate with HTTP 500 and the error log shows signs of a redirection cycle. Do not try to raise the limit to mask a looping rewrite configuration; fix the transfer logic.

## 14. Key Takeaways

- **Original URI** describes the request target sent by the client; **$request_uri** preserves the initial path and query during normal processing.
- **Normalized URI** is the URI path after appropriate decoding/normalization used by Nginx to choose a location. **$uri** represents the current URI and excludes the query.
- **Post-transfer URI** can be created by **rewrite**, **try_files**, **index**, or **error_page**; **last** and **break** differ in whether location selection runs again.
- **$args** is the current query; queries do not participate in location selection, yet can affect the backend, cache key, and response content.
- **URI received by the backend** also depends on **proxy_pass**, with or without a URI part, plus any rewrites that occurred.
- To diagnose, trace: **original request → normalized path → initial location → rewrite/internal redirect → final location → file/upstream → response and logs**.
