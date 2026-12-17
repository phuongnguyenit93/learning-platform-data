# Reading PCAPs to Distinguish TCP Retransmissions From Packet Capture Artifacts

You open `incident.pcapng` in Wireshark and immediately see hundreds of `[TCP Retransmission]` rows, packet spikes on the I/O Graph, and several `[TCP Previous segment not captured]` warnings. The first instinct is often "the network is dropping packets heavily." Yet the exact same visual pattern also appears when a **SPAN/mirror port overflows**, the **kernel or capture process drops packets**, **capturing across multiple interfaces records one frame twice**, or **TSO/GSO/GRO makes captured records look different from the wire**. Even when TCP genuinely retransmits a byte range, that alone **does not prove original data was lost in transit**: ACKs may have been dropped, packets may have arrived late or reordered, or early loss-detection timers may have triggered an unnecessary retransmission.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the `NETWORK_TROUBLESHOOTING` module. The broader goal is isolating DNS, IP, routing, TCP, TLS, and HTTP faults via measurement, packet data, logs, and cross-checks—never guessing configuration changes. Here we focus on **disciplined PCAP reading**: establishing who observed what and where, what TCP sequence/ACK/SACK values actually say, which signals point to the network path, and which come from the capture pipeline itself. The sample traces, IPs, and tool outputs below are **educational examples**, not captures from a live system.

> **Core rule:** Wireshark's `tcp.analysis.retransmission` label is a **heuristic computed from the packets recorded in that file**, not a certificate proving "the network physically dropped a packet." Without knowing the capture point, drop counters, offloads, and ACK evidence, the strongest honest claim may only be **"suspected retransmissions in capture at point A; in-flight path loss unverified."**

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Explain the distinction between a **TCP segment**, a **packet on the wire**, a **PCAP record**, and an **application event**—one never maps 1:1 to another by default.
- Read **SEQ, ACK, TCP payload length, flags, window, SACK blocks, TCP timestamps, IP ID, and time deltas** while applying byte-range math accurately.
- Distinguish **true wire TCP retransmissions**, **in-transit packet loss**, **reordering**, **spurious retransmissions**, **capture packet loss**, **duplicate captures**, and **offload artifacts**.
- Interpret Wireshark labels (`Retransmission`, `Fast Retransmission`, `Spurious Retransmission`, `Out-Of-Order`, `Previous segment not captured`, `Dup ACK`) alongside their algorithmic blind spots.
- Use Wireshark Statistics / Expert Information, Follow TCP Stream, Time–Sequence Graphs, I/O Graphs, and display filters with documented caveats.
- Run `tcpdump` and `tshark` for bounded capture and offline inspection, interpreting `captured`, `received by filter`, `dropped by kernel`, snaplen, and NIC counters.
- Compare **sender, receiver, and mirror PCAPs** while accounting for NAT, LBs, proxies, clock offsets, and connection identity.
- Contextualize retransmissions across RTO, fast recovery, SACK/RACK/TLP, handshake/FIN behavior, zero-window flow control, and TLS-encrypted traffic.
- Write **incident findings with explicit confidence levels and counter-evidence** instead of claiming packet loss from one red Wireshark screenshot.
- Solve sequence/ACK paper labs and select safe, minimal next measurements.

## 2. Diagram: Four Places a Segment Can Vanish or Duplicate

~~~mermaid
flowchart LR
    A["App writes bytes"] --> B["TCP sender stack<br/>SEQ/ACK, RTO, retrans queue"]
    B --> C["NIC / offloads<br/>TSO/GSO, checksum"]
    C --> D["Network path<br/>switches, tunnels, firewalls"]
    D --> E["Receiver NIC / GRO<br/>kernel TCP receive"]
    E --> F["App reads bytes"]
    B -. "Capture hook S1" .-> P1["Sender PCAP"]
    C -. "Wire/SPAN hook M" .-> PM["Mirror PCAP"]
    E -. "Capture hook R1" .-> P2["Receiver PCAP"]
~~~

Three captures of **the very same flow** can record different packet counts and sizes. A sender capture pre-TSO sees one giant skb instead of multiple wire segments; a receiver capture post-GRO sees coalesced payloads. A SPAN port drops packets during oversubscription or duplicates frames when mirroring both ingress and egress across ports/trunks. A sender PCAP might miss ACKs due to direction filters while the application itself runs cleanly. Always record the exact **capture hook**, not just a hostname.

### 2.1. Scope Boundaries for Every Capture Point

| Vantage Point | What It Can Prove | What It Cannot Prove Alone |
| --- | --- | --- |
| Sender host, pre-NIC | TCP stack queued/handed the segment down at a kernel hook | Every byte actually left the NIC onto the wire |
| Wire tap near sender | Segment traversed that tap at the recorded time | Segment reached the receiver |
| SPAN / mirror port | Switch mirror copied frames to the collector | Mirror suffered zero drops/duplication and matched wire |
| Receiver host, kernel capture hook | Packet/skb reached the receiver hook | Receiver app read those bytes or no drops happened earlier |
| Server application log | App logged request/bytes | TCP packet ordering or NIC retransmissions |
| Flow logs / cloud telemetry | Product logged a flow or policy verdict | Individual TCP segments, especially when sampled/aggregated |

**Absent packets carry meaning only within proven capture coverage.** "Receiver PCAP didn't see packet X" never proves "packet X never reached the receiver" until interface, filter, drops, and timestamp windows are verified.

## 3. Six Distinct Phenomena Often Lumped Under "Packet Loss"

| Phenomenon | What Actually Happened | Visible Signals | What Else Must Be Verified |
| --- | --- | --- | --- |
| **Network loss** | Packet left source yet failed to reach expected downstream point | Sender emits X, downstream lacks it; SACK/ACK gaps and retransmissions appear | Dual-point captures/counters, return path, clock/filter coverage |
| **True TCP retransmission** | TCP sender actively re-emitted an earlier sequence range | Identical TCP byte range emitted twice on sender/wire | Two true emissions vs mirror duplicate? |
| **Spurious retransmission** | Sender retransmitted even though original data already arrived at receiver | Receiver sees original then duplicate; DSACK may appear | ACK loss/reordering/timer jitter, SACK/DSACK |
| **Out-of-order delivery** | Packets arrived in a sequence order different from emission | Receiver sees higher SEQ before lower; dup ACK/SACK | Sender-side order, multi-path/reordering |
| **Capture loss / gap** | Packet crossed the hook/path yet collector missed recording it | `Previous segment not captured`, missing SEQ; drop counters | NIC/kernel/capture stats, second capture point |
| **Duplicate capture** | One wire packet recorded multiple times | Nearly identical records, timestamps, headers, TSval, IP ID | Interface IDs, SPAN direction, bridge/veth, offload |

**One red row in Wireshark is a clue, never a final diagnosis.** Even after proving a **true retransmission**, data-path loss is only one candidate—**ACK loss**, reordering, window dynamics, and RTO/RACK/TLP timers remain on the table.

### 3.1. "TCP Retransmission" Does Not Mean "100% Data Loss"

Suppose the sender transmits a 1,000-byte segment at `SEQ=1001`, the receiver gets it cleanly, yet the corresponding ACK drops on the return path. The sender retransmits that segment for lack of confirmation. The receiver now observes two copies and sends a cumulative ACK or DSACK. Here the **original data arrived fine**, yet the wire still carried a **real retransmission**. Claiming "loss in the data direction" requires showing the original packet **failed to reach the receiver** or dropped at a specific hop—not merely counting retransmissions.

## 4. PCAP Fields You Must Read Before Concluding

| Wireshark / TCP Field | Analytical Role | Common Trap |
| --- | --- | --- |
| `frame.number` | Record index in the **currently open file** | Not a wire packet number; shifts when filtering/exporting/reordering |
| `frame.time_epoch` / `frame.time_delta` | Timestamp / gap between records | Clock skew, resolution limits, capture reordering/buffering |
| `frame.len` / `frame.cap_len` | Wire length vs bytes saved in file | Snaplen truncation, offload, link encapsulation |
| `ip.src/ip.dst`, `ipv6.src/ipv6.dst` | Addresses visible at capture hook | NAT, tunnels, or LBs alter tuples |
| `tcp.srcport/tcp.dstport` | Identifies conversation with IP/protocol | Ephemeral port reuse across connections over time |
| `tcp.stream` | Groups a conversation inside **one file** | File-local Wireshark counter; never matches across PCAP files |
| `tcp.seq` / `tcp.nxtseq` | First byte and next expected byte | Relative vs absolute numbering, wraparound, SYN/FIN use 1 SEQ |
| `tcp.ack` | Next byte peer expects | Cumulative ACK; proves TCP receipt, not app read |
| `tcp.len` | TCP payload length | GRO/TSO produces records larger than MSS |
| `tcp.flags` | SYN/ACK/FIN/RST/PSH... | Pure ACK is not a data retransmission; PSH proves no app read |
| `tcp.window_size` / scaling | Receiver flow-control window | Raw vs scaled value; ZeroWindow ≠ packet loss |
| `tcp.options.sack` / SACK blocks | Out-of-order byte ranges receiver already holds | Requires SACK negotiation, proper dissector, DSACK checks |
| TCP timestamps `TSval/TSecr` | Compares packet instances and RTT | Not a globally unique ID; TSval can stay constant on fast retx |
| IPv4 `ip.id` | Datagram identifier clue | May be zeroed/reused/DF-dependent; absent in basic IPv6 header |
| `tcp.checksum.status` | Checksum validation at capture hook | Partial egress checksum offload shows "bad" despite valid wire |

### 4.1. Lock Down the TCP Conversation Before Reading Red Highlights

A TCP 5-tuple (protocol, source IP:port, destination IP:port; reverse direction swaps src/dst) within a single **connection epoch** defines the unit of analysis. Where a proxy terminates TCP, client→proxy and proxy→backend are **separate conversations**. Where NAT translates addresses/ports, record the mapping. When ephemeral ports get reused across closes/restarts, separate epochs by **timestamp + SYN/ISN**—never treat file-local `tcp.stream` IDs as cross-file identities.

## 5. SEQ and ACK Count **Bytes**, Not Packets

TCP exposes a **byte stream**. A data segment's `SEQ` marks its first byte index; `ACK=N` means the receiver confirms **all contiguous bytes prior to N** entered TCP receive state and now expects byte N. ACK proves nothing about application reading, processing, or database commits.

### 5.1. One-Way Arithmetic

~~~text
TCP handshake (Wireshark relative sequence numbering):
  C→S  SYN              SEQ=0, LEN=0
  S→C  SYN,ACK          SEQ=0, ACK=1
  C→S  ACK              SEQ=1, ACK=1

Client sends:
  Frame #4  C→S SEQ=1,    tcp.len=1000   (bytes [1,1001))
  Frame #5  C→S SEQ=1001, tcp.len=1000   (bytes [1001,2001))
  Frame #6  C→S SEQ=2001, tcp.len=500    (bytes [2001,2501))

Server cumulative ACK:
  S→C ACK=2501          (received contiguous bytes through 2500)
~~~

Half-open interval notation `[1,1001)` includes 1 and excludes 1001. Segments `SEQ=1,len=1000` and `SEQ=1001,len=1000` do **not** overlap because the first carries bytes 1..1000. `ACK=1001` does not mean "received packet 1001"—it means byte 1001 is expected next.

### 5.2. SYN and FIN Consume Sequence Space

- `SYN` and `FIN` consume **one** TCP sequence number each even though `tcp.len=0`; ACKing relative `SYN SEQ=0` produces `ACK=1`.
- Pure `ACK` packets carry zero payload and **consume no SEQ space**. Seeing two pure ACKs with identical SEQ does not indicate retransmitted payload.
- `RST` repeating a SEQ is **not** a "TCP retransmission"; it is an abort/reset signal.
- Varying header options or MSS changes do not shift data sequence numbers. When matching data retransmissions, compare **SEQ range + payload length + connection epoch**.

### 5.3. Relative vs Absolute Sequence Numbering

Wireshark defaults to **relative sequence numbers** for readability, controlled under `Edit → Preferences → Protocols → TCP → Relative sequence numbers`. When comparing two PCAPs where one missed the SYN handshake (mid-stream capture), their **relative sequence bases diverge**. Compare exact byte ranges using absolute SEQs—or document ISN bases explicitly alongside 5-tuples, timestamps, and NAT mappings.

## 6. Three TCP Signals That Typically Open a Retransmission Investigation

### 6.1. Duplicate ACKs

If the receiver expects `SEQ=1001` yet receives `SEQ=2001`, it emits `ACK=1001`, typically accompanied by a SACK block above the gap if SACK was negotiated. **Duplicate ACKs do not automatically prove loss**, because:

- Segments were reordered and arrive slightly late.
- Sender scheduling, offloads, or multi-path emitted segments out of sequence order.
- A single pure ACK was duplicate-captured.
- Receiver window updates or keepalives look similar to duplicate ACKs.
- A capture gap hid intermediate packets from Wireshark.

Wireshark applies `Dup ACK` via specific heuristics; not every `Dup ACK` implies a retransmission or dropped data packet.

### 6.2. SACK — Receiver Reports Non-Contiguous Byte Ranges Held Beyond a Gap

When both peers negotiate SACK Permitted in SYN, the receiver advertises **out-of-order ranges already received**:

~~~text
Sender sends:
  SEQ=1     LEN=1000   -> receiver received
  SEQ=1001  LEN=1000   -> missing at receiver for now
  SEQ=2001  LEN=1000   -> receiver received

Receiver:
  ACK=1001
  SACK block [2001,3001)

Meaning:
  Receiver holds contiguous bytes prior to 1001,
  already holds bytes 2001..3000,
  and still lacks [1001,2001) to advance the cumulative ACK.
~~~

Seeing `ACK=1001, SACK=[2001,3001)` in a capture proves the receiver observed a **gap in the byte stream at the moment that ACK was built**. It does **not prove permanent loss**: `[1001,2001)` might simply be delayed or reordered in flight.

### 6.3. DSACK — Receiver Reports Duplicate Data Received

**Duplicate SACK (DSACK)** uses a SACK block per protocol rules to inform the sender that a specific byte range arrived twice. It helps evaluate whether a retransmission was **spurious** (original bytes reached the receiver before the re-sent copy). Still, DSACK does not explain *why* duplication occurred (valid timeout retransmission, reordering, or capture nuances); inspect SACK syntax, sequence progression, and sender emissions rather than claiming "all loss is fake" from a `DSACK` tag.

## 7. Why Does TCP Retransmit? RTO, Fast Recovery, RACK/TLP

| Mechanism | Typical Trigger | Pattern in PCAP | Trap |
| --- | --- | --- | --- |
| **Retransmission Timeout (RTO)** | Cumulative ACK stalls past TCP timer | Relatively long pause then unACKed range re-sent | Timer tracks smoothed RTT/RTO; no universal millisecond cutoff fits all flows |
| **Fast retransmit / recovery** | Dup ACKs / SACK signal a hole | SACK gap followed by earlier resend before classic RTO | "3 duplicate ACKs" is a textbook baseline, not how every modern stack triggers |
| **RACK loss detection** | Time-based detection from newer delivered packets | Resend tied to delivery-time gaps and SACK progression | Cannot prove RACK ran solely from a Wireshark label |
| **Tail Loss Probe (TLP)** | Sender probes tail segment while awaiting ACK | Tail segment or probe sent earlier than full RTO | Can transmit new data or resend; verify with sender stack telemetry |
| **Spurious retransmission** | ACK lost/delayed, packet reordered, or premature timer | Original arrived before resend; DSACK may appear | Wire resend was real, yet original data never dropped |
| **SYN retransmission** | No SYN/ACK received during handshake | Repeated SYNs in the same connection epoch | Different from data retransmissions; REJECT sends RST, DROP causes retries |

Exact behavior depends on OS/kernel release, offloads, congestion control, TCP options, and timing; **never claim RACK or TLP ran solely because two frames sit N milliseconds apart**. Pair PCAPs with `ss -ti` or sender kernel telemetry when authorized.

### 7.1. Retransmissions and Congestion Are Related, Not Identical

Retransmissions consume bandwidth, inflate RTT/tail latency, and shrink congestion windows, yet **not every retransmission stems from congestion**. RF interference, PMTUD black holes, policy drops, reordering, ACK loss, and app/server pauses create distinct footprints. An app `Read timed out` after 3 seconds may reflect a DB lock with zero TCP loss—correlate HTTP/server timings before altering MTU or firewall rules.

## 8. Wireshark's TCP Analysis Labels: What Do They Literally Say?

Wireshark and TShark maintain per-conversation dissector state to tag `tcp.analysis.*` fields. Thresholds and logic **vary across Wireshark versions** and depend on dissector settings plus packet ordering in the file. In captures **missing the handshake, capturing only one direction, or containing duplicate records**, these annotations misfire. Never treat a dissector tag as physical root cause.

| Label / Field | What the Analyzer Heuristically Flags | Verify Before Concluding |
| --- | --- | --- |
| `tcp.analysis.retransmission` | Observed TCP sequence range appears sent again | Actual SEQ/len/5-tuple, frame order, duplicate captures, offloads |
| `tcp.analysis.fast_retransmission` | Heuristic classification as fast retransmit | Duplicate ACK/SACK evidence, timing, kernel behavior |
| `tcp.analysis.spurious_retransmission` | Segment resent covering bytes receiver already ACKed | Was the ACK visible in capture? Clocks, reordering, duplicates? |
| `tcp.analysis.out_of_order` | Record appears later in file with lower SEQ than expected | Sender emission order, capture queue reordering, flow epoch |
| `tcp.analysis.previous_segment_not_captured` | Sequence gap in packets seen so far in this file | Real drop vs capture drop/filter vs reordering |
| `tcp.analysis.duplicate_ack` | Repeated ACK matching Wireshark heuristic | Pure ACK vs window/SACK changes vs capture duplication |
| `tcp.analysis.lost_segment` | Version- and dissector-dependent annotation | Never depend on field existence without checking your build |
| `tcp.analysis.zero_window` | Receiver advertised window=0 | Receiver backpressure, not packet loss |
| `tcp.analysis.zero_window_probe` | Sender probes peer after ZeroWindow | Keep-open probe, not congestion/loss resend |
| `tcp.analysis.ack_lost_segment` | ACK advances past bytes dissector never saw | Missing packet in capture is a **strong** candidate |

**Not all fields above exist identically in every Wireshark/TShark build or trace.** Check `Analyze → Display Filter Expression` on your exact version. Disabling `Analyze TCP sequence numbers` also turns off these tags completely.

### 8.1. Correct Reading Order

1. Start with **raw TCP fields**: 5-tuple, SYN/FIN, SEQ, ACK, `tcp.len`, SACK, and timestamps.
2. Check **capture metadata**: hook location, BPF filter, drop counters, snaplen, offloads, and frame ordering.
3. Read **Wireshark analysis tags** strictly as heuristic leads.
4. Cross-check **application logs, kernel counters, and a second capture point** before assigning hop-level loss.

### 8.2. "Previous Segment Not Captured" Is Easily Misread

Suppose a file contains:

~~~text
Frame #100  C→S SEQ=1001 LEN=1000
Frame #101  C→S SEQ=3001 LEN=1000 [TCP Previous segment not captured]
~~~

The analyzer sees a missing `[2001,3001)` gap inside **the open file**, which leaves at least three possibilities:

- `SEQ=2001` was transmitted and truly lost in transit.
- `SEQ=2001` **crossed the capture point**, yet the collector dropped that record.
- `SEQ=2001` arrived **after** `SEQ=3001` due to path or capture reordering.

If the receiver later sends `ACK=4001` and **the capture never observed `SEQ=2001`**, that points strongly toward a **capture gap** (assuming `ACK=4001` comes directly from the real receiver rather than an intermediary proxy), because TCP confirmed contiguous bytes up to 4000. Never convert `[Previous segment not captured]` straight into "the switch dropped a packet."

## 9. Identifying **True Retransmissions** via Byte Ranges and Two Emissions

A data retransmission re-sends at least part of an earlier TCP byte range on the same connection epoch. However, **overlapping ranges** also occur from resegmentation (TSO/GSO), SYN/FIN resends, capture duplicates, and merged conversations.

### 9.1. Diagnosing Two Overlapping Records

~~~text
Frame  Time(s)  Src→Dst  SEQ   TCP LEN  ACK    TSval
  10   0.000    C→S      1001  1000     501   70100
  12   0.254    C→S      1001  1000     501   70352
~~~

Identical `SEQ=1001, LEN=1000`, matching 5-tuple, and advancing `TSval` suggest **two distinct TCP transmissions**. If a receiver capture saw both arrivals at consistent wall-clock spacing, you have strong proof the sender transmitted twice—though **still not proof the first copy dropped**. If you have only a sender host capture, check hooks and NIC offload to verify two actual wire emissions.

### 9.2. Clues Distinguishing True Resends From Duplicate Captures

| Clue | Points Toward Two Distinct Transmissions | Points Toward Duplicate Capture |
| --- | --- | --- |
| `tcp.seq` and `tcp.len` | Same range at different times aligning with RTO/fast event | Identical range also appears when one frame is copied |
| `TSval` | Often increments with sender timestamp clock | Identical values typical for mirrored duplicates |
| IPv4 `ip.id` | Often differs on newly emitted IP datagrams | Identical values typical for mirror duplicates |
| Frame bytes / headers | Same TCP payload; headers (`TSval`/IPID/checksum) may change | Nearly byte-for-byte identical serialized frames |
| Inter-frame spacing | Matches RTT/RTO/TLP pacing with ACK state | Microseconds apart across two mirror interfaces |
| Capture interface ID | Multi-hook or SPAN may still mirror; check direction | Same packet logged on two distinct interface IDs |
| Receiver ACK/SACK state | Preceded by ACK gap, SACK, or DSACK | Zero sender trigger between records (helpful, not absolute) |

**Never treat any single clue as an absolute law** ("different TSval = real retransmission" or "same TSval = duplicate capture"). Coarse timestamp clock ticks can leave `TSval` unchanged across fast retransmissions, middleboxes can rewrite headers, IPv4 `ip.id` can be zeroed or random under DF, and IPv6 lacks an IP-header ID field altogether. Always evaluate the **combined evidence**.

### 9.3. Retransmitted Segments Can Change Size

~~~text
First send:
  SEQ=1001 LEN=2000  -> byte range [1001,3001)

Second send after resegmentation:
  SEQ=1001 LEN=1000  -> byte range [1001,2001)
  SEQ=2001 LEN=1000  -> byte range [2001,3001)
~~~

Failing to find a second 2,000-byte record on a sender capture does not disprove retransmission. Offloads or MSS/PMTU adjustments cause **resegmentation** between sends. Compare **exact byte intervals `[start, end)` and TCP payloads**, not raw frame counts. Likewise, `tcp.len` > MSS is normal pre-TSO/GSO and does not prove wire jumbo frames.

### 9.4. Comparing Packet Fingerprints Safely

Where authorized and payloads are non-sensitive, you can compare headers/bytes across suspected duplicates. Over TLS, **you do not need decryption**: SEQ, length, timestamps, timing, and encrypted byte positions cleanly identify overlap. Never leak TLS keys, `Authorization` headers, or PII into reports just to verify duplicate payloads; if hashing payload bytes, specify that the hash covers captured bytes within `snaplen`, not necessarily full wire frames.

## 10. Capture Loss: Why a PCAP Can Miss Packets on a Healthy Network

A packet traversing a machine is not guaranteed to land on disk:

~~~mermaid
flowchart LR
  W["Wire / NIC RX"] --> N["NIC queue/driver"]
  N --> K["Kernel capture hook"]
  K --> B["Capture ring / socket buffer"]
  B --> U["tcpdump/dumpcap process"]
  U --> D["Disk / pcapng output"]
  N -. "hardware queue/driver drops" .-> X["May never reach hook"]
  B -. "ring overflow" .-> Y["Dropped by kernel"]
  U -. "user-space/backpressure" .-> Z["Output loss / gaps"]
~~~

Causes include RX ring overflow, softirq CPU saturation, driver drops, undersized capture ring buffers, high PPS spikes, collector scheduling lag, slow disk I/O, tight capture filters or permissions, oversubscribed mirrors, lossy packet brokers, and replay artifacts. **Each counter tracks one stage**—never merge or add them indiscriminately.

### 10.1. Interpreting Counters Accurately

| Counter / Metric | Typical Meaning | What Never to Infer |
| --- | --- | --- |
| `tcpdump: packets captured` | Records read/written by `tcpdump` per tool semantics | Total packets on the wire |
| `packets received by filter` | Packets passed filter at capture interface per OS/tool | All packets written successfully to disk |
| `packets dropped by kernel` | Drops reported by capture ring / kernel subsystem | Total network loss or NIC RX drops |
| `ip -s link` RX dropped/errors | System interface/device counters | Specific to the TCP flow under investigation |
| `ethtool -S eth0` | Vendor/driver NIC counters | Every counter equals wire packet loss |
| SPAN / mirror port counters | Mirror output congestion/drops at switch or broker | Production forwarding dataplane dropped packets |
| Wireshark `Previous segment not captured` | Missing byte range in file analysis state | Kernel drop counter necessarily incremented |

**`tcpdump`'s three summary lines vary in exact meaning across OSes, filters, and backends** (e.g., `packets received by filter` differs across platforms); check version semantics and record literal output. Reporting `dropped by kernel: 0` **never excludes** NIC, SPAN, BPF filter, pre-hook, or userspace drops. Conversely, a rising `RX dropped` interface counter **does not automatically prove** the exact TCP flow under inspection lost packets.

### 10.2. Separating "Missed by Capture" From "Never Emitted"

Suppose a sender PCAP shows:

~~~text
F1   C→S SEQ=1001 LEN=1000
F2   C→S SEQ=3001 LEN=1000
F3   S→C ACK=4001
~~~

Segment `SEQ=2001, LEN=1000` is absent from the sender PCAP, yet `ACK=4001` from the true peer (no TCP-terminating middlebox) proves the receiver **holds contiguous bytes** through 4000 (or at least asserts so). The missing segment left the sender and was **missed by the capture**. Even if F2 carries `[Previous segment not captured]`, never declare "the network dropped `[2001,3001)`"—check **capture drops, filters, and TSO/offload hooks**.

## 11. Duplicate Captures: One Wire Packet Recorded Twice Across Mirrors

A switch SPAN mirroring both ingress and egress to one collector records **two copies** whenever a flow crosses two monitored ports or VLANs. Linux hosts running bridges, `veth` pairs, bonds, or tunnels likewise log the same packet at multiple hooks (especially on `-i any`), and merging PCAPs introduces overlaps too.

### 11.1. Classic Mirror-Duplicate Signature

~~~text
Frame   Time(s)       InterfaceID  SEQ   LEN  IPID   TSval
  420   1.000001      0            1001  1000  4012   70010
  421   1.000004      1            1001  1000  4012   70010

Diff = 3 microseconds; identical headers,
different interface IDs, zero ACK/retrans trigger between records.
~~~

This **strongly indicates** one packet recorded at two hooks, though never 100% by itself. Inspect pcapng Interface Description Blocks, SPAN config, directions, VLAN tags, raw bytes, and physical topology. If two branches genuinely exist, both records can still represent two observations of **one transmission**.

### 11.2. Why "Deduplicate First and Recompute Loss" Requires Discipline

Deduplication tools match hashes/headers over sliding time windows. If the window is too wide or the key ignores distinguishing headers, you risk **stripping genuine retransmissions** (same SEQ/payload sent a second time). Safe workflow:

1. Preserve the **raw PCAP immutably** with its SHA-256 hash.
2. Document exact dedup rules, time window, comparison fields, and tool version.
3. Generate a separate **derived PCAP/view** when authorized.
4. Cross-check target flows against ACK/SACK, timestamps, and two capture points.
5. Publish counts **both pre- and post-dedup** rather than silently doctoring raw metrics for cleaner graphs.

## 12. In-Network Reordering vs In-Capture Reordering

**Network reordering:** the receiver genuinely receives a higher SEQ before a lower SEQ. **Capture reordering:** packets reach collector buffers, per-CPU queues, or hardware timestamping pipelines slightly out of wire order, or merged files carry skewed clocks. Both look identical if you inspect `frame.number` blindly.

### 12.1. Two-Point Sequence With In-Flight Packet Reordering

~~~mermaid
sequenceDiagram
  participant C as Sender C
  participant N as Multi-path network
  participant S as Receiver S
  C->>N: SEQ=1001 LEN=1000 (P1)
  C->>N: SEQ=2001 LEN=1000 (P2)
  Note over N: P1 delayed, P2 arrives first
  N->>S: P2 [2001,3001) arrives first
  S-->>C: ACK=1001, SACK [2001,3001)
  N->>S: P1 [1001,2001) arrives later
  S-->>C: ACK=3001
~~~

Notice **zero packet loss** and zero retransmissions occurred, yet Wireshark still tags `Out-Of-Order`, `Dup ACK`, or `Previous segment not captured` when P2 arrives ahead of P1. Only if the sender retransmitted P1 *before* delayed P1 arrived did a **true spurious retransmission** occur.

### 12.2. Checking for Capture-Order Artifacts

- Verify whether packet timestamps are **monotonic** or jump backward, noting clock resolution and backend queue ordering.
- Across merged files, record per-source **UTC offsets and uncertainties**; never treat post-merge frame order as wire order.
- Compare sequence progression at sender and receiver **on a single-interface directional view** before claiming network reordering.
- Inspect `tcp.analysis.out_of_order` alongside **SACK/ACK responses**: the dissector sees only file records, not the wire.
- When arrivals differ by microseconds with coarse timestamp granularity, treat exact ordering as inconclusive.

## 13. TSO/GSO/GRO/LRO: Same Byte Stream, Different Packet Records

NIC offloads save CPU:

- **TSO (TCP Segmentation Offload):** TCP/IP hands one large `skb` to the NIC, which slices it into wire-sized TCP segments.
- **GSO (Generic Segmentation Offload):** Segmentation is deferred in the kernel/virtual network stack across drivers/devices.
- **GRO (Generic Receive Offload):** Coalesces multiple incoming wire segments into one large `skb` before upper layers and post-GRO capture hooks see it.
- **LRO (Large Receive Offload):** Hardware/driver receive aggregation affecting forwarding, mirroring, and packet analysis.
- **Checksum offload:** TCP/IP checksums are finalized by the NIC **after** host egress capture hooks copy the packet, prompting Wireshark to report `bad checksum` on outbound frames even when wire frames are valid.

### 13.1. One Large `skb` vs Wire Segments

~~~text
Sender host PCAP before TSO:
  C→S SEQ=1001 LEN=6000   (1 record in host capture)

Wire TAP (MSS=1460, splitting 6000 payload bytes):
  C→S SEQ=1001 LEN=1460
  C→S SEQ=2461 LEN=1460
  C→S SEQ=3921 LEN=1460
  C→S SEQ=5381 LEN=1460
  C→S SEQ=6841 LEN=160

Receiver host PCAP after GRO (depending on hook):
  May show one skb larger than MSS instead of all 5 records.
~~~

Check: `1460 × 4 = 5840`, leaving `6000 − 5840 = 160` bytes. Seeing `tcp.len=6000` in a host PCAP on a 1500-MTU Ethernet link **does not mean jumbo frames crossed the wire**. Only a wire TAP or device-level egress counters/captures reveal true wire segmentation.

### 13.2. Offloads Do Not Automatically Equal "Packet Loss"

If a sender host capture reports `TCP Previous segment not captured` while offloads run, kernel coalescing or capture hook placement may explain it without any switch drop. Similarly, partial outbound checksums do not prove receivers discarded packets. **Never disable TSO/GSO/GRO/checksum offload in production merely to make PCAPs look cleaner**: toggling offloads changes CPU load and throughput with wide blast radius and requires formal approval and rollback.

### 13.3. Inspecting Offload State and Counters (Read-Only)

~~~bash
# Linux host NIC, when authorized and ethtool is present:
ethtool -k eth0
ethtool -S eth0
ip -s link show dev eth0

# Read-only; NEVER run ethtool -K blindly on production.
~~~

Inside Pods or `veth` pairs, offload settings and counters differ from physical NICs, and `ethtool -S` keys vary across drivers/vendors. Always record **interface, netns, timestamp, tool version, and exact field meanings**. Having offload enabled does not guarantee every flow hit offload during the incident window.

## 14. Snaplen, Truncated Records, and Checksums: "Missing Bytes" ≠ "Lost Packet"

**Snaplen** caps how many bytes are copied per packet into the capture file. For instance, `tcpdump -s 96` captures simple Ethernet/IPv4/TCP headers yet **cuts off IPv6 extension headers, stacked VLANs, long TCP options, encapsulated tunnels, or payloads**. Compare in Wireshark:

~~~text
frame.len     = 1514     (wire length reported by capture metadata)
frame.cap_len = 96       (actual bytes saved in file)

Result:
  Packet record truncated by snaplen;
  DOES NOT mean only 96 bytes crossed the wire.
~~~

When TCP headers or options get truncated, Wireshark **fails to parse SEQ/ACK/SACK cleanly** or flags frames `malformed/truncated`. Even when only payload is clipped, hashes cannot verify full payload equality. Always log `snaplen` and the fraction of records with `cap_len < len`, and never mistake clipped capture bytes for network data loss.

### 14.1. "Bad Checksum" on Outbound Host Captures

~~~text
Outgoing host capture:
  tcp.checksum.status = bad/partial (due to checksum offload)
  Driver/NIC computes final checksum after capture hook.

Receiver-side capture:
  Valid checksum appears on the wire-delivered packet.
~~~

Seeing invalid checksums on outbound packets in a sender-host capture **never proves switch or router corruption** until offload, capture hook, and receiver-side evidence are checked. On a wire TAP, true checksum errors mean more—still rule out snaplen truncation or malformed capture records first.

### 14.2. Wireshark Dissector and Checksum Preferences

- Inspect `Edit → Preferences → Protocols → TCP` for sequence analysis, relative sequence numbers, checksum validation, and stream reassembly settings per build.
- Toggle checksum validation **strictly for inspection** and document preference changes; changing viewer settings never modifies raw PCAPs.
- Enabling TCP checksum validation when offloaded packets fail checksums can cause Wireshark to exclude packets from reassembly and alter `retransmission`/`missing segment` counts.
- Never "fix checksums" in-place on raw PCAPs to force clean output—work only on documented derived copies if needed.

## 15. Clocks, Capture Ordering, and True Wire Emission Time

PCAP timestamps come from **host software clocks**, **NIC hardware timestamping**, **switch clocks**, or exporter pipelines, each with distinct precision and skew. A single `pcapng` can span multiple interfaces with different clock resolutions and offsets. A delayed record timestamp does not prove delayed wire transmission if collector buffering intervened.

### 15.1. Five Timestamps Worth Separating

~~~text
T1: TCP stack schedules retransmission.
T2: NIC transmits wire segment.
T3: Tap/SPAN receives copy.
T4: Collector timestamps packet.
T5: Capture daemon flushes PCAP to disk.

Intervals T1..T5 vary independently,
and arrival order at the collector can differ from wire order.
~~~

**Durations** like `T4(second) - T4(first)` measure spacing at **that capture hook/file**. Comparing sender and receiver PCAPs requires knowing **NTP/PTP offsets and uncertainty**, clock sources, and NAT/proxy paths—never subtract unsynchronized wall clocks to declare RTT.

### 15.2. Wireshark Time Column Traps

| Setting / Column | Meaning | Caveat to Record |
| --- | --- | --- |
| `Time of Day` | Wall clock in local/selected timezone | Record UTC / offset and clock source |
| `Seconds Since Beginning of Capture` | Relative to file's first frame | Does not mean flow began at t=0 |
| `Seconds Since Previous Captured Packet` | Delta between adjacent file frames | May jump across unrelated flows or capture reordering |
| `Seconds Since Previous Displayed Packet` | Delta after **display filter** | Ignores hidden frames; differs completely from wire spacing |
| `tcp.time_relative` | Per-conversation dissector clock | Requires stream matching and handshake coverage |
| `frame.time_epoch` | Unix epoch timestamp | Precision still bounded by capture clock quality |

When an I/O Graph spikes, document **bin width** and filter scope; retransmissions falling into bin 3 do not prove they caused an application timeout in bin 3 if clocks or ingestion lag differ.

## 16. Models of Network Drop vs Capture Gap

### 16.1. True Data Loss Detected at Receiver

~~~mermaid
sequenceDiagram
  participant C as Client sender
  participant X as Network drop point
  participant S as Server receiver
  C->>S: SEQ=1 LEN=1000 (P1) arrives
  S-->>C: ACK=1001
  C->>X: SEQ=1001 LEN=1000 (P2)
  Note over X: P2 dropped before receiver
  C->>S: SEQ=2001 LEN=1000 (P3) arrives
  S-->>C: ACK=1001, SACK [2001,3001)
  Note over C: Sender loss detection
  C->>S: SEQ=1001 LEN=1000 (P2 retrans)
  S-->>C: ACK=3001
~~~

If sender/wire captures confirm both original P2 and retransmitted P2 while the receiver capture (with verified coverage) sees **only retransmitted P2** alongside matching ACK/SACK gaps, you hold **strong evidence that P2 was dropped or severely delayed before the receiver**. Pinpointing **which hop** dropped it still requires dual-sided captures around the suspect device, interface counters, flow logs, and synced clocks.

### 16.2. Data Received Cleanly, Yet Sender Capture Dropped the Record

~~~text
Sender PCAP:
  F10  C→S SEQ=1    LEN=1000
  F11  C→S SEQ=2001 LEN=1000   [Previous segment not captured]
  F12  S→C ACK=3001

Trusted receiver PCAP:
  R10  C→S SEQ=1    LEN=1000
  R11  C→S SEQ=1001 LEN=1000
  R12  C→S SEQ=2001 LEN=1000
  R13  S→C ACK=3001

Interpretation:
  Data range [1001,2001) reached the receiver cleanly.
  Sender PCAP dropped a record; no receiver-side data loss occurred
  for this range. Check sender capture gaps, filters, or offloads.
~~~

**Alternative check:** sender PCAP may be pre-TSO while receiver PCAP is post-GRO (or vice versa); compare byte intervals rather than packet counts. Also verify SPAN directionality and mirror duplication if one side is a switch mirror.

### 16.3. Original Reaches Receiver, ACK Drops, True Retransmission Fires

~~~text
Sender:
  t=0.000  C→S SEQ=1001 LEN=1000
  t=0.230  C→S SEQ=1001 LEN=1000 (retransmission)

Receiver:
  t=0.020  C→S SEQ=1001 LEN=1000 (original)
  t=0.250  C→S SEQ=1001 LEN=1000 (duplicate)

ACK path:
  ACK=2001 from receiver at t=0.021
  ACK not observed at sender until retrans-triggered response.
  DSACK may appear, though not mandatory.

Interpretation:
  Sender genuinely retransmitted, yet original data never dropped.
  Suspect ACK path loss/late ACK, timer/reordering, or sender ACK capture gap.
~~~

**Confidence check:** Given synchronized captures with verified coverage over the same connection epoch, this proves the receiver saw the original before the resend. Absent ACKs on the sender PCAP could still mean either return-path ACK loss or **a sender capture filter/gap missing ACKs**—confirm ACK direction before declaring return loss.

## 17. SPAN / Mirror Oversubscription: Losing Packets Inside Monitoring

Suppose a switch mirrors both RX and TX across two full-duplex 1 Gbit/s ports onto **a single** 1 Gbit/s collector port. Production traffic forwards cleanly across the switching fabric, while aggregate mirrored traffic bursts past collector capacity and drops. The resulting mirror PCAP displays **TCP SEQ gaps** and `[Previous segment not captured]` even while the server receives every byte.

### 17.1. Simple Mirror Capacity Math

~~~text
Mirrored source traffic:
  Port A ingress 0.6 Gb/s + egress 0.4 Gb/s
  Port B ingress 0.5 Gb/s + egress 0.3 Gb/s
  Aggregate mirror requested = 1.8 Gb/s

Mirror destination:
  1 Gb/s physical link (excluding framing/overhead)

Oversubscription:
  Requested > available. Mirror loss likely under load,
  even with zero loss on the production forwarding path.
~~~

Sum: `0.6 + 0.4 + 0.5 + 0.3 = 1.8` Gb/s. This is an **upper-bound illustration**; mirroring overlapping VLANs/ports can multiply copies further, and exact drops depend on burstiness, buffers, framing, and switch scheduling rather than bare `0.8 Gb/s`.

### 17.2. Signals Pointing to Mirror Overload

- Gaps appear in the SPAN PCAP while the **receiver host** reports clean ACK progression and healthy app goodput.
- Switch mirror port counters log output drops/overruns during the incident window.
- PCAP timestamps show bursty gaps alongside duplicate records from multi-port/bidirectional mirroring.
- Unrelated flows drop records simultaneously during traffic spikes.
- A dedicated wire TAP or host capture captures the segments "missing" from SPAN.

**Safe response:** Inspect mirror configs, port rates, and read-only counters; narrow capture filters or move to a capacity-matched TAP/packet broker under approval. Never alter production forwarding policies to cure **monitoring drops**.

## 18. Pre-Flight Capture Inspection Before Opening Expert Information

A disciplined intake workflow:

1. Compute and record the **SHA-256 hash of the raw PCAP/PCAPNG** and lock it read-only.
2. Document **format, interfaces, timestamp precision, snaplen, BPF capture filter, duration, and packet count**.
3. Record **Wireshark/TShark, OS, NIC/driver, and capture tool versions** where available.
4. Identify exact vantage: **sender, receiver, SPAN, TAP, overlay node, Pod `veth`, or VPN gateway**.
5. Record **NIC, kernel, capture, and mirror oversubscription drops**, writing **NOT_REPORTED** if counters are missing.
6. Verify **full-duplex capture coverage** (IPv4/IPv6, TCP/UDP) and confirm filters did not drop ACKs, handshakes, or ICMP.
7. Identify **TLS/HTTP proxies, NAT, and LBs** so different TCP legs are never mixed.
8. Check **clock source and NTP offset** before correlating with logs or peer PCAPs.
9. Only then isolate **one TCP stream epoch and incident window** for detailed inspection.

### 18.1. Sample Evidence Manifest Header

~~~yaml
evidence_id: E-PCAP-014
capture_file: sender-zone-b.pcapng
origin: checkout-pod-uid-placeholder
capture_hook: "Pod netns eth0, egress+ingress"
source_clock: "UTC, NTP offset +12ms, uncertainty ±10ms"
window_utc: "2026-12-08T09:14:18Z/2026-12-08T09:14:33Z"
capture_filter: "host 10.42.7.12 and tcp port 443"
snaplen: 160
tool_version: "tcpdump version documented separately"
interface_rx_drops: "NOT_REPORTED"
kernel_capture_drops: "reported 0; NIC/mirror unknown"
raw_sha256: "<64-hex-digest-placeholder>"
limitations: "host capture, offloads enabled; no receiver capture"
~~~

This is an **illustrative manifest**, not a file to generate inside this module. Substitute real SHA-256 digests in real investigations. Note `-s 160` still clips inner encapsulated headers or full TLS payloads—never report "full packet capture" at snaplen 160.

## 19. Wireshark GUI: Flow-by-Flow Reading Workflow

### Step A — Pick the Exact Conversation

Open a copy of the raw PCAP and verify capture timestamps and interfaces. Use `Statistics → Conversations → TCP` or `Statistics → Endpoints` to match **exact source/destination IP:port and incident window** rather than blindly clicking the stream with the highest packet count. Separate per-interface views if multiple interfaces were merged.

### Step B — Filter and Read Raw TCP Header Fields

~~~text
# Narrow to the flow (illustrative):
ip.addr == 10.42.7.12 && tcp.port == 443

# Once file-local stream index is confirmed:
tcp.stream == 12

# Inspect data-bearing segments first, not just red rows:
tcp.stream == 12 && tcp.len > 0

# Inspect pure ACKs for the stream separately:
tcp.stream == 12 && tcp.len == 0 && tcp.flags.ack == 1
~~~

Expand `Transmission Control Protocol` and inspect **Sequence Number, Next Sequence Number, Acknowledgment Number, TCP Segment Len, Flags, Window, Options, and SACK** (promoting key fields to columns makes timelines clear). Inspect `Packet Details` and `Packet Bytes` strictly within policy, as payloads may contain credentials or PII.

### Step C — Apply Analysis Flags Conditionally

~~~text
# Repeated TCP ranges inferred heuristically by Wireshark:
tcp.analysis.retransmission

# Fast retransmission:
tcp.analysis.fast_retransmission

# Candidate spurious retransmission:
tcp.analysis.spurious_retransmission

# Out-of-order:
tcp.analysis.out_of_order

# Sequence gap observed in file:
tcp.analysis.previous_segment_not_captured

# Duplicate ACK heuristic:
tcp.analysis.duplicate_ack

# TCP RST:
tcp.flags.reset == 1
~~~

Remember `frame.time_delta_displayed` measures spacing between **displayed packets** rather than adjacent captured packets or wire emissions. Always inspect **original packets, adjacent ACK/SACK frames, and surrounding context** instead of exporting red `retransmission` rows and summing them.

### Step D — Expert Information and Graphs

- `Analyze → Expert Information`: lists heuristic warnings; record tool version, active filter, total packet counts, and warning categories. Expert counts **never equal % network packet loss**.
- `Statistics → TCP Stream Graphs → Time-Sequence (Stevens or tcptrace depending on version)`: visualize sequence progress, retransmitted intervals, and ACK/SACK plateaus. Exact menu paths vary by version.
- `Statistics → I/O Graphs`: compare packet/byte rates with explicit filters (all TCP vs retransmissions vs RST), documenting interval width and units cleanly.
- `Statistics → Conversations`: review per-direction bytes and durations while remembering missing records, mirror duplicates, and offloads skew totals.

**Classic trap:** Plotting red `tcp.analysis.retransmission` spikes in I/O Graph measures **repeated sequence records flagged by heuristic**, not physical packet loss or goodput drop. Dividing `retransmission frames / total TCP frames` **never equals packet-loss probability**, since pure ACKs, offload sizing, SPAN duplicates, and window behavior distort both numerator and denominator.

## 20. TShark and `tcpdump`: Reproducible Offline PCAP Analysis

With an **authorized PCAP**, start with **read-only** commands to inspect metadata and extract fields without generating new traffic.

### 20.1. File Metadata and Integrity Hashing

~~~bash
# Execute against an authorized lab/vault PCAP/PCAPNG:
capinfos incident.pcapng
sha256sum incident.pcapng
tshark --version

# macOS alternative if sha256sum is absent:
shasum -a 256 incident.pcapng
~~~

`capinfos` exposes start/end times, packet counts, sizes, encapsulation, and interfaces where supported; **never assume kernel drops were zero** simply because metadata omits them. If `strict time order: false` appears or multiple interfaces exist, verify timestamp ordering before inferring network reordering.

~~~powershell
# On Windows: read-only file SHA-256 check.
Get-FileHash -LiteralPath 'C:\Evidence\incident.pcapng' -Algorithm SHA256
~~~

### 20.2. Extracting TCP SEQ, ACK, Length, and Analysis Flags

~~~bash
# Read-only; prints CSV to stdout without altering the raw PCAP.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12' \
  -T fields -E header=y -E separator=, \
  -e frame.number \
  -e frame.time_epoch \
  -e ip.src -e tcp.srcport \
  -e ip.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack \
  -e tcp.len -e tcp.flags \
  -e tcp.analysis.retransmission \
  -e tcp.analysis.fast_retransmission \
  -e tcp.analysis.out_of_order \
  -e tcp.analysis.previous_segment_not_captured
~~~

**Note:** Exact `-e` field names vary by TShark version; verify supported fields if TShark flags an unknown field and document adjustments. Use `ipv6.src`/`ipv6.dst` for IPv6 traffic since `ip.src`/`ip.dst` are IPv4-only. Dissector preferences affect whether `tcp.seq`/`tcp.ack` print relative or absolute numbers; check absolute SEQs and handshakes for cross-file comparison.

### 20.3. Counting Stream Events Without Calling Them Loss Rate

~~~bash
# Count frame records heuristically tagged as retx
# in file-local stream index 12.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12 && tcp.analysis.retransmission' \
  -T fields -e frame.number

# Inspect data-bearing records rather than labels alone.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12 && tcp.len > 0' \
  -T fields -e frame.number -e tcp.seq -e tcp.len

# Inspect ACK and SACK progression in the stream.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 12 && tcp.flags.ack == 1' \
  -T fields -e frame.number -e tcp.ack -e tcp.options.sack
~~~

If `tcp.options.sack` differs in your version, check TShark's field reference or Wireshark Packet Details. Never conclude "0 network retransmissions" solely from `0 lines`—filters, disabled sequence analysis, offloads, or the wrong `tcp.stream` index can all hide events.

### 20.4. Conversation and I/O Summaries

~~~bash
# Conversation statistics; formatting varies slightly by version.
tshark -q -r incident.pcapng -z conv,tcp

# 1-second interval I/O stats; check output units and semantics.
tshark -q -r incident.pcapng -z io,stat,1
~~~

**Never present `conv,tcp` byte totals as application goodput by default**: totals mix retransmitted bytes, transport/framing overhead, SPAN duplicates, and offloaded records. Computing unique delivered payload bytes requires merging unique SEQ intervals, verifying capture coverage, and accounting for TLS/HTTP framing or proxies.

### 20.5. Offline Inspection With `tcpdump` and Full Timestamps

~~~bash
# Read-only PCAP inspection; -nn disables DNS and port-name resolution.
tcpdump -nn -tttt -r incident.pcapng 'tcp'

# Filter flow IP/port (assuming libpcap supports the capture format):
tcpdump -nn -tttt -r incident.pcapng \
  'host 10.42.7.12 and tcp port 443'
~~~

Older `tcpdump`/`libpcap` builds may not parse multi-interface `pcapng` metadata or special link types cleanly; switch to Wireshark/TShark if unsupported. Record exact **tool versions and filters**, and remember `tcpdump` uses BPF capture-filter syntax—never pass Wireshark display filters like `tcp.analysis.retransmission` to `tcpdump`.

## 21. Taking a Fresh Capture: Safe, Bidirectional, and Bounded

**Starting a live packet capture carries operational and privacy impact** (elevated permissions, disk I/O, CPU overhead, and sensitive data exposure). Only capture after proper authorization defining interfaces, endpoints, duration/packet caps, size limits, and retention rules.

### 21.1. Bounded Live Capture Examples

~~~bash
# Linux example on an authorized host/lab:
sudo tcpdump -i eth0 -nn -s 160 -c 300 \
  -w incident-zone-b.pcap \
  'host 10.42.7.12 and tcp port 443'

# Only when authorized, capture related DNS/ICMP as well:
sudo tcpdump -i eth0 -nn -s 160 -c 300 \
  -w incident-path.pcap \
  '(host 10.42.7.12 and tcp port 443) or (port 53) or icmp or icmp6'
~~~

**Practical caveats:**

- `-c 300` stops at 300 captured packets, which may miss the SYN handshake, fault window, or parallel flows; use approved time/rotation/size bounds when needed.
- `-s 160` caps snaplen, minimizing sensitive payload capture while possibly clipping encapsulated tunnels. Never bump to `-s 0` for full payload capture in production without explicit authorization.
- `host IP and tcp port 443` normally captures **both directions** for that IP:port, *unless* NAT, load balancers, or sidecars translate addresses/ports upstream/downstream of the capture hook, or VXLAN encapsulation hides inner headers.
- Record all three `tcpdump` end counters; `packets dropped by kernel: 0` never guarantees zero NIC or SPAN drops.
- Log TCP epoch, interface/netns, OS/host role, UTC clock quality, and BPF filter—never hand off an undocumented PCAP.

### 21.2. Aligning Dual-Sided Captures

~~~text
Capture S (sender):
  S1: near sender TCP stack / host or wire TAP
  Flow C→S, exact interface/netns documented

Capture R (receiver):
  R1: near destination receive path / host or wire TAP
  Same connection epoch, noting any NAT/proxy tuple translations

Required metadata:
  Clock offset ±uncertainty, overlapping UTC window
  Interface, direction, snaplen, and drop counters
  Capture filters and whether raw or derived
  Actual NAT/mesh/proxy mappings
~~~

If Capture S sits **pre-TSO** and Capture R sits **post-GRO**, never require `packet count S == packet count R` as proof against packet loss. Compare **unique TCP sequence intervals, ACK/SACK progression**, and timestamps instead. Where a proxy terminates TCP, compare per-hop logs and correlation/request IDs because sequence spaces differ.

## 22. Using Two Capture Points to Falsify Hypotheses

### 22.1. Diagnostic Prediction Matrix

| Sender Capture | Receiver Capture | ACK / SACK | Narrow Conclusion Supported |
| --- | --- | --- | --- |
| Original X + resend X | Missing original X, sees resend X | Gap/SACK then ACK advances | **Consistent with data loss/delay before R** given solid coverage, clocks, and tuples |
| Original X + resend X | Sees original X + resend X | ACK advances before resend; optional DSACK | **Spurious resend / ACK-path fault** strongly supported |
| Missing X | Sees X | Normal ACK advance | **Sender capture gap, offload, or filter issue** likely |
| Sees X | Missing X | Receiver fails to ACK range | **Network loss or receiver capture gap** (not yet separated) |
| SPAN logs X twice (same headers) | Sender + receiver hosts see X once | Normal ACKs | **Duplicate mirror/collector capture** matches |
| Sender host logs one large skb | Wire TAP sees multiple MSS segments | Normal byte-range ACK | **TSO/GSO segmentation**, not retransmission |
| Receiver logs one giant record | Wire TAP sees small MSS segments | Normal ACKs | **GRO/LRO coalescing**, not loss |
| Receiver gets high SEQ before low | Sender emitted low before high | SACK gap then ACK advances | **Network reordering** supported if clocks/hooks verified |

Matching a row still does not name the exact intermediate **hop**. Classify confidence carefully:

- `OBSERVED_AT_SOURCE`: literally present in sender PCAP fields.
- `OBSERVED_AT_RECEIVER`: literally present in receiver PCAP fields.
- `CORRELATED`: tuple, NAT mapping, epoch, and clocks align across captures.
- `SUPPORTED_CAUSE`: combined evidence rules out rival mechanisms.
- `UNVERIFIED_HOP`: physical device dropping traffic remains unmeasured.

### 22.2. Preconditions for Correlating Two PCAPs Reliably

1. **Same TCP epoch**: matching ISN/handshake or 5-tuple, timing, and socket logs.
2. **Exact NAT translation mapping**: IPv4/v6, ephemeral ports, VIP/backend IPs, and tunnel inner/outer tuples.
3. **No unmapped TCP-terminating proxy** between vantages (otherwise sequence spaces are independent).
4. **Window and clock fidelity**: UTC offsets, uncertainty bounds, overlapping capture interval, and timezones.
5. **Verified capture completeness**: BPF scope, sufficient snaplen, drop counters, offloads, and hook direction.
6. **Corroborating telemetry**: ACK/SACK/DSACK, OS socket counters, and sender retransmission stats.

### 22.3. Why Two Captures of One Flow Can Still Show Different SEQs

Standard L3/L4 NAT leaves TCP sequence numbers intact, whereas TCP-terminating proxies open a **new backend socket with a new ISN**, and certain sequence-randomizing firewalls/ALGs rewrite SEQ/ACK offsets. When `SEQ=1001` on the client side disappears on the backend PCAP, check for **proxies, NAT, or encapsulation** before declaring packet loss.

## 23. Quantitative Checks: Retransmitted Bytes vs Unique Bytes vs Goodput

Example unidirectional sender PCAP trace:

~~~text
Frame 1: SEQ=1     LEN=1000   [1,1001)
Frame 2: SEQ=1001  LEN=1000   [1001,2001)
Frame 3: SEQ=2001  LEN=1000   [2001,3001)
Frame 4: SEQ=1001  LEN=1000   [1001,2001)  # retrans
Frame 5: SEQ=3001  LEN=500    [3001,3501)
~~~

Sum of `tcp.len` across records = `1000 + 1000 + 1000 + 1000 + 500 = 4500` bytes; unique covered TCP byte range = `[1,3501) = 3500` bytes; overlapped repeated bytes = `1000` bytes. These totals hold **only within a verified epoch**, free of offload/coalescing artifacts, mirror duplicates, and unverified capture drops. They **never equal** application goodput or HTTP payload bytes because TLS framing, HTTP headers, retries, and kernel/app buffers differ.

### 23.1. Metrics You Can Report Responsibly

| Metric | Clean Definition | Mandatory Caveats |
| --- | --- | --- |
| Observed data-bearing records | File records with `tcp.len > 0` matching filter | Skewed by offloads and capture duplicates |
| Wireshark-labeled retx records | Records carrying `tcp.analysis.retransmission` | Heuristic only; ≠ physical loss events |
| Overlapped TCP byte ranges | SEQ intervals seen multiple times | Requires handling wrap, SYN/FIN, resegmentation |
| Estimated TCP retransmitted bytes | Bytes of proven separate re-emissions | Depends on capture completeness and offload hook |
| Unique TCP bytes observed | Union of covered SEQ intervals | Gaps or snaplen can leave ranges unseen |
| ACKed byte progression | Max cumulative ACK advancement over time | Proxies, missed ACKs, delayed ACK affect curve |
| Application goodput | Valid **app-received bytes** / elapsed time | Needs app metrics, TLS/HTTP framing, retry accounting |

### 23.2. Interpreting Retransmission Share Correctly

Suppose a 100%-complete wire capture shows 1,000 original data segments and 50 genuine retransmissions:

~~~text
Original data segments:     1000
Retransmitted segments:       50
All observed transmissions: 1050
Retx share of transmissions = 50 / 1050 ≈ 4.76%

You CANNOT conclude:
  packet loss probability = 4.76%
  or 50 original data packets were dropped.
~~~

ACK loss, spurious resends, multiple resends of one segment, mixed segment sizes, and capture completeness all break **`retx share == network loss probability`**. Whenever reporting a "retransmission ratio," specify **numerator, denominator, filters, direction, and detection assumptions**.

### 23.3. Throughput and Capture Gap Caution

If an application receives 8 MiB in 10 seconds, application goodput ≈ `8 × 2^20 × 8 / 10 = 6,710,886.4 bit/s ≈ 6.71 Mb/s` (decimal megabits/s). Total PCAP `frame.len` will exceed goodput due to Ethernet/IP/TCP/TLS headers, retransmissions, and duplicate mirror records—or fall short if 5% of frames dropped during capture. Never divide raw PCAP bytes by elapsed time and publish that as network/app goodput without verification.

## 24. Separating TCP Exceptions From Packet Capture Artifacts

| Client / App Symptom | Typical Packet Evidence | What Never to Infer |
| --- | --- | --- |
| `ConnectException: Connection refused` | SYN → RST/ACK on connect attempt | Data retransmissions inside an established HTTP session |
| `Connect timed out` | Repeated SYN retransmissions, no SYN/ACK arrives | Server app processing HTTP slowly |
| `Read timed out` | TCP established, no response bytes before deadline | Packets were dropped or server never touched request |
| `Connection reset` | RST inside an established flow | RST always came from backend rather than proxy |
| HTTP 504 | Gateway/proxy emitted HTTP status response | Direct Java connect timeout |
| HTTP/2 `RST_STREAM` | Layer-7 stream cancellation | Mandatory TCP `tcp.flags.reset=1` |
| TLS handshake failure | TCP established, TLS alert/reset/cert error | SYN packet loss |

**Assigning root cause to the right layer** is the whole point: if PCAP proves TCP is clean while the backend stalls on a DB lock, changing MTU or firewall timers accomplishes nothing. Conversely, if a capture suffered collector drops while application SLOs remain green, tuning kernel TCP retransmission settings could spark a real outage.

## 25. SYN, FIN, RST, Zero Window, and Keepalives: Never Lump All Repeated SEQs Together

### 25.1. SYN Retransmissions During Handshake

~~~text
09:00:00.000  C:52000 → S:443  SYN SEQ=0
09:00:01.000  C:52000 → S:443  SYN SEQ=0  (retrans)
09:00:03.000  C:52000 → S:443  SYN SEQ=0  (retrans)
09:00:03.020  C reports connect timed out
~~~

Repeated SYNs without SYN/ACK mean TCP never established. Candidates include dropped SYNs, lost return SYN/ACKs, unreachable DNS IPs, routing/firewall/VPN/CNI blocks, or full listen/SYN backlogs. **SYN retransmissions are not "HTTP data loss"** because no HTTP session existed yet. Immediate `RST/ACK` replies produce `Connection refused` rather than SYN black holes.

### 25.2. FIN Retransmissions and Socket Closure

`FIN` consumes one sequence number and retransmits if its ACK drops. Repeated `FIN` frames do not mean "request payload retransmitted." `FIN` ACKs reflect connection teardown, whereas application `EOF` differs from `SocketException: Connection reset` (RST). Inspect TCP flags, SEQ/ACK, payload length, and socket lifecycle.

### 25.3. Pure ACKs Consume No Sequence Space

~~~text
Server sends:
  ACK=1001, LEN=0, SEQ=5001
  ACK=1001, LEN=0, SEQ=5001
  ACK=1001, LEN=0, SEQ=5001

This may signal duplicate ACKs, NOT
3 data retransmissions. tcp.len == 0 in all three records.
~~~

If a SPAN port mirrors one pure ACK thrice, `Dup ACK` counts triple artificially too. Check **ACK direction, preceding data segments, and SACK blocks** before concluding fast retransmit fired.

### 25.4. Zero Window and Persist Probes Are Not Packet Loss

When a receiver advertises **receive window = 0**, the sender pauses data and emits periodic zero-window probes. Probes repeat tiny byte boundaries or single probes and are often mistaken for congestion retransmissions. Inspect `tcp.analysis.zero_window`/`zero_window_probe`, `tcp.window_size_value`, negotiated window scaling from SYN, and receiver app read rates. A JVM blocked on threads, GC, or DB locks causes receive-buffer backpressure with zero wire drops.

### 25.5. TCP Keepalives Do Not Prove Packet Loss

TCP keepalives probe with a sequence offset prior to `SND.NXT`; missing replies in a **one-way capture** often reflect BPF filters or asymmetric mirroring rather than loss. Never count keepalive probes as payload retransmissions, and distinguish **TCP keepalives**, **HTTP/2 PING**, **app heartbeats**, and normal data ACKs when debugging idle VPN/NAT/LB timeouts.

### 25.6. IP Fragmentation and Tunneling

IP fragmentation, overlay encapsulation, and low MTUs hide TCP headers inside **second and subsequent IP fragments**, or wrap inner TCP inside outer headers. Lacking decoded TCP fields on a trailing IP fragment **never means a TCP segment went missing**. Inspect `ip.flags.mf`, fragment offsets, and reassembly for IPv4, noting IPv6 routers **never fragment transit traffic** (sources use Fragment headers). Never alter MTU/MSS without proving PMTUD/size mechanics.

## 26. Interpreting TLS, HTTP/2, and QUIC Inside PCAPs

### 26.1. TCP Retransmissions Remain Visible Under Encrypted TLS

TLS encrypts payloads without hiding TCP `SEQ/ACK/len`; you do **not** need HTTPS decryption keys to locate retransmitted TCP byte ranges. Still, **TLS record boundaries never align 1:1 with TCP segments**: one TLS record can span segments, one segment can bundle multiple records, and TSO/GRO shifts framing in captures.

Seeing two TCP frames carry overlapping TLS `Application Data` sequences indicates either TCP retransmission or duplicate capture. **Never report TLS `Application Data` counts as TCP retransmission counts.**

### 26.2. HTTP/2 `RST_STREAM` vs TCP `RST`

HTTP/2 uses `RST_STREAM` frames to cancel one stream while keeping the shared TCP connection open for sibling streams. TCP `RST` sets `tcp.flags.reset=1` and tears down the entire connection. When proxy logs mention `stream reset`, look for **HTTP/2 error codes** rather than hunting solely for TCP `RST`. A burst of TCP retransmissions on a multiplexed HTTP/2 socket stalls every active stream, yet TCP byte ranges alone cannot reveal which stream triggered it.

### 26.3. QUIC / HTTP/3 Runs Over UDP—Not `tcp.analysis.retransmission`

QUIC handles reliable delivery and loss detection over **UDP**, using packet numbers, ACK frames, and CRYPTO/STREAM frames rather than TCP `SEQ`. If browsers negotiate HTTP/3 over UDP/443, filtering `tcp.port==443` **misses the primary traffic completely**. Confirm negotiated ALPN/protocol, inspect UDP/443 flows, and use QUIC metadata per policy—never call QUIC loss recovery a TCP retransmission.

### 26.4. Match First Tool to Symptom

- `ConnectException`: inspect SYN/SYN-ACK/RST, routing, and resolved target IP.
- `Read timed out`: verify TCP establishment and response arrival, then compare server/gateway timings—do not assume loss.
- HTTP 504: an **HTTP response** arrived from a gateway; inspect upstream attempts and timers rather than SYN connect alone.
- TLS handshake failure: inspect certs, SNI, mTLS, and TLS alerts; repeated TCP records are secondary unless handshake bytes dropped.
- App content/checksum mismatch: TCP reassembly helps trace streams, though checksum offload or `snaplen` truncation frequently mimics payload defects.

## 27. Twelve Field Scenarios With Sample Diagnoses

### Scenario A — Wireshark Flags Retransmission, Receiver Never Missed Data

**Symptom:** Sender PCAP shows `SEQ=1001, LEN=1000` twice 220 ms apart, flagged `TCP Retransmission`. Receiver logs clean transaction success.

**Evidence:** Receiver PCAP proves the original segment arrived at 20 ms and a duplicate arrived at 240 ms; the receiver ACK sent at 21 ms is missing from the sender capture (DSACK strengthens this if present).

**Conclusion:** Evidence confirms a **spurious retransmission** emitted by the sender (original data reached the receiver). Separate **ACK return loss vs sender capture gap** next; never report data-path packet loss from the tag alone.

### Scenario B — Sender PCAP Omits a Segment, Cumulative ACK Jumps Past It

**Symptom:** Sender PCAP contains `SEQ=1` followed by `SEQ=2001`, tagged `Previous segment not captured`; immediately afterward, `ACK=3001` arrives.

**Evidence:** Complete receiver PCAP shows `SEQ=1001, LEN=1000`, app goodput is healthy, and sender capture stats record rising kernel capture drops in that window.

**Conclusion:** **Sender capture loss** strongly supported; zero evidence of network loss for `[1001,2001)`. Check buffer sizes, CPU load, or driver stats before naming the exact drop stage.

### Scenario C — 1 Gbit/s SPAN Port Receives 1.8 Gbit/s Mirror Load

**Symptom:** SPAN PCAP exhibits TCP gaps across hundreds of flows simultaneously during peak traffic, yet app SLOs and host receiver PCAPs remain spotless.

**Evidence:** Oversubscribed mirror port; switch mirror and collector interface drop counters climb while receiver TCP ACKs advance cleanly.

**Conclusion:** **Monitoring/SPAN loss**, providing zero grounds to claim production traffic dropped. Narrow capture scope or scale TAP/broker capacity under change approval rather than editing firewalls or TCP timers.

### Scenario D — Nearly Identical Records 4 Microseconds Apart

**Symptom:** Wireshark shows consecutive `SEQ=4001, LEN=1460` rows sharing IP ID and `TSval` on interface IDs 0 and 1, with zero ACKs in between.

**Evidence:** Host capture on `-i any`/bridge or bidirectional SPAN; wire TAP shows only one transmission with matching frame bytes/headers.

**Conclusion:** **Duplicate capture** fits cleanly. Use a documented derived deduplicated view for counting while retaining raw files and preserving distinct true retransmissions elsewhere.

### Scenario E — Sender Host Logs `tcp.len=64000`, Wire Shows MSS Packets

**Symptom:** Host capture displays a 64 KB record exceeding Ethernet MTU, prompting claims that jumbo packets fragmented/dropped.

**Evidence:** `ethtool -k` shows TSO/GSO active; wire TAP shows standard MSS-sized segments and normal receiver ACKs.

**Conclusion:** **Segmentation offload**; large host `skb` records do not imply wire jumbo frames. Never lower MTU or disable TSO in production from a pre-TSO capture.

### Scenario F — "Bad Checksum" Only on Outbound Host Packets

**Symptom:** Wireshark highlights outbound frames red for bad TCP checksums while the server processes requests normally with steady latency.

**Evidence:** NIC checksum offload enabled on sender; receiver/TAP captures validate clean wire checksums.

**Conclusion:** **Checksum offload artifact**. Investigate driver/wire corruption only if receiver/TAP counters log genuine checksum discards; never diagnose corruption from outbound host captures alone.

### Scenario G — ACK/SACK Gap Matches Missing Original at Receiver

**Symptom:** Sender emits P1, P2, P3; receiver logs P1 and P3, emits duplicate ACKs with SACK for P3, then gets retransmitted P2.

**Evidence:** Sender-side wire capture logged original P2; receiver capture (verified clean coverage and drop counters) **missed original P2**, emitted matching SACK gap, and only advanced ACK after retransmitted P2 arrived.

**Conclusion:** Strong support for **in-transit data loss or severe delay prior to the receiver**, though the dropping hop remains unknown. Capture both sides of suspect switches, VPNs, or firewalls with counters under approval.

### Scenario H — In-Flight Network Reordering Without Loss

**Symptom:** Receiver sees P3 ahead of P2, sends dup ACK + SACK, then gets P2 moments later, advancing cumulative ACK before the sender ever retransmits.

**Evidence:** Sender emitted P2 before P3 cleanly and never transmitted a second copy of P2.

**Conclusion:** **In-path reordering**, not TCP retransmission. Verify clock/queue ordering on the receiver capture as well to rule out collector artifacts.

### Scenario I — Flawed Pcapng Merge Reverses Time

**Symptom:** After merging two capture files, Wireshark flags bursts of `Out-Of-Order` and "retransmissions" where packet timestamps jump backward 500 ms.

**Evidence:** Unadjusted ~500 ms clock skew between the two collectors plus dual-hook records merged raw without UTC offset correction.

**Conclusion:** **Capture merge / clock skew artifact**. Analyze raw sources separately with documented clock offsets and controlled dedup—never cite merged heuristic tags as network loss.

### Scenario J — HTTP Timeout With Zero TCP Retransmissions

**Symptom:** Java throws `SocketTimeoutException: Read timed out` after 3 seconds with zero flagged TCP retransmissions.

**Evidence:** TCP/TLS established cleanly, request reached the backend, and app traces show a 4-second DB pool wait returning responses past the client deadline.

**Conclusion:** **Backend/application latency**, with zero evidence of packet loss. Neither raise MTU nor blindly bump read timeouts without fixing DB contention.

### Scenario K — Large HTTPS Upload Over VPN Triggers Retransmissions and Timeouts

**Symptom:** TLS handshakes and small GETs succeed, yet large uploads over IPsec retransmit and time out. SYN shows `MSS=1460` despite tunnel overhead, and ICMP PMTUD/Packet Too Big is filtered.

**Evidence:** Retransmissions correlate strictly with large packets exceeding tunnel inner MTU; ICMP Type 3/Code 4 or ICMPv6 Type 2 PTB is dropped; small vs large payload controls diverge cleanly across complete multi-point captures.

**Conclusion:** Strongly supports **PMTUD black hole / MTU mismatch**. Measure exact encapsulation overhead, IPv4/IPv6 paths, and policies under change control before adjusting MSS/MTU/ICMP—never deploy unverified sample constants.

### Scenario L — Receiver NIC RX Drops Cause Real Loss and Capture Gaps Together

**Symptom:** Receiver `rx_missed_errors`/driver drop counters spike under heavy PPS alongside CPU softirq saturation; sender shows original + retransmissions.

**Evidence:** Hardware/driver counters rise during the incident window, receiver sends ACK/SACK gaps, app throughput drops, and the receiver capture hook **misses** originals dropped before the kernel hook.

**Conclusion:** Candidate **receiving-host/NIC packet loss**, distinct from SPAN-only drops—engage NIC/driver owners over IRQ, RSS/RPS, and ring buffers. Still correlate driver counter semantics specifically to the failing flow rather than treating host-wide NIC drops as per-packet proof.

## 28. Decision Tree: Retransmitted on the Wire or Missing From Capture?

~~~mermaid
flowchart TD
  A["PCAP shows retransmission label or SEQ gap"] --> B["Isolate TCP flow epoch, direction,<br/>SEQ range, ACK/SACK, and timestamps"]
  B --> C{"Complete metadata:<br/>interface/filter/clock/drops/offload?"}
  C -->|"No"| Q["Mark CAPTURE_LIMITED; gather metadata / second vantage"]
  C -->|"Yes"| D{"Same byte range appears in multiple<br/>records inside one capture?"}
  D -->|"No"| E{"ACK advances past missing range<br/>or receiver PCAP holds it?"}
  E -->|"Yes"| F["Suspect capture gap / offload / record ordering"]
  E -->|"No / Unknown"| G["Insufficient proof: missing range<br/>may be loss, filter, or reorder"]
  D -->|"Yes"| H{"Records nearly identical,<br/>microseconds apart, multi-interface/SPAN?"}
  H -->|"Yes"| I["Suspect duplicate capture; check TAP/host and interface IDs"]
  H -->|"No"| J{"Proof of two distinct<br/>sender emissions?"}
  J -->|"No"| K["Heuristic label only; check sender/receiver/TAP or ACK/SACK"]
  J -->|"Yes"| L{"Did receiver get original<br/>prior to resend?"}
  L -->|"Yes"| M["True resend, possibly SPURIOUS;<br/>check ACK loss/delay/DSACK"]
  L -->|"No, receiver gap proven"| N["Data loss/delay prior to receiver<br/>plausible; hop still unlocated"]
  L -->|"No receiver evidence"| O["True resend observed;<br/>original arrival UNKNOWN"]
  F --> P["Add counters / ACK check / 2nd vantage"]
  G --> P
  I --> P
  K --> P
  M --> P
  N --> P
  O --> P
  P --> R["State conclusion with confidence and limits;<br/>never tweak config from labels alone"]
~~~

### 28.1. Investigation GO/HOLD Rules

| State | What It Supports | What It Cannot Authorize Yet |
| --- | --- | --- |
| **Observed label only** | Logging an anomaly to inspect | Claiming loss rate or blaming a hop |
| **Two SEQ ranges overlap** | Suspecting data resend or capture duplicate | Claiming two wire transmissions |
| **True sender resend proven** | Sender definitely retransmitted | Proving original data dropped |
| **Receiver SACK gap** | Receiver held a hole when sending ACK | Ruling out simple reordering |
| **Receiver original + later resend** | Supports spurious retransmission | Proving ACK loss without sender ACK checks |
| **Matched sender+receiver PCAPs, clean coverage** | Separates path loss vs capture vs spurious | Blaming an unmeasured intermediate hop |
| **Mirror drop counters + healthy hosts** | Proving capture/mirror bottleneck | Modifying production TCP or routes |

**Corrective rule:** if collector drops explain the PCAP, fix the **observability pipeline** rather than TCP parameters. Only when dual-point evidence proves real data or ACK loss should you escalate to path/device isolation—and always correlate app/DNS/TLS/HTTP before ruling out non-network timeouts.

## 29. Paper Labs: Eight Given SEQ/ACK Traces With Solutions

The traces below are **illustrative exercises** using relative TCP SEQ/ACK numbers. Document assumptions for every trace instead of blindly echoing labels.

### Lab 1 — Duplicate ACK Followed by Retransmission

~~~text
Client→Server              Server→Client
t=0.00  SEQ=1 LEN=1000
t=0.01  SEQ=1001 LEN=1000
t=0.02  SEQ=2001 LEN=1000
                              t=0.03  ACK=1001 SACK=[2001,3001)
                              t=0.04  ACK=1001 SACK=[2001,3001)
t=0.05  SEQ=1001 LEN=1000
                              t=0.06  ACK=3001
~~~

**Questions:** (a) Which byte range is missing at t=0.03? (b) What is the t=0.05 transmission? (c) Can you declare network packet loss definitively?

**Solution:** (a) `[1001,2001)`; the server holds `[2001,3001)` and awaits byte 1001. (b) `SEQ=1001, LEN=1000` repeats the same range, **consistent with a true TCP retransmission** (verify not a duplicate capture). (c) From one vantage without a verified receiver capture, **not yet**—reordering could still explain it. If trusted receiver captures confirm no original arrived before t=0.05, loss/delay before the receiver is strongly supported.

### Lab 2 — Cumulative ACK Advances Past a Missing File Range

~~~text
Sender PCAP:
  #10  C→S SEQ=1     LEN=1000
  #11  C→S SEQ=2001  LEN=1000  [Previous segment not captured]
  #12  S→C ACK=3001

Receiver capture:
  #a   C→S SEQ=1     LEN=1000
  #b   C→S SEQ=1001  LEN=1000
  #c   C→S SEQ=2001  LEN=1000
~~~

**Question:** Is there any evidence the receiver lost data `[1001,2001)`?

**Solution:** No; the receiver **received** that exact range cleanly and returned `ACK=3001`. The sender capture missed the record (or differed via offloads/filters). Combined with sender kernel capture drops, **capture gap** wins cleanly—`previous_segment_not_captured` proves zero wire loss here.

### Lab 3 — Identical Multi-Interface Capture Records

~~~text
Record   Interface  Time            SEQ   LEN   IPv4 ID   TSval
  51        0        2.000001        5001  1000   7810      30140
  52        1        2.000004        5001  1000   7810      30140

Sender-side TAP confirms only one wire emission.
~~~

**Question:** True retransmission or duplicate capture?

**Solution:** With a verified TAP seeing **one** transmission and two multi-interface records separated by 3 μs carrying identical headers, **duplicate capture** is the sound conclusion. Preserve the raw PCAP and use a documented deduplicated view for stats without stripping real retransmissions elsewhere.

### Lab 4 — Offload Produces One Oversized Record

~~~text
Sender host: SEQ=1001 LEN=6000
Wire TAP:    SEQ=1001 LEN=1460
             SEQ=2461 LEN=1460
             SEQ=3921 LEN=1460
             SEQ=5381 LEN=1460
             SEQ=6841 LEN=160
Receiver ACK=7001
~~~

**Question:** Did packet loss occur, and why did the host record exceed MSS?

**Solution:** `[1001,7001)` split cleanly across 5 wire segments, and `ACK=7001` confirms contiguous receipt—zero loss. A pre-TSO/GSO kernel `skb` produced the `tcp.len=6000` host record. **Never infer jumbo wire frames** when the wire TAP confirms standard MSS segmentation.

### Lab 5 — Spurious Retransmission After Original Already Arrived

~~~text
Sender capture:
  C→S SEQ=1001 LEN=1000 at t=0.000
  C→S SEQ=1001 LEN=1000 at t=0.250

Receiver capture:
  Original arrives t=0.020
  Duplicate arrives t=0.270
  Receiver ACK=2001 generated at t=0.021
~~~

**Questions:** (a) Did original data drop before the receiver? (b) Was there a true retransmission? (c) Does this alone prove ACK packet loss?

**Solution:** (a) No—receiver logged the original first. (b) Yes, assuming verified two sender transmissions, the second is **spurious for data delivery**. (c) Not necessarily—the ACK could have dropped, arrived late, been hidden by a sender capture filter, or collided with an aggressive timer; inspect the ACK path and sender state.

### Lab 6 — Sender Retransmits While Receiver Sees Only One Copy

~~~text
Wire TAP near sender:
  t=0.000  C→S SEQ=1 LEN=1000
  t=0.300  C→S SEQ=1 LEN=1000 (second transmission)

Receiver capture:
  t=0.320  C→S SEQ=1 LEN=1000 (one observed copy)
  t=0.322  S→C ACK=1001
~~~

**Question:** Is this enough to prove the original dropped on the network?

**Solution:** It offers **strong support** that the original never reached the receiver capture during that window **if** receiver coverage, filters, offloads, drop counters, and synced clocks are all verified. Still check whether receiver capture dropped the first record, and pair with NIC/device counters—hop location remains unknown.

### Lab 7 — ACK Loss Triggers Sender Retransmission

~~~text
Receiver:
  t=0.100 original [1001,2001) arrives, ACK=2001 sent.
  t=0.400 retrans [1001,2001) arrives, DSACK may appear.

Sender:
  t=0.080 original sent.
  no ACK observed by sender by deadline.
  t=0.380 retrans same bytes.

Network tap near receiver sees ACK depart receiver,
tap near sender does not see that ACK arriving.
~~~

**Question:** Is loss on the data path or ACK path, and why check capture integrity?

**Solution:** Original data reached the receiver. Dual-TAP correlation supports **ACK-path loss or severe delay**, not data loss—provided both TAPs verify identical ACK identity/epoch, synced clocks, clean drop stats, and no mismatched filters. Without verified capture integrity, list those limits explicitly.

### Lab 8 — Reordering With Zero Retransmissions

~~~text
Sender emits:
  t=0.00 P1: SEQ=1    LEN=1000
  t=0.01 P2: SEQ=1001 LEN=1000
  t=0.02 P3: SEQ=2001 LEN=1000

Receiver sees:
  t=0.03 P1
  t=0.04 P3  => ACK=1001 SACK [2001,3001)
  t=0.05 P2  => ACK=3001

Sender emits NO copy of P2 after t=0.01.
~~~

**Question:** Can the receiver capture still display `Out-Of-Order` and `Dup ACK`, and is this a retransmission?

**Solution:** Yes—P3 arrived ahead of P2, keeping cumulative ACK at 1001 until P2 filled the hole. **Zero true retransmission** happened because the sender never resent P2. If you hold only the receiver PCAP, still check capture queue reordering alongside sender emission order.

### 29.1. How to Grade PCAP Lab Write-Ups

Every complete write-up must separate four parts:

1. **Direct observations:** SEQ intervals, ACK/SACK, timestamps, capture hook, and completeness checks.
2. **Supported classification:** true resend, capture gap, capture duplicate, reordering, or unknown—with confidence level.
3. **What remains unknown:** exact dropping hop, ACK loss vs capture gap, offload/policy, or application impact.
4. **Lowest-impact next measurement:** authorized second-vantage PCAP, drop counters, sender TCP telemetry, or server request-ID logs.

The objective is **eliminating overclaiming**, never reflexively guessing "network broken" or "Wireshark broken."

## 30. Self-Check Questions With Answers: 32 Short Scenarios

### 30.1. SEQ, ACK, and TCP Retransmissions

**Q1.** Which byte range does segment `SEQ=3001, tcp.len=1460` carry, and what is the next expected SEQ?

*Answer:* `[3001,4461)`, i.e., bytes 3001..4460; next SEQ is `4461`. Do not add 1 because data payload without SYN/FIN uses exact byte length.

**Q2.** Client sent `SEQ=1001, LEN=1000` and server replied `ACK=2001`. Does that prove the app committed the data to its database?

*Answer:* No. ACK confirms **contiguous TCP receipt** up to byte 2000, proving nothing about userspace reads, handlers, or commits.

**Q3.** Wireshark shows two pure ACKs (`tcp.len=0`) sharing `SEQ=1001`. Count them as two data retransmissions?

*Answer:* No. Pure ACKs carry zero payload and advance no data sequence numbers; investigate duplicate ACKs/flow control, duplicate capture, and flags.

**Q4.** When `SYN` has `SEQ=0, LEN=0`, why does the peer reply `ACK=1`?

*Answer:* TCP `SYN` consumes one sequence number despite carrying zero application payload. `FIN` likewise consumes 1; pure ACKs consume 0.

**Q5.** Receiver replies `ACK=1001, SACK=[2001,3001)`. Which range is needed before cumulative ACK can advance?

*Answer:* `[1001,2001)`. Receiver holds 2001..3000 yet lacks the hole at 1001..2000 (either dropped or delayed).

**Q6.** Two data records `SEQ=1001, LEN=1000` sit 200 ms apart in a sender host PCAP. Did both definitely cross the wire?

*Answer:* Not confirmed; pre-NIC host hooks can suffer duplicate captures. Verify with TAP/receiver/ACK evidence and interface metadata. Even if two wire sends occurred, original data loss isn't proven yet.

**Q7.** Receiver saw original then duplicate later. Can we label the resend spurious?

*Answer:* Yes, once verified that the sender truly sent twice and the original arrived first—**spurious with respect to data recovery**. Whether ACK loss, timer jitter, or reordering triggered it still needs evidence.

**Q8.** Repeated SYN retransmissions without SYN/ACK in a sender PCAP—does that prove the HTTP server handler is slow?

*Answer:* No. The TCP handshake never finished. Check resolved IP, routes, firewall drops/return paths, listeners, and capture completeness before blaming HTTP.

### 30.2. Capture Loss and Offloads

**Q9.** Wireshark prints `Previous segment not captured`. Is "the switch dropped the packet" accurate?

*Answer:* No. It signals a gap in the **capture's analysis sequence**, equally explainable by wire loss, collector loss, BPF filters, or reordering.

**Q10.** `tcpdump` prints `packets dropped by kernel: 0`. Does that prove the PCAP is 100% lossless?

*Answer:* No. NIC/driver/mirror drops, capture filters, userspace drops, and offloads can still omit or reshape records. Document tool/OS counter semantics.

**Q11.** Receiver NIC `rx_missed_errors` climbs right alongside TCP ACK/SACK gaps. Is this merely a capture artifact?

*Answer:* Likely not. NIC hardware/driver discards **before the capture hook** cause genuine data-path loss for the host. Check driver counter definitions, flow correlation, and sender/receiver traces.

**Q12.** Two byte-for-byte identical PCAP records sit 2 μs apart on two interface IDs. Must that be a TCP retransmission?

*Answer:* No. Almost certainly **the same frame recorded twice** (SPAN, `veth`, bridge). Check TAPs, mirror config, timestamps, and headers without altering raw files.

**Q13.** TSO is active and the sender capture logs `tcp.len=6000` on a 1500-MTU link. Did IP fragmentation happen on the wire?

*Answer:* No. Pre-TSO sender captures see large `skb` allocations before the NIC slices them into MSS-sized TCP segments—not IP fragments.

**Q14.** GRO produces fewer packets on the receiver PCAP than the sender PCAP. Is that packet loss?

*Answer:* Not by itself. GRO/LRO aggregates incoming frames; compare **TCP byte ranges, ACK advancement**, and hook positions rather than packet counts.

**Q15.** Outbound packets in a sender PCAP show bad TCP checksums while peer ACKs look healthy. What do you check first?

*Answer:* Checksum offload. Outbound host hooks capture packets before NIC checksum completion; verify at receiver/TAP instead of declaring wire corruption.

**Q16.** What does `frame.len=1514, frame.cap_len=96` tell you?

*Answer:* Each packet record was **truncated to 96 bytes by snaplen**, not sent as a 96-byte packet on the wire. TCP options and payloads may be clipped.

### 30.3. Clocks, Capture Vantages, and Correlation

**Q17.** Two captures were merged into one file, with one clock lagging 300 ms, creating massive `Out-Of-Order` counts. Does that prove network reordering?

*Answer:* No. Inspect each raw source individually and correct clock offsets/uncertainties before concluding anything about wire ordering.

**Q18.** A 1 Gbit/s SPAN destination receives 1.8 Gbit/s of mirrored load. Can SEQ gaps appear in the PCAP with zero production packet loss?

*Answer:* Yes. Mirror oversubscription drops mirrored copies while the switch forwarding plane stays healthy; inspect mirror drops and receiver hosts.

**Q19.** Receiver PCAP lacks `SEQ=1001` present on sender PCAP. Did the network drop it for certain?

*Answer:* Not until receiver drops, filters, offloads, interfaces, and clocks are checked. Verified coverage plus matching ACK/SACK gaps builds strong support.

**Q20.** Comparing two PCAPs across an HTTP CONNECT proxy, why don't client SEQs match backend SEQs?

*Answer:* Proxies terminate TCP and originate **separate backend connections with fresh ISNs**; correlate using proxy request/connection IDs rather than TCP SEQs.

**Q21.** NAT translates source IP and port. Does that prevent comparing both sides?

*Answer:* Usually not. Standard L3/L4 NAT preserves TCP sequence spaces; use NAT translation mappings and timestamps/ports cleanly instead of guessing by IP suffix.

**Q22.** Does Wireshark `tcp.stream=12` in the sender PCAP guarantee `tcp.stream=12` in the receiver PCAP?

*Answer:* Never. `tcp.stream` is a **file-local sequential index**. Match flows across files using 5-tuples, ISNs, timestamps, and NAT tables.

**Q23.** `frame.time_delta_displayed` looks huge after filtering `tcp.analysis.retransmission`. Does that delta prove RTO?

*Answer:* No. Displayed deltas skip hidden frames and can span different flows; isolate the exact flow, compare original vs resend timestamps, verify clock accuracy, and check sender timers.

**Q24.** Receiver sends `ACK=3001` while the sender PCAP lacks `[1001,2001)`. Why is "receiver lost 1,000 bytes" flawed?

*Answer:* Cumulative `ACK=3001` confirms contiguous receipt prior to 3001 (assuming an authentic peer ACK), meaning a **sender capture gap** never proves receiver loss.

### 30.4. Application, Security, and Reporting

**Q25.** Client sees `Read timed out`, backend logs 4s DB pool wait, and TCP/TLS passed. Should we increase TCP RTO?

*Answer:* Unjustified. Backend latency breached the read deadline with zero proven network loss. Address SLOs, DB pools, queues, and idempotent retry limits.

**Q26.** Is HTTP/2 `RST_STREAM` the same as a TCP `RST`?

*Answer:* No. `RST_STREAM` cancels one L7 stream without setting `tcp.flags.reset==1`; inspect stream errors, proxy logs, and TCP state separately.

**Q27.** Can you locate HTTP/3 QUIC over UDP/443 retransmissions using `tcp.analysis.retransmission`?

*Answer:* No. QUIC implements its own packet-number loss recovery over UDP; inspect protocol selection and QUIC dissectors/telemetry.

**Q28.** Wireshark shows 50 retransmissions out of 1,050 TCP frames. May we report 4.76% network packet loss?

*Answer:* No. `50 / 1050 ≈ 4.76%` is solely the **share of heuristically flagged records** under that file's filters—spurious resends, capture duplicates, pure ACKs, offloads, and gaps invalidate treating it as physical loss %.

**Q29.** Why avoid disabling GRO/TSO in production just to make Wireshark prettier?

*Answer:* It alters CPU/throughput/latency across all traffic; changes require approvals, baselines, and rollback. Prefer wire TAPs or document offload artifacts cleanly.

**Q30.** With only one single-vantage PCAP and zero drop counters, what confidence should you report?

*Answer:* Mark literally seen tags/fields as `OBSERVED_IN_CAPTURE` and physical network loss as `PLAUSIBLE / UNVERIFIED`, listing missing receiver captures, clocks, filters, offloads, and safe next steps.

**Q31.** Can DSACK appear during spurious retransmissions, and is it mandatory?

*Answer:* It can appear when negotiated and supported, yet absence never rules out spurious retransmissions (negotiation, OS differences, capture gaps, or ACK drops can hide DSACK).

**Q32.** A reviewer gets a PCAP asserting "the switch dropped 20% of packets" with zero info on capture hook, BPF, counts, or time window. What do you demand?

*Answer:* Demand an evidence manifest with hashes, 5-tuple, original/resend SEQ ranges, sender/receiver/TAP sources, capture drops and clocks, exact numerator/denominator math, and counter-evidence before rejecting or approving switch changes.

## 31. 20-Step Runbook: From Raw PCAP to Causal Conclusion

### Phase A — Lock Down Symptoms and Evidence Integrity

1. **Record case and symptom:** incident ID, request/trace ID, app/process, client/server roles, src/dst IP:port, protocol, UTC window, timeout/HTTP status, and retry count.
2. **State crisp sub-questions:** "Did sender re-emit?", "Did original reach receiver?", "Did the PCAP drop records?", "Which hop dropped?"—never lump into "packet loss."
3. **Preserve raw captures:** store read-only copies, SHA-256 hashes, tool versions, and retention metadata; never overwrite with filtered/deduped edits.
4. **Verify capture points:** sender/receiver/mirror/TAP, NIC vs virtual hook, Pod `veth`/netns, SPAN directions, inner/outer tunnels, and LB/proxy boundaries.
5. **Verify filters and completeness:** exact capture BPF, snaplen, full-duplex ACK visibility, packet counts, NIC/driver/kernel/mirror drop counters, and timestamp ordering.
6. **Verify clocks:** UTC, NTP/PTP offset/uncertainty, capture timestamp source, and alignment with app/proxy logs; call out whenever cross-host arrival comparison is unsafe.

### Phase B — Analyze Each TCP Connection Epoch

7. **Isolate the exact flow:** 5-tuple + SYN/handshake epoch, IPv4/IPv6, NAT/proxy mapping, and file-local stream ID.
8. **Trace TCP lifecycle:** SYN, SYN/ACK, ACK, TLS/HTTP framing, and FIN/RST without confusing SYN resends for data resends.
9. **Tabulate data intervals:** frame number, timestamp, direction, absolute/relative SEQ, `tcp.len`, end SEQ, TCP flags, `TSval`/IP ID, and interface ID.
10. **Trace ACK/SACK/DSACK:** next expected byte, gaps, duplicate-receipt evidence, delayed ACKs, SACK Permitted state, and ACK return path.
11. **Inspect Wireshark tags:** retransmission/fast/spurious/out-of-order/previous segment not captured, strictly as leads rather than conclusions.
12. **Pair originals with suspected repeats:** compare byte overlaps, timing, header fingerprints, hooks, and duplicate-capture exposure.
13. **Account for offload and truncation:** TSO/GSO/GRO/LRO, partial checksums, `snaplen` clipping, IP fragments, and dissector reassembly settings.
14. **Classify preliminarily:** `TRUE_RETRANSMISSION_OBSERVED`, `POSSIBLE_CAPTURE_DUPLICATE`, `CAPTURE_GAP`, `NETWORK_REORDERING_SUSPECTED`, or `UNDETERMINED` with explicit bounds.

### Phase C — Isolate Cause and Hand Off Safely

15. **Correlate a second vantage if available:** sender TAP vs receiver PCAP, clock offsets, and NAT/connection mappings—compare SEQ intervals and ACK advance, never raw frame counts.
16. **Inspect hop-specific counters:** mirror oversubscription, NIC RX/TX drops, driver counters, kernel capture drops, TCP retrans/RTO stats, and authorized CNI/firewall counters.
17. **Cross-check application outcomes:** TCP connect/read timing, TLS verification, HTTP status, proxy buffering, and backend DB queues—app timeouts do not require wire loss.
18. **Test rival hypotheses explicitly:** ACK loss, reordering, offload, SPAN duplication/drops, receiver NIC drops, PMTUD, clock skew, and missing frames, naming what would refute each.
19. **Write a scoped finding with confidence:** include raw hashes, frame IDs, SEQ ranges, ACK/SACK/timing, and exact bounds separating proven loss segments from unknown hops.
20. **Execute safe next actions:** collect missing counters/captures or prepare owner-approved route/firewall/MTU/NIC/pool changes with baselines, rollback, and positive/negative tests—never change configs off a single red tag.

### 31.1. High-Signal Decision Table for Next Steps

| Current Observation | Highest-Signal Next Check | Avoid Doing |
| --- | --- | --- |
| Sender `Previous segment not captured` yet receiver ACK advances past gap | Check sender kernel/NIC capture drops, offloads, sender BPF filter | Blaming the switch for drops |
| Original + resend at sender, receiver got original cleanly | Inspect ACK path, DSACK, RTO/fast triggers, capture completeness | Treating retrans counts as data loss |
| Sender emitted original, receiver lacks it with SACK gap | Add multi-vantage captures/counters to bracket the link | Naming an unmeasured intermediate hop |
| Identical SPAN headers across interfaces | Check mirror directions/`veth`, create logged derived dedup | Overwriting raw captures |
| Host capture packet > MSS | Check TSO/GSO/GRO, wire TAP, and byte ranges | Claiming wire jumbo frames |
| Bad checksum only on outbound host capture | Verify checksum offload and receiver capture | Disabling checksum validation in production |
| App read timeout on healthy TCP | Match request IDs across proxy, server, and DB spans | Tuning MTU or RTO before isolating the layer |
| HTTP/3 QUIC traffic | Switch to UDP/QUIC inspection | Looking up `tcp.analysis.retransmission` |

### 31.2. STOP / HOLD / GO Criteria When Evidence Is Thin

~~~text
STOP causal attribution:
  - Capture hook or BPF filter is unknown.
  - One-way traffic only, lacking return ACKs.
  - High/unknown capture drops or untrusted clocks.
  - Traffic crosses a terminating proxy with no mapping.
  - Claim requires wire emissions while holding only pre-TSO host captures.

HOLD remediation:
  - Real data loss is not yet separated from capture gaps.
  - ACK loss, reordering, and receiver pressure remain unseparated.
  - Missing change approval, rollback, or security verification tests.

GO re-analysis:
  - Read-only pass over raw authorized PCAPs.
  - Cross-check byte ranges, drop counters, and sender/receiver logs.
  - Document confidence level and missing evidence for the next engineer.
~~~

## 32. Reproducible Investigation Report Template for Suspected Retransmissions

~~~text
INCIDENT: INC-248
Symptom:
  2026-12-08 09:14-09:17 UTC; Java client GET /ready sees
  intermittent connect/read timeouts from checkout Pod zone-b.

PCAP EVIDENCE:
  E-014 sender-host capture, sha256=<real digest>
  E-015 receiver-host capture, sha256=<real digest>
  Source identities / exact 5-tuples / NAT mapping: ...
  Interface+netns: sender eth0 / receiver eth0
  Capture filter, snaplen, tool version, dropped counters: ...
  Clock quality / offset / uncertainty: ...

FLOW ANALYZED:
  Connection epoch: SYN/ISN and 5-tuple identified
  Original: E-014 frame 110 SEQ=1001 LEN=1000 at t=...
  Retrans: E-014 frame 141 SEQ=1001 LEN=1000 at t=...
  Receiver original: E-015 frame 83 SEQ=1001 LEN=1000 at t=...
  Receiver duplicate: E-015 frame 99 SEQ=1001 LEN=1000 at t=...
  ACK/SACK: E-015 frame 84 ACK=2001, DSACK? ...

OBSERVATION:
  Sender-side records and receiver-side correlated records show
  repeated data byte range [1001,2001).
  Receiver observed original before later copy.

INFERENCE:
  Retransmission likely spurious for data delivery.
  Initial data packet was not lost before receiver capture point.
  ACK path loss/delay or sender capture gaps remain hypotheses.

NOT PROVEN:
  Which hop lost/delayed ACK, if any.
  Whether all flows/time windows have same pattern.
  Whether application timeout was caused by this retransmission.

NEXT SAFE TEST:
  Read-only ACK-direction capture/counters at sender and gateway;
  correlate Java request ID + proxy/backend response times.

MITIGATION POLICY:
  No RTO/MSS/firewall tuning until root cause supported,
  owner/approval/rollback and security negative tests ready.
~~~

**Confidence definitions:** `OBSERVED` for literal capture fields/records, `CORRELATED` when both sides match epoch/range/time closely, `SUPPORTED` for conclusions backed by strong multi-source evidence and few counter-indicators, `PLAUSIBLE` for untested leads, and `UNVERIFIED` when data is absent. Keep conclusions **tightly scoped** to the tested flow, window, and source rather than generalizing to "the entire network."

### 32.1. Sample Artifact Registry

| ID | Type | Source & Hook | Extract | Limitations |
| --- | --- | --- | --- | --- |
| E-014 | PCAP | Sender Pod netns `eth0` | `frame 110/141, tcp.stream=12` | Pre-TSO; kernel drops unrecorded |
| E-015 | PCAP | Receiver NIC `eth0` | `frame 83/99, ACK=2001` | GRO active; clock ±15 ms |
| E-016 | LOG | Java client | `request_id, connect/read elapsed` | JVM DNS cache differs from OS |
| E-017 | METRIC | Sender TCP telemetry | retrans/RTO counters | Host-wide counters, not per-flow |
| E-018 | NIC | `ethtool -S` | RX queue/drop counts | Driver-specific, window aggregate |
| E-019 | NETWORK | Gateway/flow logs | NAT/firewall verdicts | Aggregation/sampling differ from PCAP |

Even inside a multi-interface `pcapng`, the **manifest must name exact interface IDs and roles** for cited frames. Replace placeholder hashes with true SHA-256 digests in live cases, and store restricted vaults with redacted copies rather than pasting payloads, tokens, or PII into wide tickets.

### 32.2. Sample Verification Recipe

~~~text
Recipe ID: RV-248-03
Inputs:
  raw E-014, E-015; verify SHA-256 and read-only access.
  Wireshark/TShark version documented.

1. In E-014, identify stream by 5-tuple + SYN epoch.
2. Filter tcp.stream == 12; locate frames 110 and 141.
3. Compare absolute SEQ, LEN, flags, TSval, IPID, timestamps.
4. In E-015, identify equivalent connection (not same stream index).
5. Locate original/repeated byte range [1001,2001), compare times
   with clock offset correction and uncertainty.
6. Inspect cumulative ACK/SACK/DSACK and source/server logs.
7. Compare offload/capture drops; no assumption of zero loss.

Expected observation:
  Receiver saw original first; retrans later.

Failure criteria:
  If session mapping, clock, original or repeated record mismatch,
  mark claim UNVERIFIED/REVISED. Do not change raw files to force match.
~~~

## 33. Verifying Remediation After Root Cause Is Proven

Although **this lesson does not ask for config changes**, disciplined PCAP reading pays off by steering fixes to the right layer:

### 33.1. If Root Cause Is Mirror / Capture Loss

Owner actions: increase collector/broker capacity, narrow mirror scope/PPS, tune bounded capture rings, or deploy capacity-matched TAPs. Acceptance criteria:

- Mirror/NIC/kernel drop counters fall over matched traffic classes without exposing sensitive payloads.
- Sender and receiver PCAPs **reconcile byte intervals cleanly** in controlled tests.
- Zero unwarranted tweaks to TCP retransmission timers, app timeouts, or firewalls just to "clean up graphs."
- Capture retention and privacy policies stay intact with zero production SLO impact.

### 33.2. If Root Cause Is Genuine Data-Path Loss

Fixes **target the isolated hop**: buffer/queue congestion, physical errors or failing optics, CNI/VPN policy, PMTUD/MTU, firewall state/limits, or return routing—never act before locking down the layer/hop. Acceptance criteria:

- Original segments reach the receiver reliably, shrinking SACK/ACK gaps and sender retransmissions across **the same client cohort**.
- Both TCP/app error rates and SLOs improve—not merely Wireshark highlight counts.
- Unrelated flows and IP families show zero regression, and security negative firewall/TLS checks pass.
- Post-change/rollback runtime state and existing vs fresh connections are verified rather than assuming controller convergence equals dataplane convergence.

### 33.3. If Retransmissions Are Spurious (ACK Loss or Reordering)

Inspect return-path routing, asymmetry, ECMP reordering, queuing, tunnels, and NIC/capture hooks. Never blindly loosen RTO or congestion-control sysctls: modern stacks run nuanced loss detection where naive tuning worsens tail latency. Any owner-approved change requires baselines, blast-radius bounds, canarying, rollback, before/after metrics, and negative controls.

### 33.4. If TCP Is Healthy While the Application Times Out

Cross-check gateway/HTTP status, TLS verification, and backend queues/DB pools/GC/threads by request ID. A `SocketTimeoutException: Read timed out` fires cleanly over a lossless TCP link whenever the backend misses the deadline—tidying up PCAPs **fixes nothing** in application stalls.

## 34. Misconceptions Table: Why Reading PCAPs Leads to Wrong Conclusions

| Misconception | Why It Fails or Misleads | Correct Phrasing / Check |
| --- | --- | --- |
| "Wireshark says `Retransmission` = network drop" | Heuristic tag; could be spurious, duplicate capture, or capture gap | Compare SEQ ranges, both ends, ACK/SACK, capture metadata |
| "One retransmission = one original data packet dropped" | ACK loss, reordering, and premature timers trigger resends | Check original arrival at receiver and ACK path |
| "`Previous segment not captured` = dropped on wire" | Only indicates a gap in file/analysis state | Check capture drops, filters, offloads, and ACK advance |
| "Retrans frames / all frames = physical loss %" | Pure ACKs, offloads, SPAN duplicates, and wrong denominators | Define exact repeated emissions/bytes and state limits |
| "Not in PCAP means it never happened" | NIC, kernel, mirror, BPF, snaplen, and clock gaps | Scope claims strictly to verified capture coverage |
| "`Dropped by kernel: 0` proves zero loss anywhere" | Covers only one kernel capture buffer | Verify NIC, driver, SPAN, and network device counters |
| "NIC `RX dropped` = this flow lost packets" | Interface counter aggregates all flows | Correlate specific flow timestamps and queues |
| "Two records with same SEQ are definitely retransmissions" | SPAN, bridges, and `veth` duplicate single frames | Check fingerprints, interface IDs, spacing, TAP, ACKs |
| "Same `TSval` guarantees duplicate capture" | Fast retransmissions within one clock tick share `TSval` | Combine multiple header/timing/ACK signals |
| "Different IPv4 IP ID guarantees retransmission" | IPID can be zeroed, random, or rewritten | Check epoch, byte intervals, timing, and path |
| "Every segment must match MSS" | TSO/GSO/GRO and resegmentation alter record sizes | Compare unique bytes and use wire TAPs when needed |
| "Bad checksum on sender PCAP = wire corruption" | NIC outbound checksum offload runs post-hook | Compare receiver/TAP captures and offload flags |
| "`cap_len=96` means packet was 96 bytes on wire" | Snaplen clipped the file copy; check `frame.len` | Inspect `cap_len` vs `len` and header truncation |
| "`ACK=3001` means app processed 3,000 bytes" | TCP ACK confirms only transport receive buffer state | Correlate app logs, operation IDs, and responses |
| "Duplicate ACK proves fast retransmit ran" | Could be reordering or duplicate capture; stacks vary | Inspect sender emissions, SACK, timers, and OS stack |
| "SACK gap guarantees a packet dropped permanently" | Reflects hole state at one instant; reordering closes it | Track ACK/SACK progression and receiver PCAP |
| "No DSACK means retransmission can't be spurious" | DSACK may not be negotiated or visible | Compare original arrival time vs resend at receiver |
| "`tcp.stream=12` matches across PCAP files" | Stream indices are strictly file-local | Correlate 5-tuple, ISN, time, and NAT mappings |
| "Sender host 64 KB record = wire jumbo packet" | Pre-NIC TSO/GSO offload | Confirm wire sizing via TAP and `ethtool -k` |
| "Timestamps in merged PCAPs equal wire order" | Clock skew and collector queue jitter | Analyze unmerged raw files with clock uncertainty |
| "SPAN loss means customers lost packets" | Oversubscribed mirror drops only monitoring copies | Check mirror counters vs receiver host health |
| "Knowing a packet dropped tells you which router dropped it" | Requires measurements upstream and downstream of hop | Dual-vantage PCAPs plus hop drop counters |
| "One source capture isolates ACK loss" | Sender filters/hooks may omit return ACKs | Capture ACK direction at both ends with synced clocks |
| "Zero retransmissions proves zero network issues" | Could be zero traffic, capture gaps, QUIC/UDP, or app timeouts | Check protocol, coverage, and app/server metrics |
| "Capture with `-s 0` everywhere by default" | Captures secrets/PII and spikes I/O/drops | Bound filters, keep minimal snaplen, follow retention rules |
| "Disable offload so Wireshark turns green" | Risks CPU/throughput/latency regression | Document offload metadata; change only with approval |
| "Found retransmissions → raise RTO / lower MSS now" | Fails for capture artifacts and ACK loss alike | Isolate layer/cause first, plan approved rollback |
| "One red graph screenshot suffices for postmortem" | Lacks provenance, time bounds, filters, and counter-checks | Supply manifest, reproducible recipe, and confidence |

### 34.1. Unacceptable vs Properly Scoped Conclusion

**Unacceptable:**

> Wireshark highlighted 120 packets red, so the firewall dropped 120 TCP packets. Disable offloads and open the firewall to fix it.

**Properly scoped:**

> In sender-host PCAP `E-014` (09:14:20–09:14:30 UTC), Wireshark 4.x flagged 120 records across 5 TCP conversations with `tcp.analysis.retransmission`. In flow `10.20.2.15:52144→10.42.7.12:443`, `SEQ=[1001,2001)` appears twice. Because `E-014` was captured on a Pod `veth` pre-offload without reported NIC drop stats and lacks a receiver-side capture, repeated byte ranges appear **in the file**, yet this does not prove 120 wire retransmissions or a firewall drop. Next steps under approval: correlate a receiver PCAP/ACK/SACK over the same epoch, inspect kernel/NIC drop counters, and check flow-matched firewall verdicts.

Notice the difference is not cautious padding—**every sentence states strictly what the evidence supports** and specifies a falsifying next check.

## 35. Key Takeaways

**A TCP retransmission is a sender re-emitting a byte range; network packet loss is only one candidate cause; capture loss is an observability blind spot dropping records; duplicate capture records one wire frame multiple times.** Each differs in **origin, footprint, and fix**. Any PCAP lacking interface, filter, clock, offload, and drop metadata invites misdiagnosis regardless of packet count.

Whenever confronting `[TCP Retransmission]`, **isolate the connection epoch and direction → compute SEQ byte ranges and ACK/SACK/DSACK → inspect raw TCP flags and timing → treat Wireshark tags as heuristic clues → rule out capture drops, SPAN duplicates, TSO/GSO/GRO, checksum offload, and snaplen → correlate sender/receiver/TAP captures across NAT/proxies → link app/HTTP/TLS logs and counters → publish findings with explicit confidence and limits**. Often, a gap in the file supports only **"record missing from PCAP"**, not "the switch dropped traffic."

Propose interventions only once **layer and scope are proven**: scale/filter the capture pipeline for observability drops; isolate the exact hop for real data loss; examine the ACK return path for spurious retransmissions; check DB/app queues when TCP runs cleanly under app timeouts. Never mutate production MTU, TCP stack tunables, firewalls, or offloads off one red dissector label. A complete evidence packet—raw SHA-256 digests, frame IDs, SEQ/ACK timelines, counter-evidence, and a verification recipe—lets the next engineer **verify your finding without recreating a risky outage**.
