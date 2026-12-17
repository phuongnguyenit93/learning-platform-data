# Reading Handshake, Payload, ACK, FIN, and RST Over Time

A packet capture is a record of packets observed at a specific point along a path. To understand a TCP session, sort packets chronologically and read each direction: source/destination addresses and ports, TCP flags, sequence numbers, acknowledgment numbers, payload lengths, and inter-packet timing. Timeline reading reveals how the connection was established, which bytes were acknowledged, whether data was retransmitted, and whether the connection ended gracefully or was reset.

TCP is a byte stream. A packet capture shows TCP segments, not direct application message boundaries. One `send()` call may appear as multiple segments; multiple writes may be coalesced into one segment. An ACK confirms TCP-layer receipt of bytes in sequence space, not that the destination application parsed or processed the request. FIN indicates one side is closing its send direction gracefully; RST abruptly tears down connection state.

After this lesson, you will be able to:

- Read source/destination tuples and organize packets into a bidirectional timeline.
- Recognize SYN, SYN-ACK, and ACK in the TCP three-way handshake.
- Track sequence numbers and acknowledgment numbers by byte count.
- Distinguish pure ACKs, cumulative/piggybacked ACKs, duplicate ACKs, and retransmissions.
- Recognize TCP payloads and understand the limits of inferring application messages.
- Read FIN, ACK, and RST across connection-closing scenarios.
- Distinguish TCP control flags from UDP datagrams.
- Use Wireshark and tcpdump to filter, inspect, and diagnose a session.

## 1. Starting with Tuples and Direction

Before reading TCP flags, identify the exact session by IP addresses and ports at both ends. A TCP connection is identified by the 4-tuple of source/destination addresses and ports plus the TCP protocol; on a host, many connections may share the same server port while using different client ephemeral ports.

Example:

```text
Client: 192.0.2.10:51514
Server: 198.51.100.20:443
Protocol: TCP
```

In a packet from client to server:

- Source: `192.0.2.10:51514`
- Destination: `198.51.100.20:443`

In the reverse direction, source and destination swap. When reading a timeline, always distinguish client-to-server from server-to-client; ACKs can appear in both directions.

Key concepts:

| Field | Meaning |
|---|---|
| Source/Destination IP | Network addresses of the two endpoints at the capture point |
| Source/Destination port | Transport-layer application endpoints |
| Flags | Control bits such as SYN, ACK, FIN, RST, PSH, URG, ECE, CWR |
| Sequence number | Starting position of the segment in TCP sequence space; if carrying payload, the first byte's position, while SYN/FIN also consume one sequence number |
| Acknowledgment number | Next sequence byte expected by the sender of the ACK |
| TCP payload length | Number of application data bytes inside the segment |
| Window | Advertised receive window, limiting unacknowledged bytes the peer should send |

Packet captures may be taken before or after NAT. Thus, observed addresses/ports can be private or public depending on the capture location.

## 2. Reading the TCP Three-Way Handshake

A typical TCP connection starts in three steps:

1. The client sends SYN to request opening a connection and announce its Initial Sequence Number (ISN).
2. The server replies with SYN-ACK, acknowledging the client's SYN and announcing the server's ISN.
3. The client sends ACK acknowledging the server's SYN.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, Seq=x
    S-->>C: SYN-ACK, Seq=y, Ack=x+1
    C->>S: ACK, Ack=y+1
    Note over C,S: TCP connection established
```

SYN consumes one position in sequence space even without application payload. Thus, the ACK for SYN has the value `ISN + 1`.

In Wireshark, handshakes can typically be filtered using:

```text
tcp.flags.syn == 1
```

To view packets carrying both SYN and ACK:

```text
tcp.flags.syn == 1 && tcp.flags.ack == 1
```

### 2.1. Concrete Sequence Number Example

Suppose the client picks ISN `1000` and the server picks ISN `5000`:

| Step | Direction | Flags | Seq | Ack | Meaning |
|---|---|---|---:|---:|---|
| 1 | Client → Server | SYN | 1000 | — | Client initiates connection |
| 2 | Server → Client | SYN, ACK | 5000 | 1001 | Server acknowledges client's SYN and sends its own SYN |
| 3 | Client → Server | ACK | 1001 | 5001 | Client acknowledges server's SYN |

After step 3, both sides have acknowledged the peer's SYN. The first payload sequence number for the client is `1001`; for the server, `5001`.

Numbers in real captures are usually displayed by Wireshark as relative sequence numbers for readability. Relative values are computed from each direction's ISN; toggling relative sequence numbers changes the displayed values without altering actual bytes on the wire.

### 2.2. TCP Options in the Handshake

SYN and SYN-ACK commonly carry TCP options to negotiate or advertise connection capabilities, such as:

- MSS (Maximum Segment Size): maximum TCP payload the sender wishes to receive in one segment.
- Window Scale: scaling factor for expanding the receive window.
- SACK Permitted: advertises Selective Acknowledgment support.
- Timestamps: supports RTT measurement and certain sequence-space protections.

If the handshake fails, check whether SYN reached the server, whether SYN-ACK was sent back, whether the client returned ACK, and whether any RST/ICMP/firewall drop occurred. Seeing repeated SYNs alone is not enough to conclude the server is down; packets may be lost or responses blocked on the return path.

## 3. Sequence Numbers Count Bytes, Not Packets

TCP sequence numbers denote byte positions in the stream. If a segment carries 500 bytes starting at sequence number 1001, the next byte after that segment has sequence number 1501.

Example:

```text
Client -> Server
Segment A: Seq=1001, Len=500  -> bytes 1001..1500
Segment B: Seq=1501, Len=300  -> bytes 1501..1800
```

TCP does not require every segment to be the same size. A segment can be smaller than MSS, and a single application write can be split across multiple segments. Conversely, data from multiple writes can be coalesced before transmission.

Tracking rules:

- Positive payload length advances the sequence number by the number of payload bytes.
- SYN consumes one sequence number.
- FIN consumes one sequence number.
- An ACK-only segment has no payload and does not advance the sequence number.
- A retransmission resends the same region of sequence space; it creates no new bytes in the stream.

Sequence numbers are 32-bit values and can wrap around. Wireshark typically uses relative sequence numbers so analysts do not have to read large numbers or handle wrap-around manually.

## 4. Reading Acknowledgment Numbers

The ACK number is the next sequence byte expected by the receiver. ACK `1501` means the receiver has contiguously received bytes through `1500` in that sequence space and is waiting for byte `1501`.

Suppose the server receives segment `Seq=1001, Len=500`. If all prior bytes are present, the server can send `Ack=1501`.

```text
Client -> Server: Seq=1001, Len=500
Server -> Client: Ack=1501
```

Basic TCP ACK is cumulative: it acknowledges a contiguous byte range starting from the earliest unacknowledged byte. If one segment is missing while later segments arrive, cumulative ACKs may keep repeating the same value because a gap remains.

An ACK does not confirm that the application processed the data. It typically reflects that the data reached the TCP receive path and was accepted according to connection state. The application may not have called `recv()`, parsed the frame, or succeeded in business logic afterward.

## 5. Pure ACK, Delayed ACK, and Piggyback ACK

ACKs can be sent in standalone segments or combined with reverse-direction data.

- **Pure ACK:** a segment with the ACK flag set and no payload.
- **Delayed ACK:** the receiver briefly delays sending an ACK so it can acknowledge multiple segments or combine the ACK with reverse-direction data, per OS algorithms.
- **Piggyback ACK:** an ACK carried inside a segment containing reverse-direction payload.
- **Cumulative ACK:** acknowledges all contiguous bytes prior to the ACK number.

Not every data segment requires its own separate ACK. Therefore, when reading a capture, do not count ACKs to infer the exact number of `recv()` calls or application messages.

One ACK can acknowledge multiple arriving segments. The interval between data and ACK depends on delayed ACK, load, application behavior, OS, and path conditions. When investigating latency, examine the bidirectional timeline and correlate with application send/receive timestamps.

## 6. Duplicate ACK, SACK, and Retransmission

If a receiver receives bytes beyond a gap, it cannot cumulatively acknowledge the missing byte range. It may keep sending ACKs with the same acknowledgment number. Such repeated ACKs are commonly called duplicate ACKs.

The sender can use duplicate ACKs to infer segment loss and retransmit before the retransmission timeout expires (fast retransmit). If no acknowledgment arrives within the expected time, the sender can also retransmit when the RTO expires.

SACK (Selective Acknowledgment) lets the receiver report additional non-contiguous blocks of received bytes beyond the cumulative ACK. This tells the sender exactly which regions arrived and which are still missing, especially when multiple segments are lost.

In Wireshark, look for indicators:

```text
tcp.analysis.duplicate_ack
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.options.sack
```

Wireshark's analysis labels are heuristics derived from the capture. Missing packets in the capture, mid-path captures, offloads, or out-of-order arrivals at the capture point can make labels misleading. Check actual sequence/ACK numbers and timestamps before concluding.

## 7. Timeline Example with Payload and ACK

Suppose the handshake completed as in the ISN example above. The client sends 5 bytes `HELLO`; the server replies with 2 bytes `OK`:

| Time | Direction | Flags | Seq | Ack | Payload length | Interpretation |
|---|---|---|---:|---:|---:|---|
| t1 | Client → Server | ACK, PSH | 1001 | 5001 | 5 | Client sends `HELLO` |
| t2 | Server → Client | ACK | 5001 | 1006 | 0 | Server acknowledges client's 5 bytes |
| t3 | Server → Client | ACK, PSH | 5001 | 1006 | 2 | Server sends `OK` |
| t4 | Client → Server | ACK | 1006 | 5003 | 0 | Client acknowledges server's 2 bytes |

From the timeline:

- The client starts payload at Seq 1001 because SYN consumed Seq 1000.
- `HELLO` is 5 bytes long, so the next byte the client will send has Seq 1006.
- The server sends Ack 1006 confirming receipt of all 5 bytes.
- The server starts payload at Seq 5001 because the server's SYN consumed Seq 5000.
- `OK` is 2 bytes long, so the client acknowledges with Ack 5003.

PSH commonly appears on data-carrying packets, but it is not a message delimiter. Applications must not rely on PSH to decide whether a request is complete; framing must be defined at the application layer.

## 8. Reading FIN: Orderly One-Way Close

TCP supports closing each direction independently. When a party sends FIN, it announces that no more bytes will be sent in that direction. The peer can continue sending data until it closes the opposite direction.

FIN consumes one sequence number, just like SYN. Hence, the ACK for FIN typically acknowledges `FIN sequence + 1`.

A common teardown sequence:

1. Client sends FIN to end the client's send direction.
2. Server sends ACK acknowledging FIN.
3. When the server also finishes sending, it sends FIN.
4. Client sends ACK acknowledging the server's FIN.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: FIN, Seq=x
    S-->>C: ACK, Ack=x+1
    S-->>C: FIN, Seq=y
    C->>S: ACK, Ack=y+1
    Note over C,S: Both TCP directions closed gracefully
```

In practice, the server's ACK and FIN can be combined into a single FIN,ACK segment. Both sides can also close nearly simultaneously (simultaneous close), so timelines do not always show exactly four separate packets.

## 9. Sequence Number Example During Connection Close

Continuing the previous example: after the client sent `HELLO` and the server sent `OK`, the client's next byte is Seq 1006; the server's next byte is Seq 5003.

| Step | Direction | Flags | Seq | Ack | Meaning |
|---|---|---|---:|---:|---|
| 1 | Client → Server | FIN, ACK | 1006 | 5003 | Client closes send direction; FIN consumes one sequence number |
| 2 | Server → Client | ACK | 5003 | 1007 | Server acknowledges client's FIN |
| 3 | Server → Client | FIN, ACK | 5003 | 1007 | Server closes send direction |
| 4 | Client → Server | ACK | 1007 | 5004 | Client acknowledges server's FIN |

After sending FIN, the client sends no new payload on the closed send direction. However, the client can still receive data from the server until the server sends FIN. This is TCP half-close.

## 10. How Does FIN Differ from RST?

FIN is an orderly connection close. It informs the peer that the sender has finished its stream in that direction; data sent prior to FIN can still be received and acknowledged.

RST (Reset) requests aborting the connection or rejecting the current TCP state. RST commonly appears when:

- A packet arrives at a port with no listener.
- An application performs an abortive close or hits an error.
- A packet does not match the connection state maintained by the TCP stack.
- A firewall, proxy, or middlebox actively injects a reset per policy.

RST is not a faster FIN. It provides no orderly stream teardown, and unread application data may be lost. When seeing RST, determine which side sent the packet and when it occurred.

Wireshark filters:

```text
tcp.flags.fin == 1
tcp.flags.reset == 1
```

RST immediately after SYN may indicate a refused port or an intermediate device actively resetting connections. RST after data transfer may involve application socket closure, protocol errors, timeouts, or firewall policy. You cannot conclude the root cause from the RST flag alone.

## 11. TCP Teardown and the TIME_WAIT State

After one side actively closes a connection, TCP can transition through FIN_WAIT_1, FIN_WAIT_2, TIME_WAIT, and other states depending on packet ordering. The side receiving FIN may stay in CLOSE_WAIT until the application closes the socket.

TIME_WAIT is typically held on the side performing the final active close to:

- Allow retransmitting the final ACK if the final FIN is retransmitted.
- Prevent delayed segments from a prior connection from being confused with a new connection reusing the same tuple within the required interval.

Do not treat TIME_WAIT by default as a leak or bug. Large counts may reflect a workload creating many short-lived connections, so review client/server roles, connection rate, and system resources before changing kernel tuning.

Prolonged `CLOSE_WAIT` usually suggests the application received FIN but has not closed the local socket. Inspect cleanup code, workers holding sockets, and exception-handling paths.

## 12. UDP Has No SYN, ACK, FIN, or RST at the UDP Layer

The UDP header has only source port, destination port, length, and checksum. It lacks TCP's SYN, ACK, FIN, or RST flags. A UDP datagram can carry a payload that the application defines as a heartbeat, request, response, or acknowledgment, but that is application-layer semantics.

| Observation | TCP | UDP |
|---|---|---|
| Starting exchange | SYN, SYN-ACK, ACK | No transport handshake |
| Confirming data receipt | ACK over sequence space | No default ACK |
| Orderly close | FIN and ACK | No FIN in UDP header |
| Transport reset | RST | No RST in UDP header; may receive ICMP error depending on scenario |
| Data unit | Byte stream | Distinct datagrams |
| Data loss | TCP retransmits per transport mechanism | UDP does not auto-retransmit |

If a packet capture shows strings like “HELLO”, “ACK”, or “BYE” inside a UDP payload, do not mistake them for TCP flags. They are application data meaningful only under that specific protocol.

## 13. Reading a Capture Chronologically

A practical workflow for both connection and data-transfer issues:

1. Select the right interface and capture timeframe.
2. Filter by both endpoints' IP/port or use `tcp.stream` to isolate one TCP conversation.
3. Sort by timestamp and separate client and server directions.
4. Identify the first SYN, SYN-ACK, and final handshake ACK.
5. Note the ISN or relative sequence numbers for each direction.
6. For each data segment, note Seq, Ack, and payload length.
7. Track whether ACKs advance or repeat; check for SACK blocks and retransmissions.
8. Inspect time gaps between data and ACK to assess RTT/Delayed ACK.
9. Identify FIN/ACK or RST at the end of the session.
10. Correlate with application logs to see how far the request was parsed and processed.

A brief timeline table is often easier to read than staring only at the packet list. Recording relative timestamps from the first packet makes comparing events independent of absolute wall clocks.

## 14. Wireshark: Filters and Fields to Inspect

Common display filters:

```text
tcp.stream == 0
tcp.flags.syn == 1
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.ack == 1 && tcp.len == 0
tcp.len > 0
tcp.analysis.duplicate_ack
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.flags.fin == 1
tcp.flags.reset == 1
```

When selecting a packet, expand Transmission Control Protocol and check:

- Source Port / Destination Port.
- Flags and which flags are set simultaneously.
- Sequence Number and Next Sequence Number.
- Acknowledgment Number.
- TCP Segment Len.
- Window size value and Window Scale if negotiated.
- TCP options such as MSS, SACK, Timestamp.
- Relative time or delta time from the previous packet.

Wireshark may annotate packets with labels like `TCP Retransmission`, `Dup ACK`, or `Previous segment not captured`. These analyses depend on the capture; if the capture dropped packets or saw only one side, labels may reflect missing data at the observation point rather than path errors.

## 15. tcpdump: Capturing and Reading Basic Timelines

On Linux, capture a TCP conversation by host and port:

```bash
sudo tcpdump -nn -i any 'host 198.51.100.20 and tcp port 443' -s 0 -w tcp-session.pcap
```

Read sequence/ACK details directly in verbose text output:

```bash
sudo tcpdump -nn -tttt -vvv 'host 198.51.100.20 and tcp port 443'
```

Useful options:

- `-nn`: do not resolve addresses and ports to names.
- `-i any`: capture across interfaces supported by the platform.
- `-tttt`: print human-readable date/time timestamps.
- `-vvv`: increase detail level.
- `-s 0`: capture full packets instead of a short snap length.
- `-w`: write PCAP for later analysis.

Capturing full payloads can store sensitive data. Choose snap length, interface, filter, and retention based on investigation needs and data policies.

## 16. Why Can Captures Be Misleading?

A packet capture is not a perfect record of every application event or every packet on the wire. Several factors contribute:

- **Capture point:** packets may be captured before/after NAT, firewalls, or tunnels.
- **Packet loss during capture:** busy hosts or insufficient capture buffers can drop packets.
- **Offloads:** TSO/GSO/GRO can make packets look larger or coalesced on the host.
- **Checksum offload:** outbound captures may show incomplete checksums because the NIC computes them later.
- **Clocks/timestamps:** clocks between two machines can skew; timestamps within a single capture are usually more reliable for relative ordering.
- **Encryption:** TLS hides application contents while still exposing transport metadata such as addresses, ports, flags, and approximate sizes.
- **Retransmissions:** the same sequence space range can appear multiple times; do not count every packet as new payload.

If a host capture shows a TCP segment larger than MSS, check offloads before concluding packets exceeded MTU on the wire. If outbound packets show bad checksums, check checksum offload and capture point.

## 17. Reading Incident Indicators on a Timeline

| Symptom | Possible interpretation | What to check next |
|---|---|---|
| Repeated SYN, no SYN-ACK | Server not responding, packet/response dropped, or blocked by backlog/policy | Both-end captures, firewall, listener, and routing |
| SYN-ACK reaches client, no final ACK | Client did not receive/send ACK or capture missed one direction | Client-side capture, NAT, and packet loss |
| ACK number stalls while new segments arrive | Gap in byte stream or receiver cannot advance cumulative ACK | Sequence ranges, duplicate ACKs, and SACK |
| Retransmissions appear | Sender did not get timely ACK or saw loss signal | RTO, duplicate ACKs, congestion, and capture loss |
| ACK advances by payload length | Receiver acknowledged additional contiguous bytes | Cross-check Seq, Len, and Ack |
| FIN followed by ACK | One side closed send direction gracefully | Check FIN in reverse direction and app cleanup |
| Unexpected RST | Connection reset by endpoint or middlebox | Identify RST sender, timing, and app/firewall logs |
| FIN yet app still sends reverse direction | Valid TCP half-close may be occurring | Check protocol state and peer FIN |
| Full TCP ACK yet app times out | Bytes reached TCP stack, but app has not processed or finished response | Parser logs, workers, deadlines, and application ACK |

Never infer a single cause from one flag. For example, RST can come from a server with no listener, an application aborting a socket, or a firewall injecting a reset. Combine captures from both sides with logs and process state.

## 18. Distinguishing Transport ACK from Application ACK

Some application protocols send messages named `ACK`, `OK`, or responses confirming a request. These are application-level acknowledgments, distinct from TCP ACK.

| ACK type | What does it confirm? | What is not guaranteed |
|---|---|---|
| TCP ACK | Contiguous byte stream received up to prior to the ACK number at the TCP layer | Application parsed data, saved to database, or completed work |
| Application ACK | Per protocol definition, request received or processed up to a specified state | No guarantees beyond defined semantics; requires retry/idempotency design |
| UDP custom ACK | Peer sent a reply datagram acknowledging per application protocol | UDP does not guarantee the ACK datagram arrives; it may be lost, duplicated, or reordered |

For example, a server can TCP-ACK an entire request as soon as bytes land in the receive buffer, before parsing JSON and calling the database. If the database fails, TCP ACK already happened. If business logic needs confirmation of commit, the server must send an application response after committing.

## 19. Common Misconceptions

- **“A SYN-ACK packet means the connection is complete.”** The client still has to send the final ACK to complete the standard handshake.
- **“Sequence numbers count packets.”** They count byte positions; SYN and FIN also consume one sequence number.
- **“ACK confirms the application processed the request.”** TCP ACK confirms bytes at the transport layer, not business processing.
- **“Every data segment needs its own ACK.”** Delayed ACK, cumulative ACK, and piggyback ACK can combine acknowledgments.
- **“Duplicate ACKs always prove packet loss.”** They can indicate a gap/reordering or capture effects; check sequence/SACK and both-end packets.
- **“PSH marks the end of a message.”** PSH does not replace application framing.
- **“FIN closes both directions immediately.”** FIN closes the sender's send direction; the peer can keep sending until it closes the reverse direction.
- **“RST is just a fast FIN.”** RST resets state rather than performing an orderly teardown.
- **“TIME_WAIT is always a bug.”** It is a normal TCP state after active close, protecting future connections.
- **“UDP also has SYN/ACK/FIN.”** The UDP header has none of these TCP flags; any ACK/heartbeat in UDP is application semantics.
- **“Packet captures show exact send/recv calls.”** TCP can split/coalesce bytes; offloads and capture loss also alter the view compared to the application.

## 20. Key Takeaways

Read a TCP session chronologically by identifying the tuple, separating both directions, and tracking SYN/SYN-ACK/ACK, sequence numbers, acknowledgment numbers, and payload lengths. Sequence numbers count bytes; the ACK number is the next byte expected by the receiver. ACKs confirm bytes at the TCP layer rather than confirming application request processing. Duplicate ACKs, SACK, and retransmissions highlight gaps or loss signals, but capture point and capture packet loss must be taken into account.

FIN closes one send direction gracefully and consumes one sequence number; both sides normally exchange FIN/ACK before completing teardown. RST abruptly resets the connection and requires identifying its originator. UDP has no handshake, ACK, FIN, or RST in its transport header. Combine Wireshark/tcpdump with application logs to distinguish transport delivery, message processing, and business outcomes.
