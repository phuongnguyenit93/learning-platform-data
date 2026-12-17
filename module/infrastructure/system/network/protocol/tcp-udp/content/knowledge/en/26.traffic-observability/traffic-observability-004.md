# Wireshark: Session Analysis and Follow TCP Stream

In the `NETWORK_PROTOCOL_TCP_UDP` module, we distinguish TCP's connection-oriented byte stream from UDP's independent datagrams, along with their trade-offs in ordering, reliability, and latency. When diagnosing a networked application, looking at individual packets alone is often insufficient. We need to identify the right communication session, follow both traffic directions, understand the TCP handshake and teardown, and reassemble data the way the application sees it.

**Wireshark** is a packet capture analysis tool. It decodes many protocols, displays header fields, supports packet filtering, and provides features such as **Statistics → Conversations** and **Follow → TCP Stream**. Follow TCP Stream shows the reassembled TCP byte stream in sequence order, which is convenient when investigating text-based application protocols or inspecting exchanged data. For UDP, Wireshark offers Follow UDP Stream while preserving individual datagram boundaries. This lesson walks through capturing packets, locating sessions, reading streams, analyzing TCP/UDP indicators, and avoiding conclusions that go beyond capture evidence.

## 1. Packet, Flow, Conversation, and Stream

These concepts are related but distinct:

| Concept | Meaning during analysis |
|---|---|
| Packet | A single frame captured at a network interface, potentially containing link, IP, TCP/UDP headers, and payload. |
| Flow | A set of packets sharing identifying traits, usually based on IP addresses, ports, and protocol. |
| Conversation | Traffic grouped between two endpoints as reported by Wireshark statistics, typically showing packet counts, bytes, and duration. |
| TCP stream | The byte stream of a TCP connection, identified by connection and reassembled according to sequence numbers. |
| UDP conversation/stream | A group of datagrams between endpoints; UDP does not form a reliable byte stream like TCP. |

A TCP connection is typically identified by a 5-tuple: source IP, source port, destination IP, destination port, and TCP protocol. The reverse direction has the reversed tuple but belongs to the same connection. A server may use the same service port across many connections, so filtering solely on `tcp.port == 443` usually returns many distinct sessions.

Wireshark assigns a `tcp.stream` index to TCP streams within the currently open capture. This index is convenient for filtering a specific connection, but it is not a persistent ID across different capture files. Opening a different capture can yield a different stream index ordering.

## 2. Capturing at the Right Point and Interface

Before analyzing, you must capture the relevant traffic. Choose the network interface that traffic actually traverses:

- Active Ethernet or Wi-Fi if the application communicates over a physical network.
- Loopback if client and server run on the same host and communicate over `127.0.0.1` or `::1`.
- A VPN or tunnel interface if you want to inspect traffic before or after encapsulation.
- The appropriate bridge, container, or virtual switch interface if the application runs in a virtualized environment.

If you pick the wrong interface, the capture may contain zero packets even though the application is working. On hosts with multiple adapters, watch live traffic counters or check endpoint IP addresses to select the right interface.

### 2.1. Capture Filters and Display Filters

Wireshark has two filter types with different syntaxes and application stages:

| Filter type | When applied? | Example syntax | Purpose |
|---|---|---|---|
| Capture filter | Before and during packet capture | `tcp port 443` | Restricts which packets are written to the capture file. |
| Display filter | After packets have been captured | `tcp.port == 443` | Shows/hides packets in the list for analysis. |

BPF capture filter examples:

```text
tcp port 443
udp port 53
host 192.0.2.20 and (tcp or udp)
```

Wireshark display filter examples:

```text
tcp.port == 443
udp.port == 53
ip.addr == 192.0.2.20 && (tcp || udp)
```

Do not enter display filter syntax in the capture filter box or vice versa. If you are unsure which protocol or port the traffic uses, capture briefly with a reasonable scope and filter afterward; an overly broad capture creates huge files with lots of unrelated data.

### 2.2. Controlled Capture Recording

Before starting a capture, determine:

1. Which interface and endpoint addresses to observe.
2. Capture duration and steps to reproduce the issue.
3. A capture filter if the exact scope is known.
4. Maximum file size and file rotation if capturing over a longer period.
5. Whether full payloads are needed or only headers to limit sensitive data exposure.

Packet captures can contain cookies, tokens, personal information, or business data in plaintext. Store files in locations with restricted access permissions, share through approved channels, and delete according to retention policies. When diagnosing handshakes or retransmissions alone, full application payloads are usually unnecessary.

## 3. Reading Wireshark's Main Window

A packet in Wireshark is typically viewed across three panes:

1. **Packet List:** list of packets showing number, timestamp, source, destination, protocol, length, and summary info.
2. **Packet Details:** hierarchical tree of decoded headers and fields, such as Ethernet, IP, TCP/UDP, and application protocols.
3. **Packet Bytes:** raw packet bytes, usually displayed in hexadecimal and ASCII.

When selecting a packet, expand layers to verify:

- Source and destination IP.
- TCP or UDP, source port and destination port.
- Header length and payload length.
- TCP flags, sequence number, and acknowledgment number if TCP.
- UDP Length and Checksum if UDP.
- Whether Wireshark identifies an application protocol or displays only undecoded payload.

You can customize columns to display `tcp.stream`, `tcp.seq`, `tcp.ack`, `tcp.len`, `tcp.window_size_value`, or `udp.length`. Good columns let you compare consecutive packets without expanding every header tree.

## 4. Finding a Session in the Packet List

Start with the relevant address or port. For example, filter TCP traffic to or from port 8080:

```text
tcp.port == 8080
```

Filter UDP port 9000:

```text
udp.port == 9000
```

If you know the server endpoint:

```text
ip.addr == 203.0.113.20 && tcp.port == 8080
```

To show only TCP packets carrying payload:

```text
tcp.len > 0
```

To find typical TCP connection-opening packets:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
```

This filter finds SYN packets without ACK, usually the initial SYN of a handshake. However, mid-session captures or captures missing early packets may not contain that SYN.

### 4.1. Using Conversations

Open **Statistics → Conversations**, then select the TCP or UDP tab. This table groups endpoints and provides details such as addresses/ports at both ends, packet counts, byte counts, and durations for each conversation.

The conversation list helps:

- Find endpoints exchanging the most data.
- Identify client and server based on known addresses/ports.
- Compare traffic in both directions.
- Select a conversation and apply a filter to view only its packets.
- Spot anomalous traffic, such as one client sending huge numbers of datagrams to a service.

Conversations are statistics derived from packets present in the capture. If the capture started mid-session or saw only one direction, totals may be incomplete. Do not treat byte totals in the table as bytes guaranteed to have been processed by the application; packets may have been retransmitted, dropped at another layer, or never read by the target process.

### 4.2. Using Endpoints

Open **Statistics → Endpoints** to see endpoints appearing in the capture, typically categorized by Ethernet, IPv4, IPv6, TCP, or UDP. This table helps identify which hosts participate in traffic and which endpoints account for high packet/byte counts.

Endpoints answers “which hosts/ports appear?”, while Conversations helps answer “which two endpoints are talking to each other?”. Use both when client/server roles are unclear or when inspecting a host with many connections.

## 5. Filtering a Single TCP Stream

Select a packet belonging to the connection to analyze, expand TCP details, and look for **Stream index**. Wireshark can also build the filter from the context menu or via Follow TCP Stream.

Example:

```text
tcp.stream eq 4
```

This filter displays only packets belonging to TCP stream index 4 in the current capture. To filter payload-carrying packets in that stream:

```text
tcp.stream eq 4 && tcp.len > 0
```

To find packets with FIN or RST flags in the stream:

```text
tcp.stream eq 4 && (tcp.flags.fin == 1 || tcp.flags.reset == 1)
```

The stream index is valid only within the open file. When sending instructions to colleagues, include the 5-tuple, timestamp, and capture filename rather than saying only “stream 4”.

## 6. Follow TCP Stream: Viewing Reassembled Byte Streams

Select a packet from the connection, right-click, and choose **Follow → TCP Stream**. Wireshark opens a window displaying data from both directions in the stream, usually color-coded by direction. You can choose ASCII, UTF-8, hexadecimal, or another display format matching the data.

Follow TCP Stream is useful because TCP provides a continuous byte stream. Wireshark uses sequence numbers and reassembly logic to present data in stream order, sparing the analyst from manually stitching segment payloads together.

For example, the capture might contain segments:

```text
Client -> Server: Seq=1001, Len=4, payload="PING"
Client -> Server: Seq=1005, Len=6, payload="\r\nUSER "
Client -> Server: Seq=1011, Len=5, payload="alice"
```

Follow TCP Stream can show continuous content:

```text
PING\r\nUSER alice
```

Segment boundaries are not application message boundaries. If the client calls `send()` three times, the server may still read all of it in a single `recv()` call or receive it across differently sized chunks. Follow TCP Stream lets you read contiguous bytes, but cannot infer request/response boundaries on its own if the application protocol lacks clear framing.

### 6.1. Two Directions in a Stream

A TCP connection is full-duplex. Follow TCP Stream typically shows client-to-server and server-to-client data in separate colors, making two-way exchanges easy to read. Select a single direction to focus on requests or responses; view both directions to follow the conversation sequence.

Keep in mind that the Follow TCP Stream window only displays data captured and reassembled from the trace. If the file is missing packets, started late, or parts of the data are encrypted, the displayed output may be incomplete or unreadable.

### 6.2. Saving Stream Data

In the Follow Stream dialog, Wireshark lets you select the view format and save stream contents depending on the tool version. When exporting data, clearly record:

- Stream index and 5-tuple.
- Exported direction: both directions or one direction.
- Data format: ASCII, raw, or another format.
- Source capture file and relevant timeframe.
- Whether any packets were filtered or omitted prior to export.

Do not treat an exported stream file as a complete record of application data if the capture dropped packets or did not cover the full connection lifetime.

## 7. Follow UDP Stream: Viewing Datagrams by Conversation

UDP has no sequence numbers and does not provide a continuous byte stream. Select a UDP packet and use **Follow → UDP Stream** to view payloads of datagrams belonging to the conversation identified by Wireshark, typically shown bidirectionally with distinct colors.

For example, a client sends two separate datagrams:

```text
Datagram 1: "QUERY id=17"
Datagram 2: "QUERY id=18"
```

Wireshark displays each datagram's payload in the Follow UDP Stream window. Unlike TCP, there is no sequence-based reassembly of contiguous bytes into a reliable stream. Each datagram remains a separate unit.

When analyzing UDP, return to the Packet List to check:

- Arrival time of each datagram.
- Source and destination IP/port.
- UDP Length and payload length.
- Whether datagrams are duplicated or out of order according to application sequence numbers (if present in the payload).
- Whether corresponding responses arrive from the server.

If the application protocol includes a message ID, sequence number, or request ID, use those fields to match requests and responses. Do not assume two datagrams close in time belong to the same operation if the payload provides no identifier.

## 8. Reading the TCP Handshake and Session Teardown

To inspect TCP connection establishment, use the filter:

```text
tcp.flags.syn == 1
```

A standard handshake consists of:

```text
Client                                      Server
  |                                            |
  |---------------- SYN ---------------------->|
  |<--------------- SYN, ACK -----------------|
  |---------------- ACK ---------------------->|
  |                                            |
  |========== application data ===============>|
```

A more specific filter for initial SYNs:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
```

To find FIN and RST:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
```

FIN usually indicates one side has finished sending data in that direction; TCP can continue sending data in the opposite direction before closing completely. RST indicates an abnormal termination/reset or connection refusal depending on context. Inspect surrounding packets and socket state to determine the cause.

Not every capture contains the full handshake or FIN. If capturing starts after a connection is already established, the first visible packet may be an ACK or data. Mid-path captures can also miss one direction due to asymmetric routing.

## 9. Reading Sequence Numbers, ACKs, and Payload Length

In the TCP header, the Sequence Number identifies the byte offset of the first payload byte in the stream; the Acknowledgment Number generally confirms the next byte the receiver expects from the opposite direction. Wireshark usually displays relative sequence numbers for easier reading.

Useful fields:

| Field | Meaning |
|---|---|
| `tcp.seq` | Sequence number displayed by Wireshark according to current settings. |
| `tcp.ack` | Acknowledgment number. |
| `tcp.len` | Number of TCP payload bytes in the segment. |
| `tcp.window_size_value` | Advertised receive window after applying Window Scale if Wireshark has sufficient information. |
| `tcp.flags` | Flags such as SYN, ACK, FIN, RST, PSH, URG. |

Example:

```text
Packet A: Seq=1001, Ack=5001, Len=100
Packet B: Seq=1101, Ack=5001, Len=200
Packet C: Seq=5001, Ack=1301, Len=0, ACK
```

Packet A carries 100 bytes starting at sequence 1001. Packet B continues at byte 1101. Packet C acknowledges that the next byte expected by its sender is 1301, meaning bytes through 1300 have been cumulatively acknowledged. This example assumes no intervening SYN/FIN and uses relative sequence numbers for illustration.

PSH does not mark application message boundaries. Sequence numbers count TCP bytes, not requests. To tell where a request ends, rely on application-protocol framing.

## 10. Finding Signs of Packet Loss and Retransmission

Wireshark provides commonly used TCP analysis display filters:

```text
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.analysis.duplicate_ack
tcp.analysis.lost_segment
tcp.analysis.out_of_order
```

These `tcp.analysis.*` labels are Wireshark's inferences based on packets present in the capture. They are clues for investigation, not absolute proof of the root cause or location of packet loss.

For instance, a retransmission can appear because:

- A segment was actually lost in transit.
- An ACK was lost or delayed.
- The capture missed a packet due to high capture load or a single-path vantage point missing one direction.
- Packets arrived out of order, causing Wireshark to flag an anomaly.
- Offloads on the sender/receiver made packets appear differently in the capture than on the wire.

When seeing a retransmission, check the original packet, sequence range, ACKs from the receiver, time delta between initial send and retransmit, and captures at the opposite end if available. Never conclude “router X dropped packets” solely from one retransmission label in a single capture file.

### 10.1. Duplicate ACK and Fast Retransmission

If a receiver notices a missing byte range while receiving later bytes, it may send repeated ACKs for the same next expected byte. The sender can treat duplicate ACKs as a signal to retransmit promptly without waiting for the retransmission timeout.

In Wireshark, `tcp.analysis.duplicate_ack` helps find duplicate ACKs detected by the tool. Inspect them alongside sequence numbers, subsequent data packets, and retransmitted segments. Modern TCP algorithms have more complex recovery behavior than the simple duplicate-ACK model, so inspect the full stream and endpoint state.

## 11. Analyzing Latency and Response Time

Wireshark can help estimate inter-packet delays and TCP response times. Select a packet, examine subsequent packets in the same stream, and compare timestamps and ACKs. Analysis fields such as `tcp.analysis.ack_rtt` can display estimated RTT from a data packet to its corresponding ACK when Wireshark has sufficient context.

To analyze an application request:

1. Identify the packet or byte starting the request.
2. Identify the matching response via framing or request ID.
3. Measure the elapsed time from sending the request to receiving the complete expected response.
4. Separate network transit time from server processing time using application logs or traces if available.
5. Compare multiple requests rather than generalizing performance from a single sample.

TCP RTT derived from data/ACK pairs is not the same as server business processing time. A server can receive a request quickly and then spend significant time querying a database before replying. Conversely, the network can be slow even when the application processes requests rapidly.

## 12. TLS and Limitations of Follow TCP Stream

Follow TCP Stream remains useful for TLS connections because it shows the byte stream of the flow, though encrypted payloads cannot be read like plaintext HTTP or JSON. Wireshark can recognize the TLS handshake, certificates, and some metadata, but Application Data is protected by session keys.

When authorized and properly configured, Wireshark can decrypt TLS if provided with session secrets, such as a client-generated key log file. Decryption requires the matching capture, session, and secrets; do not assume the server's private key alone suffices for modern TLS configurations, especially with (EC)DHE or TLS 1.3.

Do not request or share private keys, session secrets, or sensitive key log files outside organizationally approved security procedures. When the goal is strictly to diagnose handshakes, RTT, retransmissions, or packet sizes, payload decryption is usually unnecessary.

## 13. UDP: Analyzing Datagrams, Loss, and Request/Response

For UDP, start by filtering on the port:

```text
udp.port == 9000
```

Inspect the `udp.length` field. This length includes the 8-byte UDP header plus payload; an empty datagram has `udp.length == 8`. Filter for datagrams carrying payload:

```text
udp.length > 8
```

UDP has no built-in sequence numbers, ACKs, or retransmissions. If loss or reordering must be detected, the application protocol usually needs to carry message IDs/sequence numbers and return ACKs. You can then inspect IDs in the payload or dissector to locate gaps and duplicates.

Example application protocol header:

```text
Type:       1 byte  (DATA / ACK)
Session ID: 4 bytes
Message ID: 4 bytes
Payload:    remainder
```

If a capture shows DATA `100`, `101`, `103` without `102`, you cannot immediately conclude datagram `102` was lost on the network: the capture may have dropped it, the sender may never have sent it, or it may have traversed a different interface. Compare sender logs, multi-point captures, and protocol ACKs/NACKs if available.

For request/response exchanges, filter on both source/destination ports and correlate endpoints. A UDP server can receive from multiple clients on a single socket; the source IP/port pair helps match replies to a peer, though it is not an authenticated identity.

## 14. Statistics: IO Graphs, Protocol Hierarchy, and Flow Graph

Wireshark provides several statistics tools for an aggregate view of traffic:

- **Statistics → Protocol Hierarchy:** shows packet/byte shares by decoded protocol, useful for seeing whether a capture is primarily TCP, UDP, DNS, TLS, or something else.
- **Statistics → IO Graphs:** plots packet or byte counts over time; display filters can be applied to compare a subset of traffic against the whole capture.
- **Statistics → Conversations:** groups endpoint pairs and reports packet/byte statistics per conversation.
- **Statistics → Flow Graph:** visualizes packet exchanges between endpoints over time, helpful for reading handshakes and request/response sequences.
- **Statistics → Endpoints:** lists endpoints seen in the capture.

IO Graphs help spot traffic spikes, quiet gaps, or bursts. Flow Graph helps trace packet ordering across parties, though it does not replace Follow TCP Stream when you need to read reassembled payload bytes.

## 15. Workflow for Analyzing a TCP/UDP Incident

Suppose users report that an application is slow or unresponsive. You can follow this workflow:

1. **Define scope:** record error time, client/server IPs and ports, TCP or UDP protocol, application action, and reproduction steps.
2. **Select capture points:** capture at client, server, or intermediate devices; if possible, capture at both ends for comparison.
3. **Filter endpoints:** use `ip.addr`, `tcp.port`, or `udp.port` to narrow the packet list.
4. **Find the conversation:** use Statistics → Conversations/Endpoints to identify the exact endpoint pair and traffic volume.
5. **For TCP:** locate SYN, SYN-ACK, ACK; find `tcp.stream`; use Follow TCP Stream to inspect bytes; check FIN/RST, retransmissions, duplicate ACKs, and RTT.
6. **For UDP:** inspect individual datagrams, source/destination addresses, UDP Length, payloads, and responses; if message IDs exist, check IDs and ordering.
7. **Locate where traffic stops:** did packets leave the client, arrive at the server, trigger a server response, and reach the client?
8. **Correlate with the application:** use timestamps, logs, and traces to determine server processing time and match the exact request/response.
9. **Document limitations:** state where the capture was taken, what timeframe it covers, whether any packets were dropped, and whether payloads are encrypted.

For example, a client sends a TCP request, the handshake succeeds, the request packet appears in the server capture, yet no response appears. Inspect Follow TCP Stream to confirm the request bytes, then inspect server logs and processing time. If the server never sent response bytes, the cause likely lies inside the application or backend. If the server sent them but the client never saw them, compare both captures and inspect the return path.

## 16. Common Pitfalls When Reading Wireshark

| Misconception | Correct understanding |
|---|---|
| One packet equals one application request. | TCP segments do not map one-to-one to requests; check framing and Follow TCP Stream. |
| `tcp.stream eq 4` applies across all capture files. | Stream index is assigned within the current capture; record the 5-tuple and source file alongside it. |
| Follow TCP Stream always shows readable text. | TLS Application Data is encrypted unless appropriate session secrets are provided. |
| Follow UDP Stream stitches datagrams into a reliable stream. | UDP preserves separate datagrams; Follow UDP Stream simply displays the conversation's payloads. |
| A retransmission label proves a specific router dropped packets. | Analysis labels are trace heuristics; check both ends, ACKs, and capture conditions. |
| Missing SYN means the connection had no handshake. | The capture may have started mid-session or missed packets. |
| Bad checksums in a capture always mean wire corruption. | Checksum offload can cause host captures to display incomplete checksums. |
| A packet absent from the capture means the app never sent it. | The capture might be on the wrong interface, have too narrow a capture filter, or have dropped packets. |
| Byte counts in Conversations prove the app processed those bytes. | Wireshark counts observed packets; it does not prove the application read or processed them. |

## 17. Key Takeaways

- Use capture filters to limit packets during capture and display filters to filter after capturing.
- Statistics → Conversations and Endpoints help locate communicating pairs and active hosts.
- `tcp.stream eq N` isolates one TCP stream in the current capture; always document the 5-tuple too.
- Follow TCP Stream reassembles the byte stream in TCP order, useful for inspecting unencrypted application protocols.
- TCP segments and `send()`/`recv()` calls do not correspond one-to-one; message framing belongs to the application protocol.
- Follow UDP Stream displays conversation payloads, but UDP remains independent datagrams.
- SYN, FIN, RST, sequence numbers, ACKs, and `tcp.analysis.*` help investigate TCP lifecycle events and anomalies.
- UDP analysis requires inspecting individual datagrams, endpoints, and application message IDs to detect loss/reordering.
- TLS obscures application payloads in standard captures; decrypt only with authorized, session-matched secrets.
- IO Graphs, Protocol Hierarchy, and Flow Graph add statistical views across time and protocols.
- Captures reflect only the observed interface and timeframe; correlate logs/traces and both-end captures before concluding root cause.

When analyzing a network session, locate the right conversation first, then use stream filters and Follow TCP Stream for TCP, or inspect individual datagrams for UDP. Combining packet details, statistics, timestamps, logs, and traces reveals where data stops without confusing packets, streams, and application messages.
