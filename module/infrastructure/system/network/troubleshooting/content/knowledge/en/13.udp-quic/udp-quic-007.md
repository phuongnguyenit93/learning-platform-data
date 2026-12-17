# Isolating QUIC or HTTP/3 When UDP Is Blocked or Throttled

A website still opens over HTTPS yet loads slowly on an office network or VPN. The browser tries HTTP/3, waits too long, and switches to HTTP/2; on cellular networks HTTP/3 works immediately. **UDP might be blocked**, a firewall or NAT **state might expire over time**, the path might **throttle UDP traffic**, or large QUIC packets might hit **MTU/Path MTU Discovery** issues. However, the server might also not support HTTP/3, TLS/ALPN might fail, the client might be incompatible, DNS might pick a different IP, or the app might never have attempted QUIC at all.

This lesson belongs to the **UDP and QUIC** chapter of the `NETWORK_TROUBLESHOOTING` module. We move from symptoms, blast radius, and controlled tests to collecting packets, counters, logs, and application metrics. The goal is to prove **at which boundary and by which mechanism QUIC/HTTP/3 fails**, without altering firewalls, disabling HTTP/3, or raising timeouts on guesswork.

## Learning Outcomes

After this lesson, you will be able to:

1. Distinguish UDP, QUIC, TLS 1.3 over QUIC, HTTP/3, and HTTPS over HTTP/2/TCP.
2. Recognize when HTTP/3 is actually attempted, selected, fallen back from, or disabled; never equate “HTTPS URL” with “TCP/443.”
3. Run controlled comparisons across **UDP/443/QUIC**, **TCP/443/HTTPS**, IPv4/IPv6, VPNs, and alternate networks.
4. Read traces of QUIC Initial, Handshake, Retry, Version Negotiation, short-header packets, connection IDs, and packet loss/timeouts within encrypted-capture limits.
5. Distinguish **DROP/REJECT**, return-path loss, NAT idle timeouts, rate limiting/policing, congestion, Path MTU, unsupported servers, and HTTP/3 application errors.
6. Use HTTP/3-capable `curl`, `tcpdump`/Wireshark, `ss`, gateway logs, and QUIC telemetry to collect evidence.
7. Write root-cause reports and verify fixes using real success rates, connection times, fallback rates, retransmissions, and request quality.

> **Safety scope:** IPs `203.0.113.20`, `198.51.100.25`, `192.0.2.53`, and hostname `api.example.test` are examples. Run commands only on authorized networks/services with bounded duration and probe volume. Never launch UDP floods, broad port scans, disable corporate firewalls, or decrypt user traffic without authorization.

## 1. Where Do QUIC and HTTP/3 Sit in the Stack?

Diagram of two ways to access the same HTTPS origin:

```text
                    https://api.example.test/health
                                  |
             +--------------------+--------------------+
             |                                         |
       HTTP/3 (if supported)                      HTTP/2 or HTTP/1.1
             |                                         |
       QUIC streams / QUIC transport                    TCP streams
             |                                         |
       TLS 1.3 integrated in QUIC                  TLS over TCP
             |                                         |
          UDP (usually :443)                       TCP (usually :443)
             |                                         |
                       IP / Routing / Firewall / NAT
                                  |
                              Server / CDN
```

**UDP** is a datagram protocol with no TCP three-way handshake and no built-in delivery, ordering, or retransmission management. **QUIC** runs over UDP yet supplies its own secure session setup, packet numbering, ACKs, loss detection, congestion control, stream multiplexing, and connection management. **HTTP/3** maps HTTP semantics onto QUIC streams; it is not “HTTP/2 running over UDP.”

Consequences:

- A UDP socket can send packets and receive **no response** from the server: a successful send does not prove the QUIC handshake completed.
- QUIC performs ACKs and retransmissions **at the QUIC layer**; do not look for TCP SYN/SYN-ACK or TCP retransmissions on an HTTP/3 connection.
- The TLS 1.3 handshake is carried inside QUIC CRYPTO frames, not as TLS records over TCP like conventional HTTPS.
- Multiple HTTP requests can share one QUIC connection over separate streams. QUIC reduces **inter-stream** head-of-line blocking from transport packet loss compared to multiplexed TCP, though applications still experience RTT, loss, CPU, and congestion.
- QUIC supports connection IDs to preserve logical connections when addresses/ports change under migration and path validation rules; this **does not guarantee** every NAT/VPN/firewall supports path changes.
- HTTP/3 uses whatever UDP port the endpoint/`Alt-Svc` specifies; **UDP/443 is common, not mandatory in every deployment**.

### 1.1. Why Does TCP/443 Succeeding Not Prove UDP/443 Is Healthy?

Firewalls often evaluate §protocol=TCP§ and §protocol=UDP§ under separate state/policy rules. A proxy may block UDP while permitting HTTPS/TCP. Over ECMP/load-balanced paths, UDP and TCP flows can hash onto different links.

Hence, the results:

```text
ping VIP                  success
TCP connect to VIP:443    success
HTTPS over HTTP/2         200 OK
HTTP/3 over QUIC/UDP443   timeout
```

**are not contradictory.** They show the HTTP/3 path needs separate investigation, **without yet identifying the cause** as firewall, QUIC server, DNS, or TLS.

### 1.2. What Does UDP “Port Open” Mean?

There is no TCP SYN/SYN-ACK for UDP. Running `nc -u -z` may only detect the absence of an immediate ICMP error; many netcat variants report “succeeded” even without receiving a valid QUIC response. Therefore, to prove QUIC/HTTP/3 works, **you must send a real HTTP/3 request and verify the response**, rather than relying on a UDP port checker.

## 2. How Is HTTP/3 Discovered and Selected?

Clients discover HTTP/3 availability via mechanisms such as:

1. **Alt-Svc:** an HTTPS response over HTTP/1.1 or HTTP/2 advertises an alternative endpoint, e.g. `Alt-Svc: h3=":443"; ma=3600`.
2. **DNS HTTPS/SVCB records:** can advertise ALPN and endpoint parameters according to client capabilities.
3. **Prior state/configuration:** cached `Alt-Svc`, application policy, or an explicit forced HTTP/3 test.
4. **Client/server support:** HTTP library build, TLS/QUIC stack, matching ALPN, certificates, and network reachability.

Seeing `Alt-Svc: h3=":443"` in a response only means the origin **advertises** HTTP/3 capability; it does not prove the browser established a QUIC connection. Conversely, a browser may use cached discovery data and attempt QUIC even when the current response you inspect lacks that header.

### 2.1. Distinguishing Attempted, Selected, and Fallen Back

| Phenomenon | Evidence Required | Cautious Conclusion |
|---|---|---|
| Server advertises `h3` via Alt-Svc | HTTP response header | Advertised, not yet proven HTTP/3 works |
| Client initiates QUIC Initial | Client packet/log showing matching QUIC UDP datagram | Client attempted QUIC setup, completion unproven |
| QUIC handshake completes | Client QUIC logs, progress packets, app outcome | Transport established from client perspective |
| Response over HTTP/3 | Client reports HTTP/3 version and valid HTTP response | HTTP/3 worked for this test run |
| Client falls back to TCP | Logs show QUIC attempt plus replacement TCP session | Fallback occurred; investigate why QUIC attempt failed |
| HTTP/2 works with no QUIC attempt | No QUIC seen and client config allows HTTP/2 | Client may lack support/advertisement/haven't tried QUIC |

**Important:** a single successful browser page load **does not prove HTTP/3 is running**; browsers may silently fall back. To conclude, inspect the actual selected protocol.

### 2.2. Avoid Confusing ALPN

HTTP/3 uses an ALPN token such as `h3` inside QUIC/TLS; HTTP/2 over TLS/TCP typically uses `h2`. ALPN/cipher/TLS/certificate errors can make QUIC fail **even when UDP datagrams reach the server**. Always inspect HTTP/3/QUIC stack logs, not just firewall counters.

## 3. Most Important First Step: Design Same-Target, Different-Transport Tests

Pick **one failing hostname and endpoint**, recording the resolved IP and proxy/VPN path. Separate two tests:

- **HTTPS/TCP control:** request the exact same URL over HTTP/1.1 or HTTP/2 on TCP; verify HTTP status and timing.
- **Strict HTTP/3:** use an HTTP/3-capable client with fallback disabled; verify the exact HTTP version and response.

If DNS returns multiple IPs or CDN distribution varies, two runs hitting different endpoints introduce confounding variables. With appropriate access and environment, `--resolve` can pin the same IP for **direct-connection** tests while keeping the hostname for TLS/SNI verification.

### 3.1. Verify curl Supports HTTP/3

```bash
# Read-only tool check, generates no network traffic
curl -V
```

Look for HTTP/3 support in `Features` and/or build details; exact names/capabilities depend on version. **Without HTTP/3 support, `curl --http3-only` errors stem from client capability**, not a blocked UDP path. Record both `curl` version and QUIC/TLS library details if printed.

### 3.2. Strict HTTP/3 Probe

```bash
# On a host with HTTP/3-capable curl; illustrative endpoint
curl --http3-only -v \
  --connect-timeout 5 --max-time 20 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http_version=%{http_version} code=%{http_code} connect=%{time_connect} total=%{time_total}\n' \
  https://api.example.test/health
```

`--http3-only` requires HTTP/3 and **never falls back to HTTP/2/TCP** for that request. Failure is thus a useful signal to investigate QUIC, though it could stem from server/client/TLS/protocol rather than “UDP is blocked.”

`http_version` in the output confirms the protocol actually selected alongside verbose logs, HTTP status, and remote IP. Timings reported by `curl -w` reflect per-protocol milestones; **do not mechanically equate** QUIC `time_connect` with TCP SYN-to-SYN-ACK or treat `time_appconnect` as TLS-over-TCP on QUIC.

### 3.3. HTTPS/TCP Control on the Same URL

```bash
# Force HTTP/1.1 using TLS over TCP; keep URL and timeouts equivalent
curl --http1.1 -v \
  --connect-timeout 5 --max-time 20 \
  -o /dev/null \
  -w 'remote=%{remote_ip} http_version=%{http_version} code=%{http_code} connect=%{time_connect} total=%{time_total}\n' \
  https://api.example.test/health

# If testing HTTP/2/TCP and build supports it, MUST inspect
# http_version in output: --http2 can fall back to HTTP/1.1 per ALPN/server.
curl --http2 -sS -o /dev/null --connect-timeout 5 --max-time 20 \
  -w 'remote=%{remote_ip} http_version=%{http_version} code=%{http_code} total=%{time_total}\n' \
  https://api.example.test/health
```

As with any HTTPS check, **never** pass `-k`/`--insecure` to bypass certificate errors. If the server requires cookies/tokens, auth, or custom headers, both tests must use equivalent authorized conditions while avoiding logging secrets.

### 3.4. Pin the Same IP When Separating Multiple Backends

```bash
# Apply only when NOT using a forward proxy and IP is verified for the service
curl --http3-only \
  --resolve api.example.test:443:203.0.113.20 \
  --connect-timeout 5 --max-time 20 -v \
  https://api.example.test/health

curl --http1.1 \
  --resolve api.example.test:443:203.0.113.20 \
  --connect-timeout 5 --max-time 20 -v \
  https://api.example.test/health
```

`--resolve` binds `hostname:port` to an IP inside `curl`'s test run without altering authoritative DNS or host files. When using a forward proxy, the proxy may resolve the origin itself; do not assume `--resolve` controls the IP the proxy connects to.

**Note:** sharing the same IP between TCP and UDP does not always hit the same backend host if a load balancer routes protocols differently. Verify VIP/CDN architecture and protocol-specific logs.

## 4. Know Normal QUIC Behavior Before Hunting Bugs

### 4.1. QUIC Packets Are Not TCP SYN

A typical QUIC setup spans packets across distinct packet number spaces:

```text
Client                                              Server
  |--- QUIC Initial (UDP, meets minimum size) --------->|
  |<-- Initial / Handshake / possibly Retry ------------|
  |--- Subsequent Initial / Handshake ----------------->|
  |<-- Handshake progress / handshake confirmation -----|
  |--- 1-RTT encrypted application data --------------->|
  |<-- 1-RTT encrypted application data ----------------|
                 HTTP/3 request/response
```

This diagram is illustrative: QUIC can coalesce multiple packets inside one UDP datagram, and exact flows vary by version, Retry, address validation, 0-RTT, and server behavior. Do not expect one separate packet per arrow.

Key traces:

- **Initial:** long-header packet carrying version and Connection IDs; begins handshake. Client Initial datagrams normally require **at least 1200 bytes of UDP payload** per QUIC v1, padded as needed.
- **Handshake:** key establishment phase; parts are encrypted and unreadable as plaintext HTTP.
- **1-RTT/short header:** post-setup application traffic; most contents are encrypted.
- **Retry:** server asks the client to prove reachability at its claimed address; never automatically treat Retry as an error.
- **Version Negotiation:** server advertises supported versions in certain cases; a negotiation step, not “UDP blocked.”
- **CONNECTION_CLOSE:** QUIC frame indicating transport or application termination; not a TCP RST.
- **Stateless reset:** mechanism used when an endpoint loses matching state; requires proper logs/decryption to verify rather than assuming any odd UDP packet is a stateless reset.

### 4.2. Connection IDs and NAT

QUIC uses Connection IDs (CIDs) to help preserve connection identity across network tuple shifts. However:

- CIDs **must not be used as user identifiers** or assumed fixed for every packet; endpoints can rotate CIDs.
- NAT rebinding or client network switches can change **source IP/port**. QUIC can continue the connection if path validation and policies permit.
- A middlebox pinning connections to the old 5-tuple may drop traffic after the tuple changes.
- Captures before and after NAT show different 5-tuples; rely on mapping logs and timelines.

Thus when diagnosing “switching Wi-Fi→LTE breaks HTTP/3,” log CIDs/connection states, before/after paths, source addresses, and `PATH_CHALLENGE`/`PATH_RESPONSE` logs if exposed by the stack—not just ping.

### 4.3. There Is No TCP SYN/ACK in QUIC

A common mistake is running:

```bash
ss -tn '( dport = :443 )'
```

seeing no TCP socket, and concluding “HTTP/3 isn't connected.” **HTTP/3 uses UDP**, so it has no TCP `ESTABLISHED` state. On Linux, inspect OS-level UDP sockets and processes with:

```bash
sudo ss -uanp
```

Yet an existing UDP socket **does not prove QUIC handshakes or HTTP requests succeeded**, because QUIC state lives inside user-space/libraries/application code.

## 5. QUIC Failure Modes to Distinguish

| Initial Observation | Hypothesis | Priority Test | Must Not Infer |
|---|---|---|---|
| Client sends QUIC Initial; no UDP response; HTTPS/TCP healthy | UDP dropped, broken return path, server not listening, or packet ignored | Client/server or pre/post-firewall captures, ACL logs, and QUIC listener | “Definitely firewall block” from client capture alone |
| Initial reaches server; server emits response yet client receives none | Return NAT/ACL/routing, packet loss, UDP state | Simultaneous two-ended captures, NAT session mappings | Server doesn't support QUIC |
| Initial reaches server; server sends no response | QUIC listener, anti-amplification, policy, server load/config, invalid packet | Server QUIC logs, packet size, TLS/ALPN, Retry | All client UDP is blocked |
| UDP response/Retry/Handshake seen yet fails to complete | Handshake/config/version/TLS, MTU, loss, timeout | QUIC connection logs, two-sided pcaps, TLS/cert config | Having any response means HTTP/3 works |
| HTTP/3 starts yet large uploads time out | Congestion/policing, PMTU, idle timeout, server/app | Compare sizes/loads, ICMP PTB, retry/loss/RTT, and gateway logs | DNS is the sole cause |
| Fails only under high concurrent connections | UDP rate limits, NAT port/state exhaustion, server capacity | Per-second counters, connection rate, and quota logs | UDP port is completely closed |
| First request fails after 30–60s idle | NAT/UDP state expiry, QUIC idle timeout, or stale connection pool | Idle timeline, CID/path, NAT/firewall logs, reconnect test | Every QUIC request fails |
| Only IPv6 fails while IPv4 QUIC is healthy | IPv6 route/ACL/PMTU or IPv6 endpoint | `curl -4/-6 --http3-only`, A/AAAA, routes | All UDP/443 is broken |
| HTTP/3 returns 4xx/5xx | QUIC transport successfully carried an app response | HTTP status/body/request ID logs | UDP blocking error |
| Browser never tries HTTP/3 | Not advertised, unsupported, or disabled by policy | Browser netlog/Alt-Svc/HTTPS RR/client features | UDP path was tested |

The same symptom (*timeout*) can have many causes. **Only boundary packets and logs pinpoint the source.**

## 6. Blocked UDP vs. Throttled UDP

### 6.1. Hard Block (DROP/REJECT)

With **DROP**, a firewall silently discards datagrams: the client may retransmit QUIC Initials multiple times, receive no reply, and time out. With **REJECT**, a device may emit ICMP Destination/Port Unreachable or an equivalent rejection. QUIC clients do not always surface ICMP errors clearly in application logs.

Some networks permit TCP/443 while blocking UDP/443; browsers then wait or fall back to HTTP/2. Many enterprise networks **intentionally** enforce this policy to inspect traffic through an HTTPS proxy; that can be an approved security control, not a misconfiguration.

**Record precisely:** which side blocked (client outbound, server inbound, return path), exact src/dst IP:port, protocol UDP, rule ID, counters, and timestamps.

### 6.2. Rate Limiting and Policing

UDP paths may not be completely blocked:

- A low-packet QUIC handshake succeeds; bulk traffic afterward loses many packets.
- Concurrent connections exceed a policer's **packets per second** or **bits per second**.
- Security appliances cap unvalidated UDP packet rates or NAT state creation.
- QoS/scheduling priorities drop UDP more readily during link congestion.
- Symptoms may appear only during peak hours or above a threshold.

**Throttling does not automatically equal “UDP is always slow.”** QUIC runs congestion control and reacts to loss; collect throughput, RTT, QUIC packet loss/retransmission, bandwidth, queues, drops, and traffic load to quantify impact.

### 6.3. Server Anti-Amplification Is Not a Firewall Policer

In QUIC, before validating a client's address, the server caps how much data it can send relative to bytes received (typically the **3× anti-amplification limit** in QUIC v1). If client Initial/Retry/Handshake packets drop or exchange sizes are unbalanced, the server may pause sending even while the client waits.

Do not confuse this with network UDP rate limiting. Check server QUIC state, address validation/Retry, and bytes received/sent; correlate with captures rather than measuring one direction.

### 6.4. `nc -u` Cannot Identify Policing

A “successful” UDP send API call only reflects local kernel acceptance; it does not prove datagrams reached the QUIC application. Never use `nc -u -z` or UDP port-scan tools to justify changing firewall rules. Use real HTTP/3 requests and device counter evidence.

## 7. Path MTU and QUIC Initial Packets: A Special Symptom

### 7.1. Why Must Initial Be Large Enough?

QUIC v1 requires clients to send UDP datagrams containing Initial padded to **at least 1200 bytes of UDP payload** (when padding applies). That figure excludes IP/UDP headers and does not mean every subsequent QUIC packet must be 1200 bytes.

Common scenarios:

- Tunnel/VPN overhead reduces effective path MTU.
- Small packets (ICMP Echo or TCP SYN) pass while larger QUIC Initials drop/lose packets.
- A device blocks ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big, breaking Path MTU Discovery.
- Appliances/NAT/firewalls treat UDP fragmentation or large UDP packets differently from TCP.

**Do not conclude** path MTU is too small merely from an HTTP/3 error; the server might also lack QUIC or a firewall might drop UDP.

### 7.2. Distinguishing Traces

| Check | If MTU-Related | If All UDP Is Dropped |
|---|---|---|
| Client capture | QUIC Initial leaves host; may show retransmissions and large packets | Initial may still leave host |
| Capture past VPN hop | Large packets vanish at a boundary; small packets can pass | Nearly all UDP/443 dropped regardless of size |
| ICMP PTB/Frag Needed | May appear at the bottleneck hop, or be filtered | Likely unrelated |
| Varying QUIC data sizes | Some sizes pass while larger ones fail | No useful QUIC response at any size |
| Controlled path/tunnel switch | Behavior shifts with design MTU | Still fails if UDP policy blocks it |

Do not treat host-captured frame sizes as literal wire sizes: offloading, segmentation, tunnel encapsulation, and tap location alter displayed lengths. Capture on real interfaces/observation points and evaluate per-layer MTU.

### 7.3. Blocking All ICMP Is a Mistake

Path MTU Discovery relies on proper control messages, especially ICMPv6 Packet Too Big in IPv6. Dropping all ICMP for “security” can break application connectivity for large packets. Firewall rules should distinguish ICMP types/codes per network design rather than toggling everything based on ping.

## 8. NAT, Conntrack, and UDP Timeouts

### 8.1. Session-Based NAT and UDP Idle Timeouts

For UDP, firewalls/NATs typically maintain timed mappings or state tracking despite UDP lacking a TCP handshake. Mappings can expire faster than the application permits during idle gaps.

Simulated example:

```text
12:00:00 Client 10.20.4.18:53001 -> QUIC VIP:443
         NAT maps 198.51.100.25:41007 -> VIP:443
         QUIC connection established
12:00:30 No application traffic
12:00:45 NAT mapping expires per policy
12:00:50 Client sends 1-RTT QUIC packet
         NAT picks new mapping: 198.51.100.25:43009 -> VIP:443
         Server must handle/validate path change or fails if unsupported
12:00:55 Client request times out or opens a new connection
```

Packet observations show the client still emitting UDP, yet the server receives packets from a new source port. QUIC connection IDs and path validation can enable migration, though middleboxes or applications do not always keep the session alive.

### 8.2. UDP Session Pressure and Port Mapping Loss

With many clients behind large NATs (CGNAT or enterprise firewalls), state/port allocation limits can trigger failures strictly under high load. Collect:

- UDP sessions/conntrack entry counts, occupancy vs. capacity, and drop/eviction counters.
- Effective idle timeouts and pre/post-translation source/dest IP:port mappings.
- Rates of QUIC connection creation, timeouts, Retries, and path validation failures.
- Error distribution over time, subnets, client identities, and NAT devices.

Never lower state timeouts or raise session caps without device data and policy-owner review. Changes can affect security and resource capacity.

### 8.3. QUIC Connection IDs Do Not Solve Every Change

Connection IDs help preserve connection identity across tuple changes, yet:

- Servers may rotate CIDs rather than keeping one static CID throughout.
- Path migration depends on client/server logic, policies, validation, and network reachability.
- Some paths block return replies to the new tuple.
- If server connection state already expired, the client may need to reconnect.

Hence “CIDs exist, so QUIC must self-heal” overstates reality.

## 9. Observing QUIC Packets: Where to Capture and How to Read

### 9.1. Scoped Capture on Linux

Substitute the real interface (e.g., `enp1s0`) and verified IP:

```bash
# Observe UDP/443 and ICMP notices for illustrative destination.
# Cap at 100 packets; use -s 160 if only headers/triage are needed.
sudo tcpdump -ni enp1s0 -tttt -vv -s 160 -c 100 \
  'host 203.0.113.20 and (udp port 443 or icmp or icmp6)'

# Observe UDP lengths and IP:port directions with full packets if authorized
sudo tcpdump -ni enp1s0 -tttt -vv -c 80 \
  'host 203.0.113.20 and udp port 443'

# Inspect UDP sockets/processes; do not infer QUIC connection state from output alone
sudo ss -uanp
```

Because QUIC usually encrypts payloads, text-mode `tcpdump` **cannot read HTTP requests in plaintext**. For UDP datagrams coalescing multiple QUIC packets or encrypted connections, Wireshark/QUIC decoders help parse headers within limits.

With VPNs/tunnels, capture on both the **tunnel interface** and outer physical interface when permitted to see QUIC entering the tunnel, encapsulated packets, and where drops occur. Capturing only on physical Wi-Fi may show outer VPN UDP traffic rather than inner QUIC packets.

### 9.2. Two-Ended Matrix: Stronger Evidence Than One End

| Client Capture | Server/Gateway Capture | Interpretation |
|---|---|---|
| Client sends Initial, no reply | Server does not see Initial | Suspect path, firewall, NAT, wrong IP, or capture point |
| Client sends Initial, no reply | Server sees Initial, sends nothing | Suspect QUIC listener, config, validation, CPU/quota, or rejected packet |
| Client sends Initial, no reply | Server emits reply packet | Suspect return path/NAT/ACL/loss; check if reply reached boundary |
| Client sees Retry, sends new Initial, fails | Server logs token/validation error | Check Retry/cookie, source address, NAT/path, and policy |
| Both sides exchange UDP, HTTP/3 still fails | QUIC errors present in logs | Do not equate “UDP passes” with “HTTP/3 healthy”; check TLS/ALPN/HTTP |
| HTTP/3 works at low load, fails at high load | Policer/drop counters rise in exact window | Policing/congestion hypothesis supported, yet still verify server quotas |
| Fails only after idle | Mapping/tuple changed or state purged | Investigate NAT timeout and path migration/connection timeout |

Ensure clocks are synchronized or record skew. Across NAT/LBs, IPs/ports change; use mapping logs, timestamps, and QUIC CIDs **where appropriate** to match packets. Never declare root cause from a missing packet if the capture tool itself reported packet drops.

### 9.3. What Wireshark Can and Cannot See

Wireshark can identify many QUIC headers/packet types, versions, Connection IDs, packet lengths, directions, and timestamps; decryption depth depends on QUIC version, library, session secrets, and settings. Large portions of QUIC Handshake/1-RTT are encrypted.

When operators have **authorization on test clients/servers**, they can enable QUIC stack logging like qlog or capture TLS key material via supported mechanisms for authorized lab decryption. **Never capture keylogs/TLS secrets from live user or production sessions without a secure approved process.** Those secrets expose sensitive capture content; store, restrict, and purge strictly per policy.

Especially valuable metrics from endpoint telemetry/qlog:

- Handshake start/completion/failure stage and TLS/ALPN/error codes.
- QUIC packets sent/received/lost, RTT, PTO (Probe Timeout), ACK events, congestion window.
- Retry, Version Negotiation, transport errors, idle timeout.
- CID/path changes, NAT rebinding, path validation success/failure.
- HTTP/3 stream creation, response status, request ID, and completion time.

Note: QUIC **retransmits information in new packets** rather than resending the exact old packet number like TCP segment retransmission. Therefore, measure “QUIC packet loss” via endpoint QUIC ACK/loss detection rather than hunting for duplicate UDP payloads.

## 10. Tracing and Generic UDP Probes: Their Limits

### 10.1. Traceroute to UDP/443 Is Not a QUIC Handshake

Some tools send UDP probes with incrementing TTL/Hop Limit. However, traceroute packets **are not necessarily valid QUIC Initials**. They may hit port 443 yet receive different firewall/DPI treatment from real QUIC, or hash onto another path.

If a trace prints `* * *` at a hop, that merely means no Time Exceeded arrived within the window. Routers may rate-limit control-plane ICMP while forwarding QUIC normally. Never declare a router fault solely from asterisks.

### 10.2. Test-NetConnection -Port on Windows Tests TCP

```powershell
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
```

This tests **TCP**, not whether UDP/443/QUIC is permitted. On Windows, test HTTP/3 with an HTTP/3-capable `curl` build or browser diagnostics/valid QUIC client and record the exact protocol. `Get-NetUDPEndpoint` (if used) lists local UDP endpoints, not whether a QUIC server received requests.

### 10.3. `ping` Cannot Substitute for QUIC Testing Either

ICMP Echo can succeed while UDP/443 is blocked, or be blocked while QUIC works cleanly. Small ping packets also traverse paths where 1200-byte QUIC Initials or large datagrams hit MTU limits. Ping is a supplementary IP/RTT check, not HTTP/3 evidence.

### 10.4. Do Not Use Arbitrary UDP Packets to “Prove Port Open”

`nc -vzu`, empty datagrams, or UDP traceroute do not create a valid QUIC handshake. A QUIC server may ignore invalid datagrams by design, and firewalls may apply protocol-specific inspection rules. Conclusions must rest on **a valid QUIC client plus matching server/packet/log evidence**.

## 11. Eight-Step Diagnostic Workflow

### Step 1 — Lock Down Symptom and Blast Radius

Record precisely:

- URL/hostname, target IP, HTTP/3 vs. HTTP/2, status/error code, and timestamps.
- Client/OS/browser/curl version, interface, VPN/proxy, IPv4/IPv6, Wi-Fi/Ethernet network.
- Failure rate over N trials, timeouts, latency percentiles, and concurrent load.
- Affects all clients, one network, one subnet, one edge/CDN, or only after idle?
- Recent firewall, gateway, CDN, DNS, TLS/QUIC version, or deployment changes?

**Well-formed symptom:** “From corporate VPN between 10:10–10:15, 18/20 `curl --http3-only` requests to IP `203.0.113.20` timed out, while 20/20 `curl --http1.1` requests to the same IP/URL returned 200. On a control network, 20/20 HTTP/3 requests succeeded.” That beats “Internet is slow.”

### Step 2 — Verify a Genuine HTTP/3 Attempt Occurred

Check client HTTP/3 support, `Alt-Svc`/HTTPS DNS records, browser policies, and verbose output/netlogs; record the version actually selected. A client silently falling back without logging a QUIC attempt **does not prove UDP failed**.

### Step 3 — Standardize the Test

Use the exact same hostname, IP, port, address family, request, and timeframe when possible. Note proxies/VPNs. Run strict HTTP/3 and an HTTP/1.1/TCP control with bounded timeouts and trials; avoid trusting a single success to declare stability.

### Step 4 — Observe on the Client

Record whether QUIC Initial left the host, local UDP source port, target IP, and whether replies returned; check routes and endpoint firewall. If the client never emitted Initial, check the client itself, policies, DNS, proxy, and QUIC library before blaming mid-path firewalls.

### Step 5 — Observe at Destination and Intermediate Devices

Correlate client→server and server→client packets; identify NAT mappings; inspect ACL logs, policer counters, security inspection, drops, and state-table/idle timeouts. Match timestamps and 5-tuples/CIDs.

### Step 6 — Separate the Failure Stage

- **Never reaches server:** path/firewall/NAT.
- **Reaches server, no response:** server listener/policy/validation.
- **Retry/Handshake seen, does not finish:** TLS/ALPN/version, packet loss/MTU, QUIC timeout.
- **Handshake completes, HTTP errors:** HTTP/3 stream, auth, gateway/backend.
- **Fails under heavy load/peak hours:** congestion/policing/PMTU/capacity.
- **Fails after idle/network switch:** NAT timeout, CID/path migration, stale connection.

### Step 7 — Form Predictive Hypotheses and Controls

For example, H1 “firewall drops UDP/443”: predicts rule counters increment, Initial leaves client yet never reaches server; if the server receives everything and sends responses, H1 is falsified or incomplete. H2 “server lacks QUIC enabled”: predicts UDP packets reach the target host yet no listener/logs process them, and clients on other networks fail against the same endpoint. H3 “UDP policer”: predicts failures correlate with packet rate or load and drop counters cross thresholds.

### Step 8 — Verify After Remediation at the Right Layer

After the owning team approves policy/config/timeout/MTU fixes, rerun **strict HTTP/3**, TCP controls, response body/status checks, retry/latency/p99, packet loss, fallback rates, and multiple client segments. Never treat “ping works” or “HTTP/2 still returns 200” as confirmation that HTTP/3 is fixed.

## 12. Practice Case A: UDP/443 Blocked by Policy, HTTPS/TCP Healthy

### 12.1. Description and Observations

An organization's outbound firewall allows HTTPS over TCP/443 yet deliberately blocks UDP/443. Users report browsers pause for a few seconds before loading pages successfully. On an HTTP/3-capable test client:

```text
10:00:00 curl --http3-only https://api.example.test/health
         -> QUIC connection timeout
10:00:20 curl --http1.1 https://api.example.test/health
         -> 200 OK, TLS verified, total 0.18 s

Client capture:
  QUIC Initial UDP/443 sent several times, no UDP response

Firewall:
  Rule OUT-UDP443-DROP; hit counter increased
  Source 10.20.4.18, destination 203.0.113.20, UDP/443
  Matching timestamps with client attempts

Server-side capture:
  no matching QUIC Initial
```

### 12.2. Tiered Conclusions

- **Proven:** UDP/443 was dropped by the firewall on the tested path; TCP/443 HTTPS continues working.
- **Unproven:** QUIC server is faulty or all users are equally affected.
- **Application impact:** strict HTTP/3 fails; browsers may fall back to TCP/HTTP/2, though wait times and behavior vary by browser/config.
- **Action:** confirm whether organizational policy permits QUIC. If blocking is intentional, tune client/monitoring policies and evaluate fallback impact; never open UDP/443 without authorization and security review.

### 12.3. Key Control Check

Test the same client and origin over an authorized network where UDP/443 is permitted. If HTTP/3 succeeds on the control network, the path/policy difference hypothesis strengthens. However, CDNs may assign a different endpoint; record remote IPs and timestamps.

## 13. Practice Case B: QUIC Initial Reaches Server, Handshake Fails to Finish

### 13.1. Simulated Data

```text
Client:
  UDP Initial -> 203.0.113.20:443 (payload >= 1200 B)
  Received server Initial / Handshake packets
  Received Retry at one attempt
  QUIC handshake deadline exceeded, no HTTP/3 response

Server:
  QUIC listener running
  Received Initial, emitted Retry/Handshake
  Logs: TLS ALPN mismatch or transport handshake error
Firewall:
  no UDP drop counters in observed window
```

### 13.2. Analysis

Initial packets and replies traversed the UDP path in the observed runs, so the evidence **conflicts with** “UDP/443 is completely blocked.” Investigate handshake details: QUIC version, ALPN `h3`, TLS certificates/SNI, client policies, Retry/address validation, and server logs. Receiving a Retry is valid QUIC behavior and not itself a fault; failure occurred when subsequent steps failed to complete.

If server logs report an ALPN mismatch, the fault likely lies in **client/server configuration**, not a UDP ACL. Still verify the log entry matches the exact connection/CID/source IP and timestamp. Never disable TLS certificate validation to make a test “succeed.”

## 14. Practice Case C: HTTP/3 Succeeds Under Low Load, Fails at Peak Hours

### 14.1. Context

The corporate network slows down only around 14:00–15:00. Same URL, IP, and client:

| Time Window | HTTP/3 Success | HTTP/1.1 Success | UDP Policer Drops | QUIC Loss/RTT |
|---|---:|---:|---:|---|
| 09:00–09:10 | 100/100 | 100/100 | 0 delta | Low and stable |
| 14:10–14:20 | 61/100 | 99/100 | +18,400 packets | QUIC loss/PTO and RTT spike |
| 18:00–18:10 | 100/100 | 100/100 | 0 delta | Returned to baseline |

*All figures are simulated.* A sharply rising drop counter **alongside** rising HTTP/3 loss in the exact window supports UDP throttling, yet you still must confirm the policer targets the exact flow.

### 14.2. Discriminating Checks

1. Read rule ID, QoS class, and drop counters per source/destination/UDP port; correlate with peak timing.
2. Record QUIC connections/packets per second and aggregate throughput; check whether the policer threshold is bps or pps.
3. Check link utilization, queue congestion, and firewall/server CPU; avoid blaming every UDP drop on rate limiting.
4. Observe a control client outside the policer under authorized conditions against the same endpoint/IP.
5. If a policy adjustment is approved, verify SLOs, security impact, and traffic fairness rather than blindly “raising bandwidth.”

**Scoped conclusion:** HTTP/3 failure rate correlates with observed policer UDP drops, supporting the throttling hypothesis. Verify exact rule/flow matching and exclude server overload or general congestion before finalizing root cause.

## 15. Practice Case D: VPN Shrinks MTU While TCP/HTTPS Runs Relatively Well

### 15.1. Context

A laptop uses an overlay VPN. Outside the VPN, HTTP/3 is fast; on the VPN, QUIC Initial starts yet large requests fail. HTTP/1.1/TCP continues running because TCP MSS negotiation and PMTU handling behave differently on that path.

Illustrative trace:

```text
Underlay interface MTU: 1500
VPN tunnel effective MTU: 1280 (example)
Client QUIC Initial UDP payload: >=1200 bytes
Additional tunnel/outer headers reduce available path size
At gateway: ICMPv4 Fragmentation Needed generated for some packets
At upstream ACL: relevant ICMP error blocked
HTTP/3: retries/timeouts for larger datagrams
```

Do not conclude from the single number §1280§ that Initial is definitely too big: account for **exact IP family, UDP/IP/tunnel headers, encapsulation point, per-hop MTU**, and traffic direction. A 1200-byte UDP payload plus IP/UDP headers differs in total size between IPv4 and IPv6.

### 15.2. Isolation Workflow

- Capture client→VPN and post-VPN traffic; compare datagram sizes, sources/destinations, and which boundary drops packets.
- Record ICMP PTB/Frag Needed at the exact hop and its return path to the source.
- Test size-appropriate payloads without UDP flooding or arbitrary production MTU changes.
- Compare QUIC packet loss/PTO, HTTP/3 failures, TCP MSS, and off-VPN behavior **strictly within authorized bounds**.
- If PMTU blackholing is confirmed, propose ICMP policy fixes for exact types/codes or tunnel/MTU adjustments per design; re-verify end-to-end.

**Conclusion:** failure may stem from datagram size/path MTU incompatibility with blocked ICMP notices rather than “UDP is always blocked.” Confirming this requires size-dependent loss and boundary evidence.

## 16. Practice Case E: Failures When Reusing a QUIC Connection After Idle

### 16.1. Simulated Context

An app holds an HTTP/3 connection idle for 90 seconds; firewall NAT UDP state idle timeout is 45 seconds. The first request after idle occasionally times out, while a retry on a fresh connection succeeds.

Timeline:

```text
11:00:00 QUIC handshake completes, HTTP/3 response 200
11:00:45 NAT UDP mapping deleted by idle policy
11:01:20 Client sends data on old connection
         NAT allocates new source port or drops by policy
11:01:21 Server sees source tuple change or receives no packet
11:01:25 Client times out; opens new QUIC connection
11:01:26 Retried request receives 200
```

**Note:** QUIC supports connection IDs/path migration, yet does not automatically guarantee recovery across every NAT/server setup. Do not assume the server keeps connections alive for 90 seconds either.

### 16.2. Discriminating Checks

1. Compare idle durations across healthy vs. failing runs: 10, 30, 60, 90 seconds in an **authorized test environment**.
2. Inspect QUIC server/client idle timeouts and keepalive/heartbeat policies if configured.
3. Compare NAT source IP/port mappings before and after 45 seconds; inspect CIDs and path validation events.
4. Check whether the server receives post-idle datagrams, sends responses, or emits stateless resets.
5. Separate stale connection pools from HTTP/3 server errors by testing a **new connection** after idle.

**Scoped conclusion:** mismatch between NAT UDP state timeout and QUIC connection lifecycle is a supported hypothesis if timelines/counters align. Do not arbitrarily lengthen all firewall timeouts; balance capacity/security and verify the new path.

## 17. Practice Case F: IPv6 QUIC Fails While IPv4 QUIC Works

### 17.1. Context

The hostname has records:

```text
api.example.test. IN A     203.0.113.20
api.example.test. IN AAAA  2001:db8:20::20
```

The client has IPv4/IPv6. Browsers sometimes prefer IPv6 and QUIC fails, while forcing IPv4 succeeds.

### 17.2. Tests

```bash
# Verify A/AAAA from the responsible resolver
dig api.example.test A +time=2 +tries=1
dig api.example.test AAAA +time=2 +tries=1

# Record routes per actual address
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:20::20

# Test HTTP/3 per address family; identical URL and timeout
curl -4 --http3-only -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health

curl -6 --http3-only -v --connect-timeout 5 --max-time 20 \
  https://api.example.test/health
```

If IPv4 HTTP/3 succeeds, IPv6 HTTP/3 times out, and the IPv6 server/edge sees no Initial, investigate IPv6 routing/ACL/PMTU/endpoint. If both reach the server yet only IPv6 fails TLS/QUIC, inspect per-listener/virtual-host config.

**Do not state** “UDP/443 is blocked across the entire network” when the issue is isolated to IPv6 or one CDN address.

## 18. Practice Case G: HTTP/3 Not Advertised or Server-Side QUIC Disabled

### 18.1. Signs

- Browser loads the page via HTTP/2/TCP.
- No QUIC attempts appear in client logs.
- Server has no HTTP/3 listener or HTTP/3 config wasn't rolled out to one edge.
- TCP responses do not advertise `h3` (or client policy ignores HTTPS RRs with matching ALPN).

**Analysis:** The browser using HTTP/2 **does not mean UDP is blocked**. The client may not know HTTP/3 is available or may deliberately avoid it. Even if `curl --http3-only` fails, verify whether it failed in client/build, server UDP listener, or network path.

Discriminating checks: `curl -V`, endpoint config/logs, `Alt-Svc`/HTTPS RR, client/browser policy; capture packets if a QUIC attempt occurs. On an authorized server, check UDP port listeners, processes, and QUIC logs:

```bash
# Linux example on authorized endpoint server; socket doesn't prove
# every virtual host has h3 enabled
sudo ss -uanp | grep ':443'
```

If no listener appears on that host/namespace, check the edge/LB architecture before concluding; UDP/443 may terminate on another node. After approved configuration, confirm responses **actually negotiate HTTP/3** across multiple clients and edges, not just that the port is bound.

## 19. Common Mistakes When Isolating QUIC

| Hasty Inference | Problem | How to Verify |
|---|---|---|
| “HTTPS works, so UDP/443 must be open” | HTTP/1.1 and HTTP/2 usually run on TCP/443 | Force `--http3-only`, inspect protocol/IP |
| “Ping works, so QUIC is clear” | ICMP is not QUIC/UDP | Run valid HTTP/3 requests and captures |
| “`nc -u -z` says success, so QUIC server is healthy” | UDP has no handshake; no app response checked | Verify QUIC handshake and HTTP/3 status |
| “No QUIC packets from browser means UDP is blocked” | Client may skip trying due to Alt-Svc/DoH/features/policy | Check browser netlog, server advertisements, and client capability |
| “Receiving Retry means QUIC failed” | Retry can be a valid anti-spoofing step | Check subsequent Initial progress and handshake result |
| “Two-way UDP/443 packets mean HTTP/3 will succeed” | TLS/ALPN/transport/HTTP3 streams can still fail | Inspect QUIC/qlog, TLS logs, and HTTP responses |
| “TCP/443 and UDP/443 share the same route” | ECMP/NAT/firewall policies can differ by protocol | Check routes/logs/captures per flow |
| “UDP throttled = UDP completely blocked” | Policer may drop only above load/pps thresholds | Check counter deltas and vary load/time |
| “Initial is 1200 bytes so all QUIC UDP datagrams are >=1200” | Size constraint applies to Initial per QUIC version | Check actual packet types/sizes |
| “CID stays identical during roaming” | CIDs can rotate; migration is conditional | Correlate CID/path events and NAT mappings |
| “Browser loaded page means h3 was used” | Silent fallback to HTTP/2/TCP may occur | Verify negotiated HTTP version |
| “No UDP reply at client proves server sent nothing” | May be lost on return path, NAT, or wrong capture | Capture at server and before/after middleboxes |
| “UDP packet loss uses TCP retransmission” | QUIC has its own ACK/loss detection | Read qlog/QUIC metrics, not SYN/ACK |
| “Opening UDP/443 for everyone is the standard fix” | May violate security policy or miss TLS/MTU/server bugs | Confirm root cause, owner, and operational requirements |

## 20. Sample Incident Report

```text
Incident: HTTP/3 unavailable on corporate VPN
Window: 2026-12-08T10:10:00+07:00 - 10:15:00+07:00
Client: laptop-17 | source 10.20.4.18 | VPN enabled
Target URL: https://api.example.test/health
Resolved endpoint: 203.0.113.20 (IPv4)
Proxy: none for these direct tests (validated)
Client HTTP/3 support: curl -V showed HTTP3 feature
Strict HTTP/3 test: 18/20 timed out, no valid HTTP response
HTTP/1.1/TCP control: 20/20 HTTP 200, TLS verified
Client capture: QUIC Initial UDP to 203.0.113.20:443 observed
Firewall log: UDP/443 DROP rule hit for matching source/dest/time
Server capture: no corresponding Initial in same window
Observation: QUIC Initial did not reach server at recorded interface
Confirmed: UDP/443 was dropped by matching firewall policy in this path
Not proven: every user/edge fails, or backend application is unhealthy
Owner/next action: network security reviews intended QUIC policy;
                   if approved, adjust at source and retest strict HTTP/3
Post-change checks: HTTP version=3, response body/status, p95 latency,
                    error rate, VPN and non-VPN controls over multiple runs
```

This is **simulated data**. In a real incident, record metric sources, tool versions, trial counts, packet counts, capture filters, IP:port/NAT mappings, clock skew, DNS/route results, and request IDs. When citing a “blocking rule,” require **logs/counters matching the exact flow**, never blaming a rule from a timeout alone.

## 21. Applied Exercises With Answers

### Exercise 1 — HTTPS 200 Yet QUIC Fails

`curl --http1.1` returns 200; `curl --http3-only` times out. ICMP Echo replies.

**Question:** Has a firewall blocking UDP been proven?

**Answer:** No. You proved HTTP over TCP works and strict HTTP/3 failed in that test. Verify client HTTP/3 support, server endpoint/port, whether QUIC Initial leaves the host and reaches the server, firewall logs, TLS/ALPN, and network path.

### Exercise 2 — Client curl Lacks HTTP/3 Support

`curl -V` does not list HTTP3; running `--http3-only` reports unsupported option/feature.

**Question:** What does this indicate?

**Answer:** This is a client/tool limitation, **not** a measurement of the UDP path. Use an HTTP/3-capable build or authorized dedicated client and verify the selected protocol.

### Exercise 3 — UDP/443 Has Initials With No Reply

Client capture shows 5 Initial sends. Server capture on the right interface/window sees no packets, and firewall counters for that exact flow rise.

**Answer:** Strong evidence packets are dropped before the server; if firewall logs show a DROP rule matching tuple/time, you have grounds to attribute it to that policy. Still verify capture loss, NAT mapping, and clocks.

### Exercise 4 — Server Receives QUIC Initial and Replies With Retry

Server returns Retry, client sends a fresh Initial, handshake finishes, and HTTP/3 returns 200.

**Answer:** Retry is a valid step, not an error; the HTTP/3 connection succeeded. Do not adjust firewall rules because you saw a Retry packet.

### Exercise 5 — Rate Limit or Block?

At low load HTTP/3 works; at peak hours timeouts rise while UDP policer drop counters climb per second. TCP/443 still runs.

**Answer:** Traffic throttling/UDP policy is supported rather than a full block. Tie counters to the exact class/flow, compare pps/bps, appliance load, QUIC loss/PTO, and control clients before changing rules.

### Exercise 6 — IPv4 QUIC Healthy, IPv6 QUIC Fails

`curl -4 --http3-only` returns 200; `curl -6 --http3-only` times out while AAAA resolves.

**Answer:** Isolate to IPv6 routing/ACL/MTU/endpoint or IPv6 QUIC listener; do not claim UDP/443 is blocked for all IPs. Use `ip -6 route get` and two-sided IPv6 captures.

### Exercise 7 — 1200-Byte Packet

A QUIC Initial with ~1200-byte UDP payload fails across a tunnel, while small pings succeed.

**Answer:** Check effective MTU, VPN overhead, fragmentation/ICMP PTB, packet drop point, and UDP policy. Never conclude MTU from small pings and a single Initial timeout; also never confuse 1200-byte UDP payload with full IP packet length.

### Exercise 8 — Fails After 60 Seconds Idle

Initial HTTP/3 works; after 60 seconds idle the next request fails; NAT UDP timeout is 40 seconds.

**Answer:** Hypotheses include NAT state expiry / QUIC migration / idle policy mismatch. Record before/after tuples/CIDs, NAT mappings, path validation, connection idle timeout, and compare new vs. reused connections.

### Exercise 9 — HTTP/3 Returns HTTP 503

`curl --http3-only` shows HTTP version 3 and status 503 with a request ID.

**Answer:** HTTP/3/QUIC worked well enough to deliver an HTTP response; investigate gateway/upstream/application and the request ID rather than blaming a total UDP block. Intermittent transport errors could still happen on other requests, though none were shown here.

### Exercise 10 — UDP Traceroute Prints Many Asterisks

UDP traceroute to port 443 prints `* * *` across several hops, yet `curl --http3-only` returns HTTP 200.

**Answer:** Traceroute probes aren't necessarily QUIC, and routers may rate-limit Time Exceeded. HTTP/3 success proves the QUIC path worked for that test; do not treat asterisks as a broken link.

### Exercise 11 — DNS Picks Different IPs Across Two Runs

`curl --http3-only` hits a different CDN IP than `curl --http1.1`; only HTTP/3 fails.

**Answer:** Transport wasn't compared apples-to-apples; it may be a different edge. Record resolved/remote IPs, DNS A/AAAA/HTTPS, region, and CDN, then test the exact same IP with `--resolve` on a direct path if permitted and certificates match.

### Exercise 12 — UDP Reaches Server While HTTPS/TCP Works

Server capture shows Initial and Handshake packets; server logs record TLS/ALPN error and HTTP/3 fails to form.

**Answer:** The UDP path had at least two-way traffic in that phase, so “complete UDP drop” does not fit. Investigate QUIC/TLS configuration, SNI, ALPN, version, cert/trust, and exact connection logs; do not blindly open firewall rules.

## 22. QUIC/HTTP/3 Isolation Checklist

- [ ] Recorded measurable symptoms: URL, source/dest IP, UDP/TCP ports, timestamps, attempt count, timeouts, and user impact.
- [ ] Verified client and server support HTTP/3; browser/curl **actually attempted QUIC** rather than only seeing `h3` advertised.
- [ ] Ran HTTPS/TCP control and **strict HTTP/3** test against same URL/IP where appropriate.
- [ ] Documented DNS A/AAAA/HTTPS/`Alt-Svc`, proxy, VPN, and actual remote IP selected.
- [ ] Separated IPv4/IPv6, interfaces, NAT/ECMP, and distinct network paths.
- [ ] Confirmed client QUIC Initial, whether server received it, and recorded Retry/Handshake replies if present.
- [ ] Avoided using `nc -u`, ping, or traceroute as proof HTTP/3 works.
- [ ] When suspecting blocked UDP, collected logs/counters/captures **at the exact boundary** and checked return path.
- [ ] When suspecting throttling, collected pps/bps metrics, queue/drops, QUIC loss/PTO, and load/time correlations.
- [ ] When suspecting MTU, checked datagram sizes, tunnel overhead, ICMP PTB, and offloading/capture location.
- [ ] When suspecting idle/NAT, checked idle duration, state mappings, source port/CID/path validation, and fresh-connection tests.
- [ ] When QUIC handshake succeeded yet HTTP failed, checked TLS/ALPN, HTTP status, stream/request IDs, and backend logs.
- [ ] Collected packets/keylogs/qlog only under authorization; omitted secrets and sensitive user payloads from open reports.
- [ ] After approved changes, re-measured real HTTP/3, HTTPS/TCP controls, fallback rate, quality, and SLOs.

**Conclusion:** A successful HTTPS connection does not prove QUIC/HTTP/3 is running; a sent UDP packet does not prove a QUIC handshake succeeded. To separate **blocked** UDP from **throttled** UDP, MTU, NAT timeouts, or QUIC/TLS/server issues, **enforce the exact test protocol, hold comparison variables constant, inspect packets at both ends, cross-reference counters/logs, and verify application responses**. That discipline fixes the true failing boundary rather than altering configurations by guesswork.
