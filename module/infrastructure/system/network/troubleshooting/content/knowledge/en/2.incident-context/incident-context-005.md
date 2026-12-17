# Diagramming the Path Across DNS, Gateway, Proxy, Firewall, and Backend

## Lesson Objectives

This lesson belongs to the **Incident Context** chapter of the **NETWORK_TROUBLESHOOTING** module. When users report "cannot access the API," the first question is not "should we change DNS or open the firewall?" but rather **"which components did this request pass through, in which direction, and at which hop do we have evidence of success or failure?"**.

The goal of this lesson is to build a **verifiable path diagram** from source host, DNS resolution, gateway, routing, proxy, firewall/NAT, load balancer, and TLS endpoint to backend; distinguish **expected path** from **observed path**; and isolate incidents without speculative configuration changes.

After this lesson, you will be able to:

- Draw at least **two separate diagram layers**: the **DNS resolution** path to find the IP, and the **data/connection path** carrying TCP, TLS, HTTP, or gRPC.
- Specify the **actual sender**, destination IP/port, interface/gateway, policy/VRF, forward proxy, reverse proxy, firewall/NAT, and backend at each hop.
- Know which devices only **forward packets**, which **terminate TCP/TLS and open a new connection**, and which **generate HTTP status codes**.
- Record both **forward and return paths**, pre-/post-NAT IP/ports, network boundaries, and unknowns rather than assuming all packets follow one single line.
- Use `dig`, `getent`, `ip route get`, `traceroute`, `curl`, `nc`, `ss`, `tcpdump`, Wireshark, proxy/firewall/backend logs, and distributed tracing to verify every edge of the diagram.
- Build an **expected vs. observed** evidence map, pinpointing DNS, IP/routing, TCP, TLS, HTTP, and application layers before proposing tests or config changes.

> **Core principle:** A diagram is not decorative artwork. Every arrow needs **source, destination, protocol/port, measurement point, and confidence level**. Any unmeasured component must be labeled **"unverified"**, never drawn as proven traffic flow.

## 1. Why Is a Path Diagram Critical During Troubleshooting?

A user opens `https://api.example.com/orders/42` and hits a timeout. The exact same symptom can happen when:

- The resolver fails to resolve the hostname or returns an IP from the wrong environment.
- The host routes through a VPN instead of the Internet gateway, or the real source is in a container with different routes from the host.
- A firewall drops TCP SYN, drops return packets, or a NAT state expires.
- A forward proxy accepts the connection but cannot open a connection to the origin.
- TCP to the load balancer succeeds, while the TLS handshake fails due to SNI/certificate issues.
- A reverse proxy receives HTTPS normally, but its upstream connection to the backend fails.
- The backend receives the request, but the DB is slow and the gateway emits HTTP 504.
- The backend returns HTTP 200, yet the response body reports a business error.

Without a diagram, the network team might investigate routing to the **backend IP** while the client only opens TCP to a **proxy IP**; the application team might see HTTP 502 and assume the client cannot connect via TCP at all.

A good diagram must depict **actual network connections**, not string together every technology name in a default chain.

### 1.1. Three Questions a Diagram Must Answer

| Question | Content required on the diagram |
|---|---|
| **Who talks to whom?** | Hostname, actual IP, source IP/port, destination IP/port, namespace, tenant, environment |
| **Through what and at which layer?** | DNS resolver, gateway, route, firewall, NAT, proxy, LB, TLS termination, ingress, backend, dependencies |
| **What has been observed?** | DNS QNAME/answer, SYN/SYN-ACK, ClientHello, HTTP status, gRPC status, request/trace ID, logs, and timestamps |

A common mistake is drawing "Client → DNS → Gateway → Firewall → Backend" as if the DNS server were a **router forwarding HTTPS packets**. Normally it is **not**: the client sends a DNS query to the resolver; after receiving an IP, the client opens its data connection over **a separate path**. Only in specialized proxy architectures are extra hops involved, and the real mechanism must be drawn accurately.

### 1.2. Layers Are Not Necessarily Separate Machines

In a given design:

- A gateway may simultaneously act as **router, firewall, and NAT device**.
- A reverse proxy may combine **load balancing, WAF, and TLS termination**.
- A DNS forwarder and cache may run locally on the client or node.
- A Kubernetes ingress controller, service mesh sidecar, and gateway can change where connections terminate.
- A single public address may represent a **VIP** fronting multiple backends.

Attach **technical roles** to device nodes, creating separate nodes only when there is a **real observation boundary or connection boundary**. If you do not know whether the firewall and NAT live on the same device, mark that explicitly as a hypothesis.

## 2. Before Drawing: Collect Context for the Exact Incident

Draw from real data. First write a brief **incident context**:

| Field | Hypothetical example | Why it matters |
|---|---|---|
| Symptom | 30% of GET requests time out after 10 seconds | Describes application outcome without blaming the network yet |
| Time | 09:00–09:15 ICT, UTC+07:00 | Aligns logs/router events and avoids timezone confusion |
| Source host | Pod `orders-api`, namespace `orders`, IP `10.42.5.17` | Differs from the operator's node or laptop IP |
| Control user | Host `192.0.2.10` in VLAN 20 has no errors | Compares different paths |
| Target name | `api.example.com` | Tied to DNS, SNI, and HTTP Host |
| Actual target IP | `203.0.113.20:443` on failing attempts | Never assume a hostname always maps to the same IP |
| Protocol | HTTPS, HTTP/2 over TCP/TLS | Differs from HTTP/3 over QUIC/UDP 443 |
| Proxy/VPN | Egress proxy present on one Pod group | May change the client's actual TCP endpoint |
| Request ID | `req-demo-42` | Correlates gateway and backend logs |
| Rate and control | 7/20 failing from Pod; 0/20 from host | Helps isolate scope |
| Unknowns | Does firewall perform NAT? Does proxy terminate TLS? | Never fill guesses into the diagram |

The networks `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` in this lesson are **documentation addresses**. `10.0.0.0/8` illustrates private addresses; do not use example addresses to probe systems on the Internet.

### 2.1. Specify the Timestamp of Each Diagram

Paths can shift due to DNS TTL, CDN, BGP changes, VPN reconnects, failover, policy routing, autoscaling, or Kubernetes endpoint updates. A diagram **at 09:00** does not prove the path **at 09:07** is still identical.

Maintain three states:

1. **Expected:** per configuration/design confirmed by the system owner.
2. **Observed at incident:** hops/connections measured at the exact failure time.
3. **Observed after recovery:** hops/connections after service restoration.

If any state is missing, mark it; do not assume current configuration reflects the past.

### 2.2. Identify the "Target Resource" Across Multiple Layers

A URL involves at least three identifiers:

- **Hostname:** `api.example.com` — used for DNS, TLS SNI, HTTP Host, or `:authority`.
- **IP/socket endpoint:** `203.0.113.20:443` — the TCP target the client selects, or the **proxy IP** if a proxy is used.
- **Logical application:** `GET /orders/42` — may be routed by an HTTP router to different backends depending on Host/path/headers.

One IP can serve many hostnames; one hostname can map to many IPs; and the same HTTP status can originate from multiple layers. A diagram must capture all three.

## 3. First Step: Separate the DNS Path from the Data Path

### 3.1. The DNS Resolution Path Is a Separate Communication Chain

Illustrative diagram when the application **resolves the hostname itself**:

```text
                            DNS BRANCH (control-plane for IP selection)

Application / host 10.42.5.17
          |
          | getaddrinfo("api.example.com")
          v
Stub resolver / NSS / cache inside Pod or host
          |
          | UDP/TCP 53 or configured DNS transport
          v
Internal DNS resolver 10.20.0.53
          |
          | cache hit / forward / recursive resolution / split DNS
          v
DNS answer: api.example.com. -> 203.0.113.20 (illustrative)


                            DATA BRANCH (does not traverse resolver by default)

Client 10.42.5.17
          |
          | TCP SYN to 203.0.113.20:443
          v
Route / gateway -> firewall/NAT -> TLS endpoint -> backend
```

A recursive resolver may query multiple authoritative DNS servers; there is no need to draw the entire DNS tree on the main diagram if the incident is unrelated. However, if a lookup issue is suspected, create a **DNS sub-diagram** covering stub, forwarder, split DNS, caches, and relevant upstreams.

### 3.2. Do Not Guess the Exact Name Actually Queried

With search domains and `ndots`, requesting `api.example.com` may cause the resolver to try suffixed names before querying absolute `api.example.com.`. DNS clients may also consult `/etc/hosts`, caches, or embedded resolvers.

Example inside a Kubernetes Pod:

```text
nameserver 10.96.0.10
search orders.svc.cluster.local svc.cluster.local cluster.local
options ndots:5
```

`api.example.com` has 2 dots, fewer than `ndots:5`, so in some resolvers it can generate suffixed QNAMEs before querying the absolute form. **That is a list of possible attempts**, not a guarantee every resolver sends all of them in the same order.

Record on the DNS diagram:

| Information | What to measure |
|---|---|
| Application's resolver | `/etc/resolv.conf` in container, NSS, custom resolver, DoH/DoT if used |
| Actual QNAME/QTYPE | A/AAAA, suffixed names, CNAME, RCODE |
| DNS server receiving packets | Local stub, cluster DNS, internal/VPN DNS, upstream DNS |
| Result | IP, TTL, NXDOMAIN/SERVFAIL/timeout, or cache hit |
| Timestamp | From the same incident run; avoid querying after TTL expires |

### 3.3. Proxies Can Change Which Side Resolves the Name

If a client uses an **explicit forward proxy** for HTTPS, the client may:

1. Resolve the **proxy's hostname**.
2. Open TCP to the proxy.
3. Send HTTP `CONNECT api.example.com:443`.
4. Have the proxy resolve `api.example.com` itself and open a connection to the origin.

In this architecture, `ip route get 203.0.113.20` on the client **does not necessarily relate to the app's real TCP path**: the client may only send TCP to the **proxy IP**. Depending on the proxy mechanism, origin naming and DNS responsibility can vary.

Therefore, identify who performs DNS for the **proxy** and who performs DNS for the **origin**. If using a transparent proxy or service mesh, connections may be intercepted without the application explicitly configuring a forward proxy; inspect rules/sidecar/egress gateway in that case.

## 4. Drawing the IP Path: Host, Interface, Gateway, and Routing Domain

A connection begins from the **process's host/namespace**, not necessarily from the investigator's laptop.

### 4.1. Required Points on the IP Path

```text
Process in Pod / container / VM
           |
           v
Interface / network namespace
           |
           v
Route lookup: destination IP, source IP, table/VRF, policy
           |
           v
Next hop / default gateway / overlay tunnel
           |
           v
Intermediate routers or gateways
           |
           v
Selected TCP destination (may be proxy or LB)
```

At **each L3 boundary**, record if evidenced:

- Source IP and destination IP before leaving the interface.
- Selected prefix/route and next hop.
- Interface, VRF/network namespace, and tunnel/VPN state.
- Any address translation via NAT or redirection through a proxy.
- Which measurement verified the path: route lookup, capture, or router log.

### 4.2. Read-Only Commands on Linux

```bash
# Run from the application's exact host/namespace.
ip -br -4 address
ip -4 rule show
ip -4 route show table all

# Look up the expected kernel route to the exact observed IP.
ip -4 route get 203.0.113.20

# Test lookup with a specific source IP when needed.
ip -4 route get 203.0.113.20 from 10.42.5.17

# Check IPv6 separately if the application uses AAAA.
ip -6 route get 2001:db8:20::20

# L2 next-hop neighbor, when relevant.
ip -4 neigh show
```

`ip route get` yields the expected decision within the **lookup context**, not proof that packets passed the firewall or reached the destination. Policy marks, VRFs, socket binds, network namespaces, ECMP, and proxies can make the **application flow's** path differ from a default lookup. Draw the route measured in the proper context.

### 4.3. Do Not Confuse a Gateway with a Connection Endpoint

A gateway/router usually **forwards** IP packets; it does not necessarily terminate TCP/TLS. A connection can cross many routers while sharing the same TCP sequence space to the endpoint. Conversely, an L7 proxy can **terminate one TCP connection and open a new one**.

When drawing, use clear notation:

- **Solid arrow**: measured/described data flow.
- **Dashed arrow**: hypothesis or unverified design path.
- **Label "TCP terminate" / "TLS terminate"**: real connection boundary.
- **Label "NAT src/dst"**: address/port tuple translation.
- **Label "?"**: missing evidence.

Do not assume TCP packets traverse router R1 just because a single traceroute showed R1's IP: traceroute probes may take another ECMP branch, and ICMP replies may return via another path.

## 5. Firewall and NAT: Draw Both Policy and Address Translation

A firewall enforces **policy**, operating at L3/L4 or the application layer. NAT translates source/destination IP/port and may reside on the firewall.

### 5.1. Separating Firewall from NAT

| Mechanism | Function | Key evidence |
|---|---|---|
| Stateful firewall | Allows/denies flows based on IP, port, protocol, state, and policy | Accept/deny logs, session table, ingress/egress interfaces, timestamp |
| Source NAT (SNAT) | Replaces source IP/port exiting a network domain | Pre-/post-NAT source, session mapping, address seen by server |
| Destination NAT (DNAT) | Replaces destination IP/port toward another endpoint | VIP/public address → private/backend IP per connection |
| Application proxy | Receives request and opens another request/connection, possibly altering headers | Request ID, frontend/upstream connection IDs, Host/SNI, HTTP status |
| TLS inspection/WAF | Inspects/enforces policy at TLS/HTTP layer when authorized | TLS termination, certificate, policy rule, HTTP logs |

A single firewall may **both NAT and terminate proxy connections**, yet the roles must be recorded separately so fault sources are not confused.

### 5.2. Drawing Pre- and Post-NAT on the Same Connection

Suppose a client sends TCP to a public destination:

```text
PRE-NAT (client side)
  10.42.5.17:51520 -> 203.0.113.20:443  TCP

               |
               v
         Firewall + SNAT
         Mapping #fw-req-17
               |
               v

POST-NAT (Internet side)
  198.51.100.25:62011 -> 203.0.113.20:443  TCP

              [return path must match NAT/session mapping]
```

The backend or LB will see `198.51.100.25:62011`, not necessarily source IP `10.42.5.17`. If DNAT maps VIP `203.0.113.20:443` to private server `10.30.0.25:8443`, add **destination translation** at the exact point where it occurs.

**Do not merely write "firewall allows port 443."** You must know which direction the policy applies to, whether source/destination are **pre- or post-NAT**, whether state covers the **return path**, and whether the flow traverses the same stateful firewall.

### 5.3. Asymmetric Return Path

```text
                      forward path
Client -> FW-A (creates state/NAT) -> Backend
  ^                                      |
  |                                      |
  +----------------- FW-B <--------------+
                      return path
```

If the architecture requires return traffic to traverse FW-A to match state, return traffic routed via FW-B can be dropped even though the forward path reached the backend. The client sees only repeated SYNs or read timeouts. During diagnostics, inspect routes **from the backend back to the source IP the backend actually sees**, considering NAT mappings and policies/VRFs. A traceroute from the client will not expose the full return path.

### 5.4. Notes When Using Flow Logs

An `ALLOW` log may only prove the flow was **permitted by policy at that point**, not that the server processed it successfully. A `DROP` log needs:

- Specific device/hop, direction, interface/zone.
- Source/destination tuple used by the log (pre- or post-NAT).
- Rule/policy ID and timestamp.
- Did packets actually reach the device?
- Were there retransmissions, session timeouts, or state mismatches?

Avoid proposing broader allow rules simply because logs are missing: reproduce and check the exact flow first.

## 6. Forward Proxy, Reverse Proxy, Load Balancer: Three Distinct Roles

### 6.1. Forward Proxy: Client Explicitly Talks to the Proxy

Diagram for an HTTPS request through an explicit proxy:

```text
Client 10.10.1.15                      Forward proxy 10.20.0.10
       |                                         |
       | TCP to 10.20.0.10:3128                  |
       |---------------------------------------->|
       | CONNECT api.example.com:443             |
       |---------------------------------------->|
       |<--------------------- 200 Connection Established (if allowed)
       |                                         |
       |                  Proxy DNS origin -> IP 203.0.113.20
       |                                         |
       |                              TCP to 203.0.113.20:443
       |                                         |-------> Origin/LB
       |              TLS to origin inside tunnel or TLS terminate per policy
```

If the proxy only **tunnels CONNECT**, TLS to the origin can run end-to-end inside the tunnel without the proxy decrypting it. If the proxy performs **TLS interception**, the client terminates TLS at the middlebox, which opens a separate TLS session to the origin. This is a security and diagnostic boundary that must be drawn clearly; never assume every proxy decrypts TLS.

When a proxy exists, `api.example.com` in the URL is not necessarily the **client's TCP destination IP**. Always ask where the first TCP connection goes.

### 6.2. Reverse Proxy: User Side Points to a VIP/Frontend

Example:

```text
Client
  |
  | TCP/TLS to api.example.com:443
  v
Reverse proxy / Ingress VIP 203.0.113.20
  | [TCP terminate? TLS terminate?]
  |
  | HTTP request / new upstream TCP connection
  +-------------------------> Backend A 10.30.0.25:8080
  |
  +-------------------------> Backend B 10.30.0.26:8080
```

The diagram should note:

- Does the proxy **terminate TLS** or only do **TCP passthrough**?
- If terminating TLS, does it re-encrypt with TLS on the proxy→backend hop?
- How does it route: by hostname, HTTP Host/`:authority`, path, header, or mTLS identity?
- How is the upstream backend selected (pool, health check, sticky session, round robin, consistent hash)?
- What error does the proxy return on upstream failure: 502, 503, 504, reset, or gRPC status?

HTTP 502 on the client can be generated by the proxy when the **upstream connection fails**, even when client→proxy TCP/TLS is completely healthy.

### 6.3. L4 Load Balancer vs. L7 Reverse Proxy

| Characteristic | L4 load balancer | L7 reverse proxy/API gateway |
|---|---|---|
| Typical routing basis | Source/dest IP, port, protocol, flow state | Host, path, headers, cookies, HTTP/gRPC method |
| TCP/TLS termination | Mode-dependent: passthrough, NAT, TCP proxy, or TLS offload | Usually terminates HTTP/TLS, though designs vary |
| Headers/HTTP status | Does not necessarily see or generate HTTP statuses | Can generate or rewrite HTTP statuses and bodies |
| Evidence | Flow mappings, backend health, connection state | Access/error logs, upstream timings, request ID, status |
| When drawing | Specify the exact L4 mode; do not assume "LB always terminates TCP" | Mark frontend/upstream connections and TLS re-encryption |

An LB may act as a TCP proxy with **two independent TCP connections** without inspecting HTTP; a NAT-mode LB can forward packets without ever generating HTTP status codes. Use configuration and flow logs to determine the mode.

## 7. TLS/HTTP/gRPC: Draw Protocol Termination Points

After TCP connect, standard HTTPS runs a TLS handshake, followed by HTTP requests/responses. We must separate **lower-layer packets** from **what upper-layer components see**.

### 7.1. TLS Termination Is a Critical Edge

```text
Client               API Gateway                   Backend
  |                       |                           |
  | TCP #A                |                           |
  | TLS #A ===============|                           |
  | HTTP GET ------------>|                           |
  |                       | TCP #B                    |
  |                       | TLS #B (if re-encrypted)  |
  |                       |==========================>|
  |                       | HTTP GET ---------------->|
  |                       |<---------- HTTP 200/503 --|
  |<--- HTTP 200/502/504 -|                           |
```

Client-side measurements only observe **TLS #A**; an HTTP 502 from the gateway may stem from a **TLS #B** error. Drawing simply "Client → Backend: HTTPS" hides the boundary.

For each TLS segment, record:

- TLS peer/endpoint: client→gateway or gateway→backend?
- Hostname/SNI, selected certificate, trust CA, mTLS if used.
- TLS 1.2/1.3, ALPN (HTTP/1.1, HTTP/2) per evidence.
- Which component sees the decrypted HTTP request?
- Did the failure occur before TCP, during the TLS handshake, or after TLS?

### 7.2. Difference Between HTTP Status Codes and Transport Errors

| Observation | What can be concluded | What cannot be concluded yet |
|---|---|---|
| SYN receives no SYN-ACK | TCP connect did not complete at client point | Whether server is down or which firewall blocked |
| TCP connects, TLS ClientHello sent, no ServerHello received | TLS did not complete on that attempt | Wrong certificate; could be path, policy, or MTU |
| TLS completes, HTTP 503 received | Frontend returned an HTTP response over TLS | Whether the backend received the request |
| HTTP 504 received from gateway | Gateway timed out waiting on upstream per its logic | That the backend did not execute the transaction |
| HTTP 200 + business error body | HTTP response succeeded per status code | That the business outcome succeeded |
| gRPC HTTP/2 200 + `grpc-status: 14` | HTTP/2 response arrived; RPC got UNAVAILABLE | That backend returned HTTP 503; inspect status origin |
| HTTP/2 headers 200 then stream reset | Headers arrived, but the stream failed | That the full response was received |

If the client receives no HTTP response, some tools show `http_code=000` or `status=0`; that is **not a standard HTTP status code**. Combine exit codes, transport errors, packets, and logs to classify.

### 7.3. gRPC Requires Marking Trailers and Streaming

Traditional gRPC runs over HTTP/2. A response can carry HTTP `:status: 200` alongside `grpc-status: 5` (NOT_FOUND) or `14` (UNAVAILABLE) in **trailers**. If a streaming RPC receives several messages and then hits an HTTP/2 `RST_STREAM`, it cannot be considered complete merely because HTTP 200 headers arrived.

On a gRPC diagram, also record:

- RPC method and deadline.
- Does the proxy/sidecar terminate HTTP/2 or translate gRPC-Web/JSON?
- Final `grpc-status` at client; were trailers received completely?
- Stream ID, GOAWAY/RST_STREAM/cancellation if relevant.
- How is request/trace ID propagated across hops?

This separates infrastructure faults from business statuses such as NOT_FOUND or FAILED_PRECONDITION.

## 8. The Backend Is Not the End of Every Transaction

Do not stop the diagram at "backend" when symptoms involve dependencies like databases, caches, message brokers, identity providers, or third-party APIs.

```text
Client --> Ingress/API Gateway --> Order service
                                     |
                                     +--> PostgreSQL / DB
                                     |
                                     +--> Redis cache
                                     |
                                     +--> Inventory gRPC service
                                     |
                                     +--> Message broker (async job)
```

There are two key outcome patterns:

1. **Synchronous path**: the request waits on DB/Redis/Inventory. If a dependency is slow, the gateway may return 504 before the backend finishes.
2. **Asynchronous path**: the backend returns HTTP 202 Accepted and pushes a job to a queue; there is no proof yet that the business operation completed. The diagram must include worker, broker, DB, and status tracking.

### 8.1. Pinpointing Slowness with Milestones

Hypothetical example, 4.2 seconds total:

```text
Client DNS      0.01s
Client TCP      0.04s
Client TLS      0.08s
Gateway queue   0.15s
Backend API     4.00s
  -> DB query   3.70s
Client timeout  3.00s
```

These numbers illustrate the reasoning approach; depending on the client, milestones may be **cumulative**, so do not add them by mistake. If the client times out before the backend finishes, the backend may still commit. The diagram should show client/gateway/backend **deadlines**, request fate after client disconnect, and retry/idempotency rules.

### 8.2. When Logs Exist on Only One Side

If backend logs show "request received," you can assert the request reached **a backend instance**, but not whether the response reached the client. If gateway logs show 502, that does not prove the backend is broken: inspect the upstream error type and whether the backend sent any response.

Build an **observation-point table** instead of a single arrow line:

| Measurement point | Observable | Missing evidence? |
|---|---|---|
| Client | DNS result, TCP/TLS, HTTP status/timeout | Cannot directly see whether backend committed |
| Gateway | Request ID, selected upstream, status/timing | May not see pre-gateway NAT/routing |
| Backend | Request received, business outcome, dependency timing | Does not know whether client received response |
| Database | Query/transaction commit | Does not know whether HTTP response reached client |
| Firewall | Packet allow/drop, NAT/session | Does not know HTTPS payload or business outcome |

## 9. Draw the Return Path Too: Packet Paths Are Not Always Symmetric

A common diagramming error is drawing arrows only from client to server. In stateful networks, the **return path** is sometimes the root cause.

### 9.1. Both Directions of One Connection

```text
                 Forward path (request)
Client 10.42.5.17 --> FW-A/SNAT --> LB --> Backend
      ^                                       |
      |                                       |
      +---------------- FW-B -----------------+
                 Return path (response?)
```

If FW-B lacks state for the flow created on FW-A, return packets may be dropped. At the client, symptoms can include TCP SYN retries, read timeouts, TLS handshake timeouts, or retransmissions. Check:

- Route on the backend/LB **back to the post-NAT source IP** it actually sees.
- NAT/session table: source/destination mappings, timeouts, and which device holds state.
- Does ECMP, policy routing, or failover route the two directions through different firewalls?
- Does a proxy terminate TCP between segments? If so, the return path of each **independent connection** must be drawn separately.

### 9.2. Traceroute Cannot Draw Every Hop

`traceroute`/`mtr` helps find **routers that reply to probes** when TTL/Hop Limit expires. Limitations:

- A hop that suppresses ICMP may display `*` while forwarding normal traffic properly.
- ICMP, UDP, and TCP probes may hit different ACLs/ECMP paths than application traffic.
- Traceroute from A→B does not fully show B→A.
- Proxies/LBs/overlays/MPLS can hide connection boundaries or hops.
- A hop's RTT includes the **ICMP reply return path** and ICMP processing time, not purely forwarding latency through that hop.

Place trace data on the diagram as **"probe observations"**, rather than copying every traceroute IP as the guaranteed sole path of requests.

## 10. Two Sample Diagrams: Expected and Observed

### 10.1. Expected Diagram for an App Without a Forward Proxy

This is a **hypothetical environment**, not representing a live system:

```mermaid
flowchart LR
    C["Pod orders<br/>10.42.5.17"] -->|DNS A/AAAA| D["Cluster DNS<br/>10.96.0.10"]
    D -.->|answer 203.0.113.20| C
    C -->|TCP 443| G["Node / Gateway"]
    G -->|forward| F["Firewall + SNAT<br/>10.42.5.17 → 198.51.100.25"]
    F -->|TCP 443| L["Ingress VIP<br/>203.0.113.20<br/>TLS terminate"]
    L -->|HTTP upstream 8080| B["Order API<br/>10.30.0.25"]
    B -->|DB query| DB["Database"]
```

**Read the diagram together with its assumptions:**

- The client resolves the hostname via Cluster DNS.
- The DNS resolver returns the VIP IP; DNS **is not on the TCP path to ingress**.
- The firewall performs SNAT, and ingress terminates TLS.
- Backend port 8080 is shown as internal HTTP for illustration; if production uses mTLS or a service mesh, **that edge must be drawn differently**.
- Several nodes may share physical hardware; the diagram illustrates **logical roles**.

### 10.2. Observed Diagram When Failure Occurs Upstream

Suppose measurements produce:

```text
[OK] Pod -> DNS: A api.example.com = 203.0.113.20
[OK] Pod -> gateway: route get via eth0/gateway verified
[OK] Pod -> ingress 203.0.113.20:443: TCP handshake succeeded
[OK] Pod -> ingress: TLS handshake succeeded with SNI
[OK] Pod <- ingress: HTTP 502, request_id=req-demo-42
[OK] Ingress log: upstream_connect_failed to 10.30.0.25:8080
[?]  Ingress -> backend: cause of connect failed unverified
[?]  Firewall between ingress and backend: no logs/capture yet
[?]  Backend: listener/capacity at failure time unknown
```

**Observed** diagram:

```text
Pod --DNS OK--> Resolver --A record--> VIP
 |
 | TCP/TLS OK
 v
Ingress / reverse proxy --TCP 8080 ERROR--> Backend
 |                 ^
 | HTTP 502        |
 +-----------------+
          |
          v
       Client

Actual failing segment to collect:
Ingress --> firewall? --> backend network? --> backend listener?
```

**Measured conclusion:** "The client reached ingress and received HTTP 502; ingress logged an upstream TCP connect failure to the backend. Insufficient evidence to determine whether firewall, routing, or backend listener is the cause." Do not modify frontend DNS or certificates without relevant evidence.

### 10.3. If a Forward Proxy Exists: Draw a Different Diagram

Do not force a forward proxy into the diagram like a default router. Example where **the client opens TCP to the proxy**:

```text
[Client]
   |
   | DNS query for proxy.corp.example (if needed)
   v
[DNS resolver] --> Proxy IP 10.20.0.10

[Client] --TCP:3128--> [Forward proxy 10.20.0.10]
                             |
                             | DNS api.example.com (if proxy resolves)
                             | TCP:443 to origin/VIP
                             v
                        [Firewall / NAT]
                             |
                             v
                    [Ingress api.example.com]
                             |
                             v
                         [Backend]
```

In an HTTPS `CONNECT` tunnel without TLS inspection, the client can negotiate TLS end-to-end with the origin **over its TCP connection to the proxy**. If the proxy inspects/terminates TLS, draw a separate TLS endpoint at the proxy and a new session onward to the origin.

## 11. Tools to Verify Each Edge of the Diagram

Each command below has a **specific measurement goal**. Replace IPs/hostnames with systems you are authorized to check. Prefer read-only/observational commands; do not alter routes, firewall rules, or DNS config while gathering evidence.

### 11.1. DNS: Name, Records, Resolver

```bash
# Resolve via host's NSS/resolver (if getent is available).
getent ahosts api.example.com

# Query absolute DNS; inspect A, AAAA, and CNAME if present.
dig api.example.com. A
dig api.example.com. AAAA
dig api.example.com. CNAME

# If systemd-resolved is used, inspect per-interface resolvers/domains.
resolvectl status

# Inspect traditional stub resolver configuration.
cat /etc/resolv.conf
```

**Limitations:** `dig` does not necessarily use the same NSS/cache/split DNS as the application. A browser may use DoH, Java/Go apps may have dedicated resolvers, and a Pod has its own `dnsPolicy`. For precision, capture QNAME and IP from the **exact failing process/container**.

### 11.2. Route/Gateway: To Which IP, Out Which Interface?

```bash
ip -4 route get 203.0.113.20
ip -br address
ip -4 rule show

# Observe hops replying to TCP probes on port 443 when traceroute supports it.
traceroute -n -T -p 443 203.0.113.20
```

`traceroute` is a supporting check, not sole proof of the application's path. If route lookup differs from traffic due to proxy/NAT/VRF, document that difference before drawing.

### 11.3. TCP/TLS: Separating Blocked Connections from Handshake Errors

```bash
# TCP-only connect; does not test TLS/HTTP.
nc -vz -w 3 203.0.113.20 443

# Test HTTPS with proper hostname while pinning VIP IP.
curl -v --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.20 \
  https://api.example.com/health

# Inspect certificate/handshake with SNI and hostname verification.
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error < /dev/null
```

A successful `nc` only shows TCP connect completed, not that TLS is valid. `curl --resolve` keeps SNI/HTTP Host per the URL while testing a specific IP, **but if an HTTP proxy is active**, requests may still connect to the proxy; inspect `curl -v` output and proxy settings.

**Do not use `curl -k` as a fix**: disabling certificate verification masks identity/trust failures. If the task is checking TLS certificates, keep verification enabled against the proper trust store.

### 11.4. HTTP: Capturing Status, Connected IP, and Milestones

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health

# Read response headers and HTTP status for an authorized endpoint.
curl -sS -D - -o /dev/null \
  -w '\nstatus=%{http_code}\n' \
  https://api.example.com/health
```

`curl -w` timestamps are **cumulative from the start**, so do not sum them directly. When proxies or connection reuse are involved, TCP/TLS milestones need special care. By default `curl` can exit 0 even on HTTP 404/500; record **both tool exit code and HTTP status**.

### 11.5. gRPC: Checking Final Status Instead of Only HTTP 200

```bash
# When the gRPC server supports reflection, is authorized, and uses TLS.
grpcurl api.example.com:443 list

# Example read RPC; method/schema must exist on the real system.
grpcurl -vv -d '{"id":"item-demo-1"}' \
  api.example.com:443 \
  inventory.v1.InventoryService/GetItem
```

If reflection is disabled, an appropriate proto/protoset is needed; reflection failing **does not prove** the gRPC runtime is broken. Record final `grpc-status`, request ID, deadline, and trailers. Do not invoke mutating RPCs as probes unless safe/idempotent conditions exist.

### 11.6. Packet Capture: Seeing Which Interface Packets Traverse

```bash
# On the exact source interface, capture TCP to VIP briefly.
sudo tcpdump -ni eth0 -s 0 -w client-https.pcap \
  'host 203.0.113.20 and tcp port 443'

# Capture TCP and ICMPv4; ICMP from intermediate routers has IPs other than the VIP.
sudo tcpdump -ni eth0 -s 0 -w client-path.pcap \
  '(host 203.0.113.20 and tcp port 443) or icmp'

# Observe traditional DNS, if the client sends over port 53.
sudo tcpdump -ni any -tttt -s 0 \
  '(udp port 53 or tcp port 53)'

# Filter TCP SYN, FIN, RST when analyzing the saved file.
tcpdump -nn -tttt -r client-https.pcap \
  'tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0'
```

Useful Wireshark display filters:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
dns
tls.handshake.type == 1
http.response.code >= 400
http2
```

**Technical note:** TLS encrypts HTTP. Not seeing HTTP status in an unencrypted PCAP **does not prove** the backend returned no HTTP response. With TLS 1.3, many handshake messages after ServerHello are also encrypted. If the client uses HTTP/3, observe QUIC/UDP 443 instead of filtering TCP only.

**Safety note:** PCAPs can contain service names, internal IPs, or private data. Restrict duration, interfaces, filters, and access rights; never capture indiscriminately in production. Across multiple measurement points, synchronize clocks and record full **pre-/post-NAT** sources/destinations.

## 12. Recording Evidence Directly on the Diagram

Rather than drawing a solid line all the way to the backend when parts are unmeasured, label **each edge's status**.

### 12.1. Per-Hop Evidence Table

| Edge | Expected | Observed | Evidence | Confidence |
|---|---|---|---|---|
| Client → resolver | DNS returns VIP | A record `203.0.113.20` | `getent` + query log | High for that run |
| Client → gateway | Via `eth0` interface | `ip route get` picks gateway | Route lookup | Medium; no packet capture |
| Gateway → firewall | SNAT source | Server sees public IP | LB log + NAT table | High if tuple/time match |
| Firewall → ingress | TCP 443 permitted | SYN/SYN-ACK/ACK present | Two-sided capture | High |
| Ingress TLS | SNI `api.example.com` | TLS handshake OK | Curl/ingress TLS log | High |
| Ingress → backend | HTTP upstream to `10.30.0.25:8080` | Ingress logs upstream timeout | Proxy error log | Medium; drop hop unclear |
| Backend → DB | DB query completes | No logs yet | None | Unverified |

An edge may have a **valid route** without carrying packets; similarly, a firewall allow log shows policy permits traffic, not that the backend processed it. Distinguish:

- **Config evidence:** route tables, rules, service discovery, timeout policies.
- **Packet evidence:** SYN, ACK, TLS records, source/destination tuples, FIN/RST.
- **Application evidence:** request ID, HTTP/gRPC status, business outcome.
- **Inference:** hypothesis without direct measurement.

### 12.2. Using Falsifiable Hypotheses

Example hypothesis: "HTTP 504 is caused by the backend losing its route back to the gateway."

What must be checked?

1. Did the backend receive the request with the same trace ID?
2. Did the backend send a response or TCP ACK toward the upstream gateway?
3. What is the route from the backend to the **upstream address seen by the backend**?
4. Did a firewall drop the session or is routing asymmetric?
5. If the backend replied normally yet the gateway still timed out with 504, on which edge was the response lost?

If the backend never received the request, a hypothesis about the backend's **return path** is unlikely; prioritize checking the **forward path from the gateway**.

## 13. Process for Building a Diagram During a Real Incident

### Step 1 — Pick One Representative Request

Select one failing request or specific flow. Capture timestamp, source host/namespace, hostname/IP, method/path (with sensitive data masked), port, protocol, request/trace ID, and verbatim error code. Do not try to represent every request in the entire system on a single diagram.

### Step 2 — Draw a Separate DNS Diagram

Record process → stub/cache → DNS resolver/forwarder → answer. Flag if actual resolver, split DNS, or proxy-side origin DNS is unconfirmed. Attach the **actual IP** ultimately selected by the app or proxy.

### Step 3 — Draw the First IP Hop

From the exact source, draw interface, route/VRF, and gateway. If the client uses a **forward proxy**, the first IP destination is the proxy, not the origin. If going directly to a VIP, draw the route to the VIP.

### Step 4 — Mark Policy, NAT, and Termination Boundaries

For firewalls, record pre-/post-NAT tuples, rule/session IDs, and direction. For LBs/proxies, mark connections #A/#B, TCP/TLS termination points, upstream IP/port, and protocol. Never equate one logical HTTP arrow with one single TCP connection.

### Step 5 — Draw Backend/Dependencies Only When Relevant

From proxy/ingress to backend and backend to DB/cache/queue, attach HTTP/gRPC method, deadline, timeout, and request ID where available. If the app returns 202 and runs async, draw the **queue/worker path** separately.

### Step 6 — Draw the Return Path

For each connection, identify the return route, post-NAT source/destination, and whether a stateful firewall requires path symmetry. If the return path has not been measured, mark it **unknown**.

### Step 7 — Attach Collected Evidence

Attach sanitized commands/outputs, packet timestamps, log IDs, and sources. Mark edges:

- `PASS`: evidence matches that specific test.
- `FAIL`: evidence of failure at the measured layer/point.
- `UNKNOWN`: insufficient data.
- `EXPECTED ONLY`: design states traffic should cross here, not yet measured.

Never mark `PASS` for "configured properly" without observing actual traffic.

### Step 8 — Pick the Least-Invasive Next Test

The choice should **distinguish between two hypotheses**. For example:

- DNS returning the wrong IP or wrong route? Pin the IP while keeping hostname/SNI using `curl --resolve`.
- TCP connects but TLS fails? Inspect SYN/ACK then ClientHello/ServerHello and TLS endpoint logs.
- Client gets 502? Inspect upstream error logs and TCP between proxy→backend.
- Backend receives the request but client times out? Capture the return path, check deadlines/NAT, and inspect response logs.
- Only one Pod fails? Compare routes/DNS/proxy inside that Pod and a control Pod rather than taking host-node config as representative.

### Step 9 — Update the Diagram After Every Measurement

If a hypothesis is refuted, switch solid lines to dashed or mark **"not observed"** instead of leaving the old guess as fact. After remediation, repeat the exact same test; verify expected/observed paths, TCP/TLS/HTTP/gRPC outcomes, and business impact.

## 14. Six Practical Scenarios

### Scenario A — Laptop Reaches API, Kubernetes Pod Cannot

**Symptoms:** `curl https://api.example.com/health` succeeds from a laptop. Inside Pod `orders`, DNS returns the same IP, yet TCP connect times out.

**Two paths to draw:**

```text
Laptop: 192.0.2.10 -> Office GW -> Egress FW -> VIP 203.0.113.20

Pod:    10.42.5.17 -> Pod netns -> Node CNI/overlay -> Node GW/NAT?
                      -> Egress FW/Policy? -> VIP 203.0.113.20
```

**Procedure:**

1. Verify DNS from both the **Pod** and laptop return the same A/AAAA IP at test time.
2. Inside the Pod read routes, policies, and DNS/proxy config; on the node inspect egress paths with appropriate privileges.
3. Test TCP to the same IP/port 443; record SYN/RST/timeout.
4. Capture at Pod/node or egress gateway when authorized; distinguish drops at Pod policy, CNI, NAT, firewall, or outside the cluster.
5. Record the post-SNAT source IP seen by the LB, since Pod IPs may not be routable outside the cluster.
6. Only investigate TLS/HTTP once TCP is healthy.

**Takeaway:** a laptop and a Pod are **two different network sources**. Do not conclude "DNS is broken" when DNS is right and TCP SYN has no path to the target. Do not draw Pod → Internet directly if CNI and egress NAT are unverified.

### Scenario B — Client HTTPS Succeeds, Yet Gateway Returns 502

**Symptoms:** Client receives HTTP 502 after a clean TLS handshake to `api.example.com`. Proxy log: `upstream_connect_failed 10.30.0.25:8080`.

**Diagnostic diagram:**

```text
Client == TCP/TLS OK ==> Ingress --TCP 8080 ?--> Backend
   ^                       |
   |<---- HTTP 502 ---------+
```

**Checks:** read routes from ingress to backend IP, listener/backend health, firewall/NetworkPolicy on the upstream segment, and capture concurrently. If ingress cannot send SYN, check routes/host; if backend receives SYN and sends RST, check listener/policy rejection; if ingress retransmits SYN, bisect the path to find the drop.

**Measured conclusion:** "Failure is on the upstream connection per ingress logs; unclear whether backend or firewall is the cause." Client→ingress TLS is **not the issue supported by evidence**.

### Scenario C — Fails Only on VPN: Wrong DNS or Wrong Route?

**Symptoms:** With VPN on, `api.corp.example` resolves to `10.50.20.15`; with VPN off, it returns another IP or none. Some apps fail TLS/HTTP.

**Diagram needs two branches:**

```text
VPN OFF:
Client -> External resolver -> A: 203.0.113.20 -> Internet GW -> External VIP

VPN ON:
Client -> Internal split DNS -> A: 10.50.20.15 -> VPN tunnel -> Internal FW -> Internal VIP
```

**Investigation:** compare QNAME/answers, per-link DNS servers, actual destination IP used by the app, routes per IP, TLS SNI/cert, and firewall policy. If returning an internal IP is intentional, the differing path may be by design; the fault may lie in VPN routing or internal certificates rather than "bad DNS."

**Takeaway:** DNS determines the **intended destination**, while routing determines the **path to that destination**; diagram and test them separately without changing DNS and VPN routes simultaneously.

### Scenario D — Firewall Logs Allow, Yet Backend Sees No Request

**Symptoms:** Firewall logs `ALLOW TCP 443` for the public source, client still times out, backend has no request logs.

**Hypotheses:** firewall passed SYN, yet the connection never completed; wrong NAT mapping, return path misses firewall, TLS never reached ingress, or backend logs do not record handshakes.

**Checks:**

1. Confirm the ALLOW policy matches the exact 5-tuple/timestamp and pre-/post-NAT addresses.
2. Capture before and after the firewall; do SYN/SYN-ACK/ACK appear at both points?
3. If TCP reaches ingress cleanly, check TLS ClientHello/ServerHello and proxy request logs.
4. If the proxy never opened an upstream request, having no backend log is expected.
5. If an upstream request was sent, inspect backend listener/routes/firewall and timings.

**Conclusion:** "Firewall ALLOW" does not equal end-to-end API success. The diagram must state up to **which edge** evidence exists.

### Scenario E — Backend Commits Successfully, Yet Client Receives 504

**Symptoms:** Gateway returns 504 after 3 seconds; backend reports the transaction committed at second four.

**Timing diagram:**

```text
Client --------> Gateway ------------> Order Service --------> Database
   |               |                       |                     |
   |               | upstream request      | BEGIN, COMMIT       |
   |               |<--- no response ------|                     |
   |<--- HTTP 504 --| timeout 3s           |----- COMMIT 4s ---->|
```

**Takeaway:** There is evidence of **gateway timeout** and **backend commit**, not that the request failed to execute. Do not blindly retry creating orders. Inspect request/transaction IDs, idempotency keys, per-hop deadlines, and outcome logs. Diagrams must extend to DB/queues when assessing business state.

### Scenario F — Explicit Proxy Causes Testing the Wrong Target

**Symptoms:** Browsers/apps behind a corporate proxy cannot reach `api.example.com`; a technician runs `ip route get 203.0.113.20`, sees a valid route, and concludes the network is healthy.

**More accurate diagram:**

```text
Browser --> TCP 10.20.0.10:3128 (Proxy) --> CONNECT api.example.com:443
                                             |
                                             v
                                       Proxy DNS/egress
                                             |
                                             v
                                      203.0.113.20:443
```

**Checks:** verify whether the client uses a proxy, proxy URL/IP, `CONNECT` policy, `407 Proxy Authentication Required` or `403` logs, proxy origin DNS, proxy→VIP connectivity, and TLS handshake capability. The route from the browser directly to `203.0.113.20` may be **irrelevant** if the browser only opens TCP to `10.20.0.10`.

**Takeaway:** identify **which host initiates the connection to the destination** before choosing where to measure and run commands.

## 15. Mistakes to Avoid

- **Putting the DNS server inline in the TCP/HTTPS chain as a mandatory router:** DNS queries and data paths are separate flows.
- **Drawing only a hostname without the actual IP from the failing attempt:** DNS/CDN/A/AAAA can send attempts to different endpoints.
- **Taking routes on the host instead of the container/Pod/VRF:** source and routing domain may differ.
- **Assuming every app connects directly to the origin:** forward proxies, sidecars, or HTTP CONNECT change the TCP endpoint.
- **Treating gateway, firewall, NAT, LB, and proxy as one type of device:** their roles and evidence differ.
- **Omitting pre- and post-NAT addresses:** the backend sees a different address than the real client, skewing log and return-route analysis.
- **Failing to distinguish frontend TLS termination from upstream TLS:** HTTP 502 can still occur even when client→gateway TLS is healthy.
- **Believing HTTP 200 proves business success:** the API may return a domain error or a truncated stream.
- **Treating gRPC HTTP/2 200 as grpc-status OK:** final gRPC status and trailers are what must be read.
- **Omitting the return path:** NAT state and asymmetric routes can drop SYN-ACKs or responses.
- **Copying an entire traceroute as the guaranteed path:** ICMP rate limiting, ECMP, tunnels, and ICMP return paths distort output.
- **Equating "no backend log" with "request never reached backend network":** logging may happen after TLS/proxy or be dropped; verify with captures and gateway logs.
- **Equating firewall ALLOW with healthy app connectivity:** an allow rule does not guarantee TCP/TLS/HTTP success.
- **Assuming one post-recovery check reflects the path during the failure:** align timestamps with route changes, DNS TTLs, and logs.
- **Changing DNS, routes, firewall rules, and timeouts simultaneously:** destroys causal isolation and increases blast radius.
- **Sharing unredacted PCAPs/logs:** can expose internal IPs, credentials, tokens, cookies, and payloads.

## 16. Incident Handoff Diagram/Record Template

Example filled out for a hypothetical incident:

```text
INCIDENT ID       : INC-DEMO-042
Time window       : 2026-12-08 09:00–09:15 ICT (UTC+07:00)
Symptom           : 7/20 GET /health from Pod orders timed out; control host OK
Impact            : One namespace/Pod group; cluster-wide unverified
Actual source     : Pod orders-api, IP 10.42.5.17, namespace orders
Target name       : api.example.com
Selected IP       : 203.0.113.20:443, IPv4
DNS path          : Pod -> CoreDNS 10.96.0.10 -> answer A 203.0.113.20
Proxy/VPN         : No explicit proxy seen; sidecar presence needs verification
Pod route         : default via eth0/CNI; then node gateway
Firewall/NAT      : Expected SNAT to 198.51.100.25; no mapping log yet
TLS endpoint      : Ingress VIP 203.0.113.20:443
Expected backend  : Order API 10.30.0.25:8080
HTTP/gRPC         : HTTPS HTTP/2, GET /health
Request ID        : req-demo-42
Observed          : DNS A valid; client -> ingress TCP/TLS OK;
                    client received HTTP 502; ingress logged upstream connect failed
Missing           : Ingress -> backend capture; backend route; NAT/session logs
Hypothesis        : Upstream connection error, not frontend DNS/TLS
Next test         : Check upstream route/listener and capture both sides for same flow
Not done          : No DNS, firewall, or route changes made
Post-fix check    : Repeat same IP/SNI/port; check HTTP status,
                    upstream logs, request ID, and error rate
```

### 16.1. Compact Text Diagram Template for Tickets

```text
DNS:
Client -> [resolver: x.x.x.x] -> [QNAME + QTYPE] -> [answer: y.y.y.y]

DATA:
[Client source IP:port]
   -> [Interface + Gateway / VRF]
   -> [Firewall policy + NAT mapping]
   -> [Proxy/LB IP:port; TCP/TLS terminate?]
   -> [Backend IP:port; HTTP/gRPC request ID]
   -> [DB/cache/queue if relevant]

RETURN:
[Backend / Proxy] -> [route to post-NAT source] -> [stateful FW/NAT] -> Client

EVIDENCE:
[OK/FAIL/UNKNOWN] per hop + timestamp + command/log/capture
```

## 17. Self-Check Exercises

### Exercise 1 — Is DNS on the HTTPS Path?

A colleague's diagram says: `Client → DNS Server → Firewall → API Server`. What is inaccurate?

**Answer:** If the DNS server only provides name resolution, it is not a mandatory router for TCP/HTTPS. Draw a **separate DNS branch** (client → resolver → IP answer) and a **separate data branch** (client → gateway → firewall/NAT → API endpoint). If a special proxy is involved, label that role explicitly.

### Exercise 2 — Choosing the Right Target with a Forward Proxy

An HTTP client has `HTTPS_PROXY=http://proxy.corp.example:3128`. The API host is `api.example.com`. To investigate the initial TCP connect, where should you check the route?

**Answer:** Route to the **proxy's IP** actually used by the HTTP client on TCP port 3128, then investigate proxy→origin separately. Do not assume the client→origin route governs reachability when using an explicit proxy.

### Exercise 3 — NAT Changes the Source IP

Client `10.42.5.17:51520` undergoes SNAT to `198.51.100.25:62011` toward the server. To which address must the server route its replies?

**Answer:** The server/server-side next hop normally routes back to the **source IP it observes**: `198.51.100.25`. The SNAT device must hold state/mapping to translate replies back to `10.42.5.17:51520`. Draw both tuples and handle proxy-split connections separately.

### Exercise 4 — HTTP 502 at the Frontend

The client receives HTTP 502 from ingress after completing TLS. Which segment needs inspection?

**Answer:** Client→ingress TCP/TLS worked well enough to deliver HTTP 502. Prioritize ingress upstream error logs, ingress→backend connections, backend listener, and firewall/NAT/routes on that segment. Do not rule out DNS/frontend entirely if multiple targets exist, though there is no evidence they are the cause yet.

### Exercise 5 — Same Hostname, Different IPs

Two runs of `traceroute api.example.com` show different paths. Can you conclude routing changed?

**Answer:** Not yet. Record the **actual target IP** and IPv4/IPv6 on each run; DNS/CDN may return different IPs. Only after pinning identical IP, source, probe method/port, and timestamp alongside route/log checks can you evaluate routing.

### Exercise 6 — Gateway Timeout, Backend Commit

The gateway returns 504 after 3 seconds; the backend logs COMMIT at second four. May the client unconditionally retry POST?

**Answer:** No. Client/gateway timeout does not prove the backend failed to process it. Require idempotency keys, transaction IDs, duplicate-processing safeguards, and business-outcome verification. The diagram must extend to the DB and per-hop deadlines.

### Exercise 7 — Firewall Allows, Yet TLS Still Times Out

Firewall logs show ALLOW TCP 443. The client sends ClientHello and never receives ServerHello. Can you treat the firewall as unrelated and immediately conclude the certificate is wrong?

**Answer:** No. ALLOW is evidence at one single point; capture packets on client and TLS endpoint, inspect retransmissions, MTU/PMTUD, inspection, and the return path. The certificate has not even reached the client yet; there is no basis to diagnose a certificate error.

### Exercise 8 — gRPC 200 Yet Failed

Proxy logs show HTTP/2 `:status 200`; the gRPC client receives `grpc-status: 14`. What is the conclusion?

**Answer:** An HTTP/2 response arrived, yet the RPC received **UNAVAILABLE**. Inspect gRPC trailers/transport errors, proxy/sidecar, upstream backend health, and request/trace ID. Do not treat HTTP 200 as RPC success.

### Exercise 9 — Which Edges Are Verified?

You have:

```text
ip route get -> valid gateway
curl -> Connected to ingress; TLS OK; HTTP 504
ingress log -> upstream response timeout
backend log -> request received
DB log -> no data
```

Classify each edge as PASS, FAIL, or UNKNOWN.

**Suggested answer:** DNS/target IP needs extra evidence if unrecorded; host route is only **configured/lookup**, not proof of the entire path; client→ingress TCP/TLS PASS; HTTP received 504 from ingress; ingress→backend shows the backend received the request yet **no response arrived in time**; backend→DB UNKNOWN. Investigate backend/dependency timing, return path, and timeout budgets rather than concluding the DB failed.

---

**Takeaway:** To draw a path diagram useful for troubleshooting, ask: **"Who resolves the name? Who opens TCP to which IP? Which branch does gateway/routing pick? How do firewall/NAT alter tuples? Which proxy terminates TCP/TLS and opens a new upstream connection? Did the backend receive the request, send a response, and complete business processing? Which way does the return path go?"**. Record **expected path, observed path, unknowns, and evidence at every hop**. Only when the diagram answers those questions does diagnostics have a solid basis for testing and remediation without guesswork.
