# Saving PCAP or PCAPNG and Rotating Files to Track Intermittent Faults

## Learning Objectives

After this lesson, you will be able to:

- Explain why an intermittent error lasting a few seconds per hour requires a **bounded continuous capture** mechanism rather than starting a capture only after a user reports the fault.
- Distinguish **pcap** and **pcapng**: packet records, timestamps, interfaces, compatibility, and sensitive metadata.
- Design captures specifying **exact source–destination, protocol, port, interface, direction, and network namespace**, while picking capture filters and snaplen tailored to the hypothesis.
- Use `tcpdump -C/-W` for size-based ring rotation, `tcpdump -G` for time-based segmentation, and `dumpcap -b` for pcapng ring buffers.
- Estimate disk usage, retention window, file count, I/O impact, and packet drops; recognize risks of rings overwriting evidence.
- Stop captures safely, re-read every file, check real timestamp spans, compute SHA-256 digests, preserve originals, and share data under policy.
- Correlate PCAPs with DNS, TCP, TLS, HTTP/gRPC, NAT, and proxy logs to isolate root causes instead of editing configurations by guesswork.

This lesson belongs to the **Packet Capture** chapter in the **NETWORK_TROUBLESHOOTING** module: practicing the workflow from symptom and blast-radius scoping through DNS, IP, routing, TCP, TLS, and HTTP checks using measurement tools, packet analysis, and logs. The focus is on **preserving the right packets before, during, and after a rare fault**, with controlled resources and privacy.

> **Scope:** Examples use `api.example.test` and documentation IP blocks `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24`. Do not treat them as live Internet targets. Capture only authorized traffic; commands writing to target hosts are illustrative, not instructions to run unapproved captures on production.

## 1. Why Do Intermittent Faults Require File Rotation?

### 1.1. Captures Must Exist Before the Failure Occurs

A client occasionally receives a TCP reset at `10:18:42`, with the fault lasting just 8 seconds. If on-call starts capturing at `10:21`, the connection may already be healthy again.

~~~text
10:00               10:18:42   10:18:50        10:21
  |--------------------|-----------|-------------|
  Normal network       FAULT      Self-recovers On-call runs tcpdump

Capture started at 10:21:
  Cannot show packets from the 10:18 incident.
~~~

A ring buffer continuously saves new data while retaining only the newest N files:

~~~text
[File 1] -> [File 2] -> [File 3] -> [File 4]
    ^                                     |
    +--------- when ring wraps -----------+

When an incident happens:
  Identify timestamp -> preserve relevant files -> inspect/correlate logs.
~~~

**Rotation does not preserve incidents forever.** If responders learn about an error after old files have been overwritten, those packets cannot be recovered from the ring. You need **long enough retention + rapid evidence preservation**.

### 1.2. Suitable Use Cases

- Sporadic TCP connect timeouts or resets, suspecting NAT timeout, stale keep-alives, or backend restarts.
- Intermittent unanswered DNS UDP queries requiring query IDs, resolver IPs, retransmissions, and return-path inspection.
- VPN failovers or routing/MTU shifts causing large HTTPS transfers to stall.
- Only one load-balanced backend experiencing resets/502/504, needing captures on proxy → backend.
- Periodic IPv6/QUIC failures needing ICMPv6 Packet Too Big, TCP/UDP flows, and address-family choices preserved.
- Irregular gRPC stream drops needing correlation between TCP stream resets and RPC logs, deadlines, and proxies.

Do not default to PCAPs when L7 evidence already suffices—for instance, a WAF logging an explicit rule ID for HTTP 403. Capturing unrelated traffic increases overhead and data-exposure risk.

## 2. `pcap` and `pcapng`: File Format Differs from Rotation Mechanism

### 2.1. PCAP

Traditional `pcap` stores a file header followed by packet records containing timestamps, captured length, original length, and link-layer framing. It is widely supported by `tcpdump`, Wireshark, and many parsers.

Pros: simple, broadly compatible, suited for a single interface/link type. Limits: multi-interface captures with differing link types, comments, and capture context are less rich than in `pcapng`.

Do not assume every `pcap` shares identical timestamp resolution: microsecond and nanosecond variants exist and parsers handle them differently. A `.pcap` extension **is not proof** of internal byte format.

### 2.2. PCAPNG

`pcapng` is a block-based format capable of storing interface descriptions, timestamp resolutions, packet blocks, comments, and other metadata **when the writer records them**. It works well for multi-interface captures or tracking link types/interface IDs.

However, not every program populates all metadata, and older tools may fail to read some `pcapng` blocks. `pcapng` files can also embed interface names, hostnames, or other sensitive context requiring protection.

| Criterion | `pcap` | `pcapng` |
| --- | --- | --- |
| Packet bytes and timestamps | Yes | Yes |
| Legacy tool compatibility | Generally broad | Depends on parser/version |
| Multiple interfaces/link types in one file | Limited in classic pcap | Designed for this |
| Comments, capture/interface metadata | Minimal | Richer when populated |
| Automatic file rotation | Not a file-format feature | Not a file-format feature |
| Proves zero packet loss | No | No |

**Format choice is independent of rotation.** `tcpdump` typically writes classic `pcap`; Wireshark's `dumpcap` supports `pcapng`. Inspect actual file metadata with tools rather than renaming extensions to "convert formats."

### 2.3. A PCAP Is Not a Complete Network Log

A capture file shows only traffic that crossed the measurement point, matched the capture filter, avoided capture drops, and remained un-overwritten in the ring. It cannot directly reveal:

- Packets dropped before the capture hook.
- Flows on another interface or namespace.
- HTTP semantics inside encrypted TLS/QUIC without authorized decryption.
- Which backend a proxy called when capturing only at the client.
- Bytes truncated by snaplen.
- Packets overwritten in the ring before preservation.

Always log **capture point, filter, snaplen, time window, file inventory, and drop statistics**.

## 3. Capture the Right Flow Before Sizing Disk Volume

### 3.1. Example Verifiable Requirement

> "From client `10.20.8.17` on VPN A to `203.0.113.20:443/TCP`, between 10:00–11:00 several HTTPS transfers stalled. Retain 20 minutes before and 5 minutes after failure; capture SYN/SYN-ACK/RST, retransmissions, and related ICMP on the exact interface, then correlate logs by request ID."

| Component | Example | Question to Answer |
| --- | --- | --- |
| Source | `10.20.8.17`, VPN A | What are pre- and post-NAT source IPs? |
| Destination | `203.0.113.20:443` | Real DNS-resolved IP or another LB target? |
| Protocol | TCP/443 | Is HTTP/3 also running on UDP/443? |
| Path | Client → VPN → LB → backend | Which leg does this capture observe? |
| Time | ISO 8601 with timezone | Are host clocks synchronized? |
| Symptom | Reset, timeout, missing ACK | Which flags and messages are needed? |
| Retention | 20 min before + 5 min after | Will the ring hold up during traffic bursts? |
| Sensitivity | IPs, TLS, DNS, plaintext | Is full payload really necessary? |

### 3.2. Two Separate TCP Connections

~~~text
Client -- TCP/TLS A --> Edge/Ingress -- TCP/TLS B --> Backend
          Capture C1                 Capture C2

TLS A:
   source client IP, destination edge IP
TLS B:
   source ingress/proxy IP, destination backend IP
~~~

If the client receives HTTP 502 because ingress cannot reach the backend, PCAP C1 **will never contain** SYNs from leg B. Check upstream logs and capture at ingress or backend.

With VPN tunnels, virtual interface captures see **inner IPs**, while physical NICs see **outer tunnel packets**. Filtering an inner IP on an encrypted physical NIC will miss traffic.

### 3.3. Return Path and ICMP

~~~text
Request:  10.20.8.17:52144 -> 203.0.113.20:443 TCP
Response: 203.0.113.20:443 -> 10.20.8.17:52144 TCP
~~~

Filtering only `src host 10.20.8.17` drops responses. If suspecting PMTU, ICMP Frag Needed or ICMPv6 Packet Too Big may come from an **intermediate router**, not destination `203.0.113.20`. Do not filter so tightly that you discard error messages you need.

## 4. Capture Filters vs. Display Filters

**Capture filters** run during recording using BPF/libpcap syntax:

~~~text
host 203.0.113.20 and tcp port 443
~~~

**Display filters** run when reading in Wireshark/`tshark` using their own syntax:

~~~text
ip.addr == 203.0.113.20 && tcp.port == 443
tcp.analysis.retransmission
tcp.flags.reset == 1
~~~

Never pass `tcp.analysis.retransmission` as a capture BPF argument to `tcpdump` or `dumpcap -f`. During capture, retain **all potentially relevant packets**; afterward, display filters can narrow views arbitrarily without modifying the original file.

Common BPF examples:

| Need | Suggested Capture Filter | Limitations |
| --- | --- | --- |
| TCP to/from a server | `host 203.0.113.20 and tcp port 443` | Misses router ICMP, backend proxies, and different IPv6 addresses. |
| UDP/TCP DNS to resolver | `host 192.0.2.53 and port 53` | Misses real DNS if client uses DoH/DoT. |
| TCP/443 + related ICMP | `(host 203.0.113.20 and tcp port 443) or icmp or icmp6` | Interface-wide ICMP can be noisy. |
| Specific subnet | `net 10.20.0.0/16` | Can include unrelated and sensitive traffic. |
| UDP/443 QUIC | `host 203.0.113.20 and udp port 443` | Has no TCP SYN/MSS; PMTU diagnosis still needs ICMP. |

With IP fragmentation, trailing fragments lack TCP/UDP headers. Port-based filters drop trailing fragments. When investigating fragmentation, filter by host/protocol/range or choose another authorized vantage point.

## 5. Snaplen and Capture Buffers

### 5.1. Snaplen Is Not MTU

`tcpdump -s N` writes at most N bytes per packet to disk without altering wire packet sizes:

| Snaplen | When to Use | Risk |
| --- | --- | --- |
| 96–128 bytes | Basic TCP SYN/RST/flag inspection | Cuts headers if VLAN/IPv6 extensions/tunnels exist. |
| 256 bytes | Headers, TCP options, quoted ICMP in many cases | Still truncates long DNS payloads or deep encapsulation. |
| 512 bytes | Deeper protocol/encapsulation details | Increases disk usage and sensitive data exposure. |
| 0 | Full packet per tool capability | May capture tokens/cookies/plaintext; increases disk/IO. |

Distinguish **captured length** from **original packet length** in PCAPs. If original length is 1500 and captured length is 128, do not assume the network packet was only 128 bytes long.

**Pick snaplen by question.** To inspect TCP retransmissions/RSTs, full payloads are rarely needed. To inspect DNS questions, tunneled ICMP quotes, or TLS handshake extensions, 128 bytes may be insufficient.

### 5.2. Buffers and High Traffic

`tcpdump -B 8192` typically requests an **8192 KiB** capture buffer; the OS may enforce caps and adjust the actual size. Large buffers absorb brief bursts, yet cannot compensate for disks that are too slow for hours.

Causes of missing packets in PCAPs:

- NIC/hypervisor drops before the capture hook.
- Kernel capture buffer overflows.
- CPU/disk I/O falling behind.
- Capture filter exclusions.
- Wrong interface or namespace.
- Ring buffer overwriting earlier files.
- Unflushed tail buffers after a forced kill.

`tcpdump -U` enables packet-buffered writes so bytes flush earlier, at the cost of higher I/O. Do not enable it indiscriminately on high-speed captures.

## 6. `tcpdump`: Size-Based Rotation with `-C` and `-W`

### 6.1. Parameter Meanings

- `-i ens160`: capture on the exact interface, not arbitrarily `any`.
- `-nn`: disable DNS and port-name lookups during output formatting.
- `-s 256`: 256-byte snaplen.
- `-B 8192`: request ~8192 KiB capture buffer.
- `-C 50`: rotate around **50 million bytes** (in common `tcpdump` builds, `-C` uses decimal megabytes).
- `-W 8` paired with `-C`: rotate as a ring capped at ~8 files, overwriting oldest files.
- `-w`: write binary output file instead of printing packets.

Linux example:

```bash
# Directory must be pre-created with proper permissions.
sudo tcpdump -i ens160 -nn -s 256 -B 8192 \
  -C 50 -W 8 \
  -w /var/tmp/netcap/https-flow.pcap \
  'host 203.0.113.20 and tcp port 443'
```

Maximum retained storage is roughly **8 × 50 MB = 400 MB**, plus headroom for the active file, filesystem overhead, and threshold rounding. This is **not a guaranteed hard filesystem quota**.

Generated filenames receive numeric suffixes based on mode and `tcpdump` version. Afterward, **list actual filenames** and inspect packet timestamps; never assume file `0` is always the oldest.

### 6.2. Why Must `-W` Be Included?

Using `-C 50` alone creates files **indefinitely**, filling the disk. For extended captures, combining `-C` and `-W` bounds approximate storage, though it **overwrites old evidence**. Size reaction time and retention so you catch data before rollover.

Example: a ~400 MB ring at 10 MB/min post-filter holds ~40 minutes; during a 40 MB/min burst, it holds only ~10 minutes.

### 6.3. Basename, Owner, and Storage Location

Never reuse `capture.pcap` across concurrent incidents or processes in one directory. Use an isolated directory with restricted permissions; check free disk space and existing files beforehand to avoid clobbering other evidence.

Record operator identity, interface, hostname, session ID, and rotation settings. Never write directly to webroots or nearly full application volumes. Use dedicated quotas or filesystems with operations approval.

## 7. `tcpdump`: Time-Based Rotation with `-G`

`-G 300` rotates output roughly every **300 seconds** per `tcpdump` behavior, often paired with `strftime` filename formatting:

```bash
# Example for a time-bounded capture; does NOT auto-limit file count.
sudo tcpdump -i ens160 -nn -s 256 -B 8192 \
  -G 300 \
  -w '/var/tmp/netcap/https-%Y%m%d-%H%M%S.pcap' \
  'host 203.0.113.20 and tcp port 443'
```

Advantage: files starting around `10:15`, `10:20`, `10:25` align easily with incident windows. Key caveats:

- **`-G` alone does not cap total file count**; left unbounded, it can fill the disk.
- Five-minute files vary wildly in size and balloon during bursts.
- Local-clock filenames can collide or mislead across NTP backward steps or timezone shifts.
- Some `tcpdump` versions treat `-W` with `-G` as a **total file limit before exiting**, not a `-C/-W` overwrite ring. Never assume `-G 300 -W 8` acts as an 8-file circular buffer.

When you need both **time rotation** and **capped ring files**, use a tool with explicit ring semantics like `dumpcap`, or enforce separate approved runtime and retention controls. Always trust internal packet timestamps over filenames.

## 8. `dumpcap`: Writing PCAPNG and Ring Buffers

### 8.1. Tool Inspection

`dumpcap` is Wireshark's capture engine, capable of writing `pcapng` and rotating rings without GUI rendering overhead.

Check on the target host:

```bash
dumpcap -v
dumpcap -D
dumpcap -h
```

`-D` lists interfaces and names/IDs seen by the tool. Never guess interface indices across machines; VPNs, virtual adapters, and namespaces alter ordering.

### 8.2. Ring with Size, Time, and File-Count Limits

```bash
dumpcap -i ens160 \
  -f 'host 203.0.113.20 and tcp port 443' \
  -F pcapng \
  -b filesize:51200 \
  -b duration:300 \
  -b files:8 \
  -w /var/tmp/netcap/incident.pcapng
```

Explanation:

| Option | Role | Limitation |
| --- | --- | --- |
| `-f` | BPF capture filter | Do not use `tshark -Y` syntax. |
| `-F pcapng` | Request `pcapng` format | Verify support on installed version. |
| `-b filesize:51200` | Rotate around 51,200 kB (~50 MB) | Does not guarantee duration per file. |
| `-b duration:300` | Rotate roughly every 5 minutes | File may hit `filesize` before 5 minutes. |
| `-b files:8` | Cap file count in ring | Oldest files get overwritten on wrap. |
| `-w ...` | Output prefix/filename | `dumpcap` appends index/timestamp suffixes. |

When combining multiple `-b` rules, whichever threshold hits first triggers rotation; do not assume every file holds **both** 5 minutes and 50 MB. Roughly 8 × 50 MB estimates disk footprint, **not** 8 × 5 = 40 minutes during bursts.

### 8.3. Auto-Stop vs. Rotation

To cap total capture runtime at 1 hour (when authorized):

```bash
dumpcap -i ens160 \
  -f 'host 203.0.113.20 and tcp port 443' \
  -F pcapng \
  -b filesize:51200 -b files:8 \
  -a duration:3600 \
  -w /var/tmp/netcap/one-hour.pcapng
```

- `-b` defines **ring rotation conditions**.
- `-a` defines **auto-stop conditions**.

Stopping after one hour does not mean the full hour remains on disk; the ring may retain only the tail end. Check `dumpcap -h` for your exact build.

### 8.4. Multi-Interface Captures

`pcapng` can store packets from multiple interfaces in one file with interface metadata **when supported by the tool/config**. Still:

- A packet may appear on a tunnel interface as inner IP and on the NIC as outer encapsulation.
- An inner-IP BPF filter may miss outer packets on the physical interface.
- Two copies from two capture points **are not proof of network retransmission**.
- Track interface ID, link type, timestamps, and per-adapter capture drops separately.

If unsure how multi-interface merging behaves, capture two separate cleanly named files on synchronized clocks and correlate afterward rather than creating ambiguous files.

## 9. Linux Workflow: Before, During, and After Capture

### Step 1 — Verify Time, Interfaces, and Disk

```bash
date --iso-8601=seconds
ip -br addr
ip -4 route get 203.0.113.20
ip -6 route show
df -h /var/tmp
tcpdump -D
```

If the app runs inside a container/pod, verify its exact namespace and source IP; host captures can see altered shapes. Behind a proxy, the app's real remote IP may be the proxy rather than origin.

When authorized to create a dedicated directory:

```bash
# Modifies filesystem: run only when approved.
sudo install -d -m 0700 -o root -g root /var/tmp/netcap
```

If the directory already contains files, check ownership and retention before picking a basename so no existing evidence gets overwritten.

### Step 2 — Bounded Capture

To observe HTTPS/TCP and related ICMP on one interface:

```bash
sudo tcpdump -i ens160 -nn -s 256 -B 8192 \
  -C 50 -W 8 \
  -w /var/tmp/netcap/https-incident.pcap \
  '((host 203.0.113.20 and tcp port 443) or icmp or icmp6)'
```

An interface-wide ICMP clause is broad; on busy interfaces assess volume and sensitivity and refine accordingly. Do not use `tcp port 443` for QUIC/UDP 443. A DNS name or LB may have multiple A/AAAA IPs; filtering a single IP measures only flows to that IP.

### Step 3 — Capture Concurrent App Errors

Record user error timestamp, actual target IP, request ID, stack traces, HTTP/gRPC status, and nearby network events. Once a reliable error signal fires, preserve files spanning **before and after the event**.

### Step 4 — Stop and Read Packet-Drop Statistics

Stop with **Ctrl+C** or an approved graceful stop mechanism. `tcpdump` prints stats like:

```text
NNN packets captured
MMM packets received by filter
KKK packets dropped by kernel
```

Exact meanings vary by OS and capture backend. `packets dropped by kernel` reflects losses **in that host's capture pipeline**, not Internet/VPN packet loss. `0 dropped` does not prove completeness: wrong filters, NIC drops, or wrong interfaces still omit packets.

Avoid `kill -9` or forced shutdowns while writing; the active file may stay unflushed and capture stats will be lost.

### Step 5 — Re-Read Output Files

```bash
ls -lh /var/tmp/netcap
tcpdump -nn -tttt -r /var/tmp/netcap/https-incident.pcap -c 10
```

Actual ring filenames carry numeric suffixes. Inspect **real existing filenames**, confirming each relevant file holds packets, valid start/end timestamps, and expected contents. A header-only file may simply reflect an idle interval or mismatched filter rather than tool failure.

## 10. Windows: `dumpcap` with PowerShell

Use organization-installed and authorized Wireshark/`dumpcap`:

```powershell
Get-Date -Format o
Get-NetIPConfiguration
& "C:\Program Files\Wireshark\dumpcap.exe" -D
```

Interface IDs from `dumpcap -D` do not necessarily match Windows `InterfaceIndex`. Match by adapter name and IP address.

Single-line PowerShell example (interface `3` is **purely hypothetical**):

```powershell
& "C:\Program Files\Wireshark\dumpcap.exe" -i 3 -f "host 203.0.113.20 and tcp port 443" -F pcapng -b filesize:51200 -b files:8 -w "C:\Captures\https-incident.pcapng"
```

`C:\Captures` must exist, be permission-restricted, and have adequate disk per policy; ring files overwrite earlier files sharing that prefix. Add `-b duration:300` for 5-minute splits if supported.

Windows Packet Monitor or ETW capabilities, `pcapng` conversion, and syntax vary by OS build; follow approved procedures instead of assuming identical commands everywhere. Captures on VPN adapters vs. physical NICs differ in inner/outer visibility.

After stopping, preserve closed files and re-read them with Wireshark/`tshark`/`capinfos`. A Wireshark screenshot never replaces capture metadata and raw evidence files in serious investigations.

## 11. Budgeting Storage and Retention Window

### 11.1. Approximate Formulas

```text
Ring capacity ≈ file count × MB threshold per file

Write rate MB/min ≈ post-filter/snaplen byte rate

Retention window ≈ ring capacity / write rate MB/min
```

Example: 8 files × 50 MB ≈ **400 MB**. At 12 MB/min, theoretical retention is **33.3 minutes**. If an incident triggers retries pushing rate to 40 MB/min, retention drops to **~10 minutes**.

Calculate using actual written byte rates, **not raw NIC link speed**: snaplen, capture filter, record headers, and live traffic mix all matter. Reserve filesystem/I/O slack; files slightly exceed thresholds due to packet-boundary checks.

### 11.2. Sizing Backward from Preservation Requirements

Suppose you need:

- 20 minutes pre-fault.
- 5 minutes during/post-fault.
- 5 minutes for alerting and on-call stop latency.

Minimum target window is **30 minutes**. At an expected burst rate of 18 MB/min, storage requires **540 MB** plus headroom. With only a 400 MB quota, do not pretend 30 minutes will fit: **tighten filter/snaplen**, shorten stop latency, or request approved storage.

Never size rings from quiet average traffic when the incident itself drives retry storms that multiply write rates.

### 11.3. Operational Limits Watchlist

| Limit | Risk If Ignored | Signals / Checks |
| --- | --- | --- |
| Disk free | Full disk breaks services/logs | `df -h`, filesystem quotas, file sizes. |
| I/O throughput | Kernel capture drops | Drop stats, disk latency, CPU. |
| Capture buffer | Burst packet loss | Drop stats, `-B` behavior. |
| Snaplen | Missing headers/payload | Captured vs. original length. |
| Retention | Ring overwrites incident onset | Timestamp of oldest file. |
| BPF filter | Drops post-NAT flows, ICMP, IPv6 | Cross-check route/interface/5-tuple and logs. |
| Sensitive data | PCAP exposes private payloads | Permissions, TTL/deletion, snaplen, review. |

## 12. Timestamps and Correlation: Trust Packet Times, Not Filenames

Filenames like `https-20261208-101500.pcap` indicate only **creation naming timestamps**; they do not prove the first packet occurred at 10:15:00 or that capture ran gap-free. NTP slews/steps can also make filenames and creation order misleading.

Record:

```bash
date --iso-8601=seconds
```

before and after capturing. Across two hosts, measure/estimate clock offset from a trusted source. Use **timezone-aware timestamps** in tickets; PCAP viewers can render local time or UTC. A 300 ms skew between hosts can invert apparent causality in raw comparisons.

Correlate using:

1. Timestamp + timezone and clock offset.
2. Source/destination IP, ports, and protocol per leg.
3. TCP sequence/ACK/SYN/RST, DNS query ID, or QUIC Connection ID as applicable.
4. NAT translation mappings and proxy upstream hosts.
5. Application request IDs/trace IDs and HTTP/gRPC error logs.

For encrypted TLS 1.3 or HTTP/3, PCAPs do not show HTTP paths or status codes. Use access logs/tracing; do not decrypt traffic outside authorized scope.

## 13. Reading Back, Filtering, and Preserving Evidence

### 13.1. Verify Format and Real Time Span

If Wireshark CLI is available:

```bash
capinfos /var/tmp/netcap/some-file.pcapng
```

Supply **real filenames**. The tool reports format, packet count, size, first/last packet timestamps, capture duration, and interface info when present. With `tcpdump`:

```bash
tcpdump -nn -tttt -r /var/tmp/netcap/some-file.pcap -c 20
```

Inspect key files **before, during, and after the error**, checking for gaps or overlaps across rotations. The lowest-numbered file **is not necessarily** the oldest after wraparound.

### 13.2. Post-Capture Display Filters

```bash
tshark -r /var/tmp/netcap/some-file.pcapng \
  -Y 'tcp.analysis.retransmission || tcp.flags.reset == 1' \
  -T fields \
  -e frame.time_epoch -e ip.src -e ip.dst -e tcp.srcport -e tcp.dstport -e tcp.len
```

`tcp.analysis.retransmission` relies on **packets present in the file** and dissector heuristics; if packets were lost, labels can mislead. `ip.src`/`ip.dst` are IPv4-only; IPv6 needs `ipv6.src`/`ipv6.dst`.

When merging files chronologically, `mergecap` can help where supported; **keep originals intact** and verify interface/timestamp metadata in the merged file. Never merge blindly by filename suffix order.

### 13.3. Preservation Principles

When an incident hits:

1. Record exact time, error, request ID, and flow.
2. Identify which ring files hold **several minutes pre-fault**, the fault itself, and post-fault tail.
3. Stop the capture **gracefully** once captured, or use an approved snapshot mechanism; avoid copying an actively written file without integrity guarantees.
4. Inventory all files, sizes, first/last timestamps, interfaces, and filters.
5. Compute checksums **after closing files** and archive originals in restricted storage.
6. Analyze copies; hash anonymized/derived artifacts too if created.
7. Keep evidence only for the organization's approved retention period, then purge per policy.

Hash verification example:

```bash
sha256sum /var/tmp/netcap/some-file.pcap
```

Checksums detect tampering or corruption after hashing; they **do not prove all wire packets were captured**. Record creator, host, time, capture point, original preservation, chain of custody, and capture limits.

### 13.4. Sensitive Data Handling

Never assume TLS encryption makes a PCAP harmless. Files can still expose internal source IPs, DNS names, unencrypted SNI (absent ECH), activity timings, plaintext packets, cookies/tokens on unencrypted hops, and `pcapng` host/interface metadata.

Enforce least privilege, lean snaplen, encrypted storage if required by policy, restricted access, and anonymized sharing. Never upload raw PCAPs to public tools or attach them to unrestricted tickets.

## 14. Separating Capture Packet Loss from Network Packet Loss

### 14.1. Reasons a Packet "Is Missing"

- Packet never crossed the monitored interface/namespace.
- BPF capture filter excluded it.
- NIC/hypervisor/vSwitch dropped it before the capture hook.
- Kernel capture buffer overflowed.
- Tool/disk could not write fast enough.
- Ring buffer overwrote the file.
- Snaplen truncated headers needed to dissect it.
- Force-stop corrupted the unflushed file.
- Routing/NAT/ECMP sent the flow down another branch.

Thus **missing SYN-ACK** in a client PCAP does not prove the server never sent SYN-ACK. Corroborate with gateway/server captures/logs for the same time and flow.

### 14.2. Interpreting Drop Statistics Accurately

If `tcpdump` prints:

```text
5000 packets captured
5200 packets received by filter
100 packets dropped by kernel
```

Never cite those numbers to claim the Internet dropped 100/5200 packets. Counter definitions vary across OSes, libpcap, and capture layers. NICs can drop packets invisible to kernel capture counters, and BPF excludes packets before counting.

**Never equate `0 dropped by kernel` with "zero packet loss."** Conversely, if drops spike during the fault window, explicitly qualify any negative findings ("packet not seen") with that uncertainty.

### 14.3. Offload and Unusual Packet Sizes

TSO/GSO/GRO/LRO and checksum offload can make host captures show giant packets or invalid checksums. An IPv4 length larger than NIC MTU **does not prove** oversized jumbo frames hit the wire. Inspect capture point, offload state, and peer/post-segmentation captures.

Never disable production offload just to "make Wireshark look right" without owner sign-off, baselines, change approval, and rollback.

## 15. Scenario A: TCP Reset After 60 Seconds Idle

**Symptom:** HTTPS app intermittently hits `ECONNRESET` when reusing a connection after ~60 seconds idle; opening a new connection succeeds.

**Capture design:** filter exact client/edge/backend flow keeping SYN/FIN/RST/ACK; size ring for minimum pre-fault retention plus 2 minutes post-fault. Snaplen 256 suffices for TCP/IP headers without deep encapsulation; compare client capture against firewall/proxy/backend.

~~~text
10:18:39.800 Client sends TCP data on idle connection
10:18:39.805 Client receives TCP RST
10:18:40.100 Client opens new TCP SYN
10:18:40.160 New connection works
~~~

**Accurate conclusion:** reset correlates with post-idle reuse; RST originator is not yet established. A RST carrying the server's source IP can still come from a middlebox or NAT. Check state timeouts, keep-alive close logs, and captures before/after the suspected device. Never raise global idle/retry timeouts from a single PCAP.

## 16. Scenario B: HTTPS Over VPN Hangs on Large Transfers

**Symptom:** small health checks work, while large report downloads stall after a VPN failover. Suspect a PMTU black hole.

**Needed capture:** TCP/443 plus ICMPv4 Fragmentation Needed or ICMPv6 Packet Too Big; when authorized, both inner and outer tunnels; packet sizes and retransmissions in server → client direction; route/tunnel state logs.

If the client shows only retransmissions and no ICMP, **do not claim the firewall blocked PTB**: the filter might exclude router ICMP, or ICMP arrived on another interface. Check size thresholds, capture at router/tunnel, and verify whether the sender processes feedback.

**Watch out:** TCP MSS clamping can fix TCP while leaving QUIC/UDP broken. Never declare all UDP services fixed because one TCP download succeeded.

## 17. Scenario C: Midnight DNS Timeouts

**Symptom:** certain clients fail to resolve internal FQDNs from 00:30 to 00:32, recovering before morning shift.

**Plan:** start rotating capture before the window, covering UDP and TCP/53 to the real resolver IP, both queries and replies, with enough snaplen for DNS ID, question, RCODE/EDNS; bound the ring and automate/trigger preservation upon alert.

| Observation | Interpretation |
| --- | --- |
| Client emits query, resolver never sees it | Packet loss between client and resolver, or inadequate capture. |
| Resolver returns REFUSED | Policy rejection DNS response—not silent UDP loss. |
| Resolver sends response, client never gets it | Suspect return path/NAT/firewall; capture multiple hops. |
| Client shows no DNS/53 | May use DoH/DoT, cache, proxy, or another interface. |
| Only large DNS responses fail | Check EDNS, truncation/TCP fallback, fragmentation/PMTU. |

Never diagnose app DNS solely with a UDP/53 capture if the app actually uses DNS-over-HTTPS.

## 18. Scenario D: HTTP 502 Behind Ingress

**Symptom:** client receives 502; ingress logs upstream connection failure to pod A.

~~~text
Client -- TLS A --> Ingress -- TLS/TCP B --> Backend A
     Capture C1          Capture C2       Capture C3
~~~

Client PCAP C1 will never contain SYNs from TLS/TCP B. Use captures C2/C3, upstream IP:port logs, routes, and backend health/TLS logs to isolate the fault.

If ingress sends SYN outbound yet backend sees nothing, check routes, SG/NACL/NSG, CNI, host firewalls, and NAT; **do not blame a specific rule from a one-sided capture**. If the backend sends RST, check listener/app logs and possible middlebox RST injection. If backend TCP/TLS succeeds and returns HTTP 503, follow a different diagnostic branch.

## 19. Scenario E: Ring Overwrites Evidence

A ring holds 8 files × 50 MB. Normal traffic is 8 MB/min (~50 minutes retention). During an incident retry storm, traffic jumps to 40 MB/min, leaving only ~10 minutes. On-call pulls files 20 minutes later, so the **oldest remaining file starts after the fault**.

Conclusion: the tool worked fine, while **retention sizing and response latency were insufficient**. Never call overwritten files a "broken capture." Measure burst traffic, increase ring capacity within approved quota or tighten filters/snaplen legitimately, and freeze snapshots earlier via approved triggers/runbooks.

## 20. Decision Table When Captures Lack Evidence

| Observation | Possible Causes | Next Step |
| --- | --- | --- |
| No output file | Write permissions, bad path, tool/interface error | Check stderr, folder permissions, and interface. |
| File has 0 packets | No matching traffic, wrong interface, no flow | Check routes, NAT, proxy, filter; run minimal authorized test. |
| File contains only post-fault traffic | Started late or ring overwrote | Check oldest timestamp and re-size retention. |
| File balloons and fills disk | Missing rotation cap, burst, full snaplen | Review `-C/-W`, `-b files`, disk budget, I/O. |
| Two hosts show skewed timestamps | Different NTP/clock/timezone | Record offset and normalize during correlation. |
| Old tool cannot open `pcapng` | Tool lacks format/feature support | Use compatible `tshark`/Wireshark/`capinfos`; never rename extensions. |
| No response in PCAP | Filter, wrong hop, alternate route, network drop | Multi-point captures/logs, check return path. |
| Host PCAP shows packet > MTU | TSO/GSO/GRO/encapsulation | Cross-check wire/peer capture. |
| Client gets 502, no upstream SYN in C1 | C1 covers only client → ingress | Capture/log at ingress → backend. |
| HTTPS PCAP has packets but no HTTP status | TLS encrypts payload | Use proxy/backend access logs and request IDs. |

## 21. Capture Record and Handoff Template

~~~yaml
incident_id: NET-PCAP-20261208-005
topic: "Saving pcap or pcapng and rotating files for intermittent faults"
status: investigating
time_window:
  capture_start: "2026-12-08T10:00:00+07:00"
  incident_time: "2026-12-08T10:18:42+07:00"
  capture_stop: "2026-12-08T10:25:00+07:00"
  clocks_synchronized: "offset between hosts not yet verified"
symptom:
  type: "TCP reset after idle, self-recovers on reconnect"
  scope: "subset of VPN A clients"
flow:
  source_host: "client-vpn-07"
  source_ip: "10.20.8.17"
  source_port: "read from actual PCAP"
  destination_ip: "203.0.113.20"
  destination_port: 443
  transport: TCP
  ip_family: IPv4
capture:
  host: "client-vpn-07"
  interface: "ens160"
  network_namespace: "host"
  tool: "tcpdump"
  tool_version: "record from actual host"
  output_format: pcap
  bpf: "host 203.0.113.20 and tcp port 443"
  snaplen_bytes: 256
  kernel_buffer_kib_requested: 8192
  rotation:
    mode: "size ring"
    file_limit: 8
    size_threshold_decimal_mb: 50
  dropped_packet_statistics: "read after stopping"
evidence:
  files: "list ACTUAL filenames post-capture"
  oldest_packet_time: "unverified"
  newest_packet_time: "unverified"
  sha256: "compute only after files close"
  original_preserved: false
  secure_storage: "per organization policy"
  retention: "confirm with owner"
logs:
  - "client request/error log"
  - "proxy upstream log"
  - "backend connection logs"
observed:
  - "no conclusions until files are re-read"
hypotheses:
  - "idle connection state expiry or upstream reset"
not_proven:
  - "unknown who generated TCP RST"
  - "unknown whether capture dropped packets"
next_actions:
  - "gracefully stop capture and record packet/drop statistics"
  - "verify file inventory, timestamps, and checksums"
  - "correlate TCP RST with proxy and backend logs"
changes_made: "Did not alter routing, firewall, or timeouts"
owner: "network/VPN collaborating with backend/SRE"
~~~

Every ticket finding must separate **observations**, **hypotheses**, and **unverified gaps**. Never treat placeholder values in a template as real measurements.

## 22. Practice Exercises and Guided Answers

### Exercise A — Running One File for Days

**Prompt:** Someone wants to run `tcpdump -w all.pcap` all week on a root drive with 2 GB free because an error happens a few times a day. Is this appropriate?

**Answer:** No. It risks filling the disk and over-collecting sensitive data. Use targeted BPF/snaplen, `-C/-W` or `dumpcap -b files` rotation, verify write rates, and preserve files before overwrite.

### Exercise B — Calculating Retention Window

**Prompt:** A ring of 8 files × 50 MB averages 20 MB/min write rate. Estimate retention time?

**Answer:** Roughly `400 / 20 = 20 minutes`, excluding overhead. If an incident spikes write rate to 40 MB/min, retention drops to ~10 minutes. Always check the oldest file's first packet timestamp.

### Exercise C — Confusing `-G` with a Ring

**Prompt:** Someone runs `tcpdump -G 300 -w 'cap-%Y%m%d-%H%M%S.pcap'` and assumes it always keeps an 8-file ring.

**Answer:** Wrong. `-G` rotates by time and can spawn unlimited files. Combined with `-G`, `-W` does not universally behave as a `-C/-W` overwrite ring; use `dumpcap -b files:8` when you need a bounded ring.

### Exercise D — Invalid Capture Filter Syntax

**Prompt:** Running `tcpdump 'tcp.analysis.retransmission'` to save only retransmissions. Why does this fail?

**Answer:** `tcp.analysis.retransmission` is a Wireshark/`tshark` display filter, not a capture BPF. Capture TCP by host/port, then analyze offline with `tshark -Y`. Remember retransmission heuristics depend on PCAP completeness.

### Exercise E — Filter Drops ICMP

**Prompt:** Capturing `host 203.0.113.20 and tcp port 443`, seeing no ICMP Frag Needed from an intermediate router, and concluding the router sent no ICMP.

**Answer:** Insufficient. That filter excludes router-sourced ICMP. Run a controlled ICMP/ICMPv6 capture or capture on the tunnel/router and match quoted flows.

### Exercise F — Zero Capture Drops

**Prompt:** `tcpdump` prints `0 packets dropped by kernel`. Does that prove zero network packet loss?

**Answer:** No. That reflects only one capture-layer statistic. Packets can still drop at routers, NICs before the hook, BPF filters, wrong interfaces, or ring overwrites. Multi-point captures/logs are required.

### Exercise G — Copying an Open Active File

**Prompt:** When an incident hits, on-call copies the currently active capture file and immediately deletes the ring directory. What are the risks?

**Answer:** The copy may lack buffered bytes or unclosed blocks, and deleting the ring destroys surrounding evidence. Stop gracefully or use an approved snapshot method, verify readability, save checksums and originals, and avoid overwrites.

### Exercise H — PCAPNG with Two Interfaces Shows Identical Packets

**Prompt:** A `pcapng` file shows packets with matching contents/timestamps on both the VPN interface and physical NIC. Did the network definitely send duplicates?

**Answer:** No. You may be viewing the same packet before and after tunnel encapsulation (inner vs. outer). Inspect interface metadata, encapsulation, flags, and addresses before calling it duplication.

### Exercise I — Snaplen Truncates DNS

**Prompt:** Using `-s 64`, records show original length 300 and captured length 64. Can you raise snaplen post-capture to recover the DNS response?

**Answer:** No. Truncated bytes were never saved to disk. Pick sufficient snaplen before capturing within privacy and disk limits.

### Exercise J — Client Sees No Upstream SYN

**Prompt:** Client receives 502 from a gateway; client PCAP shows no SYN to the internal backend. Does that prove the gateway never sent a request?

**Answer:** No. The gateway opens a separate upstream connection. Capture at gateway/backend and check upstream route/TCP/TLS logs and request ID mappings.

### Exercise K — Oldest File Is Newer Than the Incident

**Prompt:** The fault occurred at 10:18, yet the oldest file in the ring starts at 10:29. Can we conclude there was no RST at 10:18?

**Answer:** No. The 10:18 window was lost to ring overwrite/retention limits. Use remaining logs, increase retention window, or shorten preservation delay.

### Exercise L — RST Bearing Server Source IP

**Prompt:** Client receives a TCP RST with the server's source IP. Is that enough to prove the server process sent the RST?

**Answer:** Not yet. A middlebox can inject RSTs and NAT alters addresses. Compare dual-sided captures, TCP seq/ack, server/firewall logs, and state tables.

## Intermittent Capture Execution Checklist

1. Have you verified **flow, exact interface/namespace, IP family, port, direction, and fault timestamp**?
2. Do you know whether you are measuring at **client, proxy, router/VPN, or backend**, pre- or post-NAT/tunnel?
3. Did you distinguish **`pcap`** vs. **`pcapng`** and confirm tool format support?
4. Does the BPF capture filter keep **both directions, ICMP/ICMPv6, and relevant IPs/ports** without capturing too broadly?
5. Is snaplen large enough for needed packet fields while avoiding unnecessary sensitive payloads?
6. For `tcpdump`, are you using `-C/-W` for size rings and recognizing `-G` does not bound file counts by itself?
7. For `dumpcap`, do you distinguish `-b filesize/duration/files` from `-a duration`?
8. Did you size disk capacity for **burst traffic** covering pre-, during-, and post-fault plus reaction time?
9. Is the output directory restricted, provisioned with sufficient disk/I/O, and uniquely named so no other evidence is overwritten?
10. Did you record buffer settings, drop statistics, offload/OS caveats, and the difference between capture drops and network drops?
11. When the fault occurred, did you preserve files before overwrite and stop/close files gracefully?
12. Did you re-read every file to verify packet count, real timestamps, format, and SHA-256 checksums after closing?
13. Are **originals** preserved with chain of custody and retention while analyzing copies?
14. Did you correlate PCAPs with DNS/TCP/TLS/HTTP/gRPC logs, request IDs, NAT mappings, and clock offsets?
15. Does your conclusion separate **proved / hypothesized / unknown** before changing any policy or network setting?

## Key Takeaways

**File rotation is a mechanism to retain evidence within bounded resources—not automatic proof of where packets were lost.** Both PCAP and PCAPNG store packets, while PCAPNG adds multi-interface and rich metadata support when populated by the writer. Use `tcpdump -C/-W` for size-based rings, `-G` for time-sliced files in bounded windows, or `dumpcap -b` for `pcapng` rings. Always verify **filters, interfaces, snaplen, retention, drop stats, and privacy**. When a fault occurs, preserve pre-, during-, and post-incident files before overwrite, validate and hash them, and correlate application logs to isolate root causes instead of altering configurations by guesswork.
