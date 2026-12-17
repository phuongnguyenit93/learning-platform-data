# How TCP Splits a Data Stream into Segments

TCP provides applications with a **continuous byte stream**. An application writes data to a socket in individual `send()` or `write()` calls, but TCP does not preserve the boundaries of those calls when transmitting over the network. The TCP stack on the sending host buffers data and splits the byte stream into **TCP segments** sized appropriately for path limits and connection state. On the receiving host, TCP uses sequence numbers to reassemble the bytes in the exact order before delivering them to the application.

The process of splitting a stream into segments affects packet size, header count, ACKs, retransmissions, and throughput. To understand why a single 10 KB send can appear as multiple segments in Wireshark, you need to understand the relationship between the byte stream, MSS, MTU, TCP windows, and OS/NIC segmentation mechanisms.

After this lesson, you will be able to:

- Distinguish between a byte stream, TCP segment, IP packet, and link-layer frame.
- Explain why one `send()` call does not correspond to one TCP segment.
- Calculate the reference maximum TCP payload size from MTU and IP/TCP headers.
- Describe how the sender splits a byte stream according to MSS and sequence numbers.
- Explain how the receiver reassembles data in order and handles out-of-order segments.
- Recognize the impact of windows, congestion control, retransmission, and segmentation offload.
- Use Wireshark, `tcpdump`, `ss`, and `iperf3` to observe the segmentation process.

## 1. TCP Is a Byte Stream, Not a Message Protocol

### 1.1. The Application Writes Bytes, TCP Transmits Bytes

TCP provides a bidirectional byte stream. An application can write data across multiple calls:

```python
sock.sendall(b"HELLO")
sock.sendall(b"WORLD")
sock.sendall(b"12345")
```

The receiving side will read the byte sequence in the exact order:

```text
HELLOWORLD12345
```

However, TCP does not promise that each `sendall()` call creates exactly one segment. The TCP stack may:

- Coalesce bytes from multiple writes into one or more segments.
- Split data from a single large write into multiple segments.
- Send data in smaller chunks depending on MSS, send window, pacing, and network conditions.
- Briefly hold a small amount of data before sending to improve efficiency or follow algorithms like Nagle's.

On the receiving side, a single `recv()` call does not necessarily return the exact data of a single send either. `recv(4096)` might return 500 bytes, 1,460 bytes, or another amount depending on what data has arrived and is currently buffered.

If an application needs message boundaries, the application must define framing itself. For example, it can place a length field at the start of each message, use a delimiter, or use a fixed-size format. You should not rely on TCP segment boundaries to determine message boundaries.

### 1.2. Distinguishing Data Units

| Unit | Layer | Meaning |
|---|---|---|
| Byte stream | Application/TCP | Continuous sequence of bytes sent and received by the application. |
| TCP segment | TCP | TCP header plus a portion of the byte stream. |
| IP packet | IP | IP header plus a TCP segment or another protocol's payload. |
| Ethernet frame | Data Link | Frame carrying an IP packet across a specific Ethernet link. |

One TCP segment is typically encapsulated in one IP packet. The IP packet is then carried in the frame of each network hop. Tunnels, IP fragmentation, and offload mechanisms can cause capture tools to display these units differently from this simple picture.

TCP numbers bytes in the stream, not packets. A segment's sequence number identifies the first byte in the TCP payload; payload length indicates how many bytes the segment carries.

## 2. The Sender Splits the Byte Stream into Segments

### 2.1. Data Passes Through the Send Buffer

When an application calls `send()` or `write()`, the operating system accepts part or all of the data into the socket's send buffer. The call may return fewer bytes than requested, so the application must handle the return value or use an API like `sendall()` in Python to send all data according to application logic.

The TCP stack selects which bytes to place into a segment based on many factors:

- Number of bytes currently in the send buffer.
- MSS and effective MTU along the path.
- Data already sent but not yet acknowledged.
- Congestion window (`cwnd`) and receive window (`rwnd`).
- Pacing, segmentation algorithms, and TCP options.
- Socket state, process scheduling, and NIC capabilities.

Thus, MSS is an important upper bound, not a guarantee that every segment will have a payload equal to the MSS.

### 2.2. MSS Determines the Reference TCP Payload Size

**MSS (Maximum Segment Size)** is the maximum amount of TCP data that a TCP endpoint advertises it is willing to receive in a single segment. MSS does not include the IP header and TCP header.

With the common Ethernet IP MTU of 1,500 bytes and basic headers with no options:

- IPv4: `1500 - 20 bytes IPv4 - 20 bytes TCP = 1460 bytes`.
- IPv6: `1500 - 40 bytes IPv6 - 20 bytes TCP = 1440 bytes`.

These are common reference MSS values. MSS is exchanged in SYN segments, where each side advertises its own receive limit. The sender must also consider PMTU and actual headers when constructing segments; TCP options or extension headers can reduce the amount of data that fits in one IP packet.

For example, if an IPv4 connection has an effective MTU of 1,500 bytes and an MSS of 1,460 bytes, a 4,000-byte stream might be split as follows:

| Segment | Example Sequence Number | Payload Length | Bytes Carried |
|---|---:|---:|---|
| 1 | 10,001 | 1,460 | 10,001–11,460 |
| 2 | 11,461 | 1,460 | 11,461–12,920 |
| 3 | 12,921 | 1,080 | 12,921–14,000 |

The total payload is 4,000 bytes. The first two segments reach the 1,460-byte MSS; the last segment only needs 1,080 bytes. The sequence number increases by the number of payload bytes, not by one per segment.

### 2.3. MSS Is Not the Size of the Entire Packet

In the IPv4 example above, the IP packet carrying a full segment has the basic size:

```text
IPv4 header      20 bytes
TCP header       20 bytes
TCP payload    1460 bytes
-------------------------
IP packet      1500 bytes
```

Ethernet also adds its header and FCS when encapsulating the IP packet into a frame. Therefore, you should not compare a 1,460-byte MSS with the Ethernet frame size and expect the two numbers to match.

If the TCP header contains Options, such as Timestamp, the TCP header can be longer than 20 bytes. The sender must ensure the total IP packet fits within the PMTU; the actual payload of that segment may be smaller than the advertised MSS.

### 2.4. Segments Smaller Than MSS Are Normal

Not every segment has to be full up to the MSS. Smaller segments can occur when:

- The application only sends a small amount of data.
- The sender has few bytes in the send buffer.
- Data is sent at the end of a stream or before the application pauses.
- The send window, pacing, or network conditions limit how much data can be sent.
- TCP algorithms intentionally delay or coalesce small data.

For example, if an application only sends the 2-byte string `OK` and TCP transmits immediately, the segment may carry only 2 bytes of payload even though the MSS is 1,460 bytes.

## 3. Sequence Numbers Track Each Segment's Byte Range

### 3.1. Each Segment Carries a Byte Range

The sequence number in the TCP header identifies the first byte of the segment's payload. If a segment has `Seq=5000` and a payload length of 300 bytes, the segment carries bytes 5000 through 5299; the next sequence number is 5300.

\[
NextSeq = Seq + PayloadLength
\]

For data-only segments, this formula describes the basic increment. SYN and FIN flags each consume one additional sequence number even when carrying no application payload bytes.

### 3.2. ACK Confirms the Next Expected Byte

The receiver sends cumulative ACKs indicating the sequence number of the next byte it expects. If the receiver sends `ACK=5300`, that means it has contiguously received all bytes before 5300 in that stream.

ACKs do not acknowledge "packet number 3" or "the second send call". One ACK can acknowledge multiple consecutive segments. Thus, the number of observed ACKs does not necessarily equal the number of data segments.

### 3.3. Out-of-Order Data

IP can forward packets along different paths or with varying processing delays. If a segment with a higher sequence number arrives before an earlier one, the receiver can hold the out-of-order data in its buffer.

For example, suppose the receiver gets segment `Seq=2000, Len=500` while waiting for `Seq=1500`. The receiver cannot deliver bytes 2000–2499 to the application stream across the gap 1500–1999. The cumulative ACK may remain `1500`; if SACK was negotiated, the receiver can additionally report that block 2000–2499 has been received.

Once the missing range arrives, TCP joins the contiguous bytes and delivers them in order to the application. The application does not need to reorder TCP segments itself.

## 4. Limits Affecting Segment Count and Send Timing

### 4.1. MSS and Path MTU

MSS is exchanged between both sides in SYN, but packets must traverse a network path that may include multiple links and tunnels. **Path MTU (PMTU)** is the largest IP packet size that can traverse the entire path without fragmentation at an intermediate hop.

If a tunnel reduces the effective MTU, TCP needs to adjust segment size accordingly. PMTUD can help the source discover this limit. If required ICMP messages are blocked, the connection may suffer a PMTU black hole: small data passes through, while large packets are dropped.

Some routers/firewalls support TCP MSS clamping, which modifies the MSS in SYN packets to cap segment sizes across a tunnel. This is a measure for TCP; it does not replace PMTUD and does not adjust UDP datagram sizes.

### 4.2. Congestion Window and Receive Window

Even when the send buffer holds plenty of data and MSS allows large segments, the sender must still obey the limit on in-flight data. At a high level:

\[
FlightSize \leq \min(cwnd, rwnd)
\]

`cwnd` is adjusted by the sender to avoid network congestion; `rwnd` is advertised by the receiver to protect its receive buffer. If either window is small, the sender may only transmit less than an MSS or wait for ACKs before sending more.

When the receiver advertises Zero Window, the sender pauses new data and may use Zero Window Probes to check when the window reopens. This is flow control, not an MTU-based segmentation rule.

### 4.3. Pacing and Send Scheduling

The TCP stack can space out segments over time instead of pushing all data in a single burst. Pacing helps control the rate at which packets enter the network, reducing bursts and preventing sudden queue buildup.

Pacing primarily affects when segments are sent; it does not necessarily change segment byte boundaries. A stream may be split into equally sized segments that are transmitted at paced intervals.

### 4.4. Nagle's Algorithm and Small Data

**Nagle's algorithm** can reduce the number of tiny segments by holding newly written small data while previously sent data remains unacknowledged, then coalescing more bytes or sending when conditions allow. Its goal is to reduce overhead caused by many tiny packets.

Nagle's algorithm can affect latency for interactive applications if an application sends small chunks and waits for replies in an incompatible pattern. Some applications set `TCP_NODELAY` to disable Nagle when small data must be sent immediately; this choice can increase segment count and overhead.

Nagle does not turn TCP into a message protocol. Nor does it guarantee that every group of small writes will be merged into one segment; actual behavior depends on ACK timing, data volume, and the TCP stack.

## 5. The Receiver Reassembles Segments into a Byte Stream

### 5.1. Receiving, Checking, and Ordering

When IP passes a packet up to TCP, the receiver verifies the header, checksum, sequence number, and connection state. Valid data is placed into the buffer slot corresponding to its byte position in the stream.

If bytes arrive contiguously starting from the expected position, TCP can place them into the receive buffer for the application to read. If there is a gap, subsequent data can be held out of order until the missing range arrives.

### 5.2. Applications Read Based on Available Bytes

An application reads TCP using `recv()` or an equivalent API. A single read typically returns up to the number of bytes the application requested and that are currently available to read; it does not wait for segment boundaries or `send()` call boundaries.

For example, the sender sends 3,000 bytes and TCP splits them into three 1,000-byte segments. The receiver might:

- Return 3 `recv()` calls of 1,000 bytes each.
- Return 1 call of 3,000 bytes if all data is ready and the buffer is large enough.
- Return multiple calls with different sizes, such as 600, 1,400, and 1,000 bytes.

As long as there is no error or abnormal connection close, the sequence of bytes read by the application matches the exact order sent by the sender.

### 5.3. Applications Need Their Own Framing

If an application sends two messages `HELLO` and `WORLD`, the receiver may get `HELLOWORLD` in a single read. If an application sends a 10 KB message, the receiver may read it across multiple `recv()` calls.

An application protocol can use a length prefix:

```text
+------------------+-------------------------+
| Length (4 bytes) | Message body (N bytes)  |
+------------------+-------------------------+
```

The receiver reads all 4 length bytes, then continues reading until it has all N body bytes. This approach preserves message boundaries at the application layer without relying on TCP segments.

## 6. Retransmission and Re-segmentation

### 6.1. TCP Retransmits Unacknowledged Byte Ranges

If a segment is lost or the sender does not receive an appropriate ACK, TCP can retransmit the unacknowledged data. The sequence number of retransmitted data points to the exact byte range needing recovery; the sender does not allocate a new byte range for the copy.

For example, the original segment carried `Seq=3000, Len=500`. If retransmission is required, the sender can resend range `3000–3499`. The receiver recognizes already-held bytes or fills in the missing range, then sends the corresponding ACK.

### 6.2. Retransmitted Segments Need Not Have the Same Size

TCP needs to recover the byte stream, not recreate the exact original packet shapes. If PMTU, MSS, windows, or send state have changed, the unacknowledged byte range can be re-segmented into segments of different sizes.

For example, the sender may initially send a 1,460-byte segment, but during recovery send two smaller segments. The sequence number and new payload range determine which bytes are being retransmitted.

### 6.3. ACKs and Retransmissions Affect Send Pacing

ACKs free up part of the in-flight data, allowing the sender to push more bytes into the network if `cwnd` and `rwnd` permit. When data is lost, recovery and congestion control can adjust `cwnd`, changing segment counts and subsequent transmission rates.

Therefore, an application sending continuously does not mean the sender always emits segments at MSS size or at a constant rate. Packetization varies according to network feedback and TCP state.

## 7. Segmentation Offload: Why Captures Can Show Very Large Segments

### 7.1. TSO and GSO on the Sending Side

In modern systems, the kernel can hand a large data buffer to the NIC or network layer and let hardware/software split it into proper segments before placing it on the wire. Related mechanisms include:

- **GSO (Generic Segmentation Offload):** the kernel defers splitting a large buffer into small packets until later points in the stack.
- **TSO (TCP Segmentation Offload):** the NIC splits large TCP data into MSS-sized segments during transmission.

With offload, the CPU does not have to process every individual segment at every step. This can improve performance during large data transfers.

### 7.2. GRO and LRO on the Receiving Side

On the receiving side:

- **GRO (Generic Receive Offload):** the kernel can coalesce multiple consecutive packets into a larger buffer to reduce processing overhead.
- **LRO (Large Receive Offload):** some NICs/drivers can coalesce packets in hardware or the driver.

These mechanisms reduce per-packet processing overhead, but cause a capture point on the host to observe coalesced data units.

### 7.3. Why Wireshark Displays Payloads Larger Than MSS

If you capture directly on a host using TSO/GSO/GRO/LRO, Wireshark or `tcpdump` may record buffers larger than an actual segment on the wire. For example, a capture on the sending host may show a TCP packet with a 32 KB payload even though the NIC splits it into multiple small segments before transmitting.

This does not necessarily mean packets exceed the MTU on the wire. To verify actual segment sizes:

- Capture at a network point outside the host, such as a switch mirror/SPAN port or an appropriate TAP device.
- Check the NIC's offload status.
- Compare captures from both sides and cross-check against NIC statistics.
- Do not conclude an MTU error solely from an oversized packet in a host-local capture.

## 8. Python Example and Packet Interpretation

### 8.1. Client Sending a Large Buffer

```python
import socket

payload = b"A" * 4000

with socket.create_connection(("192.0.2.50", 9000)) as sock:
    sock.sendall(payload)
```

`sendall()` attempts to send all 4,000 bytes per application logic. It does not require TCP to produce a single segment. If the effective MSS is 1,460 bytes, TCP might segment it into 1,460-, 1,460-, and 1,080-byte payloads as in the earlier example, though actual sizes also depend on windows, pacing, options, and offload.

### 8.2. Server Reading Data into a Buffer

```python
import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
    server.bind(("0.0.0.0", 9000))
    server.listen(1)
    conn, peer = server.accept()

    with conn:
        chunks = []
        total = 0
        while total < 4000:
            chunk = conn.recv(1024)
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)

        received = b"".join(chunks)
        print("received bytes:", len(received))
```

The server reads up to 1,024 bytes per `recv()` call. The number of reads and the byte count returned per call do not necessarily match the number of segments emitted by the sender. Applications must use framing or know the data length in advance if they need to determine when a message is complete.

### 8.3. Reading a Packet Capture

Suppose Wireshark shows the segments:

```text
Seq=1001, TCP Len=1460
Seq=2461, TCP Len=1460
Seq=3921, TCP Len=1080
```

Interpretation:

- The first segment carries bytes 1001–2460.
- The second segment starts at 2461 because the previous segment carried 1,460 bytes.
- The last segment starts at 3921 and carries 1,080 bytes.
- Total payload is 4,000 bytes.

If Wireshark displays a single 4,000-byte packet in a host capture, check offload settings and capture location before concluding the sender put a 4,000-byte IP packet onto the wire.

## 9. Tools for Observing Segmentation

### 9.1. Wireshark

Select a TCP stream and inspect the fields:

- `Sequence Number`: first byte of the TCP payload.
- `Acknowledgment Number`: next byte the receiver is expecting.
- `TCP Segment Len`: number of decoded TCP payload bytes.
- `Header Length`: total TCP header length, including Options.
- `Next Sequence Number`: next sequence number after the payload and SYN/FIN if present.
- `Maximum Segment Size`: MSS advertised in SYN.

Some useful display filters:

```text
tcp.stream eq 0
tcp.len > 0
tcp.hdr_len > 20
tcp.analysis.retransmission
tcp.analysis.out_of_order
```

Replace `0` with the stream number you want to inspect. Field names may vary across Wireshark versions; you can use autocomplete in the filter bar to confirm.

### 9.2. tcpdump

Capture TCP traffic to a target host:

```bash
sudo tcpdump -ni eth0 -s 0 -w tcp-segmentation.pcap 'tcp and host 192.0.2.50'
```

Open the pcap file in Wireshark to analyze sequence ranges, payload lengths, MSS, and retransmissions. Choose the right interface and test traffic you are authorized to observe.

### 9.3. ss

On Linux, `ss -ti` displays socket TCP information:

```bash
ss -ti dst 192.0.2.50
```

Depending on kernel and iproute2, output may include RTT, congestion window, retransmissions, pacing rate, and window details. These metrics help explain why a sender does not always emit segments at maximum MSS.

### 9.4. iperf3

`iperf3` generates a continuous TCP stream to observe throughput between two test endpoints.

On the server:

```bash
iperf3 -s
```

On the client:

```bash
iperf3 -c 192.0.2.50 -t 20
```

The results show measured throughput; they do not by themselves explain how individual application buffers were split into segments. Combine `iperf3` with packet captures and socket statistics to understand packetization. Do not run heavy load tests on production networks without authorization.

## 10. Diagnostic Workflow for Abnormal Segment Sizes

When you see TCP segments that are too small, too large, or uneven, check in order:

1. **Identify the right TCP stream and direction.** A connection has two directions, and each has its own sequence space.
2. **Check MSS in SYN/SYN-ACK.** Determine how many bytes each endpoint advertised it can receive.
3. **Check MTU/PMTU.** See whether there is a VPN, PPPoE, tunnel, VLAN, or network segment with a lower MTU.
4. **Calculate actual headers.** Account for IPv4/IPv6, TCP options, and extension headers if present.
5. **Inspect payload length and sequence ranges.** A small segment may simply be leftover data or an application sending few bytes.
6. **Check windows and pacing.** `cwnd`, `rwnd`, Zero Window, and pacing can limit the amount of data sent each time.
7. **Check Nagle and TCP_NODELAY.** These settings can affect how small data chunks are sent.
8. **Check retransmissions and reordering.** TCP can re-segment unacknowledged byte ranges.
9. **Identify capture location and offload.** TSO/GSO/GRO/LRO can make captured packets look different from segments on the wire.
10. **Correlate metrics from both ends.** When needed, capture at both sender and receiver to determine packetization, loss, and data delivery timing.

Do not conclude a connection has an MTU issue just because a host capture shows packets larger than 1,500 bytes. Verify the capture point, offload settings, and actual packet sizes on the link.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| One `send()` creates one TCP segment | TCP can split or coalesce bytes from multiple writes. |
| One `recv()` receives exactly one segment | `recv()` returns currently available bytes and does not preserve segment boundaries. |
| MSS is the IP packet size | MSS only counts TCP payload; IP and TCP headers are outside MSS. |
| Every segment must equal MSS | Final segments, small data, or window limits can produce smaller segments. |
| TCP numbers packets | TCP sequence numbers count bytes in the stream. |
| ACK increments by one per segment | ACK indicates the next expected byte and can acknowledge multiple segments. |
| Retransmissions must have the exact original segment size | TCP can re-segment the unacknowledged byte range with different sizes. |
| A host packet capture always reflects frames on the wire | Offload can cause captures to show coalesced or unsegmented buffers. |
| Small segments are always a performance bug | They can be small application data, stream endings, pacing, or Nagle behavior. |
| Increasing MSS always increases throughput | An MSS too large for PMTU can cause fragmentation or packet loss; throughput also depends on many other factors. |

## 12. Self-Check

**Scenario 1:** An application calls `sendall()` with 5,000 bytes. The effective MSS is 1,460 bytes. If illustrated by dividing maximally by MSS, how many segments could the data become and what is the payload of each segment?

**Hint:** It could be split into `1460 + 1460 + 1460 + 620`, which is 4 segments. This is an illustrative division; actual TCP also considers windows, pacing, options, and send conditions.

**Scenario 2:** A segment has `Seq=7000` and a payload length of 800 bytes. At what sequence number will the next contiguous segment start?

**Hint:** The segment occupies bytes 7000–7799; the next sequence number is 7800.

**Scenario 3:** A server sends 2,000 bytes in one `sendall()` call, but the client receives them across three `recv()` calls. Is this a TCP bug?

**Hint:** No. TCP is a byte stream; send and receive boundaries are not preserved. The application needs framing if it wants to identify messages.

**Scenario 4:** Wireshark on the sending host shows a 32 KB TCP payload, while the Ethernet MTU is 1,500 bytes. What should you check before concluding packets exceed the MTU?

**Hint:** Check TSO/GSO and the capture location. The NIC may split the large buffer into multiple segments before putting them on the wire.

**Scenario 5:** A connection has an MSS of 1,460 bytes, yet many segments carry only 200 bytes. What could be the causes?

**Hint:** The application may only be sending small byte amounts, Nagle may be influencing coalescing timing, or windows/pacing/send state may be limiting the amount of data emitted.

## Conclusion

TCP splits a byte stream into segments based on MSS, PMTU, actual headers, and the connection's send state. Sequence numbers identify the byte range in each segment; ACKs confirm the next expected byte. The receiver reassembles data in order and buffers out-of-order data until gaps are recovered. `send()`/`recv()` boundaries are neither segment boundaries nor message boundaries. When analyzing packet sizes, examine MSS, MTU, windows, pacing, Nagle, retransmission, and segmentation offload to distinguish normal TCP behavior from configuration or performance issues.
