# Evaluating Latency Distributions and Tail Latency

An API system has an average response time of only 120 ms, yet users still complain that operations occasionally take 3–5 seconds. The dashboard shows only a nearly flat average line, so operations concludes "the network is fine". Upon closer inspection, 99% of requests finish quickly while a small group hits retransmissions, proxy queues, or backend database waits. **Average latency cannot represent the entire experience**, especially when slow cases in the tail (*tail latency*) drive timeouts, retries, and service quality.

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module. The goal is to evaluate **latency distributions**, identify slow requests at high percentiles, distinguish network latency, DNS, TCP, TLS, HTTP/gRPC, and application processing time, and design repeatable measurements. Rather than raising timeouts, altering routing, or upgrading bandwidth by guesswork, learners must use metrics, histograms, traces, logs, packet captures, and controlled comparisons to isolate the cause.

All data, IPs in documentation ranges **192.0.2.0/24**, **198.51.100.0/24**, **203.0.113.0/24**, hostname **api.example.test**, timestamps, request rates, and SLO thresholds in this lesson are **illustrative examples**. Run tests only on authorized systems; never generate heavy load against production.

## 1. Latency Is a Metric of a Clearly Defined Operation

A figure like "latency = 200 ms" lacks context without knowing **from when to when it was measured**. Common definitions include:

| Measurement | Start Point | End Point | What Is Included? |
| --- | --- | --- | --- |
| **ICMP RTT** | Echo Request emitted/logged at source | Echo Reply received at source | Both directions and ICMP processing time |
| **TCP connect time** | Client initiates connect call | TCP handshake completes | Routing, SYN/SYN-ACK, retransmissions, and network stack handling |
| **TLS handshake time** | TLS handshake begins | Handshake finishes per tool | TCP if tool reports cumulatively; certs/mTLS, RTT, and TLS processing |
| **TTFB** (*time to first byte*) | Request starts per client convention | First response byte received | DNS/connect/TLS if end-to-end; server/proxy wait |
| **Total response time** | Request starts | Full response received or finished per policy | All phases plus body transfer |
| **Server processing time** | Server begins handling request | Server finishes handling per instrumentation | App/backend, typically excluding full network transit |
| **RPC latency** | Client initiates call | Completion/error/deadline | May include retries, queues, streaming, and transport |
| **One-way network delay** | Packet leaves point A | Same packet arrives at point B | Requires two reliable clocks/timestamps |

**Do not use RTT/2 as true one-way delay** when forward and return paths differ. Also do not compare HTTP total p99 directly against ICMP RTT p99 and call the difference "the application": each metric has different samples, measurement points, protocols, processing, and traffic classes.

### Defining a Complete Latency Metric

Example:

~~~text
Name: checkout.client_end_to_end_latency
Start: client sends checkout request (before DNS/connect if new connection)
End: complete response received or final outcome
Unit: milliseconds
Scope: real requests from web clients tagged with request ID
Includes: failed requests tracked separately by outcome
Aggregation window: 5 minutes
Grouping: region, endpoint, protocol, status/outcome
~~~

If a metric records only **successful requests**, state that explicitly. Ten-second timeout requests may be absent from the distribution if instrumentation only logs on success; dashboards will look fastest right when users hit the most errors.

## 2. Why Mean, Median, and Percentiles Tell Different Stories

**Mean (arithmetic average)** is total time divided by observation count. It is sensitive to outliers yet often hides a small percentage of slow requests. **Median/p50** is the midpoint of the distribution, reflecting typical requests. **p95/p99/p99.9** focus on the tail.

Under the *nearest-rank* percentile definition for N observations sorted in ascending order:

\[
P_p = x_{\lceil (p/100)\times N\rceil}
\]

Where \(x_k\) is the value at position k (1-indexed). Libraries may use **interpolation** or other percentile definitions, so p99 from two tools on small datasets may differ slightly. Document the aggregation algorithm/method when high precision is required.

### Illustrative 10,000-Request Dataset

| Request Count | Per-Request Latency | Share |
| ---: | ---: | ---: |
| 9,800 | 100 ms | 98% |
| 150 | 250 ms | 1.5% |
| 50 | 3,000 ms | 0.5% |
| **10,000** | Total | **100%** |

Calculated via nearest-rank:

\[
\begin{aligned}
\text{Mean} &= (9800\times100 + 150\times250 + 50\times3000)/10000\\
&=116.75\ \text{ms}
\end{aligned}
\]

| Statistic | Value | What It Shows |
| --- | ---: | --- |
| Mean | 116.75 ms | Looks fast even though 50 requests took 3 seconds |
| p50 | 100 ms | Half of measurements do not exceed ~100 ms |
| p95 | 100 ms | Majority are very fast |
| p99 | 250 ms | Slower group begins to appear |
| p99.5 | 250 ms | The 3-second group still sits beyond this rank |
| p99.9 | 3,000 ms | Exposes the severe slow tail |
| Maximum | 3,000 ms | Shows only the sample extreme |

This is a **synthetic discrete distribution**, not a real network profile. Having p99 = 250 ms does not mean all requests finish in 250 ms: 0.5% still sit at 3 seconds. At one million requests, 0.5% equals **5,000 requests** affected; small percentages still represent significant volume.

## 3. Choosing Percentiles Based on User Goals and Sample Size

| Metric | Typical Use | Limitations |
| --- | --- | --- |
| p50 | Mid-distribution experience, normal trend | Hides rare yet severe issues |
| p90 | Inspecting slowest 10% | Can miss the 1% tail |
| p95 | Degradation in the 5% group | Does not fully capture rare timeouts |
| p99 | Experience of slowest 1% and common SLO | Requires enough samples per group/window |
| p99.9 | Rare 0.1% events | Very noisy at low volume |
| Maximum | Finding extremes/outliers | Highly sensitive to bad samples, instrumentation, environment |
| Histogram/tail count | Seeing shape and threshold breaches | Accuracy depends on buckets and sampling |

**A percentile is a statistic of a sample set**, not a conditional probability guarantee for an individual user. p99 in region A says nothing about p99 in region B. p99 over the first 5 minutes of the hour does not guarantee p99 for every single second inside those 5 minutes.

### Sample Size and Stability

A set of **100 requests** has roughly one observation in the 1% tail; nearest-rank p99 sits near the max and jumps wildly if one more request arrives. A set of **10,000 requests** has ~100 observations in the 1% tail, yet p99.9 has only ~10 observations in the 0.1% tail. The higher the percentile and the finer the split by region/endpoint, the more you must consider **sample count, confidence intervals, and missing data**.

With small sample sizes, report N, error count, distribution, and individual slow request values. Do not compare "p99=3 s today" against "p99=800 ms yesterday" if today had 25 requests while yesterday had 100,000 under different load.

## 4. Histograms Reveal Shape That Means Hide

Histograms group durations into intervals/buckets. Using the same illustrative dataset:

~~~text
Latency range          Request count
<=100 ms               9,800
>100 ms <=250 ms          150
>250 ms <=1000 ms           0
>1000 ms                 50
Total                  10,000
~~~

To capture tails, define **thresholds tied to application behavior**: e.g., 100 ms, 250 ms, 500 ms, 1 s, 3 s, 10 s. No single bucket layout fits every service; pick according to SLOs and observed range. If the top bucket is merely "over 1 second", you **cannot accurately distinguish** 1.2-second requests from 12-second requests.

### Cumulative Histograms Differ from Interval Histograms

A **cumulative bucket** at 0.5 s counts every observation **≤0.5 s**; the 1 s bucket counts every observation **≤1 s**, so bucket totals overlap. For the illustrative dataset:

| Cumulative Upper Bound | Requests ≤ Threshold |
| --- | ---: |
| 0.1 s | 9,800 |
| 0.25 s | 9,950 |
| 0.5 s | 9,950 |
| 1 s | 9,950 |
| 3 s | 10,000 |
| +Inf | 10,000 |

Do not sum 9,800 + 9,950 + ... to get total requests. To find requests within **(0.25 s, 3 s]**, **subtract** the 0.25 s bucket count from the 3 s bucket count: 10,000 − 9,950 = 50.

**Bucketed histograms can only approximate percentiles within a range**, typically via assumed interpolation. They do not know the fine-grained distribution inside a bucket, especially wide ones.

## 5. What Is "Tail Latency" and Why Investigate It?

*Tail latency* usually refers to slow observations on the right side of the distribution, such as exceeding p95/p99 or breaching an SLO threshold. Tails can be:

- **Isolated**: a single 30-second request from a timeout/retry.
- **Periodic**: a cluster appearing every minute when batch/GC runs.
- **Cohort-specific**: limited to a specific network zone, ASN/ISP, device, or endpoint.
- **Load-correlated**: occurring only when queues, CPU, or link utilization climb.
- **Path-correlated**: only traffic crossing a specific gateway/ECMP hash/IPv6 path.
- **Multi-layered**: one group slow from TCP handshakes, another from backend queries.

Plotting system-wide p99 is not enough. You must **trace back to specific requests or flows in the tail**: request ID/trace ID, source/destination, timestamp, network path, stage timings, error/timeout, and correlated logs.

### Absolute Slowness vs. Relative Slowness

A 400 ms request is an issue against a 250 ms SLO, yet completely normal for a heavy reporting endpoint with a 3 s SLO. "Tail" must be tied to **operation type and target**, never a single millisecond threshold across all endpoints.

## 6. Sources of Latency Inside an HTTP Request

~~~mermaid
flowchart LR
    A["DNS"] --> B["Route / TCP connect"]
    B --> C["TLS handshake"]
    C --> D["Request upload"]
    D --> E["Proxy / app / database"]
    E --> F["Response first byte"]
    F --> G["Response body transfer"]
~~~

For a fresh request with new DNS and new connection:

\[
T_{\text{total}} \approx T_{\text{DNS}}
+T_{\text{connect}}
+T_{\text{TLS}}
+T_{\text{upload}}
+T_{\text{server/proxy wait}}
+T_{\text{download}}
\]

This is a conceptual diagram; phases can **overlap**, hit caches/reuse, or be instrumented as cumulative milestones, so do not blindly sum every tool field. With HTTP/2/gRPC multiplexed over an open TLS connection, DNS/connect/TLS may not occur per RPC.

### Clue Table for Each Source

| Slow Phase | Data Needed | Possibilities to Separate |
| --- | --- | --- |
| DNS | Resolver, query type, cache hit, retrans/timeout, RCODE | DNS latency, failover, NXDOMAIN, DoH/DoT |
| TCP connect | SYN/SYN-ACK, RTT, retrans, route/NAT | WAN RTT, firewall DROP, SYN backlog, return path |
| TLS handshake | ClientHello/ServerHello, SNI, mTLS, cert, TLS logs | RTT, cert trust, crypto CPU, TLS alert |
| Request upload | TCP SEQ/ACK, body bytes, receive window | Link upload, PMTU, zero window, server read |
| Server wait | Request/trace spans, queue, DB, upstream timings | App saturation, locks, external dependency |
| First byte | TTFB, proxy buffering, backend start | Server compute, network response direction |
| Body download | TCP throughput, retrans, rwnd/cwnd, client disk | Congestion, loss, slow consumer, streaming |

**Seeing high TTFB at the client does not prove high WAN RTT.** TTFB can include backend queues, app execution, and proxy buffering. To assign the hop, compare timestamps across client/edge/backend along with corresponding packets/traces.

## 7. Using curl to Measure DNS, TCP, TLS, TTFB, and Total Milestones

On Linux or Windows with `curl`:

~~~bash
curl -sS -o /dev/null \
  --connect-timeout 5 --max-time 20 \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

**Common `curl` `time_*` fields are in seconds**, and many are **cumulative timestamps from transfer start**:

| Curl Field | Common Interpretation |
| --- | --- |
| `time_namelookup` | From start until name resolution completes |
| `time_connect` | From start until TCP (or transport) connect completes |
| `time_appconnect` | From start until application/TLS/SSL handshake completes if applicable |
| `time_pretransfer` | From start until ready to transfer data |
| `time_starttransfer` | From start until first response byte received |
| `time_total` | From start until transfer finishes |
| `remote_ip` | Observed peer IP connected at transport |
| `http_code` | Final HTTP status seen by curl if response received |

Illustrative output:

~~~text
http=200 remote=203.0.113.80 dns=0.008 tcp=0.055 tls=0.110 ttfb=0.450 total=0.520
~~~

Subtracting milestones gives estimates: DNS ≈8 ms, DNS-done to TCP ≈47 ms, TLS after TCP ≈55 ms, TLS-done to first byte ≈340 ms, first byte to total ≈70 ms. Yet **do not call 340 ms purely "server processing"**: it also includes request upload, RTT, proxy wait, scheduling, and other factors.

**Caution:** under connection reuse, keep-alive, HTTP/2 multiplexing, DNS caching, redirects, proxy CONNECT, or multiple attempts, fields may reflect curl's milestone accounting rather than each fresh phase. Record curl version, HTTP version, proxy setting, redirect policy, and actual IP. To compare IPv4/IPv6 when authorized:

~~~bash
curl -4 -v --connect-timeout 5 --max-time 15 'https://api.example.test/health'
curl -6 -v --connect-timeout 5 --max-time 15 'https://api.example.test/health'
~~~

**A single curl request cannot build a p99 distribution.** You need a deliberate sample set without firing thousands of unapproved requests at production.

## 8. Distinguishing Per-Request Latency from Per-Minute Averages

Suppose minute one has 1,000 requests with p99=200 ms; minute two has 10 requests with p99=5 s. Taking the arithmetic average of those two minute-level p99s gives 2.6 s, **which is not the p99 of the combined 1,010 requests**.

Conversely, if the failing minute has only 10 requests, an hourly p99 can hide the outage experienced by those users. You must:

- Compute percentiles **from raw distributions or properly merged histograms**, never by averaging p99s.
- Choose time windows aligned with **incident timing and sample size**, e.g., 1 minute to catch spikes and 15–60 minutes to check trends.
- Report **N (count) alongside p99** so an 8-request p99 is not evaluated like an 800,000-request p99.
- Analyze **both per-cohort and aggregate** simultaneously; a low-volume yet severely slow cohort can be drowned out by a huge fast group.
- Retain **failures, timeouts, cancellations, and retries** separately from successes.

### Why Can a Subset Have Bad p99 While Aggregate Barely Moves?

Suppose region A serves 99% of requests with p99=150 ms, while region B serves 1% with p99=3 s. Service-wide p99 can remain far below region B's p99 because region A's volume dominates. Thus global dashboards cannot replace panels broken down by region, endpoint, tenant/network, or source ISP. However, do not slice by **every user ID** into exploding metric cardinality; use sensible cohorts and sampled request-level traces.

## 9. When Analyzing SLOs, Count "Slower Than Threshold" Rather Than Looking Only at p99

Suppose an illustrative SLO: **at least 99% of checkout requests complete successfully within 500 ms** over a 30-day window. This ties **latency + outcome** to a concrete threshold:

~~~text
Good request: successful and latency <= 500 ms
Violating request: failed, timed out, or succeeded with latency > 500 ms
~~~

In the 10,000-request example, if all succeed and only 50 requests take 3,000 ms:

\[
\text{Good ratio} = (10000 - 50)/10000 = 99.5\%
\]

It meets the 99% threshold for **that specific sample**. Yet this does not prove monthly SLO compliance. If 200 requests timed out without recording latency and were excluded from the denominator, the ratio would be artificially inflated. **Definitions of success, timeout, and sample completeness must be consistent before measuring SLOs.**

**p99 ≤ 500 ms** can be useful, yet watching p99 alone lacks clarity when buckets are wide, errors are frequent, cohorts mix, or data is aggregated. Directly counting requests exceeding the threshold and tracking remaining error budget reveals exact impact.

## 10. "Coordinated Omission": When a Slow System Reduces Measurement Rate

A common measurement bug is **closed-loop** load generation: sending a request and waiting for completion before sending the next. When the server stalls for 3 seconds, the generator also pauses sending new requests, so **fewer samples are taken right during the stall**. The resulting percentiles look cleaner than what real users with independent arrival times experience.

Distinguish:

| Test Type | Request Generation | Interpretation Risk |
| --- | --- | --- |
| Closed-loop | Send next request after previous finishes | Throughput drops when system slows, hiding queueing under steady arrivals |
| Open-loop / arrival-rate control | Send on schedule/rate independent of prior completions | Must safely cap load/concurrency and handle overload |
| Periodic synthetic probes | Fixed-cadence probes | Does not fully reflect real request traffic load |
| Real user monitoring | Observed real user requests | Subject to sampling bias, ad blockers, client instrumentation errors |

**Never run unbounded open-loop load just to "measure true p99".** On production, enforce approved load, max in-flight, rate limits, and stop conditions. Closed-loop tests remain useful as long as their limitations are explicitly noted. When measuring arrival-rate latency distributions, log scheduled start, actual start, completion, queue time, and outcome.

## 11. Retries, Timeouts, and False Metric Success

Consider one logical operation with three attempts:

~~~text
Request ID R-120:
  Attempt 1: TCP connect timeout 2.0 s
  Backoff: 0.5 s
  Attempt 2: HTTP 503 after 0.8 s
  Backoff: 0.5 s
  Attempt 3: HTTP 200 after 0.1 s
User-visible total: about 3.9 s
~~~

If server metrics only record **successful attempt 3 at 100 ms**, the user still waited nearly 4 seconds. Always separate:

- **Per-attempt latency**: latency of each TCP/RPC/HTTP attempt.
- **End-to-end logical operation latency**: includes retries/backoff/queues and final outcome.
- **Client timeout/deadline**: requests ending in error, which must stay in the denominator.
- **Retry amplification**: a minor network glitch can trigger concurrent retry attempts, increasing load and worsening the tail.
- **Canceled/hedged requests**: one logical request may launch multiple attempts; do not count all attempts as separate real users.

Log both **logical request ID** and **attempt ID** in logs/traces; otherwise, a retrying system can look "blazingly fast" in server metrics while users wait endlessly.

## 12. Fan-Out Turns Small Slowness Probabilities into Large Parent Tails

An API request may fan out to 30 downstream services in parallel and wait for all of them. If **each child service has an independent 1% probability of being slow**, the probability that **at least one** child is slow is:

\[
1-(0.99)^{30}\approx 26\%.
\]

This is an **independence assumption model**, not a universal rule: child calls often correlate due to shared network, CPU, AZ, or storage. Still, it shows why **good p99 on one backend does not guarantee good parent p99** when fan-out, queueing, and retries compound.

In distributed tracing, examine the **critical path** of the parent request: parallel spans do not add all durations sequentially, yet the slowest span can dictate completion time. With fan-in queues/locks, subsequent spans also contribute to the tail.

## 13. How Does Network Latency Differ from Application Latency?

**Network signals** should closely reflect the actual flow:

| Network Evidence | Meaning | Insufficient to Claim |
| --- | --- | --- |
| ICMP RTT rises | ICMP path or responder slowed | HTTP requests on same path rose identically |
| TCP SYN→SYN-ACK rises | Observed TCP connect slowed | Only WAN hop is slow without server load |
| TCP retransmissions + SACK gaps | Missing/out-of-order byte ranges in trace | Exact hop where packets dropped |
| Interface drops/queue depth rises | Pressure or drops at measurement point | Exact user flow failed if counter is aggregate |
| Steady RTT yet TTFB rises | Possible app/proxy/backend wait | Server DB is definitely broken |
| Slow HTTP response body, zero window | Receiver flow control active | Network congestion |
| Tail limited to one WAN/ISP | Suggests network path/cohort | Specific faulty router without path evidence |

Place **phase timings side-by-side** for the same window and cohort:

~~~text
Client end-to-end p99 rose from 0.4 s to 2.8 s
TCP connect p99 stayed ~0.05 s
TLS p99 stayed ~0.10 s
TTFB p99 rose to 2.6 s
Proxy upstream queue p99 rose simultaneously
Backend processing p99 also rose
~~~

This evidence set **prioritizes proxy/backend** over concluding increased WAN RTT, though specific queues/traces must be verified. **Do not calculate `p99(total) − p99(connect)` as `p99(app)`**: percentiles do not decompose linearly. To attribute time for slow requests, inspect the **same request ID** and its own stage timings.

## 14. RTT, Jitter, and Latency Tails: Never Use a Single Average

**Jitter** has multiple definitions: inter-packet delay variation, consecutive RTT differences, RFC3550 RTP interarrival jitter, or packet delay variation stats. State the formula/tool; never say "jitter=12 ms" without defining what is measured.

A bounded ping check:

~~~bash
ping -n -c 20 -i 1 -W 2 203.0.113.80
~~~

On Linux iputils, summary output typically shows min/avg/max/mdev, yet **mdev does not equal p99**. Ping targets ICMP Echo, where routers may rate-limit control-plane traffic and return paths can differ from the app. To measure TCP/HTTP tails, use real TCP/HTTP checks and request metrics, using ping as supplementary RTT/reachability context.

**Never run `ping -f`, scans, or unauthorized heavy load tests.** Ideal measurements match the incident's time window, source, destination, and protocol without adding congestion.

## 15. Queueing: Why p99 Spikes Before a Link Reaches 100%

As arrival rates approach a server/link/worker pool's processing limit, **queueing delay can grow nonlinearly**. An interface averaging 50% utilization can still experience **microbursts** filling queues for milliseconds. Similarly, a backend with moderate average CPU can hit a hot shard/lock causing tails for a subset of requests.

Little's Law in steady state:

\[
L = \lambda \times W
\]

Here \(L\) is the **average number of items in the system**, \(\lambda\) is average completion throughput (items/second), and \(W\) is **average time** in the system (seconds). For instance, steady 200 requests/second at 0.12 s mean latency corresponds to ~**24 requests in-flight on average**. Do not plug p99 into this formula to deduce exact concurrency.

Queueing signals include:

- Queue depth or pending requests rising prior to the tail.
- Connection pool/thread pool/worker wait times rising.
- Interface queue drops, policers, or bufferbloat during bursts.
- RTT climbing with load rather than fixed distance.
- CPU run queues, GC pauses, or disk latency climbing.
- Slowness concentrated on a shard/backend/region or ECMP path.

**Do not expand buffers indefinitely** just to hide drop counters: oversized buffers can lower drops yet increase queueing delay and worsen p99 (*bufferbloat*). Measure the latency/throughput/loss tradeoff.

## 16. End-to-End Measurement Path Model with Multiple Vantage Points

~~~text
User / Synthetic Client
  [C1] DNS + TCP/TLS + Request Start/End
             |
         Internet / ISP
             |
  [C2] CDN / LB / API Gateway
       edge receive, upstream wait, response send
             |
  [C3] App / Service
       enqueue, handler, DB/cache/outbound RPC
             |
  [C4] Backend dependency
       pool wait, work, response
~~~

For a single request ID:

1. At **C1**, log **user-visible end-to-end latency**, DNS/TCP/TLS/TTFB phases, and connected IP.
2. At **C2**, log edge receive, routing selection, queue/upstream request, status, and bytes.
3. At **C3**, log handler receipt, queue/compute/wait, upstream spans, and status.
4. At **C4**, log request receipt through work completion.
5. If one-way network delay between two points is needed, calibrate clock offset/uncertainty; otherwise use **in-process durations**, request IDs, and PCAP sequence/ACKs to avoid bogus negative latencies.

**Client total, edge duration, and backend duration do not always add/subtract simply**: buffering, streaming, retries, fan-out, and unsynced clocks cause intervals to overlap. Use trace timelines with well-defined start/end conventions.

## 17. Prometheus Histograms: Reading p99 Without Mis-Aggregating Percentiles

In a system instrumented with **Prometheus classic histograms**, suppose the app exposes:

~~~text
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="0.1"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="0.25"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="0.5"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="1"}
http_request_duration_seconds_bucket{service="api",endpoint="/checkout",le="+Inf"}
http_request_duration_seconds_count{service="api",endpoint="/checkout"}
http_request_duration_seconds_sum{service="api",endpoint="/checkout"}
~~~

These lines are **illustrative metric names**, not real data or mandatory conventions. In a classic histogram, bucket counts are **cumulative counters**, incrementing for every observation ≤ upper bound. In PromQL, estimate 5-minute p99 per endpoint:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, endpoint) (
    rate(http_request_duration_seconds_bucket{service="api"}[5m])
  )
)
~~~

**Why preserve the `le` label?** The algorithm needs the bucket upper bounds. With classic histograms, sum bucket rates across instances **first**, then pass to `histogram_quantile`; **never compute p99 per instance and average the p99s**. If using **Prometheus native histograms**, query syntax and input semantics differ; follow guidance for your metric type/version.

### Comparing Volume and p99 Side by Side

~~~promql
sum by (endpoint) (
  rate(http_request_duration_seconds_count{service="api"}[5m])
)
~~~

This gives approximate **requests/second**, not absolute count over 5 minutes. To check the fraction of requests **not exceeding 0.5 seconds** in a window with the configured histogram:

~~~promql
sum by (endpoint) (
  rate(http_request_duration_seconds_bucket{service="api",le="0.5"}[5m])
)
/
sum by (endpoint) (
  rate(http_request_duration_seconds_count{service="api"}[5m])
)
~~~

Note: this measures **only observations recorded by the metric**, excluding dropped failed requests, and requires the `le="0.5"` bucket to exist. When count nears zero, handle the denominator by showing "insufficient samples" rather than plotting nonsense ratios. Include cohort labels in both numerator and denominator as needed, while avoiding high-cardinality labels like raw user IDs.

### Histograms vs. Summaries

- **Classic histogram:** bucket counters aggregate across instances after `rate`/`increase`; quantiles are interpolated from buckets and depend on bucket boundaries.
- **Client summary/quantile:** some libraries compute p99 per instance; quantile summaries **cannot be accurately aggregated** by averaging instance p99s. Count/sum of summaries have separate uses, yet quantiles cannot merge like histograms.
- **Native histograms/other sketches:** follow their own aggregation rules and error bounds; do not assume classic histogram syntax applies universally.

Check **units**: names ending in `seconds` measure seconds; dashboards displaying milliseconds must multiply by 1,000 in presentation or explicit transforms. Mixing seconds and milliseconds can turn a 0.8 s p99 into a reported 0.8 ms.

## 18. Grouping Tails to Avoid Mixing Unrelated Request Types

A global p99 is sometimes a blend of distinct mechanisms. Slice by a **small set of meaningful cohorts**:

| Breakdown Dimension | Why Useful | Easy Mistake |
| --- | --- | --- |
| Endpoint/method | `/health` differs from `/checkout` or `/report` | Mixing lightweight and heavy requests |
| Region/AZ/ISP | Isolates WAN paths, routes, cloud zones | Low-sample region makes p99 noisy |
| IPv4 vs. IPv6 | Distinct route/DNS/PMTU/firewall | Same hostname yet different IP/edge |
| Protocol | HTTP/1.1, HTTP/2, HTTP/3, gRPC | TCP metrics do not directly apply to QUIC |
| Success/error/timeout | Keeps failed requests in tail accounting | Filtering to success inflates KPIs |
| New vs. reused connection | DNS/TCP/TLS happen only on new connections | TTFB shifts due to connection pooling |
| Response size | Large body transfers take longer overall | Mistaking byte transfer for server processing |
| Client/device type | Mobile/Wi-Fi differs from data center | Sampling and timezone differences |
| Deployment version | Changes after release/route update | Traffic mix changed simultaneously |
| Backend/shard/route | Exposes hot shards, ECMP, or bad nodes | Overly granular labels explode cardinality |

**Never group by latency and conclude that group caused the slowness.** A label like `slow=true` only tags the outcome, not the cause. Use attributes **known prior to the request**: source region, interface, selected backend, protocol, endpoint, and route.

### Avoiding Simpson's Paradox and Traffic Mix Shifts

Suppose after a release, traffic shifts from fast `/health` calls to heavy `/report` calls. Aggregate p95 rises even though **each individual endpoint's p95 stayed unchanged**. That alone does not prove the release slowed the application. Conversely, one severely slow endpoint can hide inside the volume of another fast endpoint on an aggregate chart.

Always inspect **request volume + distribution + traffic share** side-by-side before blaming a build, ISP, or firewall for latency shifts.

## 19. Finding Real Tail Requests in Logs and Traces

An effective investigation starts from **requests breaching the threshold** rather than picking a random request:

~~~text
request_id: req-04325
client_region: ap-southeast-1
source_ip: 192.0.2.25
resolved_ip: 203.0.113.80
protocol: HTTP/2 over TLS/TCP
http_method: POST
endpoint: /checkout
status: 200
total_ms: 3150
dns_ms: 8
tcp_connect_ms: 45
tls_ms: 55
ttfb_ms: 3040
response_body_ms: 110
edge_request_id: edge-032
backend_request_id: svc-044
~~~

**This is synthetic data** and each duration requires a clear definition: a trace may have overlapping phases or start-to-end timings, so do not blindly add dns+tcp+tls+ttfb+body expecting total when **ttfb is cumulative**.

Analysis steps:

1. Extract request IDs whose total latency exceeds the SLO threshold or top outliers in the same cohort.
2. Compare fast vs. slow requests for the **same endpoint, source region, protocol, status, and response size**.
3. Inspect client DNS/connect/TLS/TTFB/transfer timings.
4. Join edge access logs and backend tracing spans via request/trace ID.
5. Identify the **critical path**, queue waits, locks, DB, outbound RPCs, and retries.
6. If network is suspected, correlate TCP RTT/retrans, route/NAT, interface counters, and two-ended PCAPs around that window.
7. State the **immediate mechanism** and missing evidence before declaring root cause.

**Trace sampling can introduce bias.** Head-based sampling may miss rare slow requests; tail-based sampling retains slow/error traces better yet requires buffer, memory, and collection design. Full-population metric dashboards and slow-only sampled traces **do not share the same denominator**; never compute overall p99 from tail-sampled traces.

## 20. Correlating Packet Captures with Slow Request Groups

When traces point to the network, pick a **specific authorized flow**. Lab example:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 128 -c 300 \
  -w /secure/incident/tail-latency-client.pcap \
  'tcp and host 203.0.113.80 and port 443'
~~~

On the server, if no NAT sits in between and authorized:

~~~bash
sudo tcpdump -i ens192 -nn -tttt -s 128 -c 300 \
  -w /secure/incident/tail-latency-server.pcap \
  'tcp and host 192.0.2.25 and port 443'
~~~

Paths and interfaces are illustrative and require pre-arranged storage/permissions; **`-s 128`** may truncate payloads and some headers/options. With SNAT or an L7 proxy, filter by **post-NAT tuple** or each terminated session. Never capture all packets across thousands of users just to study one request.

### TCP Fields That Help Classify Slowness

~~~text
tcp.flags.syn
tcp.flags.reset
tcp.seq
tcp.ack
tcp.len
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.window_update
tcp.options.mss_val
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
~~~

**The `tcp.analysis` flags are Wireshark inferences**, not TCP flags on the wire. Compare **SEQ/ACK/SACK on both sides** to separate data loss, ACK loss, packet reordering, and capture misses. If TCP established cleanly, the server received the full request, and the backend waited 2 seconds, do not blame the WAN for p99 just because the client waited 2 seconds overall.

### Two-End Timestamps Do Not Sync Automatically

To measure one-way latency, you must know clock offset, uncertainty, and timestamp sources of both PCAPs. Without those, you can still check packet **presence/absence**, raw sequence/ACK, and relative timing within a single host. A 2 ms difference between two files whose clocks are ±10 ms apart has no precise one-way meaning.

## 21. Linux and Windows Read-Only Network Commands to Rule Out Bottlenecks

Linux on an appropriate host:

~~~bash
date -Is
ip -br address
ip -4 route get 203.0.113.80
ip -s link show
ss -s
ss -tin '( dst 203.0.113.80 and dport = :443 )'
nstat -az
tc -s qdisc show dev eth0
~~~

**`ss`** can display RTT, RTO, cwnd, retrans, MSS, and pacing depending on kernel/socket. **`nstat`** gives host-wide aggregate counters; **`tc -s qdisc`** shows queues/drops on interfaces with an applicable qdisc, yet does not prove a specific request's packet was dropped. Take two snapshots across time, noting interface and controls. `eth0` is a placeholder.

Windows PowerShell:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration
Get-NetRoute -AddressFamily IPv4
Get-NetTCPConnection -State Established |
  Where-Object { $_.RemotePort -eq 443 }
Get-NetAdapterStatistics
netstat -s -p tcp
Test-NetConnection -ComputerName 203.0.113.80 -Port 443
~~~

`Get-NetTCPConnection` can produce large output on busy hosts; filter by remote address/process as authorized. **`Test-NetConnection` only checks TCP connect at the moment of test**; it does not measure HTTP total distribution, TLS trust, or backend processing.

### Active Tools and Limitations

- **ping**: ICMP RTT and ICMP sample loss rate; not representative of all app packets.
- **traceroute/mtr/pathping**: aids path inference, yet hops may rate-limit ICMP; asterisks do not automatically mean forwarding-plane drops.
- **iperf3**: measures throughput under test conditions, not HTTP p99; generates heavy load, so run only between authorized endpoints with rate/duration caps.
- **curl**: checks actual HTTP/TLS-layer requests; a few samples cannot compute high percentiles.
- **PCAP Wireshark/tshark**: flow-level evidence; requires awareness of filters/offloads/capture drops.
- **App tracing/APM**: request-level critical path; requires understanding instrumentation and sampling.

Do not substitute one tool for all layers, and do not run stress tests during an incident if they could worsen tail latency.

## 22. Distinguishing Throughput, Bandwidth, and Latency Distribution

**Bandwidth/capacity** is theoretical or configured transfer capability; **throughput** is actual data transferred over an interval; **latency** is operation duration; **jitter/tail** describes variability or slow outliers. A high-throughput network **can still have terrible p99** from queueing, retransmissions, or flow control. A low-throughput transfer **does not imply** WAN congestion if the app does not send enough data or the receiver advertises Window=0.

| Observation | Insufficient to Infer | What to Check |
| --- | --- | --- |
| 30% average link utilization | No microbursts | Interface queues/policers, time granularity |
| Low TCP throughput | Weak link | rwnd/cwnd, app-limited, SACK, RTT |
| Low ICMP RTT | Low HTTP p99 | DNS/TLS/TTFB/HTTP transfer |
| Stable TCP connect p99 | Entire network is good | Post-handshake loss, PMTU, return path |
| TTFB p99 rises | WAN RTT rose | Proxy/backend queue/processing spans |
| Sample HTTP 200 fast | No timeouts | Error/timeout count, tail requests |

**Latency percentiles and throughput must be compared under equivalent load.** If bandwidth is upgraded while user count doubles simultaneously, before/after charts are not a clean comparison of the bandwidth change.

## 23. Reading Tails Over Time: Spikes, Plateaus, and Bimodal Distributions

A histogram or percentile time series can suggest categories of behavior:

| Shape | Possible Mechanism | Evidence Needed |
| --- | --- | --- |
| Single 10 s spike then recovery | GC pause, HA failover, network flap | Change/event logs and request timestamps |
| High p99 during peak hours | Queue saturation, congestion, hot shard | Load vs. queue depth vs. drops/RTT |
| Consistently high p99, normal p50 | Small subset of bad backends/ISPs/routes | Cohort breakdown, route/trace |
| Bimodal peaks at 100 ms and 3 s | Retry timeout or distinct backend pool | Attempts/logs, DNS/edge/backend mapping |
| All percentiles rise together | Global path change or app baseline shift | DNS/TCP/TLS vs. compute and releases |
| p99 rises while N drops sharply | Small sample size, errors/timeouts filtered | Count, error denominator, sampling |
| Slow right after scale-out | Cold connections, cache warm-up, TLS handshakes | Connection reuse, deployment logs |

**These are hypotheses**, not a "look at the chart and know the root cause" lookup table. Two mechanisms can produce identical charts; locate flows/traces in the tail and compare against fast requests.

## 24. Scenario A — Stable Mean Yet p99.9 Reveals 3 Seconds

**Hypothetical context:** Out of 10,000 requests, 9,800 take 100 ms, 150 take 250 ms, and 50 take 3,000 ms. The dashboard displays only a mean of ~116.75 ms.

**Observation:** p50/p95=100 ms, p99=250 ms, p99.9=3 s. If the user SLO demands all interactive operations finish under 1 s, those 50 requests genuinely impact users. **Yet** you cannot immediately blame network packet loss.

**Investigation:** Pull the 50 request IDs, compare cohort/source/endpoint/deployment/size, inspect DNS/connect/TLS/TTFB/total, backend traces, retries, and PCAPs if network is suspected. Compare against 100 ms requests on the same endpoint to find what differs.

## 25. Scenario B — One ISP Exhibits High TCP Connect Tail

**Hypothetical context:** Most users see TCP connect p99=60 ms. Customers traversing one ISP see connect p99=1,800 ms with heavy SYN retransmissions, while DNS and server processing remain normal.

~~~text
Client cohort ISP-X:
  DNS p99 ~12 ms
  TCP connect p99 ~1800 ms
  TLS post-connect ~65 ms
  Proxy/backend processing steady
  SYN retries rise on slow sessions
Server capture:
  Some SYNs arrive late or are missing at C2
~~~

**Hypothesis:** Network path, policy, route/return path, or capture fidelity affects ISP-X connections. Verify route/asymmetry, NAT, firewall logs, two-ended TCP SYN/SYN-ACK, and counters before blaming a hop. Do not use network-wide mean RTT to dismiss a specific ISP's issue.

## 26. Scenario C — TTFB Tail Caused by Backend Queue, Not WAN

**Hypothetical context:** Client total p99 jumps from 450 ms to 3 s; DNS/TCP/TLS distributions stay flat, while TTFB rises. Proxy traces show 2.3 s upstream queue wait; backend thread pool is near full.

**Direct evidence:** Slow request IDs all exhibit high queue wait prior to backend handling; TCP shows no matching retransmissions/timeouts. **Prioritize application queueing/backpressure** rather than upgrading WAN bandwidth based on rising HTTP p99.

**Root cause still requires checking:** a release shrinking worker concurrency, misconfigured pool size, slow DB, or shifting request mix. Observing queue wait alone does not confirm what caused the queue.

## 27. Scenario D — Bimodal 100 ms and 3 s Peaks Caused by Retries

**Hypothetical context:** 95% of logical operations succeed in 100 ms; 5% take 3 s and then finish very quickly. Server histograms record only the successful 100 ms attempts.

**Measurement:** Client traces show the first attempt hitting a 2 s timeout, backing off, and the retry succeeding; timeout frequency increased after a firewall/NAT change.

**Conclusion:** User-visible tail is driven by **retries/deadlines**, not a server handler taking 3 s. Find why the first attempt timed out (DNS/TCP/TLS/response) using logs, socket errors, packet captures, and network counters. Raising global timeouts may just make users wait longer without fixing the initial failure.

## 28. Scenario E — Aggregate p99 Hides One Bad AZ or Backend

**Hypothetical context:** A region has eight backends; one node has p99=4 s while seven nodes have p99=180 ms. The slow node takes only 3% of traffic.

**Assessment:** Service-wide p99 may obscure that node's impact depending on traffic mix; group by **backend instance/shard** alongside request volume and health status, then use traces to check queues/CPU/disk/GC or path to that node.

**Do not conclude** "the node is slow because of the network" from a backend IP alone. If TCP connect and transfer are fine yet handler p99=4 s, investigate the app. If connecting to that node is slow with high retransmissions, inspect the network path and host network stack. Avoid per-request ID labels in Prometheus to prevent cardinality explosions.

## 29. Scenario F — Average Link Idle Yet Microbursts Push p99 Up

**Hypothetical context:** A WAN interface averages 40% of capacity per minute. When batch jobs push data, TCP transfer p99 spikes, RTT climbs, and queue-drop counters appear in short bursts.

**Explanation:** The path may congest during **microbursts** hidden by per-minute averages. Some packets drop, TCP senders retransmit and cut cwnd; requests landing in those burst intervals suffer much higher latency. Enlarging buffers may reduce drops yet cause **bufferbloat**, worsening the latency tail.

**What to measure:** counter time resolution, qdisc drops/backlog, TCP RTT/SACK/retrans inside the exact flow, batch traffic, and shaping/policers. Without fine-grained sensors, report "suspected microbursts" instead of claiming observed drops in a specific queue.

## 30. Scenario G — Large Download Hits Client Zero Window

**Hypothetical context:** An HTTP download has small TCP connect and TTFB; total response time p99 climbs from 0.5 s to 8 s, affecting large response bodies only.

~~~text
Server sends TCP data to client
Client advertises shrinking Window down to Window=0
Server sends Zero Window Probes, awaits Window Update
Client process writes file slowly, Recv-Q grows
After Window Update, server resumes sending
~~~

**Immediate mechanism:** Client-side TCP receive flow control. Do not blame network congestion just because throughput pauses at zero for seconds. **Root cause** may be client disk, CPU, an app not reading the socket, or a buffering proxy; check process/host metrics before tuning receive buffers. If retransmissions appear, evaluate their timing relative to Zero Window.

## 31. Scenario H — Path MTU Black Hole Stalls Large Requests

**Hypothetical context:** TCP handshake succeeds and small requests finish in 100 ms; large responses occasionally time out at 10 s over VPN. A router has an egress MTU smaller than IPv4 DF packets the server sends.

**Correlation:**

~~~text
Server: TCP data byte range X sent and retransmitted
Router: oversized DF packet dropped, ICMP Type 3 Code 4 generated
Firewall: ICMP Fragmentation Needed filtered on return path to sender
Client: never receives byte range X
HTTP: request times out or download drags out
~~~

**Conclusion with sufficient capture/counters:** PMTUD black hole mechanism; p99 depends on response sizes and the VPN path. A large HTTP body **does not turn into one giant IP packet**: TCP segmentation and tunnel overhead govern behavior. Do not disable DF or lower MTU on every interface without a design/rollback plan. For IPv6, monitor **ICMPv6 Packet Too Big Type 2**.

## 32. Scenario I — Pretty Percentiles Because Timeouts Were Excluded

**Hypothetical context:** After a DNS incident, 2% of client requests time out. The server records histograms only for requests that **arrived and returned HTTP 200**; server p99 drops from 200 ms to 120 ms. A false report claims: "service got faster after the incident".

**Why wrong:** Requests failing at DNS/TCP never enter server-side histograms. The denominator shrank and biased toward healthy requests. Client/edge metrics must track **attempts, outcomes, deadlines, errors, and logical operation latency**; report success p99 alongside error/timeout rate and compute SLOs over all eligible requests.

**Do not fabricate a 10-second latency for every unresolved request** if deadlines vary. Log actual timeout thresholds and how censored data is treated rather than hiding errors or inventing unobserved latencies.

## 33. Scenario J — HTTP/2 Fan-Out with One Very Slow Span

**Hypothetical context:** An RPC calls 20 downstream services and waits for all of them over HTTP/2 multiplexing. One downstream experiences a 1.8 s pool wait, causing the entire parent request to take 2.2 s even though the other 19 finish in 50–100 ms.

**Investigation:** Traces show that span sits on the **critical path**, not the sum of parallel durations. Inspect downstream queue/stream limits, HTTP/2 flow control, gRPC status/deadlines, TLS connection reuse, and retries. If TCP `rwnd` is positive and RTT is normal, there is no basis to blame network congestion.

**Distinction:** gRPC `DEADLINE_EXCEEDED` is an RPC-layer deadline result; determine whether the RPC waited on network, queue, backend, or retries. **HTTP/2 `WINDOW_UPDATE`** is not the same as TCP Window Update.

## 34. Common Mistakes When Reading p99 and Network Latency

| Hasty Claim | Proper Check |
| --- | --- |
| "Mean is fine so users aren't seeing slowness." | Inspect histograms, p99/p99.9, slow counts, and errors |
| "p99=500 ms means all requests are ≤500 ms." | Roughly 1% sits above it per dataset definition |
| "High p99 must be the WAN." | Separate DNS/TCP/TLS/TTFB/body, traces, and routes |
| "Averaging per-node p99 gives system p99." | Merge histograms/raw observations properly |
| "p99(total) − p99(TCP) = p99(app)." | Compare the same requests; percentiles do not subtract linearly |
| "p99 on 30 requests proves a regression." | Report N, confidence, cohort, and periodicity |
| "Dropping timeouts from metrics is fine." | Keep errors/deadlines in the SLI denominator |
| "Server success p99 represents user experience." | Include failed attempts and logical operations |
| "Good ICMP RTT proves good HTTP p99." | Measure actual app protocol/path/endpoint |
| "40% link utilization means zero congestion." | Check microbursts, queues/drops/policers, and counter granularity |
| "One TCP retransmission proves router A dropped it." | Compare two-sided captures, SACK/ACK, and capture fidelity |
| "Low aggregate p99 means all regions are fine." | Slice by region, IPv4/IPv6, ISP, backend, and volume |
| "One successful curl proves p99." | Need adequate samples, load/window, and full outcomes |
| "A 1 s bucket yields p99 accurate to 1 ms." | Quantiles are only interpolated inside buckets |
| "Two PCAPs use NTP so timestamps compare accurately." | Check clock offset/uncertainty and timestamp source |
| "Adding bandwidth or buffers always lowers p99." | Inspect queueing, rwnd, congestion, and SLOs |
| "Use slow traces to compute slow-request rate." | Tail-based sampling does not preserve the denominator |

## 35. Repeatable Tail-Latency Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Users report intermittent slowness"] --> B["Define latency SLI and error/deadline"]
    B --> C["Measure N, histogram, p50/p95/p99/p99.9"]
    C --> D{"Which cohort holds the tail?"}
    D -->|"Endpoint/ISP/backend"| E["Compare traffic mix and control cohort"]
    D -->|"Unclear"| F["Inspect slow requests and missing samples"]
    E --> G["Correlate request IDs with DNS/TCP/TLS/TTFB/body"]
    F --> G
    G --> H{"Which phase is primarily slow?"}
    H -->|"DNS/connect/transfer"| I["Capture, route, TCP/ICMP, queues/drops"]
    H -->|"TTFB/server wait"| J["Proxy queue, app spans, DB, retries"]
    H -->|"Multiple phases"| K["Separate fan-out, retries, and deadlines"]
    I --> L["Correlate same request/flow across vantage points"]
    J --> L
    K --> L
    L --> M["Conclude exact mechanism and evidence level"]
    M --> N["Approved mitigation, rollback, measure SLO/tail"]
~~~

Ordered checklist:

1. **Define experience:** client, operation, stage start/end, errors/timeouts/retries, units, and time window.
2. **Record distribution:** histogram or raw samples, p50/p95/p99/p99.9, N, slow threshold, and outlier count.
3. **Slice cohorts:** endpoint, region/ISP, IPv4/IPv6, device, response size, protocol, backend, outcome.
4. **Find slow requests:** request ID/trace ID, source/destination, time, retry count, bytes, connection reuse.
5. **Separate stage timings:** DNS, TCP, TLS, upload, TTFB, proxy/backend queue/compute, download; never mis-add cumulative milestones.
6. **Inspect network evidence:** RTT, retrans/SACK, zero window, PMTU ICMP, queue/policer/interface drops, NAT/firewall, and routes.
7. **Inspect app evidence:** proxy upstream wait, CPU/GC/disk, pools, DB locks, caches, RPC fan-out, and deadlines.
8. **Compare both ends if loss suspected:** PCAP on exact 5-tuple/NAT, capture drops, clock uncertainty, TCP SEQ/ACK.
9. **Separate correlation from causation:** simultaneous spikes do not confirm a metric as root cause; seek a falsifying test.
10. **Targeted mitigation:** minimal change with owner, impact assessment, approval, and rollback.
11. **Verify:** matching cohort, protocol, and equivalent load; compare distribution, bad-request count, errors, and SLOs.

### Table for Selecting Next Measurements

| Finding | Priority Hypothesis | Next Evidence |
| --- | --- | --- |
| High DNS p99; post-resolve connect steady | Resolver/cache/DNS path | Query logs, retrans, resolver latency, A/AAAA |
| High TCP connect p99; SYN retries | Route/firewall/NAT/return path | SYN/SYN-ACK captures, session logs |
| High TLS p99; stable TCP | Handshake RTT/crypto/cert/mTLS | TLS logs, SNI, cert, packets/CPU |
| High TTFB p99; network phases steady | Proxy/backend queue, DB, upstream retries | Trace spans, pending/worker pools |
| Download tail; client Window=0 | Receiver backpressure | Socket Recv-Q, process/disk, TCP window updates |
| Body transfer tail; SACK gaps + drops | Loss/congestion | Two-end captures, qdisc/interface counters |
| Only large responses stall over VPN | PMTU/ICMP filtering | PTB counters, tunnel overhead, TCP seq/ACK |
| Tail rises as request count drops | Sampling/outcome bias | Client errors, server counts, deadlines |

## 36. Interventions and Acceptance Criteria

| Verified Mechanism | Potentially Suitable Action | Re-Measurement / Limits |
| --- | --- | --- |
| Growing proxy queue | Pool, concurrency, backpressure/rate limit | p99 queue, throughput, errors/retries |
| Hot backend shard/lock | Distribute workload, optimize query/worker | Critical path, p99 by shard |
| WAN congestion/queue drops | Route/QoS/capacity or traffic smoothing | RTT, drops, loss, and microbursts |
| PMTU black hole | Tunnel MTU, ICMP PTB, TCP MSS clamp if appropriate | TCP/UDP, IPv4/IPv6, both directions |
| Receiver Zero Window | App reader/disk/proxy backpressure; buffer tuning after profiling | rwnd/Recv-Q, app SLO and RAM |
| Slow DNS resolver | Resolver capacity/cache/failover | DNS p99 per resolver, timeouts |
| Retry storm | Backoff/jitter, retry budgets, deadlines | Logical operation latency and attempts |
| Connection churn | Proper keep-alive/HTTP2 pooling | Connect/TLS p99, SNAT capacity |
| Metrics dropping timeouts | Fix instrumentation and denominator | Accurate bad-request rate/SLO, no false polish |

**Do not run `iperf3`, stress tests, edit qdiscs, change MTU/routes/sysctl, raise global timeouts, or restart proxies just to test a hunch.** Such actions destroy evidence or amplify user impact. During production incidents, prioritize read-only commands and bounded probes.

Acceptance must confirm **user experience improved** on the exact affected source/cohort, not just an internal metric's p99. If adding cache improves server p99 yet clients still time out on DNS, the job is incomplete. Compare under equivalent load/route, request size, outcome, deadlines, and SLOs; document rollback.

## 37. Tail-Latency Investigation Report Template

~~~text
Incident ID, timestamp, timezone, and comparison window:
User/operation/endpoint, error/timeout/deadline:
Latency SLI start/end, units, metric source, and outcome:
Histogram buckets/quantile method, p50/p95/p99/p99.9:
Request N, RPS, requests breaching SLO, error count:
Client region/ISP/device/IPv4-vs-IPv6/protocol/cohort:
DNS A/AAAA, actual source/destination, proxy/NAT/route:
Response/request size, connection reuse, HTTP version:
Client DNS/connect/TLS/TTFB/total timing:
Request ID/trace ID, logical operation ID, attempt IDs:
Retry/backoff/deadline, success/failure/cancel status:
Edge queue, app/DB/remote spans, critical path:
Sender/receiver TCP RTT, SACK/retrans, rwnd/cwnd:
Interface/qdisc drops, microbursts, PMTU ICMP, ACL/NAT logs:
Two-end PCAP: filter, timestamps, clock offset, loss counters:
Traffic mix, buckets, sample counts, instrumentation gaps:
Breakdown by endpoint, region, backend, and time:
Comparison of fast vs. slow requests under same conditions:
Hypotheses and falsifying tests:
Immediate mechanism; verified root cause if proven:
Approved mitigation, rollback, owner:
Post-fix results: p99/tail count/SLO/errors in same cohort:
Remaining risk and preventive monitoring:
~~~

### Example of an Insufficiently Supported Conclusion

> "Between 10:00–10:05, HTTP total p99 for `/checkout` rose from 400 ms to 2,500 ms, N=18,000, timeout rate 0.6%. It is unknown whether slow requests cluster in DNS, TCP, proxy, or backend; stage timings, request IDs, and network/release cohorts are needed. Insufficient evidence to attribute latency to the WAN."

### Example of a Scoped Conclusion Before Hop Confirmation

> "The ISP-X customer cohort showed TCP connect p99 rising to 1,800 ms from 10:00–10:10 while DNS p99 and backend processing stayed steady. Slow request IDs match client SYN retransmissions; server capture misses some SYNs while firewall aggregate drop counters rise. Pre-server TCP disruption is suspected, though filter/capture fidelity and per-flow matching rules must be checked before pinpointing the hop and declaring root cause."

## 38. Practice Exercises and Suggested Answers

### Exercise 1 — Mean Hiding the Tail

Out of 10,000 requests, 9,800 take 100 ms, 150 take 250 ms, and 50 take 3,000 ms. What are the mean and nearest-rank p99.9?

**Hint:** mean=(980,000+37,500+150,000)/10,000=**116.75 ms**; p99.9 at rank 9,990 falls in the **3,000 ms** group.

### Exercise 2 — p99 Does Not Mean 100% Good

Does p99=250 ms guarantee all requests finish under 250 ms?

**Hint:** No. In the dataset above, 0.5% of requests still sit at 3,000 ms. p99 marks the 99% position per the chosen definition.

### Exercise 3 — p99 from Few Samples

An endpoint has only 35 requests in 5 minutes and the dashboard shows p99=9 s. What do you report?

**Hint:** Report N=35, timeout/error count, raw tail samples, a wider window, and statistical noise; do not compare against a 50,000-request p99 as if equally reliable.

### Exercise 4 — Cumulative Histogram

Bucket ≤0.25 s holds 9,950 requests and bucket ≤3 s holds 10,000. How many requests fall in (0.25, 3] s?

**Hint:** **50**, because cumulative buckets must be subtracted, not summed.

### Exercise 5 — Averaging p99 Across Two Hosts

Instance A has p99=100 ms across 10,000 requests; instance B has p99=3 s across 100 requests. Can you take (100+3,000)/2 for system-wide p99?

**Hint:** No. You need raw observations or properly bucketed/weighted histogram merges. Averaging p99s does not produce the combined distribution's percentile.

### Exercise 6 — Decomposing Percentiles

Dashboard shows p99(total)=2,000 ms and p99(TCP connect)=100 ms. Can you claim p99(application)=1,900 ms?

**Hint:** No. Percentiles do not subtract linearly; align stage timings **of the exact same slow requests**.

### Exercise 7 — Curl Time Fields

Curl reports dns=0.008, tcp=0.055, tls=0.110, ttfb=0.450, total=0.520 s. Roughly how long elapsed from TLS completion to first byte?

**Hint:** 0.450−0.110=**0.340 seconds** (340 ms), not strictly 340 ms of server processing since upload, network, and proxy are included.

### Exercise 8 — Ignored Timeouts

2% of client requests time out while the server histograms only HTTP 200s, making server p99 look better than before. Is the system actually faster?

**Hint:** Unproven. The server measures only requests that arrived and succeeded; check client end-to-end/error metrics and the complete denominator.

### Exercise 9 — Retries Hidden in Attempts

A logical request retries after a 2 s timeout, waits 0.5 s, and the final attempt succeeds in 100 ms. If the server sees only 100 ms, roughly how long did the user wait?

**Hint:** At least ~**2.6 seconds** per assumptions, excluding other phases. Track logical operations and individual attempts separately.

### Exercise 10 — Coordinated Omission

A load generator sends a new request only after the prior request finishes. When the backend stalls for 5 seconds, what risk affects p99?

**Hint:** Arrival rate drops during the stall; closed-loop measurement can mask what independent arrivals experience. Document workload model, scheduling, and use bounded open-loop testing if authorized.

### Exercise 11 — ISP-Specific Tail

TCP connect p99 is elevated for only one ISP; backend handler time is steady and SYN retries rise. Where do you measure first?

**Hint:** Client↔edge/server SYN/SYN-ACK, DNS/route, NAT/firewall, return path, and capture fidelity for that ISP cohort; avoid blaming a specific router prematurely.

### Exercise 12 — Low Link Utilization

Link averages 40% yet RTT/transfer p99 spikes during batch windows and qdisc drops rise. Can congestion be ruled out?

**Hint:** No. Microbursts/policers/queueing can drive tails despite low averages; use appropriately granular counters and flow evidence.

### Exercise 13 — Zero Window

Slow download, client advertises TCP Window=0, server sends ZeroWindowProbes; client disk writer is slow. Is WAN packet loss proven?

**Hint:** No. The immediate mechanism is receiver-side TCP flow control; check app/disk/Recv-Q and check whether any prior loss occurred.

### Exercise 14 — Fan-Out

A parent request waits on 30 independent downstream calls, each with a 1% slow probability. Roughly what is the probability at least one call is slow?

**Hint:** 1−0.99^30 ≈ **26%**. Real systems often exhibit correlation across calls; this is an illustrative model.

### Exercise 15 — Rising TTFB p99

TTFB p99 rises by 2 s while DNS/connect/TLS p99 stay flat. Can you conclude the DB is slow?

**Hint:** Not yet. Check proxy queues, backend spans, app processing, upload, and first-byte return first. Blame the DB only when traces/logs prove it.

### Exercise 16 — Prometheus Histogram

Why must classic `histogram_quantile` by endpoint preserve the `le` label and run after aggregating bucket rates?

**Hint:** `le` identifies cumulative bucket upper bounds, letting `histogram_quantile` estimate quantiles from the merged distribution; averaging per-instance p99s does not reconstruct the distribution.

### Exercise 17 — SLO with Errors

SLO requires 99% of requests to succeed in ≤500 ms. Out of 10,000 requests, 50 succeed in 3 s and 100 time out. What is the good-request rate?

**Hint:** With 9,850 requests succeeding in ≤500 ms, the good rate is **98.5%**, missing the 99% target. Do not drop the 100 timeouts from the sample.

### Exercise 18 — Critical Path

A parent request runs three parallel spans of 100, 120, and 2,000 ms. Is the minimum total wait from the three spans 2,220 ms?

**Hint:** No. If launched concurrently and awaited together, elapsed time is governed primarily by the slowest 2,000 ms span plus overhead/queues; inspect the trace timeline.

## Key Takeaways

**Evaluating network performance with a single mean is insufficient:** clearly define the measurement and inspect **distributions, p50/p95/p99/p99.9, sample counts, errors, timeouts, and SLO-breaching requests**. Percentiles do not add or subtract linearly, instance p99s cannot be averaged, and histograms only estimate within buckets. To explain **tail latency**, trace down to **specific requests/flows**, slice by endpoint/region/protocol/ISP/backend, and correlate DNS–TCP–TLS–TTFB–total with proxy/backend traces, packet captures, TCP SEQ/ACK, RTT/retrans, queue/drop counters, and retries. Distinguish **network loss/congestion, PMTU, receiver zero window, queueing, backend processing, and measurement bias** before changing configurations. Deploy only approved remediations with rollback, then verify using **end-to-end latency distributions and real user experience** on the exact affected cohort.
