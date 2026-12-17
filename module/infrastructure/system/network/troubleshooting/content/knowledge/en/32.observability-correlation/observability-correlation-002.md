# Identifying Addresses and Ports Before and After Each Proxy or NAT Layer

## Learning Objectives

In the **Observability Correlation** chapter of the **NETWORK_TROUBLESHOOTING** module, many investigations start with a question like: “The application says the client is `10.10.2.8`, the firewall sees `203.0.113.18`, and the gateway access log records `192.0.2.44` — which packets belong to the same request?” Treating source/destination addresses at every device as an immutable identity leads to blaming the wrong hop, missing where SYN-ACK was lost, configuring firewalls for the wrong IP range, or mistaking legitimate traffic for an attack.

**NAT (Network Address Translation)** can rewrite IP addresses and, with NAPT/PAT, ports of the **same transport connection**. An **L7 proxy** typically **terminates one connection** and **opens a new connection** to the upstream, changing source port, destination port, TCP sequences, and TLS session. A real path may also traverse load balancers, service mesh sidecars, cloud NAT gateways, Kubernetes Service VIPs, and multiple policy layers.

This lesson establishes a method to **identify addresses and ports before and after each proxy or NAT layer**, correlating records by observation point, protocol, time, and request traces. The emphasis is on **measurement, verification, and isolating root cause**, rather than changing routes, firewalls, NAT, or proxy configs by guesswork.

After this lesson, you can:

1. Identify the **5-tuple** at each hop: source IP/source port, destination IP/destination port, protocol, direction, and time.
2. Distinguish **SNAT, DNAT, NAPT/PAT, port forwarding, hairpin NAT, NAT44, NAT64** from **TCP/HTTP reverse proxies** and load balancing with or without source-IP preservation.
3. Diagram the path **client → edge NAT/LB → reverse proxy → service mesh proxy → backend**, separating **forward and return paths**.
4. Know which fields in conntrack, flow logs, packet captures, Nginx/Envoy/HAProxy logs, and application logs help correlate flows, along with their limitations.
5. Distinguish the **TCP peer address seen by the application** from **declared client addresses in HTTP headers** like `X-Forwarded-For` and `Forwarded`.
6. Understand when **PROXY protocol** passes L4 source/destination metadata **without** changing the actual TCP socket peer to the client's IP.
7. Correlate multiple upstream attempts/retries, pooled connections, HTTP/2 streams, NAT port reuse, and backend changes over time.
8. Choose the right interface/network namespace to capture packets before and after NAT, using safe read-only Linux/Windows/Kubernetes commands.
9. Pinpoint faults across **route, firewall, NAT state, TCP, TLS, HTTP/gRPC, or proxy**, avoiding misattribution caused by tuple changes.
10. Write an evidence report separating **Observed, Configured, and Hypothesis**, protecting sensitive data, and proposing only approved changes.

> **Core rule:** There is no “single source IP:port for the entire request” when the path traverses NAT and multiple proxies. Each log only reports the **addresses and ports at its own observation point**, and evidence is required to bridge the hops.

## 1. Start With the 5-Tuple, Protocol, and Observation Point

For TCP or UDP, a **5-tuple** is commonly written as:

~~~text
(protocol, source IP, source port, destination IP, destination port)
~~~

Example:

~~~text
TCP 192.0.2.44:54010 -> 198.51.100.25:443
~~~

This represents the **path at one measurement point**, not the identity of the entire transaction. Systems should also record: UTC timestamp, direction, interface/network namespace, NAT zone, proxy/listener/cluster, TCP connection ID or tracking ID, and request/trace ID when available.

### 1.1. Commonly Confused Fields

| Field | What It Describes | Does Not Prove by Itself |
| --- | --- | --- |
| Source IP | Source address in packet/flow **at capture point** | Original address before all NAT |
| Source port | Transport source port observed at the hop | Original process or client identity |
| Destination IP | Packet destination at the **current stage** | Final backend after DNAT/LB/proxy |
| Destination port | Destination port in the current packet | Actual app port after port translation |
| Protocol | TCP=6, UDP=17... depending on log source | HTTP version or gRPC status |
| TCP connection ID | One connection per specific proxy/telemetry | Shared ID across all proxies |
| HTTP request ID | One request once inside HTTP processing | Always present on TCP/TLS failures |
| Trace ID | Set of distributed tracing spans if propagated | Every span reflects packet-level path |
| UTC timestamp | Event time at log source | Clocks across nodes are strictly synchronized |
| Interface/namespace | Packet/socket observation point | All interfaces along the path carry identical traffic |

### 1.2. A 5-Tuple Is Not Always Sufficient to Distinguish Flows

Two connections using the same addresses and ports can occur **at different times** due to port reuse; **multiple network namespaces or NAT zones** can also reuse identical private IP:ports. For TCP, add **SYN/connection creation time, NAT conntrack state, interface/zone, and TCP sequence context**; for HTTP through proxies, add **request ID/trace ID**. Never link two log lines 20 minutes apart merely because their 5-tuples match.

### 1.3. RFC 5737 Addresses Used in This Lesson

This lesson uses **192.0.2.0/24**, **198.51.100.0/24**, and **203.0.113.0/24** as documentation examples, alongside RFC 1918 private ranges like `10.0.0.0/8`. Example addresses are **not real Internet endpoints** to probe; in practice, substitute authorized addresses and avoid posting sensitive data to public channels.

### 1.4. Each Hop's Result Must Be Recorded as “Observed,” Not “Definitely Traversed”

If an edge capture sees packet `192.0.2.44:54010 → 198.51.100.25:443`, the proper conclusion is “packet observed at the edge capture point.” You cannot yet claim it reached the backend, which NAT translation it underwent, or that the response reached the client without further evidence.

## 2. Diagramming Topology With Every Translation and Connection Boundary

An illustrative multi-layer path:

~~~text
Client browser
192.0.2.44:54010
      |
      | Flow A: TCP to public VIP 198.51.100.25:443
      v
Edge firewall / L4 load balancer
[DNAT public VIP -> proxy private IP, possibly SNAT]
      |
      | Flow A' after translation, still TCP connection A
      v
Reverse proxy / Ingress proxy
[terminates inbound TCP/TLS and HTTP request]
      |
      | Flow B: NEW TCP connection to upstream
      v
Service mesh / internal L7 proxy (if any)
[may terminate and originate another connection]
      |
      | Flow C: another connection or transparent forwarding
      v
Backend application
10.2.6.33:8080
~~~

This is an **illustrative logical diagram**. Some paths omit an L4 LB, some LBs use direct server return (DSR), some use direct L7 load balancing, some use Kubernetes Service DNAT via kube-proxy/eBPF, and some use an ambient mesh instead of sidecars. **Never assume a product always performs SNAT/DNAT or always inserts two proxies.**

### 2.1. Mark Boundaries Before Reading Logs

At each box in the diagram, ask:

- Is this an **L3–L4 NAT/forwarder** or a **proxy that terminates the TCP socket**?
- Does this layer **change source IP, destination IP, source port, or destination port**?
- Is the capture point **before or after** translation, or on another veth/tunnel interface?
- Does the proxy open a **new upstream connection**, use pooling/retries, or forward transparently?
- Does the reply path follow **conntrack/NAT reverse mapping** or a **proxy's separate TCP connection**?
- Is **application metadata** present, such as `X-Forwarded-For`, `Forwarded`, `traceparent`, or **PROXY protocol**?

### 2.2. A “Client IP” Line on a Dashboard Can Mean Three Different Things

1. **TCP peer address:** the socket IP:port received by the OS/proxy.
2. **Original client address along the proxy chain:** value extracted from headers or PROXY protocol **after applying trust policy**.
3. **Business identity:** authenticated account/session/user ID, which is not synonymous with a public IP shared by many users behind NAT.

Never use a single `clientIp` field interchangeably across all three without documenting its source and trust context.

## 3. L3/L4 NAT: Changes Tuples Without Creating a New HTTP Request

In classic NAT, the gateway translates addresses and/or ports on packets and generally maintains **translation state** so the return direction is reversed symmetrically.

### 3.1. SNAT/NAPT: Changing Source IP and Possibly Source Port

Suppose an internal application opens:

~~~text
Pre-NAT:
  TCP 10.10.2.8:52144 -> 198.51.100.80:443

Post-NAT:
  TCP 203.0.113.18:61008 -> 198.51.100.80:443
~~~

The gateway translates source IP `10.10.2.8` to `203.0.113.18` and source port `52144` to `61008`. This is **source NAT with port translation**, often called NAPT/PAT. **Do not assume NAT always changes the port**; many implementations try to preserve the original port when possible, changing it only to avoid collisions or per policy.

### 3.2. DNAT / Port Forwarding: Changing Destination

~~~text
Pre-DNAT:
  TCP 192.0.2.44:54010 -> 198.51.100.25:443

Post-DNAT:
  TCP 192.0.2.44:54010 -> 10.2.4.21:8443
~~~

Here the client still believes it is calling the VIP/443; the backend/service at private `10.2.4.21:8443` receives the flow after destination IP/port translation. If the backend replies under valid state, reverse translation lets the client see the response from `198.51.100.25:443`. **Do not apply this diagram to an L7 LB that opens a new TCP connection.**

### 3.3. SNAT and DNAT Can Both Occur on the Same Flow

~~~text
Before edge:
  192.0.2.44:54010 -> 198.51.100.25:443

After edge:
  10.2.0.5:41002  -> 10.2.4.21:8443
~~~

At the backend, the actual TCP peer may be `10.2.0.5:41002` rather than the client. This could be **double-sided NAT**, an **L4 proxy**, or an **L7 proxy** depending on the deployment; **tuple changes alone cannot classify it**. You need dataplane config and connection state/proxy logs.

### 3.4. Why NAT Requires Reverse Mapping

~~~text
Forward original:   10.10.2.8:52144 -> 198.51.100.80:443
Forward translated: 203.0.113.18:61008 -> 198.51.100.80:443

Reply on Internet:  198.51.100.80:443 -> 203.0.113.18:61008
Reply to client:    198.51.100.80:443 -> 10.10.2.8:52144
~~~

A reply packet may not be received if conntrack state **does not exist, expired, was evicted, hit a different device, or was blocked by policy/firewall**. Hence an outbound flow log `ACCEPT` does not guarantee reverse packets can return.

### 3.5. Do Not Treat Translated IPs and Ports as a Formula

A NAT allocator may keep the original source port, change it, follow endpoint/address-dependent mapping rules, use multiple public IPs, or span multiple NAT zones. You cannot compute a post-NAT port solely from the original port. You need **NAT session/translation logs or packet evidence on both sides** with accurate timestamps.

## 4. Conntrack and NAT State: Matching Original and Reply Tuples

On Linux Netfilter/conntrack (when the kernel/module is in use), a connection entry can store an **original-direction tuple** and **reply-direction tuple**, TCP state, timeout, zone, NAT status, and packet/byte counters. Formatting and exposed fields vary by kernel/tool/version, and the **reply tuple is not always printed as a post-NAT forward line the way you might expect**.

### 4.1. Conceptual Example, Not Mandatory Output

~~~text
original:
  src=10.10.2.8 dst=198.51.100.80 sport=52144 dport=443

reply:
  src=198.51.100.80 dst=203.0.113.18 sport=443 dport=61008

NAT binding:
  client source 10.10.2.8:52144
  translated source 203.0.113.18:61008
~~~

When seeing `src/dst/sport/dport` repeated twice in one entry, identify the **original/reply directions**. Flows that have not yet seen return packets carry `UNREPLIED`; `ASSURED` state applies in conntrack terms and **does not imply HTTP 200**.

### 4.2. TCP States and NAT Session Lifetime

- `SYN_SENT`, `SYN_RECV`, `ESTABLISHED`, `TIME_WAIT` in socket/TCP/conntrack **do not share identical semantics** between OS socket state and conntrack state.
- NAT mappings for UDP/QUIC have different timeouts than TCP and may experience **idle eviction**.
- An L4/L7 proxy can maintain a long-lived connection pool while the client-side socket has already closed.
- Session table fullness/eviction can cause intermittent failures, but requires **drop counters, memory/state logs, and flow correlation** rather than inferring from “port changed.”

### 4.3. NAT Mappings Can Be Reused

For example, public tuple `203.0.113.18:61008` belongs to client A at 10:00, but after expiration may be assigned to client B at 10:20. **Do not attribute client A's identity to every log sharing port 61008 all day.** You need timestamps, destination/protocol, NAT device/zone, mapping lifecycle, and logs/trace IDs when available.

### 4.4. Identical Private IPs Across Two Network Namespaces

Two Pods in different clusters can share `10.2.4.21`, or multiple container runtimes may use overlapping subnets. Conntrack entries require network namespace/zone/host/instance identity. A 5-tuple is not globally unique when private address spaces are reused.

### 4.5. Conntrack Data Requires Security Controls

Session tables can expose topology, IP endpoints, ports, and user-related flows. Running `conntrack -L` may require `CAP_NET_ADMIN` privileges and impose heavy load on high-connection gateways; **never dump the full table in production** when only a narrow flow is needed and authorization is missing.

## 5. Reverse Proxies Differ Fundamentally From NAT at Transport

When Nginx, Envoy, HAProxy, or an HTTP proxy **terminates TCP/TLS** from the client and forwards HTTP to the backend, it usually **creates an independent upstream TCP connection**.

~~~text
TCP connection A:
  client 192.0.2.44:54010 -> ingress 198.51.100.25:443
  TLS session A / client TCP seq A / client source port 54010

Reverse proxy terminates A, parses HTTP:
  GET /v1/items, Host: api.example.test
  X-Request-ID: req-7f (if present)

TCP connection B:
  proxy 10.2.4.21:42128 -> backend 10.2.6.33:8080
  TCP seq B / possibly plaintext HTTP or TLS session B
~~~

**TCP sequence/ack numbers do not carry over from A to B.** The backend system does not see TCP peer IP `192.0.2.44`, seeing `10.2.4.21` instead. The original client address survives only in metadata if the proxy **adds and forwards it properly**.

### 5.1. Four Key Differences

| Mechanism | Opens New TCP Socket? | Can Change Tuple? | How to Link End-to-End |
| --- | --- | --- | --- |
| Classic kernel DNAT | Not necessarily | Changes destination IP/port | NAT/conntrack map + pcap |
| Classic kernel SNAT/NAPT | Not necessarily | Changes source IP/port | NAT/conntrack map + pcap |
| HTTP reverse proxy | **Yes**, between downstream/upstream | Two independent 5-tuples | Request ID/trace/context + proxy logs |
| TCP stream proxy | **Yes**, between downstream/upstream | Two independent TCP connections | Connection ID/proxy session logs + timestamps |
| Transparent forwarding without socket termination | Depends on implementation | May NAT/encapsulate | Data-plane translation/forwarding evidence |
| DSR / direct server return | Depends on LB mode | May preserve source and bypass LB on reply | LB config + backend route/capture |

Do not use this table as a universal definition for all cloud LBs; the same LB service may support multiple modes with different source preservation, SNAT, or proxying behaviors.

### 5.2. Nginx TCP Peer vs Original Client Info

In an Nginx HTTP access log, commonly used variables include:

| Variable | Meaning in Applicable Context | Limitations |
| --- | --- | --- |
| `$remote_addr` | Remote client IP for the request after modules like realip (if configured) | May differ from initial peer socket |
| `$remote_port` | Remote port in connection/request context | May change under realip/proxy-protocol |
| `$realip_remote_addr` | Original client address before realip rewrite, when module has data | Not guaranteed present/accurate in all configs |
| `$server_addr`/`$server_port` | Local listener IP/port | Not necessarily the public VIP before DNAT |
| `$upstream_addr` | Upstream server addresses attempted/connected | May have multiple values due to retries |
| `$upstream_connect_time` | Upstream connection timing if recorded | Not end-to-end DNS+HTTP time |
| `$request_id` | Request ID provided by Nginx/context | Not automatically propagated across all hops |
| `$proxy_protocol_addr` | Address from PROXY protocol when listener enables it | Requires trusted sender and matching protocol |

If `real_ip_header X-Forwarded-For` is configured, `$remote_addr` can be replaced by an address derived from the header and trusted proxy list. **Do not call `$remote_addr` the raw TCP source** when realip is enabled.

### 5.3. Envoy Views Upstream/Downstream Relative to Itself

Envoy access logging typically uses concepts like `downstream_remote_address`, `downstream_local_address`, `upstream_host`, `upstream_local_address`, `upstream_cluster`, `response_flags`, `request_id`. On a source outbound proxy, “upstream” might be a destination gateway/sidecar; on a destination inbound proxy, upstream is the app backend. Record **proxy identity, listener/direction, cluster, and selected host**, rather than equating fields across two proxies.

### 5.4. HTTPS Termination and TLS Origination

~~~text
Client -- HTTPS/TLS A --> Gateway
Gateway -- HTTP/plain --> Backend
or
Gateway -- HTTPS/TLS B --> Backend
~~~

TLS SNI and peer certificates on connection A differ from SNI/certificates on connection B if TLS re-origination occurs. **IP/port addresses** in socket logs describe only the hop; TLS hostname/HTTP Host or `:authority` may be a name different from the destination IP. Never run cURL to `https://10.2.6.33` as a substitute for testing `https://api.example.test` when Host/SNI determines virtual hosting/routing.

## 6. Complete Example With Three Translation/Proxy Boundaries

Suppose a client accesses a public VIP, the load balancer DNATs to ingress, and the ingress reverse proxy opens a new TCP connection to the app. This is an **illustrative hypothetical model** for recording evidence, not applicable to every cloud.

~~~text
Client:
  192.0.2.44:54010 -> 198.51.100.25:443 (TCP connection A)

Edge L4 LB, before translation:
  192.0.2.44:54010 -> 198.51.100.25:443

Edge L4 LB, after DNAT:
  192.0.2.44:54010 -> 10.2.4.21:8443 (still connection A)

Ingress reverse proxy inbound socket:
  TCP peer 192.0.2.44:54010
  TCP local 10.2.4.21:8443
  HTTP request ID req-7f

Ingress reverse proxy upstream socket (new connection B):
  10.2.4.21:42128 -> 10.2.6.33:8080

Backend application socket:
  peer 10.2.4.21:42128
  local 10.2.6.33:8080
  HTTP request ID req-7f (if forwarded)
~~~

### 6.1. Hop-by-Hop Correlation Table

| Hop | Observation Point | Source IP:port | Destination IP:port | Relationship |
| --- | --- | --- | --- | --- |
| A0 | Client egress | 192.0.2.44:54010 | 198.51.100.25:443 | TCP A |
| A1 | LB ingress | 192.0.2.44:54010 | 198.51.100.25:443 | TCP A before DNAT |
| A2 | LB egress | 192.0.2.44:54010 | 10.2.4.21:8443 | TCP A after DNAT |
| A3 | Ingress downstream | 192.0.2.44:54010 | 10.2.4.21:8443 | TCP A terminates |
| B0 | Ingress upstream | 10.2.4.21:42128 | 10.2.6.33:8080 | New TCP B |
| B1 | Backend inbound | 10.2.4.21:42128 | 10.2.6.33:8080 | TCP B |

**Do not** link A0 to B1 by searching for source port 54010 on the backend. They belong to **two different TCP connections**. Link A→B via proxy logs showing the request/stream forwarded to `10.2.6.33:8080`, request ID/trace ID, and matching timestamps.

### 6.2. If the LB Also SNATs, the Client IP at Ingress Changes Too

~~~text
A2 after DNAT + SNAT:
  10.2.0.5:41002 -> 10.2.4.21:8443
~~~

Then `$remote_addr` at ingress may be `10.2.0.5`. The **Original client IP** can be passed via an LB-added L7 header or PROXY protocol if supported by the design. Without trusted metadata, ingress cannot accurately guess `192.0.2.44` from socket tuple `10.2.0.5:41002`.

### 6.3. Adding a Service Mesh

If ingress upstream calls service proxy Pdst, and Pdst opens its own connection to the app, there is now **connection C**:

~~~text
B: ingress:42128 -> Pdst:15006 (example port, mesh-dependent)
C: Pdst:newSourcePort -> app:8080
~~~

Do not treat port 15006 as a universal rule; Istio sidecars, ambient waypoints, and other implementations route per configuration. There may be **mTLS between proxies** and plaintext to the app, or separate app TLS. Each boundary must record both **socket addresses** and **identity/request metadata**.

## 7. Return Path and Stateful Flows: Forward-Only Diagrams Are Not Enough

With kernel NAT, replies undergo **reverse translation**. With proxies, replies traverse **separate connections at each proxy**. These two mechanisms require different investigative steps.

### 7.1. Replies Through DNAT Can Be Reversed

~~~text
Forward after DNAT:
  192.0.2.44:54010 -> 10.2.4.21:8443

Reply before reverse DNAT:
  10.2.4.21:8443 -> 192.0.2.44:54010

Reply after reverse DNAT:
  198.51.100.25:443 -> 192.0.2.44:54010
~~~

If the reply bypasses the stateful NAT device, the client may see responses from an unexpected private backend IP, or packets may be dropped by routing/firewalls/state checks. Never stop after confirming the request SYN reached the backend; verify **SYN-ACK/response** on both sides.

### 7.2. Replies Through a Reverse Proxy Span Two Connections

~~~text
Backend app:
  10.2.6.33:8080 -> 10.2.4.21:42128 (TCP B reply)

Ingress proxy:
  198.51.100.25:443 -> 192.0.2.44:54010 (TCP A reply after LB translation)
~~~

The proxy reads the HTTP response on B and writes a response down A; it may buffer/modify status, headers/body, retry upstream, or drop the connection. **The backend's TCP ACK on B is not the ACK sent by the client on A.** For “upstream reset before response started,” collect logs/captures on both B and A to distinguish.

### 7.3. Full Duplex and Direction in Flow Logs

A flow log may summarize ingress/egress by network interface or its own metadata. “Incoming” on a backend NIC and “outgoing” on a proxy NIC are not identical concepts across providers/tap points. Always record **observation point, local interface, actual packet direction, and transport state** before aligning counts.

### 7.4. Stateless Firewalls and Asymmetric Routing

With stateful NAT/firewalls, if the forward leg goes through device A while the reply goes through device B lacking state, B may drop it. With stateless ACLs, rules must cover the exact source/destination ports **after translation at the hop under inspection**. Never edit an inbound rule for the original client CIDR when the actual backend sees a different NAT source CIDR.

## 8. X-Forwarded-For and Forwarded: Declared Info, Not Packet IPs

When an L7 proxy needs to convey original client info to the backend, it may send:

~~~http
GET /v1/items HTTP/1.1
Host: api.example.test
X-Forwarded-For: 192.0.2.44, 10.2.0.5
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.test
X-Request-ID: req-7f
~~~

**Headers do not change the real source IP of the upstream TCP connection.** The backend socket can see peer `10.2.4.21:42128`, while the HTTP header carries `192.0.2.44`.

### 8.1. XFF Is a Convention-Based String Without Default Authentication

By common convention, proxies append the remote peer address to `X-Forwarded-For`, though some proxies rewrite, preserve, or strip it completely. Clients on the Internet can also **forge XFF values themselves**. If an edge proxy forwards untrusted client headers verbatim, the first element **cannot be trusted as the original IP**.

### 8.2. Trusting the Right Proxy Hops

~~~text
Untrusted client
   |  Can forge X-Forwarded-For
   v
Trusted edge ingress
   - Observe actual downstream socket peer
   - Sanitize/replace untrusted headers according to policy
   - Append trusted client metadata
   v
Trusted internal proxy
   - Check immediate upstream peer identity/IP
   - Append/preserve only under trusted-hop policy
   v
Backend
   - Parse forwarded chain using documented trusted-proxy rules
~~~

In Nginx, `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive` control trusted senders and IP selection from the chain. Envoy/HAProxy have their own settings. Never assume the first or last element is a valid client IP without knowing the chain and trust policy.

### 8.3. The RFC 7239 Forwarded Header

~~~http
Forwarded: for=192.0.2.44;proto=https;host=api.example.test
Forwarded: for=192.0.2.44;by=10.2.0.5;proto=https
~~~

`Forwarded` can carry `for`, `by`, `host`, `proto` with specific quoting/IPv6 syntax. It is **not inherently trustworthy** merely because it follows the RFC; verify the hop generating the header. `Forwarded` and `X-Forwarded-For` can simultaneously hold **non-matching values** if chain rules differ.

### 8.4. Distinguishing Host/SNI/Authority From Destination IP

| Field | Layer/Source | Meaning |
| --- | --- | --- |
| TCP destination `10.2.6.33:8080` | Transport socket | Actual destination at upstream hop |
| HTTP/1.1 `Host` | HTTP header | HTTP virtual host/routing |
| HTTP/2 `:authority` | HTTP/2 pseudo-header | Request authority |
| TLS SNI | TLS ClientHello | TLS server name requested by client |
| `X-Forwarded-Host` | Proxy metadata | Outer host if sender is trusted |
| `X-Forwarded-Proto` | Proxy metadata | Outer scheme per trusted proxy |
| `X-Forwarded-For` | Proxy metadata | Client/intermediary chain per policy |

Host/SNI need not match the IP literal, but names and routes must match design/certificates. When debugging virtual hosts, do not cURL the backend IP instead of the hostname URL and assume identical behavior.

### 8.5. Original IP Differs From User Identity

A single public client address can represent many users behind CGNAT/corporate VPNs; a request ID can be client-set. Do not use unauthenticated `XFF` as the sole source for authorization/rate-limiting/auditing. Attribution requires separate auth identity and trust chains.

## 9. PROXY Protocol: Source/Destination Metadata at Connection Start

An L4 LB/TCP proxy can send **PROXY protocol v1 or v2** to announce the original source/destination tuple to a downstream listener.

~~~text
Client TCP:
  192.0.2.44:54010 -> 198.51.100.25:443

LB TCP upstream:
  10.2.0.5:41002 -> 10.2.4.21:8443

First bytes of PROXY v1 on LB->listener connection:
  PROXY TCP4 192.0.2.44 198.51.100.25 54010 443\r\n

Then application bytes (e.g., TLS ClientHello)
~~~

- PROXY **v1** is a textual preamble; **v2** is a binary format that can carry TLVs.
- The listener must be **configured to support PROXY protocol** and trust only authorized senders.
- A TLS listener without PROXY support will fail parsing upon seeing `PROXY` bytes before TLS.
- A listener requiring PROXY protocol will fail direct connections that do not send it, depending on implementation.
- Reading a PROXY header **does not change the raw TCP peer IP**: the backend still sees `10.2.0.5` on the socket.

### 9.1. PROXY Fields and XFF Can Appear Together

~~~text
TCP peer at ingress:     10.2.0.5:41002
PROXY original source:   192.0.2.44:54010
PROXY original dest:     198.51.100.25:443
XFF passed to backend:   192.0.2.44, 10.2.4.21
TCP peer at backend:     10.2.4.21:42128
~~~

These values describe **different layers**, not necessarily contradictions. Both XFF and PROXY require a **trust boundary**: unauthorized callers could forge metadata if permitted to connect to an unprotected listener.

### 9.2. Never Use PROXY Protocol as an Ad-Hoc Test

Do not manually send a PROXY preamble to a production listener or toggle `proxy_protocol` on a gateway just to see if the IP changes. That alters the wire protocol format and can break TLS/HTTP for valid traffic. Use existing configs/logs or an approved lab/canary.

## 10. Proxy Logs: Need Both Downstream and Upstream Sockets

An access log suitable for correlation should include: UTC timestamp, proxy instance/listener/direction, downstream remote/local addresses, upstream selected host, upstream local socket address when supported, route/cluster, HTTP request/trace ID, response status, retry attempts, duration, and error details.

### 10.1. Common Nginx Address and Port Variables

| Variable | Meaning | Limitations |
| --- | --- | --- |
| `$remote_addr` | Client IP in Nginx request context | May be rewritten by realip module |
| `$remote_port` | Remote port in context | May change per realip/PROXY policy |
| `$realip_remote_addr` | Address before realip rewrite when available | Not logged by default |
| `$server_addr` / `$server_port` | Local listening address/port | May be a private socket after LB DNAT |
| `$upstream_addr` | Upstream endpoint(s) | May have multiple values due to retries |
| `$upstream_connect_time` | Upstream connection time | Not DNS+HTTP total |
| `$request_id` | HTTP request ID in Nginx context | Not automatically logged by backend |
| `$proxy_protocol_addr` | Original address from PROXY metadata when received | Requires trusted sender and matching listener |

Example log format for **approved environments only**:

~~~nginx
log_format hoptrace escape=json
  '{"time":"$time_iso8601",'
  '"id":"$request_id",'
  '"remote":"$remote_addr:$remote_port",'
  '"pre_realip":"$realip_remote_addr",'
  '"proxy_protocol":"$proxy_protocol_addr",'
  '"local":"$server_addr:$server_port",'
  '"host":"$host",'
  '"upstream":"$upstream_addr",'
  '"status":$status,'
  '"upstream_connect":"$upstream_connect_time",'
  '"request_time":"$request_time"}';
~~~

**This is an illustrative snippet only**, not a complete `nginx.conf`; variables may be empty, logs can become very large and contain sensitive data. Do not alter production logging without approval and known retention/masking.

### 10.2. Envoy Fields Shift per Proxy/Hop

Envoy concepts worth tracking include `downstream_remote_address`, `downstream_local_address`, `upstream_local_address`, `upstream_host`, `upstream_cluster`, `response_flags`, `response_code_details`, and `request_id`. Upstream on a **source proxy** is not necessarily the app backend—it could be a destination proxy/waypoint. Record **proxy name, inbound/outbound, route, and selected endpoint**.

### 10.3. Synthetic Envoy JSON Example

~~~json
{
  "time": "2026-12-08T03:10:12.120Z",
  "proxy": "edge-ingress-1",
  "request_id": "req-7f",
  "downstream_remote_address": "10.2.0.5:41002",
  "downstream_local_address": "10.2.4.21:8443",
  "upstream_cluster": "api-v1",
  "upstream_host": "10.2.6.33:8080",
  "upstream_local_address": "10.2.4.21:42128",
  "response_code": 503,
  "response_flags": "UC",
  "response_code_details": "upstream_reset_before_response_started{connection_termination}",
  "duration_ms": 38
}
~~~

This log is **not production data** or a guaranteed schema across all Envoys. `UC` describes upstream termination from the logging proxy's perspective and **does not prove the destination app emitted a TCP RST**. Compare destination proxy and backend logs.

### 10.4. One-to-Many Request IDs During Retries

One `req-7f` request can have three upstream attempts to three different IPs. `$upstream_addr` may record multiple endpoints, and backend logs may contain multiple entries. Hence **do not demand 1:1** correspondence between downstream HTTP requests and upstream TCP connections. Record attempt count, idempotency, duration, and selected upstream per attempt. A single HTTP/2 source TCP connection also carries multiple concurrent streams/requests.

### 10.5. Request IDs Are Correlation Tools, Not Authentication Proof

If clients arbitrarily set `X-Request-ID` and the proxy does not normalize it, requests may collide or be spoofed. Cross-check timestamp, proxy identity, route, remote tuple, stream ID, trace parent, and backend logs; never attribute an entire flow solely from one ID string.

## 11. Flow Logs, Firewall Logs, and PCAP Have Different Granularities

| Source | Strong Observations | Limitations |
| --- | --- | --- |
| Application access log | HTTP method/path/status, request ID, socket peer if logged | Does not know SNAT/DNAT before gateway |
| Reverse proxy access log | Downstream/upstream peer, route, retries, response | Not always includes upstream local port |
| NAT session/conntrack log | Original/reply tuples, translation/state/lifetime | Lacks URL/gRPC status |
| Cloud VPC/VNet flow log | Tuples logged at interface/scope, direction, counts, action | Aggregated/sampled, lacks packet order |
| Firewall rule log | Disposition at device/policy | Does not prove backend HTTP success |
| PCAP at an interface | SYN/SYN-ACK/ACK/RST/FIN, sequences, timings | Does not specify cloud rule matches |
| Distributed trace | Request/span boundaries, retries/latency | Misses uninstrumented L3/L4 hops |
| LB logs | Frontend/backend target, timing when supported | May lack connection-level NAT mapping |

### 11.1. ACCEPT Is Not End-to-End Success

A cloud flow record showing `ACCEPT` at the source does not guarantee the backend received the packet or that the reply returned. A client PCAP showing SYN does not identify where a hop dropped packets. Join records by **exact resource, interface, direction, tuple, and UTC** before concluding.

### 11.2. Absence of Logs Differs From Absence of Packets

HTTP access logging can occur **after parsing headers**. A TLS handshake failing before HTTP parsing leaves no HTTP request ID. Cloud flow logs involve sampling, aggregation, delivery delay, or excluded flows. PCAPs can have wrong interfaces/namespaces/filters or collector drops. An absent record is only negative evidence within the measured scope.

### 11.3. Packet Counts Are Not HTTP Request Counts

One HTTP/2 TCP connection can serve many streams; one request can trigger multiple upstream retries; one NAT mapping can serve many HTTP calls on a pooled connection. Do not equate session/flow row/packet counts with request counts without HTTP/trace correlation.

## 12. Packet Capture Before/After NAT: Filters Must Match Each Point's Tuple

~~~text
Client 10.10.2.8:52144 -> Server 198.51.100.80:443

Gateway LAN point L (pre-SNAT):
  10.10.2.8:52144 -> 198.51.100.80:443

Gateway WAN point W (post-SNAT):
  203.0.113.18:61008 -> 198.51.100.80:443
~~~

Example on a Linux gateway with corresponding interfaces:

~~~bash
# Only when owning the gateway and authorized to capture.
# Cap at 10 seconds or 120 packets, 128-byte snaplen.
sudo timeout -s INT 10 tcpdump -ni lan0 -nn -c 120 -s 128 \
  'tcp and host 10.10.2.8 and host 198.51.100.80 and port 443'

sudo timeout -s INT 10 tcpdump -ni wan0 -nn -c 120 -s 128 \
  'tcp and host 203.0.113.18 and host 198.51.100.80 and port 443'
~~~

### 12.1. Do Not Filter by the Same Source Port on Both Sides

Post-NAT source port `61008` can differ from `52144`, so filtering `port 52144` on WAN may return nothing even when the flow is active. Use NAT session logs to obtain the translated tuple, or filter narrowly by IP/destination port within a short window with privacy approval.

### 12.2. Captures Must Include the Reply Direction

~~~text
Pre-SNAT reply on WAN:
  198.51.100.80:443 -> 203.0.113.18:61008
Post-reverse-NAT reply on LAN:
  198.51.100.80:443 -> 10.10.2.8:52144
~~~

If WAN sees SYN-ACK while LAN does not see the reply, suspect NAT state/return route/firewall at the gateway **after ruling out capture loss**. If WAN sees no SYN-ACK, investigate the Internet/server/return path before blaming the gateway.

### 12.3. NIC Offloads, Tunnels, and Non-Isomorphic Captures

TSO/GSO/GRO, checksum offload, and overlay encapsulation can make packet lengths and checksums look different across points. NAT forwarding generally preserves TCP sequence relationships if no termination/adjustment occurs; **an L7 proxy creates a new sequence space**, so sequence numbers cannot be compared directly across a proxy. Do not treat “bad checksum” on a TX host capture as certain packet corruption.

### 12.4. Data Limits and Impact

PCAPs can expose API tokens, cookies, PII, and private topology. Do not collect unbounded full payloads, grant arbitrary privileged/`NET_ADMIN` access, or attach raw pcaps to public tickets. Record interface, filter, snaplen, start/end UTC, packets dropped, and tool version.

## 13. Linux: Safe Read-Only Inspection of Sockets, NAT Mappings, and Rules

~~~bash
# On the verified source/proxy host and network namespace:
ip -br address
ip route
ip rule show
ip route get 198.51.100.25
ss -tn
ss -lnt

# Only on a NAT gateway with conntrack-tools/CAP_NET_ADMIN and authorization:
sudo conntrack -L -p tcp \
  --orig-src 10.10.2.8 \
  --orig-dst 198.51.100.80

# Read-only rules/counters if authorized:
sudo nft -a list ruleset
sudo iptables -t nat -vnL
~~~

### 13.1. Original and Reply in Conntrack

A conntrack entry typically shows `src/dst/sport/dport` for **original direction** and **reply direction**; read the exact order and kernel/tool format. The reply tuple is not simply a “new forward tuple” under every NAT mode. Check state, timeout, zone, NAT status, and counter deltas; do not treat `ASSURED` as HTTP 200.

### 13.2. Never Flush NAT/Rules

`conntrack -F`, `conntrack -D`, `iptables -F`, modifying routes, or altering NAT chains are **mutating actions** that can sever sessions. Do not run them “to see if resetting fixes it” without saving evidence, getting owner/approval, and preparing rollback.

### 13.3. NAT Counters Do Not Necessarily Increment per Packet

Some Netfilter NAT rules are evaluated primarily when creating a binding at connection start; chain/rule counters do not represent total packet throughput of established flows. Do not infer absent traffic just because NAT rule counters increase slowly. Measure conntrack, interface counters/PCAP, and the appropriate scope.

### 13.4. Cloud-Managed NAT/eBPF Does Not Expose Conntrack Where You Might Expect

Kubernetes eBPF Service dataplanes or cloud NAT Gateways manage mappings outside standard Linux host conntrack. Absence of a conntrack entry on an app VM does not prove traffic bypassed NAT. Locate the product's actual telemetry and measurement points.

## 14. Windows, Kubernetes, and Cloud: Where Are Mappings Visible?

Windows can read routes/sockets on source or backend hosts, but **cannot directly see NAT session mappings** of an external cloud NAT gateway. Similarly, a Kubernetes Pod cannot by default view node-level conntrack or eBPF Service maps.

### 14.1. Windows: Reading Local/Remote Sockets

~~~powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Find-NetRoute -RemoteIPAddress 198.51.100.25
Get-NetTCPConnection -RemoteAddress 198.51.100.25 -ErrorAction SilentlyContinue
Test-NetConnection -ComputerName 198.51.100.25 -Port 443 -InformationLevel Detailed
~~~

If a Windows backend accepts connections from reverse proxy `10.2.4.21:42128`, `Get-NetTCPConnection` shows the **peer socket of connection B**, not the original client IP `192.0.2.44`. `Test-NetConnection` creates a new connection with a potentially different source port, not a replay of production packets.

### 14.2. Kubernetes Service VIP Differs From Pod Endpoint

~~~text
Service ClusterIP: 10.96.20.30:8080
EndpointSlice target: 10.244.3.16:9090

Client connects to VIP:8080
Service dataplane selects a Pod and may translate destination to PodIP:9090
Ingress controller / service mesh can originate additional TCP connections
~~~

Clusters using kube-proxy iptables/IPVS vs eBPF differ in endpoint selection and NAT/source preservation. Seeing no `iptables` chains on a node **does not prove Services are broken** if the dataplane actually uses eBPF.

### 14.3. Read-Only Commands for Kubernetes Metadata

~~~bash
kubectl config current-context
kubectl -n shop get svc api -o yaml
kubectl -n shop get endpointslices \
  -l kubernetes.io/service-name=api -o wide
kubectl -n shop get pods -o wide

# Read logs from the verified ingress Pod, bounded:
kubectl -n ingress-nginx logs ingress-controller-abc \
  --since=10m --tail=200
~~~

Pod/namespace names are illustrative. `externalTrafficPolicy: Local` can support source IP preservation in some Service topologies; cloud LB SNAT, L7 ingress proxies, and service meshes can still alter peer IPs at the backend. Never treat a single Service field as a guarantee of end-to-end source IP preservation.

### 14.4. Cloud Flow Logs and LB Target Logs

VPC/VNet flow logs provide tuples per enabled **scope/interface/time/direction**, possibly aggregated/sampled. Managed LB logs may record client source, frontend VIP, backend target, and status/timing depending on the product. To bridge hops, know whether the **LB is L4 DNAT, L4 TCP proxy, L7 reverse proxy, or DSR**, instead of applying one NAT diagram to every provider/SKU.

### 14.5. Source Port May Be Absent From Application Logs

HTTP access logs often record client IP or XFF but **omit remote source ports**, especially after realip rewrites. When correlating to NAT bindings, supplement with **downstream socket port** from proxy logs/connection telemetry or captures; never guess ephemeral ports from HTTP request timestamps.

## 15. Variants to Mark Clearly on the Map

### 15.1. Hairpin NAT / Reflection

An internal client calls the public VIP of a server in the same network:

~~~text
10.2.1.10:52010 -> 198.51.100.25:443
       |
       v
Hairpin gateway/LB
  DNAT -> 10.2.4.21:8443
  may SNAT source -> 10.2.0.5:41002
       |
       v
Backend sees translated peer
~~~

If the backend replies directly to the client without passing back through the NAT mapping, asymmetry occurs. **Do not assume every hairpin NAT always forces SNAT**; it depends on topology, routing, and the device. Inspect pre/post tuples and replies.

### 15.2. Direct Server Return (DSR)

In DSR, the LB selects a backend for the forward request, while the backend reply **goes straight back to the client**, bypassing the LB on return. If an LB capture shows no reply, it may be **working as designed**. Verify forwarding mode, backend VIP handling, and captures/source routing before calling it packet loss.

### 15.3. NAT64/DNS64 and IPv6

~~~text
IPv6 client 2001:db8:10::8:53000
    -> synthesized IPv6 destination:443
NAT64 translates to IPv4 tuple using its mapping/pool
    -> 198.51.100.80:443
~~~

With NAT64/DNS64 or 464XLAT, an IPv6 flow at the source becomes an IPv4 flow at the server. Never search for the client's IPv6 address in IPv4 backend logs; check translator/NAT64 prefixes, source mappings, and timestamps. IPv6 can also traverse proxies/NPTv6/NAT66; do not assume IPv6 never alters source addresses.

### 15.4. UDP, QUIC, and NAT Rebinding

UDP has no TCP SYN/FIN. UDP NAT has distinct session lifetime/mapping/filtering semantics and can expire rapidly. QUIC/HTTP3 uses UDP Connection IDs, allowing logical connections to survive **NAT rebinding/5-tuple changes** depending on implementation. Do not use TCP flags to investigate UDP/443; a flow-log ACCEPT does not prove a QUIC handshake succeeded.

### 15.5. HTTP CONNECT / Forward Proxy

~~~text
Client TCP -> explicit proxy:3128
CONNECT api.example.test:443
Proxy TCP -> api.example.test:443
TLS tunnel/application bytes flow across two sockets
~~~

At the client, the socket destination is the proxy, **not the API IP**. The proxy may resolve the API hostname. After CONNECT, the proxy may simply forward bytes or perform authorized TLS inspection. Do not expect a client PCAP to show SYN to the API IP when the app uses a proxy.

### 15.6. Sidecars / Waypoints in a Service Mesh

Each proxy has separate downstream/upstream sockets; mTLS may terminate and re-originate between hops. A source outbound Envoy may call a waypoint rather than the app backend; a destination inbound Envoy then connects to the local app. Correlate by request ID and proxy identity/cluster; never link TCP seq/ports across proxy-terminated connections.

## 16. Correlation Rules: Store Many-to-Many Relationships per Hop

A solid tracing workflow **does not join solely on `source_ip`**.

~~~text
A. Client attempt:
   time, source namespace/IP:port, destination VIP:port, protocol

B. Edge translation:
   pre-NAT tuple, post-NAT tuple, device/zone, binding lifetime

C. Proxy downstream:
   remote/local socket, connection ID, request/stream ID

D. Proxy upstream attempt:
   selected upstream IP:port, local ephemeral port, attempt number

E. Backend:
   socket peer/local, request ID, response/error/log timestamp

F. Reverse path:
   SYN-ACK/RST/FIN, reverse NAT state, proxy response, client receipt
~~~

### 16.1. Not a One-to-One Relationship

One NAT binding can serve many HTTP requests via connection reuse; one HTTP request can generate multiple upstream attempts via retries; one H2 connection holds many streams; one logical QUIC connection can change UDP 5-tuples. **NAT sessions**, **TCP connections**, **HTTP requests**, and **trace spans** are distinct entities.

### 16.2. Annotate Time Across Four Types

| Time Source | What It Represents | Limitations |
| --- | --- | --- |
| PCAP timestamp | Packet at capture point | Clock skew/offload/mirror latency |
| Proxy access log time | Proxy request/response event | Buffering and product-specific semantics |
| Conntrack create/expiry | NAT/session lifetime | Can be refreshed/reused |
| Cloud flow log start/end/ingest | Aggregation window and delivery | Not individual SYN timestamps |

If a NAT source port is reused after an old session expires, two logs sharing the 5-tuple at different times can belong to **two different clients**. Check session lifetime, bidirectional tuples, NAT zone, and time window before attributing.

### 16.3. Request IDs and Trusted Headers

`X-Request-ID` or `traceparent` can be spoofed by clients, rewritten by proxies, absent prior to HTTP parsing, or sampled. Use them as **conditional** correlation keys alongside proxy identity, route, upstream host, and timestamps. Never treat request IDs as cryptographic identities.

### 16.4. Store XFF and TCP Source Separately

Example log data model:

~~~json
{
  "observed_tcp_peer": "10.2.0.5:41002",
  "trusted_original_client_ip": "192.0.2.44",
  "original_client_source": "proxy_protocol_v2",
  "trusted_proxy_identity": "edge-lb-1",
  "proxy_upstream_local": "10.2.4.21:42128",
  "proxy_upstream_remote": "10.2.6.33:8080",
  "request_id": "req-7f",
  "observed_at": "2026-12-08T03:10:12.120Z"
}
~~~

This is an **illustrative schema**, not a guarantee of source metadata validity if the trusted LB is unverified. Separate fields to avoid overwriting raw observed peers with header-provided values.

## 17. Symptom Matrix and Discriminating Verification Steps

| Symptom | Do Not Conclude Immediately | Measure Next |
| --- | --- | --- |
| Backend sees only private LB IP | Original client IP was spoofed | LB SNAT/proxy mode and trusted metadata |
| Client source port missing at backend | Packets never arrived | NAT translation mapping or upstream TCP socket |
| XFF shows public client, TCP peer is proxy | Data contradicts itself | Header trust chain and downstream socket |
| XFF contains strange IP | Definite attack or true client | Edge sanitization, trusted hops, and raw peer |
| Source flow log ACCEPT, app timeout | All firewalls allow flow | LB selected target, backend ingress/reply |
| HTTP 503 at ingress, backend logs HTTP 200 | Backend returned 503 | Proxy local reply, retry attempts, request IDs |
| Proxy upstream reset, app lacks HTTP log | App actively reset | TCP/TLS parser/connection logs on both sides |
| NAT entry UNREPLIED | Internet dropped it | WAN/LAN reverse packets, conntrack/capture quality |
| Translated IP:port reappears 20 min later | Same client | NAT session lifecycle and endpoint/protocol |
| Kubernetes VIP:8080 maps to PodIP:9090 | Application called wrong port | Service targetPort/EndpointSlice/dataplane |
| TCP succeeds but HTTPS fails | DNS/NAT is root cause | TLS SNI/cert/ALPN/proxy policy |
| LB capture sees no reply | Packet loss | DSR LB mode and backend return route |
| Hairpin client timeout | Cloud gateway broken | NAT reflection/source preservation/return path |
| QUIC UDP tuple changes yet still works | Correlation definitely wrong | QUIC rebinding/Connection ID and app telemetry |
| Proxy XFF has client public IP, socket local port differs | NAT misconfigured | L7 proxy creating an independent TCP connection |

## 18. 10-Step Workflow From Source to Destination

### Step 1 — Lock Down the Real Request/Flow

Record verbatim error, UTC, hostname/IP/port/protocol, source network/namespace, selected destination, and request/trace ID if present. Do not treat `clientIp` from an app log as the raw source without knowing the field's provenance.

### Step 2 — Map Address Translation and TCP Termination Boundaries

List NAT, L4/L7 LB, ingress/egress proxies, mesh/sidecars, Kubernetes Service VIPs, and backends. Mark which hops **preserve the TCP connection and rewrite tuples** vs which hops **terminate and open new connections**.

### Step 3 — Collect Original Tuple at Source

From sockets/PCAP/source logs, identify actual local IP:port, remote IP:port, protocol, time, and route. With an explicit proxy, the source's remote peer is the proxy.

### Step 4 — Collect Matching NAT Session Bindings

Record pre/post tuples, NAT device/zone, session create/expire times, direction, and counters. Never guess port mappings or flush conntrack.

### Step 5 — Cross-Check Frontend LB and Selected Backend

Record listener/VIP, LB mode, target IP:port, target health, source preservation, and selected instance. With an L7 LB, expect a new TCP connection to the target.

### Step 6 — Cross-Check Proxy Downstream/Upstream

Capture remote/local addresses, upstream local/remote sockets, request ID, Host/SNI, response flags/details, and attempts. Distinguish TCP peer from XFF/PROXY metadata subject to trust policy.

### Step 7 — Check Which Layer the Backend Reached

Inspect backend sockets/PCAP, listeners, TLS/HTTP logs, and exact request ID. Missing HTTP logs can stem from failures prior to HTTP parsing rather than packets failing to arrive.

### Step 8 — Trace the Return Path

Look for SYN-ACK/RST/FIN, reverse NAT mappings, asymmetric routes/states, proxy responses, or H2 stream resets. Never assign root cause from a single packet direction.

### Step 9 — Audit Reliability

Check log sampling/aggregation/delivery, pcap drops/filters, clock skew, realip/XFF trust, port reuse, and Kubernetes dataplane mode. When logs appear inconsistent, verify matching attempts/connections before suspecting corruption.

### Step 10 — Conclude and Propose Changes

Separate **Observed / Configured / Hypothesis**, list proven hops, remaining gaps, and the lowest-impact next test. Any change to NAT, routes, LB config, XFF trust, or firewalls requires owner, approval, baseline, canary, and rollback.

## 19. Eighteen Diagnostic Scenarios With Solutions

### Scenario A — Client Port Disappears on Backend

**Facts:** Client logs `192.0.2.44:54010 → 198.51.100.25:443`. Backend sees TCP peer `10.2.4.21:42128`; ingress log has request `req-7f`, upstream `10.2.6.33:8080`.

**Analysis:** The ingress proxy **opened connection B** from `10.2.4.21:42128` to the backend; source port 54010 belongs to **connection A**, not connection B. Link via request ID/proxy downstream–upstream logs/time rather than searching for port 54010 on the backend.

### Scenario B — L4 LB DNAT Preserves Source

**Facts:** VIP `198.51.100.25:443` is forwarded by LB to `10.2.4.21:8443`; ingress sees source `192.0.2.44:54010`.

**Analysis:** Consistent with an LB performing **destination DNAT** while preserving source on that path, though mode/config and captures must verify. This may still be the **same TCP connection A** before ingress terminates it. Do not generalize to other LBs configured with SNAT.

### Scenario C — LB SNATs Source and Changes Source Port

**Facts:** Client is `192.0.2.44:54010`, LB backend-facing flow is `10.2.0.5:41002 → 10.2.4.21:8443`.

**Analysis:** Ingress sees **translated peer** `10.2.0.5`. Identifying the original client requires LB session logs, PROXY protocol, or trusted forwarded metadata. You cannot infer 54010 from 41002 or from the private IP.

### Scenario D — Spoofed XFF

**Facts:** Client directly sends `X-Forwarded-For: 203.0.113.100` while its TCP source is `192.0.2.44`. Backend logs `clientIp=203.0.113.100` because it picks the first element.

**Analysis:** Likely untrusted client-supplied metadata. Requires edge sanitization/trust policy, logging raw TCP peer, and accepting forwarded headers only from trusted proxies. **Do not change NAT** to fix client-IP spoofing.

### Scenario E — Nginx realip Alters $remote_addr

**Facts:** Nginx uses the realip module; access log shows `$remote_addr=192.0.2.44` while raw socket peer from the LB is `10.2.0.5`.

**Analysis:** `$remote_addr` was rewritten by realip per trusted headers; `$realip_remote_addr` can expose the pre-rewrite peer. Do not claim the LB preserves source IP merely because remote_addr shows the public client.

### Scenario F — PROXY Protocol Listener Mismatch

**Facts:** LB prepends a PROXY v1 header, but the downstream TLS listener does not have PROXY parsing enabled; requests close before the TLS handshake.

**Analysis:** A **wire protocol mismatch** at the listener, not evidence of broken DNS/TCP routing. Verify configs on both sender and receiver with owners; never toggle PROXY on production without blast-radius assessment.

### Scenario G — One Request, Three Upstream Attempts

**Facts:** Ingress access log shows one `req-9a`, listing upstream IPs `10.2.6.31`, `10.2.6.32`, `10.2.6.33`; backend has three log lines.

**Analysis:** One downstream request generated **multiple upstream attempts** via retries. Correlate attempt index, selected upstream, errors, and timestamps. Do not conclude logs were duplicated or three clients shared a source port.

### Scenario H — Public NAT Port Reused

**Facts:** Mapping `203.0.113.18:61008` belonged to client A at 10:00; a log with the same source port at 10:25 is attributed to A in a report.

**Analysis:** The NAT mapping may have expired and been reassigned to B. Check **session start/end, destination IP:port, protocol, NAT zone/device**. Port reuse makes attribution by source port alone unsafe.

### Scenario I — Hairpin NAT Reply Takes Asymmetric Path

**Facts:** Internal client `10.2.1.10` calls a public VIP; gateway DNATs to a same-subnet server, which replies directly to the client, breaking TCP.

**Analysis:** Consistent with an asymmetric/hairpin path missing reverse translation; verify with two-sided pcaps, NAT bindings, and routes. Do not claim every hairpin requires SNAT; fix only after topology is clear.

### Scenario J — DSR Shows No Reply at Load Balancer

**Facts:** LB capture sees inbound SYN forwarded to backend; backend replies straight to client, so LB sees no SYN-ACK.

**Analysis:** Likely **Direct Server Return working by design**. Check LB mode and backend/client captures. Do not label it LB packet loss merely because replies bypass the LB.

### Scenario K — Service ClusterIP DNATs to Pod targetPort

**Facts:** Java client connects to `10.96.20.30:8080`; backend Pod sees request arriving at `10.244.3.16:9090`.

**Analysis:** Differing Service port and targetPort is normal. Inspect Service/EndpointSlices and dataplane instead of assuming the app called the wrong port. If an L7 ingress sits in front, there is also a separate connection to correlate.

### Scenario L — externalTrafficPolicy Local Still Shows Proxy IP to App

**Facts:** Kubernetes Service uses `externalTrafficPolicy: Local`, yet the app sees the ingress Pod IP as source.

**Analysis:** Service source preservation applies only to the **hops it handles**; an L7 ingress originates an upstream connection from its own IP. Obtaining the original client IP requires trusted metadata and proper app parsing.

### Scenario M — Connection Pool Reuses Old Source Port Across Many Requests

**Facts:** Backend sees `10.2.4.21:42128` for multiple HTTP/2 streams carrying different request IDs.

**Analysis:** One pooled upstream TCP connection can carry many HTTP/2 streams. Do not conclude requests sharing a 5-tuple belong to one transaction. Use HTTP stream/request IDs to separate them.

### Scenario N — No Conntrack Entries on an eBPF Host

**Facts:** Kubernetes eBPF dataplane routes the Service; operator searches for iptables NAT rules/conntrack entries on a node and finds none.

**Analysis:** Measurement expectation is mismatched; the dataplane may select endpoints via eBPF socket/service maps or on another node. Identify the product/mode and exact node/namespace rather than declaring Kubernetes Services broken because iptables is empty.

### Scenario O — NAT64 Produces IPv4 Source Different From IPv6 Source

**Facts:** An IPv6-only client calls a synthesized AAAA record; IPv4 backend logs show source `203.0.113.18:61008` from a NAT64 pool.

**Analysis:** Requires NAT64 mapping/translated tuple with timestamp; do not search for the literal IPv6 client address in IPv4 backend logs. DNS64, translator policy, and IPv6/IPv4 routes govern the path.

### Scenario P — QUIC NAT Rebinding

**Facts:** An HTTP/3 session changes UDP source port due to NAT mapping re-allocation while the application stream continues.

**Analysis:** QUIC uses connection IDs/migration to survive path changes; a new UDP 5-tuple does not necessarily mean a new application session. Use QUIC endpoint telemetry/connection IDs rather than joining solely by source port.

### Scenario Q — TCP Succeeds But TLS SNI Is Wrong

**Facts:** NAT mapping and TCP handshake match; operator calls HTTPS directly by IP `10.2.6.33` and gets a certificate mismatch.

**Analysis:** TLS/virtual-host identity was altered by dropping the hostname URL. Keep SNI/Host identical to real requests, using `curl --resolve` against authorized endpoints to pin IP without disabling verification. Do not change NAT.

### Scenario R — Firewall ACCEPTs Pre-SNAT, REJECTs Post-SNAT

**Facts:** Source firewall logs ACCEPT for flow from `10.10.2.8`; destination SG only allows the old private source CIDR, whereas post-SNAT source is `203.0.113.18`.

**Analysis:** The two policies evaluate **two different tuples**. Resolve by identifying the actual source seen at each security boundary and intended access rules, without opening all inbound ports. Save translation and return-path evidence before changes.

## 20. Twenty Self-Assessment Exercises With Answers

### Exercise 1 — What Are the Components of a 5-Tuple?

**Prompt:** TCP from `192.0.2.44:54010` to `198.51.100.25:443`: write the full 5-tuple.

**Answer:** `(TCP, 192.0.2.44, 54010, 198.51.100.25, 443)`; in a report also include timestamp, direction, and interface/namespace.

### Exercise 2 — How Do SNAT and DNAT Differ?

**Prompt:** Source `10.10.2.8` becomes `203.0.113.18`; destination `198.51.100.25:443` becomes `10.2.4.21:8443`.

**Answer:** Changing source is SNAT, changing destination is DNAT; changing ports too is port translation. Both can occur in one NAT binding.

### Exercise 3 — Does NAT Always Change Ports?

**Prompt:** Must SNAT from private to public IP always change the source port?

**Answer:** No. A NAT allocator may preserve the original port or translate it due to collisions/policy; read the mapping or capture rather than predicting.

### Exercise 4 — TCP Connection After a Reverse Proxy?

**Prompt:** Ingress receives connection A and opens upstream B. Do B's TCP sequence numbers continue from A?

**Answer:** No. B is an independent TCP connection with its own source port/sequences/TLS state; link via proxy request/connection logs.

### Exercise 5 — Original Source Port Disappears

**Prompt:** Client `54010`, backend `42128`. Did a firewall definitely drop packets?

**Answer:** No. 42128 may be the port of a new connection opened by a proxy, or a NAT-translated port. Identify the hop/translation to explain it.

### Exercise 6 — Is $remote_addr Always the True TCP Peer?

**Prompt:** Nginx has realip enabled and `$remote_addr` logs the client public IP. Is the raw TCP peer definitely that IP?

**Answer:** No. Realip can rewrite the request client address; check trusted proxy config and `$realip_remote_addr`/socket info.

### Exercise 7 — Is the First XFF Entry Trustworthy?

**Prompt:** Backend uses the first `X-Forwarded-For` element as client IP while edge forwards external headers untouched.

**Answer:** Unsafe. Clients can forge the header; edge must sanitize and backend must trust only known proxies/hops.

### Exercise 8 — Does PROXY Protocol Change the Socket Peer?

**Prompt:** Backend receives PROXY v2 original source `192.0.2.44` while TCP peer is LB `10.2.0.5`. Did the TCP peer become `192.0.2.44`?

**Answer:** No. PROXY is formatted metadata and does not alter the TCP socket peer; both sender and receiver must be configured and trusted.

### Exercise 9 — Listener Without PROXY Support?

**Prompt:** LB prepends PROXY v1 before TLS, but the app listener expects a TLS ClientHello at byte 0. Which stage fails?

**Answer:** Protocol parsing/handshake at the listener; do not assume DNS or TCP routing failed.

### Exercise 10 — Multiple Requests on One HTTP/2 Connection

**Prompt:** Backend sees the same 5-tuple for 15 requests. Are they a single HTTP request?

**Answer:** No. HTTP/2 multiplexing/connection pooling carries multiple streams over one TCP connection; separate by request/stream ID.

### Exercise 11 — Retries Create Multiple Upstream Hosts

**Prompt:** Ingress has one request ID but three upstream attempts. Must the backend have only one log entry?

**Answer:** No. One downstream request can span multiple attempts, requiring attempt index, selected host, UTC, and idempotency analysis.

### Exercise 12 — NAT Public Port Reuse

**Prompt:** Two logs 25 minutes apart share the same public source IP:port. Can you assign them to the same client?

**Answer:** Insufficient. Need NAT session lifetime, destination/protocol, zone/device, and correlation metadata to rule out port reuse.

### Exercise 13 — Is Cloud ACCEPT Equivalent to HTTP 200?

**Prompt:** Source VPC flow log shows ACCEPT. Did the backend return 200?

**Answer:** No. ACCEPT is a verdict/flow disposition at the logging scope; it does not prove full TCP/TLS/HTTP success.

### Exercise 14 — Post-SNAT Pcap Filtering Pre-NAT Port

**Prompt:** WAN tcpdump filters source port 52144 when NAT translated it to 61008. Does seeing no packets prove WAN drop?

**Answer:** No. Wrong tuple in filter. Check the binding to use the post-NAT tuple, and inspect interface/capture drops.

### Exercise 15 — Hairpin NAT and Reply Path

**Prompt:** Internal client calls public VIP of same-subnet server; SYN reaches server, but reply bypasses gateway. What can happen?

**Answer:** Reply source/path mismatches expected state, breaking TCP; map reverse NAT/return route. Do not apply SNAT before evaluating topology.

### Exercise 16 — DSR Shows No Reply at LB

**Prompt:** LB runs in DSR mode and capture shows no response. Is the network definitely dropping packets?

**Answer:** No. The server may direct-return to the client by design; verify mode and backend/client captures.

### Exercise 17 — Service targetPort

**Prompt:** Client calls ClusterIP `10.96.20.30:8080`, app receives on `10.244.3.16:9090`. Is NAT misconfigured?

**Answer:** Not necessarily. This can be normal Service VIP/servicePort → PodIP/targetPort translation.

### Exercise 18 — NAT64 Source Family

**Prompt:** IPv6 client traverses NAT64; IPv4 backend log shows a different IPv4 source. Should you search backend logs for the IPv6 source?

**Answer:** No. Correlate the translator's IPv6→IPv4/port mapping with UTC and the right address family.

### Exercise 19 — CONNECT Proxy and DNS

**Prompt:** Client uses an explicit HTTP CONNECT proxy, and client pcap sees no SYN to the backend API IP. Did the request never leave?

**Answer:** No. Client's TCP peer is the forward proxy, which resolves the API and opens the upstream socket. Check proxy CONNECT/access logs and backend evidence.

### Exercise 20 — Lowest-Impact Verification

**Prompt:** Backend log only shows private proxy source IP; a colleague wants to switch the entire LB SNAT mode and disable the firewall to “see if client IP appears.” What should you do?

**Answer:** Read LB mode, proxy downstream/upstream logs, trusted XFF/PROXY config, and NAT mappings with timestamps first. Change only with owner/approval/canary/rollback after evaluating routing/security impact.

## 21. Capstone Exercise: Correlating Four Log Points Into One Request

Suppose a user calls an HTTPS API through an edge LB and ingress reverse proxy. The following observation points are provided from an incident; all addresses/IDs are **illustrative**:

~~~text
2026-12-08T03:10:12.100Z - Client capture:
  TCP 192.0.2.44:54010 -> 198.51.100.25:443  SYN

2026-12-08T03:10:12.104Z - LB front session:
  TCP client 192.0.2.44:54010 -> VIP 198.51.100.25:443

2026-12-08T03:10:12.105Z - LB translation mapping:
  Pre:  192.0.2.44:54010 -> 198.51.100.25:443
  Post: 10.2.0.5:41002   -> 10.2.4.21:8443

2026-12-08T03:10:12.110Z - Ingress HTTP access log:
  req=req-7f, TCP peer=10.2.0.5:41002
  trusted client from PROXY protocol=192.0.2.44
  local=10.2.4.21:8443, Host=api.example.test
  selected upstream=10.2.6.33:8080
  upstream local=10.2.4.21:42128

2026-12-08T03:10:12.116Z - Backend:
  TCP peer=10.2.4.21:42128
  local=10.2.6.33:8080, request_id=req-7f
  responded HTTP 200

2026-12-08T03:10:12.139Z - Ingress:
  downstream HTTP 200, request_id=req-7f

2026-12-08T03:10:12.151Z - Client:
  received HTTP 200, request_id=req-7f
~~~

### 21.1. Identify Three Separate Identifiers

- **TCP connection A:** client to LB/ingress, with pre/post NAT tuples and session lifetime.
- **TCP connection B:** ingress upstream to backend, using source port `42128`.
- **HTTP request R:** `req-7f` handled by the proxy on A and sent on B; in this example backend/ingress share the request ID, though real systems must verify proper propagation.

**Do not** treat source port `41002` as a port opened by the client at `192.0.2.44`, and do not treat `42128` as a NAT mapping of the client without LB/ingress evidence. Along the real path, `41002` is A's post-SNAT port; `42128` is B's source port.

### 21.2. Hop and Direction Verification Table

| Observation | Source IP:port | Dest IP:port | Connection/Session | Bridging Evidence |
| --- | --- | --- | --- | --- |
| Client→LB pre-NAT | 192.0.2.44:54010 | 198.51.100.25:443 | A | Client pcap/LB front |
| LB→ingress post-NAT | 10.2.0.5:41002 | 10.2.4.21:8443 | A / LB translation | Pre/post binding record |
| Ingress downstream socket | 10.2.0.5:41002 | 10.2.4.21:8443 | A terminates | Socket/access log |
| Ingress upstream socket | 10.2.4.21:42128 | 10.2.6.33:8080 | B created | Proxy request+upstream fields |
| Backend inbound socket | 10.2.4.21:42128 | 10.2.6.33:8080 | B | Backend/socket log |
| Backend HTTP response | B reply to ingress | - | R on B | req-7f/application log |
| Ingress HTTP response | A reply to client through LB mapping | - | R on A | req-7f/proxy/client log |

In this example, there is sufficient evidence that **this specific request R succeeded across the full path at the test time**. It does not yet prove all requests/ports/clients succeed or that no retransmissions occurred outside log scope.

### 21.3. What If LB Translation Records Are Missing?

Suppose only the client capture and matching-time ingress log exist. You may **suspect** `192.0.2.44` and `10.2.0.5` belong to the same request if trusted PROXY metadata is present, provided you:

1. Verify PROXY source comes exclusively from a **trusted LB sender**.
2. Read LB listener/target config for that exact time.
3. Correlate request ID/session timeline or frontend logs.
4. Rule out concurrent requests/port reuse/clock skew.

If LB mapping is inaccessible, state **“no direct pre/post NAT session evidence”** rather than inventing port mapping pairs.

### 21.4. What If Ingress Logs HTTP 503 While Backend Returns 200?

Request `req-7f` might have been retried to another endpoint, the 200 response belonged to an abandoned attempt, request IDs collided, or the proxy returned a local 503 due to differing timing/routes. You need the **attempt list, response flags/details, upstream host/time/bytes**, and backend logs from the exact endpoint. Never blame NAT solely because HTTP statuses disagree.

### 21.5. What If Flow Logs Show ACCEPT Yet Client Times Out?

Flow logs do not confirm the backend received SYN or sent HTTP responses. The discriminating next step is collecting **backend-side SYN/SYN-ACK** or LB/ingress transport logs for the matching tuple/time. Do not modify firewalls/target selection based on a single ACCEPT line.

### 21.6. Separating Observed/Configured/Hypothesis in Practice

| ID | Type | Content | Scope |
| --- | --- | --- | --- |
| O1 | Observed | Client capture saw SYN at 03:10:12.100Z | Source interface/flow |
| O2 | Observed | LB log mapped pre→post A | Specific device/zone/time |
| O3 | Observed | Ingress socket and selected upstream B | Proxy instance |
| O4 | Observed | Backend log request_id=req-7f, HTTP 200 | Backend application |
| C1 | Configured | LB listener VIP443 → ingress8443 | LB config snapshot |
| C2 | Configured | Ingress trusted PROXY sender range | Proxy trust config |
| H1 | Hypothesis | Another incident timed out due to NAT state expiry | Unmeasured at other time |
| H2 | Hypothesis | Another incident returned 503 due to upstream retry | Missing attempt logs |

Open exercise: removing O2 weakens confidence in linking the client socket to the ingress socket. Removing O4 leaves backend processing unproven even if the proxy reports 200. Document **what is missing** instead of bridging gaps by intuition.

## 22. Multi-Layer Address/Port Investigation Report Template

~~~text
Incident ID / owner / recorder:
UTC time and clock offset if known:
Verbatim symptom (DNS/TCP/TLS/HTTP/gRPC):
Hostname URL/Host/:authority, SNI, method, request ID:
Actual source device, network namespace, source IP:port:
Destination DNS A/AAAA, VIP IP:port, actual selected endpoint:
Layer 0 client socket/PCAP tuple and timestamp:
Layer 1 firewall/LB original packet tuple and direction:
Layer 1 NAT binding ID/device/zone/session created/expired:
Layer 1 post-NAT translated tuple (source and/or destination if changed):
Layer 2 proxy downstream remote/local socket:
Layer 2 raw TCP peer and trusted client metadata recorded separately:
X-Forwarded-For/Forwarded/PROXY protocol value and sender trust:
TLS termination/origination points, SNI, and cert identity:
Layer 2 proxy upstream cluster/host/local source port:
Layer 2 HTTP request/trace ID, stream ID, retry attempts:
Layer 3 mesh sidecar/waypoint downstream/upstream if present:
Layer 4 Kubernetes Service VIP:servicePort / PodIP:targetPort:
Layer 5 backend socket peer/local, process listener:
Backend request log/tracing, HTTP/gRPC status/timing:
Connection A, connection B, NAT binding, request R relationships:
Reverse path SYN-ACK/RST/FIN/reverse NAT and proxy response:
Cloud flow log scope/sampling/aggregation/action/time window:
Capture point/interface/filter/snaplen/dropped stats:
NAT port reuse/overlapping private subnet/IP family caveats:
LB mode L4/DNAT/SNAT/L7/DSR, source-preservation:
OS routing/VRF/host firewall/NetworkPolicy at each hop:
Observed O1/O2/O3, source and timestamp for each:
Configured C1/C2 and time config snapshot taken:
Hypotheses H1/H2 and their falsifying observations:
What remains unknown; confidence for each hop:
Next lowest-impact evidence-gathering step:
If change proposed: owner, approval, canary, baseline, rollback:
PII/secret redaction, retention, and access classification:
~~~

### 22.1. Properly Scoped Conclusion Example

> During 03:10:12.100–03:10:12.151 UTC, client `192.0.2.44:54010` connected to public VIP `198.51.100.25:443`. LB session logs recorded post-DNAT/SNAT mapping to `10.2.0.5:41002 → 10.2.4.21:8443`. The ingress proxy recorded the matching downstream peer and a separate upstream connection `10.2.4.21:42128 → 10.2.6.33:8080`. The backend logged request `req-7f` and returned HTTP 200; ingress and client also recorded HTTP 200. This proves **this specific request** succeeded; address `10.2.4.21` at the backend is the **proxy upstream peer**, not the original client. There is no evidence yet regarding an intermittent fault outside the measured window.

### 22.2. Separating Trusted Metadata From Self-Declared Data

If `X-Forwarded-For` lacks a verified trusted proxy chain, record it as **untrusted claimed client IP**. Never report it as “source packet IP” or use it for user attribution. When PROXY metadata comes from a trusted LB, store both sender identity and socket peer without deleting raw data.

## 23. Operational Safety and Pre-Conclusion Checklist

### 23.1. Actions Never to Use as First-Line Tests

- Resetting/clearing conntrack sessions, flushing firewall/NAT rules, changing source NAT mode.
- Switching L4 LB to L7 or enabling PROXY protocol on a production listener when the backend is incompatible.
- Allowing all public IPs into the backend just to see if client IPs appear.
- Setting trusted proxy ranges to `0.0.0.0/0` or trusting all XFF headers from the Internet.
- Enabling unbounded verbose HTTP header logging and full PCAP on production.
- Restarting ingress/sidecars or disabling TLS verification just to “rule out the network.”
- Using a tool that alters source IP/proxy path and treating the test as equivalent to the real app.

These actions **change network state and can affect customers and security**. Perform them only after owner approval, blast-radius review, canary, monitoring, and rollback planning.

### 23.2. Per-Hop Verification Checklist

- [ ] Recorded actual client source/destination 5-tuple and UTC.
- [ ] Identified whether flow uses TCP or UDP/QUIC, IPv4 or IPv6.
- [ ] Identified source OS/netns/VRF and proxy settings.
- [ ] Mapped NAT, LB, ingress, service mesh, Service VIP, and backend clearly.
- [ ] Recorded pre/post NAT source IP:port and destination IP:port, not IP alone.
- [ ] Distinguished SNAT, DNAT, port translation, and proxy connection termination.
- [ ] Did not guess NAT-allocated port from original port.
- [ ] Checked NAT session start/expiry and port-reuse risk.
- [ ] Identified NAT zone/device when private CIDRs overlap.
- [ ] Recorded LB mode and selected target without assuming source preservation.
- [ ] Separated real TCP peer from trusted original client metadata.
- [ ] Checked XFF/Forwarded chain and trusted proxy boundaries.
- [ ] Did not take the first XFF entry as client identity by default.
- [ ] Verified PROXY protocol sender/receiver configuration together.
- [ ] Recognized Host, SNI, `:authority`, and IP:port operate at different layers.
- [ ] Collected both downstream and upstream socket addresses of proxies if applicable.
- [ ] Did not link TCP sequence numbers across an L7 reverse proxy.
- [ ] Recorded request/trace IDs and potential spoofing/sampling/rewrites.
- [ ] Accounted for one request spawning multiple upstream retries/attempts.
- [ ] Accounted for multiple HTTP/2 streams sharing a pooled TCP connection.
- [ ] Recognized Kubernetes Service VIP and endpoint PodIP/targetPort differ.
- [ ] Did not apply iptables-only assumptions to eBPF dataplanes.
- [ ] Checked Source IP preservation across the full LB/ingress/mesh chain.
- [ ] Mapped the reply path with reverse NAT/state.
- [ ] Considered hairpin NAT/DSR/asymmetric routing where topology applies.
- [ ] Did not search for literal IPv6 source in IPv4 backend logs across NAT64.
- [ ] Did not look for TCP SYN in QUIC UDP/443 traffic.
- [ ] Recognized flow log ACCEPT at an interface does not prove HTTP success.
- [ ] Checked capture filters pre/post translation against the exact tuple.
- [ ] Checked capture drops/offloads/tunnels/clock skew.
- [ ] Avoided dumping entire conntrack/rulesets or PCAPs containing sensitive data.
- [ ] Backed every concluded hop with evidence; no guessed values filled in.
- [ ] Distinguished Observed, Configured, and Hypothesis.
- [ ] Any proposed change includes owner, approval, baseline, canary, and rollback.

## 24. Summary and Rules to Remember

### 24.1. Five Questions to Prevent False Conclusions

1. **Where was this IP:port observed?** Source host, LB frontend, LB backend, proxy downstream, proxy upstream, or app backend?
2. **Is there translation or connection termination at that hop?** SNAT/DNAT keeps one TCP connection, unlike an L7 proxy opening a new TCP connection.
3. **What session mapping or request/attempt evidence do I have?** Never link hops solely by source IP, port, or second-level timestamps.
4. **Where did Original Client IP come from and who could forge it?** Raw socket, trusted PROXY protocol, or HTTP headers across a proxy chain?
5. **Are the reply path and application layer proven?** TCP SYN/ACK, TLS handshake, HTTP/gRPC status, and proxy-generated errors are separate questions.

### 24.2. Lesson Takeaway

**Lesson takeaway:** to **identify addresses and ports before and after each proxy or NAT layer**, record the 5-tuple, direction, UTC, and observation point at **every boundary**. NAT can translate source/destination IPs/ports within the same connection and uses state to reverse replies; reverse proxies generally terminate TCP/TLS and open **new connections** with independent source ports/sequences. Original client info in `X-Forwarded-For`, `Forwarded`, or PROXY protocol is trustworthy only when **trusted senders and parsing rules** are verified. Combining NAT session mappings, LB/proxy downstream–upstream logs, request IDs, Service/EndpointSlices, flow logs, and two-sided packet captures accurately bridges hops, distinguishes routing/firewall/TCP/TLS/HTTP faults, and **avoids changing network configurations by guesswork**.
