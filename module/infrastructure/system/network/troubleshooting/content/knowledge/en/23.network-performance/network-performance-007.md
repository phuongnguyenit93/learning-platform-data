# Distinguishing Network Limits from CPU, Disk, and Sender/Receiver Process Limits

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **link rate**, **network throughput**, **application goodput**, **latency**, and **operation completion time**.
- Map the end-to-end pipeline from sending app, CPU/TLS, disk, TCP buffers, NIC, and network path to receiving socket, app, and disk.
- Use **RTT, bandwidth-delay product (BDP), TCP `cwnd`/`rwnd`, retransmissions, interface counters, per-core CPU, disk latency/IOPS, and application** metrics to isolate causes of slowness.
- Design controlled tests with `iperf3`, `curl`, Wireshark/packet captures, and Linux/Windows metrics—measuring concurrently while avoiding production impact.
- Analyze cases where one flow is slow yet multiple flows are fast; overall CPU is low yet one thread is saturated; speed is high when skipping disk writes yet drops under real app I/O.
- Write reports separating observations, hypotheses, qualified conclusions, measurement limits, and recommendations with rollback.

This lesson belongs to the **Network Performance** chapter of the `NETWORK_TROUBLESHOOTING` module: practicing a diagnostic workflow from symptoms and scope to DNS, IP, routing, TCP, TLS, and HTTP; using measurements, packet analysis, and logs to isolate root causes rather than changing configurations by guesswork.

> **Note:** `api.example.test`, `192.0.2.40`, `198.51.100.20`, `203.0.113.20` are documentation names/addresses, not public endpoints to test. Traffic generation, listener creation, or heavy load testing may run only against systems, schedules, and quotas approved by owners. Metrics in this lesson are illustrative, not measurements from a real incident.

## 1. "Slow" at Which Layer?

### 1.1. Link Rate Differs from Application Throughput

| Quantity | Question Answered | What Cannot Be Inferred Directly |
| --- | --- | --- |
| **Link rate** | What speed did the NIC/port negotiate? | Not minimum bandwidth across the full client-to-server path. |
| **Network throughput** | How many bits/s cross an interface/hop? | Does not reveal how many useful bytes reached the application. |
| **Application goodput** | How many useful bytes/s did the app finish transferring? | Does not identify which component lowered the rate. |
| **RTT** | How long does a packet/signal take to return per test method? | Not download speed or full request processing time. |
| **TTFB** | Time from client start until receiving the first response byte? | Not full body transfer duration. |
| **Elapsed completion time** | How long did the entire operation take? | May include DNS/TLS, DB waits, disk read/write, and network. |

Proper unit conversions:

~~~text
1 Gbit/s = 1,000,000,000 bit/s ≈ 125 MB/s by unit conversion.
40 MB/s × 8 = 320 Mbit/s.
40 MiB/s ≈ 41.94 MB/s ≈ 335.54 Mbit/s.

MB: million bytes (decimal).
MiB: 1,048,576 bytes (binary).
~~~

A 1 Gbit/s link never guarantees 125 MB/s to the app: Ethernet/IP/TCP/TLS framing, ACKs, congestion, retries, CPU, disk, and app logic all have costs. If a dashboard shows 320 Mbit/s while the app reports 40 MB/s, those two figures **agree**, not conflict.

### 1.2. Separating Startup Slowness from Steady-State Transfer Slowness

~~~text
DNS -> TCP connect -> TLS handshake -> server queue/processing
    -> first response byte -> stream data -> application completion
      ^---------------------- TTFB ---------------------^
      ^---------------------- total -------------------------------^
~~~

- **Slow TCP connect:** suspect routing, SYN/SYN-ACK, firewalls, TCP backlog, path loss, or DNS/IP family.
- **Slow TLS handshake:** path RTT, TLS CPU, cert/OCSP, version, proxy.
- **Slow TTFB yet fast body stream:** suspect worker queues, DB, initial disk read, upstream services, proxy buffering.
- **Fast TTFB yet slow body stream:** suspect link/RTT/window/loss, compression/TLS, source disk, client disk/CPU.
- **App finishes slowly despite clean TCP ACKs:** suspect data processing or disk write/commit after reception.

Measure timings **on the exact request, real IP, and backend** instead of using one ping to explain every phase.

## 2. Pipeline Diagram and Bottleneck Points

~~~text
                    SENDER / SERVER
  Read file/DB/cache -> CPU encode/compress/TLS -> app write()
                              |
                       TCP send buffer
                              |
                       NIC/driver/queue
                              |
                       ROUTER/VPN/CLOUD
                 path rate, RTT, drops, policy
                              |
                       NIC/driver/queue
                              |
                       TCP receive buffer
                              |
              app read() -> CPU/TLS/decode -> Disk/DB/consumer
                    RECEIVER / CLIENT
~~~

A transfer is limited by the **component failing to feed or drain data fast enough at that moment**:

- **Sender app-limited:** sender does not produce payload fast enough; NIC is underutilized and `cwnd`/`rwnd` have headroom.
- **CPU-limited:** encoding, gzip, TLS, checksums, event loops, softirq, VPN encryption, or one hot thread.
- **Storage-limited:** slow source read, slow sink write, page-cache misses, remote storage latency.
- **Network-limited:** link/policer/queue, congestion, retransmissions, high RTT with insufficient TCP flight window, PMTU.
- **Receiver-limited:** TCP advertised window shrinks because the app reads the socket slowly or downstream queues fill.
- **Service-limited:** worker pools, DB pools, RPC concurrency, HTTP/2 flow control, application rate limits.

With reverse proxies/LBs, there are **two TCP connections**:

~~~text
Client --- TCP/TLS A ---> Edge/Proxy --- TCP/TLS B ---> Backend
             Path A        CPU/buffers       Path B
~~~

Path A speed does not prove Path B is fast; HTTP 502/504 at the client can stem from upstream TCP/TLS or a slow backend. Record source/destination IPs, ports, NAT mappings, and chosen backend for each leg.

## 3. Quick Distinguishing Indicators

| Observed Symptom | Priority Hypothesis | Needs Cross-Check |
| --- | --- | --- |
| NIC near negotiated rate, RTT climbs under load, queues/drops rise | Link/route congestion or policer | Router/link counters, loss/RTT, exact direction and path. |
| Low NIC, one CPU core 100%, total host CPU only 5% | Single-thread CPU/TLS/compression | Per-thread CPU, app produce rate, TLS/profiling. |
| CPU has headroom, source disk reads ~40 MB/s, app sends ~38 MB/s | Source disk read or remote storage | Read latency/queue, cache state, network-only control. |
| Slow receiver disk write, TCP receive window hits zero | Receiver cannot drain TCP fast enough | Receiver disk/CPU/GC/queues, TCP window updates. |
| Single TCP flow ~180 Mbit/s, multi-flow total ~740 Mbit/s | Per-flow/`cwnd`/`rwnd`/single-thread/policer | RTT/BDP, per-core CPU, P1 vs. P4 test. |
| `iperf3` fast, HTTPS slow | App/TLS/storage or different test path | Measure exact leg, port, workload, app, and CPU/disk. |
| Only upload direction slow | Asymmetric path or differing sender/sink | Reverse test, routes, CPU/disk on both sides. |
| HTTP TTFB 6 s, followed by 90 MB/s download | App queue/DB/workers | Tracing, proxy upstream timings, DB metrics. |
| Fails only on large data while initial SYN/TLS work | PMTU/packet size, disk, or flow control | ICMP PTB, retransmissions, size threshold, disk. |

One clue is **never conclusive proof**. For example, zero window can come from slow disk writes or an application deliberately pausing; each candidate needs independent metrics.

## 4. Network Limits: Link, RTT, TCP, and Packet Loss

### 4.1. Checking Link/Routing on the Exact Hop

Linux read-only inspection:

~~~bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 203.0.113.20
ip -s link show dev ens160
ethtool ens160
ethtool -S ens160
~~~

Check `Speed`/`Duplex`/`Link detected` if driver-supported, RX/TX bytes, errors, dropped/overruns, and driver counters. Distinguish:

- Cumulative counters since interface up **are not** rates; take deltas over a 1–10 s test window.
- `Speed 1 Gbit/s` describes only the local link, not the full path or cloud/VPN policers.
- Virtual interfaces may not report meaningful link speeds.
- `rx_dropped` varies in semantics by driver; never treat every drop as Internet packet loss.
- Route lookup shows the **expected** next hop/source, while an app might use a proxy, VRF, or different network namespace.

When traffic does not saturate the link yet throughput stays low, hold off on upgrading capacity; inspect sender, receiver, TCP, and policy limits.

### 4.2. RTT and Bandwidth-Delay Product (BDP)

~~~text
BDP ≈ capacity (bits/s) × RTT (s)

Example:
  Capacity = 1,000,000,000 bit/s
  RTT      = 0.040 s
  BDP      = 40,000,000 bits = 5,000,000 bytes ≈ 5 MB
~~~

To nearly fill a 1 Gbit/s link at 40 ms RTT, roughly **5 MB of data in flight** is needed in an ideal model. If usable TCP flight size is capped at 64 KiB:

~~~text
64 KiB / 0.040 s = 65,536 bytes / 0.040 s
                 ≈ 1.64 MB/s ≈ 13.1 Mbit/s
~~~

This is a **window-based ceiling estimate** assuming a window-limited flow, not an exact TCP predictor. Real TCP also involves congestion, packet loss, ACK timing, pacing, flow control, and app delays.

### 4.3. Congestion Window and Receive Window Are Not Equivalent

| Mechanism | Who Controls It | Manifestation |
| --- | --- | --- |
| **Congestion window (`cwnd`)** | TCP sender per congestion control and path signals | Sender caps unacknowledged bytes; shrinks when congestion is detected. |
| **Receive window (`rwnd`)** | TCP receiver advertising remaining buffer space | When shrinking/zero, sender slows/stops bulk data per flow control. |
| **Socket send buffer** | Kernel and socket/app configuration | App writes into kernel fast or blocks; does not equal bytes on the wire. |
| **HTTP/2/gRPC flow control** | Application/proxy protocol layer | Stream/connection stalls despite lossless TCP path. |

Intuition:

~~~text
Data allowed "in flight" <= applicable limit of
  min(cwnd, usable advertised receive window, send constraints ...)
~~~

In Wireshark, SYN/SYN-ACK is needed to decode **TCP window scaling** accurately. Captures starting mid-handshake can show misleading raw advertised windows; never treat one packet's window field as max throughput.

### 4.4. Retransmissions Do Not Locate Packet Loss

Useful Wireshark display filters:

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_full
~~~

These are **capture-based clues/heuristics**. Missing packets from filters, kernel drops, late capture starts, or offloads skew results. To pinpoint loss:

1. Record 5-tuple, interface, timestamps, routes, and NAT.
2. Compare TCP SEQ/ACK/SACK on sender and receiver for the same connection.
3. Verify capture completeness on both ends, NIC drops, and clock offsets.
4. Inspect queue/policer/drop logs at intermediate hops.
5. Declare a drop point only when matching evidence confirms that exact hop.

### 4.5. PMTU Passes Small Packets While Stalling Large Data

VPNs/tunnels reduce Path MTU. TCP SYN and small health checks work, while large packets fail if IPv4 Fragmentation Needed or ICMPv6 Packet Too Big cannot reach the sender; upload vs. download TCP MSS/PMTUD can also differ. Inspect packet sizes, ICMP PTB, flow direction, and tunnel overhead. Never lower system-wide MTU or enable MSS clamping indiscriminately.

## 5. CPU Limits: Measure Exact Cores, Threads, and Cgroups

### 5.1. Low Total CPU Can Still Hide Heavy Saturation

~~~text
Server with 32 logical CPUs:
  One TLS encoding thread: 100% on one CPU
  Remaining CPUs: mostly idle

Host-wide average CPU: ~3.1%
Single-stream throughput: bottlenecked by that single thread
~~~

CPU limits can reside in:

- App serialization, gzip, hashing, parsing, TLS encryption.
- Reverse proxy TLS termination, mTLS handshakes, HTTP/2 frame processing.
- VPN encryption, NAT/conntrack, kernel networking, interrupts/softirqs.
- Single-threaded event loops, lock contention, worker pools, GC pauses.
- Container cgroup CPU quotas/throttling.
- VM hypervisor steal or unbalanced CPU affinity.

**Aggregate CPU cannot substitute for per-core/per-thread CPU.** A multi-threaded process can show 250% CPU under 100%-per-core accounting; that does not mean CPU exceeded 100% of the entire host.

### 5.2. Linux Observation Commands

~~~bash
date --iso-8601=seconds
uptime
mpstat -P ALL 1 5
vmstat 1 5
pidstat -u -p 1234 1 5
ps -p 1234 -o pid,ppid,stat,%cpu,%mem,comm
top -H -p 1234
~~~

`1234` is an illustrative PID; substitute the actual process. `mpstat`/`pidstat` belong to `sysstat` and may not be installed. Inspect user/system/softirq/steal, per-core usage, hot threads, runnable queues, and context switches **during the exact slowdown**.

High `%iowait` supports suspecting slow I/O, yet does not directly measure the percentage of time each request waited on disk. When CPU is low yet latency is high, inspect worker blocking, locks, network waits, and disk.

### 5.3. Cgroup Quotas and CPU Steal

A container capped at 1 CPU on a 32-CPU host can throttle even while host CPU sits at ~5%. Under cgroup v2, `cpu.stat` inside the **workload's exact cgroup** exposes `nr_throttled` and `throttled_usec`. Measure **deltas over time**, correlating CPU usage and app queues. Never raise CPU quotas or strip isolation without verifying owner/impact.

High VM `%steal` can indicate the hypervisor withheld CPU while the guest was runnable; inspect host metrics/neighbor VMs alongside. Never assume all CPU wait is a network bottleneck.

### 5.4. Interrupts/Softirq and Packet Rate

A host can handle high **packets per second** well before hitting 10 Gbit/s. Many small packets impose heavy per-packet overhead, saturating one CPU/IRQ queue. Evidence: high softirq, NIC ring drops, driver counters, per-core IRQ imbalance. Only tune RSS/IRQ affinity/offloads with a baseline, owner, and rollback; host packet captures can also be distorted by TSO/GSO/GRO.

## 6. Disk Limits, Page Cache, and Remote Storage

### 6.1. Slow Source Reads or Slow Destination Writes

~~~text
Source file -> page cache -> app read -> TCP send
                                      -> network
                                      -> TCP recv -> app read -> target disk
~~~

If the source reads at 40 MB/s, HTTP file throughput caps around there even on a 125 MB/s NIC. If the receiver writes at only 25 MB/s, the app drains the socket slowly, TCP receive window shrinks, and the sender stalls.

`Page cache` can serve repeated reads of the same file at RAM speeds rather than physical disk speeds. Comparing "file A from cache" against "file B from disk" is not a fair test under identical conditions.

### 6.2. Storage Metrics to Measure

| Metric | Meaning | Caveat |
| --- | --- | --- |
| Read/write MB/s | Data rate through device/volume | Compare against limits and app volume. |
| IOPS | I/O operations per second | Random small I/O hits IOPS ceilings before MB/s. |
| Await/latency | Time for I/O completion | Rising alongside slow requests is a strong clue. |
| Queue depth | Outstanding I/O requests | Good/bad values vary by device and multi-queue design. |
| Device `%util` | Fraction of sample time with active I/O | Not an absolute saturation gauge on multi-queue NVMe/SSDs. |
| Cache hit/miss | Data served from RAM vs. physical disk | Can make repeat tests unusually fast. |
| Remote storage metrics | NFS/SMB/object store/cloud block volumes | Local disk counters may miss backend storage bottlenecks. |

### 6.3. Linux Read-Only Commands

~~~bash
iostat -xz 1 5
pidstat -d -p 1234 1 5
vmstat 1 5
df -h
~~~

Inspect the exact volume holding the source/target file. `df` shows free space, not I/O throughput. If files sit on NFS/SMB, slowness may stem from a **separate storage network and server**; never glance at local NVMe and rule out disk.

Never run destructive `dd`/`fio` write benchmarks on production data devices just to "test": you risk corrupting data, filling disks, and polluting page caches. Use approved test environments and datasets only.

## 7. Sender and Receiver Process Limits

### 7.1. Application-Limited Sender

A TCP sender with ample `cwnd`, `rwnd`, link, and RTT still runs slowly if it fails to feed bytes steadily:

- Each batch waits on DB queries, JSON processing, or compression.
- Small worker pools, single-threaded socket writers.
- Token-bucket rate limits, proxy throttling, or dependency waits.
- Blocked event loops or GC pauses.
- Application sends chunks sequentially, awaiting business-level ACKs before the next chunk.

**Signs:** NIC TX has headroom; TCP is not continually `cwnd`- or `rwnd`-capped; app logs show gaps between writes or internal queue growth.

### 7.2. Application-Limited Receiver

The receiver may stop draining the socket due to:

- Slow disk writes or DB commits.
- CPU-heavy decoding/decompression.
- Full worker queues, lock contention, GC pauses.
- Intentional backpressure.

As the receive buffer fills, TCP window can hit 0. **TCP Zero Window is flow control**, not automatically a network fault. To prove disk is the cause, observe receiver disk write latency/queues, app socket read rate, and TCP window events sharing timestamps.

### 7.3. Distinguishing Bytes Passed to `write()` from Completed Bytes

~~~text
A. App generates bytes
B. OS accepts bytes into TCP send buffer
C. NIC/path delivers packets
D. Peer TCP ACKs bytes
E. Receiver app reads bytes
F. Receiver processing/commit/fsync finishes
~~~

`write()` returning at B proves neither D nor F. A TCP ACK at D does not prove a database commit finished at F. Therefore application goodput, TCP throughput, and business completion time can diverge sharply.

### 7.4. HTTP/2 and gRPC

HTTP/2 streams and connections carry their own flow control, **independent of TCP receive window**. A gRPC stream can stall on deadlines, max concurrent streams, producer/consumer pacing, queues, proxy buffering, or RPC retries even with zero TCP loss. Inspect HTTP/2/gRPC metrics and logs rather than relying solely on TCP flags.

## 8. Preparing Concurrent Measurements

1. Identify request/workload, useful bytes, source/destination IP:port, route, proxy, IP family, and **data direction**.
2. Map network, sender app, receiver app, source disk, target disk, and dependencies.
3. Log host clocks/offsets; select baseline and fault windows.
4. Sample per-core/process CPU, disk I/O/latency, NIC bytes/drops, and TCP sockets concurrently.
5. Record app speed (bytes/total time), TTFB, request IDs, HTTP/gRPC status, and retries.
6. Run **one** approved controlled comparison; never change firewalls, MTU, concurrency, buffers, and TLS simultaneously.
7. State confidence levels and change configurations only after owner approval.

~~~text
10:19:50  Start baseline CPU/disk/NIC/socket capture
10:20:00  Start bounded test request
10:20:01  Measure rate + resource usage + app logs
10:20:10  Measure rate + TCP RTT/retransmissions/window
10:20:20  End test; record bytes, status, duration
10:20:25  Preserve captures/metrics to align timelines
~~~

Never measure TCP at 10:20 and take a CPU snapshot at 10:30 to claim CPU did not cause the earlier slowdown. A multi-second stall needs matching time resolution—5-minute averages hide a 2-second 100% spike.

## 9. Controlled Comparisons with `iperf3` Within Safe Bounds

### 9.1. What Does `iperf3` Measure?

`iperf3` transfers synthetic data between an **`iperf3` client and `iperf3` server**. TCP tests report throughput, retries, and transport info depending on version/OS. It **does not replicate** disk reads, JSON parsing, TLS termination, HTTP gateways, gRPC, queues/DBs, or receiver disk writes.

Therefore:

- **Fast `iperf`, slow HTTPS:** suspects include app, disk, TLS, or proxy—or `iperf` traversed a different port/path.
- **Slow `iperf`:** check test endpoint CPU, routing, windows, packet loss, QoS, and background load before blaming the ISP.
- **One flow slow, multi-flow fast:** suggests TCP `cwnd`/`rwnd`, RTT/BDP, single-core CPU, per-flow policer, or ECMP; it does not mean every app should raise connection counts.

### 9.2. Preparing a Test Server

Use only an owner-approved endpoint. Illustrative example:

~~~bash
iperf3 --version
iperf3 -s -p 5201
~~~

`-s` opens a TCP listener, modifying system state. Never open public port 5201 on production or run tests without schedules, abort mechanisms, quotas, and security approval.

### 9.3. Three Controlled Runs

Assuming test server `192.0.2.40` (replace with authorized real IP):

~~~bash
# Single TCP stream client -> test server.
iperf3 -c 192.0.2.40 -p 5201 -t 10 -O 2 -P 1 -J

# Single TCP stream reverse server -> client.
iperf3 -c 192.0.2.40 -p 5201 -t 10 -O 2 -P 1 -R

# Four TCP streams, only with permission and quota.
iperf3 -c 192.0.2.40 -p 5201 -t 10 -O 2 -P 4
~~~

- `-t 10`: test duration.
- `-O 2`: omits initial warm-up per tool mechanics.
- `-P`: parallel TCP stream count.
- `-R`: reverses data direction.
- `-J`: JSON output where supported.

**Warning:** TCP `iperf3` tries to consume all free bandwidth, filling queues and disrupting peer services. Run tests **sequentially**, briefly, with approval, monitoring CPU/disk/links on both ends. Never crank streams into the dozens just to "hit line rate".

### 9.4. Example Where Single Flow Differs from Multi-Flow

~~~text
P1: 180 Mbit/s
P4: 740 Mbit/s aggregate
Local link: 1 Gbit/s
RTT: 60 ms
~~~

P4 indeed achieved higher aggregate throughput in that test, yet verify TCP windows/BDP, per-flow policies, per-core CPU, tool threading, and ECMP. `iperf3` on port 5201 need not share QoS, path, or proxy with HTTPS/443. Never declare the app's network "definitely healthy" from a fast `iperf` run.

### 9.5. UDP Testing Carries Distinct Risks

UDP mode `-u` with rate cap `-b` works in prepared environments, yet never fire high-rate UDP to probe saturation. `iperf` UDP loss/jitter can originate from sender/receiver CPU or schedulers rather than routers. For QUIC/DNS, run protocol-matched tests rather than extrapolating from TCP MSS.

## 10. Measuring HTTP/TLS and Application Throughput with `curl`

### 10.1. Bounded Read-Only Check

Against an **authorized** health/dataset endpoint:

~~~bash
curl -sS --connect-timeout 4 --max-time 30 \
  -o /dev/null \
  -w 'remote=%{remote_ip} local=%{local_ip} http=%{http_code} bytes=%{size_download} speed_Bps=%{speed_download} dns_s=%{time_namelookup} connect_s=%{time_connect} tls_s=%{time_appconnect} ttfb_s=%{time_starttransfer} total_s=%{time_total}\n' \
  https://api.example.test/health
~~~

Notes:

- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, and `time_total` are **cumulative timestamps from transfer start**—never label individual numbers as standalone phase durations.
- `speed_download` is downloaded bytes/s per `curl` stats, not link speed.
- `-o /dev/null` **skips writing the body to disk** while still downloading data, running TLS, and loading the server.
- `http=000` indicates no valid HTTP status arrived, not an HTTP 000 status from the server.
- Proxy environments can make `remote_ip` the proxy's IP; log route/proxy and real backend.
- Never use `curl -k` to skip TLS certificate checks or issue heavy state-changing POST/PUTs.

### 10.2. Timing Patterns and Hypotheses

| Pattern | Branch to Investigate |
| --- | --- |
| DNS takes seconds, connect is fast | Resolver/upstream DNS/AAAA selection. |
| TCP connect times out, no TLS | Route/firewall/SYN return, listener. |
| Fast connect, slow TLS handshake | TLS CPU/server policy, round trips, proxy. |
| Clean TLS, 7-second TTFB | Worker pool, DB, queue, source disk read, upstream service. |
| Fast TTFB, 40 MB/s body transfer | Steady-state network, CPU/TLS, source read, receiver read/write. |
| `curl` discard fast, app file save slow | Receiver disk/processing may limit; still compare tools/workloads. |

A request returning HTTP 502 at a proxy may have healthy client → proxy while failing at proxy → upstream. Separate legs rather than measuring the wrong segment.

## 11. Linux: Timely TCP Socket and Resource Inspection

### 11.1. TCP Socket of the Failing Flow

~~~bash
date --iso-8601=seconds
ss -tin
~~~

Locate the exact source/destination IP:port. Depending on kernel/tool version, output may include `rtt`, `rto`, `cwnd`, `ssthresh`, `retrans`, `pacing_rate`, `mss`, `pmtu`, `advmss`, `bytes_sent`, `bytes_acked`, `rwnd_limited`, `sndbuf_limited`, or `app_limited`.

- Not every field appears on every socket.
- `advmss` is not measured PMTU.
- One snapshot does not represent an interval; take deltas to compute rates.
- `ss -ti` on the host may miss processes inside other network namespaces.

TCP/IP stack counters:

~~~bash
nstat -az
~~~

These are host/namespace-wide counters and **do not automatically attribute** all retransmissions to the request under investigation. Compute deltas over the same window, inspect peer flows, and correlate with PCAPs if needed.

### 11.2. Collecting Metrics Concurrently

~~~bash
# Interface/driver.
ip -s link show dev ens160
ethtool -S ens160

# Per-core and per-process CPU.
mpstat -P ALL 1 5
pidstat -u -p 1234 1 5

# Disk and per-process I/O.
iostat -xz 1 5
pidstat -d -p 1234 1 5

# TCP sockets.
ss -tin
~~~

These are read-only examples (`1234` is a placeholder PID). Sampling commands **should run concurrently via appropriate monitoring**; running `mpstat 1 5` followed sequentially by `iostat 1 5` observes two separate windows. Record timestamps/clock offsets and workloads.

Low CPU/disk snapshots taken after an error cannot rule out a 2-second spike during the incident. Check historical metrics at adequate resolution.

## 12. Windows: Sockets, NICs, CPU, and Disk

Read-only PowerShell:

~~~powershell
Get-Date -Format o
Get-NetAdapter | Select-Object Name, Status, LinkSpeed
Get-NetAdapterStatistics | Select-Object Name, ReceivedBytes, SentBytes
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
Get-Process -Id 1234 | Select-Object Id,ProcessName,CPU,WorkingSet64
~~~

`CPU` in `Get-Process` is usually **cumulative CPU seconds**, not instantaneous percentage. Compute deltas/counters to spot hot threads/cores.

Example performance counter command (counter names vary by OS language/version):

~~~powershell
Get-Counter -Counter '\Processor(_Total)\% Processor Time','\PhysicalDisk(_Total)\Avg. Disk sec/Transfer','\Network Interface(*)\Bytes Total/sec' -SampleInterval 1 -MaxSamples 5
~~~

Inspect **per-logical-core/thread CPU**, exact disk volume, and actual flow NIC; total counters reflect only host aggregates. If a counter path fails, list available counters with `Get-Counter -ListSet` or Performance Monitor rather than assuming zero CPU/disk metrics exist.

VPN adapters, Hyper-V virtual NICs, driver offloads, and SMB/network storage can create gaps between host metrics, wire packets, and apps. Avoid installing extra capture drivers/profilers or generating heavy production traffic without permission.

## 13. Wireshark: Transport Clues Are Not Root Cause Conclusions

### 13.1. Selecting the Exact TCP Stream

In Wireshark:

- `Statistics → Conversations`: locate flows and IP:ports.
- `Statistics → I/O Graphs`: inspect bytes/packets over time.
- `Statistics → TCP Stream Graphs → Throughput`: inspect single-stream throughput.
- `Time-Sequence (Stevens)`: sequence progression and retransmissions.
- `Analyze → Expert Information`: dissector-based warning summary.

Ensure captures cover both directions and connection setup; verify BPF filters, snaplen, and drop stats. Stream graphs reflect only captured packets, not all traffic on the path.

### 13.2. Useful TCP Display Filters

~~~text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.analysis.zero_window_probe
tcp.analysis.window_full
tcp.flags.reset == 1
~~~

**Zero Window** supports receiver slow-consumption hypotheses (disk/CPU/GC/queues). **Window Full** indicates the sender filled the tool-estimated window. **Retransmission** may reflect network loss, reordering, delayed ACKs, or missing capture frames. **RST** can originate from an endpoint or middlebox. No single flag identifies exact cause or device.

### 13.3. Example of Receiver TCP Backpressure

~~~text
10:20:00.001  Server -> Client TCP Data Len=1448
10:20:00.005  Client -> Server ACK Window=0
10:20:01.005  Server -> Client TCP Zero Window Probe
10:20:01.010  Client -> Server ACK Window=0
10:20:05.100  Client -> Server Window Update
10:20:05.120  Server -> Client TCP data resumes
~~~

Illustrative pattern. At `Window=0`, the sender pauses bulk data even with ample network bandwidth. Inspect receiver app read rate, disk write latency, GC/CPU cgroup, and flow control; **never treat Zero Window as proof of network congestion**.

### 13.4. TLS/gRPC Operate at Separate Layers

TCP ACK confirms TCP receipt of bytes, not business transaction commits. TLS encrypts HTTP payloads; Wireshark cannot read HTTP status without authorized decryption. HTTP/2 connection/stream windows are independent flow controls; gRPC deadlines/worker pools can throttle throughput over a healthy TCP layer. Always inspect proxy/app logs and request IDs.

## 14. Single-Variable Controlled Tests

1. **Network-only vs. app:** run `iperf` on authorized endpoints/paths at the same time, comparing against app throughput while noting TLS, port, and proxy differences.
2. **RAM/cache vs. disk:** test equivalent datasets/endpoints; hot caches behave differently from cold disk, so never flush production caches impulsively.
3. **Discard vs. file write:** `curl -o /dev/null` helps isolate client disk writes from downloads, though code paths differ; pair with logs and disk metrics.
4. **One vs. multiple TCP streams:** checks per-flow window/CPU/QoS without implying production should multiply concurrency.
5. **Download vs. upload:** reversing direction swaps sender CPU/source and receiver sink, not just network direction.
6. **Compression/TLS:** compare only in approved lab/canary environments—never disable production TLS verification/mTLS to "speed things up".

Changing multiple settings at once obscures which change worked. Establish baseline and rollback before every system-impacting test.

## 15. Scenario A — Single CPU Core Slows HTTPS Download

**Hypothetical context:** A backend VM has 16 logical CPUs and a 10 Gbit/s NIC. One HTTPS connection reaches only 85 MB/s. Host-wide CPU dashboard reads ~7%, and drivers show zero unusual drops.

**Workflow:**

1. Measure concurrently: app bytes sent, NIC TX, and TCP retransmissions.
2. `mpstat -P ALL` reveals one CPU core pinned at 100% during downloads.
3. `top -H`/`pidstat` shows one TLS/compression worker saturating nearly an entire core.
4. Disk read throughput exceeds app send rate; receive window and `cwnd` are not continuously limiting.
5. A lab control distributing work across multiple workers / lowering encode cost increases throughput as predicted.

**Qualified conclusion:** Single-thread CPU is a consistent bottleneck despite low aggregate CPU. Never upgrade NICs or disable TLS in production to test. A single-shot CPU check alone would be weak evidence.

## 16. Scenario B — Slow Source Disk Despite Headroom on Link

**Context:** Server streams large files from a cloud block volume. 1 Gbit/s link, app download ~38 MB/s. Volume read throughput sits ~40 MB/s with rising latency/queues under load. NIC TX stays well below capacity.

**Cross-checks:**

- Check the exact volume holding the target file, not the OS disk.
- Sender/TLS CPU still has headroom.
- TCP ACKs/receive window show no prolonged receiver backpressure.
- Authorized network-only tests hit much higher speeds (noting possible path/port differences).
- Cached files transfer faster than cold volume reads in equivalent tests.

**Conclusion:** Source storage read path is a strong candidate; confirm disk metrics and app read patterns before changing settings. Over NFS/SMB, this may be a **separate storage network/backend** rather than local disk. Avoid running raw write benchmarks against live production volumes.

## 17. Scenario C — Slow Receiver Disk Drives TCP Window to Zero

**Context:** Client downloads files onto a high-write-latency volume. Server sends data until the receiver's advertised window hits 0, leaving only zero-window probes and window updates.

**Evidence chain needed:**

1. Wireshark logs `Window=0` right when goodput stalls.
2. Client disk write queue/latency climbs while app socket read rate drops.
3. Client CPU/GC/locks are measured to rule out non-disk causes.
4. An authorized download discarding file writes over the same path improves throughput.
5. Server shows zero concurrent network loss; data resumes promptly after Window Updates.

**Conclusion:** The receiver is not consuming data fast enough; disk write speed fits well when paired with metrics and controls. TCP flow control is protecting the receiver, not failing.

## 18. Scenario D — One TCP Flow Slow, Four Flows Fast

**Context:** `iperf3` P1 hits ~170 Mbit/s on a 1 Gbit/s link; P4 aggregates ~700 Mbit/s. RTT ~60 ms.

**Hypotheses:**

- Single flow lacks enough `cwnd`/`rwnd`/socket buffer for BDP.
- Per-flow policer or differing traffic class.
- Single-thread test endpoint/CPU limit.
- Packet loss impacting individual congestion-control loops.
- ECMP routing flows across distinct paths.
- P4 introduces contention or hurts fairness.

**Accurate conclusion:** P4 utilized aggregate capacity better in that test. It does not mean a single-stream app will reach 700 Mbit/s; inspect TCP info, per-core CPU, routes, and policies before altering concurrency.

## 19. Scenario E — Network Congestion and Queue Growth

**Context:** Under rising load, API p99 degrades; interface nears link capacity, RTT jumps from 8 ms to 95 ms, retransmissions rise, and routers log queue drops.

**Evidence to inspect:**

- RTT on the exact path/tunnel at the exact time, not off-peak pings.
- Link rate, utilization, policers/shapers/QoS, queues/drops, and actual direction.
- Sender/receiver CPU, disk, and app queues to check for coexisting local limits.
- Packet captures on both sides of the suspected segment, checking capture drops.
- Whether retransmissions come from dropped forward packets, slow ACKs, or reordering.

**Grounded conclusion:** Network congestion/queueing is a strong candidate when metrics align temporally. Still avoid blaming a specific router without hop-level logs/controls. Never guess MTU/TCP buffer tweaks.

## 20. Scenario F — High TTFB Due to Worker Pool

**Context:** TCP/TLS connects in 50 ms. TTFB takes ~6 seconds; once the response starts, body transfer runs at 90 MB/s. App worker queues grow and DB connection pools wait, while NIC/disk remain unsaturated during the wait.

**Analysis:**

- Fast **body streaming** after TTFB shows data transfer bandwidth is capable under those conditions.
- The 6-second wait precedes the response, pointing to app/DB/queues or upstream proxies.
- A fast `iperf3` test cannot explain TTFB; inspect request traces and proxy/backend timings.
- Verify no DNS/TLS/proxy retries occurred before the backend via timeline alignment.

**Conclusion:** Application service/queue time is the primary TTFB suspect. Never upgrade network links when worker pools or DBs are the bottleneck.

## 21. Scenario G — Pod CPU-Throttled While Host Is Idle

**Context:** A 32-CPU host sits at ~5% utilization, yet a container slows down on TLS/gzip; cgroup `nr_throttled` jumps simultaneously with throughput drops.

**Cross-checks:**

- Inspect the pod's actual cgroup/CPU quota, not host-wide CPU.
- Capture throttling deltas and CPU usage during the load window.
- Correlate hot threads, app data producer rate, and TCP `cwnd`/`rwnd`.
- Verify runtime/namespace and background workloads so you inspect the right PIDs.

**Conclusion:** Container-scoped CPU limits can bottleneck performance despite idle host CPUs. Tune quotas/workers via owner; never remove isolation or blindly raise quotas across all pods.

## 22. Scenario H — Proxy Buffering or Slow Receiver App

**Context:** Client hits `/export` via a proxy. Backend logs show fast response generation, and the proxy receives the full upstream response early yet trickles it to the client. Client sees HTTP 200 only after a long delay while the backend NIC is already idle.

**Where to measure:**

- Client-side proxy TCP/TLS A vs. backend-side proxy TCP/TLS B.
- Proxy response buffering, memory/disk spill, worker scheduling, rate limits.
- Client receive window, CPU/disk write, and proxy → client path.
- Shared request ID/trace across proxy and backend, recording timestamps and clock offsets.
- If the proxy spools bodies to temp files, **proxy** disk I/O can bottleneck despite healthy backend and client disks.

**Conclusion:** "Backend sent fast" does not mean "client received fast"; proxies have their own CPU, storage, and flow control. Never open backend firewalls or tweak network timeouts when logs prove proxy buffering.

## 23. Evidence-Based Decision Matrix

| Observation | Priority Bottleneck | Verification Step |
| --- | --- | --- |
| Port 100 Mbit/s instead of expected 1 Gbit/s | Link negotiation/cable/port | Speed/duplex and switch/router interface counters. |
| Low NIC TX, one CPU core 100% | Sender CPU/TLS/encode | Per-thread CPU, producer rate, lab control. |
| Low host CPU, pod `throttled` rising | CPU quota/cgroup | `cpu.stat` delta, cgroup scope, worker metrics. |
| Source disk read ~40 MB/s, app goodput ~38 MB/s | Source I/O/storage | I/O latency/cache, network-only control. |
| High receiver disk write await, TCP Zero Window | Receiver disk/app backpressure | App read rate, disk queue, window updates. |
| RTT and router queues/drops rise as throughput falls | Network congestion/QoS | Multi-point captures, flow-level telemetry. |
| Low P1, high P4 aggregate | Per-flow window/CPU/policy/ECMP | RTT/BDP, per-core CPU, policers, path. |
| Fast TCP/TLS, 6 s TTFB | App/DB/proxy queue | Trace spans, backend logs, worker pools. |
| Fast body download to `/dev/null`, slow save to file | Client storage/processing | Client disk metrics, same-path controlled test. |
| HTTP 502 at proxy while client TCP normal | Proxy upstream/connect/backend | Upstream flow, TLS, backend health. |
| UDP/QUIC slow while MSS-clamped TCP passes | UDP PMTU/protocol/path | UDP traffic, ICMP PTB, QUIC logs. |
| Rising TCP retransmission markers | Loss or capture artifact | SEQ/ACK/SACK, capture drops, multi-point logs. |

One incident can involve **multiple bottlenecks at different stages**. Report which phase is constrained rather than stamping a single "network slow" label.

## 24. Complete 8-Step Diagnostic Workflow

**Step 1 — Quantify the problem with units.** Record "downloaded 800 MB in 20 s = 40 MB/s" instead of "file copy is very slow". Log connection counts, concurrency, HTTP codes, timeouts, and source/destination.

**Step 2 — Verify the actual path.** DNS A/AAAA, source IP/interface, routes, VPN, NAT, LB/proxy, and upstream TCP flows. Never use an admin laptop test to represent a pod's workload.

**Step 3 — Split into phases.** DNS, connect, TLS, TTFB, body transfer, app decode/commit. Locate the slow phase before diving into counters.

**Step 4 — Measure concurrently.** NIC deltas, RTT/retransmissions/`cwnd`/`rwnd`, per-core/cgroup CPU, disk read/write latency/queues, and app queues/producers/consumers.

**Step 5 — Rule out false negatives.** Low host CPU does not rule out a hot thread; low disk `%util` does not rule out IOPS/latency; fast `iperf` does not rule out TCP/443 policy; low ping RTT does not rule out p99 queueing.

**Step 6 — Run single-variable controls.** Single/multi-flow, upload/download, network-only/app, cache/disk, discard/save, or compression in lab. Avoid running swarms of production benchmarks.

**Step 7 — State certainty levels.** Separate observed/hypothesis/not proven, timestamps/clock offsets, differing conditions, and influential settings. If captures/logs are missing, state unknown.

**Step 8 — Narrow changes with an owner.** Record baseline, rollback, exact-source test, and success thresholds. Post-change, verify throughput, tail latency, error rates, CPU, disk, and impact on other users.

## 25. Performance Incident Report Template

YAML template using **illustrative data only**, not real logs/measurements:

~~~yaml
incident_id: NET-PERF-20261208-007
topic: "Distinguishing network from CPU, disk, sender/receiver"
status: "investigating"
window:
  start: "2026-12-08T10:20:00+07:00"
  end: "2026-12-08T10:22:00+07:00"
  clock_offset: "not yet measured between client, proxy, and backend"
user_symptom:
  operation: "GET file HTTPS (read-only)"
  useful_bytes: "not yet read from actual logs"
  elapsed_seconds: "not yet measured precisely"
  observed_goodput_MBps: 40
  observed_goodput_Mbitps: 320
  expected_goodput_MBps: 90
flow:
  client_ip: "10.20.8.17"
  server_fqdn: "api.example.test"
  server_ip: "203.0.113.20"
  destination_port: 443
  protocol: "TCP/IPv4, TLS"
  stream_count: 1
  proxy_and_backend: "mapping unverified"
network:
  local_link_Mbitps: 1000
  link_observed_Mbitps: "delta calculation needed"
  rtt_ms: "not yet measured on exact TCP stream"
  retransmissions: "not yet correlated with PCAP"
  cwnd_rwnd: "not yet measured"
  qos_drops: "unverified"
sender:
  cpu_hot_core: "unverified"
  cgroup_cpu_throttle: "unverified"
  disk_read_MBps: "estimated 40; verify on exact volume"
  disk_await_ms: "unverified"
  app_bytes_produced: "not yet measured"
receiver:
  cpu_hot_core: "unverified"
  disk_write_MBps: "not yet measured"
  tcp_zero_window: "unverified"
  app_bytes_consumed: "not yet measured"
tests:
  - "Measure CPU/disk/NIC/TCP sockets in the same time window"
  - "Network-only test against authorized endpoint"
  - "Compare discard/save or cached/disk where appropriate"
observed:
  - "Illustrative app goodput 40 MB/s, equal to 320 Mbit/s"
hypotheses:
  - "Source storage may fail to supply sufficient data"
  - "Must rule out CPU/receiver window limits and network policies"
not_proven:
  - "Source disk not yet proven as bottleneck"
  - "TCP/443 network path not yet proven congestion-free"
  - "Both directions and single/multi-stream not yet compared"
next_actions:
  - "Collect simultaneous interface deltas, TCP info, per-core CPU, disk I/O"
  - "Correlate request logs, proxy upstream timings, and backend mapping"
  - "Run low-impact controlled test with approval"
changes_made: "No changes to MTU, TCP buffers, disk, or CPU quotas"
owner: "network/SRE coordinating with compute, storage, and backend"
~~~

Real reports require tool/version, ISO 8601 timestamps with offsets, actual source/dest IPs, test parameters, units, baseline results/conditions, and approver. Never paste tokens, cookies, credentials, user data files, or sensitive raw PCAPs into unrestricted tickets.

## 26. Practice Exercises and Guided Answers

### Exercise A — Convert MB/s to Mbit/s

**Prompt:** File download runs at 40 MB/s over a 1 Gbit/s NIC; dashboard shows 320 Mbit/s. Is there a contradiction?

**Answer:** No. `40 × 8 = 320 Mbit/s`. They are simply two different units. Actual rate could be bounded by network, disk, CPU, or app; units alone do not explain the cause.

### Exercise B — Single-Core CPU

**Prompt:** A 32-logical-CPU VM shows 3% total CPU yet one TLS worker saturates nearly an entire core. Can CPU be the bottleneck?

**Answer:** Yes. One sequential thread can cap a flow's throughput while other cores sit idle. Measure per-thread CPU and app bytes produced over time.

### Exercise C — Bandwidth-Delay Product

**Prompt:** 1 Gbit/s path, 40 ms RTT. Roughly what is BDP?

**Answer:** `1,000,000,000 × 0.040 / 8 = 5,000,000 bytes ≈ 5 MB`. `cwnd`/`rwnd`/sender buffers must accommodate that flight size ideally; it is not a formula guaranteeing TCP reaches 1 Gbit/s.

### Exercise D — Receive Window Zero

**Prompt:** Receiver advertises TCP `window=0`; sender stops bulk data. Can you conclude router congestion?

**Answer:** No. Zero window is flow control. Check receiver app socket reads, disk write latency, GC/CPU/queues, and window updates; router congestion is a separate hypothesis.

### Exercise E — Slow Source Disk

**Prompt:** HTTPS goodput 38 MB/s, source disk reads ~40 MB/s with rising await, 1 Gbit/s link has headroom. What check comes first?

**Answer:** Suspect source read I/O/storage; inspect exact volume, cache state, app producer rate, and network-only control; never declare the network "100% healthy".

### Exercise F — Fast `iperf3`, Slow HTTP

**Prompt:** `iperf3` port 5201 reaches 850 Mbit/s while HTTPS/443 app reaches only 280 Mbit/s. Enough to blame the app?

**Answer:** Not yet. Port/route/QoS/proxy/code path differ; `iperf` skips disk/TLS/app workloads. Confirm comparable paths and measure CPU/disk/app.

### Exercise G — P1 vs. P4

**Prompt:** One stream hits 180 Mbit/s, four streams total 760 Mbit/s. Should every request switch to four connections?

**Answer:** Not automatically. Check `cwnd`/`rwnd`/RTT/BDP, per-core CPU, per-flow QoS, ECMP, and fairness. Multi-stream can impact other users.

### Exercise H — Upload Differs from Download

**Prompt:** Download 800 Mbit/s, upload 100 Mbit/s. Can you immediately blame ISP uplink?

**Answer:** Not yet. Sender CPU/reads, receiver sink/writes, path/policers/return routes, IP family, and server behavior may differ. Test reverse direction, CPU/disk at both ends, and exact flows.

### Exercise I — Slow Client File Writes

**Prompt:** Download to discard stream is fast while saving to disk is slow; Wireshark shows zero-window. What is the stronger conclusion?

**Answer:** Suspect receiver disk/app read backpressure; check disk latency/queues and TCP window timelines. Remember differing client tools may introduce minor variations to document.

### Exercise J — Slow TTFB

**Prompt:** TCP/TLS completes in 50 ms, TTFB takes 7 s, and body streams at 95 MB/s. What should you measure first?

**Answer:** Worker queues, DB/storage queries, upstream services, and proxy/app processing time; high TTFB never proves low link bandwidth.

### Exercise K — Cgroup Throttle

**Prompt:** Host CPU is low, yet pod `nr_throttled` rises while throughput drops. Does the host network lack bandwidth?

**Answer:** No. The pod may be hitting its CPU quota despite free host CPU. Measure `cpu.stat` for the exact cgroup, hot threads, and app throughput before changing configs.

### Exercise L — Retransmissions

**Prompt:** Wireshark marks 50 retransmission flags in one minute. Can you say the firewall dropped exactly 50 packets?

**Answer:** No. That is a heuristic that can reflect missing capture packets, ACK delays, reordering, or loss. Inspect SEQ/ACK/SACK, capture drop stats, router counters, and multi-point PCAPs.

### Exercise M — CPU Measured After the Error

**Prompt:** Error happened 10:20–10:21; CPU/disk measured at 10:30 are low. Does that rule out compute/storage bottlenecks at 10:20?

**Answer:** No. Resources may have spiked transiently. Pull historical metrics at the exact timestamp or reproduce under bounded testing rather than trusting late snapshots.

### Exercise N — Multiple Bottlenecks Across Phases

**Prompt:** First 10 s encode CPU saturates, next 10 s disk write await spikes, and end of transfer hits an RTT/loss spike. Call the whole thing "slow network"?

**Answer:** No. Separate the phases; multiple bottlenecks can exist. Measure/optimize each stage and evaluate overall completion time; tuning one parameter rarely fixes the whole SLA.

## Performance Investigation Checklist

1. Have you **quantified bytes, duration, goodput, throughput, and MB/s or Mbit/s units**?
2. Have you recorded **exact flow, IP family, source/dest/port, route/VPN/proxy/LB, and send/receive direction**?
3. Have you separated **DNS, connect, TLS, TTFB, body transfer, and processing/commit**?
4. Do all CPU/disk/NIC/TCP metrics cover the **exact fault window** with timestamps/offsets?
5. Have you checked link speed/duplex, NIC throughput deltas, errors/drops, and router QoS/policers?
6. Have you read TCP **RTT, retransmissions, `cwnd`/`rwnd`, window scaling, zero-window, BDP, and PMTU** where relevant?
7. Have you inspected **per-core/thread CPU, softirq, steal, and cgroup throttling** rather than total CPU alone?
8. Have you measured disk **read/write MB/s, IOPS, latency, queues, and cache** on both sender and receiver?
9. Have you examined **app producer/consumer rates, socket buffers, worker pools, DB/queues, TLS/compression, and HTTP2/gRPC flow control**?
10. When using `iperf3`, did you verify **authorized endpoint, route, port, quota, P1/P4, `-R` direction, and CPU on both ends**?
11. Did you use `curl`/logs to separate **TTFB from body transfer speed** without treating `http=000` as an HTTP status?
12. Do you treat **PCAP retransmission/zero-window flags as transport clues rather than automatic root cause**?
13. When running controls, did you **change one variable only**, protect data, and avoid excessive load?
14. Does your conclusion separate **observed/hypothesis/not proven** and state sample/capture limitations?
15. Before config changes, did you secure **owner, approval, baseline, rollback, and post-change re-measurement from the affected source**?

## Key Takeaways

**Low transfer speed is an outcome of the entire pipeline, never automatic proof of insufficient network bandwidth.** Bottlenecks can live in links/policers/RTT/loss, yet equally in **single-core CPU, TLS/compression, cgroup throttling, source disk, target disk, TCP receive windows, worker queues, or an app not supplying bytes fast enough**. Measure goodput, TCP RTT/`cwnd`/`rwnd`/retransmissions, link counters, per-core/process CPU, disk I/O, and sender/receiver logs concurrently on the **exact flow, direction, and time**. Use `iperf3`/`curl` as bounded controls, state uncertainties clearly, and change configurations only when evidence pinpoints the bottleneck alongside verification and rollback plans.
