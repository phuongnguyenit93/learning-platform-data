# Identifying a Single Unstable ECMP, NAT, or Backend Branch

## 1. Problem Statement: Same API, Sometimes Succeeds and Sometimes Fails

An ordering service calls `https://api.example.com/v1/orders`. Over 15 minutes, roughly 8–12% of requests time out while most others finish quickly with HTTP 200. An operator runs `curl` once from a laptop and it succeeds; retrying three times from a server also succeeds. Monitoring shows p95 latency spiking while DNS shows no widespread errors. One engineer suggests raising all client timeouts, another wants to restart all backends, and another blames the ISP link.

This is **branch-localized intermittent failure**: a subset of connections or requests lands on an unstable network path, NAT device, or backend, while other branches continue serving normally. Testing only a single connection can keep landing on a healthy branch and fail to reproduce the error; conversely, sending many requests over **one** persistent TCP keep-alive connection can get pinned to a bad branch and falsely make the entire system look broken.

This lesson belongs to the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module. Its goal is to practice the workflow from **symptom → blast radius → DNS, IP, routing, TCP, TLS, HTTP → correlating logs, metrics, and packets**, isolating the cause instead of altering configuration by guesswork.

### 1.1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why ECMP, NAT, load balancers, and client connection pools produce "some succeed, some fail" patterns.
2. Distinguish **flow-level**, **connection-level**, **request-level**, **client/zone-level**, and **time-window-level** intermittency.
3. Map 5-tuples before and after SNAT, DNAT, proxies, and backend selection; never confuse a logical request with a TCP connection.
4. Understand ECMP hashing, source ports, IP families, flow stickiness, route churn, return-path symmetry, and traceroute limitations.
5. Inspect conntrack/NAT tables, port allocation, session state, TCP resets/timeouts, and per-egress-IP behavior.
6. Compare backends by instance, version, zone, health checks, sticky sessions, weighted routing, canaries, and upstream attempt logs.
7. Design controlled checks across **multiple independent flows**, computing error rates with uncertainty instead of extrapolating from a few `curl` runs.
8. Use read-only commands, bounded captures, and logs/counters to isolate the failing branch; write an evidence-backed report with safe verification steps.

### 1.2. Core Principle

> **A single success does not refute an intermittent failure.** An error rate around `1/n` may suggest one bad branch out of `n`, yet **does not prove** there are exactly `n` branches: traffic weights, uneven hashing, retries, connection reuse, NAT pools, and time variation can produce the exact same percentage.

Addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32`, and hostname `api.example.com` below are documentation examples only. Never capture or connect to unauthorized systems; keep every probe bounded in duration, rate, and scope.

## 2. Where Can the Failing Branch Sit?

### 2.1. Overall Model

~~~text
                           DNS A/AAAA
Client / service ────────────────────────────────────────────┐
   |                                                         |
   | TCP/UDP flow                                             |
   v                                                         v
Client gateway/route                                      VIP/hostname
   |
   +-- ECMP hash ── path A ── router/uplink A (healthy) ──┐
   |                                                      |
   +-- ECMP hash ── path B ── router/uplink B (loss) ─────┤
                                                          v
                                              NAT / firewall / egress
                                                 |           |
                                            SNAT IP-1     SNAT IP-2
                                                 |           |
                                                 +-----------+
                                                         |
                                                         v
                                               L4/L7 load balancer
                                                  |    |     |
                                                  v    v     v
                                               pod-1 pod-2 pod-3
                                               good  bad   good
~~~

This diagram illustrates possible distribution layers; it **does not** assert every system chains components in this exact order. ECMP can exist at multiple hops; NAT can sit before or after ECMP; an L4 LB may use DNAT/DSR while an L7 LB typically opens a separate upstream connection. A single request can traverse multiple branching points simultaneously.

### 2.2. Three Main "One Bad Branch" Types

| Scope | Typical Mechanism | Common Footprint | Needs Verification |
| --- | --- | --- | --- |
| **ECMP / network path** | Hashes some flows onto a failing next-hop/uplink, lower MTU, ACL, or asymmetric route | Same destination yet certain 5-tuples repeat SYNs/drop packets or show different latency | Real next-hop/route hash, per-link counters, two-sided captures |
| **NAT / stateful firewall** | One egress IP, port block, conntrack shard, failover node, or state fails | Errors tied to public source IP/port, NAT allocation failures, conntrack invalid/drop | NAT mappings, connection/state tables, drop/port metrics |
| **Backend / LB** | Unhealthy endpoint stays in pool, buggy canary, sticky session, or bad retry | Errors tied to backend ID/zone/version; proxy emits 502/503/504; one Pod logs errors | Per-backend health/status/timing, routes/weights/affinity, safe direct probe |

These types can overlap. For instance, a backend may fail only when receiving traffic via **one** NAT path, or one AZ may lose return routing while the LB still marks endpoints healthy.

### 2.3. Which Unit Defines the "Branch"?

| Observation Unit | Can Change on Each Trial? | Example |
| --- | --- | --- |
| DNS resolution | A/AAAA address, cache, CDN steering | IP A succeeds, IP B fails |
| TCP/UDP flow | Source IP/port, dest IP/port, protocol, ECMP hash | TCP port 52001 takes path A, 52002 takes path B |
| NAT mapping | Translated source IP/port or destination | Same internal client assigned different egress IPs |
| TCP connection | Connection pool, reuse, idle timeout | Old connection resets, fresh connection OK |
| HTTP/2 / gRPC stream | Multiple requests over one TCP connection | One stream/backend route fails without a new SYN |
| HTTP request | L7 routing, cookies, headers, canary, retry attempts | Request header X routes to canary backend |
| Client/pod/zone | Node, subnet, route table, mesh config | Only Pods on `node-7` time out |
| Time | Failover, route churn, rollout, saturation | All errors cluster in 30s during BGP convergence |

Without locking the **unit of trial**, you cannot compute a trustworthy error rate. 100 requests over one TCP connection are not 100 independent observations for ECMP hashing—yet they can be 100 distinct trials for an L7 per-request backend selector.

## 3. ECMP: Mechanisms and What Must Not Be Assumed

### 3.1. What Is ECMP?

**Equal-Cost Multi-Path (ECMP)** lets a routing device select among multiple equal-cost next-hops toward the same destination prefix. To limit packet reordering, most routers hash **per flow** so packets of the same flow stay on one next-hop. Hash inputs can include source/destination IP, protocol, TCP/UDP ports, IPv6 flow label, or encapsulation headers, depending on platform and config.

~~~text
5-tuple: (src IP, src port, dst IP, dst port, protocol)
                           |
                           v
                    hash / hash policy
                           |
               +-----------+-----------+
               |                       |
          next-hop A               next-hop B
          90% packet OK            packet loss / MTU issue
~~~

This depicts *flow splitting*, not a guarantee of an exact 50/50 split or full 5-tuple hashing. Platforms vary: L3-only hashes, weighted UCMP, per-packet balancing, flowlet switching, or resilient hashing. Always inspect the **specific device** and its state during the incident.

### 3.2. Why Can Changing the Source Port Switch Paths?

Two new TCP connections with identical source/destination IPs and different source ports form two 5-tuples. If the hash includes L4 ports, they can pick different next-hops. That explains:

~~~text
192.0.2.10:51001 -> 198.51.100.20:443   => path A => OK
192.0.2.10:51002 -> 198.51.100.20:443   => path B => timeout
192.0.2.10:51003 -> 198.51.100.20:443   => path A => OK
~~~

These mappings are hypothetical; changing source ports will not change paths if hashing is IP-only, or if NAT rewrites ports downstream. When outcomes depend on source port, it **suggests flow-based branching**, though not solely ECMP: L4 LBs and NAT port allocators also branch on port/hash.

### 3.3. NAT Changes Hash Inputs

Suppose internal client `10.20.0.15:51001` gets SNATed to `203.0.113.5:42001`. ECMP **after** NAT hashes on the translated tuple; ECMP **before** NAT hashes on the internal tuple. Over a tunnel, underlay ECMP may hash on **outer IP/UDP ports** instead of the inner flow. When tracing paths, mark **every NAT/encapsulation boundary**; never use the client's local source port to guess which next-hop a router behind SNAT picked.

### 3.4. How Does a Single Bad Next-Hop Manifest?

Common patterns:

- **SYN timeout:** one next-hop/ACL drops SYN or SYN-ACK in one direction.
- **TCP connect OK, large transfers time out:** MTU/PMTUD black hole, link errors, policing, or fragmentation issues on branch B.
- **Only UDP/QUIC fails:** UDP hash/policy differs from TCP, UDP timeouts/state, or tunnel MTU.
- **Stable flow breaks during route change:** rehash after link failover, BGP/OSPF convergence, or stateful firewall return-path shift.
- **One AZ/subnet fails:** ECMP applied at a different router, source-IP hashing, or zone-bound route/policy.

### 3.5. Trap: "ECMP Splits Per Request"

ECMP typically hashes **per flow**. Sending 100 HTTP/2 requests over one TCP connection keeps all 100 on the same ECMP branch. Conversely, an L7 HTTP gateway can distribute individual requests across different backends even while the client keeps one connection. Seeing 25% HTTP errors does not prove "1 of 4 ECMP next-hops" until you map request → connection → path.

### 3.6. Traceroute Can Mislead

Traditional traceroute varies destination port, source port, or sequence across probes; when ECMP hashes on those fields, consecutive TTL hops can take **different branches**, stitching together a composite "path" no real flow ever traversed. Paris-traceroute-style probing keeps hash-relevant fields steady to trace one flow better, yet still cannot guarantee matching every device's exact hash inputs. ICMP TTL-exceeded replies can also be rate-limited, filtered, or control-plane generated, failing to reflect data-plane loss.

**Never conclude a hop is dropping traffic** just because `traceroute`/`mtr` shows `* * *` on an intermediate hop while later hops and the destination reply normally. Cross-check end-to-end loss, interface counters, two-sided captures, or flow-aware telemetry.

## 4. NAT and Stateful Firewalls: Failures Inside Mapping Tables

### 4.1. SNAT and DNAT Alter the Tuple

~~~text
Inside client:
  10.20.0.15:51001 -> 198.51.100.20:443/TCP
                       |
                       v
SNAT firewall/egress:
  203.0.113.5:42001 -> 198.51.100.20:443/TCP
                       |
                       v
Outside server sees:
  203.0.113.5:42001 -> 198.51.100.20:443/TCP
~~~

NAT must maintain mapping/connection state to translate replies back to the client. Inside and outside `source port` can differ, and the public source IP may come from an **SNAT pool**. When multiple NAT devices/paths participate, return packets can land on a device lacking state for that flow and drop.

**DNAT** rewrites destination VIP/port to a backend; a **full-proxy LB** terminates the connection and opens a new one—do not treat it as plain DNAT. Firewalls also use conntrack/state even without NAT.

### 4.2. Why Can Only One NAT Node or IP Fail?

| Category | Possible Phenomenon | Clues |
| --- | --- | --- |
| One bad IP in egress pool | Peer allowlist/geo/ACL blocks only public IP B | Failures tied to `translated.src_ip=B` |
| Port allocation | NAT port block/capacity or port exhaustion | Allocation failures, per-pool utilization, conntrack errors |
| State table | Conntrack table full, stale state, or overly short timeout | `insert_failed`/`drop` counters, state lookup logs |
| Asymmetric path | SYN exits NAT-A, SYN-ACK returns to NAT-B lacking state | Client SYN retransmissions; NAT-B invalid/no-state drops |
| Firewall policy | Rules differ by zone/interface/translated tuple | Policy/rule hit counters, drop logs with exact tuple |
| Session timeout | TCP/UDP idle mapping evicted before client closes | Reset/timeout after idle, retransmissions |
| NAT failover | Mappings not replicated or lost during active node switch | Error cluster at failover time, state-sync metrics |

Conntrack capacity and NAT port allocation are related yet **not identical**. High `nf_conntrack_count` does not prove NAT is out of ports; the path might not even use Linux conntrack or might use a dedicated NAT appliance. Similarly, `conntrack -L` shows state only in **that specific network namespace/host**, not inside an external cloud NAT gateway.

### 4.3. Port Reuse and Per-Destination Limits

NAT can reuse the same translated source port concurrently across different flows **if the rest of the external tuple differs and the implementation allows it**; never calculate capacity mechanically as 65,536 ports × IP count. Usable ports depend on reserved ranges, port-block allocation policies, connection tracking, peer tuples, TCP `TIME_WAIT`/state hold timers, and per-destination limits. When suspecting SNAT exhaustion, inspect **allocation failure counters on the exact NAT device/pool** and mapped source IP/port—not just `ss -s` on the app host.

### 4.4. NAT Gateways and DNS

A client can resolve multiple IPs where different destinations receive different NAT mappings/egress IPs; backends/CDNs may also allowlist by egress IP. Record:

~~~text
hostname -> resolved A/AAAA -> selected destination IP
inside source IP:port
translated source IP:port
NAT device ID / zone / time
backend / peer response status
~~~

Checking your public IP via a generic "what is my IP" website does not guarantee production API requests follow the same NAT path (proxies, policy routes, dual-stack, or per-destination hashing may differ).

## 5. Backends and Load Balancing: One Unstable Endpoint

### 5.1. Good/Bad Pools and LB Layers

~~~text
Client connection -> L4 LB (flow choice) -> backend-1, -2 or -3

Client HTTP/2 -> L7 gateway
               |
               +-- HTTP request A -> backend-1
               +-- HTTP request B -> backend-2
               +-- HTTP request C -> backend-3
~~~

L4 load balancers typically distribute per connection/flow; L7 gateways can pick an upstream per request, route, header, cookie, or sticky policy. L7 proxies also maintain **upstream connection pools**, so many downstream requests share a backend TCP socket. Never infer backend routing from client TCP SYN counts.

### 5.2. Why Can a Health Check Report Healthy While Requests Fail?

Health probes often run a simple `GET /healthz`, skipping the real database, auth, write paths, TLS/mTLS policies, gRPC methods, or regional data. A backend can:

- Return 200 on `/healthz` yet 500 on `/v1/orders`.
- Have broken cert/trust/mTLS after a rollout, failing gateway→backend TLS.
- Listen cleanly on the health port while the app port fails.
- Suffer DB pool exhaustion, GC pauses, CPU throttling, memory pressure, or FD exhaustion.
- Be draining/terminating or flipping readiness while LB membership caches lag.
- Fail only when a specific sticky session/hash key hits a broken shard.

A "healthy" health check confirms only **that probe's criteria** in that window—not every business endpoint.

### 5.3. A 25% Error Rate Does Not Prove One of Four Backends Is Bad

If a pool has four equally weighted backends, evenly balanced traffic, and **each request picks a backend independently**, one completely dead backend yields ~25% errors. However:

- Weights might be 60/20/10/10 or a 5% canary split.
- The LB might use least-connections, consistent hashing, affinity, or locality routing.
- Client retries can hide first-attempt errors, lowering the client-visible error rate.
- A backend may fail only for one route, payload, or session.
- Connection-level stickiness makes consecutive requests non-independent.
- DNS or NAT branching can equally produce 25%.

Therefore group by **backend ID on *each upstream attempt*** rather than guessing from aggregate percentages.

### 5.4. Useful Upstream Log Fields

| Field | Used to Identify |
| --- | --- |
| Request/trace ID, attempt number | Same logical request across retries |
| Downstream local/remote tuple | Client→LB branch |
| Upstream IP:port, backend/pod ID, zone, version | Which backend was selected |
| Upstream connect/handshake/header/response timings | Whether failure was connect, TLS, or processing |
| Upstream status/error reason | Backend-returned error vs. gateway-generated |
| **Redacted/hashed** LB policy/route/weight/stickiness key | Why that branch was chosen |
| Health status and membership change timestamp | Whether the backend was active in pool |

Never log raw cookies/session IDs, tokens, or unredacted PII sticky keys. When retries occur, keep **every** attempt; a final HTTP 200 after retry still hides a 502/timeout on backend A.

## 6. Starting Diagnosis from Flow Identity, Time, and Failure Phase

### 6.1. A Minimal Evidence Line

~~~text
UTC timestamp                  2026-12-08T03:10:15.240Z
client/pod/node/zone           checkout-7f9 / node-3 / zone-b
request/trace ID               diag-req-0017 / trace-... (redacted)
target                         https://api.example.com:443/v1/orders
DNS answer / chosen IP         198.51.100.20 / IPv4
inside 5-tuple                 10.20.0.15:52117 -> 198.51.100.20:443 TCP
proxy / service mesh           direct / sidecar ID if present
translated source              203.0.113.5:42117 (from NAT state)
ECMP next-hop                  unknown (not inferred from port alone)
LB downstream / upstream       connection ID, attempt ID, backend-2
backend/pod/version            backend-2, zone-c, release-42
phase and error                TCP connect timeout, elapsed=3000 ms
captured SYN/SYN-ACK/RST       SYN retransmissions, no SYN-ACK at client
time/clock quality             UTC; offsets and ± uncertainty
~~~

All values above are **simulated**. Not every environment exposes every field; mark `UNKNOWN` instead of guessing. Correlating a client's source port with a post-NAT public port requires **NAT device logs/state** or two-sided captures; `curl` printing a local port does not prove the translated port.

### 6.2. TCP 5-Tuples, UDP Flows, and Request IDs

A TCP connection is normally identified by source IP, source port, destination IP, destination port, and TCP protocol. UDP lacks TCP connection handshakes; middleboxes track pseudo-flows by tuple and timeout. QUIC uses Connection IDs and supports migration—so a UDP 5-tuple alone may not span a full QUIC connection's life.

One TCP connection can carry sequential HTTP/1.1 requests or multiplexed HTTP/2 streams; one HTTP request can span multiple connections via retries, redirects, proxies, or failover. Hence:

- **When investigating ECMP:** compare flows/hashes and next-hops, often needing post-NAT/post-encap tuples.
- **When investigating NAT:** compare NAT translations, public IP/ports, devices, state transitions, and flow lifetimes.
- **When investigating backends:** compare **upstream attempts** and selected backends, not just client sockets.
- **When investigating HTTP/gRPC:** compare requests/RPCs, retries, streams, and response statuses.

### 6.3. Identifying the Failure Phase

~~~text
resolve DNS
    |
choose A/AAAA / route / proxy
    |
TCP SYN -> handshake         (or UDP/QUIC handshake)
    |
TLS handshake / ALPN / SNI
    |
HTTP request submitted
    |
LB chooses upstream / NAT state / backend
    |
server process / dependency / response
    |
HTTP/gRPC result or timeout
~~~

| Primary Signal | Priority Question | How a Single Branch Can Look |
| --- | --- | --- |
| `UnknownHostException` or DNS timeout | Resolver, cache, A/AAAA, and namespace | Only DNS resolver/zone/path B fails |
| Unanswered TCP SYN | Source/dest tuple, path/NAT/LB, return route | One ECMP hop / NAT shard / drop policy |
| SYN→RST / refused | Who sent RST? Listener up? Proxy/LB reset? | One backend not listening, one path rejecting |
| TCP OK, TLS fails | SNI/CA/trust/cipher/mTLS/ALPN | One backend/cert chain or termination node wrong |
| TLS OK, HTTP 502/503/504 | LB upstream status/timings, backend/pool | One backend slow / health mismatch |
| TCP established, read timeout | Socket reuse, flow control, server queue | One upstream/backend slow; NAT state expired |
| Fails only on HTTP/2/QUIC/gRPC | Multiplexing, ALPN, UDP path, retries/deadlines | One protocol path differs from TCP health check |

**Phase separation prevents fixing the wrong layer:** raising TCP connect timeout won't fix a bad TLS cert; editing DNS won't fix a backend whose `/healthz` passes while its business route returns 500; restarting JVMs won't prove NAT state is healthy.

### 6.4. Group Error Rates Instead of Summing Everything

Where logs/metrics exist, group by:

~~~text
client zone/node/pod
destination resolved IP / IP family
protocol TCP / UDP-QUIC / HTTP version
inside source IP / translated public IP
proxy/egress gateway/NAT device
LB listener/route/backend ID/backend version
time bucket (minute/second depending on resolution)
connection new/reused; attempt number
error phase/status
~~~

Never put raw `trace_id`, request IDs, full URLs, or ephemeral ports into metric labels due to cardinality and privacy. Keep granular fields in **logs or incident tables**, using bounded labels like zone, route template, status class, backend pool, and device in metrics.

### 6.5. Timestamps Must Be Comparable Across Machines

Client, NAT gateway, LB, and backend clocks can drift. Record UTC, timezone/offset, and uncertainty; distinguish **event timestamps** from log ingestion/index times. If the client clock is +300 ms fast and the backend is −200 ms slow, logs can appear as "backend replied before client sent." Never assert millisecond ordering when clock uncertainty exceeds the delta.

Curl's `time_connect`/`time_appconnect`/`time_starttransfer` measure phases at **a single vantage point**, yet can still be skewed by proxies, DNS caches, socket reuse, or redirects; never estimate one-way network latency by subtracting two unsynchronized host timestamps.

## 7. Preflight: Read State Before Trying Changes

### 7.1. Gather Deploy, Route, and Incident Context

Define an explicit incident window:

~~~text
2026-12-08T03:00:00Z .. 2026-12-08T03:15:00Z
Symptom: ~10% new TCP connects to api.example.com:443 timeout
Population: pods in zone-b? all zones? only one destination IP?
First seen: after route update? backend rollout? NAT failover?
Controls: working clients/pods in same time window
Unknown: actual ECMP next-hop, translated egress IP
~~~

Separate true event timestamps from when dashboards ingested logs. A clean test after failover self-healed does not refute the earlier outage. Collect change timelines (routing, firewalls, NAT, LB membership, health checks, deployments) without **assuming causality solely from proximity**.

### 7.2. Linux: OS, Interfaces, Routes, and TCP Sockets

~~~bash
# Read-only commands; run inside the exact authorized host/network namespace.
date --iso-8601=seconds
ip -br address
ip -s link show
ip route show
ip -6 route show
ip rule show

# Local route lookup to current destination; does not reflect remote ECMP hops.
ip route get 198.51.100.20

# TCP summary; socket visibility may vary by privilege/namespace.
ss -s
ss -tnpi 'dport = :443'
~~~

`ip route get` returns the **local kernel's** next-hop choice for those parameters, not which branch a downstream ECMP router picked. To match source IP, table, fwmark, or ports, use selectors supported by your `iproute2` version and policy routing; simple lookups do not fully model app sockets, NAT, service meshes, or PBR.

### 7.3. Linux: DNS and Actual Destination

~~~bash
# Check OS/NSS name resolution: may differ from Java/Netty DNS caches.
getent ahosts api.example.com

# If dig is present, check A and AAAA; output reflects test time only.
dig api.example.com A
dig api.example.com AAAA

cat /etc/resolv.conf
~~~

If a hostname has multiple A/AAAA records and only one target fails, it may be **DNS/CDN address selection** rather than ECMP behind a single IP. Account for Happy Eyeballs, IPv4/IPv6, TTL, and client DNS caches. Running `dig` outside a Pod does not prove which IP production requests dialed.

### 7.4. Kubernetes: Pods, Nodes, EndpointSlices, and LB Population

~~~bash
# Read objects only within authorized namespaces.
kubectl get pods -n demo -o wide
kubectl get service -n demo -o wide
kubectl get endpointslice -n demo \
  -l kubernetes.io/service-name=api-service -o wide

# Inspect a relevant pod/sidecar; replace with real name.
kubectl describe pod -n demo api-pod-1
~~~

Example namespace/service/pod names do not exist by default. `EndpointSlice` shows control-plane endpoints and conditions; it does not prove client traffic picked that backend or that all app routes work. Service selection depends on kube-proxy/eBPF dataplanes, topology hints, client routing, ingress controllers, and service meshes—**never** assume a Service always round-robins per request. Know the active dataplane to interpret backend selection accurately.

### 7.5. Windows: Reading Socket, Route, and NIC Statistics

~~~powershell
Get-Date -Format o
Get-NetAdapter | Format-Table Name, Status, LinkSpeed
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
Get-NetAdapterStatistics | Format-Table Name, ReceivedBytes, OutboundBytes
~~~

Drivers/platforms expose varying counters. Windows `pktmon` supports packet/drop tracking in certain builds/components, yet is not a hardware tap on a remote router. Socket snapshots also miss short-lived connections that already timed out.

### 7.6. Obtain Permissions at the Right System Layer

App owners can read app logs yet not cloud NAT tables; network owners see ECMP routes/counters yet not user payloads; SREs see LB backend health yet lack client TLS truststores. Identify the right owners and exact evidence needed—**never escalate read/write privileges on your own** or dump unrelated system configs.

## 8. Safe Sampling: Multiple Connections, Multiple Requests, Zero Added Outage

### 8.1. Controlled GET Probe Pattern with Curl

~~~bash
# For labs or owner-approved read-only health endpoints.
# Each new curl invocation typically opens a fresh client TCP connection.
# Bounded to 20 iterations spaced 1s apart; no credentials included.
for i in $(seq 1 20); do
  printf 'trial=%02d ts=%s ' "$i" "$(date -u +%FT%TZ)"
  curl --http1.1 -sS --output /dev/null \
    --connect-timeout 2 --max-time 8 \
    --write-out 'http=%{http_code} remote=%{remote_ip} local=%{local_ip} local_port=%{local_port} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
    'https://api.example.com/health'
  printf 'curl_exit=%d\n' "$?"
  sleep 1
done
~~~

`--write-out` variables vary across curl versions; verify with `curl --version` and `curl --help all`, especially `local_port`. `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from transfer start**, not four standalone durations; `time_appconnect` is also affected by `CONNECT` proxies if present. A `curl` call can succeed at TCP yet return HTTP 503: separate **exit code**, **HTTP status**, **connect time**, **TTFB**, and **server/proxy logs**. Never assume `curl_exit=0` means HTTP 2xx; without `--fail`, curl returns 0 on HTTP 4xx/5xx. When connect fails, timing and remote-IP fields may be empty or zero.

### 8.2. Why 20 Curl Runs Are Still Insufficient to Conclude

- Each curl process opens a fresh client connection, yet an HTTP proxy or sidecar can **reuse upstream connections**, failing to create 20 independent upstream flows.
- ECMP hashing may use **source IP only** without ports, so 20 source ports from one Pod hit the exact same next-hop.
- Spacing tests 1 second apart introduces time dependence if route churn occurs within 20 seconds.
- `GET /health` may skip the failing database, auth, or business route.
- Backends with cookie/source-IP affinity can pin fresh curls to the same backend.
- 20 runs can easily miss a rare bad branch. Never say "errors are gone" from insufficient samples.

### 8.3. Two Distinct Experimental Axes

**Flow-hash axis:** hold hostname, destination IP/family, source host/zone, protocol, and request semantics constant; open a bounded set of new TCP connections with distinct source ports, recording local ports and translated source ports if NAT logs exist. **Backend-selection axis:** hold client path, route/method, and session/affinity constant while using permitted backend-selection telemetry, recording upstream addresses per attempt.

Changing both axes at once (e.g., moving source nodes while switching HTTP/2 to HTTP/1.1) makes it impossible to tell which change drove the difference. A valid experiment **varies one factor at a time**, includes a control, and tracks exact identities.

### 8.4. Testing Pinned IPs While Preserving Hostname and TLS SNI

~~~bash
# Compare two A records when DNS returns multiple addresses.
# Keep URL hostname, Host header, and TLS SNI intact via --resolve.
curl --resolve api.example.com:443:198.51.100.20 \
  --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w '%{http_code} %{remote_ip} %{time_total}\n' \
  https://api.example.com/health

curl --resolve api.example.com:443:203.0.113.30 \
  --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w '%{http_code} %{remote_ip} %{time_total}\n' \
  https://api.example.com/health
~~~

This tests two **destination IPs** with real TLS/HTTP hostname checks, though it still differs from Java DNS caching and pooling. If traffic uses an **HTTP proxy**, the proxy may resolve the origin itself so `--resolve` doesn't pin the origin leg; verify actual peers and logs. Both examples use documentation IP ranges and are not for live Internet execution.

### 8.5. Do Not Accidentally Alter the Layer Under Test

`curl -4`/`-6` alters IP family, `--http1.1` alters application protocol, `--resolve` alters DNS target, `--interface` alters local source/NIC, `-H 'Connection: close'` alters HTTP/1.1 reuse, and `--local-port` alters source port ranges (and can fail on busy ports or OS settings). Every flag **is an intervention**, not transparent—document it. Never disable certificate checks with `-k`, spoof auth/sessions, or send side-effecting requests just to increase sample count.

## 9. Quantifying Rare Errors: Statistics on the Right Branching Unit

### 9.1. Simple Probability Model

Assume each **new, independent flow** hits a bad branch with probability `p` and always fails there. The probability of **seeing zero failures** across `n` flows is:

\[
P(\text{miss bad branch in }n\text{ flows})=(1-p)^n.
\]

If `p = 0.05` across 20 **independent flows**, the chance of seeing zero errors is still `0.95^20 ≈ 35.8%`. Thus 20 successes do not rule out a 5% branch failure. To achieve ≥95% chance of catching at least one failure at `p = 0.05`, you need at least:

\[
n \ge \frac{\ln(0.05)}{\ln(0.95)} \approx 58.4
\quad\Longrightarrow\quad n = 59.
\]

This is **model math**, not advice to fire 59 connections at production. Respect owner load budgets and prefer existing production logs/counters when failures are rare.

### 9.2. What Can You Infer from 0 Failures?

Given **0 failures in `n` independent Bernoulli trials with constant failure probability**, the rule-of-three one-sided ~95% upper bound is `p ≲ 3/n` for large `n`. For example, 0/100 does not prove 0% error rate; it remains consistent with small `p` up to roughly ~3%. For small `n` or exact intervals, compute an exact one-sided binomial bound.

**Independence matters:** 100 HTTP requests over one HTTP/2 TCP socket pinned to one ECMP next-hop are not 100 independent ECMP samples. Sticky sessions, time-window bursts, and shared NAT shards sharply reduce effective sample size.

### 9.3. Separating Request Error Rate from Flow Error Rate

| Measurement Design | What 100 Samples Represent | Valid Inference |
| --- | --- | --- |
| 100 GETs over 1 HTTP/2 TCP socket | 100 RPC/HTTP streams, **1** connection | Evaluates L7 per-request routing if backends vary per stream |
| 100 fresh TCP connections from 1 Pod | Up to 100 source ports, 1 source IP | Tests port-based hashing when ECMP/L4 uses ports |
| 10 Pods × 10 flows across 3 zones | Multiple sources/paths with clustering | Isolates node/zone/source differences |
| 100 flows via 1 egress NAT device | Many NAT mappings on 1 NAT shard | Does not test other NAT pool members |
| 100 requests after 1 restart | One software state / time window | Does not test intermittent time-based failover |

Track `n_flows`, `n_connections`, `n_requests`, and `n_upstream_attempts` separately. With retries, one user request can trigger 2–3 upstream attempts, decoupling user-visible success from backend first-attempt failures.

### 9.4. Branch Mixture Model

If branch `j` receives share `w_j` of the **measured unit** with failure probability `p_j`, expected overall failure rate in steady state is:

\[
p_{\mathrm{total}}=\sum_{j=1}^{k}w_jp_j,
\qquad \sum_j w_j=1.
\]

For instance, one NAT egress IP carrying 10% of connections with 100% failure yields ~10% overall failure; **equally**, one backend carrying 20% of traffic with 50% failure yields 10% aggregate failure. Only explicit `egress_ip`, `backend_id`, or equivalent telemetry separates them.

### 9.5. Avoiding Selection Bias in Tests

Probing only from **one idle Pod** misses failing nodes/zones; testing off-peak misses queue/port exhaustion; health GETs skip business routes; testing IPv4 misses IPv6; checking only final HTTP 200 hides failed retries. Stratify across **the actual affected population**, record traffic weights and timestamps, and include controls. Never pad counts by repeating non-independent trials.

## 10. Pinpointing a Failing ECMP Branch with Multi-Point Evidence

### 10.1. Start with Paired Good and Bad Flow Examples

Grab at least one failing flow and one succeeding flow **in the same time window**, matching source/destination/service/protocol as closely as possible:

~~~text
Flow F-good:
  inside 10.20.0.15:53011 -> 198.51.100.20:443/TCP
  NAT translated tuple: known/unknown
  router/next-hop label: link-A (from telemetry, if available)
  SYN RTT / connect time: 22 ms
  result: 200

Flow F-bad:
  inside 10.20.0.15:53012 -> 198.51.100.20:443/TCP
  NAT translated tuple: known/unknown
  router/next-hop label: link-B (from telemetry, if available)
  SYN retransmission count: 3
  result: connect timeout
~~~

If you know only that source ports and outcomes differed, `link-A/link-B` remains **UNKNOWN**—never label it by guesswork. ECMP router forwarding telemetry, per-interface counters, or flow sampling reveal the branch; confirm path selection at the actual routing device.

### 10.2. Reading Local Routes and Configured Next-Hops

~~~bash
# Run on an authorized Linux host/router.
ip route show
ip -6 route show
ip route get 198.51.100.20
ip -s link show

# Multiple 'nexthop via ...' entries may appear if local kernel uses ECMP.
# Do not assume remote ECMP routers share this local table.
~~~

If local Linux routes have multiple next-hops, `ip route get` shows the local choice for those inputs, governed by kernel version and hash policy. Never use local output to count WAN next-hops. For ECMP on routers/switches/cloud fabric, inspect **that device's** route/FIB/ECMP-group and counters or provider telemetry.

### 10.3. TCP Traceroute Helps, Not as Final Proof

~~~bash
# Illustrative only if installed and permitted.
# TTL-limited probes can be ACL'd/rate-limited; silent hops still forward data.
traceroute -T -p 443 api.example.com

# If mtr build supports TCP probes and is permitted:
mtr --report --report-cycles 10 --tcp --port 443 api.example.com
~~~

Exact flags vary by `traceroute`/`mtr` build; check `--help` first. Classic traceroute shifts tuples per probe, diverging across ECMP paths. For **flow-consistent** checks, use Paris-traceroute-style or flow-aware tools where available with fixed hash fields, noting control-plane TTL replies still differ from data-plane forwarding. Missing TTL-exceeded replies often reflect router control-plane rate limits, **not** data-plane drops.

### 10.4. Capturing Packets at Both Ends of a Suspect Boundary

~~~bash
# Authorized Linux example: headers only, bounded flow/window.
# Substitute real interface, address, and secure path.
timeout 15s tcpdump -i eth0 -nn -s 128 -c 300 \
  -w /tmp/ecmp-flow.pcap \
  'host 198.51.100.20 and tcp port 443'
~~~

A client capture proves only that packets **crossed that capture hook**, not that they hit the wire or reached the next hop. Pair with captures at the adjacent router egress/ingress, peer backend, or NAT boundary (accounting for tuple changes). Sync timestamps and log capture drops, NIC offloads, filters, and namespaces. Never paste PCAPs containing sensitive metadata/payloads into public tickets.

### 10.5. Isolating Loss by Direction

| Client-Side Capture | Server-Side Capture | Top Hypothesis |
| --- | --- | --- |
| Client sends SYN, no SYN-ACK | Server sees no SYN (matching tuple/mapping) | Forward path/ACL/NAT drop or capture gap |
| Client sends SYN, no SYN-ACK | Server sees SYN and sends SYN-ACK | Return path/NAT state/asymmetry or capture gap |
| Client sees SYN-ACK, TCP completes | Server sees TCP established | Error likely in TLS/HTTP/backend; don't blame ECMP yet |
| Only flows on next-hop B fail | Per-next-hop B error/drop counters climb together | Strong branch B evidence; inspect interface/queue/ACL |
| Hop B misses ICMP in traceroute | Destination replies normally | Does not prove hop B drops user traffic |

To indict **one** next-hop, prove both flow→next-hop mapping and errors on that link—never guess from hash bucket counts or traceroute gaps. Under flowlet switching or asymmetric paths, a flow can also shift paths mid-lifetime; record the mapping's exact time window.

### 10.6. MTU/PMTUD Can Mimic "One Bad Branch"

Path B having a smaller MTU or blocking ICMP Fragmentation Needed / ICMPv6 Packet Too Big produces:

- Fast TCP handshakes and short GETs succeed.
- Large bodies or large TLS certificate chains stall.
- Repeated TCP retransmissions of the same segment range/size.
- Errors restricted to IPv6, tunnels, or inter-zone paths.

Treat this as a **hypothesis** until verified via packet sizes, DF/PTB messages, tunnel overhead, and interface MTUs along the exact path. Never shrink global MTU in production "just to test"—it masks bugs and degrades throughput.

## 11. Isolating NAT/Conntrack: State on the Right Device and Direction

### 11.1. Separating Inside and Outside State

~~~text
app client 10.20.0.15:53011 -> VIP 198.51.100.20:443
              |
          NAT-1 or NAT-2
              |
outside SNAT 203.0.113.5:42011 -> VIP 198.51.100.20:443
              |
           backend/LB
              |
reply to 203.0.113.5:42011
              |
correct NAT owner? state lookup? reverse translation?
              |
back to 10.20.0.15:53011
~~~

If NAT-1 creates the mapping while return packets hit NAT-2 without synced state, packets get flagged invalid and dropped. Some HA NAT pairs sync state continuously, others lag or don't sync—especially during failover. Do not trust architecture diagrams alone; collect per-device logs, conntrack stats, and mapped 5-tuples during the error window.

### 11.2. Conditional Linux Commands When the Host Owns NAT State

~~~bash
# Read-only; files may not exist depending on kernel/container.
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Requires conntrack-tools and usually CAP_NET_ADMIN/root.
# -S shows per-CPU/namespace counters; semantics vary by kernel.
conntrack -S

# Use only where state inspection is authorized; filter tightly by tuple.
# Check version-specific help before running.
conntrack -L -p tcp \
  --orig-src 10.20.0.15 --orig-dst 198.51.100.20
~~~

`nf_conntrack_count/max` shows table occupancy/capacity in that kernel netns—**not** remaining SNAT ports or API-specific counts. `conntrack -S` requires pre/post deltas and kernel-accurate counter definitions. `conntrack -L` exposes sensitive flow data, so filter tightly under authorization. On managed cloud NAT gateways, commands inside the app host **cannot inspect gateway NAT state**; use provider flow logs, NAT allocation/error counters, and egress IP mappings instead.

### 11.3. Signals Separating NAT from ECMP

| Observation | Points More Toward NAT When | Must Still Verify |
| --- | --- | --- |
| Errors only with public egress IP B | Peer firewall/allowlist rejects B, or NAT-B fails | Actual NAT device/egress mapping and outbound route |
| NAT allocation failures rise | Counter spikes match error window and pool/port scope | Matching dest/zone/tenant and flow correlation |
| Conntrack `insert_failed`/drops rise | On the exact NAT node, window, and traffic class | Aggregate counters may include unrelated workloads |
| Client SYN repeats, server sends SYN-ACK | NAT reverse state or return path | ACLs/routes between server and client; capture coverage |
| Idle flow resets at NAT timeout | NAT mapping expires before TCP pool keepalive | LB/firewall idle timeouts, backend closes, and resets |
| Errors only during failover | State sync/mapping lost or route asymmetry | Change timeline, HA logs, per-device state |

**Important:** sharing an egress IP does not guarantee a single NAT device; clusters can share public IPs or pools across nodes. Conversely, one bad NAT node can impact multiple public IPs. Public source IP is a grouping axis, **not** automatic proof of which NAT device failed.

### 11.4. Measuring Failure Rate by Source Egress Instead of Global Requests

An actionable summary looks like:

~~~text
Window UTC: 03:00–03:10
egress_ip       attempted_flows  connect_fail  fail_rate  note
203.0.113.5       420              3            0.7%    control
203.0.113.6       405            102           25.2%    suspect
203.0.113.7       391              1            0.3%    control
~~~

**Hypothetical** table without confidence intervals shown. Count only flows with verified NAT mappings; relying solely on source IPs logged by the server for **successful** connections causes **selection bias** (failed SYNs never reach server logs). Combine client flow attempts with NAT allocation/translation telemetry for an **accurate denominator**.

### 11.5. Never "Flush" Conntrack or Swap NAT Pools Mid-Proof

Purging conntrack entries, restarting firewalls/NAT, disabling stateful inspection, or swapping egress IPs can **sever live sessions** and erase forensic state. Gather read-only state/logs first; any remediation needs owner approval, blast-radius analysis, rollback, and before/after flow metrics.

## 12. Pinpointing a Bad Backend: Tying Every Upstream Attempt to an Endpoint

### 12.1. Most Valuable Evidence Set

~~~text
request ID: r-1001
time: 2026-12-08T03:10:15.240Z
client path: node-3 -> LB VIP
LB route: /v1/orders
selected backend: backend-2:8443
attempt: 1
upstream connect: 12 ms
upstream TLS: 25 ms
upstream response: timeout at 1000 ms
LB final status: 504
backend app log: request r-1001 arrived, DB pool wait 940 ms
~~~

If proxy logs record only **final status** without selected backend and attempt index, you cannot group pool members accurately. Enable/read upstream identifiers, per-backend proxy metrics, and server logs. `backend-2` must come from logs/traces, never guessed from DNS round-robin.

### 12.2. Per-Backend Logs and Metrics

| Field/Metric | Comparison | Pitfall to Avoid |
| --- | --- | --- |
| `backend_id`, zone, version | Error/timeout rate per backend | Use each backend's actual attempt denominator |
| Upstream connect time | Slow connect only on `backend-2`? | Separate upstream network vs. connection-pool wait |
| Upstream response/TTFB | One backend returns headers slowly? | Could be app/DB, not link loss |
| HTTP status and upstream error | Backend 500 vs. proxy-emitted 502/504? | Check raw upstream status and retry attempts |
| Backend readiness/health | When healthy? Which probe route? | Health 200 doesn't guarantee every route works |
| CPU/GC, open FDs, thread/pool queues | Resource pressure only on `backend-2`? | Align metric scrape timestamps and instance lifecycle |
| Per-backend TLS handshake errors | Cert/config mismatch? | Verify SNI/trust/ALPN along exact upstream route |

**Separate LB errors from backend errors:** 502/503/504 can be generated by the LB/gateway (connect failure, unhealthy target, upstream timeout, protocol mismatch) or returned by the backend itself. Same status code does not prove same cause.

### 12.3. Reading Logs of a Kubernetes Backend (Example)

~~~bash
# Read-only; substitute real namespace/pod/container.
kubectl logs -n demo api-pod-2 -c app --timestamps \
  --since-time='2026-12-08T03:00:00Z' --tail=300

# Inspect pod state, readiness, and events.
kubectl describe pod -n demo api-pod-2
~~~

`--tail=300` reads only the latest lines and can miss the incident window on busy services. Query centralized logging with proper permissions when full history is needed, without dumping logs to insecure locations. `kubectl describe` reflects control-plane state/events, not whether packets reached the Pod.

### 12.4. Comparing Direct Backend vs. Via LB While Preserving Host/SNI

When backends support **direct HTTPS** and the owner approves:

~~~bash
# Probe public VIP using the intact URL.
curl --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w 'vip http=%{http_code} total=%{time_total}\n' \
  https://api.example.com/health

# Keep Host/SNI identical while connecting directly to backend IP/port.
# --connect-to overrides TCP connect target without altering the URL hostname.
curl --connect-to api.example.com:443:203.0.113.30:8443 \
  --connect-timeout 2 --max-time 8 \
  -sS -o /dev/null -w 'direct http=%{http_code} total=%{time_total}\n' \
  https://api.example.com/health
~~~

This comparison holds only if the backend uses identical TLS hostname/SNI/trust, HTTP routing, auth, and proxy rules. If TLS terminates at the LB with plaintext HTTP or dedicated mTLS upstream, direct `curl` is **not equivalent**—document the difference instead of bypassing trust with `-k` or stripping mTLS. Many backends restrict direct ingress to LB traffic only; never violate network policies to test.

### 12.5. Separating Connection-Level Stickiness from Request-Level Routing

- L4 LB: pins a client TCP socket to one backend for its lifetime.
- L7 LB: can route consecutive requests over the same downstream connection to different backends.
- Sticky cookies / source affinity: pins all requests from one client to one backend.
- User/session/tenant hashing: breaks only one user slice while admin health GETs always pass.
- HTTP/2/gRPC: multiplexes streams on one socket; gRPC adds subchannels/backoff policies.
- Weighted canary: sends 5% to a new version that fails 100%, giving 5% overall even without a "20-node pool."

For L7 routing, log selected upstream **per attempt**; for L4 routing, log selected member **per connection**. If clients retry, record both failed and succeeding attempts.

### 12.6. When Not to Probe Backends Directly

Avoid direct backend probes when endpoints accept internal-only traffic, carry write side effects, require production auth/mTLS, bypass WAF/authorization, or lack approval. Use LB upstream logs, backend access logs, trace IDs, request timings, and owner-run health checks instead. "Direct backend 200" does not prove the LB path works, and "direct backend timeout" may simply mean direct access is blocked.

## 13. Correlating Logs, Metrics, Traces, and Captures to Find "Which Exact Branch"

### 13.1. Four Complementary Data Types

| Data Type | What It Reveals | Limitations for Branch Isolation |
| --- | --- | --- |
| **Application/proxy logs** | Request ID, selected backend, upstream status/timing, retries | Misses pre-HTTP failures; rarely shows router ECMP hops |
| **Metrics** | Per-zone/backend errors, NAT allocation failures, link drops, p95 | Time-aggregated; lacks individual packet/request identity |
| **Distributed traces** | Client→proxy→backend spans, queue/wait, dependency timings | Sampling and missing instrumentation; doesn't map TCP flows |
| **Packet captures** | TCP SYN/ACK/RST, retransmissions, DNS/ICMP, 5-tuple at hook | Encrypted HTTPS, NAT/proxy remapping, offload/capture drops |

A solid conclusion rests on **two or more independent sources** in the exact incident window matching on identity pointing to the same failure boundary. Node-wide TCP retransmissions spiking alongside HTTP 504 is merely **correlation**, not proof of ECMP branch B.

### 13.2. Minimal Structured Log for Grouping

~~~json
{
  "ts": "2026-12-08T03:10:15.240Z",
  "service": "checkout",
  "instance": "checkout-pod-7",
  "zone": "zone-b",
  "request_id": "diag-req-0017",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "attempt": 1,
  "route": "GET /health",
  "selected_remote_ip": "198.51.100.20",
  "proxy_route": "direct",
  "connection_reused": false,
  "phase": "tcp_connect",
  "elapsed_ms": 3000,
  "result": "connect_timeout"
}
~~~

**Hypothetical** log record. NAT/ECMP mappings must come from the actual NAT/routing devices (you cannot conjure `nat_ip` on the client without a source). With HTTP/2 or gRPC, include client connection ID, stream, and attempt index; logging an error on a request ID without socket identity still cannot locate an ECMP branch.

### 13.3. PromQL Views by Backend and Region

These use **hypothetical metric names** for syntax illustration; verify actual exporters, labels, and scope. Never treat empty query results as zero.

~~~promql
# Upstream attempts per second by backend.
sum by (backend, zone) (
  rate(lb_upstream_requests_total{service="checkout"}[5m])
)
~~~

~~~promql
# Upstream attempt error ratio by backend, matching numerator and denominator scope.
sum by (backend) (
  rate(lb_upstream_requests_total{
    service="checkout",result="error"
  }[5m])
)
/
sum by (backend) (
  rate(lb_upstream_requests_total{service="checkout"}[5m])
)
~~~

When a backend gets zero traffic in a window, the denominator is 0; separate **no traffic**, **missing series**, and **0% errors**. With LB retries, `lb_upstream_requests_total` counts attempts—never mix with client HTTP request counts. Final client-status metrics can mask failing upstream attempts.

~~~promql
# NAT allocation failures (hypothetical) per NAT device/pool.
sum by (nat_device, pool) (
  rate(nat_allocation_failures_total[5m])
)

# Per-interface discards (exporter names may differ).
sum by (instance, device) (
  rate(node_network_transmit_drop_total[5m])
)
~~~

NAT metrics may sit in cloud provider APIs, firewall appliances, or eBPF dataplanes rather than `nat_allocation_failures_total`. Rising NAT failure counters merit investigation yet don't prove all app failures hit that device until matched by IP/port/time. NIC discards can also include unrelated traffic.

### 13.4. Avoid High-Cardinality Metric Labels

Group metrics on bounded labels like `service`, `route` template, `backend`, `zone`, `nat_pool`, `egress_group`, `interface`, or HTTP status class. Never use `request_id`, `trace_id`, raw 5-tuples, ephemeral source ports, cookies, user IDs, or full URLs as metric labels. Keep per-flow detail in access logs, flow logs, or incident tables under ACLs and retention.

### 13.5. Paired Captures Across Two Branches

~~~text
Capture C1: client egress hook / inside tuple
Capture C2: NAT outside or suspect router next-hop
Capture C3: LB upstream or backend ingress

Match:
  incident window UTC + offsets
  DNS-selected destination IP/family
  inside tuple -> NAT translated tuple -> LB upstream tuple
  TCP seq/ACK where one TCP connection remains intact
  request ID where proxy terminates/re-originates TCP
~~~

Never compare TCP sequence numbers across a **full proxy**: downstream and upstream sockets have independent sequence spaces. Through pure NAT (without TCP termination), sequence numbers generally align (barring special helpers/seq adjustments) while tuples change. Encrypted TLS payloads also hide request IDs for HTTP/2 stream matching without proxy/client logs.

### 13.6. Offline PCAP Analysis with Wireshark/TShark

~~~bash
# Offline only; read authorized capture files.
# Extract TCP SYN, RST, retransmissions, and epoch timestamps.
tshark -r /tmp/ecmp-flow.pcap -T fields \
  -e frame.time_epoch -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport -e tcp.flags.syn \
  -e tcp.flags.reset -e tcp.seq -e tcp.ack

# Wireshark display filter (distinct from tcpdump BPF):
tshark -r /tmp/ecmp-flow.pcap \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1'
~~~

`frame.time_epoch` reflects capture clock precision; `tcp.stream` is local to one capture file and cannot match across hosts. For IPv6 use `ipv6.src`/`ipv6.dst`; for UDP/QUIC do not use TCP retransmission heuristics. Offloading can make captured packets show "bad checksums" or oversized segments. Record `packets dropped by kernel` to distinguish **un-captured packets** from **network-dropped packets**.

### 13.7. Multi-Source Timeline for One Flow

~~~text
03:10:15.240Z  App request r17 starts
03:10:15.245Z  DNS answer: 198.51.100.20
03:10:15.251Z  Client SYN flow F17 (src port 52117)
03:10:16.264Z  Client retransmits SYN F17
03:10:17.270Z  Client retransmits SYN F17
03:10:18.250Z  App connect timeout F17

03:10:15–18   NAT-B allocation/drop counter ↑ [aggregate]
03:10:15.xxx  NAT log: no state / allocation reject (if correlated)
03:10:15–18   Backend r17 access log absent
~~~

Assumes clocks are calibrated within acceptable uncertainty. **Missing backend access logs** fit pre-HTTP failure yet don't prove packet loss by themselves (proxies, TLS, or log gaps could prevent logging). Per-flow NAT logs matching F17's 5-tuple/time give strong NAT proof; aggregate NAT-B counters alone remain correlational.

### 13.8. Traces Left by Retries

~~~text
client request r-42
  upstream attempt 1 -> backend-2 -> connect timeout
  upstream attempt 2 -> backend-3 -> HTTP 200
  client final status -> HTTP 200
~~~

Even with client HTTP 200, latency degrades and attempt 1 adds load; aggregate HTTP success hides pool degradation. Record attempt index, backend ID, and error cause per attempt to isolate branches cleanly, and never turn on broad retries without checking idempotency.

## 14. Confounders: DNS, Proxies, TLS, HTTP/2, gRPC, and QUIC

### 14.1. One Bad DNS Address Looks Like One Bad ECMP Branch

~~~text
api.example.com -> 198.51.100.20  (healthy)
                -> 203.0.113.30   (unhealthy)
~~~

If resolvers/clients alternate across A records, requests intermittently time out or return 200. That is **destination selection**, not necessarily ECMP. Lock down DNS answers and actual client remote IPs/ports before testing source ports and ECMP hashes—keeping in mind Java/Netty/gRPC caches and socket reuse differ from shell `dig`/`curl`.

### 14.2. HTTP Proxies Change TCP Source and DNS

Calling `https://api.example.com` through an HTTP CONNECT proxy opens TCP to the **proxy**. The proxy may resolve origin DNS, and client-side ECMP routes traffic to the proxy, not the origin. Group per leg whenever multiple TCP legs exist. `curl --resolve` may not pin the origin behind a proxy; check `-v` and proxy upstream logs.

### 14.3. TLS SNI and Certificates per Backend

An LB/backend can have an expired cert chain, wrong SNI vhost, mismatched TLS version/cipher, differing mTLS requirement, or inconsistent HTTP/2 ALPN. When TCP connects yet JSSE/curl fails TLS handshakes, check hostname/SNI, truststores, and TLS termination points. Never use `curl -k` or disable hostname verification to "prove the path is healthy."

### 14.4. HTTP/2 Multiplexing and gRPC Channels

A gRPC channel holds an HTTP/2 TCP socket carrying multiple streams. ECMP typically binds per connection, while an L7 proxy opens separate upstream connections per downstream request. gRPC `UNAVAILABLE` or `DEADLINE_EXCEEDED` does not automatically point to ECMP: check DNS, transport, TLS, queues, LBs, backend apps, and deadlines. Record channel target/resolver, selected address, subchannel, backend route, and retries/attempts.

### 14.5. HTTP/3/QUIC Uses UDP

QUIC handshakes, Connection IDs, migration, and UDP timeouts differ from TCP. A UDP NAT idle timeout or outer-UDP ECMP hash can break HTTP/3 while TCP HTTP/2 fallback succeeds; compare protocols, families, and paths. Wireshark may fail to dissect QUIC without Initial packets or on newer versions; UDP/443 alone does not confirm QUIC, and `tcp.analysis.retransmission` cannot measure QUIC loss.

### 14.6. Sticky Sessions and Canary Rollouts

Cookies/sessions, headers, tenant hashes, user shards, or feature flags can steer a subset to a canary backend. A steady ~5% error rate right after rollout fits a canary split. Testing with `curl` **lacking sticky identity** can land solely on healthy nodes. Audit anonymized logs, route/weights, selected upstreams, and controls—never copy production cookies/tokens into scripts.

### 14.7. Client Pooling and Sample Independence

Client pools reuse TCP sockets opened before NAT state or LB membership changed. Stale sockets can reset after idle while fresh `curl` passes; conversely, L4 affinity can keep old sockets pinned to a healthy backend while a new pool member fails. Measure **new vs. reused connections** inside the exact client stack or trace socket lifecycles rather than relying solely on fresh external `curl` checks.

## 15. Decision Tree for Branch Isolation

~~~text
                    Intermittent failure
                            |
                            v
               Attach request/time/client/phase
                            |
               +------------+-------------+
               |                          |
               v                          v
        DNS resolution?           DNS OK / selected IP?
           unstable                      |
               |                         v
               v                New flow or reused socket?
       Group by A/AAAA,                  |
       DNS cache/zone                    v
                               Error before TCP established?
                                       |
                         +-------------+------------+
                         |                          |
                         v                          v
                        YES                         NO
                         |                          |
                         v                          v
                 Map 5-tuple before          TLS / HTTP / gRPC?
                 and after NAT                     |
                         |                          v
                +--------+---------+        Map LB upstream
                |                  |        backend/attempt
                v                  v                |
          Correlates with     Correlates with        v
          ECMP next-hop?      NAT IP/state?    Per-backend errors?
                |                  |                |
                v                  v                v
           Two-side path      NAT mapping/     Backend/health,
           captures + link    conntrack/logs   route/pool/timing
           counters           + peer capture   + direct safe probe
                \                  |                /
                 +-----------------+---------------+
                                   |
                                   v
                   Compare control + falsify alternative
                                   |
                                   v
                         Evidence-based conclusion
~~~

**Key branch points:** if TCP established and the server returned HTTP 504, do not blame ECMP SYN loss. If a Pod hits SYN timeout, do not blame a backend that never saw the packet. If one public egress IP fails, do not indict the NAT device before ruling out peer allowlists blocking that IP.

### 15.1. 10-Step Practical Workflow

1. **Identify:** error class/status, UTC window, user impact, client location, request ID, selected DNS IP/family.
2. **Map topology:** ECMP devices/next-hops, NAT boundaries/pools, LB listeners/upstreams, TLS termination, Kubernetes/eBPF/service mesh.
3. **Lock sample unit:** request, TCP/UDP flow, NAT translation, or upstream attempt; log new vs. reused connections.
4. **Collect controls:** good and bad flows sharing source/target/time plus other nodes/zones; never rely on one `curl`.
5. **Phase split:** DNS, TCP SYN/RST/connect, TLS, HTTP/gRPC, backend queue, and retries.
6. **Join identities:** pre/post-NAT 5-tuples, LB upstream attempt ID/backend, clock-adjusted timestamps.
7. **Scoped metrics:** per-next-hop/interface/NAT pool/backend with sample counts, errors, and time windows.
8. **Targeted captures:** paired hooks on both sides of the suspect boundary, narrow filter, capture drops/offload logged.
9. **Test two hypotheses:** explicit mechanisms, predictions, falsifying signals, and lowest-impact safe probes.
10. **Conclude/verify:** declare a single bad branch only when mapping and mechanism match; every change needs owner, blast radius, rollback, and before/after validation.

### 15.2. Symptom-Driven Investigation Guide

| If… | Check First | Do Not Do First |
| --- | --- | --- |
| Some SYNs time out, same dest IP | Per-flow tuple, egress source, NAT/route, two-end capture | Raise global timeouts |
| One zone/Pod fails, others succeed | Node/subnet route, egress NAT, labels, policy | Restart all Pods |
| Fails only after 15m idle | Connection reuse, NAT/LB idle timeout, FIN/RST | Edit DNS TTL |
| 502/504 tied to `backend-2` | Upstream attempts, backend health/latency, pool | Lower cluster-wide MTU |
| Fails only on HTTP/3 | UDP/QUIC path, NAT UDP state, fallback logs | Run TCP ping only |
| Error rate rises post-canary | Backend version/weight/route, response origin | Flush NAT conntrack |
| TCP good, TLS fails | SNI/cert/CA/mTLS/ALPN per terminator | Disable TLS verification |
| One public egress IP fails | Peer allowlist, NAT mappings/counters, return path | Swap egress IPs globally |

## 16. A/B Verification Design and "Single Bad Branch" Proof

### 16.1. Controlled Matrix

Suppose you need to separate ECMP from backends. Pick authorized trial pairs in the same window where upstream backend logging exists:

| Group | Source/Zone | 5-Tuple / ECMP Branch | NAT Egress | Backend | Result |
| --- | --- | --- | --- | --- | --- |
| C1 | node-A/zone-1 | link-A (mapped) | IP-1 | B1 | OK |
| C2 | node-A/zone-1 | link-B (mapped) | IP-1 | n/a (not selected) | TCP timeout |
| C3 | node-A/zone-1 | link-B (mapped) | IP-1 | n/a (not selected) | TCP timeout |
| C4 | node-B/zone-2 | link-A (mapped) | IP-2 | B2 | OK |

If `link-B` shows drop evidence before backend selection, ECMP branch B strengthens—but only with **verified telemetry mappings**, never inferring links from source ports. For C2 and C3 failing before TCP handshake, no backend was chosen so mark `n/a`, never a guessed backend. This design is illustrative; comparing B1 vs. B2 cleanly requires trials **after** the LB selected upstreams, explicitly logging upstream attempts.

### 16.2. NAT-Focused A/B Comparison

~~~text
A: same destination/backend, egress NAT-IP1, same protocol/time
B: same destination/backend, egress NAT-IP2, same protocol/time

Check:
  translated source IP/port and NAT device (not inferred)
  NAT allocation/drop/state counters per branch
  peer ACL/allowlist for public source IP
  SYN/SYN-ACK across NAT boundaries
  return route / asymmetric path
~~~

Forcing traffic onto another egress IP requires route/NAT edits—**never** do this in production solely to test. Use passive flow logs across clients naturally routed to different egresses, or a controlled lab.

### 16.3. Backend-Focused A/B Comparison

~~~text
A: same route/method/headers/TLS semantics -> backend-1
B: same route/method/headers/TLS semantics -> backend-2

Check:
  selected upstream recorded in LB logs
  backend receives request with same correlation ID
  per-backend error status/connect/response time
  health probe coverage vs business route
  canary version and sticky/session selection
~~~

Do not probe backends directly if that bypasses WAF, mTLS, or required auth. With passive logs, compare matched requests checking confounders (source, route, payload size, time, retries). The cleanest control **varies only backend** in lab/staging, confirmed against live proxy/endpoint logs.

### 16.4. Criteria to Confirm a Single Bad Branch

Claiming "branch B is unstable" requires:

1. Clear identity of B: ECMP next-hop/device, NAT node/pool/IP, or backend instance/zone/version.
2. Telemetry mapping failing flows/attempts to B **at the right layer**, not inferred from percentages.
3. Comparable control A passing or showing far lower error rates with sufficient sample sizes.
4. Direct evidence at B: link drops/CRC/ACLs, NAT allocation/state failures, or backend error/latency logs.
5. Time alignment within the exact incident window, ruling out changes, clock skew, and sampling bias.
6. At least one falsifying check executed and documented.

Missing 1–2 criteria means stating "suspected" or "consistent with" alongside "not established." **Zero errors in 10 checks** never proves a branch healthy, especially with rare or sticky failures.

## 17. Twelve Worked Scenarios: Only One Branch Fails

All numbers below are **hypothetical**. Each scenario outlines evidence, competing hypotheses, discriminating checks, and bounded conclusions without unauthorized production edits.

### Scenario A — One ECMP Next-Hop Has CRC/Receive Discards

**Context:** client opens 200 fresh connections to a VIP; ~22% time out on TCP connect across varied source ports with the same hostname/IP/port and no recent rollouts or NAT changes.

**Observations:** router has a 4-way ECMP group, flow telemetry maps failing 5-tuples onto link B, and `rx_errors`/CRC/discards on link B climb during the window while links A/C/D stay flat. Client captures show SYN retransmissions; captures past link B miss SYNs seen before link B.

**Analysis:** direct flow→next-hop mapping plus per-link counters/captures outweighs the 22% heuristic, which alone cannot prove "1 of 4."

**Competing hypotheses:** capture filter missed packets on link B, unrelated traffic drove interface counters, or NAT/policy sits right past hop B. Verify capture health and multi-flow controls.

**Conclusion:** evidence shows ECMP/link B drops a subset of flows; isolating the exact physical/link cause (cable, optics, port, queue, ACL, driver) needs switch/peer telemetry. Do not disable a production link outside change control.

### Scenario B — ECMP Branch B Has a PMTU Black Hole

**Context:** TCP handshakes are fast on all flows and short `GET /health` returns 200; large HTTPS responses hang on ~1/3 of flows. One branch traverses a tunnel with lower effective MTU.

**Observations:** PCAPs of failing flows show large TCP data segments retransmitting after clean SYN/SYN-ACK; branch B captures show fragmentation/PTB drops or ICMP Packet Too Big never reaching the source. Path A succeeds.

**Hypothesis:** PMTUD black hole or tunnel encapsulation overhead on B, **not** global backend slowness.

**Discriminating check:** keep backend/request fixed while measuring packet sizes, DF/PTB/ICMPv6, and two-point captures per branch; inspect tunnel/path B MTU with the owner. Do not rely on default 32/56-byte `ping`.

**Conclusion:** path B suffers packet-size/PMTUD failure in the tested scope; never reduce cluster-wide MTU without impact testing.

### Scenario C — Asymmetric ECMP Return Path Through Stateful Firewalls

**Context:** connections intermittently time out, yet server captures show SYNs arriving and SYN-ACKs leaving. Working connections return via the firewall holding state; failing ones return via a different firewall.

**Observations:** flow mapping shows port P entering via route A→server, with SYN-ACK returning via stateful firewall B; B logs `no matching state` or invalid conntrack for the translated tuple. A routing convergence event occurred in the same window.

**Hypothesis:** ECMP/asymmetric return routing through stateful devices drops reply packets rather than forward-path loss.

**Discriminating check:** join client, server, and NAT/firewall captures and per-device state tables, separating asymmetry from stale NAT mappings with aligned tuples and timestamps.

**Conclusion:** return flows miss the state owner; network owners must review state-sync and routing symmetry. Never flush conntrack or disable stateful inspection "to test."

### Scenario D — SNAT Port Allocation Exhausted in One Pool

**Context:** application Pods egress via three public IPs; only service X calling one external API sees surging connect timeouts during a batch job.

**Observations:** NAT pool B logs rising allocation failures in the incident window; NAT flow logs tie most failed attempts to translated source IP B, while IPs A/C stay low. Client sockets emit SYNs without successful translation; peer logs lack those connections.

**Hypothesis:** capacity/policy limits on SNAT pool B, potentially tied to per-destination port blocks and connection cardinality.

**Discriminating check:** compare NAT allocation errors per pool/destination alongside client attempts, active mappings, hold timers, and flow ages; never substitute app-host `nf_conntrack_count` for NAT gateway state.

**Conclusion:** NAT-B allocation is the confirmed failure boundary if per-flow logs and metrics agree, requiring owner review of quotas, port reuse, and egress architecture. Never open extra connections to reproduce when a pool is near exhaustion.

### Scenario E — NAT HA Failover Loses State on One Branch

**Context:** after a 03:20 UTC failover, long-lived TCP keep-alive connections reset while fresh connections succeed. First HTTP requests after idle show a high reset rate.

**Observations:** HA logs record an active NAT owner switch with state-sync lag; captures show reply packets arriving at the new active node with no mapping for pre-failover flows; `ss` on clients confirms pre-existing sockets.

**Hypothesis:** lost/unsynced NAT state during failover, not DNS or backend failures.

**Discriminating check:** correlate pre/post-failover NAT session IDs and tuples, old live sockets vs. fresh sockets, and rule out LB idle timeouts or cert changes.

**Conclusion:** only pre-failover connections broke, fitting state-persistence loss. Remediation involves HA state sync or connection-lifetime alignment under change review.

### Scenario F — One Public Egress IP Blocked by Upstream Allowlist

**Context:** two NAT egress IPs serve the same client subnet. A newly added IP is missing from an external provider's allowlist; ~15% of outbound connects time out.

**Observations:** peer firewall logs record drops for source `203.0.113.6`, while `203.0.113.5` passes; NAT mappings confirm failing flows used source B. NAT allocation counters stay normal.

**Hypothesis:** peer ACL blocks egress IP B only; no evidence NAT device B or ECMP links failed.

**Discriminating check:** peer owner confirms policy version/allowlist, matching tuple, port, direction, and timestamp. Do not rely only on a generic "what is my IP" page.

**Conclusion:** egress IP **policy/allowlist mismatch** on that branch, not NAT state failure. Update allowlist via least privilege with owner; never bypass NAT to test.

### Scenario G — One Backend Returns 500 on Business Route While Health Returns 200

**Context:** three-backend pool; `/healthz` stays 200 everywhere. Roughly 30% of `POST /checkout` calls return 500; only `backend-2` suffers a DB connection pool leak after deploy.

**Observations:** LB upstream attempt logs link failures to `backend-2`; `backend-2` app logs show matching request IDs with DB acquire timeouts. `backend-1/3` succeed on the same route/time, and `/healthz` never touches the DB.

**Hypothesis:** `backend-2` app/dependency bug, not ECMP or NAT.

**Discriminating check:** inspect app pool metrics/DB wait and per-backend attempt rates; compare health probe coverage against business paths. Skip full-network captures once server logs confirm HTTP arrival at `backend-2`.

**Conclusion:** proven app/dependency failure on `backend-2`; app owner handles drain/rollback/fix rather than resetting network state.

### Scenario H — 5% Canary Backend Fails Upstream TLS

**Context:** a gateway shifts 5% of traffic to backend vB. Clients see intermittent 502s while direct `curl` to VIP mostly returns 200.

**Observations:** gateway logs tie 502s to upstream B with TLS handshake errors and a differing cert/SNI chain; 502s rise right at rollout while app B logs no HTTP requests (failing pre-HTTP).

**Hypothesis:** TLS mismatch between proxy and backend B, not TCP routing.

**Discriminating check:** check upstream TLS termination, certificates, SANs, truststores/mTLS/ALPN, and proxy error logs on the exact attempt; compare against backend A on the same route/time.

**Conclusion:** canary B / upstream TLS is the failing branch; never use `curl -k` to mask trust errors. Roll back canary per change control.

### Scenario I — Sticky Sessions Pin One Tenant to an Overloaded Backend

**Context:** most users succeed while one tenant/session cohort hits persistent 503s, keeping aggregate error rate low.

**Observations:** LB logs show consistent hashing/sticky affinity sending that group to `backend-4`, whose queue/thread pool is exhausted while other routes stay healthy. Unauthenticated `curl` tests without session context always land on `backend-1`.

**Hypothesis:** sticky selection + overloaded `backend-4`, not "a bad subnet."

**Discriminating check:** compare pseudonymized affinity-key assignments across varied client networks, per-backend metrics, and attempt logs. Never log raw session cookies.

**Conclusion:** branch is isolated by affinity + backend, not ECMP hashing, even if affected users happen to cluster geographically.

### Scenario J — HTTP/2 Downstream Healthy While Upstream Connection Pool Fails

**Context:** a gRPC client keeps an HTTP/2 socket to a gateway and sees `UNAVAILABLE` on only certain RPCs; client TCP captures show zero SYN failures.

**Observations:** L7 gateway logs show failing RPCs routed to `backend-5`, where upstream TCP sockets hit resets/`GOAWAY`/idle-close; RPCs routed to `backend-3` succeed over the **same downstream connection**.

**Hypothesis:** upstream backend/channel lifecycle issue, not client→gateway ECMP.

**Discriminating check:** correlate gRPC attempts/subchannels, upstream connection IDs, `GOAWAY`/`RST_STREAM`/transport errors, server logs, and backend draining. Do not rely on client `ping`.

**Conclusion:** isolated to the upstream leg, showing why one healthy client TCP socket can still experience intermittent gRPC errors.

### Scenario K — One Bad AAAA Address Mimics a Bad ECMP Branch

**Context:** only IPv6-capable clients fail intermittently; IPv4-only clients succeed. Hostname publishes A and AAAA, and the IPv6 backend route is misconfigured.

**Observations:** client telemetry logs IPv6 remote IPs on errors; `curl -4` passes while `curl -6` times out; IPv6 captures show SYNs with no SYN-ACK. No NAT/ECMP branch mapping indicates split paths.

**Hypothesis:** IPv6 destination/routing/return-path failure—do not blame ECMP merely from ~50% failures.

**Discriminating check:** compare resolved addresses, selected IP/family, routes/ACLs, and two-sided IPv6 captures keeping hostname/TLS intact. Account for Happy Eyeballs fallback and Java custom resolvers.

**Conclusion:** group by **IP family and destination** before chasing ECMP hops; never force global IPv4-only without approval.

### Scenario L — Intermittent HTTP/3 UDP Masked by TCP Fallback

**Context:** on one ISP/zone, browser HTTP/3 handshakes occasionally fail and fall back to HTTP/2; users notice only extra latency.

**Observations:** edge logs for `protocol=HTTP/3` show QUIC handshake failures along one egress/return path with abnormal UDP/443 packet loss; TCP HTTP/2 retries succeed with final HTTP 200.

**Hypothesis:** UDP/QUIC ECMP or NAT-state branch issue, not HTTP backend 500s.

**Discriminating check:** compare HTTP/3 vs. HTTP/2 on the same endpoint/time/source, outer UDP tuples/QUIC Connection IDs, NAT UDP idle timers, and return paths; do not assume all UDP/443 is QUIC or run TCP retransmission checks on UDP.

**Conclusion:** UDP/QUIC scope confirmed if telemetry holds; map path/egress to separate ECMP from NAT state.

### 17.1. Phrasing Conclusions by Evidence Level

| Evidence Level | Recommended Phrasing |
| --- | --- |
| Rate only | "10% of connection attempts fail; branch not yet identified." |
| Grouped | "Errors cluster on translated egress IP B; NAT device vs. peer policy not yet separated." |
| Mapped | "Failing 5-tuples are all mapped to ECMP next-hop B in router telemetry." |
| Boundary proof | "Link B captures and interface drops at the exact timestamp confirm packets failed to reach the next hop." |
| Verified root cause | "Owner confirmed matching rule/counter/port error on the exact tuple with before/after verification; approved fix restored flows." |

The actual root cause might be a **peer ACL**, **backend software**, or **NAT state sync**, even though all look like "one unstable branch." Tie branch names to proven mechanisms rather than treating the branch label as the root cause.

## 18. Thirty Reasoning and Operational Pitfalls to Avoid

1. **One `curl` 200 means the system is healthy.** Rare errors or bad branches may simply not have been hashed.
2. **Twenty `curl` 200s rule out 5% errors.** Miss probability remains high even under independence, plus stickiness interferes.
3. **100 requests over one HTTP/2 socket test 100 ECMP paths.** Most ECMP pins per flow, not per stream.
4. **25% errors = one of four ECMP links.** LB weights, retries, NAT pools, DNS, and canaries can all yield 25%.
5. **Changing source port always changes ECMP next-hop.** Hashes may use L3-only fields or outer tunnel headers.
6. **A TCP flow never changes paths.** Failovers, flowlets, per-packet modes, and route churn can shift paths.
7. **Traditional traceroute draws the exact data flow across ECMP hops.** Probe tuples, TTLs, and control planes differ.
8. **A router not replying TTL-exceeded is dropping user traffic.** ICMP rate limiting/ACLs/control-plane policies are common.
9. **Check forward path only, ignore return path.** SYNs may arrive while SYN-ACKs drop on an asymmetric return.
10. **Omit IP family.** A broken AAAA looks like path-based intermittency.
11. **Inspect current DNS and assume an old JVM uses that IP.** Caches and pooled sockets keep old targets.
12. **Treat client local port as the translated NAT port.** SNAT rewrites ports; check NAT mappings.
13. **Equate one public egress IP with one NAT node.** HA/shared IPs/pools can span multiple devices.
14. **Equate high `conntrack_count` with SNAT port exhaustion.** Table occupancy differs from port allocation and peer tuples.
15. **Read app Pod conntrack and think it shows the cloud NAT gateway.** Inspect the actual state owner.
16. **Treat 0 server logs as packet drops.** Failures may occur pre-HTTP or be missed by log sampling.
17. **Compute error rates from server logs containing only delivered flows.** Drops pre-server disappear from the denominator.
18. **Assume HTTP 503/504 always came from the backend.** Proxies/LBs generate local 503/504 responses.
19. **Assume health check 200 proves business routes work.** Health checks skip dependencies.
20. **Infer backend ID from source port behind an L7 gateway.** Read upstream attempt logs.
21. **Ignore retries.** Final 200s hide first-attempt timeouts on failing backends.
22. **Confuse client connections with LB upstream connections.** Full proxies have independent tuples and sequences.
23. **Treat HTTP/2/gRPC streams as independent TCP connections.** They multiplex over one socket.
24. **Hunt TCP retransmissions to explain UDP/QUIC loss.** QUIC uses its own loss recovery.
25. **Assume `tcp.analysis.retransmission` always means on-wire loss.** Capture gaps, reordering, and offloads fool heuristics.
26. **Treat `tcpdump packets dropped by kernel` as switch drops.** That counts capture-pipeline loss.
27. **Subtract unsynchronized host timestamps for one-way latency.** Account for offset and uncertainty.
28. **Alter routes/MTU/firewalls/NAT pools, flush conntrack, or restart everything before collecting evidence.** Destroys state and risks new outages.
29. **Raise retries/timeouts blindly without checking idempotency.** Risks duplicate writes and amplifies pressure on failing branches.
30. **Omit limitations and `UNKNOWN` fields from reports.** Coloring an unmeasured branch red drives dangerous changes.

### 18.1. Changes Allowed Only via Owner and Change Control

| Change | Risk | Minimum Evidence/Conditions Before Proposing |
| --- | --- | --- |
| Drain/remove ECMP next-hop | Shifts traffic, rehashes live flows | Per-link mapping, drop/counter/packet proof; capacity/rollback |
| Modify route/ECMP hash policy | Alters flow split/return paths, breaks affinity | Topology/peer checks, route simulation/test, rollout plan |
| Change NAT pool/public egress IP | Breaks allowlists/sessions, invalidates mappings | NAT allocation or peer policy proof, destination impact |
| Flush conntrack/restart NAT | Severs live sessions, wipes forensic state | Only during owner-approved outage recovery |
| Drain backend/canary rollback | Cuts capacity, shifts session state | Per-backend error proof, remaining capacity, drain plan |
| Lower MTU | Hurts throughput or masks PMTUD issues | Actual path MTU/ICMP evidence, test plan, rollback |
| Raise retries/timeouts | Amplifies load and side effects, hides bugs | Per-phase timings, idempotency, retry budget/backoff |
| Disable TLS/WAF/firewall | Weakens security, invalidates test path | **Never a default diagnostic step**; strict security exception only |

### 18.2. Minimizing Measurement Impact

In production, prefer **passive telemetry** (access logs, backend metrics, NAT flow logs, router counters) over active probing. When active checks are required, use safe `GET /health` endpoints, cap connections/duration, include controls, and avoid peak hours unless needed. Keep PCAP filters tight with minimal snaplen, retention, and redaction. Never "hunt" a bad branch by blasting floods or thousands of concurrent sockets.

## 19. Eight Synthesis Labs and Evaluation Guides

Labs can be completed using **simulated** datasets/traces without production router/NAT access. If executed in a live lab, ensure endpoint owner authorization, strict rate limits, and zero unauthorized route/rule edits.

### Lab 1 — Separating Flow-Level and Request-Level Intermittency

**Input:**

~~~text
Run A: 100 HTTP/2 requests over 1 TCP connection, 98 OK, 2 HTTP 500.
Run B: 40 fresh TCP connections, 30 OK, 10 connect timeouts.
Run C: 100 L7 upstream attempts across 4 backends; all errors from B2.
~~~

**Tasks:**

1. Determine the **maximum observable independent TCP flows** per run; explain why Run A does not test ECMP across 100 samples.
2. Explain why Run B could involve ECMP, NAT, or an L4 LB, and why 10/40 alone proves no specific branch.
3. For Run C, inspect selected upstream IDs, weights, controls, and retry attempts before blaming B2.
4. Propose one independent measurement to falsify the ECMP hypothesis.

**Guidance:** Run A has just one downstream TCP connection, pointing to L7 for HTTP 500s; Run B has 40 client flows yet hasn't proven each took a distinct ECMP next-hop; Run C strongly implicates B2 if logs are true per-attempt records.

### Lab 2 — Miss Probability and Checking Independence

**Input:** assumed bad-branch selection probability `p=0.05`; `n=20` and `n=59` independent fresh flows.

**Tasks:**

1. Compute `(1-0.05)^20 ≈ 0.358` and `(1-0.05)^59 ≈ 0.0485`; interpret "zero errors observed" at both sample sizes.
2. If all 59 requests share one HTTP/2 connection, explain why the formula fails.
3. With 0/100 independent Bernoulli failures, state the rule-of-three ~95% upper bound (~3%) and its assumptions.
4. Explain why firing 59 flows into a near-full NAT gateway purely for the formula is unsafe.

**Pass criteria:** learner distinguishes statistical theory from safe production testing and never treats 0 observed errors as zero risk.

### Lab 3 — Comparing Flow Hashes Before and After NAT

**Input:**

~~~text
inside:
  10.20.0.15:51001 -> 198.51.100.20:443
  10.20.0.15:51002 -> 198.51.100.20:443

NAT outside:
  203.0.113.5:42001 -> 198.51.100.20:443
  203.0.113.6:42002 -> 198.51.100.20:443

ECMP router:
  after-NAT hash; known mapping:
    flow-1 -> next-hop-A
    flow-2 -> next-hop-B
~~~

**Tasks:** build the inside→outside→next-hop table, explain why the app's source port cannot predict post-NAT next-hops, note how tunnels add another outer tuple, and specify which counters/captures confirm drops on B.

**Answer:** NAT mappings and per-router flow telemetry bridge the gap; `ip route get` on the client cannot assign downstream next-hops.

### Lab 4 — Separating SNAT Port Exhaustion from Peer Allowlists

**Input:** flows via public IP B fail 25%; NAT allocation errors in pool B rise slightly while peer ACL drops from IP B also rise. Failing flows include both successful NAT mappings and missing mappings.

**Tasks:**

1. Split flows into **allocation failed pre-translation** vs. **translated cleanly then peer-blocked**.
2. Formulate two competing hypotheses: port allocation capacity vs. peer allowlist.
3. Pick client attempts, NAT translation/error logs, peer ACL logs, and exact time windows.
4. Explain why backend access logs cannot serve as the sole denominator.

**Answer:** both mechanisms can coexist. Never lump all IP B failures into port exhaustion.

### Lab 5 — ECMP Next-Hop vs. Path-MTU Issue

**Input:** small GETs always succeed; 1 MiB responses time out on ~20% of fresh flows; flow telemetry points to next-hop B; traces show fast TCP handshakes.

**Tasks:** separate MTU/PMTUD black hole from slow large-response backend processing and proxy buffering. Design two-sided captures on B checking ICMP PTB/DF/tunnel MTU, packet sizes, and server-send timings, plus a test to falsify the MTU hypothesis.

**Pass criteria:** never claim "link B drops SYNs" when SYNs succeeded; never shrink global MTU blindly.

### Lab 6 — Misleading Backend Health Probe

**Input:** `/healthz` returns 200 on B1/B2/B3; `/v1/orders` returns 500 only on B2; LB per-attempt logs and B2 app logs show DB pool wait.

**Tasks:** build an attempt ID → backend → status → timings → DB metrics table; explain why `/healthz` doesn't represent business routes; separate app/backend 500s from LB-emitted 502/504s; propose better readiness/monitoring without overloading the DB.

**Answer:** B2 is unhealthy on the business path, not necessarily losing network packets.

### Lab 7 — Retries Masking First-Attempt Failures

**Input:**

~~~text
r100: attempt1 -> B2 timeout; attempt2 -> B3 200; final 200.
r101: attempt1 -> B1 200; final 200.
r102: attempt1 -> B2 timeout; attempt2 -> B2 timeout; final 504.
~~~

**Tasks:** count 3 logical requests, 5 upstream attempts, 3 failed attempts, and 1 client-visible failure (hypothetical dataset). Calculate **logical request** vs. **upstream attempt** failure rates, explain why they differ, and state risks for non-idempotent POST retries.

**Answer:** logical request failure = `1/3 ≈ 33.3%`; upstream attempt failure = `3/5 = 60%`. Note this tiny sample is illustrative, not a reliable production estimate.

### Lab 8 — Incident Report with Falsifying Tests

**Prompt:** at 03:15 UTC, 12% of HTTP requests fail. Dashboards show rising node retransmissions, rising NAT pool B allocation errors, and a 504 spike on `backend-4`. No request→flow→NAT→backend join exists yet.

**Tasks:**

1. Write at least **three hypotheses**: ECMP path loss, NAT B allocation, `backend-4` slow/failing.
2. Specify missing data needed for each: router per-flow/next-hop, NAT mapping/alloc counters, LB attempt logs/backend timings.
3. Design 2–3 controlled comparisons plus clock/uncertainty checks.
4. Write an honest conclusion given only aggregate metrics.
5. Propose changes only after naming owner and rollback.

**Pass criteria:** never infer a branch solely from 12%, call aggregate TCP retransmits proof of ECMP, or blame all errors on NAT B just from rising NAT counters.

## 20. Twenty-Five Self-Check Questions and Answers

**Q1.** Why doesn't one successful `curl` disprove an unstable ECMP branch?

**Answer:** `curl` may hash its 5-tuple onto a healthy branch. Fresh flows with different IPs/ports or at different times can hit the failing branch; `n=1` is insufficient.

**Q2.** Does an exact 25% error rate prove one of four ECMP links is bad?

**Answer:** No. Weighted LB, canaries, NAT egress pools, unstable backends, or DNS selection can produce 25%; you need explicit flow→branch mapping.

**Q3.** Why does changing TCP source port sometimes switch paths?

**Answer:** ECMP hashes or L4 LB/NAT selectors may include L4 ports in the 5-tuple. However, many devices hash L3-only or outer tuples, so port changes don't guarantee path changes.

**Q4.** Does a single flow always stay on the same next-hop forever?

**Answer:** Not unconditionally. Most ECMP is sticky per flow, yet route churn, resilient hashing, flowlets, or per-packet balancing can shift it; check the device.

**Q5.** Why can traditional traceroute show a path production flows never take?

**Answer:** TTL probes often vary source/dest ports or hash inputs, sending each probe over a different next-hop, while control-plane ICMP replies may drop even when forwarding works.

**Q6.** Does `* * *` at hop 4 while hop 5 and the destination reply prove hop 4 drops user packets?

**Answer:** No. TTL-exceeded replies may be rate-limited/filtered; check end-to-end traffic and interface counters/captures.

**Q7.** When SNAT happens before an ECMP router, which source port might the hash use?

**Answer:** The post-NAT translated source port (or other fields), not the app's inside source port; inspect NAT mappings and router hash config.

**Q8.** Does high `nf_conntrack_count` mean NAT is out of source ports?

**Answer:** No. Conntrack occupancy differs from NAT port allocation, and NAT may sit on an external gateway. Check per-pool allocation failures and translated tuples.

**Q9.** Why isn't knowing public egress IP B enough to conclude NAT node B is broken?

**Answer:** Multiple devices can share an IP/pool, and a peer ACL can block IP B specifically. Inspect NAT device/state logs and peer ACL logs.

**Q10.** SYN reaches the server and the server sends SYN-ACK, yet the client sees nothing—what should you inspect?

**Answer:** Return path, NAT reverse state, asymmetric routing, firewalls/ACLs, and capture completeness; map translated tuples across both ends.

**Q11.** Why doesn't a 200 backend health probe rule out a failing backend?

**Answer:** Health probes often test only basic liveness, skipping business routes, DBs, auth, upstream TLS, or dependencies; per-backend request metrics/logs are needed.

**Q12.** Does HTTP 504 from a gateway prove the backend emitted HTTP 504?

**Answer:** No. Gateways emit 504 on upstream connect/response timeouts; inspect upstream status/errors and attempt logs.

**Q13.** Does a final 200 response rule out a failing backend?

**Answer:** No. LBs/clients may retry from a failing backend to a healthy one; inspect per-attempt logs, retry counts, and latency.

**Q14.** Can one HTTP/2 connection carrying 100 requests test 100 ECMP next-hops?

**Answer:** No. All streams share one TCP 5-tuple and normally stay on one ECMP branch. Testing flow distribution requires independent flows with varied hash-relevant tuples.

**Q15.** Why can downstream HTTP/2 stay healthy while gRPC returns `UNAVAILABLE` from one backend?

**Answer:** L7 proxies maintain separate upstream connections/routes and gRPC channels handle retries/`GOAWAY`/draining independently without breaking the downstream TCP socket.

**Q16.** `getent` returns a different IP than a Java request logs—what can you conclude?

**Answer:** Not enough to blame DNS; JVM/custom resolver caches, proxy resolution, connection reuse, and timestamps can differ. Log the actual remote IP of real requests.

**Q17.** With `p=5%` and 20 independent flows all succeeding, what is the chance of missing the bad branch?

**Answer:** `0.95^20 ≈ 35.8%`. Twenty successes do not rule out a 5% bad branch.

**Q18.** Do 0 failures in 100 independent trials prove the failure rate is 0?

**Answer:** No. Under constant-probability independent Bernoulli trials, the rule-of-three 95% one-sided upper bound is ~`3%`; correlated trials make even that invalid.

**Q19.** Why measure sample size by flow for ECMP yet by attempt for L7 backends?

**Answer:** ECMP usually hashes per flow, whereas L7 LBs route per request/attempt. One connection carries many requests, and retries create multiple attempts—changing the statistical unit.

**Q20.** What does `curl --resolve` preserve when testing a specific destination IP?

**Answer:** It keeps the URL hostname intact for HTTP `Host` and TLS SNI/hostname verification while overriding curl's address resolution—though behind a proxy, the origin may not be pinned as intended.

**Q21.** Is `curl -k` valid to rule out TLS trust issues?

**Answer:** No. It disables certificate verification, alters the security contract, and hides the exact bug. Inspect chains/SNI/truststores along an equivalent path.

**Q22.** Does `tcp.analysis.retransmission` prove the network dropped packets?

**Answer:** Not alone. Wireshark flags packets heuristically; ACK loss, reordering, capture gaps, and offloads cause false flags. Cross-check peer captures and flow counters.

**Q23.** When only one egress IP shows high errors, what are the top two hypotheses?

**Answer:** NAT allocation/state/pool issues vs. a peer-side ACL/allowlist blocking that IP, plus routing/return-path checks. Inspect NAT translation/error metrics and peer logs.

**Q24.** What proves next-hop B is genuinely failing?

**Answer:** Device flow→next-hop telemetry, same-time/same-traffic control on next-hop A, per-link drop/CRC/ACL counters or two-point captures, and verified absence of confounders/capture drops.

**Q25.** When both ECMP branch B loss and slow `backend-B2` fit the dashboard, what should you do?

**Answer:** Never guess from the aggregate dashboard. Join request→flow→NAT→LB upstream attempt; inspect per-next-hop captures/counters alongside per-backend logs/queues/timings. Design a falsifying probe with the owner without blind config edits.

## 21. ECMP/NAT/Backend Branch Incident Report Template

~~~text
INCIDENT:
  ID / Owner / Severity / affected services & users:
  Symptom and exact error/status/cause chain:
  Start/end UTC, event vs ingest time, source clock offsets:
  Scope: clients, zones, nodes, IP families, app routes:
  Change timeline: deploy, route, NAT, firewall, LB, DNS, certificates:

SERVICE & REQUEST:
  Client process/pod/node/namespace/zone:
  URL scheme/hostname/port/method/route template:
  DNS A/AAAA and actual selected destination IP:
  Client library/HTTP version/TLS SNI/proxy policy:
  Connection new/reused; HTTP2/gRPC stream or QUIC ID if available:
  Request/trace ID; retry attempts; client-visible final status:

FLOW & NETWORK:
  Original TCP/UDP 5-tuple, direction, timestamps:
  ECMP device/group and hash inputs (known/unknown):
  Verified next-hop/path from device telemetry:
  NAT device/pool/translated source IP:port / DNAT mapping:
  LB downstream connection ID:
  LB upstream tuple and selected backend per attempt:
  Peer source/target IP family; return path:

EVIDENCE & DATA QUALITY:
  Logs with request/attempt/connection IDs:
  Metrics exact query, labels, window, sample counts, resets:
  Per-next-hop interface errors/discards, route changes:
  NAT allocation/state/port utilization and peer ACL logs:
  Backend health, upstream connect/response timings, version:
  Pcap interface/namespace, filter, snaplen, capture loss/offload:
  Two-point capture packet IDs/seq/ACK/RST and clock uncertainty:
  Trace sampling and missing-span limitations:

CONTROLLED SAMPLES:
  Unit: HTTP request / TCP flow / NAT mapping / upstream attempt
  Control population & suspected population:
  Sample sizes, errors, traffic weights:
  Independence/stickiness assumptions:
  Observed fail rates and uncertainty:
  Source/destination/route/time conditions held constant:
  Any test configuration that changed path/protocol:

HYPOTHESES & VALIDATION:
  H1 ECMP next-hop: supporting / contradicting evidence:
  H2 NAT state/egress: supporting / contradicting evidence:
  H3 backend/LB: supporting / contradicting evidence:
  Other causes: DNS/address choice, TLS, QUIC, queue:
  Falsifying test selected (with owner and limits):
  Confirmed facts vs likely vs not established:

NEXT ACTION:
  Measurement or approved remediation:
  Scope/blast radius, risk and rollback:
  Before/after comparison by same units and time windows:
  Capacity/concurrency/retry/idempotency review:
  Artifact ACL, redaction, retention and closure criteria:
~~~

### 21.1. Example Report Avoiding Overclaiming

**Facts:** between 03:10–03:20 UTC, 79/850 TCP connect attempts failed from a Pod cohort. Across 34 failed flows with NAT translation logs, 28 used public IP B. The NAT device logged concurrent allocation failures, though 6 flows lacked per-flow IDs. Peer ACL logs also showed denies for IP B. No flow→ECMP next-hop mapping exists, and backend access logs are absent for most pre-TCP failures.

**Valid statement:**

> Failures observed with NAT logs cluster on public egress IP B, though NAT mapping coverage is incomplete. Two open hypotheses are SNAT allocation/state issues and a peer ACL blocking IP B. Insufficient evidence exists to implicate ECMP next-hops or backends. Next: correlate exact 5-tuples/timestamps against NAT allocation events and peer ACL denies, and establish the full attempt denominator including flows failing pre-translation.

**Invalid statement:**

> There's a 9% error rate so one of ten NAT/ECMP paths is definitely broken—restart NAT and remove `backend-2`.

### 21.2. Post-Evidence Decision Matrix

| Confirmed Diagnosis | Owner-Reviewed Action | Post-Change Verification |
| --- | --- | --- |
| ECMP link B drops/CRC | Inspect physical/optics/queues/ACLs; consider link drain per change plan | Per-link counters, flow→next-hop, connect error rate, load on remaining links |
| Asymmetric return missing state owner | Review routing symmetry/state sync/HA | Two-sided captures/state lookups and flow success across failover |
| Pool B SNAT allocation failures | Capacity/port distribution/timer design review | Per-pool alloc failures, active states, and connect attempts |
| Peer allowlist blocks egress IP B | Sync allowlist per least privilege | Peer denies drop to 0 on valid tuples without altering auth/path |
| `backend-2` app/DB wait | App owner fixes pool leak/rollback/safe drain | Per-attempt status/TTFB/DB wait, traffic redistribution, error rate |
| Upstream TLS mismatch on backend B | Fix CA/SNI/cert/mTLS per policy | Handshake success and cert validation along exact upstream path |
| HTTP/3 UDP branch issue | Investigate UDP NAT/ECMP/QUIC endpoint | QUIC handshake/fallback metrics in matching source/time/protocol scope |

Every before/after comparison must hold **population, request semantics, window duration, error budgets, and sample units** constant. If errors drop afterward while traffic simultaneously shifted zones or entered off-peak hours, confounders must be checked before crediting the change.

### 21.3. Final Checklist

- [ ] Executed only **the** assigned lesson matching `menuLevel2` and chapter scope.
- [ ] Locked service/module, symptom, and UTC time window.
- [ ] Classified errors by DNS/TCP/TLS/HTTP/gRPC and phase.
- [ ] Separated logical requests, connections, flows, NAT mappings, and backend attempts.
- [ ] Collected good/bad controls in the same window under matching conditions.
- [ ] Did not infer ECMP next-hops from source ports without knowing hash inputs/outer tuples.
- [ ] Recorded pre/post-NAT mappings or explicitly marked `UNKNOWN`.
- [ ] Separated NAT device errors from peer allowlist/policy blocks.
- [ ] Got backend assignments from per-attempt upstream logs, not raw percentages.
- [ ] Compared health-probe coverage against real business routes.
- [ ] Reported statistics with sample unit, `n`, independence caveats, and time windows.
- [ ] Recorded capture points/interfaces/filters/snaplen, drops/offloads, and clock sync.
- [ ] Kept raw trace/request IDs out of Prometheus metric labels.
- [ ] Formulated at least two competing hypotheses with falsifying checks.
- [ ] Never disabled firewalls/TLS, flushed conntrack, altered routes, or flooded traffic "to test."
- [ ] Secured owner, change control, rollback, and redacted sensitive data.

## 22. Summary and Rules to Remember

**Isolating an unstable ECMP, NAT, or backend branch begins by finding the *true unit of branching*.**

ECMP typically hashes per flow, potentially over **post-NAT** or outer-encapsulation tuples. NAT depends on stateful translated tuples; single-egress-IP errors can stem from port exhaustion, failover state loss, asymmetric return routing, or **peer ACLs**. Load balancers and backends branch per connection, request, cookie, weight, or retry—and a "healthy" backend can still fail business logic.

To reach sound conclusions:

1. Lock UTC window, true source/target, request ID, phase, and error class.
2. Capture connections/5-tuples, NAT translations, next-hops, and backend/upstream attempts **from real telemetry**, never guessing from percentages.
3. Compare **multiple independent flows or attempts at the right unit**, with controls and load caps.
4. Join app/proxy logs, per-branch counters, traces, and captures **on both sides of the suspect boundary**.
5. Weigh ECMP vs. NAT vs. backend (plus DNS/TLS/proxy/QUIC as needed), targeting checks that falsify each hypothesis.
6. Apply changes only after evidence, owner approval, blast-radius/rollback planning, and verification metrics are in place.

**Final takeaway:** "fails sometimes" does not mean "unmeasurable." Once you measure the **exact flow, exact NAT translation, exact backend attempt, and exact timestamp**, you can prove which branch is unstable without changing configuration by guesswork.
