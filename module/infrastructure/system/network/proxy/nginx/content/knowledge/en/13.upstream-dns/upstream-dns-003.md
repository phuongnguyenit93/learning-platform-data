# Evaluating Behavior When Service IPs Change While Nginx Is Running

In the **Upstream DNS** chapter of the **NETWORK_PROXY_NGINX** module, a very common situation when deploying a reverse proxy is that the backend's internal domain name stays the same while the IP address behind that domain name changes. This occurs when pods are replaced, containers are recreated, VMs migrate, services fail over, load balancers change, or rolling updates roll out.

Example:

```text
api.service.internal → 10.20.0.11  (before deployment)
api.service.internal → 10.20.0.12  (after deployment)
```

The critical question is: **Does a running Nginx automatically start using the new IP?**

**There is no single universal answer across all configurations.** If the domain name is used in a way resolved at configuration load time, Nginx typically keeps connecting to the previously resolved set of IPs until the configuration is reloaded. If an appropriate dynamic resolution mechanism is used, Nginx can update destination IPs while running, subject to DNS caching, TTL, upstream state, and the capabilities of the Nginx version.

This lesson helps learners predict, measure, and handle that difference when using Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. This knowledge is also essential for caching, WebSocket, gRPC, logging, timeouts, rate limiting, and troubleshooting backends.

**Learning objectives:**

- Distinguish **name resolution at configuration load time** from **dynamic name resolution at runtime**.
- Explain why a DNS record has changed while Nginx may still send requests to the old IP.
- Compare static names in `proxy_pass`/`upstream server`, `server ... resolve`, and `proxy_pass` with variables.
- Understand the roles of `resolver`, `valid`, DNS TTL, `zone` shared memory, and version constraints.
- Distinguish DNS changes from replacing open TCP connections and in-flight traffic.
- Design a controlled IP change test, using `$upstream_addr` and logs to verify which IP Nginx actually selects.
- Build a cutover procedure with overlap, rollback, and 502/504 observability.

## 1. Distinguishing Service Name from IP Address

A hostname such as `api.service.internal` can map to one or more IP addresses via DNS:

```mermaid
flowchart LR
    C["Client"] --> N["Nginx reverse proxy"]
    N --> D["DNS: api.service.internal"]
    D --> A["IP A: 10.20.0.11"]
    D --> B["IP B: 10.20.0.12"]
    N --> U["HTTP connection to backend"]
```

The diagram only illustrates **name lookup** and **application connection**. In practice, Nginx may use IPs resolved and stored in config/cache without querying DNS for every request.

Three components must be kept separate:

1. **Logical name:** `api.service.internal` — what the operator puts in the configuration.
2. **DNS records:** `A`/`AAAA` or another service discovery mechanism identifying which IPs may be used for that name.
3. **Actual upstream address:** for example `10.20.0.11:9000` — the TCP target Nginx connects to during a request attempt.

DNS does not transport HTTP requests. Once it knows the IP, Nginx connects to that address; whether subsequent requests reuse the old IP or re-lookup depends on configuration and state.

### 1.1. Causes of Service IP Changes

| Situation | Address That Can Change | Consequence If Nginx Keeps Old IP |
|---|---|---|
| Container recreated | Container IP A → Container IP B | Connections go to a vanished container |
| Kubernetes pod replaced | Old Pod IP → New Pod IP | If targeting pod name/IP directly instead of a stable Service, address must update |
| VM/backend failover | Old VM → New VM | Traffic may keep hitting a node that left the system |
| DNS load distribution | Set of A records changes | Active peer list may no longer reflect current DNS |
| Cluster switch via CNAME | CNAME/target IP changes | Requires new resolution chain per cache and chosen mechanism |
| Blue–green deployment | old pool → new pool | Traffic may still go to the old pool |
| Internal DNS address change | A/AAAA changes | IPv4/IPv6 or network path may no longer be valid |

Do not equate every DNS name with a pod IP. In Kubernetes, a **ClusterIP Service** can keep a stable address while the pods behind it change; in that model, kube-proxy/eBPF/service routing forwards traffic to new pods without Nginx having to re-resolve the hostname. Conversely, a **headless Service** may directly return multiple Pod IPs whose membership changes over time.

## 2. The Familiar Default: Nginx Resolves Hostnames at Config Load

Consider a simple HTTP proxy config:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api.service.internal:9000;
        }
    }
}
```

When using a fixed hostname like this (without a special runtime resolution mechanism), Nginx normally **resolves the name when loading the configuration**. If the name has multiple addresses, Nginx can use the resolved addresses for peer selection.

Suppose when Nginx starts:

```text
api.service.internal A 10.20.0.11
```

Nginx loads the config successfully and begins forwarding requests to `10.20.0.11:9000`.

Later, DNS is updated to:

```text
api.service.internal A 10.20.0.12
```

Crucially: **the new DNS record does not automatically alter the IP set already loaded by Nginx.** With this static pattern, the running Nginx may keep trying `10.20.0.11:9000` for new requests, even though running `dig` right now returns `10.20.0.12`.

### 2.1. Timeline Diagram

```mermaid
sequenceDiagram
    participant O as Operator
    participant D as DNS
    participant N as Static Nginx
    participant A as Old backend 10.20.0.11
    participant B as New backend 10.20.0.12
    O->>D: A record = 10.20.0.11
    O->>N: Start or reload config
    N->>D: Resolve name
    D-->>N: 10.20.0.11
    N->>A: Proxy request
    O->>D: Change A record = 10.20.0.12
    Note over N: Not reloaded yet; keeps loaded IP
    N->>A: New requests can still hit old IP
    O->>N: Reload config
    N->>D: Re-resolve during config load
    D-->>N: 10.20.0.12
    N->>B: New workers/config use new IP
```

This diagram describes a typical static model, not an exact timing guarantee. During a reload, old and new workers can coexist temporarily; in-flight requests/connections may remain bound to old peers.

### 2.2. A Short-TTL Record Does Not Make Static Nginx Switch IPs Automatically

Suppose the DNS server returns:

```text
api.service.internal.  5  IN  A  10.20.0.12
```

A 5-second TTL recommends a caching duration for **DNS clients that actually perform queries and honor TTL**. If the Nginx configuration resolved the name once at config load and uses no dynamic resolution mechanism, waiting 5 seconds, 30 seconds, or 10 minutes **does not force Nginx to query DNS again**.

This is a common reasoning mistake: *"The TTL expired, so Nginx must be using the new IP."* That holds true only when **Nginx's configuration uses an appropriate re-resolution mechanism**.

### 2.3. `upstream server` with a Hostname Does Not Automatically Mean Dynamic DNS

Example:

```nginx
http {
    upstream app_pool {
        server api.service.internal:9000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_pass http://app_pool;
        }
    }
}
```

Without `resolve` or an equivalent membership update mechanism, hostnames on `server` lines are also typically resolved at config load time. Changing DNS afterward does not automatically update active upstream peers.

Naming an upstream `app_pool` **does not** enable service discovery; it only creates a logical group for `proxy_pass` to reference.

## 3. Three Strategies for Updating Upstream Addresses

| Strategy | Config Pattern | DNS Changes While Nginx Runs | Key Points |
|---|---|---|---|
| Static proxy URL | `proxy_pass http://api.service.internal:9000;` | Usually does not change loaded IP; requires reload | Simple, but prone to stale DNS |
| Static upstream group | `server api.service.internal:9000;` | Usually does not update without `resolve` | Allows weight/failover config, but membership doesn't track DNS automatically |
| Dynamic upstream peer | `server api.service.internal:9000 resolve;` | Can update peers per DNS at runtime | Needs `zone`, `resolver`, and supported version/module |
| Dynamic proxy URL via variable | `proxy_pass http://$backend_target;` | Can query/update DNS via `resolver` at runtime | Watch URI behavior, variables, security, and differences from upstream groups |

**Do not switch an entire application to a different strategy just because of a single DNS error.** Understand how the backend changes IPs and which directives your running Nginx version supports.

## 4. What `resolver` Is and What It Is Not

`resolver` lets Nginx use a specified DNS server when a runtime resolution mechanism needs it:

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    server {
        listen 8080;
        # ... locations ...
    }
}
```

Meaning:

- `10.20.0.53`: DNS server address Nginx can query when performing dynamic resolution.
- `valid=10s`: DNS cache validity configured in Nginx; can override the lifetime from the DNS response.
- `ipv6=off`: only when disabling AAAA lookups for environments without IPv6 support; not a mandatory default everywhere.
- `resolver_timeout 3s`: wait timeout when performing DNS resolution via the resolver mechanism.

These addresses are illustrative. **Do not use that DNS server IP if it is not your environment's actual resolver.** Across Kubernetes, Docker, VMs, or corporate networks, DNS servers differ and split-horizon DNS can return different answers depending on network location.

### 4.1. Declaring `resolver` Does Not Automatically Fix Every Static Hostname

A common mistake:

```nginx
http {
    resolver 10.20.0.53 valid=5s;

    server {
        listen 8080;

        location / {
            proxy_pass http://api.service.internal:9000;
        }
    }
}
```

Merely adding `resolver` **does not always cause fixed hostnames in `proxy_pass` to be re-resolved when DNS changes**. To get runtime resolution, there must be a **mechanism that actually invokes the resolver**, such as `server ... resolve` on a supported version or `proxy_pass` with variables in a controlled design.

### 4.2. DNS Cache and TTL

Suppose runtime DNS returns `TTL=30s`. Without `valid`, the Nginx resolver can cache according to DNS TTL/conditions. With `valid=5s`, the validity period can be overridden to 5 seconds per configuration.

However:

- `valid=5s` **does not guarantee** Nginx picks the new IP exactly 5 seconds after the record is edited.
- Intermediate resolvers, authoritative DNS, cached responses at other layers, and query failures can all affect timing.
- Changing a backend's IP does not immediately close open TCP connections to the old IP.
- Query frequency depends on cache state, traffic, algorithms, and runtime mechanics.

The accurate conclusion is that **the runtime resolver can refresh per cache expiration**, not "every request queries DNS" or "cutover completes in exactly 5 seconds."

### 4.3. Nginx's Resolver vs. the Operating System's Resolver

When a hostname is resolved at config load time, Nginx can go through the OS naming mechanism and sources such as `/etc/hosts`, NSS, and DNS depending on the platform.

When resolving dynamically with Nginx's `resolver`, the configured DNS server is the primary source; **do not assume** `/etc/hosts` contents are consulted the same way as startup lookups.

Hence two tools on the same machine can observe different results:

```bash
getent ahostsv4 api.service.internal
dig @10.20.0.53 api.service.internal A
```

`getent` follows OS name lookup, whereas `dig @...` queries a specific DNS server. If the two outputs differ, investigate the resolution source rather than assuming one side must be wrong.

## 5. Dynamic Upstreams with `server ... resolve`

In supported Nginx versions, an upstream can be configured to **monitor hostname IP changes and update peers when DNS changes**.

HTTP example:

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    upstream api_pool {
        zone api_pool 64k;

        server api.service.internal:9000 resolve;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_pool;
        }
    }
}
```

This pattern is valuable because it preserves the **upstream group** abstraction while using `resolve` to update peers from a hostname.

### 5.1. Version and Licensing Requirements

In **NGINX Open Source starting with version 1.27.3**, the `resolve` parameter on `upstream server` became broadly supported; **prior to 1.27.3**, this feature belonged primarily to commercial NGINX Plus. Custom builds or distribution packages can still differ.

Before using it:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

If `nginx -t` reports `resolve` as an invalid parameter or `zone`/`resolver` unsupported in that context, check the version and documentation for the running binary. Do not rely blindly on a snippet found online.

### 5.2. Why Is `zone` Needed?

```nginx
upstream api_pool {
    zone api_pool 64k;
    server api.service.internal:9000 resolve;
}
```

`zone` places the upstream group's configuration and runtime state into shared memory accessible across workers. Dynamic peer address updates require the upstream group to have shared memory.

Do not treat `64k` as a mandatory universal size for every cluster. Peer count, feature set, and churn can require appropriate sizing; check `nginx -t` messages and version docs when designing for many backends.

### 5.3. Multiple A/AAAA Records

If DNS for `api.service.internal` returns:

```text
api.service.internal. 10 IN A 10.20.0.11
api.service.internal. 10 IN A 10.20.0.12
```

a dynamic upstream can maintain multiple peers from the resolved addresses as supported by the module. When DNS drops `10.20.0.11` and adds `10.20.0.13`, the peer set can be updated at runtime.

How **requests are distributed** among addresses still depends on the load-balancing algorithm, weights, error states, and other factors. **DNS returning two A records does not guarantee each IP receives exactly 50% of requests.**

If the infrastructure only supports IPv4 while DNS has AAAA records, consider whether `ipv6=off` should be set on the resolver; ideally, fix network IPv6 support per design rather than disabling IPv6 without reason.

### 5.4. DNS Changes Do Not Guarantee Instant IP Switchover for All Connections

Even with `resolve`:

- HTTP requests already forwarded to the old peer may still be running.
- Open upstream keepalive connections can persist until closed/expired or handled by peer-change management.
- DNS cache and refresh cycles do not equal instant connection draining.
- When a record switches to a new IP before the backend is ready, Nginx may pick the new peer and encounter errors.

Therefore, design an **overlap period** where old and new backends both serve long enough, especially with large uploads/downloads or long-lived connections.

## 6. Dynamic DNS via Variable `proxy_pass`

Another mechanism evaluates the hostname as a **variable inside the proxy URL**:

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            set $backend_target "api.service.internal:9000";

            proxy_set_header Host $host;
            proxy_pass http://$backend_target;
        }
    }
}
```

When `proxy_pass` contains variables and evaluates to a hostname that does not match a declared upstream group, Nginx can use `resolver` to look up the address at runtime, then cache it per config.

**Important differences:** This is not completely equivalent to `upstream ... server ... resolve`:

- `proxy_pass` with variables has different URI handling rules than static URLs.
- Upstream parameters such as `weight`, `max_fails`, `fail_timeout`, `backup`, and shared peer state do not behave identically just because a variable holds a hostname.
- If the backend is chosen from request data, there is a risk of proxying to unintended hosts.
- Resolver policy, timeouts, trusted addresses, and Host/URI forwarding must be explicitly designed.

### 6.1. Do Not Accidentally Alter the URI When Adding Variables

Compare:

```nginx
# A proxy URL with a fixed hostname and URI:
location /api/ {
    proxy_pass http://api.service.internal:9000/v1/;
}
```

with:

```nginx
# Dynamic hostname, no URI part specified in proxy_pass:
location /api/ {
    set $backend_target "api.service.internal:9000";
    proxy_pass http://$backend_target;
}
```

In the simple case, the first config replaces the `/api/` prefix with `/v1/`; the second normally forwards the request URI differently because `proxy_pass` uses a variable without a target URI.

If you write:

```nginx
proxy_pass http://$backend_target/v1/;
```

then `/v1/` can be passed verbatim according to variable `proxy_pass` rules, **not** automatic prefix replacement like static URLs.

**How to verify:** log request paths on the backend, test `/api/items`, `/api/items?id=42`, and rewritten requests. Never switch to variable `proxy_pass` for runtime DNS and assume request paths stay unchanged.

### 6.2. Do Not Let Clients Arbitrarily Choose the Target Hostname

Risky example:

```nginx
# DO NOT USE if $arg_target is user-supplied:
location /proxy/ {
    proxy_pass http://$arg_target;
}
```

Even with an Nginx DNS resolver, this design risks becoming **server-side request forgery (SSRF)**, an open proxy, or an unintended path into internal networks.

If choosing among multiple services, use only an **allowlist mapping with a trusted key source**, such as `map` from fixed routes to operator-managed hostnames. Never treat an arbitrary client header as a verified backend.

### 6.3. Example of Controlled Backend Target Mapping

```nginx
http {
    resolver 10.20.0.53 valid=10s ipv6=off;

    map $uri $backend_target {
        default                 "api.service.internal:9000";
        ~^/reports/             "reports.service.internal:9100";
    }

    server {
        listen 8080;

        location / {
            proxy_pass http://$backend_target;
        }
    }
}
```

This snippet shows using hostnames **defined in the configuration** rather than supplied directly by clients. Still, routes and URIs must be thoroughly tested; `map` in `http` does not create authentication or authorization on its own. With a small number of services, separate `location` and `upstream` blocks may be easier to maintain.

## 7. Case-by-Case Configuration Comparison

| What You Write | IP Updated on DNS Change? | Prerequisites | Primary Risk |
|---|---|---|---|
| `proxy_pass http://service:9000;` | Usually only on config reload | OS/name resolution at load time | Stale IP retained |
| `upstream pool { server service:9000; }` | Usually only on config reload | Hostname resolves at load time | Stale membership |
| `upstream pool { zone pool 64k; server service:9000 resolve; }` | Can auto-update | Nginx supports `resolve` and valid `resolver` | DNS/cache, endpoint readiness, update timing |
| `proxy_pass http://$backend_target;` | Can update via runtime resolver | Hostname variable, `resolver`, working DNS | URI differences, SSRF, different peer management |
| `proxy_pass http://10.20.0.11:9000;` | Unrelated to DNS | Static IP remains valid | IP becomes outdated |
| `proxy_pass http://stable-service-vip:9000;` | Depends on VIP resolution | VIP or Service IP stays stable | Service behind VIP may fail even if IP doesn't change |

## 8. DNS Update Time Differs from Complete Cutover Time

Suppose a DNS record has a 30-second TTL. At `T0`, an operator changes it from `10.20.0.11` to `10.20.0.12`.

A request at `T0+40s` **does not necessarily** hit the new IP because:

1. Nginx may be using previously loaded static resolution.
2. Intermediate DNS resolvers cache entries, with different TTL start times.
3. Nginx's runtime resolver has `valid` overriding TTL.
4. Upstream peer lists may update periodically or on state changes.
5. The request may be bound to an existing connection to the old peer.
6. The old backend might still be one IP among several A records.
7. Multiple Nginx instances/workers may update at different times.

**DNS propagation, Nginx adopting the new address, and all requests leaving the old address are three distinct milestones.**

### 8.1. IP Transition Plan with Overlap

A safe rollout path when a backend changes IP:

```mermaid
flowchart TD
    A["Prepare new backend and readiness"] --> B["Run old and new IPs in parallel"]
    B --> C["Switch DNS or membership"]
    C --> D["Wait for TTL/cache + observe upstream IP"]
    D --> E{"Any requests/connections\nstill hitting old IP?"}
    E -->|Yes| F["Continue overlap and monitor"]
    F --> E
    E -->|No| G["Drain and stop old backend"]
    G --> H["Verify errors, latency, and rollback readiness"]
```

If the application uses long-lived connections like WebSocket/SSE or large downloads, the overlap window can exceed the DNS cache duration. Separate **stop accepting new connections** from **close existing connections** in your draining plan.

### 8.2. When Does Reloading Make Sense?

If Nginx uses static resolution, a `reload` may be necessary after DNS changes:

```bash
nginx -t
nginx -s reload
```

However:

- `nginx -t` only validates config; it does not update serving processes.
- `nginx -s reload` must target the **right instance**; containerized Nginx, systemd, or custom prefixes may use different reload commands.
- On a successful reload, the master starts new workers with the new config/IPs and lets old workers finish gracefully.
- If DNS fails to resolve at reload time, loading the new config can fail; old config/workers can continue serving while you fix the issue.
- Do not decommission the old IP immediately just because the reload command ran.

Follow your environment's change procedures, especially with TLS/HTTPS configs, multiple virtual hosts, streaming, or long-lived upstreams.

## 9. Why `dig` and `nginx -t` Are Not Enough to Prove the New IP Is Used

Here is a realistic situation:

```bash
dig api.service.internal A
```

shows `10.20.0.12`. Meanwhile:

```bash
nginx -t
```

returns success.

Together, these two **do not prove** that the running Nginx process serving requests has updated its upstream to `10.20.0.12`.

- `dig` shows what DNS returned to that tool's query at that instant.
- `nginx -t` reads and validates the config in a test process; it does not directly change peer state in running workers.
- `nginx -T` shows the config and included files, not a live dump of runtime IPs used by active connections.

**Stronger real-world evidence** is observing `$upstream_addr` on requests passing through the actual serving Nginx instance.

### 9.1. Log Format for Tracking Upstream IPs

Declare in `http`:

```nginx
log_format dns_trace
    '$remote_addr "$request" '
    'status=$status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';
```

Apply in the appropriate `server` or `location`:

```nginx
access_log /var/log/nginx/upstream-dns.log dns_trace;
```

When a request is proxied to `10.20.0.11:9000`, the log may record:

```text
upstream="10.20.0.11:9000" upstream_status="200"
```

After a successful cutover, a new request may record:

```text
upstream="10.20.0.12:9000" upstream_status="200"
```

These lines are illustrative. If retries occur, `$upstream_addr` and `$upstream_status` can contain **multiple values**. If a response comes from Nginx cache or a `return` directive in a location without hitting an upstream, upstream variables can be empty or differ from expectations.

### 9.2. Tool Comparison Table

| Tool | Question It Answers | What Must Not Be Concluded |
|---|---|---|
| `dig @DNS service A` | Which IP does that specific DNS server currently return? | That Nginx is connecting to that IP |
| `getent ahostsv4 service` | What does the OS host resolver currently see? | That Nginx's runtime `resolver` gets the same result |
| `nginx -t` | Can the config pass validation? | That running workers have switched IPs |
| `nginx -T` | What are the effective directives/includes? | Which IPs runtime upstream peers currently hold |
| `curl -i URL via Nginx` | What status/body did the client request receive? | Which specific peer handled it unless the backend leaves a trace |
| `$upstream_addr` | Which upstream addresses were actually tried for the request | DNS cache TTL or full readiness policy |
| Nginx error log | Name resolution, connect, timeout, peer errors | That a single error line represents the whole cluster state |
| Connection/socket metrics | Are connections still open to the old IP? | That every connection corresponds to a new request |

## 10. Lab A: Simulating a Static Hostname Changing Address Without Reloading Nginx

This lab should be run in a **test VM/container/network** where you control the hostname and two separate backends. Never edit `/etc/hosts` or DNS in production.

### 10.1. Topology

```text
Nginx front:  127.0.0.1:18080
Backend name: api.dns-lab.test
Backend A:    10.20.0.11:9000  → response "backend=A"
Backend B:    10.20.0.12:9000  → response "backend=B"
```

The IPs in this diagram are examples, **not pre-created addresses on your machine**. You can replace them with two containers/VMs launched in your lab network. Ensure firewall, routing, ports, and backend lifetimes are configured properly.

### 10.2. Static Nginx Configuration

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    log_format dns_lab
        '"$request" status=$status upstream="$upstream_addr"';

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            proxy_set_header Host api.dns-lab.test;
            proxy_pass http://api.dns-lab.test:9000;
        }
    }
}
```

At config load time, `api.dns-lab.test` must be resolved by the OS on Nginx's host to backend A. You can use a lab DNS or a hostname mapping inside an **isolated container/VM**. Do not modify real user-facing DNS systems for an exercise.

### 10.3. Verification Steps

**Step 1:** Prepare the hostname in the OS resolver pointing to A and make sure A responds.

```bash
getent ahostsv4 api.dns-lab.test
curl -i http://10.20.0.11:9000/
```

**Step 2:** Run `nginx -t`, start the right lab instance, and send a request through the front listener:

```bash
curl -i http://127.0.0.1:18080/
```

Expect backend A to reply; `$upstream_addr` in the log shows A's IP.

**Step 3:** In the lab DNS/mapping, switch the hostname to B. Verify the OS lookup now returns B's IP:

```bash
getent ahostsv4 api.dns-lab.test
curl -i http://10.20.0.12:9000/
```

**Step 4:** **Without reloading Nginx**, keep sending requests through the front listener:

```bash
curl -i http://127.0.0.1:18080/
```

Key observation: the static config can **keep routing to A**, even though OS lookup now returns B.

**Step 5:** Validate and reload the right lab instance, then send a new request:

```bash
nginx -t
nginx -s reload
curl -i http://127.0.0.1:18080/
```

In environments with multiple Nginx instances, validation/reload commands must specify `-c`/`-p` or use the service manager. Reload only after confirming the lab config and PID path; never target a production process by mistake.

After reloading, new workers will normally choose IP B if the new lookup succeeds. If it still hits A, check the resolver source, external DNS caches, PID/config, and logs instead of reloading repeatedly.

### 10.4. "Stop the Old Backend" Test

After verifying and **strictly inside the lab**, you can stop backend A before reloading, then send a request through the front listener. While static Nginx still holds A, the request can receive 502/504 or a connection error. Start A again or reload so Nginx picks up B from the updated DNS.

Which status code the client sees depends on the upstream error and `proxy_next_upstream` settings; do not assume an old IP always yields 502 in every scenario.

### 10.5. What Does This Lab Prove?

- Static Nginx resolution can retain the old IP after DNS/mappings change.
- TTL or `getent` returning the new IP **does not automatically update** running serving processes.
- A reload can make Nginx pick up the new IP list, provided lookups and config are valid.

It **does not** demonstrate runtime `resolver` behavior, because this scenario intentionally uses no dynamic resolution.

## 11. Lab B: Observing Runtime DNS with `resolve` or Variables

To evaluate IP updates **without reloading Nginx**, you need a test DNS server whose A record for `api.dns-lab.test` can be changed and that Nginx queries at runtime.

### 11.1. Preparation Requirements

You need:

- A lab DNS resolver, e.g., `10.20.0.53`, actually serving the `dns-lab.test` zone.
- Backend A `10.20.0.11:9000` returning text `A`.
- Backend B `10.20.0.12:9000` returning text `B`.
- Permission to change the A record in the lab DNS zone.
- An Nginx version supporting `server ... resolve`, or a variable `proxy_pass` config if that feature is unavailable.
- An access log recording the actual upstream address.

Without a lab DNS, **you cannot claim to have tested dynamic resolution merely by editing `/etc/hosts`**. Nginx's runtime resolver queries a dedicated DNS server and does not use hosts mappings like the OS does.

### 11.2. Option 1: Dynamic Upstream Group

```nginx
http {
    resolver 10.20.0.53 valid=5s ipv6=off;
    resolver_timeout 2s;

    upstream dns_lab_pool {
        zone dns_lab_pool 64k;
        server api.dns-lab.test:9000 resolve;
    }

    log_format dns_lab
        '"$request" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" status=$status';

    server {
        listen 127.0.0.1:18080;
        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            proxy_pass http://dns_lab_pool;
        }
    }
}
```

This is an **HTTP configuration block**; combine it with `main` and `events` sections when running an isolated instance.

Version requirements apply as noted in section 5. Run `nginx -t` first; if `resolve` is unsupported, switch to another option or upgrade safely—never remove `zone` and assume the mechanism still works.

### 11.3. Option 2: Dynamic URL with Variables

```nginx
http {
    resolver 10.20.0.53 valid=5s ipv6=off;
    resolver_timeout 2s;

    log_format dns_lab
        '"$request" upstream="$upstream_addr" '
        'upstream_status="$upstream_status" status=$status';

    server {
        listen 127.0.0.1:18080;
        access_log /var/log/nginx/dns-lab.log dns_lab;

        location / {
            set $backend_target "api.dns-lab.test:9000";
            proxy_pass http://$backend_target;
        }
    }
}
```

Unlike the first config, this option omits `upstream dns_lab_pool` and lets the variable proxy URL use the runtime resolver. Thoroughly test URIs and backend policies.

### 11.4. Time-Based Test Scenario

| Milestone | Authoritative DNS in Lab | Action | Expected Result |
|---|---|---|---|
| T0 | `api.dns-lab.test → A` | Load Nginx config, call front | Request goes to A |
| T1 | `A` | Repeat several requests | Log shows only A if no other peers exist |
| T2 | Switch to `B` | Verify DNS returns B | DNS changed; Nginx may not switch immediately |
| T3 | `B` | Keep calling front **without reloading** | After an appropriate cache window, new requests can hit B |
| T4 | `B` | Inspect `$upstream_addr` | Confirms actual target IP |
| T5 | Switch back to `A` (if needed) | Observe recovery and rollback | New requests can return to A via runtime mechanism |

Milestones are not tied to an exact wall-clock second. If Nginx still hits A past the expected window, check actual DNS queries, `valid`, active config, and name source rather than assuming dynamic DNS "never works."

### 11.5. Observation Commands

```bash
# Query the lab DNS directly:
dig @10.20.0.53 api.dns-lab.test A

# Request via front proxy:
curl -i http://127.0.0.1:18080/

# Inspect Nginx logs:
tail -n 30 /var/log/nginx/dns-lab.log
```

Log paths must match your runtime environment. If Nginx runs in a container, log paths and inspection commands may differ.

To verify the new backend is **actually ready**, make a direct request to backend B at the test address instead of checking only the DNS A record:

```bash
curl -i http://10.20.0.12:9000/
```

If DNS resolves to B while B is not listening on the port, Nginx resolving properly will still produce an upstream error.

### 11.6. Testing Stale DNS and Query Failures

In the lab, you can temporarily stop the DNS server **in an authorized way** and observe:

- Does the runtime resolver report timeouts or resolution errors?
- Are cached addresses kept in use for a period?
- When DNS recovers, are new requests re-resolved?
- What do the access and error logs record when resolution fails?

Never run DNS outage tests on production. Cached IP retention, upstream state on DNS error, and retry timing are **version/runtime-implementation details**; do not generalize that Nginx always keeps old IPs or always drops them immediately.

## 12. DNS Returning Multiple IPs: Updating Membership Does Not Equal Even Load Balancing

A DNS name can return multiple A records:

```text
api.service.internal A 10.20.0.11
api.service.internal A 10.20.0.12
api.service.internal A 10.20.0.13
```

When combined with an upstream, Nginx can treat resolved addresses as multiple connection candidates per the configured mechanism.

However, distinguish between:

- **DNS answer set:** list of addresses returned by DNS.
- **Upstream peer set:** addresses Nginx actively manages at a given moment.
- **Peer selected for a request:** outcome of load-balancing algorithm and failure state.
- **Connected TCP address:** destination of an active socket.

If DNS changes from A/B/C to B/C/D, a dynamic upstream can add D and remove A from its peer set upon refresh. Still, there is no guarantee traffic across B/C/D will split exactly 1/3 each; weights, availability, request counts, and session affinity all affect distribution.

### 12.1. DNS Round Robin and Nginx Load Balancing Are Two Separate Layers

A DNS server can rotate the order of A records across queries. Nginx then selects peers using its own algorithm once the address set is resolved.

When analyzing load, do not use the ordering from a single `dig` run to claim Nginx picks the first IP for every request.

### 12.2. Old IP Not Removed from All Records Yet

During a service swap, DNS might temporarily return **both old A and new B**. In that case, Nginx connecting to A is not necessarily "stale DNS"; A is still a valid address in the answer.

To draw the right conclusion, check all A/AAAA records, CNAME chains, TTL, split-horizon views, and the exact resolver in use.

## 13. DNS Failures: NXDOMAIN, SERVFAIL, Timeouts, and Unreachable IPs

An unresolvable service name impacts Nginx differently depending on configuration.

| Situation | With Static Resolution | With Runtime Resolution |
|---|---|---|
| Hostname missing at config load | Nginx may fail to load new config | Requests or peer state may fail per resolver |
| DNS timeout on reload | Reload/config validation can fail | Runtime queries can fail; valid cache doesn't drop instantly |
| DNS returns new IP, but port is closed | Nginx may keep using old IP until reload | Nginx can reach new IP and get connection refused |
| DNS returns multiple IPs, one is bad | Nginx picks from loaded peer set | Peer set updates from DNS, but failed peer still needs failover |
| NXDOMAIN after record edit | Can break the next config load | Can cause runtime resolution failures |
| AAAA returns an unroutable address | Can trigger IPv6 connection failures | Check IPv6 policy, resolver, and routing |

### 13.1. Messages to Recognize

Example at config load time:

```text
host not found in upstream "api.service.internal"
```

Example when using runtime resolver without a valid DNS source configured:

```text
no resolver defined to resolve api.service.internal
```

Example when an IP was obtained, but the backend refuses the connection:

```text
connect() failed (111: Connection refused) while connecting to upstream
```

These three errors have very different causes:

1. **Name failed to resolve** during config load.
2. **No runtime resolver** when Nginx needs dynamic resolution.
3. **Address was selected**, yet the TCP connection to the backend was refused.

Do not try to "fix" type 3 by lowering DNS TTL before checking whether the service is running and listening on the right port.

### 13.2. Distinguishing `502` and `504`

When Nginx cannot connect to an upstream because of connection refused or an improperly closed connection, the client may receive 502. When waiting too long to connect or read a response, the client may receive 504 depending on timeout type and configuration.

Inspect **the error log and `$upstream_addr`** to see which IP Nginx attempted. Looking only at the final status code cannot distinguish stale DNS, network errors, backend crashes, TLS handshakes, or response read timeouts.

### 13.3. `proxy_next_upstream` Does Not Trigger DNS Re-Resolution

Example:

```nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;
}
```

Retry directives allow Nginx to try another peer **within the currently known upstream set**, when conditions permit. It is **not** a mechanism that forces DNS to fetch a fresh address after a failed connection.

If the peer set only holds old IP `10.20.0.11`, retrying will not invent new IP `10.20.0.12` from DNS. You need runtime resolution or reload/membership updates.

## 14. Long-Lived Connections and Drain Time from the Old IP

### 14.1. HTTP Keepalive

Nginx can keep HTTP upstream connections open for reuse per configuration. After DNS changes, an open socket to IP A can still exist. Depending on how peers update and keepalive is managed, shifting fully to B may not complete instantly.

Before shutting down the old host, monitor active sockets and requests still reaching IP A, and apply appropriate draining and timeouts.

### 14.2. WebSocket

WebSocket starts with an HTTP Upgrade and becomes a long-lived bidirectional connection. DNS changing IPs only affects **backend selection for new connections**. It does not automatically move frames of an existing WebSocket connection from A to B.

If A stops abruptly, clients lose the connection and must reconnect; the application must handle state and resubscription.

### 14.3. SSE and Large File Downloads

An SSE response or large file download can last many minutes. Once Nginx begins streaming data from upstream A, changing DNS to B does not migrate an in-progress transfer mid-stream to B.

For such workloads, the parallel run window must account for the **longest real response duration**, timeouts, and connection-closing policies.

### 14.4. gRPC

Nginx uses `grpc_pass` and corresponding gRPC/HTTP2 directives. Do not assume all variable `proxy_pass` and HTTP `server ... resolve` behaviors apply unchanged to every gRPC route without checking module/version support and real upstream routing.

Especially with gRPC streaming, an active stream can stay on the old connection/backend until the stream finishes.

## 15. Docker and Kubernetes: Stable Names with Changing Addresses

### 15.1. Docker Compose and Embedded DNS

In Docker Compose networks, service hostnames are resolved by Docker's embedded DNS (typically at a specific resolver address inside the container). When a backend container is recreated, its IP can change.

An Nginx container using static hostname resolution can keep the old IP after a backend container changes. Dynamic DNS requires configuring `resolver` matching the **actual container network**.

Do not blindly copy `resolver 127.0.0.11;` to bare-metal hosts or Kubernetes just because it is familiar from Docker. That DNS address is meaningful inside the Docker environment, not as a universal public resolver.

### 15.2. Kubernetes Service vs. Headless Service

Two patterns worth distinguishing:

**ClusterIP Service:**

```text
Nginx → my-api.default.svc.cluster.local (stable ClusterIP)
                                   → Pod A/B/C via Service routing
```

Pod IPs change while Nginx can keep connecting to the **stable ClusterIP**, and Kubernetes manages membership at the Service layer.

**Headless Service:**

```text
Nginx → my-api-headless.default.svc.cluster.local
      → multiple Pod IPs in DNS answer
```

If Nginx calls the Pod IP list returned by DNS directly, runtime DNS refresh is needed when pods are created or deleted.

Do not assume every name ending in `.svc.cluster.local` requires Nginx `resolve`; verify **which record type is actually returned**, network topology, and how the Service is defined.

### 15.3. Ingress/Controllers Can Manage Membership Outside DNS

Some Kubernetes ingress controllers watch API endpoints directly and update config/upstreams through their own mechanisms. Moving pods in those setups does not necessarily rely on Nginx querying backend DNS itself.

When troubleshooting, determine whether:

- Nginx proxies to a ClusterIP?
- Nginx queries headless Service DNS?
- A controller directly updates endpoint lists?
- Another load balancer sits between Nginx and pods?

Only once you understand the real path can you pick the right solution. Avoid enabling overlapping update mechanisms simultaneously without verification.

## 16. DNS, Upstream TLS, and the `Host` Header

Nginx can connect to an upstream over HTTPS:

```nginx
location /api/ {
    proxy_pass https://api.service.internal:9443;
    proxy_ssl_server_name on;
    proxy_ssl_name api.service.internal;
    proxy_ssl_verify on;
}
```

This illustrates upstream TLS directives; to verify certificates properly in reality, configure a trust store and appropriate TLS settings, such as `proxy_ssl_trusted_certificate` where required. Do not treat this snippet as a complete production config.

When DNS changes from A to B:

- The connection IP can change.
- The **logical hostname** of the upstream and the name used for SNI/certificate verification can stay the same.
- The new backend must present a valid certificate for the chosen hostname or sit behind a proper TLS endpoint.
- If the new backend only listens on HTTP while Nginx uses HTTPS, TLS errors occur even though DNS resolved properly.
- `proxy_set_header Host` and `proxy_ssl_name` have distinct roles: HTTP `Host` header vs. TLS/SNI verification name.

Never rewrite TLS verification names to arbitrary IPs just because DNS changed addresses. An IP change does not change service identity.

## 17. Diagnostics Question by Question

### 17.1. "DNS Changed, Yet Nginx Still Hits the Old IP"

Investigation order:

1. Check `proxy_pass`/`upstream server` config: static hostname, `resolve`, or variable?
2. Confirm the right Nginx binary and instance receiving traffic.
3. Read `nginx -T` to check includes and `resolver` scope, without treating it as a runtime IP dump.
4. Inspect `$upstream_addr` for new requests.
5. Query the exact DNS server Nginx uses and compare A/AAAA/CNAME.
6. If static, consider reloading the right instance after verifying DNS/config.
7. If dynamic, check `zone`, `resolver`, `valid`, and version capability.
8. Check whether old requests/connections remain pinned to IP A.
9. Check whether backend B is ready and listening on the right port.
10. Maintain overlap/rollback until old traffic safely drops off.

### 17.2. "502 Errors Appeared After Deploy"

First question: which IP is Nginx trying to reach?

- If still hitting **stopped A**: check stale static resolution, dynamic cache, and draining.
- If hitting **new B**: check port listener, firewall, TLS, readiness, and backend logs.
- If no valid upstream address: check DNS errors, resolver, or unresolvable name.
- If multiple peers retried: check `$upstream_status`, attempts, and node health.

A config with proper DNS refresh can still return 502 if B is not running yet. Conversely, a healthy app on B does not let static Nginx discover B's IP on its own.

### 17.3. "`nginx -t` Succeeded, Yet Traffic Did Not Change"

`nginx -t` **does not reload**. Without applying the configuration, serving processes keep their old state. Verify the right process/launch method and reload the right instance.

### 17.4. "DNS Tests Return Different IPs Between Host and Container"

Run DNS queries inside the **network namespace/container where Nginx actually runs** and query its corresponding resolver. Internal DNS, search suffixes, and split-horizon can make host queries differ from container queries.

### 17.5. "Only Some Requests Hit the Old IP"

Possible reasons:

- Multiple A records still include the old IP.
- Multiple Nginx instances have not synchronized config/reloads.
- DNS caches expire at different times.
- Old workers are draining requests.
- Upstream keepalive or long-lived connections.
- Another `location`/upstream path still uses an old hostname or IP.
- Retry/failover picks an old peer or an intermediate service forwards to A.

Do not blame one cause from a single log line; correlate topology and timestamps.

## 18. Pre-Production IP Transition Test Matrix

A test plan should clearly document expected behavior:

| Test Case | Input | Expected Outcome to Verify |
|---|---|---|
| Stable DNS A record | Single A | Requests go to A |
| DNS switches A → B, static no reload | Static config | Can continue hitting A; verify in logs |
| DNS switches A → B, static reloaded | Reload right instance | New workers/requests begin hitting B |
| DNS switches A → B, dynamic `resolve` | `resolve` + `zone` + `resolver` | After appropriate window, new requests hit B |
| DNS switches A → B, variable `proxy_pass` | `resolver` + hostname variable | After appropriate window, new requests hit B with right URI |
| DNS returns both A and B | Two A records | Observe distribution and peer list |
| B in DNS, port not listening | B:port closed | Connection/upstream errors occur |
| DNS NXDOMAIN | Name deleted in lab | Resolution error logged, behavior per mode |
| Slow/timed-out DNS | Throttled resolver in lab | Distinguish DNS time from upstream timeout |
| IPv6 AAAA unroutable | DNS returns unreachable AAAA | Check IPv6, resolver, and connectivity |
| Open WebSocket | A serving long connection | Does not auto-migrate mid-connection to B |
| Multiple Nginx instances | Partial reload | Identify instance still hitting A |
| Backend B bad TLS | HTTPS upstream to B | DNS succeeds, handshake/cert fails |
| Rollback B → A | DNS/membership rollback | New requests return to A after appropriate window |

### 18.1. Measuring Response Status Alone Is Insufficient

Suppose both A and B return `200 OK`. Running only:

```bash
curl -I https://app.example.test/api/health
```

does not prove requests moved to B. You need an authorized lab backend marker or `$upstream_addr` logging on the front Nginx.

In production, prefer logs/metrics and internal backend IDs rather than leaking sensitive infrastructure info to clients.

### 18.2. Comparing Before and After with Real Timestamps

In a test environment, send requests at regular intervals, recording `$upstream_addr` alongside timestamps. After changing DNS, measure the time from when DNS starts returning B until the first new request hits B, and until traffic to A drops to zero.

**These are two separate metrics.** With static resolution, the first hit to B depends on reload time; with dynamic resolution, on cache/refresh; with long-lived connections, full drain from A can take even longer.

## 19. Security and Operational Risks of Dynamic DNS

Dynamic resolution adds flexibility while changing the trust model.

### 19.1. The DNS Server Must Be Trusted

When `resolver` returns an IP for a backend hostname, Nginx may connect to that IP. If the DNS server is misconfigured or compromised, backends can be redirected to unintended addresses.

Point `resolver` to a managed DNS server inside a trusted network, control record modifications, and monitor answers. For sensitive services, upstream TLS verification or mTLS reduces the risk of connecting to the wrong target.

### 19.2. Do Not Use Request-Supplied Hostnames as Arbitrary Upstreams

Even if backends are internal HTTP services, a variable `proxy_pass` populated from unverified query/header values can turn Nginx into an unintended internal proxy. Use static/allowlist mappings and network controls.

### 19.3. DNS/IP Logs and Personal Data

`$upstream_addr` is infrastructure metadata; `$remote_addr` and request URLs can contain personal data or tokens. When diagnosing, log only needed variables, restrict access and retention, and avoid sharing raw sensitive logs.

### 19.4. Controlling Update Frequency

Ultra-short TTL/`valid` increases DNS query load without accelerating cutover if long-lived connections persist. Overly long TTL slows transitions. Choose values based on rollout needs, DNS capacity, and overlap duration—not guesswork.

## 20. Exercises and Answers

### Exercise 1. TTL Expired, Yet Still Connecting to Old IP

```nginx
location / {
    proxy_pass http://api.service.internal:9000;
}
```

DNS switches from A to B with a 5-second TTL. After 30 seconds without reloading, requests still go to A. Is this abnormal?

**Answer:** Not necessarily. With a static hostname, Nginx normally keeps the address resolved at config load; TTL does not force re-querying. Verify with `$upstream_addr` and consider reloading or using a dynamic DNS mechanism.

### Exercise 2. Is Adding `resolver` Enough?

```nginx
http {
    resolver 10.20.0.53 valid=5s;

    server {
        listen 8080;
        location / {
            proxy_pass http://api.service.internal:9000;
        }
    }
}
```

**Question:** Will Nginx definitely update the IP after 5 seconds?

**Answer:** No. `resolver` alone does not turn every static hostname into a runtime DNS lookup. Use `server ... resolve` or a properly configured variable `proxy_pass`.

### Exercise 3. Difference Between Two Upstream Forms

Compare:

```nginx
upstream a {
    server api.service.internal:9000;
}

upstream b {
    zone b 64k;
    server api.service.internal:9000 resolve;
}
```

Assume `http` has a valid resolver and the binary supports `resolve`.

**Answer:** Group `a` normally keeps the IP list from config load, whereas `b` can dynamically update the hostname's IPs at runtime from DNS. `zone` is required for dynamic upstream groups. Both groups remain affected by backend health and existing connections.

### Exercise 4. Is the New IP Ready?

DNS returns `10.20.0.12`, and Nginx logs `upstream="10.20.0.12:9000"`, yet the client receives 502. Must DNS be wrong?

**Answer:** No. DNS provided the target IP and Nginx tried it. Check listener, firewall, backend readiness, protocol, TLS, and the error log.

### Exercise 5. Why Didn't `nginx -t` Fix It?

After a DNS change, `nginx -t` succeeds yet requests keep hitting the old IP.

**Answer:** `-t` validates config; it does not reload running Nginx. With static resolution, apply the config via an appropriate reload process and monitor workers/connections.

### Exercise 6. Variables in `proxy_pass`

```nginx
set $backend_target "api.service.internal:9000";
proxy_pass http://$backend_target;
```

**Question:** What else must be checked after changing from a static URL to a variable?

**Answer:** A valid runtime resolver, request URI/query received by the backend, TLS/Host if applicable, and ensuring the hostname never comes from arbitrary client data. Variables can alter URI semantics and upstream selection.

### Exercise 7. DNS Change for WebSocket

A client holds an open WebSocket connection to backend A. DNS updates to B. Does that connection automatically move to B?

**Answer:** No. Existing connections remain bound to their selected endpoint unless closed and re-established. Applications must handle reconnects and state recovery.

### Exercise 8. Multiple A Records

DNS returns `10.20.0.11` and `10.20.0.12`. Will half of the requests definitely go to each IP?

**Answer:** No. DNS answers do not directly dictate request ratios. Nginx uses its upstream algorithm, weights, peer status, and live load.

### Exercise 9. Confusing Kubernetes Service and Pod

Nginx proxies to a ClusterIP Service hostname. Pod A is replaced by Pod B, while ClusterIP does not change. Must Nginx re-resolve to use Pod B?

**Answer:** Not necessarily. Kubernetes Service routing can select the new pod behind the stable ClusterIP. Verify whether Nginx targets a Service IP or headless/pod IPs directly before concluding.

### Exercise 10. Reload When New DNS Fails

DNS changes to a name that cannot resolve in Nginx's network. What can happen during reload?

**Answer:** If the config relies on static name resolution at load time, reload/config validation can fail. Keep a rollback plan, fix DNS, and ensure the old instance keeps serving instead of stopping the old backend prematurely.

### Exercise 11. Why Is Overlap Needed?

Backend A serves 30-minute SSE streams; DNS switched all A records to B a few seconds ago. Can A be stopped right away?

**Answer:** Not if active streams/connections still point to A. New DNS affects new connection selection, not open streams. Drain and wait for safe termination conditions.

### Exercise 12. Why Doesn't `proxy_next_upstream` Fix Stale DNS?

Static Nginx only loaded IP A. A stops and DNS now has IP B. Does enabling retries make Nginx discover B?

**Answer:** No. Retries choose among peers Nginx already knows; they do not refresh DNS to discover B. You need address/membership updates.

### Exercise 13. Which DNS Test to Trust?

`getent` on the host returns A; `dig @10.20.0.53` inside the container returns B. Which should you trust?

**Answer:** Verify which resolution mechanism Nginx uses and measure from the process's actual environment. Static resolution may go through the OS resolver at config load; runtime resolution uses the declared `resolver`. Two commands hitting different sources cannot be treated as "Nginx's truth" without verifying.

### Exercise 14. Risk of Using Input as Backend Target

```nginx
proxy_pass http://$http_x_backend;
```

**Question:** Why is this unsafe if clients can send `X-Backend`?

**Answer:** Clients can specify arbitrary hostnames or IPs outside allowed services, causing SSRF, open proxying, or bypassing network controls. Use a mapping/allowlist and topology controls instead of an untrusted variable.

## 21. Checklist Before Switching Upstream IPs

- [ ] Verified whether the **hostname resolves statically or dynamically** in the effective configuration.
- [ ] Checked Nginx version and support for `server ... resolve`/`zone` if used.
- [ ] Confirmed a trusted DNS server is genuinely reachable from the Nginx process/container.
- [ ] Verified all A/AAAA/CNAME records and the impact of TTL/`valid`.
- [ ] Distinguished OS DNS from Nginx's `resolver`.
- [ ] If using variable `proxy_pass`, checked path/query/TLS/Host and SSRF risks.
- [ ] Prepared the new backend and verified readiness before changing records.
- [ ] Ensured the old backend stays up during a sufficiently long overlap window.
- [ ] Distinguished when **new requests start using the new IP** from when **old connections finish**.
- [ ] Monitored `$upstream_addr`, `$upstream_status`, latency, 502/504 errors, and error logs.
- [ ] Tested DNS timeout/NXDOMAIN, closed backend ports, and TLS failures.
- [ ] Confirmed all Nginx instances follow consistent policies.
- [ ] Planned draining and reconnects for WebSocket/SSE/gRPC streaming.
- [ ] Checked whether kube Service/VIP/other proxies change membership underneath.
- [ ] Ran `nginx -t` and applied changes to the right instances when reloading.
- [ ] Prepared a rollback and incident procedure if new DNS returns wrong IPs or the new backend fails.

## 22. Conclusion

**Changing a DNS record does not automatically make a running Nginx switch upstream IPs.** With static hostname configs in `proxy_pass` or `upstream server`, Nginx typically keeps the addresses resolved at config load time until a reload. A short TTL does not force active workers to re-query.

To update addresses at runtime, use `server ... resolve` with `zone` and `resolver` on supported versions, or variable `proxy_pass` with a suitable runtime resolver. Both impose constraints around DNS caching, backend readiness, URIs, long-lived connections, and security.

**The decisive measurement is the actual upstream address attempted**, such as `$upstream_addr` alongside error rates and latency—not merely `dig` returning the new IP or `nginx -t` passing. A safe cutover requires a ready new backend, sufficient overlap, live traffic observation, and rollback capability.

## References

- [NGINX — ngx_http_upstream_module: server and resolve](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [NGINX — ngx_http_upstream_module: zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone)
- [NGINX — ngx_http_core_module: resolver and resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver)
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [NGINX — Dynamic Configuration of Upstreams](https://docs.nginx.com/nginx/admin-guide/load-balancer/dynamic-configuration-api/)
