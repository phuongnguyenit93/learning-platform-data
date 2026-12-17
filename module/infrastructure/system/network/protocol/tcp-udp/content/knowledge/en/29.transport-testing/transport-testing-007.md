# Load Testing, Soak Testing, and Resource Cleanup

TCP/UDP load testing must answer two distinct questions: how much traffic can the system process under defined conditions, and does the system maintain stable performance and resource health over extended runs? A short benchmark can post high throughput yet miss connection leaks, growing socket queues, held file descriptors, memory growth over time, or workers that fail to shut down cleanly.

A **load test** generates controlled traffic to measure capacity and behavior as clients, connections, packet rates, or bitrates scale. A **soak test** sustains a representative load over a long period to uncover cumulative bugs and degradation over time. Both require baselines, load caps, stop criteria, sender/receiver telemetry, and verifiable cleanup procedures.

After this lesson, you will be able to:

- Distinguish load tests, stress tests, spike tests, and soak tests.
- Build TCP and UDP workloads with controlled concurrency, connection rates, bitrates, and packet sizes.
- Structure tests into warm-up, ramp-up, steady state, ramp-down, and cleanup phases.
- Choose metrics for throughput, latency, loss, jitter, error rates, and system resources.
- Detect signs of socket/file descriptor leaks, connection churn, queue buildup, and memory growth.
- Design graceful shutdown for clients, servers, and load-generating workers.
- Verify that sockets, processes, timers, files, and test resources are released.
- Save results, reproduce experiments, and separate application limits from network limits.

## 1. Objectives and Test Types

### 1.1. Load Test

A load test applies traffic near the expected workload or ramps up to a target level to determine capacity and the onset of degradation. For TCP, load can be defined by concurrent connections, connection creation rate, requests/second, message size, and stream count. For UDP, also define datagram rate, payload size, and target bitrate.

A load test should answer:

- What throughput/goodput is achieved?
- How do p50/p95/p99 latencies change as load increases?
- At what level do error rates, timeouts, retransmissions, or UDP loss start rising?
- How are CPU, memory, socket queues, NIC queues, and file descriptors consumed?
- When load decreases, does the system return to baseline?

### 1.2. Stress Test

A stress test pushes the system beyond expected load to observe how it degrades, sheds work, and recovers. The goal is not generating maximum load at all costs, but identifying limits and overload behavior:

- Does the system apply backpressure or reject requests cleanly?
- Do queues grow without bound?
- Do clients retry simultaneously and trigger a reconnect storm?
- Does the server keep serving valid requests when a resource nears exhaustion?
- After load drops, does the system recover automatically or require a restart?

Run stress tests only in authorized environments with safety limits. Never direct over-capacity traffic at shared services or networks without planning and approval.

### 1.3. Spike Test

A spike test applies sudden load changes—for instance, jumping from 10 to 500 clients briefly and dropping back down. It reveals burst handling, queueing, autoscaling, accept backlogs, SYN processing, and how the application handles mass reconnects.

Spike tests differ from soak tests: they focus on immediate reaction to sharp swings rather than accumulation over many hours.

### 1.4. Soak Test

A soak test holds a representative workload steady over an extended period. Its purpose is uncovering issues that surface only after many cycles or resource accumulation:

- Gradually climbing file descriptor or socket counts.
- `CLOSE_WAIT`, `ESTABLISHED`, or UDP endpoints failing to drop after workload stops.
- Resident memory (RSS), heap, or native memory climbing steadily.
- Connection pools failing to return connections to idle state.
- Retained timers, tasks, goroutines, threads, or callbacks.
- Unbounded growth in queues, retry backlogs, or log buffers.
- Declining throughput or rising latency over time despite constant input load.

A meaningful soak test must include a teardown phase and cleanup verification. Simply running long and checking average throughput misses many resource bugs.

### 1.5. Quick Comparison

| Test Type | Load Profile | Primary Question |
|---|---|---|
| Load | Ramps to target level and holds | What are capacity and SLOs at expected load? |
| Stress | Pushes past expected capacity | How does the system degrade and recover? |
| Spike | Sharp, rapid rise and fall | How does the system handle bursts and reconnect storms? |
| Soak | Holds steady load for a long time | Are there cumulative bugs, leaks, or degradation over time? |

## 2. Designing TCP and UDP Workloads

### 2.1. Define the Workload Before Picking Tools

Do not start with a benchmark command and later guess what application it represents. Describe the workload first:

- Client count and concurrent connection count.
- Connection creation rate and average connection lifetime.
- Connection reuse ratio.
- Requests/messages per second and message sizes.
- Read/write ratio and transmission direction.
- For UDP: datagram size, PPS, bitrate, burst pattern, and deadlines.
- Idle durations, keepalive, timeouts, and retry behavior.
- Ratios of valid requests, errors, timeouts, and cancellations.

Two tests at the same bitrate can impose vastly different CPU loads if one uses large packets and the other uses small packets. Two tests with identical connection counts can also behave very differently if one holds long-lived connections while the other opens and closes constantly.

### 2.2. TCP Workloads

TCP tests can focus on one or more dimensions:

1. **Throughput on long-lived connections:** keep a few connections open and stream data continuously.
2. **Connection establishment:** open new connections at a defined rate; measure connect latency and handshake errors.
3. **Request/response:** send messages at representative sizes and rates; measure response latency.
4. **Connection churn:** open and close connections cyclically to test `TIME_WAIT`, ephemeral ports, and accept capacity.
5. **Concurrent sessions:** maintain target concurrent connections with realistic idle vs. active session ratios.

Do not substitute a long-running `iperf3` throughput test for connection churn or request/response tests. Each test answers a different question.

### 2.3. UDP Workloads

UDP tests must specify:

- Datagram payload size and actual packet size after headers.
- Target bitrate and packet rate.
- Paced vs. bursty traffic.
- Flow count, source/destination ports, and peer distribution.
- How loss, duplication, and reordering are detected.
- Acceptable jitter/latency deadlines for the application.
- Receiver buffers and application processing speed.

UDP lacks built-in congestion control comparable to TCP. The tool or sender must cap bitrate and ramp load in steps. Never run an unlimited UDP flood to "find capacity"; it can cause packet loss for unrelated services.

### 2.4. Representative and Boundary Profiles

Maintain at least two profiles:

- **Representative profile:** closely matches real packet sizes, concurrency, request rates, and idle behavior.
- **Boundary profile:** intentionally varies one factor such as PPS, connection count, or message size to locate limits.

State clearly which profile measures SLO compliance and which only probes limits. Never compare results from two different profiles as if they tested the same workload.

## 3. Phases of a Test Run

### 3.1. Preflight

Before generating load:

1. Confirm target endpoints, ports, interfaces, and environment.
2. Verify authorization, bitrate/concurrency caps, and the maintenance/test window.
3. Verify server, firewall, routes, and dependencies are ready.
4. Record baseline CPU, memory, socket counts, file descriptors, NIC counters, and latency.
5. Synchronize clocks or record clock offset if measuring one-way latency.
6. Prepare logging, metrics, packet captures, and stop conditions.
7. Verify both client and server can be shut down gracefully.

Preflight prevents hitting the wrong endpoint or generating heavy load without telemetry.

### 3.2. Warm-up

Warm-up brings the application, JIT compiler, connection pools, caches, TCP congestion windows, and monitoring systems into steady operating state. Exclude this phase from steady-state summaries when measuring sustained performance.

However, if the goal is measuring cold starts or first-connection behavior, measure warm-up separately rather than discarding it.

### 3.3. Ramp-up

Ramp-up increases load in steps rather than jumping straight from 0 to maximum. For example:

| Phase | Illustrative Target Load | Hold Duration |
|---|---:|---:|
| Step 1 | 10% | 2 minutes |
| Step 2 | 25% | 2 minutes |
| Step 3 | 50% | 3 minutes |
| Step 4 | 75% | 3 minutes |
| Step 5 | 100% | 5 minutes |

Percentages and durations are examples only. Choose values suited to known capacity and safety limits. At each step, monitor latency, error rate, CPU, queues, and drops. Halt ramp-up if thresholds are breached.

### 3.4. Steady State

Hold target load long enough for metrics to stabilize. Record interval metrics rather than only a final summary. For soak tests, steady state can span hours or longer depending on the resource lifecycles under inspection.

Do not strip latency spikes or error bursts from reports just because averages look good. Save percentiles and time series to expose changes over time.

### 3.5. Ramp-down and Cooldown

Lower load in a controlled manner, stop initiating new connections/requests, and let in-flight work finish or time out per policy. Record queue drain rates, connection closing, and how quickly the system returns to baseline.

Cooldown is particularly valuable for checking whether resources are released once load stops. A queue still growing during ramp-down or sockets lingering past expected lifetimes warrant investigation.

### 3.6. Cleanup and Post-check

After the workload stops:

- Confirm the generator is no longer emitting traffic.
- Confirm workers/tasks have exited.
- Close sockets and file handles via their proper owners.
- Wait for graceful connection teardown and note `TIME_WAIT` as a normal TCP state.
- Check queues, memory, file descriptors, timers, and processes.
- Safely stop captures/monitors and save result files.
- Compare resource usage after cooldown against the baseline.

Do not require `TIME_WAIT` counts to drop to 0 immediately. What must be verified is that no unexpected application resources remain held and TCP states decay according to OS timers and behavior.

## 4. Measuring TCP Load with iperf3

### 4.1. Server and Baseline

On the server endpoint:

```bash
iperf3 -s
```

On the client, run a TCP baseline with an explicit duration and reporting interval:

```bash
iperf3 -c 192.0.2.80 -t 60 -i 1
```

`192.0.2.80` is a documentation example address. Replace it with an authorized lab endpoint.

### 4.2. Reverse Mode and Multiple Streams

```bash
iperf3 -c 192.0.2.80 -R -t 60 -i 1
iperf3 -c 192.0.2.80 -P 4 -t 60 -i 1
```

`-R` measures server → client. `-P 4` creates four parallel streams. Increase stream count only when testing aggregate throughput or per-flow limits; do not treat multi-stream output as single-connection application performance.

### 4.3. Measuring Connection Churn Separately

`iperf3` focuses on data throughput across test streams; it does not fully model applications opening and closing thousands of short-lived per-request connections. To measure connection churn, use an application-appropriate workload generator or client harness capable of controlling:

- Connection creation rate (connects/s).
- Target concurrent connections.
- Lifetime per connection.
- Requests per connection.
- Keep-alive/pool policies.
- Clean close vs. error ratios.

Measure connect latency, handshake completion, error codes, `TIME_WAIT`, and ephemeral port usage over the same window.

### 4.4. TCP Metrics to Record

- Receiver throughput/goodput.
- Connect latency and request latency if running an application protocol.
- Retransmissions, RTT, `cwnd`, and receive window when reported by tools.
- Active/established connection counts.
- SYN backlog/accept queue and accept rate during connection-establishment tests.
- Per-core CPU, memory, file descriptors, and NIC counters.

## 5. Measuring UDP Load with iperf3

### 5.1. Rate-Limited UDP

```bash
iperf3 -c 192.0.2.80 -u -b 5M -l 1200 -t 60 -i 1
```

This example sets a 5 Mbit/s target bitrate, 1,200-byte test datagram length, and a 60-second run. Pick sizes aligned with PMTU and the workload. `-b` is the sender's target transmit rate; the receiver report indicates how much actually arrived.

### 5.2. Bitrate Ramping

Run distinct bitrate levels—such as 2 Mbit/s, 5 Mbit/s, and 10 Mbit/s—holding endpoint, packet size, and duration constant. Record receiver bitrate, loss, jitter, NIC drops, and CPU at each step.

If loss climbs sharply past a threshold, back off load and locate the bottleneck. Do not keep pushing merely to find an absolute ceiling when a shared environment shows signs of impact.

### 5.3. Reverse Mode and Packet Size

```bash
iperf3 -c 192.0.2.80 -u -b 5M -l 1200 -R -t 60 -i 1
iperf3 -c 192.0.2.80 -u -b 5M -l 256 -t 60 -i 1
```

The first command measures the reverse direction; the second alters datagram size. Keep all other variables fixed so you know whether changes came from direction or packet size.

### 5.4. UDP Metrics to Record

- Target send bitrate and actual receive bitrate.
- Datagrams sent/received, loss count, and loss ratio.
- Jitter estimate and the tool's definition.
- Packet size, PPS, and burst pattern.
- NIC RX/TX drops, socket receive errors, and capture drops.
- CPU/softirq and receiver queue depth.

UDP has no built-in transport retransmission. If the application implements its own sequence numbers or retries, log observed transport loss separately from application-level retries/recovery.

## 6. Choosing Tools by Question

| Question | Suitable Tool | Limitations to Keep in Mind |
|---|---|---|
| Network path TCP/UDP throughput | `iperf3` | Does not fully simulate application logic. |
| Connection rate, request/response, keep-alive | Application-layer load generator | Must ensure generator itself is not the bottleneck. |
| TCP handshakes, retransmissions, FIN/RST | Wireshark, `tcpdump` | Captures can drop packets or be skewed by offloading. |
| Socket states and queues | `ss`, `netstat`, PowerShell | Snapshots must be paired with time series. |
| File descriptors/processes | `/proc`, `lsof`, `Get-Process` | `TIME_WAIT` sockets typically no longer hold an application FD. |
| CPU, memory, and scheduling | `mpstat`, `pidstat`, Performance Monitor | Must be sampled per core/process over matching intervals. |
| NIC queues/drops/offloading | `ethtool`, adapter statistics | Counters vary by driver and vendor. |
| End-to-end UDP loss/jitter | `iperf3` UDP, RTP/RTCP, or sequence telemetry | Document algorithm, window, and measurement point. |

No single tool answers every question. Combine generators, application telemetry, kernel counters, and packet captures to separate network bottlenecks from endpoint bottlenecks.

## 7. Monitoring Resources During Tests

### 7.1. CPU and Memory

On Linux:

```bash
mpstat -P ALL 1
pidstat -p <PID> -u -r -d 1
```

Watch per-core CPU, user/system/softirq time, RSS, and process I/O. If a single core or softirq saturates, the generator may fail to produce target load or the receiver may fail to keep up with packets.

On Windows, use Performance Monitor or PowerShell to track process CPU/memory and adapter throughput. Monitor both generator and server processes; a saturated generator artificially depresses results.

### 7.2. Sockets and Connection States

Linux:

```bash
ss -s
ss -tan state established
ss -tan state time-wait
ss -tan state close-wait
ss -u -a -m
```

Windows:

```powershell
Get-NetTCPConnection | Group-Object State | Select-Object Name,Count
Get-NetUDPEndpoint | Measure-Object
```

Sample at consistent checkpoints: pre-test, post-warm-up, mid-steady-state, post-ramp-down, and post-cooldown. A single snapshot cannot show whether socket counts are climbing or draining.

### 7.3. File Descriptors on Linux

```bash
ls /proc/<PID>/fd | wc -l
```

You can also use `lsof -p <PID>` if installed and permitted. Track descriptor counts over time to spot upward trends. Inspect descriptor types (sockets, files, pipes, eventfd) to identify what resources are retained.

`TIME_WAIT` sockets do not necessarily appear in a process's FD list because the application already closed the socket handle while the kernel holds TCP state. Do not use FD count as a proxy for total TCP connection states.

### 7.4. UDP Receive Queues and NIC Drops

Linux:

```bash
nstat -az | grep -E 'Udp(In|Out|Rcvbuf|Sndbuf|InErrors)'
ip -s link show dev eth0
ethtool -S eth0
```

Record deltas of `UdpRcvbufErrors`, interface drops, and per-queue counters. If the application receives fewer datagrams while NIC counters show rising drops, loss may happen before the socket. If host captures show packets arriving while the application fails to process them, inspect socket queues, truncation, parsing, and read rates.

### 7.5. Queues and Backlogs

For TCP listeners, watch the accept queue and SYN-related counters. Inside the application, record input/output queue depths, in-flight requests, and rejected requests. Unbounded queues can cause memory growth during soak tests even when average throughput appears steady.

## 8. Detecting Leaks and Degradation Over Time

### 8.1. File Descriptor Leaks

Symptoms:

- FD count climbs with requests or elapsed time and never drops after completion.
- The application hits `EMFILE` or socket/file creation failures.
- `lsof` shows many lingering sockets or files of the same type.

Common causes include missing `close()`, exception paths skipping cleanup, callbacks holding references, or unfinished workers. Audit every success, error, timeout, and cancellation path.

### 8.2. Socket/Connection Leaks

Distinguish among:

- Rising `CLOSE_WAIT`: peer closed, but the local application has not closed its socket.
- Non-decreasing `ESTABLISHED`: connection pool or sessions are not being reclaimed, or workload remains active.
- High `TIME_WAIT`: may be normal under active closes/connection churn; compare against connection rate and port exhaustion errors.
- Rising UDP endpoints/sockets: the application may be creating new sockets per task without closing them as intended.

Never diagnose a leak from `TIME_WAIT` alone. Check process FDs, socket owners, remote tuples, connection creation rates, and post-cooldown trends.

### 8.3. Memory Leaks and Queue Growth

Track RSS/heap/native memory alongside queue depth. If memory grows during warm-up and then flattens, caches or pools may simply be warming up. If it grows continuously through steady state under constant load and does not drop after cooldown, investigate object retention, buffer pools, pending futures, retry queues, log buffers, and metric label cardinality.

### 8.4. Task, Thread, and Timer Leaks

Soak tests should monitor thread, goroutine, async task, timer, and pending callback counts. A completed connection or request should never leave orphaned workers or timers behind. Cancellation must release waiters and return buffers to pools promptly.

### 8.5. Throughput Degradation Over Time

If throughput drops while offered load remains constant, check:

- CPU throttling, thermal limits, or power limits.
- Memory pressure, garbage collection, and paging.
- Queue buildup, socket buffers, and NIC ring drops.
- File descriptor or ephemeral port exhaustion.
- Synchronous logging or blocked metric exporters.
- Connection pool exhaustion or wait contention.
- Retry storms and cascading timeouts.

## 9. Releasing Resources Properly

### 9.1. Ownership Rules

Every socket, thread, timer, buffer, and file should have a clear owner. The owner is responsible for closing it or transferring ownership. Avoid multiple components racing to close the same socket without coordination, or no component taking responsibility for cleanup.

With asynchronous I/O, buffers may only be reused after the API signals completion or its contract guarantees data has been copied. Closing a socket does not guarantee all callbacks/tasks have exited; wait for them to finish before freeing associated state.

### 9.2. Graceful Shutdown for TCP Clients/Servers

General shutdown workflow:

1. Mark the service/test as stopping and stop accepting new work.
2. Stop producers from creating new requests or connections.
3. Allow in-flight requests to complete within a bounded deadline.
4. Flush output queues if the protocol requires sending pending data.
5. Send FIN/close sockets according to application semantics; use `shutdown()` when half-close is needed.
6. Wait for readers/writers/callbacks to exit or cancel them via supported mechanisms.
7. Close socket handles exactly once and free buffers/timers/workers.
8. Account for sockets remaining in kernel states like `TIME_WAIT` and verify they decay over time.

Once the deadline expires, apply an intentional abort policy and log which requests may remain incomplete. Do not use RST/abortive close merely to make `TIME_WAIT` disappear.

### 9.3. Graceful Shutdown for UDP

UDP has no FIN handshake. Shutdown is typically an application-layer sequence:

1. Stop transmitting new datagrams.
2. Stop receiving or drain queued datagrams per policy.
3. Cancel associated timers, retry tasks, and workers.
4. Close the UDP socket.
5. Wait for workers to finish and release buffers/queues.
6. Confirm endpoint/socket counts and processes return to baseline.

If the protocol defines a session-close message, send it before closing the socket. Do not assume calling UDP `close()` notifies the peer that a logical session ended.

### 9.4. Using Context Managers / RAII

Python:

```python
import socket

def run_client(address):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(5.0)
        sock.connect(address)
        sock.sendall(b"health-check")
        response = sock.recv(1024)
        return response
```

`with` guarantees the socket is closed upon leaving the block, even if an exception occurs. Production applications need proper protocol framing and partial read/EOF handling; this example illustrates resource lifecycle only.

Python UDP:

```python
import socket

def send_probe(address, payload):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.sendto(payload, address)
```

C/C++ can use RAII wrappers for file descriptors/socket handles; Go uses `defer conn.Close()` right after a successful open; Rust uses ownership/`Drop`. Regardless of language, cleanup must run across success, error, timeout, and cancellation paths.

### 9.5. Stopping Generators and Monitors

Shut down in order:

1. Instruct the load generator to stop issuing new requests.
2. Wait for in-flight operations to finish or time out.
3. Stop workers and close generator sockets.
4. Confirm the generator process has exited.
5. Stop packet captures and metric collectors after flushing all data.
6. Ensure no stray helper processes, child processes, or test containers remain running in the background.

Prefer the tool's control channel or graceful signals. Force-terminate test-created processes only after a graceful shutdown deadline expires and you have verified the exact PID/process owner.

## 10. Post-Test Cleanup Verification

### 10.1. Post-Test Checklist

- Generator is no longer emitting TCP/UDP traffic.
- No pending requests remain and test queues are not growing.
- All test workers, threads, tasks, and timers have exited.
- File descriptors and process socket counts are near baseline or discrepancies are explained.
- UDP endpoints/socket counts returned to expected levels.
- Test-created TCP `ESTABLISHED`/`CLOSE_WAIT` connections are closed.
- `TIME_WAIT` entries remain within normal bounds and decay on schedule; do not expect 0 immediately.
- Memory, CPU, and queues return to baseline after cooldown.
- Capture files and JSON/log outputs are flushed, closed, and saved.
- No unplanned test servers or port listeners remain active.

### 10.2. Linux Post-Check

```bash
ss -s
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -u -a
```

For generator/server PIDs:

```bash
ls /proc/<PID>/fd | wc -l
ps -o pid,stat,etime,cmd -p <PID>
```

Replace `<PID>` with a PID you manage. Once a process exits, `/proc/<PID>` no longer exists; that is distinct from kernel `TIME_WAIT` sockets still lingering.

### 10.3. Windows Post-Check

```powershell
Get-NetTCPConnection | Group-Object State | Select-Object Name,Count
Get-NetUDPEndpoint | Measure-Object
Get-Process iperf3 -ErrorAction SilentlyContinue
```

If using a different process name, substitute the actual test process. Verify listeners/ports and process owners to confirm any dedicated test server has stopped if cleanup requires it.

### 10.4. Comparing Baseline, End-of-Test, and Post-Cooldown

Record three checkpoints:

| Checkpoint | Meaning |
|---|---|
| Baseline | State prior to load generation. |
| End-of-test | State immediately after the generator stops. |
| Post-cooldown | State after a defined wait for queues to drain and TCP timers to advance. |

If FD count rises at end-of-test yet returns to baseline after cooldown, work may simply have been finishing. If it climbs steadily across soak cycles and refuses to drop after cleanup, investigate a leak.

## 11. Sample Soak Test Plan

### 11.1. Goal

Test a TCP service maintaining 300 concurrent connections for 2 hours, each sending periodic small requests; then stop the clients and verify the server releases resources. Numbers are lab examples only and must be adapted to authorized capacity.

### 11.2. Phases

| Phase | Example Duration | Action |
|---|---:|---|
| Preflight | 5 minutes | Record baseline, verify endpoints and telemetry. |
| Warm-up | 5 minutes | Open a subset of connections, warm pools/caches. |
| Ramp-up | 10 minutes | Gradually scale to 300 connections. |
| Steady soak | 120 minutes | Maintain representative request rate and record interval metrics. |
| Ramp-down | 5 minutes | Stop new requests, drain in-flight requests, close connections gracefully. |
| Cooldown | 10 minutes | Watch sockets, FDs, memory, and queues return to baseline. |
| Post-check | 5 minutes | Save results and verify cleanup. |

### 11.3. Metrics and Stop Thresholds

Track throughput, request latency p50/p95/p99, error/timeout rate, active connections, `TIME_WAIT`/`CLOSE_WAIT`, FD count, RSS/heap, worker count, queue depth, per-core CPU, NIC drops, and retransmissions.

Define stop criteria upfront—for example, error rate exceeding SLO, p99 latency breaching limit, memory exceeding quota, FD usage nearing ceiling, rapidly climbing NIC/socket drops, or impact to other services. Thresholds must be set by system owners based on SLOs and capacity; do not treat example figures as universal standards.

### 11.4. Pass/Fail Criteria

A soak test can be considered passed when:

- Target load is sustained for the scheduled duration.
- Throughput and latency stay within SLOs.
- Error rates, retransmissions, or UDP loss/jitter remain within thresholds.
- FDs, memory, sockets, queues, and worker counts stay stable without unbounded growth.
- After ramp-down/cooldown, application resources are freed and test processes exit cleanly.
- Any remainder such as `TIME_WAIT` is explained by the TCP lifecycle and decays per expected timer behavior.

If any metric lacks data or the generator saturates before the server, the result is inconclusive for that target; do not mark it pass merely because the server logged no errors.

## 12. Sample UDP Soak Test Plan

### 12.1. Goal

Maintain a UDP stream at a bounded bitrate and representative packet size for 60 minutes to monitor loss, jitter, socket receive errors, and CPU. Never run at an unbounded rate.

Server:

```bash
iperf3 -s
```

Client:

```bash
iperf3 -c 192.0.2.80 -u -b 5M -l 1200 -t 3600 -i 10
```

This is a lab example at a 5 Mbit/s target rate for one hour with a 10-second reporting interval. Verify capacity and endpoint authorization before running. Consult `iperf3 --help` if your tool version has different options or limits.

### 12.2. Metrics

- Sender target bitrate and receiver bitrate.
- Datagrams sent/received, loss ratio, and jitter estimate.
- UDP receive buffer errors and NIC RX drops.
- Socket memory, CPU/softirq, process RSS, and queue depth.
- Capture drops if recording PCAPs.
- Datagram processing time and late packets if the application enforces deadlines.

### 12.3. Cleanup

Stop the client, wait for the final report, confirm the server stops receiving test datagrams, close application sockets, and stop the server if launched specifically for the test. UDP has no FIN; the peer cannot infer a session ended merely because the sender stopped transmitting.

## 13. Common Load Generator Design Mistakes

### 13.1. Generator Becomes the Bottleneck

If the client generator runs out of CPU, threads, or ephemeral ports, the server never sees the target load. Monitor the generator just like the server: CPU, memory, NIC, sockets, file descriptors, and error rates. Multiple generator hosts may be needed, in which case record aggregate load and prevent unintended overload.

### 13.2. Coordinated Omission

A closed-loop generator typically sends the next request only after the previous request finishes. When the server slows down, the generator automatically throttles its send rate; it omits the intervals when requests should have been issued but were delayed. Latency histograms can therefore severely underreport overload impact.

For workloads with independent arrival rates (open-loop), schedule sends on a target timeline and account for delayed or missed sends. Pick open-loop vs. closed-loop based on real production client behavior and state it explicitly in the report.

### 13.3. Retries Masking Errors

Automatic retries can make a request eventually succeed while hiding initial failure rates and amplifying load. Record attempt counts, retry counts, first-attempt success, final success, and total end-to-end request duration separately.

Use backoff, jitter, and a retry budget. For non-idempotent operations, use idempotency keys or refrain from automatic retries when it is unknown whether the request was already processed.

### 13.4. Unbounded Queues

A generator or server with unbounded queues keeps accepting work even when it falls behind. Soak tests will show memory climbing steadily over time. Use bounded queues, measure queue depth, and define overflow policies: block, reject, drop droppable data, or apply backpressure.

### 13.5. Failing to Close Resources on Error Paths

A test may run cleanly when all requests succeed yet leak sockets on timeouts or exceptions. Create test cases covering success, connect failure, partial read/write, cancellation, server close, timeout, and concurrent shutdown. Use `finally`, `defer`, RAII, or your language's ownership patterns to clean up every path.

## 14. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A 30-second benchmark proves multi-hour stability | Only soak tests expose cumulative bugs and degradation over time. |
| Lingering `TIME_WAIT` after a test means a socket leak | The kernel validly holds `TIME_WAIT` after the app closes the descriptor; check trends and other states. |
| Successful UDP `sendto()` proves the receiver got everything | You need receiver counters, sequence tracking, or loss-measurement tools. |
| An iperf3 throughput test simulates connection churn | iperf3 primarily measures data streams; use a dedicated generator for connection rates/request lifecycles. |
| Low server CPU means the test is valid | The generator, NIC, route, or firewall may be the bottleneck; measure both ends. |
| Adding workers always increases throughput | It can worsen contention, queueing, and memory; measure saturation points. |
| Stopping the generator finishes cleanup | Wait for workers/callbacks, close sockets, stop processes, and verify resources post-cooldown. |
| UDP needs FIN to close | UDP has no FIN; any session close is an application-layer convention. |
| Memory growth during warm-up is always a leak | Caches/pools grow until full then stabilize; leaks keep climbing and stay unreleased post-cooldown. |
| Retries make test results more reliable | Retries can mask initial errors and add load; report attempts and retries separately. |
| Every test must push to maximum capacity | The goal is answering controlled questions; stop at pre-defined safety thresholds. |

## 15. Self-Check

**Scenario 1:** A TCP throughput test hits its target in 60 seconds, yet after 90 minutes memory and FD counts rise steadily. What kind of test should be run and what should be monitored?

**Hint:** A soak test at representative load; monitor RSS/heap, FDs, socket states, queues, workers/tasks/timers, and post-cooldown trends.

**Scenario 2:** After stopping the client, `TIME_WAIT` connections remain, but the generator process exited and FD count returned to baseline. Can we conclude cleanup failed?

**Hint:** No. `TIME_WAIT` is a TCP state held by the kernel after close; watch it decay via timers. Verify there are no abnormal `ESTABLISHED`/`CLOSE_WAIT` sockets and that processes/FDs were released.

**Scenario 3:** A UDP sender pushes 20 Mbit/s, yet the receiver gets only 14 Mbit/s with rising loss. What should you do?

**Hint:** Step down the bitrate, inspect receiver CPU, NIC drops, UDP receive buffer errors, packet size/PMTU, and queues. UDP does not back off for congestion.

**Scenario 4:** A load generator issues a new request only after the previous response finishes. When the server slows down, the latency report looks better than expected. What phenomenon may be occurring?

**Hint:** Coordinated omission in a closed-loop generator. If the production workload is open-loop, issue requests on an independent schedule and record delayed/skipped sends.

**Scenario 5:** `CLOSE_WAIT` counts climb during a soak test. What should you inspect?

**Hint:** The peer sent FIN, but the local application has not closed the socket; inspect cleanup on success/error/timeout/cancellation paths and check connection ownership.

**Scenario 6:** The server logs no errors, yet generator CPU hits 100% and fails to reach target connections. Are results valid to claim server capacity?

**Hint:** No. The generator is the bottleneck; optimize or distribute load across additional generators and rerun with accurately measured offered load.

**Scenario 7:** A UDP soak test finishes, yet the peer still considers the logical session active. Why?

**Hint:** UDP has no transport FIN/connection close. If the application tracks sessions, it needs protocol-level close/timeouts and separate state cleanup.

## Conclusion

Load tests determine capacity at a defined workload; soak tests uncover cumulative faults and degradation under sustained load. A reliable workflow includes preflight, warm-up, ramp-up, steady state, ramp-down, cooldown, and post-check. Measure both TCP throughput/connection lifecycles and UDP bitrate/loss/jitter while monitoring generator, server, NIC, socket queues, file descriptors, memory, and workers. During teardown, stop new work, drain in-flight requests, close sockets by ownership, wait for tasks/callbacks to finish, and verify resources post-cooldown. Lingering `TIME_WAIT` within valid bounds does not prove a leak; distinguish it from `CLOSE_WAIT`, unclosed connections, held FDs, and port exhaustion. Save workloads, parameters, time series, stop thresholds, and cleanup outcomes so every test is reproducible and explainable.
