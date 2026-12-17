# Comparing TCP Fallback With Path Issues and Protocol Errors

## 1. Why Is TCP Fallback a Useful Diagnostic Probe?

A web app opens `https://app.example.test` normally over HTTP/2 on TCP/443, yet hits timeouts or noticeable delays when trying HTTP/3 over QUIC/UDP/443. Browsers can automatically fall back to HTTP/2 so users still load the page, noticing only a slow initial visit. Conversely, HTTP/3 can work while HTTP/2 fails due to a proxy or TCP-specific path configuration.

**Never immediately conclude “UDP is blocked” merely because TCP succeeded.** The two tests differ in transport, TLS/ALPN, HTTP version, caching, proxies, load balancers, CDN IPs, network policies, and retry logic. They generate hypotheses to test rather than directly naming the root cause.

In the **NETWORK_TROUBLESHOOTING** module, the goal is practicing a method that identifies symptoms and scope, gathers DNS/IP/routing/TCP/TLS/HTTP measurements, correlates packet captures and logs, and only then changes configurations. This lesson belongs to the **UDP and QUIC** chapter and focuses on the question:

> When QUIC/UDP traffic fails while the TCP path works (or vice versa), how do you prove whether it is a **network path/policy fault** or an **implementation, negotiation, and protocol-handling fault**?

### After This Lesson, You Will Be Able To

1. Understand that an application “falling back to TCP” usually means **opening a different HTTP connection**, not turning a QUIC connection into TCP.
2. Measure HTTP/3/QUIC over UDP/443, HTTP/2/TLS over TCP/443, and HTTP/1.1/TLS over TCP/443 separately under equivalent conditions.
3. Distinguish UDP filtering, NAT/firewall timeouts, packet loss, and PMTU/fragmentation from QUIC version/ALPN/TLS, HTTP/3, proxies, and backends.
4. Explain the limitations of `ping`, `traceroute`, `Test-NetConnection`, `curl`, and Wireshark/tcpdump when investigating QUIC.
5. Build a control matrix across DNS, IP, IPv4/IPv6, source network, timestamps, and termination points.
6. Write evidence-backed reports: **what was observed, what remains unproven, and which discriminating test is needed**.

> **Illustrative addresses:** `app.example.test` and the ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` are for presentation only. Do not expect example IPs to respond. Replace them with authorized names, VIPs, IPs, and test endpoints. Never alter firewalls, disable HTTP/3, or increase probe traffic in production without approval.

## 2. Distinguishing Three Common HTTP Paths

| Protocol Choice | Transport | Typical HTTPS Security | Signals to Confirm |
| --- | --- | --- | --- |
| **HTTP/3** (`h3`) | **QUIC over UDP**, usually port 443 | TLS 1.3 integrated in QUIC; QUIC handshake and packet protection | HTTP version actually negotiated is HTTP/3; QUIC/UDP packets reach exact endpoint |
| **HTTP/2** (`h2`) | **TCP**, usually port 443 for HTTPS | TLS, HTTP/2 negotiated via ALPN `h2` | Protocol reports HTTP/2; TCP handshake occurs; TLS/ALPN selects `h2` |
| **HTTP/1.1** (`http/1.1`) | **TCP**, usually port 443 for HTTPS | TLS for HTTPS; optional ALPN `http/1.1` | HTTP/1.1 actually used, with matching request and response |

QUIC is a **transport protocol** providing connection management, loss recovery, congestion control, and stream multiplexing over UDP. **HTTP/3** uses QUIC to exchange HTTP messages. By contrast, HTTP/2 over HTTPS normally runs over TLS/TCP. Thus HTTP/3 and HTTP/2 differ in far more than “version number”; client, middlebox, and server processing paths may differ.

### 2.1. What Does “Fallback to TCP” Mean?

When HTTP/3 cannot be used, a client can **initiate a fresh TCP connection** and speak HTTP/2 or HTTP/1.1 depending on policy and negotiation. QUIC never converts an encrypted QUIC stream into a live TCP stream. Applications must handle protocol selection, request retries, idempotency, and session boundaries.

~~~mermaid
flowchart TD
    A["Client needs HTTPS access"] --> B{"HTTP/3 advertised/supported?"}
    B -->|Yes| C["Try QUIC/UDP 443 and TLS/ALPN h3"]
    B -->|No| D["Use TLS/TCP 443 and ALPN h2 or http/1.1"]
    C --> E{"HTTP/3 connection and request succeed?"}
    E -->|Yes| F["Continue HTTP/3"]
    E -->|No| G{"Client allows fallback?"}
    G -->|Yes| D
    G -->|No| H["Return error or retry per policy"]
    D --> I{"TCP/TLS/HTTP succeeds?"}
    I -->|Yes| J["App works over TCP; QUIC failure cause unproven"]
    I -->|No| K["Continue checking TCP/TLS/HTTP, proxy, and backend"]
~~~

This flowchart is **one possible application flow**; not every client tries QUIC first or falls back. Some browsers race options, cache support status, or temporarily avoid HTTP/3 after failures; other libraries support TCP only. State-changing operations **must not be retried blindly**, as that can create duplicate transactions.

### 2.2. One URL Does Not Guarantee the Same Backend Across Protocols

HTTP/3 may terminate at edge/CDN A while HTTP/2 hits edge B or a separate proxy. Two paths can share **the same hostname yet hit different IPs, POPs, TLS configs, or upstreams**. For meaningful comparisons, record:

- Hostname and IP actually selected by the client;
- IPv4/IPv6, DNS resolver, A/AAAA/HTTPS records, and CDN policy;
- Source IP/VPN and timestamp;
- VIP, edge/CDN, reverse proxy, and backend ID (if available);
- HTTP version **actually negotiated**, not just the requested client flag;
- Same HTTP method, path, headers, authentication, and cache conditions where permitted.

## 3. A Layered Failure Model: Don't Blame the Protocol Too Early

~~~mermaid
flowchart LR
    C["Client"] --> D["DNS/address/route"]
    D --> N["LAN/VPN/NAT/firewall"]
    N --> L["LB/CDN/QUIC or TCP listener"]
    L --> T["TLS/QUIC handshake and ALPN"]
    T --> H["HTTP/3 or HTTP/2 handler"]
    H --> A["Application, cache, database"]
~~~

| Potential Failure Zone | During QUIC/UDP Probe | During TCP Probe | Discriminating Evidence |
| --- | --- | --- | --- |
| **Routing, IPv4/IPv6** | QUIC may try a different IP/family | TCP may take another IP/family | Pin exact IP/family/source, inspect routes |
| **UDP/443 filtered** | UDP packets don't reach edge or replies are filtered | TCP/443 still succeeds | Client/edge flow logs/captures, per-protocol firewall counters |
| **NAT/UDP idle timeout** | App may hold CID yet NAT binding expired | TCP mapping uses a different idle policy | Compare idle age, 5-tuple, NAT entries, and post-idle first request |
| **PMTU/fragmentation/ICMP** | QUIC Initial and large datagrams affected | TCP MSS/segmentation differs | Compare packet sizes, PTB/ICMP, counters, controlled probes |
| **QUIC version/transport params** | Version negotiation, Retry, transport error | QUIC not used | QUIC/TLS/edge logs showing handshake and error codes |
| **TLS/ALPN** | TLS 1.3 in QUIC with ALPN `h3` | TLS/TCP with ALPN `h2` or `http/1.1` | Client/server logs, TLS/QUIC handshake metadata |
| **HTTP/3/QPACK/streams** | H3 request fails after QUIC handshake succeeds | H2/H1 handler succeeds | H3 logs, stream resets, HTTP status/traces |
| **Proxy/CDN/backend** | May hit different upstream | May hit different upstream | Edge/backend request IDs and upstream health |

**Reasoning key:** TCP success only rules out some “total IP/routing outage to target” hypotheses; **it does not rule out UDP-specific loss, QUIC handshake bugs, or alternate paths**. Likewise, QUIC success does not prove all TLS/TCP or HTTP/2 works.

## 4. Does the Service Offer HTTP/3, or Is the Client Simply Using HTTP/2?

Before calling something “fallback,” prove **HTTP/3 was advertised, attempted, and selected or rejected**.

### 4.1. Advertising via Alt-Svc

An HTTP/2 or HTTP/1.1 server may return headers such as:

~~~http
HTTP/2 200
alt-svc: h3=":443"; ma=86400
~~~

`Alt-Svc` tells the client the endpoint has an alternative service supporting HTTP/3. `ma` is cache lifetime in seconds. However:

- **Seeing `Alt-Svc` does not prove** UDP/443 is working.
- **Not seeing `Alt-Svc` in one response** does not prove the client is unaware of HTTP/3; it may hold cached `Alt-Svc`, DNS HTTPS/SVCB records, or another discovery source.
- Clients may ignore `Alt-Svc` due to policy, cache, HTTP/3 support, or prior errors.
- A backend might emit the header through a CDN even where an edge hasn't uniformly enabled it.

Using the real hostname and access policy, inspect headers when authorized:

~~~bash
# Read response headers; skip HEAD if the endpoint does not support HEAD
curl -I --http2 https://app.example.test/
~~~

If the endpoint rejects `HEAD`, run `GET` and print bounded headers. Never mistake an HTTP method difference for an HTTP/3 error.

### 4.2. HTTPS/SVCB DNS Records and Resolvers

`HTTPS` DNS records can advertise endpoints/protocols and parameters like `alpn`, `port`, `ipv4hint`, and `ipv6hint` depending on configuration. Supporting DNS tools can query:

~~~bash
dig app.example.test. A
dig app.example.test. AAAA
dig app.example.test. HTTPS
~~~

Older `dig` versions may not format `HTTPS` records cleanly; verify tool support. DNS HTTPS/SVCB **never replaces** checking the protocol the app ultimately picks. IP hints play a different role from standard A/AAAA records, and endpoint selection depends on client/policy.

### 4.3. Browser Fallback Can Happen Silently

When users say “the site still opens fine,” you don't yet know whether the browser used HTTP/3 or HTTP/2. Check the **Protocol** column in Network/DevTools (if available) or browser network logs per organizational policy. Record the HTTP version of **the specific failing request**, not just another static asset request.

Because browsers use caches, connection pooling, service workers, and multiple origins, a single page can issue requests across **multiple protocol versions** simultaneously. One request's Protocol column does not represent every connection.

## 5. Building an HTTP/3 vs. HTTP/2 Comparison Matrix With curl

### 5.1. Check Tool Capabilities First

`curl` and `libcurl` must be compiled with HTTP/3 support (depending on build/version and QUIC library). First run:

~~~bash
curl --version
~~~

Look for `HTTP3` in the features list if present. If `--http3-only` is unsupported, that is a **tool limitation**, not proof of a server or UDP fault. Never install or upgrade software on production hosts just to run a measurement.

### 5.2. Test HTTP/3, HTTP/2, and HTTP/1.1 Separately

The example commands target a non-mutating GET endpoint:

~~~bash
# Force HTTP/3/QUIC only if curl build supports it
curl --http3-only --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'want=h3 got=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health

# Request HTTP/2 over TLS/TCP; MUST read got to verify negotiation succeeded
curl --http2 --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'want=h2 got=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health

# Force HTTP/1.1 over TCP/TLS
curl --http1.1 --noproxy '*' --connect-timeout 5 --max-time 15 \
  -sS -o /dev/null \
  -w 'want=h1 got=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health
~~~

**Explanation:**

- `--http3-only` is a **strict QUIC/HTTP/3** check when supported. It does not auto-fall back to TCP; if the handshake fails to finish, the command errors.
- `--http3` (without `only`) may attempt QUIC alongside or falling back to HTTP/TCP depending on curl/build; **never rely on a `--http3` zero exit code alone to claim QUIC worked**. Always read `%{http_version}` and traces.
- `--http2` requests HTTP/2 yet may still negotiate HTTP/1.1 if `h2` is not selected. `--http1.1` requests HTTP/1.1.
- `--noproxy '*'` **deliberately** bypasses HTTP proxies to test the direct path. If user apps **must traverse a proxy**, run an additional through-proxy test per design and state clearly which path was tested.
- `remote_ip` is the IP curl reports for its connection. Through a proxy, that may be the proxy's IP rather than the origin's.
- `http_code` `000` indicates no HTTP response was received, though **it does not specify why**: check exit code, stderr, verbose output, and captures.

In Windows PowerShell, use `curl.exe` if the installed binary supports HTTP/3. Use `-o NUL` instead of `-o /dev/null` on Windows. Avoid PowerShell's legacy `curl` alias if it points to another cmdlet.

### 5.3. Same IP and Same Address Family Reduce Confounding Variables

Suppose a hostname has two edge addresses. If the HTTP/3 run hits `203.0.113.11` and HTTP/2 hits `203.0.113.22`, you changed **both transport and server/POP**. When authorized and knowing the IP serves the target, pin it via `--resolve`:

~~~bash
# Illustrative IP; preserves hostname for Host/SNI and certificates
curl --http3-only --noproxy '*' \
  --resolve app.example.test:443:203.0.113.11 \
  -sS -o /dev/null \
  -w 'proto=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health

curl --http2 --noproxy '*' \
  --resolve app.example.test:443:203.0.113.11 \
  -sS -o /dev/null \
  -w 'proto=%{http_version} remote=%{remote_ip} code=%{http_code} total=%{time_total}s\n' \
  https://app.example.test/health
~~~

`--resolve` maps `hostname:port` to the chosen IP within `curl`'s test; it **bypasses normal DNS resolution for that probe**. With CDN/anycast/edge policies, the same IP still isn't guaranteed to hit the same physical machine from every network. Document this condition and never target unauthorized IPs.

To compare IPv4 vs. IPv6, run **a paired test within each IP family** rather than comparing IPv6 HTTP/3 against IPv4 HTTP/2 and calling it a UDP failure. `-4` and `-6` in curl enforce the address family, though you still must verify `remote_ip` and actual endpoints.

### 5.4. Throughput/Latency Checks Can Be Skewed by Caching

A tiny GET `/health` checks only handshake and small replies, **insufficient** to uncover large-datagram drops or congestion under load. Conversely, fetching a large file over HTTP/3 might hit a different cache/CDN tier than HTTP/2 and not measure the same backend.

Pick at least two **authorized, load-bounded** checks: a small request testing handshake/HTTP, and a suitably sized response testing path transfer if needed. Record cache status, content length, method, auth, backend, and timestamps. Never send bursts of heavy requests to “find the breaking point” on production.

## 6. What Does Successful TCP Fallback Prove and Leave Unproven?

Assume two controlled probes shared hostname/IP/source and timeframe:

~~~text
HTTP/3 only, UDP/443: no HTTP response in 5 seconds
HTTP/2, TCP/443:    HTTP 200 in 120 ms
~~~

These results support stating **the HTTP/2/TCP path served the tested request**, while **the HTTP/3/QUIC path failed to complete** under those conditions. They **do not** yet determine:

- Where a firewall might block UDP;
- Which QUIC versions the client supports;
- Whether QUIC Retry/Initial/Handshake hit errors;
- Whether the server enabled HTTP/3 on that edge;
- Whether `h3` TLS/ALPN or certificates are misconfigured;
- Whether NAT rebinding, PMTU, or packet loss affects QUIC only;
- Whether the H3 handler crashed or returned errors post-handshake.

A handoff-ready phrasing:

> “From client VLAN 20, 10:15–10:20 (UTC+7), same IP 203.0.113.11:443: 10 `curl --http3-only` runs failed to complete HTTP/3, while 10 `curl --http2` runs negotiated HTTP/2 and returned HTTP 200. Whether the fault lies on the UDP/443 path or at the QUIC listener is undetermined; next step is correlating UDP flows at the edge, handshake metadata, and QUIC logs.”

**Never write:** “Proved UDP is blocked; open UDP/443 immediately.” That outruns the evidence.

## 7. Common Fault Categories When QUIC/UDP Fails

### 7.1. UDP/443 Policy in Firewalls, ACLs, NAT, or VPNs

A network may permit TCP/443 while blocking UDP/443; this can be **intentional security policy**, not a defect. Examples:

- ACLs historically opened TCP/443 only;
- Firewalls enforce per-protocol or per-profile rules;
- Mandatory proxies support HTTP CONNECT over TCP only;
- NAT tracks state differently for UDP vs. TCP;
- Cloud security groups or host firewalls omit UDP rules;
- Security appliances actively throttle/drop QUIC by policy.

**Look for:** client sends QUIC Initial/UDP to IP:443 with no reply; edge ingress sees no packets (pointing mid-path), or firewall counters/flow logs show drops matching `protocol=UDP, dst_port=443`. If the edge **received** Initial, you can no longer say “UDP is blocked along the entire path to the edge.”

Do not run `Test-NetConnection -Port 443` and conclude UDP/443 is healthy: that tests **TCP**. Nor should you cite “silent UDP port scan” as definitive, since UDP services ignore invalid datagrams and QUIC requires a valid handshake packet to respond.

### 7.2. Time-Bounded UDP Idle Expiry

UDP lacks transport-layer setup/teardown like TCP. NAT/firewalls commonly track entries by 5-tuple and an **idle timer**. QUIC manages connections independently via **Connection IDs**, yet NAT boxes still age out UDP mappings on their own timers.

Misleading scenario:

1. HTTP/3 works right after opening the page;
2. After an idle pause, the next request on the old connection lags or times out;
3. QUIC may need address/path recovery or the client must reconnect;
4. HTTP/2/TCP or a fresh QUIC session works normally.

Cross-check **idle duration**, negotiated `QUIC idle_timeout`, keepalives (if any), NAT state, and packet timestamps. Connection IDs enable connection migration/rebinding, yet **do not guarantee** every NAT, network path, or server implementation handles path switches smoothly.

### 7.3. PMTU, Large Datagrams, and Black Holes

QUIC requires a **minimum QUIC datagram size**, and in QUIC v1 client Initial datagrams are padded to at least **1200 bytes of UDP payload** (under applicable handshake rules). Paths with small effective MTU, tunnel/VPN overhead, or blocked ICMP Packet Too Big can drop large datagrams while tiny probes pass.

TCP handles MSS, segmentation, and PMTUD differently; thus TCP/443 working **does not prove** the UDP path carries QUIC datagrams of required sizes.

Inspect:

- UDP datagram and IP packet sizes at client/edge;
- Fragmentation, drop counters, and MTU on interfaces and VPN/tunnels;
- ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big, if emitted/received;
- QUIC handshake retries/loss, small vs. large request success rates, and network path.

**Do not declare “MTU is definitely broken” solely because HTTP/3 hangs while HTTP/2 runs.** QUIC can perform PMTU discovery and avoid fragmentation, yet outcomes depend on implementation and environment; require size/packet evidence. Never block all ICMP: specific ICMP types are vital for Path MTU Discovery.

### 7.4. Different Loss, Shaping, and QoS for UDP vs. TCP

A device may apply protocol/port-specific policers/QoS, or UDP paths may experience different congestion than TCP. **UDP provides no delivery guarantee at the UDP layer**; however, QUIC **has its own loss recovery and congestion control**. Therefore never state simplistically “QUIC over UDP fails on any loss because UDP doesn't retransmit.”

Captures may show missing QUIC packet/range patterns or retransmitted **frames/data** in fresh QUIC packets, yet encrypted packet numbers and payloads complicate reading compared to TCP sequence/retransmissions. Prioritize endpoint QUIC telemetry: loss detection, PTO, congestion window, RTT, packets sent/received/dropped, ECN (if used), and connection close reasons.

### 7.5. QUIC Version Negotiation, Transport Parameters, and Retry

Failures unique to HTTP/3:

- Server/client fail to agree on a **QUIC version**;
- QUIC listener is down or unconfigured on the VIP;
- QUIC Retry/connection validation fails or is corrupted by a middlebox;
- Client and server disagree on QUIC transport parameters;
- Server hits resource limits or rejects connections during handshake;
- Certificate, TLS 1.3 handshake, or ALPN `h3` error on the QUIC path.

Base analysis on **QUIC connection/transport error codes, client/server logs, and handshake metadata**. A QUIC Version Negotiation or Retry packet **is not itself an error**; it can be a normal step in setup. Only declare failure when setup fails to complete, with matching error codes/logs or timeouts.

### 7.6. QUIC Anti-Amplification and Stalled Responses

Before validating a client's address, a QUIC server **limits how much data it sends** relative to bytes received from the unvalidated address, mitigating traffic amplification risk. If Initial packets drop, certificates/handshakes are large, or PMTU causes asymmetric loss, the handshake can stall or fail.

Do not blame every handshake timeout on anti-amplification. Inspect client/server transport logs, early bytes sent/received, packet loss, Retry, and the return path. Never flood production handshakes to “confirm.”

### 7.7. HTTP/3 Errors After QUIC Already Connected

A completed QUIC handshake **does not guarantee HTTP/3 requests succeed**. Post-handshake failures include:

- HTTP/3 stream errors or connection errors;
- QPACK/header-processing errors;
- Stream/flow-control limits, request cancellations, and retries;
- App or upstream HTTP 4xx/5xx statuses;
- Proxy translation faults from external `h3` to internal `h2`/`h1`.

If edge logs show a completed QUIC handshake and received HTTP/3 request returning 502 or a stream reset, prioritize **HTTP/3 handlers, upstreams, policies, and the app**. Opening UDP firewalls at this stage rarely has any evidentiary basis.

## 8. Captures and Logs: Finding How Far QUIC Packets Travel

### 8.1. Capturing UDP/443 and TCP/443 in the Same Window

On an authorized Linux host after verifying the real interface:

~~~bash
# Capture only relevant traffic bounded to 300 packets
sudo tcpdump -ni eth0 -tttt -s 256 -c 300 \
  'host 203.0.113.11 and (udp port 443 or tcp port 443)'

# Focus on QUIC/UDP during a separate probe
sudo tcpdump -ni eth0 -tttt -s 256 -c 150 \
  'host 203.0.113.11 and udp port 443'
~~~

These commands are illustrative. Choose appropriate sources/destinations, interfaces (including VPN/tunnel/container), and filters. Packet captures can carry sensitive operational details; bound duration, packet count, and storage per policy. Too small a snap length can **truncate QUIC-decoding metadata**; raise snap length in labs or under authorization when truly needed.

**Note:** UDP/443 **does not automatically mean every packet is QUIC**. Decode metadata and correlate with endpoints/apps. With TLS/QUIC encryption, raw captures cannot inspect full HTTP payloads; key logs in authorized test labs or endpoint logs may be required. Never record user TLS keys, cookies, or production secrets merely to inspect one flow.

### 8.2. Three Highest-Value Capture Points

~~~text
Client --> Firewall/VPN/NAT --> Edge/LB UDP:443 --> QUIC/H3 server
     [A]                 [B]                  [C]
~~~

For the same test run, ask:

1. **A – client side:** Did it actually send UDP/443/QUIC Initial to the right IP? Did any reply return?
2. **B – network boundary:** Was the flow denied/dropped by protocol/port, direction, NAT mapping, or policy?
3. **C – edge ingress:** Did it receive Initial? Did it emit UDP/443 replies and log the handshake?

Inference table:

| Simultaneous Observations | Appropriate Investigation Path | Unproven |
| --- | --- | --- |
| Client sends no UDP/443 at all | Client not trying h3, policy/Alt-Svc/DNS/feature/proxy | Cannot say network blocked UDP |
| Client sends Initial, edge sees nothing; flow log shows UDP deny | Pre-edge ACL/firewall/NAT/path | Does not point to a QUIC server bug |
| Edge sees Initial and sends reply, client sees nothing | Return path, NAT, UDP ACL, MTU, asymmetric routing | Does not prove TLS/ALPN right or wrong |
| Both ends exchange UDP, QUIC handshake fails with error | QUIC/TLS/ALPN/transport params, or mid-handshake loss | Cannot assume h3 handler processed request |
| Handshake succeeds, edge logs h3 request, returns 5xx | H3 handler/proxy/backend/dependencies | Fault may no longer be in UDP transport |
| TCP/443 succeeds, QUIC/UDP never tried by client | Missing UDP/QUIC evidence | Do not call this “fallback after UDP failure” |

Clocks across devices must be **normalized for timezone and clock skew**. NATed packets shift source ports/addresses; correlate via flow mappings or QUIC Connection IDs (when appropriate). Connection IDs can rotate over a QUIC lifecycle; never treat one ID as a permanent service-wide identifier.

### 8.3. Useful QUIC Data From Wireshark/qlog

When authorized and equipped:

- **Initial/Handshake/1-RTT**, QUIC version, and Connection IDs;
- QUIC Retry, Version Negotiation, and connection close;
- Packet loss and PTO from endpoint logs/qlog;
- TLS handshake/ALPN `h3` and validation outcomes when logged;
- HTTP/3 requests/responses, stream resets, and statuses in edge logs;
- Client ↔ LB and LB ↔ origin legs when termination is split.

QUIC encrypts far more metadata than TCP; **not seeing H3 content in a capture does not mean no request occurred**. Without key logs, combine timing, packet sizes, 5-tuples, Connection IDs, and **server/application logs** to infer behavior. `qlog` (when supported by the implementation) exposes detailed transport events, though not every QUIC stack enables qlog.

## 9. ICMP Ping, Traceroute, and Test-NetConnection Do Not Replace QUIC Tests

### 9.1. What Does Ping Say?

`ping` tests round-trip ICMP Echo. Firewalls may rate-limit or prioritize ICMP differently from UDP and TCP; ping succeeding **does not prove UDP/443 passes**, and ping failing **does not prove h3 fails**.

Moreover, intermediate routers can rate-limit ICMP Time Exceeded, producing asterisks mid-path in `traceroute` even while traffic forwards cleanly.

### 9.2. TCP/443 Success Is a Control, Not a UDP Probe

On Windows:

~~~powershell
# This is a TCP probe, NOT a UDP/443 probe
Test-NetConnection -ComputerName app.example.test -Port 443

# View active TCP endpoints on the host
Get-NetTCPConnection -State Established |
    Where-Object { $_.RemotePort -eq 443 } |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

This verifies **specific TCP connections**. Never cite `Test-NetConnection -Port 443` as proof QUIC/UDP is healthy or broken. On Windows, `Get-NetUDPEndpoint` lists local UDP sockets yet shows no “UDP ESTABLISHED” like TCP; lacking a host socket does not prove apps/browsers aren't running QUIC in another namespace/process.

### 9.3. Flow-Aware UDP/TCP Traceroute Must Preserve Conditions

On Linux with supporting tools:

~~~bash
# Standard ICMP/traceroute only shows hop view, does not verify h3
traceroute -n 203.0.113.11

# TCP probe to port 443: closer to TCP flow, still not a substitute for UDP/QUIC
traceroute -n -T -p 443 203.0.113.11
~~~

On ECMP networks, UDP/443 and TCP/443 flows can hash across **different links**. Even with identical source/dest IPs, changing protocols can alter the physical path. Where flow telemetry and routing data exist, verify next hops/ECMP paths or boundary captures. Never pinpoint a failing router solely from an unresponsive traceroute hop.

## 10. Building a Workflow From Symptom to Evidence-Backed Conclusion

~~~mermaid
flowchart TD
    A["Lock symptom, URL, client, time, VPN/proxy"] --> B["Check HTTP/3 support and Alt-Svc/HTTPS records"]
    B --> C["Test h3-only, h2, and h1; log real protocol, IP, status"]
    C --> D{"HTTP/3 failed while HTTP/TCP succeeded?"}
    D -->|No| E["Compare all outcomes; isolate shared layer or HTTP-specific"]
    D -->|Yes| F{"Did client actually emit QUIC/UDP to IP?"}
    F -->|No| G["Check client support, policy, discovery, proxy"]
    F -->|Yes| H{"Did edge receive and reply UDP/QUIC?"}
    H -->|No| I["Check ACL/NAT/VPN/route/MTU, two-ended capture"]
    H -->|Yes| J{"Did QUIC handshake finish?"}
    J -->|No| K["Check QUIC version, Retry, TLS, ALPN, loss/PMTU"]
    J -->|Yes| L["Check HTTP/3 stream/status/proxy/backend"]
    E --> M["Run single-variable control and live app test"]
    G --> M
    I --> M
    K --> M
    L --> M
    M --> N["Report observations, confidence, and next test"]
~~~

### Step 1 — Define the User-Facing Problem

Record specifically:

- URL, hostname, method, path, port;
- Client/browser/app and `h3`-supporting version;
- Address family (IPv4/IPv6), DNS/HTTPS records, remote IP;
- LAN/Wi-Fi/VPN, proxy, and source address;
- Timestamp with timezone, frequency, request ID;
- Manifestation: initial load lag, handshake timeout, HTTP/3 fails while h2 works, or specific HTTP status.

Never open with “UDP broken,” since that is a hypothesis to be tested.

### Step 2 — Standardize a Controlled Comparison

Hold **source client, hostname, IP, port, URL/method, authentication, and timestamp** constant, varying only protocol where possible. Log before changing anything: `curl --version`, proxy policy, A/AAAA records, and whether the endpoint supports `h3`.

Run `--http3-only` instead of `--http3` to **forbid fallback**; run `--http2` and confirm `http_version` equals `2`. If `--http3-only` is unsupported locally, report a **tool limitation** and use a browser that logs protocols or an authorized QUIC test environment—never conclude from a CLI syntax error.

### Step 3 — Place Probes to Separate Network and Server

Within the same measurement window, collect:

- Client pcap/timestamps: did QUIC Initial leave the host?
- Firewall/VPN/NAT flow logs: was UDP/443 denied, aged out, or mis-translated?
- Edge/server pcap or QUIC logs: did Initial arrive, and did the handshake finish?
- H3 handler/backend logs: was the HTTP request received and a status returned?
- TCP/H2 control: did IP, TLS, HTTP status, and edge/backend match?

If the edge received Initial and logged “unsupported QUIC version,” the issue is not simply “UDP can't reach the edge.” If the edge sent a reply that the client never saw, investigate **the return path**, NAT, and MTU.

### Step 4 — Separate Connectivity From Business Logic

An “HTTP/3 response 503” proves a component replied over HTTP/3, yet upstream may be unhealthy. An HTTP/2 200 on `/health` does not guarantee `/orders` over `h3` behaves identically. Test equivalent business endpoints, compare headers/statuses, logs, and request traces; avoid repeating state-mutating POSTs.

### Step 5 — State Confidence Levels Clearly

**Observation:** “`h3-only` timed out; `h2` returned HTTP 200 on the same IP.”

**Hypothesis:** “Fault lies on the QUIC/UDP path or QUIC/H3 termination, requiring separation via captures/edge logs.”

**Verified (example):** “Firewall policy logs recorded deny for exact UDP/443 flow, client pcap showed Initial, edge received none; after approved ACL update, `h3-only` succeeded and edge logs confirmed handshake.” Use “verified” only when matching before/after evidence exists.

## 11. Typical Scenarios

### Scenario A — UDP/443 Blocked by ACL, HTTP/2 Still Healthy

**Symptom:** in branch B, same URL returns 200 over `h2`, while `h3-only` times out.

**Simulated evidence:** client emits UDP/443 Initial; firewall between branch and CDN logs `deny protocol=17 dst_port=443`; edge sees no UDP from that source. TCP/443 establishes state and returns HTTP 200.

**Inference:** evidence strongly fits **UDP/443 block policy at the observed firewall boundary**; not a QUIC server fault. Confirm organizational policy: blocking QUIC may be intentional. Only propose an ACL change when business need and security policy allow; otherwise `h2` fallback is acceptable behavior.

**Post-approved-change:** verify `h3-only` succeeds from the same source/IP, flow logs show allow, edge receives Initial, and HTTP/3 returns valid responses.

### Scenario B — Edge Receives QUIC Initial Yet Fails Handshake

**Symptom:** both LAN and VPN hit `h3-only` timeouts; `h2` TCP returns 200.

**Simulated evidence:** edge capture sees QUIC Initial and some responses; QUIC server logs record TLS/ALPN errors or missing `h3` support on a newly deployed listener. Firewall drop counters remain flat.

**Inference:** prioritize investigating **edge QUIC/TLS/ALPN configuration/capability**, not opening UDP ports just because TCP works. Check server versions, certificate configs, VIP deployments, and compare against a known-good edge.

**Note:** a few Initial and reply packets do not prove handshake success; verify handshake completion and error codes.

### Scenario C — Fails Only Over a Low-MTU VPN

**Symptom:** `h3-only` stalls right away over VPN while `h2` succeeds; off-VPN `h3` works cleanly. Small lab UDP datagrams cross the link.

**Simulated evidence:** tunnel has low effective MTU, two-ended captures show large UDP datagrams missing at destination; ICMP Packet Too Big/Fragmentation Needed notices are blocked at the boundary. VPN fragmentation/drop counters rise during testing.

**Inference:** the **UDP/QUIC path MTU/PMTUD black hole** hypothesis strengthens. Verify datagram sizes, path, ICMP policy, and application PMTU handling before changing configs. Never lower system-wide MTU or broadly disable ICMP filtering on guesswork.

**Post-remediation:** re-compare `h3-only` on VPN, small/large response tests, counters, and live app traffic.

### Scenario D — Fails Only on First Request After 5 Minutes Idle

**Symptom:** HTTP/3 works on initial page load; after ~5 minutes of inactivity, the next request lags and the client may fall back to HTTP/2.

**Simulated evidence:** firewall UDP state expires within that interval; client retains the QUIC connection ID while the NAT mapping was purged; traces show packets on the old 5-tuple receive no reply. H2/TCP uses longer state lifetimes.

**Inference:** prioritize checking **UDP NAT/firewall idle, QUIC idle timeout, connection migration/rebinding**, and client recovery—not just TLS certificates. Inspect flow logs and QUIC transport logs to verify.

**Remediation path:** coordinate device/app idle/keepalive settings within supported bounds, avoiding aggressive heartbeats across every client.

### Scenario E — HTTP/3 Connects Cleanly Yet Returns 502

**Symptom:** `curl --http3-only` receives HTTP/3 502; `--http2` receives 200. Same edge IP, path, and auth.

**Simulated evidence:** edge QUIC handshake succeeds; H3 handler receives request; edge logs show upstream pool or routing failing specifically on the `h3` path.

**Inference:** the UDP path to the edge **worked for this test**; the fault is isolated to **H3 proxy/routing/upstream**. Do not modify UDP firewalls. Compare routing configs, request IDs, and backend logs, checking whether `h2` and `h3` actually hit the same upstream.

### Scenario F — Browser Never Attempted HTTP/3

**Symptom:** user claims “browser fell back to TCP,” yet captures show only TCP/443 and zero UDP/443.

**Simulated evidence:** browser policy disables QUIC, `Alt-Svc` wasn't advertised/expired, or traffic routes through an `h2`-only HTTP proxy. Zero QUIC Initials emitted.

**Inference:** **no QUIC failure was observed.** The issue is **client selection, discovery, or proxy policy**. Inspect browser protocol/netlogs and connection settings; do not call this UDP packet loss.

### Scenario G — IPv6 HTTP/3 Fails While IPv4 HTTP/2 Works

**Symptom:** `h3-only` from an IPv6 network times out while `h2` TCP returns 200.

**Simulated evidence:** logs show `h3` tried AAAA `2001:db8::11` while `h2` tried A `203.0.113.11`; same hostname yet different IP family/network path.

**Inference:** comparison **lacks variable control**. Test HTTP/3 and HTTP/2 **both on IPv4**, and repeat **both on IPv6** if supported. Only then separate UDP-specific issues from IPv6 routing/ACL/CDN issues.

### Scenario H — Incompatible QUIC Version on One CDN Cluster

**Symptom:** `h3-only` fails only against one edge cluster while `h2` works everywhere.

**Simulated evidence:** client and edge exchange Version Negotiation/Retry without finishing the handshake; logs point to an incompatible QUIC version/ALPN deployment, whereas other edges serve HTTP/3 cleanly.

**Inference:** prioritize **edge-specific protocol/deployment defects**. Version Negotiation/Retry themselves can be normal steps; strong evidence is **error codes, version matrices, incomplete handshakes, and cross-cluster differences**. Post-fix tests must verify real HTTP/3, not just TCP success.

## 12. Quick Triage Table From Observed Signals

| Standout Signal | Priority Investigation | Must Not Conclude Automatically |
| --- | --- | --- |
| H3-only timeout, H2 200; client emits UDP, firewall logs deny | UDP/443 policy, ACL, and authorized scope | QUIC server broken |
| H3-only timeout, H2 200; edge receives Initial | QUIC handshake/TLS/ALPN, PMTU, or return path | All UDP is blocked |
| H3-only HTTP 502, H2 HTTP 200 | H3 HTTP handler, proxy upstream, backend route | UDP packet loss is the cause |
| H3-only succeeds, H2 fails TLS | TLS/ALPN on TCP/h2, proxy path, certificates | All TCP on the network is broken |
| Both UDP and TCP time out from one VLAN | DNS/IP/routing/VPN, shared firewall, service availability | QUIC-specific fault |
| UDP fails only after idle, fresh sessions work | UDP NAT mapping, QUIC idle/connection migration | Must immediately change MTU |
| H3 never attempted | Client features/policy/discovery/proxy | UDP has packet loss |
| H3 IPv6 fails, H2 IPv4 passes | Control IP family, source/route | Blame UDP transport immediately |
| H3 handshake works yet request hangs | H3 streams/QPACK/flow control/HTTP handler/app | Firewall is blocking all UDP |
| h3 works via one edge, fails via another | Deployment/CDN POP/load balancer/QUIC listener | All edges share identical config |

## 13. Practice Exercises With Guided Answers

### Exercise 1 — Why Is HTTP/2 Success Insufficient to Conclude “UDP Is Blocked”?

Data:

~~~text
curl --http3-only: timeout
curl --http2: HTTP 200, got=2
curl --version: HTTP3 available
No firewall logs or packet captures.
~~~

**Task:** name at least four competing causes and two next tests.

**Hint:** UDP/443 blocked by ACL/NAT; server has `h3` disabled; QUIC/TLS/ALPN error; PMTU; different CDN edge; client policy. Next steps: pin IP/address family and capture client UDP/443; correlate edge UDP ingress/QUIC logs/flow logs. Insufficient evidence to blame a firewall yet.

### Exercise 2 — Interpreting Successful H3 Handshake Yet HTTP Error

~~~text
Client h3: QUIC handshake complete
Edge h3 logs: GET /health received, response HTTP 503
Client h2: same path, HTTP 200
Firewall UDP drops: 0 in test window
~~~

**Question:** which direction takes priority?

**Hint:** `h3` exchanged data with the edge, conflicting with a full-path UDP block hypothesis. Compare request IDs, edge H3 routing, upstream pools, caches, auth, backends, and deployments; 503 is an HTTP/application signal. Zero firewall drops **does not prove zero network packet loss**, yet combined with handshake/response narrows the fault domain.

### Exercise 3 — Checking the IPv6 Confounding Variable

~~~text
H3 test: IPv6 remote=2001:db8::11; timeout
H2 test: IPv4 remote=203.0.113.11; HTTP 200
DNS: both A + AAAA exist
~~~

**Question:** what can be concluded? Which test pair is valid?

**Hint:** UDP hasn't been separated from IPv6. Test `h3`/`h2` together on IPv4 and `h3`/`h2` together on IPv6 by pinning compatible address families/edges; inspect routes, ACLs, listeners per IPv4/IPv6, and captures. If `h3` fails on the exact same IPv4 where `h2` succeeds, the UDP/QUIC-specific hypothesis is far stronger.

### Exercise 4 — Investigating Idle Timeout

Data:

~~~text
Fresh QUIC: HTTP/3 200
After 300s idle: first request times out, then HTTP/2 200
Recorded firewall UDP idle timeout: 240 seconds
No packet captures or QUIC logs
~~~

**Question:** is NAT mapping expiry proven as the root cause?

**Hint:** no. The 240s/300s figures show a correlation worth investigating, yet QUIC idle timeouts, server policy, and browser connection reuse remain contenders. Check live flow state at test time, pre/post-idle packets, connection IDs, and transport logs; compare 60, 180, and 300 seconds in a non-disruptive lab. Do not immediately tune keepalives production-wide.

### Exercise 5 — Choosing the Right Tool

Match each tool to its question:

1. `Test-NetConnection -Port 443`;
2. `curl --http3-only` with HTTP3 support;
3. `tcpdump udp port 443` on client;
4. Edge QUIC handshake/error logs;
5. `dig name HTTPS`.

**Guide:** (1) tests TCP, not QUIC; (2) tests `h3` directly and reports protocol/status; (3) sees UDP leaving/entering client; (4) reveals edge receipt, handshakes, and QUIC errors; (5) inspects HTTPS/SVCB advertisement, not whether UDP reaches the edge.

### Exercise 6 — Reading Two-Ended Captures

~~~text
Client pcap: QUIC Initial UDP/443 sent at 12:00:01, 12:00:02, 12:00:04
Edge ingress: no packets for that flow
Firewall log: deny UDP dst=203.0.113.11:443 from client subnet
TCP/443: allowed and HTTP/2 200
~~~

**Question:** where is the fault domain narrowed to? Can you alter the ACL immediately?

**Hint:** strong evidence of a UDP/443 block policy at the observed firewall boundary. Determine whether it is **intentional policy or misconfiguration**, impacted sources/services, and security risk before proposing changes. Never edit ACLs unilaterally. After approved changes, verify flow allow, edge QUIC ingress, real HTTP/3 responses, and user impact.

### Exercise 7 — Separating PMTU From Handshake Version

Two hypotheses when `h3` times out over VPN:

- **H1:** large UDP datagrams drop due to MTU/tunnel or blocked ICMP PTB.
- **H2:** VIP QUIC server does not support the client's version/ALPN.

**Task:** propose two tests capable of distinguishing H1 vs. H2.

**Hint:** test `h3` with same client/IP off-VPN if permitted, analyzing datagram sizes, fragments/PTB, and tunnel counters; simultaneously collect server QUIC logs for Version Negotiation, ALPN, Retry, and handshake errors. If the edge receives full Initials and logs unsupported version, H2 is stronger. If the edge sees some datagrams while large ones drop by size over VPN, H1 is stronger. Never force low machine-wide MTU for random trial-and-error.

### Exercise 8 — Reporting Fallback Behavior Without Over-Interpreting

Observation:

~~~text
Browser opens page after 3 seconds
Network request eventually reports h2
No pcap and no browser netlog
Server advertises Alt-Svc: h3=":443"
~~~

**Question:** is there proof the browser tried and failed QUIC before using TCP?

**Hint:** no. `h2` success and `Alt-Svc` existence do not prove the client actually sent QUIC Initial; the browser may lack support, disable QUIC by policy, or skip it due to cached state. Collect authorized browser netlog/protocol details and pcaps, logging source/dest/connection timelines. Avoid labeling 3 seconds as “UDP timeout” without QUIC attempt timestamps.

## 14. Incident Handoff Report Template

~~~text
Incident ID, symptom, impact, and timeline:
App/browser/libcurl version, HTTP3 support:
Source device/IP, VLAN/VPN/proxy, timestamp and timezone:
URL, hostname, method, path, auth, and cache status:
DNS A/AAAA/HTTPS, resolver, IP/family actually used:
VIP/CDN POP/edge ID, backend ID, and TLS/QUIC termination point:
HTTP3 advertised: Alt-Svc / HTTPS RR / client policy:
h3-only test: command, exit code, http_version, remote_ip, HTTP code, latency:
h2 test: command, negotiated http_version, remote_ip, HTTP code, latency:
h1 test (if any): status and result:
Post-idle vs. fresh connection results, QUIC connection ID/5-tuple:
Client pcap: UDP Initial, responses, timestamps, sizes:
Network flows/counters: UDP/TCP ACL, NAT state, MTU, ICMP PTB:
Edge ingress pcap: UDP received?, reply sent?:
QUIC version, Retry, TLS/ALPN, handshake/errors, qlog (if any):
HTTP3 handler/proxy/upstream logs, request ID, and status:
ECMP/return path, IPv4/IPv6, cache, and backend comparisons:
Verified observations / hypotheses / unproven claims:
Next discriminating test and execution authorization:
Approved change, rollback, and HTTP3/H2 + real-app re-measurement:
~~~

**Quality bar:** every claim of “UDP blocked,” “QUIC broken,” or “HTTP/3 fallback” must carry **evidence verified at the exact layer**, including timestamps, sources/destinations, negotiated protocols, and observation points. If you only have a single `curl` output, state “undetermined.”

## 15. Pitfalls to Avoid

| Pitfall | Why Dangerous | Right Practice |
| --- | --- | --- |
| “Site opens over TCP, so firewall definitely blocks UDP.” | QUIC server, TLS/ALPN, PMTU, and client policy remain valid hypotheses | Compare two-ended captures, flow logs, and QUIC logs |
| “`curl --http3` succeeded, so HTTP/3 works.” | Curl may silently fall back to TCP depending on build/policy | Use `h3-only` and verify `http_version` |
| “`Test-NetConnection -Port 443` confirms QUIC.” | Command tests TCP connect | Use a real HTTP/3 client and UDP captures |
| “`Alt-Svc` exists so `h3` is always attempted.” | Client may skip it due to policy/cache/support | Check browser netlog and UDP Initial |
| “UDP packets seen means QUIC handshake succeeded.” | Initial doesn't mean setup completed | Check handshake completion and H3 request logs |
| “UDP is unreliable so QUIC never retransmits.” | QUIC performs transport loss recovery in new packets | Read QUIC transport stats/qlog |
| “HTTP/3 times out on large payloads, so cut MTU.” | Faults can also live in ACLs, QUIC params, or handshakes | Measure datagram sizes, PTB, and counters |
| “Block all ICMP to block ping.” | Can break critical PMTUD/ICMPv6 | Control specific types/codes per design |
| “H3 503 is UDP packet loss.” | An HTTP response arrived; likely upstream/app error | Trace request ID and edge/backend logs |
| “Same hostname means same IP and edge.” | DNS/CDN/IPv4/v6/proxies can switch endpoints | Record `remote_ip`, family, and edge ID |
| “All connections through LB share the same session.” | LB may terminate QUIC and speak TCP to backends | Map each transport boundary separately |
| “Opening UDP/443 for all sources right away fixes it.” | May breach policy and widen attack surface | Verify authorization, scope, rules, and rollback |

## 16. Key Takeaways

- **HTTP/3 uses QUIC/UDP**, whereas HTTPS HTTP/2 and HTTP/1.1 typically use TLS/TCP. Falling back to TCP is **a different connection/protocol choice**, not the same QUIC connection changing transport.
- **TCP succeeding while QUIC fails** only confirms the two paths behaved differently in that test; it never automatically proves UDP is blocked or the server is broken. Control **hostname/IP/address family, source, method, timing, and backend**.
- `curl --http3-only` is useful when curl supports HTTP/3; `--http3` may fall back. **Always log the actual negotiated HTTP version**, remote IP, status, and errors.
- Separate **UDP/path** (ACL/NAT/MTU/congestion/return path) from **QUIC/TLS/HTTP3** (version/Retry/ALPN/transport params/streams/handlers) using two-ended captures and server logs.
- `ping`, `traceroute`, and TCP port checks never replace QUIC tests. Silent UDP port scans do not prove a port is closed either.
- If the edge receives Initial and logs a protocol error, investigate QUIC/TLS; if the handshake completes and returns HTTP 5xx, investigate HTTP3/proxy/backend; if the edge receives no UDP and firewall logs deny, investigate network policy.
- **Never tweak firewalls, disable HTTP/3, change MTU, or ramp probes** on guesswork. Record each piece of evidence, propose discriminating tests, apply only approved changes, and retest both HTTP/3 and the TCP control.

**Core principle:** HTTP falling back to TCP helps you **isolate a difference**, not automatically identify root cause. A high-value conclusion states clearly **how far QUIC packets traveled, which handshake step was reached, whether HTTP requests entered the app, and whether the TCP control truly tested the exact same destination**.
