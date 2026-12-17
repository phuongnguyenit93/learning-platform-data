# Accepting PROXY Protocol from a Trusted Load Balancer

## 1. Problem: Nginx Sees the Load Balancer IP Instead of the Client IP

A system deploys Nginx behind a TCP load balancer with the path:

~~~mermaid
flowchart LR
    C["Client\n198.51.100.24"] -->|"TCP/TLS"| L["Load balancer\n10.0.1.10"]
    L -->|"TCP to 10.0.1.20:8443"| N["Nginx\n10.0.1.20"]
    N -->|"proxy_pass"| A["Application\n127.0.0.1:3000"]
~~~

When the load balancer opens **a new TCP connection** to Nginx, the source address at the TCP layer seen by Nginx is typically `10.0.1.10` (the load balancer's address), not `198.51.100.24` (the client's).

This directly affects:

- **Access logs**: all requests may carry the same load balancer IP.
- **Rate limiting**: `limit_req_zone $binary_remote_addr` can group every user under a single key.
- **Access control**: allow/deny rules by client IP do not behave as expected.
- **Backend applications**: unaware of the original IP for auditing, anti-abuse, or incident investigation.

**PROXY protocol** solves passing source/destination address metadata of the **front-end connection** to the downstream receiver. The load balancer sends a structured preamble at the start of the TCP connection; Nginx reads that preamble and can use it to restore the client IP when the load balancer is trusted.

This lesson belongs to the **Headers and Original IP** chapter of the **NETWORK_PROXY_NGINX** module. It adds essential networking groundwork when configuring Nginx as a web server/reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, rate limiting, access control, logging, and backend diagnostics.

**After this lesson, learners can:**

1. Distinguish PROXY protocol from HTTP headers `X-Forwarded-For`, `X-Real-IP`, and `Forwarded`.
2. Explain where PROXY protocol sits in a TCP connection and how it relates to TLS.
3. Configure `listen ... proxy_protocol`, `set_real_ip_from`, and `real_ip_header proxy_protocol` properly.
4. Understand the trust boundary: accept connections only from authorized load balancers, **never** trust claims from the Internet.
5. Inspect `$proxy_protocol_addr`, `$remote_addr`, and `$realip_remote_addr` before/after replacing the client address.
6. Test on loopback using `curl --haproxy-protocol` or manual PROXY v1 packets, and troubleshoot common errors.

## 2. What Is PROXY Protocol? Which Layer Does It Operate At?

PROXY protocol is a convention for passing **metadata about the original connection** from a proxy/load balancer to the next receiver. In typical deployments, bytes describing source/destination addresses are sent **immediately before application-protocol data** on the new TCP connection.

~~~text
Client → load balancer connection:
    src=198.51.100.24:53000
    dst=203.0.113.10:443

Load balancer → Nginx connection:
    Actual TCP peer: 10.0.1.10
    PROXY metadata: 198.51.100.24:53000 → 203.0.113.10:443
    Next payload: HTTP or TLS, depending on architecture
~~~

PROXY protocol **is not an HTTP request header**. It is transmitted before the `GET /... HTTP/1.1` request line or, in TLS passthrough setups, before the TLS ClientHello message.

### Two common formats

**Version 1 (v1)** is a human-readable ASCII line ending with CRLF. For example:

~~~text
PROXY TCP4 198.51.100.24 203.0.113.10 53000 443\r\n
~~~

This represents a line terminated by **two actual CRLF bytes**, not literal `\r\n` characters on the wire. Fields indicate address family, source IP, destination IP, source port, and destination port of the connection described by the proxy.

**Version 2 (v2)** is a binary format with its own header that can carry extra fields depending on sender/receiver support. Never treat v2 as an HTTP line or convert it to a UTF-8 string. Some Nginx versions support reading extended v2 metadata via PROXY protocol TLV variables; do not rely on TLVs unless confirmed supported on both sides.

| Property | PROXY v1 | PROXY v2 |
| --- | --- | --- |
| Representation | Text line | Binary |
| Transmission position | Start of connection to backend | Start of connection to backend |
| Common info | Source/destination IP and port | IP/port plus supported extension fields |
| Easy to inspect with text tools | Yes | No |
| Security property | Does not authenticate sender identity on its own | Does not authenticate sender identity on its own |

Your Nginx version/build must support the format your load balancer sends. Check documentation for your running Nginx package if using v2 or extended TLVs.

**Important:** PROXY protocol **is not encrypted or cryptographically signed by default**. IP values in the metadata are trustworthy only if the connection arrives from infrastructure you authenticate and control. A client can craft valid PROXY bytes itself if permitted to connect directly to a publicly exposed listener.

## 3. How Does PROXY Protocol Differ from X-Forwarded-For?

This is the most common source of confusion in multi-layer proxy models.

| Characteristic | PROXY protocol | `X-Forwarded-For` | `Forwarded` |
| --- | --- | --- | --- |
| Position | Preamble of the connection to the receiver | HTTP header | Syntax-standardized HTTP header |
| HTTP required? | No; sits outside HTTP syntax | Yes, applies at HTTP layer | Yes, applies at HTTP layer |
| Can carry client IP? | Yes | Yes | Yes |
| Can carry source/destination ports? | Yes, by format | No standard port structure in basic XFF chains | Supports parameter syntax like `for`, `host`, `proto` |
| Self-authenticating source? | No | No | No |
| Receiver must support protocol? | Yes, must parse connection preamble | HTTP app/proxy reads header | HTTP app/proxy reads header |
| Forwarding to HTTP app | Does not turn into an HTTP header automatically | Usually explicitly assigned by Nginx | Requires dedicated generation/forwarding policy |

Example HTTP request carrying XFF:

~~~http
GET /api/users HTTP/1.1
Host: api.example.test
X-Forwarded-For: 198.51.100.24
~~~

A malicious client can also **send this header itself**. If the app trusts the value from any request, attackers can spoof IP addresses in logs, quotas, or policies. Likewise, if Nginx accepts PROXY protocol from uncontrolled direct connections, clients can declare forged IPs in the PROXY header.

**Conclusion:** both PROXY protocol and forwarded headers require a **trust boundary**. The main difference lies in **where they sit on the network stream** and how the receiver parses them.

## 4. Two Separate Configuration Tasks: Reading Metadata vs. Applying Real IP

Nginx requires at least two explicit decisions:

1. **Should the listener expect PROXY protocol?**
2. **When should the address inside PROXY protocol become the official client IP?**

### 4.1. Allowing Nginx to read PROXY protocol on a listener

~~~nginx
server {
    listen 10.0.1.20:8080 proxy_protocol;
    server_name app.example.test;

    location / {
        return 200 "PROXY metadata received\n";
    }
}
~~~

Here `proxy_protocol` is a **parameter of `listen`**. It requires incoming connections on this listener to start with a valid PROXY protocol preamble.

Impact:

- The load balancer **must** send PROXY protocol to the listener.
- Normal HTTP connections sending `GET / HTTP/1.1` directly to that listener will violate expected input framing and usually fail or close while reading the preamble.
- Normal HTTPS connections starting directly with a TLS ClientHello also fail if the listener expects a PROXY header before TLS.
- You cannot expect the same socket to automatically accept both **with-PROXY** and **without-PROXY** connections without a separate protocol-splitting layer.
- If multiple HTTP `server` blocks share an address/port, keep listener parameters consistent rather than mixing PROXY and non-PROXY assumptions on one endpoint.

**`listen ... proxy_protocol` only instructs Nginx to parse the metadata; by itself it does not make every directive and application treat the declared address as a trusted client IP.**

### 4.2. Using the Real IP module to update `$remote_addr` from a trusted source

Example configuration when **only load balancer `10.0.1.10` is permitted to connect**:

~~~nginx
http {
    # Trust only the exact IP of the managed load balancer/connection source.
    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    server {
        listen 10.0.1.20:8080 proxy_protocol;
        server_name app.example.test;

        location / {
            return 200 "client=$remote_addr\n";
        }
    }
}
~~~

`set_real_ip_from` specifies **the IP address or network of peers authorized to supply replacement addresses**. `real_ip_header proxy_protocol` tells the Real IP module to take the new address from PROXY protocol metadata rather than an HTTP header.

Your Nginx build must include **`ngx_http_realip_module`**. Depending on packaging, the module may be built-in or require enabling at compile time. Inspect `nginx -V`, running configs, and `nginx -t` to confirm directive support.

When peer `10.0.1.10` connects and sends metadata declaring `198.51.100.24`:

- `$proxy_protocol_addr` holds the source address declared in the PROXY preamble.
- `$remote_addr` **after Real IP applies** can become `198.51.100.24`.
- `$realip_remote_addr` records the initial peer address prior to replacement, here `10.0.1.10`.
- `$proxy_protocol_port` holds the source port declared in the PROXY preamble.

If `real_ip_header proxy_protocol` is omitted or the peer is not in the trusted set, `$remote_addr` remains the load balancer's actual connection IP or another source. When debugging, **do not equate `$proxy_protocol_addr` with `$remote_addr`**.

### 4.3. At which scope should trust settings be placed?

`set_real_ip_from` and `real_ip_header` of the HTTP Real IP module can be declared in module-supported contexts such as `http`, `server`, or `location`. In a system with **one boundary receiving PROXY from an LB**, placing them clearly in `http` or the relevant listener's `server` block is easier to audit than scattering them across locations.

Example server-level config:

~~~nginx
server {
    listen 10.0.1.20:8443 ssl proxy_protocol;
    server_name api.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    ssl_certificate /etc/nginx/tls/api.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/api.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

This is a **TLS passthrough behind LB** pattern: the load balancer sends the PROXY preamble and forwards the TLS stream to Nginx. Nginx listens on 8443, reads PROXY metadata, and then terminates TLS. Certificate files must exist, the LB must genuinely support PROXY protocol in this mode, and **the LB-to-Nginx path must be locked down at the network layer**.

The line `X-Forwarded-For $remote_addr` intentionally creates **a single-IP chain verified by Nginx from PROXY protocol** rather than appending to an arbitrary client-supplied XFF header. If a CDN or multiple trusted proxies sit upstream, design a full policy to preserve the valid chain instead of always overwriting with one IP.

## 5. Trust Boundary: Accept Only Controlled Load Balancers

**Dangerous vulnerability:** putting `listen 0.0.0.0:443 ssl proxy_protocol;` on an Internet-reachable endpoint without source restrictions. Attackers can send hand-crafted PROXY v1/v2 preambles with forged IPs.

Even if `set_real_ip_from` restricts **overwriting `$remote_addr`**, another rule might directly consume `$proxy_protocol_addr` without verifying the peer. Hence **never infer client authenticity from valid PROXY syntax**.

### Defense layers to combine

1. **Network:** allow only the load balancer's exact IP/network to access Nginx's PROXY listener port. Use firewalls, security groups, private subnets, ACLs, or mTLS/IPsec depending on infrastructure.
2. **Nginx trust source:** configure `set_real_ip_from` to match the real allowed LB addresses; avoid broad CIDRs like an entire internal network if other hosts can connect.
3. **Separate entry points:** if direct clients must connect without going through the LB, use **a separate listener or address/port** without PROXY protocol; never mix both modes on one endpoint.
4. **Restrict egress and backend access:** never let spoofed client IP headers become proof of user identity or admin authority.
5. **Change management:** when adding LBs, changing IPs, or enabling cross-zone balancing, update both firewalls and `set_real_ip_from` after verifying sources.
6. **Observability:** log actual peer IPs alongside declared IPs; alert on spikes in malformed PROXY headers or connections from unexpected sources.

### A subtle mistake with allow/deny

Once the Real IP module replaces `$remote_addr` with **the client IP**, standard HTTP address rules evaluate the client IP at the appropriate phase, no longer the load balancer IP.

Therefore **do not** attempt to lock down a PROXY listener by relying solely on:

~~~nginx
# Do not rely on this alone to block non-LB connections
# once Real IP has replaced $remote_addr.
allow 10.0.1.10;
deny all;
~~~

HTTP `allow`/`deny` rules exist to restrict **which clients are served content**. To ensure **only the LB connects to the PROXY socket**, enforce it at the network layer before Nginx accepts connections and trusts metadata.

### Trusted vs. untrusted architecture diagram

~~~mermaid
flowchart TD
    C["Internet client"] --> LB["Trusted load balancer\n10.0.1.10"]
    LB -->|"PROXY header + HTTP/TLS"| NG["Nginx PROXY listener\nopen only to 10.0.1.10"]
    C -. "Direct connection: blocked by firewall" .-> NG
    X["Untrusted host\n10.0.1.99"] -. "Not permitted to send PROXY" .-> NG
    NG --> APP["HTTP backend"]
~~~

The trusted IP set must match the real network path. If traffic traverses a CDN and multiple load balancers, know which device **directly opens the TCP connection to Nginx**; that is the peer `set_real_ip_from` checks for trust.

## 6. Ordering of PROXY Protocol and TLS

PROXY protocol is sent **before the application stream** on the connection to Nginx. For HTTPS, two distinct architectures exist.

### 6.1. Load balancer TCP passthrough, Nginx terminates TLS

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as TCP LB
    participant N as Nginx :8443
    C->>L: TCP connect + TLS ClientHello
    L->>N: TCP connect
    L->>N: PROXY v1/v2 header
    L->>N: Forward TLS ClientHello
    N->>N: Parse PROXY, then TLS handshake
    N-->>C: Certificate/HTTPS via LB
~~~

Nginx pattern:

~~~nginx
server {
    listen 8443 ssl proxy_protocol;
    server_name app.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    ssl_certificate /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Conditions:** the LB sends PROXY protocol prior to the TLS payload, Nginx holds a valid certificate for the public hostname, and port 8443 permits only the trusted LB. If the LB omits PROXY while Nginx requires it, the TLS handshake fails immediately at connection start; this is not an SNI certificate issue.

### 6.2. Load balancer terminates HTTPS, forwards HTTP to Nginx

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as HTTPS LB
    participant N as Nginx :8080
    C->>L: HTTPS
    L->>L: Terminate TLS
    L->>N: PROXY header then HTTP request
    N->>N: Parse PROXY, handle HTTP
    N-->>L: HTTP response
    L-->>C: HTTPS response
~~~

If the LB **supports sending a PROXY header on downstream HTTP connections**, Nginx needs:

~~~nginx
server {
    listen 8080 proxy_protocol;
    server_name api.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**Do not enable `ssl` on this listener** if the LB already decrypted TLS and sends plaintext HTTP to Nginx. If the LB re-encrypts HTTPS on the downstream leg, configure TLS accordingly to match the actual protocol sent by the LB.

Another consideration is that `$scheme` on Nginx will be `http` in the plaintext example. If the app needs to know the original client used HTTPS, have a policy to **determine the scheme from the trusted LB**, such as an LB-overwritten/normalized header over a controlled network. Never trust `X-Forwarded-Proto` from untrusted clients; in mixed HTTP and HTTPS environments, never hardcode `https` blindly.

**PROXY protocol primarily carries source/destination address metadata**; it does not automatically restore the request's HTTPS scheme after an LB terminates TLS. Certain PROXY v2 TLVs can convey TLS info if both sides support them, yet never assume Nginx or the app automatically converts them into `X-Forwarded-Proto`.

## 7. Example Sending PROXY Protocol from a TCP Load Balancer

A partial HAProxy TCP-mode snippet illustrating **TLS passthrough**:

~~~haproxy
frontend https_in
    bind :443
    mode tcp
    default_backend nginx_tls_backends

backend nginx_tls_backends
    mode tcp
    server nginx1 10.0.1.20:8443 send-proxy-v2
~~~

Here HAProxy accepts TCP connections on port 443 and opens connections to Nginx `10.0.1.20:8443`, sending PROXY protocol **v2** at the beginning of each connection. These lines illustrate only the relevant syntax; production configs also require timeouts, health checks, logging, and operational policies.

Receiving Nginx can use:

~~~nginx
server {
    listen 10.0.1.20:8443 ssl proxy_protocol;
    server_name app.example.com;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    ssl_certificate /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

`10.0.1.10` is HAProxy's example IP facing Nginx, and `10.0.1.20` is Nginx's example IP. **Replace with actual addresses** and ensure HAProxy connects to Nginx from the trusted source address.

If HAProxy uses `send-proxy` instead of `send-proxy-v2`, it sends PROXY v1. Nginx must support the format the LB sends; `listen ... proxy_protocol` does not mean an overly old Nginx build can parse v2.

### Health checks must also align

Some load balancers send TCP/HTTP health-check probes differently from real traffic. If a probe connects directly to an Nginx PROXY listener without sending a PROXY preamble, Nginx may close the connection or log errors. Either:

- Configure health checks to send PROXY protocol where supported by the infrastructure; or
- Use **a separate health-check listener** that does not require PROXY, restricted to the network appropriately; or
- Use LB check mechanisms compatible with the backend's PROXY/TLS/HTTP flow.

**Do not** strip `proxy_protocol` from a production listener merely to make an incompatible probe turn green. Verify both health-check status and actual HTTP/TLS traffic.

## 8. Reading Address Variables Accurately After Real IP

Four key values to inspect:

| Variable | Usually represents | Notes |
| --- | --- | --- |
| `$remote_addr` | Active client address per Nginx. | LB IP **before Real IP**, or client IP from PROXY **after Real IP** if peer is trusted. |
| `$proxy_protocol_addr` | Source IP declared in the PROXY protocol header. | Received metadata only; does not prove authenticity by itself. |
| `$realip_remote_addr` | Initial source IP prior to Real IP replacement. | Useful for logging the LB peer; may be empty when no replacement occurs. |
| `$proxy_protocol_port` | Source port declared in PROXY metadata. | Not necessarily equal to the TCP port seen on the LB side. |

Some Nginx versions also provide destination address/port variables or PROXY v2 TLVs. Use only variables available in your **running Nginx version**; do not assume every build supports all extensions.

### Before and after applying Real IP

Suppose the actual Nginx connection arrives from LB `10.0.1.10`, and the PROXY header declares client `198.51.100.24`:

| Configuration state | `$remote_addr` | `$proxy_protocol_addr` | `$realip_remote_addr` |
|---|---|---|---|
| `listen proxy_protocol`, **no** Real IP applied | `10.0.1.10` | `198.51.100.24` | Usually no replacement value |
| Real IP enabled and peer `10.0.1.10` trusted | `198.51.100.24` | `198.51.100.24` | `10.0.1.10` |
| Real IP enabled but direct peer untrusted | Real TCP peer IP | Value from PROXY preface if parsed | No replacement from untrusted peer |

**Pitfall to avoid:** directly using `$proxy_protocol_addr` as a rate-limit key or access-control check on a listener where clients are not blocked from connecting directly. Only feed metadata into `$remote_addr` after enforcing controlled trust policies.

### Log format example for observation

Defined in the `http` context:

~~~nginx
log_format proxy_peer_trace
    'peer_before_realip=$realip_remote_addr '
    'declared_client=$proxy_protocol_addr '
    'effective_client=$remote_addr '
    'declared_port=$proxy_protocol_port '
    'host=$host request="$request" '
    'status=$status upstream=$upstream_addr';

server {
    listen 10.0.1.20:8080 proxy_protocol;
    server_name app.example.test;

    set_real_ip_from 10.0.1.10;
    real_ip_header proxy_protocol;

    access_log /var/log/nginx/proxy-peer-trace.log proxy_peer_trace;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

This snippet is **illustrative** for a source-restricted private network. When `$realip_remote_addr` is populated, you can inspect the initial LB IP alongside the effective `$remote_addr`. Do not expose sensitive identifiers or client-supplied header values in public logs.

## 9. Forwarding the Original IP from Nginx to HTTP Applications

**Receiving PROXY protocol on Nginx does not mean Nginx automatically sends PROXY protocol to every HTTP backend.** Typically, downstream HTTP backends understand HTTP headers, so Nginx must forward client info via the appropriate mechanism.

A controlled approach when Nginx sits **directly behind a trusted PROXY LB**:

~~~nginx
location / {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_pass http://127.0.0.1:3000;
}
~~~

If Real IP is configured properly, `$remote_addr` already represents the client IP received from the trusted peer. Setting `X-Forwarded-For $remote_addr` **overwrites** client-sent XFF and prevents the backend from accidentally trusting forged entries.

In many general proxy guides, you will encounter:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
~~~

`$proxy_add_x_forwarded_for` **appends `$remote_addr` to the existing XFF header**. If the incoming header was crafted by a client and never sanitized at a trust boundary, the resulting string still carries the spoofed prefix. Use appending only when you have explicitly designed the trusted-proxy chain and backend IP-parsing logic.

### Multi-proxy networks

Example:

~~~text
Client → CDN → L4 load balancer (PROXY) → Nginx → API
~~~

The address in the PROXY preface may be the peer immediately in front of the LB (such as the CDN), **not necessarily the end user's IP**. If you need the end-user IP from the CDN, inspect CDN policies, trusted IPs, normalized CDN headers, and the full proxy chain. **You cannot assume you have the end-user IP solely because PROXY protocol is enabled.**

When infrastructure uses `real_ip_header X-Forwarded-For` with `real_ip_recursive` instead of PROXY, IP selection and trust chains differ. Never enable both ideas simultaneously expecting Nginx to merge them; a single Real IP context selects one source per configuration, so design one clear source of truth.

### A note on WebSocket, gRPC, and non-HTTP backends

WebSockets begin with an HTTP upgrade request in common HTTP/1.1 setups; client IP metadata is typically forwarded via headers across the HTTP reverse proxy. For gRPC over HTTP/2, metadata, hop-to-hop security, and headers must match the gRPC protocol/application. **Do not assume HTTP `proxy_pass` is equivalent to `grpc_pass`.**

If using Nginx `stream` as a TCP proxy, **receiving or sending PROXY protocol** uses `stream` module directives, configured differently from HTTP `proxy_set_header`. This lesson focuses on an Nginx HTTP listener receiving PROXY protocol and forwarding original IP to HTTP backends.

## 10. Isolated Loopback Lab: Receiving PROXY v1 and Inspecting the Replaced IP

This lab uses **one Nginx** listening on `127.0.0.1:18080` without needing a real load balancer. You will simulate a PROXY v1 preamble from a TCP client on **the same lab host**, then observe Real IP variables.

**Do not deploy this lab config onto a public IP.** Because the example trusts `127.0.0.1`, any program able to connect to the local port can send a PROXY preface with an arbitrary IP. This is an active test environment, **not** a production trust configuration.

### 10.1. Lab configuration

Place inside an Nginx file included in the `http` context; if the file is already inside `http`, do not nest another `http { ... }`:

~~~nginx
log_format proxy_lab
    'tcp_peer=$realip_remote_addr '
    'proxy_claim=$proxy_protocol_addr '
    'effective=$remote_addr '
    'proxy_port=$proxy_protocol_port '
    'host=$host uri=$request_uri status=$status';

server {
    listen 127.0.0.1:18080 proxy_protocol;
    server_name proxy-lab.example.test;

    # Illustrates loopback trust strictly for testing.
    set_real_ip_from 127.0.0.1;
    real_ip_header proxy_protocol;

    access_log /var/log/nginx/proxy-lab-access.log proxy_lab;

    location / {
        default_type text/plain;
        return 200 "claim=$proxy_protocol_addr effective=$remote_addr peer=$realip_remote_addr\n";
    }
}
~~~

Variables in the response are for **lab diagnostics**. Never expose a similar endpoint on the Internet if it reveals network layout or gets used by apps for authorization.

### 10.2. Validate and reload

On an Nginx host with systemd:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

**Reload only after `nginx -t` succeeds** and you confirm no other server occupies listener 18080. If the Nginx service is not running yet, start it via your environment's process manager; in containers without systemd, use the container's reload workflow.

In `ss` output, locate listener `127.0.0.1:18080`. If `/var/log/nginx/` does not exist or is not writable, adjust the log path to match your lab's permissions.

### 10.3. Test a request without a PROXY header

~~~bash
curl -v --resolve proxy-lab.example.test:18080:127.0.0.1 \
  http://proxy-lab.example.test:18080/
~~~

**Expected:** the request is **not** processed as ordinary HTTP. The listener expects a PROXY protocol preamble before the request line, whereas this curl command sends HTTP immediately. The connection may close, and the error log will record an invalid PROXY header message. Do not assert Nginx must return a specific HTTP code, because failure can occur **before the HTTP request is parsed**.

### 10.4. Test a request with a PROXY header via curl

If your curl supports `--haproxy-protocol`:

~~~bash
curl -i --haproxy-protocol \
  --resolve proxy-lab.example.test:18080:127.0.0.1 \
  http://proxy-lab.example.test:18080/
~~~

This option tells curl to send a PROXY protocol v1 preamble before the HTTP request. Over loopback, the declared source IP will normally be the loopback address curl used, not a random public IP.

On a valid test, you might see a body like:

~~~text
claim=127.0.0.1 effective=127.0.0.1 peer=127.0.0.1
~~~

Exact output depends on source address and tool version. Crucially, the request **is parsed**, whereas the plain HTTP request in step 10.3 was incompatible with the listener.

### 10.5. Simulate a specific client IP with PROXY v1 and netcat

To clearly observe Real IP replacing `$remote_addr`, craft the preamble **strictly in the loopback lab**:

~~~bash
printf 'PROXY TCP4 198.51.100.23 127.0.0.1 54321 18080\r\nGET / HTTP/1.1\r\nHost: proxy-lab.example.test\r\nConnection: close\r\n\r\n' \
  | nc 127.0.0.1 18080
~~~

`printf` emits true CRLF bytes via `\r\n`; this is the exact byte sequence for a PROXY v1 header followed by an HTTP request. `198.51.100.23` is a documentation IP; it is an **illustrative declared address**, not a real TCP source. `127.0.0.1` remains the real OS-level TCP peer.

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain

claim=198.51.100.23 effective=198.51.100.23 peer=127.0.0.1
~~~

From the response:

- `claim` is the IP **declared** in the PROXY protocol.
- `effective` is `$remote_addr` after Real IP trusted peer `127.0.0.1` and applied the declared address.
- `peer` is the initial connection address recorded in `$realip_remote_addr`.

**Biggest security lesson from this lab:** you just declared an IP different from the real TCP address using the PROXY preamble. In production, trust only **load balancers you control** and block direct access.

### 10.6. Read and correlate logs

~~~bash
sudo tail -n 50 /var/log/nginx/proxy-lab-access.log
~~~

Example line:

~~~text
tcp_peer=127.0.0.1 proxy_claim=198.51.100.23 effective=198.51.100.23 proxy_port=54321 host=proxy-lab.example.test uri=/ status=200
~~~

If `claim` is populated while `effective` stays `127.0.0.1`, inspect `set_real_ip_from`, `real_ip_header proxy_protocol`, the Real IP module, and the actual peer. If the command cannot connect, verify the listener, loopback IP, port, config, and availability of `nc`.

### 10.7. Verify rate-limiting policies after Real IP

After understanding the lab, in an appropriate config you can define:

~~~nginx
# Inside http.
limit_req_zone $binary_remote_addr zone=client_per_ip:10m rate=5r/s;
~~~

Apply on an API location:

~~~nginx
location /api/ {
    limit_req zone=client_per_ip burst=10 nodelay;
    proxy_pass http://127.0.0.1:3000;
}
~~~

Once Real IP is properly applied and trusts only the LB, `$binary_remote_addr` corresponds to **the effective client address**. Without Real IP, many clients share a single LB IP key, causing false throttling. If attackers can forge PROXY headers directly, they can rotate limit keys at will. Rate limiting never substitutes for protecting the PROXY socket.

## 11. Troubleshooting Errors When Receiving PROXY Protocol

| Symptom | Possible cause | Verification / resolution |
| --- | --- | --- |
| Direct browser/curl HTTP connection gets closed | Listener requires PROXY preamble; standard clients do not send it. | Access only through a PROXY-enabled LB or a separate direct listener. |
| Error log shows `broken header while reading PROXY protocol` | Initial bytes are not valid PROXY v1/v2; LB or health check omitted it. | Check LB mode, connection preamble, probes, and port. |
| HTTPS handshake fails immediately | LB omits PROXY while Nginx expects it, or protocol order/format mismatches. | Confirm **PROXY → TLS** order and `listen ... ssl proxy_protocol`. |
| Nginx still sees the LB's IP | Missing `real_ip_header proxy_protocol`, missing trust, or no Real IP module. | Log `$remote_addr`, `$proxy_protocol_addr`, and `$realip_remote_addr`. |
| Client IP changes to a forged value | PROXY listener publicly exposed or trust range too broad. | Lock down port at network layer; narrow `set_real_ip_from`, audit uses of `$proxy_protocol_addr`. |
| All users share the same rate limit | Keyed on LB peer IP instead of restored IP. | Check `$binary_remote_addr` post-Real IP and `limit_req` placement. |
| `X-Forwarded-For` header contains strange IPs | Proxy appends unsanitized client headers. | Redesign trust chain, consider overwriting with verified IP. |
| HTTPS cert works yet backend generates HTTP links | LB terminates TLS, Nginx sees `$scheme=http`. | Propagate trusted scheme policy from LB, inspect Host/Proto. |
| Health check reports unhealthy while real requests work | Probe omits PROXY header or mismatches TLS. | Use compatible probes or a dedicated health listener. |
| HTTP 502 after adding PROXY | Nginx parsed request but upstream/backend is unreachable or Host is wrong. | Separate client–Nginx from Nginx–backend via access/error logs. |
| PROXY v1 works while v2 fails | Nginx build/version or LB incompatible with v2. | Check versions and actual `send-proxy-v2` settings. |
| Direct clients see a different site's response | Default server/Host/SNI differs from expected or direct endpoint unlocked. | Inspect firewall, listeners, virtual hosts, and TLS SNI. |
| Reload still shows stale behavior | Edited wrong instance, file not included, or LB routes elsewhere. | `nginx -T`, service logs, LB settings, and actual routing. |

### Distinguishing PROXY protocol errors from upstream errors

A request traverses these stages:

~~~mermaid
flowchart TD
    A["TCP connect to Nginx"] --> B{"Valid PROXY at start of connection?"}
    B -->|"No"| C["Close connection / log preamble error"]
    B -->|"Yes"| D{"HTTP/TLS matches listener?"}
    D -->|"No"| E["Handshake or HTTP parse error"]
    D -->|"Yes"| F["Select server and location"]
    F --> G{"Backend healthy?"}
    G -->|"No"| H["502/504, inspect upstream logs"]
    G -->|"Yes"| I["Normal HTTP response"]
~~~

If the error log records a PROXY preamble parsing failure, do not immediately modify `proxy_pass` or the backend. Conversely, if an HTTP access log entry exists and `$upstream_addr` identifies the backend, the failure likely occurred **after** Nginx accepted PROXY successfully.

## 12. Pre-Production Verification Checklist

### 12.1. Confirm the full LB → Nginx contract

Document these items before changing configuration:

| Factor | Must be agreed upon |
| --- | --- |
| Protocol LB sends | PROXY v1 or v2? |
| What the load balancer does with TLS | Passthrough, terminate, or re-encrypt? |
| Byte order received by backend | PROXY then TLS ClientHello, or PROXY then HTTP? |
| Backend listener | Dedicated IP/port, `listen ... proxy_protocol`, with or without `ssl`? |
| Trusted peer IPs | Exact LB IPs or minimal subnet, and how they might change? |
| Firewall/security group | Restricted PROXY port strictly to the LB? |
| Original client IP source | Direct client IP, CDN IP, or another intermediate proxy? |
| DNS and health checks | Are LB probes compatible with PROXY? |
| Software support | Does the Nginx build include Real IP module and needed PROXY v1/v2 support? |
| Downstream applications | Which XFF/X-Real-IP, Host, scheme, and trust policies are expected? |

### 12.2. Safe staged rollout

1. Verify Nginx version/build and prepare a dedicated listener not yet serving public traffic.
2. Lock down ingress on the PROXY port strictly to verified load balancer IPs.
3. Enable PROXY protocol on **both sides**, matching format and ordering.
4. Configure `set_real_ip_from` and `real_ip_header proxy_protocol` for actual peers.
5. Validate syntax with `sudo nginx -t`; reload/start via the proper procedure only if validation passes.
6. Send a test request through the LB, then compare `$realip_remote_addr`, `$proxy_protocol_addr`, and `$remote_addr`.
7. Check application responses, logs, rate limits, and IP ACLs; specifically test requests from **two distinct client IPs**.
8. Verify health checks, TCP/HTTP/TLS, WebSocket/gRPC streaming, and backend error handling match the contract.
9. Monitor pre-HTTP connection drops, `502/504` rates, PROXY parse errors, peer IP changes, and anomalies.
10. Cut over production traffic only after verifying both success and failure paths; prepare a **synchronized** LB-and-Nginx rollback plan so one side never keeps requiring PROXY after the other stops sending it.

**Never enable `proxy_protocol` on Nginx alone expecting the LB to auto-negotiate it.** This changes connection-start framing; both ends must deploy in lockstep.

## 13. Exercises and Self-Check Questions

**Question 1.** The load balancer opens a new TCP connection to Nginx. Why can `$remote_addr` default to the LB's IP?

**Question 2.** Is PROXY protocol an HTTP header similar to `X-Forwarded-For`? When does it appear?

**Question 3.** Which bytes does a `listen 8443 ssl proxy_protocol;` listener expect first: the PROXY header or the TLS ClientHello?

**Question 4.** How do `listen ... proxy_protocol` and `real_ip_header proxy_protocol` differ?

**Question 5.** What does `set_real_ip_from 10.0.1.10;` do, and why does it not replace a firewall restricting connections to the listener?

**Question 6.** With Real IP trusting the LB, why can `$proxy_protocol_addr` equal `$remote_addr` while differing from `$realip_remote_addr`?

**Question 7.** On an HTTP listener requiring PROXY protocol, what normally happens when curl sends a normal HTTP request without a preface?

**Question 8.** Why does a client-declared `X-Forwarded-For: 198.51.100.24` not prove the user has that IP?

**Question 9.** If an LB terminates HTTPS and forwards HTTP to Nginx, what is `$scheme` at Nginx and what must be done so the backend knows the true public scheme?

**Question 10.** A CDN sits in front of the LB. Is the source address in the PROXY preface necessarily the end user's IP?

**Question 11.** Why can `limit_req_zone $binary_remote_addr` mistakenly throttle all users together before Real IP is configured?

**Question 12.** When Nginx logs a PROXY header read error, which three items should you check before investigating the backend application?

**Question 13.** In the lab, the PROXY preamble declares `198.51.100.23` while the real TCP peer is `127.0.0.1`. What security risk does this illustrate?

**Question 14.** An LB health check sends direct TCP/TLS without a PROXY header to a listener requiring PROXY. Why might it report unhealthy?

### Reference answers

1. Because the connection to Nginx is opened by the LB, so the TCP peer seen by the OS is the LB.
2. No. It is a preamble outside HTTP syntax, appearing before HTTP or TLS data on the backend connection.
3. PROXY header first, followed by TLS ClientHello.
4. `listen` makes Nginx parse the PROXY preamble; `real_ip_header` combined with the trust list tells the Real IP module to adopt the declared IP as the effective client IP.
5. It specifies trusted peers for Real IP replacement, but does not prevent untrusted hosts from connecting and sending forged data on the socket.
6. `$proxy_protocol_addr` and `$remote_addr` hold the declared/restored client IP, while `$realip_remote_addr` preserves the original LB peer.
7. The connection may be closed or log a parse error before any valid HTTP response is produced.
8. Because it is a header a client can craft at will; it is trustworthy only when normalized by trusted proxies across a controlled trust chain.
9. Usually `http` if Nginx receives plaintext; pass trusted scheme metadata from the LB or design explicit listeners/policies.
10. No. It may be the CDN IP or the proxy immediately in front of the LB; obtaining the end-user IP requires multi-hop trust policies.
11. Because all requests share the same `$remote_addr` (the LB's IP) until Real IP is applied.
12. Whether the LB sends PROXY, whether v1/v2 aligns, PROXY–TLS/HTTP ordering, and whether the listener port matches.
13. A client can **spoof IP metadata** if direct connections are allowed; restrict access to the LB source and scope Real IP trust.
14. Because Nginx expects a PROXY preface at connection start, so ordinary probes fail protocol parsing and fail checks.

**Conclusion:** `listen ... proxy_protocol` enables Nginx to **receive connection metadata**, while `set_real_ip_from` and `real_ip_header proxy_protocol` enable Nginx to **apply that metadata within trusted peers**. PROXY protocol does not create an authenticated channel by itself; protecting the port with firewalls and designing the trust chain are the decisive requirements. During deployment, simultaneously verify PROXY/TLS/HTTP ordering, real peer IP, declared IP, effective IP, and downstream application behavior.
