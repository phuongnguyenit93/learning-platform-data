# Sequence Numbers, ACKs, Loss Detection, and Retransmission

TCP provides a reliable byte stream between two connection endpoints. Applications may send data in multiple write calls, while TCP numbers bytes, splits data into segments, and coordinates with the receiver to detect data that has not yet arrived. If a segment is lost or corrupted, TCP can retransmit the missing bytes; if a segment arrives out of order, TCP can hold that data in a buffer until the gap is filled.

This mechanism relies on **sequence numbers**, **acknowledgment numbers (ACKs)**, the receive buffer, retransmission timers, and loss detection algorithms. Understanding these fields accurately helps read packet captures, explain duplicate ACKs, distinguish timeouts from fast retransmit, and recognize why a TCP connection can be slow even when the link is still up.

This lesson belongs to the **TCP and UDP** chapter in the computer science system foundations track. Learners will trace byte-level sequence numbers, cumulative ACKs, SACK, retransmission timeout (RTO), RTT estimation, receive windows, and congestion windows; then analyze a segment-loss trace and observe connections using tcpdump or Wireshark.

## 1. TCP Provides an Ordered Byte Stream

TCP does not preserve boundaries between application send or write calls. If an application sends twice—once 4 bytes and once 6 bytes—the receiver may read 10 bytes in a single read or in smaller reads. TCP guarantees only byte order within the stream, not that each send corresponds to one segment or one read.

For example, the application sends the string:

~~~text
HELLO_WORLD
~~~

TCP can divide the stream into segments containing different byte ranges. Each segment carries a sequence number so the receiver knows the first byte in that segment's payload. ACK indicates the next byte the receiver is expecting.

~~~mermaid
flowchart LR
    APP["Byte stream from application"] --> TCP["TCP splits into segments"]
    TCP --> NET["IP network"]
    NET --> RX["TCP receives, orders, and checks"]
    RX --> STREAM["Ordered byte stream"]
    STREAM --> APP2["Application receives data"]
~~~

IP may drop, duplicate, or reorder datagrams. TCP uses sequence numbers and ACKs to reconstruct an ordered byte stream for the application, provided the connection can continue and retransmission succeeds.

## 2. Sequence Numbers Number Bytes, Not Segments

The Sequence Number field in the TCP header is 32 bits long. It represents the sequence number of **the first byte in the segment's payload**. Therefore:

- If a segment has a 500-byte payload and sequence number 1000, the segment carries bytes numbered 1000 through 1499.
- The next byte has sequence number 1500.
- The following segment, if carrying contiguous data, can start at sequence number 1500.

~~~mermaid
flowchart LR
    A["Segment 1<br/>SEQ = 1000<br/>500 bytes"] --> B["Segment 2<br/>SEQ = 1500<br/>500 bytes"]
    B --> C["Segment 3<br/>SEQ = 2000<br/>500 bytes"]
~~~

Sequence numbers are 32-bit values, so the sequence space wraps modulo \(2^{32}\). TCP has modular sequence comparison rules and window limits to distinguish new data from old data. Do not compare sequence numbers as ordinary unsigned integers in every case near wrap-around.

### SYN and FIN Also Occupy One Sequence Number Position

SYN and FIN carry no application data bytes, yet each flag consumes one unit in the sequence number space:

- SYN consumes one sequence number when opening a connection.
- FIN consumes one sequence number when closing one half of a connection.
- A segment with an N-byte payload consumes N sequence numbers.
- A pure ACK without SYN, FIN, or payload does not advance the sequence number.

Thus, after sending SYN with sequence number \(x\), the first data byte typically starts at \(x+1\). Similarly, FIN is acknowledged with an ACK equal to the FIN's sequence number plus one.

## 3. Initial Sequence Number and the Three-Way Handshake

Each TCP endpoint chooses an **Initial Sequence Number (ISN)** for its sending direction. The ISN does not have to start at 0; choosing a hard-to-predict ISN reduces the risk of an old segment from a previous connection being mistaken for data in a new connection.

Illustrative example:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: SYN, SEQ=1000
    S-->>C: SYN+ACK, SEQ=7000, ACK=1001
    C->>S: ACK, SEQ=1001, ACK=7001
    Note over C,S: Both directions have synchronized initial sequence numbers
~~~

Explanation:

1. The client sends SYN with ISN 1000. SYN consumes one sequence number.
2. The server acknowledges the client's SYN with ACK=1001, while sending its own SYN with ISN=7000.
3. The client acknowledges the server's SYN with ACK=7001.
4. The client's first data byte can start at SEQ=1001; the server's first data byte can start at SEQ=7001.

Sequence numbers and ACK numbers belong to two independent directions. In a segment from client to server, SEQ describes bytes in the client's sending direction; ACK describes the next byte the client expects from the server.

## 4. ACK Number Is the Next Expected Byte

TCP uses **cumulative acknowledgment**. An ACK number \(N\) means the receiver has contiguously received all bytes before \(N\) in the corresponding data direction and is expecting byte with sequence number \(N\) next.

Example:

- Fully receive bytes 1000 through 1499.
- Returned ACK has value 1500.
- Next receive bytes 1500 through 1999.
- Next ACK has value 2000.

~~~mermaid
sequenceDiagram
    participant A as Sender
    participant B as Receiver
    A->>B: DATA SEQ=1000, LEN=500
    B-->>A: ACK=1500
    A->>B: DATA SEQ=1500, LEN=500
    B-->>A: ACK=2000
~~~

ACK=2000 does not acknowledge only the last segment; it acknowledges all contiguous bytes before 2000 in that direction. Cumulative ACKs let the sender know that a contiguous prefix of the stream has been received.

An ACK does not necessarily get sent immediately after every segment. TCP may delay ACKs briefly, combine acknowledgments for multiple segments, or carry ACKs inside data segments traveling in the reverse direction (*piggybacking*). Specific ACK rules depend on implementation and network conditions.

## 5. Receiving Out-of-Order Data

Suppose the receiver is expecting byte 1500. It receives a segment starting at 2000 before the segment containing byte 1500 arrives:

- The receiver knows bytes 1500–1999 are missing.
- Data from 2000 onward can be held in the out-of-order buffer.
- The cumulative ACK remains 1500 because the contiguous prefix has not yet extended.
- When the gap 1500–1999 arrives, the receiver can merge the buffered data and advance the ACK past the entire contiguous region received.

~~~mermaid
flowchart TD
    WANT["Receiver expecting byte 1500"] --> ARRIVE["Receive segment SEQ=2000"]
    ARRIVE --> GAP["Detect gap 1500-1999"]
    GAP --> BUFFER["Hold data from 2000 onward in buffer"]
    BUFFER --> DUP["Send cumulative ACK = 1500"]
    DUP --> FILL["Segment 1500-1999 arrives"]
    FILL --> MERGE["Merge gap with buffered data"]
    MERGE --> ADVANCE["ACK advances to next unreceived byte"]
~~~

TCP does not deliver out-of-order bytes to the application as if the stream were complete. Out-of-order data is retained until it forms a contiguous byte stream. If buffer space is limited or the application does not read fast enough, the receiver may have to reduce its receive window.

## 6. What Is a Duplicate ACK?

A **duplicate ACK** is an ACK repeating the same ACK number, typically indicating that the receiver is still waiting for the same first missing byte. A common cause is that the receiver received segments beyond a gap.

Example with receiver expecting byte 1500:

| Event | Data Received | Cumulative ACK |
|---|---|---:|
| 1 | Bytes 1000–1499 | 1500 |
| 2 | Segment 1500–1999 lost | No new data arrived |
| 3 | Bytes 2000–2499 arrive early | 1500 |
| 4 | Bytes 2500–2999 arrive early | 1500 |
| 5 | Bytes 3000–3499 arrive early | 1500 |

Repeated ACKs with value 1500 inform the sender that the receiver has seen data after the gap but still cannot acknowledge beyond byte 1499.

A duplicate ACK does not prove with certainty that a segment was lost. The segment may merely be delayed or reordered in the network. TCP must balance detecting loss quickly against avoiding unnecessary retransmissions.

## 7. Fast Retransmit

In traditional TCP algorithms, when a sender receives **three duplicate ACKs** for the same ACK number, it typically infers that the segment containing the missing bytes was likely lost and performs **fast retransmit** without waiting for RTO to expire.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: SEQ=1000, LEN=500
    R-->>S: ACK=1500
    S-xR: SEQ=1500, LEN=500 (lost)
    S->>R: SEQ=2000, LEN=500
    R-->>S: Duplicate ACK=1500 #1
    S->>R: SEQ=2500, LEN=500
    R-->>S: Duplicate ACK=1500 #2
    S->>R: SEQ=3000, LEN=500
    R-->>S: Duplicate ACK=1500 #3
    S->>R: Retransmit SEQ=1500, LEN=500
    R-->>S: ACK=3500
~~~

In the example, the receiver buffered bytes 2000–3499. Once segment 1500–1999 is retransmitted and successfully received, the contiguous prefix becomes 1000–3499, so the ACK can advance to 3500.

Fast retransmit reduces waiting time compared to relying solely on timeouts. However, the three-duplicate-ACK rule is the classic Reno/NewReno description; modern TCP stacks can combine SACK, RACK, timing measurements, and other algorithms to identify packet loss more accurately.

## 8. Selective Acknowledgment (SACK)

Cumulative ACK only indicates the contiguous prefix received. It does not fully describe later data regions that have arrived. **SACK** is a TCP option allowing the receiver to report blocks of bytes received outside the contiguous region.

Example where the receiver is missing bytes 1500–1999 but has received bytes 2000–3499:

~~~text
Cumulative ACK = 1500
SACK block = [2000, 3500)
~~~

The left edge 2000 is the first byte in the received block; the right edge 3500 is the byte immediately following that block. The sender can use SACK information to see exactly which regions arrived and which need retransmission, avoiding resending blocks the receiver already holds.

SACK is typically negotiated using the SACK-Permitted TCP option during the handshake. When enabled, the receiver can send SACK options in subsequent ACKs. SACK does not replace cumulative ACK; it supplements it with information about data received beyond the contiguous prefix.

SACK improves efficiency when multiple segments are lost within the same data window. The sender still needs to manage unacknowledged data, retransmissions, and congestion control state.

## 9. Retransmission Timeout (RTO)

If the sender receives no advancing ACK within the waiting interval, the retransmission timer may expire. The sender triggers a **retransmission timeout (RTO)** and retransmits unacknowledged data according to TCP rules.

RTO is a time-based loss detection mechanism. It is essential when:

- The last segment of a burst is lost so there are no subsequent segments to trigger duplicate ACKs.
- Multiple segments are lost such that duplicate ACKs are insufficient to trigger fast retransmit.
- Returning ACKs are lost or the path temporarily stops making progress.

When a timeout occurs, the sender normally retransmits unacknowledged data and applies backoff so it does not keep injecting load into a troubled path.

~~~mermaid
flowchart TD
    SEND["Send unACKed segment"] --> TIMER["Start / track RTO"]
    TIMER --> ACK{"Advancing ACK before timeout?"}
    ACK -->|"Yes"| UPDATE["Update state, continue sending"]
    ACK -->|"No"| EXPIRE["RTO expires"]
    EXPIRE --> RETX["Retransmit unacknowledged data"]
    RETX --> BACKOFF["Increase wait time via exponential backoff"]
    BACKOFF --> TIMER
~~~

Do not confuse RTO with a fixed round-trip time. RTO is computed from RTT estimates and RTT variance, with bounds and adjustment rules to avoid retransmitting too early or waiting too long.

## 10. RTT Estimation and Computing RTO

**RTT (Round-Trip Time)** is the time from when a sender transmits a segment until it receives the corresponding ACK. RTT varies with network propagation, router queues, routing paths, system load, and many other factors.

TCP maintains these estimates:

- **SRTT:** smoothed average RTT.
- **RTTVAR:** estimated RTT variation.
- **RTO:** waiting duration before considering unacknowledged data likely lost.

One form of the formula described in RFC 6298 is:

\[
RTO=SRTT+\max(G,4\times RTTVAR)
\]

Where \(G\) is the timer clock granularity. When a new RTT sample arrives, SRTT and RTTVAR are updated using weights so they do not overreact to a single sample. Initial values, minimum bounds, and backoff rules are defined in the standard and may have implementation differences.

### Why Use a Smoothed Average?

If measured RTTs are 40 ms, 42 ms, 45 ms, and suddenly 110 ms, using only the latest sample as the timeout would make RTO swing too sharply. SRTT and RTTVAR combine recent history to reflect both the trend and the variance.

### Karn's Algorithm

When a segment is retransmitted, the sender may not know whether the received ACK acknowledges the original transmission or the retransmission. Therefore, Karn's algorithm avoids taking RTT samples from retransmitted segments when the corresponding transmission cannot be disambiguated. If the timestamp option is used appropriately, TCP can gain extra information to distinguish RTT samples.

## 11. Exponential Backoff

If a retransmission timeout still fails to receive an advancing ACK, the sender should not keep retransmitting at the same short interval. TCP applies **exponential backoff**, typically doubling RTO after each consecutive timeout for the same data, up to an implementation limit.

Illustrative example if the initial RTO is 1 second:

| Wait Attempt | Illustrative RTO |
|---:|---:|
| 1 | 1 s |
| 2 | 2 s |
| 3 | 4 s |
| 4 | 8 s |
| 5 | 16 s |

This is an arithmetic example to understand backoff, not a claim that every connection always starts with a 1-second RTO or has no other bounds. The purpose is to slow down retransmissions when the path has not recovered, avoiding making congestion worse.

## 12. RACK and Time-Based Loss Detection

Three duplicate ACKs are a useful signal, but they can be delayed by packet reordering or absent when packet loss occurs at the end of a burst. Some modern TCP stacks use **RACK (Recent ACKnowledgment)** to infer packet loss from the send times and ACK arrival times of subsequently sent data.

General idea:

1. The sender records the transmission timestamp of segments.
2. When receiving an ACK for later-sent data, the sender knows that data traversed the network and reached the receiver.
3. If an older segment remains unacknowledged past an appropriate time threshold, it can be considered lost.
4. The sender retransmits the byte range identified as lost.

RACK can detect loss without strictly depending on three duplicate ACKs. Some implementations combine RACK with Tail Loss Probe (TLP) to probe when the tail of a burst may have been lost and no newer ACKs exist.

Modern loss detection algorithms vary by operating system and configuration. When reading a packet trace, do not assume every retransmission had to be triggered by three duplicate ACKs.

## 13. Receive Window and Flow Control

A TCP receiver advertises a **receive window (rwnd)** to inform the sender how much unacknowledged data the receiver can still accept. This mechanism protects the receive buffer and prevents the sender from transmitting more data than the receiver can process.

If the receiving application reads the socket slowly, the receive buffer can fill. The receiver reduces its advertised window and may even advertise a window of 0. The sender must pause sending new data or use a persist/probe mechanism according to TCP rules to check when the window reopens.

The Window field in the TCP header is 16 bits. The TCP Window Scale option allows representing effective windows larger than 65,535 bytes using a shift count negotiated during the handshake.

## 14. Congestion Window and Limiting In-Flight Data

The sender also maintains a **congestion window (cwnd)** to regulate the amount of unacknowledged data currently in the network. cwnd belongs to congestion control, helping avoid overloading the network.

The amount of data currently transmitted but not yet ACKed is commonly called **bytes in flight**. In a simplified model, the sender is constrained by the smaller of the receive window and congestion window:

\[
\text{Bytes in flight}\leq\min(rwnd,cwnd)
\]

Actual limits also depend on unacknowledged data, application send limits, pacing, the congestion control algorithm, and other rules.

Distinction:

| Mechanism | Protects Whom / What? | Main Signals |
|---|---|---|
| Flow control | Receiver and receive buffer | rwnd |
| Congestion control | Network and path | cwnd, loss, RTT/ECN depending on algorithm |
| Retransmission | Reliability of the byte stream | ACK, duplicate ACK, SACK, RTO, or other loss signals |

A receiver may still have plenty of buffer space while the network is congested, causing cwnd to be small. Conversely, the network may have spare capacity while the receiver advertises a small rwnd because the application reads slowly.

## 15. Fast Recovery and Congestion Control

Packet loss is often a sign of possible congestion, especially in traditional IP networks. Upon detecting loss, TCP does not merely retransmit data; it also adjusts its sending rate via a congestion control algorithm.

In the classic Reno model:

- Slow start increases cwnd rapidly at startup or after certain events.
- Congestion avoidance increases cwnd more slowly while the network operates steadily.
- Fast retransmit reacts to duplicate ACKs.
- Fast recovery adjusts cwnd to reduce load while avoiding dropping all the way back to initial startup in some cases.

Modern algorithms such as CUBIC or BBR control rate differently. Therefore, you should not infer a specific cwnd value solely from duplicate ACK counts; you must know the algorithm and connection state.

ECN (Explicit Congestion Notification) is another congestion signal. When supported and negotiated, the network can mark packets instead of signaling congestion solely via packet drops; the TCP receiver echoes with ECN-Echo and the sender adjusts according to rules.

## 16. Distinguishing ACKs, Retransmissions, and Application Data

An ACK is a TCP-layer acknowledgment that bytes were contiguously received by the TCP receiver up to a certain position. It does **not** mean:

- The server application has read the data from the socket.
- The application has processed the request.
- The database has committed the transaction.
- Data has been durably written to disk.
- The end user has seen the result.

If the application needs confirmation that a transaction was processed, it needs an application-layer response or acknowledgment. For instance, an HTTP 200 response or a business-protocol confirmation message has a different meaning from a TCP ACK.

Retransmission also does not mean the application receives bytes twice. TCP uses sequence numbers to discard duplicate data and delivers only an ordered byte stream to the application. An original segment might have arrived while its ACK was lost; the sender retransmits and the receiver recognizes it already has that byte range.

## 17. How UDP Differs from TCP in Acknowledgments and Retransmission

Basic UDP has no sequence numbers, cumulative ACKs, retransmission timers, or protocol-level retransmission mechanisms. UDP sends datagrams and does not guarantee that datagrams arrive, arrive in order, or appear only once.

| Characteristic | TCP | Basic UDP |
|---|---|---|
| Sequence number | Yes, numbers bytes in the stream | None in the UDP header |
| ACK | Yes, acknowledges received bytes | No standard ACK mechanism in UDP |
| Retransmission | Handled by TCP stack for reliability | Application or upper protocol designs it if needed |
| Data ordering | Provides an ordered byte stream | Datagrams may arrive out of order |
| Duplicate suppression | TCP deduplicates bytes via sequence space | Application handles it if needed |
| Message boundaries | Does not preserve write/send boundaries | Preserves datagram boundaries |

Applications using UDP can build their own ACKs, sequence numbers, timeouts, and retransmissions if required. QUIC is an example of a transport protocol running on top of UDP that provides reliable streams, ACKs, and retransmission at the QUIC layer; do not confuse QUIC's features with basic UDP.

## 18. Reading a Segment Loss Trace

Suppose after the handshake, a client is sending data starting with sequence number 1001. Each segment in the example carries 500 bytes:

| Step | Segment Sent | Outcome at Network / Receiver | Receiver ACK |
|---:|---|---|---:|
| 1 | SEQ=1001, LEN=500 | Received bytes 1001–1500 | 1501 |
| 2 | SEQ=1501, LEN=500 | Lost | No new data |
| 3 | SEQ=2001, LEN=500 | Arrived out of order, buffered | 1501 |
| 4 | SEQ=2501, LEN=500 | Arrived out of order, buffered | 1501 |
| 5 | SEQ=3001, LEN=500 | Arrived out of order, buffered | 1501 |
| 6 | Retransmit SEQ=1501, LEN=500 | Fills the gap | 3501 |

In steps 3–5, ACK=1501 repeats because the receiver is still missing the byte starting at 1501. The sender receives three duplicate ACKs and can fast retransmit the lost segment. When bytes 1501–2000 arrive, the receiver already holds bytes 2001–3500, so the cumulative ACK advances to 3501.

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    S->>R: SEQ 1001 LEN 500
    R-->>S: ACK 1501
    S-xR: SEQ 1501 LEN 500 (lost)
    S->>R: SEQ 2001 LEN 500
    R-->>S: ACK 1501 (duplicate 1)
    S->>R: SEQ 2501 LEN 500
    R-->>S: ACK 1501 (duplicate 2)
    S->>R: SEQ 3001 LEN 500
    R-->>S: ACK 1501 (duplicate 3)
    S->>R: Retransmit SEQ 1501 LEN 500
    R-->>S: ACK 3501
~~~

If there are not enough subsequent segments to generate duplicate ACKs, the sender may have to rely on RTO, TLP, or another loss detection algorithm. If the ACK for original data is lost, retransmission may occur even though the receiver already received the bytes.

## 19. Observing Sequence Numbers and ACKs with tcpdump

On Linux, tcpdump can inspect the TCP headers of a connection. For example, generate HTTPS traffic:

~~~bash
curl -I https://example.com/
~~~

In another terminal, observe TCP port 443:

~~~bash
sudo tcpdump -nn -i any -S 'tcp port 443'
~~~

Meaning:

- -nn: do not resolve addresses and ports to names.
- -i any: listen on interfaces supported by the system.
- -S: display absolute sequence numbers rather than relative numbers converted by tcpdump.
- tcp port 443: filter TCP traffic whose source or destination port is 443.

If sudo privileges are unavailable or tcpdump is not installed, use Wireshark on an appropriate capture interface. HTTPS encrypts the payload, yet sequence numbers, ACK numbers, TCP flags, windows, and some options remain visible in packet headers.

### Using Wireshark

1. Start capturing on an interface carrying traffic.
2. Visit a website or call an API to generate a TCP connection.
3. Use the display filter tcp to filter TCP packets.
4. Select a packet and expand Transmission Control Protocol in Packet Details.
5. Observe Sequence Number, Acknowledgment Number, Flags, Window, and TCP options.
6. Use Follow TCP Stream to view the reassembled application-layer stream when content is unencrypted or when Wireshark has the appropriate decryption keys.
7. Look for packets flagged as Retransmission, Fast Retransmission, Duplicate ACK, or Out-of-Order if Wireshark identifies them.

Wireshark's analysis labels are heuristics based on the trace it observed. A packet flagged as a retransmission may be a true retransmission, though packet reordering or missing capture packets can also cause inaccurate analysis.

## 20. Common Misconceptions

1. **Thinking sequence numbers count segments:** TCP numbers bytes; a segment simply carries a range of bytes.
2. **Thinking ACK=N acknowledges byte N:** ACK=N acknowledges the contiguous prefix through N-1 and expects byte N next.
3. **Thinking every segment must have its own ACK:** TCP can delay ACKs or coalesce ACKs.
4. **Thinking duplicate ACKs prove packet loss with certainty:** data may be reordered or ACKs repeated for other reasons.
5. **Thinking three duplicate ACKs are the only way to detect loss:** RTO, SACK, RACK, and other mechanisms also participate.
6. **Thinking SACK replaces cumulative ACK:** SACK supplements received blocks; cumulative ACK retains its role of confirming the contiguous prefix.
7. **Thinking retransmission always means the original never arrived:** the ACK may have been lost or delayed.
8. **Thinking a TCP ACK means the application processed the data:** ACK confirms receipt at the TCP receiver layer.
9. **Conflating receive window with congestion window:** rwnd protects the receiver; cwnd regulates network load.
10. **Thinking RTO is a fixed constant:** RTO is estimated from RTT, RTT variation, and backoff rules.
11. **Thinking UDP automatically retransmits datagrams:** basic UDP has no ACKs or retransmission.
12. **Thinking TCP retransmission causes the application to receive duplicate bytes:** TCP deduplicates byte ranges by sequence number before delivering the stream.

## 21. Key Takeaways

TCP numbers every byte in the stream using a 32-bit sequence number. SYN and FIN each consume one sequence number; a payload of N bytes consumes N sequence numbers. The ACK number is the next byte the receiver expects, so cumulative ACKs confirm the entire contiguous prefix before that value.

When receiving out-of-order data, the receiver can buffer it and send duplicate ACKs. The sender can use three duplicate ACKs to fast retransmit under the classic algorithm, use SACK to learn which blocks arrived, or use RTO and modern mechanisms like RACK/TLP to detect loss. RTO relies on RTT estimation and backoff; the receive window protects the receiver's buffer, while the congestion window regulates how much data is injected into the network.

A TCP ACK only confirms that bytes reached the TCP receiver, not that the application processed or durably saved them. Basic UDP provides no sequence numbers, ACKs, or retransmission. **When analyzing a connection, read SEQ, ACK, payload length, window, and packet timing together to determine which data arrived, what gap remains, and which mechanism may trigger retransmission.**
