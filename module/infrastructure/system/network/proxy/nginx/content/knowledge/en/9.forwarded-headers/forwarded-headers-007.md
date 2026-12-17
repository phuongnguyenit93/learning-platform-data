# Restoring Client IP Using `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive`

In the **Headers and Original IP** chapter of the **NETWORK_PROXY_NGINX** module, Nginx frequently sits behind a load balancer, CDN, ingress, or another reverse proxy. In that setup, the IP address on the TCP connection to Nginx may be **the upstream proxy's IP**, not the end user's IP. Without distinguishing these two addresses accurately, access logs, rate limiting, access control, analytics, and security decisions can become skewed.

Three directives in **`ngx_http_realip_module`** let Nginx replace its active client address with an address supplied by a **trusted proxy source**:

- `set_real_ip_from`: specifies **which peers/proxies are permitted to supply** a replacement client address.
- `real_ip_header`: selects the HTTP header or PROXY protocol field used as the **replacement address source**.
- `real_ip_recursive`: controls how an address is chosen from a multi-proxy chain in a header, particularly `X-Forwarded-For`.

This is essential practical knowledge when deploying Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. Accurate client IP also impacts `allow`/`deny`, `limit_req`, `limit_conn`, logging, 403/429 troubleshooting, 502/504 error analysis, and forwarding context to backends using caching, WebSocket, or gRPC.

**Learning objectives:** After this lesson, you will be able to read a proxy chain, configure a narrow trust boundary, explain the difference when enabling/disabling `real_ip_recursive`, inspect `$remote_addr` and `$realip_remote_addr`, test header anti-spoofing, and recognize when PROXY protocol is needed instead of HTTP headers.

## 1. Why Does Nginx See an IP Other Than the User's?

When a client connects **directly** to Nginx, the TCP connection's peer address is usually the client's source IP, or the nearest NAT address if network address translation is present. Nginx can record this address using `$remote_addr`.

With an intermediate proxy:

```mermaid
flowchart LR
    C["Browser<br/>198.51.100.42"] --> E["Load balancer<br/>10.20.0.10"]
    E --> N["Nginx<br/>10.20.0.20"]
    N --> A["Backend<br/>10.20.0.30"]
```

In this flow:

- **Public client (illustrative):** `198.51.100.42`.
- **Nginx's direct peer:** `10.20.0.10`, the load balancer.
- **Backend** may only see connections coming from Nginx, not the browser.

If the load balancer forwards HTTP and adds:

```http
X-Forwarded-For: 198.51.100.42
```

Nginx gains a **value declared in an HTTP header**. However, a header is merely data; only when you are certain it arrived through a trusted proxy and was properly generated/handled should Nginx adopt it as the client address.

Addresses `198.51.100.0/24` and `203.0.113.0/24` used here are documentation ranges; `10.20.0.0/24` illustrates an internal network. Never copy them as allowlists into real environments with different topologies.

### 1.1. Three concepts that must be kept distinct

| Concept | Example | Nature |
|---|---|---|
| End-user IP per proxy chain | `198.51.100.42` | Network identity relayed by proxy infrastructure, trustworthy only under verification policy |
| TCP peer IP connecting to Nginx | `10.20.0.10` | Address observed by the kernel on the active connection |
| Backend IP | `10.20.0.30` | Server receiving the request after `proxy_pass` |

**NAT, VPNs, and client-side proxies** can make the “client IP” simply a shared public address. Real IP cannot independently discover a device's private address behind NAT without a trusted source supplying it.

### 1.2. Headers are not authentication proof

Any client can send:

```http
X-Forwarded-For: 203.0.113.77
X-Real-IP: 203.0.113.77
```

Therefore, **never** default to treating `$http_x_forwarded_for` or `$http_x_real_ip` as the real IP for security policies. Define a list of trusted proxies using `set_real_ip_from` and verify how the first proxy handles client-sent headers.

## 2. Which Module Owns These Directives and Where Do They Belong?

`set_real_ip_from`, `real_ip_header`, and `real_ip_recursive` belong to **`ngx_http_realip_module`**, an HTTP module not always compiled in by default. In common Nginx source builds, this module is enabled with an option such as:

```text
--with-http_realip_module
```

Check the exact binary you are actually running:

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -V 2>&1 | grep -- '--with-http_realip_module'
```

If `nginx -t` reports `unknown directive "set_real_ip_from"`, inspect the exact binary, version, and compiled modules. Different packages/builds ship different module lists. `grep` merely filters output; read the full `nginx -V` before drawing conclusions.

Valid contexts for these directives:

| Directive | HTTP contexts | Default value or meaning |
|---|---|---|
| `set_real_ip_from` | `http`, `server`, `location` | Declares trusted peers/sources |
| `real_ip_header` | `http`, `server`, `location` | Defaults to `X-Real-IP` |
| `real_ip_recursive` | `http`, `server`, `location` | Defaults to `off` |

**Do not place** HTTP realip directives inside `events`, HTTP `upstream`, or the `stream` context. Nginx `stream` has its own module and directives for different scenarios; HTTP configs below cannot be assumed to apply automatically to TCP/UDP stream proxies.

## 3. `set_real_ip_from`: Specifying Who Is Trusted

Syntax:

```nginx
set_real_ip_from address | CIDR | unix:;
```

You can declare multiple lines to specify multiple peers or address ranges:

```nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;
    # Or a truly narrow CIDR containing only proxies you manage:
    # set_real_ip_from 10.20.0.0/28;
}
```

Common forms:

- An IPv4 address, e.g. `10.20.0.10`.
- An IPv4 CIDR, e.g. `10.20.0.0/28`.
- An IPv6 address or CIDR, e.g. `2001:db8:10::1` or `2001:db8:10::/64` (illustrative addresses).
- `unix:`, when trusting appropriate Unix-domain socket connections; unrelated to normal Internet HTTP.
- In supporting versions, hostnames can be used, though DNS-backed address management and dynamic proxy lists require separate evaluation. Prefer explicitly managed IP/CIDR lists for security policies.

### 3.1. This directive trusts **peers/proxies**, not client access permissions

A dangerous misconception is confusing `set_real_ip_from` with `allow`/`deny`:

```nginx
# Illustrates ONLY a trust boundary, NOT a user allow-list:
set_real_ip_from 10.20.0.10;
```

This means: if **a connection to Nginx arrives from peer `10.20.0.10`**, Nginx is allowed to use address information from the source configured in `real_ip_header`.

It does **not** mean only host `10.20.0.10` is permitted to visit the website. Deciding which clients may access a site can use `allow`/`deny`, WAF, `auth_request`, mTLS, firewalls, or application logic, depending on requirements.

### 3.2. Never trust all public IPs

Especially dangerous configuration if Nginx can accept direct connections:

```nginx
# DO NOT use as a default configuration in public environments:
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
real_ip_header X-Forwarded-For;
```

Those two CIDRs trust all IPv4/IPv6 addresses. A directly connecting client can send a forged `X-Forwarded-For` and manipulate `$remote_addr`. Consequences can include:

- Recording false IPs in access logs.
- Bypassing IP-based rate limits or exhausting quotas for someone else's IP.
- Affecting IP-based `allow`/`deny` rules.
- Corrupting incident investigations and security reports.

**Rule:** Trust only **the addresses of proxies actually authorized to send traffic to Nginx**, paired with firewalls/network policies to block unwanted direct access.

### 3.3. The first proxy must sanitize client headers

Suppose the architecture is CDN → load balancer → Nginx. If the CDN accepts a client-supplied `X-Forwarded-For` header without properly normalizing/appending the observed address, the chain reaching Nginx can carry forged data.

A secure design must verify:

1. Does the edge proxy record the peer IP it genuinely observes?
2. Are client-supplied headers **stripped, overwritten, or separated** from proxy-generated values?
3. Does the next proxy append the preceding hop's address per convention?
4. Does Nginx trust only controlled proxies that genuinely sit on the path?

Never rely solely on an IP residing in private network `10.0.0.0/8`: private ranges may host untrusted workloads or machines that are not load balancers.

## 4. `real_ip_header`: Where Does Nginx Pull the IP From?

Syntax:

```nginx
real_ip_header field | X-Real-IP | X-Forwarded-For | proxy_protocol;
```

Common values:

| Value | Data type | When to use |
|---|---|---|
| `X-Real-IP` | HTTP header typically holding one address | Upstream proxy sets an exact value, e.g. an ingress |
| `X-Forwarded-For` | HTTP header that may hold a comma-separated IP chain | One or more HTTP proxy hops exist |
| `proxy_protocol` | Address from transport-layer PROXY protocol metadata | Load balancer sends PROXY protocol and Nginx listener enables it |

**Default is `real_ip_header X-Real-IP`.** If your infrastructure sends `X-Forwarded-For` without `X-Real-IP`, explicitly select the right source:

```nginx
real_ip_header X-Forwarded-For;
```

`real_ip_header` cannot automatically guess which header is more accurate. Choose based on the actual reverse proxy/load balancer contract.

### 4.1. `X-Real-IP` and `X-Forwarded-For` differ

- `X-Real-IP` typically holds **one IP** assigned by the nearest proxy.
- `X-Forwarded-For` typically is **a list of multiple IPs**, reflecting the proxy chain appended left-to-right.
- Both are HTTP headers that clients can craft unless handled by trusted proxy layers.

Example:

```http
X-Real-IP: 198.51.100.42
X-Forwarded-For: 198.51.100.42, 10.20.0.10
```

When using `real_ip_header X-Real-IP`, `real_ip_recursive` has no effect on selecting an element from an XFF list because the selected source is not XFF.

When choosing XFF, understand how the list is parsed and configure `real_ip_recursive` appropriately.

### 4.2. The RFC `Forwarded` header does not drop-in replace XFF

Alongside those two common headers, there is the standardized `Forwarded` header formatted like:

```http
Forwarded: for=198.51.100.42;proto=https;host=app.example.test
```

This uses a structured syntax distinct from a single IP address. Never assume `real_ip_header Forwarded;` will parse RFC `for=...` parameters like an `X-Forwarded-For` parser. If infrastructure uses `Forwarded`, use a dedicated extraction and verification mechanism rather than mechanically copying the header name.

`X-Forwarded-Proto` describes the original scheme and `X-Forwarded-Host` describes the original host; **neither is an IP address source** for `real_ip_header`.

## 5. `real_ip_recursive`: Selecting an Address Across Multiple Hops

This is the most frequently misunderstood setting.

Syntax:

```nginx
real_ip_recursive on;
real_ip_recursive off;
```

The default is `off`.

Per the HTTP realip module's behavior when the connecting peer is trusted:

- With `off`, Nginx typically replaces the client IP with **the last address in the selected header field**.
- With `on`, Nginx walks the list and picks **the last untrusted address** counting from the right, skipping trusted hops trailing behind it.

In other words, `on` helps when `X-Forwarded-For` contains multiple proxies, **only when the `set_real_ip_from` list accurately reflects the trust boundary**.

### 5.1. Single-hop example

```text
Client 198.51.100.42
    |
    v
LB 10.20.0.10
    |
    v
Nginx 10.20.0.20
```

Nginx receives a connection from `10.20.0.10` with header:

```http
X-Forwarded-For: 198.51.100.42
```

Configuration:

```nginx
set_real_ip_from 10.20.0.10;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

After valid processing, `$remote_addr` reflects `198.51.100.42`. With just a single IP in the header, `off` and `on` generally yield the same result.

### 5.2. Two trusted hops example

Consider the flow:

```text
Client: 198.51.100.42
    |
    v
Proxy A: 10.20.0.10
    |
    v
Proxy B: 10.20.0.11
    |
    v
Nginx
```

Nginx's TCP peer is `10.20.0.11`. XFF:

```http
X-Forwarded-For: 198.51.100.42, 10.20.0.10
```

Configuration:

```nginx
set_real_ip_from 10.20.0.10;
set_real_ip_from 10.20.0.11;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

Explanation with `on`:

1. Nginx verifies peer `10.20.0.11` is a trusted source.
2. Walking from the **right** of XFF: `10.20.0.10` is trusted, so it is skipped.
3. The next address to the left, `198.51.100.42`, is **not** in the trusted list.
4. Nginx selects `198.51.100.42` as `$remote_addr`.

With the same chain and `real_ip_recursive off;`, Nginx typically picks **the last element `10.20.0.10`** as the replacement IP. Logged IPs and address-based rules would remain tied to a proxy rather than the client.

### 5.3. Comparison table for `off` vs. `on`

Assume Nginx's peer is always `10.20.0.11`, trusted addresses are `10.20.0.10` and `10.20.0.11`, and the source is `X-Forwarded-For`:

| XFF header sent by trusted peer | `recursive off` | `recursive on` | Interpretation |
|---|---|---|---|
| `198.51.100.42` | `198.51.100.42` | `198.51.100.42` | Single address |
| `198.51.100.42, 10.20.0.10` | `10.20.0.10` | `198.51.100.42` | Skips Proxy A when recursive is on |
| `198.51.100.42, 203.0.113.9` | `203.0.113.9` | `203.0.113.9` | Last element is untrusted; stops there |
| `198.51.100.42, 10.20.0.10, 10.20.0.11` | `10.20.0.11` | `198.51.100.42` | Skips trailing trusted proxies |

This table holds only when peer and headers match the stated assumptions. If the direct peer is **not** in `set_real_ip_from`, Nginx should not accept headers declared by that peer to replace the client address.

**Do not infer that `recursive on` always selects the first XFF element.** It picks the **last untrusted element from the right** after the sequence of trusted hops. If an untrusted proxy sits immediately to the right of another address, Nginx cannot trust that the address to the left of that proxy came from the real client.

### 5.4. Risk of mistakenly trusting a network range

Configuration:

```nginx
set_real_ip_from 10.0.0.0/8;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

can be overly broad if `10.0.0.0/8` also contains workloads controlled by multiple parties. Any host inside that zone able to reach the Nginx listener could supply forged addresses.

The solution is maintaining **narrow CIDRs, exact proxy IP lists, and network restrictions**, rather than treating the entire private address space as one undifferentiated trust zone.

## 6. Minimal, Topology-Safe HTTP Realip Configuration

Suppose Nginx accepts HTTP solely from a trusted load balancer `10.20.0.10`. The load balancer is the only component permitted to send requests to Nginx's internal port `8080` and guarantees accurate `X-Forwarded-For` generation.

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    # Trust only the LB peer that can genuinely connect directly to Nginx.
    set_real_ip_from 10.20.0.10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format client_trace
        '$remote_addr peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        '"$request" $status';

    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        access_log /var/log/nginx/client-trace.log client_trace;

        location = /health {
            default_type text/plain;
            return 200 "OK\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;

            # XFF chosen per trusted forwarding policy;
            # see Section 9 before using across multiple hops.
            proxy_set_header X-Forwarded-For $remote_addr;

            proxy_pass http://app_backend;
        }
    }
}
```

This example assumes the exact network conditions described; port `8080` **must not be open to arbitrary clients**. IPs, hostnames, and log paths are illustrative samples. If Nginx runs inside containers, Kubernetes, or behind NAT, **the actual peer address** may differ from `10.20.0.10`. Observe and confirm before populating `set_real_ip_from`.

In the example, Nginx uses the restored address for `X-Real-IP` and **explicitly recreates a single-address XFF** when sending to the backend. This fits when the backend only needs the Nginx-verified client IP; if full proxy history must be preserved, forwarding-header rules must be designed separately and trusted per hop.

### 6.1. Configure at `http` or per `server`?

Realip directives are valid in `http`, HTTP `server`, and `location`. Declaring at `http` fits when **all virtual hosts share the same topology and trusted proxies**. If virtual hosts receive requests from different load balancers, narrower scoping may be required.

Be mindful of configuration inheritance across levels. Never assume `set_real_ip_from` lines in `location` automatically accumulate with all lines in `http` in every case. When overriding at a child level, verify the effective trust list and test each virtual host/route.

### 6.2. Do not enable realip without a trusted proxy source

If Nginx is a **direct edge server** facing Internet clients, `$remote_addr` is already the real peer IP Nginx observes. Configuring `set_real_ip_from` is unnecessary and risky if you accidentally trust client IPs.

A prerequisite for realip is having a genuinely controlled intermediate hop and a sufficiently trusted network/channel conveying client IP info.

## 7. Inspection Variables: Before and After Restoration

### 7.1. `$remote_addr`

`$remote_addr` is the current client address as determined by Nginx. When the HTTP realip module accepts info from a trusted peer, this variable reflects **the replaced address**.

Many directives and expressions use `$remote_addr` directly or via derived variables, for example:

```nginx
access_log /var/log/nginx/access.log;
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
proxy_set_header X-Real-IP $remote_addr;
```

Remember `$binary_remote_addr` tracks Nginx's active client address, so realip affects IP-based rate-limit key grouping. Still, verify configuration scope and processing phase order so you do not conflate custom modules.

### 7.2. `$realip_remote_addr`

`$realip_remote_addr` holds **the original peer address before HTTP realip replacement**, useful for knowing which proxy actually forwarded the request.

Illustrative log example:

```text
198.51.100.42 peer=10.20.0.10 xff="198.51.100.42" "GET /api/items HTTP/1.1" 200
```

This line means:

- `$remote_addr`: `198.51.100.42` (restored address).
- `$realip_remote_addr`: `10.20.0.10` (initial TCP peer).
- `$http_x_forwarded_for`: XFF header content sent to Nginx.

If realip did not replace the address, `$realip_remote_addr` may be empty/unset; do not assume it always holds the load balancer IP for every request. `$realip_remote_addr`/`$realip_remote_port` are available in Nginx versions supporting the corresponding realip features.

### 7.3. `$http_x_forwarded_for` is raw header data

`$http_x_forwarded_for` reads the HTTP request's XFF content; **it is not a trusted address by itself**. It can contain multiple entries, edge spoofing by clients, or malformed formatting.

Example:

```http
X-Forwarded-For: 203.0.113.77, 198.51.100.42, 10.20.0.10
```

If you only inspect this header and take the leftmost IP, you risk trusting `203.0.113.77` intentionally injected by the client. Trust-boundary logic must run before using an IP for access control.

### 7.4. `$proxy_add_x_forwarded_for` is not an IP verification step

`$proxy_add_x_forwarded_for` builds a new XFF string by **appending `$remote_addr` to the current XFF header**, or using `$remote_addr` if no header is present. Once realip has updated `$remote_addr`, this variable may append the restored client address at the end of the chain; it does not strip forged IPs.

Example with an Nginx hop behind a load balancer:

```text
Received XFF:            198.51.100.42
remote_addr after realip: 198.51.100.42
XFF using proxy_add:     198.51.100.42, 198.51.100.42
```

This need not immediately cause an error, yet **never assume** `$proxy_add_x_forwarded_for` produces a normalized or spoof-free hop chain. The backend must understand the system's forwarding contract. When only the verified address is needed:

```nginx
proxy_set_header X-Forwarded-For $remote_addr;
```

can be an intentional choice at a trust boundary. If the full hop chain must be stored, design and test per-proxy append logic, noting header overwriting at the edge for client input.

## 8. PROXY Protocol: When XFF Headers Are Not Used

Some load balancers transmit client metadata using the **PROXY protocol** at the start of the TCP connection rather than HTTP headers. The configuration differs accordingly:

```nginx
http {
    set_real_ip_from 10.20.0.10;
    real_ip_header proxy_protocol;

    server {
        listen 8080 proxy_protocol;
        server_name app.example.test;

        location / {
            return 200 "client=$remote_addr peer=$realip_remote_addr\n";
        }
    }
}
```

Requirements:

1. The load balancer genuinely sends PROXY protocol in a version Nginx supports.
2. The listener includes `listen ... proxy_protocol` to parse the connection preface.
3. `real_ip_header proxy_protocol;` pulls client info from the parsed metadata.
4. `set_real_ip_from` restricts which peers are trusted to supply replacement addresses.
5. Firewalls/network policies prevent arbitrary clients from connecting to a listener requiring PROXY protocol.

**Do not** add `listen 8080 proxy_protocol;` if the upstream sends plain HTTP/1.1. Nginx will wait for the PROXY protocol preamble and reject requests immediately. Conversely, if the proxy truly sends PROXY protocol while Nginx lacks the matching listener parameter, initial connection bytes will fail HTTP parsing.

`real_ip_recursive` mainly applies when walking XFF chains; do not treat it as a tool for “traversing multiple IPs” in PROXY protocol.

### 8.1. Distinguishing the three sources

| Source | Transport layer | Example | Related configuration |
|---|---|---|---|
| `X-Real-IP` | HTTP header | `X-Real-IP: 198.51.100.42` | `real_ip_header X-Real-IP;` |
| `X-Forwarded-For` | HTTP header | `X-Forwarded-For: 198.51.100.42, 10.20.0.10` | `real_ip_header X-Forwarded-For;` + suitable recursive |
| PROXY protocol | Start of TCP connection metadata | PROXY v1/v2 from LB | `listen ... proxy_protocol;` + `real_ip_header proxy_protocol;` |

Pick the source based on **how the LB/ingress actually operates**, not on wishful Nginx configuration.

## 9. Forwarding the Verified Address to the Backend

After Nginx restores the client address, the backend typically needs that IP for logging, anomaly detection, or application policies.

A clear pattern:

```nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://127.0.0.1:9000;
}
```

Explanation:

- `X-Real-IP` passes one active client address to the backend.
- `X-Forwarded-For` in this example is **rewritten to one address** resolved via realip to avoid forwarding an unverified chain.
- `X-Forwarded-Proto` describes the scheme **Nginx sees on its incoming connection**.

If HTTPS terminates at a proxy in front of Nginx, `$scheme` may be `http` even though the browser accessed `https://...`. In that case, you need a mechanism passing trusted original scheme metadata from the upstream proxy; do not directly reuse arbitrary client-sent `X-Forwarded-Proto` headers without normalization.

### 9.1. Do not forward raw headers as “verified IPs”

Avoid writing:

```nginx
# Do not use as a trusted IP source if header is unverified:
proxy_set_header X-Real-IP $http_x_forwarded_for;
```

XFF can be **a list**, not a single IP, and may contain client-spoofed segments. The backend should receive `$remote_addr` after proper realip setup, or enforce its own fully verified multi-hop trust model.

### 9.2. Impact on load balancing and sessions

If the backend logs the proxy address instead of the client's, IP statistics will be skewed; however, fixing realip does not alter upstream session affinity or automatically share sessions across backends in `upstream`.

For distribution algorithms or limiters keyed by IP, changing `$remote_addr` can noticeably alter request grouping. For instance, a system previously seeing every request from one load balancer IP will split into distinct IP buckets once realip is enabled. Test before enforcing new limits in production.

### 9.3. WebSocket and gRPC

WebSockets begin with an HTTP handshake; restoring the client IP on the initial HTTP request aids logging and access control before upgrading. Realip does not handle WebSocket frames itself or replace `Upgrade`/`Connection` headers.

For gRPC, distinguish `grpc_pass` and appropriate protocol/metadata modules. Do not assume `proxy_set_header` in HTTP proxy examples applies identically to gRPC. Client IP trust-boundary principles still must be designed at the appropriate request-receiving layer.

## 10. Lab: Seeing the Difference Between `real_ip_recursive on/off`

You can simulate trusted proxies in a **test instance bound solely to loopback**. In the lab, the local machine is allowed to simulate XFF to observe the algorithm; **doing so intentionally makes a lab less secure than production if exposed to external clients**.

### 10.1. Standalone configuration for the lab

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    # Lab-only on loopback.
    set_real_ip_from 127.0.0.1;

    # Simulate an internal proxy hop in the header chain.
    set_real_ip_from 10.20.0.10;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format realip_lab
        'client=$remote_addr peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        '"$request" $status';

    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        default_type text/plain;

        access_log /var/log/nginx/realip-lab.log realip_lab;

        location = /whoami {
            return 200
                "client=$remote_addr\n"
                "peer=$realip_remote_addr\n"
                "xff=$http_x_forwarded_for\n";
        }

        location / {
            return 404;
        }
    }
}
```

This is **a complete standalone config file**, not a fragment to paste into another Nginx's `http` block. Log directories and write permissions must exist/be valid; if the lab environment lacks `/var/log/nginx`, substitute a valid log path you control. Port 18080 must be free.

Suppose the file is saved at `/opt/lab/nginx-realip.conf`:

```bash
nginx -t -c /opt/lab/nginx-realip.conf
```

`nginx -t` only validates; it **does not start the instance**. To test with `curl`, load the config in an isolated test instance, avoiding prefix/PID/log/port conflicts with any running Nginx.

### 10.2. Sending XFF chains

Once the lab Nginx is listening:

```bash
# Single client address.
curl -i -H 'X-Forwarded-For: 198.51.100.42' \
  http://127.0.0.1:18080/whoami

# Simulated client and one trusted proxy in the chain.
curl -i -H 'X-Forwarded-For: 198.51.100.42, 10.20.0.10' \
  http://127.0.0.1:18080/whoami

# Untrusted address sitting on the right.
curl -i -H 'X-Forwarded-For: 198.51.100.42, 203.0.113.9' \
  http://127.0.0.1:18080/whoami
```

With `real_ip_recursive on`:

| XFF header | Expected `client` in response | Expected `peer` |
|---|---|---|
| `198.51.100.42` | `198.51.100.42` | `127.0.0.1` |
| `198.51.100.42, 10.20.0.10` | `198.51.100.42` | `127.0.0.1` |
| `198.51.100.42, 203.0.113.9` | `203.0.113.9` | `127.0.0.1` |

In the lab, because peer `127.0.0.1` is trusted, headers created by `curl` are allowed to determine `client`. This **only illustrates how the algorithm works** and does not prove the sent value is a real user.

### 10.3. Switch to `off` to compare

Change:

```nginx
real_ip_recursive off;
```

Run `nginx -t`, reload the exact lab instance, and re-run the second request:

```bash
curl -i -H 'X-Forwarded-For: 198.51.100.42, 10.20.0.10' \
  http://127.0.0.1:18080/whoami
```

With `off`, `client` typically switches to `10.20.0.10` (the last address in the header) instead of `198.51.100.42`.

Switch back to `on` if your real deployment relies on skipping trusted proxy chains. However, never choose `on` just to get a client-looking number: verify the trusted peer list and header generation rules.

### 10.4. Testing anti-spoofing at the boundary

In production, try sending a request directly to Nginx **from a peer not listed in `set_real_ip_from`** (only when safe testing is authorized without disrupting service):

```bash
curl -i -H 'X-Forwarded-For: 203.0.113.77' \
  http://<reachable-nginx-address>:8080/whoami
```

This is purely a **command template**—replace `<reachable-nginx-address>` with the real address; the `/whoami` endpoint should exist only in controlled labs.

Expectation: untrusted peers **cannot arbitrarily replace `$remote_addr`** merely via XFF. If tests show otherwise, audit `set_real_ip_from`, intermediate proxies/NATs, and ingress configs.

## 11. Access Control and IP-Based Limits After Realip

### 11.1. `allow` and `deny`

Example permitting only a specific admin address to call `/admin/` endpoints proxied to an application:

```nginx
location /admin/ {
    allow 198.51.100.42;
    deny all;

    proxy_pass http://127.0.0.1:9000;
}
```

The address is illustrative. If Nginx sits behind an LB, ensure **realip is placed at the right HTTP level** before using IP for access control. In this model, access-module rules evaluate along the access phase before the proxy handler produces content; the backend must still enforce proper authentication/authorization. Never rely solely on IP for critical admin functions.

**Pitfall to avoid:** `return` belongs to the rewrite phase and can terminate the request **before** Nginx executes access-module checks. Consequently, you cannot prove an endpoint is protected by pairing `allow`/`deny` with `return 200` inside a location and seeing a 200 response. Test both permitted and denied clients against the real operational content handler.

### 11.2. `limit_req_zone` and `$binary_remote_addr`

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;

    server {
        listen 8080;

        location /api/ {
            limit_req zone=per_client burst=20 nodelay;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

When realip is not properly enabled, **all clients can get hashed into the same load balancer key**, causing false throttling. When realip is right, the key reflects the restored client address, making limits more meaningful. Still, NAT causes multiple users to share one public IP; IP-based grouping can still trigger false positives.

Do not enforce aggressive rate limits before testing topology, IPv4/IPv6, real load, and shared-NAT scenarios.

### 11.3. Logging for observability and auditing

A log format should report both the restored IP and the peer IP that sent the request:

```nginx
http {
    log_format upstream_trace
        'client=$remote_addr '
        'peer=$realip_remote_addr '
        'xff="$http_x_forwarded_for" '
        'host="$host" request="$request" '
        'status=$status upstream="$upstream_addr"';

    access_log /var/log/nginx/upstream-trace.log upstream_trace;
}
```

`$http_x_forwarded_for` can contain user-controlled data; for long-term logging, account for recording personal addresses, retention regulations, and sensitive info. Use controlled verbose logging during incident investigation rather than copying arbitrary strings into security analytics and treating every value as verified.

## 12. Common Error Scenarios

| Symptom | Cause to check | Investigation steps |
|---|---|---|
| Access logs only show load balancer IP | Realip not enabled, wrong peer trust, missing header or wrong source | `nginx -V`, peer logs, actual headers |
| `$remote_addr` is an intermediate proxy, not client | `real_ip_recursive off` or missing trusted hop in list | Read XFF right-to-left, check `set_real_ip_from` |
| `$remote_addr` changes per client-crafted header | Trusted CIDR too broad or direct access unblocked | Test spoofing from untrusted peer, check firewall |
| Nginx reports `unknown directive "real_ip_header"` | Realip module missing or wrong binary | `nginx -V` and running executable path |
| `X-Real-IP` right yet not restored | `real_ip_header` set to XFF or peer not trusted | Check directive and exact TCP peer |
| XFF has multiple IPs yet Nginx picks weird value | Proxy writes/appends wrongly, recursive differs from assumption | Inspect full chain and trust set |
| `$realip_remote_addr` empty | No realip replacement occurred on that request or variable unavailable | Check version/module and peer |
| Backend sees duplicated IP in XFF | Using `$proxy_add_x_forwarded_for` after realip changed `$remote_addr` | Compare XFF at each hop |
| `limit_req` unexpectedly throws many 429s | Keys differ pre/post realip, shared NAT IP, or rate too low | Log `$remote_addr` and key/rate |
| `allow`/`deny` behaves unexpectedly | Wrong realip or content handler/phases skip policy | Test real route, auth, and access module |
| Nginx rejects HTTP after enabling `proxy_protocol` | Listener expects PROXY protocol while LB sends plain HTTP | Verify both ends of the connection |
| IPv6 client mishandled | Missing IPv6 trusted peer or address differs from topology | Log socket peer, check IPv6 CIDR |
| Client IP right yet HTTPS logged as HTTP | TLS termination at proxy before Nginx | Check `$scheme` and trusted forwarding protocol |

### 12.1. Realip does not fix backend connectivity

If Nginx received an HTTP request and returned 502/504, continue checking `proxy_pass`, DNS, backend port, timeouts, upstream TLS, and backend responses. Restoring client IP only clarifies source addressing/telemetry and can alter policy keys; it will not revive a stopped backend.

### 12.2. Seeing XFF does not mean realip worked

A system can return responses for requests carrying valid XFF while `$remote_addr` remains the load balancer because:

- The peer did not match `set_real_ip_from`.
- The configured header is `X-Real-IP` rather than `X-Forwarded-For`.
- An ingress renamed or stripped the header.
- The request hit a different Nginx instance than the one modified.
- A `server`/`location` block overrode parent-level realip settings.

To verify, log `$remote_addr`, `$realip_remote_addr`, and raw headers simultaneously in a controlled environment.

## 13. Security and Privacy Principles

IP restoration can affect security decisions, so keep boundaries clear:

1. **Trust the peer, not the header alone.** Never accept addresses from arbitrary clients capable of crafting XFF.
2. **Restrict trusted networks.** Use narrow IPs/CIDRs of real proxies; protect listeners via network/firewalls.
3. **Normalize at the edge.** Edge proxies must handle client-supplied IP headers; internal proxies append under an explicit contract.
4. **Do not mix sources.** PROXY protocol, XFF, X-Real-IP, and RFC Forwarded differ in provenance and syntax.
5. **Understand recursive.** `on` does not mean always taking the first address; it picks the last untrusted address from right to left.
6. **Do not treat IP as user identity.** Multiple users can share NAT/VPNs, and IPs change; critical access requires auth.
7. **Protect logs.** IPs and XFF may be personal data; enforce retention/access policies.
8. **Test abnormal requests.** Try forged headers, missing headers, multi-hop chains, and IPv4/IPv6 variants.
9. **Track topology changes.** When changing CDNs/LBs, IP pools, network namespaces, or ingresses, re-audit `set_real_ip_from`.
10. **Do not treat `nginx -t` as a complete security check.** It verifies syntax, not whether upstream headers are built properly or trust boundaries are safe.

## 14. Applied Exercises

### Exercise 1. Identify which IP is peer and which is client

System:

```text
Client: 198.51.100.77
  → CDN: 10.30.0.5
  → LB: 10.30.0.6
  → Nginx
```

XFF arriving at Nginx:

```http
X-Forwarded-For: 198.51.100.77, 10.30.0.5
```

Question: What are the TCP peer and the client IP you want to restore?

**Answer:** TCP peer is `10.30.0.6`; client IP per the proxy chain is `198.51.100.77`, **provided** CDN/LB and XFF are managed reliably. With `set_real_ip_from` for `10.30.0.5` and `10.30.0.6` alongside `real_ip_recursive on`, Nginx can select `198.51.100.77`.

### Exercise 2. Compare `on` and `off`

Trusted peer: `10.20.0.11`. XFF is `198.51.100.42, 10.20.0.10`. Both proxies `10.20.0.10` and `10.20.0.11` are trusted.

**Answer:** `real_ip_recursive off` selects the last element `10.20.0.10`; `on` skips that proxy and selects `198.51.100.42`.

### Exercise 3. Last address is untrusted

XFF: `198.51.100.42, 203.0.113.9`; Nginx's TCP peer is trusted; `203.0.113.9` is not in the trusted proxy list.

**Answer:** With `real_ip_recursive on`, the result will be `203.0.113.9`, **not** `198.51.100.42` by default. Data to the left of an untrusted hop cannot be promoted to a trusted source.

### Exercise 4. Why is `0.0.0.0/0` dangerous?

```nginx
set_real_ip_from 0.0.0.0/0;
real_ip_header X-Forwarded-For;
```

**Answer:** Every IPv4 peer is trusted. If a client connects directly, it can send an arbitrary XFF address causing an inaccurate restored IP, impacting logs and IP-based policies.

### Exercise 5. Broken PROXY protocol

Nginx uses:

```nginx
listen 8080 proxy_protocol;
real_ip_header proxy_protocol;
```

However, the load balancer only sends plain HTTP. What is the issue?

**Answer:** Both sides disagree on the protocol at TCP connection start. Nginx expects a PROXY protocol header, so plain HTTP requests may be rejected. Enable PROXY protocol on the load balancer and restrict peers, or remove PROXY protocol config and use HTTP headers matching the topology.

### Exercise 6. Backend receives duplicate XFF

Request arrives at Nginx with:

```http
X-Forwarded-For: 198.51.100.42
```

After realip, `$remote_addr` is `198.51.100.42`. If you use:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

what might the backend see?

**Answer:** It may see `198.51.100.42, 198.51.100.42` because the variable appends `$remote_addr` to the existing header. Design an explicit forwarding-header contract instead of treating this variable as an anti-spoofing step.

### Exercise 7. Mass rate-limit blocking

Before realip, all requests coming through the LB have `$remote_addr=10.20.0.10`. Users report frequent 429 errors.

**Answer:** If `limit_req_zone` uses `$binary_remote_addr`, all requests share the single LB key and quota. Restoring client IPs from trusted sources separates keys better, though users behind the same NAT may still share an IP and require policy tuning.

### Exercise 8. Choosing XFF vs. X-Real-IP source

A controlled ingress **overwrote `X-Real-IP`** with the client peer IP it observed, whereas `X-Forwarded-For` may contain a chain from other hops.

**Answer:** Pick the source based on the ingress contract and network boundaries. If only the ingress-guaranteed value is needed, `real_ip_header X-Real-IP` may be simpler. If multiple hops must be parsed, use XFF with appropriate trusted chains/recursion. Never assume both headers carry equal trust by default.

## 15. Production Deployment Checklist

Before changing realip in a production Nginx serving an application, verify each item in turn:

- [ ] Drawn the **client → CDN/WAF/LB → Nginx → backend** path.
- [ ] Identified the **actual TCP peer** seen by Nginx in each environment/container/node.
- [ ] Declared only IPs/CIDRs of **trusted reverse proxies**, without habitually trusting broad networks.
- [ ] Confirmed whether upstream emits `X-Real-IP`, `X-Forwarded-For`, or PROXY protocol; never mix arbitrarily.
- [ ] For multi-hop XFF, verified the chain accuracy and edge append/overwrite rules.
- [ ] Selected `real_ip_recursive` matching the hop count and trusted proxy list.
- [ ] Prevented arbitrary clients from reaching listeners trusting PROXY protocol or proxy headers.
- [ ] Tested requests from **untrusted** peers carrying forged XFF, confirming addresses do not change.
- [ ] Logged and cross-checked `$remote_addr`, `$realip_remote_addr`, and XFF in a safe environment.
- [ ] Tested `allow`/`deny`, `limit_req`, `limit_conn`, WAF, and IP policies after the change.
- [ ] Confirmed headers sent to the backend contain no forged data outside the chosen trust contract.
- [ ] Established a plan to update trusted IPs when CDN/LB providers rotate ranges.
- [ ] Ran `nginx -t`, confirmed the right instance, tested real HTTP/HTTPS traffic, and monitored after reload.

## 16. Summary

Three realip directives solve three parts of one problem:

- `set_real_ip_from` answers **“which proxies do I trust?”**.
- `real_ip_header` answers **“which field supplies the address?”**.
- `real_ip_recursive` answers **“if there is a multi-proxy chain, which address is chosen?”**.

When properly configured for the topology, `$remote_addr` reflects the restored client address, while `$realip_remote_addr` lets you inspect the initial peer. This improves logging, error analysis, access control, and IP-based limits in a reverse proxy. Yet **trust does not come from a header's name**: it comes from controlling proxy hops, networking, header generation, and anti-spoofing tests.

## References

- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [NGINX — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [NGINX — ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html)
- [NGINX — PROXY protocol](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)
