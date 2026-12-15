# `connect`, `disconnect`, and Peer Filtering with UDP Datagrams in Java 15+

## 1. Objectives and Scope

UDP (*User Datagram Protocol*) is a **datagram-oriented** protocol that **does not establish a transport connection** like TCP. Each datagram carries source/destination endpoint information and may arrive, be lost, duplicated, or reordered. In Java, you can still call `DatagramSocket.connect(...)` or `DatagramChannel.connect(...)`. The name `connect` is misleading: it is an operation to **select a peer IP + port for the local socket**—**not a TCP handshake**—and it does not verify that the other side exists, create a reliable byte stream, automatically encrypt data, or automatically authenticate identity.

This lesson under the **UDP and Datagrams** group focuses on selecting a peer and changing the filter while a socket is active:

1. Distinguish `bind`, `connect`, `disconnect`, and `close`.
2. State accurately how `DatagramSocket` **filters incoming peers** and **restricts outgoing destinations** when connected.
3. Understand that a peer is identified by **both IP address and UDP port**, not just a hostname or port alone.
4. Know the socket state after `disconnect()`, buffered datagrams waiting in the receive queue, and common errors.
5. Compare `DatagramSocket` with `java.nio.channels.DatagramChannel`, especially `read/write` which are restricted to a connected channel.
6. Write a Java 15+ program running on **loopback** proving that another peer is excluded while connected, then accepted after disconnect.
7. Choose peer-filtering and data-validation strategies for multi-client applications without treating UDP connect as a security mechanism.

All APIs presented remain available in modern Java; do not use `SecurityManager` as a new security design or internal/deprecated APIs. To run production applications, use a vendor-supported JDK/JVM. Examples can be compiled at Java 15 level.

## 2. UDP Sockets and Peer Addresses

A UDP datagram has basic routing components:

- **Source IP** and **source UDP port**: where the datagram was sent from, as reported by the received packet.
- **Destination IP** and **destination UDP port**: the endpoint to which the datagram is sent.
- **Payload bytes**: application-defined content; UDP does not attach a message ID, login session, or validity guarantees for the application.
- **Length**: a datagram is received as a single unit. It is not part of an unbounded stream like TCP.

In Java, `InetAddress` represents an IP address, `InetSocketAddress` represents an **IP + port** endpoint, and `DatagramPacket` holds the data buffer along with send/receive endpoint metadata.

Example creating a UDP socket listening on loopback and asking the OS for an **ephemeral port**:

```java
InetAddress loopback = InetAddress.getLoopbackAddress();
try (DatagramSocket socket = new DatagramSocket(0, loopback)) {
    int localPort = socket.getLocalPort();
    System.out.println("Bound to local UDP port " + localPort);
}
```

This snippet can be placed inside a `main` method declaring `throws Exception`, with `import java.net.*`. The OS-chosen port is **not fixed**, so do not put a random port number into expected stdout. `DatagramSocket(0, loopback)` **binds** a local endpoint; it has not yet selected a remote peer.

**Bind answers:** "Which local address/port does this socket receive datagrams for?"

**Connect answers:** "On this UDP socket, which remote peer IP/port should be communicated with exclusively?"

Do not confuse **local port** with **remote port**. After `connect`, `getLocalPort()` is still the local port; `getPort()` is the **remote peer's** port.

## 3. Four Easily Confused Operations

| Operation | Function | TCP handshake? | Can the socket still be used? |
| --- | --- | --- | --- |
| `bind(localAddress)` | Binds the socket to a **local** IP/port | No | Yes |
| `connect(remoteAddress)` | Associates a **remote peer IP + port**, filters received datagrams, and restricts send destination | **No** | Yes |
| `disconnect()` | Removes the peer association, returning to **unconnected** UDP state | No | **Yes**, if no error occurred and the socket is not closed |
| `close()` | Closes the socket and releases resources | No | **No**; a new socket must be created to continue |

This is the semantics table of the **`DatagramSocket` API**, not a TCP lifecycle. Despite the method name `connect`, a UDP socket can `connect` to a port with **no listening process** and the call still completes. An ICMP destination unreachable (*port unreachable*) response, if any, may cause later send/receive operations to throw `PortUnreachableException`, but **there is no guarantee** this error will be received.

### State of `DatagramSocket`

| State | `isBound()` | `isConnected()` | `getRemoteSocketAddress()` |
| --- | --- | --- | --- |
| Newly bound socket, not yet connected | `true` | `false` | `null` |
| Successfully `connect`ed | `true` | `true` | Endpoint of the selected peer |
| Successfully `disconnect`ed | `true` | `false` | `null` |
| `close`d | May still report previously bound | May reflect connected state prior to close, depending on API | Do not use old flags instead of `isClosed()` |

**Small warning:** The Javadoc notes that `isBound()` and `isConnected()` may still reflect the state prior to `close()`. Therefore, if you care whether the socket is still usable, check `isClosed()` and manage its lifecycle explicitly rather than looking only at `isConnected()`.

## 4. `DatagramSocket.connect(...)`: Selecting and Filtering a Remote Peer

Two common overloads:

```java
socket.connect(InetAddress remoteAddress, int remotePort);
socket.connect(new InetSocketAddress(remoteAddress, remotePort));
```

The illustrative snippet assumes `socket`, `remoteAddress`, and `remotePort` are already prepared. If not yet `bind`ed, calling `connect` may cause the socket to automatically bind to a system-chosen local endpoint.

With a UDP socket connected to `192.0.2.10:5000` (an address from the documentation-reserved block), Java allows datagram exchange only with **that endpoint** on that socket:

- `receive(DatagramPacket)` only returns datagrams matching the connected remote **IP and port**. Datagrams from `192.0.2.11:5000` or `192.0.2.10:5001` are not from the selected peer.
- `send(DatagramPacket)` may only send to the connected peer. If the packet specifies a **different** address/port, the Javadoc specifies it may throw `IllegalArgumentException`.
- `isConnected()` returns `true`, `getInetAddress()` and `getPort()` reflect the peer's IP/port, and `getRemoteSocketAddress()` is the remote endpoint.
- `connect` does not create a session with authentication, ACKs, congestion control, retransmission, or message ordering. UDP remains UDP.

**Peer filtering here is an endpoint condition on the socket**, not a successful login. A datagram whose source IP/port matches the expected peer still does not prove application identity; addresses can be spoofed in some scenarios, NAT can alter endpoints, and the payload can be untrusted data.

### 4.1. Both Sender IP **and** Sender Port Matter

Suppose two processes are on the same host:

```text
Peer A: 127.0.0.1:41001
Peer B: 127.0.0.1:41002
Receiver: 127.0.0.1:42000
```

If the receiver connects to `127.0.0.1:41001`, then B is a **different peer** even though it shares the same IP `127.0.0.1`. In a NATed setup, multiple clients can share the same public IP but have different source ports; filtering by IP alone easily confuses senders.

Conversely, if you want a **multi-client UDP server** listening on port `42000`, connecting the server socket to one fixed peer is usually **inappropriate**. Leave the socket unconnected, read metadata from each packet, route requests by endpoint/client ID, and enforce authorization in the **application protocol**.

### 4.2. Sending Packets While Connected

Outgoing data is **bytes**. With a connected socket, the packet must target the right peer. Readable pattern:

```java
byte[] bytes = "ping".getBytes(StandardCharsets.UTF_8);
DatagramPacket packet = new DatagramPacket(
        bytes, bytes.length,
        new InetSocketAddress(remoteAddress, remotePort));
socket.send(packet);
```

This is an illustrative code fragment requiring `import java.net.*`, `java.nio.charset.StandardCharsets`, and valid `remoteAddress`, `remotePort`, and `socket` variables. `send` can return **without guaranteeing the datagram was received by the peer**. Do not treat a successful `send` as an ACK.

### 4.3. UDP Connect to Multicast Is Not Like a Unicast Peer

The `DatagramSocket` Javadoc states that a socket **connected to a multicast address is only used for sending packets**, not for receiving multicast normally. For multicast, you must design explicitly around multicast group APIs and appropriate network interfaces; do not use `connect(multicastAddress, port)` as a peer filter for a multicast-receiving server.

This lesson uses **unicast loopback** to illustrate a single remote peer.

## 5. `DatagramSocket.disconnect()`: Removing the Filter Without **Closing the Socket**

```java
socket.disconnect();
boolean unconnected = !socket.isConnected();
int unchangedLocalPort = socket.getLocalPort();
```

These are illustrative statements. After `disconnect()` succeeds, the socket is no longer associated with a remote peer, so you can:

- Send datagrams to **multiple different endpoints** using `DatagramPacket` instances carrying the appropriate destination address/port.
- Receive datagrams from **different peers** via `receive()` on the same local endpoint.
- `connect()` again to a new peer if the application wants to switch back to connected mode.
- Continue using the bound **local port**; `disconnect` is not `close`, so there is no need to rebuild the socket just to clear the peer filter.

**Do not use `disconnect` as a way to "flush all packets" or "block stale packets".** Datagrams already in the receive queue may have been filtered/dropped when connecting; the state of buffered data and packets arriving near the transition can depend on the JVM/OS. When switching peers at runtime, clearly define **session boundaries and validation by message ID/session ID** to avoid accepting stale responses after the filter is opened.

### 5.1. Switching Peers

A simple workflow for a client might look like:

```text
UNCONNECTED
    |
    | connect(A)
    v
CONNECTED_TO_A  -- received datagrams only from A; sends only to A
    |
    | disconnect()
    v
UNCONNECTED
    |
    | connect(B)
    v
CONNECTED_TO_B  -- received datagrams only from B; sends only to B
    |
    | close()
    v
CLOSED
```

This is a **logical** state diagram; it does not guarantee the kernel cleared every stale packet at the exact moment of transition. If your protocol cannot tolerate any response from an old session, **do not rely solely on connect/disconnect**: add an authenticated generation/version/session token at the application layer or create another socket as needed.

### 5.2. If `disconnect()` Fails

In modern JDKs, `DatagramSocket.disconnect()` can throw `UncheckedIOException` if it cannot remove the association and restore a consistent state. The Javadoc recommends **closing the socket if disconnect fails**, because the connection state after an error may be indeterminate.

Similarly, if reconnecting to a new peer fails, the Javadoc may consider the post-error state **indeterminate**. Do not assume you can keep sending as if still connected to the previous peer. Closing and creating a new socket is easier to reason about when exact state is required.

## 6. How Does Peer Filtering Affect Queued Datagrams?

The Javadoc for `DatagramSocket.connect(...)` and `DatagramChannel.connect(...)` states that **datagrams already in the socket receive buffer and not yet received before calling connect may be discarded**.

This has three important consequences:

1. **There is no guarantee datagrams queued before connect remain intact.** If transitioning from unconnected to connected under load, the application must tolerate packet loss and design retries if needed.
2. **There is no guarantee a packet sent by another peer right around connect time will be checked against an arbitrary "application timestamp".** Both the socket and kernel may participate; do not write tests asserting an exact number of dropped packets in a race.
3. **Discarded packets cannot be recovered** simply by calling `disconnect`. If the socket discarded a datagram from peer B while connected, after disconnect you can only receive **a newly sent datagram from B**—not "resurrect" the old packet.

In the complete example, the program **connects before sending**, then has peer B send a packet, peer A send a packet, and the receiver receive. The result receives A's packet; after `disconnect`, B sends **a new packet** and the receiver gets it. This avoids relying on packets already sitting in the queue before connect.

## 7. Complete Java 15+ Example: Filtering Peer A, Excluding Peer B, Then Disconnecting

Create the file **`UdpPeerFilterDemo.java`**:

```java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class UdpPeerFilterDemo {
    static void send(DatagramSocket source, InetAddress address, int port,
                     String text) throws Exception {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        DatagramPacket packet = new DatagramPacket(
                bytes, bytes.length, new InetSocketAddress(address, port));
        source.send(packet);
    }

    static String receive(DatagramSocket socket) throws Exception {
        byte[] buffer = new byte[128];
        DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
        socket.receive(packet);
        return new String(packet.getData(), packet.getOffset(),
                packet.getLength(), StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();

        try (DatagramSocket receiver = new DatagramSocket(0, loopback);
             DatagramSocket allowedPeer = new DatagramSocket(0, loopback);
             DatagramSocket otherPeer = new DatagramSocket(0, loopback)) {

            receiver.setSoTimeout(2000);
            int receivingPort = receiver.getLocalPort();
            receiver.connect(new InetSocketAddress(
                    loopback, allowedPeer.getLocalPort()));

            System.out.println("connected=" + receiver.isConnected());
            System.out.println("peerPortMatches="
                    + (receiver.getPort() == allowedPeer.getLocalPort()));

            try {
                send(receiver, loopback, otherPeer.getLocalPort(), "wrong-dest");
                System.out.println("wrongDestinationRejected=false");
            } catch (IllegalArgumentException expected) {
                System.out.println("wrongDestinationRejected=true");
            }

            send(otherPeer, loopback, receivingPort, "from-other");
            send(allowedPeer, loopback, receivingPort, "from-allowed");

            String accepted = receive(receiver);
            System.out.println("whileConnected=" + accepted);

            receiver.disconnect();
            System.out.println("disconnected=" + !receiver.isConnected());
            System.out.println("remoteCleared="
                    + (receiver.getRemoteSocketAddress() == null));
            System.out.println("localPortPreserved="
                    + (receiver.getLocalPort() == receivingPort));

            send(otherPeer, loopback, receivingPort, "after-disconnect");
            System.out.println("afterDisconnect=" + receive(receiver));
        }
    }
}
```

### 7.1. Compiling and Running

Use a modern JDK whose compiler supports `--release 15` (such as JDK 21 or JDK 24). From the directory containing the file:

```bash
javac --release 15 -encoding UTF-8 UdpPeerFilterDemo.java
java UdpPeerFilterDemo
```

**Expected stdout in a normal working UDP loopback environment:**

```text
connected=true
peerPortMatches=true
wrongDestinationRejected=true
whileConnected=from-allowed
disconnected=true
remoteCleared=true
localPortPreserved=true
afterDisconnect=after-disconnect
```

This example was compiled with `--release 15` and run successfully on OpenJDK 24 in a loopback test environment. Using `new DatagramSocket(0, loopback)` to let the OS assign ephemeral ports ensures the output **does not depend on specific port numbers**. The `setSoTimeout(2000)` limit prevents hanging forever if the OS forbids UDP loopback or the test environment drops packets. Do not treat local loopback as a 100% UDP delivery guarantee across all environments: if a `SocketTimeoutException` occurs, check network policy and send/receive ordering.

### 7.2. Line-by-Line Explanation

**`connected=true`:** `receiver.connect(new InetSocketAddress(...))` associates the receiving socket with `allowedPeer`'s endpoint.

**`peerPortMatches=true`:** `receiver.getPort()` is the **remote peer port** and equals `allowedPeer`'s port. It **differs** from `receiver.getLocalPort()`—the local port.

**`wrongDestinationRejected=true`:** `send(receiver, loopback, otherPeer.getLocalPort(), ...)` tries to send from a connected socket to a **different** peer. `DatagramSocket.send` rejects it because the packet destination does not match the peer.

**`whileConnected=from-allowed`:** `otherPeer` sends `"from-other"` first, but the receiver only accepts packets from `allowedPeer`. Then `allowedPeer` sends `"from-allowed"`, and `receive` returns that payload.

**`disconnected=true`:** `disconnect` removes the remote peer association without closing the socket.

**`remoteCleared=true`:** `getRemoteSocketAddress() == null` after a successful disconnect.

**`localPortPreserved=true`:** The socket remains bound to its original local port; it was not recreated.

**`afterDisconnect=after-disconnect`:** `otherPeer` sends a **new** packet after disconnect; once the socket is unconnected, it is no longer dropped just because its source port differs from A.

**Why not print the actual ports?** Ephemeral port values change across runs. The boolean checks convey the intended semantics without making stdout OS-dependent.

### 7.3. Why Create a New `DatagramPacket` on Each Receive?

`receive(DatagramPacket)` writes data into the caller-supplied buffer along with sender address/port metadata and the actual data length. In the example, each receive allocates a fresh 128-byte buffer, avoiding bugs from reusing a packet whose `length` was modified.

If an application reuses a single `DatagramPacket`, check the semantics of `getLength()` and call `setLength(capacity)` before the next receive as needed. For messages longer than the buffer, the excess is **truncated** and does not appear in a subsequent `receive`.

## 8. Peer Filtering When the Socket Is **Unconnected**: Checking IP + Port in the Application

For a server sharing a single socket across many clients, you typically do not call `connect`; instead, you receive all datagrams on the local port and **read the sender from metadata**:

```java
DatagramPacket packet = new DatagramPacket(new byte[2048], 2048);
socket.receive(packet);

InetAddress senderIp = packet.getAddress();
int senderPort = packet.getPort();
int length = packet.getLength();
```

This is an **illustrative snippet** requiring a valid `socket` and `import java.net.*`. `getAddress()` and `getPort()` retrieve the endpoint **actually reported by the packet**; never read `packet.getData()` and guess the source from a text string sent by the client.

If an application wants to serve only peer A while keeping an unconnected socket for architectural reasons:

```java
InetAddress expectedIp = /* address determined from trusted configuration */;
int expectedPort = /* port determined from trusted configuration */;

while (true) {
    byte[] buf = new byte[2048];
    DatagramPacket packet = new DatagramPacket(buf, buf.length);
    socket.receive(packet);

    if (!expectedIp.equals(packet.getAddress())
            || expectedPort != packet.getPort()) {
        continue; // Drop packet from other endpoint.
    }

    // Only now parse/validate payload within packet.getLength() bytes.
}
```

This is **illustrative pseudocode**, not standalone compilable code, because `expectedIp`/`expectedPort` must be filled in and `socket` must exist. For a multi-peer server, replace the fixed check with an endpoint/client table and appropriate **session/authorization**.

**Why require both address and port?** Because multiple clients can share a public IP behind NAT; two requests from the same IP with different source ports are not the same UDP endpoint. Nor can you assume a source port stays constant indefinitely: NAT rebinding, network changes, or client restarts can change the endpoint. In authenticated-session systems, an endpoint change requires an explicit **revalidation** procedure rather than blindly treating any packet with the same payload ID as the old user.

### 8.1. Endpoint Filtering Differs from Identity Authentication

An IP+port whitelist has **routing/filtering** value and reduces noise, but **does not replace authentication/authorization**. Depending on the network environment, source address spoofing can occur; on a local network, an attacker can also inject forged packets toward a listening port if the system lacks other protections.

If datagrams must be protected against spoofing and tampering:

- Use **message authentication** at the application layer, or a standardized, properly implemented authenticated/encrypted UDP protocol (such as DTLS where appropriate).
- Consider **replay protection**, nonces, request IDs, sequence/generation numbers, and token expiration.
- Only parse size-bounded payloads; validate format, length, version, permissions, and session state.
- Use rate limits, quotas, firewall/network policies, and safe logging if a public UDP endpoint is exposed to the Internet.
- Do not "trust" a hostname supplied in a payload; if DNS is needed, resolve/configure it under control, accounting for IPv4/IPv6 addresses and IP changes over time.

**UDP connect has no TLS handshake**, performs no key exchange, and says nothing about peer identity or trustworthiness; it only restricts the socket's endpoint.

## 9. `DatagramChannel.connect/disconnect` in Java NIO

`java.nio.channels.DatagramChannel` is the Java NIO option for UDP, suited when you need `ByteBuffer`, selector/non-blocking I/O, or integration with an NIO pipeline.

### 9.1. Key Rules

- `DatagramChannel.open()` returns an open but **unconnected** channel.
- `channel.bind(localAddress)` binds a local port (if unbound, connect/send may auto-bind).
- `channel.connect(remote)` associates a peer IP+port. The channel only receives/sends datagrams with that peer.
- `channel.disconnect()` removes the association; the channel returns to unconnected if still open.
- `channel.isConnected()` and `channel.getRemoteAddress()` observe state.
- `channel.send(ByteBuffer, SocketAddress)` and `channel.receive(ByteBuffer)` can be used when **unconnected**.
- `channel.read(ByteBuffer)` and `channel.write(ByteBuffer)` require a **connected channel**, because neither method **takes a remote address parameter**.
- `channel.configureBlocking(false)` enables non-blocking mode; in this mode `receive` can return `null` when no datagram is immediately available.

**Do not confuse `DatagramSocket.connect` and `DatagramChannel.connect` on repeated calls:** `DatagramChannel.connect` throws `AlreadyConnectedException` if the channel is already connected. To switch peers, call `disconnect()` before `connect(newPeer)`. With `DatagramSocket`, calling `connect` again attempts to switch the remote peer.

### 9.2. Short NIO Pattern

```java
try (DatagramChannel channel = DatagramChannel.open()) {
    channel.bind(new InetSocketAddress(0));
    channel.connect(new InetSocketAddress("127.0.0.1", 9000));

    ByteBuffer payload = StandardCharsets.UTF_8.encode("hello");
    channel.write(payload); // Destination already associated: 127.0.0.1:9000.

    channel.disconnect();
    // Now channel.send(buffer, someOtherRemote) can be used if needed.
}
```

This is an **illustrative snippet** requiring these imports:

```java
import java.net.InetSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.charset.StandardCharsets;
```

`9000` is only a **hypothetical port for illustration**—the snippet does not create a receiving process on that port, and there is no guarantee the payload is received by the other side. Do not treat a successful `channel.write` as a successful connection or application response. `ByteBuffer` tracks `position`/`limit`, so real code must `flip`/`clear` or allocate new buffers properly across multiple datagrams.

### 9.3. Quick Comparison of the Two APIs

| Criterion | `DatagramSocket` | `DatagramChannel` |
| --- | --- | --- |
| Payload object | `DatagramPacket` + `byte[]` | `ByteBuffer` |
| Select peer | `connect(InetAddress, int)` / `connect(SocketAddress)` | `connect(SocketAddress)` |
| Clear peer | `disconnect()` | `disconnect()` |
| Observe peer | `getInetAddress/getPort/getRemoteSocketAddress` | `getRemoteAddress` |
| Send when unconnected | `send(packet)` with destination | `send(buffer, target)` |
| Receive when unconnected | `receive(packet)` returns address/port in packet | `receive(buffer)` returns `SocketAddress` |
| Send/receive API without address | Uses `send/receive` with packet; connect affects endpoint checks | `read/write` **only when connected** |
| Non-blocking and selector | Not the primary NIO interface | Supports `configureBlocking(false)`/`Selector` |
| Calling connect when already connected | Can attempt to switch remote peer | Throws `AlreadyConnectedException`; disconnect first |

Both run over **UDP**: neither provides delivery/ordering guarantees, application security, or changes to datagram size limits.

## 10. Application Scenarios and Design Decisions

### 10.1. UDP Client Communicating with a Single Fixed Server

A DNS-like or telemetry client sending to one fixed endpoint and wanting replies only from that endpoint can use connected UDP:

```text
bind local ephemeral port
connect(server IP, UDP port)
send(request)
receive(response)
validate response version/requestId/authentication
close or disconnect when necessary
```

The benefits are **avoiding repeated destination handling** and filtering out packets from other endpoints. However:

- You may still receive datagrams **not belonging to the current request** that come from the **same endpoint**.
- Request ID/generation/nonce, payload validation, timeouts, retries, and handling of delayed/duplicate packets are still needed.
- Server port/address may change due to DNS, failover, or NAT; decide clearly when to reconnect.
- An unauthenticated response from the right IP+port is not automatically trustworthy.

### 10.2. UDP Server Serving Multiple Clients

A server listening on a local port and handling many concurrent clients typically uses an **unconnected `DatagramSocket` or `DatagramChannel`**:

1. `bind` to the local port.
2. `receive` datagram and extract source IP+port.
3. Validate size limits, format, session, credentials, and permissions.
4. Process the message; if replying, send a `DatagramPacket` to the corresponding endpoint.
5. Manage cleanup/rate limits/idle timeouts per peer/session.

**Do not `connect` a shared server socket to client A and expect to still receive client B.** Doing so restricts the socket filter to A alone, defeating the goal of serving multiple endpoints.

Some architectures allocate a dedicated socket per peer, but that requires considering ports, memory, file descriptors, and how NAT/firewalls handle it. That is an architectural choice, not a requirement of UDP.

### 10.3. Failover Between A and B

If server A stops responding, a client can `disconnect()` and `connect(B)`, but:

- Packets from A may still arrive late or be discarded.
- Stale response packets from A already in the queue before connect may be dropped.
- B may have a different protocol or session state; `connect(B)` does **not** automatically re-authenticate or synchronize state.
- If switching peers affects session correctness, create a **new session or re-authenticate**, and distinguish request generations in the application.

Do not equate "connect succeeded" with "peer B is ready". With UDP, use **application-level health/ACK** if proof of peer receipt and processing is needed.

## 11. Timeouts, `PortUnreachableException`, and Error States

### 11.1. Setting a Receive Timeout

`DatagramSocket.receive(packet)` is a **blocking** operation under standard configuration. Use `setSoTimeout(milliseconds)` so it does not wait indefinitely:

```java
socket.setSoTimeout(1500);

try {
    DatagramPacket response = new DatagramPacket(new byte[4096], 4096);
    socket.receive(response);
    // Check sender, packet.getLength(), protocol message...
} catch (SocketTimeoutException e) {
    // Timeout: does not mean the server is dead.
}
```

This is an illustrative snippet requiring `import java.net.*` and a `socket` variable. After a timeout, the socket remains valid for further use if no other error occurred. UDP can lose packets in transit, responses can be delayed, or the server application may not have replied yet.

**Do not use timeouts as an authentication signal.** A packet may arrive from the right IP+port yet be forged or belong to a different pending request.

### 11.2. `PortUnreachableException`

With connected UDP, if the system receives an ICMP message reporting the destination is unreachable or the UDP port is closed, a subsequent `send` or `receive` call **may** throw `PortUnreachableException`.

The Javadoc clearly states **there is no guarantee** this exception will be thrown: ICMP may be blocked, never generated, or not delivered to Java. Therefore:

- Do not use the absence of an exception to conclude a remote peer exists.
- Do not treat the exception as an absolute protocol failure; classify network/firewall/peer causes and retry with bounds if the contract permits.
- Do not build connectivity logic solely on `socket.isConnected()`: this flag only indicates **local remote-association configuration**.

### 11.3. Other Errors

| Symptom | Common Cause | Handling |
| --- | --- | --- |
| `IllegalArgumentException` on `send(packet)` with connected socket | Packet targets an IP or port **different** from the connected peer | Use the matching endpoint or `disconnect` if sending to multiple peers is genuinely intended |
| `SocketTimeoutException` on receive | No permitted packet arrived within the time limit | Check send/peer/filter/network; use timeouts and a deliberate retry strategy |
| `PortUnreachableException` | System reports peer/port may be unreachable | Do not treat presence or absence of the error as an absolute signal |
| `SocketException` on bind | Port in use, OS permissions, or invalid address configuration | Check local bind, port, and firewall/network policies |
| `UncheckedIOException` on connect/disconnect | Failed to update association cleanly | Close socket if state is unclear; create a new socket when needed |
| `AlreadyConnectedException` with `DatagramChannel.connect` | Channel already connected | `disconnect()` before connecting to another peer |
| `NotYetConnectedException` with `DatagramChannel.read/write` | Channel not yet connected | Use `receive/send` or call `connect` |
| `ClosedChannelException` or I/O on closed socket | Lifecycle already ended | Create a new socket/channel; do not reuse closed objects |
| `receive` returns truncated payload | Buffer smaller than datagram | Set sensible payload limits, check protocol size, increase buffer as needed |
| Packets from B "disappear" while connected to A | **Peer filtering is working as designed** | To accept multiple peers, use an unconnected socket |
| Stale response received after `disconnect` | No application-level session/generation filter | Attach message IDs, authenticate, and discard stale-session data |
| Not truly connected despite `isConnected() == true` | UDP has no handshake verifying the other side | Use valid application-level probes/responses and timeouts |
| `receive` decodes text incorrectly | Decoded entire buffer or mismatched charset | Use `getOffset/getLength` and the protocol's encoding; never parse unreceived bytes |

## 12. Reliable Testing of Peer Filtering

To verify the API's actual effects, test invariants rather than trying to predict every packet on a real network:

1. **Before connect:** `isConnected() == false` and `getRemoteSocketAddress() == null`.
2. **After connect:** remote address/port matches endpoint A, status is true.
3. **Send to matching destination:** packet to A is accepted for sending (does not mean A received it).
4. **Send to wrong destination:** `DatagramSocket.send` from a connected socket to B is rejected with `IllegalArgumentException`.
5. **Receive while connected:** packet from B is not returned to the application; packet from A is received.
6. **After disconnect:** remote address becomes `null`, `isConnected() == false`, local port is unchanged.
7. **Receive after disconnect:** a **new** datagram from B can be received.
8. **Packet right before connect:** do not assert the queue keeps it intact; the API permits dropping queued packets.
9. **Check both sender IP and port:** on an unconnected socket, never filter by only one of the two.
10. **Timeout:** never let unit tests hang indefinitely; packet loss can happen even on simulated networks.
11. **Security:** a packet with the right source endpoint still needs message ID, nonce/session, and authentication checks if business logic requires them.
12. **Channel:** distinguish `send/receive` from `read/write`, verify `AlreadyConnectedException`, and verify non-blocking `receive == null` when no packet is available.

**Do not build default tests that depend on the Internet, public DNS, external UDP services, or a hardcoded remote port.** Loopback + ephemeral ports are much better suited for testing Java API behavior. For peer-filtering tests, use **two source sockets with different source ports**, as in `UdpPeerFilterDemo`.

## 13. Quick Takeaways

- **`bind` selects the local endpoint.**
- **`connect` selects the remote peer by IP + port, filters incoming peers, and restricts outgoing destinations.**
- **UDP connect is not a handshake, not an ACK, provides no delivery/order guarantees, and does not authenticate the peer.**
- **`disconnect` removes the remote association while preserving the socket and local binding; `close` ends object usage.**
- **Packets already in the receive queue before connect may be discarded; do not rely on stale data after changing associations.**
- **A connected `DatagramChannel` allows `read/write`; unconnected uses `send/receive` with an endpoint, and calling `connect` a second time while connected throws `AlreadyConnectedException`.**
- **Multi-client servers should use an unconnected socket and select/validate endpoints per request.**
- **Source IP+port is a routing filter, not an authenticated identity; protocol validation and security are still required separately.**

## 14. Official Documentation Still Applicable

- **Java SE 15 — `DatagramSocket`**, `connect(InetAddress,int)`, `connect(SocketAddress)`, `disconnect`, `receive`, `send`, and `setSoTimeout`: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/net/DatagramSocket.html
- **Java SE 25 — `DatagramSocket`**, check current API for peer association, queues, `UncheckedIOException`, and `PortUnreachableException`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html
- **Java SE 15 — `DatagramPacket`**, `getAddress`, `getPort`, `getOffset`, `getLength`, and buffer rules: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/net/DatagramPacket.html
- **Java SE 15 — `DatagramChannel`**, connected mode, `read/write`, `send/receive`, `AlreadyConnectedException`, and non-blocking mode: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/DatagramChannel.html
- **Modern Java SE — `DatagramChannel`**, supported API: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html
- **Java SE 15 — `SocketTimeoutException`**, timeouts and I/O handling: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/net/SocketTimeoutException.html
- **Java SE 15 — `PortUnreachableException`**, ICMP and peer-detection limits: https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/net/PortUnreachableException.html
- **RFC 768 — User Datagram Protocol**, IP/port/datagram foundation: https://www.rfc-editor.org/rfc/rfc768
- **RFC 8085 — UDP Usage Guidelines**, considerations on reliability, congestion, and using UDP in applications: https://www.rfc-editor.org/rfc/rfc8085

**Conclusion:** `DatagramSocket.connect/disconnect` and `DatagramChannel.connect/disconnect` are tools to **select, filter, or unfilter a remote UDP peer** on a local socket. They clarify the communicating endpoint, but do not establish a reliable connection, initiate a secure session, or manage stale application data. In Java 15+ and modern JDKs, use them according to whether you need **one peer or multiple peers**, check both address and port, bound receive timeouts, and add authentication/replay protection when the protocol requires it.