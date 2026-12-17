# Multi-Address DNS Names, IPv4, IPv6, and Their Connection Impact

## 1. Problem Statement: One Backend Name Does Not Always Mean One Machine

In the **Upstream DNS** chapter of the **NETWORK_PROXY_NGINX** module, Nginx is deployed as a web server and reverse proxy in front of backends. Operators configure `virtual host`, `location`, `upstream` groups, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, logging, and error handling. One frequently underestimated detail is **how Nginx turns an upstream DNS name into IP addresses to connect to**.

Suppose a backend is declared by name:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}
```

The name `api.internal.example.test` can have **multiple A records**, **multiple AAAA records**, or both:

```text
api.internal.example.test.  A     192.0.2.11
api.internal.example.test.  A     192.0.2.12
api.internal.example.test.  AAAA  2001:db8::11
api.internal.example.test.  AAAA  2001:db8::12
```

The `192.0.2.0/24` and `2001:db8::/32` ranges in these examples are **documentation-reserved addresses**, not servers reachable on the Internet.

A DNS name with four addresses **does not mean a single connection path**. Nginx can create multiple peers from resolved addresses, select peers via load-balancing algorithms, fail on one IP family while succeeding on the other, or keep using an old IP set after DNS records change.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish `A` (IPv4) records, `AAAA` (IPv6) records, actual connection addresses, and application hostnames.
2. Explain when DNS names are resolved **at configuration load** versus when they can be **dynamically updated** in Nginx.
3. Understand the impact of multiple addresses on a single DNS name for load balancing, retries, timeouts, and detecting failed peers.
4. Use proper IPv6 literal syntax inside `upstream` or `proxy_pass`.
5. Configure `resolver` and `resolve` on supported versions/builds, distinguishing them from OS DNS resolvers.
6. Troubleshoot missing IPv6 routes, stale IPs after DNS changes, or upstream HTTPS errors caused by `Host`/SNI.
7. Verify behavior with `dig`/`getent`, `nginx -t`, `curl`, and `$upstream_addr` logs.

> **Scope:** Examples target HTTP proxying with `proxy_pass`. Exact behavior of dynamic DNS update options depends on **Nginx version and build**; before production use, verify the documentation and capabilities of your running binary.

## 2. DNS Returns Names and Addresses, Not Backend Health

A domain name is an identifier systems query DNS information for. For standard TCP/HTTP connections, key record types are:

| Record | Value | Role |
| --- | --- | --- |
| `A` | IPv4 address, e.g. `192.0.2.11` | Enables connecting over IPv4 |
| `AAAA` | IPv6 address, e.g. `2001:db8::11` | Enables connecting over IPv6 |
| `CNAME` | Alias to another name | Resolution may continue to the target name |
| `SRV` | Service, port, priority/weight | Used only where an app/feature explicitly supports SRV; not automatically applied to every `proxy_pass` |

A DNS answer set can contain multiple IPs for one name. The existence of a record **does not prove**:

- The application at that IP has started.
- The backend port is listening or firewalls permit connections.
- The machine has an IPv6 route to the AAAA address.
- A TLS handshake succeeds or the certificate is valid.
- The backend runs the right app version and serves the requested endpoint.
- The new IP is currently receiving traffic from Nginx at the instant you checked DNS.

**DNS discovery** (finding addresses) and **health checking** (deciding whether a peer is usable) are two separate functions. In Nginx, `max_fails`/`fail_timeout` or orchestrator health checks complement DNS, but never turn a DNS answer into proof of a healthy backend.

### 2.1. Path from Client to Backend

```mermaid
flowchart LR
    C["Client: https://api.example.test"] --> N["Nginx reverse proxy"]
    N --> D["Resolve upstream name"]
    D --> A["A: IPv4-1, IPv4-2"]
    D --> B["AAAA: IPv6-1, IPv6-2"]
    A --> P["Peer selection, TCP/TLS connect"]
    B --> P
    P --> U["Backend"]
```

**Do not equate client-side DNS with Nginx-side DNS.** Clients use DNS to locate **public Nginx**, whereas Nginx uses its own DNS to locate **internal backends**. These are two separate resolution steps that can use different DNS servers, TTLs, caches, and IPv4/IPv6 policies.

## 3. When One Name Has Multiple Addresses, How Does Nginx Pick a Peer?

With a statically resolved name at config load, an Nginx HTTP upstream can treat **the returned addresses as peers**. The default algorithm for an upstream group is **round robin**, unless another load-balancing directive is configured.

Example:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

If resolution for Nginx returns two IPv4 addresses:

```text
api.internal.example.test → 192.0.2.11
                          → 192.0.2.12
```

requests can be sent to **both addresses**. Where multiple AAAA records exist and the system/Nginx uses IPv6, IPv6 addresses can also join the peer set.

Do not conclude from "one `server hostname:port;` line" that there is only **one connection to one fixed IP**. Conversely, do not assume "one name with four IPs means each IP gets strictly 25% of requests." Actual distribution depends on algorithm, peer failures, existing connections, resolved addresses, workers, weights, and live traffic.

### 3.1. Distinguishing DNS Round Robin from Nginx Round Robin

**DNS round robin** generally refers to a DNS server rotating/reordering multiple A/AAAA records across queries. **Nginx round robin** is how Nginx picks peers within the address set it already knows.

The two mechanisms are different:

| Aspect | Decided by DNS | Decided by Nginx |
| --- | --- | --- |
| Which records appear in the answer? | Yes | No |
| Record order and TTL in response? | Yes | Nginx may consume/cache according to its own rules |
| Which peer handles an HTTP request? | Not directly | Yes |
| Retry another peer on error? | No | Per proxy/upstream policies |
| Temporarily avoid failing peers? | Not directly | Per state/passive health and configuration |
| Update when DNS records change? | DNS serves new data to new queries | Only when Nginx re-resolves via an appropriate mechanism |

DNS returning multiple IPs **does not replace** monitoring, retries, readiness checks, and backend capacity management.

### 3.2. Multiple IPs Do Not Always Mean Multiple Independent Instances

Some DNS setups return multiple IPs belonging to the **same load-balancing service** (VIP, anycast, LB), or a set of IPs on separate nodes. For each IP, Nginx only sees a **connection endpoint**. It does not inherently know whether two IPs share a host or sit in separate failure domains.

Therefore, when reading `$upstream_addr` logs, correlate them with your actual topology diagram. One name returning three IPs does not automatically prove three independent failure domains.

## 4. Two Easily Confused DNS Resolution Timings

The core issue is not just "what is the DNS TTL," but **which lookup mechanism Nginx uses for the running configuration**.

### 4.1. Static Resolution When Reading Configuration

Example:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}

server {
    listen 8080;
    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

In the common form **without `resolve`**, upstream names are resolved **when Nginx loads configuration** (startup or reload). Addresses discovered then can stay in use for the lifetime of that loaded config, even if DNS changes afterward.

Example:

```text
09:00  DNS: api.internal → 10.10.1.11, 10.10.1.12
09:01  Nginx start/reload → records current IP set
09:10  DNS switches to → 10.10.2.21, 10.10.2.22
09:15  Nginx not reloaded → may keep trying old IPs
09:20  Nginx reload → re-resolves name per static config
```

This matters greatly in infrastructure with rotating pod/container IPs, autoscaling, blue/green deployments, or dynamic endpoints.

**Never infer that a 10-second TTL automatically updates addresses in every Nginx configuration.** TTL applies when a component actually re-queries; if the config resolves only at load time, an expired DNS record does not force running workers to discover new IPs.

### 4.2. Resolution at Runtime

Nginx configurations can support runtime DNS lookups via:

- Using `resolver` with a hostname evaluated through a **variable** in `proxy_pass` (requires understanding URI and upstream-name implications).
- Using the `resolve` parameter on `upstream server` with a shared memory `zone` and DNS `resolver`, **on supported Nginx versions/builds**.

These two mechanisms carry different rules and trade-offs. Do not assume merely putting `resolver` somewhere in `http` updates **all** static backend names automatically.

### 4.3. Quick Decision Table

| Declaration Style | Typical DNS Timing/Condition | Tracks DNS Changes Automatically? |
| --- | --- | --- |
| `server api.internal.example.test:9000;` without `resolve` | At upstream config load | No per-TTL tracking in standard static config |
| `proxy_pass http://api.internal.example.test:9000;` without variables | Usually at config load | Does not dynamically update by default |
| `proxy_pass http://$backend_name;` with `resolver` | At runtime via Nginx's resolver when name needs lookup | Can re-query per cache/TTL |
| `server api.internal.example.test:9000 resolve;` in upstream with `zone` and `resolver` | At runtime per supported `resolve` mechanism | Yes, per Nginx DNS resolver |
| Backend IP literal | No DNS needed for IP literal | No DNS name to track |

At startup with an unresolvable static name, Nginx can fail with `host not found in upstream` and **refuse the configuration**. With runtime DNS, error symptoms and handling when records are missing differ—inspect actual error logs.

## 5. A, AAAA, and Choosing IPv4/IPv6

IPv4 and IPv6 are two distinct network address families. When DNS has both A and AAAA records, a host may connect over IPv4 cleanly while lacking an IPv6 route or having a backend that does not listen on IPv6.

```text
DNS api.internal.example.test
    A     10.10.1.11        --> IPv4 TCP:9000 (healthy)
    AAAA  2001:db8::11      --> IPv6 TCP:9000 (no route in lab)
```

If Nginx learns both addresses and tries an unreachable IPv6 peer, connection errors such as `Network is unreachable`, `Connection refused`, or timeouts can occur depending on the environment. Nginx can try another peer **if retry policies and conditions permit**, though do not assume it always performs browser-style "Happy Eyeballs."

### 5.1. Real-World Differences Across Environments

- In **Linux containers**, the host may have working IPv6 while a container's network namespace lacks an IPv6 route.
- In **Kubernetes**, IPv4 single-stack, IPv6 single-stack, or dual-stack determines which addresses pods can receive; never infer pod routing from external DNS.
- In **firewalled VMs**, port 9000 may be open on IPv4 yet blocked on IPv6.
- **On-prem**, AAAA records might still point to a decommissioned IP while A records are current.
- With **upstream TLS**, IPv6 TCP success does not prove certificates, SNI, or HTTP `Host` are valid.

Verify **real connectivity** for each address family rather than just checking whether DNS records exist.

### 5.2. IPv6 Literal Syntax Requires Square Brackets

IPv6 addresses contain `:`, which separates host and port. When writing IPv6 literals in URLs or `server` parameters, enclose the IP in `[ ]`:

```nginx
upstream api_pool {
    server [2001:db8::11]:9000;
    server [2001:db8::12]:9000;
}
```

With `proxy_pass`:

```nginx
location /demo/ {
    proxy_pass http://[2001:db8::11]:9000;
}
```

`2001:db8::11` is illustrative. In a local lab supporting IPv6 loopback:

```nginx
upstream ipv6_local {
    server [::1]:19001;
}
```

Do not write `2001:db8::11:9000` expecting Nginx to guess which colon begins the port. On the client side too, literal IPv6 URLs need brackets:

```bash
curl -g -6 -i 'http://[::1]:19001/'
```

This only succeeds if an HTTP server listens on `[::1]:19001`. `-6` forces curl to use IPv6 for curl's own connection; **it does not force Nginx to pick IPv6 for upstreams** when curl connects to an Nginx proxy.

## 6. Configuring `resolver` and DNS TTL in Nginx

### 6.1. What Does `resolver` Do?

`resolver` tells Nginx **which DNS server answers runtime queries** where modules require it. Example:

```nginx
http {
    resolver 10.96.0.10 valid=30s;
    resolver_timeout 5s;

    # Server/upstream/location blocks go here.
}
```

`10.96.0.10` appears often in Kubernetes examples, yet **it is not a universal DNS IP for every cluster**. Obtain the real DNS IP from your running environment with matching routing and firewall rules.

- `resolver <IP>;`: specifies the DNS nameserver Nginx uses for runtime lookups.
- `valid=30s`: overrides how long Nginx caches DNS answers as valid instead of relying strictly on TTL.
- `resolver_timeout 5s;`: caps wait time for DNS resolution where the resolver is used.

**Easy pitfall:** Nginx's internal DNS resolver does not necessarily follow `/etc/resolv.conf`/`/etc/hosts` as inspected by `getent`. OS DNS tests and Nginx runtime DNS lookups can yield different results.

### 6.2. Selecting IPv4 or IPv6 for Runtime Lookups

On versions supporting the respective flags:

```nginx
# Look up A only; do not query AAAA via Nginx's resolver.
resolver 10.96.0.10 valid=30s ipv6=off;

# Look up AAAA only, skip A: verify version support first.
# resolver 10.96.0.10 valid=30s ipv4=off;
```

`ipv6=off` is helpful when Nginx's network **only supports IPv4**, avoiding unusable IPv6 addresses returned by Nginx's resolver. `ipv4=off` targets IPv6-only setups on versions supporting it.

Do not think of this as "disabling IPv6 OS-wide" or altering static name resolution. These are **options on Nginx's resolver for code paths that invoke it**. Static startup resolution via the OS must be checked separately.

### 6.3. TTL and Convergence Time

Suppose DNS has a 60-second TTL, while Nginx sets `valid=10s` on its runtime resolver. Nginx can re-check the name per configured cache lifetime, though there is no guarantee every request at exact second 10 gets the new address.

Convergence can be influenced by:

- Authoritative DNS and intermediate caches.
- Nginx's resolver cache.
- Existing keepalive connections to peers.
- Retry and passive health states.
- Multiple workers, upstream shared zones, and replica counts.
- When individual DNS queries/responses actually complete.

**A small TTL does not guarantee zero downtime.** If DNS updates before the old backend stops accepting traffic, keep both backend generations alive across an adequate convergence window.

## 7. Dynamic Address Updates via `server ... resolve`

On **Nginx versions supporting** the `resolve` parameter in HTTP upstreams (broadened in Nginx Open Source starting from 1.27.3; verify release type and features on older versions), you can configure:

```nginx
http {
    # Must replace IP with a real DNS server in the environment.
    resolver 10.96.0.10 valid=20s;
    resolver_timeout 5s;

    upstream api_pool {
        # Shared memory zone required for dynamic peer updates.
        zone api_pool 64k;

        # Track A/AAAA addresses for the name.
        server api.internal.example.test:9000 resolve;

        # Other peers or groups can be added as needed.
    }

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Understand each piece:

1. `resolver` designates the DNS server Nginx queries **at runtime**.
2. `zone api_pool 64k;` allocates shared memory for the upstream group; dynamic peer updates require this zone under the `resolve` mechanism.
3. `server ... resolve;` tells Nginx to track address changes for this name.
4. A name can shift from one A to multiple A records, from A to AAAA, or rotate its address set in DNS. Nginx updates peers per its resolver mechanics and schedule.
5. HTTP proxying still uses `proxy_pass http://api_pool;` pointing to the **upstream group**, insulating clients from backend IPs.

**Do not deploy a dynamic config merely because syntax validation passed on another host.** Verify your real Nginx binary, modules, shared memory sizing, working resolver, DNS behavior under scale, and behavior when DNS lacks valid records.

### 7.1. If Your Version Does Not Support `resolve`

On builds without this parameter, `nginx -t` reports an invalid parameter error. Common alternatives:

- Use a static upstream with **controlled reloads** when endpoints change.
- Use `proxy_pass` with a variable hostname plus `resolver` for runtime resolution, while carefully validating URIs, `Host`, DNS/caching, and observability.
- Let an external controller/LB/service discovery manage endpoints and render compatible Nginx config for your version.
- Upgrade Nginx through controlled release management if new capabilities are needed.

Never switch mechanisms silently without checking security and operational effects.

### 7.2. `resolver` Does Not Automatically Refresh Static Upstreams

Configuration:

```nginx
http {
    resolver 10.96.0.10 valid=10s;

    upstream api_pool {
        server api.internal.example.test:9000;
    }
}
```

**There is no `resolve`** on the `server` line. Never assume Nginx refreshes peer IPs every 10 seconds simply because `resolver` is declared. In standard static upstreams, loaded IPs stay in place until an appropriate reload.

## 8. Runtime Resolution via Hostname in Variable `proxy_pass`

Another pattern uses a variable as the backend target name. Example:

```nginx
http {
    resolver 10.96.0.10 valid=20s ipv6=off;
    resolver_timeout 5s;

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            # Fixed backend set by operator, never taken from client.
            set $backend_name api.internal.example.test;

            proxy_set_header Host api.internal.example.test;
            proxy_pass http://$backend_name:9000;
        }
    }
}
```

When the target in `proxy_pass` is built from variables and must be resolved at runtime, Nginx invokes the configured resolver; **this does not mean** every request sends a DNS query, because answers are cached.

### 8.1. Crucial Differences in Path Handling

`proxy_pass` URI substitution rules differ **with vs. without a URI component**, and using variables introduces its own rules. Example:

```nginx
location /api/ {
    set $backend_name api.internal.example.test;

    # Form without replacement URI: verify backend request-target.
    proxy_pass http://$backend_name:9000;
}
```

Do not arbitrarily alter it to:

```nginx
location /api/ {
    set $backend_name api.internal.example.test;

    # WARNING: with variables in proxy_pass, / can be sent
    # as the literal URI instead of replacing the prefix as in static configs.
    proxy_pass http://$backend_name:9000/;
}
```

Use an echo backend logging request paths and queries to verify exact behavior. Never treat adding a trailing slash as harmless, especially with signed URLs or hierarchical routing.

### 8.2. Never Accept Upstream Hostnames from Client Parameters

Pattern to avoid:

```nginx
# DO NOT USE: client decides the proxy's connection name/target.
location /fetch {
    proxy_pass http://$arg_target;
}
```

When clients control the resolved host or URL, they can try making the proxy connect to internal services, metadata endpoints, external hosts, or sensitive addresses—an **SSRF** risk. Simple string filtering or DNS lookups do not make `$arg_target` trustworthy; DNS rebinding and time-of-check/time-of-use IP changes also remain risks.

A safer design uses **operator-managed backend sets**, never arbitrary client domains. If dynamic proxying/fetching is strictly necessary, parse URLs, validate origins, target IPs, protocols, resolved DNS answers, block disallowed private/loopback ranges, enforce network egress controls, and re-verify at connection time per security policy.

## 9. IPv4/IPv6 and Connection Retries

Suppose an upstream group resolves to two peers:

```text
api.internal.example.test:9000
  ├─ A    10.10.1.11:9000        working
  └─ AAAA [2001:db8::11]:9000    no IPv6 route
```

Nginx may pick the IPv6 peer and fail to connect, logging for instance:

```text
connect() failed (101: Network is unreachable) while connecting to upstream
```

This log snippet is illustrative; exact OS errno codes and text vary by platform.

A simple HTTP retry setup:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}

server {
    listen 8080;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_connect_timeout 2s;
        proxy_read_timeout 30s;

        proxy_next_upstream error timeout;
        proxy_next_upstream_tries 2;
    }
}
```

Meaning:

- If one peer fails at an eligible connection/communication stage, Nginx can try **another peer**.
- `proxy_next_upstream_tries 2` caps upstream attempts per request; it does not guarantee the next attempt will be IPv4.
- When no eligible peers remain or timeouts/limits disallow further tries, clients still receive 502/504 or another error.
- `proxy_connect_timeout` only limits connection establishment; it cannot fix a broken IPv6 route.
- Once a request causes side effects or response bytes reach the client, retries have safety limits.

**Never rely on retries indefinitely to mask an unusable AAAA record.** Each failed attempt adds latency and risks 5xx errors if remaining peers overload. Fix DNS to advertise only reachable endpoints, repair IPv6 routing, or restrict the runtime resolver's IP family where required by architecture.

### 9.1. Impact of Passive Health Checking

When resolved addresses become peers in an upstream group, failure states affect peer selection via `max_fails`/`fail_timeout`. However:

- This mechanism reacts to **already-failed attempts**, not proactive reachability checks before publishing IPs in DNS.
- Once `fail_timeout` elapses, the peer may be retried; Nginx does not magically know whether IPv6 routing was fixed.
- Across multiple workers/replicas, peer states can diverge depending on memory sharing and coordination.
- Multi-IP DNS does not excuse skipping readiness probes and load shedding.

For side-effecting POST APIs, do not blindly add `proxy_next_upstream non_idempotent` just hoping to fail over from IPv6 to IPv4: you risk duplicate processing if the first attempt reached the backend. Use idempotency keys/transactions when retries are truly required.

### 9.2. Do Not Rely on Browser Happy Eyeballs Behavior

Many modern client libraries race or stagger IPv4/IPv6 connections to hide latency when one family breaks. **Do not assume** Nginx HTTP proxy uses the same algorithm as browsers on every request. Measure actual connection paths via `$upstream_addr` and `$upstream_connect_time`.

## 10. HTTPS to Upstreams: `Host`, SNI, and TCP Address Are Three Different Things

When Nginx uses `proxy_pass https://...`, at least three identities must be kept distinct:

1. **TCP connection IP/port:** chosen after DNS resolution or from an IP literal.
2. **HTTP `Host` header:** value the backend uses for virtual hosting/routing, set by Nginx via `proxy_set_header`.
3. **TLS SNI and certificate verification name:** used during the TLS handshake and certificate check.

Example:

```nginx
upstream secure_api {
    server api.internal.example.test:9443;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass https://secure_api;

        # HTTP authority the backend expects.
        proxy_set_header Host api.internal.example.test;

        # Enable SNI for the TLS connection to upstream.
        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example.test;

        # Requires an appropriate organization-managed trust store.
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;
        proxy_ssl_verify_depth 2;
    }
}
```

Here `secure_api` is the **upstream group name**, whereas the certificate is issued for `api.internal.example.test`. Without explicit `proxy_ssl_name` and TLS policy, Nginx may send an unexpected name when proxying to a group, failing SNI or certificate verification.

**Never solve TLS errors by disabling certificate verification** (`proxy_ssl_verify off`) in production. Check the CA, SAN entries, SNI, TLS version, and the certificate served by each A/AAAA address.

### 10.1. Why Does One IP Fail TLS While Another Succeeds?

DNS can return IPs belonging to different deployments. An older backend might serve a certificate missing a SAN, or another might misroute SNI; thus a single hostname exhibits **intermittent TLS failures depending on which peer is picked**.

Check:

- Each backend IP individually with the **exact SNI name**.
- Certificates and CA chains deployed across all peers.
- The actual HTTP `Host` seen by each backend.
- `$upstream_addr` and the error log for TLS handshake details.
- Whether certificate rotation or DNS cutovers are synchronized across nodes.

Use `openssl s_client -connect ... -servername ...` or suitable HTTPS tooling in authorized test environments; never equate TCP connection success with certificate validity.

## 11. Observing DNS with `dig`, `getent`, and Connectivity Tests

### 11.1. Independent A/AAAA Lookups

On hosts with DNS utilities:

```bash
dig +short A api.internal.example.test
dig +short AAAA api.internal.example.test

# Query the exact DNS server Nginx runtime expects to use.
dig @10.96.0.10 +noall +answer api.internal.example.test A
dig @10.96.0.10 +noall +answer api.internal.example.test AAAA

# Query via the OS/glibc name service mechanism (if available).
getent ahostsv4 api.internal.example.test
getent ahostsv6 api.internal.example.test
```

Note: `10.96.0.10` is illustrative; replace with your real resolver. `getent` results can reflect `/etc/hosts` and OS NSS settings, not necessarily network DNS queried by `dig`. DNS returning both A and AAAA also does not prove Nginx uses both in a given configuration.

**These commands inspect DNS at the moment you run them, not which IP Nginx is connecting to.** To see which IP Nginx actually used, inspect upstream logs or active sockets.

### 11.2. Testing Connectivity per IP Family

If you have direct access to backends, compare curl from the same host/network namespace as Nginx:

```bash
# Force curl to pick IPv4 when calling backend by hostname.
curl -4 -sS -i --connect-timeout 3 \
  'http://api.internal.example.test:9000/health'

# Force curl to pick IPv6; succeeds only if DNS, route, and backend support it.
curl -6 -sS -i --connect-timeout 3 \
  'http://api.internal.example.test:9000/health'
```

This tests **curl's own connection**. It does not force Nginx to pick the same IP family when you call Nginx over IPv4. With HTTPS and multiple IPs, use `--resolve` to pin a URL's **hostname/port** to a specific IP while keeping hostname/SNI intact:

```bash
# IPv4 test example; replace with a reachable IP in your environment.
curl -i --resolve api.internal.example.test:9443:10.10.1.11 \
  'https://api.internal.example.test:9443/health'

# IPv6 test example; IPv6 syntax uses square brackets.
curl -i --resolve 'api.internal.example.test:9443:[2001:db8::11]' \
  'https://api.internal.example.test:9443/health'
```

Test only targets you own or are authorized to access. `--resolve` in curl **does not** alter DNS used by Nginx.

### 11.3. Checking Routes and Sockets

Useful Linux diagnostic commands:

```bash
# Check IPv4/IPv6 addresses and routes in the running namespace.
ip -4 addr
ip -6 addr
ip -4 route
ip -6 route

# Check active TCP connections to upstreams during traffic.
ss -tn
```

If Nginx runs in a container or Kubernetes pod, execute these **inside the appropriate namespace or container**. Running them on the host instead of inside the pod can show completely different routing.

## 12. Nginx Logs: Proof of Which Peer Was Actually Selected

Example logging configuration in `http`:

```nginx
log_format upstream_dns
    '$time_iso8601 request_id=$request_id '
    '"$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_response_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 8080;
    server_name api.example.test;

    access_log /var/log/nginx/upstream-dns.log upstream_dns;

    location /api/ {
        proxy_pass http://api_pool;
    }
}
```

Variables to read:

| Variable | What It Tells You |
| --- | --- |
| `$upstream_addr` | Backend IP:port Nginx actually tried; may list multiple values on retries |
| `$upstream_status` | Statuses of upstream attempts, when available |
| `$upstream_connect_time` | Connection time per upstream attempt as measured by Nginx |
| `$upstream_response_time` | Backend interaction time |
| `$status` | Final HTTP code returned to the client |
| `$request_time` | Total Nginx request processing time |
| `$request_id` | Correlation ID linking logs across hops if forwarded |

Illustrative examples:

```text
status=200 upstream_addr="10.10.1.11:9000" upstream_status="200"
status=200 upstream_addr="[2001:db8::11]:9000, 10.10.1.11:9000" upstream_status="502, 200"
```

A request can return **200** to the client after Nginx failed on IPv6 and retried successfully over IPv4. Watching only client 5xx charts can hide repeated connection failures on one DNS-advertised address.

In real logs, `$upstream_status` formatting for connection errors can vary from the example. Check the error log rather than assuming the backend returned HTTP 502 itself.

### 12.1. Re-Checking After DNS Changes

An observation workflow needs before/after baselines:

1. Save the A/AAAA record set and TTL at `T0`.
2. Record Nginx version/config: static vs. runtime `resolve`.
3. Send identical requests at steady intervals and log `$upstream_addr`.
4. Modify the record in an **authorized lab DNS**.
5. Wait through TTL/cache/`valid`, or reload if using static resolution.
6. Resend requests and compare IPs in logs, error rate, and latency.

Never treat "`dig` showed the new IP" as proof Nginx is using it. **`$upstream_addr` is direct evidence of the peers actually tried.**

**Privacy note:** request logs and queries can contain tokens, sessions, or signed URLs. Avoid logging excessive headers/cookies broadly; enforce proper retention, access controls, and masking.

## 13. Lab: Local Name Mapped to Multiple IPv4s and Reload Behavior

This lab demonstrates **static resolution** with a multi-address name and updates after reload. It does not run a DNS server; for local resolution, we use the hosts file on the **lab machine**. Because `/etc/hosts` does not represent Nginx's network DNS resolver, this lab **does not test the runtime `resolve` mechanism** in section 7.

### 13.1. Environment Prerequisites

- Linux with Nginx, Python 3, and `curl`.
- Functional `127.0.0.0/8` loopback range, e.g., able to bind `127.0.0.2`.
- Permission to edit `/etc/hosts` on a **lab machine**, never a production host.
- Ports 18080 and 19001 unused by other services.
- If your environment routes only `127.0.0.1`, substitute two reachable lab loopback/local IPs consistently.

### 13.2. Two Backends on Two Addresses, Same Port

Create content directories:

```bash
mkdir -p /tmp/nginx-dns-backend-a /tmp/nginx-dns-backend-b
printf 'backend-a-ipv4\n' > /tmp/nginx-dns-backend-a/index.html
printf 'backend-b-ipv4\n' > /tmp/nginx-dns-backend-b/index.html
```

Terminal A:

```bash
cd /tmp/nginx-dns-backend-a
python3 -m http.server 19001 --bind 127.0.0.1
```

Terminal B:

```bash
cd /tmp/nginx-dns-backend-b
python3 -m http.server 19001 --bind 127.0.0.2
```

Test directly:

```bash
curl -sS http://127.0.0.1:19001/
curl -sS http://127.0.0.2:19001/
```

Expected: `backend-a-ipv4` and `backend-b-ipv4` respectively. If `127.0.0.2` is unreachable in your lab, fix networking first; never target IPs/names you do not manage.

### 13.3. Map One Name to Two Addresses

On the **lab machine**, add equivalent entries to `/etc/hosts` using an authorized method:

```text
127.0.0.1 backend.lab.test
127.0.0.2 backend.lab.test
```

Ensure no stale/conflicting lines exist for that name. Verify:

```bash
getent ahostsv4 backend.lab.test
```

If both `127.0.0.1` and `127.0.0.2` appear, proceed. Depending on OS/NSS, multi-IP hosts behavior varies; if only one IP returns, this host lacks multi-address hosts support, so use an actual lab DNS or multi-address name system.

### 13.4. Isolated Nginx Configuration

Save the following as `/tmp/nginx-dns-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-dns-lab.pid;
error_log /tmp/nginx-dns-lab-error.log notice;

events {
    worker_connections 512;
}

http {
    log_format dns_lab
        '"$request" status=$status upstream="$upstream_addr"';

    access_log /tmp/nginx-dns-lab-access.log dns_lab;

    upstream lab_pool {
        # Name resolved at config load; resolve is not used.
        server backend.lab.test:19001;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location / {
            proxy_pass http://lab_pool;
            proxy_next_upstream error timeout;
            proxy_next_upstream_tries 2;
        }
    }
}
```

This is a standalone `main`-level config file. **Do not paste `events`/`http` into the middle of a production config.** Separate PID/log files ensure you never collide with system Nginx ports.

```bash
sudo nginx -t -c /tmp/nginx-dns-lab.conf
sudo nginx -c /tmp/nginx-dns-lab.conf
```

Send multiple requests:

```bash
for i in 1 2 3 4 5 6; do
  curl -sS http://127.0.0.1:18080/
done

tail -n 30 /tmp/nginx-dns-lab-access.log
```

If Nginx resolved both IPv4 addresses and both backends are healthy, you normally see responses from both A and B, along with matching IPs in `upstream_addr`. Do not treat exact round-robin ordering as rigid; inspect the actual logs.

### 13.5. Change Address and Reload

Once you have a baseline:

1. Modify **one lab hosts entry**, or drop one IP from the answer for `backend.lab.test`.
2. Send requests through Nginx **before reloading**; even though hosts changed, workers running static config can keep trying the previously loaded IP set.
3. Run:

```bash
sudo nginx -t -c /tmp/nginx-dns-lab.conf
sudo nginx -s reload -c /tmp/nginx-dns-lab.conf
```

4. Send requests again and inspect `$upstream_addr`. The updated IP set after reload confirms re-resolution occurred.
5. Restore `/etc/hosts` to its original state and stop the lab instance cleanly:

```bash
sudo nginx -s quit -c /tmp/nginx-dns-lab.conf
```

**Limitation:** editing hosts does not simulate real DNS TTLs. To test runtime `server ... resolve;`, use a lab DNS server whose A/AAAA records change over time, Nginx `resolver` pointing to that DNS, a supported Nginx build, and log IP tracking.

### 13.6. Optional IPv6 Lab

If your host supports IPv6 loopback, launch a third backend bound to `::1` on its own port:

```bash
python3 -m http.server 19002 --bind ::1
curl -g -6 -i 'http://[::1]:19002/'
```

Then test a literal IPv6 upstream:

```nginx
upstream ipv6_lab {
    server [::1]:19002;
}
```

Verify actual connectivity; seeing an AAAA record or `::1` does not guarantee every production network/container has end-to-end IPv6.

## 14. Common Troubleshooting Table

| Symptom | Cause to Investigate | Action |
| --- | --- | --- |
| `nginx -t` reports `host not found in upstream` | Static name cannot resolve at config load | Check DNS/NSS in Nginx's environment, name, network zone; use runtime design if needed |
| `dig` shows new IP, Nginx still hits old IP | Name resolved statically; not reloaded | Check config type; reload safely or use supported `resolve` |
| Only one of the IPs receives traffic | Nginx resolved fewer IPs than expected, another peer is marked down, or selection algorithm | Compare `getent`/DNS with `$upstream_addr`, logs, and peer states |
| IPv4 works, IPv6 fails | Missing route, firewall, backend not listening on IPv6, or bad AAAA | Check inside Nginx's namespace, `curl -6`, direct IP test |
| Intermittent 502s, client still sees some 200s | Retrying another peer after DNS/IP/TCP error | Check `$upstream_addr`, `$upstream_status`, and error log |
| `resolver` declared, yet upstream never updates | Missing `resolve` or static resolution used | Check declaration syntax and Nginx version capabilities |
| `server ... resolve;` rejected | Binary/build unsupported or missing prerequisites | Check version, docs, `zone`, and `resolver` |
| Runtime DNS frequently times out | Wrong DNS IP, UDP/TCP 53 blocked, overloaded resolver, routing fault | Test queries from Nginx's environment, check DNS server and `resolver_timeout` |
| Upstream HTTPS fails on only one IP | Inconsistent SNI/SAN/CA across IPv4/IPv6 backends | Verify certificate on each IP using the same SNI name |
| Backend sees wrong `Host` or redirects to internal name | Upstream `Host` differs from expected public/target hostname | Design `proxy_set_header Host` and canonical/redirect hosts explicitly |
| Nginx in pod resolves differently from node | Pod uses separate DNS/network namespace from host | Check inside the actual container/pod running Nginx |
| New requests still hit old system after DNS cutover | Cache TTL, keepalive connections, un-converged proxy replicas | Keep old backend up during transition window; monitor per instance |
| No IP logged in access log | Upstream variables omitted or request never hit `proxy_pass` | Enable logging on the right `server/location`; verify routing |
| DNS change causes access to unsafe target | Uncontrolled runtime target switched to private/loopback IP | Lock down DNS/egress and allowlists; never accept arbitrary client hostnames |

### 14.1. Layered Diagnostic Workflow

1. **Separate client → Nginx from Nginx → backend.** Client inability to reach Nginx is a different failure from Nginx failing to reach an upstream.
2. **Identify the effective configuration:** static name, variable `proxy_pass`, or upstream `resolve`; never infer from DNS TTL.
3. **Read real A/AAAA records:** query the DNS resolver used by Nginx/OS, checking ordering, TTL, and timestamps.
4. **Verify IPv4/IPv6 networking inside Nginx's runtime:** routes, firewalls, ports, namespaces.
5. **Inspect which IPs Nginx tried:** `$upstream_addr`, statuses, and connect times.
6. **Read the error log:** DNS failures, connection refused, network unreachable, timeouts, TLS handshake errors.
7. **Account for retries, passive health, and DNS caching:** they can mask per-peer failures behind HTTP 200.
8. **Test changes safely:** modify one record in lab DNS or reload static config and compare results.
9. **Keep a rollback path:** keep the old backend available until the new address is stably used by Nginx.

## 15. Practice Exercises and Self-Check Questions

### Exercise A — One Name, Two Addresses

DNS returns:

```text
api.internal.example.test A 10.10.1.11
api.internal.example.test A 10.10.1.12
```

Nginx has:

```nginx
upstream api_pool {
    server api.internal.example.test:9000;
}
```

**Question:** How many IPs can Nginx use? Why can you not claim every request connects only to `10.10.1.11`?

**Guided answer:** The name resolves to multiple addresses, which Nginx uses as peers; actual peers depend on what resolved at config load time. There is no basis to assume only the first A record is ever used.

### Exercise B — TTL Does Not Auto-Update a Static Upstream

Configuration:

```nginx
http {
    resolver 10.96.0.10 valid=10s;

    upstream api_pool {
        server api.internal.example.test:9000;
    }
}
```

DNS changes IP at 10:00. Nginx is not reloaded.

**Question:** Why can it keep connecting to the old IP? What must change to track DNS changes at runtime?

**Answer:** The `server` line lacks `resolve`, so static resolution keeps the IPs loaded at config load; `resolver`/`valid` alone does not activate tracking. On supported Nginx versions, add `zone`, `resolver`, and `server ... resolve;`, or use dynamic variable `proxy_pass`/managed config updates and test.

### Exercise C — Distinguishing Client `-4` from Upstream IPv4

You run:

```bash
curl -4 -i http://127.0.0.1:8080/api/health
```

and get 200. A colleague concludes Nginx definitely connects to the backend over IPv4.

**Why is this conclusion insufficient?**

**Answer:** `-4` forces **curl → Nginx** over IPv4; **Nginx → backend** is a separate connection that may use A or AAAA depending on configuration and routing. Inspect `$upstream_addr` or Nginx-side sockets.

### Exercise D — IPv6 Literal

Fix the broken line:

```nginx
server 2001:db8::11:9000;
```

**Answer:**

```nginx
server [2001:db8::11]:9000;
```

`[ ]` separates the IPv6 address from the port. The IP is a documentation address and must be replaced in real exercises.

### Exercise E — Retries Do Not Guarantee Immediate Fallback

A hostname returns two addresses: working A, and unroutable IPv6 AAAA. Nginx has:

```nginx
proxy_next_upstream error timeout;
proxy_next_upstream_tries 2;
```

**Question:** Why can you not guarantee every request tries IPv6 first and immediately falls back to IPv4? What check is meaningful?

**Answer:** Peer selection, existing connections, error states, retry limits, and the IP set Nginx holds all affect try order. Log `$upstream_addr`/`$upstream_connect_time` and error logs across many requests; fix DNS/routing instead of relying indefinitely on retries.

### Exercise F — Upstream HTTPS After DNS Cutover

After adding an AAAA record, 20% of HTTPS requests to the backend fail certificate checks. Both A and AAAA succeed at TCP connect.

**Requirement:** Propose at least four checks.

**Hint:** Test TLS per IP with identical SNI, verify SAN/issuer/CA, verify `proxy_ssl_server_name` and `proxy_ssl_name`, check HTTP `Host`, check cert deployment on the IPv6 node, check `$upstream_addr` logs, DNS convergence timing, and handshake errors per peer.

### Exercise G — Security Self-Assessment for Dynamic Targets

A team proposes:

```nginx
location /proxy {
    proxy_pass http://$arg_host;
}
```

**List at least three risks and one safer alternative design.**

**Answer:** Client input controls the connection target leading to SSRF, accessing internal hosts, metadata services, or external targets; DNS rebinding and IP churn make control fragile, and query/URI mapping can break. Replace with operator-managed backend sets, strict host/port/IP/egress controls, and explicit URL contracts; never grant clients arbitrary upstream selection.

## 16. Pre-Deployment Checklist

- [ ] Known how many A and AAAA records the upstream hostname actually has in the DNS Nginx uses.
- [ ] Confirmed IPv4/IPv6 routing, firewalls, listeners, and TLS on every candidate address.
- [ ] Distinguished client DNS, OS/container DNS, and Nginx's runtime `resolver`.
- [ ] Verified whether the upstream name resolves statically at config load or is tracked via `resolve`/variables.
- [ ] Never assumed TTL forces static configs to update; documented reload process or verified dynamic mechanism.
- [ ] Confirmed `resolver` points to a real reachable DNS server; chose `valid`/`resolver_timeout` per convergence needs.
- [ ] For `server ... resolve;`, verified version/build support, `zone`, and behavior during DNS errors.
- [ ] When IPv4-only or IPv6-only is needed, verified `ipv6=off`/`ipv4=off` support and effects on actual resolution paths.
- [ ] Ensured `proxy_next_upstream`, timeouts, and passive health avoid retry storms or duplicate state-changing requests.
- [ ] Verified upstream HTTPS uses consistent HTTP `Host`, SNI, certificate names/CAs across all IPs.
- [ ] Avoided accepting client-supplied domains as `proxy_pass` targets without SSRF protections.
- [ ] Logged `$upstream_addr`, status, and connect time to distinguish IPv4 vs. IPv6 errors.
- [ ] Tested IP changes via lab DNS or static reload and confirmed the new IP in upstream logs.
- [ ] Provided a long enough transition window so old backends stay up until all proxies converge.
- [ ] Verified `nginx -t` succeeds before reload and kept a config/DNS rollback ready.

---

### Remember

**A single upstream hostname can resolve to multiple A/AAAA IPs; Nginx can treat them as distinct connection endpoints.** IPv4 and IPv6 are not two spellings of one address: routing, listeners, firewalls, and certificates can differ, causing peer-specific intermittent failures.

**The most critical factor is resolution timing.** Static upstreams typically capture IPs at config load and **do not refresh automatically simply because a DNS TTL expires**. For runtime updates, choose a supported mechanism such as `server ... resolve;` with `zone`/`resolver` or variable-based resolution, and verify behavior on your real Nginx version.

Never infer upstream connectivity from `dig` or `curl -4/-6` hitting Nginx. Cross-check DNS answers, `$upstream_addr` logs, timeouts/retries, real connectivity tests, and controlled IP transition plans to keep reverse proxies stable.
