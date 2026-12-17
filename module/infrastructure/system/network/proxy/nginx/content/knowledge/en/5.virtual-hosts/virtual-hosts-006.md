# Distinguishing `$host`, `$http_host`, and `$server_name` in Nginx

## 1. One request, three domain-name variables

Nginx can serve multiple websites and APIs over the same IP address and port. When configuring virtual hosts, reverse proxies, HTTPS redirects, or logging, three variables are easily confused: **`$host`**, **`$http_host`**, and **`$server_name`**.

Imagine a client sends:

~~~http
GET /api/users HTTP/1.1
Host: shop.example.test:8080
~~~

The request enters an Nginx block declaring:

~~~nginx
server {
    listen 8080;
    server_name shop.example.test www.shop.example.test;
    # ...
}
~~~

In this normal HTTP/1.1 scenario:

| Variable | Typical value | Data source |
| --- | --- | --- |
| `$host` | `shop.example.test` | Hostname determined by Nginx from the request, with fallback rules |
| `$http_host` | `shop.example.test:8080` | Value of the HTTP `Host` header field sent by the client |
| `$server_name` | `shop.example.test` | Configured server name Nginx uses for the request |

The three values look similar because the request matched the primary domain name. When a client calls an alias, includes a port, omits Host, or sends an unfamiliar domain, they can differ dramatically.

This is core knowledge in the **Virtual host** section of the `NETWORK_PROXY_NGINX` module. Choosing the right variable directly impacts `proxy_set_header`, domain handling at backends, HTTPS redirects, multi-tier CDNs/proxies, TLS, access control, and log-based diagnostics.

**Learning objective:** after this lesson, learners can accurately explain the source of each variable, predict values in typical requests, choose the appropriate variable when proxying or redirecting, and self-verify using `curl` and access logs.

## 2. How Nginx selects a virtual host before computing variables

An HTTP connection arriving at Nginx is first classified by the IP address and port the server listens on. Among the `server` blocks matching that address/port, Nginx uses the server name extracted from the request to select the virtual host. If no matching name is found, it uses the **default server** for that address/port pair.

~~~mermaid
flowchart TD
    A["Client connects to IP:port"] --> B["Server group with matching listen"]
    B --> C{"Domain in request<br/>matches server_name?"}
    C -->|Yes| D["Select matching server"]
    C -->|No| E["Select default_server<br/>of that IP:port"]
    D --> F["Process location, proxy, and response"]
    E --> F
~~~

In HTTP/1.x, Nginx can determine the server name from an absolute-form request line or from the `Host` header. Thus, virtual host selection cannot be described simply as "Nginx always looks at `$http_host` and compares it with `server_name`." With HTTP/2 or HTTP/3, authority names also involve the `:authority` pseudo-header and corresponding protocol rules.

Example:

~~~nginx
server {
    listen 80 default_server;
    server_name fallback.example.test;
    return 200 "default virtual host\n";
}

server {
    listen 80;
    server_name app.example.test www.app.example.test;
    return 200 "application virtual host\n";
}
~~~

- `Host: app.example.test` or `Host: www.app.example.test` normally selects the second server.
- `Host: unknown.example.test` matches neither name and selects the first server.
- `default_server` is declared on `listen`, tied to an address/port rather than a specific domain name. If omitted, one server in the group acts as default per Nginx rules.
- `server_name _;` is commonly used as a placeholder name in default servers, but `_` **is not a special wildcard**. The catch-all behavior comes from `default_server`, not from the `_` character.

Only after determining the matching server does Nginx apply most location/upstream processing configurations for the request. We must separate **the name the client requested** from **the name of the server that was selected**.

## 3. `$http_host`: the Host header value from the request

`$http_host` belongs to the `$http_*` variable group used to read HTTP request headers. The `host` part refers to the `Host` header name.

~~~http
GET /products HTTP/1.1
Host: Store.Example.Test:8080
~~~

In standard HTTP/1.1, `$http_host` represents the value received in the `Host` field, including `:8080` if sent by the client. It reflects client-side data and can preserve the header value's casing; **it should not be treated as a normalized hostname safe to use directly in URLs or security policies**.

When an HTTP/1.0 request lacks a `Host` header, `$http_host` may be an empty string. In other protocols or request forms, particularly involving HTTP/2/HTTP/3 authority, check behavior on your actual Nginx version instead of assuming every pseudo-header is reflected identically to an HTTP/1.1 `Host` line.

Key traits to remember:

1. Its value comes from **client-sent request data**, not from the declared `server_name`.
2. In standard cases, the string can include the **port**, such as `example.test:8443`.
3. If the corresponding header is absent, the value may be empty; the variable does not automatically substitute the virtual host name.
4. Clients can send a Host that does not match what the application expects. Nginx may reject syntactically invalid headers, yet syntactic acceptance does not prove Host belongs to a trusted domain list.

**When to use?** Only forward `$http_host` to the backend when the backend genuinely needs the exact provided Host value (e.g., needing to preserve the public port) **and** the infrastructure has appropriate Host/authority validation rules.

## 4. `$host`: hostname with priority order and fallback value

By Nginx's definition of `$host`, the hostname is resolved **in order**:

1. Host name from the **request line**, if the request line contains it (e.g., HTTP/1.x absolute-form).
2. If not in the request line, host name from the **`Host`** header.
3. If still unavailable, the server name Nginx determined matches the request (fallback).

For a typical HTTP request with `GET /path HTTP/1.1` and `Host: app.example.test:8080`, `$host` is normally `app.example.test`: **without the port**. Nginx processes the hostname for routing and matching purposes; do not assume `$host` always preserves every character identically to `$http_host`.

### Why is `$host` useful for reverse proxies?

Example where the backend needs the front-end domain name:

~~~nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:9000;
}
~~~

If the client requests `app.example.test:8080`, the backend typically receives the header:

~~~http
Host: app.example.test
~~~

`:8080` is absent because `$host` was chosen. This works well when the backend needs the hostname for routing or URL generation without the public port. If the application **needs to retain the port**, forwarding `$http_host` after domain validation may be more appropriate.

`$host` has a fallback when Host is absent, yet **it is not a request-origin authentication variable**. Its value can still come from a client-supplied hostname. Using `$host` directly to build redirects, password-reset links, or absolute paths without domain checks can introduce security bugs.

### Example with a request line containing a host name

In HTTP/1.1, most browsers send origin-form request targets:

~~~http
GET /products HTTP/1.1
Host: app.example.test
~~~

A special proxy or client might use an absolute-form request line:

~~~http
GET http://app.example.test:8080/products HTTP/1.1
Host: alias.example.test
~~~

When accepted and handled by Nginx under these rules, `$host` prioritizes the hostname in the request line (`app.example.test`), while `$http_host` reflects the header (`alias.example.test`). This case shows `$host` is not simply "`$http_host` minus the port." Absolute-form request targets have specific HTTP rules and conflicting hostnames should not be intentionally crafted in normal operations; the example mainly illustrates priority order.

## 5. `$server_name`: configured name of the virtual host that accepted the request

`$server_name` is **the name of the Nginx server that accepted the request**, coming from the selected virtual host configuration. For a `server` block declaring multiple names, this variable usually reflects the primary name in the declaration (in simple examples, the first name listed), rather than changing for each alias the client uses.

~~~nginx
server {
    listen 8080;
    server_name app.example.test alias.example.test;

    location / {
        return 200 "server=$server_name host=$host\n";
    }
}
~~~

When the client sends `Host: alias.example.test`, two typical values are:

~~~text
$host        = alias.example.test
$server_name = app.example.test
~~~

This does not mean the alias failed to match: both hostnames select the same server block, while `$server_name` represents that block's configured name.

When a server is selected via the `default_server` fallback, `$server_name` still describes the server that was selected. For instance, if the default server has `server_name fallback.example.test;`, a request with `Host: unknown.example.test` can yield:

~~~text
$http_host   = unknown.example.test
$host        = unknown.example.test
$server_name = fallback.example.test
~~~

Therefore **`$server_name` is not proof the client sent a valid Host**. A request with an unfamiliar Host can still land in the default server. Moreover, wildcards or regex in `server_name` have specific behaviors; do not treat `$server_name` as a canonical public URL across every complex configuration.

**When to use?** This variable is useful for labeling the selected virtual host in logs, distinguishing configuration blocks, and in policies needing to know which logical server is handling the request. If the goal is a fixed public hostname, a literal or explicit allowlist mapping is usually easier to control.

## 6. Comparison table for typical scenarios

Suppose Nginx has exactly two servers both listening on `127.0.0.1:8088`:

~~~nginx
server {
    listen 127.0.0.1:8088 default_server;
    server_name fallback.example.test;
    # ...
}

server {
    listen 127.0.0.1:8088;
    server_name app.example.test alias.example.test;
    # ...
}
~~~

With an origin-form request line (e.g., `GET /inspect HTTP/1.1`), and no special rewrites:

| Scenario | `$http_host` | `$host` | `$server_name` |
| --- | --- | --- | --- |
| `Host: app.example.test` | `app.example.test` | `app.example.test` | `app.example.test` |
| `Host: alias.example.test:8088` | `alias.example.test:8088` | `alias.example.test` | `app.example.test` |
| `Host: unknown.example.test` | `unknown.example.test` | `unknown.example.test` | `fallback.example.test` |
| HTTP/1.0, without `Host` | Empty | `fallback.example.test` | `fallback.example.test` |
| `Host: fallback.example.test:8088` | `fallback.example.test:8088` | `fallback.example.test` | `fallback.example.test` |

Values in the table assume the exact server blocks, protocols, and headers stated. If using HTTP/2, an upstream proxy modifying Host, absolute-form request lines, or wildcard/regex `server_name`, inspect the specific context.

### What happens when a request lacks Host?

HTTP/1.1 requires Host/authority per protocol rules, and Nginx may return `400 Bad Request` if the request lacks required info or is malformed. To observe fallback in a controlled way, use **HTTP/1.0 without a Host header** in the lab. Do not read the table as a guarantee that malformed HTTP/1.1 requests will always process normally.

### When does an empty value cause problems?

An empty `$http_host` can cause issues when using:

~~~nginx
proxy_set_header Host $http_host;
~~~

In Nginx, a `proxy_set_header` with an empty value prevents that header from being forwarded to the upstream. An HTTP/1.1 backend or framework requiring Host may reject the request. Using `$host` usually provides a helpful fallback, though an explicit domain policy must still be chosen.

## 7. Lab reproducing the three variables with Nginx config

The lab below uses port `8088` on loopback, requiring no public DNS changes or backend. Place the `server` blocks below inside the **`http` context** of a working test Nginx environment. Do not put them inside another `server` block.

~~~nginx
# Inside http:
log_format host_probe
    'status=$status request="$request" '
    'host="$host" http_host="$http_host" server_name="$server_name"';

server {
    listen 127.0.0.1:8088 default_server;
    server_name fallback.example.test;
    access_log logs/host-probe.log host_probe;

    location = /inspect {
        default_type text/plain;
        return 200 "host=$host\nhttp_host=$http_host\nserver_name=$server_name\n";
    }
}

server {
    listen 127.0.0.1:8088;
    server_name app.example.test alias.example.test;
    access_log logs/host-probe.log host_probe;

    location = /inspect {
        default_type text/plain;
        return 200 "host=$host\nhttp_host=$http_host\nserver_name=$server_name\n";
    }
}
~~~

`log_format` must be inside `http`; `server` blocks are sibling blocks inside `http`. The log path `logs/host-probe.log` is illustrative and depends on the Nginx prefix: write permissions and an existing directory are required. You can replace it with an absolute path to the log directory in your test environment.

Check syntax:

~~~bash
sudo nginx -t
~~~

Once validation succeeds, apply the config using the test environment's mechanism (e.g., `sudo systemctl reload nginx` if Nginx is managed by systemd). The reload command must affect the right Nginx process and avoid occupying another service's port.

### Test 1 — Primary domain

~~~bash
curl -si \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8088/inspect
~~~

Expected body:

~~~text
host=app.example.test
http_host=app.example.test
server_name=app.example.test
~~~

### Test 2 — Alias with port

~~~bash
curl -si \
  -H 'Host: alias.example.test:8088' \
  http://127.0.0.1:8088/inspect
~~~

Expected body:

~~~text
host=alias.example.test
http_host=alias.example.test:8088
server_name=app.example.test
~~~

This test distinguishes **the port in the Host header** from **the primary name in the server configuration**.

### Test 3 — Host matching no virtual host

~~~bash
curl -si \
  -H 'Host: unknown.example.test' \
  http://127.0.0.1:8088/inspect
~~~

Expected body:

~~~text
host=unknown.example.test
http_host=unknown.example.test
server_name=fallback.example.test
~~~

This is an important operational example: seeing `$server_name=fallback.example.test` in access logs does not guarantee the client called `fallback.example.test`. The client may have sent an entirely different Host that was handled by the default server.

### Test 4 — HTTP/1.0 without Host

~~~bash
curl --http1.0 -si \
  -H 'Host:' \
  http://127.0.0.1:8088/inspect
~~~

`-H 'Host:'` tells curl not to send a Host header in this test. Expected body:

~~~text
host=fallback.example.test
http_host=
server_name=fallback.example.test
~~~

From this you see `$host` still receives a fallback value while `$http_host` is empty.

### Test 5 — Using a domain name in the URL without editing DNS

~~~bash
curl -si \
  --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/inspect
~~~

`--resolve` lets curl connect to the specified IP while still sending the matching domain and port in the HTTP request. In this lab, `$http_host` is normally `app.example.test:8088`, `$host` is `app.example.test`, and `$server_name` is `app.example.test`.

After each test, cross-check the response against the access log to confirm the selected server and the `Host` field entering Nginx.

## 8. Choosing a variable when reverse proxying

Suppose the API runs at `127.0.0.1:9000` and should only accept requests going through the public virtual host `app.example.test`.

### Option A — Forward requested hostname, strip port

~~~nginx
server {
    listen 8088;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Suitable when the backend needs the hostname and does not depend on the client-used port. However, `$host` still reflects client data in some scenarios; server config and default handling of unknown Hosts must be controlled.

### Option B — Keep Host header with port

~~~nginx
location /api/ {
    proxy_set_header Host $http_host;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Suitable when the application needs the externally exposed port, such as `app.example.test:8088`. The trade-off is that `$http_host` depends directly on the sent header, can be empty, and is not normalized to a bare hostname. A valid-host policy is needed before using it.

### Option C — Set a fixed Host for the backend

~~~nginx
location /api/ {
    proxy_set_header Host app.example.test;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Suitable when the upstream requires a fixed hostname, regardless of which domain the client used to connect. This is clear for single-canonical-domain apps, though it will not reflect the user's exact domain when the same backend serves multiple tenants or multiple valid hosts.

### Option D — Use the name of the selected virtual host

~~~nginx
location /api/ {
    proxy_set_header Host $server_name;
    proxy_pass http://127.0.0.1:9000;
}
~~~

In an example with `server_name app.example.test alias.example.test;`, the outgoing Host can be `app.example.test` even if the client called the alias. This is an intentional choice when wanting the server's configured identity instead of the client-requested name. However, with wildcards, regex, and default servers, do not assume `$server_name` is always the canonical hostname the system needs.

| Backend requirement | Common choice | Notes |
| --- | --- | --- |
| Needs request hostname, no port needed | `$host` | Enforce domain allowlist |
| Needs to preserve client-sent port | `$http_host` | Can be empty or carry unexpected values |
| Accepts only a fixed backend hostname | Literal `app.example.test` | Easy to determine, does not serve dynamic names |
| Wants to pass Nginx virtual host name | `$server_name` | May differ from alias called by client |

**Note on inheritance:** if you set multiple `proxy_set_header` directives at `server`, declaring a `proxy_set_header` inside `location` stops custom values of the same directive from the parent level from being automatically inherited into that location. Place all needed headers at the same level or use an appropriate `include` snippet.

## 9. Building redirect URLs: an error-prone case

Consider this configuration:

~~~nginx
server {
    listen 80 default_server;
    server_name app.example.test;

    return 308 https://$host$request_uri;
}
~~~

Many people use `$host` thinking it always equals `app.example.test`. In reality, when a request carries `Host: other.example.test` and falls into the default server, `$host` can be `other.example.test`. Nginx then builds a Location pointing to the client-supplied hostname. Consequences can include unintended redirects or Host-header poisoning risks in sensitive flows.

If the application has only one official hostname, **use a canonical literal**:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 80 default_server;
    server_name _;
    return 444;
}
~~~

`444` is an Nginx-specific behavior code that closes the connection without sending an HTTP response; use only when operational policy fits. In this exercise, it illustrates separating valid requests from unexpected Hosts. Real HTTPS configuration also requires a server on 443, certificates, and matching TLS policies.

For **multi-tenant** applications accepting many dynamic domains, you cannot hardcode one domain for every request. The system should have a registered, verified set of hostnames and clear tenant mapping. Avoid using an arbitrary Host to build authentication URLs, password-reset emails, or redirects.

## 10. HTTPS, SNI, and multiple proxy tiers

The domain in HTTP Host **differs from** the domain sent by the client via SNI (Server Name Indication) during the TLS handshake. In Nginx with SSL support, the `$ssl_server_name` variable can reflect the name sent by the client in SNI when present.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx HTTPS
    participant B as Backend
    C->>N: TLS handshake (SNI: app.example.test)
    N-->>C: Matching TLS certificate
    C->>N: GET /api (Host or :authority)
    Note over N: Select HTTP virtual host and location
    N->>B: HTTP request, Host per proxy_set_header
    B-->>N: HTTP response
    N-->>C: Response over TLS
~~~

There are cases where SNI, HTTP Host/authority, and the configured server name do not match. Certificate selection occurs during the TLS handshake, before Nginx receives the full HTTP request. Therefore:

- `$host` is not the variable holding SNI.
- `$server_name` describes the selected HTTP server and does not necessarily equal the name the client put in SNI.
- `$http_host` reflects the Host field per request processing, not synonymous with SNI.
- For HTTPS servers, verifying certificate/vhost requires checking `listen 443 ssl`, SNI, and Nginx policies; do not inspect just one domain variable after the request enters a location.

If Nginx sits behind a CDN or a load balancer that already terminated TLS, Nginx may only receive HTTP from the upstream tier. In that case, `$scheme` at Nginx can be `http` even though users visited `https://` publicly. Alongside Host, headers like `X-Forwarded-Host`, `X-Forwarded-Proto`, and `X-Forwarded-For` require a trusted proxy model. **Never take headers sent by an arbitrary client as ground truth for original hostname, scheme, or IP.**

## 11. Logging to detect virtual host confusion

When troubleshooting wrong-domain redirects or backends receiving abnormal Hosts, logging both the client-requested name and the configured server name is very helpful.

Example in `http` context:

~~~nginx
log_format vhost_trace
    '$remote_addr "$request" status=$status '
    'host="$host" http_host="$http_host" server_name="$server_name" '
    'upstream="$upstream_addr" upstream_status="$upstream_status"';

server {
    listen 80;
    server_name app.example.test alias.example.test;

    access_log /var/log/nginx/vhost-trace.log vhost_trace;

    location / {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Example signals:

| Log shows | Can be inferred | Verification step |
| --- | --- | --- |
| `host=alias.example.test`, `server_name=app.example.test` | Client called alias; request hit right multi-name server | Check alias list and upstream Host |
| `host=unknown.example.test`, `server_name=fallback.example.test` | Request entered default server | Check `listen default_server`, client Host, and unknown-name policy |
| `http_host=app.example.test:8088`, `host=app.example.test` | Host header had port; `$host` stripped port | Check if backend requires keeping port |
| `http_host=""`, `host=fallback.example.test` | Likely request sent no Host and Nginx fell back | Check protocol, request line, and reproduce test |
| `upstream_status=502` with valid Host | Error may be in backend/connection/protocol, not hostname variables alone | Read error log and test upstream directly |

Logs can contain client-supplied Host values; avoid passing unvalidated strings into downstream systems with sensitive formatting, and follow log policies. When needing to inspect exactly what the client sent, combine access logs, `curl -v`, and backend logs.

### Quick checks via command line

~~~bash
# Version, modules, and build options
nginx -V 2>&1

# Configuration currently read by Nginx, including included files
sudo nginx -T

# Syntax check before reload
sudo nginx -t
~~~

Commands apply only to the corresponding binary/config; if Nginx starts with custom `-p` or `-c` flags, pass those exact flags when checking. `nginx -T` output may contain internal details, so do not share it verbatim without reviewing.

## 12. Misconceptions to avoid

1. **"`$host` always equals `$http_host`."** False when Host has a port, the header is absent, or the request line contains a hostname.
2. **"`$server_name` is the Host the client sent."** Incorrect; it is the configured server name that was selected. Aliases or default servers can create differences.
3. **"When a request enters the default server, `$host` automatically changes to the default name."** Only true when fallback is needed because the request had no valid hostname source. If the client sends an unknown but valid Host, `$host` usually retains that hostname.
4. **"Having `server_name _;` means a wildcard matching every domain."** False; `_` is just a regular placeholder name. `default_server` on `listen` decides the default server.
5. **"`$host` was checked by Nginx, so using it in arbitrary URLs is safe."** False; Nginx handles hostname syntax, not application domain allowlist policies.
6. **"Keeping `Host` is enough for HTTPS."** Insufficient; SNI, certificates, external scheme, and trusted proxies are separate pieces of information.
7. **"`nginx -t` PASS means the backend will receive the right Host."** `nginx -t` checks configuration, not business routing or backend expectations. Real requests must be tested.

## 13. Applied exercises

### Exercise 1 — Predict variable values

Given configuration:

~~~nginx
server {
    listen 8080 default_server;
    server_name default.example.test;
}

server {
    listen 8080;
    server_name api.example.test api-alt.example.test;
}
~~~

Fill in `$host`, `$http_host`, and `$server_name` for each request with an origin-form request line:

1. `Host: api.example.test`.
2. `Host: api-alt.example.test:8080`.
3. `Host: not-registered.example.test`.
4. HTTP/1.0 without `Host`.

**Suggested answers:**

| Case | `$host` | `$http_host` | `$server_name` |
| --- | --- | --- | --- |
| 1 | `api.example.test` | `api.example.test` | `api.example.test` |
| 2 | `api-alt.example.test` | `api-alt.example.test:8080` | `api.example.test` |
| 3 | `not-registered.example.test` | `not-registered.example.test` | `default.example.test` |
| 4 | `default.example.test` | Empty | `default.example.test` |

### Exercise 2 — Choosing Host for upstream

A backend generates absolute URLs for users accessing via `http://app.example.test:8088`. You configure:

~~~nginx
proxy_set_header Host $host;
~~~

Answer: will the backend receive port `8088` in `Host`? If keeping the port is required, which approach do you choose, and what conditions must be checked?

**Answer:** for normal requests, `$host` is `app.example.test`, so the backend does not receive `:8088`. You can use `proxy_set_header Host $http_host;` when truly needing to keep the raw incoming Host value, while verifying whether Host belongs to accepted domains/ports, whether it can be empty, and whether upstream proxies modify headers. Another option is defining the public hostname/port in application configuration if the service has only one official origin.

### Exercise 3 — Finding a redirect bug

Suppose the default server uses:

~~~nginx
server {
    listen 80 default_server;
    server_name app.example.test;
    return 301 https://$host$request_uri;
}
~~~

If a client sends `Host: unexpected.example.test`, Location can point to `https://unexpected.example.test/...`. Fix this to redirect only supported hostnames to `https://app.example.test`, while unknown hostnames go to the default server with separate handling.

**Answer:** create a `server` dedicated to `app.example.test` (and valid aliases if any), using `return 308 https://app.example.test$request_uri;`; put a separate `default_server` to reject or handle unknown names per policy. Do not use an unchecked `$host` variable as the redirect destination domain.

### Exercise 4 — Practical verification

In a lab environment, use the `/inspect` configuration from Section 7 and run the four `curl` tests. For each request, record the response, access log line, and selected server block. Compare these values against the prediction table. Then change `proxy_set_header Host $host;` to `Host $http_host;` on **a test backend**, observing the difference when the client includes a port in Host. Do not edit production configs to complete this exercise.

## 14. Choosing the right variable in operations

Before writing a directive that uses a domain name, answer: do we need **the hostname requested by the client**, **the Host header value including port**, or **the name of the Nginx server block that handled it**? If needing the request hostname with fallback, consider `$host`. If needing the Host header with port, consider `$http_host` and validate input. If needing the label of the serving virtual host, use `$server_name`. If needing a canonical hostname for redirects or security-sensitive content, consider using a literal or mapping a trusted domain list.

When an error occurs, trace the path **request target / Host / authority → selected `listen` and `server_name` → values of the three variables → `proxy_set_header`/redirect → backend or response → access/error log**. This analysis explains how the same Nginx configuration can serve many domains yet still pass the wrong Host or generate bad redirects when one value is misunderstood.
