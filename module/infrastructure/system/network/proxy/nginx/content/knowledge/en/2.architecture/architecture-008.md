# Module Architecture, Static Modules, and Dynamic Modules in Nginx

## 1. Why Understand Module Architecture?

When configuring Nginx as a web server and reverse proxy, we routinely use directives like `server`, `location`, `proxy_pass`, `upstream`, `ssl_certificate`, `limit_req`, or `grpc_pass`. These are not all handled by a single monolithic block of code. **Nginx is organized into modules**; each module registers a set of capabilities, corresponding directives, and hooks into connection or request processing.

This modular structure explains three very practical situations:

- One Nginx host understands `stream { ... }`, while another fails with `unknown directive "stream"`.
- A configuration using an extension module works after installing a package and adding `load_module`, yet fails if you merely copy the config file to a new host.
- Two Nginx builds both act as HTTP reverse proxies, yet only one accepts gRPC, applies extra filters, or uses custom compiled features.

In the **NETWORK_PROXY_NGINX** module, this topic underpins selecting the right components for virtual hosts, locations, upstreams, TLS/HTTPS, caching, WebSocket, gRPC, rate limiting, logging, and troubleshooting in front of backends.

**Expected outcomes:** after this lesson, learners can distinguish modules from directives/contexts and static modules from dynamic modules, check which features a running Nginx build supports, place `load_module` in the right context, and resolve common deployment errors.

## 2. Module, Directive, Context, and Process Are Four Distinct Concepts

To read configurations accurately, separate four layers:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Module** | Executable code providing a set of Nginx capabilities | `ngx_http_proxy_module`, `ngx_http_ssl_module` |
| **Directive** | Configuration instruction defined and handled by a module | `proxy_pass`, `ssl_certificate`, `limit_req` |
| **Context** | Scope where a directive or block is allowed to appear | `main`, `events`, `http`, `server`, `location`, `stream` |
| **Process** | Operating system process executing Nginx code | Master process, worker process |

A directive may only be valid inside specific contexts. For instance, `load_module` must live in the **main context** (top level of configuration), whereas HTTP `proxy_pass` normally sits inside `location`; for TCP/UDP proxying, `proxy_pass` belongs to the `stream` module and sits inside `server` within `stream`.

**A module is not a configuration file.** A file like `/etc/nginx/conf.d/app.conf` only holds directives. Including that file with `include` does not install the module those directives require. Conversely, having a module compiled into Nginx does not activate all its behavior automatically: appropriate directives must still be configured.

**Nor is a module synonymous with a worker.** The master manages configuration and worker lifecycles; workers accept and handle connections via the event loop. Modules provide execution logic inside that lifecycle rather than spawning a dedicated process per module.

## 3. Module Groups in Nginx's Architecture

Nginx consists of core components and multiple module groups for protocols, routing, content, and filtering. The classification below helps locate the right extension layer:

| Group | Role | Example Uses |
| --- | --- | --- |
| Core / configuration | System initialization, config parsing, process and resource management | Config structure, workers, error log |
| Events | Socket event reception and monitoring supporting high concurrency | `events`, `epoll` on Linux when supported |
| HTTP core / routing | HTTP request parsing, virtual host and location matching | `server_name`, `location`, `root` |
| HTTP upstream / proxy | Backend selection, connection management, HTTP forwarding | `upstream`, `proxy_pass`, `proxy_set_header` |
| HTTP SSL / protocols | HTTPS, HTTP/2, or related protocols when built into Nginx | `listen ... ssl`, `ssl_certificate`, HTTP/2 |
| HTTP content / filter | Content generation and header/body transformation on responses | Static files, `gzip`, `proxy_cache`, `grpc_pass` |
| HTTP access / limit / log | Access restrictions, request throttling, logging | `allow`, `deny`, `limit_req`, `access_log` |
| Stream | Transport-layer TCP/UDP connection proxying | Forwarding TCP to internal services |
| Mail | Proxying mail protocols such as IMAP/POP3/SMTP when built and configured | Mail proxy, distinct from HTTP reverse proxy |
| Third-party / optional | Extended features not necessarily bundled by distributions | njs, GeoIP2, or specialized ecosystem filters |

Technical module names typically follow `ngx_<group>_<feature>_module`. Examples:

- `ngx_http_core_module`: provides core HTTP directives, including `server` and `location`.
- `ngx_http_proxy_module`: provides HTTP reverse proxying such as `proxy_pass`.
- `ngx_http_upstream_module`: configures backend server groups.
- `ngx_http_ssl_module`: adds TLS support for HTTP when compiled in.
- `ngx_http_limit_req_module`: limits HTTP request rates.
- `ngx_http_log_module`: writes HTTP access logs.
- `ngx_stream_core_module` and `stream` modules: handle TCP/UDP connections when stream support is present.

**Module names do not always match loaded filenames.** Many standard HTTP modules are compiled together inside the Nginx binary; dynamic components like `stream` may be packaged as `ngx_stream_module.so`. Do not guess `.so` filenames solely from directive names.

## 4. Where Do Modules Participate in Request Processing?

Consider request `GET /api/users` flowing through Nginx to a backend:

~~~mermaid
flowchart TD
    Client["Client sends HTTP/HTTPS"] --> Conn["Accept connection<br/>core + events"]
    Conn --> TLS["TLS if enabled<br/>HTTP SSL module"]
    TLS --> Parse["Parse HTTP request<br/>HTTP core"]
    Parse --> Route["Select server / location"]
    Route --> Guard["Access and rate control<br/>access / limit_req"]
    Guard --> Content{"Content source?"}
    Content -->|"/api/"| Proxy["HTTP proxy + upstream<br/>forward to backend"]
    Content -->|"/static/"| Static["Serve static file"]
    Proxy --> Resp["Response through header/body filters"]
    Static --> Resp
    Resp --> Log["Write access log"]
    Log --> ClientOut["Return result to client"]
~~~

This diagram shows a **conceptual flow**, not that every step runs strictly once in a fixed linear sequence. Nginx uses a phased HTTP request engine (such as rewrite, access, content, and log phases) alongside header/body filter chains. Modules register handlers in phases, act as content handlers, or participate as filters.

For example:

1. HTTP core selects the matching `server` and `location`.
2. A rate-limit module can reject excess requests before the proxy calls a backend.
3. The proxy module connects to an upstream, forwards the request, and reads the reply.
4. Filter modules can compress or modify the response per configuration.
5. The logging module records request and upstream details for operations and diagnostics.

That is why **installing a module** and **configuring directives to activate it** are separate steps. Merely having `ngx_http_limit_req_module` compiled into the binary enforces no limits without `limit_req_zone` and `limit_req`.

### Hierarchical Structure of Configuration

One Nginx instance can use both HTTP and stream in the same main config file:

~~~nginx
# Main context: top-level directives
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream web_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://web_backend;
        }
    }
}

# stream sits alongside http if Nginx supports stream.
# A separate stream block can be added here.
~~~

Here, `upstream`, `server`, and `location` do not represent physical files or new processes. They build configuration structures executed by modules when requests arrive. Some directive names appear across multiple module groups with different meanings and contexts: `server` inside `http` is an HTTP virtual host, while `server` inside `stream` handles TCP/UDP connections.

## 5. Static Modules

**A static module is module code linked directly into the Nginx executable at compile time.** When that binary runs, the module is already built in; the configuration neither needs nor can use `load_module` to load a static module as an external `.so` file.

Several standard HTTP modules are included in typical Nginx builds unless explicitly disabled by packagers. Others must be enabled via build flags, such as:

~~~text
--with-http_ssl_module
--with-http_v2_module
--with-stream
~~~

Meaning:

- `--with-http_ssl_module`: compiles TLS support for HTTP.
- `--with-http_v2_module`: compiles HTTP/2 support.
- `--with-stream`: compiles stream support statically.

These flags are illustrative; actual binaries depend on Nginx version, OS, libraries, and packaging. Not every module supports both static and dynamic builds.

### Strengths and Limits of Static Modules

Static modules fit well when the feature set is stable and bundled with the binary. No separate module files need managing at deployment time. Changing statically compiled modules typically requires **another Nginx binary**, built or shipped via an updated package.

Conversely, a missing static module cannot be turned on simply by adding `load_module` to config. A directive belonging to a module absent from the binary fails with `unknown directive`, even if its syntax and context are valid on another machine.

## 6. Dynamic Modules

**A dynamic module is compiled as a shared library** (typically an `.so` file on Linux). Nginx loads this file at startup or configuration load time via `load_module` in the main context.

For example, if Nginx is packaged with dynamic stream support and the file exists at the illustrative path:

~~~nginx
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

http {
    server {
        listen 80;
        server_name app.example.test;

        location / {
            return 200 "HTTP server is ready\n";
        }
    }
}

stream {
    upstream tcp_backend {
        server 10.0.0.21:9000;
    }

    server {
        listen 127.0.0.1:19000;
        proxy_pass tcp_backend;
    }
}
~~~

**Assumptions for this example:** `ngx_stream_module.so` is installed at that path and compatible with the Nginx binary, and no other config file already loads it. The stream leg here forwards TCP connections from `127.0.0.1:19000` to `10.0.0.21:9000`. It is a TCP proxy—**it does not route by URL, HTTP method, or `location`**.

On an Nginx build with stream compiled statically, omit `load_module` and `stream { ... }` still works. On a build lacking stream support, adding a `stream` block does not create the capability: you must install a compatible module or use a binary with support.

Across Linux distributions, modules may live in `/usr/lib/nginx/modules/`, another path, or be loaded via files such as `modules-enabled/*.conf`. **Do not add a second `load_module` line if the OS package already loads the module automatically.**

### Are Dynamic Modules Loaded on the First Request?

No. Nginx does not search for `.so` files per request and load modules on demand. `load_module` is a top-level configuration directive; modules are loaded during config initialization/reading so Nginx can register directives and handlers, which workers then use when handling requests or connections.

To change the set of loaded modules, validate the configuration and run the appropriate config-apply or binary workflow. **"Dynamic" does not mean toggling modules arbitrarily without a reload or process replacement.**

## 7. Comparing Static and Dynamic Modules

| Criterion | Static Module | Dynamic Module |
| --- | --- | --- |
| Distribution format | Linked into Nginx executable | Separate shared library, usually `.so` |
| Selected when? | When building/packaging binary | When building module **and** loading in config |
| How code is enabled | Available whenever binary runs; directives control behavior | Use `load_module` if not pre-loaded by package, then declare directives |
| Changing module set | Usually requires a different binary/package build | Can add/remove modules with compatible builds and config load changes |
| External file dependencies | No separate module file needed | Requires module file and dependent libraries at expected paths |
| Compatibility risk | Self-contained within the binary build | Must match binary, version/build flags, ABI, and libraries |
| Fleet deployment | Ship binary with fixed feature set | Ship binary alongside matching module packages and config |
| Performance | Not inherently faster | Not inherently slower in a significant way; performance depends on features and config |

You cannot infer from a feature name alone whether it is static or dynamic. For instance, stream can be built statically with `--with-stream` or dynamically with `--with-stream=dynamic` on supported Nginx versions. Third-party modules may only support one build mode.

### Binary Compatibility Is a Strict Constraint

Dynamic modules are not scripts you can copy from any machine and run. Nginx checks module compatibility signatures; the Nginx version, build flags, CPU architecture, system libraries, and third-party modules all affect whether loading succeeds.

At build time, `--with-compat` supports binary compatibility for **dynamic modules built against that compatibility mode**, yet it does not guarantee every module from any version or vendor will load. The reliable practice is using binaries and modules from the same compatible package/version ecosystem, then verifying explicitly.

## 8. Checking Available Modules on an Nginx Host

Before introducing new directives into configuration, verify the **exact Nginx build** running and how it was compiled.

### Step 1: Inspect Version and Configure Arguments

~~~bash
nginx -V 2>&1
~~~

Output typically includes:

- Nginx version and compiler details.
- Linked libraries such as OpenSSL if applicable.
- The `configure arguments` line, e.g., `--with-http_ssl_module`, `--with-stream=dynamic`, `--modules-path=...`, or `--with-compat`.

Shortened illustrative output:

~~~text
nginx version: nginx/1.x.y
configure arguments: ... --with-http_ssl_module --with-stream=dynamic --with-compat ...
~~~

Seeing `--with-stream=dynamic` tells you the build supports a dynamic stream module; you still must verify the module is installed and loaded. Conversely, **not seeing a module in `nginx -V` does not prove it is absent**: standard modules built by default do not necessarily appear as `--with-...` flags.

### Step 2: Check Whether Dynamic Modules Are Loaded

Inspect `load_module` directives in the effective configuration, paying attention to top-level `include` files. When permitted to read host configuration:

~~~bash
sudo nginx -T
~~~

`nginx -T` both validates and prints included configuration files; the output may expose internal paths, endpoints, or sensitive values, so never publish raw output without review. `nginx -T` shows declared module loads, **not a complete inventory of all static modules**.

### Step 3: Validate Config Before Applying

~~~bash
sudo nginx -t
~~~

This checks syntax, invalid directives across parsed config, and conditions Nginx can verify up front, including failing to open loaded module files. Passing config validation does not prove upstreams are healthy or live traffic will succeed.

After validation passes on systemd-managed Linux hosts, apply changes with:

~~~bash
sudo systemctl reload nginx
~~~

A successful reload lets the master spawn new workers with the new configuration and allows old workers to drain connections gracefully; it is not a promise that long-lived connections terminate instantly. Monitor logs and key requests after reloading.

### Module Troubleshooting Workflow

1. Identify which module group owns the failing directive.
2. Run `nginx -V` to inspect version, build flags, and configured module path.
3. Verify the module package/file exists and is loaded exactly once; do not guess `.so` paths.
4. Confirm the directive sits in the valid context using syntax matching the installed version.
5. Run `nginx -t`; only after it passes should you reload and test live requests.

## 9. A Configuration Combining Multiple HTTP Modules

Example application with static assets and an API served by two backend replicas:

~~~nginx
# The following directives sit inside the http context.
limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;

upstream api_backend {
    least_conn;
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 80;
    server_name app.example.test;

    access_log /var/log/nginx/app.access.log;

    location /assets/ {
        alias /srv/app/assets/;
        expires 1h;
    }

    location /api/ {
        limit_req zone=api_rate burst=20 nodelay;
        limit_req_status 429;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_backend;
    }
}
~~~

This snippet sits **inside `http`**, suitable for Nginx builds containing the necessary HTTP modules. Never nest `http { ... }` inside an existing `http` block.

| Directive | Responsible Module/Group | Behavior |
| --- | --- | --- |
| `server`, `location`, `alias` | HTTP core | Selects routing path and maps static files |
| `upstream`, `least_conn` | HTTP upstream | Defines backend pool and distribution algorithm |
| `proxy_pass`, `proxy_set_header` | HTTP proxy | Forwards requests and sets headers for backends |
| `limit_req_zone`, `limit_req` | HTTP limit request | Throttles requests by configured IP key |
| `access_log` | HTTP log | Writes request logs |
| `expires` | HTTP headers | Sets client caching headers |

Notes:

- This example listens on plain HTTP port 80 to focus on module structure. Public deployments should add TLS via the HTTP SSL module, certificates, redirects, and proper security hardening.
- `proxy_pass http://api_backend;` **preserves the `/api/` prefix** in the URI forwarded to the backend because no URI component follows the upstream name.
- `limit_req` does not automatically identify user accounts; the example limits by the IP address Nginx sees. Behind a CDN or another proxy, configure trusted IP sources before relying on IP-based limits.
- Switching proxying to gRPC takes more than renaming the upstream: you need the gRPC module and `grpc_pass` directive, a gRPC backend, and proper client-side HTTP/2 configuration.
- WebSocket uses the HTTP reverse proxy path while forwarding Upgrade/Connection headers and setting appropriate timeouts; long-lived connections alone do not mandate `stream` proxying.

## 10. How Are Modules Built and Packaged?

Three common scenarios:

**(A) Standard HTTP module already in the binary.** If your build includes HTTP proxy support, you simply declare `proxy_pass` in a valid context. No `load_module` step is needed.

**(B) Official module built dynamically.** You install the compatible module package, confirm the file exists, configure `load_module` if the package did not already wire it up, and use the directives. Stream is a common example.

**(C) Third-party extension module.** Requires source/package built cleanly against your Nginx environment. Evaluate provenance, maintenance, version support, resource footprint, security, and consistent rollout across hosts.

At the source-build level, configure options may look like:

~~~bash
# Illustrative configure flags, NOT instructions to run
# directly on a live production Nginx server.
./configure \
  --with-http_ssl_module \
  --with-stream=dynamic \
  --with-compat \
  --add-dynamic-module=/path/to/custom-module
~~~

Where:

- `--with-stream=dynamic` builds stream support as a dynamic module if supported by the version and environment.
- `--add-dynamic-module=...` compiles an out-of-tree module supporting dynamic builds; if the module only supports static linking, build mechanics and flags differ.
- `--with-compat` aids dynamic module compatibility within Nginx and build constraints; it does not replace compatibility testing.

This **illustrates module selection options**, not a complete Nginx installation guide. On live systems, prefer consistent, updatable packages/builds; never overwrite binaries or libraries of a running production Nginx instance ad hoc.

### Distinguishing Module Upgrades from Configuration Changes

Adjusting `limit_req` or `proxy_pass` changes behavior through config for an already-present module. Installing a new `.so` changes executable code loaded by Nginx. Upgrading the Nginx binary replaces the main executable and can affect compatibility across all dynamic modules. These three changes require different verification steps and should be managed as distinct deployment changes.

## 11. Common Module-Related Errors

| Message / Symptom | Likely Cause to Check | Resolution |
| --- | --- | --- |
| `unknown directive "stream"` | Binary lacks stream support or dynamic module is not loaded | Check `nginx -V`, module package, and `load_module` |
| `"stream" directive is not allowed here` | `stream` context placed at wrong level, e.g., inside `http` | Move `stream` to a top-level main-context block |
| `"load_module" directive is not allowed here` | `load_module` placed inside `http` or `server` | Move to main context |
| `dlopen() ... cannot open shared object file` | Wrong path, missing file, permissions, or missing library dependency | Verify module file, dependencies, and OS permissions |
| `module ... is not binary compatible` | Dynamic module incompatible with Nginx binary/build | Use package or build matching the active Nginx binary |
| `module ... is already loaded` | Duplicate `load_module` for the same module | Search main config and included files; keep a single load |
| `unknown directive` with third-party module | Module not built/installed/loaded, or version lacks that directive | Verify package, version, and module documentation |
| `directive is not allowed here` for known directive | Wrong context despite module existing | Check whether directive belongs in `http`, `server`, `location`, or `stream` |
| `nginx -t` passes yet requests fail with 502/504 | Backend, network, protocol, or timeout issue | Inspect upstreams, error log, response time; do not blame module loading |

The two messages **`unknown directive`** and **`directive is not allowed here`** are particularly informative. The first means Nginx does not recognize the directive name at all; the second means Nginx knows the directive, but it appeared in an invalid context. Also check version differences when documentation and installed Nginx versions diverge.

### Error Analysis Example

Suppose a configuration contains:

~~~nginx
http {
    load_module /usr/lib/nginx/modules/ngx_stream_module.so;
}
~~~

Even if the `.so` file exists, this is invalid because `load_module` cannot sit inside `http`. Fix it by moving `load_module` to the main context:

~~~nginx
load_module /usr/lib/nginx/modules/ngx_stream_module.so;

events {}

http {
    # HTTP config...
}

stream {
    # TCP/UDP proxy config...
}
~~~

The corrected structure is valid **at the context level** provided the module file exists, is not already loaded, and is binary-compatible. You still must run `nginx -t`; an illustrative `.so` path alone does not put the module on disk.

## 12. Designing and Operating Around Modules

When selecting Nginx capabilities in front of backends, map requirements to module groups:

| Deployment Requirement | Related Module Group | What to Verify |
| --- | --- | --- |
| Serve frontend and API by URL | HTTP core, proxy, upstream | Virtual host/location and URI received by backend |
| Load-balance API | HTTP upstream | Algorithm, backend count, and session handling |
| Enable HTTPS | HTTP SSL; HTTP/2 if needed | Build flags/modules, certificates, and backend protocol |
| Cache responses | HTTP proxy cache and related modules | Cache key, private data exclusion, expiration |
| Proxy WebSocket | HTTP proxy and Upgrade config | Forwarded headers, timeouts, and backend support |
| Accept gRPC | HTTP gRPC and appropriate HTTP/2 support | Client protocol, `grpc_pass`, target gRPC service |
| Block or rate-limit requests | HTTP access/limit modules | Trusted client IP/identity, thresholds, and logging |
| Proxy TCP/UDP | Stream modules | Build has stream, static/dynamic, ports, transport |
| Analyze latency | HTTP log and upstream variables | `request_time`, `upstream_response_time`, and backend logs |

Do not load every available module just to "have everything." Every extra module adds code and dependencies that must be updated, monitored, and tested. Select modules that genuinely serve your requirements, verify compatibility in your release pipeline, and keep configurations consistent across environments.

## 13. Applied Exercise

A deployment team manages three environments:

- **Environment A:** `nginx -V` shows `--with-http_ssl_module` and `--with-stream`.
- **Environment B:** `nginx -V` shows `--with-http_ssl_module` and `--with-stream=dynamic`; the stream package is installed.
- **Environment C:** `nginx -V` shows no stream support, and no matching stream module exists.

The team needs to accept HTTPS for a web application and proxy an internal TCP service. Answer:

1. In which environment is `load_module` unnecessary to use `stream`, assuming valid configuration?
2. In which environment must you check the dynamic module file and module-load directive?
3. Why can you not simply copy the `stream` block from A to C and expect `nginx -t` to pass?
4. If the HTTPS service accepts requests yet the API returns 502, why is that insufficient evidence to conclude the SSL or proxy module is missing?

**Self-check hints:** A has static stream; B has dynamic stream so confirm the module is loaded (possibly via package-provided config); C needs a compatible binary or module before using stream. A 502 occurs after Nginx has already accepted the request and normally points to upstream connectivity, protocol, logs, or backend state.

### Quick Verification Lab

On a test environment with Nginx, record the output of:

~~~bash
nginx -V 2>&1
sudo nginx -t
~~~

Then identify: Nginx version, build options related to HTTPS and stream, where `load_module` entries are declared in the active config, and at least two directives mapped to their owning modules. If inspecting the full config with `nginx -T` in an authorized environment, protect any sensitive values in the output.

The outcome of this lesson is not just naming "static" and "dynamic." You should be able to **trace a capability from requirement → providing module → build/load mechanism → directive context → runtime request behavior → verification logs**. That is the basis for extending Nginx in a controlled manner across web server, reverse proxy, and load-balancing deployments.
