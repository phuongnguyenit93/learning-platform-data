# Cross-Checking Expert Information Conclusions Against Actual Packet Evidence

## Lesson Objectives

Within the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson focuses on a skill that determines incident investigation quality: **never treat warnings in Expert Information as root-cause conclusions; instead, use them as starting clues to inspect individual packets, individual flows, and individual capture points**.

Wireshark automatically flags notable events such as TCP retransmissions, duplicate ACKs, previous segment not captured, zero window, malformed packets, certain protocol errors, or warning messages. That feature helps investigators prioritize thousands of packets, yet most labels come from **heuristics, dissector state, packet order inside the file, and capture completeness**. A line reading "TCP Retransmission" cannot tell you which router dropped a packet; "Previous segment not captured" does not mean packets were lost on the wire; and a "Malformed" label does not prove the application sent broken packets.

After this lesson, you will be able to:

- Recognize **Expert Information** as a collection of dissector annotations, not a direct tool for identifying root cause or incident severity.
- Distinguish **Error / Warning / Note / Chat** (or version-specific severity labels) and understand that expert severity does not equate to user impact severity.
- Use the Expert Information window to **move from alert groups → packet number → conversation/stream → competing evidence**, instead of taking screenshots of summary tables alone.
- Read TCP sequence/ACK/SACK/window/flags/timing to verify retransmissions, fast retransmissions, out-of-order packets, duplicate ACKs, zero window, and missing segments.
- Separate **genuine flow faults** from **midstream captures, missing packets, duplicate packets from `-i any`, GRO/TSO/checksum offload, small snaplen, NAT, or TCP proxies**.
- Correlate DNS, ICMP/ICMPv6, TLS, HTTP/2, gRPC, and HTTP status events with actual connection state.
- Combine Wireshark, `tshark`, `tcpdump`, client/proxy/backend logs, dual-point PCAPs, and synchronized timelines.
- Write conclusions that are **well-evidenced, explicitly note unknowns, and propose falsifying tests**, rather than changing DNS, firewall, routing, TCP, or TLS settings by guesswork.

> **Core rule:** Expert Information answers "what is worth inspecting in this file?"; network investigation must answer "what actually happened on the real path, where, why, and which requests were affected?". Those are two different questions.

## 1. Opening Scenario: Do 120 Retransmissions Definitely Mean the Network Is Broken?

An application calls an API over HTTPS and occasionally times out. An engineer opens a PCAP captured on the proxy host, navigates to **Analyze → Expert Information**, and sees:

```text
Expert Information (illustrative, not fixed output)
  Warning  TCP Retransmission                120 events
  Note     TCP Dup ACK                        95 events
  Warning  TCP Previous segment not captured  18 events
  Note     TCP Out-Of-Order                    14 events
```

The investigator proposes changing routes, increasing TCP timeouts, and replacing the LB because "Wireshark reported 120 lost packets."

**There are at least four problems:**

1. The table counts **events/packet annotations**, not actual packets dropped on the wire or the loss rate of a single connection.
2. The capture may contain **many TCP streams**; 120 annotations could belong to an unrelated file-download flow, while the failing API call might have zero retransmissions.
3. Host captures can be affected by **GRO/GSO/TSO, packet duplication, dropped packets, or mid-stream starts**, causing Wireshark to mislabel wire reality.
4. Even with real retransmissions, a TCP retransmission only indicates the sender **re-sent unacknowledged or suspected-lost data**; it does not tell you whether data was lost, ACKs were lost, packets were reordered, the receiver paused, or which hop caused the issue.

**Right approach:** isolate the failing request/5-tuple/timestamp, filter the exact `tcp.stream`, inspect sequence ranges, ACK/SACK, timing, and capture loss, then correlate with receiver-side packets or logs as needed.

### 1.1. Expert Information Is a Prioritization Map, Not a Verdict

Important warnings in a file **do not mean** they relate to the symptom. Absence of warnings **does not prove** no incident occurred: packets may be missing from capture, traffic encrypted, the protocol unknown to the dissector, or requests never sent.

## 2. How Does Expert Information Work in Wireshark?

Wireshark decodes packet layers using **dissectors**. A dissector or analysis engine adds **expert items** when it detects notable conditions—such as TCP retransmissions, an invalid protocol field, mismatched sequence metadata, or a recognized error message.

Expert items are summarized in **Analyze → Expert Information** across common Wireshark versions. Menu names, groupings, icons, and severities vary by version and protocol. Clicking or selecting an item lets investigators jump to the **related frame/packet**, rather than stopping at aggregate counts.

### 2.1. Four Common Display Severities

| Expert Level | Practical Meaning | What Not to Interpret It As |
|---|---|---|
| **Error** | Dissector considers a condition severe/invalid in protocol context | Guaranteed Sev-1 incident or complete service outage |
| **Warning** | Notable or anomalous state according to analysis | Guaranteed network fault or already-identified culprit device |
| **Note** | Useful investigative information, sometimes normal protocol behavior | Mandatory configuration change required |
| **Chat** | Low-level informational protocol signal/event, depending on dissector | Unimportant packet not worth reading |

Some versions/views include a **Comment** level or different grouping. These levels are **expert annotation severities**, not organizational incident priorities. An HTTP 500 can cause huge business impact without showing an Expert Information Error; conversely, a malformed packet in an unrelated lab flow can look dramatic.

### 2.2. Group and Severity Are Two Separate Dimensions

Wireshark groups expert items into categories such as **Protocol**, **Sequence**, **Response Code**, **Checksum**, **Malformed**, or version-specific group names. Severity describes how strongly the dissector flags the event; group describes its classification.

Do not use "Warning + Checksum" to conclude a router corrupted packets. The checksum may simply not yet have been filled in by the NIC during a host outbound capture.

### 2.3. A Single Frame Can Carry Multiple Expert Items

One packet can be simultaneously labeled:

```text
Frame 314:
  [TCP Previous segment not captured]
  [TCP ACKed unseen segment]
  [Expert warning: sequence-related event]
```

This illustrates **how one frame can hold multiple annotations**, not a claim that these three labels always appear together. When exporting via `tshark -T fields`, expert fields can contain **multiple values** on one frame; never assume each output line maps to one distinct event.

### 2.4. Different Versions and Preferences Yield Different Results

Two engineers opening the same PCAP in different Wireshark versions may see different expert counts/labels because of:

- Dissector logic updates.
- Preferences for **TCP sequence analysis**, protocol reassembly, checksum validation, relative sequence numbers, or heuristic dissectors.
- Different **Decode As** rules when protocols use non-standard ports.
- Presence or absence of TLS secrets/decryption.
- A file being opened, sliced, or exported differently from the original.

Accordingly, document **Wireshark version, relevant preferences, file hash, and capture source** in your report, rather than treating expert counts as an invariant cross-tool metric.

## 3. Seven-Question Method for Every Expert Item

When inspecting a warning line, ask sequentially:

1. **Which frame?** Record `frame.number`, timestamp, IP family, source/destination IP:port, and protocol.
2. **Which flow?** Identify the 5-tuple and `tcp.stream`/conversation ID in the **current file**.
3. **Which symptom?** Does it match the exact timeframe and failing request/attempt?
4. **What preceded it?** Check earlier packets/ACK/SACK/flags, DNS queries/responses, TLS handshake, or relevant HTTP headers.
5. **What followed it?** Did the connection recover, time out, RST/FIN, return HTTP 502/504, or return 200?
6. **What is the capture quality?** Captured from flow start, right interface, any missing/duplicate packets, truncation, offload, overly narrow filter, or clock skew?
7. **What independent evidence can verify it?** Receiver capture, proxy/backend logs, counters, routing/firewall/conntrack state.

Whenever a key answer is missing, write **"suggests," "unconfirmed," "requires verification"** instead of naming a faulty device.

### 3.1. From Label to Contextual Timeline

```text
Symptom: Request req-42 timed out at 09:10:03
    |
    v
Locate flow 10.10.1.15:51500 -> 203.0.113.80:443
    |
    v
Expert item on frame 314, tcp.stream == 7
    |
    v
Inspect frames 300–330: seq/ack/window/flags/timing
    |
    v
Cross-check receiver ACKs, retransmissions, RST/FIN
    |
    v
Find matching packets in server/proxy PCAP
    |
    v
Report confidence level and next test
```

## 4. GUI Workflow: Reading Expert Information Without Losing Context

A Wireshark Desktop workflow:

1. Open the authorized PCAP and verify it matches the incident, capture point, and timezone.
2. Check **Statistics → Conversations** or **Endpoints** for flow counts, top talkers, and actual addresses.
3. Open **Analyze → Expert Information**; inspect groups, severities, counts, and protocols (menu names vary by version).
4. Pick an expert item matching the **right timestamp/5-tuple** and jump to the flagged packet.
5. Check **Packet Details**: TCP sequence/ack numbers, TCP options, expert items, IP TTL/Hop Limit, checksum state, and TLS/HTTP protocol fields.
6. Inspect neighboring frames; filter `tcp.stream == N` for TCP. **Never look only at the single highlighted frame.**
7. Switch to **Statistics → I/O Graphs**, **TCP Stream Graphs**, **Flow Graph**, or equivalents when they answer specific questions.
8. Record packet numbers, timestamps, meaning, and capture limits—never stop at a screenshot of the Expert Information summary.

### 4.1. Basic Display Filters

```text
# Expert items, usable depending on version:
_ws.expert

# Filter the stream under investigation, e.g., stream 7:
tcp.stream == 7

# Filter a frame range:
frame.number >= 300 && frame.number <= 330

# Combine stream with specific TCP expert flags:
tcp.stream == 7 && (tcp.analysis.retransmission || tcp.analysis.duplicate_ack)

# HTTP status and DNS RCODE carry protocol-specific meaning:
http.response.code >= 400
dns.flags.rcode != 0
```

These expressions are **Wireshark display filters**, not BPF capture filters for `tcpdump`. Exact availability and names of expert fields vary by version and dissector. Check the GUI field picker or `tshark -G fields` on your actual environment rather than pasting an unverified filter and treating empty output as "no errors."

### 4.2. Use Follow TCP Stream Carefully

**Follow TCP Stream** helps inspect the ordered byte stream of a connection, yet:

- It does not reveal which hop dropped packets.
- It can display HTTP payloads, cookies, tokens, or personal data if captured in plaintext.
- Undecrypted TLS payload does not turn into readable HTTP just by clicking "Follow Stream."
- With multiplexed HTTP/2, one TCP stream carries multiple HTTP/2 streams; use HTTP/2 stream IDs or request IDs to separate RPCs.
- If a capture began mid-flow or was truncated, reassembly may miss bytes even when wire communication was healthy.

Only view/share stream contents within authorized scope; when sharing reports externally, prefer sanitized timestamps, flags, and statuses.

## 5. Using `tshark` to Export Reproducible Expert Information

### 5.1. Read-Only Commands That Never Alter the PCAP

```bash
# Check analysis version.
tshark --version

# List frames with expert items using supported fields.
tshark -r incident.pcapng \
  -Y '_ws.expert' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.stream \
  -e _ws.expert.severity -e _ws.expert.group -e _ws.expert.message

# Inspect version-specific fields:
tshark -G fields | grep '_ws.expert'
```

`tshark -G fields` generates large output; on restricted environments run it only when verifying field support, or use the Wireshark GUI field reference. `_ws.expert.message`, severity, and group can repeat multiple values on a single packet—do not treat **one line = one single error** without accounting for multi-value fields.

### 5.2. Filter Suspect TCP Categories

```bash
# Print frame number, time, stream, seq/ack, and TCP labels.
tshark -r incident.pcapng \
  -Y 'tcp.analysis.retransmission || tcp.analysis.fast_retransmission || tcp.analysis.duplicate_ack' \
  -T fields \
  -e frame.number -e frame.time_epoch -e tcp.stream \
  -e ip.src -e ipv6.src -e tcp.srcport \
  -e ip.dst -e ipv6.dst -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len

# Inspect a specific stream without dumping payload contents.
tshark -r incident.pcapng \
  -Y 'tcp.stream == 7' \
  -T fields \
  -e frame.number -e frame.time_epoch \
  -e ip.src -e ip.dst -e tcp.srcport -e tcp.dstport \
  -e tcp.seq -e tcp.ack -e tcp.len \
  -e tcp.flags -e tcp.window_size
```

**Limitation:** `tcp.stream` is a dissector-assigned index **inside the current file**; it changes across files, merged PCAPs, or decode adjustments. Match flows across two PCAPs via 5-tuple, NAT mapping, TCP sequence/timing, and connection IDs rather than stream index.

### 5.3. Controlled CLI Extracts for Reporting

When sharing reports across teams, export only needed fields; avoid `tshark -V` or full "Follow Stream" dumps when payloads are unnecessary. Even a table of timestamps, frame numbers, seq/ack, `tcp.len`, and expert annotations may expose sensitive IPs and must follow policy. To mask IPs, assign **consistent aliases** in the report rather than altering the original PCAP.

## 6. Before Trusting Expert Information: Check Capture Quality

### 6.1. Did Capture Begin at Connection Start?

If a PCAP begins after TCP is already `ESTABLISHED`, Wireshark lacks full sequence and window-scaling history:

```text
On the wire:
  SYN ---- SYN,ACK ---- ACK ---- data1 ---- data2 ---- data3 ---- ACK

Mid-stream PCAP:
                              data2 ---- data3 ---- ACK
```

A packet flagged "Previous segment not captured" may simply reflect that **data1 was sent before capture started**. Do not claim data1 vanished on the network. Verify capture start time, presence of the TCP handshake, socket age, and the first packet in the stream.

### 6.2. Capture Drop Counters

`tcpdump` or `dumpcap` can drop packets when the capture buffer fills or CPU/storage falls behind a busy interface. Missing frame 102 before frame 103 leads Wireshark to flag a missing segment even when **wire delivery was normal**.

```text
Captured packets: 1200
Kernel dropped packets: 30
```

These numbers are illustrative. Capture drop counts do not necessarily equal retransmission annotations. If counters report capture loss, reduce volume, narrow filters to the target flow, use ring buffers, recapture, and verify against receiver traces.

### 6.3. Snaplen/Truncation

Captures taken with `-s 96` or `-s 128` can miss payloads or TCP options following encapsulation; frames show **captured length < original length**. Dissectors fail to rebuild messages and raise alerts about insufficient bytes.

Check **Frame → Captured length / Length on wire** and capture flags. Never confuse "truncated by capture" with "peer sent malformed short packets." Sanitized/truncated exported files can similarly lack bytes required for upper-layer dissection.

### 6.4. Multi-Interface Duplication

With `tcpdump -i any` inside a router namespace, the exact same packet can appear on ingress and egress:

```text
Capture:
  09:10:01.001  packet A on veth0 ingress
  09:10:01.001  packet A on ens192 egress
```

Wireshark sees two packets with identical sequence/payload close together; heuristics may label the second as retransmission or out-of-order. This can simply be **two observations of one forwarded packet**, not a real sender retransmit.

Separate by interface ID/metadata or capture on a single interface to verify. With NAT, 5-tuples also shift across interfaces, requiring NAT mappings.

### 6.5. Offloading and Hardware Datapaths

| Mechanism | Appearance in PCAP | Counter-Check |
|---|---|---|
| Checksum offload | Outbound TCP checksum looks invalid | Compare receiver capture and NIC state; do not assume wire corruption |
| TSO/GSO | Very large outbound segments on the host | NIC segments into standard wire frames |
| GRO/LRO | Inbound packets/segments appear coalesced | Separate host coalescing from wire traffic |
| VLAN offload | VLAN tag missing inside frame | Check interface, switch, and NIC settings |
| XDP/eBPF/DPDK/SR-IOV | Packets may bypass standard libpcap hooks | Observe the right datapath, counters, or mirror point |
| SPAN/mirror oversubscription | Monitor capture drops frames | Inspect switch mirror config and loss/drop counters |

Never disable production offloading merely to get "cleaner Expert Information": changing offload adds CPU load, reduces throughput, alters race timing, and destroys live state.

### 6.6. BPF Filters, NAT, Proxies, and Wrong Network Namespaces

A client BPF filter like `host 203.0.113.80 and tcp port 443` misses traffic going via an **HTTP proxy on port 3128**. A filter outside SNAT using private client IPs matches nothing. Host `tcpdump -i any` does not automatically see every Pod namespace. Such gaps create **false missing segments**, empty captures, or unidirectional traces.

**Bottom line:** Before trusting expert labels, verify **capture point, IP family, actual 5-tuple, ingress/egress direction, NAT/proxy boundaries, time window, and packet drops**.

## 7. Verifying TCP Retransmissions: Did It Truly Re-Send?

### 7.1. TCP Sequence Numbers Track Bytes

Each TCP direction has its own sequence space. A payload of `N` bytes normally advances the next byte's sequence by `N`; SYN and FIN each consume one sequence number too. ACKs report the **next byte expected by the receiver**, not a "packet number."

Example:

```text
Sender A                                Receiver B
  Seq=1000 Len=1000 --------------------> (bytes 1000..1999)
           <------------------- ACK=2000
  Seq=2000 Len=1000 --------------------> (bytes 2000..2999)
           <------------------- ACK=3000
```

Wireshark usually displays **relative sequence numbers** for readability; actual wire header values differ. When joining dual-point captures, switch to raw sequence values or align offsets to avoid mismatches.

### 7.2. Retransmissions Can Stem from Lost Data OR Lost ACKs

```text
Case 1: DATA lost
  A -> B seq=2000 len=1000   X
  A -> B seq=2000 len=1000   (retransmitted)
  B -> A ACK=3000

Case 2: ACK lost
  A -> B seq=2000 len=1000   (B receives)
  B -> A ACK=3000           X
  A -> B seq=2000 len=1000  (A sees no ACK, retransmits)
  B -> A ACK=3000
```

In both cases, the sender-side capture shows data retransmitted. **Sender captures alone cannot tell whether the original data reached the receiver or the return ACK was dropped.** Receiver/return-path captures and socket logs distinguish them.

### 7.3. Wireshark Labels to Understand

| Common Label | What Wireshark Looks For | Further Verification Needed |
|---|---|---|
| **TCP Retransmission** | A sequence range appears re-sent | Is original packet in capture? What do receiver ACK/SACK show? |
| **TCP Fast Retransmission** | Rapid re-send following duplicate ACK/SACK signals per heuristics | Sender congestion algorithm, timing, reordering, data loss vs. ACK loss? |
| **TCP Spurious Retransmission** | Re-sent range analysis suggests was likely already ACKed | Exact ACK timeline? Missing capture or reordered packets? |
| **TCP Out-Of-Order** | Segment arrives outside expected sequence progression | True ECMP/reordering or multi-interface capture/truncated history? |
| **TCP Dup ACK** | Repeated ACK in matching context | Which byte is receiver waiting for? Do SACK blocks list later segments? |
| **TCP Previous segment not captured** | Missing sequence range in capture history at observation point | Mid-stream start, drop, filter, alternate path, or wire loss? |
| **TCP ACKed unseen segment** | ACK confirms bytes unseen in capture | Data took another path/capture loss, or late-start capture? |

Label names and classifications vary by version and whether TCP analysis is enabled. They describe only **inferences from the visible packet set**.

### 7.4. Sequence Range Verification Check

Consider a TCP stream:

```text
Frame 100  A -> B Seq=1000 Len=1000
Frame 101  B -> A ACK=2000
Frame 102  A -> B Seq=2000 Len=1000
Frame 110  A -> B Seq=2000 Len=1000  [TCP Retransmission]
Frame 111  B -> A ACK=3000
```

You can safely state:

- A **sent bytes 2000..2999 a second time** in the capture if frames 102 and 110 are genuinely distinct packets from A at the same vantage point.
- B (or the capture direction) later sent ACK=3000.
- **Insufficient to claim** frame 102 dropped on the wire, because ACKs could be delayed/lost, packets reordered, or records missed.

To locate where a segment dropped, capture across hops: A egress, B ingress, and intermediate firewall/LB if needed. Match TTL, TCP timestamps/options, and clock offsets.

### 7.5. When Can You Claim "Verified Packet Loss"?

Stronger evidence looks like:

```text
A egress:   Frame seq=2000 len=1000 left A
FW ingress: Frame seq=2000 len=1000 reached firewall
FW egress:  Absent from qualified capture
B ingress:  Original packet absent; only retransmission arrives
FW log:     Policy drop matching 5-tuple/seq/timestamp
```

With a valid FW egress capture and a drop log matching the exact packet/flow, you have solid grounds to blame that hop. Never write "firewall dropped packets" from a lone Expert Information row.

## 8. Duplicate ACK and SACK: Read the Right Direction

### 8.1. Duplicate ACK Is Not "Wasted Redundant ACKs"

TCP uses cumulative ACKs: `ACK=2000` means the receiver expects byte 2000 next in that data direction. If byte 2000 has not arrived yet while 3000..3999 and 4000..4999 arrive, the receiver sends repeated ACKs for 2000 along with **SACK blocks** if negotiated.

```text
A -> B: seq=1000 len=1000   B receives, ACK=2000
A -> B: seq=2000 len=1000   X
A -> B: seq=3000 len=1000   B receives out-of-order
B -> A: ACK=2000 + SACK 3000..4000
A -> B: seq=4000 len=1000   B receives out-of-order
B -> A: ACK=2000 + SACK 3000..5000
```

Looking only at duplicate ACK counts without checking **ACK number, direction, SACK ranges, and data direction** can falsely blame the receiver. Duplicate ACKs often signal **the receiver got data past a sequence hole**; loss or reordering may sit on the reverse data path.

### 8.2. How to Inspect in Wireshark

- Filter one `tcp.stream`.
- Inspect **ACK Number** and **SACK TCP options** (if present).
- Identify the missing sequence range and the original packet that should have carried it.
- Compare timing between duplicate ACKs and retransmission/fast retransmission.
- Distinguish original vs. retransmitted packet from **the same sender**.
- Check capture loss and offloads before calling it network reordering.

**Never blame a burst of Duplicate ACKs on packet loss along the ACK path**; it usually reflects missing data in the opposite direction.

### 8.3. SACK Does Not Prove the Sender Received the ACK

A receiver can emit ACK/SACK while the sender never gets it because the ACK dropped in flight. Capturing ACK/SACK near the receiver only proves **the receiver generated/sent** it there; proving sender receipt requires a sender-side capture or TCP stack telemetry.

## 9. Out-of-Order and Previous Segment Not Captured

### 9.1. Out-of-Order Can Be Real Network Behavior

When multipath latency varies or NIC/CPU queues drain unevenly, segments arrive at the receiver out of order. TCP handles moderate reordering natively; **a handful of out-of-order packets do not automatically break an application**.

To evaluate:

1. Check sending order by sequence/timestamp.
2. Compare ordering on **sender-side capture** vs. **receiver-side capture**.
3. If sender emitted in order while receiver saw reversed order, reordering occurred between those two points.
4. Check ECMP, link aggregation, NIC queues, proxy/load balancing, and capture timestamps.
5. Check whether receiver sent SACK, sender retransmitted, and latency/throughput suffered.

With only a router `-i any` capture, packets can appear duplicated/reordered across interfaces—insufficient proof of wire reordering.

### 9.2. What Does "Previous segment not captured" Mean?

Example:

```text
Frame 200: Seq=1000 Len=1000
Frame 201: Seq=3000 Len=1000  [Previous segment not captured]
```

Wireshark lacks bytes 2000..2999 **in the capture history available at analysis time**. Possibilities include:

- Segment 2000..2999 **dropped on the network path** prior to the capture point.
- It crossed the wire yet **capture dropped it** due to buffer limits, filters, or hook placement.
- Capture **started mid-connection** or only a subset file was opened.
- Offloads, virtual switches, or multi-interface hooks altered segment visibility.
- Dissector misidentified protocol/flow, or sequence tracking was thrown off by a reset/port reuse.

Thus the label means **"not in the capture,"** not **"definitely lost on the network."**

### 9.3. What Does "ACKed unseen segment" Mean?

When Wireshark sees `ACK=4000` without observing all preceding bytes up to 4000 in the data direction, the receiver likely received data that this capture point **missed**. Treat it as a prompt to verify **capture completeness and asymmetric paths** before blaming wire loss.

**Good cross-check:** Capture at both sender and receiver to verify where original data went and which path ACKs took; if traversing a TCP/L7 proxy, split streams because the proxy starts a brand-new sequence space.

## 10. Zero Window, Window Full, and Zero Window Probe

### 10.1. What Is the TCP Receive Window?

The receiver advertises a **receive window** telling the sender how much socket buffer space remains in the TCP stream. When the receiver drains data too slowly or experiences buffer pressure, the advertised window shrinks—potentially down to 0.

```text
Sender A                                 Receiver B
   | --- data --------------------------> |
   | <---------------- ACK window=4096 -- |
   | --- data --------------------------> |
   | <---------------- ACK window=0 ----- |  B pauses receiving
   |           [zero window probes]       |
   | <------------ window update -------- |
   | --- data resumes ------------------> |
```

### 10.2. Read the Direction of Zero Window Correctly

A frame **sent by B** advertising window=0 means **B is advertising B's receive window** to A—not that "A cannot receive." Investigate:

- Is the application on B reading from the socket quickly enough?
- CPU, memory, queue depth, GC pauses, or backpressure on B?
- Application-level throttling on that flow?
- How long did zero window last, and do window updates/probes appear?
- Did Wireshark capture the TCP handshake to apply **window scaling** accurately?

**Zero window can be normal flow control.** A brief event during a large bulk transfer is not inherently an incident, whereas prolonged stalls overlapping request deadlines merit investigation.

### 10.3. "TCP Window Full" Is a Heuristic

Wireshark flags **TCP Window Full** when the sender appears to have filled the advertised receive window per the tool's observation. That alone does not prove receiver buffer exhaustion or a sender TCP bug. Inspect sequence/ACK, scaled window (was SYN option seen?), bytes in flight, and duration. Mid-stream captures miss window-scale negotiation and distort calculations.

### 10.4. Separating Zero Window from Packet Loss

| Situation | Signals | Investigation Focus |
|---|---|---|
| **Zero window** | Receiver advertises window=0, probes/updates follow | Receiver app speed, backpressure, socket buffers |
| **Network packet loss** | Missing ACK/data, retransmissions, SACK, not necessarily window=0 | Network hops and dual-point captures |
| **Congestion** | Rising RTT, retransmissions, queueing, lower throughput | Sender congestion control, queues, link load |
| **Slow application** | Healthy TCP, long response delay, no new data | Backend logs, downstream dependencies, request handling |

Never bump firewall timeouts simply because Expert Information says "Window Full," and never lump every zero-window stall under "slow network."

## 11. Checksum Errors and Malformed Packets: Don't Fix Infrastructure Over Bad Decoding

### 11.1. "Bad" TCP Checksums on Host Egress

With **checksum offloading**, captures taken before the NIC inserts the final wire checksum show placeholder values. Wireshark flags an incorrect checksum while the peer receives data and ACKs normally.

```text
Host sender TCP stack
     |
     | packet copied to capture (checksum incomplete)
     v
   Wireshark: [Bad checksum]
     |
     v
NIC offload computes wire checksum
     |
     v
Peer receives and ACKs normally
```

If receiver captures show valid checksums and communication succeeds, **bad checksums on sender outbound captures point to offloading**. Do not replace cables or NICs based on this warning.

### 11.2. When Checksum Errors Merit Investigation

If checksums fail **at the receiving end off the wire**, accompanied by dropped packets or rising hardware error counters, inspect:

- NIC/switch/interface error counters, offloads, and capture point.
- Whether tunnels, encapsulation, or virtual switches affect visibility.
- Wireshark's checksum validation preferences.
- Whether captures are truncated, malformed, or missing headers.
- Whether the error reproduces on independent capture points for the same flow.

Other diagnostics like `ethtool -S` or interface counters help when authorized, though isolated counters rarely pinpoint root cause alone.

### 11.3. "Malformed Packet" Has Many Causes

Dissectors raise malformed errors when bytes do not match expected structure. Common causes:

- BPF/snaplen truncated the payload.
- Protocol runs on a **custom port**, causing Wireshark to invoke the wrong dissector.
- Mid-stream packet missing prior reassembly context.
- Protocol extension or proprietary encoding unsupported by that Wireshark build.
- Corrupt/truncated capture file or a genuinely damaged wire frame.
- Malicious input or buggy device emitting invalid frames.

How to check:

1. Check **Frame caplen vs. wire length** and raw bytes within authorized limits.
2. Verify ports, TLS/h2c/proxy/tunnels, and **Decode As** settings.
3. Inspect `tcp.stream`, neighboring frames, and reassembly status.
4. Cross-check peer captures or another Wireshark version.
5. Conclude wire-level malformation only after ruling out capture and dissector artifacts.

**Never** assume every "Malformed" is an attack, nor dismiss every malformed warning as "Wireshark bug"—prove it either way.

## 12. Expert Information for DNS: RCODE and Transaction Must Match

### 12.1. Tie Every DNS Error to Its Exact Query and Response

DNS carries transaction ID, QNAME, QTYPE (A/AAAA, etc.), transport, and target resolver. Suppose:

```text
Query:    api.example.com. A, ID=0x1234, UDP to resolver 10.20.0.53
Response: api.example.com. A, ID=0x1234, RCODE=SERVFAIL
```

You can state the resolver returned **SERVFAIL for that query** (if packets match properly); you still cannot claim the authoritative server is down or all clients fail everywhere. Check the client resolver chain, upstream DNS logs, and timing.

### 12.2. Common RCODEs

| RCODE | General Meaning | Next Check |
|---|---|---|
| **NOERROR (0)** | No basic DNS error; answer section can still be empty | QTYPE/QNAME, answer count, NODATA, CNAME |
| **SERVFAIL (2)** | Resolver could not complete query processing | Upstream health, DNSSEC, timeout, policy, recursion |
| **NXDOMAIN (3)** | Queried name does not exist per response | Search suffix, typo, split DNS, negative cache, expected name |
| **REFUSED (5)** | Server refused to process query | Resolver ACL, view/policy, source subnet |

**NXDOMAIN is not automatically an outage**: applications routinely probe non-existent names or resolver search suffixes generate extra queries. **NOERROR with zero answers** also does not mean "got an IP." Inspect QTYPE, Answer/Authority sections, and context.

### 12.3. DNS Timeout vs. DNS Error Response

- **Response with RCODE=SERVFAIL:** a DNS response packet arrived carrying an error code.
- **No response in PCAP:** resolver never replied, reply took another path, capture missed it, app canceled, or DNS traffic was encrypted.
- **TCP DNS retransmission:** transport issue on DNS-over-TCP, not automatically an authoritative server bug.
- **DoH/DoT:** DNS contents are TLS-encrypted; TCP/TLS Expert Information does not directly reveal QNAME/RCODE.

An Expert "DNS response error" entry is a clue; root cause lives in the query chain and resolver logs.

## 13. ICMP, ICMPv6, and PMTUD: Error Messages Are Not Always Firewall Blocks

### 13.1. Read Type/Code and the Quoted Original Packet

ICMP errors carry the beginning of the **triggering packet** so the sender can match it to a flow. ICMP Destination Unreachable can come from a router or endpoint; ICMPv6 Packet Too Big drives Path MTU Discovery.

Example:

```text
IPv6 Client -> Server: TCP/TLS data packet
Intermediate router: lower link MTU
Router -> Client: ICMPv6 Packet Too Big (type 2), with MTU and quoted packet
Client: adjusts packetization if received and processed
```

If a firewall blocks ICMPv6 PTB, a **PMTUD black hole** results: small TCP SYN/ACKs succeed while large TLS certificate/data packets retransmit endlessly. TCP retransmission expert items will not name PMTUD by themselves; check ICMPv6 type 2, packet sizes, route/tunnel MTU, and dual-point captures.

### 13.2. Some ICMP Errors Are Legitimate Control Feedback

- TTL/Hop Limit Exceeded routinely appears during traceroute.
- Port Unreachable occurs when UDP hits an unlistened port.
- Packet Too Big / Fragmentation Needed is vital path-MTU control signaling.
- Administratively Prohibited reflects a policy route/firewall rejection in context.

Do not treat every ICMP error as a fault—and conversely, **never block all ICMP/ICMPv6** just to quiet Expert Information. Evaluate type/code and actual flow impact.

### 13.3. Display Filters

```text
icmp
icmpv6
icmpv6.type == 2
tcp.analysis.retransmission
```

Capturing solely with `host <backend> and icmp` misses ICMP emitted by intermediate routers whose source IP differs from the backend. Capture authorized ICMP/ICMPv6 **by time window and interface** rather than filtering only to expected router IPs.

## 14. TLS: Expert Items Do Not Replace Certificate Validation Telemetry

### 14.1. TLS Stages to Separate

```text
DNS resolution
     |
TCP SYN / SYN,ACK / ACK
     |
TLS ClientHello / ServerHello
     |
Certificate/trust/hostname validation (depends on TLS version, client)
     |
TLS Finished / application data
     |
HTTP response / gRPC trailers
```

If the client fails TCP connect, an unrelated TLS warning elsewhere in the file does not explain that request. If TCP succeeds yet TLS hits an alert/handshake failure, inspect **SNI, ALPN, certificate chain, mTLS, protocol versions/ciphers, and timing**.

### 14.2. TLS Alerts: Know Observation Limits

TLS 1.2 may expose cleartext Alert records on the wire depending on stage; in **TLS 1.3**, post-initial messages and alerts are **encrypted** and often look like application_data without keys. Wireshark will not reveal the inner reason inside an encrypted alert.

Diagnosing certificate verification failures usually requires **client error messages, trust-store config, and TLS endpoint logs**, not just Expert Information. An `unexpected EOF` or TCP RST during handshake can also originate from a proxy, LB, server, firewall, or middlebox.

### 14.3. Cross-Checking with `openssl`/`curl`

```bash
# Test TLS with accurate hostname/SNI against an authorized endpoint.
openssl s_client -connect api.example.com:443 \
  -servername api.example.com \
  -verify_hostname api.example.com \
  -verify_return_error -brief < /dev/null

# Inspect TCP/TLS/HTTP stages and HTTP status from the client side.
curl -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

When multiple IPs exist or bypassing DNS for a specific backend, use `curl --resolve` to **preserve Host/SNI**. Never switch to a literal IP URL and mistake an SNI failure for a network outage; never use `-k`/`--insecure` as a production workaround.

### 14.4. Encrypted TLS Packets Do Not Mean No HTTP Occurred

Without decryption secrets, Wireshark cannot dissect HTTP bodies/statuses inside TLS application data. "No HTTP 200 in the PCAP" **never proves the server sent no HTTP reply**. Use client/proxy/backend access logs or authorized endpoint-decrypted traces, without illicitly extracting TLS secrets.

## 15. HTTP, HTTP/2, and gRPC: Correlate Status with the Right Connection and Stream

### 15.1. Proxy HTTP 502/504 Is a Real Response, Not a Client-Side TCP SYN Error

When a client receives HTTP 502 or 504, the downstream path successfully delivered an **HTTP response from a gateway/proxy**. Inspect the **proxy→backend** leg:

```text
Client --- TCP/TLS A ---> Reverse proxy --- TCP/TLS B ---> Backend
                 |                        |
                 | HTTP 502/504           | upstream reset/timeout?
                 v                        v
       Downstream got response    need capture/logs on leg B
```

A "TCP Retransmission" expert item on TCP A does not prove upstream B dropped packets. If the proxy terminates TLS and opens a new TCP B connection, `tcp.stream` and TCP sequence numbers are **disjoint** across the two legs.

### 15.2. HTTP/2 `RST_STREAM` vs. TCP `RST`

- **TCP RST** tears down the entire TCP connection, affecting every HTTP/2 stream riding on it.
- **HTTP/2 RST_STREAM** aborts one specific HTTP/2 stream while the TCP connection keeps serving sibling streams.
- **HTTP/2 GOAWAY** signals graceful connection draining / rejecting new streams; not automatically a network fault.
- **HTTP/2 PING** checks connection liveness, not backend business API health.

HTTP/2 flags/frame types have version-dependent filters such as `http2.type == 3` for RST_STREAM and `http2.type == 7` for GOAWAY. To know which call failed, inspect HTTP/2 **stream IDs** and matching logs instead of counting connection-wide TCP retransmissions.

### 15.3. gRPC Status Normally Lives in Trailers

In native gRPC over HTTP/2:

```text
HTTP/2 HEADERS:
  :status = 200

HTTP/2 DATA:
  (message bytes...)

HTTP/2 trailers:
  grpc-status = 14  # UNAVAILABLE, illustrative
```

HTTP/2 `:status=200` **does not prove RPC success**; the client checks final `grpc-status` or detects premature stream termination before trailers. A stream reset can surface as UNAVAILABLE/INTERNAL depending on context. Read client/proxy/backend logs and gRPC deadlines rather than guessing from Expert items.

### 15.4. Retries Can Mask Transport Failures

A proxy or client may retry after an upstream TCP reset and ultimately return HTTP 200. Expert Information shows the RST/retransmission from attempt #1, while dashboards report only 200 from attempt #2. Track **request ID, attempt ID, upstream address, retry policy, and business outcome**.

Never blindly retry side-effecting POST/gRPC methods because a TCP timeout **does not guarantee the backend failed to process/commit**. Check idempotency keys and business traces.

## 16. QUIC/HTTP/3: Do Not Apply TCP Labels to UDP

HTTP/3 runs over QUIC/UDP, commonly UDP/443. A PCAP filtered to `tcp port 443` misses HTTP/3 completely and generates zero TCP expert items even while traffic flows.

```text
Browser -- QUIC / UDP 443 --> Edge
          |
          +-- Packet Number spaces / ACK frames
          +-- Connection IDs / migration
          +-- Stream-level and connection-level errors
```

QUIC uses **different** packet numbering, ACKs, and loss detection from TCP, with most contents encrypted. Never equate "no TCP retransmissions" with "no QUIC packet loss." Check the QUIC dissector, handshakes, connection IDs, logs/qlog (when available and authorized), UDP path behavior, firewall UDP idle timeouts, and HTTP/2 fallback state.

If a user reports HTTP/3 timeouts while `curl --http1.1` succeeds, those tests use different transports. Always verify the actual flow's protocol.

## 17. Dual-Point Cross-Checking: Moving from Expert Heuristics to Path Proof

### 17.1. Observation Point Diagram

```mermaid
flowchart LR
    C["Client<br/>PCAP C"] -->|"TCP flow A"| F["Firewall/NAT<br/>PCAP FI, FO"]
    F -->|"Tuple may change"| P["Proxy/LB<br/>PCAP downstream/upstream"]
    P -->|"TCP flow B if proxy terminates"| S["Backend<br/>PCAP S"]
```

Not every environment gives access to every hop. Across NAT, **the same flow** changes IP/port; across a TCP proxy, **two independent flows** exist. Pick measurement points suited to the question—full payloads everywhere are rarely needed.

### 17.2. Four Questions When Comparing Packets Across Boundaries

1. **Same actual flow?** Verify original/translated tuples, TCP seq, protocol, and request/connection IDs.
2. **Synchronized captures?** Check timezone, NTP/PTP offset, timestamp precision, and clock skew.
3. **Same packet view?** Inner vs. outer VPN, pre/post NAT, offloads, checksums, VLAN tags.
4. **Capture completeness?** `tcpdump/dumpcap` drop counters, filters, snaplen, and start/end windows.

### 17.3. Example Stronger Than Expert Information

```text
Exact flow A: 10.10.1.15:51500 -> 203.0.113.80:443 TCP

09:10:00.000 C egress   SYN seq=100
09:10:00.002 FI ingress SYN seq=100
09:10:00.003 FW log     DROP same tuple/rule
09:10:00.004 FO egress  SYN absent, capture filter/clock verified
09:10:01.000 C egress   SYN retransmission
09:10:03.000 Client     connect timeout
```

Defensible conclusion: strong evidence that SYN was blocked inside the firewall under the logged rule, assuming all measurement points lie on the true routed path. The client's "TCP Retransmission" Expert entry is **only one piece of evidence**.

### 17.4. Example Disproving Wire Packet Loss

```text
Expert: Previous segment not captured, frame 212

Sender PCAP:       frame seq=2000 len=1000 present
Receiver PCAP:     seq=2000 len=1000 also present
Mid-path PCAP:     frame missing while capture drop counters rose
```

Conclusion: the missing segment sits in the **mid-point capture record**, leaving zero proof of network loss. Never touch routes or firewalls to "fix" a capture artifact.

### 17.5. Limits of Dual-File Comparisons

SNAT changes source IP/port; TLS-terminating proxies replace TCP seq/ack; ESP/VXLAN hide inner packets; QUIC migration shifts 5-tuples while preserving Connection IDs. Establish **mapping and matching layer** before comparing.

## 18. Case Study A — Post-Idle Retransmissions: Wire Loss or Expired Conntrack State?

**Symptom:** The first request after 70 seconds idle on a proxy→backend HTTP/1.1 keep-alive connection hits 504; an immediate retry on a new connection succeeds.

**Expert Information:** Multiple TCP retransmissions on `tcp.stream == 12`, zero backend responses in the proxy capture.

**Hypotheses:**

- Stateful firewall/NAT expired flow state after 60 s and **silently dropped** traffic on the stale connection.
- Backend sent FIN that the proxy had not drained yet, causing a reuse race.
- Wire packet loss unrelated to idle duration.
- Proxy capture missed returning ACKs due to filter or capture drops.
- Backend received the request yet stalled/overloaded.

**Verification:**

1. Capture the TCP stream from before the first request, across the idle gap, through the failing request.
2. Check the **original SYN**, last packet pre-idle, and any FIN/RST during idle.
3. Verify whether the post-idle request reused the **same TCP sequence space** or opened a fresh SYN.
4. Capture both proxy egress and backend ingress; inspect conntrack/LB session logs.
5. Compare with a fresh connection to the same backend/path as control.
6. Never blindly retry non-idempotent writes.

**Defensible conclusion:** "Proxy retransmitted data on an existing TCP connection, backend capture did not observe packets post-idle, and firewall logs show matching 5-tuple session expiry" once verified—**never** conclude that solely from "Wireshark flagged retransmissions."

## 19. Case Study B — Mass Duplicate ACKs With Zero User Impact

**Symptom:** Wireshark flags 300 duplicate ACKs in a 10-minute PCAP; an operator worries the link is degraded. HTTP p95 latency and retry rates remain normal.

**Investigation:**

- Group expert items by `tcp.stream` and timestamp.
- 280 events belong to one large bulk TCP transfer unrelated to the monitored API.
- Sequence progression shows minor out-of-order arrivals promptly SACKed/ACKed; transfer finishes at target throughput.
- The capture came from a switch SPAN with mirror-drop indicators; sender/receiver show no matching loss.

**Conclusion:** Either mild bulk-flow reordering or mirror artifact; zero evidence of API impact. Aggregate Expert warning counts never replace **affected-flow isolation and user-impact correlation**.

**Takeaway:** Do not tune routers or firewalls solely to reduce PCAP warning counts when symptoms do not correlate.

## 20. Case Study C — "Malformed" Triggered by Wrong Port/Protocol Decoding

**Symptom:** Wireshark flags malformed HTTP packets on TCP port 8080. Backend config shows the service runs **h2c (HTTP/2 cleartext)** on that port.

**Checks:**

1. Confirm application protocol and TLS termination boundaries from configuration/owners.
2. Inspect raw bytes and stream history for a valid HTTP/2 connection preface/frames.
3. Check Wireshark **Decode As** and TCP desegmentation preferences.
4. Capture from connection start with sufficient snaplen rather than truncated extracts.
5. Cross-check backend/client logs and an authorized test request.

**Conclusion:** If decoding as HTTP/2 eliminates the HTTP/1.1 malformed warnings, the issue was **dissector assumption**, not broken backend framing. Conversely, if raw framing remains invalid after proper decoding, investigate a protocol bug.

**What not to do:** Ignore malformed errors unchecked, or upgrade the backend due to a wrong dissector.

## 21. Case Study D — Zero Window at the Receiver, Not a Firewall Fault

**Symptom:** A gRPC streaming response slows down; backend-side Wireshark shows repeated ZeroWindow events emitted by the client with window=0.

**Analysis:**

- On **client → backend** packets advertising window=0, the client is signaling it cannot accept more data right now.
- Inspect socket receive buffers, client consumption speed, GC pauses, and application backpressure.
- Check window updates, zero-window probes, TCP retransmissions, and gRPC stream deadlines.
- Correlate client and server metrics. Saturated client CPU or stalled stream reads strongly outperform "firewall drop."

**Calibrated conclusion:** "Client repeatedly advertised receive window=0 coinciding with latency; inspect client read path and buffers"—never jump to "congested network" just because Expert Information raises a Warning.

## 22. Case Study E — Outbound Checksum Warnings Yet Healthy Peer

**Symptom:** A Linux server PCAP reports many "Bad TCP checksum" outbound warnings. Clients receive HTTP 200 and ACK cleanly.

**Cross-checks:**

- Authorized `ethtool -k` shows TX checksum offload enabled.
- Peer capture or switch mirror confirms valid wire checksums.
- Interface/NIC error counters stay flat.
- TCP latency and retransmissions look normal.

**Conclusion:** Consistent with checksum offloading at the capture point, no wire-corruption evidence. Do not disable production offload just to clear Expert flags; document the capture limitation.

## 23. Case Study F — Edge TLS Alert Where Backend HTTP Logs Zero Requests

**Symptom:** Clients hit TLS handshake failures over IPv6 while IPv4 on the same hostname returns HTTP 200. Expert Information shows a TLS alert or protocol event on the IPv6 flow.

**Method:**

1. Pin A vs. AAAA endpoints using `curl -4/-6 --resolve` while keeping Host/SNI intact.
2. Inspect IPv6 SYN/SYN-ACK, TLS ClientHello, ServerHello, ALPN, and certificate verification.
3. Read client error logs and edge TLS logs; compare mTLS, SNI/cert chains, and policies across IPv4 and IPv6 LB frontends.
4. If TLS fails to complete, backend HTTP logs **having zero entries is expected**.
5. Under TLS 1.3 encrypted alerts, Wireshark may hide the alert reason; do not invent one from silence.

**Conclusion:** Failure lies at the IPv6 frontend TLS stage when TCP succeeds and client+edge confirm TLS handshake failure. Never blame "backend HTTP 500" when traffic never reached HTTP.

## 24. Case Study G — HTTP/2 `RST_STREAM` Mistaken for a TCP Reset

**Symptom:** One RPC inside an HTTP/2 connection fails; Wireshark flags a protocol event and a responder states "the TCP connection reset."

**Cross-check:**

```text
TCP connection A remains ESTABLISHED
HTTP/2 stream 3: HEADERS -> DATA -> RST_STREAM
HTTP/2 stream 5: HEADERS -> DATA -> trailers complete
TCP FIN/RST: absent when stream 3 failed
```

**Conclusion:** The event is **`RST_STREAM` on stream 3**, not a connection-wide TCP RST. Investigate gRPC deadlines/cancellations, proxy stream reset reasons, backend logs, and status/trailers; do not change TCP routing without drop evidence.

### 24.1. Shared Takeaway Across All Cases

In every scenario, expert annotations play **their intended starting role** when leading you to the right technical questions and packets. Errors happen when investigators **jump straight from alert label to root cause**, skipping flow isolation, capture artifacts, endpoint telemetry, and protocol layers.

## 25. 12-Step Diagnostic Runbook

### Step 1 — Pin Down User Symptoms

Record client/process/namespace, hostname/IP, protocol, timestamp, exact error string, request/attempt ID, failure rate, and blast radius. Reject vague inputs like "flaky network."

### Step 2 — Verify Source Files and Capture Scope

Where was it captured, which interface, pre/post NAT, proxy downstream vs. upstream, IPv4/IPv6, TCP/QUIC? Note timezone, tool version, snaplen, filters, dropped packets, and hashes as required.

### Step 3 — Isolate Relevant Flows Only

Use DNS/socket/proxy logs to identify **remote IP, source port, upstream address, and stream**. Across thousands of flows in a PCAP, never treat aggregate Expert Information counts as belonging to one service.

### Step 4 — Review and Group Expert Information

List expert items by severity/group, protocol, time, and stream. Focus on items matching affected flows; log out-of-scope items separately rather than folding them into the cause.

### Step 5 — Jump to Flagged Frames and Neighbors

Inspect the highlighted frame, surrounding packets, seq/ack/window/options, flags, and payload lengths. Never conclude from the Info column alone.

### Step 6 — Audit Capture Artifacts

Did capture start before connection setup? Any dropped packets, multi-interface duplicates, snaplen truncation, wrong dissector, offload/encapsulation, or asymmetric routing?

### Step 7 — Build a Layer-by-Layer Timeline

DNS → route/neighbor → TCP SYN/SYN-ACK/ACK → TLS → HTTP/gRPC → backend reply. Across proxies, build **separate timelines per TCP leg**.

### Step 8 — Check ACK/SACK/Window Directions

For retransmissions/duplicate ACKs, verify byte ranges, sender, receiver, ACK direction, SACK ranges, and timing. For zero window, confirm **who advertised window=0**.

### Step 9 — Add an Independent Vantage Point

To pinpoint packet loss, capture at the receiver or both sides of the firewall, preserving flow/time and NAT mapping. Avoid multi-tenant full-payload captures when TCP flags suffice.

### Step 10 — Correlate Application and Policy Logs

Check client errors, proxy upstream status/retries, backend request traces, firewall decisions, conntrack state, and LB health; confirm exact request/attempt correlation rather than matching hostnames alone.

### Step 11 — State Conclusions by Confidence Level

Separate **Observed**, **Inferred**, and **Unknown**; define at least one test that could falsify your hypothesis, and never assign a culprit purely from an Expert warning.

### Step 12 — Verify After Controlled Changes

Once the system owner approves a fix, re-measure **packet path, statuses, latency, retries, error rates, and side effects**. Persistent Expert warnings on unrelated flows after symptoms vanish do not mean the fix failed.

## 26. Evidence-Backed Report Template

Hypothetical example; addresses and timestamps are for training:

```text
Incident              : WS-EXPERT-DEMO-009
Symptom               : GET /health occasional timeouts after idle
Time window           : 2026-12-08 09:10–09:20 ICT (+07:00)
Source/process        : Client app orders 10.10.1.15:51500
Destination           : 203.0.113.80:443 TCP/HTTPS
Actual path           : Client -> FW-A -> proxy -> backend
Capture               : Proxy upstream eth1, single interface, full TCP headers
File hash             : Unrecorded; attach real SHA256 upon handoff
Wireshark version     : Record exact analyst tool version
Capture quality       : Started pre-request; kernel drops=0 per tool
Expert events         : TCP Retransmission frames 314, 322
Selected tcp.stream   : 7 (valid inside this file only)
Packet evidence       : Seq=2000 Len=1000 re-sent after 1.0s
ACK/SACK              : No ACK observed for that range in proxy capture
Opposite-side PCAP    : Not yet collected
FW/session logs       : Not yet provided
Application outcome   : Client received HTTP 504 from gateway
Observed              : Proxy re-sent an already-transmitted segment on upstream TCP flow
Inferred              : Data or return ACK likely lost on upstream path
Unknown               : Whether first segment reached backend; which hop dropped it
Next discriminating   : Synchronized proxy egress and backend ingress captures,
                        plus FW conntrack/session state for matching tuple
Not justified         : Insufficient evidence to change routes, MTU, or firewall rules
Data handling         : Share minimized metadata only, no raw tokens
```

### 26.1. Three Defensible Statement Tiers

| Tier | Example | Requirement |
|---|---|---|
| **Direct observation** | "In PCAP A, the same sequence range was sent twice by the sender." | Same stream/source confirmed, not capture duplication |
| **Supported inference** | "Either data or return ACK was likely lost prior to the sender." | Timing, ACK/SACK, and cross-checks align; limits stated |
| **Root-cause conclusion** | "FW-A dropped TCP segments for this flow per policy X." | Ingress/egress packets, matching rule/tuple/time log, valid capture placement |

Never jump from Tier 1 to Tier 3 merely on an "Error" severity tag.

## 27. Common Pitfalls When Using Expert Information

- **"Warning = root cause."** Warnings are dissector annotations needing packet and context verification.
- **"Error = Sev-1 incident."** Expert severity differs from business priority.
- **"120 retransmissions = 120 packets lost on the wire."** Can be repeated sends of one segment, unrelated flows, or capture artifacts.
- **"Previous segment not captured = network loss."** Can be mid-stream start, wrong BPF filter, or capture buffer drops.
- **"ACKed unseen segment = receiver faking sequences."** Likely capture missed outbound data packets.
- **"Dup ACK proves the ACK direction is losing packets."** Likely receiver waiting on missing data in the reverse direction.
- **"Out-of-order always means a broken router."** Can be multi-queue, ECMP, `-i any` artifacts, or benign reordering.
- **"Zero window means the server stopped accepting data."** Check who sent window=0—client or server.
- **"Window Full means a broken receiver."** It is a flow-control heuristic that can be normal operation.
- **"Bad checksum on outbound PCAP = faulty NIC on wire."** Checksum offloading is the classic culprit.
- **"Malformed means attack or truly corrupted wire packet."** Can be wrong protocol decode, partial capture, or snaplen truncation.
- **"No DNS response means the resolver ignored it."** Could be wrong interface, DoH/DoT, or asymmetric return path.
- **"DNS NXDOMAIN is always an outage."** Can be valid non-existence or search-suffix probing.
- **"ICMPv6 Packet Too Big is an error to block."** PTB is essential for Path MTU Discovery.
- **"TLS alert reveals which certificate field failed."** TLS 1.3 alerts can be encrypted; client logs hold specifics.
- **"No HTTP in TLS PCAP means the backend never replied."** Encryption hides HTTP payload from Wireshark.
- **"HTTP 200 headers mean the gRPC call succeeded."** Inspect `grpc-status` trailers and stream completion.
- **"HTTP/2 RST_STREAM equals TCP RST."** A stream reset leaves the underlying TCP connection intact.
- **"No TCP warnings means QUIC is healthy."** QUIC/UDP has separate analysis and loss semantics.
- **"`tcp.stream == 7` is the same across every PCAP."** Stream indices are strictly local to one file.
- **"Capturing proxy frontend tells you backend packet loss."** Proxies create separate upstream TCP connections and sequence spaces.
- **"Different pre-/post-NAT IPs cannot be correlated."** Use NAT mappings, port/timing, and packet context.
- **"One PCAP proves which hop dropped packets."** Isolating hops normally requires captures at both ends or device drop logs.
- **"Raise timeouts whenever you see retransmissions."** Timeouts are symptoms; arbitrary tuning masks root cause.
- **"Freely share Follow TCP Stream dumps."** They can leak tokens, cookies, bodies, and customer PII.
- **"Expert counts changed across Wireshark versions, so the network changed."** Dissectors and preferences alter counts.

## 28. Self-Assessment Exercises

### Exercise 1 — Counting Retransmissions

Expert Information reports 50 TCP Retransmission events in a file with 500 TCP conversations. Can you conclude `api.example.com` lost 50 packets?

**Answer:** No. Isolate the affected flow by request/timestamp/IP/port and inspect its stream and sequence ranges. Those 50 events may belong to other flows, multiple retries of one segment, or capture artifacts.

### Exercise 2 — Missing Segment

Frame 200 has Seq=1000 Len=1000; frame 201 has Seq=3000 Len=1000 flagged "Previous segment not captured." What is guaranteed?

**Answer:** Bytes 2000..2999 have not appeared in the capture history up to that point per the dissector. Wire loss is unproven; capture drop, late start, or incomplete reassembly could cause it.

### Exercise 3 — Retransmission Due to Lost ACK

Sender sends seq=2000 len=1000, receiver receives it and emits ACK=3000, which drops before reaching the sender. Sender retransmits. What can Expert Information flag?

**Answer:** TCP Retransmission on the sender capture. The alert cannot automatically distinguish data loss from ACK loss; check receiver captures and the return path.

### Exercise 4 — Which Direction Does Duplicate ACK Indicate?

Receiver sends multiple ACK=2000 frames with SACK 3000..5000. Which direction's bytes 2000..2999 need checking?

**Answer:** **Data sender → ACK receiver**; the receiver awaits bytes starting at 2000 while already buffering later data. Duplicate ACKs do not prove congestion on the ACK-sending direction.

### Exercise 5 — Whose Zero Window Is It?

Server capture shows **client → server** packets advertising window=0. Which host is announcing insufficient receive capacity?

**Answer:** The client, because the advertised window in client-sent packets represents the client's receive window. Inspect client socket reads, application backpressure, window updates, and timeline rather than blaming the firewall.

### Exercise 6 — Checksum Warning on Host Capture

Server host capture reports Bad TCP checksum outbound, yet client capture shows valid checksums and HTTP 200 succeeds. Primary hypothesis?

**Answer:** TX checksum offloading on the sender host. Verify NIC offload settings, capture point, and counters; do not claim wire corruption.

### Exercise 7 — Expert Information Shows Error "Malformed"

A PCAP truncated with `-s 96` contains VXLAN-encapsulated HTTP/2; the dissector reports Malformed Packet. Can you claim the app sent invalid frames?

**Answer:** No. Snaplen truncation drops inner headers/payload, or wrong decoding/missing reassembly causes it. Check captured length, decode rules, right interface, and take full captures in an authorized environment.

### Exercise 8 — ICMPv6 Packet Too Big

An IPv6 client finishes TCP handshake cleanly, then stalls on a large TLS handshake across a tunnel. The capture shows ICMPv6 Packet Too Big returning to the client. Next action?

**Answer:** Investigate Path MTU Discovery, packet sizes/tunnel overhead, whether PTB reached the sender, and whether the sender lowered segment size—never treat PTB as an error to block. Compare dual-end captures and retransmissions.

### Exercise 9 — TLS 1.3 Alert

Client reports a TLS handshake error while Wireshark decodes no cleartext TLS alert. Can you conclude no alert was sent?

**Answer:** No. TLS 1.3 encrypts alerts past initial handshake; undecrypted PCAPs hide the reason. Check client/edge TLS logs, SNI/ALPN/certificate details, and exact TCP/TLS progress.

### Exercise 10 — HTTP/2 Stream Reset

One HTTP/2 connection carries streams 3 and 5. Stream 3 hits `RST_STREAM`, while stream 5 finishes cleanly. Was the entire TCP connection reset?

**Answer:** No. `RST_STREAM` terminates a single HTTP/2 stream; TCP stays open for sibling streams. Check HTTP/2 stream ID, error code, and logs rather than confusing it with TCP RST.

### Exercise 11 — gRPC Returns HTTP 200

HTTP/2 headers have `:status=200`, and trailers carry `grpc-status=14`. Did the RPC succeed?

**Answer:** No; `grpc-status=14` is UNAVAILABLE. Distinguish HTTP transport headers from final gRPC status and inspect downstream/upstream causes.

### Exercise 12 — Alerts Outside the Symptom Window

An API timed out at 09:10, yet most PCAP retransmissions come from an 08:50 file download. What takes priority?

**Answer:** The exact flow/attempt matching the 09:10 failing API's timestamp and 5-tuple—even if it shows one or zero expert items. Off-window noise never proves the API failure cause.

### Exercise 13 — Single-Router Capture

A router capture sees an inbound SYN yet no egress packet. Did the router definitely drop it via policy?

**Answer:** Not yet. Verify routing, post-NAT tuple translation, actual egress interface, capture loss, offloads, local termination, and policy logs/counters. Without a matching drop log, do not declare root cause.

### Exercise 14 — Dual-Side PCAPs Across a TCP Proxy

Client→proxy is `tcp.stream == 2` and proxy→backend is `tcp.stream == 4`. Can you match packets directly across both sides using TCP sequence numbers?

**Answer:** No, because a TCP proxy establishes two separate connections with independent sequence spaces. Correlate via request/trace IDs, proxy connection/upstream logs, and timestamps.

### Exercise 15 — Mid-Stream Capture

Capture began after TCP handshake completion, and Wireshark warns of ACKed unseen segments and window anomalies. How should confidence be rated?

**Answer:** Lower confidence for conclusions relying on sequence history or window scaling. Recapture from connection start when permitted, check capture start/drops, correlate endpoint logs, and never claim wire loss solely from annotations.

### Exercise 16 — `tcpdump -i any` Duplicates

A router Linux `-i any` capture shows the same TCP packet on veth ingress and NIC egress, flagged by Wireshark as a retransmission. Is it definitely a wire retransmission?

**Answer:** Possible, yet unsubstantiated; both frames can simply be one forwarded packet observed twice. Inspect interface metadata or capture on a single interface, comparing timestamps/seq/ACK.

### Exercise 17 — DNS RCODE

A DNS reply returns `RCODE=NXDOMAIN` for `missing.example.com`, while `api.example.com` resolves A/AAAA normally. Is DNS broken for the API?

**Answer:** No evidence of that. The QNAMEs differ; NXDOMAIN may be valid or a search-suffix probe. Match exact query/response ID, QNAME, QTYPE, resolver, and time to the API call.

### Exercise 18 — Timeout Despite Potential Backend Commit

Client gets HTTP 504 from the proxy; Expert Information flags upstream retransmissions. Is it safe to retry a POST order-creation call assuming "the packet was lost"?

**Answer:** No. HTTP 504 and retransmissions do not prove the backend failed to receive or commit the request. Check backend request/transaction IDs, idempotency guarantees, and attempt logs first.

---

**Conclusion:** Whenever Wireshark Expert Information flags anomalies, follow the disciplined sequence: **symptom → affected flow → expert event → flagged frame and neighbors → sequence/ACK/window/protocol semantics → capture-artifact checks → dual-point and log correlation → confidence-graded conclusion**. Labels like "Retransmission," "Duplicate ACK," "Malformed," or "Error" are **investigative leads**; they never replace proof of where packets actually traveled, TCP/TLS/HTTP/gRPC state, and business outcome. High-quality network troubleshooting means **verifying first rather than guessing configuration changes**.
