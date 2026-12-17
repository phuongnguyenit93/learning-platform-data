# Default Values and Configuration Inheritance Across Nginx Levels

## 1. Why Can a Configuration Look Right Yet Behave Wrong?

Suppose an application runs behind Nginx. An operator sets `proxy_set_header Host $host;` at the `server` level, then adds a separate `proxy_set_header Upgrade $http_upgrade;` inside `location /ws/` to serve WebSocket. As a result, the WebSocket backend receives a different `Host` header than expected. The cause may lie in **configuration inheritance rules**: with `proxy_set_header`, declaring a directive at a lower level prevents *that entire group of directives* from the parent level from being inherited into that level.

Similarly, adding `add_header Cache-Control ...` inside a `location` can make security headers defined at `server` disappear; a `location /api/fast/` may receive its timeout from `server` rather than from a sibling `location /api/` right next to it.

Therefore, understanding **default values**, **configuration levels**, and **directive-specific inheritance rules** is essential for reliable Nginx configuration across web servers, reverse proxies, upstreams, HTTPS, caching, WebSocket, gRPC, rate limiting, and logging.

After this lesson, learners can:

1. Distinguish Nginx default values from values declared in files and values actually applied to a request.
2. Identify the `main`, `http`, `server`, `location`, `upstream`, and `stream` contexts; know which levels accept which directives.
3. Predict inheritance for single-value directives and multi-line directive groups.
4. Recognize risks when modifying `proxy_set_header`, `add_header`, `allow`/`deny`, `limit_req`, and when using `include`.
5. Verify configurations using `nginx -t`, `nginx -T`, test requests, and logs.

## 2. Three Sources of Configuration Values

A directive can obtain its value from three different sources:

| Source | Example | What to remember |
| --- | --- | --- |
| **Module default** | `client_max_body_size` has a default value when omitted | Determined by Nginx/module and version; not necessarily shown in files |
| **Inherited from parent context** | `proxy_read_timeout 30s;` in `http` applies down to `server` and `location` unless overridden | Must check inheritance rules of **the specific directive** |
| **Explicitly declared at current level** | `proxy_read_timeout 10s;` in `location /api/` | Usually takes precedence for that context, though not all directives are single-valued |

Call the final value used for a request the **effective value**. To find it, determine which `server` and `location` match the request, then apply each module's configuration merging rules.

A common misconception: `nginx -T` prints **the directives declared in the configuration and `include` files**. It does not output a complete table of default values applied by modules after context merging. Thus, not seeing a line in `nginx -T` does not prove that feature is disabled or set to 0.

### Default Values Are Not Universal Across Versions

For instance, Nginx HTTP documentation typically describes `client_max_body_size` as defaulting to `1m`: request bodies larger than the threshold may cause Nginx to return `413 Request Entity Too Large`. However, distribution-provided configuration files may **already set another value**, and specific versions or extended modules may handle things differently. To draw conclusions on a real system, check the version, loaded configuration, and behavior on the target path.

Do not assume all timeout defaults are identical. For example, `proxy_connect_timeout` measures the time to establish a connection to an upstream, whereas `proxy_read_timeout` measures the wait between consecutive reads from an upstream; they are separate directives with different timing conditions.

## 3. Nginx Configuration Context Tree

In HTTP configuration, typical levels take this form:

~~~mermaid
flowchart TD
    MAIN["main (topmost level)"]
    MAIN --> EVENTS["events"]
    MAIN --> HTTP["http"]
    MAIN --> STREAM["stream (if supported)"]
    HTTP --> GLOBAL["Shared directives in http"]
    HTTP --> UPS["upstream"]
    HTTP --> S1["server: app.example.test"]
    HTTP --> S2["server: admin.example.test"]
    S1 --> L1["location /"]
    S1 --> L2["location /api/"]
    S1 --> L3["location /api/upload/"]
    STREAM --> TS["TCP/UDP server"]
~~~

The diagram shows **valid contexts**, not that `location` blocks share an inheritance chain. Two sibling blocks `location /api/` and `location /api/upload/` at the same `server` level are normally separate configuration branches, even though their paths share a prefix.

General structure example:

~~~nginx
# main context
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # http context
    client_max_body_size 2m;

    upstream api_backend {
        server 127.0.0.1:8080;
    }

    server {
        # server context
        listen 80;
        server_name app.example.test;

        location /api/ {
            # location context
            proxy_pass http://api_backend;
        }
    }
}
~~~

Context has two distinct implications:

- **Validity:** `worker_processes` belongs in `main`; HTTP `upstream` is a block in `http`; HTTP `proxy_pass` typically goes in `location`. Misplacement can cause `directive is not allowed here`.
- **Inheritance:** some directives declared at `http` provide defaults for enclosed `server` and `location` blocks, though this depends on the module.

`server` in `http` and `server` in `stream` serve two different protocols. HTTP directives in `http` do not carry over into `stream`, nor does a TCP/UDP `proxy_pass` inherit HTTP headers.

## 4. Basic Rule: Single-Value Directives

For many directives **carrying a single inheritable value**, a more specific level overrides a parent level's value; a level without a declaration receives the value from its nearest effective ancestor.

The example below sits inside `http`:

~~~nginx
proxy_read_timeout 30s;
client_max_body_size 1m;

server {
    listen 80;
    server_name app.example.test;

    proxy_read_timeout 20s;
    client_max_body_size 2m;

    location /api/ {
        proxy_read_timeout 45s;
        proxy_pass http://127.0.0.1:8080;
    }

    location /api/fast/ {
        proxy_pass http://127.0.0.1:8081;
    }

    location /api/upload/ {
        client_max_body_size 20m;
        proxy_pass http://127.0.0.1:8082;
    }
}
~~~

Assuming requests match the expected locations (without regex rules, rewrites, or other configuration intervening), the effective values are:

| Request | Selected location | `proxy_read_timeout` | `client_max_body_size` |
| --- | --- | --- | --- |
| `/api/users` | `/api/` | `45s` declared in location | `2m` inherited from server |
| `/api/fast/ping` | `/api/fast/` | `20s` inherited from server | `2m` from server |
| `/api/upload/file` | `/api/upload/` | `20s` from server | `20m` declared in location |

**Key takeaway:** `/api/fast/` is a location declared alongside `/api/`. It does not inherit `proxy_read_timeout 45s` just because its URI begins with `/api/`. Among sibling locations, URI matching picks which location is used; Nginx then merges the chosen location's settings with its actual ancestor contexts.

`client_max_body_size` limits the **request body**, not total response size. `proxy_read_timeout` is the wait between successive read operations from upstream, not the total execution limit for the entire request. Knowing a directive's exact meaning is just as important as knowing its inherited value.

## 5. Critical Rule: Directive Groups Inherited as a Whole

Some directives can be declared multiple times to build a list of headers or rules. In those modules, a common merging rule is:

> If **no directive of that group exists at the current level**, inherit the parent level's group; if **at least one directive exists at the current level**, the current level uses its own group and does not automatically append from the parent level.

This rule is especially critical for `proxy_set_header` and `add_header` across many Nginx versions. It differs completely from what users expect if they think of each line as an independent key.

### 5.1. `proxy_set_header`: Adding One Line Can Drop the Others

Suppose the configuration sits in `http`:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location /ws/ {
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_pass http://127.0.0.1:8081;
    }
}
~~~

Result:

- `location /api/` declares no `proxy_set_header`, so it **inherits all four lines** from `server`.
- `location /ws/` has its own `proxy_set_header`, so it **does not inherit the four lines** from `server`. Nginx still has proxy module default rules/headers; thus, do not deduce that omitted headers necessarily vanish completely. What is certain is that the **custom values at server level** are not inherited as the author expected.

To fix this, declare all headers needed by the backend inside `location /ws/`:

~~~nginx
# http context: variable applies Upgrade only when client requests it
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Replaces location /ws/ inside server from the previous example
location /ws/ {
    proxy_pass http://127.0.0.1:8081;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 1h;
}
~~~

`map` is an `http`-context directive, while `location` belongs inside a `server`. These two snippets live in **two different configuration scopes**. When sharing many headers, you can put `proxy_set_header` lines into a snippet file and `include` it in each appropriate location to reduce duplication. Keep in mind that the snippet is inserted into the exact context where `include` appears.

### 5.2. `add_header`: Risk of Losing Security Headers

Suppose the `server` level sets security headers:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "no-referrer" always;

    location / {
        return 200 "Home\n";
    }

    location /static/ {
        add_header Cache-Control "public, max-age=3600" always;
        return 200 "Static asset\n";
    }
}
~~~

Under traditional `add_header` inheritance:

| Path | Custom Nginx `add_header` set |
| --- | --- |
| `/` | Inherits `X-Content-Type-Options` and `Referrer-Policy` from server |
| `/static/` | Only location's `Cache-Control`; the two security headers from server are not added automatically |

`always` allows `add_header` to apply to status codes where it normally would not add headers; `always` **does not alter inheritance rules**.

The broadly compatible fix for older Nginx versions is to repeat the needed header group:

~~~nginx
location /static/ {
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "no-referrer" always;
    add_header Cache-Control "public, max-age=3600" always;
    return 200 "Static asset\n";
}
~~~

Some newer Nginx releases support `add_header_inherit` with `merge` mode, changing how parent headers are combined. **Do not use this directive out of habit on every machine**: verify the actual running Nginx version, because older versions do not recognize `add_header_inherit`. Whichever feature is used, verify the final headers with real requests.

On public systems, add one more caution: HSTS (`Strict-Transport-Security`) should only be returned over HTTPS with a verified policy, duration, and domain scope; do not blindly copy an HSTS line from examples without understanding its impact.

### 5.3. `allow`/`deny`: Incorrect Overrides Can Widen Access

The HTTP access module permits multiple `allow` and `deny` lines. Its rule is: rules from the parent level are inherited **only if the current level contains no `allow` or `deny` rules**.

~~~nginx
server {
    listen 80;
    server_name admin.example.test;

    allow 10.0.0.0/8;
    deny all;

    location /admin/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location /health/ {
        allow 192.0.2.0/24;
        proxy_pass http://127.0.0.1:8081;
    }
}
~~~

`/admin/` inherits both rules from `server`. However, `/health/` has an `allow` rule at the location level, so it does not inherit `deny all` from `server`. In access module semantics, a request matching no rule is normally allowed to proceed; therefore, this example **does not guarantee `/health/` permits only 192.0.2.0/24**.

If the policy requires accepting only that range, declare it completely:

~~~nginx
location /health/ {
    allow 192.0.2.0/24;
    deny all;
    proxy_pass http://127.0.0.1:8081;
}
~~~

Test both an allowed IP and a denied IP in an appropriate test environment. With Nginx behind a CDN or load balancer, the IP seen by the access module also depends on real-IP configuration and trusted proxies.

### 5.4. `limit_req`: Limit Lists Also Depend on Level

`limit_req` rules are inherited from the parent level **only when the current level has no `limit_req`**. Declaring a new limit in a location can stop the server-wide limit from applying to that location:

~~~nginx
# In http context:
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
limit_req_zone $binary_remote_addr zone=login_ip:10m rate=2r/s;

server {
    listen 80;
    server_name app.example.test;

    limit_req zone=per_ip burst=20 nodelay;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location /login/ {
        limit_req zone=login_ip burst=3 nodelay;
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

In the example, `/api/` inherits `per_ip`; `/login/` uses `login_ip` declared at the location and does not automatically add `per_ip`. If both limits are wanted on `/login/`, configure both `limit_req` directives there appropriately and verify the behavior on your version.

`limit_req_zone` must be declared in the `http` context to allocate shared state memory; it is not a "default" directive rewritten inside location. `limit_req_status` can set the response status code, such as `429`, so clients recognize rate-limited requests.

## 6. Directives That Do Not Inherit Along `http → server → location`

Do not treat every directive in a file as a property you can hoist to `http` and expect to cascade downward:

| Directive/block | Typical context | Why single-value inheritance reasoning does not apply |
| --- | --- | --- |
| `load_module` | `main` | Loads module code, not a setting per HTTP location |
| `events` | `main` | Connection-handling block, not an HTTP location parent |
| `upstream` (HTTP) | `http` | Defines a named backend pool; locations **reference** it via `proxy_pass` |
| `listen`, `server_name` | HTTP `server` | Selects virtual host, not a default value per location |
| `location` | HTTP `server` or supported nested location | Selects handling by URI; sibling locations do not inherit from one another |
| `proxy_pass` (HTTP) | HTTP `location` and certain special contexts | Specifies proxy handler; meaningless as a timeout in `http` |
| `map` | `http` | Declares expression-based variable mapping; not a per-server setting |
| `stream` | `main` | Independent TCP/UDP processing branch separate from `http` |
| `ssl_certificate` | TLS contexts permitted by module | Has its own inheritance rules and conditions; involves handshake and virtual host selection |

Other directives such as `error_page`, `access_log`, or `proxy_cache` also have special behavior when enabled/disabled or when multiple entries are defined. When unsure, check the directive's documentation for your version rather than applying a blanket "lower level always wins" rule to everything.

## 7. `include` Inserts Contents at the Call Site

`include` does not create a new scope. Nginx reads directives from the included file as if they were written directly at the `include` line in the configuration.

For example, if `/etc/nginx/conf.d/app.conf` contains:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

It is usually included inside `http` in the main file:

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

Thus `server` in `app.conf` sits in the `http` context. Moving that same `include` up to `main` may fail because an HTTP `server` block is invalid at that level.

### Using a Snippet to Share Headers

Suppose a snippet `/etc/nginx/snippets/proxy-headers.conf` contains:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

When both common headers and WebSocket headers are needed in the same `location`, you can write:

~~~nginx
location /ws/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_pass http://127.0.0.1:8081;
}
~~~

**This example assumes** `$connection_upgrade` has been created with `map` in `http` and the snippet actually exists. The lines inside the snippet are placed in the same context as the two extra `proxy_set_header` lines, so the whole header group is configured at the same level, avoiding lost inheritance.

Distinguish the two mechanisms:

- **Inheritance** is how Nginx/modules merge contexts when building effective configuration.
- **`include`** is a file organization and directive insertion mechanism; it has no independent "inheritance" semantics.

Consequently, files may look tidy yet still misbehave if a snippet is included in an invalid context, loaded twice, contains directives meant for multiple scopes, or unintentionally overrides a header group.

## 8. Default Settings and Headers from the Backend

When Nginx acts as a reverse proxy, two header directions must be considered:

1. **Request headers sent to backend:** sent by the client and preserved/replaced/added by Nginx according to `proxy_set_header`, proxy rules, and protocol rules.
2. **Response headers sent to client:** may originate from the backend, or be added/hidden/modified by Nginx via directives like `add_header`, `proxy_hide_header`, caching, and filters.

Do not confuse `proxy_set_header` with `add_header`:

| Directive | Primary stage | What is it for? |
| --- | --- | --- |
| `proxy_set_header Host $host;` | Request **Nginx → backend** | Passes the domain name the application needs to know |
| `proxy_set_header X-Forwarded-Proto $scheme;` | Request **Nginx → backend** | Reports the client-side scheme observed by Nginx |
| `add_header Cache-Control "no-store" always;` | Response **Nginx → client** | Adds cache-policy-related response header |
| `proxy_hide_header X-Powered-By;` | Response **backend → Nginx → client** | Prevents forwarding a specified response header from the backend |

When inspecting responses with "unexpected" headers, inspect both Nginx configuration and the backend's direct response. A header appearing in `curl -I` does not necessarily come from `add_header`; the backend or an upstream proxy may have added it.

**Be careful with HTTPS:** `$scheme` reflects the protocol between the direct peer and Nginx. If TLS terminates at a load balancer or CDN in front and Nginx receives HTTP, `$scheme` at Nginx may be `http`. In that case, do not trust an arbitrary client's `X-Forwarded-Proto` header; explicitly define trusted proxies and header propagation policies across tiers.

## 9. Distinguishing Declared Values from Actual Behavior

A configuration that appears to have the right values may still not apply to the request under test:

- **Wrong virtual host:** `server_name` does not match the domain, so Nginx uses the default server on the matching address/port pair.
- **Wrong location:** regex locations, exact matches, or priority prefixes change which location is selected; you cannot judge solely by declaration order.
- **Rewrites or internal redirects:** the request may be re-evaluated in another context/location.
- **Wrong context:** a directive sits in a disallowed block and `nginx -t` fails.
- **Wrong file loaded:** edits were made to a file not included, or a different Nginx binary is being checked than the one serving traffic.
- **Different module/version:** inheritance behavior or newer directives do not exist in the current Nginx version.
- **Multiple proxy hops:** headers, IP, or TLS were modified before reaching the Nginx instance under inspection.

### Systematic Verification Workflow

**Step 1 — Identify binary and version**

~~~bash
nginx -V 2>&1
~~~

Check version and relevant configure options (HTTP SSL, HTTP/2, stream, dynamic modules, etc.). Do not assume all standard modules must appear as explicit `--with-...` flags.

**Step 2 — Inspect the configuration actually read by Nginx**

~~~bash
sudo nginx -T
~~~

`nginx -T` tests and prints configuration files and includes. Output may expose internal details or sensitive data, so run only in authorized environments and handle logs/output carefully. It does not precompute an "effective config" merged per request.

**Step 3 — Validate syntax before applying**

~~~bash
sudo nginx -t
~~~

Reload only when validation passes. On Linux systems using systemd, the command is typically:

~~~bash
sudo systemctl reload nginx
~~~

The reload command depends on how Nginx is managed; containers or manual installations may apply changes differently. Confirm the new processes have picked up the configuration.

**Step 4 — Test the exact host and path**

Example requests against an HTTP Nginx listening on `127.0.0.1:80`:

~~~bash
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/api/health

curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/static/logo.css
~~~

URLs, ports, and files are hypothetical; adjust to your real configuration. For HTTPS, use `https://`, port 443, and certificates trusted in your test environment. `curl -I` sends HEAD and can differ from an application's GET behavior; when you need both response body and headers, use `curl -i`.

**Step 5 — Inspect both sides of Nginx**

When headers or timeouts are wrong, record:

- Request sent by client to Nginx: Host, URL, protocol, and status code.
- Request actually received by backend: URI, `Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `Upgrade` for WebSocket.
- Response returned by backend, response returned by Nginx, and any `add_header`/proxy filter directives that may modify it.
- Nginx access/error logs and backend logs, along with 413, 429, 502, or 504 codes where relevant.

Comparing both sides helps separate configuration inheritance bugs from backend or upstream-proxy issues.

## 10. Exercise: Predicting Effective Values

Consider this example configuration inside the `http` context:

~~~nginx
client_max_body_size 1m;
proxy_read_timeout 30s;

server {
    listen 80;
    server_name shop.example.test;

    client_max_body_size 5m;
    add_header X-Content-Type-Options "nosniff" always;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_read_timeout 90s;
        proxy_pass http://127.0.0.1:8000;
    }

    location /api/upload/ {
        client_max_body_size 50m;
        proxy_pass http://127.0.0.1:8001;
    }

    location /assets/ {
        add_header Cache-Control "public, max-age=600" always;
        return 200 "asset\n";
    }
}
~~~

Try answering before checking the answer table:

1. Can a request to `/api/products` send a 10 MiB body past Nginx's limit? What is `proxy_read_timeout` there?
2. Does `/api/upload/avatar` receive `proxy_read_timeout 90s` from `/api/` or `30s` from `http`?
3. Does `/assets/logo.css` receive the `X-Content-Type-Options` header from `server`?
4. Does the backend for `/api/products` receive `Host` as configured in `server` or something else?

| Question | Answer and reason |
| --- | --- |
| 1 | No. `/api/` inherits the `5m` body limit from `server`; `proxy_read_timeout` is overridden to `90s` in location. |
| 2 | `30s` from `http`. `/api/upload/` is a **sibling** location to `/api/`, so it does not inherit the `90s` timeout from the other location. |
| 3 | Under traditional `add_header` rules, **no**. An `add_header` in `/assets/` prevents the `server` `add_header` group from being inherited; repeat it or use merge if supported and configured. |
| 4 | Inherits `proxy_set_header Host $host;` from `server`, because `location /api/` declares no `proxy_set_header` directives of its own. |

### Additional Test Scenario

An engineer adds `proxy_set_header X-Request-ID $request_id;` directly inside `location /api/` in the example. Determine whether `Host $host` and `X-Forwarded-Proto $scheme` are still inherited from `server`. Then fix the location so all three required headers are explicitly configured at that level.

**Answer:** the two custom server lines are no longer inherited into a location that declares a new `proxy_set_header`. Redeclare `Host`, `X-Forwarded-Proto`, and `X-Request-ID` in the location or use a properly included snippet. Verify with a request to a backend capable of displaying received headers.

## 11. Holistic Thinking When Designing Configurations

When adding or editing a directive in Nginx, answer in order: **(1)** which module owns the directive and which contexts allow it; **(2)** if omitted, where the default comes from; **(3)** if declared in a parent, whether it inherits as a single value, as a group, or with exceptions; **(4)** which virtual host and location the request actually hits; **(5)** which commands, logs, or test requests verify the effective behavior.

For example, to enable caching for public content, examine `proxy_cache` alongside response headers, cookies, and access rules. To keep WebSocket stable, examine Upgrade headers, timeouts, and `proxy_set_header` inheritance. To limit API or admin endpoints, evaluate `limit_req` and `allow`/`deny` per context. To enable TLS, understand which server accepts connections and the upstream proxy chain; declaring `ssl_certificate` somewhere alone does not guarantee every virtual host uses the intended certificate.

Understanding effective values and inheritance rules explains a classic operational pitfall: **adding a syntactically valid line in a valid context that silently alters an entire group of existing behaviors**. When changing configurations, review effects on neighboring locations, validate before reloading, and compare real requests/responses to confirm.
