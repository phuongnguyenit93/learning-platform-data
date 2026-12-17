# SO_LINGER and Its Impact on close

When an application closes a TCP socket, the operating system must decide how to handle data still remaining in the send queue and how to terminate the connection. The **SO_LINGER** socket option lets the application adjust the waiting behavior of the close operation. With linger disabled, `close()` typically returns quickly and TCP continues handling data transmission and FIN in the background. With linger enabled and a positive timeout, `close()` can wait for queued data to be acknowledged by the peer's TCP stack within a bounded time. With linger enabled and a timeout of 0, many operating systems perform an abortive close: discarding unsent data and sending RST instead of terminating gracefully with FIN.

This lesson belongs to the **NETWORK_PROTOCOL_TCP_UDP** module, focusing on TCP sockets, FIN/RST, ACK, retransmission, and packet capture diagnostics. Understanding SO_LINGER helps choose the right closing approach and avoid confusing the OS accepting `close()` with the peer application having processed the data.

## Objectives

After this lesson, you can:

- Explain the role of the `SO_LINGER` option and the `linger` structure.
- Distinguish between default/disabled linger, positive linger, and zero linger.
- Describe graceful close using FIN and abortive close using RST.
- Explain the relationship between `close()`, `shutdown()`, the send queue, ACK, and timeouts.
- Recognize what is guaranteed at the TCP layer and what requires confirmation at the application layer.
- Write examples configuring `SO_LINGER` and verify results on the target operating system.
- Analyze FIN, RST, retransmissions, and socket states using Wireshark, tcpdump, and OS tools.

## 1. What Happens When an Application Calls close()?

TCP is a full-duplex protocol. Each end can send and receive data independently. When an application calls `close()` on a TCP socket, it asks the operating system to release the socket and end connection usage according to platform semantics.

At the moment `close()` is called, data may still remain in the kernel send queue. These bytes were written to the socket by the application but may not yet have been acknowledged by the peer's TCP stack. How the operating system handles them depends on the linger configuration and connection state.

With an orderly close:

1. TCP processes data already queued for sending in order.
2. When the sending direction finishes, TCP emits FIN to signal no further bytes will be sent.
3. The peer acknowledges FIN with ACK.
4. The peer can continue sending data in the opposite direction before sending its own FIN.
5. Both ends complete the TCP closing procedure across FIN-WAIT, CLOSE-WAIT, LAST-ACK, and TIME-WAIT states.

FIN consumes one TCP sequence number. When the peer receives FIN, it reads the bytes that arrived before FIN and then receives EOF on that data direction. FIN is an orderly termination signal; it is not equivalent to destroying the connection immediately.

However, `close()` does not by default wait for the remote application to read the data. TCP ACK only confirms that data reached the receiving TCP stack; it does not prove the peer process pulled the data from the buffer or finished business processing.

## 2. What Is SO_LINGER?

`SO_LINGER` is a socket-level option, typically configured with `setsockopt()` at the `SOL_SOCKET` level. It controls the waiting behavior of the close operation when the socket still has pending outgoing data.

In BSD/POSIX-style socket APIs, this option uses `struct linger`:

~~~c
struct linger {
    int l_onoff;   /* enable or disable linger */
    int l_linger;  /* wait duration */
};
~~~

- `l_onoff = 0`: disable linger. The `l_linger` value is not used.
- `l_onoff != 0` and `l_linger > 0`: enable linger with a positive wait duration.
- `l_onoff != 0` and `l_linger = 0`: enable linger with a zero wait duration; typically requests an abortive close.

The time unit is usually seconds in common APIs, though data types and certain details depend on the platform. Always check the documentation for the target operating system.

### Configuring with setsockopt()

C example on a system with POSIX-style socket APIs:

~~~c
#include <sys/socket.h>
#include <unistd.h>
#include <stdio.h>

struct linger opt;
opt.l_onoff = 1;
opt.l_linger = 5;  /* wait up to about 5 seconds */

if (setsockopt(fd, SOL_SOCKET, SO_LINGER,
               &opt, sizeof(opt)) == -1) {
    perror("setsockopt SO_LINGER");
}

/* close behavior depends on linger settings and platform */
if (close(fd) == -1) {
    perror("close");
}
~~~

To request an abortive close on platforms supporting this common semantics, set `l_onoff = 1` and `l_linger = 0`. To use default behavior, set `l_onoff = 0` or omit configuring the option if the system default is appropriate.

Always check the return code of `setsockopt()`. If the option is unsupported or the value is invalid, the operating system may return an error. Do not assume the configuration took effect just because the program kept running.

## 3. Three Configurations and Common Outcomes

| Configuration | Common close Behavior | TCP-Level Consequence |
|---|---|---|
| Linger disabled (`l_onoff = 0`) | `close()` returns quickly; kernel continues handling queued data | Orderly close; FIN is sent after data in order |
| Linger enabled, positive duration (`l_onoff = 1`, `l_linger > 0`) | `close()` may wait until data is acknowledged or timeout expires | Usually attempts orderly close; timeout may result in loss of remaining data or forced termination depending on platform |
| Linger enabled, zero duration (`l_onoff = 1`, `l_linger = 0`) | `close()` typically does not wait for the send queue | Abortive close; unsent data is discarded and peer usually receives RST |

The rows above describe common semantics, not an identical guarantee across every operating system. Details regarding timeouts, returned errors, nonblocking sockets, and handling of remaining data must be verified in platform documentation.

## 4. Linger Disabled: close Returns Quickly, TCP Continues Orderly Close

This is the common default behavior of a TCP socket. When linger is disabled, `close()` does not wait until every sent byte is acknowledged by the peer. The kernel continues processing queued data, performs retransmissions if needed, and sends FIN in order after the data.

Example:

1. The application calls `send()` to write a chunk of data to the socket.
2. `send()` returns after part or all of the data is accepted into the kernel send buffer.
3. The application calls `close()`.
4. `close()` may return immediately.
5. TCP in the kernel continues sending data, handling ACK/retransmission, and ending the sending direction with FIN when appropriate.

Therefore, `close()` returning successfully does not prove the peer received all data. It only indicates that the local close operation was processed according to API semantics.

Disabled linger suits many regular applications because it does not block application threads waiting for the network to finish. However, if the application needs to know the peer received and processed an important request, design an application-layer ACK message before closing the socket.

## 5. Positive Linger: Bounded Waiting

When SO_LINGER is enabled with a positive duration, the close operation can wait for queued data to be sent and acknowledged by the remote TCP stack. If all data is acknowledged before the timeout expires, the close operation can complete earlier than the limit.

Example setting a 5-second timeout:

~~~c
struct linger opt;
opt.l_onoff = 1;
opt.l_linger = 5;

setsockopt(fd, SOL_SOCKET, SO_LINGER,
           &opt, sizeof(opt));

close(fd);
~~~

This duration is the wait limit for linger behavior when closing the socket. It is not a general timeout for `connect()`, `send()`, or `recv()`, nor is it TCP's retransmission timer.

### What Happens If the Timeout Expires?

If the peer or network path does not acknowledge the data before the timeout expires, `close()` may finish with the remaining data still unacknowledged. The operating system may discard remaining pending data or terminate the connection forcibly. Details regarding sending RST, error values, and socket state after timeout differ across platforms.

Thus, positive linger is not an absolute guarantee that every byte will reach the peer. It only bounds how long the close operation waits according to the OS mechanism.

### Impact on Application Processing Threads

If `close()` waits on the network, the calling thread can be blocked during that period. A server handling many connections should not inadvertently leave numerous workers or an event loop waiting on long lingers, as this can degrade its ability to serve other connections.

Choose the timeout based on application requirements and the close time budget. If non-blocking closing is needed, use an asynchronous I/O model or let the kernel continue processing after the application closes the descriptor according to platform semantics.

## 6. Zero Linger: Abortive Close and RST

When linger is enabled with `l_linger = 0`, many operating systems perform an **abortive close**. Instead of waiting for queued data to be sent and completing the FIN/ACK sequence, TCP cancels undelivered data and sends RST to reset the connection.

Example:

~~~c
struct linger opt;
opt.l_onoff = 1;
opt.l_linger = 0;

setsockopt(fd, SOL_SOCKET, SO_LINGER,
           &opt, sizeof(opt));

close(fd);
~~~

Common effects:

- Data remaining in the send queue may be discarded.
- The connection ends with RST instead of an orderly FIN/ACK sequence.
- The peer may receive a reset error, such as `ECONNRESET` on many POSIX systems or the corresponding Winsock error.
- Data not yet read by the peer application may be lost when the connection is reset.
- Applications should not view abortive close as a fast way to send FIN.

RST is a connection reset signal. It does not wait for the peer to acknowledge FIN and does not create a half-close process. The peer usually detects the reset on the next read/write operation or via the OS error-reporting mechanism.

### When Might Abortive Close Be Appropriate?

Abortive close can be useful when an application needs to abort a session immediately, such as when a session is no longer valid and pending data must not be sent further. But this is a decision with consequences for the peer. Using RST instead of graceful close in a protocol requiring complete exchange can cause the peer to lose responses or record unexpected errors.

Do not enable zero linger just to avoid TIME-WAIT or make `close()` return faster. TIME-WAIT is a normal part of TCP; resetting a connection can lose data and cause the peer application to handle errors.

## 7. Distinguishing FIN and RST

| Characteristic | FIN — Graceful Close | RST — Reset |
|---|---|---|
| Meaning | No more data sent in one direction | Abort or reject connection state |
| Queued data | TCP processes in order before FIN if closing gracefully | Undelivered data may be discarded |
| Peer response | Peer ACKs FIN, can continue sending in the opposite direction | Peer receives reset error, does not execute normal FIN close handshake |
| State | Can go through FIN-WAIT, CLOSE-WAIT, LAST-ACK, TIME-WAIT | Connection is reset per TCP handling |
| Use with SO_LINGER | Default or positive linger typically aims for graceful close | Enabled zero linger typically requests abortive close |

For example, if a client sends an HTTP request and closes normally, the server can read all data up to FIN and send a response in the opposite direction. If the client performs an abortive close right after sending the request, the server may receive a reset instead of an orderly termination; data or responses in transit may be affected.

Also remember that FIN is a one-way termination. Upon receiving FIN, the peer can still send data in the remaining direction. RST destroys connection state and does not provide half-close behavior like FIN.

## 8. How Do close() and shutdown() Differ?

`close()` and `shutdown()` serve different purposes:

- `close()` releases a descriptor or socket handle according to OS rules. When the last reference to the socket is closed, TCP executes the termination procedure appropriate for the socket state and options.
- `shutdown()` disables one or both transmission directions of the socket, without necessarily releasing the descriptor. The application can still read data in the remaining direction after shutting down only the sending direction.

Common shutdown modes in POSIX APIs:

| Call | Meaning |
|---|---|
| `shutdown(fd, SHUT_RD)` | Receive no more data via the socket |
| `shutdown(fd, SHUT_WR)` | Send no more data; TCP can send FIN after queued data |
| `shutdown(fd, SHUT_RDWR)` | Disable both sending and receiving directions |

An orderly half-close flow might look like:

1. Client finishes sending the request.
2. Client calls `shutdown(fd, SHUT_WR)` to announce no more data will be sent.
3. Server receives EOF on the client → server direction, processes the request, and sends the response.
4. Client keeps reading the response until EOF.
5. Both sides close the socket per the application protocol.

SO_LINGER is primarily observed through socket close behavior; some platform documentation describes linger waiting effects on `shutdown()` as well. Do not generalize that every operating system handles the two APIs identically. Read the platform documentation and test with the exact socket type in use.

### Unread Data in the Receiving Direction

If an application closes a socket while unread incoming data remains, some TCP stacks may reset the connection instead of performing a graceful close as the application expects. Details depend on the operating system and socket state. To close gracefully, applications should read all necessary data, use half-close when appropriate, and follow the application protocol's termination conventions.

## 9. SO_LINGER Is Not an Application-Layer Delivery Guarantee

Three milestones must be distinguished:

1. **Application writes data successfully:** data is accepted by the send API into the local buffer; it does not mean the data has left onto the network.
2. **Peer TCP ACKs data:** the receiving TCP stack has acknowledged the bytes; it does not mean the peer process has read or processed the bytes.
3. **Peer application confirms business logic:** the peer process has received and processed the message according to the application protocol.

SO_LINGER controls how the close operation waits for data at the socket/TCP layer. It does not produce business confirmation at the third milestone.

For example, a client sends a payment command and calls `close()`. Even if positive linger waits for TCP ACK to succeed, the client still does not know whether the server recorded the transaction in its database. To know the business result, the application protocol must have an explicit confirmation response and may need a transaction ID to handle retries safely.

Do not use SO_LINGER in place of:
- Application-layer ACK or response.
- Idempotent retry mechanisms.
- Request/response timeouts.
- Error handling and transaction state.

## 10. Distinguishing SO_LINGER from Other Timeouts

| Option/Mechanism | What Does It Control? | What It Does Not Mean |
|---|---|---|
| `SO_LINGER` | Waiting behavior when closing a socket with pending outgoing data | Timeout for all I/O operations or business confirmation |
| `SO_SNDTIMEO` | Wait time for a blocking send operation on some APIs | Wait time for peer to acknowledge all data at close |
| `SO_RCVTIMEO` | Wait time for a blocking receive operation | Connection lifetime |
| TCP retransmission timeout | When TCP retransmits an unacknowledged segment | Close deadline chosen by the application |
| TCP keepalive | Detecting a peer that may no longer respond via probes | Guarantee that application data was processed |
| Application-layer timeout | Time limit waiting for response or business completion | Socket close mechanism at the TCP layer |

If an application needs to limit response wait time, set timeouts on receive operations or at the request/response layer. If you need to bound how long `close()` waits for TCP data, understand and test `SO_LINGER` on the target operating system.

## 11. Platform Differences and What to Test

The general semantics of SO_LINGER are widely shared, but implementation details are not completely uniform.

### Linux and POSIX-Style Systems

On Linux, `struct linger` typically uses two integer fields and `l_linger` is measured in seconds. Socket documentation states that enabling linger causes close to wait for queued data to be sent or until the timeout expires. Zero linger usually produces an abortive close and RST.

Timeout expiration handling, nonblocking sockets, return errors, and interaction with `shutdown()` must be verified on the running kernel/library version. Do not rely on one measurement on Linux to infer Windows or macOS behavior.

### Windows Winsock

Winsock uses `SO_LINGER` with the `linger` structure and the `closesocket()` operation. Positive linger can make the close operation wait on blocking sockets; on nonblocking sockets, closing with positive linger can return `WSAEWOULDBLOCK` per Winsock rules. Zero linger typically requests an abortive close.

Windows applications should check `closesocket()` and `WSAGetLastError()`, especially when using nonblocking sockets. Do not assume return values and handle states match `close()` on POSIX identically.

### BSD and macOS

BSD/macOS systems also provide SO_LINGER, though timeouts, close details, and additional TCP options may differ. Checking man pages and testing on the target OS version are necessary.

### Testing Checklist

When deploying an application that needs close control, test these cases:

- No SO_LINGER configured and closing when the send queue is empty.
- Closing right after sending a small amount of data.
- Closing after sending an amount of data larger than the link's immediate capacity.
- Enabling positive linger and letting the peer ACK normally.
- Enabling positive linger while having the peer stop reading or dropping packets on the path.
- Enabling zero linger and observing the peer receive RST.
- Calling `shutdown(SHUT_WR)`, reading the response until EOF, and then calling `close()`.
- Testing both blocking and nonblocking sockets if the application supports them.

Record close call duration, return values, OS errors, socket states, and FIN/RST packets. Test on the exact release platform.

## 12. Observing with Wireshark, tcpdump, and OS Tools

### Wireshark

Useful display filters:

- `tcp.flags.fin == 1` — find FIN segments.
- `tcp.flags.reset == 1` — find RST segments.
- `tcp.flags.ack == 1` — find segments with ACK.
- `tcp.analysis.retransmission` — find segments analyzed as retransmissions.
- `tcp.stream == 0` — limit to a specific TCP stream.

A graceful close typically has FIN/ACK in both directions. An abortive close typically shows RST. When positive linger expires, check whether the connection finishes FIN/ACK or terminates with RST, and compare against the API return result.

### tcpdump

You can capture TCP traffic of a host for analysis:

~~~bash
sudo tcpdump -ni eth0 -s 0 -w linger-test.pcap 'host 192.0.2.10 and tcp'
~~~

The address `192.0.2.10` belongs to the documentation range; replace it with the test machine's address in an authorized environment. Open the capture file in Wireshark and observe:

- Whether FIN is sent after queued data.
- Whether FIN is ACKed.
- Whether RST appears on abortive close or timeout.
- Which segments were retransmitted before the connection ended.
- The elapsed time from when the application called close to FIN/RST and when the API returned.

### Socket States

On Linux, `ss -tanp` can display TCP states and the process owning the socket. On Windows, `netstat -ano` shows endpoints, states, and PIDs. These tools help correlate packet captures with kernel state, though states can disappear quickly after closing.

If close blocks due to positive linger, record the start/end timestamps of the call and compare with ACK or RST packets. Do not judge by close duration alone to conclude the peer processed the data.

## 13. Common Misconceptions

- **"A successful `close()` means the peer read the data."** False. TCP ACK only confirms data reached the peer's TCP stack; the application may not have read it yet.
- **"Disabled linger means TCP discards pending data."** False. Usually the kernel continues sending the data and performs a graceful close afterward.
- **"Positive linger guarantees all data is delivered."** False. It only waits for a bounded time; a timeout or network error can leave remaining data unacknowledged.
- **"Zero linger just makes close faster."** False. It usually triggers an abortive close, discards unsent data, and sends RST.
- **"`SO_LINGER` is the timeout for `send()`."** False. It controls close behavior; send/receive timeouts have separate mechanisms.
- **"`shutdown(SHUT_WR)` is the same as `close()`."** False. Shutdown closes one transmission direction while keeping the socket to continue using the remaining direction; close releases the descriptor/handle.
- **"RST is equivalent to FIN."** False. FIN is a graceful close; RST resets the connection.
- **"`SO_LINGER` behaves identically on every operating system."** False. Wait times, nonblocking sockets, and error outcomes depend on the platform.

## 14. Self-Check

**Question 1:** When `l_onoff = 0`, how does `close()` typically handle queued data?

**Answer:** Linger is disabled, so close typically returns quickly. The kernel continues handling queued data and performs a graceful TCP close as the connection permits.

**Question 2:** When SO_LINGER is enabled with `l_linger = 0`, what does the peer typically observe?

**Answer:** An abortive close typically discards unsent data and sends RST. The peer may receive a reset error instead of EOF from FIN.

**Question 3:** Does positive linger guarantee the peer application processed the message?

**Answer:** No. It can wait for TCP ACKs from the peer stack, but ACK does not prove the application process read or processed the data.

**Question 4:** Why is `shutdown(SHUT_WR)` useful in request/response protocols?

**Answer:** The client can signal no more data will be sent with FIN while keeping the receiving direction open to read the server's response until EOF.

**Question 5:** If close waits until the linger timeout expires and then returns, can you conclude all data was sent?

**Answer:** No. The timeout only limits the wait time. Unacknowledged data may be discarded or the connection terminated depending on the implementation.

**Question 6:** To know whether the server successfully recorded a transaction, is SO_LINGER sufficient?

**Answer:** No. An application-layer confirmation response is required, paired with a transaction identifier and appropriate retry rules.

## Takeaways

SO_LINGER controls how the close operation waits for queued data. Disabled linger typically allows close to return quickly while the kernel continues a graceful close with FIN. Positive linger can wait for TCP ACKs within a bounded time; expiring does not guarantee data arrived. Zero linger typically performs an abortive close with RST and can lose undelivered data. `shutdown()` allows closing a single direction, whereas `close()` releases the socket. Test semantics per platform and use application-layer confirmation when you need to know the peer processed the data.
