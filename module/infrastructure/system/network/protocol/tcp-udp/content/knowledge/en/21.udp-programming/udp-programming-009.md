# DatagramSocket, DatagramPacket, and DatagramChannel in Java

Java provides two primary API families for working with UDP: **DatagramSocket/DatagramPacket** in the `java.net` package and **DatagramChannel** in the `java.nio.channels` package. Both send and receive independent datagrams, preserve individual message boundaries, and require no transport-layer handshake like TCP. The main difference lies in the programming model: `DatagramSocket` offers the familiar blocking socket API, while `DatagramChannel` supports `ByteBuffer`, non-blocking mode, and integration with `Selector` to serve many sockets within a single event loop.

A UDP application must decide how to handle packet loss, replies, duplicates, reordering, and timeouts on its own. Java APIs provide the mechanics to send and receive datagrams, yet a successful `send` call does not prove the receiver received or processed the data. This lesson covers socket lifecycles, packet structure, binding and data exchange, connecting a UDP socket to a peer, and common bugs when handling buffers and deploying servers.

## 1. Which API Should You Choose?

| API | Model | Best suited for |
|---|---|---|
| `DatagramSocket` | Traditional UDP socket, usually blocking | Simple client/server, request-response, small tools, or a few sockets |
| `DatagramPacket` | Data and source/destination address carrier for `DatagramSocket` | Wrapping payloads to send one datagram or receive one datagram |
| `DatagramChannel` | Java NIO UDP channel using `ByteBuffer` | Non-blocking I/O, `Selector`, event loops, or integrating with NIO architectures |
| `MulticastSocket` | Subclass of `DatagramSocket` for IP multicast | Joining multicast groups and receiving datagrams sent to a group |

Both `DatagramSocket` and `DatagramChannel` sit atop UDP. `DatagramChannel` does not turn UDP into TCP; it merely provides a different I/O interface. If you need an ordered byte stream with automatic retransmission, choose TCP or a higher-level protocol providing those guarantees.

## 2. `DatagramPacket` Represents a Single Datagram

`DatagramPacket` describes outgoing data or a receive buffer. It holds:

- A byte array containing the payload.
- A starting offset within the array.
- The length of data to send or maximum capacity when receiving.
- Destination IP address and port when sending, or source IP address and port after receiving.

A UDP datagram is a distinct unit. If an application sends two `DatagramPacket`s, the receiver receives two separate datagrams, not an automatically concatenated byte stream like TCP.

### Creating a Packet to Send

~~~java
byte[] payload = "hello".getBytes(StandardCharsets.UTF_8);
InetAddress destination = InetAddress.getByName("127.0.0.1");
int destinationPort = 9000;

DatagramPacket packet = new DatagramPacket(
    payload,
    payload.length,
    destination,
    destinationPort
);
~~~

The address and port in the packet specify where to send the datagram. The packet length is the actual number of bytes in the payload, not necessarily the full length of the backing array.

### Receiving a Packet and Reading the Source Address

~~~java
byte[] buffer = new byte[1200];
DatagramPacket packet = new DatagramPacket(buffer, buffer.length);

socket.receive(packet);

int receivedLength = packet.getLength();
InetAddress sourceAddress = packet.getAddress();
int sourcePort = packet.getPort();

String message = new String(
    packet.getData(),
    packet.getOffset(),
    receivedLength,
    StandardCharsets.UTF_8
);
~~~

Once `receive` completes, the packet holds the received payload along with the source IP address and port. Servers typically use this source address to route replies back to the exact endpoint that sent the request.

### Offset and Length

Never assume the payload always starts at index 0 of the array. When processing a `DatagramPacket`, use `getOffset()` and `getLength()` to pinpoint the exact valid byte range. When sending, `length` specifies how many bytes will be sent; the rest of the array is not transmitted automatically.

## 3. `DatagramSocket`: Create, Bind, Send, and Receive

`DatagramSocket` manages a UDP socket. The no-arg constructor typically creates a socket bound to a local port chosen by the OS. Constructors accepting a port or `SocketAddress` let the application bind to a specific endpoint.

~~~java
// Bind to port 9000 on matching IPv4 addresses.
DatagramSocket serverSocket = new DatagramSocket(9000);

// Or create an unbound socket first, then specify a local address.
DatagramSocket socket = new DatagramSocket(null);
socket.bind(new InetSocketAddress("127.0.0.1", 9001));
~~~

Binding a specific address restricts the receiving interface. Binding a wildcard lets the socket receive on matching interfaces per IP and OS configuration. When deploying dual-stack, verify the environment's IPv4/IPv6 behavior separately.

### Minimal UDP Server

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.nio.charset.StandardCharsets;

public class UdpEchoServer {
    public static void main(String[] args) throws Exception {
        byte[] buffer = new byte[1200];

        try (DatagramSocket socket = new DatagramSocket(9000)) {
            System.out.println("UDP server listening on port 9000");

            while (true) {
                DatagramPacket request =
                    new DatagramPacket(buffer, buffer.length);

                socket.receive(request);

                String message = new String(
                    request.getData(),
                    request.getOffset(),
                    request.getLength(),
                    StandardCharsets.UTF_8
                );

                System.out.println(
                    "From " + request.getAddress()
                    + ":" + request.getPort()
                    + " -> " + message
                );

                byte[] responseBytes =
                    ("echo: " + message).getBytes(StandardCharsets.UTF_8);

                DatagramPacket response = new DatagramPacket(
                    responseBytes,
                    responseBytes.length,
                    request.getAddress(),
                    request.getPort()
                );

                socket.send(response);
            }
        }
    }
}
~~~

The server binds port 9000 and waits for datagrams. Each `receive` gets one packet, processes the payload, and sends a reply to the source IP/port. The server does not call `listen` or `accept` like TCP. Multiple clients can send datagrams to the same bound UDP socket.

### Minimal UDP Client

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;

public class UdpEchoClient {
    public static void main(String[] args) throws Exception {
        InetAddress serverAddress = InetAddress.getByName("127.0.0.1");
        byte[] requestBytes = "hello from Java".getBytes(StandardCharsets.UTF_8);

        try (DatagramSocket socket = new DatagramSocket()) {
            socket.setSoTimeout(2000);

            DatagramPacket request = new DatagramPacket(
                requestBytes,
                requestBytes.length,
                serverAddress,
                9000
            );
            socket.send(request);

            byte[] responseBuffer = new byte[1200];
            DatagramPacket response =
                new DatagramPacket(responseBuffer, responseBuffer.length);
            socket.receive(response);

            String reply = new String(
                response.getData(),
                response.getOffset(),
                response.getLength(),
                StandardCharsets.UTF_8
            );
            System.out.println("Server replied: " + reply);
        }
    }
}
~~~

The client uses a source port chosen by the OS. `setSoTimeout(2000)` bounds how long `receive` waits; if no datagram arrives before the deadline, `receive` throws `SocketTimeoutException`. The timeout does not automatically retransmit the request. If retries are needed, the application must define retry counts, backoff, request IDs, and duplicate prevention.

The examples use loopback for local same-machine testing. When testing over a network, replace the server address with a reachable IP or hostname and make sure firewalls permit UDP on the chosen port.

## 4. Critical Bug When Reusing `DatagramPacket`

After `DatagramSocket.receive(packet)` receives a datagram, `getLength()` reflects the number of bytes received. That `length` value on the packet also becomes the maximum receive limit for the next `receive` call if the same `DatagramPacket` instance is reused.

Suppose the buffer has a capacity of 1200 bytes, yet the first datagram is only 80 bytes long. After `receive`, the packet's length is 80. If you reuse the packet without resetting its length, subsequent datagrams may be truncated at 80 bytes.

~~~java
byte[] buffer = new byte[1200];
DatagramPacket packet = new DatagramPacket(buffer, buffer.length);

while (true) {
    packet.setLength(buffer.length); // Restore capacity before each receive.
    socket.receive(packet);

    int length = packet.getLength();
    process(packet.getData(), packet.getOffset(), length);
}
~~~

This is a common bug because the program keeps running while datagrams after an initial short datagram get silently truncated. If you do not wish to reuse the packet, create a new `DatagramPacket` with the right buffer and capacity for each receive.

### Undersized Receive Buffer

If a datagram exceeds the provided receive capacity, the excess bytes may be truncated. `DatagramPacket` provides no portable mechanism to retrieve the truncated remainder after that `receive` call. Therefore:

- Define a maximum datagram size in the application protocol.
- Allocate a buffer large enough for that limit.
- Check `getLength()` before parsing headers or payloads.
- Reject messages with invalid lengths.
- Avoid datagrams large enough to cause IP fragmentation on the path.

Do not allocate an arbitrarily huge buffer to accept any size. Bound payloads according to MTU and real overhead across IPv4/IPv6, VPNs, tunnels, and target networks.

### Empty Datagrams

UDP permits 0-byte payload datagrams. Therefore, a `receive` returning a packet length of 0 does not mean the peer closed the connection like EOF on TCP. The application protocol must decide whether empty datagrams are valid.

## 5. `DatagramSocket.connect` Is Not TCP `connect`

`DatagramSocket` has `connect(InetAddress, port)` or `connect(SocketAddress)`. For UDP, `connect` merely binds a default peer onto the local socket:

- `send` can transmit to the selected peer without specifying a destination address in every packet.
- `receive` generally accepts datagrams only from the connected peer; datagrams from other sources are filtered per API semantics.
- The socket may become associated with a route and asynchronous errors related to that peer.

~~~java
try (DatagramSocket socket = new DatagramSocket()) {
    InetSocketAddress peer =
        new InetSocketAddress("127.0.0.1", 9000);
    socket.connect(peer);

    byte[] bytes = "hello".getBytes(StandardCharsets.UTF_8);
    DatagramPacket outgoing =
        new DatagramPacket(bytes, bytes.length);
    socket.send(outgoing);

    byte[] buffer = new byte[1200];
    DatagramPacket incoming =
        new DatagramPacket(buffer, buffer.length);
    socket.receive(incoming);
}
~~~

Calling `connect` on UDP does not send a SYN, does not wait for a SYN-ACK, and does not prove a server is listening. It also adds no ACKs, retransmissions, ordering, or congestion control. If the peer does not exist, an ICMP error may be surfaced asynchronously on a later I/O call depending on the OS.

Use UDP `connect` only when the application has one fixed peer or wants to filter incoming datagrams by source. If the socket needs to talk to multiple peers, use `send(packet)` with explicit destination addresses and `receive` to inspect sources.

## 6. `DatagramChannel`: UDP with Java NIO

`DatagramChannel` resides in `java.nio.channels`. It sends and receives datagrams using `ByteBuffer`, supports blocking and non-blocking modes, and can register with a `Selector`.

Common operations:

- `open()`: creates a channel.
- `bind(SocketAddress)`: binds a local address.
- `send(ByteBuffer, SocketAddress)`: sends one datagram to a peer.
- `receive(ByteBuffer)`: receives one datagram and returns the source address.
- `connect(SocketAddress)`: sets a default peer locally.
- `read(ByteBuffer)` and `write(ByteBuffer)`: used when the channel is connected.
- `configureBlocking(false)`: switches the channel into non-blocking mode.
- `close()`: releases the channel and underlying socket.

### Blocking `DatagramChannel` Example

~~~java
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.charset.StandardCharsets;

public class NioUdpServer {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel channel = DatagramChannel.open()) {
            channel.bind(new InetSocketAddress(9000));

            ByteBuffer buffer = ByteBuffer.allocate(1200);

            while (true) {
                buffer.clear();
                SocketAddress sender = channel.receive(buffer);

                if (sender == null) {
                    continue;
                }

                buffer.flip();
                byte[] received = new byte[buffer.remaining()];
                buffer.get(received);

                String message =
                    new String(received, StandardCharsets.UTF_8);
                System.out.println("From " + sender + ": " + message);

                ByteBuffer reply = ByteBuffer.wrap(
                    ("echo: " + message).getBytes(StandardCharsets.UTF_8)
                );
                channel.send(reply, sender);
            }
        }
    }
}
~~~

In blocking mode, `receive` waits for a datagram. Afterward, the `ByteBuffer` is in write mode; call `flip()` to switch to read mode before extracting the payload. After processing, call `clear()` to reset the buffer for the next datagram.

### `ByteBuffer` `position` and `limit` Rules

`DatagramChannel` sends bytes from the source buffer's current `position` to its `limit` as a single datagram. Upon a successful send, `position` advances by the bytes sent. On receive, incoming data is written between `position` and `limit` of the destination buffer, advancing `position` by the bytes received.

Typical sequence:

~~~java
buffer.clear();
SocketAddress sender = channel.receive(buffer);
if (sender != null) {
    buffer.flip();
    // Read payload from position to limit.
    buffer.clear();
}
~~~

If the destination buffer lacks capacity for the datagram, the excess bytes are discarded. Do not assume a subsequent `receive` call will retrieve the remainder; UDP does not split a single datagram across multiple reads like a TCP stream.

## 7. `DatagramChannel` `connect` and `send`/`receive`

`DatagramChannel` also supports `connect(peer)`. After connecting:

- `write(ByteBuffer)` sends datagrams to the default peer.
- `read(ByteBuffer)` receives datagrams from that peer.
- `send`/`receive` can still be used prior to connecting to specify explicit addresses.
- There is no TCP handshake or verification that the peer is alive.

~~~java
try (DatagramChannel channel = DatagramChannel.open()) {
    channel.connect(new InetSocketAddress("127.0.0.1", 9000));

    ByteBuffer outgoing = ByteBuffer.wrap(
        "request".getBytes(StandardCharsets.UTF_8)
    );
    channel.write(outgoing);

    ByteBuffer incoming = ByteBuffer.allocate(1200);
    int received = channel.read(incoming);

    if (received > 0) {
        incoming.flip();
        // Parse response within remaining().
    }
}
~~~

In blocking mode, `read` may block until a datagram arrives. In non-blocking mode, `read` can return `0` when no data is available yet. A return value of `0` can also correspond to an empty datagram; the application must distinguish based on context and protocol rules.

## 8. Non-Blocking `DatagramChannel` and `Selector`

When a server must handle multiple sockets or many peers without dedicating one blocking thread per socket, you can pair `DatagramChannel` with `Selector`:

1. Open a `DatagramChannel`.
2. Bind a local address.
3. Configure the channel for non-blocking mode.
4. Register `OP_READ` with a `Selector`.
5. When the selector signals readability, drain available datagrams until none remain.

~~~java
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;
import java.util.Iterator;

public class NioUdpSelectorServer {
    public static void main(String[] args) throws Exception {
        try (Selector selector = Selector.open();
             DatagramChannel channel = DatagramChannel.open()) {

            channel.bind(new InetSocketAddress(9000));
            channel.configureBlocking(false);
            channel.register(selector, SelectionKey.OP_READ);

            ByteBuffer buffer = ByteBuffer.allocate(1200);

            while (true) {
                selector.select();

                Iterator<SelectionKey> iterator =
                    selector.selectedKeys().iterator();

                while (iterator.hasNext()) {
                    SelectionKey key = iterator.next();
                    iterator.remove();

                    if (!key.isValid() || !key.isReadable()) {
                        continue;
                    }

                    DatagramChannel ready =
                        (DatagramChannel) key.channel();

                    while (true) {
                        buffer.clear();
                        SocketAddress sender = ready.receive(buffer);
                        if (sender == null) {
                            break;
                        }

                        buffer.flip();
                        byte[] bytes = new byte[buffer.remaining()];
                        buffer.get(bytes);

                        String message =
                            new String(bytes, StandardCharsets.UTF_8);
                        byte[] response =
                            ("echo: " + message).getBytes(StandardCharsets.UTF_8);

                        ready.send(ByteBuffer.wrap(response), sender);
                    }
                }
            }
        }
    }
}
~~~

In non-blocking mode, `receive` returns `null` when no datagram is currently available. Looping until `null` drains queued datagrams without blocking. The example illustrates the pattern; a production server must handle `IOException`, cap datagrams read per turn, validate payloads, manage backpressure, and shut down the event loop gracefully.

If `send` in non-blocking mode cannot transmit immediately, `DatagramChannel` may return `0` bytes sent. The application may need to queue outgoing datagrams and register `OP_WRITE` when needed; never discard unsent data while marking it sent.

## 9. Timeouts and Handling Datagram Loss

With `DatagramSocket`, `setSoTimeout` sets the wait timeout for `receive`:

~~~java
socket.setSoTimeout(1500);
try {
    socket.receive(packet);
} catch (SocketTimeoutException timeout) {
    // No datagram arrived before deadline.
}
~~~

This timeout only bounds a single blocking `receive`. It does not retransmit datagrams automatically, does not confirm the peer is dead, and does not act as a total deadline across multi-step processing.

`DatagramChannel` does not use `setSoTimeout` like `DatagramSocket`. NIO applications typically rely on `Selector.select(timeout)`, monotonic-clock deadlines, or event-loop timers to bound wait times.

If application-layer reliability is needed, message design should include:

- Message ID or sequence number.
- Reply ACKs confirming delivery according to a clear contract.
- Timeouts and retry budgets.
- Backoff with jitter.
- Deduplication to prevent re-executing retransmissions.
- Expiration limits to drop messages arriving too late.

Never retry indefinitely or immediately. Concurrent client retries can create a traffic storm and overload the server.

## 10. Datagram Size, MTU, and Buffer Limits

Java allows applications to build large datagram payloads, yet the API maximum is not the size to send across real networks. Oversized datagrams can trigger IP fragmentation. If one fragment is lost, the entire datagram may fail to be delivered to UDP; some firewalls or tunnels also block fragments.

Practical rules:

- Size payloads for the path MTU, including IP header, UDP header, and encapsulation.
- Avoid depending on fragmentation for critical data.
- For large payloads, split into application messages with IDs, indices, and total sizes; enforce fragment count and reassembly time limits.
- Validate sizes before parsing to prevent uncontrolled memory allocation.
- Treat datagrams truncated by a small buffer as invalid or incomplete messages.

There is no single optimal payload size for all networks. Measure on actual paths and account for IPv4/IPv6, VPNs, tunnels, Wi-Fi, and cellular links.

## 11. Errors and Security When Receiving UDP

UDP has no handshake to verify destination ports before sending. A successful Java `send` only indicates the OS accepted the send call locally. Datagrams can still be lost, blocked by firewalls, or hit a port with no listener.

Implementation considerations:

- Inspect source addresses and ports, but never treat source IP as an authenticated identity since UDP source addresses can be spoofed.
- For sensitive messages, use application-layer authentication and integrity protection, or a suitable security protocol such as DTLS.
- Bound packet sizes, send rates, active sessions, and allocated memory.
- Avoid large replies to tiny unauthenticated requests to mitigate amplification risks.
- Never parse length or offset fields directly without bounds checking.
- Handle `SocketException` and `IOException` according to socket state; do not swallow errors and keep reusing a potentially broken socket.

If the application requires security, reliability, congestion control, and multiplexing, evaluate proven protocols rather than reimplementing everything from scratch over `DatagramSocket`.

## 12. Diagnostics with Network Tools and Java Logs

### Checking Bound Sockets

On Linux:

~~~bash
ss -lunp
~~~

On Windows PowerShell:

~~~powershell
Get-NetUDPEndpoint
netstat -ano -p udp
~~~

Confirm the Java process binds the expected address and port. A socket bound to loopback receives only local-machine traffic; a socket bound to wildcard receives on matching interfaces.

### Capturing Datagrams

On Linux:

~~~bash
sudo tcpdump -nn -i any 'udp port 9000'
~~~

In Wireshark, use display filters:

~~~text
udp.port == 9000
udp.srcport == 9000
udp.dstport == 9000
~~~

Inspect source/destination IPs, source/destination ports, UDP length, payload, and timestamps. Compare client and server captures:

- Packet seen at client but missing at server: inspect routes, firewalls, NAT, interfaces, and capture points.
- Packet seen at server but Java logs nothing: inspect bind address, port, socket buffers, receive thread, and parsing errors.
- Server sends response but client sees nothing: inspect response destination IP/port, return-path firewall, and timeouts.
- Packet arrives yet payload is truncated: inspect `DatagramPacket` or `ByteBuffer` sizes and protocol datagram limits.

### Recommended Application Logs

- Local and remote addresses and ports.
- Message ID or sequence number if used by the protocol.
- Datagram length and message type.
- Receive, processing, and reply timestamps.
- Timeouts, retry counts, and packet drop reasons.
- Exception class and underlying error code.

A packet capture shows that a datagram appeared at the observation point; it does not prove Java read or processed the payload. Cross-check application logs and metrics to identify which layer stopped the packet.

## 13. Checklist for Building a Java UDP Service

1. **Choose the API:** `DatagramSocket` for simple blocking flows; `DatagramChannel` for NIO, non-blocking I/O, or `Selector`.
2. **Choose endpoints:** decide IPv4/IPv6, bind address, port, and peer; never use wildcard addresses as destination addresses.
3. **Define the protocol:** message type, version, length, ID, sequence, and encoding; specify byte order clearly.
4. **Enforce size limits:** define maximum payload and size buffers accordingly; avoid unnecessary IP fragmentation.
5. **Manage packets/buffers:** use `getOffset`/`getLength` on `DatagramPacket`; use `flip`/`clear` properly on `ByteBuffer`; reset packet length when reusing.
6. **Manage time:** use `setSoTimeout` for blocking receive or `Selector` timeouts/deadlines for NIO.
7. **Define reliability:** if needed, add ACKs, bounded retries, backoff, and deduplication.
8. **Protect the service:** authenticate sources per protocol, and enforce rate, size, session, and queue limits.
9. **Close resources:** use `try-with-resources` or close sockets/channels during shutdown.
10. **Test network faults:** simulate packet loss, duplicates, reordering, oversized datagrams, timeouts, and unreachable peers.

## 14. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `DatagramSocket` creates a TCP-like connection. | It creates a UDP socket; there is no TCP handshake or reliable connection. |
| `DatagramPacket` is a byte stream. | It represents a single datagram with its payload and associated addresses. |
| `DatagramSocket.send` returning means the server received it. | It only indicates the OS accepted the send operation locally. |
| `DatagramSocket.connect` sends a SYN to the peer. | UDP `connect` only configures a default peer and source filtering on the local socket. |
| You can reuse `DatagramPacket` without resetting its length. | `receive` overwrites `length`; call `setLength(buffer.length)` before the next receive when reusing a packet. |
| `DatagramChannel.receive` can read the rest of a datagram on the next call. | One `receive` retrieves one datagram; excess bytes beyond the buffer are discarded. |
| Non-blocking `DatagramChannel` always returns a packet when `Selector` signals readable. | `receive` can return `null` if no datagram remains available; the event loop must handle this cleanly. |
| UDP timeouts automatically retransmit data. | Timeouts only indicate expiration of the wait; retries must be implemented by the application. |

## 15. Takeaways

- `DatagramSocket` is the classic blocking UDP API; `DatagramPacket` holds payload, offset, length, and source/destination addresses.
- `DatagramChannel` is Java NIO's UDP API, using `ByteBuffer` and supporting non-blocking I/O with `Selector`.
- UDP preserves datagram boundaries without guaranteeing delivery, ordering, deduplication, or retransmission.
- `DatagramSocket.connect` and `DatagramChannel.connect` configure peer state locally only; they perform no TCP handshake.
- When receiving packets, honor `offset` and `length`. When reusing `DatagramPacket`, reset `length` to buffer capacity before every `receive`.
- `ByteBuffer` needs `clear` before receiving, `flip` before reading, and proper handling of `position`/`limit`.
- A buffer smaller than the datagram drops excess payload; bound message sizes according to the protocol and real MTU.
- `setSoTimeout` bounds `DatagramSocket.receive`; `DatagramChannel` typically uses `Selector` timeouts or application deadlines.
- If ACKs, retries, ordering, or deduplication are needed, the application must define message IDs, timeouts, and handling policies.
- Always close sockets/channels, handle I/O errors, and correlate packet captures with application logs when diagnosing issues.

### Self-Check

1. What information does `DatagramPacket` hold besides the payload byte array?
2. Why does a UDP server using `DatagramSocket` call `bind` and `receive` without `listen` or `accept`?
3. How does `DatagramSocket.connect` differ from TCP `connect`?
4. The first received packet is 60 bytes long. Why must you call `setLength(buffer.length)` before the next `receive` if reusing `DatagramPacket`?
5. `DatagramChannel` receives data into a `ByteBuffer`. What are the roles of `clear()`, `flip()`, and `position`?
6. Why can a non-blocking `DatagramChannel` return `null` from `receive` even after the socket was reported readable?
7. Does `setSoTimeout` automatically retransmit a UDP request upon expiration? If retries are needed, what must the application add?
8. If Wireshark shows datagrams reaching the server yet the Java application does not process them, which layers should you inspect?
