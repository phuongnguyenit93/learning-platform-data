# Distinguishing Echo Replies from TCP or UDP Service Usability

A host replying to `ping` does not mean HTTPS on port 443 is working. Conversely, `ping` reporting 100% packet loss does not prove a TCP or UDP application is unusable. Standard `ping` tests **ICMP Echo Request/Echo Reply**; TCP relies on connection handshakes and port states, while UDP typically must be tested using **requests and replies of the actual application protocol**. Treating these checks as equivalent often leads engineers to tweak firewalls, DNS, or restart services based on guesswork.

This lesson belongs to the **ICMP and Path** chapter of the `NETWORK_TROUBLESHOOTING` module. The objective is to build a diagnostic approach that correlates symptoms, impact scope, IP/routing, ICMP, TCP, UDP, TLS, and HTTP, using logs, timing metrics, and packet captures to pinpoint the exact failure boundary.

After completing this lesson, you will be able to:

- Explain what ICMP Echo proves and what it **does not** prove about IPs, ports, and applications.
- Distinguish ICMP Echo, ICMP Destination Unreachable, ICMP Time Exceeded, and Packet Too Big from TCP/UDP responses.
- Choose the right test for TCP and UDP services, understanding the limits of `nc`, `ping`, `traceroute`, `Test-NetConnection`, `dig`, and `curl`.
- Use an evidence matrix to distinguish link issues, ACL/firewall rules, missing listeners, TLS, DNS, application servers, and proxies.
- Read ICMP, traceroute, and packet captures in context, avoiding blaming a hop simply because `*` appears.
- Write an evidence log with timestamps, source/destination, protocol, port, traffic direction, and what remains unproven.

> **Convention:** The IPs `203.0.113.20` and `198.51.100.25` belong to documentation ranges; `10.20.4.18` and `10.20.0.53` are hypothetical private IPs. Hostnames `api.example.test` and `dns.example.test` are illustrative and not intended as real endpoints to access. Replace them with endpoints you are authorized to test in your environment.

## 1. First: What Does "Reaching the Host" Mean?

Picture a client calling an API through a gateway:

```text
Application on client 10.20.4.18
    |
    |  Name lookup: api.example.test -> 203.0.113.20
    v
Client OS + routing + firewall
    |
    |  IP packets (protocol may be ICMP / TCP / UDP)
    v
Gateway / firewall / NAT / network path
    |
    v
203.0.113.20
    |-- Handles ICMP Echo?     -> ICMP Echo Reply or silence
    |-- TCP/443 has listener?  -> SYN-ACK / RST / no response
    |-- UDP/53 has service?    -> DNS response / ICMP error / silence
    +-- HTTPS works properly?  -> TLS then HTTP response or error
```

These flows can be governed by **different policies** on the exact same IP:

- A firewall may allow ICMP Echo through while blocking TCP/443 or UDP/53.
- A device may block ICMP Echo to reduce load or per security policy while still serving HTTPS.
- An IP address may belong to a load balancer: ICMP is answered by the load balancer itself, whereas TCP is forwarded to a separate backend.
- In anycast, NAT, proxy, or multi-IP setups, hostname-based tests and IP-based tests may reach different endpoints.
- An application service may be unhealthy even though the TCP port is open and ICMP works.

Therefore, keep these propositions separate:

1. **DNS answer exists:** a name resolution mechanism returned an address.
2. **ICMP Echo Reply received:** an entity along the probed path generated/sent an Echo reply that reached the source.
3. **TCP handshake succeeded:** a TCP connection was established to IP:port under the test conditions.
4. **Valid UDP response received:** the UDP service/protocol returned data matching the request.
5. **TLS/HTTP or business transaction succeeded:** the upper-layer service worked for the specific tested request.

These propositions **do not imply one another** without their respective measurements.

## 2. How Does ICMP Echo Work?

### 2.1. Echo Request and Echo Reply

In IPv4, `ping` typically sends **ICMP Echo Request (type 8, code 0)**; the destination may return **Echo Reply (type 0, code 0)**. In IPv6, Echo Request is ICMPv6 **type 128** and Echo Reply is **type 129**. ICMP does not use TCP/UDP ports for these two Echo messages.

One measurement cycle:

```text
Client                                Target IP
  |-- ICMP Echo Request, id=X, seq=17 -->|
  |<-- ICMP Echo Reply, id=X, seq=17 ----|
        RTT = receive timestamp - send timestamp
```

`ping` can display round-trip time (RTT), packets sent/received, sample reply-loss percentage, and the returning packet's TTL/Hop Limit. **ICMP RTT is the latency of the ICMP test**, not TCP setup time, TLS handshake duration, or HTTP response time.

### 2.2. What Does an ICMP Echo Reply Prove?

If the reply matches the probe and the path is not spoofed, you can state:

- The sender transmitted an ICMP Echo Request for the corresponding destination.
- An entity on the IP path processed and answered Echo; the reply returned to the source within the timeout.
- At the time of the test, network rules allowed **this ICMP traffic sample** to operate.
- RTT/loss can be estimated for the **probes sent** within that sampling window.

**You must not conclude** from an Echo Reply that:

- TCP/443, TCP/22, or UDP/53 is open.
- The application is running, a listener is accepting connections, or a database can serve queries.
- The TLS certificate is valid, the domain matches, or HTTP returns 200.
- The network has zero packet loss across all packet sizes and all traffic types.
- IPv4 connectivity is equivalent to IPv6, or TCP/UDP takes the same route/intermediate devices.

Even if `ping -c 10` receives 10/10 packets, that is still a small sample; intermittent faults or per-port policies can still exist.

### 2.3. Ping Failure: Do Not Conclude the Host Is Dead

When no Echo Reply arrives, the possibilities include:

- The host, an intermediate device, or the target network blocks ICMP Echo by policy.
- Echo Requests do not reach the destination due to routing, NAT, ACL, or link issues.
- Echo Replies do not return due to asymmetric routing, return-path ACLs, or loss.
- A device rate-limits ICMP replies, prioritizing traffic forwarding over the control plane.
- The host is temporarily overloaded, sleeping, configured not to reply, or the target does not actually exist.
- DNS selected a different IP than the one used by the application (when pinging by hostname).

**Accurate reporting:** write "No Echo Reply received for N probes during window T"—never write "the server is definitely down" from this test alone.

## 3. Other ICMP Types: How Are Network Errors Reported?

ICMP is not limited to Echo. It also carries control information and IP error notifications. Key codes:

| Message Type | IPv4/IPv6 | Diagnostic Meaning | Avoid Over-Inferring |
|---|---|---|---|
| Echo Request/Reply | ICMPv4 8/0; ICMPv6 128/129 | Tests a sample of ICMP request/reply to an IP | Does not reflect service port state |
| Destination Unreachable | ICMPv4 type 3 with various codes | An entity reports inability to forward/deliver the packet under specific conditions | Does not automatically mean all services or networks are down |
| Port Unreachable | ICMPv4 type 3/code 3; ICMPv6 Destination Unreachable code 4 | Common when a UDP datagram hits a port with no listener, if policy allows replying | Does not guarantee the target app generated it; middleboxes can also emit errors |
| Time Exceeded | ICMPv4 type 11; ICMPv6 type 3 | Hop Limit/TTL expired before reaching target, or other code-specific cases | A hop not sending Time Exceeded does not prove it does not forward |
| Fragmentation Needed / Packet Too Big | ICMPv4 type 3/code 4; ICMPv6 type 2 | Related to Path MTU Discovery; packet too large for next hop | Cannot treat this ICMP as "mere noise" and block it arbitrarily |
| Parameter Problem | Corresponding ICMP types | IP packet header field caused a processing error | Check contents and origin rather than blaming the server immediately |

**ICMPv6 is especially critical.** Beyond Echo and path errors, ICMPv6 serves Neighbor Discovery, Router Advertisement, and other essential mechanisms. Blocking all ICMPv6 can make IPv6 unstable or completely non-functional. Likewise, blocking "Packet Too Big" messages can break Path MTU Discovery even while small-packet pings still succeed.

### 3.1. Port Unreachable vs. Connection Refused

- For UDP, if there is no receiving socket and the device/host is permitted to report errors, an ICMP **Port Unreachable** may be returned.
- For TCP, if a SYN reaches the destination and there is no listener, the system typically responds with **TCP RST** (or an intermediate device may reject per policy). Users may see `Connection refused`.
- If the SYN or response is **silently dropped**, the TCP test usually times out.
- These responses indicate different things. Do not label every failure as "ICMP blocked."

A firewall can be configured to **REJECT** by sending RST/ICMP errors, or **DROP** silently. RSTs and ICMP errors do not necessarily originate from the final application process; inspect logs and packet captures at the appropriate points.

## 4. TCP: Test the Actual Port and Connection Instead of Substituting Ping

### 4.1. How Does a TCP Handshake Differ from Echo?

A typical active TCP connection initiates in three steps:

```text
Client: 10.20.4.18:52348              Server: 203.0.113.20:443
      |-- SYN ------------------------------------->|
      |<------------------------------------- SYN-ACK|
      |-- ACK ------------------------------------->|
      |       TCP connection established            |
```

If an RST returns immediately after SYN, the connection was refused or reset by the host or an intervening device. If only SYN retransmissions are seen, the handshake has not completed; causes may lie anywhere between the endpoints or on the return path. Once `ESTABLISHED`, TLS and application checks are still required.

| TCP Test Outcome | Nearest Conclusion | Investigation Direction |
|---|---|---|
| TCP connect succeeds | TCP handshake to actual IP:port succeeded | Proceed to TLS/auth/application; measure latency and payload |
| Connection refused / RST | An entity refused/reset the connection | Listener, firewall REJECT, proxy/LB, correct IP/port |
| Timeout (SYN retries) | Handshake did not complete within timeout | Route, packet loss, ACL/drop, NAT, unresponsive server, return path |
| Network/Host unreachable | OS or network reports unreachable under specific conditions | IP/prefix, route, gateway, ICMP error, interface |
| TCP connects but HTTP 503/504 | Reached a component returning HTTP status | Gateway/upstream/backend/resources, request ID, and logs |
| TCP connects, TLS verify error | TLS verification or exchange failure at observed point | SNI, CA, hostname, cert chain/expiry, proxy/TLS termination |

### 4.2. Use the Right Port and Protocol

Linux/macOS examples with standard tools:

```bash
# Test TCP to IP:443 (does not test TLS)
nc -vz -w 3 203.0.113.20 443

# Compare TCP/22; this port's state is independent of 443
nc -vz -w 3 203.0.113.20 22

# View existing socket states on the Linux client
ss -nt '( dport = :443 )'
```

On Windows PowerShell:

```powershell
# Test-NetConnection -Port tests TCP (does not test UDP)
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed
```

`TcpTestSucceeded: True` confirms the TCP connect succeeded for that attempt, **not that HTTPS returns 200**. If a hostname is passed to this command, record the resolved IP because DNS A/AAAA may yield a different address than `ping`.

### 4.3. TCP Succeeds Yet TLS or HTTP Still Fails

Test the exact URL while keeping TLS verification enabled:

```bash
curl -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# Break down TCP/TLS/HTTP timing by cumulative milestones
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'remote=%{remote_ip} code=%{http_code} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.test/health
```

The timing variables from `curl -w` are **cumulative timestamps from the start of the request**, not independent per-phase durations. For instance, TLS time alone (assuming fresh TCP, no proxy) can be estimated as `time_appconnect - time_connect`. `code=000` means no valid HTTP status was received; read stderr to distinguish name resolution, TCP timeout, TLS errors, or overall timeout.

To verify the certificate and TLS SNI against the corresponding endpoint:

```bash
openssl s_client -connect 203.0.113.20:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error -brief </dev/null
```

When connecting by IP while the service resides on a virtual host, pass `-servername` and `-verify_hostname` accurately; the test host's trust store and OpenSSL version affect verification. This command **does not** issue an HTTP request, so TLS success still does not prove the application responds.

**Avoid:** `curl -k`/`--insecure` to force certificate acceptance; it alters security conditions and can mask real failures.

## 5. UDP: No TCP Handshake, Must Test with Service Protocol

### 5.1. Why Is "UDP Port Open" Hard to Prove?

UDP sends datagrams to an IP:port without requiring a three-way handshake. A process can call `connect()` on a UDP socket to set a default peer/receive relevant errors, but that **does not perform a TCP handshake or confirm a server is listening**.

Suppose a client sends a datagram to `10.20.0.53:53`:

```text
Client                              DNS server UDP/53
  |-- DNS Query (transaction ID=...) -->|
  |<-- DNS Response matching ID/query --|   (if service processes it and return path exists)
```

Possible outcomes:

1. Server receives the query and returns a valid DNS answer.
2. No socket is listening; host sends ICMP Port Unreachable.
3. Firewall drops the datagram or blocks the return path; client gets no response.
4. Server receives the query, but the application fails to process it, ignores it, or rate-limits it.
5. Packet reaches the port with invalid format/protocol; server **intentionally stays silent**.
6. Path MTU, fragmentation, or stateful firewall issues break only large datagrams.

Therefore, "UDP send succeeded" only means the program handed the datagram to its API; there is no guarantee the server received it.

### 5.2. Be Careful with `nc -u -z`

Some versions of `nc`/`netcat` support:

```bash
nc -vzu -w 3 10.20.0.53 53
```

However, `-u -z` behavior varies across implementations; some builds report "succeeded" simply when **no ICMP error was received**, rather than having received an application reply. Therefore, **do not use `nc`'s "UDP port open" message as final proof**. To diagnose DNS, send a real DNS query. For NTP, syslog, RADIUS, QUIC, and other protocols, use a client/check tailored to that protocol and its authentication policy.

### 5.3. UDP/53 DNS Service Example

`dig` uses UDP by default for standard queries unless configured otherwise; the commands below target an authorized DNS server:

```bash
# Query A record over UDP by default
dig @10.20.0.53 api.example.test A +time=2 +tries=1

# Force DNS over TCP/53 to create a comparison sample
dig +tcp @10.20.0.53 api.example.test A +time=2 +tries=1
```

Inspect the DNS response status, answer, `SERVER`, and query time. Even an `NXDOMAIN` or `SERVFAIL` reply is a **DNS response from the server**, unlike a timeout; it proves a degree of UDP/53 communication succeeded while pointing to a record or processing issue in context.

If UDP times out while TCP/53 responds:

- There is a protocol/transport difference between the two tests.
- Inspect UDP/53 ACLs, firewall state, DNS server UDP listener, load/rate-limits, packet size/fragmentation, and the return path.
- **You cannot conclude** which specific firewall blocks UDP without corresponding logs/captures.

If both UDP and TCP/53 succeed yet the application still reports "DNS failed," inspect the resolver the application **actually uses**, caches, hosts file, DoH/DoT, split DNS, VPN, and the queried name/type.

### 5.4. UDP/443 Service Example: QUIC/HTTP/3

A modern HTTPS service may serve HTTP/3 over QUIC/UDP 443 alongside HTTP/2 or HTTP/1.1 over TCP/443. These two paths can face different ACLs and quality levels.

If `curl` is built with HTTP/3 support and the service supports it:

```bash
# Use only if the curl build supports this flag and the server offers HTTP/3
curl --http3-only -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health

# Control test over HTTPS/TCP
curl --http1.1 -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health
```

Failure of `--http3-only` can stem from the QUIC/UDP path, server config, ALPN/certificate, or client capability; do not automatically infer "all UDP is blocked." `--http1.1` does not represent real traffic if the app uses HTTP/3. Clearly record both tests as **different protocols** and their respective outcomes.

### 5.5. Controlled UDP Throughput/Loss Measurement

In a test network with an approved measurement server, tools like `iperf3` can be used:

```bash
# Rate-limited, only when an authorized iperf3 server runs on the target IP
iperf3 -c 198.51.100.25 -u -b 1M -t 5
```

An `iperf3` session uses a TCP control connection to the server by default; if the control TCP connection is blocked, the UDP test may not start. Results report datagram loss/jitter per the tool's mechanism and do not replace application protocol checks. Avoid sending heavy loads or scanning UDP ports in production.

## 6. Comparison Matrix: ICMP, TCP, UDP, and Application

| Real-World Scenario | Ping Echo | TCP/443 Check | App-Level UDP Check | Valid Conclusion |
|---|---|---|---|---|
| ICMP blocked by policy, HTTPS healthy | Timeout | TCP connect succeeds | Depends on service | No ICMP Echo reply **does not** prove HTTPS is broken |
| Host alive, web service stopped | Echo Reply | RST/refused if no listener and unfiltered | Depends on service | IP reachability exists for Echo, but TCP/443 is not open |
| Firewall allows ICMP, drops TCP/443 | Echo Reply | Timeout/SYN retransmission | Depends on ACL | Issue specific to TCP path/policy or target; specific firewall not yet identified |
| Firewall drops Echo, drops UDP/53 | Timeout | TCP/443 may be healthy | DNS query timeout | Two different protocols have issues; inspect ACL/path |
| Ping and TCP good, HTTPS cert expired | Echo Reply | Connect succeeds | Not directly related | TLS error; does not prove IP failure |
| TCP/443 good, QUIC/UDP443 fails | Any | Connect succeeds | HTTP/3 test fails | Distinguish QUIC/UDP from HTTPS/TCP |
| UDP/53 returns NXDOMAIN, TCP/53 returns NXDOMAIN | May be any | TCP/443 may be any | Valid DNS response, name absent in view | Do not call this "DNS server down" |
| Both Echo and TCP time out | Timeout | Timeout | May be any | Suspect path/ACL/host, but target down is **not confirmed** |
| Echo Reply, TCP connect succeeds, HTTP 504 | Succeeds | Succeeds | Not needed | Gateway/upstream/app behind TCP; inspect 504 logs |

Any cell in this table is an **investigation lead**, not an automatic verdict. Probe counts, packet sizes, source/destination IPs, NAT, DNS, and timing can render two tests non-equivalent.

## 7. Linux and Windows Practice: Same Target, Multiple Layers

### 7.1. Linux: Ordered Command Sequence

```bash
# 1. Check name and IPs chosen by OS; do not skip DNS
getent ahosts api.example.test

# 2. Inspect intended route with exact IP and source IP
ip route get 203.0.113.20

# 3. ICMP Echo over IPv4, bounded count, numeric IP output
ping -4 -n -c 5 -W 2 203.0.113.20

# 4. TCP/443 with explicit timeout
nc -vz -w 3 203.0.113.20 443

# 5. TLS/HTTP with exact hostname, keeping cert verification enabled
curl -v --connect-timeout 3 --max-time 12 \
  https://api.example.test/health
```

On Linux, use `ping -6` for IPv6. Some `ping` and `nc` implementations differ in syntax; read the local binary's help rather than assuming flags work identically across every OS. If the endpoint resolves to multiple addresses, confirm `remote_ip` or `Trying` in `curl -v`.

### 7.2. Windows: Do Not Mistake Test-NetConnection for a UDP Test

```powershell
# 1. DNS and IP/gateway configuration
Resolve-DnsName api.example.test -Type A
Get-NetIPConfiguration

# 2. ICMP Echo: five probes, observed hostname/IP
ping -4 -n 5 203.0.113.20

# 3. TCP connectivity (NOT UDP)
Test-NetConnection 203.0.113.20 -Port 443 -InformationLevel Detailed

# 4. HTTPS/TLS/HTTP
curl.exe -v --connect-timeout 3 --max-time 12 https://api.example.test/health
```

`Test-NetConnection -Port` tests TCP; this syntax **does not verify a UDP service**. On Windows, to test DNS you can use `Resolve-DnsName` targeting a specific server and evaluate UDP/TCP per tool/version support, or use a dedicated DNS client. Even with other Windows/PowerShell cmdlets, ensure actual UDP protocol requests and responses are verified.

### 7.3. IPv4 and IPv6 Are Separate Tests

```bash
# Linux: test the same application across both address families
ping -4 -c 3 api.example.test
ping -6 -c 3 api.example.test

curl -4 -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/health

curl -6 -v --connect-timeout 3 --max-time 10 \
  https://api.example.test/health
```

If `ping -4` succeeds while `curl -6` times out, the tests **are not using the same address family**, so do not claim a contradiction. Check DNS A/AAAA, IPv6 routes, ICMPv6/IPv6 TCP firewall rules, and server capabilities.

## 8. Traceroute: What Do Hop Presence and Asterisks Tell Us?

`traceroute`/`tracert` discovers hops along a path by sending probes with incrementing TTL (IPv4) or Hop Limit (IPv6), then observing ICMP Time Exceeded or destination termination responses according to the method used.

```text
Probe TTL=1: Router A decrements TTL to 0 -> ICMP Time Exceeded
Probe TTL=2: Router B decrements TTL to 0 -> ICMP Time Exceeded
Probe TTL=3: Router C decrements TTL to 0 -> ICMP Time Exceeded
...
Probe reaches target: depending on probe type, gets Echo Reply, UDP Port Unreachable,
                      TCP SYN-ACK/RST, or another termination signal
```

**Traceroute tools do not necessarily use ICMP Echo.** On Linux, many `traceroute` builds default to UDP probes to high ports; `traceroute -I` typically uses ICMP Echo, while `traceroute -T -p 443` sends TCP SYN to the target port. Windows `tracert` traditionally uses ICMP Echo. Syntax depends on the implementation.

### 8.1. Illustrative Commands

Linux:

```bash
# ICMP Echo mode (if traceroute supports -I)
traceroute -n -I -m 20 -w 2 203.0.113.20

# TCP/443 probe (if traceroute supports -T)
traceroute -n -T -p 443 -m 20 -w 2 203.0.113.20

# Using tracepath as installed
tracepath 203.0.113.20
```

Windows:

```powershell
# ICMP Echo with numeric IP output and hop limit
tracert -d -h 20 203.0.113.20
```

Traceroute to an **IP** and traceroute to a **hostname** may take two different paths if DNS selects a different IP. To compare paths to a service, pin the destination address matching the application session and record the probe protocol/port.

### 8.2. Why a Hop Returning `* * *` Does Not Prove Failure at That Hop

An asterisk `*` only means the tool **received no corresponding response within the timeout**. A router may:

- Suppress sending ICMP Time Exceeded by policy.
- Rate-limit responses generated by the control plane.
- Have a busy ICMP response engine while still forwarding transit traffic.
- Send replies via a different return route that is filtered on the way back.
- Traverse ECMP/load balancing causing different router sequences per probe.

If downstream hops still reply and destination TCP/443 connects successfully, you must not blame the `*` hop for breaking the network. Even when asterisks begin at one hop and continue to the end, the cause may be **ICMP response policy or the probe protocol**; cross-check with real flows and captures/logs.

### 8.3. ICMP Traceroute May Differ from the Application's TCP/UDP Path

ECMP and load balancing can choose paths based on source/destination IP, protocol, and port. Consequently:

- ICMP probes may take a different path than TCP/443.
- High-port UDP probes may be blocked by ACLs while TCP/443 is permitted.
- Varying source ports across probes can change the hash, making traceroute appear to "jump hops."
- NAT/proxy/tunnel/VPN setups can make the path seen by the client differ from the upstream path.

Traceroute is evidence of **the path selected for the probe and the replies received**, not an immutable route map for all packets.

## 9. RTT, Packet Loss, and Misleading Numbers

### 9.1. Echo Reply Loss Rate Is Not Application Packet Loss Rate

If 20 Echo Requests are sent and 18 Echo Replies arrive:

```text
Echo reply loss estimate = (20 - 18) / 20 × 100% = 10%
```

This is the **rate of missing Echo Replies across 20 probes**, not directly equal to TCP segment loss, UDP datagram loss, or HTTP request failure rate. Small sample sizes, ICMP rate limits, destination CPU, and packet sizes all influence it.

TCP has retransmission and congestion control; some packet loss may be masked from the application as higher latency. UDP applications may or may not implement their own retries; Ping loss cannot accurately infer UDP packet loss without comparing captures/telemetry for the exact flow.

### 9.2. Router Delay Does Not Equal Forwarding Delay

A traceroute showing 300 ms RTT at an intermediate hop while later hops and the destination show 20 ms does not mean traffic experiences a "300 ms hop delay"; the router may answer/rate-limit ICMP slowly while forwarding transit packets quickly. Focus on **RTT to the destination** and sustained latency increases across subsequent hops, while still verifying with the application protocol.

### 9.3. Small Ping Packets vs. Large Application Protocols

A small Echo packet may pass while large TLS/HTTP responses or large UDP datagrams fail due to Path MTU, fragmentation, PMTUD, and device policies. Similarly, VLANs, tunnels, and VPNs alter the effective MTU.

To isolate this, collect ICMP Fragmentation Needed / ICMPv6 Packet Too Big messages and two-ended packet captures, comparing packet sizes and paths. **Do not block all ICMP** since certain control messages are vital for stable IP operation. MTU test flags (`ping -M do` on some Linux IPv4 builds) have OS-specific scopes/limits; use them only when you understand MTU and have authorization.

## 10. Hypothesis-Driven Test Matrix Template

Do not run every command and cherry-pick results that fit a hunch. For each hypothesis, ask: **if this hypothesis is true, what will points A and B observe?**

| Hypothesis | Testable Prediction | Measurement Points Needed | Falsifying Result |
|---|---|---|---|
| H1: Firewall blocks TCP/443 but allows ICMP | Echo replies; TCP SYN fails to complete or is rejected per rule | Client TCP trace, firewall log, server capture | TCP handshake to exact IP/port completes reliably |
| H2: Web server not listening on 443 | Host may answer Echo; no listener on server; TCP may RST | `ss -lntp`, service log, SYN/RST capture | Listener exists, TCP accepted; fault is in TLS/app |
| H3: DNS picks different IPs for ping and HTTPS | Remote IPs of the two commands differ, A/AAAA or cache differs | DNS A/AAAA, `curl -v`, `ping` output | Both use the exact same IP during the measurement window |
| H4: UDP/53 impacted while TCP/53 allowed | UDP `dig` times out; `dig +tcp` gets DNS response | Client/server capture, DNS log, ACL | UDP query/response actually succeeds |
| H5: Reverse proxy returns HTTP 504 due to upstream | Client TCP/TLS to proxy works; proxy logs upstream timeout | Request ID, gateway/access logs, backend trace | Client fails to connect to proxy even at TCP |
| H6: Host rate-limits Echo under high load | Echo shows loss, while TCP/HTTPS to same target stays healthy | OS/firewall counters, server logs, repeated app probes | TCP/HTTPS also degrades with same pattern due to path |
| H7: ICMP fails due to return-path route/ACL | No Echo received; SYN/UDP to same target may also drop | Two-sided capture, NAT route, firewall policy | Echo Reply completes round trip cleanly while client misreports/uses wrong sample |

**Critical condition:** Tests must match in **source IP/interface, destination IP, timestamp, route/VPN, and load level**. If ping hits one IP and `curl` hits a hostname resolving elsewhere, they cannot be compared directly.

## 11. Practice Case A: Ping Replies, HTTPS Times Out

### 11.1. Hypothetical Context

A Linux host in an office network reports:

```text
$ ping -n -c 4 203.0.113.20
4 packets transmitted, 4 received, 0% packet loss

$ nc -vz -w 3 203.0.113.20 443
nc: connect to 203.0.113.20 port 443 (tcp) timed out

$ curl -v --connect-timeout 3 https://api.example.test/health
* Trying 203.0.113.20:443...
* Connection timed out
```

**Initial assessment:** The target IP or an ICMP-responding entity answered Echo, yet the client failed to complete a TCP handshake to port 443 within the timeout. It is not yet known whether the issue lies in a firewall, routing, the server, a load balancer, or the return path.

### 11.2. Discriminating Tests

On the server/gateway (with authorization):

```bash
# Linux: check for a TCP listener on port 443
sudo ss -lntp '( sport = :443 )'

# Capture SYN/SYN-ACK/RST on the appropriate interface, small sample
sudo tcpdump -ni any -tttt -c 40 \
  'host 10.20.4.18 and tcp port 443'
```

On the client, during the same window:

```bash
sudo tcpdump -ni any -tttt -c 40 \
  'host 203.0.113.20 and tcp port 443'
```

If the client sends SYN, the server sees no SYN, and upstream firewall logs show a DROP rule matching timestamp/tuple, the evidence points ahead of the server. If the server receives SYN and sends SYN-ACK that the client never receives, inspect the return path/NAT. If the server receives SYN and returns RST due to no listener, that differs from a silent timeout. If TCP completes yet `curl` still fails, move to TLS and HTTP.

### 11.3. Scoped Conclusion

Do not write "server is online so firewall is definitely broken." Write: **ICMP Echo succeeded; TCP/443 handshake did not complete; need two-sided packet data and policy logs to pinpoint where SYN or SYN-ACK is dropped or rejected.**

## 12. Practice Case B: Ping 100% Loss, HTTP Returns 200

### 12.1. Hypothetical Context

```text
$ ping -n -c 5 203.0.113.20
5 packets transmitted, 0 received, 100% packet loss

$ nc -vz -w 3 203.0.113.20 443
Connection to 203.0.113.20 443 port [tcp/https] succeeded!

$ curl -v https://api.example.test/health
* Trying 203.0.113.20:443...
* SSL certificate verify ok
< HTTP/1.1 200 OK
```

Tool outputs and headers are **illustrative**.

### 12.2. Interpretation

- No Echo Reply returned to the client across five probes, yet TCP/443 and the HTTPS application worked during the test.
- **Do not treat the host as "down" or "network disconnected."**
- ICMP Echo may be filtered by policy, unanswered by the host, or lost/rate-limited; do not modify ICMP if security design intentionally blocks ping.
- If operations rely on ICMP monitoring, this is a **monitoring policy/method** mismatch to reconcile, not an HTTP service outage.

Further checks: inspect ICMP ACLs, policy logs, HTTPS responses across multiple attempts, and control hosts; do not alter firewall policy merely to turn ping green.

## 13. Practice Case C: DNS UDP/53 Fails, TCP/53 Succeeds

### 13.1. Symptoms

Client uses resolver `10.20.0.53`. UDP DNS query gets no response; forcing TCP succeeds:

```text
$ dig @10.20.0.53 api.example.test A +time=2 +tries=1
;; communications error to 10.20.0.53#53: timed out
;; no servers could be reached

$ dig +tcp @10.20.0.53 api.example.test A +time=2 +tries=1
;; ->>HEADER<<- opcode: QUERY, status: NOERROR
;; ANSWER SECTION:
api.example.test. 60 IN A 203.0.113.20
```

This is a hypothetical scenario; real output varies by `dig` version.

### 13.2. Why Ping Is Not Enough

If `ping 10.20.0.53` receives Echo Replies, that **does not verify UDP/53**. If ping times out, that also **does not replace the DNS query** showing TCP/53 returns records.

Hypotheses to distinguish:

- UDP/53 is dropped by an ACL/firewall on the forward or return path.
- The DNS daemon is not bound to UDP or has UDP processing issues while TCP works.
- Rate-limiting/overload or path MTU/fragmentation affects UDP.
- Client sends queries out the wrong interface/source IP while TCP uses another route.
- Server received and sent the UDP response, but the client did not receive it.

Verification tests: concurrent client and server captures on UDP/53, DNS server logs, ACL hit counters, and a known small DNS record query. If the server receives the query without sending a response, focus on the resolver/process/policy; if the server replies yet the client receives nothing, check the return path/NAT/filters. Do not declare "UDP port blocked" from a single timeout.

## 14. Practice Case D: Gateway Returns 504 Despite Healthy Ping and TCP

### 14.1. Context

Client calls `https://api.example.test/orders`. Results:

```text
ping gateway IP:                 Echo Reply
TCP connect to gateway:443:      success
TLS handshake and verification:  success
HTTP status:                     504 Gateway Timeout
Gateway request ID:              ex-504-21
Gateway error log:               upstream connect timeout to 10.20.8.14:8080
```

### 14.2. Interpreting the Failure Boundary

- Client→gateway **already** passed TCP and TLS; Echo provides no further insight into the 504 cause.
- 504 is an HTTP response generated by the gateway or an intermediary under specific behavior; inspect config/logs to see whether the timeout is on connect or read.
- The fault may lie on gateway→backend (route, firewall, listener, overloaded backend) or at a further upstream stage.
- Running `ping` against the backend from the client **does not substitute** for testing from the gateway to the backend on the exact protocol/port.

Authorized tests from the gateway:

```bash
nc -vz -w 3 10.20.8.14 8080
curl -v --connect-timeout 3 --max-time 10 \
  http://10.20.8.14:8080/health
```

If the backend uses virtual hosts, mTLS, or authentication, use an approved equivalent test; `curl` lacking headers or auth may respond differently from real requests. Correlate request IDs and application/backend logs before making changes.

## 15. Practice Case E: UDP/443 (HTTP/3) Fails While HTTPS/TCP Works

### 15.1. Symptoms

Users on a VPN report some browsers load pages slowly. With the same hostname/IP and valid conditions:

```text
ICMP Echo:                    no reply
curl --http1.1 https://...:   HTTP 200, TLS verified
curl --http3-only https://...: QUIC handshake timeout
```

### 15.2. Investigation Steps

- Verify whether browsers/clients actually use HTTP/3/QUIC, whether the server advertises support, and whether the `curl` build supports HTTP/3.
- Compare UDP/443 firewall policies, NAT state/idle timeouts, VPN loss/MTU, and two-sided UDP responses.
- Check certificate/ALPN/QUIC server settings and client fallback behavior.
- Do not assume "cannot ping" explains the QUIC timeout.
- Do not conclude all UDP on the network is blocked from one failing UDP/443 path.

If the service requires HTTP/3, the recovery criterion must be **real HTTP/3 requests succeeding**, not just TCP/443; if TCP fallback is an acceptable design, verify service quality and SLOs before closing the incident.

## 16. ICMP and Path MTU: Small Pings Succeed, Service Hangs

### 16.1. Failure Model

A tunnel/VPN has an effective MTU smaller than the physical path. Small Echo Requests succeed, and TCP connect to 443 succeeds because SYN/SYN-ACK packets are small; however, when transferring large payloads, a hop needs to report **Fragmentation Needed** (IPv4 with DF) or **ICMPv6 Packet Too Big**, and that message is blocked along the path. The result can be HTTPS hanging on large responses or large UDP datagrams never arriving.

```text
Small ping -----------> succeeds
TCP SYN --------------> SYN-ACK
TLS/HTTP request -----> may succeed
Large data packet ----> exceeds smaller hop MTU
Required ICMP error --> filtered / does not reach source
App waits / retries --> timeout
```

### 16.2. Controlled Testing

- Identify the flow's interface/tunnel/route and configured MTUs.
- Record packet sizes/DF flags, ICMP PTB/Fragmentation Needed messages, and TCP retransmissions.
- Compare the application with small vs. large payloads, keeping hostname/IP, source, destination, and protocol equivalent.
- Capture on both sides of the suspected boundary if authorized; account for offloading (TSO/GRO/LRO) when reading host-level packet sizes.
- Do not disable ICMP blocking system-wide or lower MTU broadly before confirming evidence and network design.

**Key takeaway:** Successful Echo and successful TCP handshake do not prove the path handles the packet/data sizes the application actually sends.

## 17. Using Packet Capture to Correlate All Three Flow Types

### 17.1. Choosing Observation Points and Filters

Linux examples with bounded packet counts and exact IPs:

```bash
# IPv4 ICMP Echo and other errors between client and target
sudo tcpdump -ni any -tttt -c 30 \
  'icmp and host 203.0.113.20'

# TCP/443: inspect SYN, SYN-ACK, ACK, RST, and retransmissions
sudo tcpdump -ni any -tttt -c 50 \
  'host 203.0.113.20 and tcp port 443'

# DNS/53: inspect UDP query/response at an authorized observation point
sudo tcpdump -ni any -tttt -c 50 \
  'host 10.20.0.53 and udp port 53'

# ICMPv6: includes Echo, Packet Too Big, and other messages
sudo tcpdump -ni any -tttt -c 30 'icmp6'
```

On production networks, perform packet captures only with proper authorization, narrow IP/port/time scope, and sensitive-data protection. An ICMP host filter may miss error messages whose outer IP differs from the original destination; read the quoted header inside the ICMP payload during deep analysis.

### 17.2. Both Forward and Return Directions Must Be Checked

| Capture at Source | Capture at Target | Priority Interpretation |
|---|---|---|
| Echo Request sent, no Echo Reply | Request not seen | Suspect path, NAT, ACL, wrong capture point, or timing/filter |
| Echo Request sent, no Reply | Request seen, no Reply | Host ICMP policy, kernel/control plane, or incomplete capture |
| TCP SYN retransmitted | No SYN seen | Segment ahead of target/capture point, or NAT/ACL |
| TCP SYN retransmitted | SYN seen and SYN-ACK leaves target | Suspect return path, NAT, asymmetry, or filter |
| TCP SYN, RST received | RST seen from target | No listener or refused; cross-check OS/firewall |
| UDP query sent, no response | Server receives and sends UDP response | Suspect return path, NAT/ACL, or client-side capture |
| UDP query sent, no response | Server receives query, no response | Suspect listener, protocol validity, policy, server load |
| HTTP 504 from gateway | Gateway logs upstream timeout | Shift test point to gateway→upstream; do not stop at ping |

**NAT/proxies can rewrite IPs/ports**: the two sides do not necessarily see the same 5-tuple. Correlate connections via timestamps, NAT/session mappings, interfaces, request IDs, or forwarding logs. Clock skew can cause mis-correlation; always record timezones and check NTP/time sync.

### 17.3. Capturing at Only One End Cannot "Convict" a Specific Firewall

If the client receives no SYN-ACK, SYN might not reach the server, the server might not reply, or SYN-ACK might not return. Pinpointing a specific device or policy requires **paired evidence** on both sides of a boundary or a rule/policy log matching source, destination, protocol, port, and time. Never claim "the firewall is blocking" from a single `nc` timeout.

## 18. Practical Diagnostic Workflow Template

### Step 1 — State the Failing Request Accurately

Example:

> "From `client-17` over VPN, 8/20 `GET https://api.example.test/health` requests timed out during 09:10–09:15 ICT; from a wired Ethernet control host at the same time, 20/20 succeeded."

Record source IP, destination hostname/IP, port, application protocol, timestamp, error code, and counts. "Ping is slow" alone does not identify which service is affected.

### Step 2 — Verify DNS and Actual IP

```bash
getent ahosts api.example.test
ip route get 203.0.113.20
```

Do not ping a hostname and `curl` another hostname without logging the IPs returned by DNS. If multiple A/AAAA records exist, pin a valid IP when designing comparison tests while preserving the proper hostname/SNI at the TLS layer.

### Step 3 — Run Bounded Echo Measurements

```bash
ping -n -c 5 -W 2 203.0.113.20
```

Record sent/received counts, sample RTT/loss, packet size, source IP, and timestamp. Do not treat the result as a port pass/fail.

### Step 4 — Test the Service's Exact Protocol and Port

- **TCP services**: `nc`/`Test-NetConnection` to confirm TCP connect; then use an application client such as `curl` for HTTPS.
- **UDP services**: send valid protocol requests (DNS `dig`, QUIC/HTTP/3, approved client), checking responses and logs.
- **With proxies/LBs**: identify TCP/TLS termination points and continue testing on the upstream leg.

### Step 5 — Compare Layer by Layer

Example:

```text
DNS A              PASS: api.example.test -> 203.0.113.20
ICMP Echo          FAIL: 0/5 Reply
TCP 443            PASS: handshake 28 ms
TLS verification   PASS
HTTP GET /health   PASS: 200 in 74 ms
Conclusion         HTTP endpoint available despite ICMP policy/loss
```

The conclusion applies to **the test run under the recorded conditions** and does not prove every time window or every endpoint is healthy.

### Step 6 — Formulate Layer-Specific Hypotheses for Failures

If TCP times out: inspect routing and SYN/SYN-ACK captures. If UDP gets no response: inspect valid requests/responses and ICMP errors. If TLS errors occur: inspect SNI, certs, and CAs. If HTTP 5xx occurs: inspect gateway, backend, and request IDs. Every hypothesis needs a prediction and a discriminating test.

### Step 7 — Correlate Receiver Side and Logs

Two-sided data: listeners, firewall policies, counters, packet captures, DNS/application/server logs, and return routes. Record what was not observed; do not "fill in" root causes when evidence is missing.

### Step 8 — Verify Recovery at the Right Layer

If you fixed a firewall rule for TCP/443, test TCP/443 and real HTTPS—not just `ping`. If you fixed UDP/53, verify DNS queries/responses and an application using that resolver. If you fixed PMTU, test real application payloads at the sizes that previously failed. Record error rates and latency across multiple trials and compare against a healthy baseline.

## 19. Common Thinking Pitfalls

| Common Fallacy | Why It Is Incorrect | Correct Proof Method |
|---|---|---|
| "Ping works so port 443 is open" | ICMP has no TCP port; firewalls/listeners are independent | TCP connect to exact IP:443 and HTTPS request |
| "Ping fails so the server is down" | ICMP may be blocked/rate-limited | TCP/UDP app test, logs, control host |
| "TCP connect succeeds so the website is healthy" | TLS, HTTP, backend, auth can still fail | `curl -v`, response, request ID, and application |
| "UDP send shows no error so UDP port is open" | UDP has no handshake; response may never arrive | Send valid request and receive response/correlate capture |
| "No ICMP Port Unreachable so a UDP listener must exist" | ICMP errors may be filtered/rate-limited | Server listener, application log, protocol response |
| "Traceroute shows stars at hop 5 so hop 5 blocks everything" | Router may suppress Time Exceeded while forwarding | Check destination, TCP/UDP probes, multiple vantage points |
| "200 ms RTT at an intermediate hop means path always adds 200 ms" | Control-plane replies can be slow | Compare destination RTT and application flow |
| "Ping 0% loss means the app loses no packets" | Small/few probes; transport and QoS differ | TCP retransmissions, app loss/latency, capture |
| "HTTP 504 proves DNS is broken" | HTTP status came from the gateway; upstream needs testing | Correlate gateway/upstream logs |
| "IPv4 ping works so IPv6 HTTPS works" | Different address families and routes/policies | Test right family/route and TLS/HTTP |
| "Disable all ICMP for security" | ICMP errors/PTB/ND are vital for IP/IPv6 | Define minimal policy by protocol/type/code |
| "Changing multiple rules after a timeout is a quick fix" | Loses root cause visibility and adds risk | Design discriminating tests, authorized changes with rollback |

## 20. Sample Evidence Log

```text
Incident: HTTPS reachable while ICMP Echo is blocked
Window: 2026-12-08T09:10:00+07:00 to 09:15:00+07:00
Client: client-17 | source IP: 10.20.4.18 | VPN: enabled
Target: api.example.test -> 203.0.113.20
Ping: IPv4, 5 probes, 0 Echo Replies, timeout=2s/probe
Route: source/interface/next-hop recorded from client
TCP 443: connect succeeded in 32 ms
TLS: certificate verified for api.example.test
HTTP: GET /health -> 200, total 83 ms, request ID ex-ic-102
Firewall evidence: ICMP Echo policy deny for this source/target
Assessment: ICMP Echo intentionally not answered; HTTPS usable for
            these requests during the observed window
Not proved: every API path remains healthy or all UDP protocols work
Next: choose service-aware monitoring, retain ICMP policy per design
```

All entries above are illustrative. During real incidents, record **commands, outputs, timestamps, execution location, timeouts, packet counts, IP/port, protocol, states, and application responses**. Logs and captures may contain identifying or sensitive details; collect only what is necessary and share per authorization.

## 21. Self-Assessment Exercises with Answers

### Exercise 1 — Ping Succeeds, SSH Fails

A Linux host returns 10/10 Echo Replies from `203.0.113.20`; `nc -vz -w 3 203.0.113.20 22` returns `Connection refused`.

**Question:** Can you conclude the server is down or a firewall blocks all traffic?

**Answer:** No. Successful Echo proves ICMP samples receive replies; TCP/22 received a refusal/reset signal from the host or an intervening device. Check exact IP/port, whether the SSH daemon is listening, host firewall/proxy, RST captures, and logs. Do not conclude presence/absence of a firewall from `refused` alone.

### Exercise 2 — Ping 100% Loss, Website Runs

`ping` returns no Echo; `curl https://api.example.test/health` completes TLS and returns 200 in 80 ms.

**Answer:** For the tested request, HTTPS works despite Echo not replying. Do not alter DNS/TCP to fix a "red ping" if the monitoring goal is HTTPS; check ICMP policy separately only if policy requires ICMP.

### Exercise 3 — UDP/53 and TCP/53 Differ

`dig @10.20.0.53 name.example.test A` times out; `dig +tcp @10.20.0.53 name.example.test A` returns an A record.

**Answer:** TCP/53 and the DNS server can answer in this test; the UDP/53 path or UDP application needs checking. Gather two-ended captures, ACL/routing/NAT, daemon UDP listener, and logs. Do not assume DNS is completely down.

### Exercise 4 — Traceroute Shows One Starred Hop

`traceroute` shows `* * *` at hop 4, hop 5 shows 20 ms RTT, and TCP/443 to the target succeeds.

**Answer:** Hop 4 may suppress Time Exceeded probes or rate-limit them; since downstream replies and TCP to target succeed, there is insufficient evidence it breaks forwarding. Treat this only as an observation gap for that probe type.

### Exercise 5 — Echo and TCP Both Succeed, Uploads Still Hang

Default-payload `ping` has 0% loss and `nc` to 443 succeeds, yet large file uploads over HTTPS time out while VPN is active.

**Answer:** Prioritize checking the application/server and size limits/policies, while also examining MTU/PMTUD/ICMP Fragmentation Needed or Packet Too Big, TCP retransmissions, proxy/VPN, and packet-size captures. Echo and small SYN packets do not prove large data transfers succeed.

### Exercise 6 — Distinguishing RST from ICMP Error

Client testing TCP/8443 receives TCP RST; sending a UDP datagram to 8443 receives ICMP Port Unreachable.

**Answer:** The two responses come from different protocol mechanisms. TCP RST is a TCP refusal/reset response; UDP has no handshake and may report errors via ICMP. Cross-check listeners and policies per protocol/port—do not claim both mean "ping is blocked."

### Exercise 7 — IPv6 Differs from IPv4

`ping -4 api.example.test` succeeds; `curl -6 https://api.example.test` times out, while `curl -4` returns 200.

**Answer:** The tests use different address families (IPv4 and IPv6). Check A/AAAA records, IPv6 routes, ACLs, IPv6 TLS/HTTP endpoints, and which IP `curl` actually selected; do not use an IPv4 ping to vouch for the IPv6 path.

### Exercise 8 — Gateway 504

Client receives Echo Replies from the VIP and TCP/TLS to the VIP succeeds, yet HTTP returns 504; VIP/proxy logs show upstream connect timeout.

**Answer:** The client→VIP leg works well enough for HTTP; test from gateway→upstream using the backend IP/port and correlate request IDs/logs. Pinging the VIP does not evaluate the backend.

### Exercise 9 — No UDP Response Seen

Client sends an arbitrary datagram to UDP/161; no response and no ICMP error are received.

**Answer:** Cannot yet determine whether the port is open, closed, or filtered; SNMP typically requires structured requests, valid community/user/permissions, and the service may intentionally ignore malformed datagrams. Use an authorized valid client and check responses/logs/captures rather than relying on arbitrary datagrams.

### Exercise 10 — Calculating Probe Loss

Send 40 Echo Requests and receive 37 Echo Replies. Calculate the missing-reply rate and state its limitation.

**Answer:** `(40 - 37) / 40 × 100% = 7.5%`. That is the unobserved Echo Reply rate across 40 probes under the test conditions, **not** the service-wide UDP datagram or HTTP request loss rate; increase samples and correlate with the same flow when investigating.

## 22. Layer-Accurate Diagnostic Checklist

- [ ] Described real service symptoms, source/destination, IP/port/protocol, and time window.
- [ ] Separated hostname from actual IP; verified A/AAAA, source IP, VPN/NAT/proxy.
- [ ] Recorded **ICMP Echo** explicitly along with probe count, timeout, and RTT/loss; did not assign port-status meaning to it.
- [ ] Tested TCP services with TCP connect to the **exact IP:port**, followed by an application client.
- [ ] Tested UDP services with **valid protocol requests/responses** rather than relying on `nc -u` alone.
- [ ] For HTTPS, verified TLS SNI/CA/hostname and HTTP status; avoided using `--insecure` as a conclusion.
- [ ] If traceroute showed asterisks, accounted for rate-limiting/control plane/ECMP and continued testing to the destination.
- [ ] On TCP/UDP timeouts, compared source and destination captures/logs and examined return paths/NAT.
- [ ] When large payloads fail despite good ping and TCP connect, examined MTU/PMTUD and relevant ICMP notifications.
- [ ] Clearly stated what is proven vs. unconfirmed hypotheses; avoided naming a specific firewall/router from a single timeout.
- [ ] After authorized fixes, re-verified the exact failing layer and application behavior across multiple attempts.

**Conclusion:** ICMP Echo tests **one type of IP packet**, not the usability of a TCP or UDP service. To diagnose accurately, ask the right questions: does Echo reply, does TCP complete its handshake, does the UDP application return a valid response, do TLS and HTTP succeed, and do all tests truly share the same source, destination, and time window? Combining that evidence with routing, packet captures, and logs at the exact boundary lets you isolate the root cause instead of changing configurations by guesswork.
