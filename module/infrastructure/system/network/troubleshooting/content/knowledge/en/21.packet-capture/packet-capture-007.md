# Detecting Packets Dropped by the Capture Tool Itself

## Learning Objectives

In the **Packet Capture** chapter of the **NETWORK_TROUBLESHOOTING** module, a pcap file does not automatically contain every packet that crossed the observation point. When analyzing DNS, IP/routing, TCP, TLS, or HTTP, missing SYN-ACKs, ICMP Packet Too Big messages, DNS responses, or TCP segments can reflect **network packet loss**, yet they can equally mean **the capture pipeline itself could not keep up**.

This lesson trains a systematic workflow to detect and verify packet drops inside **SPAN/TAP, NIC/driver, kernel capture buffers, libpcap, userspace writers, and storage**. You will learn to combine diagnostic tools, logs, counters, packet captures, and multi-point cross-checks to isolate faults **instead of tweaking firewalls, routes, TCP stacks, or capture settings by guesswork**.

After this lesson, you will be able to:

1. Distinguish **network loss**, **capture loss**, intentionally filtered packets, snaplen-truncated payloads, and ring-buffer overwrites.
2. Describe the pipeline from **wire packet to pcap/pcapng** and pinpoint where packets can drop.
3. Interpret `packets captured`, `packets received by filter`, and `packets dropped by kernel` accurately per backend scope.
4. Use **delta counters**, packets/second (pps), CPU, NIC/driver stats, and capture duration to judge sample reliability.
5. Write **short, low-overhead, data-minimizing** capture commands, filters, and snaplens on Linux/macOS/Windows.
6. Distinguish Wireshark capture vs. display filters, `caplen`/`origlen`, TCP expert warnings, and `pcapng` metadata.
7. Compare independent capture points—even across NAT/proxies/tunnels—without falsely blaming routers or firewalls.
8. Write incident reports separating **measurement quality** from **network hypotheses**, stating clearly what remains unverified.

> **Principle:** "Packet absent from pcap" describes only the **saved dataset**; it does not prove the packet never crossed the network. Even `dropped by kernel = 0` does not guarantee complete capture.

## 1. First Question: Where Was the Packet Lost?

~~~text
Client A               Firewall R                   Server B
   |                        |                           |
   |------ TCP SYN -------->|----------- SYN ---------->|
   |                        |<-------- SYN-ACK ----------|
   |<------ SYN-ACK --------|                           |
~~~

If a capture at R shows SYN without SYN-ACK, competing explanations include:

- Server B never emitted SYN-ACK due to listener/backlog or internal processing.
- SYN-ACK dropped before reaching R due to routing, firewall, ACL, path loss, or an alternate return path.
- SYN-ACK traversed R, yet the **SPAN/mirror port failed to emit every copy**.
- The capture NIC, RX queue, driver, or kernel buffer overflowed.
- The capture filter kept only SYN, or the capture stopped before the reply arrived.
- The packet is in the file but hidden by a display filter, cut by short snaplen, or overwritten in a ring buffer.
- NAT, tunnels, or proxies altered addresses/ports so the analyst searched for the wrong tuple.

**Never conclude device R DROPPED a packet from a pcap missing SYN-ACK**, especially without checking whether the capture system itself suffered drops.

| Observation | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `tcpdump` reports `kernel dropped > 0` | Capture drops occurred per backend | That the missing SYN-ACK was one of them |
| NIC `rx_missed_errors` increases | Evidence NIC/driver missed packets | That the server failed to send |
| SPAN port discards increase | Mirror may be dropping **capture copies** | That production data-plane packets dropped |
| Packet has `caplen < origlen` | Record exists, payload truncated | That the whole packet dropped |
| Receiver got all data, pcap lacks segment | Capture is likely incomplete | That every hop is healthy |
| Zero kernel drops | Kernel reported zero in that specific counter | That no packets dropped upstream of the kernel |

Addresses in `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` below are **documentation ranges**; never run commands against unauthorized targets.

## 2. Capture Pipeline: Where Packets Can Drop

~~~text
Packet on the wire
    |
    v
SPAN/mirror/TAP/aggregator (if used)
    |
    v
Capture NIC RX queue / DMA ring
    |
    v
Driver, NAPI, softirq, and kernel
    |
    v
Capture socket / BPF filter and kernel buffer
    |
    v
libpcap / Npcap / BPF / capture backend
    |
    v
tcpdump / dumpcap / Wireshark / collector
    |
    v
Userspace decode/queue/writer, filesystem/disk
    |
    v
Retained pcap / pcapng file
~~~

Real pipelines differ across Linux `AF_PACKET`, macOS/BSD BPF, Windows Npcap, and network appliances. Endpoint captures skip SPAN; flows traversing eBPF/XDP, offload, or virtual interfaces hit different hooks.

| Stage | Mechanism Causing Missing Data | Reference Evidence |
| --- | --- | --- |
| **SPAN/mirror** | Oversubscription, single-direction mirror, sampling | Switch mirror counters/config |
| **TAP aggregator** | Aggregate input rate exceeds output or buffer | TAP/aggregation telemetry |
| **NIC RX** | Insufficient RX descriptors/buffers/rings | Driver missed/no-buffer counters |
| **Kernel softirq** | CPU/backlog cannot keep up with pps bursts | Kernel softnet/softirq metrics |
| **Kernel capture buffer** | Application cannot drain socket fast enough | Libpcap `dropped by kernel` |
| **User space** | Live decoding, stdout/SSH lag, slow disk writes | CPU, memory, write latency |
| **Storage** | Disk full/error, writer crash, file rotation | Writer logs, exit code, file timestamps |
| **Intentional limits** | BPF filter, snaplen, `-c`, timeout, sampling | Command and capture metadata |

**Never add layer counters together into one packet-loss total.** Counters overlap or count different objects; packets dropped at SPAN never reach the kernel capture socket to be counted there.

## 3. Distinguishing Four Causes of Missing Information

### 3.1. Real Network Packet Loss

A router, firewall, interface, or queue drops packets in the data path. Prove via hop logs/counters, reliable dual-end captures, or endpoint telemetry—not solely from gaps in one pcap.

### 3.2. Capture Drops

Packets reached or crossed the observation point yet went unrecorded due to SPAN/NIC/kernel/userspace limits. If capturing via a **mirror copy**, the production app may still have received every packet. If packets dropped at the endpoint's own NIC, the app itself may suffer too. Always state whether the collector sits **in the data path or on a mirror path**.

### 3.3. Packets Outside Capture Scope

Capture filter:

~~~text
tcp and host 192.0.2.20 and port 443
~~~

excludes UDP/53 DNS and ICMP PTB. Stopping after `-c 300`, a 15-second duration, or ring rotation also bounds scope. Never call out-of-filter or out-of-window packets "kernel drops."

### 3.4. Packet Present with Truncated Payload

~~~text
Original packet length (origlen): 1514 bytes
Captured length (caplen):         128 bytes
=> Packet record exists, though full bytes were not saved.
~~~

**`caplen` smaller than `origlen` does not prove network packet loss.** Short snaplen can suffice for TCP flags while cutting headers past tunnels/IPv6 extensions or omitting TLS/HTTP payloads.

## 4. Reading `tcpdump`/libpcap Exit Summaries Within Scope

Illustrative output:

~~~text
12450 packets captured
13210 packets received by filter
760 packets dropped by kernel
~~~

There is **no universal arithmetic identity across every OS** relating these numbers.

- **`packets captured`:** packets received/processed by `tcpdump` per its counter. Confirm final file integrity via writer status.
- **`packets received by filter`:** backend/filter count whose exact timing/meaning varies across Linux, BSD, Windows, versions, and capture modes.
- **`packets dropped by kernel`:** drops reported by the kernel capture mechanism, typically from socket buffer overflow when userspace lags. Values > 0 warn that the capture **may be incomplete**.
- **`packets dropped by interface`:** shown only on certain backends; if absent, record **N/A**, not `0`.

### 4.1. Why `dropped by kernel = 0` Is Not Enough

Packets can still drop at mirror switches, TAP aggregators, NIC RX rings, or drivers before the capture socket; or be excluded by filters, routed onto another interface, missed after capture exit, or overwritten in a ring. Some backends omit drop counters altogether. Zero applies strictly **to the specific kernel counter reported**.

### 4.2. Never Assume `received − captured = dropped`

~~~text
Example:
  13,210 received by filter
  12,450 captured
     760 dropped by kernel

Here the difference happens to be 760.
Do not treat this relationship as universal across backends.
~~~

Semantics, snapshot timing, and counter units differ. Record tool version, capture interface, filter, backend, and duration before interpreting. Also never sum per-NIC-queue counters if the driver already reports a separate aggregate.

## 5. Short Linux Commands That Print Exit Statistics

On Linux with GNU coreutils, send `SIGINT` on timeout so `tcpdump` prints its summary:

~~~bash
# Run ONLY on authorized hosts/interfaces and target IPs.
# 15 seconds or 300 packets, whichever occurs first.
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 300 -s 128 -B 4096 \
  'tcp and host 192.0.2.20 and port 443'
~~~

Explanation:

- `-n` disables DNS/service resolution to cut overhead.
- `-i eth0` must be the right interface; picking the wrong NIC invalidates findings.
- `-c 300` exits after 300 packets. Hitting 300 in 2 seconds leaves **no coverage at second 10**.
- `-s 128` caps saved bytes per packet; trailing truncation is not packet loss.
- `-B 4096` requests a kernel buffer typically in **KiB** on common Linux `tcpdump` builds; OS limits may adjust actual size.
- `timeout -s INT 15` is GNU syntax, not available identically on macOS/Windows.
- BPF keeps only TCP traffic for that host/port.

If the process is killed, crashes, or the backend prints no summary, write **not reported**—never assume zero drops.

### 5.1. Tailor Filters to the Question

To check TCP handshakes:

~~~bash
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 200 -s 128 -B 4096 \
  'tcp and host 192.0.2.20 and port 443 and (tcp[tcpflags] & tcp-syn != 0)'
~~~

**A SYN-only filter drops pure ACKs, DATA, and FINs without SYN.** Never use it to claim TCP data was lost.

To check ICMP Packet Too Big / Fragmentation Needed alongside TCP:

~~~bash
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 300 -s 160 -B 4096 \
  '(tcp and host 192.0.2.20 and port 443) or icmp or icmp6'
~~~

Adding `icmp or icmp6` widens captured volume; use only within approved scope and duration.

## 6. Read Delta Counters Rather Than Single Snapshots

~~~text
T0 = 02:10:00 UTC
NIC rx_missed_errors:    420
Kernel capture dropped:  50

T1 = 02:10:15 UTC
NIC rx_missed_errors:    780
Kernel capture dropped: 250

15-second delta:
NIC missed: +360
Kernel capture dropped: +200
~~~

**Valid conclusion:** both counters rose in the same interval. **Unproved:** that 560 distinct packets were lost; layers may overlap or define counters differently. If NICs/collectors restarted or counters reset between T0 and T1, deltas are invalid.

Track **pps, Mbps, packet size distribution, CPU softirq, RX queues, and disk write rate**, since small-packet floods drive extreme pps well below link bandwidth. Always bound the measurement interval—never compare multi-day cumulative counters against a 15-second capture.

## 7. Linux: Inspecting NIC, Driver, and Kernel Read-Only

All commands below are **read-only**:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# NIC packet/error/drop counters.
ip -s link show dev eth0

# Driver-specific counters and driver info.
sudo ethtool -S eth0
sudo ethtool -i eth0

# RX/TX ring configuration, not live ring occupancy.
sudo ethtool -g eth0

# Kernel stats; column layout depends on kernel version.
cat /proc/net/softnet_stat
cat /proc/softirqs

# Collector resource pressure.
uptime
free -h
df -h
~~~

Counters like `rx_missed_errors`, `rx_no_buffer_count`, `rx_dropped`, `rx_fifo_errors`, or per-queue metrics **vary by NIC and driver**. Check driver/vendor documentation rather than assuming fixed column meanings. `/proc/net/softnet_stat` hex columns vary by kernel version; **never treat column positions memorized from one kernel as universal**.

If NIC drops rise while libpcap reports `dropped=0`, drops likely occurred at the NIC/driver **before the capture socket**. Never run `ethtool -G` to resize rings, tweak `sysctl` buffers, or disable offload during observation.

## 8. Capture Filters vs. Wireshark Display Filters

**Capture filters** typically use BPF to decide which packets enter the file:

~~~text
tcp and host 192.0.2.20 and port 443
udp and port 53
icmp or icmp6
~~~

If the capture filter captures only TCP/443, missing UDP/53 DNS responses or ICMP Fragmentation Needed is **expected behavior**, not kernel drop evidence. To answer other questions, adjust the capture filter upfront.

**Display filters** merely choose which saved records appear in Wireshark:

~~~text
tcp.flags.syn == 1
tcp.analysis.retransmission
icmpv6.type == 2
~~~

If clearing the display filter reveals ACK/Data packets again, they were **hidden by display**, not lost during capture. Display filters can never bring back packets dropped by the capture BPF.

| Property | Capture Filter | Display Filter |
| --- | --- | --- |
| Applied | During capture before file write | When viewing saved packet records |
| Changes saved record count | Yes | No, unless exporting subset |
| TCP SYN example | `tcp[tcpflags] & tcp-syn != 0` | `tcp.flags.syn == 1` |
| DNS example | `udp port 53` | `dns` |
| Can change to view old records? | No | Yes |
| Counted as dropped by kernel? | Intentionally filtered packets are normally not counted as kernel-buffer drops | No |

**Never use BPF syntax in Wireshark display filters or vice versa.** In reports, quote both exact filters if used—never just write "filtered TCP."

### 8.1. Overlapping Counter Definitions

Capture backends count "packets received by filter" differently. Consequently, comparing Wireshark's **displayed** count directly against "received by filter" to compute drop rates is even more flawed. Know each metric's exact source, address family, interface, and window.

### 8.2. Exporting Displayed Packets Creates a Subset, Not Complete Evidence

Using Wireshark's **Displayed packets only** export produces a new file omitting records outside the display filter—an **intentional export subset**, not NIC/kernel packet loss. Track original file, exported file, and selection filter separately.

## 9. Snaplen, `caplen`, `origlen`, and Difference from Packet Loss

A packet can exist in the file with a **truncated payload**:

~~~text
Record #1254:
  Original packet length: 1514 bytes
  Captured packet length:  128 bytes

=> 1 packet record exists.
=> Bytes beyond 128 were omitted.
=> Does not prove wire packet loss.
~~~

Depending on the question, snaplen 96/128/160 bytes suffices for basic headers, yet **VLAN, IPv6 extensions, GRE/VXLAN, and TCP options** push transport headers past the cutoff. Before calling a packet malformed for missing MSS/flags, check snaplen and encapsulation.

### 9.1. When `-s 0` Helps and When It Doesn't

Modern `tcpdump` uses `-s 0` to request maximum capture length and keep essentially entire packets. While useful for deep dissection, it increases **disk throughput, CPU load, personal data exposure, and credential leaks**. Never default to full-payload capture on production.

### 9.2. TSO/GSO/GRO/LRO Alter Captured Packet Counts Relative to Wire

NICs and kernels can **segment outbound** or **coalesce inbound**:

~~~text
Host capture (pre-TSO segmentation):
  ~8 KiB TCP data buffer

Post-NIC segmentation on wire:
  Multiple IP packets sized to MTU/MSS
~~~

A host pcap record larger than MTU **does not prove** oversized packets hit the wire. GRO/LRO similarly merge inbound packets. Check **capture hook vs. offload**, NIC/driver settings, MSS, and an off-host wire capture when needed. Never disable offload just to make displays prettier.

### 9.3. Never Compare Total Interface RX to a Narrowly Filtered PCAP

If a NIC receives 100,000 packets in 15 seconds while a TCP/443 capture saves 3,000 packets, the 97,000 difference **is not 97,000 dropped packets**: it includes broadcasts, UDP, other TCP ports, and unmatched flows. Loss estimation requires a **same-scope denominator**.

## 10. Userspace Writers, I/O, and Ring Buffers

Printing every packet with `-vv` over stdout/SSH or live Wireshark dissection across many protocols slows userspace. If the app falls behind draining the capture socket, kernel buffers overflow. Writing directly to `-w` lowers per-packet overhead, though slow disks still bottleneck.

~~~bash
# ONLY when authorized; use secure paths and avoid overwriting live data.
# Max 15 seconds or 500 packets.
sudo timeout -s INT 15 tcpdump -ni eth0 \
  -c 500 -s 128 -B 4096 \
  -w /tmp/incident-capture.pcap \
  'tcp and host 192.0.2.20 and port 443'
~~~

`/tmp/incident-capture.pcap` illustrates an **authorized lab machine** only. Pcaps can reveal IPs, hostnames, internal addresses, tokens/cookies, or sensitive payloads; follow policy for storage paths, permissions, retention, and handoff. Never start unauthorized captures in production.

### 10.1. Frequent Flushing Costs Resources

Flags like `-U` (packet-buffered output) or `-l` (line-buffered stdout) help real-time viewing, yet add overhead depending on workload. Never combine live verbose printing, immediate flushing, and full payloads on high-speed links and then blame the network for drops.

### 10.2. Full Disk Truncates the End of the Session

If the writer hits **No space left on device**, I/O errors, or crashes, the file may stop at T+20s while the incident runs through T+50s. Never cite a file ending at T+20s to claim "the network stopped sending." Log **process exit status, free disk, writer errors, and final packet timestamp**, and never edit firewalls from a broken file.

### 10.3. Ring-Buffer Overwrite Differs from Capture Drops

Tools configured to keep three rotating `pcapng` files overwrite the oldest file. Early TCP SYNs vanish while late TCP DATA remains. That is **retention/rotation**, not kernel drops.

Document rotation policy, file count, sizes, start/end timestamps per file, and overwritten spans. Make no claims about overwritten intervals.

### 10.4. Fast Disk Writes Do Not Rule Out Drops

A collector writing fast to disk can still suffer **NIC RX missed** or **SPAN egress discards**. Larger buffers absorb bursts without fixing insufficient sustained throughput. Measure at the exact bottleneck layer.

## 11. Wireshark, `dumpcap`, `pcap`, and `pcapng`

Wireshark usually captures via backends like `dumpcap`/libpcap/Npcap. Its GUI shows capture stats, yet **not all OSes/backends report every drop metric**.

### 11.1. Pre-Start Capture Checklist

1. Verify **interface and direction** (endpoint NIC, VPN, SPAN/TAP).
2. Set **capture filter** matching the diagnostic question.
3. Choose snaplen covering headers while minimizing sensitive payload.
4. Bound duration, packet count, or file/ring size.
5. Verify disk capacity and file permissions.
6. Check collector CPU/PPS/driver telemetry beforehand.
7. Upon stopping, record dropped/received stats or **N/A if unreported**.

"No drop line shown in GUI" does not equal "0 dropped."

### 11.2. `pcap` vs. `pcapng` Metadata Differences

| File | Contains | Limitations |
| --- | --- | --- |
| **`pcap`** | Packet records, timestamps, `caplen`/`origlen`, link type | Usually lacks full capture-session drop counters |
| **`pcapng`** | Packet records, multiple interfaces, optional metadata | May include **Interface Statistics Block (ISB)**, not mandatory |
| CSV/text export | Exported fields | Loses metadata, interface info, and drop stats |
| Saved displayed subset | Display-filtered records | Does not represent full capture session |

A `pcapng` file **does not guarantee** an ISB or `ifdrop`/capture-drop stats exist. If absent, mark **unavailable**, never zero.

### 11.3. Reading Metadata with Available Tools

~~~bash
# Read-only commands on authorized capture files.
capinfos /tmp/incident-capture.pcap
capinfos -I /tmp/incident-capture.pcapng
~~~

`capinfos` and `-I` depend on the installed Wireshark build. Absence of drop metadata cannot disprove capture loss. Never install packages onto a troubled host if doing so alters software or permissions.

### 11.4. `dumpcap` in Lab

~~~bash
# Authorized vantage points only; replace interface and output path.
dumpcap -i eth0 -a duration:15 \
  -f 'tcp and host 192.0.2.20 and port 443' \
  -s 128 -w /tmp/incident-capture.pcapng
~~~

`dumpcap` can print stats on exit. `dumpcap`'s `-B` unit may differ from `tcpdump`'s; **read your installed version's help/manual** rather than copying buffer numbers blindly across tools.

## 12. Windows: Npcap and Adapter Statistics

Windows uses Wireshark/Npcap, Windows Packet Monitor, or OS-version-specific network tracing. Npcap drops and NIC adapter discards sit at **different layers**.

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# Read adapter counters without modifying config.
Get-NetAdapterStatistics |
  Select-Object Name, ReceivedBytes, ReceivedUnicastPackets, ReceivedDiscardedPackets, ReceivedPacketErrors

# Inspect active interfaces.
Get-NetAdapter |
  Select-Object Name, Status, LinkSpeed, InterfaceDescription

# If tracing is used in your environment, read status only.
netsh trace show status
~~~

Counter names and support vary across Windows builds and NIC drivers. `ReceivedDiscardedPackets` **does not equal** Npcap's `packets dropped by kernel`; take deltas and note each counter's scope. Mark missing fields N/A.

Some Windows versions support:

~~~powershell
pktmon help

# Only if your OS build supports read-only counter inspection:
pktmon counters
~~~

Never enable system-wide tracing, disable endpoint security/AV, or install new packet drivers just to "test" without authorization.

### 12.1. Wrong Adapter Selection Is Very Common

- VPNs route TCP through virtual adapters instead of Ethernet.
- Hyper-V/`vEthernet`, WSL, or loopback carry traffic absent from physical NICs.
- Proxy-configured apps open TCP to the proxy IP rather than the service IP.
- Wi-Fi driver offloads can alter capture behavior.

If packets do not appear on Wi-Fi while the app works, verify route, proxy, and actual interface before blaming capture drops.

## 13. macOS/BSD: BPF and Counters Differ from Linux

macOS/BSD lack `/proc/net/softnet_stat` and GNU `timeout` by default. Read-only checks:

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# en0 is an example interface; check routes first.
ifconfig en0
netstat -ib -I en0

# Check capabilities of the installed tcpdump build.
tcpdump -h
~~~

When authorized, cap packet count and **stop manually with Ctrl+C** at window end:

~~~bash
sudo tcpdump -ni en0 -c 200 -s 128 \
  'tcp and host 192.0.2.20 and port 443'
~~~

If traffic is light, `-c 200` may wait a long time; stop manually within your allowed window. Read exit summaries per the host's OS/libpcap rather than assuming Linux counter semantics.

## 14. SPAN/TAP: Drops Can Happen Before the Capture NIC Sees Anything

~~~text
Switch with multiple 1 Gbps source ports
            |
            v
Aggregated SPAN mirror traffic
            |
            v
1 Gbps monitor port
            |
            v
1 Gbps capture NIC
~~~

If mirrored traffic exceeds monitor port bandwidth or switch buffers, copies drop **inside the switch upstream of the collector**. The host can report `kernel dropped=0` while the file still misses frames.

Verify:

- Whether SPAN is ingress-only, egress-only, or bidirectional.
- Link speeds and aggregate mirrored PPS/Mbps.
- Switch mirror egress discard counters if available.
- Whether mirroring multiple ports creates duplicate frames.
- TAP aggregator buffer/drop statistics if used.
- Any sampling, truncation, policy, or hardware offload.

**Seeing only one direction in a capture does not prove a firewall DROPPED the reply.** Mirroring may cover one direction only. Even a physical TAP cannot guarantee complete files if the aggregator or capture NIC overflows.

### 14.1. Kernel Filters Cannot Recover SPAN-Dropped Packets

Tightening BPF reduces kernel/userspace load, yet cannot restore frames already discarded by the switch. Raising libpcap `-B` also cannot widen monitor-port bandwidth. Intervene at the layer where telemetry proves the bottleneck sits.

## 15. TCP Gaps and Wireshark Expert Warnings

Suppose a TCP pcap contains:

~~~text
TCP Seq 1000, Len 1000
TCP Seq 3000, Len 1000

Bytes Seq 2000..2999 are missing from the file.
~~~

This **proves only that the range was not recorded at the capture point**. Remaining possibilities: lost on the wire upstream; crossed the wire yet missed by NIC/kernel/collector; capture began mid-session; BPF filter excluded it; alternate NAT/tunnel/path; out-of-order arrival; or offload altering record boundaries.

Wireshark tags **TCP Previous segment not captured**, **TCP ACKed unseen segment**, and **TCP retransmission** are inferred from **visible packets only**. They do not directly prove a router or firewall dropped the packet.

### 15.1. TCP ACKs Are Supporting Evidence, Not a Wire Camera

If the receiver ACKs bytes whose DATA segments are absent from the pcap, suspect capture loss or an alternate path. Remember TCP ACKs track **byte sequences**, not individual physical packets when retransmissions, coalescing, or offload occur. Correlate connection, timestamp, and direction.

### 15.2. UDP Needs Application Sequence IDs in Lab Tests

UDP lacks TCP sequence numbers. Suppose a lab app sends message IDs:

~~~text
Sender IDs:    101 102 103 104 105
Receiver IDs:  101 102 103 104 105
Capture IDs:   101 102     104 105
~~~

The receiver got every ID while the pcap missed 103: **no evidence of loss to the receiver**—likely a capture miss, bad filter, or wrong vantage point. Never run synthetic UDP load tests on production without authorization.

### 15.3. Mirror Duplicates Are Not TCP Retransmissions

Multi-source SPAN can write **two copies of one frame** into a pcap. Distinguish using L2 direction, mirror source ports, IP/TCP sequence/flags, timing, and topology—never call every duplicate a genuine retransmission.

## 16. Comparing Two Capture Points Without Misattribution

~~~text
Client A --- Capture P1 --- Router R --- Capture P2 --- Server B
~~~

| P1 | P2 | Capture Health | Valid Level of Conclusion |
| --- | --- | --- | --- |
| Has SYN | Has SYN | Both points healthy on path | Evidence SYN reached both points |
| Has SYN | No SYN | P2 kernel dropped elevated | Cannot blame Router R yet |
| Has SYN | No SYN | P2 kernel 0, SPAN unverified | Could be missed at mirror/collector |
| Has SYN | No SYN | P1 & P2 verified healthy, R drop counter matches | Strong basis suspecting drop between points |
| No SYN | Has SYN | P1 NIC missed elevated | P1 incomplete; cannot conclude loss before P1 |
| P2 has SYN-ACK | P1 lacks SYN-ACK | Alternate return path or incomplete capture | Check NAT, routing, and two return-path points |

Prerequisites for valid comparison:

1. Record **UTC and clock offsets**, plus true start/end windows at each point.
2. Same protocol/connection, yet **5-tuples can change across SNAT/DNAT**; use conntrack original/reply tuples.
3. Across a TCP-terminating L7 proxy, those are **two distinct TCP connections**—never match byte sequences directly.
4. Ensure BPF filters match **pre- and post-NAT** addresses and the right interface/zone/VRF/tunnel.
5. Verify **SPAN/NIC/kernel/disk capture health at both points**, not just zero kernel drops.

Without verifying P2 capture completeness, absence of a packet at P2 **cannot pinpoint loss at R**.

## 17. Low-Impact Diagnostic Workflow

### Step 1 — Lock the Question

Record symptom, TCP/UDP/ICMP, both IP:ports, UTC time, NAT/VPN/proxy path, and exact target packet. E.g., "Did SYN-ACK reach gateway ingress?" instead of "Is the network losing packets?"

### Step 2 — Verify the Observation Point

Confirm whether you are capturing an endpoint NIC or SPAN/TAP, ingress/egress, interface/namespace/VLAN/VRF, and routing. Never assume `eth0` or Wi-Fi carries the app's flow.

### Step 3 — Take Baseline Counters

Read NIC/driver RX, switch mirror, softirq/CPU, PPS, and disk free with timestamps. Record **N/A** where a backend exposes no counter—never guess zero.

### Step 4 — Capture Briefly with Tight Filters

Pick BPF matching the question, header-sufficient snaplen, bounded duration/`-c`, and authorized output paths. Avoid live verbose output and needless full payloads.

### Step 5 — Check Summary Stats and File Integrity

Record captured, received, dropped; verify process exit, writer errors, final packet time, `caplen`/`origlen`, ring overwrite, display filter, and actual window coverage.

### Step 6 — Separate Drop Locations

SPAN discards → upstream of NIC; NIC RX missed → RX/driver; kernel dropped → capture buffer/userspace lag; writer I/O error → storage. Multiple bottlenecks can coexist and **must not be summed mechanically**.

### Step 7 — Cross-Check Independent Sources

If packets are still missing, check endpoint logs/traces or another capture point verified healthy, accounting for direction, NAT mappings, and UTC clocks. Check TCP ACK/retransmissions, or lab UDP app sequence IDs where suitable.

### Step 8 — Change Only the Proven Layer When Authorized

If you must enlarge rings/buffers, switch output mode, or adjust mirror/collector capacity, record baseline, owner, approval, canary, metrics, and rollback. **Never change firewalls/routes just because one pcap missed packets.**

## 18. Eleven Practical Scenarios

### Scenario A — Verbose Printing Spikes Kernel Drops

A 15-second capture printing `-vv` packets over SSH reports 1,200 kernel drops; `-w` to file on similar traffic reports 40. **Hypothesis:** live decode/stdout slowed userspace. Measure CPU, PPS, disk, and repeat under control—do not report 1,200 router packet drops.

### Scenario B — Kernel Zero, SPAN Drops Rising

A switch mirrors two 1 Gbps ports onto one 1 Gbps monitor port; switch mirror discards rise while kernel reports zero drops. **Interpretation:** packets dropped upstream of the capture NIC. Raising `tcpdump -B` cannot recover switch-discarded copies.

### Scenario C — NIC Missed Rising, Kernel Zero

Collector NIC RX missed increments during bursts while libpcap `dropped=0`. **Interpretation:** suspect NIC/driver drops upstream of the capture socket; check queues/softirq/pps rather than blaming the WAN.

### Scenario D — BPF Saves Only SYN

BPF `tcp[tcpflags] & tcp-syn != 0` produces a file with zero pure ACKs or DATA. **Interpretation:** the filter excluded them by design, not capture loss.

### Scenario E — Display Filter Hides Records

Wireshark filters `tcp.flags.syn == 1` on a 5,000-record file. **Interpretation:** clear the display filter to see actual retained packets; displayed count ≠ captured count.

### Scenario F — Snaplen 96, `origlen` 1514

Wireshark lacks bytes to dissect TLS. **Interpretation:** record exists with truncated payload—not network loss. Raise snaplen only with justification and authorization.

### Scenario G — `-c` Stops Before the Fault

Capture `-c 300` exits at T+2s while the error hits at T+12s. **Interpretation:** the file does not span the incident and cannot prove T+12s drops.

### Scenario H — Host Capture Shows 8 KiB TCP Buffer on MTU 1500

TSO/GSO/GRO are active. **Interpretation:** host capture records need not match physical wire frames; verify offload and capture point.

### Scenario I — Ring Overwrites Initial SYN File

`dumpcap` retains the three newest files; SYN was in an overwritten file, leaving only DATA. **Interpretation:** missing due to retention policy, not kernel drops.

### Scenario J — Disk Full Stops Writer

Disk fills at T+20s and capture stops; app fails at T+30s. **Interpretation:** capture was dead at T+30s. Check writer exit/logs and disk metrics rather than blaming a firewall.

### Scenario K — Backend Received Everything, SPAN PCAP Misses TCP Segment

SPAN capture lacks Seq 2000..2999 while backend logs and app checksums confirm full receipt. **Interpretation:** suspect capture miss, wrong filter, or alternate point; verify connection and timestamps—no evidence of network loss to backend.

## 19. Capture-Quality Assessment Report Template

~~~text
Incident ID / investigator:
UTC time and impact window:
Flow protocol/source/destination IP:port:
Capture host, OS/kernel, tool/version/backend:
Interface, network namespace/VRF/VLAN:
Source: endpoint NIC / SPAN / TAP / aggregator:
SPAN source/direction/capacity/counters:
Verbatim capture BPF filter:
Wireshark display filter (if used):
Snaplen and caplen/origlen of key packets:
Capture duration, packet limit, actual start/end:
Output stdout/pcap/pcapng/ring, file retention:
Kernel buffer size, if known:
Packets captured:
Packets received by filter:
Packets dropped by kernel:
Packets dropped by interface:
Counters N/A or not reported:
NIC RX errors/missed/no-buffer T0/T1:
Softirq/softnet T0/T1 if supported:
CPU, PPS, Mbps, disk free/write rate:
Writer exit status, file integrity, I/O errors:
Pcapng Interface Statistics Block present/absent:
Timestamps and clock offset across points:
NAT mapping, proxy/tunnel, and return path:
Missing TCP/UDP segments and corroborating sources:
Observations E1/E2/E3, hypotheses H1/H2:
Next low-impact measurement and authorization:
Baseline/canary/rollback if modifying capture config:
Capture quality conclusion:
Separate network packet-loss conclusion:
~~~

### 19.1. Sample Conclusion

> In the 02:10:00–02:10:15 UTC window on `eth1`, `tcpdump` recorded 12,450 packets captured and 760 packets dropped by kernel; NIC RX missed counters also climbed. Because **the `eth1` capture sample is incomplete**, absence of a SYN-ACK in this file does not prove a router or firewall DROPPED it. Cross-check endpoint logs and another verified capture point before altering routing or firewalls.

**Separate two questions:** is the measurement reliable enough for inference, and where is the network fault actually proven? Never merge both into a blanket "the network dropped packets."

## 20. Self-Assessment Exercises with Answers

### Exercise 1 — Do Kernel Drops Mean Router Drops?

`tcpdump` reports 500 dropped by kernel. Can you write "the router dropped 500 packets"?

**Answer:** no. That is the host capture backend's drop counter, not the router's.

### Exercise 2 — Do Zero Kernel Drops Prove Complete Capture?

Kernel reports zero, yet switch SPAN mirror discards increased.

**Answer:** no. The mirror can discard packets upstream of the NIC, where the kernel cannot count them.

### Exercise 3 — Delta Counter

Kernel dropped rises from 120 to 240 in 30 seconds with no resets. Average rate?

**Answer:** +120 packets, averaging **4 packets/s** per that counter.

### Exercise 4 — `caplen` Differs from `origlen`

Record has `caplen` 128, `origlen` 1514. Was a packet lost?

**Answer:** the record exists with truncated payload; no evidence of network packet loss.

### Exercise 5 — Why Is ICMP Missing?

Capture BPF selected only TCP/443 while investigating ICMP PTB.

**Answer:** the filter intentionally excluded ICMP; use an appropriate capture/log.

### Exercise 6 — BPF vs. Display Filter

Wireshark shows only SYN because a display filter is active. Could the file still hold ACKs?

**Answer:** yes. Display filters only hide records, unlike capture filters that exclude during capture.

### Exercise 7 — `-c` Cap

Capture stopped after 300 packets at T+2s; failure hit at T+12s. Can you conclude the network sent no reply at T+12s?

**Answer:** no. Capture stopped before the error occurred.

### Exercise 8 — Can RX Missed and Kernel Dropped Be Summed?

NIC missed rose 360, kernel dropped rose 200. Is total unique loss definitely 560?

**Answer:** no. Counters can overlap or measure different scopes.

### Exercise 9 — Wireshark Missing Segment

Does "Previous segment not captured" prove a router DROP?

**Answer:** no. It states only that the segment is absent from the pcap—due to capture loss, filters, routing, offload, or genuine packet loss.

### Exercise 10 — Offload

Host pcap shows an 8 KiB TCP buffer on an MTU 1500 interface. Were 8 KiB frames definitely on the wire?

**Answer:** no. TSO/GSO/GRO can make host records differ from physical frames.

### Exercise 11 — SPAN and Buffers

The switch discarded mirrored frames. Will raising libpcap `-B` recover those packets?

**Answer:** no. The buffer sits downstream of the drop point.

### Exercise 12 — Ring Overwrite

The initial file holding SYN is gone while the last file holds DATA. Is this a kernel drop?

**Answer:** no. Ring retention deleted older files per storage policy.

### Exercise 13 — Two Captures with Different Reliability

P1 shows SYN; P2 does not, yet P2 reports elevated drop stats. Reasonable conclusion?

**Answer:** cannot pinpoint a router drop; P2 may have dropped the packet. Check telemetry or an independent capture point.

### Exercise 14 — When Backend Receives All Data

Backend confirms full message receipt, yet SPAN pcap lacks a TCP segment. Can you conclude the backend lost data?

**Answer:** no. Application evidence refutes data loss for that session; check SPAN/capture/clock sync.

### Exercise 15 — Missing Metadata

The tool did not print `dropped by kernel`. Can you put `0` to tidy up the report?

**Answer:** no. Record **N/A / not reported** so you do not fabricate evidence.

## 21. Checklist Before Blaming the Network for Packet Loss

- [ ] Recorded exact flow, direction, TCP/UDP/ICMP, source/destination, and UTC time.
- [ ] Verified interface, namespace/VRF/VLAN, and NAT/tunnel path.
- [ ] Identified whether this is an endpoint NIC capture or SPAN/TAP mirror.
- [ ] Checked SPAN source/direction, capacity, and discards.
- [ ] Distinguished capture filter from display filter.
- [ ] Checked snaplen/`caplen`/`origlen` and avoided mistaking truncation for packet drops.
- [ ] Recorded actual capture times, `-c`, duration, and rotation.
- [ ] Read captured/received/dropped stats and marked N/A where unreported.
- [ ] Avoided assuming `received - captured = dropped` universally.
- [ ] Recorded delta NIC/driver drops, CPU/softirq, and pps where available.
- [ ] Checked disk I/O, writer exit status, and file overwrites.
- [ ] Verified whether `pcapng` ISB/drop metadata is actually present.
- [ ] Avoided treating Wireshark missing-segment warnings as immediate router-drop proof.
- [ ] Checked offload, SPAN duplicate frames, and wrong interfaces.
- [ ] Verified capture health at both points before comparing packets.
- [ ] Accounted for NAT/proxies/return paths and clock synchronization.
- [ ] Avoided inferring out-of-window events from stopped or crashed captures.
- [ ] Avoided storing or sharing sensitive capture payloads without authorization.
- [ ] Left rings, NIC offload, `sysctl`, SPAN, and firewalls untouched during observation.
- [ ] Report cleanly separates **capture incompleteness**, **proven network loss**, and **unknowns**.

**Lesson conclusion:** a packet capture is a **bounded, potentially lossy measurement**, not a flawless mirror of every packet on the wire. Detecting **packets dropped by the capture tool itself** requires inspecting SPAN/TAP, NIC/driver, kernel capture buffers, libpcap, filters, snaplen, userspace writers, and storage. Metrics like `packets dropped by kernel` are helpful yet do not cover all layers or name which exact packet went missing. Only by checking capture quality first and corroborating counters, timestamps, and independent capture points can an investigator distinguish real network faults from incomplete measurements and avoid guessing at routing or firewall changes.
