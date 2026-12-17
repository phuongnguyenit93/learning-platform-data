# Forming Hypotheses, Gathering Evidence, and Verifying Root Cause

## Lesson Objectives

After this lesson, you will be able to:

- Turn a vague network bug report into observable, measurable symptoms.
- Formulate multiple competing hypotheses across the application, socket, TCP/UDP, host, and middlebox layers.
- Select evidence that discriminates between hypotheses instead of collecting data indiscriminately.
- Design controlled experiments changing one factor at a time with pre-stated expected outcomes.
- Use logs, metrics, socket states, and packet captures to test hypotheses.
- Distinguish correlation from causation while actively recording disconfirming evidence.
- Confirm the root cause by reproducing, removing, and re-verifying after the fix.
- Write incident reports with clear confidence levels, observation limits, and next steps.

## 1. Why Form Hypotheses Before Investigating?

A report like "TCP is slow," "UDP loses packets," or "connections reset occasionally" does not adequately describe an incident. The same symptom can stem from many causes: the application has not sent data yet, a parser is waiting for an incomplete frame, the socket receive queue is full, congestion, packet loss, firewalls, NAT timeouts, unsuitable MTU, or server overload.

Starting by running dozens of commands or changing configs right away often produces piles of data without clarity on which data answers which question. A strong workflow starts from concrete symptoms, creates several testable hypotheses, and picks measurements that tell them apart.

For example, instead of writing "TCP does not work," describe it as:

> The client completes the TCP handshake to `server:8443`, sends a 2 KiB request, receives ACKs for all request bytes, yet receives no response within 5 seconds. The failure occurs only on connections reused after at least 10 minutes idle.

This description narrows the problem: the TCP handshake succeeded, request bytes were ACKed by the receiving TCP stack, and the failure correlates with idle connections. Still, it does not prove the server process read the request or that NAT is the cause. Hypotheses must be tested next.

~~~mermaid
flowchart TD
    A[Symptoms clearly described] --> B[Collect baseline and scope]
    B --> C[Form competing hypotheses]
    C --> D[Choose discriminating evidence]
    D --> E[Run controlled test]
    E --> F{Result matches hypothesis?}
    F -->|No| G[Eliminate or refine hypothesis]
    G --> C
    F -->|Yes| H[Seek independent confirming evidence]
    H --> I[Attempt to remove cause]
    I --> J{Issue vanishes and is reproducible?}
    J -->|No| C
    J -->|Yes| K[Document conclusion and monitor post-fix]
~~~

## 2. Defining Symptoms and Scope

Before forming hypotheses, identify precisely what failed, where it occurred, and under what conditions.

### Describing the Incident with Facts

Record:

- **Timing:** start, end, timezone, and timestamp source.
- **Blast radius:** one client, one subnet, one tenant, one server, or all traffic.
- **Endpoints:** source/destination IP, port, protocol, interfaces, and relevant routes.
- **Operation:** connect, send request, receive response, file transfer, streaming, or heartbeat.
- **Frequency:** deterministic, intermittent, bursty, after idle time, or only under high load.
- **Trigger conditions:** large payloads, high connection count, specific network zone, TLS, VPN, NAT, or specific app version.
- **Expected vs. actual outcome:** which bytes/packets should be sent, received, or acknowledged; exact timeout or error code.

Do not lump distinct errors into one generic symptom. "Connect timeout," "connection refused," "connection reset," "read timeout," and "missing UDP response" can happen at completely different stages.

### Distinguishing TCP Stages

| Stage | Question | Signs to record |
|---|---|---|
| DNS/route | Did the client find the right address and path? | DNS result, route, interface, next hop. |
| TCP connect | Did the handshake complete? | SYN, SYN-ACK, ACK, timeout, or RST. |
| TLS/application handshake | Is the upper-layer protocol ready? | TLS alerts, handshake messages, auth result. |
| Request write | Did the application send bytes? | Write calls, byte counts, payload segments. |
| Server receive | Did the TCP stack and process receive/read bytes? | ACK, socket queue, read logs, parser state. |
| Application processing | Was the request processed? | Worker queue, trace, exceptions, processing duration. |
| Response | Did the server generate and send a response? | Response logs, write queue, return-path segments. |
| Client receive | Did the client read the full response? | ACK, receive logs, framing, and timeouts. |

For UDP, there is no default transport handshake or ACK. Verify whether the application sent datagrams, whether datagrams reached the receiving socket, and whether the application protocol defines its own responses or sequence numbers.

## 3. Forming Competing Hypotheses

A solid hypothesis has three parts:

1. **Proposed cause:** what might be causing the failure.
2. **Observable prediction:** if this hypothesis holds, what we will observe in logs, metrics, or packet captures.
3. **Falsification condition:** what evidence would show the hypothesis does not fit.

Example hypothesis table for "TCP request hangs when reusing an idle connection":

| Hypothesis | Prediction if true | Evidence that can refute it |
|---|---|---|
| NAT/firewall purged idle state | First packet after idle fails to cross middlebox; state/timeout logs or two-sided captures show drop point | Middlebox still holds mapping and full request packets reach server. |
| Backend closed socket while pool kept connection | Backend capture/logs show FIN/RST or pool validation failed to evict stale connection | Backend confirms socket remains alive and received the request. |
| Server process did not read socket | Server TCP ACKs request yet no read/handler log appears; receive queue grows | Server logs confirm reading full frame and dispatching to handler. |
| Parser waits for incomplete frame | Byte count falls short of length-prefix/delimiter; parser state stays waiting | Capture and logs show a valid complete frame was parsed. |
| Worker pool is congested | Request was read yet queue wait climbs and workers saturate | Workers have spare capacity and requests process immediately. |
| Packet loss or congestion | Retransmissions, rising RTT, duplicate ACKs, or loss in captures/counters | Packets arrive and ACKs advance smoothly with no relevant congestion signs. |

Never lock onto a single hypothesis just because it sounds familiar or broke things before. Retain at least two plausible candidates until discriminating evidence arrives. Rank by blast radius, fit to symptoms, verification cost, and test risk.

### Using Hypotheses to Pick Measurements

If two hypotheses predict the exact same outcome at one capture point, that capture cannot tell them apart. Choose a measurement at another point or a different metric.

For example: "server has not read the socket" and "parser is waiting for missing frame bytes" can both result in no response. Checking TCP ACK only proves the TCP stack received bytes; read logs, parser state, or socket queues are needed to distinguish them.

## 4. Mapping the Path and Trust Boundaries

Sketch the path from client to server, including devices that can alter packets or hold state:

~~~mermaid
flowchart LR
    C[Client process] --> CS[Client socket / TCP stack]
    CS --> N[NIC / access network]
    N --> FW[Firewall / NAT]
    FW --> LB[Load balancer / proxy]
    LB --> S[Server NIC / TCP stack]
    S --> A[Server process]
    A --> W[Worker / application handler]
~~~

Not every system includes every component above. Draw the actual topology and mark:

- NAT locations and pre/post-translation tuples.
- TCP termination points: end-to-end vs. an L7 proxy opening two independent connections.
- Firewall rules, VPNs, tunnels, and inspection appliances.
- Capture interfaces on each host or middlebox.
- Where application logs, metrics, and trace IDs are emitted.
- Time sources and clock offsets when comparing across multiple hosts.

A diagram prevents falsely assuming that a packet seen on the client shares the same tuple or TCP connection as a packet seen on the backend.

## 5. Collecting a Baseline Before Reproducing

A baseline is data from a healthy run under the closest possible matching conditions. Without a baseline, it is hard to know whether current metrics are abnormal or just the system's normal profile.

Collect minimal baseline data:

| Category | Baseline items to record |
|---|---|
| Application | Version, request ID, latency, error rate, byte count, configured timeouts. |
| Host | CPU, memory, load, file descriptors, process/thread counts. |
| Socket | TCP state, send/receive queues, retransmissions, RTT, windows. |
| Network | Interface counters, drops, errors, bandwidth, routes, and MTU. |
| Middlebox | Connection counts, state table usage, timeouts, reset/drop counters. |
| Capture | Interface, filter, snap length, timestamp type, capture drop count. |

Example read-only commands on Linux:

~~~bash
ip addr
ip route get 192.0.2.20
ss -tinm
ss -s
ip -s link show dev eth0
~~~

Substitute `192.0.2.20` and `eth0` with your lab endpoint/interface. `ss -tinm` can show TCP metrics like RTT, retransmissions, and socket memory depending on kernel; `ip -s link` provides interface counters. These commands give point-in-time snapshots, so record timestamps and sample repeatedly when investigating transient incidents.

On Windows you can use:

~~~powershell
Get-NetTCPConnection
Get-NetAdapterStatistics
Get-Counter '\TCPv4\Segments Retransmitted/sec'
~~~

Performance counter names can differ by Windows version and OS locale. Verify counter existence before relying on them in automation.

## 6. Choosing Evidence That Fits Each Hypothesis

No single tool answers every question. Combine evidence across layers:

| Evidence source | What questions it answers well | What it cannot prove alone |
|---|---|---|
| Application logs/traces | Did the request enter a handler, which step failed, how long did processing take? | Which network hops packets traversed. |
| Socket state/queues | Which connections the host holds, whether queues are growing. | State tables on external NATs/firewalls. |
| Packet captures | Which packets/flags/sequences appeared at the capture interface. | Whether the process read or processed payload. |
| Interface counters | Whether the NIC/interface saw drops/errors. | Which specific packet dropped without correlated captures. |
| Host metrics | Whether CPU, memory, workers, or FDs saturated. | The sole cause of a failed request. |
| Middlebox logs | Which device logged a reset/drop/expiration for a flow. | Endpoint behavior if logs are missing or uncorrelated. |
| Active probes | Whether the current path connects/responds now. | Historical incidents or real application workloads. |

### Examples of Selecting Evidence

- Suspecting **port not listening**: inspect listeners on the server and capture SYN/RST near the server.
- Suspecting **packet loss**: capture the same flow at sender and receiver, inspect capture drops, retransmissions, and interface counters.
- Suspecting **zero receive window**: check ACK/window values in captures and the receiver's socket receive queue.
- Suspecting **parser waiting for frame**: compare byte counts, length-prefix/delimiters, and parser state.
- Suspecting **NAT idle timeout**: compare packets pre/post-NAT along with logs/conntrack timers; reproduce across different idle durations.
- Suspecting **UDP datagram drops**: embed application-layer sequence numbers, compare sent/received counts, and check socket receive drops.

## 7. Collecting Targeted Packet Captures

Start captures before reproducing and keep enough flow context. Avoid capturing only the final packet or filtering solely for RST before you understand the event sequence.

Example capturing a TCP flow on Linux:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  'host 192.0.2.20 and tcp port 8443' \
  -w incident-client-side.pcap
~~~

Capturing UDP:

~~~bash
sudo tcpdump -ni eth0 -nn -s 0 \
  'host 192.0.2.20 and udp port 9000' \
  -w incident-udp.pcap
~~~

Record interface, filter, start/end time, host, timezone, timestamp source, and packet-dropped stats when stopping the capture. With sensitive data, restrict capture duration, access permissions, and PCAP retention.

When comparing two hosts, synchronize clocks or record clock offsets. Otherwise, timestamp ordering across captures can mislead. For TCP, correlate segments by tuple and sequence range; for UDP, embed application-defined message IDs/sequence numbers in payloads.

### Reading TCP Signals

| Signal | Hypothesis to check |
|---|---|
| Repeated SYNs, no SYN-ACK | Route, firewall drop, server down, listener, or SYN backlog. |
| SYN gets immediate RST | No listener or a device actively rejecting with reset. |
| Handshake completes with no payload | Client not sending yet, TLS/app handshake waiting, or wrong capture point. |
| Repeated payload with same sequence range | Retransmissions; inspect ACKs, loss, and capture drops. |
| ACK advertises window 0 | Receiver not consuming fast enough or receive buffer full. |
| Payload ACKed yet no response | Check process read, parser, workers, app logic, and response path. |
| FIN/RST appears | Determine direction, first capture point of appearance, and close reason. |

### Reading UDP Signals

UDP has no default transport ACKs, sequence numbers, or retransmissions. A sender capture showing datagrams does not prove the receiver got them. Rely on application-layer message IDs, sequence numbers, and responses/telemetry when diagnosing loss, duplicates, or reordering.

If datagrams appear at the sender yet are absent at the receiver, check routes, ACLs, NAT mappings, MTU/fragmentation, NIC counters, kernel receive queues, and capture drops. If datagrams reach the receiver interface yet the application ignores them, check socket bind, receive buffers, process scheduling, and parsers.

## 8. Designing Controlled Experiments

A good experiment changes one primary factor at a time, with a clear baseline, duration, and pre-stated predicted outcome.

Example testing the hypothesis "middlebox idle timeout causes the connection pool to reuse stale sockets":

1. Open a new connection and send one successful request.
2. Leave the connection idle briefly, e.g., 30 seconds; send a second request.
3. Repeat with increasing idle durations, e.g., 2 minutes, 5 minutes, and 10 minutes.
4. Capture on client and server; log pool, endpoint, and middlebox state if available.
5. Compare the first packet after idle, RST/FIN, retransmissions, and responses.
6. Repeat using a fresh connection per request to verify whether failure depends on reuse.
7. If possible, adjust only pool idle eviction or the middlebox timer in an authorized test environment and repeat.

If only reused connections past a fixed idle threshold fail while fresh connections work, the stale-state hypothesis gains support. Even then, pinpoint which device closed or purged state using captures/logs at the appropriate boundaries.

### Experiment Matrix

| Test variable | Values compared | Held constant |
|---|---|---|
| Idle duration | Short / medium / long | Same client, server, request, and route. |
| Connection reuse | Reused / fresh connection | Same payload and load timing. |
| Payload size | Small / medium / large | Same protocol, concurrency, and path. |
| Concurrency | 1 / 10 / 100 sessions | Same duration and payload. |
| Network impairment | Baseline / delay / loss | Change only one `netem` parameter per run. |
| Protocol | TCP / UDP | Same endpoints and conditions, interpreting metrics per protocol semantics. |

Do not alter timeouts, MTU, firewalls, payloads, and worker counts simultaneously. If the bug disappears after multiple simultaneous edits, you cannot tell which change mattered.

## 9. Using Active Test Tools Within Their Scope

Active tools help separate transport errors from application errors, yet each proves only one slice:

- `ping`: tests ICMP echo between two points when ICMP is allowed; does not prove TCP/UDP ports work.
- `nc`/`ncat`: tests opening a TCP connection or simple send/receive; does not fully test TLS or application protocols.
- `curl -v`: observes DNS, TCP connect, TLS, and HTTP stage by stage.
- `openssl s_client`: tests TLS handshakes against TLS endpoints.
- `iperf3`: measures TCP throughput or UDP bitrate/loss/jitter in synthetic workloads.
- `traceroute`/`tracepath`: provides clues on path and MTU, though routers may ignore probes.

Example testing TCP port and TLS:

~~~bash
nc -vz 192.0.2.20 8443
openssl s_client -connect 192.0.2.20:8443 -servername service.example
~~~

`192.0.2.20` is a documentation example; substitute an authorized test endpoint. If the service does not speak TLS, `openssl s_client` is inappropriate. A successful `nc` connect only confirms the TCP handshake, not that the server processes requests correctly.

## 10. Verifying Hypotheses and Seeking Disconfirming Evidence

Testing is not merely collecting data that agrees with your guess. Define upfront what observations would force you to abandon a hypothesis.

Example:

**Hypothesis:** the firewall drops TCP state after 5 minutes idle.

- Prediction: connection reuse after >5 minutes idle fails; captures before the firewall show packets while captures after the firewall do not; firewall logs record corresponding expiration/drop entries.
- Disconfirming evidence: the firewall still holds state and packets pass through; the server capture receives the full request; failures also occur on fresh non-idle connections.
- Additional test: test a flow bypassing that firewall or vary idle duration systematically in a test environment.

If evidence contradicts a hypothesis, update your table rather than forcing the data to fit your initial guess. A "did not reproduce" result must still document test conditions, trial counts, and confidence; it does not prove the bug does not exist.

### Avoiding Confirmation Bias

- Write down predictions before running the test.
- Preserve packets/logs that contradict your hypothesis.
- Maintain at least one competing hypothesis.
- Choose tests capable of distinguishing between two hypotheses.
- Change only one variable at a time.
- Have a peer review conclusions on high-impact incidents.

## 11. Confirming Causation Through Intervention

A correlation such as "errors happen when CPU is high" does not prove CPU caused the errors. To raise confidence, perform a controlled intervention:

1. Identify the suspected variable that can be changed safely.
2. Record a pre-change baseline.
3. Change one variable in a test environment or approved maintenance window.
4. Check whether symptoms change exactly as predicted.
5. Restore the original value to see if the bug returns, if re-triggering is safe and appropriate.
6. Verify the change does not merely mask symptoms via excessive timeouts or buffers.

For example, if increasing `SO_RCVBUF` reduces errors, that suggests the receive queue is involved—yet does not prove it is the root cause. The application might be reading slowly, and a bigger buffer simply delays filling up. Measure read rates, queue occupancy, worker latency, and CPU to understand the underlying mechanism.

Never modify firewalls, routes, MTUs, or rate limits in production without authorization and a rollback plan. In labs, record both change commands and restore commands so results stay reproducible.

## 12. Distinguishing Root Cause from Contributing Factors

An incident often requires multiple conditions aligning. For example:

- NAT idle timeout purging the mapping is the direct cause.
- Connection pool retaining sockets longer than that timeout causes the app to reuse stale sockets.
- Missing safe retries exposes the error to end users.
- Missing pool-age metrics delays detection.

There does not have to be a single factor. Classify findings in reports:

| Category | Meaning | Example |
|---|---|---|
| Direct cause | Event making the operation fail | Mapping was deleted prior to the next request. |
| Trigger condition | Condition enabling the cause | Connection had no traffic for 8 minutes. |
| Contributing factor | Makes failure likelier or amplifies impact | Pool fails to evict connections by idle age. |
| Detection factor | Slows or speeds awareness | Missing close-reason logs and stale-reuse counters. |
| Mitigation | Limits impact without removing root cause | Reconnecting and retrying idempotent requests. |

This breakdown helps teams pick balanced fixes: tuning timers, pool policies, recovery protocols, observability, or several layers combined.

## 13. Example: Investigating UDP Datagram Loss

Suppose an application sends 10,000 UDP datagrams yet the receiver processes only 9,700. You cannot immediately conclude 300 datagrams vanished on the network.

Hypotheses:

| Hypothesis | Evidence to collect |
|---|---|
| Sender did not actually send all of them | Sender send counters, return values, application sequence numbers. |
| Packets lost in transit | Sender and receiver captures, capture drops, router/NIC counters. |
| Datagrams fragmented and a fragment dropped | Datagram size, MTU, IP fragmentation, and ICMP feedback. |
| Kernel receiver dropped due to full socket buffer | UDP receive queue, socket drop counters, process read rate. |
| Process received yet parser discarded them | Application receive count, parse errors, and sequence gaps. |
| Duplicates/reordering skewed counters | Message IDs, sequence numbers, and dedup/reorder rules. |

Test design:

1. Embed an incrementing sequence number inside each datagram payload.
2. Record datagram and byte counts sent by the sender.
3. Capture simultaneously on sender and receiver.
4. Record socket receive drops and datagrams read by the process.
5. Run a baseline at low bitrate, then step bitrate up gradually.
6. Repeat with smaller datagrams to check MTU/fragmentation.
7. Compare sequence gaps across every observation point.

If the sender capture has all packets while the receiver capture misses some, inspect the network path or receiver capture drops. If the receiver capture has all packets while the process reads only 9,700, focus on kernel receive queues, scheduling, and parsers. If the process reads all packets yet the app records fewer, the bug lies downstream of socket receive.

## 14. Example: Investigating Low TCP Throughput

Suppose a TCP transfer hits 20 Mbit/s when the link is expected to support 1 Gbit/s. Do not immediately blame congestion control or a faulty NIC.

Competing hypotheses:

- High RTT prevents a single flow from filling the bandwidth-delay product.
- Packet loss forces TCP to shrink its congestion window and retransmit.
- Receive window or socket buffers cap in-flight data.
- Server/client CPU or encryption is the bottleneck.
- NIC/interface negotiation or shaping caps the rate.
- Application reads/writes in tiny chunks or workers block.

Evidence to cross-check:

- Single-flow and multi-flow `iperf3` under identical conditions.
- RTT, retransmissions, congestion window, and receive window.
- User/system CPU, NIC throughput, drops/errors.
- Socket send/receive queues and application consumption rate.
- Two-ended captures to spot retransmissions, window updates, and transmission pauses.

If multiple streams improve aggregate throughput dramatically, a single flow may be constrained by RTT/window/congestion behavior—yet gather further measurements before concluding. If multiple streams also stay low while server CPU hits 100%, the CPU-bottleneck hypothesis takes priority.

## 15. Managing Timelines and Timestamp Quality

Correlating logs and captures across multiple hosts requires timestamps with known timezones and clock offsets. NTP/chrony typically suffice for standard server synchronization; PTP/hardware timestamping helps when high precision is needed and supported by infrastructure.

When clocks cannot be synchronized:

- Use monotonic clocks to measure durations within a single process.
- Use RTT measured on one host when appropriate for the question.
- Correlate packets via sequence numbers, request IDs, or payload fingerprints instead of relying purely on timestamps.
- Explicitly note that one-way delay between two hosts cannot be determined precisely.

Do not treat nanosecond-formatted timestamps as proof of nanosecond clock accuracy. Document time sources, estimated offsets, and capture drops in the report.

## 16. Verifying After the Fix

Once the cause is identified and fixed, verify that the change addresses the exact failure mechanism without introducing regressions:

1. Re-run the exact failure scenario with matching payload, concurrency, idle duration, and topology.
2. Compare against the pre-fix baseline.
3. Confirm the directly related metrics changed as predicted, e.g., stale connection reuse disappeared or receive queues stopped filling.
4. Test boundary cases: high load, fresh connections, long-lived connections, large payloads, and slow peers.
5. Monitor error rates, p95/p99 latency, retransmissions, drops, and resource usage after rollout.
6. Verify that rollback or recovery procedures have been tested and are executable.

A change that makes an error vanish in one run does not prove the root cause is fixed. Repeat across multiple runs, exercise trigger conditions, and monitor post-deployment.

## 17. Investigation Log Template

Use the following template for each incident:

~~~text
Incident ID:
Time (UTC):
Owner / team:

Observed symptoms:
Scope / blast radius:
Endpoint / protocol / port:
Reproduction conditions:
Expected outcome:
Actual outcome:

Topology and capture points:
Clock source / offset:
Application logs / trace IDs:
Socket state / host metrics:
Packet captures / drop counters:
Middlebox logs:

Hypothesis A:
- Prediction:
- Supporting evidence:
- Disconfirming evidence:
- Test result:

Hypothesis B:
- Prediction:
- Supporting evidence:
- Disconfirming evidence:
- Test result:

Confirmed root cause:
Contributing factors:
Remediation:
Post-fix verification results:
Limitations / unknowns:
Follow-up actions:
~~~

Never record speculation as if it were observed fact. If no server-side capture exists, state that explicitly; if timestamps are unsynchronized, do not claim exact one-way delays.

## 18. Common Misconceptions

- **"A plausible hypothesis is the root cause."** A hypothesis is merely something to test; it needs predictions and falsification conditions.
- **"TCP ACK means the application processed the request."** ACK confirms bytes at the TCP layer, not parsing or business logic.
- **"Packet missing from pcap means packet lost on the network."** Captures can drop packets, use the wrong interface, or apply overly narrow filters.
- **"UDP receiver missing packets means a router dropped them."** Packets can drop in NICs, kernel queues, or processes; use sequence numbers and per-layer counters.
- **"One passing test proves the bug is gone."** Bugs tied to idle time, bursts, or load must be reproduced under full trigger conditions repeatedly.
- **"Changing multiple configs at once finds bugs faster."** If the error disappears, you cannot know which edit fixed it; changing one factor at a time tests causality.
- **"Increasing buffers always fixes throughput."** Large buffers can mask symptoms and inflate memory/latency when the application consumes data slowly.
- **"RTT divided by two equals one-way delay."** Asymmetric paths and far-end processing delays make halving RTT unreliable.
- **"The source IP in an RST proves who sent it."** NAT, proxies, and spoofing can make the observed source differ from the actual origin.
- **"Not reproducible means no bug exists."** Trigger conditions may not have been recreated, or the bug occurs intermittently.

## Key Takeaways

Effective network troubleshooting begins with concrete symptoms and clear scope. Formulate multiple competing hypotheses, writing predictions and falsification conditions for each. Choose evidence that discriminates between them: application logs, socket state, metrics, two-ended packet captures, and middlebox logs. For TCP, trace handshake, payload, ACK, window, retransmissions, and application state; for UDP, rely on sequence/message IDs and counters across sender, receiver, kernel, and process because transport lacks default ACKs. Change one factor at a time, keep baselines, and examine both supporting and disconfirming evidence. Confirm a root cause only when controlled tests and interventions match predictions; after fixing, re-test trigger conditions and monitor for regressions. Separate facts, hypotheses, conclusions, and observation limits in reports.
