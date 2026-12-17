# Urgent Data and Limitations of Using OOB

TCP provides an ordered byte stream. An application sends bytes into a socket and the receiving side reads that stream; TCP does not preserve the boundaries of individual send or write calls. However, TCP has a special mechanism called **urgent data**, often accessed by applications through the **out-of-band (OOB)** API. This mechanism lets an application mark a position in the byte stream to notify the other end that data requires immediate attention, such as an interrupt signal in an interactive terminal session.

The name OOB can be misleading. Urgent data still belongs to the TCP connection's sequence number space and remains subject to TCP's transport rules. URG does not create an independent network channel, does not guarantee that urgent bytes overtake previously sent bytes, and does not automatically turn data into high-priority packets on the wire.

This lesson explains the URG flag and urgent pointer, how socket APIs expose OOB data, differences across operating systems, and why this mechanism has limitations in modern applications.

## 1. What is urgent data?

A normal TCP stream can carry both regular data and application control information. If an application needs to signal a special event while the stream is transferring data, TCP provides two related header components:

- **URG flag:** a flag in the TCP header indicating that the urgent pointer is valid for this segment.
- **Urgent pointer:** a field indicating the boundary of the data region marked as urgent, based on TCP sequence numbers.

In modern TCP specifications, the urgent pointer identifies the sequence number of the octet **immediately following** the urgent data region. Interpretation of the urgent pointer historically differed across older implementations and OS APIs. When using socket APIs, applications should follow platform documentation rather than assuming the pointer always points directly at the urgent byte itself.

Urgent data was designed for interactive control scenarios. A historical example is a remote terminal session: a user sends an interrupt signal to ask the program at the other end to stop or cancel a running operation, even while regular data is still being transmitted in the session.

### URG is not a separate channel

Imagine an application sends:

~~~text
Regular data:          A B C
Marked data:                 X
Following data:                D E
~~~

TCP still numbers all bytes in the same sequence number space. The urgent pointer marks the boundary associated with X. An OOB API may allow the application to read the urgent byte separately from normal stream reads, but that data is not carried over a second connection or an independent channel.

Regular bytes preceding the urgent position still precede it in the TCP stream. TCP does not skip over those bytes to deliver the urgent byte to the application first. Being able to fetch data via a special `recv` call is socket-interface behavior, not evidence that the data traveled faster over the network.

## 2. How TCP marks the urgent region

The TCP header includes a sequence number and an urgent pointer. When URG is set, the receiver knows the urgent pointer is valid and can locate the urgent mark in the stream.

~~~text
Part of a TCP byte stream (illustration):

Sequence number increases per byte  ------------------------>

... [A] [B] [C] [X] [D] [E] ...
                  ^   ^
                  |   |
            urgent region
                      urgent pointer marks the boundary
                      immediately after the urgent region
~~~

The urgent pointer does not carry payload data itself. The data stays in the TCP payload; the URG flag and pointer only add positional metadata. The receiver must combine the segment's sequence number with the urgent pointer to determine that position in the stream.

URG is a TCP flag, not an IP or UDP flag. Nor is it equivalent to DSCP, IP precedence, or router QoS mechanisms. Network devices have no obligation to place segments carrying URG into a priority queue.

### Example with sequence numbers

Suppose the first byte in the illustration has sequence number 1000:

| Byte | Sequence number | Meaning |
|---|---:|---|
| A | 1000 | Regular byte |
| B | 1001 | Regular byte |
| C | 1002 | Regular byte |
| X | 1003 | Byte marked urgent |
| D | 1004 | Next regular byte |

Under the representation where the urgent pointer marks the boundary immediately after the urgent region, the pointer can point to sequence number 1004. This example only illustrates boundary identification; exact TCP header offset details and how APIs surface the data must be understood according to the TCP standard and OS documentation.

## 3. Reading and writing OOB via the socket API

On systems providing Berkeley sockets, applications can pass the `MSG_OOB` flag when sending or receiving:

~~~c
/* Send one urgent byte on a connected TCP socket. */
char urgent_byte = '!';
ssize_t sent = send(fd, &urgent_byte, 1, MSG_OOB);

/* Receive the urgent byte out-of-line. */
char received_urgent;
ssize_t n = recv(fd, &received_urgent, 1, MSG_OOB);
~~~

This is a conceptual API example. Real applications must check return values, handle errors, support non-blocking sockets, and account for OS differences. Do not assume all platforms allow sending or receiving multiple urgent bytes in the exact same way.

On many BSD-style socket implementations, OOB data is typically handled as a single urgent byte at a time. If an application sends multiple urgent writes before the receiver processes the previous mark, the urgent state can be updated or overwritten in an implementation-dependent way. Therefore, do not build a control protocol requiring a queue of multiple urgent messages solely on top of `MSG_OOB`.

### Two ways the receiver observes urgent data

Receivers typically have two options:

1. **Out-of-line:** `SO_OOBINLINE` is disabled; the application retrieves urgent data via `recv` with `MSG_OOB`. Regular data continues to be read through normal `recv`/`read` calls.
2. **Inline:** `SO_OOBINLINE` is enabled; urgent data is placed into the normal read stream at the mark position. The application reads bytes in stream order and can check for the urgent mark position.

Example enabling inline mode:

~~~c
int enabled = 1;
setsockopt(fd, SOL_SOCKET, SO_OOBINLINE,
           &enabled, sizeof(enabled));
~~~

Exact option names and usage details must be checked against the target OS. When inline mode is enabled, the application does not fetch the urgent byte using `recv(MSG_OOB)` in the usual out-of-line manner; it reads bytes through the regular data stream and checks the mark if special handling is needed.

### Detecting an urgent condition

Some APIs notify that a socket has an urgent condition:

- With `select`, the socket may appear in the exception set.
- With `poll`, the OS may report the `POLLPRI` event.
- On POSIX, `sockatmark()` can help determine whether the next read position is currently at the urgent mark.

These events indicate that an urgent condition exists or the urgent mark has been reached. They do not mean the application has already received and processed the urgent byte. The application must still read the data properly, manage socket state, and check the result of every call.

## 4. Why OOB does not guarantee data priority

The term out-of-band only describes how the application can access data through the socket API. At the transport layer, urgent data still belongs to the TCP stream:

- It is still numbered using sequence numbers.
- It still requires acknowledgment and TCP retransmission when needed.
- It remains subject to congestion control, flow control, and path conditions.
- Bytes preceding the urgent mark are not discarded or automatically bypassed.
- Segments carrying URG do not automatically receive higher priority in routers, firewalls, or NICs.

Consequently, if a large amount of regular data was sent before the urgent data, the receiver still has to obey stream ordering. OOB is not a mechanism to preempt TCP's transmit queue, nor is it a way to send control messages with guaranteed low latency.

### Comparing three easily confused concepts

| Concept | Effect | Guaranteed to bypass previously sent data? |
|---|---|---|
| TCP urgent/OOB | Marks an urgent position in the stream and exposes a special socket API | No |
| QoS/DSCP at IP | Marks a service class so the network can apply queuing policies | No absolute guarantee; depends on network policy |
| Separate control channel | Separates control messages from the main data stream at the application design level | Can reduce contention with the main stream, though still bounded by network and host resources |

If an application requires control messages to be processed ahead of bulk data in transit, that must be designed at the application layer or via an architecture with independent streams/channels. Simply setting the URG flag does not solve end-to-end scheduling and prioritization.

## 5. Limitations and cross-platform differences

The urgent mechanism has a long implementation history and several important variations:

**Urgent pointer discrepancies.** Older implementations disagreed on whether the pointer denoted the last urgent byte or the boundary immediately after the urgent byte. Modern TCP standards define the boundary as the sequence number of the octet immediately following the urgent region, but applications must rely on the OS socket API rather than parsing headers under historical assumptions.

**Urgent byte count differences.** Many BSD-style socket APIs support only one outstanding OOB byte. Behavior when sending multiple urgent bytes or when a new urgent mark arrives before the old mark is handled can vary. Do not use OOB as an arbitrary-length message queue.

**Event notification differences.** `select`, `poll`, `sockatmark`, `SO_OOBINLINE`, and `MSG_OOB` availability and exact semantics differ across operating systems and libraries. Test on every platform your application supports.

**Middleboxes can alter behavior.** Some firewalls, NATs, or middleboxes may handle the URG flag and urgent pointer inconsistently. A path that works in a test network can behave differently when traversing carrier or enterprise network gear.

**Unsuitable for general application protocols.** OOB does not provide framing, authentication, separate encryption, application-layer processing ACKs, or priority queuing. Applications must still define how to identify, validate, and respond to control messages.

Because of these differences, many modern protocols and applications avoid relying on TCP urgent data. If you must support a legacy protocol that uses OOB, test both inline and out-of-line modes, multiple urgent marks, connection resets, and traversal through middleboxes.

## 6. Example: interrupt signal in a terminal session

Suppose a user runs a long-running command in a remote terminal session. The user wants to send an interrupt signal while the endpoint still has regular data in flight.

A historical terminal protocol might use the urgent mechanism to signal a control marker such as Data Mark, combined with protocol rules to interpret a synchronization or interrupt event. TCP provides only the urgent mark and position in the stream; the meaning "abort the current command" is decided by the terminal protocol and applications at both ends.

Conceptual flow:

~~~text
Client application
    |
    | regular terminal data
    | control signal marked urgent
    v
TCP socket / network
    |
    | receiver gets urgent condition
    v
Server application
    |
    | interprets per terminal protocol
    v
Handles interrupt or session synchronization
~~~

You cannot conclude that the command on the server will stop the instant URG appears. The urgent byte still has to reach the receiver, the application has to wake up, read the data, and execute the corresponding action. If the server is busy or does not handle the urgent condition, the actual effect can still be delayed.

In a modern application, this same requirement is usually expressed as an explicit control message in the protocol, a dedicated control channel, or a well-defined cancellation mechanism. That makes format, acknowledgment, permissions, and late-arrival behavior explicit.

## 7. Observing urgent data with packet analysis tools

### Wireshark

You can filter TCP segments carrying the URG flag:

~~~text
tcp.flags.urg == 1
~~~

When selecting a segment, inspect:

- Source/destination IP addresses and ports;
- TCP sequence number and acknowledgment number;
- Whether the URG flag is set;
- Urgent pointer value;
- Payload and immediately preceding/following segments;
- Retransmissions, duplicate ACKs, or signs of packet loss around that data region.

A packet with the URG flag only shows that the segment marks an urgent condition. It does not prove the receiver read the OOB byte or that the application took the corresponding action. To verify application behavior, correlate with logs or traces at both ends.

### tcpdump

On Linux, you can capture TCP packets and show verbose details:

```bash
sudo tcpdump -nn -vv 'tcp port 23'
```

Replace port 23 with your test session port. In the output, look for TCP flags showing URG and the urgent pointer if your tcpdump version and decoder display it. You can save the capture to open in Wireshark:

```bash
sudo tcpdump -nn -s 0 -w urgent-test.pcap 'tcp port 23'
```

Only capture packets on systems and sessions you are authorized to observe. When analyzing, compare captures at both sender and receiver to see whether flags or the pointer were modified in transit.

### Socket-level inspection

When an application uses OOB, log the following events:

- When the socket reports an urgent condition;
- Result of `recv(MSG_OOB)` or inline read operations;
- Current read position relative to the urgent mark;
- Number of regular bytes read before and after the mark;
- Socket errors, connection state, and action taken by the application.

If packet captures show URG yet the application receives no event, inspect the `SO_OOBINLINE` setting, `select`/`poll` usage, reads preceding the urgent mark, and platform API differences. If sender and receiver see different pointers, examine middleboxes and capture decoding.

## 8. Design choices for new applications

Before using TCP OOB, ask whether the application truly needs an urgent mark inside a byte stream or simply needs higher-priority control messages.

| Need | Design approach to consider |
|---|---|
| Send a command to cancel an active operation | Use a cancellation token or an explicit `CANCEL` message with a request ID. |
| Transfer data and control messages independently | Use two logical streams or a separate control channel. |
| Prioritize certain messages within one connection | Define framing, message types, and application-layer priority queues; note TCP still orders bytes on the wire. |
| Send small, loss-tolerant, low-latency messages | Consider UDP with explicitly defined sequence numbers, timeouts, and loss policies. |
| Support a legacy terminal protocol that relies on urgent data | Implement per protocol spec and test on target OSes and middleboxes. |

If using a single TCP connection, a control message written behind a large volume of queued data may still have to wait behind preceding bytes. A separate control connection can reduce this at the application layer, though not absolutely, because both connections still share the network path, routers, bandwidth, and server resources.

A well-designed control protocol should have explicit message types, request IDs, result confirmations if needed, duplicate handling rules, and timeouts. If a cancel command arrives after the work has already finished, the server must have deterministic behavior rather than arbitrary interpretation.

## 9. Process for diagnosing when OOB does not work as expected

1. **Confirm the application actually uses OOB:** check `send`/`recv` calls for `MSG_OOB` and whether `SO_OOBINLINE` is enabled on the socket.
2. **Check the urgent condition:** verify `select`/`poll` reports the appropriate event and the application handles it.
3. **Check the mark position:** use `sockatmark` if supported by the platform; identify which regular data still sits before the urgent mark.
4. **Capture at both ends:** filter `tcp.flags.urg == 1`, compare sequence numbers, urgent pointer, and payloads.
5. **Check the path:** if flags or pointers differ, test in a controlled network and check firewalls, NATs, or middleboxes.
6. **Check application semantics:** verify the receiving application interpreted the urgent byte per protocol rules and executed the expected action.
7. **Re-evaluate the design:** if multiple urgent messages, guaranteed latency, or broad compatibility are needed, migrate to explicit control messages or a well-specified separate channel.

## 10. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| OOB travels on a second TCP connection. | OOB is a socket API way to access urgent data; bytes remain in the same TCP stream. |
| URG makes the urgent byte leapfrog all regular bytes. | Bytes before the urgent mark stay ahead in sequence space and must be processed in TCP order. |
| URG is equivalent to QoS or DSCP. | URG marks an urgent position in TCP; QoS is a network traffic classification and queuing policy. |
| TCP urgent data is always an arbitrary-length message. | Many APIs/implementations support only one outstanding OOB byte; multi-byte urgent behavior varies. |
| Seeing URG at the receiver means the application handled the urgent command. | The flag only signals an urgent condition; the application must still receive, interpret, and act on it. |
| UDP has an OOB mechanism like TCP. | UDP has no URG flag or urgent pointer; applications must define message types and priorities themselves. |

## 11. Summary

- TCP urgent data uses the URG flag and urgent pointer to mark the boundary of data needing attention in the byte stream.
- Urgent data remains within TCP's sequence number space and is subject to retransmission, ACKs, flow control, and congestion control.
- `MSG_OOB` allows accessing urgent data out-of-line on supporting socket APIs; `SO_OOBINLINE` places the data into the normal read stream.
- `select`/`poll` can signal an urgent condition; `sockatmark` helps determine whether the read position is at the urgent mark on supporting platforms.
- OOB is not an independent priority channel, does not skip preceding bytes, and does not guarantee low latency.
- Pointer interpretation, OOB byte counts, and event notifications have historical OS differences. Follow standards and platform documentation.
- For new applications, explicit control messages or a separate channel are usually easier to test and more portable.

### Self-check

1. How do the URG flag and urgent pointer work together with sequence numbers to mark an urgent region?
2. Why does the receiver being able to read data with `recv(MSG_OOB)` not mean the urgent byte overtook preceding bytes on the network?
3. How does `SO_OOBINLINE` change the way an application reads urgent data?
4. A packet capture shows the URG flag set. What else must be checked to confirm the application actually processed the event?
5. Why should you not use TCP OOB as a queue of multiple priority messages in a new protocol?
6. If an application needs to send a CANCEL command while a large data stream is transferring, compare an in-connection control message against a separate control channel.
