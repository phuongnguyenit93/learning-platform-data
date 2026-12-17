# Distinguishing Application-Recorded Time From Wire Transit Time

An e-commerce application logs: `2026-12-08T10:00:00.100+07:00 — starting API call`. A packet capture on the client machine shows TCP SYN sent at `10:00:00.146`; the server access log records request start at `10:00:00.170`. The **46 ms** gap between the application log and SYN is not necessarily **46 ms of network slowness**. During that span, the application may be waiting on a thread/event loop, querying DNS, waiting on a connection pool, traversing a proxy, or preparing TLS; if the client reused an existing connection, the observed TCP SYN may even belong to a **different earlier request** and must not be mechanically correlated.

A subtler case: server records appear to show packet arrival at `10:00:00.098`, **earlier** than the client logged sending at `10:00:00.100`. That is not a packet traveling backward in time. The two hosts have different clocks, logs have different resolutions/latencies, and timestamps from `tcpdump` are typically stamped in the capture stack rather than the exact instant an electrical/optical signal hit the wire. Without measuring offset, drift, and uncertainty, subtracting two timestamps from two machines is unreliable for concluding one-way latency.

This lesson belongs to the **Observability Correlation** chapter of the `NETWORK_TROUBLESHOOTING` module. The module trains a systematic process from symptom identification and blast radius to inspecting DNS, IP, routing, TCP, TLS, and HTTP, using measurement tools, packet analysis, and logs to isolate root causes rather than changing configurations by guesswork. This lesson focuses on **distinguishing timestamps observed by applications from instants when data crosses network boundaries**, combining logs, metrics, distributed traces, and packet captures into an evidence chain with explicit error bounds.

> **Scope and safety:** All addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, hostnames, request IDs, and timestamps in this lesson are illustrative data. Only observe authorized hosts, applications, network namespaces, and endpoints. Captures, access logs, distributed traces, HTTP headers, and user identifiers may contain sensitive data. Prioritize timestamp/header metadata, filter by flow, and cap packet counts; do not capture bodies, tokens, cookies, TLS keys, or customer payloads. Do not modify NTP/PTP, disable NIC offloads, or alter production firewalls, proxies, sampling, retries, or timeouts just to “make measuring easier” without an owner, change plan, and rollback. Connection-generating commands must only be used against authorized systems.

---

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Distinguish **business/application instants**, code execution time, socket calls, kernel networking, NIC/packet capture, peer receive, and log ingestion time.
2. Explain why application request duration cannot be equated with network propagation latency or wire RTT.
3. Use a **monotonic clock** for durations within the same process/host and UTC wall-clock for cross-host event correlation, understanding the limits of each.
4. Read NTP/PTP offset, clock skew, drift, timestamp precision, and uncertainty before computing one-way delay.
5. Draw the timeline DNS → queue/pool → TCP → TLS → HTTP → backend → response, including reused connections.
6. Understand kernel/NIC capture timestamps, offloading, queues, and why `tcpdump send time` is not strictly identical to “on-the-wire time.”
7. Distinguish TCP SYN/SYN-ACK RTT, TCP ACK, TLS response, HTTP TTFB, and application completion.
8. Join request IDs/trace IDs, 5-tuples, NAT translations, TCP sequence numbers, and hostnames to correlate logs with packets.
9. Separate event timestamps at reverse proxies/LBs, service meshes, and egress gateways from those at the originating process and final backend.
10. Avoid miscalculations across HTTP/2 multiplexing, gRPC streaming, HTTP/3/QUIC, and TCP retransmissions.
11. Use read-only commands on Linux/Windows to measure clock health, routes, sockets, packet captures, and application timings.
12. Estimate upper/lower latency bounds under clock uncertainty instead of publishing absolute one-way numbers.
13. Analyze sampled/aggregated flow logs and metric histograms without confusing ingestion time with packet time.
14. Design falsification tests capable of distinguishing “slow network,” “slow app,” “proxy queue,” and “DNS delay” hypotheses.
15. Write an investigation report with timestamps, clock sources, flow identities, tools, error bounds, gaps, and confidence-rated conclusions.

## 2. One Request Has Many Different “Instants”

For an HTTP request, the following events may appear:

| Symbol | Location | Measurement Point | What It Does **Not** Prove |
|---|---|---|---|
| `T0` | Client app | Code starts request or logs start | Does not prove TCP was sent |
| `T1` | DNS resolver | Queries hostname / receives A/AAAA | Uncertain which IP socket used |
| `T2` | HTTP client | Begins acquiring connection from pool | Uncertain whether new socket created |
| `T3` | Host kernel | TCP SYN processed/captured | Not absolute on-wire timestamp |
| `T4` | NIC/wire | Frame hits wire at measurement point | Only accurate with proper HW timestamping |
| `T5` | Server host | Captures incoming SYN/TLS/app bytes | Server app may not have read yet |
| `T6` | Server app | Handler invoked/starts processing | May have queued before handler |
| `T7` | Server app | Handler builds response or writes socket | Response may not have left NIC |
| `T8` | Client host | Receives TCP response bytes | App may not have read/decrypted yet |
| `T9` | Client app | Completion callback / HTTP body consumed | Not identical to packet arrival time |
| `T10` | Log platform | Log/trace ingested and indexed | Not the original event time |

Systems may insert additional DNS, proxy, TLS, queue, retry, LB, service mesh, and transport layers. Not all 11 points need measuring for every incident, but you must **state clearly which point you have** rather than lumping everything under “network time.”

### 2.1. Distinguishing Timestamps From Intervals

- **Timestamp:** a point on a time axis produced by a clock, e.g., `2026-12-08T03:00:00.123Z`.
- **Duration:** difference between two timestamps on the same measurement basis, e.g., elapsed `23.4 ms`.
- **Latency:** delay of a clearly defined stage: DNS, connect, handshake, request, queuing, processing, or network.
- **Round-trip time (RTT):** time from sending a unit to receiving its corresponding response at the same observation point.
- **One-way delay (OWD):** duration from one send point to one receive point, requiring calibrated clocks/collection to compute accurately.

Calling every number in a log “latency” without specifying start/end points is the single greatest source of diagnostic error.

## 3. Diagram of Clocks and Boundaries

```text
Client JVM/App                     Network                  Server/Service
  |                                  |                            |
  | t_app_begin                      |                            |
  | (queue / DNS / pool)             |                            |
  | socket write/connect             |                            |
  | kernel TCP/UDP stack             |                            |
  | TX capture (software stamp)      |                            |
  | NIC TX ---- wire --------------->|---- wire ---- NIC RX      |
  |                                  |               RX capture   |
  |                                  |             kernel socket  |
  |                                  |             app read       |
  |                                  |             handler start  |
  |                                  |             app processing |
  |                                  |             response write |
  | RX capture <---- wire -----------|---- wire <---- NIC TX      |
  | app read / callback              |                            |
  | t_app_complete                   |                            |
  |                                  |                            |
  +---- client clock A ----+         +--------- server clock B ---+
         not necessarily same UTC offset / sampling / resolution
```

An intermediate capture point on a switch/router/firewall uses yet another **clock C** and different timestamp semantics. When seeing a packet at A, C, and B, know where each timestamp came from before subtracting.

### 3.1. There Is No Inherent Universal “Network Clock”

NTP or PTP helps synchronize devices, yet **residual measurement error** always remains. Cloud VMs cannot treat millisecond UTC on two hosts as exact simply because both display the same timezone. PTP and hardware timestamping can reduce error when hardware, network, and calibration support them; they do not automatically turn application logs into wire timestamps.

## 4. Decomposing End-to-End Time Accurately

For a request not reusing a connection, a conceptual model:

```text
T_total =
  T_app_queue
+ T_DNS
+ T_connection_pool_or_socket
+ T_TCP_connect
+ T_TLS_handshake
+ T_request_write_and_upload
+ T_server_queue_and_processing
+ T_response_first_byte_and_download
+ T_app_read_and_callback
+ T_retries_and_backoff_if_any
```

This is a **logical model**; stages can overlap (pipelining, Happy Eyeballs, concurrent streams), so not every metric library sums linearly. One interval often includes another—for example, client “connection acquisition” in one library may encompass DNS+TCP+TLS.

### 4.1. Network Latency Differs From Total Application Time

Suppose a user sees `850 ms`:

| Stage | Example Value |
|---|---:|
| Thread + connection pool wait | 210 ms |
| Cached DNS | 0 ms |
| TCP connect | 45 ms |
| TLS handshake | 90 ms |
| Request send and server wait | 360 ms |
| Body receive/deserialize/callback | 145 ms |
| **Total per example measurement** | **850 ms** |

There is no basis to say “network latency is 850 ms.” Inside the `360 ms` server wait lie propagation, server queues, handlers, and proxies; additional measurement points are required to split it.

### 4.2. Client Time Can Include Retries

A request that retries twice—each timing out at 200 ms with 100 ms backoff before succeeding in 50 ms on the last attempt—can total ~550 ms even though the **final transaction** took only 50 ms. Measure request attempt IDs/span links and retry counts rather than comparing total duration against a single SYN/SYN-ACK.

## 5. Wall Clock vs. Monotonic Clock

Wall clocks tie events to calendar dates, timezones, and cross-host correlation; monotonic clocks measure intervals unaffected by wall-clock jumps. On Linux/Java and most environments:

- `System.currentTimeMillis()`, `Instant.now()`, Python `datetime.now(timezone.utc)` return wall time; subject to clock step adjustments, leap handling, or clock synchronization.
- `System.nanoTime()`, Python `time.monotonic_ns()`/`perf_counter_ns()` are suited for elapsed durations **within the same process/time domain**. They do not provide UTC timestamps comparable across hosts.
- On modern OSes, monotonic clocks generally do not go backward, though their rate can experience frequency adjustments; suspend/resume semantics vary by clock source.
- Displayed resolution (nanosecond API) **does not imply nanosecond accuracy**.

### 5.1. Java: Recording Both Wall Timestamp and Monotonic Elapsed

```java
import java.time.Instant;
import java.util.concurrent.TimeUnit;

public final class DurationExample {
    public static void main(String[] args) {
        Instant wallStartUtc = Instant.now();
        long t0 = System.nanoTime();
        try {
            // Work measured inside the same JVM, no network call.
            Thread.sleep(30);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            long elapsedNs = System.nanoTime() - t0;
            System.out.println("wallStartUtc=" + wallStartUtc);
            System.out.println("elapsedMs=" +
                TimeUnit.NANOSECONDS.toMillis(elapsedNs));
        }
    }
}
```

This snippet illustrates how to capture elapsed time; `Thread.sleep(30)` does not guarantee exactly 30 ms due to the OS scheduler. In production code, attach the same request/attempt ID and avoid logging excessive user data.

### 5.2. Python: Guarding Against Wall-Clock Subtraction During NTP Steps

```python
from datetime import datetime, timezone
from time import monotonic_ns

request_id = "req-example-001"
start_utc = datetime.now(timezone.utc).isoformat()
start_ns = monotonic_ns()

# An existing unit of work inside the application.
elapsed_ms = (monotonic_ns() - start_ns) / 1_000_000
print({"request_id": request_id,
       "start_utc": start_utc,
       "elapsed_ms": round(elapsed_ms, 3)})
```

Never subtract client A's `monotonic_ns()` from server B's `monotonic_ns()`; they share no common time origin.

## 6. Clock Offset, Drift, and Adjustments

Key concepts:

| Term | Meaning | Risk |
|---|---|---|
| **Offset** | Difference between local clock and reference at an instant | Timestamp B can appear “before” A |
| **Skew** | Clock timing/offset difference between two hosts | Negative or falsely inflated OWD |
| **Drift** | Rate at which offset changes over time | Start-of-incident offset differs from end |
| **NTP slew** | Clock runs slightly faster/slower to converge | Wall-clock duration may diverge from monotonic |
| **NTP step** | UTC clock jumps abruptly | Subtracting two logs on same host can be negative |
| **Timestamp granularity** | Rounding/display precision, e.g., 1 ms | Two events look simultaneous despite differing order |
| **Accuracy/uncertainty** | Error bound relative to true/reference time | Cannot claim 1 ms OWD under ±10 ms error |
| **Ingestion delay** | Time to ship logs to backend | Search order differs from event order |

A clock printing six fractional digits only proves the **format includes microsecond fields**, not that the host is synchronized to microseconds.

## 7. Inspecting Time Sync State Before Computing One-Way Delays

**Read-only** commands on Linux, depending on runtime/time daemon:

```bash
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status

# If using chrony; may not be installed inside containers
chronyc tracking
chronyc sources -v

# If using ntpd or systemd-timesyncd, choose the corresponding tool
# Read-only commands; do not run makestep or change NTP sources.
```

Notes:

- `date` shows **current wall-clock value**, not relative accuracy between A and B.
- `chronyc tracking` reports offset, frequency, leap status, reference, and estimated error per chrony version. It is a snapshot, not a historical offset for the incident if the clock subsequently changed.
- VMs/containers may inherit the host clock while using different container formatting/timezones; a container lacking `chronyc` does not prove the host is unsynchronized.
- `timedatectl` reporting NTP service active does not mean microsecond-level offset.
- Some PTP deployments use PHC/NIC hardware clocks and separate sync services; comparing application wall clock, PHC, and NIC timestamps requires knowing domains and conversions.

### 7.1. Windows: Read-Only Time and Sync Source Inspection

```powershell
Get-Date -Format o
w32tm /query /status
w32tm /query /peers
```

These commands do not modify the clock. Windows supports multiple sync/domain/hypervisor integrations; peer status is not an absolute guarantee of capture timestamp accuracy. Do not run `w32tm /resync` or change time sources on production machines during unauthorized observation tasks.

## 8. PTP/Hardware Timestamps vs. Software Timestamps

A timestamp may be taken at:

1. Application API upon callback/log event.
2. Kernel during TCP/IP processing or when a packet enters the capture path.
3. NIC driver when the device hands off/receives a packet.
4. NIC hardware timestamping/PHC near frame transmission/reception.
5. Network tap/switch hardware at a separate physical location.

**Hardware timestamps** can be closer to the wire than software timestamps when supported and configured by NIC, driver, PTP/PHC sync, and tooling. However, they still locate the event at **that measurement point**, not across all router hops or application code execution.

### 8.1. Inspecting Capabilities Without Enabling Features

```bash
# Observe NIC timestamping capability without enabling HWTSTAMP mode
ethtool -T eth0
```

Output can show software/hardware TX/RX timestamping, raw hardware clock, and PTP index. It **does not prove the active capture is using hardware timestamps**. Check the capture configuration and source of each timestamp; `tcpdump` defaults to software timestamps depending on the platform.

### 8.2. Do Not Call Every Timestamp “On-the-Wire”

A kernel TX capture can occur before NIC queueing, qdisc shaping, TSO, and serialization. An RX software capture can occur after the NIC receives the frame and the driver processes it. The difference `TX capture A → RX capture B` includes propagation, queueing, NIC/driver effects, and skew; it is not pure propagation.

## 9. Uncertainty When Subtracting Two Hosts' Timestamps

Let:

- `A_send`: time A records packet sent.
- `B_recv`: time B records packet received.
- `δ_A`: A's clock offset relative to true UTC.
- `δ_B`: B's clock offset relative to true UTC.
- `ε_A, ε_B`: capture/clock errors and uncertainties.

Conceptual formula:

```text
True delay ≈ (B_recv - A_send) - (δ_B - δ_A)
             - capture_timestamp_bias_correction

Uncertainty must include:
  A clock error + B clock error
  A/B capture-point timestamp error
  timestamp resolution + calibration uncertainty
```

Do not apply the formula as though every `δ` and capture bias is always known precisely; if missing, report only a **plausible range** or avoid claiming absolute one-way values.

### 9.1. Example With Known Offsets

```text
A capture TX:                03:00:00.100 UTC-like
B capture RX:                03:00:00.111 UTC-like
Estimated A clock offset:    +0 ms
Estimated B clock offset:    +8 ms
Capture bias:                ignore only for this teaching example

Raw B - A:                  11 ms
After clock offset:         11 - (8 - 0) = 3 ms
```

If combined clock/capture uncertainty is ±5 ms, the reasonable conclusion is a **central estimate of 3 ms within wide error bounds** (simplified, could span 0). Never report “network delay = 3.000 ms” as an exact measurement.

### 9.2. Negative Results Do Not Mean Packets Traveled Backward in Time

```text
A transmit timestamp:        03:00:00.100
B receive timestamp:         03:00:00.098
Raw B-A:                     -2 ms
Actual A->B path delay:      positive
Possible cause:              B clock behind A by > actual delay
```

Before blaming packet capture, check UTC conversion, offsets, capture points, and packet matching. A negative result shows **direct subtraction is invalid**, not that the program logged data out of order.

## 10. RTT Can Be Measured on One Clock, Yet Still Requires Event Context

Host A sends TCP SYN at `t0` and receives SYN-ACK at `t1`. The difference `t1 - t0` uses **A's single clock**, avoiding cross-host clock offset. Still, the measurement is not pure propagation:

```text
RTT observed at A =
  A TX stack/queue portion
+ A->B network/path delay
+ B SYN processing/queue
+ B->A network/path delay
+ A RX stack/capture processing
```

TCP SYN-ACK timing is also affected by SYN cookies, firewalls, TCP fast-open/transport implementations, and OS scheduling; an **application handler** usually does not process SYN directly. RTT from another TCP ACK cannot automatically be treated as app receipt/commit of a request.

### 10.1. RTT/2 Is Not Guaranteed OWD

If RTT is 40 ms, saying “20 ms each way” implicitly assumes symmetric paths and no queueing/processing. In networks with asymmetric routing, VPNs, egress NAT, or one-way congestion, forward and return OWD differ. You may use 20 ms as an estimate **under explicitly stated assumptions**, not as an independent measurement.

## 11. Why a “Write Completed” Log Does Not Prove a Packet Left the NIC

In many socket APIs, write/send completion only means data was **copied into the kernel socket buffer** or accepted by transport for sending. Ahead still lie:

- TCP segmentation and congestion window.
- Nagle/transport pacing or socket corking.
- qdisc/traffic shaping, kernel send queue.
- TLS library encryption/record assembly.
- NIC driver queue and hardware transmission.
- Retransmission if ACK does not arrive.
- Proxies/gateways if the app actually connects to a proxy.

Example:

```text
12:00:00.100 app logs write() completed
12:00:00.105 TLS record made available to TCP
12:00:00.113 kernel capture observes outgoing TCP segment
12:00:00.117 NIC actually transmits on wire (hypothetical)
```

Without separate instrumentation at those boundaries, you cannot auto-populate all four timestamps. In HTTP/2 requests, the app produces stream DATA frames and the library still schedules across streams.

## 12. A “Received” Log Is Not Necessarily Packet Arrival at the Host

A server log `request received 03:00:00.200Z` could represent:

- reverse proxy having parsed full HTTP headers;
- framework middleware after authentication/filters;
- handler dispatched from the event loop after queueing;
- app having finished reading the full body;
- access log emitted **when response finishes**, yet labeled as start time;
- log platform assigning timestamp at ingest rather than event time.

If the NIC received the packet at `03:00:00.150Z` while the handler logged at `03:00:00.200Z`, the 50 ms span can include RX stack, accept queue, TLS parse, HTTP parse, runtime scheduler, and connection admission. It does not prove the network path took 50 ms.

### 12.1. Read Log Field Semantics

Fields like `timestamp`, `request_time`, `upstream_response_time`, `duration`, and `start_time` are not uniform across Envoy, NGINX, HAProxy, Java frameworks, OpenTelemetry, and cloud load balancers. Check the exact event source/version/config definition before selecting correlation points.

## 13. Application Event Time Differs From Log Ingestion Time

A typical log pipeline consists of:

```text
Application event (T_event)
  -> application logger queue
  -> stdout/file/socket
  -> log agent buffer/batch
  -> network transport
  -> log collector
  -> indexing
  -> dashboard ingestion (T_ingest)
```

If an event happened at 03:00:00Z but was indexed at 03:00:15Z, observability tools may show two timestamps. Distinguish the **event timestamp** from the source from the **receive/ingestion timestamp**. Sorting by ingestion order easily scrambles multi-host sequences due to batching and retries.

### 13.1. Log Delay Does Not Mean Application Packet Delay

A log shipper hitting a 30-second queue/backpressure stall can make a batch of events appear late even when wire requests took only 10 ms. Never use the moment a dashboard “just showed errors” as the exact second a network outage started.

## 14. Distributed Traces: Span Start/End Are Not Wire Captures

A distributed trace shows:

```text
TraceId: example (redacted)
Client span:
  start=03:00:00.100Z; duration=250 ms
Service gateway span:
  start=03:00:00.142Z; duration=178 ms
Server handler span:
  start=03:00:00.165Z; duration=120 ms
```

Spans reflect instrumentation boundaries: a client span may include scheduling/connection pool/retries; a server span may start after network/TLS/proxy queueing. Moreover, **cross-host wall-clock offset** can make parent/child spans appear inverted. Use per-span monotonic duration/SDK semantics and clock synchronization metadata before inferring a “network gap” from waterfall spacing.

### 14.1. Trace Context Is Not a Packet ID

Headers `traceparent`/`tracestate` or request IDs link logs across HTTP services, yet are generally **unreadable inside encrypted TLS packet captures**. Without authorized TLS-aware proxy/access logs, join trace→packet via socket addresses, request timings, connection IDs, stream IDs, and per-flow metadata at an appropriate confidence level. Do not decrypt TLS traffic to inspect secrets during routine troubleshooting.

## 15. DNS Timestamps Are Lookup Events, Not HTTP Transmission

A request might produce zero DNS packets: libraries use DNS caches, connection pools, cached IP/service discovery, proxies resolving hostnames, or prior resolver lookups. Conversely, `dig`/`getent` queries the shell's resolver, which may differ from Java `InetAddress`, Netty DNS client, or a proxy.

| Event | Measurable Timestamp | Pitfall |
|---|---|---|
| App calls resolver | Method entry/trace span | May return cache immediately |
| DNS request leaves client | UDP/TCP DNS capture | Absent if cached |
| DNS response reaches client | Inbound capture | App may not have read yet |
| Resolver returns A/AAAA | App library log | Uncertain socket used first IP |
| Proxy looks up origin | Proxy-side log/DNS | Client sees no origin DNS |
| HTTP connection reused | Socket metadata | No new DNS/TCP/TLS for request |

**Rule:** record QNAME, QTYPE, DNS resolver, TTL/cache, actual socket remote IP, proxy decision, and time. Never assume a past request used whatever IP a current DNS lookup returns.

## 16. TCP Handshakes Belong to Connections, Not Individual Requests

A new TCP connection has `SYN → SYN-ACK → ACK`; measuring `SYN→SYN-ACK` on **one machine** can estimate handshake RTT, but does not prove an HTTP request reached the application. LBs/SYN proxies can answer SYN-ACK, listener backlogs/host firewalls can interfere; socket ACK is transport-level, not application commit.

With HTTP keepalive or HTTP/2, many HTTP requests reuse one TCP/TLS connection. Matching an application request to a nearby SYN in a capture can link the **wrong transaction**. A 500 ms request does not necessarily have a corresponding SYN/TLS ClientHello at that timestamp.

### 16.1. SYN Retransmissions Skew RTT Measurements

```text
A TX SYN #1: 03:00:00.100  (lost)
A TX SYN #2: 03:00:01.100  (received by B)
A RX SYN-ACK: 03:00:01.130

From retransmitted SYN #2: observed 30 ms
From original SYN #1: observed 1030 ms including retransmit timer
```

The two results answer **two different questions**. When investigating application timeouts, retain both timestamps and identify packet duplicates (5-tuple, TCP seq/options, capture time).

## 17. TCP Retransmissions, ACKs, and Packet Ordering

A TCP segment `seq=1000,len=1200` may be dropped and retransmitted with the same sequence range. If B receives the retransmitted copy, `B_recv − A_first_send` includes **RTO/fast-retransmit waiting time**, not one-way propagation.

When matching two packet captures, use:
- 5-tuple (post-NAT), TCP flags, sequence/ACK numbers, payload length, TCP timestamp options, and time;
- retransmission, fast retransmit, SACK/DSACK, and reordering indicators;
- offload context: TSO/GRO can alter packet segmentation;
- proxy/LB TCP termination details: the two legs **do not share a TCP sequence space**.

TCP ACKs can be cumulative/delayed; an ACK indicates transport acknowledged receipt per TCP state, **not that the server handler finished reading, committed to DB, or returned HTTP 200**.

### 17.1. Do Not Equate Wireshark Warnings With Packet Loss

Wireshark may colorize “TCP Retransmission,” “Out-of-Order,” or “Dup ACK” from the capture's perspective. Capture packet loss from sampling/dropped frames also causes false retransmission inferences. Compare multiple vantage points, capture drop counters, NIC/OS counters, and app symptoms; a red line in the GUI is not automatically a network root cause.

## 18. TLS Handshake Is a Separate Phase From TCP Connect

After TCP may come TLS 1.2/1.3 handshakes, resumption, client certificates/mTLS, trust validation, ALPN, and proxy interception. Calling the same URL requires TCP+TLS initially, whereas subsequent requests reusing the connection only need HTTP exchanges; timings differ drastically.

```text
Client socket established
   -> TLS ClientHello (SNI/ALPN)
   -> server handshake messages
   -> cert validation / optional client auth
   -> TLS ready
   -> HTTP request/response
```

Do not assume TLS always takes exactly one or two RTTs. Version/mode and measurement point dictate it. If HTTPS goes through HTTP CONNECT, measure client→proxy connect, CONNECT, proxy→origin connect, and origin TLS separately; there may even be two TLS sessions when authorized TLS inspection is active.

### 18.1. Wrong Clocks Can Cause TLS Validation Failures

X.509 certificates have validity windows. A client wall clock off by days can trigger “certificate not yet valid/expired” even over a fast network path. This is a **system time error affecting security**, not network latency. Verify truststore, SNI, validity, and clocks; never disable certificate verification as a fix.

## 19. HTTP TTFB, Total Time, and Server Handler Time

- **Client duration**: interval defined by app/HTTP library; may include DNS, pool, TCP/TLS, retries, send, server wait, and response read.
- **TTFB** (*time to first byte*): from the tool's start point to the first response byte; may include DNS/TCP/TLS.
- **Server handler duration**: instrumented handler execution span; usually excludes inbound queues, TLS parsing, and outbound proxies.
- **Proxy upstream time**: from proxy calling upstream to response per reverse-proxy semantics, not synonymous with backend handler time.
- **Full transfer duration**: includes response body bytes/flow control and client deserialization, very different from request header TTFB.

### 19.1. curl Timings Are Cumulative Milestones, Not Additive Segments

```bash
# Only against authorized endpoints; this command generates a real HTTPS request.
curl --silent --show-error --output /dev/null \
  --connect-timeout 5 --max-time 15 \
  --write-out 'dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.partner.example/health'
```

Example without proxy/retries, new connection:

```text
dns=0.015 connect=0.045 tls=0.100 ttfb=0.520 total=0.650 (seconds)
DNS ≈ 15 ms
TCP incremental ≈ 45 - 15 = 30 ms
TLS incremental ≈ 100 - 45 = 55 ms
TLS ready -> first response byte ≈ 520 - 100 = 420 ms
Response body drain ≈ 650 - 520 = 130 ms
```

Do not sum `15+45+100+520+650`, as each value is a cumulative milestone **including** earlier phases. With forward proxies, connection reuse, or HTTP/3, read the client/phase semantics rather than applying the formula blindly.

## 20. HTTP/2 and gRPC: Many Logical Requests on One TCP Connection

HTTP/2 multiplexes multiple streams over TCP/TLS; a gRPC call can involve HEADERS/DATA/trailers, flow control, retries, or long-lived streaming. An encrypted TCP segment can hold data from multiple logical streams, so do not link a TCP seq/ACK to a gRPC request by picking the “closest timestamp.”

Use client/server trace IDs, RPC method/stream labels, transport metrics, HTTP/2/gRPC telemetry, and authorized proxy logs at boundaries. TCP packet loss on one connection can trigger **head-of-line blocking** affecting multiple streams; a slow span does not prove packets belonging specifically to it were lost.

### 20.1. Streaming Duration Is Not a Single Network Latency

If a gRPC stream stays open 5 minutes by business design, a total span of 300 s is valid. Measuring latency requires defining *per-message* send/read events, sequence/request IDs, flow-control waits, heartbeats, and deadlines. Never call total lifespan a “300-second one-way delay.”

## 21. HTTP/3/QUIC Does Not Use TCP SYN

QUIC typically runs over UDP and implements its own connection setup, encryption, retransmission/loss recovery, and streams; HTTP/3 produces no TCP SYN/SYN-ACK on the path. QUIC Connection IDs can preserve logical connection identity across NAT rebinding/migration; UDP 5-tuples may change.

- Do not filter solely on `tcp port 443` and conclude HTTP/3 sent no packets.
- Passive UDP captures generally cannot read HTTP request/stream metadata due to encryption.
- Client/server QUIC transport traces/counters can expose RTT, handshake, PTO, packet loss, and stream timings; packet numbers/encryption and tooling depend on version.
- Browsers can fall back to HTTP/2/TCP, so record actual ALPN/protocol.
- One-way timestamps still require synchronized clocks and exact capture points.

## 22. Proxy/LB/Service Mesh Creates Multiple Legs With Different Clocks

```text
Client A -- TCP leg 1 --> Forward proxy P
       P -- TCP leg 2 --> LB L
       L -- TCP leg 3 --> Mesh ingress M
       M -- TCP leg 4 --> Backend B
```

Each leg can have distinct NAT, TLS termination, connection pooling, TCP sequence spaces, and timestamp sources. If app A reports 300 ms duration and backend handler B reports 40 ms, **260 ms is unallocated time**, not 260 ms of network transit. It could be DNS, pooling, proxy authentication, gateway queueing, retries, TLS, response transfer, or scheduling.

### 22.1. NAT and Correlation IDs

A sends `10.10.4.20:51872 → 203.0.113.25:443`, and a firewall SNATs to `198.51.100.10:40123`. A server capture filtering on the original source will see zero packets even when the network is healthy. Correlate NAT mapping/session logs, connection time, and 5-tuples at each hop; across L7 proxies, link via request/trace IDs since TCP seq changes.

## 23. Kernel Capture Timestamps Differ From Wire Exit Time

Linux software TX captures can occur **before qdisc/driver/NIC queues and segmentation**, while RX software timestamps can occur **after NIC/driver/NAPI/interrupt moderation**. Therefore `TX capture A→RX capture B` includes host/capture hook delays, not pure propagation.

### 23.1. Offloads Make Capture Views Differ From the Wire

| Feature | Effect on Capture | Do Not Infer |
|---|---|---|
| TSO | TX capture shows huge TCP payloads before NIC segmentation | “Ethernet MTU is 64 KiB” |
| GSO | Segmentation deferred downward | One large segment like capture appeared on wire |
| GRO/LRO | RX capture may coalesce multiple segments | One giant packet arrived on wire |
| Checksum offload | TX capture flags uncomputed/incorrect checksum | Packets were corrupted |
| Interrupt coalescing | RX processing occurs in batches | Exact wire delay equals CPU timestamp |
| Tunnel offload | Inner/outer headers appear at different hooks | Packet definitely traversed the right tunnel |

Read-only commands:

```bash
ethtool -k eth0
ethtool -S eth0
ethtool -T eth0
```

**Never disable offloads** on production just to make PCAPs look prettier. Record timestamp/offload capabilities and capture at suitable vantage points; NIC `ethtool -T` supporting hardware timestamps **does not prove** the current capture used them.

## 24. Queueing/Scheduling Between App and Wire

Within a host there may be:
- thread pool / HTTP client connection pool wait;
- JVM GC pauses, runtime scheduling, CPU throttling;
- TLS encryption/record buffering;
- socket send queue, TCP congestion window/pacing;
- qdisc shaping, driver/NIC TX ring;
- server kernel accept queue, reverse proxy admission queue;
- client read callbacks/deserialization after RX.

| Observation | Investigate First |
|---|---|
| App begin→write 80 ms, TX capture near write | App/queue/GC/pool |
| App write finishes then TX capture lags | Kernel send queue/qdisc/NIC (capture point still has error) |
| A TX→B RX high with calibrated clocks | Network/middleboxes or capture biases |
| B RX→handler start high | Proxy/TLS parse/accept queue/scheduler |
| Handler end→B TX high | Response queue/serialization/flow control |
| A RX→client complete high | Callback/deserialization/processing |

Note: socket `write()` returning usually means bytes were accepted into the buffer, not guaranteed to have left the NIC; receiving a TCP ACK also does not mean the backend app finished processing.

## 25. Payload Size, Serialization, and Throughput

A large transfer can take time simply to **serialize enough bits onto the link**, not because one-way propagation is high:

```text
Serialization time (ideal) = bits / line rate
1500 bytes at 100 Mb/s:
  (1500 * 8) / 100,000,000 ≈ 0.00012 s = 0.12 ms

16 MiB at 10 Mb/s:
  (16 * 2^20 * 8) / 10,000,000 ≈ 13.42 s
  (before Ethernet/IP/TCP/TLS overhead, queueing, retransmission)
```

If a 16 MiB HTTP POST takes 14 seconds while SYN RTT is 5 ms, do not call it “14-second network latency.” It may be near the throughput lower bound or server/proxy buffering. Compare bytes, bandwidth, retransmissions, TCP receive window, congestion control, and app body processing.

## 26. How to Match Packets Across Two Measurement Points

Example from A and B:

```text
A TX candidate:
  src=10.10.4.20:51872 dst=10.40.8.15:443
  TCP seq=1219920, ack=88550, len=1200
  capture=03:00:00.100

B RX candidate:
  src=10.10.4.20:51872 dst=10.40.8.15:443
  TCP seq=1219920, ack=88550, len=1200
  capture=03:00:00.109
```

These are **candidates for the same segment**, not automatically the exact same occurrence. Check for TCP retransmissions, TSO/GRO splitting/merging, options, NAT/connection reuse, and capture packet loss. Through an L7 proxy, the two legs have independent TCP sequence spaces; bridge via request/trace IDs + proxy/NAT logs.

### 26.1. Matching Criteria by Confidence Level

| Level | Evidence | Limitation |
|---|---|---|
| Low | Same timestamp and TCP port | Multiple connections share ports |
| Medium | Compatible 5-tuple and timestamps | NAT/reuse/retransmits |
| Higher | 5-tuple + seq/ack/flags/len/options + NAT mapping | Offloads and proxy termination |
| Strong | Multi-point capture, synchronized clocks, matching packet occurrence + app/trace ID | Still requires measuring clock/capture uncertainty |

Never say “matched every exact byte of the request” when TLS encryption and transport multiplexing obscure the application payload.

## 27. IPv4, IPv6, and Different Routes Skew Comparisons

A hostname has A/AAAA records, and the client picks IPv6 while the operator filters only IPv4 `host 203.0.113.25`. Seeing zero IPv4 packets does not prove the app never connected. Across VPN/NAT64/proxies, the IP family of client→proxy can differ from proxy→origin.

Mini checklist:
- Actual remote IP:port and address family of the **application socket**.
- Source IP and interface/network namespace.
- IPv4/IPv6 routes and corresponding NetworkPolicies/SGs.
- Whether return path is symmetric, ECMP/overlay/VPN segments.
- Do capture filters cover TCP/UDP, v4/v6, and NAT translations?
- Which timestamp belongs to inner TCP vs outer tunnel packet?

RTT/2 estimates one-way delay only under an assumption of relatively symmetric paths; it is not a true OWD measurement.

## 28. Safe and Properly Timed Packet Capture

Illustrative Linux command for authorized hosts/flows only:

```bash
# Single measurement point, capped at 100 packets and 128 bytes per packet.
# Replace eth0/IP with actual source interface and post-NAT IP as appropriate.
sudo tcpdump -ni eth0 -tttt -s 128 -c 100 \
  'host 198.51.100.20 and tcp port 443'
```

- `-nn` (if used) avoids DNS/service-name resolution that adds display delay/traffic; e.g., `-n` disables hostname resolution.
- `-tttt` displays date/time in the host's timezone, not guaranteed UTC or wire timestamp. Record timezone alongside output.
- `-tt` prints fractional Unix epoch seconds, convenient for UTC conversion; timestamp source remains the capture platform.
- `-s 128` caps snap length, though IP/TCP headers/extensions and partial payloads can still be sensitive; `-c 100` caps packet count rather than wall time (if traffic stops, the command may wait).
- For saved PCAP files, enforce secure storage, retention, RBAC, and redaction. Never capture full HTTP payloads/tokens or TLS key logs.
- `tcpdump` requires privileges/capabilities; lacking permissions is a measurement blocker, **not** proof the network is idle.
- Host TX/RX captures can differ from the NIC wire due to offloads and drivers; record tool-reported packet drops.

### 28.1. Many Reasons a Capture Sees No Packets

| Possibility | Cross-Check |
|---|---|
| Wrong IP in filter due to NAT/proxy | Socket/NAT/session logs |
| Wrong netns/NIC/VLAN/tunnel layer | Interface list, routes, Pod/host topology |
| DNS picked IPv6/QUIC instead of IPv4/TCP | Actual socket protocol/family |
| Capture started after packet already passed | App request time/clock |
| Sampling/offload/kernel drop | Capture statistics/NIC counters |
| App has not called socket yet (queued) | App events/connection pool metrics |
| Packet dropped at an earlier hop | Capture at an upstream point if authorized |

Never change firewalls/routes just because `tcpdump` was empty before proving it was at the **right measurement point**.

## 29. Linux Diagnostics: Reading Clocks, TCP, and Routes Together

```bash
# Clocks (without modifying NTP):
date -u '+%Y-%m-%dT%H:%M:%S.%NZ'
timedatectl status
chronyc tracking

# Listening/established sockets:
ss -tnpi
ss -ltnp

# Route selection for the exact IP:
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:abcd::20

# TCP/kernel/NIC counters, take two timestamped snapshots:
nstat -az
ip -s link show dev eth0
ethtool -S eth0
```

If `chronyc`, `nstat`, `ethtool`, or `ss` are absent from the image, use platform-supported tools; do not install packages or request privileged containers merely to observe. `ss -ti` can show estimated RTT/retransmission state for a socket, but is not a packet-by-packet historical transcript and the socket may already be closed when inspected.

### 29.1. CPU, GC, and Scheduler as Corroborating Data

Inspect JVM GC pause logs, process CPU, container CPU throttling, event-loop lag, and connection pool pending counts. A 250 ms pause coinciding with a slow client span while TCP RTT stays flat points toward **runtime delay**; do not restart the JVM, disable GC, or alter node resource quotas before verifying with app/platform owners.

## 30. Windows Diagnostics and Clock Context

Read-only PowerShell:

```powershell
Get-Date -Format o
w32tm /query /status
Get-NetTCPConnection -State Established |
    Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv6
```

`Test-NetConnection` to a host/port is an **active traffic-generating test**, use only against authorized endpoints. Windows Performance Monitor/ETW/network tracing offer deeper visibility, though enabling collection, retention, and payload capture requires approval. Windows event log timestamps, ETW/QPC, PowerShell wall time, and packet captures do not automatically share the same precision.

## 31. Cloud Flow Logs and Firewall Logs Are Usually Aggregated

A VPC flow log can summarize a **1–10 minute window**, 5-tuple, action, bytes, packets, and start/end times. It does not necessarily record every SYN, HTTP request, or retransmission. Providers may sample, aggregate, or lag in delivery; read field semantics for the specific log type.

Example:

```text
Flow log:
  start=03:00:00Z end=03:01:00Z
  src=10.10.4.20:51872 dst=10.40.8.15:443
  packets=48 bytes=60000 action=ACCEPT

Application:
  request start=03:00:22.100Z
  request timeout=03:00:22.900Z
```

**Do not** state “the network accepted that exact request at 03:00:22.100” from a 60-second aggregate record; `ACCEPT` at the logging hook is that layer's verdict and does not prove the backend received full data/responses. You need packet/app/proxy evidence for the exact window.

### 31.1. Log Ingestion Order Can Differ From Event Order

Firewall logs arriving after 30 seconds, app logs after 2 seconds, packet captures uploaded after 5 minutes: dashboard display order depends on pipelines. Sort by **normalized event time**, while recording `ingestion_time` to explain late or missing data.

## 32. Metric Percentiles/Histograms Do Not Identify Which Packet Was Slow

A classic Prometheus histogram can return client request p95 latency:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_client_request_duration_seconds_bucket[5m])
  )
)
```

Illustrative only: metric/bucket names and labels must exist in your actual environment. This is the **distribution of application request duration over a 5-minute window** per instrumented start/end, not one-way wire delay and not a single trace.

Do not:
- Subtract client p95 − server p95 and claim “p95 network latency”; percentiles of different sets do not add or subtract linearly.
- Compare percentiles across two clusters with different sample rates or traffic mixes to infer packet behavior.
- Call a `request_duration` histogram “RTT” when it includes server processing/retries.
- Use a 5-minute bucket to explain a 200 ms outage down to the exact second.

Combine controlled high-cardinality request IDs in logs/traces with aggregate metrics to isolate cohorts, rather than stuffing trace IDs into Prometheus labels and causing cardinality explosions.

## 33. Sampling and Selection Bias in Logs/Traces

If tracing samples at 1%, a flow experiencing packet loss may have zero traces; do not infer “no error traces → healthy network.” Head-based sampling can miss rare failures; tail-based sampling may preferentially capture slow/error traces, making the sample unrepresentative of the overall request population.

Fields to record:
- Sampling rate/method at client, proxy, and server.
- Collector/exporter drops or backpressure?
- Was `traceparent` stripped/rewritten by a gateway?
- Is there log-level sampling by error, retry, or size?
- Event time vs ingest time for each sample.
- Metric histogram denominator/traffic mix, endpoint/zone/protocol.

**Do not raise tracing to 100% fleet-wide** or dump full headers to hunt one random failure without an owner and privacy/performance budget. Prefer scoped sampling for a specific cohort/endpoint once approved.

## 34. Complete Worked Timeline and Error-Bound Example

Assume a short exchange:

```text
Client app wall start (A):         03:00:00.080Z
A kernel TCP data TX capture:      03:00:00.100Z
B kernel TCP data RX capture:      03:00:00.108Z
B handler start log:               03:00:00.118Z
B handler end log:                 03:00:00.158Z
B kernel response TX capture:      03:00:00.162Z
A kernel response RX capture:      03:00:00.173Z
Client app completion:             03:00:00.190Z

Measured clock offset B minus A: +5 ms
Estimated total cross-host capture uncertainty: +/- 4 ms
```

Conditional breakdown:

1. App A start→A TX capture = `20 ms`: **client-side pre-wire path**, includes queue/socket/capture bias; not automatically DNS.
2. A TX→B RX raw = `8 ms`; subtracting B−A offset = `8−5 = 3 ms` estimated. With ±4 ms uncertainty, do not publish this as an exact 3 ms propagation delay.
3. B RX capture→handler start: raw `10 ms` on B's clock, may include TLS/proxy/runtime scheduling/capture effects.
4. B handler start→end = `40 ms` on B's clock (assuming same timebase and no wall-clock step; monotonic duration is safer).
5. B handler end→B TX capture = `4 ms`: output/scheduler/stack.
6. B TX→A RX raw = `11 ms`, but in this direction `A_recv − B_send`; since B is 5 ms ahead, corrected ~`11+5=16 ms`. Differing from A→B may reflect asymmetric paths/queues or capture uncertainty.
7. A RX→client completion = `17 ms`: client read/deserialization/callback.
8. Total A app start→complete = `110 ms` on the same host (should be instrumented with monotonic duration).

**Mathematical note:** the intervals above assume a hypothetical model of the exact same packet occurrences, same request, zero retransmissions, and consistent boundary semantics. With offset uncertainty, do not add central estimates while ignoring error bounds. Why the corrected return (16 ms) differs from forward (3 ms) is a **hypothesis to test**, not automatic proof a router is broken.

## 35. Example Log Structure to Avoid Timestamp Confusion

```json
{
  "event_time_utc": "2026-12-08T03:00:00.100Z",
  "event_name": "http_client_request_start",
  "service": "checkout",
  "instance": "pod-checkout-example",
  "trace_id": "example-redacted",
  "span_id": "example-redacted",
  "request_attempt": 1,
  "target_host": "api.partner.example",
  "remote_ip": "198.51.100.20",
  "remote_port": 443,
  "protocol": "TCP",
  "clock_source": "wall_utc_for_event",
  "elapsed_ms_from_monotonic": 0,
  "sampled": true
}
```

In production, trace IDs should be random/opaque with controlled retention; omit customer IDs, Authorization headers, or bodies. Never claim raw Unix/wall times in logs are standard UTC if the logger actually uses a local timezone; schemas must define timezone/offset or format explicitly.

### 35.1. Multi-Phase Logging Sharing One Attempt ID

```text
trace=t1 attempt=1 +0.0ms  start
trace=t1 attempt=1 +8.5ms  pool_acquired
trace=t1 attempt=1 +9.1ms  connect_start remote=198.51.100.20:443
trace=t1 attempt=1 +22.2ms tcp_connected
trace=t1 attempt=1 +47.9ms tls_connected
trace=t1 attempt=1 +55.0ms request_body_enqueued
trace=t1 attempt=1 +172ms response_headers_received
trace=t1 attempt=1 +184ms response_body_complete
```

The `+...ms` offsets are measured from the monotonic start of the **same process/attempt**, so durations can be subtracted without cross-host clock skew. Correlating with the server still requires absolute event time and trace/request IDs with clock uncertainty.

## 36. 17-Step Systematic Investigation Process

1. **Lock down symptom:** request/flow, timestamp, source/destination, HTTP/TLS/TCP error, scope.
2. **Determine event semantics:** does the app log record start, finish, send, queue, or ingestion?
3. **Select timebase:** wall UTC for correlation; monotonic for per-process duration.
4. **Synchronize time context:** timezone, offset/skew/drift, NTP/PTP status, and precision.
5. **Record request identity:** trace ID/span ID, attempt ID, connection ID, and retries.
6. **Identify actual path:** DNS A/AAAA, proxy/LB/mesh, NAT, protocol family, TCP/UDP.
7. **Gather app/client phase timings:** queue, DNS, connect, TLS, send, TTFB, response drain.
8. **Gather server/proxy timings:** ingress/queue/handler/upstream/read/write per semantics.
9. **Inspect sockets/routes on exact host/netns:** 5-tuples, active connections, selected IP.
10. **Measure clock/capture limitations:** NTP tracking, software/hardware timestamp source, NIC offloads.
11. **Perform scoped packet capture:** right interface/filter/time window, bounded snaplen/count, authorized.
12. **Match packet occurrences:** seq/ack/len, retransmits, NAT maps, direction.
13. **Compute deltas safely:** same-clock deltas first; cross-host only when offset/uncertainty are known.
14. **Read flow logs/metrics as aggregates:** do not interpolate per-packet events directly.
15. **Formulate falsifiable hypotheses:** app scheduler, proxy queue, TCP loss, DNS, server load...
16. **Contrast scopes:** single Pod/zone, direct vs proxy, v4 vs v6, small vs large, with/without retry.
17. **Report and hand off to owner:** evidence, uncertainty, change/rollback if needed, post-verification at exact boundaries.

Each step should answer: “Which event is measured?”, “Which clock?”, “Which exact flow?”, and “What data would falsify the current inference?”

## 37. Hypothesis → Falsifying Evidence Matrix

| Hypothesis | Testable Prediction | Key Falsifying Evidence |
|---|---|---|
| App queue causes delay | App begin→socket write gap grows | Monotonic gap is small, packet left early |
| Slow DNS | Large client DNS phase, DNS packets/retries | No DNS on request due to cache/reuse |
| TCP network loss | Matched retransmits/capture drops on both sides | No packet loss, delay precedes socket |
| Proxy queue | Large P ingress→P upstream connect gap | Proxy forwards immediately, backend processes slowly |
| Slow TLS negotiation | Large connect→TLS-ready, handshake flights delayed | Connection reused, TLS did not re-run |
| Slow server handler | Large monotonic handler duration | Handler fast, queue precedes handler |
| Clock skew creates negative OWD | NTP offset/uncertainty explains negative delta | Synchronized hardware timestamps still conflict |
| Capture TX precedes wire | Offload/qdisc/NIC queue differs from hook | HW timestamp can pin TX boundary |
| Delayed log ingestion | Event time accurate, ingest time late | True app event time is also late |
| Flow log ACCEPT proves app receipt | Insufficient alone, need B RX/HTTP log | B never received or app failed to parse |
| Retries inflate total request | Multiple attempts/backoff spans | Single attempt, zero backoff |
| Slow IPv6 route | App picks AAAA, v6 SYN/retries | App socket is IPv4 or proxy path |
| Large response download | Low TTFB, high total/body time | TTFB also slow and body tiny |
| BGP/VPN failover | Route transition matches timestamp | Route and tunnel state stable, only app paused |

## 38. Expressing Certainty and Limitations

| Level | Permitted Statement | Do Not Say Yet |
|---|---|---|
| **Single observation** | “A capture saw TX candidate at 03:00:00.100” | “Packet hit the wire at that exact instant” |
| **Correlation** | “Slow request coincided with TCP retransmit” | “Retransmit definitely caused the delay” |
| **Strong hypothesis** | “A TX, B no RX with valid same-window capture” | “Firewall X is broken” without logs |
| **Bounded estimate** | “Central OWD ~3 ms, uncertainty ±4 ms” | “Exact OWD is 3.000 ms” |
| **Verified cause** | Chain app→socket→packet→peer + falsification + post-check | Asserting solely from p95 charts |
| **Unverified** | “Peer B lacks packet captures/logs” | Fabricating B ACCEPT or zero transit time |

State “same window” when timestamps have minute resolution; claim “occurred before” only when separation exceeds uncertainty and causal/ordering evidence is sufficient. Do not label every unknown gap “network latency.”

## 39. Case Study A — App Logs 250 ms Before SYN Appears

**Symptom:** Java client logs `request_start=03:00:00.100Z`; TCP SYN appears on source capture at `03:00:00.350Z`, while SYN→SYN-ACK RTT is only 8 ms.

**Hypothesis:** 250 ms client-side pre-network delay (pool, DNS, scheduler, event loop). However, the capture might have missed an earlier SYN, or the request reused an existing connection and the 03:00:00.350 SYN belonged to another request.

**Test:** Match exact attempt ID, socket creation/start, client monotonic spans, pool wait/GC logs, capture 5-tuple, and DNS phase. If the SYN belonged to a different request, subtracting them is invalid.

**Conclusion:** Only when confirmed to be the same connection/attempt may you record “client-side pre-connect gap ~250 ms”; **never** log “250 ms slow network” from those two timestamps.

## 40. Case Study B — Negative One-Way Delay Due to Clock Skew

**Data:**

```text
A TX capture:              03:00:00.100Z
B RX capture:              03:00:00.097Z
Raw B-A:                   -3 ms
A clock offset:            +2 ms
B clock offset:            -6 ms
Assumed capture bias:      negligible only in this exercise
```

**Calculation:** Offset B−A = `−6−(+2)=−8 ms`; corrected OWD = `−3−(−8)=5 ms`.

**Limitations:** If each offset carries ±4 ms uncertainty, do not publish 5 ms as exact; combined uncertainty also includes capture bias. Verify UTC conversion and exact packet occurrence matching. Never alter production NTP just to make graphs look tidy.

## 41. Case Study C — Log Collector “Arrives Late” Even When Network Is Fast

**Symptom:** At 03:00:01 the app logs HTTP 200; dashboard displays the event at 03:01:05 and reports “65-second network delay.”

**Evidence:** Event timestamp inside JSON remains 03:00:01, log agent batch queue filled up, collector `ingest_time` is 03:01:05; client monotonic request duration was 42 ms, and TCP packet capture is normal.

**Analysis:** This is log ingestion lag, not 65 seconds of HTTP data transit. Inspect logging pipeline/backpressure, separate event vs ingestion time, and check for log sampling drops.

## 42. Case Study D — Proxy Queue Inflates App Latency While TCP RTT Is Low

**Symptom:** Client HTTP duration 420 ms, client→proxy TCP SYN RTT 4 ms, backend handler 30 ms. Operator attributes the remaining 386 ms to WAN transit.

**Evidence:** Proxy ingress received the request at 03:00:00.100, but started upstream connect at 03:00:00.370 due to an admission queue. Backend received it afterward and processed quickly.

**Analysis:** 270 ms of queueing sat inside the proxy, not packet propagation. Inspect proxy request/queue metrics and connection pools/circuit breakers while preserving request IDs; do not disable security rate limits for testing.

## 43. Case Study E — SYN Retransmission Mistaken for OWD > 1 Second

**Data:** A's first SYN at `03:00:00.100` was dropped; A retransmitted SYN at `03:00:01.100`; B captured the retransmitted SYN at `03:00:01.103`. Operator subtracts B recv − A first send ≈ 1003 ms and calls it propagation.

**Analysis:** This interval includes ~1000 ms waiting for retransmission. If clocks are comparable and it is the same retransmitted packet, A retransmit→B RX ≈ 3 ms before capture biases. Match **packet occurrences** by seq/time/counters; never treat an ACK for a retransmission as responding to the original dropped packet.

## 44. Case Study F — TSO Makes Captures Show TCP Payloads Larger Than MTU

**Symptom:** Source `tcpdump` capture shows “TCP packet len=48000 bytes” on an interface with MTU 1500. Suspected network jumbo packet mismatch causing delays.

**Analysis:** TX captures can see super-segments before TSO/GSO splits them into wire frames. Before concluding an MTU mismatch, check `ethtool -k`, capture point, peer capture/GRO, and ICMP PTB/retransmission evidence.

**Safety:** Never disable production TSO/GRO/CPU offloads to “fix” captures; use an approved lab or off-host capture if exact wire frame sizes are required.

## 45. Case Study G — Misreading `curl time_appconnect` as TLS-Only

**Data:** curl prints `dns=0.015, connect=0.045, tls=0.100, ttfb=0.520, total=0.650` (seconds). Report states: “TLS handshake took 100 ms, DNS 15 ms, TCP 45 ms.”

**Analysis:** These are cumulative milestones. On a new connection without a proxy, incremental TLS is ~`0.100−0.045 = 0.055 s`, incremental TCP is 30 ms. With proxies or connection reuse, interpretation shifts per tool semantics. Never sum cumulative milestones as independent stage durations.

## 46. Case Study H — Slow HTTP/2 Request With No New SYN

**Symptom:** gRPC call starts at 03:00:00.100, span takes 800 ms, packet capture shows no SYN or TLS ClientHello nearby; TCP packets exist on a connection established 20 minutes earlier.

**Analysis:** HTTP/2 multiplexing/keepalive: the request traveled as a stream over an existing TCP/TLS socket. Inspect gRPC request/stream ID, client queue, flow control, upstream server handler, and TCP packet loss on that connection; do not conclude “app never sent” from missing SYNs.

## 47. Case Study I — HTTP/3 QUIC Runs on UDP, Leaving TCP Filter Empty

**Symptom:** Browser reports a 200 ms HTTP/3 request; operator runs `tcpdump 'tcp port 443'`, sees zero packets, and claims “packet capture is broken.”

**Analysis:** QUIC runs on UDP; the proper BPF observes UDP/443 and actual 5-tuple/ALPN, alongside QUIC endpoint telemetry for handshake/loss/streams. Encrypted UDP captures cannot directly map individual HTTP streams; record connection IDs if telemetry allows. Never force the whole system back to HTTP/2 just for easier captures.

## 48. Case Study J — NTP Step Makes Wall-Clock Duration Negative

**Data:** Java application logs wall start `03:00:00.500Z` and wall finish `03:00:00.420Z` across a backward 150 ms clock step. For the same request, `System.nanoTime()` measured 70 ms elapsed and response was HTTP 200.

**Analysis:** Subtracting wall finish − wall start = −80 ms is invalid for elapsed duration; code did not send a request “backward in time.” Record the NTP step event, monotonic duration, and clock source; avoid modifying the clock service to hide instrumentation bugs. Recommend the app owner use monotonic clocks for durations and wall UTC for correlation.

## 49. Case Study K — NTP Synchronized Yet Uncertainty Exceeds OWD

**Data:** `chronyc tracking` on A/B reports synchronized; cross-host A TX→B RX raw is 2 ms. Total runbook clock/capture uncertainty is ±8 ms.

**Analysis:** Cannot assert propagation is exactly 2 ms or verify against a 3 ms SLO. Limitations allow concluding only “one-way not measured with sufficient precision”; use approved synchronized hardware timestamps/PTP or same-host RTT with bounds. Green NTP status is not microsecond certification.

## 50. Case Study L — NAT Makes Two Captures Look Like Different Flows

**Context:** Client capture A sees `10.10.4.20:51872 → 10.40.8.15:443`; cloud gateway capture B sees `198.51.100.10:40123 → 10.40.8.15:443`. Team claims requests never reached B because the source differs.

**Analysis:** Firewall SNAT translated source IP and ephemeral port. Inspect NAT/session maps, exact times, TCP seq/ACK, and destination. If a middlebox terminates TCP, also correlate proxy request IDs across separate legs; never compare two TCP sequence spaces across termination.

## 51. Case Study M — Client p95 Minus Server p95 Called Network p95

**Data:** p95 client duration = 350 ms, p95 backend handler = 80 ms. Report concludes “p95 network = 270 ms.”

**Analysis:** Percentiles do not subtract linearly; the two p95s can come from **different requests**, and client spans include proxies/retries/DNS. Join matching request IDs within a cohort, compare component duration distributions or trace spans with known clock semantics. Call 270 ms only the **difference of two statistics**, not p95 network latency.

## 52. Case Study N — JVM GC Pause Coincides With HTTP Timeout

**Symptom:** Client span 480 ms; TCP handshake only 6 ms and server handler 25 ms. App GC log records a 320 ms stop-the-world pause between request start and client write.

**Analysis:** Runtime pause/queueing is a strong hypothesis for pre-wire delay. Need monotonic spans, GC event/clock correlation, and socket captures; do not assert all 320 ms added linearly to the request if events overlapped or involved different threads. Hand off to app/GC owner rather than guessing network route changes.

## 53. Case Study O — Fast Server Handler While Reverse Proxy Waits on Body

**Context:** Backend handler logs 20 ms. Client 16 MiB POST takes 18 s; reverse proxy has request-body buffering enabled and an internet uplink of 10 Mb/s.

**Analysis:** Client transfer/serialization and proxy buffering happen **before the handler starts**, so a 20 ms server time does not prove 18 s was link propagation. Collect body bytes/transfer rates, ingress timelines/queues, and backpressure; compare throughput lower bounds instead of extrapolating from ping RTT.

## 54. Case Study P — Flow Log ACCEPT in a 60-Second Window

**Data:** Cloud flow log `03:00:00–03:01:00, packets=120, ACCEPT`; a Java request times out at `03:00:22.100–03:00:23.100`. Team claims “the flow log proves the request was accepted at 22.1.”

**Analysis:** Aggregate records do not prove individual requests/packets, and ACCEPT at a hook does not prove server app receipt. Obtain finer-grained proxy/app logs or bounded captures with 5-tuple/attempt, noting sampling/granularity. Never turn flow-level windows into per-packet timestamps.

## 55. Case Study Q — Dual-Stack Leaves IPv4 Capture Empty

**Symptom:** Both A and AAAA exist; operator captures IPv4 `203.0.113.25:443` and sees zero SYNs. JVM log shows it connected to IPv6 `[2001:db8:abcd::25]:443` and timed out.

**Analysis:** The IPv4 capture is indeed empty, yet does not prove the client sent nothing. Inspect actual remote socket, `ip -6 route get`, IPv6 firewall/NetworkPolicy, and v6 capture on the right interface. Do not delete AAAA records zone-wide or force IPv4 in production JVMs without approval.

## 56. Case Study R — Asymmetric Bidirectional Routes Skew RTT/2 Estimates

**Data:** Same-host TCP RTT at A ~38 ms. Two captures with runbook-synchronized hardware timestamps show A→B ~7 ms, B→A ~29 ms, with ~2 ms processing/capture (error bounds accounted for).

**Analysis:** Using RTT/2 = 19 ms per direction fails when routing/queueing is asymmetric. Verify exact packet pairing, offsets, routes/NAT/ECMP, and capture uncertainty; for one-way SLOs, use calibrated two-point measurements instead of halving RTT. Never alter production routes from a single asymmetric sample.

## 57. Self-Practice Exercises With Answers

### Exercise 1 — Application Logs “Request Started”; Has a Packet Left the NIC Yet?

**Answer:** Uncertain. The log may be emitted before queues, DNS, connection pooling, TCP/TLS establishment, and socket writes. Cross-check request attempts, socket events, source captures, and NIC timestamp semantics.

### Exercise 2 — Why Does `write()` Returning Success Not Prove the Server Received Bytes?

**Answer:** Write may only place data into a kernel/socket buffer. TCP congestion/pacing/queues, offloads, retransmits, or proxies still sit downstream. Verify with matching TX/RX captures and ACK/peer app evidence rather than treating write return as wire TX.

### Exercise 3 — Should You Use `Instant.now()` or `System.nanoTime()` for Elapsed Time in Java?

**Answer:** Use monotonic `System.nanoTime()` for durations within the same JVM; use wall UTC `Instant.now()` for cross-host event correlation. Monotonic values from two machines cannot be subtracted directly.

### Exercise 4 — What Evidence Indicates Wall Time Had an NTP Step?

**Answer:** Abnormal/inverted event timestamps coinciding with clock sync/adjustment logs, while monotonic elapsed times remain sensible. Record NTP time sources/offsets and do not touch clock services before verifying.

### Exercise 5 — A TX at 03:00:00.100, B RX at 03:00:00.111; B Is 8 ms Ahead of A. What Is the Central OWD?

**Answer:** Raw = 11 ms; corrected = `11−8=3 ms` assuming known/simplified offsets and capture biases. Must report uncertainty. Never claim an exact 3.000 ms merely from formatted timestamps.

### Exercise 6 — A TX 03:00:00.100, B RX 03:00:00.098; Did the Network Travel Backward in Time?

**Answer:** No. Raw −2 ms indicates skew/clock offset, timezone errors, mismatched packets/capture points, or misinterpretation. Check time domains and sources before computing OWD.

### Exercise 7 — RTT=40 ms: Does That Prove 20 ms Each Way?

**Answer:** No. Halving RTT assumes symmetry and ignores queues/server processing/capture effects. One direction could be 5 ms, the return 33 ms, plus other delays.

### Exercise 8 — Does SYN-ACK Mean the Backend Handler Received the HTTP Request?

**Answer:** No. TCP SYN-ACK may come from kernel, LB, or SYN proxy. HTTP request data/parsing/handler happens after TCP (plus TLS for HTTPS). Need app/proxy logs/request IDs.

### Exercise 9 — Does TCP ACK for Data Mean a DB Transaction Committed?

**Answer:** No. ACK confirms transport reception semantics, not application-level success. Need HTTP responses and backend transaction/commit logs to verify.

### Exercise 10 — Server Sees a Retransmitted Segment 1 Second After Client's First Send; Is That 1 Second Propagation?

**Answer:** Not necessarily. The interval includes retransmission/RTO wait; match the corresponding client retransmission to server receipt and remove clock skew. Inspect seq/ACK, SACK, and loss evidence.

### Exercise 11 — No DNS Packet at Pod at Request Start: Is DNS Latency Zero?

**Answer:** Not certain. DNS cache/connection pool/service discovery/proxy-side DNS may have resolved earlier. Check app resolver, cache TTL, and actual destination socket.

### Exercise 12 — A Hostname Has Both A and AAAA; Which IP Should You Match in Captures?

**Answer:** The **actual remote IP** of the socket/request attempt. The app might pick IPv4/IPv6 contrary to DNS order, or connect to a proxy that resolves the origin. Record post-NAT 5-tuple/family.

### Exercise 13 — Why Do `curl time_connect=0.050, time_appconnect=0.120` Not Mean TCP=50ms and TLS=120ms?

**Answer:** These are cumulative milestones from transfer start per curl semantics. On a simple new connection, incremental TLS ≈ 70 ms; incremental TCP requires subtracting the DNS milestone. Proxies/reuse alter the breakdown.

### Exercise 14 — HTTP/2 Request Is Slow With No SYN in the Time Window: Is the Capture Broken?

**Answer:** Not by default. Multiple HTTP/2 streams reuse previously established TCP/TLS connections; check stream/request IDs, pool metrics, app spans, and TCP data on the existing connection.

### Exercise 15 — For HTTP/3, Why Is Capturing Only TCP/443 Wrong?

**Answer:** QUIC typically runs over UDP/443 with no TCP handshake. Identify the real protocol, capture UDP on the right 5-tuple, and use QUIC endpoint telemetry to correlate encrypted streams.

### Exercise 16 — Proxy P Receives Request at 10:00:00.100 and Sends Upstream at 10:00:00.370; Where Does That Gap Belong?

**Answer:** A ~270 ms **proxy-side pre-upstream** gap using two timestamps on P's same clock, potentially from queues, auth, connection pools, routing, or processing. It is not network propagation to the backend.

### Exercise 17 — Client Duration 300 ms, Backend Handler 40 ms: Can We Say Network Was 260 ms?

**Answer:** No. 260 ms is merely unallocated time that may include DNS, proxy queues, retries, TCP/TLS, and response delivery; cross-host spans also carry skew. Measure intermediate boundaries.

### Exercise 18 — NIC TX Capture Shows 48 KiB TCP Payload on MTU 1500: What Can You Conclude?

**Answer:** Likely TSO/GSO prior to segmentation; cannot claim jumbo packets actually traversed the link. Check offload settings, RX captures/hardware taps, and PMTU evidence. Never disable production TSO blindly.

### Exercise 19 — Does a 1-Minute Flow Log ACCEPT Prove a Specific Request Succeeded?

**Answer:** No. An aggregate verdict at a logging hook is not per-request/per-packet app delivery. Need 5-tuple/time captures or proxy/app responses, plus sampling/aggregation semantics.

### Exercise 20 — A Log Appears 40 Seconds Later in the Dashboard: Did the Network Take 40 Seconds to Send HTTP Data?

**Answer:** Unlikely. Separate `event_time` from `ingestion_time` and log agent/collector batching/retries. Use application monotonic duration and packet evidence to measure the data path.

### Exercise 21 — Can You Calculate `p95(client)-p95(server)` to Get `p95(network)`?

**Answer:** No. Percentiles of two populations do not subtract linearly and may reflect different requests; instrumentation ranges also overlap. Use paired request traces/component durations and distributions over the exact cohort.

### Exercise 22 — Do TSO/GRO or Kernel Captures Affect On-Wire Timestamp Accuracy?

**Answer:** Yes. TX/RX software timestamps, segmentation/aggregation, NIC queues, and interrupt coalescing differ from frame wire times. Calibrated hardware timestamps help, though are not present by default.

### Exercise 23 — If a Packet Capture Is Empty, Can You Conclude the App Never Sent?

**Answer:** Not yet. Check netns/interface, BPF filter, IPv4/IPv6, TCP/UDP, NAT/proxy, capture window/drops/offloads, and app socket state. Conclude only after vantage point and coverage are verified.

### Exercise 24 — Before Comparing Two Timestamps at A and B, What Must Be Recorded?

**Answer:** Source clock/timezone, NTP/PTP sync state, offset/drift and uncertainty, capture timestamp type/hook, resolution, 5-tuple/packet occurrence, and event semantics. If missing, report “same window” instead of absolute OWD.

### Exercise 25 — When Is There Sufficient Basis to Conclude the Bottleneck Is on the Network Path?

**Answer:** When app/client request identity and attempt are mapped to socket/proxy/NAT/TCP flow, the timeline is calibrated, client pre-wire queues and server handlers are reasonably ruled out, evidence of queues/drops/retransmits/latency exists at a network hop in the right flow direction, and DNS/TLS/HTTP/ingestion hypotheses are falsified. State scope/error bounds; never declare root cause if critical vantage points are missing.

## 58. Investigation Report Template and Incident Closure Checklist

### 58.1. Standard Correlation Record

```text
Incident:
  Checkout -> partner API intermittently slow, staging example only
Observed window:
  2026-12-08T03:00:00.000Z to 03:10:00.000Z
User-visible symptom:
  P95 client request duration 400 ms; selected attempt timeout
Scope/cohort:
  Cluster/namespace/Pod UID, service/version, source AZ/region
  Destination hostname/IP, DNS view, protocol and TCP/UDP family
Request identity:
  trace_id=redacted, span_id=redacted, request_id=example-001
  logical request vs attempt/retry identifiers differentiated
App client instrumentation:
  event_time_utc=03:00:00.080Z
  monotonic elapsed_ms=110
  queue/DNS/connect/TLS/TTFB/body stages where measured
  actual remote socket=10.10.4.20:51872 -> 10.40.8.15:443/TCP
Network path:
  Client -> proxy/NAT/mesh/LB -> backend, each leg named
  NAT translation map and source after NAT, if present
  IP family, route/overlay/tunnel and return path identified
Clock sources:
  Client A wall UTC/NTP offset +0 ms (illustrative)
  Server B wall UTC/NTP offset +5 ms (illustrative)
  Offset measurement time, uncertainty and drift recorded
  Capture timestamps: software/kernel, not verified NIC wire stamp
App/client:
  03:00:00.080Z app request start (client wall clock)
A:
  03:00:00.100Z TX candidate seq/ack/len recorded
B:
  03:00:00.108Z RX matching segment (server wall clock)
  03:00:00.118Z server handler start
  03:00:00.158Z handler end; monotonic 40 ms
  03:00:00.162Z TX response candidate
A:
  03:00:00.173Z RX response candidate
  03:00:00.190Z app request complete (monotonic 110 ms)
Calculations:
  A TX -> B RX raw 8 ms; corrected estimate 8-5=3 ms
  Estimated combined uncertainty +/-4 ms (illustrative)
  B TX -> A RX raw 11 ms; corrected estimate 11+5=16 ms
  App start -> A TX =20 ms; A RX -> app complete =17 ms
  All values bounded by capture/clock assumptions
Data quality:
  Captures both sides, loss counters, sampling, offloads, resolution
  Confirm same packet occurrence, no unmatched retransmission
  Cloud flow logs may be aggregated and arrive later
Alternative causes:
  App pool, server queue, asymmetric routing, proxy, retransmission
  DNS, TLS, HTTP/backend and log ingestion checked separately
Assessment:
  Observed vs inferred facts explicitly labeled
  OWD estimate subject to clock/capture uncertainty
  No conclusively isolated physical hop from these data alone
Owner:
  Application/network/platform/on-call roles and review authority
Action:
  Read-only evidence, follow-up tests, approved change/rollback
Post-change:
  Verify same client/flow/packet paths; app monotonic duration
  Check DNS/TCP/TLS/HTTP, retries and error rates, not just packet RTT
```

**Record limitations:** This is **illustrative data** for practicing multi-source correlation; application timestamps and captures were chosen so the breakdown works cleanly in the exercise. Never copy lines like “offset +5 ms” or “packet matching confirmed” into a real report without measuring them. If you lack access at peer B, write **B side not observed** rather than fabricating B RX from server HTTP status.

### 58.2. Example Evidence-Backed Conclusion With Confidence Levels

> “Checkout request attempt 1 had a duration of 110 ms measured by the client's monotonic clock. Source capture saw a TCP data candidate at 03:00:00.100Z, and peer capture saw the matching segment at 03:00:00.108Z. Clock B runs ~5 ms ahead of A, giving a central one-way capture delta of ~3 ms with ±4 ms uncertainty, not strictly representing wire transit time. Server handler elapsed time was ~40 ms, while pre-TX app/capture gaps and response-side intervals account for the rest. Insufficient data exists to isolate a single router or transit link as the delay source; check queues/offloads and repeat samples before concluding.”

This conclusion is **useful even before finding root cause**, because it separates measured facts from hypotheses. Saying “the network took 110 ms” is unsupported by the data above.

### 58.3. Checklist Before Attributing Latency to the Network

- [ ] Verified incident time window, cluster/context, host/Pod/network namespace, and service version.
- [ ] Locked actual source/destination IP:port, TCP/UDP, IPv4/IPv6, and route/return path.
- [ ] Did not substitute DNS hostname or application URL for **actual remote socket address**.
- [ ] Identified client/proxy/LB/service mesh/backend as separate network legs.
- [ ] Correlated logical requests with request attempts/retries, trace ID, span ID, and connection ID.
- [ ] Identified whether application timestamps mark **before/after** queue, DNS, TCP, TLS, write, read, or handler.
- [ ] Verified whether log timestamps are producer event time or collector ingestion time.
- [ ] Recorded exact timezones and converted to UTC when comparing hosts.
- [ ] Collected NTP/PTP clock sync state and measured/estimated offset, drift, measurement time, and precision.
- [ ] Did not treat two hosts sharing a timezone or NTP “synchronized” as zero-error.
- [ ] Used monotonic clocks for per-process durations, avoiding wall-clock subtraction across steps.
- [ ] Did not subtract two monotonic timestamps from different hosts.
- [ ] For one-way measurements, applied offset calibration and reported **uncertainty/capture bias**.
- [ ] Did not report negative OWD as backward time travel; checked skew and packet matching.
- [ ] Did not treat RTT/2 as true OWD without stated symmetry assumptions.
- [ ] Identified whether capture timestamps are software/kernel or hardware/NIC and their conversion path.
- [ ] Checked TSO/GSO/GRO/LRO/checksum/tunnel offloads before inferring wire-frame sizes.
- [ ] Recorded capture interface, BPF filter, snaplen, packet cap, drop statistics, and permissions.
- [ ] Did not enable full-payload captures or disable production NIC offloads without approval.
- [ ] Matched packets by 5-tuple, seq/ack/flags/len, and NAT mappings, not merely nearby timestamps.
- [ ] Separated original TCP segments from retransmissions or noted mismatch/candidate ambiguity.
- [ ] Did not treat TCP ACK as proof the application processed/committed a request.
- [ ] Accounted for DNS cache, connection pools, and absence of new SYNs/TLS on reused HTTP connections.
- [ ] For HTTP/2/gRPC, obtained stream/request identifiers and avoided blaming one RPC for a shared TCP packet without proof.
- [ ] For HTTP/3/QUIC, measured the UDP/QUIC path and used endpoint telemetry instead of hunting TCP SYNs.
- [ ] For proxies/LBs, verified CONNECT/upstream/downstream timestamp semantics and multiple legs.
- [ ] Separated connect, TLS, TTFB, server handler, body transfer, and client callback durations.
- [ ] Did not sum cumulative curl milestones as independent durations.
- [ ] Checked app scheduler, GC, thread/connection pools, socket buffers, qdisc, and NIC queues.
- [ ] Considered payload size/bandwidth/serialization for large transfers rather than calling it all propagation.
- [ ] Read flow logs as sampled/windowed aggregates, not packet-specific ACKs.
- [ ] Did not subtract server p95 from client p95 and call it network p95 latency.
- [ ] Documented trace sampling/collector backpressure and missing spans.
- [ ] Did not treat “no logs/packets” as “no traffic” without verifying coverage.
- [ ] Produced an **observation → hypothesis → falsifying evidence → unverified gaps** table.
- [ ] Did not alter clocks, routes, firewalls, proxies, sampling, GC policies, or NIC offloads during evidence collection without approval.
- [ ] Defined owners, change control, rollback, and end-to-end verification from TCP/TLS/HTTP to app latency/SLO.
- [ ] Final report distinguishes per-request measurements, cohort metrics, and bottleneck hypotheses.

### 58.4. Lesson Completion Criteria

An analysis meets the standard when the learner can explain:
1. **What the application did** during pre-send/post-receive gaps, including unmeasured intervals.
2. **Which actual packets were observed**, on which clock, at which capture hook, and with what uncertainty.
3. **Why timestamps from two hosts cannot be subtracted naively**, and how to state bounds when calibrating offsets.
4. **How to falsify hypotheses** across DNS, connection pools, TCP, TLS, proxies, and backend handlers without guessing production config changes.
