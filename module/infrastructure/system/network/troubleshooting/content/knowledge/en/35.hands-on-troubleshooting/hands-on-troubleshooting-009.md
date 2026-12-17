# Finding the Root Cause of Intermittent Failures From Idle Timeouts or SNAT Port Exhaustion

## 1. Practical Context: Healthy Initially, Occasional Timeouts, Retries Succeed

An application running in Kubernetes calls HTTPS to `api.example.com:443` through a NAT gateway. Most requests return HTTP 200. After 10–20 minutes of low traffic, the first request sometimes encounters `Connection reset` or a read timeout, and a retry may succeed. During peak hours, a group of Pods encounters connect timeouts while opening many new connections to the same external API. An on-call operator sees both symptoms as "intermittent" and wants to raise timeouts across the whole application.

Two mechanisms are frequently confused:

1. **Idle timeout / stale connection:** an intermediary device or client pool already closed, forgot, or stopped honoring connection state after an idle period; the application tries to reuse the old socket or send traffic over an expired NAT mapping.
2. **SNAT port exhaustion / translation allocation exhaustion:** high concurrency, excessive new-connection churn, destination concentration, or NAT pool quotas exhaust the device's ability to allocate source IP:port mappings; errors cluster on **new connections** and usually correlate with load.

Both mechanisms can **coexist** and produce connects, resets, or timeouts in the application. Never conclude from one exception or a couple of `curl` calls. Measure **idle durations, connection reuse, TCP handshakes, NAT mappings, stateful devices, connection counts, counters, logs, and load**, then design checks to falsify each hypothesis.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module. Learners progress from symptom and blast radius through DNS, IP/routing, TCP, TLS, HTTP, logging, and packet captures to isolate root causes instead of tuning configuration by guesswork.

### 1.1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Describe the lifecycles of TCP sockets, connection pools, NAT translations, firewall state, and idle timers across each hop.
2. Distinguish `idle timeout` from `connection timeout`, `read timeout`, `request deadline`, `TCP keepalive`, and `HTTP keep-alive`.
3. Explain how SNAT/PAT rewrites source IP:port, tuple uniqueness limits, port allocation policies, connection churn, state hold times, and NAT pool quotas.
4. Map the full path, **pre-NAT and post-NAT 5-tuples**, DNS A/AAAA, proxies/LBs, and per-flow timing.
5. Design two safe experiments: an **idle-gap sweep comparing reused vs fresh sockets** and **passive observation of NAT pressure against new-connection rates**.
6. Read logs, metrics, traces, and PCAPs to prove whether a request failed **before connecting**, **on post-idle reuse**, **during TLS**, or **at the backend/HTTP layer**.
7. Compute basic quantitative capacity limits using accurate denominators, respect independence caveats, and avoid estimating SNAT capacity from a single naive constant.
8. Formulate competing hypotheses, comparison matrices, incident reports, remediation validation, rollbacks, and temporary-tool cleanup.

### 1.2. Scope, Safety, and Illustrative Data

All IPs (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`), hostname `api.example.com`, and Pod names are illustrative placeholders. Never run example commands against public Internet or production targets without substituting authorized endpoints. Separate **read-only** inspections from active changes; any active test sending requests must bound rate, duration, connection count, safe target endpoints, and ownership.

> **Guiding principle:** A failure after idle does not automatically prove a NAT timeout; a failure during peak load does not automatically prove SNAT port exhaustion. You must prove **which phase failed, whether the socket was new or reused, which device owns the state, and whether allocation-failure evidence exists**.

## 2. Understanding the Path: Logical Connections, TCP Sockets, and NAT Translations Differ

### 2.1. Request Flow Through Egress NAT

~~~text
Java / Python / Go client
  app worker / connection pool
             |
      Pod IP 10.20.4.15:52100
             |
        CNI / node path / routing
             |
      NAT gateway / firewall
      inside:  10.20.4.15:52100 -> 198.51.100.20:443 TCP
      outside: 203.0.113.6:41000 -> 198.51.100.20:443 TCP
             |
      Internet / VPN / transit / proxy?
             |
       External LB / TLS endpoint
             |
      Backend server 198.51.100.20:443
             |
      Response -> 203.0.113.6:41000
             |
      NAT reverse lookup -> 10.20.4.15:52100
~~~

This diagram is simplified: production paths may include node-level SNAT, sidecars, HTTP CONNECT proxies, egress gateways, public LBs, DNAT, TLS termination, or stacked NAT tiers. With a full proxy, client→proxy and proxy→server are **two distinct TCP connections**. With HTTP/2 or gRPC, many requests/streams share one TCP socket; TCP/UDP tuples rarely map 1:1 to requests.

### 2.2. Identities You Must Record

| Identity | Example | Purpose in Correlation |
| --- | --- | --- |
| Request ID / trace ID | `req-00042` | Links one logical request and its retries |
| Client connection ID | `conn-c-311` | Distinguishes reused vs fresh client sockets |
| Original 5-tuple | `10.20.4.15:52100 → 198.51.100.20:443/TCP` | Pre-NAT packet identity and local port |
| Translated 5-tuple | `203.0.113.6:41000 → 198.51.100.20:443/TCP` | Actual SNAT mapping at NAT gateway |
| NAT device / pool / member | `nat-egress-b` | Unit of state, quota, or port block |
| Protocol / IP family | TCP/IPv4; TLS 1.3; HTTP/2 | Matches transport and multiplexing rules |
| Timing / phase | idle 600 s; connect 20 ms; read timeout 5 s | Separates stale sockets from connect timeouts |
| Upstream / backend | LB route / selected backend | Rules out backend or L7 timeouts |

Never guess translated source ports from local source ports. `203.0.113.6:41000` can only be confirmed via authoritative NAT flow logs, state tables, outside captures, or trusted peer logs. Likewise, one public egress IP does not always map to a single physical NAT box.

### 2.3. A Request Can Emit Zero New Connections

~~~text
09:00 TCP/TLS connection established
09:00 HTTP GET /health => 200
09:00..09:20 no app data; pool still holds socket
09:20 GET /orders reuses same TCP connection (NO new SYN)
09:20 connection reset / read timeout
09:20 retry opens new TCP/TLS connection, status 200
~~~

If your `tcpdump` filter captures only `SYN` and shows **no new SYN** when the first post-idle request fails, that may be **completely normal reuse**—not evidence the network dropped a SYN. Conversely, a `ConnectException: timed out` opening a **brand-new socket** demands checking SYNs, routing, NAT allocation, and return traffic.

### 2.4. One User Request Can Spawn Multiple Connections

~~~text
logical request R42
  attempt 1 -> pooled TCP connection C1 -> RST
  attempt 2 -> fresh TCP connection C2 -> TLS success -> HTTP 200
final user status: 200
~~~

Monitoring only final HTTP 200 hides earlier failed attempts. Upstream LBs/proxies can also retry internally, complicating request→client connection→proxy connection mapping. Separating idle timeouts from SNAT exhaustion requires logging **attempt index and connection creation vs reuse**.

## 3. Idle Timeouts: Devices and Libraries Maintain Independent Timers

### 3.1. Timers Commonly Collapsed Into "Timeout"

| Timeout / State | Measured From When? | Expiration Behavior | Where to Inspect |
| --- | --- | --- | --- |
| Client pool idle eviction | Socket unused by client (per library) | Evicts/closes socket in pool | Java/OkHttp/Apache/Netty/gRPC |
| HTTP server / LB keep-alive idle | No valid HTTP traffic on connection (per stack) | FIN, RST, drain, or close | Reverse proxy, server |
| Stateful firewall / NAT idle | No traffic matching state for configured window | Purges state/mapping; next packet dropped/rejected | NAT / firewall / conntrack |
| TCP keepalive idle | No TCP traffic per OS/stack | Kernel sends keepalive probes if enabled | Client/server OS |
| Application heartbeat idle | No app ping/pong/heartbeat | App marks peer dead and reconnects | gRPC / WebSocket / custom client |
| TCP connect timeout | Waiting for TCP handshake | Connect failure/exception | Route, SYN/SYN-ACK, NAT alloc |
| Read / response timeout | Waiting for peer bytes or response | Request fails despite established TCP | Client, proxy, backend |
| Total request deadline | Elapsed time across entire logical call | Deadline exceeded (includes queue/retries) | HTTP / gRPC / app |
| DNS cache TTL | Age of resolved answer | Re-queries or keeps cached IP | JVM / library / resolver |

Each implementation defines different timer reset rules (whether pure ACKs or data packets reset idle state); never apply a blanket rule like "any ACK resets every firewall timer." **Never assume defaults for any cloud NAT, LB, OS, or JDK** without checking the exact provider, version, and configuration.

### 3.2. HTTP Keep-Alive vs TCP Keepalive

**HTTP persistent connections / keep-alive** allow clients to reuse one TCP socket across sequential HTTP requests. **TCP keepalive** is a TCP-stack option transmitting periodic probes while idle to detect dead peers; defaults, intervals, and probe counts depend on OS and socket options. **HTTP/2 PING** and **gRPC keepalive** are L7/framing controls governed by server/gateway abuse policies (sending them too frequently triggers `GOAWAY` or throttling).

Never assume TCP keepalive is enabled on every client or that "enabling keepalive" guarantees NAT mapping survival: middleboxes treat probes inconsistently, TLS proxies split legs, and servers enforce separate `maxConnectionAge` or keepalive rules.

### 3.3. Typical Idle-Mismatch Timeline

~~~text
t=0 s      Client opens TCP/TLS via NAT, GET returns 200
t=10 s     Client pool keeps connection C-1 idle
t=300 s    NAT or firewall expires mapping for idle C-1
t=600 s    Application obtains C-1 from its pool
t=600.001  Client writes bytes on old socket; NO new SYN
t=600.010  Device has no matching state; may drop / reject
t=605 s    Application read deadline expires
t=605.1    Retry creates NEW C-2, NAT mapping succeeds, 200
~~~

This represents **one** possible scenario—do not assume every NAT silently drops stale packets. NATs/firewalls may return RST or ICMP, or backends/LBs may have already sent FIN/RST earlier while the client had not drained its socket. Dual-side captures and device state logs are needed to prove which happened.

### 3.4. Peer Actively Closing Socket vs NAT Silently Dropping State

- **If peer/LB sends FIN:** normal TCP half-close; healthy client pools detect and evict it, though races, queues, or library behavior can expose `EOF` / connection closed to the next request.
- **If RST arrives:** client sees reset; confirm via capture whether backend, LB, or middlebox emitted the RST.
- **If NAT silently purges state:** client retransmits data on the old connection until read timeout while the peer sees nothing. Even seeing RST on a stale socket **does not prove NAT** alone—check LB idle closes and pool races too.

### 3.5. How to Measure "First Request After Idle"

Record together:

1. Timestamp of the last successful application request on connection C1.
2. Timestamp of the last *network packet* observed at the NAT (if available—often differs from app idle).
3. Connection C1 age, pooled idle duration, and client keepalive settings.
4. LB/server idle timeout and NAT/firewall state timeout in scope.
5. First request after gap `g`: reused or fresh? New SYN? FIN/RST? Which phase timed out?
6. Retry attempt: used C1 or C2? New vs old translated tuple? Response status?
7. Clock offsets, capture quality, and any concurrent changes.

Without confirming connection identity and actual reuse, "failing after 10 minutes" is merely a **time correlation**, not proof of which timer fired.

## 4. SNAT / PAT: How Translation Tables Run Out of Resources for New Flows

### 4.1. SNAT Rewrites Source IP and Often Source Port

~~~text
Inside original flow:
  src=10.20.4.15:52100   dst=198.51.100.20:443   TCP

After SNAT/PAT:
  src=203.0.113.6:41000 dst=198.51.100.20:443   TCP

Return:
  src=198.51.100.20:443 dst=203.0.113.6:41000
                     |
             matching NAT state
                     v
  src=198.51.100.20:443 dst=10.20.4.15:52100
~~~

SNAT/PAT tracks state so return packets map back to the original socket; ownership may sit in the Linux kernel, firewall appliance, egress gateway, cloud NAT, or multiple stacked layers. A NAT gateway may span multiple public IPs, member nodes, port-block allocations, per-destination quotas, and tenant policies—never infer architecture from a single public IP.

### 4.2. Why "One IPv4 Address Has 65,536 Ports" Misleads Engineers

Although TCP/UDP port numbers span 16 bits, one public IP does **not** universally provide 65,536 usable concurrent connections. Factors include:

- Port 0 and OS/appliance reserved or restricted port ranges.
- Pool partitioning, per-destination quotas, fixed port-block pre-allocation, or reserved service ports.
- Whether the NAT implementation **reuses** the same translated source port across **distinct destination 3-tuples** (protocol + dst IP + dst port) when external flow tuples remain unique.
- TCP state hold times (`TIME_WAIT` or post-close NAT mapping retention) and UDP idle lifetimes.
- State-table memory caps, per-tenant quotas, PPS/flow rate limits, conntrack hash collisions, hardware ceilings, and HA state sync.
- IPv4 vs IPv6, NAT44/NAT64, TCP vs UDP, intermediate proxies, and vendor policy differences.

Always read **pool-level allocation failures and used-port counters** on the actual NAT device and software version. High `nf_conntrack_count` on an application host never substitutes for gateway NAT port telemetry.

### 4.3. "Out of Ports" vs "Out of State" Differ

| Failure Mode | Primary Bottleneck | Evidence to Look For |
| --- | --- | --- |
| SNAT port allocation exhaustion | No eligible public `IP:port` left per pool/destination policy | Allocation failures, port-block utilization, per-dst/egress-IP errors |
| Conntrack table exhaustion | Cannot insert new flow state entries | State insert failures, `nf_conntrack_count/max`, drops |
| Client OS ephemeral port exhaustion | Client host cannot bind local ephemeral port | `EADDRNOTAVAIL` / `Cannot assign requested address`, local port range, socket counts |
| File descriptor / socket exhaustion | Process cannot allocate socket FD | `EMFILE` / `Too many open files`, `ulimit`, pool metrics |
| Upstream connection quota | Peer LB/backend/API rejects new connections | HTTP 429/503, TCP RST, provider quota metrics |
| Backend saturation | Server worker queue or DB pool full | Long server spans, HTTP 5xx/504, backend metrics |

Never label every high-load `ConnectTimeout` as "SNAT exhausted." You need NAT state/port utilization alongside matching allocation failures during the incident window.

### 4.4. Why SNAT Exhaustion Tracks Connection Churn

Suppose every request opens a fresh TCP/TLS connection, allocating a NAT mapping that remains occupied even briefly after socket closure. Given new flow arrival rate `λ` (flows/s) and average mapping hold duration `W` (seconds), steady-state Little's Law intuition yields:

\[
L \approx \lambda W.
\]

With `λ = 800` new mappings/s and `W = 90` s average hold time, expected occupancy reaches roughly `72,000` active/held mappings in an idealized steady model. This is **not** an exact required port count (destination reuse, multiple egress IPs, device pools, and non-stationary bursts change math), yet it shows why **cutting new connection churn and hold times** often relieves pressure more than cutting HTTP RPS.

### 4.5. Why One Hot Remote Destination Fails Earlier Than Many Destinations

Many NAT implementations cap allocations per destination tuple or allocate fixed port blocks per VM/node. If most Pods hit one hot target `198.51.100.20:443`, collisions or per-destination limits can saturate while total public IP capacity to other targets appears fine. Conversely, external providers apply per-source-IP or per-VIP limits too. Verify **exact NAT/provider semantics** rather than assuming splitting across destination IPs always multiplies ports.

### 4.6. Connection Churn vs Concurrency Are Distinct

100,000 HTTP requests/s over 1,000 persistent connections generate **almost zero new NAT mappings/s**, whereas 10,000 requests/s opening and closing sockets per request (`Connection: close`) Hammer NAT allocation tables. L4 connections, L7 requests, TLS handshakes, and NAT mappings operate on different denominators. Measure:

~~~text
requests_per_second
new_tcp_connections_per_second
established_tcp_connections
connections_closed_per_second
mapped_source_ports_used / port_alloc_failures
NAT state_count and state_age_distribution
per-destination / per-egress-IP / per-zone usage
client retries and connection reuse ratio
~~~

When an L7 proxy multiplexes requests upstream, reducing app client sockets may leave downstream NAT hops unaffected—know the true **connection boundary**.

## 5. Fast Differentiation Matrix: Idle Timeout vs SNAT Exhaustion

| Signal | Points Toward Idle / Stale Connection | Points Toward SNAT Exhaustion | Caveats |
| --- | --- | --- | --- |
| Timing | First request **after prolonged inactivity** | During **spikes in new connections / concurrency** | Both can happen together |
| Connection | Reused socket, zero new client SYN | Fresh socket, fresh SYN/connect attempts | Client/proxy may reuse on a different hop |
| Retry | Fresh connection succeeds immediately | Immediate retries keep failing while pool is full | Retries hide initial errors |
| NAT state | Idle mapping expired / missing state | Allocation failed / port block / capacity limit | Verify exact device and namespace |
| Packet capture | Client writes data on old SEQ; FIN/RST or blackhole | SYN untranslated or dropped at NAT ingress | Behavior varies by NAT policy/implementation |
| Load correlation | Correlates with idle gap or idle timer | Correlates with new-flow rate and port occupancy | Server idle limits can also shift under load |
| Error symptom | Read timeout, EOF, `Connection reset` | `ConnectTimeout` / refused / resource error | Errors never map 1:1 to causes |
| Client pool | Pool max-idle outlives NAT/LB timeout | Too little reuse or massive churn | Pool exhaustion is a separate hypothesis |
| Provider telemetry | Idle session expiration counters (if exported) | SNAT allocation failures / pool drops | Aggregate counters need flow alignment |
| Key falsifier | Fresh sockets on the exact same path fail equally | Allocation failures = 0 under matching load and zero NAT pressure | Telemetry may lack scope or granularity |

### 5.1. Third Suspect Always Worth Checking: Backend/LB or Proxy Connections

An LB enforcing a 300 s upstream idle timeout causes proxy upstream reuse errors even when client→proxy TCP is healthy. An unstable backend returns 504 under peak load without SNAT running short. A JVM client pool stalling 2 seconds to borrow a connection throws a "timeout" **before any TCP SYN ever fires**. Always separate DNS, pool acquire, TCP connect, TLS, and HTTP/gRPC rather than grouping everything under `timeout`.

### 5.2. Fourth Suspect: Multiple Destination IPs or Address Families

With A and AAAA DNS records, IPv6 traffic bypasses SNAT44 completely; with multiple A records, failures on a single VIP/backend can mimic partial NAT exhaustion. Record **actual destination IP and IP family**, app DNS cache state, and proxy configuration instead of inferring from post-incident `dig`/`curl` checks.

## 6. Incident Prep: Define Blast Radius and Lock Test Conditions

### 6.1. Turning "Occasional Timeouts" Into Measurable Questions

Build a symptom table broken down by **process/client**, **request**, **connection**, **NAT/egress IP**, and **UTC window**:

~~~text
Incident: INC-NAT-IDLE-09 (simulated)
UTC window: 2026-12-08T03:00:00Z .. 03:30:00Z
Service: checkout-api / namespace=prod
Client: pod checkout-7b4 on node-03, zone-b
Destination: api.example.com:443 (selected IPv4 198.51.100.20)
Protocol: TCP/TLS/HTTP1.1 (confirm per connection)
Observed 1: first reused request after 10-15min idle -> reset
Observed 2: at 03:25 burst of new connections -> connect timeout
Result: retry/final status vs first-attempt status recorded separately
Known: client p95, connection pool stats, app error logs
Unknown: actual NAT allocation failures, translated tuple
~~~

Never force all failures under one cause when two patterns diverge—run **two parallel hypotheses** backed by distinct evidence.

### 6.2. High-Value Scoping Questions

| Question | What the Answer Separates |
| --- | --- |
| Single process/Pod or every replica? | Local client pool/runtime vs shared NAT gateway |
| Single node, subnet, or AZ? | CNI, routing, NAT egress pool assignment, gateway member |
| Single destination IP? | Per-destination NAT quota, peer allowlist, backend/VIP |
| Only after 5/10/30 min idle? | Timer boundary, stale reuse, idle connection drain |
| Only when new connections/s spike? | Port/state allocation pressure, retries, churn |
| Automatic retries enabled? | Final 200 masking initial connection errors |
| IPv4 only or IPv6 too? | NAT44 vs NAT64, family-specific routing/policy |
| HTTP/2, HTTP/3, or gRPC? | Multiplexing, PING, UDP state, and channel pooling |
| Started after deploy or failover? | Pool reset, connection draining, NAT HA state sync |
| Proxy or sidecar in the path? | NAT mapping/timer may live on proxy→origin leg |

### 6.3. "Unknown" Is a Valid Engineering State

If cloud-managed NAT hides translation details from application teams, mark translated tuples/devices `UNKNOWN` and request flow logs from the network owner. **Never** claim to verify a cloud NAT device solely via `ss` or `ip route` inside a Pod. A pre-NAT capture proves only that packets left the Pod namespace—never that they exited to the Internet.

### 6.4. Mapping Retries Inside One Request

~~~text
Client request R42
  |
  +-- Attempt 1
  |     connection C1 (created 20 min ago)
  |     last_used=10 min ago, socket reused
  |     original tuple old; NAT state=UNKNOWN
  |     error=read timeout, 5 s
  |
  +-- Attempt 2
        connection C2 NEW, TCP SYN observed
        original tuple new -> NAT mapping M2 (if confirmed)
        TCP/TLS established -> HTTP 200
        total user latency includes failed attempt
~~~

Final HTTP 200 never erases attempt 1. Where LBs or upstream proxies retry as well, record **client attempts** separately from **proxy upstream attempts**.

## 7. Clocks, Identities, and Logging: Collect Before Taking Captures

### 7.1. Minimum Client Event Schema

~~~json
{
  "time_utc": "2026-12-08T03:12:10.250Z",
  "service": "checkout-api",
  "pod": "checkout-7b4",
  "node": "node-03",
  "zone": "zone-b",
  "request_id": "req-0042",
  "attempt": 1,
  "connection_id": "client-conn-1001",
  "connection_created_utc": "2026-12-08T02:50:00Z",
  "connection_reused": true,
  "idle_duration_ms": 612000,
  "target_host": "api.example.com",
  "selected_remote_ip": "198.51.100.20",
  "remote_port": 443,
  "transport": "tcp",
  "phase": "read_response",
  "error_class": "SocketTimeoutException",
  "elapsed_ms": 5000
}
~~~

This JSON is illustrative, not a fixed library schema. `idle_duration_ms` must be tracked by instrumentation tied to connection lifecycle **in that client instance**—not inferred from a single log line. Add NAT mapping fields only from authoritative NAT logs or outside captures, never guessed from client local ports.

### 7.2. Aligning Time Windows Across Systems

Client, NAT, LB, and backend clocks can skew. Store timestamps in UTC ISO 8601 alongside clock-sync offsets/uncertainties, while computing intra-process durations via monotonic clocks. Separate event timestamps from log-ingestion timestamps—a NAT log appearing 300 ms "earlier" than a client send typically reflects clock skew or buffering, not reversed causation.

### 7.3. Correlation Keys Across Hops

| Hop | Key Fields Needed | Notes |
| --- | --- | --- |
| App → client pool | request/trace ID, attempt, connection ID | Request may reuse a pooled socket |
| Client socket → node | 5-tuple, local port, selected remote IP | Source IP can shift at node SNAT |
| Node → NAT | Original 5-tuple, interface/zone, timestamp | CNI/eBPF/iptables may alter tuples |
| NAT inside → outside | Translation ID, pre/post-NAT tuples, state age | Requires NAT/flow-log permissions |
| NAT outside → peer/LB | Translated src IP:port, dst IP:port, timestamp | Peer logs see only flows that passed NAT |
| Proxy → backend | Upstream conn/attempt ID, selected backend | Full proxies create fresh 5-tuples |

Keep high-cardinality ephemeral ports and request IDs in access-controlled structured logs with retention limits, while keeping Prometheus metrics aggregated by egress IP, pool, zone, and service.

### 7.4. Preserve State Before Resetting Devices

Before restarting gateways, resizing NAT pools, turning on keepalive, bumping timeouts, or redeploying, capture **read-only evidence**: windowed counters, healthy vs failing flow mappings, active client pool state, NAT timers/configs, proxy timeouts, DNS answers, and recent change history. Restarting wipes the exact state needed for root-cause proof.

## 8. Read-Only Diagnostic Commands on Linux and Kubernetes

### 8.1. Inspecting Hosts, Interfaces, IPs, and Routing

~~~bash
# Execute inside the exact target host/netns within authorized scope.
date -u +%FT%TZ
ip -br address
ip -s link show
ip route show
ip -6 route show
ip rule show
ip route get 198.51.100.20

# OS/NSS DNS view (does not replace JVM or custom client caches).
getent ahosts api.example.com
cat /etc/resolv.conf
~~~

`ip route get` describes local routing decisions for that shell namespace—not downstream ECMP choices, cloud NAT translations, or proxy egress. Pod `/etc/resolv.conf` files managed by Kubernetes differ from host configs, and JVM `InetAddress`, Netty, or gRPC resolvers cache DNS independently of `getent`.

### 8.2. TCP Socket States and Process Limits

~~~bash
# Read-only socket and summary snapshot.
ss -s
ss -tanp '( dport = :443 or sport = :443 )'
ss -tinp '( dport = :443 or sport = :443 )'

# Check target process limits if authorized.
cat /proc/1234/limits

# Inspect Linux local ephemeral port range (read-only).
sysctl net.ipv4.ip_local_port_range
sysctl net.ipv4.ip_local_reserved_ports
~~~

`ss` snapshots miss short-lived failing sockets, and `TIME_WAIT` itself is not an automatic bug. Also note `ip_local_port_range` constrains the **client kernel**, not external cloud NAT port inventories. Restrict access to `ss -p` and `/proc/PID` outputs per security policy.

### 8.3. Linux Conntrack Applies Only Where the Host/Namespace Owns NAT State

~~~bash
# Read-only; paths vary by kernel and namespace.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# If conntrack-tools is installed and authorized:
conntrack -S
conntrack -L -p tcp \
  --orig-src 10.20.4.15 --orig-dst 198.51.100.20
~~~

`nf_conntrack_count` reflects state on *that* kernel/namespace, saying nothing about external cloud NAT pool utilization. `conntrack -S` outputs per-CPU counters whose semantics shift across kernel releases—inspect windowed **deltas** across matching namespaces and policies. Avoid dumping entire flow tables (`conntrack -L` unbounded), and **never run `conntrack -F`** to "test" or "free ports," as flushing live flows drops active sessions.

### 8.4. Kubernetes State vs Cloud NAT State

~~~bash
# Read-only examples; substitute exact incident namespace and Pod.
kubectl get pods -n prod -o wide
kubectl get svc -n prod -o wide
kubectl get endpointslice -n prod -o wide
kubectl describe pod -n prod checkout-7b4
kubectl logs -n prod checkout-7b4 -c app \
  --timestamps --since-time='2026-12-08T03:00:00Z' --tail=300
~~~

`--tail=300` grabs only recent lines and may miss earlier faults (`--previous` helps if containers restarted). Different nodes may route via different CNI egress paths, yet node names alone never prove which NAT gateway served a flow, and Ready Services never prove external NAT headroom. Document service mesh sidecar reuse if a mesh is active.

### 8.5. Reading NetworkPolicy / Firewall Rules Without Altering Them

~~~bash
# Run strictly where authorized; not every tool exists everywhere.
nft -a list ruleset
iptables -S
iptables -t nat -S
ip6tables -S
~~~

`iptables -t nat -S` may expose node-level SNAT while omitting external NAT gateways, and eBPF CNI clusters bypass iptables entirely. Never flush rules, drop NetworkPolicies, or add allow-all rules to "see if timeouts stop."

### 8.6. Local Host Errors Differ From Cloud NAT Exhaustion

When logs show `java.net.BindException: Cannot assign requested address` / `EADDRNOTAVAIL`, `Too many open files` / `EMFILE`, or pool-acquire timeouts prior to connect, inspect **local host resources** first:

~~~text
client ephemeral port pressure
too many sockets/file descriptors
socket leak or too-short HTTP connection lifecycle
connection pool queue / deadlock / CPU starvation
container/pod resource limits
~~~

These also flare during traffic peaks and impersonate NAT exhaustion—yet if **zero SYNs or NAT allocation attempts occur** and NAT counters stay flat, SNAT port exhaustion is not the culprit.

## 9. Windows Clients and Cloud NAT: Inspect the True State Owner

### 9.1. Windows Client Inspection

~~~powershell
# Read-only snapshot on the exact Windows host.
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State, OwningProcess
Get-NetAdapterStatistics
netsh winhttp show proxy
~~~

`Get-NetTCPConnection` captures live sockets rather than transient connect failures, and `netsh winhttp show proxy` ignores Java/browser custom proxies. Use `pktmon`/ETW only with authorization, noting local traces still do not expose upstream cloud NAT state.

### 9.2. Cloud NAT Telemetry and Vendor Semantics

Cloud NAT services export varying metrics for **port utilization, allocation failures, dropped packets/connections, active mappings, idle timeouts, and flow logs**—exact names, semantics, quotas, per-destination rules, and default timers differ by provider, tier, region, and API version. Check documentation for the **exact NAT resource**:

| Cloud Telemetry Area | Key Question |
| --- | --- |
| NAT resource ID & route association | Which NAT gateway does this Pod/subnet actually traverse? |
| Public egress IP pool | Which source IPs/ports carry these flows? |
| Port allocation failures / block exhaustion | Did real exhaustion occur **during the incident**? |
| New connections/s & active state count | Did churn or quota limits spike? |
| Idle / state expiration counters (if any) | Did mappings expire at the observed idle boundary? |
| Flow / translation logs | Do original inside tuples map to outside tuples? |
| Peer firewall / ACL logs | Did the destination deny a specific public NAT IP? |
| HA / failover events | Did state ownership, sync, or routing shift? |

An aggregate "NAT dropped packets" metric never proves **port exhaustion** alone—drops also come from idle expirations, ACL denials, invalid TCP state, malformed packets, and capacity caps. Match exact drop reasons to failing flows.

### 9.3. Separating Return-Path Failures

Client SYNs can obtain NAT translations cleanly and reach the server, while server SYN-ACKs drop on ACLs, asymmetric routes, or mismatched NAT state. If clients hit `ConnectTimeout` while **NAT allocation failures stay zero**, suspect return paths or ACLs—correlate captures/logs on both sides.

## 10. Capturing the Exact Flow: Reused Socket vs Fresh SYN

### 10.1. Capture Safeguards

Restrict captures to the **incident window and target IP:port** on the exact interface/namespace pre/post-NAT. Because PCAPs expose IPs, SNIs, TLS metadata, and payloads, enforce snaplen, packet/time caps, storage ACLs, and retention. Remember `tcpdump` kernel drops indicate **capture loss**, not wire loss, and offloads alter apparent sizes and checksums.

### 10.2. Illustrative Client / Netns Capture

~~~bash
# Authorized lab/incident capture only; substitute real interface and peer IP.
# 15 seconds or 250 packets max, header-bounded snaplen.
timeout 15s tcpdump -i eth0 -nn -s 128 -c 250 \
  -w /var/tmp/incident-009-client.pcap \
  'host 198.51.100.20 and tcp port 443'

# Inspect offline in UTC timestamps.
TZ=UTC tcpdump -tttt -nn -r /var/tmp/incident-009-client.pcap
~~~

Note `timeout` exits non-zero when the timer stops a valid capture—verify file contents directly rather than relying solely on exit code. In Kubernetes, Pod traffic may live on node `veth`/CNI hooks rather than `eth0`, and behind an HTTP CONNECT proxy, filter on the **proxy IP**, not origin `198.51.100.20`.

### 10.3. Offline TShark Filtering

~~~bash
# Read-only extraction on captured PCAP.
tshark -r /var/tmp/incident-009-client.pcap -T fields \
  -e frame.number -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags.syn \
  -e tcp.flags.ack -e tcp.flags.reset -e tcp.seq -e tcp.ack

# Wireshark display filter (distinct from tcpdump BPF filter).
tshark -r /var/tmp/incident-009-client.pcap \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1'
~~~

`tcp.stream` indices are **file-local** only—never match stream numbers across client and server PCAPs. Over encrypted HTTP/2, TCP retransmissions cannot be attributed to one L7 request from ciphertext alone.

### 10.4. PCAP Pattern Consistent With Stale Reuse

~~~text
09:00:00  C1 SYN -> SYN-ACK -> ACK; TLS; GET/200
09:05:00  (NAT mapping M1 expired silently; no PCAP at client)
09:10:00  C1 sends TCP PSH,ACK with OLD seq, NO NEW SYN
09:10:01  Same TCP data retransmitted, no ACK
09:10:05  Application read timeout
09:10:05  C2 NEW SYN -> SYN-ACK -> ACK, TLS, HTTP 200
~~~

This pattern **alone** does not prove NAT expiration until matched with expiry logs or outside captures (route drops, ACLs, or stalled servers also trigger retransmissions/timeouts). If NAT expiry matches and the outside capture shows zero forwarded packets for the old tuple, **H-idle** strengthens; if outside captures show backend arrival and ACKs with zero HTTP reply, pivot upstream.

### 10.5. PCAP + NAT Log Pattern Consistent With SNAT Exhaustion

~~~text
10:00:00.000  New connection C10 SYN (inside) towards 198.51.100.20:443
10:00:00.001  NAT records allocation failure for this tuple/pool
10:00:01.000  Client SYN retransmits
10:00:03.000  Client connect timeout
10:00:03.050  NAT port pool utilization high, alloc_fail delta >0

Outside NAT capture: no translated SYN for C10
Client C11 using an existing established mapping may still transfer data OK
~~~

This evidence is compelling only when **per-flow allocation failure logs match C10's 5-tuple and timestamp**, rather than an unrelated pool spike. Some NAT appliances also return ICMP/RST or queue flows, producing slightly different captures.

### 10.6. Dual-Sided Correlation Matrix

| Client Observes | NAT Inside/Outside or Peer Observes | Supported Hypothesis |
| --- | --- | --- |
| Old TCP data after idle, retransmitted | NAT inside sees data; outside misses it; expiry logged | Strong evidence of NAT/firewall state expiry |
| Old TCP data after idle | NAT outside / server sees data and ACKs | Not silent NAT drop; check LB/backend/read path |
| Repeated fresh SYNs | NAT alloc failed + zero outside translated SYN | Strong SNAT allocation exhaustion |
| Repeated fresh SYNs | NAT outside emits SYN; server emits SYN-ACK | Return path, ACL, or NAT reverse state |
| Zero new SYN, app timeout | Pool acquire wait > total deadline | Client pool starvation, not SNAT |
| FIN/RST from LB after idle | Client reused old socket | LB idle close / client pooling race |
| TCP/TLS OK, HTTP 504 | Upstream logs slow backend | Backend/proxy time budget, not TCP connect |

## 11. Experiment A — Idle-Gap Sweep Without Injecting Load Spikes

### 11.1. Goal and Competing Hypotheses

- **H-idle:** reused TCP sockets fail once idle beyond a timer in the client pool, LB, NAT, or firewall.
- **H-load:** fresh connections also fail equivalently when NAT exhausts ports or backends saturate.

Run a **tiny, controlled** set of connections across stepped idle gaps alongside paired **fresh connection controls** at the exact same times and paths.

### 11.2. Lab Design

~~~text
Condition | Pooled connection | Idle gap  | New connection? | Expected observation
A1        | C1               | 15 s      | No              | baseline success
A2        | C2               | 60 s      | No              | baseline success
A3        | C3               | 300 s     | No              | find boundary
A4        | C4               | 600 s     | No              | find boundary
B1        | independent C5   | none      | Yes             | fresh control at A3 time
B2        | independent C6   | none      | Yes             | fresh control at A4 time
~~~

These durations are examples, **not claims of universal 300/600 s NAT defaults**. Pick intervals around observed symptoms/configs using minimal connection counts across multiple endpoints to rule out single-server drift. Track connection IDs **per leg** if a proxy sits mid-path.

### 11.3. Proving the Socket Was Truly Reused

Never assume calling `curl` in a shell loop reuses sockets—each `curl` invocation opens a new TCP socket. Use a **long-lived pooled client instance** instrumenting `connection_created`, `connection_reused`, local/remote socket 5-tuples, and attempt events. Beware `Connection: close`, HTTP/2 connection sharing, or client idle eviction silently replacing C3/C4 with new sockets—if A4 actually opens a new connection, the test proves nothing about stale state.

### 11.4. Per-Attempt Fields to Record

~~~text
request ID, client ID, trial condition
created_at, last_io_at, app_idle_gap_ms, socket_age_ms
connection_reused? actual socket/5-tuple
NAT translation ID and last-seen time if available
proxy/LB downstream and upstream connection IDs
first write timestamp, FIN/RST, read/write error
HTTP status and error class; retry count, final result
clock uncertainty and capture source
~~~

Always separate app idle time from NAT idle time: TCP keepalives, HTTP/2 PINGs, WebSocket frames, or proxy chatter can keep NAT mappings alive during application silence.

### 11.5. Interpreting Divergent Results

- **A4 reused fails, B2 fresh succeeds:** supports stale reuse / idle mismatch (check FIN/RST vs NAT expiry to separate LB vs NAT).
- **Both A4 and B2 fail under low load:** not idle-only; check DNS, routing, ACLs, TLS, destination health, and NAT status.
- **A3 fails while A4 succeeds:** threshold isn't crisp—check differing backend targets, load jitter, capture gaps, or hidden retries rather than blindly picking "300 s."
- **A4 didn't reuse:** test harness invalid for H-idle; fix pooling instrumentation.
- **All A/B succeed:** insufficient alone to disprove rare intermittency—note sample size and historical context.

### 11.6. Avoid Using Heartbeats as Immediate "Proof Tests"

Enabling TCP keepalive or HTTP/2 PING and watching errors drop suggests an idle relation yet **alters traffic and proxy behavior simultaneously** (and aggressive heartbeats waste bandwidth/battery, trigger proxy limits, or merely hide stale sockets). Test heartbeats strictly in lab or owner-approved canaries with rollback after recording full connection-level baselines.

## 12. Experiment B — SNAT Exhaustion: Passive Telemetry First, Never Stress Production

### 12.1. Experimental Hypotheses

- **H-SNAT:** an egress NAT pool/IP or per-destination quota rejects new translations when flow concurrency/churn peaks; failures cluster in **connection creation** alongside port pressure.
- **H-backend:** upstream server overload or connection limits cause failures.
- **H-local:** client OS ephemeral ports, file descriptors, or pool-acquire caps fail before NAT sees any SYN.

Because generating connection storms risks triggering real exhaustion, **prioritize passive analysis of incident counters, load series, flow logs, and request traces**. Any active connection ramp belongs strictly in an isolated lab or quota-capped approved canary.

### 12.2. Passive Comparison Across Pre-Peak and Peak Windows

| UTC Window | HTTP Req/s | New TCP Conn/s | NAT Active Mappings | NAT `alloc_fail/s` | Fresh Connect Timeouts | Reused Req Errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 03:00–03:05 | 6,000 | 80 | 9,200 | 0 | 0.1% | 0.1% |
| 03:05–03:10 | 6,800 | 900 | 42,000 | 30 | 8.0% | 0.3% |
| 03:10–03:15 | 6,500 | 1,100 | 47,000 | 48 | 11.0% | 0.2% |
| 03:15–03:20 | 6,100 | 90 | 12,000 | 0 | 0.2% | 0.1% |

All figures above are **simulated**. Even with strong correlation between new connection rate, occupancy, `alloc_fail/s`, and fresh connect failures, verify `alloc_fail/s` belongs to **the exact NAT pool serving failing clients**, check denominator alignment, and rule out simultaneous deploys, routing shifts, or peer ACL edits.

### 12.3. Using the Right Denominator

Never divide failed HTTP requests by total HTTP requests to measure **SNAT exhaustion**, because persistent connections carry hundreds of HTTP calls per NAT mapping. Measure exhaustion across new connection attempts:

\[
p_{\text{new flow failure}} =
\frac{N_{\text{new connection attempts failed for target cause}}}
     {N_{\text{all new connection attempts in the same scope}}}.
\]

Or via provider counter deltas:

\[
\text{NAT allocation failure rate}
\approx \frac{\Delta \text{NAT failed allocations}}
                 {\Delta t},
\]

remembering counters may track retries differently across devices, pools, and protocols—never sum shards blindly unless double-counting is ruled out.

### 12.4. Matching Pre/Post-NAT Tuples Without Selection Bias

~~~text
client new attempts list:
  F1 original 10.20.4.15:52001 → 198.51.100.20:443
  F2 original 10.20.4.15:52002 → 198.51.100.20:443
  F3 original 10.20.4.15:52003 → 198.51.100.20:443

NAT flow records:
  F1 mapped → 203.0.113.6:42001 (ESTABLISHED)
  F2 allocation failed (no outside tuple)
  F3 mapped → 203.0.113.7:42003 (ESTABLISHED)

server access logs:
  F1 / F3 might be visible after TCP/TLS/HTTP
  F2 has NO server access log (expected if no translation)
~~~

Computing failure rates solely from **server access logs** drops F2 and skews denominators because untranslated flows never reach the server. Pair client attempt logs with NAT allocation events (or pre-NAT captures) to measure true attempt counts.

### 12.5. Minimum Control Cohorts During Peak

| Cohort | Held Constant | Observed Variable |
| --- | --- | --- |
| A | Single Pod, single remote `IP:443`, TCP/TLS, same zone | Natural new connections/s over time |
| B | Peer Pod in same zone and NAT pool | Differences in client pooling config |
| C | Pod on a separate existing NAT/egress pool | Per-pool vs destination fault isolation |
| D | **Already established** connection in same NAT pool | Do active flows stay healthy while new allocations fail? |
| E | Control call to an unrelated external dependency | Per-destination quota vs global pool cap |

Never shift production egress routes mid-incident without change control; observe existing cohorts or lab replicas. And if an external partner allowlists only NAT IP A, failures on pool B reflect peer ACLs rather than SNAT exhaustion—check peer logs too.

### 12.6. Spotting Client-Driven Connection Churn

A service executing 1,000 HTTP requests/s over 200 keep-alive sockets at `new_connection_rate=5/s` rarely exhausts SNAT. Conversely, disabling keep-alive (`new_connection_rate=800/s`) drives explosive NAT occupancy. Audit:

- `Connection: close`, pool `maxConnections`, idle eviction, and connection max-TTL settings.
- Replica scaling and aggregate socket creation/closure rates.
- HTTP/2 multiplexing vs HTTP/1.1 reuse ratios and proxy upstream pooling.
- Retry/backoff policies (storms multiply new connections right when gateways fail).
- Rapid DNS rotation forcing fresh socket churn at constant RPS.
- NAT post-FIN/RST state hold durations and port-preservation behaviors.

### 12.7. Why Never to Run Live Load Tests to Confirm Exhaustion

Pushing thousands more connections/s against an almost-full NAT **worsens the outage for unrelated tenants**. Stick to passive modeling and existing logs/metrics in production; run controlled saturation tests strictly in isolated labs with bounded concurrency, quotas, stop criteria, and owners.

## 13. Capacity Math and Caveats: Avoid Treating 64K as Universal Law

### 13.1. Occupancy and Hold-Time Estimates

If a NAT creates `λ = 200` new mappings/s with average hold time `W = 120` s, steady-state estimate:

\[
L \approx \lambda W = 200 \times 120 = 24{,}000
\]

active/held mappings. Bursting `λ` to 700/s over 120 s dramatically inflates occupancy. Treat this solely as an **order-of-magnitude estimate**—not a literal port count—until you confirm port allocation algorithms, multi-destination reuse, quotas, hold-time distributions, and egress IP counts.

### 13.2. Distinguishing Local, NAT, and Peer Limits

| Resource Limit | Scope / Unit | How to Prove |
| --- | --- | --- |
| Client ephemeral ports | Local host/netns/IP/OS | `ip_local_port_range`, `EADDRNOTAVAIL`, socket counts |
| Client FD / socket cap | Per process / container | `/proc/PID/limits`, `ulimit`, `EMFILE` |
| Client pool active / pending | Per client instance / target | Pool active/idle/pending metrics, acquire wait |
| NAT port allocation | Per pool / egress IP / destination | Allocation failure events, port-block metrics |
| NAT state table | Per gateway / namespace / zone | Conntrack counts, insert failures, device state metrics |
| External peer quota | Per source IP / account / VIP | Peer HTTP 429/503, RST, provider quota metrics |
| LB / backend concurrency | Per endpoint / route / zone | Queue depth, upstream wait, 5xx/504 |

Seeing `Cannot assign requested address` **before any SYN emits** with zero NAT allocation errors points to local ephemeral ports/binds. Seeing NAT `allocation_failed` matching the exact 5-tuple supports SNAT. Seeing HTTP 429 or TLS alerts proves TCP connected cleanly through NAT.

### 13.3. Per-Destination Port Reuse Must Be Verified Per Device

Classic 5-tuple NAT can reuse a single `public_IP:port` across **multiple distinct destination `IP:port` pairs** while maintaining unique return demultiplexing. However, endpoint-independent mapping (EIM) or port-preserving NAT modes restrict reuse differently—reducing effective single-target concurrency. **Never apply one universal capacity formula across firewalls or cloud NATs.**

### 13.4. Pressure Across Stacked NAT Tiers

Kubernetes environments may stack Pod→node SNAT, node→cloud NAT, and egress proxies. Host `EADDRNOTAVAIL` proves nothing about cloud NAT; high cloud NAT usage may stem from sibling namespaces. Map every tier explicitly:

~~~text
Pod (src 10.20.4.15:50001)
  |
Node-SNAT? (src 10.0.0.8:43001)
  |
Cloud NAT? (src 203.0.113.6:41001)
  |
External LB (dst 198.51.100.20:443)
~~~

Mark unmeasured intermediate IP/ports `unverified` rather than inventing addresses from architecture diagrams.

### 13.5. Failures Concentrated on a Single Remote IP

A single hot endpoint `198.51.100.20:443` can trigger NAT per-destination quotas or remote peer connection limits. Compare NAT allocation failures per destination, new client attempts, peer SYNs/counters, and provider status. Remember throttling request rates reduces both NAT pressure and backend limits at once—only NAT allocation/state logs isolate which tripped.

### 13.6. Retries and Positive Feedback Loops

If every timeout triggers two instant retries, `new_conn/s` triples under degradation:

~~~text
NAT allocation failures
   -> client connect timeout
   -> retries create additional new sockets
   -> allocation pressure and port/state occupancy increase
   -> more NAT failures
~~~

Breaking the loop often requires rate limits, exponential backoff with jitter, socket reuse, and retry budgets—always verifying idempotency before editing retry settings with the service owner.

## 14. Evidence Across Logs, Metrics, and Traces

### 14.1. Structured Client Log Event

~~~json
{
  "time_utc": "2026-12-08T03:20:00.400Z",
  "request_id": "req-077",
  "attempt": 1,
  "instance": "checkout-7b4",
  "phase": "tcp_connect",
  "connection_reused": false,
  "remote_ip": "198.51.100.20",
  "remote_port": 443,
  "local_port": 52077,
  "connect_timeout_ms": 3000,
  "result": "timeout"
}
~~~

Include nested exception cause chains so `ConnectException`, `SocketTimeoutException`, pool acquire timeouts, `SSLHandshakeException`, HTTP statuses, gRPC `UNAVAILABLE`, and `DEADLINE_EXCEEDED` stay distinct. Scrub `Authorization`, cookies, session IDs, and secret query tokens.

### 14.2. NAT Allocation Event (Where Supported)

~~~json
{
  "time_utc": "2026-12-08T03:20:00.401Z",
  "nat_resource": "nat-egress-b",
  "pool": "egress-1",
  "original_src": "10.20.4.15:52077",
  "original_dst": "198.51.100.20:443",
  "protocol": "tcp",
  "outcome": "allocation_failed",
  "reason": "port_pool_exhausted"
}
~~~

This is an **illustrative schema**, not a universal vendor format. Many NAT gateways expose aggregate counters without per-flow failure logs; without matching tuples, report "temporal correlation" rather than asserting a direct per-request link. Likewise, never lump `invalid_state` or `policy_deny` events into `port_pool_exhausted`.

### 14.3. Metrics Queries (Illustrative PromQL Only)

Metric names below are **invented for syntax illustration**, not guaranteed standards:

~~~promql
# New TCP connections/s by service and zone (when instrumented).
sum by (service, zone) (
  rate(client_tcp_connections_created_total{service="checkout-api"}[5m])
)
~~~

~~~promql
# NAT allocation failures/s by NAT gateway and pool.
sum by (nat_gateway, pool) (
  rate(nat_port_allocation_failures_total[5m])
)
~~~

~~~promql
# Client connect timeout fraction across fresh connection attempts.
sum by (zone) (
  rate(client_tcp_connect_attempts_total{
    service="checkout-api",result="timeout"
  }[5m])
)
/
sum by (zone) (
  rate(client_tcp_connect_attempts_total{
    service="checkout-api"
  }[5m])
)
~~~

Handle zero denominators explicitly (`no traffic/no data`, not `0% errors`), check counter resets, scrape gaps, and window smoothing (`rate(...[5m])` reflects 5-minute trends, not millisecond causality). Never use total HTTP requests as the denominator for connection failures when sockets reuse.

### 14.4. Per-Phase Latency Histograms

Given a **classic Prometheus histogram** `client_connect_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, zone) (
    rate(client_connect_duration_seconds_bucket{
      service="checkout-api"
    }[5m])
  )
)
~~~

Verify whether client instrumentation records *failed* connect durations into the histogram (many track successful connects only!), and never average per-Pod `p95` values to claim cluster-wide `p95`.

### 14.5. Traces Show Where Time Went, Subject to Sampling

~~~text
Trace R77
  app HTTP client span        3,100 ms
    pool-acquire             4 ms
    DNS resolution           8 ms
    TCP connect              3,000 ms -> timeout
    TLS                      not started
    HTTP request             not submitted
~~~

When `TCP connect` burns 3,000 ms to timeout, focus on SYN/NAT/routing/peers; when `pool-acquire` burns 3,000 ms before connect starts, focus on the client pool. Never assume absent child spans mean unexecuted work without checking sampler/library coverage—some clients bundle async DNS or proxy `CONNECT` inside the connect span.

### 14.6. Synchronize Cross-Source Timelines for Clock Skew

Example with client clock +100 ms and NAT clock −25 ms:

| Source | Observed Timestamp | Offset | Corrected UTC | Event |
| --- | --- | --- | --- | --- |
| Client | 03:20:00.500 | +100 ms | 03:20:00.400 | SYN attempt |
| NAT | 03:20:00.376 | −25 ms | 03:20:00.401 | Allocation failure |
| Client | 03:20:03.500 | +100 ms | 03:20:03.400 | Connect timeout |

Values carry uncertainty bounds; a 1 ms gap proves zero causal link if clock error is ±10 ms—require original tuple matching or captures. Similarly, never align a 15-second Prometheus counter scrape to a millisecond socket event.

### 14.7. Stratify by Egress IP, AZ, and Remote Destination

| Egress NAT | Remote Dst | New Attempts | Failures | Alloc Failures | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `nat-A` | `198.51.100.20:443` | 430 | 2 | 0 | control |
| `nat-B` | `198.51.100.20:443` | 410 | 82 | 79 | suspect |
| `nat-B` | `203.0.113.30:443` | 210 | 1 | 0 | may be per-destination |

Simulated table. Verify failing clients truly egress via `nat-B` and failed attempts enter the denominator (measuring translated IPs on *succeeding* server calls drops NAT-blocked failures!). Also note differences across destinations could come from either NAT per-destination quotas or external peer policy.

## 15. Experiment C — Controlled TCP/TLS/HTTP Probing Without Changing Too Many Variables

### 15.1. Two Mandatory Control Groups

- **Reused group:** run the exact configured application client instance, confirming socket reuse via telemetry over safe endpoints after stepped idle gaps.
- **Fresh group:** open fresh connections inside the exact Pod/namespace to the exact destination, IP family, TLS hostname, proxy, and HTTP version.

Remember a standalone `curl` binary inside the Pod approximates network namespace/routing yet still differs in `SSLContext`, proxy handling, DNS cache, and connection pooling compared to Java/Go runtimes.

### 15.2. Single `curl` Probe Observes Fresh Connections Only

~~~bash
# Authorized GET health endpoint only, strictly bounded.
curl --http1.1 -sS -o /dev/null \
  --connect-timeout 3 --max-time 9 \
  -w 'http=%{http_code} remote=%{remote_ip} local=%{local_ip} sport=%{local_port} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
~~~

Check `curl --version` for placeholder support, remembering `time_connect`/`time_appconnect`/`time_starttransfer`/`time_total` are **cumulative elapsed milestones** (never sum them). Check both HTTP status and exit code, and remember behind an explicit proxy `remote_ip` reflects the proxy peer rather than origin.

### 15.3. Bounded Diagnostic Loop (Not a Stress Test)

~~~bash
# Lab survey probe only: 10 sequential trials, one curl process each,
# spaced and time-bounded. NEVER use to induce SNAT exhaustion.
for trial in $(seq 1 10); do
  printf 'trial=%02d utc=%s ' "$trial" "$(date -u +%FT%TZ)"
  curl -sS --http1.1 -o /dev/null \
    --connect-timeout 2 --max-time 7 \
    -w 'status=%{http_code} remote=%{remote_ip} sport=%{local_port} t_connect=%{time_connect} t_total=%{time_total}\n' \
    'https://api.example.com/health'
  printf 'curl_exit=%d\n' "$?"
  sleep 1
done
~~~

Each invocation creates a new client-side socket, though an **upstream HTTP proxy may still reuse upstream sockets**, and ECMP hashing may stay unchanged across ports. Passing 10/10 proves neither infinite NAT headroom nor absence of idle faults. Never launch high-concurrency loops to force artificial exhaustion.

### 15.4. Pinning Origin IP Without Breaking Host/SNI

~~~bash
# With multiple A records, pin one target IP while preserving URL hostname.
curl --resolve api.example.com:443:198.51.100.20 \
  --connect-timeout 3 --max-time 9 \
  -sS -o /dev/null -w 'status=%{http_code} dst=%{remote_ip}\n' \
  https://api.example.com/health
~~~

Note HTTP CONNECT proxies resolve targets on the proxy side, bypassing client `--resolve`. Never swap the URL to `https://198.51.100.20/` and pass `-k` to mask cert errors—that breaks TLS validation semantics.

### 15.5. Separating TLS and HTTP Server Errors From SNAT

If TCP SYN/SYN-ACK/ACK finished cleanly and TLS fails on truststore, cipher, or SNI, SNAT did not exhaust ports. If a gateway returns HTTP 504 while client→gateway TCP/TLS works, inspect the gateway→backend leg and backend latencies instead of client NAT.

## 16. Decision Tree: Separating Idle Timeout, SNAT Exhaustion, and Rivals

### 16.1. Observation-Driven Flow

~~~text
                     Intermittent request failure
                                 |
                                 v
                   Record request/attempt/connection
                   IDs, timestamp, source, dest, phase
                                 |
                  +--------------+---------------+
                  |                              |
                  v                              v
             Reused socket?                 New connection?
                  |                              |
                  v                              v
        Error after idle gap?            Error before established?
                  |                              |
            +-----+-----+                 +------+--------+
            |           |                 |               |
            v           v                 v               v
           YES         NO              SYN present?    No SYN?
            |           |                 |               |
            v           v                 v               v
         Compare     Inspect TLS/    NAT inside/outside   Local bind,
         FIN/RST,    HTTP/backend    and allocation       FD, pool acquire,
         pool idle    & active path   logs/state           DNS/proxy
         timeout                        |
            |                           v
            v                    Allocation failure?
      NAT mapping expired?              |
            |                   +-------+-------+
         +--+---+               |               |
         |      |               v               v
        YES    NO              YES              NO/UNKNOWN
         |      |               |               |
         v      v               v               v
       H-idle  Check          H-SNAT         Return route,
       strong  LB/server,     strong         ACL, backend,
               CNI/proxy,                    TCP/MTU, capture
               socket state                  quality
                    \                       /
                     +---------------------+
                                 |
                                 v
                 Competing hypotheses + falsifying test
                                 |
                                 v
             Evidence-backed conclusion, safe remediation plan
~~~

"NAT has an issue" is too vague. Name **which NAT device**, pre/post-NAT 5-tuples, state/port resource, UTC window, and boundary mechanism.

### 16.2. Eight-Step 15-Minute Triage

1. **Lock request & timing:** request ID, exception cause chain, status, deadline, client Pod/node, and selected remote IP:port.
2. **Pin failing phase:** DNS, pool acquire, TCP connect, TLS handshake, HTTP/gRPC response, or post-idle socket reuse.
3. **Check connection identity:** new vs reused, idle gap, socket age, retry count, and last successful I/O.
4. **Inspect socket creation:** did SYN emit, or did local bind/FD/pool fail pre-SYN?
5. **Collect NAT/device metadata:** route/egress pool, allocation errors, state count, translated tuple (or `UNKNOWN`).
6. **Align load & idle curves:** compare idle gaps vs new-connection bursts, NAT errors, and backend latency.
7. **Compare control cohorts:** fresh vs reused, matching target/zone, alternate NAT pool if present, off-peak vs burst.
8. **Pick lowest-impact next probe:** targeted capture, flow log, or trace at the missing boundary without flushing state or editing global timers.

### 16.3. What Specific Observations Prove and Leave Unproven

| Observation | Supported Claim | Unproven Claim |
| --- | --- | --- |
| Reused fails at 600 s; fresh passes | Stale reuse / timer race suspect | Timer sits specifically in NAT rather than LB |
| NAT log shows expiry on exact tuple prior to call | NAT mapping expired for this flow | Expiry is sole cause if peer also closed socket |
| NAT `alloc_fail` matches tuple at fresh SYN | NAT device failed to allocate mapping | Why capacity exhausted or who drives churn |
| Fresh fails at peak; existing flows stay OK | New-flow allocation resource constrained | Strictly SNAT rather than upstream listener quota |
| `EADDRNOTAVAIL` with zero SYN | Client local bind/ephemeral port pressure | Cloud SNAT port exhaustion |
| LB logs 504, backend lacks HTTP log | Failure prior to backend handler (or logging gap) | Certain wire packet loss |
| Zero NAT alloc failures in window | Reported metric recorded zero errors in scope | Zero NAT issues anywhere (check metric coverage) |
| Backend logs HTTP 500 with request ID | Request entered app handler | Healthy network for unrelated requests |

### 16.4. Watch Out for Time Granularity and Missing Samples

NAT logs may round to minutes while app logs record milliseconds; HTTP traces sample 1%; overloaded PCAPs drop 20% of packets. Whenever fidelity or coverage drops, never convert missing records into "NAT never saw it" or "zero FIN/RST arrived"—report `UNKNOWN` and specify the next check.

## 17. Twelve Troubleshooting Cases With Worked Analysis

All cases below are **simulated exercises**, not live provider benchmarks. Each demonstrates separating symptom, mechanism, evidence, and scope bounds.

### Case A — First Request After 12-Minute Idle Hits RST; Fresh Retry Passes

**Symptom:** A Java service calls an external API after quiet periods. Attempt 1 pulls a socket from the pool and gets `Connection reset`. Attempt 2 opens a fresh socket and gets HTTP 200 in 40 ms. Repeats after every low-traffic trough.

**Initial evidence:** Pool logs report `connection_reused=true`, idle age 720 s. Client PCAP shows outbound write on old socket met by immediate RST with zero fresh SYN. LB logs show downstream idle connection termination at 600 s; NAT logs unavailable.

**Hypothesis:** Client pool retains sockets past the LB's 600 s idle timeout; NAT expiry remains a rival hypothesis pending NAT state logs.

**Falsifying test:** Trace FIN/RST origin on both client and LB sides alongside C1 socket age and fresh vs reused probes against that LB. Confirming LB-initiated active closes while NAT state stays intact strengthens **H-LB**.

**Conclusion:** Post-idle reuse race—not SNAT exhaustion (zero connect-time failures or allocation errors). Remediation (aligning client pool idle eviction/draining) belongs to the client library owner with rollback.

### Case B — Silent NAT Expiry While Client Writes to Old TCP Socket

**Symptom:** TCP opens at 09:00, sits idle 15 minutes, and hits read timeout on the first call at 09:15 with zero RST/FIN seen by the client.

**Evidence:** NAT owner confirms mapping M1 for the original tuple expired at 09:10. Client capture sees retransmitted data on old SEQs at 09:15, NAT inside sees it, NAT outside sees nothing, and fresh socket M2 succeeds.

**Hypothesis:** NAT state expired prior to client pool eviction. **Alternative:** ACL drop at NAT or incomplete outside capture—countered by timestamped expiry logs for M1 plus clean outside capture of M2.

**Falsifying test:** Confirm exact M1 expiry timestamp, NAT ownership, and zero capture filter/drop loss outside. If an unbiased outside capture showed peer data arrival and ACKs, silent NAT drop would be refuted.

**Conclusion:** Proven NAT idle mapping expiration on flow M1 causing stale reuse—not SNAT exhaustion. Fix via client pool max-idle eviction or owner-approved connection age/timer policy rather than inflating global NAT timers.

### Case C — NAT Allocation Failures Surge When Deployment Disables Keep-Alive

**Symptom:** After a release, a new client library defaults `keepAlive=false`. HTTP RPS stays flat, yet new connections/s jump 20× and connect timeouts flare in `zone-b`.

**Evidence:** `nat-B` `port_allocation_failures` spike alongside per-flow logs mapping failed inside tuples from `zone-b`, while existing sessions keep running. Backends show zero SYNs or HTTP calls for failed attempts.

**Hypothesis:** SNAT port allocation exhaustion driven by connection churn; verify whether the deploy config change actually drove the churn rather than coinciding by chance.

**Falsifying test:** Compare `new_conn/s` and pool reuse metrics before vs after deploy in `zone-b` alongside NAT failure reasons and sibling unaffected zones/pools.

**Conclusion:** Strong **H-SNAT** backed by per-flow allocation failures and tuple matching; restore keep-alive/pooling or review NAT pool capacity with the owner instead of running stress tests against overloaded `nat-B`.

### Case D — Client Ephemeral Port Exhaustion Misdiagnosed as SNAT Exhaustion

**Symptom:** A Linux Pod throws `Cannot assign requested address` opening outbound sockets while cloud NAT allocation failure counters remain zero.

**Evidence:** Host `ss`/sysctl snapshots show a narrow local ephemeral range packed with `TIME_WAIT`/open sockets; failures happen in `bind()`/`connect()` locally before any SYN enters the network.

**Hypothesis:** Local client ephemeral port/bind exhaustion, not cloud SNAT exhaustion (check nonexistent source bind IP or policy routing too).

**Falsifying test:** Confirm failing syscall, `EADDRNOTAVAIL`, local port range, FD limits, and compare sibling clients sharing the exact same NAT.

**Conclusion:** Client-host socket resource exhaustion; adding public IPs to cloud NAT will fix nothing until client socket reuse/ephemeral ranges are repaired.

### Case E — Pool Acquire Timeout Emits Zero Packets

**Symptom:** Application logs a 2 s total request deadline exceeded; `tcpdump` catches zero SYNs for the request, prompting claims that firewalls dropped SYNs.

**Evidence:** Client HTTP pool sits at `maxConnections` with 1,950 ms spent waiting on pool borrow—expiring prior to DNS or TCP connect while existing pooled sockets stay `ESTABLISHED`.

**Hypothesis:** Client pool saturation or connection leak (often triggered secondarily by slow backend replies holding slots). Absence of SYN is **expected behavior**, not wire loss.

**Falsifying test:** Inspect pool active/idle/pending metrics, leaked borrows, worker scheduling, and backend response durations.

**Conclusion:** Client-side pool bottleneck—do not expand NAT IPs, flush firewalls, or blindly bump `maxConnections` without auditing leaks and backend capacity.

### Case F — Destination Peer ACL Denies One NAT Egress IP

**Symptom:** Roughly 15% of connect attempts time out across flows hashing to public egress IP B, while aggregate NAT port utilization looks low.

**Evidence:** NAT allocates mappings cleanly and outside captures confirm SYNs leave via IP B; destination partner firewall logs show drops against `203.0.113.7` (IP B omitted from allowlist while IP A is permitted).

**Hypothesis:** Remote peer allowlist skew across egress IPs, not NAT port shortage (coordinate with remote owner if peer logs are external).

**Falsifying test:** Match translated 5-tuples to peer firewall drop rules and compare IP A vs IP B against identical targets—never bypass NAT/ACLs irregularly.

**Conclusion:** Egress-IP policy drop; NAT capacity is healthy. Have security/network owners align allowlists via change control rather than editing idle timers.

### Case G — NAT HA Failover Drops Pre-Existing Mappings

**Symptom:** Following a NAT HA failover at 03:10, long-lived TCP sockets reset or time out, whereas new connections opened at 03:12 succeed cleanly.

**Evidence:** NAT state-sync logs confirm old translations failed to replicate to the newly active gateway; reused writes fail invalid-state checks on the outside interface while fresh connections pass.

**Hypothesis:** HA state-sync failure during failover, not port exhaustion or client DNS.

**Falsifying test:** Correlate gateway owner IDs, failover UTC, inside/outside captures, invalid-state drop counters, and fresh-flow success—never flush conntrack to "reproduce."

**Conclusion:** Failover state-loss defect owned by NAT HA/network teams.

### Case H — L7 Backend/LB Idle Close Mistaken for NAT Expiry

**Symptom:** First gRPC call after quiet periods fails `UNAVAILABLE`, while the immediate retry passes and NAT counters stay clean.

**Evidence:** Proxy/LB logs show HTTP/2 `GOAWAY` / upstream connection close during rolling drain on a reused gRPC subchannel—unrelated to the external NAT leg.

**Hypothesis:** L7 proxy/backend connection lifecycle and gRPC channel handling, not NAT idle timeouts (verify full path still in case NAT metrics miss something).

**Falsifying test:** Tie gRPC channel/subchannel IDs to proxy upstream connections, inspect `GOAWAY`/drain logs, and compare fresh vs reused channels in lab.

**Conclusion:** Focus on L7 proxy idle contracts and gRPC keepalive/reconnect handling rather than buying NAT ports.

### Case I — SNAT Port Pressure Concentrated on One Destination Tuple

**Symptom:** Sharing one NAT public IP/pool, traffic to `198.51.100.20:443` fails connects during peaks while calls to `203.0.113.30:443` pass seamlessly.

**Evidence:** Provider metrics expose per-destination allocation errors: target A hits port-block/per-dst caps while target B stays clean, peer ACLs permit traffic, and backend A never receives failed SYNs.

**Hypothesis:** Per-destination NAT mapping limit/quota rather than global pool exhaustion.

**Falsifying test:** Verify provider per-destination mapping semantics, failure events matching failed tuples, socket close holds, and alternate routing hypotheses for target B.

**Conclusion:** Report "per-destination SNAT allocation pressure" backed by matching counters instead of quoting a global 64K ceiling.

### Case J — Broken IPv6 Route Mimics SNAT Exhaustion

**Symptom:** Dual-stack clients suffer intermittent connect timeouts during fresh connections while IPv4-only clients stay clean, sparking guesses of NAT exhaustion.

**Evidence:** Failures map strictly to resolved `AAAA` target `2001:db8::20` where IPv6 routing or ACL return path fails; `IPv4` traffic and NAT44 allocation metrics stay healthy.

**Hypothesis:** IPv6 routing/ACL/return-path fault rather than SNAT44 port pool (check NAT64 separately if applicable).

**Falsifying test:** Record actual chosen IP families, run authorized `curl -4` vs `curl -6` keeping Host/SNI intact, inspect dual-sided IPv6 captures, and check DNS caches.

**Conclusion:** Isolate by IP family first—never diagnose SNAT44 exhaustion from IPv6 connection errors.

### Case K — HTTP/3 / QUIC UDP Idle State vs TCP SNAT

**Symptom:** Post-idle browser HTTP/3 requests experience handshake/recovery stalls before falling back to HTTP/2 over TCP, while TCP NAT port dashboards look clean.

**Evidence:** Edge logs report QUIC connection ID migration/handshake delays alongside rising NAT **UDP** state expirations while TCP paths remain clean.

**Hypothesis:** UDP/QUIC NAT mapping expiry or QUIC path migration/filtering—not TCP stale sockets or TCP SNAT exhaustion.

**Falsifying test:** Track QUIC CIDs, pre/post-NAT UDP tuples, dual-end captures, and NAT UDP idle timers rather than inspecting Wireshark TCP retransmission flags.

**Conclusion:** Specify QUIC/UDP transport explicitly and tune QUIC/client idle contracts rather than copying TCP keepalive settings.

### Case L — Peak Burst Exposes Idle Reuse AND SNAT Exhaustion Simultaneously

**Symptom:** After a 10-minute lull, reused sockets reset; client retries immediately open bursts of fresh sockets that exhaust the NAT pool at peak, surfacing on dashboards as "12% network timeout."

**Evidence:** Attempt 1 calls fail on reused sockets (no SYN, NAT expiry matched); attempts 2/3 open fresh sockets and trigger per-flow NAT allocation failures as `new_conn/s` spikes from retries.

**Hypothesis:** **Two coupled mechanisms:** post-idle stale reuse sparks a retry burst that triggers SNAT exhaustion. Establish causal sequence via timestamps and baselines rather than staring at overlapping charts.

**Falsifying test:** Separate pre-burst attempt-1 failures from burst-window attempt-2/3 failures, measure `new_conn/s` amplification, and test bounded retry + pool eviction one variable at a time in lab.

**Conclusion:** Design a two-part owner-led remediation (pool lifecycle + retry budget/NAT headroom), keeping both root causes distinct in the incident report.

### 17.1. Confidence Levels Across Findings

| Level | Permitted Phrasing |
| --- | --- |
| Observed | "Attempt on reused socket C1 hit read timeout after 600 s idle." |
| Correlated | "NAT `alloc_fail/s` climbed concurrently with `new_conn/s`." |
| Identity-matched | "NAT allocation log F42 matches client F42's exact original 5-tuple and timestamp." |
| Mechanism-likely | "NAT mapping M1 expired before post-idle write; outside capture saw zero packets." |
| Root-cause verified | "State/capture owners verified exact flows with controlled before/after and rival-ruling checks." |

**Never write:** "TCP timeout = out of NAT ports" or "connection reset = NAT idle timeout" without connection lifecycle, clock, and tuple proof.

## 18. Eight Capstone Practice Labs With Grading Criteria

These exercises use **isolated labs, simulated data, or authorized test environments**. Never create load bursts against production NATs, change live gateway timers, flush conntrack, or disable firewalls. Every submission must include **hypothesis, observations, unit of test, controls, bounded conclusion, and safe verification steps**.

### Lab 1 — Classify Logs by Phase and Hypothesis

**Input dataset** (simulated):

~~~text
R1 time=03:00:00 connection_reused=true idle_ms=720000
   phase=read_response error=SocketTimeoutException
   new_SYN_for_attempt=false

R2 time=03:00:05 connection_reused=false
   phase=tcp_connect error=ConnectTimeout
   SYN_retries=3; nat_alloc_fail=UNKNOWN

R3 time=03:00:06 phase=pool_acquire
   pool_wait_ms=2000 connect_started=false

R4 time=03:00:07 phase=tls_handshake
   error=SSLHandshakeException/PKIX

R5 time=03:00:08 phase=http_response
   HTTP_status=504; proxy_upstream_time=1800ms
~~~

**Tasks:**

1. Name the failing phase and **at least two rival hypotheses** per request (e.g., R1: NAT expiry vs LB idle close).
2. Identify which requests should **not** jump to SNAT allocation first: R3 (pool acquire before connect) and R4 (TCP succeeded, TLS PKIX failed).
3. Name one read-only local check and one peer evidence source per case.
4. For R2, specify what flow/NAT allocation proof is needed before declaring SNAT exhaustion.
5. Draft bounded single-sentence findings for R1 and R2 without exceeding available evidence.

**Answer guide:** R1 points to stale reuse; R2 spans NAT capacity, route/ACL, or return path; R3 points to pool starvation; R4 points to JSSE/CA/SNI; R5 points to upstream proxy/backend latency. Never infer one root cause straight from one exception class.

### Lab 2 — Trace NAT Flow Mappings and Spot Selection Bias

**Dataset:**

~~~text
Client app:
  F101  10.20.4.15:51001 -> 198.51.100.20:443/TCP   new  OK
  F102  10.20.4.15:51002 -> 198.51.100.20:443/TCP   new  timeout
  F103  10.20.4.15:51003 -> 198.51.100.20:443/TCP   new  OK

NAT records:
  F101  203.0.113.6:42001 -> 198.51.100.20:443  success
  F102  allocation_failed / reason=port_pool
  F103  203.0.113.7:42003 -> 198.51.100.20:443  success

Peer:
  sees 203.0.113.6:42001
  sees 203.0.113.7:42003
~~~

**Tasks:**

1. Tabulate original tuple → translated tuple/outcome; note F102 has no outside port.
2. Explain why peer logs omitting F102 is **expected** when NAT allocation fails.
3. State a bounded finding for F102 (matched per-flow allocation failure; insufficient alone to explain **every** timeout).
4. List three checks required before declaring the NAT pool "globally exhausted" (per-dst quota, pool/IP member scope, rate/time window).
5. Compute the failure fraction across the dataset: 3 fresh attempts, 1 proven NAT allocation failure.

**Answer:** Dataset allocation-failure fraction is `1/3 ≈ 33.3%`—**not** a production SLO estimate given `n=3` simulated flows.

### Lab 3 — Occupancy Under Rising Connection Churn

**Steady-state assumptions:** mean mapping arrival `λ=150/s`, mean hold time `W=80 s`.

**Tasks:**

1. Compute expected occupancy `L ≈ λW = 12,000` active mappings.
2. When `λ=500/s` at constant `W`, occupancy estimate climbs to `40,000`.
3. Give three reasons `40,000` does not equal minimum required SNAT ports (multi-dst port reuse, pool/quota rules, non-stationary bursts).
4. Map the causal chain: keep-alive disabled → `new_conn/s ↑` → NAT mappings ↑ → allocation pressure.
5. Design a **passive** metric plan to test the hypothesis without load generation.

**Answer guide:** Conditional capacity intuition rather than cloud NAT law—verify via real allocation failures and vendor port-mapping semantics.

### Lab 4 — Idle-Gap Sweep Without Unintended Fresh Connections

**Context:** A lab NAT/firewall may enforce a hidden idle timer around ~240 s while the client pool allows max idle 600 s. Learners test blind.

**Tasks:**

1. Build a small test matrix spanning 30, 120, 300, and 600 s gaps paired with simultaneous fresh controls.
2. Define minimal instrumentation proving post-idle runs **truly reused the old TCP socket** rather than sending a new SYN.
3. Explain how HTTP/2 PING or TCP keepalive can silently refresh NAT state during app silence.
4. Predict client/server/NAT captures for silent NAT expiry vs LB-sent FIN.
5. Frame the conclusion if A4 reused fails while B4 fresh succeeds when NAT state logs are unavailable.

**Answer:** State only "stale connection / idle boundary fault" until FIN/RST/NAT logs separate NAT vs LB/server—never force aggressive TCP keepalive timers solely to make a test pass.

### Lab 5 — Dual-Sided Captures Across NAT

**Simulated PCAPs:**

~~~text
Client C1 (old):
  03:10:00.000 DATA seq=10001
  03:10:01.010 DATA retransmission seq=10001
  03:10:03.100 DATA retransmission seq=10001

NAT inside:
  receives old DATA seq=10001

NAT outside:
  NO DATA for original tuple C1 mapping

NAT event:
  mapping M1 expired at 03:05:00 (matching tuple)

Client C2 (new):
  03:10:04.000 SYN
  03:10:04.020 SYN-ACK
  03:10:04.021 ACK, then TLS/HTTP 200
~~~

**Tasks:**

1. Build the UTC timeline noting state owner and mapping evidence.
2. Explain why missing SYN for C1 **never** proves routers dropped SYN.
3. Explain why retransmitting old DATA does not blame the backend.
4. List capture caveats: clock skew, BPF filters, snaplen, offloads, kernel capture drops, and NAT/proxy remapping.
5. Propose a check that could falsify `H-NAT-expiry` if telemetry remained uncertain.

**Answer:** Client reused an existing socket; matched expiry log + inside-vs-outside capture divergence strongly supports **H-idle** pending verified outside capture completeness and tuple mapping.

### Lab 6 — Separating Client, Pool, NAT, TLS, and Backend Exhaustion

**Dataset:**

~~~text
Client A: EADDRNOTAVAIL, connect not started, NAT alloc_fail=0
Client B: pool acquire timed out, pending=250, connect not started
Client C: SYN observed, NAT event allocation_failed reason=port_pool
Client D: SYN+SYN-ACK+ACK OK, TLS handshake PKIX fail
Client E: HTTP 504, backend queue time > client deadline
~~~

**Tasks:** Assign the primary **hypothesis** and verification source for each client (local ephemeral ports/`ss`/limits, pool stats, NAT logs, JSSE truststore, upstream traces), choose safe checks, and explain why adding public NAT IPs will not cure all five.

**Answer:** Only Client C shows direct NAT port allocation failure; A is local bind, B is pool starvation, D is TLS trust, E is upstream backend delay. Multiple mechanisms can coexist, each requiring targeted proof.

### Lab 7 — Retry Amplification and Error-Rate Denominators

**Data:**

~~~text
Logical request A: attempt1 reused C1 -> read timeout; attempt2 new C2 -> 200
Logical request B: attempt1 new C3 -> NAT alloc failure;
                   attempt2 new C4 -> NAT alloc failure; final timeout
Logical request C: attempt1 existing C5 -> HTTP 200
Logical request D: attempt1 new C6 -> NAT alloc failure;
                   attempt2 new C7 -> HTTP 200
~~~

**Tasks:**

1. Count logical requests (`4`), total attempts (`7`), successful logical requests (`3`), and user-visible failures (`1`).
2. Compare `3/7` attempts against why `7` is the wrong denominator for per-new-flow SNAT failure (reused sockets C1/C5 never attempted NAT allocation).
3. Count fresh connection attempts (`C2, C3, C4, C6, C7 = 5`); NAT failure fraction over fresh attempts = `3/5`.
4. Explain how final HTTP 200 hides initial failures and tail latency.
5. Call out duplicate side-effect risks when retrying stateful POSTs; require idempotency keys and retry budget review.

**Answer:** User-visible failure fraction = `1/4 = 25%`; fresh-flow NAT allocation failure fraction = `3/5 = 60%` in this **tiny simulated sample** (never generalize `n=4` into production SLO claims).

### Lab 8 — Audit-Ready Incident Report and Remediation Plan

Simulated dual-wave incident:

~~~text
03:00-03:10:
  reused connections first-after-idle: 35/140 errors
  fresh connections at low load: 1/150 errors
  NAT expiry logs exist for 30 reused flows

03:20-03:30:
  fresh connection attempts: 95/500 errors
  NAT pool B alloc_fail count delta: 83
  existing connection data success: 99.9%
  new_conn/s increased sharply after retry policy change
~~~

**Tasks:**

1. Model **two coexisting mechanisms** rather than forcing both waves into one cause.
2. Highlight telemetry gaps: 5 reused errors lack expiry events, 12 fresh failures lack matched alloc-fail events, and peer/route/backend confounders.
3. Specify client connection telemetry and NAT tuple matching needed to close gaps.
4. Propose owner-led **reviews** of client pool idle eviction/heartbeats, retry budgets, and NAT capacity—never unauthorized global timer edits.
5. Format the report per Section 21 covering before/after failure rates, NAT `alloc_fail`, latency, churn, security invariants, and cleanup.

**Pass bar:** Separates verified claims from hypotheses, records tuples/NAT IDs/windows/denominators/rollback, and never demands live load tests for "proof."

### 18.1. Practical Grading Rubric

| Criterion | Unacceptable | Passing |
| --- | --- | --- |
| Identity | Vague "HTTP timeout" | Request/attempt/connection, IP/family/tuple/zone/UTC |
| Layering | Blames NAT for every timeout | Separates DNS/pool/connect/TLS/HTTP + reuse |
| Evidence | Single `curl` or chart screenshot | NAT logs, hook-accurate PCAP, pool/peer telemetry |
| Idle analysis | Assumes reuse without proof | Records `conn_id`, idle gap, last I/O, FIN/RST/expiry |
| SNAT math | Cites 64K and raw HTTP RPS | Fresh-flow denominator, per-pool/per-dst `alloc_fail` |
| Modeling | Sums request and connection counts | Accurate model bounds, assumptions, caveats |
| Safety | Flushes conntrack / runs peak load tests | Passive first, bounded lab probes, owner/rollback |
| Reporting | Overclaims certainty | Competing hypotheses, falsifiers, explicit `UNKNOWN`s |

## 19. Thirty Pitfalls in Idle / SNAT Troubleshooting

1. **One `curl 200` proves the network is healthy.** Intermittent faults depend on socket age, flow hash, NAT pool, and timing.
2. **Failed after 10 min idle → NAT expired.** LBs, backends, and client pools have independent timers.
3. **`Connection reset` = SNAT port exhaustion.** RST comes from peers, LBs, or middleboxes on already-established connections.
4. **`ConnectTimeout` = SNAT exhaustion.** SYN drops, return routing, ACLs, listeners, or backend stalls mimic it.
5. **No fresh SYN = firewall drop.** Reused sockets and pool-acquire stalls emit zero SYNs.
6. **TCP keepalive equals HTTP keep-alive.** Distinct layers and reset behaviors.
7. **Enabling TCP keepalive preserves every NAT mapping.** Middleboxes, OS defaults, and TLS proxies vary.
8. **All cloud NAT idle timers share identical defaults.** Timers vary by provider, tier, and config.
9. **Inferring NAT occupancy from HTTP RPS.** Persistent pools carry massive RPS over tiny socket counts.
10. **Applying 65,536 universally to every public IP.** Reservations, port blocks, EIM/reuse, and quotas change capacity.
11. **Equating state-table capacity with free SNAT ports.** Conntrack memory and port-block allocation differ.
12. **Reading host `nf_conntrack_count` to judge cloud NAT exhaustion.** Wrong state owner.
13. **Calling `TIME_WAIT` an outage by itself.** Check local ephemeral availability, churn, and error traces.
14. **Confusing `EADDRNOTAVAIL` with NAT exhaustion.** Local socket bind pressure occurs pre-network.
15. **Ignoring HTTP client connection pools.** Pool starvation times out calls before sockets open.
16. **Reading final HTTP 200 and skipping retries.** Hidden retries drive churn and tail spikes.
17. **Using server access logs as the NAT failure denominator.** NAT-dropped connects never reach server logs.
18. **Equating local source port with translated NAT port.** SNAT/PAT rewrites ports.
19. **Assuming one public egress IP equals one NAT box.** Shared pools and HA members complicate routing.
20. **Omitting IP family and selected destination IP.** IPv6 skips SNAT44; multi-A targets split paths.
21. **`curl -4` passing proves NAT is fine.** It swaps IP family and routing path.
22. **Testing HTTPS by raw IP without preserving SNI.** Causes misleading cert/SAN mismatches.
23. **Adding `curl -k` and calling TLS "fixed."** Validation bypass hides real errors.
24. **Ignoring proxy/sidecar egress legs.** NAT may sit on proxy→origin rather than client→origin.
25. **Calling Wireshark `tcp.analysis.retransmission` certain wire loss.** Subject to capture drops, reordering, and offloads.
26. **Calling `tcpdump` kernel drops router drops.** Capture subsystem loss ≠ path loss.
27. **Comparing cross-host timestamps without clock offsets.** Invalidates arrival-order claims.
28. **Adding public IPs, bumping timeouts, or adding retries without proof.** Masks bugs, widens blast radius, and duplicates writes.
29. **Flushing conntrack or rebooting NAT before gathering evidence.** Destroys forensic state and drops live sessions.
30. **Declaring "resolved" after one quick test.** Verify across full idle boundaries, peak churn, and rollouts.

## 20. Twenty-Five Self-Check Questions With Answers

**Q1.** Why isn't a post-idle failure followed by a passing retry enough to prove NAT idle timeout?

**Answer:** Client pools also hit stale sockets closed by LBs/servers, upstream drains, or NAT expiry. Verify connection IDs, idle duration, TCP FIN/RST/data packets, and matching NAT state logs.

**Q2.** Distinguish HTTP keep-alive, TCP keepalive, and HTTP/2 PING.

**Answer:** HTTP keep-alive reuses persistent connections across HTTP calls; TCP keepalive uses OS/socket probes at L4; HTTP/2 PING is an HTTP/2 control frame subject to server enforcement policies. Never assume one guarantees state survival across every NAT/proxy leg.

**Q3.** When should `ConnectTimeout` point toward SNAT exhaustion over idle timeout?

**Answer:** When failures strike **fresh connections**, fail during SYN/mapping allocation, track rising new-connection rates, and align with NAT allocation failure logs/counters in that exact pool/window.

**Q4.** Client logs a read timeout with zero SYNs captured at request time—what does that suggest?

**Answer:** Either the request reused an established socket (emitting no SYN) or timed out waiting in the client pool prior to connect—check lifecycle phase and TCP data packets instead of assuming SYN drops.

**Q5.** How does silent NAT expiry differ from a backend FIN?

**Answer:** On silent NAT expiry, the middlebox drops its translation without notifying the client, causing retransmissions on the old socket to vanish; a backend/LB FIN sends an observable TCP close packet. Separate via pre/post-NAT captures, server/LB logs, and RST/FIN origins.

**Q6.** Why track `last packet seen` at the NAT rather than only `last HTTP request`?

**Answer:** TCP keepalives, HTTP/2 PINGs, proxy keepalives, or control frames refresh NAT idle state between HTTP requests, making app idle longer than NAT idle.

**Q7.** Does inside port `10.20.4.15:52100` match the outside NAT public port?

**Answer:** Not necessarily—SNAT/PAT commonly translates it (e.g., `203.0.113.6:41000`). Only NAT state/flow logs or outside captures verify translations.

**Q8.** Does one public IPv4 address always support 65,536 connections to one external API?

**Answer:** No—reserved ranges, per-destination quotas, allocation strategies, EIM/reuse policies, hold times, and device hardware determine usable capacity.

**Q9.** Why doesn't high HTTP requests/s automatically exhaust SNAT ports?

**Answer:** Persistent HTTP/1.1 or multiplexed HTTP/2 connections serve high RPS over steady socket counts; SNAT pressure tracks new-flow arrival rate, mapping hold duration, and churn.

**Q10.** With `λ=200` new mappings/s and average hold `W=120` s, what does `L ≈ λW` estimate?

**Answer:** Roughly 24,000 active/held mappings under steady-state assumptions—not literally 24,000 unique public ports, depending on NAT reuse rules.

**Q11.** Does elevated `nf_conntrack_count` on an application host prove cloud NAT exhaustion?

**Answer:** No—local kernel conntrack reflects that host/namespace only, independent of cloud NAT state and SNAT port blocks.

**Q12.** Why can `EADDRNOTAVAIL` happen independently of SNAT?

**Answer:** It signals a client OS failure to bind a local IP:port **prior** to emitting SYNs or requesting NAT translations; inspect local ephemeral port ranges, open sockets, and bind configs.

**Q13.** Does a pool-acquire timeout create a new NAT mapping?

**Answer:** No—if the request expires waiting for a pooled socket without dialing, zero SYN or NAT mapping occurs. Inspect pool max size, waits, leaks, and backend slowness.

**Q14.** Why do server access logs bias SNAT failure denominators?

**Answer:** Flows rejected by NAT never reach the backend server, disappearing from server logs; always measure against client new-connection attempts plus NAT allocation telemetry.

**Q15.** Does `tcpdump` printing `packets dropped by kernel` prove the network dropped packets?

**Answer:** No—that tracks capture-buffer drops inside the collector host's capture subsystem; verify capture scope and dual-vantage traces.

**Q16.** Why can't Wireshark's `tcp.analysis.retransmission` identify NAT or root cause alone?

**Answer:** It is a capture-based heuristic triggered equally by ACK loss, reordering, duplicate mirrors, or capture gaps across many hops—correlate tuples and dual-side captures first.

**Q17.** If the NAT allocation-failure counter stays zero, are all NAT issues ruled out?

**Answer:** No—idle state expirations, asymmetric return paths, ACL denies, or mismatched metric scopes/granularity remain possible. State only that the observed counter did not increment in scope.

**Q18.** Does an HTTP 504 from a proxy prove client→proxy NAT exhaustion?

**Answer:** No—504 signals upstream connect/read timeouts or backend stalls (and any NAT could sit on proxy→backend instead). Trace upstream timings, selected targets, tuples, and request IDs.

**Q19.** Does gRPC `DEADLINE_EXCEEDED` pinpoint a TCP connect fault?

**Answer:** No—it spans pool waits, DNS, TCP/TLS, serialization, backend processing, dependencies, and retries. Inspect per-span traces.

**Q20.** Why does `curl --resolve` sometimes fail to pin the origin IP?

**Answer:** Behind an HTTP CONNECT proxy, the proxy resolves the origin independently of client-side `--resolve`; check proxy route and upstream logs.

**Q21.** What does a valid 600 s idle probe require?

**Answer:** One long-lived pooled client instance capturing `connection_id`, 5-tuple, creation/last-I/O timestamps, and `connection_reused`/SYN proof—not separate `curl` processes.

**Q22.** When can a final HTTP 200 still signify network degradation?

**Answer:** When attempt 1 hit a stale reset or NAT allocation error and retry attempt 2 succeeded—final 200 hides wasted latency and dropped first attempts unless per-attempt logs exist.

**Q23.** Besides port exhaustion, what else breaks a single NAT public egress IP?

**Answer:** Peer allowlist exclusions, routing/FIB skew, HA failover mismatch, per-gateway policies, firewall drops, or destination-specific caps. Separate using NAT success logs, peer logs, and captures.

**Q24.** How do you separate TCP SNAT exhaustion from QUIC UDP idle expiry?

**Answer:** Identify transport protocol and connection identity: QUIC runs over UDP with Connection IDs and NAT UDP timers rather than TCP SYNs/keepalives—check QUIC/edge logs, UDP NAT mappings, and fallback rates.

**Q25.** What conditions justify declaring "root cause is SNAT port exhaustion"?

**Answer:** Confirmed NAT owner/pool/destination scope, **new** client connect failures matched by 5-tuple/time to NAT allocation failures/port pressure, local bind/ACL/return/backend rivals ruled out, and verified controls plus approved before/after metrics. Otherwise report "suspected SNAT exhaustion."

## 21. Audit-Ready Investigation Report Template

~~~text
INCIDENT:
  ID, owner, severity, affected clients/users/services:
  Symptom and exact error classes/cause chains:
  UTC start/end window, time sync/offset uncertainty:
  First seen after which deploy/route/NAT/LB/config event?:
  Impact by node/pod/zone/namespace/IP family:

REQUEST/CLIENT IDENTITY:
  Request and trace IDs (sanitized), retry attempt:
  Client process/runtime/library and pool config:
  Target scheme/hostname/port/method/route template:
  DNS A/AAAA result and actual selected IP/family:
  HTTP/gRPC/QUIC version/proxy/sidecar route:

CONNECTION:
  Client connection ID and original 5-tuple:
  New or reused? created_at, last I/O, idle_duration:
  Client pool max active, idle/pending, acquire wait:
  TCP connect/TLS/read/total timeout configuration:
  SYN/SYN-ACK/RST/FIN/read/write packet evidence:
  Was a new connection attempt created for this request?:

NAT/STATE:
  Egress gateway/NAT resource, owner, subnet/AZ association:
  NAT inside/original tuple, translated outside tuple:
  NAT pool/public IP/destination class, state ID/age:
  Idle mapping timeout, observed expiry event if any:
  Used/available allocation quota or port block metrics:
  Per-flow allocation failure reason (if available):
  Conntrack state/insert-failed counters in correct namespace:
  Return path/ACL/peer logs:

OBSERVABILITY:
  Client log event timestamp and request/attempt:
  NAT logs/events, backend/proxy logs and matched IDs:
  Metrics names, labels, counter resets, scrape interval:
  New connections/s, request/s, state usage, failures/s:
  Trace sampling and per-phase spans:
  PCAP source/interface/filter/snaplen/capture loss/clock:
  Mapping confidence and missing observations:

COMPETING HYPOTHESES:
  H1 Idle reuse mismatch: evidence for/against:
  H2 SNAT allocation exhaustion: evidence for/against:
  H3 Local bind/pool/DNS/route/TLS/backend: for/against:
  Falsifying test and expected result for each:
  Confirmed facts, likely hypothesis, UNKNOWN fields:

CONTROLLED VALIDATION:
  Fresh vs reused trial population, independent flow count:
  Idle gaps and actual socket reuse:
  Low vs peak load, new-flow rate and sampling:
  NAT resource/pool and destination matching:
  Before/after metric windows with denominators:
  Allowed endpoint, rate/time budget, approval:

REMEDIATION / HANDOFF:
  Proposed action, owner, security/availability risks:
  Change ID, canary scope, rollback/stop conditions:
  Before/after TCP/TLS/HTTP/gRPC health and SLO:
  NAT allocation/expired mapping counters and workload trend:
  Monitoring soak window, alert thresholds:
  Diagnostic tools and capture cleanup, evidence retention:
  Approval and incident closure decision:
~~~

### 21.1. Evidence-Calibrated Conclusion Examples

**Simulated dataset:** Between 03:20–03:30 UTC, fresh TCP connections/s rose from ~80 to ~900; NAT pool B recorded 230 allocation failures, 180 of which matched original tuples of client connect timeouts. Existing reused connections kept passing traffic cleanly. Remaining failed flows went unmatched, and DNS/alternate routes weren't fully audited.

**Well-calibrated wording:**

> Strong evidence confirms **SNAT allocation failures in pool B** for the 180 tuple-matched fresh client connection attempts. Rising connection churn coincided with port-pool exhaustion, though the trigger behind churn and the cause of unmatched connect timeouts remain unverified. Next steps: review client connection pooling, retry policies, peer allowlists, and per-destination NAT quotas before altering capacities or timers.

**Unacceptable wording:**

> 10% HTTP timeouts means one in ten NAT ports is broken; raise timeouts and reboot the gateway.

### 21.2. Sample Idle-Timeout Conclusion

**Simulated dataset:** After >600 s idle, requests on pooled connection C1 fail; NAT logs show mapping M1 expired on the exact original tuple 300 s prior to client write. Client PCAP logs retransmitted old TCP data entering NAT inside without exiting outside, while fresh socket C2 passes cleanly. Zero NAT allocation-failure counters increased.

**Valid wording:**

> On flow C1/M1, NAT state expired before the client's reused request; old-connection payload dropped inside NAT rather than forwarding out, whereas fresh socket C2 received a translation and succeeded. This reflects a mismatch between client connection pool retention and NAT state idle duration on this flow—**not** gateway port exhaustion. Evaluate pool idle eviction/keepalive rules and NAT/LB timers with owners across sibling flows before modifying configurations.

### 21.3. Confirmation Levels for Incident Owners

| Level | Meaning | Standard Wording |
| --- | --- | --- |
| Observed | Measured at one point | "Client transmitted TCP data on C1 at..." |
| Correlated | Time/labels align without tuple match | "NAT `alloc_fail` climbed with `new_conn/s`" |
| Flow-matched | Request, 5-tuple, and translation ID match | "Flow F2 logged NAT `allocation_failed`" |
| Mechanism-likely | Multiple independent sources converge | "Strongly consistent with NAT idle expiry" |
| Root-cause verified | Mechanism + controls + falsifiers + owner validation | "Verified via state/capture and controlled before/after" |

Where sampling, clock skew, capture loss, or missing vendor per-flow logs remain, stay at "likely / consistent with" with clear bounds rather than marking "confirmed."

## 22. Safe Remediation, Verification, and Post-Test Cleanup

### 22.1. Do Not Change Configs on Correlation Alone

Evaluate actions below only after confirming mechanism and ownership:

| Proven Diagnosis | Owner-Reviewed Remediation Options | Risks & Trade-Offs |
| --- | --- | --- |
| Client retains pooled sockets past NAT expiry | Evict idle sockets earlier than NAT idle; reconnect cleanly; evaluate TCP/HTTP keepalive where appropriate | More frequent fresh sockets/TLS handshakes raise SNAT churn—measure `new_conn/s` |
| LB/server closes idle before client pool | Sync pool idle eviction/draining; handle FIN/RST and safe stale retries | Preserve reuse without adding duplicate writes or latency |
| SNAT allocation failure from churn | Restore connection reuse, bound new-conn churn/retry storms, review NAT pool/quotas | Over-tight concurrency queues traffic; shifting NAT IPs breaks peer allowlists |
| NAT state-table exhaustion | Fix state leaks/long holds, profile flows, expand table capacity/quotas | Never flush conntrack—drops live customer traffic |
| Client ephemeral port exhaustion | Fix local port ranges, socket lifecycle, FD leaks | Do not throw public NAT IPs at local bind bottlenecks |
| Peer ACL drops public egress IP B | Align allowlists/egress policies with security owner | Never bypass ACLs or reroute without review |
| Asymmetric return path after NAT failover | Fix HA state sync / route symmetry with NetworkOps | Route/hash edits carry broad blast radius |
| gRPC/HTTP/2 upstream idle closes | Tune channel/subchannel `GOAWAY`/keepalive and graceful draining | Over-frequent PINGs trigger server throttling |
| UDP/QUIC state expiry | Review NAT UDP timers, QUIC migration/heartbeats/fallback | Never apply TCP SYN/keepalive logic to QUIC |

Note how poorly validated fixes backfire: slashing client pool max-idle from 15 minutes to 60 seconds prevents stale sockets yet **triggers massive TCP/TLS socket recreation**, worsening SNAT port exhaustion. Measure **both** post-idle failure rates **and** `new_conn/s`, NAT allocation errors, latency, and capacity together.

### 22.2. Disciplined Incident Change Sequence

1. **Preserve evidence:** before-snapshots, request/flow IDs, translated tuples, per-phase errors, NAT counters, and secured PCAPs.
2. **State proven cause and bounds:** separate settled facts from remaining open hypotheses.
3. **Select smallest targeted change:** client pool, retry budget, NAT capacity, LB idle, or peer allowlist—one variable/canary at a time.
4. **Assess blast radius:** zone/subnet/egress IP, HTTP/TLS stack, live sockets, sidecars/backends, quotas, and customer writes.
5. **Define rollback & abort criteria:** explicit error, latency, and allocation-failure triggers, owner, and manual/auto steps.
6. **Deploy under change control:** zero conntrack flushes and zero TLS/firewall bypasses.
7. **Validate both regimes:** quiet after-idle windows *and* peak new-connection bursts matching both mechanisms.
8. **Soak across real intervals:** wait at least past the relevant idle gap and representative load cycles with matched denominators.
9. **Clean up:** halt bounded captures/traces, disable temporary debug logging, archive evidence per retention policy, and revoke temporary privileges.
10. **Hand off:** residual risks, named owner, alert thresholds, rollback readiness, evidence links, and incident summary.

### 22.3. Post-Remediation Verification Matrix

| Measurement | Before Change | After Change | Required Consistency |
| --- | --- | --- | --- |
| Reused post-idle error rate | N errors / N reused trials | Same cohort and idle gaps | Connection ID, path, timing |
| Fresh connect failure rate | N failures / N new attempts | Same NAT pool/dst/zone | Exact fresh-flow denominator |
| NAT port allocation failures/s | Counter deltas on target resource | Matched load windows | Scrape resets, per-pool scope |
| New TCP connections/s | Churn / peak baseline | Post-pool/retry fix | Confirm no new port pressure |
| NAT active / held mappings | State occupancy | Matched interval/load | Provider counter semantics |
| TCP SYN/RST/retransmissions | Flow-matched captures | Targeted verification | Clock sync and capture loss |
| TLS + HTTP/gRPC status | Exact target/protocol/client | Exact SNI/route/deadline | Confirm same path preserved |
| p95/p99 latency & error budget | Accurate histograms | Matched cohort | Never average p95s across Pods |
| Debug surface & cleanup | Captures/logs/tunnels active? | Stopped / retained per policy | Security and retention compliance |

Passing `/health` after cleanup means nothing if production gRPC/HTTP/3 still fails; cutting NAT allocation failures while doubling client pool waits or backend 504s achieves only partial mitigation.

### 22.4. Functional and Security Checks

Run final checks from the exact production network namespace, proxy/sidecar, IP family, DNS resolver, TLS trust/SNI, and HTTP/gRPC path. Run authorized negative security checks ensuring temporary test allowances/tunnels closed cleanly without broad port scanning. Confirm read-only routes/firewall/NAT configs, standard observability pipelines, and GitOps/IaC reconciliation won't re-apply debug overrides.

### 22.5. Capture Teardown and Evidence Preservation

Stop approved captures gracefully, verify file flushes and SHA-256 checksums, and move files into access-controlled retention storage before clearing temp directories—never purge raw PCAPs or NAT flow logs until the incident owner confirms archival. Tear down temporary debug Pods or port-forwards cleanly without harming live workloads, flushing conntrack, or leaving indefinite TLS/debug secrets enabled.

### 22.6. When You Must NOT Declare "Resolved"

- No request→flow→NAT mapping exists behind a "port exhausted" claim.
- Post-idle cohorts still hit stale timeouts even though peak load recovered.
- NAT allocation failures hit zero solely because load shifted elsewhere rather than matching volume.
- Retries mask initial errors while tail latency climbs.
- Any originally impacted egress IP, zone, or destination stays untested.
- Heavy capture loss or clock skew invalidates sequence/timing claims.
- Soak time has not yet crossed the idle threshold or GitOps reconcile cycle.
- Temporary capture/logging/permissions remain active or evidence wasn't archived.

Report **partially mitigated**, **monitoring**, **root cause likely**, or **pending validation** accurately instead of turning dashboards green prematurely.

## 23. Conclusion: Two Distinct Mechanisms, One Evidence-Driven Method

Post-idle failures and SNAT port exhaustion look alike from high-level app metrics yet diverge cleanly when inspecting **connection lifecycles and NAT state**:

- **Idle mismatch:** a **previously working socket** is reused by the client after silence while an LB, server, NAT, or firewall dropped or forgot its state. Track **connection age, last I/O, `reused=true`, FIN/RST/retransmissions, and state expirations**.
- **SNAT exhaustion:** the NAT gateway cannot allocate mappings for **fresh flows** under port-block, state-table, or quota pressure. Track **new connections/s, pre/post-NAT tuples, allocation-failure reasons, per-pool/egress/destination usage, and fresh vs reused controls**.
- **Impersonators:** client ephemeral port exhaustion, FD limits, pool starvation, DNS/IP-family/route mismatches, peer ACLs, LB/backend queues, TLS validation faults, and HTTP/gRPC/QUIC timers—rule each out at the **exact phase and network leg**.

### 23.1. Six Anchoring Questions

1. **Which attempt failed?** Do logical request, retry index, and connection ID match?
2. **New or reused socket?** Did a fresh SYN emit, reuse an old socket, or stall in the pool pre-connect?
3. **Post-idle or peak churn?** Does failure stratify by idle gap or new-connection rate?
4. **Did you inspect the real NAT?** Do inside tuple, outside tuple, state owner, and expiry/alloc-fail logs match?
5. **Do independent sources agree?** Do client logs, NAT telemetry, peer/LB traces, and dual captures share identity and aligned clocks?
6. **What is the safest change and validation?** Named owner, narrow blast radius, rollback, fresh/reused and peak/idle checks, and full cleanup?

### 23.2. Sample Summary Statement

> "Intermittent failures split into two cohorts: post-idle calls on reused connections and peak-hour connect attempts allocating fresh NAT mappings. Verified flows matched either NAT state expiration or pool allocation failure by original tuple and timestamp; unmatched calls remain `UNKNOWN` pending peer captures and logs. Remediation proceeds only after measuring post-idle stale failures, new-connection churn, NAT allocations, and HTTP/TLS success concurrently."

**Final takeaway:** To pinpoint intermittent failures from idle timeouts or SNAT port exhaustion, measure **socket age/reuse vs fresh allocation, NAT mapping survival/capacity, exact packet boundaries, and failing request phase**, then prove every claim across logs, metrics, traces, and captures before changing configuration.
