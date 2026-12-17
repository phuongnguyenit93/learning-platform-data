# Distinguishing `last` and `break` Flags in `rewrite`

## 1. Scenario: changing the URI, yet the request goes to two different places

In Nginx, the `rewrite` directive can change the **currently processed URI** without requiring the browser to send a new request. The two flags `last` and `break` are often confused because both finish processing the current set of rewrite directives. The critical difference lies in **whether Nginx searches for a `location` again for the new URI**.

Consider a web server and reverse proxy serving the legacy path `/old/products/42` that needs internal handling under `/products/42`:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /products/$1 last;
}

location /products/ {
    proxy_pass http://127.0.0.1:3000;
}
~~~

When `rewrite` matches, `last` tells Nginx **to search for a new location** for `/products/42`. The request can enter `location /products/` and be proxied to the backend.

If you replace `last` with `break`, Nginx changes the URI but **continues using the configuration of the current location** at this step. Then the request does not automatically jump to `location /products/` merely because the URI changed. A content handler, such as `proxy_pass`, configured in the initial location will continue processing.

This lesson belongs to the **URI and rewrite** chapter in the **NETWORK_PROXY_NGINX** module. When building Nginx as a web server and reverse proxy, understanding these two flags accurately helps implement virtual hosts and `location` blocks, upstream routing, legacy URL compatibility, TLS/HTTPS handling, caching, WebSocket, gRPC, access limits, logging, and diagnosing requests routed to the wrong backend.

**Learning objectives:**

1. Describe the `rewrite regex replacement [flag];` syntax and the difference between an internal URI and the URL seen by the client.
2. Accurately explain the impact of `last` and `break` on `location` selection.
3. Predict which location handles the request and what URI the backend receives in examples with `proxy_pass`.
4. Track `$uri`, `$request_uri`, `$args`, and how query strings are preserved or modified.
5. Identify internal redirect loops, location selection mistakes, wrong prefixes, and how to test before reloading.

## 2. First distinguish request URI, location, and content handler

Nginx HTTP processes requests through multiple phases. At a high level, after selecting a virtual server by address/port and hostname, Nginx selects a matching location, executes relevant rewrite directives, and then determines how to generate a response.

~~~mermaid
flowchart TD
    A["HTTP Request: GET /old/item?lang=vi"] --> B["Selected virtual server"]
    B --> C["Select initial location"]
    C --> D["rewrite matches regex and changes URI"]
    D --> E{"Flag used?"}
    E -->|"last"| F["Re-search location for new URI"]
    E -->|"break"| G["Keep current location at this step"]
    F --> H["Handler of new location"]
    G --> I["Handler of current location"]
    H --> J["Response or upstream"]
    I --> J
~~~

This diagram simplifies behavior in the **`location` context**. In reality there are also the server rewrite phase, other modules, and the possibility of subsequent internal redirects from `try_files`, `index`, or `error_page`. Therefore, "`break` does not re-search location" means **the `break`-flagged rewrite step itself does not trigger a new location lookup cycle**, not that the request can never undergo an internal redirect in another step.

Three concepts to keep distinct:

| Concept | Question | Example |
| --- | --- | --- |
| Request URI | Which path is Nginx currently processing? | `/old/item` then changed to `/new/item` |
| Location | Which configuration block currently applies? | `location /old/` or `location /new/` |
| Content handler | Which component ultimately builds the response? | Static files, `return`, `proxy_pass`, `grpc_pass` |

**Changing the URI does not equal changing the location.** That is the exact distinction between `last` and `break`.

## 3. Syntax and meaning of `rewrite`

HTTP rewrite module syntax:

~~~nginx
rewrite regex replacement [flag];
~~~

- **`regex`**: regular expression matched against the URI already normalized by Nginx, not directly against the full URL including scheme/host.
- **`replacement`**: replacement URI or URL when the regex matches; may use captures `$1`, `$2`, and Nginx variables.
- **`flag`**: controls the next step, commonly `last`, `break`, `redirect`, or `permanent`.

Example:

~~~nginx
rewrite ^/legacy/(.*)$ /v2/$1 last;
~~~

- `^` marks the start of the URI.
- `/legacy/` is the prefix to match.
- `(.*)` captures the remaining path.
- `$1` reuses the first capture group.
- `last` instructs Nginx to look up a location for the new URI.

When receiving `/legacy/orders/9`, the replacement is `/v2/orders/9`. If the regex does not match, this rewrite line does not alter the URI and subsequent applicable processing steps continue per configuration.

### Two very different flag groups

| Flag | Effect type | Client sees HTTP redirect? | Re-searches location? |
| --- | --- | --- | --- |
| `last` | Internal rewrite, ends current rewrite set. | Does not generate 3xx itself. | **Yes**, with the new URI. |
| `break` | Internal rewrite, ends current rewrite set. | Does not generate 3xx itself. | **No** from this rewrite step. |
| `redirect` | Client-side redirect, usually status **302**. | Yes. | Client may send a new request. |
| `permanent` | Client-side redirect, status **301**. | Yes. | Client may send a new request. |

The `redirect` and `permanent` flags send redirect responses when the replacement is appropriate; for simple redirects, `return 301 ...` or `return 308 ...` is usually easier to read. Do not use `last` or `break` expecting the browser to update the URL in the address bar.

## 4. `last`: change URI and rerun location lookup

Standalone example inside an HTTP `server` block:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    default_type text/plain;
    return 200 "Handled by NEW location\n";
}
~~~

Request `GET /old/page?lang=vi` goes through these steps:

1. Nginx selects `location /old/` based on the initial URI.
2. Rewrite matches and updates the current URI from `/old/page` to `/new/page`.
3. `last` stops the executing rewrite set and requests a new location search for `/new/page`.
4. Nginx selects `location /new/` unless another location has higher priority.
5. The new location's handler produces the response.

Notable point: **content-handling directives in `location /old/` are not the final handler** once `last` transfers to the new location.

~~~mermaid
flowchart LR
    R["/old/page"] --> O["location /old/"]
    O -->|"rewrite ... last"| U["New URI /new/page"]
    U --> N["Re-search location"]
    N --> L["location /new/"]
    L --> X["Handler of /new/"]
~~~

### Does the new location lookup follow priority rules?

Yes. Nginx runs location selection logic for the new URI. Thus an exact match `location = /new/page` or a matching regex location can affect the actual target, depending on precedence rules. Never assume `last` necessarily selects `location /new/` just because the name looks similar.

Example:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    return 200 "prefix\n";
}

location = /new/page {
    return 200 "exact\n";
}
~~~

With `/old/page`, the new URI `/new/page` matches the **exact location**, so the response comes from `location = /new/page`. When transitioning to a new URI, evaluate the **entire set of locations**, not just the location directly below the rewrite line.

### When to use `last`?

Use it when **the new URI must be handled by a different location**:

- Moving a legacy route into a new route area that already has its own handler.
- Routing an old API version URL to the new API handling location.
- Wanting the target location to apply its own `root`, `try_files`, cache, proxy, or specific policies.
- Reusing existing location rules instead of duplicating them where the old request arrives.

## 5. `break`: change URI while staying in the current location

Standalone example:

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /v2/$1 break;

    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:4000;
}

location /v2/ {
    return 200 "A different location\n";
}
~~~

Request `GET /old-api/users?id=1`:

1. Nginx selects `location /old-api/`.
2. Rewrite changes the current URI to `/v2/users` and stops the rewrite set with `break`.
3. Nginx **does not re-search `location /v2/`** from that rewrite step.
4. `proxy_pass` inside `location /old-api/` continues processing.
5. With a proxy configuration lacking a URI part as above, the upstream usually receives `/v2/users?id=1` in the rewritten-URI case.

~~~mermaid
flowchart LR
    R["/old-api/users"] --> L["location /old-api/"]
    L -->|"rewrite ... break"| U["Current URI /v2/users"]
    U --> C["Keep location /old-api/ context"]
    C --> P["proxy_pass backend :4000"]
~~~

The fact that the current URI is `/v2/users` does not make Nginx switch to `location /v2/`. If you want the new location to determine the backend, cache, or response, use `last`.

### Does `break` stop all request processing?

No. `break` stops processing the active **rewrite module directive set**, but Nginx still proceeds through the applicable request phases in the same location, such as content handling via proxy or serving static resources. Therefore `break` is not equivalent to `return` and does not generate a response by itself.

Conversely, when learners write:

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /v2/$1 break;

    proxy_pass http://127.0.0.1:4000;
}
~~~

The meaning is not "halt the request right after rewrite"; the request still proceeds to the backend with the processed URI.

### When to use `break`?

Use it when **you only need to change the URI before executing the handler already configured in the current location**:

- Stripping or replacing a prefix before proxying to the chosen backend.
- Normalizing a URI for internal handling while keeping the current location's proxy or cache policies.
- Preserving the original location's upstream target even if the new URI shares a prefix with another location.

If regex or complex URI manipulation is unnecessary, you can strip a prefix using `proxy_pass` with a URI part inside a prefix location; `rewrite` is not strictly required.

## 6. Direct comparison table for `last` and `break`

Suppose the following two locations are configured:

~~~nginx
location /v2/ {
    proxy_pass http://127.0.0.1:5000;
}

location /old/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

These are two sample locations to visualize targets. If you add a rewrite line inside `location /old/` and vary the flag, the outcomes differ:

| Content inside `location /old/` | URI after rewrite | Next processing location | Backend in example |
| --- | --- | --- | --- |
| `rewrite ^/old/(.*)$ /v2/$1 last;` | `/v2/users` | Re-selected, usually `/v2/` | `:5000` |
| `rewrite ^/old/(.*)$ /v2/$1 break;` | `/v2/users` | Keeps `/old/` | `:4000` |
| No rewrite | `/old/users` | Keeps `/old/` | `:4000` |

In both rewrite cases, the browser can still display `/old/users`. The proxy outcome differs because of the **final processing location**, not because Nginx opened a different port or chose a different virtual host.

**Remember:** `last` = "rewrite then **find a new location**"; `break` = "rewrite then **continue in the current location**".

## 7. Interaction between rewrite and `proxy_pass`: a real source of bugs

This is a critical topic when using Nginx as a reverse proxy.

### 7.1. `proxy_pass` without a URI part

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 break;

    proxy_pass http://127.0.0.1:4000;
}
~~~

The target `proxy_pass http://127.0.0.1:4000;` has **no URI** after host/port. When the URI is changed with `rewrite ... break` inside this location, Nginx sends the **modified URI** to upstream, for example:

| URI sent by client | URI after rewrite | URI backend typically receives |
| --- | --- | --- |
| `/api/users` | `/internal/users` | `/internal/users` |
| `/api/users?lang=vi` | `/internal/users` | `/internal/users?lang=vi` |
| `/api/health` | `/internal/health` | `/internal/health` |

Without any rewrite or URI modification, `proxy_pass` without a URI part normally passes the request URI per standard proxy rules. Once the URI has been rewritten, pay close attention to how Nginx uses the **current URI**.

### 7.2. `proxy_pass` with a URI part: watch the `rewrite ... break` case

A normal prefix location might use:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

Here Nginx normally replaces the matched `/api/` prefix with `/`, so `/api/users` becomes `/users` upstream.

However, if in the **same location** the URI was rewritten with `break`:

~~~nginx
location /api/ {
    rewrite ^/api/(.*)$ /internal/$1 break;

    proxy_pass http://127.0.0.1:4000/;
}
~~~

Nginx **ignores the `/` URI part specified in `proxy_pass`** when the URI has been changed by `rewrite ... break` and stays in that location. It forwards the **entire rewritten URI**. For `/api/users`, the backend may receive `/internal/users`, not `/users`.

This is a special behavior documented in Nginx's `proxy_pass` semantics. Because it is easy to confuse, learning and operational configs should choose one clear approach:

- **Only need to strip a prefix:** use `location /api/ { proxy_pass http://backend/; }` if suitable.
- **Need custom rewrite:** use `rewrite ... break` with `proxy_pass http://backend;` and verify the URI the backend receives.
- **Need to change location and backend:** use `rewrite ... last` and place `proxy_pass` in the new location.

**Do not** rely on a trailing slash at the end of `proxy_pass` to guess the backend URI in every scenario. Regex locations, named locations, variables in `proxy_pass`, and rewrites alter those simple rules.

### 7.3. Comparing with `last` when there are two upstreams

~~~nginx
upstream old_api {
    server 127.0.0.1:4000;
}

upstream new_api {
    server 127.0.0.1:5000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /v2/$1 last;
        proxy_pass http://old_api;
    }

    location /v2/ {
        proxy_pass http://new_api;
    }
}
~~~

Request `/legacy/users` matches the rewrite, and Nginx re-selects a location for `/v2/users`. In this illustrative config, the handler in `location /v2/` sends the request to `new_api`. The `proxy_pass http://old_api;` line inside `location /legacy/` is **not** the final handler for requests successfully rewritten with `last`.

If you want to keep the old backend and only alter the URI, switch the flag to `break`; however, verify cases where the regex does not match and policies applied in the initial location.

## 8. Original URI, current URI, and query string

Reading only `$request_uri` can make you think a rewrite "did not run," because that variable represents the **original** request URI from the client.

| Variable | Meaning | Example when client sends `/old/items?lang=vi` |
| --- | --- | --- |
| `$request_uri` | Original request URI, usually including query string. | `/old/items?lang=vi` |
| `$uri` | **Current normalized** URI, excluding query string; can change via rewrite/internal redirect. | `/old/items` before rewrite, `/new/items` after rewrite. |
| `$args` | Current query string. | `lang=vi` |
| `$request_method` | Current HTTP method. | `GET` |
| `$upstream_addr` | Contacted backend, if any. | `127.0.0.1:4000` |

Example:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    default_type text/plain;
    return 200 "original=$request_uri current=$uri args=$args\n";
}
~~~

With `GET /old/items?lang=vi`, sample response:

~~~text
original=/old/items?lang=vi current=/new/items args=lang=vi
~~~

**An internal rewrite does not automatically change the URL shown in the browser.** If you want the client to switch to a new URL, use an explicit external redirect.

### 8.1. Preserving the old query string

When `replacement` does **not** overwrite query parameters, Nginx generally preserves the existing query string:

~~~nginx
rewrite ^/old/(.*)$ /new/$1 last;
~~~

`/old/list?page=2` can proceed internally as `/new/list?page=2`, while `$request_uri` keeps the original value.

### 8.2. Appending new query parameters

If `replacement` contains a new query, Nginx **appends the old parameters afterward** per rewrite rules:

~~~nginx
rewrite ^/search/(.*)$ /find?term=$1 last;
~~~

For example, request `/search/nginx?lang=vi` rewrites to a target URI with query:

~~~text
/find?term=nginx&lang=vi
~~~

In practice, check encoding, special characters, and potential parameter name collisions when capturing from a path and injecting directly into a query. Do not treat regex/rewrite as a URL decoder or security input validator.

### 8.3. Dropping the old query string when needed

Add `?` at the **end of replacement** so Nginx does not append the old query:

~~~nginx
rewrite ^/search/(.*)$ /find?term=$1? last;
~~~

Request `/search/nginx?lang=vi` can now be processed with a new query containing only `term=nginx`. The trailing `?` is syntax controlling query appending behavior, not a character required to appear in a client-side URL.

If you need to **remove the entire query**, a replacement ending with `?` is also commonly used:

~~~nginx
rewrite ^/clean/(.*)$ /items/$1? last;
~~~

Test thoroughly with URLs both with and without queries to avoid stripping parameters required by APIs.

### 8.4. Watch normalization characters and regex

Regexes in `rewrite` match against the URI Nginx uses for processing, typically in normalized form. Percent-encoding decoding, slash merging, and path resolution can affect the matched string. `$request_uri` represents the original request and can differ from `$uri` even before any custom rewrite applies.

Do not write access control rules relying solely on the assumption that a regex sees the exact byte sequence from the address bar. When routing has security implications, verify URI normalization, canonicalization, and the ordering of related locations.

## 9. Impact of `last`/`break` on other policies inside a location

A location contains more than just `proxy_pass`. It can also contain policies for caching, headers, authentication, rate limiting, access control, and logging.

Suppose:

~~~nginx
location /public-old/ {
    rewrite ^/public-old/(.*)$ /private/$1 last;
}

location /private/ {
    auth_basic "Restricted";
    auth_basic_user_file /etc/nginx/private.htpasswd;
    proxy_pass http://127.0.0.1:5000;
}
~~~

With `last`, Nginx searches again for `location /private/` and rules in that location can apply. Still, safe access design requires reviewing the full configuration and inheritance rules rather than assuming changing the URI alone secures an endpoint.

If `break` is used instead of `last`, the request can continue in `location /public-old/`, which **does not automatically inherit** every directive declared in `/private/`. This can become a security bug if you assume the rewrite moved the request into the protected location.

### Impacts to verify

| Feature | With `last` | With `break` |
| --- | --- | --- |
| `proxy_pass` | The **new** location's handler can be used. | The handler in the **current** location remains in effect at the rewrite step. |
| `root` / `alias` / `try_files` | Must inspect the newly selected location's config. | Continues in current context, though other modules can still redirect later. |
| Access control / authentication | New location policies may apply. | Does not automatically jump to another location's policy. |
| Rate limiting | Check policies applying in the finally selected location and processing phase. | Check policies in current context; avoid assuming another location's quota. |
| Caching | Cache policy of the final handler/location governs caching. | Cache policy of the current handler may continue to apply. |
| Logging | Logs may be determined by the final processing context. | Logs per current context, barring later processing changes. |

Do not use `rewrite` as the sole security boundary. Especially when routing across multiple apps or backends, check `auth_request`, `allow`/`deny`, forwarded headers, trusted proxies, and cache policies at the final handler.

### URI rewrites and TLS/virtual hosts

`last` and `break` operate **after** Nginx has accepted the connection and determined the HTTP context of the request. They are not tools for choosing a TLS certificate during the SNI handshake; nor do they automatically change DNS, `listen`, or switch to a virtual server of another hostname.

If you need to change the public hostname, design an external redirect with a valid `Location` instead of rewriting the internal URI and hoping the browser visits the new domain.

## 10. Loop risks when using `last`

Because `last` requests location re-selection, a rewrite producing a URI that still matches the old rule can cause a loop.

**Intentionally wrong** example:

~~~nginx
location /loop/ {
    rewrite ^/loop/(.*)$ /loop/$1 last;
}
~~~

With `/loop/item`, the URI after rewrite is still `/loop/item`. Nginx finds `location /loop/` again, applies the rewrite again, and loops. Nginx caps the number of rewrites/internal redirects; when exceeded, the request can end with HTTP **500** and the error log records a message like `rewrite or internal redirection cycle`.

Another dangerous example:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    rewrite ^/new/(.*)$ /old/$1 last;
}
~~~

Requests can bounce between `/old/` and `/new/` if both regexes keep matching continuously. Do not mechanically swap `last` to `break` to mask a loop if the original intent genuinely requires switching to another handler. Design an explicit **stopping condition** and test each URI.

### Methods to avoid loops

1. Ensure the post-rewrite URI does not continue matching a similar rewrite without a termination condition.
2. If the target is the handler in the current location, consider `break`.
3. If location re-selection is needed, clearly separate source and target prefixes or use appropriate exact/named locations.
4. Log `$request_uri`, `$uri`, `$status`, and inspect the error log on 500s.
5. Minimize overlapping rewrite rules and avoid unintended bidirectional transformation chains.

## 11. Hands-on lab: observing `last` and `break` on one Nginx instance

The following lab **requires no external application**. Nginx will have one server block on port **18080** receiving public requests from loopback and one server block on port **18081** acting as a simulated backend. This makes the processing path and the URI received by upstream clearly visible.

**Prerequisites:** Nginx installed; ports 18080/18081 free; this configuration placed properly inside the `http` context; access log directory and permissions available. Use only in a test environment or isolated configuration checked for conflicts with the existing setup.

### 11.1. Lab configuration

~~~nginx
# Place the blocks below inside http { ... }.
log_format rewrite_trace
    'host=$host method=$request_method '
    'original="$request_uri" current="$uri" args="$args" '
    'status=$status upstream="$upstream_addr"';

# Nginx acting as primary reverse proxy.
server {
    listen 127.0.0.1:18080;
    server_name rewrite.example.test;

    access_log /var/log/nginx/rewrite-lab-access.log rewrite_trace;

    # LAST: new URI is looked up again in the location system.
    location ^~ /old/ {
        rewrite ^/old/(.*)$ /target/$1 last;
    }

    # BREAK: modifies URI while still proxying in location /stay/.
    location ^~ /stay/ {
        rewrite ^/stay/(.*)$ /target/$1 break;

        proxy_set_header Host $host;
        proxy_set_header X-Original-URI $request_uri;
        proxy_pass http://127.0.0.1:18081;

        add_header X-Lab-Route "break-proxy" always;
    }

    # Handler re-selected after LAST, not triggered automatically by BREAK.
    location /target/ {
        default_type text/plain;
        add_header X-Lab-Route "target-location" always;
        return 200 "target uri=$uri args=$args original=$request_uri\n";
    }
}

# Nginx acting as a simple echo backend.
server {
    listen 127.0.0.1:18081;
    server_name backend.example.test;

    location / {
        default_type text/plain;
        return 200 "backend uri=$uri args=$args original-header=$http_x_original_uri\n";
    }
}
~~~

**Explaining the two ports:** Listener 18080 is the reverse proxy receiving client requests; listener 18081 is the simulated backend also served by Nginx. When the simulated backend receives a request, its `$uri` reflects the URI sent by the proxy. The `X-Original-URI` header only exists in the `break` branch because it is set in that location.

Deliberate choices:

- `location ^~ /old/` and `location ^~ /stay/` match only those prefixes. `^~` stops Nginx from evaluating regex locations once this longest prefix matches.
- `last` converts `/old/item` to `/target/item`, after which `location /target/` produces the response right at listener 18080.
- `break` converts `/stay/item` to `/target/item` while staying in `location /stay/`, then proxies to listener 18081.
- `proxy_pass` in the `break` branch has no URI part. This reduces confusion about forwarding the rewritten URI.
- The `X-Lab-Route` header identifies which handler produced the response; this is a **lab marker**, not a header required in real applications.

### 11.2. Validate and apply configuration

In an Nginx environment with systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Reload only if `nginx -t` succeeds** and this is the right Nginx instance you are configuring. If Nginx is not yet running, start it per environment procedures. In a container without systemd, use the appropriate process/container management mechanism.

Check listeners:

~~~bash
sudo ss -ltnp
~~~

Look for `127.0.0.1:18080` and `127.0.0.1:18081`. If absent, inspect the error log and check for conflicts with other listeners.

### 11.3. Test `last`

~~~bash
curl -i --resolve rewrite.example.test:18080:127.0.0.1 \
  'http://rewrite.example.test:18080/old/item?lang=vi'
~~~

Sample response:

~~~http
HTTP/1.1 200 OK
X-Lab-Route: target-location
Content-Type: text/plain

target uri=/target/item args=lang=vi original=/old/item?lang=vi
~~~

Because `last` re-selects a location for `/target/item`, the `location /target/` handler creates the response. In this flow **there is no proxy call to 18081**, and the reverse proxy log typically shows `upstream="-"`.

### 11.4. Test `break`

~~~bash
curl -i --resolve rewrite.example.test:18080:127.0.0.1 \
  'http://rewrite.example.test:18080/stay/item?lang=vi'
~~~

Sample response:

~~~http
HTTP/1.1 200 OK
X-Lab-Route: break-proxy
Content-Type: text/plain

backend uri=/target/item args=lang=vi original-header=/stay/item?lang=vi
~~~

Even though the URI at the backend is `/target/item`, the request still passed through the proxy handler belonging to `location /stay/` on the frontend Nginx. The `X-Lab-Route: break-proxy` header proves the response was handled by that branch. This is practical evidence that **a new URI does not automatically mean a new location**.

### 11.5. Test a request not matching any rewrite

Example:

~~~bash
curl -i --resolve rewrite.example.test:18080:127.0.0.1 \
  'http://rewrite.example.test:18080/unknown'
~~~

Since no explicit handler is declared for `/unknown` in the lab, Nginx may return 404 based on default config/filesystem path. The goal is to recognize that `rewrite` inside `/old/` or `/stay/` **does not execute for requests that do not enter those locations**.

### 11.6. Read logs and verify the path

~~~bash
sudo tail -n 50 /var/log/nginx/rewrite-lab-access.log
~~~

Sample log lines:

~~~text
host=rewrite.example.test method=GET original="/old/item?lang=vi" current="/target/item" args="lang=vi" status=200 upstream="-"
host=rewrite.example.test method=GET original="/stay/item?lang=vi" current="/target/item" args="lang=vi" status=200 upstream="127.0.0.1:18081"
~~~

Both requests have the **same `current="/target/item"`** yet different processing targets: the `last` line did not contact an upstream, while the `break` line connected to port 18081.

Timestamps, addresses, counts, and other headers depend on the test environment. If logs differ from expectations, first confirm the request hit the right virtual host and port, then inspect `nginx -T`, access logs, and error logs of the real instance.

### 11.7. Try switching the flag in the lab environment

Keeping the two target locations unchanged, change **only the flag** in the `/stay/` branch:

~~~nginx
# Initial
rewrite ^/stay/(.*)$ /target/$1 break;

# Alternative test, choose only one:
rewrite ^/stay/(.*)$ /target/$1 last;
~~~

With `last`, request `/stay/item` will re-select `location /target/`, so you expect the `X-Lab-Route: target-location` marker instead of `break-proxy`. After each edit, run `nginx -t`, perform a valid reload, and re-test the same URI to compare. No DNS or backend changes are needed to observe the difference.

## 12. Distinguishing `rewrite last` from `try_files` and named locations

In real applications, many requirements do not need `rewrite`.

| Requirement | Usually clearer approach |
| --- | --- |
| Change an old URI to a new URI then handle via the new URI's location | `rewrite ... last` |
| Normalize URI for proxying using the current location's handler | `rewrite ... break` |
| Check for a file first; if absent, switch to a named handler | `try_files $uri @app;` |
| Return an HTTP redirect for client to change public URL | `return 301 ...` or `return 308 ...` |
| Intercept/alter handling when backend returns a specific error | `error_page ...` with appropriate intercept configuration |
| Simply strip a prefix before proxying | `proxy_pass` with a URI part in a prefix location when suitable |

Example using a named location as fallback:

~~~nginx
location / {
    try_files $uri $uri/ @app;
}

location @app {
    proxy_pass http://127.0.0.1:3000;
}
~~~

`@app` is not a URI; it is a named internal redirect target and is not something `rewrite ... last` searches for via standard location matching. `proxy_pass` inside a named location **must not have a URI part** such as `http://backend/`.

These mechanisms all relate to control flow inside Nginx but address different conditions: regex rewrites, file existence, upstream errors, or client-side redirects. Using the right mechanism reduces loops and eases debugging.

## 13. Common errors and diagnostics

| Symptom | Likely possibility | How to verify |
| --- | --- | --- |
| Used `last` but request went to an unexpected backend | New URI matched a location with a different handler. | Log `$uri`, inspect all locations with `nginx -T`, check exact/prefix/regex. |
| Used `break` assuming it entered the target location | `break` keeps current context at the rewrite step. | Add header markers in both current and target handlers during lab tests. |
| Backend receives wrong URI | Confused `proxy_pass` with/without URI part; rewrite used `break`; query appended/dropped. | Log URI on backend side, check slashes and replacement. |
| `nginx -t` passes yet client still sees old URL | `last` and `break` are internal rewrites. | If the goal is changing browser URL, design an external redirect. |
| HTTP 500 and log `rewrite or internal redirection cycle` | `last` rewrite loops back to same location or cycles across multiple locations. | Check target URI, stopping conditions, and `rewrite`/`try_files` rules. |
| Old route returns 404 after `rewrite ... last` | New URI is not served by the target location as expected. | Verify location, `root`/`alias`, `try_files`, and application. |
| Rewrite runs on an unintended site | Request hit default virtual server or another block. | Check `listen`, `Host`/SNI, `server_name`, and logs. |
| Private data served via unauthenticated route | `break` kept a location lacking the protected location's policy, or misconfigured policy. | Audit auth, ACLs, and actual handlers; do not treat rewrite as access control. |
| Cache returns wrong content after rewrite | Cache key/final handler may depend on current URI, query, or another policy. | Check `proxy_cache_key`, cache status, request logs, and personalized data. |
| Rate limit applies differently than expected | Flag changed processing location, policy is in another location, or zone key is wrong. | Check `limit_req_zone`, `limit_req`, and final location. |
| WebSocket/gRPC fails even though GET works | Final handler lacks Upgrade, HTTP/2, or `grpc_pass` config. | Identify handler after rewrite and test with the real protocol client. |
| Changed config but old behavior persists | Forgot to reload, edited wrong instance, file not included, or cached/CDN. | `nginx -t`, `nginx -T`, service logs, test directly with `curl --resolve`. |

### Purposeful logging

In the `http` context, you can define:

~~~nginx
log_format rewrite_debug
    'server=$server_name host=$host method=$request_method '
    'original="$request_uri" current="$uri" args="$args" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" cache="$upstream_cache_status"';
~~~

Then apply it in the server block:

~~~nginx
access_log /var/log/nginx/rewrite-debug.log rewrite_debug;
~~~

`$request_uri` contains the query string, which may carry tokens or sensitive data, so do not log and share logs indiscriminately in live environments. Omit or redact sensitive fields per operational policy.

Logs do not automatically state which location name ran, though combining `$uri`, `$upstream_addr`, status, and lab markers is usually enough to deduce it. For requests going through multiple upstream attempts, `$upstream_addr` and `$upstream_status` can have multiple values; check error logs and backend logs simultaneously.

## 14. Practice questions and self-check

**Q1.** Inside `location /old/` there is `rewrite ^/old/(.*)$ /new/$1 last;`. Another `location /new/` exists. Which location will handle `/old/a` and why?

**Q2.** If you only replace `last` with `break` in Q1, will the request automatically move to `location /new/`?

**Q3.** After `rewrite ... break`, can content handler directives like `proxy_pass` in the current location still execute?

**Q4.** Why can two requests with the same `$uri=/target/a` go to different backends?

**Q5.** When using `rewrite ^/api/(.*)$ /internal/$1 break;` and `proxy_pass http://backend/;` in the same prefix location, can you assume the backend receives `/$1`?

**Q6.** How do `$request_uri` and `$uri` differ after an internal rewrite?

**Q7.** With `rewrite ^/search/(.*)$ /find?term=$1 last;`, what query can `/search/nginx?lang=vi` produce? How do you prevent appending the old query?

**Q8.** What risk does `rewrite ^/loop/(.*)$ /loop/$1 last;` inside `location /loop/` carry?

**Q9.** Why can `break` in a public location be dangerous if the author thinks the request will automatically jump to an authenticated location once the URI changes?

**Q10.** If the requirement is to move users from `/old` to `/new` and update the URL in the browser, should you use `last` or an HTTP redirect?

**Q11.** When `last` sends a URI into `location /new/`, can a `location = /new/item` be selected instead of the `/new/` prefix?

**Q12.** In the lab with listeners 18080 and 18081, what evidence shows `/old/item` was handled at `location /target/` while `/stay/item` went through the proxy?

### Reference answers

1. Nginx changes the URI to `/new/a` and re-searches for a location. If no higher-priority location exists, the request enters `location /new/`.
2. No. `break` keeps processing inside the initial location at this step.
3. Yes. `break` ends the current rewrite directive set, not the entire request.
4. Because the final location can differ: `last` finds a new handler, `break` keeps the old handler.
5. No. When `rewrite ... break` changes the URI and stays in the location, the URI part of `proxy_pass` is ignored in that case; inspect the rewritten URI.
6. `$request_uri` usually keeps the original URI sent by the client (with query); `$uri` is the current normalized URI and can change.
7. Typically `term=nginx&lang=vi`. Use replacement `/find?term=$1?` to avoid appending the old query.
8. An internal loop because the new URI still matches the same rewrite; Nginx can return 500 and log a cycle error.
9. Because policies in the authenticated location are not automatically applied if `break` never selects that location. Verify the actual handler and access rights.
10. Use an external HTTP redirect, such as `return 301 /new;` or a status matching the API contract. `last` only transfers internally.
11. Yes. Location re-selection obeys Nginx precedence rules.
12. `/old/item` has header `X-Lab-Route: target-location` and no upstream; `/stay/item` has `X-Lab-Route: break-proxy`, the backend receives URI `/target/item`, and the log records `upstream_addr` as 18081.

When reading a rewrite rule, analyze in sequence: **does the regex match → what is the new URI/query → does the flag trigger a new location lookup → which handler finally serves the request → what URI does the backend see**. Following this reasoning chain resolves almost all issues involving `last`, `break`, `proxy_pass`, and Nginx URI handling.
