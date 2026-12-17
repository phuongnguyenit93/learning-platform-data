# Mean Latency, p95, p99, and Variability

In the `NETWORK_PROTOCOL_TCP_UDP` module, we examine how TCP delivers a connection-oriented byte stream and UDP delivers independent datagrams, along with their trade-offs in ordering, reliability, and latency. When measuring performance, looking only at average latency is usually not enough. A service can respond very quickly for most requests while still forcing a small group of users to wait a long time due to packet loss, retransmissions, full queues, server-side processing, or application scheduling.

To see the tail of the latency distribution clearly, you need to track **mean**, **p95**, **p99**, and **variability**. Mean describes the average level; p95 and p99 describe the thresholds at or below which 95% or 99% of samples fall; variability shows how much results fluctuate. These metrics help distinguish a system that is usually fast but occasionally slow from one with more consistent latency.

## 1. Where Is Latency Being Measured?

Before calculating means or percentiles, you must define the exact start and end points of the measurement. The term "latency" can refer to many different intervals:

| Metric | Start and End Points | What It Reflects |
|---|---|---|
| DNS lookup time | Start of name resolution until address result is obtained | Name resolution cost, caching, and path to DNS resolver. |
| TCP connect time | Start of `connect()` call until TCP connection is established | TCP setup time, typically influenced by RTT and network state. |
| TLS handshake time | Start of TLS negotiation until completion | Security setup cost, certificates, RTT, and cryptographic processing. |
| Time to first byte (TTFB) | Sending request until receiving the first response byte | Outbound network, queuing, server processing, and return network to the first byte. |
| Request/response latency | Start of sending request until full response is received per application protocol | Time to complete an operation that users or applications care about. |
| RTT | Sending a probe packet/request until receiving the corresponding reply | Round-trip time between two measurement points, including both outbound and return paths. |
| One-way delay | Time a packet leaves source until time it arrives at destination | One-way latency; requires sufficiently accurate clock synchronization between both ends. |

Do not compare two numbers with the same label if they were measured across different boundaries. For example, `ping` measures ICMP RTT; it does not measure full HTTP request processing time. Similarly, TTFB is not the same as total response download time.

### Network Latency vs. Application Latency

The time for a request to complete can include several components:

```text
Client sends
   |
   v
Outbound network
   |
   v
Queuing / data reception at server
   |
   v
Application / database / downstream service processing
   |
   v
Return network
   |
   v
Client receives full response
```

Measuring only from the client gives end-to-end latency and reflects real experience, but does not by itself reveal which component caused a slowdown. To find the root cause, add timestamps or traces at boundaries such as when the server receives the request, starts processing, finishes processing, and sends the response.

## 2. Mean (Average Latency)

The mean is calculated as the sum of measured values divided by the sample count:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i
\]

Here, `x_i` is the latency of the `i`-th sample, and `n` is the total number of valid samples according to the defined measurement rules.

For example, five requests have latencies of `10`, `12`, `13`, `15`, and `50` ms:

```text
Mean = (10 + 12 + 13 + 15 + 50) / 5
     = 100 / 5
     = 20 ms
```

The mean is easy to compute and useful for tracking overall trends. However, it is sensitive to very large values and can hide the experience of slow requests. In the example, four requests finished in 10–15 ms, yet the mean is 20 ms because one request took 50 ms.

The mean also does not tell you whether the distribution is tightly clustered or widely dispersed. Two systems with a 30 ms mean can behave very differently: one stays consistently around 28–32 ms, while the other is usually 10 ms but occasionally spikes to hundreds of milliseconds.

## 3. Percentiles: p50, p95, and p99

A percentile is a threshold in a sample distribution. **p95 = 100 ms** means roughly 95% of samples have latency at or below 100 ms and roughly 5% lie above that threshold, depending on the percentile convention used. Likewise, **p99 = 250 ms** means roughly 99% of samples are at or below 250 ms and roughly 1% lie in the slower tail.

| Metric | How to Read | Question It Helps Answer |
|---|---|---|
| p50 | Median; half of samples are at or below this threshold | How long does a typical request usually take? |
| p90 | 90% of samples are at or below this threshold | Where does the slowest 10% begin? |
| p95 | 95% of samples are at or below this threshold | At least roughly how long might the slowest 5% wait? |
| p99 | 99% of samples are at or below this threshold | Where is the slower tail of the distribution? |
| p99.9 | 99.9% of samples are at or below this threshold | How slow are very rare cases that may still have severe impact? |

Percentiles do not mean every request finishes within that threshold. If p99 is 250 ms, some requests can still take 1 second or time out. Therefore, examine percentiles alongside sample count, error rate, timeouts, and maximum value.

### Example: Low Mean but High p99

Suppose there are 100 requests with the following distribution:

| Requests | Latency |
|---:|---:|
| 90 | 20 ms |
| 5 | 40 ms |
| 4 | 100 ms |
| 1 | 600 ms |

The mean is:

\[
\frac{90\times20+5\times40+4\times100+1\times600}{100}=30\text{ ms}
\]

Using the nearest-rank method, p95 is `40 ms` and p99 is `100 ms`, while the maximum value is `600 ms`. If a dashboard displays only the 30 ms mean, viewers may miss that a subset of requests is much slower.

*Sample distribution illustration: most requests are fast, yet a high-latency tail exists.*

```text
Requests
90 | ██████████████████████████████████████████████████  20 ms
 5 | ███                                                 40 ms
 4 | ██                                                  100 ms
 1 | █                                                   600 ms
   +------------------------------------------------------------
```

## 4. Computing Percentiles from a Sample Set

A simple approach is to sort samples in ascending order and pick the element at the corresponding rank. Under the **nearest-rank** rule, the rank for percentile (p) is:

\[
r=\lceil p\times n\rceil
\]

Where `p` is expressed from 0 to 1. The element at position `r` (1-based) is the percentile under this rule.

For example, with 100 samples, p95 picks the 95th element and p99 picks the 99th element after sorting. Different percentile methods exist, especially when sample counts are small or the percentile falls between two samples. Some tools interpolate between values instead of using nearest-rank. Hence, when comparing results across tools, use the same definition or explicitly state the algorithm.

Python example using nearest-rank:

```python
from math import ceil

def percentile_nearest_rank(samples, p):
    if not samples:
        raise ValueError("At least one sample is required")
    if not 0 < p <= 1:
        raise ValueError("p must be in (0, 1]")

    ordered = sorted(samples)
    rank = ceil(p * len(ordered))
    return ordered[rank - 1]

latencies_ms = [10, 12, 13, 15, 50]

print("p50:", percentile_nearest_rank(latencies_ms, 0.50))
print("p95:", percentile_nearest_rank(latencies_ms, 0.95))
print("p99:", percentile_nearest_rank(latencies_ms, 0.99))
```

With only five samples, both p95 and p99 under nearest-rank fall on the largest sample. That result does not mean we have a good estimate of a real system's tail; it simply reflects too small a sample set. To evaluate tail latency, collect enough requests over a representative time window and workload.

## 5. Variability: Variance, Standard Deviation, and Jitter

Two services with the same mean can still deliver very different experiences if one has steady latency and the other fluctuates heavily.

### Variance and Standard Deviation

Variance measures squared dispersion around the mean. For a sample set, sample variance is commonly computed as:

\[
s^2=\frac{1}{n-1}\sum_{i=1}^{n}(x_i-\bar{x})^2
\]

Standard deviation is the square root of variance:

\[
s=\sqrt{s^2}
\]

Standard deviation shares the same unit as latency, e.g., ms, making it easier to interpret than variance. A small value indicates samples cluster near the mean; a large value indicates wider latency spread. However, in heavily skewed or long-tailed distributions, standard deviation can also be skewed by outliers.

### Jitter

Jitter generally describes variation in latency or arrival time between consecutive packets. There is no single formula used identically by every application. One simple way to track variation is computing the absolute difference between two consecutive samples:

\[
J_i=|d_i-d_{i-1}|
\]

Where `d_i` is the latency of the `i`-th sample. For real-time voice/video, protocols and tools may use their own interarrival jitter definitions; for instance, RTP uses a smoothed estimator based on the difference between send and receive transit intervals. When reporting jitter, explicitly state the definition or tool used.

Low jitter generally helps audio/video play back more smoothly. High jitter forces the receiver to use a larger buffer to absorb fluctuations, which in turn increases playback latency. If the buffer is too small, late packets may be dropped even though they eventually arrive.

## 6. Why Do p95 and p99 Matter for TCP?

TCP provides a reliable, ordered byte stream. When a segment is lost, TCP can detect it via duplicate ACKs or timeouts and retransmit it. Data arriving after a gap may have to wait for missing bytes to be recovered before the application receives the ordered stream. This can make a small percentage of requests significantly slower than the majority.

Factors that can increase TCP tail latency:

- **Higher RTT:** ACKs and responses take longer to make a round trip.
- **Retransmissions:** lost segments must be resent; loss detection and recovery wait times can stretch request duration.
- **Congestion control:** upon detecting congestion, TCP adjusts its sending rate; throughput and completion time can shift.
- **Small receive window:** a slow-reading receiving application or full buffer can throttle data in flight.
- **Head-of-line blocking within a stream:** later bytes cannot be delivered past a gap of lost bytes.
- **Connection setup:** if every request opens a new connection, handshake time adds to completion time; connection reuse changes measured results.

Not every request with high p99 is caused by TCP retransmissions. Server queues, databases, locks, garbage collection, schedulers, or downstream services can also produce tail latency. Correlate application metrics with packet captures.

## 7. Why Do p95, p99, and Jitter Matter for UDP?

UDP delivers independent datagrams and does not provide built-in retransmissions, ordering, or congestion control. Consequently, one datagram's latency may be low while another arrives late, out of order, or never arrives at all.

When measuring UDP, do not calculate percentiles solely over received datagrams while ignoring lost ones. Doing so introduces bias: lost samples have no recorded receive latency, even though packet loss itself may be the application's biggest problem. Report separately:

- Latency of received datagrams, including p50/p95/p99.
- Datagram loss rate relative to total datagrams sent.
- Jitter under the chosen definition.
- Rate of out-of-order or duplicate datagrams if tracked by the application.
- Request timeout or no-response rate.

If a UDP application adds application-layer ACKs and retransmissions, measure both first-attempt latency and total completion time after retries. A late datagram may no longer be useful if it misses its deadline, even if eventually received.

## 8. Proper Sampling: Clocks, Sample Size, and Conditions

### Use a Monotonic Clock for Durations

When measuring time on the same machine, use a monotonic clock with suitable resolution, such as `time.perf_counter_ns()` in Python. Monotonic clocks do not jump backward or forward due to system wall-clock synchronization.

```python
import time

start = time.perf_counter_ns()
send_request()
wait_for_complete_response()
elapsed_ms = (time.perf_counter_ns() - start) / 1_000_000
print(f"Request latency: {elapsed_ms:.3f} ms")
```

This example measures end-to-end duration inside the client process, from before sending until receiving the complete response as defined by `wait_for_complete_response()`. If the function waits only for the first byte, it measures time to first byte rather than full response completion.

Measuring one-way delay using timestamps on two hosts requires sufficiently accurate clock synchronization. Clock skew between two hosts can exceed the latency being measured. Without reliable synchronization, measuring RTT with a monotonic clock on a single host is usually easier to interpret.

### Collect Enough Samples and Keep Conditions Consistent

A meaningful measurement must specify:

1. **Sample count:** p99 requires far more samples than the mean to estimate the tail; a few dozen requests are insufficient for stable p99 conclusions.
2. **Warm-up period:** exclude or mark the startup phase if caches, connections, JIT, or pools have not stabilized; do not arbitrarily discard slow samples once measurement begins.
3. **Test load:** record concurrent clients, request rate, payload size, and run duration.
4. **Connections:** distinguish new connections from reused TCP connections; state whether TLS is included in the measured interval.
5. **Network path:** document both endpoints, route, Wi-Fi/Ethernet/VPN, and background load conditions.
6. **Errors and timeouts:** track separately; never silently drop failed requests from latency reports.
7. **Grouping:** segment by endpoint, protocol, region, request type, and payload size when groups behave differently.

### Choosing an Appropriate Measurement Window

Percentiles computed over a long window can hide brief slowdowns. Conversely, too short a window has too few samples and makes p99 fluctuate wildly. Track both short windows to catch transient incidents and longer windows to observe trends. Always display sample counts alongside percentiles.

## 9. Histograms and Aggregating Across Multiple Hosts

A histogram divides latency into buckets, e.g., `0–10 ms`, `10–20 ms`, `20–50 ms`, `50–100 ms`, `100–250 ms`, and `over 250 ms`. It shows how the distribution evolves over time and allows estimating percentiles without storing every individual sample, provided buckets have adequate resolution.

When aggregating across multiple workers or instances, do not average individual p95 or p99 values and treat that as the system-wide percentile. Percentiles are not linearly additive. Merge raw samples or histograms with compatible buckets, then compute percentiles on the combined distribution.

Example:

| Instance | Requests | Individual p95 |
|---|---:|---:|
| A | 10,000 | 40 ms |
| B | 1,000 | 200 ms |

The simple average of the two p95 values is 120 ms, which is not the p95 across all 11,000 requests. The combined distribution depends on the count and values of all samples from each instance. You must merge histograms or raw data to calculate it accurately.

Histogram buckets must be sufficiently granular in the region of interest. If the top bucket is `100 ms and above`, you cannot distinguish whether p99 is 110 ms or 2 seconds from that bucket alone. For systems with strict tail latency requirements, select buckets or histogram structures with high resolution in the tail.

## 10. Reading Metrics Together

No single metric fully describes performance. A dashboard should combine latency distribution, throughput, errors, and load levels:

| Metric | What to Watch | Interpretation When Increasing |
|---|---|---|
| Mean latency | Average time trend | May indicate broad degradation across many requests. |
| p95/p99 | Tail of distribution | A subset of requests is much slower; look for queues, retries, or slow tasks. |
| Standard deviation / jitter | Degree of fluctuation | Unstable network path or processing; inspect timing and breakdown. |
| Throughput | Useful requests or bytes per second | May drop due to congestion, resource limits, or retries. |
| Error / timeout rate | Share of incomplete requests | Latency of successful requests may look artificially good if errors are excluded. |
| CPU / memory / queue depth | Resources and pending work | May indicate overloaded server or workers. |
| TCP retransmissions | TCP data that had to be resent | Possible sign of loss or congestion; examine alongside RTT and windows. |

Example interpretations:

- Stable mean but rising p99: likely only a subset of requests is slowed by retries, queuing, or a specific backend.
- Both mean and p95 rising together: degradation may be broader, such as increased background load or RTT.
- Rising p99 alongside timeouts/loss: check network, retransmissions, and deadlines.
- Rising jitter while mean is nearly unchanged: latency fluctuates more even though the average has not shifted.
- Falling throughput while p99 rises: possible congestion, processing bottleneck, or queuing delay.

These are investigative hypotheses, not proof of root cause. Analyze over time and correlate logs, traces, and packet captures.

## 11. Comparing TCP and UDP Fairly

When comparing TCP and UDP, compare the same amount of work at the application layer. A TCP request/response benchmark includes ACKs, whereas measuring only one-way UDP datagram send time is not an equivalent measurement.

Align on:

- Same two endpoints, network route, and equivalent timing or load conditions.
- Same payload size and same definition of a completed request.
- Same start-to-finish measurement from send start until the application receives the result.
- For UDP, specify whether ACKs, retries, sequence numbers, and deadlines are included.
- For TCP, state whether connections are new or reused, and whether TCP and TLS handshakes are included.
- Record packet loss, timeouts, errors, and undelivered data—not just latency of successful samples.

If UDP has no ACKs, one-way measurement may show very low send time without revealing whether datagrams reached the target application. If the UDP application requires reliable delivery, measure until ACK receipt or task completion, including retry duration.

TCP incurs handshake overhead on the initial connection, while long-lived connections can serve many requests without repeating handshakes. A benchmark creating a new connection per request measures a different workload than a real application using connection pooling or keep-alive.

## 12. Observation and Diagnostic Tools

### ping and mtr

`ping` provides ICMP echo RTT if devices and firewalls permit it. It is useful for observing baseline variation and packet loss, but does not fully represent TCP/UDP or application processing. `mtr` combines traceroute and ping to track the path with per-hop response statistics; a hop not replying to ICMP does not necessarily mean it is dropping application traffic.

### iperf3

`iperf3` is primarily used to measure TCP throughput or UDP load, while also providing some loss and jitter metrics for UDP tests. It helps verify link capacity but does not replace application request latency measurement.

Examples:

```bash
# Server
iperf3 -s

# TCP throughput
iperf3 -c 192.0.2.20 -t 30

# UDP at 10 Mbit/s target rate, 1200-byte payload
iperf3 -c 192.0.2.20 -u -b 10M -l 1200 -t 30
```

Replace the example address with your test host. For UDP, check received bitrate, jitter, and lost datagrams. Increasing send rate beyond network capacity can raise loss without giving the application higher useful throughput.

### Wireshark and tcpdump

Wireshark helps inspect handshakes, retransmissions, estimated RTT, and per-flow traffic. Useful display filters:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.flags.syn == 1
udp
```

On Linux, you can capture packets by application port:

```bash
sudo tcpdump -ni any 'tcp port 443 or udp port 443'
```

A packet capture shows what appeared at the capture point. It does not directly tell you when the application finished processing the request; correlate capture timestamps with logs or distributed traces.

### Inspecting TCP State on Linux

```bash
# Detailed TCP info, potentially including RTT, RTO, congestion window, and retransmissions
ss -ti

# Established TCP connections
ss -nt state established
```

Displayed fields depend on kernel and socket state. Use them as supporting diagnostic evidence, not as a replacement for end-to-end application measurements.

## 13. Investigation Workflow for a p99 Spike

Suppose a dashboard shows the mean remains around 35 ms while p99 jumps from 120 ms to 900 ms. Investigate in order:

1. **Verify the measurement:** check whether start/end points, units, time window, sample count, or percentile algorithm changed.
2. **Segment requests:** break down by endpoint, region, instance, payload type, protocol, and connection state to see which group drives the slow tail.
3. **Check errors and timeouts:** determine whether failed requests were excluded from the latency histogram; compare timeout and retry rates.
4. **Check server resources:** CPU, memory, garbage collection, thread pools, event loop lag, queue depth, locks, and database query times.
5. **Inspect TCP:** check RTT, retransmissions, duplicate ACKs, RTO, receive window, and new connection creation timing.
6. **Inspect UDP:** check loss, jitter, out-of-order datagrams, timeouts, and application-implemented retransmissions.
7. **Correlate traces and packet captures:** align client send, server receive, server processing, and client response receipt timestamps to find where time increased.
8. **Run controlled load tests:** reproduce the load, change one factor at a time, and verify p95/p99 alongside throughput, loss, and errors.

For example, if p99 rises along with TCP retransmissions and RTT, the network path may be experiencing packet loss or congestion. If packet captures show data reaching the server on time while the interval from server receipt to response send grows, focus on queuing or application processing. If UDP shows high jitter while server processing is fast, variation may lie on the network path or in send/receive scheduling.

## 14. Common Interpretation Pitfalls

| Misconception | Correct Understanding |
|---|---|
| Low mean means every user gets fast service. | Mean can mask a very slow subset of requests; inspect p95, p99, and timeouts too. |
| p99 is the maximum latency. | p99 is the threshold not exceeded by about 99% of samples; a small fraction can still be slower. |
| Averaging p95 of two instances gives system p95. | Merge samples or compatible histograms and compute percentiles on the combined distribution. |
| p99 from a few dozen requests is representative. | The tail needs a sufficiently large sample size; show sample counts and avoid conclusions from tiny windows. |
| Jitter always has a single universal formula. | Definitions depend on tool and protocol; always state how it is computed. |
| Ping RTT equals HTTP request latency. | ICMP RTT excludes full setup, application processing, and HTTP response transfer. |
| Counting only successful requests makes latency cleaner. | Report timeouts/errors separately; omitting failed samples biases results. |
| Fast UDP sends mean fast UDP delivery. | Send duration does not prove datagram arrival; measure receipt or ACKs per app requirements. |
| TCP retransmissions are always the cause of high p99. | Queues, servers, databases, schedulers, and other factors can also raise tail latency. |

## 15. Key Takeaways

- Mean is the arithmetic average and can hide a slow tail.
- p50 is the median; p95 and p99 describe thresholds in the tail of the latency distribution.
- Percentiles are not maximums; always inspect sample count, timeouts, error rates, and max.
- Variance and standard deviation describe dispersion; jitter describes variation in latency or arrival times under a specific definition.
- Measuring one-way delay requires clock synchronization; RTT and end-to-end durations can be measured with a monotonic clock on one host.
- TCP retransmissions, RTT, congestion control, receive windows, and head-of-line blocking can increase tail latency.
- For UDP, report latency alongside loss, jitter, reordering, and timeouts; do not ignore lost datagrams.
- Never average individual p95/p99 values to produce an aggregate percentile; merge samples or histograms instead.
- Comparing TCP and UDP requires the same definition of a completed request and the same measurement conditions, including ACKs/retries if present.
- Use `ping`, `iperf3`, Wireshark, `tcpdump`, `ss -ti`, logs, and traces as complementary sources of evidence.

Measuring mean, p95, p99, and variability together reveals both typical speed and slow-tail requests. By clearly defining measurement boundaries, retaining errors/timeouts, and correlating metrics with packet captures and application traces, you can pinpoint the cause of TCP/UDP performance issues instead of looking at a single average number.
