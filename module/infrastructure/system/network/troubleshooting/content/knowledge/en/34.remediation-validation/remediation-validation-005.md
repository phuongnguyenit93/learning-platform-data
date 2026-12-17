# Validating IPv4, IPv6, New Connections, and Existing Connections Where Applicable

A team fixes a firewall so an HTTPS service comes back online. `curl https://api.lab.test/health` returns `200 OK`, and the ticket is marked "resolved." Five minutes later, users on IPv6-capable networks still hit timeouts, while another group holding long-lived WebSockets disconnects mid-session. Testing only a single URL fails to prove the fix works across **all address families, all paths, and all connection lifecycles**.

In this lesson from the **Remediation and Validation** chapter of the **NETWORK_TROUBLESHOOTING** module, we learn to validate remediation with evidence: comparing **before/after**, testing **IPv4 and IPv6** separately when supported by design, verifying **new TCP/QUIC connections and existing connections** where meaningful, and drilling down through DNS, routing, TCP, TLS, HTTP, gRPC, databases, firewalls/NAT, load balancers, and applications. Never treat "one ping/curl succeeded" as proof the fault is gone, and never guess network configuration changes.

> **Conventions and safety:** Addresses `198.51.100.20`, `203.0.113.45`, `2001:db8:100::20`, `10.20.1.10` and names `api.lab.test`/`db.lab.test` are examples, not real targets to probe. Public ranges belong to documentation blocks (RFC 5737/RFC 3849); replace them with authorized endpoints when practicing. Run observation commands only on hosts, containers, VPCs/VNets, VPNs, and services within your authorized scope. Packet captures, load generation, rule edits, connection draining, or production failovers require approval/change owner, load caps, data controls, and rollback. **Never disable TLS verification, open firewalls broadly, or flush conntrack to "test."**

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Build an **IPv4/IPv6 × fresh connection/existing connection** matrix, marking cells **applicable, not applicable, or unverified** according to architecture.
2. Distinguish **DNS A/AAAA, client IP selection, IPv4/IPv6 routing, firewall policies, NAT, and TLS/HTTP apps**; one succeeding never proves the other.
3. Verify new connections across **DNS/IP selection → SYN/SYN-ACK/ACK or QUIC handshake → TLS/mTLS → HTTP/gRPC/DB operation**, using the exact source and target.
4. Verify existing connections over the **same physical TCP/HTTP/2 channel or stream/session** where possible, never confusing "same HttpClient object" with "same socket."
5. Interpret policy differences when **stateful firewalls/conntrack/NAT** keep old flows alive while blocking new connections, or vice versa.
6. Assess how **LB connection draining/GOAWAY, certificate rotation, DNS failover, pool eviction, and server deployments** impact old versus new connections.
7. Apply **positive + negative** checks across multiple sources, zones, address families, and return paths without sacrificing security for HTTP 200.
8. Measure **p95/p99, connection establishment, retries, retransmissions, reset rates, server outcomes, and long-lived session continuity** before/after and across monitoring windows.
9. Design canaries, rollbacks, and quantitative exit criteria; distinguish **issue fixed** from **insufficient test coverage**.
10. Write evidence reports stating limitations, owners, and permitted actions, avoiding side-effecting traffic or hiding errors behind retries.

## 2. The 2 × 2 Matrix: Not a Single "PASS" Verdict

| Test Path | **New Connection** (Fresh TCP/QUIC) | **Existing Connection** (Live Session) |
|---|---|---|
| **IPv4** | IPv4-N: open a new connection post-change; check target IP, route, policy, TLS, app | IPv4-E: keep sending/receiving on an IPv4 socket/session opened before or during change |
| **IPv6** | IPv6-N: open a new IPv6 connection; check AAAA, v6 route, ND/ICMPv6, TLS, app | IPv6-E: keep a long-lived IPv6 session open across change/draining; verify stream/app continuity |

**Every cell must map to an actual measurement**, such as `source pod A → FQDN api.lab.test:443 / TCP + TLS / GET /health`, UTC timestamp, actual destination IP, and policy version. A `200` covers only **the path actually tested**; it never fills all four cells.

### 2.1. When Is Marking N/A Valid?

- The service is **intentionally IPv4-only**, publishes no AAAA/IPv6 listener, and network design excludes IPv6. Both IPv6 cells can be **N/A with rationale and owner sign-off**—neither "IPv6 PASS" nor automatic failure.
- The service uses **request-per-connection** with no supported long-lived sessions; "existing connection" may be N/A for **that specific workload**, while other pools/clients still reuse sockets. Never mark N/A just because `curl` CLI opens one request at a time.
- Clients are IPv6-only traversing **NAT64/DNS64** to an IPv4 backend: validate the **IPv6 client → translation → IPv4 server** path; do not demand native IPv6 replies from the backend if outside design.
- Existing-flow checks matter only when the change can affect live connection routing/policy/sessions; many serverless endpoints run short requests yet still rely on **HTTP/2/gRPC streams, JDBC pools, or proxy upstream connections**.

### 2.2. PASS, FAIL, N/A, and UNKNOWN Must Stay Distinct

| Status | Meaning |
| --- | --- |
| **PASS** | Scoped evidence shows request and network path meet criteria |
| **FAIL** | Valid test reveals an error, SLO breach, or policy violation |
| **N/A** | Architecture/owner confirmed unsupported or unneeded cell |
| **UNKNOWN / NOT TESTED** | Not run or missing telemetry; never treat as PASS |

**Declare remediation complete only when all applicable cells have evidence**, while unauthorized sources remain blocked.

## 3. Model of One Change and Four Validation Flows

```text
                 DNS A -> 198.51.100.20
IPv4 client ----------------------------+
  new socket N4 / live socket E4        |
                                        v
                              L4/L7 LB or firewall
                                        |
                                        v
                                 service backend
                                        ^
IPv6 client ----------------------------+
  new socket N6 / live socket E6        |
                 DNS AAAA -> 2001:db8:100::20

                      Other hops:
     corporate proxy, VPN, NAT, NAT64, WAF, service mesh
```

Each flow can take a **different physical path**. IPv4 may traverse NAT44 and route table A; IPv6 may go directly over default v6 and a separate firewall. LBs may maintain separate listeners, target groups, health checks, and frontends. Even **A and AAAA can point to different CDN POPs**: same hostname, different backend paths.

### 3.1. Examples Where a Fix Only Appeared Complete

**Before change:** IPv4 TCP/443 was denied by an NACL while IPv6 TCP/443 worked. The operator restores IPv4 ingress/egress and tests from a dual-stack laptop getting `200`. **Problem:** the laptop chose IPv6 before and after, so `200` **never proved the IPv4 rule was fixed**.

**After another change:** IPv4 routing is fixed so new SYNs succeed, yet a WebSocket on an **existing TCP connection** through an old LB target resets during rollout. New-connection tests PASS while a **continuity failure** persists. Both cases prove the need to separate **IP family** and **connection lifecycle**.

## 4. Pre-Change Baseline: Capture a Comparable Snapshot

Before modifying configuration (or reconstructing incident evidence if a change already occurred), capture minimal baselines:

| Evidence Category | Pre-Change Data to Record | Rationale |
|---|---|---|
| Symptoms | Error text, error rate, frequency, first/steady/after-idle, UTC time | Accurate comparison |
| DNS | A/AAAA records, TTL/view, resolver, IP actually chosen by app | Prevent fallback/routing confusion |
| Network | Source subnet/zone, selected interface/next hop, policy rule ID, NAT path | Identical scope |
| Transport | SYN/retransmits/RST, socket age, new vs. reused, HTTP version | Know network progress |
| TLS | Hostname/SNI, SAN/trust status, mTLS identity, cert expiry | Never hide faults via verify-off |
| Application | Request ID, HTTP/gRPC status, DB transaction outcome, p50/p95/p99 | Healthy TCP ≠ healthy business |
| State | Conntrack/NAT mappings, active/idle pools, existing LB flows, draining state | Measure live-flow impact |
| Security | Allowed/denied source matrix, WAF/AuthZ, TLS policy | Prevent accidental loosening |
| Change | Rule/config version, approved diff, owner, scope/rollback | Establish causality |
| Observability | Log filters/sampling, captures, clock sync | Missing logs ≠ packet drop |

Never download secrets, private keys, or sensitive payloads. If emergency response skipped a baseline, explicitly note **baseline unavailable** and use a known-good source/canary comparison—never fabricate pre-change numbers.

## 5. What the Service Actually Supports: Family, Transport, Proxy, and Session

Before applying the matrix, lock down the service **contract**:

- **Address families:** Does DNS publish A, AAAA, or DNS64 synthetic AAAA? Does the listener/gateway bind IPv4, IPv6, or dual-stack? Are v6 firewall rules separate?
- **Transport:** HTTPS TCP/443, HTTP/2, WebSocket, gRPC, HTTP/3/QUIC UDP/443, JDBC TCP/5432, UDP DNS/53...? **Do not apply TCP SYN tests to QUIC.**
- **Application semantics:** one-shot reads, side-effecting POSTs, streaming RPCs, long-polling, push notifications, DB transactions, or subscriptions.
- **Connection ownership:** browsers, JVM client pools, API gateways, proxy sidecars, gRPC channels, HikariCP, load balancers, managed NAT.
- **Network source:** real endpoints/users/Pods/VMs/VPNs/branch regions; source policies/routes may differ from where validation commands run.
- **TLS termination:** client→edge and edge→backend can be **two separate TLS sessions** with distinct certs and policies.
- **Change scope:** DNS, security policy, routing, LB targets, TLS certs, CNI, NAT, proxy retries, timeouts, IPv6 enablement, or server deployments.

A test unaware of **whether the client uses a proxy or direct path**, or which IPv4/IPv6 address it hit, is just a "smoke test" and must be labeled accordingly.

## 6. DNS A/AAAA and Happy Eyeballs: One URL Hides Two Paths

### 6.1. Name Resolution Differs from Connection Selection

```text
URL: https://api.lab.test/orders

DNS A     -> 198.51.100.20
DNS AAAA  -> 2001:db8:100::20

Application:
  getaddrinfo / custom resolver -> candidate addresses
  address selection/fallback     -> choose actual endpoint
  TCP/TLS request                -> remote IP actually used
```

A `dig AAAA` result proves DNS holds an IPv6 record, **not** that the real app used IPv6. Many clients implement **Happy Eyeballs**: racing or alternating IPv6 and IPv4 attempts per policy to cut latency; if IPv6 fails, the client falls back fast to IPv4 and returns 200. That **availability feature** masks IPv6 failures during validation if you only inspect final HTTP status.

### 6.2. Distinguishing Five Possibilities

| Observation | Proper Interpretation |
|---|---|
| DNS has only A | IPv4 path is active unless DNS64/proxies/architecture transform it |
| DNS has A and AAAA | Two candidates; determine which IP transport actually used |
| `curl -4` succeeds | Evidence for IPv4 from **that curl/source**, not all clients |
| `curl -6` fails | Could be v6 route, resolver, IPv6 source, proxy, listener, TLS, or app; isolate by hop |
| Default GET succeeds | Unknown whether v4 or v6 without remote IP/connection event |
| IPv6-only uses DNS64 | AAAA may be synthetic going via NAT64 to IPv4 backend; test **designed path** |

Never delete AAAA records just to "get the site up" without evidence: that effectively **disables IPv6 service** and hides root cause. If temporarily disabling during an incident, treat it as an **owned change with rollback** and report lost IPv6 support.

### 6.3. Split-Horizon DNS and Multiple Sources

Internal names can resolve to private IPs on VPN and public IPs on the Internet; each zone/subnet/Pod may use different resolvers, search suffixes, and caches. During validation, record DNS answers **from the real source**, selected remote IPs, and TTL changes. A DNS answer from a bastion outside the VPN does not represent production containers. Never use `--resolve` to force a pass while ignoring broken split DNS: under forced targets, DNS checks must be marked **N/A for that probe** and validated separately.

## 7. Validating Fresh IPv4 Connections: Confirm the Exact 5-Tuple First

### 7.1. Every New TCP Connection Starts with SYN

```text
Client src 10.20.1.10:49152 -> server 198.51.100.20:443, TCP
  SYN         ---> 
              <--- SYN, ACK
  ACK         --->
  TLS ClientHello (if HTTPS) --->
              <--- TLS response / handshake completion
  HTTP request --->
              <--- HTTP response
```

If SYN leaves with no SYN-ACK/RST, check routing/ACL/NAT/return path. If RST arrives immediately on connect, check listeners/ports/rejects; once TCP completes, move to TLS/HTTP. Layer-4 `connect()` passing **does not prove** TLS hostnames match or business APIs return valid results.

### 7.2. Linux/macOS `curl -4` from an Authorized Source

```bash
# api.lab.test is a placeholder; replace with an authorized valid service.
# Each new curl invocation typically creates its own connection in-process.
curl -4 -sS -v --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'family=IPv4 remote=%{remote_ip} local=%{local_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.test/health
```

Log the **actual remote peer**, status, and timings. `%{time_connect}`, `%{time_appconnect}`, and `%{time_starttransfer}` are **cumulative timestamps from request start**, not durations to add up. If routed via an HTTP proxy, `remote_ip` may be **the proxy**, and `-4` may constrain only the proxy hop; check proxy CONNECT/upstream logs and never silently bypass mandatory proxies. Use safe probes like `GET /health` when approved by the owner.

### 7.3. Pinning IPv4 Destination While Preserving Hostname and TLS SNI

```bash
# Only in authorized labs/endpoints after DNS is validated separately.
curl -4 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:198.51.100.20' \
  https://api.lab.test/health
```

`--resolve` maps the hostname to a specific IP for that curl run while preserving the URL hostname for SNI, HTTP `Host`, and certificate validation. It **bypasses normal DNS resolution for that entry**, so it cannot prove DNS is fixed. If an HTTP proxy is active, overrides may not steer upstream as expected; verify output and proxy logs.

### 7.4. When HTTP Endpoints Sit Behind a CDN/LB

The remote IP seen by clients is the LB/CDN edge, not necessarily a backend VM/Pod. Proving a "cloud backend fix" requires request IDs, edge/ingress logs, actual targets, and upstream statuses. An edge `/health` 200 can come **from edge cache** or the gateway without touching the repaired path; choose test endpoints with clear contracts and distinguish cache hits from origin paths.

## 8. Validating Fresh IPv6 Connections: DNS, Routing, ICMPv6, and Transport

### 8.1. IPv6 Is Not Just "IPv4 with Colons"

IPv6 maintains separate routing tables, source-address selection, Neighbor Discovery (ND), Router Advertisements (RA), SLAAC/DHCPv6 per environment, and independent firewall rules. Across VPNs, transit hubs, clouds, and LBs, IPv6 may bypass NAT44 yet **still traverse firewall/route policies**. IPv4 working does not rule out IPv6 failures.

```bash
# Strictly on authorized Linux hosts/network namespaces.
ip -6 -brief address show
ip -6 route show
ip -6 route get 2001:db8:100::20
ip -6 neigh show

# Force IPv6 via hostname; never disable certificate verification.
curl -6 -sS -v --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'family=IPv6 remote=%{remote_ip} local=%{local_ip} code=%{http_code} total=%{time_total}\n' \
  https://api.lab.test/health
```

`2001:db8:100::20` is a documentation IP, not a real route. Run route lookups against an **authorized real IPv6 address**. If a host lacks a suitable IPv6 global/ULA route, `Network is unreachable` fails prior to TCP handshake; do not blame destination firewalls.

### 8.2. Pinning IPv6 Remote IP While Preserving URL Hostname

```bash
# IPv6 syntax in --resolve wraps literal addresses in [ ].
curl -6 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:[2001:db8:100::20]' \
  https://api.lab.test/health
```

When running against an authorized lab IP, verify output hits the **IPv6 remote peer**. Never call `https://[2001:db8:...]/` directly to test hostname certificates containing only DNS SANs; that produces **TLS hostname mismatches** unrelated to routing. IPv6 link-local `fe80::/10` requires an interface scope; never try calling Internet hosts with link-local literals.

### 8.3. ICMPv6 Is Essential—Never Open or Block Indiscriminately

ICMPv6 powers Neighbor Discovery, Router Advertisements, and `Packet Too Big` for PMTUD. Blocking all ICMPv6 can let **IPv6 pass small responses while hanging on large transfers**, or break next-hop resolution. Never open all inbound blindly either; owners permit required ICMPv6 types/codes per policy and RFC standards, checking both directions.

### 8.4. DNS64/NAT64: A Different Validation Model

An IPv6-only client can query AAAA and receive a synthetic IPv6 address from DNS64 for an IPv4-only server. Packets hit a NAT64 gateway and translate to the IPv4 backend. Never mark the service "IPv6 broken" just because the backend **has no IPv6 listener**. Validate v6 client resolution/routing, NAT64 translation, IPv4 backend receipt/reply, and return paths. If NAT64 is outside design, mark N/A or FAIL per **owner-confirmed service contract**.

## 9. Reproducible Fresh-Connection Validation Form

| Field | IPv4-N | IPv6-N |
|---|---|---|
| Source host/interface/namespace | Record actual | Record actual |
| DNS answer | A + selected IP | AAAA/DNS64 + selected IP |
| Route/next hop | IPv4 FIB | IPv6 FIB/ND |
| Source IP/port | IPv4 tuple | IPv6 tuple |
| New connection proved | SYN or new socket event | SYN or new socket event; QUIC handshake if UDP |
| TLS SNI/Host/ALPN | Record cert/HTTP version | Record cert/HTTP version |
| Application response | HTTP/gRPC/DB business operation | Equivalent same contract |
| Return path + firewall | Bidirectional flows | Bidirectional flows, ICMPv6 policy |
| Duration/error | Connect/TLS/TTFB/total | Connect/TLS/TTFB/total |
| Evidence | Client/edge/server trace + capture | Client/edge/server trace + capture |
| Result | PASS/FAIL/N/A/UNKNOWN | PASS/FAIL/N/A/UNKNOWN |

A test differing only by IP family that **hits different backends** still helps localize faults, yet is not a clean baseline for p99 comparisons. Document differences (route zone, CDN PoP, proxy, target) to avoid blaming IPv6 protocol overhead unmeasured.

## 10. Distinguishing "New Physical Connection" from "New HTTP Request"

The following are **new logical requests** yet **not necessarily** new TCP connections:

- Browser sending another GET on an existing HTTP/1.1 keep-alive socket.
- HTTP/2 or gRPC opening a **new stream** over the same TCP/TLS channel.
- Java OkHttp/Apache HttpClient borrowing an already-established pooled connection.
- HikariCP lending a logical `Connection` backed by a reused physical DB TCP socket.
- An HTTP proxy holding the client TCP session while opening a fresh backend TCP socket.
- QUIC using Connection IDs and potentially migrating UDP 4-tuples—do not equate a new tuple with a new QUIC connection.

**Evidence required to claim "fresh":** OS/client connection events, new SYN/sequence on the exact interface, source ephemeral port (with timestamp), TLS handshake metadata, and server/proxy connection IDs. A new `curl` process usually opens its own socket, yet behind proxies, connection relays, or interceptors, the backend **may still reuse another upstream connection**. Define "new" at **the exact connection boundary** under remediation.

## 11. Validating IPv4-E / IPv6-E: Existing Sessions Spanning the Change

### 11.1. "Existing" Tests Must Actually Reuse the Same Connection

Suppose an app keeps a WebSocket on TCP/443, a streaming gRPC RPC, a long-lived HTTP/2 channel, or a pooled JDBC socket. Testing "existing" is valid only when tracking **the exact physical session or stream potentially impacted by the change**, not invoking the FQDN from a new process.

```text
t0: Establish TCP C1 (IPv4 or IPv6) -> TLS -> application stream
t1: Verify C1 exchange of authorized heartbeat or read-only event
t2: Apply approved firewall/route/LB/cert change
t3: Continue exchange on SAME C1 and observe sequence + app outcome
t4: Wait within defined validation window; check resets/retransmissions
t5: In parallel, create fresh C2 and verify new connection
```

Holding an **old session** across a change differs from opening a **new post-change session and letting it go idle**. Test both if the incident involves idle-stale or long-lived flows. Sessions started **before a change** may stay on old NAT/conntrack entries while sessions started **after** use new policies. If holding old C1 isn't feasible in your environment, mark **NOT TESTED** with limitations rather than inventing "existing PASS."

### 11.2. An HTTP/2 Stream Is Not a Separate TCP Connection

Over one HTTP/2 TCP/TLS channel, many new streams can open while TCP C1 remains old. Testing **"new RPC over old channel"** validates channel reuse, **not creating a new TCP connection C2**. Similarly, WebSocket PING/PONG checks socket liveness without confirming business subscriptions/state survived; send an authorized business message and verify sequence/data integrity.

### 11.3. Long-Lived Checks Require App Validity, Not Just TCP ESTABLISHED

| Workload | What "Existing" Means | Acceptance |
|---|---|---|
| WebSocket | Same TCP/TLS websocket session | No abnormal disconnect; ordered app messages, auth still valid |
| gRPC server-stream/bidi | Same channel and stream/RPC per contract | No out-of-policy `UNAVAILABLE`, stream data/heartbeats/deadlines hold |
| HTTP/2 long-lived | Same TCP C1 and active streams | In-flight streams finish or drain per contract |
| JDBC | Same physical DB session | Read-only query/transaction succeeds, no stale pool borrow |
| MQTT/TCP | Same client session/keepalive semantics | Session/publish/subscribe match QoS and policy |
| SSH/VPN TCP tunnel | Same authorized session | Bidirectional data flow stable, not just control state |
| HTTP/3 QUIC | Same logical QUIC connection/Connection ID where trackable | Stream continuity/path validation per protocol, not TCP socket tests |

Never use real writes, charges, emails, or orders to test "connection continuity" without safe test endpoints and owner approval.

### 11.4. Parallel Old/New Tests Can Alter Idle Behavior

Frequent application heartbeats can **keep firewall/NAT state alive**, hiding a "fails after 10 min idle" fault. To test persistence *across idle*, separate **active long-lived** (continuous valid traffic) from **idle long-lived** (no app data until post-idle request). Never merge those two outcomes; TCP keepalives or HTTP/2 PINGs may still reset timers. Respect data limits and load caps.

## 12. Old Connections Live While New Ones Fail: Stateful Policies and Conntrack

### 12.1. Stateful Firewalls Can Keep Allowing Old Return Flows

Rule edits often apply differently to **new** versus **established/related** flows depending on hardware, connection tracking, rule evaluation, policy commits, and state flushing. For example:

```text
Before change:
  Client A -> Server:443 TCP C1 established
  Firewall conntrack C1 = ESTABLISHED

After new ingress rule changed to deny new source B:
  Existing C1 may continue if ESTABLISHED path accepted
  Fresh SYN C2 from B may be rejected
```

Conversely, if a policy engine re-evaluates every packet, reallocates state, or clears state tables on commit, **existing C1 may drop too**. Never assume every vendor or cloud SG handles rule changes identically. An active old connection **never proves** a rule permits **opening new connections**.

### 12.2. Separating the Evidence

| C1 Existing | C2 Fresh | Priority Hypothesis |
|---|---|---|
| PASS | FAIL | New SYN blocked by policy/route/target/port/listener; established state still flows |
| FAIL | PASS | C1 stale, conntrack/NAT/LB reset, route failover, draining; new path recovered |
| PASS | PASS | Positive across both states; still check family, app, and negative cases |
| FAIL | FAIL | Shared route/policy/target/TLS/app fault or two distinct causes |
| UNKNOWN | PASS | Only new tested; cannot claim session continuity |

**Two outcomes never prove a single cause**: old fail + fresh pass can also come from a backend deploy closing old WebSockets, TLS/session expiry, stale proxy pools, or idle mapping timeouts—not solely conntrack.

### 12.3. Inspecting Conntrack on a Linux Gateway When Authorized

```bash
# Read-only; may require root and expose multi-tenant IP data.
sudo conntrack -L -p tcp 2>/dev/null | head -n 40
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
ss -tanopi
```

Inspect the exact **network namespace/gateway**, matching pre/post-NAT 5-tuples, session timestamps, and kernel counters. `conntrack -L` output can be massive and sensitive; scope output per permissions. Never run `conntrack -F`/`-D`, wipe state tables, or restart firewalls to force "fresh" tests, as doing so disrupts other flows and invalidates before/after comparisons.

## 13. NAT and Return Paths: Both Directions for New and Existing

### 13.1. NAT Mapping Is Per-Flow State

```text
Client private IPv4:
  10.20.1.10:51000  -> 198.51.100.20:443
NAT public translation:
  203.0.113.45:62001 -> 198.51.100.20:443
Backend reply:
  198.51.100.20:443 -> 203.0.113.45:62001
NAT reverse translate:
  198.51.100.20:443 -> 10.20.1.10:51000
```

These tuples are illustrative. If new outbound routing shifts to NAT gateway B while C1 state lives on NAT A, **existing flows can time out** even while **new C2 creates mappings on B** and succeeds. With active-active/HA NAT, never assume state sync and return symmetry without verifying the design.

### 13.2. Validating Route/NAT Changes with Both Old and New

- **New IPv4:** capture source SYN, confirm intended NAT egress, record pre/post-NAT tuples, confirm backend receipt and reply returning to the mapping.
- **Existing IPv4:** after route failover/change, does C1 keep its tuple/state or reset? If design **permits resets**, acceptance requires owner approval and idempotent client reconnect—never label a disconnect "seamless."
- **Native IPv6:** may avoid NAT44 while still traversing stateful firewalls/routes. If NAT66/NPTv6 or proxies apply, validate translated addresses/prefixes per design instead of assuming "IPv6 has no NAT."
- **NAT64:** IPv6 client→gateway→IPv4 backend requires inspecting **both address families** and translation mappings/return paths; a `curl -4` from another host does not represent it.

### 13.3. Diagnosing Asymmetry

Clients can reach the server while replies return via another path through a firewall lacking conntrack/NAT state, causing timeouts. Check **exact pre/post-translation addresses at each hop**, backend route lookups for the seen source, return-path policies, and SYN/SYN-ACK captures. Never just open ingress firewalls when SYN arrived and replies failed to return.

## 14. Load Balancers, Proxies, and Connection Draining

### 14.1. L7 Proxies Maintain Two Distinct Connections

```text
Client -- TCP/TLS frontend C1 --> LB/Proxy -- TCP/TLS backend C2 --> Server
                   |                            |
            IPv4 or IPv6?                IPv4 or IPv6?
            old/new state?               old/new state?
```

A dual-stack LB can accept an **IPv6 frontend** and talk to an **IPv4 backend**, so end-to-end checks must log **address family per leg**. Fixing an IPv6 listener does not prove backends speak IPv6; backends may be intentionally IPv4-only. Proxies can also preserve frontend C1 while cycling upstream C2, or vice versa.

### 14.2. Deployment Draining Makes "Existing" Differ from "New"

During LB reloads/rollouts, terminating backend Pods/VMs accept **no new connections** while finishing **in-flight streams** during a drain window. HTTP/2 `GOAWAY` signals clients to shift new streams onto fresh connections; WebSockets/gRPC streams may terminate when the drain window expires. Some ingresses/LBs actively close idle frontend sockets. Match acceptance to the **deployment contract**: e.g., "existing streams finish within 60s" or "clients reconnect within 3s with zero lost events" instead of claiming sockets live forever.

### 14.3. LB Target Health Can Skew Tests

New connection probes may land on **healthy target A** while an existing stream stays pinned to **terminating target B**, naturally producing different outcomes. Log target ID/zone/version per connection, proxy response flags, and request IDs. A `/health` 200 served by the proxy might not hit backends at all; validate using endpoints hitting real dependencies.

### 14.4. Idle Timers Can Hide Existing-Flow Bugs

A 2-minute "existing" test fails to validate fixes for **connections failing after 15 minutes idle**. Match the incident's actual duration and timers across client pool retention, proxy upstream idle closes, and OS keepalives. Never crank up frequent heartbeats to "stop failures" and claim root fix; heartbeats keep state alive and mask the bug.

## 15. TLS Certificates, SNI, and New Handshakes vs. Old Sessions

### 15.1. Certificate Rotation Often Affects Only New Connections

An **already established** TLS connection does not renegotiate certificates on each HTTP request. If a rotated certificate deploys with a bad chain/SAN/trust policy, live C1 keeps returning HTTP 200 while **fresh C2 TLS handshakes** fail with `SSLHandshakeException`/verify errors. Testing only existing connections **misses broken cert rollouts**.

Conversely, changes that restart proxies or close sessions can reset C1 even while C2 TLS passes. Never treat `200 OK` on C1 as proof that the listener serves the right new certificate.

### 15.2. TLS Session Resumption Is Not Always a Full Handshake

Fresh TCP C2 may resume TLS via session tickets/PSK; a new TCP socket **does not always perform a full certificate handshake with identical validation**. When validating a **new certificate chain**, run checks that actually receive and verify the peer certificate on a fresh handshake per stack, accounting for resumption, SNI, and proxy TLS termination. Never disable resumption or tweak production TLS settings just to inspect certs.

### 15.3. Validate by Hostname Without Bypassing Verification

```bash
# Ensures trust chain checks match the host/cert store; endpoint is illustrative.
curl -4 -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health
curl -6 -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health
```

Never use `curl -k`, `--insecure`, trust-all `X509TrustManager`, or disabled hostname verifiers to turn tests "PASS." Where mTLS is configured, validate client cert/identity within permissions without printing private keys or tokens. If C1 hit origin directly while C2 goes through a different proxy post-DNS-change, comparisons are invalid unless you record the **TLS termination point**.

## 16. DNS Failover and Pooled Connections: TTL Expiry Does Not Move Old Sockets

```text
t0  api.lab.test A -> 198.51.100.20   (old edge A)
t1  Client opens TCP C1 to old edge A
t2  DNS change -> 198.51.100.21        (new edge B)
t3  Existing C1 may still talk to A
t4  Fresh TCP C2 after DNS refresh may connect to B
```

An HTTP client pool or gRPC channel can **hold sockets open to the old IP long after DNS TTL expires**. Client/OS/JVM caches also retain A/AAAA entries; `dig` returning the new IP on a bastion does not prove apps left the old endpoint. For DNS rollouts, track **time-to-converge** across client resolvers, observed new remote IPs, connection ages, and old-target decommission policies.

**Two-sided acceptance:** new connections pick the intended target per DNS/policy (allowing for TTL/caching), while existing connections to the old target **drain or reconnect within agreed limits** without business loss. Never terminate old backends immediately upon updating DNS while valid long-lived connections persist.

## 17. Java HTTP Clients, JDBC, and gRPC: Verifying True Connection Reuse

### 17.1. JDK HttpClient, Apache, OkHttp, Reactor Netty

In Java, **the same client object** does not guarantee the same TCP socket. HTTP pools evict/recycle, HTTP/2 multiplexes, and proxies hold separate backend sockets. When validating:

| Stack | New Connection Check | Existing Connection Check |
|---|---|---|
| JDK `java.net.http.HttpClient` | New client/process or instrumentation confirming new socket event, IPv4/IPv6 remote IP | Multiple HTTP calls over confirmed reused socket; inspect `HttpRequest.timeout`, exception causes |
| Apache HC4/HC5 | Connection manager events, new TCP/TLS session, pool lease | Same pooled physical connection, stale validation/eviction, connection age |
| OkHttp | `EventListener.connectStart`, `secureConnectStart`, remote IP family | `connectionAcquired` reuse, response header events, reset/fail timings |
| Spring `RestTemplate` | Underlying HTTP library and request factory | Factory/pool object is insufficient; track physical connection ID |
| Spring `WebClient`/Reactor Netty | Channel connected/remote IP, `ConnectionProvider` metrics | Same Netty channel, HTTP/2 streams, pending acquire vs. network timeout |
| gRPC Java | New channel/transport ready + RPC deadline | Same HTTP/2 transport and streaming RPC, GOAWAY/keepalive and reconnect |
| JDBC/HikariCP | New physical driver TCP/TLS/auth session | Existing DB server session ID, borrowed physical socket, transaction outcome |

**Never kill production connections** to force "new" tests: you risk dropping transactions or streams. Use an isolated approved canary pool or fresh synthetic client process, verifying a genuine new SYN/QUIC handshake from the exact source.

### 17.2. HTTP Retries Can Mask FAIL as Surface PASS

A logical GET may hit stale C1, transparently open C2, and return 200—yet first-attempt failure rates rise. A logical POST may write to the server on C1, lose the response, and retry on C2, causing duplicates. Measure **attempts per logical operation**, reset/retry causes, server business outcomes/idempotency, and p99—not just user-visible status.

### 17.3. Testing Existing JDBC Connections

Calling `DataSource.getConnection()` on HikariCP does not open a new TCP connection by default: it borrows a logical wrapper backed by an existing physical session. Proving an existing physical DB session survived a change requires the DB session/connection ID, socket tuple, and an **authorized read-only query** from the borrower. Borrowing and returning does not guarantee subsequent borrows grab the same physical socket (pool selection, `maxLifetime`, validation). Never hold transactions/pool connections open for hours just to test if it starves DB capacity.

## 18. gRPC, WebSocket, and QUIC: Protocol-Specific Continuity

### 18.1. gRPC HTTP/2

A new unary RPC can travel over an **existing channel**. Testing "fresh network connection" requires instrumentation or creating a new channel transport (in a separate canary); testing "existing" requires sustaining a stream exchanging business events/acks per contract. `withDeadlineAfter` sets the **RPC deadline**, not HTTP/2 channel retention. `waitForReady` queues RPCs waiting for `READY` rather than proving new TCP handshakes occurred on demand.

gRPC `GOAWAY` may indicate graceful draining or ping-abuse policy enforcement. When draining is expected, acceptance requires **in-flight RPCs finish and new RPCs shift to a new channel within SLO**. If bidi streams demand zero interruption, verify dedicated reconnect/replay-offset logic—never mark full stream continuity "PASS" from a unary gRPC health check.

### 18.2. WebSocket

WebSocket upgrades HTTP or uses extended CONNECT (by HTTP version) into a bidirectional connection. `GET /health` does not verify WebSocket keepalives, auth refreshes, subscription delivery, or LB drain behavior. Use an **authorized synthetic WebSocket session** reading/receiving traceable messages while tracking connection IDs and close codes. Never broadcast fake messages into production topics if consumers trigger side effects.

### 18.3. QUIC / HTTP/3

QUIC runs over **UDP**, carries Connection IDs, and supports path migration. A new UDP source port **is not necessarily** a new QUIC connection: it may be the same logical connection migrating paths. Conversely, a new HTTP/3 request over the same QUIC connection is still reuse. Check:
- New QUIC handshakes vs. new streams vs. connection migration.
- Actual UDP/443 path, NAT UDP timeouts, negotiated protocol.
- App response and security/TLS policies.
- Whether proxy/CDN fell back from HTTP/3 to HTTP/2.

**Never use TCP `SYN/FIN/RST` to evaluate HTTP/3.** Default `curl -4` might not even exercise QUIC unless built and configured for HTTP/3; always log the actual negotiated protocol within scope.

## 19. IPv4/IPv6 MTU and PMTUD: "Small Requests OK" Is Insufficient

A `GET /health` returning 32 bytes can succeed while real payloads over VPN/IPv6 stall due to Path MTU Discovery, tunnel overhead, TCP MSS, or blocked ICMPv6 `Packet Too Big`. IPv4 may rely on ICMP `Fragmentation Needed` when DF is set; IPv6 routers do not fragment forwarded packets like IPv4, making **PMTUD/Packet Too Big paths especially critical**.

### 19.1. Controlled Payload-Size Testing

| Test | What It Rules Out | Caution |
|---|---|---|
| Small health response | Basic DNS/connect/TLS/app path | Does not prove bulk transfers |
| Medium authorized payload | HTTP body transfer / path MTU | Avoid loading sensitive endpoints |
| Large file / read-only stream | Sustained transfer, MSS/PMTUD/backpressure | Cap size, rate, and duration |
| Same payload IPv4 vs. IPv6 | Family-specific MTU/path differences | CDN/backend targets may differ |
| New vs. existing streaming | Connection migration/draining and body continuity | Verify retry/resume semantics |

If SYN/SYN-ACK/ACK and TLS complete and small requests pass while large IPv6 responses stall, do not randomly edit hostnames/SNI or inbound SGs. Look for retransmissions, MSS, ICMPv6 Packet Too Big, firewall policies, and multi-point captures. Never lower MTU system-wide by guesswork; if needed, handle as a controlled change.

## 20. Kubernetes and Service Mesh: "New" at Client Is Not "New" at Backend

```text
Client Pod A
   |
   | IPv4 or IPv6 TCP to Service / sidecar
   v
Service/Proxy (may terminate TLS/H2)
   |
   | Upstream new/reused connection to Pod B (possibly other family)
   v
Backend B
```

- **Service ClusterIP/EndpointSlice:** check IP families on the Service and endpoints, `targetPort`, readiness, routing/NetworkPolicy/CNI. A dual-stack Service may configure `ipFamilies`/`ipFamilyPolicy`, yet never assume every Pod listener binds dual-stack.
- **Sidecar/mesh:** client→sidecar and sidecar→backend are distinct connections. A client's gRPC HTTP/2 channel may be healthy while the upstream proxy pool is stale.
- **Deployment/drain:** old Pod B may be terminating; new connections hit Pod C while old streaming RPCs on B reset. Validate configured grace/termination/trailing stream contracts.
- **NetworkPolicy:** ingress/egress rules can differ between IPv4/IPv6 and Pod labels; a privileged toolbox Pod carries different policies than the app Pod and cannot represent it.
- **Readiness:** new sockets can connect to a `Ready` endpoint whose DB dependency isn't ready; tests must exercise the actual operation contract.

In Kubernetes, separate **"client container reaches Service IP"** from **"backend Pod receives request"**, correlating EndpointSlices, selected backends, proxy flags, and request IDs—never relying solely on `Pod Ready` or an open Service port.

## 21. VPN / Hybrid / Cloud: Each Direction and Family Has Distinct Routes

Environments span branch IPsec tunnels, private cloud subnets, public LBs, and remote-access VPNs. Routing can vary independently by family: cloud transit/hubs may propagate IPv4 without IPv6, or route IPv6 over another tunnel/hub. IKE/Child SA and BGP neighbor `Up` **never prove** IPv6 forwarding or session continuity across old/new connections.

```text
Branch client IPv4 -> VPN A -> cloud IPv4 subnet -> backend
Branch client IPv6 -> VPN B or native IPv6 route -> cloud IPv6 backend
                         ^ depends on actual architecture
```

Inspect **effective routes at source/hub/destination**, return routes to the selected source IP, Child SA traffic selectors for policy-based VPNs, NAT-T/conntrack state, BGP advertised/learned/installed FIBs, cloud SG/NSG/firewall rules, and flow logs. Never assume AWS, Azure, and GCP share identical route priorities or stateful semantics; verify against the **exact product** within your permissions.

During VPN failover, new C2 may pick Tunnel B and succeed while existing C1 on Tunnel A loses state. Unless the service contract promises stateful seamless failover, acceptance covers **reconnect time, lost messages/transactions, and rollback**, rather than demanding old C1 survive indefinitely against design.

## 22. Negative Tests: Fixes Must Not Open Security Holes

Testing only valid sources and seeing `200` misses an overly broad rule. Before and after changes, design owner-approved **positive and negative controls**:

| Type | Valid Test Example | Expected Outcome |
|---|---|---|
| Positive source | Authorized app Pod/office VPN user → TCP/443 | New/existing per contract, business op OK |
| Negative source | Canary identity/subnet **authorized to test deny** | Remains denied at the right layer/rule |
| Negative method | Identity unauthorized for admin API | AuthZ 403 per app policy, not replaced by firewall drop |
| TLS negative | Client lacking trust/client cert in controlled lab | TLS/mTLS fails per policy |
| Wrong port | Unpublished TCP port | Not accidentally listening/allowed |
| IPv6 exposure | Unintended IPv6 listener/policy | Zero unintended public exposure |
| Proxy bypass | Direct path forbidden by policy | Does not bypass WAF/egress proxy |

**Negative testing does not mean port scanning or attack simulation.** Send only minimal requests from authorized test identities/canaries—never scan `/24` ranges or flood bad credentials. Negative PASS means **security held**, not "sent illegal packets." If unauthorized to run active deny probes, mark UNKNOWN and audit effective policies within permissions, stating limits.

## 23. Read-Only Linux Tools: Same Source, Same Time, Exact IP Family

### 23.1. Route, DNS, and Network Namespace Snapshots

```bash
# Run these read-only checks on the exact authorized host/Pod/namespace.
date -u +'%Y-%m-%dT%H:%M:%SZ'
hostname
ip -brief address
ip -4 route show
ip -6 route show

# Replace documentation IPs with real authorized IPs.
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

getent ahosts api.lab.test
getent ahostsv4 api.lab.test
getent ahostsv6 api.lab.test
# If systemd-resolved is active:
resolvectl status
resolvectl query api.lab.test
```

`getent`/`resolvectl` may use different resolvers/caches than a Java app with custom DNS, proxies, or DoH. They serve as **cross-checks**, not replacements for app connection events. For containers, enter the exact network namespace when authorized; node routing does not equal Pod routing.

### 23.2. Socket State and TCP Timers

```bash
# Socket state; PID/process visibility depends on permissions.
ss -tna
ss -tnpi
ss -nto

# Read-only sysctls; OS values do not alter LB timers.
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
```

`ss` shows local TCP state; `ESTABLISHED` **does not guarantee** NAT/firewall/LB state survives at every hop. A `TIME-WAIT` socket from an earlier connect does not confirm the latest probe passed. For IPv6, inspect real IPv6 addresses/sockets rather than assuming IPv4 sysctls govern them.

### 23.3. Bounded Packet Captures

```bash
# Captures both IPv4 and IPv6 TCP/443 if bound to the right interface.
# Only when the owner authorizes packet capture here.
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and port 443'

# When IPv6 ND/PMTUD is relevant:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'icmp6'

# For HTTP/3 or QUIC over UDP:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'udp and port 443'
```

To prove **new TCP**, look for a fresh SYN rather than retransmissions on the same tuple; to prove **existing C1**, match pre-change tuple/sequence/connection ID and timestamps. Filters must cover both IPv4 and IPv6 properly; never capture production traffic unbounded. Offloading (GRO/TSO), dropped frames, NAT/sidecar translations, and clock skew mislead one-sided inference.

## 24. Windows and macOS: Do Not Let Probes Diverge from App Paths

### 24.1. Windows PowerShell

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
Get-NetTCPConnection -State Established

# Probes generate DNS queries/TCP connects; use authorized targets only.
Resolve-DnsName api.lab.test -Type A
Resolve-DnsName api.lab.test -Type AAAA
Test-NetConnection -ComputerName api.lab.test -Port 443 -InformationLevel Detailed
```

`Test-NetConnection` does not automatically force IPv4/IPv6 when an FQDN publishes both; inspect `RemoteAddress` and test authorized literal addresses when validating transport family. `Test-NetConnection` checks TCP only, **not TLS handshakes or HTTP business calls**. Behind corporate proxies, per-app VPNs, or WFP policies, terminal paths can differ from app paths.

### 24.2. macOS

```bash
date -u
ifconfig
netstat -rn -f inet
netstat -rn -f inet6
route -n get 198.51.100.20
route -n get -inet6 2001:db8:100::20
scutil --dns
netstat -anv -p tcp
```

Scoped routes, `utun*` Network Extension VPNs, and per-app routing can make terminal routing differ from the failing app. To validate a macOS app, inspect authorized app logs, connection IDs, and OS network diagnostics instead of extrapolating solely from terminal `curl`.

## 25. `curl` Timings and HTTP Semantics: Never Double-Count

```bash
# One authorized small request; each new process normally opens a fresh transport.
curl -4 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} status=%{http_code}\n' \
  https://api.lab.test/health
```

`time_namelookup`, `time_connect`, `time_appconnect`, and `time_starttransfer` are **cumulative from transfer start**. Never sum all four values to estimate total latency. Example:

```text
time_namelookup    = 0.050 s
time_connect       = 0.130 s
time_appconnect    = 0.300 s
time_starttransfer = 0.450 s
time_total         = 0.480 s

Approx increments (direct HTTPS, no complicated proxy/retry):
  DNS          ~0.050 s
  TCP          ~0.080 s (0.130 - 0.050)
  TLS          ~0.170 s (0.300 - 0.130)
  TTFB after TLS ~0.150 s (0.450 - 0.300)
  Body         ~0.030 s (0.480 - 0.450)
```

With proxies, DNS caching, redirects, protocol upgrades, TLS resumption, and retries, stage breakdowns shift; check `-v` or library traces to verify stage meanings. Avoid `curl --no-keepalive` thinking it forces a "new HTTP connection": it mainly disables **TCP keepalive probes**, not proving a fresh backend socket. Multiple URLs in one `curl` invocation reuse connections; to verify existing connections explicitly, use a client harness exposing connection IDs.

## 26. Flow Logs and Cloud Metrics: One-Point Verdicts Are Not End-to-End PASS

| Source | What It Proves | What It Does Not Prove |
|---|---|---|
| VPC/VNet network flow log | Observation/action/tuple per schema/product at tap point | TCP handshake, TLS/HTTP business success |
| Firewall rule log | Rule/decision at policy boundary if logged | Packets traversed all downstream hops |
| NAT gateway logs/counters | Mappings/port allocations, translations, state (per product) | Server received application request |
| LB access/connection logs | Frontend status, upstream/target, latency/retries/close reasons | Backend committed without correlated app logs |
| Proxy/mesh access logs | Selected upstream endpoint, reset reason, HTTP status | Old client TCP survived when proxy retried |
| Backend application logs | Request arrival/processing/outcome by request ID | Return packets reached caller without telemetry |
| Two-point TCP packet trace | SYN/SYN-ACK/RST/ACK and path across boundary | Business correctness inside encrypted payloads |

For **IPv6**, filter logs explicitly by IPv6 addresses/family; with NAT64, client-side logs show IPv6 while backend logs show IPv4 plus translation mappings. Record sampling, aggregation, `NODATA`/`SKIPDATA`/filters, and ingestion lags; **absence of a flow record never proves DENY**. Never use an IPv4 ACCEPT log to mark "IPv6 PASS."

## 27. Designing Canaries and Rollouts That Catch Regressions

### 27.1. Change Small, Measure the Full Matrix Before Expanding

```text
Step A:  Baseline  (pre-change, same source+dest as feasible)
Step B:  Change 1 limited canary endpoint/region/policy scope
Step C:  Run IPv4-N, IPv6-N, IPv4-E, IPv6-E as applicable
Step D:  Verify negative security tests (authorized canaries)
Step E:  Monitor p95/p99, RST, TCP errors, retry ratio, backend outcome
Step F:  Expand rollout if all applicable gates PASS
Step G:  Roll back if predefined failure threshold is exceeded
```

Canary sources must share **routing, identity, proxy policies, and workload paths** with real users; across multiple access zones, use representative canary probes instead of one privileged debug Pod. Health GET tests must verify the real post-change target, not cached proxy 200s.

### 27.2. Keep Independent Gates Separate

| Gate | Illustrative Criterion |
|---|---|
| Family correctness | Both designed IPv4 and IPv6 return valid business responses; no fallback masking faults |
| Fresh connection | New TCP/QUIC accepted, TLS/mTLS passes, request p99 within SLO |
| Existing continuity | Zero abnormal resets; reconnect/draining honors contract |
| Security | Forbidden sources stay denied; TLS verification remains active |
| Operations | NAT/conntrack/connection limits stay below saturation; no retry storms |
| Data integrity | Zero duplicate writes/lost events across reconnects or retries |
| Observability | Adequate trace/flow-log coverage, client/library/backend identified |
| Rollback | Snapshots and owners ready for rule/route/app configs within change window |

Target p99, reconnect bounds, monitoring duration, and error thresholds must come from **SLOs, incident baselines, and service contracts**, not generic numbers copied across services.

## 28. Post-Change Monitoring: Intermittent Faults Take Time

One passing request immediately post-deploy **cannot verify** 15-minute idle faults, 30-minute TTLs, or periodic cert/cache expiries. Observation windows must span **the incident's trigger threshold** plus margin for jitter/retries/eviction, covering multiple cycles if inexpensive.

```text
Original symptom:
  first request after 12-15 min idle fails

Insufficient validation:
  run GET once at t+30s -> 200

More relevant canary:
  t0: old C1 established, last activity timestamp recorded
  t0+15min: authorized request on C1, observe first attempt
  in parallel: fresh C2 from same source; correlate outcome
  repeat with IPv4 and IPv6 if supported
  verify LB/firewall/NAT policy logs, app response and retry count
```

Never send "test heartbeats" mid-idle and think you reproduced idle state—heartbeats reset timers. If measuring a long-lived session with mandatory protocol heartbeats, document them and check whether middleboxes reset idle timers on those frames.

### 28.1. Metrics You Must Not Overlook

- **New connection success rate** and latency split by IPv4/IPv6, source zone, and backend target.
- **Existing connection reset/close rate**, unexpected GOAWAYs, WebSocket/gRPC stream drops.
- **Attempts per logical request**, retries/fallbacks and causes; final HTTP status masks first-attempt failures.
- TCP retransmissions/SYN retries/RST/FIN (accounting for sampling and actual scope).
- TLS handshake failures and peer cert/SNI validity; negotiated HTTP/2 vs. HTTP/3 path.
- LB healthy targets, proxy upstream error details, NAT port usage/conntrack capacity, and routing anomalies.
- Backend business outcomes, data integrity, duplicate event/transaction counts.
- App p50/p95/p99, error rates, queue saturation, memory/CPU, and prewarming/keepalive overhead.

## 29. Rollback and Change Boundaries: Never Trade Security for Green Checks

### 29.1. Measurable Rollback Conditions

Valid rollback rules specify **signals and scope**: IPv6 fresh failures rising past baseline, old gRPC streams breaking out of contract, negative-source tests unexpectedly returning PASS, rising TCP resets, WAF bypasses, duplicate writes, or backend p99 breaching SLO. **Security failures** can trigger immediate rollback even while user-facing apps return 200.

Never treat "reverted config" as finished: when changes modified NAT mappings/state, DNS TTL caches, client sessions, connection pools, or LB draining, **reverting config does not restore all runtime state instantaneously**. Re-validate the matrix and check for post-rollback side effects.

### 29.2. Actions Never to Use as "Tests"

- `conntrack -F` or flushing NAT sessions, breaking active flows.
- Opening `0.0.0.0/0`/`::/0` to backends just because health checks fail.
- Disabling TLS/mTLS hostname/cert verification to force `200`.
- Deleting AAAA records or silently disabling IPv6 instead of approved remediation.
- Unplanned LB/VPN/cloud gateway restarts destroying evidence and cutting live sessions.
- Enabling unlimited HTTP/gRPC/DB write retries or disabling idempotency to "pass."
- Running port scans, packet floods, full-rate `iperf`, or unbounded production load tests just to check new connections.

### 29.3. When Only Partial Evidence Exists

If you lack authority to hold existing connections across a change, record `"IPv4-E: UNKNOWN (no test harness preserving C1)"` rather than PASS. If intentionally IPv4-only, record `"IPv6-N/E: N/A (confirmed by architecture owner)"` rather than `"IPv6 OK."` If the test source lacks the exact IPv6 route/policy of real users, note the **scope limitation** and request an owner-assisted check instead of escalating privileges or bypassing policy.

## 30. Four-Flow Remediation Validation Decision Diagram

```mermaid
flowchart TD
  A["Approved change ready for validation"] --> B["Record service contract, exact source, DNS A/AAAA, UTC, baseline"]
  B --> C["Select applicable matrix cells: IPv4-N/E and IPv6-N/E"]
  C --> D{"Is this address family supported?"}
  D -->|"No, owner-confirmed"| E["Mark family N/A with rationale; verify designed translation path"]
  D -->|"Yes"| F["Force correct family; observe actual remote IP, route, policy"]
  F --> G{"Fresh connection proven?"}
  G -->|"No"| H["Find new TCP SYN/QUIC handshake, proxy/connection-pool boundary"]
  G -->|"Yes"| I["Verify TCP or QUIC, TLS/SNI/mTLS, application response"]
  I --> J{"New call PASS by business SLO?"}
  J -->|"No"| K["Capture DNS, route, SYN/RST, TLS, HTTP and server logs"]
  J -->|"Yes"| L["Check existing pre-change C1 or streaming channel if applicable"]
  L --> M{"Existing session behavior meets contract?"}
  M -->|"No"| N["Inspect conntrack/NAT state, draining, idle close, TLS and return path"]
  M -->|"Yes"| O["Check negative security cases and both return paths"]
  H --> K
  K --> P["Record failed cell and evidence, evaluate rollback"]
  N --> P
  O --> Q{"Security and p99/retry/data-integrity gates PASS?"}
  Q -->|"No"| P
  Q -->|"Yes"| R["Monitor for original failure interval and rollback thresholds"]
  E --> O
  R --> S{"Any regression in observation window?"}
  S -->|"Yes"| P
  S -->|"No"| T["Document PASS/N/A/UNKNOWN per cell, release with evidence"]
```

### 30.1. Four Questions You Must Never Skip

1. **Did it use the right family?** Never infer IPv4 or IPv6 from a URL/hostname alone.
2. **Did it test the right lifecycle?** A new HTTP request is not a new TCP connection; an active old socket differs from an idle old socket.
3. **Did it reach the real service?** Firewall ACCEPT, TCP connect, or TLS success do not prove business operations or the intended backend.
4. **Is it secure and durable?** A `200` can hide retries, caches, auth bypasses, or duplicate writes; observe past incident thresholds and run negative tests.

## 31. Case Study A — IPv4 PASS, IPv6 FAIL Masked by Happy Eyeballs

**Simulated scenario:** `api.lab.test` advertises A and AAAA, supporting both families. After an IPv4 NACL edit, a dual-stack laptop hitting the default URL receives HTTP 200. Several IPv6-first clients keep timing out.

```text
DNS A:       198.51.100.20
DNS AAAA:    2001:db8:100::20

Client default request:
  IPv6 connect attempt -> SYN retransmission / timeout
  Happy Eyeballs fallback -> IPv4 TCP+TLS
  User response -> HTTP 200

Forced tests:
  curl -4 -> HTTP 200, remote=198.51.100.20
  curl -6 -> connect timeout, remote=2001:db8:100::20
```

**What this proves:** the default 200 relied on **IPv4 fallback**, proving nothing for IPv6. Only captures, effective routes, and firewall counters for the exact tuple isolate the IPv6 block. Check AAAA, v6 source prefixes/routes, v6 SG/NSG/firewall rules, IPv6 listeners, ICMPv6 return paths, and v6 proxies/LBs. Never delete AAAA or open `::/0` arbitrarily.

**Validation:** Both IPv4-N and IPv6-N hitting the real hostname/SNI meet business contracts; selected remote family is logged, and retry/fallback rates plus p99 stay steady. If IPv6-E applies, verify live streams persist or reconnect per contract.

## 32. Case Study B — IPv6 PASS, IPv4 FAIL from Route/NAT44 Post-Change

**Scenario:** A team fixes a v6 firewall, checks the default URL getting `200`, and closes the ticket. Yet an IPv4-only branch office loses access. Cloud IPv6 routes natively to the LB, whereas IPv4 traverses NAT gateway A which lost its return route.

| Path | Observation |
|---|---|
| IPv6 new | TCP+TLS+HTTP 200; v6 route OK |
| IPv4 new | SYN reaches LB via NAT44; SYN-ACK fails to return to matching NAT state |
| IPv4-only branch office | Timeout |
| Dual-stack browser | Chooses IPv6, gets 200 |
| Cloud route table | New IPv4 return routes via NAT B instead of NAT A holding the flow |

**Conditional conclusion:** if captures/flow logs and NAT translations confirm IPv4 replies miss NAT A's mapping, this is **IPv4 asymmetric return/NAT state**. Never "open more IPv6 firewall rules" to fix an IPv4-only source.

**Validation:** IPv4-N from the branch's exact source/route and IPv4-E per contract pass; IPv6-N/E show zero regressions; actual pre/post-translation tuples, policy denies, and TCP/HTTP responses align.

## 33. Case Study C — Existing C1 Passes While New C2 Is Blocked Post-Rule-Change

**Scenario:** TCP/443 C1 opened before a firewall tightening edit and keeps exchanging data via `ESTABLISHED` state. Post-change, the authorized app tries to open new C2, yet TCP SYNs get denied because the rule matched the wrong source CIDR.

```text
Before:
  IPv4 C1 established (authorized source 10.20.1.10)

After:
  C1 ACK/data: ESTABLISHED policy path -> accepted
  C2 SYN: NEW policy evaluation -> denied
  Application pool reuses C1 -> HTTP 200
  Fresh canary client -> TCP timeout/refused
```

**Conclusion:** **existing PASS is not fresh PASS**. Inspect matched firewall rules/counters for C2, routing/source IPs, and device stateful semantics; C1 continuing never proves the rule works for new connections.

**Action:** Owner inspects intended CIDR/port/zone without widening beyond least privilege; post-fix check IPv4-N/E, IPv6 if applicable, negative-source denies, and verify C2 works cleanly when C1 eventually closes.

## 34. Case Study D — New C2 Passes While Old C1 Drops During NAT Failover

**Scenario:** HA NAT fails over A→B. Fresh HTTPS C2 creates a new mapping on B and succeeds. Existing WebSocket C1 created on A lacks state on B and resets/times out.

```text
Old connection:
  C1 private tuple -> NAT A public translation
  Change: failover A -> B
  NAT B has no mapping for C1 (unless state sync designed)
  Old C1 data: dropped/reset

Fresh connection:
  C2 SYN -> NAT B creates new mapping
  TLS/HTTP/WebSocket handshake -> success
```

**Conclusion:** Fresh success confirms the **new** path works, yet session continuity **failed** if architecture promised seamless failover. If resets are acceptable by contract, acceptance verifies timely reconnect, subscription/offset resume, and zero duplicate writes—never promising old C1 survives when the platform lacks state sync.

**Validation:** monitor old/new sessions, NAT mappings, return symmetry, WebSocket reconnect counts, lost/duplicate events, p99, and rollback; never clear production NAT state just to reproduce.

## 35. Case Study E — Cert Rotation: Old HTTPS Connection OK, New TLS Handshake FAILS

**Scenario:** An edge TLS certificate rotates. Pre-change browser C1 stays open and new HTTP/2 streams on C1 return 200; a fresh Java client opening C2 hits `SSLHandshakeException: PKIX path building failed`.

```text
Before rotation:
  C1 TCP+TLS established with old trusted chain

After rotation:
  C1 reused -> no new server certificate handshake -> HTTP 200
  C2 fresh TCP -> TLS handshake presents incomplete/new chain
  Java trust store cannot build chain -> handshake fail
```

**Evidence:** TLS termination point, peer chain and SNI on a fresh handshake, client truststore/JDK/version, cert validity/SAN, and backend/edge cert configs. `HTTP 200 on C1` does not validate the new certificate. If C2 uses TLS resumption, verify whether it validates the new chain so resumed sessions aren't mistaken for full validation.

**Validation:** fresh C2 across IPv4-N/IPv6-N validates hostname, chain, and mTLS per contract; C1/E draining/reconnects cause no abnormal errors; never use `curl -k` or trust-all just to pass.

## 36. Case Study F — DNS Switched to New LB, Yet Existing Connections Stay on Old LB

**Scenario:** Blue/green traffic shifts from edge A to B via A/AAAA updates. Workstation `dig` returns the new IP and fresh canaries hit B, yet old gRPC channels remain TCP-connected to A for minutes.

```text
t0 DNS -> A4/A6       client channel C1 connected to edge A
t1 DNS -> B4/B6       change published
t2 new client C2      resolves/calls edge B -> OK
t3 existing C1        still sends RPC streams to edge A
t4 edge A terminated  C1 receives GOAWAY or RST depending drain
```

**Do not label C1 broken merely for sticking to A:** DNS TTL does not migrate live sockets. Acceptance checks the **old-edge drain contract** (in-flight completion/reconnect offset), RPC deadlines, active channels prior to decommission, and business outcomes. If new connections still hit A past TTL, distinguish pool reuse from stale JVM DNS caches rather than blaming DNS immediately.

**Validation:** fresh v4/v6 picks target B per DNS/cache policy; existing sessions on A finish or reconnect within contract; edge A is never deleted while in-flight non-idempotent work remains.

## 37. Case Study G — IPv6 Small Response Passes, Large Response Stalls Due to Blocked ICMPv6

**Scenario:** After enabling IPv6, `GET /health` (32 bytes) returns HTTP 200. Downloading a valid large read-only file over IPv6 hits retransmissions and times out. IPv4 succeeds over a separate route.

| Data | Interpretation |
|---|---|
| IPv6 SYN/SYN-ACK/ACK | Basic TCP connectivity works |
| IPv6 TLS handshake completes | Basic TLS policy/cert works |
| Small HTTPS 200 | Small app payloads traverse path |
| Large IPv6 payload stalls | Inspect PMTUD/MSS/ICMPv6 Packet Too Big |
| Router sends Packet Too Big, firewall drops | Specific evidence if captures/policy logs confirm |

**Conclusion:** tiny health probes do not cover bulk transfers; never blame DNS or TLS just because small TCP works. Inspect real IPv6 MTU, needed ICMPv6 types/codes, tunnel overhead, and multi-point captures. Never open all ICMPv6 or shrink MTU fleet-wide blindly.

**Validation:** medium/large payloads across IPv4/IPv6 within approved rate limits, falling TCP retransmissions/timeouts, ICMPv6 control messages matching security policy, and bulk p99 meeting SLO.

## 38. Case Study H — Dual-Stack Frontend Proxy, IPv4-Only Backend: Choosing the Right PASS Scope

**Scenario:** An LB publishes A and AAAA; the proxy accepts IPv4/IPv6 clients while upstreams have IPv4 endpoints only. The project owner asks to validate **dual-stack client service**, not native IPv6 listeners on backends.

```text
IPv4 client -- TCP4/TLS --> Dual-stack Proxy -- TCP4 --> Backend
IPv6 client -- TCP6/TLS --> Dual-stack Proxy -- TCP4 --> Backend
```

**Interpretation:** IPv6-N PASS means real IPv6 clients connect to the v6 proxy, pass TLS/SNI/HTTP, and requests reach backends over TCP4 as designed. Do not run `curl -6` straight at an IPv4-only backend and report an out-of-scope FAIL—and do not claim "backend IPv6 PASS." With proxy connection pooling, a frontend IPv6 call may reuse an **existing upstream TCP4 socket**, making new backend connections a **separate axis** if backend routing/policy changed.

**Validation:** new/existing frontend IPv4/IPv6, new/existing proxy upstream IPv4, identity propagation/trace IDs, routing/firewalls, and negative controls. If the proxy accidentally lets public IPv6 bypass WAF, returning 200 is still a **security regression**.

## 39. Case Study I — Existing JDBC Sessions OK, New DB Connections FAIL After DB Firewall Edit

**Scenario:** A Java service holds 20 open HikariCP physical PostgreSQL TCP sockets; read queries succeed. After a policy change, load rises and the pool tries opening new sockets—hitting TCP connect timeouts because a new Pod subnet wasn't allowlisted.

```text
t0: 20 JDBC physical connections C1..C20 established
t1: DB firewall rules changed
t2: Existing queries reuse C1..C20 -> success
t3: Hikari needs C21 -> fresh SYN denied
t4: Additional request callers wait for pool / fail acquisition
```

**Conclusion:** passing existing queries **never proves** new JDBC connections can connect and authenticate. Separate Hikari `connectionTimeout` (pool lease) from JDBC driver `connectTimeout` (new TCP), verify selected source IPs, DB server accepts, TLS/auth, and SQL execution. Running `nc db:5432` from a bastion in another subnet does not prove app Pod routing.

**Validation:** from a canary sharing the exact namespace/policy, test a new physical connection plus an authorized read-only `SELECT 1`, confirm existing physical sessions keep working, pool active/pending counts drop, and DB firewalls never open `0.0.0.0/0`. Never kill live production DB pool sockets just to test fresh paths when a separate canary works.

## 40. Case Study J — Kubernetes Rollout: New Pod Passes While Old Streaming RPCs Break

**Scenario:** Post-rollout, `/health` on new Pods and fresh unary gRPC RPCs both PASS. Yet long-lived gRPC server streams on old Pods reset mid-stream, dropping message events.

| Evidence | Result |
|---|---|
| New gRPC unary on Pod B | OK |
| Old gRPC streaming on Pod A | `UNAVAILABLE` mid-stream |
| Pod A timeline | Terminating, grace period shorter than stream completion |
| Proxy/mesh logs | Connection draining/GOAWAY or upstream reset |
| Client reconnect | Present, yet lacks offset/subscription resume |
| Business state | Lost message sequences in some sessions |

**Conclusion:** rollout achieved **new-connection availability** while failing **existing-stream business continuity**. Complete remediation requires checking Pod lifecycles, readiness, drain timeouts, and gRPC reconnect/replay/offset contracts—not just raising Kubernetes liveness timeouts or lowering `maxRetries`.

**Validation:** canary holding pre-rollout streaming session C1 alongside post-rollout unary/channel C2 across v4/v6 if dual-stack; verify message sequencing, resume, duplicate prevention, and quotas.

## 41. Case Study K — Dual-Stack Kubernetes Service, Yet Pod Listener Only Binds IPv4

**Scenario:** A Service exposes IPv4 and IPv6 ClusterIPs with DNS returning A/AAAA; the Pod app only listens on IPv4 `0.0.0.0:8080` per runtime config. Depending on CNI/service-proxy implementation, some setups translate/forward across families while others fail.

```text
Source Pod:
  IPv4 Service address -> request succeeds
  IPv6 Service address -> TCP connect timeout/refused

Service:
  ipFamilies includes IPv4, IPv6

Backend Pod:
  Inspect actual listening sockets / effective service routing
  Do not assume a dual-stack Service automatically gives IPv6 listener
```

**Conclusion:** published dual-stack endpoints do not guarantee backend or policy readiness. Inspect kube-proxy/eBPF/CNI datapaths, endpoint families, and Pod listening sockets; if proxy v6→v4 translation is intentional design it may work despite an IPv4-only Pod, whereas if native end-to-end IPv6 is required it FAILS.

**Validation:** from real app Pods, run fresh IPv4/IPv6 calls, check proxy/target logs, TLS/SNI, and stream continuity; never alter Service IP family policies without knowing backend support.

## 42. Case Study L — IPv6-Only Users via DNS64/NAT64: Validate the Actual Journey

**Scenario:** IPv6-only mobile clients access `api.lab.test` backed by an IPv4-only backend. DNS64 synthesizes AAAA from A, and a NAT64 gateway translates IPv6 client traffic to IPv4. A team runs `curl -6` from a dual-stack bastion lacking DNS64, sees it fail, and marks IPv6 "unsupported."

```text
Client IPv6-only
      |
      | DNS64 synthesized AAAA (prefix is deployment-specific)
      v
IPv6 route -> NAT64 translator
      |
      | IPv4 translated flow to backend
      v
Backend IPv4:198.51.100.20:443
      |
      | Reply -> NAT64 reverse mapping
      v
IPv6 client receives HTTPS response
```

**Conclusion:** probes must originate from a **real IPv6-only source using DNS64/NAT64**; the backend needs no IPv6 listener. Verify DNS64 responses, v6 routing, translation mappings, IPv4 backend replies/return paths, and preserved TLS hostnames/certs. A bastion with IPv6 routing but no DNS64/NAT64 traverses **a different path** and cannot refute the design.

**Validation:** IPv6 client new and existing sessions through the translator per requirements; IPv4 users still work, backends stay protected by policy, and NAT64 state/port capacity plus app errors stay monitored.

## 43. Case Study M — HTTP/3 QUIC Connection Migration Misread as New vs. Existing

**Scenario:** A mobile HTTP/3 client switches from Wi-Fi to cellular mid-session. Its UDP source tuple changes while the QUIC Connection ID preserves the same logical connection via path migration (when supported). Testers notice the new source port and mark "new connection PASS," missing that the live stream stalled.

**Required evidence:** QUIC Connection IDs/lifecycles/authorized qlogs, path challenge/response, actual UDP/443 tuples, migration support, and app-level stream offsets. A new UDP 5-tuple **is not necessarily** a new QUIC connection; an HTTP/3 GET succeeding after falling back to TCP/H2 also does not prove QUIC works.

**Validation:** where HTTP/3 applies, separate new QUIC handshakes, existing logical QUIC migration, and HTTP/2 fallback across IPv4/IPv6 UDP paths; check stream data correctness and zero duplicate writes. Never force clients to disable QUIC just to keep dashboards green.

## 44. Case Study N — Retries Hiding First-Attempt Resets on Existing Connections

**Scenario:** Java OkHttp sends a GET after 12 minutes idle. Attempt #1 picks stale C1 and hits reset; the library opens C2 and returns HTTP 200. Aggregate dashboards report 100% success while p99 climbs and LB RSTs spike.

```text
Logical GET /catalog:
  Attempt 1 C1 old pooled TCP -> connection reset
  Attempt 2 C2 new TCP+TLS   -> HTTP 200
  UI: success, total=950ms

Metrics:
  HTTP final error rate = 0%
  attempts/logical call > 1
  connection reset rate high
  tail latency increased
```

**Conclusion:** new C2 PASSED, yet existing C1 **failed** any contract requiring clean reuse. Successful retries hide symptoms without fixing stale pools or LB/firewall timeouts. Inspect `EventListener`, connection IDs, LB idle logs, and run a controlled post-idle test.

**Validation:** confirm zero stale reuse or expected reconnect behavior, falling p99 and attempts-per-call ratio; never enable similar retries on POST/payments without idempotency keys.

## 45. Case Study O — HTTP 200 While Negative-Source IPv6 Is Unintentionally Allowed

**Scenario:** A team edits an IPv6 ingress rule after user timeouts. Post-change, IPv6 GETs from authorized sources PASS. However, the new rule was too broad, allowing denied guest/canary sources to hit the internal endpoint on `[::]:443`, while IPv4 policy stayed tight.

| Test | Result | Expected State |
|---|---|---|
| Authorized IPv4 user | 200 | PASS |
| Authorized IPv6 user | 200 | PASS |
| Denied IPv4 canary | Denied | PASS security |
| Denied IPv6 canary | **200** | **FAIL security** |
| TLS certificate | Valid | Insufficient substitute for AuthZ/NetworkPolicy |

**Conclusion:** remediation **FAILS** due to unintended privilege expansion. Never call 2/2 valid-user 200s a success when a denied v6 source passes. Owner must check v6 CIDRs, rule precedence, source identities, proxy bypasses, WAF/AuthZ, and effective policies—rolling back immediately if security gates break.

**Validation:** both positive **and negative** v4/v6 permission checks; restrict deny tests to authorized canaries/identities to avoid unauthorized scanning. Record matched rules/logs and coverage limits.

## 46. Thirty Misconceptions That Cause False Validation

1. **"One GET 200 proves both IPv4 and IPv6 work."** Clients can silently fall back to one family.
2. **"Having an AAAA record means the backend supports native IPv6."** Dual-stack proxies or DNS64/NAT64 may translate it.
3. **"No AAAA record always means IPv6 FAIL."** If IPv4-only by contract, it's N/A; DNS64 may synthesize AAAA.
4. **"`curl -4` PASS means all IPv4 clients work."** Valid only for the tested source, proxy, route, and target.
5. **"`curl -6` PASS means HTTP/3 works too."** curl HTTPS may use TCP/HTTP/1.1 or H2; QUIC UDP/443 requires separate tests.
6. **"Having an IPv6 default route means destination routing works."** Check selected source, next hop, ND, firewalls, and returns.
7. **"IPv6 ping OK suffices to test TCP/TLS/HTTP."** ICMPv6 Echo differs from TCP listeners and apps.
8. **"Blocking all ICMPv6 is safe; TCP still works."** ND/RA/Packet Too Big require proper policy to function.
9. **"TCP SYN-ACK proves TLS succeeded."** It proves only TCP handshake up to the measurement point.
10. **"A passing TLS handshake proves the business URL works."** SNI/Host, AuthZ, HTTP/DB state, and business responses remain untested.
11. **"HTTP 200 from a CDN always hit the real backend."** Caches or gateways may have answered.
12. **"Every new HTTP request opens a new TCP connection."** HTTP/1.1 keep-alive, H2, gRPC, and pools reuse sockets.
13. **"A new UDP source port always means a new QUIC connection."** QUIC connection migration can alter UDP tuples.
14. **"Same Java `HttpClient` object means same TCP socket."** Pools evict and reconnect; track events/connection IDs.
15. **"`curl --no-keepalive` forces a fresh HTTP connection."** It mainly controls TCP keepalive probes, not physical connection proof.
16. **"An `ESTABLISHED` socket proves NAT/firewall state still exists."** Middleboxes can silently expire state.
17. **"Established C1 PASS proves the new firewall rule allows SYNs."** C1 rides old state while C2 may be denied.
18. **"Fresh C2 PASS proves WebSocket C1 didn't drop on failover."** Existing-state/stream continuity is a separate test.
19. **"All stateful firewalls re-evaluate policy edits identically."** Vendors, products, versions, and configs vary in semantics.
20. **"NAT64 backend lacks an IPv6 listener, so IPv6 fails."** Client IPv6-to-IPv4 translation may be the intended design.
21. **"Changing DNS moves all pooled sockets to the new IP at once."** C1 stays TCP-connected to the old endpoint.
22. **"Cert rotated and C1 HTTP 200 means the new cert is valid."** C1 never re-handshook the new cert.
23. **"New TCP always runs a full TLS handshake verifying the new cert."** TLS resumption/tickets/PSK can alter handshake checks.
24. **"IPv6 LB frontend means IPv6 LB backend."** Proxies split connections; backends may be IPv4.
25. **"Backend Pod Ready means old gRPC streams drain safely."** Readiness does not supply replay/offset/draining contracts.
26. **"Small `/health` PASS means MTU/large-body transfers pass."** PMTUD, ICMPv6 PTB, and MSS can fail strictly on large payloads.
27. **"Missing flow logs prove packets were denied."** Logging scopes, filters, sampling, or ingestion lag may hide them.
28. **"Successful retries mean first attempts didn't fail."** Hidden retries inflate p99 and risk duplicate writes.
29. **"Fixing by opening `::/0` or skipping TLS verify is PASS."** Violates security gates; invalid remediation.
30. **"Rolling back config instantly returns all traffic state to pre-change."** DNS caches, NAT state, pooled sockets, and draining linger.

**Bottom line:** report outcomes **per matrix cell, per source, and per network boundary**. Never copy PASS from one cell to another, and mark telemetry gaps **UNKNOWN** rather than inferring PASS.

## 47. Twenty-Five Practice Exercises with Answers

**Ex 1.** A service requires dual-stack; a default client GET returns 200. Do IPv4-N and IPv6-N both pass?

*Answer:* No. The client may have used only IPv4 or IPv6 (Happy Eyeballs/fallback); force and record actual remote IPs per family plus TLS/HTTP outcomes.

**Ex 2.** IPv6 is confirmed out of architecture scope; the service is IPv4-only. Should the two IPv6 cells read FAIL or N/A?

*Answer:* Mark **N/A with rationale** confirmed by the architecture owner, never PASS. If IPv6-only access via NAT64/proxy is required, still validate the designed translation path.

**Ex 3.** In IPv4-N, `curl -4` returns 200, yet `remote_ip` is the corporate proxy. Does that prove direct IPv4 TCP to origin?

*Answer:* No. curl hit the proxy over IPv4, and the proxy may reach origin over another IP/family. Inspect proxy CONNECT/upstream logs and origin request IDs.

**Ex 4.** Which normal check does `--resolve api.lab.test:443:198.51.100.20` bypass?

*Answer:* It overrides DNS mapping for that endpoint. Useful for pinning targets in labs while preserving Host/SNI, yet **never proves DNS A/AAAA/caching works**.

**Ex 5.** IPv6-N connect fails with `Network is unreachable` before SYN. Should you blame the destination firewall?

*Answer:* Groundless. Inspect source IPv6 address, route table/next hop, VPN policy/VRF, and selected source first; packets never left toward the network path.

**Ex 6.** IPv6 TCP handshake and TLS succeed, 32-byte health body works, large file download stalls. What should be measured first?

*Answer:* PMTUD/ICMPv6 Packet Too Big/MSS/tunnel overhead or app streaming/backpressure with multi-point captures. Small health checks do not test large transfers.

**Ex 7.** Existing TCP C1 opened pre-change keeps sending data while fresh C2 SYNs get denied. Contradiction?

*Answer:* No. Stateful established tracking may permit C1 while new flow C2 hits the updated rule and gets blocked.

**Ex 8.** After NAT failover A→B, fresh C2 succeeds while WebSocket C1 drops. Does the change meet "seamless session preservation"?

*Answer:* No. If the contract requires uninterrupted old sessions, E FAILS. If it permits reconnect/resume, measure reconnect duration and zero lost/duplicate events; N passing alone is insufficient.

**Ex 9.** Frontend IPv6 client→proxy works, proxy→backend is IPv4, and backend has no IPv6 listener. Can client IPv6-N pass?

*Answer:* Yes, if architecture specifies an IPv6 edge proxying to v4 backends and TLS/HTTP business responses pass—just never claim native IPv6 backend PASS.

**Ex 10.** Running two separate GETs inside one process—does that prove TCP connection reuse?

*Answer:* Not automatically. The client could open C2, redirect, or hit a proxy. Verify events, connection IDs, 5-tuple+sequences, or TLS handshakes for physical reuse.

**Ex 11.** Does a new HTTP/2 RPC over an existing channel count as a new TCP connection test?

*Answer:* No. That is a **new stream/logical RPC on an existing TCP channel**; N requires proving a fresh transport handshake.

**Ex 12.** A UDP/QUIC client changes source port during network migration. Does that prove a new QUIC connection?

*Answer:* No. QUIC Connection ID/path migration keeps the same logical connection across tuple changes; verify QUIC logs/handshakes/Connection IDs.

**Ex 13.** TLS cert rotation occurred while C1 stayed open; C1 GET returns 200. Does that prove C2 sees the right new cert chain?

*Answer:* No. C1 does not re-verify the new cert; run fresh TLS validation with exact SNI, truststores, cert chains, and watch for session resumption.

**Ex 14.** DNS switched from edge A to B. Client C1 keeps hitting A past DNS TTL. Is the DNS resolver definitely broken?

*Answer:* No. C1 holds an open pooled TCP connection to the old IP and needs no fresh lookup. Separate reuse from stale DNS caching; check new C2 remote IPs and old-edge draining.

**Ex 15.** Kubernetes rollout: new Pod B passes GET 200, old gRPC stream on Pod A drops events. Can the whole matrix pass?

*Answer:* No. N passed for the tested path, while E continuity/data integrity FAILED if streams must survive or resume losslessly. Inspect draining/GOAWAY/replay offsets.

**Ex 16.** Hikari pool holds 20 old physical JDBC sessions querying OK, yet new C21 TCP connects are blocked by policy. Can `SELECT 1` on pooled C1 close the incident?

*Answer:* No. Verify new physical JDBC TCP/TLS/auth from the exact app source plus existing sessions per contract.

**Ex 17.** An IPv6-only client uses DNS64 and NAT64 to reach an IPv4 server. Does the backend need a native IPv6 listener for IPv6 clients to pass?

*Answer:* No, if translation matches approved architecture. Verify DNS64 AAAA, IPv6 client routes, NAT64 mappings, IPv4 backend replies, and HTTPS business outcomes.

**Ex 18.** An unauthorized guest subnet tests IPv4 and gets denied, yet IPv6 guest receives HTTP 200 post-change. What is the remediation verdict?

*Answer:* **FAIL security**; owner must check effective IPv6 rules/zones/identities/WAF and never close the ticket despite valid v4/v6 users getting 200. Roll back per security gate.

**Ex 19.** A proxy returns cached `200` for `/health` while the backend database remains unreachable. Is that test adequate for business paths?

*Answer:* No. Run an authorized read-only operation touching backend dependencies per contract, tracking request IDs and server logs rather than TCP/edge-cached responses.

**Ex 20.** `time_namelookup=0.05`, `time_connect=0.13`, `time_appconnect=0.30`, `time_starttransfer=0.45`, `time_total=0.48`. Should you sum them to 1.41s?

*Answer:* No; they are cumulative durations. Total remains ~0.48s: TCP delta ~0.08s, TLS delta ~0.17s, post-TLS to first byte ~0.15s (on a simple direct HTTPS path).

**Ex 21.** Firewall flow logs show `ACCEPT` for IPv6-N, yet the client gets no SYN-ACK. Can IPv6-N be marked PASS?

*Answer:* No. `ACCEPT` at one observation point does not prove return paths, TCP handshakes, TLS, or apps. Check multi-point captures, return policies, IPv6 source/dest, and selected targets.

**Ex 22.** The old incident only occurred after 15 minutes idle. The team checks 30 seconds post-change, gets HTTP 200, and plans to close. Right move?

*Answer:* No. Test idle intervals exceeding the incident threshold (without timer-resetting heartbeats) across old C1/new C2 and v4/v6 where applicable, over multiple runs.

**Ex 23.** TCP testing from a workstation passes while production Java Pods still fail. Which variables can differ?

*Answer:* Source subnet/policy/namespace/route/VPN/proxy, DNS resolver/cache, IP family/backend selection, Java pooling, TLS truststore/mTLS identity, and timing/connection state. Measure from the real source or equivalent canary.

**Ex 24.** A change was rolled back to the old rule. Do TCP connections, DNS caches, and NAT mappings automatically revert to pre-change state?

*Answer:* No. Runtime state, connection pools, DNS TTLs, NAT mappings, route convergence, and LB draining linger. Re-measure the matrix and business outcomes post-rollback.

**Ex 25.** Service is intentionally IPv4-only with no long-lived operations; fresh IPv4 and negative canary tests pass, while existing and IPv6 are untested. Should all four cells read PASS?

*Answer:* No. Mark IPv4-N PASS; IPv4-E N/A if owner confirms workload/transport needs no existing check; IPv6-N/E N/A due to IPv4-only contract. Close remediation **per exact scope and evidence**, never painting N/A cells green.

### 47.1. Synthesis Exercise: Why 3/4 Cells Passing Still Fails

```text
Change: tighten firewall source CIDR on dual-stack API.
IPv4-N PASS:       authorized Pod C2 opens TCP4+TLS, HTTP 200
IPv4-E PASS:       pre-change TCP4 C1 continues requests
IPv6-E PASS:       pre-change TCP6 C3 continues requests
IPv6-N FAIL:       authorized Pod fresh SYN6 denied by wrong v6 CIDR rule
Security negative: denied source remains blocked on v4/v6
```

*Question:* Can success be declared post-change, and what must be investigated?

*Answer:* **No**, because IPv6-N is **applicable** and FAILED. Existing IPv6 C3 may continue via stateful established tracking while fresh C4 must match the effective IPv6 ingress rule. Inspect selected IPv6 source prefixes, matched rule IDs, firewall/state tracking, and routing/ND/return paths, then have the owner fix **narrowly**. Never open `::/0` or delete AAAA to hide it. Re-validate all 4 cells, negative canaries, and the observation window.

### 47.2. Synthesis Exercise: Fresh Passes While Business Fails

A payment API behind an L7 proxy passes IPv4-N/IPv6-N TCP+TLS. Post-LB failover, an old HTTP/2 channel drops; the client retries POST and triggers two payments. New TCP cells pass; what is the final remediation verdict?

*Answer:* **FAIL on business integrity.** Existing channels failed safe reconnect contracts, and non-idempotent POSTs replayed. Enforce stable idempotency keys, unique constraints/reconciliation, clear proxy/client retry ownership, gRPC/HTTP/2 draining, and per-attempt/request-ID telemetry—never just bump timeouts or report "TLS success."

## 48. Sample Remediation Validation Record and Release Decision

The example below is a **simulated scenario**, not data from any real customer or cloud account. It illustrates scoring **test cells and confidence levels**, including security regressions and unobserved gaps.

### 48.1. Simulated Scenario: Fixing Ingress Rule for Dual-Stack HTTPS Service

| Field | Example Evidence |
|---|---|
| Incident ID | `INC-NET-VALIDATE-005` |
| Change ID/owner | `CHG-20261208-005` / Network + App + Security |
| UTC Window | `2026-12-08T03:00:00Z` – `04:10:00Z` |
| Business SLO | Read-only order status GET succeeds; p99 below owner-approved threshold |
| Primary source | Pod `orders-a`, namespace `checkout`, route and egress policy verified |
| Destination | `https://api.lab.test:443/orders/status` (simulated endpoint) |
| DNS A | `198.51.100.20` (documentation IP) |
| DNS AAAA | `2001:db8:100::20` (documentation IP) |
| Proxy/LB | Dual-stack HTTPS frontend; TCP/IPv4 backend |
| Transport | Client TCP/TLS HTTP/2; proxy upstream TCP/IPv4 |
| Change scope | Fix IPv6 source CIDR on ingress rule and return policy for valid sources |
| Error baseline | Authorized IPv6 fresh SYN timeout; IPv4 OK |
| IPv4-N | PASS, new TCP/TLS, HTTP 200; right remote IP |
| IPv4-E | PASS, same C1 before/after change; no reset |
| IPv6-N | PASS, new TCP6/TLS, HTTP 200; matched narrow allow rule |
| IPv6-E | PASS, same long-lived channel C3; ongoing data and draining per contract |
| Return path | Bidirectional TCP SYN-ACK/reply matching conntrack state; no asymmetric routing |
| Application | Correlated request ID, valid business status, non-cache-only response |
| Negative v4 | PASS, unauthorized canary identity/source denied per policy |
| Negative v6 | PASS, unauthorized v6 canary source remains denied |
| TLS/mTLS | Valid cert SAN/SNI/trust/identity; no verify bypass |
| Data integrity | Zero duplicate writes/lost events; read-only probe |
| Metrics | Fresh connect errors/p99/attempts-per-call across both families within SLO |
| Observation | Spanned incident idle/rollout window; capture coverage documented |
| Limitations | Not all ISPs/OSes tested; owner-approved representative source set |
| Decision | Release after passing gates and security sign-off |
| Rollback | Rule snapshot, revert approver, and post-rollback re-validation plan |

Even with all four cells green, fixes require checking **negative policies, data integrity, forward/return paths, and sufficient duration** for old faults to reappear. A "PASS matrix" is necessary within supported scope, not a promise of 100% uptime on every Internet network.

### 48.2. Matrix Template with Evidence Refs

```text
INCIDENT_ID:
CHANGE_ID:
OWNER / SECURITY_REVIEW:
UTC_BASELINE_WINDOW:
UTC_POST_CHANGE_WINDOW:
SOURCE / VPC-VNET / NAMESPACE / VPN:
DESTINATION_FQDN:
DNS_VIEW (A, AAAA, TTL, DNS64 if relevant):
SUPPORTED_FAMILIES:
TRANSPORTS: TCP/TLS/HTTP1/H2/gRPC/QUIC/JDBC/etc.
BACKEND/PROXY_BOUNDARY:
APPLICATION_OPERATION (safe test):

MATRIX:
  IPv4-N: PASS|FAIL|N/A|UNKNOWN
    remote IP/source tuple, SYN/QUIC handshake, TLS, app outcome:
    evidence URL/trace/PCAP:
  IPv4-E: PASS|FAIL|N/A|UNKNOWN
    pre-change connection ID, continuity or reconnect contract:
    evidence:
  IPv6-N: PASS|FAIL|N/A|UNKNOWN
    v6 route/source/ICMPv6, new handshake, TLS/app:
    evidence:
  IPv6-E: PASS|FAIL|N/A|UNKNOWN
    old v6 stream/socket ID, drain/continuity:
    evidence:

SOURCE_NEGATIVE_CONTROLS:
TLS_SECURITY_VALIDATION:
NAT/CONNTRACK/RETURN_PATH:
APPLICATION_STATUS / NO_DUPLICATE_WRITE:
RETRIES_PER_LOGICAL_CALL:
P95 / P99 / ERROR_RATE:
OBSERVABILITY_COVERAGE_AND_LIMITS:
DECISION: RELEASE | ROLLBACK | HOLD
SIGNOFF / TIMESTAMP:
ROLLBACK_TRIGGER / ACTION:
```

If permission is missing to test IPv6-E, **never** write PASS; write UNKNOWN and describe its release impact. An UNKNOWN may be accepted if the owner assesses risk and scope explicitly, yet you must never **disguise ignorance as verified results**.

### 48.3. Data-Backed Conclusion Example

> Across `03:00–04:10Z`, change `CHG-20261208-005` fixed the IPv6 ingress rule for source `orders-a`. Tests from that exact namespace/identity show both **IPv4-N and IPv6-N** open fresh TCP, complete TLS with valid SNI/hostname, and receive expected business responses; traces confirm family-specific remote IPs. Two pre-change HTTP/2 sockets **C1 (IPv4)** and **C3 (IPv6)** kept exchanging authorized messages post-change with no out-of-policy resets over the observation window. Denied canary sources stayed rejected on both IPv4 and IPv6. Error rates, retries/logical call, and p99 stayed within approved thresholds over an observation window longer than prior failures. **Conclusion within tested scope:** remediation satisfies network, application, and security criteria, noting coverage excludes all external ISPs/OSes.

### 48.4. Conclusion When Only Default Curl Passed

> One default HTTPS call from a laptop returned `200 OK` post-change. Actual remote IP family was not verified, neither new nor existing physical connections were measured separately, negative-source tests were omitted, and monitoring has not spanned the prior incident interval. **Evidence is insufficient** to verify IPv4, IPv6, and existing connection fixes. Split checks across the four applicable cells and measure TLS/app/server outcomes and security controls before completing the change.

### 48.5. Sharing Evidence While Protecting Secrets

Reports should store **access-controlled links to traces/logs/captures** and redacted tuples/hostnames as needed; never post private IP inventories, bearer tokens, credentials, DB rows, cert private keys, raw packet payloads, or customer data to public channels. Captures, JFR/thread dumps, and WAF/flow logs can expose PII. Record retention, authorized viewers, and security policies.

## 49. Final Lesson Checklist and Conclusion

- [ ] Defined **business symptom**, root-cause hypothesis, source/dest, protocol, UTC timestamps, and change ID.
- [ ] Checked **supported families** per architecture; marked N/A instead of PASS for unsupported paths.
- [ ] Built the **IPv4-N / IPv4-E / IPv6-N / IPv6-E** matrix, distinguishing UNKNOWN from N/A.
- [ ] Recorded baselines or noted unavailable baselines with appropriate known-good controls.
- [ ] Verified DNS A/AAAA (plus DNS64 if relevant), TTL/view/resolvers, and the **real client's** selected remote IP.
- [ ] Prevented Happy Eyeballs/fallback from hiding a failing family during default GET tests.
- [ ] Checked source IPv4/IPv6 addresses, routing FIBs, next hops, return paths, and VPN/proxy policies.
- [ ] For IPv6, verified Neighbor Discovery, Router Advertisements/routes, and ICMPv6 Packet Too Big per path and policy.
- [ ] For IPv4, verified SYN/SYN-ACK/RST, NAT mappings, routing, and source/return firewalls.
- [ ] Forced v4/v6 client tests where appropriate, confirming **actual remote IPs** rather than inferring from URLs.
- [ ] Never used `--resolve` as proof of normal split DNS since it overrides resolution per call.
- [ ] Never used `curl -k`, trust-all TLS, or mTLS bypasses to make a cell PASS.
- [ ] Verified TLS SNI/SAN/chains/client identities, HTTP Host/ALPN, proxy termination, and backend routing.
- [ ] Tested **new physical TCP/QUIC connections**, never mistaking new HTTP requests for new sockets.
- [ ] Verified **existing physical connections/streams** with tracked IDs across the change when required by contract.
- [ ] Separated active vs. idle existing sockets, accounting for TCP/HTTP/2 keepalives resetting idle timers.
- [ ] Across firewall edits, tested both **NEW** and **ESTABLISHED** paths per real product semantics.
- [ ] Across NAT/route edits, checked pre/post-NAT tuples, conntrack capacity, return symmetry, and failovers.
- [ ] Across LB/proxy edits, checked frontend and backend connections **separately**, target health, and draining.
- [ ] Across cert rotations, tested fresh TLS accounting for session resumption rather than trusting C1 HTTPS 200.
- [ ] Across DNS edits, checked fresh target IPs and draining/reconnects for sockets still hitting old targets.
- [ ] For HTTP/2/gRPC/WebSocket, measured stream continuity/GOAWAY/resume and business message integrity.
- [ ] For QUIC/HTTP/3, separated UDP connection migration from TCP handshakes and protocol fallbacks.
- [ ] For JDBC, separated borrowed pooled wrappers from fresh physical JDBC connections and SQL transaction outcomes.
- [ ] For Kubernetes/meshes, checked Pods/EndpointSlices/CNI policies/sidecar identities, targets, and old Pod draining.
- [ ] Did not treat tiny `/health` 200s as proof of large-payload/PMTUD health; tested equivalent authorized workloads.
- [ ] Checked *positive* authorized flows **and** *negative* authorized deny canaries/identities.
- [ ] Never opened `0.0.0.0/0`/`::/0` or disabled IPv6/TLS just because one family failed.
- [ ] Correlated **request IDs/traces/attempts** to backends rather than treating Flow Log ACCEPT or TCP connect as business PASS.
- [ ] Measured p50/p95/p99, first-attempt failures, retries, RST/GOAWAY, conntrack/NAT/LB capacity, and backend saturation.
- [ ] Spanned monitoring windows across idle timers, TTLs, drains, or cycles that originally triggered the incident.
- [ ] Assessed whether retries risk double-writes; restricted write retries to idempotency/reconciliation policies.
- [ ] Defined thresholds, owners/approvers, tested rollbacks, and post-rollback runtime state checks.
- [ ] Documented **proven, unknown, N/A/UNKNOWN cells, and coverage limitations** clearly.
- [ ] Closed incidents only when **network, application, continuity, security, and SLO** all meet approved scope.

### Final Takeaways

**"Fixed" does not equal "one request succeeded."** For dual-stack services, separate **IPv4 and IPv6** so fallbacks cannot hide failures; for services using pooling, streaming, or stateful firewalls/NAT, separate **new and existing connections**. An old session can persist via conntrack even while new SYNs get blocked; a fresh SYN can cross NAT post-failover while old streams lose state. A single hostname can span distinct CDNs, proxies, TLS terminations, and backend families.

A reliable validation workflow runs **lock architecture/contract → collect baseline → build honest IPv4/IPv6 × new/existing matrix with N/A/UNKNOWN → verify DNS, routing, TCP/QUIC, TLS, and business outcomes from the exact source → correlate multi-point logs/captures and return paths → run negative security tests → observe across full incident cycles → decide release/rollback on evidence**. Never guess routes, firewalls, NAT, retries, or certificates just to turn a FAIL cell into PASS on paper.
