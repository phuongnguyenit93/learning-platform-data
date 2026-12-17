# Runtime Resolution When `proxy_pass` Uses Variables

## 1. The Problem: Backend DNS Changes, Yet Nginx Keeps Sending to the Old Address

In a reverse proxy system, a backend service name does not necessarily point to a fixed IP address. Recreated containers, replaced Pods, migrated servers, or auto-scaled services can cause DNS records to change.

Suppose an Nginx application forwards requests to `api.service.internal`:

~~~text
Initially:
  api.service.internal ──DNS A──> 10.20.0.11

After replacing the Pod/container:
  api.service.internal ──DNS A──> 10.20.0.27

Client ──HTTPS──> Nginx reverse proxy ──HTTP/HTTPS──> API
                    │
                    └── Which IP is Nginx currently using?
~~~

Many people assume that once DNS returns `10.20.0.27`, Nginx immediately sends all new requests there. In reality, **when Nginx resolves a name** and **how it caches the resolution result** depend on the configuration.

Specifically, these two seemingly similar directives **are not identical**:

~~~nginx
# Option A: hostname written directly.
proxy_pass http://api.service.internal:9000;
~~~

~~~nginx
# Option B: hostname inserted via a variable.
set $backend_host api.service.internal;
proxy_pass http://$backend_host:9000;
~~~

In standard Nginx configuration behavior, Option A typically resolves the name while reading the config (at startup/reload), whereas Option B can invoke the DNS resolver at **request processing time** with an appropriate `resolver` directive. Resolving at runtime **does not mean querying DNS on every single request**: Nginx caches results per TTL or `valid=`.

This lesson belongs to the **Upstream DNS** chapter in the **NETWORK_PROXY_NGINX** module. It ties into practical Nginx usage as a web server and reverse proxy, `server`/`location` selection, `upstream` and load balancing, TLS/HTTPS, while also affecting caching, WebSocket, gRPC, access control, rate limiting, logging, and backend error handling.

**Learning objectives:**

1. Distinguish a fixed hostname in `proxy_pass`, a hostname passed via a variable, and an `upstream` group name.
2. Explain how `resolver`, `resolver_timeout`, TTL, and `valid=` govern runtime address updates.
3. Write variable-based `proxy_pass` configs while routing URIs, query strings, and `Host` accurately.
4. Design dynamic DNS when running Nginx in Docker or Kubernetes without exposing DNS or SSRF vulnerabilities.
5. Diagnose `no resolver defined`, `could not be resolved`, NXDOMAIN, stale IP caching, and upstream 502 errors.
6. Test systematically using `nginx -t`, `nginx -T`, DNS lookup tools, `curl`, and logs.

## 2. When Does DNS Resolution Happen?

### 2.1. Static Name: Typically Resolved at Config Load

Suppose:

~~~nginx
location /api/ {
    proxy_pass http://api.service.internal:9000;
}
~~~

In this common pattern, Nginx typically resolves the hostname when reading the configuration, such as at startup or reload. If DNS changes later, do not assume running workers will automatically adopt the new address just because the DNS record changed.

A likely outcome:

~~~text
10:00  nginx start   api.service.internal -> 10.20.0.11
10:05  Old container deleted; DNS changes -> 10.20.0.27
10:06  New request arrives at Nginx
       Nginx may continue using 10.20.0.11
10:10  Reload config
       Nginx re-resolves -> 10.20.0.27
~~~

This timeline is illustrative, not a promise that every version and config style handles DNS identically. Nginx also offers dynamic resolution features for `upstream server ... resolve` on supported versions/builds, but **that is a different mechanism** from using variables in `proxy_pass`, which this lesson focuses on.

If a static hostname cannot be resolved during config load, errors like `host not found in upstream` can appear and Nginx refuses the new configuration. That differs from runtime DNS errors when the hostname is evaluated via a variable.

### 2.2. Using Variables: Hostname Can Be Resolved at Request Processing Time

~~~nginx
resolver 10.20.0.53 valid=30s;
resolver_timeout 3s;

location /api/ {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;
}
~~~

When `proxy_pass` uses variables to construct the target hostname, Nginx looks up the target name among declared `upstream` groups; if no group matches, Nginx uses the configured resolver to resolve the hostname at runtime.

In this example:

- `10.20.0.53` is a **placeholder DNS address** that must be replaced with your environment's real internal DNS.
- `resolver` tells Nginx where to query service names when runtime resolution is needed.
- `valid=30s` sets Nginx's DNS cache validity according to configuration policy.
- `resolver_timeout 3s` caps how long name resolution waits.
- `$backend_host` is the variable evaluated when handling a request.
- `proxy_pass http://$backend_host:9000;` uses that name as the HTTP target.

Never put `resolver 10.20.0.53` verbatim into production if your actual DNS server has a different address.

### 2.3. Comparing Three Cases

| Declaration | Example | Behavior to Remember |
|---|---|---|
| Static host in `proxy_pass` | `proxy_pass http://api.internal:9000;` | In standard configurations, hostname is resolved when reading/reloading config |
| Variable host | `proxy_pass http://$backend_host:9000;` | May require `resolver`; address is looked up at runtime with DNS caching |
| Upstream group name | `proxy_pass http://app_pool;` | `app_pool` can be a declared group name; DNS is not queried for the group name |

Example static upstream group:

~~~nginx
upstream app_pool {
    server 10.20.0.11:9000;
    server 10.20.0.12:9000;
}

server {
    location / {
        proxy_pass http://app_pool;
    }
}
~~~

Here `app_pool` is a logical name managed by Nginx. It is not a DNS hostname requiring an A record. Even if rewritten as:

~~~nginx
set $target app_pool;
proxy_pass http://$target;
~~~

Nginx can match the upstream group named `app_pool` before falling back to DNS. Therefore, do not conclude that every variable in `proxy_pass` necessarily triggers a DNS query.

**Version note:** Directives supporting address updates inside `upstream`, such as the `resolve` parameter on `server`, depend on Nginx version/distribution as well as resolver and shared-memory zone setup. Consult the documentation for your exact deployed binary before choosing them as an alternative to variable `proxy_pass`.

## 3. Declaring `resolver` in the Right Context

### 3.1. Basic Syntax

~~~nginx
http {
    resolver 10.20.0.53 valid=30s ipv6=off;
    resolver_timeout 3s;

    server {
        listen 8080;
        server_name api.example.test;

        location / {
            set $backend_host api.service.internal;
            proxy_pass http://$backend_host:9000;
        }
    }
}
~~~

`resolver` can be placed in `http`, `server`, or `location` contexts; `resolver_timeout` shares the corresponding scopes. Place it where requests actually require runtime DNS, rather than sprinkling it arbitrarily across every host.

Meaning table:

| Component | Role |
|---|---|
| `resolver 10.20.0.53;` | DNS server Nginx queries when name resolution is needed |
| `valid=30s` | Overrides DNS response cache lifetime per configuration |
| `ipv6=off` | Disables AAAA resolution; useful when upstream network is IPv4-only |
| `resolver_timeout 3s;` | Timeout waiting for resolution before failing |

Only set `ipv6=off` when you **genuinely want no IPv6 usage**. On dual-stack networks, verify IPv4/IPv6 connectivity and A/AAAA records rather than disabling a protocol as a generic workaround.

### 3.2. Not the Same Resolver as the Operating System Shell

Tools like `getent hosts api.service.internal` typically use the OS's name resolution mechanism via NSS, which may read `/etc/hosts` or other configured sources.

When resolving names at runtime with `resolver`, Nginx **does not necessarily use that same path**. Therefore:

~~~bash
getent hosts api.service.internal
~~~

succeeding **is insufficient to prove** Nginx's runtime resolver can query the name. Query the exact DNS configured in Nginx directly:

~~~bash
dig @10.20.0.53 api.service.internal A +short
dig @10.20.0.53 api.service.internal AAAA +short
~~~

Run `dig` in an environment that has the tool and network access to that DNS server. With Docker/Kubernetes, run tests from **the same container/Pod or matching network namespace** to avoid drawing conclusions from a different network environment.

### 3.3. DNS TTL and `valid=`

Suppose DNS returns the record:

~~~text
api.service.internal.  60  IN  A  10.20.0.11
~~~

The number `60` is the TTL returned by DNS. Under normal behavior, Nginx caches the answer based on TTL; the `valid=` option overrides the validity lifetime in Nginx's resolver.

Example:

~~~nginx
resolver 10.20.0.53 valid=10s;
~~~

Nginx reuses the cached result during the validity period and re-resolves when needed. **Do not interpret `valid=10s` as "every request hits DNS"**; multiple requests inside the validity window share the cached IP.

| Choice | Advantage | Trade-off |
|---|---|---|
| Short DNS cache | Detects IP changes faster | More DNS queries, more sensitive to DNS outages |
| Long DNS cache | Reduces resolver load and DNS dependency | Can retain old IPs longer |
| Omit `valid` | Honors DNS TTL by default | Depends on the DNS system's TTL policy |

Base real configurations on IP churn rate, resolver stability, traffic volume, failover requirements, and DNS cost. Do not force a multi-second TTL onto every service just out of a desire for "instant updates."

### 3.4. DNS Caching Is Not Health Checking

DNS tells you which address a name currently maps to; it does not prove the service at that address is healthy, listening on the port, or passing health endpoints.

~~~text
DNS returns: 10.20.0.27  [OK: name resolved]
TCP to :9000             [May fail]
TLS handshake            [May fail]
HTTP request             [May return 502/503/404]
Application health       [May fail DB or queue]
~~~

Even with runtime resolution, Nginx can still return 502 if the current IP is unreachable. A short TTL does not replace readiness probes, health checks, or appropriate timeout/retry policies.

## 4. URI Changes When `proxy_pass` Uses Variables: Common Pitfalls

Adding variables to `proxy_pass` **does not affect DNS alone**. It also alters the rules Nginx uses to construct the URI sent to the backend.

Suppose the client sends:

~~~http
GET /api/products?id=7&lang=vi HTTP/1.1
Host: api.example.test
~~~

Nginx has a prefix location:

~~~nginx
location /api/ {
    set $backend_host api.service.internal;
    # One of the proxy_pass options below.
}
~~~

### 4.1. `proxy_pass` Without a Target URI

~~~nginx
proxy_pass http://$backend_host:9000;
~~~

In the simple case, **with no rewrite** or internal URI change, the upstream request keeps the path/query:

~~~text
Client:  /api/products?id=7&lang=vi
Backend: /api/products?id=7&lang=vi
~~~

This works well if the backend expects API routes with the `/api/` prefix.

### 4.2. Adding a Trailing Slash to Variable `proxy_pass`

~~~nginx
proxy_pass http://$backend_host:9000/;
~~~

For a variable-based `proxy_pass`, when the directive **contains a URI part**, Nginx sends that URI per variable `proxy_pass` rules. You **must not mechanically apply** the prefix-replacement behavior of static hostnames.

In the case above, the specified URI is `/`; instead of passing `/products?id=7&lang=vi` as beginners often guess, the backend can receive **literal URI `/`**, dropping the expected path and query.

Compare with a static hostname:

~~~nginx
# Static host, in a standard prefix location:
location /api/ {
    proxy_pass http://api.service.internal:9000/;
}
~~~

With that static config, Nginx replaces `/api/` with `/`, so `/api/products` becomes `/products`. **The two mechanisms behave differently when variables appear in `proxy_pass`.**

### 4.3. Specifying the Full URI with `$request_uri`

If the goal is preserving the original request URI while using variables:

~~~nginx
proxy_pass http://$backend_host:9000$request_uri;
~~~

`$request_uri` holds the original path and query, e.g.:

~~~text
/api/products?id=7&lang=vi
~~~

However, if Nginx rewrote the path **internally** earlier, `$request_uri` still holds the **original** URI, not the rewritten URI. Use it only when you truly want to forward the original request URI verbatim.

### 4.4. Specifying the Current URI with `$uri$is_args$args`

~~~nginx
proxy_pass http://$backend_host:9000$uri$is_args$args;
~~~

- `$uri`: current path normalized or modified by Nginx during processing.
- `$is_args`: `?` if current query string is non-empty.
- `$args`: current query string.

This is useful when you need to send the **current** post-rewrite URI, though it may not be byte-for-byte identical to the raw original URI. Check edge cases around percent-encoding, double slashes, rewrites, and modified query arguments.

### 4.5. URI Prediction Table

Suppose `$backend_host=api.service.internal`, the request is `GET /api/products?id=7`, and there are no rewrites:

| Config Line | Upstream URI in the Described Case |
|---|---|
| `proxy_pass http://$backend_host:9000;` | `/api/products?id=7` |
| `proxy_pass http://$backend_host:9000/;` | `/` (fixed URI specified) |
| `proxy_pass http://$backend_host:9000/v1/;` | `/v1/` (does not auto-append `products`) |
| `proxy_pass http://$backend_host:9000$request_uri;` | `/api/products?id=7` |
| `proxy_pass http://$backend_host:9000$uri$is_args$args;` | `/api/products?id=7` |

If you want to strip `/api/` so the backend receives `/products`, design an **intentional URI transformation**, such as rewriting the path internally or building a transformed URI variable. Never append `/` after a variable hostname expecting Nginx to strip prefixes like a static hostname.

### 4.6. Combining `rewrite` with Variable `proxy_pass`

Suppose the backend only handles `/products`:

~~~nginx
location /api/ {
    set $backend_host api.service.internal;

    rewrite ^/api/(.*)$ /$1 break;
    proxy_pass http://$backend_host:9000;
}
~~~

For `/api/products?lang=vi`, after the internal rewrite the current URI is `/products?lang=vi`; `proxy_pass` **without a URI part** uses the rewritten URI accordingly.

`break` keeps processing in the current location; `last` tells Nginx to search locations again for the new URI, potentially entering a different handler. If `rewrite` introduces new query parameters, check rewrite's query-merging/dropping rules instead of expecting DNS or `proxy_pass` to fix query handling.

**Limitation:** Regex locations, named locations, `rewrite` flags, variables in `proxy_pass`, and internal redirects each have specific rules. For complex configs, verify with backend logs or an echo endpoint rather than guessing from the client URL.

## 5. HTTP `Host` and TLS SNI Are Separate Issues from DNS

### 5.1. Connection Address Differs from the Hostname the Backend Expects

Suppose DNS returns `10.20.0.27`, yet the backend only serves virtual host `api.service.internal`.

~~~nginx
location / {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;

    proxy_set_header Host $backend_host;
}
~~~

Nginx opens TCP to the DNS-resolved IP, while sending the HTTP header:

~~~http
Host: api.service.internal
~~~

This lets the backend match its internal virtual host if that is the application contract.

If the backend requires the public `Host` `api.example.test` (e.g., for tenant routing), you can use:

~~~nginx
proxy_set_header Host $host;
~~~

but only when the backend is built to accept the public hostname and the frontend already validates `Host`. Never pick `$host` purely out of habit.

### 5.2. Default Upstream `Host` Depends on `proxy_pass`

Without `proxy_set_header Host ...`, the Nginx HTTP proxy module defaults to sending the equivalent of `$proxy_host` as `Host`. The name in `proxy_pass` could be a dynamic hostname or an upstream group name, which does not necessarily match the virtual host the backend expects.

On hosts serving multiple apps on the same IP:port, a wrong `Host` can cause `404` errors or redirects to internal domains even when DNS and TCP are both healthy.

### 5.3. HTTPS Upstreams Need Both SNI and Certificate Verification

Suppose the backend serves HTTPS on port 8443, with a certificate for `api.service.internal`, and the internal CA is trusted by Nginx.

~~~nginx
location / {
    set $backend_host api.service.internal;

    proxy_pass https://$backend_host:8443;
    proxy_set_header Host $backend_host;

    proxy_ssl_server_name on;
    proxy_ssl_name $backend_host;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ssl/internal-ca.pem;
    proxy_ssl_verify_depth 2;
}
~~~

Here:

1. `resolver` obtains the destination IP for `$backend_host` when needed.
2. Nginx establishes TCP to a resolved address.
3. `proxy_ssl_server_name on` enables sending SNI; `proxy_ssl_name` specifies the TLS hostname to send/verify.
4. `proxy_ssl_verify on` and the trusted CA validate the upstream certificate.
5. After the TLS handshake, `proxy_set_header Host` identifies the virtual host at the HTTP layer.

**Successful DNS resolution does not prove TLS will succeed.** Conversely, a correct HTTP `Host` cannot fix a bad TLS SNI or certificate because the TLS handshake finishes before the backend reads the HTTP request.

Defaults for `proxy_ssl_server_name` and `proxy_ssl_verify` in many Nginx configurations are `off`. Do not confuse "`https://` encrypts the connection" with "Nginx verified the upstream's identity"; when security matters, configure and verify SNI, certificate, and CA properly.

## 6. Complete Example: Docker DNS and Dynamic Backend Names

Docker with a **user-defined network** normally provides internal DNS at `127.0.0.11` to containers in that network. The following example assumes:

- The Nginx container is attached to the same Docker network as two service containers `api` and `media`.
- Docker internal DNS resolves `api` and `media` to their current IPs.
- Both backends listen on port `9000`.
- Nginx serves HTTP on port `8080` in the lab.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Suitable only when Nginx runs inside a Docker network with this embedded DNS.
    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 2s;

    # Allowlist mapping public host -> internal hostname.
    map $host $backend_host {
        default "";
        api.example.test   api;
        media.example.test media;
    }

    log_format dns_lab
        'rid=$request_id host=$host backend="$backend_host" '
        'proxy_host="$proxy_host" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'status=$status rt=$request_time';

    # Reject unknown hosts; _ is not a wildcard, default_server sets the fallback.
    server {
        listen 8080 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 8080;
        server_name api.example.test media.example.test;
        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            # If map rejects this host, drop before proxying.
            if ($backend_host = "") {
                return 444;
            }

            proxy_pass http://$backend_host:9000;

            # Backend expects internal service hostname.
            proxy_set_header Host $backend_host;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;
        }
    }
}
~~~

### 6.1. Role of Each Component

- `resolver 127.0.0.11`: Docker's internal runtime DNS, not a DNS address to copy onto arbitrary hosts.
- `valid=10s`: Nginx caches results for a bounded duration; when container IPs change, you may need to wait for cache expiration.
- `map $host $backend_host`: selects **only two controlled internal hostnames**. Never take backend names from query params or arbitrary Internet-supplied hostnames.
- `server_name` and `default_server`: separate valid virtual hosts from unwanted hosts.
- `if ($backend_host = "") { return 444; }`: uses `if` strictly with a simple `return` to block empty values in the lab; never build complex rewrite logic with `if`.
- `proxy_pass http://$backend_host:9000;`: triggers runtime DNS if the name does not match a declared upstream group.
- `proxy_set_header Host $backend_host;`: assumes backends accept internal `Host` values `api` or `media`. If real backends expect the public `Host`, adjust the strategy.
- Logs capture intended `backend` and actual `$upstream_addr`, aiding DNS and IP verification.

### 6.2. Testing Once Services Are Running

From a host able to reach Nginx's lab port:

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/health

curl -i -H 'Host: media.example.test' \
  http://127.0.0.1:8080/health
~~~

Whether the response status is 200 or 404 depends on whether the backend defines `/health` and accepts the `Host`. More importantly, check that the access log shows `backend=api` or `backend=media` and `upstream_addr` matches the active IP:port.

If the `api` container changes IP while keeping its DNS service name unchanged, keep testing past the cache TTL; logs show the active upstream IP. **Do not expect instant IP switching**, and avoid tearing down live containers purely to test.

### 6.3. When Does This Example Not Apply?

- Nginx runs directly on a Linux host outside a Docker network with embedded DNS: `127.0.0.11` will not serve DNS.
- The backend sits on a different network so `api` is unknown to Nginx's Docker DNS.
- The backend listens on a port other than `9000`.
- The backend validates a different `Host` or requires HTTPS/SNI.
- Logging/temp directories do not exist or Nginx lacks write permission.

Adjust resolver, hostnames, ports, and Host/TLS policies to match your actual topology.

## 7. Kubernetes: Service DNS, ClusterIP, and Headless Services

In Kubernetes, a DNS name might look like:

~~~text
api.default.svc.cluster.local
~~~

When using `resolver` inside an Nginx Pod, specify the actual DNS IP reachable by the Pod (typically the cluster's CoreDNS/kube-dns); **never blindly copy Docker's `127.0.0.11` into Kubernetes**.

Example:

~~~nginx
# 10.96.0.10 is only an example cluster DNS IP.
resolver 10.96.0.10 valid=15s ipv6=off;
resolver_timeout 3s;

location /api/ {
    set $backend_host api.default.svc.cluster.local;
    proxy_pass http://$backend_host:9000;
}
~~~

### 7.1. ClusterIP Services vs. Headless Services Differ

- **ClusterIP Service:** DNS usually returns the Service's fairly stable ClusterIP, while kube-proxy/CNI/internal load balancing routes traffic to actual backend Pods. When Pods change IPs, the Service name still maps to the **same ClusterIP**. Thus, not every Pod rotation forces Nginx to re-resolve DNS.
- **Headless Service:** DNS can return the IPs of individual endpoints/Pods. When the endpoint list changes, Nginx needs to refresh DNS results per TTL/cache if it is going to send requests to the updated set of addresses.

Choose the approach fitting your goal: let the Kubernetes Service absorb Pod IP changes, or let Nginx pick among DNS-returned addresses itself. If Nginx needs sophisticated load balancing, health checks, or keepalive policies, evaluate appropriate `upstream` mechanisms and Nginx version features rather than assuming DNS A records replace full upstream management.

### 7.2. Multi-Record DNS Is Not a Complete Load-Balancing Strategy

A single name can return multiple A/AAAA records. Nginx can use those resolved addresses according to the selection behavior for that upstream form. However, that does not automatically provide:

- Active health checks per Pod;
- Weights and application slow start;
- Readiness tracking outside DNS;
- Per-backend or per-tenant connection limits;
- Graceful handling of all open sessions when an old endpoint disappears.

If you need those behaviors, design proper upstream service discovery and load balancing, and verify your exact Nginx version.

## 8. SSRF Risks When Clients Control the Proxy Hostname

Variables in `proxy_pass` are powerful—and dangerous when populated from untrusted input.

**Unsafe configuration:**

~~~nginx
location /fetch {
    proxy_pass http://$arg_target;
}
~~~

A caller can control the `target` query param, pointing Nginx to disallowed internal hosts or IPs. This is **server-side request forgery (SSRF)**: Nginx makes HTTP requests on the client's behalf.

Similarly:

~~~nginx
# Never use blindly with Internet-supplied Host headers.
proxy_pass http://$http_host;
~~~

If the request `Host` is client-controlled, clients can aim the proxy at unintended targets. Risks include reaching metadata endpoints, internal control planes, services listening only on private networks, or escaping network segmentation.

### 8.1. Security Policy

1. **Allowlist target hostnames** via `map` or config/server-controlled mappings; never let arbitrary query params or headers become upstream URLs.
2. Use a **trusted DNS resolver**, such as Docker/Kubernetes/VPC internal DNS, never a client-chosen DNS.
3. Enforce **egress network policies/firewalls** so Nginx can only connect to approved services/ports; never treat a hostname allowlist as your sole defense.
4. Inspect upstream redirects if the proxy or app follows redirects automatically; redirected hostnames must not bypass policy.
5. Maintain trust boundaries on `Host`, `X-Forwarded-Host`, `X-Forwarded-For`, and trace headers.
6. Avoid logging raw headers/queries with secrets; protect `nginx -T` output because dumps can expose sensitive details.

**Note:** Even an allowlisted hostname can be pointed to unwanted IPs if the DNS source is tampered with or misoperated. Combine trusted DNS, egress controls, and TLS verification where appropriate.

### 8.2. When Per-Tenant Routing Is Needed

If each tenant has its own backend, do not concatenate a client-supplied `tenant` string directly into a DNS hostname and proxy freely. Authenticate the tenant, look up a controlled mapping, and allow only safe targets. A syntactically valid tenant name does not make the network destination it resolves to trustworthy.

## 9. Common Errors with Runtime DNS

### 9.1. "no resolver defined to resolve ..."

Example config:

~~~nginx
location / {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;
}
~~~

Without an appropriate `resolver`, when a request requires Nginx to resolve a dynamic hostname, it can fail with:

~~~text
no resolver defined to resolve api.service.internal
~~~

This is a **runtime resolution** error, distinct from the startup `host not found in upstream` error of static hostname configs.

**How to fix:** Declare `resolver` in the right context pointing to a DNS server Nginx can actually reach. Do not simply add `resolver 8.8.8.8;` for internal hostnames, because public DNS generally does not know private names and sending internal queries externally can leak private names.

### 9.2. "could not be resolved" or DNS NXDOMAIN

Even with a resolver configured, the hostname might not exist or DNS may fail to answer.

Check:

- Is the service name spelled properly, including namespace/domain suffix when needed?
- Does the DNS server return valid A/AAAA or CNAME records?
- Is the Nginx container/Pod on the right network and DNS view?
- Are DNS UDP/TCP ports blocked by a firewall?
- Is `ipv6=off` blocking an IPv6-only (AAAA-only) service?
- Does Nginx's DNS cache still hold a previous answer?

Do not infer behavior from a DNS lookup on your dev laptop; results inside Nginx's network namespace can differ.

### 9.3. DNS Changed IP, Yet Nginx Still Uses the Old IP

Possible causes:

- `proxy_pass` uses a **static** hostname, with no runtime resolution as assumed.
- Config uses a variable, yet the resolver cache is still valid per TTL/`valid`.
- An intermediate DNS resolver or service discovery layer has not updated yet.
- Nginx is still running an older config because reload failed.
- Multiple Nginx replicas query different resolvers/caches and sit at different refresh points.

Check by comparing **current DNS A/AAAA addresses**, **upstream IPs in access logs**, and **the actually running Nginx config**.

### 9.4. Name Resolved Properly, Yet Returns 502

DNS success only proves Nginx got an IP; you could still have:

- Nothing listening on that IP:port;
- Network policy or firewall blocking the connection;
- Backend rejecting the request due to wrong `Host`;
- Wrong TLS SNI/certificate/CA;
- Backend closing the connection or timing out;
- Backend unready even though DNS already points to it.

Read `error_log` to distinguish `connect() failed`, timeouts, TLS handshake errors, invalid HTTP headers, and other causes. If traffic already reached the backend and returned 404, check URI/`Host` before touching DNS.

## 10. Repeatable Diagnostic Workflow

### 10.1. Step 1 — Check Configuration on Disk

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` validates syntax and certain file/reference checks.
- `nginx -T` prints the parsed config (including `include` files), helping locate `resolver`, `resolver_timeout`, `proxy_pass`, `map`, or `set`.

Neither command proves runtime DNS succeeds or sends requests to the backend. `nginx -T` reflects config on disk at that instant, not necessarily what running workers serve if a reload hasn't completed. Handle sensitive data in the output carefully.

### 10.2. Step 2 — Check DNS from Nginx's Environment

With placeholder internal DNS `10.20.0.53`:

~~~bash
dig @10.20.0.53 api.service.internal A +short
dig @10.20.0.53 api.service.internal AAAA +short
~~~

Do not rely solely on `ping` or `getent`. A hostname might resolve via `/etc/hosts` for the shell while Nginx's own resolver ignores that source. If Nginx runs in a container, run checks from inside that container/network namespace when tools and permissions allow.

### 10.3. Step 3 — Send Requests with the Right Virtual Host

Assuming the lab server listens on `8080`:

~~~bash
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/health
~~~

If using HTTPS on the frontend before public DNS points to your test machine, use `curl --resolve` to pin the connection IP while keeping the URL's Host/SNI:

~~~bash
curl -v --resolve api.example.test:443:203.0.113.10 \
  https://api.example.test/health
~~~

`203.0.113.10` is a documentation IP; replace it with a real authorized test IP. `--resolve` in curl only controls the **client → Nginx** path; it **does not alter the runtime DNS Nginx uses to find upstreams**.

### 10.4. Step 4 — Inspect Upstream and DNS Error Logs

A log format for a lab environment:

~~~nginx
# Place in http:
log_format upstream_dns
    'rid=$request_id host=$host proxy_host=$proxy_host '
    'target="$backend_host" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'status=$status rt=$request_time '
    'request="$request"';

# Place in server or location:
access_log /var/log/nginx/upstream-dns.log upstream_dns;
~~~

This snippet assumes `$backend_host` is validly defined in the config, such as via `map` in section 6 or `set` in the relevant location. If that variable does not exist, replace it with your actual variable. Do not drop this log format into a config without `$backend_host` and expect `nginx -t` to pass.

- `target` shows the intended upstream name;
- `$upstream_addr` identifies the actual IP:port chosen if an upstream connection was attempted;
- `$upstream_status` distinguishes upstream responses/attempts;
- `$status` shows the final code from Nginx and does not explain DNS failures by itself.

Not every error has an `$upstream_addr`. If the runtime resolver fails to find an address, the failure occurs **before any upstream connection**.

### 10.5. Step 5 — Test IP Changes in Staging

A proper test for runtime DNS:

1. Ensure a stable hostname and a controlled DNS server.
2. Send requests and record current `upstream_addr`.
3. Update the DNS mapping for that hostname to another test backend; never disrupt production.
4. Confirm DNS returns the new address.
5. Watch requests and logs for at least the expected TTL/`valid` window, accounting for intermediate DNS update latency.
6. Verify Nginx uses the new address and the new backend handles port, `Host`, and TLS properly.
7. Test when DNS temporarily stops responding and when the new backend returns 503, distinguishing DNS errors from application errors.

If Nginx keeps hitting the old IP, revisit static vs. variable hostname config and verify the real config was reloaded.

## 11. Runtime DNS and the Difference Between Availability and Performance

### 11.1. Short TTLs Do Not Cure an Overloaded Backend

When a backend returns 503 because it is overloaded, dropping `valid=30s` to `valid=1s` helps nothing if DNS keeps returning the same IP or service discovery has not changed the endpoint list. That change also generates extra DNS queries.

Likewise, a new DNS answer might point to a backend that has not passed readiness checks yet. Requests will still fail with 502/503 until the application is truly ready.

### 11.2. When Are Retries Useful?

Nginx offers `proxy_next_upstream` to try another upstream under certain conditions. However, with variable `proxy_pass` and multi-address hostnames, retry/failover behavior depends on how the name resolved, the available address list, attempt limits, and the HTTP method.

Specifically:

- Read-only GET requests can be retried in a controlled manner on upstream errors.
- Order/payment POST requests should not be replayed arbitrarily after a backend may already have received and committed the request.
- Streaming uploads cannot automatically replay bodies once partially sent to a backend.
- `proxy_next_upstream` defines when Nginx may switch backends; it does not replace idempotency keys, retry budgets, or health checks.

Runtime DNS updates **target addresses**. It does not guarantee exactly-once request execution or safe application-level failover.

### 11.3. Connections and Caches When IPs Change

When DNS switches IPs, **already-established** TCP or TLS connections to the old backend do not magically turn into connections to the new backend. Long-lived requests, WebSocket connections, and connection pools must be handled separately.

Similarly, Nginx's response cache can serve stored content **without contacting any backend**. If a GET keeps returning stale content, the culprit may be `proxy_cache` or a CDN cache rather than stale DNS.

For long-lived WebSocket or gRPC streaming, DNS TTL expiration only matters when selecting targets for subsequent new connections/requests; it does not migrate an open stream to the new IP.

## 12. Comparing Architectural Options

| Option | Best Fit When | Limitations to Remember |
|---|---|---|
| Static host `proxy_pass` | Backend IPs are stable and reloads are manageable | Addresses usually stay bound to config load time in common usage |
| Variable host `proxy_pass` + `resolver` | Service name changes IPs and runtime updates are wanted | Needs reachable DNS, TTL/cache management, and safe target control |
| Static IP `upstream` | Explicit weights/backup/upstream policies desired | IP changes require config updates/reloads |
| `upstream ... resolve` on supported versions | Upstream group updates tracked via DNS desired | Version requirements, shared zone, and separate resolver; check docs |
| Kubernetes ClusterIP Service | Kubernetes handles Pod endpoint changes | Nginx usually sees only the ClusterIP, not individual Pods directly |
| Headless Service + runtime DNS | Receiving Pod IP sets via DNS is desired | TTL, readiness, multi-address, and load balancing need live measurement |
| API gateway / service mesh | Rich service discovery, health, policies, and observability needed | Higher operational complexity and overhead |

No single option fits every deployment. Choose based on IP churn frequency, DNS topology, TLS, health semantics, request lifetimes, connection restrictions, and failover tolerance.

## 13. Hands-On Exercises with Suggested Solutions

### Exercise 1 — When Does Resolution Happen?

~~~nginx
location / {
    proxy_pass http://api.service.internal:9000;
}
~~~

DNS for `api.service.internal` changes IP after Nginx starts, and Nginx has not been reloaded.

**Question:** Can you assume new requests automatically use the new IP?

**Hint:** No with standard static hostnames. Check the DNS mechanism of your config/version, or move to an appropriate runtime resolver model if updates without reloads are required.

### Exercise 2 — Finding the Missing Resolver Error

~~~nginx
location / {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000;
}
~~~

Nginx returns 502 and the error log contains `no resolver defined to resolve api.service.internal`.

**Hint:** Add a reachable `resolver` at the appropriate `http`/`server`/`location` scope along with `resolver_timeout`. Verify DNS from the same network namespace. Do not blindly substitute public DNS for internal names.

### Exercise 3 — Does a Short TTL Mean Querying DNS on Every Request?

~~~nginx
resolver 10.20.0.53 valid=10s;
~~~

**Hint:** No. DNS results are cached during the validity window; requests within that window can share the cached IP. Once expired, the next resolution can obtain the new address.

### Exercise 4 — Trailing Slash Mistake with Variables

~~~nginx
location /api/ {
    set $backend_host api.service.internal;
    proxy_pass http://$backend_host:9000/;
}
~~~

The client calls `GET /api/products?id=7`, and the backend only has a `/api/products` handler.

**Hint:** When `proxy_pass` has variables and a fixed URI `/`, do not expect Nginx to keep `/api/products?id=7` or strip `/api/` to `/products?id=7` like a static host. Consider omitting the URI part in `proxy_pass`, or explicitly passing `$request_uri`/`$uri$is_args$args` as needed.

### Exercise 5 — When Does `$request_uri` Differ from `$uri`?

Nginx rewrites `/old/items?x=1` to `/new/items?x=1` and then runs:

~~~nginx
proxy_pass http://$backend_host:9000$request_uri;
~~~

**Hint:** `$request_uri` still holds the original URI `/old/items?x=1`; to send the current post-rewrite URI, construct the target using `$uri$is_args$args` or omit the URI part in `proxy_pass` as appropriate.

### Exercise 6 — Wrong Upstream `Host`

Nginx accurately resolves `api.service.internal` to the backend IP, yet the backend always returns 404 because its web server only serves virtual host `api.service.internal`, whereas Nginx sends `Host: api.example.test`.

**Hint:** Set the HTTP `Host` per backend contract, such as `proxy_set_header Host $backend_host;`. DNS success and TCP connect success do not guarantee the right HTTP virtual host was selected.

### Exercise 7 — HTTPS Upstream Still Returns 502

~~~nginx
proxy_pass https://$backend_host:8443;
proxy_set_header Host $backend_host;
proxy_ssl_verify on;
~~~

The backend only has a certificate for `api.service.internal`, yet Nginx has not enabled SNI or set the right CA.

**Hint:** Check `proxy_ssl_server_name on;`, `proxy_ssl_name $backend_host;`, `proxy_ssl_trusted_certificate`, and TLS verification logs. HTTP `Host` does not replace SNI/certificates.

### Exercise 8 — Accessing Disallowed Hosts

~~~nginx
proxy_pass http://$arg_target;
~~~

**Question:** What problem can an Internet client cause?

**Hint:** SSRF: the client controls which target Nginx connects to. Replace with an allowlist hostname mapping, egress controls, trusted DNS, and tenant authentication; never assemble hosts arbitrarily from queries or headers.

### Exercise 9 — Kubernetes Service After Pod IP Changed

The API Pod's address changes from `10.2.0.17` to `10.2.0.29`, yet `api.default.svc.cluster.local` still returns the same ClusterIP.

**Hint:** This can be normal behavior for a ClusterIP Service; Nginx does not necessarily need to see the new Pod IP to keep working. With a headless Service, DNS usually returns endpoint IPs, so updates work differently.

### Exercise 10 — Designing a Test Matrix

A Docker Nginx setup proxies to service names that change across deployments; it has frontend TLS, HTTPS backends, a long-lived WebSocket route, and bounded retries for GETs.

**Requirement:** List at least eight pre-deployment test scenarios.

**Hint:** Initial DNS resolution; wrong service name; unresponsive DNS; A record IP switch; stale cached IP; un-reloaded Nginx; IPv6-only; right IP but closed port; wrong HTTP `Host`; wrong TLS SNI/cert; requests with paths/queries; variable `proxy_pass` with/without URI; open WebSocket during IP change; backend 502; HTTP GET retry; non-idempotent POST; upstream IP logging; client-supplied hostnames rejected. Observe DNS, TCP, TLS, HTTP, and application layers independently.

## 14. Pre-Production Checklist

- **DNS target:** which internal hostname is used? Is it a system-managed service name?
- **Resolution mechanism:** static hostname, variable `proxy_pass`, or version-supported `upstream ... resolve`?
- **Resolver:** which DNS IP is reachable by Nginx from the right container/Pod/host? Does it meet reliability and security needs?
- **TTL:** how fast must IP updates occur? Does `valid=` risk stale caches or excessive DNS queries?
- **URI:** does variable `proxy_pass` include a URI component? Have paths, queries, rewrites, and trailing slashes been tested?
- **Host/TLS:** which `Host` does the backend expect? If HTTPS, are SNI, verification, and CA set accurately?
- **Security:** do targets come from an allowlist? Do egress policies block unauthorized private targets/SSRF?
- **Availability:** DNS failure differs from backend failure; do timeouts/retries/health checks match HTTP methods and business logic?
- **Observability:** do logs include intended target hostname, `$upstream_addr`, status, and DNS errors?
- **Rollout:** has the config passed `nginx -t`, real request tests, clean reload, and verification across all replicas?

## 15. Summary

1. **Static hostnames and variable hostnames in `proxy_pass` have different resolution lifecycles.** With variables, Nginx can use `resolver` to resolve addresses at runtime instead of depending purely on startup/reload time.
2. **`resolver` is Nginx's own DNS setting**, not automatically equivalent to `/etc/hosts` or the shell's resolver. Verify directly from the exact network namespace.
3. **`valid=` and TTL control caching**, not querying DNS on every request or instantaneously switching IPs.
4. **Variables in `proxy_pass` also affect URIs.** A `/` or fixed target URI can cause Nginx to send a different path than expected. Use `$request_uri` or `$uri$is_args$args` when explicitly constructing URIs.
5. **HTTP `Host`, TLS SNI, and DNS are three separate layers.** Valid DNS can still produce 404 from wrong `Host` or 502 from certificate/port/network errors.
6. **Do not create an open proxy.** Never take `proxy_pass` destinations directly from clients; use allowlists, trusted resolvers, and outbound network restrictions.
7. **Runtime DNS does not replace health checks, load balancing, or idempotency.** Changing IPs does not guarantee backend readiness, safe request retries, or migrating open streams to new endpoints.
8. **Measure with real requests.** `nginx -t` only validates configuration; compare DNS answers, actual upstream IPs, responses, and logs after IP changes or errors.

When designing reverse proxies for environments where backend addresses change frequently, the essence is not merely "turning on runtime DNS" but **picking the right resolution mechanism, bounding caches sensibly, preserving URI/Host/TLS semantics, and verifying outcomes in logs**.

**Official references to check for your deployed version:**

- [Nginx HTTP proxy module — proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx HTTP core module — resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver)
- [Nginx HTTP core module — resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver_timeout)
- [Nginx HTTP upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
