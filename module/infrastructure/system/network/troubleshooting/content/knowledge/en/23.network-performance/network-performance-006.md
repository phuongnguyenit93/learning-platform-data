# Designing iperf3 Measurements by Direction, Stream Count, and Duration

## Learning Objectives

In the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module, a bandwidth measurement only has value when it answers a specific question: **which direction is slow, is one connection or multiple connections affected, and how long does the behavior last?** Running `iperf3` once with default flags and concluding "the network gets 800 Mbps" or "the network gets only 20 Mbps" can mislead. A one-way test proves nothing about the reverse direction; four TCP streams do not prove one application connection reaches that speed; the first 3 seconds of TCP behave differently from steady state.

This lesson guides **designing `iperf3` tests by transfer direction, stream count, and run duration**, combining observations of TCP/UDP, CPU, routes, MTU, logs, packet captures, and applications to isolate causes rather than guessing configuration changes. The objective is making tests **repeatable, safe enough, well-scoped, and strictly bounded in conclusions**.

After this lesson, you will be able to:

1. Distinguish **client → server**, **server → client with `-R`**, and **simultaneous bidirectional with `--bidir`** where supported by version.
2. Explain why `-P 1` and `-P 4` measure different behaviors and recognize the danger of misinterpreting multi-stream aggregate throughput.
3. Choose `-t` (duration), `-O` (omit startup), `-i` (interval), and repetitions so results represent the real issue.
4. Separate **TCP throughput**, **UDP offered load, received rate, packet loss, jitter**, and **application throughput**.
5. Design **baseline → change one variable → measure → compare → confirm**, using a direction × streams × duration matrix.
6. Interpret **sender** vs. **receiver** output, TCP retransmissions, CPU/utilization, control channels, and data streams.
7. Run sample commands with **caps on time, streams, rate, and authorized scope** on Linux, Windows, and macOS.
8. Write a report stating clearly what `iperf3` verified and what still requires DNS/TLS/HTTP, network devices, or app logs to confirm.

> **Operational caution:** `iperf3` **generates real traffic** that can fill links, consume CPU and queues, and disrupt users. Never run max-bandwidth tests, high stream counts, high-rate UDP, or simultaneous bidirectional tests on production links without authorization, impact caps, and a proper test window.

## 1. Every Measurement Needs a Diagnostic Question

Suppose users report: "Downloading files from the data center to the branch is slow, yet uploading is fast."

Three fundamental questions:

- **Direction:** which direction is actually slow—branch → data center or data center → branch?
- **Stream count:** is one TCP connection capped, or is the aggregate of multiple connections slow too?
- **Time profile:** consistently slow, slow only in the first few seconds, or degrading after 30–60 seconds under load?

Mapping those questions to `iperf3`:

| Question | Variable to Vary | Insight Gained |
| --- | --- | --- |
| Slow only on download? | Default vs. `-R` from **same client host** | Compares both directions |
| One big file slow, parallel requests fast? | `-P 1` vs. `-P 4` | Compares single-stream vs. multi-stream aggregate |
| First 3 s fast then drops? | `-t`, interval `-i` | Tracks behavior over time |
| Divergence appears after connection stabilizes? | `-O` and interval comparison | Reduces startup/slow-start distortion |
| VoIP/QUIC struggles while TCP `iperf3` is fine? | Bounded UDP test `-u -b` | Separates UDP behavior from TCP |
| Server still returns HTTP 503 despite fast network? | Keep `iperf3` as transport evidence, inspect app logs | Prevents blaming bandwidth for app faults |

**`iperf3` is not an HTTP benchmark** and does not perform DNS → TLS → HTTP like a web request. `iperf3` output reflects only flows between **the two `iperf3` endpoints**, at that timestamp and under those flags.

### 1.1. Defining "Direction" from the Observation Vantage

~~~text
Branch (iperf3 client)                      Data Center (iperf3 server)
192.0.2.20                                  198.51.100.20

Default:
Client ---------------- data -------------> Server

Reverse -R:
Client <---------------- data ------------- Server

Bidirectional --bidir:
Client --------------- data --------------> Server
Client <-------------- data --------------- Server
                 same test run
~~~

Addresses in the diagram belong to **documentation ranges**. Practice must substitute authorized test hosts owned by your organization—never scan or test random external hosts.

## 2. Understanding `iperf3` Architecture: Server, Client, and Control Channel

Typically `iperf3` uses:

- A **server** process listening on a configured port (default **TCP/5201**).
- The client opening a **TCP control connection** to negotiate/coordinate the test.
- Test **data streams** running over TCP or UDP per chosen mode.
- Server/client printing per-interval and summary statistics, potentially including sender/receiver views.

~~~text
iperf3 Client                           iperf3 Server
   |------- TCP control channel ------------>|
   |<------ control negotiation ------------>|
   |                                         |
   |===== TCP data stream(s) / UDP ========>|  [default]
   |                                         |
   |<----------- test results -------------->|
~~~

**Having TCP/5201 open** does not guarantee all data flows succeed. With UDP, the **UDP path to the target port** and bidirectional stateful firewalls/NAT/ACLs must also pass traffic. An "unable to connect to server" error before data begins may stem from IP, TCP control port, routing, firewall, or server not running; it is **not a 0 Mbps bandwidth measurement**.

### 2.1. Differences Between `iperf2` and `iperf3`

`iperf3` is a distinct tool, **protocol-incompatible** with `iperf2` control channels. Never mix an `iperf` server with an `iperf3` client and treat handshake errors as network loss. Check `iperf3 --version` on both ends and inspect flags with `iperf3 --help`.

Features like `--bidir`, JSON fields, CPU/utilization reporting, or pacing vary across versions/builds. Never assume Windows/macOS/Linux packages support identical flags or output schemas.

### 2.2. An `iperf3` Endpoint May Not Share the Application's Exact Path

An `iperf3` server in the data center might bypass the reverse proxy, CDN, WAF, service mesh, or TLS termination used by the production app. It may also have a different NIC, CPU, TCP stack, MTU, and security zone than production backends.

**Every conclusion must name the specific source IP, destination IP, port, direction, route, timestamp, and endpoint.** Do not claim "all services over VPN hit this speed" from one auxiliary host.

## 3. Before Running: Permissions, Scope, Load, and Abort Criteria

### 3.1. Prerequisites to Authorize a Test

Confirm:

1. **Owners of both endpoints**, authorization to run `iperf3`, allowed time window, and incident/ticket context.
2. **Load caps:** stream count, TCP/UDP rate, duration, repeat count, cool-down pauses, and whether simultaneous bidirectional is allowed.
3. **Actual network path:** interface, VRF, VPN, NAT, firewall, QoS, source IP, destination IP, MTU.
4. **Operational risk:** congestion could disrupt voice/VoIP, replication, backups, DBs, or normal clients.
5. **Abort conditions:** latency/packet loss or CPU spikes unusually; owner requests stop; storage/logs overflow.
6. **Telemetry:** interface counters, sender/receiver CPU, TCP retransmissions, link utilization, and UTC timestamps.

Without permission to generate traffic, **observe only existing metrics and logs**. Never expose an `iperf3` server openly to the Internet or disable firewalls just to run a test.

### 3.2. Low-Impact Probing vs. Maximum-Capacity Testing

**Low-impact probing:** single flow, short duration, optionally **rate-limited with `-b`** where needed (note: on TCP, verify tool version support and pacing behavior). Goal is confirming path/direction behavior without saturating the link.

**Maximum-capacity testing:** intentionally drives traffic to link or endpoint limits. This is a **load test**, carrying risks of bandwidth contention, queueing, loss, and self-inflicted incidents. Run only in labs or approved change windows—never as a default first diagnostic step.

### 3.3. Controlled One-Off Server

On an authorized host with `iperf3` installed:

~~~bash
# Lab/approved window only.
# -s runs server; -1 (one-off) exits after one client session.
# -B binds only to the verified test interface IP.
iperf3 -s -1 -B 198.51.100.20 -p 5201
~~~

Condition: `198.51.100.20` here is **illustrative only**; replace with the server's real IP. `-1` prevents serving endless consecutive sessions yet **does not enforce an idle timeout while waiting for a client**; the owner must stop the daemon if no test runs. Do not bind `0.0.0.0` more broadly than required if policy restricts access to the test interface.

**The server must be restarted** for each run when using one-off mode. For multi-run test series, use a managed lab server with proper ACLs/monitoring rather than leaving ports open indefinitely.

## 4. Default Direction: Client Sends to Server

Bounded baseline command:

~~~bash
# Client → server, TCP, 1 stream, 12 seconds.
iperf3 -c 198.51.100.20 -p 5201 \
  -t 12 -O 2 -i 1 -P 1
~~~

Meaning:

- `-c`: runs client targeting the specified `iperf3` server.
- `-p 5201`: service port; tests the diagnostic port, **not HTTPS/443**.
- `-t 12`: requested test duration of ~12 seconds per tool semantics.
- `-O 2`: omits the initial startup period from summary calculations per implementation.
- `-i 1`: prints ~1-second intervals to expose fluctuations.
- `-P 1`: one TCP data stream, matching a single-connection application.

**By default, data flows client → server.** Label which host is client and which is server in reports; swapping roles flips physical geography too.

### 4.1. Do Not Call `iperf3` TCP Throughput the HTTP Download Speed

TCP `iperf3` actively pushes synthetic buffers to measure a TCP flow. An HTTP download also involves file servers, disk/cache, TLS, HTTP/2 multiplexing, proxies, app logic, CDNs, and client consumption. Getting `iperf3 = 500 Mbps` applies only to the `iperf3` path/flow—it never proves the app will download files at 500 Mbps.

### 4.2. `iperf3` Source/Dest Differ from "User" and "Server" Roles

Running `iperf3 -c` from a branch host defaults to **branch → data center**, even if the real app **downloads data center → branch**. Running only the default test measures upload and leads to wrong conclusions about download.

## 5. Reverse Direction with `-R`: Server Sends Data to Client

Command:

~~~bash
# Server → client data, while client still opens control channel to server.
iperf3 -c 198.51.100.20 -p 5201 \
  -R -t 12 -O 2 -i 1 -P 1
~~~

`-R` flips the **data-sending role**: the `iperf3` server transmits down to the client, simulating branch **download**. It does not turn the client into an `iperf3` server or make the server initiate a fresh control connection independently.

### 5.1. Inspect Policies in Both Directions

Default succeeding while `-R` lags/fails can involve:

- The **server → client** path having different link capacity, queues, or congestion.
- Per-direction ingress/egress QoS/shaping by source/destination.
- Stateful firewall/ACL or NAT rules affecting return data flows.
- Asymmetric return routing and WAN tunnel paths.
- Sender CPU on the server transmitting data or receiver CPU on the client consuming it.
- NIC/driver RX drops, offloads, MTU/MSS, or TCP loss in that direction.

**Do not automatically blame "bad ISP download".** Check directional packet counters, routes/flows, CPU, and matching timestamps. Both sides may not share symmetric paths.

### 5.2. Compare Both Directions Separately First

In initial diagnosis:

~~~text
Run 1: client → server, P=1, t=12, O=2
Run 2: server → client, P=1, t=12, O=2, -R
Run 3: repeat each direction if background load fluctuates
~~~

Avoid changing `-P`, `-t`, target IP, or Wi-Fi/VPN between runs. Back-to-back runs can still see shifting congestion, so record **UTC, CPU, background traffic, link utilization, and cool-down pauses**.

## 6. Simultaneous Bidirectional `--bidir`: Very Different from Two Sequential Runs

Some `iperf3` versions support `--bidir` to send and receive **simultaneously**:

~~~bash
# LAB / authorized change window ONLY; verify version supports --bidir.
iperf3 -c 198.51.100.20 -p 5201 \
  --bidir -t 10 -O 2 -i 1 -P 1
~~~

**Differences:**

- Running default then `-R` **sequentially** measures two less-contended states.
- `--bidir` drives traffic in both directions **simultaneously**, creating contention for links, CPU, queues, and impacting ACK/control channels.
- On shared-resource access links (Wi-Fi, DOCSIS, tunnel CPU, half-duplex links, or shared-queue devices), simultaneous bidirectional throughput may fall below either single-direction run.
- A 1 Gbps full-duplex link theoretically supports 1 Gbps each way, yet **in practice stays bounded by host, switch, firewall, NIC, congestion, and policy**.

**Never sum both `--bidir` directions and call it one-way download speed.** Report **each direction's** throughput separately alongside concurrency conditions. If the tool rejects `--bidir`, record **unsupported version** rather than calling it a network error.

### 6.1. When Is `--bidir` Worth Running?

Only when the real problem involves simultaneous two-way traffic (e.g., bidirectional replication) or testing link/queue contention. When investigating "slow downloads", run standalone `-R` first so your own test does not congest uplink ACKs/control.

## 7. TCP Stream Count: What Do `P=1`, `P=4`, and `P=8` Measure?

`-P N` requests **N parallel data streams** in a TCP test. Each TCP flow tracks its own congestion control/window/RTT state while sharing the NIC, route, bottleneck, and server resources.

~~~text
P=1:
  1 TCP data connection =====================>

P=4:
  TCP stream 1 ==============================>
  TCP stream 2 ==============================>
  TCP stream 3 ==============================>
  TCP stream 4 ==============================>
                 Total = sum of stream throughputs
~~~

Multiple streams can raise aggregate throughput when a single flow is capped by RTT, congestion window, per-flow shaping, or per-stream CPU processing. Yet multiple streams also **compete with each other and with real apps**, potentially masking single-flow bottlenecks.

### 7.1. Illustrative Results Example

| Test | Client→Server Aggregate TCP Throughput | Hypotheses to Distinguish |
| --- | ---: | --- |
| P=1, 12s | 90 Mbps | Single flow may be constrained |
| P=4, 12s | 320 Mbps | Multiple flows utilize aggregate capacity better |
| P=8, 12s | 335 Mbps | Minimal extra gain; likely approaching a bottleneck |
| P=1, reverse | 70 Mbps | Reverse direction differs |
| P=4, reverse | 280 Mbps | Concurrency comparison in reverse direction |

These are **synthetic figures**, not standard diagnostic thresholds. Jumping from P=1 to P=4 **does not prove** "wrong TCP window" or "ISP throttles single connections": CPU, sender/receiver processing, pacing, congestion control, VPN offloads, per-flow policies, and packet loss remain candidates.

### 7.2. Do Not Turn `P=4` into the Default Metric for Every Application

An app downloading a file over **a single TCP connection** may get only 90 Mbps even if `iperf3 P=4` hits 320 Mbps. The accurate statement is: **multiple concurrent streams achieved higher aggregate throughput than one stream under test conditions**. Never promise the app will hit 320 Mbps if it uses one flow or crosses a different TLS/proxy path.

Conversely, an HTTP/2 or gRPC app multiplexing multiple streams **inside one TCP connection** is not equivalent to `iperf3 -P 4`, because TCP congestion control still governs **one TCP connection**.

### 7.3. Risks of Setting `P` Too High

- Creates competing flows that fill queues, raising latency and loss for others.
- Masks single-flow bottlenecks behind summed congestion windows.
- Hashes across multiple ECMP paths, turning results into a **multi-path** average rather than one path.
- Opens so many connections that client/server CPU, memory/socket descriptors, or firewall conntrack saturate.
- Alters QoS/ECMP/NAT per-flow classification and hashing.

**Use `P=1` as your baseline**; increase `P` only for a clear question and with authorization. Never default to `P=32/64/128` on production networks.

## 8. Run Duration `-t`: Too Short and Too Long Both Mislead

`-t SECONDS` sets test duration per tool semantics. Duration must be long enough to observe **startup**, **relative steady state**, and potential **bursts/congestion**, without dragging on unnecessarily.

### 8.1. Three Common Phases

~~~text
Throughput
  ^
  |            ________ hypothetical plateau ____
  |           /                                  \___ congestion
  |          /
  |         /
  |________/__________________________________________> time
      startup      steady-ish             later events
~~~

- **Startup:** TCP begins with small `cwnd`/windows, involving slow start and initial scheduling.
- **Mid-test:** may approach steady throughput governed by RTT, congestion, and capacity.
- **Later phase:** shaping, token-bucket burst exhaustion, thermal/CPU throttling, queue buildup, or shifting background traffic may appear.

A 2-second test on a high-RTT link measures mostly startup. A 5-minute test can disrupt users when a 12-second test already separates both directions.

### 8.2. Choosing Duration by Objective

| Objective | Bounded Illustrative Flags | Conclusion Limits |
| --- | --- | --- |
| Check server/flow reachability | `-t 5 -P 1` plus rate limit if appropriate | Does not represent steady-state throughput |
| Basic two-way comparison | `-t 12 -O 2 -i 1 -P 1` | Valid for that 12-second window only |
| Compare P=1 vs. P=4 | Keep identical `-t 12 -O 2` | Must control CPU/background traffic |
| Confirm shaping over time | Longer run **when approved**, inspect intervals | Test itself may impact network |
| Compare UDP jitter/loss | `-u -b 1M -t 10 -i 1` | Configured rate is offered load, not link capacity |

Durations above are **methodological illustrations**, not universal network standards. On high-RTT or volatile WANs, 12 seconds might be too brief to stabilize; explain your choice and secure authorization.

## 9. Omit `-O` and Interval `-i`: Avoid Mixing Startup into Steady State

### 9.1. What Does `-O` Do?

`-O N` instructs the tool to **omit the first N seconds of the test from summary statistics per implementation**, reducing startup/TCP slow-start distortion. With `-t 12 -O 2`, post-omit summary focuses on the remaining period, while interval lines may still print the initial seconds depending on version.

**Do not write "test ran for 10 seconds" when you actually ran `-t 12` with 2 seconds omitted**: report both total duration and omitted period. If `-O` approaches `-t`, remaining samples may be too short to represent steady state.

### 9.2. `-i 1` Exposes Trends Instead of One Final Number

Hypothetical output:

~~~text
Interval           TCP throughput
0-1 sec             30 Mbits/s
1-2 sec             85 Mbits/s
2-3 sec            210 Mbits/s
3-4 sec            320 Mbits/s
4-5 sec            310 Mbits/s
5-6 sec            120 Mbits/s
6-7 sec             95 Mbits/s
...
~~~

Reading only the final summary hides **when throughput dropped**. Still, single 1-second intervals suffer noise from scheduling, RTT, buffering, TCP `cwnd`, and reporting granularity; never label one single interval a "proven network failure moment".

### 9.3. Keep `O` and `i` Identical Across Runs

For fair comparisons:

- Keep `-t`, `-O`, and `-i` identical.
- Keep target, port, IP family, route/source, host CPU, and network conditions consistent.
- Repeat a limited number of runs to observe variance, recording run order and pauses.
- When varying **only one parameter** (direction, P, or duration), hold everything else constant.

**Do not draw conclusions from two different runs** if Run 1 used P=1 for 5 seconds and Run 2 used P=8 for 60 seconds: at least two major variables changed.

## 10. Designing a Direction × Streams × Duration Matrix

An easy-to-analyze matrix starts from a baseline and varies **one dimension** at a time:

| ID | Data Flow | Streams | Duration | Omit | Question |
| --- | --- | ---: | ---: | ---: | --- |
| A1 | Client → server | 1 | 12s | 2s | Single-flow upload baseline |
| A2 | Server → client `-R` | 1 | 12s | 2s | Single-flow download |
| B1 | Client → server | 4 | 12s | 2s | 4-flow aggregate upload |
| B2 | Server → client `-R` | 4 | 12s | 2s | 4-flow aggregate download |
| C1 | Client → server | 1 | 20s | 2s | Does rate decay over time? |
| C2 | Server → client | 1 | 20s | 2s | Does reverse decay over time? |
| D1 | Bidirectional | 1 each way per tool | 10s | 2s | Contention when simultaneous? |

**You do not need to run every cell.** On production, several tests may be disallowed. Pick only the tests that isolate top hypotheses with minimum total traffic.

### 10.1. Run Order to Minimize Interference

- Always record **UTC, host load, background traffic, and interface counters** right before each run.
- Run A1 and A2 separately (with pauses and matching conditions).
- Add B1/B2 only if multi-flow data is needed and approved.
- Add C1/C2 only if symptoms involve time-dependent throttling.
- Add D1 only when simultaneous bidirectional behavior is required and authorized.

Running A1 then A2 can still be skewed by shifting background load. Consider alternating **A1 → A2 → A1** within approved windows to detect drift rather than assuming static networks.

### 10.2. One-Variable-at-a-Time Method

~~~text
A1: -P 1 -t 12 -O 2
B1: -P 4 -t 12 -O 2
=> Changed: P only.

A1: default, -P 1 -t 12 -O 2
A2: -R, -P 1 -t 12 -O 2
=> Changed: data direction only.

A1: -t 12 -P 1 -O 2
C1: -t 20 -P 1 -O 2
=> Changed: test duration only.
~~~

When an application scenario forces changing all three variables together, label it an **application workload simulation**, no longer an isolated single-variable experiment.

## 11. Sample TCP Commands on Linux/macOS

**Prerequisite:** authorized `iperf3` server running on a real host; `198.51.100.20` is illustrative. Never run commands against unauthorized external Internet hosts.

~~~bash
# UTC timestamp and tool version before testing.
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
iperf3 --version

# Single-stream baseline, client -> server.
iperf3 -c 198.51.100.20 -p 5201 -P 1 -t 12 -O 2 -i 1

# Single-stream reverse, server -> client.
iperf3 -c 198.51.100.20 -p 5201 -P 1 -R -t 12 -O 2 -i 1

# Four streams only when load generation is authorized.
iperf3 -c 198.51.100.20 -p 5201 -P 4 -t 12 -O 2 -i 1

# Only when --bidir is supported and simultaneous testing is authorized.
iperf3 -c 198.51.100.20 -p 5201 --bidir -P 1 -t 10 -O 2 -i 1
~~~

If macOS lacks GNU `date -u` formatting in your shell, check the manual; verify `iperf3` flags with `iperf3 --help` on the installed package. Never modify interfaces/routes/MTU just to force a test through.

### 11.1. Forcing Address Family or Source IP for Control

~~~bash
# Force IPv4 if hostname has both A and AAAA and version supports it.
iperf3 -4 -c iperf-test.example.test -P 1 -t 10 -O 2

# Force IPv6, only when network/test service genuinely supports IPv6.
iperf3 -6 -c iperf-test.example.test -P 1 -t 10 -O 2

# Bind valid local source IP when explicit egress pinning is needed:
# iperf3 -B 192.0.2.20 -c 198.51.100.20 -P 1 -t 10
~~~

`-4`/`-6` may send traffic over **different paths** via dual-stack, VPN, proxy, or routing policy. When comparing against a dual-stack app, always record the actual address family and source address. `-B` may not override complex policy routing/VRFs and will fail if the IP is not local to the host.

## 12. Windows PowerShell: Equivalent Tests Without Assuming Linux Shell Parity

If an organizationally approved `iperf3` binary is in `PATH`, PowerShell can invoke `iperf3.exe`. Avoid downloading executables from untrusted sources during incidents.

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

iperf3.exe --version

# Client -> server, one TCP stream.
iperf3.exe -c 198.51.100.20 -p 5201 -P 1 -t 12 -O 2 -i 1

# Reverse download to client.
iperf3.exe -c 198.51.100.20 -p 5201 -P 1 -R -t 12 -O 2 -i 1

# Four TCP streams only when approved.
iperf3.exe -c 198.51.100.20 -p 5201 -P 4 -t 12 -O 2 -i 1
~~~

Before/after **read-only** checks:

~~~powershell
Get-NetAdapter |
  Select-Object Name, Status, LinkSpeed, InterfaceDescription

Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, SentBytes, ReceivedPacketErrors, ReceivedDiscardedPackets

Get-NetIPInterface |
  Select-Object InterfaceAlias, AddressFamily, InterfaceMetric, NlMtu
~~~

Adapter stats depend on drivers; counters may be incomplete on VPN/virtual NICs. If PowerShell reports `iperf3.exe` not found, that is an installation/`PATH` issue, **not 0 Mbps bandwidth**. If calling by hostname, DNS A/AAAA selection can alter the path; log the resolved IP.

## 13. Reading TCP Output: Intervals, Sender, Receiver, and Retransmissions

Typical `iperf3` output looks like:

~~~text
[ ID] Interval           Transfer      Bitrate          Retr
[  5]   2.00-3.00 sec      37.0 MBytes   310 Mbits/sec      3
[  5]   3.00-4.00 sec      39.0 MBytes   327 Mbits/sec      1
...
[  5]  0.00-12.00 sec      ...           ...              sender
[  5]  0.00-12.00 sec      ...           ...              receiver
~~~

This is an **illustrative format**; `iperf3` versions, OSes, omit options, and multi-stream runs vary formatting. Always inspect the **actual summary block**, counted interval, and sender/receiver roles.

### 13.1. Throughput and Units

- `Transfer` indicates data volume moved per tool stats.
- `Bitrate` is typically **bits/second**, not bytes/second.
- 1 Mbps decimal is **1,000,000 bit/s**, roughly **0.125 MB/s** if MB = 1,000,000 bytes.
- `iperf3` network throughput does not equal **HTTP body goodput** after TLS/proxy/storage.

For example, **400 Mbits/s** equals roughly **50 MBytes/s** decimal, yet never promise 50 MB/s file downloads because application and framing overheads differ.

### 13.2. Sender Differs from Receiver

If sender reports 340 Mbps while receiver reports 310 Mbps, check:

- Do the reported time intervals align?
- Did TCP send-side stats vs. receive-side bytes skew due to in-flight buffers/termination?
- Is the figure one stream or the sum of P streams?
- Did retransmissions, loss, or unstable measurement occur?
- Did the tool/version apply `-O` identically to both summary lines?

**Never take sender−receiver as an automatic packet-loss rate**, especially for TCP, as this does not directly measure dropped IP packets. TCP retransmissions also do not map 1:1 to router packet drops.

### 13.3. Retransmissions Are a Signal, Not a Root Cause

TCP `Retr` in `iperf3` reflects retransmission events tracked by the TCP stack, yet:

- Does not pinpoint which hop dropped packets.
- Can relate to congestion, reordering, MTU/PMTU, NIC offloads, or policy.
- Does not automatically mean "X% ISP packet loss".
- Individual streams can show differing retransmissions; check totals per tool.

To find root cause, inspect `ss -ti`, NIC/drop counters, RTT/`cwnd`, and bounded packet captures on the exact flow, aligning sender/receiver timelines.

## 14. Single-Flow TCP Bottlenecks: RTT, Congestion Window, and BDP

A TCP connection needs sufficient **in-flight data** to fill high-RTT links. **Bandwidth–Delay Product (BDP)**:

\[
\mathrm{BDP\ (bits)} = \mathrm{bandwidth\ (bit/s)}\times \mathrm{RTT\ (s)}
\]

Suppose a path has a theoretical **500 Mbits/s** capacity and **80 ms** RTT:

\[
500\,000\,000 \times 0.08 = 40\,000\,000\ \mathrm{bits}
\]

That equals roughly **5,000,000 bytes** in flight to sustain that rate ideally. If actual congestion/receive windows or the sending app cannot keep enough bytes in flight, one TCP flow will fall short of link capacity.

**This is an arithmetic example**, not an instruction to set 5 MB TCP buffers on every host. TCP autotuning, congestion control, PMTU/MSS, loss, queues, and app behavior all interact; multi-stream P=4 raising the total **does not prove BDP is the culprit**.

### 14.1. Consider Both Window Types

- **Congestion window (`cwnd`):** caps in-flight data per TCP/congestion control and network feedback.
- **Receive window (`rwnd`):** caps data based on destination receive capacity/buffers; TCP window scaling can be crucial.

If performance lags on an idle link, inspect RTT, `cwnd`, `rwnd`/window scaling, and retransmissions on the live flow. **Do not tweak `sysctl`, `iperf3 -w`, or congestion algorithms by guesswork**: that alters the experiment's variables and breaks baselines.

### 14.2. High `-P` Does Not Prove the Link "Meets Spec"

Multiple TCP flows can hash across different ECMP routes or bypass per-flow QoS; a high total proves only multi-flow aggregate. If the target workload uses a single TCP connection, `P=1` is far more relevant. If the goal is aggregate server capacity across many clients, multiple streams are closer yet still differ from separate **client machines** or TLS sessions.

## 15. UDP `iperf3`: `-u`, `-b`, `-l`, and Differences from TCP

UDP lacks TCP-style congestion backoff and retransmissions, and has no automatic "max speed" probing like TCP. In `iperf3`, `-u` selects UDP, `-b` sets the **target sending bitrate**, and `-l` sets the application datagram/buffer length per tool semantics.

~~~bash
# LAB / authorized ONLY: UDP client -> server.
# 1 Mbit/s, 10 seconds, 1200-byte datagrams, 1 stream.
iperf3 -c 198.51.100.20 -p 5201 \
  -u -b 1M -l 1200 -P 1 -t 10 -i 1

# To compare reverse direction if version supports -R with UDP:
iperf3 -c 198.51.100.20 -p 5201 \
  -u -R -b 1M -l 1200 -P 1 -t 10 -i 1
~~~

**Never default to UDP `-b 0` or `-b 1G` to probe "max speed"**: it can saturate the link, drop packets, and break live services. Pick a low authorized offered load and step up carefully in labs only when required.

### 15.1. Offered Load, Received Rate, Loss, and Jitter

| UDP Metric | Meaning | Limitations |
| --- | --- | --- |
| Target bitrate `-b` | Rate client/server tries to transmit | Does not guarantee actual send rate hits target |
| Sender rate | App/host transmit rate per tool | Does not prove receiver received it |
| Receiver rate | UDP data counted by `iperf3` receiver | Not equivalent to real-time media decoder |
| Packet loss % | Datagrams missing in test sequence space | Does not locate which hop dropped them |
| Jitter | Arrival-time variation per tool algorithm | Not mean latency, not RTT |
| Out-of-order | Packets arriving out of order when reported | Not necessarily packet loss |

A UDP test at **1 Mbit/s** with ~0 loss does not prove a 500 Mbps link—it proves **only that UDP test path at that rate, datagram size, direction, and time**.

### 15.2. Datagram Length and MTU

Large UDP datagrams can exceed PMTU, causing fragmentation or drops depending on IPv4/IPv6/DF/policy. A 1,200-byte UDP payload fits many paths yet **is not guaranteed across every tunnel**, because IP, UDP, and encapsulation headers add overhead.

If you change `-l` and `-b` together, both packet rate (pps) and fragmentation risk change. To isolate packet size, hold **rate and direction** constant and vary **only datagram length** in the lab.

### 15.3. Real UDP/QUIC Differs from UDP `iperf3`

QUIC implements ACKs, congestion control, PMTU discovery, stream scheduling, and encryption. Simple UDP `iperf3` replicates neither QUIC/HTTP3 nor VoIP codecs/jitter buffers. Never conclude "QUIC will work fine" just because UDP `iperf3` had zero loss at 1 Mbit/s.

## 16. JSON and Logs: Saving Reproducible Evidence

Some `iperf3` versions support `-J` for JSON output, handy for automated multi-run processing. The example below **illustrates the command in documentation only**, without writing arbitrary files in user environments:

~~~bash
# Print JSON output to stdout for one bounded run.
iperf3 -c 198.51.100.20 -p 5201 \
  -P 1 -t 12 -O 2 -i 1 -J
~~~

Document clearly:

- Both **client/server versions** and exact command line.
- UTC before/after timestamps, real IPs, interfaces, port, direction, TCP/UDP, P/t/O/i.
- Rate limits, `-l` for UDP, `-w` or extra flags if used.
- Errors/tool exit code, sender/receiver, sum/per-stream intervals.
- CPU utilization, NIC counters, firewall/QoS telemetry, and background traffic.

**JSON does not automatically make a flawed test valid.** If the endpoint was wrong, server CPU saturated, or captures missed packets, JSON simply archives conditional numbers.

### 16.1. Common Mistakes When Comparing JSON

Avoid comparing `sum_sent` from one run with `sum_received` from another, or reading `end` without verifying duration. For P>1, `iperf3` outputs each stream plus an aggregate sum; never add the aggregate sum **on top of** the individual stream sums.

JSON field names/schemas differ across versions; when automating, inspect actual output of your exact binary rather than copying untested parser code.

## 17. Reading CPU, NIC, and Packet Captures to Isolate Bottlenecks

Low throughput can be **endpoint-bound**, not network-bound. Collect in the same window:

### 17.1. Linux: Read-Only Commands

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Actual route/interface to server.
ip route get 198.51.100.20
ip -br link
ip -s link show dev eth0

# TCP socket/RTT/cwnd if authorized and timely.
ss -ti

# Driver stats (NIC-dependent).
sudo ethtool -S eth0

# CPU and baseline load.
uptime
~~~

Note `ss -ti` lists many connections; match the `iperf3` socket by local/remote IP:port rather than reading any random line. `ip route get` in the default namespace does not substitute for special container/VRF routes.

### 17.2. Windows: Read-Only Resource Counters

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, SentBytes, ReceivedDiscardedPackets, ReceivedPacketErrors

Get-NetAdapter |
  Select-Object Name, Status, LinkSpeed

Get-NetTCPConnection -State Established |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, OwningProcess
~~~

### 17.3. Packet Capture Only When Truly Needed

A short capture reveals TCP SYN/MSS, ACKs, retransmissions, and ICMP errors on the exact flow; however, capturing on fast interfaces risks **dropped packets inside the capture tool**. Record exact filter, snaplen, start/end times, and kernel/NIC drops if reported.

~~~bash
# ONLY at authorized endpoint, capped at 12 seconds or 200 packets.
sudo timeout -s INT 12 tcpdump -ni eth0 -c 200 -s 128 \
  'tcp and host 198.51.100.20 and port 5201'
~~~

Note: with `-P 4`, inspect all data stream tuples plus the control flow; filtering narrowly can miss relevant traffic depending on port mapping. Never cite missing packets in a PCAP as proof of network drops without checking capture drop counters.

### 17.4. Test Hosts Can Be the Bottleneck

- One CPU core pegged by VPN encryption/TLS? (`iperf3` does not use TLS, yet VPNs encrypt outer packets.)
- Client/server NIC speed limits or driver RX drops.
- Virtualization, vCPU scheduling, shared cloud instance bandwidth limits.
- MTU/MSS or PMTU black holes driving retransmissions.
- Wi-Fi contention/interference inflating RTT/loss under load.
- Firewall/NAT/conntrack or asymmetric QoS shaping.
- Storage is not `iperf3`'s main bottleneck since **`iperf3` does not benchmark disk**, though heavy log/file output can add overhead.

Do not raise TCP buffers or switch congestion control before separating **host CPU/NIC**, network, and application.

## 18. Common Traps When Designing Measurements

### 18.1. Changing Two Variables at Once

Run 1 uses `P=1/t=5`, Run 2 uses `P=8/t=30`, yielding different throughput. You cannot tell if the shift came from **stream count, startup/duration, or background traffic**. Run a matrix varying one variable at a time.

### 18.2. Using the Default Direction to Explain Slow Downloads

Branch client pushes data to data center; real HTTP downloads flow the opposite way. Use `-R` or align client/server roles with topology.

### 18.3. Equating `--bidir` with the Sum of Two Separate Runs

Simultaneous traffic creates queue/CPU/link competition. Report directions and timestamps separately; never compare directly as identical conditions against sequential runs.

### 18.4. Using `P=8` to Claim One Flow Reaches Line Rate

`P=8` uses eight TCP congestion windows potentially across different ECMP paths/queues. It proves only an eight-flow aggregate, not single-flow capability.

### 18.5. Calling Loss Under Excessive UDP `-b` a Natural Network Fault

Generating traffic past link/queue capacity induces loss; that is an effect of **offered load**, not a fault under normal lower app load. Test at authorized rates and state the target clearly.

### 18.6. Reading Only the Final Aggregate Line

Hides startup ramps or drops in the last 5 seconds from shaping/CPU. Inspect `-i` intervals, sender/receiver summaries, and CPU/link metrics.

### 18.7. Ignoring Server-Side CPU and Network Interfaces

Client sees 80 Mbps while the server sits on a 100 Mbps NIC or throttled vCPU. Check both endpoints before blaming the WAN.

### 18.8. Calling TCP `Retr` "Packet Loss Percent"

`Retr` is a TCP stack retransmission counter, not directly convertible to `% dropped packets` at a router. Correlate captures/ACKs, NIC counters, and timelines.

### 18.9. Concluding the App Is Fine Because `iperf3` Is Fast

`iperf3` measures neither DNS, TLS certificates, HTTP 502s, gRPC deadlines, nor app disk I/O. An application can be slow at higher layers or traverse a proxy path.

### 18.10. Ignoring `iperf3` Version/Compatibility

Unsupported `--bidir` flags or `iperf2`-server/`iperf3`-client mismatches fail the tool; that is not "0 Mbps network".

### 18.11. Omitting Background Traffic

Concurrent backups/replications or QoS events can skew A1 vs. A2 even on static routes. Log UTC and background utilization; never compare tests hours apart to claim WAN asymmetry.

### 18.12. Failing to Cap Test Load

High stream counts or high-rate UDP can disrupt live services and self-induce congestion. Require authorization, a test plan, and abort criteria beforehand.

## 19. Ten Diagnostic Scenarios with Solutions

### Scenario A — Slow Download Yet Default Test Is Fast

**Data:** Branch client runs `iperf3 -c server -P 1` and gets 600 Mbps, yet HTTP downloads from data center to branch reach only 90 Mbps. `-R -P 1` also reads ~100 Mbps.

**Interpretation:** Default tested **branch→datacenter**, the wrong direction for downloads; reverse testing confirms directional asymmetry. Check QoS/shaping, routes, receiver NIC, CPU, and TCP loss in server→client direction. Do not jump to blaming the ISP.

### Scenario B — `P=1` Low, `P=4` High

**Data:** `P=1/t=12` gets 80 Mbps; `P=4/t=12` gets 310 Mbps in the same direction. RTT 90 ms; single-connection app is slow.

**Interpretation:** Multi-flow aggregate is higher, possibly pointing to `cwnd`/BDP, per-flow policies, or ECMP. Do not assume `tcp_rmem` must be enlarged. Inspect TCP RTT/`cwnd`/`rwnd`, retransmissions, CPU, and per-flow paths.

### Scenario C — `P=4` Improves Very Little

**Data:** `P=1` gets 92 Mbps, `P=4` gets 95 Mbps; test host NIC is 100 Mbps.

**Interpretation:** Likely a ~100 Mbps bottleneck at the NIC/link or policy; check negotiated link speed, switch/QoS, and CPU. Never jump to `P=64`—that only adds congestion.

### Scenario D — First 2 Seconds Fast Then Drops

**Data:** Interval 0–2s hits 500 Mbps, subsequent seconds stay ~100 Mbps; pattern repeats consistently.

**Interpretation:** Could be token-bucket traffic shaping burst exhaustion, queue/drops, CPU thermal throttling, or background load. Hold `P=1` and run an approved duration capturing the pattern; correlate device/policy counters and CPU. Never declare a shaper exists from a single interval.

### Scenario E — Bidirectional Slower Than Two Sequential Runs

**Data:** Default hits 300 Mbps and `-R` hits 280 Mbps separately; `--bidir` gets only 170 Mbps each way.

**Interpretation:** Simultaneous traffic may contend for CPU, Wi-Fi airtime, queues, VPN encryption, or shared link resources. Never sum 170+170 and say "network is only 340 Mbps total" if conditions differ; inspect direction, RTT, and queues under load.

### Scenario F — High UDP Loss When Offered Load Exceeds Link

**Data:** UDP `-b 200M` on a 100 Mbps access link yields 90 Mbps received with high packet loss; UDP `-b 10M` shows near-zero loss.

**Interpretation:** Pushing 200 Mbps deliberately exceeded link capacity, so loss there does not prove the network fails under 10 Mbps load. Keep load within authorized bounds, step gradually if locating congestion onset, and record sender/receiver and jitter.

### Scenario G — `iperf3` TCP Succeeds Yet HTTPS Fails TLS

**Data:** TCP `iperf3` between hosts achieves 500 Mbps; HTTPS to the public URL fails certificate verification.

**Interpretation:** `iperf3` performs neither TLS/HTTP handshakes nor URL path traversal and may hit a different endpoint/path. Investigate SNI/certificate chain/trust store and proxy/CDN instead of raising `P` or bandwidth.

### Scenario H — Sender/Receiver Discrepancy

**Data:** Sender prints ~350 Mbps while receiver prints ~315 Mbps on one run. Reporter reads only sender and declares "guaranteed 350 Mbps bandwidth".

**Interpretation:** Check duration/omit alignment, TCP in-flight/counters, retransmissions, stream aggregation, and tool version. Report both values rather than calling the 35 Mbps gap direct packet loss.

### Scenario I — Wi-Fi Throughput Fluctuates Every Interval

**Data:** With `P=1/t=12`, rate swings 50–300 Mbps per second; Wi-Fi NIC reports changing PHY rates and weak RSSI.

**Interpretation:** Wi-Fi airtime/interference, rate adaptation, retries, or roaming may be driving swings. Repeat under identical location/channel and correlate Wi-Fi telemetry rather than tweaking TCP windows. `P=4` might alter airtime contention without fixing weak signal.

### Scenario J — IPv6 Route Differs from IPv4

**Data:** Same hostname, `iperf3 -4` hits 250 Mbps while `-6` hits only 50 Mbps; the IP families traverse different tunnels/ISPs.

**Interpretation:** These are two network paths differing in routing, PMTU, firewalls, source IPs, and QoS. Never claim "IPv6 protocol is inherently slower" from one test pair. Log addresses, routes, sources, and metrics in both directions.

## 20. `iperf3` Measurement Log Template

~~~text
Incident ID, operator, and approval:
UTC test window, client/server locations:
Original app symptom and blast radius:
Question/hypothesis to test:
iperf3 client version/build:
iperf3 server version/build:
Server IP/port; client local source IP:
IPv4/IPv6, route/VRF/VPN/interface:
Did TCP control connectivity succeed?:
Protocol TCP or UDP:
Direction client->server, -R, or --bidir:
Stream count -P:
Duration -t, omit -O, interval -i:
UDP offered bitrate -b, datagram length -l:
Rate limit/pacing flags if used:
Run count, sequence, and cool-down pauses:
Full command line and tool exit code:
Sender transfer, bitrate, retransmissions:
Receiver transfer, bitrate:
Per-stream and aggregate sum, interval summary:
UDP packet loss %, jitter, sender/receiver:
Client/server CPU, NIC speed, RX/TX errors/drops:
Background traffic, QoS/shaper/queues, RTT:
Packet captures/logs and confidence limits:
Baseline and single-variable comparison runs:
Observations E1/E2/E3 with sources and UTC:
Hypotheses H1/H2, supporting/refuting evidence:
Additional low-impact checks:
Change owner/rollback if configuration changes needed:
Conclusion within test scope, remaining unknowns:
~~~

### 20.1. Example of a Grounded Conclusion

> "Between 02:10–02:18 UTC, a test client at the branch and server at the data center running matching `iperf3` versions tested IPv4 over VPN. With TCP `-P 1 -t 12 -O 2`, client→server reached ~280 Mbps while server→client via `-R` reached ~85 Mbps. Both runs used identical endpoints, ports, and durations, with no CPU saturation observed. Data indicates **single-flow TCP throughput in the server→client direction was lower than the reverse direction during the test window**. Evidence is insufficient to determine whether QoS, link asymmetry, routing, TCP retransmissions, or NIC caused the gap; correlate directional queue/drop counters and TCP RTT/retransmissions before altering configurations."

Never write "ISP download is only 85 Mbps at all times" from a single `iperf3` run.

## 21. Self-Assessment Exercises with Answers

### Exercise 1 — Default Transfer Direction

Branch `iperf3` client connects to data center server via `iperf3 -c SERVER`. Which way does data flow?

**Answer:** **client → server**, meaning branch → data center in this topology.

### Exercise 2 — Measuring Download to Client

Need to test server sending data to client. Which flag applies?

**Answer:** `-R`. Client still opens the control session, yet the server acts as data sender in reverse mode.

### Exercise 3 — Is Simultaneous Bidirectional Identical to Two Sequential Runs?

Is running default then `-R` back-to-back equivalent to `--bidir`?

**Answer:** No. `--bidir` generates simultaneous traffic that contends for queues, CPU, and link resources; two sequential runs measure separate time windows.

### Exercise 4 — What Does `P=4` Measure?

`P=1` hits 100 Mbps, `P=4` hits 350 Mbps. Can you say a single-TCP-connection app will reach 350 Mbps?

**Answer:** No. 350 Mbps is the sum of multiple TCP streams; a single app connection has different congestion control/RTT and path behavior.

### Exercise 5 — Why Changing `P` and `t` Together Is Flawed

Run A uses `-P 1 -t 5`, Run B uses `-P 8 -t 30`. Run B is faster. Which cause is identified?

**Answer:** Neither. Changing **two variables** hides whether higher throughput came from multiple flows, startup/duration differences, or shifting background load.

### Exercise 6 — What Is Omit `-O` For?

What does `-t 12 -O 2` mean?

**Answer:** Requests a 12 s test duration while omitting the initial 2 s from applicable summary stats to reduce startup skew. Never report the test ran for only 10 s.

### Exercise 7 — What Do Intervals Reveal?

0–2s reads ~500 Mbps, later seconds read ~100 Mbps. Is reading only the final summary enough?

**Answer:** No. Intervals reveal throughput dropping over time, prompting checks of shaping/token buckets, queues, CPU, background traffic, and repeatability.

### Exercise 8 — Is UDP `-b` a Capacity Measurement?

Running `-u -b 1M` yields 1 Mbps received with 0 loss. Can you conclude the WAN maxes out at 1 Mbps?

**Answer:** No. That was a **1 Mbps target offered load**; the test did not attempt to measure maximum capacity.

### Exercise 9 — UDP Loss When Sending Too Hard

100 Mbps link, `iperf3` UDP `-b 200M` drops packets. Does this prove the network fails under 20 Mbps load?

**Answer:** No. Testing at 200 Mbps deliberately exceeds capacity and induces congestion. Measure at rates matching real load and authorization.

### Exercise 10 — What Do TCP Retransmissions Mean?

`iperf3` prints `Retr=25`. Did a router definitely drop exactly 25 packets?

**Answer:** No. `Retr` is a TCP stack/tool retransmission statistic that identifies neither the drop hop nor raw network packet-loss percentage.

### Exercise 11 — Sender and Receiver Differ

Sender 350 Mbps, receiver 315 Mbps. Should you report 350 Mbps as proven path throughput?

**Answer:** No. Check reporting intervals, tool/version, stream aggregation, TCP in-flight/retrans, and report both sender and receiver stats.

### Exercise 12 — Clean `iperf3` Yet HTTP 503

`iperf3` to a host hits 600 Mbps, while the API behind a reverse proxy returns HTTP 503. Should you raise `-P` to fix it?

**Answer:** No. `iperf3` tests neither LBs, TLS, upstream backends, nor HTTP status. Inspect proxy/backend logs and the exact request path.

### Exercise 13 — BDP on a High-RTT Link

Expected bandwidth 500 Mbps, RTT 80 ms. Roughly what is theoretical BDP?

**Answer:** `500,000,000 bit/s × 0.08 s = 40,000,000 bits`, or **5,000,000 bytes**. This does not mean every host must hardcode 5 MB TCP buffers.

### Exercise 14 — Version Mismatch

`iperf` (`iperf2`) server and `iperf3` client fail to shake hands. Should you log "0 Mbps network throughput"?

**Answer:** No. Those are **incompatible tool protocols**; check `iperf3` versions on both sides and the port.

### Exercise 15 — Choosing a Low-Impact Test

Users report slow downloads, no tests run yet. Choose between (a) 1 Gbps UDP for 5 minutes; (b) single-stream reverse TCP for 10–12 s within caps and approval.

**Answer:** (b) is better suited to check the right direction with far smaller blast radius. Still verify link capacity and policy since even one TCP test creates notable load; without authorization, collect passive telemetry only.

## 22. Pre-Conclusion Checklist for `iperf3`

- [ ] Recorded the **diagnostic question**, application symptom, and exact topology.
- [ ] Both `iperf3` endpoints are authorized, with an impact plan and abort criteria.
- [ ] Recorded **client IP, server IP, port, source interface, IPv4/IPv6, VPN/route**.
- [ ] Verified tool is **`iperf3`** (not mixed with `iperf2`) and version supports used flags.
- [ ] Identified actual data direction: default, `-R`, or `--bidir`.
- [ ] Avoided using client→server results to claim server→client performance.
- [ ] Avoided equating simultaneous bidirectional runs with sequential runs.
- [ ] Used `P=1` as baseline or clearly justified multi-stream runs.
- [ ] Never called `P=4`/`P=8` totals single-TCP-connection throughput.
- [ ] Recorded `-t`, `-O`, `-i`, and actual reported intervals.
- [ ] Inspected per-second intervals rather than only the final aggregate line.
- [ ] Held non-tested variables constant in each comparison pair.
- [ ] For UDP, chose safe `-b` and `-l` caps without saturating production.
- [ ] Read **sender and receiver**, per-stream and sum, and loss/jitter/retrans per tool semantics.
- [ ] Checked CPU, NIC speed/drops, Wi-Fi/VPN, RTT, background traffic, and QoS policies.
- [ ] Never converted retransmission counts straight into router packet loss.
- [ ] Accounted for endpoint/OS/VM/offload limits and path differences vs. the real application.
- [ ] Separated `iperf3` transport throughput from DNS/TLS/HTTP/gRPC app outcomes.
- [ ] Used packet captures only when needed, with filters, caps, and capture-drop checks.
- [ ] Bound conclusions strictly to **path, direction, stream count, time, addresses, and authorized scope**.
- [ ] Any QoS, TCP window, MTU, or route change has an owner, baseline, canary, and rollback.

**Lesson takeaway:** Designing valuable `iperf3` tests is not chasing the highest Mbps number, but **asking the right question and controlling variables**. `-R` checks the reverse data direction, `--bidir` checks simultaneous contention, `-P` controls single vs. multiple TCP streams, and `-t`, `-O`, and `-i` define the observation window and separate startup from steady state. Pairing sender/receiver stats, retransmissions, UDP jitter/loss, CPU, routes, NICs, and application logs isolates causes reproducibly—preventing speculative network tuning.
