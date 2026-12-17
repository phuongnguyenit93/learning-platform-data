# Testing the Same Endpoint from Multiple Meaningful Vantage Points

In **NETWORK_TROUBLESHOOTING**, the goal of network testing is to determine **where a fault occurs and under what conditions**, and from there find the cause using measurements, packets, and logs. Changing DNS, firewalls, or routes by guesswork before defining the impact scope can obscure evidence. A key technique in the **Fault Isolation Workflow** chapter is executing **the same request to the same endpoint from purposefully chosen vantage points**.

For example, `GET https://api.demo.example/health` fails from a machine on VPN but succeeds from an office machine. Comparing the two results helps form hypotheses about differences between the VPN path and the office path. To reach a sharper conclusion, confirm whether the tests share the same hostname, port, DNS resolution path, and TLS/HTTP conditions; then place additional measurement points at the relevant boundaries.

**Note on examples:** `api.demo.example` is an illustrative hostname; `198.51.100.20` and `198.51.100.21` belong to the TEST-NET address range reserved for documentation and are **not real servers**. Replace them with an endpoint you are authorized to test. Do not run high-load tests against production systems.

## 1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Select a small number of **meaningful vantage points** based on traffic path, impact scope, and suspected network boundaries.
2. Design tests using the same URL/host/method/path while controlling differences in DNS, IP, proxy, IPv4/IPv6, VPN, TLS, and authentication.
3. Build a comparison table containing timestamps, origin points, source/destination IPs, DNS, TCP/TLS/HTTP states, and latencies.
4. Use pass/fail patterns across measurement points to **narrow the suspect path segment**, rather than asserting a cause from a single test.
5. Know when to escalate from simple test commands to gateway/backend logs and packet captures on both sides of the same boundary.
6. Hand off conclusions backed by evidence, confidence levels, inference boundaries, and post-remediation verification measurements.

## 2. What Does “Same Endpoint” Mean?

An **application endpoint** is typically described by `scheme://hostname:port/path?query` along with the HTTP method and relevant headers/auth conditions. However, **the same URL does not guarantee reaching the same IP or traversing the same infrastructure**.

Distinguish three levels of testing:

| Comparison level | Held constant | May differ | Purpose |
| --- | --- | --- | --- |
| **Same logical request** | URL, method, path, parameters, application conditions | Returned DNS IP, CDN/LB, proxy, IP family, route, selected backend | Compare real user experience across networks |
| **Same selected network destination** | Logical request **and specific target IP/port** when possible | Source IP, NAT, route, ACL, gateway, session state | Separate DNS/LB factors from transit or policy factors |
| **Same internal component tested directly** | Host/SNI or appropriately configured routing criteria; equivalent operation | Skipped hops, TLS terminated elsewhere, different route | Isolate a specific proxy, ingress, load balancer, or backend |

At the third level, the test is **no longer fully equivalent** to the external production path: calling a backend directly can bypass TLS termination, authentication, WAF, caching, or ingress routing. Always document which hops were bypassed.

### Variables That Easily Skew Comparisons

| Variable | Example difference between two machines | How to control or record |
| --- | --- | --- |
| DNS | VPN uses split DNS, office uses a different resolver; different A/AAAA | Record resolver, A/AAAA answers, TTL, timestamp, and cache if relevant |
| IP version | Machine A uses IPv6, machine B uses IPv4 | Record `remote_ip`; test `curl -4`/`curl -6` when needed |
| Proxy | Client A uses an HTTP proxy, client B connects directly | Record proxy/PAC; read proxy logs, noting actual TCP target may be the proxy |
| VPN, VLAN, NAT | Two machines share the URL but egress to the Internet with different NAT IPs | Record interface, internal source IP, egress NAT IP if identifiable, route |
| TLS | Different SNI, trusted CAs, system clock, TLS version, or ALPN | Preserve hostname, inspect certificate errors, record HTTP version/ALPN if shown |
| HTTP | Different method, Authorization, cookie, Host, or redirect handling | Equivalent valid request and permissions; never expose tokens in docs/logs |
| Application state | Cache, sticky session, rate limit, shard, or changing backend | Test in close time windows; correlate request ID/backend |
| Tool settings | 2 s timeout on A, 30 s on B; A follows redirects automatically | Use identical `--connect-timeout`, `--max-time`, and redirect policy |

**Principle:** keep conditions as identical as possible and **proactively record factors that cannot be held constant**. A differing result only hints at where to investigate; it does not by itself prove which hop drops packets.

## 3. Choosing Vantage Points Around Potential Fault Boundaries

A useful vantage point answers a specific question. There is no need to run tests from dozens of Internet locations; choose points near affected users and controls, then add points on both sides of suspected boundaries.

| Measurement location | Key question | Meaning when compared |
| --- | --- | --- |
| **A. Failing user machine** | Does the fault reproduce with the original URL, timing, and conditions? | Baseline data; does not bypass client, proxy, and VPN |
| **B. Another machine on the same network/VPN** | Is the fault **per-machine** or **per-source-group**? | If B works while A fails, prioritize local differences; still check source IP/policy |
| **C. Machine on a control network** (office, other authorized network) | Does the fault depend on egress path/location? | If A and B fail while C works, prioritize differing network hops or policies |
| **D. Test host behind VPN/egress/proxy** | Once past this boundary, does the fault still reproduce? | Narrows the issue before/after the probe if conditions are sufficiently equivalent |
| **E. At ingress/LB/API gateway** | Did the request reach the edge, which upstream was picked, any timeout/deny? | Links network behavior to L7 logs; can separate edge from backend |
| **F. From backend subnet and on the backend itself** | Is the service listening and responding internally? | Checks post-ingress segment, but does not replace testing the user path |

Sample topology:

```mermaid
flowchart LR
    A[Client A: failing] --> V[VPN / NAT egress]
    B[Client B: same VPN] --> V
    C[Client C: office] --> O[Office egress]
    V --> E[Edge / Firewall]
    O --> E
    E --> G[Ingress / API Gateway]
    G --> S[Backend / Service]
    D[Probe after VPN] --> E
```

Different measurement points answer different questions:

- **A fails, B works**: compare source IP, DNS, proxy, route, VPN profile, local firewall, client version; do not yet assert the fault is inside machine A since network policies can still apply specifically to A.
- **A and B fail, C works**: suspect differences by source, VPN, NAT, route, ACL, or backend distribution; compare paths and logs by source.
- **A, B, and C all fail**: prioritize shared components such as target endpoint, public edge, ingress, backend, or shared DNS provider; still verify they truly hit the same destination.
- **Point D succeeds while A fails**: inspect the A-to-D segment, **provided** D uses an equivalent path/method to the remaining destination. D’s success does not prove A’s upstream is completely identical to D’s.
- **Gateway sees request and returns `504`, backend has no corresponding request**: isolate the gateway → upstream path, gateway backend selection, or timeouts before application logging; confirm correlation IDs and logging mechanics.

### Minimum Grid: 2 × 2

If you have two **sources** (affected network / control network) and two **destinations** (failing endpoint / functionally equivalent control endpoint), testing all four combinations checks whether the fault is source-specific or service-specific:

| | Failing endpoint | Control endpoint |
| --- | --- | --- |
| Affected source | Fails | Succeeds |
| Control source | Succeeds | Succeeds |

In this hypothetical example, the fault depends on the **source–destination pair**, not “the entire Internet is down.” However, the control endpoint must be understood accurately: it may use a different network path or backend, so the matrix narrows hypotheses rather than proving a specific ACL is misconfigured.

## 4. Preparing a Comparable Test

Before running commands, document a shared **test profile**:

1. **Time:** start/end, timezone (e.g., `2026-12-08T09:20:00+07:00`), keeping vantage points close in time to reduce noise from deployments or DNS changes.
2. **Request:** hostname, scheme, port, method, path/query, required headers, permissions, whether redirects are followed, and standardized timeouts. Use read-only endpoints when investigating.
3. **Source:** vantage point name, network/VPN/VLAN, selected source IP, egress NAT IP if visible in logs, proxy, route; do not guess egress IP from internal IP.
4. **Actual destination:** DNS server, A/AAAA records, `remote_ip`, `remote_port` if reported by tool, TCP/TLS peer, and upstream picked by proxy/gateway (from logs).
5. **Result:** command exit code, verbatim error text, TCP/TLS/HTTP status, HTTP version, relevant headers, timing milestones, request ID.
6. **Control:** which endpoint or machine works, why it serves as baseline, and which variables still differ.

Synchronize clocks across test machines, proxies, and backends. Diagnostic records should use ISO 8601 with offset or UTC to avoid timestamp confusion across systems.

**Permission and data boundaries:** only test authorized endpoints and machines. Do not flood requests, disable firewalls/VPNs to “test faster,” or post tokens, cookies, private keys, or sensitive pcap content in public tickets. When capturing HTTP outputs, strip Authorization, Cookie, Set-Cookie, and customer data before sharing.

## 5. Repeatable Baseline Measurement Suite Across Locations

The commands in this section are **practice templates**, not meant to be run blindly against real production machines in this lesson. Replace hostname/IP, interface, and URL with those of an authorized system.

### 5.1. Verify DNS and Source Address

On Linux (`ip` and `dig`; some distributions need `dig` installed):

```bash
# At each vantage point, record both A and AAAA
dig api.demo.example A +noall +answer
dig api.demo.example AAAA +noall +answer

# System DNS resolver if using systemd-resolved
resolvectl status

# Expected route and source address to a verified destination IP
ip route get 198.51.100.20
```

On Windows PowerShell:

```powershell
Get-DnsClientServerAddress
Resolve-DnsName api.demo.example -Type A
Resolve-DnsName api.demo.example -Type AAAA
Get-NetIPConfiguration
Test-NetConnection 198.51.100.20 -InformationLevel Detailed
```

Record results for **each measurement location**, not only the failing client. `ip route get` reflects local routing decisions; it **does not prove packets reach the server**. `Test-NetConnection` performs basic checks and route info depending on flags/version, but ping/ICMP may be blocked. If an HTTP proxy is configured, the application’s actual TCP connection may go to the **proxy**.

### 5.2. Use Identical HTTP Calls and Timeouts

On Linux/macOS (with `curl`):

```bash
curl -sS -D - -o /dev/null \
  --connect-timeout 3 --max-time 12 \
  -w '\nlocal_ip=%{local_ip} remote_ip=%{remote_ip} http=%{http_code} version=%{http_version} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

On Windows PowerShell, use `curl.exe` (to avoid the alias in legacy Windows PowerShell); `-o NUL` discards the body on Windows:

```powershell
curl.exe -sS -D - -o NUL --connect-timeout 3 --max-time 12 -w 'local_ip=%{local_ip} remote_ip=%{remote_ip} http=%{http_code} version=%{http_version} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' 'https://api.demo.example/health'
```

**How to read:** `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative points measured from when curl started**. They are not independent per-phase intervals. To estimate one phase’s duration, subtract the appropriate milestones while accounting for caching, connection reuse, or proxies. `http=000` can appear when no HTTP response is received; inspect curl’s error message and exit code.

On Linux/macOS, check the exit code immediately afterward:

```bash
echo "$?"
```

On Windows PowerShell:

```powershell
$LASTEXITCODE
```

Do not compare HTTP status alone. `curl` can receive HTTP `503` and still exit `0` unless configured to treat HTTP status errors as failures. Conversely, timeouts may return no HTTP response at all. Record **both HTTP code and transport error**.

To inspect connection steps in greater detail on an authorized sample, run `curl -v` or `curl.exe -v`, then **redact sensitive data** before sharing. Avoid enabling `-L` to follow redirects by default because the redirect target may be another hostname/port; record the `3xx` response and `Location` header first.

### 5.3. Test TCP Without Confusing It with HTTP

On Windows:

```powershell
Test-NetConnection api.demo.example -Port 443
```

On Linux if netcat with supporting flags is installed:

```bash
nc -vz -w 3 api.demo.example 443
```

A successful TCP/443 connection proves only that TCP can be established to the selected port. It does not confirm **TLS**, **HTTP**, or **business logic** succeeded. `Connection refused` may originate from the server or a middlebox; timeouts may stem from packet loss in either direction, filtering, or load. Use pcap/logs to distinguish when needed.

### 5.4. Intentionally Separate DNS or IPv4/IPv6 Effects

If you suspect DNS returns differing IPs, with direct HTTPS you can preserve **hostname in URL/Host/SNI** while specifying the test IP:

```bash
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.demo.example:443:198.51.100.20 \
  'https://api.demo.example/health'

# Only test a second IP if it is a valid destination for the same service
curl -v --connect-timeout 3 --max-time 12 \
  --resolve api.demo.example:443:198.51.100.21 \
  'https://api.demo.example/health'
```

`--resolve` creates a temporary mapping inside curl for hostname:port; **it does not alter system-wide DNS**. SNI and hostname verification still rely on the name in the URL. Under some proxy configs, `--resolve` does not affect the actual upstream IP as expected; check `curl -v` and proxy logs to verify the peer. Any second IP must be an edge/backend authorized for testing—never probe arbitrary addresses.

When both A and AAAA exist and the app supports them, compare:

```bash
curl -4 -sS -o /dev/null -w 'ipv4_remote=%{remote_ip} total=%{time_total}s http=%{http_code}\n' \
  --connect-timeout 3 --max-time 12 'https://api.demo.example/health'

curl -6 -sS -o /dev/null -w 'ipv6_remote=%{remote_ip} total=%{time_total}s http=%{http_code}\n' \
  --connect-timeout 3 --max-time 12 'https://api.demo.example/health'
```

`-4` and `-6` force the address family. If the service publishes no AAAA or the environment lacks IPv6 support, an IPv6 test failure is expected and does not prove a fault. For HTTP/3, traffic can travel over QUIC on UDP/443; a TCP/443 check does not reflect the full HTTP/3 path.

## 6. Comparison Table: Which Facts Actually Narrow Scope?

**Hypothetical scenario:** two clients on the same VPN both time out calling `GET https://api.demo.example/health`; a client on the office network succeeds. All tests use HTTP/1.1 or HTTP/2 over TCP/443, 12-second timeout, valid credentials, and the same URL. DNS across all three points returns `198.51.100.20`.

| Vantage point and time | DNS / peer | TCP → TLS → HTTP | Result | Evidenced conclusion |
| --- | --- | --- | --- | --- |
| A: VPN laptop, 09:20 ICT | A `198.51.100.20` | TCP timeout; never reached TLS/HTTP | No HTTP status | Fault manifests before TLS/HTTP at location A |
| B: another laptop on same VPN, 09:21 ICT | A `198.51.100.20` | TCP timeout; never reached TLS/HTTP | No HTTP status | Fault is not isolated to browser config on A |
| C: office laptop, 09:21 ICT | A `198.51.100.20` | TCP OK, TLS OK, HTTP `200` | Total `0.18s` | Service can serve at least source C at that time |
| D: authorized probe behind VPN egress, 09:22 ICT | A `198.51.100.20` | TCP timeout | No HTTP status | Raises suspicion on egress → edge hop or source-based policy |

This is **illustrative** data, not real measurements. From the table above you **cannot yet** assert that the destination firewall blocks VPN, even though that sounds plausible. You must still rule out differing DNS caches, NAT/policy paths, routes, proxies, actual connected IPs, and incident timing. After confirming A/B/D directly use the target IP above, the next step is checking destination ACL/firewall logs by the VPN egress IP and test timestamp, or capturing SYNs on both sides of the suspect boundary.

### An Additional Result That Changes Certainty

Suppose edge firewall logs explicitly record a rule denying TCP/443 SYNs from the VPN’s NAT IP to `198.51.100.20`, matching the exact timestamp and tuple of tests A/B/D; the server sees no corresponding SYN. Now there is concrete evidence of the **filtering point**. Administrators can inspect why the policy was applied and execute an authorized change. After the change, repeat the same tests from A, B, and C, confirm TCP, TLS, and HTTP, and verify deny logs stop appearing for the corresponding flow.

If logs show only “TCP timeout” at the client with no intermediary device logs, the appropriate conclusion is **“TCP/443 to the selected IP timed out from the VPN source group; the cause along the forward or return path remains unidentified.”**

## 7. Using Vantage-Point Results to Form Hypotheses

Whenever a test flips from failing to succeeding between two vantage points, identify the **smallest confirmed difference**:

```mermaid
flowchart TD
    A[Reproduce fault on affected client] --> B[Test from another machine on same network/VPN]
    B --> C{Does peer on same network fail?}
    C -->|No| D[Compare client config, source IP, DNS, proxy, local firewall]
    C -->|Yes| E[Test from control network]
    E --> F{Does control network fail?}
    F -->|No| G[Compare DNS/peer IP, route, NAT, ACL, VPN egress]
    F -->|Yes| H[Check edge/ingress/backend or shared dependency]
    D --> I[Confirm hypothesis with logs or pcap when needed]
    G --> I
    H --> I
    I --> J[Re-test under same conditions and write conclusion]
```

### Common Discriminating Patterns

| Result pattern | Priority assessment | Next test |
| --- | --- | --- |
| Only one client fails, same-subnet machines work | IP/route/proxy/VPN profile, TLS trust, per-user or per-source-IP policy | Compare actual config and peer; change one controlled variable |
| One subnet/VPN fails, another network works | Differing egress NAT, forward/return route, ACL, split DNS, or geo-backend | Compare DNS A/AAAA, source/NAT IP, route; firewall, egress, and LB logs |
| All sources to the same IP hit TCP timeout | Ingress path, listener, shared firewall, or unresponsive target | Inspect at edge and server; verify SYN/SYN-ACK |
| TCP/TLS OK everywhere, one source gets HTTP `403` | Access policy, WAF, token, permissions, headers, or IP allowlist | Compare request, user claims, policy logs, and request ID |
| TCP/TLS OK, HTTP `502/504` for one source | Gateway/backend pool chosen by source, routing, upstream timeout | Inspect gateway/access logs and specific upstream service |
| Only IPv6 fails | IPv6 AAAA/route, IPv6 ACL, IPv6 listener, or IPv6 path | Compare `curl -4` and `curl -6`, IPv6 pcap, v6 route |
| Slow only during peak hours | Queuing, load, backend, rate limit, loss, or time-dependent path | Compare TTFB and total time, utilization, logs, RTT/retransmissions |

Avoid inferring “machine A works so the server is definitely healthy.” A backend can serve client A while rejecting client B due to policy, rate limiting, or affinity. Nor should you infer “ping failed” means the HTTPS endpoint is broken: many devices block ICMP while keeping TCP/443 open.

## 8. Placing Observation Points on Both Sides When Capturing Packets

When multi-location tests still cannot distinguish **SYN lost outbound** from **SYN-ACK lost on return**, choose a pair of vantage points on opposite sides of the same boundary. Capture during the exact time window with matching IP/port, then correlate both directions.

A typical TCP/443 session:

```mermaid
sequenceDiagram
    participant C as Client / near-source probe
    participant F as Gateway / firewall
    participant S as Server / near-dest probe
    C->>F: SYN
    F->>S: SYN (if forwarded)
    S-->>F: SYN, ACK
    F-->>C: SYN, ACK (if forwarded)
    C->>S: ACK over network path
    Note over C,S: After TCP come TLS and HTTP requests (for HTTPS over TCP)
```

Example on Linux with an **identified** interface and appropriate capture permissions:

```bash
# Replace eth0 with the interface at the capture point, e.g., VPN tunnel if needed.
# Short capture while reproducing one exact flow to the illustrative IP.
sudo tcpdump -i eth0 -nn -s 0 -w probe-vpn-to-edge.pcap \
  'host 198.51.100.20 and tcp port 443'
```

Note that the filter above can miss packets needed for correlation if NAT rewrites IP/port, multiple destination IPs exist, or behind a proxy the TCP peer differs from the origin endpoint. Determine the real tuple at **each vantage point** (source IP, dest IP, ports, protocol) and filter accordingly. On some offloading systems, host pcaps can reflect OS processing rather than exact wire packets; captures can also drop packets on the measuring host itself.

In Wireshark, useful display filters include:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
ip.addr == 198.51.100.20 && tcp.port == 443
dns
tls.handshake
```

These are **display filters**, distinct from `tcpdump` capture filter syntax. A sequence of SYN retransmissions at the client only proves the client **did not receive a valid reply within timeout**, not that the server missed the SYN. Correlating:

| At client | At server | What can be inferred | Evidence still needed |
| --- | --- | --- | --- |
| SYN retransmitted, no SYN-ACK | No SYN seen | Path to server or a filtering point before server needs inspection | Intermediary device logs, route/NAT, and pre-server capture point |
| SYN retransmitted, no SYN-ACK | Receives SYN and emits SYN-ACK | Suspect return path, stateful NAT, asymmetric routing, or filter between sides | Gateway pcap and return route |
| Full TCP handshake | Full TCP handshake, but app does not respond | TCP established; suspect TLS/app/backend or request never reached app | TLS alerts if visible, gateway/backend logs, and request ID |
| Client receives RST | Server logs no outbound RST | Possible middlebox or capture-point discrepancy | Compare dual-sided pcaps, TTL/seq/ack, and policy logs; do not infer RST source from one packet |

For HTTPS, pcaps generally show direction, timestamps, handshake, latency, and retransmissions; HTTP payloads remain encrypted inside TLS. HTTP/3 uses QUIC over UDP/443 and must be analyzed under QUIC mechanics; the TCP handshake diagram cannot be applied directly.

## 9. Correlating with Logs to Overcome Network Test Limits

A client call may return `502`, `503`, or `504` without exposing the real upstream. Ask questions tailored to each **observation point**:

| Logging point | Fields to look for | What to confirm |
| --- | --- | --- |
| Client | timestamp, URL, method, error, remote IP, DNS/TCP/TLS/TTFB timings | Which request failed and at which phase |
| VPN/NAT/firewall | pre/post-NAT source IP, dest IP, port, rule/action, byte/packet counters, timestamp | Which packets passed/dropped, which path used |
| CDN/LB/WAF/ingress | trusted client/forwarded IP, hostname, SNI, host, request ID, status, upstream, upstream_time | Did request reach edge, which upstream picked, which policy acted |
| Service mesh/API gateway | target service, upstream cluster, retries, reset/timeout reason, status | Failure at gateway or downstream dependency |
| Backend | request ID, route, processing time, dependency errors, HTTP status, instance | Did app receive request and how did it handle it |

If the application supports correlation IDs, record the ID returned by the server/gateway. You may send a **unique** diagnostic header in authorized environments, though do not assume every proxy or backend forwards it:

```bash
curl -v --connect-timeout 3 --max-time 12 \
  -H 'X-Diagnostic-Request-ID: diag-vpn-20261208-0920' \
  'https://api.demo.example/health'
```

A custom header does not replace the system’s request ID. Ask log owners which fields are actually recorded and propagated across hops. Behind a load balancer, CDN, or proxy, the source IP seen by the backend may be the proxy’s, while the original client IP (if passed) resides in metadata/headers set by a **trusted component**. Do not trust `X-Forwarded-For` from public requests unless the trust boundary is clear.

### If Logs on One Hop Are Unreadable

Do not “fill the gap” by guessing. Record status `NO EVIDENCE YET`, where additional measurement is needed, reproduction timestamp, and tuple/request ID values so an authorized administrator can check. The person with visibility on that hop confirms first, and only then do you update the conclusion.

## 10. Common Mistakes and How to Fix Them

1. **Using “same URL” to claim “same server.”** Record DNS, peer IP, and route/proxy; CDNs or load balancers may pick different IPs/backends.
2. **Testing from two random networks.** Pick a purposeful control network; place vantage points on both sides of a suspect boundary instead of adding unrelated points.
3. **One fail, one pass, then locking the conclusion.** Intermittent faults require sufficient repetitions, timestamps, and matched conditions. Avoid load-inducing tests.
4. **Changing multiple variables at once.** Changing DNS, VPN, and proxy simultaneously destroys causal discrimination. Change one factor at a time within authorized bounds.
5. **Using `curl --resolve` while unknowingly still traversing a proxy.** Watch the actual connection in verbose logs or proxy logs; another vantage point may be needed to test a valid direct path.
6. **Concluding from a single `*` in traceroute or failed ping.** ICMP may be blocked/rate-limited; test the actual TCP/UDP protocol and application port.
7. **Using `curl -k` to “prove HTTPS works.”** It disables certificate verification and hides the exact TLS fault you need to find. Analyze results only under full verification.
8. **Comparing measurements without controlling time.** Deployments, cache/DNS TTLs, backend states, and load change minute by minute; measure close together and save test conditions.
9. **Assuming an internal backend probe proves the external path works.** Internal probes bypass edge, WAF, auth, TLS termination, and NAT; document separately which path segment was tested.
10. **Writing only “fixed.”** Re-measure from both the originally failing source and the control source, confirm the fault is gone, and record the evidence.

## 11. Multi-Point Comparison Report Template

Use the following template so colleagues can reproduce results:

```text
Incident ID:
Time window (ISO 8601, with timezone):
Symptoms and scope:
Standardized request: scheme, host, port, path, method, relevant headers, timeouts
Common conditions: HTTP version, redirect, proxy policy, secrets redacted

Point A (failing):
  Source / VPN / proxy:
  DNS resolver; A/AAAA; peer IP:
  TCP / TLS / HTTP; exit code; time_connect/TTFB/total:
  Request ID, logs, pcap:

Point B (same network):
  Source / VPN / proxy:
  DNS resolver; A/AAAA; peer IP:
  TCP / TLS / HTTP; exit code; timings:
  Request ID, logs, pcap:

Point C (control network):
  Source / VPN / proxy:
  DNS resolver; A/AAAA; peer IP:
  TCP / TLS / HTTP; exit code; timings:
  Request ID, logs, pcap:

Points D/E (both sides of suspect boundary, if any):
  Boundary and covered path segment:
  Test results and differences vs A/B/C:
  Logs/pcaps correlated by timestamp, tuple, request ID:

Observed events:
Hypotheses ruled out or still consistent:
Evidenced conclusion and confidence level:
Unobserved gaps:
Authorized changes executed (if any):
Re-measurements from A/B/C, results and timestamps:
```

## 12. Practice Exercises and Self-Assessment

**Exercise 1 — Isolating failure by location (lab):** you have three authorized machines or test environments: A on VPN, B on the same VPN, C on the office network. Pick a read-only HTTPS test endpoint and measure within the same time window. Build a table with DNS A/AAAA, `remote_ip`, proxy, TCP, TLS, HTTP status, and total time. Write **two hypotheses** explaining A/B timing out while C succeeds; state an additional test to distinguish them.

**Exercise 2 — Controlled IP variation:** for a lab endpoint configured with multiple valid IPs, use `curl --resolve` to test each IP sequentially while preserving Host/SNI. Explain why failing on one IP while succeeding on the remaining IP suggests an edge/backend/route issue, yet is not enough to conclude DNS is the root cause.

**Exercise 3 — Reading dual-sided evidence:** suppose the client pcap shows repeated SYNs, while the server pcap shows both SYN and outbound SYN-ACK. Draw the path, list at least three possibilities preventing the client from receiving SYN-ACK, and state what info to look for in NAT/firewall or return routing.

**Exercise 4 — Avoiding HTTP-layer misconceptions:** two clients both complete TCP and TLS handshakes. Client A receives HTTP `403`, client B receives `200`. Point out which application/policy variables must be compared and why continuing to run only ping/traceroute is insufficient.

**Exercise 5 — Bounded reporting:** your team only has `curl` logs from two clients, with no gateway logs or server pcaps yet. Draft two sentences: (a) what can be concluded from the data, (b) what remains unknown and the next measurement. Do not blame a specific firewall or backend without evidence.

### Suggested Answers

- **Exercise 1:** two possible hypotheses are an ACL matching the VPN egress NAT IP and DNS/split DNS leading to a different IP/edge. Compare resolvers, peer addresses, NAT, and routes; inspect edge logs or pcaps to distinguish them.
- **Exercise 2:** `--resolve` bypasses curl’s name resolution for the specified hostname:port while still using the hostname for TLS verification; if only one IP fails, check differences in listener, policy, route, or component health at that IP. DNS is only a cause if it picks a faulty IP contrary to expectation and that selection explains the symptom.
- **Exercise 3:** SYN-ACK may be blocked on the return path, sent along an invalid asymmetric route, or dropped by stateful NAT lacking/failing translation; look for NAT/ACL logs, post-translation tuples, gateway pcaps, and return routes.
- **Exercise 4:** compare user/token, role, headers, WAF, IP allowlist, tenant, cookies, method/path, backend routing, and request logs. HTTP `403` shows a response already came from an HTTP component.
- **Exercise 5:** conclude at the level “client group A/B timed out reaching the observed destination during window X”; which direction and device drop packets remains unknown, requiring logs or pcaps at the next boundary.

## 13. Completion Criteria

A session of **testing the same endpoint from multiple meaningful vantage points** is ready for the next action step when you have:

- **Failing and control points** chosen with rationale, with access scope and network boundaries described.
- **Standardized tests** with timestamps, hostname, method, DNS/peer IP, proxy, port, TLS/HTTP, and timeouts recorded.
- **Multi-point comparison table** clearly distinguishing TCP, TLS, HTTP successes and latency metrics; never extrapolating a local success to the whole system.
- **Boundary-by-boundary isolation** using logs/pcaps when single tests are insufficient; attributing cause to a device only with matching evidence.
- **Post-change verification** using the exact same request from the previously failing point, alongside control results and any remaining limits.

The value of multi-point measurement lies not in how many machines ran commands, but in **verifiable elimination**: each observation point must answer a question about the path, impact scope, or application policy. That is how you turn “works here, fails there” into diagnostic conclusions that can be communicated, re-checked, and remediated safely.
