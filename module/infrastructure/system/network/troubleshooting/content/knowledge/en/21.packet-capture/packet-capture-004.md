# Choosing Packet Length, Volume, and Duration Limits

An enterprise HTTPS service experiences intermittent timeouts. Technician A runs `tcpdump -s 0 -w all.pcap` on a high-speed interface for hours. When it is time to inspect the file, the PCAP is huge, nearly fills the log volume, and contains massive amounts of unrelated traffic. Wanting to avoid that, Technician B captures only `-c 100` packets. That file is easy to open, yet it stopped **before the failure occurred**. Neither capture provides solid evidence of why a TCP SYN-ACK never returned or TLS data stalled.

This lesson belongs to the **Packet Capture** chapter of the `NETWORK_TROUBLESHOOTING` module. Following the diagnostic progression from symptom identification and blast radius through DNS, IP, routing, TCP, TLS, and HTTP, it focuses on choosing **saved packet length (snaplen), capture volume, and capture duration**—combining filters, capture points, tool-loss checks, and application logs to isolate root causes rather than tweaking configs by guesswork.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish original packet length, captured length, and snapshot length.
2. Choose an appropriate snaplen for TCP flags/MSS, DNS, ICMP PTB, TLS ClientHello, or application data.
3. Estimate PCAP disk usage from packet rate, duration, snaplen, and record overhead.
4. Correctly apply `tcpdump -s`, `-c`, `-w`, `-C`, `-W`, `-G`, `-B`, and time-based stop mechanisms.
5. Select BPF capture filters/interfaces that avoid mis-capturing or discarding critical packets.
6. Read captured/received/dropped statistics and spot truncation, ring overwrite, and NIC offload risks.
7. Design captures for intermittent faults, PMTU, TCP/TLS, DNS, NAT/proxy, QUIC, and gRPC.
8. Validate files post-capture, store them securely, and report conclusions bounded by evidence level.

> **Safety and scope:** Capture packets only with system-owner authorization and in compliance with security policy. PCAPs can expose internal IPs, DNS queries, TLS metadata, plaintext cookies/tokens, payloads, and personal data. IPs `203.0.113.50`, `198.51.100.20`, `10.20.4.18`, hostname `api.internal.example`, and directory `/secure/captures` are examples. Commands here are meant for authorized operational or lab environments; target directories must be provisioned by owners with proper permissions and capacity. Never run capture commands in production just to try out examples.

---

## 1. Four Independent Limits of Any Packet Capture

A capture plan involves four **independent** decisions:

| Question | Decision | How Applied |
|---|---|---|
| Capture **which packets**? | Interface, source/destination, protocol, port, direction | `-i`, BPF, `-Q` where supported |
| Capture **how many bytes/packet**? | Snaplen, header/payload fields needed | `-s N` or `-s 0` |
| Capture **how many packets/bytes**? | Packet count, volume quota, file rotation | `-c N`, `-C MB -W N` |
| Capture **for how long**? | Time window, trigger, stop deadline | `-G seconds`, GNU `timeout`, scheduler tools |

No single parameter solves every risk. `-s 128` reduces bytes per packet without capping packet count. `-c 1000` can finish instantly during a traffic burst. `-C 25 -W 4` bounds retained ring volume yet **can overwrite the start of the incident**. `-G 60` rotates files every minute, yet one busy minute can still consume enormous disk space.

**Rule:** capture only the depth needed to falsify or support a hypothesis, over a window spanning the event, at an observation point that genuinely sees those packets.

## 2. Choose the Evidence Needed Before Choosing Snaplen

For example, the goal "TCP handshake to API completes, yet TLS handshake times out" requires checking:

- Do SYN, SYN-ACK, ACK, and retransmissions appear?
- Is ClientHello sent; does the server respond before timeout?
- Do packets reach the right edge/proxy/VPN IP?
- On which side do RST or ICMP errors appear?
- Do you actually need SNI/ALPN, or just timestamps, TCP flags, lengths, and retransmit counts?
- Are server/gateway TLS logs more reliable than encrypted packet payloads?

You do not need all HTTPS ciphertext merely to compare TCP flags and retransmissions. Conversely, if you need DNS QNAME or TLS ClientHello extensions, 64 bytes is usually too short.

| Fields Needed | Suggested Starting Snaplen | Caveats to Remember |
|---|---:|---|
| IPv4/TCP ports, flags, seq/ack | 96–128 | VLAN/TCP options/tunnels can lengthen headers |
| MSS, SACK, window scale in SYN | 128–256 | Verify SYN/SYN-ACK retain all options |
| Pre/post-SNAT NAT tracking | 128–256 | Observe right interface and port mapping |
| ICMPv4 Fragmentation Needed | 256–512 | Need quoted packet/IP header and MTU |
| ICMPv6 Packet Too Big | 256–512 | Extension headers may run longer |
| Typical UDP DNS | 512 | EDNS0 or large DNS/TCP replies can truncate |
| TLS ClientHello SNI/ALPN | 512–2048 if authorized | May span segments; ECH hides server name |
| QUIC/HTTP3 headers, timing, sizes | 256–512 | Packets encrypted/protected; supplement with logs/qlog |
| Plaintext HTTP body in lab | Per need, possibly `-s 0` | Only when authorized to inspect content |
| HTTPS/gRPC payload over TLS | Usually no full payload needed | Encrypted TLS; rely on endpoint logs/traces |

**This table is only a starting point.** Finalize snaplen based on interface/link-layer type, VLAN, IPv4/IPv6, tunnels, data sensitivity, and a real sample capture.

## 3. What Is Snaplen? Distinguishing Packet Length from Captured Length

`tcpdump -s 128` requests saving at most the first 128 bytes of each packet at the capture point according to the interface's link-layer layout. If the observed packet was 1514 bytes, the remainder is omitted from the file; the network still transmits the full packet normally.

```text
Original packet length (origlen) : 1514 bytes
Snapshot length (snaplen)       : 128 bytes
Captured length (caplen)        : 128 bytes
Byte payload omitted from file  : 1386 bytes
```

The omitted 1386 bytes are **truncated in the PCAP record**, not lost on the network. If the original packet is 74 bytes, `caplen` is 74 because it is shorter than `snaplen`.

### 3.1. Basic Command for TCP Handshake

```bash
# Illustrative only: directory already exists and is restricted to authorized users
sudo tcpdump -i eth0 -nn -s 128 -c 2000 \
  -w /secure/captures/tcp-handshake.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Options:

- `-i eth0`: selects interface; verify traffic actually crosses it.
- `-nn`: skips IP/port name resolution in output, avoiding extra DNS queries.
- `-s 128`: maximum bytes saved per record.
- `-c 2000`: stops after capturing 2000 matching packets, **not 2000 packets/s**.
- `-w ...`: writes binary PCAP data.
- BPF expression: targets only that IP and TCP/443.

This command does not specify duration in seconds; under high traffic, 2000 packets can finish before the error occurs.

### 3.2. Why Does Snaplen 64 Easily Truncate TCP Options?

Basic Ethernet (14 bytes) + minimum IPv4 (20 bytes) + minimum TCP (20 bytes) totals around 54 bytes **before TCP options**. SYN packets often carry MSS, SACK permitted, window scale, and timestamps; VLAN tags, IPv6 extension headers, or tunnels lengthen headers further. Snaplen 64 easily cuts off options.

When Wireshark/`tcpdump` reports truncated packets or prints `[|tcp]`, check `caplen` and the target field's offset. **Never claim an option was absent on the original packet** just because the PCAP omitted those bytes.

### 3.3. Snaplen Does Not Shrink Packets on the Wire

Lowering `-s 512` to `-s 128` reduces only stored bytes—not MTU, TCP MSS, HTTP request bodies, or application bitrate. To troubleshoot Path MTU, inspect packet sizes and ICMP/PTB rather than treating snaplen as a network setting.

### 3.4. `-s 0` and Full-Packet Capture

In modern `tcpdump`/libpcap versions, `-s 0` requests a large snapshot length to capture full packets as far as the capture backend allows; exact internal defaults/limits vary by build and driver. It **does not strictly promise every on-wire byte** in all environments.

```bash
# Authorized lab use only: 500 packets at full capture depth
sudo tcpdump -i eth0 -nn -s 0 -c 500 \
  -w /secure/captures/lab-full.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Drawbacks: larger files, higher disk I/O and packet-drop risk, potential retention of plaintext secrets, and for TLS 1.3 still no plaintext HTTP bodies. Consider whether application logs are better.

### 3.5. MTU, VLAN, Tunnels, and Offload Are Not Snaplen

Ethernet MTU 1500 is normally an L3 IP limit excluding all L2 framing bytes; VLAN/MPLS/tunnels add overhead, and NICs usually strip FCS before PCAPs see frames. TSO/GSO/GRO can cause hosts to observe packets larger than wire MTU. Choose snaplen from the **packet format at the capture point**, not blindly from interface MTU.

## 4. BPF Filters: Dropping Unwanted Packets Before Writing Disk

A `tcpdump` **capture filter** decides which packets are saved at capture time. A Wireshark **display filter** only hides/shows already-saved packets and never shrinks the underlying file.

Learner examples on authorized networks:

```bash
# TCP/443 for one host only
sudo tcpdump -i eth0 -nn -s 128 -c 1000 \
  -w /secure/captures/api.pcap \
  'host 203.0.113.50 and tcp port 443'

# Traditional UDP and TCP DNS to designated resolver
sudo tcpdump -i eth0 -nn -s 512 -c 1500 \
  -w /secure/captures/dns.pcap \
  'host 10.20.0.53 and (udp port 53 or tcp port 53)'

# SYN and SYN-ACK to inspect TCP options; NOT enough for rest of flow
sudo tcpdump -i eth0 -nn -s 160 -c 500 \
  -w /secure/captures/syn.pcap \
  'host 203.0.113.50 and tcp port 443 and (tcp[tcpflags] & tcp-syn != 0)'
```

### 4.1. Overly Narrow Filters Lose the Right Evidence

If you suspect a PMTU black hole, `host 203.0.113.50 and tcp port 443` captures TCP while **missing ICMP Fragmentation Needed / Packet Too Big** sent by an intermediate router. When needed, capture ICMP in a controlled manner:

```bash
# Interface-wide ICMP may include other hosts; bound strictly
sudo tcpdump -i eth0 -nn -s 256 -c 3000 \
  -w /secure/captures/tcp-icmp.pcap \
  '(host 203.0.113.50 and tcp port 443) or icmp or icmp6'
```

This ICMP filter is broad, so enforce time/packet budgets and examine only ICMP type/code and quoted tuples matching your flow. Never assume every ICMP message seen belongs to the incident.

### 4.2. Filtering the Wrong Host Behind Proxy or NAT

```text
Client 10.20.4.18 -> Proxy 10.30.0.8:8080
Proxy 10.30.0.8 -> API 203.0.113.50:443
```

On the client, the TCP socket is typically client→proxy; filtering the origin API IP yields 0 packets. With SNAT, pre- and post-gateway sources differ. With VPNs, outer interfaces see UDP/ESP to the VPN gateway rather than inner TCP/443.

**Never declare the app sent nothing from a 0-packet file** without checking interface, tuple, proxy, and network namespace.

### 4.3. DNS Is Not Always on Port 53

Applications may use local DNS caches, DoH on HTTPS/443, DoT on TCP/853, or DoQ on UDP/853. A port 53 filter can be empty even when DNS resolution succeeds. Always identify the resolver path of the **actual process**, not by assuming from the engineer's workstation.

## 5. Choosing Interface and Direction

Capturing on `-i eth0` differs from `-i any`. On Linux, `any` uses cooked capture and can observe a flow multiple times across veth/bridge/tunnel hops, creating the illusion of "duplicate packets." Some platforms support `-Q in`/`-Q out`, though not universally across devices/backends.

```bash
# Where OS/backend supports inbound direction filtering
sudo tcpdump -i eth0 -Q in -nn -s 128 -c 500 \
  -w /secure/captures/inbound.pcap \
  'host 203.0.113.50 and tcp port 443'
```

A useful practice to minimize unnecessary collection is `-p` (avoiding promiscuous mode), though it **is not a security control replacing BPF/permissions**, since the interface still receives broadcast/multicast and host-destined traffic. Document capture point and direction before comparing two-sided captures.

## 6. Capping Packet Count with `-c`

`-c N` stops after capturing N packets—it does not measure time. If post-filter rate is \(R\) packets/s, observing \(T\) seconds requires approximately:

\[
N \approx R \times T
\]

For example, 2,000 packets/s over 180 seconds generates roughly 360,000 packets. `-c 1000` lasts about 0.5 seconds; on a quiet flow, 1000 packets could take hours. When an incident unfolds over time, **set a time cap** rather than treating `-c` as a clock.

`-c` is especially handy for actively testing a few requests or bounding a brief sample before designing a longer capture. It does not guarantee catching a future event.

## 7. Estimating PCAP Volume Quantitatively

For **classic PCAP**, the file has a ~24-byte global header and each typical packet record has a 16-byte header plus captured bytes. Let \(s\) be snaplen and \(L_i\) be packet \(i\)'s length:

\[
S_{\mathrm{pcap}} \approx 24 + \sum_{i=1}^{N}\left(16 + \min(L_i,s)\right)
\]

If post-filter rate is \(R\) packets/s over \(T\) seconds and most packets are at least \(s\) bytes long:

\[
S \approx R \times T \times (s+16) + 24
\]

Example:

```text
R             = 2000 packets/second
T             = 300 seconds
snaplen       = 128 bytes
record header = 16 bytes
Estimated     = 2000 * 300 * (128 + 16)
              = 86,400,000 bytes
              = 86.4 MB (decimal)
              ≈ 82.4 MiB
```

These numbers are **estimates**, excluding rate variability, extra file metadata, disk block overhead, or pcapng blocks. Packets shorter than snaplen reduce real size; a 10x burst increases write rate proportionately.

### 7.1. Comparing at Fixed Rate and Duration

Assuming 2,000 pps × 300 s = 600,000 records with most packets long enough:

| Snaplen | Bytes/Record incl. 16-Byte Header | Approx. Total |
|---|---:|---:|
| 64 | 80 | 48 MB |
| 96 | 112 | 67.2 MB |
| 128 | 144 | 86.4 MB |
| 256 | 272 | 163.2 MB |
| 512 | 528 | 316.8 MB |
| 1024 | 1040 | 624 MB |
| 1500 | 1516 | 909.6 MB |

Do not treat this table as a guarantee. Measure actual **post-BPF \(R\)**, factor in peaks, headroom, and disk write throughput.

### 7.2. Checking Storage Space and Quotas

```bash
# Read-only Linux commands, assuming directory was created by owner
df -h /secure/captures
df -i /secure/captures
```

Monitor both disk capacity and inodes; never let pcaps fill volumes hosting databases/WAL/system logs. Document storage budget, stop owner, and retention policy before capturing.

## 8. Capping Storage with `-C` and `-W`

`-C size` rotates files around a **millions-of-bytes (decimal MB)** threshold in common `tcpdump` builds. Combined with `-C`, `-W count` caps the number of files in a ring, overwriting older ones.

```bash
# Ring of ~4 x 25 MB = 100 MB, does NOT auto-stop by time
sudo tcpdump -i eth0 -nn -s 128 -B 4096 \
  -C 25 -W 4 \
  -w /secure/captures/edge-ring.pcap \
  'host 203.0.113.50 and tcp port 443'
```

Notes:

- Individual files can slightly exceed the threshold when writing boundary packets.
- Retained volume is around 100 MB **plus overhead/slack**, not a byte-exact hard quota.
- Old files **get overwritten**, so connection start or incident onset may vanish.
- The process runs until stopped by another condition.
- When combining `-C` and `-W`, verify exact file naming/numbering behavior for your `tcpdump` version.

### 8.1. Ring Retention Varies with PPS

Suppose a 100,000,000-byte ring, snaplen 128, and average 2,000 pps:

\[
T \approx \frac{100{,}000{,}000}{2{,}000\times144} \approx 347\ \text{seconds}
\]

Roughly 5.8 minutes. Yet during a 20,000 pps burst, retention shrinks to **~35 seconds**. Thus **a 100 MB ring never guarantees a fixed 5-minute history**.

If a fault lasts 10 seconds while alerts take 1 minute to fire, a 35-second ring loses the evidence before anyone looks. Size rings for **peak pps**, tighten filters/snaplen, or use an alternative preservation trigger.

## 9. Time-Based Rotation with `-G`

`-G seconds` rotates output files on a time interval; filenames should use `strftime`-compatible timestamps:

```bash
# Example for tcpdump builds supporting time rotation
sudo tcpdump -i eth0 -nn -s 128 \
  -G 60 -W 5 \
  -w '/secure/captures/api-%Y%m%d-%H%M%S.pcap' \
  'host 203.0.113.50 and tcp port 443'
```

Important caveats:

- `-G 60` splits files roughly every 60 seconds; **it does not limit bytes per file**.
- In many `tcpdump` builds, `-W 5` combined with `-G` limits total rotations and **then exits**, unlike the overwrite ring of `-C -W`.
- Interactions among `-G`, `-C`, and `-W` vary across versions; inspect `man tcpdump` / `--help` on the target host.
- Non-unique timestamp filenames risk overwriting files.
- Record process timezone and host clock status for incident correlation.
- Never assume `-G 60 -W 5` automatically holds exactly 300 seconds of traffic.

Time rotation helps bucket traces by minute, yet still requires volume budgeting if traffic spikes.

## 10. Time-Limiting via OS Tools

On Linux with GNU coreutils `timeout`, you can enforce a 180-second limit:

```bash
# Send SIGINT so tcpdump can flush/close PCAP cleanly
sudo timeout --signal=INT --kill-after=5s 180s \
  tcpdump -i eth0 -nn -s 128 -B 4096 \
  -w /secure/captures/incident-3min.pcap \
  'host 203.0.113.50 and tcp port 443'
```

- GNU `timeout` is not present or identical on all macOS/BSD/Windows systems.
- Exit status 124 from `timeout` **may simply indicate the time limit expired**, not a corrupt file; inspect the file and logs.
- `--kill-after` is a fallback; avoid regularly force-killing captures.
- If `-c` is also set, the command exits early upon **either hitting packet count** or reaching the time limit.
- When full-window evidence is required, avoid setting too low a packet count.

You can combine a time cap with a ring:

```bash
# ~5 min max runtime and ~100 MB ring; older data lost if ring wraps
sudo timeout --signal=INT --kill-after=5s 300s \
  tcpdump -i eth0 -nn -s 128 -B 4096 \
  -C 25 -W 4 \
  -w /secure/captures/incident-ring.pcap \
  'host 203.0.113.50 and tcp port 443'
```

The time cap limits process runtime, while the ring limits **retained** volume. **It does not guarantee the file contains all 5 minutes** if the ring wraps before stopping.

## 11. Capture Buffer (`-B`) and Capture-Time Packet Drops

`-B buffer_size` requests a kernel capture buffer size typically in **KiB** on common `tcpdump` builds; OS/driver limits may cap the actual allocation. Example:

```bash
sudo tcpdump -i eth0 -nn -B 4096 -s 128 -c 10000 \
  -w /secure/captures/burst.pcap \
  'host 203.0.113.50 and tcp port 443'
```

A 4 MiB buffer absorbs **short bursts** better than a tiny default buffer, but:

- It cannot fix persistently slow disk writes.
- It cannot prevent drops at NIC/switch/SPAN prior to capture.
- The kernel may reject or clamp requests above memory limits.
- Larger buffers consume RAM that competes with production workloads.
- It is no substitute for tight BPF filters, lean snaplen, and bounded duration.

When isolating a single small flow, reducing copied/written traffic via BPF is far more effective than enlarging buffers for the whole network.

### 11.1. Reading `tcpdump` Exit Statistics

Typical exit summary:

```text
8000 packets captured
8100 packets received by filter
0 packets dropped by kernel
```

These counters **have OS/libpcap/backend-dependent semantics**. "Received by filter" is not simply wire packets arrived; "dropped by kernel = 0" excludes packets lost at the NIC, switch mirror, route, or before capture started.

**0 packets, 0 dropped** also does not prove "client sent nothing": BPF, interface, or namespace could be wrong, or traffic may use a proxy.

### 11.2. Compare Before/After Counters, Not Cumulative Totals

Within authorized windows:

```bash
# Read-only interface/driver/kernel counters
ip -s link show dev eth0
sudo ethtool -S eth0
nstat -az
```

Most counters accumulate since boot. Take before/after snapshots over the same window and compute deltas. Even if RX drops increase, correlate flow and timing before blaming a TCP retransmission on PMTU or the capture tool.

### 11.3. Capture Timestamp vs. Application Arrival Time

Packet timestamps are stamped by the capture stack/driver/adapter as supported. Packets may reach the application later due to scheduling, socket buffers, or proxies. Across hosts, unsynchronized clocks invert event ordering. Record timezones and clock offsets before claiming a packet arrived "late" or "missing."

## 12. Validating the PCAP Before Analysis

After stopping, never conclude success solely from exit code 0 or file size > 0. Verify:

1. Does the file open and parse cleanly?
2. Do actual packet count, first/last timestamps, and duration span the incident?
3. Do link-layer type, snaplen, and `caplen`/`origlen` preserve the needed fields?
4. Were there tool/host capture drops?
5. Did the filter capture the target flow or needed ICMP errors?
6. Did a ring overwrite early connection packets?
7. Do you have endpoint logs tying packets to business requests?
8. Was the file secured and hashed per procedure?

Read-only verification commands for authorized analysts:

```bash
# Open PCAP and print packet headers
tcpdump -nn -r /secure/captures/tcp-handshake.pcap

# Offline flow filter; cannot restore bytes truncated by snaplen
tcpdump -nn -r /secure/captures/tcp-handshake.pcap \
  'host 203.0.113.50 and tcp port 443'

# If Wireshark CLI tools are installed
capinfos /secure/captures/tcp-handshake.pcap

# Generate file digest for handoff integrity
sha256sum /secure/captures/tcp-handshake.pcap
```

`capinfos` typically reports encapsulation, start/end times, packet count, size, and format depending on version. Classic PCAP and PCAPNG **do not share the same record overhead**; do not mechanically apply the 16-byte-per-record formula to pcapng files.

A **PCAP hash** proves file integrity from the moment hashed, not that all network packets were captured or that the source was unaltered beforehand.

### 12.1. Display Filters and Capture Filters Use Different Syntax

BPF for `tcpdump`:

```text
host 203.0.113.50 and tcp port 443
```

Wireshark display filter:

```text
ip.addr == 203.0.113.50 && tcp.port == 443
```

Display filters only hide non-matching packets **in an existing file**; they do not shrink saved file size. Never paste Wireshark syntax into `tcpdump` and mistake a BPF syntax error for "no traffic."

### 12.2. Even a Truncated PCAP Can Be Useful

If snaplen 128 keeps IP/TCP headers, you can still inspect TCP SYN/SYN-ACK, seq/ack, RST, retransmissions, tuples, timestamps, and original packet lengths from metadata. You cannot read long DNS payloads, TLS extensions beyond offset 128, or truncated application bytes.

Reports must explicitly state **what was observable** and never equate missing bytes in a truncated PCAP with bytes never sent.

## 13. Selecting Windows for Transient Incidents

Suppose an error lasts only 8 seconds and recurs irregularly every 20–30 minutes. Starting a capture after a user reports it **is too late**; running an unfiltered 30-minute network capture is risky.

Safer options:

- Identify the exact client/API/proxy and craft a very tight BPF.
- Use snaplen 128–256 for TCP metadata if sufficient.
- Size ring retention using **peak pps**, not average traffic.
- Monitor alert times and **stop/freeze the ring** as soon as the fault triggers.
- Pair with request IDs, proxy logs, or longer-lived app traces for correlation.
- If quick manual stop is impossible, use an owner-approved triggered capture system; never run indefinite full captures.

### 13.1. Calculating Remaining Ring Window

With a ~100 MB ring, snaplen 128, and 2,000 pps:

```text
Bytes/s ≈ 2000 * (128 + 16) = 288000
Retention ≈ 100000000 / 288000 = 347 s ≈ 5.8 minutes
```

During a 28,000 pps retry storm:

```text
Bytes/s ≈ 28000 * 144 = 4032000
Retention ≈ 100000000 / 4032000 = 24.8 seconds
```

If an on-call engineer takes 90 seconds after an alert to react, pre-fault packets are already gone. Always check the **earliest retained packet timestamp** before saying "no SYN seen."

### 13.2. Long-Lived Connections Are Trickier

An HTTP/2/gRPC connection opened at 09:00 might fail a stream at 09:10. A 09:09:45–09:10:15 pcap reveals retransmissions near the error, yet **lacks the initial SYN, MSS, and TLS ALPN**. To inspect the handshake, consult endpoint logs or capture an authorized fresh connection—never claim "no handshake in PCAP means no TLS handshake occurred."

## 14. Two Capture Points Usually Beat One Very Deep File

When suspecting packet loss at a NAT/VPN/gateway, capture **both sides of the boundary** over the same window using mapped tuples.

SNAT example:

```text
Client:      10.20.4.18:51514 -> 203.0.113.50:443
Gateway LAN: 10.20.4.18:51514 -> 203.0.113.50:443
    SNAT
Gateway WAN: 198.51.100.20:45001 -> 203.0.113.50:443
```

Two 128-byte captures on the same flow, paired with route/NAT logs, reveal whether packets **arrived on LAN without exiting WAN** or replies hit WAN without reaching LAN. One full-payload client capture cannot provide equivalent proof of the midpoint.

When correlating:

- Sync clocks / record timezone and offset.
- Note interface/link type/encapsulation.
- Match pre- and post-NAT source ports, destinations, and protocols.
- Use TCP sequence/flags/length and timing to link packets.
- Account for TSO/GSO/GRO, VLAN, MPLS, VPN, and SPAN duplication.
- Verify capture drops at each point.

Never expect packet bytes to match identically across NAT, since IPs, ports, and checksums change. Never claim "missing in one direction" if the WAN BPF filter matched the pre-SNAT private source IP.

## 15. Choosing Snaplen for MTU/PMTU Investigations

Symptom: small requests/pings succeed, while large uploads time out. You need to inspect:

- TCP SYN/SYN-ACK and MSS options.
- TCP data retransmissions during large body transmission.
- ICMPv4 Fragmentation Needed (Type 3 Code 4) or ICMPv6 Packet Too Big (Type 2).
- Original/captured packet lengths, tunnel inner/outer packetization.
- Whether the same packet appears before and after the gateway.

Snaplen **256–512** is usually a sensible baseline to capture IP/TCP options and ICMP quoted headers, though deep tunnels or IPv6 extension headers may need more; increase only if you observe truncated fields.

```bash
# Illustrative only: 120 seconds, 6000 packets, within approved scope
sudo timeout --signal=INT 120s \
  tcpdump -i eth0 -nn -s 512 -c 6000 \
  -w /secure/captures/pmtu.pcap \
  '(host 203.0.113.50 and tcp port 443) or icmp or icmp6'
```

If 6000 packets arrive before two minutes, the capture ends early. Broad ICMP catches unrelated flows too. Not seeing PTB **does not prove a firewall dropped PTB**; inspect sender, routers, counters, and PTB generation conditions.

### 15.1. Host Packet Sizes Can Mislead

TSO/GSO/GRO/LRO can make the host see skbs larger than wire MTU. Seeing a "64 KiB TCP packet" on an MTU 1500 interface is often just offload. Verify with an independent wire-side capture or driver metrics before claiming oversized packets crossed the wire.

## 16. Choosing Snaplen for DNS, TLS, and HTTP/2

### 16.1. DNS: 128 Bytes May Miss QNAME

Using 512 bytes covers DNS headers, QNAME, and typical answers:

```bash
sudo timeout --signal=INT 120s \
  tcpdump -i eth0 -nn -s 512 -c 2500 \
  -w /secure/captures/dns.pcap \
  'host 10.20.0.53 and (udp port 53 or tcp port 53)'
```

Long DNS messages, EDNS0, or TCP responses may require larger snaplen and stream reassembly. QNAMEs can be sensitive; store securely. DoH/DoT/DoQ bypass port 53, and cached apps may emit no queries during the window.

### 16.2. TLS 1.3: Full Payload Still Hides HTTP Headers

Most of the TLS 1.3 handshake after ServerHello and all HTTP application data are encrypted. `-s 0` cannot reveal gRPC methods, `Authorization` headers, or HTTP/2 response bodies without keys or special instrumentation. Combine:

- TCP packet metadata: RTT, seq/ack, retransmissions, resets.
- Client/server TLS logs: ALPN, SNI where known, verification/alerts.
- Gateway/application logs: HTTP status, request ID, route.
- gRPC logs: method, `grpc-status`, deadline, upstream.

Do not enable TLS key logging or bulk production payload capture just to "see HTTP" without formal security approval.

### 16.3. TLS ClientHello Sometimes Needs Over 512 Bytes

SNI/ALPN extensions sit inside ClientHello and may exceed 512 bytes or span TCP segments. Fields may also be hidden by ECH or encryption. To check SNI, prefer TLS endpoint logs first, raising snaplen only when fields are actually unencrypted and authorized.

## 17. Choosing Limits for QUIC/HTTP3

QUIC runs on UDP/443 with Connection IDs and encrypted/protected packets. Filtering `tcp port 443` misses QUIC entirely.

```bash
# Authorized QUIC test, 150 seconds / 5000 packets
sudo timeout --signal=INT 150s \
  tcpdump -i eth0 -nn -s 256 -c 5000 \
  -w /secure/captures/quic-udp.pcap \
  'host 203.0.113.50 and udp port 443'
```

256-byte records capture tuples, original packet lengths, and some QUIC header metadata, yet **are insufficient** for full Initial frames or encrypted streams. To diagnose QUIC Initial, Retry, packet numbers, PTO, path validation, and PMTU, consider bounded snaplen increases in lab and use QUIC endpoint logs/qlog.

Specifically, if failure hits **after 60 seconds idle**:

1. Start capture before connection setup if you need Initial/first CIDs.
2. Extend duration past the idle period and the post-idle send.
3. UDP NAT mappings may expire/rebind, changing source port.
4. A filter pinned to the old source port will miss post-rebinding packets.
5. A 30-second time cap is inadequate even if the file stays tiny and drop-free.

## 18. Selecting Interfaces in Proxies, VPNs, and Kubernetes

| Environment | Pitfall | Right Capture Point |
|---|---|---|
| HTTP forward proxy | Client filters origin IP, sees 0 packets | Capture client→proxy on client, proxy→origin on proxy |
| HTTPS proxy | Expecting plaintext `CONNECT` inside TLS client→proxy leg | Proxy logs or authorized TLS diagnostics |
| VPN | Filtering inner TCP/443 on outer UDP/ESP NIC | Capture inner interface for TCP, outer for tunnel overhead |
| NAT gateway | Filtering private source on post-SNAT WAN | Use post-NAT public tuple/counters |
| Kubernetes pod | Capturing node NIC as proxy for pod veth | Identify namespace, CNI, sidecar egress |
| Service mesh | Treating app socket and sidecar upstream as one TCP flow | Track two connections/sessions plus request ID |
| NIC offload | Treating giant skb as on-wire jumbo packet | Cross-check independent capture / driver metrics |

Never deploy privileged containers, SPAN mirrors, or cluster-wide captures for a single flow without explicit authorization and scope.

## 19. Capture Design Profiles by Incident Type

| Incident | Starting Snaplen | BPF / Capture Point | Time / Volume Limits |
|---|---:|---|---|
| TCP connection refused | 128 | Single IP:port at client/server | 30–60 s, small `-c` |
| Random TCP timeout | 128–256 | Both sides of gateway | Ring/timer spanning before and after alert |
| DNS timeout | 512 | Actual UDP/TCP 53 resolver | 1–3 min, packet cap |
| MTU/PTB | 256–512 | TCP flow + ICMP, inner/outer tunnel | 2–5 min, file cap |
| TLS handshake timeout | 128–512 | SYN/data/alert at client, TLS logs | Fresh connection capture; no default full payload |
| HTTP 502 / gRPC unavailable | 128–256 | Client→proxy and proxy→backend | Request ID + time cap |
| QUIC after idle | 256–512 | UDP/443 + QUIC logs | Pre-connection, across idle, past error |
| 100k pps burst | 96–128 | Very tight flow/BPF | Quota/ring + drop monitoring |
| Plaintext lab protocol | `-s 0` allowed | Single test host with synthetic data | Very few packets, short window |

This table does not mandate fixed profiles across production; adjust choices to **risk threshold and evidentiary needs**.

## 20. Ten-Step Pre- and Post-Capture Workflow

### Step 1 — State the Hypothesis

Never capture "just in case." Write: "Client sends SYN, yet SYN-ACK fails to return between 10:00–10:05" or "Large HTTP body stalls due to PMTU/ICMP." Different hypotheses require different packets.

### Step 2 — Identify Source, Destination, and Boundaries

Record host/namespace, IP:port, protocol, route, VPN/proxy/NAT, and interface. Pick capture points that actually see the flow.

### Step 3 — Pick BPF Without Dropping Competing Evidence

Beyond TCP, do you need ICMP/PTB, DNS, UDP, or another proxy leg? Overly narrow filters create false "no error seen" findings.

### Step 4 — Pick Minimal Sufficient Snaplen

Run a small 128/256 sample and confirm TCP options/ICMP quotes survive intact. Raise to 512/1024/0 only with specific need and approval.

### Step 5 — Budget for PPS, Duration, and Peak

Compute \(R \times T \times (s+16)\), add headroom, and compare to quota. If \(R\) is unknown, check existing metrics or run a tightly monitored micro-sample.

### Step 6 — Choose Stop and Preservation Mechanisms

Use packet caps for active tests, time caps for known windows, rings for rare faults, and time rotation for per-minute bucketing. **Stop ring overwriting immediately once the event is captured.**

### Step 7 — Arrange Storage Permissions and Owner

Restrict storage read access, set retention/cleanup, monitor CPU/disk, and assign an owner to stop and move files. Avoid capturing plaintext secrets unless strictly needed.

### Step 8 — Capture and Log Timing Metadata

Record sanitized command, `tcpdump` version/backend, start/end times, source interface, test request ID, and any infra changes occurring in that window.

### Step 9 — Verify the PCAP Before Analysis

Check readability, metadata, first/last timestamps, packet count, `caplen`, link type, drops, overwrite status, and checksums. An incomplete PCAP must never be sole evidence for a negative claim.

### Step 10 — Conclude, Hand Off, and Clean Up

Separate observed facts from unobserved areas, correlate endpoint logs/counters, share via approved channels, enforce retention, and ensure no capture processes or temp files linger post-incident.

## 21. Pre-Capture Approval and Design Template

```text
Incident: INC-2026-1208-017
Goal: Determine whether TCP SYN-ACK reaches VPN client during timeout
Source: client-17, 10.20.4.18
Target: api.internal.example -> 203.0.113.50:443
Interface: client eth0; gateway LAN/WAN if authorized
Traffic path: direct via egress NAT, no forward proxy confirmed
Capture filter: host 203.0.113.50 and tcp port 443
Snaplen: 128; validate sample contains TCP options/flags
Estimated filtered packet rate: 2,000 pps (from monitoring)
Window: 10:00-10:05 local time, timezone +07:00
Size estimate: ~86.4 MB classic PCAP over 300 s
Budget: restricted capture volume, headroom for peak
Rotation: time cap 300 s; optional ring with overwrite caveat
Monitor: CPU, disk, capture dropped counters
Sensitive data: restrict PCAP; no TLS secrets or credentials
Owner: network on-call + security scope approval
Evidence: pcap metadata, tuple/timestamps, app request ID, SHA256
Limitation: TLS payload not readable; capture may start mid-connection
```

All figures and addresses are hypothetical. Actual thresholds and retention follow system policy.

## 22. Post-PCAP Summary Template

```text
Incident: TCP SYN-ACK intermittently missing at client
Capture duration: 2026-12-08T10:04:18+07:00 -> 10:05:02+07:00
Configured: -s 128, ring -C 25 -W 4, BPF TCP/443 to API
Actual scope: ring overwrote early packets; not full 5-minute history
Captured packets: 14280 (illustrative)
Drop statistics: kernel=0; upstream NIC/SPAN drops unknown
Observed:
  SYN retransmissions at client at 10:04:30, :31, :33
  No matching SYN-ACK in current client pcap
Independent gateway evidence:
  WAN saw SYN-ACK for mapped flow; LAN capture did not see reply
Assessment:
  Reply appears lost between WAN and LAN observations, subject to
  clock, NAT tuple and capture reliability checks
Not proved:
  Which specific firewall rule or component dropped the packet
Next:
  Review gateway reply path/conntrack, correlate counters/logs
Privacy:
  Restricted PCAP, authorized retention and deletion plan
```

**Never** turn "client pcap lacks SYN-ACK" into "server did not send SYN-ACK." That claim exceeds what the data supports, especially if the capture was time-cropped or suffered drops.

## 23. Case Study A — `-c 100` Stops Capture Before the Failure

An application runs at 8,000 packets/s on its API flow. Errors occur after 40 seconds, yet the operator runs:

```bash
tcpdump -i eth0 -nn -s 128 -c 100 \
  -w /secure/captures/too-short.pcap \
  'host 203.0.113.50 and tcp port 443'
```

The command finishes in under a fraction of a second. The pcap shows no retransmissions or alerts, which **does not disprove** the failure 40 seconds later. The test failed because **packet count did not match the event window**.

**Fix:** measure post-BPF pps, use a time cap covering past 40 seconds, raise the packet cap, or use a peak-sized ring. Never widen capture scope network-wide just because the file was too short.

## 24. Case Study B — Snaplen 64 Truncates TCP MSS

A VPN network suffers large-upload failures; engineers need to check SYN/SYN-ACK MSS. A `-s 64` pcap captures IPs and TCP flags, yet reports truncated TCP options. Someone claims "no MSS option present."

**Analysis:** Ethernet/VLAN/IP/TCP options easily exceed 64 bytes. Absence of MSS in a truncated record **does not prove MSS was absent on the wire**.

**Remediation:** capture a fresh SYN/SYN-ACK at snaplen 128–256 filtering just that flow, verifying `caplen`/`origlen` and TCP data offset. If the flow is long-lived, wait for an authorized new connection rather than guessing options mid-session.

## 25. Case Study C — 100 MB Ring Holds Only 25 Seconds During Retry Storm

Normal traffic is 2,000 pps; an outage pushes it to 28,000 pps. Snaplen 128 gives ~144 bytes/record.

```text
Peak disk rate ≈ 28,000 × 144 = 4,032,000 bytes/s
100 MB ring retention ≈ 100,000,000 / 4,032,000 = 24.8 s
```

The operator stops the capture 90 seconds after alerting; the ring already overwrote the initial SYNs. Missing handshakes are a **retention consequence**, not evidence the session "never shook hands."

**Remediation:** tighten BPF/snaplen if still sufficient, size disk budget for peak rate, or trigger/preserve files earlier. When safe reproduction is impossible, supplement with server/proxy logs.

## 26. Case Study D — Filtering TCP 443 Drops ICMP Packet Too Big

A large HTTP POST stalls inside a VPN. The file captured only:

```text
host 203.0.113.50 and tcp port 443
```

Seeing no ICMP, someone concludes "gateway didn't send ICMP PTB."

**Analysis:** This filter excludes all ICMP, including ICMP from intermediate routers with different source IPs. Absence of ICMP in a TCP-only file **cannot test** the PTB hypothesis.

**Test:** add a time/size/scope-bounded ICMPv4/v6 capture, correlate quoted tuples/type/code, gateway counters, and sender PMTU behavior. Never leave unbounded all-ICMP captures running.

## 27. Case Study E — NIC Offload Creates "64 KiB Packets"

A capture on a Linux server shows 64 KiB TCP records on an MTU 1500 Ethernet NIC; the team blames oversized jumbo packets exceeding gateway limits.

**Analysis:** TSO/GSO/GRO or similar offloads show large skbs pre-segmentation or post-coalescing on the host. A host pcap **is not an on-wire picture**.

**Test:** inspect capture point, offload counters, and an appropriate physical/outer observation point. Never disable production offload solely for visual alignment without a change plan.

## 28. Case Study F — Full Capture Fills the Log Volume

A capture runs `-s 0 -w all.pcap` without BPF or time cap during peak traffic. The file balloons; the log volume nearly fills, blocking application logging.

**Analysis:** The diagnostic tool caused a second incident. There is no basis for "capturing the most = best troubleshooting."

**Controlled response:** stop the capture properly, check disk usage and impact, secure the captured file, and re-run only with tight BPF, minimal snaplen, quota, and time cap. If high-volume capture is genuinely needed, use approved dedicated capture architecture.

## 29. Case Study G — 0-Packet DNS PCAP While App Still Resolves

An investigator filters UDP/53 on a host and sees zero queries while the app keeps resolving hostnames.

Competing hypotheses:

- DNS served from local cache.
- App uses DoH/DoT/DoQ.
- Resolution happens at an HTTP forward proxy.
- Pod/sidecar uses another interface or namespace.
- BPF covered only UDP while DNS fell back to TCP.
- Capture started after the initial lookup.

**Conclusion:** zero packets matching a filter never proves no DNS occurred. Inspect actual resolver config, sockets/processes, proxy logs, and capture along the true path when authorized.

## 30. Case Study H — Client Capture Misses Origin Behind Proxy

An app uses an HTTPS proxy at `10.30.0.8:8443`. Operator captures at the client with `host 203.0.113.50 and tcp port 443` and sees nothing, while the proxy logs `CONNECT` to the API.

**Analysis:** client→proxy TCP differs from proxy→origin TCP. The client filter targeted a socket **that does not exist on the client**.

**Test:** on the client, filter proxy IP/port; on the proxy/upstream, inspect origin IP and source/NAT. If client→proxy uses TLS, `CONNECT` itself may be encrypted; use proxy logs instead of expecting readable `CONNECT` in the pcap.

## 31. Case Study I — `-s 0` Still Fails to Expose HTTP/2 Inside TLS 1.3

A 2 GB HTTPS/TLS 1.3 file still does not display gRPC methods, `Authorization` headers, or HTTP/2 response bodies.

**Analysis:** payloads are encrypted; saving all bytes does not decrypt them. Never paste raw TLS session secrets into public tickets just to "take a look."

**Next steps:** inspect gateway/app logs, gRPC status/trailers, request IDs, TLS verifier logs, and TCP packet metadata. For deep lab analysis, obtain explicit scope, duration, and secret-handling approval.

## 32. Case Study J — gRPC Stream Fails After 10 Minutes, Capture Is Only 30 Seconds

A gRPC stream opened at 09:00 and stalled at 09:10. A 09:09:45–09:10:15 pcap captures data/retransmissions, yet lacks SYN, TLS ClientHello, or ALPN.

**Analysis:** the capture began **mid-session**, so the initial handshake cannot be reconstructed from missing earlier frames. To check MSS/ALPN, read endpoint logs or capture an intentional fresh connection; never infer "no handshake in pcap means no TLS."

## 33. Case Study K — Packet Drops Invalidate Negative Evidence

Client pcap shows no SYN-ACK, yet `tcpdump` reports high kernel drops and NIC rx drops rose too. Server pcap shows SYN-ACK sent at the matching timestamp.

**Analysis:** packets may have dropped on the path, **or the client capture itself dropped them**. Tighten BPF, cut snaplen/load, and cross-check independent capture points and counters to isolate where packets disappeared.

**Cautious conclusion:** cannot prove the client never received the packet from a capture that suffered drops.

## 34. Case Study L — Wanting 24-Hour Capture Despite Sensitive Data

An error happens only around midnight. Someone suggests a 24-hour full subnet capture, yet security policy prohibits collecting personal payloads and restricts raw traffic retention.

**Right solution:** pinpoint the target flow/destination and window, use header-only snaplen, tight BPF, and an owner-managed ring/time cap, backed by longer-retention app/proxy logs. Request formal approval if broader scope is needed; never rename PCAPs or copy them to personal laptops to evade controls.

## 35. Matrix Distinguishing Capture Faults from Network Faults

| Observation | Capture-Setup Cause | Network / App Cause Also Possible | Verification |
|---|---|---|---|
| 0 packets | Wrong interface/BPF, started too late | App sent no packets | Sockets/proxy/route and second capture |
| No SYN | Ring overwrite, mid-connection start | No TCP handshake | First timestamp, server logs, fresh connection |
| Missing MSS | Small snaplen, truncated TCP options | SYN genuinely lacked option | `caplen`, TCP data offset, re-capture |
| No ICMP PTB | TCP-only BPF, wrong outer-tunnel filter | Firewall blocked PTB | Separate ICMP capture and counters |
| 64 KiB packets on host | GSO/TSO/GRO | Real wire jumbo packet | Physical/driver capture |
| Missing TCP responses | Kernel/NIC/mirror capture drops | Path packet loss | Drop stats at both ends, independent capture |
| File holds only 20 seconds | `-c` hit early, ring wrapped | Flow lasted only 20 s | First/last timestamps and alerts |
| HTTP unreadable | TLS encryption, short snaplen | App never sent response | App/TLS logs, request ID |
| Unopenable PCAP | Unflushed file, corruption, overwrite | Cannot infer anything about network | File validation, checksum, tool stats |
| Reversed order across hosts | Clock skew, different timestamp backend | Genuine reordering/different path | Offset, tuple/NAT, flow timing |

**Absence of a packet in a pcap** means something only once you prove **observability existed**: right interface, window, filter, no critical truncation, and trustworthy capture health.

## 36. Self-Check Exercises with Answers

### Exercise 1 — Why Not Always Use `-s 0`?

**Answer:** Full capture increases disk/CPU/drops and collects sensitive payloads, whereas TCP flags/tuples/MSS usually need only 128–256 bytes once verified on a sample. TLS ciphertext also does not turn into plaintext HTTP.

### Exercise 2 — Is `-c 1000` 1000 Packets/s or 1000 Packets Total?

**Answer:** **Total** captured packets. At 20,000 pps it stops in roughly 0.05 seconds, not a full minute.

### Exercise 3 — Estimate 5 Minutes at 2,000 pps and Snaplen 128?

**Answer:** Classic PCAP with 16-byte record headers: \(2000\times300\times(128+16)=86{,}400{,}000\) bytes ≈ 86.4 MB ≈ 82.4 MiB, assuming most packets are ≥128 bytes. Add peak headroom.

### Exercise 4 — Does `-C 25 -W 4` Stop Automatically After 100 MB?

**Answer:** No. It rotates and **overwrites** older files within an ~100 MB budget, running indefinitely unless stopped by a time/packet cap or signal.

### Exercise 5 — Does `-G 60` Limit Each File to 60 MB?

**Answer:** No. `-G 60` rotates roughly every 60 seconds; each file can still grow huge. Do not confuse `-G` with `-C`.

### Exercise 6 — Does `caplen` 128 and `origlen` 1514 Mean the Network Lost 1386 Bytes?

**Answer:** No. Only the capture file omitted bytes due to snaplen. The wire packet at the capture point was 1514 bytes per metadata; distinguish truncation from transmission loss.

### Exercise 7 — Why Can `-s 64` Lose TCP MSS?

**Answer:** Ethernet/IP/TCP base headers plus TCP options/VLAN/IPv6 extensions can exceed 64 bytes; capture SYN/SYN-ACK with enough `caplen`—commonly 128 or 256.

### Exercise 8 — Can a TCP Port 443 Filter Exclude ICMP PTB?

**Answer:** Yes. ICMP is not TCP/443 and originates from another router; add a scoped/time-capped ICMP filter and match the quoted tuple.

### Exercise 9 — Does a 0-Packet File Prove the App Sent Nothing?

**Answer:** No. Interface, filter, proxy, namespace, timing, or DNS cache could differ. Check sockets, app logs, and captures at the right boundary.

### Exercise 10 — Does `-B 4096` Prevent All Kernel Drops?

**Answer:** No. Buffers absorb short bursts; they cannot fix sustained slow disk I/O, NIC/driver drops, or mirror oversubscription. Use tight BPF, sensible snaplen, and drop telemetry.

### Exercise 11 — How Long Does a 100 MB Ring Last at 20,000 pps, Snaplen 128?

**Answer:** Roughly \(100{,}000{,}000 / (20{,}000\times144)=34.7\) seconds—not 5 minutes as at 2,000 pps.

### Exercise 12 — Why Is ClientHello Missing in a 30-Second Capture of a 10-Minute Stream?

**Answer:** The connection was established before the capture began. To verify the handshake, inspect logs or capture a properly timed fresh connection—never claim TLS was skipped.

### Exercise 13 — Why Can a PCAP Report `origlen` Larger Than MTU?

**Answer:** NIC offload, tunnel/capture link type, or jumbo frames. Verify the observation point and wire behavior before claiming an MTU violation.

### Exercise 14 — Is "0 packets dropped by kernel" Enough to Guarantee Completeness?

**Answer:** No. Wrong interface/filter, pre-capture NIC drops, SPAN drops, out-of-window events, or another socket can still omit traffic. Document all limitations.

### Exercise 15 — When Should You Use `-s 512` Instead of `-s 128`?

**Answer:** When you need DNS QNAME/answers, ICMP quoted packets, or TLS ClientHello extensions and a 128-byte sample truncated needed fields—subject to privacy and storage budgets.

### Exercise 16 — Why Won't a Display Filter Reduce Capture File Size?

**A:** Display filters act only when viewing an already-recorded file; every captured packet is already on disk. To shrink stored data, use BPF capture filters, snaplen, and size/time limits during capture.

### Exercise 17 — `curl`/gRPC Returns Permission Denied While PCAP Shows Only TLS Ciphertext?

**Answer:** Packet captures cannot read encrypted HTTP/gRPC statuses directly. Use application/gateway logs, request IDs, and mTLS/authz logs rather than collecting huge payloads and attempting unauthorized decryption.

### Exercise 18 — Is a 30-Second Time Cap Good for a QUIC Failure After 60 Seconds Idle?

**Answer:** No, not if you need Initial→idle→rebinding/timeout. You must cover connection start, >60 seconds idle, and failure time, sizing any ring for peak traffic.

### Exercise 19 — Which Source IP Should a Post-SNAT WAN Capture Filter Use?

**Answer:** The post-SNAT public source IP and real port mapping; private LAN IPs will not match WAN BPF filters. Correlate original/reply conntrack tuples and timestamps.

### Exercise 20 — What Must Happen Immediately When an Event Hits in a Ring Buffer?

**Answer:** Stop/freeze the ring per approved procedure before data gets overwritten; record alert timestamp, file manifest, tool stats, hashes, and privacy controls.

## 37. Checklist Before Closing a Capture Run

- [ ] Specific hypothesis and a question a PCAP can actually answer.
- [ ] Documented source host/namespace, interface, IP:port, protocol, and NAT/proxy/VPN path.
- [ ] BPF selects the right flow and includes relevant ICMP/DNS/control traffic when needed.
- [ ] Snaplen verified on sample to retain TCP options/ICMP quotes/headers without over-collecting payloads.
- [ ] If `-s 0` used, explicit rationale, owner, and strict access controls documented.
- [ ] Estimated post-BPF pps, disk bytes, peak burst, quota, and I/O impact.
- [ ] Packet/time/ring bounds set; `-c` not mistaken for duration.
- [ ] If `-C -W` used, overwrite risk and pps-dependent retention understood.
- [ ] If `-G` used, unique timestamp filenames and exact tool semantics verified.
- [ ] Active capture has an owner monitoring it and a safe stop plan.
- [ ] Recorded capture buffer size, kernel/driver drop stats, clocks, and first/last packet times.
- [ ] Verified PCAP opens cleanly, checking `caplen`/`origlen`, encapsulation, and actual packet count.
- [ ] For dual-point captures, NAT tuples, clock offsets, and vantage points documented.
- [ ] Giant offloaded skbs not mistaken for on-wire jumbo frames.
- [ ] DNS/TLS/HTTP failures not inferred from encrypted or truncated bytes.
- [ ] Files, manifest, and hashes secured and shared only with authorized personnel.
- [ ] Report clearly separates "proved" from "inconclusive."
- [ ] Retention and cleanup enforced per policy so no orphaned capture consumes resources.

**Conclusion:** An effective packet capture bounds **scope, packet depth, storage volume, and duration** simultaneously. Low snaplen shrinks files but risks cutting TCP MSS/ICMP quotes; ring buffers protect disks but risk overwriting incident onset; time caps stop cleanly but may end early; full captures rarely reveal TLS payloads and increase data-exposure risk. Set every limit from a concrete hypothesis, budget for peak packet rates, verify observation points and capture drops, and correlate with DNS/TCP/TLS/HTTP logs. That is the safe, verifiable way to apply packet capture under `NETWORK_TROUBLESHOOTING`.
