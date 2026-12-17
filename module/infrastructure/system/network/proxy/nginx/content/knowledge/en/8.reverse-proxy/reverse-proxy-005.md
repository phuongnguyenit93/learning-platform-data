# Behavior Changes to Check When `proxy_pass` Contains Variables

## 1. Why Can Adding a Variable to `proxy_pass` Change Behavior?

An Nginx reverse proxy often starts with a static configuration:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

In a standard prefix location, this sends `/api/users?q=1` to the backend as `/users?q=1`: the `/` URI part in `proxy_pass` replaces the `/api/` prefix. When deploying multiple services, an administrator may want to select the backend by hostname or a controlled condition:

~~~nginx
set $origin "http://127.0.0.1:4000";

location /api/ {
    proxy_pass $origin/;
}
~~~

At a glance, the new configuration merely swaps a static address for a variable. However, **when `proxy_pass` contains variables and also specifies a URI, Nginx uses that constructed URI directly instead of automatically replacing the location prefix as in the static case**. The second example may send `/` to the backend instead of `/users?q=1`.

That is just one of several differences. If the variable contains a **hostname**, Nginx may need a runtime DNS resolver; if it contains a **backend URL taken from the client**, SSRF/open proxy risks emerge; if switching from `http` to `https`, SNI and upstream certificate verification must be checked.

This lesson belongs to the **Reverse proxy** chapter in the **NETWORK_PROXY_NGINX** module, aimed at operating Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; related topics like caching, WebSocket, gRPC, access control, rate limiting, logging, and backend diagnostics are also connected where relevant.

**Objectives:** After studying, you will be able to:

1. Accurately predict the URI a backend receives when `proxy_pass` is static or contains variables.
2. Distinguish `$request_uri`, `$uri`, `$is_args`, and `$args` when rewrites are present.
3. Determine when a `resolver` is needed and when a target name refers to a named upstream.
4. Check HTTP Host, TLS SNI, upstream certificates, redirects, and caching when selecting backends dynamically.
5. Design an allowlist so clients cannot dictate arbitrary target hostnames/IPs/ports.
6. Test branches using an Nginx mock backend, `curl`, and access/error logs.

## 2. Three Routing Steps Before Nginx Talks to the Backend

~~~mermaid
flowchart TD
    A["Client GET /api/users?q=1"] --> B["Virtual server by listen and Host/SNI"]
    B --> C["location /api/"]
    C --> D["Evaluate proxy_pass expression"]
    D --> E{"Contains variables?"}
    E -->|"No"| F["Static URI rules\nand prefix replacement if applicable"]
    E -->|"Yes"| G["Resolve scheme, host:port,\nand specified URI part"]
    G --> H["Select upstream group,\nliteral IP, or runtime DNS"]
    F --> I["HTTP/TLS to backend"]
    H --> I
    I --> J["Response Nginx returns to client"]
~~~

There are two hops to distinguish: **client → Nginx** and **Nginx → upstream**. The domain used to select the frontend virtual host on Nginx does not default to the hostname Nginx uses when connecting to the backend.

| Component | Role | Example |
| --- | --- | --- |
| `listen` and `server_name` | Selects the virtual server receiving the request. | `api.example.test:443` |
| `location` | Processes the URI inside the selected server. | `location /api/` |
| `proxy_pass` | Selects protocol, upstream, and backend URI construction. | `http://127.0.0.1:4000` |
| `proxy_set_header Host` | Determines the HTTP Host header the backend sees. | `$host` or backend name |
| `proxy_ssl_name`, `proxy_ssl_server_name` | Name and SNI for the TLS hop to upstream. | `api.internal.example` |
| `resolver` | Resolves dynamic hostnames when needed. | Trusted internal DNS |

A variable-based `proxy_pass` is not an external redirect; the browser does not receive HTTP 301/302 or change its URL. Nginx still accepts the request and actively connects to the backend.

## 3. Static URI Rules as a Baseline

Consider two mutually exclusive configurations in a prefix location:

~~~nginx
# Approach A: proxy_pass with URI part "/".
location /api/ {
    proxy_pass http://127.0.0.1:4000/;
}
~~~

~~~nginx
# Approach B: proxy_pass without URI part.
location /api/ {
    proxy_pass http://127.0.0.1:4000;
}
~~~

When the URI has not been rewritten beforehand, typical outcomes are:

| Request | Approach A: with URI `/` | Approach B: without URI |
| --- | --- | --- |
| `/api/users` | `/users` | `/api/users` |
| `/api/v1/items?id=4` | `/v1/items?id=4` | `/api/v1/items?id=4` |
| `/api/health` | `/health` | `/api/health` |

With a static `proxy_pass` **with a URI**, Nginx identifies the prefix corresponding to the location and replaces it with the URI in `proxy_pass`. With the **no-URI** form, the request URI is usually forwarded as sent by the client if not rewritten; if the URI was modified by a rewrite or internal redirect, Nginx may send the current URI according to the corresponding rules.

In particular, `rewrite ... break` inside the same location can change the URI without re-selecting a location; in that case, prefix replacement of a static URI-bearing `proxy_pass` also follows special rules. Always read **both `rewrite` and `proxy_pass` together**.

## 4. Matrix: Variable-Based `proxy_pass` and Trailing Slashes

Assume:

~~~nginx
set $origin "http://127.0.0.1:4000";
~~~

With request `GET /api/users?q=1` in `location /api/`, no rewrite, and a working backend, compare the options:

| Configuration | Expected Backend URI | Explanation |
| --- | --- | --- |
| `proxy_pass http://127.0.0.1:4000/;` | `/users?q=1` | **Static** config, replaces `/api/` prefix. |
| `proxy_pass $origin;` | `/api/users?q=1` | Has a variable, **does not specify a new URI**. |
| `proxy_pass $origin/;` | `/` | Has a variable and `/` URI is supplied verbatim. |
| `proxy_pass $origin$request_uri;` | `/api/users?q=1` | URI constructed from original request. |
| `proxy_pass $origin$uri$is_args$args;` | `/api/users?q=1` | URI constructed from current values. |

Crucial point to remember: with a **variable-based `proxy_pass`**, when a URI part is present in the target, Nginx sends the URI constructed **by that exact expression**, rather than automatically replacing the `/api/` prefix like a static `proxy_pass`. Consequently, changing a line from:

~~~nginx
proxy_pass http://127.0.0.1:4000/;
~~~

to:

~~~nginx
proxy_pass $origin/;
~~~

is **a behavior change**, not just a stylistic change. If the backend expects `/users` and receives `/`, you may encounter HTTP 404, a root landing page, or an unexpected redirect.

When opting for variables, write down the **URI contract** as a concrete example: "client sends `/api/users?q=1`, what must the backend receive?" Only then choose `$request_uri`, `$uri$is_args$args`, or an explicitly built path.

### Note on Interpreting the "URI Part"

In `http://127.0.0.1:4000/`, the trailing slash is the `/` URI part. In `http://127.0.0.1:4000`, no URI part is explicitly specified. If `$origin` itself already includes a path, appending `/` or `$request_uri` can produce an invalid URI; inspect the entire string after variable interpolation.

## 5. Choosing Between `$request_uri` and `$uri$is_args$args`

Two URI variables are often confused:

- `$request_uri`: original URI from the client, usually **including the query string** and preserving original request formatting.
- `$uri`: **current** normalized URI, without query; changeable via `rewrite` or internal redirects.
- `$args`: current query string, modifiable by rewrites.
- `$is_args`: `?` when the current query is non-empty, otherwise empty string.

Suppose the original request is:

~~~http
GET /legacy/users?lang=vi HTTP/1.1
Host: api.example.test
~~~

The following location uses a rewrite:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /v2/$1 break;

    # Choose one proxy option below.
}
~~~

In this case:

~~~text
$request_uri  = /legacy/users?lang=vi
$uri          = /v2/users
$args         = lang=vi
$is_args$args = ?lang=vi
~~~

Two options produce different results:

~~~nginx
# Backend receives the original URI.
proxy_pass $origin$request_uri;
~~~

~~~nginx
# Backend receives the current URI after rewrite.
proxy_pass $origin$uri$is_args$args;
~~~

Decision table:

| Goal | Approach |
| --- | --- |
| Keep original request path + query | Consider `$request_uri`. |
| Send URI modified by `rewrite` | Consider `$uri$is_args$args`. |
| Send a fixed endpoint | Construct the specific URI, e.g., `/health`. |
| Simple prefix stripping in a prefix location | Consider a **static** URI-bearing `proxy_pass`, avoiding unnecessary rewrites. |

If using `proxy_pass $origin;` **without a URI part**, Nginx applies proxy rules for the original URI or current modified URI depending on context; do not assume it always equals `$request_uri`.

Because `$uri` is normalized, it can differ from `$request_uri` on percent-encoding, double slashes, or dot segments. For signed URLs, encoding-sensitive APIs, or access control policies, test those edge cases explicitly rather than only simple ASCII paths.

### When `rewrite` Alters the Query

A `rewrite` replacement can add query parameters, append old ones, or suppress appending via a trailing `?`. Thus `$args` can also change. Sending `$uri$is_args$args` gives the backend the **current** query; sending `$request_uri` gives the backend the **original** query. This can be a critical difference for pagination, filtering, or request signing.

## 6. Runtime DNS: Passing `nginx -t` Does Not Guarantee Requests Succeed

Variables can produce backend hostnames that Nginx only discovers **at request processing time**:

~~~nginx
set $backend_host "api.service.internal";

location / {
    proxy_pass http://$backend_host$request_uri;
}
~~~

If the host value is not a literal IP and does not match a declared `upstream` group name, Nginx normally requires a **`resolver` to resolve dynamic names**. Without an appropriate resolver, the configuration can pass `nginx -t` yet return **502 Bad Gateway** at runtime, with an error log entry like `no resolver defined to resolve ...`.

Example with internal DNS:

~~~nginx
http {
    # Replace 10.0.0.53 with the environment's actual DNS address.
    resolver 10.0.0.53 valid=30s;
    resolver_timeout 2s;

    server {
        listen 8080;
        server_name api.example.test;

        location / {
            set $backend_host "api.service.internal";
            proxy_set_header Host $backend_host;
            proxy_pass http://$backend_host$request_uri;
        }
    }
}
~~~

`10.0.0.53` is **illustrative only**; if that DNS does not exist or is unreachable, requests still fail. `valid=30s` overrides how long Nginx treats DNS results as valid; `resolver_timeout` limits resolution wait time. DNS lookup results can be cached, so not every request triggers a fresh DNS query.

In a Docker network with embedded DNS, `127.0.0.11` is often used:

~~~nginx
resolver 127.0.0.11 valid=10s;
~~~

Do not blindly copy this address onto a Linux host, VM, or arbitrary Kubernetes pod/container: the environment's real DNS may differ.

### Three Distinct Target Types

| Variable Evaluates To | Runtime DNS for That Value? | Notes |
| --- | --- | --- |
| `127.0.0.1:4000` | No; literal IP. | Loopback belongs to Nginx's own network namespace. |
| `api_pool`, with `upstream api_pool { ... }` declared | No runtime DNS needed to resolve the **group name**. | Servers inside the group follow their own rules. |
| `api.service.internal`, not a declared group | Usually requires an Nginx resolver. | DNS A/AAAA, TTL, egress, and reachability apply. |

An upstream group can be declared:

~~~nginx
upstream api_pool {
    server 127.0.0.1:4000;
    server 127.0.0.1:4001;
}
~~~

If a variable evaluates to `api_pool`:

~~~nginx
set $pool "api_pool";
proxy_pass http://$pool$request_uri;
~~~

Nginx can use the defined group rather than querying DNS for the group name. An `upstream` group brings capabilities such as round robin, limits, failure behavior, or keepalive per its configuration. A variable generating an arbitrary hostname **does not automatically become a load-balanced or health-checked group**.

### What to Test with Dynamic Hostnames

1. Does the dynamic host have a real DNS record and can Nginx's resolver reach it?
2. Is the resolved IP reachable from **Nginx**, not just the administrator's workstation?
3. Are AAAA records returned when IPv6 networking is unusable?
4. When DNS changes IPs, does Nginx update within the expected cache validity?
5. When DNS times out or connections fail, are logs and HTTP statuses clear enough to diagnose?

`nginx -t` checks syntax, not whether every `map` branch or runtime-only hostname is valid and reachable.

## 7. HTTP Host and TLS to the Backend Are Separate Concerns

Suppose a client requests `https://api.example.com`, and Nginx proxies to `https://api.service.internal`.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    C->>N: HTTPS, SNI api.example.com
    Note over C,N: Inbound TLS
    N->>B: HTTPS, backend host api.service.internal
    Note over N,B: Outbound TLS and separate HTTP Host
    B-->>N: HTTP response inside TLS
    N-->>C: HTTPS response
~~~

Nginx may set the upstream HTTP Host from `$proxy_host` when not overridden; thus the Host seen by the backend may not match the Host sent by the client. Decide intentionally:

~~~nginx
# Backend recognizes public hostname:
proxy_set_header Host $host;
~~~

or:

~~~nginx
# Backend requires internal hostname:
proxy_set_header Host api.service.internal;
~~~

The Host header is not TLS SNI. With `https://` to an upstream, also check:

~~~nginx
set $backend_host "api.service.internal";

proxy_pass https://$backend_host$request_uri;
proxy_ssl_server_name on;
proxy_ssl_name $backend_host;
proxy_ssl_verify on;
proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
proxy_set_header Host $backend_host;
~~~

The example only depicts directives in an appropriate context; add a resolver when needed, supply a real CA file/certificate, and verify the backend serves HTTPS on that port. `proxy_ssl_server_name on;` enables sending SNI; `proxy_ssl_name` sets the name used for upstream TLS; `proxy_ssl_verify on;` enforces certificate verification against the configured trust store.

**Do not confuse them:** `ssl_certificate`/`ssl_certificate_key` on the client-facing virtual host is one thing; `proxy_ssl_*` for backend connections is another. Switching `proxy_pass` from HTTP to HTTPS does not automatically verify backend certificates or align hostname/SNI.

If targets are chosen dynamically per request, make sure **every** hostname in the allowlist has a valid certificate and appropriate Host/SNI policies.

## 8. Security: Never Let Clients Choose Target URLs

A severe vulnerability is using a client-supplied query parameter or Host as the upstream target:

~~~nginx
# DO NOT apply to a public proxy.
location /fetch {
    proxy_pass $arg_url;
}
~~~

or:

~~~nginx
# DO NOT trust client Host to choose a backend dynamically.
proxy_pass http://$http_host;
~~~

Such configurations can turn Nginx into an **open proxy** or **SSRF (server-side request forgery)** vector: outsiders can make Nginx connect to loopback IPs, internal services, metadata endpoints, or unauthorized hostnames/ports. Nginx validating Host syntax does not mean Host is a trustworthy input for deciding network destinations.

### Selecting Targets from an Allowlist with `map`

Define in `http`:

~~~nginx
map $host $selected_origin {
    default          "";
    app.example.test "http://127.0.0.1:3000";
    api.example.test "http://127.0.0.1:4000";
}
~~~

Apply inside a lab server block:

~~~nginx
server {
    listen 127.0.0.1:8080 default_server;
    server_name app.example.test api.example.test;

    # In this example, if is only used with return in server context.
    if ($selected_origin = "") {
        return 421;
    }

    location / {
        proxy_set_header Host $host;
        proxy_pass $selected_origin$request_uri;
    }
}
~~~

`map` returns only the two administrator-defined URLs; any other Host receives 421 instead of triggering arbitrary DNS lookups. When dynamic routing is not required, using two server blocks with static `proxy_pass` is usually simpler and easier to audit.

Beyond the allowlist, control **schemes, ports, target networks, outbound firewalls, and DNS integrity**. Even an allowed hostname carries risk if its DNS record can be manipulated to point to a sensitive internal network. Never forward `Authorization`, cookies, or tokens to untrusted backends.

## 9. Redirects, Caching, Keepalive, and Protocols in Dynamic Proxying

### 9.1. Backend `Location` Headers

A backend may return:

~~~http
HTTP/1.1 302 Found
Location: http://127.0.0.1:4000/login
~~~

Public clients should not be redirected to internal IPs. `proxy_redirect` can rewrite `Location` and `Refresh` per configuration. However, **`proxy_redirect default;` is not permitted when `proxy_pass` contains variables**, so you cannot copy that line verbatim and expect Nginx to infer a static mapping.

Either configure the backend to emit proper public URLs, or define explicit `proxy_redirect` rules, for instance scoped to a known backend:

~~~nginx
proxy_redirect ~^http://127\.0\.0\.1:4000(/.*)$ https://api.example.com$1;
~~~

With multiple backends, inspect all `Location` values, cookie `Domain`/`Path` attributes, and internal redirects to prevent leaking private hostnames or paths.

### 9.2. Cache Keys When Backends Are Chosen by Variable

If multiple hostnames or tenants share an Nginx cache, a cache key missing hostname/route context can cause one app's response to be served to another. Example for **publicly cacheable resources** only, once all other cache policies are verified:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri|$selected_origin";
~~~

Do not treat adding `$host` to a key as sufficient for caching private data. Evaluate `Authorization`, cookies, HTTP methods, response-varying headers, `Cache-Control`, `proxy_cache_bypass`, and `proxy_no_cache`. For APIs returning per-user data, the safest default is **do not cache** unless the data contract explicitly allows it.

### 9.3. Load Balancing, Retries, Keepalive, and Timeouts

Replacing a multi-server `upstream` group with a dynamic URL pointing to a single host can inadvertently drop load balancing and failover policies. Review `weight`, `max_fails`, `fail_timeout`, `proxy_next_upstream`, and runtime upstream state.

When using upstream keepalive, also check `proxy_http_version`, `Connection`, and connection reuse behavior for your Nginx version/modules. Do not assume a variable lets Nginx pool sockets arbitrarily across targets. Timeouts (`proxy_connect_timeout`, `proxy_send_timeout`, `proxy_read_timeout`) also need to fit each backend.

For POST/PUT or requests whose bodies have started transmitting, **retrying to another backend can cause duplicate side effects**. Evaluate idempotency, retry conditions, and API contracts before adjusting retries.

### 9.4. WebSocket and gRPC

A location proxying WebSocket over HTTP/1.1 requires proper upgrade settings, timeouts, and a compatible backend:

~~~nginx
# Declared in http.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

~~~nginx
# Declared in HTTP server.
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
    proxy_read_timeout 1h;

    proxy_pass $selected_origin$request_uri;
}
~~~

The dynamic target must actually support WebSocket at the forwarded URI. A quick GET returning 200 does not prove WebSocket handshakes succeed.

For gRPC, configure `grpc_pass` alongside appropriate HTTP/2 and backend protocol settings; **never convert a gRPC route into a plain HTTP `proxy_pass` solely to use a variable**. Test with a real gRPC client, including streaming if applicable.

## 10. Lab: Two Simulated Nginx Backends, Multiple `proxy_pass` Styles

This lab requires only one Nginx instance: port **18080** acts as reverse proxy, while **18181** and **18182** act as two URI-echoing backends. No public DNS, Docker, TLS, or external app is needed.

**Prerequisites:** Nginx installed; loopback ports free; configuration placed inside the proper `http` context with no conflicting `listen` or `upstream` names; log path writable. Suitable for lab learning, not production configuration.

### 10.1. Complete Configuration

Place the following content directly inside a file included by `http`; **do not nest `http { }` if the file is already inside the `http` context**:

~~~nginx
map $host $lab_origin {
    default           "";
    frontend.lab.test "http://127.0.0.1:18181";
    api.lab.test      "http://127.0.0.1:18182";
}

log_format dynamic_proxy_trace
    'host=$host method=$request_method '
    'original="$request_uri" uri="$uri" args="$args" '
    'origin="$lab_origin" proxy_host="$proxy_host" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status"';

server {
    listen 127.0.0.1:18080 default_server;
    server_name frontend.lab.test api.lab.test;

    access_log /var/log/nginx/dynamic-proxy-lab.log dynamic_proxy_trace;

    if ($lab_origin = "") {
        return 421;
    }

    # 1. Preserve original request URI.
    location /original/ {
        proxy_set_header Host $host;
        proxy_pass $lab_origin$request_uri;
    }

    # 2. Use current URI after rewrite.
    location /rewritten/ {
        rewrite ^/rewritten/(.*)$ /v2/$1 break;

        proxy_set_header Host $host;
        proxy_pass $lab_origin$uri$is_args$args;
    }

    # 3. Common pitfall: fixed "/" URI.
    location /root-only/ {
        proxy_set_header Host $host;
        proxy_pass $lab_origin/;
    }

    # 4. Variable with no URI part.
    location /no-uri/ {
        proxy_set_header Host $host;
        proxy_pass $lab_origin;
    }
}

# First echo backend.
server {
    listen 127.0.0.1:18181;
    server_name frontend-lab-backend;

    location / {
        default_type text/plain;
        return 200 "backend=frontend host=$host uri=$request_uri\n";
    }
}

# Second echo backend.
server {
    listen 127.0.0.1:18182;
    server_name api-lab-backend;

    location / {
        default_type text/plain;
        return 200 "backend=api host=$host uri=$request_uri\n";
    }
}
~~~

Both `$lab_origin` values are **literal IPs**, so the lab needs no Nginx DNS resolver for them. This isolates URI semantics before introducing dynamic DNS.

### 10.2. Validate and Apply

For Nginx managed by systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Only reload when `nginx -t` succeeds.** If Nginx is stopped, start it via your normal service workflow. In containers without systemd, use your container's Nginx reload mechanism. Verify `ss` shows listeners on `127.0.0.1:18080`, `127.0.0.1:18181`, and `127.0.0.1:18182`.

### 10.3. Two Hostnames, Two Backend Targets

~~~bash
curl -i --resolve frontend.lab.test:18080:127.0.0.1 \
  'http://frontend.lab.test:18080/original/users?lang=vi'

curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/original/users?lang=vi'
~~~

Expected response bodies:

~~~text
backend=frontend host=frontend.lab.test uri=/original/users?lang=vi

backend=api host=api.lab.test uri=/original/users?lang=vi
~~~

Both requests enter listener 18080. `map` selects backend 18181 or 18182 by hostname, while `$request_uri` preserves the client-sent URI.

### 10.4. Rewritten URI Case

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/rewritten/users?lang=vi'
~~~

Expected output:

~~~text
backend=api host=api.lab.test uri=/v2/users?lang=vi
~~~

Because `rewrite ... break` modifies the current URI and `proxy_pass` uses `$uri$is_args$args`, the backend receives `/v2/users?lang=vi`. If replaced with `$request_uri`, the backend would receive the original `/rewritten/users?lang=vi`.

### 10.5. Testing the Trailing Slash Effect

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/root-only/users?lang=vi'
~~~

Expected output:

~~~text
backend=api host=api.lab.test uri=/
~~~

`proxy_pass $lab_origin/;` specifies the URI `/`. Neither the `/root-only/` remainder nor the query is automatically re-appended the way a static `proxy_pass` behaves.

### 10.6. Variable Without a URI Part

~~~bash
curl -i --resolve api.lab.test:18080:127.0.0.1 \
  'http://api.lab.test:18080/no-uri/users?lang=vi'
~~~

Expected output:

~~~text
backend=api host=api.lab.test uri=/no-uri/users?lang=vi
~~~

For an unrewritten request, the target URL has no URI part, so Nginx forwards the client's URI under the corresponding proxy rules.

### 10.7. Host Outside Allowlist

~~~bash
curl -i --resolve stranger.lab.test:18080:127.0.0.1 \
  'http://stranger.lab.test:18080/original/users'
~~~

The expected result is HTTP **421** from Nginx and **no connection** to backends 18181/18182. `map` returns an empty string for unknown hostnames, and `if` at server level simply executes `return 421`.

### 10.8. Verifying with Logs

~~~bash
sudo tail -n 50 /var/log/nginx/dynamic-proxy-lab.log
~~~

Illustrative line:

~~~text
host=api.lab.test method=GET original="/rewritten/users?lang=vi" uri="/v2/users" args="lang=vi" origin="http://127.0.0.1:18182" proxy_host="127.0.0.1:18182" status=200 upstream="127.0.0.1:18182"
~~~

Never rely solely on HTTP 200 to confirm correctness: a default backend might return 200 even when the URI is lost. Cross-check **backend name**, **echoed URI**, **`$upstream_addr`**, and access/error logs.

## 11. Extending One Risk Factor at a Time

After the literal IP lab, change **one factor at a time**.

### 11.1. Testing Dynamic DNS

Replace one target in `map` with a real test service hostname:

~~~nginx
map $host $lab_origin {
    default       "";
    api.lab.test  "http://api.service.internal:4000";
}
~~~

Add the real environment's resolver:

~~~nginx
resolver 10.0.0.53 valid=10s;
resolver_timeout 2s;
~~~

`10.0.0.53` is an illustrative IP and must be replaced. Test sequentially: DNS succeeds and backend works; DNS unreachable; DNS succeeds yet backend refuses connections. Each produces distinct errors and should not be lumped together as "Nginx is broken."

### 11.2. Testing a Named Upstream Group

~~~nginx
upstream api_primary {
    server 127.0.0.1:4000;
    server 127.0.0.1:4001;
}

map $host $backend_group {
    default          "";
    api.example.test api_primary;
}
~~~

In a location guarded against empty values:

~~~nginx
proxy_pass http://$backend_group$request_uri;
~~~

Verify that the `api_primary` group is used by Nginx and observe which backend handles requests. Group names are not arbitrary DNS hostnames; group selection is a routing decision that must be constrained by an allowlist.

### 11.3. Testing an HTTPS Backend

Switch the target scheme to `https://` in an environment with a valid TLS upstream, verifying certificate hostname, SNI, `proxy_ssl_verify`, CA, and `Host` header. Never disable certificate verification as a way to declare TLS testing successful.

## 12. Test Matrix When Switching from Static to Variable-Based `proxy_pass`

| Scenario | Example | What to Confirm |
| --- | --- | --- |
| Basic URI | `/api/users` | Backend path matches the contract. |
| Query | `/api/users?q=x&page=2` | Query is neither lost nor duplicated. |
| Rewrite | `/legacy/a` to `/v2/a` | Deliberately picked original URI vs. current URI. |
| Trailing slash | `$origin` vs. `$origin/` | Does not collapse every URI into `/`. |
| Encoding | `/api/a%2Fb` | Path meaning is not unexpectedly altered. |
| Backend selection | App vs. API Host | Correct `$upstream_addr` and application. |
| Unknown Host | `Host: unknown.test` | Rejected; does not become an open proxy. |
| Runtime DNS | Unresolvable host | Fails cleanly, never routes to another target. |
| DNS IP change | Updated TTL/record | Resolver and connections update per policy. |
| Upstream TLS | `https://backend` | SNI, CA, and certificate hostname accurate. |
| Redirects/cookies | 302 + `Location` | Does not leak internal IP or wrong domain/path. |
| Caching | Same path, different tenant | No leakage of personalized data. |
| POST/PUT | Request with body | No misrouting or unintended side-effect retries. |
| WebSocket/gRPC | Stream/upgrade | Correct handler and protocol. |
| Monitoring | 200/404/502/504 | Know whether failure is URI, DNS, socket, or TLS. |

### Safe Rollout Workflow

~~~mermaid
flowchart TD
    A["Define allowlist and expected URI"] --> B["nginx -t"]
    B --> C{"Check passed?"}
    C -->|"No"| D["Fix configuration"]
    D --> B
    C -->|"Yes"| E["Reload in test environment"]
    E --> F["curl various Hosts/URIs/queries"]
    F --> G["Compare backend echo + logs"]
    G --> H{"Routing and security right?"}
    H -->|"No"| D
    H -->|"Yes"| I["Test DNS/TLS/cache/retry failures"]
    I --> J["Controlled rollout"]
~~~

Because variables are evaluated at runtime, **`nginx -t` does not replace testing real requests**. With a multi-branch `map`, test every branch, including `default` and empty values.

## 13. Quick Diagnosis by Symptom

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| After adding variable, API receives `/` | `proxy_pass $origin/;` is used. | Echo URI at backend and compare with static config. |
| Rewrite runs yet backend receives old URI | Used `$request_uri` instead of `$uri$is_args$args`. | Log both variables and query string. |
| `nginx -t` succeeds yet runtime returns 502 | Missing resolver, DNS failure, connection refused, or TLS error. | Error log; distinguish resolution/connect/handshake failures. |
| Log shows `no resolver defined to resolve` | Dynamic host needs runtime DNS. | Check upstream group, `resolver`, and real DNS. |
| Backend receives wrong Host | Default proxy Host or incorrect `proxy_set_header`. | Echo Host at backend; inspect `$proxy_host` and `$host`. |
| Upstream HTTPS SSL failure | Wrong SNI, CA, or certificate hostname. | Check `proxy_ssl_server_name`, `proxy_ssl_name`, and cert verification. |
| Client redirected to internal IP | Incorrect `Location` header. | Backend redirects and explicit `proxy_redirect`. |
| Proxy connects to arbitrary hosts | Variable takes client input without allowlist. | Block egress/SSRF, enforce DNS and origin controls. |
| Cache returns wrong response | Wrong cache key or tenant/user policy. | Check `$upstream_cache_status`, key, Authorization/cookies. |
| Load balancing disappears | Variable points to single IP instead of upstream group. | Check group, server weights, and `$upstream_addr`. |
| Config edits have no effect | Wrong included file, instance, reload, or CDN cache. | Run `nginx -T`, check service logs and `curl --resolve`. |

### Logging When Investigating Root Causes

In `http`:

~~~nginx
log_format variable_proxy_debug
    'host=$host method=$request_method '
    'original="$request_uri" current="$uri" args="$args" '
    'target="$lab_origin" proxy_host="$proxy_host" '
    'status=$status upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'cache="$upstream_cache_status"';
~~~

Inside the server block:

~~~nginx
access_log /var/log/nginx/variable-proxy-debug.log variable_proxy_debug;
~~~

`$lab_origin` is a variable from the lab; replace it with the real variable in use. Logs may expose internal IPs, query strings containing tokens, and user data; only record or share in accordance with system security policies.

## 14. Self-Check

**Question 1.** Why can `proxy_pass http://127.0.0.1:4000/;` and `proxy_pass $origin/;` send different paths inside `location /api/`?

**Question 2.** With `$origin="http://127.0.0.1:4000"` and request `/api/items?q=1`, what URI does `proxy_pass $origin$request_uri;` send?

**Question 3.** After `rewrite ^/legacy/(.*)$ /v2/$1 break;`, which variable expression fits if the backend must receive the new `/v2/...` URI?

**Question 4.** Why can `nginx -t` report OK while requests using dynamic hostnames still return 502?

**Question 5.** Which targets usually do not need Nginx runtime DNS resolution: literal IP, named upstream, or DNS hostname generated from a variable?

**Question 6.** What risk does `proxy_pass http://$http_host;` introduce on a public proxy?

**Question 7.** Does `proxy_set_header Host $host;` automatically enable SNI and verify upstream certificates?

**Question 8.** Why is `proxy_redirect default;` not a valid choice when `proxy_pass` contains variables?

**Question 9.** With multiple tenants, why can a cache key consisting solely of the URI be dangerous?

**Question 10.** In the lab, what URI can request `/root-only/users?lang=vi` be forwarded as to the backend?

**Question 11.** When the backend returns 404 yet Nginx already connected to the right IP, what factors should be checked?

**Question 12.** Why is HTTP 200 insufficient to prove a dynamic proxy works properly?

### Reference Answers

1. Static URI-bearing configs can replace the location prefix; variable-based configs with a specified URI use that URI verbatim instead of replacing the prefix.
2. `/api/items?q=1`, because `$request_uri` is the original URI.
3. `$uri$is_args$args` reflects the current URI and query after the rewrite.
4. DNS resolver, DNS records, connectivity, and backend TLS are runtime conditions not exhaustively verified by `nginx -t`.
5. Literal IPs and declared `upstream` group names normally do not need a resolver to resolve the **target name itself**; dynamic DNS hostnames outside a declared group usually require a resolver.
6. It can create SSRF/open proxy vulnerabilities, letting clients force Nginx to connect to sensitive internal IPs/ports.
7. No. Host is an HTTP header; SNI and upstream TLS verification have separate directives.
8. `default` is disallowed with variable-based `proxy_pass`; use explicit redirects or have the backend emit proper public URLs.
9. The same URI across two tenants/hostnames can have different or private content; a key lacking tenant/host context can leak data.
10. Usually `/`, because the URI part in `proxy_pass $lab_origin/;` is `/`.
11. URI/query, Host header, application base path, HTTP method, caching, and how the backend routes requests.
12. A default backend or cache can return 200 even when the wrong origin/URI was chosen; cross-check backend echoes, logs, and error cases.

**Conclusion:** whenever adding variables to `proxy_pass`, verify along the chain **variable value → upstream URL → constructed URI/query → DNS or upstream group → HTTP Host/TLS → redirects/caching/policy → real requests and logs**. A small syntax change can alter both the path and network/security boundaries.
