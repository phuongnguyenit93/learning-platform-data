# Using iperf3 to Measure Throughput Under Controlled Test Conditions

When users report "file downloads are very slow" or "a 1 Gbit/s link only reaches a few hundred Mbit/s", network engineers need to quantify the symptom before changing configurations. **iperf3** generates synthetic test traffic between two hosts to measure throughput and related transport characteristics. Measurements are only meaningful when you record **both endpoints, path, protocol, direction, duration, stream count, and background load**. A high iperf3 score does not prove the entire application is fast; a low score does not automatically prove a router or firewall is broken.

This lesson belongs to the **Diagnostic Toolkit** chapter of the **NETWORK_TROUBLESHOOTING** module. Learners will design repeatable test plans, run bidirectional TCP/UDP checks, read sender/receiver metrics, retransmissions, loss, and jitter, and isolate faults alongside DNS/IP/routing, packet captures, and logs. The aim is building technical evidence rather than guessing configuration edits.

## 1. What Is iperf3? What Do Its Numbers Represent?

iperf3 operates in a **client–server** model. The server listens for control sessions; the client actively connects and drives the test. By default, tests use **TCP, sending data client → server**. You can reverse data flow with `-R` or use **UDP** at a specified target rate. An iperf3 server is not the same thing as the application server under investigation.

| Metric | How to Read It | Interpretation Limits |
| --- | --- | --- |
| Throughput / Bitrate | Data rate transferred by iperf3 per unit time, usually Mbits/sec or Gbits/sec | Not identical to web download speed, disk speed, or ISP nominal line rate |
| Link rate | Negotiated physical link speed, e.g., 1 Gbit/s | Application throughput is lower due to protocol overhead and network conditions |
| TCP Retr | Segment retransmissions reported by the sending TCP stack | Does not tell which hop dropped packets; packet reordering can also trigger it |
| UDP loss | Datagrams missing at the receiver during the test | Always read **receiver** stats, not just sender bitrate |
| UDP jitter | Variation in inter-datagram arrival times as measured | Does not replace RTT, one-way delay, or real voice/video call quality |
| Direction | Data flow direction: default client → server; `-R` server → client | Forward and return paths can differ in routing, shaping, congestion, and policy |

Application throughput is bounded by the slowest link, RTT, congestion window, TCP congestion control, MTU/MSS, tunnels, QoS, NAT, CPU, NIC, drivers, and competing traffic. Therefore **only compare equivalent tests**. For example, a 1 Gbit/s Ethernet link normally cannot reach a full 1,000 Mbit/s application payload rate due to header overhead; nor is there one universal threshold valid for every MTU, VLAN, or VPN.

### Illustrating Measurement Boundaries

~~~mermaid
flowchart LR
    A["Client 10.30.0.10<br/>User VLAN"] --> B["Switch A"]
    B --> C["Router / Firewall"]
    C --> D["Switch B"]
    D --> E["iperf3 Server<br/>10.30.0.20"]
    A -. "Default TCP/UDP" .-> E
    E -. "-R reversed direction" .-> A
~~~

If both hosts sit in the same VLAN, traffic **may bypass the suspected router/firewall**. To test a branch WAN segment, place endpoints so traffic genuinely crosses that segment, then compare against another source hitting the same destination.

## 2. Test Profile Template: Fix Conditions Before Measuring

Before running iperf3, log the details below in your ticket. Addresses are illustrative for an authorized lab.

| Field | Example | Purpose |
| --- | --- | --- |
| Question | Verify throughput between VLAN 30 and VLAN 40 | Keeps a clear diagnostic goal |
| Client source | 10.30.0.10, Linux, 1 Gbit/s NIC | Default sender |
| Server target | 10.30.0.20, Linux, 1 Gbit/s NIC | Default receiver |
| Topology | VLAN 30 → router/firewall → VLAN 40 | Defines the tested segment |
| Protocol | TCP first, UDP when measuring loss/jitter | Avoids mixing metric meanings |
| Direction | Client → server, then server → client | Detects path asymmetry |
| Duration | 30 seconds, reporting every 5 seconds | Smooths out brief spikes |
| TCP streams | 1 for baseline; test 4 as control | Compares single-flow vs. aggregate throughput |
| UDP bitrate | Start at an approved low rate | Avoids causing unnecessary congestion |
| Background conditions | Test hour, VPN, QoS, NAT, link speed, CPU load | Explains variance across runs |
| Saved artifacts | Verbatim command, timestamp, stdout/JSON, logs | Ensures repeatability and auditability |

**Testing discipline:** change **one variable at a time**. Switching server, protocol, stream count, and Wi-Fi simultaneously makes throughput shifts uninterpretable. Run tests within approved maintenance hours and load budgets: default TCP tries to saturate available capacity; high-rate UDP can starve live services. Restrict access to iperf3 servers—never leave test ports exposed openly on the Internet.

## 3. Preparing and Verifying the Control Connection

Sample client IP is **10.30.0.10**; server IP is **10.30.0.20**. Install iperf3 from organization-approved software repositories on both hosts. Check versions, as certain flags and output formats vary across releases.

~~~bash
iperf3 --version
iperf3 --help
~~~

On the Linux client, verify expected route and source IP:

~~~bash
date -Is
ip address show
ip route get 10.30.0.20
~~~

On Windows PowerShell, check path and port reachability:

~~~powershell
Get-Date -Format o
ipconfig /all
route print
Test-NetConnection 10.30.0.20 -Port 5201
~~~

The TCP port 5201 check can only succeed **after** the server is listening and network policy permits it. You may use IP literals for baseline throughput to separate DNS from bandwidth; if the original issue involves a hostname, still verify DNS resolution, active resolver, and timestamp separately.

### Starting the Server

On **10.30.0.20**, open a terminal and run:

~~~bash
iperf3 --server --bind 10.30.0.20 --port 5201
~~~

`--bind` selects an address the server actually owns; `--port` specifies the listening port. iperf3 defaults to **TCP port 5201** for control; for UDP tests, besides the TCP control channel, policies must also permit **UDP** data on the test port (typically the same port 5201).

Check the listener on Linux:

~~~bash
ss -ltn | grep ':5201'
~~~

If the client fails to connect, check IPs, bidirectional routes, server port, `--bind` address, host firewall, ACLs, NAT, and logs. "Connection refused" differs from "timeout": refusal suggests the target or a middlebox actively rejected it, whereas timeout means no timely reply arrived. **Neither is a throughput measurement.**

## 4. Single-Stream TCP: Baseline Measurement

From client **10.30.0.10**, run:

~~~bash
iperf3 --client 10.30.0.20 --port 5201 \
  --time 30 --interval 5 --omit 3
~~~

| Option | Meaning |
| --- | --- |
| -c, --client | Test server address |
| -p, --port | Server control port |
| -t, --time | Test duration in seconds |
| -i, --interval | Reporting interval |
| -O, --omit | Omit initial seconds to exclude TCP slow start |

**Illustrative** output (not real system data):

~~~text
[ ID] Interval           Transfer       Bitrate          Retr
[  5]   3.00-33.00 sec    3.28 GBytes    939 Mbits/sec       2   sender
[  5]   3.00-33.00 sec    3.27 GBytes    936 Mbits/sec           receiver
~~~

Read **Bitrate** in bits per second, not bytes per second: 800 Mbit/s equals 100 MB/s before overhead and app limits. **Transfer** is total data reported by iperf3 during the window; sender **Retr** signals retransmission activity. Compare both sender and receiver rows, noting omitted warm-up seconds and tool version.

Do not conclude "the router is dropping packets" solely from nonzero `Retr`. Correlate captures, TCP statistics, interface errors/discards, RTT, CPU, and background traffic. iperf3 generates payloads in memory, so never use it to benchmark disk I/O speed directly.

### Testing Server → Client Direction

Still run from the client, adding **-R**:

~~~bash
iperf3 -c 10.30.0.20 -R -t 30 -i 5 -O 3
~~~

The server now **sends data** toward the client. If client→server reaches 900 Mbit/s while the reverse reaches only 200 Mbit/s, there may be differences in routing, policy, policing/shaping, congestion, or receiver CPU. Check those signals before modifying firewall rules.

### Single Stream vs. Multiple Streams

~~~bash
iperf3 -c 10.30.0.20 -P 4 -t 30 -i 5 -O 3
~~~

**-P 4** opens four parallel streams. High-RTT WAN links sometimes let four streams achieve far higher aggregate throughput than one stream because each connection faces TCP window or per-flow limits. However, if the real application opens only one connection, four-stream aggregate throughput **does not represent** that app's user experience.

Record three distinct profiles for comparison:

~~~text
T1: TCP, client -> server, P=1, t=30s, omit=3s
T2: TCP, client -> server, P=4, t=30s, omit=3s
T3: TCP, server -> client (-R), P=1, t=30s, omit=3s
~~~

## 5. UDP: Target Bitrate, Packet Loss, and Jitter

TCP adapts speed via congestion feedback; in UDP mode, iperf3 sends at a fixed **target bitrate**. Setting a rate higher than the path or receiver can sustain causes drops. Therefore evaluate UDP using **receiver stats**, never taking sender bitrate as delivered capacity.

Testing a capped **20 Mbit/s** flow with 1200-byte datagram payloads:

~~~bash
iperf3 -c 10.30.0.20 --udp --bitrate 20M \
  --length 1200 --time 30 --interval 5
~~~

| Option | Meaning |
| --- | --- |
| -u, --udp | UDP data test |
| -b, --bitrate | Target send rate, here 20 Mbit/s |
| -l, --length | Datagram/buffer size sent by the tool |
| -t, -i | Duration and reporting interval |

The 1200-byte size is a **test choice**, not a guarantee that every path MTU accommodates it. IP/UDP headers, VLAN tags, VPNs, and tunnels alter wire packet size; if suspecting fragmentation, measure path MTU and test sizes in a separate check.

**Illustrative** output:

~~~text
[ ID] Interval          Transfer     Bitrate         Jitter    Lost/Total Datagrams
[  5]  0.00-30.00 sec    71.5 MBytes  20.0 Mbits/sec   0.000 ms  0/62500 (0%) sender
[  5]  0.00-30.00 sec    70.8 MBytes  19.8 Mbits/sec   1.800 ms  580/62500 (0.93%) receiver
~~~

Here the sender pushed **20 Mbit/s**, yet the receiver saw only **19.8 Mbit/s** with recorded loss. Jitter measures arrival-time variation across datagrams, **not ping latency**. Numbers are illustrative only, not pass/fail thresholds for every network.

Step through an **approved escalating load sequence**, such as 5 → 10 → 20 → 40 Mbit/s, holding duration and datagram length constant. Log sender/receiver bitrate, `lost_percent`, jitter, CPU, and NIC/router/queue counters. If loss climbs sharply with offered load, you still cannot tell whether drops happen at a switch, firewall, tunnel, or receiving host; verify at multiple vantage points.

UDP stats do not replace RTT measurements, clock-synced one-way delay, or direct voice/video evaluations accounting for codecs, jitter buffers, and live traffic.

## 6. Saving Evidence and Writing Auditable Reports

iperf3 supports **-J** for JSON output. Name files after direction and profile:

~~~bash
iperf3 -c 10.30.0.20 -t 30 -i 5 -O 3 -J \
  > tcp-client-to-server-baseline.json

iperf3 -c 10.30.0.20 -R -t 30 -i 5 -O 3 -J \
  > tcp-server-to-client-baseline.json

iperf3 -c 10.30.0.20 -u -b 20M -l 1200 -t 30 -J \
  > udp-20m-baseline.json
~~~

JSON typically contains **start**, **intervals**, and **end** objects. For TCP, inspect receiver/sender bitrates and retransmissions if reported; for UDP, inspect receiver stats, `lost_percent`, `jitter_ms`, and datagram counts. Subfield names vary slightly by version/config; inspect an actual output file before automating parsing.

Report template:

~~~text
Incident / test ID:
Diagnostic goal, current symptom:
Start/end timestamps and timezone:
Client: IP, OS, iperf3 version, NIC speed, CPU:
Server: IP, OS, iperf3 version, NIC speed, CPU:
Path, VLAN/VPN/NAT, QoS, MTU, background load:
Verbatim command executed:
Protocol, direction, port, stream count, duration, UDP bitrate:
Sender/receiver throughput:
TCP Retr or UDP loss/jitter:
Related interface counters / packet captures / logs:
Saved stdout or JSON files:
Proven conclusions:
Unverified hypotheses and next tests:
~~~

Repeat tests multiple times under matching conditions and record variance rather than cherry-picking the highest run. To prove improvement after a change, retest **the exact same hosts, direction, protocol, flags, and comparable time window**, and verify on the real application.

## 7. Three Controlled Investigation Scenarios

### Scenario A — Branch A Uploads Slowly, Branch B Is Normal

**Hypothetical symptom:** starting at 14:00, Branch A users experience slow uploads; Branch B reports no issues. An engineer places an iperf3 server in the data center and runs TCP P=1, t=30 s from both sources.

| Illustrative Test | Direction | Receiver Bitrate | Sender Retr |
| --- | --- | ---: | ---: |
| A1 | Branch A → DC | 78 Mbit/s | 30 |
| B1 | Branch B → DC | 510 Mbit/s | 0 |
| A2 | DC → A via `-R` | 430 Mbit/s | 1 |

**What can be said:** A→DC is slower than DC→A and B→DC under test conditions. **Cannot yet say:** Branch A's WAN circuit failed or Branch A's firewall is root cause. Branch A might have a 100 Mbit/s upload circuit, high CPU on source A, directional policing, or heavy background traffic.

**Next steps:** record link speeds, subscribed bandwidth, CPU, forward/return routing; inspect interface discards, queue drops, shaping counters, and flow logs on Branch A's path. If possible, place intermediate test endpoints before/after suspected hops with identical parameters to bracket the bottleneck. Repeat during off-peak and peak hours with aligned timestamps.

### Scenario B — Single-Stream TCP Is Low, Multi-Stream Is High

**Hypothetical:** over a high-RTT WAN path, the same host pair measures:

| Test | Receiver Bitrate |
| --- | ---: |
| TCP P=1 | 85 Mbit/s |
| TCP P=4 | 310 Mbit/s |
| UDP target=100M | 99 Mbit/s; 0.1% loss |

**Correct interpretation:** multiple TCP connections achieve higher total bitrate than one connection in this test. Check RTT, BDP/TCP window sizing, congestion control, socket buffers, CPU, reordering, and per-flow rate limits. Never use the 100M UDP test to claim TCP P=1 must hit 100M. If the app uses a single stream, never cite P=4 as the app's expected capacity.

### Scenario C — UDP Sends Full Rate Yet Drops Packets Under Higher Load

**Hypothetical:** at UDP 5M there is 0% loss; at 20M, 0.2% loss; at 40M, 8% loss at the receiver. Simply writing "link slows down at 40M" is insufficient.

**Analysis:** loss rising alongside offered load suggests queue congestion, policing, host buffer drops, or path constraints. Collect queue counters, interface drops, background traffic, CPU, VPN overhead, and source–destination captures. Stop escalating bitrate once test limits are hit. Only once evidence confirms where drops occur do you identify the direct cause; trace back config or operational changes for root cause.

## 8. Troubleshooting iperf3 Errors

| Symptom | Possibilities to Distinguish | Next Test |
| --- | --- | --- |
| Client cannot connect to server | Wrong target/port, server not running, route/ACL/NAT | Check listener, routing table, TCP 5201, and flow logs |
| Connection refused | Target or middlebox actively rejected connection | Check listening process, `--bind` address, firewall config |
| Low TCP bitrate, rising Retr | Congestion, loss, reordering, host bottleneck | Check interface drops, RTT, CPU, and multi-point captures |
| Large gap between forward and reverse TCP | Asymmetric routing, QoS/shaping, directional policy, CPU | Run `-R` then compare paths/counters in both directions |
| P=4 much higher than P=1 | Per-connection limits, RTT/cwnd, host processing | Measure RTT, buffers/cwnd/CPU; check how the app uses TCP |
| UDP sender hits target yet receiver loses packets | Offered load too high, queue drops, or host limits | Lower `-b`, correlate loss/jitter/counters and background load |
| iperf3 healthy, HTTPS app still slow | DNS, TLS, proxy, HTTP, app/DB | curl timings, request IDs, proxy and app logs |

**Remember:** traceroute/tracert can list hops, yet a hop skipping ICMP replies does not prove it drops app traffic. Correlating SYN/SYN-ACK captures, interface counters, and flow logs at exact measurement timestamps verifies mechanisms rather than guessing.

## 9. Recommended Diagnostic Workflow

1. **Define symptom and scope:** who is affected, from where to where, timestamps, intermittent vs. constant, and basis for expectation.
2. **Design the measurement:** host pair and path must cover the suspected leg; choose TCP/UDP, direction, `-t`, `-P`, `-b`, and duration within allowed thresholds.
3. **Verify control connectivity:** versions, listener, routes, TCP control and UDP data paths; resolve/trace reachability issues before benchmarking throughput.
4. **Capture controlled baselines:** single-stream TCP in both directions, multi-stream if relevant, stepped UDP rates only when appropriate; log timestamps, background load, CPU, and counters.
5. **Isolate:** hold other variables fixed while varying one factor; correlate sender/receiver, Retr/loss/jitter, captures, routing, QoS, firewall logs, and host health.
6. **Conclude with bounds and retest after fix:** state observations, proven direct causes, and open root-cause hypotheses; after approved remediation, retest and validate real application behavior.

For example, low iperf3 throughput occurring alongside high firewall CPU is a **correlation**. Concluding firewall CPU caused the bottleneck requires flow/queue counters, captures, or an alternate-path control. Restarting the firewall and seeing speed jump also **does not automatically prove** it was the root cause.

## 10. Practice Exercises and Suggested Answers

**Exercise 1 — Designing a Test Plan.** Branches A and B both access the data center. Only A reports slow uploads. Design three tests separating source-host, upload-WAN, and destination faults.

*Hint:* A→DC with TCP P=1 t=30; B→same DC with identical flags; DC→A using `-R`. If skewed, test a second host in Branch A with the same flags and inspect CPU/counters, routes, and shaping. Record timestamps and background traffic.

**Exercise 2 — Reading UDP Output.** An engineer runs the command below; sender reports 80 Mbit/s, receiver reports 71 Mbit/s, 11% loss, and rising jitter in the last 10 seconds.

~~~bash
iperf3 -c 10.30.0.20 -u -b 80M -l 1200 -t 30
~~~

*Hint:* 80 Mbit/s is the offered send rate, not received throughput. In this run, the receiver got ~71 Mbit/s and lost many datagrams. Lower `-b`, test stepped rates, and inspect CPU/queue/interface drops; there is not yet enough basis to blame a specific device.

**Exercise 3 — Healthy TCP Yet Slow App.** iperf3 reports 930 Mbit/s, yet the HTTPS app downloads files at only 15 MB/s. Can you conclude "the network is completely fine"?

*Hint:* No. The two tests may differ in path, endpoints, stream count, HTTP/TLS overhead, server logic, or disk I/O. Use `curl` to measure DNS/connect/TLS/TTFB and transfer stages, correlate logs via request ID, and confirm matching routes/timeframes.

**Exercise 4 — Separating Evidence from Hypotheses.** TCP P=1 measures 100 Mbit/s, TCP P=4 aggregates 380 Mbit/s, RTT is 80 ms, `Retr=0`. State one solid conclusion and two testable hypotheses.

*Hint:* Multiple streams achieve higher total throughput than one stream **under these test conditions**. Hypotheses: TCP window/BDP limits each single flow, or host socket/CPU handling creates a per-flow bottleneck. Next inspect `cwnd`, RTT, socket buffers, and CPU during single-stream runs. `Retr=0` does not prove zero packet loss everywhere on the network.

## Summary

**iperf3 answers: how fast can two hosts transfer data under a chosen protocol, direction, and offered load?** A useful report documents source–destination hosts, path, versions, exact command, timestamps, sender/receiver rates, and secondary indicators like TCP Retr or UDP loss/jitter. Only by pairing controls, system health, and logs/captures can you isolate root causes accurately. Repeating measurements under identical conditions and validating real applications turns raw numbers into dependable diagnostic evidence.
