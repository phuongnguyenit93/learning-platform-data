# Datagrams Larger Than the Read Buffer and Truncation Risks

UDP preserves datagram boundaries: each send creates an independent unit of data at the UDP layer. On the receiving side, a single socket read retrieves one datagram from the queue. If the buffer provided by the application is smaller than the datagram, the excess data may be truncated and discarded. The missing portion is not returned on the next read; the next read retrieves the next datagram in the queue.

This is an easy bug to overlook because the application still receives part of the data and may process it as if the message were complete. Consequences can include parsing failures, missing trailing fields, mismatched application checksums or signatures, or misinterpreted data.

Three scenarios must be distinguished:

- **Truncation at the receive API:** the datagram reached the socket, but the buffer passed to the `recv` call was too small, so only the leading portion was copied to the application.
- **Receive-queue overflow:** the kernel had no room left in the socket queue to hold the incoming datagram, so the datagram may be dropped before the application reads it.
- **IP fragmentation/reassembly failure:** the IP packet was fragmented in transit and a fragment went missing; IP could not reassemble the packet, so UDP never received the datagram.

In the `NETWORK_PROTOCOL_TCP_UDP` module, this lesson explains how UDP handles datagrams larger than the read buffer, how to detect and handle truncation flags, the difference between a single-read buffer and the socket receive buffer, and how to design safe message sizes. After this lesson, you will be able to select appropriate buffer sizes, write receive code with truncation checks on Linux/Unix and Windows, and diagnose issues using Wireshark and OS statistics.

## 1. UDP Preserves Datagram Boundaries

TCP provides a byte stream. A single `read()` call can return a partial chunk, multiple chunks coalesced together, or fewer bytes than requested. The application must determine message boundaries itself.

UDP works differently: each datagram is an independent unit. If the sender calls `sendto()` three times to send three datagrams, the receiver reads each datagram individually via corresponding socket reads, provided they arrive and are queued successfully.

~~~text
Sender:
sendto("HELLO")
sendto("WORLD")
sendto("BYE")
     |
     v
Separate UDP datagrams
     |
     v
Receiver:
recvfrom() -> "HELLO"
recvfrom() -> "WORLD"
recvfrom() -> "BYE"
~~~

Datagram boundaries are preserved, yet UDP does not guarantee datagrams will arrive, arrive in order, or arrive only once. If a datagram is truncated at the application buffer, the next `recv` call does not continue reading the remaining part of that datagram.

## 2. What Happens When the Buffer Is Smaller Than the Datagram?

Suppose the sender transmits a datagram with a 2000-byte payload, while the receiving application only supplies a 1200-byte buffer:

~~~text
UDP datagram arriving at socket:
+----------------------------------------------------------+
|                 2000-byte payload                        |
+----------------------------------------------------------+

Application buffer:
+----------------------------------+
|        1200 bytes                |
+----------------------------------+

Result:
+----------------------------------+-----------------------+
| 1200 bytes copied                | 800 bytes discarded   |
+----------------------------------+-----------------------+
~~~

On common datagram APIs, a datagram is dequeued as a single unit. When the buffer is insufficient, the excess portion is discarded. The application cannot call `recv()` again to fetch the missing 800 bytes because they are no longer queued as a waiting datagram; the next read retrieves the next datagram.

Depending on the operating system and API:

- POSIX provides the `MSG_TRUNC` flag in `msg_flags` of `recvmsg()` to signal that the datagram was truncated due to an insufficient buffer.
- On Linux, `recvmsg()` with `MSG_TRUNC` passed as an input flag can return the real length of the datagram rather than only the number of copied bytes; this behavior is implementation-specific, so consult platform documentation.
- On Windows Winsock, `recvfrom()` typically returns `SOCKET_ERROR` with `WSAEMSGSIZE` when the datagram exceeds the buffer; the excess is lost.
- Some wrappers or programming languages may surface truncation differently. Applications must check specific API documentation rather than assuming all platforms return the same value.

The key is to detect truncation before parsing the payload as a complete message. Without checking flags or errors, an application can silently process incomplete data.

## 3. Truncation Differs from Full Datagram Loss

A datagram may fail to reach the application for several reasons. Distinguishing them helps target the right area of investigation:

| Scenario | Did datagram reach receiver IP/UDP? | What does application receive? | Where is missing data lost? |
|---|---|---|---|
| Read buffer too small | Yes, socket dequeued the datagram | Partial payload or truncation error depending on API | Discarded during socket receive operation |
| Socket receive queue full | May reach interface/IP but not queued | Does not receive that datagram | Dropped by kernel before application reads |
| IP fragment lost | No complete IP packet to deliver to UDP | Does not receive datagram | IP failed to reassemble packet |
| Firewall/NAT drops packet | May not reach host/socket | Does not receive datagram | Dropped by intermediate device |
| Application fails to call `recv` in time | Datagrams may queue then overflow | May receive some datagrams, lose others | Socket queue fills over time |

Truncation happens after the datagram arrives at the socket and the application supplies an undersized buffer. Receive-queue overflow happens earlier: the kernel cannot retain the datagram in the queue. These two failures have different symptoms and require different measurements.

## 4. Single-Read Buffer and `SO_RCVBUF` Are Not the Same

Two buffer sizes are commonly confused:

- **Application receive buffer:** the memory buffer the application passes into a single `recvfrom()`, `recvmsg()`, or equivalent call. Its size limits how many bytes are copied for one datagram during that read.
- **Socket receive buffer (`SO_RCVBUF`):** the kernel queue capacity used to hold arrived datagrams while the application has not read them yet. It affects how many packets / total data can wait in queue; it does not automatically enlarge the single `recv` buffer.

For example, a socket may have a large `SO_RCVBUF`, yet the application calls `recvfrom()` with a 512-byte buffer. A 1400-byte datagram still risks truncation on that read. Conversely, an application may supply a 9000-byte read buffer, but if the socket receive queue is too small or the application reads too slowly, the kernel can still drop datagrams before the application retrieves them.

~~~text
Network
 |
 v
IP/UDP
 |
 v
Socket receive queue (SO_RCVBUF)
 |   Can overflow if application reads slowly
 v
recvfrom(buffer, length)
 |   Can truncate if length < datagram
 v
Application parses payload
~~~

Increasing `SO_RCVBUF` can reduce overflow risk when the application experiences brief slow-reading periods. It does not directly fix an undersized per-datagram read buffer. To avoid truncation, allocate an appropriate read buffer or use an API that detects and handles oversized datagrams.

## 5. How to Choose Buffer Size

There is no single size suitable for all UDP protocols. Start from the application protocol's message limits:

1. Determine the maximum payload permitted by the protocol.
2. Account for UDP Length and header portions not placed into the application buffer.
3. Allocate a buffer large enough for the maximum payload, or use an API capable of detecting truncation and handling the error.
4. If datagram sizes vary widely, set a reasonable maximum limit and allocate according to that limit.
5. Verify actual sizes via packet captures and application logs.

UDP Length includes the 8-byte UDP header and the UDP data. The application receive buffer normally holds the UDP payload, excluding the UDP header since the kernel processes the header before delivering the payload to the socket.

For example, if the application protocol allows up to 4096 bytes of payload, the receive buffer must be at least 4096 bytes. If the buffer is only 4000 bytes, a valid 4096-byte message will still be truncated.

At the protocol level, UDP Length is a 16-bit field. However, practical datagram limits also depend on IP version, IP headers, network path, and fragmentation/reassembly support. With IPv4 without IP options, the theoretical maximum UDP payload within IP length is 65507 bytes; with IPv6 without extension headers and without jumbograms, standard maximum UDP payload is 65527 bytes. These are theoretical limits, not recommended sizes for general network paths.

Very large datagrams can undergo IP fragmentation when exceeding MTU. Losing a single fragment drops the entire IP datagram once the reassembly timer expires. Thus, sizing a large buffer alone does not eliminate all risks of sending oversized datagrams across a network.

## 6. Detecting Truncation with `recvmsg()` on POSIX

On Unix-like systems, `recvmsg()` provides the `msghdr` structure containing `msg_flags`. When a datagram exceeds the supplied buffer, the `MSG_TRUNC` flag can be set so the application knows the data was truncated.

C example:

~~~c
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/uio.h>
#include <stdio.h>
#include <errno.h>

int receive_one_datagram(int fd) {
    char buffer[1200];
    struct iovec iov;
    struct msghdr msg;

    iov.iov_base = buffer;
    iov.iov_len = sizeof(buffer);

    msg.msg_name = NULL;
    msg.msg_namelen = 0;
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    msg.msg_control = NULL;
    msg.msg_controllen = 0;
    msg.msg_flags = 0;

    ssize_t n = recvmsg(fd, &msg, 0);
    if (n < 0) {
        perror("recvmsg");
        return -1;
    }

    if (msg.msg_flags & MSG_TRUNC) {
        fprintf(stderr, "UDP datagram truncated; copied bytes=%zd\n", n);
        return -2;
    }

    printf("Received complete datagram: %zd bytes\n", n);
    /* Only parse buffer after confirming no truncation occurred. */
    return 0;
}
~~~

This example uses the output flag `msg_flags` to detect truncation. The return value `n` and how original length is reported can differ when passing `MSG_TRUNC` as an input flag on Linux. If you need the exact datagram length without copying the entire payload, consult the documentation of your OS and API; do not rely on Linux-specific behavior in cross-platform code.

If `MSG_TRUNC` is set, the application should reject the datagram or log an error. Do not parse the prefix as if it were a complete message, unless the application protocol explicitly defines how to handle potentially incomplete data.

## 7. Handling Truncation with Winsock on Windows

On Windows, `recvfrom()` takes a buffer with an application-provided length. If a datagram is larger than the buffer, Winsock typically returns `SOCKET_ERROR` and `WSAGetLastError()` returns `WSAEMSGSIZE`. The excess is discarded; the next call receives the next datagram.

C example:

~~~c
#include <winsock2.h>
#include <stdio.h>

int receive_one_datagram(SOCKET s) {
    char buffer[1200];
    struct sockaddr_storage peer;
    int peer_len = sizeof(peer);

    int n = recvfrom(s, buffer, sizeof(buffer), 0,
                     (struct sockaddr *)&peer, &peer_len);

    if (n == SOCKET_ERROR) {
        int err = WSAGetLastError();
        if (err == WSAEMSGSIZE) {
            fprintf(stderr, "UDP datagram exceeded receive buffer\n");
            return -2;
        }
        fprintf(stderr, "recvfrom failed: %d\n", err);
        return -1;
    }

    printf("Received complete datagram: %d bytes\n", n);
    /* Parse only after receiving successfully and confirming datagram was not truncated. */
    return 0;
}
~~~

This code must be called after Winsock is initialized and the socket is bound or configured appropriately. In production applications, handle errors per WSA code, clean up resources, and record the peer address when needed.

## 8. An Empty Datagram Is Not EOF

UDP allows datagrams with a 0-byte payload. A `recvfrom()` call returning 0 on a UDP socket can mean the application received an empty datagram; it does not indicate the peer closed the connection like TCP EOF.

This is a critical distinction when sharing a common abstraction for TCP and UDP:

| Read Result | TCP Stream | UDP Datagram |
|---|---|---|
| Positive byte count | Stream data available | Datagram payload contains data |
| Returns 0 | Typically EOF when peer performs orderly close of send side | Can be a valid empty datagram |
| Buffer-too-small error | Stream usually continues reading remaining bytes on subsequent calls | Datagram is truncated; remainder is no longer available to read |

If an application uses a unified abstraction for TCP and UDP, preserve the transport semantics. Never treat `recvfrom()` returning 0 on UDP as a signal that a TCP-like session ended.

## 9. `MSG_PEEK` Does Not Recover Truncated Portions

Some APIs support `MSG_PEEK` to inspect data without removing it from the queue. With UDP, peeking lets an application view the next datagram without consuming it. However, if the peek buffer is smaller than the datagram, peeking can still observe only a partial datagram or report truncation depending on the API.

`MSG_PEEK` does not split a datagram into multiple pieces to read sequentially. Nor does it turn a small `recv` into a stream mechanism. If you must know the length before allocating a buffer, you can use platform-specific APIs or ioctls to query the next datagram's size, though you must watch out for race conditions if multiple threads read from the same socket.

A simpler and more predictable design is usually:

- Choose the protocol's maximum payload limit.
- Allocate a buffer large enough for that limit.
- Check for truncation on every receive.
- Reject oversized datagrams and log appropriately.

## 10. What If an Application Message Is Larger Than One Datagram?

If an application must transfer data larger than a practical datagram size suited to the network path, split the data at the application layer into smaller units. Each unit should carry information for reassembly and missing-data detection, such as:

- Message ID to identify the overall message.
- Fragment index or byte offset to determine the chunk's position.
- Total fragment count or total message length.
- Size and fragment-count limits to avoid unbounded memory consumption.
- Reassembly timeout to free state when fragments go missing.
- Duplicate-detection and integrity-verification mechanisms.

~~~text
Large application message
          |
          v
Split into small datagrams
  +--------------------------+
  | Message ID | Part 1      |
  +--------------------------+
  | Message ID | Part 2      |
  +--------------------------+
  | Message ID | Part 3      |
  +--------------------------+
          |
          v
Receiver verifies all parts arrived, then reassembles
~~~

UDP does not automatically provide retransmission or application-layer fragment reassembly. If a part is lost, the application must decide whether to drop the entire message, request retransmission, or accept incomplete data depending on its goals. Adding custom reliability must be paired with proper flow control and congestion control; never retransmit endlessly.

If your protocol does not need to build these mechanisms from scratch, consider using TCP or a higher-layer protocol that already solves framing, reliability, and congestion control.

## 11. Truncation, IP Fragmentation, and PMTU

Large datagrams can cause issues at both the IP layer and the application layer, though the two issues occur at different places:

**IP fragmentation:** IP packets larger than MTU can be fragmented under IPv4 rules or by an IPv6 source. IP on the receiving host must receive all fragments to reassemble before delivering the UDP datagram to the socket. If a fragment is missing, the application receives no datagram.

**Application buffer truncation:** the IP packet arrived, IP reassembled it, and UDP placed the datagram into the socket. When the application calls `recv` with a buffer smaller than the payload, the API copies only what fits and reports truncation according to platform mechanics.

~~~text
Network path
  |
  v
IP receives and reassembles packet
  |  Missing fragment -> no complete UDP datagram
  v
UDP socket receive queue
  |  Queue full -> kernel may drop datagram
  v
Application recv(buffer)
  |  Buffer too small -> datagram truncated
  v
Application parses payload
~~~

Reducing datagram sizes to fit Path MTU can avoid some IP fragmentation cases. However, even an unfragmented datagram will still be truncated if the application buffer is smaller than the payload. Conversely, a large enough application buffer does not guarantee packet arrival if fragments are lost along the path.

## 12. Receive Queue Overflow: When the Application Reads Too Slowly

The socket receive buffer is a kernel queue holding arrived datagrams while the application has not called `recv`. If datagrams arrive faster than the application reads them, the queue can fill up. When full, the kernel may drop incoming datagrams and increment the corresponding error counters.

Common symptoms:

- The application reports neither `MSG_TRUNC` nor `WSAEMSGSIZE`, yet datagrams are still missing.
- Packet captures on the receiving host's interface show datagrams arriving, yet the application does not receive all of them.
- The `UdpRcvbufErrors` counter or receive-buffer error statistics increment on Linux.
- Increasing read speed, reducing processing load, or adjusting `SO_RCVBUF` changes the datagram loss rate.

Increasing `SO_RCVBUF` can help absorb short bursts, but it will not fix sustained slow application processing. You must inspect incoming datagram rate, per-message processing time, worker count, and queue depth.

## 13. Monitoring and Diagnostics on Linux

The following commands help distinguish sockets, queues, and UDP statistics:

~~~bash
# Inspect UDP sockets and memory queues
sudo ss -u -a -m -n

# Inspect UDP statistics
netstat -su

# View key UDP counters (if nstat is available)
nstat -az | grep -E 'UdpInErrors|UdpRcvbufErrors|UdpInCsumErrors|UdpNoPorts'
~~~

`ss -m` displays socket memory information; field names and meanings depend on iproute2/kernel versions. `netstat -su` or `nstat` can reveal received datagrams, checksum errors, receive buffer errors, or datagrams with no listening destination port. System counters typically aggregate across sockets, so correlate them with PIDs, logs, and packet captures.

To verify datagrams on the interface:

~~~bash
# Capture UDP to a service port
sudo tcpdump -ni any -s 0 'udp port 5353'

# Save capture for detailed inspection
sudo tcpdump -ni any -s 0 -w udp-receive.pcap 'udp port 5353'
~~~

If the packet capture contains UDP datagrams longer than the application buffer yet the socket reports no truncation because the application does not check the flag, fix the receive path. If the capture shows datagrams arriving while receive-buffer error counters climb, investigate queue overflow.

## 14. Diagnostics on Windows

PowerShell can confirm UDP endpoints and owning PIDs:

~~~powershell
# View UDP endpoints by local port
Get-NetUDPEndpoint -LocalPort 5353 |
  Select-Object LocalAddress, LocalPort, OwningProcess

# Look up the process owning the socket
Get-Process -Id 1234

# View UDP protocol statistics
netstat -s -p udp
~~~

Winsock reports `WSAEMSGSIZE` when a datagram exceeds the `recvfrom()` buffer. Log this error code separately from timeouts or other socket errors so truncation can be distinguished from datagram loss.

To inspect packets arriving at the machine, use Wireshark or `pktmon`. Compare UDP Length in the packet against the application buffer size and check receive logs. An existing endpoint only proves a socket is bound; it does not prove the application read or processed every datagram.

## 15. Analysis with Wireshark

Useful display filters:

~~~text
# UDP traffic
udp

# Datagrams with UDP Length greater than 1200 bytes
udp.length > 1200

# UDP source/destination port 5353
udp.port == 5353

# IPv4 fragment: More Fragments or non-zero fragment offset
ip.flags.mf == 1 || ip.frag_offset > 0

# ICMP error messages related to packets
icmp
~~~

When analyzing:

1. Select the right UDP flow by IP addresses and ports.
2. Check UDP Length; remember this value includes the 8-byte UDP header.
3. Subtract 8 bytes to calculate the UDP payload that the socket normally delivers to the application.
4. Compare the payload against the buffer size the application passes to `recv`.
5. Check whether the application reports `MSG_TRUNC` or `WSAEMSGSIZE`.
6. Check for IP fragmentation and signs of missing fragments.
7. Cross-reference receive queue counters to detect kernel drops.

A packet capture at the interface generally shows packets before they are delivered to the socket. It does not directly indicate how large a buffer the application allocated or whether payload parsing succeeded. You must combine captures with application logs and configuration.

## 16. Example: Parser Missing Trailing Fields

A telemetry service receives datagrams with an 1800-byte payload. The application uses a fixed 1024-byte buffer and parses the payload as a complete record. Some records include trailing checksum and signature fields located beyond byte 1024.

Consequences can include:

- The parser reports missing fields or invalid data.
- If the parser omits length checks, it may consume incomplete data and produce wrong results.
- The application may log the failure as a format error, obscuring buffer truncation as the root cause.
- The next `recv` call reads the next datagram; the missing 776 bytes from the previous record are no longer readable.

Remediation:

1. Determine the maximum payload size in the telemetry protocol.
2. Increase the buffer to hold the entire valid message, or use an API that detects truncation.
3. If a message exceeds the limit, explicitly reject it and log its length.
4. If larger data must be transmitted, design application-layer fragmentation with IDs, offsets, limits, and reassembly timeouts.
5. Inspect packet captures to verify real datagram sizes and test the largest message case.

## 17. Common Misconceptions

- **UDP does not return the remainder on the next `recv`.** Each datagram is one unit; the excess beyond the buffer is discarded when truncation occurs.
- **The `recv` buffer is not `SO_RCVBUF`.** One limits bytes copied for a single datagram; the other is the kernel queue.
- **Truncation is not the same as packet loss.** Truncation occurs when the application reads an arrived datagram with an undersized buffer.
- **Receive-queue overflow differs from truncation.** The kernel can drop datagrams before the application calls `recv`.
- **IP fragmentation failure happens before UDP.** A missing fragment prevents IP from delivering a complete datagram to the socket.
- **`recvfrom()` returning 0 on UDP is not EOF.** It can represent a valid empty datagram.
- **`MSG_PEEK` does not let you read a datagram in chunks.** It only inspects data without consuming the datagram.
- **Increasing `SO_RCVBUF` does not fix an undersized read buffer.** You must adjust the per-read buffer size or use an API that detects truncation.
- **One large datagram is not always better than multiple small ones.** Consider MTU, fragmentation, protocol limits, and reassembly cost.

## Self-Check

1. A datagram with an 1800-byte payload is received using a 1200-byte buffer. Why does the next `recv` call not return the remaining 600 bytes?
2. What two different things do `SO_RCVBUF` and the buffer passed to `recvfrom()` limit?
3. On POSIX, which flag in `msg_flags` indicates a datagram was truncated when using `recvmsg()`?
4. On Windows Winsock, which error typically reports that a datagram exceeded the `recvfrom()` buffer?
5. A datagram is not truncated at the API yet is still lost before the application reads it. Name one cause in the kernel and one cause at the IP layer.
6. Why should `recvfrom()` returning 0 on UDP not be treated as TCP EOF?

**Answer hints:** (1) UDP preserves datagram boundaries; the excess is discarded when the receive call dequeues the datagram. (2) `SO_RCVBUF` is kernel queue capacity; the `recv` buffer is application memory supplied for a single receive call. (3) `MSG_TRUNC`. (4) `WSAEMSGSIZE`. (5) Kernel receive queue overflow, or IP failing to reassemble the datagram due to a missing fragment. (6) UDP allows empty payloads; returning 0 can be a valid empty datagram, whereas EOF is the semantics of a TCP stream whose send direction closed.
