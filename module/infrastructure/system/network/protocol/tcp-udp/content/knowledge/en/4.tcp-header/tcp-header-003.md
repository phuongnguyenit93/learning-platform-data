# Sequence Number and Acknowledgment Number

## Lesson Objectives

After this lesson, you will be able to:

- Explain how Sequence Number numbers bytes in a TCP stream.
- Identify the meaning of the Initial Sequence Number (ISN) and how SYN and FIN consume sequence space.
- Interpret Acknowledgment Number as the position of the next byte the receiver is expecting.
- Calculate sequence and acknowledgment numbers in a simple TCP exchange.
- Distinguish cumulative ACKs from SACK information when data arrives out of order.
- Use `tcp.seq`, `tcp.ack`, and retransmission indicators in Wireshark to analyze connections.

## 1. Why Does TCP Need Sequence Number and Acknowledgment Number?

TCP provides an ordered byte stream between two applications. IP can lose packets, deliver them out of order, or duplicate them; therefore, TCP needs a way to determine which bytes have been sent, which bytes have been received, and which bytes are missing.

Two 32-bit fields in the TCP header fulfill this role:

| Field | Length | Meaning |
|---|---:|---|
| Sequence Number | 32 bits | Sequence number of the first byte in the segment's data section; when the segment carries SYN, this number defines SYN's position in the sequence number space. |
| Acknowledgment Number | 32 bits | When the ACK flag is set, indicates the sequence number of the next byte that the ACK sender expects from the peer. |

TCP numbers **bytes**, not segments or IP packets. If a segment carries 500 bytes of data, the sequence number range occupied by that data spans 500 consecutive numbers. Consequently, TCP can reassemble data arriving across multiple segments into a contiguous byte stream, even when segments arrive out of order.

Sequence Number and Acknowledgment Number are tracked independently in each direction. The client has its own sequence number space; the server also has its own sequence number space. The client's ACKs acknowledge data sent by the server, while the server's ACKs acknowledge data sent by the client.

## 2. Initial Sequence Number and Byte Numbering

When establishing a TCP connection, each endpoint chooses an **Initial Sequence Number (ISN)** for its sending direction. The ISN is the starting point of the sequence number space for that connection. The two endpoints do not need to pick the same value.

The ISN is chosen using a mechanism designed to reduce the chance that old segments from a previous connection are mistaken for data in a new connection. Therefore, in real packet captures, sequence numbers usually do not start at 0 or 1.

Suppose the client chooses an ISN of 1000. The client's first SYN has Sequence Number 1000. SYN occupies one position in the sequence number space, so the first data byte sent after the connection is established will have Sequence Number 1001.

For example, if the client sends 300 bytes of data starting at Sequence Number 1001, the byte range carried in the segment is from 1001 to 1300. The next sequence number is 1301.

~~~mermaid
flowchart LR
    A[SYN: Seq = 1000] --> B[Data: Seq = 1001]
    B --> C[300 bytes: 1001 to 1300]
    C --> D[Next byte: 1301]
~~~

The Sequence Number in the header of a segment with a payload is the sequence number of the first byte in that payload. If a segment carries no data, check the control flags: SYN and FIN still consume one sequence number even though they are not application data bytes.

## 3. What Does Acknowledgment Number Confirm?

When the **ACK** flag is set, the Acknowledgment Number indicates the next byte the receiver is waiting for. This is a cumulative ACK: a value of `N` confirms that the receiver has contiguously received all bytes with sequence numbers smaller than `N` in the corresponding stream.

For example, if the client sends bytes 1001 through 1300 and the server receives all of them, the server sends an ACK with Acknowledgment Number 1301. This value means the server has received up through byte 1300 and is expecting byte 1301.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Data, Seq = 1001, Length = 300
    S-->>C: ACK = 1301
    Note over C,S: Server has contiguously received up to byte 1300
~~~

ACK does not mean the receiving application has read or processed the data. It confirms that the data has been accepted by the receiving TCP stack in stream order. The application may read the data later, and TCP can still acknowledge the data before the application calls a read function.

The Acknowledgment Number field only has acknowledgment meaning when the ACK flag is set. In the initial SYN, the ACK flag is not set so there is no valid acknowledgment from the peer. In SYN-ACK, the ACK flag is set and the Acknowledgment Number acknowledges the client's SYN.

## 4. Calculating Sequence Numbers in the Three-Way Handshake

Suppose:

- The client chooses an ISN of 1000.
- The server chooses an ISN of 5000.

The three-way handshake exchange will have the following values:

| Step | Direction | Flags | Sequence Number | Acknowledgment Number |
|---|---|---|---:|---:|
| 1 | Client → Server | SYN | 1000 | No valid ACK |
| 2 | Server → Client | SYN, ACK | 5000 | 1001 |
| 3 | Client → Server | ACK | 1001 | 5001 |

Interpretation:

1. The client sends SYN with `Seq = 1000`. SYN consumes one sequence number.
2. The server replies with SYN-ACK with `Seq = 5000` and `Ack = 1001`. The server acknowledges the client's SYN and advertises its own ISN.
3. The client sends ACK with `Seq = 1001` and `Ack = 5001`. The client acknowledges the server's SYN.

After the handshake, both directions can send data independently. The first data byte from the client starts at 1001; the first data byte from the server starts at 5001.

~~~mermaid
sequenceDiagram
    participant C as Client (ISN 1000)
    participant S as Server (ISN 5000)
    C->>S: SYN, Seq = 1000
    S->>C: SYN-ACK, Seq = 5000, Ack = 1001
    C->>S: ACK, Seq = 1001, Ack = 5001
    Note over C,S: First data: C sends from 1001; S sends from 5001
~~~

## 5. Calculating ACK During Data Transfer

Suppose after the handshake, the client sends three consecutive segments:

| Segment | Sequence Number | Payload Length | Bytes carried |
|---|---:|---:|---|
| A | 1001 | 400 | 1001–1400 |
| B | 1401 | 300 | 1401–1700 |
| C | 1701 | 200 | 1701–1900 |

If the server receives all three segments in order, the cumulative ACK will be 1901. If the server has only received A and B, the ACK will be 1701 because the next byte it is waiting for is 1701.

Quick calculation rule:

`Next ACK = First Sequence Number not yet received contiguously`

For a single data segment received completely starting at `Seq = S` with `L` bytes of payload, the new cumulative ACK will be `S + L` if all preceding bytes have been received contiguously. When calculating, you must account for any earlier missing bytes; you cannot simply take the latest segment plus its length if the stream has a gap.

An ACK can acknowledge multiple segments at once. For example, if the receiver processes three consecutive segments before sending an ACK, it can send a single ACK for the entire received byte range. This is why the number of observed ACKs does not necessarily equal the number of segments.

## 6. Out-of-Order Data and Duplicate ACKs

IP can cause segments to arrive out of order. TCP buffers out-of-order data and delivers the byte stream to the application only in the correct order.

Suppose the receiver is expecting byte 1501. The next segment arrives carrying bytes 2001–2500 first, while the range 1501–2000 has not arrived yet. The receiver still sends ACK 1501 because that is the first missing byte in the contiguous stream. As more out-of-order segments arrive, the receiver may send multiple ACKs with the same value; these ACKs are commonly called **duplicate ACKs**.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: Seq 1001, Length 500 (arrives intact)
    R-->>S: ACK 1501
    S-xR: Seq 2001, Length 500 (range 1501–2000 missing)
    S->>R: Seq 2501, Length 500 (arrives out of order)
    R-->>S: ACK 1501 (duplicate ACK)
    Note over R: Still waiting for byte 1501 to bridge the stream
~~~

Duplicate ACKs can help the sender recognize that a data range is missing. Under certain conditions, TCP uses them to trigger **fast retransmit**, retransmitting the suspected lost segment without waiting for the retransmission timeout to expire. The exact trigger depends on the TCP algorithm and mechanisms supported by both endpoints.

### Selective Acknowledgment (SACK)

A cumulative ACK only indicates the next missing byte in the contiguous stream. It does not by itself describe all the out-of-order data ranges the receiver already holds. TCP can use the **SACK** option so the receiver can additionally inform the sender of byte blocks received outside the contiguous region.

For example, the receiver is expecting byte 1501 but has already received the range 2001–3000. The cumulative ACK remains 1501; the SACK option can report that the range 2001–3000 has arrived. The sender can thus prioritize retransmitting the missing range rather than resending all subsequent data.

SACK supplements information about received blocks, but it does not replace the meaning of the cumulative Acknowledgment Number. SACK also needs to be negotiated as supported by both endpoints via a TCP option during the handshake.

## 7. SYN and FIN Also Consume Sequence Numbers

Sequence Number does not only count payload. Two important control flags, SYN and FIN, also occupy a position in the sequence number space:

- **SYN** consumes one sequence number to mark the start of the connection.
- **FIN** consumes one sequence number to mark the end of the sending direction of the byte stream.
- Segments carrying only ACK with no payload normally do not advance the sender's Sequence Number.

For example, if one side has sent 300 bytes of data starting at Seq 1001, the next byte is 1301. If that side sends FIN at Seq 1301, the peer acknowledges the FIN with ACK 1302. If FIN is sent after another range of data, you must add all data bytes sent before FIN to determine FIN's position.

FIN closes one direction of the stream; the peer can still send data in the reverse direction until that direction is also closed. Therefore, TCP teardown can occur one direction at a time rather than terminating both directions simultaneously.

## 8. Sequence Number Wrap-Around

Sequence Number and Acknowledgment Number are 32-bit unsigned integers. The sequence number space has 4,294,967,296 values (2 to the power of 32). When transmitted bytes exceed the maximum value, sequence numbers wrap around to 0 modulo 2 to the power of 32.

For example, after sequence number `4,294,967,295`, the next number is `0`. This does not mean old data is confused with new data: TCP uses modular arithmetic comparisons and transmission window limits to distinguish the active data region. Connection management mechanisms also help reduce the risk of old segments lingering long enough to cause confusion.

When viewing a trace, Wireshark may display relative sequence numbers starting at 0 or 1 to make it easier for the reader to follow. Relative displayed values are not necessarily the actual ISN in the header. You can enable or disable the relative sequence numbers option in Wireshark's TCP protocol preferences to compare.

## 9. Reading Sequence and ACK in Wireshark

In Wireshark, select a TCP packet and expand the **Transmission Control Protocol** section to view:

- Sequence Number: sequence number of the first byte in the segment, or the SYN/FIN position if that flag is set.
- Acknowledgment Number: the next byte the packet sender is expecting from the peer, when the ACK flag is set.
- TCP segment Len: number of TCP payload bytes in the segment.
- Flags: identifies SYN, ACK, FIN, and other TCP flags.

Useful display filters:

| Filter | Purpose |
|---|---|
| `tcp` | Display TCP packets. |
| `tcp.flags.syn == 1` | Find segments with the SYN flag. |
| `tcp.seq == 1001` | Find segments with Sequence Number equal to 1001. |
| `tcp.ack == 1301` | Find segments with Acknowledgment Number equal to 1301. |
| `tcp.analysis.duplicate_ack` | Find duplicate ACKs detected by Wireshark. |
| `tcp.analysis.retransmission` | Find segments identified as retransmissions. |
| `tcp.stream == 0` | Filter a specific TCP stream by its index in the capture. |

When analyzing a connection:

1. Find the initial SYN to determine the initiator's ISN.
2. Find the SYN-ACK and check whether ACK equals the initiator's ISN plus 1.
3. Check the final ACK of the handshake to verify that the server's SYN was acknowledged.
4. For segments with payloads, compare Sequence Number and TCP segment Len to calculate the transmitted byte range.
5. Compare the reverse direction's ACK against the next missing byte; if ACKs repeat, inspect out-of-order segments and retransmissions.
6. If SACK is used, read the SACK blocks to see which ranges have arrived even though the cumulative ACK has not advanced.

Do not conclude packet loss from a single duplicate ACK or a single retransmission label. Captures can miss packets due to capture placement, packet drops on the capture host, or network card offloading. Inspect the entire stream and compare with a capture from the other endpoint if possible.

## 10. Common Misconceptions

- **"Sequence Number is the segment's sequence index."** It numbers bytes in the stream; a single segment can carry many bytes and occupy a range of sequence numbers.
- **"ACK 1301 means only byte 1301 is acknowledged."** ACK 1301 contiguously acknowledges all bytes before 1301 and indicates that byte 1301 is the next byte expected.
- **"Both TCP directions share the same set of sequence numbers."** Each direction has its own ISN and sequence number space.
- **"SYN and FIN carry no data so they do not affect Sequence Number."** Each of these flags consumes one sequence number.
- **"ACK means the application has processed the data."** ACK confirms that the receiving TCP stack has accepted the bytes into the stream; it does not confirm that application business logic has completed.
- **"Duplicate ACK always proves a segment was lost."** It may indicate out-of-order delivery or a gap; inspect the related packets before concluding.

## Key Takeaways

TCP numbers each byte using a 32-bit Sequence Number. Each direction of a connection has its own ISN; both SYN and FIN consume one sequence number. When the ACK flag is set, the Acknowledgment Number is the next byte the receiver expects, making ACKs cumulative. When data arrives out of order, ACKs can repeat; SACK supplements information about blocks received out of order. Understanding these two fields helps you read handshakes, calculate byte ranges, identify missing data, and analyze retransmissions in Wireshark.