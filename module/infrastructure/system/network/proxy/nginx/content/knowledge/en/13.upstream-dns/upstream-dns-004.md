# Configuring `resolver`, `resolver_timeout`, and Resolution Cache Lifetime in Nginx

An Nginx reverse proxy forwards requests to the name `api.service.test`. When the backend container is replaced, DNS switches that name from `10.10.1.21` to `10.10.1.34`. You check DNS and see the new address, yet Nginx keeps calling the old IP; after a reload, everything works again. On another service, Nginx resolves DNS constantly and generates so many queries that internal DNS becomes overloaded. Both seemingly opposite problems stem from misunderstanding **when Nginx resolves a name, which resolver it uses, and how long it caches the result**.

In Nginx, simply writing `resolver ... valid=10s;` does not mean every hostname in `proxy_pass` or `upstream` will update every 10 seconds. You must distinguish **resolution at configuration load**, **resolution during request processing**, and **tracking IP changes for an upstream server**. Only mechanisms that actually invoke the DNS resolver at runtime refresh according to TTL/`valid`.

This lesson belongs to the **Upstream DNS** chapter in the `NETWORK_PROXY_NGINX` module. The module focuses on hands-on Nginx usage as a web server and reverse proxy via virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, and advanced topics including caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting. The focus of this lesson is **`resolver`, `resolver_timeout`, and resolution cache lifetime**, with examples applicable to containers, Kubernetes, dynamic-IP backends, and multi-node proxies.

After this lesson, you will be able to:

- Distinguish OS DNS lookup at config load from Nginx's asynchronous runtime DNS resolver.
- Configure `resolver` in the right context, select trusted DNS servers, choose IPv4/IPv6, and decide on `valid`.
- Understand that `resolver_timeout` bounds DNS waiting, not connecting, sending, or reading HTTP from upstreams.
- Configure dynamic IP updates via `server ... resolve` in `upstream` on supported versions, or variable `proxy_pass` where appropriate.
- Predict the availability impact of DNS TTL, caching, A/AAAA record changes, NXDOMAIN, and DNS server failures.
- Distinguish cases where Nginx still uses an old IP from cases where the backend itself returns an error after successful DNS resolution.
- Set up reproducible tests for DNS address changes and observe outcomes via logs, `dig`, `curl`, and effective config.

## 1. DNS Is a Separate Step Before Connecting to an Upstream

Suppose a client calls `https://app.example.test/catalog`. An edge or front Nginx picks the virtual host and routes to upstream `catalog.service.test:8080`. Nginx needs to know the **IP address** of this name before opening a TCP connection to the backend.

```mermaid
flowchart LR
    C["Client"] --> N["Nginx<br/>reverse proxy"]
    N -->|"Query address of catalog.service.test<br/>when runtime mechanism needs it"| D["DNS resolver"]
    D -->|"A/AAAA + TTL"| N
    N -->|"TCP/TLS to IP address"| B["Backend service"]
```

Three components have distinct roles:

| Component | What Does It Decide? | Example |
| --- | --- | --- |
| DNS | Which IPs `catalog.service.test` currently points to | `10.10.1.21`, `10.10.1.34` |
| Nginx resolver/cache | When to query DNS, how long to keep the answer | `resolver 10.96.0.10 valid=10s;` |
| HTTP upstream/proxy | Select backend, connect, send request, receive response | `proxy_pass`, `upstream`, `proxy_connect_timeout` |

DNS **does not** check whether the backend returns HTTP 200. An IP remains in DNS even if the app at that IP is not listening on port 8080, returns 503, or has a TLS certificate error. Conversely, a completely healthy backend cannot be called if Nginx fails to resolve the hostname.

Clarify three questions:

1. **When is the name resolved?** At config load/reload or at runtime?
2. **Where is the result stored and for how long?** OS/Nginx resolver cache or intermediate DNS caches?
3. **Is updating the peer list allowed?** A short TTL alone does not mean an upstream group automatically updates its IPs.

## 2. Three Ways Hostnames Are Used in an HTTP Reverse Proxy

### 2.1. Static Name: Resolved at Configuration Load

A familiar example:

```nginx
server {
    listen 8080;

    location /api/ {
        proxy_pass http://api.service.test:9000;
    }
}
```

With a literal hostname in `proxy_pass`, Nginx normally resolves the name when loading configuration. The result can be used by running workers until the configuration is reloaded; a subsequent DNS change **does not automatically cause this form to re-lookup per `valid`**.

Similarly:

```nginx
upstream api_pool {
    server api.service.test:9000;
}

server {
    listen 8080;
    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

If `server api.service.test:9000;` **lacks `resolve`**, its address is typically determined when config is loaded. Adding `resolver 10.0.0.53 valid=5s;` in `http` does not turn a static upstream config into dynamic DNS.

**Operational impact:** if the hostname fails to resolve at startup/reload, a static config can error and fail to load. If DNS changes after Nginx loads, the old address can remain in use until a reload.

### 2.2. Variable in `proxy_pass`: Resolved at Runtime

A hostname can come from a **variable set statically or from a controlled source**:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    resolver 127.0.0.11 valid=10s ipv6=off;
    resolver_timeout 3s;

    set $backend_host api.service.test;

    location /api/ {
        proxy_pass http://$backend_host:9000;
        proxy_set_header Host $backend_host;
    }
}
```

When `proxy_pass` includes a variable and the hostname does not match a declared upstream group, Nginx uses the configured resolver at runtime. `valid=10s` controls how long the DNS answer stays in Nginx's resolver cache; once the cache expires, the next request can trigger a fresh lookup.

**Do not blindly use `127.0.0.11` on every host.** That is the embedded DNS address commonly found inside containers on a **Docker user-defined network**, not the default DNS on Linux, Windows, Kubernetes, or every Docker mode. Confirm a DNS server actually reachable from Nginx's own network namespace.

Differences when using variables in `proxy_pass`:

- URI substitution rules with `location` differ from literal `proxy_pass`; test real paths and queries.
- `proxy_redirect default;` is unsupported when `proxy_pass` contains variables.
- Without an upstream group, you do not automatically get all the peer-group features of a static `upstream`.
- Never take a hostname/backend directly from a client-controlled header or parameter, as this can create **SSRF** or an open proxy to internal networks.

### 2.3. Upstream `server ... resolve`: Updating Peers via DNS

In Nginx OSS **starting from version 1.27.3**, the `resolve` parameter on `server` inside HTTP `upstream` supports watching address changes and updating the peer list **without reloading**. Before that release, this capability belonged to the commercial distribution of the HTTP upstream module.

Example on supported versions:

```nginx
upstream api_pool {
    zone api_pool 64k;

    resolver 10.0.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    server api.service.test:9000 resolve;
}

server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_set_header Host api.service.test;
    }
}
```

Here:

- `zone api_pool 64k;` allocates a **shared-memory zone** for the upstream group, required for dynamic DNS peer updates.
- `server ... resolve;` enables watching address changes for the declared hostname.
- `resolver` specifies the DNS server for dynamic updates, while `valid` overrides answer caching duration where applicable.
- `resolver_timeout` limits hostname resolution wait time.
- `proxy_pass http://api_pool;` keeps referencing the **upstream group name**, preserving backend management and load-balancing policies.

On supported versions, `resolver`/`resolver_timeout` can be placed directly inside `upstream`. In standard HTTP config, both directives also accept `http`, `server`, and `location` contexts per the HTTP core module. Do not move directives into arbitrary contexts unless your specific Nginx build supports them.

### 2.4. The Most Important Comparison Table

| Config Pattern | Is DNS Re-Queried at Runtime? | What Does It Need to Work? | Risk to Remember |
| --- | --- | --- | --- |
| `proxy_pass http://api.service.test:9000;` | **Not by default** per TTL in Nginx proxy | Name resolves at config load | Can keep using old IP until reload |
| `upstream { server api.service.test:9000; }` | **Not by default** without `resolve` | DNS at config load | Adding `resolver` alone does not update peers |
| `proxy_pass http://$backend_host:9000;` | Can query runtime DNS via internal resolver | `resolver`, valid variable value | URI/Host syntax and risk of client-controlled host |
| `upstream { zone ...; server api.service.test:9000 resolve; }` | **Yes**, on supported versions | `zone`, `resolve`, `resolver` | Version dependency and DNS/peer state |
| `proxy_pass http://10.10.1.21:9000;` | No DNS needed | Backend IP configured accurately | IP changes require config updates or another mechanism |

**First lesson:** identify the **hostname resolution mechanism** before tuning TTL. If you are still using a static name loaded at startup, `valid=5s` will not fix an unchanging IP.

## 3. Configuring `resolver`: Syntax, Context, and DNS Sources

Syntax in the HTTP core module, summarized:

```nginx
resolver <dns-server> ... [valid=<time>] [ipv4=on|off] [ipv6=on|off];
resolver_timeout <time>;
```

Example using internal resolvers (illustrative addresses; replace per environment):

```nginx
http {
    resolver 10.0.0.53 10.0.0.54 valid=20s ipv6=off;
    resolver_timeout 4s;

    server {
        listen 8080;

        set $backend_host api.service.test;
        location / {
            proxy_pass http://$backend_host:9000;
        }
    }
}
```

Multiple DNS servers can be listed; Nginx queries among the configured servers per its resolver behavior. If no port is specified, DNS defaults to **port 53**. You can specify a port explicitly, for example:

```nginx
resolver 127.0.0.1:15353 valid=5s ipv6=off;
```

Nginx supports IPv6 DNS addresses in proper syntax, such as `[::1]:5353`, when the environment has a matching DNS server.

### 3.1. Valid Contexts to Distinguish

| Placement | Meaning | Notes |
| --- | --- | --- |
| `http { resolver ...; }` | Default DNS resolver wherever HTTP needs runtime lookup | Applies per directive inheritance rules |
| `server { resolver ...; }` | DNS policy for a virtual host | Useful if servers use different DNS environments |
| `location { resolver ...; }` | DNS policy for a specific handler | Can govern dynamic proxy endpoints |
| `upstream { resolver ...; }` | Resolver for `resolve` peers in the group, **Nginx OSS 1.27.3+** | Do not use on unsupported versions |
| `stream { ... }` | A **different module** with its own directives and rules | Do not copy HTTP contexts into TCP/UDP proxies without reading stream docs |

In multi-level configs, check which directive is **effective at the point of lookup**. `nginx -T` prints all included files so you can confirm `resolver` is declared in the right scope.

### 3.2. Nginx's Runtime Resolver Is Not the Same as the OS Resolver

Running `getent hosts api.service.test` normally uses the operating system's name-service mechanism. Nginx's runtime resolver uses the **nameservers specified by `resolver`**. Therefore:

- `getent` succeeding **does not guarantee** `resolver 127.0.0.11;` works in Nginx.
- `/etc/hosts` may assist name resolution on some config-load paths, but **do not expect** Nginx's runtime DNS resolver to consult `/etc/hosts` for arbitrary lookups.
- `/etc/resolv.conf` describes OS/container DNS, whereas Nginx runtime lookups need an appropriate `resolver`; do not assume static and dynamic lookups share one unified cache.
- An Nginx container has a different network namespace from the host. `127.0.0.1` inside a container normally refers to **the container itself**, not the host's localhost.

**How to verify:** confirm the DNS server is reachable **from where Nginx actually runs**, inside the same namespace/container when applicable.

### 3.3. Do Not Bring Arbitrary Internet Resolvers into Internal Infrastructure

The DNS server decides which IP Nginx connects to when hostnames change. That makes it part of the trust boundary, not merely performance tuning.

- Prefer managed and protected internal DNS, or verified container/orchestrator platform DNS.
- Restrict permissions to modify DNS records for critical backend names.
- Avoid letting client requests select hostnames for Nginx to query; if dynamic proxying is strictly required, enforce domain/IP allowlists and anti-SSRF controls.
- Plan fallback behavior when DNS is unavailable; do not assume adding extra nameservers is always safe if they serve inconsistent data.
- Check upstream TLS verification when using `https://`, because **accurate DNS resolution does not prove the backend is trustworthy**.

## 4. `resolver_timeout`: Bounds DNS Waiting, Not Backend HTTP Waiting

Syntax:

```nginx
resolver_timeout 5s;
```

The default in the HTTP core module is **30 seconds**. This directive sets the **timeout for the name resolution operation** on lookup paths using Nginx's resolver.

Example:

```nginx
server {
    listen 8080;

    resolver 10.0.0.53 valid=15s;
    resolver_timeout 2s;

    set $backend_host api.service.test;
    location / {
        proxy_pass http://$backend_host:9000;
        proxy_connect_timeout 3s;
        proxy_send_timeout 10s;
        proxy_read_timeout 15s;
    }
}
```

Each timeout governs a different stage:

| Directive | What Does It Wait For? | What Does It Not Control? |
| --- | --- | --- |
| `resolver_timeout 2s` | Maximum wait for Nginx's DNS resolution operation | Does not limit how long the backend processes a request |
| `proxy_connect_timeout 3s` | Establishing TCP/TLS connection to the upstream | Does not decide when DNS cache expires |
| `proxy_send_timeout 10s` | Interval between successive writes to the upstream | Not a deadline for the entire upload |
| `proxy_read_timeout 15s` | Interval between successive reads of upstream response data | Not a deadline for the entire response |
| `proxy_next_upstream_timeout` | Time window for trying another peer on retry | Does not replace `resolver_timeout` |
| `proxy_next_upstream_tries` | Maximum upstream attempts | Does not tune DNS lookup count |

A request may:

1. Wait for DNS resolution when cache lacks a valid entry.
2. Obtain an IP and attempt to connect to the upstream.
3. Wait for the upstream to accept the request.
4. Wait for response headers/body.

If DNS fails before an upstream is chosen, increasing `proxy_read_timeout` will not fix it. Conversely, if DNS returns the right IP but TCP connect times out, changing `resolver_timeout` will not open that port.

### 4.1. Pick `resolver_timeout` According to Your SLA, Not Simply "As Long As Possible"

Setting it too high makes initial requests needing DNS wait too long before failing during a resolver outage. Setting it too low triggers false errors during brief internal DNS slowdowns.

Rough budget view:

```text
Client latency budget:          2.0 seconds
Uncached DNS resolution:        one slice of this budget
TCP connect & TLS handshake:    another slice
Backend processing + response:  the remainder
```

There is no single right `resolver_timeout` for every infrastructure. Measure real DNS latency, cache miss rate, connect time, and client deadlines, then pick a timeout short enough to protect your SLO yet long enough for healthy DNS responses under operating conditions.

### 4.2. DNS Timeouts Do Not Always Map to One Single HTTP Status Code

When a lookup fails, Nginx returns an appropriate gateway error and logs details in the error log. The exact outcome depends on error timing, where the resolver was invoked, retry policies, and Nginx version. **Do not predict purely from `resolver_timeout` that clients will always see strictly 502 or 504.** Use error logs, upstream logs, and live environment tests to identify the fault source.

## 5. TTL, `valid`, and Nginx's DNS Cache

DNS A/AAAA responses usually carry a **TTL (Time To Live)**. TTL indicates how long a DNS answer may be cached per DNS protocol.

According to Nginx documentation, **by default Nginx caches DNS answers using the response's TTL**. The optional `valid=<time>` parameter **overrides the cache retention time**.

```nginx
resolver 10.0.0.53;
```

This config honors the DNS TTL received by the resolver under matching conditions. When adding:

```nginx
resolver 10.0.0.53 valid=10s;
```

Nginx uses the `valid` duration to cache the answer rather than simply taking the record's original TTL. This is **not** merely a passive upper cap; it can make Nginx retain an answer longer than a short TTL or re-query sooner than a long TTL in applicable cases.

### 5.1. Illustrative Timeline

Suppose DNS returns:

```text
t = 00s: api.service.test -> 10.10.1.21, TTL=30s
t = 12s: Authoritative DNS switches to 10.10.1.34
t = 30s: Initial TTL-based cache expires in Nginx
t >= 30s: Next lookup can receive the new IP
```

```mermaid
flowchart LR
    A["t=0: DNS returns IP A<br/>TTL 30s"] --> B["Nginx uses cached result"]
    B --> C["t=12: record changes to IP B"]
    C --> D["Cache not expired yet<br/>may keep using IP A"]
    D --> E["After validity period<br/>next lookup runs"]
    E --> F["DNS can return IP B"]
```

This is an **illustrative model**, not a clock guaranteeing Nginx queries at exact second 30. Actual timing also depends on when requests arrive or peer monitoring runs, intermediate DNS servers, multi-layer caches, network latency, and open connections.

### 5.2. Different Effects of Short vs. Long `valid`

| DNS Returned TTL | Nginx Setting | Possible Effect |
| --- | --- | --- |
| `5s` | `resolver 10.0.0.53;` | Expires per received TTL, re-looks up when needed |
| `5s` | `valid=30s` | Can retain old address longer than DNS intended |
| `60s` | `valid=10s` | Can query DNS more often, increasing query load |
| `300s` | No `valid` set | Can reuse answer for minutes unless refreshed otherwise |
| `10s` | `valid=10s` | Nginx validity aligns closely with DNS TTL in this example, still no exact cutover guarantee |

Pick `valid` based on **IP change frequency**, **DNS reliability**, **traffic**, and **tolerance for stale addresses**—not because "fewer seconds is more real-time."

### 5.3. `valid` Is Not a Forced Polling Frequency for Sending DNS Requests

Common misconceptions:

- `valid=5s` **does not mean** Nginx sends exactly one DNS query every five seconds for every hostname.
- `valid=5s` **does not mean** a literal hostname resolved only at startup changes after five seconds.
- `valid=5s` **does not mean** Nginx immediately closes all existing keepalive connections to the old IP.
- `valid=5s` **does not mean** when authoritative DNS changes, every intermediate recursive resolver/cache already knows the new address.
- `valid=5s` **does not mean** in-flight requests switch between IPs.

With request-driven runtime resolution, lookups occur **on demand after cache expiration**. With upstream `resolve`, the peer-monitoring mechanism updates per record lifetime and implementation. Never treat `valid` as a per-second exact scheduler.

### 5.4. DNS Caching Is Not `proxy_cache` Response Caching

| Cache | What Does It Store? | Related Directives |
| --- | --- | --- |
| DNS resolver cache | Name → A/AAAA addresses and DNS metadata per resolver | `resolver`, `valid` |
| HTTP proxy cache | HTTP response bodies, headers, status per cache key/policy | `proxy_cache`, `proxy_cache_valid`, `proxy_cache_path` |
| Keepalive connection pool | Established TCP/TLS connections kept for reuse | `keepalive` and proxy/upstream settings |
| Recursive DNS cache | DNS records and TTLs in external resolvers | Internal DNS server config; outside Nginx's direct control |

Lowering `proxy_cache_valid` **does not** make upstream addresses re-resolve faster. Conversely, lowering DNS `valid` does not make HTML/JSON files in the HTTP proxy cache refresh automatically.

## 6. A, AAAA, IPv4, IPv6, and Multiple Addresses in DNS

One hostname can have multiple records:

```text
api.service.test.  30 IN A     10.10.1.21
api.service.test.  30 IN A     10.10.1.34
api.service.test.  30 IN AAAA  2001:db8::21
```

When resolving a hostname, Nginx by default can look up both IPv4 and IPv6. If Nginx has no IPv6 route or the backend only listens on IPv4, AAAA lookups and trying IPv6 addresses can cause confusing symptoms.

You can restrict to IPv4:

```nginx
resolver 10.0.0.53 valid=15s ipv6=off;
```

Or restrict to IPv6 in an environment where appropriate and supported by your version:

```nginx
resolver 10.0.0.53 valid=15s ipv4=off;
```

Support for `ipv4=off` and `ipv6=off` has version history; on older environments, always check `nginx -v`/`nginx -t`. An IPv6-only setting will not make an IPv4-only network connect to backends over IPv6.

### 6.1. Multiple IPs Do Not Guarantee Equal Distribution

`api.service.test` having two A records does not mean requests split strictly 50/50. Distribution also depends on:

- How the proxy picks addresses/peers.
- Existing upstream keepalive connections.
- Weights and policies in `upstream`.
- Addresses marked failed, retries, and failover.
- Which DNS records Nginx actually sees in cache at any instant.
- Multiple Nginx instances refreshing DNS at different times.

If you need weighted load balancing and backend health awareness, configure them explicitly in `upstream` with proper health/availability mechanisms instead of treating an A-record set as full backend management.

### 6.2. DNS TTL Does Not Equal Connection Lifetime

Suppose IP A's TTL expires and DNS returns IP B. An established HTTP keepalive connection to A may not vanish simply because the DNS record changed. New requests are affected by keepalive policies, peer updates, and connection pool state.

**Do not interpret TTL as a command closing all open sockets.** When taking a backend down for maintenance, use proper draining/health procedures and account for active requests/streams rather than just changing DNS.

## 7. Configuration in Docker and Kubernetes

### 7.1. Docker User-Defined Network

In Docker containers on a user-defined bridge network, embedded DNS usually listens at `127.0.0.11`. When Nginx **runs inside that container** and embedded DNS is active, you can use:

```nginx
resolver 127.0.0.11 valid=5s ipv6=off;
resolver_timeout 2s;

set $backend_host api;
location /api/ {
    proxy_pass http://$backend_host:9000;
}
```

Here `api` must be a service name or alias resolvable by Docker network DNS and reachable under network policy. Not every image, network mode, or Docker setup has the same DNS. Check from inside the Nginx container rather than assuming a DNS address from the host config.

### 7.2. Kubernetes Service DNS

In Kubernetes, Nginx may call a Service DNS such as:

```text
catalog.default.svc.cluster.local
```

That is a common naming pattern, but the **cluster domain**, namespace, and DNS server IP depend on the cluster. There is no single fixed CoreDNS IP across every Kubernetes deployment.

For example, if the environment confirms cluster DNS is reachable at `10.96.0.10` and Nginx supports upstream `resolve`:

```nginx
upstream catalog_pool {
    zone catalog_pool 64k;
    resolver 10.96.0.10 valid=10s ipv6=off;
    resolver_timeout 3s;

    server catalog.default.svc.cluster.local:8080 resolve;
}

server {
    listen 8080;
    location /catalog/ {
        proxy_pass http://catalog_pool;
        proxy_set_header Host catalog.default.svc.cluster.local;
    }
}
```

Distinguish two Kubernetes DNS models:

- **Standard ClusterIP Service:** DNS usually returns **one stable virtual IP** while backend pods rotate behind the Service. Nginx does not need individual pod IPs to load-balance across a ClusterIP; runtime DNS adds little benefit if the ClusterIP never changes.
- **Headless Service:** DNS can return the **set of endpoint/pod IPs**, changing as pods scale or restart. If Nginx directly manages pod peers, dynamic DNS updates matter more—alongside readiness, termination, and connection draining.

Do not copy Docker's `127.0.0.11` into Kubernetes out of habit, and do not expect a short DNS cache to solve all Kubernetes readiness/termination edge cases.

### 7.3. Do Not Use Arbitrary Client-Sent Hostnames as Backends

Dangerous example:

```nginx
# DO NOT USE to proxy to a client-specified host:
# proxy_pass http://$http_x_backend_host:9000;
```

Callers can set `X-Backend-Host` to internal targets like metadata services, database proxies, or unprotected internal apps. A valid DNS resolver **does not make that destination safe**.

Pass hostnames through an operator-controlled allowlist, protect egress, block private/link-local/loopback IPs per policy, guard against DNS rebinding, and never forward tokens/authorization to untrusted targets.

## 8. Thought Experiments: Three IP Change Scenarios

### Scenario A — Static Name, Only Reload Sees the New IP

```nginx
location / {
    proxy_pass http://api.service.test:9000;
}
```

Even though DNS for `api.service.test` changed to a new IP and queries elsewhere show the new address, literal Nginx keeps using the IP resolved at config load.

**Fix per requirements:** if controlled reloads are acceptable, manage reloads when discovery changes. If automatic IP updates are required, switch to a runtime mechanism such as `upstream ... resolve` (supported version) or variable `proxy_pass`.

### Scenario B — Short `valid`, Yet Intermediate DNS Still Returns the Old IP

```nginx
resolver 10.0.0.53 valid=5s;
```

When Nginx's cache expires, it queries `10.0.0.53`. If that resolver still caches the old address (per its own upstream TTL) or authoritative data hasn't synced yet, Nginx can **receive the old IP again** and cache it for another validity window.

**Fix the root cause:** inspect authoritative DNS, intermediate resolvers, actual received TTL, zone/endpoint updates, and synchronization. Do not just drop `valid` to 1 second expecting it to bypass every cache layer.

### Scenario C — DNS Is Right, Yet TCP Connect to the New IP Fails

DNS returns `10.10.1.34`, Nginx switches to this IP, yet the backend has not opened `:9000`. Clients can receive 502/504 or retry another peer depending on config.

**Fix the root cause:** check readiness, ports, firewalls/network policies, HTTP/HTTPS protocol, connect timeouts, passive failure tracking, and upstream peer health. DNS resolution alone does not guarantee service readiness.

## 9. NXDOMAIN, SERVFAIL, DNS Timeouts, and Negative Caching

Not every DNS query returns A/AAAA addresses:

| DNS Result / Condition | Meaning | Possible Symptom at Nginx |
| --- | --- | --- |
| Valid A/AAAA | Address(es) available to try connecting | If peer/network are healthy, requests succeed |
| NXDOMAIN | Queried name does not exist per DNS server | No IP for new lookup; resolution errors in error log |
| NOERROR with no matching A/AAAA | Name exists, but lacks the queried record type | Cannot select an IP of the requested family |
| SERVFAIL | DNS server failed to process the query | Temporary resolution failure; inspect DNS infrastructure |
| DNS timeout | Resolver received no reply in time | Lookup requests fail per `resolver_timeout` |
| DNS returns a dead IP | DNS works, but discovery data lags availability | Upstream connect fails; not purely a resolver fault |

With negative caching such as NXDOMAIN, exact caching behavior depends on Nginx version/internals and intermediate DNS servers. **Do not assume Nginx caches every NXDOMAIN for the exact `valid` duration of a valid A record.** Test missing-then-appearing services on your exact running version.

### 9.1. Service Does Not Exist Yet at Startup

When deploying Nginx and a new backend simultaneously:

- With a static literal hostname, Nginx may **fail to load configuration** if the name does not resolve at startup.
- With runtime resolution, Nginx can load configuration, though initial requests may fail until the service has valid records.
- With upstream `resolve`, exact behavior depends on version, DNS resolver, and peer state; verify before deploying in environments where service names appear late.

Startup ordering, readiness, and discovery are three distinct problems. Do not try to solve them by setting a huge `resolver_timeout` to "wait for the service to come up" when the record does not actually exist yet.

### 9.2. Partially Failing DNS

When multiple DNS servers are configured, one server might return IP A while another returns IP B or a different TTL. Symptoms depend on which server answered, cache timing, and DNS selection logic. Ensure all configured DNS servers **serve consistent data** and query each server individually rather than testing only once via the OS.

## 10. Self-Contained Lab: Simulating Changing DNS TTL and Upstream `resolve`

This lab simulates **two HTTP backends** on two loopback addresses, a minimal UDP DNS server, and an Nginx instance tracking the hostname. The lab DNS server **flips the A record roughly every 20 seconds** with a 5-second TTL. Nginx updates its peer choice once cache expires and the new answer is fetched.

**Scope and prerequisites:**

- Example for a Linux lab (loopback `127.0.0.0/8` supporting `127.0.0.2` and `127.0.0.3`); verify routing/binding on other OSes or container runtimes.
- Node.js installed to run one self-contained demo script with no external packages.
- Nginx **OSS 1.27.3+** or a commercial build supporting `server ... resolve` in HTTP upstreams.
- Ports `15353/UDP`, `19080/TCP`, and `18080/TCP` are free. Bind strictly to loopback; **never expose this DNS stub to the Internet or production**.
- Place the Nginx lab config inside the `http` context; do not paste into a site file with conflicting names or ports.

### 10.1. Node.js: Two Backends and an Address-Switching DNS Stub

In your own lab folder, create `dns-lab.js` from the code below. This is a **minimal DNS stub solely for the demo A record**—no full DNS support, security, recursion, EDNS, or DNSSEC:

```javascript
const dgram = require('node:dgram');
const http = require('node:http');

function startBackend(ip, label) {
  http.createServer((req, res) => {
    res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('backend=' + label + '\nlocal=' + ip +
            '\npath=' + req.url + '\n');
  }).listen(19080, ip, () => {
    console.log('HTTP ' + label + ': http://' + ip + ':19080');
  });
}

startBackend('127.0.0.2', 'A');
startBackend('127.0.0.3', 'B');

const dns = dgram.createSocket('udp4');
const domain = 'demo.svc.test';

dns.on('message', (packet, peer) => {
  if (packet.length < 17) return;

  // Parse a single DNS question only; not a full DNS wire parser.
  let pos = 12;
  const labels = [];
  while (pos < packet.length && packet[pos] !== 0) {
    const len = packet[pos++];
    if (len > 63 || pos + len > packet.length) return;
    labels.push(packet.subarray(pos, pos + len).toString('ascii'));
    pos += len;
  }
  if (pos + 5 > packet.length) return;

  pos += 1; // Skip QNAME null terminator.
  const type = packet.readUInt16BE(pos);
  const qclass = packet.readUInt16BE(pos + 2);
  const question = packet.subarray(12, pos + 4);
  const matches = labels.join('.').toLowerCase() === domain &&
                  type === 1 && qclass === 1;

  const header = Buffer.alloc(12);
  packet.copy(header, 0, 0, 2);           // DNS transaction ID.
  header.writeUInt16BE(matches ? 0x8180 : 0x8183, 2);
  header.writeUInt16BE(1, 4);             // QDCOUNT.
  header.writeUInt16BE(matches ? 1 : 0, 6); // ANCOUNT.

  let answer = Buffer.alloc(0);
  if (matches) {
    answer = Buffer.alloc(16);
    answer.writeUInt16BE(0xc00c, 0); // Pointer to QNAME.
    answer.writeUInt16BE(1, 2);      // TYPE A.
    answer.writeUInt16BE(1, 4);      // CLASS IN.
    answer.writeUInt32BE(5, 6);      // TTL 5 seconds.
    answer.writeUInt16BE(4, 10);     // RDLENGTH.
    answer[12] = 127;
    answer[13] = 0;
    answer[14] = 0;
    answer[15] = Math.floor(Date.now() / 20000) % 2 ? 3 : 2;
  }

  const response = Buffer.concat([header, question, answer]);
  dns.send(response, peer.port, peer.address);
});

dns.bind(15353, '127.0.0.1', () => {
  console.log('DNS stub: 127.0.0.1:15353, A demo.svc.test TTL=5s');
});
```

Run:

```bash
node dns-lab.js
```

The DNS stub picks `127.0.0.2` or `127.0.0.3` in 20-second windows based on the current clock. **This is not a standard production DNS server**: it intentionally handles only a single ordinary DNS question, ignores other requests/options, and lacks DNS abuse protections. Use strictly in the lab on loopback.

### 10.2. Testing the DNS Stub Directly

In another terminal on the same host:

```bash
dig @127.0.0.1 -p 15353 demo.svc.test A +noall +answer
```

Illustrative result:

```text
demo.svc.test.   5   IN   A   127.0.0.2
```

Roughly 20 seconds later, the same query can return `127.0.0.3`. Because the clock flips on fixed epoch boundaries, do not guess the exact second from when you started the script; observe it directly.

If `dig` is missing, use an equivalent DNS test client. Note that `getent hosts demo.svc.test` will not automatically know the stub listening on **port 15353**; it is not the OS's default DNS server.

### 10.3. Configuring Nginx to Self-Update the Upstream

HTTP example for Nginx 1.27.3+:

```nginx
upstream dynamic_dns_lab {
    zone dynamic_dns_lab 64k;

    resolver 127.0.0.1:15353 valid=5s ipv6=off;
    resolver_timeout 2s;

    server demo.svc.test:19080 resolve;
}

log_format dns_lab
    'status=$status request="$request" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';

server {
    listen 127.0.0.1:18080;
    server_name dns-lab.example;

    access_log /var/log/nginx/dns-lab.log dns_lab;

    location / {
        proxy_pass http://dynamic_dns_lab;
        proxy_set_header Host demo.svc.test;
        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
```

Here Nginx is configured to track `demo.svc.test` against the DNS stub, cache the A record with `valid=5s`, and update peers without reloading when DNS changes. **Do not** declare `server 127.0.0.2:19080;` if the goal is testing DNS; an IP literal skips name resolution entirely.

After confirming the right instance and valid file:

```bash
sudo nginx -t
sudo nginx -s reload
```

If `nginx -t` says `resolve` or `resolver` is in the wrong context, check your **version/build** before changing to static names and concluding dynamic DNS doesn't work.

### 10.4. Observing the Backend Over 60 Seconds

```bash
# Linux shell; send requests steadily for one minute.
for i in $(seq 1 30); do
  date '+%H:%M:%S'
  curl -sS -H 'Host: dns-lab.example' \
    http://127.0.0.1:18080/
  sleep 2
done
```

Expected body looks like:

```text
backend=A
local=127.0.0.2
path=/
```

and during the alternate phase:

```text
backend=B
local=127.0.0.3
path=/
```

Things to observe:

1. For short spans, consecutive requests keep hitting the same backend while the DNS cache remains valid.
2. When the A record switches and Nginx gets the new DNS data, the upstream switches to the other IP **without reloading**.
3. **Do not expect the backend to switch at exact 20-second ticks**: `valid=5s` caching, query timing, and request spacing introduce offset.
4. If one backend receives no requests, check the DNS stub, port listeners, loopback addresses, error log, and upstream log.
5. If DNS returns the new IP yet Nginx never switches, verify version, `zone`, `server ... resolve`, and which resolver is active.

### 10.5. Testing a Longer TTL and Comparing

In the lab config, change:

```nginx
resolver 127.0.0.1:15353 valid=30s ipv6=off;
```

After `nginx -t` and reload, compare behavior while the DNS stub still rotates every ~20 seconds. Nginx can stay on the old IP across one or more DNS record switches because its cache stays valid longer.

Then test:

```nginx
resolver 127.0.0.1:15353 valid=2s ipv6=off;
```

Observe that changes can take effect sooner while generating more DNS queries. Measured behavior depends on traffic and record change schedules; **do not turn this lab into a blanket claim that 2s is always better than 30s**.

### 10.6. Distinguishing DNS Lookup Timeouts from Backend TCP Failures

- Stop the DNS stub after cached records expire: requests needing fresh resolution can fail per `resolver_timeout`. Check the error log.
- Restart the DNS stub, then stop the HTTP backend at the IP returned by DNS: DNS succeeds, TCP connect fails and is reported by proxy/connect handling.
- Raising `resolver_timeout` while the backend TCP port remains closed fixes nothing.
- Lowering `proxy_connect_timeout` while the DNS server is unresponsive does not speed up DNS.

You do not need to break production networks to see the difference; this loopback lab clearly separates the two failure classes.

## 11. When Upstream `resolve` Is Unavailable: Variable `proxy_pass`

For Nginx builds that lack HTTP upstream `server ... resolve`, or when apps map hostnames dynamically from fixed rules, variable `proxy_pass` is a common alternative:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    resolver 10.0.0.53 valid=10s ipv6=off;
    resolver_timeout 3s;

    set $catalog_host catalog.service.test;

    location /catalog/ {
        proxy_pass http://$catalog_host:9000;
        proxy_set_header Host $catalog_host;
    }
}
```

Differences to remember:

- Variable `proxy_pass` evaluates at runtime, so it can invoke Nginx's resolver rather than relying purely on OS DNS at config load.
- **URIs can be preserved** if no URI component follows the hostname; adding a path onto a variable `proxy_pass` behaves differently from literal prefix replacement. Test `/catalog/products?id=7` end to end.
- `proxy_redirect default;` is incompatible with variable `proxy_pass`; write explicit rules if internal `Location` headers need rewriting.
- If the hostname matches an upstream group name, Nginx may select the group instead of calling the DNS resolver.
- This pattern does not give you runtime peer-list management with weights/health metadata like an upstream group using `zone` and `resolve`.

### 11.1. Common Mistake: Only Adding `resolver` to a Static Name

```nginx
server {
    listen 8080;

    resolver 10.0.0.53 valid=5s;

    location / {
        proxy_pass http://catalog.service.test:9000;
    }
}
```

Many assume Nginx will re-query DNS every five seconds. Yet `proxy_pass` here uses a **literal hostname**, not a runtime variable and not upstream `server ... resolve`. Placing `resolver` nearby **does not ensure** it is used to update this hostname.

Change the **resolution mechanism** if you want dynamic updates, not just the cache TTL.

### 11.2. Do Not Switch to Uncontrolled Client Variables

Dangerous snippet:

```nginx
# DO NOT DO THIS: client picks upstream address via query parameter.
# set $target $arg_backend;
# proxy_pass http://$target;
```

This can turn Nginx into an unauthorized internal network proxy. Even hostname allowlists require guarding against DNS rebinding, private IP ranges, and unrestricted egress per security policy.

When you only need a pool for an internal service, prefer operator-controlled hostnames and dynamic upstream/updater configs rather than letting clients construct targets.

## 12. HTTPS Upstreams: Valid DNS Alone Is Not Enough to Trust the Backend

When Nginx connects to HTTPS upstreams, never treat DNS resolution as a substitute for TLS verification.

Principle example:

```nginx
server {
    listen 8080;

    resolver 10.0.0.53 valid=10s;

    set $backend_host secure-api.service.test;

    location / {
        proxy_pass https://$backend_host:9443;

        proxy_ssl_server_name on;
        proxy_ssl_name $backend_host;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        proxy_ssl_verify_depth 2;
    }
}
```

In this example:

- `resolver` obtains the destination address at runtime when the hostname is dynamic.
- `proxy_ssl_server_name on;` enables sending SNI to the TLS upstream.
- `proxy_ssl_name $backend_host;` sets the name used for TLS SNI and certificate verification per module behavior.
- `proxy_ssl_verify on;` plus a trusted CA prevent sending data to a spoofed endpoint with an invalid certificate.

CA paths, hostnames, and ports are illustrative; align them with your environment's PKI. Tuning `resolver valid` **does not** prevent DNS poisoning; sensitive infrastructure must protect DNS servers, CAs, egress policies, and alignment between DNS hostnames and TLS identities.

## 13. Troubleshooting: DNS Errors Often Mistaken for Backend Errors

| Symptom | Possible Cause | Verification / Action |
| --- | --- | --- |
| `nginx -t` reports host not found in upstream | Static hostname cannot resolve at config load | Check startup DNS, name/namespace, and record existence |
| Nginx keeps calling old IP despite DNS change | Literal hostname / static upstream, or valid runtime cache | Identify literal vs. variable vs. `resolve`; check TTL/`valid` |
| `nginx -t` passes, `no resolver defined to resolve` in runtime or error log | Variable `proxy_pass` uses hostname without a valid resolver | Declare `resolver` in the right context; verify DNS reachable |
| DNS lookup takes very long then request fails | Unresponsive DNS or network blocked to DNS | Check `resolver_timeout`, DNS queries, firewalls |
| `resolver_timeout 2s` set, yet TCP connect still waits long | DNS succeeded; delay is in connect stage | Check `proxy_connect_timeout`, network, backend port |
| `valid=5s` set, yet static name never updates | `valid` does not enable runtime resolution for static hostnames | Use `server ... resolve` or variable `proxy_pass` where supported |
| `valid=1s` causes noticeable DNS QPS spike | Cache expires frequently under high request rate | Balance TTL/`valid` with goals and DNS capacity |
| DNS A changed, yet many connections still hit old IP | Active keepalive/streams; TTL doesn't kill sockets | Manage draining and connection lifecycles |
| DNS returns IPv6 too, IPv6 backend unreachable | Missing IPv6 route or listener | Check AAAA, routing, policies; consider `ipv6=off` if appropriate |
| Docker Nginx cannot resolve `api` | Wrong network/alias or no Docker DNS in this namespace | Check real network and DNS inside the container |
| Kubernetes Service rotates pods, ClusterIP DNS unchanged | Standard Service uses stable virtual IP | Check EndpointSlices/Service readiness; don't blame DNS TTL |
| Headless Service rotates endpoints, upstream doesn't update | Missing `resolve`/`zone` or long DNS cache | Check Nginx version, DNS TTL, effective config |
| `server ... resolve` flagged as invalid parameter | Build/version lacks support | Run `nginx -v`/`nginx -V`; supported in OSS from 1.27.3 |
| `resolver` inside `upstream` triggers unknown directive/context | Older Nginx doesn't allow it there | Check version; use supported context |
| Nginx picks new IP, yet returns HTTP 502/503 | Backend at new IP not ready or failing | Check `$upstream_addr`, connectivity, readiness, port |
| DNS servers A and B return different addresses | Unsynchronized zones or intermediate caches | `dig` each resolver directly; compare TTLs |
| HTTPS upstream throws certificate error | DNS is valid, yet SNI/CA/certificate differs | Check `proxy_ssl_*` and PKI |
| `getent hosts` works, Nginx runtime fails | OS resolver differs from Nginx's configured DNS | Query Nginx's `resolver` directly |

### 13.1. Check Layer by Layer

1. **Exact name:** are hostname, suffix, namespace, and port right?
2. **Resolution mechanism:** static startup, variable `proxy_pass`, or upstream `resolve`?
3. **Where Nginx runs:** host, container, pod; which DNS server sits in that network namespace?
4. **DNS response:** A/AAAA, TTL, NXDOMAIN/SERVFAIL status, latency, and consistency?
5. **Nginx cache:** is `valid` set, is an old IP retained, is the runtime resolver actually invoked?
6. **Peer/connectivity:** is the resolved IP listening on the port, with valid routing/firewall/TLS?
7. **Application:** does the backend serve the right URI/Host, what status does it return, are retry/health policies involved?

Following this sequence avoids tweaking `resolver_timeout` when the real fault is a closed backend port, or reloading Nginx repeatedly while the DNS server returns NXDOMAIN.

## 14. Observing with Commands and Access/Error Logs

### 14.1. Check Build and Configuration

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

- `nginx -v` prints basic version; `nginx -V` adds build options.
- `nginx -t` catches syntax errors and certain un-loadable configs.
- `nginx -T` dumps the effective config and included files, letting you verify where `resolver`, `resolver_timeout`, `zone`, `server ... resolve`, `proxy_pass`, and timeouts live.

Never assume running workers already picked up an edited config; reload the right instance only after validation succeeds and change control permits.

### 14.2. Query the DNS Server Directly

```bash
# Example environment DNS; replace with actual IP/port.
dig @10.0.0.53 api.service.test A +noall +answer
dig @10.0.0.53 api.service.test AAAA +noall +answer

# If lab DNS runs on a non-53 port:
dig @127.0.0.1 -p 15353 demo.svc.test A +noall +answer

# OS resolver (may differ from Nginx runtime resolver):
getent hosts api.service.test
```

Record the queried name, queried DNS server, returned IP, TTL, and timestamp. A standalone `dig` does not show **whether Nginx actually queried DNS or used cache**; inspect both configuration and proxied requests.

### 14.3. Log Which Upstream Was Actually Selected

In `http` you can configure:

```nginx
log_format dns_route
    'time="$time_iso8601" req="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_response="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/dns-route.log dns_route;
```

| Log Field | Question It Helps Answer |
| --- | --- |
| `$upstream_addr` | Which IP:port was actually connected to or tried? Are there multiple peers from retries? |
| `$upstream_status` | What was the HTTP status of each upstream attempt? |
| `$upstream_connect_time` | Were there delays connecting to the selected IP? |
| `$upstream_response_time` | Did the backend respond slowly after DNS succeeded? |
| `$request_time` | How long did the client wait in total at Nginx? |
| `$status` | What was the final response? Never rely on status alone to diagnose DNS |

`$upstream_addr` distinguishes "Nginx used the old IP" from "Nginx used the new IP, yet the backend wasn't ready." Multiple values appear if retries hit multiple upstream peers; compare against `$upstream_status`.

### 14.4. Error Logs Contain DNS Details Absent from Access Logs

Examples of message patterns to watch for:

```text
host not found in upstream
no resolver defined to resolve ...
... could not be resolved ...
... timed out ...
connect() failed ... while connecting to upstream
```

These are **illustrative error classes**, not guaranteed verbatim strings across every version. An error log at an appropriate level distinguishes name-resolution failures, DNS timeouts, missing resolvers, and TCP connect failures after obtaining an IP.

Avoid leaving `debug` logging enabled broadly in production due to overhead and sensitive data. Increase log verbosity only briefly within authorized test scopes.

## 15. Choosing TTL and Timeouts for Operational Goals

Dynamic backends may need fairly fast IP switching, yet overly frequent DNS lookups add load.

| Goal | Configuration Direction to Evaluate | Trade-off |
| --- | --- | --- |
| DNS rarely changes, stable backend | Honor default TTL, or static config + managed reload | Simple; no automatic updates if static |
| Containers/pods change IP often | Runtime variable or `server ... resolve`, suitable TTL/`valid` | Adds dependency on DNS availability |
| Want changes detected within seconds | Relatively short `valid`, verified resolver responsiveness | Higher DNS QPS; still no exact instant cutover guarantee |
| DNS server has latency spikes at peak | `resolver_timeout` aligned with SLO and real DNS latency | Too short causes false failures; too long hurts tail latency |
| IPv6 DNS record exists, IPv6 upstream unreachable | Fix routing; `ipv6=off` if appropriate | Doesn't utilize IPv6 |
| HTTPS backend holds sensitive data | Trusted DNS + cert/SNI verification, egress policies | Extra PKI/CA management |
| Avoid errors during pod restarts | Readiness, draining, bounded retries, connection lifecycles | DNS TTL alone is insufficient |

### 15.1. Why Isn't `valid=1s` Necessarily Better Than `valid=30s`?

When high request rates hit the same hostname, short caches make the system depend heavily on continuous DNS availability. During a brief resolver blip, many fresh lookups can fail. Conversely, a long cache can keep targeting a decommissioned backend IP.

A balanced approach:

1. Know the **actual TTL from service discovery**.
2. Measure how quickly backends change IPs and how long endpoints stay ready/draining.
3. Measure DNS error rates and latencies under real workloads.
4. Choose `valid` to balance freshness against stability.
5. Keep bounded retry/failover policies instead of relying solely on TTL.

Never set a very low `valid` out of reflex without workload evidence demanding sub-second updates.

### 15.2. Availability Is More Than DNS

When pod A is replaced by B:

- DNS may already point to B.
- B may not have passed readiness yet.
- Nginx may still hold open connections to A.
- Clients may hold long SSE/WebSocket connections that cannot switch mid-stream.
- Retries can rescue GETs yet cause duplicate side effects on POSTs.

Therefore coordinate DNS with upstream health, timeouts, connection draining, retry policies, session state, and application recovery.

## 16. Practice Exercises with Answers

**Q1.** In `location / { proxy_pass http://api.service.test:9000; }`, does adding `resolver 10.0.0.53 valid=5s;` guarantee the backend IP updates after five seconds?

**Answer:** No. A hostname in a literal `proxy_pass` is normally resolved at config load. You need a runtime mechanism like variable `proxy_pass` or supported upstream `server ... resolve` for automatic DNS updates.

**Q2.** Does `resolver_timeout 2s;` force TCP connect to the backend IP to finish within two seconds?

**Answer:** No. It bounds DNS name resolution. To control upstream connection establishment, use `proxy_connect_timeout` alongside overall deadlines.

**Q3.** DNS returns a 60-second TTL, and Nginx has `resolver ... valid=10s;`. Must Nginx keep the address for the full 60 seconds?

**Answer:** No. `valid` can override Nginx's cache lifetime to about 10 seconds for applicable answers, triggering a fresh lookup earlier than the original TTL.

**Q4.** DNS returns a 5-second TTL, yet Nginx sets `valid=30s`. The backend changes IP at second 10; will a request at second 20 definitely use the new IP?

**Answer:** No. Nginx's cache may still retain the old IP until `valid` expires, and intermediate DNS servers also keep their own caches. Test in practice.

**Q5.** Why does `getent hosts api.service.test` succeed while `proxy_pass http://$backend_host:9000;` still reports a DNS error?

**Answer:** `getent` uses the OS name service, whereas Nginx's runtime resolver uses the DNS configured in `resolver`. `resolver` may be missing, pointing to the wrong IP/port, or unreachable from the container/Nginx.

**Q6.** An upstream has `server api.service.test:9000 resolve;` without `zone`. What needs checking?

**Answer:** Dynamic HTTP upstream `resolve` requires the upstream group to use a shared memory zone. Add `zone <name> <size>;` and a `resolver` in the proper context, and verify version support.

**Q7.** Nginx OSS 1.26 rejects `resolve` inside HTTP `upstream` unlike the example. Is that a syntax bug in the YAML?

**Answer:** Unrelated to YAML. Per documentation, HTTP upstream `resolve` became available in OSS starting at 1.27.3; older OSS releases require alternatives such as runtime variable `proxy_pass`, managed reloads, or the commercial edition.

**Q8.** A Kubernetes ClusterIP Service's DNS does not change when a new pod is created. Does that prove Nginx caches DNS too long?

**Answer:** No. Service DNS normally points to a stable virtual ClusterIP; pod endpoints rotate behind the Service. Inspect the Service, EndpointSlices, and readiness.

**Q9.** Does `resolver ... ipv6=off;` prevent Nginx from ever using any IPv6 address anywhere in the system?

**Answer:** No. It controls IPv6 lookups in that specific resolver, not a system-wide IPv6 ban or literal IPv6 connections elsewhere.

**Q10.** DNS updated the A record, yet an older WebSocket keeps talking to backend A. Is `valid` broken?

**Answer:** Not necessarily. DNS TTL does not migrate a live TCP/WebSocket connection to another backend. Plan draining and reconnects.

**Q11.** An HTTPS backend has valid DNS, yet its certificate fails to match the hostname. Is fixing `resolver` enough?

**Answer:** No. Verify SNI, CA, and certificate hostname via `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_verify`, and valid PKI.

**Q12.** Nginx runtime lookup for `api.service.test` gets NXDOMAIN. Does adding `proxy_next_upstream_tries 3;` invent backend addresses to try?

**Answer:** No. Upstream retries cannot substitute for a missing DNS record. You must have reachable addresses/peers first; fix name resolution and service discovery at the source.

**Q13.** Does setting `valid=1s` always improve availability when the DNS server is flaky?

**Answer:** No. It makes Nginx query DNS frequently, increasing exposure to DNS outages. Measure DNS load and latency and pick a sensible `valid`.

**Q14.** A request reaches the new backend IP and returns 503. Should you tune `resolver_timeout` or check something else?

**Answer:** Name resolution already succeeded. Check app readiness/health, port, resources, upstream policies, and the 503 cause; DNS timeout won't fix backend logic.

## 17. Checklist When Deploying Nginx with Dynamic Upstream DNS

1. **Verify version/build:** are HTTP upstream `server ... resolve` and `resolver`/`resolver_timeout` contexts supported?
2. **Choose resolution mechanism:** static hostname at startup, runtime variable `proxy_pass`, or `upstream server ... resolve`. Do not try to fix static DNS with `valid`.
3. **Specify exact DNS servers:** real IP/port, routing from Nginx's namespace/container, consistent answers, and trust boundary.
4. **Check records and TTL:** A/AAAA, record types, NXDOMAIN/SERVFAIL, query reachability to the right DNS server.
5. **Choose `valid` intentionally:** avoid both overly long stale IPs and excessive DNS queries.
6. **Set `resolver_timeout` per SLO:** separate DNS lookup time from TCP connect and HTTP response time.
7. **Configure dynamic upstreams completely:** `zone` + `server ... resolve` + `resolver` in a supported context, if using this form.
8. **Check load balancing/failover:** multiple IPs, down peers, health/readiness, retries, and keepalive connections.
9. **Protect hostnames and TLS:** never accept arbitrary upstream hosts from clients; use allowlists, network egress limits, and cert/SNI verification.
10. **Test IP changes:** inspect `$upstream_addr` before and after DNS updates, not just `dig`.
11. **Test real failure modes:** DNS timeout, NXDOMAIN, closed backend port, TLS mismatch, and unsynchronized DNS servers.
12. **Monitor during rollouts:** Nginx error logs, upstream statuses, failed connects, response latency, DNS QPS, and cache behavior.
13. **Respect active connections:** DNS changes do not live-migrate running WebSockets, SSE, or uploads.
14. **Apply configs safely:** run `nginx -t` before reloading, verify the right instance via `nginx -T`, and keep rollback ready.

**Conclusion:** `resolver` chooses **the DNS server and how resolution results are stored**, `valid` tunes **how long DNS answers stay cached**, and `resolver_timeout` caps **name resolution wait time**. Yet all three only update IPs dynamically when Nginx actually uses a **runtime DNS lookup mechanism**, such as variable `proxy_pass` or upstream `server ... resolve` on supported versions. Keeping reverse proxy infrastructure stable when backend IPs change requires combining **accurate DNS, proper trust boundaries, sensible DNS caching, health/readiness, retries, and real upstream observability**.

## Official References

- [Nginx — ngx_http_core_module: resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver)
- [Nginx — ngx_http_core_module: resolver_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver_timeout)
- [Nginx — ngx_http_upstream_module: server and resolve](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#server)
- [Nginx — ngx_http_upstream_module: resolver in upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#resolver)
- [Nginx — ngx_http_upstream_module: resolver_timeout in upstream](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#resolver_timeout)
- [Nginx — ngx_http_proxy_module: proxy_pass and variables](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [Nginx — ngx_http_proxy_module: proxy_connect_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_connect_timeout)
- [Nginx — ngx_http_proxy_module: proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify)
- [Nginx — ngx_http_upstream_module: zone](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#zone)
- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
