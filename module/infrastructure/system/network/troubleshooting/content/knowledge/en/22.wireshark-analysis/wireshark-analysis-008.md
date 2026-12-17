# Identifying Gaps from Late-Start Captures or Incomplete Packet Collection

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **late-start capture**, **packet capture loss**, **truncated/overwritten files**, and **actual on-path packet loss**; identify which points have hard evidence and which are only hypotheses.
- Use Wireshark to determine the **first/last packet**, capture timestamps, protocols, interface, and TCP stream without jumping to wrong conclusions when SYN/SYN-ACK/FIN are absent.
- Read `Previous segment not captured`, `ACKed unseen segment`, `TCP retransmission`, `Out-of-Order`, and **sequence/acknowledgment numbers** in proper context, while recognizing Wireshark's heuristic limits.
- Use `Statistics → Capture File Properties`, `Statistics → I/O Graphs`, `Statistics → Conversations`, `Analyze → Expert Information`, `Follow TCP Stream`, and `Time-Sequence Graph` to locate missing-data windows.
- Check `frame.time_epoch`, `frame.time_delta`, `frame.len`, `frame.cap_len`, capture filters, snaplen, ring files, and dropped-packet statistics before blaming the network.
- Correlate captures across **client, proxy/firewall, and server**, linking pre-/post-NAT 5-tuples and application timestamps to tell apart packets never sent, never reaching the measurement point, dropped by the capture pipeline, or dropped between two hops.
- Write an incident report clearly separating **observed / hypothesis / not proven**, confidence bounds, follow-up measurements, and evidence preservation.

This lesson belongs to the **Wireshark Analysis** chapter of the **NETWORK_TROUBLESHOOTING** module. The module trains a systematic process—identifying symptoms, blast radius, and inspecting DNS, IP, routing, TCP, TLS, and HTTP via measurement tools, packet analysis, and logs rather than guessing configuration changes. Especially when a capture has "holes," the first question is not "which router dropped packets?" but **"did the tool actually record this data in the right place, at the right time, and under complete conditions?"**

> **Illustrative scope:** Hostnames like `api.example.test` and IPs in `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` are documentation examples, not live Internet targets to test. Only capture/read authorized PCAPs, protect user data, and never modify production configurations without evidence, an owner, and a rollback plan.

## 1. "Gaps" Mean Many Different Things

### 1.1. Not Seeing a Packet Does Not Mean the Packet Never Existed

A pcap/pcapng file is **a conditional recording at a single observation point**, not a network-wide omniscient log. Distinguish carefully:

| Gap Type | Symptom | True Meaning | Proves a Network Fault? |
| --- | --- | --- | --- |
| **Late-start capture** | First packet is already TCP ACK/data; no SYN/SYN-ACK | Capture began after the connection was established | **No.** Handshake could have happened earlier. |
| **Capture packet loss** | Some sequences/data are missing yet returning ACKs still appear; drop counters may rise | Packets may have crossed the interface without being saved due to buffer/I/O/hook/filter | **Not automatically.** Check collection health. |
| **Capture filter excluded packets** | BPF kept only outbound direction, dropped ICMP, or missed post-NAT source | Packets did not match the storage criteria | **No.** This is a measurement design limit. |
| **Wrong capture point** | Client capture shows no upstream request from proxy | Upstream request is a separate flow on a different interface | **No.** Measure the right hop. |
| **File truncated/overwritten** | Missing start/end time ranges, missing files in a ring buffer | Data existed or was never completely flushed to the current file | **No.** First and foremost an evidence limitation. |
| **Snaplen truncated packets** | `frame.cap_len < frame.len` | Record exists but full packet bytes were not saved | **No.** Does not mean packets were truncated on the wire. |
| **Legitimate idle silence** | I/O Graph has 0-packet seconds | Session may be idle or app stopped sending | **No.** Zero traffic can be completely normal. |
| **On-path packet loss** | Packet recorded leaving point A never arrives at point B, backed by tight cross-checks | Possible drop between the two points | **Reasonable basis**, still requires ruling out wrong interface, clock skew, and capture drops at B. |

**The diagnostic challenge is classifying the gap type before assigning root cause.**

### 1.2. Three Questions Corresponding to Three Layers of Evidence

1. **Timing:** Was the capture running when the error occurred, and did it cover connection setup?
2. **Completeness:** While running, could packets of this flow have been filtered out, dropped, truncated, or overwritten by a ring buffer?
3. **Network path:** After verifying 1 and 2, is there multi-point evidence showing packets truly disappeared between hops?

Example:

~~~text
Application:
10:18:42 — HTTPS request req-728 timed out.

Client capture:
10:19:10 — first packet of the file.

Conclusion:
Capture started AFTER the error. Not seeing RST/ICMP at 10:18
does not prove they did not exist.
~~~

If the capture only started at 10:19:10, there is **no way to reconstruct 10:18:42 packets from that file alone**. You need earlier logs or another capture that was active at the right time.

## 2. Understand Observation Points, Files, and Scope

### 2.1. One End-to-End Path Has Multiple Flows and Capture Points

~~~text
Client            VPN/Firewall          Ingress/Proxy           Backend
  |                    |                     |                    |
  |---- TCP/TLS A ---->|-------------------->|                    |
  |                    |                     |---- TCP/TLS B ---->|
  |                    |                     |                    |
  C1                   C2                    C3                   C4
~~~

- **C1:** packets the client actually sends/receives on the selected interface.
- **C2:** may see pre-/post-NAT IPs/ports, or outer tunnel headers instead of inner packets.
- **C3:** the proxy may open a brand-new connection to the backend using a different source address.
- **C4:** packets arriving at the backend's interface/namespace.

If C1 only sees TLS A, not seeing the SYN of TLS B **is expected**, not capture loss or a proxy failing to forward upstream. Check proxy access/error logs for the upstream address and capture at C3/C4.

### 2.2. Host Captures Do Not Always Match the Wire

Operating systems often use:

- **TSO/GSO:** TCP/IP segmentation deferred to the NIC; host captures see large logical packets.
- **GRO/LRO:** receives multiple packets and coalesces them; one host record does not represent individual wire frames.
- **Checksum offload:** host TX captures may flag checksums as "incorrect" even though wire packets are valid.
- **Linux `any` interface:** uses cooked capture across multiple interfaces/hooks; link types, representation, and packet duplication vary by platform.
- **SPAN/mirror port:** may mirror only one direction, suffer oversubscription, sampling, or drop packets when aggregate traffic exceeds capacity.
- **Containers/overlays:** packets on veth, tunnel, and physical NIC carry different IP/tunnel headers.

Thus a gap in capture C2 cannot be called a network drop if **you do not know whether C2 sits before or after offload/NAT and captures both directions**.

### 2.3. 5-Tuple and Context

One TCP flow at an observation point:

~~~text
Source:      10.20.8.17:52144
Destination: 203.0.113.20:443
Protocol:    TCP
IP family:   IPv4
Interface:   ens160
Time window: 2026-12-08T10:18:00+07:00 to 10:20:00+07:00
~~~

The same logical request can traverse SNAT, DNAT, LBs, and proxies, generating a **new 5-tuple**. In multi-point PCAP analysis, document the actual tuple at each point instead of mechanically searching a backend capture for the original client IP.

## 3. Check File Quality Before Analyzing TCP

### 3.1. Open Capture Information

In Wireshark, open the file and inspect standard views such as:

- **`Statistics → Capture File Properties`:** file type, packet count, first/last timestamps, capture duration, interface details, and dropped-packet stats **if supplied by the file/tool**.
- **`Statistics → Conversations`** and **`Statistics → Endpoints`:** IPs/ports/protocols present in the file, verifying you captured the right flow.
- **`Statistics → I/O Graphs`:** visualizes packet/byte density over time.
- **`Analyze → Expert Information`:** summarizes protocol/heuristic signals detected by dissectors—**not a root-cause verdict**.

Menu names and fields vary by Wireshark version and OS; look for the equivalent features in your running build.

### 3.2. Fundamental Fields

| Wireshark Field | Meaning | Avoiding False Inferences |
| --- | --- | --- |
| `frame.number` | Record/packet sequence displayed in the opened file | Skipped frame numbers under a **display filter** do not prove capture loss. |
| `frame.time_epoch` | Packet epoch timestamp for log correlation | Subject to clock accuracy and capture timestamping precision. |
| `frame.time_relative` | Elapsed time from the capture's reference first packet | Not automatically the TCP connection start time. |
| `frame.time_delta` | Gap from the preceding packet in capture order | Can be large due to legitimate idle periods; does not prove lost packets. |
| `frame.time_delta_displayed` | Gap from the **previously displayed packet** under the filter | Changes whenever the display filter changes. |
| `frame.len` | Original recorded frame length | Not strictly TCP payload; includes link-layer headers. |
| `frame.cap_len` | Bytes actually written to the capture record | Smaller than `frame.len` means the packet record was truncated at capture time. |
| `tcp.stream` | TCP conversation index assigned by the dissector within the file | Local capture index; not a system-wide application ID. |
| `tcp.seq` / `tcp.ack` | TCP sequence/ack numbers (often shown as relative numbering) | Reference sequence base and TCP payload length; do not guess gaps carelessly. |
| `tcp.len` | Bytes of TCP data in the segment | ACK-only has `Len=0`; does not mean no packet existed. |
| `tcp.nxtseq` | Expected sequence value following the segment | Combine with `tcp.seq`, SYN/FIN, and data to find unobserved ranges. |

`tcp.seq` in Wireshark is commonly displayed as **relative sequence numbers** when enabled. If a capture starts mid-connection, the relative base may be anchored at the first observed packet rather than the handshake's real ISN. **Never compare relative sequence numbers across two separate files** as if they shared the same origin; use raw sequence numbers or align via TCP headers/handshakes when needed.

### 3.3. Distinguishing Missing Bytes from Missing Packets

Suppose a file contains:

~~~text
Frame length:    1514 bytes
Captured length: 128 bytes
~~~

There is a **packet record**, but only the first 128 bytes were saved. This is **snaplen truncation**, not a wire packet shrunk to 128 bytes. It can starve dissectors of inner TCP headers, DNS payloads, QUIC/TLS fields, or ICMP quoted packets.

If the file has no record at all for packet B, that is a different issue: packet B may have **never reached the capture point**, been filtered, dropped during collection, or fallen outside the file's timeframe. Never cite `frame.cap_len < frame.len` to claim packets were lost on the network.

## 4. Detecting Late-Start Captures

### 4.1. Key Indicator: Missing Handshake

A normal TCP connection begins with:

~~~text
Client                                     Server
  |---------- SYN ----------------------->|
  |<--------- SYN, ACK -------------------|
  |---------- ACK ----------------------->|
  |---------- Data ---------------------->|
  |<--------- ACK / Response ------------|
~~~

If the file begins with ACK/data for a connection and no SYN:

~~~text
Capture file starts at 10:20:00

Frame 1  10:20:00.021  Client -> Server  TCP ACK, Len=0
Frame 2  10:20:00.080  Server -> Client  TCP ACK/PSH, Len=800
Frame 3  10:20:00.083  Client -> Server  TCP ACK, Len=0
~~~

The connection may have been **established before 10:20:00**. However, SYN could also have been excluded by a capture filter, missed if capture saw only one direction initially, or dropped during capture. Absence of SYN **is an indicator**, not standalone proof of late-start.

### 4.2. Verification Steps

1. Check the file's first packet timestamp against the **actual capture launch time**, capture process logs, and incident timestamp.
2. Filter the relevant TCP flow by IP/port or `tcp.stream`.
3. Search for SYN and SYN-ACK across **all potentially relevant ring files**, not just the currently open file.
4. Check proxy/server logs: when was the socket accepted/connected? Is there a connection-established entry before the PCAP began?
5. Verify BPF filters, snaplen, interface, and dropped-packet statistics: SYN could have been filtered or dropped rather than merely pre-dating the capture.
6. Phrase conclusions with calibrated certainty: "PCAP started mid-connection; handshake not captured," rather than "handshake never happened."

Wireshark sometimes flags **`Previous segment not captured`** or **`ACKed unseen segment`** near the opening packets of a midstream TCP capture. This is **consistent with late-start** and does not prove network packet loss.

### 4.3. What Wireshark Lacks Without the Handshake

Without SYN/SYN-ACK:

- You cannot reliably read the handshake's **MSS option, Window Scale, or SACK Permitted** from that file.
- Relative sequence calculation and certain TCP analyses lack full context.
- You cannot tell when the socket was created or whether the source port was reused without prior history.
- If the TLS handshake also predated capture, protocol negotiation and certificates may be absent; TLS application data remains encrypted.
- For HTTP/2, missing the beginning of the connection and the HPACK dynamic table state can make decoding some HEADERS difficult or incomplete, even with valid decryption keys.

**Do not "fill in" an assumed handshake in your report just because the flow later works.** To observe a fresh handshake, run an authorized test opening a new connection, start capture beforehand, or retrieve earlier ring files.

### 4.4. A Single File's Stats Do Not Cover All Time

A capture ring has files:

~~~text
cap_001.pcapng: 10:00:00 - 10:05:00
cap_002.pcapng: 10:05:00 - 10:10:00
cap_003.pcapng: 10:10:00 - 10:15:00
cap_004.pcapng: 10:15:00 - 10:20:00
~~~

If you open only `cap_004`, a connection created at 10:11 looks midstream. Check `cap_003` or earlier files. If the ring already overwrote the 10:11 file, that is **missing history due to retention**, not necessarily the capture tool dropping packets mid-write.

## 5. Reading TCP Sequence and ACK to Locate Unobserved Ranges

### 5.1. TCP Sequence Numbers Count Bytes, Not Packets

For TCP data, the sequence number indicates the position of the first byte in the byte stream. A 200-byte segment at `Seq=1000` gives expected next sequence `NextSeq=1200` (ignoring SYN/FIN in this example). If the next observed segment starts at `Seq=1400`, an unobserved sequence gap exists:

~~~text
Client -> Server direction:

Observed:
  Seq=1000, TCP Len=200  -> bytes 1000..1199

Next observed packet:
  Seq=1400, TCP Len=100  -> bytes 1400..1499

Unseen in capture:
  bytes 1200..1399 (200 bytes)
~~~

Check the **entire capture**, not just frames remaining after a display filter. Those 200 bytes could have been:

- Sent over the wire yet dropped at the capture point.
- Saved in an adjacent ring file.
- Routed over another interface/path.
- Sent yet dropped on the network.
- Recorded later in the capture as **out-of-order arrival**, e.g., `Seq=1200` arriving late.

Wireshark itself raises `Previous segment not captured` upon seeing a sequence gap, yet its logic relies solely on **packets it actually read**—it is not a probe on every link.

### 5.2. ACKs Narrow Down Hypotheses

Suppose the server returns `ACK=1500` after you only observed `Seq=1000` and `Seq=1400`. Under TCP's cumulative ACK semantics, the server is announcing contiguous receipt **up to byte 1500 (exclusive)** on that stream. This suggests bytes 1200..1399 **reached the receiver**, even though no record sits in the capture under inspection.

Be careful:

- Verify ACK/SEQ belong to the **exact direction, TCP stream, and TCP sequence space**.
- TCP ACKs may be decoded relatively; never compare displayed values casually against another file.
- Captures may miss one direction, a middlebox may terminate/proxy TCP, or offload may alter host records relative to the wire.
- An ACK proves the peer of the **observed connection** acknowledged those bytes, not that packet shapes/sizes at C1 matched expectations.
- SACK reports **non-contiguous** received ranges, not cumulative acknowledgment of all prior data; inspect separately.

When an ACK is recorded for unseen data, Wireshark often reports **`ACKed unseen segment`**. A sound phrasing is: **"The TCP peer acknowledged bytes absent from this capture,"** not "the server confirmed a network packet drop."

### 5.3. SYN and FIN Also Consume Sequence Space

When calculating `NextSeq`, remember:

- TCP SYN consumes one sequence number position.
- TCP FIN consumes one sequence number position.
- ACK-only segments carry no data and normally do not advance sequence numbers the way data/SYN/FIN do.
- TCP options lengthen the header but **do not increase TCP data length**.

Manual gap math that ignores SYN/FIN easily drifts by 1 byte. Use `tcp.nxtseq` and verify raw sequence/flags when cross-checking.

### 5.4. Out-of-Order Does Not Equal Missing Segment

Compare two situations:

~~~text
Case A — Delayed arrival, yet present in file:
  Seq=1000 Len=200
  Seq=1400 Len=100
  Seq=1200 Len=200  (appears later)

Case B — Absent from file:
  Seq=1000 Len=200
  Seq=1400 Len=100
  Seq=1200 not found across all relevant files
~~~

In Case A, a temporary gap may reflect out-of-order arrival, capture hook behavior, or multipath routing. In Case B, you can only conclude **the record is missing from the evidence set**, which alone cannot separate network loss from capture loss. Wireshark uses heuristics for `Out-of-Order` and `Previous segment not captured`; always read the overall sequence/time progression rather than trusting a single label.

## 6. Commonly Misinterpreted Wireshark Alerts

### 6.1. Useful Display Filters

~~~text
tcp.analysis.lost_segment
tcp.analysis.ack_lost_segment
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.spurious_retransmission
tcp.analysis.out_of_order
tcp.flags.reset == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
~~~

Corresponding indicators:

| Wireshark Signal | What It Can Indicate | What Must Not Be Inferred |
| --- | --- | --- |
| **Previous segment not captured** (`tcp.analysis.lost_segment`) | Sequence gap relative to bytes observed so far | Does not prove a router or host kernel dropped the packet. |
| **ACKed unseen segment** (`tcp.analysis.ack_lost_segment`) | ACK acknowledges bytes not observed in the stream capture | Does not prove the receiver missed the data; usually the opposite. |
| **TCP retransmission** | Wireshark detected re-sent payload/SYN by heuristic | Does not determine cause: network loss, delayed ACK, capture artifact, or reordering. |
| **Fast retransmission** | Retransmission pattern matching ACK/SACK heuristics | Does not pinpoint the exact drop location. |
| **Spurious retransmission** | Retransmission appearing redundant because peer seems to have received the bytes | Not automatically an application error. |
| **Out-of-Order** | Sequence arrived out of expected order per analysis threshold | Does not mean the packet was permanently lost. |
| **TCP RST** | A TCP reset was observed | Does not prove the backend process generated RST; a middlebox may emit it. |

Field names and detection logic vary by version, TCP preferences, and reassembly settings. These are **diagnostic tool hints**, not router ground-truth logs.

### 6.2. Proper Procedure for a Flagged Frame

1. Click the packet and expand the **TCP section** to view `Seq`, `Next Seq`, `Ack`, `Len`, and analysis flags.
2. Right-click and choose **Follow → TCP Stream** to isolate the right conversation, or filter `tcp.stream == N`.
3. Inspect packets **before and after** in the same direction, not merely the black/red Expert Info highlight.
4. Search for the purportedly missing sequence across **every ring file and all relevant interfaces**.
5. Inspect ACK/SACK in the opposite direction, TCP timestamps if present, and time gaps.
6. Verify capture metadata, BPF, snaplen, and drop stats, especially near file boundaries.
7. Draw a conclusion about **data completeness** before diagnosing the network path.

A display filter showing only `tcp.analysis.retransmission` **hides** normal packets in between, making gaps look artificially huge. Always clear filters when checking ordering.

## 7. Detecting Time Gaps in I/O Graphs

### 7.1. Check the Timeline Before Packet-by-Packet Inspection

In Wireshark, **`Statistics → I/O Graphs`** plots packets/bytes over time intervals with custom filters. For example, a TCP flow shows:

~~~text
10:18:00  many packets
10:18:01  many packets
10:18:02  0 packets
10:18:03  0 packets
10:18:04  many packets
~~~

Two seconds with zero packets in a single graph **are insufficient to conclude** the capture dropped data:

- The application may simply be idle.
- The graph filter may only count one packet subset.
- This file might not cover that interval due to a ring file boundary.
- The capture process may have paused or restarted.
- Packets may have switched to another interface.
- The network itself may have experienced an outage.

To improve confidence, compare **total packet graphs**, **flow packets**, **TCP ACK/RST**, **ICMP**, and **application logs** over the exact same time window.

### 7.2. `frame.time_delta` vs. `frame.time_delta_displayed`

Suppose the actual file holds:

~~~text
Frame 100: 10:18:00 TCP data flow A
Frame 101: 10:18:01 DNS packet flow B
Frame 102: 10:18:02 ICMP packet flow C
Frame 103: 10:18:03 TCP data flow A
~~~

If a filter displays only flow A, frames 101 and 102 are hidden. In the filtered view, the gap between 100 and 103 reads 3 seconds. Yet the file **has no 3-second global capture gap**, because packets B/C were recorded continuously.

`frame.time_delta` reflects the elapsed time from the immediately preceding frame in capture order, whereas `frame.time_delta_displayed` reflects elapsed time from the **previously displayed** frame. Never use frame-number jumps or filtered time deltas to claim packets were dropped.

### 7.3. Even Real File Gaps Have Multiple Explanations

Suppose a file ends a burst at 10:18:00 and the next packet arrives at 10:22:00. If the capture tool ran continuously and expected background traffic exists on the host, investigate:

- Did the capture process restart or pause?
- Did the filter retain only rare traffic?
- Was there an interface/route/VPN change?
- Did a kernel capture drop or driver reset occur?
- Was the file merged from separate time segments?
- Did the source genuinely send zero matching packets for 4 minutes?

**A time gap alone cannot locate a network drop without those cross-checks.**

## 8. Rotating Files, Late Starts, and Overwritten Data

### 8.1. Inspect Every File from the Same Session

Ring captures typically span multiple files:

~~~text
incident_0001.pcapng
incident_0002.pcapng
incident_0003.pcapng
incident_0004.pcapng
~~~

After wrap-around overwrites, the lowest numeric suffix **is not guaranteed to be the oldest file by timestamp**. Any single file opened in isolation can look like a midstream TCP capture. Therefore:

1. Inventory **all available files** in the authorized session.
2. Extract **actual first-packet / last-packet timestamps** for each file.
3. Establish chronological order and identify **overlaps/gaps**.
4. Check whether the file containing SYN appears earlier in the sequence.
5. Determine whether the ring overwrote the pre-incident window.
6. Preserve originals and perform merges or derived analysis strictly on **copies**.

### 8.2. Helpful Command-Line Tools

With the Wireshark CLI suite:

~~~bash
capinfos /secure/captures/incident_0003.pcapng
~~~

Depending on version, `capinfos` reports format, packet count, file size, first/last timestamps, duration, and interface metadata when present in pcapng.

To inspect the first ten packets of an authorized file:

~~~bash
tshark -r /secure/captures/incident_0003.pcapng \
  -c 10 \
  -T fields -e frame.number -e frame.time_epoch \
  -e ip.src -e ip.dst -e ipv6.src -e ipv6.dst
~~~

These commands are read-only and leave evidence untouched. If an older parser rejects a pcapng file or reports corruption, check tool versions and file integrity rather than renaming extensions to "fix" it.

### 8.3. Ring Overwrite Is Not Capture Loss

For example, a ring holds 8 × 50 MB files. Normally it retains about 40 minutes; during a retry storm, traffic quadruples and retention shrinks to ~10 minutes. An incident occurred at 10:18, the responder checks at 10:40, and the oldest surviving file starts at 10:30.

**Conclusion:** 10:18 history is missing due to **retention/overwrite**, not proof of kernel capture drops at 10:18. Document the unrecoverable ring gap, rely on other logs, and improve early preservation mechanisms.

### 8.4. When Merging Files to View the Whole Flow

`mergecap` can chronologically merge capture files within tool-supported limits. However:

- Never overwrite original files.
- Verify interface metadata, link types, and timestamps after merging.
- Watch for overlaps, duplicate records, or multiple interfaces recording the same packet across hooks.
- If source clocks across files are skewed, merged ordering can be wrong.
- Never treat a merged file as continuous if input files had unrecorded gaps.

When unsure, **inspect each file with a timestamp table** and trace the timeline manually—it is safer.

## 9. Capture Filters, Display Filters, and Wrong Direction

### 9.1. Narrow BPF Filters Strip Necessary Context

Suppose a capture ran with:

~~~bash
sudo tcpdump -i ens160 -nn -s 256 -w /secure/captures/https.pcap \
  'src host 10.20.8.17 and dst port 443'
~~~

This filter captures **client → server** traffic while discarding most **server → client** packets. Seeing outbound data without incoming ACKs in Wireshark **never justifies concluding the server failed to ACK**.

To capture both directions for an endpoint:

~~~text
host 203.0.113.20 and tcp port 443
~~~

When investigating PMTU, include relevant router ICMP/ICMPv6, e.g.:

~~~text
(host 203.0.113.20 and tcp port 443) or icmp or icmp6
~~~

This example filter captures all ICMP on the interface, which can be overly broad on busy hosts. Balance diagnostic necessity against privacy and overhead. `tcpdump`/`dumpcap` BPF capture filters **differ** from Wireshark display filters; packets excluded by BPF **cannot be brought back** by later changing the display filter.

### 9.2. IP Family Mismatch

A dual-stack client can receive AAAA and pick IPv6 while you filter for IPv4 `host 203.0.113.20`. Seeing "no requests" matches the filter yet **does not prove the application sent nothing**.

Record:

- Which DNS A/AAAA result was chosen **at request time**, not just a fresh lookup now.
- Actual remote IP/port from socket/app/proxy logs.
- Whether transport is TCP/IPv4, TCP/IPv6, or QUIC/UDP.
- Selected interface/namespace/VRF/VPN.
- With an HTTP proxy, distinguish the client → proxy flow from proxy → origin.

### 9.3. Fragmentation and Encapsulation

Under IPv4 fragmentation, trailing fragments lack TCP/UDP ports, so a port-based BPF filter drops them. Under GRE/VXLAN/IPsec, an outer interface sees only the outer protocol while inner TCP/443 rides inside the tunnel. Choose filters, interfaces, and snaplen matching the right layer when troubleshooting those paths.

**Never conclude "packets were dropped" if the capture design itself did not permit recording them.**

## 10. Dropped Packet Statistics and Snaplen

### 10.1. Collection Drops Differ from Network Packet Loss

`tcpdump` typically prints summary counts upon exit:

~~~text
NNN packets captured
MMM packets received by filter
KKK packets dropped by kernel
~~~

Exact counting semantics vary by OS/libpcap backend; `dropped by kernel` measures loss **inside the capture pipeline on that host**, not network-wide loss across the link. Even `0 dropped` can still miss packets due to:

- NIC drops before the capture hook.
- Mirror/SPAN failing to forward every packet.
- Capturing on the wrong interface.
- Capture filter exclusions.
- Ring overwrite of history.
- Capture tool started late.

Classic PCAP generally lacks full internal kernel-drop metadata. PCAPNG can store **Interface Statistics Blocks** or dropped counts if the recorder writes them; **do not assume** every pcapng file carries accurate counters. Check the collector's stdout/stderr logs, driver/NIC telemetry, and timestamps.

### 10.2. Detecting Snaplen Truncation

In Wireshark, expand `Frame`:

~~~text
Frame Length:     1514 bytes
Capture Length:    128 bytes
~~~

The packet record exists, yet payload past byte 128 was discarded **during capture**. For instance, `-s 128` captures IPv4/TCP headers while cutting off TLS records or inner headers encapsulated past GRE/VXLAN. Never claim an application sent short packets simply because Wireshark cannot dissect the truncated payload.

To filter records where captured length differs from original frame length, use your Wireshark version's comparison filter, e.g.:

~~~text
frame.cap_len < frame.len
~~~

If a parser lacks field-to-field comparison, inspect **Frame details** per packet or packet-length statistics. This represents **missing saved bytes**, not a TCP sequence gap.

### 10.3. Corrupt or Unflushed Files

The last file in a run may remain unflushed if the process was forcefully killed. Signs include:

- Tool reports a truncated/corrupt capture file.
- Packet count or last timestamp mismatches capture logs.
- Only header or incomplete pcapng blocks exist.
- Capture daemon restarted, disk filled up, or I/O error occurred.

Never modify or overwrite original files to make Wireshark open them. Preserve raw bytes, hash closed files, edit only copies if repair is required, and log every action. **Never repair a file and present it as the untouched original.**

## 11. Step-by-Step Wireshark GUI Workflow

### Step 1 — Clear Display Filters and Identify File Scope

Open a valid original or working copy, clear the display filter, and inspect `Capture File Properties`. Record first/last time, packet count, interfaces, file type, dropped statistics (if present), and snaplen if supplied by tool/metadata.

### Step 2 — Confirm Source and Destination

Use `Statistics → Conversations` and `Endpoints` to select actual protocol/port/IP values. Cross-reference request/app logs. If the flow is absent, check IP family, proxies, NAT, interface, and capture timeframe before stating "no request occurred."

### Step 3 — Inspect Stream Start

Apply filter:

~~~text
tcp.stream == 7
~~~

Number 7 is illustrative; use the actual `tcp.stream` in your file. Look for SYN/SYN-ACK/ACK, the stream's first packet, sequence numbers, and timestamps. If the first packet is ACK/data, determine whether the connection predated capture or the handshake sits in an earlier ring file.

### Step 4 — Review TCP Warnings

~~~text
tcp.stream == 7 &&
(tcp.analysis.lost_segment ||
 tcp.analysis.ack_lost_segment ||
 tcp.analysis.retransmission ||
 tcp.analysis.out_of_order)
~~~

Inspect both directions and surrounding packets near any flagged frame. Never look at a filtered list and assume hidden frames are lost packets.

### Step 5 — Check the Timeline

Open `Statistics → I/O Graphs` to examine packet/byte density around the error window. Compare overall traffic against the investigated flow. Switch Time Display Format to an appropriate reference (UTC/epoch or clearly noted local time), and distinguish `frame.time_delta` from `frame.time_delta_displayed`.

### Step 6 — Follow Stream and Time-Sequence Graph

Use `Follow → TCP Stream` to verify which stream payload was captured; under TLS encryption, plaintext HTTP cannot be read without authorized decryption. Open `Statistics → TCP Stream Graphs → Time Sequence (Stevens)` or equivalent to inspect sequence progress over time. Blank regions can reflect capture gaps, out-of-order arrivals, or idle intervals; verify against ACK/SACK and capture status.

### Step 7 — Cross-Check Other Files or Capture Points

If missing packets are still suspected:

- Inspect earlier/later ring files.
- Verify capture filters and drop statistics.
- Compare sender/receiver or proxy/firewall captures using mapped 5-tuples.
- Correlate connection establishment timestamps with application logs.
- Document data limits if historical records no longer exist.

### Step 8 — Classify and Report

Select one supported conclusion:

- **Verified late-start**: capture started after connection creation per logs/other PCAPs.
- **Substantiated incomplete capture**: dropped counters increased, or ACKs show peer received bytes absent from the capture at that point; still confirm interface/filter.
- **Substantiated network loss**: point A recorded the packet leaving while point B did not, after ruling out wrong point, clock skew, and capture drops at B.
- **Unclassified**: insufficient evidence; avoid forcing an unsupported single cause.

## 12. Read-Only `tshark` / `capinfos` Commands to Support Analysis

### 12.1. File Metadata

~~~bash
capinfos /secure/captures/incident.pcapng
~~~

Reports file type, packet count, file time span, capture duration, and interface metadata if stored. A first-packet timestamp of 10:20 does not prove the capture daemon started at 10:20; earlier intervals may simply have had no traffic matching the filter.

### 12.2. List TCP Connection SYNs

~~~bash
tshark -r /secure/captures/incident.pcapng \
  -Y 'tcp.flags.syn == 1 && tcp.flags.ack == 0' \
  -T fields \
  -e frame.time_epoch -e frame.number \
  -e ip.src -e ip.dst -e ipv6.src -e ipv6.dst \
  -e tcp.srcport -e tcp.dstport -e tcp.stream
~~~

If output lacks the failing stream's SYN, **that does not prove no TCP handshake happened**; check file start time, capture filters, ring files, and capture drops.

### 12.3. List TCP Analysis Flags

~~~bash
tshark -r /secure/captures/incident.pcapng \
  -Y 'tcp.analysis.lost_segment || tcp.analysis.ack_lost_segment || tcp.analysis.retransmission' \
  -T fields \
  -e frame.time_epoch -e frame.number -e tcp.stream \
  -e tcp.seq -e tcp.nxtseq -e tcp.ack -e tcp.len \
  -e tcp.analysis.lost_segment -e tcp.analysis.ack_lost_segment
~~~

Fields appear empty when not triggered. Exact field names and detection behavior vary with Wireshark version; run `tshark -G fields` if needed, though running commands is unnecessary to grasp the concepts in this lesson.

### 12.4. Inspect Packet Timing and Length

~~~bash
tshark -r /secure/captures/incident.pcapng \
  -T fields -e frame.number -e frame.time_epoch \
  -e frame.time_delta -e frame.len -e frame.cap_len \
  -e tcp.stream -e tcp.seq -e tcp.ack -e tcp.len
~~~

Scope to relevant time slices to avoid massive output. If adding `-Y`, account for the difference between the previous packet in the **file** and the previous packet in **filtered display**. Never overwrite original paths, and never delete or rewrite a PCAP just to shrink a report.

### 12.5. Conversation Summary

~~~bash
tshark -r /secure/captures/incident.pcapng -q -z conv,tcp
~~~

Conversation totals reflect only captured packets; if one direction went uncaptured, counts for that direction do not reflect live traffic. Choose matching protocols/fields for UDP and IPv6.

## 13. Multi-Point Cross-Checking to Separate Capture Loss from Network Loss

### 13.1. Source–Destination Capture Pair

Suppose:

~~~text
Client C1 ------ Firewall / VPN ------ C2 Server

C1 at 10:18:42.001:
  TCP Seq 1200 Len 200, 10.20.8.17 -> 203.0.113.20

C2 in the same window:
  Sees TCP Seq 1000 Len 200.
  Sees TCP Seq 1400 Len 100.
  Does not see Seq 1200 Len 200.
~~~

There are three investigation tracks:

1. **Packet lost between C1 and C2**: C1 saw it, C2 never received it.
2. **Incomplete capture at C2**: BPF/driver/kernel/mirror drop at C2, or packet arrived on a different interface.
3. **NAT/proxy/tunnel translation or asymmetric path**: TCP sequence/IPs at C2 do not map 1:1 to C1.

Only after checking **same connection, same direction, clocks, all files, drop stats, and traffic actually crossing the point** do you have a solid basis to isolate a network drop between C1 and C2.

### 13.2. Checking the ACK Direction

If server C2 emits an ACK acknowledging bytes 1200..1399 even though the data record is missing, that **points toward capture loss or an incomplete vantage point**, rather than permanent wire loss. Still confirm the ACK belongs to the exact TCP connection and sequence space.

If C1 logs retransmissions of `Seq=1200`, C2 sees neither original nor retransmission, and the server never ACKs that range, the on-path packet loss hypothesis strengthens—especially if firewall logs record a drop for that tuple and timestamp. Mirror drops and asymmetric routing must still be ruled out.

### 13.3. NAT and Proxies

An SNAT firewall can rewrite:

~~~text
Pre-SNAT:
  10.20.8.17:52144 -> 203.0.113.20:443

Post-SNAT:
  198.51.100.9:61042 -> 203.0.113.20:443
~~~

When comparing C1 and C2, retrieve the time-scoped NAT mapping; searching behind SNAT for `10.20.8.17` finds nothing even when packets flow cleanly. An HTTP proxy can replace the entire TCP connection and sequence space; correlate via proxy logs and request IDs rather than raw TCP sequence numbers across the proxy.

### 13.4. Clock Offset and Timestamps

Two hosts can be 500 ms or more out of sync. A packet stamped 10:18:42.500 at C1 and 10:18:42.300 at C2 **does not prove C2 received it before C1 sent it**. Record timezone/clock sync state, capture tool, timestamp source (software/hardware if known), and error margin.

When ordering events across hosts, rely on sequence IDs/packet contents, 5-tuples, TCP timestamps, NAT mappings, and correlated log timestamps; never use a 1–2 ms timestamp difference across unsynchronized hosts to infer cause.

## 14. Do Not Copy-Paste TCP Logic Onto UDP, DNS, QUIC, and TLS

### 14.1. UDP Has No Transport-Wide SEQ/ACK

With UDP, Wireshark has no universal transport-layer sequence number. A gap between two UDP datagrams **does not by itself reveal missing packets**.

Missing datagrams can only be inferred when **the application protocol exposes verified sequence/transaction semantics**:

- DNS: query ID, question, source/dest UDP ports, query/response timestamps, caching, and retry behavior.
- RTP: sequence numbers and timestamps can identify lost/out-of-order packets **per RTP stream**, though capture drops produce the identical symptom.
- QUIC: uses QUIC packet numbers and ACK frames, typically shielded by encryption/header protection; dissection visibility depends on version, keys, and capture location.
- Custom UDP: consult protocol specs; never invent sequence numbers from UDP headers since none exist.

### 14.2. Missing DNS Response Does Not Automatically Mean Resolver Packet Loss

If a client capture shows a DNS query with no response:

- Did the resolver receive the query?
- Did the client route through a forwarder, NAT, or VPN?
- Was there TCP fallback, DoT/DoH, local DNS cache, or another DNS server?
- Did BPF keep the return direction and both UDP/TCP/53?
- Were there kernel/mirror capture drops?
- Did resolver logs record `REFUSED`, `SERVFAIL`, or an emitted reply?

A client-only packet capture cannot pin blame on the DNS server.

### 14.3. TLS and HTTP/2 Lacking Context

If capture begins **after the TLS handshake**, Wireshark may show only TLS Application Data; you cannot conclude "no TLS handshake occurred." Without authorized decryption keys, HTTP status/paths remain hidden inside TLS ciphertext even with 100% packet capture.

If a file misses the start of an HTTP/2 connection, Wireshark lacks the connection preface, negotiated settings, and HPACK dynamic table state needed to dissect some HEADERS. That is **missing protocol context**, not proof that the application omitted HEADERS.

Proxy-generated HTTP 502/504 responses must be confirmed via access/error logs, routing, and upstream captures; a TCP packet gap on the client → proxy leg does not automatically pinpoint an upstream fault.

## 15. Scenario A — Starting Wireshark Too Late, Missing SYN

**Symptom:** Application logged a TCP reset at 10:18:42. Responder launched Wireshark at 10:19:10; the file shows only ACKs and application data. Wireshark flags `Previous segment not captured` on the stream's first frame.

**Diagnosis:**

1. `Capture File Properties` shows first packet time 10:19:10.
2. Application logs record connection creation at 10:17:55.
3. No SYN/SYN-ACK appears because the connection already existed before capture started.
4. The Expert Info flag fired due to missing sequence context prior to 10:19:10.
5. There is no basis to claim a router dropped SYN or TCP handshakes are failing.

**Conclusion:** **Verified late-start**; the capture does not cover the 10:18:42 reset cause. Next steps: deploy a ring buffer preserving pre-error windows, correlate proxy/server logs, and do not change firewall or timeout settings based solely on the late file.

## 16. Scenario B — ACK Confirms Data Absent from the PCAP

**Context:** Receiver PCAP lacks TCP bytes 1200–1399 yet contains ACK=1500. Wireshark reports `ACKed unseen segment`, and kernel capture drop counters spike during the burst.

**Interpretation:**

- The connection peer **acknowledged data up to byte 1500**, even though the file lacks part of those data records.
- Rising capture drop counters support **record loss inside the collection pipeline**.
- You cannot declare the packets lost on the wire simply because the data records are missing; the capture hook or driver likely dropped them.
- Verify capture filter, interface, packet offload, prior ring files, and cross-check the sender PCAP if needed.

**Conclusion:** Investigate **incomplete capture** first rather than blaming the transport path. To improve visibility, adjust capture filter/snaplen/buffer sizes or vantage point **under approved change procedures**.

## 17. Scenario C — Display Filter Creates a Fake Gap

**Context:** Someone filters `tcp.stream == 7`, sees two packets 4 seconds apart, and concludes the capture tool froze for 4 seconds.

**Cross-check:** Removing the filter shows DNS and many other TCP flows throughout those 4 seconds. `frame.time_delta_displayed` reflects the active filter, while the underlying file has no global gap.

**Conclusion:** This is **idle silence on the displayed stream**, not evidence of interrupted capture. The TCP flow could be idle, awaiting application processing, or timing out in the backend. Inspect request logs, ACKs, and an unfiltered I/O Graph instead of calling it a "capture gap" based on a display filter.

## 18. Scenario D — Ring Rotation Overwrote Connection Start

**Context:** A pcapng ring holds 8 × 50 MB files. A request failed at 10:18; a retry storm spiked traffic, overwriting the incident's initial file before the on-call engineer pulled captures at 10:35. The oldest remaining file starts at 10:27.

**Analysis:**

- Zero packets survive from 10:18.
- Existing files start mid-connection with data/ACKs; no SYN appears.
- Missing early data is a **retention issue**, not proof of kernel drops.
- Traffic surges during incidents dramatically shorten ring retention windows.

**Next steps:** Document the evidence gap, fall back to surviving proxy/app logs, size ring buffers for burst traffic, and automate earlier preservation on alerts. Never reconstruct 10:18 events from files holding only post-10:27 data.

## 19. Scenario E — Mirror Port Captures Only One Direction

**Context:** A switch SPAN mirrors only ingress traffic toward the server port. The PCAP shows client → server traffic with zero reverse SYN-ACK/ACK packets. An operator insists the firewall is blocking all return traffic.

**Analysis:**

1. Review mirror direction and source/destination port config with the network owner.
2. Capture directly on the server NIC or an appropriately configured SPAN target.
3. Verify whether the application actually receives TCP/HTTP responses; a working session strongly refutes a total block.
4. Any change to SPAN configuration requires approval and capacity evaluation.

**Conclusion:** **Unidirectional capture** is a strong explanation. Never open return firewall rules without a PCAP from an observation point capable of seeing that direction.

## 20. Scenario F — Packet Captured at Sender, Absent at Server

**Context:** Client capture C1 records a SYN from `10.20.8.17:52144` to `203.0.113.20:443`, while server capture C2 sees no SYN; the client times out.

**Sound analysis:**

- Confirm C1 and C2 inspect the same flow and attempt.
- Verify C2 captures on the right interface, namespace, and IP family without filter/drop issues.
- Check NAT mappings, routing, LB/backend selection, tunnel encapsulation, and clock offsets.
- Gather packets/logs at the intermediate firewall/VPN to locate **the last hop that still observes SYN**.
- If C2 capture is complete and the flow genuinely routes there, absence of SYN supports an on-path loss before C2; without drop reasons, the specific blocking device remains unknown.

**Conclusion:** Packet loss between C1 and C2 is a **supported hypothesis**, requiring an intermediate capture or policy logs. Do not blame a specific SG/NACL/ACL from just two context-poor captures.

## 21. Evidence-Based Decision Table

| Observation | Prioritize Checking | Do Not Conclude |
| --- | --- | --- |
| File starts after incident | Late-start or ring overwrite | No RST/ICMP happened during the incident. |
| Flow starts with ACK/data, no SYN | Mid-connection capture start, SYN excluded by filter/drop | No TCP handshake occurred. |
| `Previous segment not captured` on first frame | Missing context or sequence gap | A router dropped the packet. |
| `ACKed unseen segment` | Bytes ACKed yet data records missing | Receiver did not get the data. |
| Rising TCP retransmission flags | Slow/lost packets or ACKs, reordering, capture artifact | Exact device causing drops. |
| `frame.number` jumps under display filter | Frames **hidden** from view | Records missing from the file. |
| Large `frame.time_delta_displayed`, small file delta | Filter hiding intervening packets | Capture daemon stalled. |
| `frame.cap_len < frame.len` | Snaplen truncation | Wire packets were truncated. |
| Kernel capture drops > 0 | Capture tool dropped records under load | Internet path has that exact loss rate. |
| Dropped counter equals 0 | Inspect capture scope/filter/hook | Capture recorded 100% of all wire traffic. |
| Only C1 sees SYN, C2 does not | Routing/NAT, C2 drop/filter, or on-path drop | Destination rejected TCP. |
| TLS data fails to decode HTTP | Encrypted payload or missing handshake/HPACK context | Server sent no HTTP response. |
| Missing interval in one ring file, present in another | Opened wrong subset, naming wrap, rotation | Whole capture lacks those packets. |
| I/O Graph zero bins | Idle period, filter, capture pause, or network outage | Definite network packet loss. |

## 22. Capture-Gap Analysis Report Template

This template uses **hypothetical data only**, not real system logs/PCAPs:

~~~yaml
incident_id: NET-WS-20261208-008
lesson: "Identifying Gaps from Late-Start Captures or Incomplete Packet Collection"
status: investigating
incident:
  symptom: "Intermittent HTTPS resets"
  observed_at: "2026-12-08T10:18:42+07:00"
  client: "client-vpn-07"
  request_id: "req-728"
  scope: "VPN A, other networks unverified"
capture:
  file_name: "incident_0003.pcapng"
  first_packet_time: "2026-12-08T10:19:10+07:00"
  last_packet_time: "2026-12-08T10:24:59+07:00"
  tool: "dumpcap / version unverified"
  interface: "ens160"
  namespace: "host namespace"
  ip_family: IPv4
  snaplen: "unverified"
  capture_filter: "host 203.0.113.20 and tcp port 443"
  interface_drops: "insufficient metadata to conclude"
  ring_files: "full session file inventory not yet collected"
flow:
  client_tuple: "10.20.8.17:52144 -> 203.0.113.20:443/TCP"
  proxy_tuple: "if proxied, upstream logs required"
  stream_id_in_file: 7
observed:
  - "First inspected file contains only packets after the incident timestamp"
  - "First stream starts with ACK/data, missing SYN/SYN-ACK"
  - "Several Previous segment not captured warnings present"
hypotheses:
  - "Capture started late or earlier ring files were overwritten"
  - "Some packets may have been excluded by BPF or capture pipeline"
not_proven:
  - "Absence of retransmissions/RST during the incident is unverified"
  - "Packet loss at router/firewall is unproven"
  - "Adjacent capture files before/after have not been verified"
next_actions:
  - "Inventory all capture files and extract first/last timestamps for each"
  - "Check drop statistics, snaplen, capture filter, and routing"
  - "Correlate client/proxy/backend logs with multi-point captures"
  - "If history is missing, size ring retention for sufficient pre-incident coverage"
evidence_handling:
  original_file_preserved: false
  sha256: "compute only after file closure against preserved original"
  access_control: "restricted to incident team"
changes_made: "No firewall, routing, MTU, or timeout changes"
owner: "network/SRE coordinating with proxy/backend"
~~~

Attach relevant PCAPs and logs **under proper access controls**, including ISO 8601 timestamps, timezone/clock offset, measurement points, filters, file inventory, command outputs, SHA-256 hashes, drop counters if available, and observation limitations. Clearly separate *fact* from *hypothesis*.

## 23. Practice Exercises and Guided Answers

### Exercise A — Missing SYN at Start of File

**Prompt:** Wireshark opens a file whose first packet is at 10:20, showing only ACK/data. Application logs record connection creation at 10:17. Can we say SYN was lost on the network?

**Answer:** No. This fits a **late-start capture**: capture started after the handshake. Inspect the preceding ring file or capture before initiating a fresh connection. Do not blame the network from a missing SYN.

### Exercise B — `ACKed unseen segment`

**Prompt:** File shows Seq=1000 Len=200, then Seq=1400 Len=100; ACK=1500 appears, with no Seq=1200 in the file. Can we say bytes 1200–1399 were permanently lost?

**Answer:** No. The cumulative ACK shows the peer received up to byte 1500 (exclusive) on that connection. The file is missing a record, watching the wrong path, or missing sequence context—potentially from capture loss, filtering, late-start, or another ring file. Check both directions, offloads, drop counters, and peer PCAPs.

### Exercise C — Gap from Display Filter

**Prompt:** Filtering `tcp.stream == 7` leaves two packets 5 seconds apart. Removing the filter reveals hundreds of intervening packets. Did the capture pause?

**Answer:** You cannot conclude that. The gap is **per filtered stream**, not file-wide. Inspect `frame.time_delta`, `frame.time_delta_displayed`, and the unfiltered I/O Graph.

### Exercise D — Zero Kernel Capture Drops

**Prompt:** Tcpdump reports `0 packets dropped by kernel` while the file lacks a SYN-ACK. Does that prove SYN-ACK never reached the host?

**Answer:** No. Check BPF filters, NIC/hypervisor, mirror direction, wrong interface, namespace, and capture timing. Verify exact placement, direction, logs, and peer traces.

### Exercise E — Small `frame.cap_len`

**Prompt:** A frame has `frame.len=1514`, `frame.cap_len=96`, and Wireshark cannot dissect headers inside VXLAN. Did the network truncate 1,418 bytes?

**Answer:** No. That is **snaplen truncation**. Only 96 bytes were written to the record even though the wire packet was longer. Those 1,418 bytes cannot be recovered from this file; take an authorized capture with adequate snaplen within privacy and quota bounds.

### Exercise F — Ring Overwrote the Failure Window

**Prompt:** Failure occurred at 10:18. The oldest surviving file starts at 10:28, inspected at 10:40. Can you find the root cause inside the existing PCAP?

**Answer:** The current PCAP does not cover the failure and only informs post-incident behavior. Document the limitation, consult surviving logs, size ring retention for burst traffic, and shorten preservation response times.

### Exercise G — Unidirectional Mirror

**Prompt:** Only client data appears, no server ACKs. Port mirroring only captures traffic entering the server port. Can you conclude the server is not responding?

**Answer:** No. The mirror does not observe the return direction. Request an approved bidirectional capture or capture directly on an appropriate peer.

### Exercise H — Two PCAPs Show Different Sequence Numbers

**Prompt:** Client PCAP shows `tcp.seq=100`, while server PCAP shows `tcp.seq=500` for an apparently similar packet. Did NAT definitely rewrite TCP sequence numbers?

**Answer:** No. Wireshark may show **relative sequence numbers** anchored to different bases across the two files, or a proxy placed them on separate flows. Check raw sequence numbers, tuples, TCP handshakes, and NAT mappings before claiming sequence translation.

### Exercise I — UDP/53 Without a Reply

**Prompt:** Client capture has a DNS query without a reply. Can you conclude the resolver dropped the packet?

**Answer:** Not yet. Check query ID, source/dest ports, resolver capture/logs, BPF, NAT/routing, TCP fallback/DoH, packet drops, and exact timestamps.

### Exercise J — Does `Previous segment not captured` Mean Network Loss?

**Prompt:** Expert Info displays 17 `Previous segment not captured` entries. The responder writes "17 packets dropped by router."

**Answer:** Wrong. Wireshark detects sequence gaps within observed data rather than counting router packet drops. A single gap can span multiple segments and stem from out-of-order delivery, capture loss, late-start, or filtering. Analyze SEQ/ACK and cross-check captures.

### Exercise K — Time Gap with Zero Packets

**Prompt:** An I/O Graph shows 30 seconds with zero packets while the application also sent zero requests during that window. Is this a capture failure?

**Answer:** There is no evidence of one. It may be normal idle time. Verify background traffic, capture filter, capture process health, and app logs; classify it as a capture gap only when expected traffic is proven missing.

### Exercise L — Server Missing SYN

**Prompt:** Client PCAP shows SYN, server PCAP does not. Is that enough to conclude a cloud firewall blocked it?

**Answer:** Not yet. Verify the server captured on the right NIC/namespace, filter, drop stats, post-NAT source, LB target, routing, and clocks. Once verified, add captures/logs at intermediate firewall/LB hops to isolate the drop before modifying policies.

## Post-Investigation Checklist

1. Recorded exact **flow, source/destination IP:port, protocol, IP family, timestamps, and capture point**?
2. Confirmed whether capture ran **before or after TCP connection creation**?
3. Checked **all ring files** and their first/last timestamps rather than a single file?
4. Distinguished **display-filter** `frame.number` skips from genuinely missing packet records?
5. Compared `frame.time_delta` vs. `frame.time_delta_displayed` before claiming capture interruption?
6. Used **`tcp.stream`, raw/relative SEQ, ACK, SACK, and TCP Len** to map unobserved byte ranges?
7. Treated `Previous segment not captured` and `ACKed unseen segment` as **heuristics**, not network drop proof?
8. Accounted for out-of-order/retransmission behavior and SYN/FIN consuming sequence space?
9. Checked BPF capture filters, `frame.cap_len` snaplen, interface/namespace, and offloads?
10. Recorded kernel/driver/mirror capture drops while recognizing **0 drops does not guarantee completeness**?
11. Distinguished NAT/proxy/tunnel 5-tuples across observation points?
12. When comparing dual-host PCAPs, documented clock offset, timezone, and verified flow/timestamp match?
13. For DNS/UDP/QUIC, applied **native protocol** sequence/transaction semantics rather than TCP assumptions?
14. When TLS/HTTP2 fails to dissect, separated **encrypted payload/missing handshake context** from application errors?
15. Documented **observed / hypothesis / not proven**, protected originals/checksums, and changed configurations only with sufficient proof?

## Key Takeaways

**A packet missing from Wireshark does not mean it was lost on the network.** A capture may start mid-connection, older ring files may have been overwritten, BPF may have excluded the return path, snaplen may have truncated payloads, driver/kernel pipelines may have dropped records, or display filters may create artificial silence. Alerts like `Previous segment not captured`, `ACKed unseen segment`, and `Retransmission` only describe signals within recorded data—they never reveal **which network device dropped a packet**. Always check **timestamps, sequential ring files, SEQ/ACK, capture metadata, drop stats, filters, and measurement placement**, then correlate multi-point PCAPs with application logs. When evidence is missing, document the unknown gap rather than fabricating conclusions or making speculative network changes.