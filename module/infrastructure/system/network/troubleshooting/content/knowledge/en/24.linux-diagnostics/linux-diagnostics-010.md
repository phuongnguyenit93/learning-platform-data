# Correlating CPU, Softirq, and Network Usage When a Host Is Overloaded

A Linux gateway has 16 logical CPUs; average throughput is only 300 Mb/s on a 10 Gb/s link, yet APIs traversing it occasionally time out. The aggregate CPU dashboard reads roughly 25%, so on-call concludes "75% CPU is still free—it cannot be a CPU bottleneck." However, a single logical CPU may be pegged near 100% handling **RX interrupts/softirqs** for small packets while the other 15 CPUs sit mostly idle. Conversely, an app pegging one CPU doing TLS encryption can slow HTTP **without the NIC dropping a single packet**.

This lesson belongs to the **Linux Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module: building a workflow that isolates incidents from symptoms down through DNS, IP, routing, TCP, TLS, and HTTP using packets, counters, and logs. Its specific goal is **correlating CPU, interrupts/softirqs, packet processing capacity, network counters, and application latency on one unified timeline**, rather than rushing to increase socket buffers, tweak IRQ affinity, disable firewalls, or change MTU by guesswork.

> **Scope and safety:** Practice commands are primarily **read-only** on an authorized host or namespace. Numbers, timestamps, interface `enp1s0`, and IPs `192.0.2.10`/`198.51.100.20` in examples are hypothetical documentation addresses, not live endpoints. Never run load tests, `stress`, change `sysctl`, IRQ affinity, queue lengths, offloads, or reset network interfaces in production without authorization, a rollback plan, and impact monitoring. PCAPs, stack traces, and logs may contain sensitive metadata.

## 1. Learning Objectives and Diagnostic Questions

Upon completing this lesson, you will be able to:

1. Properly interpret **%user, %system, %irq, %softirq, %iowait, %steal, %idle** and explain why aggregate %CPU hides single-core saturation.
2. Trace the **NIC → hardware IRQ/NAPI → NET_RX softirq → IP/TCP/UDP → socket → application** receive path and transmit path without confusing softirq invocations with packet counts.
3. Gather aligned data in the **same time window** via `mpstat`/`sar`, `/proc/stat`, `/proc/softirqs`, `/proc/interrupts`, `ip -s link`, `/proc/net/softnet_stat`, and TCP logs.
4. Compute **bits/s, packets/s, average counted packet size, and drop deltas**; distinguish packet-rate bottlenecks from bit-rate saturation.
5. Recognize **CPU imbalance, NIC RX ring/softnet backlog pressure, slow socket-draining apps, cgroup CPU throttling, and VM steal time**, and tell them apart.
6. Correlate **SYN delays, retransmissions, TCP receive windows, DNS timeouts, and TLS/HTTP TTFB** with the exact layer backed by evidence.
7. Propose follow-up measurements and remediation only with solid evidence rather than treating a single high counter as definitive root cause.

Three initial questions:

- **Which core or resource group is busy?** User space `user`, kernel `system`, interrupts/softirqs, or CPU constrained by hypervisor/cgroups?
- **How many bytes and packets per second is the NIC handling, and on which interface/queue?** Do drop/error counters climb at the exact fault timestamp?
- **Did packets reach the TCP stack and application?** Determine from two-sided captures, socket states, TCP ACKs, request logs, and response timings—not `top` alone.

~~~mermaid
flowchart TD
    A["App reports slow network / timeout"] --> B["Pin down timestamp, host, NIC, namespace, traffic"]
    B --> C["Measure per-core CPU + irq/softirq + steal/throttle"]
    C --> D["Measure NIC bits/s, packets/s, drops, errors by delta"]
    D --> E["Compare per-CPU IRQ/NAPI/NET_RX/softnet and queues"]
    E --> F{"Where do indicators stand out?"}
    F --> G["RX/softirq queue pressure or core imbalance"]
    F --> H["App CPU/GC/TLS/scheduler or cgroup throttling"]
    F --> I["Off-host network, routing, firewall, remote server"]
    G --> J["Capture and log for exact flow; test hypotheses"]
    H --> J
    I --> J
~~~

## 2. Understanding Linux CPU Utilization Before Blaming the Network

CPU utilization measures the proportion of CPU time accounted across various states over a sampling interval; exact groupings depend on the tool and kernel version. Reading `top` or total `%CPU` alone cannot tell what the CPU is actually doing.

| Common Field | Interpretation | If Elevated, What to Inspect? |
| --- | --- | --- |
| **`%usr` / user** | User-space execution time | Process/thread CPU; serialization, encryption, JSON, compression, event loop |
| **`%sys` / system** | Kernel execution time in normal context | Syscalls, networking, filesystems, allocators, cgroups |
| **`%irq` / hard IRQ** | Accounted hardware interrupt time | Device interrupts, vectors, and affinity; not necessarily NIC |
| **`%soft` / softirq** | Accounted softirq execution time | `NET_RX`/`NET_TX` and other softirqs; check `/proc/softirqs` |
| **`%iowait`** | Idle time accounted as waiting for I/O in system context | Disk/storage/IO workloads; **not** automatically network RTT |
| **`%steal`** | Time vCPU wanted to run yet hypervisor took physical CPU | VM host oversubscription/contention; verify with hypervisor |
| **`%idle`** | Idle time | High average idle can mask one 100% pegged core |
| **`%nice`** | User code running at modified nice priority | Workload scheduling priority |

`top` often combines abbreviations like `hi`, `si`; `mpstat` shows `%irq` and `%soft` columns separately. **`%soft` is not `%network throughput`**: one softirq invocation can process a batch of many packets, and high `%system` is not automatically caused by the network stack.

### 2.1. Why 25% Total CPU Can Still Be Bottlenecked

If a host has 16 logical CPUs and **a single core runs at 100%**, simple aggregate CPU reads roughly **6.25%** if others are idle. If 4 cores hit 100% and 12 sit idle, average utilization is **25%**. One receive queue pinned to one CPU—or an app with a single worker draining sockets—can still hit a **single-core wall**.

~~~text
Hypothetical example: 8 logical CPUs, measured over the same 10 seconds

CPU0  busy 100%  (softirq 74%, system 20%, user 6%)
CPU1  busy  20%
CPU2  busy  10%
CPU3  busy  10%
CPU4  busy  10%
CPU5  busy  10%
CPU6  busy  10%
CPU7  busy  10%

Average busy = (100+20+10+10+10+10+10+10)/8 = 22.5%
~~~

The host appears to have "77.5% free CPU," yet CPU0 is saturated. Measure **IRQ vectors, RX queues, `NET_RX` processing, app thread affinity, and packet rates**; never declare a NIC queue saturated from a hypothetical CPU table alone.

### 2.2. Load Average, Run Queue, and iowait Are Not Bandwidth

- **Load average** on Linux includes runnable tasks plus uninterruptible sleep tasks (often `D`), so it equals neither %CPU busy nor active TCP connections.
- **Long run queues** suggest tasks waiting for CPU; verify via per-CPU/process sampling and scheduler metrics.
- **`iowait`** accounts CPU idle time while waiting on local I/O per kernel rules, not directly "TCP timeout" or "WAN latency."
- **`%steal`** inside a VM delays packet processing and app threads even when guest load hasn't risen; pair with hypervisor telemetry.
- Under **cgroup v2**, a process can hit CPU quota throttling and spike latency even while host CPUs sit mostly idle.

**Never infer from high load average that the NIC is saturated, or from high `%soft` that a DDoS is underway.** Correlate with flows, NIC counters, pps, and app logs.

## 3. Path of an RX/TX Packet Inside Linux

On typical Linux NICs/drivers, packet reception flows from NIC frame arrival and DMA/ring placement to an interrupt or completion signal; driver/NAPI polls packets in batches; Linux runs softirqs, network stack/IP/TCP/UDP, socket receive buffers, and finally the app process. Exact stages vary across kernels, drivers, offloads, virtual devices, XDP/eBPF, and userspace datapaths.

~~~mermaid
flowchart LR
    NIC["NIC RX queue / ring\nDMA descriptors"] --> IRQ["IRQ / MSI-X\ninterrupt moderation"]
    IRQ --> NAPI["NAPI poll\nbatching by budget"]
    NAPI --> SOFT["NET_RX softirq\nor ksoftirqd/threaded path"]
    SOFT --> IP["IP, TCP/UDP, GRO, filtering\nrouting/conntrack per host"]
    IP --> SOCK["Socket receive queue"]
    SOCK --> APP["Application thread\nrecv/read/TLS/HTTP"]
    APP --> TX["Socket send, qdisc,\nNIC TX/completions"]
~~~

### 3.1. How Hardware IRQs Differ from Softirqs

A **hardware interrupt (hard IRQ)** is the device/driver signal alerting a CPU of an event. Modern NICs typically use **MSI-X** across multiple RX/TX queues. Drivers curb interrupt frequency via **interrupt moderation/coalescing** and use **NAPI** to poll batches of packets. **`NET_RX` softirq** executes packet receive work outside hard-IRQ context—it is **not one interrupt per packet**.

- `/proc/interrupts` lists interrupt vectors and per-CPU event counts; names like `enp1s0-rx-0` depend on driver.
- `/proc/softirqs` tracks softirq execution counts per CPU, including **`NET_RX`, `NET_TX`**, and others (`TIMER`, `SCHED`, `RCU`).
- One `NET_RX` softirq invocation can handle dozens of packets; **+10,000 `NET_RX` does not mean +10,000 packets**.
- Packets can run directly in softirq right after NAPI or defer to **`ksoftirqd/N`** task context; modern drivers/kernels also support threaded NAPI and busy polling in certain configs.
- **`NET_TX`** handles TX completions and deferred transmits; never derive TX packet counts from `NET_TX` invocations.

### 3.2. Network-Processing CPU Differs from Application CPU

Suppose a gateway forwards packets while running a TLS proxy:

- RX/TX/IP/conntrack/firewall increase kernel/softirq CPU.
- Proxy TLS encryption/decryption and payload serialization raise **user CPU**, with syscalls and socket handling adding some kernel CPU.
- TCP retransmissions can arise from WAN loss, yet also from the host falling behind on RX queues/softnet or a stalled app reader.
- TCP zero receive window can come from a **slow app consumer** rather than NIC RX ring drops.

Always pinpoint **the earliest stage where time or packets are lost** by measurement: NIC ring → softnet/backlog → socket → app → remote path.

### 3.3. Exceptions Where Counters Miss Packets

- **GRO/LRO** coalesces multiple receive segments; **TSO/GSO** segments large sends at the NIC. Host PCAPs show different packet sizes/counts than wire frames.
- **XDP** can drop/redirect packets very early; **AF_XDP/DPDK** or NIC offload/switchdev can bypass standard kernel TCP/IP paths.
- **`veth`/bridges/tunnels**, containers, and Kubernetes add extra qdiscs, iptables/nftables, conntrack, and interface counters.
- **Interrupt moderation** keeps hard IRQ counts far below packet counts; that is normal behavior.

Never assume every line-rate packet increments host `/proc/softirqs`; confirm the **actual datapath** before interpreting counters as loss.

## 4. Collecting Aligned Metrics in the Same Window

If the fault happened between 10:00:00 and 10:00:30, sample **that exact 30-second window** (e.g., at 1–5 s granularity as permitted by load/policy) instead of comparing peak CPU against next-day NIC counters.

| Layer | Metrics to Record | Read-Only Observation | What Cannot Be Inferred Alone |
| --- | --- | --- | --- |
| **Host/core CPU** | User, system, irq, softirq, iowait, steal per CPU | `mpstat -P ALL 1 5`, `top`, `/proc/stat` | Which specific process/gateway drove CPU |
| **Task/process** | Per-process/thread %CPU, run queue, context switches | `top -H`, `pidstat -t` if installed | Low CPU means not cgroup-throttled |
| **IRQ** | Per-vector, per-CPU counters | `cat /proc/interrupts` | One IRQ equals one packet |
| **Softirq** | Per-CPU `NET_RX`/`NET_TX` counts | `cat /proc/softirqs` | Softirq count equals packet count |
| **Softnet** | Per-CPU processed/dropped/time_squeeze | `cat /proc/net/softnet_stat` | Identical column layout across all kernels |
| **NIC** | RX/TX bytes/packets/errors/dropped | `ip -s link`, `sar -n DEV,EDEV` | `RX dropped` equals end-to-end packet loss |
| **NIC driver** | RX queue misses/no-buffers/ring drops | `ethtool -S` if supported | Universal counter definitions across vendors |
| **Network transport** | TCP retransmits, listen backlogs, socket queues | `ss -s`, `ss -ti`, `nstat` | One retransmit proves CPU is at fault |
| **Cgroup/VM** | CPU throttling, PSI, steal | `cpu.stat`, `cpu.pressure`, `mpstat %steal` | Host idle CPU guarantees containers aren't throttled |
| **Application** | Request start, TLS handshake, TTFB, errors | Client/proxy/server logs, tracing | HTTP timeout is always network-layer |

**Record metadata before reading numbers**: hostname, kernel/iproute2 versions, interface/ifindex, namespace/VM/container, NIC/queue counts, timezone, tools, and sampling interval. Cumulative counters reset on interface/driver/host restarts.

## 5. Reading Per-Core CPU with mpstat, top, and /proc/stat

The commands below are **observational**, generating no synthetic load and changing no affinity:

~~~bash
# sysstat provides mpstat on many distros; may not be preinstalled.
mpstat -P ALL 1 5

# Overall CPU by interval; default output format varies by sysstat version:
mpstat 1 5

# Inspect processes and threads consuming CPU:
top -H

# If sysstat is installed: CPU usage for authorized tasks/threads:
pidstat -t -u 1 5

# Raw kernel accounting; MUST compute DELTAS, never read single snapshots:
cat /proc/stat
~~~

In `mpstat -P ALL 1 5`, `ALL` prints the aggregate line plus each logical CPU. Spot **which CPUs have high `%soft`/`%irq`**, which have high `%usr`, and whether drops/retransmissions jump concurrently. One core at `%soft` 80% is a major networking clue, though it doesn't yet name the NIC, protocol, or root cause.

### 5.1. Why You Must Compute Deltas from `/proc/stat`

`/proc/stat` reports cumulative CPU time counters (in kernel ticks/USER_HZ), not instantaneous percentages. Lines start with `cpu` (total), `cpu0`, `cpu1`, etc.:

~~~text
cpu  500000 250 100000 1200000 10000 500 20000 0 0 0
cpu0 90000 50 20000 160000 1000 250 12000 0 0 0
cpu1 70000 40 18000 190000 1200 100 2000 0 0 0
~~~

Values are **illustrative**, not an exact sum of real cores. Typical columns: `user nice system idle iowait irq softirq steal guest guest_nice` (check kernel/sysstat docs for your version). **`guest` and `guest_nice` are already included inside `user` and `nice` on many kernels**, so never blindly sum all columns for total busy time.

Across two timestamps T0/T1 on the same CPU:

\[
\Delta T_{\mathrm{total}}=\sum \Delta(\mathrm{non\text{-}overlapping\ time\ categories})
\]

\[
\% \mathrm{softirq}\ \approx\ \frac{\Delta T_{\mathrm{softirq}}}{\Delta T_{\mathrm{total}}}\times100
\]

If softirq ticks rise by **80** while that CPU's total ticks rise by **100**, softirq was roughly **80%** during that interval per kernel accounting. Never divide `80 / (100 × core_count)` when calculating **a single CPU's** load. To avoid double-counting `guest`, prefer `mpstat` where available with verified semantics.

### 5.2. Low Top-Process CPU Does Not Rule Out Softirq Pressure

Softirq executes in kernel context not fully billed to user processes in `top -H`. High `ksoftirqd/0` is a clear clue, yet **low `ksoftirqd/N` does not clear `NET_RX` CPU pressure**: softirqs also execute outside `ksoftirqd`. Always check `mpstat %soft`, per-CPU `NET_RX`, `/proc/interrupts`, and NIC pps together.

### 5.3. App User-Space CPU Also Mimics "Slow Network"

A single-threaded TLS proxy event loop can peg `%usr` at 100% while the NIC receives packets cleanly. The client sends TCP data and gets TCP ACKs, yet HTTP TTFB spikes because the app lags handling requests; `ss -ntm`/server logs reveal queued `Recv-Q` and handler latency. Never tweak IRQ affinity when evidence points to user-space threads or app queues.

## 6. `/proc/interrupts` and `/proc/softirqs`: Which CPU Processes Packets?

`/proc/interrupts` lists interrupt counts per CPU and vector. On NICs with multiple RX/TX queues and MSI-X, vectors can bind to separate CPUs:

~~~bash
# View all hardware IRQs and interrupt sources:
cat /proc/interrupts

# Filter common NIC/driver names if present; exact lines depend on hardware:
grep -Ei 'enp1s0|virtio|ixgbe|i40e|mlx' /proc/interrupts

# NET_RX, NET_TX, and other softirq classes per CPU:
cat /proc/softirqs
~~~

~~~text
Example /proc/interrupts (simplified):
             CPU0      CPU1      CPU2      CPU3
 128:      120000         0         0         0   enp1s0-rx-0
 129:           0    115000         0         0   enp1s0-rx-1
 130:           0         0    113000         0   enp1s0-rx-2
 131:           0         0         0    118000   enp1s0-rx-3

Example /proc/softirqs:
             CPU0      CPU1      CPU2      CPU3
   NET_RX:  910000     44000     45000     43000
   NET_TX:   82000     13000     12000     12000
    TIMER:  360200    320300    340100    329000
~~~

**Never read once and compare raw totals.** Interrupt and softirq counters are **cumulative**; CPU0's 910,000 `NET_RX` count could come from hours earlier. Take **two snapshots over 10 seconds**, compute deltas, and pair with `mpstat -P ALL`.

| Counter | Accurate Understanding | Must Not Read As |
| --- | --- | --- |
| **NIC IRQ vector** | Hardware/driver interrupt count on that CPU | One interrupt equals one packet; NICs coalesce interrupts |
| **`NET_RX`** | Number of `NET_RX` softirq executions billed to CPU | Total Ethernet frames or TCP segments received |
| **`NET_TX`** | Number of `NET_TX` softirq executions billed | TX bandwidth or transmitted packet count |
| **`ksoftirqd/N` CPU** | Kernel thread executing deferred softirq work on CPU N | All softirq work runs inside `ksoftirqd`; other contexts run it too |
| **`%soft` per core** | Share of CPU time spent in softirq | NIC utilization in bps, or standalone root cause |

Some NICs/drivers combine RX/TX vectors, and names like `TxRx-0` or `queue_0` aren't standardized. `NET_RX` also counts **`veth`/tunnel/loopback** and software network stack work on that CPU. Mechanisms like **RPS/RFS** steer packet processing onto CPUs different from the IRQ-handling CPU—so **high IRQ on CPU0 and high `NET_RX` on CPU2** is not a contradiction.

### Taking Two Timestamped Samples

~~~bash
date -Is
cat /proc/interrupts
cat /proc/softirqs
sleep 10
date -Is
cat /proc/interrupts
cat /proc/softirqs
~~~

If `NET_RX` on one CPU jumps by 24,000 over 10 seconds, that is **2,400 `NET_RX` invocations/s per kernel accounting**—never write "2,400 packets/s," because one softirq/NAPI poll processes multiple packets. If an IRQ vector disappears, CPUs are hotplugged, or the driver resets between samples, skip direct subtraction.

### When to Suspect IRQ/Softirq Imbalance

Suppose CPU0 shows `%soft=85%`, `NET_RX` delta dwarfs other CPUs, driver stats show RX queue0 handling nearly all packets while other queues sit idle, and API p99 plus RX drops rise simultaneously. That builds **strong evidence of a CPU/queue hotspot**, yet still check whether a single flow hashed to one queue per RSS design, cgroup throttling, app serialization, or an upstream drop.

**Never alter IRQ affinity, stop `irqbalance`, or change RSS settings** before analyzing flow distribution, NUMA layout, queue capacity, OS rules, and host-wide impact.

## 7. `/proc/net/softnet_stat`: processed, dropped, and time_squeeze

Linux exports per-CPU softnet state at `/proc/net/softnet_stat`. Across many kernels, the **first three columns** (in order) represent `processed`, `dropped`, and `time_squeeze` in **hexadecimal**; trailing columns and exact semantics **vary by kernel version**.

~~~bash
# Normally one line per logical CPU:
cat /proc/net/softnet_stat
~~~

~~~text
Hypothetical lines trimmed to first three columns:
000f4240 0000000a 00000014 ...
000a8c00 00000000 00000001 ...
000a1f00 00000000 00000002 ...
~~~

Hex `000f4240` = **1,000,000** decimal; `0000000a` = **10**, `00000014` = **20**. These are **cumulative counters**, not rates. Never treat `20` in column 3 as "20 dropped packets."

| Field | Common Meaning | Inference Limits |
| --- | --- | --- |
| **Processed** | Work/packets processed by softnet per implementation | Not strictly 1:1 with Ethernet frames or app messages |
| **Dropped** | Packets dropped in softnet/backlog along counted code paths | Misses NIC hardware drops, firewalls, and WAN loss |
| **Time_squeeze** | NAPI/softnet poll exhausted its budget/time slice before finishing | Rising counts suggest processing delay, **not packet drops** |

### Three Indicators Rising Together

~~~text
Same 10 seconds, hypothetical numbers:

CPU2:   mpstat %soft       82%
CPU2:   NET_RX delta      +24,000
CPU2:   softnet time_squeeze delta +300
CPU2:   softnet dropped delta      +120
NIC:    RX dropped delta           +90
TCP:    retransmissions delta      +70
~~~

These counters **sit at different hooks with different semantics**; never sum `120 + 90` to report "210 packets lost." When they rise together alongside latency spikes, inspect **RX queues, softnet backlogs, CPU scheduling, and live flows** via NIC driver stats and captures. TCP retransmissions can also stem from lost ACKs, WAN congestion, or capture gaps—do not claim CPU2 alone caused all 70 retransmissions.

### What If `softnet dropped` Is Zero?

Packets can still drop **before** softnet (NIC ring/no-buffer, switch), **after** softnet (firewall/conntrack/qdisc/socket), or off-host. Datapaths like XDP/AF_XDP/DPDK/hardware offload skip much of this accounting. Conversely, rising `time_squeeze` without user impact does not automatically declare an outage.

## 8. Network Utilization: bps Is Not pps

To gauge whether NICs or CPUs are overloaded, measure **two distinct quantities**:

- **Bits per second (bps):** bit/byte rate received or transmitted over time. Compare against link speed, noting that Ethernet framing, preambles, interframe gaps, encapsulation, and offloads mean host counters may not match wire line rate.
- **Packets per second (pps):** packets counted per second. Per-packet work—interrupts, NAPI, routing, firewall, conntrack, socket handling—scales **with packet count**, so CPUs/queues can saturate long before bps hits link speed.

### 8.1. Example: 400,000 pps at Only ~410 Mb/s

Suppose 400,000 packets/s average **128 bytes/packet** per an interface counter:

\[
400\,000\ \mathrm{packet/s}\times128\ \mathrm{byte/packet}\times8
=409\,600\,000\ \mathrm{bit/s}=409.6\ \mathrm{Mb/s}
\]

A 10 Gb/s link sits at roughly **4.1% bit-rate capacity**, yet **400,000 pps** can still overwhelm CPUs/RX queues depending on NIC, driver, offloads, flow spread, and stack depth. "The 10 Gb port is only at 4%" **never rules out** a packet-processing bottleneck.

Do not confuse a counter-derived 128-byte average with exact on-wire frame size: wire frames add L1/L2 framing, while GRO/GSO alter kernel packet counts relative to wire frames.

### 8.2. Calculating Deltas and Rates from `ip -s link`

~~~bash
# Two read-only samples on the exact same NIC/namespace:
date -Is
ip -s link show dev enp1s0
sleep 10
date -Is
ip -s link show dev enp1s0
~~~

Suppose over 10 seconds, Δ RX bytes = **64,000,000 bytes** and Δ RX packets = **500,000**:

\[
\mathrm{RX\ bps}=\frac{64\,000\,000\times8}{10}
=51\,200\,000\ \mathrm{bit/s}=51.2\ \mathrm{Mb/s}
\]

\[
\mathrm{RX\ pps}=\frac{500\,000}{10}=50\,000\ \mathrm{packets/s}
\]

\[
\mathrm{Average\ counted\ size}
=\frac{64\,000\,000}{500\,000}=128\ \mathrm{B/packet}
\]

This is a **10-second average**, which can hide a 200 ms microburst that overflows the RX ring. If timeouts occur only during brief bursts, use finer-grained telemetry within safe overhead limits. **Never compute service packet-loss rate** directly as `RX dropped / RX packets` because the counters can tally different points and mix unrelated flows.

### 8.3. sar: Per-Interval bps, pps, and Errors/Drops

If `sysstat` is installed:

~~~bash
# Sample 5 times at 1-second intervals:
sar -n DEV 1 5
sar -n EDEV 1 5

# Some versions combine both in one command:
sar -n DEV,EDEV 1 5

# Inspect per-core CPU over the same interval style:
mpstat -P ALL 1 5
~~~

`sar -n DEV` typically reports `rxpck/s`, `txpck/s`, `rxkB/s`, `txkB/s`, and `%ifutil` (version-dependent). `%ifutil` compares byte throughput against known link speed—it **does not measure pps or CPU saturation**, and can be meaningless on virtual interfaces. `sar -n EDEV` provides `rxerr/s`, `txerr/s`, `rxdrop/s`, `txdrop/s` where supported. Never clear host-wide pressure from a `sar` sample on the wrong interface.

## 9. NIC RX Queues, RSS/RPS/RFS, IRQ Affinity, and NUMA

Spreading packets across queues and cores scales throughput, whereas uneven steering can peg **one CPU while leaving others idle**. Key mechanisms:

| Mechanism | Purpose | Caveats |
| --- | --- | --- |
| **RSS (Receive Side Scaling)** | Hardware hashes flows across NIC RX queues | One flow stays on one queue to avoid reordering; cannot split a single flow across all cores |
| **MSI-X / IRQ affinity** | Pins interrupt vectors to specific CPUs/masks | The CPU taking the IRQ may not run all subsequent network software |
| **RPS** | Software steering of RX packet processing across CPUs | Adds overhead; not automatically better than hardware RSS |
| **RFS** | Steers flow processing toward the consumer app's CPU | Depends on locality and specific kernel/config |
| **XPS** | Maps TX queues to CPUs/flows | Does not directly resolve RX backlogs |
| **`irqbalance`** | Daemon dynamically balancing IRQs on many systems | Manual affinity pins may conflict with it |
| **NAPI budget / interrupt coalescing** | Batches work per poll to save IRQ CPU | Trades throughput against latency; blind edits add jitter |
| **NUMA** | Physical locality of CPUs, RAM, and PCIe NICs | Cross-NUMA memory and IRQs raise latency/CPU cost |

### 9.1. Inspecting Queue Counts, RSS, and Driver Counters

~~~bash
# Read channel counts and limits if supported by driver:
ethtool -l enp1s0

# Inspect RSS hash/indirection table if supported by NIC:
ethtool -x enp1s0

# Read detailed per-queue driver statistics:
ethtool -S enp1s0

# Match IRQ vectors to CPUs:
cat /proc/interrupts

# Read affinity of an IRQ verified to belong to this NIC:
# 128 is illustrative; substitute real IRQ from /proc/interrupts.
cat /proc/irq/128/smp_affinity_list
~~~

`ethtool -l`, `-x`, or certain stats may return `Operation not supported` on virtual NICs/drivers; that is not automatically a NIC fault. Counter names like `rx_queue_0_drops`, `rx_no_buffer_count`, or `rx_missed_errors` **are not standardized across vendors** and need not match `ip RX dropped`.

### 9.2. Signature of an Overloaded RX Queue

~~~text
Hypothetical 15-second window:
  CPU0          %soft=88%; large NET_RX delta
  CPU1..CPU7    %idle>70%
  NIC RX queue0 rx_packets climbs rapidly alongside rx_drops
  NIC RX queue1..7 see low packets, zero drops
  API           p99 latency and TCP retransmissions climb concurrently
~~~

This is a **strong indicator worth investigating**: queue0 may be a hotspot from RSS hashing, single-flow elephant traffic, filter rules, IRQ affinity, NUMA mismatch, or a single consumer thread. Yet do not declare root cause until checking **flow distribution, kernel/driver counters, two-hop captures, and other CPU consumers**. Keeping one large TCP flow on one queue is expected RSS behavior; adding more RX queues will not fan out a single flow.

### 9.3. Why Not Edit Settings Immediately?

Growing RX rings, enabling RPS, changing IRQ affinity, NAPI budgets, coalescing, NUMA pinning, or offloads can reduce drops yet increase CPU, memory/latency, or hurt sibling flows. Before changing anything, gather **per-core baselines, queue stats, bps/pps, TCP RTT/retrans, and p95/p99**, plus a rollback plan and approval. This lesson focuses on **measuring, not mutating configs**.

## 10. Identifying Drops Across Layers

A Linux host can drop packets at several points; watching a single "drop count rise" never tells where packets stopped.

~~~mermaid
flowchart LR
    A["NIC physical RX / DMA ring"] --> B["Driver / XDP / NAPI"]
    B --> C["Softnet backlog / NET_RX"]
    C --> D["IP routing, firewall, conntrack"]
    D --> E["TCP/UDP socket queues"]
    E --> F["Application handler / TLS"]
    A -. "RX missed / no buffer" .-> M["Driver stats"]
    C -. "softnet dropped/time_squeeze" .-> N["softnet_stat"]
    D -. "netfilter policy drop" .-> O["Firewall logs/counters"]
    E -. "socket/backlog memory drop" .-> P["ss, nstat, transport counters"]
~~~

| Possible Layer | Observed Clue | Does Not Prove Immediately |
| --- | --- | --- |
| **NIC/ring** | `ethtool -S` queue missed/no-buffer/drop climbs | Specific API flow dropped without flow correlation |
| **Softnet** | Per-CPU `softnet dropped` or `time_squeeze` climbs | Broken NIC or WAN drop |
| **IP/firewall** | ACL/conntrack drop counters, route/policy logs | High CPU caused the block; may be intended deny |
| **Socket receive** | `ss` `Recv-Q`, transport backlog drops, socket memory | App bug without checking consumer and limits |
| **Transmit qdisc** | `tc -s qdisc show dev ...` if readable | Every qdisc drop is wire packet loss |
| **Remote path** | Client TX healthy, remote misses packets | Host stack is healthy; measure at next hop |

### 10.1. Helpful Kernel Counters for Separating Layers

~~~bash
# Kernel TCP/IP stats: -a includes zero counters on some versions:
nstat -az

# Socket summary:
ss -s

# TCP sockets, queues, and congestion/retransmit info if exposed:
ss -tin

# Read-only qdisc status:
tc -s qdisc show dev enp1s0

# /proc/net/dev stats comparable with ip -s link:
cat /proc/net/dev
~~~

`nstat` exposes counters like `TcpRetransSegs`, `TcpExtListenOverflows`, `TcpExtListenDrops`, and `TcpExtTCPBacklogDrop` depending on kernel/tool. **Never assume identical counter definitions across all kernels.** `nstat` defaults may use an internal baseline cache; capture **two explicit timestamps and check version semantics**. `ss -tin` exposes TCP socket metrics, though metadata for other users' sockets may be privilege-restricted.

### 10.2. Softnet Is Neither Firewall Policy Nor TCP Retransmission

If `softnet dropped` stays flat while an `nftables`/iptables `DROP` rule counter climbs for that flow, packets **cleared early receive handling** and hit policy filtering. If `TcpRetransSegs` climbs while NIC/softnet stay clean, suspect **off-host packet/ACK loss** rather than claiming the host or CPU is healthy or broken. Conversely, large receiver `ss` `Recv-Q` and TCP zero-window point to slow app reads even as TCP ACKs packets cleanly.

**Never add `RX dropped + softnet dropped + TcpExtTCPBacklogDrop` into a total packet loss figure**: each counter has distinct scope and conditions and can overlap or belong to different flows. Always map by **pipeline stage and timestamp**.

## 11. Containers, Cgroup CPU Throttling, and VM Steal: "Host Has CPU" Isn't Enough

In containers, Kubernetes, or VMs, **host CPU usage** and the CPU **a workload is actually permitted to use** differ sharply. A Pod throttled to a 1-CPU quota across four TLS/packet threads will stall even when the node has 24 idle cores. Inside a VM, `%steal` spikes whenever the hypervisor withholds vCPU time.

### 11.1. Cgroup v2: Quota Limits and Throttling Counts

First verify the exact process and its assigned cgroup. Checking your interactive shell's cgroup does not describe the failing service:

~~~bash
# Current shell's cgroup:
cat /proc/self/cgroup

# For a verified PID belonging to an authorized application:
PID=12345
cat "/proc/$PID/cgroup"

# On cgroup v2 systems, path below is illustrative.
# Inside the target object's exact cgroup mount, read CPU quota and counters:
cat /sys/fs/cgroup/cpu.max
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.pressure
~~~

In cgroup v2, `cpu.max` may show `max 100000` (unbounded CFS quota at that level), or `100000 100000` (100,000 µs quota per 100,000 µs period—roughly **1 average CPU**). That is a simplified view; cpusets, systemd slices, CPU pinning, and parent cgroup throttling also constrain runtime. **Never read root `/sys/fs/cgroup/cpu.stat` and assign it to a service** residing in a child cgroup.

Hypothetical two-sample `cpu.stat`:

~~~text
T0: nr_periods=1000 nr_throttled=200 throttled_usec=48000000
T1: nr_periods=1200 nr_throttled=270 throttled_usec=63000000

Deltas:
  nr_periods       +200
  nr_throttled      +70
  throttled_usec +15,000,000
~~~

**`70/200 = 35%` of periods experienced throttling** in the sample interval, given identical counting context; **never report that as "lost 35% of CPU."** `throttled_usec` accumulates per-accounting rules and does not always divide linearly by wall-clock time into lost CPU percentage. Align **p95/p99 spikes with rising `nr_throttled`/`throttled_usec`**, actual quotas, thread counts, and parent/host limits.

### 11.2. CPU Pressure Stall Information (PSI)

When the kernel enables PSI:

~~~bash
# Host-wide CPU pressure:
cat /proc/pressure/cpu

# Target cgroup v2 CPU pressure, if supported:
cat /sys/fs/cgroup/cpu.pressure
~~~

`some avg10`/`avg60`/`avg300` tracks the percentage of time in those windows where **at least one task stalled waiting for CPU** per PSI semantics; `total` is cumulative stall time. `full` may be absent or carry different semantics depending on kernel/cgroup scope, so verify local docs. PSI detects **CPU contention**, not NIC drops or Internet slowness.

### 11.3. VM Steal Time vs. Softirq Pressure

If `mpstat` shows elevated `%steal` right as packet latency spikes, guest vCPUs are being delayed by the hypervisor. Correlate **hypervisor scheduler/oversubscription telemetry**, vNIC queue drops, guest softirqs, process latency, and request logs. `%steal=0` does not guarantee zero vNIC/hypervisor bottlenecks either, as platforms expose metrics differently.

### 11.4. When Container Namespaces/Netdevices Cause Confusion

A Pod sees `eth0` as an **in-container `veth`**, whereas the host holds `veth...`/bridges and physical NICs. Interfaces sharing the **same name `eth0`** across network namespaces are distinct objects with separate counters.

- Cgroup CPU throttling can stall the app from **draining sockets** → `Recv-Q` climbs and advertised TCP receive window shrinks.
- IRQ/NAPI RX work usually runs in the **host networking** datapath, so low Pod CPU does not rule out host softirq bottlenecks.
- Service mesh sidecars terminate/re-originate TCP/TLS, adding **two separate TCP connections** and their own CPU/latency overhead.
- Pod `ip -s link` and host NIC stats measure different segments; never subtract packet counts across them to claim packet loss.

## 12. When Slow CPU Slows TCP, TLS, and HTTP: Watch the Exact Stage

The same `"timeout"` message spans multiple layers. Pinpoint **how far packets traveled and whether they were processed**.

| Stage | Symptom | Measurements That Separate Causes |
| --- | --- | --- |
| **TCP connect** | Client retransmits SYN or connect lags | Two-sided SYN/SYN-ACK capture, listen backlog, receiver CPU/softirq |
| **TLS handshake** | TCP `ESTABLISHED`, TLS times out | Did packets reach socket? TLS worker CPU, crypto CPU, cert/proxy logs |
| **HTTP TTFB** | TCP/TLS finish, first response byte lags | Server request arrival/handler queue, user CPU, downstream deps, proxy buffering |
| **Large HTTP body** | DATA retransmits/zero-window or low throughput | TCP ACK/retrans, `Recv-Q`/`Send-Q`, receive window, queue drops, PMTU |
| **DNS** | Slow resolution before TCP SYN | DNS timing, resolver CPU/sockets, UDP/TCP DNS replies—don't infer from HTTP |
| **gRPC deadline** | RPC expires while TCP stays up | gRPC request/stream ID, server execution, client deadline, HTTP/2 flow control |
| **QUIC/HTTP3** | UDP/443 loss/delay or incomplete handshake | QUIC endpoint logs, UDP captures, NIC/softnet—not TCP SYNs |

### 12.1. SYN Backlog and Listen Backlog Pressure

If a server receives many TCP SYNs faster than it accepts them, listen/SYN queues feel pressure. On supported kernels, `nstat` exposes `TcpExtListenOverflows`, `TcpExtListenDrops`, `TcpExtSyncookiesSent`, and related counters. These point to **an investigation direction**, not blindly bumping `net.core.somaxconn`:

~~~bash
# Inspect listening sockets and backlog state (display depends on ss version):
ss -lnt

# Inspect TCP summary and transport counters:
ss -s
nstat -az

# Inspect TCP traffic on an authorized interface/target:
sudo tcpdump -ni enp1s0 -s 160 -c 120 \
  'host 198.51.100.20 and tcp port 443'
~~~

`ss -lnt` reports `Recv-Q`/`Send-Q` with **listening-socket** semantics, completely different from **established-socket** `Recv-Q`/`Send-Q`. Never read listen queue occupancy as "app hasn't read a 5 MB HTTP body." Cross-check worker CPU, per-core softirq, accept rates, SYN/SYN-ACK timelines, kernel counters, and proxy logs.

### 12.2. TCP Zero Window Does Not Prove NIC Drops

When a receiver **fails to drain** data fast enough, the TCP receive buffer fills and it advertises **zero window**. The sender pauses DATA and sends probes per TCP rules. `ss -tinm` or Wireshark shows **high `Recv-Q`/zero-window events**, while `ip RX errors` and softnet drops stay flat. Investigate **process CPU, cgroup throttling, thread pools, locks, GC, and disk/DB waits** rather than expanding RX rings.

Conversely, when NIC queue drops climb, TCP retransmissions rise, and the server never sees original DATA, slow app reads are not the first suspect. Never conflate "TCP flow-control stall" with "IP packet loss."

### 12.3. TLS Crypto or App CPU Can Be the Bottleneck

On an HTTPS proxy terminating many handshakes, user CPU can peg due to TLS ciphers/serialization while kernel/softirq CPU stays modest. Some TLS stacks/accelerators run in specialized contexts, so inspect `top -H`, `pidstat -t -u`, server/proxy metrics, and TLS handshake durations. **One maxed-out CPU core** in an event loop can spike TTFB while NIC bps sits at single-digit percentages of link speed.

If TLS fails with `certificate verify failed`, `unknown ca`, or SNI/ALPN mismatch, do not blame CPU: those are independent TLS config errors. Similarly, HTTP `503` can come from upstream/unready backends or queue admission policies with zero kernel RX drops.

### 12.4. TCP Retransmissions Do Not Directly Prove CPU Overload

`TcpRetransSegs` rises from lost DATA or ACKs, reordering, or recovery. Proving host RX processing dropped packets requires:

1. Sender capture showing original DATA and retransmissions with matching `Seq`/`Len`.
2. Receiver ingress capture and ACK comparison if authorized near receiver.
3. Receiver NIC queue/softnet drop counters rising **when packets failed to enter the stack**.
4. Per-core CPU/IRQ/softirq/queue metrics aligning with the event.
5. Ruling out drops from firewalls, WAN, NAT/conntrack, PMTU, app overload, and capture artifacts.

**Never count `tcp.analysis.retransmission` in a merged multi-point capture as a loss rate**, since one segment appears at multiple hops and Wireshark heuristics depend on capture completeness and offload.

## 13. Building a Timeline Linking CPU, Network, and Application

Suppose API p99 spiked from 12:00:00 to 12:00:20. Collect samples on **the same host/clock/timezone**, align offsets if distributed, and compare 2-second buckets:

| Hypothetical Timestamp | CPU/Softirq | NIC/Softnet | TCP/Application | Valid Inference |
| --- | --- | --- | --- | --- |
| **11:59:58** | CPU0 `%soft` 8% | RX 30 kpps, drops flat | p99 35 ms | Baseline |
| **12:00:00** | CPU0 `%soft` 76% | RX 210 kpps, `time_squeeze` up | p99 90 ms | RX/softirq load begins tracking latency |
| **12:00:02** | CPU0 `%soft` 95% | Queue0 drops & softnet dropped up | p99 900 ms, retrans up | Suspect RX processing/queue bottleneck; verify with PCAP |
| **12:00:04** | CPU0 `%soft` 98% | RX 250 kpps, drops continue | Slow/timed-out SYN-ACK | Host may be unable to keep up with incoming packets |
| **12:00:12** | CPU0 `%soft` 20% | RX 45 kpps, drops stop | p99 falls to 45 ms | Load subsides alongside symptom recovery |
| **12:00:20** | CPU0 `%soft` 7% | RX 30 kpps | p99 35 ms | Back to baseline |

This table is a **hypothetical illustration**, not live host output. Simultaneous timing and directional alignment create a **stronger hypothesis** than one isolated snapshot, yet still do not prove CPU0 alone was root cause—heavy load can saturate **upstreams, remote firewalls, or backends** at the exact same moment.

### 13.1. Using Packet Captures to Separate Slow Processing from Slow Transit

An end-to-end test trace follows:

~~~text
Client -> Gateway/NIC ingress -> Softnet -> TCP socket -> App handler
                                            -> Response -> NIC egress -> Client
~~~

Comparing captures near client, server ingress, and socket/app logs:

- **SYN misses receiver NIC:** check routing, firewalls, and WAN before blaming receiver softirq.
- **SYN hits receiver NIC, yet kernel/server replies late:** inspect NIC/softnet/drops, listen queues, and CPU.
- **TCP handshake is fast and DATA is ACKed, yet HTTP handler starts late:** inspect app scheduling, cgroups, worker queues, and TLS.
- **Server transmits DATA early, yet client receives late:** inspect TX/qdisc, NIC egress, WAN/return path, and TCP ACK/loss.
- **Early TCP ACK from server** never proves the app read or committed the request; verify handler logs and HTTP/gRPC status for that transaction ID.

### 13.2. Clocks Across Hosts and Capture Taps

If client, gateway, and server have **clock offset/drift**, never subtract raw timestamps across machines to compute one-way latency. Check NTP/PTP sync or calibrate offset using matched packet pairs, and state error bounds. On host NIC captures, TSO/GRO alter packet lengths and timestamps relative to switch taps; verify offloads and capture fidelity before claiming packet loss.

### 13.3. Fact Table Should Always Name the Source

| Event | Timestamp, Timezone | Host/Interface/CPU | Metric/Packet | Proven? |
| --- | --- | --- | --- | --- |
| E1 | `12:00:02.000+07:00` | server CPU0 | `%soft=95%` in 2s sample | CPU0 is busy per kernel accounting |
| E2 | `12:00:02.000+07:00` | NIC queue0 | RX drops delta +120 in 2s | Driver reports drops on queue0 |
| E3 | `12:00:02.100+07:00` | client | TCP SYN retransmitted | Client retried SYN |
| E4 | `12:00:02.115+07:00` | server NIC | Original SYN absent in capture | Insufficient alone to confirm dropped |
| E5 | `12:00:03.000+07:00` | API logs | p99 request 900 ms | App responses slowed per metric |

Row E4 is merely **not observed**; proving queue0 dropped it requires matching the exact flow ahead of the queue, confirming capture filters, ruling out SPAN drops, and aligning driver counters.

## 14. Eight Practical Scenarios: Same Symptom, Different Root Causes

### Scenario A — 10 Gb/s Link Unfilled Yet CPU0/NET_RX Pegged by Small Packets

**Hypothetical symptom:** A Linux gateway with a 10 Gb/s NIC runs at 400 Mb/s average throughput, yet TCP connect timeouts spike when IoT devices send hundreds of thousands of small packets/s.

**Evidence:** `sar -n DEV` logs ~380,000 pps RX; `mpstat -P ALL` shows CPU0 `%soft` at 94%; IRQs and `NET_RX` deltas concentrate on CPU0; driver `queue0` drops climb concurrently; other CPUs stay idle. Pre-NIC captures show packets missing downstream, aligning with driver drop counters.

**Interpretation:** **Single-queue/core packet-processing pressure** fits better than bit-rate saturation. Still check traffic spread, RSS rules, single vs. multi-flow, firewall/conntrack/XDP, and alternate drop points. If one elephant flow hits `queue0` under RSS, adding more RX queues won't spread that flow.

**What not to do:** Arbitrarily raise MTU, disable firewalls, or tweak IRQ affinity. Next step is controlled flow/queue measurement followed by approved tuning.

### Scenario B — TLS Proxy User CPU 100%, Zero Kernel RX Drops

**Hypothetical symptom:** A TLS gateway slows HTTP TTFB while `ip -s link` shows flat RX/TX errors/drops and normal `NET_RX` and `%soft`.

**Evidence:** One proxy thread sits at `%usr ≈ 100%` on one CPU (`pidstat -t -u`), app request queues climb, and captures show prompt TCP handshakes and server ACKs while proxy TLS application data lags.

**Interpretation:** Bottleneck points to **TLS CPU, serialization, crypto, single-threaded event loop, or lock contention**. Inspect app CPU profiles/logs, TLS handshake rates, queue wait times, and dependencies—not NIC RX rings or PMTU.

**What not to do:** Rebalance NIC IRQs to "spread" a user-space thread, or disable TLS verification to save CPU.

### Scenario C — Kubernetes Pod Cgroup CPU Throttling on an Idle Node

**Hypothetical symptom:** Host `mpstat` shows 65% idle CPU. A proxy Pod slows under traffic spikes, yet in-Pod processes don't always look CPU-bound.

**Evidence:** That Pod's cgroup v2 `cpu.max` caps it to 1 CPU; `nr_throttled` climbs across control periods alongside `cpu.pressure` and p99 latency. TCP `Recv-Q` grows with no significant host NIC RX/softnet drops.

**Interpretation:** The app **lacks scheduler CPU budget due to its quota** despite host idle capacity. Check CPU quotas/requests, worker concurrency, parent cgroups, event loops, and workload; adjust resource allocations as authorized rather than resizing RX rings.

**Key distinction:** Throttling stats must come from **the process's actual cgroup**, not another namespace's `/sys/fs/cgroup/cpu.stat`.

### Scenario D — VM vCPU Steal Delays Guest Softirq

**Hypothetical symptom:** A VM reverse proxy suffers latency spikes whenever the hypervisor host is heavily loaded. Guest `top` shows `%st` hitting 25% alongside slight `%soft` bumps; NIC throughput stays low.

**Evidence:** Guest `mpstat` shows high `%steal` matching the fault window, hypervisor telemetry confirms vCPU scheduling delays, and proxy HTTP queues/RTT fluctuate with zero NIC RX drops.

**Interpretation:** **Hypervisor CPU contention** prevents the guest from running sockets/softirqs on time. Check host scheduling/oversubscription and vNIC queues rather than masking with higher TCP timeouts. Never equate `%steal` directly with network packet loss.

### Scenario E — NET_RX `time_squeeze` Climbs Without Drops

**Hypothetical symptom:** During a UDP telemetry burst, CPU3 `time_squeeze` jumps by 500 in 5 seconds, `softnet dropped` stays 0, and UDP API jitter rises with no proven datagram loss.

**Interpretation:** Receive processing had to **defer remaining work to the next poll**, raising latency/jitter; `time_squeeze` itself **does not count lost packets**. Measure socket/app receive timings, NIC pps/queues, packet captures, and scheduler delays. If captures confirm all datagrams arrived, investigate jitter/queues rather than claiming "500 packets lost."

### Scenario F — TCP Zero Window Because Receiver Stops Reading, Not NIC Fault

**Hypothetical symptom:** Client uploads data; server ACKs then advertises zero receive window, stalling throughput. NIC RX errors/drops stay flat. Server `ss` shows huge `Recv-Q`; the process is stuck in GC pauses or cgroup throttling.

**Interpretation:** Inspect **receiver app consumption**, thread scheduling, GC/DB waits, and socket buffers. Kernel TCP receiving bytes does not mean the handler drained them; once the receive buffer fills, flow control pauses the sender. Never blame firewall drops or link capacity solely from a client timeout.

### Scenario G — TX Qdisc Drops Rise While CPU and NET_RX Look Clean

**Hypothetical symptom:** Outbound uploads lose packets; `tc -s qdisc show` on the egress interface shows rising `drops` deltas while RX/softnet counters stay flat. NIC TX packets rise yet clients see retransmissions.

**Interpretation:** Suspect **TX queueing/shaping/policy** on the host or egress path, not RX softirqs. Separate intentional policing from congestion, check qdisc type, shaping rates, offered packet rates, and ingress/egress captures. Never blindly expand TX queue lengths, which often worsens queue latency.

### Scenario H — Clean Host Counters While Remote WAN Drops Packets

**Hypothetical symptom:** Linux sender has idle CPUs, normal `NET_RX`, and flat `ip -s link` errors/drops. TCP retransmissions climb when calling a remote API. WAN gateway counters and remote captures reveal loss on an upstream carrier hop.

**Interpretation:** Healthy host counters **never prove a healthy end-to-end path**. Correlate TCP SEQ/ACK across gateway/remote hops to isolate WAN loss, asymmetric routing, MTU/firewalls, or upstream congestion. Never tune host CPUs or softnet when evidence points off-host.

## 15. CPU–Softirq–Network Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["Network/API timeout on Linux"] --> B["Confirm host/namespace/flow and fault window"]
    B --> C["mpstat -P ALL, top/pidstat, cgroup/VM CPU metrics"]
    C --> D{"Core busy in softirq/IRQ or user/steal/throttle?"}
    D -- "softirq/IRQ" --> E["/proc/softirqs, /proc/interrupts,\nsoftnet_stat, NIC queues"]
    D -- "user CPU" --> F["Process threads, TLS/app queues,\nGC/handler logs"]
    D -- "steal/throttling" --> G["Hypervisor, cpu.stat, PSI,\nquota and parent cgroup"]
    D -- "No CPU signs" --> H["Routing, firewall, WAN,\nremote server, DNS/TLS/HTTP"]
    E --> I["ip -s link, sar -n DEV/EDEV,\nethtool -S, bps + pps"]
    I --> J{"Drops/time_squeeze/queue pressure rise with fault?"}
    J -- "Yes" --> K["Correlate RX queues/flows and two-sided captures"]
    J -- "No" --> L["Check UDP/TCP sockets, qdiscs,\napp processing, and off-host hops"]
    F --> M["Measure request/TLS stages and socket backlogs"]
    G --> M
    H --> M
    K --> N["Check disconfirming evidence, topology, counter semantics"]
    L --> N
    M --> N
    N --> O["Approved change + rollback;\nre-measure p99 and drops afterward"]
~~~

### 12-Step Sequence for a Real Incident

1. **Identify the incident:** host, interface, network namespace/VM/container, app, hostname/IP, TCP/UDP port, HTTP/gRPC status/latency, and timestamp with timezone.
2. **Record topology and path:** NIC/bridge/`veth`/bond/VPN/VRF, forward and return routes; check for XDP/DPDK/offloads/proxies.
3. **Read per-core CPU** in the same window: `mpstat -P ALL`, user/system/irq/softirq/idle/steal, and process/thread usage.
4. **Check scheduler constraints:** CPU quota/throttling/PSI of the exact cgroup, VM `%steal`; never infer from host idle that every process gets CPU.
5. **Measure bidirectional network rates:** RX/TX bps, pps, average counted packet size, interface/driver errors/dropped across at least two timestamps on the exact `ifindex`.
6. **Read per-CPU IRQ/softirq:** `/proc/interrupts`, `/proc/softirqs`; check queue/core imbalance, driver channel counts, and RSS/affinity.
7. **Read softnet:** `processed`/`dropped`/`time_squeeze` per kernel version; decode hex and compute deltas without double-counting NIC counters.
8. **Inspect sockets/transport:** `ss -s`, `ss -tin`, `nstat`, TCP retransmissions, listen queues, zero windows, and UDP/QUIC stats if relevant.
9. **Take scoped packet captures:** exact client/server/port, comparing ingress and egress across the suspected segment; protect sensitive data and record capture drops.
10. **Align app timings:** DNS lookup, TCP connect, TLS handshake, HTTP TTFB, handler queues/DBs, gRPC deadlines, and retries.
11. **Seek disconfirming evidence:** drops may sit on WAN/firewalls rather than NICs, and high CPU may stem from concurrent load without being root cause; run single-variable tests where authorized.
12. **Evaluate changes carefully:** tune only after approval (affinity/queues/cgroups/throttling/app concurrency) with baselines, rollback, and post-fix verification of p95/p99, throughput, pps, errors/drops, and business outcomes.

### Avoiding Common Faulty Inferences

| Flawed Statement | Evidence-Based Correction |
| --- | --- |
| "CPU is only 20% so it can't be bottlenecked" | Check **per-core/per-queue**, quotas, and steal; one core may be 100% |
| "`NET_RX` jumped 10,000 so 10,000 packets dropped" | `NET_RX` counts **softirq invocations**; check softnet/NIC/flow for packets/drops |
| "10 Gb/s NIC uses only 400 Mb/s so network isn't overloaded" | **pps, queues, CPU, and microbursts** can bottleneck far below bps capacity |
| "`RX dropped` rose 50 so 50 HTTP requests failed" | Interface counters do not identify requests; correlate TCP/L7 flows |
| "Many TCP retransmits prove Linux CPU is weak" | Could be ACK loss/WAN/PMTU/firewall/receiver; compare two-sided captures |
| "Zero RX drops means the server app can't be slow" | Cgroup throttling, TLS user CPU, and socket/app queues still slow responses |

## 16. Read-Only Practice: Building a Time-Aligned CPU–Network Snapshot

This exercise targets an **authorized lab or authorized system**. Commands do not alter sysctls, IRQ affinity, or interfaces, though continuous sampling still uses resources. On busy hosts, keep windows short and avoid capturing excessive traffic or sensitive payloads.

### Phase 1 — Confirm Host, NIC, Route, and Namespace

~~~bash
# Use system time as anchor and record timezone:
date -Is

# List interfaces, IPs, and link states:
ip -br link show
ip -br address show

# Kernel's expected route/source to destination (example IP):
ip route get 198.51.100.20

# Network namespace of current shell (not necessarily the app's):
cat /proc/self/ns/net
~~~

If the last command outputs something like `net:[4026531993]`, that is the system's namespace ID at read time, **not** a NIC. To find an application's true network namespace, trace its process and runtime per permissions rather than assigning host-shell metrics to a container Pod.

### Phase 2 — Capture CPU and Network Over the Same Interval

~~~bash
# If sysstat is installed, observe total/per-core CPU for 5 seconds:
mpstat -P ALL 1 5

# Over a matching window style, capture network rates/errors if supported:
sar -n DEV,EDEV 1 5

# If sysstat is unavailable, capture read-only snapshot pairs:
date -Is
ip -s link show dev enp1s0
cat /proc/softirqs
cat /proc/interrupts
cat /proc/net/softnet_stat

sleep 10

date -Is
ip -s link show dev enp1s0
cat /proc/softirqs
cat /proc/interrupts
cat /proc/net/softnet_stat
~~~

Running these sequentially means windows may not align to the exact second; for tight correlation, use synchronized timestamps/collectors and document timing margins. Sequential commands can also miss brief bursts; never match out-of-phase timestamps to claim causality.

**Manual math** from T0/T1: compute Δbytes, Δpackets, Δerrors/dropped, bps/pps; identify hot cores in `mpstat`; compute `NET_RX` deltas from `softirqs`; decode the first three hex columns of `softnet_stat` per kernel version and compute deltas. Always record **interface, `ifindex`, queue/vector names, and timezone**, as interface recreation or resets break counter comparisons.

### Phase 3 — Supplement with NIC, Socket, Cgroup, or Hypervisor Data per Hypothesis

~~~bash
# Inspect only if this is the NIC handling the investigated flow:
ethtool -S enp1s0
ethtool -l enp1s0

# Socket/transport summaries:
ss -s
ss -tin
nstat -az

# Local CPU pressure if kernel supports PSI:
cat /proc/pressure/cpu

# Current cgroup; substitute the target process's real cgroup:
cat /proc/self/cgroup
cat /sys/fs/cgroup/cpu.stat
cat /sys/fs/cgroup/cpu.max
~~~

Some commands may be absent or restricted depending on distro, container, VM, or privileges. Record **"metric unavailable"** rather than inventing `0`. `ethtool -S` counter names vary by driver, and `nstat` naming/caching varies by version. If `cpu.stat` reflects your shell while the app sits in another cgroup, **do not attribute those numbers to the app**.

### Phase 4 — If Packet Evidence Is Truly Needed

~~~bash
# Only when authorized; substitute verified interface/target.
# Cap at 100 packets and capture headers to minimize payload exposure:
sudo tcpdump -ni enp1s0 -s 128 -c 100 \
  'host 198.51.100.20 and tcp port 443'
~~~

`tcpdump` may require elevated privileges, add overhead/capture drops, and miss on-wire frames due to offloads. Filtering strictly on TCP/443 **omits DNS, ICMPv6 PTB, UDP/QUIC, and fragments** outside that filter, so tailor BPF filters to your exact hypothesis. Secure capture files per policy and never capture indefinitely.

### Brief Summary Worksheet

| Metric | Example Value (Hypothetical) | Bounded Interpretation |
| --- | ---: | --- |
| CPU0 `%soft` | 91% | CPU0 spends heavy time in softirq |
| CPU1–CPU7 idle | 75–98% | Other cores idle; possible load imbalance |
| RX rate | 220,000 pps | Packet-rate pressure may be significant |
| RX bandwidth | 410 Mb/s | Far below 10 Gb/s line rate |
| RX `queue0` drops | +150 / 10s | Driver reported drops in window; flow unknown |
| Softnet `time_squeeze` CPU0 | +240 / 10s | Exhausted poll budget several times; not lost packets |
| TCP `TcpRetransSegs` | +36 / 10s | Retransmissions rose; multiple possible causes |
| API p99 | 900 ms | Correlate with TCP/TLS/handler to pinpoint delay stage |

**Accurate provisional conclusion:** "During the measurement window, CPU0 softirq and RX pps rose together, driver `queue0` reported drops, and API latency degraded. Suspect an RX processing/queue hotspot; captures and flow-distribution checks are needed to confirm API packets actually dropped on host." **Never write:** "CPU0 at 91% dropped exactly 150 API packets."

## 17. Self-Assessment Exercises with Answers

| Observation / Question | Grounded Answer |
| --- | --- |
| Total CPU is only 12% on a 16-core host | Does that rule out a 100% pegged core? **No**, averages hide core imbalance |
| `%soft` rises | Definitely a physical NIC fault? **No**; it measures softirq CPU time, not CRC errors |
| `NET_RX` jumps 10,000 in 1 second | Definitely received 10,000 packets? **No**; that counts softirq executions |
| `/proc/interrupts` RX vector rises far slower than RX packets | Definitely abnormal? **No**; interrupt coalescing/NAPI batching is normal |
| `ksoftirqd/0` CPU is low | Rules out high softirq CPU? **No**; softirqs also execute in other contexts |
| `softnet_stat` column 3 climbs | Lost that many packets? **No**; `time_squeeze` counts budget/time events |
| `softnet dropped = 0`, NIC `rx_missed` rises | Contradiction? **No**; packets can drop ahead of softnet |
| `RX dropped` up 200, `TcpRetransSegs` up 100 | Sum to 300 lost packets? **No**, counters cover different scopes |
| RX 400,000 pps, 128 B/packet | Counter-based bit rate ≈ **409.6 Mb/s** |
| RX Δ64 million B over 10s | Rate ≈ **51.2 Mb/s** |
| RX Δ500,000 packets over 10s | Rate ≈ **50,000 pps** |
| One TCP flow hits one RSS RX queue | Will adding RX queues spread that flow across cores? **No** |
| VM `%steal` climbs alongside latency spikes | What does it point to? Guest vCPU withheld by hypervisor scheduling |
| Pod `nr_throttled` rises while host is idle | Possibly hitting that Pod's cgroup quota; check exact cgroup/parent |
| `nr_throttled / nr_periods = 35%` | Means 35% of CPU time lost? **No**; fraction of periods with a throttle event |
| Large TCP `Recv-Q`/Zero Window, zero NIC drops | Likely slow app reads, GC, or CPU throttling |
| TCP SYN never reaches server NIC | Enough to blame server `NET_RX`? **No**, measure upstream path/before NIC |
| High `ss -lnt` `Recv-Q` | Check listen backlog/accept behavior; don't confuse with established `Recv-Q` |
| Low `sar %ifutil` | Rules out pps/CPU bottleneck? **No** |
| `veth` `RX packets` differs from NIC `TX packets` | Automatically loss? **No**; different layers and mixed flows |
| TCP retransmits climb yet server received original DATA | Check return-path ACK loss, routes, captures, and transport before blaming DATA loss |
| High `iowait` and API timeouts | Not proof of slow WAN; check storage/app dependencies |
| `XDP/DPDK` active | Softnet counters may not cover the live datapath |
| Cgroup `cpu.max` is `100000 100000` | Roughly 1 CPU quota per CFS period, excluding parent/cpuset constraints |

### Exercise A — One Hot Core Hidden by Low Average CPU

**Prompt:** A host has 8 logical CPUs. CPU0 is 100% busy while CPUs 1–7 are each 10% busy over the same window. What is the approximate average CPU, and why doesn't it rule out a network bottleneck?

**Solution:**

\[
\frac{100+7\times10}{8}=\frac{170}{8}=21.25\%
\]

Average CPU is roughly **21.25%** despite CPU0 being maxed out. If IRQs/`NET_RX`/NAPI or a critical app thread pins to CPU0, latency can spike. Always inspect **CPU0 `%irq`/`%soft`/`%usr`, queue/flow distribution, and driver/cgroup counters**, not just host averages.

### Exercise B — Computing pps and Checking Microbursts

**Prompt:** A 10 Gb/s NIC receives 25,600,000 bytes over 4 seconds while recording +200,000 packets. Compute bps, pps, and average counted size; is this enough to prove the NIC isn't congested?

**Solution:**

~~~text
bps  = 25,600,000 * 8 / 4 = 51,200,000 bit/s = 51.2 Mb/s
pps  = 200,000 / 4 = 50,000 packets/s
size = 25,600,000 / 200,000 = 128 bytes/packet
~~~

No—not enough to rule out microbursts, queue hotspots, or CPU contention. A 4-second average can mask a 100 ms spike; inspect finer counters and sampling.

### Exercise C — Is Softnet `time_squeeze` a Drop?

**Prompt:** CPU3 `softnet time_squeeze` rises by 250 in 5 seconds, `softnet dropped` stays 0, and NIC `rx_no_buffer` rises by 50. Can you report exactly 300 packets lost?

**Solution:** **No.** `time_squeeze` counts softnet budget/time events, not packet loss. `rx_no_buffer` is a separate driver counter reflecting drops/receive resource states; confirm driver semantics and record deltas per interface/queue. **Never sum** the two counters. Inspect NIC RX queues/buffers, NAPI, CPU, and captures.

### Exercise D — Cgroup Quota on an Idle Host

**Prompt:** A 32-core node runs at 20% total host CPU. A proxy Pod has `cpu.max=200000 100000` and `nr_throttled` climbs rapidly over 30 seconds as p99 spikes. Why can the Pod still stall?

**Solution:** This illustrative quota equals roughly **2 average CPUs** for the cgroup regardless of idle host cores. During traffic bursts needing more CPU, the Pod gets throttled. Confirm the exact cgroup/parent, `throttled_usec`, PSI, thread concurrency, and app metrics. Never treat one counter as proof quota is the sole cause.

### Exercise E — ACKs Reach Server Yet Client Still Retransmits

**Prompt:** Sender A records original DATA and retransmissions. Receiver B's capture sees original DATA arrive and sends matching ACKs, yet A never sees ACKs. Host B's `softnet dropped` stays 0. Can you blame B's RX softirq CPU for dropping original DATA?

**Solution:** **No**; evidence already confirms original DATA reached B. Trace B→A ACKs across NIC egress, routers/firewalls/NAT, return routes, capture gaps, and clock alignment; whether B's app processed the request is a separate question. Never cite a client TCP retransmission as proof of receiver NIC RX drops.

## 18. CPU, Softirq, and Network Load Investigation Report Template

~~~text
Timestamp, timezone, host/VM/node/pod, and affected service:
Symptom, endpoint, TCP/UDP/QUIC, HTTP/gRPC status/latency:
Kernel/iproute2/sysstat/ethtool versions if needed for counter meanings:
Interface/ifindex/driver, VRF/namespace/bridge/veth/tunnel, and path:
Logical CPU count, NUMA, IRQ/NIC queue mapping, RSS/RPS if known:
Sampling duration and clocks; baseline/T0/T1:
Total and per-core CPU: %usr/%sys/%irq/%soft/%steal/%iowait:
Process/thread CPU, run queue, PSI, and cgroup/VM quota if present:
IRQ deltas per NIC vector/CPU; NET_RX/NET_TX deltas per CPU:
Softnet_stat: kernel semantics, processed/dropped/time_squeeze deltas:
NIC RX/TX bytes, packets, bps, pps, avg counted packet size:
NIC/driver per-queue RX drops/missed/no-buffer and TX queue stats:
Socket states, Recv-Q/Send-Q, listen backlog, TCP retrans/zero-window:
Ingress/egress packet captures, filters, snaplen, capture drops:
DNS resolve, TCP connect, TLS handshake, HTTP TTFB, handler duration:
Flow/tuple and earliest boundary where progress stalled:
Corroborating indicators and disconfirming evidence:
What is proven vs. open competing hypotheses:
Confidence level, metric caveats, tool/version/kernel notes:
Authorized/approved change, expected impact, and rollback:
Post-fix verification: same load/flow, drops/errors, per-core CPU, p95/p99, business outcome:
~~~

## 19. Key Takeaways

**Low total CPU never rules out a saturated core, NIC queue, cgroup, or VM.** Linux bills `%usr`, `%sys`, `%irq`, and `%soft` to distinct workloads; `NET_RX`, hardware IRQs, and `softnet time_squeeze` measure processing activity, **not dropped Ethernet packets**. A 10 Gb/s host can hit a **pps/CPU/queue** ceiling at single-digit percentages of bit-rate capacity, especially with small packets.

To pinpoint **where** traffic slows down, inspect **per-CPU + per-queue + bps/pps + counter deltas + TCP sockets/packets + application logs inside the exact same time window**. Separate NIC ring drops, softnet backlogs, firewall drops, TX qdiscs, WAN loss, TCP zero windows, TLS worker CPU, cgroup throttling, and hypervisor steal. Never add counters from separate layers into a fake "packet loss rate," and never treat an HTTP timeout as standalone proof of softirq overload.

A reliable workflow follows: **identify symptom and flow → measure CPU/network over identical timestamps → locate hot core/queue/drop point → trace packets across boundaries → cross-check DNS/TCP/TLS/HTTP and app logs → test disconfirming evidence → apply approved changes → re-verify latency and business outcomes**. When metrics are unavailable, record the exact gap and gather further evidence rather than guessing adjustments to `netdev_max_backlog`, socket buffers, RX rings, IRQ affinity, or CPU quotas.
