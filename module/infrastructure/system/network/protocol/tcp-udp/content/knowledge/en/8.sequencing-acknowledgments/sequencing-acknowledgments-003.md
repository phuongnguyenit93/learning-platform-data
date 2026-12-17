# Cumulative ACK and the Next Expected Byte

TCP provides applications with an ordered byte stream. To preserve that order as data is divided into multiple segments and transmitted over the network, TCP numbers each byte in the stream. The receiver sends an ACK to inform the sender of the next byte it expects. This acknowledgment method is called **cumulative acknowledgment**.

For example, if the receiver has contiguously received every byte from sequence number 1001 to 1500, the next ACK usually carries the value 1501. The number 1501 is not a segment ID; it indicates the next byte to be received. If a segment of data is missing while later bytes have already arrived, the cumulative ACK stays fixed at the missing position.

In the NETWORK_PROTOCOL_TCP_UDP module, understanding cumulative ACK helps explain how TCP detects data loss, retransmits segments, handles out-of-order data, and maintains a reliable byte stream. After this lesson, you will be able to read sequence numbers and acknowledgment numbers, calculate acknowledged bytes, recognize duplicate ACKs, explain SACK, and analyze packet traces.

## 1. TCP Numbers Bytes, Not Segments

Each transmission direction of a TCP connection has its own 32-bit sequence number space. During the handshake, both endpoints choose an Initial Sequence Number (ISN). This number does not necessarily start at 0 or 1; it is chosen according to the operating system's mechanism and may differ across connections.

SYN consumes one sequence number position. Therefore, if the client sends SYN with sequence number 1000, its first data byte typically starts at 1001. The server also has its own ISN for the server's sending direction.

The TCP header has two fields to distinguish:

- **Sequence Number:** the sequence number of the first data byte in the segment in the sending direction. For a SYN or FIN segment, that control flag also consumes one sequence number position.
- **Acknowledgment Number:** when the ACK flag is set, this field indicates the next byte the ACK sender expects from the peer. In other words, all bytes before this number in the contiguous stream have been acknowledged.

A single segment can carry data and an ACK simultaneously. Because TCP is full-duplex, each endpoint sends sequence numbers for its own direction while sending acknowledgment numbers confirming the opposite direction.

~~~text
Direction A -> B: Sequence Number numbers the bytes A sends
Direction B -> A: B's Acknowledgment Number confirms the bytes A sent

A sends: Seq = 1001, Len = 500
         bytes 1001 to 1500

B replies: Ack = 1501
           "The next byte I expect is 1501"
~~~

You should not interpret ACK 1501 as acknowledging a specific packet. A single ACK can acknowledge multiple segments that arrived contiguously, and a data segment can be acknowledged by an ACK that arrives later.

## 2. Calculating the Next Expected Byte

For a standard data segment, if the segment starts at sequence number S and carries L bytes of data, the next byte after the segment is:

~~~text
Next byte = S + L
~~~

For example:

| Segment | Sequence Number | Data Length | Byte Range Carried | Cumulative ACK After Contiguous Receipt |
|---|---:|---:|---|---:|
| 1 | 1001 | 500 | 1001–1500 | 1501 |
| 2 | 1501 | 500 | 1501–2000 | 2001 |
| 3 | 2001 | 300 | 2001–2300 | 2301 |

Suppose the receiver already has contiguous data up through byte 1500. Upon receiving the full second segment, the ACK advances to 2001. Upon receiving the full third segment, the ACK advances to 2301.

If a segment carries no data but has SYN or FIN, that control flag consumes one sequence number position. Therefore:

- A SYN with sequence number S is acknowledged with ACK S+1.
- A FIN with sequence number S is acknowledged with ACK S+1.
- A segment carrying no data and having no SYN/FIN does not advance the sequence number merely because it was sent.

Sequence numbers are 32-bit integers and wrap around modulo 2^32. When analyzing a long connection, you cannot compare sequence numbers like ordinary integers across the wraparound point; TCP uses sequence number comparison based on distance in circular space.

## 3. Cumulative ACK Acknowledges a Contiguous Byte Range

Cumulative ACK indicates that all bytes preceding the acknowledgment number have been received in contiguous order. This is the core mechanism allowing TCP to deliver an ordered byte stream to the application.

Suppose the sender transmits three segments:

~~~text
Segment A: Seq 1001, Len 500  -> bytes 1001–1500
Segment B: Seq 1501, Len 500  -> bytes 1501–2000
Segment C: Seq 2001, Len 500  -> bytes 2001–2500
~~~

If all three segments arrive in order, the receiver can cumulatively acknowledge up to the final byte:

~~~text
ACK = 2501
~~~

ACK 2501 means the receiver has all bytes up through 2500 and is waiting for byte 2501. It does not mean the receiver only just processed Segment C; this ACK covers the entire contiguous data range preceding it.

Cumulative ACK is beneficial because the sender does not need to receive a separate ACK for every segment. One advancing ACK can acknowledge multiple segments at once, reducing control packet overhead and letting the sender know what range of data has been received.

An ACK can also be combined with data in the opposite direction. For example, a server sending a response can place the acknowledgment number in its data segment instead of always emitting a separate ACK-only segment. This practice is commonly called piggybacking.

## 4. What Happens When Data Arrives Out of Order?

TCP can receive segments in an order different from their send order because packets take different network paths or experience delays. The receiver can store early-arriving data in an out-of-order buffer, but the byte stream delivered to the application must remain contiguous.

Suppose Segment B is lost, while Segment C arrives:

~~~text
Sender                                        Receiver
  |                                             |
  | Seq 1001, Len 500                           |
  |-------------------------------------------->|
  |                                             | receives bytes 1001–1500
  | ACK 1501                                    |
  |<--------------------------------------------|
  |                                             |
  | Seq 1501, Len 500 (lost)                    |
  |-------------------- X                       |
  |                                             |
  | Seq 2001, Len 500                           |
  |-------------------------------------------->|
  |                                             | out-of-order data arrives
  | ACK 1501 (duplicate ACK)                    |
  |<--------------------------------------------|
~~~

The receiver is still missing byte 1501. Therefore, the cumulative ACK stays at 1501 even though bytes 2001–2500 have arrived. If subsequent segments continue to arrive, the receiver may send additional ACKs carrying the same value 1501.

When the segment containing bytes 1501–2000 is retransmitted and successfully received, the gap is filled. If the later data was held in the buffer, the ACK can jump straight to 2501:

~~~text
Sender retransmits: Seq 1501, Len 500
Receiver has contiguous bytes 1001–2500
New ACK: 2501
~~~

This is why the cumulative ACK can remain unchanged for a period and then jump forward by many bytes at once when the hole is filled.

## 5. What Is a Duplicate ACK?

A **duplicate ACK** is an ACK that repeats the same acknowledgment number, typically appearing when the receiver gets new data beyond a missing byte range. Repeated ACKs tell the sender that the receiver is still waiting for the same next byte.

For example, the receiver has acknowledged through 1500, so the ACK is 1501. Next, it receives segments starting at 2001, 2501, and 3001 while the segment starting at 1501 has not arrived. It may send multiple ACKs with the same value 1501:

| Event at Receiver | Cumulative ACK | Meaning |
|---|---:|---|
| Contiguously received bytes through 1500 | 1501 | Waiting for byte 1501 |
| Received bytes 2001–2500 out of order | 1501 | Still missing bytes 1501–2000 |
| Received bytes 2501–3000 out of order | 1501 | Gap not yet filled |
| Received bytes 3001–3500 out of order | 1501 | Continue waiting for byte 1501 |
| Received bytes 1501–2000 again | 3501 | Data contiguous through byte 3500 |

In the classic fast retransmit mechanism, the sender typically uses three consecutive duplicate ACKs as a strong signal that a segment was lost and retransmits without waiting for the retransmission timeout to expire. This is a TCP algorithm heuristic, not absolute proof: segments may arrive out of order without being lost, and modern recovery algorithms may use additional information.

Duplicate ACKs can occur due to:

- A segment being lost in transit.
- Segments arriving out of order due to latency or path changes.
- Some network devices altering packet ordering.
- The receiver sending repeated ACKs when receiving out-of-order data.

Therefore, when you see duplicate ACKs, inspect the missing segment, out-of-order segments, and retransmissions before concluding there is packet loss.

## 6. SACK Supplements Information Beyond Cumulative ACK

Cumulative ACK only indicates the first missing next byte. It does not on its own fully describe which out-of-order data ranges the receiver already holds. TCP can use **Selective Acknowledgment (SACK)** to report received byte blocks lying beyond a gap.

For example, the receiver is waiting for byte 1501 but has received bytes 2001–3000. The cumulative ACK remains 1501; the SACK option can report that block 2001–3001 has arrived:

~~~text
Cumulative ACK = 1501
SACK block      = [2001, 3001)

Meaning:
- Byte 1501 is still the next expected byte.
- Bytes 2001 to 3000 have been received.
- Range 1501 to 2000 is still missing.
~~~

Both endpoints negotiate SACK capability in SYN during the TCP handshake. If supported and enabled, the receiver can include one or more SACK blocks in the TCP options of an ACK. SACK does not replace the cumulative acknowledgment number; it supplements it with information about ranges received out of order.

This information helps the sender choose retransmissions more accurately. Instead of resending all data not yet cumulatively acknowledged, the sender can focus on the missing intervals. SACK is especially useful when multiple segments are lost within the same transmission window.

| Mechanism | Information the Sender Receives |
|---|---|
| Cumulative ACK | The next byte the receiver expects; all prior bytes have been contiguously received |
| Duplicate ACK | Cumulative ACK has not advanced; there may be out-of-order data or packet loss |
| SACK | Out-of-order byte ranges that the receiver has successfully received |

SACK does not deliver data to the application out of order by itself. TCP still must fill the gaps and reconstruct a contiguous byte stream before delivering that data to the application.

## 7. ACK Is Not the Same as Receive Window and Congestion Control

The TCP header contains a Window field alongside Sequence Number and Acknowledgment Number. These three pieces of information serve different purposes:

- **ACK number:** indicates the next expected byte.
- **Receive Window (rwnd):** advertises how much additional data the receiver can currently accept into its buffer.
- **Congestion Window (cwnd):** limits how much data the sender is allowed to put into the network according to the congestion control algorithm; this is internal sender state, not a cwnd field in the TCP header.

An advancing ACK shows that contiguous data has arrived. The advertised window indicates current receive capacity. Congestion control adjusts the sending rate based on signals about network conditions. You should not read the ACK number as a direct measure of network speed or capacity.

If the receiver advertises a receive window of 0, the sender may have to pause normal data transmission and use zero-window probes per TCP rules to check when the window reopens. This state differs from duplicate ACKs caused by a missing sequence number range.

## 8. When Is an ACK Sent?

TCP does not mandate sending an ACK-only segment for every data segment received. Implementations may use delayed ACK to wait for a short interval, or combine the ACK with a data segment sent in the reverse direction.

Some common principles:

- An ACK can acknowledge multiple segments that arrived contiguously.
- When out-of-order data exists, the receiver typically sends repeated ACKs to report the missing byte.
- An ACK can be piggybacked with data in the reverse direction.
- If an ACK is lost but a newer cumulative ACK arrives, the sender can still know that earlier data was received.
- If no advancing ACK arrives within the required time, the sender can retransmit according to loss detection mechanisms.

Delayed ACK is a performance optimization. It does not mean TCP delays acknowledgments indefinitely or skips data loss detection. Specific timing and ACK policies depend on the TCP stack and transmission conditions.

## 9. ACK and Retransmission: Example Reading a Stream

Suppose the sender begins sending data from sequence number 1001, each segment carrying 500 bytes. The second segment is lost:

~~~text
Client -> Server: Seq=1001 Len=500  (arrives)
Server -> Client: Ack=1501

Client -> Server: Seq=1501 Len=500  (lost)
Client -> Server: Seq=2001 Len=500  (arrives out of order)
Server -> Client: Ack=1501          (duplicate ACK)

Client -> Server: Seq=2501 Len=500  (arrives out of order)
Server -> Client: Ack=1501          (duplicate ACK)

Client -> Server: Seq=3001 Len=500  (arrives out of order)
Server -> Client: Ack=1501          (duplicate ACK)

Client -> Server: Seq=1501 Len=500  (retransmission)
Server -> Client: Ack=3501          (ACK advances)
~~~

When the ACK advances from 1501 to 3501, the sender knows contiguous data through byte 3500 has been received. If the receiver buffered the out-of-order segments, it can deliver the entire contiguous range to the application in proper order.

In practice, recovery algorithms such as Reno, NewReno, SACK-based loss recovery, and other variants handle multiple segment losses differently. Seeing three duplicate ACKs does not always lead to the same retransmission sequence; also examine SACK, congestion window, retransmission timeout, and connection state.

## 10. Reading Sequence and ACK in Wireshark

In Wireshark, select a TCP packet and expand the Transmission Control Protocol section to inspect:

- Sequence Number (raw or relative).
- Next Sequence Number.
- Acknowledgment Number.
- TCP segment length.
- Window size value.
- TCP options, including SACK if present.

Useful display filters:

~~~text
# View only one TCP stream, replacing N with the stream number
tcp.stream eq N

# Segments carrying data
tcp.len > 0

# Segments with the ACK flag
tcp.flags.ack == 1

# Duplicate ACKs identified by Wireshark
tcp.analysis.duplicate_ack

# Retransmissions identified by Wireshark
tcp.analysis.retransmission

# Out-of-order segments identified by Wireshark
tcp.analysis.out_of_order
~~~

When analyzing:

1. Select the right TCP stream so data from other connections is not mixed in.
2. Record the sequence number and transmission direction of segments.
3. Use the TCP segment length to determine the byte range carried by the segment.
4. Cross-check the acknowledgment number in the reverse direction.
5. Look for repeated ACKs, out-of-order segments, and retransmissions.
6. Check SACK blocks if present; they show which data arrived even when the cumulative ACK has not advanced.
7. Check Window to distinguish missing data from a shrinking or zero receive window.

Wireshark usually displays relative sequence numbers for readability. You can switch to raw sequence numbers in TCP protocol preferences when needing to cross-reference with another tool. Both displays represent the same stream using different reference origins.

## 11. Capturing Packets with tcpdump

On Linux, you can capture a connection by IP and port:

~~~bash
# Capture TCP to a server and display sequence/ACK in absolute form
sudo tcpdump -ni any -S -vv 'host 203.0.113.20 and tcp port 443'
~~~

The `-S` option instructs tcpdump to display absolute sequence numbers instead of relative ones. Use `-vv` to see additional TCP information. If you only need to analyze ACKs and retransmissions, save the capture and open it with Wireshark:

~~~bash
sudo tcpdump -ni any -s 0 -w tcp-ack-trace.pcap 'host 203.0.113.20 and tcp port 443'
~~~

A capture on one side can be affected by network card offloading, such as TSO/GSO/GRO, causing the observed segment sizes or splitting to differ from actual packets on the wire. When you need to determine exactly which packets traversed the wire, consider capturing at a network device or an independent observation point.

## 12. Common Misconceptions

- **ACK number is not a segment sequence number.** It is the next byte number the receiver expects.
- **ACK 1501 acknowledges that bytes before 1501 were contiguously received.** It does not acknowledge just a single segment.
- **TCP numbers bytes in the stream.** A single application `write()` does not necessarily produce a single TCP segment.
- **Duplicate ACKs do not always prove packet loss.** Out-of-order data can also generate repeated ACKs.
- **SACK does not replace cumulative ACK.** It supplements it with out-of-order received byte ranges.
- **A TCP ACK does not prove the application processed the data.** It confirms the bytes arrived at the receiving TCP stack.
- **ACK number and Window have different meanings.** ACK indicates the expected byte; Window advertises additional receive capacity.
- **Sequence numbers can wrap around.** When analyzing long streams, you must consider the circular 32-bit space.

## Self-Check

1. A segment has Seq=5001 and carries 1000 bytes of data. If all data is received contiguously, what is the next ACK?
2. A receiver is sending ACK=7001. It receives a segment with Seq=8001 and Len=500, while bytes 7001–8000 have not arrived. Does the cumulative ACK change? Why?
3. How can duplicate ACKs help TCP detect data loss? Why can't every duplicate ACK be treated as definitive proof of packet loss?
4. The cumulative ACK is 9001 and the SACK block is [10001, 11001). Which byte range is the receiver missing?
5. What two different pieces of information do the ACK number and receive window in the TCP header convey?

**Answer hints:** (1) 6001, because the segment carries bytes 5001–6000. (2) No; the ACK stays 7001 because that is the next missing byte, even though later data can be buffered. (3) Multiple repeated ACKs of the same value can indicate the receiver repeatedly sees data beyond a gap; however, reordering can also produce repeated ACKs. (4) The receiver is still missing bytes 9001–10000; SACK only indicates bytes 10001–11000 have arrived. (5) The ACK number indicates the next expected byte; the receive window indicates how much more data the receiver can currently accept.
