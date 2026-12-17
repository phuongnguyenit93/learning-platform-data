# Returning the Wrong Virtual Host or Location Due to Matching Order and Conditions

## 1. Objectives and Scope

A request to Nginx can be routed to the wrong website, the wrong static directory, or the wrong backend even though the configuration passes syntax validation. The cause usually lies in two independent selection stages: Nginx selects a **server block** by address/port and hostname, then selects a **location** by the normalized URI. Declaration order, location modifiers, wildcards/regexes, and internal redirects can all produce results different from initial expectations.

Within the **NETWORK_PROXY_NGINX** module, this lesson focuses on diagnosing when Nginx returns the wrong virtual host or location due to matching order and conditions. Learners will understand how Nginx selects servers by `listen`, `server_name`, SNI, and `Host`; understand the precedence of exact, prefix, `^~`, case-sensitive regex, and case-insensitive regex locations; recognize the impact of URI normalization, `rewrite`, and internal redirects; and then verify using `curl`, `nginx -T`, access logs, and a test matrix.

After this lesson, learners will be able to:

- Identify which server block a request is entering.
- Explain why a specific `server_name` or location is selected.
- Distinguish a default server from an underscore `server_name`.
- Predict the matching order of exact, prefix, and regex locations.
- Spot issues caused by overly broad regexes, prefixes missing a trailing slash, query strings, or URI rewrites.
- Use logs and test requests to verify hypotheses before editing configurations.

## 2. Virtual Host Selection Flow

Nginx processes a request in two main steps:

1. Select the server block matching the destination address and port used by the connection, then evaluate the hostname.
2. Inside the selected server block, find the location matching the request URI.

~~~mermaid
flowchart TD
    A["Client connects to IP:port"] --> B["Select matching listen group"]
    B --> C{"Does TLS have SNI?"}
    C -->|Yes| D["Use SNI in TLS handshake"]
    C -->|No| E["Use default server for TLS"]
    D --> F["Receive HTTP request and Host / :authority"]
    E --> F
    F --> G{"Hostname matches server_name?"}
    G -->|Yes| H["Select matching server block"]
    G -->|No| I["Use default server of IP:port"]
    H --> J["Normalize URI"]
    I --> J
    J --> K["Find location"]
    K --> L["Handle static, proxy, or internal redirect"]
~~~

The diagram illustrates the high-level flow. With HTTPS, selecting the TLS/certificate configuration during the handshake and selecting the server processing the HTTP request can occur at two different moments; if SNI and `Host` differ, both must be inspected.

## 3. How Nginx Selects a Server Block

### 3.1. Address and Port in listen

Nginx first inspects the IP address and port receiving the connection. Server blocks with matching `listen` directives belong to the same virtual server group for Nginx to evaluate hostnames.

Example:

~~~nginx
server {
    listen 80;
    server_name shop.example.test;
}

server {
    listen 80;
    server_name api.example.test;
}

server {
    listen 8080;
    server_name admin.example.test;
}
~~~

A request arriving on port 80 cannot select a server listening only on port 8080. If a request reaches the right port but the hostname matches no server, Nginx uses the default server for that address/port.

`0.0.0.0:80`, a specific IP on port 80, and `[::]:80` can form separate listener groups depending on configuration. When investigating, always record the destination IP, port, and protocol of the request; do not look at `server_name` alone.

### 3.2. Priority of server_name

Within the same listener group, Nginx evaluates server names in order of precedence:

1. Exact name, e.g., `www.example.test`.
2. Leading-star wildcard, selecting the longest/most specific wildcard, e.g., `*.example.test`.
3. Trailing-star wildcard, selecting the longest/most specific wildcard, e.g., `mail.*`.
4. Regular expressions in order of declaration; the first matching regex is selected.

Example:

~~~nginx
server {
    listen 80;
    server_name www.example.test;
    # exact name
}

server {
    listen 80;
    server_name *.example.test;
    # wildcard
}

server {
    listen 80;
    server_name ~^shop[0-9]+\.example\.test$;
    # regex
}
~~~

Exact names take precedence over wildcards and regexes. With multiple regex `server_name` entries, order in the effective configuration matters; a broad regex placed first can capture hostnames intended for a later regex.

### 3.3. Default Server and Underscore server_name

`default_server` is a parameter of `listen`, not a special value of `server_name`.

~~~nginx
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;
    return 444;
}
~~~

This block receives requests that match no other hostname on the corresponding listeners. `server_name _` is just an ordinary placeholder name; by itself, it does not make a block a catch-all. If `default_server` is not declared, the first server block for that address/port becomes the default server.

The default server is determined per address/port. It must be configured and verified separately for HTTP/HTTPS and IPv4/IPv6 when those listeners are used.

### 3.4. SNI and HTTP Host

With HTTPS:

- **SNI (Server Name Indication)** is sent by the client during the TLS handshake so Nginx can pick the matching TLS/certificate configuration before any HTTP request is sent.
- **Host** in HTTP/1.1 or `:authority` in HTTP/2 is used when processing the HTTP request to select the corresponding virtual host.

If the client sends SNI `www.example.test` while `Host` is `api.example.test`, the certificate may belong to the first site while the HTTP request is handled under the second hostname. This is why you must check both the certificate the client receives and the response content.

Checking the certificate by SNI:

~~~bash
openssl s_client -connect 203.0.113.10:443 \
  -servername www.example.test -showcerts
~~~

`203.0.113.10` is an example; replace it with your environment's IP. Use `-servername` to specify the SNI hostname. To test HTTP routing over TLS, use `curl --resolve` as shown later so the URL hostname, SNI, and `Host` are set consistently.

### 3.5. Common Causes of Selecting the Wrong Virtual Host

- The request arrives at a different IP or port than the expected listener.
- The hostname does not match exact, wildcard, or regex rules.
- Another `default_server` is capturing the request.
- `default_server` is omitted, making the first server block the unintended default.
- IPv4 and IPv6 configurations differ.
- SNI and HTTP `Host` differ.
- Duplicate `server_name` exists on the same listener; Nginx may warn about a conflicting server name and ignore one declaration.
- An include file containing another virtual host is loaded earlier or later than expected.

## 4. Location Selection Algorithm

Nginx selects a location based on the normalized URI. The query string does not participate in location matching.

### 4.1. Processing Order

For locations within the same server block, follow these rules:

1. Search for an exact location `location = /path`; if matched, select it immediately.
2. Search for the longest prefix location.
3. If the longest prefix has the `^~` modifier, select it and skip regex searching.
4. Without `^~`, evaluate regex locations in order of appearance in the configuration; the first matching regex is selected.
5. If no regex matches, use the longest prefix location recorded earlier.

### 4.2. Modifier Table

| Syntax | Match Type | Behavior |
| --- | --- | --- |
| `location = /healthz` | Exact | Matches only the exact URI `/healthz`, selected immediately |
| `location /images/` | Prefix | Matches URIs starting with `/images/`; longest prefix is remembered |
| `location ^~ /assets/` | Priority prefix | If this is the longest prefix, skip regex locations |
| `location ~ \.php$` | Case-sensitive regex | First matching regex selected unless blocked by `^~` |
| `location ~* \.(jpg|png)$` | Case-insensitive regex | First matching regex selected unless blocked by `^~` |
| `location /` | Prefix | Typically the fallback for remaining URIs |

There is no "longest regex wins" rule. Within regex locations, declaration order determines which regex is selected first.

### 4.3. Exact Location Example

~~~nginx
location = /healthz {
    access_log off;
    return 204;
}

location / {
    proxy_pass http://app_backend;
}
~~~

`/healthz` enters the exact location and returns 204. `/healthz?verbose=1` also matches because the query string is excluded from matching; `/healthz/` is a different URI and goes to prefix location `/`.

### 4.4. Longest Prefix

~~~nginx
location / {
    return 200 "root\n";
}

location /images/ {
    return 200 "images\n";
}

location /images/private/ {
    return 403;
}
~~~

`/images/logo.png` matches `/images/`; `/images/private/key.png` matches the longer prefix `/images/private/`. Standard prefix declaration order does not allow a shorter prefix to beat a longer prefix.

### 4.5. ^~ Prevents Regex Locations

~~~nginx
location ^~ /assets/ {
    root /srv/www;
}

location ~* \.(css|js|png)$ {
    return 403;
}
~~~

For `/assets/site.css`, the longest prefix is `/assets/` with `^~`, so the CSS-blocking regex is skipped. Removing `^~` allows the `~*` regex to be selected instead of the `/assets/` prefix.

### 4.6. Regex Locations and Declaration Order

~~~nginx
location ~* \.(jpg|png|gif)$ {
    expires 30d;
}

location ~* ^/private/ {
    deny all;
}
~~~

A request to `/private/photo.jpg` matches the first regex for image extensions, so it may never reach the `/private/` regex below. If the goal is to block all of `/private/`, place the blocking regex before the image regex or use an appropriate `^~ /private/` prefix.

## 5. Common Matching Pitfalls

### 5.1. Prefix /api Also Matches /apix

`location /api` is a prefix and also matches `/apix`, `/api-old`, or `/api/users`. If you only want the slashed API namespace, use:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://api_backend;
}
~~~

Exact `/api` handles the namespace root; prefix `/api/` receives only subpaths. If the application expects `/api/` to be preserved at the backend, configure `proxy_pass` without a URI suffix as shown above.

### 5.2. Overly Broad Regex

Regex:

~~~nginx
location ~* \.(jpg|png|css|js)$ {
    root /srv/static;
}
~~~

can also catch `/api/users/avatar.jpg`, even though that request was meant for the API. If the API namespace must take precedence, use `location ^~ /api/` or design more specific regexes matching the route structure.

### 5.3. Case-Sensitive Regexes

`location ~ \.png$` does not match `/image.PNG`; `location ~* \.png$` is case-insensitive. Choose the modifier according to the application's URL policy. Do not add `~*` "just to be safe" if routes are case-sensitive.

### 5.4. Query Strings Do Not Participate in Matching

These requests share the same path for location selection:

- `/products?id=10`
- `/products?id=20`

Nginx chooses the location based on URI path `/products`; the query string can still be forwarded to the application or used in other directives/variables. Do not write regex locations trying to match `?id=...` in the URI.

### 5.5. Trailing Slash

`location /docs/` is not equivalent to `location /docs`. Request `/docs` may enter a different location. If you want URL canonicalization, create an exact location for `/docs` and redirect to `/docs/`, or handle the route inside the application.

For a prefix location ending with a slash and using `proxy_pass`, Nginx has a special behavior: when a client requests the exact prefix path missing the trailing slash (e.g., `/docs` when the location is `/docs/`), Nginx often automatically returns a 301 redirect to the URI with a trailing slash. This behavior applies to certain upstream directives like `proxy_pass`; exact locations can be used to define custom behavior. Explicitly define your slash policy and verify with live requests.

### 5.6. Underscore server_name Does Not Fix Default Server

If a block has `server_name _` without `listen ... default_server`, that block will not automatically catch all unknown hostnames. Check `default_server` on the listener and check the first server block if none is declared.

## 6. URIs Are Normalized Before Location Selection

Nginx does not match locations against raw request strings naively. The URI is normalized prior to location search:

- Decode `%XX` sequences.
- Resolve `.` and `..` path segments.
- Collapse multiple consecutive slashes into a single slash if `merge_slashes` is enabled (on by default).

For example, `/a/../images/logo.png` can normalize to `/images/logo.png` before matching. Therefore, logged `request_uri` and `uri` can differ.

Commonly used variables:

| Variable | Contents |
| --- | --- |
| `$request_uri` | Original URI from the request, including query string; unchanged during processing |
| `$uri` | Current normalized URI, which can change on rewrites/internal redirects |
| `$args` | Current query string |
| `$host` | Host taken from request line/`Host` header or matching server name as fallback |
| `$server_name` | Server name of the server block processing the request |
| `$request_filename` | File path constructed from `root`/`alias` and current URI |

When debugging, log both `$request_uri` and `$uri`. Logging only `$uri` can obscure the initial path; logging only `$request_uri` hides URI rewrites.

## 7. Internal Redirects Can Trigger Location Search Again

A single request can pass through multiple locations during its lifecycle. When Nginx performs an internal redirect, it can search for a new location based on the new URI.

### 7.1. rewrite ... last

`last` ends processing of current rewrite directives and starts a new location search:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    proxy_pass http://new_backend;
}
~~~

Request `/old/item` is rewritten to `/new/item`, then Nginx searches for a location for the new URI and can select `/new/`.

### 7.2. rewrite ... break

`break` stops processing rewrite directives in the current location and continues processing within that same location; it does not trigger a new location search like `last`.

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /internal/$1 break;
    proxy_pass http://legacy_backend;
}
~~~

Inspect this pattern carefully because the URI changes while the location context remains `/legacy/`. If the goal is to switch to another location, use `last` or design clearer routes.

### 7.3. try_files, index, and error_page

- `try_files` can internally redirect to its final URI parameter if no matching file is found.
- `index` can trigger an internal redirect to an index URI, e.g., `/docs/` redirecting to `/docs/index.html`.
- `error_page` can transfer processing to a URI or named location.
- `X-Accel-Redirect` from an upstream can instruct Nginx to switch to another internal URI.

When a request enters the right location yet the response appears generated by another location, inspect these directives and track `$uri` after redirects.

### 7.4. Named Locations

Named locations such as `@fallback` are not matched by client URI prefixes/regexes. They are used in certain internal redirect flows:

~~~nginx
location / {
    try_files $uri @app_fallback;
}

location @app_fallback {
    proxy_pass http://app_backend;
}
~~~

Do not send requests directly to `@app_fallback`; it is an internal configuration label.

## 8. root, alias, and File Paths

Sometimes operators assume the wrong location was chosen when the location is actually right and the file mapping is wrong.

### 8.1. root Appends the URI

~~~nginx
location /images/ {
    root /srv/www;
}
~~~

Request `/images/logo.png` maps to `/srv/www/images/logo.png`.

### 8.2. alias Replaces the Location Prefix

~~~nginx
location /images/ {
    alias /srv/media/;
}
~~~

Request `/images/logo.png` maps to `/srv/media/logo.png`. With `alias`, the portion of the URI matching the location is replaced by the alias path. Align trailing slashes on both `location` and `alias` to avoid generating malformed paths.

### 8.3. Using request_filename to Inspect

You can add `$request_filename` to the access log to see where Nginx looks for a file. If the location is right yet the file returns 404, check:

- Whether `root` or `alias` is in effect.
- Whether the URI went through an internal redirect.
- Whether the file exists and read permissions are appropriate.
- Whether symlinks are permitted under `disable_symlinks`.
- Whether container bind mounts point to the right host directory.

## 9. proxy_pass and the URI Sent to the Backend

Choosing the right location is not enough; the URI forwarded to the upstream also depends on `proxy_pass`.

### 9.1. proxy_pass Without a URI Suffix

~~~nginx
location /api/ {
    proxy_pass http://api_backend;
}
~~~

For request `/api/users?id=7`, the backend typically receives path `/api/users?id=7` matching the processed request URI.

### 9.2. proxy_pass With a URI Suffix

~~~nginx
location /api/ {
    proxy_pass http://api_backend/;
}
~~~

Here the URI prefix matching location `/api/` is replaced by `/`. Request `/api/users?id=7` is forwarded to the backend as `/users?id=7`.

| Configuration | Client Request | URI to Backend |
| --- | --- | --- |
| `proxy_pass http://api_backend;` | `/api/users?id=7` | `/api/users?id=7` |
| `proxy_pass http://api_backend/;` | `/api/users?id=7` | `/users?id=7` |

If the backend returns 404 because a route does not exist, verify the actual path received at the backend before changing the location. Do not add or remove slashes by guessing.

## 10. Sample Configuration with Clear Ordering

The example below includes a default server, application virtual host, health endpoint, API namespace, assets, and an SPA fallback:

~~~nginx
http {
    upstream app_backend {
        server 127.0.0.1:3000;
        keepalive 16;
    }

    log_format routing escape=json
        '{'
          '"time":"$time_iso8601",'
          '"host":"$host",'
          '"server_name":"$server_name",'
          '"request":"$request",'
          '"request_uri":"$request_uri",'
          '"uri":"$uri",'
          '"request_filename":"$request_filename",'
          '"status":$status,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status"'
        '}';

    server {
        listen 80 default_server;
        listen [::]:80 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 80;
        listen [::]:80;
        server_name example.test www.example.test;

        root /srv/www/example/public;
        index index.html;
        access_log /var/log/nginx/routing.log routing;

        location = /healthz {
            access_log off;
            return 204;
        }

        location = /api {
            return 308 /api/;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend;
        }

        location ^~ /assets/ {
            try_files $uri =404;
            expires 7d;
        }

        location / {
            try_files $uri $uri/ /index.html;
        }
    }
}
~~~

This is a condensed HTTP sample for the lab. In production, add TLS, appropriate upstream addresses, timeouts, forwarded headers, and access policies matching your actual architecture. The `root` and log paths must exist with proper permissions.

With this ordering:

- Hosts matching no site enter the default server and have their connection closed.
- `example.test` and `www.example.test` enter the application virtual host.
- `/healthz` enters the exact location.
- `/api` redirects to `/api/`; `/api/...` is proxied while preserving the API prefix.
- `/assets/...` is served as static files without interference from other regex locations.
- Remaining URIs try files/directories; if absent, they fall back to `/index.html`.

## 11. Reproducing Requests to Verify Virtual Hosts

### 11.1. Sending Host Headers over HTTP

To send a request to an IP while testing a specific hostname:

~~~bash
curl -i -H 'Host: example.test' http://127.0.0.1/
curl -i -H 'Host: unknown.test' http://127.0.0.1/
~~~

The first request tests virtual host `example.test`; the second tests the default server. Use the IP/port matching Nginx's listener.

### 11.2. Using --resolve for HTTPS

~~~bash
curl -i --resolve example.test:443:203.0.113.10 \
  https://example.test/healthz
~~~

`--resolve` maps `hostname:port` to the specified IP for that curl invocation. The URL still uses `example.test`, so curl sends matching SNI and `Host` for that hostname. Replace the example IP with your environment's address.

### 11.3. Testing Different SNI and Host Values

To investigate mismatches, use `openssl s_client` to specify SNI and then send a different HTTP `Host` over the same TLS connection in a test environment:

~~~bash
openssl s_client -connect 203.0.113.10:443 \
  -servername www.example.test -quiet
~~~

After the handshake completes, type an HTTP request with `Host: api.example.test` and end headers with an empty line. This lets you observe independently the certificate selected by SNI and the virtual host handling HTTP by `Host`. Do not send sensitive data in manual simulated requests.

## 12. Inspecting the Effective Configuration

### 12.1. Using nginx -T

`nginx -T` checks the configuration and prints the full configuration after expanding include files:

~~~bash
sudo nginx -T
~~~

Focus on checking:

- `listen` directives belong to the right IP/port.
- Which server block carries `default_server`.
- Whether `server_name` is duplicated or declared in another file.
- Include order and which files are actually loaded.
- Exact/prefix/regex locations and regex declaration order.
- `rewrite`, `try_files`, `index`, `error_page`, and `proxy_pass`.

Output can contain internal hostnames, paths, and sensitive values. Do not paste raw output into public tickets/chats without redacting.

### 12.2. Distinguishing nginx -t and nginx -T

| Command | Purpose | What It Does Not Prove |
| --- | --- | --- |
| `nginx -t` | Checks syntax and ability to open config files | Does not prove requests select the right server/location |
| `nginx -T` | Validates and prints effective config after includes | Does not simulate requests or prove backends work |
| `nginx -V` | Shows version and build options | Does not show whether runtime config was reloaded |

After editing files, run `nginx -t` before reloading. `nginx -T` is very useful for reading effective configuration, but you still need test requests with real `Host`/URIs to confirm routing.

### 12.3. Checking Duplicate Server Name Warnings

After validation, inspect stderr/error logs for warnings like `conflicting server name ... ignored`. This warning indicates conflicting server names on the same listener; one declaration may be ignored. Locate all related include files, remove duplicate declarations, or merge server blocks as designed.

## 13. Access Logs for Routing Diagnostics

A dedicated log format in staging helps compare the original request, current URI, and server/location outcome:

~~~nginx
log_format routing_debug escape=json
    '{'
      '"time":"$time_iso8601",'
      '"remote_addr":"$remote_addr",'
      '"host":"$host",'
      '"server_name":"$server_name",'
      '"request":"$request",'
      '"request_uri":"$request_uri",'
      '"uri":"$uri",'
      '"args":"$args",'
      '"request_filename":"$request_filename",'
      '"status":$status,'
      '"request_time":$request_time,'
      '"upstream_addr":"$upstream_addr",'
      '"upstream_status":"$upstream_status"'
    '}';

access_log /var/log/nginx/routing-debug.log routing_debug;
~~~

Place `log_format` in the `http` context; `access_log` can be placed in `http`, `server`, or `location`. For instance, logging in the `server` context observes locations in that virtual host, except locations with their own `access_log` or disabled access logging.

`$server_name` shows the server block name handling the request; `$host` reflects the request hostname or fallback. `$request_uri` preserves the original path and query string, while `$uri` can change after internal redirects. `$request_filename` exposes wrong `root`/`alias` mappings. Upstream variables show whether the request reached the backend.

Do not log query strings, `Authorization` headers, cookies, or bodies unless necessary and protected by data-handling policies. On high-traffic systems, enable verbose debug logs only briefly and limit disk usage.

## 14. Debugging Rewrites and Locations

### 14.1. Enabling Controlled Rewrite Logging

`rewrite_log on` logs rewrite operations at the `notice` level:

~~~nginx
server {
    rewrite_log on;
    error_log /var/log/nginx/rewrite.log notice;
}
~~~

Use in staging or during a bounded investigation window. After reproducing the issue, turn it off or lower the log level to avoid disk growth and exposing request details.

### 14.2. Debug Logs

Nginx must be built with `--with-debug` for full debug logging. Inspect build options:

~~~bash
nginx -V 2>&1
~~~

If supported by the binary, you can configure `error_log ... debug;` and restrict to a test client via `debug_connection` in the `events` context, for example:

~~~nginx
events {
    debug_connection 127.0.0.1;
}
~~~

Debug logs are large and record detailed request activity; do not enable broadly in production or leave enabled longer than needed.

## 15. Step-by-Step Diagnostic Workflow

When a request returns the wrong website, file, or backend, follow this order:

1. **Record the exact request:** protocol, destination IP, port, SNI, `Host`, method, path, and query string.
2. **Confirm the listener:** find server blocks with matching `listen`; check IPv4/IPv6 and default server.
3. **Confirm the virtual host:** compare hostname with exact/wildcard/regex `server_name`; check SNI if HTTPS.
4. **Read the effective configuration:** use `nginx -T` to confirm included files and declaration order.
5. **Trace location selection:** exact first; longest prefix; check `^~`; then regexes in declaration order.
6. **Check the current URI:** compare `$request_uri` and `$uri`; look for `rewrite`, `try_files`, `index`, `error_page`, or `X-Accel-Redirect`.
7. **Check file/proxy mapping:** verify `$request_filename`, `root`/`alias`, and actual URI sent upstream.
8. **Fix one cause at a time:** keep diffs small and do not alter multiple locations simultaneously.
9. **Validate and reload:** reload only after `nginx -t` succeeds.
10. **Reproduce the same request:** verify status, body, `server_name`, upstream, and logs.

Do not start by randomly reordering files. Identify which server/location was selected using evidence before editing configuration.

## 16. Symptom and Cause Table

| Symptom | Possible Cause | Priority Check |
| --- | --- | --- |
| Unknown hostname shows default website | Default server not configured as intended | `listen ... default_server`, first server block |
| Right domain enters wrong website | Listener/hostname mismatch or duplicate `server_name` | IP/port, `$host`, `$server_name`, error log warnings |
| HTTPS returns wrong certificate | Wrong SNI or port 443 listener picked default TLS server | `openssl s_client -servername`, cert/SAN |
| `/api/users` returns static file | API prefix did not win or regex/static rule matched earlier | Longest prefix, `^~`, regex order |
| `/apix` routed to API | Overly broad `location /api` | Change to `/api/` and handle exact `/api` |
| `/assets/app.css` returns 403 | Broad CSS regex evaluated after normal prefix | Use `^~ /assets/` or fix regex |
| `/image.PNG` returns 404 | Case-sensitive regex `~` | Determine whether `~*` is required |
| `/docs` and `/docs/` produce different results | Slash policy undefined | Exact location and explicit redirect |
| Query string changes yet location stays same | Query strings do not participate in location matching | Check `$args`, do not edit location regex |
| Right location yet backend returns 404 | `proxy_pass` with/without URI suffix altered path | Log URI at backend and compare `proxy_pass` |
| File exists yet Nginx returns 404 | Wrong `root`/`alias` mapping or redirected URI | `$request_filename`, permissions, `try_files` |
| `nginx -t` passes yet routing fails | Valid syntax does not guarantee right match logic | Request matrix and access log |
| Edited file yet behavior unchanged | Nginx not reloaded or file not included | `nginx -T`, process/master, and reload |

## 17. Lab: Reproducing Location Ordering Issues

### 17.1. Preparing Two Routes

In the lab server block, add:

~~~nginx
location /api/ {
    return 200 "api-prefix\n";
}

location ~* \.(css|js|png)$ {
    return 403;
}

location / {
    return 200 "fallback\n";
}
~~~

Test:

~~~bash
nginx -t
nginx -s reload
curl -i -H 'Host: lab.example.test' http://127.0.0.1/api/users
curl -i -H 'Host: lab.example.test' http://127.0.0.1/api/logo.png
~~~

`/api/users` enters the API prefix. `/api/logo.png` has prefix `/api/`, but the prefix lacks `^~`; Nginx continues evaluating regexes and the `.png` regex is selected, returning 403.

### 17.2. Fixing with ^~

Replace:

~~~nginx
location /api/ {
    return 200 "api-prefix\n";
}
~~~

with:

~~~nginx
location ^~ /api/ {
    return 200 "api-prefix\n";
}
~~~

After `nginx -t` and reload, call `/api/logo.png` again. Prefix `/api/` has `^~`, so the `.png` regex is skipped and the response is `api-prefix`.

### 17.3. Reproducing Prefix Missing a Trailing Slash

Try:

~~~nginx
location /api {
    return 200 "api\n";
}

location / {
    return 200 "fallback\n";
}
~~~

Send requests:

~~~bash
curl -i -H 'Host: lab.example.test' http://127.0.0.1/apix
curl -i -H 'Host: lab.example.test' http://127.0.0.1/api-old
~~~

Both requests start with `/api`, so this prefix captures them. Fix using exact `/api` plus prefix `/api/` as in section 5.1 to match only the intended namespace.

### 17.4. Reproducing Default Server

Create two server blocks on the same port:

~~~nginx
server {
    listen 8081 default_server;
    server_name _;
    return 200 "default\n";
}

server {
    listen 8081;
    server_name lab.example.test;
    return 200 "lab-vhost\n";
}
~~~

Test:

~~~bash
curl -i -H 'Host: lab.example.test' http://127.0.0.1:8081/
curl -i -H 'Host: other.example.test' http://127.0.0.1:8081/
~~~

The first request returns `lab-vhost`; the second returns `default`. Try removing `default_server` and placing another block first to observe the first server block becoming the default.

### 17.5. Restoring Lab Configuration

When finished, restore the server block to its original configuration or remove test rules. Run `nginx -t`, reload, and run smoke tests on normal routes. Do not perform experiments on production listeners.

## 18. Scenario Exercises and Solutions

### Exercise 1 — Unknown Host Displays Main Website

**Scenario:** Nginx has two server blocks for `site-a.example.test` and `site-b.example.test`. Requests with `Host: unknown.example.test` return site A's content.

**Answer:** Check the default server. If `default_server` is omitted, the listener's first server block can catch unmatched hostnames. Create a dedicated default server and check both IPv4/IPv6.

### Exercise 2 — /api/avatar.png Returns 403

**Scenario:** There is a `location /api/` proxying API traffic and a regex `location ~* \.(png|jpg)$` denying image files.

**Answer:** Prefix `/api/` is recorded, yet regexes are still evaluated because the prefix lacks `^~`. If the entire API namespace must take priority, use `location ^~ /api/` or narrow the regex.

### Exercise 3 — /api-old Routed to the API Backend

**Scenario:** The configuration uses `location /api`.

**Answer:** This prefix matches every URI beginning with `/api`. Use `location = /api` for the root path and `location /api/` for child routes.

### Exercise 4 — /file.PNG Misses the Image Rule

**Answer:** Regex `~` is case-sensitive. If URLs should be case-insensitive, use `~*`; otherwise keep it case-sensitive and fix links/clients by convention.

### Exercise 5 — /api/users?id=1 and /api/users?id=2 Enter the Same Location

**Answer:** This is expected behavior. Query strings do not participate in location selection; both share path `/api/users`. Use `$args` or application logic to differentiate parameters.

### Exercise 6 — /old/item Routes to Another Backend

**Answer:** Look for `rewrite ... last`, `try_files`, `error_page`, or internal redirects. `last` starts a new location search with the rewritten URI; inspect `$uri` in logs.

### Exercise 7 — Right Certificate Yet Wrong Website Content

**Answer:** Inspect SNI and `Host`. The certificate is picked during the TLS handshake, whereas HTTP routing uses `Host`/`:authority`. Use `curl --resolve` for consistent testing.

### Exercise 8 — Static File Returns 404 Despite Existing

**Answer:** Log `$request_filename`, inspect `root`/`alias`, trailing slashes, URI normalization, and internal redirects. Check permissions and bind mounts if Nginx runs in a container.

### Exercise 9 — nginx -t Passes Yet Requests Hit the Wrong Regex

**Answer:** `nginx -t` validates syntax, not location selection simulation. Use `nginx -T`, recalculate longest prefix, `^~`, and regex order, then send test requests.

### Exercise 10 — A vhost Works on IPv4 Yet Fails on IPv6

**Answer:** Inspect `listen` directives for `0.0.0.0`, specific IPs, and `[::]`. Default servers and `server_name` must be configured consistently across each listener group used.

## 19. Pre-Conclusion and Fix Checklist

- [ ] Recorded destination IP, port, HTTP/HTTPS, SNI, `Host`, and full URI.
- [ ] Confirmed the request enters the right `listen` group.
- [ ] Identified the default server for each address/port.
- [ ] Checked exact, wildcard, and regex `server_name` entries.
- [ ] Checked duplicate server name warnings.
- [ ] Read the effective configuration via `nginx -T`.
- [ ] Applied the exact, longest prefix, `^~`, first-match regex order properly.
- [ ] Checked whether regexes are too broad or have wrong case sensitivity.
- [ ] Checked `/api` prefix vs. `/api/` and trailing slashes.
- [ ] Distinguished `$request_uri`, `$uri`, `$args`, and `$request_filename`.
- [ ] Checked `rewrite`, `try_files`, `index`, `error_page`, and named locations.
- [ ] Verified `root`, `alias`, and the URI sent to the upstream.
- [ ] Logged enough fields to verify `$host`, `$server_name`, `$uri`, and upstream.
- [ ] Fixed one cause at a time and kept the diff.
- [ ] Ran `nginx -t` before reloading.
- [ ] Reproduced the same request after reloading and verified the result.

## 20. Conclusion

Nginx selects a virtual host based on the listener and hostname; with HTTPS, SNI participates in selecting the TLS configuration before HTTP `Host` is processed. After selecting a server block, Nginx chooses a location by exact match, longest prefix, `^~` modifier, and regex order. The first matching regex wins, not the longest regex. Query strings do not participate in location matching, while rewrites and internal redirects can cause Nginx to search locations again.

When a request hits the wrong website or backend, reproduce the exact IP/port/SNI/Host/path, read the effective configuration, identify the server block, trace location selection by the algorithm, and cross-reference `$request_uri`, `$uri`, `$request_filename`, and upstream logs. Modify configuration only after gathering evidence, validate with `nginx -t`, perform a controlled reload, and re-run the exact same request to confirm.

## 21. References

- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html): server block selection by address, port, and hostname.
- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html): exact, wildcard, regex, and `server_name` priority order.
- [Nginx — Location directive](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): location selection algorithm.
- [Nginx — Rewrite module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): `rewrite`, `last`, `break`, and rewrite logs.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` and URI replacement behavior.
- [Nginx — Core module](https://nginx.org/en/docs/http/ngx_http_core_module.html): URI normalization, `root`, `alias`, `try_files`, `index`, and request variables.
- [Nginx — Debugging log](https://nginx.org/en/docs/debugging_log.html): debug builds and `debug_connection`.
