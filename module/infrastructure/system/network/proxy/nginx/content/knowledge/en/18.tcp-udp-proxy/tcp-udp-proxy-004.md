# Forwarding UDP Datagrams and Managing Sessions

## 1. Problem: UDP Is Connectionless, Yet the Proxy Still Needs to Track Sessions

UDP (User Datagram Protocol) sends data in independent **datagrams**. Unlike TCP, UDP performs no three-way handshake, establishes no ordered byte stream, and does not automatically retransmit lost datagrams. An application sends a datagram and may receive zero, one, or multiple response datagrams depending on the protocol.

Nginx can forward UDP at the transport layer using the **Stream module**. However, to group datagrams from the same client, return responses to the right destination, and release state at the right time, Nginx must maintain an internal state called a **UDP session**.

~~~text
Client A (IP:port)
       │ datagram #1
       │ datagram #2
       │
       ▼
Nginx Stream listener (UDP)
       │
       ├── create/lookup UDP session for client tuple
       ├── select upstream peer
       ├── send datagram to peer
       ├── receive response datagram
       └── forward response to client
       │
       ▼
Backend UDP service
~~~

Key point: Nginx's UDP session is **temporary proxy state**, not a handshaken UDP connection. The session helps Nginx correlate datagrams and responses over a time window. It can end once the expected number of responses has been received or when the timeout expires.

This lesson belongs to the **TCP/UDP Proxy** chapter of the **NETWORK_PROXY_NGINX** module. The content ties into practicing Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; the UDP portion extends to DNS, syslog, game telemetry, service discovery, and datagram protocols in front of backends.

**Learning objectives:**

- Distinguish UDP datagrams from TCP byte streams and understand UDP's delivery guarantee limits.
- Configure a `stream` listener with `listen ... udp` and forward with `proxy_pass`.
- Understand why `reuseport` matters when multiple workers handle UDP together.
- Manage the pseudo-session lifecycle with `proxy_timeout`, `proxy_requests`, and `proxy_responses`.
- Select upstream peers, understand the impact of NAT/source ports, and maintain consistency.
- Protect UDP listeners using ACLs, session limits, firewalls, and load controls.
- Log sessions, measure bytes/latency, and diagnose timeouts, datagram loss, and misrouting.
- Test UDP proxies using `dig`, `nc`, or specialized clients in a lab environment.

## 2. How Do UDP Datagrams Differ from TCP Streams?

| Characteristic | UDP | TCP |
|---|---|---|
| Data unit | Individual datagram/message | Continuous byte stream |
| Connection handshake | No transport handshake | TCP handshake |
| Ordering | Arrival order not guaranteed | TCP orders bytes sequentially |
| Reliability | Delivery not guaranteed automatically | Has ACKs and retransmissions |
| Congestion control | Built by application/protocol or other mechanisms | TCP has congestion control |
| Boundaries | Preserves datagram boundaries | Does not preserve message boundaries |
| Packet loss | Datagrams may be lost | TCP retransmits to recover the byte stream |
| State in Nginx | Proxy-managed UDP pseudo-session | TCP connection/session |

UDP suits DNS, NTP, some syslog, media, gaming, discovery, and protocols that handle packet loss or deadlines themselves. UDP does not automatically make data faster in every case; the application must decide how to handle loss, duplication, reordering, and timeouts.

### 2.1. What does the Nginx Stream proxy do?

The Stream module forwards data at the transport layer. For UDP, Nginx can:

1. Receive datagrams on a UDP address/port.
2. Identify the client source address and source port.
3. Look up or create session state for the client.
4. Select a server in an upstream group.
5. Send the datagram to the upstream.
6. Receive response datagrams and send them back to the client.
7. Close the session upon completion per configuration or timeout expiration.

Nginx does not inspect DNS records, NTP timestamps, game packets, or business schemas. `proxy_pass` only forwards datagrams; to filter by content, authenticate at the application layer, or transform payloads, a protocol-aware component is required.

### 2.2. A datagram can have zero, one, or multiple responses

| Protocol pattern | Example | Session considerations |
|---|---|---|
| One request, one response | Standard DNS query/response | `proxy_requests 1; proxy_responses 1;` |
| One request, no response | Telemetry/fire-and-forget | Can use `proxy_responses 0;` and a suitable timeout |
| One request, multiple responses | Certain discovery/service protocols | Set expected response count per protocol or rely on timeout |
| Multiple requests in one session | Certain multi-datagram UDP exchanges | Choose appropriate `proxy_requests` and sufficiently long timeout |

Do not assume every UDP protocol follows a one-request/one-response pattern. Setting the wrong response count can terminate sessions prematurely or retain state longer than needed.

## 3. How Is a UDP Session Formed in Nginx?

### 3.1. A session is a temporary mapping by client endpoint

Nginx uses the client's address and port to distinguish datagram flows. Datagrams from the same source IP and source port can be handled within the same UDP session, allowing Nginx to associate subsequent datagrams with the corresponding state and upstream.

~~~text
Client 192.0.2.25:53001
       │
       ├── datagram #1 ───────┐
       ├── datagram #2 ───────┤
       └── datagram #3 ───────┤
                              ▼
                       UDP session A
                       upstream peer 10.0.0.53:53
                              │
                              ├── response #1
                              └── response #2
~~~

If the client changes its source port, for example after NAT rebinding or opening a new socket, Nginx may treat it as a different client endpoint and create a new session. A UDP session is not synonymous with a user session, login session, or backend business session.

### 3.2. High-level lifecycle

~~~text
First datagram from client
          │
          ▼
   Create UDP session
          │
          ▼
   Select upstream peer
          │
          ├──── forward datagram to upstream
          │
          ├──── receive response and return to client
          │
          ├──── continue receiving datagrams from client
          │
          ▼
 Received expected responses?
          │
    ┌─────┴─────┐
    │           │
   Yes          No
    │           │
    ▼           ▼
  End        Wait for next datagram
 session     or proxy_timeout
                │
                ▼
          Timeout expired?
             │
         Yes └──> End session
~~~

This is a high-level model. When a session ends also depends on `proxy_requests`, `proxy_responses`, the count of sent/received datagrams, and `proxy_timeout`.

### 3.3. Why does UDP need reuseport with multiple workers?

In Nginx, each worker process handles the events and session state it owns. If datagrams from the same client endpoint are dispatched to a different worker, that worker may lack the initial session state.

Therefore, Nginx recommends using the `reuseport` parameter on UDP listeners so datagrams from the same address/port are consistently routed to the same worker on operating systems that support it.

~~~nginx
stream {
    server {
        listen 127.0.0.1:5353 udp reuseport;
        proxy_pass 127.0.0.1:5354;
    }
}
~~~

`reuseport` creates a separate listening socket per worker and lets the kernel distribute datagrams. It is not an upstream parameter and is not a UDP delivery/reliability guarantee.

- On Linux and some operating systems supporting `SO_REUSEPORT`, the kernel can distribute datagrams by flow/socket tuple.
- On platforms lacking a suitable distribution mechanism, guaranteeing that packets from the same client endpoint hit the same worker may be limited; a single-worker configuration is an option to evaluate if session affinity is mandatory.
- Do not enable `reuseport` mechanically without verifying the OS, kernel, and network architecture.

### 3.4. Multiple workers do not mean one UDP session runs in parallel

A UDP session is processed within the state of the worker that owns that session. `reuseport` maintains affinity for datagrams sharing a client endpoint; it does not split datagrams of the same session across multiple workers for parallel processing.

If one client emits a very high datagram rate on a single source tuple, one worker can become a hotspot. Monitor load distribution, session count, and datagram rate per worker.

## 4. Minimal UDP Proxy Configuration

### 4.1. Enable the Stream module

The Stream module has been available since Nginx 1.9.0; UDP proxying support has existed since 1.9.13. This module is not built by default in every Nginx distribution.

Check the binary:

~~~bash
nginx -V
nginx -t
~~~

In the build output, look for `--with-stream` or matching dynamic module details. If the distribution packages the Stream module separately, load it according to package instructions, such as with `load_module` in the `main` context; `.so` file paths vary by OS/package.

The `stream {}` block is a sibling of `http {}` at the top-level configuration context. Do not place `stream {}` inside `http {}`.

### 4.2. Basic UDP forwarding example

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

stream {
    upstream udp_backend {
        server 10.20.0.21:9000;
    }

    server {
        listen 127.0.0.1:9001 udp reuseport;

        proxy_pass udp_backend;
        proxy_timeout 30s;
    }
}
~~~

Explanation:

- `listen 127.0.0.1:9001 udp reuseport;` creates a UDP listener on loopback only for testing.
- `upstream udp_backend` declares the UDP backend address.
- `proxy_pass udp_backend;` forwards datagrams to the upstream group.
- `proxy_timeout 30s;` closes the session if no read/write activity occurs within the timeout according to Stream proxy rules.

This is a minimal illustrative configuration. The backend must actually listen on UDP port 9000 and understand the client's payload. Nginx does not convert a UDP backend into a TCP service or vice versa.

### 4.3. Distinguishing UDP and TCP listeners

The two server blocks below share the same port number but use different transport protocols:

~~~nginx
stream {
    server {
        listen 127.0.0.1:5353 udp reuseport;
        proxy_pass 10.20.0.53:53;
    }

    server {
        listen 127.0.0.1:5353;
        proxy_pass 10.20.0.53:53;
    }
}
~~~

The first listener accepts UDP; the second accepts TCP. UDP and TCP have separate socket spaces, so they can share port 5353 on the same address if the OS permits and there is no conflicting configuration.

The two listeners do not translate protocols between each other. UDP clients must hit the UDP listener; TCP clients must hit the TCP listener.

## 5. Managing Sessions with proxy_timeout, proxy_requests, and proxy_responses

These three directives determine how Nginx holds, reuses, and ends UDP session state. They are not application timeouts or retries.

### 5.1. proxy_timeout: maximum silence interval

~~~nginx
proxy_timeout 10s;
~~~

`proxy_timeout` sets the timeout between two successive read or write operations on client or upstream connections. If no data is transmitted during this interval, the session is closed.

It does not mean:
- A datagram must finish processing within exactly 10 seconds from when the client sent it.
- Nginx will automatically retransmit lost datagrams.
- Every session has a 10-second maximum lifetime from creation even when traffic continues flowing.
- The backend has been health-checked just because a UDP socket was created successfully.

A session can outlive `proxy_timeout` in total duration if steady activity continues. Conversely, a session can end after 10 seconds of inactivity even if the client keeps its UDP socket open locally.

### 5.2. proxy_responses: expected number of response datagrams

~~~nginx
proxy_responses 1;
~~~

`proxy_responses` sets the number of datagrams Nginx expects from the upstream in response to a client datagram when using UDP. It hints when to end the session.

- If set to `1`, Nginx expects one response datagram per client datagram.
- If omitted, the number of responses is not limited by this directive by default.
- If set to `0`, Nginx does not expect a response; if a response arrives before the session ends, it is still processed per module rules.

Do not set `proxy_responses 1` for protocols that send multiple response datagrams per request. Also do not confuse expected response count with how many requests a client is allowed to send.

### 5.3. proxy_requests: client datagrams before unbinding the session

~~~nginx
proxy_requests 1;
~~~

`proxy_requests` sets the number of client datagrams after which the binding between the client and the current UDP stream session is dropped. After receiving the configured count, the next datagram from the same client endpoint starts a new session.

Example with `proxy_requests 1`:
1. The client sends the first datagram; Nginx creates/looks up session A.
2. That datagram is forwarded to the upstream.
3. The binding for subsequent client datagrams is detached at the configured threshold.
4. Next datagrams from the same client endpoint can start a new session, while session A may still wait for its expected response or timeout.

The default is `0`, meaning bindings are not detached by client datagram count. Only use a non-zero value when the protocol's request/response model is well understood.

### 5.4. Quick selection table

| Protocol / exchange pattern | proxy_requests | proxy_responses | Notes |
|---|---:|---:|---|
| One request datagram, one response | 1 | 1 | Fits standard DNS over UDP |
| One request datagram, no response | 1 | 0 | Fire-and-forget; needs proper timeout and logging |
| Multiple requests in one session, one response each | Per protocol design | 1 | Do not detach binding too early if affinity is needed |
| One request, multiple responses | Per protocol design | Expected response count | May need a sufficiently long timeout |
| Continuous/stream-like datagram traffic | 0 or protocol-specific | Protocol-specific or unlimited | Manage idle timeouts and resources carefully |

These values are starting points. Test with packet captures and real clients, since actual response counts and session termination timing depend on the application protocol.

### 5.5. When does a session end?

A UDP session can end when:
- Nginx has forwarded the session's client datagrams and received the expected number of responses.
- The session has no activity for `proxy_timeout`.
- The client/upstream socket encounters an error or the session is closed by system mechanisms.
- Another upstream/session management mechanism actively drops the session in supporting versions/features.

Nginx does not verify that the response payload is valid at the business layer. If the backend sends a malformed datagram with the expected count, the proxy layer cannot tell whether the response is semantically valid.

### 5.6. Version support and defaults to check

Important version milestones:
- The Stream module appeared in Nginx 1.9.0; UDP listeners and UDP proxying arrived in 1.9.13.
- `proxy_responses` arrived in 1.9.13.
- `proxy_requests` arrived in 1.15.7.
- `reuseport` depends on OS/kernel support for the socket option.

`proxy_timeout` commonly defaults to 10 minutes; `proxy_requests` defaults to 0; if `proxy_responses` is omitted, response count is not capped by this directive. Do not rely on defaults when a protocol has tight deadlines or a strict response count model.

Check `nginx -V`, module packages, and version-specific docs before deploying. An unsupported directive will cause `nginx -t` to fail.

## 6. Practical Example: Forwarding DNS over UDP and TCP

DNS is easy to observe because a UDP query typically has one request datagram and one response datagram. DNS also supports TCP; when a UDP response is truncated or the client needs TCP transport, the client makes a separate TCP query.

### 6.1. Loopback-only DNS proxy configuration

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

stream {
    upstream dns_udp_backend {
        server 10.20.0.53:53;
        server 10.20.0.54:53;
    }

    upstream dns_tcp_backend {
        server 10.20.0.53:53;
        server 10.20.0.54:53;
    }

    # A typical UDP DNS query receives one DNS response datagram.
    server {
        listen 127.0.0.1:5353 udp reuseport;

        proxy_pass dns_udp_backend;
        proxy_connect_timeout 1s;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
    }

    # DNS over TCP is a separate listener, not an automatic fallback from UDP.
    server {
        listen 127.0.0.1:5353;

        proxy_pass dns_tcp_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
~~~

In the example:
- Clients testing UDP to `127.0.0.1:5353` hit the UDP server block.
- Clients using TCP on the same port enter the TCP server block.
- Real DNS backends listen on `10.20.0.53:53` and `10.20.0.54:53`.
- `proxy_requests 1` detaches the binding after one client datagram.
- `proxy_responses 1` indicates each query datagram typically expects one response.
- `proxy_timeout 5s` caps the idle gap of the lab UDP DNS session.

This is a lab configuration. Replace backend addresses with authorized internal DNS resolvers. Do not bind an unrestricted DNS forwarder on public interfaces; open DNS resolvers can be abused for traffic amplification.

### 6.2. Testing with dig

~~~bash
dig @127.0.0.1 -p 5353 example.com A +time=2 +tries=1
~~~

Test TCP separately:

~~~bash
dig @127.0.0.1 -p 5353 example.com A +tcp +time=3 +tries=1
~~~

If UDP queries succeed while TCP fails, check the TCP listener, upstream firewall, and backend DNS TCP support. Nginx does not automatically convert a UDP packet into a TCP query upon receiving a truncated response; the DNS client initiates a separate TCP query according to DNS logic.

### 6.3. Observing packets

You can use `tcpdump` in the lab:

~~~bash
sudo tcpdump -ni any 'udp port 5353 or udp port 53'
~~~

Observe:
- Client datagram arriving at the Nginx listener.
- Datagram sent by Nginx to the upstream.
- Upstream response returning to Nginx.
- Response sent by Nginx back to the client.

When testing on shared hosts, filter by specific interface/IP to avoid unrelated DNS traffic. Packet captures can contain domain names and sensitive metadata; store and share them per security policy.

## 7. Upstream Peer Selection and UDP Load Balancing

### 7.1. Default round robin

Declare multiple servers in the upstream group:

~~~nginx
stream {
    upstream game_udp_backend {
        server 10.30.0.11:7000;
        server 10.30.0.12:7000;
        server 10.30.0.13:7000;
    }

    server {
        listen 127.0.0.1:7001 udp reuseport;
        proxy_pass game_udp_backend;
        proxy_timeout 60s;
    }
}
~~~

If no other load-balancing method is configured, Nginx uses round robin by default to pick an upstream peer for a new session. Datagrams belonging to the same session continue using that session's upstream state; Nginx does not randomly pick a different peer for each datagram within the same session.

This matters for protocols where the backend maintains temporary state per client endpoint. If each datagram went to a different backend, the backend would not understand the ongoing exchange.

### 7.2. Hashing by client to preserve affinity across sessions

If new sessions from the same client IP should tend to reach the same backend, consider hashing:

~~~nginx
stream {
    upstream game_udp_backend {
        hash $remote_addr consistent;

        server 10.30.0.11:7000;
        server 10.30.0.12:7000;
        server 10.30.0.13:7000;
    }

    server {
        listen 127.0.0.1:7001 udp reuseport;
        proxy_pass game_udp_backend;
        proxy_timeout 60s;
    }
}
~~~

`hash $remote_addr consistent` maps source IPs to peers via consistent hashing. When backends are added or removed, consistent hashing reduces the number of remapped keys compared to standard hashing; it does not guarantee every client stays on the same backend if topology changes or a server becomes unavailable.

Hashing by IP is not always ideal:
- Many users behind the same NAT/public IP can pile onto one backend.
- When a client switches networks or source IP, its mapping changes.
- A high-traffic client can create a hotspot.
- Hashing does not replace a shared session store or backend state synchronization.

### 7.3. Hashing by IP and port

If the protocol identifies endpoints by both source IP and source port, consider a combined key:

~~~nginx
upstream game_udp_backend {
    hash $remote_addr:$remote_port consistent;

    server 10.30.0.11:7000;
    server 10.30.0.12:7000;
}
~~~

This separates different client sockets behind a single NAT IP. However, source ports can change when clients reconnect, NAT mappings expire, or devices switch networks, changing the hash key. Base your key on stable identifiers actually observable by the system, and never assume a UDP source port is a user ID.

### 7.4. Considering max_conns, max_fails, and health checks

Upstream parameters such as `weight`, `max_conns`, `max_fails`, and `fail_timeout` can influence peer selection and failure tracking depending on module version/features. However, UDP lacks an application handshake like TCP:
- Creating a UDP socket or calling connect at the proxy does not prove the backend application is processing properly.
- A backend may drop datagrams silently, giving no response to distinguish from packet loss or logic errors.
- Proxy-layer timeouts are not protocol-aware health checks.

For critical UDP services, use protocol-aware health probes, backend metrics, or dedicated health checking systems. Never rely solely on whether a UDP upstream socket could be created.

## 8. NAT, Source Address, and How Backends Identify Clients

### 8.1. Backends usually see Nginx's address

In a standard proxy setup, Nginx creates an outbound socket to the upstream. The backend normally sees Nginx's socket source IP/port, not the original client address automatically.

~~~text
Client 198.51.100.20:54000
       │
       │ UDP datagram
       ▼
Nginx 10.0.0.10:ephemeral
       │
       │ new UDP datagram on upstream hop
       ▼
Backend 10.0.0.53:9000

Backend sees Nginx's source (10.0.0.10) by default,
not the original client (198.51.100.20) automatically.
~~~

If the backend needs to identify the original client, an explicit design is required:

- An application protocol field carrying authenticated client metadata/identity.
- PROXY protocol if both Nginx and the backend support the same version/transport framing.
- Transparent proxying with `proxy_bind ... transparent` and matching routing/capabilities.

Do not inject arbitrary headers into a UDP payload if the backend protocol does not understand that format.

### 8.2. PROXY protocol must be supported by the backend

Nginx Stream proxy can send PROXY protocol to upstreams via `proxy_protocol`. PROXY protocol v2 is a binary format capable of carrying endpoint metadata; v2 sending support depends on the Nginx version.

If the backend is not built to parse PROXY protocol, the header bytes will be treated as application UDP payload and corrupt the protocol. Enable it only when:
- The backend supports the matching PROXY protocol version.
- Both sides agree on framing/transport and byte order.
- Verified via packet capture and integration tests.
- The network prevents untrusted clients from spoofing headers directly to the backend.

PROXY protocol is transport metadata between proxy and backend, not a user authentication mechanism.

### 8.3. Transparent proxying is an advanced configuration

`proxy_bind $remote_addr transparent` lets outbound connections use a source IP other than Nginx's local address. This requires OS capabilities/privileges and kernel routing so backend replies route back through Nginx.

This is not a simple "enable preserve client IP" directive. If routing is wrong, replies may travel directly to the client or get dropped; policy routing, firewalls, and return paths must be designed before enabling it.

### 8.4. NAT alters session meaning

NAT typically maps many internal clients onto one public IP with varying source ports. Nginx sees the post-NAT endpoint, not the private addresses inside the NAT network.

If NAT changes the source port between datagrams, Nginx may create a new session. If NAT expires its mapping while Nginx still holds a pseudo-session, reply datagrams may fail to reach the client. Coordinate:
- NAT/firewall idle timeouts.
- Nginx `proxy_timeout`.
- Application-layer heartbeats/keepalives if needed by the protocol.
- Client reconnect and session recreation behavior.

## 9. Securing UDP Listeners and Controlling Resources

### 9.1. Do not expose UDP listeners more broadly than needed

UDP has no handshake to verify a client before accepting a datagram. A public listener can receive floods of junk packets, spoofed packets, or requests crafted to trigger oversized backend responses.

Practices:
- Bind private/loopback addresses when only internal use is needed.
- Use firewalls/security groups to restrict source addresses and ports.
- Forward only to defined backends.
- Never turn an internal DNS resolver into a public open resolver.
- Rate-limit datagrams/bytes at firewalls or DDoS mitigation layers when needed.
- Monitor disproportionately large response traffic to catch amplification.

### 9.2. allow and deny in Stream

If the access module is built, sources can be restricted right in the Stream server:

~~~nginx
stream {
    upstream telemetry_backend {
        server 10.40.0.21:7000;
    }

    server {
        listen 0.0.0.0:7000 udp reuseport;

        allow 192.0.2.0/24;
        allow 198.51.100.10;
        deny all;

        proxy_pass telemetry_backend;
        proxy_timeout 15s;
    }
}
~~~

Rules are evaluated in order; the first matching rule decides the outcome. The example allows only subnet `192.0.2.0/24` and host `198.51.100.10`.

Addresses in the example are documentation ranges for illustration; replace them with real CIDRs. If Nginx sits behind a load balancer, check whether `$remote_addr` reflects the client IP or the upstream proxy IP. Never trust source addresses provided by an external proxy unless PROXY protocol is enabled and the sender is verified at the network layer.

### 9.3. limit_conn caps concurrent sessions, not packet rate

The Stream module provides `limit_conn_zone` and `limit_conn`. For UDP, sessions managed by Nginx count toward the respective connection/session limit.

~~~nginx
stream {
    limit_conn_zone $binary_remote_addr zone=udp_per_ip:10m;

    upstream telemetry_backend {
        server 10.40.0.21:7000;
    }

    server {
        listen 0.0.0.0:7000 udp reuseport;

        limit_conn udp_per_ip 50;

        proxy_pass telemetry_backend;
        proxy_timeout 15s;
    }
}
~~~

This limits concurrent sessions per client IP address. Clients exceeding the threshold have sessions rejected/closed per the Stream limit connection module behavior.

This limit is **not a packets-per-second limit**. A single session can transmit thousands of datagrams while active. To limit packet rate or defend against UDP floods, use firewalls/kernel rules, DDoS protection services, or protocol-aware gateways.

### 9.4. Limiting byte rate per session

Stream proxy provides `proxy_upload_rate` and `proxy_download_rate` in supporting versions:

~~~nginx
server {
    listen 127.0.0.1:7001 udp reuseport;
    proxy_pass telemetry_backend;

    proxy_upload_rate 64k;
    proxy_download_rate 128k;
}
~~~

These two directives cap the rate at which data is read from the client and from the upstream in bytes per second per connection/session. They are not datagrams-per-second limits, and total bandwidth scales with concurrent session count.

Do not treat per-session rate limits as a complete DDoS defense. Account for total sessions, aggregate bandwidth, packet count, backend parsing overhead, and network capacity.

### 9.5. Preventing amplification and spoofing

UDP can be abused via source IP spoofing if the network permits spoofed traffic. Attackers send small requests with a forged source IP, causing the server to send large replies to the victim.

Recommendations:
- Enforce ingress/egress anti-spoofing at the network layer.
- Never expose resolvers or large-response services publicly without ACLs.
- Cap response sizes and amplification behavior at the application layer.
- Monitor bytes-sent-to-bytes-received ratios per client/network.
- Use edge DDoS protection for public services.
- Never allow backends to reply to arbitrary destinations unless requests are authenticated per protocol design.

An L4 Nginx proxy cannot tell on its own whether a request is legitimate or whether a reply causes amplification.

## 10. Logging and Observing UDP Sessions

### 10.1. Stream logs record sessions, not individual datagrams

Stream logs record session outcomes. One UDP session can carry multiple datagrams; logs are usually written when the session ends, so it is not a packet-by-packet log.

Example inside the `stream` context:

~~~nginx
stream {
    log_format udp_session
        'time=$time_iso8601 client=$remote_addr:$remote_port '
        'server=$server_addr:$server_port protocol=$protocol '
        'status=$status session_time=$session_time '
        'bytes_received=$bytes_received bytes_sent=$bytes_sent '
        'upstream=$upstream_addr upstream_connect_time=$upstream_connect_time '
        'upstream_bytes_sent=$upstream_bytes_sent '
        'upstream_bytes_received=$upstream_bytes_received';

    upstream dns_backend {
        server 10.20.0.53:53;
    }

    server {
        listen 127.0.0.1:5353 udp reuseport;
        proxy_pass dns_backend;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;

        access_log /var/log/nginx/udp-session.log udp_session;
    }
}
~~~

Key variables:

| Variable | Meaning |
|---|---|
| `$protocol` | Client transport, e.g., UDP or TCP |
| `$remote_addr:$remote_port` | Source endpoint observed by Nginx |
| `$server_addr:$server_port` | Listener address/port that accepted the session |
| `$status` | Stream session processing result |
| `$session_time` | Session duration in seconds |
| `$bytes_received` | Bytes received from client |
| `$bytes_sent` | Bytes sent back to client |
| `$upstream_addr` | Selected upstream address |
| `$upstream_connect_time` | Time to establish upstream socket |
| `$upstream_bytes_sent` | Bytes sent to upstream |
| `$upstream_bytes_received` | Bytes received from upstream |

### 10.2. Reading logs to spot anomalies

Illustrative log lines:

~~~text
client=192.0.2.25:53001 protocol=UDP status=200 session_time=0.004 bytes_received=48 bytes_sent=96 upstream=10.20.0.53:53
client=192.0.2.25:53002 protocol=UDP status=200 session_time=0.003 bytes_received=52 bytes_sent=0 upstream=10.20.0.54:53
client=198.51.100.8:41000 protocol=UDP status=502 session_time=1.001 bytes_received=64 bytes_sent=0 upstream=10.20.0.53:53
~~~

You can observe:
- Client sends a request but zero response bytes return.
- Certain upstreams show high setup latency or failure.
- Sessions persist unusually long due to timeouts/response counts.
- One source generates excessive sessions or byte volume.
- Request distribution across upstream peers is skewed.

Never conclude the backend succeeded at the business level solely from `$status=200`; that is the Stream session status, not an HTTP status or UDP protocol validation.

### 10.3. Metrics to monitor

- Active UDP sessions and new sessions per second.
- Datagrams/packets per second at NICs, firewalls, and backends.
- Bytes received/sent per listener, client network, and upstream.
- Session duration p50/p95/p99.
- Sessions expiring via `proxy_timeout`.
- Ratio of sessions with zero responses or fewer responses than expected.
- Upstream connect errors, socket errors, ICMP unreachable counts.
- Kernel UDP receive errors, receive buffer drops, and network drops.
- CPU, memory, file descriptors, worker load, and network bandwidth.
- Response/request ratio and average response size.

Nginx Stream session logs do not show every packet lost on the network. Combine kernel metrics, packet captures, backend logs, and protocol telemetry.

### 10.4. Protecting logs and data

UDP payloads may carry DNS names, device IDs, telemetry, or user data. Stream access logs suit metadata and session counters; avoid logging full payloads without assessing privacy and storage risks.

Never log plaintext tokens, secrets, or authentication payloads. Restrict log file permissions and set retention per operational policy.

## 11. Datagram Size, Buffers, and Network Limits

### 11.1. Preserving datagram boundaries

UDP preserves message boundaries at the transport layer: one datagram send is an individual data unit. Nginx Stream proxy forwards UDP data datagram by datagram, rather than merging datagrams into a byte stream like TCP.

This means:
- Two consecutive datagrams remain two distinct units.
- Losing one datagram does not trigger Nginx to retransmit.
- A datagram may arrive late, duplicated, or out of order relative to others.
- The application must provide sequence numbers, request IDs, deduplication, or retries if required by the protocol.

Do not use TCP stream parsing logic to interpret UDP payloads. If an application message exceeds a single datagram, fragmentation/reassembly must be defined at the application layer.

### 11.2. proxy_buffer_size

In Stream proxy, `proxy_buffer_size` sets the buffer size used for reading data from the client and proxied server. A common default is 16k; verify against your Nginx version and platform.

~~~nginx
stream {
    server {
        listen 127.0.0.1:9001 udp reuseport;
        proxy_pass udp_backend;
        proxy_buffer_size 16k;
    }
}
~~~

Do not increase buffers arbitrarily to "fix UDP packet loss." Larger buffers raise memory consumption across many concurrent sessions. Test the largest real payload, check whether datagrams get truncated along the path, and verify kernel/network limits.

### 11.3. MTU and IP fragmentation

Large UDP datagrams can force IP fragmentation along the path, depending on MTU and path MTU discovery. If a single fragment is lost, the entire IP datagram cannot be delivered to the UDP socket.

Recommendations:
- Keep UDP payloads small enough to fit within path MTU.
- Avoid sending oversized datagrams simply because Nginx's buffer can hold them.
- Use packet captures to check for IP fragmentation / ICMP Packet Too Big when packet loss occurs.
- If the application must send large payloads, consider a protocol with explicit chunking/sequencing/reassembly or use TCP/a suitable transport.

`proxy_buffer_size` is an Nginx buffer; it does not change the MTU of NICs, routers, VPNs, or Internet paths.

### 11.4. Do not extrapolate from theoretical maximum UDP size

Practical datagram limits depend on IPv4/IPv6 headers, MTU, tunnels, VPNs, NAT, and middleboxes. A datagram valid by protocol limits can still fail to traverse the end-to-end path if it exceeds actual MTU or gets blocked by firewalls.

Measure actual payload limits in your deployment environment rather than targeting a theoretical maximum.

## 12. Timeouts, Retries, and Availability

### 12.1. proxy_connect_timeout is not the application response wait time

~~~nginx
proxy_connect_timeout 1s;
proxy_timeout 5s;
~~~

- `proxy_connect_timeout` sets the timeout for establishing a connection with the proxied server per Stream proxy mechanics.
- `proxy_timeout` sets the interval between successive read/write operations on the client or upstream.

With UDP, there is no TCP handshake to the backend. Nginx creating/setting up a UDP socket does not prove the backend application is running or will answer queries. To know whether the backend processes requests properly, observe responses, protocol-level health probes, or service metrics.

### 12.2. Nginx does not retransmit lost datagrams automatically

UDP has no transport-layer ACK/retransmission. Nginx Stream proxy does not turn UDP into a reliable protocol and does not replay datagrams when no reply arrives.

If the application needs retries:
- The client or protocol handler must know which request to resend.
- Requests need IDs so the backend can detect duplicates if operations are non-idempotent.
- Retries must have deadlines, backoff, and retry caps.
- Do not retry endlessly when the backend is overloaded.
- Never assume missing responses mean the backend never executed the request; the reply may have been lost after execution.

`proxy_next_upstream` in the Stream module relates to switching a client session to another upstream when connecting to a peer fails per configuration. It is not a mechanism to retransmit lost datagrams or replay already-sent business operations.

### 12.3. No response in UDP can be valid behavior

Some protocols send fire-and-forget datagrams. Nginx cannot distinguish "the backend processed it successfully without needing to reply" from "the backend never received the datagram" solely by the absence of a reply.

For such traffic, do not configure `proxy_responses` as if a response is guaranteed. Pick timeouts and logging matching the application model; if reliability is needed, the application must implement acknowledgments, sequence tracking, or suitable telemetry.

### 12.4. Session timeout and application deadline are two separate layers

| Limit | Managed by | Meaning |
|---|---|---|
| `proxy_timeout` | Nginx Stream proxy | Silence interval between read/write operations |
| Client request deadline | Client/application | How long the client waits for a request result |
| Backend processing timeout | Backend | How long the backend spends on business processing |
| NAT/firewall idle timeout | Network | How long UDP mapping/state is retained |
| Retry/backoff | Application | When and how many times to resend |

Choose timeouts across the entire end-to-end path. If NAT expires its mapping after 30 seconds while Nginx retains the session for 5 minutes, Nginx may hold internal state even though responses no longer have a return path to the client.

## 13. Diagnosing a UDP Proxy Layer by Layer

### 13.1. Verify Nginx supports Stream/UDP

~~~bash
nginx -V
nginx -t
nginx -T
~~~

- `nginx -V`: inspect build options and relevant modules.
- `nginx -t`: validate syntax and certain references.
- `nginx -T`: display post-include configuration to check `stream` blocks, listeners, upstreams, and logging.

A passing `nginx -t` does not prove the UDP backend is replying. `nginx -T` can reveal paths and sensitive information; do not publish the raw output publicly.

### 13.2. Verify listening sockets

On Linux, you can run:

~~~bash
sudo ss -lunp
~~~

Check:
- Is Nginx bound to the right UDP address/port?
- Is the port occupied by another process?
- Is the listener bound to loopback, private interface, or public interface as intended?
- Are multiple workers/sockets present under `reuseport` as expected?

If the listener does not appear, check the Stream module, syntax, bind permissions, and startup logs.

### 13.3. Inspect packets at both hops

~~~bash
sudo tcpdump -ni any 'udp port 5353 or host 10.20.0.53'
~~~

If datagrams reach Nginx but no packets leave toward the upstream:
- Check `proxy_pass`, upstream resolution, and `stream` configuration.
- Check access control, `limit_conn`, and worker/session errors.
- Read the Nginx error log.

If Nginx sends datagrams to the upstream but no reply returns:
- Check that the backend listens on the right UDP port.
- Check firewalls, routing, and security groups.
- Check whether the backend requires a source IP allowlist.
- Check that the protocol payload is valid.

If the upstream replies but the client receives nothing:
- Check return routing, NAT mappings, and firewalls.
- Check whether the session is still alive or hit `proxy_timeout`/`proxy_responses`.
- Check whether responses were sent to the wrong endpoint due to source port changes.

### 13.4. Distinguish socket faults from application faults

| Symptom | Likely cause | How to check |
|---|---|---|
| Nginx fails to bind port | Module/port/config/permission | `nginx -t`, error log, `ss -lunp` |
| Client sends but Nginx sees nothing | Firewall, routing, wrong IP/port | `tcpdump` on receiving interface |
| Nginx sends but backend sees nothing | Egress firewall, routing, wrong upstream | Capture on both Nginx and backend |
| Backend receives but stays silent | Invalid payload, backend silent, one-way protocol | Backend logs and direct client test |
| Backend replies but client gets nothing | Return route, NAT, session already closed | Capture both sides, check timeouts |
| Fails only with multiple workers | Worker affinity/session mapping | Check `reuseport`, kernel/platform |
| Fails when client switches networks | Source IP/port changed, NAT rebinding | Compare endpoints and session logs |
| Session lasts too long | `proxy_timeout` too high or continuous background traffic | `$session_time`, datagram rate |
| Session closes too early | Short timeout or wrong `proxy_responses` | Compare real response count vs. config |
| Skewed backend load | Hash key/NAT/concentrated source IP | Distribution of `$upstream_addr` per client |
| Sudden CPU/network spike | UDP flood, excessive datagram rate | Packet rate, firewall, rate policies |

### 13.5. Sequential investigation workflow

1. Confirm the client sends to the right UDP destination IP/port.
2. Confirm the Stream module and UDP listener are loaded.
3. Use `ss` and `tcpdump` to confirm packets arrive at Nginx.
4. Check `proxy_pass`, upstream address, and ACLs.
5. Capture at the backend to confirm datagrams arrived.
6. Verify whether the backend should reply or uses a one-way protocol.
7. If replies exist, inspect packets returning to Nginx and the client.
8. Inspect Stream session logs: `$status`, `$session_time`, bytes, and `$upstream_addr`.
9. Check `proxy_timeout`, `proxy_requests`, `proxy_responses`, NAT, and worker affinity.
10. Change one layer at a time, then re-run the exact same test packet.

Do not increase `proxy_timeout` before knowing where datagrams are being lost. A longer timeout only holds session resources longer without fixing firewalls, routing, or the backend.

## 14. Distinguishing UDP Proxy from DTLS, QUIC, HTTP/3, and gRPC

### 14.1. listen udp does not mean Nginx terminates DTLS

`listen ... udp` opens a listener for UDP datagrams and Stream proxy forwards them. The `ssl` parameter in the Stream module applies standard TLS to stream/TCP connections; it does not automatically turn a UDP listener into a DTLS endpoint.

DTLS is a separate datagram security protocol with its own handshake and record layer. If a backend runs DTLS, a standard Nginx UDP proxy can forward encrypted datagrams as opaque payloads, but it cannot terminate DTLS, verify certificates, or read application data.

If DTLS termination is needed, use a component with proper DTLS support and corresponding session/security design.

### 14.2. QUIC and HTTP/3 use UDP, yet are not plain UDP application proxies

QUIC runs over UDP and provides reliable transport, multiplexing, and integrated TLS 1.3 security. HTTP/3 runs over QUIC.

Nginx Stream UDP proxy can forward QUIC datagrams at the transport layer, but it does not understand HTTP/3 requests, authority, paths, or stream IDs. QUIC connections have a Connection ID and can support connection migration across network addresses; if a client changes IP/port, Nginx's endpoint-based UDP pseudo-session mapping may no longer align with QUIC connection semantics.

For public production HTTP/3, use an architecture supporting QUIC/HTTP/3 at the proper layer instead of assuming an L4 UDP listener becomes an HTTP/3-aware reverse proxy.

### 14.3. gRPC normally runs over HTTP/2 on TCP

gRPC commonly runs over HTTP/2 on TCP. A Stream TCP proxy can forward gRPC byte streams at L4, but does not inspect services/methods or protobuf messages. A UDP listener is not the standard transport for gRPC.

Do not confuse:
- gRPC over HTTP/2: typically TCP.
- HTTP/3: HTTP over QUIC/UDP.
- UDP proxy: forwarding datagrams according to Stream module session state.

## 15. Multi-Worker Operations and Scaling

### 15.1. worker_connections remains a key resource limit to monitor

`worker_connections` limits the number of connections each worker can open under Nginx's architecture. UDP has no TCP connection handshake, yet the Stream module still manages sockets/sessions and consumes worker slots, file descriptors, buffers, and memory.

Do not plan capacity solely from client count. Measure:
- Concurrent UDP pseudo-sessions.
- Listener and upstream sockets.
- Datagrams and bytes per second.
- Buffer sizes and memory per session.
- Worker count and load distribution via `reuseport`.
- File descriptor limits for workers and the OS.

### 15.2. Session timeout directly affects memory and capacity

If `proxy_timeout` is too long, idle sessions retain state longer than necessary. If too short, clients with legitimate idle intervals trigger frequent session recreations.

Pick timeouts per protocol:
- Short DNS queries/responses generally need short timeouts.
- Multi-response discovery protocols need timeouts long enough to collect all datagrams.
- Periodic game/telemetry traffic must account for transmission intervals.
- Long-lived UDP sessions require capacity planning and sensible idle caps.

### 15.3. reuseport helps affinity, not upstream load balancing

There are two distinct distribution decisions:

1. The kernel distributes datagrams across Nginx workers via the `reuseport` listener.
2. Nginx picks a backend peer in the upstream group for the session.

Both must be monitored. One worker may receive more sessions than another; one upstream may receive more sessions due to hash keys or NAT. Never rely on a single aggregate number to assume balanced load.

### 15.4. Rolling deployments and backend draining

When replacing backends:
- Stop sending new sessions to the draining backend via the upstream mechanism.
- Monitor active sessions and their remaining lifetimes.
- Let active sessions finish or expire naturally per protocol timeouts.
- Plan for clients to reconnect or send fresh requests to healthy backends.
- If backends hold session state, synchronize state or design clients to recreate sessions.

Nginx UDP pseudo-sessions do not migrate business state from an old backend to a new one. Changing IPs or DNS does not automatically migrate an existing session.

## 16. Lab Exercises for Testing a UDP Proxy

### 16.1. Validate configuration before reloading

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Verify:
- The Stream module is loaded.
- The `stream` block sits at the right config level.
- The UDP listener specifies `udp` and `reuseport` as needed.
- The upstream points to the right address/port.
- `proxy_timeout`, `proxy_requests`, and `proxy_responses` match the protocol.
- ACLs and log formats are in the right context.

Only reload in lab/staging after syntax validation succeeds and you have confirmed which config file is active.

### 16.2. Test UDP and TCP DNS

~~~bash
dig @127.0.0.1 -p 5353 example.com A +time=2 +tries=1
dig @127.0.0.1 -p 5353 example.com A +tcp +time=3 +tries=1
~~~

Compare both tests to confirm UDP and TCP listeners operate independently. If one fails, use `tcpdump` to check whether packets reach the listener, proceed to upstream, and return responses.

### 16.3. Verify session logging

Send multiple queries from the same client and observe:
- Does `$remote_addr:$remote_port` stay constant?
- Does `$upstream_addr` distribute as configured?
- Does `$session_time` match timeouts?
- Do `$bytes_received` and `$bytes_sent` correlate with requests/responses?
- Are there sessions missing responses or ending via timeout?

If each query uses a different source port, Nginx may create separate pseudo-sessions. That is normal for clients opening a fresh ephemeral UDP socket/port per request.

### 16.4. Test backend faults and NAT

In the lab, simulate controlled conditions:
- Backend stops listening on UDP.
- Backend receives requests without sending replies.
- Firewall blocks the return response path.
- Client changes source port.
- Client sends datagrams larger than normal payloads.
- Raise concurrent sessions close to the `limit_conn` threshold.

Observe Nginx error logs, stream session logs, packet captures, and backend metrics. Do not run flood tests against production networks or systems you do not control.

## 17. Common Issues and Fixes

| Symptom | Possible cause | Fix |
|---|---|---|
| `unknown directive "stream"` | Stream module not built/loaded | Check `nginx -V`, module package, and `load_module` |
| UDP listener fails to bind | Missing `udp`, wrong port/interface, or permissions | Check `listen`, `ss -lunp`, and error log |
| Datagrams from same client hit different workers | Missing `reuseport` or platform lacks affinity | Check kernel/platform; consider single worker |
| Client sends successfully but receives no reply | Silent backend, firewall, or mismatched `proxy_responses`/timeout | Capture both hops, check protocol/backend |
| Session closes too early | `proxy_timeout` too short or wrong response count | Compare packet timeline against actual responses |
| Session stays open too long | Timeout too long, background client traffic, or binding not detached | Check `proxy_requests`, `proxy_responses`, timeout |
| Backend sees only Nginx IP | Default proxy source address | Design metadata/PROXY protocol/transparent routing |
| UDP service behind NAT skews across backends | Hash key based on changing source endpoint | Pick an appropriate key/affinity and sync state |
| One upstream becomes overloaded | Hash skew or many clients behind one NAT IP | Measure distribution, consider round robin or different key |
| Nginx does not auto-retry requests | UDP lacks default retransmission | Implement retry/idempotency in the application |
| `limit_conn` does not stop packet flood | Only limits concurrent sessions | Use firewall/DDoS protection and rate policies |
| Large datagrams get dropped | MTU/fragmentation/buffer/network drops | Shrink payloads, inspect PMTU and packet captures |

### 17.1. Investigation principle

Start with packets at the listener, then trace packets toward the upstream and replies coming back. Use session logs to see Nginx's state, backend logs to see whether the application processed the request, and network metrics to spot drops/fragmentation.

A single session log line does not replace a packet trace; a packet capture alone does not prove the backend committed an action. Correlate proxy, network, and application data using timestamps, client endpoints, and request IDs if supported by the protocol.

## 18. Practice Exercises with Suggested Answers

### Exercise 1 — What is a UDP session?

A client sends three datagrams from the same IP and source port to a UDP listener configured with `reuseport`.

**Question:** Can Nginx associate those datagrams with the same session?

**Hint:** Yes, when worker affinity is maintained and the session remains active. A UDP session is proxy state tracked by endpoint and timing, not a TCP connection.

### Exercise 2 — One request, one response

A DNS client sends one UDP query and normally receives one response datagram.

**Question:** Which directives express this pattern?

**Hint:** You can try `proxy_requests 1; proxy_responses 1;` alongside an appropriate `proxy_timeout`. Also test cases where the client sends follow-up queries and truncated DNS responses require TCP fallback.

### Exercise 3 — proxy_timeout is not max lifetime

A UDP client sends datagrams steadily every 5 seconds; Nginx has `proxy_timeout 10s`.

**Question:** Will the session close automatically after exactly 10 seconds from creation?

**Hint:** No. It measures the interval between successive read/write operations; steady traffic keeps the session alive longer.

### Exercise 4 — Misconfigured proxy_responses

A discovery service returns three datagrams per request, yet Nginx is configured with `proxy_responses 1;`.

**Hint:** The session may be treated as complete prematurely based on the expected response count. Determine the real response count, adjust per protocol, and test multi-response flows.

### Exercise 5 — Multiple workers and reuseport

A multi-worker Nginx receives UDP. Under higher load, replies occasionally mismatch sessions or fail to return to clients as expected.

**Hint:** Check `listen ... udp reuseport`, kernel support, and whether packets from the same source endpoint reach the same worker. Evaluate single-worker mode on platforms lacking suitable affinity.

### Exercise 6 — Backend does not see client IP

The backend logs Nginx's IP as the source address while the client has a different IP.

**Hint:** That is normal proxy behavior. To pass client identity, use application-protocol metadata, PROXY protocol if the backend supports exact framing, or transparent proxying with full routing and capability support.

### Exercise 7 — limit_conn and UDP floods

One IP holds a single UDP pseudo-session yet transmits thousands of datagrams per second.

**Question:** Can `limit_conn` block that packet rate?

**Hint:** No. It caps concurrent sessions per key, not packets per second. Use firewalls/kernel rules, DDoS mitigation services, or protocol-aware gateways.

### Exercise 8 — Upstream hashing behind NAT

Thousands of users sit behind one shared NAT public IP; the upstream uses `hash $remote_addr consistent;`.

**Hint:** Many clients can pile onto a single backend. Consider adding source port to the key if the protocol fits, or round robin; measure load and observe how NAT rotates ports.

### Exercise 9 — UDP without responses

A telemetry service receives datagrams without replying. Nginx logs session timeouts.

**Hint:** This may be valid fire-and-forget behavior. Set `proxy_responses 0;` if it matches the protocol, choose suitable timeouts and logging; if delivery confirmation is needed, build application-level acknowledgments.

### Exercise 10 — Designing a DNS proxy deployment

Design an Nginx Stream proxy for internal DNS resolvers supporting UDP and TCP on lab port 5353, restricted to loopback access, with session logging and short timeouts.

**Hint:** Use two transport-specific server blocks: `listen 127.0.0.1:5353 udp reuseport;` for UDP and `listen 127.0.0.1:5353;` for TCP. On UDP, use `proxy_requests 1; proxy_responses 1;` with timeouts matching resolver SLA; enable stream access logging and verify with both UDP/TCP `dig` tests and packet captures.

## 19. Pre-Deployment Checklist

- **Module:** Is the Stream module built/loaded at a version supporting UDP?
- **Listener:** Are address/port and `udp` right? Is `reuseport` needed for the worker count/platform?
- **Upstream:** Does the backend listen on the right UDP port and understand the payload?
- **Session:** Have client tuple, response count, request count, and timeouts been aligned to the protocol?
- **Worker affinity:** Are datagrams from the same client endpoint dispatched to the same worker?
- **Load balancing:** Do round robin/hashing account for NAT, source ports, and backend state?
- **Client identity:** Should the backend see Nginx's IP or original client IP? Is compatible PROXY protocol or transparent routing set up?
- **Network:** Have firewalls, routes, NAT timeouts, MTU, and ICMP/fragmentation been checked?
- **Security:** Are ACLs, `limit_conn`, firewalls, packet-rate limits, and anti-spoofing in place?
- **Capacity:** Have workers, file descriptors, session memory, buffers, packet rate, and bandwidth been measured?
- **Observability:** Are stream session logs, backend metrics, packet captures, and kernel UDP drop metrics configured?
- **Validation:** Have UDP/TCP separately, timeouts, silent backends, NAT/source port changes, and multi-worker behavior been tested?
- **Deployment:** Have `nginx -t`, live config inspection, and a drain/rollback plan been verified?

## 20. Summary

1. **UDP transmits datagrams** with no handshake and no built-in ordering, delivery, or retransmission guarantees like TCP.
2. **Nginx Stream creates UDP pseudo-sessions** to correlate datagrams from the same client endpoint with upstream replies over a time window.
3. **`listen ... udp reuseport` matters under multiple workers**, because datagrams from the same client endpoint need consistent session state handling.
4. **`proxy_timeout` limits silence intervals**, `proxy_requests` sets client datagrams before detaching session bindings, and `proxy_responses` defines expected response datagrams.
5. **A UDP session is not a business session.** Nginx does not validate payloads, does not retransmit, and does not know whether the backend committed an operation.
6. **Upstream selection and affinity must account for NAT.** IP hashing can concentrate users behind one NAT; source port changes can create new mappings.
7. **Backends see Nginx's source by default.** Use PROXY protocol or transparent proxying only when backends, routing, and capabilities are explicitly engineered for compatibility.
8. **Security must control both sessions and packet rates.** `limit_conn` limits concurrent sessions, not packets per second; firewalls and DDoS defenses remain essential.
9. **End-to-end observability:** Stream logs record sessions, packet captures show datagrams, backend logs confirm business execution, and kernel metrics expose network drops.
10. **DTLS, QUIC/HTTP/3, and gRPC are distinct protocols.** L4 UDP forwarding does not automatically become an application-aware proxy or terminate security for those protocols.

Effective UDP forwarding requires understanding **datagrams, pseudo-sessions, worker affinity, upstream selection, and timeouts**. Nginx configuration is only one part of the system; the application remains responsible for reliability, identity, retries, deduplication, and the business meaning of each datagram.

**Official references:**

- [Nginx Stream core module — listen udp, reuseport, and session variables](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [Nginx Stream proxy module — proxy_pass, proxy_timeout, proxy_requests, proxy_responses](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [Nginx Stream upstream module — load balancing](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html)
- [Nginx Stream access module — allow/deny](https://nginx.org/en/docs/stream/ngx_stream_access_module.html)
- [Nginx Stream limit connection module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html)
- [Nginx Stream log module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [How Nginx processes a TCP/UDP session](https://nginx.org/en/docs/stream/stream_processing.html)
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768)
- [RFC 8085 — UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000)
