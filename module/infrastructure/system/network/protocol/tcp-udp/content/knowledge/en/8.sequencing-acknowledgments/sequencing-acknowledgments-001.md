# Sequence Numbers Count Bytes Instead of Packets

TCP provides applications with an ordered byte stream. To maintain that order when data is split across multiple segments, arrives out of order, or has to be retransmitted, TCP uses a **sequence number** and an **acknowledgment number**. These two fields describe byte positions in the data stream; they do not number individual packets or individual `send()` calls.

This is a core distinction when reading a packet capture. A single segment may carry hundreds or thousands of bytes; the next segment continues from the byte after the last one. If a segment is lost, TCP can retransmit that exact byte range. An ACK typically acknowledges the next byte the receiver is expecting, so a single ACK can confirm multiple consecutive segments with just one number.

After this lesson, you will be able to:

- Explain that the sequence number indicates the first byte of data in a TCP segment.
- Calculate the sequence number range occupied by a segment based on its payload length.
- Explain why SYN and FIN also consume sequence numbers.
- Read cumulative ACKs and determine the next byte the receiver is waiting for.
- Analyze out-of-order data, duplicate ACKs, and retransmissions.
- Understand why packet boundaries do not match application message boundaries or `send()` calls.

## 1. TCP Transmits a Byte Stream

### 1.1. The Application Sees a Byte Stream

TCP is a connection-oriented protocol that provides a reliable, ordered byte stream. The application sends a sequence of bytes; TCP has the right to split that sequence into multiple segments suited to the MSS, PMTU, send window, and network conditions.

For example, the application calls `send()` three times:

```text
send("HELLO")
send("WORLD")
send("12345")
```

The receiving application sees the byte sequence in the exact order:

```text
HELLOWORLD12345
```

However, TCP does not guarantee that each `send()` produces exactly one segment, nor does it guarantee that each `recv()` returns the data from exactly one `send()` call. TCP may coalesce data from multiple writes, split a single write into multiple segments, or return partial data depending on timing and buffers.

Therefore, if an application needs message boundaries, it must define its own framing, such as a length prefix, a delimiter, or a fixed-size format. Sequence numbers help TCP recover byte order; they do not mark application message boundaries.

### 1.2. Packet, Segment, and Byte Stream Are Different Concepts

In a typical transmission path:

1. The application generates byte data.
2. TCP selects a portion of bytes to place into a TCP segment.
3. IP encapsulates the segment into an IP packet.
4. Ethernet or another link-layer technology encapsulates the packet into a frame for transmission over a hop.

A TCP segment typically resides inside an IP packet, though how a capture displays it can be affected by IP fragmentation, tunnels, and NIC offloading. Regardless of which layer you view, the TCP sequence number still indicates the byte position within the TCP stream.

There is no "packet number" field in the TCP header to number each segment sequentially as 1, 2, 3. TCP uses byte sequence numbers to identify data ranges and detect missing parts.

## 2. Sequence Numbers Number Bytes

### 2.1. The Sequence Number Points to the First Byte of Payload

The **Sequence Number** field in the TCP header is 32 bits wide. When a segment carries data, this value identifies the sequence number of the first byte in the TCP data portion of that segment.

Suppose a connection is synchronized and the byte stream has sequence numbers as follows:

```text
Segment A: Seq=1000, Len=500
Segment B: Seq=1500, Len=300
Segment C: Seq=1800, Len=200
```

Interpretation:

- Segment A carries bytes numbered from 1000 to 1499.
- Segment B carries bytes from 1500 to 1799.
- Segment C carries bytes from 1800 to 1999.

Segment B starts at 1500 because Segment A occupied 500 bytes starting from 1000. Segment C starts at 1800 because Segment B ended at byte 1799.

Simple calculation rule:

\[
Seq_{next} = Seq_{current} + PayloadLength
\]

For a segment carrying only data, the next sequence number equals the current sequence number plus the payload length in bytes. When considering all TCP control flags, you must add one more unit if the segment has SYN or FIN because each of these flags consumes one position in the sequence space.

### 2.2. A Single Segment Can Carry Many Bytes

The sequence number does not increment by one after every packet. It advances by the number of data bytes consumed in the stream.

For example:

| Segment | Sequence number | Payload length | Bytes carried | Next sequence |
|---|---:|---:|---|---:|
| A | 10,000 | 1,000 | 10,000–10,999 | 11,000 |
| B | 11,000 | 1,000 | 11,000–11,999 | 12,000 |
| C | 12,000 | 400 | 12,000–12,399 | 12,400 |

There are only three segments in the example, yet TCP has numbered 2,400 bytes of data. If Segment B is lost, TCP does not need to "wait for packet number 2"; it needs to recover the byte range 11,000–11,999.

### 2.3. Sequence Numbers Are 32 Bits Wide

TCP uses a 32-bit sequence number space, from `0` to `2^32 - 1`. After the maximum value, the sequence number wraps around back to 0 using modulo `2^32` arithmetic.

Therefore, when calculating byte ranges near the wrap-around point, you cannot use unbounded integer addition and ignore the modulus. For example, if a sequence number starts near `0xFFFFFFFF`, the next segment may continue at a small value after wrapping around.

The TCP stack uses modular sequence number comparison rules and window limits to distinguish new data from old data. Applications do not need to handle this wrap-around themselves when using standard sockets; it is a detail of the TCP protocol.

## 3. ISN and Sequence Numbers in the TCP Handshake

### 3.1. Initial Sequence Number

When opening a TCP connection, each endpoint chooses its own **Initial Sequence Number (ISN)**. The ISN is the starting point of the sequence space for the data direction sent by that endpoint.

Suppose:

- The client chooses an ISN of 1000.
- The server chooses an ISN of 7000.

In the three-way handshake:

```text
Client                                             Server
  |                                                  |
  |---- SYN, Seq=1000 ------------------------------->|
  |                                                  |
  |<--- SYN+ACK, Seq=7000, Ack=1001 -----------------|
  |                                                  |
  |---- ACK, Seq=1001, Ack=7001 --------------------->|
  |                                                  |
  |<=========== connection established =============>|
```

SYN consumes one sequence number even without carrying an application payload. Therefore, after the client sends SYN with `Seq=1000`, the first data byte from the client typically starts at sequence number `1001`. Similarly, the server acknowledges the client's SYN with `Ack=1001` and the first data byte from the server starts at `7001`.

### 3.2. Why Does Each Direction Have Its Own Sequence Space?

TCP is full-duplex. The client and server send data independently, so each direction has its own sequence numbers:

- Client → Server: sequence numbers are chosen by the client and advance according to the bytes the client sends.
- Server → Client: sequence numbers are chosen by the server and advance according to the bytes the server sends.

An ACK in one direction acknowledges data received from the opposite direction. For example, `Ack=1501` in a server → client segment acknowledges that the server has contiguously received every byte from the client up through byte 1500 and is waiting for byte 1501.

You should not compare sequence numbers from the two directions as if they belong to the same counter. The ISNs of the two endpoints are chosen independently.

### 3.3. The ISN Does Not Necessarily Start at 0

The ISN is usually not 0. The operating system selects the ISN using a mechanism designed to reduce the chance of mistaking old segments from a previous connection for segments of a new connection and to mitigate certain sequence number spoofing attacks. The value can vary across connections and depends on the TCP stack.

When reading Wireshark, you may see relative sequence numbers starting at 0 or 1 if relative sequence number mode is enabled. This is how Wireshark presents them for readability; the value on the wire is the actual 32-bit number carried in the header.

## 4. SYN and FIN Also Consume Sequence Numbers

### 4.1. SYN Occupies One Position

SYN is used to synchronize the initial sequence number. Even though SYN usually does not carry application data, it consumes one sequence number.

If the client sends `SYN, Seq=5000`, the server responds with `Ack=5001`. The client's first data byte, if sent after the handshake, starts at `5001`.

### 4.2. FIN Also Occupies One Position

FIN signals the end of a sending direction and also consumes one sequence number. Suppose a connection's last data byte is 8999. If the sender has transmitted 9,000 bytes starting from sequence number 0 in a simplified example, the next sequence number is 9000. FIN is sent with `Seq=9000`, and the peer acknowledges it with `Ack=9001`.

FIN does not carry application payload bytes, but it occupies a position in the sequence space so that the receiver can reliably acknowledge the end of the stream.

### 4.3. Formula for Sequence Space Consumed

For any given segment, the sequence space consumed can be calculated as:

\[
Consumed = PayloadLength + SYN + FIN
\]

In this formula, `SYN` equals 1 if the SYN flag is set, and 0 otherwise; the same applies to `FIN`. RST, ACK, PSH, and URG do not consume sequence numbers on their own.

For example:

| Segment | Seq | SYN | FIN | Payload | Sequence space consumed | Next Seq |
|---|---:|---:|---:|---:|---:|---:|
| SYN | 1000 | 1 | 0 | 0 | 1 | 1001 |
| Data | 1001 | 0 | 0 | 500 | 500 | 1501 |
| Data + FIN | 1501 | 0 | 1 | 200 | 201 | 1702 |

The last example shows FIN placed after 200 bytes of data in the same sequence space. The corresponding ACK needs to acknowledge up to the next sequence number of 1702.

## 5. ACK Acknowledges the Next Byte Expected

### 5.1. Cumulative Acknowledgment

The **Acknowledgment Number** field is 32 bits wide. When the ACK flag is set, this value typically represents the **sequence number of the next byte that the receiver expects**. In other words, the ACK contiguously acknowledges all bytes preceding that value in the sequence space.

For example, the server sends `Ack=2500` to the client. This means the server has contiguously received data up through byte 2499 and is waiting for the next byte, 2500.

ACK is cumulative: an advancing ACK can acknowledge multiple preceding bytes or segments. It is not the identifier of the last packet received.

### 5.2. Example of Per-Segment ACKs

Suppose the client sends three consecutive segments:

```text
Client -> Server
  Seq=1000, Len=500   (bytes 1000-1499)
  Seq=1500, Len=500   (bytes 1500-1999)
  Seq=2000, Len=300   (bytes 2000-2299)
```

If the server receives all of them intact and in order, the ACK can advance as follows:

| Contiguously received data | Next ACK |
|---|---:|
| Up through byte 1499 | 1500 |
| Up through byte 1999 | 2000 |
| Up through byte 2299 | 2300 |

The server may send one ACK per segment, or coalesce acknowledgments depending on the delayed ACK algorithm and network conditions. Therefore, three segments do not guarantee exactly three ACK packets.

### 5.3. ACKs Can Be Piggybacked

Because TCP transmits bidirectionally, a segment carrying data from the server to the client can also carry an ACK acknowledging data the client has sent. This approach is called a **piggyback ACK**.

For example, the client sends a request; the server sends a response and simultaneously sets the ACK to acknowledge the received request bytes. As a result, the server does not necessarily have to send a separate ACK segment for every piece of data received.

An ACK can be sent separately when there is no reverse-direction data to transmit, or combined with reverse-direction data. This causes the number of observed ACK packets to not necessarily match the number of data segments.

## 6. When Data Arrives Out of Order

### 6.1. The Receiver Holds Out-of-Order Data

IP can route packets over different paths or subject them to different processing times, causing TCP segments to arrive at the destination out of their send order. A TCP receiver can store later-arriving bytes in an out-of-order buffer while waiting for the missing byte range.

Suppose the client sends:

```text
Seq=1000, Len=500  -> bytes 1000-1499
Seq=1500, Len=500  -> bytes 1500-1999
Seq=2000, Len=500  -> bytes 2000-2499
```

However, the second segment is lost; the receiver receives the first and third segments. The receiver already has bytes 1000–1499 and 2000–2499, but is still missing bytes 1500–1999. Therefore, the cumulative ACK remains `1500`.

### 6.2. Duplicate ACK

If the receiver continues receiving segments with sequence numbers greater than the byte it is waiting for, it can send ACKs again with the same value. This repeated ACK is commonly called a **duplicate ACK**.

For example:

```text
Client -> Server: Seq=1000, Len=500
Server -> Client: Ack=1500

Client -> Server: Seq=2000, Len=500   (range 1500-1999 has not arrived)
Server -> Client: Ack=1500            (duplicate ACK)

Client -> Server: Seq=2500, Len=500
Server -> Client: Ack=1500            (another duplicate ACK)
```

A duplicate ACK informs the sender that the receiver is still waiting for the same first missing byte. This can be a sign of segment loss or out-of-order delivery; not every duplicate ACK proves a packet was lost, as segments may simply have been reordered.

### 6.3. When the Missing Range Arrives

When the receiver eventually receives bytes 1500–1999, it can merge that range with the stored out-of-order data. If it now has contiguous bytes up through 2499, the cumulative ACK can jump straight to `2500`.

The key point is that ACK acknowledges contiguous bytes from the start of the unacknowledged region. Once the gap is filled, a single new ACK can acknowledge multiple segments that arrived earlier.

### 6.4. SACK Adds Out-of-Order Information

If both endpoints have negotiated SACK, the receiver can send SACK blocks to indicate out-of-order byte ranges that have been received. In the example above, the cumulative ACK remains `1500`, while SACK can report that the range `2000–2499` has arrived.

SACK helps the sender pinpoint the exact missing range and avoid unnecessarily retransmitting ranges the receiver has already buffered. However, the cumulative ACK remains the marker for the next expected byte; SACK does not replace that meaning.

## 7. Retransmission Reuses the Byte Sequence Numbers

### 7.1. Retransmitting a Lost Byte Range

If the sender receives sufficient loss signals or times out waiting for an ACK, TCP can retransmit the data. The retransmitted segment carries the sequence number corresponding to the byte range that needs recovery.

For example, the original segment `Seq=1500, Len=500` is lost. When retransmitting, the sender can resend the range `1500–1999`. It does not assign a new sequence number to the copy, because these are still the exact same bytes in the stream.

That is why a packet capture can show two segments with the same sequence number and payload length. One segment is the initial transmission, and the other is the retransmission.

### 7.2. Retransmission Timeout and Fast Retransmit

TCP has several ways to detect data loss:

- **Retransmission Timeout (RTO):** if an ACK does not arrive within a calculated time interval, the sender retransmits unacknowledged data.
- **Fast retransmit:** multiple consecutive duplicate ACKs can suggest a missing range; the sender may retransmit before the RTO expires.
- **SACK-based recovery:** when SACK is available, the sender uses information about received blocks to identify missing ranges and plan retransmissions more efficiently.

Algorithm details depend on the deployed TCP congestion control and loss recovery mechanisms. You should not look at a single duplicate ACK and conclude with certainty that a retransmission occurred; examine the sequence range, subsequent ACKs, and timing between packets.

### 7.3. ACK After Retransmission

When the receiver receives the missing byte range again, the cumulative ACK can advance past both that range and any previously buffered out-of-order bytes.

For example, the receiver already had bytes 2000–2499 but was missing 1500–1999. When the retransmission of range 1500–1999 arrives, the ACK can jump from 1500 to 2500. A single ACK has acknowledged 1,000 contiguous bytes, even though the data arrived across multiple segments and at different times.

## 8. Sequence Numbers, ACKs, and Data Size

### 8.1. MSS Is Not a Packet Count

MSS is the maximum amount of TCP data a peer advertises it can receive in a single segment under baseline conditions. The sender must also consider PMTU, IP/TCP options, and other constraints. When an application sends a 10,000-byte buffer, TCP may split it into multiple segments, usually with payloads not exceeding the effective MSS.

For example, if the MSS is 1460 bytes, a 4,000-byte stream can be divided into segments with payloads of 1460, 1460, and 1080 bytes. The sequence number advances according to the payload size:

| Segment | Payload | Sequence number |
|---|---:|---:|
| 1 | 1460 | 10000 |
| 2 | 1460 | 11460 |
| 3 | 1080 | 12920 |

This is an illustrative segmentation example; actual segmentation also depends on MSS/PMTU, congestion window, receive window, delayed ACK, offloading, and send scheduling.

### 8.2. Packet Captures Can Show Unusually Large Segments

Offload features such as TSO (TCP Segmentation Offload) on the sender side or GRO/LRO on the receiver side can cause a packet capture on a host to display a data unit larger than the segments that actually appeared on the wire. The NIC or kernel may perform splitting or coalescing at a point different from the capture point.

When analyzing sequence numbers and payload lengths, you need to know where the capture was taken. If you suspect offloading is making results hard to read, you can capture on an external network device or check the NIC's offload state in a test environment.

### 8.3. An ACK Does Not Confirm the Application Has Processed the Data

A TCP ACK indicates that the TCP receiver has contiguously received the corresponding bytes into its stack/buffer according to TCP rules. It does not prove that the destination application has read them, written them to disk, or successfully completed business processing.

If the application needs processing confirmation at the business layer, it must send a separate application-layer response or acknowledgment. You should not use TCP ACKs as a substitute for transaction confirmation or durable storage confirmation.

## 9. Reading Sequence Numbers and ACKs in Wireshark

### 9.1. Fields to Observe

Select a TCP segment in Wireshark and examine these fields:

- **Sequence Number:** the first byte of payload in the segment; if the segment has SYN/FIN, that flag also consumes sequence space.
- **Acknowledgment Number:** the next byte the ACK sender expects from the peer, when the ACK flag is set.
- **TCP Segment Len:** the number of decoded TCP payload bytes in the segment.
- **Next Sequence Number:** the sequence number after accounting for payload and SYN/FIN.
- **Duplicate ACK / Retransmission / Out-of-Order:** analysis labels inferred by Wireshark from the observed packets.

Wireshark usually enables relative sequence numbers for readability. You can disable this in TCP protocol preferences if you need to inspect the 32-bit values on the wire. Retransmission or out-of-order labels are heuristic analyses based on the capture; captures with missing packets or poorly placed observation points can cause labels to inaccurately reflect network causes.

### 9.2. Useful Display Filters

```text
tcp
tcp.stream eq 0
tcp.seq == 1000
tcp.ack == 1500
tcp.analysis.retransmission
tcp.analysis.duplicate_ack
tcp.analysis.out_of_order
```

Replace the stream number and sequence/ACK with actual values. Field names or analysis capabilities may vary across Wireshark versions.

### 9.3. Workflow for Analyzing a Data Gap

1. Select the correct TCP stream to view only one connection.
2. Identify the send direction and the initial sequence number of the data.
3. Record the payload lengths of consecutive segments.
4. Look for missing sequence number ranges or segments with the same byte range being resent.
5. Check whether the ACK remains fixed at the first missing byte.
6. If SACK is used, read the blocks to see which out-of-order ranges have arrived.
7. Check retransmission timing, RTO/duplicate ACKs, and packets missing from the capture.
8. Compare captures at both endpoints if needed to determine whether a packet was lost in transit or only dropped at the capture point.

You should not infer packet loss solely from non-contiguous sequence numbers in a single capture. A packet might not have been captured, might have been coalesced/split by offloading, or might have been observed on an interface that does not see all paths.

## 10. Comprehensive Example

Suppose the client has ISN 5000 and sends 1,200 bytes of data after the handshake. The server has ISN 9000. The segmentation is illustrated as follows:

```text
Client -> Server
  SYN       Seq=5000
  Data #1   Seq=5001, Len=500     bytes 5001-5500
  Data #2   Seq=5501, Len=500     bytes 5501-6000
  Data #3   Seq=6001, Len=200     bytes 6001-6200

Server -> Client
  SYN+ACK   Seq=9000, Ack=5001
  ACK       Seq=9001, Ack=5501
  ACK       Seq=9001, Ack=6201
```

Suppose Data #2 is lost while Data #3 reaches the server. The server may continue sending `Ack=5501` because the next expected byte is 5501; if SACK has been negotiated, the server can also report that range 6001–6200 has been received. When Data #2 is retransmitted, the server can reassemble the data and the ACK advances to 6201.

Next, the server sends 300 bytes of response starting at sequence 9001. The last byte is 9300, so the ACK from the client for the server → client direction can be `Ack=9301` after contiguously receiving the entire response.

The numbers in the example assume no other data and do not yet account for FIN. When the server ends its sending direction, FIN can use `Seq=9301`; the client acknowledges with `Ack=9302`. This example shows that sequence numbers advance by payload bytes, while SYN and FIN each consume one additional position.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| Sequence number is a packet sequence number | It identifies the first byte position in the TCP stream, not a packet count. |
| Each `send()` creates one TCP segment | TCP can split or coalesce data; API call boundaries are not preserved. |
| ACK=2000 means packet 2000 was received | ACK=2000 means expecting byte with sequence number 2000; all prior bytes have been contiguously acknowledged. |
| A 500-byte segment increments sequence by 1 | Sequence space advances by 500 for payload, plus 1 if the segment has SYN or FIN. |
| SYN and FIN do not affect sequence numbers because they carry no payload | Each SYN/FIN flag consumes one sequence number. |
| Duplicate ACK always proves packet loss | It can be caused by data loss or out-of-order delivery; also examine SACK and subsequent packets. |
| Retransmissions receive new sequence numbers | Retransmissions reuse the sequence number of the resent byte range. |
| TCP ACK means the application has processed the data | ACK confirms the TCP receiver received the bytes; the application may not have read or processed them yet. |
| Wireshark showing sequence starting at 0 means packets on the wire have Seq=0 | Wireshark may be displaying relative sequence numbers; check decoding preferences. |

## 12. Self-Check

**Scenario 1:** A segment has `Seq=3000` and a 700-byte payload. What sequence number will the next in-order segment start at?

**Hint:** The segment occupies bytes 3000–3699. The next sequence number is `3000 + 700 = 3700`.

**Scenario 2:** The server sends `Ack=8001`. What does that mean?

**Hint:** The server has contiguously received bytes up through 8000 from the peer and is waiting for byte 8001. ACK is not a packet sequence number.

**Scenario 3:** The client sends SYN with `Seq=12000`. What sequence number does the first data byte after the handshake have?

**Hint:** SYN consumes one sequence number, so the first byte typically starts at 12001.

**Scenario 4:** A receiver receives `Seq=5000, Len=400`, then receives `Seq=4800, Len=200`. If earlier bytes have already been acknowledged and the two ranges are adjacent, how far can the cumulative ACK advance?

**Hint:** The second segment fills range 4800–4999, while the first segment contains 5000–5399. Once both are contiguously available, the ACK can advance to 5400.

**Scenario 5:** Wireshark shows two segments with the same `Seq=10000` and the same payload length. What phenomenon could this be?

**Hint:** It could be a retransmission of the same byte range. Check the time between the two transmissions, ACKs, duplicate ACKs, and Wireshark analysis labels.

## Conclusion

TCP numbers bytes in the data stream rather than numbering packets. A segment's sequence number identifies the first byte; the payload length determines the byte range the segment occupies. SYN and FIN each consume one sequence number. Cumulative ACK indicates the next byte the receiver is expecting, so a single ACK can acknowledge multiple consecutive segments. When data is lost or arrives out of order, duplicate ACKs, SACK, and retransmissions help TCP recover the exact byte range. Mastering this counting model is the foundation for reading TCP streams and diagnosing packet loss, reordering, or retransmissions with Wireshark.
