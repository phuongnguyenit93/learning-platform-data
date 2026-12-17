# Combining Logs, Metrics, Traces, and Packets on a Single Timeline

## 1. Why Do We Need Four Observability Sources on the Same Time Axis?

### 1.1. A Typical Incident

At 10:00, users report that the API intermittently returns HTTP 504. The dashboard shows p95 latency spiking, reverse proxy logs record `upstream timed out`, an application trace has a span waiting on the database, while a packet capture from the client machine shows many TCP retransmissions. Four pieces of evidence do **not automatically** prove “the network made the database slow”: each piece has a different scope, clock, observation point, and measurement method.

If we align them onto a time-calibrated timeline, correlate them by request/connection, and explicitly state the limitations of each source, we can distinguish:

- The request never left the client because it was waiting on a connection pool.
- Slow DNS, unanswered TCP SYN, TLS failure, or proxy/LB unable to reach upstream.
- The request reached the server but was queued or delayed by a slow backend dependency.
- TCP retransmission is the actual root cause, a consequence of the peer stopping reads, or just a local phenomenon on an unrelated flow.
- Metrics rising at the same time but not belonging to the same user, endpoint, instance, or network path.

**Lesson topic:** in the **Observability Correlation** chapter of the **NETWORK_TROUBLESHOOTING** module, learn how to combine **logs, metrics, distributed traces, and packet captures (PCAP)** on a unified timeline, from symptoms down to DNS/IP/routing/TCP/TLS/HTTP/gRPC. The focus is on an evidence-based measurement and root-cause isolation workflow, **not** guessing configuration changes.

### 1.2. Learning Outcomes

After this lesson, learners can:

1. Explain what questions each type of observability data answers, and what it cannot answer.
2. Normalize timestamps to UTC, estimate clock offset/uncertainty; distinguish wall-clock time from monotonic elapsed time.
3. Understand the difference between **event time**, log ingestion time, metrics scrape time, span start/end, and packet timestamps.
4. Correlate `trace_id`/`span_id`, request IDs, and sockets/5-tuples across proxies, NAT, load balancers, and service meshes.
5. Design structured logs, trace propagation, metric labels, and exemplars for network troubleshooting without leaking secrets.
6. Use examples of `journalctl`, `kubectl logs`, PromQL, OpenTelemetry, `tcpdump`, and Wireshark/TShark to cross-reference data.
7. Build a timeline with **confidence levels**, handling clock skew, missing spans, sampling, and capture loss.
8. Produce an evidence-backed report with competing hypotheses, measurement limitations, and safe follow-up experiments.

> **Core principle:** **concurrent in time does not mean same root cause**, and **same trace/request ID does not mean same TCP connection**. Every conclusion must state the observation point, clock offset, scope of applicability, and proven correlation.

Examples use the domain `api.example.com` and documentation IP ranges `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`. Service names, request IDs, and log data in this lesson are illustrative. Only collect captures/logs on authorized systems, limit payloads, and manage retention because artifacts may contain sensitive data.

## 2. The Four Observability Pillars: Value and Limitations

| Type | Typical Unit | Answers Best | Does Not Prove by Itself |
| --- | --- | --- | --- |
| **Log** | An event with timestamp, severity, message, attributes | **What** the application/proxy/kernel reported happened, error codes, request ID | Exact absolute time, cross-host ordering, every packet |
| **Metrics** | Measurements at a point or interval, time series with labels | How many requests failed, retransmit rate, latency distribution, trends/correlation with load | Individual requests/packets, causality from two graphs rising together |
| **Distributed trace** | Trace, span, parent/child, duration, attributes/events | Which services the request traversed, time per stage, critical path/queues | Every TCP/TLS packet, every request when sampled, root cause outside instrumented code |
| **Packet capture** | Frame/packet timestamp at interface/hook | SYN/SYN-ACK/RST, retransmissions, TCP window, DNS/ICMP, and observable on-wire behavior | HTTPS content when encrypted, request ID if not exposed in packets, what happens outside the capture point |

### 2.1. The “Observation Point” Problem

~~~text
Browser / mobile
       |
       |  capture A: client NIC
       v
Edge / WAF / CDN
       |
       |  log L1: edge response / request ID
       v
Load balancer / reverse proxy
       |
       |  capture B: LB egress; log L2: upstream timing
       v
Kubernetes ingress / sidecar
       |
       |  spans S1/S2, metrics M1, proxy log L3
       v
Java/Go application
       |
       |  app spans S3; application log L4
       v
Database / cache / external API
       |
       |  dependency metrics M2; packet capture C
       v
Response returns through another series of hops
~~~

A capture at the client sees data **before or after** proxies differently than a capture at the backend. HTTP/TLS may terminate and re-originate at the LB, creating **two distinct TCP/TLS connections** for the same HTTP request. One request can trigger multiple RPCs, and multiple HTTP/2 streams can share the same TCP connection.

### 2.2. Question → Priority Source

| Diagnostic Question | Priority Source | Recommended Cross-Check |
| --- | --- | --- |
| What % of requests were 5xx in 10 minutes? | Counters/histograms + HTTP logs | Sampled traces per endpoint |
| What did DNS resolve to and how long did it take? | Resolver/app logs, DNS metrics/traces | DNS packets captured in the right namespace |
| Did SYN reach the backend? | Captures at both endpoints; NIC counters | Route/firewall/LB logs |
| Why was the TCP connection reset? | RST sequence/source in capture, proxy/backend logs | Connection lifecycle, idle timeout |
| Did TLS fail due to cert or protocol? | JSSE/OpenSSL/Schannel/server TLS logs | ClientHello/ServerHello/alert capture if observable |
| Was 504 due to slow upstream or connect timeout? | Proxy upstream timings + spans | Packet trace and backend handler logs |
| Where did the request wait? | Distributed tracing + pool/queue metrics | App logs and server-side timestamps |
| Did packet retransmission cause the latency? | PCAP TCP sequence/ACK timeline | Request span timing and server receive |

Choose tools based on the question. A chart only shows counts; a trace only shows instrumentation; a pcap only shows traffic at the capture point. **Strong correlation emerges when independent sources point to the same failure boundary.**

## 3. Preparing the “Investigation Contract” Before Building the Timeline

A reliable timeline starts with **scope**. Without locking the scope, it is easy to mix logs from request A with the trace of request B and the TCP packets of request C.

### 3.1. Fields to Pin Down

| Group | Values to Record | Why |
| --- | --- | --- |
| Incident window | UTC start/end, original timezone, uncertainty | Prevents comparing data across shifted time windows |
| Symptom | HTTP status, error message, timeout/deadline, client location | Selects priority layer |
| Request identity | `trace_id`, `span_id`, request/correlation ID, retry attempt | Links app ↔ gateway ↔ trace |
| Endpoint | scheme/hostname/port/path template/method, resolved IP family | Avoids confusing origin, proxy, and route |
| Source/target | host, pod, container, node, network namespace, IP/interface | Picks the right capture/counter |
| Network topology | DNS, VIP, NAT, LB, ingress, sidecar, TLS termination points | Identifies where the 5-tuple changes |
| Clock source | NTP/PTP/OS sync, offset, measurement timestamp, jitter | Normalizes event time |
| Change events | deploy, scaling, failover, DNS/cert/rule change | Finds evidence-backed change axis |
| Data quality | sampling, retention, dropped log/capture packets, missing labels | Bounds permissible conclusions |

### 3.2. Sample Flow Description

~~~text
incident: NET-EXAMPLE-42
window_utc: 2026-12-08T03:00:00Z .. 2026-12-08T03:05:00Z
client: frontend-pod-a / 192.0.2.10 (example)
target: https://api.example.com/v1/items [GET]
dns_answer_seen: 198.51.100.20 (IPv4, example)
edge_vip: 198.51.100.20:443
backend: orders-pod-b / 203.0.113.30:8443 (example)
http2: possible
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736 (synthetic)
request_id: ex-req-0042
error: HTTP 504 from gateway
unknowns: actual proxy source port, TLS termination and clock offsets
~~~

Do not fill unknown fields with an address that “looks right.” When a proxy resolves DNS itself, the client may connect to the **proxy**, not the IP returned by `dig` for the origin. When NAT is present, the VIP and backend will have **different 5-tuples**.

### 3.3. Minimizing Intrusiveness

Prioritize existing sources (metrics, logs, traces), then short captures only if insufficient. Measure at authorized endpoints/IPs/ports; do not generate traffic floods, capture unnecessary sensitive payloads, or change firewall/DNS/MTU/timeouts just to “see if the error goes away.” Record the owner and approval process if additional logging or trace sampling must be enabled.

## 4. Time: Wall Clock, Monotonic Clock, and Offset

### 4.1. Which Timestamp Should Be Used for Cross-Host Comparison?

- **Wall clock:** calendar time with timezone (e.g., UTC ISO 8601). Suitable for correlating events across machines, but can be adjusted by NTP, clock steps, wrong timezones, or DST.
- **Monotonic clock:** monotonically increasing time based on system progression for measuring durations, immune to sudden wall-clock changes (specific suspend/boot semantics depend on OS). Suitable for measuring `elapsed_ms` within a process; do **not** directly compare monotonic timestamps between two hosts.
- **Event time:** the instant the source generated/observed the event (log occurrence, packet captured, span start).
- **Ingest/processing time:** the instant the collector/queue/backend received or indexed the data. Can lag by several seconds/minutes; do **not** substitute for event time when interpreting network errors.
- **Metrics sample/scrape time:** timestamp attached to a sample collection/write. A counter reflects cumulative state at the sample instant, not which exact second a packet was dropped.

### 4.2. Normalization Convention

Define `offset = clock_observed − clock_reference`; when a machine's clock **runs fast** by +120 ms, a real event at 10:00:00.000 is recorded as 10:00:00.120. To normalize back to reference:

\[
t_\mathrm{reference} = t_\mathrm{observed} - \mathrm{offset}
\]

Example:

| Source | Offset vs UTC reference | Observed at | Corrected UTC |
| --- | ---: | --- | --- |
| Client app | +120 ms | 10:00:00.300 | 10:00:00.180 |
| LB | +50 ms | 10:00:00.235 | 10:00:00.185 |
| Packet capture host | −20 ms | 10:00:00.160 | 10:00:00.180 |

Three rows close in time **do not prove** they belong to the same request without a request ID, tuple/sequence, or log context.

### 4.3. Offset Always Comes With Uncertainty

An offset value is never exact. We can express an interval:

\[
t_\mathrm{true} \in
[\,t_\mathrm{observed}-o-\varepsilon,\;
  t_\mathrm{observed}-o+\varepsilon\,]
\]

Where `o` is the estimated offset and `ε` is total uncertainty: jitter, precision, clock drift, time-query latency, sampling method, and timestamping location. If two intervals overlap, **do not claim** A definitely occurred before B merely because the printed millisecond digit is smaller.

For example, an app event corrected UTC of 00.180 ± 8 ms and an LB event of 00.185 ± 10 ms overlap; send/receive ordering cannot be asserted from those two timestamps alone. You can use trace parent/child relationships and TCP ordering as additional signals, provided you understand the accuracy of each source.

### 4.4. Measuring Clock Offset With OS Tools

On Linux, depending on the installed time service:

~~~bash
# Read-only; commands may not exist on a specific distro/image
date --iso-8601=ns
timedatectl show --property=NTPSynchronized --property=Timezone
chronyc tracking
chronyc sources -v
~~~

`chronyc tracking` provides `System time`, `Last offset`, root delay/dispersion, and sync status; fields must be interpreted according to the specific implementation rather than treating every number as an “exact absolute UTC offset.” NTP synchronized is only one signal: inspect the offset, its change over time, source/reachability, and clock stepping. Machines using `systemd-timesyncd`/NTPd/PTP have different corresponding tools.

Windows:

~~~powershell
Get-Date -Format o
w32tm /query /status
w32tm /query /peers
~~~

Do not run commands to change the time or force a resync on production merely for diagnosis; changing the wall clock can affect logs, TLS validation, scheduling, and ordering.

### 4.5. Clock Drift and Clock Steps

Suppose logs and PCAP are 30 minutes apart, and the offset was measured once after the incident. If a clock drifts at 20 ppm, 30 minutes can add roughly 36 ms of divergence (`1800 s × 20×10⁻⁶ = 0.036 s`). This is only an illustration; actual offset must be measured over time. NTP steps or reboots can also introduce larger time jumps. When microsecond-level comparison is required, appropriate timestamping/sync infrastructure (PTP/hardware timestamping if deployed) is required rather than relying on millisecond-precision text logs.

### 4.6. Do Not Infer One-Way Network Latency From Two Unsynchronized Host Timestamps

The client sends a packet according to clock A; the server receives it according to clock B. Subtracting `t_receive_B − t_send_A` includes clock offset/drift and timestamping delays. **RTT** estimated from two send/receive packets within the same capture and on the same clock is more reliable for transport questions (still subject to delayed ACK and protocol effects). One-way latency requires synchronized clocks and knowing exact timestamping points. Trace span duration measured inside a process is also not one-way packet delay.

## 5. “Same Timeline” Does Not Mean All Data Shares the Same Resolution

### 5.1. Commonly Confused Time Axes

~~~text
True event      log created      collector received      log indexed
   |                |                    |                    |
  10:00:00.100      .110                 10:00:02.000         10:00:04.000

TCP packet:     hardware/kernel/libpcap timestamp ~ 10:00:00.xxx
Trace span:     start/end timestamps ± instrumentation/clock uncertainty
Metrics:        scrape at 10:00:00 and 10:00:15 (counter delta across interval)
Dashboard:      step/bucket/rate window can span 1m, 5m, 15m
~~~

Log index time is when the backend received it, **not** when the error occurred. Trace export can lag after span end and arrive at the collector out of order; it usually retains original start/end if the SDK/exporter behaves properly. A 15-second metrics scrape cannot tell you exactly when within that interval a 200 ms burst occurred unless finer-grained data exists.

### 5.2. Parameters You Must Not Forget

| Source | Fields to Record Alongside Timestamp | Failure Mode |
| --- | --- | --- |
| App log | `timestamp`, `trace_id`, `request_id`, process/pod, timezone | Slow buffer flush, async logger, clock step |
| Kernel log | Boot/session, monotonic/real-time conversion, source | `dmesg` is monotonic since boot; calendar UTC conversion has error |
| Metrics | Scrape interval, evaluation step, range window, label scope | Rate window smooths bursts, missing targets, resets |
| Trace | Span start/end, sampling decision, cross-host clock skew, instrumentation | Missing spans, SDK/export delay, parent gaps |
| PCAP | Interface/namespace, timestamp source/precision, dropped-by-capture count | Offload, buffer loss, wrong hook, different clock |
| Load balancer | Client-side/upstream request IDs, timezone, queue/connect/response timings | TLS termination, retries, NAT, and log aggregation |

### 5.3. Do Not Force False Precision

If `rate(...[5m])` rises at the 10:05 mark, the calculation window usually looks back over the preceding 5 minutes, **not** “the incident started at exactly 10:05:00.” If logs have second precision while PCAP has microsecond precision, sorting by microseconds does not make the logs more accurate. Record each source's resolution and bracket appropriate intervals.

### 5.4. A Timeline Contains Both Events and Intervals

A proper representation:

~~~text
10:00:00.000 ± 5ms        [client request start]              point
10:00:00.040 .. .090      [TCP SYN -> SYN-ACK]                 interval
10:00:00.180 ± 8ms        [encrypted request leaves client]  point
10:00:00.210 .. .875      [LB waits for upstream response]   interval
10:00:00 .. 10:00:15      [metrics scrape counter delta]     aggregate window
10:00:00.900 ± 8ms        [client receives 504]              point
~~~

Do not place everything into a single “exact time” column when sources have different uncertainties and interval semantics.

## 6. Identity Correlation: Trace ID, Request ID, 5-Tuple, and Connection ID

### 6.1. Four Distinct Identity Types

| Identity | Scope | Caveats |
| --- | --- | --- |
| `trace_id` | A logical trace spanning multiple spans/services if propagation works | One trace can contain multiple HTTP/gRPC requests, retries, and TCP connections |
| `span_id` | A single span; `parent_span_id` defines relationships inside a trace | Not a TCP sequence or an LB request ID |
| Request/correlation ID | A request or request chain defined by app/gateway | Header/ID may be regenerated at a proxy or reused across retries |
| Network 5-tuple | Source IP:port, destination IP:port, transport protocol | Changes across NAT/LB/proxy; ephemeral ports can be reused |
| Connection/stream identity | TCP connection 5-tuple at one hop, HTTP/2 stream ID, QUIC CID/stream | One connection multiplexes many requests; changes at each proxy hop |

Saying “trace X had a retransmission” requires caution: a pcap only has 5-tuples and cannot know for certain which span a packet belongs to when HTTP/2 multiplexing or TLS encryption is used or mapping is missing. You can say “the TCP connection used by trace X **during that window** had retransmissions” if telemetry/client-to-socket mapping exists, but do not attribute all retransmissions solely to request X.

### 6.2. W3C Trace Context

A common header for propagating trace context:

~~~text
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Components: version, 16-byte trace ID (32 hex), 8-byte parent-id (16 hex), flags (2 hex). The sampled flag is a **sampling intent/hint**, not a guarantee that the backend has all spans. `tracestate` can carry vendor-specific tracing system info per spec; `baggage` carries cross-service data and must be strictly controlled because it can propagate PII or sensitive information.

When instrumenting HTTP/gRPC, verify whether ingress and applications properly accept/propagate `traceparent`. Headers sent by external clients must be handled according to trust boundaries and observability policy; do not treat an arbitrary trace ID from the Internet as proof of user identity. Across queues, scheduled jobs, or async boundaries, instrumentation may create links or new traces instead of direct parent-child relationships.

### 6.3. NAT, Proxies, and TLS Termination Break 5-Tuple Mapping

~~~text
Client socket:
  192.0.2.10:53500 -> 198.51.100.20:443/TCP  (edge VIP)

LB client-side:
  192.0.2.10:53500 -> 198.51.100.20:443/TCP

LB upstream:
  203.0.113.10:42000 -> 203.0.113.30:8443/TCP

Backend:
  203.0.113.10:42000 -> 203.0.113.30:8443/TCP
~~~

The same logical request can traverse **two different connections** with different addresses and ports. Correlating captures on both sides of an LB requires **mapping** from LB connection/request logs, NAT state/conntrack, or trace propagation. Matching IP/port across two capture files is not a prerequisite. When a device only performs DNAT while preserving the TCP connection (no termination), sequence/window numbers usually remain related even though the tuple changes; when a full proxy terminates TCP, the two connections have independent sequence numbers.

### 6.4. TLS Encryption Hides Payloads

With HTTPS/TLS, `traceparent`/request IDs inside HTTP headers within TLS **do not appear** as plaintext in a pcap. You can correlate using:

- Logs at the TLS termination point (edge/LB/proxy) containing request ID and downstream/upstream connection info.
- Application/client instrumentation logging remote IP:port, local ephemeral port, and connection ID (where permitted).
- TCP handshake/timing/sequence correlation with a peer capture when connection identity is sufficiently distinct.
- Traffic metadata (packet size/timing) is only **secondary evidence**, insufficient to assert a single request among many streams.

In TLS 1.3, many handshake messages are encrypted; do not assume a packet capture always reveals the certificate chain. Do not request decrypting private traffic or recording TLS secrets in production without separate approval and a security plan.

### 6.5. HTTP/2, gRPC, and QUIC

- HTTP/2 multiplexes multiple streams over one TCP connection; `http2.streamid` in Wireshark is only available if the dissector has sufficient info/decryption. Streams do not map 1:1 to TCP connections.
- gRPC carries method/authority/deadline/status/trailers at the HTTP/2 layer; looking at TCP packets alone cannot tell whether `DEADLINE_EXCEEDED` was caused by the network or the server.
- HTTP/3/QUIC runs over UDP and has connection IDs/streams, migration, and connection coalescing; do not apply TCP sequence analysis to QUIC. QUIC encrypted payloads and protocol versions can limit dissectors.
- A retry may use a different connection within the same trace, or a new stream on the same connection; record the attempt number rather than merging all traffic into one event.

### 6.6. Identity Correlation Rules by Certainty Level

| Level | Linkage | Strength |
| --- | --- | --- |
| A | Same `trace_id` + span/request ID propagated across services; proxy logs have upstream mapping | Strong for logical request |
| B | Exact 5-tuple + TCP stream/connection metadata at the same capture point | Strong for connection at that point |
| C | LB/NAT mapping with timestamps and source/dest tuples on both sides | Strong for network hop if state has not expired |
| D | Same hostname and second-level window, no clear ID/tuple | Weak; temporal correlation only |
| E | Dashboards rise together but labels do not share scope | Very weak for causality |

Record the linkage level in the report: `confirmed via request ID`, `matched by NAT mapping`, `likely by temporal proximity`, or `unmatched`. Never promote level D to A just because the dashboard looks convincing.

## 7. Designing Logs for Timeline Correlation

### 7.1. Minimal Structured Log

~~~json
{
  "timestamp": "2026-12-08T03:00:00.180Z",
  "severity": "ERROR",
  "service": "orders-api",
  "deployment_environment": "staging",
  "instance_id": "orders-pod-b",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "ex-req-0042",
  "route": "GET /v1/items",
  "upstream": "inventory-api",
  "phase": "upstream_connect",
  "elapsed_ms": 250,
  "error_type": "connect_timeout",
  "attempt": 1
}
~~~

This is an illustrative log demonstrating format, **not output from a specific product**. UTC ISO 8601 dates use `Z`; an `elapsed_ms` field should be measured with a clock suitable for durations, not arbitrarily computed from two wall-clock timestamps across different hosts.

### 7.2. Fields That Truly Help Correlate Across Layers

**Request:** `trace_id`, `span_id`, `request_id`, route template (not full URL/query), method, status, attempt. **Runtime:** service, instance/pod/node, version, process uptime. **Network:** source/remote IP:port at the right hop, target hostname, IP family, proxy route, TLS termination location. **Time:** event UTC timestamp, duration_ms, request deadline, clock offset if available. **Error:** type, phase, sanitized message/code, upstream status.

Not every event needs all fields; prioritize by purpose, privacy, indexing cost, and cardinality. Do not log Authorization, Cookie, bearer tokens, passwords, private keys, full user payloads, client PII, or raw request bodies. Full URLs can contain tokens in query strings; use route templates or redact queries.

### 7.3. Event Time and Ingestion Time

If a log collector receives logs late due to queueing/backpressure, the backend may sort logs by ingest time and make an event at 10:00:00 appear after an event at 10:00:03. When querying, select the canonical event timestamp field and display ingestion lag separately. If only ingestion time is available, document the limitation and do not infer sub-several-second correlations.

### 7.4. Read-Only Log Extraction on Linux and Kubernetes

~~~bash
# Time window must be converted accurately to UTC.
journalctl --since '2026-12-08 03:00:00 UTC' \
  --until '2026-12-08 03:05:00 UTC' -o short-iso-precise

# When machine-readable metadata is needed; limit lines and permissions.
journalctl --since '2026-12-08 03:00:00 UTC' \
  --until '2026-12-08 03:05:00 UTC' -o json -n 200

# Kubernetes: only read logs of the specific pod/container.
kubectl logs -n demo orders-pod-b -c app \
  --timestamps \
  --since-time='2026-12-08T03:00:00Z' \
  --tail=200
~~~

Namespace/pod names are examples and must be replaced with actual values. `kubectl logs --since-time` fetches logs from the specified time and `--tail` limits the end of output; with high log volume, 200 lines is **not guaranteed** to cover the entire incident window. If log rotation or pod restarts occurred, check authorized historical sources; `--previous` is only useful when a previous terminated container instance exists. Kubernetes log timestamps are container/log-record timestamps, not automatically the event time inside the application's JSON payload.

### 7.5. Windows Event Log and Time Fields

~~~powershell
$start = [datetimeoffset]::Parse("2026-12-08T03:00:00Z")
$end = [datetimeoffset]::Parse("2026-12-08T03:05:00Z")

Get-WinEvent -FilterHashtable @{
    LogName = "System"
    StartTime = $start.LocalDateTime
    EndTime = $end.LocalDateTime
} |
Select-Object TimeCreated, ProviderName, Id, LevelDisplayName, Message
~~~

This is a time-window filter pattern; Windows event `TimeCreated` and API timezone conversion must be verified on the exact machine. Select only relevant providers (network driver, TCPIP, Schannel, DNS Client) when actual provider names are known; do not assume an Event ID has the exact same meaning across all Windows builds.

### 7.6. Proxy and LB Logs

At a reverse proxy, prioritize pre-recorded fields: request ID, client IP (per trust boundary), upstream address, upstream connect/header/response times, HTTP status, backend status, and TLS protocol/ALPN. For a full-terminating proxy, request ID helps link the **client-side connection** and **server-side connection**. If the proxy retries upstream, logs may contain multiple upstream attempts under one client request; separate the attempts instead of treating it as a single backend call.

## 8. Metrics: Reading Counters, Rates, Intervals, and Cardinality Correctly

### 8.1. Metrics Are Not Event Logs

Monotonic counters record cumulative event totals increasing over time until reset (restart). Gauges record point-in-time values (open connections, queue depth); histograms measure duration/size distributions across buckets or native histograms if supported. Prometheus scrapes periodically; dashboards plot points computed over sample windows. You cannot reconstruct individual packets from counter deltas alone.

### 8.2. Illustrative PromQL

Metric names and labels below are **examples**; verify against actual exporter schemas rather than assuming every system has matching metrics.

~~~promql
# HTTP 5xx requests per second on the specific service/route
sum by (service, route) (
  rate(http_server_requests_total{
    service="orders-api",status=~"5.."
  }[5m])
)
~~~

~~~promql
# 5xx ratio over 5 minutes; denominator must share the same label scope.
sum(rate(http_server_requests_total{
  service="orders-api",status=~"5.."
}[5m]))
/
sum(rate(http_server_requests_total{
  service="orders-api"
}[5m]))
~~~

If the denominator is 0, division yields unhelpful results; handle no-traffic/no-data explicitly. `rate` evaluates counter changes and handles resets, but results are estimates over a window subject to sampling/scrape effects; do not use it in place of a single-request log. Do not mix a global 5xx numerator with a single-route/zone denominator.

~~~promql
# NIC packet drop rates according to a common exporter
sum by (instance, device) (
  rate(node_network_receive_drop_total{device="eth0"}[5m])
)

# TCP retransmitted segments per second if the exporter exposes this counter
rate(node_netstat_Tcp_RetransSegs[5m])
~~~

NIC/TCP counters are scoped to adapter/host, not per request/connection. NIC drops can stem from resources/driver/queues or other discard types, without knowing which TCP flow was affected. Aggregate TCP retransmissions can rise due to unrelated connections. Do not subtract counters across hosts/namespaces to infer packets lost at a boundary when semantics differ.

### 8.3. Latency Histograms and Percentiles

For a **classic Prometheus histogram** instrumented with `http_server_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_server_request_duration_seconds_bucket{
      service="orders-api"
    }[5m])
  )
)
~~~

Metric names, labels, and histogram types vary by OTel semantic-convention version, SDK/exporter, or **native histogram**; native histograms use different syntax and aggregation. This is only a template for classic buckets. Service-wide `p95` can mask tail latency for a specific route or AZ. Histogram percentiles are **statistical estimates**, not the latency of a specific trace, and you must never average per-instance p95 values and call it the system-wide p95.

### 8.4. `rate`, `increase`, `irate`, and Missing Samples

- `rate(counter[5m])`: average per-second rate of increase over the window, better suited for trends than instantaneous fluctuations.
- `increase(counter[5m])`: estimated increase over the window, which can be fractional due to extrapolation; do not assume it is always an integer event count.
- `irate(counter[5m])`: computed from the last two samples, sensitive to bursts/noise; do not replace long-window rates for stable alerting.
- Counter resets, missing scrapes, stale series, label churn, or restarts can cause gaps or misinterpretation.

For example, counter `http_server_requests_total` rising from 10,000 to 10,080 across a 15-second scrape interval suggests ~80 requests during that interval (assuming no reset and unchanged scope), but cannot tell whether those 80 requests happened in the first second or the last second. When scraping only every 15 seconds, a 100 ms burst can be completely smoothed over.

### 8.5. Cardinality: Do Not Put Trace IDs in Every Metric Label

Good metric labels: `service`, `environment`, `route` (template), `status_class`, `region`, `instance` depending on scale. Dangerous labels for time-series cardinality: `trace_id`, `request_id`, full URL, user ID, session ID, ephemeral port, or raw per-client IP. Every new value creates a new time series, increasing costs and risking data exposure.

To link metrics to traces, use **exemplars** (when backend/SDK supports them) or trace IDs in logs—**not** trace IDs as labels across all metrics.

### 8.6. Exemplars: The Bridge From Metrics → Traces

An exemplar on a latency bucket can point to a recorded trace. When clicking from a histogram/latency spike to a trace, understand it is **one related example**, not necessarily representative of every request in that bucket. Traces may have been sampled/dropped, have different retention, or lack complete spans; absence of an exemplar does not prove absence of errors.

## 9. Distributed Tracing: Observing Causal Paths While Understanding Sampling

### 9.1. What Are Traces and Spans?

~~~text
Trace ID = T
|
+-- span A: edge handler           [0 ms ............... 900 ms]
    |
    +-- span B: auth              [20 .... 60]
    |
    +-- span C: backend RPC       [180 ........ 870]
        |
        +-- span D: DB query      [220 ......... 840]
~~~

Illustrative diagram. Span start/end are the instants instrumentation recorded the operation, **not** a guarantee that packets were sent at exact span start or bytes hit the NIC at span end. An “HTTP client” span may include connection acquisition, DNS, proxy, TLS, retries, and response reading depending on the library.

### 9.2. Separating the Waterfall From “Root Cause”

A trace with a 620 ms DB span shows the request spent substantial time in that operation, but you must check DB metrics/locks/queues/network before concluding the DB compute was slow. The span may measure **client wait** for the DB rather than server compute; if the DB-side connection pool is busy, the server query might execute quickly once dispatched. Parent duration can include queuing, CPU, and child operations; **do not sum durations of overlapping spans** to get end-to-end latency.

### 9.3. Sampling and Missing Spans

Head-based sampling decides early; tail-based sampling decides after observing the trace per collector capacity. Traces/spans can be missing due to uninstrumented SDKs, collector drops, buffer pressure, network failures, sampling policies, broken propagation, or retention. When fewer spans exist than requests, do not infer that “untraced requests succeeded” or use sampled traces directly as an error rate when sampling is biased.

### 9.4. Cross-Host Span Timing and Clock Skew

Span duration within a single process typically uses appropriate elapsed timing; **comparing start/end across hosts** is subject to wall-clock skew. A child span appearing to start before its parent on a dashboard can be caused by skew, buffering, propagation, or instrumentation bugs. Cross-check dependency edges, request IDs, and offsets. Do not visually shift timestamps to make a waterfall “look neat”; document the calibration method and uncertainty.

### 9.5. Trace-Level Correlation With the Network

In client spans, if supported by the library, record `server.address`/`server.port`, network protocol, retry count, connection reuse, connect/TLS duration, and error type per the semantic conventions of the version in use. In server spans, record route template, method, response status, and controlled request IDs. OTel attribute names can change across semantic-convention versions; do **not** hardcode label names from a single example when your actual exporter differs.

If using baggage to carry context across services, apply an allowlist and size limits; never put user PII, credentials, or raw business data into trace context.

### 9.6. Traces Across Queues / Async Boundaries

Kafka/queue consumers may process requests seconds after the producer sent them, or even retry/redeliver. Distinguish **enqueue time**, **dequeue/start processing time**, consumer spans, and trace links; network packets to the broker may not align with when the business operation starts. Do not assume all spans in a trace form a non-overlapping sequential chain.

## 10. Packet Capture: Right Vantage Point, Timestamps, and Evidence Limits

### 10.1. Before Starting a Capture

Record hostname, network namespace, interface, IP family, source/dest tuple, presence of proxy/NAT/sidecar, whether capture point is before/after TLS termination, target UTC window, owner, and retention limit. Choose the **minimal capture point sufficient to distinguish two hypotheses**:

| Question | Appropriate Capture Point | Interpretation Pitfall |
| --- | --- | --- |
| Was SYN emitted by the client? | Client network namespace/egress NIC | NIC offload and packet hooks are not necessarily the wire |
| Did SYN reach the backend? | Client and backend (or LB ingress/egress) | NAT/proxy changes tuple and sequence numbers |
| Where did TCP RST originate? | Both sides of host/LB and proxy logs | NAT/middleboxes can generate RSTs |
| DNS timeout? | Resolver/client namespace, DNS logs | DNS cache/DoH prevents seeing UDP 53 |
| TLS handshake error? | Near TLS endpoints + TLS logs | TLS is encrypted; pcap does not reveal trust decisions |
| Slow UDP/QUIC? | Client/server UDP path | Do not apply TCP retransmission filters to QUIC |

### 10.2. Scoped `tcpdump` Commands (Linux Lab or Authorized)

~~~bash
# Bounded duration; requires coreutils timeout and capture permissions.
# Capture headers only, up to 500 packets from specific host/port.
timeout 20s tcpdump -i eth0 -nn -s 128 -c 500 \
  'host 198.51.100.20 and tcp port 443'

# Read back with date/time formatting.
# Set TZ explicitly and document it to match UTC.
TZ=UTC tcpdump -tttt -nn -r /tmp/incident-42.pcap
~~~

`eth0` is only an illustrative interface name. Select the actual interface/namespace from topology. `timeout` may return a non-zero exit status when time expires even though the pcap was written; check the file, flush status, and packet count rather than marking the capture “broken” from the exit code alone. `-s 128` limits bytes saved per packet, which may truncate headers when encapsulation or IPv6 extensions are long; increase only when needed and approved. For production captures, choose a location with proper ACLs rather than always writing to `/tmp`.

### 10.3. Offline Analysis With TShark/Wireshark

~~~bash
# Epoch seconds timestamps convenient for converting to UTC.
tshark -r /tmp/incident-42.pcap -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e tcp.srcport -e ip.dst -e tcp.dstport \
  -e tcp.flags.syn -e tcp.flags.reset -e tcp.seq -e tcp.ack

# Wireshark/TShark display filter, not tcpdump BPF.
tshark -r /tmp/incident-42.pcap \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1'
~~~

In Wireshark GUI, `frame.time_epoch` is seconds since Unix epoch at capture time; set display to UTC and record timezone/precision. `tcp.stream` is numbered by the dissector within **one file/analysis context**, not a connection ID transferable to another host's capture. For IPv6, use `ipv6.src`/`ipv6.dst` instead of expecting `ip.src`. Use filters like `dns`, `icmp`, `icmpv6`, `tls`, `http2` only when those protocols are actually recognized by the dissector.

### 10.4. Reading TCP Clues Accurately

~~~text
Client 10:00:00.040  SYN seq=X
Server 10:00:00.090  SYN,ACK seq=Y ack=X+1
Client 10:00:00.091  ACK ack=Y+1

Client 10:00:00.200  DATA seq=...
Client 10:00:00.450  DATA retransmission seq=...
~~~

Within a single capture clock, ~50 ms between SYN→SYN-ACK can represent **observed handshake RTT at that point**, though it still depends on server delays, SYN path, capture hook, and processing time. Do not call it exact one-way latency. Wireshark's `tcp.analysis.retransmission` is a heuristic classification over captured packets; reordering, duplicate ACKs, missing packets, or multi-component copies can cause misinterpretation.

### 10.5. Capture Loss and Checksum/Offload Artifacts

- `tcpdump` may report `packets dropped by kernel` / captured / received by filter depending on OS/driver; these counters are not equivalent to packets dropped by the **network**.
- Truncated snaplen, overloaded capture buffers, or the wrong interface can create false gaps.
- TSO/GSO/GRO/LRO and checksum offload can produce unusually large frames or “bad checksum” in captures before/after offload. Do not jump to concluding real packets were transmitted with bad checksums.
- Wireshark analyzes TCP based on the **observed packet set**; captures missing the return direction render RTT/retransmission/ACK analysis incomplete.
- Capturing on Linux `any` uses a synthesized link-layer type and does not imply physical capture across all hops/namespaces; on VMs/sidecars, packets may not yet have reached the physical NIC.
- When on-wire proof is required, use appropriate peer/switch taps/hardware counters and controlled two-point measurements.

### 10.6. Security and Privacy

Only capture authorized flows and limit packet counts, size, and duration. Pcaps can contain DNS names, TLS SNI, internal plaintext HTTP, usernames, cookies, or session tokens. Never upload raw pcaps to public issues; enforce ACLs, encryption at rest, retention, redaction, and access logs. Never enable TLS key logging or decryption on production without separate approval.

## 11. Worked Exercise: Building a Calibrated Timeline

### 11.1. Assumptions and Sources

An HTTP GET to `/v1/items` returned 504 from the gateway. Available sources: client application logs, packet capture on the client host, LB logs, backend traces, and metrics. Time sources have offsets **measured within the same window** relative to the UTC reference (illustrative example, not data from a real system):

| Source | Offset `observed − UTC` | Assumed Uncertainty |
| --- | ---: | ---: |
| Client application log | +120 ms | ±8 ms |
| Client packet capture | −20 ms | ±5 ms |
| Load balancer log | +50 ms | ±10 ms |
| Backend spans/log | +90 ms | ±12 ms |

Note that app logs and packet captures may be on the same host without necessarily sharing the same timestamping source/observation point; this example intentionally uses different offsets for practice. In production, **verify actual clock sources** rather than assuming a host has the table's offsets.

### 11.2. Raw Data and Normalized UTC

| Source | Event | Observed Timestamp | Subtract Offset → UTC | Evidence |
| --- | --- | --- | --- | --- |
| App | Start request | 10:00:00.120 | **10:00:00.000** | request_id ex-req-0042 |
| App | DNS/route phase end | 10:00:00.150 | **10:00:00.030** | client phase telemetry |
| PCAP | SYN sent by client | 10:00:00.020 | **10:00:00.040** | 5-tuple |
| PCAP | SYN-ACK received at client | 10:00:00.070 | **10:00:00.090** | TCP seq/ACK |
| App | TCP connect phase end | 10:00:00.220 | **10:00:00.100** | client phase telemetry |
| PCAP | TLS ClientHello | 10:00:00.110 | **10:00:00.130** | TCP connection |
| App | TLS complete | 10:00:00.275 | **10:00:00.155** | client event |
| App | HTTP request submitted | 10:00:00.300 | **10:00:00.180** | request ID |
| PCAP | Encrypted app-data record | 10:00:00.160 | **10:00:00.180** | TCP connection, not readable HTTP |
| LB | Request accepted | 10:00:00.235 | **10:00:00.185** | request ID mapped |
| LB | Upstream attempt start | 10:00:00.260 | **10:00:00.210** | upstream ID |
| Backend | Backend handler starts | 10:00:00.310 | **10:00:00.220** | trace ID/span ID |
| Backend | Dependency wait starts | 10:00:00.340 | **10:00:00.250** | child span |
| LB | Upstream timeout/504 | 10:00:00.925 | **10:00:00.875** | 504, upstream timing |
| PCAP | Encrypted response arrives | 10:00:00.860 | **10:00:00.880** | client-side TCP |
| App | Receives HTTP 504 | 10:00:01.020 | **10:00:00.900** | response status |
| Backend | Dependency wait ends | 10:00:01.000 | **10:00:00.910** | backend span, after client 504 |

**Verify math:** for App +120 ms, 10:00:00.300 − 0.120 s = 10:00:00.180; for LB +50 ms, 10:00:00.925 − 0.050 s = 10:00:00.875; for PCAP −20 ms, 10:00:00.860 − (−0.020 s) = 10:00:00.880.

### 11.3. Unified Timeline

~~~text
UTC relative to 10:00:00.000
  0 ms    App request starts
 30 ms    App DNS/route phase ends
 40 ms    SYN observed
 90 ms    SYN-ACK observed
100 ms    TCP connect phase ends
130 ms    TLS ClientHello
155 ms    TLS handshake completes
180 ms    Client submits HTTP request / packet record near boundary
185 ms    LB accepts request
210 ms    LB starts upstream attempt
220 ms    Backend handler begins
250 ms    Backend dependency wait starts
875 ms    LB upstream timeout, 504
880 ms    Encrypted response observed client-side
900 ms    Client receives HTTP 504
910 ms    Backend dependency wait ends
~~~

**Valid inferences:** (a) TCP handshake finished well before the 504 error; (b) LB received the request and started an upstream attempt; (c) the backend had an operation extending past the LB timeout; (d) end-to-end request duration is roughly 900 ms by **client elapsed time**, assuming valid instrumentation.

**Invalid inferences:** (a) the dependency server is definitely the root cause simply because the wait span is long—it could be client wait/connection pool; (b) the client packet capture saw encrypted bytes so the HTTP status is proven from packets—status comes from logs; (c) comparing 180 ms vs 185 ms proves an exact 5 ms one-way latency—the uncertainty intervals overlap; (d) the metrics counter increased at exactly 875 ms—the metrics window is too coarse.

### 11.4. Metrics Belong as an Interval, Not a Point Root Cause

Suppose Prometheus scrapes at 10:00:00 and 10:00:15 UTC, and the upstream timeout counter increases by +4 between samples. The result is **4 timeouts within the 15-second interval**, which does not confirm all four belong to the request above or occurred at exactly 10:00:00.875. Correlating with a request requires request ID, LB logs, or exemplar/trace—not using a counter delta as a request identifier.

### 11.5. Two Competing Hypotheses

**H1 — Slow backend dependency/queue:** LB upstream timer lasted 665 ms (210→875 ms), and the trace child span waited on a dependency; investigate backend queues/DB wait, server traces, and dependency metrics. **H2 — Transport/connection issue between LB and backend:** LB upstream attempt experienced retransmissions or connect/read gaps on the upstream path; requires LB egress/backend ingress packet captures, actual upstream IP/tuple, and network counters. Both could also coexist. Evidence of a fast client-side TCP handshake only rules out a TCP connect issue **on the client→LB hop**, not LB→backend failures.

### 11.6. Choosing a Falsifiable Test

Keep the same request ID and upstream attempt: inspect LB upstream connect time and backend request receive timestamp; if the backend received it promptly, the dependency span is long, and LB↔backend captures show no relevant loss, H1 is strengthened. If LB egress SYN/data retransmitted while backend capture did not receive/ACK in time, H2 is strengthened. Even then, distinguishing whether retransmission is cause or effect requires peer/socket/window/server timing.

## 12. 10-Step Investigation Workflow for Log–Metrics–Trace–Packet

### Step 1 — Lock Down the Symptom and Question

For example, “why did the client receive 504?”; distinguish **DNS error, connect timeout, TLS alert, HTTP 502/504, gRPC status, packet loss, latency spike**. Record request ID, endpoint, method, client location, version/replica, user-observed time, and blast radius.

### Step 2 — Build the Topology and Observation Map

Draw client → DNS → edge → LB → ingress/sidecar → app → dependencies; mark TLS termination points, proxies, NAT, VIP/backend, HTTP/2 multiplexing, IPv4/IPv6, and return path. Attach each log/metric/trace/pcap to its **exact point**.

### Step 3 — Verify Clocks and Time Units

Read clock sync state, timezone, offset, and uncertainty per host; convert timestamps to UTC. Distinguish event time vs index time, monotonic durations vs wall timestamps, and metrics scrape ranges. Do not compare host timestamps to microseconds if offsets are unverified.

### Step 4 — Isolate the Exact Request/Flow

Locate `trace_id`, `request_id`, gateway/upstream IDs; when moving to packets, find actual 5-tuples and NAT/proxy mappings. Note retry attempts and connection reuse; if unmappable, label it temporal correlation only.

### Step 5 — Start With Existing Logs

Find root exceptions/codes, ingress responses, upstream timings, backend receive/finish times, and deployment changes. Do not enable cluster-wide debug logging if a single request/route log already narrows the scope.

### Step 6 — Use Metrics to Quantify Scope

Check 5xx/error rates, p95/p99, active connections, pool/queue, CPU, NIC drops, TCP retransmissions, DNS errors, and gateway upstream time. Match labels and rate windows; do not mix host-level counters with request-level conclusions.

### Step 7 — Use Traces to See Critical Path and Queues

Compare parent/child spans, client-side vs server-side instrumentation, sampling gaps, and clock skew. Distinguish operation duration from on-wire delay; if a trace is missing, mark it missing rather than inferring the request never reached the service.

### Step 8 — Capture Packets Only If Boundaries Remain Undistinguished

Pick one or two points near the suspected boundary, filter by tuple/time, capture briefly, record clock/timestamp sources, and snapshot capture dropped counters. Do not use a pcap alone to infer per-request HTTP semantics when encrypted/multiplexed.

### Step 9 — Correlate Independent Evidence, Write Two Hypotheses

Each hypothesis must have **predicted signatures** and **falsifiable tests**. For example, “SYN did not reach backend” is verified with client egress and backend ingress captures/ACL logs, not a single Client ConnectException.

### Step 10 — Report Limitations and Safe Decisions

State UTC time window, offsets, IDs, tuple mappings, metrics scope/window, trace sampling, capture quality, evidence, unknowns, and next test. Propose config changes only after identifying an owner, blast-radius assessment, rollback plan, and before/after measurement.

## 13. Layer-by-Layer Analysis Matrix: DNS → HTTP/gRPC

| Layer/Phase | Logs | Metrics | Traces | Packet Capture | Conclusion Conditions |
| --- | --- | --- | --- | --- | --- |
| DNS | Resolver/app errors, query name/result | DNS error/query latency | DNS span if instrumented | A/AAAA query/reply in right namespace | Cache/DoH/custom resolver can hide queries |
| IP/route | Route/policy/NetworkPolicy/firewall events | Interface errors, drops, routing changes if telemetered | Outbound client span failure | SYN/ICMP unreachable, route asymmetry | One-sided capture does not establish all hops |
| TCP connect | Socket exceptions, LB connect error | SYN errors, retransmission counters | Connect phase span/metric | SYN/SYN-ACK/RST per 5-tuple | Need RST source, proxy dest, and return path |
| TLS | JSSE/Schannel/edge handshake errors | TLS error rate | TLS phase if instrumented | ClientHello/partial handshake/alert | Cert/SNI/truststore in endpoint logs explains details |
| HTTP | Proxy 5xx/upstream time, application request ID | 5xx rate, latency histogram | HTTP server/client spans | Encrypted application bytes; plaintext if authorized | HTTP status cannot be read directly from TLS ciphertext |
| gRPC | Status cause/deadline, channel errors | gRPC request/status/deadline metrics | RPC spans, client/server time | HTTP/2 over TLS or QUIC/UDP per stack | Deadline can be queue/server wait, not only network |
| Backend dependency | DB/pool/cache logs | Queue depth, slow queries, pool pending | Child spans | Packet/transport only when truly needed | Long span is wait, not necessarily server CPU |

A network incident can simultaneously cause 502/504 and increase pool wait; conversely, a slow backend can cause TCP zero-window or retransmissions. Inspect ordering, mechanisms, and evidence independence instead of picking just one metric that rose simultaneously.

## 14. From Correlation to Causal Hypothesis: Confidence Criteria

### 14.1. Evidence Levels

| Level | Sample Statement | Nature |
| --- | --- | --- |
| Direct observation | “Client PCAP recorded SYN at 00.040 corrected UTC.” | Observed at one point |
| Identity correlation | “Request ID ex-req-0042 appears in LB and backend trace for the same attempt.” | Evidence-backed request link |
| Temporal correlation | “NIC drop rate rose during the 5 minutes with many HTTP 504s.” | Suggestive, not per-request attribution |
| Mechanism hypothesis | “LB upstream SYN retransmission may be causing connect delay.” | Needs peer/network evidence |
| Verified root cause | “Owner-confirmed ACL rule blocks this tuple; two-sided capture and rule counter match, and after approved change flow succeeds.” | Requires rule/tuple check, before-after, ruling out confounders |

### 14.2. Plausible-Sounding Statements That Are Insufficient

1. “p95 latency rose alongside TCP retransmits, so the network caused the slowdown” — lacks flow mapping and mechanism.
2. “The trace has no DNS span, so DNS was instantaneous” — DNS may be uninstrumented or cached.
3. “The server has no access log, so the request was lost on the network” — could fail before HTTP handler, TLS/ingress, or logging dropped.
4. “Client received 504 means the server returned 504” — gateway may generate 504 on upstream timeout.
5. “Wireshark shows no retransmissions, so the network had no packet loss” — wrong hook/filter/capture, QUIC, sampling/capture loss.
6. “Counter jumped by 100 at minute N, so request X caused 100 errors” — counter is an aggregate.
7. “Trace A took 1 second, metric p99=1 second, so trace A represents all requests” — p99 is an estimate and traces have sampling bias.
8. “Clock is synchronized so compare timestamps to nanosecond precision” — lacks offset/uncertainty and timestamp source.

### 14.3. Two-Hypothesis Reasoning Template

~~~text
Question:
  Why did request X return 504 at the edge?

H1:
  Upstream never received the request due to a network policy drop.
Expected:
  LB egress SYN/data present, missing at backend ingress,
  policy counters/logs match tuple and time.
Falsifier:
  Backend request log with same ID proves full body received promptly.

H2:
  Backend received the request but stalled on queue/dependency wait.
Expected:
  Backend span starts, queue/dependency span is long,
  proxy upstream response time stretches.
Falsifier:
  No backend request receipt and two-sided capture shows fail-before-arrival.

Remaining uncertainties:
  Clock offset ±10ms, sampled trace, proxy retry attempts.
~~~

A rigorous conclusion may be **“current data does not distinguish H1 from H2.”** This is better than making broad changes based on unconditional correlation.

## 15. Twelve Scenarios: Building Timelines to Isolate Faults

The scenarios below are **simulated** and do not represent any real incident. Each is designed to practice combining the four sources and maintaining two hypotheses until discriminating evidence appears.

### Scenario A — DNS Timeout Mistaken for TCP Error

**Symptom:** Java application reports `UnknownHostException` at 03:05:10 UTC, while `curl` on the node at 03:07:00 returns HTTP 200.

**Log/trace:** Request ID r-A has a client span from 03:05:09.900 to 03:05:10.500; DNS resolution span/metadata (if present) takes most of the time; connect phase never started. A node log of a DNS cache hit at 03:07 does not represent the failing JVM.

**Metrics:** DNS resolver timeout rate spiked in the specific pod/namespace over window [03:05,03:06], though per-minute metrics do not identify individual requests.

**PCAP:** Capture from the **right pod namespace**, matching request time, shows DNS queries to the resolver without responses; verify filter, cache, DoH, and capture loss. If no DNS packets appear, it is still inconclusive: the JVM may use negative caching or a custom resolver.

**Interim conclusion:** Evidence points to DNS issues in the pod's runtime path; cannot blame the upstream DNS server without resolver-side logs/captures. **Falsification test:** check resolver logs/peer capture and JVM cache/NameService within the same incident.

### Scenario B — SYN-ACK Blocked on Return Path

**Symptom:** Client `ConnectException: timed out`; server application has no HTTP access log.

**Log/trace:** Client connect span lasts 3 seconds, no HTTP request sent; firewall change ticket in the same interval.

**Metrics:** Client-side TCP SYN retransmission counter increases during the error window; do not treat host-level counter as a flow ID.

**PCAP:** Client records repeated SYNs, server ingress records SYN arriving and server egress emits SYN-ACK, client ingress never receives SYN-ACK. Compare calibrated timestamps; 5-tuple mapping across NAT is mandatory.

**Interim conclusion:** Fault lies **after server egress and before client receive**, or at capture/visibility points; check ACL/route/LB counters along the return path. Do not conclude “server is not listening” merely from empty access logs.

### Scenario C — TLS Certificate Rotation Breaks Only a Subset of Clients

**Symptom:** One group of Java instances throws `SSLHandshakeException: PKIX path building failed`, while another succeeds.

**Log/trace:** Client spans show TCP connect finishing early, TLS phase failing; deployment metadata shows differing JDK/truststore versions. LB TLS handshake logs show the certificate chain served via the right SNI.

**Metrics:** TLS handshake failures rise under labels for client version/zone; do not use certificate subject as a high-cardinality metric label.

**PCAP:** Shows SYN/SYN-ACK and TLS ClientHello; packets may not reveal the full certificate under TLS 1.3. Do not treat packet captures as a way to verify a Java truststore.

**Conclusion:** Verify chain, SNI, and `SSLContext` on the actual client. Never disable certificate validation to verify or create a false positive “TLS fixed.”

### Scenario D — Proxy Generates 504 While Backend Processes Slowly

**Symptom:** Client receives HTTP 504 after ~900 ms; client TCP connect RTT metrics are stable.

**Log/trace:** LB log shows `upstream_response_time` reaching the threshold; matching backend trace by request ID shows dependency wait of 660 ms finishing after the LB timeout. Client trace shows HTTP 504.

**Metrics:** DB queue depth/connection pool pending rises in the relevant backend region; HTTP p95 latency rises, not affecting all routes.

**PCAP:** Client-side TCP/TLS handshake is fast, encrypted response reaches client after LB logs 504; payload capture unnecessary. Only measure the LB/server hop if LB→backend delivery remains disputed.

**Interim conclusion:** Data favors backend dependency/queue and timeout budget, without proving the network has zero loss; healthy client→LB TCP does not rule out LB→backend path issues.

### Scenario E — TCP Retransmissions Rise, But Failing Requests Belong to Another Flow

**Symptom:** Dashboard reports node TCP retransmits rising alongside 5xx rate.

**Log/trace:** 5xx occurs only on `/checkout` API; node runs a large TCP backup job sending to storage.

**Metrics:** `node_netstat_Tcp_RetransSegs` increases node-wide; `http_server_requests_total{route="/checkout"}` also shows increased errors, but labels do not link network flows.

**PCAP:** Tuple analysis shows most retransmissions are on the backup storage connection, whereas checkout HTTP requests are DB connection pool timeouts.

**Conclusion:** This is **coincidental correlation by node and time**, not a causal link. Split metrics by source/route if instrumentation permits; do not make request ID a metric label.

### Scenario F — Omitted LB NAT Mapping Causes Apparent “Packet Loss”

**Symptom:** Client capture shows traffic to VIP 198.51.100.20:443, backend capture does not see that tuple.

**Log/trace:** LB access log records the same request ID and upstream `203.0.113.30:8443`; LB egress uses source `203.0.113.10:42000`.

**Metrics:** LB upstream active connections rise in the matching window, without identifying individual requests.

**PCAP:** Backend sees the **changed tuple** due to full-proxy, not the client tuple. Do not compare TCP sequences across two independent connections.

**Conclusion:** The backend not seeing the client tuple is **normal** with a full-proxy. Correlate using LB request mappings and upstream attempt IDs before investigating packet loss.

### Scenario G — Clock Skew Makes “Server Receive Before Client Sends”

**Symptom:** Distributed trace UI shows backend span starting 140 ms **before** client span sends the request.

**Log/trace:** Client clock +110 ms, backend clock −65 ms; collector used raw source timestamps so the waterfall inverted. Within each process, elapsed durations remain valid.

**Metrics:** Node time-sync status or clock telemetry reports offsets, though readings taken 30 minutes later must account for drift/steps.

**PCAP:** One-sided capture shows plausible TCP ordering on a single clock; peer timestamps normalized with uncertainty.

**Conclusion:** Calibrate offset and uncertainty before inferring causal inversion; do not delete spans or arbitrarily edit timestamps to make the waterfall look clean.

### Scenario H — Missing Trace Due to Sampling, Not Vanished Requests

**Symptom:** HTTP access logs count 20,000 requests, while the trace backend has only 800 traces.

**Log/trace:** OTel sampling is set to a few percent or the collector is under queue pressure; some spans were not exported.

**Metrics:** Collector dropped spans/export failure metrics rise; backend HTTP request counters match log totals for the scope.

**PCAP:** TCP connections still carry traffic; do not use trace absence to claim packets were lost.

**Conclusion:** Instrumentation/sampling coverage is an observation limit. To inspect rare errors, use an appropriate sampling strategy with change approval rather than turning tracing up to 100% in production indefinitely.

### Scenario I — HTTP/2 Multiplexing Breaks Packet-to-Request Mapping

**Symptom:** On one TCP connection, RPC A's trace is slow while RPC B is fast; pcap shows retransmissions.

**Log/trace:** Both A and B share one HTTP/2 connection using different stream IDs. TLS encryption hides gRPC method/traceparent in the pcap.

**Metrics:** p95 gRPC latency for one method increases; aggregate TCP retransmits for the connection increase.

**PCAP:** Packet loss on the connection can affect multiple streams (TCP head-of-line blocking), but encrypted bytes alone cannot tell which stream a packet belongs to.

**Conclusion:** There are signs of a transport issue on the shared TCP connection; isolating per-RPC impact requires client/gateway stream/connection ID instrumentation and timing rather than blaming all retransmissions on RPC A.

### Scenario J — Looking for TCP Retransmissions in a UDP/QUIC Issue

**Symptom:** Browser HTTP/3 occasionally falls back to HTTP/2; app p95 latency fluctuates.

**Log/trace:** Edge logs record negotiated protocol (HTTP/3 vs HTTP/2), requests, version, and region. Retry/fallback changes connections/protocols.

**Metrics:** QUIC handshake/loss/connection errors increase (if exposed by stack), while TCP retransmissions do not rise correspondingly.

**PCAP:** UDP 443 traffic may be QUIC; confirm protocol via dissector/endpoint logs rather than assuming all UDP 443 is QUIC. QUIC encryption and connection migration differ from TCP 5-tuple semantics.

**Conclusion:** Investigate QUIC/UDP return path, edge config, and protocol negotiation; TCP-only captures are insufficient.

### Scenario K — Client Connection Pool Waits Long, No New SYN

**Symptom:** Java/Go client times out, but tcpdump only shows old established TCP connections.

**Log/trace:** Pool acquire span takes 1.9 seconds out of a 2.0-second deadline, connect phase never begins; HTTP server logs show no request.

**Metrics:** Pending pool queue is high, active connections at max, backend service latency elevated.

**PCAP:** No new SYN for the request in the window—**consistent** with failing before opening a connection, not proof of a firewall drop. If requests reuse sockets, SYNs are also not expected.

**Conclusion:** Focus on pool queue/backend latency/thread contention; do not propose firewall changes. Analyze resource leaks and connection lifecycles before increasing pool size.

### Scenario L — Missing Upstream Access Log Due to Pre-Handler TLS Failure

**Symptom:** Client reports TLS handshake error; HTTP service access log has no request.

**Log/trace:** Edge TLS log records `handshake_failure`; app HTTP access log is empty because the request never reached the HTTP handler. Certificate/protocol policy changed recently.

**Metrics:** TLS handshake error counter rises on the edge listener, while application HTTP 5xx may not rise.

**PCAP:** Shows TCP connect and ClientHello, followed by alert/connection close depending on protocol and visibility. Cannot conclude “packet lost” from empty HTTP logs.

**Conclusion:** Failure is at the TLS boundary before HTTP; verify SNI/ciphers/certs/client trust and change windows. Do not downgrade TLS or disable hostname validation based on guesswork.

### 15.1. Sample Evidence Table for Each Scenario

| Source | Observation (literal) | Scope + timestamp | What it supports | What it cannot prove |
| --- | --- | --- | --- | --- |
| Log | Error class/status/request ID | Event UTC, pod/instance | Which layer a request reported failing at | Packet drop at a router |
| Metric | Rate/delta, label set | Window and scrape interval | Scope/frequency | Individual request |
| Trace | Spans/links, sampling | Trace ID, start/end, offset | Request path/queues | Every network hop |
| Packet | SYN/ACK/RST/seq/timestamp | Interface, tuple, clock | Network behavior at capture point | HTTP status inside encrypted TLS |

Do not just write four words “has log, metric, trace, pcap”; record **actual data lines, IDs, and correlation links**. This is how observability becomes a diagnostic discipline.

## 16. Missing Data, Delays, and the “Observer Effect”

### 16.1. A Trace Can Be “Accurate Yet Incomplete”

A trace missing a TLS span does not mean TLS did not occur: instrumentation may only create HTTP client spans. A 0 ms span duration can be caused by measurement precision/bucketing rather than an instantaneous operation. A missing client span can come from sampling/SDK/export failure. A tracing UI heuristically “repairing” skew does not replace formal offset data.

### 16.2. Metrics Can Change Scope Mid-Incident

Pod restarts reset counters, rolling deploys create new series labels, HPA scaling shifts traffic distribution, and stopping scrapes in one AZ makes the dashboard “error rate drop” even as real errors climb. When comparing before/after, check:

- `up`/scrape health and `instance`/`pod` series coverage.
- Counter resets and metric ownership.
- Request denominators, traffic shifting, and label matching.
- Bucket/window sizes, histogram types, and collection/export delays.
- Whether dashboard queries compute `sum`, `avg`, or `histogram_quantile` over the right scope.

### 16.3. Captures Can Slow the System or Experience Loss

Running pcap on heavily loaded hosts can cause CPU/storage overhead, buffer drops, and disk write lag. Enabling verbose TLS/app logs can also increase latency or I/O. The measurement itself can affect the system: the **observer effect**. Bound sampling, log volume, and capture duration/size; record CPU/memory/disk and capture dropped counters if available. For very short incidents, prefer existing telemetry over enabling cluster-wide captures.

### 16.4. Data Retention and Indexing Delay

Log backends may receive records minutes late, trace tail samplers wait for spans before exporting, and metrics remote-write can lag. Checking a live dashboard 10 seconds later and seeing nothing does not mean “no event happened.” Record query time, ingestion lag, and retention; if a system archives by ingest time, query by actual event timestamp.

### 16.5. Reliability of Negative Evidence

Seeing no packet/log/span only becomes **sufficiently strong** negative evidence when you have verified:

1. Exact source/namespace/interface/provider.
2. Capture/query covers the right time window (including clock skew).
3. Filter/query matches the right IP family, port, protocol, and trace/request identity.
4. Sampling, buffer loss, exporter drops, or retention did not discard the event.
5. The observation point lies on the actual path (including proxy/NAT/sidecar).

If any condition is unchecked, record **unobserved/unknown** instead of **did not occur**.

## 17. Building an Auditable Event Correlation Table

### 17.1. Recommended Intermediate Schema

Do not merge all sources into a single text stream and sort naively. Create a normalized table/record with **raw timestamps, normalized timestamps, and evidence metadata**, preserving links to original artifacts.

| Field | Meaning |
| --- | --- |
| `source_type` | `log` / `metric` / `span` / `packet` |
| `source_identity` | host/pod/process/interface/provider/collector |
| `event_time_raw` | Verbatim timestamp and timezone from source |
| `utc_time_estimate` | Timestamp normalized via offset |
| `time_uncertainty_ms` | Estimated error bound of normalization |
| `interval_start_utc` / `interval_end_utc` | For spans/metric windows/scrape intervals |
| `trace_id` / `span_id` / `request_id` | Identifiers if present |
| `network_tuple` | 5-tuple at the **exact observation point** |
| `mapping_ref` | Referenced LB/NAT/connection mapping |
| `event_kind` | DNS query, SYN, TLS handshake, 504, rate spike... |
| `event_detail` | Secret-sanitized status/error/counter delta/seq/ACK |
| `artifact_ref` | Log record URI, trace ID, dashboard query, pcap frame number |
| `data_quality` | sampled, missing, capture loss, offset estimate source |
| `association_strength` | exact ID / tuple mapping / temporal correlation |

Do not use `trace_id` or raw source IPs as metric labels to build this table: this is an **offline/incident analysis table**, not a time-series cardinality model. It can be compiled within authorized incident scope and protected like security logs.

### 17.2. Sample Normalization Procedure

~~~text
for each observation:
    preserve raw record and source metadata
    parse event_time_raw with explicit timezone
    normalize = event_time_raw - offset_at_event_time
    uncertainty = timing/source/offset uncertainty
    if observation is metric:
        attach scrape/rate_window, NOT exact event timestamp
    if observation is span:
        attach start/end and sampling/instrumentation metadata
    if observation is packet:
        attach capture interface, tuple, caplen, packet ID/seq
    link requests by trace/request ID when validated
    link connections by 5-tuple + NAT/proxy mapping when validated
    keep unlinked evidence in its own row
    never turn temporal proximity into an exact request-ID link
~~~

Preserve both **raw records** and **transformation metadata**. If you later discover a wrong offset or changed NAT mapping, you can reprocess without losing original evidence.

### 17.3. Example of Two Logs for the Same Request With Different Timestamps

~~~json
{
  "source_type": "log",
  "source_identity": "client-app-A",
  "event_time_raw": "2026-12-08T10:00:00.300+07:00",
  "offset_ms": 120,
  "utc_time_estimate": "2026-12-08T03:00:00.180Z",
  "time_uncertainty_ms": 8,
  "request_id": "ex-req-0042",
  "event_kind": "http_request_submitted",
  "association_strength": "request-id"
}
~~~

**Timezone note:** 10:00:00.180 +07 is the same instant as 03:00:00.180 UTC. Here raw time is **10:00:00.300 +07**, and because the app clock runs +120 ms fast, the calibrated UTC event time is **03:00:00.180Z**. Never “subtract timezone twice” or forget the offset: first parse the timezone into an absolute instant, then subtract the measured clock offset.

### 17.4. Use Time Windows Instead of Single Immutable Points

For a metric `rate(x[5m])` at evaluation instant 03:05:00 UTC, record the interval 03:00:00..03:05:00 UTC, along with step/extrapolation semantics. For a client span 03:00:00.180..03:00:00.900, record the interval and endpoint uncertainties; for a packet frame having one timestamp, record the source clock and uncertainty.

A dashboard plotting tool may reuse a single `timestamp` field across all series, but technical reports must distinguish **event / interval / scrape / ingestion** to avoid false conclusions.

### 17.5. Causality Graphs and Timelines Are Different Things

~~~text
Temporal ordering:
    A (03:00:00.100) -> B (03:00:00.200)

Causal relationship:
    A -- request ID / traceparent / protocol dependency --> B

Correlation only:
    A -- happened nearby, no identity link --> B
~~~

An arrowed graph should only depict evidenced relationships (parent span, queue message, TCP handshake, LB-mapped request). Timeline sorting only shows observed sequence after clock calibration; it does not create causality. Across hosts with clock skew, even ordering requires interval uncertainty.

## 18. Eight Integrative Practice Exercises

Execute only in labs, sandboxes, or authorized systems. All examples use synthetic requests or safe GET health endpoints, bounded by time and traffic, without generating real transactions. In production, prioritize existing data and only add captures per approved incident processes.

### Exercise A — Identify Observation Points and Flow Map

**Input:** topology client → CDN → LB → service mesh → app → DB; CDN terminates TLS, LB NATs upstream.

**Tasks:**

1. Draw the per-hop graph, noting which logs/metrics/traces/pcaps can be gathered at each point.
2. Mark TLS termination points and boundaries where new TCP connections are created.
3. List at least three tuples that may differ across client, LB upstream, and backend.
4. Identify the source used to correlate tuples across the full proxy.

**Guided answer:** Must use LB request ID/upstream mapping or NAT state to correlate; do not compare client 5-tuple with backend 5-tuple by equality.

### Exercise B — Calibrate Four Clocks

**Input:** App +120±8 ms, PCAP −20±5 ms, LB +50±10 ms, backend +90±12 ms.

**Tasks:** Convert 8 events from Section 11 to UTC, build an `event_time_raw`/`offset`/`utc_estimate`/`uncertainty` table; identify two events whose uncertainty intervals overlap; explain why an exact 5 ms one-way delay cannot be calculated from app send vs LB accept.

**Guided answer:** App submit 10:00:00.300 → UTC 10:00:00.180; LB accepts 10:00:00.235 → UTC 10:00:00.185. The ±8/±10 ms intervals overlap; ordering/one-way latency cannot be asserted from timestamps alone.

### Exercise C — Read Metrics Without Misattributing Requests

**Input:** 5xx counter rises from 100 to 107 across two 15-second scrapes; node network retransmits increase; one error trace is sampled.

**Tasks:**

1. Compute 5xx delta and average rate assuming no reset: **7 / 15 ≈ 0.467 requests/s** over the sample interval, without claiming exact event times.
2. Write PromQL `rate` for error rate, `histogram_quantile` for a classic latency histogram, choosing proper service/route labels.
3. Explain why you cannot conclude the 7 errors belong to the single trace or were caused by TCP retransmits.
4. Design exemplar/trace linkage instead of adding `trace_id` as a metric label.

**Guided answer:** Missing scrapes/resets and histogram types must be checked; one trace is only evidence for one sampled request.

### Exercise D — Correlate Access Logs With Distributed Traces

**Input:** LB log has `request_id=ex-req-0042`; app logs/trace have the same request ID and trace ID, but child spans are missing on a backend.

**Tasks:** Trace the identity path, list sampling/instrumentation possibilities for missing spans, identify potential gap causes, and propose checking collector dropped-spans metrics. Do not claim the backend never ran just because spans are missing.

**Guided answer:** Access log/request identity is stronger than temporal proximity; missing spans can come from sampling, propagation, or export lag and do not prove packet loss.

### Exercise E — Packet Capture on Both Sides of NAT/LB

**Input:**

~~~text
client capture:
  192.0.2.10:53500 -> 198.51.100.20:443

LB upstream log:
  request_id=ex-req-0042
  upstream=203.0.113.30:8443
  local_ephemeral_port=42000

backend capture:
  203.0.113.10:42000 -> 203.0.113.30:8443
~~~

**Tasks:** Explain the tuple mapping, tabulate client-side and upstream-side TCP connections, identify where SYN/SYN-ACK can be observed for each connection; do not compare TCP sequences across a full proxy as one flow.

**Guided answer:** Two independent connections; LB log/correlation ID is the bridge.

### Exercise F — Distinguish TCP Retransmission From Capture Loss

**Input:** A pcap shows `tcp.analysis.retransmission`; tcpdump reports rising `packets dropped by kernel`; client request times out.

**Tasks:** List at least four competing explanations (on-wire loss, retransmission due to ACK loss, reordering, capture loss/offload), and pick peer captures, adapter counters, and logs/traces to falsify them.

**Guided answer:** Capture kernel drops represent loss of **observation** data, not automatically network packet loss. Wireshark TCP heuristics require bidirectional data and the proper capture point.

### Exercise G — Root-Cause Analysis for HTTP 504

Use the timeline table in Section 11:

1. Check the consistency of offsets and UTC-corrected times.
2. Confirm the client→LB handshake completed before HTTP 504.
3. Compute LB upstream wait of roughly **665 ms** from 210 ms to 875 ms; explain why that is not necessarily 665 ms of DB CPU.
4. Formulate H1 backend queue/dependency vs H2 LB→backend transport issue.
5. Select two additional sources capable of **distinguishing** H1/H2 (backend queue/DB traces and LB/backend two-sided capture).
6. Write conclusions labeled “confirmed/likely/not established,” without declaring root cause when peer evidence is missing.

### Exercise H — Write a Report and Protect Data

From one of Scenarios A–L, complete the template in Section 20. Required elements:

- Request identity and topology map.
- Three time fields: raw event, UTC normalized, uncertainty.
- One counter/rate window and its true scope labels.
- One trace/span annotated with sampling status.
- One packet flow with capture point, 5-tuple, and capture quality.
- Two competing hypotheses, falsification tests, and owners.
- Plan to delete/redact sensitive data from logs/pcaps.

**Pass criteria:** Do not conflate log ingest time with event time; do not treat a rate window as exact packet events; do not assign encrypted HTTP requests to an unmapped pcap; do not change configs based solely on correlation.

## 19. Twenty-Five Self-Check Questions and Answers

**Q1.** What kinds of questions distinguish logs, metrics, traces, and PCAP?

**Answer:** Logs describe events/codes; metrics describe trends/rates/distributions; traces describe request paths/operation durations; PCAP describes packets at a capture point. Each has its own scope and time-precision limits.

**Q2.** Does “at the same time” prove “same cause”?

**Answer:** No. Mechanism and request/tuple mapping or independent evidence are required; temporal correlation is only a hint.

**Q3.** Is `trace_id` a TCP connection ID?

**Answer:** No. One trace can involve multiple requests, retries, and connections; one HTTP/2 connection can carry multiple traces/streams.

**Q4.** Why can one HTTP request have multiple 5-tuples?

**Answer:** NAT, full-proxy/LB, sidecars, or TLS termination can create new connections with different source/destination IPs/ports.

**Q5.** What does `traceparent` contain?

**Answer:** The W3C Trace Context header contains version, trace ID, parent-id, and trace flags; the sampling flag does not guarantee a full trace exists.

**Q6.** When can a pcap read `traceparent` from HTTPS?

**Answer:** Normally unreadable inside TLS ciphertext. Requires logs/instrumentation at TLS termination or authorized decryption; do not collect TLS secrets arbitrarily.

**Q7.** How does a wall clock differ from a monotonic clock?

**Answer:** Wall clocks represent calendar instants for cross-host correlation but can step/drift; monotonic clocks measure elapsed intervals and cannot be compared directly across hosts.

**Q8.** A host clock runs +120 ms fast and logs an event at 10:00:00.300. What is the corrected UTC (same reference timezone)?

**Answer:** 10:00:00.180. When the timestamp has +07, parse to UTC first (03:00:00.300Z) then subtract 120 ms (03:00:00.180Z).

**Q9.** Do two events at 00.180±8 ms and 00.185±10 ms have a certain order?

**Answer:** No, their uncertainty intervals overlap.

**Q10.** Why should log ingestion time not replace event time?

**Answer:** Collectors/queues/indexing can lag and reorder; ingestion time tells when the backend received the record.

**Q11.** Can metrics scraped every 15 seconds identify which packet dropped at 10:00:00.875?

**Answer:** No. Counter deltas apply to an interval; packets/correlated logs/traces are required to isolate a flow.

**Q12.** What does `rate(counter[5m])` represent?

**Answer:** The estimated per-second counter increase over a 5-minute window accounting for resets; not individual event timestamps.

**Q13.** Should `trace_id` be added to metric labels?

**Answer:** Usually no, due to cardinality and sensitive data. Use exemplars, logs, and traces with proper IDs.

**Q14.** What does `histogram_quantile(0.95, ...)` measure?

**Answer:** An estimate of the p95 of the distribution within a specific window/label scope and histogram schema, not the duration of a single trace.

**Q15.** Does a missing span prove a request did not pass through a service?

**Answer:** No. It could be uninstrumented, sampled/dropped/delayed on export, broken propagation, or expired retention.

**Q16.** Client capture sees SYN, while server has no HTTP access log—does that mean the network dropped it?

**Answer:** Not necessarily. Failure could be on the return path, TLS before HTTP, proxy, pool, or backend logging; peer captures and logs are needed.

**Q17.** Why can't one-way latency be inferred from two unsynchronized host timestamps?

**Answer:** Time differences include clock offset, drift, and timestamping delays, not just network transit.

**Q18.** Does one `tcp.analysis.retransmission` prove a network fault?

**Answer:** Not on its own. It is a Wireshark heuristic; it can result from packet/ACK loss, reordering, capture gaps, and offload artifacts.

**Q19.** Is tcpdump's `packets dropped by kernel` the same as a host NIC drop?

**Answer:** No. It counts packet events dropped in the **capture pipeline** per OS/driver semantics, not necessarily packets lost on the wire.

**Q20.** Does HTTP 504 from an LB prove the backend returned 504?

**Answer:** No. An LB/proxy can generate 504 itself on upstream timeout; check upstream/backend status logs.

**Q21.** Can one TCP connection serve two gRPC RPCs simultaneously?

**Answer:** Yes, HTTP/2 multiplexes multiple streams over a single TCP connection. Encrypted pcaps cannot assign retransmissions per RPC without mapping.

**Q22.** In QUIC, should you look for TCP sequences/retransmissions on UDP 443?

**Answer:** No. QUIC uses UDP and its own recovery; confirm the protocol with endpoint logs/dissectors/transport telemetry.

**Q23.** If HTTP p95 rises alongside node TCP retransmits, what must you do before claiming causality?

**Answer:** Match instance/route/time window, find request/connection mappings, analyze PCAP flows, and rule out unrelated traffic or backend state.

**Q24.** What constitutes valid negative evidence?

**Answer:** Proving the query/capture covered the exact vantage point, time, filter, ID/tuple, and sampling without loss/retention gaps; otherwise report `unobserved`.

**Q25.** In a 504 investigation, does a healthy client→LB TCP handshake rule out an LB→backend transport issue?

**Answer:** No. They are separate network hops/connections; LB upstream/server-side evidence and identity mapping are required.

## 20. Template Report Combining Logs, Metrics, Traces, and Packets

~~~text
INCIDENT:
  ID, owner, severity, affected users/services:
  Verbatim symptom, error/status:
  Incident start/end in UTC (with uncertainty if applicable):
  Context of deployment/route/DNS/TLS/ACL changes:

REQUEST / NETWORK IDENTITY:
  Source pod/host/node/process/network namespace:
  URL scheme, hostname, port, route template, method:
  DNS answer and actual selected IP (A/AAAA):
  Trace ID, Span IDs, Request/Correlation ID, retry attempts:
  Client 5-tuple, LB client-side 5-tuple:
  Proxy/NAT mapping, LB upstream 5-tuple:
  TLS termination points, HTTP version, gRPC/QUIC if present:

TIME NORMALIZATION:
  Reference clock/source:
  Timezone convention: UTC
  Per source:
    source identity, clock sync state, measured offset:
    offset measurement time, uncertainty, known clock steps/drift:
  Raw event time vs normalized UTC:
  Logs event time / ingestion time:
  Metrics scrape interval, evaluation step, range window:
  Trace start/end, SDK/export time, sampling policy:
  PCAP timestamp source, interface, and capture loss:

LOG EVIDENCE:
  Client exception/HTTP status/request ID:
  Edge/LB 5xx and upstream timings/request ID:
  Server receive/finish log and dependency logs:
  Sanitized raw lines/artifact refs; missing logs:

METRIC EVIDENCE:
  Exact metric names/labels and query:
  Counter/gauge/histogram type:
  Rate/window/step/scrape interval and missing/reset status:
  Numerator/denominator scopes for error rate:
  Observed trend, not per-request causal claim:

TRACE EVIDENCE:
  Trace/span IDs, parent/child/link relationship:
  Client/server spans, queue/connect/TLS/read/backend phases:
  Sampling decision and missing/incomplete spans:
  Request identity mapping and clock skew limitations:

PACKET EVIDENCE:
  Capture device/namespace/interface/hook and time:
  Filter, snaplen, packet count, dropped-by-capture count:
  Packet timestamps after clock correction:
  Client/server 5-tuples and NAT/proxy mapping:
  SYN/SYN-ACK/ACK/RST/seq/retransmission/ICMP evidence:
  Encrypted traffic limitation and PCAP artifact ref:

CORRELATION / HYPOTHESES:
  Timeline (events + intervals + uncertainties):
  Association strength: exact ID / mapping / temporal only
  H1 mechanism; supporting evidence; expected falsifier:
  H2 mechanism; supporting evidence; expected falsifier:
  Confirmed observations vs inferred mechanism vs unknowns:
  Decision and next controlled measurement:

SAFETY / HANDOFF:
  Owner, authorization, blast radius, rollback:
  Log/trace/pcap redaction and retention:
  Artifacts ACL, approved access method:
  Follow-up verification and incident closure criteria:
~~~

### 20.1. Writing Conclusions With Appropriate Confidence

**Direct observation:**

> Client-side pcap recorded SYN/SYN-ACK for the same TCP connection within 03:00:00.040–03:00:00.090 calibrated UTC. Client logs and LB logs share matching request IDs; LB reported 504 when the upstream attempt exceeded its configured deadline.

**Hypothesis under test:**

> Backend dependency wait correlates and extends past the LB timeout; inspect server-side operation details alongside LB→backend captures before attributing root cause to the database or network.

**Avoid writing:**

> Node has TCP retransmissions and p95 increased, therefore the network is definitely the root cause.

### 20.2. Technical Checklist Before Handoff

- [ ] Recorded **exact symptom, scope, endpoint, and request/trace ID**.
- [ ] Flow diagram clearly indicates DNS, proxy, NAT, ingress, backend, and TLS termination.
- [ ] All timestamps presented in UTC, preserving raw timestamps and timezones.
- [ ] Clock offset and uncertainty measured/estimated; do not claim precision higher than the data.
- [ ] Log event time not confused with ingestion/indexing time.
- [ ] Metrics have exact labels, scrape/rate windows, resets, and missing-sample context.
- [ ] Histogram p95/p99 not wrongly averaged across series.
- [ ] Traces include sampling status, parent/child/links, and missing-span caveats.
- [ ] Pcap records interface, namespace, tuple, timestamp source, snaplen, and loss counters.
- [ ] LB/NAT/proxy tuple mapping proven or marked unknown.
- [ ] Packets inside HTTP/2/TLS encrypted streams not attributed to one request without mapping.
- [ ] Two competing hypotheses, mechanisms, and falsifiable tests documented.
- [ ] Negative evidence verified for filter/time/source/sampling/retention.
- [ ] No DNS/firewall/timeout/route/MTU changes without evidence and owner.
- [ ] Logs/traces/pcaps sanitized of secrets/PII, with access and retention controls.

## 21. Common Mistakes When Correlating Observability Data

1. **Simply sorting raw timestamps from different machines.** Ignores timezones, offsets, and drift.
2. **Believing a “synchronized” clock means zero error.** Must record offset and uncertainty.
3. **Using ingest time to infer event order.** Buffered logging/collector queues can reorder events.
4. **Treating a point on `rate(...[5m])` as an event at that exact instant.** Rates apply to intervals.
5. **Averaging per-instance p95s and calling it global p95.** Percentiles do not add linearly.
6. **Putting `trace_id`/`request_id` into metric labels.** Causes cardinality explosion.
7. **Failing to check missing scrapes, resets, and deploys.** Series changes can hide errors.
8. **Seeing a missing span in a trace and concluding the service never received the request.** Could be sampling/export loss.
9. **Assuming span duration equals packet transit time.** Spans measure operation/wait per instrumentation.
10. **Summing overlapping child span durations into total response time.** Double counts parallel time.
11. **Treating traceparent as trusted user identity.** Trace context at trust boundaries must be validated.
12. **Ignoring asynchronous queues or retries.** Causal relationships are not always timestamp-sequential.
13. **Treating `trace_id` as a TCP connection ID.** One trace can span multiple connections, and one connection can carry multiple traces.
14. **Assuming same hostname means same IP.** DNS, IPv4/IPv6, proxy resolution, CDN, and TTLs change over time.
15. **Comparing client 5-tuple directly with backend 5-tuple across a full proxy.** They can be completely different.
16. **Attributing every retransmission on a shared HTTP/2 connection to one stream.** Lacks per-stream mapping.
17. **Using TCP filters for UDP-based HTTP/3/QUIC.** Misses the actual protocol.
18. **Explaining TLS trust errors using pcap alone.** JSSE/truststore/server TLS logs govern trust decisions.
19. **Assuming empty HTTP access logs mean packets never arrived at the host.** TLS/ingress can fail before the handler, or logs can drop.
20. **Treating `tcp.analysis.retransmission` as conclusive wire loss.** Heuristic depends on capture completeness.
21. **Treating tcpdump kernel drops as physical network drops.** It is only a capture-pipeline counter.
22. **Seeing “bad checksum” in pre-NIC captures and concluding the NIC corrupted packets.** Likely checksum offload.
23. **Assuming capturing on `any` sees all network namespaces/hops.** False on VMs/containers and across multiple hooks.
24. **Using a client→LB capture to rule out all LB→backend transport issues.** These are separate connections.
25. **Increasing log/trace sampling/captures indefinitely “just to have enough evidence.”** Creates overhead, log floods, and data exposure.
26. **Ignoring clock uncertainty when two events differ by 2 ms.** Order cannot be established when error exceeds the delta.
27. **Failing to preserve raw evidence and correction formulas.** If an offset is later found wrong, results cannot be reproduced.
28. **Omitting labels/method/route/instance in metric queries.** Easily mixes scopes and misattributes root cause.
29. **Concluding “no request” because packet captures are encrypted.** Requires client/server traces and termination logs.
30. **Declaring root cause from correlation without falsification tests.** Leads to guesswork configuration changes.

## 22. Summary: Four Sources, One Timeline, Multiple Confidence Levels

A solid network incident investigation workflow **never treats logs, metrics, traces, or packet captures as the “single source of truth.”** Instead, we use:

- **Logs** to understand exceptions, response codes, and request IDs at the specific component.
- **Metrics** to know scope/frequency/trends, with explicit scrape intervals and label scopes.
- **Traces** to see request flow, operation durations, and wait points, while accounting for sampling/missing instrumentation.
- **PCAP** to inspect SYN/ACK/RST, DNS, ICMP, retransmissions, and network tuples at a **specific capture point**, without guessing HTTP semantics across TLS ciphertext.

Before correlating, normalize event times to UTC, measure/estimate clock offsets and uncertainties, and preserve raw timestamps. Then link via request/trace IDs, 5-tuples, and proxy/NAT mappings, keeping temporal-only links labeled **unverified**. Only when logs, metrics, traces, and packet data converge on a single failure boundary **with matching identity, time, and scope** do we elevate a hypothesis to a firm conclusion.

**Measure of success for this lesson:** the learner can write an auditable timeline, distinguish observed facts from unknowns, formulate two hypotheses with falsifiable tests, and propose a safe next measurement rather than changing network configurations by guesswork.
