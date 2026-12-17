# Evaluating Traffic Bursts, Resource Exhaustion, and Queue Growth Over Time

## Learning Objectives

In the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module, the hardest incidents are rarely "total network outage"—they are **errors lasting only tens of seconds during peak demand**. Users may report timeouts at 09:00 while a 5-minute CPU dashboard shows just 42% average; a proxy emits 503 while backends look healthy; or TCP connect succeeds while the HTTP response stalls for 20 seconds. Running a single `ping` after the incident ends easily leads to the wrong conclusion.

**"Evaluating Traffic Bursts, Resource Exhaustion, and Queue Growth Over Time"** requires separating three related yet distinct phenomena:

- **Traffic burst:** a rapid spike in requests, bytes, packets, or new connections over a short interval, sometimes just a few seconds.
- **Resource exhaustion / saturation:** a resource or quota **capping service throughput**—CPU quota, worker/thread pools, file descriptors, ephemeral ports, NAT/conntrack entries, accept backlogs, NIC PPS, disk I/O, or upstream connection pools.
- **Queue growth:** work arriving faster than it is drained/completed over a window, or items held longer due to slow execution. Queue build-up can start **before** timeouts appear and **keep driving latency** even after the burst ends.

A burst does not automatically cause errors if headroom exists; 100% CPU does not prove network congestion; and a growing queue does not pinpoint the root resource unless you know **where the queue sits, arrival vs. departure rates, drop/retry policies, and timing**.

After this lesson, you will be able to:

1. Construct a UTC-aligned timeline covering **arrival rate, completion rate, in-flight work, queue depth, wait time, service time, rejections, timeouts, and retries**.
2. Explain conditionally the relationship between arrival rate \(\lambda\), service rate \(\mu\), backlog \(Q\), and Little's Law \(L=\lambda W\) in relatively steady regimes.
3. Spot **microbursts averaged away** by 1–5 minute scrapes; break down p50/p95/p99 latency, histograms, and high-cardinality cohorts safely.
4. Distinguish **TCP SYN backlog, accept queue, socket send/receive buffers, NIC rings, and qdisc queues** from **proxy pending queues, HTTP worker/thread pools, and DB connection pools**.
5. Identify signals of **CPU throttling, run queues, I/O wait, GC pauses, memory pressure, file-descriptor limits, conntrack capacity, ephemeral port exhaustion, and NAT mapping limits**.
6. Understand **backpressure, bounded queues, deadlines, retries, exponential backoff, and load shedding**, plus how uncoordinated changes trigger retry storms.
7. Read counters and gauges in the right units, knowing when to use **rate/delta** vs. **instantaneous levels**, avoiding treating a single dashboard snapshot as root-cause proof.
8. Run **read-only/low-impact** commands on Linux/Windows/Kubernetes alongside illustrative PromQL and bounded packet captures.
9. Correlate TCP retransmissions, proxy timeouts, upstream timings, server queues/GC, and app statuses across matching flows/requests/times.
10. Design discriminating checks, write **Observed / Configured / Hypothesis** reports, and propose owner-approved changes with canary and rollback.

> **Principle:** "Load spiked then timeouts happened" is merely **temporal correlation**. Proving root cause requires showing **which queue grew first, which resource hit its limit, how it blocked processing, and which symptoms were secondary effects**.

## 1. System Diagram: Every Layer Can Hold a Distinct Queue

An HTTPS request to a backend can queue at multiple stages:

~~~text
Client load generator / users
   |
   | request arrival λ(t), connection attempts, DNS, TCP/TLS
   v
Cloud / Edge LB
   | L4 connection limits / target selection / possible retry
   v
Ingress / reverse proxy
   | downstream connection pool, accept backlog, worker
   | upstream connection pool + pending request queue
   v
Service / Pod backend
   | OS TCP accept queue -> app worker/event loop/thread pool
   | in-process request queue / executor queue
   v
Downstream dependency
   | DB connection pool queue / disk I/O / RPC queue
   v
Response through proxy / LB to client
~~~

**Not every deployment implements every queue under these exact names.** Async event loops schedule work differently from thread-per-request servers; cloud LBs vary by L4/L7 mode and quotas; a service-mesh sidecar adds an extra upstream TCP pool and pending queue. Start every incident investigation with the **actual topology** and where instrumentation exists.

### 1.1. Why an Application-Layer Bottleneck Looks Like a Network Failure

If an app stalls requests in its worker queue too long, clients throw `Read timed out` even while TCP handshakes, TLS, and routing are flawless. Conversely, when a NIC RX ring drops packets, the app never sees requests even with CPU under 30%. Both push p99 latency up, yet the **bottleneck location** is completely different.

### 1.2. Layer Table: What Waits Where?

| Location | Queue / Limit Unit | Observable Signals | Does Not Prove by Itself |
| --- | --- | --- | --- |
| NIC RX/TX | Descriptors/ring, packets/bytes | Interface drop/error counters, ring occupancy if exposed | App worker pool exhausted |
| Linux qdisc | Packet backlog, drops, requeues | `tc -s qdisc` | IP routing itself is wrong |
| TCP SYN / handshake | Pending embryonic connections | SYN retransmits, TCP ext counters, `SYN-RECV` | Application accepted the request |
| TCP accept queue | Completed handshakes awaiting `accept()` | Linux `ss -lnt` `Recv-Q`/`Send-Q` per kernel | All HTTP requests queued there |
| Socket send/receive buffers | Bytes buffered in kernel | TCP window, `skmem`/`Recv-Q`/`Send-Q` | App worker processed payload |
| Proxy upstream pool | Connections/pending requests | Pending requests, cx overflow, 503/504, connect timing | Backend network dropped packets |
| App executor | Tasks waiting/running | Queue depth, active threads, rejections | CPU is at 100% |
| DB pool | Tasks waiting for a free connection | Pending acquisition, timeouts, active/idle pool | DB server CPU is 100% |
| Storage | I/O requests, latency | `await`/util/IO pressure, app dependency timing | DNS error or TCP reset |
| NAT/conntrack | Mappings/state table | Allocation failures, insert/drop counters | App TCP accept queue full |

### 1.3. One Request Can Wait in Multiple Queues

A request may wait 150 ms in an upstream connection pool, 500 ms in an app executor, and 700 ms in a DB pool—plus network RTT, TLS, serialization, and response transfer. **Never sum per-hop p99s to estimate end-to-end p99**: distributions correlate and quantiles are non-additive. Use end-to-end traces or compatible histograms.

## 2. What Are Bursts, Saturation, and Backlogs?

### 2.1. A Burst Does Not Equal Sustained Overload

Suppose normal traffic is 300 requests/second (RPS), spikes to 1,500 RPS for 3 seconds, then drops back to 300 RPS. If the system sustains 2,000 RPS, that burst may build zero queue. If capacity is only 600 RPS, excess arrivals accumulate as backlog.

Always specify units: **requests/s, new connections/s, active connections, packets/s (PPS), bytes/s (Mbps), RPCs/s, queries/s**. Low Mbps does not guarantee headroom when traffic consists of **many tiny packets**, or when high new-connections/s saturates TLS handshakes or conntrack despite low bandwidth.

### 2.2. Saturation Does Not Require 100% CPU

If a 32-thread worker pool blocks waiting on the DB, app CPU stays low. If a Pod has a 500-millicore CPU quota on a 64-core node, node CPU average stays low while the Pod suffers **CFS throttling**. If ephemeral ports or NAT mappings run dry, CPU and NIC have plenty of headroom while new connections fail.

### 2.3. Queue Build-Up Is a Time-Series Signature

A steadily rising queue means **arrival rate exceeded departure rate during that window** or consumers stalled. Yet **queue depth = 0** does not guarantee zero overload: a bounded queue **drops/rejects immediately when full**, upstream backpressure may stall arrivals before the queue, or metrics may monitor the wrong queue.

### 2.4. Systems Under Load Exhibit at Least Three Outcomes

1. **Served on time:** completes within deadline, stable latency.
2. **Held in queue:** backlog grows, tail latency climbs, timeouts follow later.
3. **Rejected/dropped early:** 429/503, connection refused/reset, SYN drop, or buffer overflow. Effective load shedding can **keep queues flat while rejections rise**, protecting admitted requests.

Never declare "fixed" just because rejections dropped after raising queue size if p99 latency and timeouts surged instead.

## 3. Quantitative Model: Arrivals, Service, and Queue Depth

Let \(A(t_0,t_1)\) be jobs arriving in the window, \(D(t_0,t_1)\) jobs completing/leaving, and \(R(t_0,t_1)\) jobs rejected/dropped/abandoned. For a **well-defined queue** with consistent accounting:

\[
Q(t_1) \approx Q(t_0)+A(t_0,t_1)-D(t_0,t_1)-R(t_0,t_1).
\]

If metrics count only admitted jobs into `A`, jobs rejected pre-queue **are not in `A`** and must not be subtracted again. Real queues also add retries, requeues, and partial completions.

### 3.1. Arrival Rate \(\lambda\) and Effective Service Rate \(\mu\)

\[
\lambda \approx \frac{\text{requests arrived}}{\Delta t},
\qquad
\mu_{\text{observed}} \approx \frac{\text{requests completed}}{\Delta t}.
\]

**Separate \(\mu_{\text{observed}}\) from maximum service capacity.** Under light traffic, low completion rate doesn't mean the service can't go faster. Only when the queue stays populated/saturated does observed completion rate estimate effective capacity under those conditions.

### 3.2. Backlog Accumulation Example

Suppose a service normally sustains ~600 RPS under current conditions:

~~~text
0–20 seconds:
  arrival λ=900 RPS, service μ=600 RPS
  backlog grows by roughly (900-600) × 20 = 6,000 requests

After 20 seconds:
  arrival drops to λ=300 RPS, service still handles 600 RPS
  backlog drains at roughly (600-300)=300 requests/s
  drain time ≈ 6,000 / 300 = 20 seconds
~~~

This is an **idealized model**: no queue cap, no timeouts/aborts/retries, no GC slowdown, and no priority shifts. Real queues might cap at 1,000 and reject 5,000, or clients time out while servers waste cycles on late work. Never promise a 20-second recovery solely from this math.

### 3.3. Post-Burst Queue Drain Time

Once post-burst arrivals \(\lambda_{\text{after}}\) fall below effective capacity \(\mu\):

\[
T_{\text{drain}} \approx \frac{Q_{\text{remaining}}}{\mu-\lambda_{\text{after}}}.
\]

Useful only if \(\mu\) is fairly steady and work items have similar service cost. If \(\lambda_{\text{after}} \ge \mu\), the queue never drains under this model. If service time degrades with queue length or downstream contention, use more detailed measurement.

### 3.4. Little's Law \(L=\lambda W\) and Its Limits

In a relatively **steady system, measuring the exact same work items over a long enough window**:

\[
L=\lambda W,
\]

where \(L\) is mean jobs in the system, \(\lambda\) is steady throughput, and \(W\) is mean time in the system. For instance, 500 RPS throughput with 0.2s average in-flight time gives \(L \approx 100\) requests.

**Never apply Little's Law mechanically to a 5-second non-steady burst**, nor multiply HTTP proxy queue depth by DB query throughput across mismatched units. Keep boundaries consistent: waiting queue only vs. whole system (queue + in-service).

### 3.5. Why Does Wait Time Spike Nonlinearly Near Saturation?

In a simple M/M/1 queue (Poisson arrivals, exponential service, single server, utilization \(\rho=\lambda/\mu\)), mean time in system is \(W=1/(\mu-\lambda)\) for \(\rho<1\). As \(\lambda\) nears \(\mu\), wait time explodes. This is an **illustrative model**, not a literal predictor for multi-worker proxies, bounded queues, heterogeneous payloads, or autoscaling systems.

### 3.6. Queue Capacity, Queue Depth, and Drop Policy

Three distinct questions: how many items are queued right now; what is the max capacity; and when full, does it **drop newest/oldest, block producers, reject HTTP, spill to disk, or shed load**? `queue=100` out of `capacity=100` means something completely different from `100` out of `10000`. Always document both configured limit **and** overflow policy, not just the depth gauge.

## 4. Reading Latency and Errors Without Being Fooled by Averages

### 4.1. Breaking Down Request Latency by Stage

~~~text
Client request
   | DNS lookup
   | TCP connect
   | TLS handshake
   | request write/queue at proxy
   | upstream connect / pending pool
   | backend queue + service/DB work
   | response bytes arrive
   v
Client completes or times out
~~~

When a client reports a 10-second timeout, determine whether it was **connect timeout, TLS timeout, response header/read timeout, or overall deadline**. Many libraries enforce one overall budget across the pipeline; a 10-second client timeout does not prove 10 seconds were lost on the wire.

### 4.2. Tail Latency p95/p99

A burst might stall 1% of requests for 15 seconds while 99% finish in 100 ms. Mean latency looks tiny while p99 screams. Report **p50, p95, p99, or histogram buckets** alongside total counts in the window. With only 20 samples, p99 is noisy; never report p99 "to millisecond precision" on tiny sample counts.

### 4.3. Never Average Percentiles

If replica A has p99=5s on 10 requests and replica B has p99=100ms on 100,000 requests, \((5s+100ms)/2\) is **not** the fleet p99. You must **merge raw samples or compatible histogram buckets**. In classic Prometheus histograms, sum buckets over the desired labels first, then call `histogram_quantile`—never average per-Pod p99s.

### 4.4. Error Rates Can Lag Behind Queues

Sample timeline:

~~~text
09:00:00  arrival_rate increases
09:00:03  active workers at configured max
09:00:05  pending queue starts growing
09:00:12  request wait p99 exceeds SLO
09:00:20  client 20s deadlines begin expiring
09:00:25  proxy 503/504 increase
09:00:35  arrival_rate recovers, queue still draining
09:00:55  latency returns to baseline
~~~

Inspecting metrics only at 09:00:40 sees the burst already gone while timeouts stay high. **The lag between leading signal and trailing error** is a key diagnostic clue; preserve event timelines rather than looking only at current state.

## 5. Measurement Frequency: Microbursts Vanish in Averages

### 5.1. How a One-Minute Average Hides 5 Seconds of Overload

An interface carries 100 Mbps for 55 seconds and bursts to 1 Gbps for 5 seconds. The 1-minute average is:

\[
\frac{55\times100+5\times1000}{60}\approx175\ \text{Mbps}.
\]

A `175 Mbps` dashboard looks safe on a 1 Gbps link, yet for 5 seconds the link hit line rate, triggering qdisc/ring drops or bufferbloat. Inspect **short-window max/percentiles, packet drops, queue occupancy, and spike timestamps** instead of 5-minute averages alone. You don't need 1 ms polling everywhere—match resolution to risk and overhead.

### 5.2. Four Different Timestamps in One Chart

| Timestamp | Meaning | Investigative Consequence |
| --- | --- | --- |
| Event time | When the packet/request/GC pause occurred | Requires UTC/clock alignment |
| Scrape time | When monitoring polled | Spikes between scrapes can vanish |
| Aggregation window | Range used to average/rate | Long windows smooth out bursts |
| Alert evaluation/notification | When rule fired/notified | Often trails the root event |

A counter scraped every 30s detects **that total drops rose**, without revealing which exact second they occurred. A gauge like queue depth spiking and draining between scrapes can **disappear completely**. Detecting microbursts requires finer-grained histograms, short intervals, or event logs/triggers at the right hop with bounded overhead.

### 5.3. Counters, Gauges, and Histograms Have Different Semantics

- **Counter:** `requests_total`, `errors_total`, `dropped_packets_total`. Use delta/rate over a window, handling process resets/restarts.
- **Gauge:** current queue depth, active connections, busy workers, CPU usage. Do not apply `rate()` to gauges like counters; use min/max/avg/point-in-time as needed.
- **Histogram:** duration/size distributions; aggregate buckets only when schemas/labels align.
- **Event log/trace:** individual timeouts, rejections, queue waits, DNS failures, deployments/restarts. Subject to sampling/drops, so verify coverage.

### 5.4. Stratify to Avoid Simpson's Paradox

A 40% fleet CPU average can hide 1 Pod pegged at 100% and 9 Pods at 33%. Likewise, one hot AZ or LB target can absorb skewed traffic while fleet SLOs look fine. Group intermittent errors by **replica, AZ/zone, node, source CIDR, endpoint, HTTP route, protocol, client type, and connection age**, avoiding unbounded-cardinality labels (user ID, raw IP, request ID).

### 5.5. Compare Before, During, and After

Include a pre-burst baseline, arrival ramp, queue growth, error peak, and drain phase. Avoid zooming strictly onto the error window and missing **leading signals**. Record UTC timestamps, app timezones, clock skew, and rollout/autoscale timestamps so deployments aren't confused with root causes.

## 6. TCP: SYN Backlog, Accept Queue, and Socket Buffers Are Distinct

On Linux, an inbound TCP server connection passes through distinct kernel limits before the app handles HTTP:

~~~text
Client SYN
   |
   v
Kernel TCP handshake state (SYN backlog / SYN cookies behavior)
   |
Client final ACK
   |
   v
Established connection waiting in accept queue
   |
Application accept() returns socket
   |
   v
App reads request / worker/event loop / downstream
~~~

Handshake and queue mechanics vary by kernel, SYN cookies, TCP Fast Open, socket options, LBs, and offloads. **Never treat this as an immutable universal FIFO across all OSes.**

### 6.1. SYN Backlog ≠ Accept Backlog

- **SYN backlog:** tracks incomplete handshakes in normal TCP flow; SYN cookies change how overload behaves.
- **Accept queue:** holds completed handshakes awaiting `accept()`, capped by effective backlog derived from app `listen(backlog)` and kernel limits.
- **Application request queue:** waiting *after* the socket was accepted/read; lives in app/proxy memory and does not show up as TCP listen `Recv-Q`.

If the accept queue overflows because the app stalls calling `accept()`, clients time out or retransmit depending on `tcp_abort_on_overflow`, SYN cookies, and LB/proxy behavior. Never diagnose accept-queue overflow from a TCP timeout alone.

### 6.2. What Does Linux `ss -lnt` Show?

On modern Linux, for **LISTEN** sockets, `Recv-Q` typically reports connections waiting in the accept queue and `Send-Q` reports the effective listen backlog limit per kernel reporting. This **is not** queued HTTP requests or pending un-ACKed SYNs.

~~~bash
# Inspect LISTEN sockets without modifying config.
ss -lnt

# Only when authorized to inspect process names:
ss -lntp
~~~

Seeing LISTEN `Recv-Q` near `Send-Q` during errors is a **lead to cross-check** with TCP overflow counters and app accept rates—not proof of router drops. On `ESTAB` sockets, `Recv-Q`/`Send-Q` measure queued bytes, **completely different semantics from LISTEN**.

### 6.3. SYN Retransmissions Are Only a Packet-Level Signal

Client captures showing SYN retransmissions without SYN-ACK can indicate network/firewall drops, backend SYN backlog/state exhaustion, LB target issues, return-path loss, or capture drops. Confirm with **backend ingress captures, TCP counters, listener state, and reply checks**. Never blame the accept queue before proving SYNs actually reached the backend.

### 6.4. SYN Cookies Do Not Mean "Not Overloaded"

With SYN cookies enabled, the kernel omits full handshake state during pressure. Rising SYN cookie counters mean SYN backlog pressure occurred—from valid spikes, bots, or kernel tuning. **Never declare a SYN flood** solely from SYN cookie counters, nor assume passing SYN cookies means the backend app is healthy.

### 6.5. Receive Window and Congestion Window

TCP tracks the **receiver advertised window** (receiver buffer headroom) and sender congestion window (`cwnd`). Zero-window / window-limited sending can occur because the receiving app isn't draining its socket; retransmissions/RTOs come from packet or ACK loss. **A large `Send-Q` on the sender does not prove WAN congestion** if the receiver app stopped reading.

## 7. NIC Rings, qdiscs, Driver Drops, and PPS Limits

A NIC can saturate on **packets per second (PPS)** despite low Mbps. Microbursts of small packets fill the RX descriptor ring, spike softirq/backlog, or overflow the TX qdisc before overall CPU looks high.

### 7.1. Conceptual Linux Data Path

~~~text
RX: Wire -> NIC RX ring -> driver/NAPI -> kernel processing
    -> IP/TCP socket receive queue -> application

TX: App -> TCP/IP stack -> qdisc/backlog -> driver TX ring -> Wire
~~~

Exact stages vary with drivers, virtual NICs, XDP/eBPF, GRO/GSO/TSO, DPDK, and offloads; `rx_dropped` semantics are driver-specific and do not always mean ring overflow.

### 7.2. Useful Read-Only Counters

~~~bash
# On the exact authorized host/pod node interface.
ip -s link show dev eth0

# Driver-specific counters; may not be supported on all NICs.
ethtool -S eth0

# Qdisc traffic backlog/drops; read-only.
tc -s qdisc show dev eth0
~~~

Take **deltas between `t0` and `t1`**, noting interface/driver/version. `ip -s link`, `ethtool -S`, and `tc` may count **different scopes**—never add/subtract them as one ledger. **Unchanged counters** also do not rule out drops elsewhere (mirrors, hosts, proxies, clients).

### 7.3. `softnet` and CPU Network Processing

On Linux, `/proc/net/softnet_stat` and `/proc/softirqs` help assess network softirq load. `softnet_stat` column layouts vary by kernel version and use hexadecimal values—**never apply one fixed column formula across all kernels**. Use kernel-matched parsers and check IRQ/CPU queue affinity.

### 7.4. Bufferbloat and Queue Delay

Enlarging qdisc/NIC buffers can absorb brief drops yet **inflate queueing delay** if upstream bandwidth is fixed, worsening TCP/HTTP p99. Never treat "raise ring/buffer size" as a default fix. Measure queue depth, occupancy/drops, RTT/retransmits, app deadlines, PPS/Mbps, and shaping/queue policies first.

### 7.5. Never Disable Offloads Just to Make PCAPs Pretty

`tcpdump` on an egress host may show bad checksums from checksum offload or jumbo segments from TSO/GSO; ingress shows GRO coalescing. Disabling GRO/TSO/checksum offload **alters performance**—never do it in production merely to validate a hunch.

## 8. Conntrack, NAT Mappings, and Ephemeral Port Exhaustion

Applications opening thousands of outbound sockets through SNAT/NAPT, proxies, or cloud NAT gateways can exhaust **ports, mappings, or conntrack tables**, failing new connections while existing ones and CPU stay healthy. Identify the **exact exhausted resource** instead of saying "ran out of connections."

| Limit Point | Actual Resource | Signals to Verify |
| --- | --- | --- |
| Local ephemeral ports | OS-assignable source IP:port per remote tuple | `EADDRNOTAVAIL`, bind/connect failures |
| NAT translation port pool | Translated public IP:port per dest/protocol per NAT rules | Gateway allocation failures, drops |
| Firewall conntrack table | Session entries per table/zone | Insert failures, drops, full/eviction counters |
| Process file descriptors | Per-process open handles/sockets | `EMFILE`, `Too many open files` |
| Proxy upstream pool | Active connections and pending borrow queue | Pool pending/timeout/overflow |
| TCP accept queue | Established sockets awaiting `accept()` | LISTEN `Recv-Q` near effective backlog |

### 8.1. Port Exhaustion ≠ Conntrack Exhaustion

A NAT gateway can have plenty of conntrack table slots yet run out of port mappings for **one hot destination IP:port**. Conversely, conntrack can fill up even while port pools have space. Limits depend on NAT allocator rules, source IP pool, protocol, destination tuple, and cloud SKU. **Never assume a hard cap of 65,535 total NAT sessions**, as source ports can often be reused across distinct remote destinations.

### 8.2. Read-Only Linux: Checking Ranges and State

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range

# Only when kernel/module/netns exposes these files:
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# Socket-level snapshots; can be expensive on hosts with huge socket counts:
ss -s
ss -tn state time-wait | head -n 30
~~~

Take **counter deltas between `t0` and `t1`** alongside exact `errno` and connection creation rates. Missing conntrack files may mean the module isn't loaded, netns/permission differences, or a cloud/eBPF dataplane—it **does not** prove no NAT exists.

### 8.3. Many `TIME_WAIT` Sockets Alone Do Not Prove Port Exhaustion

`TIME_WAIT` is normal TCP closure state for short-lived connections. Port exhaustion requires pairing `TIME_WAIT` counts with **local port range, actual allocation errors, destination mix, NAT reuse behavior, and connection failures**. Never edit global TCP timeouts, port ranges, or reuse sysctls mid-incident.

### 8.4. Cloud NAT Limits Have Product-Specific Scope

Managed NAT gateways enforce active-connection, port-allocation, and packet-drop quotas per product/SKU. One subnet, public IP pool, or destination can fail while others stay healthy. Check exact NAT gateway resource, destination IP:port, window, and cloud metric definitions rather than applying Linux conntrack rules blindly.

### 8.5. HTTP Keep-Alive Strongly Impacts NAT and Port Pressure

If a rollout disables HTTP connection reuse, **requests/s may stay flat while new TCP/TLS connections/s skyrocket**, overloading port allocators, accept queues, and TLS CPU. Track new-connection rates, active connections, and connection lifetimes **separately** from HTTP RPS. Steady bandwidth does not rule out port exhaustion.

## 9. Proxies and Load Balancers: Pending Requests vs. Active Connections

A reverse proxy can accept downstream TCP/TLS cleanly yet **fail to acquire an upstream connection** because the pool is full, targets are unhealthy, circuit breakers tripped, or the pending queue maxed out.

~~~text
Client downstream TCP/TLS established
       |
       v
Ingress route selection
       |
       v
Upstream connection pool
       +-- active connections >= limit?
       |        |
       |        +-- queue pending acquisition/request
       |                  |
       |                  +-- deadline/queue full -> 503/504/reset
       |
       +-- available -> selected backend -> application
~~~

### 9.1. Separate Four Proxy Metric Sets

1. **Downstream:** new/active connections, HTTP request rate, downstream closes.
2. **Upstream connection pool:** active/idle/pending connections, connect wait, connect failures.
3. **Upstream requests:** active/pending/retries, circuit breakers/overflows, per-route/cluster/target.
4. **Responses:** status codes, response flags/details, connect time, TTFB, and total duration.

Envoy, HAProxy, Nginx, and cloud L7 LBs use different metric names and semantics across versions/modules—never assume identical fields everywhere.

### 9.2. Proxy HTTP 503 Is Not Always Backend HTTP 503

| Signal | Competing Causes | Discriminating Check |
| --- | --- | --- |
| Proxy 503 | No healthy upstream, circuit breaker, queue overflow, local reply | Proxy response code details, backend selection |
| Proxy 504 | Upstream connect vs. read timeout | Connect vs. response wait, deadlines |
| HTTP 429 | Rate limiting / load shedding | Policy scope, rejected counters |
| Downstream RST | Proxy reset, local policy, peer close | RST origin, proxy stream logs |
| Client read timeout | Queueing at proxy/app/dependency, lost reply | Request timeline and backend logs |
| Backend 200, proxy 503 | Separate retry/attempt, proxy local error, clock skew | Request IDs, attempt list, selected target |

### 9.3. How Upstream Queues Cause Client Timeouts

If a pool caps at 100 connections and all 100 are busy, pending acquisitions climb; clients can hit a 3-second timeout before any request even reaches a backend. **Backend access logs showing no request** is expected here—do not claim a firewall dropped packets just because backend logs are empty.

### 9.4. Never Raise Queue Size Unboundedly

Bumping a pending queue from 100 to 10,000 may lower immediate 503s yet **push wait times past client deadlines**, forcing servers to execute already-abandoned work while spiking memory. Proper options include **bounded queues, rate limiting, load shedding, adaptive concurrency, or scaling bottlenecks**—chosen via measurement and change review.

### 9.5. Retry Storms Amplify Load

If a proxy retries each client call 3 times, backends see **multiplied upstream attempts/request**; as timeouts spread, retries add even more load in a feedback loop. Measure **original RPS**, **upstream attempts/s**, **retry ratio**, and **errors by attempt**. Enforce bounded retry budgets and jittered backoff respecting idempotency and deadlines—never leave unlimited retries on.

## 10. App Workers, Event Loops, and Downstream Pools: Post-TCP Bottlenecks

### 10.1. Worker Pools and Request Queues

An app may accept TCP sockets cleanly yet have `active workers` maxed out, queueing tasks in an executor. If workers are blocked on DB calls, raising CPU limits won't help. Track **busy workers, queue depth/capacity, oldest queued item age, task rejections, and service time**.

### 10.2. One Event-Loop Core Saturated While Node CPU Looks Low

On a 32-core host, a single event-loop thread pinned at 100% of one core looks like just a few percent total CPU. One synchronous blocking call on an event loop stalls many concurrent streams. Measure **per-thread CPU, event-loop lag, and blocking operations** rather than node-average CPU.

### 10.3. Metrics Have Distinct Units

| Metric | Unit | What It Reflects |
| --- | --- | --- |
| Active worker threads | Threads | Busy or running workers per implementation |
| Executor queued tasks | Tasks | Work not yet picked up by a worker |
| HTTP in-flight requests | Requests | Unfinished requests (not solely waiting) |
| DB pool active connections | DB connections | Leased connections |
| DB pool pending acquisitions | Waiters | Tasks blocked waiting for a DB connection |
| Rejected tasks | Count/rate | Work refused by queue/policy |
| Queue wait time | Seconds | Time before processing starts |
| Service time | Seconds | Execution time after a worker starts |

### 10.4. Stage Timestamps Beat Total Duration Alone

~~~text
request_received_at
queue_entered_at
worker_started_at
db_pool_acquire_started_at
db_pool_acquired_at
upstream_response_received_at
response_completed_at
~~~

If total duration is 12 seconds and 11 seconds sits in DB pool wait, remediation differs completely from 11 seconds of network RTT. Enable tracing/logging selectively with PII/token redaction—never paste request bodies into tickets.

### 10.5. Backpressure, Admission Control, and Late Work

When downstream dependencies slow down, producers must slow down or **shed load early**. Bounded queues trade higher 429/503 rejections for healthy latency on admitted calls; unbounded queues risk OOM crashes. If a client cancels at 3s while the backend keeps running for 30s, capacity is wasted on **late work**. Check cancellation propagation and idempotency before tuning limits.

### 10.6. Adding Threads Can Worsen Contention

With a DB pool capped at 30 connections, raising workers from 100 to 1,000 merely grows acquisition queues, memory use, and context-switch overhead. Increase concurrency only after proving **workers themselves are the bottleneck** and downstream dependencies have headroom.

## 11. DNS, TCP, TLS, HTTP, and Dependencies: Load Hits Different Layers Differently

A spike in **new connections/s** hits DNS resolvers, NAT allocators, accept queues, and TLS crypto CPU even if HTTP RPS stays flat. Conversely, an HTTP/2 socket carries many concurrent streams, hitting stream concurrency and flow-control limits despite low new TCP connections/s.

| Error/Symptom | Stage to Check | Does Not Prove |
| --- | --- | --- |
| `UnknownHostException` | Resolver/cache/search domain DNS | TCP SYN ever reached backend |
| `Connect timed out` | TCP SYN/SYN-ACK, NAT, listener, route | HTTP app is slow |
| `Connection refused` | TCP RST from origin/listener/firewall | DNS is wrong |
| `TLS handshake timeout` | TLS accept/crypto/cert/MTU/transport | TCP never connected |
| `Read timed out` | Connected; slow response/queue/backend | DNS outage |
| HTTP 503/504 | Proxy-local vs. upstream response/timeout | Backend returned status |
| gRPC `DEADLINE_EXCEEDED` | Total RPC budget, queue/service/network | Router dropped packets |
| `EMFILE` | Process FD limit | WAN packet loss |

### 11.1. Overloaded DNS Can Prolong Outages

If a DNS resolver times out or returns `SERVFAIL` during a burst, Java can cache **negative lookup results** briefly, keeping errors alive after DNS recovers. Do not confuse cached negative lookups in the JVM with live DNS outages. Compare query/RCODE logs with app resolver timelines.

### 11.2. HTTP/2 and gRPC Max Concurrent Streams

HTTP/2 multiplexes streams, yet servers/proxies cap max concurrent streams; clients queue RPCs waiting for stream slots. `ESTABLISHED` TCP proves socket connectivity, not **available stream capacity**. Inspect pending streams, `SETTINGS`/max concurrent streams, stream resets, and app deadlines per client/proxy implementation.

### 11.3. TLS Handshakes Consume Separate Resources

If keepalive breaks, steady RPS generates surges of fresh TCP/TLS handshakes, spiking crypto CPU and accept pressure. Check handshake timings, session reuse rates, TLS connection rates, and listener capacity before blaming NAT or timeouts.

### 11.4. Never Raise All Timeouts to Cure Overload

Bumping timeouts from 5s to 60s holds sockets, FDs, and threads longer, worsening backlog and FD exhaustion. Adjust timeouts only after measuring **service capacity, queue wait distributions, SLOs, retry budgets, and cancellation**.

## 12. CPU Quotas, Memory Pressure, GC, and I/O Starvation

### 12.1. Low Node CPU Yet Throttled Pods

In containers/Kubernetes, CPU requests and CPU limits are distinct. A Pod capped at 500 millicores hits **its own quota** even while the host node has idle cores. CFS quota enforcement throttles the container, growing worker queues and latency while **node average CPU** stays low.

On Linux cgroup v2, where files exist in the workload's exact cgroup:

~~~bash
# Read-only cgroup v2; depends on permissions/container mounts:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

`cpu.max` shows quota/period or `max`; `cpu.stat` exposes `nr_periods`, `nr_throttled`, and `throttled_usec` where supported. **Never take one snapshot of `nr_throttled` and treat it as "% of requests throttled"**—take deltas over matching intervals and correlate with service latency, queues, and CPU use.

### 12.2. CPU Run Queue and CPU Pressure ≠ HTTP Queue

`vmstat`'s `r` column tracks runnable tasks per platform, not queued HTTP requests. Linux Pressure Stall Information (PSI) measures task stall time due to CPU/memory/I/O contention. **100% CPU does not automatically prove CPU bottlenecking**, since background work may legitimately use idle cycles without hurting app latency; check queue waits, throughput plateaus, runnable pressure, and tail latency.

### 12.3. Memory Usage ≠ Memory Exhaustion

Linux page cache makes memory usage look high while remaining reclaimable. Look for stronger signals: **OOM kills, allocation failures, swap/reclaim activity, memory PSI, process RSS/heap, GC pauses, and latency/queue correlation**. With cgroup v2:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.pressure

# Host scope if kernel supports PSI:
cat /proc/pressure/memory
~~~

Absent `pressure` files may reflect kernel/config/mount differences, not absence of pressure. Cgroup metrics apply only to the **scope where the command runs**, which may differ from the failing Pod's cgroup.

### 12.4. GC Pauses and Growing Request Queues

A JVM under heap pressure spends significant time in GC. During GC safepoint pauses, the app stops calling `accept()`, pushing up LISTEN backlogs and proxy pending requests. Yet **GC pauses aren't automatically the root cause** if slow DB queries held tasks and retry allocations inflated heap pressure. Check event order across app traces, GC UTC timestamps, thread pool queues, and TCP counters.

Qualitative example:

~~~text
09:00:03  DB p99 latency starts increasing
09:00:06  worker pool active reaches max
09:00:08  pending requests rise
09:00:10  heap allocations and GC pauses increase
09:00:18  HTTP deadline exceeded
~~~

Here GC looks like an **effect or amplifier**; blaming GC ahead of the DB lacks evidence.

### 12.5. File Descriptors and Open Sockets

Exceeding a process's soft FD limit causes `accept()`, `socket()`, or log writes to fail with `EMFILE`/`Too many open files`. `ulimit -n` in an interactive shell shows **the shell's limit**, not necessarily the running service's limit. With permission for the exact PID:

~~~bash
# Replace 1234 with the real PID in the exact process namespace:
cat /proc/1234/limits

# Host-wide file handle accounting:
cat /proc/sys/fs/file-nr
~~~

Never blindly raise global FD limits: more FDs simply push exhaustion downstream to conntrack, memory, or backend pools. Check exact open socket/FD counts and error timestamps per process.

### 12.6. Storage/Logging Backpressure Slowing Network Requests

An app doing synchronous structured access logging at 3,000 RPS can stall on disk I/O or log-shipper backpressure while CPU and TCP have ample headroom. Check **disk latency, block I/O, log queues, stdout/stderr pipe blocking, process `iowait`, and service spans**. High `iowait` is only a clue; isolate which volume/process is stalling.

### 12.7. Multiple Saturations Form Feedback Loops

~~~text
DB pool slow
  -> app workers blocked
  -> accept/request queue increases
  -> proxy timeouts
  -> retries amplify inbound attempts
  -> TLS/new connections and GC pressure increase
  -> queue grows faster
~~~

To find the trigger, trace **leading timestamps, per-stage metrics, and falsifying tests** rather than fixing whichever resource looks reddest right now.

## 13. Kubernetes/Cloud: Autoscaling Lag and Shared Bottlenecks

### 13.1. HPA Can React Too Late for a 5-Second Burst

Autoscalers poll metrics periodically; a 5-second burst ends before HPA evaluates, spins up Pods, pulls images, warms runtimes, and passes readiness. **Having HPA configured** does not guarantee microburst resilience; build headroom, bounded queues, or admission/burst handling.

### 13.2. Pod Ready Does Not Guarantee Capacity

Readiness probes keep returning 200 even as worker pools, DB pools, or CPU quotas saturate. If readiness flaps under load, the LB ejects Pods and dumps even more traffic on the survivors. Inspect **ready endpoint counts over time**, per-Pod RPS, CPU throttling, pending queues, and restart/eviction events.

### 13.3. Read-Only Kubernetes and Metrics Commands

~~~bash
kubectl config current-context
kubectl -n shop get pods -o wide
kubectl -n shop get hpa
kubectl -n shop describe hpa api

# Requires Metrics Server installed and read permissions:
kubectl -n shop top pods --containers

# Inspect requests/limits/replicas of the exact workload:
kubectl -n shop get deployment api -o yaml
~~~

Missing `kubectl top` output can stem from Metrics Server, RBAC, or collection lag—never infer CPU=0. Post-incident Pod/replica snapshots also don't show distribution during the burst.

### 13.4. Long-Lived Connections and Load Imbalance

An HTTP/2 or gRPC connection can stay pinned to one target. Scaling from 4 to 8 replicas **does not automatically rebalance existing streams/connections** onto new Pods. Old Pods stay overloaded while new ones sit idle and fleet CPU average stays low. Check per-Pod RPS, active streams/connections, queue wait, and LB target distribution.

### 13.5. Scaling Apps Can Exhaust Shared Dependencies

If each Pod's DB pool max is 30, scaling 4→20 replicas raises potential max DB connections from 120→600 against a 200-connection DB limit. (Illustrative design risk—not every pool opens max eagerly.) Measure **actual active DB connections, pending acquire wait, DB accept limits, and shared NAT quotas** before scaling out.

### 13.6. A Single Node or Zone Can Become an "Island of Failure"

Errors restricted to Pods on one node/AZ suggest NIC PPS/softirq/conntrack limits, noisy-neighbor CPU pressure, or node storage issues. Grouping by node, zone, and Pod exposes pockets hidden by green fleet averages. Never drain production nodes without owner and rollback planning.

### 13.7. Cloud LB Quotas and Metric Granularity

Cloud providers enforce SKU-specific limits on new connections, concurrent connections, target capacity, NAT ports, and throughput/PPS. Verify **exact resource/region/aggregation definitions** instead of assuming defaults across clouds. A 1-minute cloud LB average hides few-second bursts; pair with event logs and connection error counters.

## 14. Linux Toolkit: Bounded Read-Only Measurements

These read-only commands still carry CPU/permission cost on busy hosts. Run in the **exact host/container netns and interface**, log UTC, and never run unbounded loops in production.

### 14.1. Logging UTC and CPU/Process/I/O

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
uptime

# 5 samples 1 second apart; avoid continuous runs during peak load:
vmstat 1 5

# If sysstat is installed:
pidstat -dur 1 5
sar -n DEV,EDEV,TCP,ETCP 1 5
~~~

Note `vmstat`'s first line often reflects averages since boot depending on version, while subsequent lines show intervals. `sar` units and counters vary by version—never confuse packets/s with Mbps. Running a 5-second post-incident check cannot reconstruct historical second-by-second queues.

### 14.2. TCP Listeners, Socket Counters, Interface Queues

~~~bash
# TCP socket summary and LISTEN queue snapshot:
ss -s
ss -lnt

# Kernel TCP/IP counters; read-only:
cat /proc/net/snmp
cat /proc/net/netstat

# Network interface and driver (where supported):
ip -s link show dev eth0
ethtool -S eth0
tc -s qdisc show dev eth0
~~~

In Linux `ss -lnt`, `Recv-Q` is connections awaiting `accept()` and `Send-Q` is effective listen backlog; never apply that interpretation to `ESTABLISHED` sockets. `/proc/net/netstat` exposes counters like `ListenOverflows`/`ListenDrops`/retransmissions depending on kernel. Never blame a single hop drop from one rising counter; take deltas and corroborate with captures/routes/backends.

### 14.3. Cgroup v2 and Pressure

~~~bash
# Where files exist inside the exact cgroup:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/io.pressure

# Host-level PSI when available:
cat /proc/pressure/cpu
cat /proc/pressure/io
cat /proc/pressure/memory
~~~

Record **scope, cgroup version, container ID, and counter resets**. Minimal container images may omit shells or `/proc` views; lacking read access does not prove absence of saturation.

### 14.4. Never Conclude from an Out-of-Window Snapshot

If errors occurred at 09:00:05 and `ss -lnt` at 09:15 shows `queue=0`, the queue could still have been full at 09:00:05. Use time-series metrics or captures/events from the incident window—never launch heavy load tests against production solely to recreate missing historical telemetry.

## 15. Windows: Sockets, Adapters, and Performance Counters Over Time

Windows exposes counters and TCP states differently from Linux. Record Windows version, service/process, NIC, UTC clock, permissions, and intervals before measuring. Never map Linux `softnet` concepts directly onto Windows counters.

### 15.1. Read-Only Commands

~~~powershell
Get-NetIPConfiguration
Get-NetAdapterStatistics

# Can emit many rows on busy servers:
Get-NetTCPConnection -State Established

# Example process; actual name may not be java:
Get-Process -Name java -ErrorAction SilentlyContinue | Select-Object Id,CPU,Handles,WorkingSet64

# Read 5 samples per counter, 1 second apart:
Get-Counter -Counter '\Processor(_Total)\% Processor Time' -SampleInterval 1 -MaxSamples 5
Get-Counter -Counter '\TCPv4\Connections Established' -SampleInterval 1 -MaxSamples 5
~~~

Counter paths can be localized or missing depending on Windows edition/build. `Get-NetTCPConnection` shows socket tuples/states, not **queued HTTP/2 streams** or **app worker queues**. `Get-NetAdapterStatistics` is driver-dependent and not 1:1 with Linux `ip -s link`.

### 15.2. Tie CPU and Handles to the Exact Process

`Get-Process`'s `CPU` column is typically **cumulative CPU seconds**, not instantaneous percent CPU; take deltas over elapsed time or Performance Counters for utilization. `Handles` counts files, sockets, and kernel objects combined—not purely TCP sockets. Pair handle counts with process logs, socket errors, and resource limits when diagnosing FD/handle exhaustion.

### 15.3. Off-Peak Snapshots Cannot Refute Peak Bursts

If HTTP 504s occurred at 09:00 while Windows adapter stats look clean at 09:15, inspect historical ETW/PerfMon/app logs/metrics from the incident window. Do not turn on verbose ETW/packet tracing in production without assessing overhead and privacy. An off-peak TCP probe passing does not clear peak-hour sources/routes.

## 16. Time Series and Illustrative PromQL: Don't Compare Mismatched Units

These queries illustrate patterns; metric names and labels are **hypothetical** aside from standard exporter conventions. Adapt to your Prometheus version, scrape interval, counter resets, histogram type, and actual instrumentation. Never treat empty results as zero.

### 16.1. Separate Arrival and Completion Rates

~~~promql
sum by (instance) (
  rate(app_requests_received_total{job="api"}[1m])
)

sum by (instance) (
  rate(app_requests_completed_total{job="api"}[1m])
)
~~~

Hypothetical example with separate entry/exit counters. In many frameworks `http_requests_total` increments **only upon response completion**, not arrival. Measuring backlog drift requires verifying when the counter increments; never treat completed RPS as arrival rate.

### 16.2. Proxy Error Rate

~~~promql
sum by (instance) (
  rate(http_requests_total{job="ingress",status=~"5.."}[1m])
)
~~~

Assumes a `status` label exists. For error fraction, the denominator must cover **total requests at the exact same hop/window/scope**; never divide ingress 5xxs by backend request counts. 429 rate-limit responses fall outside 5xx yet still signal overload.

### 16.3. Queue Depth Gauge and Sampled Maximum

~~~promql
app_pending_requests{job="api"}

max_over_time(app_pending_requests{job="api"}[5m])
~~~

Queue depth is a gauge—never apply `rate()`. If a queue spikes and drains between scrapes, `max_over_time` will still miss the true peak. Add **queue overflow/rejection counters, wait-duration histograms, and appropriate sampling resolution**.

### 16.4. p99 Latency on Classic Histograms

~~~promql
histogram_quantile(
  0.99,
  sum by (le, instance) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
~~~

Buckets and the `le` label must align on classic histograms; native histograms use different queries. Never average per-Pod p99s into a fleet p99. A 5-minute window smooths out 5-second bursts, while a 10-second window with sparse traffic is noisy—always state sample counts and method.

### 16.5. NIC RX Drops Rate

~~~promql
sum by (instance, device) (
  rate(node_network_receive_drop_total{device!="lo"}[1m])
)
~~~

Where `node_exporter` emits this, it tracks NIC/host counters. Zero drops on the node NIC **does not prove** veth/proxy/LB/WAN had zero drops. When empty, check exporter health, permissions, and missing labels first.

### 16.6. CPU Throttled Periods Ratio (Illustrative)

~~~promql
sum by (pod) (
  rate(container_cpu_cfs_throttled_periods_total[5m])
)
/
clamp_min(
  sum by (pod) (
    rate(container_cpu_cfs_periods_total[5m])
  ),
  1e-9
)
~~~

This measures **fraction of scheduling periods experiencing throttling** per cgroup/exporter semantics—not "% of request latency throttled" or "% wall-clock CPU." Some runtimes don't export these metrics. Across container restarts, handle counter resets and Pod identity cleanly.

### 16.7. Mbps and PPS Are Not Interchangeable

\[
\mathrm{Mbps}=\frac{8\,\Delta\mathrm{bytes}}{10^6\,\Delta t},
\qquad
\mathrm{PPS}=\frac{\Delta\mathrm{packets}}{\Delta t}.
\]

A NIC with plenty of Mbps headroom can saturate on PPS with small packets. Byte counters can also be L2 or L3, include or exclude tunnel headers, and reflect NIC offloads—never divide counters from two different layers to invent a packet-loss percentage without normalization.

### 16.8. A Proper Dashboard Aligns Everything on Time

Place aligned UTC panels for: **arrival vs. completion**, **queue depth/age and wait histogram**, **rejections/503/504/timeouts**, and **CPU throttling/GC/FD/NAT/NIC drops**. Slice by Pod/node/AZ/route/endpoint where bounded. Avoid high-cardinality labels (raw user IP, request ID) and never mix requests/s with bytes/s on one y-axis.

### 16.9. Missing Series ≠ Zero

An empty PromQL response can mean scrape failure, disabled exporter, uninitialized counter, label mismatch, or missing permissions. `0` is a measurement; "no series" is a coverage gap. Verify `up`, scrape gaps, and target identity before concluding "zero queue."

## 17. Packet Captures, Network Logs, and App Traces: Choosing the Right Hook

### 17.1. Bound Inferences from TCP Evidence

| Observation | What You Can State | What You Cannot Yet State |
| --- | --- | --- |
| SYN retransmits, no SYN-ACK at source | TCP connect didn't finish at capture source | Which hop dropped or whether SYN backlog filled |
| Complete SYN/SYN-ACK/ACK | TCP handshake completed at observation point | TLS/HTTP succeeded |
| TCP ACKs progress, HTTP reply slow | Data-plane TCP is alive | Delay is definitely on the WAN |
| RST packet | Transport reset occurred | Backend app generated the RST |
| TCP zero-window | Receiver advertised zero receive space | ISP is congested |
| Retransmissions / duplicate ACKs | Recovery/reordering/loss or capture artifact | Exact device causing loss |
| H2 stream reset | One stream reset | Whole TCP socket received RST |

### 17.2. Time-Bounded Capture on the Exact Tuple

~~~bash
# On the authorized interface; 12 seconds or 160 packets max.
# Snaplen 128 limits payload, yet still captures sensitive metadata.
sudo timeout -s INT 12 tcpdump -ni eth0 -nn -c 160 -s 128 \
  'tcp and host 10.2.6.33 and port 443'
~~~

If ingress forwards to backend port `8080`, filtering backend traffic on `443` misses everything. Behind NAT/proxies, filter on the **post-translation tuple** at that point. In containers, host netns differs from Pod netns.

### 17.3. Missing Packets in Capture ≠ Network Packet Loss

Kernels, capture libraries, NIC drivers, SPAN mirrors, and BPF filters can drop packets. `tcpdump` captured/received/dropped statistics follow OS-specific semantics. Record capture point, interface, filter, UTC, snaplen, and drop counts before claiming a SYN-ACK "was blocked."

### 17.4. Two-Point Comparison

If client PCAP shows SYN retransmissions while backend ingress shows zero SYNs, verify both captures' health and actual backend IP before blaming routes/firewalls/LBs. If the backend sees SYN and sends SYN-ACK yet the client never gets it, inspect **return path/NAT/state**. Once handshake completes cleanly, pivot to **proxy queues, app workers/DB pools, and TLS/HTTP stages** instead of blaming the network merely for high HTTP p99.

### 17.5. Tracing HTTP Across Proxies Spans Multiple Connections

Reverse proxies separate downstream TCP A from upstream TCP B; never match TCP sequence numbers across them. Join using request ID, `traceparent`, selected upstream, local/remote sockets, retry index, and timestamps. Remember trace sampling drops spans, and requests failing pre-HTTP won't write access logs.

### 17.6. Bounded cURL Control Probe

~~~bash
# Only against an org-owned health endpoint:
curl --connect-timeout 2 --max-time 6 \
  --silent --show-error --output /dev/null \
  --write-out 'http=%{http_code} dns=%{time_namelookup} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.internal.example.test/health
~~~

cURL measures cURL's path—which can differ from Java apps, proxies, mTLS, HTTP/2, connection pools, or IP family; one off-peak success never refutes production intermittency.

## 18. 10-Step Workflow for Intermittent Burst/Queue Incidents

### Step 1 — Lock Symptom, Source, and Time

Record exact error strings, UTC timestamps, client/app/backend identities, hostname/IP:port, protocol, 5-tuple or request ID, and affected cohorts by node/AZ/Pod/route. Separate DNS, connect, TLS, read timeouts, and HTTP/gRPC codes.

### Step 2 — Frame Before, During, and After the Burst

Capture pre-burst baseline, arrival ramp, queue build-up, timeouts/rejections, and drain. Note scrape interval, clock skew, log sampling, and deploy/autoscale events; never judge solely once the dashboard recovers.

### Step 3 — Separate Arrival, Completion, and Rejection Rates

Measure arrivals/s, completions/s, and rejections/drops/s for the **exact same queue/unit**, without mistaking completion counters for arrival rates. Compare RPS, new connections/s, PPS, and Mbps appropriately.

### Step 4 — Identify Which Queue Grew First

Compare NIC/qdisc, TCP SYN/accept, proxy pending upstream, app executor, DB pool, and disk/log queues. Check depth vs. capacity, wait duration, overflow counters, and drop policy rather than chasing whichever downstream queue looks reddest.

### Step 5 — Check Effective Capacity Limits

Inspect CPU quotas/throttling, process FDs, conntrack/NAT ports, active workers vs. pool max, DB pools, listener backlogs, NIC PPS/drops, and disk pressure. 40% node CPU does not rule out Pod quotas or NAT exhaustion.

### Step 6 — Find the Source of Arrival or Retry Spikes

Check campaigns, batch/cron jobs, reconnect storms, deploys breaking HTTP keepalive, health checkers, LB target churn, exponential retries, and dependency slowdowns. Surging upstream attempts/s can be an **effect of timeouts**, not higher user demand.

### Step 7 — Separate Network Drops from Queue Waiting

If TCP handshakes fail, gather SYN/SYN-ACK and listener/NAT/firewall evidence. If TCP/TLS succeed yet HTTP stalls, inspect proxy pending queues, app workers, downstream pools, and service time. Do not edit routes/firewalls when congestion clearly sits inside queues.

### Step 8 — Audit Measurement Quality

Account for counter resets, missing series, gauge peaks missed between scrapes, histogram sample sizes, capture drops, UTC skew, and retry attempts. Absence at one sensor never proves absence everywhere.

### Step 9 — Choose a Small Falsifying Check

A canary on the same route/source with finer queue-wait instrumentation, or a control endpoint behind the same NAT, separates shared path issues from local backend bottlenecks. Never stress-test or port-scan production without authorization.

### Step 10 — Report Observations and Execute Controlled Changes

Separate **Observed**, **Configured**, and **Hypothesis**, stating verified boundaries and open unknowns. Propose queue, pool, retry, timeout, capacity, or autoscale changes with owner, baseline, approval, canary, rollback, and success criteria—never restart or reset state "just to see."

## 19. Eighteen Worked Intermittent-Failure Scenarios

Each scenario presents **symptom**, **available evidence**, **competing hypotheses**, and **discriminating measurement**. Never apply one scenario's conclusion blindly to another system without matching telemetry.

### Scenario A — 5-Second Burst Hidden by 1-Minute Average

**Facts:** a 1 Gbps link averages 175 Mbps over 1 minute. Packet logs show 5 seconds near line rate alongside a NIC/qdisc drop delta spike; client p99 spikes shortly after.

**Interpretation:** 175 Mbps average does not rule out 5-second congestion. Check packet sizes/PPS, qdisc/NIC drops, RTT/retransmits, exact interface, and timing. Don't attribute all p99 solely to wire loss if app queues also grew—verify which rose first.

### Scenario B — Queue Builds During Burst, Timeouts Lag Afterward

**Facts:** arrivals hit 900 RPS for 20s against ~600 RPS completions; queues build; after arrivals return to 300 RPS, timeouts stay elevated for 15s more.

**Interpretation:** backlog is still draining. Idealized math estimates ~6,000 queued items (without drops) draining in ~20s at `600 - 300 = 300 RPS`. Check **queue capacity, drops/retries/aborts, and effective service rate** rather than raising client timeouts just because the burst ended.

### Scenario C — Node CPU at 30% While Pod Is Throttled

**Facts:** 16-core node sits at 30% total CPU; one Pod with a 500m CPU limit shows spiking throttled periods alongside p99 spikes.

**Interpretation:** the Pod hit **its own CPU quota** despite idle node cores. Inspect cgroup CPU usage/throttled deltas, event-loop lag, request queues, and Pod placement. Recommend limit tuning only after ruling out downstream bottlenecks—more CPU won't speed up DB locks.

### Scenario D — LISTEN Accept Queue Hits Effective Backlog

**Facts:** Linux `ss -lnt` on TCP/8443 shows `Recv-Q` near `Send-Q` during the error window; `ListenOverflows` delta rises; clients hit connect timeouts.

**Interpretation:** matches accept-queue pressure. Check app accept rate, scheduling/GC/FDs, SYN/ACK captures, and backend node identity. **LISTEN `Recv-Q` is not the app's request queue**; never raise `somaxconn` blindly without finding why the app stopped calling `accept()`.

### Scenario E — SYN Cookies Rise on New-Connection Spike

**Facts:** as a marketing campaign starts, new TCP connections/s jump 10x; SYN cookies increment, yet HTTP request success stays healthy.

**Interpretation:** reflects TCP handshake state pressure or active SYN cookie defense—**does not prove a DDoS** or an outage. Check `SYN_RECV`, retransmits, accept overflows, source cohorts, LB rates, and app success. Without failures, rising SYN cookies signal capacity planning rather than an incident root cause.

### Scenario F — NIC PPS Limit Hit Despite Low Mbps

**Facts:** traffic is only 250 Mbps on a 10 Gbps NIC yet consists of tiny packets; driver RX drops and softnet backlog/CPU pressure climb.

**Interpretation:** packet-processing/PPS limits may be the bottleneck. Inspect PPS, packet-size distribution, IRQ/softirq balance, driver queue counters, and per-node errors. Never upgrade link bandwidth or ring sizes by guesswork before isolating driver/kernel vs. app-socket bottlenecks.

### Scenario G — Proxy Upstream Pool Queue Causes 503

**Facts:** ingress downstream TCP/TLS succeeds; `upstream pending requests` climbs and `connection pool overflow` triggers; backend logs show no request IDs for failed attempts.

**Interpretation:** proxy likely rejected requests **before reaching the backend**. Join proxy response details, selected cluster, pending wait, active/max connections, and backend health. Never blame "backend firewall drop" just because backend access logs lack the calls.

### Scenario H — Worker Pool Fills Because DB Pool Stalls

**Facts:** API CPU is 25%; active worker threads hit max and executor queues grow. DB pool pending acquisition p99 hits 4s with active DB connections at pool max.

**Interpretation:** worker saturation looks downstream-driven by DB pool contention. Measure DB query latency, pool hold times, slow transactions, and DB capacity. Adding workers/queues raises contention; never open extra TCP ports before checking the DB.

### Scenario I — GC Pause Amplifies Backlog

**Facts:** JVM suffers a 2.5s GC pause during which accept queues and proxy pending requests jump, staying elevated afterward.

**Interpretation:** GC pauses temporarily halt accepting/serving. Still verify **what preceded the pause**: allocation surges from bursts/retries, DB waits, or memory pressure. Align GC UTC logs with thread pools, queues, and TCP counters rather than blaming heap size from one pause.

### Scenario J — FD Limit Exhausted While CPU Looks Normal

**Facts:** backend logs `Too many open files`; `accept()`/file opens fail at peak while handles climb and CPU stays low.

**Interpretation:** check **process-specific soft/hard limits**, open FD counts, connection lifetimes, and socket leaks. Low CPU does not rule out FD exhaustion. Never raise OS-wide limits blindly: leaking connections will simply hit the higher limit later.

### Scenario K — Ephemeral Port / NAT Mapping Exhaustion for One Destination

**Facts:** outbound HTTPS fails at peak only toward one public `IP:443`; NAT gateway logs port allocation errors while existing connections stay responsive.

**Interpretation:** consistent with NAT translation allocation pressure. Verify translated port pools, source IP allocation, remote tuple, and new-connection rate. Never diagnose backend packet loss from app CPU or `TIME_WAIT` alone. Rapid reconnects worsen the pressure.

### Scenario L — Retry Storm After a Brief Downstream Glitch

**Facts:** original client traffic is 300 RPS yet upstream attempts hit 900 RPS; retries rise alongside 504s and full app queues.

**Interpretation:** retries are **amplifying** load on a slow backend. Audit retry budgets, deadlines, backoff, and idempotency; if the DB slowed first, disabling retries cuts amplification without fixing the DB. Never edit production retry policies without weighing UX and data integrity.

### Scenario M — Scaling Up Pods Fails to Lower p99 for Certain Users

**Facts:** HPA scales 4→8 Pods, yet new Pods get few requests while two older Pods hold long-lived HTTP/2 connections and deep queues.

**Interpretation:** traffic binds per connection/target affinity rather than rebalancing across new replicas. Inspect LB algorithm, per-Pod active streams, request rates, and queue waits. Never restart old Pods "to rebalance" without deployment approval.

### Scenario N — Fleet p99 Hides One Congested AZ

**Facts:** fleet runs 100,000 RPS; one AZ/target hits p99=12s and 5xx while fleet p99 stays 180ms because that AZ carries 0.5% of traffic.

**Interpretation:** fleet percentiles mask minority outages. Slice histograms/errors by AZ/node/route/target, checking sample counts and paths/queues. **Never average per-AZ p99s**, and never declare the system healthy from green fleet SLOs alone.

### Scenario O — HTTP/2 Stream Slots Queue Despite `ESTABLISHED` TCP

**Facts:** gRPC TCP channel is `ESTABLISHED` with few connections, yet pending RPCs rise and clients see `DEADLINE_EXCEEDED`; server caps max concurrent streams.

**Interpretation:** bottleneck lies in stream-concurrency limits or app processing, not TCP handshakes or network loss. Check HTTP/2 `SETTINGS`/stream resets, client pending queues, backend work, and deadlines. Never add TCP connections arbitrarily without downstream headroom.

### Scenario P — Read Timeouts from Synchronous Logging Disk Backpressure

**Facts:** a deploy enables synchronous verbose access logging; during bursts, stdout/log queue/disk wait and HTTP response wait spike while NIC drops stay flat.

**Interpretation:** points to logging I/O pressure stretching service time. Check log pipelines, disk latency, and per-process I/O, comparing before/after deploy in UTC. Stable NIC counters don't rule out all network issues, yet don't tweak routes when I/O backpressure is clear.

### Scenario Q — TCP Zero-Window Mistaken for WAN Congestion

**Facts:** sender PCAP shows TCP zero-window from the receiver followed by persist probes; receiver app shows worker saturation and GC stalls.

**Interpretation:** small/zero receive window indicates **the socket receive buffer isn't being drained fast enough**, not necessarily WAN loss. Inspect receiver read rates, `Recv-Q`, CPU/GC, socket buffers, and capture health. Raising congestion windows won't fix receiver flow control.

### Scenario R — Queue Depth = 0 Yet Overload Exists

**Facts:** app pending queue metric stays 0 while HTTP 429 climbs from a rate limiter; per-route admission caps at 1,000 RPS during a 2,000 RPS burst.

**Interpretation:** this can be **working load shedding**: requests get rejected pre-queue, protecting latency of admitted traffic. Report both admitted and rejected rates, SLOs, policies, and client retry impact—never claim headroom exists just because the queue stays at zero.

## 20. Twenty Self-Assessment Exercises with Answers

### Exercise 1 — Calculating Backlog After a Burst

**Prompt:** a server receives 900 requests/s for 20 seconds, completes 600 requests/s, and starts with queue 0. Assuming no drops/rejections/cancellations, what is the backlog at burst end?

**Answer:** \((900-600)\times20=6,000\) requests. Idealized math ignoring queue caps or service degradation; if queue cap < 6,000, account for rejections/backpressure.

### Exercise 2 — Calculating Queue Drain Time

**Prompt:** post-burst queue holds 6,000 requests; arrivals drop to 300 requests/s while completions stay 600 requests/s. Ignoring other effects, how long to drain?

**Answer:** net drain rate is \(600-300=300\) requests/s, giving \(6000/300=20\) seconds. If arrivals ≥ service rate, the queue will not drain under this model.

### Exercise 3 — Queue Capacity Smaller Than Theoretical Backlog

**Prompt:** in Exercise 1, queue capacity is 1,000 items, producers aren't blocked, and service stays at 600 RPS. What happens to the excess work?

**Answer:** the simple model has ~6,000 excess requests; the queue holds at most 1,000, so ~5,000 must be rejected, dropped, redirected, or handled otherwise unless capacity rises. Do not call 5,000 application admission rejections "packet loss."

### Exercise 4 — Applying Little's Law in Scope

**Prompt:** in steady state a service completes 500 RPS with 200 ms mean time in system. Estimated mean in-flight jobs?

**Answer:** \(L=\lambda W=500\times0.2=100\) jobs. Keep work items and boundaries identical—never multiply 500 backend RPS by a proxy queue time of another unit.

### Exercise 5 — Is \(\lambda=\mu\) Safe?

**Prompt:** average arrivals and service rate both equal 600 RPS. Can you conclude queues will never form?

**Answer:** no. Bursts, arrival/service variance, brief pauses, and any interval where arrival > service build backlogs; headroom near 100% utilization is razor-thin. Inspect finer timescales and queues/drops.

### Exercise 6 — Mbps Averages Hide Bursts

**Prompt:** 55 seconds at 100 Mbps and 5 seconds at 1,000 Mbps. One-minute average?

**Answer:** \((55\times100+5\times1000)/60=175\) Mbps. That does not disprove 5 seconds of line-rate congestion causing queues/drops.

### Exercise 7 — CPU Throttled Periods Ratio

**Prompt:** in a window, a cgroup had 100 scheduling periods and 30 were throttled. What does `30%` represent?

**Answer:** roughly 30% of **scheduling periods experienced throttling**, not 30% of user requests delayed or 30% of wall-clock time throttled. Check `throttled_usec`, request latency, and queues.

### Exercise 8 — Error Fraction with Matching Denominator

**Prompt:** a proxy logs 50 HTTP 5xxs out of 10,000 responses in the same window/scope. Error fraction?

**Answer:** \(50/10000=0.005=0.5\%\). Never divide 50 proxy errors by 10,000 backend counts if retries or routing splits exist.

### Exercise 9 — p99 on Small Samples

**Prompt:** an endpoint handles only 10 requests in 30 seconds. Is p99 reliable to millisecond precision?

**Answer:** no. Tail quantiles on tiny `n` are unstable; report sample count, raw/aggregated latencies, uncertainty, and use an appropriate window.

### Exercise 10 — Averaging Replica p99s

**Prompt:** Pod A has 10 requests with p99=5s; Pod B has 100,000 requests with p99=0.1s. Is their arithmetic mean the fleet p99?

**Answer:** no. Quantiles are not additive/averagable; merge raw latency samples or compatible histogram buckets.

### Exercise 11 — Linux LISTEN Queue

**Prompt:** `ss -lnt` shows `Recv-Q=95`, `Send-Q=100` on a listener. Does that mean 95 HTTP requests are waiting on the DB?

**Answer:** no. On Linux LISTEN sockets, `Recv-Q` counts completed TCP connections awaiting `accept()`, not app request queues. Check TCP overflow counters and worker/DB telemetry separately.

### Exercise 12 — What Do SYN Retransmissions Prove?

**Prompt:** client PCAP shows SYN retransmissions with no SYN-ACK. Can you conclude the backend TCP accept queue is full?

**Answer:** not yet. Packets may have dropped pre-backend, replies dropped on return, LB/firewall failed, SYN backlog filled, or captures dropped. Measure backend ingress/replies and listener counters at the exact time.

### Exercise 13 — TCP Zero-Window

**Prompt:** sender PCAP shows TCP zero-window from a receiver experiencing worker saturation. Is the WAN definitely congested?

**Answer:** no. Zero-window is receiver-side flow control; the app may not be reading the socket fast enough. Inspect receiver socket buffers/`Recv-Q`, processing/GC, and two-sided pcaps.

### Exercise 14 — Many `TIME_WAIT` Sockets = Port Exhaustion?

**Prompt:** 30,000 `TIME_WAIT` sockets alongside new connection failures. Does that count alone prove ephemeral port exhaustion?

**Answer:** not yet. Verify exact connect/bind `errno`, local IP/port ranges, destination mix, NAT port-reuse rules, and timing—it could be FDs, conntrack, or proxy pool limits.

### Exercise 15 — Computing Retry Amplification

**Prompt:** incoming rate is 300 requests/s while the proxy sends 900 upstream attempts/s. Average attempts/request (assuming aligned window, no backlog drift)?

**Answer:** roughly \(900/300=3\) attempts/request. If requests spilled from prior intervals or canceled, the ratio is only an estimate; use per-request attempt counters.

### Exercise 16 — Autoscaling and DB Pools

**Prompt:** 4 Pods with max 30 DB connections/Pod scale to 20 Pods; DB allows 200 concurrent connections. What is the risk?

**Answer:** configured max `20×30 = 600` exceeds DB's 200 cap; if all pools expand to max, DB connection exhaustion occurs. Measure active DB connections, contention, and size pool budgets without treating max config as active usage.

### Exercise 17 — High Average vs. High Max

**Prompt:** a queue gauge is scraped every 30s; the queue spikes to 5,000 and drops to 0 within 10s between scrapes. Will `max_over_time(queue[5m])` report 5,000?

**Answer:** no, if no scrape landed while `queue=5,000`. Use finer sampling, instrumentation, or overflow/wait event counters without fabricating unobserved spikes.

### Exercise 18 — Queue=0 While 429s Rise

**Prompt:** an admission controller rejects traffic above 1,000 RPS; pending queue stays 0 during a 2,000 RPS burst. Is the system un-overloaded?

**Answer:** no. Admission/load shedding keeps queues flat by rejecting 1,000 RPS; report admitted/rejected rates, SLOs, policy, and client retry impact.

### Exercise 19 — Windows Process `CPU` Property

**Prompt:** `Get-Process` prints `CPU=3600` for a process. Does it mean 3,600% CPU?

**Answer:** no. That `CPU` property is **cumulative CPU seconds**, not current percent utilization. Take deltas over wall time or Performance Counters.

### Exercise 20 — Picking the Lowest-Impact Next Check

**Prompt:** HTTP p99 spikes at peak while node CPU averages 35%; a teammate proposes raising all queue limits, raising all timeouts, and restarting the proxy. What should you do first?

**Answer:** lock the UTC window; compare arrival/completion/rejections, proxy/app/DB queue depths/waits, per-Pod CPU throttling/GC, NIC/TCP drops, new connections/s, and retries. Pick a narrow probe/canary to isolate the bottleneck rather than twisting three knobs at once and widening blast radius.

## 21. Comprehensive Practice: Finding Which Queue Grew Before HTTP Timeouts

A hypothetical system has a public LB, ingress proxy, four API Pods, and a shared DB. Errors hit during a rapid traffic surge; all figures below are **for analytical practice only**, not real system measurements.

~~~text
Structure:
  User -> LB -> ingress proxy -> API Pods -> DB

Normal:
  external arrival rate ≈ 200 RPS
  completed responses ≈ 200 RPS
  app queue and DB pool pending ≈ 0
  client timeout = 3 seconds

Burst window (UTC):
12:00:00  baseline healthy
12:00:04  incoming starts rising to ~800 RPS
12:00:06  DB pool active reaches configured max, pending acquires rise
12:00:07  API worker utilization rises, app waiting queue grows
12:00:09  ingress upstream pending requests start rising
12:00:11  client read timeouts and ingress 503 begin
12:00:14  incoming returns to ~250 RPS
12:00:18  DB pool pending begins to fall
12:00:22  ingress pending queue and timeout rate return near baseline

Approximate observed during peak:
  arrival ≈ 800 RPS, completion ≈ 500 RPS
  queue capacity / policies differ at app and ingress
  node average CPU ≈ 38%
  no clear NIC drop spike in sampled node counters
~~~

### 21.1. Separating Measurements from Interpretations

| ID | Type | Evidence | What It Supports | Not Yet Proven |
| --- | --- | --- | --- | --- |
| O1 | Observed | Arrival rises from 200 to ~800 RPS | Ingress burst occurred | Who generated retries, if counter includes retries |
| O2 | Observed | DB pool active=max, pending wait rises at 12:00:06 | Contention at DB acquisition | DB server CPU is the root cause |
| O3 | Observed | App worker/queue rises at 12:00:07 | App backlog grew after DB pending | Whether worker limit should rise |
| O4 | Observed | Proxy pending rises at 12:00:09 | Backpressure reached proxy | IP routing/NAT failure |
| O5 | Observed | Client timeouts/503 start at 12:00:11 | SLO impact lagged behind queue growth | All 503s came from the backend |
| O6 | Observed | Node CPU average 38% | Node average CPU is moderate | Pod CPU quota, GC, or single core wasn't saturated |
| C1 | Configured | Client total deadline 3s | Tight request time budget | Every request times out at exactly 3s |
| C2 | Configured | App/DB/proxy enforce pool/queue caps | Configured upper bounds exist | Effective capacity hit limits uniformly |
| H1 | Hypothesis | DB pool hold time rise is the leading bottleneck | Fits O2 preceding O3/O4 | Needs query/transaction spans |
| H2 | Hypothesis | Retry storm amplified the burst | Explains rising attempts | Needs original vs. attempt counters |
| H3 | Hypothesis | Pod CPU throttling spiked under quota | Could explain worker slowdown | Needs cgroup throttle deltas / per-Pod metrics |

### 21.2. Math Explaining Why Timeouts Outlast the Burst

If 800 RPS arrive against 500 RPS effective completions for 10 seconds, an unbounded backlog grows roughly by:

\[
(800-500)\times10=3,000\text{ requests}.
\]

A queue capped at 1,000 cannot hold 3,000: items get rejected/dropped, producers block, retries fire, other queues absorb overflow, or service rates shift. Never quote 3,000 as a measured depth. With a 3s timeout, queue wait exceeding 3s fails requests before service.

Assuming 1,000 items remain queued post-burst with arrival=250 RPS, capacity=500 RPS, and no aborts/retries, estimated drain time is:

\[
\frac{1,000}{500-250}=4\text{ seconds}.
\]

If real recovery took 8 seconds, check whether effective completion stayed at 500 RPS, retry amplification, DB query hold times, and late work on canceled calls.

### 21.3. Choosing the Strongest Next Check

Here, because DB pool pending rose **before** app/proxy queues, the highest-value check is **DB pool acquisition wait/hold duration, active DB queries, and query latency** matched by request ID, alongside cgroup CPU throttling and original vs. retry attempts to falsify H2/H3. Do not raise ingress queues or tune TCP SYN cookies: zero evidence points to SYN backlog.

If data shows DB acquisition stayed flat while `cpu.stat` `throttled_usec` spiked before O2, revise toward CPU quota. **Timelines prioritize hypotheses—they do not replace causal proof.**

### 21.4. What If Client PCAP Shows TCP Retransmissions?

Do not ignore it. Retransmissions can be a **contributing factor** or capture artifact, yet proving real packet loss requires ACK/sequence timelines and verified capture quality. If TCP handshakes completed and requests sat in proxy queues for 4s, remediation still differs from network SYN drops. An incident can involve **multiple contributing factors**, not just one root cause.

### 21.5. Passing Conclusion Example

> "During 12:00:04–12:00:22 UTC, request arrivals rose roughly fourfold. Observations show **DB pool acquisition pending rose first**, followed sequentially by API worker/queue and ingress upstream pending queues, then client timeouts and HTTP 503s. Node average CPU of 38% does not rule out Pod CPU throttling, yet no evidence points to NIC packet loss or TCP handshake failure as primary causes. The leading hypothesis is DB pool or DB service-time contention, potentially amplified by retries. Inspect pool wait/hold durations, DB query spans, retry attempts, and Pod CPU throttle deltas before altering queue capacities, timeouts, or autoscaling."

## 22. Investigation Template for Load, Saturation, and Queues

~~~text
Incident ID / owner / investigator:
Original symptom (DNS/TCP/TLS/HTTP/gRPC) and verbatim error:
UTC window: baseline -> burst -> queue -> errors -> recovery:
Source/dest IP:port, protocol, app route, and affected clients:
Scope: region/AZ, node, Pod, proxy cluster, listener, endpoint:
Scrape interval / aggregation / metrics coverage / clock skew:
Arrival rate (unit and when counter increments):
Completion rate (same system/work item/time window):
Retry attempts/s and original requests/s:
Rejected/dropped/aborted requests/s by hop:
Queue names, depth, capacity, policy (drop/block/reject):
Queue wait duration / oldest item age:
Service duration vs. end-to-end latency (p50/p95/p99, n samples):
TCP connect/TLS/first-byte/read/overall deadlines:
Proxy downstream/upstream active and pending connections:
Proxy HTTP 429/503/504, response flags/details, and selected upstream:
TCP listener Recv-Q/Send-Q; SYN backlog/cookie/overflow indicators:
NIC PPS/Mbps, driver RX/TX errors/drops, qdisc backlog/drops:
Conntrack count/max, NAT port allocation errors, ephemeral ranges:
Per-process FD limits/errors, active sockets, TIME_WAIT:
Container CPU quota, throttling delta/PSI, thread/event-loop utilization:
Process GC pause duration and heap/memory pressure:
DB/cache pool active/pending/acquisition wait/hold times:
I/O wait, storage latency, logging pipeline backlog:
Kubernetes Pod readiness, HPA decisions, startup time, endpoint churn:
Potential path/route/NAT/firewall changes and deployments:
App logs, proxy request/trace IDs, packet capture points/filter/drops:
Observed O1/O2/O3 with exact source/timestamp:
Configured C1/C2 and snapshot timestamp:
Hypothesis H1/H2, evidence for/against, falsifying test:
Data limitations: sampling, counter reset, absent metrics, port reuse:
Recommended lowest-impact next measurement:
If change: owner, approval, baseline, canary, rollback, success metric:
Conclusion within evidence scope and remaining unknowns:
~~~

### 22.1. Four Claims Never to Make Without Proof

- "CPU is 40%, so it can't be resource exhaustion." — Pod quotas, FDs, NAT, DB pools, or NIC PPS can still saturate.
- "Ping works, so there's no network issue." — Ping differs from TCP/TLS/HTTP paths, load, packet size, and timing.
- "Queue is 0, so the server isn't overloaded." — Bounded queues reject early, or scrapes missed the peak.
- "Raising timeouts will fix 504s." — Often worsens concurrency, backlogs, and retry debt.

### 22.2. Writing Scoped Negative Findings

State **"NIC RX drops on `eth0` did not rise across two snapshots between 12:00:00–12:00:30 UTC under available driver counters,"** rather than "zero packet loss end-to-end." Likewise, **"no backend HTTP access log"** does not prove the backend dropped SYNs if failures happened pre-HTTP or logs are sampled.

## 23. Operational Safety, Proposed Changes, and Risks

### 23.1. Changes Likely to Worsen Things

| Rash Change | Risk |
| --- | --- |
| Bump queue size 1,000 → 50,000 | Inflates wait time, memory, and late-work execution on expired calls |
| Bump timeout 3s → 60s | Holds connections/FDs/workers longer, masking saturation |
| Turn on unlimited retries | Triggers retry storms and multiplies upstream load |
| Multiply worker threads 10x | Context switching, DB pool contention, OOM |
| Scale replicas ignoring DB quotas | Exhausts shared DB/conntrack/NAT faster |
| Flush conntrack/NAT "to test" | Severs active sessions, destroys evidence |
| Disable firewall or rate limiter | Breaks trust boundaries, amplifies overload |
| Disable NIC offload / capture full payloads | CPU overhead, throughput loss, privacy exposure |
| Run production stress/load tests | Causes or worsens an active incident |

Every edit requires knowing **which bottleneck was measured** and the knob's expected impact. You don't need to mutate production config just to observe a growing queue if proper metrics, logs, and counters exist.

### 23.2. Prioritize Low-Risk, Reversible Interventions

Depending on the incident, **designed and approved** fixes may include: bounded retry budgets, per-tenant admission control/load shedding, smoothing bursts at the producer, fixing connection-reuse regressions, scaling **the proven** bottleneck dependency, optimizing slow queries, resizing pools where downstream capacity exists, or rebalancing targets via canary. Treat these as **design/investigation options**, not immediate blind commands.

### 23.3. Privacy Protection

Packet captures, access logs, traces, TCP tuples, client IPs, and DB slow-query logs can hold user IDs, credentials, API tokens, SQL parameters, or private topology. Capture only needed scope, restrict filters/durations, enforce RBAC/IAM, redact payloads, and apply encryption/retention. Never post full thread dumps, heap dumps, or PCAPs to public channels.

### 23.4. Define Rollback and Success Metrics

Before tuning any knob, record baselines: accepted RPS, rejections, p99 latency, queue wait/depth, dependency saturation, error rate, and resource pressure. Canary small, track **end-to-end outcomes**, and roll back if p99/errors/resources worsen. Never declare success just because queue depth fell if rejections spiked past SLO.

## 24. Final Checklist: Finding the True Bottleneck in Intermittent Failures

- [ ] Recorded exact error, protocol, port, source, destination, UTC, and affected cohorts.
- [ ] Captured pre-burst, queue-growth, timeout, and recovery windows.
- [ ] Verified which metrics count **arrivals** vs. **completions**.
- [ ] Kept requests/s, new connections/s, PPS, Mbps, and active connections distinct.
- [ ] Checked retries/upstream attempts instead of treating all as user arrivals.
- [ ] Compared queue depth **against** queue capacity and overflow policy.
- [ ] Checked queue wait age/histograms, not just current depth.
- [ ] Avoided applying Little's Law rigidly inside a brief non-steady burst.
- [ ] Accounted for bounded queues rejecting pre-queue (`depth=0` while overloaded).
- [ ] Read p95/p99 alongside sample `n`, window, and instance/route/AZ.
- [ ] Never averaged per-Pod p99s into a fleet p99.
- [ ] Checked NIC PPS/Mbps and qdisc/driver drops on the exact interface.
- [ ] Did not treat TX checksum warnings as proven wire corruption.
- [ ] Separated TCP SYN backlog, accept queue, app queue, and DB queue.
- [ ] Did not read Linux LISTEN `Recv-Q` as waiting HTTP requests.
- [ ] Checked source/backend SYN/SYN-ACK on connect timeouts.
- [ ] Treated TCP zero-window as receive-side flow control before blaming WAN congestion.
- [ ] Checked conntrack, NAT port allocation, and ephemeral port limits where relevant.
- [ ] Did not equate high `TIME_WAIT` counts alone with port exhaustion.
- [ ] Separated proxy downstream/upstream pools and local 503/504s.
- [ ] Inspected worker/event-loop saturation and DB pool acquisition wait.
- [ ] Did not rule out resource exhaustion solely from low node average CPU.
- [ ] Checked scoped CPU quotas/throttling, GC, OOM, process FDs, and I/O pressure.
- [ ] Checked HPA decisions, Pod readiness/placement, and live traffic distribution.
- [ ] Remembered existing HTTP/2/gRPC sockets don't automatically rebalance across newly scaled Pods.
- [ ] Never treated missing metric series as `0`.
- [ ] Noted scrape intervals/aggregation and possible microbursts between polls.
- [ ] Logged capture interface/filter/time/snaplen/drop counters when using PCAP.
- [ ] Never inferred packet loss from missing trace packets when capture drops occurred.
- [ ] Distinguished DNS/TCP/TLS/HTTP timeout stages and client deadline budgets.
- [ ] Evidenced which stage's queue grew **first**, not just which looks reddest now.
- [ ] Avoided restarting/resetting NAT, bumping all timeouts/queues, or stress-testing production.
- [ ] Separated **Observed / Configured / Hypothesis** and explicitly listed unverified gaps.
- [ ] Secured owner, approval, baseline, canary, monitoring, and rollback for any proposed change.

### 24.1. Five Short Questions Before Saying "Out of Resources"

1. **Which unit spiked?** HTTP requests, new TCP handshakes, PPS, bytes/s, DB queries, or retries?
2. **Which queue grew, and when?** NIC/qdisc, TCP accept, proxy, app worker, or downstream pool?
3. **Which capacity hit its limit?** CPU quota, pool max, FDs, NAT mappings, NIC PPS, or DB/server throughput?
4. **Where did the effect surface?** Wait latency, 429/503/504, SYN retransmits, zero-window, OOM, or deadlines?
5. **How far is causality proven?** What controlled measurement falsifies top competing hypotheses without harming the system?

Only when evidence answers each layer can you deliver operationally sound conclusions instead of "peak traffic hit, raise every limit."

## Conclusion

**Lesson conclusion:** traffic bursts, resource exhaustion, and queue build-up over time must be evaluated as a **sequence of signals across a bounded pipeline**. Measure arrivals, completions, backlogs, wait/service times, drops/rejections, and deadlines at **aligned timestamps and vantage points**, separating NIC, TCP, proxy, app, and downstream queues. A single average CPU graph or post-incident `ping` never locates root cause. Gather evidence before changing anything, state telemetry gaps candidly, run low-impact falsifying checks, and propose changes only under proper control.
