# Analyzing Failures After Idle Periods or on First Connection Establishment

An API succeeds under steady traffic, yet after 10–15 minutes of inactivity, the first request frequently hits `Connection reset by peer` or a timeout; retrying immediately succeeds. Another system shows the opposite symptom: right after application startup, the first request takes 2–5 seconds while subsequent requests take just 50 ms. Both are called "intermittent failures," yet they stem from very different mechanisms. The first points to **an existing connection whose state at some hop was purged or expired**; the second points to **work performed only on initial connection creation or cold initialization**, such as DNS, ARP, TCP/TLS, config loading, connection pool creation, or backend cold start.

This lesson belongs to the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to establish a disciplined workflow: **define symptom → quantify idle duration and recurrence → check DNS/IP/routing/TCP/TLS/HTTP → correlate packet captures, logs, metrics, and configs → confirm root cause**. Never tweak timeouts, routes, firewalls, NAT, or restart services by guesswork before measuring where state was lost or what caused the first-connection cost.

> **Scope:** Names `api.lab.test`, `db.lab.test`, IPs `10.20.1.10`/`10.30.2.25`, public IP `198.51.100.20`, and timings/metrics in this lesson are **simulated for learning**, not live infrastructure data. Probes or packet captures must run only on **authorized hosts, interfaces, cloud/VPN accounts, services, and time windows**. Opening connections, running health checks, altering keepalives, resetting NAT state, or enabling debug logging in production are impactful actions; perform them only with owner approval, scope, rate limits, security controls, and a rollback plan.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **idle-reuse failures**, **first-new-connection failures**, **first-request cold starts**, **periodic flaps**, and **tail latency spikes** via measured signals.
2. Define idle time precisely in terms of **connection**, **application request**, **gRPC stream**, **NAT mapping**, **VPN tunnel**, or **backend instance**; never apply "15 minutes with no requests" uniformly across every hop.
3. Build a timeline from **last successful request → idle interval → first failing request → retry/success**, separating event time from ingestion time.
4. Explain state and timers across **client pools, proxies/load balancers, firewalls/conntrack, NAT gateways, servers, TLS sessions, DNS caches, and ARP/Neighbor Discovery**.
5. Distinguish **TCP keepalive**, **HTTP/1.1 keep-alive**, **HTTP/2 PING/gRPC keepalive**, **application heartbeats**, **NAT keepalives**, and **pool idle eviction**.
6. Read **SYN/SYN-ACK/ACK, FIN, RST, retransmissions, ACK-only probes, and TLS ClientHello** packets by exact 5-tuple, source/dest, and timestamp; understand packet capture limits.
7. Analyze **DNS caching/negative caching, IPv4/IPv6 fallback, full vs. resumed TLS handshakes, lazy pool init, and backend scale-from-zero** causing slow first requests.
8. Troubleshoot **JDBC/HikariCP, JDK HttpClient, Apache HC, OkHttp, Reactor Netty, gRPC**, Kubernetes Services/sidecars, VPN/IPsec, and cloud NAT/LBs around idle thresholds.
9. Design **one-variable-at-a-time** experiments with baselines and controls without generating unauthorized traffic or retry storms.
10. Write a root-cause report separating **observed events, proven mechanisms, remaining gaps, change/rollback, and post-change verification**.

## 2. Five Common Time-Based Failure Patterns

| Observed Pattern | When Failure Appears | Top Hypotheses | Do Not Jump to Conclusion |
|---|---|---|---|
| **Idle-reuse failure** | First request on an **already-open socket** after N minutes of silence | LB/firewall/NAT idle state expired; server closed idle; pool reused stale socket | "DNS failed" when no DNS lookup occurred |
| **First TCP connection failure** | Initial SYN fails; subsequent TCP attempt succeeds | Route/ARP/ND first-packet delay, firewall/NAT state, SYN retransmit, LB target, routing convergence | "HTTP app error" before HTTP started |
| **Cold first request** | First request after start/deploy/wake-up is slow on a fresh socket, not necessarily failing | DNS/TLS handshake, lazy init, pool creation, JIT, DB connection, scale-to-zero | "Network latency" when CPU/app init dominates |
| **Periodic flap** | Disruption at roughly fixed intervals regardless of traffic | BGP/VPN rekey, DHCP lease, secret/cert rotation, LB health flips, scheduled jobs | "Idle timer" while steady traffic is flowing |
| **Burst-dependent failure** | After a quiet period or sudden burst, many concurrent requests fail | Pool/DB exhaustion, thundering herd, synchronized cache expiry, connection-creation limit | "Raise timeouts" before finding the capacity bottleneck |

**First diagnostic question:** ask **is this a new TCP connection or a reused one?** If the socket already existed, DNS, TCP connect, and TLS handshake *may not* have happened on the failing request. If it is a new connection, measure every step **before HTTP bytes are sent**. Many client libraries auto-retry or reconnect, leaving one logical call in app logs while packet traces show multiple attempts.

### 2.1. Moving from "After Idle" to Idle of *What*?

```text
Logical HTTP requests:
  t=00:00 request success
  t=00:12 no application request for 12 min
  t=12:01 request fails
  t=12:02 retry succeeds

But under the hood:
  TCP keepalive probes?           perhaps yes
  HTTP/2 PING?                    perhaps yes
  LB connection idle timer?       perhaps 10 min
  NAT mapping timer?              perhaps another value
  DNS cache TTL?                  maybe expired during quiet period
  Backend pod remained running?   maybe scaled down
```

Do not equate timers across layers. One device defines *idle* as **zero data packets on the connection**, another counts **last packet of any kind**, a gRPC/proxy layer may enforce **max connection age** regardless of traffic, and some LBs ignore TCP keepalive ACKs when enforcing application idle timers. Check docs/configs/telemetry for the **exact product/version** and measure live behavior rather than assuming "10 minutes is every LB's default."

## 3. Multi-Layer Diagram: Where Can State Be Lost?

```text
Java/Browser client
  HTTP pool -> cached DNS -> TCP socket/TLS
      |
      | source network / NAT mapping
      v
  Enterprise firewall / cloud security device
      |
      | LB frontend connection state / idle or max-age timer
      v
  L4/L7 load balancer, ingress gateway, reverse proxy
      |
      | backend TCP connection pool (separate state)
      v
  Kubernetes Service / Pod / app server
      |
      | JDBC pool / DB proxy / database
      v
  Database
```

**Two independent connections** can exist across an L7 proxy: client→proxy stays alive while proxy→backend closed; or client→proxy idle-closed while the backend pool stays healthy. A gRPC channel holds a long-lived TCP/HTTP2 connection carrying many streams. For UDP/QUIC, connection state, idle timeouts, and NAT mappings follow **different rules than TCP**.

| Component | State Type | Signal Upon Expiry |
|---|---|---|
| Client HTTP pool | Socket idle, max lifetime, validation | Reused stale socket, EOF/RST, transparent retry |
| TCP endpoint | ESTABLISHED/CLOSE_WAIT/FIN_WAIT, keepalive timers | FIN/RST, send failure, retransmissions |
| NAT/conntrack | 5-tuple/translation and idle timers | Packet drop or fresh/different mapping |
| Stateful firewall | Flow session, policy state | Mid-flow packet dropped; new SYN may still be allowed |
| L4 LB | Frontend connection, backend flow, idle/max-age | RST/FIN or silent drop depending on product |
| L7 proxy | HTTP keep-alive/h2 streams, upstream pool | 502/503/504, upstream reset/EOF |
| TLS | Session tickets/PSK/session cache, cert/trust state | Full handshake instead of resumed, or verify error |
| DNS | Positive/negative cache, address selection | Re-resolve, pick different IP, timeout/resolver failure |
| ARP/ND | IP→MAC neighbor entry | ARP/NS on first packet, fails with stale next hop |
| VPN/IPsec | IKE SA/Child SA, NAT-T mapping, DPD/rekey | SA expired/rekey race, slow first data |
| Backend runtime | Pod/VM scale state, class loading, DB pool | Cold response, queue/pool acquisition wait |
| DB session | TCP/JDBC connection idle, server `wait_timeout` | "server has gone away", invalid pooled connection |

## 4. Defining Observable Outcomes: Failure, Slowness, and Self-Recovery

A **failure** may appear as an HTTP client exception without a response, HTTP 502/503/504 from a proxy, gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED`, SQL timeout, TLS handshake failure, or user-facing timeout. Record **who emitted the error**; HTTP 504 is a response from a proxy/server, unlike a client-side socket timeout.

- **Protocol failure:** TCP never establishes, TLS alert/verify error, or corresponding HTTP status.
- **Slowness:** latency percentiles climb while requests still succeed; isolate whether delay sits in DNS, connect, TLS, TTFB, or app processing.
- **Self-recovery:** retry, a new socket, or another backend succeeds, yet **does not locate the root cause**. Retries can mask first-attempt failures and multiply load.
- **Per-node skew:** only one Pod/VM/zone/IP family fails; aggregate success stays high so global dashboards stay green.
- **Hard-to-reproduce intermittency:** logs are sampled, packet captures sit on the wrong interface, or events are brief; plan telemetry before changing config.

### 4.1. A Minimal Timeline

```text
UTC event                  Source/proxy/backend evidence
10:00:00.100               Last request 200, same TCP connection C1
10:00..10:10               No HTTP request; check other packets/keepalive
10:10:00.000               LB idle timer may have expired (hypothesis)
10:12:00.120               Client reuses C1, sends HTTP request
10:12:00.124               Receives RST or EOF / proxy 502
10:12:00.210               Client opens C2 and retries
10:12:00.330               New TCP+TLS complete, HTTP 200
```

This is **illustrative** and does not yet prove the LB closed C1. Raising it to root cause requires knowing **where RST/FIN originated, LB logs/configs/counters, client C1 age, 5-tuple, and backend path**. Even if client PCAP shows an RST, the source IP in the IP header can be spoofed or relayed by a NAT/proxy; the RST's source IP alone **does not prove which physical device generated it**.

## 5. Experiment Design: Testing Idle Thresholds Under Control

### 5.1. One Variable at a Time, Avoiding Rollout Confusion

1. Log a successful **logical request** with connection ID, remote IP:port, source port, TLS/HTTP version, and timestamp.
2. Let the connection remain genuinely **idle** for duration N per test design; confirm no background app/heartbeat/keepalive resets the timer.
3. Issue **one permitted request** on the same client/connection where feasible, logging latency/error and attempt count.
4. On failure, run a controlled comparison **opening a fresh connection**, keeping hostname/IP, method, and policy identical.
5. Repeat across thresholds like 30s, 2m, 5m, 10m, 15m where appropriate without abnormal rate/burst spikes; tune intervals to the actual incident rather than treating illustrative durations as provider defaults.
6. Compare **another client/subnet** with equivalent libraries and destination to separate local NAT, Wi-Fi, VPN, or endpoint pools.
7. Run once under **continuous traffic** over the same elapsed span: if errors occur only after idle, prioritize idle-state hypotheses.
8. Verify against **server/proxy logs**, not just HTTP client status; a successful retry can hide a failing first attempt.
9. Document **exact versions/configs/policies**, avoiding multi-variable changes.
10. Enforce stop criteria, avoid continuous probes against sensitive systems, and secure owner approval and rollback.

### 5.2. Illustrative Experiment Matrix

| Test | Idle Duration | Connection Used | Simulated Result | Interpretation |
|---|---|---|---|---|
| A | 30 s | Reuse C1 | 200 | Does not prove max threshold |
| B | 5 min | Reuse C1 | 200 | Connection still usable at that interval |
| C | 11 min | Reuse C1 | EOF/connection reset | Suspect idle state / peer close |
| D | 11 min | Fresh C2 | 200 | Deprioritizes general DNS/route/server-down causes |
| E | 11 min | Reuse C1 + approved heartbeat | 200 | Supports idle mechanism; hop still not isolated |
| F | 0 min | Fresh C3 | 2s slow, 200 | Likely cold connect/TLS/DNS rather than stale reuse |

To pinpoint thresholds, avoid concluding from a single trial: jitter, rollouts, backend selection, and GC pauses interfere. Use **multiple trials from the same source and IP/route with correlation** and variance analysis, without causing production impact.

## 6. TCP Keepalive, HTTP Keep-Alive, and Heartbeats: Three Different Mechanisms

### 6.1. What Does HTTP Keep-Alive Mean?

In HTTP/1.1, a *persistent connection* (often called HTTP keep-alive) lets **multiple HTTP requests share one TCP connection** instead of opening a new TCP socket each time. "Keep-alive" here **does not send periodic packets**. Once a request finishes and the application goes quiet, the socket can remain completely silent on the wire for the entire idle period.

HTTP/2 and gRPC also maintain **one long-lived connection with many streams**, yet idle streams do not automatically send TCP `PING` frames. A client HTTP pool can hold sockets longer than an intermediate proxy or LB permits.

### 6.2. TCP Keepalive Is a Transport-Layer Probe

OS TCP keepalive (when enabled on the socket and supported) sends probes when a connection sits idle to detect dead peers/paths. Linux typically exposes these tunables:

```bash
# Read-only; do not change production sysctls
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
sysctl net.ipv4.tcp_user_timeout
```

- `tcp_keepalive_time`: idle duration before the first probe, in seconds on Linux.
- `tcp_keepalive_intvl`: spacing between probes when unacknowledged.
- `tcp_keepalive_probes`: number of failed probes before TCP declares the peer unreachable.
- `tcp_user_timeout`: limit on how long transmitted data may remain **unacknowledged** per Linux semantics—**not the TCP keepalive idle interval**.

Effective values vary across OSes, container hosts, socket options, and JVM libraries. Historical Linux defaults span hours, so **never assume they are shorter than a cloud LB's idle timeout**. Even if `SO_KEEPALIVE` is enabled, runtimes or middleboxes still apply their own idle policies.

### 6.3. HTTP/2 PING, gRPC Keepalive, and Application Heartbeats

- **HTTP/2 PING / gRPC keepalive:** checks transport liveness via frames per gRPC/channel policy; servers/proxies may enforce minimum intervals and send `GOAWAY` / `ENHANCE_YOUR_CALM` if clients ping too aggressively.
- **Application heartbeat:** a periodic HTTP request or business message; traverses proxies differently from HTTP/2 PING and adds traffic/load.
- **NAT keepalive:** keeps a translation/flow entry alive depending on mapping/protocol and device; sending packets **does not guarantee** every LB/firewall/app idle timer counts them as "activity."
- **OS TCP keepalive:** transport packets absent from app access logs; may not reset application-level idle timers.

A sound preventive design is **configuring client pool idle eviction shorter than confirmed server/proxy close times and validating socket health before reuse**, where supported. Never turn on 1-second heartbeats across millions of connections to "keep them alive" without measuring load, quotas, middlebox policies, and security requirements.

### 6.4. Trap: Keepalives Fire Too Late to Prevent State Eviction

```text
App requests:              one every 12 minutes
Stateful firewall idle:     around 8 minutes (example only)
OS TCP keepalive first:     around 2 hours (example only)
Client HTTP pool eviction:  around 30 minutes (example only)

At 12 minutes:
  client has socket C1
  firewall no longer tracks C1
  client sends HTTP data on C1 -> mid-flow packet dropped/rejected
  client retries on NEW TCP C2 -> firewall creates new state
```

In this model, "TCP keepalive is enabled" **has zero practical effect before 12 minutes** because the first probe hasn't fired yet. Verify whether TCP keepalive is actually enabled on the socket, effective timeouts, and firewall session counters. Never cite these example numbers as universal product defaults.

## 7. Idle Close with FIN/RST vs. Silent Drop: Three Distinct Behaviors

### 7.1. Clean Peer Close via FIN

```text
TCP connection C1 established
           |
Server/LB idle policy decides close
           |
           +-- sends FIN --------------------------> Client receives FIN
                                                        |
                                                        +-- pool should stop reuse
```

If the client pool processes the FIN and evicts the connection promptly, the next request opens a new socket **without user-visible error**. If the FIN arrives late or races a new write, the client can hit EOF, broken pipe, or a request error. A server-side FIN **does not automatically prove** the app process timed out; a middlebox/LB may close the frontend leg.

### 7.2. Middlebox Sends RST or Endpoint Lost State

Some devices tear down expired idle connections with TCP RST or send RST upon seeing mid-flow packets for an unknown session. Clients see `ECONNRESET`, `Connection reset`, or `SocketException`. **The RST's source IP can be spoofed by a middlebox to look like the peer** or altered by NAT/proxies, so an RST bearing the server's IP **does not prove** the server app sent it; capture/correlate at multiple points.

### 7.3. Silent Drop Takes Longer to Time Out Than RST

If a NAT/firewall expires state and **silently drops** data packets on an established TCP connection:

```text
C1 client sends HTTP request bytes (PSH, ACK)
       |
Firewall no longer has connection state for C1
       |
Packet dropped silently
       |
Client retransmits unacknowledged TCP data
       |
Read/write/request deadline expires
```

Here the client receives neither FIN nor RST, often throwing `SocketTimeoutException` or hitting a request deadline. Client captures show data retransmissions, yet **you cannot tell which hop dropped them** without captures/counters before and after the firewall. Distinguish silent drop from a very slow backend: if the server received the HTTP request and **ACKed all request bytes** yet hasn't sent HTTP headers, prioritize server queues and app processing.

### 7.4. FIN/RST and Timer Races in First-After-Idle

```text
At t=300s: proxy queues FIN (or triggers idle close)
At t=300s+1ms: client sends first request after idle
At t=300s+2ms: client receives FIN/RST
At t=300s+30ms: new connection can succeed
```

This can be a **race condition** between the close timer and a fresh request, not necessarily a TCP bug. With stale-connection validation, eviction, or transparent retries on idempotent requests, users may see only brief latency. Never blindly retry non-idempotent POSTs: the server may have processed the request before the response was lost.

## 8. NAT, Conntrack, and Firewalls After Idle Intervals

### 8.1. State Tables Differ from Routing Tables

Routing tables select **next hops by IP/policy**; NAT/conntrack stores **per-flow state and translations**. A router still having a route to `10.30.2.25` does not mean the old socket's NAT mapping still exists. A stateful firewall can drop **mid-flow ACKs/data** once it forgets a session while still allowing a **new SYN** to establish a fresh session.

```text
Client 10.20.1.10:49152 --- SNAT ---> 203.0.113.50:62001
                                  ---> Server 198.51.100.20:443

After idle threshold:
  NAT mapping client:49152 -> public:62001 expires
  Client still holds local socket ESTABLISHED
  Reused TCP data cannot use original valid translation
  New socket client:49153 -> newly allocated public:62002 succeeds
```

`203.0.113.0/24` and `198.51.100.0/24` are documentation ranges. Cloud NAT implementations vary in idle timeouts, port allocation, and TCP state tracking; devices may emit resets or drop silently—never generalize one vendor's behavior to all products.

### 8.2. Read Conntrack and Network State Only When Authorized

```bash
# On a Linux gateway/host with conntrack tools and permissions:
# Commands below are read-only; entry counts may be huge.
sudo conntrack -L -p tcp 2>/dev/null | head -n 30

# If conntrack tool is absent:
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Inspect routes and sockets (in exact namespace)
ip route get 198.51.100.20
ss -tanopi
```

**Caution:** `conntrack -L` can expose multi-tenant flows and internal IPs/PII; bound and redact output. Piping into `head` can trigger broken pipe or traverse large tables, without deleting state. **Never run** `conntrack -F`, `conntrack -D`, or restart firewalls to "refresh tables" in production—that destroys live sessions across the board.

### 8.3. When State Tables Fill Up, Even First Connections Fail

If `conntrack_count` approaches `max`, **new SYNs** can drop without any idle period. That is a **capacity** limit, not an idle timer. A "first request after off-peak" might coincide with batch jobs opening thousands of connections; check count/max, kernel messages, NAT port exhaustion, SYN drops, and concurrency. Do not blame a "10-minute timeout" when thresholds actually depend on load.

### 8.4. Hairpin NAT and Return Paths Are Separate Cases

When an internal client calls a local service's public IP, hairpin NAT may require both DNAT and SNAT so replies traverse the stateful gateway. That isn't inherently an idle bug, though stale mappings and asymmetric return paths can surface after idle periods. Separate **request/return paths** from **state expiration** using bidirectional captures; never propose new hairpin NAT rules from a single post-idle exception.

## 9. Load Balancers and Reverse Proxies: Client-Facing vs. Backend-Facing Timers

### 9.1. L7 Proxies Hold Connections on Both Sides

```text
Client --- TCP C1/TLS --- L7 proxy --- TCP C2/TLS? --- App backend

Idle timers:
  C1: frontend keep-alive/idle
  C2: upstream pool idle/connection max age
  HTTP request timeout/response timeout
  HTTP/2 max streams/GOAWAY/lifetime
```

**C1 and C2 do not necessarily share a lifecycle.** An L7 proxy can return 502 if it tries to reuse an **upstream pooled socket C2 just closed by the backend**, even though frontend C1 is healthy. An L4 TCP LB maps frontend/backend and expires idle per connection. Vendor timeout names vary—some measure **connection idle time**, others **request idle/data activity** or max connection age. Always verify product, listener, protocol, and version.

### 9.2. Classifying HTTP 502/503/504 After Idle

| Observation | Conditional Suspect | Additional Evidence Needed |
|---|---|---|
| Proxy 502 immediately on first request | Stale upstream connection/EOF/RST, protocol mismatch | Upstream reset details, backend capture |
| Proxy 503, `no healthy upstream` | Target health/readiness, scale-to-zero | Endpoint health timeline, proxy flags |
| Proxy 504 after fixed duration | Upstream response budget, backend cold start, queue | Request ID, TTFB, backend processing |
| Client `Connection reset`, no HTTP code | Client-side connection closed/dropped | Frontend TCP capture, LB logs |
| First request slow yet 200 | New TLS/connection/DNS, warming backend | Step timings: DNS/connect/TLS/app |
| HTTP 401/403 after idle | Token/session expiry, refreshed credentials | Auth logs; not a TCP failure |

HTTP 503/504 is a response **from a responder**, not proof the backend generated it. When a proxy/ingress emits the code, inspect **upstream status/transport failure reason**, backend logs, and request ID.

### 9.3. Overlapping Thresholds Across Devices

```text
Client pool idle eviction:       30 min
Frontend LB idle close:          10 min
Backend app keepalive idle:       5 min
Firewall flow idle threshold:     8 min
```

These thresholds are **simulated**. A request after 12 minutes can fail because **multiple states expired**; compare individual connection/last-byte ages and packet paths to identify which timer fired first. If the proxy's upstream pool keeps backend connections for 2 minutes while the frontend keeps 30 minutes, solving the upstream race differs completely from solving frontend closes.

## 10. Client Pools, Stale Sockets, and Valid Proactive Refresh

### 10.1. Pools Can Hold Sockets That Look "Open" Locally Yet Are Unusable

An HTTP/JDBC pool sees a socket as `ESTABLISHED` locally even after the remote server/LB closed it or NAT dropped state. **Client TCP state is not distributed truth**; the client detects breakage only upon sending/receiving packets or via keepalive/validation. Pools may offer **validate after inactivity**, idle eviction, max connection lifetime, or pre-borrow ping checks.

| Strategy | Effect | Risk If Applied Blindly |
|---|---|---|
| Evict idle before downstream idle close | Reduces stale socket reuse | More new TCP/TLS handshakes; higher CPU/latency/port usage |
| Validate stale connection before borrow | Catches some dead sockets | Extra RTT/validation load; doesn't eliminate all races |
| Max connection lifetime | Prevents overly aged sockets | Connection churn and thundering herd |
| TCP keepalive | Detects dead peers / maintains some mappings | Does not reset all app/proxy idle timers |
| HTTP/2 PING / gRPC keepalive | Maintains transport liveness per policy | Over-frequent PINGs risk `GOAWAY`/`ENHANCE_YOUR_CALM` |
| Safe retry on connection failure | Masks some stale-reuse errors | Duplicates writes if operation is non-idempotent |
| Health-check prewarming | Lowers first-request delay | Hides cold starts, wastes resources, may defeat auto-scaling |

### 10.2. Grounded Tuning Requires Evidence

If an LB is **confirmed** to close idle sockets at 10 minutes while the client pool holds them for 30 minutes, the owner can consider setting client idle eviction **below the LB cutoff** with safety margin, or enabling borrow validation. Conversely, blindly raising LB timeout from 10→60 minutes without checking memory/connection quotas and security posture can leave millions of idle sockets open and spike load. No single keepalive/eviction tuple fits every app.

## 11. First Connection: DNS Cache, A/AAAA, and Backend Selection

### 11.1. Cold DNS Lookup vs. Stale Pooled Connection

After a quiet period, a DNS cache entry may expire its TTL. The first request re-queries the resolver and may hit a **new IP, resolver timeout, or an alternate AAAA record**; subsequent requests hit cache and run fast. This is a **first-new-connection cost** on resolution, not proof an old NAT socket expired.

```text
t=00: DNS A api.lab.test -> 10.30.2.25, TTL 300s
t=10: cache TTL expired; no active socket
t=11: first request does a new DNS lookup
      resolver latency 1500ms / selected IPv6 endpoint unavailable
t=12: next request resolves from cache or uses alternate address
```

If a client **reuses a socket**, it may skip DNS lookup entirely even after TTL expires. Java/Netty/OS resolvers also cache independently; `dig` on a laptop/bastion does not prove a Pod's JVM saw the same IP. During DNS failover, stale or multi-record A/AAAA sets can make failures track backend selection rather than idle time.

### 11.2. DNS Negative Caching Complicates Diagnosis

A lookup hitting `NXDOMAIN` or resolver failure can be cached in some stacks; even after the DNS record is fixed, clients keep throwing `UnknownHostException` until negative cache expires. Java `InetAddress` applies positive/negative caching per security properties and JDK; Reactor Netty/OkHttp/JDK transport can use different resolvers. Never set fleet-wide DNS TTL=0: query storms can overload resolvers.

### 11.3. Capturing DNS Timelines from the Exact Process

```bash
# Linux, read-only; run on the authorized host/namespace
date -Is
getent ahosts api.lab.test
resolvectl status
resolvectl query api.lab.test

# If dig is available: inspect answers from chosen resolver
dig +time=2 +tries=1 api.lab.test A
dig +time=2 +tries=1 api.lab.test AAAA
```

`dig` sends live DNS queries (not passive observation), so run only when permitted; it doesn't necessarily match JVM cache/DoH/custom resolvers. Log **DNS answer, IP family, resolver, TTL, lookup duration, selected remote IP, and TCP outcome**. To compare IPv4/IPv6 fairly, keep hostname/SNI intact instead of dialing a raw IP that disables certificate validation.

## 12. ARP/Neighbor Discovery, L2 Sleep, and First Packets

### 12.1. First Packet Must Resolve Next-Hop MAC

IPv4 uses ARP for L2 neighbor resolution; IPv6 uses Neighbor Discovery (ICMPv6 Neighbor Solicitation/Advertisement). When the neighbor cache is empty or stale, the first packet must resolve the MAC. A **few milliseconds delay** is normal; if ARP/ND goes unanswered, the first attempt can suffer TCP timeout or packet loss while the second attempt succeeds once neighbor state populates.

```text
Client wants 10.30.2.25
  route lookup -> next hop 10.20.1.1 on eth0
  neighbor cache missing
  ARP who-has 10.20.1.1
  ARP reply from router MAC
  Ethernet frame with TCP SYN then transmitted to next hop
```

**ARP resolves the next hop**, not necessarily the remote server IP directly. Only on-link subnets ARP the remote IP directly. Over VPN/TUN L3 interfaces, ARP may not exist at all; check interface type and overlay architecture.

### 12.2. Stale Neighbor vs. TCP Idle Signals

| Evidence | Suggests |
|---|---|
| Delay before SYN due to ARP resolution | L2 neighbor/next-hop, not socket read timeout |
| SYN reaches router yet not server | Routing/firewall/transit, unlikely ARP |
| Duplicate ARP replies / changing MAC | IP conflict, MAC mobility, L2 failover |
| Fails first time only after Wi-Fi sleep/roam | Reassociation, power saving, DHCP/route/captive portal |
| Only IPv6 fails after idle | ND/RA lifetime, ICMPv6 filtering, IPv6 route |
| TCP already established, data drops | Not simple cold ARP; check state mapping and neighbor path |

### 12.3. Safe Observation

```bash
ip -4 neigh show
ip -6 neigh show
ip route get 10.30.2.25

# Authorized capture on the exact interface
sudo tcpdump -ni eth0 -tttt -c 100 \
  '(arp or icmp6 or (tcp and host 10.30.2.25 and port 443))'
```

`tcpdump -i any` and packet offloads can show duplicate frames or checksum anomalies; record exact interface, BPF filter, capture drops, and clock state. If only a Wi-Fi laptop fails after sleep while wired Ethernet with the same app passes, prioritize client L2/sleep/wake/VPN recovery over server timeouts.

## 13. First TCP SYN: Retransmission, SYN Backlog, and Connection Admission

### 13.1. Measuring First-Packet Connection Establishment

```text
t=0ms     Client SYN -> destination
t=1000ms  SYN retransmit (interval example, not universal)
t=3000ms  another attempt/retry by application
t=3020ms  SYN-ACK from backend
t=3040ms  ACK, TCP established
```

A dropped SYN due to firewall, ARP, server SYN backlog, or LB target health slows or times out TCP connect; **SYN retransmission schedules** are OS-dependent, not universal across Linux/Windows. An app retry at t=3s often uses a **new source port**, creating a different 5-tuple that can land on a different backend. Link individual TCP connections and attempt IDs.

### 13.2. Separating SYN Drops from RST (Connection Refused)

- **SYN gets no SYN-ACK/RST:** route/ACL/firewall drop, return path, middlebox state, or server overload; needs two-point captures.
- **SYN gets fast RST:** no listener, wrong `targetPort`, or active rejection; does not wait for connect timeout.
- **SYN-ACK returns yet client never ACKs:** client path/host state, SYN-ACK capture/ACK route, middlebox.
- **Handshake completes yet no TLS ClientHello follows:** client app/pool/proxy stalled before TLS or queued; don't blame SSL certificates.
- **Handshake and TLS pass, HTTP stalls:** pivot to app/server/DB queues rather than SYN backlog.

### 13.3. "First Connection Fails" Right When a Server Opens Its Port

Right after Pod/VM startup or firewall rollout, the app may not have bound the port yet, the LB hasn't marked it healthy, endpoints aren't published, or routes haven't converged. The first SYN hits RST/no target, and seconds later it works. Check **readiness/startup probes, endpoint publication timestamps, LB health transitions, listening sockets, and rollout events**. Never mistake a passing second request for client NAT idle expiration.

## 14. First TLS Handshake, Resumption, and Certificate-Path Work

### 14.1. Full TLS Handshake vs. Reused/Resumed

Opening a fresh TLS session incurs:

- TCP connect (for HTTPS over TCP) and proxy `CONNECT` (if proxied).
- TLS `ClientHello`/`ServerHello`, certificate exchange/validation, and ALPN negotiation.
- Cryptographic CPU work, TLS session ticket/PSK cache lookup, and OCSP stapling/chain verification per stack.
- mTLS client certificate selection/validation if configured.

Subsequent requests on the same TCP socket **skip handshakes entirely**; new connections using TLS resumption can also be faster than full handshakes when supported. A slow first call after **JVM startup, TLS cache expiry, or cert rotation** can occur with zero packet loss.

### 14.2. Never Use a TLS Failure as Proof TCP Failed

```text
TCP SYN -> SYN-ACK -> ACK: 20ms
TLS ClientHello -> ... -> alert: 200ms
Java error: SSLHandshakeException PKIX path building failed
```

Root cause sits in trust/certificates/SNI/TLS policy, not connect timeout. If a TLS handshake times out only after idle, suspect proxy upstream stale channels, crypto CPU, or PKI responder delays; inspect the exact **TLS hop** and certificate metadata. Enabling JSSE `-Djavax.net.debug=ssl,handshake` **mutates logging** rather than passively observing; it adds overhead and leaks host/cert metadata, so enable only with approval.

### 14.3. TLS 1.3 Early Data (0-RTT) Is Not a Universal Fix

TLS 1.3 supports early data in compatible stacks, yet **0-RTT carries replay risks** and should not be used for side-effectful operations without explicit protection. Rely on TLS session resumption and connection pooling per client/provider policy rather than disabling certificate verification or mTLS to shave first-request latency.

## 15. Backend Cold Start, Lazy Initialization, and Scale-to-Zero

### 15.1. Not Every "First Request" Delay Is a Network Cause

A newly started Java/Spring process spends time on **class loading, JIT compilation, dependency init, TLS keystore loading, datasource pool creation, connection validation, lazy cache fills, and CPU warmup**. Scaled-to-zero containers/functions must **start processes, pull images, mount volumes, init runtimes, and register endpoints** before replying. When the backend receives the request promptly yet **waits seconds before writing HTTP headers**, do not blame TCP routing.

### 15.2. Inspect Three Separate Intervals

```text
t0: Client starts request
t1: TCP/TLS ready, request bytes delivered to proxy
t2: Backend accepts request
t3: Backend starts executing handler
t4: Backend sends first response byte
t5: Client finishes response body

Network connection establishment = t1 - t0 (when fresh socket)
Proxy/backend queue            = t3 - t2
App processing to first byte   = t4 - t3
Response transfer              = t5 - t4
```

With HTTP/2 reuse or async queues, stages overlap; measure with distributed traces and per-attempt spans. Scaled-to-zero backends can have requests queued at the proxy waiting for wake-up, producing gateway 503/504 before any handler runs. Correlate **autoscaler events, cold-start metrics, readiness/target health, and proxy response flags**.

### 15.3. Distinguishing Helpful Warmup from Masking Bugs

A synthetic health check every 30 seconds can keep a service warm and make the symptom disappear. That **supports a cold/idle mechanism**, yet doesn't explain where the cost sits: startup, DB pool, DNS, TLS, LB, or NAT state. Leaving an indefinite heartbeat can also defeat scale-to-zero and inflate costs; weigh SLO vs. cost within owner-approved load budgets.

## 16. VPN/IPsec and Hybrid Links: SA, DPD, Rekey, and NAT-T After Idle

### 16.1. Outer VPN Sessions Differ from Inner App Connections

```text
Java client TCP to cloud private IP
         |
  enterprise routing
         |
  VPN gateway A
    IKE SA / Child SA / ESP or UDP NAT-T
         |
  Internet / NAT / firewall
         |
  VPN gateway B -> cloud backend
```

IKE SA can report `ESTABLISHED` while a Child SA expired, traffic selectors mismatched, NAT-T UDP mapping dropped, gateway routes hadn't converged, or a rekey was mid-flight. **VPN status Up does not prove inner TCP SYNs reach the cloud.** If the first post-idle packet triggers DPD/rekey or a fresh Child SA negotiation, the first request slows or fails while the next succeeds once the tunnel recovers.

### 16.2. DPD and Rekeys Are Not Application Heartbeats

- **Dead Peer Detection (DPD):** tracks peer liveness in IKE, not inner TCP/HTTP endpoint health.
- **IKE/Child SA lifetimes:** expire/rekey by time or byte volume, not necessarily after "10 minutes of no HTTP."
- **NAT-T UDP mapping:** can expire when UDP/4500 is silent even while the gateway shows IKE control state Up.
- **Route/BGP convergence:** prefixes can flap; session Up does not prove effective FIBs in the cloud/subnet recovered.
- **Asymmetric return:** SYN crosses tunnel A while replies follow route B and drop at a stateful gateway lacking state.

### 16.3. Putting Evidence at the Right Location

| Location | What to Read | Limitation |
|---|---|---|
| Client/branch | Route to inner destination and source address | Does not prove IPsec SA health |
| VPN gateway A | IKE/Child SA, traffic selectors, DPD/rekey events, encrypt counters | Rising counters don't prove cloud backend reached |
| WAN/NAT | UDP/500, UDP/4500, or ESP metadata, NAT mapping state | Encrypted payload hides inner app |
| VPN gateway B | Decrypt counters, selector policy, next-hop | Does not prove server received SYN |
| Cloud route/firewall | Effective routes/flow logs in exact VPC/VNet | `ACCEPT` doesn't equal TCP handshake |
| Backend | TCP PCAP, TLS/HTTP logs | Request arrival doesn't guarantee reply returns |

**Never clear SAs or restart production VPNs to test**: it disrupts active flows and destroys evidence. If synthetic checks across the tunnel are needed, pick an **authorized host/port**, keep frequency low, and monitor specifically across quiet windows.

## 17. UDP, DNS, and QUIC/HTTP/3: Do Not Apply TCP Models Blindly

### 17.1. UDP Mappings Follow Different Dynamics Than TCP

NATs/firewalls often expire UDP mappings faster than established TCP; UDP **has no SYN/FIN/RST**. For a DNS query after idle, the first packet can drop due to expired NAT/route/ACL while the retry succeeds because the app retransmits. Still, DNS timeouts also come from resolvers/caches/capacity—never blame NAT solely because a UDP retry passed.

### 17.2. QUIC Is Not HTTP/2 over TCP

QUIC runs over UDP with integrated TLS 1.3, **Connection IDs**, idle timeouts, path validation/migration, and connection resumption depending on implementation. When a UDP NAT mapping expires after idle:

- An existing QUIC connection may lose reachability over the old 5-tuple.
- Endpoints may establish a new mapping/path migration and continue if supported.
- The app may fall back to HTTP/2/TCP, making a "successful retry" actually traverse a completely different transport protocol.
- QUIC `CONNECTION_CLOSE`, idle timeout, and handshake timeout **differ** from TCP RST/FIN.

### 17.3. Ensuring Fair Comparisons

```bash
# Only when HTTPS endpoint is authorized and curl supports options/protocols
curl -v --connect-timeout 3 --max-time 8 \
  --http1.1 https://api.lab.test/health

# Not every curl build includes HTTP/2 or HTTP/3:
# curl --http2  https://api.lab.test/health
# curl --http3  https://api.lab.test/health
```

Record the **actual negotiated HTTP version**, remote IP, IPv4/IPv6, proxy, and source. Filtering TCP only misses UDP/443 HTTP/3 traffic entirely. Falling back from HTTP/3 to HTTP/2 can hide a UDP mapping issue; never lump results of two transports into one bucket.

## 18. Java HTTP Clients: Reusable Sockets and First-Call Timings

### 18.1. JDK HttpClient, Apache HttpClient, OkHttp

| Client | Config/Signals to Inspect | Why First-After-Idle Fails |
|---|---|---|
| `java.net.http.HttpClient` | Connection reuse, `connectTimeout` and per-`HttpRequest.timeout`, cause chain | Invalid pooled socket, first connect/DNS/TLS, total request timeout |
| Apache HttpClient 4.x | Connection request timeout, connect, socket/read, stale validation/eviction, pool stats | Lease wait or stale backend socket after idle |
| Apache HttpClient 5.x | Connection manager, `ConnectionConfig`/`RequestConfig`, response timeout, lifetime | Pool reuse/eviction and response budgets differ by version |
| OkHttp | `connectTimeout`, `readTimeout`, `writeTimeout`, `callTimeout`, `ConnectionPool`, `EventListener` | Reused socket closed by LB, route fallback/retry, cold DNS/TLS |
| Spring RestTemplate | **Active request factory** and underlying client | Configuring an unused bean leaves real sockets unchanged |
| Spring WebClient/Netty | Reactor Netty `ConnectionProvider`, pending acquire, response timer, channel event logs | Pool eviction/keepalive, event-loop starvation, timeout operator |
| Feign/declarative HTTP | Underlying transport + `Retryer` config | Silent retries hide failing first attempts |

For a "first request after 10 minutes," verify **whether the library actually reused physical connection C1**. If the client already evicted C1 and opened a fresh socket C2, stale C1 **cannot explain** the error—look instead at cold DNS/TLS or LB admission.

### 18.2. Measuring at the Event Level in OkHttp

Events such as `dnsStart/dnsEnd`, `connectStart/connectEnd`, `secureConnectStart/secureConnectEnd`, `connectionAcquired`, `requestHeadersStart`, `responseHeadersStart`, and `callFailed` cleanly distinguish **new connections from reused pooled connections**. Exact event names/availability vary by version; check the running library. Never turn on body-logging interceptors in production where credentials/tokens could be logged.

### 18.3. First Request Fails Yet Users Never See It

```text
Logical GET /catalog
   Attempt #1 on idle pooled TCP C1:
      write -> RST from proxy
   Attempt #2 on new TCP C2:
      connect, TLS, GET -> HTTP 200

Application UI: HTTP 200, total latency 650ms
Proxy/LB: one rejected/reset attempt + one success
```

Watching only HTTP 200 rates hides stale-socket churn. Count **attempts per logical request**, retries by cause, and tail latency. Retries are safer on idempotent GETs; retrying a side-effectful payment POST **is unsafe** if the response was lost after server commit.

## 19. JDBC/DB Connection Pools After Idle

### 19.1. HikariCP: Two Different Failures Called the Same Name

- **Pool acquisition timeout:** `HikariPool - Connection is not available, request timed out after...` means the caller could not borrow a connection—often before any network socket activity occurred.
- **Stale borrowed JDBC connection:** the pool hands out an in-memory logical handle whose underlying physical socket was closed by the DB server, DB proxy, or LB after idle; the first query hits `Connection reset`, `Communications link failure`, `EOFException`, or vendor errors.
- **Cold physical connection creation:** the pool shrunk idle connections or just started, so the first `getConnection` performs DNS/TCP/TLS/auth; latency jumps even though no socket went stale.
- **DB overload/locks:** slow transactions hold connections, growing pool wait queues; post-idle errors can simply coincide with a scheduled batch job.

### 19.2. HikariCP Timeouts Are Not Interchangeable

| Hikari Property | Purpose | What It Is Not |
|---|---|---|
| `connectionTimeout` | Wait time to borrow a connection from pool | JDBC driver TCP connect timeout |
| `validationTimeout` | Timeout checking connection liveness | HTTP request timeout |
| `idleTimeout` | Retires idle connections per pool policy | NAT/LB idle timeout |
| `maxLifetime` | Max age of a pooled connection before retirement | DB statement execution timeout |
| `keepaliveTime` | Periodic keepalive/validation of idle connections per Hikari policy | HTTP/2 PING or OS TCP keepalive |

Never infer units from similar names. Some Hikari properties take milliseconds; pgJDBC's `socketTimeout/connectTimeout` are commonly seconds; MySQL Connector/J often uses milliseconds. Check the exact driver version and effective config.

### 19.3. Comparing DB Server-Side Idle Close with Pool Lifetime

MySQL enforces `wait_timeout`/`interactive_timeout`; PostgreSQL or managed DB proxies have their own session/idle policies. A standalone PostgreSQL server does not normally close every idle TCP connection after "a 10-minute default" like some MySQL/proxy setups—**never apply one DB's timeout across all engines**. Correlate connection idle age, DB logs, and query failure times.

When DB logs confirm the server sent FIN to close idle sessions while the pool kept the socket, owners can tune **keepalive/validation/idle eviction/maxLifetime**; never "fix" it by multiplying DB idle timeout 100x if DB `max_connections` is tight. Re-verify pool reuse and DB capacity afterward.

### 19.4. First Query After Idle Can Stall on Auth or Lazy Pool Init

```text
t=0  Hikari pool starts with minimumIdle=0 (illustrative)
t=10 minutes idle
t=10m+ request arrives -> Hikari creates physical JDBC connection
    DNS (perhaps cold) -> TCP -> TLS -> authentication -> validation
    then SQL execute
t=10m+ next request reuses same DB connection -> faster
```

If delays occur only when **the pool has zero idle connections** rather than stale sockets, the fix differs: size pools for the SLO, optimize startup/auth, and verify DB `max_connections` and backpressure rather than turning on aggressive keepalives to keep sockets alive forever.

## 20. gRPC HTTP/2: Channel Idle, PING, GOAWAY, and Deadlines

### 20.1. Deadlines End RPCs, Not Keep Channels Alive

`DEADLINE_EXCEEDED` can arise from caller queueing, connect/TLS, slow servers, or retries/backoff. A gRPC channel transitions across `IDLE`, `CONNECTING`, `READY`, `TRANSIENT_FAILURE`, or `SHUTDOWN` per client API. **Transitioning from `IDLE` to `CONNECTING`** makes the first RPC slower than calls on a `READY` channel; that alone is not an LB idle-close bug.

### 20.2. Inspecting `waitForReady` and Bounded Keepalive

- `waitForReady` lets an RPC wait for a connection/peer in certain states; **it sets no deadline** and does not guarantee success.
- `withDeadlineAfter(...)` caps total RPC time and inherits any tighter parent context deadline; compute **remaining budget**.
- gRPC keepalive/PING policies must stay within **server/proxy enforcement limits**, as excessive PINGs trigger `GOAWAY ENHANCE_YOUR_CALM` and disconnects.
- HTTP/2 `GOAWAY` can also signal **connection draining, max age, or deploy**, not solely keepalive abuse; inspect debug/data frames and timestamps.
- Long-lived gRPC streams behave differently after idle than unary RPCs; separate **stream idle**, **channel idle**, and **VPN/NAT idle**.

### 20.3. Retries Require Idempotency

If the backend commits `CreatePayment` and the gRPC response drops on proxy close, client `UNAVAILABLE` or `DEADLINE_EXCEEDED` does not prove the write rolled back. Never enable transparent app/mesh retries on writes without idempotency keys. For bounded read-only unary retries within deadline, log **attempt count, backoff, and peer endpoint** so masked first-attempt failures remain visible.

## 21. Kubernetes, Service Mesh, Autoscaling, and Rollouts Causing First-Call Failures

### 21.1. A Service VIP Does Not Tell Which Backend Pod Received the Call

```text
Java Pod source
    |
  Kubernetes Service ClusterIP:port
    |
  kube-proxy/IPVS/eBPF / service-mesh routing
    |
  Pod A Ready   Pod B Terminating   Pod C Starting
```

The first request after a quiet spell may hit a **newly started Pod** with cold caches/pools or one that just flipped Ready; the retry lands elsewhere. When Service endpoints/EndpointSlices shift during rollouts or scaling, a "first-call failure" may simply **coincide with target health/readiness transitions**. Check Pod restarts, readiness transitions, EndpointSlices, proxy endpoint state, and actual 5-tuple remote Pod IPs.

### 21.2. L7 Mesh Retries Mask Upstream Socket Resets

With sidecars/ambient gateways/ingress, the client may keep a healthy HTTP/2 channel to the local proxy while the proxy pools connections to backends. A stale upstream socket hitting `upstream reset` on the first request may be retried silently by Envoy/ingress, turning into a latency spike with a final HTTP 200.

Inspect **proxy response flags/details, upstream transport failure reasons, retry counts, upstream clusters/hosts, and request IDs** instead of final HTTP codes alone. Never assume every `503 UF` is a certificate error; upstream refused, stale sockets, or endpoint health can trigger it, and flag names vary by proxy version.

### 21.3. Pod Lifecycle Rules

- **Startup probe:** gives slow-starting apps time before liveness intervenes; does not replace readiness.
- **Readiness probe:** keeps unready Pods out of Service pools, yet superficial checks can report Ready while DB/TLS/route pools aren't usable.
- **PreStop / termination grace / draining:** backends should stop accepting new connections, finish open ones, and signal proxies; a post-idle request hitting a terminating Pod's socket can be reset.
- **Horizontal autoscaling / scale-to-zero:** waking Pods/nodes/images adds real **backend startup** delay rather than network RTT.
- **Node/CNI policy convergence:** eBPF/iptables/route updates or cloud ENI attachment can briefly drop new flows right after scaling.

Never raise readiness timeouts just to mask errors. Collect backend logs, endpoint readiness, and trace timings to pinpoint **what wasn't ready**.

## 22. Recording System Evidence: Four Kinds of Time

### 22.1. Event Timestamp, Monotonic Elapsed, Log Ingestion, and Sampling

A single log record can involve:

1. **Event time:** when the request/packet occurred (UTC, subject to host clock drift).
2. **Duration/elapsed:** intervals measured via monotonic clock to split DNS/connect/TLS/TTFB/idle.
3. **Ingestion time:** when the collector received the log, potentially lagging behind the incident.
4. **Aggregation window:** 1–10 minute flow logs or 30s/1m metric buckets (product-dependent), not the exact instant of one SYN.

Never sort by ingestion time and claim the proxy closed after the client sent. Sync clocks, record timezone, precision, request/connection IDs, and handle sampling/drops. With aggregated 1-minute flow logs, never claim an RST occurred at exact second `03:01:23`.

### 22.2. Minimal Log Fields to Separate Logical Calls and Attempts

| Field | Why It Matters |
|---|---|
| Request/trace ID | Joins client–proxy–server |
| Attempt index | Reveals hidden retries |
| Connection/socket ID | Distinguishes old C1 from new C2 |
| Local/remote IP:port, protocol | Matches 5-tuple and NAT paths |
| Connection age, idle since last byte | Pinpoints threshold instead of guessing "~10 min" |
| DNS answer / selected address family | Tracks cold lookups and IPv4/IPv6 fallback |
| Effective timers | Pool idle, LB idle, request budget, read/write |
| Stage durations | Pool, DNS, TCP, TLS, write, TTFB, body |
| Error class/status, cause chain | FIN/RST/drop vs. TLS/HTTP/DB |
| Retry reason/backoff | Shows what self-recovery did |
| Backend Pod/target/zone/version | Separates cold target from reused socket |
| NAT/proxy translation metadata | Correlates packets across middleboxes |
| App business outcome | Confirms whether server processed/committed before loss |

Never log cookies, bearer/JWT tokens, DB passwords, raw PII payloads, or private keys; connection IPs/ports may also be sensitive per org policy.

### 22.3. Presenting a Clear Timeline

```text
Event 12:00:00.000  GET /health via C1         -> HTTP 200
Event 12:00:00.020  C1 idle begins
Event 12:08:00.020  LB idle close/forget state -> verify source
Event 12:10:00.000  GET /health attempt 1 C1   -> RST/EOF at 12:10:00.010
Event 12:10:00.030  New TCP C2 started
Event 12:10:00.065  TCP three-way handshake OK
Event 12:10:00.140  TLS complete
Event 12:10:00.210  GET /health attempt 2 C2 -> HTTP 200
```

When proxy logs lack a connection ID, join via 5-tuple + timestamp + upstream host, noting that NAT/port reuse and HTTP/2 multiplexing can make joins non-unique. Record **confidence level** and identity limits.

## 23. Linux Tools: Reading Routes, Sockets, TCP Timers, and Host State

### 23.1. Taking Read-Only Snapshots Without Changing Config

```bash
date -Is
hostname
ip -brief addr
ip route get 10.30.2.25
ip -6 route show

# Socket states and timers; PID visibility depends on privileges
ss -nto
ss -tanpi

# Effective kernel TCP keepalive defaults for this namespace/host
sysctl net.ipv4.tcp_keepalive_time
sysctl net.ipv4.tcp_keepalive_intvl
sysctl net.ipv4.tcp_keepalive_probes
sysctl net.ipv4.tcp_user_timeout

# Conntrack capacity where available and permitted
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max
```

`ss -o` prints socket timers (names/semantics depend on kernel), helping detect retransmit/RTO and keepalive timers. **Never conclude "no timer shown" means no LB idle timeout exists**; middlebox timers do not appear in client OS socket output.

### 23.2. Authorized TCP/HTTPS Probes

```bash
# Test only valid endpoints; avoid batches or port scanning.
nc -vz -w 3 10.30.2.25 443

# Curl opens a fresh request; it does not measure Java's pooled socket.
curl -v --connect-timeout 3 --max-time 8 \
  -o /dev/null \
  -w 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.test/health
```

`time_*` fields in curl are typically **cumulative durations from transfer start**—for example, the TLS segment is roughly `time_appconnect - time_connect` when applicable without proxy complications, while `ttfb` includes DNS/connect/TLS. **Never sum cumulative values** and call that the total. `curl` also has different resolvers, truststores, and proxies than the JVM, serving as a **control** rather than a replacement for Java per-connection tracing.

### 23.3. Packet Captures on the Exact Interface

```bash
# Example only when authorized; eth0 and endpoint are illustrative.
sudo tcpdump -ni eth0 -tttt -vv -c 160 \
  'tcp and host 10.30.2.25 and port 443'

# When suspecting fresh DNS/UDP failures and authorized:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'udp and port 53'
```

If DoH/DoT is active, UDP/53 filters miss DNS; in overlays/service meshes, host `eth0` differs from Pod interfaces; HTTP/3/QUIC uses UDP/443 with no TCP SYN. PCAPs can capture sensitive metadata/payloads, so bound packet counts and retention. A single-point capture **cannot** locate where a packet was lost without corroboration from another hop.

## 24. Windows/macOS and Remote-Client Sleep/Reconnect

### 24.1. Windows (Read-Only PowerShell Except Explicit Probes)

```powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Established
Get-NetTCPConnection -State TimeWait

# Commands that initiate connections/DNS lookups; run only with permission:
Resolve-DnsName api.lab.test
Test-NetConnection -ComputerName api.lab.test -Port 443 -InformationLevel Detailed
```

When failures follow laptop sleep/hibernate, check **Wi-Fi reassociation, DHCP renewal, VPN re-establishment, route metrics, DNS resolvers, and source IPs**. The process may still hold a TCP socket while the underlying NAT/VPN path changed, causing the first write to hit a stale socket. Never restart routers/VPNs or disable security software purely to test without permission.

### 24.2. macOS

```bash
date -u
ifconfig
netstat -rn -f inet
route -n get 10.30.2.25
scutil --dns
netstat -anv -p tcp
```

VPN `utun*`/Network Extensions and per-app routing can make a terminal's route differ from the failing app's route. Compare network service order/source, route selection, and capture from the authorized context. Sleep/wake can alter IPv6 RA/ND and IP family preference—never default to "keepalive is too long."

## 25. Reading Multi-Point Packet Captures: SYN, Data, Reply, and Stale Reuse

### 25.1. Quick Diagnostic Matrix

| Client Sees | Gateway/LB Sees | Backend Sees | Reasoning Direction |
|---|---|---|---|
| Slow ARP/NS before SYN | No SYN at gateway | No request | Neighbor/next-hop/L2 cold |
| SYN retransmits | SYN on source side only | No SYN | Drop between points, route/ACL/return path |
| SYN/SYN-ACK/ACK complete | Flow established | TLS handshake seen | TCP healthy; measure TLS/HTTP next |
| Data on **old C1**, no ACK | No session C1 | No data seen | NAT/firewall state expired; needs confirmation |
| Client sees RST reusing C1 | LB logs idle reset | Request absent | Candidate L4/L7 stale connection |
| Client sees HTTP 502 | Proxy upstream reset | Backend reset/FIN | Upstream C2 stale, not frontend C1 |
| TCP/HTTP request reaches server | Proxy/route healthy | Handler spends 5s in init | Backend warmup/cold start |
| Old C1 fails, fresh C2 succeeds | New state created | New request accepted | Supports idle reuse; device still unisolated |
| UDP/443 first call fails | NAT UDP mapping expired? | QUIC path migration/fallback | QUIC/UDP; do not look for TCP FIN/RST |

### 25.2. 5-Tuples and Sequence Numbers

A TCP 5-tuple comprises source IP/port, destination IP/port, and protocol=6. To verify packets belong to the **same connection C1**, check matching tuples in the window, TCP sequence/ack numbers, and transport/proxy IDs; NAT can rewrite tuples across hops. A **new socket C2** gets a different ephemeral source port or reuses a port later; never identify a connection by port alone without timestamps and sequence numbers.

### 25.3. Packet Captures Do Not Replace Policy Logs

Client seeing SYN retransmits while the gateway sees no SYN can stem from wrong interface/filter, hardware offload, BPF drops, or routing via another attachment. Only **captures before and after a boundary**—matching flow/time with verified coverage—combined with firewall/NAT counters give strong proof of a boundary drop. Never claim "AWS security group blocked SYN" from a single laptop pcap.

## 26. Decision Tree for Post-Idle or First-Attempt Failures

```mermaid
flowchart TD
  A["First request fails or slows after quiet interval"] --> B["Record source, dst IP:port, UTC, client version, attempt ID"]
  B --> C{"Physical connection reused?"}
  C -->|"Yes"| D["Check age, last byte, FIN/RST or silent drop on C1"]
  C -->|"No / unknown"| E["Measure pool wait, DNS, ARP/ND, TCP connect, TLS"]
  D --> F{"Old C1 fails; fresh C2 succeeds?"}
  F -->|"Yes"| G["Compare LB/NAT/firewall/server idle close; multi-point capture"]
  F -->|"No"| H["Check backend processing, HTTP response, timers and network"]
  E --> I{"TCP handshake completed?"}
  I -->|"No"| J["SYN/ARP/ND/route/firewall/return path, peer readiness"]
  I -->|"Yes"| K{"TLS and HTTP request completed?"}
  K -->|"TLS slow/fails"| L["Full handshake, resumption, trust, proxy, CPU"]
  K -->|"HTTP request delivered"| M["TTFB, cold backend, DB pool, queue, rollout"]
  H --> N["Correlate proxy and backend logs by request/connection ID"]
  G --> O["Find exact expired state owner and timer semantics"]
  J --> N
  L --> N
  M --> N
  O --> P{"Safe to retry current operation?"}
  N --> P
  P -->|"No / unknown"| Q["Do not replay writes; reconcile server outcome"]
  P -->|"Yes"| R["Bounded retries with jitter and global deadline"]
  Q --> S["Controlled change + negative/security regression tests"]
  R --> S
```

**Explanation:** if the client does not expose connection reuse state, do not jump down the `Yes` branch merely because timing aligns with an idle threshold. Collect event timelines/pcaps or pool logs. If C1 fails and C2 succeeds, suspect **stale connection**, while still isolating whether **LB, firewall/NAT, server idle close, or proxy backend socket** caused it. If C2 is also slow right after backend startup, investigate **cold start** rather than extending keepalives.

## 27. Case Study A — Client Pooled Connection Outlives LB Idle Timer

**Simulated context:** a Java app uses HTTP/1.1 keep-alive through an L4 load balancer. The client pool keeps idle sockets for 30 minutes, while the LB owner confirms the LB cleans up idle connections after ~10 minutes. The first request after 12 minutes gets `Connection reset by peer`; retrying GET on a fresh TCP socket succeeds.

### 27.1. Verifiable Timeline

```text
12:00:00  GET /products via C1                HTTP 200
12:00:01  C1 becomes idle in client pool
12:10:xx  LB idle-state transition             confirm via LB logs
12:12:00  GET /products via SAME C1            RST/EOF
12:12:00  New TCP C2 / TLS                    success
12:12:01  GET /products via C2                 HTTP 200
```

**Discriminating evidence:** client event logs show `connectionAcquired C1` with no new DNS/connect on attempt 1; PCAP records RST/FIN on exact C1; LB connection/idle logs/counters or two-point captures match timing; fresh C2 gets new state. **Do not conclude solely from "10 minutes"**: a server idle close, Apache HttpClient stale pool, or firewall can produce identical symptoms.

**Conditional remediation:** owners evaluate client-side idle eviction/validation so old sockets aren't reused past upstream close times, or align idle timers if design requires. Do not blindly bump LB idle timeouts to hours. Validate post-change at 30s/5m/12m/20m, measuring first-attempt error rate, latency, connection churn, and ensuring GET retries never mask write errors.

## 28. Case Study B — Firewall Drops TCP State After Idle While Client Stays ESTABLISHED

**Context:** a client holds a direct long-lived TCP socket to a DB. A stateful firewall between them enforces an owner-confirmed idle flow expiry; the app sends no idle traffic, so its local socket stays `ESTABLISHED`.

```text
Client TCP C1: ESTABLISHED, no recent user data
Firewall:      state entry for C1 expired (verified counters/log)
First query:   client sends TCP data with ACK, no new SYN
Firewall:      rejects/drops mid-flow packet without state
Client:        retransmissions and socket timeout
New C2:        SYN creates firewall state -> query succeeds
```

**Diagnosis:** exact TCP sequence/5-tuple for C1, firewall session log `expired`, capture **before** firewall showing data and **after** firewall missing it; new SYN C2 allowed and backend accepts query. Mid-flow `ACK` drops **do not** prove the routing table is wrong; routing can be fine while session state expired.

**Action:** owners assess whether long-lived connections are needed, validation/keepalives, firewall policies, session table capacity, and timer semantics. Never add allow-all rules or flush state; re-verify existing/idle/new connections, throughput, security controls, and DB query correctness.

## 29. Case Study C — NAT Mapping Expires After Idle; App Retry Changes Source Port

**Context:** client `10.20.1.10:49152` calls public API `198.51.100.20:443` through cloud NAT; after a long idle, the reused socket drops, and the app opens a fresh connection `10.20.1.10:49153` that succeeds.

| Simulated Observation | C1 After Idle | Fresh C2 |
|---|---|---|
| Client tuple | `10.20.1.10:49152→198.51.100.20:443` | `10.20.1.10:49153→198.51.100.20:443` |
| NAT translated source | Old mapping gone | New public IP:port mapping |
| Client packets | TCP data retransmits | SYN, SYN-ACK, ACK |
| External server | Sees no request on C1 | Receives GET and returns 200 |
| User-facing | Timeout or retried | Success |

**Proof requirements:** NAT connection metadata/counters showing C1's mapping expired, packet paths on both sides of NAT, request/response timestamps, and exact translated tuples. Seeing two different source ports alone **is insufficient**: any client retry opening a new socket uses a new port even without NAT issues.

**Remediation:** owners review client pool max idle/keepalive, NAT idle policies, and connection management while checking NAT port allocation headroom. Do not try to keep every connection alive forever, disable security logging, or resize NAT capacity by guesswork.

## 30. Case Study D — Proxy Frontend Alive, Stale Upstream Causes HTTP 502

**Simulated context:** browsers keep HTTPS sockets to an ingress proxy; the proxy keeps a separate upstream pool to a Java backend. The backend closes idle keep-alives at 5 minutes, while the proxy holds upstream sockets for 15 minutes. After 8 minutes quiet, the browser gets a fast HTTP 502; the next request returns 200.

```text
Browser -- frontend TCP C1 (healthy) --> L7 Proxy
                                            |
                                  reuses upstream C2
                                            |
                                 Backend closed C2 after idle
                                            |
                                Upstream reset/EOF -> HTTP 502
Next request:
    New upstream C3 -> backend -> HTTP 200
```

**Evidence:** frontend TLS/TCP and request delivery to the proxy succeed; proxy **emits** 502 and logs `upstream reset before response`/equivalent, while the backend logs no HTTP request for attempt 1; backend-side captures show FIN/RST or closed upstream C2. C1 and C2 are **two distinct connections**, so tuning frontend idle timeout won't fix stale upstream C2.

**Remediation:** owners align proxy upstream idle eviction/validation with backend close/drain policy, restricting retries strictly to safe operations. Validate after 5/8/15 minutes via proxy flags, HTTP p99, and backend error counts.

## 31. Case Study E — MySQL Closes Idle Session, Hikari Pool Reuses Old Socket

**Context:** DB or DB proxy closes idle sessions at 10 minutes per verified config; Hikari pool retains physical socket C1. After 12 minutes without queries, the first SQL fails with `Communications link failure`, while new physical connection C2 succeeds.

| Evidence | Interpretation |
|---|---|
| C1 age > DB/proxy idle threshold | Stale reuse risk |
| DB/proxy log shows C1 closed during idle | Close origin confirmed |
| Borrow hands out C1 without sufficient validation | Pool failed to detect dead socket |
| First SQL fails and DB received no SQL | Matches stale session |
| Fresh JDBC C2 connects/auths/queries cleanly | DB reachable on new connections |

**Do not conclude from a single exception:** `Communications link failure` can also come from routing, TLS, or mid-query server disconnects. Join DB session IDs, connection close times, and TCP captures to confirm **whether the server received/committed the query**.

**Post-change check:** align idle eviction/validation/Hikari `keepaliveTime`/`maxLifetime` with DB idle policies without exceeding DB connection limits. Never retry raw `INSERT`/`COMMIT` with uncertain outcomes; enforce idempotency and transaction integrity.

## 32. Case Study F — First JDBC Query After Scale-Up Is Slow Due to Lazy Physical Connect

**Context:** a Spring service scales out with no pre-built physical DB connections; the first `getConnection` resolves DNS, completes TCP/TLS, authenticates to DB, then runs SQL; subsequent calls reuse the connection.

```text
First request after deployment:
  Hikari pool idle=0
  DNS          100ms
  TCP/TLS      250ms
  DB login     600ms
  SQL           40ms
  Total       ~990ms

Subsequent:
  Reused physical connection + SQL ~40ms
```

**Distinguishing from Case E:** there was no stale C1; the first call legitimately created a **fresh connection**. Measure pool creation duration, JDBC connect/auth, DB session logs, and readiness. This is cold-start cost, not NAT packet loss.

**Remediation:** if SLOs require it, owners can bounded-prewarm pools, optimize startup/readiness, and check total DB `max_connections` across all replicas—never configure 100 connections per Pod if DB capacity cannot support it.

## 33. Case Study G — DNS TTL Expires and Fresh Connect Hits a Failing Backend

**Context:** `api.lab.test` has A records `10.30.2.25` (unhealthy) and `10.30.2.26` (healthy) during a rollout. Under steady traffic, the client reuses TCP C1 to `.26`. After idle, the pool evicts C1, the process re-resolves DNS, attempt 1 picks `.25` and hits TCP SYN timeout, and retry picks `.26` for 200.

```text
Before idle:
  Reuse C1 -> backend 10.30.2.26, HTTP 200
After idle:
  Client evicts C1, resolves A records [.25, .26]
  Attempt #1 -> .25 SYN timeout
  Attempt #2 -> .26 TCP+TLS+HTTP 200
```

**Diagnosis:** old C1 already closed, ruling out stale reuse. The top candidate is **backend selection / endpoint health** on fresh connects. Log selected remote IP per attempt, DNS answer/resolver/cache source, route, and EndpointSlice/LB target health in that window; `dig` on a laptop does not prove the JVM picked the same IP.

**Post-change check:** owners fix endpoint membership/health/DNS/rollout, checking IPv4/IPv6 and attempts per logical request rather than forcing DNS TTL=0 across all clients to hide an unhealthy backend.

## 34. Case Study H — First TLS Handshake Slow, Reused Connections Very Fast

**Context:** the first HTTPS call after process start takes ~1.2s, while subsequent calls take 40ms with no timeout exceptions. Client team blames "first TCP packet loss."

```text
Fresh connection:
  DNS query            70ms
  TCP SYN -> SYN-ACK    25ms
  Full TLS handshake  650ms
  App TTFB            400ms
  Body                 55ms
Subsequent reused connection:
  No DNS/TCP/TLS handshake
  App TTFB + body      40ms
```

**Evidence:** PCAP shows zero SYN retransmissions; client event timing splits `connect` from `secureConnect`; server/proxy cert validation time, TLS session cache state, and CPU explain the work. **Never assert the 650ms is pure network RTT**: TLS server CPU, PKI/trust paths, and certificate checks can dominate.

**Remediation:** owners review TLS session resumption/connection reuse, truststore/chain optimization, certificate fetching, TLS termination, and bounded warmup; never disable validation or enable TLS 0-RTT on replay-sensitive writes. Validate first-call latency across startup and cert rotation while preserving TLS security.

## 35. Case Study I — Wi-Fi Wake-Up and Next-Hop ARP Delay First TCP SYN

**Context:** a laptop works normally; after 20 minutes of sleep, the first corporate API call stalls/times out while the second succeeds. Wired Ethernet clients running the same app see zero errors.

```text
Laptop resumes:
  Wi-Fi reassociation + DHCP/route update
  Kernel route to API: via gateway 192.168.1.1
  Neighbor state for gateway: STALE/INCOMPLETE
  ARP who-has 192.168.1.1 retransmits
  ARP reply arrives after reassociation completes
  TCP SYN finally goes out / later attempt succeeds
```

**Scoped conclusion:** if the delay occurs **before SYN leaves Wi-Fi**, the cause sits in the L2/neighbor/wake path; cloud LB idle timeouts are low priority. Check Wi-Fi association time, DHCP renewal, ARP/ND, VPN state, new source IP, and PCAP. `ip neigh STALE` **is not an error by itself**; pair neighbor state with ARP/packet evidence.

**Post-change check:** reproduce sleep/wake with authorization, measuring first TCP connect, LAN gateway ARP, and route/VPN recovery without blindly flashing AP firmware or disabling firewalls for a "quick test."

## 36. Case Study J — VPN IKE Up Yet Child SA / NAT-T Re-Initializes After Idle

**Context:** site-to-site IPsec reports Up; after 30 minutes of silence, the first SYN to a private cloud service times out, then TCP succeeds seconds later. Gateway events show Child SA rekey and NAT-T UDP mapping recovery right during the first attempt.

| Measured Signal | Interpretation |
|---|---|
| IKE status Up | Control channel active, insufficient for inner flows |
| Child SA expired/rekey event | Data-plane keys/state in transition |
| Encrypt counter didn't rise on first SYN | Packet didn't match route/selector/SA yet |
| NAT-T mapping event/change | UDP/4500 path may have hit NAT idle expiry |
| Second SYN reaches gateway B / cloud backend | Path works post-recovery |

**Conclusion:** if gateway logs/counters and captures confirm the first inner packet was not encrypted/forwarded until SA/state recovered, this is **VPN path restoration**. Do not conclude from timing alone—rule out BGP convergence, cloud firewalls, and backend cold starts.

**Post-change check:** owners confirm DPD/rekey/NAT-T keepalive policies, tunnel redundancy, effective BGP routes, and return paths. Never clear SAs, rotate PSKs, or blast aggressive keepalives without approval.

## 37. Case Study K — Scale-to-Zero Service Returns 504 on First Request

**Context:** a low-traffic internal service scales to zero. After 30 minutes quiet, the proxy queues the request while a new Pod wakes; startup takes 12s, and the 10s gateway timeout emits HTTP 504. The second call to the Ready Pod completes in 60ms.

```text
t=00  incoming GET /report
t=00  autoscaler schedules new Pod
t=04  container starts
t=08  app and DB pool initialize
t=11  ready endpoint announced
t=10  gateway already generated HTTP 504 for first request
t=12  next request -> new ready backend -> HTTP 200 (60ms)
```

**Conclusion:** gateway 504 is an **HTTP response** from waiting on the backend, not a client TCP connect timeout. Pod startup/readiness, autoscaler events, proxy upstream queues, and request IDs confirm a cold-start path.

**Tradeoffs:** weigh SLO vs. cost—minimum warm replicas, bounded prewarming, faster image/runtime/pool init, or calculated timeout tuning. Never run continuous keepalive pings by default (defeating scale-to-zero), and don't open security groups or change DNS when the endpoint simply wasn't Ready.

## 38. Case Study L — Excessive gRPC PINGs Cause Proxy/Server Channel Closure

**Context:** a gRPC Java client holds a long-lived HTTP/2 connection to a service mesh. The team sets PINGs every few seconds to beat LB idle timeouts. Periodically, logs report `GOAWAY`/`ENHANCE_YOUR_CALM` or `too_many_pings`, causing the first post-idle RPC to fail `UNAVAILABLE` and reconnect.

```text
Client keepalive PING interval: very short
Server/proxy minimum accepted PING interval: longer
Connection:
  PING frames repeatedly while no RPC streams
  Server sends GOAWAY (too_many_pings, for example)
  Client RPC on draining channel fails/retries
  New HTTP/2 connection succeeds
```

**Required proof:** debug logs/proxy HTTP/2 `GOAWAY` details, client channel lifecycle, keepalive config, and effective server enforcement. `UNAVAILABLE` **does not prove keepalive abuse on its own**: it could be no healthy upstream or connection refused; verify `GOAWAY` reason and timestamps.

**Remediation:** owners align client/server/proxy keepalive policies, idle/max-age budgets, request deadlines, and channel counts. Never drop PING to 1 second or enable infinite retries to hide connection churn. Validate across long-idle unary/streaming RPCs, channel reconnect rates, and proxy CPU.

## 39. Case Study M — QUIC/HTTP3 Falls Back to HTTP/2/TCP After Idle

**Context:** a browser connects via HTTP/3 over UDP/443 to a public API. After 15 minutes quiet, the NAT UDP mapping vanishes; the next call on the old QUIC connection fails path validation/idle checks, and the browser falls back to HTTP/2/TCP and succeeds.

```text
Original:
  QUIC (UDP/443), Connection ID Q1, NAT mapping N1

After long idle:
  NAT mapping N1 expired
  Client may attempt QUIC migration/new connection/path validation
  Some attempts timeout or fail depending implementation
  Browser fallback opens TCP/443 and negotiates HTTP/2

Observed:
  First navigation delay; final HTTP 200
```

**Never look for TCP RSTs in QUIC**; UDP has no RST/FIN. Collect UDP/443 captures, QUIC diagnostic logs/qlogs where permitted, proxy HTTP version telemetry, and NAT state. Running only `curl --http1.1` can pass without ever exercising the failing HTTP/3 path.

**Post-change check:** align UDP idle policy, QUIC idle timeout/path migration, HTTPS fallback, and authorization; avoid forcing users off QUIC or sending excessive keepalives beyond design.

## 40. Case Study N — First SYN to a Newly Registered Target Drops

**Context:** after a rollout selects a new backend Pod, the first request hits an IP:port before the listener binds or network policies/eBPF rules converge, failing the initial SYN. Retrying 1–2 seconds later succeeds—even with **zero prior idle time**.

| Evidence | Signal |
|---|---|
| First request opens new TCP C1 | No stale socket reuse |
| DNS/Service endpoint/Pod target | Backend just became Ready or target registered |
| Client PCAP | SYN gets no ACK or gets RST depending on timing |
| Pod readiness/listening | App hadn't bound port or endpoint wasn't ready |
| Second request opens C2 | Succeeds post-rollout/health transition |
| Multiple sources fail identically | Independent of home NAT or pool idle |

**Conclusion:** prioritize **readiness/target admission/convergence**, never calling it an LB stale-idle issue when no old socket existed. If client SYNs reach the server and get RST while the listener isn't up, check process/socket startup; if SYNs never reach the backend, check service routing/policy convergence at the boundary.

**Post-change check:** apps must not enter healthy target pools before truly ready; audit startup/readiness probes, rollout draining, and first-request success rate. Never "fix" unready rollouts by adding 10 retries.

## 41. Case Study O — Post-Idle POST Commits Before Response Drops, Retry Duplicates Write

**Context:** a payment client reuses TCP C1 after 12 minutes. `POST /payments` reaches the backend and commits; the proxy/connection resets **while returning the response**. Seeing a timeout, the client auto-retries POST on fresh C2 and creates duplicate payments.

```text
Attempt #1 (C1):
  Client -> Proxy -> Backend: POST /payments with businessId X
  Backend commits payment X (server log + DB transaction ID)
  Response lost/reset at proxy/client after commit

Client:
  sees timeout; assumes "request did not reach backend"

Attempt #2 (C2):
  New TCP connection, same business action
  Without stable idempotency key -> duplicates possible
```

**How this differs from standard stale sockets:** the server **received and executed the first request**, so retrying just because "an old socket reset" is dangerous. Verify **request/trace ID, attempt number, server arrival, DB commit status**, and idempotency keys; an HTTP timeout never confirms a server rollback.

**Action:** enforce stable idempotency keys across retries, unique constraints/reconciliation APIs, bounded retries scoped by business safety, cancellation of abandoned work where appropriate, and audit trails. Never try to eliminate duplicates solely by tuning TCP idle timeouts while ignoring business-layer safeguards.

**Post-change check:** run fault injection in an approved lab intentionally dropping responses **after** server commit to verify exactly-once business outcome alongside availability and security controls.

## 42. Thirty Common Misconceptions

1. **"Errors after 10 minutes mean the LB has a 10-minute idle timeout."** Many components hold timers; check actual connection state and logs.
2. **"A successful retry proves DNS is fixed."** Could be new TCP/NAT state, backend selection, or hidden client retries.
3. **"No HTTP requests means the TCP connection is idle on the wire."** TCP keepalive/PING/heartbeats may still emit packets.
4. **"Enabling HTTP keep-alive sends periodic keepalive packets."** Persistent HTTP connections can sit completely silent.
5. **"Enabling TCP `SO_KEEPALIVE` probes every 30 seconds."** Intervals depend on OS/socket options and can default to hours.
6. **"TCP keepalive keeps every LB session alive."** Some LBs enforce application idle/max-age timers that ignore ACK probes.
7. **"Client socket `ESTABLISHED` guarantees the NAT mapping still exists."** Local TCP state and middlebox state are independent.
8. **"An RST with the server's source IP was definitely sent by the app server."** NAT/LB/firewalls can inject or relay RSTs.
9. **"A post-idle FIN always causes an app error."** It can be a clean idle close; healthy pools handle it properly.
10. **"Silent drops produce clear RSTs."** Silent drops cause retransmissions and timeouts.
11. **"Once conntrack expires, new SYNs cannot succeed either."** New SYNs normally establish fresh flow entries.
12. **"High conntrack count means all errors are idle expirations."** Capacity exhaustion differs from time-based expiry.
13. **"Frontend proxy TCP OK means backend TCP is OK."** L7 proxies manage separate upstream connection pools.
14. **"HTTP 502 always comes from the backend."** Gateways/proxies generate 502 on upstream resets.
15. **"HTTP 504 and client `SocketTimeoutException` are the same."** 504 is an HTTP status; client exceptions may have zero HTTP response.
16. **"No SYN in client capture means the app never tried the network."** Socket reuse or wrong capture interface could explain it.
17. **"A slow first request must be TCP retransmission."** DNS, TLS, ARP, DB pool, JIT, or backend startup can cause it.
18. **"When DNS TTL expires, all requests immediately re-resolve."** Reused sockets and separate caches can skip lookups.
19. **"`dig` on a bastion proves the JVM resolved the new IP."** Resolvers, caches, and network contexts differ.
20. **"ARP always asks for the remote server's MAC."** For off-subnet destinations, ARP resolves the **next-hop gateway**.
21. **"`STALE` neighbor state proves packet loss."** Systems normally function with `STALE` neighbor entries.
22. **"IKE Up means private TCP over VPN works."** Child SAs, selectors, NAT-T, routes, and return paths are separate.
23. **"BGP Established proves cloud routes are installed in the FIB."** Prefixes can be filtered or inactive.
24. **"TLS session resumption bypasses certificate trust."** Resumption follows strict conditions and does not skip auth setup.
25. **"TLS 0-RTT is always safe for POSTs."** Early data has replay risks requiring business-level guards.
26. **"Pool `maxLifetime` is the HTTP request deadline."** It governs connection age, not per-request budget.
27. **"DB `CommunicationsException` proves the query never committed."** The response can drop after commit.
28. **"gRPC `UNAVAILABLE` after idle means turn on retries for all methods."** Requires idempotency, deadlines, and attempt ownership.
29. **"A 1-second heartbeat is free."** It consumes capacity, cost, quotas, security headroom, and breaks scale-to-zero.
30. **"Raising every timeout/keepalive and restarting everything finds root cause."** Changing everything destroys baselines, hides bugs, and risks wider outages.

**Academic principle:** a timer hypothesis gains directional value only when the **empirical threshold, connection ID, and component log owning that timer** align. Never treat timestamp coincidence as causality without packet/state evidence.

## 43. Twenty-Five Practice Exercises with Answers

**Exercise 1.** Does HTTP/1.1 keep-alive automatically send a request/PING every minute to keep sockets open?

*Answer:* No. It enables TCP connection reuse; periodic probes belong to TCP keepalive, HTTP/2 PING/gRPC keepalive, or app heartbeats, each with distinct timers.

**Exercise 2.** Local client TCP shows `ESTABLISHED` after 12 minutes while the firewall conntrack entry expired. Contradiction?

*Answer:* No. Client TCP state and middlebox session state are independent; mid-flow packets on the old tuple can drop while a new SYN creates fresh state.

**Exercise 3.** A post-idle request gets RST, and the immediate next call succeeds. Enough to claim the LB sent the RST?

*Answer:* Not yet. RST can come from the peer, firewall/NAT/proxy, or a close race. You need two-point captures, logs/counters, and connection IDs.

**Exercise 4.** When a server sends a clean FIN after idle, what should the client pool do?

*Answer:* Stop reusing the closed socket and open a fresh one per library semantics; FIN itself is normal, though racing a new write can trigger EOF.

**Exercise 5.** A proxy keeps frontend TCP C1 for 30 minutes while backend socket C2 closes at 5 minutes. First call after 8 minutes gets 502. Which side should you inspect?

*Answer:* Prioritize upstream pool C2, backend idle close, and proxy reset reason; frontend C1 may be completely healthy.

**Exercise 6.** A firewall silently drops idle TCP data after 10 minutes. What does the client capture see instead of RST?

*Answer:* TCP data retransmissions and a request/read timeout, with no ACK/FIN/RST back. Locating the drop requires multi-point captures/counters.

**Exercise 7.** NAT mapping C1 expires and C2 succeeds on a new source port. Does that prove NAT caused the issue?

*Answer:* Not yet. You need NAT mapping logs/counters and 5-tuple paths; opening a new source port on retry happens in many unrelated failures.

**Exercise 8.** Steady traffic runs fast, yet after 10 minutes idle the first call takes 1.5s with zero errors and zero packet loss. What could cause this?

*Answer:* Fresh DNS lookup, new TCP/TLS handshake, pool connection creation, or backend warmup; measure per-stage timings instead of assuming network drops.

**Exercise 9.** An HTTP client reuses an open socket right as DNS TTL expires. Will the next request definitely query DNS first?

*Answer:* No. An already-connected socket to the old remote IP can be reused without DNS lookup depending on client/resolver/pool.

**Exercise 10.** First IPv4 call succeeds; first IPv6 call after idle fails. Can an IPv4 TCP capture prove IPv6 is healthy?

*Answer:* No. Check AAAA, v6 routing/ND, firewalls, client address selection, and per-attempt remote IPs.

**Exercise 11.** What does `ARP who-has 10.20.1.1` before a SYN to `10.30.2.25` mean?

*Answer:* The host is resolving the MAC of the **next-hop gateway** `10.20.1.1`, not the off-subnet server directly.

**Exercise 12.** After Wi-Fi wake, gateway ARP takes 2s before the SYN even leaves. Should you tune the cloud LB idle timeout?

*Answer:* No basis for that; the delay happens before SYN enters the LAN, pointing to L2 Wi-Fi/reassociation/DHCP/neighbor paths.

**Exercise 13.** VPN IKE SA is `Established`, yet the Child SA counter does not increment when sending private traffic. What to inspect?

*Answer:* Routes/traffic selectors, Child SA/rekey/DPD, NAT-T mapping, IPsec gateway logs, and actual inner packet path; IKE control state isn't enough.

**Exercise 14.** QUIC/HTTP/3 runs over UDP/443 and fails after idle. Can you look for TCP RST/FIN?

*Answer:* No. QUIC is UDP-based; inspect QUIC connection ID/idle/path migration logs, UDP/NAT mappings, and protocol fallback rather than TCP RST/FIN.

**Exercise 15.** First HTTP/3 request stalls and the browser falls back to HTTP/2 successfully. What remains unknown?

*Answer:* Why QUIC/UDP failed—NAT UDP timeout, path validation, connection close, or server. HTTP/2 passing on TCP does not prove UDP/443 is healthy.

**Exercise 16.** A gRPC client sends HTTP/2 PINGs too aggressively and the server sends `GOAWAY/too_many_pings`. Should you shorten the PING interval further?

*Answer:* No. Match client keepalive to server/proxy limits and request deadlines; faster PINGs increase disconnects and load.

**Exercise 17.** A gRPC unary call hits `DEADLINE_EXCEEDED` after wake-up. Enough to declare VPN TCP connect timed out?

*Answer:* No. RPC deadlines expire in queues, `IDLE→CONNECTING` transitions, DNS/TLS, server processing, or retries; check stage timings/context/peer logs.

**Exercise 18.** Hikari `connectionTimeout` is 2s and DB idle close is 10m. Are pool acquisition timeouts and stale physical sockets the same?

*Answer:* No. Acquisition timeout is waiting to borrow; stale socket errors occur during borrow/validation/query on a dead physical socket. Check pool metrics, DB session logs, and socket events.

**Exercise 19.** An SQL query times out on a reused JDBC socket after the backend committed and the reply dropped. Can you safely auto-retry `INSERT`?

*Answer:* No. Client outcome is ambiguous; require idempotency keys, reconciliation, and business transaction IDs before retrying.

**Exercise 20.** A scaled-from-zero Pod takes 12s to become Ready while the gateway times out at 10s with HTTP 504. Is this a client connect timeout?

*Answer:* No. The gateway emitted an HTTP response; inspect autoscaler, startup/readiness, proxy queues, and backend traces.

**Exercise 21.** `curl -w` prints `time_namelookup=0.08`, `time_connect=0.15`, `time_appconnect=0.40`, `time_total=1.2`. Can you sum all four to get 1.83s?

*Answer:* No. Those curl timings are **cumulative from request start**; estimate TLS as `time_appconnect - time_connect` (on valid paths) and app time from subsequent milestones. `time_total` already encompasses all stages.

**Exercise 22.** A client PCAP shows retransmissions while firewall logs aren't enabled yet. Enough to conclude the firewall dropped them?

*Answer:* Not yet. Routing, return path, backend, or capture gaps could explain it; verify interfaces and multi-point captures/flow logs before and after the boundary.

**Exercise 23.** Post-idle first requests fail on only one Java replica while others pass. Which factors should you compare?

*Answer:* Process/JVM start time, pool connection age, DNS cache, selected backend IP, network namespace/zone, proxy routing, worker queues, GC, TLS session state, release/rollout, and effective configs.

**Exercise 24.** After turning on a 1-second heartbeat, symptoms vanish. Have you fixed root cause?

*Answer:* Not yet. Heartbeats may mask NAT/LB expiry, caches, Pods, or DB pools while inflating load/cost and breaking scale-to-zero; isolate which mechanism was affected and verify under real traffic.

**Exercise 25.** A client retries a POST after idle; attempt 1 succeeded on the server before the reply reset. Minimum requirements to be retry-safe?

*Answer:* A stable idempotency key across attempts, server-side uniqueness/enforcement, commit reconciliation, and bounded retries within deadlines. Never treat a timeout exception as proof an operation didn't run.

### 43.1. Synthesis Exercise: One Incident, Three Different Interpretations

```text
Client (Java HTTP/1.1):
  C1 idle for 12 minutes; sends GET /balance; receives RST

L7 proxy:
  Frontend connection C1 was closed by proxy idle timer earlier
  No upstream application request for attempt #1

Retry:
  New C2 TCP+TLS+GET; proxy sends to backend; HTTP 200

Server:
  No GET /balance request #1
  GET /balance request #2 succeeded
```

*Question:* What is proven, and what still needs verification?

*Answer:* Data supports **client attempting reuse of a stale frontend connection** and proxy idle closure **if connection IDs, timestamps, and close source are verified**. It rules out the server executing attempt 1 and losing the reply (assuming adequate backend log coverage). Still verify no other NAT/LB sits ahead of the proxy, effective idle timers, HTTP client eviction/validation, and repeatability. C2's success only proves the fresh path worked at that moment.

### 43.2. Synthesis Exercise: One Post-Idle Request with Two Chained Causes

```text
12:00:00  User request after quiet period
12:00:00  Old socket C1 fails quickly after proxy reset
12:00:00  Client retries GET on new socket C2
12:00:01  DNS cache miss adds 600ms
12:00:01  TCP connect good; TLS full handshake adds 400ms
12:00:02  Backend cold cache adds 900ms
12:00:03  HTTP 200, user sees ~3s
```

*Answer:* Seeing a 3s total does not mean "LB idle timeout is 3s." There is at least a **stale reuse failure** on C1 followed by **cold DNS/TLS/app** on C2. Fixing C1 keepalive alone can leave C2 cold latency elevated. Log each attempt, timer, and backend outcome rather than lumping retry time into one connect timeout.

## 44. Incident Report Template and Pre/Post Verification Matrix

Tables below contain **simulated data**, not a real environment. Reports must separate **direct observations from the exact request/connection**, **inferences**, and **verified policy configs**. Never attach raw packet captures, credentials, or PII to public tickets.

### 44.1. Example Idle-Reuse Failure Report

| Field | Simulated Data |
|---|---|
| Incident ID/owner | `INC-INTERMITTENT-004` / Application + Platform + Network |
| Time | `2026-12-08T03:10:00Z` to `03:40:00Z` |
| Symptom | First GET after 11–13 min idle hits connection reset; retry returns 200 |
| Source | Java Pod `catalog-a` / namespace `shop` |
| Destination | `api.lab.test:443`, remote IP `10.30.2.25`, IPv4 |
| HTTP client/version | Apache HC5 classic (exact version recorded) |
| Protocol | HTTP/1.1 persistent TCP+TLS via L4 LB |
| Client pool | Idle eviction at 30 minutes, effective config verified |
| LB/target | LB frontend connection idle threshold ~10 minutes (illustrative) |
| Logical request/attempt | `req-123` / attempt 1 on C1, attempt 2 on C2 |
| C1 tuple | `10.20.1.10:49152 → 10.30.2.25:443/TCP` |
| C1 age/last activity | Age 13m, last data ~12m before attempt |
| Observed attempt 1 | No new DNS/connect event, write on C1, RST/EOF |
| Observed attempt 2 | Fresh DNS/TCP/TLS C2, HTTP 200 |
| Source PCAP | C1 reset in error window, C2 handshake completes |
| LB log | Idle-close event/connection state for C1 per LB source |
| Backend log | No attempt 1 request; attempt 2 received and returned 200 |
| DNS/router | Same remote IP, route, and TLS peer; rules out backend selection shift |
| Deprioritized hypotheses | Cold DNS, TLS cert mismatch, slow server handler |
| Root cause (measured flow) | Client reused stale C1 after LB expired idle state |
| Remaining gaps | Not yet checked across all replicas, HTTP/2, IPv6, or other source zones |
| Candidate change | Client idle eviction/validation shorter than LB close, per owner |
| Risks | TCP/TLS churn, connection quotas, POST retry logic |
| Post-change check | GET after 30s/5m/12m/20m; zero stale reuse; p99 and error rate healthy |
| Security | Disallowed traffic remains blocked; TLS validation unchanged |
| Rollback | Change ID, metric thresholds, and owner to revert old config |

### 44.2. Example Conclusion When Evidence Is Sufficient

> "Between `03:10–03:40Z`, request `req-123` from Pod `catalog-a` reused TCP connection `C1` after ~12 minutes without application data. The client initiated no new DNS/TCP handshake on attempt 1 and received RST/EOF; LB connection logs for that exact C1 show idle-close around 10 minutes, and the backend never received attempt 1. Retry opened fresh TCP C2 to the same endpoint and returned HTTP 200. These facts **support the conclusion that the old connection was closed at the LB while the client pool still attempted reuse**, within the tested flow and timestamps. Recommend the owner test client idle eviction/validation prior to LB closure under a rollback-capable change, verifying user-facing p99, connection churn, TLS, and idempotency."

**Note:** if you have only client RSTs and an LB config showing idle=10m without logs/captures tying C1 directly, you cannot assert "the LB sent the RST." State confidence and missing data honestly rather than overclaiming.

### 44.3. Example Conclusion When Evidence Is Insufficient

> "API client reports resets/timeouts after ~10 minutes without requests; retries generally succeed. Unknown whether physical sockets were reused, missing connection IDs and selected remote IPs, and no correlated LB/NAT/DB session logs or packet captures exist. **Open hypotheses** include stale pooled TCP, middlebox idle-state expiry, DNS/new-connection fallback, and backend cold start. Next steps: collect attempts per logical call, pool reuse events, DNS/connect/TLS/TTFB timings, and correlated source/LB/backend logs in an approved idle test. Not recommending production idle-timer edits or high-rate keepalives yet."

This matches **evidence-proportional reporting**, not investigative failure. When reproduction lacks telemetry, asking for instrumentation beats guessing config changes.

### 44.4. Internal Ticket Copy Template

```text
INCIDENT_ID:           <id>
EVENT_TIME_UTC:        <window and clock sync>
BUSINESS_SYMPTOM:      <error/latency, user impact, SLO>
SOURCE:                <host/Pod/app/library/version/zone>
DESTINATION:           <FQDN, actual remote IP:port, IPv4/IPv6>
NETWORK_PATH:          <client -> NAT -> firewall -> LB/proxy -> backend>
REQUEST_ID:            <trace ID and application ID>
ATTEMPTS:              <number, retry owners, backoff and delays>
CONNECTION_IDS:        <C1, C2; observed tuples; source ports>
IDLE_MEASURE:          <last byte/request/PING and idle duration>
TIMERS_EFFECTIVE:      <client pool, server, LB, firewall/NAT, VPN>
TIMELINE:              <DNS, TCP, TLS, HTTP, error, reconnect, response>
CLIENT_EVIDENCE:       <event logs, pool metrics, exception cause chain>
PACKET_EVIDENCE:       <where FIN/RST/SYN/data was seen>
MIDDLEBOX_EVIDENCE:    <logs, session expiry, NAT mapping, target>
SERVER_EVIDENCE:       <arrival time, response, business commit outcome>
HYPOTHESES:            <supported, falsified, unknown>
CLAIM_CONFIDENCE:      <observed vs inferred and limits>
CHANGE_PLAN:           <owner, authorization, blast radius, rollback>
SECURITY_CONSTRAINTS:  <TLS/mTLS, AuthZ, prohibited sources>
REGRESSION:            <after idle, fresh, steady, cold start, load>
```

### 44.5. Post-Change Matrix Requiring Positive and Negative Controls

| Check | Post-Change Requirement |
|---|---|
| Old C1 after exceeding idle | Zero unexpected user-visible errors; no stale socket reuse |
| New TCP C2 after idle | Clean TCP+TLS, latency within budget |
| Continuous traffic | No abnormal drops from aggressive keepalive/eviction |
| LB/proxy upstream and frontend | No avoidable upstream resets/EOFs |
| NAT/firewall sessions | No rise in state exhaustion, port usage, or dropped flows |
| DNS cache refresh | Selects valid backends without unplanned resolver spikes |
| IPv4/IPv6 and HTTP/1.1/H2/H3 | No regression on working transports/families |
| VPN idle/rekey | Control/data planes healthy; permitted prefixes reachable |
| DB JDBC idle sessions | No stale borrows; healthy pool latency/capacity |
| Backend cold startup | Readiness meets SLO without repeated resets |
| gRPC channel idle | No PING abuse / `GOAWAY` storms; RPC deadlines met |
| POST/transaction with lost reply | **Zero** duplicate business operations |
| Unauthorized client | **Still denied** per firewall/NSG/NetworkPolicy/AuthZ |
| Logging/monitoring | Attempts, conn age, p99, RST, proxy flags retain full metadata |
| Rollback/scope | Impact measured with owner/rollback; no unapproved multi-layer edits |

**Close the incident only after verifying both application integrity and security:** a GET 200 can mask RST retries; a POST 200 can hide duplicate writes; a heartbeat that hides symptoms while overloading the DB/network is poor remediation.

## 45. End-of-Lesson Checklist and Summary

- [ ] Locked source, destination FQDN/real IP:port, IPv4/IPv6, protocol, zone/environment, and event UTC.
- [ ] Separated **first request after idle on an old socket** from **first new TCP/TLS connection**, never merging them.
- [ ] Measured idle duration from **last application data / last byte / last packet** per component.
- [ ] Captured connection ID/5-tuple for C1/C2, remote backend/Pod, and attempt/retry counts.
- [ ] Checked **effective** configured timers/logs across client pool, LB frontend, proxy upstream, server, and NAT/firewall.
- [ ] Did not treat one cloud/vendor's default timeout as universal across all environments.
- [ ] Distinguished **HTTP keep-alive**, TCP keepalive, HTTP/2 PING, gRPC keepalive, and app heartbeats.
- [ ] Verified actual TCP keepalive probe timing and whether it fires before the idle threshold.
- [ ] Did not assume keepalive ACKs/PINGs reset every app/LB idle timer without proof.
- [ ] Checked FIN/RST/silent drops via PCAP and proxy/LB logs; never attributed RST origin solely from IP headers.
- [ ] For first-attempt SYN timeouts, checked ARP/ND, routes, ACLs/SGs, target readiness, and return paths.
- [ ] When no new SYN appeared, checked connection reuse, pool queues, HTTP/2/gRPC channels, and capture interfaces.
- [ ] Distinguished conntrack state expiration from conntrack table exhaustion/capacity.
- [ ] With NAT, joined original and translated 5-tuples and checked idle mappings/port allocations.
- [ ] With L7 proxies, mapped **two separate TCP connections** (frontend and backend) and checked upstream pools.
- [ ] With DNS, checked caches/TTLs/resolvers, A/AAAA, and the remote IP the client actually dialed.
- [ ] With slow first TLS handshakes, checked full vs. resumed, SNI/SAN/trust/ALPN without skipping verification.
- [ ] With Wi-Fi sleep, checked association/DHCP/ARP/ND and VPN restoration before editing cloud configs.
- [ ] With VPN/IPsec, checked IKE/Child SAs, DPD/rekey, NAT-T, encrypt/decrypt counters, and cloud return routes.
- [ ] With UDP/QUIC, used UDP/443 logs/captures and observed fallbacks instead of hunting TCP FIN/RST.
- [ ] With Java HTTP clients, checked version-specific pool idle eviction/validation, connect/read/request timeouts, and hidden retries.
- [ ] With JDBC/Hikari, separated stale sockets, lazy physical connection creation, and pool acquisition timeouts.
- [ ] With gRPC, checked `IDLE`/`CONNECTING`/`READY`, keepalive PING policy, `GOAWAY`, and per-RPC deadlines.
- [ ] With Kubernetes, checked Pod startup/readiness/termination, EndpointSlices, sidecar/LB health, and scale-to-zero.
- [ ] Split **DNS/connect/TLS/TTFB/response-body** with event spans/timings instead of relying only on total latency.
- [ ] Kept source/test method consistent, changed one variable at a time across controlled idle intervals, without stressing unauthorized targets.
- [ ] Gathered logs from **client, intermediate boundaries, and backend**; recorded missing vantage points as limitations.
- [ ] Avoided flushing conntrack, clearing VPN SAs, raising all idle timeouts, disabling firewalls, or restarting everything to wipe evidence.
- [ ] Avoided aggressive heartbeats/PINGs without checking server enforcement, load/cost/quotas, and security.
- [ ] Restricted retries to safe/idempotent operations, bounded with jitter and global deadlines.
- [ ] For writes, verified **server commit outcomes** and idempotency before replaying after timeouts.
- [ ] Post-change, verified **post-idle**, **fresh connections**, **steady traffic**, **cold startup**, **real load**, and unauthorized sources.
- [ ] Measured p50/p95/p99, first-attempt failures, retries per logical request, connection churn, backend/DB load, and user impact.
- [ ] Report states events, hypotheses, evidence, confidence, change owner, rollback, and completion criteria.

### Key Takeaways

**A failing request after idle does not by itself tell you where the network failed.** First establish **whether the socket already existed or was a new connection**, **which event starts the idle clock**, and remember every hop maintains **its own state and timers**. Client sockets sitting `ESTABLISHED` after NAT/firewall/LB forgot the flow is common; yet a slow first call after restart/scale-out often stems from completely different causes like DNS, ARP, TLS, lazy connection pools, or backend warmup. A fast retry succeeding is a **clue for designing tests**, never a root-cause conclusion.

The reliable workflow is: **lock source/dest/UTC → separate logical requests from physical attempts → distinguish C1 reuse from C2 fresh → break down DNS/TCP/TLS/HTTP stages → correlate captures and state logs across client, NAT/firewall/LB, and backend → prove which timer/policy fired → remediate with owner/rollback → verify latency, load, security, and zero duplicate writes**. Never tweak timeouts or toggle retries/keepalives by guesswork before knowing **where the first packet stopped and which state actually expired**.
