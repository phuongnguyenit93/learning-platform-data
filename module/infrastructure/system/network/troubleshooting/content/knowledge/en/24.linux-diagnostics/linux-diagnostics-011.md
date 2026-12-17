# Capturing Configuration and Counters Before and After a Controlled Test

A Linux application intermittently loses connectivity. An engineer runs `ip -s link` at 10:30, sees `rx_dropped=128947`, and concludes "the NIC just dropped nearly 129,000 packets." In reality, that counter can be **cumulative since the interface was created**, shaped by unrelated background traffic, revealing nothing about packets lost during the app outage at 10:05. In another case, an operator compares before-and-after snapshots yet accidentally captures them in **two different network namespaces**, producing an imaginary delta. These are classic errors when diagnosing networks with one command and one isolated number.

This lesson belongs to the **Linux Diagnostics** chapter of the **NETWORK_TROUBLESHOOTING** module, aiming to establish a verifiable measurement workflow: define symptoms and scope, capture **network configuration alongside counters beforehand**, execute **one small controlled test**, re-capture **the exact same data sources afterward**, compute deltas, and correlate with packets/app logs to isolate faults across DNS, IP, routing, TCP/TLS, and HTTP. This is not a guide for "fixing things by flushing, restarting, or disabling firewalls."

> **Safety principles:** All IPs (`192.0.2.10`, `198.51.100.20`, `203.0.113.10`, `2001:db8::/32`) and hostnames (`api.demo.example`) below are strictly documentation placeholders. Never send probes to them as real Internet endpoints. Observation commands are read-only with respect to network config; **saving evidence still writes files** that can expose internal IPs, routes, DNS, process IDs, tenant/network namespaces, hostnames, and security metadata. Store outputs only in authorized directories with tight permissions, enforce retention policies, and never publish raw logs/PCAPs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why you must capture **configuration state and counters together** before and after a test rather than reading a single isolated number.
2. Design a test with a **falsifiable hypothesis, fixed variables, controlled variables, endpoint, protocol, load, duration, timestamps, stop criteria**, and baseline.
3. Collect Linux IP/link/route/rule/DNS state, kernel protocol stats, NIC/driver/qdisc counters, conntrack, and firewall counters from the exact network namespace and interface.
4. Distinguish **cumulative counters**, **gauges/snapshots**, **event logs**, **sampled rates**, and **packet/application evidence**.
5. Compute **deltas and rates** only when counters share the exact identity, epoch, and valid elapsed duration; detect resets, wraps, interface swaps, and restarts/namespace mismatches.
6. Use a bounded shell script to generate UTF-8 snapshot pairs recording UTC timestamps, monotonic uptime, metadata, per-source exit codes, and file protections without altering network settings.
7. Correlate `ping`, `curl`, lab UDP probes, TCP handshakes, and packet captures with rising counters without equating ICMP loss, `rx_dropped`, and HTTP errors.
8. Pinpoint the last boundary where packets were observed and the next boundary where they were absent, documenting evidence limits and post-fix verification criteria.

## 2. Why Do You Need Two Contextual Snapshots?

A counter at time \(t\) generally gives a **cumulative total up to \(t\)**. What matters during troubleshooting is **the increment occurring during the test window**. Capturing configuration at the same time also confirms the test traversed the expected **interface, route, policy, and configuration revision**.

| Data Type | Question It Answers | Examples | Comparison Caveat |
| --- | --- | --- | --- |
| **Configuration** | How is the system currently configured? | Addresses, routes, rules, MTU, DNS, qdiscs, nftables | Can change mid-test; not a counter |
| **Cumulative counter** | How many events since the counter source was created/reset? | `rx_packets`, `tx_dropped`, `TcpRetransSegs` | Subtract only within matching identity/epoch |
| **Gauge/current state** | What is the count at this exact instant? | `ESTAB` sockets, conntrack count, CPU load, queue backlog | Never subtract gauges and call the result dropped packets |
| **Event log** | Which events were recorded over a time range? | DAD fail, link flap, firewall drop, TCP timeout | Subject to sampling, rate limits, and omissions |
| **Packet evidence** | Which packets actually crossed the capture point? | SYN, ACK, UDP datagram, ICMP PTB | Capture drops or filters can hide packets |
| **App metric** | How far did the user request get? | HTTP status, gRPC status, latency, lost/late RTP | App failures are not automatically network faults |

Example measurement sequence:

```text
10:00:00.000Z   baseline config + counters, interface eth0 ifindex 2
10:00:02.000Z   start one authorized GET /health
10:00:02.210Z   client receives HTTPS response, code=200
10:00:03.000Z   after config + counters, same interface/namespace
```

If `TcpRetransSegs` climbs by **3** in that window, we know the kernel incremented that aggregate counter by **3 events per kernel definition**. We cannot yet claim all 3 retransmissions belonged to `GET /health`, because background TCP flows may share the host. Attributing them to `GET` requires socket identity, per-flow TCP info, or packet captures/traces.

## 3. Six Axes to Hold Steady

| Axis | Values to Record Before Testing | Risk If Altered |
| --- | --- | --- |
| **Target entity** | Host/VM/container ID, network namespace, boot ID | Measuring two different network stacks |
| **Interface** | `ifname`, `ifindex`, VLAN/VRF, route/source IP | Reading another NIC's counters |
| **Destination & protocol** | Real peer IP, DNS name, TCP/UDP/ICMP, IPv4/IPv6, port | Different path or QoS handling |
| **Load & payload** | GET/HEAD semantics, byte size, packet rate, duration, DSCP | Inducing congestion or changing test behavior |
| **Time** | UTC timestamp, monotonic elapsed, timezone, clock sync | Wrong delta rates or misaligned logs |
| **Permissions & state** | Privileges, available tools, configuration revision | Missing metric sources or accidental policy edits |

**Lock the experiment:** vary **only one intentional variable** during control comparisons (e.g., identical GET over Wi-Fi vs. Ethernet when paths align), while logging enough context to spot unintended shifts. Restarting NetworkManager, changing a route, and swapping DNS during one test makes attribution impossible.

### 3.1. Defining a Falsifiable Hypothesis

Example:

> "During the 30 seconds surrounding a request timeout, on `eth0` in the root network namespace, `tx_dropped` or qdisc drops will rise when the client sends its request; simultaneously, client PCAP will show SYN leaving while server ingress capture sees no SYN. If these indicators do not appear in that window, the client-side egress drop hypothesis must be revisited."

A strong hypothesis specifies **which result forces you to pivot**, instead of vaguely stating "the network seems slow."

### 3.2. When to Stop Testing?

Define upfront: max probe count, duration, max bitrate/packet size, authorized endpoints, schedule, timeouts, and abort thresholds if CPU/queue/network load exceeds operational caps. Never loop `curl`/`iperf3` endlessly, and never send side-effecting `POST`/`PUT` requests just to watch counters increment.

## 4. Counters Are Not Instantaneous Rates

### 4.1. Computing Deltas When Valid

Given the same cumulative counter, interface, namespace, boot, and driver epoch:

\[
\Delta C = C_{\text{after}}-C_{\text{before}}.
\]

Hypothetical example:

```text
Before (10:00:00Z): eth0 tx_packets=1,200,000; tx_dropped=14
After  (10:00:10Z): eth0 tx_packets=1,201,500; tx_dropped=17
Elapsed: 10 s

Delta tx_packets = 1,500
Delta tx_dropped = 3
Rate tx_packets = 150 packets/s (average)
```

Do not automatically claim a \(3/1500\) packet loss percentage if `tx_packets`/`tx_dropped` semantics differ across NIC/qdisc layers, flows are heterogeneous, or drops happened at another layer. State simply **3 `tx_dropped` events per that counter over 10 seconds**; computing end-to-end loss requires **unique packets sent and received** on the same flow.

### 4.2. Rate = Delta / Elapsed Using Monotonic Time, Not Adjusted Wall Clock

\[
\text{rate}=\frac{\Delta C}{t_{\text{after}}-t_{\text{before}}}.
\]

If an NTP step or manual clock adjustment shifts system time backward, `date -u` afterward could precede `before` even though elapsed time passed. Use monotonic uptime from `/proc/uptime` or a monotonic clock for interval math; keep UTC timestamps for **log alignment**. Scripts reading `/proc/uptime` must still check `boot_id` so two separate boots are never subtracted.

### 4.3. Decreasing Counters Do Not Mean "Recovered Lost Packets"

If `C_after < C_before`, check in order:

- Host **reboot** or network namespace/container recreation.
- Interface **deleted/recreated**, renamed, `ifindex` changed, device reset, or driver reloaded.
- Counter tool displaying its own cached delta or switching scope/CPU.
- 32-bit counter **wrap-around** (add modulus only after verifying counter width and absence of resets).
- Manual **counter clear** by a tool or policy; this measurement workflow must never clear counters.
- Polling out-of-sync sources or adjusted aggregate metrics.

**Safety rule:** if the same counter epoch cannot be verified, mark `delta=INVALID/UNKNOWN` and start a fresh measurement. **Never take `abs()` of a negative difference**, and never blindly assume a 2³² wrap.

## 5. Identifying the Exact Network Namespace, Interface, and Boot

Linux hosts can run many network namespaces: root namespace, containers/pods, VRFs, or VPN/service namespaces. Each owns distinct interfaces, routes, firewall/conntrack tables, and counters. `eth0` in a container **is not the same object** as `eth0` on the root host.

### 5.1. Basic Context Commands

```bash
# Host/boot identity: may be sensitive, keep internal
uname -a
cat /proc/sys/kernel/random/boot_id
cat /proc/uptime
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'

# Current network namespace and interface list
readlink /proc/self/ns/net
ip -br link
ip -d link show
ip -j link show

# Addresses, routes, and policy routing in exact namespace
ip -j addr show
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
```

`readlink /proc/self/ns/net` gives the namespace inode of **the process running the command**; it is not invariant across restarts. `ifindex` identifies the interface within that namespace, though an index can be **reused** after interface recreation over long uptimes. Record timestamps, link kind/peer, `boot_id`, and deployment metadata.

### 5.2. Why Host Snapshots Do Not Replace Pod Snapshots

```mermaid
flowchart LR
    P["Process in container netns<br/>eth0 (veth)"] --> V["Host veth peer"]
    V --> B["Linux bridge / CNI / eBPF"]
    B --> H["Host physical NIC enp1s0"]
    H --> N["Upstream network"]
```

A Pod can see `eth0` UDP socket drops or missing routes while host NIC `enp1s0` looks clean. Meanwhile, the host enforces conntrack/eBPF policies across `veth`/bridges that physical NIC counters miss. Entering another namespace requires **explicit authorization** and recording exact identities; never `nsenter` into other Pods or read secrets just because you hold host root.

### 5.3. Route Lookup Is State, Not Packet Delivery

```bash
# Simulates route lookup only; sends no packets to documentation IPs
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8::20

# If VRFs are present, inspect interfaces/rules in matching context
ip -d link show type vrf
```

`ip route get` reports the routing/source/interface decision at that moment for supplied arguments. It **does not prove** firewalls/NAT permit traffic, return paths work, TLS succeeds, or the endpoint received packets. If the app uses `SO_BINDTODEVICE`, another namespace, VRF, or explicit source binding, a host-shell lookup can differ from the app.

## 6. Configuration Groups to Save Before and After

### 6.1. Network Layer and DNS

```bash
# IPv4/IPv6 addresses, lifetimes, routes, rules, link properties
ip -j addr show
ip -4 route show table all
ip -6 route show table all
ip -4 rule show
ip -6 rule show
ip -d link show

# DNS resolver if systemd-resolved is active
resolvectl status

# NetworkManager if present; read-only
nmcli -f GENERAL,IP4,IP6 device show

# Select read-only kernel IPv4/IPv6 knobs
sysctl net.ipv4.ip_forward
sysctl net.ipv4.tcp_mtu_probing
sysctl net.ipv6.conf.all.forwarding
```

`resolvectl` or `nmcli` may not be installed; "command not found" is not proof DNS is broken. If the app uses its own resolver, HTTP proxy, or custom manager, OS settings may differ from the app's resolver path. `nmcli` outputs internal fields; collect purposefully and never dump raw output externally.

### 6.2. Firewall, NAT, Qdisc, and Offload

```bash
# Nftables ruleset: read-only, DO NOT reset/flush counters
sudo nft -a list ruleset

# Iptables compatibility layer if used; read-only
sudo iptables -t filter -L -n -v -x
sudo iptables -t nat -L -n -v -x

# Qdisc, class counters, and per-interface queue stats
tc -s qdisc show dev eth0
tc -s class show dev eth0

# NIC settings/driver capabilities without modifying
ethtool eth0
ethtool -k eth0
ethtool -i eth0
```

Depending on kernel/distro, dataplanes may use **nftables, iptables-legacy, bridges, TC/eBPF/XDP, CNI, or cloud firewalls**; never assume one command captures all active policy. `nft list ruleset` prints counters only on rules configured with `counter`; it does not invent counters elsewhere. **Never run `nft reset counters`, `iptables -Z`, `conntrack -F`, or `tc qdisc change` to "zero the baseline."** Two snapshots are all you need.

### 6.3. Detecting Unintended Configuration Drift Mid-Window

Compare before/after outputs to catch whether:

- Source IP/prefix, default route, rule priorities, or VRF/interface changed.
- MTU, offload flags, qdisc/classifier policies, or firewall rules changed.
- DNS servers/search domains, resolver link bindings, or network manager configs changed.
- Link carrier bounced, interfaces renamed/recreated, or drivers reinitialized.
- Conntrack/service restarted or a rollout deployed.

If config changed **outside your controlled variable**, retain the measurements yet flag it as a **confounded experiment**; never blame the test request alone for counter/latency shifts.

## 7. Counter Groups: Device, Kernel, and Application

| Source | Read Command / Path | Units / Scope | Pitfall |
| --- | --- | --- | --- |
| Netdev stats | `ip -s -j link show dev eth0` | Per-interface RX/TX bytes, packets, errors, drops... | Driver and virtual-link semantics vary |
| Sysfs netdev | `/sys/class/net/eth0/statistics/*` | Per-interface counters (usually 64-bit kernel view) | Not end-to-end packet loss |
| Driver counters | `ethtool -S eth0` | Queues, DMA, missed RX, PHY errors per driver | Field names are not standardized |
| Qdisc/classes | `tc -s qdisc/class show` | Packets/bytes, dropped, overlimits, backlog | Multiple qdiscs/classes and background traffic |
| Kernel TCP/IP counters | `/proc/net/snmp`, `/proc/net/netstat`, `nstat -az` | Cumulative protocol events, mainly per network namespace | Aggregates many flows; check counter definitions |
| UDP socket state | `ss -u -a -n` and `ss -u -m` if supported | Socket receive/send state and buffers | Gauges/counters alone cannot prove wire loss |
| TCP sockets | `ss -tin` | RTT/RTO/cwnd/retrans per live socket | Short sockets vanish between snapshots |
| Conntrack | `conntrack -S`; sysctl count/max | Tracker state counters and current count | May live in another namespace/zone; per-CPU stats |
| Nftables counters | `nft -a list ruleset` | Packet/byte hits on rules with `counter` | Rule hit does not prove end-to-end success |
| App logs | Request IDs, socket metrics, latency | Per-request outcome/timing | Sampling and instrumentation overhead |

### 7.1. Separating Per-Interface from Stack-Aggregate Counters

If `TcpRetransSegs` climbs by 50 on a server holding 1,000 connections, you cannot pin all 50 on one test request. If `rx_dropped` rises by 10 on `eth0` while the app lives inside container `vethabcd`, inspect **every real interface on the path**. If global counters climb while the test flow shows zero retransmissions, background traffic caused the delta.

### 7.2. Counters That Count Conditions Without Dropping App Packets

`rx_errors`, `rx_dropped`, `rx_missed_errors`, `tx_dropped`, `overruns`, and `carrier` behave differently across kernel drivers and hypervisors; some NICs expose queue drops solely in `ethtool -S`. Check **driver/vendor counter semantics** before declaring every "drop" to be TCP/IP loss on your flow.

## 8. Reading Link Counters from Multiple Sources

### 8.1. `ip -s` and sysfs

```bash
ip -s link show dev eth0
ip -s -j link show dev eth0

# Individual counters (Linux sysfs); read-only
cat /sys/class/net/eth0/statistics/rx_packets
cat /sys/class/net/eth0/statistics/tx_packets
cat /sys/class/net/eth0/statistics/rx_bytes
cat /sys/class/net/eth0/statistics/tx_bytes
cat /sys/class/net/eth0/statistics/rx_dropped
cat /sys/class/net/eth0/statistics/tx_dropped
cat /sys/class/net/eth0/statistics/rx_errors
cat /sys/class/net/eth0/statistics/tx_errors
```

**Note:** reading sysfs files one by one introduces **tiny time skews** across files rather than a strictly atomic snapshot. Under high traffic, prefer an atomic/rtnetlink source or note the polling skew. Reading a nonexistent interface errors out; never create dummy interfaces just to test.

### 8.2. Checking MTU and Carrier Changes

```bash
ip -d link show dev eth0
ethtool eth0
ethtool -i eth0
```

Compare `operstate`, carrier, speed/duplex (where supported on physical NICs), MTU, MAC/`ifindex`, and driver/version. Speed/duplex on a `veth` carries no physical-link meaning. Link flaps and NIC resets can simultaneously break **counter epochs** and time out app TCP sessions.

### 8.3. Never Infer App Throughput from Total RX/TX Bytes Under Heavy Background Load

A `tx_bytes` delta of 100 MB over 10 seconds averages 80 Mb/s **across all traffic counted on that interface** (using decimal MB). That does not mean your test GET consumed 80 Mb/s. Physical NICs with offloads or tunnels may count bytes at a different layer than the app; use app-level byte counts, flow monitors, or per-flow packet stats to separate goodput.

## 9. Protocol Statistics and Socket Metrics

### 9.1. Reading Raw `/proc` When Absolute Counters Are Needed

```bash
cat /proc/net/snmp
cat /proc/net/netstat
cat /proc/net/snmp6

# nstat provides readable output when iproute2 includes it
nstat -az
```

`/proc/net/snmp` and `/proc/net/netstat` pair **a header line with a matching values line** rather than fixed CSV columns (e.g., `Tcp: ... RetransSegs ...` aligned by column name). **Never parse by hardcoded column indices** because kernels add fields across releases. `nstat` can maintain internal history caches in some invocations; use **absolute mode `-a`** or raw `/proc` and document how you read it. Never run `nstat -r` or reset histories to normalize baselines.

### 9.2. Commonly Useful Fields

| Counter / Group | Scoped Interpretation |
| --- | --- |
| `TcpRetransSegs` | Locally retransmitted TCP segments across all sockets in scope |
| `TcpExtTCPSynRetrans` (if present) | SYN retransmissions, often tied to TCP connect failures |
| `TcpExtTCPTimeouts` (if present) | TCP timeout events, not HTTP timeout count |
| `IpInDiscards`/`IpOutDiscards` | IP datagrams discarded per kernel semantics |
| `UdpInErrors`/`UdpRcvbufErrors` | UDP receive errors/buffer overflows; app may miss datagrams |
| `TcpExtListenOverflows`/`ListenDrops` | Server listen/accept queue pressure; not automatically WAN loss |
| `IcmpInErrors`/`Icmp6InErrors` | ICMP error accounting; does not automatically prove app failure |

Extended counter names depend on kernel/iproute2 versions; an absent field does not mean "0 events." If `UdpRcvbufErrors` climbs alongside receiver app `packetsLost` while the server NIC PCAP captures every datagram, suspect **receiver socket overflow** over WAN loss—still verify capture points, datapath, and traffic scope.

### 9.3. TCP Socket States Are Point-in-Time Snapshots, Rarely Cumulative

```bash
ss -s
ss -tin
ss -tn state established
ss -u -a -n
```

`ss -tin` exposes `rtt`, `rto`, `cwnd`, `retrans`, `bytes_acked`, and other `TCP_INFO` fields where supported. A short-lived socket lasting 150 ms can **miss both snapshots taken 5 seconds apart**; use bounded captures, app traces, or controlled continuous monitoring if needed. Never subtract **live `ESTAB` socket counts** and call the difference packet loss.

## 10. Qdisc, Firewall, and Conntrack: Common Places Drops Are Misread

### 10.1. Qdisc Queue Counters

```bash
tc -s qdisc show dev eth0
tc -s class show dev eth0
```

Fields often include `Sent bytes/packets`, `dropped`, `overlimits`, `requeues`, and `backlog`. `dropped` is normally cumulative per qdisc, whereas `backlog` is a **current gauge**. `overlimits` does not necessarily mean dropped packets: it can reflect shaping/rate pacing per qdisc semantics.

If a qdisc is replaced/reattached between before and after, counters reset. Compare **qdisc type, handle, parent, and class mappings** across both snapshots rather than subtracting bare `dropped` integers.

### 10.2. Firewall Counters

```bash
# Nftables rule counters, read with handles/context
sudo nft -a list ruleset

# Iptables compatibility layer; NEVER pass -Z
sudo iptables -t filter -L -n -v -x
```

A `counter packets 1000 ... drop` rule rising does not prove your specific request dropped if multiple flows match that rule. Conversely, a rising **`ALLOW` rule counter** proves only that packets matched that rule at that hook—it **does not prove** packets reached the backend or the client got HTTP 200. In eBPF/XDP/managed cloud dataplanes, `nft`/`iptables` omit rules enforced elsewhere.

### 10.3. Conntrack Capacity and State

```bash
# When conntrack CLI is installed and authorized
sudo conntrack -S

# Current count gauge and kernel limit
sysctl net.netfilter.nf_conntrack_count
sysctl net.netfilter.nf_conntrack_max
```

`nf_conntrack_count` is a **current gauge** and `nf_conntrack_max` is a cap; **never subtract `count_after - count_before` as "connections created during the test."** Other stats in `conntrack -S` may aggregate across CPUs/namespaces and follow their own epochs. Packets dropped early by a firewall or handled in another datapath/namespace may never enter conntrack. **Never flush conntrack** to verify behavior, as it drops active sessions.

## 11. Softnet, Driver Rings, and Receive-Side Drops

Under high load, packets can drop ahead of the application in NIC RX rings/drivers, kernel backlog/softnet, socket receive queues, or a slow reader.

### 11.1. Read-Only Sources

```bash
# Driver/NIC counters; field names depend on hardware
ethtool -S eth0

# Per-CPU hex softnet counters; layout is kernel-specific
cat /proc/net/softnet_stat

# Interface counters
ip -s link show dev eth0

# UDP protocol counters
cat /proc/net/snmp
cat /proc/net/netstat

# CPU/softirq overview
cat /proc/softirqs
```

`/proc/net/softnet_stat` prints **per-CPU hex columns** whose layout changes across kernels; never hardcode "column 2 is always drop" without checking your kernel version. CPU hotplugging or threads shifting cores also complicates per-CPU tracking. `rx_missed_errors` or driver-specific `rx_no_buffer_count` point toward **NIC ring events**, whereas `UdpRcvbufErrors` points toward **socket receive queues**; connect them via a shared timeline.

### 11.2. Never Clear Counters to Test

Never reset NICs, zero hardware counters, unload modules, run `ip link set down/up`, tweak `rmem_max`, or toggle offloads in production without a change plan. That disrupts traffic and breaks **counter epochs**, invalidating before/after subtraction.

## 12. One Run ID, Two Snapshots, Identical Commands

For repeatable evidence, assign a **run ID** to each authorized test and save `before`, `probe`, and `after` in a structured layout:

```text
network-evidence/
└── INC-2026-0123-01/
    ├── before/
    │   ├── metadata.txt
    │   ├── ip_link.txt
    │   ├── ip_addr.json
    │   ├── ip_route4.txt
    │   ├── net_snmp.txt
    │   ├── tc_qdisc.txt
    │   └── counter_tx_dropped.value
    ├── probe/
    │   ├── context.txt
    │   └── curl_health.txt
    ├── after/
    │   └── (identical source filenames as before)
    └── notes.txt
```

Store strictly in an authorized directory with `umask 077`/mode `0700`, never on public shares. Files can hold internal IPs, routes, DNS, MACs, and host metadata. **Never paste secrets or bearer tokens into tickets**; when sharing, extract only anonymized counters and timestamps needed.

### 12.1. Sources Are Not Sampled at the Exact Same Nanosecond

Running a command sequence takes seconds; `ip`, `ss`, `nft`, and `tc` read state sequentially. Record **start and end timestamps** for each snapshot and command. If an incident lasts only 100 ms, before/after snapshots miss brief queue spikes or short sockets; use timestamped packet captures or tracing/app instrumentation where authorized.

### 12.2. Record Permission Errors Explicitly

If `nft` returns permission denied, `ethtool` is missing, or a sysfs file is unreadable, save **`EXIT_CODE`, `stderr`, and source**; never treat missing output as `0`. Never blindly wrap the entire script in `sudo`, which risks exposing unneeded sensitive state or stalling on a password prompt mid-window.

## 13. Sample Bash Script: Capturing Config and Counters Without Modifying the Network

This illustrative script **reads Linux networking state** into an authorized evidence directory. It never flushes counters, modifies routes, DNS, nftables/qdiscs, restarts services, or sends probe packets. Failures on optional tools are logged and execution continues.

### 13.1. `snapshot-network.sh`

```bash
#!/usr/bin/env bash
# Usage: bash snapshot-network.sh before eth0 /secure/evidence/INC-001
#        bash snapshot-network.sh after  eth0 /secure/evidence/INC-001
set -u
umask 077
export LC_ALL=C

if (( $# != 3 )); then
  printf 'Usage: %s before|after IFACE EVIDENCE_DIR\n' "$0" >&2
  exit 2
fi

phase=$1
iface=$2
root=$3
case "$phase" in
  before|after) ;;
  *) printf 'Invalid phase: %s\n' "$phase" >&2; exit 2 ;;
esac

# Validate interface name; disallow path separators and spaces.
if [[ ! "$iface" =~ ^[a-zA-Z0-9_.:-]+$ ]]; then
  printf 'Invalid interface name\n' >&2
  exit 2
fi

# Never overwrite a prior snapshot in this run.
out="$root/$phase"
if [[ -e "$out" ]]; then
  printf 'Evidence phase already exists: %s\n' "$out" >&2
  exit 3
fi
mkdir -m 0700 -p -- "$out" || exit 4

capture() {
  local filename=$1
  shift
  {
    printf 'COMMAND:'
    printf ' %q' "$@"
    printf '\nBEGIN_UTC: %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
    "$@"
    local rc=$?
    printf '\nEND_UTC: %s\nEXIT_CODE: %s\n' \
      "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')" "$rc"
  } > "$out/$filename" 2>&1
  # Even optional tool failure is recorded; proceed to remaining sources.
}

{
  printf 'phase=%s\ninterface=%s\n' "$phase" "$iface"
  printf 'snapshot_begin_utc=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
  printf 'boot_id='; cat /proc/sys/kernel/random/boot_id
  printf 'netns='; readlink /proc/self/ns/net
  printf 'uptime_s='; cut -d' ' -f1 /proc/uptime
  printf 'kernel='; uname -r
} > "$out/metadata.txt" 2>&1

capture ip_link.txt     ip -d link show dev "$iface"
capture ip_link.json    ip -s -j link show dev "$iface"
capture ip_addr.json    ip -j addr show dev "$iface"
capture ip_route4.txt   ip -4 route show table all
capture ip_route6.txt   ip -6 route show table all
capture ip_rule4.txt    ip -4 rule show
capture ip_rule6.txt    ip -6 rule show
capture ip_neigh4.txt   ip -4 neigh show dev "$iface"
capture ip_neigh6.txt   ip -6 neigh show dev "$iface"

capture net_snmp.txt       cat /proc/net/snmp
capture net_netstat.txt    cat /proc/net/netstat
capture net_snmp6.txt     cat /proc/net/snmp6
capture softnet_stat.txt  cat /proc/net/softnet_stat
capture softirqs.txt      cat /proc/softirqs
capture ss_tcp.txt        ss -tin
capture ss_udp.txt        ss -u -a -n
capture ss_summary.txt    ss -s

capture tc_qdisc.txt      tc -s qdisc show dev "$iface"
capture tc_class.txt      tc -s class show dev "$iface"
capture ethtool_nic.txt   ethtool "$iface"
capture ethtool_stats.txt ethtool -S "$iface"
capture ethtool_flags.txt ethtool -k "$iface"
capture dns_resolved.txt  resolvectl status
capture conntrack.txt     conntrack -S

capture sysctl_net.txt    sysctl net.ipv4.ip_forward \
                            net.ipv6.conf.all.forwarding \
                            net.ipv4.tcp_mtu_probing

# Raw numeric sysfs samples: one file = one decimal value.
for key in rx_packets tx_packets rx_bytes tx_bytes \
           rx_dropped tx_dropped rx_errors tx_errors; do
  path="/sys/class/net/$iface/statistics/$key"
  if [[ -r "$path" ]]; then
    cat -- "$path" > "$out/counter_${key}.value"
  else
    printf 'NOT_READABLE: %s\n' "$path" \
      > "$out/counter_${key}.error"
  fi
done

printf 'snapshot_end_utc=%s\n' \
  "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')" \
  >> "$out/metadata.txt"
printf 'Snapshot saved: %s\n' "$out"
```

**Important points before using:**

- Directory paths and interface names must be supplied by an authorized operator; the script **does not audit symlink/FS permissions across parent directories**, so never write into untrusted directories.
- Never overwrite `before`/`after`; use a **new run ID** per test rather than mixing runs.
- Every output includes **`COMMAND`, `BEGIN_UTC`, `END_UTC`, `EXIT_CODE`**. A missing tool never implies `0`.
- `/proc/uptime` is read at one moment; UTC aligns logs, while monotonic uptime measures elapsed intervals within the same boot.
- `ip -s -j link`/`ethtool`/`tc` may fail on older Linux/iproute2 builds; errors are preserved for inspection.
- The script does not run privileged nftables/iptables dumps automatically: obtain **separate authorization**, store outputs in both phases with source/identity metadata, rather than running everything as root by default.
- `ss` logs internal peer IPs/metadata; handle files under data governance policies and never share raw outputs publicly.

### 13.2. Collecting Privileged Firewall Rules/Counters Only When Authorized

```bash
# READ-ONLY; sudo -n avoids interactive password prompts.
# If it fails, log stderr/exit code; NEVER pass -Z or reset counters.
sudo -n nft -a list ruleset
sudo -n iptables -t filter -L -n -v -x
sudo -n conntrack -S
```

With eBPF/XDP, CNI, or managed cloud firewalls, never assume these three commands capture the full datapath. Label every snapshot **root namespace vs. container netns** and interface/hook to avoid mixing scopes.

## 14. Saving the Probe as a Dedicated Artifact

Every test needs **protocol, target, iteration count, timing, packet size, bitrate, timeout, and stop criteria**. When you lack permission to inject traffic, you can still use **live app logs, connection metrics, and real incidents** for before/after snapshots—generating artificial traffic is optional.

| Symptom | Appropriate Small Measurement | What Result Leaves Unproven |
| --- | --- | --- |
| DNS hostname fail | `getent ahosts`/resolver logs | TCP/HTTP succeeds |
| TCP connect fail | One timeout-bounded GET or TCP connect | TLS/cert/HTTP healthy |
| Elevated HTTPS latency | One read-only GET, DNS/connect/TLS/TTFB/total | Full TTFB is server processing |
| UDP voice glitch | RTP receiver stats / low-rate lab UDP probe | ICMP ping loss equals RTP loss |
| TCP retransmissions | Per-socket/capture for same request | Global counter belongs solely to probe |
| Large VPN response hangs | Read-only PMTU evidence, authorized packet-size probe | Generic congestion loss |

### 14.1. Context to Record Before Firing the Request

```text
run_id=INC-2026-0123-01
scope=approved lab / read-only health endpoint
client=host/netns/interface/ifindex/boot_id
protocol=HTTPS over TCP, IPv4
target=api.demo.example/health (placeholder)
resolved_peer=record actual curl/packet peer
source_ip=route/socket/capture
method=GET; side_effects=confirmed none
max_requests=1
connect_timeout=3s; total_timeout=12s
expected=HTTP status, timing, peer and client exit code
stop=one response/error/timeout
```

### 14.2. Bounded DNS, TCP, TLS, and HTTP Test

```bash
# Replace with authorized real service hostname and test endpoint.
date -u +'%Y-%m-%dT%H:%M:%S.%NZ'
getent ahosts api.demo.example

# Avoid -L/--location: do not follow redirects to unrelated hosts.
# Do not send Cookie/Authorization headers in illustrative probes.
curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
  -w 'peer=%{remote_ip}:%{remote_port} source=%{local_ip}:%{local_port} code=%{http_code} version=%{http_version}\ndns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.demo.example/health'
```

`time_*` values are **cumulative timestamps from transfer start**—never add them together. Behind a proxy, `peer` may be the proxy IP; DNS/TLS timings vary under connection reuse. `http_code=000` usually means **no HTTP response arrived**; inspect `curl`'s exit code and `stderr` rather than calling it HTTP 500. Confirm with the owner that GET endpoints are **read-only** rather than assuming zero side effects.

## 15. Before–Test–After Execution Sequence

```mermaid
sequenceDiagram
    participant O as Operator
    participant H as Linux host/netns
    participant S as Authorized endpoint
    O->>H: Snapshot BEFORE: config + counters + metadata
    H-->>O: Before files / command exit codes
    O->>O: Check boot/netns/ifindex and traffic budget
    O->>S: One bounded read-only GET or authorized probe
    S-->>O: HTTP response/error and peer/time
    O->>H: Snapshot AFTER: same commands and identity
    H-->>O: After files / command exit codes
    O->>O: Check counter epoch; delta, logs and corroboration
```

### 15.1. Illustrative Shell Workflow

```bash
# Assumes script is saved and authorized by owner.
umask 077
RUN="$HOME/network-evidence/INC-2026-0123-01"
IFACE="eth0"

# Before: read-only config and counters; generate NO test traffic.
bash snapshot-network.sh before "$IFACE" "$RUN"

# Run only against an authorized live endpoint; replace placeholder hostname.
mkdir -m 0700 -p -- "$RUN/probe"
{
  printf 'BEGIN_UTC=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
  curl -sS -o /dev/null --connect-timeout 3 --max-time 12 \
    -w 'peer=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
    'https://api.demo.example/health'
  printf 'CURL_EXIT_CODE=%s\n' "$?"
  printf 'END_UTC=%s\n' "$(date -u +'%Y-%m-%dT%H:%M:%S.%NZ')"
} > "$RUN/probe/curl_health.txt" 2>&1

# After: exact same host, network namespace, IFACE, run ID, permissions.
bash snapshot-network.sh after "$IFACE" "$RUN"
```

**Order discipline:** if `before` lacks a critical source or fails permissions, never assume `0`. If you cannot verify namespace/interface/path, hold off on declaring deltas for that source. Confirm GET is read-only; never test `POST`/`PUT` or stress production just to watch counters climb.

### 15.2. Snapshots Do Not Replace Timestamped Packet Captures

Snapshots spaced 5–10 seconds apart measure aggregate increments in that interval, yet **cannot pinpoint which packets drove the rise**. A 150 ms TCP connection vanishes between `before` and `after` `ss_tcp.txt`. For sub-second events, pair with timestamped per-flow PCAPs, traces/app instrumentation, and capture drop stats.

## 16. Verifying Identity, Epoch, and Configuration Before Subtracting

Hypothetical metadata:

```text
BEFORE:
phase=before
interface=eth0
snapshot_begin_utc=2026-12-08T03:00:00.000000000Z
boot_id=aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee
netns=net:[4026531993]
uptime_s=21451.10

AFTER:
phase=after
interface=eth0
snapshot_begin_utc=2026-12-08T03:00:05.000000000Z
boot_id=aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee
netns=net:[4026531993]
uptime_s=21456.10
```

Values are illustrative. Matching `boot_id` and namespace are necessary yet **insufficient**: verify `ifindex`, link kind/peer, driver resets, and counter sources. `ifindex` can be **reused** after recreation. For qdisc or nftables counters, verify **handles, parents, and rule identities** rather than matching names alone.

### 16.1. Comparing Configs While Filtering Dynamic Fields

```bash
diff -u "$RUN/before/ip_route4.txt" "$RUN/after/ip_route4.txt"
diff -u "$RUN/before/ip_rule4.txt" "$RUN/after/ip_rule4.txt"
diff -u "$RUN/before/ip_link.txt" "$RUN/after/ip_link.txt"
diff -u "$RUN/before/tc_qdisc.txt" "$RUN/after/tc_qdisc.txt"
```

`BEGIN_UTC`/`END_UTC` headers obviously shift; route lifetimes, neighbor reachability, IPv6 temporary lifetimes, and sockets also fluctuate **without configuration edits**. Focus on default routes, source/interface, rule priorities, MTU, link states, qdisc types/classes, DNS, and firewall attachments. If an interface flapped or a route shifted mid-test, flag it as a **confounded test**.

### 16.2. Pre-Delta Verification Checklist

| Check | If Missing / Mismatched |
| --- | --- |
| Same `boot_id`? | Host rebooted; do not subtract across epochs |
| Same network namespace? | Different networking stacks |
| Same `ifname` + `ifindex` + link kind/peer? | Counters may belong to another NIC/`veth` |
| Did driver/firmware reload/reset? | Counters reset or semantics changed |
| Same qdisc type/handle/parent? | Drops counted on a different queue |
| Same nftables rule handle/counter source? | Counter belongs to another policy |
| Did commands exit cleanly? | Missing source never means zero |
| Positive monotonic elapsed time? | Cannot compute rate with invalid duration |
| Comparable app/source/peer/route/protocol? | Test conditions shifted; hard to compare |

## 17. Computing Deltas from Numeric Counter Files

`snapshot-network.sh` writes selected sysfs metrics into `counter_*.value` holding **one integer each**. Once Section 16 checks pass, a loop like this computes deltas:

```bash
# RUN points to the exact run ID; same host/netns/boot/iface.
# Valid only when values fit within signed 64-bit integer range.
for key in rx_packets tx_packets rx_dropped tx_dropped \
           rx_errors tx_errors rx_bytes tx_bytes; do
  bfile="$RUN/before/counter_$key.value"
  afile="$RUN/after/counter_$key.value"

  if [[ ! -r "$bfile" || ! -r "$afile" ]]; then
    printf '%s: MISSING_VALUE\n' "$key"
    continue
  fi

  before=$(cat -- "$bfile")
  after=$(cat -- "$afile")
  if [[ ! "$before" =~ ^[0-9]+$ || ! "$after" =~ ^[0-9]+$ ]]; then
    printf '%s: INVALID_FORMAT\n' "$key"
    continue
  fi

  # Never assume 32-bit wrap or reset if counter decreased.
  if (( after < before )); then
    printf '%s: INVALID_DELTA, check reset/wrap/identity\n' "$key"
    continue
  fi

  printf '%s: before=%s after=%s delta=%s\n' \
    "$key" "$before" "$after" "$((after-before))"
done
```

Bash integer arithmetic can overflow beyond **signed 64-bit range**. For huge counters, use arbitrary-precision math or 64-bit-safe telemetry tools. Never take `abs()` of negative differences just to produce a neat number. **Calculation scripts are illustrative and never replace prior epoch and source verification.**

### 17.1. Computing Rates from Real Elapsed Time

Suppose `uptime_s` before = `21451.10` s and after = `21456.10` s (5 s elapsed); `tx_packets` rose by 1,200 → average **240 packets/s**. If `tx_bytes` rose by 3,000,000 bytes → average \((3\,000\,000\times8)/5=4\,800\,000\) bit/s = **4.8 Mbit/s** decimal.

This is an **interface aggregate average**, not sole GET throughput. NICs/drivers/tunnels count bytes at layers below the app; goodput requires app-level byte counts and durations. Never compute rates by subtracting unsynchronized UTC clocks across two machines.

### 17.2. Counter Drops Are Not End-to-End Loss Rates

If `tx_dropped` climbs by 3 while `tx_packets` climbs by 1,200, computing \(3/1200=0.25\%\) **is not the test flow's packet loss rate**: counters sit at distinct stages, mix background traffic, and use differing definitions of "attempted/transmitted." Measuring loss on a UDP probe requires **unique packets sent vs. unique received** for that flow/window. Computing qdisc drop fractions requires knowing the qdisc's exact denominator semantics.

## 18. Correlating Counter Deltas with Live Test Results

Suppose a Linux host executes one read-only GET:

```text
BEFORE:
  eth0 tx_dropped = 145
  TcpExtTCPSynRetrans aggregate = 2020
TEST:
  GET /health; client TCP connect times out after 3s
AFTER:
  eth0 tx_dropped = 145
  TcpExtTCPSynRetrans aggregate = 2023
```

We can report **host TCP SYN retransmit counter rose by 3** in the window while `eth0 tx_dropped` stayed flat. **This does not prove packets dropped at a router/ISP**: SYN may have failed to reach the server, SYN-ACK failed to return, the endpoint had no listener, a firewall dropped it, or client capture was incomplete. Next step: check SYN/ACK in synchronized client and server PCAPs, routing, conntrack, and firewall hits.

**Counterexample:** `tx_dropped` jumps by 300 while the GET succeeds during a large host backup. That delta likely belongs to background traffic; never attribute it to GET without per-flow evidence.

### 18.1. Snapshot Blind Spots on Brief Queue Spikes

Seeing `qdisc backlog=0` both before and after does not rule out a spike of thousands of packets mid-test. **`backlog` is a gauge** that climbs and drains. Checking bufferbloat or drop bursts requires higher-frequency time series, per-class qdisc stats, RTT under load, and packet/metric timestamps.

## 19. Control Tests and Small Lab UDP Probes

Before–after asks "what changed during this run?"; a **control test** compares conditions: the same endpoint/transport over an alternate path, identical requests on IPv4 vs. IPv6, or before vs. after **an approved fix**. Keep method, source/route, packet size, bitrate, timing, and background load as comparable as possible.

### 19.1. Pre-Bounded UDP Probe

```bash
# Example strictly in an authorized lab or maintenance window.
# Test server (TCP control + UDP data on port 5201):
iperf3 -s -p 5201

# Client: 1 Mbit/s UDP, 1200-byte payload, 10 seconds:
iperf3 -c 198.51.100.20 -u -b 1M -l 1200 -t 10 -i 1 -p 5201
```

`iperf3` opens a **TCP control connection** even for UDP tests. If control fails, do not report UDP packet loss. `198.51.100.20` is a placeholder; substitute an authorized test server. Never crank `-b` or parallel streams high enough to congest production links. Reverse mode (`-R`) flips data direction where NAT/firewall/routes can differ; record separately.

### 19.2. Combining Metric Types Carefully

| Source | Before | After | Test | Bounded Conclusion |
| --- | ---: | ---: | --- | --- |
| `eth0 rx_packets` | 1,000,000 | 1,001,200 | 10s UDP | +1,200 aggregate packets |
| `eth0 rx_dropped` | 20 | 25 | Receiver reports 10 lost | +5 aggregate interface drops |
| `UdpRcvbufErrors` | 4 | 11 | Receiver UDP busy | +7 aggregate UDP receive-buffer errors |
| `tc backlog` | 0 | 0 | Telemetry shows spike | Two snapshots missed peak |
| UDP Application | — | — | 990/1,000 unique datagrams | App missed 1% in window |

Never declare "5 of 10 datagrams dropped at NIC and 5 on WAN" purely from `rx_dropped` and app misses: counters **overlap or include other flows**; confirm with client/server packet sequences, capture drop stats, and driver semantics.

## 20. Using Logs in the Same Window (Without Enabling Reckless Debug)

```bash
# Read-only journal; replace sample window with live incident timestamps.
journalctl -k \
  --since '2026-12-08 10:00:00 UTC' \
  --until '2026-12-08 10:01:00 UTC' \
  --no-pager

journalctl -u NetworkManager \
  --since '2026-12-08 10:00:00 UTC' \
  --until '2026-12-08 10:01:00 UTC' \
  --no-pager

journalctl -u systemd-networkd \
  --since '2026-12-08 10:00:00 UTC' \
  --until '2026-12-08 10:01:00 UTC' \
  --no-pager
```

A host might not run `NetworkManager` or `systemd-networkd`; absence of either is not a network fault. Driver/firewall logs are often rate-limited; **no log ≠ packet didn't arrive**. Never turn on verbose debug logging in production without authorization and log-retention checks, as it spikes CPU/disk and exposes metadata.

### 20.1. Correlating Application Logs

A client receiving HTTP 502 knows an HTTP response came from **some component** (often an ingress/gateway), not necessarily the backend app itself. Align request IDs, proxy upstream connect errors, DNS/TCP/TLS timings, and captures. If a backend handler span ran 1.2 s while TCP ACK for the request took 20 ms, never call 1.2 s "network latency." **TCP ACK confirms bytes, not business execution.**

## 21. Packet Captures Supplement Counters—They Do Not Replace Them

When you need proof of TCP SYN/SYN-ACK, UDP datagrams, ICMP Packet Too Big, or HTTP-over-TCP timing, a **time- and scope-bounded** PCAP ties aggregate counters to the exact flow. Yet **PCAPs are not configuration snapshots**; they cannot reveal qdisc rules, firewall policies, conntrack capacity, or driver resets alone.

### 21.1. Capturing Packets in an Authorized Lab

```bash
# Only on an authorized host and exact interface/peer.
# -c caps at 200 packets; timeout caps at 15 seconds.
# -s 256 truncates payloads yet still captures sensitive header metadata.
timeout -s INT 15s tcpdump -i eth0 -nn -s 256 -c 200 \
  -w "$RUN/probe/client-tcp.pcap" \
  'host 198.51.100.20 and tcp port 443'
```

Addresses are documentation examples; substitute live authorized endpoints. `tcpdump` usually requires capture privileges; **never escalate privileges in production** without approval. If `timeout` terminates by time limit, its exit code reflects timeout even though the capture file was written; log commands/results and inspect PCAP statistics. `-s 256` may truncate stacked encapsulations, VLAN/IPv6 extension headers, or needed metadata; size `snaplen` to the diagnostic question rather than assuming "smaller is always enough."

### 21.2. Capture Placement Defines Meaning

| Capture Point | What It Proves | What Remains Unknown |
| --- | --- | --- |
| App process/trace | Request enqueued or written to socket by app | Did packet leave the NIC? |
| Host egress PCAP | Packet reached the capture hook | Did it reach the router/ISP? |
| WAN gateway egress | Packet hit the WAN path at that point | Did the final endpoint receive it? |
| Server ingress PCAP | Packet reached server capture hook | Did the app/socket drain and parse it? |
| Server egress PCAP | Response/ACK emitted there | Did the client receive it? |
| Client ingress PCAP | Reply reached client hook | Did firewall/socket/HTTP parser accept it? |

If host `rx_dropped` rises while server ingress PCAP catches all packets, those drops may belong to another flow. If **server NIC PCAP catches UDP datagrams that the app misses**, focus on UDP receive buffers, process metrics, and host firewall hooks rather than blaming "WAN loss."

### 21.3. Wireshark/TShark Filters per TCP Stream

```text
# Pick one display filter at a time
tcp.stream == 7
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.len > 0
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
tcp.analysis.zero_window
tcp.flags.reset == 1
icmp
icmpv6
```

`tcp.stream == 7` is **local to the open file**; server-side PCAPs assign different indices, and NAT/proxies rewrite 5-tuples. `tcp.analysis.*` relies on **heuristics** over captured packets; capture drops, offloads, or reordering can trigger false labels. Never cite one retransmission flag as proof a specific router dropped a packet.

### 21.4. Timing Alignment Between Snapshots and PCAP

If `before` runs 10:00:00–10:00:02, `probe` runs 10:00:03–10:00:04, `after` runs 10:00:05–10:00:07, and `tcpdump` covers only 10:00:03–10:00:04, **counters span a longer window than the PCAP**. Counters remain useful, yet **deltas can include traffic outside the PCAP**. Document the windows and never assign 100% of counter deltas to the PCAP.

## 22. Cross-Layer Matrix Before Isolating Root Cause

| Symptom | Config Check | Counter Delta | Confirming Packet / Log | Scoped Conclusion |
| --- | --- | --- | --- | --- |
| DNS lookup timeout | `resolvectl`, routes, DNS IP | UDP errors/drops up? | Query ID request→reply, resolver logs | DNS path or server; not necessarily WAN |
| TCP connect timeout | Route/source, firewall/conntrack | SYN retrans up? | Client SYN, server ingress, return SYN-ACK | Isolate outbound vs. return |
| Slow HTTPS | Proxy, MTU, route, IPv4/IPv6 | Retrans/queue deltas? | TLS timing, per-request trace | Network vs. app processing |
| UDP media drop | NAT, qdisc, QoS/DSCP | UDP `RcvbufErrors`/NIC drops? | RTP SSRC+seq, sender/receiver stats | Wire loss vs. late/socket drop |
| HTTP 403 | WAF/ingress/identity | Which FW counter matched? | Response headers, WAF/gateway logs | L7 policy, not automatically TCP drop |
| Large transfer hangs | MTU, tunnels, routes | Retrans/ICMP counters? | Packet sizes, PTB, MSS, TLS/body | PMTU vs. app/backpressure |
| RX NIC queue overflow | Ring/offload/IRQ/CPU | `ethtool rx_missed` & softnet delta | NIC ingress, softirq, UDP app | Host receive path |
| `veth`/Pod failure | Pod route/CNI/eBPF namespace | Container vs. host `veth` counts | `veth` peer, CNI hook, Pod socket | Isolate namespace/hook |
| Reset after failover | NAT conntrack state, HA route | Conntrack invalid events | Original/reply tuple, RST, gateway logs | State loss / asymmetry |
| RTT spikes during upload | Qdisc, shaper, DSCP/ECN | Backlog/drops/overlimits | RTT time series, offered load | Bufferbloat / queueing |

No single counter proves application success. An `ALLOW` firewall hit does not guarantee HTTP 200; HTTP 200 does not guarantee gRPC success if `grpc-status` is non-zero; TCP ACK for request bytes does not prove the handler committed to DB.

## 23. Evaluating Confidence and Test Noise

### 23.1. Three Tiers of Evidence

- **Direct observation:** "`eth0` `rx_dropped` rose from 14 to 17 over 10 seconds with matching boot, netns, `ifindex`, and no driver reset."
- **Supported hypothesis:** "In the same window, app UDP telemetry reported sequence gaps and host `UdpRcvbufErrors` rose, pointing toward receive-queue overflow."
- **Tightly isolated cause:** "Server NIC PCAP captured sequences 100–130, app receiver missed 120–124; kernel UDP receive-buffer errors rose in that exact interval alongside socket/softirq overflow logs; alternate paths and variables were verified within scope."

Even the third tier requires checking **capture hook vs. app/socket path**, driver semantics, and clock sync. Never declare "root cause confirmed" from one single source without ruling out alternate paths and capture issues.

### 23.2. Comparing Baseline, Incident, and Control

| Run | Probe | Background | `tx_dropped` delta | TCP/HTTP Outcome | Caveats |
| --- | --- | --- | ---: | --- | --- |
| Baseline | 1 GET | 30 Mbps | 0 | 200 / 80 ms | Healthy at that time |
| Incident | 1 GET | 900 Mbps | 70 | Timeout | Correlates load + drops; flow link unproven |
| Control | 1 GET | 35 Mbps | 0 | 200 / 85 ms | Supports queue saturation; needs per-class flow proof |

Never treat snapshots hours apart as a controlled test if routes, regions, workloads, OS/container versions, or endpoints shifted. To strengthen causal proof, owners can repeat trials in a **lab** with explicit independent variables; **never saturate production** to force errors.

### 23.3. "Zero" Values Carry Limited Meaning

- `rx_dropped_delta=0`: no events counted by **that counter** in the window; packets can still drop upstream/downstream, or the driver omits that drop type.
- `TcpRetransSegs_delta=0`: no aggregate TCP retransmissions recorded; UDP/QUIC loss or pre-TCP timeouts can still occur.
- `ping_loss=0/10`: 10 ICMP probes passed per probe rules; small sample size and different protocol from the app.
- `HTTP_200`: responder returned HTTP status 200; does not prove full body completed or RPC/DB logic succeeded.
- Empty `journalctl`: instrumentation may not log, or logs sit in another service/namespace or got filtered/rate-limited.

## 24. Scenario A — Qdisc Drops Climb During Upload, Yet GET Succeeds

**Model:** Linux client has `eth0` with a class-based shaping qdisc. Background uploads fill the uplink; users report elevated API p95. The operator runs one bounded `GET /health` with before/after snapshots.

**Hypothetical evidence:**

```text
BEFORE:
  tc qdisc handle 1: sent=1,000,000 pkts dropped=20
  eth0 tx_packets=7,000,000 tx_dropped=2
  GET p95 baseline 90ms
TEST WINDOW:
  background backup uplink ~95% capacity
  GET completed 200, time_total=0.55s
AFTER:
  same qdisc handle 1: dropped=55
  eth0 tx_packets=7,001,200 tx_dropped=2
```

**Inference:** Qdisc drops jumped by **35**, while netdev `tx_dropped` stayed flat. Both counters sit at **different layers/hooks**—no contradiction. Latency correlates in time with queueing/load, though we cannot be sure GET packets hit those drops; the app received HTTP 200 slowly rather than timing out.

**Next steps:** Per-class qdisc stats, RTT/jitter time series, DSCP markings of GET vs. backup traffic, proxy/backend durations, and queue backlog peaks. Propose shaping/QoS adjustments only with owner approval, rollback, and re-testing under matching background load.

## 25. Scenario B — Host UDP Drops in Receive Queue, Zero WAN Loss

**Context:** A Linux RTP/UDP receiver sees sequence gaps even though server NIC PCAP captures every expected datagram.

**Hypothetical evidence:**

```text
BEFORE UdpRcvbufErrors=10, UdpInErrors=15
AFTER  UdpRcvbufErrors=34, UdpInErrors=39
APP    receiver missed 24 datagrams during same 10s
NIC    rx_dropped unchanged
CAPTURE server NIC: all 100 expected UDP datagrams observed
```

**Inference:** `UdpRcvbufErrors` rose by **24** and `UdpInErrors` rose by **24**, likely counting **the exact same events across overlapping counters**—do not add them to 48. App missing 24 datagrams while NIC PCAP shows all 100 supports loss **past the capture hook, at or before socket/app delivery**, subject to verifying headers/sequences, capture drops, and namespace/hooks.

**Next steps:** Process read rates, UDP socket buffers, CPU/softirq, receive queues, local firewall/eBPF drops, and socket-side telemetry. Do not blindly raise `net.core.rmem_max` on production before evaluating memory limits, load, and whether the app can process datagrams within deadlines.

## 26. Scenario C — Counter Drops After NIC Reset, Not "Negative Loss"

**Context:** A VM NIC reloads its driver between snapshots. A post-reload GET succeeds after earlier link instability.

```text
BEFORE:
  boot_id=A, netns=N, ifindex=3
  eth0 rx_packets=9,890,000; tx_dropped=115
AFTER:
  boot_id=A, netns=N, ifindex=3
  eth0 rx_packets=1,050; tx_dropped=1
  journalctl: driver reset + carrier down/up during test
```

**Inference:** Matching `boot_id`/`netns`/`ifindex` is **insufficient** when driver/hardware counters reset. Falling `rx_packets` signals a broken counter epoch—**never compute `delta = −9,888,950`** or add 2³². Mark the comparison **`INVALID_DELTA`**.

**Next steps:** Check driver/kernel logs, `ethtool` reset scope, link flap timestamps, and rollout events; take a fresh baseline **after the reset** and test in a stable authorized window. Never reset the NIC again just to get "clean" counters.

## 27. Scenario D — Two Snapshots Share Name `eth0` Across Different Namespaces

**Context:** An operator captures `before` inside Pod A and `after` from the host root namespace. Both call their interface `eth0`.

```text
BEFORE:
  netns=net:[4026533001], eth0 ifindex=10, address=10.10.1.23
AFTER:
  netns=net:[4026531993], eth0 ifindex=2, address=10.5.0.12
COUNTERS:
  before rx_dropped=80
  after rx_dropped=3
```

**Inference:** The two captures measured **different objects**; subtracting yields a meaningless `-77`. Never edit CNI/firewalls from this diff. Confirm whether the app uses a Pod netns, sidecar, `hostNetwork`, or VRF, and capture **both phases in the identical context**.

**Next steps:** `readlink /proc/self/ns/net`, app PID namespace, authorized Pod/`veth` mapping, CNI/eBPF hooks, and route lookups in the real namespace. Never enter unauthorized workload namespaces.

## 28. Scenario E — TCP SYN Retransmissions Climb Yet Netdev Shows Zero Drops

**Symptom:** An HTTPS client intermittently fails to connect. 10-second before/after snapshots show `TcpExtTCPSynRetrans` (where supported) rising by 4; `eth0 tx_dropped` and driver TX errors stay flat.

**Evidence:** Client PCAP shows SYNs transmitted and retransmitted, **zero SYN-ACKs**. No HTTP status exists because TCP never completed.

**Scoped inference:** The kernel retried SYNs; there is no proof packets dropped **in `eth0` egress counters**. Still, SYNs could be blocked at a firewall/router, lost on WAN, hit an unlistening server, hit a saturated server SYN backlog, or lose SYN-ACK on the return path.

**Next steps:** Capture the exact TCP 5-tuple at client, gateway, server ingress, and return path. Check server listeners, SYN-ACK egress, NAT mappings, firewall drop logs, and `TcpExtListenOverflows`/`ListenDrops` if applicable. **Never insert an allow-all rule** just to make SYN-ACK appear.

## 29. Scenario F — Route Changes Mid-Window, Breaking Test Control

**Context:** Client has dual uplinks/VPN. Before snapshot:

```text
default via 10.0.0.1 dev eth0 metric 100
ip route get 198.51.100.20 => dev eth0 src 10.0.0.42
```

A failover triggers mid-test; after snapshot:

```text
default via 10.1.0.1 dev tun0 metric 50
ip route get 198.51.100.20 => dev tun0 src 10.1.0.42
```

`eth0` shows zero `tx_dropped` increase while the GET times out. **Never conclude "eth0 didn't drop packets so upstream app is broken"**, because traffic shifted to `tun0`. Before and after differ in route, interface, source, and NAT, so `eth0` counters no longer cover the request.

**Next steps:** Save routes/policies/tables + per-request source, app socket local address, `journalctl` route/VPN link events, and counters on `tun0` and the gateway. Repeat the control check only once paths stabilize with authorization; never pin metrics/routes just to fake constancy.

## 30. Scenario G — Nftables Drop Counter Rises, Yet for a Different Flow

**Context:** A Linux firewall host carries heavy mixed traffic. A rule blocking Internet TCP/22 increments by 200 packets during your window while you run a valid HTTPS GET on TCP/443.

**Inference:** That rule counts **SSH packets** (if matching per config), not evidence that HTTPS dropped. Inspect the rule's source/destination/protocol/port matchers, chain hook/priority, zone/interface, timestamps, and counter identity rather than reacting to the word "drop" and a rising count.

**Next steps:** If the GET fails, look for rules/flow logs/policies matching **client→server TCP/443 and return SYN-ACK** in the right namespace and interface. `nft list ruleset` may lack counters on rules without `counter` statements; never declare the whole firewall "has no drops."

**Safe practice:** Never inject temporary `counter` rules, enable log-all, or zero existing counters without approval and impact review—doing so alters policy order and adds log/CPU load.

## 31. Scenario H — Conntrack Count Low at End Still Allows Mid-Test Saturation

**Context:** A Linux gateway sets `nf_conntrack_max=262144`; before and after snapshots read `nf_conntrack_count` at 110,000 and 105,000. The investigator says "the table never filled." Meanwhile, gateway monitoring recorded count hitting max mid-window alongside kernel table-full logs and `conntrack -S` insertion failures.

**Inference:** `nf_conntrack_count` is a **gauge**, not a high-water mark; endpoint snapshots cannot disprove a mid-window peak. `nf_conntrack_max` is a cap, not dropped connections. If `insert_failed`/`drop` climbed, verify exact semantics and namespace/zone.

**Next steps:** Review conntrack occupancy time series, flow churn, NAT tuples, timeout policies, node CPU/softirqs, and gateway logs. **Never flush conntrack or arbitrarily raise max** in production to test: that risks memory exhaustion and breaks active flows.

## 32. Scenario I — PMTU: TCP Handshake Succeeds, Large Response Hangs

**Context:** Small `GET /health` returns 200, while large responses over VPN hang. `eth0 rx_dropped` stays flat. `TcpRetransSegs` climbs; server PCAP shows large data segments retransmitting, while firewall logs show **ICMPv6 Packet Too Big (Type 2, Code 0)** or IPv4 **Fragmentation Needed (Type 3, Code 4)** blocked.

**Inference:** Strong evidence of a **PMTU black hole** driven by tunnel overhead and ICMP filtering—not random packet loss across all packet sizes. `rx_dropped=0` on one NIC never rules out intermediate router PMTU drops.

**Next steps:** Record IPv4/IPv6, tunnel MTU, TCP MSS in SYN, DF/packet sizes, quoted original packet in ICMP, return ICMP source/destination, and app/curl timings. Owners can review ICMP/MTU/MSS per design; never slash host-wide MTU unilaterally, and never treat TCP SYN success as proof large payloads will pass.

## 33. Scenario J — Backlog=0 Before and After, Yet Queue Spiked Mid-Test

**Context:** A voice gateway handles multiple streams. Two `tc -s qdisc` snapshots 20 seconds apart both show `backlog 0b 0p`. Yet RTCP/media jitter spiked and time-series telemetry logged a 500-packet backlog for 4 seconds during a backup burst.

**Inference:** `backlog` is an **instantaneous gauge** that can drop back to 0 by both endpoints despite a large spike between them. Claiming "no queueing occurred" from two gauges is wrong. If qdisc `dropped`/`overlimits` rose, verify class semantics and confirm no qdisc replacement occurred.

**Next steps:** Inspect per-second qdisc class counters, rates/DSCP, queue depths, lab RTT under load, app jitter-buffer late discards, and background load. For latency-sensitive media, never raise buffers or network-wide priorities without evaluating fairness and policy.

## 34. Scenario K — TCP Retransmissions Rise Alongside API p99, Yet Backend Is the Main Cause

**Context:** Client API p99 hits 1.5 s while aggregate host `TcpRetransSegs` rises by 20 over 1 minute alongside concurrent backup jobs. A proxy trace for the exact request ID shows 500 ms upstream queue and 800 ms DB query; `client→proxy` TCP capture shows zero retransmissions for that request.

**Inference:** Rising global retransmit counters **do not prove** that request's p99 came from packet loss. App/backend wait evidence is far stronger for the traced request. Both coexisted: background flows experienced TCP recovery while the API request waited on the backend.

**Next steps:** Check app spans, upstream attempts, service/DB metrics, per-flow TCP captures, and clock alignment; when checking other failed requests, pull **exact request IDs and connections**. Never tune kernel TCP settings solely because an aggregate counter climbed.

## 35. Scenario L — tcpdump Reports Dropped by Kernel While App Receiver Got All Packets

**Context:** Server capture tool prints:

```text
100000 packets captured
105000 packets received by filter
5000 packets dropped by kernel
```

The receiver app tracks sequences and confirms **all 1,000/1,000 UDP test datagrams arrived**. An investigator cites 5% WAN loss from the 5,000 count.

**Inference:** `packets dropped by kernel` in `tcpdump` stats normally means **packets dropped in the capture collector path** (capture socket/buffer), not automatically on the network or in the app. `received by filter` and `captured` semantics vary by OS/libpcap and stage; never turn `5000/105000` into network packet loss.

**Next steps:** Narrow capture scope, adjust snaplen, capture ring buffer, collector CPU, interface selection, and offloads; verify via app sequence counters or a second capture tap. Never disable TLS or firewalls to "fix tcpdump drops."

## 36. Integrated Practice: Saving Baselines and Computing Controlled Deltas

### 36.1. Context and Permissions

In an **authorized lab**, you have a Linux VM, interface `eth0`, an HTTPS test server, and a UDP probe server. This exercise requires neither adding firewalls, disabling interfaces, nor injecting faults—only collecting metrics and running **one small approved probe**. You lack permission to read other workloads' data or decrypt live HTTPS; mark any inaccessible sources **`UNKNOWN`** rather than escalating privileges.

**Goals:** determine (a) whether config shifted during the interval, (b) which cumulative counters increased, (c) to what degree they can be attributed to the test flow, and (d) what follow-up packet/app evidence is needed.

### 36.2. Practice Sequence

1. Pick a **run ID** and create a protected evidence directory with `umask 077`.
2. Record inventory: `boot_id`, netns inode, `ifname`/`ifindex`, link kind/MTU, route/source to endpoint, and kernel/tool versions.
3. Run `snapshot-network.sh before eth0 ...` and inspect key command exit codes.
4. Confirm probe bounds: one read-only GET, max 12 s, no redirects; record timestamps, peer IP/source/exit code, and HTTP response.
5. Run `snapshot-network.sh after eth0 ...` in **the exact same context**. Stop subtraction if namespace/`ifindex` shifted.
6. Diff configs (routes/rules/MTU/qdiscs) separately from dynamic fields (lifetimes/backlogs/sockets).
7. Compute deltas on raw numeric netdev counters; check `/proc/net/netstat` by field name, `ethtool -S`, and `tc -s` if available.
8. Record baseline vs. incident per-request status/timing and packet/loss checks; never pin host-global counters on one GET amid background traffic.
9. Decide whether synchronized PCAPs or extra app logs are required; protect/seal evidence per policy.
10. Complete the conclusion template, open hypotheses, and authorized post-fix verification steps.

### 36.3. Illustrative Dataset: Not Live Machine Output

Assume before and after share the same `boot_id`, netns, `ifindex`, qdisc, and driver; elapsed time per `/proc/uptime` is **8.0 seconds**. During this window, **one GET** ran alongside background traffic.

| Source / Metric | Before | After | Delta or Observation |
| --- | ---: | ---: | --- |
| `eth0 rx_packets` | 200,000 | 202,400 | +2,400 |
| `eth0 tx_packets` | 150,000 | 151,200 | +1,200 |
| `eth0 rx_dropped` | 12 | 12 | 0 |
| `eth0 tx_dropped` | 5 | 8 | +3 |
| `tc qdisc dropped` | 20 | 31 | +11 |
| `TcpRetransSegs` aggregate | 90 | 94 | +4 |
| `UdpRcvbufErrors` aggregate | 0 | 0 | 0 |
| `ss -s` established sockets (gauge) | 25 | 27 | +2 live sockets, **not packets** |
| `tc backlog` gauge | 0 | 0 | 0 at both points, peak unknown |
| Probe GET | — | — | HTTP 200, total 0.42 s |

**Questions:** Average RX packet rate? Can we conclude the GET lost 3 packets? Why does `qdisc dropped +11` differ from `tx_dropped +3`? What does HTTP 200 mean?

**Solutions:**

- `rx_packets` rose `2,400 / 8 =` **300 packets/s aggregate**.
- `tx_packets` rose `1,200 / 8 =` **150 packets/s aggregate**.
- `rx_dropped=0` does not clear upstream packet loss; that metric simply didn't rise.
- `tx_dropped=+3` and `qdisc drop=+11` sit at **two separate accounting points**; never sum them to 14, and never say 14 GET packets were lost.
- `TcpRetransSegs=+4` is aggregate. Per-flow captures/`ss` and app logs are needed to tell whether it hit GET or background traffic.
- `ss established +2` is merely the change in **point-in-time socket count**, not total connections opened during the window; many sockets could open/close in between.
- `tc backlog=0` at both ends **does not rule out** mid-test queue spikes under load.
- GET returned HTTP 200 in 0.42 s on the test endpoint; confirm body/service contracts before claiming full business success.

### 36.4. Control Check with a Small UDP Probe

If lab rules allow, send UDP from client to receiver via `iperf3 -u -b 1M -l 1200 -t 10`. Record receiver-reported unique datagrams and tool jitter/loss. Compare with:

- Kernel `UdpInErrors`/`UdpRcvbufErrors` in **the exact receiver namespace**.
- Receiver host interface RX errors/dropped and driver ring stats.
- App/RTP sequence gaps if testing real RTP.
- Sender/receiver packet header captures if needed and authorized.

**Never compare 1% `iperf3` receiver loss with `0/10` ICMP `ping` loss to claim one tool is lying**: they test different protocols, sizes, rates, and times. If the UDP app misses datagrams while NIC captures catch every one, investigate receive buffers and app read rates before blaming WAN loss.

### 36.5. Control Check After an Approved Change

Suppose the system owner confirmed a bad QoS policy and deployed a fix **in a maintenance window**. The investigator opens a **new run ID** (never overwriting the old one), captures before/test/after identically, records config revision/owner/rollback, and compares:

| Dimension | Before Fix | After Fix | Control Conditions |
| --- | --- | --- | --- |
| User-facing HTTP latency | p95=500 ms | p95=120 ms | Same endpoint, method, background load |
| Qdisc drops/interval | +250 | +5 | Same qdisc class/counter epoch |
| Interface errors/interval | 0 | 0 | Same NIC/driver |
| TCP retrans/interval | +30 | +3 | Comparable background load and per-flow check |
| Result | Slow / occasional timeout | Completed | Verified request IDs and timestamps |

Numbers are illustrative. Improved metrics **do not prove** the single change caused the improvement if background traffic or routes shifted. Run multiple repeats in lab, keep configuration diffs, and confirm rollback procedures.

## 37. Review Exercises with Solutions

### Exercise 1 — Why Doesn't a Huge Counter Mean a Fresh Fault?

`rx_dropped=100000` at 10:30; no 10:05 baseline exists. **Answer:** Cumulative counter; unknown when it rose, which interface/driver epoch it spans, or which traffic drove it. Take before/after snapshots in the right window and verify context.

### Exercise 2 — Computing Delta and Rate

`tx_packets` climbs from 50,000 to 51,600 over 8 seconds. **Answer:** Delta = 1,600; average rate = **200 packets/s** on that counter source.

### Exercise 3 — What to Do When a Counter Decreases?

`rx_packets` was 900,000 before, 100 after, and kernel logs show a NIC reset. **Answer:** `delta=INVALID`, counter epoch changed. Capture a fresh post-reset baseline; never report `-899,900` packets.

### Exercise 4 — Is Matching `boot_id` Enough?

`boot_id` matches, netns inode differs, interface name is `eth0` in both. **Answer:** No; the two snapshots inspect two different network stacks. Do not subtract; verify the app's real namespace/context.

### Exercise 5 — Same Netns, Different `ifindex`

`eth0` had `ifindex` 2 before and `ifindex` 8 after. **Answer:** Suspect interface recreation/rename and changed counter identity; inspect link logs and start a new run.

### Exercise 6 — Same `ifindex`, Driver Reset

`boot_id`/netns/`ifindex` match, yet `ethtool` logs show counter reset. **Answer:** Still invalid to subtract cumulative counters across a reset; `ifindex` alone does not guarantee epoch continuity.

### Exercise 7 — Can Netdev `tx_drop` and Qdisc `drop` Be Summed?

Over 10 seconds `tx_dropped +3`, `tc dropped +11`. **Answer:** Never sum mechanically; they sit at different stages/definitions and may overlap; verify exact qdisc/driver semantics.

### Exercise 8 — Qdisc Backlog Is 0 at Both Endpoints

An app suffered a mid-test jitter spike. **Answer:** `backlog` is a gauge that can peak and drain back to 0. Use time series and packet timestamps rather than ruling out bufferbloat.

### Exercise 9 — Does `rx_drop=0` Prove Zero Packet Loss?

Server `rx_dropped` stayed flat while client UDP timed out. **Answer:** No; packets can drop upstream, at firewalls/receive buffers/OS, or fail inside the app. Use per-flow sequences and multi-point captures.

### Exercise 10 — UDP Receiver Misses 20, `UdpRcvbufErrors +20`

**Answer:** Supports socket receive-buffer overflow in the interval, yet global counters can mix flows and app misses have other causes; check NIC PCAP, app sequences, and host CPU.

### Exercise 11 — `TcpRetransSegs +50`, One Test GET Returns 200

**Answer:** Unclear whether retransmissions belonged to the GET; counter is global across sockets. Per-flow captures/`ss`/logs are needed to attribute.

### Exercise 12 — Does TCP ACK Mean the Server Processed HTTP?

Client PCAP shows server TCP ACKed all request bytes, yet HTTP timed out. **Answer:** ACK confirms TCP byte receipt only, not HTTP handler execution or response generation.

### Exercise 13 — Permission Denied on `nft list`

`nft list ruleset` exits 1. **Answer:** That data source is **unobserved**—never record "no firewall" or "rule counter 0." Save `stderr`/exit code and request read permissions.

### Exercise 14 — Missing `ethtool`

Host lacks `ethtool`; script logs command not found. **Answer:** Tool unavailable does not mean NIC has zero drops. Inspect `ip -s link`/sysfs or ask the owner for authorized tooling.

### Exercise 15 — Route Changed Between Before and After

Before used `eth0`; after defaulted via `tun0`. **Answer:** The measurement is no longer a controlled comparison on the same path; check VPN/route events and capture on the live interface.

### Exercise 16 — `tcpdump` Reports Kernel Capture Drops

`tcpdump` logs 2,000 dropped by kernel while the receiver app confirms all UDP datagrams arrived. **Answer:** Collector capture path dropped packets, not WAN loss. Rely on app sequences and captures elsewhere.

### Exercise 17 — Converting bytes/s to Mbit/s

`tx_bytes` rises by 2,000,000 bytes in 4 seconds. **Answer:** \(2\,000\,000\times8/4=4\,000\,000\) bit/s = **4 Mbit/s** average per that counter, not necessarily app goodput.

### Exercise 18 — Can You Sum `UdpInErrors` and `UdpRcvbufErrors`?

Both climb by 10 in the interval. **Answer:** No; one event can increment multiple counters; verify kernel semantics rather than claiming 20 lost packets.

### Exercise 19 — GET Returns HTTP 200 Yet Body Is Incomplete

Client logs 6/10 KB transferred then RST. **Answer:** Status 200 headers arrived yet transfer failed mid-body; check framing, TCP FIN/RST, and client exit status rather than stopping at HTTP 200.

### Exercise 20 — 100 ms Congestion Spike

Before and after qdisc backlogs are both 0 while app timed out. **Answer:** Two endpoint snapshots miss transient events; use near-real-time sampling, PCAPs, or traces.

### Exercise 21 — DNS Changes Mid-Test So GET Hits a New Peer

Before DNS returned IP A, after returned IP B. **Answer:** Timings and counters can shift across CDNs/regions/routes; never compare as identical endpoints without tracking resolved peer and source.

### Exercise 22 — Conntrack Count Looks Low Before and After

Gateway count is 100,000 before and 90,000 after, yet monitoring shows a ceiling hit and rising `insert_failed` mid-window. **Answer:** Endpoint gauges never disprove mid-window peaks; use time series + conntrack stats/logs without flushing state.

### Exercise 23 — Firewall ALLOW Counter Climbs

Nftables allow packets rose by 100, yet the app still timed out. **Answer:** `ALLOW` on one hook never guarantees replies return to the client; check NAT, return path, downstream firewalls, and server app.

### Exercise 24 — IPv6 Routes/MTU and Large Responses

Small HTTPS GET works, large responses hang, and ICMPv6 PTB is blocked. **Answer:** Suspect PMTU black hole rather than random loss. Inspect ICMPv6 Type 2, tunnel MTU, TCP MSS, and packet sizes.

### Exercise 25 — Post-Approved-Change Verification

After a policy fix, one GET succeeds. Enough to mark "resolved"? **Answer:** No; execute a new run ID with before/after on the same workload/time/path, check counters and app SLOs, verify rollback readiness, ensure sibling flows stay healthy, and repeat as needed.

## 38. Operational FAQs

### 38.1. Should We "Reset Counters to 0" Before Running a Test?

**No.** Simply capture `before` and `after` and compute deltas; resetting driver stats, iptables/nft counters, conntrack, or interface states destroys evidence, disrupts active flows, and breaks epoch continuity. If a counter naturally wraps or resets, document it and re-measure once the cause is clear.

### 38.2. Must Both Snapshots Happen in the Exact Same Second?

No; they must cover **the exact same target, counter epoch, and window** bracketing the probe. Record monotonic elapsed time and UTC timestamps for log alignment. If a probe lasts only tens of milliseconds, snapshots lack time resolution: supplement with timestamped captures/traces.

### 38.3. What Minimum Set of Files Should Be Saved?

At minimum: metadata (`boot_id`/netns/interface/UTC/uptime), addresses/routes/rules, before/after netdev counters, hypothesis-relevant protocol/driver/qdisc counters, probe logs with peer/exit code/timings, and background traffic notes. **Avoid hoarding unneeded sensitive data**; collect enough to prove the point while minimizing exposure.

### 38.4. What If the Script Encounters Permission Errors?

Keep the command, `stderr`, and exit code; analyze whatever sources succeeded. If critical rules or NIC counters failed permissions, ask the owner for read-only outputs from the right namespace/hook. **Never treat error output as `0`** and never escalate privileges outside scope.

### 38.5. `before` and `after` Files Differ on Timestamps—Did Config Change?

Not necessarily. `BEGIN_UTC`, route lifetimes, IPv6 temporary preferred lifetimes, neighbor states, and socket counts naturally change over time. Separate **static config** (next-hop/metric, MTU, DNS servers, qdisc type/rules) from dynamic state; when diffing JSON, check specific keys and semantics instead of raw file diffs.

### 38.6. Does `rx_dropped` on a Physical Interface Reflect All Pod Packet Loss?

No. Pods traverse `veth`, CNI/eBPF policies, overlays, host firewalls, socket buffers, and remote hops. Drops can occur before or after physical NIC stats, or on the peer. Verify network namespaces, datapath hooks, interfaces, and per-flow packet paths.

### 38.7. Are Rising Global Counters During a Failed Test Causal Proof?

No. Background traffic can drive them. That is **temporal correlation**, requiring corroboration via per-flow counters, PCAP/sequences, request IDs, rule hits, and control runs. A counter labeled "error" may also track events unrelated to app timeouts.

### 38.8. Qdisc and NIC Counters Disagree—Is the System Broken?

Not necessarily. `tc` counts at the queueing discipline; `ip -s`/driver stats count per device semantics. Packets can drop ahead of the NIC or pass the qdisc and drop elsewhere; some counters overlap. Know each hook/queue/driver/source rather than forcing numbers to match.

### 38.9. Can We Measure End-to-End Loss from Rising `TcpRetransSegs`?

It measures only **retransmission events per kernel accounting**, not end-to-end network loss. Retransmits come from lost data, lost ACKs, reordering, or spurious recovery, and other flows share the counter. Per-flow SEQ/ACK/two-sided captures isolate where loss happens.

### 38.10. What If the Probe Succeeds While Users Still Report Failures?

Check differences in **time of day, region/CDN IP, client source, network path, VPN/SSID, protocol, payload size, authentication, background load, and app state**. A tiny `GET /health` may fail to reproduce large payloads, streaming, or DB writes. Never force config edits just because a synthetic probe passed.

### 38.11. Should We Save a PCAP on Every Snapshot?

Not required. PCAPs add overhead and data-exposure risk. Capture only when packet-level correlation is needed and authorized; bound interface, filter, `snaplen`, duration, packet count, and retention. If qdisc drop deltas suffice for an initial hypothesis, skip capturing.

### 38.12. Does Hashing Evidence Files Solve Security Concerns?

Hashes like SHA-256 verify **file integrity**, not confidentiality, and do not prove provenance without chain-of-custody metadata. When required by process, compute hashes on authorized artifacts and store manifests securely while independently enforcing **encryption, access controls, redaction, and retention**. Never attach raw files containing IPs/secrets to public tickets just because they are hashed.

## 39. Before–After Investigation Report Template

Fill out the report so another engineer can reproduce the **exact scope**, know which metrics were truly measured, and see the conclusion's limits.

```text
Incident ID / run ID:
Operator role / authorized scope:
Service=NETWORK_TROUBLESHOOTING; affected client/application:
Symptom + UTC/timezone timestamp + site/region:
Client host/container, kernel, boot ID, netns inode:
Interface name + ifindex + link kind, VLAN/VRF/VPN:
Route/source/peer IP, IPv4/IPv6, DNS A/AAAA if relevant:
Transport and application protocol (ICMP/TCP/UDP/QUIC/TLS/HTTP/gRPC):
Hypothesis and what observation would falsify it:
Test target, method, payload/packet size, rate, and request count:
Timeout, duration, allowed traffic budget, and stop conditions:
Background traffic/load and clock sync/offset:
Snapshot BEFORE start/end UTC and monotonic uptime:
Snapshot AFTER start/end UTC and monotonic uptime:
Sources captured: ip addr/route/rules, sysfs, ethtool, tc,
  /proc/net/snmp/netstat, ss, nft/conntrack (when authorized):
Failed commands and EXIT_CODE/stderr:
Identity/counter epoch verified or INVALID:
Config differences (source, route, MTU, policy, qdisc):
Counter before/after/delta/rate, units, and semantics:
Gauge values/time series if present; peak vs. endpoint snapshots:
Probe result: peer, exit code, HTTP/gRPC status, and timing:
Per-flow packet/sequence/ACK evidence, capture location/drop stats:
App/server/proxy logs and request ID correlation:
Last point where packet was seen and next boundary where absent:
Observations, supported hypotheses, untested alternatives:
Evidence retention/permission/redaction/hash policy:
Owner, approved intervention, rollback, and post-change validation:
Conclusion confidence and missing evidence:
```

### 39.1. A Strong, Properly Scoped Conclusion

> "In run `INC-2026-0123-01`, both snapshots on the Linux host shared the same boot ID, network namespace, and interface `eth0`. The route to the test backend remained via `eth0`, and `tc qdisc` kept the same type/handle. During the 8-second window bracketing one read-only GET, the qdisc `dropped` counter rose by 11 while `eth0 tx_dropped` rose by 3 and host-global `TcpRetransSegs` rose by 4. The GET returned HTTP 200 in 420 ms. Counters prove drop/retransmission events occurred on the host, yet **do not prove they hit the GET request** due to background traffic. Per-class qdisc counters, client/server TCP stream captures, and request IDs should be correlated when high latency reproduces."

This conclusion states **what was measured, where, over what duration, which variables held steady, and what remains unproven**. It also refrains from declaring full business success from an HTTP status alone.

### 39.2. An Unacceptable Conclusion

> "`rx_dropped` is 100000, so the network dropped 100000 packets today. Disable the firewall, reset the NIC, and flush conntrack to clear counters and retest."

Wrong because it lacks a baseline/time window, skips interface/epoch/flow verification, and proposes outage-inducing, state-destroying actions that wipe out evidence.

### 39.3. Ownership and Handoff

Specify who has permission to **read counters**, who owns **router/firewall/NIC/CNI/OS/app**, who approves changes, and rollback triggers. Diagnosticians may collect/compare evidence without production write privileges; findings remain valuable as long as boundaries and next steps are clearly documented. Never treat a lesson's `WRITTEN` status or a single snapshot as proof that a system has been QA-passed, published, or resolved.

## 40. Completion Checklist and Core Message

A session **capturing configuration and counters before and after a controlled test** meets quality standards when:

1. **Symptom is defined** with app, request/flow, location, time, protocol, and real path from DNS/IP/routing to TCP/TLS/HTTP.
2. **Falsifiable hypothesis is locked**, along with fixed variables, authorized endpoints, max duration/bitrate/requests, and stop rules.
3. **Boot/netns/interface identity is saved**, plus kernel/driver/context—never comparing container vs. host or recreated interfaces.
4. **Configuration is saved** including addresses, routes, policy rules, DNS, MTU/link, qdiscs, and firewall policies within scope/permissions.
5. **Counters are collected properly** across NIC, driver, qdisc, TCP/IP, UDP, and sockets/conntrack with sources/units/semantics—never mixing gauges and cumulative counters.
6. **BEGIN/END UTC and monotonic uptime are recorded** for each snapshot, exact probe timestamps, and command errors.
7. **Counter epochs are verified** before subtracting; unexplained decreases/resets/wraps are flagged `INVALID` rather than massaged.
8. **Valid deltas/rates are computed** from elapsed monotonic time and counter identity—never citing boot-to-now totals as test packet loss.
9. **Per-flow evidence is correlated** via packets/SEQ/ACK, client/server app logs, and request IDs rather than blaming one GET for global counters.
10. **Capture limits are checked**: snaplen, offloads, SPAN/kernel capture drops, NAT/proxies, alternate routes, and clock skew.
11. **Data is protected**: minimal collection, directory permissions, no tokens/credentials logged, and retention/redaction/hashing per policy.
12. **Competing causes are separated**: queueing, Wi-Fi, UDP socket overflow, PMTU, conntrack, TCP ACK loss, DNS/TLS, and proxy/backend/DB waits.
13. **Zero speculative infrastructure edits**: no flushing firewalls/conntrack, resetting NICs, zeroing counters, editing qdiscs/sysctls, or saturating links just to "see errors."
14. **Post-change verification is planned** under owner approval: new run ID, identical endpoint/workload, fresh baselines/counters, app outcome checks, and rollback readiness.

**Bottom line:** a counter has diagnostic value only when you know **which device, namespace, and processing layer it belongs to; when it was reset; over what window it climbed; and which packets or requests correlate with it**. Pairing **before/after configuration + counters + small controlled tests + per-flow logs/PCAPs** shrinks Linux network triage without causing extra disruption. That is the core discipline of **NETWORK_TROUBLESHOOTING**: measure, corroborate, form falsifiable hypotheses, and change nothing until evidence warrants it.
