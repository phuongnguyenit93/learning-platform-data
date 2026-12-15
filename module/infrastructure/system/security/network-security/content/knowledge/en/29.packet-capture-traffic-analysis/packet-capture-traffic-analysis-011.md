# Distinguishing Application Errors from Network Errors Using Packet Capture and Traffic Analysis

## 1. Objective and Practical Problem

When users report "the app is slow," "cannot log in," or "API timeout," screen symptoms alone do not tell whether the root cause sits in the network or the application. A single request can traverse DNS, firewalls, NAT, load balancers, VPNs, reverse proxies, TLS termination, application servers, databases, and third-party services. A failure at one stage can surface at another as `connection reset`, `502`, `504`, or `timeout`.

This lesson belongs to the **Packet Capture and Traffic Analysis** chapter of the **SECURITY_NETWORK_SECURITY** module. Distinguishing fault layers is a core skill for operating secure networks: monitoring IDS/IPS, firewalls, network segmentation, VPNs, DNS, cloud traffic, and authenticated connections. Packet capture (PCAP) reconstructs packet sequences; reliable conclusions pair PCAP with metrics, logs, and distributed tracing.

After this lesson, you will be able to:

- Pinpoint **at which phase** of a client-to-application request an error occurs.
- Use TCP/UDP, DNS, TLS, HTTP, ICMP, and response timing to separate major cause categories.
- Interpret retransmissions, RSTs, zero windows, handshake failures, 4xx/5xxs, and request latency in context.
- Choose capture locations and compare both ends of a connection to test hypotheses.
- Understand PCAP limitations across HTTPS, HTTP/2, HTTP/3 (QUIC), NAT, offloads, and capture loss.
- Write evidence-backed conclusions stating confidence levels and responsible remediation teams.

> **Key mindset:** "Network error" and "application error" are not two completely isolated boxes. An application stall can fill queues and trigger transport-layer timeouts; a firewall policy or load balancer can return HTTP 503. Identify the **first point where abnormal behavior appears** and its scope rather than blaming the final error message.

## 2. Model of a Request from Client to Application

~~~mermaid
flowchart LR
    C["Client / Browser"] --> R["DNS resolver"]
    C --> E["LAN / Wi-Fi / VPN / Firewall"]
    E --> L["LB / Proxy / TLS gateway"]
    L --> S["Application / API"]
    S --> D["Database / Cache / External service"]
    D --> S
    S --> L
    L --> E
    E --> C
~~~

This flow can be shortened or modified: DNS often precedes connections, apps reuse pooled sockets, and proxies may terminate TLS and open new TLS connections to backends. During investigations, always state the **observation point**, since each point sees different packet sets and addresses.

| Phase | What Is the Client Trying to Do? | Observable Evidence | Common Root-Cause Groups |
|---|---|---|---|
| 1. Name resolution | Obtain an IP for a service name | DNS query/response, result codes, latency, cache | DNS, domain config, resolvers, blocking policies |
| 2. Network/transport connect | Establish TCP or exchange QUIC/UDP | SYN/SYN-ACK/ACK, ICMP, UDP, path changes | Routing, ACLs, firewalls, NAT, packet loss, no listener |
| 3. Security setup | TLS handshake and server auth | TLS ClientHello/ServerHello/Alert when visible; client errors | Certificates, CA, SNI, ALPN, cipher/version, TLS proxy |
| 4. Request transmission | Deliver request to right endpoint | HTTP headers when visible; proxy/access logs | Wrong URL, auth, headers, body, L7 routing |
| 5. Processing | App executes logic and calls dependencies | App logs, spans, DB metrics, server timings | Code, pools, CPU, GC, locks, DB, cache, dependencies |
| 6. Response delivery | Transmit response back to client | ACKs, windows, retransmissions, status/bytes if readable | Packet loss, congestion, slow client reads, large replies, app errors |
| 7. Close/reuse | Release or keep connection alive | FIN, RST, idle timeouts, keep-alive | Timeouts, pool/LB configs, connection limits |

Never assume every request executes all steps from scratch: DNS may be cached, TCP and TLS reused, QUIC merges transport and TLS 1.3 setup, and HTTP/2 or HTTP/3 multiplexes many requests over one connection.

### 2.1. Defining Boundaries to Check

For a "slow login" incident, split the questions:

1. Did the client resolve the right IP for the environment (prod/staging, IPv4/IPv6, split-horizon DNS)?
2. Did transport connect to the receiving endpoint, or hit SYN timeouts/RSTs?
3. Did the TLS handshake succeed; if it failed, was it certificate validation or transport?
4. Did the request reach the reverse proxy/backend; did the backend begin processing?
5. If the request reached the app, was time spent in app code, database, or response transfer?
6. Did the client receive all bytes and render slowly, or did the server truly delay sending?

Answering each question with evidence prevents leaps like "ping works so the network is fine" or "HTTP 500 so it must be a code bug."

## 3. Establishing Baselines and Multi-Source Evidence

A **baseline** captures normal system behavior: p50/p95/p99 latency, error rates, traffic volumes, RTT, retransmissions, per-endpoint HTTP statuses, DNS latency, and server processing times. Compare against baselines from the same region, time-of-day, release version, and load to avoid false alarms.

Evidence sources complement each other:

| Source | Helps Answer | Limitations |
|---|---|---|
| **Client-side PCAP** | What packets the client sent/received, timings, and order | Blind inside TLS; NIC offloads and drops can skew appearance |
| **Server/LB PCAP** | What packets actually reached and left that point | NAT/proxies alter tuples; proxy captures don't represent backends |
| **DNS logs** | Which answers resolvers returned, TTLs, NXDOMAIN/SERVFAIL | Client caches may suppress new DNS queries |
| **Firewall/VPN/NAT logs, flow telemetry** | Denied sessions, SNAT port exhaustion, route shifts, volumes | Sees flows/metadata only; logging may be incomplete |
| **HTTP proxy/access logs** | Status, upstream target, request time, upstream response time | Metric names vary by proxy; statuses may be proxy-generated |
| **App logs + distributed tracing** | Request IDs, handlers, dependency spans, exceptions | Incomplete instrumentation or sampling drops traces |
| **Host and DB metrics** | CPU, memory, GC, connection pools, queues, locks, slow queries | Do not directly prove network health |
| **Synthetic tests/APM** | Differences by region, endpoint, HTTP phase | Synthetics may take different paths from real users |

Before capturing, record at minimum: UTC time and timezone, client IP, domain name, target IP/port (if known), protocol, request/correlation ID, error type, recurrence count, client network/device, and presence of VPN/proxy/CDN. Use **NTP clock sync** for correlation; a few seconds of skew can invert conclusions about who waited on whom.

Prioritize **correlatability** over raw volume: one request ID traced across proxy and app often beats millions of uncontextualized packets. Ensure request IDs never contain sensitive data or tokens.

## 4. Symptom → Hypothesis → Verification Table

| Symptom | Hypotheses to Consider | Evidence to Discriminate |
|---|---|---|
| DNS timeout or `SERVFAIL` | Unresponsive resolver, upstream DNS fault, config/ACL | Queries leaving/reaching resolver, resolver logs, authorized alternate resolver check |
| DNS returns unexpected IP | Record/caching/split DNS or DNS hijacking | Compare queries across resolvers, TTLs, environments, actual replies |
| Repeated SYNs, no SYN-ACK at client | Packet loss, path/ACL/firewall, silent server/LB | Dual-point capture, routes, firewall drops, SYN backlog, LB health |
| Immediate RST after SYN | Closed port or active device reject | RST origin, host/firewall/LB logs, check listening sockets |
| TCP handshake succeeds, TLS fails | Certificate/SNI/ALPN/version/TLS policy or middlebox | Visible TLS alerts, client cert errors, gateway TLS logs |
| TCP/TLS fine, long wait before first response byte | Slow app/DB/queue/upstream, or path/flow stalls | Access log upstream timings, traces, multi-point captures |
| Retransmissions spike under load | Packet loss, congestion, queueing, overloaded host, offload/capture artifact | Compare both ends, interface drops, RTT, CPU, TCP stats |
| Sustained `TCP Zero Window` | Receiver reading too slowly or full buffer | Which endpoint advertised zero, app socket reads, CPU/memory/GC |
| HTTP 400/401/403 | Request format, auth, authorization, WAF/proxy/policy | Which layer generated status, access/security logs, correlation ID |
| HTTP 500 | App/backend failure; occasionally proxy-generated | App logs, exceptions, response origin, upstream logs |
| HTTP 502/503/504 | LB/proxy/upstream, health checks, capacity, or timeouts | Separate `upstream_connect_time`, `upstream_response_time`, backend logs |
| Slow download after response starts | TCP throughput, receive window, loss, slow client read/write, slow server send | Stream speed at both ends, app send metrics, disk/client metrics |
| Only one ISP/region fails | Path, DNS/CDN, peering, geo firewall policies | Compare endpoints and routes on same service version |

**Caution:** this is a **hypothesis table**, not an automated root-cause engine. For instance, `504 Gateway Timeout` means a gateway/proxy timed out waiting on upstream, yet upstream might be stalled on a database, socket backlog, or the proxy-to-backend network.

## 5. Ordered Investigation Methodology

A practical six-phase workflow:

1. **Standardize the symptom:** URL/API, operation, error code, timestamp, duration, user scope, frequency. Separate "cannot connect," "no response," "error response," and "valid response yet slow UI."
2. **Compare scope:** all clients or one site? IPv6, Wi-Fi, VPN, or one route only? One endpoint or the whole app? Establish baseline and compare against a working run.
3. **Break down communication phases:** DNS → connect → TLS → request → processing → response; use phase-timing tools.
4. **Correlate multiple sources:** dual-sided PCAPs, firewall/LB logs, app traces, metrics aligned by UTC window and correlation ID.
5. **Test hypotheses safely:** e.g., test another approved resolver, run from another region, compare fast vs. slow endpoints, check backend health. Never tweak production arbitrarily "to see if the error disappears."
6. **Document conclusions and verify fixes:** cite specific packets/logs, list unproven gaps, assign owners, define recovery criteria, and record post-fix metrics.

~~~mermaid
flowchart TD
    A["User reports timeout / slowness / error"] --> B{"Did DNS return an appropriate answer?"}
    B -->|"No"| BD["Check DNS resolver, cache, ACL, records"]
    B -->|"Yes"| C{"Did TCP/QUIC reach endpoint?"}
    C -->|"No"| CN["Compare client/server PCAPs, routes, firewalls, LB"]
    C -->|"Yes"| D{"Did TLS and authentication succeed?"}
    D -->|"No"| TL["Inspect cert, SNI, ALPN, TLS logs, middleboxes"]
    D -->|"Yes"| E{"Did request reach app and return valid response?"}
    E -->|"No or L7 error"| AP["Correlate proxy logs, traces, app/dependencies"]
    E -->|"Yes, yet slow"| F["Decompose TTFB and payload transfer time"]
    F --> G["Compare app spans, throughput, RTT, retransmissions, windows"]
    BD --> H["Verify conclusion and remediate"]
    CN --> H
    TL --> H
    AP --> H
    G --> H
~~~

### 5.1. Avoid Concluding from One Observation Point

If a client PCAP shows three SYNs without SYN-ACK, that proves only that **the client observed no reply** at that capture point. It cannot prove "the router dropped SYN": SYN may never have left the NIC, another ACL blocked it, the server is overloaded, or SYN-ACK took an asymmetric path and was dropped.

Cross-check directionally:

- **Client sees SYN → server misses SYN:** check paths, firewalls, NAT, routing, middleboxes, and whether the server capture used the right interface/post-NAT address.
- **Server sees SYN and sends SYN-ACK → client misses SYN-ACK:** check return path, ACLs, asymmetric routing, and NAT mappings.
- **Server receives and ACKs full request → app never starts:** check load balancer, socket accept queue, worker pool, or proxy. TCP ACK confirms only TCP-stack receipt, **not that the app read or processed it**.
- **App processes fast, server sends response → client receives slowly/incompletely:** examine network path, windows, and client read speed, plus proxy buffering and server send queues.

Across NAT/LB/proxies, the `(src IP, src port, dst IP, dst port, protocol)` tuple changes per hop. Map via NAT logs or request IDs and understand **where TCP terminates** before comparing seq/ack.

## 6. Reading TCP Properly: From Handshake to Teardown

### 6.1. TCP Three-Way Handshake and Connection Rejection

~~~text
Client                       Server
  |---- SYN, seq=x ----------->|
  |<--- SYN-ACK, seq=y, ack=x+1 |
  |---- ACK, ack=y+1 --------->|
  |        TCP established      |
~~~

In normal handshakes, SYN, SYN-ACK, and ACK appear in order when capture vantage and timing span the start. Patterns to separate:

| Packet Pattern | Reasonable Interpretation | What to Verify |
|---|---|---|
| SYN, SYN, SYN, no SYN-ACK | TCP setup failed from client view | Did SYN reach server? ACL/routing/LB/SYN backlog? |
| SYN → RST-ACK | Active rejection by device/host | RST from host, firewall, or proxy? Listener open? |
| SYN ↔ SYN-ACK, missing final ACK | SYN-ACK sender may never have seen ACK | Bidirectional capture, packet loss, or filtering device |
| Established then RST | Reset mid-session | Who sent it? Timeout, app close/reset, proxy, protocol error? |
| Valid FIN/ACK | Orderly connection teardown | Matches expected protocol and timing? |

**RST does not automatically mean "network fault."** Apps aborting sockets, kernels rejecting closed ports, proxy timeouts, or firewalls can all emit RST. Locate the **first hop emitting or injecting RST** via near-endpoint captures and logs. RST source IP alone is insufficient because middleboxes can spoof/reuse flow addresses.

### 6.2. Retransmissions, Duplicate ACKs, and RTT

TCP retransmits when expected data remains unacknowledged. Causes include lost/delayed data or ACK packets, reordering, timeouts, or capture packet loss. Wireshark labels like `tcp.analysis.retransmission`, `fast_retransmission`, and `duplicate_ack` are **trace-derived heuristics**, not flags sent on the wire.

Example:

~~~text
t=0 ms     Client -> Server : Data seq=1001 len=1000
t=20 ms    Client <- Server : ACK=2001
t=40 ms    Client -> Server : Data seq=2001 len=1000
t=90 ms    Client -> Server : Data seq=2001 len=1000 (resent)
t=105 ms   Client <- Server : ACK=3001
~~~

From a client trace alone, you only see `seq=2001` was resent; you **cannot pinpoint** where the first packet dropped. Server captures may show only the second copy, or both copies (if return ACKs were lost/delayed). Rising RTT, queueing, and congestion slow apps down even without complete disconnects.

Additional checks:

- Plot **I/O graphs** of retransmissions, throughput, and RTT over time; compare against healthy windows.
- Separate retransmissions by direction: client→server vs. server→client.
- Check NIC/interface counters (drops/errors), firewall sessions, tunnel loss, congestion, host CPU, and socket buffers.
- Check TCP receive window, window scaling, ECN, and congestion signals.
- Never confuse **capture tool drops** or **offload artifacts** (GRO/LRO/TSO/GSO/checksum offload) with wire faults.

If a receiver advertises **`Zero Window`**, the sender pauses normal data transmission (aside from window probes). Causes include **the receiving app reading sockets slowly**, saturated worker pools, CPU, or memory pressure—not necessarily network equipment.

### 6.3. MTU, Fragmentation, and Asymmetric Paths

An app may connect and complete TLS yet hang during large requests/responses. Check MTU, PMTUD, firewalls blocking required ICMP, tunnel/VPN overhead, and IPv6 Packet Too Big. "Small packets work, large fail" is a clue, not proof of an MTU black hole: apps can also cap body sizes or process large files slowly.

Test safely along the exact path alongside counters/logs; never disable security controls or change network-wide MTUs from a single capture.

## 7. DNS, TLS, HTTP, and QUIC: Which Layer Failed?

### 7.1. DNS: Wrong Name, Wrong Answer, or No Answer

Investigation order:

1. Which resolver does the client actually use; are IPv4/IPv6 enabled and are local caches active?
2. Did queries leave; did responses return; was it `NOERROR`, `NXDOMAIN`, `SERVFAIL`, or timeout?
3. Do returned IPs match the right environment and CDN/LB policies?
4. Are TTLs, CNAME/AAAA/A records, split-horizon views, resolver caches, or protective DNS policies involved?

Standard PCAPs miss DNS queries when clients use DNS-over-HTTPS/TLS or caches; "zero DNS packets" **does not mean** DNS wasn't used. Check appropriate resolver/client logs.

### 7.2. TLS: Network Reachable, Authentication or Config Failed

TCP handshake completion proves only that TCP connected to an endpoint then. TLS fails due to:

- Expired cert, hostname mismatch, untrusted CA, missing intermediate chain, or skewed client clock.
- Mismatched protocol versions/ciphers, SNI, ALPN, or mTLS client certificate requirements.
- TLS inspection, misconfigured proxies, or firewall/IDS/IPS interference.
- Timeouts/drops during TLS handshake, or frontend vs. backend TLS differences.

PCAPs show **some** TLS handshake/alert messages, yet TLS 1.3 encrypts most messages after ServerHello; alerts and details stay hidden without session keys. Correlate client validation errors and TLS logs at the termination endpoint. Never disable certificate verification as a fix.

### 7.3. HTTP Status Codes Alone Do Not Name the Failing Component

- **400/422:** malformed schema/validation or proxy/WAF rejection.
- **401/403:** auth/authorization/token/policy; may originate from app, API gateway, or WAF.
- **404:** misconfigured route in app, proxy, or deployment.
- **429:** rate limiting at gateway or app.
- **500:** internal error in whichever component emitted the response; identify which one.
- **502:** gateway/proxy received an invalid upstream response; could be upstream reset or protocol mismatch.
- **503:** service unavailable, maintenance, unhealthy backend, saturation, or concurrency limits.
- **504:** gateway/proxy timed out waiting on upstream; separate slow app, slow upstream network, and retries/circuit breakers.

Error status codes are **valid network-level replies** even when the business action failed. HTTP 200 also doesn't guarantee success: bodies can hold `{"ok":false}`, wrong data, or UI render bugs. Inspect multiple layers, especially when LBs/CDNs inject custom headers or statuses.

### 7.4. UDP and QUIC/HTTP/3

QUIC runs over UDP, integrating TLS 1.3 security, multiplexed streams, loss recovery, and congestion control. You cannot apply "no SYN/SYN-ACK" to claim QUIC is blocked. For QUIC, check:

- Bidirectional UDP/443 reachability and firewall/VPN UDP policies.
- QUIC Initial/Handshake visibility, whether sessions continue or fall back to HTTP/2/TCP.
- Client/server loss/RTT/stream metrics, QUIC transport errors, idle timeouts, and connection migration.
- Whether the endpoint actually supports HTTP/3, and whether browsers reuse connections or switch protocols dynamically.

Missing QUIC replies at one sensor do not confirm UDP blocking: could be wrong capture point, alternate NAT path, browser fallback, or server lack of support. Inspecting specific HTTP/3 requests requires authorized logs/tracing or decryption; ciphertext PCAPs expose mostly metadata, timings, and sizes.

## 8. Practical Tools and Exercises

The examples below use **TEST-NET documentation IP** `192.0.2.10` and illustrative domain `api.example.test`; replace with authorized test targets and never run capture commands against third-party networks.

### 8.1. Measuring Client-Side Phase Timings with `curl`

~~~bash
# Prints cumulative elapsed timings from transfer start; API may require auth.
curl --silent --show-error --output /dev/null \
  --write-out 'HTTP=%{http_code}\nDNS=%{time_namelookup}s\nTCP=%{time_connect}s\nTLS=%{time_appconnect}s\nTTFB=%{time_starttransfer}s\nTOTAL=%{time_total}s\n' \
  https://api.example.test/health
~~~

`time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps** from transaction start—never sum them together. For a fresh TCP/TLS connection without redirects or proxies:

~~~text
DNS duration                  ≈ time_namelookup
TCP duration after DNS        ≈ time_connect - time_namelookup
TLS duration after TCP        ≈ time_appconnect - time_connect
Wait to first byte after TLS  ≈ time_starttransfer - time_appconnect
Remaining download time       ≈ time_total - time_starttransfer
~~~

**Interpretation warning:** `time_starttransfer - time_appconnect` covers request transmission, processing/waiting across all layers, and return transit of the first byte. It is **not** isolated business-logic execution time. With HTTP keep-alive, connection reuse, proxies, DNS cache, HTTP/3, redirects, or multi-attempt connects, some milestones read 0 or deviate from simple subtraction; check exact request mechanics. `time_appconnect` marks TLS/SSH handshake completion where applicable.

Hypothetical request timings:

| curl Metric | Value |
|---|---:|
| `time_namelookup` | 0.010 s |
| `time_connect` | 0.030 s |
| `time_appconnect` | 0.070 s |
| `time_starttransfer` | 2.470 s |
| `time_total` | 2.520 s |

Derived phases: DNS ~10 ms, TCP ~20 ms, TLS ~40 ms, **post-TLS wait to first byte ~2.40 s**, and remaining transfer ~50 ms. You still cannot blame all 2.40 seconds on the backend without comparing proxy upstream timings, app spans, and proxy-to-server transit.

In controlled tests, `--resolve api.example.test:443:192.0.2.10` maps hostname→IP for curl while preserving hostname for TLS SNI and cert verification. Note this can **route differently from CDN/LB**, and the target IP must serve the matching cert/hostname; do not use it to draw conclusions about live DNS without documenting test conditions.

### 8.2. Narrow Packet Capture with `tcpdump`

~~~bash
# Run only on a managed, authorized sensor/test host.
# Directory must reside on encrypted, access-controlled storage.
sudo install -d -m 0700 /var/secure-pcap

# Linux example: cap at 120 seconds or 50,000 packets.
sudo timeout --signal=INT 120s tcpdump \
  -i eth0 -nn -s 128 -c 50000 \
  -w /var/secure-pcap/diagnose-api.pcap \
  'host 192.0.2.10 and (tcp port 443 or udp port 443)'

# Inspect format/records on your own capture:
sudo tcpdump -nn -r /var/secure-pcap/diagnose-api.pcap -c 20
~~~

Notes:

- `-i eth0` is an example interface. With VLANs, tunnels, and proxies, verify the right capture point; `host` applies only to addresses visible at that sensor (pre/post-NAT may differ).
- `-s 128` captures at most 128 bytes per packet from the capture point; does not guarantee headers-only since VLANs, IPv6 extensions, and encapsulation vary. Inspecting plaintext payloads/HTTP requires data protection review and approval.
- `-c` and `timeout` bound resources. GNU `timeout` exit code 124 marks timer expiry even when the PCAP wrote cleanly; verify file and logs.
- This filter covers port 443 only, omitting DNS or alternate backend ports; DNS investigations need scoped resolver captures.
- Never drop plaintext PCAPs into Downloads, tickets, or shared folders; enforce retention and access controls since IPs, timing, visible SNI, and sometimes tokens/payloads remain sensitive.

**Never replace narrow captures with unbounded full-segment captures.** Where encryption blocks payload visibility, use metadata and logs rather than harvesting TLS keys.

### 8.3. Useful Display Filters in Wireshark

| Purpose | Display Filter (Wireshark) | Watch-Outs |
|---|---|---|
| TCP to/from IPv4 host | `ip.addr == 192.0.2.10 && tcp` | Use `ipv6.addr` for IPv6; NAT changes IPs |
| Initial SYN only | `tcp.flags.syn == 1 && tcp.flags.ack == 0` | Misses sessions opened before capture |
| TCP reset | `tcp.flags.reset == 1` | Must verify which side actually sent RST |
| Suggested retransmission | `tcp.analysis.retransmission` | Heuristic dependent on capture completeness/vantage |
| Fast retransmission | `tcp.analysis.fast_retransmission` | Does not pinpoint drop location |
| Zero Window | `tcp.analysis.zero_window` | May reflect slow socket reads by receiving app |
| Unsuccessful DNS response | `dns.flags.response == 1 && dns.flags.rcode != 0` | Timeouts emit no response; pair with timeline |
| Visible TLS alert | `tls.alert_message` | TLS 1.3 alerts may be encrypted |
| Readable HTTP 5xx | `http.response.code >= 500` | Works only when HTTP is decoded/visible |
| QUIC packets | `quic` | Does not imply readable HTTP/3 streams |

These are post-capture **display filters** that never delete data from the original file. For TCP, select a flow and inspect **Follow → TCP Stream**, **Statistics → TCP Stream Graphs**, and **Statistics → I/O Graphs** to review order, RTT, and trends. Under TLS encryption, Follow TCP Stream shows ciphertext.

TCP analysis can mislead on one-way traces, mid-session starts, sensor drops, or checksum/segmentation offloads. Check `tcpdump`/Wireshark drop stats and capture location before claiming packet loss.

## 9. Timing Analysis: App Slowdown vs. Network Slowdown

Two frequently confused metrics:

- **Time to first byte (TTFB):** time the client waits for the first byte of the response. Spans multiple phases depending on measurement tool, not purely server execution time.
- **Backend processing latency:** business-logic duration measured inside backend/tracing, which may exclude or include DB/network calls depending on instrumentation.

### 9.1. One Request, Multiple Clocks

Suppose at the client, TLS finishes at `10:00:00.100`, the request finishes sending at `10:00:00.120`, and the first response byte arrives at `10:00:02.500`. Post-request wait is **2.380 seconds**.

At the proxy, access logs report:

~~~text
request_id=abc-123
received_at=10:00:00.125Z
upstream_connect=0.005s
upstream_response_wait=2.300s
response_sent=10:00:02.490Z
~~~

At the app, the trace for `request_id` shows:

~~~text
handler_total=2.290s
  authenticate=0.015s
  database_query=2.200s
  serialize=0.020s
  other=0.055s
~~~

Here, the **DB query is the strongest hypothesis** since one 2.2 s span explains nearly the entire wait. TCP/TLS setup was brief, and upstream connect was fast. Still verify what the DB span measures, whether a network link sits between app and DB, and whether the app queued before starting the handler.

**Counter-example:** if app traces show ~20 ms and proxy `response_sent` is fast while the client waits seconds, inspect proxy/client captures, return paths, retransmissions/receive windows, CDN buffering, and client devices. Never subtract timestamps across two hosts with unsynchronized clocks; prefer same-host durations and check UTC drift.

### 9.2. Notes on Proxies and HTTP/2 Multiplexing

In proxies, `request_time` and `upstream_response_time` carry product-specific definitions that may include body transfer and retries. Never assume they measure "pure app CPU." When proxies buffer responses, upstream completion differs from client delivery completion.

In HTTP/2, many requests share one TCP connection concurrently; a TCP retransmission does not identify which HTTP/2 request suffered without decrypted frames or traces. In QUIC, streams share a connection with different loss recovery; correlate app metrics and QUIC logs to attribute per-request impact.

## 10. Comparing Dual-Ended PCAPs to Pinpoint Loss/Delay

Build a concise event table from client and server—no need to capture all traffic when one flow is failing.

| Relative Time | Client PCAP | Server/LB PCAP | Assessment |
|---|---|---|---|
| 0 ms | Sends SYN | Receives SYN | SYN reached point B |
| 10 ms | Receives SYN-ACK | Sends SYN-ACK | Return path responds |
| 20 ms | Sends request data | Receives data and ACKs | B's TCP stack received bytes |
| 30–2,030 ms | Waits, sees no response | Emits no response from B | Check app/proxy queues, backend; don't declare network 100% healthy yet |
| 2,040 ms | Receives response data | B sends response data | Wait occurred before server emitted response |

When comparing, verify:

- Did captures start from session open; did sensors drop packets?
- Are timestamps skewed or at different precision? Rely on ordering and synchronized clocks.
- Does an LB/proxy terminate TCP? If so, build **two separate tables**: client↔proxy and proxy↔app.
- Do NAT, TCP seq translation, tunnels, load balancing, IPv6, or asymmetric routing alter flow matching?
- Host TCP stacks ACK bytes before app processing; ACK confirms TCP layer only.
- Do receiver windows and app socket reads show internal stalls?

When packets leave A yet miss B, first verify B's sensor monitors the right direction/flow. Then narrow between A and B using firewall/session logs or authorized intermediate captures.

## 11. Sample Diagnostic Scenarios

### Scenario A — API Returns HTTP 504 After Exactly 30 Seconds

**Symptom:** client opens TCP/TLS fast, calls `POST /orders`, and gets 504 after ~30 seconds. Client PCAP shows negligible retransmissions.

**Investigation:** proxy logs show upstream timed out at 30 s; app traces show a SQL query blocked on a lock for 45 s. Sound conclusion: proxy timed out waiting on slow upstream, rooted in a database lock. Clean client↔proxy firewall flows **do not prove** app↔DB is healthy; check dependency spans and DB metrics.

**Action:** app/DB teams inspect transactions and contention; proxy team reviews timeouts, retry policies, and circuit breakers rather than masking the issue by raising timeouts.

### Scenario B — Only VPN Users Hit Connection Timeouts

**Symptom:** same API works off-VPN, while VPN devices emit repeated SYNs with no SYN-ACK.

**Investigation:** app PCAP sees zero SYNs from VPN clients, while VPN firewall logs show IP-range denies after a policy change. Sound conclusion: traffic is blocked by VPN/network policy before reaching the service.

**Action:** inspect policies, routes, and rule precedence; remediate via approved change control. Afterward, verify client/server captures show clean TCP setup and requests, and IDS/IPS emits no false alerts.

### Scenario C — Web Page Downloads Slowly Despite Fast Backend

**Symptom:** app trace takes 50 ms; proxy begins replying at 80 ms, yet the client needs 8 seconds to download 20 MB.

**Investigation:** PCAP shows low throughput, heavy proxy-side retransmissions, and fluctuating RTT; WAN interface metrics show packet drops. Also rule out slow client reads (zero window), proxy throttling, or disk bottlenecks.

**Conclusion:** evidence points toward congestion/packet loss on the response path; confirm by comparing send/receive points, counters, and loss phase.

### Scenario D — TLS Fails After Certificate Rotation

**Symptom:** TCP connects cleanly, yet clients fail certificate verification; a few devices still work.

**Investigation:** check certificate chain, SAN/hostname, client trust stores, clocks, and TLS termination points. PCAP shows handshake stalling before app data; gateway logs report a missing intermediate certificate.

**Conclusion:** TLS-layer certificate misconfiguration, not lost IP connectivity. Deploy the full chain and test representative clients—never disable verification.

### Scenario E — Retransmissions Rooted Outside Routers

**Symptom:** burst API calls slow down; Wireshark shows `Zero Window` and retransmissions.

**Investigation:** backend suffers GC pauses, stalling socket reads; receive buffers fill and windows close. Timeouts trigger some retransmissions. Fixing GC/worker sizing restores open windows and lowers latency.

**Conclusion:** PCAP reveals transport symptoms, while pairing host/app metrics pinpoints application processing. Never blame every retransmission on "bad network."

### Scenario F — DNS Resolves, Yet Routes to Wrong Environment

**Symptom:** one user group sees an old UI and API 404s; others succeed.

**Investigation:** compare A/AAAA records, TTLs, resolver caches, split-horizon DNS, and client hostnames. One resolver serves staging IPs while another serves production.

**Conclusion:** DNS configuration/distribution issue; HTTP 404 is merely a symptom of hitting the wrong backend. After fixing, watch TTLs and cache expiry before declaring full recovery.

## 12. Evidence-Based Escalation and Handoff

When transferring incidents across network, security, and application teams, tickets should let recipients verify findings independently:

~~~text
Incident ID: INC-2026-115
Symptom: POST /orders returns 504, p95=30s, started 10:00Z
Scope: region B only, 12% of requests, VPN clients
Observation points: VPN client, ingress LB, application trace
Signals: TCP/TLS succeed; proxy returns 504 after upstream timeout
Evidence: trace abc-123, firewall session 456, PCAP ID cap-789
Hypothesis: upstream backend waiting on DB lock
Unverified: app-to-DB RTT during failure window
Coordinating owners: App + DB; Network verifies path dependencies
Next steps/validation: inspect locks, compare post-fix traces and latency
~~~

Never attach raw PCAPs or access tokens to public tickets. Store captures in encrypted vaults with case-scoped access, bounded retention, and policy-compliant deletion; reference evidence IDs in handoffs.

### 12.1. Conclusion Confidence Levels

Strong reports separate three tiers:

- **Observed:** "Client sent three SYNs in PCAP with no SYN-ACK recorded."
- **Hypothesis:** "VPN path or ACL may be dropping return traffic."
- **Confirmed:** "Gateway firewall logs show deny matching flow and timestamp; after approved rule update, SYN/SYN-ACK/ACK and API requests succeeded."

Phrases like "not seen" in a capture should cite **sensor name, traffic direction, and capture limits**, never presented as absolute proof of system-wide absence.

## 13. Common Misconceptions

1. **Ping works, so the network is healthy.** ICMP echo can traverse different paths/policies from TCP/UDP and tests neither TLS, HTTP, path MTU, nor proxy states.
2. **TCP ACK means the app processed the request.** ACK confirms transport receipt; requests may still sit in kernel buffers, proxy queues, or app queues.
3. **RST guarantees a firewall cut the connection.** RSTs can come from kernels, applications, proxies, gateways, or other devices.
4. **Retransmissions always mean wire packet loss.** ACK loss, reordering, host overload, capture artifacts, and spurious retransmits also occur.
5. **HTTP 500/504 are purely app or purely network errors.** Identify which component emitted the status and inspect upstream/dependencies.
6. **No HTTP request in PCAP means the client never sent one.** Traffic may be TLS-encrypted, HTTP/2 or HTTP/3, on another interface, or truncated.
7. **Client TTFB equals backend processing time.** TTFB spans multiple phases and shifts with proxy buffering, network transit, and connection setup.
8. **Successful `curl` proves browsers work too.** Browsers differ in cookies/auth, HTTP/3, proxy configs, caches, CORS, JavaScript, and connection reuse.
9. **Capturing only at the LB is enough.** TLS termination, NAT, backend networks, and proxy buffering separate client↔LB from LB↔server.
10. **Raising timeouts fixes the incident.** It often merely delays errors and exhausts socket pools; fix the underlying bottleneck and resource limits.

## 14. Quick Investigation Checklist

- [ ] Recorded exact timestamps, endpoint, request ID, user scope, and reproduction steps.
- [ ] Captured baseline: error rate, p95/p99, DNS/TCP/TLS/TTFB/total by region and protocol.
- [ ] Verified DNS/caches/IPv4/IPv6 and exact target service name.
- [ ] Separated connection failures, TLS errors, HTTP errors, and slow responses.
- [ ] Identified TCP/TLS termination points, LB/proxy/NAT hops, and capture vantages.
- [ ] Inspected SYN/SYN-ACK/ACK, RST/FIN, retransmissions, RTT, zero windows, and packet drops.
- [ ] Correlated PCAPs, firewall logs, proxy timings, app traces, and dependency metrics with synchronized timestamps.
- [ ] Checked QUIC, HTTP/2, MTU, proxy buffering, or offloading where relevant.
- [ ] Separated observations, hypotheses, corroborating evidence, and unverified scope.
- [ ] Assigned remediation owner, recovery verification tests, and post-fix monitoring schedule.
- [ ] Bounded collection scope and protected PCAPs per sensitive-data policies.

## 15. Self-Check Questions

**Question 1.** Client sends SYN yet sees no SYN-ACK. Can you conclude the server is unresponsive?

*Hint:* Not yet. Capture at the server/LB and check routing/ACLs/NAT, capture drops, and the return path before locating the failure.

**Question 2.** `curl` reports DNS 10 ms, TCP 30 ms, TLS 70 ms, TTFB 2,470 ms. Roughly how long elapsed from TLS completion to the first response byte?

*Answer:* Roughly **2,400 ms** by subtracting cumulative milestones. You cannot assign all of it to the backend without proxy/tracing evidence.

**Question 3.** PCAP shows many `tcp.analysis.retransmission` flags while the receiving app is stuck in GC and advertising zero window. How should this be classified?

*Answer:* Investigate slow socket reads at the receiving app/host and resulting transport effects; isolated retransmission labels do not prove a router fault.

**Question 4.** Which component returns HTTP 504, and how do you prove it?

*Answer:* Usually a gateway/proxy after an upstream timeout. Inspect proxy access/error logs and request traces to prove which hop emitted 504 and why upstream stalled.

**Question 5.** Why don't standard PCAPs show HTTPS or HTTP/3 request bodies?

*Answer:* Payloads are encrypted by TLS/QUIC; analysis requires logs/tracing or authorized decryption within scope. Never enable broad key collection/decryption indiscriminately.

---

**Remember:** Isolate faults across **DNS → TCP/QUIC connect → TLS → HTTP → app/dependencies → response delivery**. Tie every claim to specific packets, logs, spans, or metrics; when multi-point data conflicts, pinpoint where connections terminate and paths diverge before labeling a fault network or application.
