# Preparing the Receive Buffer and Detecting Datagram Truncation Risk

UDP preserves datagram boundaries: each send produces an independent data unit, and a single receive call on a datagram socket retrieves at most one datagram. However, if the application provides a receive buffer smaller than the incoming datagram, the excess data can be truncated and discarded. The missing portion does not automatically appear in the next `recvfrom()` call. This bug easily corrupts messages because the application may only see a shorter payload without realizing data was cut off.

To receive UDP safely, an application must determine the protocol's maximum datagram size, allocate an appropriate buffer, and use an API that can signal truncation when necessary. It is also important to distinguish **application-buffer truncation**, **network packet loss**, and **drops due to a full socket receive queue**. These three phenomena have different causes and remedies.

After this lesson, you will be able to:

- Explain what happens when a datagram is larger than the buffer passed to `recvfrom()`.
- Distinguish datagram boundaries from how TCP returns a byte stream.
- Use `recvmsg()` and the `MSG_TRUNC` flag on supported platforms to detect truncated datagrams.
- Recognize small-buffer error behavior on Windows Winsock.
- Choose buffer sizes based on protocol limits and Path MTU.
- Distinguish truncation, IP fragmentation, packet loss, and receive-queue overflow.
- Design tests and logging to detect incomplete payloads.

## 1. Datagram Boundaries and the Receive Buffer

### 1.1. One Receive Call Takes One Datagram

UDP is a connectionless datagram protocol. When an application sends a datagram, UDP keeps it as a distinct unit. When the receiver calls `recvfrom()` or `recvmsg()` on a UDP socket, the receive operation retrieves one queued datagram (or part of a datagram if the buffer is too small, depending on platform behavior).

For example, suppose the sender transmits three datagrams:

```text
Datagram 1: "HELLO"
Datagram 2: "WORLD"
Datagram 3: "12345"
```

The receiver receives separate datagrams. One receive call does not automatically merge Datagram 1 and Datagram 2 into a continuous byte stream like TCP. Conversely, a single datagram is not split across multiple receive calls so the application can gradually read the remainder.

### 1.2. A Small Buffer Can Discard the Tail of a Datagram

Suppose the sender sends a 1,200-byte datagram, while the receiver calls:

```python
data, peer = sock.recvfrom(512)
```

The application buffer holds at most 512 bytes. Under typical datagram behavior, the receiver gets the leading portion that fits the buffer and the rest is discarded. The next `recvfrom()` call fetches the next queued datagram; it does not continue reading the remaining 688 bytes of the previous datagram.

This differs from TCP. With TCP, an application can call `recv()` repeatedly to read subsequent bytes from the same stream. With UDP, a datagram is a single unit: if it is truncated during a receive call, the tail is lost to the application.

### 1.3. An Empty Datagram Is Still a Valid Datagram

UDP allows a 0-length payload. Thus, in Python:

```python
data, peer = sock.recvfrom(2048)
if data == b"":
    print("Received a zero-length UDP datagram")
```

`data == b""` means the application received an empty datagram. It does **not** mean EOF like `recv()` on a TCP stream socket. The application should not use a zero-length byte string to conclude that the peer closed the UDP socket.

## 2. Distinguishing Three Types of Limits

### 2.1. Per-Receive Buffer

The receive buffer is the memory region the application passes to `recvfrom()`, `recvmsg()`, or an equivalent API. Its size determines how many bytes the application can copy from a single datagram during that receive call.

If this buffer is smaller than the datagram, the datagram may be truncated. This is a limit at the boundary between the kernel and the application's buffer.

### 2.2. Socket Receive Queue

The socket also has a receive queue inside the kernel. Datagrams that have arrived at the machine can wait in this queue before the application calls `recvfrom()`.

If the application reads too slowly and the queue fills up, the kernel may drop newly arriving datagrams. This is **receive-queue overflow/drop**, not truncation caused by an undersized buffer in a single `recvfrom()` call.

`SO_RCVBUF` generally tunes the receive buffer capacity at the socket/kernel level, subject to OS limits and implementation details. It does not make the buffer passed into `recvfrom(bufsize)` larger. These two sizes must be configured and observed separately.

### 2.3. MTU and Datagram Size on the Path

MTU limits the network-layer packet size that can traverse a link without fragmentation at that hop. A large UDP datagram may have to be fragmented at the IP layer if it exceeds the MTU and fragmentation is allowed.

If an IP fragment is lost, the receiver usually cannot reassemble the complete IP datagram to deliver to UDP. The application may receive no datagram at all. This is packet loss related to fragmentation, unlike the case where the datagram reached the socket but the application buffer was too small.

### 2.4. Comparison Table

| Phenomenon | What happens? | Observable signs | How to address |
|---|---|---|---|
| Receive buffer too small | Datagram reaches the socket, but payload exceeds the per-receive buffer size | `MSG_TRUNC` on supporting APIs; or platform-specific size error | Increase buffer or lower datagram limit; detect truncation explicitly. |
| Receive queue full | Datagrams arrive while the application lags in reading; kernel queue has no room | Drop counter increases; packet capture sees packets at NIC but app misses them | Read socket faster, process asynchronously, tune queue/buffer with measurement. |
| IP fragmentation/loss | Datagram split into fragments; missing fragment prevents reassembly | IP fragments, reassembly failure, or no datagram at socket | Reduce payload per PMTU, avoid fragmentation, check the network path. |
| Normal packet loss | Datagram lost in transit or dropped by network devices | Captures at endpoints mismatch, loss counters, or network telemetry | Investigate path, congestion, firewalls, and network policy. |

## 3. Choosing the Receive Buffer Size

### 3.1. Based on Application Protocol Limits

The application should define the maximum accepted datagram size. The receiver allocates a buffer large enough to hold that maximum payload and validates all length fields before accessing the data.

For example, an internal telemetry protocol specifies a maximum payload of 1,200 bytes. The receiver can allocate a buffer of at least 1,200 bytes to receive the full payload. If the protocol has its own header inside the UDP payload, the maximum size must account for both the application header and the data portion.

Do not pick an arbitrarily small buffer and hope the sender will split the data. UDP does not negotiate an application-level unit equivalent to TCP MSS.

### 3.2. The Buffer Must Include the Application Header

Suppose an application protocol has:

- Application header: 16 bytes.
- Maximum business payload: 1,000 bytes.
- Maximum total UDP payload: `16 + 1000 = 1016 bytes`.

The receive buffer needs to hold at least 1,016 bytes to keep an entire datagram within the protocol limit. If the application supports multiple header versions or extensions, it must include the maximum allowed extension size.

### 3.3. Do Not Confuse UDP Limits with Recommended Size

The UDP length field and IP limits allow datagrams much larger than typical application payloads. However, the theoretical maximum size is not a safe size on every path.

Large datagrams can undergo IP fragmentation, increasing the probability of losing the entire datagram if a single fragment is dropped. An application that operates over the Internet, VPNs, tunnels, or heterogeneous networks should size payloads for the Path MTU (PMTU), or split data into smaller units at the application layer.

With a 1,500-byte Ethernet MTU and base headers:

- IPv4 + UDP: reference maximum UDP payload is `1500 - 20 - 8 = 1472 bytes` to fit in one IP packet.
- IPv6 + UDP: reference maximum UDP payload is `1500 - 40 - 8 = 1452 bytes` with the IPv6 base header.

These are illustrative calculations only. Tunnels, IP options, IPv6 extension headers, VPN overhead, or smaller PMTUs reduce the safe payload limit. Production applications should leave headroom or use PMTU discovery appropriate for the protocol.

### 3.4. Use Explicit Bounds and Memory Limits

Never allocate buffers based on an untrusted length field before validating bounds. A datagram might carry an application header claiming a huge payload, and the receiver must reject or handle it per policy if the size exceeds the supported limit.

For servers receiving many datagrams concurrently, large per-worker buffers can significantly increase memory usage. Consider buffer pools, worker limits, message size limits, and application-layer backpressure.

## 4. Detecting Truncation in Python

### 4.1. Simple `recvfrom()`

`recvfrom(bufsize)` returns the received payload and peer address:

```python
data, peer = sock.recvfrom(2048)
```

This API is convenient, but it does not return `msg_flags` for the application to check `MSG_TRUNC`. If the protocol allows datagrams larger than 2,048 bytes, checking `len(data)` alone is not a portable way to tell whether the original datagram was truncated.

If the protocol strictly enforces a maximum payload less than or equal to the buffer, `recvfrom()` can be suitable. However, that limit must be enforced on both sender and receiver, with tests confirming behavior on the target deployment platform.

### 4.2. `recvmsg()` and `MSG_TRUNC` on Supporting Platforms

On systems supporting `recvmsg()` and the `MSG_TRUNC` flag, Python can return flags indicating that a datagram was truncated:

```python
import socket

BUFFER_SIZE = 2048

data, ancillary, msg_flags, peer = sock.recvmsg(BUFFER_SIZE)

if msg_flags & socket.MSG_TRUNC:
    print("Datagram was truncated; discard this message")
else:
    process_datagram(data, peer)
```

`recvmsg()` returns:

- `data`: the payload bytes copied into the buffer.
- `ancillary`: auxiliary control data if present.
- `msg_flags`: result flags for the receive operation.
- `peer`: source address of the datagram.

When `MSG_TRUNC` is set, the application must not process `data` as a complete message. The tail has been discarded and cannot be retrieved by a subsequent `recvmsg()` call. Drop that datagram, log/count the error, and adjust protocol limits or the buffer size.

`recvmsg()` is not available on every Python/socket platform. Check API availability on the target OS; this example applies to environments supporting `recvmsg()` and `MSG_TRUNC`.

### 4.3. Receiver Example Checking the Truncation Flag

```python
import socket

HOST = "0.0.0.0"
PORT = 9999
MAX_DATAGRAM = 2048

def process_datagram(data, peer):
    print(f"received {len(data)} bytes from {peer}")
    # Parse header and payload after confirming the datagram was not truncated.

with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
    sock.bind((HOST, PORT))

    while True:
        data, ancillary, flags, peer = sock.recvmsg(MAX_DATAGRAM)

        if flags & socket.MSG_TRUNC:
            print(f"truncated datagram from {peer}; discarded")
            continue

        if len(data) > MAX_DATAGRAM:
            # Defensive check for application logic.
            print("unexpected payload length")
            continue

        process_datagram(data, peer)
```

This example assumes the platform supports `recvmsg()` and `MSG_TRUNC`. In a production system, also add peer validation, rate limiting, exception handling, and graceful shutdown policies.

### 4.4. Why Not Call `recv()` Again for the Tail?

On a UDP socket, the remainder of a truncated datagram is not kept as the unread portion of a stream. The next receive call retrieves the next datagram. If you call `recv()` again, the application may accidentally read a different datagram and stitch together data from two unrelated messages.

Therefore, when truncation is detected, discard the entire current message at the application layer and wait for the next datagram. If large data needs splitting, the sender and receiver must use an application-layer fragmentation protocol with explicit message IDs and chunk indices.

## 5. Detecting Truncation in C/POSIX

### 5.1. Using `recvmsg()` and Checking `msg_flags`

In the POSIX socket API, `recvmsg()` returns metadata for the receive operation in `struct msghdr`. The `MSG_TRUNC` flag in `msg_flags` indicates that the datagram was truncated due to an insufficient receive buffer on platforms supporting this flag.

C example:

```c
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/uio.h>

int receive_one_datagram(int fd) {
    unsigned char buffer[2048];
    struct iovec iov;
    struct msghdr msg;

    memset(&msg, 0, sizeof(msg));
    iov.iov_base = buffer;
    iov.iov_len = sizeof(buffer);
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;

    ssize_t n = recvmsg(fd, &msg, 0);
    if (n < 0) {
        perror("recvmsg");
        return -1;
    }

    if (msg.msg_flags & MSG_TRUNC) {
        fprintf(stderr, "UDP datagram truncated; discard it\n");
        return 1;
    }

    printf("received %zd bytes\n", n);
    process_datagram(buffer, (size_t)n);
    return 0;
}
```

This snippet illustrates truncation checking; a complete program must configure `msg_name` if it needs the peer address, inspect `errno`, and declare `process_datagram()` according to the application protocol. Returning the original length when passing `MSG_TRUNC` as an input flag varies across operating systems; this example relies only on the output flag `msg.msg_flags`.

### 5.2. `recvfrom()` Does Not Provide Full Result Flags

`recvfrom()` suits many simple UDP applications, but it does not provide a `msg_flags` field like `recvmsg()`. If the application needs explicit truncation detection on POSIX, `recvmsg()` is usually the better choice.

Do not deduce that a datagram was not truncated merely because `recvfrom()` returned exactly the buffer size. The original datagram may have been exactly buffer-sized or larger and truncated. Without truncation metadata, these two cases can be indistinguishable.

## 6. Windows Winsock

### 6.1. Behavior When the Buffer Is Too Small

On Windows Winsock, when a datagram is larger than the receive buffer provided to `recvfrom()` or `WSARecvFrom()`, the operation can fail with `WSAEMSGSIZE`. The datagram is truncated and the excess is discarded; the application cannot read the remaining bytes with a subsequent receive call.

The application must inspect the specific socket error code instead of checking only the returned byte count. The API behavior and error representation differ from `recvmsg()`/`MSG_TRUNC` on POSIX systems.

### 6.2. Illustrative C Code

```c
#include <winsock2.h>
#include <stdio.h>

int receive_udp(SOCKET s) {
    char buffer[2048];
    struct sockaddr_storage peer;
    int peer_len = sizeof(peer);

    int n = recvfrom(
        s,
        buffer,
        (int)sizeof(buffer),
        0,
        (struct sockaddr *)&peer,
        &peer_len
    );

    if (n == SOCKET_ERROR) {
        int err = WSAGetLastError();
        if (err == WSAEMSGSIZE) {
            fprintf(stderr, "UDP datagram too large for receive buffer\n");
            return 1;
        }
        fprintf(stderr, "recvfrom failed: %d\n", err);
        return -1;
    }

    printf("received %d bytes\n", n);
    process_datagram(buffer, (size_t)n);
    return 0;
}
```

This illustrates Winsock error handling; a full program must initialize Winsock via `WSAStartup()`, manage socket lifecycles, and define the payload handler. Do not treat `MSG_TRUNC` as having an identical interface across all platforms.

### 6.3. API Comparison Table

| Platform/API | How it receives | Undersized buffer signal |
|---|---|---|
| Python `recvfrom()` | Returns payload and peer address | No direct `msg_flags` for portable truncation checks. |
| Python `recvmsg()` | Returns payload, ancillary data, flags, and peer | Check `msg_flags & socket.MSG_TRUNC` on supported platforms. |
| POSIX `recvmsg()` | Returns payload and `msghdr` | Check `msg.msg_flags & MSG_TRUNC`. |
| Windows Winsock `recvfrom()` / `WSARecvFrom()` | Receives datagram into supplied buffer | Check `SOCKET_ERROR` and `WSAGetLastError() == WSAEMSGSIZE`. |

Always test on the actual OS and runtime. Do not assume behavior observed on Linux means Windows, BSD, or another runtime will report truncation identically.

## 7. What Should the Application Do When a Datagram Is Truncated?

### 7.1. Do Not Process Incomplete Payloads

If the API signals truncation, the current datagram is no longer intact. Do not parse headers or payloads as if the full message arrived, especially when the data contains:

- Length or offset fields.
- Signatures, checksums, or authentication tags placed at the end of the datagram.
- Structured binary records.
- Compressed or encrypted data requiring the full block.
- Control commands that can mutate state.

Drop the truncated datagram, increment a counter, and optionally send an application-layer error notice if the protocol supports it. UDP does not automatically ask the sender to retransmit the datagram.

### 7.2. Do Not Append the Tail from the Next Datagram

Each datagram is independent. If datagram A is truncated and datagram B arrives next, never append B's payload to A's payload to form a fake message. Only reassemble chunks when the application protocol provides message IDs, chunk indices, total chunk counts, or corresponding framing information.

### 7.3. Design Application-Layer Fragmentation if Needed

If an application needs to send large content over UDP, it can split the content into smaller datagrams. Each chunk should carry metadata such as:

- Message ID to distinguish concurrent messages.
- Chunk index and total chunks, or offset/total length.
- Limits on chunk count and total message size.
- Checksum or authentication to detect corrupted/spoofed data.
- Deadline or expiration time to discard partially reassembled messages.
- Missing-chunk detection and retransmission if the application requires reliability.

Application-layer fragmentation adds complexity. If reliable, ordered, and congestion-controlled delivery is required, consider a protocol that already provides those mechanisms instead of building a large custom protocol over UDP without a complete design.

## 8. Socket Receive Buffers and High-Load Handling

### 8.1. Distinguishing Per-Receive Buffer from `SO_RCVBUF`

There are two separate buffer layers:

1. **Application receive buffer:** the memory passed to `recvfrom()`/`recvmsg()`, holding a single datagram delivered to the application.
2. **Kernel socket receive buffer (`SO_RCVBUF`):** the kernel queue holding incoming datagrams before the application reads them.

Increasing `SO_RCVBUF` can help absorb datagram bursts when the application lags behind, but it does not fix an undersized application receive buffer. Conversely, increasing the buffer for each `recvfrom()` call does not automatically increase the capacity to hold multiple queued datagrams in the kernel.

### 8.2. Drain the Socket Promptly

A UDP server should decouple receiving datagrams from heavy processing under high-rate workloads. A common pattern is:

1. A receive worker reads datagrams quickly into an allocated buffer.
2. Check truncation and size limits.
3. Enqueue valid payloads into a bounded queue.
4. Worker threads/tasks process messages from the queue.
5. When the queue is full, apply an explicit policy: drop, throttle, or send application-layer backpressure if the protocol allows.

An unbounded queue can cause memory to grow uncontrollably when arrival rate exceeds processing rate. A bounded queue gives the system deterministic behavior under high load.

### 8.3. Counters and Telemetry

Track separately:

- Number of datagrams received.
- Number of truncated datagrams.
- Number of datagrams rejected for exceeding application limits.
- Number of datagrams dropped because the application queue was full.
- Number of socket and OS errors.
- Number of incomplete messages during chunk reassembly.
- Minimum, average, and maximum datagram sizes.

If the OS exposes UDP receive error or socket drop counters, correlate them with application counters. A single aggregate counter does not always separate truncation from queue overflow; per-cause logging speeds up isolation.

## 9. Testing Truncation Risk

### 9.1. Boundary Testing

If the protocol specifies a maximum payload of 1,200 bytes, test these sizes:

| Sent payload | Expectation |
|---:|---|
| 0 bytes | Receives a valid empty datagram if allowed by the protocol. |
| 1 byte | Receives the full 1 byte. |
| 1,199 bytes | Receives the full payload. |
| 1,200 bytes | Receives the full payload at the maximum limit. |
| 1,201 bytes | Sender rejects or receiver detects over-limit per design. |

If the buffer is smaller than the protocol limit, include tests confirming the API reports truncation or the application rejects that size. Do not test only with common small payloads.

### 9.2. Intentional Truncation Test

Python example on a system supporting `recvmsg()`:

```python
import socket

receiver = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
receiver.bind(("127.0.0.1", 0))
address = receiver.getsockname()

sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sender.sendto(b"X" * 3000, address)

data, ancillary, flags, peer = receiver.recvmsg(512)
print("copied bytes:", len(data))
print("truncated:", bool(flags & socket.MSG_TRUNC))

sender.close()
receiver.close()
```

With a 512-byte buffer and a 3,000-byte datagram, platforms supporting `MSG_TRUNC` will report the truncation flag. The exact `len(data)` and flag behavior should be verified on the target runtime; the key requirement is that the application does not treat that payload as a complete datagram.

### 9.3. Testing Queue Overflow Separately

To test the receive queue, generate a controlled burst in a test environment and slow down the socket-reading worker. Monitor socket/kernel counters alongside application counters. This is a different test from intentionally making the per-receive buffer too small.

Do not generate heavy UDP load on production networks without authorization. A test burst can cause packet loss for other applications sharing the link.

## 10. Diagnostics with Tools

### 10.1. Wireshark

Wireshark can show UDP length, payload length, source/destination addresses, and IP fragments if present in the capture. Useful display filters:

```text
udp
udp.length > 1200
ip.flags.mf == 1
ip.frag_offset > 0
ipv6.fragment
```

Replace the 1,200 threshold with your protocol's limit. Fragment filters depend on Wireshark version and IP family. Inspect both reassembled packets and individual fragments if available.

A Wireshark capture on a host may not reflect exact frames on the wire due to NIC offloading, capture points, or drops before the observation point. To confirm truncation in the application buffer, log `MSG_TRUNC` flags or API errors at the same time.

### 10.2. tcpdump

Capture UDP into a file for analysis:

```bash
sudo tcpdump -ni eth0 -s 0 -w udp-buffer-test.pcap 'udp and port 9999'
```

`-s 0` requests capturing the full packet up to the snaplen supported by tcpdump. If snaplen is capped too low, the capture file itself will truncate payloads; that is packet-capture truncation, not evidence that the application received a truncated datagram.

### 10.3. Inspecting Sockets and OS Counters

On Linux, view overall UDP statistics:

```bash
netstat -su
```

Or use:

```bash
ss -u -a -m
```

These commands can show UDP sockets, socket memory, and certain drop counters depending on the version. They do not necessarily provide a dedicated counter for application-buffer truncation.

On Windows, view UDP statistics:

```powershell
netstat -s -p udp
```

Correlate OS statistics with application logs, received datagram counts, and `WSAEMSGSIZE` counts if using Winsock.

### 10.4. Isolation Workflow

1. Determine the maximum UDP payload size of the application protocol.
2. Verify the buffer passed into the receive API is large enough for any valid datagram.
3. If truncation detection is needed, use an API that surfaces the corresponding flag/error on the target platform.
4. Record datagram size, peer, timestamp, and truncation status.
5. Separately inspect the socket receive queue and drop counters for overflow.
6. Check IP fragmentation, PMTU, and tunnel overhead if datagrams are large.
7. Compare sender captures, receiver captures, and application logs.
8. Test boundary sizes and cases where peers send oversized datagrams.

## 11. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Calling `recvfrom()` again will fetch the tail of the previous datagram | No. The truncated tail is discarded; the next receive fetches the next datagram. |
| UDP behaves like TCP when the buffer is small | No. TCP is a byte stream; UDP preserves datagram boundaries and does not let you read the remainder like a stream. |
| `data == b""` means the UDP peer closed | No. UDP allows empty-payload datagrams; this is not EOF. |
| `SO_RCVBUF` determines the `recvfrom()` buffer size | No. `SO_RCVBUF` adjusts the kernel receive queue; the per-receive buffer is passed by the application to the API. |
| `len(data) == buffer_size` proves the datagram fit exactly | Not necessarily. A larger datagram may have been truncated; you need truncation flags/errors or enforced protocol limits. |
| Truncation and packet loss are the same thing | Truncation happens when the application buffer is too small; packet loss means the datagram/fragment never arrived. |
| UDP automatically retransmits truncated datagrams | UDP provides no built-in retransmission; the application must design it if needed. |
| The protocol maximum UDP size is the recommended size to use | Practical sizing must account for PMTU, tunnels, fragmentation, and path reliability. |
| A capture showing truncated payloads proves the socket truncated them | Capture snaplen and the application receive buffer are two separate truncation points. |

## 12. Self-Check

**Scenario 1:** The sender transmits a 1,500-byte UDP datagram, and the receiver calls `recvfrom(512)`. Will the next receive call retrieve the remaining 988 bytes?

**Hint:** No. With datagram sockets, the truncated tail is discarded; the next receive fetches the next datagram.

**Scenario 2:** Python `recvmsg()` returns `msg_flags` containing `MSG_TRUNC`. What should the application do?

**Hint:** Discard the current datagram, log/count the truncation, and adjust the buffer or protocol size limit. Do not parse the payload as a complete message.

**Scenario 3:** `recvfrom()` returns `b""` on a UDP socket. Can you conclude the peer closed?

**Hint:** No. This can be a valid empty datagram. UDP has no EOF like a TCP stream.

**Scenario 4:** An application increases `SO_RCVBUF` but still receives incomplete payloads when the `recvfrom()` buffer is 256 bytes. Why?

**Hint:** `SO_RCVBUF` adjusts the kernel queue, not the 256-byte per-receive buffer. You need to increase the receive buffer or cap datagrams at the application layer.

**Scenario 5:** A NIC capture shows the complete datagram, yet the application reports truncation. What explains this?

**Hint:** The application buffer passed to `recvfrom()`/`recvmsg()` is smaller than the datagram. The NIC capture observes the packet before it is copied into the application buffer.

## Conclusion

UDP preserves datagram boundaries, but an undersized receive buffer can cause the tail of a datagram to be truncated and discarded. The next `recvfrom()` call cannot retrieve the missing portion; it receives the next datagram. Use `recvmsg()` and `MSG_TRUNC` on supported platforms, or check `WSAEMSGSIZE` with Winsock, to detect this clearly. Also distinguish the per-receive buffer from `SO_RCVBUF`, and distinguish truncation from queue overflow or IP fragmentation/loss. Choose datagram limits according to the protocol and PMTU, validate sizes before parsing, track separate counters, and test at boundaries to avoid processing incomplete payloads.
