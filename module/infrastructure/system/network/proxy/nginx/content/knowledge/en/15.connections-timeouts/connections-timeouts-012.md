# HTTP/3 and QUIC: support requirements, UDP, TLS, and fallback mechanisms

A website already has HTTPS and HTTP/2 enabled yet wants to serve browsers over HTTP/3. Simply adding `http3 on;` to Nginx is not enough: HTTP/3 uses QUIC over UDP, requiring a binary built with module support, TLS 1.3, a UDP listener, firewalls/load balancers allowing UDP, and protocol advertisement to clients. If a network blocks UDP/443, browsers still need a working TCP HTTPS path to fall back to HTTP/2 or HTTP/1.1.

HTTP/3 is often described as "HTTP/2 running over UDP," yet that description is inaccurate. HTTP/3 uses **QUIC**, a secure transport running on UDP with integrated TLS 1.3 and transport-layer stream management. It replaces HTTP/2's TCP+TLS with QUIC+TLS while keeping the HTTP request/response model and semantics at the application layer.

This lesson belongs to the **Connections and timeouts** chapter of the `NETWORK_PROXY_NGINX` module. The module covers practical Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS; while extending to caching, WebSocket, gRPC, access control, traffic limiting, logging, and troubleshooting before backends. This lesson focuses on **HTTP/3/QUIC deployment prerequisites, UDP and TLS 1.3 requirements, how clients fall back to HTTP/2/HTTP/1.1, and how to verify each layer**.

After completing this lesson, you will be able to:

- Distinguish HTTP/3, QUIC, UDP, TLS 1.3, ALPN, and HTTP/2.
- Check whether Nginx includes the HTTP/3 module and a compatible TLS library.
- Configure Nginx to serve HTTP/3 over UDP/443 alongside HTTPS over TCP/443.
- Explain the roles of `Alt-Svc`, QUIC connection IDs, `reuseport`, and `quic_retry`.
- Identify why UDP being blocked at firewalls, NATs, CDNs, or load balancers prevents clients from using HTTP/3.
- Understand fallback mechanisms to HTTP/2 or HTTP/1.1 when QUIC is unavailable.
- Evaluate 0-RTT replay risks, UDP floods, and TLS/certificate policies.
- Verify behavior with `curl`, `nginx -V`, `ss`, logs, and packet captures.
- Distinguish client-side HTTP/3 from the protocol Nginx uses when proxying to upstreams/backends.

## 1. Where do HTTP/3 and QUIC sit in the network stack?

With standard HTTP/1.1 and HTTP/2, transport uses TCP; HTTPS adds TLS above TCP. With HTTP/3, HTTP maps onto QUIC, and QUIC runs over UDP:

```text
HTTP/1.1  ─┐
           ├── TLS (when HTTPS) ── TCP ── IP
HTTP/2    ─┘

HTTP/3 ── QUIC (integrated TLS 1.3) ── UDP ── IP
```

```mermaid
flowchart TB
    subgraph TCP["Traditional HTTPS path"]
      H1["HTTP/1.1 or HTTP/2"] --> T["TLS"]
      T --> TCP["TCP"]
      TCP --> IP1["IP"]
    end
    subgraph QUIC["HTTP/3 path"]
      H3["HTTP/3"] --> Q["QUIC + TLS 1.3"]
      Q --> UDP["UDP"]
      UDP --> IP2["IP"]
    end
```

Key points:

- **HTTP/3** defines how HTTP requests/responses and headers operate over QUIC.
- **QUIC** handles connections, streams, flow control, congestion control, retransmissions, and transport security.
- **UDP** is the datagram transport used by QUIC; UDP itself provides neither reliability nor encryption.
- **TLS 1.3** is integrated into the QUIC handshake to authenticate and establish encryption keys.
- **ALPN** negotiates the application protocol, such as `h3` for HTTP/3 and `h2` for HTTP/2 over TLS/TCP.

HTTP/3 is not simply sending HTTP/2 frames over UDP. It has its own framing, streams, and header compression (QPACK), designed to preserve HTTP semantics while running over QUIC transport.

### 1.1. Why does QUIC use UDP?

UDP provides lightweight datagrams without forcing applications into TCP's connection and retransmission mechanics. QUIC implements the needed capabilities in user space:

- Establishing connections and authenticating with TLS 1.3.
- Numbering packets, detecting packet loss, and retransmitting needed data.
- Flow control at connection and stream levels.
- Congestion control to avoid overwhelming network capacity.
- Managing multiple independent streams inside one connection.
- Supporting network path changes under certain conditions using connection IDs and path validation.

Using UDP lets QUIC deploy a new transport without modifying operating system TCP stacks. However, it also requires **UDP/443 to be permitted across the entire network path**; a firewall allowing only TCP/443 is insufficient for HTTP/3.

### 1.2. HTTP/3 does not guarantee every website gets faster

HTTP/3 can reduce connection setup latency in some cases, curb cross-stream impact of packet loss, and support connection migration. Actual speed still depends on:

- RTT, packet loss, congestion, and bandwidth.
- Whether clients/browsers support HTTP/3.
- QUIC implementation and TLS library.
- Client, Nginx, and backend CPU.
- Whether UDP is poorly handled by firewalls, NATs, ISPs, or load balancers.
- Whether content is bottlenecked by backends or databases.
- How well existing HTTP/2 is already tuned.

Do not enable HTTP/3 solely because the protocol name is newer. Measure latency, throughput, connection errors, and resource consumption on representative workloads.

## 2. How do HTTP/2 and HTTP/3 differ?

| Feature | HTTP/1.1 over TLS | HTTP/2 over TLS | HTTP/3 over QUIC |
| --- | --- | --- | --- |
| Transport | TCP | TCP | UDP |
| Typical encryption | TLS | TLS | TLS 1.3 integrated in QUIC |
| ALPN | `http/1.1` | `h2` | `h3` |
| Multiplexing | No standard stream multiplexing on one connection like H2/H3 | Multiple streams on one TCP connection | Multiple streams on one QUIC connection |
| Transport head-of-line blocking | Single TCP stream | Packet loss on TCP can block data for multiple streams | Packet loss affects streams needing data in that packet; other streams can proceed |
| Connection | TCP connection | TCP connection | QUIC connection over UDP |
| Connection migration | No equivalent standard HTTP mechanism | TCP connection tied to transport path | QUIC has connection IDs and path validation |
| TLS | TLS 1.2/1.3 per config | TLS 1.2/1.3 per config | TLS 1.3 |
| Common port | TCP/443 | TCP/443 | UDP/443 |

### 2.1. Multiplexing and head-of-line blocking

HTTP/2 multiplexes many streams onto one TCP connection. If a TCP packet is lost, TCP must enforce byte order before delivering data to upper layers; other streams can stall even if their data already arrived.

QUIC manages reliability and ordering per stream. When one packet is lost, streams not requiring data from that packet can keep making progress. This mitigates TCP-transport-induced head-of-line blocking across streams.

However:

- Congestion control still applies per connection.
- Packet loss still wastes bandwidth and slows affected streams.
- Any single stream still waits on its own lost data.
- Flow control, CPU, and backends can still bottleneck.

Do not interpret "HTTP/3 eliminates head-of-line blocking" as "HTTP/3 never slows down under packet loss."

### 2.2. HTTP/3 retains familiar HTTP semantics

Concepts like methods, status codes, URIs, headers, cache control, authentication, and cookies still belong to HTTP. The major change lies in how they travel across HTTP/3 streams/frames and QUIC transport.

A request can still look conceptually like:

```http
GET /products/42 HTTP/3
Host: app.example.test
Accept: application/json
```

This illustrates HTTP semantics; actual HTTP/3 uses pseudo-headers and QPACK rather than sending plain text request lines like HTTP/1.1.

## 3. HTTP/3 support requirements in Nginx

Before editing configurations, check whether **the actual running Nginx binary** includes HTTP/3 support.

### 3.1. The HTTP/3 module is not built into every distribution by default

Nginx introduced HTTP/3 in the **1.25.0** branch. When building from source, the module is enabled with:

```bash
./configure --with-http_v3_module
```

The module is not enabled by default in all builds. Linux distro packages, container images, or vendor builds may:

- Have HTTP/3 compiled in.
- Not have HTTP/3 compiled in.
- Build the module differently.
- Link against a TLS library lacking required QUIC support.

Check:

```bash
nginx -v
nginx -V
```

In `nginx -V` output, check whether configure arguments include `--with-http_v3_module`. Seeing the flag alone is insufficient to prove the full runtime path, UDP listener, and TLS handshake work. Run `nginx -t`, inspect listeners, and perform client tests.

### 3.2. The TLS library must support QUIC

QUIC uses TLS 1.3 through a QUIC-specific integration interface; not every TLS library or older OpenSSL release exposes the API needed to build Nginx HTTP/3.

When compiling from source, use a TLS library and version supported for QUIC by your deployed Nginx release's documentation, and verify actual build options. Options and version requirements vary by Nginx release and TLS library; do not assume having an `openssl version` command means HTTP/3 works.

**Check all of these together:**

1. Nginx version and configure arguments.
2. HTTP/3 module presence in the running binary.
3. TLS library/linkage with compatible QUIC support.
4. OS/kernel with working UDP networking.
5. UDP/443 listener open.
6. Client supporting HTTP/3 for testing.

### 3.3. Distinguishing compile-time vs. runtime

| Check | Tool | What it tells you | What it does NOT prove |
| --- | --- | --- | --- |
| Version | `nginx -v` | Binary version | Does not prove module is enabled |
| Build options | `nginx -V` | Configure arguments | Does not prove UDP/firewalls work |
| Syntax | `nginx -t` | Nginx accepts current config | Does not prove clients complete QUIC handshakes |
| UDP listener | `ss -lunp` | UDP socket is listening | Does not prove Internet packets reach it |
| HTTP/3 client | `curl --http3-only` or browser devtools | Real HTTP/3 connection from a supporting client | Does not prove all networks/clients can use H3 |
| Packet capture | `tcpdump` | UDP packets arrive/depart | Cannot read encrypted HTTP payloads |

If the binary does not recognize the `http3` directive or the `quic` parameter in `listen`, stop at the build check; do not try to work around it by adding an `Alt-Svc` header.

## 4. TLS 1.3, ALPN, and certificates

### 4.1. QUIC requires TLS 1.3

HTTP/3 runs on QUIC, and QUIC uses TLS 1.3 to establish keys and authenticate peers. HTTP/3 does not run over TLS 1.2.

When the same Nginx serves HTTP/2/HTTP/1.1 over TCP and HTTP/3 over UDP, you can permit TLS 1.2 and TLS 1.3 on the TCP HTTPS listener for legacy client compatibility, while **the QUIC path uses TLS 1.3 exclusively**.

Example:

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
```

This line allows TCP HTTPS to offer TLS 1.2/1.3 per build support; it does not downgrade QUIC to TLS 1.2.

### 4.2. ALPN negotiates the protocol

ALPN (Application-Layer Protocol Negotiation) lets client and server agree on the application protocol during TLS negotiation:

- `h3`: HTTP/3 over QUIC.
- `h2`: HTTP/2 over TLS/TCP.
- `http/1.1`: HTTP/1.1 over TLS/TCP.

With QUIC, the TLS 1.3 handshake is embedded in transport; ALPN picks HTTP/3. With TCP TLS, ALPN picks HTTP/2 or HTTP/1.1.

Never manually add an HTTP header trying to spoof ALPN. With a proper Nginx build and TLS library, Nginx performs negotiation automatically per configured and client-supported protocols.

### 4.3. Certificates must still be valid

HTTP/3 does not bypass certificates. Clients still verify certificates for hostname, validity dates, chain, and trust stores. You need:

- Certificate covering public hostnames, e.g., `app.example.test`.
- Protected private key.
- Full CA chain.
- Synchronized certificates across edge nodes if running multiple instances.
- Monitored renewal and safe reloads.
- TLS configuration meeting security requirements.

QUIC encrypts most packets after the handshake. UDP/443 packet captures do not show plaintext HTTP headers like unencrypted HTTP; use Nginx access logs and client tools to inspect the HTTP layer.

## 5. Configuring Nginx to serve HTTP/3 alongside HTTP/2 and HTTP/1.1

A public edge server should generally serve both QUIC/UDP and HTTPS/TCP on public port 443. That gives clients multiple paths and enables fallback.

Example for Nginx with the HTTP/3 module:

```nginx
server {
    # HTTP/3 over QUIC/UDP.
    listen 443 quic reuseport;

    # HTTPS over TCP to serve HTTP/2 and HTTP/1.1.
    listen 443 ssl;

    # HTTP/2 over TCP (modern syntax).
    http2 on;

    # Enable HTTP/3.
    http3 on;

    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    # TCP HTTPS may use TLS 1.2/1.3.
    # QUIC mandates TLS 1.3.
    ssl_protocols TLSv1.2 TLSv1.3;

    # Advertise HTTP/3 to clients via HTTPS responses.
    add_header Alt-Svc 'h3=":443"; ma=86400' always;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

Replace hostnames, certificate paths, backends, and network policies with your real environment values. Never place certificate private keys in public directories or commit private keys into images/repositories.

### 5.1. Role of each listener line

| Setting | Role |
| --- | --- |
| `listen 443 quic reuseport;` | Opens QUIC listener on UDP/443; `reuseport` creates per-worker sockets for OS packet distribution |
| `listen 443 ssl;` | Opens HTTPS on TCP/443 |
| `http2 on;` | Enables HTTP/2 on the TLS/TCP listener |
| `http3 on;` | Enables HTTP/3 on the QUIC listener |
| `ssl_certificate` / `ssl_certificate_key` | Certificate and private key for the hostname |
| `ssl_protocols` | TLS versions for TLS listener; QUIC remains TLS 1.3 only |
| `Alt-Svc` | Tells clients they can try HTTP/3 on an alternative service |
| `proxy_pass` | Forwards requests to backend; does not automatically make upstream HTTP/3 |

### 5.2. Why use the same port 443 for TCP and UDP?

TCP and UDP have separate port spaces. Both can use port number 443 simultaneously:

```text
TCP/443  -> HTTPS, HTTP/2, HTTP/1.1
UDP/443  -> QUIC, HTTP/3
```

This is convenient for clients and firewalls, yet **opening TCP/443 does not automatically open UDP/443**. Network ACLs, cloud firewalls, host firewalls, Kubernetes Services, load balancers, and NATs all require separate checks for UDP.

### 5.3. HTTP/2 syntax depends on Nginx version

In modern Nginx releases, declaring HTTP/2 is typically:

```nginx
listen 443 ssl;
http2 on;
```

The `http2 on;` directive was introduced in 1.25.1. On older versions, the common syntax is:

```nginx
listen 443 ssl http2;
```

Pick the syntax matching your binary; do not combine both "just to be safe." On older Nginx versions without HTTP/3 support, adding `listen 443 quic`/`http3 on` will not magically add the feature to the binary.

### 5.4. Multiple workers and reuseport

QUIC uses UDP and one connection exchanges many packets over its lifetime. With multiple workers, `reuseport` is commonly placed on the QUIC listener so each worker gets its own UDP socket and the OS distributes datagrams.

Important notes:

- All workers must share compatible TLS/QUIC configuration and state.
- Multiple workers/instances still require adequate file descriptors and resources.
- With a load balancer in front of Nginx, verify it distributes UDP flows consistently; do not assume TCP listener behavior applies identically to UDP.
- QUIC connection IDs help handle path changes, yet not all UDP middleboxes automatically route them accurately.
- Test multi-worker behavior and reloads in staging before deploying.

## 6. Alt-Svc: how clients discover HTTP/3 support

Many clients begin over TCP HTTPS, receive an `Alt-Svc` header, and subsequently attempt an HTTP/3 connection.

Example response:

```http
HTTP/2 200
Alt-Svc: h3=":443"; ma=86400
Content-Type: text/html
```

Meaning:

- `h3`: alternative service uses HTTP/3.
- `:443`: same current hostname on port 443.
- `ma=86400`: max age in seconds for which the client may cache the alternative service info in this example.

`Alt-Svc` **is not a redirect**. The page URL stays `https://app.example.test/`; browsers can use HTTP/3 transport to access the same origin. Nor is it proof that clients succeeded in connecting over QUIC.

### 6.1. Advertise only after UDP/443 is ready

If Nginx emits `Alt-Svc` while UDP/443 is blocked by a firewall, clients may try HTTP/3 and fall back, causing slow connections or warnings in unstable environments.

Before advertising:

1. Binary has HTTP/3.
2. UDP/443 is listening.
3. Firewalls and load balancers permit UDP.
4. TLS/certificates are valid.
5. Test clients can complete an HTTP/3 handshake.
6. Responses/virtual hosts intended for advertisement emit the right header.

When disabling HTTP/3 or maintaining the UDP path, you can return:

```nginx
add_header Alt-Svc 'clear' always;
```

`Alt-Svc: clear` instructs clients to clear cached alternative services for that origin per protocol rules. Exact client/cache behavior should be tested; it does not replace fixing or closing the UDP listener.

### 6.2. Alt-Svc header can be lost due to add_header inheritance

Nginx follows context inheritance rules for `add_header`. If `server` sets `Alt-Svc` while a `location` declares another `add_header`, parent headers may not inherit as expected in certain versions/configurations.

Check responses across routes:

- Home page.
- APIs.
- Error pages.
- Static locations.
- Proxied locations.

Use `curl -D -` or browser devtools to confirm the header actually appears. Do not read source configs and assume every response advertises H3.

### 6.3. Alt-Svc differs from DNS HTTPS/SVCB records

DNS can publish HTTPS/SVCB records containing service and ALPN hints, yet `Alt-Svc` is a separate HTTP response header mechanism. A website can use `Alt-Svc` without publishing DNS HTTPS records, depending on clients and architecture.

Do not confuse `Alt-Svc` with `Location`:

| Header | Meaning |
| --- | --- |
| `Alt-Svc: h3=":443"` | Client may try an alternative protocol/endpoint for the same origin |
| `Location: https://...` | HTTP redirect to another URL |
| `Strict-Transport-Security` | Browser remembers HTTPS policy for the domain |
| DNS HTTPS/SVCB | DNS publishes service/protocol/endpoint metadata |

## 7. UDP/443: firewalls, load balancers, and NAT

HTTP/3 works only when QUIC packets travel bidirectionally. A spotless Nginx configuration still fails clients if UDP is blocked at any hop.

### 7.1. Open both TCP and UDP

At minimum, a public edge typically requires:

```text
Inbound TCP/443  -> HTTPS, HTTP/2, HTTP/1.1
Inbound UDP/443  -> QUIC, HTTP/3
```

Example listener check on Linux:

```bash
sudo ss -ltnp | grep ':443'
sudo ss -lunp | grep ':443'
```

- `ss -ltnp` checks TCP listening sockets.
- `ss -lunp` checks UDP listening sockets.

Seeing TCP/443 without UDP/443 shows HTTP/2/HTTP/1.1 can work while HTTP/3 lacks a listener.

### 7.2. Firewalls and cloud network ACLs

Inspect every layer:

- Host firewall on the Nginx machine.
- Cloud security groups/firewall rules.
- Network ACLs/subnet routes.
- Kubernetes Services/Ingress controllers.
- Load balancer listeners and target groups.
- Front CDN/WAF or DDoS protection.
- Client-side network firewalls/NATs.

Some load balancers support only TCP/TLS termination, or support UDP only on specific product tiers/listeners. If a load balancer terminates QUIC, Nginx behind it may receive only HTTP/1.1 or HTTP/2 over TCP. If you want QUIC to reach the Nginx origin, pick an architecture that passes UDP appropriately.

**Succeeding with curl on localhost is insufficient proof.** Test from real client networks or the outermost entry points users actually traverse.

### 7.3. NAT and UDP idle timeouts

NATs/firewalls retain UDP state for a finite duration. After prolonged silence, mappings can expire. QUIC includes keepalive/path validation and connection migration, yet cannot force every NAT/middlebox to keep mappings forever.

Symptoms:

- HTTP/3 works initially then fails after idle periods.
- One Wi-Fi network works while a cellular network fails.
- Clients reconnect cleanly after falling back to TCP.
- Outbound UDP reaches the server while return responses never come back.
- A load balancer has a shorter idle timeout than the application expects.

Measure real timeouts and configure QUIC/edge accordingly; do not raise HTTP client keepalive timeouts to fix an expired UDP NAT mapping.

### 7.4. QUIC connection migration

QUIC uses connection IDs to identify connections more independently of the current network path's IP/port pair. This lets endpoints validate and switch to a new path when client IP addresses change, if both sides and networks support it.

Example:

```text
Client on Wi-Fi: 198.51.100.10:50000
       |
       | QUIC connection ID = CID-A
       v
Nginx edge

Client switches to cellular network:
203.0.113.20:62000
       |
       | continues using CID-A / path validation
       v
Nginx edge
```

This is a protocol capability, **not a guarantee that every IP change is seamless**. Firewalls, NATs, load balancers, worker routing, CID handling, and security policies can cause path migration to fail; clients then open a new connection or fall back.

### 7.5. UDP and attack mitigation

Opening UDP/443 widens the surface receiving datagrams. Ensure:

- Appropriate firewalls/security groups and DDoS protection.
- Resource limits, packet rate monitoring, and handshake failure tracking.
- Updated Nginx, TLS library, and operating system.
- Evaluating `quic_retry` to require client address validation before allocating heavy connection state.
- Avoiding logging sensitive payloads or leaving verbose debug enabled unnecessarily.
- Checking UDP amplification and spoofing defenses at the network edge.

## 8. quic_retry: validating source addresses before creating state

QUIC defines Retry packets allowing servers to ask clients to prove reachability at their claimed source address. Nginx provides:

```nginx
quic_retry on;
```

This directive enables QUIC address validation via Retry where appropriate. It reduces the risk of servers being abused to send responses toward spoofed source addresses before validating peer reachability.

Understand:

- Retry is not an HTTP redirect.
- Retry is not an HTTP request retry to a backend.
- Retry does not replace firewalls, DDoS protection, or rate limiting.
- It adds an initial packet round-trip and can affect handshake latency.
- Test compatibility with clients, NATs, and load balancers before enabling broadly.

Example in a QUIC-enabled server:

```nginx
server {
    listen 443 quic reuseport;
    listen 443 ssl;
    http3 on;

    quic_retry on;

    server_name app.example.test;
    ssl_certificate /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;
}
```

Decide whether to enable it based on threat models, traffic, edge capabilities, and measurements; do not treat one directive as a complete DDoS solution.

## 9. 0-RTT early data and replay risks

TLS 1.3 provides early data, commonly called **0-RTT**, allowing clients to send initial data during session resumption. QUIC can use this to reduce latency on certain requests.

However, early data carries **replay risk**: an attacker can capture and replay early data under suitable attack conditions. Therefore, do not assume every request is safe to transmit in 0-RTT.

### 9.1. Disable early data unless the application is designed to be replay-safe

Nginx provides:

```nginx
ssl_early_data off;
```

This is a safe starting point before auditing request semantics. Do not enable early data merely to claim HTTP/3 support.

If there is a clear justification to enable it:

```nginx
ssl_early_data on;

location / {
    proxy_pass http://127.0.0.1:9000;

    # Inform the backend whether the request arrived in TLS early data.
    proxy_set_header Early-Data $ssl_early_data;
}
```

The backend application must inspect the `Early-Data` header per security policy and reject or safely handle non-replay-safe operations. Nginx does not inherently understand the business semantics of `POST /payments` or `POST /orders`.

### 9.2. Do not assume GET is universally safe in every application

HTTP GET is expected to be safe per semantics, yet applications sometimes violate this by:

- Modifying state.
- Confirming or canceling transactions.
- Recording decisive usage counters.
- Executing administrative actions via URLs.
- Dispatching commands to external systems.

Evaluate **actual endpoint behavior**, not HTTP method alone. State-changing requests must have proper authentication, authorization, and replay/deduplication guards.

### 9.3. Early data is not "skipping TLS"

0-RTT still relies on previously established TLS sessions/keys with specific security constraints. It does not transmit plaintext, nor does it guarantee the server accepts the request. Servers can reject early data or clients can fall back to standard handshakes/paths per protocol.

Never enable `ssl_early_data on;` without replay testing and backend coordination.

## 10. HTTP/3 at the edge does not automatically make upstream use HTTP/3

An Nginx reverse proxy can accept HTTP/3 from browsers while forwarding requests to backends over HTTP/1.1:

```text
Browser
  -- HTTP/3 over QUIC/UDP -->
Nginx edge
  -- HTTP/1.1 over TCP -->
Backend API
```

This architecture is valid and widespread. Nginx handles HTTP/3 on the client-facing side; `proxy_pass` uses whatever upstream protocol is supported/configured in the HTTP proxy module. Do not infer that because the client speaks HTTP/3, the backend must also speak HTTP/3.

Example:

```nginx
upstream app_pool {
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
}

server {
    listen 443 quic reuseport;
    listen 443 ssl;
    http2 on;
    http3 on;

    server_name app.example.test;

    ssl_certificate /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    add_header Alt-Svc 'h3=":443"; ma=86400' always;

    location /api/ {
        proxy_pass http://app_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host app.example.test;
    }
}
```

The upstream segment here is HTTP/1.1. If backends support upstream HTTP/2 and your Nginx version/modules support it, configure HTTP proxy accordingly. **Never assume `grpc_pass` or upstream HTTP/2 turns into HTTP/3 simply because the client-facing listener has `http3 on;`.**

### 10.1. gRPC and HTTP/3

Traditional gRPC uses HTTP/2. An Nginx instance can accept HTTP/3 for regular websites/APIs while gRPC continues running over HTTP/2 and dedicated `grpc_pass`. Do not replace gRPC configs with `proxy_pass` or assume gRPC clients automatically switch to HTTP/3.

Verify actual per-service protocols and support across clients, Nginx modules, and backends. Browser-facing HTTP/3 and service-to-service gRPC can be independent deployment requirements.

### 10.2. Load balancing remains upstream logic

When Nginx receives HTTP/3, backend selection can still use round-robin, `least_conn`, `ip_hash`, or hashing in HTTP upstreams. QUIC connection IDs do not automatically pin users to application backends by cookie/session.

With multiple Nginx edges, verify how load balancers distribute UDP/QUIC connections. If QUIC terminates at a CDN, origins may never see the original QUIC connection ID or HTTP/3 transport.

## 11. Fallback to HTTP/2 or HTTP/1.1

Production deployments generally **do not serve HTTP/3 exclusively**. They serve TCP HTTPS in parallel so clients lacking QUIC support or behind UDP-blocking networks can still connect.

### 11.1. Clients can start with TCP and discover HTTP/3

A common flow:

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx edge
    C->>N: HTTPS/TCP (ALPN h2 or http/1.1)
    N-->>C: Response + Alt-Svc: h3=":443"
    Note over C: Cache alternative service
    C->>N: Try QUIC/UDP 443
    alt QUIC works
      N-->>C: HTTP/3 response
    else UDP blocked / handshake fails
      Note over C: Fall back to TCP HTTPS
      C->>N: HTTPS/TCP (h2 or http/1.1)
      N-->>C: HTTP response
    end
```

Exact ordering depends on the client, `Alt-Svc` cache, DNS service records, connection history, and network policies. Server design must keep the TCP HTTPS path working whenever fallback is desired.

### 11.2. Reasons for fallback

- Browser/client does not yet support HTTP/3.
- `curl` build lacks HTTP/3 support.
- UDP/443 blocked by firewall/NAT/ISP.
- QUIC handshake or certificate validation fails.
- Load balancer/CDN lacks UDP/QUIC support.
- `Alt-Svc` not advertised yet or expired.
- Client temporarily marks the alternative service broken after an error.
- Enterprise/proxy policies enforce TCP.

### 11.3. Do not redirect HTTP/3 to HTTP/2

HTTP/3 and HTTP/2 are transport/application mappings for the same origin. Fallback happens via the client choosing an alternative connection without the server returning a URL redirect to "HTTP/2."

The URL stays `https://app.example.test/`. Clients can switch across H3, H2, or H1.1 without users changing URLs.

### 11.4. Do not advertise H3 with UDP-only and no TCP fallback

If a server listens only on QUIC/UDP, clients lacking H3 or on UDP-blocked networks have no TCP HTTPS fallback path. For most public websites, keep both:

```nginx
listen 443 quic reuseport;
listen 443 ssl;
http2 on;
http3 on;
```

If specialized products/devices use HTTP/3 exclusively, that is a deliberate architectural decision to document—not a default public web configuration.

## 12. HTTP/3, HTTP/2, and HTTP/1.1 across CDNs/load balancers

In real topologies, the protocol the browser uses is not necessarily what the Nginx origin sees.

```text
Browser --HTTP/3/QUIC--> CDN
CDN --HTTP/2/TCP-------> Edge Nginx
Edge Nginx --HTTP/1.1-> Backend
```

Or:

```text
Browser --HTTP/2/TCP--> L4 load balancer
L4 load balancer --UDP/TCP passthrough--> Nginx edge
Nginx edge --HTTP/1.1--> Backend
```

Architectures vary. Answer clearly:

1. Where are TLS/QUIC terminated?
2. Is the load balancer L4 UDP passthrough or an HTTP/3-aware proxy?
3. Does Nginx receive TCP or UDP?
4. Through which headers/tracing is client protocol passed to origin, if needed?
5. Where do certificates live and who manages them?
6. Is the UDP path preserved end-to-end across NAT/firewalls?

If a CDN terminates HTTP/3, the Nginx origin does not necessarily need the HTTP/3 module. It only needs to support the protocol the CDN uses when connecting to the origin.

### 12.1. UDP passthrough vs. QUIC termination

**UDP passthrough:** the load balancer forwards datagrams to Nginx without decrypting QUIC. Nginx itself is the QUIC/TLS endpoint and needs certificates and the HTTP/3 module.

**QUIC termination:** the CDN/load balancer accepts QUIC, decodes HTTP/3, and can forward requests to Nginx over HTTP/2 or HTTP/1.1. Nginx never sees client QUIC transport.

Do not mistake a plain UDP listener for an HTTP/3-aware proxy; an intermediary must properly support QUIC behavior to terminate the protocol.

### 12.2. Load balancers must handle connection affinity properly

QUIC connections can change IP/port paths during their lifetime. An L4 load balancer hashing strictly by 5-tuple can require special design when connection migration alters the tuple. QUIC-aware routing, connection ID routing, or equivalent capabilities depend on the specific product.

Do not assume an LB that already supports TCP/UDP automatically handles all QUIC migration cases properly.

## 13. HTTP/3, connection IDs, and timeouts

### 13.1. A QUIC connection is not identical to a UDP datagram

A QUIC connection spans many packets/datagrams over time. A datagram is the UDP transport unit; connections are identified by QUIC mechanisms with connection IDs and protocol state.

Therefore:

- One connection can send many datagrams.
- One datagram can carry multiple QUIC packets.
- One connection can contain multiple HTTP/3 streams.
- QUIC connection idle duration is not Nginx's client or upstream HTTP keepalive timeout.
- A server's listening UDP socket is not a per-client dedicated TCP socket like HTTP/1.1 keepalive.

### 13.2. HTTP keepalive directives do not replace QUIC timeouts

Directives like `keepalive_timeout` in HTTP core govern HTTP connection persistence in their respective context. Upstream `keepalive_timeout` governs idle HTTP connections to backends. They are not a generic control for QUIC idle timeouts.

QUIC transport defines idle timeouts negotiated/managed per protocol and implementation. Nginx HTTP/3 exposes dedicated directives in the HTTP/3 module for certain QUIC parameters. Read the docs for your exact version before tuning; never set `keepalive_timeout 60s;` and assume UDP connections will live 60 seconds.

### 13.3. Distinguishing HTTP idle errors from expired UDP mappings

| Symptom | Layer to inspect |
| --- | --- |
| Client sends new request after response completes; TCP socket closed | HTTP client keep-alive |
| Nginx opens new TCP to backend after every request | HTTP upstream keep-alive |
| QUIC connection drops after silence with no packets | QUIC idle timeout or NAT/firewall UDP timeout |
| UDP requests reach Nginx yet responses never return | Firewall/NAT/routing/UDP load balancer |
| QUIC connection stays alive yet backend returns 504 | HTTP upstream/read timeout and backend latency |
| Browser falls back to H2 after QUIC path fails | `Alt-Svc`, QUIC handshake, and TCP fallback |

## 14. Logging and observing HTTP/3

Nginx access logs remain helpful for processed HTTP requests, yet distinguish **client protocol** from upstream protocol.

Log example:

```nginx
log_format http_protocol_trace
    'time="$time_iso8601" '
    'remote="$remote_addr" '
    'host="$host" '
    'request="$request" '
    'status=$status '
    'http_version="$server_protocol" '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'connection=$connection '
    'connection_requests=$connection_requests';

access_log /var/log/nginx/http-protocol.log http_protocol_trace;
```

`$server_protocol` helps identify which HTTP request version Nginx processed (e.g., HTTP/3, HTTP/2, or HTTP/1.1 depending on build/version). Check actual variable output on your running version; never infer protocol purely from port 443.

`$upstream_addr` only shows the selected backend address. It does not indicate whether upstream also uses HTTP/3. Determine upstream protocol from configuration/modules and backend-side telemetry.

### 14.1. Metrics to monitor

- Ratio of H3/H2/H1.1 requests.
- QUIC handshake success/failure rate.
- UDP packet rate, packet loss, and retransmissions.
- Client TCP fallback rate.
- Request latency p50/p95/p99 by protocol.
- CPU, memory, and connection/stream counts.
- HTTP 4xx/5xx statuses and upstream failures.
- TLS/certificate/ALPN error rates.
- Firewall/dropped packet counts, if exposed by infrastructure.
- Log volume and error patterns.

Never judge H3 solely by total request counts. If clients repeatedly attempt UDP and fall back, final requests may succeed while handshake user experience suffers.

### 14.2. Packet captures cannot read plaintext HTTP

You can run:

```bash
sudo tcpdump -ni any udp port 443
sudo tcpdump -ni any tcp port 443
```

Packet captures verify whether UDP/TCP packets reach the interface, direction, and timing. QUIC encrypts most transport/application data, so standard captures cannot reveal HTTP paths/headers in plaintext. Combine with access logs, browser devtools, verbose curl, or suitable QUIC analysis tools.

### 14.3. Missing access logs do not prove zero UDP traffic

If UDP packets arrive yet the QUIC handshake fails to complete, Nginx may not emit an HTTP access log entry. Cross-check:

- UDP listener.
- Firewall counters.
- Packet captures.
- Error log at appropriate severity.
- Verbose client output.
- Edge or load balancer QUIC handshake metrics.

Never check only access logs and conclude clients never sent QUIC packets.

## 15. Lab: configuring Nginx HTTP/3 and testing fallback

This lab requires an Nginx binary built with the HTTP/3 module and a compatible TLS library. If your current machine lacks one, use a staging VM/container with a supporting build; **you cannot give an unsupported binary HTTP/3 capabilities through config alone**.

### 15.1. Verify before writing configuration

```bash
nginx -v
nginx -V
curl -V
```

Verify:

- Nginx version and configure args include the HTTP/3 module.
- Build uses a QUIC-compatible TLS library.
- `curl -V` lists HTTP/3 among capabilities/features (build-dependent).
- Valid lab certificate for `h3.lab.example.test`.
- TCP/443 and UDP/443 can be opened in the lab.
- If running in a container, publish both TCP and UDP on port 443.

If `curl` lacks HTTP/3 support, do not treat a `curl --http3-only` failure as an Nginx bug; use an H3-capable client or install a supporting curl build in the lab.

### 15.2. Lab Nginx configuration

Place the following server block in the `http` context of your lab instance. Ensure lab-generated certificate/key and appropriate read permissions exist:

```nginx
server {
    listen 127.0.0.1:443 quic reuseport;
    listen 127.0.0.1:443 ssl;

    http2 on;
    http3 on;

    server_name h3.lab.example.test;

    ssl_certificate     /etc/nginx/certs/h3-lab-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/h3-lab-privkey.pem;

    ssl_protocols TLSv1.2 TLSv1.3;

    add_header Alt-Svc 'h3=":443"; ma=60' always;

    location / {
        default_type text/plain;
        return 200 "hello from nginx\nprotocol=$server_protocol\n";
    }
}
```

`127.0.0.1` binds the lab to loopback on the host. When testing from another machine, bind the proper interface IP and adjust firewalls; never switch to public listeners without validating certificates, DNS, and security policies.

### 15.3. Load config and verify both listeners

```bash
sudo nginx -t
sudo nginx -s reload

sudo ss -ltnp | grep ':443'
sudo ss -lunp | grep ':443'
```

Expect both a TCP listener and a UDP listener on port 443 per config. If UDP is missing, check error logs, bind permissions, port conflicts, and build/module support.

### 15.4. Add lab hostname to curl tests

Use `--resolve` to point the hostname to loopback without altering system-wide DNS.

Force HTTP/3 test:

```bash
curl -v --http3-only \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

If the certificate uses a lab CA, supply the trusted CA:

```bash
curl -v --http3-only \
  --cacert /etc/nginx/certs/lab-ca.pem \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

`--http3-only` forces the client to use HTTP/3; if curl lacks H3 or UDP/QUIC fails, the request errors rather than silently proving fallback.

### 15.5. Test HTTP/2 over TCP

```bash
curl -v --http2 \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

If the lab certificate uses an internal CA, add `--cacert` as above. Verbose output reveals the negotiated protocol if your curl build supports it and the handshake succeeds.

### 15.6. Test HTTP/1.1 over TCP

```bash
curl -v --http1.1 \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  https://h3.lab.example.test/
```

For the same hostname/certificate, Nginx can serve H1.1, H2, and H3 over their respective transports.

### 15.7. Test fallback and Alt-Svc

First access over TCP HTTPS to receive `Alt-Svc`:

```bash
curl -v --http2 \
  --resolve h3.lab.example.test:443:127.0.0.1 \
  --alt-svc ./h3-alt-svc-cache.txt \
  https://h3.lab.example.test/
```

Then use a curl client supporting `Alt-Svc` caching and HTTP/3 to retry according to build capabilities. Exact `Alt-Svc` cache syntax and behavior vary by curl version; check `curl --help all` and `curl -V`.

To deliberately test fallback, block UDP/443 in the lab environment and run an H3-capable client in fallback mode (without `--http3-only`). Expect the client to use TCP HTTPS when alternative services and fallback are supported. **Never alter firewalls on production or live service machines to run this test.**

### 15.8. Analyzing results

| Test | Expected result | If it fails, check |
| --- | --- | --- |
| `nginx -t` | Valid configuration | Module/version, directives, certificate paths |
| TCP listener 443 | TCP socket present | `listen 443 ssl`, bind address, port conflicts |
| UDP listener 443 | UDP socket present | `listen 443 quic`, build, firewall/local port |
| `curl --http2` | HTTP/2 over TLS/TCP | ALPN, certificate, HTTP2 config |
| `curl --http1.1` | HTTP/1.1 over TLS/TCP | TLS listener and certificate |
| `curl --http3-only` | HTTP/3 over QUIC/UDP | curl H3 support, Nginx module, UDP path, TLS 1.3 |
| `Alt-Svc` response | `h3=":443"` header | `add_header` inheritance, response status, right virtual host |
| UDP blocked, client falls back | TCP HTTPS still succeeds | TCP listener, fallback behavior, `Alt-Svc`/client cache |

## 16. Layer-by-layer troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `nginx -t` reports unknown directive `http3` | Binary lacks HTTP/3 module or unsupported version | `nginx -v`/`nginx -V`, build flags |
| `listen 443 quic` errors | Incompatible module/build or syntax | Verify version, module, build docs |
| HTTP/2 works, HTTP/3 does not | TCP/443 open yet UDP/443 blocked or not listening | `ss -lunp`, firewall counters, packet capture |
| UDP listener exists yet clients fail handshake | Firewall/NAT/LB, TLS library, cert, ALPN, or client support | Test externally, inspect verbose curl and error log |
| `curl --http3-only` reports unsupported | curl binary not built with H3 | `curl -V`, use a supporting client |
| Browser skips H3 despite server enablement | Missing `Alt-Svc`, UDP blocked, alt-svc cache, or client policy | Check response headers, browser devtools, network path |
| H3 works locally yet fails through CDN | CDN lacks/disables QUIC, UDP listener, or rules | Check where protocol terminates and CDN product settings |
| H3 works yet origin logs show only HTTP/2 | CDN/LB terminates QUIC and uses H2 to origin | Check architecture per hop |
| H3 handshake fails certificate check | Invalid certificate/SNI/chain | Check hostname, cert chain, trust store |
| H3 works yet HTTP/2 fails | TCP listener/ALPN/HTTP2 config | `listen 443 ssl`, `http2 on`, TLS |
| H3 requests time out when idle | QUIC idle timeout, NAT/firewall UDP timeout | Check per-hop keepalives/timeouts and paths |
| Switching Wi-Fi to 4G drops connection | Path migration unsupported across middlebox/LB or path validation fails | Test other networks, LB routing, connection IDs |
| Multi-worker shows unstable QUIC packet handling | UDP listener/`reuseport`/worker routing | Check `reuseport` and OS/Nginx version |
| `Alt-Svc` present on root yet missing on API routes | `add_header` inheritance overridden in `location` | `nginx -T` and curl each route |
| Nginx returns HTTP/3 yet backend is slow | Backend/DB/upstream latency | `$upstream_response_time` and backend metrics |
| UDP packets arrive yet no access logs | QUIC handshake failed before HTTP request or errored pre-HTTP layer | Packet capture, error log, client trace |
| QUIC CPU higher than TCP | TLS/crypto/packet overhead, traffic profile, or build | Benchmark H2/H3 on identical workload |
| Nginx lacks UDP socket after reload | Listener config not loaded, port conflict, or missing module | `nginx -t`, `nginx -T`, `ss` |
| HTTP/3 returns 421 or wrong virtual host | SNI/authority/server selection or proxy/CDN routing | Check hostname/SNI and default server |
| Non-H3 clients fail to access site | Missing TCP fallback | Keep `listen 443 ssl` and test H2/H1.1 |
| Enabling 0-RTT duplicates writes | Early data can be replayed | Disable early data or build idempotency/replay defense |

### 16.1. Short investigation sequence

1. **Client support:** does curl/browser support HTTP/3?
2. **Nginx build:** are the HTTP/3 module and QUIC TLS library ready?
3. **Listeners:** are both UDP/443 and TCP/443 listening?
4. **Network:** can UDP flow bidirectionally through firewalls/NATs/LBs/CDNs?
5. **TLS/ALPN:** are certificates valid, TLS 1.3 enabled, and `h3` negotiated?
6. **Discovery:** did the client receive `Alt-Svc` or H3 discovery hints?
7. **HTTP layer:** are virtual host, route, headers, and responses right?
8. **Upstream:** are backend protocol, latency, and status healthy?
9. **Fallback:** when UDP is blocked, does TCP HTTPS still succeed?

## 17. Production HTTP/3 deployment checklist

1. Verify Nginx version and HTTP/3 module in the running binary.
2. Verify the TLS library supports QUIC for your build.
3. Prepare certificates, private keys, hostnames, chains, and renewal workflows.
4. Configure QUIC listener on UDP/443 and HTTPS listener on TCP/443.
5. Enable HTTP/2 on TCP to support client fallback.
6. Enable HTTP/3 using syntax matching your Nginx version.
7. Use `reuseport` appropriately for multi-worker setups; test OS and load balancers.
8. Open UDP/443 across host firewalls, cloud security groups, network ACLs, Kubernetes, and CDN/LB.
9. Confirm bidirectional UDP reachability from representative client networks.
10. Emit `Alt-Svc` only once the H3 endpoint is genuinely ready.
11. Verify `add_header` across every location/response needing advertisement.
12. Evaluate `quic_retry`, UDP DDoS protection, and resource limits.
13. Keep `ssl_early_data off` until tested replay defenses exist.
14. Check QUIC idle timeouts, NAT/firewall timeouts, and connection migration.
15. Document protocols per hop; do not assume client-facing HTTP/3 makes upstream use H3.
16. Test gRPC/WebSocket/APIs separately per their protocols and modules.
17. Measure H3/H2/H1.1 share, handshakes, fallback rate, packet loss, latency, and resources.
18. Test across networks: LAN, Wi-Fi, cellular, VPNs, and enterprise networks with UDP filtering.
19. Maintain working TCP HTTPS and a rollback plan for `Alt-Svc`.
20. Run `nginx -t`, check `nginx -T`, listeners, curl tests, and staging before rollout.

## 18. Applied exercises with answers

**Q1.** Does HTTP/3 run directly over TCP?

**Answer:** No. HTTP/3 runs over QUIC, and QUIC uses UDP. HTTP/2/HTTP/1.1 can continue running over TLS/TCP in parallel.

**Q2.** TCP/443 is open on the firewall, yet UDP/443 is closed. Can browsers use HTTP/3?

**Answer:** Normally they cannot establish QUIC directly to the server over that path. H2/H1.1 over TCP can still work if the TCP listener is enabled.

**Q3.** Why does HTTP/3 require TLS 1.3?

**Answer:** QUIC integrates TLS 1.3 into its transport handshake and uses it for authentication and key establishment. QUIC does not use TLS 1.2.

**Q4.** `nginx -v` shows a recent version; can we conclude HTTP/3 is enabled?

**Answer:** No. Verify the HTTP/3 module, build flags, TLS library, listener config, and client handshakes.

**Q5.** Is `Alt-Svc: h3=":443"` a browser redirect to another URL?

**Answer:** No. It advertises an alternative service/protocol for the same origin; the URL stays unchanged. Clients decide whether to try H3 based on capability and policy.

**Q6.** Why does Nginx need both `listen 443 quic reuseport;` and `listen 443 ssl;`?

**Answer:** The QUIC listener accepts UDP/443, while the SSL listener accepts TCP/443 to serve H2/H1.1 and fallback. Both transports share the port number yet are distinct sockets.

**Q7.** Browsers speak HTTP/3 to Nginx. Must the backend speak HTTP/3?

**Answer:** No. Nginx can terminate HTTP/3 at the edge and proxy to the backend over HTTP/1.1 or another independently supported/configured upstream protocol.

**Q8.** Does `proxy_http_version 1.1;` switch the client-facing listener to HTTP/1.1?

**Answer:** No. It controls the protocol Nginx uses when proxying to upstream, not the protocol clients use to connect to Nginx.

**Q9.** Do QUIC connection IDs mean clients changing networks never drop connections?

**Answer:** No. Connection IDs assist migration, yet require path validation and compatible middleboxes/LBs; connections can still break.

**Q10.** Why can HTTP/3 keep other streams moving when one packet drops, whereas HTTP/2 over TCP sees broader impact?

**Answer:** QUIC tracks reliability/ordering per stream rather than across one shared TCP byte stream; losing a packet without another stream's data does not automatically block that stream. Congestion/flow control can still affect throughput.

**Q11.** Should `ssl_early_data on;` be enabled on all APIs to cut latency?

**Answer:** No. Early data carries replay risks. Enable only when operations are audited as replay-safe, the backend processes `Early-Data`, and anti-replay guards exist.

**Q12.** Local curl HTTP/3 succeeds, yet external Internet clients fail. Where should you look first?

**Answer:** UDP/443 through firewalls, cloud ACLs, NATs, CDNs, and load balancers; test from real client networks, not just loopback.

**Q13.** A CDN terminates HTTP/3 and connects to origin over HTTP/2. Must the Nginx origin be built with HTTP/3?

**Answer:** No. The origin only needs the protocol the CDN uses on the CDN→origin hop; QUIC ends at the CDN.

**Q14.** Packet captures show UDP/443 traffic yet no access logs appear. Can we conclude Nginx isn't receiving packets?

**Answer:** No. Packets may reach the interface while QUIC handshakes fail or error before reaching the HTTP request layer. Check error logs, client traces, and QUIC handshakes.

**Q15.** HTTP/3 is enabled without `listen 443 ssl;`. What happens to clients lacking QUIC support?

**Answer:** Those clients have no TCP HTTPS fallback path on that listener. Public websites typically keep TCP HTTPS in parallel.

**Q16.** H3 works while upstream still uses HTTP/1.1. Is this a misconfiguration?

**Answer:** No. Client-facing and upstream protocols are independent hops. This setup is completely valid if backend and Nginx are designed that way.

## 19. Key takeaways when deploying

HTTP/3 succeeds only when **all four groups of conditions are met**:

- **Build and TLS:** Nginx has the HTTP/3 module, a QUIC-capable TLS library, valid certificates, and TLS 1.3.
- **Network:** UDP/443 is open and flows bidirectionally across firewalls, NATs, CDNs/load balancers.
- **Discovery and clients:** `Alt-Svc` or equivalent discovery lets clients attempt H3; clients support it.
- **Fallback and operations:** TCP/443 continues serving H2/H1.1, with logs/metrics and QUIC troubleshooting workflows.

**Conclusion:** HTTP/3 is HTTP running over QUIC/UDP, with TLS 1.3 and new transport-layer stream multiplexing. Nginx needs a supporting build, open UDP/443, a QUIC listener running alongside HTTPS/TCP, and timely H3 advertisement. Keep HTTP/2 and HTTP/1.1 available as fallback paths when UDP is blocked. Measure success by handshakes, fallback ratios, latency, and real-network stability—not just by whether `nginx -t` accepts the configuration.

## References

- [Nginx — ngx_http_v3_module](https://nginx.org/en/docs/http/ngx_http_v3_module.html)
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Nginx — ngx_http_core_module: listen](https://nginx.org/en/docs/http/ngx_http_core_module.html#listen)
- [Nginx — ngx_http_headers_module: add_header](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header)
- [Nginx — ngx_http_ssl_module: ssl_early_data](https://nginx.org/en/docs/http/ngx_http_ssl_module.html#ssl_early_data)
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000)
- [RFC 9001 — Using TLS to Secure QUIC](https://www.rfc-editor.org/rfc/rfc9001)
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204)
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838)
