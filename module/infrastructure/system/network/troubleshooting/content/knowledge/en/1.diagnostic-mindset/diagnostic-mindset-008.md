# Prerequisite Knowledge and Roadmap from Basic Checks to Packet Analysis

In the **NETWORK_TROUBLESHOOTING** module, the goal is not memorizing a list of network commands. Learners need to practice a workflow for defining symptoms and impact scope, collecting evidence, and systematically checking DNS, IP, routing, TCP, TLS, and HTTP layers. Packet analysis is a deeper dive when ordinary measurements have not answered where the failure appears; changing configurations by guesswork often makes an incident harder to reproduce.

This lesson belongs to the **Diagnostic Mindset** chapter. It presents minimum prerequisite knowledge, the proper practice sequence, signals for escalating to harder steps, and an end-to-end scenario. The domain `api.demo.example` and address `198.51.100.20` below are **for illustration only** (`.example` and `198.51.100.0/24` are reserved for examples); substitute systems you are authorized to test when practicing.

## 1. After This Lesson, What Will You Be Able to Do?

1. Describe an incident via **measurable symptoms**: who is affected, where, since when, continuously or intermittently, over which protocol, and with what exact error message.
2. Explain why successful DNS resolution does not prove TCP/TLS/HTTP works; and why ping failure is insufficient to conclude the target host is disconnected.
3. Use simple tools to determine IP addresses, DNS resolvers, outbound routes, service port connectivity, TLS handshakes, and HTTP responses.
4. State and test each hypothesis with a repeatable test, retaining pre-test and post-test data.
5. Know **when to capture packets**, pick the capture point, apply filters, and read initial signs instead of jumping to conclusions from a single packet.

## 2. Minimum Prerequisite Knowledge

You do not need deep protocol expertise from day one, yet you must understand the differences between these components:

| Knowledge Area | What to Understand | Question During Investigation |
| --- | --- | --- |
| Network interfaces and links | NIC, Wi-Fi/Ethernet, VLAN, MAC address, ARP for IPv4 and Neighbor Discovery for IPv6 | Does the host have an active interface connected to the right network? |
| IP addresses and subnets | IPv4/IPv6, source/destination addresses, CIDR, default gateway, private addresses, and NAT | Which source IP and gateway is the host picking to reach the target? |
| DNS | Resolver, A/AAAA/CNAME records, TTL, cache, NXDOMAIN/SERVFAIL/timeout errors | Is the service name resolved to an appropriate address in the right environment? |
| Routing and policies | Routes, next hop, VPN, ACL/firewall, security groups, proxies, and load balancers | Is there a path for outbound **and** return traffic? |
| TCP and UDP | Service ports, TCP handshake, retransmissions, RST, timeouts; UDP has no TCP handshake | Does data reach the service and get a reply? |
| TLS | Certificates, trusted CAs, hostname/SNI, validity period, protocol versions | Did the encrypted channel negotiate and verify identity successfully? |
| HTTP | URL, Host header, method, status codes, redirects, auth, reverse proxies, and upstreams | Did the service receive and process the request as expected? |
| Tools and logs | Terminal, timestamps, exit codes, application logs, latency measurements | Which result is evidence, and which is still only a hypothesis? |

**Data-flow mindset.** When a browser opens `https://api.demo.example/health`, the host normally resolves an address via DNS, picks a source IP and path, connects to the target host or proxy, negotiates TLS, and only then exchanges HTTP. Each step can succeed or fail independently. This is a pragmatic mapping from network layers to inspection actions, not a claim that every system follows one rigid sequence: DNS may be cached, connections may be reused, traffic may traverse a VPN/proxy, and HTTP/3 uses QUIC over UDP/443 instead of TCP.

```mermaid
flowchart TD
    A[User reports error] --> B[Lock down symptom, time, and scope]
    B --> C[Check device, IP, and baseline connectivity]
    C --> D[Check domain name and DNS resolver]
    D --> E[Check routes, VPN, proxy, network policies]
    E --> F[Check TCP or UDP to service port]
    F --> G[Check TLS if encrypted]
    G --> H[Check HTTP and application logs]
    H --> I{Enough evidence to isolate?}
    I -->|Yes| J[Document conclusion, apply controlled fix, re-measure]
    I -->|No| K[Capture packets at meaningful point]
    K --> L[Correlate pcap with logs and measurements]
    L --> I
```

Do not turn the diagram into a rigid procedure. If the app immediately returns HTTP `503`, start at the service and relevant upstream components; pinging every hop will not help much. Conversely, if multiple applications lose connectivity simultaneously on one host, start at the interface, gateway, and VPN.

## 3. Step Zero: Describe the Incident Properly Before Running Commands

A report like "network is slow" lacks data to pick tests. Record clearly:

- **Subject and action:** which user or workload, which URL/domain/IP, which port and protocol, which action failed.
- **Observed symptom:** `Could not resolve host`, `Connection timed out`, `Connection refused`, certificate warning, HTTP `502`, or merely increased latency; copy the exact message and status code.
- **Scope:** one host or many hosts; one network/VPN or all networks; one hostname or the whole service; IPv4 or IPv6; one moment or continuous.
- **Timing:** start time, timezone, frequency, recent changes; synchronize timestamps across client, gateway, and server when comparing logs.
- **Control:** the exact same request from another host, another network, during normal times, or to a similar working service.

For example, instead of "API is broken", write: "09:12–09:18 ICT, laptop A with VPN enabled accessing `https://api.demo.example/health` times out in 10 seconds; laptop B on the same VPN accesses it fine; A accesses other URLs normally; no confirmed config changes." This description leads to testable hypotheses about host A, DNS, proxies, and VPN routes.

### Short Investigation Log

| Time (with timezone) | Measurement point / condition | Test | Raw result | Next hypothesis |
| --- | --- | --- | --- | --- |
| 09:14 ICT | Laptop A, VPN on | Query A record | Internal resolver returns `198.51.100.20` | Check path to this IP |
| 09:15 ICT | Laptop A, VPN on | TCP/443 to IP | Connection timed out | Check VPN route and port blocking |
| 09:16 ICT | Laptop B, same VPN | TCP/443 to IP | Connection succeeded | Compare A/B routes and policies |

Results in the table are **hypothetical** to illustrate logging. A good test changes only one factor at a time. Turning off firewalls, changing DNS, editing routes, and rebooting simultaneously can make the incident disappear while erasing all knowledge of the cause.

## 4. Inspection Roadmap from Basic to Advanced

### Stage 1 — Device, IP Address, and Baseline Connectivity

First check whether the interface is active and has an address in the right subnet; check gateway, VPN, and DHCP assignment if relevant. A self-assigned `169.254.0.0/16` address on an IPv4 host is often a sign no suitable DHCP config was received, yet consider context since link-local networking can be used intentionally.

On Linux:

```bash
ip -br addr
ip route
ip route get 198.51.100.20
```

On Windows PowerShell:

```powershell
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4 | Sort-Object RouteMetric
```

Read the active interface's IP address and prefix, gateway, path to destination, and selected source IP. `ip route get` reports the **local routing decision**; it does not prove packets traversed the full path or the server received them. If connecting via an application proxy, the actual TCP route may go to the **proxy** rather than the target hostname.

### Stage 2 — DNS: Is the Service Name Resolved Properly?

Check which DNS the client actually uses, then query A/AAAA records and compare against a working environment. One hostname can resolve differently on VPN, office networks, the public Internet, or across geographic regions. Never assume public DNS output is the standard for internal services.

Linux (requires `dig`; `resolvectl` depends on the system):

```bash
resolvectl status
dig api.demo.example A +noall +answer
dig api.demo.example AAAA +noall +answer
dig api.demo.example CNAME +noall +answer
```

Windows PowerShell:

```powershell
Get-DnsClientServerAddress
Resolve-DnsName api.demo.example -Type A
Resolve-DnsName api.demo.example -Type AAAA
```

Distinguish common outcomes:

| DNS Result | Preliminary Meaning | Next Check |
| --- | --- | --- |
| A/AAAA present | Resolver returns an address; says nothing about port/TLS/HTTP | Confirm address, TTL, IPv4/IPv6, and port access |
| `NXDOMAIN` | Resolver reports name does not exist from its perspective | Check spelling, search domains, DNS zones, split DNS, and cache |
| `SERVFAIL` | Resolver failed to complete the query | Inspect resolver, upstream reachability, and DNSSEC if enabled |
| Timeout | No timely DNS response received | Check DNS server, routes, VPN, UDP/TCP/53 policy, or active DoH/DoT |
| Has IP, differs from healthy host | Different resolution/caching/geo/policy path may be the cause | Compare resolvers, TTL, A and AAAA, and both hosts' environments |

`dig` queries DNS via its own path, while browsers may use their own DNS cache or DNS-over-HTTPS. When results disagree, determine **which resolver the application uses** before concluding. A CNAME is an alias; check the resolution chain down to A/AAAA if present.

### Stage 3 — IP, Routing, and Packet Loss Scope

Once a destination IP is known, inspect outbound routes, required ports, and intermediate components: VPN, firewall, NAT, proxy, load balancer. Return paths must also be valid. If only one subnet or source group fails, comparing routes, NAT, and policies by source/destination is far more valuable than random config edits.

```bash
# Linux: route OS intends to use for target IP
ip route get 198.51.100.20

# Linux: ICMP, if allowed by the environment
ping -c 3 198.51.100.20

# Linux: observe hops; requires traceroute installed
traceroute 198.51.100.20
```

```powershell
# Windows
Test-NetConnection 198.51.100.20 -InformationLevel Detailed
tracert 198.51.100.20
```

**Important limitation:** ICMP Echo may be blocked, rate-limited, or deprioritized; a host that does not reply to ping may still serve HTTPS normally. A hop showing `*` in traceroute only means that hop did not return probe replies for the method used. It **does not prove** application traffic is blocked at that hop. In environments with VPN, ECMP, or NAT, two probes using different protocols/ports can also take different paths.

### Stage 4 — TCP/UDP and Service Ports

When names and paths look reasonable, test the **exact protocol and port** the application uses. For traditional HTTPS over TCP/443:

```bash
# Linux/macOS if netcat is available; syntax depends on nc version
nc -vz -w 3 api.demo.example 443
```

```powershell
# Windows
Test-NetConnection api.demo.example -Port 443
```

On Windows, `TcpTestSucceeded: True` only proves TCP to the tested target established; the app may still fail at TLS/HTTP. On Linux, `nc` succeeding carries the same meaning. Interpret results by category:

- **`Connection refused` / TCP RST:** traffic reached a point that actively rejected it, which could be the target host or an intermediate device. Check listener, IP/port, and active reject policies.
- **Timeout:** no connection result received on time; may be lost SYN, lost SYN-ACK, silent drop, congestion, or unresponsive server. Additional evidence is needed to locate where.
- **TCP connection succeeds:** move to TLS and application layer; do not conclude the service is healthy.

HTTP/3 uses QUIC over **UDP/443**, so TCP/443 tests do not fully represent it. When analyzing browsers or apps supporting HTTP/3, identify the actual protocol using logs, client tools, or packet captures.

### Stage 5 — TLS: Can the Secure Session Handshake and Verify?

TLS can fail even after TCP connects successfully. Common causes include expired certificates or missing trust chains, certificate domain mismatch, wrong host clock, wrong SNI, incompatible TLS versions, or load-balancer/proxy configuration.

```bash
# OpenSSL: send SNI and verify hostname matching the URL
openssl s_client -connect api.demo.example:443 \
  -servername api.demo.example \
  -verify_hostname api.demo.example \
  -verify_return_error
```

Inspect certificate verification errors, hostname, CA chain, and handshake stage. The tool must use a certificate store appropriate for the environment; verification results can differ from a browser or app runtime. Check system time if a certificate reports not-yet-valid or expired. Avoid using `curl -k` or skipping verification to conclude "TLS is fine": that option can hide the very error under investigation.

### Stage 6 — HTTP, Application Dependencies, and Latency Metrics

At this point inspect actual responses from the exact URL, method, Host, and authentication mechanism. For Linux/macOS:

```bash
curl -v --connect-timeout 3 --max-time 10 \
  https://api.demo.example/health

curl -sS -o /dev/null --connect-timeout 3 --max-time 10 \
  -w 'dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  https://api.demo.example/health
```

For Windows PowerShell, call **`curl.exe`** to avoid confusion with the `curl` alias in older PowerShell versions:

```powershell
curl.exe -v --connect-timeout 3 --max-time 10 https://api.demo.example/health
```

The variables `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative checkpoints from request start**, not isolated stage durations. Individual stage times can be estimated via differences between consecutive checkpoints on suitable runs; caching, connection reuse, and proxies require careful interpretation.

| HTTP Observation | What Is Known | Action Needed |
| --- | --- | --- |
| HTTP `200` for `/health` | Test endpoint replied successfully | Check specific business flows if users still face errors |
| HTTP `301/302` | Server requests a redirect | Inspect `Location`, new hostname/port, redirect loops |
| HTTP `401/403` | App/gateway responded; issue may be permissions/auth/policy | Check tokens, ACLs, user, Host/path, and logs |
| HTTP `502` | Gateway/proxy received upstream error or no valid reply | Correlate gateway logs, upstream connectivity, and backend state |
| HTTP `503` | Service/gateway unavailable or overloaded per deployment setup | Check backend health, load, and relevant logs |
| HTTP `504` | Gateway reports upstream timed out | Measure backend processing time, timeouts, and gateway–upstream network |

HTTP codes help **narrow the failing layer** yet do not independently confirm root cause. For example, `502` could stem from upstream reset, protocol mismatch, wrong proxy config, or backend error. Always correlate timestamped logs.

If suspecting DNS while wanting to test accessing an IP **preserving hostname/SNI**, `curl --resolve` temporarily binds the domain record for the request (without changing the host's DNS config):

```bash
curl -v --resolve api.demo.example:443:198.51.100.20 \
  https://api.demo.example/health
```

This tests the path to the chosen IP while still using `api.demo.example` for the URL and certificate verification. It is useful for comparing old vs. new IPs, though it may bypass normal load distribution, CDNs, or DNS routing policies. If an HTTP proxy is present, verify the actual connection path before interpreting the test.

## 5. When Is Packet Analysis Needed?

Switch to pcaps only when you have a clear question that DNS, routes, port checks, HTTP, and logs have not answered. Typical questions: "Client sends SYN, but does the server receive it?", "Is the DNS query lost in transit or does the resolver reply SERVFAIL?", "Server sent a response, why does the client still time out?", "Which side originated the reset?"

Before capturing, define **capture point, duration, IP/port, and hypothesis**. Capturing on the client shows what the client sees; capturing on the server shows packets arriving at the server; capturing at a proxy/gateway shows behavior at that midpoint. Two simultaneous captures on both sides are usually far more useful than one massive capture lacking context. Synchronize clocks and note NAT/proxies to match flows accurately.

### Purposeful Packet Capture

On Linux, substitute `eth0`, IP, and path per your actual environment; requires appropriate privileges:

```bash
# Only the illustrative IP flow and TCP/UDP port 443
sudo tcpdump -i eth0 -nn -s 0 -w incident-443.pcap \
  'host 198.51.100.20 and (tcp port 443 or udp port 443)'

# Capture traditional DNS queries on port 53 (capture separately)
sudo tcpdump -i eth0 -nn -s 0 -w incident-dns.pcap 'port 53'
```

`-i` selects the interface, `-nn` disables automatic name/port resolution during display, `-s 0` captures the full packet length provided by NIC/OS, and `-w` writes the pcap. Stop capturing after reproducing a few times to bound data size. Pick the VPN/tunnel interface if traffic flows through it. DNS-over-HTTPS appears as TLS/HTTPS rather than standard UDP/TCP/53 DNS. Captures contain sensitive operational data (internal IPs, domain names, even unencrypted payloads); capture only on authorized systems, limit scope, and store/share files per policy.

### Reading pcaps by Question, Not Just by Warning Colors

Open the pcap in Wireshark and apply these **display filters** depending on the issue:

```text
dns
ip.addr == 198.51.100.20 && tcp.port == 443
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.analysis.retransmission
tcp.flags.reset == 1
tls.handshake
udp.port == 443
```

Note that Wireshark display filters differ from BPF **capture filters** used in `tcpdump`, and an overly narrow filter can drop the exact packets you need (for example, DNS packets sent to a resolver with a different IP than the server). Always start from flows, endpoints, and timestamps, then inspect TCP flags, sequence/acknowledgment numbers, delays, and TLS records.

A typical HTTPS-over-TCP connection has the conceptual sequence:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN, ACK
    C->>S: ACK
    C->>S: TLS ClientHello (SNI if visible)
    S-->>C: TLS ServerHello and TLS records
    C->>S: HTTP request over TLS (encrypted)
    S-->>C: HTTP response over TLS (encrypted)
```

| Sign in Capture | **Conditional** Interpretation | Verification Step |
| --- | --- | --- |
| Client sends repeated SYNs, no SYN-ACK seen at client | TCP handshake incomplete per client observation | Capture at server/gateway to distinguish outbound SYN loss, inbound SYN-ACK loss, filtering, or unresponsive server |
| Server sees SYN, sends SYN-ACK, yet client does not see it | Likely issue on return path or intermediate device | Check NAT, return route, and captures on both sides |
| RST received | An endpoint or intermediate device abruptly terminated the connection | Identify IP/MAC/TTL relative to capture point, app logs, and firewall; do not guess RST source solely from red highlight |
| TCP handshake present, TLS does not complete | Suspect area is post-TCP, during TLS negotiation, or server-side handling | Inspect ClientHello/ServerHello, visible alerts, SNI, certificate, version, and TLS logs |
| Retransmissions present | TCP retransmitted data due to no timely acknowledgment | Check RTT, loss, capture order, probe quality, and server load before blaming network congestion |
| TCP zero window | Receiver reports zero available receive window at that moment | Inspect receiving process performance, buffers, and data consumption rate |
| DNS returns NXDOMAIN/SERVFAIL | Error-type DNS response present | Check resolver, DNS zones, cache, query permissions, and upstream state |

In TLS 1.3, many handshake messages and application data are encrypted; ECH (if used) can even hide the real server hostname. Thus, pcaps usually reveal **timing, direction, and connection state** more clearly than HTTP contents. "Follow TCP Stream" does not mean reading encrypted TLS payloads. Moreover, TCP retransmissions can be misdiagnosed when a pcap drops packets at the capture point itself or due to NIC offloading. Always verify capture context.

## 6. Sample Scenario: App Times Out Even Though DNS Returns an Address

**Hypothetical context:** a group of VPN users access `https://api.demo.example/health`. Internal DNS returns `198.51.100.20`; host A times out, host B works fine.

**Step 1 — Lock down scope and control.** Record time, VPN profile, source network, and outcomes on A and B. Same URL is insufficient to prove same target IP because DNS, proxy, or IPv6 might differ; confirm actual connection targets.

**Step 2 — Check basic differences.** Compare resolvers, A/AAAA results, source addresses, `ip route get` (Linux) or routing table (Windows), and proxy/VPN states. Do not change DNS or turn off VPN immediately: preserve the failing environment to gather evidence.

**Step 3 — Test the exact port.** If A times out on TCP/443 while B succeeds, suspect routing, source-IP policies, or A's return path. If both succeed on TCP/443 yet only A fails certificate checks, pivot to comparing system clocks, hostname/SNI, CA, and TLS.

**Step 4 — Capture at both ends when needed.** Suppose pcap on A shows repeated SYNs without SYN-ACK. Capture during the same window on the server:

- Server **does not see SYN**: inspect outbound intermediate hops, VPN routes, ACL/security groups, NAT, and filtering devices. Insufficient evidence to name a specific firewall without logs/pcaps there.
- Server **sees SYN and sends SYN-ACK**, yet A does not receive it: prioritize return routes, stateful NAT, and policies applied to return packets.
- Server **sees full TCP handshake**, followed by a TLS alert or connection close: shift focus to TLS, proxy, or server; stop investigating DNS as if it were the main cause.

**Step 5 — Confirm after remediation.** Once the system owner executes an evidence-backed controlled change (e.g., fixing a wrong VPN route), re-run the **same test** from A and B, confirming TCP, TLS, and HTTP all succeed; inspect logs, latency, and record recovery time. If results remain wrong, revisit hypotheses rather than chaining more config edits.

## 7. Quick Guidance Table by Symptom

| Initial Symptom | Priority Layer | First Test | Do Not Jump to Conclusions |
| --- | --- | --- | --- |
| `Could not resolve host` | DNS, client resolver | `dig`/`Resolve-DnsName`, compare resolvers and networks | "Web server is dead" |
| Has IP yet TCP times out | Route, ACL, NAT, target host | `ip route get`/`Test-NetConnection`, network logs, SYN pcap | "Wrong DNS" or "definitely firewall blocked" |
| TCP reports refused | Listener, port, reject policy | Verify IP/port and server listener | "Entire network is down" |
| TCP works, TLS reports verification error | Certificate, CA, hostname, clock | `openssl s_client` with SNI and hostname; read TLS logs | "Using `-k` fixed it" |
| HTTP `401/403` received | AuthN/AuthZ, gateway policy | Inspect request, permissions, token, and logs | "Network connectivity isn't working" |
| HTTP `502/504` received | Gateway and upstream | Correlation ID, gateway/backend logs, per-hop probes | "Client must change DNS" |
| Slow only during peak hours | Load, queues, packet loss, backend | `curl -w`, observe RTT/retransmissions, CPU/queues, and logs | "Retransmissions prove the link is bad" |
| Fails only on VPN or with IPv6 | Route/policy/split DNS/IPv6 | Compare A/AAAA, routes, proxy, `curl -4`/`curl -6` tests when supported | "All users are affected" |

## 8. Three-Tier Self-Verification Practice

Use an authorized endpoint and replace example values. Each practice run should save **command, timestamp, result, hypothesis, and bounded conclusion**.

**Tier 1 — Foundations (approx. 10–15 minutes of practice):** inspect actual IP, gateway, and resolver; query A/AAAA; compare hostname URL against returned IP. Write two sentences explaining why successful DNS lookup does not confirm HTTP works and why ping failure does not prove an HTTPS endpoint is down.

**Tier 2 — Layer-by-layer isolation:** use TCP/port tests, `curl -v`, and timing measurements; state clearly whether the connection stopped at DNS, TCP, TLS, or HTTP. If the system has multiple valid IPs, use `curl --resolve` with an **authorized test IP** and log differences, while still verifying proxy and load-balancing mechanics for accurate interpretation.

**Tier 3 — Packet analysis:** in a lab environment you manage, capture a short TCP/TLS session. Find the three TCP handshake packets, identify the direction of `ClientHello`, and point out which messages are actually visible in the pcap. If you deliberately create a port-blocking scenario in the lab, compare client/server pcaps to distinguish outbound vs. inbound packet loss. Stop the capture, bound file size, and delete per lab data retention policy.

### Self-Assessment Questions

1. Two hosts receive the same DNS record, yet only one experiences TCP timeouts. Which minimum three characteristics should you compare next? **Hint:** source IP, route/VPN, proxy/firewall; if needed, dual-ended pcaps.
2. Ping gets no reply, yet `curl` receives HTTP `200`. Is this contradictory? **No.** ICMP and HTTPS differ in protocol/policy; HTTP success proves the application path served that test.
3. Client sees repeated outgoing SYNs. Can you conclude the server did not receive SYN? **Not yet.** Need observations from the server or intermediate points to separate outbound loss from return loss.
4. Why is `curl -k` not a certificate fix? Because it skips verification, letting requests run while underlying trust/hostname/time issues remain unfixed.
5. Upon receiving HTTP `504`, what do you look for first? Request timestamp, gateway logs, backend/upstream logs, processing duration, and timeouts between them; `504` alone does not point to root cause.

## 9. Completion Standard for a Diagnostic Session

A result ready to hand over to colleagues must state: **(1)** symptom and scope, **(2)** observed data with timestamps and measurement locations, **(3)** tested hypotheses, **(4)** isolated layer/segment with confidence level, **(5)** authorized remediation and confirmation tests, **(6)** remaining unproven limits. If evidence stops at "TCP timeout at client", write exactly that—never definitively blame DNS, server, or firewall.

An effective learning sequence is **understand data flow → describe scope → check IP/DNS/routes → verify TCP/UDP ports → check TLS/HTTP → correlate logs → capture and interpret packets when needed**. The ability to separate an observation from speculation is the foundation of repeatable, verifiable network troubleshooting.
