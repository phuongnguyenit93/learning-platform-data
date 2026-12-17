# Built-in Variables, User-Defined Variables, and Evaluation Timing in Nginx

## 1. Why Understand Variables in Nginx?

In Nginx, directives like `proxy_set_header`, `return`, `access_log`, and `proxy_cache_key` often need values that vary per request: host, path, method, headers, client address, backend status, or processing time. **Nginx variables** allow referencing those values directly inside configurations.

For instance, a single reverse proxy can use:

- `$host` to put the appropriate hostname into headers sent to the backend.
- `$request_uri` to record the original URL requested by the client.
- `$uri` to check the URI path Nginx is currently processing.
- `$remote_addr` to record the client IP as seen by Nginx.
- `$upstream_addr` and `$upstream_response_time` to inspect which backend handled the request and its response time.
- User-defined variables such as `$plan_class` to classify requests and reuse the result across multiple places.

However, variables are **not simple one-time string substitutions when Nginx reads the configuration file**. Values are normally determined in the context of a single request; some variables reflect mutable state, while variables defined with `map` are typically **evaluated lazily on first reference** and may be cached for the duration of the request. Without paying attention to **evaluation timing**, the same variable name can mislead you when `rewrite`, internal redirects, or upstream processing are involved.

This lesson belongs to the **Configuration** chapter of the `NETWORK_PROXY_NGINX` module. Variable knowledge underpins virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends.

After this lesson, you will be able to:

1. Identify common built-in variable groups in Nginx HTTP.
2. Distinguish `$host` vs `$http_host`, `$uri` vs `$request_uri`, and `$args` vs `$arg_name`.
3. Create custom variables using `set`, `map`, and `geo`.
4. Explain why `map` is typically lazily evaluated and cached.
5. Recognize which variables are meaningful at request reception, content handling, or logging phases.
6. Write and test small configurations using `nginx -t`, `curl`, and access logs.

## 2. Variable Syntax, Scope, and Context

Variables inside directives supporting variable expressions are written with `$`:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-Proto $scheme;
```

When concatenating a variable with text immediately following it, **braced syntax** marks the variable name boundary, corresponding to "dollar sign, opening curly brace, variable name, closing curly brace." Although visually similar to shell environment expansion, inside Nginx configuration files its meaning is governed by Nginx's parser and directives.

Not every parameter of every directive supports variables. For instance, some directives expect static filenames/values when loading config, whereas `return`, `proxy_set_header`, or `log_format` allow variable expressions. Check the specific directive's documentation before inserting variables.

| Value kind | Example | Meaning |
|---|---|---|
| Static configuration | `listen 8080;`, `worker_processes auto;` | Set when reading/loading configuration |
| Built-in core variable | `$host`, `$request_method`, `$uri` | Reads data or state from the request |
| Built-in module variable | `$upstream_status`, `$proxy_add_x_forwarded_for` | Provided by proxy/upstream or other modules |
| Variable created via `set` | `$route_label` | Assigned when the corresponding rewrite directive executes |
| Variable created via `map` | `$plan_class` | Mapping rules loaded upfront; value typically computed on reference |

HTTP variables normally have **per-request scope**. Computing `premium` for request A does not make request B inherit the same value. Nor do variables provide persistent session state across clients.

## 3. Important Built-in Variable Groups

### 3.1. Method, Path, and Query String

| Variable | Meaning | Example |
|---|---|---|
| `$request_method` | HTTP method | `GET` or `POST` |
| `$request_uri` | Original URI sent by client, usually including query string | `/items?page=2` |
| `$uri` | Current normalized URI without query; may change during processing | `/items` |
| `$document_uri` | Alias for `$uri` | `/items` |
| `$args` and `$query_string` | Current query string without leading `?` | `page=2&sort=asc` |
| `$arg_page` | Value of query parameter `page` | `2` |
| `$is_args` | `?` if query arguments exist, otherwise empty | `?` |
| `$request` | Original request line | `GET /items?page=2 HTTP/1.1` |
| `$request_length` | Request size recorded by Nginx in bytes | An integer |

Given the request:

```http
GET /items?page=2&sort=asc HTTP/1.1
Host: shop.example.test

```

Before any rewrite/internal redirect alters the URI:

```text
$request_method = GET
$request_uri    = /items?page=2&sort=asc
$uri            = /items
$args           = page=2&sort=asc
$arg_page       = 2
$is_args        = ?
```

**Note:** `$arg_page` reads query parameters only. It does not parse JSON inside a POST body. Moreover, `$args` can be updated during processing if rewrite rules change the query; `$request_uri` retains the original URI.

### 3.2. Host, Address, and Protocol

| Variable | Content |
|---|---|
| `$host` | Hostname determined by Nginx from request line, `Host` header, or server name in priority order |
| `$http_host` | Raw `Host` header sent by client, usually keeping port if present |
| `$server_name` | Name of the virtual server handling the request |
| `$server_port` | Local server port that accepted the connection |
| `$server_addr` | Local IP address where the request was accepted |
| `$scheme` | Protocol observed by Nginx at entry, typically `http` or `https` |
| `$https` | `on` when connection to Nginx uses TLS, otherwise empty string |
| `$remote_addr` | Client IP per Nginx, adjustable by Real IP module when properly configured |
| `$remote_port` | Client-side TCP port |

Example client request:

```http
GET / HTTP/1.1
Host: example.test:8080

```

Typical values:

```text
$http_host = example.test:8080
$host      = example.test
```

`$http_host` can include the port; `$host` is normally the hostname without port, and Nginx falls back if `Host` is missing. Neither variable is **proof of domain verification**. Clients can send arbitrary `Host` headers. If used to construct redirect URLs or select backends, enforce valid domain policies.

With a reverse proxy sitting behind a TLS-terminating load balancer, the **load balancer → Nginx** hop may be plain HTTP, making `$scheme` at Nginx `http` even when Internet users connect over HTTPS. For the application to know the external protocol, configure consistent trusted-proxy chains and headers.

### 3.3. Accessing Headers and Cookies

Common variable naming patterns:

| Pattern | Example | Source |
|---|---|---|
| `$http_<header>` | `$http_user_agent`, `$http_x_trace_id` | HTTP request header |
| `$cookie_<name>` | `$cookie_session_id` | Cookie by name |
| `$arg_<name>` | `$arg_plan`, `$arg_page` | Query string |
| `$sent_http_<header>` | `$sent_http_content_type` | Response header sent to client |
| `$upstream_http_<header>` | `$upstream_http_content_type` | Header received from upstream |

In header variable names, hyphens become underscores. For example, `X-Trace-Id: abc123` corresponds to `$http_x_trace_id`.

Headers, cookies, and query parameters are **client-controlled input**. Never feed a value like `$http_x_admin` or `$arg_role` directly into authorization checks. Similarly, `X-Forwarded-For` can be spoofed by clients unless proxy tiers enforce trust boundaries.

### 3.4. Response, Upstream, and Timing

| Variable | Meaning | Useful context |
|---|---|---|
| `$status` | HTTP status returned to client | Access log |
| `$body_bytes_sent` | Response body bytes sent | Traffic accounting |
| `$bytes_sent` | Total response bytes sent | Traffic accounting |
| `$request_time` | Request processing time per Nginx logging | Latency |
| `$upstream_addr` | Contacted backend address | Reverse proxy |
| `$upstream_status` | Status associated with backend response | Diagnosing 502/504 |
| `$upstream_connect_time` | Time to connect to upstream | Connection latency |
| `$upstream_response_time` | Response time from upstream | Backend latency |

`$upstream_*` variables are meaningful when Nginx actually contacts an upstream. If a request is answered directly via `return` at Nginx, they are usually empty. When retries occur across multiple backends, values may contain multiple entries.

You cannot use `$upstream_status` at the start of a request to predict which status code the backend will return: the backend has not been called yet. These variables are suited for analysis **after request processing**.

## 4. Creating Variables with `set`

The `set` directive belongs to the HTTP rewrite module and assigns a variable during request processing.

Syntax:

```nginx
set $name value;
```

Example:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /hello {
        set $message "hello-from-nginx";
        default_type text/plain;
        return 200 "message=$message\n";
    }
}
```

Test on an Nginx host after loading config:

```bash
curl -i -H 'Host: vars.test' http://127.0.0.1:8080/hello
```

When hitting the right virtual host/location, the body is `message=hello-from-nginx` with a trailing newline.

`set` can be placed in `server`, `location`, and supported rewrite `if` contexts. Execution order among **rewrite module** directives matters, though you should not assume **every directive from every module** executes top-to-bottom like imperative code.

Example composing from a built-in variable:

```nginx
location = /client {
    set $label "peer-$remote_addr";
    default_type text/plain;
    return 200 "$label\n";
}
```

`set` works well for a simple assignment inside a request branch. When classifying many values by rules, `map` is usually shorter, clearer, and easier to inspect than a chain of `if` conditions.

**Do not mistake `set` for a global variable declaration:** assigning `$message` in request A does not make request B inherit it. Nor does `set` read OS environment variables.

## 5. Creating Variables with `map`

`map` defines an output variable via a lookup table over an input variable. `map` sits in the `http` context.

```nginx
# In http:
map $arg_plan $plan_class {
    default    standard;
    pro        premium;
    enterprise premium;
}
```

Here is the rule:

- If query has `plan=pro` → `$plan_class` is `premium`.
- If query has `plan=enterprise` → `premium`.
- For any other value or missing `plan` → `standard`.

Using the variable in a server:

```nginx
server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /plan {
        default_type text/plain;
        return 200 "plan=$arg_plan; class=$plan_class\n";
    }
}
```

Test:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/plan?plan=pro'
```

During request handling, the body shows `plan=pro; class=premium`.

### 5.1. String and Regex Matching

Besides literal strings, `map` supports regular expressions: `~` for case-sensitive, `~*` for case-insensitive.

```nginx
map $http_user_agent $client_family {
    default   other;
    ~*curl    command_line;
    ~*mozilla browser_like;
}
```

This only classifies the **client-supplied User-Agent string**, not authentic browser identity. If multiple regexes match, Nginx chooses the first matching regex in declaration order after evaluating higher-precedence rule classes. Hostname and wildcard mappings also have specific precedence rules when `hostnames` is enabled.

`default` is the fallback when nothing matches; design it carefully. Example:

```nginx
map $arg_debug $debug_label {
    default "";
    "1"     "enabled";
}
```

When the client omits `debug=1`, `$debug_label` is empty; using it in headers or logs requires understanding how each directive treats empty strings.

### 5.2. Lazy Evaluation: `map` Computes When Read

This is an important distinction between **declaration** and **evaluation**:

1. At Nginx startup/reload, the parser reads `map` and builds the lookup table.
2. When a request arrives, merely having a `map` **does not automatically** force every request to evaluate the output variable.
3. When a directive reads `$plan_class`, Nginx inspects `$arg_plan` and picks the matching branch.
4. By default, a map variable's result is typically **cached per request** after its first evaluation.

Because of this mechanism, having many `map` tables in config does not mean every request pays for all of them. Maps not referenced along a request's path are not evaluated unnecessarily.

For example, a map variable referenced only in `access_log` may be evaluated only during the logging phase. If used in `proxy_set_header`, it may be evaluated earlier when sending the request to the backend. **Where a variable is used dictates when it is read.**

### 5.3. When Is `volatile` Needed?

When the **map input can change within the same request**, caching the map result can cause subsequent reads to return the value computed on the first read.

Nginx supports marking a map variable non-cacheable with `volatile` on versions supporting this feature:

```nginx
map $uri $route_group {
    volatile;
    default  general;
    ~^/api/ api;
}
```

For example, if `$uri` changes due to an internal redirect, reading `$route_group` again with `volatile` enabled recalculates based on the new `$uri`. Without it, the previously cached map result is normally reused.

`volatile` is not a performance optimization: it forces re-evaluation instead of reusing cache. Enable it only when there is a specific reason the value must reflect an updated source variable within a single request. Nor does it retroactively alter already-sent response headers or re-run directives that already executed.

## 6. Variables via `geo` and Extension Modules

`geo` can define variables based on IP addresses:

```nginx
# In http:
geo $network_hint {
    default      external;
    127.0.0.1/32 loopback;
    10.0.0.0/8   private_net;
}
```

`$network_hint` depends on the address Nginx treats as the client IP. When Nginx sits behind another reverse proxy or load balancer, that IP may be the proxy's IP unless Real IP and trusted proxies are properly configured.

IP-based classification helps with logging and analytics, but should not be used alone as proof of user authentication. Other modules such as split clients or third-party modules also expose variables; check each module's semantics, as caching and evaluation timing vary.

## 7. When Variables Are Evaluated in the Request Lifecycle

A simplified model helps connect variables to processing steps:

```text
Start / reload Nginx
        │
        └── Load config, build map rules, bind servers & sockets
                              │
                         HTTP request
                              │
                    Read request line/headers
                              │
                    Select virtual server
                              │
                  Server rewrite / match location
                              │
                  Location rewrite / access
                              │
                       Content handler
                  (return, static, proxy_pass)
                              │
                    Upstream I/O (if any)
                              │
                    Send response to client
                              │
                       Write access log
```

This diagram is **conceptual** and does not represent every internal phase or absolute execution order. Nginx can loop back to `location` lookup via `rewrite` and perform internal redirects; modules may register handlers in different phases.

| Variable type | When the value is meaningful |
|---|---|
| `$request_method`, `$request_uri`, `$http_*` | Once Nginx has received and parsed the request metadata |
| `$uri` | Current URI when read; can change via rewrite/internal redirect |
| Variable created via `set` | When the rewrite-module assignment executes |
| Variable created via `map` | When referenced, typically caching the first result |
| `$upstream_addr`, `$upstream_status` | Once upstream interaction has occurred |
| `$status`, `$request_time` | Meaningful for inspecting response outcome, especially at logging |

### 7.1. Example: `$uri` Changes, `$request_uri` Does Not

```nginx
server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /old {
        rewrite ^ /new last;
    }

    location = /new {
        default_type text/plain;
        return 200 "uri=$uri\nrequest_uri=$request_uri\nargs=$args\n";
    }
}
```

Send:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/old?x=1'
```

Expected body:

```text
uri=/new
request_uri=/old?x=1
args=x=1
```

The `last` flag in `rewrite` makes Nginx search for a new location matching `/new`. `$uri` reflects the current URI, while `$request_uri` preserves the original request. Query `x=1` is preserved in this example because the rewrite did not modify the query string.

If you log only `$uri`, you may not know the client originally requested `/old`. If you log only `$request_uri`, you may not see which target the request was rewritten to.

### 7.2. First Read and Cached Map Results

Suppose a `map` takes `$uri` as input. If a directive reads the output variable **before** an internal redirect, the map may cache the result computed from the old URI. After `$uri` changes, reading the map variable at a later stage may still return that earlier result.

To analyze such a case, determine:

1. What is the current source variable, and can a rewrite alter it?
2. At which step was the map variable first referenced?
3. Is the map using default caching or `volatile`?
4. Is the map variable read again in response content, headers, or access logs?

Therefore, you cannot claim a `map` over `$uri` **always** reflects the original URI or **always** reflects the final URI: it depends on when the first read occurs.

### 7.3. `set` and Directive Order

`set` is an assignment executed when the rewrite module runs. On another branch or after an internal redirect, rewrite code may follow a different path. `map` only declares a mapping, while lookup usually happens at the point of reference.

When refactoring multiple `set` lines into a `map`, behavior may change in the presence of complex rewrites because **evaluation timing** is no longer the same. Do not assume the two constructs are equivalent in every case.

## 8. Complete Practical Example

Assume Nginx is installed on Linux. The `map` and `server` blocks below must be placed **inside the http context**. On many distributions, files in `/etc/nginx/conf.d/` are already included inside `http`, so do not nest a second `http` block there.

```nginx
map $arg_plan $plan_class {
    default    standard;
    pro        premium;
    enterprise premium;
}

server {
    listen 127.0.0.1:8080;
    server_name vars.test;

    location = /inspect {
        set $source_label "via-set";

        default_type text/plain;
        add_header X-Plan-Class $plan_class always;

        return 200 "method=$request_method\nhost=$host\nhttp_host=$http_host\nuri=$uri\nrequest_uri=$request_uri\nargs=$args\nplan=$arg_plan\nclass=$plan_class\nsource=$source_label\n";
    }

    location / {
        return 404;
    }
}
```

The `map` performs a lookup, while `set` assigns a label inside location. This config serves local testing on `127.0.0.1:8080`.

Validate and reload:

```bash
sudo nginx -t
sudo nginx -s reload

sudo ss -ltnp | grep ':8080'
```

Reload only if `nginx -t` passes, and ensure port 8080 is not occupied by another service. Send a request:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=pro&ref=demo'
```

Expected body:

```text
method=GET
host=vars.test
http_host=vars.test
uri=/inspect
request_uri=/inspect?plan=pro&ref=demo
args=plan=pro&ref=demo
plan=pro
class=premium
source=via-set
```

The response should include header `X-Plan-Class: premium`. System headers, date, and content length depend on installation.

Try more requests:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=unknown'

curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect'
```

For both requests, `class=standard` via the `default` branch. In the queryless request, `$args` and `$arg_plan` are empty.

**Observing evaluation timing:** the `map` table is loaded at startup/reload, while `$plan_class` is computed when `add_header` or `return` requests it. `set $source_label` runs during the rewrite phase of `/inspect`. The results belong solely to the current request.

This is a debug endpoint; never expose variables holding session cookies, tokens, personal information, or sensitive data publicly.

## 9. Applications in Reverse Proxy, WebSocket, and Logging

### 9.1. Common Variables When Sending Requests to Backends

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Here `$host` and `$scheme` describe the request at Nginx; `$remote_addr` is the client address Nginx sees; `$proxy_add_x_forwarded_for` appends `$remote_addr` to any existing `X-Forwarded-For`.

These headers are **not automatically trustworthy** if clients or proxies are uncontrolled. Backends should trust them only along an established trusted-proxy chain. When Nginx sits behind another TLS terminator, `X-Forwarded-Proto $scheme` may read `http` even when the outer connection is HTTPS; maintain consistent protocol propagation policies.

### 9.2. `map` Controlling WebSocket Headers

Common pattern in Nginx WebSocket reverse proxies:

```nginx
# In http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# In server:
location /ws/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
```

If the request includes an `Upgrade` header, `$connection_upgrade` evaluates to `upgrade`; if absent, `close`. Nginx still requires backend WebSocket support and sensible timeouts. This shows how `map` can replace multiple conditional branches inside a location.

### 9.3. Evaluating Variables in Access Logs

Placed in `http`:

```nginx
log_format proxy_diag
    '$remote_addr "$request" status=$status '
    'host="$host" uri="$uri" request_uri="$request_uri" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'rt=$request_time urt="$upstream_response_time"';
```

Enabled in `server`:

```nginx
access_log /var/log/nginx/proxy_diag.log proxy_diag;
```

Log paths and write permissions depend on the environment. Variables such as `$status`, `$request_time`, `$upstream_addr`, and `$upstream_response_time` are especially useful during the **logging phase** once processing has finished.

Illustrative log entry:

```text
192.0.2.15 "GET /api/orders HTTP/1.1" status=200 host="shop.example.test" uri="/api/orders" request_uri="/api/orders" upstream="10.0.0.21:8080" upstream_status="200" rt=0.125 urt="0.121"
```

Example IPs come from documentation ranges. If Nginx tries multiple upstreams, address/status fields may list multiple values. If a request is answered immediately via `return` without contacting a backend, upstream fields may be empty.

## 10. Common Pitfalls

| Mistake or misconception | Actual behavior to remember |
|---|---|
| Treating `$uri` and `$request_uri` as identical | `$uri` is current URI; `$request_uri` preserves original URI with query |
| Treating `$host` and `$http_host` as identical | Raw `Host` header may include port; `$host` follows its own resolution rules |
| Assuming `map` recalculates whenever source changes | Map results normally cache from first read; consider `volatile` if truly required |
| Assuming `set` runs when Nginx loads config | Assignment executes during rewrite-module request handling |
| Using `$upstream_status` to decide initial routing | No backend result exists yet at the start of a request |
| Treating `$http_x_forwarded_for` as unconditionally trusted IP | Clients can spoof headers; configure proxy trust / Real IP properly |
| Assuming `$scheme` always equals external user protocol | TLS may have terminated at an upstream proxy |
| Assuming variables are shared across clients | HTTP variables normally hold per-request state |
| Using arbitrary query/header as `proxy_pass` target | Risks SSRF to internal or unintended destinations and weakens control |
| Confusing environment variables with Nginx variables | Config files are not shells; handle templates/environment separately |

### 10.1. Caution with Dynamic Proxy Targets

Never use arbitrary client-supplied values as proxy destinations, such as this anti-pattern:

```nginx
# Do not use with untrusted input:
# proxy_pass http://$arg_target;
```

If clients control the destination, a reverse proxy can be abused to reach internal resources or unintended endpoints. Use explicit allowlists, named upstreams, and authorization checks. `proxy_pass` containing variables also has different DNS resolution and URI-handling rules than fixed targets; validate carefully before changing.

### 10.2. Confusing Nginx Variables with Environment Variables

Nginx's `env` directive preserves specified environment variables for the process/modules; it **does not create HTTP Nginx variables of the same name**. When deploying with templates and tools like `envsubst`, that is a **pre-load config generation step**, completely distinct from evaluating `$host` or `$arg_plan` as requests arrive.

## 11. Debugging Incorrect Variable Values

**Step 1 — Confirm actual input.** Use `curl -v` to inspect URL, Host, and headers:

```bash
curl -v -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=pro&ref=demo'
```

**Step 2 — Inspect loaded configuration.** Run `nginx -t` and `nginx -T`; locate the exact `server`, `location`, `map`, `set`, `rewrite`, and variable call sites:

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -T` can print extensive config data; run in an authorized environment.

**Step 3 — Log inputs and outputs together.** For `map $arg_plan $plan_class`, log both `$arg_plan` and `$plan_class`. For rewrites, log both `$uri` and `$request_uri`. For backends, add `$upstream_addr` and `$upstream_status` to logs.

**Step 4 — Identify the first read.** Is the variable used in `return`, `add_header`, `proxy_set_header`, or access logs? Are there rewrites/internal redirects between reads? Does the map use default caching or `volatile`? Did `set` execute on the request's path?

**Step 5 — Separate Nginx issues from backend issues.** If request variables are right yet `502`/`504` occurs, check backend availability, address/port, protocol, timeouts, and error logs rather than blaming variables.

| Symptom | What to check |
|---|---|
| `$arg_plan` is empty | Whether the URL actually includes query parameter `plan` |
| `$http_host` differs from expectation | Raw `Host` header and port |
| `$uri` differs from input | Rewrites, `try_files`, internal redirects |
| Map keeps stale result | First-read timing, map caching, and `volatile` |
| `$upstream_addr` is empty | Whether an upstream was actually contacted |
| `$scheme` is `http` despite HTTPS on Internet | Whether a proxy in front terminates TLS |
| Custom header missing | Empty variable, `add_header` context, `always`, config inheritance |
| Config `$VAR` is not recognized | Nginx variable vs environment variable; template rendering step |

## 12. Practice Exercises and Self-Check Questions

### Exercise A — Read Request Values

Given the request:

```http
GET /products?plan=pro&page=3 HTTP/1.1
Host: store.example.test:8080
X-Trace-Id: abc-123

```

Predict the values before any rewrite:

```text
$request_method  = GET
$uri             = /products
$request_uri     = /products?plan=pro&page=3
$args            = plan=pro&page=3
$arg_plan        = pro
$http_host       = store.example.test:8080
$http_x_trace_id = abc-123
```

### Exercise B — Choose `set` or `map`

You need to return `premium` when `plan=pro` or `plan=enterprise`, and `standard` otherwise. The value must be usable in both response headers and logs.

**Explanation:** use `map $arg_plan $plan_class` in `http`; read `$plan_class` in directives supporting variables. `set` is unnecessary for this simple lookup table.

### Exercise C — Distinguish Both URIs

An original request `/old?x=1` is rewritten to `/new` with `last`, preserving the query. At the end of the request, which variable records the original URL?

**Explanation:** `$request_uri` stores `/old?x=1`; `$uri` reflects `/new`; `$args` is `x=1` in this example. If mapping on `$uri`, inspect evaluation timing and caching.

### Exercise D — Verify Header After Map

With the configuration in Section 8, send:

```bash
curl -i -H 'Host: vars.test' \
  'http://127.0.0.1:8080/inspect?plan=enterprise'
```

**Answer:** header `X-Plan-Class` and line `class=...` in the body have value `premium` per the map table.

### Exercise E — Forged X-Forwarded-For Header

A client sends `X-Forwarded-For: 10.0.0.1` and requests an endpoint restricted to the internal network. Why shouldn't access be granted based solely on that header?

**Explanation:** the header is client-controlled and can be spoofed. Rely only on IP data processed through a trusted proxy chain alongside proper authentication/authorization policies.

### Exercise F — Distinguish Timing

A map based on `$uri` was already referenced before an internal redirect changed `$uri`. Will a later reference necessarily reflect the new URI?

**Explanation:** not necessarily. Map results are normally cached per request. If the later read must reflect the updated source after a redirect, analyze the flow and consider `volatile`.

## 13. Key Takeaways

- Built-in variables expose request, connection, header, response, or upstream data—**not all are populated at the same moment**.
- `set` assigns values when the rewrite module executes during request processing; `map` defines lookups and usually **evaluates on reference**, with results typically cached.
- `$uri` can change after rewrites while `$request_uri` keeps the original URI; upstream variables are typically useful during logging after backend processing.
- When debugging, trace **value source, read timing, and caching**. Always verify with `curl`, `nginx -t`, and controlled logging.
- Client-sent headers, cookies, and query strings should never be treated as trusted data for authentication or choosing unvalidated proxy destinations.

Knowing where variables come from, when they are evaluated, and whether results are cached within a request helps you read and write Nginx configs accurately for virtual hosts, reverse proxies, caching, TLS, WebSockets, and advanced features.
