# Receiving Out-of-Order Segments and Reassembling the Stream

TCP transmits data as an ordered byte stream. Over the network, TCP segments can arrive at the receiving host late, out of order, or duplicated. TCP must identify the byte position of each segment, temporarily buffer data that arrives early behind a gap, and reassemble the data into a contiguous stream before delivering it to the application.

This mechanism relies on the **Sequence Number**, **Acknowledgment Number (ACK)**, the receive buffer, and options such as **Selective Acknowledgment (SACK)**. As a result, a TCP application reads data in the exact byte order sent, even when the segment arrival order observed on the network differs. In return, when a byte range is missing, subsequent data behind that range may have to wait, causing head-of-line blocking within a TCP connection.

In the NETWORK_PROTOCOL_TCP_UDP module, remember that TCP is a connection-oriented protocol providing a reliable byte stream, whereas UDP delivers independent datagrams. UDP does not automatically reorder datagrams; a UDP application must add its own sequence numbers and reassembly mechanism if needed. This lesson focuses on how TCP receives out-of-order data and restores the byte stream.

## 1. Why Can Segments Arrive Out of Order?

TCP numbers bytes in a stream, while IP forwards packets independently. The network does not guarantee that packets arrive in the exact order sent. Some common causes:

- **Different paths:** multipath routing or load balancing can cause packets to traverse paths with different latencies.
- **Different queuing:** packets experience varying queue depths and processing times at routers, switches, or intermediate devices.
- **Link-layer retransmission:** a corrupted Wi-Fi frame may be retransmitted at the link layer while other frames continue to the destination.
- **Route changes:** the network alters paths during an outage or routing convergence.
- **Delayed packets:** a delayed segment may arrive after segments sent after it, even without being lost.
- **TCP retransmission:** an original segment or a retransmission may arrive after several other segments.

For example, the sender transmits bytes in the order A, B, C, D. If the segment containing B is delayed while C and D arrive first, the receiver observes C, D before B. This is **out-of-order delivery**. This phenomenon does not necessarily mean B was lost; B may simply be traveling more slowly.

## 2. Sequence Number Locates Bytes in the Stream

The Sequence Number in the TCP header identifies the sequence number of the first byte in the segment's data portion. It does not number segments sequentially like 1, 2, 3; instead, it numbers byte positions in the stream.

Suppose a connection has data starting from sequence number 1000:

- The first segment carries 500 bytes, with Sequence Number 1000. It contains bytes in the interval [1000, 1500).
- The next segment carries 500 bytes, with Sequence Number 1500. It contains bytes in the interval [1500, 2000).
- The third segment carries 400 bytes, with Sequence Number 2000. It contains bytes in the interval [2000, 2400).

The half-open interval notation [a, b) means bytes starting at a and ending right before b. Thus, a segment with Sequence Number 1000 and a 500-byte payload ends at boundary 1500; the next expected byte is 1500.

~~~text
Byte stream in sequence space:

1000                  1500                  2000          2400
 |---------------------|---------------------|--------------|
       500 bytes              500 bytes         400 bytes
       segment 1              segment 2         segment 3
~~~

The Sequence Number is 32 bits wide and advances modulo 2^32. Upon exceeding the maximum value, the sequence number wraps back to the beginning of the number space. TCP uses sequence number comparison accounting for modulo and valid windows, rather than comparing like ordinary integers in all cases.

SYN and FIN also consume one position in sequence space even though they carry no application payload bytes. When calculating data boundaries, distinguish the sequence number of SYN/FIN from the number of payload bytes in the segment.

## 3. Cumulative ACK Indicates the Next Expected Byte

The Acknowledgment Number in TCP normally acknowledges cumulatively. The ACK value indicates the **sequence number of the next byte the receiver expects**. Therefore, an ACK of 1500 means the receiver has contiguously received all bytes before 1500 in the corresponding stream.

For example:

| Contiguously received data | ACK sent |
|---|---:|
| Bytes 1000 to 1499 | 1500 |
| Bytes 1000 to 1999 | 2000 |
| Bytes 1000 to 2399 | 2400 |

Cumulative ACK is very efficient when data arrives in order. A single ACK can acknowledge multiple contiguously received segments. However, if there is a gap, the ACK normally stays at the first missing position, even when subsequent bytes have arrived and been temporarily buffered.

An ACK confirms that TCP at the receiving end has accepted the data into its receive mechanism per protocol rules. It does not prove the application has read, processed, or written the data to disk. If business logic requires confirmation of processing or durable storage, the application must provide an application-layer response.

## 4. How Does TCP Handle Out-of-Order Segments?

When receiving a segment, TCP verifies the header, checksum, sequence number, and receive window. If the payload lies within the acceptable sequence space region but starts after the expected byte, TCP can store that data in an out-of-order receive queue.

Suppose the receiver is waiting for byte 1500:

1. Segment [2000, 2500) arrives early. TCP holds these 500 bytes in the out-of-order buffer because interval [1500, 2000) is still missing.
2. Cumulative ACK continues indicating 1500, the first byte not yet contiguously received.
3. Segment [1500, 2000) arrives later. TCP fills the gap.
4. TCP can merge the [1500, 2000) range with the stored [2000, 2500) range, then update the ACK to 2500.
5. The contiguous byte stream up to 2500 becomes ready for the application to read.

~~~mermaid
flowchart TD
    A["Waiting for byte 1500"] --> B["Receive segment 2000-2500"]
    B --> C["Store out-of-order data"]
    C --> D["Cumulative ACK stays at 1500"]
    D --> E["Receive segment 1500-2000"]
    E --> F["Fill gap and merge contiguous range"]
    F --> G["ACK advances to 2500"]
    G --> H["Deliver contiguous byte stream to application"]
~~~

Buffering out-of-order data consumes memory on the receiving host. TCP only accepts data that fits within the receive window; data outside the window may be dropped and will need to be resent later after the window changes or missing data is processed.

TCP does not deliver bytes beyond a gap to the application as if they were contiguous. The application can read the existing contiguous bytes before the missing point, but cannot read past the gap to retrieve subsequent bytes. Once the gap is filled, the buffered data becomes contiguous and can be delivered onward.

## 5. Complete Example: The Second Segment Arrives After the Third Segment

Suppose the sender transmits three consecutive segments:

| Segment | Sequence Number | Payload length | Byte range |
|---|---:|---:|---|
| A | 1000 | 500 | [1000, 1500) |
| B | 1500 | 500 | [1500, 2000) |
| C | 2000 | 400 | [2000, 2400) |

The receiver observes the arrival order A, C, B:

| Event | Contiguous data present | Out-of-order data held | Cumulative ACK |
|---|---|---|---:|
| Receive A | [1000, 1500) | None | 1500 |
| Receive C | [1000, 1500) | [2000, 2400) | 1500 |
| Receive B | [1000, 2400) | No remaining gap | 2400 |

~~~text
After receiving A:
1000 [ AAAAA ] 1500
ACK = 1500

After receiving C before B:
1000 [ AAAAA ] 1500 [ missing B ] 2000 [ CCCC ] 2400
ACK = 1500

After B arrives:
1000 [ AAAAA ][ BBBBB ][ CCCC ] 2400
ACK = 2400
~~~

This example shows that the cumulative ACK does not jump over a gap. Even though C has arrived, the receiver still waits for byte 1500 because it does not have B yet. After B arrives, the received data can be merged into a single contiguous region.

## 6. Duplicate ACK and Gap Detection

When a segment arrives out of order, the receiver can resend an ACK with the same Acknowledgment Number to report that it is still waiting for the first missing byte. These repeated ACKs are commonly called **duplicate ACKs**.

For example, the receiver is waiting for 1500 but receives a segment starting at 2000. The ACK remains 1500. If it then receives another segment starting at 2500, the cumulative ACK still remains 1500. The sender receives multiple ACKs with the same value and can infer that data starting at 1500 is missing or delayed.

In traditional TCP, **fast retransmit** is typically triggered after the sender receives three qualifying duplicate ACKs. The sender retransmits the segment suspected lost without waiting for the retransmission timeout (RTO). This mechanism enables fast recovery when subsequent segments continue arriving and generating enough repeated ACKs.

However, a duplicate ACK does not prove with certainty that a segment was lost. A packet may simply be reordered and arrive late. If it retransmits too early, the sender might send an extra copy even though the original segment is still in transit. Modern TCP algorithms combine ACK, SACK, timing, and RTT information to better distinguish packet loss from reordering.

Not every ACK with the same ACK number is necessarily a duplicate ACK by algorithmic definition. Classification also considers conditions such as payload, flags, and receive window. When analyzing a capture, use the tool's analysis labels along with stream context rather than simply counting identical ACK numbers.

## 7. SACK Reports Received Data Regions

Cumulative ACK only indicates the next contiguous byte being awaited. When there are multiple gaps, it is difficult for the sender to know exactly which regions the receiver already holds. **Selective Acknowledgment (SACK)** supplements information about byte blocks received outside the cumulatively ACKed range.

Both TCP endpoints negotiate SACK capability via the SACK Permitted option during the handshake. When supported, the receiver can include SACK blocks in TCP options to report sequence space intervals successfully received.

For example, the receiver has contiguous data up to 1500, while also receiving regions [2000, 2500) and [3000, 3500). The cumulative ACK stays 1500, while SACK can report the later blocks:

~~~text
Cumulative ACK = 1500
SACK block 1   = [2000, 2500)
SACK block 2   = [3000, 3500)
~~~

As a result, the sender knows those ranges have been received and can focus on retransmitting missing intervals such as [1500, 2000) and [2500, 3000), instead of resending all data after the ACK.

SACK does not replace cumulative ACK. ACK still indicates the next contiguous point; SACK only adds information about blocks received beyond that point. The sender still needs to track transmission state and handle cases where SACK blocks repeat, change, or need verification per TCP rules.

### How Does SACK Help When There Are Multiple Gaps?

Without SACK, multiple duplicate ACKs only reveal the first missing point. If data arrives out of order in multiple clusters, the sender struggles to determine all regions already present. With SACK, the sender can build a map of received bytes and retransmit only the necessary ranges.

SACK is especially helpful on high-bandwidth or high-latency paths, where many segments may be in flight simultaneously. When a few segments are lost, the remaining segments can still arrive and be reported via SACK. This mechanism reduces unnecessary retransmissions and makes recovery more efficient.

## 8. When Segments Are Lost Rather Than Merely Delayed

Reordering and packet loss can look similar at first: the receiver sees a gap in the sequence space. The difference is that a reordered segment can arrive shortly afterward without needing retransmission; a lost segment must be recovered by the sender.

TCP has mechanisms for detection and recovery:

- **Duplicate ACK / fast retransmit:** detects a gap while subsequent segments continue arriving.
- **SACK:** more accurately reports byte ranges that arrived out of order, helping the sender choose which ranges to retransmit.
- **Retransmission timeout (RTO):** if no qualifying ACK arrives within a timeout computed from RTT and RTT variance, the sender retransmits unacknowledged data.
- **Modern loss detection algorithms:** some implementations use timing information, ACKs, and SACK to detect packet loss without relying solely on a fixed duplicate ACK threshold.

If a segment is lost and there are not enough subsequent segments to generate duplicate ACKs, fast retransmit may not trigger. In that case, RTO serves as an important fallback, though waiting for RTO usually increases latency substantially.

Once the missing data is retransmitted and successfully received, TCP updates the cumulative ACK across the buffered data regions. The application continues reading the byte stream in order. The application does not need to manually request which segment to resend; this is TCP's responsibility.

## 9. Head-of-Line Blocking in a Single TCP Stream

Because TCP delivers an ordered byte stream, data behind a gap cannot bypass the missing bytes to reach the application. This phenomenon is called **head-of-line blocking (HOL blocking)**.

For example, an application sends a small control message after a large block of data. If a segment containing bytes in the middle of the large data block is lost, the control bytes sent after it remain behind it in the same TCP stream. Even though the control segment has arrived at the receiving host, the application cannot read past the preceding gap.

~~~text
Send order:
[ data A ][ data B ][ command C ]

On the network:
[ data A ] [ B lost ] [ command C arrived ]

Application reads:
[ data A ] -> waiting for B -> cannot read command C yet
~~~

HOL blocking is a consequence of ordering guarantees within a single TCP stream. It can increase latency for real-time-sensitive applications, especially when multiple data types with different priorities share one connection.

Some ways to reduce the impact:

- Separate data types with different latency requirements onto separate TCP connections, if resource costs and architecture allow.
- Use a transport-layer multiplexing protocol with independent stream recovery, such as QUIC.
- Design small messages and bound large payload sizes to reduce the duration a single gap can block subsequent bytes.
- Use UDP for data that can tolerate loss or reordering, if the application handles sequence numbers, deadlines, and appropriate recovery itself.

HTTP/2 multiplexes multiple streams over a single TCP connection, yet the streams still share one TCP byte stream. A single lost TCP segment can block data for multiple subsequent streams until recovered. HTTP/3 uses QUIC over UDP; QUIC provides independent streams at the protocol layer and avoids data loss on one stream from always blocking delivery of other streams. Plain UDP does not provide these reliability and ordering mechanisms out of the box.

## 10. Receive Window and Out-of-Order Buffer Limits

TCP cannot hold infinite out-of-order data. The receiver advertises a **Receive Window (rwnd)** to indicate how much additional data it is willing to accept. This window is based on available receive buffer space and is updated via the Window field in the TCP header, optionally expanded by a negotiated Window Scale.

If a segment falls outside the valid receive window, TCP may discard it. The sender will need to retransmit when the data falls within the acceptable range or when the window expands. The receive window is a flow control mechanism to prevent overflowing the receiver's buffer.

Distinguish between:

- **Receive window (rwnd):** limit advertised by the receiver, reflecting the receiving host's acceptance capacity.
- **Congestion window (cwnd):** limit maintained by the sender to control the amount of data in flight on the network, aiming to avoid congestion.
- **Flight size:** amount of data sent but not yet cumulatively acknowledged, as calculated by the TCP sender.

Data in flight is bounded by both flow control and congestion control mechanisms. When packet loss occurs, congestion control may reduce the sending rate or congestion window. Out-of-order buffering at the receiver does not replace these control mechanisms.

## 11. Duplicate Data and Overlapping Byte Ranges

A segment may be retransmitted after the sender fails to receive an ACK, even if the original actually reached the receiver. When both the original and the retransmission appear, TCP uses Sequence Numbers to identify already-received byte ranges.

If a segment contains bytes already present, TCP does not deliver those bytes a second time to the application. If a new segment contains part old bytes and part new bytes, TCP handles the overlapping portion and the unreceived portion according to sequence space, receive window, and implementation rules.

For example:

~~~text
Already received: [1000----------------1500)
New segment:             [1300----------------1800)

Overlap region:          [1300---1500)
New byte region:                    [1500---1800)
~~~

The application still receives an ordered byte stream and does not see bytes 1300–1499 delivered twice. However, a packet capture can show two segments with overlapping sequence number ranges. That is not necessarily an application bug; it could be a retransmission or the network delivering copies in a different order.

When analyzing overlapping segments, consider transmission direction, sequence number, payload length, ACK, SACK, and timing. You should not conclude data was duplicated at the application layer just because a capture contains two segments with partially identical bytes.

## 12. Reading Out-of-Order and Retransmission in Wireshark

Wireshark provides useful analysis labels to locate out-of-order data, repeated ACKs, and retransmissions. Some commonly used display filters:

~~~text
tcp.analysis.out_of_order
tcp.analysis.duplicate_ack
tcp.analysis.retransmission
tcp.analysis.fast_retransmission
tcp.options.sack
~~~

When selecting a TCP segment, examine:

1. Sequence Number and TCP segment length to determine the byte interval carried by the segment.
2. Acknowledgment Number to know the next contiguous byte the receiver is waiting for.
3. SACK blocks if present to identify ranges received out of order.
4. Timestamps of segments and ACKs to distinguish late-arriving packets from retransmitted packets.
5. Subsequent segments to determine whether the gap was filled without needing a retransmission.

Analysis labels are inferences based on the capture. If capturing on an endpoint host, the capture point may sit before or after offload functions such as GRO, GSO, and TSO. An unusually large segment or order may be a consequence of the capture point, not necessarily the actual packet format on the wire.

### Capture Example

Suppose a capture shows:

~~~text
Sender -> Receiver  Seq=1000 Len=500
Sender -> Receiver  Seq=2000 Len=500
Receiver -> Sender  Ack=1500
Sender -> Receiver  Seq=2500 Len=500
Receiver -> Sender  Ack=1500
Sender -> Receiver  Seq=1500 Len=500 (retransmission)
Receiver -> Sender  Ack=3000
~~~

Interpretation:

- The first segment fills range [1000, 1500), so ACK is 1500.
- Segment [2000, 2500) arrives while range [1500, 2000) is missing; the receiver holds this data out of order and ACK stays 1500.
- Segment [2500, 3000) also arrives behind the gap; cumulative ACK continues at 1500.
- The sender retransmits range [1500, 2000).
- Once the gap is filled, the receiver can merge contiguously up to 3000 and send ACK 3000.

In a real capture, SACK might appear to report blocks [2000, 2500) and [2500, 3000), helping the sender recognize which ranges have arrived.

## 13. Observing with tcpdump and OS Tools

You can capture TCP traffic on Linux with:

~~~bash
sudo tcpdump -i eth0 -nn -s 0 -w /tmp/tcp-order.pcap 'tcp'
~~~

Replace **eth0** with the appropriate network interface. Open the PCAP file in Wireshark to inspect sequence numbers, ACKs, SACK, and analysis labels.

To inspect socket state and information on Linux:

~~~bash
ss -ti
~~~

This command can display internal TCP info such as RTT, retransmissions, congestion window, and other metrics depending on the kernel/iproute2. Specific data depends on version and permissions.

When investigating, capture at both the sender and receiver if possible. If a segment appears at the sender but is absent in the receiver capture, it may have been lost in transit or dropped by an intermediate device. If the segment appears in both captures yet the application is still slow, check socket buffers, scheduling, CPU, and when the application reads the data.

## 14. TCP and UDP Handle Ordering Differently

| Aspect | TCP | UDP |
|---|---|---|
| Data unit | Byte stream; segments are numbered by byte position | Independent datagrams; each datagram preserves its own boundary |
| Out-of-order arrival | TCP holds out-of-order data and reassembles before delivering a contiguous stream | UDP delivers datagrams in arrival order; no automatic reordering |
| ACK | Cumulative ACK, optionally supplemented by SACK | No ACK at the UDP layer |
| Retransmission | TCP has loss detection and retransmission mechanisms | Application builds its own if needed |
| Impact of gaps | Bytes behind a gap cannot be read past it in the same stream | Application can process later datagrams independently if designed to |
| Application responsibility | Usually no need to manually reassemble TCP segments | Must add sequence numbers, reordering buffers, or drop policies if needed |

UDP suits real-time data where the application can ignore late or missing datagrams, such as live audio, game state, and telemetry. If an application needs ordering or reliability, it must add sequence numbers, ACKs, timeouts, retries, and buffer limits at the application layer. When using UDP, never assume datagrams arrive in order just because they were sent in order.

## 15. Real-World Scenarios

### File Download Over TCP

A client downloads a large file. One segment in the middle of the stream is lost, yet many subsequent segments continue reaching the receiver. The receiver buffers the out-of-order data and keeps reporting ACK at the first missing byte. SACK helps the sender learn which regions arrived; the sender retransmits the missing portion. Once the gap is filled, the application continues receiving a complete, ordered byte stream.

### Video Call Over UDP

The application receives datagrams carrying frame sequence numbers. One datagram arrives late after the playback deadline. The application can discard that datagram and display a newer frame to reduce latency. UDP does not automatically sort or retransmit; deadline logic and jitter buffers are decided by the application.

### Many Repeated ACKs Without Actual Packet Loss

A capture shows multiple ACKs with the same value. The segment suspected lost was actually just delayed due to a high-latency path. When the original segment arrives, TCP can merge the data without needing a retransmission. Analysts must check timing and captures at both ends before concluding packet loss.

### Slow TCP Application Despite Spare Bandwidth

A small gap in the TCP stream prevents subsequent bytes from being delivered to the application. Physical bandwidth may still be available, yet the application waits for a retransmission or a delayed segment. Checking out-of-order, duplicate ACKs, SACK, RTO, and RTT helps pinpoint the cause instead of looking only at bandwidth utilization.

## 16. Key Takeaways

- Sequence Number marks the byte position in a TCP stream; it is not a simple segment sequence number.
- Cumulative ACK indicates the next byte the receiver expects. A gap holds the ACK at the first missing position.
- TCP can buffer out-of-order data and deliver only a contiguous byte stream to the application.
- Duplicate ACKs can signal a gap, but do not by themselves prove a packet was lost; the packet might merely be delayed.
- Fast retransmit, RTO, and SACK help detect and recover missing data. SACK supplements received regions; it does not replace cumulative ACK.
- Head-of-line blocking occurs when bytes behind a gap must wait for missing bytes in the same TCP stream.
- The receive window protects the receiver's buffer; the congestion window controls in-flight data to limit network congestion.
- TCP eliminates the effect of duplicate bytes in the application stream via sequence numbers; captures may still display overlapping retransmission segments.
- UDP does not automatically reorder datagrams. If ordering is required, the application must manage sequence numbers, buffers, and deadlines itself.

When you see TCP data arriving out of order, identify the first missing byte, track cumulative ACKs and SACK, and then check whether the gap is filled by the original segment or a retransmission. Reading by sequence space helps distinguish reordering from packet loss and explains why an application can stall even when plenty of subsequent data has already reached the receiver.
