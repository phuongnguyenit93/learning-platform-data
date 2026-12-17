# Reading Kernel Logs Alongside Interface and Socket Error Counters

## 1. Context: Logs Show Errors, Which Counters Confirm Them?

An API on a Linux server intermittently returns `502` behind a reverse proxy; at other times TCP connects yet responses stall. In `journalctl -k`, an engineer spots `NETDEV WATCHDOG: ... transmit queue ... timed out` from earlier that morning. `ip -s link` shows a high `RX dropped` count, while `netstat -s` shows `segments retransmitted`. One person suggests replacing the NIC immediately; another claims it is just TCP congestion and wants to raise app timeouts.

All three clues deserve attention, **yet none can yet be tied to the same incident**. The watchdog message might belong to another interface, the dropped count is cumulative since interface creation, and retransmissions are stack-wide across many flows. You must pin down **the exact interface, network namespace, direction, counter source, and time window**, then cross-check packet captures, socket states, app logs, and remote telemetry.

This lesson belongs to the **Linux Diagnostics** chapter in the **NETWORK_TROUBLESHOOTING** module. Its focus is **reading kernel logs alongside interface and socket error counters** to draw clear boundaries between NIC/driver, kernel network stack, and application; practicing how to prove each hypothesis **without changing DNS, IP, routing, TCP, TLS, or HTTP settings by guesswork**.

After this lesson, you will be able to:

1. Distinguish **kernel event logs**, **interface/NIC/driver counters**, **protocol-wide TCP/UDP/IP counters**, **per-socket state**, and **queue/softnet counters**.
2. Collect and read `journalctl -k` and `dmesg` filtered by time/boot/priority, recognizing limits from rate limiting, log rotation, and permissions.
3. Use `ip -s -s link`, `/sys/class/net/.../statistics`, `/proc/net/dev`, `ethtool -S`, and `tc -s`, recognizing both their meanings and **driver-specific counter naming inconsistencies**.
4. Read `nstat`, `netstat -s`, `/proc/net/snmp`, `/proc/net/netstat`, `ss -tin`, `ss -u -a -m`, and `ss -lnt` to isolate TCP retransmissions, listen overflows, UDP receive buffers, socket backlogs, and IP discards.
5. Explain the roles of NIC rings, NAPI, softirq, receive backlogs, socket receive queues, TCP flow/congestion control, and egress qdiscs in a packet's path.
6. Compute **counter deltas**, rates, and valid ratios with matching denominators, handling resets, wraps, reboots/restarts, sampling, and multi-tenant traffic.
7. Cross-check logs/counters with `tcpdump` or Wireshark, DNS/TLS/HTTP/gRPC telemetry, and network namespaces/containers/Kubernetes.
8. Present scoped conclusions, falsifiable tests, and minimal change proposals through approved change workflows.

> **Principle:** A rising counter proves **that component recorded an event under its specific definition**. It **does not automatically identify which application request suffered, the root cause, or which remote hop dropped packets**.

The addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, and `2001:db8::/32` in examples are documentation ranges; interface names `eth0`, `ens192`, `wg0` are illustrative. Act only on authorized hosts, favor **read-only** commands, bound packet captures, and avoid exposing secrets or user data.

## 2. Where Do Packets Traverse the Linux Networking Stack?

Reading logs requires placing them on the right layer. Consider a TCP packet traveling from a client to a containerized app:

~~~text
                                    RECEIVE PATH (RX)
Wire / L2 link
  |
  v
NIC PHY/MAC  [CRC/FCS, frame length, link errors, PHY]
  |
  v
NIC RX ring / DMA / driver
              [missed/no-buffer, descriptors/ring, driver drops]
  |
  v
NAPI polling / softirq / network backlog
              [softnet drops/time_squeeze, CPU pressure]
  |
  v
IP layer / forwarding / netfilter / conntrack
              [IP discards, policy/route/conntrack drops]
  |
  v
TCP or UDP stack
              [TCP retrans/queues, UDP InErrors/RcvbufErrors]
  |
  v
Per-socket receive queue → process / application
              [Recv-Q, socket drops, app not draining]

                                   TRANSMIT PATH (TX)
Application → send queue / TCP pacing
  → IP/routing/netfilter → qdisc/shaper
  → NIC TX ring/driver → L2 link
              [qdisc drops/overlimits, TX timeouts, carrier]
~~~

This is an **abstract model** and does not reflect the exact ordering of every XDP, tc, eBPF, NAT, bridge, virtual NIC, hardware offload, or forwarding hook. A packet can drop before reaching downstream counters, or one event can increment multiple counters across layers. **Never sum drop columns from NIC + softnet + UDP as if they were all distinct unique packets.**

### 2.1. Five Main Evidence Groups

| Group | Tools / Sources | What It Measures | Common Blind Spots |
| --- | --- | --- | --- |
| **Kernel event logs** | `journalctl -k`, `dmesg` | Event notices: link down/up, driver resets, watchdogs, conntrack table full, memory pressure | Not every drop is logged; rate limits and retention |
| **Interface/L2/driver** | `ip -s -s link`, sysfs statistics, `ethtool -S` | Bytes/packets/errors/drops per interface or NIC queue | Driver naming/semantics vary; `veth`/tunnels aren't physical NICs |
| **IP/TCP/UDP stack** | `nstat`, `netstat -s`, `/proc/net/snmp`, `/proc/net/netstat` | Aggregate kernel protocol counters for the namespace | Shared by many flows/ports; one counter can't pinpoint one request |
| **Per-socket** | `ss -tin`, `ss -u -a -m`, `ss -lnt` | Queues, RTT, retrans, socket memory, listen backlog, process if authorized | Point-in-time snapshot; transient sockets vanish; permissions/namespace |
| **Queue/softnet** | `tc -s`, `/proc/net/softnet_stat`, NIC ring stats | Backlogs, drops, overlimits, CPU processing pressure | Kernel/qdisc/driver definitions vary; offloads partially mask counts |

### 2.2. Do Not Equate "RX dropped" with "TCP Retransmission"

`RX dropped` on an interface indicates packets discarded somewhere along its receive path, **not automatically bad cabling or WAN loss**. `TcpRetransSegs` counts locally retransmitted TCP segments per stack definition; causes include lost data/ACKs, congestion, reordering, or recovery behavior—**not exclusively** local NIC drops. A UDP datagram can be dropped by a full receive buffer while the Ethernet NIC has zero CRC errors.

A **strong hypothesis** ties to a specific flow and window: "when UDP ingest spikes to 50k datagrams/sec, `UdpRcvbufErrors` rises in the receiver's namespace while NIC RX packets keep climbing with zero CRCs" beats "network unstable."

## 3. Diagnostic Preflight: Who, Where, and When?

Before opening logs, pin down:

1. **Symptom:** timeout, TCP reset/refused, DNS `SERVFAIL`, TLS handshake stall, HTTP 502/504, gRPC `UNAVAILABLE`, UDP loss, or throughput drop?
2. **Source → destination:** IP/port/protocol/hostname, IPv4 vs. IPv6, client→proxy→backend, VPN vs. direct?
3. **Observation point:** physical host, VM, container, Kubernetes pod/node, network namespace, inner/outer tunnel interface?
4. **Time:** date, timezone, UTC offset, app log timestamps, clock skew across hosts, boot IDs, or instance restarts?
5. **Scope:** single socket/process, single host/namespace, single interface/queue, node, subnet, or whole site?
6. **Load level:** normal vs. peak, packet rate/byte rate, CPU/NAPI/softirq, background flows sharing counters?

~~~text
Incident: API uploads slow and gRPC deadline exceeded
Client: 192.0.2.10:53124
Server: 198.51.100.20:443
Transport: TCP/TLS, HTTP/2/gRPC
Symptom window: 2026-12-08T10:00:00+07:00 to 10:03:00+07:00
Capture point: Linux proxy node, interface ens192
Namespace: host namespace; does proxy process live in its own namespace?
Other candidates: backend 203.0.113.20:8443, WireGuard wg0
~~~

This is **simulated context**. Only after locking down scope can driver logs or socket counters be interpreted reliably.

### 3.1. Read-Only Host, Boot, and Route Checks

~~~bash
# Host and boot info without touching network settings
hostnamectl
uname -r
uptime -s
date -Is
date -u -Is

# Inspect interfaces, IPs, and routes
ip -br addr
ip -br link
ip -4 route
ip -6 route
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20
~~~

`ip route get` reflects routing in the query context; policy routing, fwmarks, UIDs, VRFs, network namespaces, and return paths may differ. Never use host routes as proof of container routes, or assume return traffic mirrors outbound paths.

### 3.2. Checking Time and Clocks

Journal records timestamps via realtime/monotonic clocks; `dmesg -T` converts kernel timestamps to wall clock yet can drift after **suspend/resume or clock adjustments**. Record the **time source** and align with app logs rather than assuming two lines happened simultaneously.

## 4. Reading Kernel Logs with journalctl and dmesg

### 4.1. journalctl -k: Kernel Logs by Boot and Time

~~~bash
# Kernel messages for the current boot, read-only
sudo journalctl -k -b 0 --no-pager

# Narrow to the incident window
sudo journalctl -k -b 0 \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" \
  -o short-iso-precise --no-pager

# Warning and above only; note many link events log at info level
sudo journalctl -k -b 0 -p warning \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager
~~~

**Key points:**

- `-k` restricts to kernel messages; it omits `sshd`, nginx, app, or kubelet logs unless queried separately.
- `-b 0` selects the current boot as supported by `journalctl`. If the host rebooted, check previous boots **if persistent journaling is enabled**; never assume persistence exists.
- `--since`/`--until` use system timezone context; record UTC offsets when correlating.
- `-p warning` can hide helpful **`info`-level link up/down messages**; scan the full window first.
- Use `sudo` only where authorized; if journal permissions are missing, note the gap and ask the owner instead of bypassing access controls.

### 4.2. dmesg: Current Kernel Ring Buffer

~~~bash
# Kernel ring buffer; not readable by all users/distros
sudo dmesg --ctime

# Print full buffer with native timestamps if needed for correlation
sudo dmesg

# Bounded live watch per procedure;
# stop with Ctrl+C—never leave running indefinitely.
sudo dmesg --follow
~~~

`dmesg -T` / `--ctime` formats human-readable wall times that can skew for older entries if system clocks shifted. The ring buffer overwrites older entries on busy hosts; `journald` may persist across boots if configured, yet still obeys retention caps. `dmesg` and `journalctl -k` often surface the same underlying kernel messages—**they are not two independent corroborating sources**.

### 4.3. Targeted Event Filtering

~~~bash
# Illustrative pattern filter; avoid overly narrow regexes
sudo journalctl -k -b 0 \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager |
  grep -Ei 'link is|NETDEV WATCHDOG|reset|timeout|nf_conntrack|out of memory|tx|rx'

# Some journalctl versions support --grep/-g; check installed version
sudo journalctl -k -b 0 -g 'NETDEV WATCHDOG' --no-pager
~~~

Broad terms like `tx`/`rx` match unrelated noise. Always read **full messages**, driver/interface names, PCI devices, kernel version, and surrounding lines rather than stripping context with grep. `journalctl -g` support varies by version.

### 4.4. Log Patterns to Interpret Carefully

| Sample Log (Illustrative) | Initial Hypothesis | Immediate Cross-Checks |
| --- | --- | --- |
| `eth0: Link is Down` / `Link is Up` | Link flap, switch/PHY/cable/transceiver/VM path | `ip link`, `ethtool eth0`, switch counters, user error timestamps |
| `NETDEV WATCHDOG: eth0 (driver): transmit queue ... timed out` | TX queue/driver/NIC stalled, watchdog fired | Driver resets, TX queue stats, CPU/IRQ, kernel version, peer switch |
| `nf_conntrack: table full, dropping packet` | Conntrack state tracking hit capacity | Conntrack count/max, NAT/firewall scope, TCP/UDP flows, drops |
| `TCP: request_sock_TCP: Possible SYN flooding on port ...` | Listen/SYN backlog pressure or protection triggered | `TcpExtListenOverflows`/`ListenDrops`/`SyncookiesSent`, `ss -lnt`, connect failure rate |
| `Out of memory: Killed process ...` | Memory pressure/OOM killing or restarting apps | Process/container OOM events, sockets, app logs, timestamps |
| Driver `reset adapter`, `firmware hang` | NIC/firmware/driver reset disrupting traffic | Interface counters, `ethtool` driver/firmware, link state, vendor errata |
| Kernel "martian source" or `rp_filter` log | Route/source validation conflicts with policy | `ip rule`/routes/`rp_filter` sysctls, packet source, namespace |

These logs **do not appear on every Linux system**. Drivers and kernels do not log every CRC or packet drop, and `Possible SYN flooding` is a **heuristic warning**, not proof of an attack. A link flap 10 minutes before an incident does not automatically explain a live TCP timeout.

### 4.5. Missing Logs Do Not Prove No Events Occurred

The kernel uses **ratelimited `printk`**, logs only past thresholds, or logs nothing for normal drops. Journals also enforce retention/permissions. Thus:

~~~text
Seeing no "packet drop" in journal:
    ONLY means no such log was observed
    in that source and time window.

It does NOT mean:
    all packets reached sockets,
    no policer/firewall drops occurred,
    no NIC ring overflows happened.
~~~

When logs are silent, inspect counter deltas, approved drop-reason tracepoints, two-sided captures, and switch/NIC/OS telemetry. Never tune `printk_ratelimit` in production just to generate extra logs without approval.

## 5. Interface Counters: ip -s, sysfs, and /proc/net/dev

### 5.1. Core Commands

~~~bash
# Basic interface stats (RX/TX bytes/packets/errors/dropped)
ip -s link show dev eth0

# Some iproute2 versions: repeat -s for extended counters
ip -s -s link show dev eth0

# Summary across all interfaces
ip -s -s link

# Per-net_device table in current network namespace
cat /proc/net/dev

# Standard Linux rtnl_link_stats64 counters via sysfs
cat /sys/class/net/eth0/statistics/rx_bytes
cat /sys/class/net/eth0/statistics/rx_packets
cat /sys/class/net/eth0/statistics/rx_errors
cat /sys/class/net/eth0/statistics/rx_dropped
cat /sys/class/net/eth0/statistics/tx_errors
cat /sys/class/net/eth0/statistics/tx_dropped
~~~

Verify the interface identity: `eth0` might be a physical NIC, a container `veth`, a VM vNIC, or a tunnel in a namespace; the name **does not prove it is physical**. `ip -s`, sysfs, and `/proc/net/dev` typically pull from the same underlying Linux netdev statistics, so **they are not three independent sources**. `/proc/net/dev` columns can also **aggregate multiple error categories** compared to detailed stats.

### 5.2. Important Fields

| Group | Common Fields | High-Level Meaning | Must Not Infer |
| --- | --- | --- | --- |
| RX traffic | `rx_bytes`, `rx_packets` | Bytes/packets counted at device level | Bytes actually read by the app |
| TX traffic | `tx_bytes`, `tx_packets` | Bytes/packets handled per device stats | Bytes delivered to peer app |
| RX errors | `rx_errors`, `rx_crc_errors`, `rx_frame_errors`, `rx_length_errors` | Receive errors at link/device/driver per implementation | Entire WAN is dropping packets |
| RX dropped | `rx_dropped` | Packets dropped per specific netdev/driver semantics | Always caused by cabling or CRC |
| RX missed/no buffer | `rx_missed_errors`, driver `rx_no_buffer` | NIC/driver ran out of receive resources | All UDP socket drops |
| TX errors | `tx_errors`, `tx_carrier_errors`, `tx_fifo_errors` | Transmit-side errors per netdev semantics | Server didn't send HTTP response |
| TX dropped | `tx_dropped` | Packets dropped on TX path per device/queue implementation | Always caused by QoS policer |
| Multicast/collisions | `multicast`, `collisions` | Link/PHY-dependent events | TCP retransmissions of one specific service |

**Note:** Exact semantics of `rx_dropped` and `rx_missed_errors` vary by driver and kernel version. Some drops reflect software/hardware discards that aren't link errors, including packets accepted and intentionally discarded or filtered by hardware filters. Proving root cause requires checking driver-specific counters and running control checks.

### 5.3. Simulated Output Example

~~~text
$ ip -s link show dev ens192
2: ens192: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 ...
    RX:  bytes    packets errors dropped missed mcast
       4800000000 3600000    0     1200     90   100
    TX:  bytes    packets errors dropped carrier collsns
       3200000000 2400000    0       22       0       0
~~~

**Accurate reading:**

- Interface shows `UP,LOWER_UP` at snapshot time; does not prove it didn't flap earlier.
- `RX errors=0` shows that aggregate counter hasn't incremented; **does not rule out** `RX dropped` or IP/socket drops.
- `RX dropped=1200` may have accumulated over days; never assign it to the incident without **T0 and T1 deltas**.
- `RX missed=90` hints the receive path fell behind, subject to `ethtool -S` and driver semantics.
- `MTU 1500` is the interface MTU, not proof that end-to-end PMTU over VPN/overlay is also 1500.

### 5.4. Compute Deltas Instead of Trusting One Snapshot

Assuming the same interface, same namespace, and no reset:

~~~text
T0 10:00:00 +07:00
  rx_packets = 5,000,000
  rx_dropped =    10,000
  rx_errors  =        20

T1 10:01:00 +07:00
  rx_packets = 5,600,000
  rx_dropped =    10,420
  rx_errors  =        20

Deltas:
  Δrx_packets = 600,000 / 60s = 10,000 packets/s
  Δrx_dropped = 420 / 60s = 7 drops/s
  Δrx_errors  = 0
~~~

**Never blindly divide** `420 / 600000 = 0.07%` and call it a universal drop percentage: on some drivers, `rx_packets` counts only delivered valid packets so drops are excluded from that denominator; elsewhere counters overlap. Accurate rates require knowing the exact **denominator** (attempted packets, arrivals, forwarded traffic) and counter definitions. State **"420 drops in 60 seconds on ens192"** when the denominator is uncertain.

If a counter decreases from T0 to T1, the interface/driver/VM/namespace may have reset, a smaller counter wrapped, the host rebooted, or you queried a different interface. **Never report negative deltas as negative throughput or take `abs()` blindly.**

### 5.5. Minimal Measurement Setup

~~~bash
# Take two timestamped snapshots; strictly within authorized scope.
date -Is
ip -s -s link show dev eth0
sleep 10
date -Is
ip -s -s link show dev eth0
~~~

10 seconds is illustrative. If the incident did not occur during those 10 seconds, deltas say nothing about the incident. If multiple tenants share the interface, deltas are **aggregates**; obtain per-queue/per-flow metrics or captures/logs to isolate one application.

## 6. ethtool: Separating NIC/Driver Errors from Upper-Layer Errors

### 6.1. Valuable Read-Only Commands

~~~bash
# Driver, firmware, and bus info if supported by driver
sudo ethtool -i eth0

# Link negotiation, speed, duplex, link detected
sudo ethtool eth0

# NIC/driver-specific counters
sudo ethtool -S eth0

# Offload states (TSO/GSO/GRO/checksum...)
sudo ethtool -k eth0

# Current ring sizes (if supported)
sudo ethtool -g eth0

# Channel/queue counts per driver capability
sudo ethtool -l eth0
~~~

Avoid **write** commands (`ethtool -G`, `-K`, `-L`, `-s`, `--set-priv-flags`) during investigation. Virtual NICs and some drivers return `Operation not supported` for `-g`/`-l`; that is a **tool/device limitation**, not proof that rings or queues don't exist.

### 6.2. Driver Counters Have No Universal Naming Standard

Depending on NIC/driver, `ethtool -S` might print:

~~~text
rx_crc_errors          : 12
rx_missed_errors       : 460
rx_no_buffer_count     : 140
rx_queue_0_drops       : 200
tx_timeout_count       : 3
tx_queue_0_restart     : 3
rx_discards            : 310
~~~

These **names and values are illustrative**, not guaranteed for any particular NIC. `rx_no_buffer_count` can suggest RX ring/descriptor exhaustion; `tx_timeout_count` can align with watchdogs; `rx_crc_errors` suggests frame/PHY errors—yet **verify against exact driver and kernel docs**. Counters can duplicate across levels, reset on driver reloads, or appear only with firmware support.

### 6.3. Correlating PHY Errors with TCP/Application Symptoms

Suppose at 10:02 a switch port logs rising FCS errors, the NIC's `rx_crc_errors` climbs, and users on that host suffer TCP retransmissions. That chain strongly points toward **a physical-link fault**. Still verify:

- Matching interface/port and traffic direction.
- Error deltas occurring **during** the incident, not hours earlier.
- Link logs and driver resets if present.
- Captures before and after the hop when permitted.
- Controls: do unrelated requests on the same path succeed, and does the service actually traverse that NIC?

**Zero CRC errors** does not clear congestion, softnet, conntrack, UDP buffers, or remote path loss. Never declare "network healthy" just because `ethtool -S` shows zero PHY errors.

### 6.4. GSO/TSO/GRO and Misleading PCAP Artifacts

`ethtool -k` reveals TCP Segmentation Offload (TSO), Generic Segmentation Offload (GSO), Generic Receive Offload (GRO), and checksum offload. These make host captures display buffers larger than MTU or "bad" checksums **prior to NIC completion**, while on-wire frames remain valid.

Never cite `frame.len > 1500` in a host PCAP as proof the NIC sends oversized frames, and never disable offloads in production lightly. Verify capture point, driver, offloads, remote counters, and inner/outer tunnel MTUs.

## 7. Softirq/NAPI Layer: NIC Receives Packets, Yet CPU Falls Behind

### 7.1. Why Softnet Counters Matter

After DMA/driver handling, Linux processes packets via NAPI polling and softirq/network backlogs. Under high packet rates, CPU starvation, backlog pressure, or budget limits can drop packets **even with zero CRC errors**.

~~~text
NIC wire RX  ─► DMA/RX ring ─► NAPI/softirq ─► IP/TCP/UDP
                  |               |
                  |               +-- CPU softnet backlog/processing pressure
                  +-- driver ring/no buffers
~~~

### 7.2. /proc/net/softnet_stat

~~~bash
# Read-only per-CPU softnet stats. Values are hex;
# exact column definitions depend on kernel version.
head -n 8 /proc/net/softnet_stat

# Inspect CPU/network softirqs across system
cat /proc/softirqs
cat /proc/interrupts
~~~

On many Linux kernels, the first three columns represent **`processed`, `dropped`, and `time_squeeze`** (in **hexadecimal**) per CPU, though **verify column layout in your running kernel version** before mapping columns or building dashboards; trailing columns vary by kernel. Rising `time_squeeze` indicates NAPI/softirq ran out of budget/time slice—**it does not automatically equal dropped packets**. `softnet_stat` is per-CPU and does not pinpoint a specific interface or flow.

### 7.3. Correlating with CPU and IRQs

~~~bash
# CPU and softirq via available read-only tools
top

# If sysstat is installed:
mpstat -P ALL 1 3

# If sar is available:
sar -n DEV 1 3
~~~

One core saturated by softirq can stall UDP socket reads even when host-wide CPU looks like 30%. Monitor per-core `%soft`, IRQ affinity/RSS, RX queues, and drops **over the same timestamps**. **Never tweak RPS/RFS, IRQ affinity, ring sizes, or sysctls** without baseline measurements and rollback; misconfiguration shifts latency and breaks tenant balance.

### 7.4. Driver Ring Drops Differ from Softnet Drops

If `rx_no_buffer` rises in the NIC driver, packets failed to enter the stack. If `softnet_stat dropped` rises, packets reached kernel network processing and were dropped there. If `UdpRcvbufErrors` rises, socket delivery backed up later. **Never sum these three numbers as "total end-to-end packet loss"**, since their scopes and accounting paths differ and can overlap.

## 8. Qdisc/Egress Layer: App Sends Successfully, Yet Drops Before the NIC

Linux qdiscs queue, pace, shape, prioritize, and drop packets before they hit the NIC. That explains why an app's `send()` succeeds while packets never reach the peer.

### 8.1. Read-Only Commands

~~~bash
# Qdisc state and queue counters
tc -s qdisc show dev eth0

# If qdisc uses classes
tc -s class show dev eth0

# Inspect filters if kernel/qdisc/version supports it
tc -s filter show dev eth0 ingress
tc -s filter show dev eth0 egress
~~~

Hosts may run `fq_codel`, `fq`, `cake`, `tbf`, `htb`, `mq`, or hardware offloads. Empty class output on a classless qdisc is normal. With containers/virtual interfaces, **host egress** qdiscs differ from pod-side qdiscs; locate where shaping actually lives.

### 8.2. Simulated Qdisc Output Example

~~~text
qdisc tbf 1: dev eth0 root refcnt 2
 rate 25Mbit burst ... latency ...
 Sent 312500000 bytes 250000 pkt (dropped 42, overlimits 3600 requeues 0)
 backlog 12000b 10p
~~~

Interpretation:

- `rate 25Mbit` indicates **local shaping** at that qdisc.
- `Sent` reflects qdisc-layer forwarding, not peer application goodput.
- `overlimits` increments when rate/token limits force the qdisc to delay packets; **not every overlimit is a dropped packet**.
- `dropped` requires an incident-window delta matched to the right class/flow.
- `backlog` is a point-in-time snapshot that swings rapidly; never extrapolate one snapshot to a minute-long queue delay.

**Never run `tc qdisc add/change/del` or `tc filter replace` on production** to probe root cause. Capture live state and counters first; apply changes only under owner-approved change control.

## 9. /proc/net/snmp, /proc/net/netstat, nstat, and netstat -s

The next layer exposes **protocol-wide statistics** tracking IP, ICMP, TCP, UDP, and Linux TCP extensions within that network namespace.

### 9.1. Read-Only Collection

~~~bash
# Raw MIB counters, normally alternating header and value lines
cat /proc/net/snmp
cat /proc/net/netstat

# nstat if iproute2 provides it
nstat -az

# netstat from net-tools if still installed
netstat -s
netstat -su
netstat -st
~~~

`/proc/net/snmp` and `/proc/net/netstat` expose dozens of counters whose fields vary by kernel and loaded modules. `nstat` and `netstat -s` format data from **the same kernel counters**, so **they are not independent measurement systems**.

Depending on version, `nstat` may cache local baselines between runs; pass `-a` for absolute counters and `-z` to include zeros, and **verify your installed version's behavior** before scripting deltas. For raw evidence, snapshot `/proc/net/snmp` and `/proc/net/netstat` directly with timestamps.

### 9.2. Notable Counters

| Counter (Common Name) | Technical Hint | Pitfall |
| --- | --- | --- |
| `IpInReceives` | Total IP datagrams received per MIB scope | Does not equal HTTP requests or all wire frames |
| `IpInDiscards` | IP datagrams discarded per stack definition | Not strictly firewall or NIC drops |
| `IpInHdrErrors` / `IpInAddrErrors` | IP header/address validation failures | Does not pinpoint a specific host |
| `TcpRetransSegs` | Locally retransmitted TCP segments | Does not identify which remote hop dropped packets |
| `TcpExtTCPTimeouts` | TCP timeouts in Linux extended stats (if present) | Not equal to HTTP timeout count |
| `TcpExtListenOverflows` | Listen/accept backlog overflows per kernel | Not automatically a SYN flood attack |
| `TcpExtListenDrops` | Listen drops per implementation | Can overlap `ListenOverflows` |
| `TcpExtSyncookiesSent` | SYN cookies emitted under kernel conditions | Does not prove a DDoS or outage by itself |
| `UdpInDatagrams` | UDP datagrams delivered to userspace per MIB scope | Excludes datagrams dropped prior to delivery |
| `UdpInErrors` | UDP receive failures per stack semantics | Often includes sub-counters like `RcvbufErrors` |
| `UdpRcvbufErrors` | UDP receive buffer/queue pressure | Does not prove WAN packet loss |
| `UdpSndbufErrors` | UDP send buffer failures | Not equal to packets missed by remote peer |
| `UdpNoPorts` | UDP arriving on ports with no matching listener | Could be probes, wrong port, or closed service |
| `UdpInCsumErrors` | Invalid UDP checksums per stack | Not automatically a NIC PHY fault |
| `TcpExtTCPBacklogDrop` | TCP socket backlog drops if exposed | Distinct from `LISTEN` accept backlog |

**Read exact counter names**, separating `TcpExtTCPBacklogDrop` (TCP socket receive backlog) from `TcpExtListenOverflows`/`ListenDrops` (listen/accept path). Counter semantics vary by kernel version and namespace. Never report a cumulative count as a current error rate.

### 9.3. Never Sum Overlapping UDP Error Counters

~~~text
Example 1-minute counter delta on receiver:
    UdpInErrors       +1200
    UdpRcvbufErrors   +1100
    UdpInCsumErrors   + 100

DO NOT conclude:
    Total UDP loss = 1200 + 1100 + 100 = 2400 packets.
~~~

`UdpInErrors` typically aggregates specific failure reasons already tallied in dedicated counters within the same stack. Accurate breakdowns require checking kernel accounting definitions. Good reports list **each delta separately**, labeled by source, without double-counting.

### 9.4. IPv4 and IPv6 Are Separate Families

Never infer IPv6 health from IPv4 `IpInDiscards`. Linux exposes separate `Ip6InDiscards`, `Ip6InHdrErrors`, and IPv6 proc/sysctl counters depending on kernel version. Dual-stack HTTP clients may also fail over from IPv6 to IPv4 (Happy Eyeballs); identify **which flow actually failed** and inspect the matching family.

### 9.5. Single Snapshots Miss Counter Resets

If a node/container reboots, a network namespace is recreated, or a counter resets, the later count can drop below the earlier one. Never compute raw deltas across mismatched identities/epochs; record boot times and namespaces and start a fresh baseline.

## 10. ss: Moving from Aggregate Counters to the App's Socket

A host may carry thousands of connections; `TcpRetransSegs +2000` is **stack-wide across the namespace**, not proof that the investigated API caused it. `ss` lets you inspect **socket states and `TCP_INFO`** for specific flows.

### 10.1. Core Commands

~~~bash
# TCP/UDP socket state summary
ss -s

# Established TCP sockets, numeric IP:port
ss -tn state established

# Detailed TCP info; reads TCP_INFO when supported by kernel
ss -tin

# Filter to authorized destination IP (iproute2 filter syntax)
ss -tin 'dst 198.51.100.20'

# Listening TCP sockets without needing PID/process metadata
ss -lnt

# UDP sockets and socket memory accounting
ss -u -a -m
~~~

`ss -p` exposes PIDs/process names and can require privileges, so invoke it only when authorized and needed to map socket → process:

~~~bash
# Use only on hosts where reading process metadata is authorized
sudo ss -lntp
sudo ss -tunap
~~~

**Never dump raw `ss -tunap` into public tickets**: it exposes internal IPs, process names, accounts, ports, and topology. A socket disappearing before you run `ss` does not mean it didn't exist during the failure.

### 10.2. Established TCP: Socket Queues and TCP_INFO

Simulated output:

~~~text
ESTAB  0  12500  192.0.2.10:53124  198.51.100.20:443
    cubic wscale:7,7 rto:280 rtt:80/10 mss:1380 pmtu:1420
    cwnd:10 ssthresh:7 bytes_acked:240000
    retrans:0/5 delivery_rate 2600000bps ...
~~~

Fields and formats depend on `ss`/iproute2, kernel, congestion control, and snapshot timing. Read systematically:

- **State:** `ESTAB` means kernel TCP handshake completed, **not TLS/HTTP success**.
- **Recv-Q/Send-Q:** in `ESTAB`, reflect unread received bytes or queued/unacknowledged outbound bytes per kernel/tool definition—pointing to slow app draining or un-ACKed sends. **Semantics differ for `LISTEN`.**
- **`rtt`/`rto`:** local TCP RTT/retransmission timeout estimates; distinct from application HTTP latency.
- **`cwnd`/`ssthresh`:** congestion control state. Small `cwnd` can indicate loss, slow start, or app-limited traffic; inspect over time.
- **`mss`/`pmtu`:** transport/path segment limits; never assume outer VPN/ISP MTU from a single socket.
- **`retrans`:** TCP flow retransmission state/counts per kernel/tool; does not locate the dropping hop.
- **`delivery_rate`:** estimated connection delivery rate, not automatically the ISP's bandwidth cap.

### 10.3. Large ESTAB Send-Q: Slow Network or Fast App Writes?

Persistently high `Send-Q` can result from a small receiver window, congestion/`cwnd` limits, packet loss, low path bandwidth, or the app writing faster than the link drains. Cross-check:

1. TCP `rtt`/`cwnd`/`retrans` and receiver advertised window.
2. Interface TX bytes/queue drops and driver/NIC logs.
3. Peer throughput and application progress.
4. Server CPU/socket receive buffer/`Recv-Q` if authorized.

**Never conclude "outbound network drop" just from a big `Send-Q`.** Sending 1 GB in seconds over a 20 Mb/s link naturally fills `Send-Q` even on a flawless network.

### 10.4. Large ESTAB Recv-Q

`Recv-Q` grows when an app reads slowly, an event loop blocks, CPU/DB stalls, or workers push backpressure. It does not mean the network sent more than it should; packets arrived at the socket and wait for user-space reads.

Over HTTP/2/gRPC, multiple RPC streams multiplex on one TCP socket; `Recv-Q` cannot isolate one RPC. If `Recv-Q` climbs alongside gRPC deadlines, inspect app worker/event-loop metrics or proxy gRPC logs rather than **tuning Linux TCP parameters**.

## 11. LISTEN Backlog, SYN Backlog, and TCP Connection Failures

`ss -lnt` may show **`LISTEN` on `0.0.0.0:443`** while clients still suffer connect timeouts or refused connections. Separate:

1. **SYN backlog / request queue:** connections mid-handshake, governed by SYN cookies, retries, and policy.
2. **Accept queue:** handshake-completed TCP connections waiting for the app's `accept()`, capped by listen backlog and kernel limits.
3. **App worker/accept loop:** is the app calling `accept()` fast enough?
4. **Conntrack/NAT/firewalls:** are SYNs and replies passing through?

### 11.1. Inspecting Listening Sockets

~~~bash
ss -lnt

# Filter by service port, read-only
ss -lnt 'sport = :443'

# Include owner process only if needed and authorized
sudo ss -lntp 'sport = :443'
~~~

On typical Linux versions, for `LISTEN` sockets, **Recv-Q** is the count of connections awaiting `accept()`, and **Send-Q** is the effective backlog cap per socket/kernel. For `ESTAB`, both columns mean **something completely different**; never apply one rule across all TCP states. Check docs for your running kernel when exact edge-case behavior matters.

### 11.2. Key Counters

~~~bash
# Extended TCP counters
nstat -az

# Kernel warnings in the same window
sudo journalctl -k -b 0 \
  --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager
~~~

Track `TcpExtListenOverflows`, `TcpExtListenDrops`, `TcpExtSyncookiesSent`, and `LISTEN` `Recv-Q` alongside **SYN/SYN-ACK/ACK captures and accept logs**. These counters can overlap; **never add them as total failed connections**. SYN cookies do not automatically prove a DDoS; CPU starvation in a legitimate app can also pressure listen queues.

### 11.3. A Better-Scoped Conclusion

> Between 10:00 and 10:03, `TcpExtListenOverflows` and `TcpExtListenDrops` rose alongside client connect timeouts. `ss -lnt` showed the accept queue near its cap while process CPU/worker queues climbed. This supports the hypothesis that the app is not calling `accept()` fast enough. Connection attempt rates and proxy logs must still be checked; there is not yet proof of a SYN flood.

Never blindly raise `somaxconn`, `tcp_max_syn_backlog`, or kernel queue sysctls upon seeing overflows. If the app fails to drain, larger queues simply delay failure and raise latency/memory; require owner change control.

## 12. UDP Sockets: RcvbufErrors, InErrors, and Memory

UDP has no built-in TCP retransmission. A sender's `sendto()` succeeding **does not prove the receiver app got the datagram**. Drops can occur at the NIC, softnet, firewall, UDP checksum check, socket receive queue, slow app reader, or oversized datagram fragmentation/PMTUD black holes.

### 12.1. Commands for UDP Sockets and Protocol Counters

~~~bash
# UDP socket list and memory accounting
ss -u -a -m

# Listening UDP sockets and related states
ss -lun

# Protocol-wide UDP stats
netstat -su
nstat -az

# Raw counters (header/value pairs)
cat /proc/net/snmp
~~~

`ss -m` outputs `skmem:(r...,rb...,t...,tb...,f...,w...,bl...,d...)` or similar depending on kernel/iproute2. Fields generally track receive memory, receive buffer budget, transmit memory/budget, forward allocations, and queued/dropped accounting; **check your installed version** rather than applying a fixed cheat sheet across kernels.

### 12.2. Comparing UDP Drops Across Three Points

~~~text
Receiver NIC:     eth0 RX packets↑, rx_no_buffer? errors?
                       |
                 softnet processed/dropped?
                       |
                 IP/netfilter/UDP stack
                       |
                 UdpRcvbufErrors↑?
                       |
                 UDP socket receive queue
                       |
                 Application read rate
~~~

A UDP ingest case:

~~~text
10:00:00 / 10:01:00 (illustrative)
  Interface rx_errors:     0 → 0
  Interface rx_dropped:  10 → 10
  UdpInErrors:         100 → 1300
  UdpRcvbufErrors:      80 → 1250
  Receiver app queue: near full, CPU busy
~~~

**Reasonable interpretation:** UDP receive-buffer/consumer pressure on the receiver is strongly suspected since `UdpRcvbufErrors` climbed and the app is busy—**not** ISP packet drops across the board. Still verify the exact namespace/socket/port and note that `UdpInErrors` can overlap `UdpRcvbufErrors`.

### 12.3. UDP Checksums and IP Fragmentation

Rising `UdpInCsumErrors` points to invalid checksums seen by the stack, yet TX/RX checksum offload artifacts in Wireshark can flag "bad checksum" on host captures **while wire packets are clean**. Rely on receiver kernel counters, NIC driver stats, and properly positioned captures rather than Wireshark color coding alone.

Non-initial IP fragments lack UDP port headers, so capture filter `udp port 443` drops trailing fragments. When suspecting oversized UDP/MTU issues, capture full IP/ICMP PTB/fragment headers within authorized scope rather than claiming "UDP never arrived" from an overly narrow filter.

### 12.4. Do Not Blindly Increase Socket Buffers

Raising `SO_RCVBUF`, `net.core.rmem_max`, or `net.ipv4.udp_mem` may absorb small bursts yet raises memory pressure, latency, and multi-tenant impact; a slow app will still fall behind. After measuring, address **consumer throughput, batching, flow control, packet rate, CPU placement, memory budget, or network path** with the owner and rollback plan.

## 13. Conntrack, NAT, and Firewalls: TCP and UDP Can Drop Before Sockets

Linux uses netfilter/conntrack across NAT, firewall, container, and Kubernetes topologies. When the tracking table fills, the kernel may log:

~~~text
nf_conntrack: table full, dropping packet
~~~

**Symptoms:** new TCP connections fail, UDP replies vanish, DNS times out, or packets drop at a NAT gateway—all while NIC counters show zero CRC errors and backend services remain listening.

### 13.1. Read Table State Without Touching Rules

~~~bash
# Read-only if these sysctl/proc entries exist and are readable
cat /proc/sys/net/netfilter/nf_conntrack_count
cat /proc/sys/net/netfilter/nf_conntrack_max

# If conntrack CLI is installed and authorized:
sudo conntrack -S

# Kernel logs in the exact window
sudo journalctl -k -b 0 --since "2026-12-08 10:00:00" \
  --until "2026-12-08 10:05:00" --no-pager
~~~

`conntrack -S` reports statistics per kernel/tool capability, potentially split per CPU/namespace and requiring privileges. **Avoid dumping full `conntrack -L`** unnecessarily, as it leaks all user connections and NAT tuples; when needed, obtain explicit scope and authorization.

`nf_conntrack_count/max` shows current occupancy and cap; **count near max does not prove** packets actually dropped. Proving drops requires **table-full logs or `drop`/`insert_failed` counter increases** during the incident, aligned with new-flow attempts and NAT scope.

### 13.2. Errors That Are Not Conntrack

| Observation | Could Conntrack Be Involved? | Follow-Up Check |
| --- | --- | --- |
| `table full, dropping packet` logged alongside new-flow failures | Strong evidence | count/max, drop/insert failures, flow burst, NAT/timeouts |
| Established TCP has low throughput | Possible, though doesn't explain alone | TCP RTT/window/qdisc/app, conntrack policy |
| UDP 53 times out only inside Pod | Possible | Pod DNS path, CNI/NAT, receiver, DNS server |
| Immediate TCP port closed/RST after SYN | Not proof of full conntrack | Listener, firewall reject, endpoint logs |
| `TcpRetransSegs` climbs on client | Insufficient to blame conntrack alone | Two-sided captures, routing/firewall/MTU |

Never bump `nf_conntrack_max` or slash conntrack timeouts in production just to "fix it." Assess memory footprint, flow lifetimes, legitimate bursts vs. DDoS, and gateway/cluster ownership first.

## 14. Containers, Kubernetes, and Network Namespaces: Whose Counters Are These?

In Kubernetes or Docker, apps run inside isolated network namespaces. A container's `eth0` is a `veth`, while the host has physical `ens192`, `vxlan.calico`, or WireGuard tunnels. One host with many namespaces exposes **counters with completely different scopes**.

### 14.1. Observation Point Map

~~~text
Pod namespace
   app socket
        |
   pod eth0 (veth peer)
        |
Host namespace / bridge / CNI hooks
   veth-host → iptables/eBPF → VXLAN/Geneve/WG/IPsec
        |
   host ens192 (physical/virtual NIC)
        |
Underlay node-to-node / cloud network
~~~

**Pod `ip -s link dev eth0`** measures the Pod's `veth`; **node `ethtool -S ens192`** measures the node's NIC. If a UDP receiver hits `UdpRcvbufErrors` inside the **Pod netns**, host-namespace counters will miss it. Some counters are host-wide, per-CPU, or per-netns depending on kernel; always label **source identity** when comparing.

### 14.2. Read-Only Commands in Authorized Environments

~~~bash
# On node/host: interfaces and routes
ip -br link
ip -4 route
ip -s link

# If admin specifies an existing named namespace
sudo ip netns exec demo ip -s link
sudo ip netns exec demo ss -tin

# If kubectl is authorized and image contains tools
kubectl get pods -n demo -o wide
kubectl get nodes -o wide
kubectl exec -n demo api-abc123 -c app -- ip -s link
kubectl exec -n demo api-abc123 -c app -- ss -tin
~~~

Names `demo`/`api-abc123` are placeholders; never assume they exist. Kubernetes namespaces rarely map directly to named `ip netns` entries. Minimal container images lacking `ip`/`ss` **are not a network fault**; rely on host/CNI telemetry or approved debug containers without escalating to `privileged`/`NET_ADMIN`.

### 14.3. Kernel Logs Live on the Host; App Logs Live in Containers

`journalctl -k` inside a container normally cannot access the host kernel journal. In Kubernetes, the kernel is **shared across the node**, while app logs are read via `kubectl logs` per RBAC:

~~~bash
# Only when authorized to read logs for that workload
kubectl logs -n demo api-abc123 -c app --since=5m
~~~

When node logs report `nf_conntrack: table full` while only one Pod fails, inspect **which node hosts that Pod, its network namespace, CNI policies, and traffic pattern** rather than assuming uniform cluster impact.

### 14.4. Host Counters Do Not Identify Which Pod Caused Errors

`rx_dropped +5000` on node `ens192` can stem from combined multi-pod/multi-tenant traffic, underlay overlays, or host daemons. Attributing traffic to one Pod requires authorized eBPF/CNI telemetry, per-pod `veth` counters, route/NAT mappings, and time alignment. Never accuse a single application instance solely from aggregate node counters.

### 14.5. Offloads and Encapsulation Alter Counts

Hardware offloads, GRO/GSO/TSO, XDP, TC/BPF, and SmartNICs can process or drop packets **before** certain Linux socket/network counters update. Encapsulating or decapsulating VPN/overlay packets also changes packet and byte totals between layers. Label **units and layers** rather than adding Pod, host, and WAN packet counts together.

## 15. Combining Packet Captures and Logs to Isolate Drop Locations

Packet capture provides direct proof of **which packets traversed a capture hook and were retained by the collector**. It does not automatically confirm the packet reached the app or traversed the entire WAN.

### 15.1. Bounded Header Captures on Authorized Hosts

~~~bash
# Limited count, bidirectional filter for exact endpoints
sudo tcpdump -ni eth0 -tttt -nn -s 160 -c 100 \
  'host 192.0.2.10 and host 198.51.100.20 and tcp port 443'

# When suspecting ICMP PTB, widen capture at the receiving interface
# rather than filtering strictly on inner host IP.
sudo tcpdump -ni eth0 -tttt -nn -s 160 -c 80 \
  '(icmp or icmp6)'
~~~

**Security:** A small snaplen limits captured bytes yet still exposes IPs/hostnames, TLS SNI, DNS queries, proxy metadata, or partial payloads. Capture selectively, never share raw PCAPs broadly, and rely on authorized endpoint logs for TLS/HTTP payloads rather than exporting session secrets to decrypt.

### 15.2. Selecting Capture Point A and Point B

~~~text
Client A ─────────── Gateway G ─────────── Server B
   |                       |                    |
 capture A             capture G            capture B
   |                       |                    |
   └── match 5-tuple, sequence/ACK, timestamps ─┘
~~~

If SYNs leave client A yet miss G, check A→G or capture filters/points. If SYNs hit G and B yet SYN-ACK never returns to A, check return routing/firewalls/conntrack. If data and ACKs flow cleanly both ways yet the app times out, inspect TLS/HTTP/gRPC/backend processing logs.

**NAT/proxies alter 5-tuples**: match flows via conntrack mappings, proxy request IDs, and timestamps; never treat `tcp.stream == 3` across two files as a global ID. Synchronize clocks or record offsets; otherwise a 3 ms gap between two captures could simply be clock skew.

### 15.3. Many Reasons a Packet Looks "Missing"

- The packet actually took another path.
- Capture filter was too narrow, e.g., `src host CLIENT` omits replies.
- NIC/driver/kernel dropped the packet before the capture tap.
- Collector/SPAN overran or dropped packets during capture.
- Traffic crossed another network namespace, interface, or VPN tunnel.
- NAT/encapsulation changed on-wire IPs/ports.
- Snaplen or dissector missed fields required by the filter.
- The packet occurred outside the capture window.

Only when capture integrity and scope are verified can you say "no packet observed arriving at receiver." Never turn missing packets into a guaranteed accusation against a specific router or firewall.

### 15.4. Wireshark Filters for TCP, ICMP, and UDP

~~~text
tcp.stream == 3
tcp.stream == 3 && tcp.analysis.retransmission
tcp.stream == 3 && tcp.flags.reset == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
icmp.type == 3 && icmp.code == 4
icmpv6.type == 2
udp.port == 443
quic
~~~

These are **Wireshark display filters**, not tcpdump capture filters. `tcp.analysis.retransmission` is a Wireshark heuristic, not a TCP wire flag. `quic` matches when the dissector parses QUIC, while UDP/443 alone does not prove QUIC. ICMP PTB may land on a VPN gateway instead of the app host.

## 16. Aligning Logs and Counters on a Single Timeline

### 16.1. Timestamps and Data Sources

Every investigation record should capture:

~~~text
Incident ID: INC-...
Host/namespace/interface/driver/kernel: ...
Time window (timezone): ...
Protocol, source/dest tuple, direction: ...
Journal messages (timestamp, boot): ...
Interface RX/TX counters at T0 and T1: ...
NIC driver counters T0/T1: ...
Softnet per-CPU changes: ...
qdisc backlog/drops/overlimits: ...
TCP/UDP kernel MIB counters T0/T1: ...
Per-socket ss snapshots (state, queues, RTT, retrans): ...
Application/proxy logs: ...
Packet capture points and snaplen/filter/drops: ...
~~~

**Never mix** counters from host A at 10:00–10:01 with host B at 10:05–10:06 if the outage ended at 10:02. If NTP is unsynchronized, document clock offset/uncertainty and avoid inferring causality from millisecond differences.

### 16.2. Multi-Source Cross-Check Matrix

| Log/Counter Clue | Cross-Check Source | What It Isolates |
| --- | --- | --- |
| `NETDEV WATCHDOG` with TX timeout | `ethtool -S` TX queues, driver/firmware logs, NIC/switch state | TX NIC/driver/firmware path |
| `rx_crc_errors` rising with link flaps | Switch PHY/FCS, cable/transceiver status | L2/physical link |
| `softnet_stat dropped` rising, NIC RX errors flat | Per-core softirq, IRQ/CPU, packet rate | Host receive-processing saturation |
| `UdpRcvbufErrors` rising, high receiver CPU | `ss -u -a -m`, app read rate, ingress PCAP | UDP socket delivery/backpressure |
| `TcpExtListenOverflows` rising | `ss -lnt` accept queue, app worker logs, SYN capture | Listen/accept pressure |
| `nf_conntrack table full` | count/max, `conntrack -S`, NAT flow rates | Stateful firewall/NAT capacity |
| `tc qdisc dropped` rising | Per-class QoS, egress capture, target loss | Local egress queue drops |
| `TcpRetransSegs` rising | Per-flow `ss -tin`, TCP SEQ/ACK, two-sided captures | TCP recovery/loss candidate; hop still open |
| HTTP `502` with stable TCP | Proxy upstream logs, backend health, request IDs | App/upstream failure vs. transport |

### 16.3. Never Compute Ratios Using Metric A Over Metric B's Scope

Suppose total host NIC RX traffic is 100,000 packets/s, while `UdpRcvbufErrors` inside one app namespace rises at 1,000/s. Do not report "1% of NIC packets dropped at UDP" if those 100,000 packets mix TCP, overlays, and other tenants. Ratios are valid only with **matching populations, units, and time windows**.

### 16.4. Recording "Not Observed" Is Good Engineering

If you lack permission to view host `journalctl` or ISP firewall counters, state clearly:

> No gateway telemetry was available at 10:01, so WAN drops cannot be ruled out yet. The receiver host showed `UdpRcvbufErrors +900` over 1 minute alongside high consumer CPU; prioritize checking the receiver path while asking the network team for matching gateway counters.

Stating gaps helps the team collect **missing evidence** instead of guessing root causes.

## 17. Decision Flow from Symptom to Fault Layer

~~~text
App loses connectivity, slows down, or times out
                       |
                       v
         Verify DNS/IP/route/port
                       |
                       v
     Collect kernel logs + T0/T1 counters
     (exact boot/namespace/interface/flow)
                       |
                       v
         Link or driver errors present?
         | Yes → PHY/NIC/driver & switch
         | No/Unclear
         v
      Softnet/CPU/RX ring drops rising?
         | Yes → NAPI/IRQ/packet rate/backlog
         | No/Unclear
         v
       IP/conntrack/firewall drops?
         | Yes → state/routing/policy/NAT
         | No/Unclear
         v
     TCP listen/retrans/window or UDP
     RcvbufErrors/socket queue abnormal?
         | Yes → transport/socket/app receive path
         | No/Unclear
         v
        TX qdisc/shaper/driver drops?
         | Yes → egress class/rate/driver
         | No/Unclear
         v
      Correlate two-sided captures plus
      TLS/HTTP/gRPC/proxy/app logs
                       |
                       v
      Falsifiable root-cause hypothesis
      + evidence + caveats + rollback
~~~

### 17.1. Eight Field Steps

**Step 1 — Lock down symptom.** Record client IP, server, DNS/hostname, TCP/UDP port, verbatim app error, and timestamp with timezone. Separate "TCP connect timeout," "TLS alert," and "HTTP 504" before reading counters.

**Step 2 — Pin down scope.** Which host/VM/container/pod/node actually handles the flow? Is `eth0` physical, `veth`, or tunnel? Which `ip route get` and network namespace apply?

**Step 3 — Collect read-only baseline.** Windowed kernel journal, `ip -s -s link`, `ethtool -S`, `tc -s`, `nstat -az`, and `ss`. Record kernel/driver versions, boot ID, and tool availability.

**Step 4 — Compute controlled deltas.** Compare T0/T1 for identical counters without resets over the exact window; check rx/tx errors/drops, NIC queues, softnet, and TCP/UDP stats. Never cite lifetime cumulative counts for a live incident.

**Step 5 — Isolate the drop boundary.** Based on logs/counters, place two authorized captures across the suspected segment (host→gateway, gateway→peer, pod→node); verify both directions and NAT/tunnels.

**Step 6 — Map back to socket/app.** Inspect TCP `ss -tin`, listen backlogs, UDP `skmem`, gRPC/HTTP/proxy logs, CPU/workers, and namespaces. A TCP retransmission alone does not prove an app bug.

**Step 7 — Form competing hypotheses.** E.g., RX ring overflow vs. UDP socket overflow; conntrack vs. backend listen queue; WAN PMTU vs. local retransmissions; qdisc drops vs. app bottleneck. Design a **falsifiable** check for each.

**Step 8 — Report and apply minimal change.** Document positive evidence, unknowns, owner, change control, and rollback; re-verify under matching workload/time/metrics after changing a single variable. Never change kernel sysctls, ring sizes, or app timeouts all at once.

## 18. Twelve Diagnostic Scenarios with Solutions

### Scenario A — Link Flap Causes TCP Resets Followed by Recovery

**Hypothetical context:** Around 10:02 many TCP connections to a host time out simultaneously; seconds later most reconnect. Server NIC is `ens192`.

**Evidence:** `journalctl -k` shows `Link is Down` then `Link is Up` at 10:02, peer switch logs match, `ethtool -S` shows PHY/FCS or link event counter changes. Client capture shows a matching timeout gap.

**Assessment:** **Physical-hop link state/PHY/driver issue** is well supported, though cabling vs. switch port vs. transceiver remains open. Inspect cabling, switch telemetry, and maintenance history; never mask link flaps by raising TCP timeouts.

### Scenario B — NETDEV WATCHDOG on TX Queue, Not DNS

**Context:** A VM host sends heavy TCP backups, then outbound traffic freezes. Some DNS lookups also time out because the entire path stalls.

**Evidence:** Kernel logs `NETDEV WATCHDOG: ... transmit queue ... timed out` in that window; driver `tx_timeout_count` rises, TX bytes plateau, interface driver resets; DNS resolver and remote API still work from other hosts.

**Assessment:** **TX driver/NIC queue path** is strongly suspect. Check NIC driver/firmware versions, hypervisor, CPU/interrupt/queue stats, and vendor errata; do not blame DNS servers merely because apps report resolution failures during a host TX stall.

### Scenario C — RX CRC Rises, Yet the API Uses Another Interface

**Context:** `eth0` shows `rx_crc_errors` rising hourly. The investigated API routes over `wg0` with outer peer on `ens192`.

**Evidence:** `ip route get`/flow tracing shows API traffic uses `ens192`; CRC errors hit `eth0` on a separate storage VLAN, mismatching flow and time. `ens192` counters look clean.

**Assessment:** `eth0` CRCs are a real issue for its owner, yet **causally unrelated** to the API timeout. Do not fix the wrong NIC; continue checking VPN, routing, TCP/TLS, and backend.

### Scenario D — Softnet Drops Rise During Packet-Rate Burst

**Context:** UDP ingest on a node drops data during traffic spikes; NIC `rx_crc_errors` stays zero.

**Evidence:** `/proc/net/softnet_stat` `dropped`/`time_squeeze` climb sharply on specific CPUs over time; `%soft` CPU is high, per-queue RX packet rate rises, while app socket stats don't explain all drops.

**Assessment:** **NAPI/softirq/receive-processing pressure** is supported by evidence. Inspect per-CPU mappings, IRQ/RSS, NIC rings, and cross-layer captures/counters; do not blame PHY or edit IRQ affinity before measuring.

### Scenario E — UDP RcvbufErrors Rather Than ISP Policer

**Context:** A DNS-like UDP service receives heavy datagrams; clients time out while NIC RX errors stay flat.

**Evidence:** `UdpInErrors` and `UdpRcvbufErrors` climb in the receiver's namespace, socket `skmem`/`Recv-Q` saturates, and app CPU/event loop is busy; NIC capture shows most datagrams arriving at the server.

**Assessment:** **Receive socket buffer/consumer backlog** is the leading direction. Inspect app read rates, batching, CPU, and queues first; never add `UdpInErrors + UdpRcvbufErrors` as WAN loss.

### Scenario F — Listen Queue Overflow Under App Overload

**Context:** HTTPS service is `LISTEN` on 443, yet client connects time out at peak load.

**Evidence:** `TcpExtListenOverflows`/`ListenDrops` climb during peak hours, `ss -lnt` accept queue stays high, worker CPU/queues rise, while firewall/NIC logs stay quiet. Kernel may log `Possible SYN flooding`.

**Assessment:** **Listen/accept pressure** is a strong hypothesis with no proof of attack. Check worker accept loops, backlog behavior, and capacity; never bump backlog/sysctls and declare root cause solved.

### Scenario G — Conntrack Table Full on NAT Gateway

**Context:** Pods sending DNS/HTTPS through a NAT gateway experience erratic timeouts; backend stays online for other sites.

**Evidence:** Gateway kernel logs `nf_conntrack: table full, dropping packet`, count hugs max, conntrack drops/`insert_failed` climb; local Pod NIC has zero CRCs. New connections suffer more than established ones.

**Assessment:** **Gateway conntrack capacity** is supported. Review flow churn/timeouts/owner policy and blast radius; never blindly switch DNS servers or raise `nf_conntrack_max` without reviewing memory, NAT, and traffic sources.

### Scenario H — TCP Retransmissions Rise with Zero Local NIC Errors

**Context:** Users report slow VPN file transfers; server `TcpRetransSegs` and flow `ss -tin` retransmissions climb.

**Evidence:** Local NIC CRC/drops are zero; two-sided captures show data segments leaving the tunnel sender without reaching the receiver; ICMPv4 Frag Needed/IPv6 PTB may be filtered on the return path.

**Assessment:** **Remote path/MTU/firewall/congestion** remains suspect—zero local NIC errors never prove the end-to-end path is clean. Check outer/inner MTU, PMTUD, return paths, and TCP SEQ/ACK rather than immediately blaming "ISP drop."

### Scenario I — Qdisc Shaping Overlimits Rise Without Drops

**Context:** A service caps uploads near ~25 Mb/s; `tc -s qdisc` shows `rate 25Mbit`, rising `overlimits`, and nearly zero drops.

**Evidence:** Qdisc sits on the exact egress interface, sent bytes delta ~25 Mb/s, qdisc configured at 25 Mbit/s, and backlog/overlimits climb under load. CPU/NIC aren't saturated.

**Assessment:** **Local shaping cap** is strongly supported; `overlimits` does not equal dropped packets. Check owner/business policy before changing anything; never blame ISP throttling when a local shaper enforces the cap.

### Scenario J — Clean Host Counters, Yet HTTP 502 from Upstream

**Context:** HTTPS client receives 502. Linux proxy NIC RX/TX errors/drops look clean, `client→proxy` TCP is established, and TLS records exchange normally.

**Evidence:** Proxy upstream logs record `connection refused` to backend `203.0.113.20:8443`; backend isn't listening on the expected port post-rollout. Proxy shows zero `ListenOverflows`.

**Assessment:** Fault lies in **upstream listener/config** and proxy leg, not kernel drops on the client leg. Check endpoint logs at that hop and verify backend `LISTEN` sockets rather than tuning NICs for a 502.

### Scenario K — Node Has rx_dropped, Yet Receiver Pod Is Unaffected

**Context:** `ip -s link` on a Kubernetes node shows large `rx_dropped` while a gRPC Pod hits `deadline exceeded`; operators link the two.

**Evidence:** Node `ens192` drops accumulated days ago and stayed flat during the incident. Pod CPU and app queues spiked right at incident time; Pod `ss -tin` shows workload-related `Recv-Q`/`Send-Q`.

**Assessment:** **No time correlation** between stale node counters and the failing Pod. Pivot to worker/HTTP2/gRPC flow control and Pod-namespace metrics, while tracking node drops separately via fresh deltas.

### Scenario L — Capture Shows "Bad TCP Checksum" Due to Offload

**Context:** Wireshark on the host flags many bad TCP checksums; customers suspect wire corruption causing API failures.

**Evidence:** NIC uses checksum offload/TSO, capturing packets before checksum completion; server-side capture shows valid checksums, and NIC RX CRC/FCS counters stay flat.

**Assessment:** Likely a **capture/offload artifact**, not on-wire data corruption. Compare `ethtool -k`, remote captures, and kernel counters; never disable production offload just to change Wireshark highlighting.

## 19. Common Pitfalls When Reading Kernel Logs and Counters

1. **Treating cumulative counters as fresh errors.** Take T0/T1 deltas in the exact window.
2. **Treating `dmesg` and `journalctl -k` as independent proof.** They often surface the same kernel events.
3. **Checking only `-p err` and claiming zero link flaps.** Link state logs are often `info`/`warning`.
4. **Assuming no log means no drop.** `printk` ratelimits/retention/normal drops often omit logs.
5. **Equating `RX dropped` with physical CRC faults.** Driver/kernel semantics cover drops across multiple stages.
6. **Blaming one router from `TcpRetransSegs`.** It aggregates TCP stack retransmissions across flows.
7. **Summing `UdpInErrors` and `UdpRcvbufErrors` as total loss.** Counters often overlap.
8. **Summing NIC, softnet, qdisc, and socket drops.** Different scopes, layers, and accounting.
9. **Ruling out softirq pressure from low average CPU.** One RX/NAPI core may be pegged.
10. **Equating `tc overlimits` with packet drops.** Usually reflects shaper rate/token pacing.
11. **Confusing `LISTEN` `Recv-Q`/`Send-Q` with `ESTAB`.** Semantics depend on state.
12. **Reading host `/proc/net/snmp` as per-Pod UDP stats.** Namespace scope differs.
13. **Not knowing if `eth0` is `veth` or physical NIC.** Interface name does not define layer.
14. **Matching `tcp.stream == N` across PCAPs as a global ID.** Stream indices are file-local.
15. **Calling PCAP bad checksums wire corruption.** Offloads/capture hooks create artifacts.
16. **Treating `nf_conntrack_count` near max as proof of full-table drops.** Require logs/drop deltas.
17. **Seeing `Possible SYN flooding` and declaring an attack.** Legitimate overload can trigger it.
18. **Using `ss -s` as service throughput.** It summarizes all socket states in the namespace.
19. **Equating TCP `ESTAB` with HTTP/gRPC success.** Transport state ≠ app outcome.
20. **Changing sysctls, ring sizes, qdiscs, and timeouts together.** Destroys attribution and risks side effects.
21. **Ignoring NAT/VRF/policy routing/IPv6.** Flows may traverse unexpected paths.
22. **Omitting boot IDs/timezones/clock skew.** Misaligns events across hosts.
23. **Assuming absence in PCAP means the client never sent.** Narrow filters, drops, namespaces, or encapsulation hide packets.
24. **Sharing unredacted journal/`ss`/PCAP dumps.** Exposes topology, process names, IPs, secrets, and user data.

## 20. Verifiable Incident Report Template

~~~text
Incident ID / symptom / user & service impact: ...
Date/time/UTC offset, T0/T1 window, clock uncertainty: ...
Host/node, kernel, boot ID, NIC driver/firmware: ...
Namespace/container/pod, network path, and routing context: ...
IP/port/protocol/source/destination, direction, NAT/VPN: ...
Interface names and roles (physical/veth/tunnel): ...
Verbatim application/HTTP/gRPC/TLS error: ...

Kernel log source (journalctl/dmesg) and query/window: ...
Kernel event timestamps + full messages/context: ...
Link speed/duplex/UP state, driver errors/resets: ...
ip link RX/TX bytes/packets/errors/dropped T0→T1: ...
ethtool -S driver-specific counters T0→T1: ...
softnet_stat per-CPU processed/drop/time_squeeze deltas: ...
qdisc/class counters, drop/backlog/overlimits deltas: ...
/proc/net/snmp/netstat/nstat TCP/UDP/IP deltas: ...
Conntrack count/max/drops and matching flow scope: ...

ss TCP states, Recv-Q/Send-Q, RTT/cwnd/retrans/pmtu: ...
ss UDP socket memory/drops/listeners: ...
TCP ListenOverflows/ListenDrops/Syncookies counters: ...
App worker/CPU/DB/proxy/request ID logs: ...
Capture points, filters, snaplen, pcap collector drops: ...
TCP sequence/ACK, ICMP PTB, DNS, TLS/HTTP findings: ...
Exact method used to align two captures and clocks: ...

Positive evidence for hypothesis A: ...
Contradictory evidence / hypothesis B: ...
Missing permissions/telemetry/uncertainty: ...
Minimum safe next test with owner and thresholds: ...
Change approval, rollback, post-change validation plan: ...
~~~

### 20.1. Separating Observation from Inference in Conclusions

| Level | Good Phrasing | Avoid Writing |
| --- | --- | --- |
| Observation | "`UdpRcvbufErrors` +880 over 60 seconds in receiver namespace." | "ISP dropped 880 packets." |
| Correlation | "UDP socket drops rose during the exact window worker CPU spiked." | "CPU is definitely the sole root cause." |
| Hypothesis | "Socket buffer/consumer failing to drain is the top suspect." | "Raising `rmem` will definitely fix it." |
| Control | "NIC CRC stayed 0; path/ICMP metrics insufficient to clear remote loss." | "NIC errors=0 so the network is 100% healthy." |
| Verification | "After approved app worker fix, identical test drops fell to 0." | "Fixed because we restarted the server." |

Separate **observed**, **evidence-supported**, **insufficient evidence**, and **verified post-change**. Good Linux diagnostics does not demand every counter be zero; it demands matching specific symptoms to exact data sources.

### 20.2. Safety, Privileges, and Operational Boundaries

`journalctl`, `ip -s`, `ethtool -S`, `tc -s`, `nstat`, and `ss` are **read-only** as illustrated. Some require root/network-namespace access; request official privileges rather than altering capabilities or security policies. Never run mutating commands like `sysctl -w`, `ethtool -G/-K/-L`, `tc qdisc replace`, firewall edits, or heavy kernel debug tracing on production just to "test."

Packet captures and socket/process metadata expose internal IPs, hostnames, tokens/headers, TLS SNI, user identities, and container names. Limit scope/count/snaplen, redact sensitive fields, and share strictly under retention and incident policies.

## 21. Self-Check Questions

**Q1.** Are `journalctl -k` and `dmesg` two independent sources for confirming kernel events?

**A:** Not usually. They often pull the same kernel messages from the journal/ring buffer, differing in retention, formatting, and access. Use driver counters or switch logs for independent corroboration.

**Q2.** Does `RX dropped = 10000` prove 10,000 packets dropped during the incident?

**A:** No. It is normally cumulative; compute T0/T1 deltas on the exact interface/namespace and check resets and driver semantics.

**Q3.** `rx_crc_errors` rising alongside link flaps points to which layer?

**A:** Receive frame/PHY/L2 or related driver reporting; check switch port, cable/transceiver, and the live interface on the flow's path.

**Q4.** Does zero NIC RX errors rule out UDP receive buffer drops?

**A:** No. UDP drops can happen past the NIC in the network stack/socket; inspect `UdpRcvbufErrors` and `ss -u -a -m`.

**Q5.** Does rising `TcpRetransSegs` identify which WAN router dropped packets?

**A:** No. It is a local stack-wide TCP retransmission counter; gather per-flow `TCP_INFO`, two-point captures, and route/PMTUD evidence.

**Q6.** Do `UdpInErrors +1200` and `UdpRcvbufErrors +1100` mean 2,300 datagrams were lost?

**A:** No. Counters often overlap; never add them without verifying kernel accounting rules.

**Q7.** Does rising `TcpExtListenOverflows` prove a SYN flood attack?

**A:** No. Accept backlog/worker overload, legitimate bursts, or SYN backlog limits can cause it; inspect SYN/accept logs, queue snapshots, and traffic profiles.

**Q8.** How do `ss -lnt` `LISTEN` `Recv-Q`/`Send-Q` differ from `ss -tin` `ESTAB`?

**A:** `LISTEN` reports connections awaiting `accept()` and effective backlog cap; `ESTAB` reports queued/unread or unacknowledged bytes per socket semantics. Never read them identically.

**Q9.** `tc -s qdisc` shows `overlimits +3000`—were 3,000 packets dropped?

**A:** No. In shaping qdiscs, overlimit counts rate/token pacing delays; inspect `dropped`, queue/sent stats, and qdisc semantics.

**Q10.** Which layer in the diagram does `NETDEV WATCHDOG` relate to?

**A:** Typically TX driver/NIC transmit queue stalling past its watchdog timeout; inspect driver resets, TX queue/NIC/switch telemetry, and kernel version.

**Q11.** Does `/proc/net/softnet_stat` keep identical columns and meanings across all kernels?

**A:** No. Column count and layout depend on kernel version; the first three commonly cover processed, dropped, and `time_squeeze`, yet always verify against kernel source/version before parsing.

**Q12.** `softnet dropped` climbs while NIC CRC stays 0—where should you investigate?

**A:** CPU softirq/NAPI/network backlog pressure, per-CPU packet rate, RSS/IRQ affinity, and receive path—not cabling.

**Q13.** Is `nf_conntrack_count` near `nf_conntrack_max` enough to prove full-table drops?

**A:** Not yet. Require matching kernel logs or `drop`/`insert_failed` deltas in that window on the exact gateway/namespace, plus flow attempts and NAT scope.

**Q14.** A UDP app misses datagrams even though sender `sendto()` succeeded—is that a paradox?

**A:** No. UDP `sendto()` success does not guarantee delivery; datagrams can drop in NIC, network, firewall, softnet, UDP socket receive buffers, or the app.

**Q15.** Does host `/proc/net/snmp` always reflect a specific Pod under investigation?

**A:** Not by default. Confirm network namespace/statistic scope and collect inside the matching namespace or telemetry source.

**Q16.** Why doesn't a large node `rx_dropped` prove Pod X was impacted?

**A:** Cumulative drops may belong to earlier times, other flows/tenants, or other interfaces. Require incident-window deltas, Pod/`veth` mapping, and app/transport evidence.

**Q17.** Does a TCP `ESTAB` socket guarantee TLS and HTTP succeeded?

**A:** No. `ESTAB` confirms kernel TCP state only; TLS cert/auth and HTTP/gRPC status must be verified at upper layers.

**Q18.** `ss -tin` shows `rtt` and `cwnd` for a flow—does that measure ISP capacity?

**A:** Not directly. Those are socket/transport metrics; path capacity requires rate/policy info, interface throughput, and dedicated measurements.

**Q19.** Why can a host PCAP report bad TCP checksums when wire packets are valid?

**A:** Checksum offload lets the NIC compute checksums after the capture tap; verify `ethtool -k` and capture/counters elsewhere.

**Q20.** If a packet is absent from a PCAP, does that prove the client didn't send it?

**A:** No. Wrong capture point/filter, tunnels/NAT, SPAN/kernel capture drops, time window, or pre-tap drops can hide it.

**Q21.** TCP retransmissions rise while local NIC errors=0—can the network still be at fault?

**A:** Yes. Loss/MTU/congestion at remote hops or on the ACK return path can occur; use two-point captures, ICMP PTB, and flow states.

**Q22.** What can fill a UDP socket `skmem` receive queue?

**A:** Slow app read rates, blocked CPU/event loop/workers, packet bursts, insufficient buffering, or multiple senders; check receiver CPU/queues and incoming rates.

**Q23.** Why never add NIC dropped + softnet dropped + UDP socket dropped?

**A:** Different layers, scopes, accounting, and potentially overlapping populations; mechanical addition does not yield unique end-to-end dropped packets.

**Q24.** What minimum info correlates a kernel log with a failing socket?

**A:** Host/kernel boot, timezone/time window, network namespace, interface/queue, protocol and 5-tuple, direction, T0/T1 counter deltas, log/app event IDs, and clock offset.

**Q25.** When does a `Possible SYN flooding` log prove an attack?

**A:** One log line is never enough; verify traffic patterns, source distribution, SYN/ACK/accept behavior, listen counters, security signals, and legitimate load comparison.

**Q26.** Are `ip -s link` and `/sys/class/net/.../statistics` independent sources?

**A:** Usually not: they often read from the same `net_device` statistics. Use both for convenience/formatting, not as independent verification.

**Q27.** What should you do when T1 counter is smaller than T0?

**A:** Check reboots, driver resets, interface recreations, counter wraps, and namespace changes; never compute negative deltas or arbitrary `abs()`. Establish a fresh baseline.

**Q28.** How do `ss -u -a -m` and `netstat -su` differ in scope?

**A:** `ss` inspects individual sockets and memory/queue metrics; `netstat -su` aggregates UDP protocol counters across the tool/namespace scope.

**Q29.** HTTP `502` occurs while `client→proxy` TCP looks clean—what should you measure?

**A:** Proxy upstream logs/request IDs, backend listeners/health, `proxy→backend` connections, and app errors—rather than blaming local NICs.

**Q30.** What can a proposal to raise `net.core.rmem_max` overlook?

**A:** Slow socket consumers, CPU bottlenecks, packet rates, flow control, and memory costs; measure first and get owner approval/rollback.

## 22. Verified Integrated Exercises

Practice in an **authorized lab** or with anonymized logs/counters. Never launch packet floods, SYN floods, or excess UDP bursts; never edit sysctls, qdiscs, or drivers on production.

### Exercise A — From Snapshots to Deltas

An instructor supplies two snapshots of `ip -s link`, `ethtool -S`, and `nstat -az` at 10:00 and 10:01 on the same host. Compute deltas for RX/TX bytes, drops/errors, TCP retrans, and UDP receive-buffer errors. Label **units and scope** for each counter; flag ratios with uncertain denominators. If counters drop after a driver reset, explain why the two epochs must be separated.

### Exercise B — Distinguishing NIC, Softnet, and UDP Sockets

Analyze three hypothetical scenarios:

1. `rx_crc_errors` and link flaps rise.
2. `softnet_stat dropped` rises while NIC CRC stays flat.
3. `UdpRcvbufErrors` rises alongside high receiver socket queues and CPU.

For each, name the suspected **packet-processing stage**, an independent corroborating source, and one competing hypothesis. Do not lump all three into "network error."

### Exercise C — Listen Backlog vs. Conntrack

An API host reports client connect timeouts. Lab data includes `TcpExtListenOverflows`, `ListenDrops`, `nf_conntrack_count/max`, `journalctl -k`, `ss -lnt`, and app accept logs. Form two hypotheses:

- **H1:** Accept backlog/application worker overload.
- **H2:** Gateway NAT conntrack table full.

Design one measurement **on the exact host/gateway** and one outcome that falsifies each hypothesis. Never bump backlogs or `nf_conntrack_max` from a single counter.

### Exercise D — Separating DNS/TLS/HTTP from Transport

A client reports "cannot reach API": DNS returned valid A/AAAA, TCP SYN/SYN-ACK completed, TLS handshake exchanged records, yet the proxy returns 502. Cross-check `ss -tin`, NIC counters, kernel logs, and proxy/backend logs to separate:

- TCP/PMTU/retransmission path issue;
- TLS certificate/mTLS handshake issue;
- Proxy upstream/backend listener issue.

State only what the supplied data proves; never infer HTTP statuses from encrypted TLS PCAP payloads.

### Exercise E — Reading the Same Flow on Pod and Node

Use the `pod veth → host eBPF/CNI → VXLAN/underlay NIC` model. Collect `ip -s link` and TCP/UDP counters **in both namespaces** over a short window. Explain why bytes/packets differ under encapsulation and offloads, and why node `RX dropped` does not automatically belong to one Pod.

### Exercise F — Root Cause Report and Post-Change Test

Write a report following Section 20. Include **one evidence-backed hypothesis**, **one competing hypothesis**, **missing facts**, **a bounded test**, owner/approval/rollback, and verification metrics. If gateway counters are missing and block confirmation, document the blocker explicitly instead of marking "root cause confirmed."

**Passing criteria:** The learner clearly distinguishes **kernel log events**, **interface/driver error counters**, **aggregate IP/TCP/UDP counters**, **per-socket state**, **qdisc/softnet**, and **packet/application metrics**; aligns them by **exact timestamp, namespace, and direction**; avoids mis-adding counters; and avoids tuning that destroys diagnostic isolation.
