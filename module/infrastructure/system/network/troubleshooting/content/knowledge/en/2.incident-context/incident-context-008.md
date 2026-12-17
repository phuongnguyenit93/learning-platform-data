# Building a Comparison Matrix of Working vs. Failing Sources and Destinations

A user reports: "The internal application has a network error." A colleague in the next room accesses it normally; server A returns HTTP 200, while server B times out. If you only run `ping` on the failing machine and immediately edit DNS or firewall rules, you still do not know where the incident actually sits. A **source × destination comparison matrix** turns vague descriptions into structured evidence: from **which source**, to **which destination**, using **which protocol and conditions**, and **succeeding or failing at which step**.

This lesson belongs to the **Incident Context** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to practice a network investigation workflow from defining symptoms and impact scope to checking DNS, IP, routing, TCP, TLS, and HTTP—using measurements, packet captures, and logs to isolate root causes **instead of changing configs by guesswork**. The matrix is a tool for forming hypotheses and designing controls, not absolute proof that a specific device is faulty.

> **Note on examples:** Names like `app.lab.test`, `api.lab.test`, and IP addresses in this lesson are simulated/lab data; they are not live measured systems. Only test hosts and services within authorized scope. Do not run port scans, generate load, or bulk-edit configs just to fill the matrix automatically.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Properly define **source, destination, test, timestamp, and success criteria** before labeling any matrix cell "good" or "failing."
2. Design a **source × destination** matrix and extend it across networks/VLANs/VPNs, protocols, hostnames/IPs, accounts, app versions, and time while controlling confounding variables.
3. Recognize patterns by **row**, **column**, **intersecting cells**, **diagonal**, and **entire matrix**, and state appropriate hypotheses.
4. Choose control pairs differing by **only one key variable** to separate failures by source, destination, path, policy, or application layer.
5. Use read-only and observational tools: `dig`, `ip route`, `ping`, `traceroute`, `curl`, `openssl s_client`, `tcpdump`, `Test-NetConnection`, and service logs.
6. Write conclusions with **supporting evidence, limitations, confidence level, and next test**; re-verify the full matrix after an approved change.

## 2. Why Use a Matrix Instead of a Single Test?

These two statements are not equivalent:

- "Host A cannot access the app." This is **one observation**, not yet separating source, DNS, routing, and endpoint.
- "Across 5 attempts in the same minute, client A in VLAN20 timed out establishing TCP to VIP `10.50.0.20:443`, while client B in VLAN10 completed TLS and received HTTP 200 from that exact VIP/port." This is a **scoped control comparison**: the difference relates to the source/VLAN or its path, though it does not yet prove which rule or hop failed.

If you change a configuration and re-run a single connection, the issue might disappear simply due to DNS caching, a load balancer picking another backend, or a fresh connection. A matrix preserves controls so you notice when an effect appears along only one dimension of the system.

A matrix supports three essential tasks:

1. **Scoping:** is it one source, an entire subnet, one target, one backend group, or one protocol?
2. **Differential diagnosis:** what differs between healthy cells and failing cells? What stays constant?
3. **Prioritizing next checks:** at which hop should the next measurement distinguish two competing causes with identical symptoms?

A matrix **does not replace** topology diagrams, logs, or packet captures. It tells you **where to apply them**.

## 3. Defining the Source Axis: "Same Network" Is Not a Sufficient Attribute

A "source" is more than a hostname. When NAT, VPN, or proxies exist, the **source seen by the firewall/server** can differ from the source on the laptop. A source profile should record:

| Source attribute | Simulated example | Why it matters |
|---|---|---|
| Device/process | LAP-17, browser and version | One app may use a different proxy/cache than a terminal |
| Internal source IP | `10.10.20.25` | ACLs, routes, NAT, and subnet |
| VLAN/SSID/port | VLAN20 via AP-A | L2/L3 policies and wireless issues |
| Gateway/VRF | `10.10.20.1`, VRF Corp | Different route tables / policy routing |
| VPN/ZTNA | Enabled, profile Corp-VPN | Tunnels, split routes, DNS, MTU |
| Post-NAT source IP | `203.0.113.25` (simulated) | Address seen by upstream firewalls/servers |
| Proxy/egress | Corp-Proxy-A or direct | Connections to destination may originate from proxy |
| User/permissions | Authorized test account | HTTP 401/403 can depend on identity |
| IPv4/IPv6 | IPv4 active, AAAA also exists | Happy Eyeballs and dual-stack routing |
| Location/time | Branch 1, morning shift | Congestion, DNS/CDN, and time-dependent errors |

Writing `Source A = VLAN20` defines a **source group**, not a single test host. If the group includes differing device models/drivers or proxies, record sample counts and slice by meaningful variables.

For example, two hosts in the same VLAN20 may still take different paths because one uses a VPN while the other connects directly; concluding "all of VLAN20 is broken" after testing one host is overreaching.

## 4. Defining the Destination Axis: FQDN, VIP, Node, and Service Are Not Identical

"Accessing the same app" does not necessarily mean "hitting the same server." An FQDN can return multiple A/AAAA records, a load balancer picks backends, and split-horizon DNS or CDN/proxies can change the endpoint per source.

| Destination attribute | Simulated example | Question |
|---|---|---|
| FQDN/URL | `https://app.lab.test/health` | Is it the exact app name? |
| DNS resolver/view | VLAN20 or VPN resolver | Do both sources query the same DNS? |
| Selected destination IP | `10.50.0.20` | Are they truly hitting the same endpoint? |
| Port/protocol | TCP/443; or QUIC/UDP443 | Do tests use the same transport? |
| TLS SNI/ALPN | `app.lab.test`, HTTP/2 | Is the right virtual host/cert chosen? |
| VIP/load balancer | VIP `10.50.0.20` | Are different backend/pool members involved? |
| Actual backend | APP-A or APP-B | Is the fault on a node or in front of the LB? |
| API path/request | `GET /health` | Same business logic/auth? |
| Region/zone | DC-A, DC-B | Different routes, firewalls, availability zones? |

**Do not compare** `curl https://app.lab.test` from A with `ping 10.50.0.21` from B and call them two cells of a "same test" matrix. Protocols, targets, and success criteria differ; outcomes cannot be compared directly.

When you need to pin an IP while keeping hostname/SNI/HTTP Host in a lab, a useful test is:

```bash
# Simulated destination IP; keeps hostname so TLS SNI, Host, and cert checks stay valid
curl --resolve app.lab.test:443:10.50.0.20 \
  --connect-timeout 4 --max-time 15 \
  https://app.lab.test/health
```

When a **forward proxy** exists, `--resolve` may not force the origin IP on the client's actual hop; verify proxy behavior and TLS termination points before interpreting results.

## 5. Standardizing Tests and Cell Notation

A matrix cell holds the outcome of a **defined test**, not a vague "OK/Fail" label. Minimum cell record:

```text
Source:       LAP-17, 10.10.20.25, VLAN20, no VPN
Destination:  app.lab.test -> 10.50.0.20, TCP/443, SNI=app.lab.test
Test:         curl GET /health, TLS verification enabled
Time:         2026-12-08T09:00:00+07:00
Samples:      5 requests over 60 s; new TCP connection per sample
Result:       0/5 HTTP 200; 5/5 TCP connect timeout
Evidence:     curl verbose + client packet trace + firewall ticket log
```

Sample counts, HTTP codes, and durations must come from **real investigation data**; the block above is purely simulated.

### 5.1. Recommended Status Codes

| Code | Meaning | Must record |
|---|---|---|
| **OK** | Met defined test criteria | Outcome, timestamp, sample count |
| **FAIL-DNS** | Failed to resolve name as required | Resolver, QNAME/QTYPE, RCODE/timeout |
| **FAIL-ROUTE** | No route or confirmed reachability failure | IP/VRF, gateway, ICMP/log/route |
| **FAIL-TCP** | TCP handshake failed or reset at defined step | SYN/SYN-ACK/RST/capture, port |
| **FAIL-TLS** | TLS/cert/ALPN error before HTTP | TLS alert, cert/verify code, SNI |
| **FAIL-HTTP** | TCP/TLS succeeded, yet HTTP request failed | HTTP status, request ID, upstream |
| **DEGRADED** | Responded, yet missed quality threshold | Agreed latency/loss/retry criteria |
| **UNKNOWN** | Not measured or insufficient evidence | What is missing, collection plan |
| **N/A** | Test not applicable | Why the cell was not measured |

Do not use a generic `FAIL` in the final table if you can classify by the **first failing step**. **HTTP 503 is not synonymous with TCP connect fail**; HTTP 401/403 may follow policy rather than being a network failure. **Blocked ICMP ping** does not prove HTTPS is broken.

### 5.2. "Success" Criteria Must Match Business Needs

A successful TCP handshake is `OK-TCP`, **not** `OK-APP`. A `GET /health` returning 200 might bypass the database or auth path used by live transactions. When users report "checkout fails," criteria must cover the checkout flow (authorized test requests or logs), not just a health endpoint.

For latency tests, define thresholds from an SLO/SLA or internal baseline: e.g., "p95 HTTP response time exceeds system SLO over a 15-minute window" **only when that SLO exists and is provided by the app owner**. Do not invent "100 ms = healthy network" for every service.

## 6. Basic 2 × 2 Matrix: Hold Targets Fixed and Compare Sources

Simulated scenario with two source groups and two target IPs. Both targets serve the same API by design yet are two distinct actual endpoints.

| Source \ Destination | D1: APP-A `10.50.0.21:443` | D2: APP-B `10.50.0.22:443` |
|---|---|---|
| **S1: Client VLAN10 `10.10.10.25`** | OK (5/5 HTTP 200) | OK (5/5 HTTP 200) |
| **S2: Client VLAN20 `10.10.20.25`** | FAIL-TCP (0/5, SYN timeout) | FAIL-TCP (0/5, SYN timeout) |

Tests ran with **identical FQDN/SNI, HTTP path, account, source interface policy, and time window**, pinning each column's specific destination IP.

**Reading the pattern:** the entire S2 row fails, while S1 succeeds to both D1 and D2. This points toward **source S2, VLAN20, its gateway, ACL, NAT, VRF, VPN, or S2's shared segment**. There is not yet enough evidence to claim "VLAN20 router is broken" or "firewall blocked it" without logs/captures.

**Next test:** test another host S3 in VLAN20 with a different host/driver, or move S2 onto a control source network per procedure; capture S2 SYNs at client, firewall ingress/egress, and server; compare routes and policies. If S3 also fails, the **shared VLAN/policy** hypothesis strengthens. If S3 succeeds, inspect device/IP/account policy or local proxies.

### 6.1. Variant: Column-Wise Destination Failure

| Source \ Destination | D1: APP-A | D2: APP-B |
|---|---|---|
| S1: VLAN10 | OK | FAIL-TLS |
| S2: VLAN20 | OK | FAIL-TLS |

When the **same column D2 fails** across multiple sources while D1 passes, prioritize **endpoint D2, TLS termination, cert/chain, destination policy, LB member, or the shared path to D2**. If `FAIL-TLS` is an expired cert, verify the **actual fingerprint and Not After received from D2**, client clock, SNI, and trust store; do not conclude the target is dead merely from an X in a table.

### 6.2. Variant: Diagonal Failure

| Source \ Destination | D1: APP-A | D2: APP-B |
|---|---|---|
| S1: VLAN10 | OK | FAIL-TCP |
| S2: VLAN20 | FAIL-TCP | OK |

A diagonal pattern **does not fit** "only one source is broken" or "only one target is broken." Likely suspects are **source→destination pair ACLs**, policy routing/VRFs, ECMP hashing, NAT/firewall state, LB policy, or asymmetric return routes. Inspect **each flow** and where the two paths diverge instead of editing an entire VLAN or server.

## 7. Reading Matrix Patterns Without Over-Inferring

| Observed pattern | Priority hypotheses | Evidence to collect |
|---|---|---|
| One **row** fails across targets | Source, subnet, gateway, VPN, shared DNS/proxy, source policy | More sources on same network, routes, NAT, ingress ACL |
| One **column** fails from multiple sources | Endpoint/zone/backend, service/port, destination policy | Direct destination IP test, service logs, listener/LB |
| Only **one cell** fails | Pair-specific rule, single independent path, special context | Two-way captures, firewall sessions, PBR/VRF |
| **Diagonal** failure | Pair policy, ECMP, asymmetric routing, ACL/NAT | Flow 5-tuples, forwarding paths, counters |
| **Every cell** fails together | Shared infra, shared resolver, global change, bad test | Out-of-scope control, shared system logs |
| Every cell **OK** yet app still reports errors | Test didn't hit real feature, cache/HTTP/identity/timing | Request IDs, user journey, temporal sampling |
| Only **IPv6** fails or only IPv4 works | Dual-stack routing, DNS AAAA, IPv6 firewall | Lock IP family/routes/ping6/TCP v6 |
| Only **one time window** fails | Congestion, batch job, cert renewal, failover, DNS TTL, or rollout | Timeline, traffic, change events, logs |
| Only **one account** fails | Auth/permissions, tokens, SSO, identity policy | HTTP status, request ID, auth logs |
| Only **one device/app type** fails | TLS stack, proxy, driver, DNS cache, app version | Compare same network/target with another client |

**The matrix reveals impact scope, not proven cause.** "Row failure" means **the selected tests** in that row failed in that window; if you did not test enough targets or sampling was biased, destination issues can still be missed.

## 8. Confounding Variables That Break the Matrix If Uncontrolled

### 8.1. Mismatched DNS and Endpoints

```text
S1: app.lab.test -> 10.50.0.21 (A)
S2: app.lab.test -> 10.50.0.22 (B)
```

If S1 is OK and S2 fails, you **do not yet have a same-destination control**. Record resolver, A/AAAA, TTL/cache, split-horizon, and CDN, and pin IPs when permitted. `DNS OK` only proves a resolver returned an answer, not that the destination IP is reachable.

### 8.2. VPN, NAT, Proxy, and mTLS

The same client might connect over VPN today while going direct yesterday. A proxy might open its own TLS session to the backend, making the backend's "source" the **proxy**, not the laptop. If an endpoint enforces IP ACLs, outcomes depend on the **post-SNAT** address. With mTLS, changing accounts/devices can change **client certificates** and server trust validation.

Test notes should clarify whether **client→proxy** or **proxy→backend** is measured, original/translated tuples, and who terminates TLS.

### 8.3. Connection Pooling, Caching, and Sticky Routing

- HTTP/2 can multiplex many requests over **one TCP connection**. 100 successful requests do not test 100 ECMP flow hashes.
- Browsers cache DNS and HTTP responses; "accessible" may not even send new traffic to the backend.
- Load balancers may use **session affinity/sticky cookies**, pinning two sources to different backends.
- SDK retries can hide single-connection errors so users only see slow requests instead of timeouts.
- Tests run at different times may hit deployment, routing, or load shifts.

When checking **per-flow distribution**, record source port, 5-tuple, whether the connection is fresh, and confirmed backend/next hop; never count HTTP requests as flows.

### 8.4. Never Fill Unknown Outcomes by Guessing

If you only have a "site can't be reached" screenshot without DNS/TCP logs, leave the cell **UNKNOWN** or `FAIL-UNCLASSIFIED` and note the missing test. Filling `FAIL-DNS` because a user said "page not found" can send the whole team in the wrong direction.

## 9. Six-Step Process to Build a Controlled Matrix

**Step 1 — Lock measurable symptoms.** Turn "CRM occasionally fails" into exact hosts/user groups, FQDN and URL, timestamps, port/protocol, error messages, sample counts, and business impact. Separate DNS errors, TCP timeouts, TLS verify errors, HTTP 5xx, and incomplete business workflows.

**Step 2 — Draw a minimal topology.** Include only nodes where sources or targets diverge:

```text
S1: Client VLAN10 -- GW-10 --┐
                            +-- FW/NAT -- R1 -- VIP -- APP-A (D1)
S2: Client VLAN20 -- GW-20 --┘                    └-- APP-B (D2)
```

Mark shared paths, gateways, VRFs, DNS, proxies, NAT, load balancers, and return paths. Forward and return paths need not overlap.

**Step 3 — Pick control pairs.** Take two sources to the **same target** and one source to **two targets**, forming a 2 × 2 grid with working and failing cells. Hold FQDN/SNI, method/path, payload, identity, IP family, protocol, and time window fixed whenever possible.

**Step 4 — Layer results.** For each cell record DNS response, route, TCP outcome, TLS, and HTTP if the test gets that far. Never label `FAIL-TLS` if SYN never received a SYN-ACK.

**Step 5 — Spot patterns and form hypotheses.** One failing row points to source variables; one failing column points to target variables; a diagonal points to pair policies, NAT, or routing. Pick one new measurement to **discriminate between two competing hypotheses** without tweaking multiple parameters at once.

**Step 6 — Regression check.** After an approved change, re-measure the originally failing cells, healthy control cells, and vulnerable groups. One cell turning OK does not prove the whole system recovered.

## 10. Multi-Dimensional Matrices: Using Slices to Reduce Confounders

Beyond source × destination, systems vary across IPv4/IPv6, VPN, account, HTTP method, time, and client type. You do not need one giant grid of every combination. Use **matrix slices** and state what stays fixed:

| Slice | Two axes compared | Variables held fixed |
|---|---|---|
| M1 — TCP/443 | VLAN10/VLAN20 × VIP-A/VIP-B | Same IP family, port, time window |
| M2 — TLS | Source A/B × TLS node A/B | Same SNI, trust policy, and hostname |
| M3 — HTTP | Source A/B × backend A/B | Same URL/path, method, token, and request body |
| M4 — VPN | Same client with/without VPN × one VIP | Keep app and target; record new egress source |
| M5 — IPv6 | Client A/B × v4/v6 addresses of same app | Record separate routes, DNS A/AAAA, policies |
| M6 — Identity | User A/B × same API | Keep device/path; compare auth and HTTP status |

Example pipeline per cell:

```text
S1→D1: DNS OK | TCP OK | TLS OK | HTTP 200
S1→D2: DNS OK | TCP OK | TLS FAIL (cert expired)
S2→D1: DNS OK | TCP SYN timeout
S2→D2: DNS OK | TCP SYN timeout
```

On S2, the TCP failure occurs **before** TLS verification; once TCP recovers, the TLS error on D2 may surface. Do not prematurely fill S2→D2 as `FAIL-TLS` before TLS can be tested. Any cell can mask secondary faults behind an earlier-layer failure.

**VPN is a composite variable** that can simultaneously alter source IP, routes, DNS, MTU, proxy, and policy. Toggling VPN isolates scope, but **does not** by itself prove whether the tunnel or a firewall broke.

## 11. Using Linux/macOS Tools Under Identical Conditions

### 11.1. DNS and Intended IP Path

```bash
# Addresses the OS may use
getent ahosts app.lab.test

# If the lab configured resolvers, query exact resolver IPs
dig @10.10.10.53 app.lab.test A +time=2 +tries=1
dig @10.10.20.53 app.lab.test AAAA +time=2 +tries=1

# IP addresses, routing table, source-policy rules, and neighbors
ip -br addr
ip -4 route
ip -4 rule
ip -4 route get 10.50.0.21
ip neigh show

# ICMP is a separate probe; verify endpoint permits ping
ping -n -c 4 10.50.0.21
traceroute -n 10.50.0.21
```

These IPs/zones apply only within a configured lab; timeouts are expected if no resolver listens there. Record the answering resolver, QNAME/QTYPE, RCODE, DNS A/AAAA, TTL, and timestamp. `ip route get` reflects the route chosen by the **command host**, not proof that downstream routers/FW/ECMP will forward packets cleanly. Traceroute probes can face ICMP rate-limiting or take a different hash branch than app traffic; asterisks at a hop do not prove transit packets are dropped.

### 11.2. Pinning Destination IP While Preserving SNI and HTTP Host

```bash
# Run on source A then source B, noting proxy/VPN state
curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.50.0.21 \
  https://app.lab.test/health

curl -4 -v --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.50.0.22 \
  https://app.lab.test/health

# Capture stage milestones; curl versions may vary
curl -4 -sS -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  --resolve app.lab.test:443:10.50.0.21 \
  -w 'ip=%{remote_ip} code=%{http_code} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://app.lab.test/health
```

`curl` tests one specific method and path; `/health` passing does not prove business workflows are restored. `time_*` fields are **cumulative timestamps from test start**, not standalone stage durations. `--resolve` may not force the origin IP if a forward proxy is used; verify actual connections.

**Do not use `curl -k` to produce an OK-TLS cell.** Skipping certificate validation changes the security condition rather than proving TLS has a valid chain and hostname.

### 11.3. When Comparing Certificates Across Two TLS Destinations

```bash
openssl s_client -connect 10.50.0.21:443 \
  -servername app.lab.test -verify_hostname app.lab.test \
  -verify_return_error </dev/null

openssl s_client -connect 10.50.0.22:443 \
  -servername app.lab.test -verify_hostname app.lab.test \
  -verify_return_error </dev/null
```

Record SHA-256 fingerprint, SANs, Not Before/Not After in UTC, chain, and verify error from the **serving endpoint**. `CONNECTED` only confirms TCP connected; it does not prove hostname/chain verification passed. With TLS 1.3, passive captures without session secrets cannot see Certificate details.

## 12. Equivalent Tools on Windows

```powershell
# Source addresses, DNS resolvers, and routes
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute
Resolve-DnsName -Name app.lab.test -Type A
Resolve-DnsName -Name app.lab.test -Type AAAA

# TCP connect check only; does not test TLS/HTTP
Test-NetConnection -ComputerName 10.50.0.21 -Port 443 -InformationLevel Detailed
Test-NetConnection -ComputerName 10.50.0.22 -Port 443 -InformationLevel Detailed

# If curl.exe supports --resolve, test TLS + HTTP with hostname preserved
curl.exe -v --connect-timeout 4 --max-time 15 --resolve app.lab.test:443:10.50.0.21 https://app.lab.test/health

# UTC timestamp to align logs and certificates
(Get-Date).ToUniversalTime().ToString("o")
```

`Test-NetConnection -Port` checks **TCP**, not UDP/443, TLS certificates, or HTTP. `Resolve-DnsName` can differ from a browser using cache/DoH, proxy, or split DNS. `curl.exe`'s TLS backend/trust store may differ from browsers/Java/.NET; record which client ran each check.

For packet captures on Windows, use Wireshark/Npcap, Packet Monitor, or enterprise-approved tools; some tools write files/capture sensitive data and require admin privileges. Do not reset adapters, flush DNS, or alter routes before capturing a baseline, or the symptom under investigation may disappear.

## 13. Packet Capture: From a FAIL Cell to the First Diverging Hop

### 13.1. Lock the 5-Tuple and Timestamp

Suppose cell S2→D1 shows `FAIL-TCP`:

```text
Client 10.10.20.25:53124 → VIP 10.50.0.21:443/TCP
Time: 2026-12-08T09:01:10+07:00
Result: SYN retransmission, no SYN-ACK observed at client
```

On a Linux client, with proper privileges and interface:

```bash
sudo tcpdump -ni eth0 -tttt -c 100 'tcp and host 10.50.0.21 and port 443'
```

The capture shows the client **observed outbound SYNs without receiving matching replies**; it does not prove the server is down. When NAT exists, the post-firewall 5-tuple may differ in source IP/port. Read translations/session IDs rather than reusing the original source-port filter everywhere after translation.

### 13.2. Place Captures at Branching Points

```text
S1 (OK) --- GW-10 ----┐
                      +--- FW/NAT ---- R1 ---- LB ---- D1 / D2
S2 (FAIL) -- GW-20 ---┘
```

To find the failing hop, capture in the same window at:

1. Client S2 egress: does SYN with the exact tuple leave the real interface?
2. GW-20 ingress/egress: does the packet reach the gateway and get forwarded?
3. Firewall ingress/egress: allow/deny policy, NAT mapping, session state?
4. LB/VIP ingress: does SYN hit the VIP and get forwarded to a backend?
5. Server ingress/egress: does SYN arrive, and does it send SYN-ACK or RST?
6. Return path: does SYN-ACK from the server traverse devices back to client S2?

**SYN reaches the server yet SYN-ACK never reaches the client** points to return path, stateful firewall, NAT, asymmetric routing, or packet loss. **SYN denied by the firewall** with logs matching tuple and timestamp is far stronger evidence than simply seeing no SYN at the server.

Captures can miss packets due to wrong interface, overloaded SPAN, NIC offloads, bad filters, wrong VRF, or skewed clocks. Only when **ingress sees packets and egress lacks them**, paired with matching logs/counters, do you have solid grounds to isolate the dropping device.

### 13.3. Once at HTTP, Switch Inspection Layers

If both cells complete TCP and TLS yet D2 returns HTTP `503`, check **request IDs, load balancer pools, proxy/upstream, and application**. Do not run repeated traceroutes to explain a `503` when there is no sign of transport packet loss.

If the app uses **QUIC/HTTP3**, flows run on UDP/443 with no TCP SYN; `Test-NetConnection -Port 443` tests TCP/443 only. To compare QUIC in a matrix, run genuine QUIC probes and record version, endpoint, and handshake/HTTP3 outcome.

## 14. Timeline: Matrix Cells Must Share the Same Window

Never merge cells tested **before and after a rollout** or during peak hour and off-peak into one static state.

| Time (GMT+7) | S1→D1 | S1→D2 | S2→D1 | S2→D2 | Event |
|---|---|---|---|---|---|
| 09:00 | OK | OK | FAIL-TCP | FAIL-TCP | Ticket opened |
| 09:05 | OK | OK | FAIL-TCP | FAIL-TCP | Logs/captures collected |
| 09:12 | OK | OK | OK | OK | Approved change applied |
| 09:20 | OK | OK | OK | OK | Business workflow re-verified |

This table is completely simulated. **Coinciding timestamps do not prove causation**; check for other changes, automatic failovers, cache expiry, or natural service recovery.

### 14.1. Sampling and DEGRADED State

When a cell shows **8/10 new connections succeeding**, do not label it "OK" and ignore two failures or label it "total FAIL." Record `8/10 success, 2/10 TCP timeout`, time window, client/ports, and whether SDK retries ran. Small sample counts have high uncertainty; pick sample sizes balanced for safe load and true error frequency.

An app using HTTP/2 keep-alive can send many requests over **one TCP flow**. To detect per-flow ECMP faults, open and track **multiple real connections** rather than counting HTTP requests as flows. State explicitly whether connections were "new" or "reused."

### 14.2. Timezones and Clock Skew

Use timestamps with explicit offsets such as `2026-12-08T09:15:03.250+07:00`. Clients, firewalls, RADIUS, proxies, and servers may store differing offsets; verify NTP and clock skew. If two logs differ by 5 seconds while errors last 500 ms, line ordering alone cannot prove which hop failed first. Never confuse **when an error occurred** with **when the app reported timeout** after retries/heartbeats.

## 15. Case Study A — One Row Fails Across Both CRM and ERP

**Simulated context:** VLAN10 clients access CRM and ERP cleanly; two VLAN20 clients fail TCP/443 to both. DNS from VLAN20 still returns the right IPs.

| Source \ Service | CRM `10.50.0.21:443` | ERP `10.60.0.22:443` |
|---|---|---|
| LAP-A / VLAN10 | TCP/TLS/HTTP OK | TCP/TLS/HTTP OK |
| LAP-B / VLAN20 | FAIL-TCP: SYN timeout | FAIL-TCP: SYN timeout |
| LAP-C / VLAN20 | FAIL-TCP: SYN timeout | FAIL-TCP: SYN timeout |

**Analysis:** a row/source-group pattern suggests ACLs, VLAN20 gateway, policy routing, VRF, NAT, or shared path. Two VLAN20 hosts failing together lowers the odds of a single-host app issue on LAP-B, though you must still confirm whether both share VPN/proxy settings and IP family.

### Expanded Evidence

Suppose client captures show SYN, GW-20 forwards, and the ingress firewall receives and logs:

```text
2026-12-08T09:08:02Z src=10.10.20.25 dst=10.50.0.21 dport=443
protocol=tcp action=deny policy=VLAN20-INTERNAL-ACCESS

2026-12-08T09:08:03Z src=10.10.20.26 dst=10.60.0.22 dport=443
protocol=tcp action=deny policy=VLAN20-INTERNAL-ACCESS
```

When logs match tuples and timestamps, you can state **the rule denied those two measured flows**. Calling it a misconfiguration requires verifying **whether VLAN20 is supposed to reach CRM/ERP by design**. An intentional policy deny is not broken infrastructure.

**Illustrative remediation:** after approval, the firewall owner adjusts the specific rule if misconfigured; re-test VLAN20 cells and VLAN10 controls across TCP/TLS/HTTP and business requests. Never open `any-any` or edit DNS just to see one probe pass.

## 16. Case Study B — One Column Fails Due to Expired Cert on a TLS Node

**Simulated context:** the same FQDN `app.lab.test` resolves to two TLS-termination IPs. Both sources reach IP-A cleanly, while IP-B completes TCP and fails TLS verification.

| Source \ Node | D1: `10.50.0.21` | D2: `10.50.0.22` |
|---|---|---|
| VLAN10 | HTTP 200 | FAIL-TLS: expired |
| VPN VLAN30 | HTTP 200 | FAIL-TLS: expired |

With **identical SNI and trusted UTC time**, illustrative output:

```text
D1: leaf fingerprint SHA256-A, Not After=2027-02-01T00:00:00Z
D2: leaf fingerprint SHA256-B, Not After=2026-11-30T00:00:00Z
Client UTC reference=2026-12-08T09:00:00Z
```

**Inference:** D2 is serving an expired certificate **under those stated test conditions**. Verify live network fingerprints, chain, and LB/CDN/ingress rollout rather than checking only a cert file stored on one host.

If two sources hit "the same IP D2" yet receive different fingerprints, check TLS inspection, routing to another backend, or SNI/proxy before concluding D2 is a single node.

**Post-fix verification:** deploy the approved cert/chain, confirm reload on each node; re-test from both sources with `curl` without bypassing hostname/cert verification, followed by HTTP 200 and live business checks.

## 17. Case Study C — Single-Cell Failure from Source–Destination Policy

**Simulated context:** a gateway enforces ACLs by source prefix and destination zone; there is no full-row or full-column pattern.

| Source \ Destination | D1: `10.50.0.21` | D2: `10.60.0.22` |
|---|---|---|
| VLAN10 `10.10.10.0/24` | OK | OK |
| VLAN20 `10.10.20.0/24` | OK | FAIL-TCP |

When only one cell fails, inspect the **exact VLAN20→D2 pair**: ACL object-groups, destination ports, rule precedence, NAT translations, return routes, and sometimes identity policies. The matrix avoids altering all of VLAN20 or all of D2.

**Useful control:** test another source S3 in VLAN20 to D2 and S4 in VLAN10 to D2 with matching target IP/port and timestamp. Inspect firewall session logs and captures. If a deny rule matches VLAN20→D2 while other pairs pass, you have policy evidence; still confirm whether the rule violates operational intent.

**Do not equate single-cell failure exclusively with ACLs.** It could also be a dedicated path, VRF, NAT session issue, ECMP hash, or a backend requiring client certificates from one source group.

## 18. Case Study D — Diagonal Pattern from Multiple Routing Paths

**Simulated context:** R1 uses ECMP toward application prefixes; only certain flows hit a next hop with a bad policy or missing return route. 2 × 2 matrix:

| Source \ Destination | D1 `10.50.0.21:443` | D2 `10.60.0.22:443` |
|---|---|---|
| S1 `10.10.10.25` | OK | FAIL-TCP: SYN timeout |
| S2 `10.10.20.25` | FAIL-TCP: SYN timeout | OK |

This **does not prove ECMP from table shape alone**. Different source/dest 5-tuples can hash to different next hops, yet pair-specific ACLs create the exact same pattern.

### Discrimination Plan

1. Fix destination IP, TCP/443, timestamp, and connection method; record the **actual source port** of each TCP connection.
2. Check router FIB/routes, next-hop lists, VRFs, and applicable policy routes.
3. Use per-branch forwarding telemetry/counters/captures to confirm **which flow actually took which next hop**; do not guess hashes from source ports.
4. If SYN reaches the server yet SYN-ACK never returns, inspect **return routes and stateful firewalls**; ECMP can create asymmetric paths, though not every asymmetric network breaks.
5. If packets reach one next hop and hit policy deny, capture rule/session logs matching the tuple; fix the policy per design rather than removing ECMP by default.

If a router hashes on source/dest IP only, changing source ports will not change the path. If NAT sits upstream, the 5-tuple hashed by the router may differ from the client's tuple. Tests must reflect this.

**Strong evidence:** S1→D2 and S2→D1 pick next-hop A (confirmed by telemetry), and firewall A logs denies matching those tuples; the two healthy flows take next-hop B. That evidences a problem on **branch A**, without claiming every flow through branch A breaks policy.

## 19. Case Study E — Apparent "Source" Matrix Actually Caused by Split-View DNS

**Simulated context:** internal VLAN10 users access `app.lab.test` fine, while VPN VLAN30 users time out. Initially a one-column matrix looks like a source failure:

| Source | Test by FQDN `app.lab.test` |
|---|---|
| VLAN10 | OK |
| VPN VLAN30 | FAIL-TCP |

### Collecting the Omitted Variable

```text
VLAN10 DNS:
  resolver=10.10.10.53
  app.lab.test -> 10.50.0.21

VPN VLAN30 DNS:
  resolver=10.30.0.53
  app.lab.test -> 10.50.0.22
```

The two tests hit **different destination IPs**, so it cannot yet be called "same destination, different source." Expand the matrix by pinning IPs while keeping hostname/SNI:

| Source \ Dest IP | `10.50.0.21` | `10.50.0.22` |
|---|---|---|
| VLAN10 | OK | FAIL-TCP |
| VPN VLAN30 | OK | FAIL-TCP |

Controlling for DNS reveals **IP column D2 fails across both sources**. The issue likely sits at node D2, routing to D2, or destination policy—not necessarily VPN. Inspect D2, LB/policy, and bidirectional routes.

**Do not assume split-view DNS is misconfigured:** an organization may intentionally serve different IPs to different networks. Check design intent and whether D2 is expected to work. Separate two questions: (a) does DNS return the intended IP per view? (b) is the returned IP actually reachable?

If the two targets represent different CDNs or backends, preserve hostname/SNI/Host when pinning IPs; do not skip TLS verification or call TCP OK full application health.

## 20. Case Study F — Time-Dependent Errors or Wi-Fi Roaming Distorting the Pattern

**Simulated context:** an employee walks between AP-A and AP-B and video calls drop. Stationary colleagues at desks have no errors. Comparing two people at different timestamps makes it easy to log "only source S1 fails," even though S1 experienced transient RF/roaming degradation.

### Matrix with a Time Slice

| Source/condition | Before moving | While moving | After stopping |
|---|---|---|---|
| Laptop S1 on Wi-Fi | Call OK | Audio dropout, packet gap | Call OK |
| Stationary Laptop S2 same SSID | Call OK | Call OK | Call OK |
| Laptop S1 on Ethernet (control if permitted) | Call OK | Not measurable while moving | Call OK |

This is a **source/condition × time** matrix, not purely source × destination. It acts as an auxiliary slice explaining why a source cell looks unstable. To return to source × destination, pick two targets (gateway and call server) and measure concurrently during movement.

Capture before/after BSSID, RSSI/SNR/retries, association/EAP logs, gateway packet loss, routes, VPN, and **when the app detects timeout**. Roaming coinciding with errors could be the cause, a reaction to poor RF, or coincidence; collect captures/logs and controls before concluding.

**Timing trap:** an app may report timeout only after a 5-second heartbeat even though packets started dropping earlier. Never infer the first dropped packet's timestamp straight from the error popup timestamp.

## 21. When to Pivot from Matrix to Business Logs?

A matrix excels at scoping impact. When TCP/TLS cells are all OK yet the application still fails, pivot axes from **network endpoints** to **requests/backends/dependencies**:

| Source/target | TCP | TLS | HTTP/app | Investigation step |
|---|---|---|---|---|
| S1→API-A | OK | OK | HTTP 200 | Healthy control |
| S2→API-A | OK | OK | HTTP 403 | Check identity/policy, tokens, WAF |
| S1→API-B | OK | OK | HTTP 503 | Check upstream, deployment, backend health |
| S2→API-B | OK | OK | HTTP 503 | Reinforces backend/API-B hypothesis |

If only one account receives HTTP `403` from the same API while others get `200`, do not edit routes or firewalls before reading authorization logs and request IDs. If HTTP `503` appears across multiple sources hitting API-B, check backend/dependencies; proxies can emit HTTP codes, so determine the **originator** from logs/tracing.

In microservices, a user request may flow through gateway → service A → service B → database. Each hop has its own IPs, TLS, ports, and timeouts. An initial client→gateway matrix can look **all OK**, while a **gateway/source service → backend destination** matrix exposes the failure. Clearly label **which hop each cell represents** instead of conflating browser-to-proxy reachability with backend health.

### 21.1. Signals to Open a Secondary Matrix

- Clients get HTTP `502/504` from the gateway, with upstream TCP connect timeouts in logs.
- API gateway returns 503 for only one upstream cluster.
- Only application nodes in one AZ fail DNS/database calls.
- One service account gets `403` while another succeeds.
- Jobs on the same worker fail only when targeting object storage in one specific region.

Build the secondary matrix **using the same control rules**, rather than infinitely bloating the first matrix until causes become unreadable.

## 22. Reusable Incident Investigation Matrix Templates

### 22.1. Summary Result Matrix

| Source \ Dest (same conditions) | D1: IP1/TCP443 | D2: IP2/TCP443 | D3: DNS resolver/UDP53 |
|---|---|---|---|
| S1: VLAN10 / Client A | OK, 5/5 | OK, 5/5 | OK, 5/5 |
| S2: VLAN20 / Client B | FAIL-TCP, 0/5 | FAIL-TCP, 0/5 | OK, 5/5 |
| S3: VPN / Client C | UNKNOWN | OK, 5/5 | OK, 5/5 |

**Note:** column D3 tests a **different protocol/target** solely to verify a shared dependency; do not compare it directly against HTTP columns under the same criteria. If not using a DNS column here, create a separate DNS sub-table to avoid mixing units.

`UNKNOWN` cells must state why they were not measured. Never fill OK from "another machine works" without knowing its actual IP/port/URL. A passing ping may be noted as `ICMP OK`, never turning a TCP/HTTPS cell into OK.

### 22.2. Per-Cell Detail Sheet

| Field | Simulated example |
|---|---|
| Ticket/measurement window | INC-NET-008; 2026-12-08 09:00–09:05 GMT+7 |
| Source | LAP-B, `10.10.20.25`, VLAN20, no VPN |
| Post-NAT source IP | Undetermined (need firewall session log) |
| Resolver/DNS answer | `10.10.20.53` → `app.lab.test A=10.50.0.21` |
| Destination | `10.50.0.21:443/TCP` |
| Name/SNI | `app.lab.test` |
| HTTP test | `GET /health`, same test account, TLS verify enabled |
| Sample count and window | 5 new connections over 60 seconds |
| Outcome | 0/5 TCP handshakes succeeded |
| Client evidence | SYN retransmissions, no SYN-ACK in capture |
| Upstream evidence | No firewall/server capture yet |
| Classification | FAIL-TCP, drop point undetermined |
| Hypothesis A | ACL/NAT for VLAN20 |
| Hypothesis B | Return route does not reach source |
| Next test | Capture firewall ingress/egress, server, and check return route |
| Certainty | High on TCP symptom, low on root cause |

### 22.3. Sample Conclusion with Clear Limits

> Within the measurement window, from VLAN20 to both selected application IPs, TCP handshakes failed to complete, while the VLAN10 control succeeded to those exact IPs/ports with the same SNI. DNS from VLAN20 returned the expected IPs. This pattern narrows the incident to paths/policies tied to source VLAN20 or its shared segment; there is **insufficient evidence** to pinpoint the firewall or gateway. The next step is correlating SYN/SYN-ACK at gateway/firewall and server alongside return routes and NAT translations.

A good report never reads simply "Root cause: Firewall" without logs. Confidence must separate **direct observation** from **hypotheses**.

## 23. Decision Flow from Matrix to Next Test

```mermaid
flowchart TD
    A["Users report app connectivity failure"] --> B["Lock source/dest/URL, protocol, timestamp, success criteria"]
    B --> C["Build S1/S2 × D1/D2 matrix with OK and FAIL/UNKNOWN"]
    C --> D{"What pattern do failures follow?"}
    D -->|"By source row"| E["Inspect source VLAN/GW/VRF/VPN/NAT/proxy/ACL"]
    D -->|"By target column"| F["Inspect endpoint, backend, VIP, cert, and target policy"]
    D -->|"Single cell or diagonal"| G["Inspect pair policy, ECMP, return route, NAT state"]
    D -->|"All cells or unstable"| H["Check timing, DNS, shared infra, test setup, and sampling"]
    E --> I["Classify first failing step: DNS, TCP, TLS, HTTP"]
    F --> I
    G --> I
    H --> I
    I --> J{"Do captures/logs prove the failing hop?"}
    J -->|"No"| K["Keep UNKNOWN; measure same flow on both sides of suspected hop"]
    J -->|Yes| L["Draw conclusion and verify expected policy/design"]
    K --> L
    L --> M["Apply approved change; re-test full matrix and business flow"]
```

The flowchart does not discover root causes automatically. A source may use a separate resolver and reach a different IP, so **row patterns must double-check destination variables** before blaming the source. A system can also have multiple simultaneous causes; fixing one layer requires testing subsequent layers for the exact same pair.

## 24. Common Reasoning Mistakes

1. **Comparing source A to a hostname against source B to a different IP.** Verify DNS A/AAAA, SNI, and actual target before calling it "same destination."
2. **Comparing ping on host A against HTTPS on host B.** Protocols, policies, and definitions of success differ; standardize the test.
3. **Concluding "VLAN broken" from one failing host.** Check another host in the same VLAN and a control host on another network.
4. **Calling HTTP 403 a network timeout.** Could be auth/WAF/permissions; read status and application logs.
5. **Treating HTTP 200 from `/health` as full business health.** Health checks may bypass DB, upstream mTLS, or auth.
6. **Ignoring caches, CDNs, proxies, and NAT.** These layers change source/dest IPs and TLS termination points.
7. **Mixing pre-change and post-change results.** Keep timelines clean; avoid mixing cells from different network states.
8. **Treating one traceroute asterisk as a broken router.** ICMP rate-limiting and ECMP probes can mislead.
9. **Counting 100 HTTP/2 requests as 100 connections.** Per-flow fault matrices require real flow counts and 5-tuples.
10. **Assuming a failing column is always the server.** It could be destination policy, network segment, or an LB member.
11. **Assuming a failing row is always the gateway.** It could be DNS view, identity, proxy, or client version.
12. **Changing multiple variables at once.** Makes it impossible to know what fixed the issue and complicates rollback.
13. **Turning UNKNOWN into FAIL by intuition.** Unmeasured means unmeasured; a collection plan matters more than coloring cells.
14. **Testing only the fixed cell.** Skipping regression on healthy cells risks widespread side effects.
15. **Ignoring the return path.** TCP SYN reaching the server with SYN-ACK lost on return still looks like a timeout to the client.
16. **Treating one request as an error rate.** Small sample sizes or sticky connections create misleading impressions.
17. **Ignoring access authorization.** Unauthorized port scanning or load generation can trigger new incidents.
18. **Confusing a DNS resolver returning an RCODE with no IP connectivity.** `SERVFAIL` is a DNS response, not proof UDP/TCP is blocked.
19. **Marking OK-TLS when testing with `--insecure`.** Skipping cert validation alters the test objective.
20. **Omitting who emitted the HTTP response.** `502/503/504` may come from a proxy while the backend failed on another hop.

## 25. Practice Exercises with Answers

**Exercise 1.** Matrix S1/S2 × D1/D2 has S1→D1 OK, S1→D2 OK, S2→D1 timeout, and S2→D2 timeout. Which direction do you investigate first?

*Suggested answer:* Hypothesize S2 source/gateway/subnet/ACL/NAT/VPN/proxy, but lock identical IP/port/routes and test an additional host S3 on S2's network before concluding the entire VLAN is broken. Capture SYNs and check ingress/egress firewall.

**Exercise 2.** Both S1 and S2 succeed to D1, and both report `certificate expired` to D2; host UTC clocks are accurate. What is a good test?

*Answer:* Inspect leaf/chain served at D2 with exact SNI, fingerprint, and Not After; compare with D1; read per-node deployment logs. Do not raise TCP timeouts or change DNS to fix a TLS error.

**Exercise 3.** Only cell S2→D2 fails while the other three pass. Can you declare all of D2 broken?

*Answer:* No. D2 still works from S1. Check source/dest pair policies, NAT, VRF/policy routing, return path, and flow telemetry; test additional sources/targets to corroborate.

**Exercise 4.** Source S1 queries `app.lab.test` and gets IP A, S2 gets IP B. S1 is OK, S2 fails. Has this matrix isolated the source variable?

*Answer:* No; the two sources hit **two different destination IPs**. Record resolvers/views and pin destination IPs with hostname/SNI to complete the matrix, then compare cells.

**Exercise 5.** Traceroute from S2 shows `* * *` at hop 4, yet TCP/443 to D1 still completes. Does that prove hop 4 is dropping traffic?

*Answer:* No. The router may rate-limit ICMP replies while forwarding traffic cleanly. Measure end-to-end outcomes and inspect captures/logs on the suspected hop.

**Exercise 6.** From S2, 10 `curl` attempts yield 8 HTTP 200 and 2 timeouts. Do you mark OK or FAIL?

*Answer:* Mark **DEGRADED/8/10**, defining per-stage failures and window; compare against SLO if one exists. Explicitly note the small sample count instead of asserting a long-term error rate.

**Exercise 7.** 100 HTTP/2 requests succeed from S1 to D1. Does that prove all 100 ECMP flows are healthy?

*Answer:* No. All 100 requests may have shared **one TCP connection**. Assessing per-flow distribution requires tracking distinct connections/5-tuples and actual next hops.

**Exercise 8.** Client→proxy TCP/TLS is OK yet the proxy returns HTTP 504. Where should the next matrix place source and destination?

*Answer:* On the **proxy/source service → backend/upstream** hop keyed by request ID, rather than repeating client→proxy. Capture/log proxy and backend to determine upstream TCP/TLS/HTTP failure.

**Exercise 9.** After fixing a firewall rule, S2→D1 turns OK, while S1→D2 turns from OK to fail. Should you close the ticket?

*Answer:* No. Inspect unintended policy side effects, roll back or adjust per procedure, and run regression tests on the control cells.

**Exercise 10.** A moving Wi-Fi laptop hits timeouts while stationary hosts on the same SSID are fine. Can you conclude roaming caused the failure?

*Answer:* Not yet. Collect before/after BSSIDs, RF/retries, gateway packet loss, association logs, VPN, and app heartbeats; roaming may be a reaction to poor RF rather than the direct cause.

**Exercise 11.** Both sources reach a VIP with TCP/TLS OK, yet HTTP returns 403 only for user account A. What should you check?

*Answer:* Identity/authorization, tokens, WAF, and request IDs; do not prioritize route changes when errors depend on account identity and TCP/TLS already succeeded.

**Exercise 12.** A matrix cell has no logs or tests yet, though a user says "I think it works sometimes." What do you fill in?

*Answer:* **UNKNOWN**, noting who will collect it, when, protocol, and required test. Never infer OK/FAIL from unverified claims.

## 26. Checklist Before Locking Scope and Handing Off Investigation

- [ ] Recorded **business symptom**, timestamp, affected users/devices count, and priority.
- [ ] Identified source with IP/VLAN/SSID/VPN/VRF/gateway, proxy, NAT, and account/driver when needed.
- [ ] Locked **actual destination**: FQDN, resolver, v4/v6 IP, port, protocol, SNI, VIP/backend, and URL/path.
- [ ] Stated **OK criteria** per test type, without confusing ICMP OK with TCP/TLS/HTTP OK.
- [ ] Included at least **two sources and two targets** where feasible, covering healthy controls and failing cases.
- [ ] Each cell records timestamp with timezone, method, sample count, outcome, **first failing step**, or UNKNOWN.
- [ ] Control pairs run under matching conditions; DNS/proxy/cache/identity/IPv6 confounders explicitly noted.
- [ ] **DEGRADED** outcomes show exact sample counts and observed rate/duration, never rounded to OK.
- [ ] Checked matrix by row, column, single cell, diagonal, and time shifts; never treated patterns as causal proof.
- [ ] Separated what was **measured** from hypotheses to test around ACL, NAT, routing, ECMP, LB, or backend.
- [ ] Where a hop is suspected, planned two-sided captures, 5-tuple IDs, and **return path** checks as needed.
- [ ] When TCP/TLS pass yet HTTP/app fails, pivoted to request IDs, gateway/upstream, and auth/backend logs.
- [ ] Avoided `curl -k`, arbitrary firewall openings, or restarts/cache flushes before capturing baseline and gaining approval.
- [ ] After approved changes, re-tested **all relevant cells**, previously healthy controls, and the user-reported workflow.
- [ ] Final report states proven cause, measurement limits, confidence level, owner, and follow-up monitoring metrics.

### Remember with Three Questions

1. **What is shared among the failing cells?** Common source, common destination, common gateway/proxy, same protocol, same account, or same time window?
2. **What differs between a failing cell and the nearest working cell?** One IP, one VLAN, one port, one backend, one return path, or one authentication step?
3. **What is the smallest test that distinguishes two hypotheses?** Pinning DNS/IP, testing from a control source, capturing the same flow on both sides, reading rule logs, or tracing a request ID?

**Conclusion:** A source × destination matrix is how you practice **control-based diagnostics**. It does not magically tell you which firewall, DNS server, or host broke, yet it accurately pinpoints **who fails, to where, when, under which test, and at which layer**. Once variables are controlled, a simple table leads engineers straight to the right capture or log, cuts out blind config edits, and enables verifying recovery across both **previously failing** and **originally working** cells.
