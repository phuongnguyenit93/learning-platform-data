# Distinguishing Nginx Open Source, NGINX Plus, and Extension Modules

## 1. Purpose and Context

Nginx can serve as a web server, reverse proxy, load balancer, and TLS termination point in front of applications. During deployment, operators often encounter three easily confused concepts:

- **Nginx Open Source (OSS)**: open-source software providing core capabilities to serve HTTP, forward requests, load balance, cache, limit traffic, and handle many other networking tasks.
- **NGINX Plus**: F5 NGINX's commercial product, inheriting the foundational capabilities and adding operational, observability, management features, as well as subscription-based support services.
- **Nginx modules**: components that extend the functionality of a specific Nginx build. There are statically compiled modules, dynamic modules loaded from `.so` files, official modules, and community modules. A module is not synonymous with a product edition.

After this lesson, learners should be able to distinguish the capabilities of these options; decide when OSS suffices or when to consider Plus; recognize version, build, and module compatibility requirements; and verify those assumptions directly on a server.

This lesson's scope belongs to the **NETWORK_PROXY_NGINX** module. Examples place Nginx in front of multiple backends, connecting to virtual hosts, `location`, `upstream`, TLS/HTTPS, WebSocket, gRPC, caching, access control, logging, and troubleshooting.

## 2. Three Layers to Distinguish: Product, Feature, and Module

A working Nginx configuration is the combined result of **distribution/build**, **available modules**, and **configuration directives**.

~~~text
Client ──HTTP/HTTPS──> Nginx ──HTTP/gRPC/WebSocket──> Backend A
                          │                         └──> Backend B
                          ├── Core HTTP / Stream
                          ├── Statically compiled modules
                          └── Dynamically loaded modules (if any)
~~~

For instance, `proxy_pass` belongs to Nginx HTTP's reverse-proxy capability. To use a directive provided by an optional module, the server must have that exact module and load it properly. Conversely, some features are provided only in NGINX Plus: installing a community module does not automatically turn OSS into Plus.

Further distinctions:

- **Nginx** is the software handling connection and request flows; **Plus** is a commercial distribution/product choice with commercial capabilities.
- **The build** determines which modules are statically compiled or allowed to be loaded dynamically; **configuration** can only use capabilities actually present.
- **Related products** such as OpenResty, NGINX Unit, or Ingress controllers have their own lifecycles and scopes. They should not be treated as aliases for NGINX Plus.

## 3. Comparison by Operational Needs

| Criterion | Nginx Open Source | NGINX Plus |
|---|---|---|
| Licensing and support | Open source; relies primarily on docs, community, or vendor support chosen by the organization | Commercial subscription product; includes support channels and contractual terms |
| Web server and virtual hosts | Includes `server`, `location`, static file serving, and reverse proxy | Includes similar foundational capabilities |
| TLS/HTTPS | Can terminate TLS with appropriate certificates and security settings | Can terminate TLS; Plus is not required to enable HTTPS |
| HTTP and TCP/UDP proxy | HTTP proxy; TCP/UDP via `stream` when the build includes the corresponding module | Includes foundational capabilities plus advanced management and checking features |
| Load balancing | Default round robin; `least_conn`, `ip_hash`, `hash` depending on context and version | Foundational algorithms plus advanced orchestration and session-persistence features |
| Backend checking | **Passive health check**: infers failures from errors encountered while serving live traffic | Besides passive checks, includes **active health checks**: sends active probe requests |
| Pinning sessions to backends | Can use `ip_hash` or suitable routing; IP-based is not equivalent to cookie affinity | Includes additional session persistence mechanisms, such as sticky cookies, depending on version/config |
| Changing upstream pools | Typically managed via config edits and reload; some DNS/dynamic capabilities depend on OSS version | Includes API and mechanisms to update upstream state/config within supported scope |
| Status and metrics | Access/error logs, `stub_status` if available, external observability tools | Richer status API and dashboard, including upstream and health check details |
| Caching and rate limiting | `proxy_cache`, `limit_req`, `limit_conn`, and foundational directives | Includes foundational capabilities plus commercial conveniences such as cache purging |
| WebSocket and gRPC | Supports WebSocket and gRPC proxying with proper configuration | Also supports both; Plus is not required solely to proxy these two traffic types |
| Authentication | Basic authentication, `auth_request` to external auth service if module is present | Can also use the JWT validation module provided by Plus |
| Extension modules | Built-in, optional, dynamic, and compatible third-party modules | Modules provided or supported by the Plus distribution; not automatically compatible with arbitrary OSS `.so` files |

The table presents **capability-group differences**, not a guarantee that every installation includes every directive. NGINX Plus, Nginx OSS, OS package repositories, and module vendors may vary functionality by version. When selecting a feature for production, cross-check documentation for the running version and product entitlements.

### 3.1. Health Checks: Passive vs. Active

This is one difference with direct impact on multi-backend systems.

- **Passive**: Nginx records failed connection/request attempts while serving real users; parameters like `max_fails` and `fail_timeout` help decide when to temporarily avoid an upstream server. Real traffic is required to detect failures this way.
- **Active**: NGINX Plus can periodically probe a health path, such as `/healthz`, even when no user requests are arriving. Backends failing the check criteria can be temporarily removed from load-balancing selection.

Health checks are only useful if the endpoint reflects actual serving health. An endpoint that always returns success even when the backend has lost database connectivity can create a false impression of system health.

### 3.2. Observability and Configuration Changes

With OSS, `access_log` enables request analysis; `error_log` helps locate connection, timeout, TLS, and upstream errors. `stub_status` (when enabled) exposes high-level connection statistics. Exporters, log aggregation, and metrics collectors can be combined to extend observability.

NGINX Plus provides an API and detailed status metrics for operations. Those APIs must be protected by management networks and strict access policies; they should never be exposed to the public Internet. Plus's API-based upstream updates can reduce the need to edit files and reload in frequent operational workflows, but verify API scope for the specific release.

### 3.3. Authentication and Access Policy

Both editions can restrict access via IP rules, Basic Auth, client TLS, or external service integration depending on modules. Plus adds JWT validation support via its corresponding module. **JWT validation alone does not build an entire OAuth 2.0/OIDC flow**: login, token issuance, signing keys, expiration, and session revocation still must be designed with the identity system.

If the requirement is merely checking sessions via a separate auth service, OSS with `auth_request` may already suffice. Needs for proxy-side JWT verification, formal commercial support, and enterprise integrations may make Plus a better fit.

## 4. Example: Load-Balancing Reverse Proxy with OSS

Suppose an application service runs on `10.0.0.11:8000` and `10.0.0.12:8000`. The configuration below is a standalone Nginx file illustrating a learning environment; IPs and hostnames must be replaced with real values in deployment.

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        least_conn;
        server 10.0.0.11:8000 max_fails=3 fail_timeout=10s;
        server 10.0.0.12:8000 max_fails=3 fail_timeout=10s;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

Notable points:

1. **`upstream`** describes the backend set; `least_conn` prefers the server with fewer active connections.
2. **`proxy_pass`** forwards requests to this group. This snippet runs on Open Source provided the build includes standard HTTP proxy modules.
3. **`max_fails=3 fail_timeout=10s`** relates to passive failure detection and does not generate periodic requests to backends on its own.
4. **`proxy_set_header`** passes host and route information so the backend has necessary context. When Nginx sits behind another proxy, configure the IP/header trust model carefully.
5. Port `8080` is illustrative. HTTPS requires `listen ... ssl` with a valid certificate/key; NGINX Plus is not needed solely for that.

When a backend stops accepting connections, Nginx can detect errors during real serving attempts and temporarily avoid that server per configuration. Do not interpret this as a guarantee that no request fails: initial requests hitting a broken backend can still fail, depending on timeouts, HTTP method, retry policy, and application state.

## 5. Example: Active Health Check with NGINX Plus

With an application exposing `GET /healthz`, Plus can actively probe backends. This is a separate example, **applicable only to NGINX Plus with `health_check` support**:

~~~nginx
events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        zone app_backend 64k;
        server 10.0.0.11:8000;
        server 10.0.0.12:8000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
            health_check uri=/healthz;
        }
    }
}
~~~

In this configuration, `zone` creates a shared memory zone so workers track upstream state. The `health_check` directive enables active probing in the `location` context. When a server fails the check criteria, Plus can temporarily stop selecting it for new requests; when checks recover, the server can rejoin load balancing.

If you copy `health_check` into standard OSS, configuration validation will report **`unknown directive "health_check"`**. That is a product feature difference, not a typo, and cannot be resolved merely by renaming configuration files.

The example is simplified because it omits timeouts, retry policies, explicit success criteria, backend TLS, health endpoint protection, or alerting metrics. Those factors must be designed before entering production.

## 6. How Do Extension Modules Work?

### 6.1. Three Module Distribution Types

| Type | How it is present | Typical examples | What to check |
|---|---|---|---|
| Statically compiled | Linked into the executable at build time | HTTP proxy, rewrite, or core modules depending on build | Build options and directive support |
| Official / optional dynamic modules | Install matching module package then `load_module` | NJS, image filter, certain stream and stats modules | Does a package exist for the version, platform, and product? |
| Community / third-party modules | Install from trusted sources or compile yourself | GeoIP2, Brotli, headers-more, Lua modules in matching ecosystems | ABI, library dependencies, security updates, and support ownership |

**Static** and **dynamic** refer to *how code is loaded*. **Official**, **third-party**, and **Plus-only** refer to *source/entitlement*. These two classification axes are independent: an official module can be distributed dynamically.

Example use cases for each group:

- **NJS**: adds small JavaScript logic in supported contexts; should not be treated as running an unmodified Node.js application.
- **GeoIP2**: looks up network/geographic data from compatible databases via an appropriate module; consider data freshness and privacy.
- **Brotli**: compresses responses using a supporting module; verify compatibility and configuration to avoid needless compression.
- **headers-more**: manipulates headers beyond default HTTP directives; avoid installing it just to solve tasks already handled by standard Nginx.
- **Lua/OpenResty**: provides programmability within a specific ecosystem; OpenResty is not another name for NGINX Plus.

Nginx already includes built-in directives for caching, WebSocket, gRPC, TLS, and rate limiting. **A new requirement does not automatically mean installing an external module**. Check built-in capabilities of your build first.

### 6.2. Checking Available Modules

On a host with Nginx, run:

~~~bash
nginx -v
nginx -V 2>&1
nginx -t
~~~

- `nginx -v`: prints Nginx version.
- `nginx -V`: prints version and compile arguments, helping identify many static or dynamically loadable modules. Its output is **not** a definitive inventory of every `.so` file installed.
- `nginx -t`: tests syntax and whether configuration/dependency files can be opened under current conditions before reload.

`nginx -T` can print the effective configuration for diagnostics, though its output may include sensitive data from config directives; only store or share it with authorized personnel.

On many Linux packages, dynamic modules live in a directory like `/usr/lib/nginx/modules/`; actual paths and installation vary by distribution. Example `load_module` directive:

~~~nginx
# Placed in the main context, outside events/http/server.
# Use only if the exact .so file is installed and compatible.
load_module modules/ngx_http_image_filter_module.so;

events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;

        location /preview/ {
            root /srv/www;
            image_filter resize 800 600;
        }
    }
}
~~~

The `load_module` directive belongs in the **main context**, before configuration that uses directives from that module. The example illustrates the relationship between *installing*, *loading*, and *using* a module. It does not imply every machine has `ngx_http_image_filter_module.so` available.

### 6.3. Why Might a Module Fail to Load?

Nginx and dynamic modules must match in build/binary interface, architecture, and library dependencies. Build flags like `--with-compat` can help build compatible dynamic modules within defined bounds, yet **do not guarantee** an arbitrary module works on every Nginx build.

Common errors:

| Symptom | Where to check |
|---|---|
| `unknown directive` | Verify directive name, allowed context, whether module is built/loaded; check if it is a Plus-only feature |
| `dlopen() ... No such file` | Check path, module package, and library dependencies |
| `module ... is not binary compatible` | Compare version, build flags, architecture, and module origin |
| `module ... is already loaded` | Check for duplicate `load_module` or module already loaded via another config file |
| Nginx runs but behaves wrongly | Read `error_log`, check `location` precedence, directive context, headers, timeouts, and path to backend |

When upgrading Nginx, re-evaluate dynamic modules, especially third-party ones. Never copy `.so` files between two servers solely because both run Linux or show the same version number.

## 7. Choosing OSS, Plus, or Extension Modules

Start from verifiable requirements rather than product names.

| Situation | Reasonable starting choice | Reason |
|---|---|---|
| Static sites, virtual hosts, TLS, HTTP reverse proxy for a few services | Nginx OSS | Those features are already in the base platform |
| WebSocket/gRPC, static caching, request limiting, centralized logs | Nginx OSS | Usually configurable with standard capabilities; verify exact version/modules |
| Many backends needing active health probes and clear per-node state right at the proxy | Consider NGINX Plus | Provides active health checks and additional upstream observability |
| Proxy cookie-based session persistence, upstream management API, commercial support SLA | Evaluate NGINX Plus | Fits commercial operational capabilities and commitments |
| Only need header-transformation logic or specialized data handling | Check standard directives first, then consider modules | Avoid adding dependencies when built-in features suffice |
| Need Lua logic or external modules suited to a specialized environment | Evaluate the module/OpenResty ecosystem and maintainability | Account for update cost, support, and compatibility risk |

Selection cost is not only the Plus subscription price. With OSS, teams may have to build dashboards, external health probes, update workflows, and internal support procedures. With Plus, factor in subscription costs, operational fit, and release/tier constraints. High availability still demands at least multiple healthy backends, proper retry/timeout design, configuration management, monitoring, and network fault handling.

### Practical Decision Workflow

1. List **mandatory requirements**: load-balancing algorithm, active health checks, sticky session type, upstream management method, logging/metrics, and SLA.
2. Inventory **existing capabilities** on the target Nginx build; verify with version docs, `nginx -V`, and test configurations in a staging environment.
3. If a capability is missing, distinguish **Plus features** from **modules that can be added to OSS**. Check module origin, maintenance status, and upgrade path.
4. Test request paths when backends are slow, return 5xx, drop connections, expire TLS, and during proxy reloads. Decide based on real operational needs.

## 8. Common Misconceptions

**"You have to buy Plus to use reverse proxy, load balancing, or HTTPS."** False. All three are standard OSS capabilities; Plus only needs consideration when additional capabilities or commercial support are required.

**"OSS has no health checks."** Inaccurate. OSS has passive checks based on failed traffic attempts. What is commonly cited as Plus's addition is **active** checking.

**"Having dynamic modules gives you all Plus features."** False. Dynamic modules depend on build, product, license, and compatibility. `health_check` from the Plus example does not appear just by installing image filter or NJS modules.

**"Using `ip_hash` reliably pins sessions per user."** Not guaranteed. Many users can share one IP behind NAT, and user IPs can change. Choose application-side session storage or sticky sessions based on actual requirements.

**"Passing `nginx -t` means all upstreams are healthy."** False. That command validates syntax and certain file-open conditions; it does not verify that backends are ready, routes match, or certificates on every hop remain valid throughout operation.

## 9. Practice Exercises

**Exercise 1 — Feature classification.** A team deploys two HTTP backends and needs TLS, round-robin load balancing, caching, and a 100 requests/second limit on a policy zone. Does the team have to use Plus?  
*Suggested answer:* Not required. OSS has the necessary building blocks if built and configured appropriately. Define accurately how rate limits are counted, how over-limit requests are handled, and what key is used.

**Exercise 2 — Incident differentiation.** Using the OSS configuration in section 4, backend B hangs yet holds TCP connections open in certain cases. Why might users experience slow requests before the proxy stops picking B?  
*Suggested answer:* Passive checks detect failures through live requests and timeouts; there is no independent periodic probe. Tune safe timeouts/retries and consider active health checks or another detection mechanism.

**Exercise 3 — Module diagnosis.** After migrating a config from Plus to OSS, `nginx -t` reports `unknown directive "health_check"`. What should the operator do?  
*Suggested answer:* Confirm product/version; compare feature lists and redesign health checks using OSS capabilities or deploy Plus as required. Do not try to fix it by changing `location`, and do not load an `.so` from an unverified source.

**Exercise 4 — Extension evaluation.** A team proposes a third-party Brotli module to reduce bandwidth. Before installing it in production, what needs checking?  
*Suggested answer:* Availability via official packages; compatibility with Nginx and OS; library dependencies; provenance, maintenance, and security advisories; CPU/latency impact; and rollback capability during upgrades.

## 10. Operational Takeaways

- **OSS** covers most standard web server, virtual host, proxy, TLS, upstream, caching, access-limiting, and logging tasks.
- **NGINX Plus** is worth evaluating when active health checks, advanced upstream APIs/status, specialized session persistence, or commercial support are needed.
- **Extension modules** expand processing capabilities yet introduce requirements around build management, provenance, compatibility, security, and upgrades.
- To know whether a directive works, verify **right product + right version + right module + right configuration context**, and confirm with `nginx -t` plus testing on representative traffic.

IPs, hostnames, and configs in this lesson are for educational purposes. In real environments, add HTTPS, timeouts, IP trust policies, logs/metrics, access control for admin interfaces, and failure testing of backend faults before going into production.
