# Evaluating Sampling Limits, Collection Intervals, and Coverage

An API service reports roughly **4 seconds of TCP connection failures** during a network reroute. The monitoring dashboard scraping metrics every 60 seconds still shows near-100% availability; tracing stores only 1% of requests and captured zero error traces; load balancer logs are aggregated over multi-minute windows; a packet capture on one Pod also shows no SYN retransmissions. Can we conclude “there was no network problem at all”? **No.** Each tool observes only a subset of events, a subset of sources, a segment of the path, and a specific time window. Not seeing errors can stem from **sampling, collection lag, coverage gaps, or trigger conditions**, rather than proving errors never happened.

Conversely, a tool recording 50 TCP retransmissions does not prove 50 users were impacted; multiple retransmissions can belong to a single socket, a single network path, duplicate capture taps, or normal recovery behavior. Statistics lacking a denominator or context routinely distort both **severity** and **root cause**.

This lesson belongs to the **Observability Correlation** chapter of the `NETWORK_TROUBLESHOOTING` module. The module trains network diagnostics from symptoms/blast radius to DNS, IP, routing, TCP, TLS, and HTTP, combining measurement tools, packets, and logs instead of guessing configuration changes. This lesson focuses on **auditing the reliability of observability evidence** before using it to accept or falsify a hypothesis.

> **Conventions and safety:** All IP addresses, logs, metrics, sampling rates, latencies, and incident counts are **illustrative examples**, unless defined as mathematical formulas. Examples use `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32`. Commands/queries illustrate read or analysis patterns without guaranteeing syntax compatibility across every Prometheus, OpenTelemetry, cloud provider, kernel, or version. Read only authorized data; traces, DNS queries, IPs, URLs, and pcaps can contain sensitive information. Never turn on full captures, disable sampling, raise cluster-wide logging, or change production retention/configs merely to complete an exercise.

## 1. Learning Objectives and Four Critical Questions for Every Chart

After studying this lesson, learners can:

1. Distinguish **sampling**, **collection/scrape interval**, **aggregation window**, **ingestion delay**, **retention**, **downsampling**, and **coverage**.
2. Explain why a brief outage can be smoothed out by metrics, missed by sampled traces, or observed only indirectly by flow logs.
3. Read **counters/gauges/histograms**, understanding limits of `rate()`, `increase()`, averages, percentile aggregation, and missing data during network investigations.
4. Evaluate **log sampling, head/tail trace sampling, packet sampling, span gaps, pcap drops**, and conditions that make a sample non-representative.
5. Map coverage across **network layer, vantage point, traffic direction, IP family, tenant/namespace, protocol, time, outcome, and deployment version**.
6. Correlate DNS→IP→TCP→TLS→HTTP/gRPC alongside request IDs/trace IDs/5-tuples, accounting for **NAT, LB, connection reuse, TLS termination, and clock skew**.
7. Quantify uncertainty in sampled observations; separate **event not seen**, **insufficient permissions/missing data**, and **verified zero errors within measured scope**.
8. Design the **smallest, authorized, falsifiable** follow-up measurement without blindly expanding logs/captures.

Before drawing any conclusion from a dashboard, ask:

| Question | Good Answer Example | If Unknown |
| --- | --- | --- |
| **What is the unit of measurement?** | Request, trace, span, flow, packet, connection, host, or 1-minute metric | Never divide packet retries by requests |
| **What are the time window and resolution?** | 15s scrape, 1m rate, 5m log aggregation, 2m ingest lag | Never treat “metric point 14:05” as every-millisecond state |
| **Which population was observed?** | 2/3 AZs, IPv4 TCP/443, 1% traces, backend node A only | Never extrapolate from that sample to another AZ/IPv6/node B |
| **Who/what decides what is kept?** | Random head sample, errors-only tail, dynamic log threshold, tcpdump BPF | Never treat filtered sets as unbiased random samples |

A rigorous statement looks like:

> “During 14:00–14:05 UTC, from an IPv4 synthetic probe in region A, all 100 TCP/443 calls to frontend X succeeded; the probe ran every 3 seconds within the reported window. IPv6, other regions, gRPC streaming, and intervals between probes were not measured.”

That is worlds apart from the baseless claim: “There are no network errors.”

## 2. Seven Layers of Observability: Where Can Data Be Lost?

Investigating an HTTP timeout requires tracing the pipeline **real event → signal → instrument → collector → processor/sampler → storage/query → dashboard**. Failures can vanish at any stage.

~~~mermaid
flowchart LR
    E["Real event\nDNS/TCP/TLS/HTTP"] --> I["Telemetry source\nSDK, host, LB, firewall"]
    I --> C["Collector/agent\nbuffer and export"]
    C --> S["Filter/sampler\nhead, tail, log, flow"]
    S --> A["Storage and aggregation\nrollup, retention"]
    A --> Q["Query/dashboard\nstep, time range, timezone"]
    Q --> H["Conclusion and decision"]
    M["Missing: permissions, crash,\nnetwork/collector backpressure"] -.-> I
    M -.-> C
    M -.-> S
    M -.-> A
~~~

Example:

~~~text
14:02:10  Router drops TCP SYN for 800 ms
14:02:11  Client retries to same backend, request succeeds
14:02:15  Agent exports counters aggregated at 15 s
14:03:00  Trace 1% sample misses failing request
14:06:00  Subnet flow log reaches object storage
14:10:00  5-minute dashboard shows very low average error rate
~~~

A healthy dashboard at 14:03 **cannot refute** the event if logs lag by 3 minutes or query rollups smooth short spikes. Conversely, a delayed collector queue can make old events surface in fresh log panels: always separate **event time** from **ingest time**.

### 2.1. Core Concepts and Units

| Concept | Practical Definition | Consequence |
| --- | --- | --- |
| **Population** | Entire set of events/entities under study, e.g., 50,000 requests | Must define the denominator |
| **Sample** | Subset retained per rule, e.g., 1% of request traces | Not representative if biased by error/latency |
| **Sample unit** | Request, trace, span, packet, flow, or host | Never swap units when computing ratios |
| **Sampling probability** | Probability an individual unit is kept in a defined model | Supports statistical inference only when sampling rules fit |
| **Scrape/collection interval** | Spacing between two reads/scrapes | Events between readings may go unseen |
| **Aggregation window** | Interval over which sum/rate/average is calculated | Short spikes get diluted |
| **Ingestion delay** | Lag until data becomes queryable | Absent record “right now” ≠ event never happened |
| **Coverage** | Slice of topology/location/protocol/state instrumented | Unobserved failure domains miss domain-specific errors |
| **Retention/downsampling** | How long raw data lives and how history is rolled up | A month later, 1-second spikes may be unrecoverable |
| **Telemetry loss** | Agent drops data due to buffer, bandwidth, quota, or sink failure | Observed denominator ≠ real event population |

### 2.2. Two Ratios You Must Never Equate

- **True error rate**: failing requests in the entire population divided by total real requests.
- **Sample error rate**: **retained** failing requests divided by **retained** total requests.

They estimate the same quantity only when the **sampling design is valid** (e.g., random sampling independent of outcome with known inclusion probabilities) and data source/scope match. If a sampler favors error traces, the sample error rate is **higher** than the population rate; if it retains only “fast requests,” sample errors can approach 0 even during a real outage.

## 3. Sampling: How, From Where, and Is It Biased?

### 3.1. Common Sampling Strategies

| Method | Example | Value | Pitfalls |
| --- | --- | --- | --- |
| **Uniform random sampling** | Retain 1% of requests randomly | Supports statistical inference when mechanism is known | Very rare errors may get zero samples |
| **Deterministic hash-based** | Hash trace ID to decide retention | Consistent across services if propagation works | Skewed IDs or broken head propagation shifts sample |
| **Head-based tracing** | Decide at trace start | Cuts overhead early | Outcome/latency unknown at decision time |
| **Tail-based tracing** | Wait for outcome, prioritize slow/error traces | Captures more critical failures | Retained set has **selection bias**; needs buffers/timeouts |
| **Rate limiting / reservoir** | Keep at most N events/second | Caps cost/load | Heavy bursts retain a smaller fraction than quiet periods |
| **Adaptive sampling** | Lower sampling under high volume | Protects collector/sink | Inclusion probability varies by hour, service, tenant |
| **Log level/condition filters** | Keep only ERROR or 5xx | Focuses on problems | Lacks successful requests for denominator |
| **Packet/flow sampling** | 1 in N packets or sFlow style | Shows traffic trends | Cannot reconstruct every TCP handshake or individual flow |

**Major distinction:** sampled spans and sampled packets do not share a unit. One trace may have 20 spans retained together under head sampling, whereas span-level collector sampling may leave partial traces. A sampled packet belongs to a flow yet misses its SYN/SYN-ACK. Never cite “1%” without saying **1% of what**.

### 3.2. Probability of Missing Rare Errors

Suppose there are \(F\) failing requests in the population and each failing request is independently sampled with probability \(p\). The probability of **retaining zero failing requests** is:

\[
P(\text{zero errors observed}\mid F,p)=(1-p)^F
\]

Example \(F=20,\ p=0.01\):

\[
P(\text{miss all})=0.99^{20}\approx 0.818.
\]

**Roughly an 81.8% chance of zero error traces** despite 20 real failures, under **independent per-request 1% sampling**. This formula **does not apply verbatim** to error-biased tail sampling, per-host sampling, batches, or deterministic rules excluding an entire tenant's traffic.

### 3.3. Expected Count Does Not Guarantee Observation

With 10,000 requests and a 0.1% true error rate, there are ~10 failing requests. A 1% head sample expects \(10\times 0.01=0.1\) error traces; the probability of keeping none is roughly:

\[
0.99^{10}\approx 90.4\%.
\]

Thus “I checked our 1% traces and saw zero timeouts” never refutes customer timeout reports. Use **broader-coverage request/error counters**, reliable unsampled server logs, or a **scoped, approved diagnostic sampling policy**.

### 3.4. When Can Samples Estimate Totals?

Under constant inclusion probability \(p\) and valid independent sampling, the true event count \(N\) can be estimated by:

\[
\widehat{N}=\frac{n_{\mathrm{sample}}}{p}.
\]

For instance, 200 sampled requests at \(p=0.1\) suggests ~2,000 requests—**not an exact count**. If the sampler shifts from 10%→1% during peak hours, dividing total samples by a single \(p\) is wrong. With known per-item probabilities \(p_i\), some designs use weighted estimators \(\sum_{i\in \text{sample}}1/p_i\), though accuracy depends on **sampling mechanics, frame, independence/weighting, and goals**. With error-biased tail traces, never estimate true population error rates from raw trace counts.

## 4. Collection Intervals and Blindness to Short Spikes

### 4.1. Time Sampling Differs From Request Sampling

Metrics scraping **reads state at discrete points**. A gauge for TCP connections, queue depth, or DNS errors can spike between scrapes and return to normal before the next poll. The dashboard shows **zero trace of the peak**, even though the queue really backed up.

~~~text
Time (s):  0          15          30          45          60
Scrape:    ●-----------●-----------●-----------●-----------●
Incident:            [====]
                     17–21 s

Gauge samples:
  t=15 s: 0 queued requests
  t=30 s: 0 queued requests

Actual queue:
  t=17–21 s: 500 requests waiting
~~~

**Two zero gauge samples do not prove zero queueing between them.** If it were a cumulative **counter** incrementing by 500 without resetting, the next scrape would capture the total increase (barring resets/telemetry loss), yet **exact spike timing remains unknown**. Always distinguish metric types.

### 4.2. Dilution Across Averaging Windows

Suppose a service handles a steady **100 requests/s** for 60 seconds; a 4-second outage causes **100% of requests in those 4 seconds to fail**, while the other 56 seconds succeed:

~~~text
Total requests = 100 * 60 = 6,000
Failed requests = 100 * 4 = 400
Window error rate = 400 / 6,000 = 6.67%
Instantaneous error rate during outage = 100%
~~~

A **1-minute** error-rate chart displays ~**6.67%**, hiding the **100%** failure cliff during those 4 seconds. If traffic varies, retries occur, bursts hit, or denominators differ, 6.67% will not hold via the same formula. Dashboards showing heavily rounded **availability/percentiles** obscure short spikes even further.

### 4.3. Scrape Interval, Range Selector, and Dashboard Step Differ

- **Scrape interval:** server/agent polls metric every 15 seconds.
- **Range selector:** query computes `rate(x[5m])` over a 5-minute window.
- **Evaluation interval:** alert rule runs, e.g., every 30 seconds.
- **Dashboard step/resolution:** each plotted point spans an interval, such as 1 minute or auto-scaled by time range.
- **Storage rollup:** older raw points are downsampled per retention policy.

Changing `step=15s` on a dashboard **does not invent extra raw samples** if the exporter only scrapes every 60s. Similarly, `rate(...[5m])` does not mean “measured every 5 minutes”: it **estimates the counter increase rate over a window** from actual samples present, subject to reset and missing-sample handling.

### 4.4. Jitter, Misalignment, and Aliasing

Two systems polling on different cadences:

~~~text
Proxy metrics:     14:00:00, 14:00:15, 14:00:30, ...
Backend metrics:   14:00:07, 14:00:22, 14:00:37, ...
Packet capture:    Continuous only 14:00:12–14:00:20
Error spike:       14:00:18–14:00:19
~~~

A proxy chart catching the spike while a backend gauge misses it **does not mean proxy and backend contradict each other**. They measure different variables/locations on phase-shifted schedules. Periodic events near the scrape frequency can suffer **aliasing**, distorting apparent spike frequency/phase. Do not apply Nyquist formulas mechanically to all request logs, but respect the principle: you need **resolution fine enough relative to phenomenon duration** and the right measurement mechanism.

## 5. Counters, Gauges, Histograms, and Percentiles Carry Different Meanings

### 5.1. Counters and Gauges During a Missed Scrape

| Type | Network/App Examples | When a Scrape Is Missed |
| --- | --- | --- |
| **Counter** | `tcp_retransmits_total`, `http_requests_total`, `dns_errors_total` | If monotonic without reset, the next scrape still captures the **total increase**; timing detail is lost |
| **Gauge** | `tcp_established_connections`, `socket_recv_queue_bytes`, `pool_pending_requests` | If a spike rises and falls between scrapes, **all trace can vanish** |
| **Histogram buckets** | Request duration `_bucket` cumulative counters | Preserves distribution of **instrumented observations** per bucket, not exact per-request latency |
| **Summary quantile** | Per-instance/window `request_duration{quantile="0.99"}` | Quantiles computed at source; generally **cannot be summed/averaged** across instances for total p99 |
| **Event/log** | `TLS handshake failure at 14:02:10` | Subject to log policy, rate limits, delivery, and timestamps |

**Counters are not eternal truth:** process restarts reset counters; exporters/libraries may change label sets; scrape gaps and disappearing series alter rate/increase estimates. A flat counter can mean **zero events**, or that the process/exporter did not measure it, disabled the metric, or dropped off the target list.

### 5.2. Illustrative PromQL: Rates and Error Ratios

~~~promql
# Metric/label names are examples only; adapt to your system.
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

The query is valid only if **both numerator and denominator** share the exact same instrument, window, scope, and compatible labels. With zero requests in the window, the denominator becomes 0 or absent; never treat `NaN`/no-data as 0% error. Check underlying queries behind recording rules/relabeling and verify `status` label semantics (proxy 502 vs backend 500).

Example estimating counter increments:

~~~promql
sum(increase(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

Prometheus `increase()` handles counter resets algorithmically and **extrapolates to window edges**, so it can return fractional values even for integer request counts. **Never claim** `12.37` means literally 12.37 HTTP requests. When exact counts are required, use unsampled transactional records or counting pipelines with verified coverage/consistency.

### 5.3. Window Length Dictates What You See

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[1m]))
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
sum(rate(http_requests_total{service="checkout",status=~"5.."}[30m]))
~~~

Short windows are **more sensitive to spikes** yet noisier and sparse on samples; long windows are **smoother** yet dilute bursts. Whether `rate()` has enough points and how missing samples behave depend on scrape interval, series presence, and tool semantics. **Never pick a 1-minute window on a 60-second scrape interval and interpret every point as a reliable rate.**

### 5.4. Why Histogram p99 Still Has Limits

For a Prometheus classic cumulative histogram with consistent bucket labels, an example p99 query is:

~~~promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)
~~~

Crucial assumptions: metric uses valid **classic histogram buckets**, bucket boundaries bracket the tail accurately, instances are summed by bucket counts **without mixing units**, and all target requests were instrumented. `histogram_quantile` interpolates within buckets, so p99 is an **estimate limited by bucket resolution**; wide upper buckets introduce large errors. Native histograms use different query/aggregation forms depending on version; never blindly copy classic histogram syntax onto every metric.

**Never average AZ A's p99 and AZ B's p99 and call it global p99:** percentiles are non-additive. If one AZ handles 100× more traffic than another, an unweighted average misrepresents impact. Aggregate bucket distributions or raw observations with proper weights and scopes.

### 5.5. Metric Labels Can Hide a Failure Domain

~~~text
http_requests_total{
  service="checkout",
  availability_zone="zone-a",
  ip_family="ipv4",
  protocol="http2",
  status="200"
}
~~~

If `sum(rate(http_requests_total[5m]))` merges all `availability_zone` values, an outage hitting zone-c (1% of traffic) nearly disappears on the aggregate dashboard. Break down by **zone, source, route, IP family, and status** as instrumentation permits. However, adding arbitrary labels causes **cardinality explosion** (e.g., `user_id`, `request_id`, `src_port`), driving up costs and destabilizing monitoring. Keep high-cardinality keys in logs/traces rather than time series.

## 6. Log Sampling, Throttling, Truncation, and Transit Loss

A log line reaches an engineer only after passing through the app, formatter, stdout/file, agent, pipeline, filters, quotas, ingestion, and storage. Whenever any stage drops or filters records, **finding zero search results does not prove an event never occurred**.

### 6.1. Five Common Reasons Logs Leave No Trace

1. **Application does not log** on that code path or log level is disabled; e.g., a TCP SYN dropped before Java creates no HTTP access log.
2. **Conditional/rate-limited logging:** e.g., log only 1 in 100 identical errors or cap at 10 lines/second.
3. **Collector buffer overflow/backpressure:** container stdout, journald, Fluent Bit/Vector/OpenTelemetry Collector exporters drop records on queue saturation.
4. **Filter/redaction/truncation:** pipelines strip source IPs, drop bodies, truncate stack traces, or drop by service/tenant/namespace.
5. **Ingestion lag/retention/partition errors:** records arrive late, fall outside the query window, land in another index/region, or expired.

**Client, LB, and backend logs are not equivalent.** An LB access log may record a request the backend never saw; a Java app access log stays empty when TCP handshake/TLS terminated or dropped upstream. Conversely, a backend 500 log does not prove a network fault; check request IDs/traces and backend dependencies.

### 6.2. Rate Limiting Creates Selection Bias During Bursts

Suppose a logger keeps at most 10 errors/second. During one second, 1,000 timeouts occur, yet logs retain only 10:

~~~text
True errors in one second:              1000
Logger rate limit:                        10 lines/s
Persisted matching error log records:    10
Observed/actual ratio:                   1%
~~~

Never report “only 10 timeouts happened” from log volume. This is **rate-limit censoring**, not 1% random sampling: the 10 saved events are likely the **first 10 of that second**, unrepresentative of clients/regions/ports. To measure true error volume, use **pre-filter counters** or pipeline `dropped_log_records_total` metrics when present, rather than blindly multiplying 10 by 100.

### 6.3. Structured Log Coverage

A minimal structured event log helpful for correlating TCP/TLS/HTTP:

~~~json
{
  "timestamp": "2026-12-08T14:02:10.123+07:00",
  "service": "checkout-api",
  "instance": "checkout-b-3",
  "request_id": "req-example-17",
  "trace_id": "trace-example-17",
  "method": "GET",
  "route_template": "/orders/{id}",
  "status": 504,
  "duration_ms": 3200,
  "upstream": "inventory",
  "sampling_policy": "errors-retained"
}
~~~

This JSON is **illustrative**; systems are not required to emit a `sampling_policy` field. Never log auth tokens, raw URLs containing query PII, session cookies, or TLS keys. When requests fail before reaching the backend, client/LB `request_id` values will not appear in Java logs; inspect logs closer to the source. With retries, **one logical request** can generate multiple **attempt IDs**, causing double-counting unless denominators are defined.

### 6.4. Ingest Lag and Two Timestamp Types

~~~text
event_time:   14:02:10.123    (event at Java)
agent_time:   14:02:10.150    (collector received)
ingest_time:  14:06:45.200    (index ready to query)
query_time:   14:03:00.000    (investigator searches, finds nothing)
~~~

Searching at 14:03 and missing an event indexed at 14:06:45 is **normal under ingest lag**. Queries should distinguish **event timestamp** from **ingestion timestamp**, widen search margins, and check pipeline liveness/backlogs instead of assuming the app failed to log.

### 6.5. Missing Logs Can Result From the Outage Itself

If a network outage blocks Java agents from shipping telemetry to collectors, a “no logs” gap coinciding with the incident is **missing-not-at-random**: the failure impacted observability itself. When log shipping recovers, backlogs flush in bursts; bounded queues may drop records permanently. Check exporter retries, queue depth, drop counts, storage backpressure, and clock offsets before declaring health from empty logs.

## 7. Distributed Tracing: Head/Tail Sampling and Span Coverage

Traces model the **logical path of a request** across services, not a packet capture. For HTTP/gRPC, a trace may cover ingress, auth, DB, and downstream calls, whereas a SYN timeout **before reaching the app** may **never generate a server span**. Sampling also dictates which traces survive.

### 7.1. Head-Based Sampling

Decided at trace start, usually via parent sampling decisions or trace ID/hashes. Pros: low overhead and consistent propagation when **context propagation** works. Cons: at decision time, whether the request will **500/timeout/stall** is unknown; rare errors can be dropped completely. Upstream network devices (LB/firewall) are often uninstrumented in traces; retaining a head-sampled trace cannot recover uninstrumented hops.

### 7.2. Tail-Based Sampling

Collectors buffer spans briefly and retain traces by **error status, duration, route, or service priority**. Valuable for catching rare failures, yet:

- Stored traces **over-represent errors/slow requests**; never use trace-store percentages as population error rates.
- Collectors require sufficient **buffers, memory, and trace-affinity sharding**; spans landing on unsynchronized collectors can trigger incomplete decisions.
- Decisions occur after a **decision wait**; late-arriving spans or very long gRPC streams can be truncated.
- Traces may still be dropped under **quota/capacity** limits despite matching retention rules.
- Parent sampling flags and downstream SDK behavior affect **span creation/export**, so tail samplers cannot rescue spans that were never created.

**A retained failing trace does not prove the entire network path was recorded**, and a trace “missing a DNS span” does not prove no DNS lookup occurred; DNS may have been cached, preceded the root span, or remained uninstrumented.

### 7.3. Span Sampling and Partial Traces

~~~text
Trace T:
  [Ingress HTTP span]       ✔
      [Auth service span]   ✔
      [Inventory HTTP]      ✘   (uninstrumented service / lost context)
      [DB query]            ✔
  [Response to client]      ✔
~~~

A missing Inventory span has at least four causes: **uninstrumented service, broken context propagation, sampling/drops, or the call never happened**. Absence alone cannot distinguish them. Check server/client logs, correlation headers, downstream request metrics, app logic, and trace sampling decisions.

### 7.4. Trace Count Does Not Equal Request Count

One trace can contain:

- Multiple gRPC streams/operations or multiple attempts/retries.
- Multiple spans for a single HTTP request.
- One root span for a batch job processing thousands of records.
- Child spans dropped by sampling/filtering.

Thus `count(spans where status=ERROR)` is **not** `count(failed requests)`. To compute error budgets/SLOs, prefer metrics with well-defined **request-level denominators**; use traces to explore paths and root causes rather than substituting for counters when trace sampling is biased.

### 7.5. Exemplars and Metric→Trace Links

A histogram observation can attach an **exemplar trace ID** to jump from a metric spike to a concrete trace. Useful for finding representative samples, yet exemplars **have their own sampling/retention/label policies**; zero exemplars in a bucket does not mean zero requests. Under very low trace sampling, seeing no traces aligned with a metric spike is predictable.

## 8. Packet Capture: “Captured” Does Not Mean Every Packet Was Seen

Pcap excels near the data plane with packet-level sequences and timings, yet coverage depends on **interface, namespace, capture hook, BPF filter, snaplen, buffers, NIC/host offloads, CPU/disk resources, and start/stop timing**.

### 8.1. Four Very Different Causes of Missing Packets

| Missing Type | Example | What to Verify |
| --- | --- | --- |
| **Bypassed measurement point** | Capturing worker A while traffic hit worker B; LB proxy opened separate connection | Actual flow path, node/ENI/namespace/VLAN/interface |
| **Filter mismatch** | BPF `host 198.51.100.40` at backend behind SNAT/proxy seeing `10.0.1.15` | Original vs translated IP:port, overlay/underlay, TLS frontend/backend |
| **Dropped in capture pipeline** | `tcpdump`/kernel ring buffer overflow during 10 Gb/s burst | Tool `packets dropped by kernel`, ring size, CPU, sampler/sensor drops |
| **Capture started late** | Pcap 14:02:15–14:03:00, outage 14:02:10–14:02:12 | Start/stop times, pre-trigger ring buffers if used |

Additionally, `-s 96` saves only the **first 96 bytes**, enough for basic headers yet insufficient for full TLS records, HTTP payloads, or long encapsulations/extension headers. **Truncated captures** differ from **missing packets**; always record snaplen alongside captured vs original lengths.

### 8.2. Illustrative Linux Capture Only When Authorized

~~~bash
# On verified backend or network namespace, using narrow filter:
sudo tcpdump -ni eth0 -s 160 -c 150 \
  'tcp and host 10.0.1.15 and port 8443'

# When checking PMTUD/ICMP in the same window:
sudo tcpdump -ni eth0 -s 160 -c 200 \
  'tcp port 8443 or icmp or icmp6'
~~~

Addresses, ports, and interfaces must reflect the **verified 5-tuple**. Capture duration, data, and privileges must follow security policy. `-c` limits packets and `-s` limits captured bytes; they do not eliminate all overhead on overloaded interfaces. **Never capture all traffic for hours or enable full-payload captures** just for learning exercises.

### 8.3. Offloads, Packet Coalescing, and Duplicate Packets

- **TSO/GSO** makes host captures show oversized logical segments before the NIC splits them into wire frames.
- **GRO/LRO** coalesces multiple wire segments on receive.
- **Checksum offload** makes pre-NIC pcaps flag “incorrect” checksums on valid frames.
- **SPAN/mirroring** can drop or duplicate packets when mirror ports oversubscribe or mirror both ingress and egress of one flow.
- **NAT/encapsulation** changes 5-tuples between overlay and underlay captures; Wireshark's `tcp.stream` index **is not consistent** across files.

Never conclude **network MTU exceeded** solely because `frame.len > 1500` in a host capture with TSO/GSO enabled; verify with wire-side evidence or offload context rather than disabling production offloads as a test. If a pcap lacks one direction, Wireshark may mislabel retransmissions or spurious retransmissions; check Seq/Ack and capture completeness.

### 8.4. Capture Loss Is Not Network Packet Loss

~~~text
tcpdump:
  10000 packets captured
  13000 packets received by filter
  2500 packets dropped by kernel
~~~

`libpcap`/`tcpdump` counters **follow OS/capture-implementation semantics** and do not always obey simple arithmetic subtraction. Any `dropped by kernel` proves the **observer itself dropped data**, not that a router lost 2,500 packets. Estimating network loss requires bidirectional Seq/Ack, device counters, and independent flow evidence; when a capture drops packets, state clearly that the TCP stream cannot be fully reconstructed.

### 8.5. eBPF/Sidecar/Host Network and Instrumentation Gaps

An eBPF probe attached at socket syscalls sees `sendmsg`/`recvmsg` while bypassing lower stack/offload/native paths; a TC/XDP probe sees packets at its hook without application parsing. A service mesh sidecar terminates a separate TCP connection from the Java process. **Never call any single probe “full network visibility”**; document hook location, kernel/version, namespace, privileges, protocols, byte counters, and drop metrics. In Kubernetes, PodIP, CNI overlays, and node SNAT make host pcaps and Pod pcaps look different even when both are accurate at their vantage points.

### 8.6. Socket Queue Sampling Also Has Coverage Limits

Linux `ss -tn` shows **`Recv-Q` and `Send-Q`** for TCP sockets inside the **network namespace where the command runs**. An `ESTABLISHED` socket with high `Recv-Q` shows bytes waiting for the application to read from the kernel receive queue at snapshot time; it **does not prove network packet loss**. Equally, `Recv-Q=0` **does not prove a Java/Netty handler processed the request**, as the reader may have drained bytes into a stalled userspace queue.

~~~bash
# Read-only, inside the authorized host/container namespace:
date -u -Is
ss -tn
ss -tin '( sport = :8443 )'
~~~

`ss` is **point-in-time sampling**, preserving zero history of queue spikes between runs. Verify PID/socket ownership, proxy→backend translated tuples, TCP state, and timing; never grab `Recv-Q` from a sidecar proxy and attribute it to the JVM socket. To bridge kernel queues and packet captures, match the TCP 5-tuple, timestamp, TCP receive window/ACKs, and app reader progress. High `Send-Q` or server-side retransmissions suggest **slow send / peer not receiving**, not the server failing to read.

## 9. Cloud Flow Logs, NetFlow/IPFIX, and Sampled Network Telemetry

Cloud flow logs typically record **aggregated flow/connection metadata** at a network point over **time intervals**. They are not raw packet captures, contain no HTTP request bodies, and do not emit one record per IP packet. NetFlow/IPFIX, sFlow, and SD-WAN/firewall logs each have **distinct sampling/aggregation semantics**.

### 9.1. Illustrative Flow Log Record

~~~text
window_start = 2026-12-08T14:00:00Z
window_end   = 2026-12-08T14:01:00Z
interface    = eni-app-a
srcaddr      = 198.51.100.40
srcport      = 52510
dstaddr      = 10.20.2.80
dstport      = 443
protocol     = 6 (TCP)
packets      = 24
bytes        = 13200
action       = ACCEPT
log_status   = OK
~~~

Under this illustrative format, you can say **the logging system recorded traffic matching that flow/interval**. You cannot automatically conclude those 24 packets formed a successful TCP handshake, passed TLS validation, or returned HTTP/200; nor does `ACCEPT` guarantee no host firewall, CNI, upstream LB, or return-path drops occurred downstream.

### 9.2. Product-Specific Differences

| System | Typical Observation Model | What Must Be Verified on Live Systems |
| --- | --- | --- |
| **AWS VPC Flow Logs** | VPC/subnet/ENI-level records, aggregation windows, and record fields | Resource attachment, aggregation, log status, traffic not captured, delivery latency, captured traffic types |
| **Google Cloud VPC Flow Logs** | Flow records with configurable sampling/aggregation and metadata enrichment | Sampling rate, aggregation interval, primary/secondary ranges, scope, filter/exclusions, subnet coverage |
| **Azure VNet/NSG flow telemetry** | Flow logs / Network Watcher or product/region successor services | Active resource type, availability, format/version, sampling, collection/retention, and rules |
| **NetFlow/IPFIX** | Active/inactive flow cache exports and optional sampled flows | Cache timeouts, 5-tuple fields, sampler config, exporters, loss |
| **sFlow** | Packet sampling + interface counters | Per-interface sampling rate, byte/packet extrapolation, no full flow reconstruction |
| **Firewall traffic logs** | Session start/end, policy decision, byte counts | Log-at-start/end, missed short flows, rate limits, pre/post-NAT tuples, policy and zone |

**Never treat clouds interchangeably**: a “packets” field reflects source counting semantics specific to that product; sampling/aggregation/filters must be verified directly. Providers also evolve log products over time. In real investigations, consult documentation/APIs for the **exact flow log product and version deployed**, never substituting this summary table for vendor docs.

### 9.3. Aggregation Windows Erase Ordering and Sub-Window Timing

Two TCP connection attempts 20 seconds apart can land in the same flow interval. You cannot read `start=14:00:00, end=14:01:00` and state “SYN dropped at exactly 14:00:00.” When investigating a 3-second outage, add **client-side connect logs, finer-grained firewall counters, or bounded packet captures**.

Flow logs can also lag by **several minutes**; check time-to-available and query full windows before declaring a flow missing. Records can also be lost to sampling, delivery quotas, or unsupported paths; always log status/coverage.

### 9.4. NAT/LB Transforms 5-Tuples and Coverage

~~~text
Internet Client:
  198.51.100.40:52510 → 203.0.113.20:443

L7 proxy frontend:
  receives connection A

L7 proxy/backend:
  10.0.1.15:46320 → 10.20.2.80:8443

Backend VM:
  sees 10.0.1.15:46320 → 10.20.2.80:8443
~~~

Flow logs on the backend ENI will **not necessarily** contain the client's public IP:port. Filtering by client IP and getting 0 records can simply be the **wrong vantage point**, not missing traffic. L4 load balancers or source-preservation modes behave differently; verify LB/NAT type and **original/translated tuples**. An HTTP request ID can bridge two TCP connections via LB logs, whereas 5-tuples cannot join across a proxy's new socket.

### 9.5. Sampled Flows Are Not Session Denominators

If packet sampling is 1/1,000 and you see 10 packet samples on TCP/443, never infer “there were 10 connections” or “exactly 10,000 connections.” One large flow can contribute multiple samples while short flows have high probability of zero samples. Know the **sampling unit and probability**, export counters, flow cache settings, and pre/post-NAT traffic; infer traffic volume only when estimator and assumptions hold.

## 10. DNS, IP, Routing, TCP, TLS, HTTP: Coverage Must Be Checked Layer by Layer

A passing HTTP/200 healthcheck only proves **one transaction completed along one path**. It does not prove all IP families, DNS paths, TCP retries, TLS identities, path MTUs, or backend dependencies are healthy.

### 10.1. Layer and Signal Matrix

| Layer | Possible Events | Useful Telemetry | Common Blind Spots |
| --- | --- | --- | --- |
| **DNS** | NXDOMAIN, SERVFAIL, stale cache, split-horizon | Client resolver logs, DNS query counters, synthetic lookups | App DNS cache suppresses queries; logs cover only one recursive resolver |
| **IP/route** | Missing route, asymmetry, ECMP hash, NAT mismatch | Effective routes, forwarding/ACL counters, traceroute, packets | Configured route tables miss source-specific FIB/PBR |
| **TCP connect** | SYN retransmit, RST, handshake timeout | Client connect timers, SYN/SYN-ACK pcap, LB/firewall flow logs | Server access log does not exist when SYN drops pre-app |
| **TCP data** | Retransmission, receive zero window, PMTU | TCP Seq/Ack/window, `ss`/stack stats, ICMP PTB | Sampled packets lack sequences or capture missed one direction |
| **TLS** | SNI/cert/CA/ALPN failure, handshake stall | TLS/client logs, LB TLS metrics, handshake packet timings | TLS terminated at LB so Java logs miss client handshake |
| **HTTP/1.1/2/gRPC** | 5xx, stream deadline, upstream timeout | Access logs, request counters, traces, backend spans | Biased sampled traces; multiple HTTP/2 streams on one TCP socket |
| **Application** | Locks, GC pauses, DB pool, slow downstream | JVM/host metrics, GC logs/JFR, app spans | Healthy TCP does not prove fast handler |

**Never use telemetry from one layer to refute failures at an earlier layer.** For example, empty app-side access logs when SYNs drop before the LB are expected. Empty server logs during a client DNS failure are normal—not the server “forgetting to log.”

### 10.2. IPv4 and IPv6 Are Two Separate Populations

~~~text
Client A:
  DNS A   → 203.0.113.20
  curl -4 HTTPS/443 → success

Client B:
  DNS AAAA → 2001:db8:100::20
  curl -6 HTTPS/443 → TCP timeout

Dashboard:
  http_requests_total includes only requests reaching IPv4 backend
~~~

The backend dashboard can still read 100% success because **IPv6 SYNs never reached the application**. End-to-end assessment requires **external v6 synthetic probes**, LB IPv6/route/security logs, and return paths. If instrumentation records only the family post-LB dual-stack translation, a backend `ipv4` label hides whether the client originally used IPv4 or IPv6.

### 10.3. Same-Node, Cross-Node, AZ, and Region

In Kubernetes:

- Pod A→Pod B on the **same node** may traverse local veth/CNI without crossing the cross-node underlay overlay.
- Pod A→Pod B on **different nodes** traverses CNI tunnels/routes, hitting different MTUs or NetworkPolicies.
- Client→Service VIP routes across endpoints; healthy backends dilute failing ones unless separated by target.
- Different **node pools, zones, CNI modes, or service mesh policies** inside one cluster form distinct failure domains.

A probe in **one node/zone** does not represent the entire cluster. Align coverage with the **actually failing flow**, not just whichever probe is easiest to deploy.

### 10.4. Negative Observations Do Not All Carry Equal Weight

| “Not Seen” Where? | What You Can Say | What You Must Not Say |
| --- | --- | --- |
| No **server access log** | No record stored under server logging policy | No client TCP attempt occurred |
| No **sampled error trace** | Trace sampler retained no matching error trace | Zero failing requests occurred |
| No **flow log on ENI A** | ENI A recorded nothing matching scope/window | Traffic never entered the VPC or backend B |
| No **SYN in pcap** | Filter/hook/window did not observe SYN | Firewall definitely dropped SYN |
| No **gauge queue spike** | Polled instants were not elevated | Queue never spiked between scrapes |
| No **counter increase** | Displayed samples show no rise | System has zero errors or exporter never reset |

## 11. Time Alignment: Event Time, Monotonic Time, and Clock Skew

Network investigations compare data across hosts, proxies, cloud control planes, and JVMs. Skewed clocks can **invert event order** even on a healthy network path. A client failure at 10:00:10 UTC matches 17:00:10 in a UTC+7 server log; comparing raw strings “10:00 vs 17:00” is completely wrong.

### 11.1. Four Kinds of Time

| Type | Purpose | Pitfall |
| --- | --- | --- |
| **Event wall time** | Place events on a multi-system timeline | Timezones/NTP/clock jumps |
| **Monotonic duration** | Measure elapsed time inside one process/host | Cannot compare monotonic origins across hosts |
| **Collection/scrape time** | Know when metric/log was read | Not necessarily when the event happened |
| **Ingestion/index time** | Know when record became queryable | Can lag events by minutes |

Example:

~~~text
Client clock offset:       -150 ms vs reference
Proxy clock offset:         +30 ms
Backend clock offset:      +230 ms

Raw timestamp SYN:
  client 14:00:00.000
Raw timestamp server receive:
  backend 14:00:00.180
~~~

This does not mean the packet took 180 ms client→backend; the **clock difference is 380 ms** between client (−150 ms) and backend (+230 ms). When reliable offsets exist, calibrate them, always reporting **uncertainty** in offsets and capture timestamp sources.

### 11.2. Computing a Plausible Delay Range

~~~text
Client event timestamp: 14:00:00.000 (clock -150ms)
→ corrected:            14:00:00.150

Backend event timestamp:14:00:00.180 (clock +230ms)
→ corrected:            13:59:59.950

Corrected ordering here is paradoxical.
→ Possible mismatched packet/event, offset estimate wrong,
   different timestamp precision/measurement site, or clock changed.
~~~

This illustrative paradox shows **you must not force conclusions after applying offsets**. If corrected receive precedes send, check packet identity, NAT/proxy path, clock measurement time, capture timestamping, and log definitions; never claim negative latency. Accurate arithmetic on wrong offsets still produces wrong conclusions.

### 11.3. Time-Inspection Commands

~~~bash
# Linux host (read-only; do not adjust clocks):
date -Is
date -u -Is

# If systemd/timedatectl is present:
timedatectl status

# Inside containers, wall time usually inherits the host clock,
# yet metric/collector/exporter timestamps can still differ.
~~~

Never run `timedatectl set-time`, `chronyc makestep`, or force-sync production clocks as a test. Collect NTP status and offsets/uncertainties where permitted and include them in the timeline; if missing, state cross-host time comparison limits.

### 11.4. Retries Complicate Timelines

A client request may emit:

~~~text
14:00:00.000  attempt 1 TCP connect → timeout 500ms
14:00:00.600  attempt 2 TCP connect → reset
14:00:00.850  attempt 3 → success
14:00:01.100  overall user request completed
~~~

Backend access logs contain only **attempt 3**. Joining solely by request ID without attempt ID either misses the first two network failures or counts 3 attempts as 3 user requests. Separate **user operations, logical requests, retry attempts, TCP connections, and HTTP/2 streams** in your data.

## 12. Quantifying Uncertainty: Confidence, Denominators, and Missingness

### 12.1. Never Cite “0 Errors” Without Sample Size

Seeing **0 errors in 10 requests** differs vastly from **0 errors in 1,000,000 requests**. Under independent random sampling, seeing zero errors **does not prove** the true error rate is 0.

The “rule of three” approximation applies when observing **0 failures out of \(n\) independent, representative Bernoulli trials with equal failure probability**:

\[
p_{\mathrm{upper},95\%}\approx\frac{3}{n}
\]

For \(n=300\) successes and 0 failures, an approximate one-sided 95% upper bound on the error rate within **equivalent population and test conditions** is **1%**, not 0%. This bound **does not apply** to tail-sampled traces, strongly correlated requests, shifting traffic patterns, or a single AZ. State assumptions and test design whenever using it.

### 12.2. Two Causes for Seeing Zero Errors

Suppose \(N=100,000\) requests, actually \(F=100\) failures, and independent head sampling \(p=1\%\):

\[
P(\text{0 sampled failures})=(0.99)^{100}\approx36.6\%.
\]

**Roughly a 36.6% chance of retaining zero error traces** in that hypothetical despite 100 failures. That risk comes purely from **sampling mechanics**, before even accounting for collector drops, uninstrumented spans, or untraced regions. 1% per-**request** sampling struggles to catch small bursts; sampling every **100th packet** carries completely different semantics.

### 12.3. Missing Completely at Random vs. Missing Not at Random

| Missingness Pattern | Example | What Can Be Done? |
| --- | --- | --- |
| **MCAR (roughly independent)** | Each trace retained independently of latency/status | Statistical inference valid if selection rule and sample frame are known |
| **MAR (depends on observed attrs)** | 10% zone-a, 1% zone-b; zone recorded | Stratify/weight by zone when probabilities and denominators are known |
| **MNAR (depends on the outage itself)** | Collector disconnects during outage; slow requests dropped by buffer timeout | Cannot infer cleanly from retained data; need independent sources |

Statistical terms carry technical preconditions; this table identifies operational risks rather than claiming every telemetry stream maps neatly into one category. If an outage prevents the collector from **receiving packets/logs**, retained data is **systematically biased** toward healthy requests.

### 12.4. A Plausible-Looking Yet Wrong Division

~~~text
Window 14:00–14:05
  Sampled traces:           1,000
  Error traces:               100  (tail policy favors ERROR)
  Unsampled request counter: 50,000
  Unsampled 5xx counter:        200

Trace-store error share:    100 / 1,000 = 10%
Metric-based 5xx rate:      200 / 50,000 = 0.4%
~~~

These differing ratios **do not prove one source is broken**: traces were selectively retained by error status. Assuming valid counter coverage and no dropped observations, **0.4%** is the candidate true 5xx rate under the metric's 5xx definition, whereas **10%** merely describes the retained trace store. Check retry behavior, status semantics, instrumentation coverage, and metric labels before writing SLA reports.

### 12.5. Classifying Defensible Conclusions

| Evidence Tier | Recommended Phrasing |
| --- | --- |
| **Verified in scope** | “All 100 external probes from site A over IPv4 TCP/443 succeeded during the 5-minute window; 3s probe interval, site A coverage only.” |
| **Supported, incomplete** | “GC pauses and TCP ZeroWindow coincided, yet one node's pcap dropped 20% of frames; peer verification needed.” |
| **Not observed** | “No error traces were retained under 1% head sampling during this window.” |
| **Unavailable** | “Cloud flow logging was not enabled before the incident, so that tuple cannot be verified from this source.” |
| **Contradictory** | “Proxy 5xx rose while backend 5xx stayed flat; failures may precede backend, differ in scope, or lack backend telemetry.” |

Avoid absolute claims like “zero packet loss” from a single sample, or “connection definitely died at router X” just because traceroute hops withheld ICMP replies. Keep **claim strength bounded by sensor capability**.

## 13. Build a Coverage Matrix Before Interpreting Numbers

Sampling answers **which units in an observed set have a chance of being kept**, whereas coverage answers **which sets can be observed in the first place**. 100% logging in zone-a says nothing about zone-b if zone-b is uninstrumented. When incidents fragment along paths, **coverage** matters far more than bumping sampling from 1% to 10%.

### 13.1. Six Dimensions to Audit

| Dimension | Values to Cross-Check | Pitfall When Ignored |
| --- | --- | --- |
| **Space/vantage** | Client, DNS resolver, CDN, LB, firewall, CNI, node, backend, DB | Packets drop before backend, leaving backend logs empty |
| **Time** | Start/end, scrape interval, window, retention, ingest lag, gaps | Incident falls between scrapes or before flow logs were turned on |
| **Protocol/layer** | DNS, ICMP, IPv4/IPv6, TCP/UDP, TLS, HTTP/1.1/2/3, gRPC | TCP/443 metrics miss QUIC UDP/443 |
| **Traffic population** | Tenant, route, client network/ASN, device, AZ/region, public/private IP | In-VPC healthchecks do not measure Internet ingress |
| **Outcome/status** | Success, pre-request timeout, rejected, reset, TLS fail, 5xx, retry | App access logs miss every connect timeout prior to HTTP |
| **Collector lifecycle** | Agent version, config, restarts, instrumentation enabled, drops/backlog | Collector was down during the outage |

These dimensions form a **multi-dimensional coverage matrix**; you do not need metric labels for every combination. First state the incident's **expected observables**, then select measurements capable of falsifying hypotheses.

### 13.2. Example Matrix for an API Across Three Zones

| Source/Hop | Region/AZ | IPv4 | IPv6 | TCP | UDP/QUIC | Request Logs | Trace Coverage | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| External synthetic client | Region A | Yes | No | TCP/443 | No | Per-probe outcome | No | **Partial** |
| Internet-facing LB | Zone A+B | Yes | Yes | TCP/443 | No | Sampled access logs | No | **Partial** |
| Java Backend | Zone A | Yes | Yes on backend | TCP/8443 | No | 100% 5xx, 10% success | 1% head | **Partial** |
| Java Backend | Zone B | Yes | Unverified | TCP/8443 | No | Agent disconnected | Unknown | **Gap** |
| Cross-zone firewall/tunnel | A↔B | Flow metadata | Uncertain | Yes | Yes | Aggregated flow logs | No | **Partial** |
| Cloud DNS resolver | One VPC | Yes | Yes | DNS transport | UDP/TCP 53 | Query logs for subset only | No | **Partial** |

If **IPv6 users in Region C** hit timeouts, **no row in this table proves that path healthy**. Raising Java Zone A sampling to 100% will not fix the **Region C / IPv6 edge coverage gap**. Authorized measurements from the actual source/entry point are required.

### 13.3. Computing Time Coverage Without Equating It to Request Coverage

Suppose a probe was scheduled to observe 30 minutes, yet the collector recorded nothing for 9 minutes:

\[
\text{Time coverage}=\frac{30-9}{30}=70\%.
\]

**70% time coverage** does not mean 70% of requests were observed: traffic could have surged during those 9 blind minutes. If an outage killed the collector, the missing slice likely contains **higher error rates than normal**. Report **scheduled time, observed time, request volume coverage, and unknown intervals** separately.

### 13.4. Population-Weighted Coverage

Three AZs handle 100,000 total requests in a window: zone-a 70,000, zone-b 20,000, zone-c 10,000. Instrumentation captures request-level outcomes for **all requests in A and B**, with zero data from C.

~~~text
Covered request population = 70,000 + 20,000 = 90,000
Known total population      = 100,000
Traffic-weighted coverage   = 90%
AZ count coverage           = 2 / 3 = 66.7%
~~~

These are **two distinct percentages**. That 90% figure is valid only if per-AZ traffic totals come from an **independent, reliable source**, not the very instrumentation missing zone-c. Never infer a cluster-wide error rate from A+B when the outage could be isolated entirely in C.

### 13.5. Coverage Requirements for Negative Evidence

Strong negative claims require **visibility if the event had occurred**. For instance, to say “no TCP SYNs reached backend B,” verify: capture sat on the **exact backend B**, right interface/netns, across the full connect window, BPF used the translated tuple, zero capture drops occurred, and the target did not rotate mid-window. If any check is unconfirmed, write **“SYN not observed”** instead of “SYN did not occur.”

### 13.6. Control Plane Differs From Data Plane

Control-plane SLOs can look green while the data plane fails:

- BGP `Established`, yet prefix routes are missing from the backend's effective FIB.
- IPsec tunnel `UP`, yet ESP data or translated sources mismatch or return routes fail.
- Kubernetes Pod `Ready`, yet cross-node service mesh/NetworkPolicy drops traffic.
- DNS resolver healthy, yet clients receive split-DNS/AAAA pointing to an unexposed frontend.

Probes checking only control-plane health **do not cover** the application dataplane. Anchor every check to the **actual user flow path**.

## 14. Joining Metrics, Logs, Traces, and Packets: Conditional Joins

Typical investigation chains run **anomalous metric → source/dest log → trace dependency → packet/counter confirming where progress stopped**. No single join key spans TCP, TLS, HTTP, cloud LBs, and applications seamlessly.

### 14.1. Common Join Keys

| Source | Usable Join Keys | Limitations |
| --- | --- | --- |
| Application logs | `request_id`, `trace_id`, service/instance ID | Requests failing before the app leave no record |
| Trace spans | Trace ID, span ID, parent ID, service, timestamp | Sampling/partial spans, broken context propagation |
| LB/proxy logs | Request ID, frontend/client IP, backend target, listener | L7 proxies open new TCP connections; targets change |
| TCP capture | 5-tuple, TCP Seq/Ack, relative timings, TCP options | NAT/SNAT/LB rewrite tuples; ports reuse after close |
| Cloud flow logs | Interface ID, IP:ports, protocol, aggregation interval | No stream/request ID, coarse timestamps |
| DNS logs | FQDN, source resolver/client, response IP, query time | Cache hits emit no query; resolver source may differ from client |
| JVM/host metrics | Instance, PID/start time, node/pod, scrape time | Aggregation strips request-level identity |

**Never join solely on second-level timestamps** when thousands of concurrent connections exist. At minimum, use **source/dest context, target instance, and a reliable correlation key** or an isolated controlled probe. Across NAT/LBs, pre- and post-translation 5-tuples **are unequal**, requiring proxy/firewall mapping logs.

### 14.2. Trace Context Is Application Data, Not Native to IP Networks

W3C Trace Context usually travels in HTTP headers (`traceparent`/`tracestate`) when apps/proxies propagate them. TCP SYN packets **carry no Trace ID**; routers/firewalls typically cannot inspect HTTP request IDs inside encrypted TLS. When handshakes fail before HTTP, do not expect backend traces; rely on **client connect timers and LB/firewall/network probes**.

Never expose `traceparent`, baggage, or raw headers with customer data on public dashboards. When backends make downstream HTTP calls, **propagation** can be stripped by frameworks, sidecars, gRPC metadata, or policies; a missing child span does not prove the downstream call never happened.

### 14.3. Correlating One Request Across an L7 Proxy

~~~text
Client request: req-7
  198.51.100.40:52510 → LB 203.0.113.20:443
  TLS frontend success

LB access log:
  request_id=req-7
  target=10.20.2.80:8443
  target_status=504 (assumed LB semantics)

Backend TCP connection:
  10.0.1.15:46320 → 10.20.2.80:8443

Backend app log:
  request_id=req-7 (if propagated properly)
  downstream_timeout=inventory
~~~

If the app lacks `req-7` because LB timed out **before backend HTTP dispatch**, inspect backend sockets/captures, target logs, and proxy logs. When connections pool between LB and backend, one backend TCP socket carries **many logical requests over time**; 5-tuple matching alone is insufficient.

### 14.4. Retries Multiply Event Counts

~~~text
Logical user request: operation-42
  attempt-1 → client TCP connect timeout
  attempt-2 → LB 502
  attempt-3 → backend 200, client receives success
~~~

A client SLI may classify `operation-42` as **successful though slow**, while attempt counters record **2 errors / 3 attempts**. Never report “66.7% of users failed” from attempt counters, and never use attempt-3 backend success to dismiss client retries. State the **SLO unit**: operation, HTTP attempt, TCP connection, or gRPC stream.

### 14.5. Locating the Breakpoint via “First Divergence”

~~~mermaid
flowchart TD
    A["Client reports timeout"] --> B["DNS, route, and frontend identity"]
    B --> C{"LB/client TCP metric shows connect?"}
    C -- "No / missing coverage" --> D["Client capture/probe,\nDNS/IP/firewall"]
    C -- "Yes" --> E{"Proxy has request ID?"}
    E -- "No" --> F["TLS/HTTP parse/proxy logs,\nverify logging gap"]
    E -- "Yes" --> G{"Backend has same request ID?"}
    G -- "No" --> H["LB target/path,\npacket + backend instrumentation"]
    G -- "Yes" --> I["Trace spans + backend/JVM\nrequest/dependency timings"]
    I --> J["Correlate packets/flows,\nGC/queue counters, and clocks"]
    D --> K["Document coverage limits"]
    F --> K
    H --> K
    J --> K
    K --> L["Falsification, next safe probe,\nnever infer absence=health"]
~~~

Branches labeled “not seen” **do not automatically mean technical failure**: they could be instrumentation gaps. The decision tree requires **checking coverage before assigning root cause**.

### 14.6. Making Evidence Reproducible by Others

For every cited metric or record, document:

~~~text
Source / exporter / collector version / account / region:
Vantage point / interface / network namespace / endpoint:
Population and measurement unit:
Original/translated 5-tuple or request/trace/attempt ID:
Event time and timezone; scrape/collection time; ingest lag:
Sampling decision/rate/filter, retention and downsampling:
Aggregation window, query range, dashboard step:
Coverage dimensions and known gaps:
Dropped record/packet counters, queue backpressure:
Exact read-only query/filter and its output:
What this supports; what this cannot prove:
~~~

If actual sampling policy is unknown, write **UNKNOWN** instead of guessing “random 1%.” Across multi-layer systems, keep **evidence provenance** (who generated it, how, and its limits) right beside conclusions.

## 15. 15-Step Workflow to Audit Observability Data

1. **Define incident and conclusion unit:** service, affected clients, IP family, transport, request vs attempt, time, verbatim error code.
2. **Map actual topology:** client→DNS→LB/proxy→firewall/VPN/CNI→backend→dependency and return path; select needed vantage points.
3. **Lock population and denominator:** all requests? active sockets? packets on one interface? all zones or one tenant?
4. **Verify active metric/log/trace/pcap sources:** never infer absence of traffic where instrumentation does not exist.
5. **Audit sampling policies and units:** head/tail, random, adaptive, rate-limit, per packet/flow/request, thresholds.
6. **Audit collection timing:** scrape interval, log aggregation, decision wait, JFR/event thresholds, pcap start/end, and downsampling.
7. **Audit telemetry pipeline health:** exporter failures, collector queues/drops, ingest lag, storage quotas, sampling decisions, retention.
8. **Normalize clocks:** timezone, wall/monotonic/uptime, NTP offsets, event vs ingestion timestamps, measurement skew.
9. **Build coverage matrix:** client/zone/node, IPv4/IPv6, TCP/UDP, frontend/backend, success/error/retry, deploy versions.
10. **Verify query semantics:** counter resets, absent series, denominators, histogram buckets, dashboard steps, label aggregations.
11. **Estimate omission risk:** short errors between scrapes, rare errors in samples, unsupported paths, packet capture drops; document methods/assumptions.
12. **Join independent sources:** request/trace IDs, NAT maps, 5-tuples, TCP Seq/Ack, LB targets, instance lifecycles.
13. **Separate fact/hypothesis/unknown:** clearly observed facts, insufficient data, and falsifiable probes.
14. **Pick the smallest authorized follow-up measurement:** one synthetic probe from the failing source, targeted log query, bounded 5-tuple capture, scoped trace sample.
15. **Decide and monitor post-change:** preserve security, cost/cardinality, SLO/error budgets, per-domain error/latency; prepare rollback and document blind spots.

### 15.1. “Audit Data Quality Before Trusting” Table

| Check | PASS When | If FAIL |
| --- | --- | --- |
| **Right time** | Query spans event and ingest lag, UTC normalized | Widen margins, inspect clocks/retention |
| **Right unit** | Request vs attempt/trace/packet/flow explicitly stated | Do not compute ratios/volumes until unit is known |
| **Right scope** | IP family, region, node, policy match incident | Split dashboards by failure domain |
| **Clear sampling** | Policy/rate known and selection bias understood | Report sample observations only, not population claims |
| **Healthy source** | Collectors/exporters and queues have no abnormal drops | Telemetry gap may coincide with incident |
| **Valid query** | Counter resets, histogram buckets, empty denominators handled | Fix query/interpretation per semantics |
| **Independent corroboration** | At least one independent source confirms progression | Record uncertainty and next measurement |

### 15.2. Prioritize Targeted Information Over Bulk Log Volume

If the question is “did TCP SYN drop before backend B?”, a **bounded 5-tuple pcap at backend B** (if authorized) and firewall decision counters beat raising trace sampling across **all Java services**. If the question is “why did HTTP p99 jump with zero TCP loss?”, **handler spans/DB metrics/JVM GC** beat outer ESP captures. If failures hit IPv6 only, **one probe matching family and source network** beats scraping IPv4 faster.

## 16. Decision Tree: Did Errors Not Happen, or Were They Unseen?

~~~mermaid
flowchart TD
    A["Dashboard/log/trace shows no incident"] --> B{"Telemetry enabled at exact hop?"}
    B -- "No / unknown" --> C["GAP: blind spot in failure domain"]
    B -- "Yes" --> D{"Covered exact time window?"}
    D -- "No" --> E["Scrape gap, late capture,\nretention/ingestion delay"]
    D -- "Yes" --> F{"Could sampling/filters drop events?"}
    F -- "Yes" --> G["Check unit, p, bias,\nrate limiting, and collector loss"]
    F -- "No / verified" --> H{"Right source, family, protocol,\nnode, and actual path?"}
    H -- "No" --> I["Coverage gap:\nprobe in wrong vantage/failure domain"]
    H -- "Yes" --> J{"Query handles unit/reset,\nwindow/aggregation/missing?"}
    J -- "No" --> K["Fix query/denominator,\ndo not alter service"]
    J -- "Yes" --> L["Valid negative evidence\nwithin proven scope"]
    C --> M["Add authorized bounded\ntargeted measurement"]
    E --> M
    G --> M
    I --> M
    K --> M
    L --> N["Cross-check client/proxy/backend\nand independent falsification"]
    M --> N
~~~

**Even “no sampling” requires verification.** A metric counter can be unsampled at the exporter yet **lose samples inside a collector**; a proxy log can retain 100% of requests yet **never see traffic dropped at an upstream firewall**. Only after verifying **coverage, timestamps, instrument semantics, and queries** does absence carry meaning within that scope.

### 16.1. Four Standard Statements for Tickets

| Status | Sample Statement |
| --- | --- |
| **Positive observation** | “Client pcap shows three SYNs sent to v6 frontend with no SYN-ACK during capture 14:02:10–14:02:12, zero capture drops reported.” |
| **Bounded negative observation** | “Backend B pcap captured exact netns and 5-tuple 14:02:08–14:02:20 with zero SYNs observed; cloud firewall upstream of backend not yet checked.” |
| **Data gap** | “Node C collector lost 120s of telemetry during the spike; cannot infer whether node C erred.” |
| **Falsifiable hypothesis** | “Suspect ingress firewall blocks SYN before backend; will compare firewall decisions/counters with client→LB captures without altering SG/ACLs until rule verified.” |

### 16.2. Choosing the Next Measurement

| Current Conflict | Misleading Signal | Priority Follow-Up Measurement |
| --- | --- | --- |
| Client TCP timeout, clean app logs | 0 errors in Java backend | Client connect logs + LB SYN/flow counters |
| 1% traces show zero errors | 0 spans with ERROR | Unsampled error counters + head sampling policy |
| Proxy 502 rises, backend 5xx flat | “Healthy” backend metric | LB target logs, backend network/handler coverage |
| IPv4 probe OK, v6 users fail | Dashboard filtered to `ip_family=ipv4` | AAAA/TCPv6/ICMPv6 probe from equivalent source |
| Host pcap shows no SYN | BPF filtered client public IP | Backend NAT/LB translated tuple + netns check |
| TCP retrans spike on one host | Pcap sample has offload/capture drops | Two-sided Seq/Ack + device counters/clocks |
| Low dashboard p99, one tenant times out | Global 5m p99 | Per-tenant/zone route numerator+denominator or targeted logs |
| Cloud flow logs lack recent records | Queried during live incident | Check ingest lag, aggregation, and data availability |

## 17. Twelve Incident Cases to Practice Auditing Observability Limits

### Case A — 4-Second Outage Vanishes Inside a 60-Second Window

**Symptom:** A cohort of clients hits TCP connect timeouts for 4 seconds after a route update. Dashboards show 1-minute availability at 93–99%; on-call assumes no real outage occurred.

**Facts:** That minute saw 6,000 requests at a steady 100/s; all 400 requests in those 4 seconds failed, while the rest succeeded. The minute's error ratio is `400/6000 ≈ 6.67%`, masking **100% failure** during those 4 seconds.

**Isolation:** This is **temporal averaging**. If the dashboard relied on a 60s gauge polled before/after those 4 seconds, the spike would disappear completely; with unsampled counters and a valid denominator, total failures still register even without exact second-level timing from a 60s rollup.

**Next check:** Finer-timestamped client attempt logs, per-second counters if already collected, route change events, and flow/drop counters at the suspect hop; do not change fleet-wide scrape intervals just to analyze one incident.

### Case B — 1% Head Traces Miss Rare Failing Requests

**Symptom:** Customers supply 20 request IDs returning HTTP/503, yet querying the trace store in that window returns only successful traces.

**Facts:** Independent per-request head sampling with \(p=0.01\). Probability zero of those 20 failures appear is \(0.99^{20}\approx 81.8\%\).

**Isolation:** Absence **does not contradict** customer reports. Check trace context propagation, sampler config, exporters, and error counters. With proper permissions and scope, collect **targeted traces for an authorized test request** instead of turning tracing to 100% service-wide.

### Case C — Tail Sampler Inflates Trace Error Rate Many Times Over Reality

**Symptom:** Trace dashboard shows 12% status ERROR; gateway request counters report ~0.5% 5xx; operations accuses metrics of “hiding errors.”

**Facts:** Tail policy retains most slow/error traces while keeping few healthy traces. The trace store's denominator is **selected traces**, not all requests.

**Isolation:** Over the same window/scope, 12% in sampled traces can vastly exceed the true error rate. Inspect policy, decision wait, drop metrics, and metric labels/status definitions. Never compare **span ERROR count** directly against **HTTP 5xx request count** when traces contain multiple spans/attempts.

### Case D — Log Collector Loses Network Connectivity Right When App Fails

**Symptom:** Zone B shows ~90 seconds with zero application ERROR logs. Logs resume afterward; proxy error counters spiked during that exact empty window.

**Facts:** Collector queue backpressure and `dropped_log_records_total` rose when connectivity between nodes and log sink dropped. Some logs carry older `event_time` and post-recovery `ingest_time`.

**Isolation:** **Missing-not-at-random**: the outage itself blocked telemetry. Never report “zero 5xx for 90 seconds” from backend log storage. Inspect client/proxy metrics, collector health, and retained local app stdout logs where authorized; never flush buffers/clear queues.

### Case E — Cloud Flow Log Not Yet Available Right After TCP Timeout

**Symptom:** Customer reports TCP timeout at 14:02:10; engineer queries flow logs at 14:03, finds zero records, and concludes the security group never saw SYN.

**Facts:** Flow logging incurs aggregation/ingestion delay; records for 14:02 traffic may surface only after 14:06 depending on the pipeline.

**Isolation:** **No record yet** ≠ **flow never arrived**. Record query time, event window, resource ID, log status, filters, and latency; once available, join with client/host captures, SG/NACL verdicts, and translated tuples. Flow `ACCEPT` still never proves HTTP success.

### Case F — Packet Capture Drops Frames During Traffic Burst

**Symptom:** A 10 Gb/s pcap shows sequence gaps and Wireshark flags retransmissions; engineer reports 20% network packet loss.

**Facts:** `tcpdump`/`libpcap` reports high kernel capture drops; NIC interface counters do not rise correspondingly; pcap captured only one direction due to a narrow BPF. Host runs GRO/GSO.

**Isolation:** Never compute **network loss = pcap drop percentage**. The sensor itself lost packets alongside offloads. Use bidirectional Seq/Ack with adequate capture capacity, interface drops, and TCP kernel stats; if recapturing, get authorization and bound filters/snaplen/risk.

### Case G — Clean Backend Logs Because Only IPv6 SYNs Drop at the Edge

**Symptom:** Client `curl -4` succeeds; `curl -6` hits connect timeout. Backend request metrics show 100% success and zero 5xx.

**Facts:** Backend sees only connections forwarded by the LB; edge IPv6 firewall policy may drop SYNs prior to L7. Dashboard carries backend label `ip_family=ipv4` despite a dual-stack frontend.

**Isolation:** **Coverage gap by IP family and edge hop**. Test from an authorized IPv6 client, inspect DNS AAAA / public v6 frontend, inbound rules/return path/ICMPv6; never cite backend success rate as proof IPv6 is healthy.

### Case H — One Retried Request Counts as Three Failure Events

**Symptom:** Dashboard attempt error rate jumps 60%; users report only ~2% of operations failed.

**Facts:** SDK retries connect timeout, hits proxy 502, then gets backend 200. Attempt logs record two failures and one success for a single operation. A user operation can succeed yet run slow.

**Isolation:** **Mismatched denominators**: attempt count ≠ user operation count. Separate operation ID/attempt ID, per-attempt TCP paths, retry budgets, and resulting user latency. Never claim 2/3 of users failed from 2/3 failing attempts.

### Case I — New Kubernetes Pods Lose Partial Telemetry Coverage

**Symptom:** After a rolling deployment, the service observability dashboard shows HTTP requests plummeting even though LB traffic stays steady. New Pods lack metrics.

**Facts:** Instrumentation labels or scrape discovery match old release Pod labels/ports rather than the new release; agents may lack RBAC/target selectors or the metrics endpoint moved.

**Isolation:** **Sample frame / target discovery changed**, not falling app traffic. Inspect `up`/target discovery, Pod UID/start time, selected labels, exporter errors, and LB counters; never roll back deployments just to turn a metric green without checking real service traffic.

### Case J — Large-Body Requests Time Out While 60s Average Throughput Looks Fine

**Symptom:** 4 MiB uploads over VPN hang frequently while small requests pass. Average 1-minute Mbps throughput looks steady; error logs show occasional HTTP 504s.

**Facts:** 1-minute average throughput hides PMTU/fragmentation drops affecting large packets/flows. HTTP 504s can stem from app processing or TCP retransmissions; sampled traces may omit failing uploads.

**Isolation:** Stratify by **request size, path, VPN/MTU, and transport**. Check TCP Seq/Ack, ICMP Fragmentation Needed/IPv6 PTB, MSS, proxy buffering, and app handler traces. Never tweak MTU or timeouts solely from large-body correlation.

### Case K — Global p99 Looks Great While Zone-C Suffers Catastrophic Tail Latency

**Symptom:** Global HTTP p99 stays 180 ms; zone-c users report 10-second p99. Zone-c is just 0.5% of total traffic and recently switched routes.

**Facts:** Global p99 remains within healthy traffic because **all of zone-c represents only 0.5% of the population**. Selecting the 99th percentile overall means the **slowest 0.5%** may not shift p99 if the bulk of requests are fast (exact shape depends on the distribution).

**Isolation:** Inspect **per-zone/path p95/p99**, denominators, and request/attempt details. Never average per-zone p99s for global p99; aggregate histogram buckets or raw request observations with proper coverage.

### Case L — Skewed Backend Clock Causes False Timeline Contradiction

**Symptom:** Backend access logs stamp arrival **before** the client's TCP SYN in pcap; investigator suspects load-balancer replay or corrupted network logging.

**Facts:** Backend host clock runs 400 ms fast while client clock runs 100 ms slow; `event_time` and collector `ingest_time` were also mixed in the query.

**Isolation:** Normalize timezones/clock offsets and confirm identical requests/TCP tuples. Never subtract raw multi-host timestamps for one-way latency. When clocks lack reliability, rely on **single-host monotonic durations**, Seq/Ack ordering, and provenance-backed trace spans; flag uncertainty instead of inventing root causes.

### Summary of Real-World Cases

| Case | “Unseen” or Distorted Phenomenon | Primary Limitation Type |
| --- | --- | --- |
| A | Short spike diluted into low average | Aggregation / temporal resolution |
| B | Failing trace missed by 1% head sampling | Random omission |
| C | Retained traces over-represent errors | Selection bias / tail sampling |
| D | Logs vanish when collector network drops | MNAR / telemetry pipeline gap |
| E | Flow logs arrive after query time | Ingestion lag / flow aggregation |
| F | Pcap drops packets, blamed on network loss | Sensor drops / offloads |
| G | IPv6 edge SYNs never reach backend logs | Spatial / protocol coverage |
| H | User operations vs TCP/HTTP attempts | Unit / denominator mismatch |
| I | New release missed by exporter discovery | Lifecycle / target coverage |
| J | Large requests fail despite steady avg Mbps | Missing size / PMTU dimension |
| K | Small zone-c hidden behind global p99 | Population-weighted aggregation |
| L | Clock skew inverts event order | Time normalization / provenance |

## 18. Read-Only Practice Exercise: Auditing a “Zero-Error” Dashboard

**Hypothetical lab context:** API `checkout` runs three replicas across two AZs. Proxy reports 60 TCP connect timeouts during 14:02:10–14:02:14 UTC. Prometheus scrapes every 30 s, dashboard plots a 5-minute rate; trace store retains 1% head traces; LB flow logs arrive several minutes late; packet capture exists only on backend A. You may not modify production configs or turn on full captures.

The goal is not forcing sources to agree, but clarifying **population, coverage, sampling, resolution, and observation points**, then choosing the single most clarifying measurement.

### 18.1. Step 1 — Write the Observation Contract

~~~text
Incident: client TCP connect timeout
Population to check: 60 failed connection attempts (per proxy)
Vantage: client source region R, LB frontend v4/v6, backend A/B/C
Interval: 14:02:08–14:02:20 UTC (widened for clock uncertainty)
Transport: TCP/443 client→LB, TCP/8443 LB→backend
Trace sampling: head 1% eligible requests
Metric scrape: 30s; dashboard rate window 5m
Flow log: aggregation 1m, unknown ingest delay
Packet capture: only backend A, unknown drops and NAT tuple
~~~

Backend A's pcap cannot rule out failures on backends B/C; sampled server traces typically **exclude connect timeouts occurring before a root span starts**. Check connection attempts and target selection for the actual scope.

### 18.2. Step 2 — Inspect Prometheus Target Health

~~~promql
# Managed targets whose scrapes fail may show up=0.
up{job="checkout"}

# Was a known instance missing across the entire window?
absent_over_time(up{job="checkout",instance="checkout-b:9090"}[10m])

# Counts samples of a time series, NOT HTTP requests.
count_over_time(http_requests_total{service="checkout"}[10m])
~~~

Not seeing `up=0` does not mean all Pods were scraped: targets dropped from service discovery may **lack an `up` series altogether**. `absent_over_time` helps for known instances, though Pod rollouts change instance labels, requiring independent inventory/expected target lists. Queries differ in label matching and semantics; check exact exporter/Prometheus configs.

### 18.3. Step 3 — Compare Rate Windows

~~~promql
# 1 minute: more sensitive to spikes if enough raw samples exist.
sum by (availability_zone) (
  rate(http_requests_total{service="checkout",status=~"5.."}[1m])
)

# 5 minutes: smoother yet dilutes bursts.
sum by (availability_zone) (
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)

# Denominator matching same AZ and same window:
sum by (availability_zone) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Compare only if the exporter truly carries **`status`, `availability_zone` labels**, has no missing series, and has enough samples in the window. With 30s scrapes, a 1-minute range holds very few points; resets/missing scrapes add noise. Notably, TCP connect timeouts **before reaching HTTP** may not increment backend `http_requests_total`; inspect proxy/client connect-failure counters.

### 18.4. Step 4 — Inspect Histograms and Observation Counts

~~~promql
# Classic histogram p99 by AZ, if bucket schema is valid:
histogram_quantile(
  0.99,
  sum by (availability_zone, le) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[5m])
  )
)

# Request observations in the same scope to check sample count:
sum by (availability_zone) (
  increase(http_request_duration_seconds_count{service="checkout"}[5m])
)
~~~

A p99 in an AZ with **very small `n`** or overly wide buckets easily misleads. Histograms of **completed HTTP requests** may exclude TCP connect timeouts that never entered HTTP. Never compare backend p99 with client p99 if their timers start/stop at different points.

### 18.5. Step 5 — Compare Log Event Time and Ingest Time

The SQL below is **pseudocode on an illustrative schema**, not guaranteed to run verbatim on every log store:

~~~sql
SELECT
  service,
  availability_zone,
  COUNT(*) AS retained_records,
  MIN(event_time) AS earliest_event,
  MAX(event_time) AS latest_event,
  MAX(ingest_time - event_time) AS max_ingest_lag
FROM observability_logs
WHERE event_time >= TIMESTAMP '2026-12-08 14:02:00'
  AND event_time <  TIMESTAMP '2026-12-08 14:03:00'
GROUP BY service, availability_zone;
~~~

`COUNT(*)` counts **retained logs**, not real request volume. If timestamps come from different clocks, `ingest_time - event_time` reflects skew too; never blame collector networks for every lag before checking timezones/clocks.

### 18.6. Step 6 — Audit Tracing Sampling Policy and Missing Spans

~~~text
Head or tail sampler, service-specific sampling fraction?
Are failed TCP connects instrumented at client side?
Root span begins before or after DNS/TCP/TLS?
Parent sampled flags/trace context propagation?
Collector dropped spans, decision wait, late-span behavior?
Logical request ID vs each retry attempt ID?
~~~

If 60 **independent** failed attempts undergo 1% head sampling and are **all eligible** to start traces, the probability of retaining zero failed attempts is:

\[
(0.99)^{60}\approx54.7\%.
\]

Yet if TCP timeouts occur **before instrumentation creates a root span**, the eligible rate is **0 by design**; applying the 1% random formula to explain missing traces is invalid.

### 18.7. Step 7 — Inspect Pcap Point, Filter, and Drops

On an authorized backend:

~~~bash
# Check socket state inside the right network namespace:
date -u -Is
ss -tn
ss -lnt

# Only when authorized to capture on the exact interface:
sudo tcpdump -ni eth0 -s 160 -c 120 \
  'tcp and host 10.0.1.15 and port 8443'
~~~

Never use client public IP in backend BPF filters when a proxy opens a new TCP connection. `ss` retains no packet history, and pcap covers only one window/interface and can suffer drops. If backend A was not the target of the failed attempts, capturing on A proves nothing about whether failures existed.

### 18.8. Step 8 — Inspect Cloud Flow Logs Once Available

~~~text
Exact frontend/subnet/ENI/NIC and cloud region:
Log product/version, resource coverage and permissions:
Direction and translated 5-tuple:
Aggregation window start/end:
Sampling/filters and log status:
Actual first available/ingest time:
Packet/byte count semantics:
Firewall rule, route and return path evidence:
~~~

`ACCEPT` is only the logging source's verdict/observation, not a guarantee TCP/HTTP completed; a `REJECT` must match exact direction/tuple/policy. If flow logging was not enabled **before** the incident, enabling it afterward cannot reconstruct past flows.

### 18.9. Step 9 — Cross-Check With External Active Probes

~~~text
Probe source region / public egress IP / network:
DNS A/AAAA and client actual selected family:
TCP/443 connect, TLS SNI/CA verification, HTTP path/body:
Probe cadence (3s), jitter, timeout and missed executions:
Destination LB/frontend/backend selection:
Retries, attempt vs logical request semantics:
Result timestamps, clock sync and retention:
~~~

A passing TCP probe does not prove TLS/HTTP passes; HTTP 200 on `/health` may skip dependencies or large payloads. In-VPC probes can take different paths than external users; use an **authorized equivalent source**. Never port-scan or flood traffic in the name of testing.

### 18.10. Step 10 — Write a Falsifiable Conclusion

> “During 14:02:10–14:02:14 UTC, the proxy connection-error counter (unsampled per verified config) increased by 60 attempts on the v4 frontend. Backend request metrics showed no matching error spike because failures occurred prior to HTTP dispatch. The 1% head-sampled trace store kept zero failed attempts, which does not refute the proxy counter. Backend A's pcap lacks coverage without knowing which target the failed attempts hit. Next step: inspect LB/firewall decision logs or run a targeted external test along the exact client path; current evidence cannot blame a router or the JVM.”

This conclusion states facts, explains why sources appear to disagree, and picks the next measurement without jumping to 100% fleet tracing or guessed route edits.

## 19. Self-Assessment Exercises With Worked Solutions and Calculations

### Exercise A — A Short Outage Averaged Away

**Prompt:** A service receives exactly 50 requests/s for 120 seconds. A 6-second outage causes 100% of requests in that window to fail, while all other requests succeed. Compute the 120s window error rate and the instantaneous error rate during the outage.

**Solution:**

~~~text
Total requests        = 50 * 120 = 6,000
Failed requests       = 50 * 6   =   300
120-second error rate = 300 / 6,000 = 5%
During 6-second outage: error rate = 100%
~~~

A 2-minute dashboard showing **5%** does not refute a **100%** 6-second outage. Key assumptions are **uniform traffic** and zero retries/queueing altering the denominator; under non-uniform traffic, use actual request counts.

### Exercise B — Gauge Misses a Spike Between Two Scrapes

**Prompt:** Gauge `pending_requests` scraped at 14:00:00, 14:00:30, and 14:01:00 reads 0 each time. The actual queue hit 1,000 requests from 14:00:10–14:00:14 before returning to 0. Can you conclude peak pending was 0 from the samples?

**Solution:** **No.** Discrete measurements missed the 4-second queue spike. Gauges do not accumulate past occurrences. A **counter** tracking total queued requests or a source-computed **histogram/max-in-period** would retain evidence after the spike. Never change dashboard step from 30s to 1s expecting to reconstruct spikes when real scraping runs only every 30s.

### Exercise C — Probability of Missing 20 Errors Under 1% Head Sampling

**Prompt:** Within one population, 20 requests fail. An independent sampler retains each request with 1% probability regardless of status. Compute the probability zero failures are kept.

**Solution:**

\[
P_0=(1-0.01)^{20}=0.99^{20}\approx0.818.
\]

Roughly **81.8%**. Seeing zero error traces is quite likely **even though errors occurred**. This calculation **does not apply** if the sampler prioritizes ERRORs (tail sampling) or failing requests never generate spans.

### Exercise D — 100 Errors Yet 1% Tracing Can Still Stay Empty

**Prompt:** 100 eligible independent errors sampled at \(p=0.01\). Probability of missing all? Expected retained error traces?

**Solution:**

\[
E[N_{\mathrm{kept}}]=100\times0.01=1.
\]

\[
P_0=0.99^{100}\approx0.366.
\]

**Expected value is 1 error trace**, yet there remains a **~36.6% chance of seeing zero error traces**. “Expected value” is not a guarantee an event will appear.

### Exercise E — Tail-Sampled Error Share Is Not an SLO

**Prompt:** A tail sampler keeps 90 failed traces and 910 success traces, so the tracing dashboard reads 9% ERROR. A request counter with verified coverage counts 200,000 requests in the same scope, with 1,000 returning 5xx. Which rate is valid for the 5xx SLI?

**Solution:**

~~~text
Trace retained error share = 90 / 1,000 = 9%
Counter HTTP 5xx share     = 1,000 / 200,000 = 0.5%
~~~

**0.5%** is the 5xx rate from the **request counter** assuming full instrumentation coverage, matching denominator/status definitions, and no retry double-counting. **9%** describes the distribution of traces **selected by tail policy**, not the error rate across all requests.

### Exercise F — Computing Three-Zone Coverage

**Prompt:** Zone A handles 50,000 requests, zone B 30,000, zone C 20,000. Full request-outcome instrumentation works in A+B, while C lost metrics. What % of traffic is in instrumented zones? What % of AZs are instrumented?

**Solution:**

~~~text
Known traffic total: 50,000 + 30,000 + 20,000 = 100,000
Instrumented traffic:       50,000 + 30,000 = 80,000
Traffic-weighted coverage = 80%
AZ-count coverage         = 2 / 3 ≈ 66.7%
~~~

These are distinct percentages; **never** extrapolate system-wide error rates from A+B when failures concentrate in C. Zone C's request total must come from a source **independent of the lost telemetry** for the 80% figure to be valid.

### Exercise G — Negative Data and the Rule of Three

**Prompt:** A synthetic probe from one client network runs 500 independent connections, all succeeding with equal failure probability. Apply the rule-of-three approximation for a 95% upper bound on the failure rate under equivalent conditions.

**Solution:**

\[
p_{\mathrm{upper}}\approx\frac{3}{500}=0.006=0.6\%.
\]

Even under independent Bernoulli assumptions, you cannot claim “error rate = 0% for sure.” **0.6%** is an **approximate one-sided 95% upper bound** for equivalent measurement conditions, **not covering other networks/regions**. If the 500 probes ran sequentially over one reused connection/path with correlation, the rule of three does not hold cleanly.

### Exercise H — Is 2% Sampling Instead of 1% Enough to Catch an Incident?

**Prompt:** 30 eligible failing requests under independent head sampling with \(p=0.02\). Compute the probability of catching zero failing requests.

**Solution:**

\[
P_0=(1-0.02)^{30}=0.98^{30}\approx0.545.
\]

Roughly **54.5%**, still far too high to use absent sampled traces to refute error reports. Confirmation requires broader-coverage sources or valid **targeted samples**; raising sampling rates ad-hoc can impact cost/load.

### Exercise I — Flow Log `ACCEPT` When Server Has No Listener

**Prompt:** Backend subnet cloud flow logs record TCP `ACCEPT` for client→server port 443 in a 1-minute window; client reports connect timeout. Backend `ss -lnt` shows no TCP/443 listener. Is the conclusion “network is healthy because flow ACCEPTED” correct?

**Solution:** **No.** `ACCEPT` only means traffic was logged/permitted at the flow log's layer and vantage point, not that a server listener exists. If SYN hits a Linux host with no listener, it may return RST or behave per host firewall; client timeouts can still occur due to packets/return paths elsewhere or logs matching a different attempt. Inspect host captures, route/policy/port mappings, server listeners, and exact tuples/times. Do not edit firewalls when the app may simply be listening on the wrong port.

### Exercise J — Does a Capture With Gaps Prove 30% Network Loss?

**Prompt:** Pcap captures 7,000 packets and the tool reports 3,000 capture drops per platform semantics. Someone calculates 3,000/(7,000+3,000) = 30% and calls it network packet loss. How must this be corrected?

**Solution:** That 30% figure—even if the formula applied—reflects only **observation loss inside the sensor/capture pipeline**, not 30% of packets lost on the wire; furthermore, `received by filter`/`dropped by kernel` counters may not follow that simple denominator depending on OS/`libpcap`. Measuring network loss requires two-sided Seq/Ack, NIC/router counters, and capture completeness, never conflating diagnostic data loss with application traffic loss.

### Exercise K — Finding the Right Telemetry for DNS and TLS

**Prompt:** Internal resolver DNS query logs lack any record for an external client hitting HTTPS timeouts. The client uses an OS DNS cache, the LB terminates TLS, and the Java backend has no handshake logs. Select follow-up sources and explain why current logs are empty.

**Solution:** The client may be using **cached A/AAAA** so the resolver saw no new query, or using another resolver outside log coverage. TLS handshakes terminate **at the LB**, not the Java backend, so empty Java TLS logs are expected. Inspect client DNS answers/cache/proxy settings, external resolver/paths if needed, LB frontend/TLS logs, and client TCP connect data, recording each vantage point. Never turn on full-payload pcaps or flush live DNS caches just to force logs.

### Exercise L — Comparing Percentiles Across Two Zones

**Prompt:** Zone-a handles 99,500 requests under 200 ms. Zone-c handles 500 requests and **every single one takes 8 seconds**. All latencies are fully measured in the same interval. Must global p99 equal 8 seconds?

**Solution:** **No.** Out of 100,000 total requests, 500 slow requests are **0.5% of the population**. Global p99 is the threshold not exceeded by ~99% of observations; because **99.5% of requests** sit in zone-a under 200 ms, global p99 falls within the fast part (**not necessarily exactly 200 ms**), while zone-c's p99 is ~8 s. Seeing the failing zone requires **per-zone SLIs or tail-focused metrics** with per-zone denominators. Never compute global p99 by averaging two zones' p99s.

### Exercise M — Event Time, Ingest Time, and Clock Offset

**Prompt:** A proxy log event occurs at 14:02:10.000 UTC, yet appears in log search only at 14:07:00.000. The matching backend event carries timestamp 14:02:10.200 UTC, and the backend host is known to run 500 ms fast. Can you state the backend received the packet 200 ms after the proxy?

**Solution:** **No.** The proxy log appeared late due to **ingestion/indexing lag** of ~4m 50s (assuming matching clocks for those two stamps), not a 4-minute network flight. Since the backend clock runs 500 ms fast, its calibrated timestamp is roughly **14:02:09.700**, **before** the proxy event at 14:02:10.000; inverted ordering signals **unmatched events, wrong clock offsets, or different timestamp semantics**, not negative network latency. Check packet IDs/tuples, offset uncertainty, and event-creation points.

### Exercise N — Retries Skew Error Budgets

**Prompt:** 100 user operations, each calling an HTTP client with up to three attempts. 10 operations retry: 8 succeed on attempt two, 2 fail all three attempts. The remaining operations succeed on the first attempt. Compute total attempts and failed-operation rate, assuming each unsuccessful attempt increments a failure counter.

**Solution:**

~~~text
90 operations succeed on first attempt: 90 attempts, 0 failures
8 operations fail first, succeed second: 16 attempts, 8 failed attempts
2 operations fail all three attempts:   6 attempts, 6 failed attempts

Total attempts = 90 + 16 + 6 = 112
Failed attempts = 8 + 6 = 14
Attempt-level failure rate = 14/112 = 12.5%
Failed user operations = 2 of 100 = 2%
~~~

Both **12.5% failed attempts** and **2% failed operations** can be true while answering **two different questions**. Use the exact SLO unit and avoid double-counting user impact. If the client logs only final results, retry failures vanish; if the backend counts only successful attempts, client errors disappear.

## 20. Evidence Audit Template and Conclusion Principles

### 20.1. Reproducible Incident Audit Form

Complete this template before blaming DNS, firewalls, routes, VPNs, TCP, TLS, proxies, JVMs, or a specific service. No separate file is needed: place the contents inside an organization-approved incident ticket.

~~~text
Incident ID, owner, severity, timestamp + timezone:
Verbatim client symptom, route/method, HTTP/gRPC code:
Client source/network/region/ASN, IP family, DNS resolver/answer:
Actual topology: DNS → LB/proxy → firewall/NAT/VPN/CNI → backend:
Destination public/private IP, port/protocol, source IP/port:
Pre/post-NAT 5-tuples; TCP socket/HTTP2 stream/request ID:
Population and SLO unit: operation/request/attempt/flow/packet:
Incident start/end times and known accuracy:
Metric source (exporter/collector/storage), cloud account/namespace:
Metric type: counter/gauge/histogram/summary and unit:
Metric labels, denominator/numerator, target inventory/coverage:
Scrape interval, rule evaluation, query range, and dashboard step:
Rollup/downsampling, raw retention, series gaps/restarts:
Log source, filters/rate limits, event_time vs ingest_time:
Log collector queue/backpressure/dropped records/ingest delay:
Trace source, head/tail sampler, inclusion probability/decision rule:
Span coverage, propagation gaps, trace/attempt ID, missing spans:
Network flow log source, resource/interface/aggregation interval:
Flow log sampling/filters, action/status/delivery latency:
Packet capture interface/netns/VLAN, BPF, snaplen, start/end:
Packet capture drops/offload/mirroring/one- vs two-sided coverage:
Clock sync/timezone/wall vs monotonic offset and uncertainty:
Coverage matrix: zone/node/tenant/client source/IP family/protocol:
Coverage matrix: DNS/TCP/TLS/HTTP/UDP/ICMP, inbound/return path:
Which telemetry is disabled? Where do read permissions lack?
Sampling unit/rate/bias; MAR/MNAR missingness where known:
Positive/negative evidence, source, and timestamp for each claim:
Conflicting evidence and reasons (units/scopes/time windows):
What is proven; what is unknown; testable hypotheses:
Smallest authorized follow-up measurement, cost/privacy/overhead:
Proposed change and owner/approval, blast radius, and rollback:
Post-change: SLIs over exact population, p95/p99, error budgets:
Remaining counter-evidence, acceptance criteria, security/PII controls:
~~~

### 20.2. Per-Source Confidence Table

Instead of a vague “has logs” label, record the **verified measurement level**. The table below is a template, not a default rating for every tool.

| Source | Positive Observation | Negative Observation | Limitations to Record |
| --- | --- | --- | --- |
| Client connect timer | Real client attempt timed out | An attempt succeeded | Does not represent all clients/ISPs; retry/timeout semantics |
| Proxy HTTP access log | Proxy logged an HTTP request | No matching log found | Connect may fail pre-HTTP; log filters/latency |
| Backend metric counter | Counter rose in interval | Counter flat in available samples | Missing targets, counter resets, status labels, pre-HTTP failures |
| Sampled trace | One request path with specific spans | No trace found | Selection bias, missing spans, sampling probability |
| Cloud flow log | Traffic/decision logged at resource | No record after window | Aggregation, sampling, delivery lag, wrong ENI/NIC |
| One-sided pcap | Packets/flags captured at hook | No packet in filter/time scope | BPF/NAT, drops, offloads, interface, capture direction |
| Two-sided pcap | Seq/Ack and path progression matched | Missing on one side | Clock alignment, SPAN drops, NAT/encapsulation |
| Synthetic probe | Path/protocol from vantage works or fails | Probe succeeded | Cadence, coverage, test payload, route, retries |

**Truly independent sources do not always exist.** Counters and logs emitted by the same exporter process can fail together upon process restart; calling them “two independent confirmations” is overconfident. Evidence grows stronger when backed by sources across **multiple hops and distinct collection mechanisms** with valid timestamps and 5-tuples.

### 20.3. Rules for Grading Claim Strength

A defensible conclusion typically has four parts:

1. **Fact:** “TCP SYN from client X was observed at firewall A at time T; firewall A logged a drop under rule R for that exact tuple.”
2. **Scope:** “Checked IPv4/TCP/443 only, source X, destination Y, VPN path 1, window T ± clock uncertainty.”
3. **Limit:** “No pcap past the firewall; 1-minute flow-log aggregation; 1% trace sampling does not cover connect timeouts.”
4. **Next test:** “Verify effective rules/return path and run one small approved external probe before and after change.”

Never tag **“root cause confirmed”** from mere temporal overlap when measurement sources lack coverage. “Supported hypothesis” is still valuable: it directs the next discriminating test, not a license to change firewalls by guesswork.

### 20.4. Complete Incident Cross-Reference Table

| Illustrative Timestamp | Source | Measurement | Valid Conclusion |
| --- | --- | --- | --- |
| **14:02:10–14:02:14 UTC** | Client connect logs | 60 TCP/443 IPv6 attempt timeouts | Client-side TCP failures within exact scope |
| **14:02:15 UTC** | Backend HTTP counter | Zero 5xx increase | Does not rule out pre-HTTP TCP failures |
| **14:03:00 UTC** | 1% head-sampled tracing | Zero error traces | Consistent with sampling/pre-root-span gaps |
| **14:04:00 UTC** | Backend A pcap | No SYN matching BPF | Unverified whether LB chose A or B; coverage limit |
| **14:06:00 UTC** | Cloud flow logs | Matching v6 client record appears post-ingest | Check exact frontend resource and action |
| **14:07:00 UTC** | LB/firewall decision logs | Deny rule for v6 source CIDR matches failing tuple | Edge evidence; rule owner must verify intended access |
| **Post-approval** | External client + LB metrics | TCPv6/HTTPS succeeds for authorized source | Must verify unauthorized sources remain blocked by policy |

Timelines are **simulated**, not guaranteeing exact real-world cloud log latencies. One root cause may be **intentional denial** of an unallowlisted source; never open IPv6 `::/0` just to make a probe pass. Having telemetry never replaces checking the **access contract**.

### 20.5. Checklist Before Declaring an Incident Resolved

- **Measured scope:** covers the exact client network/tenant, IP family, protocol, route, backend, or failure domain that failed—not just a convenient healthcheck.
- **Right denominator:** user operations, HTTP attempts, TCP connections, or UDP datagrams clearly defined and separated; never sum retries into users.
- **Telemetry integrity:** sampling policy, log drops/queues, scrape intervals, time ranges, retention, ingest lag, and target coverage verified.
- **Multi-hop evidence:** request/response or packet progression observed at exact interfaces/tunnels/frontends/backends, accounting for NAT and source preservation.
- **Controlled negative observations:** every “not seen” cites BPF, window, sample probability, counters, and unknowns—never interpreted unconditionally.
- **Post-fix SLO/latency:** checked by zone, client class, and IPv4/IPv6 where relevant—not just global averages/p99.
- **Cost and security:** never leave 100% tracing, full pcaps, PII logs, high-cardinality labels, or disabled rate limits running without approval and rollback.
- **Residual risk:** missing data intervals and unsupported protocols communicated to decision makers; monitoring rules have owners and documented limits.

### 20.6. Summary: Audit the Data Before Judging the Network

**Seeing zero errors in data does not mean the network had zero errors.** A sampled trace may skip failing requests; a gauge can miss spikes between scrapes; a log collector can disconnect during the outage; pcaps can drop frames at the sensor; flow logs can lag behind ingestion; a backend may miss DNS/TCP/TLS failures occurring before HTTP reaches the app.

**Sampling, timing, and coverage are three independent questions.** Sampling asks **which events have a chance to be kept**, collection/aggregation intervals ask **when and at what resolution**, and coverage asks **which clients, IP families, protocols, sites, nodes, and hops are measured**. Combine these with **units/denominators, retry semantics, clock alignment, pipeline loss, and query behavior** so conclusions remain reproducible.

In **NETWORK_TROUBLESHOOTING**, sound diagnostic practice flows from **defining symptoms and population → inspecting topology/vantage points → auditing sampling/intervals/coverage → checking exporters/collectors/drops/clocks/retention → joining metrics/logs/traces/pcaps with valid keys → separating facts from missing evidence → choosing the smallest falsifiable test → applying approved changes → re-measuring the exact SLO/failure domain**. Without sufficient coverage and properly aligned evidence, **never declare the system healthy, never blame a specific router or app, and never alter routes, firewalls, DNS, or fleet-wide sampling by guesswork**.
