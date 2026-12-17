# Urgent Pointer and Urgent Data Limits

TCP provides a reliable, ordered byte stream. In the TCP header there are two fields related to urgent data: the **URG** flag and the **Urgent Pointer** field. They allow one endpoint of a connection to mark a position in the byte stream to notify the application that there is data needing special attention.

This mechanism is commonly called TCP urgent data or out-of-band (OOB) data. However, it does not create a separate transmission channel outside the TCP stream. Urgent data still belongs to the connection's sequence space and remains subject to TCP acknowledgments, retransmissions, flow control, and congestion control. Understanding this limitation helps avoid confusing URG with a packet prioritization mechanism or a low-latency path.

## 1. Position of Urgent Pointer in the TCP Header

The basic TCP header has a minimum length of 20 bytes. The Urgent Pointer field occupies the last two bytes of the fixed header portion, at byte offsets 18 and 19 from the start of the TCP header. It is an unsigned 16-bit integer field transmitted in network byte order (big-endian).

Related fields in the header:

| Field | Size | Meaning |
|---|---:|---|
| Sequence Number | 32 bits | Sequence number of the first byte in the segment within the TCP sequence space |
| Flags | Control bits | Includes URG, ACK, PSH, RST, SYN, and FIN |
| Urgent Pointer | 16 bits | Offset used to identify the ending boundary of urgent data when URG is set |

**URG** is one bit in the control flags group. When URG equals 1, Urgent Pointer is meaningful and the receiving TCP stack must process the urgent position information. When URG equals 0, applications and analysts should not interpret the Urgent Pointer field's value as an urgent data marker.

~~~text
TCP header (basic fields, not to scale)

  0                   15 16                  31
 +----------------------+----------------------+
 | Source Port          | Destination Port     |
 +----------------------+----------------------+
 | Sequence Number                             |
 +---------------------------------------------+
 | Acknowledgment Number                       |
 +----------+--------+-------------------------+
 | Data     | Flags  | Window                  |
 | Offset   | URG... |                         |
 +----------------------+----------------------+
 | Checksum              | Urgent Pointer      |
 +----------------------+----------------------+
 | Options (if any) and Padding                |
 +---------------------------------------------+
 | Data                                        |
 +---------------------------------------------+
~~~

The Urgent Pointer field always occupies two bytes in the basic TCP header, even when URG is not set. It is not a payload length field, not a receive window, and not an absolute 32-bit sequence number.

## 2. What Does Urgent Pointer Mark?

According to the current TCP specification, Urgent Pointer represents an offset from the segment's Sequence Number to the sequence number of the byte **immediately following the urgent data**. In other words, adding the pointer value to the Sequence Number determines the ending boundary of the region marked urgent in the sequence space.

Simple example:

- The segment has Sequence Number 1000.
- URG is set.
- Urgent Pointer equals 5.

The boundary after the urgent data lies at sequence number 1005. If the urgent region begins right at the first byte of this segment, the bytes with sequence numbers 1000 through 1004 are the five bytes preceding that boundary.

~~~text
Sequence Number = 1000
Urgent Pointer  = 5

Bytes in sequence space:
  1000   1001   1002   1003   1004   1005
  [ U ]  [ U ]  [ U ]  [ U ]  [ U ]  ^
   <--------- urgent data ---------> |
                                     +-- byte immediately after urgent region
~~~

The example above assumes urgent data begins at the segment's Sequence Number. In practice, the application and TCP stack must consider the marker's position across the entire byte stream; the pointer is not an independent message length field.

Sequence Number is 32 bits wide and advances with the number of bytes in the stream, modulo 2^32. Therefore, when computing the boundary, addition is interpreted within the TCP sequence space and can cross the sequence number wrap-around point. Do not compare Sequence Numbers as plain integers while ignoring modular arithmetic and TCP's valid window rules.

## 3. Urgent Data Remains Within the TCP Stream

The name out-of-band is easily misunderstood. TCP urgent data is not sent over a second connection and does not bypass TCP's reliable delivery mechanisms. The data still occupies byte positions in the stream:

- The sender still numbers bytes with Sequence Number.
- The receiver still acknowledges bytes with ACK.
- If a segment carrying urgent data is lost, TCP still detects and retransmits the data through its normal mechanisms.
- Urgent data remains subject to flow control and congestion control.
- The byte order of the TCP stream is preserved when delivering data normally.

URG only marks a special position so the socket layer or application can recognize it. It does not make routers forward the segment faster, does not expand the receive window, does not bypass network queues, and does not guarantee the application will be scheduled immediately.

Some operating systems provide a separate way to read urgent data via socket APIs. Some operating systems allow placing urgent data inline in the normal read stream while marking the urgent boundary. Regardless of which mode the application selects, the data retains its ordering relationship with other bytes in the same connection.

## 4. The 16-Bit Limit of Urgent Pointer

Urgent Pointer is a 16-bit unsigned field, so representable values range from 0 to 65,535. Because the pointer is an offset in sequence space, a single header value can specify a boundary at most 65,535 byte positions ahead of the segment's Sequence Number.

This limit must be understood accurately:

- It is the limit on the offset that a single Urgent Pointer field can represent within one segment.
- It is not a limit on the total number of bytes a TCP connection is allowed to transmit.
- It is not a limit on the total payload of a TCP segment; segment size is bounded by MSS, MTU, windows, and other factors.
- It also does not mean an application can send a 65,535-byte urgent message and receive prioritized or special delivery guarantees.

If an application needs to mark a very long data region, a single pointer cannot represent an arbitrary distance greater than 65,535 bytes from the segment being examined. TCP can continue transmitting segments with corresponding sequence space information, but how different stacks and socket APIs expose multiple consecutive urgent markers is not uniform. Applications should not rely on stretching the OOB mechanism into a long-message channel.

The 16-bit limit of the pointer also does not alter the 32-bit sequence number range. The two fields have different functions and sizes: Sequence Number locates bytes across the connection's entire sequence space; Urgent Pointer is a short offset used to mark a boundary relative to a segment.

## 5. Historical Differences in Interpretation

The current TCP specification defines Urgent Pointer as the position of the byte immediately after the urgent data. However, some older TCP implementations—especially systems following the historical BSD convention—interpret the pointer as the position of the last byte belonging to the urgent region. This one-byte discrepancy can cause errors when two endpoints use incompatible conventions.

RFC 6093 discusses compatibility issues with the urgent mechanism and recommends cautious handling. RFC 9293 is the current TCP specification and retains the post-urgent-data boundary phrasing. When writing applications intended to run across multiple operating systems, test the actual behavior of target stacks rather than assuming every API exposes the marker identically.

Differences also appear at the application interface:

- Some APIs allow reading a single OOB byte separately using the MSG_OOB flag.
- Some stacks may only support or expose a single urgent byte according to that OS's common convention.
- The SO_OOBINLINE option can place urgent data into the normal read stream instead of requiring a separate read.
- How urgent events are notified via select(), poll(), or equivalent mechanisms is platform-dependent.

Therefore, a cross-platform application should not use TCP urgent data as a general-purpose framing mechanism for messages of arbitrary length.

## 6. Sending and Receiving Urgent Data via Sockets

On Unix-like operating systems, socket APIs typically provide the **MSG_OOB** flag to send or receive out-of-band data associated with a TCP connection. Illustrative example sending one byte:

~~~c
char urgent_byte = '!';

ssize_t sent = send(sock, &urgent_byte, 1, MSG_OOB);
if (sent < 0) {
    perror("send MSG_OOB");
}
~~~

The receiver can read OOB data using:

~~~c
char urgent_byte;

ssize_t received = recv(sock, &urgent_byte, 1, MSG_OOB);
if (received < 0) {
    perror("recv MSG_OOB");
}
~~~

This is an API illustration, not a complete program. The socket must be a connected TCP socket; production code must handle connection state, transient errors, timeouts, and cases where no OOB data is available to read yet. Behavior with multiple urgent bytes and synchronization with the normal data stream depend on the operating system.

Applications can wait for urgent events using multiplexing mechanisms. On select()-style APIs, the socket is typically placed in the exceptional set; with poll(), some systems use the POLLPRI event. Once notified, the application must still invoke the appropriate read API and handle the marker according to platform rules.

If **SO_OOBINLINE** is enabled, urgent data can be placed into the normal receive stream. In this mode, the application typically needs to know the marker position to determine which byte belongs to the urgent region. Some systems provide an ioctl such as SIOCATMARK to check whether the socket has read up to the mark. Exact API names and support details must be confirmed on the deployment platform.

Do not use MSG_OOB for all control messages. If an application needs multiple message types, varying lengths, or explicit processing order, an application protocol with a message-type field and a length field is far easier to test and keep compatible.

## 7. Distinguishing URG from Other TCP Flags

URG is often confused with PSH or ACK because all three are control flags in the TCP header. They serve different purposes:

| Flag | Function | What the flag does not mean |
|---|---|---|
| URG | Indicates Urgent Pointer is meaningful and marks an urgent data boundary | Does not create a separate channel or guarantee network prioritization |
| PSH | Requests the TCP stack to push received data up to the application rather than waiting for more data | Does not mark OOB data and does not replace framing |
| ACK | Indicates the Acknowledgment Number field is meaningful | Does not mean all data in the segment is urgent data |
| SYN | Establishes and synchronizes sequence space when opening a connection | Not used to signal urgent data |
| FIN | Signals the end of the sending stream in the corresponding direction | Not the end marker of an application message |

URG and PSH can appear together in the same segment, yet they remain two independent signals. PSH does not make the application skip earlier bytes in the stream; URG likewise does not override byte-stream reading rules.

## 8. Observing URG and Urgent Pointer in Packet Captures

When analyzing TCP, inspect the URG flag, Sequence Number, and Urgent Pointer value together. Looking only at a pointer number without checking the URG flag can lead to false conclusions, because this field has no urgent meaning when URG is cleared.

In Wireshark, you can filter segments with URG set using:

~~~text
tcp.flags.urg == 1
~~~

You can select a segment and expand the TCP section to view Sequence Number, the URG flag, and Urgent Pointer. If you need to search for specific pointer values, a commonly used field filter is:

~~~text
tcp.urgent_pointer > 0
~~~

On Linux, tcpdump can filter on the URG bit in the TCP header's flags byte:

~~~bash
sudo tcpdump -i eth0 -nn -vv 'tcp[13] & 0x20 != 0'
~~~

In the BPF expression above, TCP byte offset 13 contains the basic control flags; the mask 0x20 tests the URG bit. Captures can show which segments had URG set and what sequence number and pointer were advertised, but understanding how the application handled the marker still requires correlating logs or socket code on both endpoints.

When analyzing, check:

1. Whether URG is actually set.
2. Whether the segment's Sequence Number and Urgent Pointer yield a valid boundary in the sequence space.
3. Whether preceding and following segments continue the same data stream.
4. Whether the receiving application uses MSG_OOB, SO_OOBINLINE, or another socket mechanism.
5. Whether packet loss, retransmissions, or differences between two operating systems could alter how the application observes the marker.

A segment with URG does not prove that the data was processed immediately by the application. A capture only shows wire-level information at the capture point; it does not tell you the exact moment the receiving process got CPU time or finished processing.

## 9. Application Scenarios and Design Choices

### Interrupt Signals in Terminal Applications

An interactive terminal application may need to tell the remote process that the user just requested interrupting a running operation. Some legacy protocols used the TCP urgent mechanism to mark such control data. The marker allowed the application to detect a special event in the stream.

However, if a program must run across multiple operating systems, you must verify urgent pointer conventions and OOB APIs on each platform. An explicitly structured control message in the application protocol is usually easier to maintain.

### Sending Control Commands in a Custom Protocol

Suppose an application transfers a large file and occasionally needs to send a stop command. If the stop command sits behind megabytes of data in the same TCP stream, it still must wait for preceding bytes to be delivered in order. Marking a trailing byte with URG does not turn it into a priority packet that overtakes earlier data on the network.

If control must be independent of file transfer, you can design a separate control channel or a multiplexed protocol with multiple streams. Consider security, authentication, state synchronization, and handling when one of the channels drops.

### Long or Multi-Type Urgent Messages

If control data can be hundreds of kilobytes long, has multiple message types, or requires business-level retries, Urgent Pointer is not the right mechanism. Design application-layer framing instead, for example:

- A message type field to distinguish commands, data, and responses.
- A length field so the receiver knows how many bytes to read.
- A request ID to correlate responses with corresponding operations.
- Prioritization policies and queue limits at the application layer.

If messages still share a single TCP connection, they still obey the stream's byte ordering. To reduce head-of-line blocking between data types, consider a multi-stream architecture or transport channel suited to your latency requirements.

## 10. Common Misconceptions

- **URG means routers prioritize the segment:** incorrect. URG is a TCP-layer signal; it does not automatically alter router scheduling or QoS policies.
- **Urgent data sits outside the TCP stream:** incorrect. Urgent bytes still have sequence numbers and are subject to ACKs, retransmissions, flow control, and congestion control.
- **Urgent Pointer is the segment's payload byte count:** incorrect. It is an offset in sequence space from Sequence Number to the boundary after urgent data per the current specification.
- **The 16-bit pointer limits total TCP data to 64 KB:** incorrect. This limit applies to the offset the pointer field can represent, not the connection's total data.
- **URG and PSH are the same:** incorrect. URG marks urgent data information; PSH relates to pushing data up to the application.
- **One send(MSG_OOB) always creates a multi-byte urgent message:** incorrect. APIs and implementations differ; many platforms expose OOB as a single byte or a marker.
- **Setting URG guarantees immediate application processing:** incorrect. Process scheduling, socket buffers, and system load still affect processing time.

## 11. Key Takeaways

- Urgent Pointer is a 16-bit field at bytes 18–19 of the basic TCP header.
- The pointer field is only meaningful when the URG flag is set.
- Per the current TCP specification, the pointer identifies the sequence number of the byte immediately after urgent data, measured as an offset from the segment's Sequence Number.
- The maximum value of 65,535 limits the offset representable in a single pointer field; it does not limit the connection's total data.
- Urgent data remains within the TCP sequence space and is subject to reliability, flow control, and congestion control mechanisms.
- Operating systems may differ in how they expose OOB data via sockets; compatibility must be verified.
- URG does not replace application framing and does not guarantee transmission priority on the network.

When you need to mark a special event in a TCP stream, clearly understand the meaning of URG, the boundary indicated by Urgent Pointer, and the field's 16-bit limit. For modern application protocols, explicit framing and a cleanly designed control channel are usually far easier to operate than relying on TCP urgent data.