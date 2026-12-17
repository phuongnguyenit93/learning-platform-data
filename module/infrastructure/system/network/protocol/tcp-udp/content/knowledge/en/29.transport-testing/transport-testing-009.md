# Setting Pass Criteria for Correctness, Latency, Throughput, and Packet Loss

A TCP/UDP test is meaningful only when you define upfront what "passing" means. "Works," "fast," or "low packet loss" are subjective claims unless tied to a workload, measurement method, observation window, and acceptance thresholds. Before running a benchmark, specify how data correctness will be verified, at what boundaries latency is measured, what useful throughput must be achieved, and how packet loss is counted.

Four complementary groups of criteria work together:

- **Correctness:** whether arriving data is complete, intact, properly ordered, and processed without unintended duplication under application semantics.
- **Latency:** how long an operation takes; inspect percentiles such as p50, p95, and p99 rather than averages alone.
- **Throughput/goodput:** how many useful bytes or messages the system processes per unit of time.
- **Packet loss:** how many packets/datagrams fail to arrive at the receive point within the observation scope; for TCP, separate packet retransmissions from actual end-state application data loss.

After this lesson, you will be able to:

- Write pass criteria with clear thresholds, units, workloads, and measurement points.
- Distinguish latency, RTT, one-way delay, throughput, and goodput.
- Measure p50/p95/p99 and define how timeouts are handled in statistics.
- Measure TCP data integrity and UDP loss/duplication/reordering.
- Interpret TCP retransmissions without confusing them with application data loss.
- Design benchmarks with baselines, warm-up, multiple iterations, and fixed load.
- Choose appropriate tools and correlate results with packet captures.
- Write reproducible and explainable pass/fail reports.

## 1. All Four Criteria Must Be Measured Under the Same Workload

Do not measure latency at light load, throughput at saturation, and loss in a separate test, then combine them into a single verdict for the system. Every result must be tied to a concrete workload profile: payload size, connection count, send rate, duration, direction, and transport.

| Group | Question | Common Metrics | Evidence |
|---|---|---|---|
| Correctness | Did the receiver get the exact intended data? | Valid message count, checksum/hash, sequence gaps, duplicates, out-of-order | Payload verification and application logs |
| Latency | How long does an operation take? | p50/p95/p99, max, timeout rate, RTT | Client/server timestamps or RTT probes |
| Throughput | How much useful data is processed per second? | bit/s, byte/s, message/s, goodput | Confirmed bytes/messages at the application layer |
| Packet loss | Which packets/datagrams failed to reach the receiver? | UDP sequence loss, duplicates, reordering, TCP retransmissions | Sequence IDs, two-sided captures, transport counters |

A system can post high throughput while suffering terrible p99 latency due to queueing. It can also deliver zero final data loss over TCP while retransmitting heavily, raising latency and lowering goodput. With UDP, high send throughput does not prove the receiver actually got the datagrams.

## 2. Writing Pass Criteria Before Running Tests

A testable criterion needs at least:

1. **Workload conditions:** payload size, message rate, client/flow count, duration, and transport.
2. **Measurement point:** client API, server application, NIC/interface, or packet capture.
3. **Calculation method:** formula, units, time window, and timeout handling.
4. **Thresholds:** target values or upper/lower bounds.
5. **Scope of applicability:** environment, path, software version, and configuration.
6. **Repetition count:** number of runs and aggregation rules.

Example of an ambiguous criterion:

> The system must be fast and not lose packets.

Rewritten into verifiable conditions:

> With 100 concurrent TCP connections, 1 KiB request payloads, and 2,000 requests/second over 10 minutes, p95 request latency must not exceed 80 ms, p99 must not exceed 150 ms, goodput must reach at least 15 Mbit/s, and zero requests may fail hash verification or execute twice. Run 5 iterations after a 60-second warm-up; every run must meet the thresholds.

These numbers are purely illustrative examples of how to structure acceptance criteria. Real thresholds must come from product requirements, SLAs/SLOs, infrastructure capacity, and user experience goals.

## 3. Correctness: Received Data Must Match Application Semantics

Correctness is the baseline gate. A benchmark with high throughput yet corrupted data fails. Verification depends on TCP vs. UDP and the application protocol.

### 3.1. Checking Correctness Over TCP

TCP provides a reliable, ordered byte stream within a single connection. As long as the connection stays alive and the application reads the stream to completion, TCP handles retransmissions and byte reordering before delivering bytes to the application. That does not automatically guarantee application messages are valid or that business actions run only once.

Verify at the application layer:

- Sent and received message counts match per protocol.
- Every message carries a unique request ID or sequence ID.
- Parsed payloads match source data.
- Application hashes/checksums of large contents match at both ends.
- No messages are truncated due to broken framing.
- Retries do not trigger duplicate business side effects.
- EOF/reset mid-frame is flagged as an error rather than silently accepting partial payloads.

Example: the client sends 10,000 records with monotonically increasing IDs. The server logs IDs, validates schemas, and hashes payloads; at the end of the test, compare the sent ID set against the successfully processed ID set. TCP may retransmit packets underneath, while the application still receives an ordered byte stream.

### 3.2. Checking Correctness Over UDP

UDP does not guarantee delivery, ordering, or deduplication. If the application requires any of these properties, tests must measure them directly:

- Sequence IDs sent vs. sequence IDs received.
- Counts of missing, duplicate, and out-of-order datagrams.
- Payload hashes or checksums to catch corrupted content.
- Datagram sizes and IP fragmentation if any.
- Datagrams rejected by the application due to invalid schema or version.

Never use the byte count the sender handed to the socket as the byte count the receiver got. Record `sent_count` at the sender and `received_count` at the receiver, and use sequence IDs to spot gaps. If the sender emits 1,000 datagrams and the receiver gets 995, sequence-observed loss is 5/1,000 = 0.5%, assuming no sequence wrap or unintended ID collisions.

### 3.3. Hashes and Checksums Do Not Replace Authentication

Hashes like SHA-256 verify two copies of data match during a test. UDP and TCP checksums primarily detect transmission bit errors at transport; they do not prove the sender's identity and do not replace authentication. When tests include security requirements, verify MACs/signatures or TLS/DTLS/IPsec per architecture.

## 4. Latency: Defining Exactly What Is Measured

Latency is the elapsed time between a start event and an end event. Without defining both endpoints, two teams can report completely different numbers while testing the exact same system.

Common types:

- **Connect latency:** time from initiating connect until the TCP handshake finishes.
- **Request latency:** time from when the client starts sending a request until the full response arrives per application framing.
- **Server processing time:** time from when the server receives the full request until it finishes generating the response.
- **RTT:** time for a packet/echo request to reach the peer and return to the measurement point.
- **One-way delay:** transit time from sender to receiver; requires accurately synchronized clocks or shared measurement hardware.
- **Queueing delay:** time a packet/message waits in a queue before being serviced.

Never call RTT "one-way latency." Dividing RTT by two is only a rough estimate when both directions are nearly symmetric; asymmetric paths can have vastly different directional delays.

### 4.1. Use Percentiles Instead of Averages Alone

Latency distributions are typically skewed: most requests are fast while a few are very slow. Percentiles expose the tail:

| Metric | Meaning |
|---|---|
| p50 | 50% of samples have latency at or below this value; near the median |
| p90 | 90% of samples are at or below this value |
| p95 | 95% of samples are at or below this value |
| p99 | 99% of samples are at or below this value; captures tail latency |
| max | Slowest sample in the dataset; sensitive to outliers and sample size |
| timeout rate | Fraction of requests failing to finish within the deadline |

Example: p50 = 12 ms, p95 = 45 ms, p99 = 180 ms. The median looks snappy, yet the slowest 1% can cause noticeable stalls. Reporting only average = 20 ms hides tail latency.

Never drop timed-out requests from statistics. Report timeout counts separately and define how timeouts factor into latency distributions; counting only completed requests makes a system look faster by discarding the worst failures.

### 4.2. Example Latency Criteria

A sample test SLO table might read:

| Metric | Example Threshold | Window |
|---|---:|---|
| TCP connect p95 | ≤ 100 ms | 5 runs, 10 minutes each |
| Request latency p95 | ≤ 80 ms | steady workload |
| Request latency p99 | ≤ 150 ms | steady workload |
| Timeout rate | ≤ 0.1% | out of total issued requests |
| Server processing p95 | ≤ 30 ms | measured at server |

Adjust thresholds for network distance, deployment region, payload size, TLS, connection count, and user requirements. Do not apply identical p99 thresholds across a LAN, cross-region Internet, and mobile networks.

## 5. Throughput and Goodput

**Throughput** measures the amount of data or messages transferred/processed per unit of time. **Goodput** focuses strictly on useful application data, excluding protocol overhead and retransmitted data.

Basic formulas:

~~~text
throughput (bit/s) = total bits observed in measurement window / measurement duration

goodput (bit/s) = valid application payload bits received / measurement duration

message rate (msg/s) = completed messages / measurement duration
~~~

Example: a receiver processes 600 MiB of valid payload in 60 seconds:

~~~text
goodput = 600 MiB / 60 s = 10 MiB/s
        ≈ 83.9 Mbit/s
~~~

When comparing figures, specify MB vs. MiB and Mbit/s vs. MiB/s. 1 MB = 1,000,000 bytes; 1 MiB = 1,048,576 bytes. 1 Mbit/s = 1,000,000 bit/s.

NIC-level throughput may include Ethernet/IP/TCP/UDP headers and retransmissions depending on the measurement point. Application goodput should be computed from valid payloads actually processed by the receiver application. Differing numbers between the two are expected.

### 5.1. TCP Throughput

For TCP, throughput depends on:

- RTT and congestion window.
- Receive window and application read speed.
- MSS, MTU, packetization, and overhead.
- Packet loss, retransmissions, and congestion control.
- Concurrent connections and fairness across flows.
- CPU, memory copies, syscalls, TLS encryption, and storage/application processing.

Measuring TCP with iperf3:

~~~bash
# Server
iperf3 -s

# Client: single TCP flow for 30 seconds
iperf3 -c 192.0.2.20 -t 30 -i 1

# Client: four parallel flows
iperf3 -c 192.0.2.20 -t 30 -i 1 -P 4
~~~

iperf3 measures TCP transfer capacity at the transport layer. It is great for testing the path, but does not replace application benchmarks involving serialization, TLS, databases, or business logic. Compare single-flow vs. multi-flow to examine concurrency impact; do not run `-P 4` if the real workload uses one flow without explaining why.

### 5.2. UDP Throughput

For UDP, a sender can transmit faster than the receiver can receive or process. iperf3 lets you set the UDP sending rate:

~~~bash
# Server
iperf3 -s

# Client sending UDP at 20 Mbit/s target rate for 30 seconds
iperf3 -c 192.0.2.20 -u -b 20M -t 30 -i 1
~~~

Results must inspect both send/receive bitrates and reported datagram loss/jitter. Step `-b` up gradually to locate where loss or latency crosses thresholds. A high UDP sender rate does not imply the receiver achieved equivalent goodput.

## 6. Packet Loss: Defining the Measurement Point and Denominator

A loss percentage is meaningless unless you specify which packets are counted and at what point:

~~~text
loss_rate = lost_units / sent_units * 100%
~~~

`lost_units` can be UDP datagrams unseen at the receiver, missing sequence IDs, or packets absent at a capture point. These measurements are not interchangeable.

For UDP application tests, sequence IDs expose datagrams missing from the sent set. For TCP, the application typically experiences zero final byte loss if the connection finishes normally; TCP retransmits to recover. Thus, use retransmission rates, duplicate ACKs, SACK, and RTO as indicators of transport loss/congestion while verifying application correctness separately.

### 6.1. UDP Loss, Duplication, and Reordering

Suppose the sender emits sequence IDs 1 through 10,000. The receiver logs observed IDs:

- **Missing:** IDs that never arrive before the receive window closes.
- **Duplicate:** an ID appearing more than once.
- **Out-of-order:** an arriving ID smaller than the highest ID seen so far, yet part of the sent set.
- **Late:** an ID arriving after the application deadline; may be counted as loss for real-time workloads even though the datagram eventually arrived.

For real-time workloads, packets arriving past the deadline may be worthless. Report both network-observed loss and application-level deadline loss.

Sequence IDs must be wide enough to avoid wrapping during the test, bound to a specific test run/flow, and never reused unintentionally. If multiple senders share one receiver, each flow needs its own ID space or a `(flow_id, sequence)` pair.

### 6.2. TCP Retransmissions Are Not Application Loss

When TCP retransmits, the sender resends unacknowledged bytes. The receiving TCP stack discards duplicate bytes by sequence space before delivering the stream to the application. Therefore:

- High retransmission rates raise latency and cut goodput.
- The application can still receive a complete, ordered stream.
- If a connection resets or times out before completion, the application may receive only partial data.
- A capture at a single point may miss some retransmissions due to offloading, capture drops, or placement.

Never write "TCP packet loss = 0" merely because the application got all its data. Report "application data integrity passed" and "TCP retransmissions observed/ratio" separately.

## 7. Choosing Loss Thresholds by Application Type

No single loss threshold fits all systems. TCP file transfers prioritize full data completion; real-time UDP voice tolerates minor loss yet is highly sensitive to burst loss and jitter.

| Workload | Correctness | Latency | Throughput/Goodput | Loss |
|---|---|---|---|---|
| TCP file transfer | Final file hash must match | Completion time within budget | Minimum goodput | Monitor retransmissions; zero missing/corrupt files tolerated |
| TCP API | Valid response/schema, no duplicate side effects | p95/p99 and timeout rate | Requests/s at target load | Monitor retransmissions and failed requests |
| UDP voice/video | Valid sequences/payloads and codec behavior | One-way/RTT, jitter, and late packets | Required bitrate | Loss and burst loss over short windows |
| UDP telemetry | Valid records, gaps/duplicates detected | Arrives before freshness deadline | Messages/s or bytes/s | Missing/late ratio by sequence ID |

For example, voice/video might target under 1% average loss over a 60-second window, yet consecutive burst losses can still severely degrade quality. Real thresholds must account for codecs, jitter buffers, FEC, packetization intervals, and user experience.

## 8. Jitter and Burst Loss

For media and real-time workloads, average loss alone is insufficient. Two flows both experiencing 1% packet loss—one with evenly spaced single drops and the other dropping 20 consecutive packets—deliver dramatically different experiences.

Additional metrics to include:

- **Inter-arrival variation/jitter:** variation in arrival intervals between packets.
- **Burst length:** maximum consecutive lost datagrams or burst-length distribution.
- **Late arrivals:** packets arriving past playout/deadline.
- **Reordering depth:** how far out of sequence arriving IDs fall.
- **Windowed loss:** loss ratio over short windows, such as 1 second or 10 seconds.

Document the exact jitter algorithm used. "Jitter" has multiple definitions: inter-arrival variation, RTP estimator, or standard deviation. Never compare two jitter figures if the tools compute them differently.

## 9. Designing the Test Workload

A benchmark must reflect how the real application uses transport. Specify:

| Parameter | Example Fixed Values |
|---|---|
| Transport | TCP or UDP |
| Payload size | 64 B, 512 B, 1 KiB, 8 KiB, or realistic distribution |
| Connection/flow count | 1, 10, 100, or realistic client count |
| Send rate | requests/s or Mbit/s |
| Direction | One-way or bidirectional |
| Duration | Warm-up time and measurement duration |
| Concurrency | In-flight requests |
| Security | TLS/DTLS enabled or disabled |
| Endpoints | Same host, same LAN, cross-region, or mobile |
| Receiver behavior | Continuous reads, CPU work, disk writes, or queueing |

Never change multiple parameters at once when diagnosing causes. For example, if you raise flow count and payload size together, rising throughput or worsening latency cannot tell you which change was responsible.

## 10. Reproducible Benchmark Workflow

1. **Define the question:** testing link limits, transport behavior, or full application?
2. **Write acceptance criteria:** correctness, p95/p99 latency, goodput, loss, and timeout thresholds.
3. **Record baseline:** same hosts/route/workload prior to changes.
4. **Prepare environment:** check CPU, memory, NICs, MTU, routes, firewalls, and background traffic.
5. **Warm-up:** let connections, caches, and runtimes stabilize before sampling.
6. **Run target load:** keep payload, flow count, rate, and duration constant.
7. **Collect from both ends:** sender counters, receiver counters, application metrics, and captures if needed.
8. **Repeat:** run multiple iterations, logging every run's results and environmental conditions.
9. **Compute percentiles and deltas:** p50/p95/p99, goodput, missing/late packets, and retransmissions.
10. **Evaluate each criterion:** pass/fail independently; never let one strong metric hide a failing one.
11. **Investigate anomalies:** compare against baseline and gather independent evidence.
12. **Archive report:** exact command lines, tool versions, configs, timestamps, raw outputs, and conclusions.

If the environment exhibits time-of-day variance, spread runs across windows or interleave baseline/candidate paired runs to reduce background load bias. Never keep only the best run.

## 11. Measurement Tools and Their Roles

| Tool | Use For | Does Not Prove by Itself |
|---|---|---|
| iperf3 | TCP throughput, tool-measured UDP bitrate/loss/jitter | Business correctness, API latency, or full app behavior |
| ping | ICMP RTT and ICMP-level reachability | TCP port/service health or app latency |
| ss | Socket states, queues, and selected Linux TCP metrics | Packets reached the app or requests were processed |
| nstat | Host-wide network/TCP/UDP counters | Which specific connection incremented the counter |
| tcpdump | Packet capture at an interface | Anything outside the capture point or packets dropped by capture |
| Wireshark | Inspecting sequences, ACKs, retransmissions, UDP streams, timing | Root cause from heuristic labels alone |
| Application metrics | Request counts, latency, success/error, payload integrity | Packet-level cause without lower-layer telemetry |
| tc netem | Emulating delay, loss, duplication, reordering in a lab | Behavior of all production routers/ISPs |

A test suite usually needs multiple sources: e.g., iperf3 for capacity, application instrumentation for request latency/correctness, ss/nstat for socket/system state, and tcpdump when packet-level debugging is needed.

## 12. Example: Measuring TCP and UDP with iperf3

### 12.1. TCP Baseline

On the receiver:

~~~bash
iperf3 -s
~~~

On the sender:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 --json > tcp-run.json
~~~

Repeat under identical conditions at least several times. Record sender/receiver bitrates and retransmissions if output includes them. To compare multiple streams:

~~~bash
iperf3 -c 192.0.2.20 -t 30 -i 1 -P 4 --json > tcp-parallel.json
~~~

Do not treat the first second's output as representative steady state while connections and congestion windows are still warming up. Separate setup/warm-up from the measurement window when designing benchmarks.

### 12.2. UDP at Target Speed

~~~bash
iperf3 -c 192.0.2.20 -u -b 20M -l 1200 -t 30 -i 1 --json > udp-20m.json
~~~

Here:

- `-u`: use UDP.
- `-b 20M`: set target bitrate in iperf3 syntax.
- `-l 1200`: set datagram payload length per tool behavior.
- `-t 30`: run for 30 seconds.
- `-i 1`: print 1-second intervals.
- `--json`: export machine-readable output.

Step bitrate up or down gradually rather than jumping abruptly to uncontrolled load levels. Inspect receiver bitrate, datagram loss, and jitter. Keep datagram size compatible with MTU/path MTU to avoid unintended fragmentation; if fragmentation is the test goal, define it as a separate profile.

## 13. Controlled Simulation of Loss, Delay, and Reordering

In a Linux lab, `tc netem` can add network traits to a test interface:

~~~bash
# Add 20 ms delay with 5 ms variation
sudo tc qdisc add dev veth-test root netem delay 20ms 5ms

# Add 0.5% random packet loss
sudo tc qdisc change dev veth-test root netem loss 0.5%

# Add illustrative reordering rate
sudo tc qdisc change dev veth-test root netem delay 10ms reorder 10% 50%

# Remove qdisc after test
sudo tc qdisc del dev veth-test root
~~~

These commands target a lab interface `veth-test`; substitute the virtual interface created by your lab. `change` requires an existing qdisc. Running these on a physical or management interface can sever connectivity. Always verify the target interface and have a rollback plan before applying changes.

When adding loss, document which direction it affects. Attaching a qdisc solely to the sender's egress impairs only one direction. To emulate bidirectional loss, configure both endpoints or use a suitable intermediate router topology.

## 14. Example Sequence-ID UDP Collector

Measuring UDP loss at the application layer requires IDs so the receiver can spot gaps. The simple sample below illustrates a receiver reading datagrams prefixed with a 64-bit sequence number:

~~~python
import socket
import struct
import time

HEADER = struct.Struct("!Q")
PORT = 9300
EXPECTED = 10000
seen = set()
first_seen = None
last_seen = None
duplicates = 0
invalid_ids = 0
out_of_order = 0
highest_seen = None

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(("0.0.0.0", PORT))
sock.settimeout(0.25)
receive_deadline = time.monotonic() + 12.0

try:
    while time.monotonic() < receive_deadline:
        try:
            packet, peer = sock.recvfrom(2048)
        except socket.timeout:
            continue

        if len(packet) < HEADER.size:
            continue

        sequence = HEADER.unpack_from(packet)[0]
        if not 0 <= sequence < EXPECTED:
            invalid_ids += 1
            continue

        if sequence in seen:
            duplicates += 1
            continue

        if highest_seen is not None and sequence < highest_seen:
            out_of_order += 1
        highest_seen = sequence if highest_seen is None else max(highest_seen, sequence)

        now = time.monotonic()
        first_seen = now if first_seen is None else first_seen
        last_seen = now
        seen.add(sequence)
finally:
    sock.close()

unique_received = len(seen)
missing = EXPECTED - unique_received
loss_percent = missing * 100.0 / EXPECTED
print({
    "unique_received": unique_received,
    "missing": missing,
    "loss_percent": loss_percent,
    "duplicates": duplicates,
    "invalid_ids": invalid_ids,
    "out_of_order": out_of_order,
    "first_seen": first_seen,
    "last_seen": last_seen,
})
~~~

This illustrative collector is for a single run, assuming the sender emits sequence IDs from `0` to `EXPECTED - 1` without mixing multiple flows. Start the receive window before the sender begins transmitting; 12 seconds is an example timeout that must be tuned to your workload duration. The collector validates IDs within the valid range, counts duplicates, and flags datagrams arriving behind the highest sequence seen so far. For multiple flows, include a flow ID in the header and track separate sequence spaces per flow. At high rates, replace `set` with a bitmap/sliding window or high-performance collector to limit memory and CPU cost.

If a datagram arrives after the receiver exits, it is not counted. Therefore, the figure represents loss within the test's window/deadline, not necessarily permanent network drops.

## 15. Computing p50, p95, and p99 Properly

Suppose each request yields one latency sample in milliseconds. Sort samples ascending and select percentiles using a consistent rule. Different interpolation methods exist across tools, which can yield slightly different figures, especially with small sample sizes.

Python example using NumPy:

~~~python
import numpy as np

latencies_ms = [12.0, 13.5, 15.2, 18.0, 22.0, 25.0, 31.0, 42.0, 75.0]

for percentile in (50, 95, 99):
    value = np.percentile(latencies_ms, percentile, method="linear")
    print(f"p{percentile}={value:.2f} ms")
~~~

In reports, document the percentile method and sample count. Computing p99 from 100 samples depends on just a couple of tail points and is noisy; gather enough requests for meaningful percentiles. Set target sample counts prior to benchmarking.

Timeouts and failed requests must be reported separately. For example, 10,000 sent requests with 9,950 completed and 50 timed out yields a 0.5% timeout rate. Computing latency solely over the 9,950 successful requests makes p99 look artificially rosy by hiding the 50 failures.

## 16. Separating Network Latency from Application Latency

Total request latency can include:

~~~text
client encode + client queue
    + network transit
    + server receive/queue
    + server processing
    + response network transit
    + client decode
~~~

Measuring only from client send to client response arrival captures end-to-end request latency. To isolate server processing, add server timestamps at request arrival and response send boundaries. To measure one-way network delay, clocks at both ends must be synchronized accurately enough that clock error is smaller than the latency being analyzed.

Never subtract two timestamps from separate hosts without knowing clock offset. With a 20 ms clock skew, a 5 ms one-way delay measurement can look negative or severely distorted.

## 17. Throughput Under Increasing Load and Saturation Points

Systems typically exhibit a region where throughput scales nearly linearly before approaching saturation. Pushing offered load further causes:

- Useful throughput to plateau or even drop.
- Queueing delay and p95/p99 latency to surge.
- Timeouts and retries to rise.
- CPU or socket buffers to hit limits.
- UDP loss to climb rapidly as the receiver falls behind.
- TCP congestion control to throttle sending rates upon detecting congestion/loss.

Run stepped loads—e.g., 25%, 50%, 75%, 100%, 125% of expected load—recording throughput and tail latency at every step. Do not seek only peak throughput; acceptance typically requires hitting target load while keeping latency and error rates within bounds.

## 18. Evaluating Each Pass/Fail Gate Independently

Do not aggregate everything into a single passing score. Use independent gates:

| Gate | Example Pass Condition | If Failed |
|---|---|---|
| Correctness | 100% required records valid; hashes match; zero duplicate side effects | Stop performance evaluation; fix logic/framing first |
| Latency | Both p95 and p99 stay below thresholds at target load | Inspect queueing, RTT, server processing, and retries |
| Goodput | Receiver processes valid payloads at or above minimum rate | Inspect flow count, cwnd/rwnd, CPU, disk, and app bottlenecks |
| Loss | UDP loss/late rate below cap; TCP retransmissions within defined budget | Inspect path, MTU, queues, congestion, and receiver capacity |
| Stability | No rising error rate or degradation over run duration | Inspect memory, queue buildup, leaks, and connection churn |

Example acceptance configuration for a TCP API:

- Correctness: 100% valid responses among completed requests; zero duplicate side effects.
- Latency: p95 ≤ 80 ms and p99 ≤ 150 ms.
- Throughput: at least 2,000 requests/s at 1 KiB payload.
- Timeouts/errors: total timed-out or failed requests below 0.1%.
- Retransmissions: tracked and investigated if exceeding baseline/budget, though not substituted for correctness.

These numbers only illustrate acceptance structure. Product teams must derive real values from real requirements rather than copying example numbers verbatim.

## 19. Result Report Template

Every run should record:

| Field | What to Fill In |
|---|---|
| Test ID | Unique identifier for the run |
| Build/config | Commit, binary version, service configuration |
| Environment | Host, OS/kernel, CPU, NIC, route, MTU |
| Transport | TCP/UDP, TLS/DTLS if enabled |
| Workload | Payload size, flow count, request rate, duration |
| Warm-up | Warm-up duration before measurement |
| Correctness | Sent/received/valid/duplicate/missing/hash outcome |
| Latency | p50/p95/p99/max, timeout count, and sample count |
| Throughput | Sender rate, receiver rate, goodput, and units |
| Loss | UDP missing/late/reorder or TCP retransmission delta |
| Evidence | iperf3 JSON, app metrics, PCAP, ss/nstat snapshots |
| Verdict | PASS/FAIL per individual gate |

Do not save screenshots alone. Archive timestamped raw outputs, exact command lines, and configurations so others can reproduce the run. Where data contains IPs, payloads, or sensitive details, apply appropriate access and retention policies.

## 20. Common Benchmark Design Mistakes

- **Measuring only average latency:** conceals tail latency and timeouts.
- **Excluding timed-out requests from samples:** produces artificially good latency figures.
- **Treating sender throughput as goodput:** ignores receiver drops and invalid payloads.
- **Calling TCP retransmissions application data loss:** TCP may recover the complete byte stream.
- **Measuring UDP loss by sender bytes transmitted:** does not prove the receiver got them.
- **Omitting sequence IDs:** makes missing, duplicate, and reordered datagrams hard to spot.
- **Running only once:** vulnerable to background traffic, cache state, and system noise.
- **Skipping warm-up:** mixes startup overhead into steady-state figures.
- **Changing multiple variables at once:** prevents attributing which change drove the result.
- **Omitting payload size/flow count:** renders results incomparable and irreproducible.
- **Using ping as a stand-in for API latency:** ICMP and applications traverse different queues and processing paths.
- **Reporting average loss while ignoring burst loss:** masks real-time media impact.
- **Testing transport only:** a passing TCP connect or iperf run does not prove application correctness.

## 21. Checklist Before Declaring Pass

1. Acceptance criteria state numbers, units, workload, and measurement points.
2. Correctness is verified via IDs/hashes/schemas per application semantics.
3. Latency includes p50/p95/p99, sample count, and timeout rate.
4. Throughput separately states sender rate, receiver rate, and goodput.
5. UDP loss uses sequence IDs; duplicates, reordering, and late packets are reported separately.
6. TCP retransmissions are separated from application data loss.
7. Workload, payload size, flow count, and duration are fixed.
8. Warm-up and multiple iterations were performed.
9. Baseline and candidate ran under comparable conditions.
10. Evidence covers both application metrics and network tools where needed.
11. Each gate passes/fails independently; no averaging hides a failing gate.
12. Reports archive raw outputs, tool versions, configs, and timestamps.

## 22. Key Takeaways

Define pass criteria before running tests and bind every threshold to a workload, measurement point, formula, unit, time window, and repetition count. Correctness must verify payloads/messages at the application layer; TCP retransmissions do not equal lost application bytes, whereas UDP requires sequence IDs to spot missing, duplicate, reordered, and late datagrams. Latency should report p50/p95/p99 alongside timeout rates; throughput must distinguish sender rate from receiver goodput. Loss reports must specify transport and capture point. Use repeated runs, baselines, warm-ups, and multiple evidence sources; declare PASS only when every individual gate—correctness, latency, goodput, and loss—meets agreed thresholds.
