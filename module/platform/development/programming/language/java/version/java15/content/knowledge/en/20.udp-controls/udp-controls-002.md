# DatagramSocket combined with DatagramChannel — UDP controls in Java 15

> **Objective:** Understand how to combine the `java.net.DatagramSocket`/`DatagramPacket` UDP API with NIO `java.nio.channels.DatagramChannel`/`ByteBuffer` on the **same endpoint**; know how to create a `DatagramSocket` view via `DatagramChannel.socket()`, when `DatagramSocket.getChannel()` returns `null`, blocking/non-blocking rules, `Selector`, `bind`/`connect`, timeouts, `close` lifecycle, and common errors. This lesson focuses on APIs **that still apply in modern Java**. Java 15 includes **JEP 373 — Reimplement the Legacy DatagramSocket API**: this is an internal JDK implementation change, **not advice to use legacy implementation APIs or a claim that `DatagramSocket` has been deprecated**. The examples use Java 17+ and have been compiled and run.

## 1. Understanding the two UDP access interfaces

UDP (User Datagram Protocol) transports **independent datagrams**. A datagram carries a sequence of bytes and a destination address; packets can be lost, arrive out of order, be duplicated, or be dropped by the network. **A successful `send` is not proof that the receiver processed the packet**. There is no continuous TCP byte stream, no TCP connection handshake, and no reliability automatically guaranteed by `DatagramSocket` or `DatagramChannel`.

Java has two main ways to program UDP:

- **`DatagramSocket` + `DatagramPacket` (`java.net`):** a **blocking** operation model using packets containing a byte array, offset/length, and address. Calls `socket.send(packet)`, `socket.receive(packet)`, `socket.setSoTimeout(ms)`. Suitable for simple code or integrating code that uses `DatagramPacket`.
- **`DatagramChannel` + `ByteBuffer` (`java.nio.channels`):** a **channel** model with `send(src, target)`, `receive(dst)`, and `connect`/`read`/`write`. Can call **`configureBlocking(false)`** and register with a `Selector` to handle multiple channels in an event loop.

`DatagramChannel` has existed since Java 1.4; both APIs remain supported on modern JDKs. Java 15 introduced **JEP 373**, changing how the JDK implements the underlying DatagramSocket/MulticastSocket APIs to make them easier to maintain and evolve, **without changing usage principles**. Not every new `DatagramSocket` has a public `DatagramChannel` that a developer can retrieve.

## 2. The right way to combine them: create the channel first, get the socket view later

Standard approach:

~~~java
try (DatagramChannel channel = DatagramChannel.open()) {
    DatagramSocket socketView = channel.socket();
    System.out.println(socketView.getChannel() == channel); // true
}
~~~

This is an **illustrative code snippet inside a method** with imports for `java.nio.channels.DatagramChannel` and `java.net.DatagramSocket`, and declaring or handling `IOException`.

**Exact relationship:**

- `DatagramChannel.open()` opens a channel. `channel.socket()` returns the **single `DatagramSocket` associated with the channel**.
- `socketView.getChannel() == channel` is `true`: the two objects **are two views of the same underlying UDP socket**, not two new endpoints on two different ports.
- A `DatagramSocket` created independently with `new DatagramSocket(...)` **does not automatically have a channel**. `ordinary.getChannel()` normally returns **`null`** per the API contract; there is no standard method to "wrap an arbitrary ordinary DatagramSocket into a DatagramChannel".
- To use both NIO channels and packet operations on the **same socket**, **initialize via `DatagramChannel.open()`** and then call `socket()`.
- The `DatagramSocket` view and `DatagramChannel` share the **bound address/port, connection state, and close lifecycle**. Do not treat them as two independent copies.

Comparison example:

~~~java
try (DatagramSocket ordinary = new DatagramSocket();
     DatagramChannel channel = DatagramChannel.open()) {

    DatagramSocket view = channel.socket();
    System.out.println(ordinary.getChannel() == null); // true
    System.out.println(view.getChannel() == channel);   // true
}
~~~

This is code inside a method. `new DatagramSocket()` may automatically bind to a local port; `DatagramChannel.open()` is initially unbound and only binds when requested. If you want exact control over address/port, use an explicit `bind(...)` before receiving.

### Object flow

~~~text
DatagramChannel.open()
        |
        | channel.socket()
        v
   DatagramSocket view
        |
        +---------------------------+
        | Same underlying UDP socket|
        | Same local address/port   |
        | Same peer if connected    |
        | Same close lifecycle      |
        +---------------------------+
         ^                      ^
         |                      |
channel.receive(ByteBuffer)   socketView.receive(DatagramPacket)
channel.send(ByteBuffer, to)  socketView.send(DatagramPacket)
~~~

**Do not read concurrently from both views if you need deterministic packet routing.** Both receive paths can compete for the **same datagram queue**; a packet received via the channel will not appear again via the socket view.

## 3. Comparing key methods

| Goal | `DatagramSocket` view | `DatagramChannel` |
| --- | --- | --- |
| Create endpoint with both interfaces | Use `channel.socket()` | `DatagramChannel.open()` |
| Bind address/port | `socket.bind(local)` | `channel.bind(local)` |
| Inspect local port | `socket.getLocalPort()` | `((InetSocketAddress) channel.getLocalAddress()).getPort()` |
| Send without connecting | `socket.send(DatagramPacket)` | `channel.send(ByteBuffer, target)` |
| Receive without connecting | `socket.receive(DatagramPacket)` | `channel.receive(ByteBuffer)` |
| Send when connected | `socket.send(packet)` with matching target | `channel.write(buffer)` or `send(...)` |
| Receive when connected | `socket.receive(packet)` | `channel.read(buffer)` or `receive(buffer)` |
| Connected peer | `socket.connect(remote)`/`disconnect()` | `channel.connect(remote)`/`disconnect()` |
| Blocking receive timeout | `socket.setSoTimeout(ms)` for `socket.receive` | Does not apply directly to `channel.receive`; design timeout via `Selector`/deadline |
| Non-blocking | **No non-blocking send/receive mode on the `DatagramSocket` adapter** | `channel.configureBlocking(false)` |
| Combine with `Selector` | Cannot register socket view | `channel.register(selector, OP_READ)` when non-blocking |
| Data buffer | `byte[]` inside `DatagramPacket` | `ByteBuffer` with `position/limit` |
| Release resource | `socket.close()` | `channel.close()` |

**Note on `read`/`write`:** Unlike `receive`/`send`, `DatagramChannel.read` and `write` only work when the channel **is connected**. On an unconnected channel, `read` can throw `NotYetConnectedException`; `write` also requires a valid peer.

## 4. Binding an address and using a UDP port

An endpoint only receives packets on its corresponding local address/port. IPv4 loopback example:

~~~java
InetAddress ip = InetAddress.getByName("127.0.0.1");
try (DatagramChannel channel =
             DatagramChannel.open(StandardProtocolFamily.INET)) {
    channel.bind(new InetSocketAddress(ip, 0));
    DatagramSocket socket = channel.socket();

    int assignedPort = socket.getLocalPort();
    int channelPort =
            ((InetSocketAddress) channel.getLocalAddress()).getPort();

    System.out.println(assignedPort == channelPort); // true
}
~~~

This is illustrative code inside a method, requiring imports from `java.net` and `java.nio.channels`.

- `127.0.0.1` is the **IPv4 loopback** address: packets stay within the machine.
- `StandardProtocolFamily.INET` requests the IPv4 family; the example uses a consistent IPv4 literal to avoid confusion with IPv6 loopback.
- Port `0` when binding means **let the operating system pick an available ephemeral port**, not "destination port 0".
- `channel.bind(...)` and `socket.bind(...)` are two ways to bind the **same underlying endpoint**. **Do not bind twice** as if configuring two independent sockets.
- In real systems, if a server needs a fixed port, choose the local port and address according to deployment requirements; tests should use port `0` to avoid conflicts with other applications.

**Do not hardcode port 12345 in tests** and expect it to always be free. Retrieve the OS-assigned port with `getLocalSocketAddress()` or `getLocalPort()` for test sending.

## 5. Sending and receiving: one datagram at a time

### Using `DatagramSocket`

~~~java
byte[] payload = "hello".getBytes(StandardCharsets.UTF_8);
DatagramPacket outbound =
        new DatagramPacket(payload, payload.length, targetAddress);
socket.send(outbound);
~~~

`targetAddress` is an existing `SocketAddress`, such as the receiver's `InetSocketAddress`. This is code inside a method with an already-bound socket, not a standalone program.

Receiving:

~~~java
byte[] storage = new byte[1024];
DatagramPacket inbound =
        new DatagramPacket(storage, storage.length);
socket.receive(inbound);

String text = new String(inbound.getData(), inbound.getOffset(),
        inbound.getLength(), StandardCharsets.UTF_8);
SocketAddress sender = inbound.getSocketAddress();
~~~

**Use `inbound.getLength()`**, do not read the entire `storage.length`: bytes beyond the received datagram length **are not message content**. `getOffset()` is also important when the packet uses a subarray.

### Using `DatagramChannel`

~~~java
ByteBuffer outgoing =
        ByteBuffer.wrap("hello".getBytes(StandardCharsets.UTF_8));
int bytesSent = channel.send(outgoing, targetAddress);

ByteBuffer incoming = ByteBuffer.allocate(1024);
SocketAddress from = channel.receive(incoming);
if (from != null) {
    incoming.flip();
    String message = StandardCharsets.UTF_8.decode(incoming).toString();
}
~~~

`send(ByteBuffer,target)` transmits the **remaining portion** from `position` to `limit`. After receiving, `ByteBuffer.position()` points past the written bytes, so you must `flip()` before decoding/reading. If the channel is in **non-blocking mode** and no packet is available, `receive` may return `null`; **do not `flip` or process a message when there is no sender**.

### Can the two views take turns receiving?

**Yes**, if you coordinate clearly. Example in Section 7:

1. An ordinary `DatagramSocket` sends a packet to the channel's endpoint; received via `channel.receive`.
2. The channel sends a packet back to the ordinary socket; received via `plain.receive`.
3. The ordinary socket sends another packet; received via **`channel.socket().receive`**.

All three steps are valid because **no two readers compete for a packet at the same time**. But these are **not three UDP ports**: the channel and socket view on the same endpoint share one receive queue.

## 6. Blocking/non-blocking rules when combining the two APIs

This is the most critical point when adding a `Selector` to a system that already uses `DatagramSocket`.

### When the channel is blocking

`DatagramChannel.open()` defaults to **blocking mode**. In this mode, `socketView.send(packet)` and `socketView.receive(packet)` are permitted to operate as blocking `DatagramSocket` operations. A call to `socketView.receive` can wait until a datagram arrives or the configured timeout expires.

### When the channel is non-blocking

~~~java
channel.configureBlocking(false);
~~~

With the `DatagramSocket` view **attached to that channel**, calling:

~~~java
socketView.receive(packet);
socketView.send(packet);
~~~

will throw **`IllegalBlockingModeException`** per the Javadoc. `DatagramSocket.receive` on the view does **not** automatically become a non-blocking operation returning `null`. For non-blocking I/O, call **`channel.receive(ByteBuffer)`** or use a `Selector`.

| Channel state | `socketView.receive(DatagramPacket)` | `channel.receive(ByteBuffer)` |
| --- | --- | --- |
| Blocking | Blocking; `setSoTimeout` can bound the socket receive duration | Blocking until a packet arrives (`setSoTimeout` does not control the channel call) |
| Non-blocking | **`IllegalBlockingModeException`** | Returns sender when a packet is available; returns **`null`** if no packet yet |

Similarly, `socketView.send` is invalid when the channel is non-blocking; `channel.send` is the API to use, which can report bytes sent or `0` when unable to send immediately in non-blocking mode.

**When to restore blocking mode?**

~~~java
channel.configureBlocking(true);
~~~

Only do so after **there are no remaining valid `Selector` registrations**. If the channel is still registered with a valid `SelectionKey`, attempting to re-enable blocking may throw `IllegalBlockingModeException`. In the program in Section 7, the key is `cancel`ed and the selector is processed to finish deregistration before re-enabling blocking.

## 7. Complete Java 17+ program: combining Socket, Channel, and Selector

Create a file **`DatagramInteropDemo.java`**. The program uses **IPv4 loopback**, ephemeral ports, and sequential send/receive ordering to avoid packet races; it sets `setSoTimeout` on both sockets when using blocking receive. The test covers `Selector`, `connect`, `disconnect`, `ByteBuffer`, non-blocking error handling, and `close` from both sides.

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.net.SocketAddress;
import java.net.SocketTimeoutException;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.IllegalBlockingModeException;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.charset.StandardCharsets;

public class DatagramInteropDemo {
    private static byte[] bytes(String s) {
        return s.getBytes(StandardCharsets.UTF_8);
    }

    private static String read(ByteBuffer b) {
        b.flip();
        return StandardCharsets.UTF_8.decode(b).toString();
    }

    private static void send(
            DatagramSocket s, String text, SocketAddress destination)
            throws Exception {
        byte[] payload = bytes(text);
        s.send(new DatagramPacket(
                payload, payload.length, destination));
    }

    private static String receive(DatagramSocket s) throws Exception {
        byte[] payload = new byte[128];
        DatagramPacket received =
                new DatagramPacket(payload, payload.length);
        s.receive(received);
        return new String(received.getData(), received.getOffset(),
                received.getLength(), StandardCharsets.UTF_8);
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");

        try (DatagramSocket plain =
                     new DatagramSocket(new InetSocketAddress(loopback, 0));
             DatagramChannel channel =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            plain.setSoTimeout(2000);
            channel.bind(new InetSocketAddress(loopback, 0));

            DatagramSocket view = channel.socket();
            view.setSoTimeout(2000);

            System.out.println("ordinaryHasNoChannel="
                    + (plain.getChannel() == null));
            System.out.println("viewReturnsSameChannel="
                    + (view.getChannel() == channel));
            System.out.println("sharedLocalPort="
                    + (view.getLocalPort() ==
                        ((InetSocketAddress) channel.getLocalAddress()).getPort()));
            System.out.println("initialBlocking=" + channel.isBlocking());

            send(plain, "socket-to-channel", view.getLocalSocketAddress());
            ByteBuffer channelInput = ByteBuffer.allocate(128);
            SocketAddress source = channel.receive(channelInput);
            System.out.println("fromPlain=" + read(channelInput));
            System.out.println("sourceMatchesPlain="
                    + source.equals(plain.getLocalSocketAddress()));

            channel.send(ByteBuffer.wrap(bytes("channel-to-socket")),
                    plain.getLocalSocketAddress());
            System.out.println("fromChannel=" + receive(plain));

            send(plain, "socket-adapter-receive",
                    view.getLocalSocketAddress());
            System.out.println("viaSocketView=" + receive(view));

            view.connect(plain.getLocalSocketAddress());
            System.out.println("connectedOnChannel="
                    + channel.isConnected());
            channel.write(ByteBuffer.wrap(bytes("connected-write")));
            System.out.println("connectedWrite=" + receive(plain));

            send(plain, "connected-read", view.getLocalSocketAddress());
            ByteBuffer connectedInput = ByteBuffer.allocate(128);
            int n = channel.read(connectedInput);
            System.out.println("connectedReadBytes=" + n);
            System.out.println("connectedRead=" + read(connectedInput));

            view.disconnect();
            System.out.println("disconnectedOnChannel="
                    + !channel.isConnected());

            view.setSoTimeout(100);
            try {
                receive(view);
                System.out.println("socketTimeout=UNEXPECTED");
            } catch (SocketTimeoutException expected) {
                System.out.println("socketTimeout=SocketTimeoutException");
            }

            channel.configureBlocking(false);
            try {
                receive(view);
                System.out.println("nonBlockingViewReceive=UNEXPECTED");
            } catch (IllegalBlockingModeException expected) {
                System.out.println(
                        "nonBlockingViewReceive=IllegalBlockingModeException");
            }

            try {
                send(view, "no-send", plain.getLocalSocketAddress());
                System.out.println("nonBlockingViewSend=UNEXPECTED");
            } catch (IllegalBlockingModeException expected) {
                System.out.println(
                        "nonBlockingViewSend=IllegalBlockingModeException");
            }

            System.out.println("nonBlockingEmpty="
                    + (channel.receive(ByteBuffer.allocate(32)) == null));

            try (Selector selector = Selector.open()) {
                SelectionKey key =
                        channel.register(selector, SelectionKey.OP_READ);
                send(plain, "selector-data", view.getLocalSocketAddress());

                int selected = selector.select(2000);
                System.out.println("selectorReadable="
                        + (selected > 0
                        && selector.selectedKeys().stream()
                                .anyMatch(k -> k.isReadable())));

                selector.selectedKeys().clear();
                ByteBuffer selectorBuffer = ByteBuffer.allocate(128);
                SocketAddress sender = channel.receive(selectorBuffer);
                System.out.println("selectorMessage=" + read(selectorBuffer));
                System.out.println("selectorSenderKnown=" + (sender != null));

                key.cancel();
                selector.selectNow();
            }

            channel.configureBlocking(true);
            System.out.println("restoredBlocking=" + channel.isBlocking());
            view.close();
            System.out.println("closeViewClosesChannel=" + !channel.isOpen());
        }

        try (DatagramChannel secondary = DatagramChannel.open()) {
            DatagramSocket secondaryView = secondary.socket();
            secondary.close();
            System.out.println("closeChannelClosesView="
                    + secondaryView.isClosed());
        }
    }
}
~~~

Compile and run in the directory containing the file:

~~~bash
javac --release 17 -encoding UTF-8 DatagramInteropDemo.java
java DatagramInteropDemo
~~~

**Verified stdout on a test machine with working IPv4 loopback:**

~~~text
ordinaryHasNoChannel=true
viewReturnsSameChannel=true
sharedLocalPort=true
initialBlocking=true
fromPlain=socket-to-channel
sourceMatchesPlain=true
fromChannel=channel-to-socket
viaSocketView=socket-adapter-receive
connectedOnChannel=true
connectedWrite=connected-write
connectedReadBytes=14
connectedRead=connected-read
disconnectedOnChannel=true
socketTimeout=SocketTimeoutException
nonBlockingViewReceive=IllegalBlockingModeException
nonBlockingViewSend=IllegalBlockingModeException
nonBlockingEmpty=true
selectorReadable=true
selectorMessage=selector-data
selectorSenderKnown=true
restoredBlocking=true
closeViewClosesChannel=true
closeChannelClosesView=true
~~~

**Reproducibility notes:** Ports are chosen automatically, so fixed port numbers are not printed. Packet-receiving steps depend on loopback networking and OS scheduling; in environments that forbid UDP or block it via firewall/container policy, the test may time out. The program demonstrates actual observed behavior; **there is no guarantee datagrams will always be delivered on every machine/environment**. The selector uses a 2-second timeout to avoid waiting indefinitely when no packet arrives.

## 8. Analyzing key parts of the program

### `channel.socket()` does not create a second UDP port

~~~java
DatagramSocket view = channel.socket();

boolean same = view.getChannel() == channel;
boolean samePort = view.getLocalPort() ==
        ((InetSocketAddress) channel.getLocalAddress()).getPort();
~~~

`same` and `samePort` are `true`. If you see an ordinary socket return `getChannel()==null`, that is **normal behavior**, not a Java 15 bug or missing NIO permissions. There is no official way to turn a previously created `new DatagramSocket(...)` into a shared `DatagramChannel` merely by calling a getter method.

### Sending via one API, receiving via the other

~~~java
send(plain, "socket-to-channel", view.getLocalSocketAddress());
SocketAddress source = channel.receive(channelInput);
~~~

`plain` is a **different** endpoint so it has its own address/port; `view` and `channel` are **two views of the same remaining endpoint**. The received source address matches `plain.getLocalSocketAddress()` in the loopback example, and `ByteBuffer.flip()` enables reading the exact payload.

Packet in the reverse direction:

~~~java
channel.send(
        ByteBuffer.wrap(bytes("channel-to-socket")),
        plain.getLocalSocketAddress());
String reply = receive(plain);
~~~

Received via `plain`, not `view`; this is a compact UDP client/server model within one process.

### The socket interface still works when the channel is blocking

~~~java
send(plain, "socket-adapter-receive",
        view.getLocalSocketAddress());
String message = receive(view);
~~~

`receive(view)` calls `view.receive(DatagramPacket)`. It succeeds because the channel is **blocking** and the packet arrived on the shared endpoint. There is no need to open a second `DatagramSocket` for the adapter.

### Changing connection state via one view is observed in the other

~~~java
view.connect(plain.getLocalSocketAddress());
System.out.println(channel.isConnected()); // true

channel.write(ByteBuffer.wrap(bytes("connected-write")));
// ... plain receives message ...
view.disconnect();
System.out.println(channel.isConnected()); // false
~~~

Since this is **one shared endpoint**, `connect/disconnect` on the socket view affects the channel. Do not call `connect` on one view while letting another thread arbitrarily `send` through the other view without clear ownership.

### Closing from either side affects the same resource

~~~java
view.close();
System.out.println(!channel.isOpen()); // true
~~~

And when closing the channel:

~~~java
channel.close();
System.out.println(view.isClosed()); // true
~~~

Use `try-with-resources` on a single **primary resource owner** (usually the channel) and do not assume two independent sockets must be closed. Closing one view makes the other **no longer usable**; subsequent I/O operations fail per the contract rather than automatically creating a new endpoint.

## 9. UDP `connect` is not a TCP connection

A statement like:

~~~java
channel.connect(remoteAddress);
~~~

does not perform a TCP handshake. For UDP, it establishes a **default peer and send/receive filter** on the endpoint. Its effects:

- `DatagramChannel.read(dst)` and `write(src)` require a connected channel because they **do not pass a target/source address as a parameter**.
- `DatagramChannel.receive(dst)` and `send(src,target)` **do not require being connected**. When connected, the channel filters the peer address per contract.
- `DatagramSocket.connect(remote)` on the socket view makes `channel.isConnected()` true.
- `DatagramChannel.connect(remote)` is likewise reflected in `socketView.isConnected()`.
- Pending datagrams queued before connect **may be discarded** per the Javadoc; do not rely on the old queue after changing peers.
- Being connected **does not guarantee the peer actually exists**, does not guarantee packet arrival, and provides no retransmission/acknowledgement.
- `PortUnreachableException` may occur in certain ICMP/OS situations, but **is not guaranteed**. Do not use it as an accurate liveness/health-check mechanism.

If reliability, retries, ordering, or delivery acknowledgement are needed, **that is the application protocol's responsibility** (or use a more suitable protocol), not UDP's `isConnected()` flag.

## 10. `DatagramPacket`, `ByteBuffer`, and receive size limits

On the socket side:

~~~java
byte[] data = new byte[256];
DatagramPacket packet = new DatagramPacket(data, data.length);
socket.receive(packet);

int actualBytes = packet.getLength();
~~~

If the actual datagram is longer than the packet's receive space, **the excess is truncated**, not "held to read the second half" on the next `receive`. When reusing a `DatagramPacket` across multiple receives, ensure **the packet's length matches the capacity needed**, because `receive` updates `length` to the size just received.

On the channel side:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(256);
SocketAddress source = channel.receive(buffer);
if (source != null) {
    buffer.flip();
    // Only buffer.remaining() received bytes are the datagram payload.
}
~~~

If `ByteBuffer.remaining()` is smaller than the datagram, **the remainder is silently discarded**. `ByteBuffer.position()` is updated after receiving, and `flip()` sets the limit to the number of bytes received for proper reading.

### Example verifying datagram truncation

Create a standalone file **DatagramBoundariesDemo.java**:

~~~java
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.NotYetConnectedException;
import java.nio.charset.StandardCharsets;

public class DatagramBoundariesDemo {
    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (DatagramChannel receiver =
                     DatagramChannel.open(StandardProtocolFamily.INET);
             DatagramSocket sender =
                     new DatagramSocket(new InetSocketAddress(loopback, 0))) {
            receiver.bind(new InetSocketAddress(loopback, 0));

            try {
                receiver.read(ByteBuffer.allocate(16));
                System.out.println("readBeforeConnect=UNEXPECTED");
            } catch (NotYetConnectedException expected) {
                System.out.println(
                        "readBeforeConnect=NotYetConnectedException");
            }

            byte[] full =
                    "abcdefgh".getBytes(StandardCharsets.UTF_8);
            sender.send(new DatagramPacket(
                    full, full.length, receiver.getLocalAddress()));

            ByteBuffer truncated = ByteBuffer.allocate(3);
            receiver.receive(truncated);
            System.out.println("shortBufferBytes=" + truncated.position());

            truncated.flip();
            System.out.println("shortBufferText="
                    + StandardCharsets.UTF_8.decode(truncated));

            receiver.configureBlocking(false);
            System.out.println("noSecondFragment="
                    + (receiver.receive(ByteBuffer.allocate(16)) == null));
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 DatagramBoundariesDemo.java
java DatagramBoundariesDemo
~~~

**Verified stdout:**

~~~text
readBeforeConnect=NotYetConnectedException
shortBufferBytes=3
shortBufferText=abc
noSecondFragment=true
~~~

The example sends **8 bytes** `abcdefgh` while the receive buffer has only **3 bytes**, so it receives `abc` and **there are no remaining 5 bytes left to receive**. In the experiment only one datagram was sent, so the subsequent non-blocking `receive` returns `null`.

**Do not draw the wrong conclusion:** `noSecondFragment=true` does not prove a UDP network never sends extra packets; it proves that in this specific test **the remainder of an already-received datagram does not become a second datagram**. On a real network, you must still handle new packets that can arrive at any time.

## 11. Socket view timeout does not control channel timeout

With the `DatagramSocket` view in blocking mode:

~~~java
view.setSoTimeout(1000);
DatagramPacket packet = new DatagramPacket(new byte[512], 512);

try {
    view.receive(packet);
} catch (SocketTimeoutException timeout) {
    // No datagram within the wait time; socket is still usable.
}
~~~

`setSoTimeout(1000)` tells `DatagramSocket.receive` to wait up to about 1,000 ms. `0` means wait indefinitely per the API. The timeout should be configured **before** the blocking receive call.

**Do not set `view.setSoTimeout(...)` and assume `channel.receive(ByteBuffer)` shares the same deadline**. The channel API has its own blocking/non-blocking behavior; if you need a timeout, you can use:

1. `channel.configureBlocking(false)`.
2. `channel.register(selector, SelectionKey.OP_READ)`.
3. `selector.select(timeoutMs)`.
4. When readable, `channel.receive(buffer)` and handle the returned `SocketAddress`.
5. Cancel registration / close the selector at end of lifecycle.

**Never call `view.receive` inside a selector loop** once the channel has switched to non-blocking: that call throws `IllegalBlockingModeException`.

### How does Selector work?

~~~java
channel.configureBlocking(false);

try (Selector selector = Selector.open()) {
    SelectionKey key =
            channel.register(selector, SelectionKey.OP_READ);

    int selected = selector.select(2000);
    if (selected > 0) {
        for (SelectionKey ready : selector.selectedKeys()) {
            if (ready.isValid() && ready.isReadable()) {
                ByteBuffer dst = ByteBuffer.allocate(2048);
                SocketAddress sender = channel.receive(dst);
                if (sender != null) {
                    dst.flip();
                    // Process one datagram, then get ready for subsequent packets.
                }
            }
        }
        selector.selectedKeys().clear();
    }

    key.cancel();
    selector.selectNow(); // Flush deregistration in the selector.
}
~~~

This is an **illustrative snippet inside a method**, without sending code; the program in Section 7 is the complete example with a sender. `select(2000)` does not guarantee a packet arrives; it returns `0` when no channel becomes ready before timeout.

**Be careful in the event loop:** After receiving one packet, more packets may still be queued. A handler commonly loops `channel.receive(buffer)` until it returns `null` when non-blocking, while imposing a **cap on packets per turn** so a high-traffic channel does not starve other channels. Do not have two handlers reading the same channel concurrently without a synchronization plan.

## 12. Configuring socket options on the shared endpoint

UDP options such as `SO_RCVBUF`, `SO_SNDBUF`, `SO_BROADCAST`, and `SO_REUSEADDR` can be configured with NIO:

~~~java
channel.setOption(
        java.net.StandardSocketOptions.SO_RCVBUF, 64 * 1024);
~~~

Or via the view:

~~~java
view.setReceiveBufferSize(64 * 1024);
~~~

Both APIs affect the **same underlying endpoint**. However, buffer size is an **OS-dependent hint/setting**; do not assert that reading it back always matches the exact requested value. For socket options, the OS may cap or adjust values.

**Guideline:** Clearly ensure configurations are applied **before binding** if an option requires that timing, such as `SO_REUSEADDR` on some systems. In modern code, prefer `channel.setOption` and `channel.supportedOptions` when managing NIO; in code already using `DatagramSocket`, `view.setOption` or standard setters can still be used where appropriate.

**Do not confuse the application receive buffer with the OS socket receive buffer:**

- `ByteBuffer.allocate(n)` or `DatagramPacket(new byte[n],n)`: **per-datagram capacity** at the application layer, determining whether truncation occurs.
- `SO_RCVBUF`: **OS-level UDP buffer**, which can affect burst tolerance, and does not replace having a `ByteBuffer` large enough to hold a datagram.

## 13. Error handling and intentional recovery

| Situation | Symptom | Resolution |
| --- | --- | --- |
| Ordinary `new DatagramSocket` then `getChannel()` | `null` | If NIO is needed, recreate the endpoint via `DatagramChannel.open()` |
| Using `socketView.send/receive` when channel is non-blocking | `IllegalBlockingModeException` | Use `channel.send/receive` or restore blocking after cancelling selector registration |
| Calling `channel.read/write` before connected | `NotYetConnectedException` | Use `send/receive` or `connect` first |
| Binding conflicting port/address disallowed by OS | `BindException` or `SocketException/IOException` | Choose an appropriate port/address; do not assume `SO_REUSEADDR` solves every OS case |
| No packet during blocking socket receive with timeout | `SocketTimeoutException` | Can retry per policy; socket remains usable |
| Channel non-blocking receive with no packet yet | `receive(...) == null` | Wait via `Selector` or loop logic; do not read `ByteBuffer` as a valid message |
| Receive buffer smaller than datagram | Payload truncated | Design sensible size bounds, framing/validation |
| Receiver or network unavailable | Possible packet loss, timeout, `PortUnreachableException` not guaranteed | Retry/ACK/application protocol or choose another transport |
| Socket view closed (`close`) | Channel is also closed | Create a new endpoint if continuing; do not reuse the old view |
| Channel closed (`close`) | Socket view is also closed | Stop using both, clean up selector/handlers |
| Blocked thread interrupted/closed | `ClosedByInterruptException`/`AsynchronousCloseException` or I/O error per API | Handle cancellation; do not assume channel remains open |

**Do not use `catch (Exception)` and silently ignore network errors**. Classify timeout/retryable, closed endpoint, invalid mode, bad address, overflow/format, and OS errors. With UDP, retries can produce duplicate packets and require idempotency/key management if the protocol demands it.

## 14. Concurrency: one endpoint, not two independent read paths

`DatagramChannel` supports multithreaded operations per the channel contract, but has **concurrency limits**: at most one thread reading at a time and one thread writing at a time. This **does not mean** arbitrary concurrent use of `channel.receive` and `socketView.receive` is safe for **packet distribution**.

Example of a flawed design:

~~~text
Thread A: channel.receive(byteBuffer)
Thread B: socketView.receive(datagramPacket)

Both read from the same UDP endpoint.
Packet 1 may be taken by A, Packet 2 may be taken by B.
No API rule guarantees Packet 1 goes to A.
~~~

If a protocol has two message types, **do not** use two independent readers on the two views hoping each reader gets its desired type. Choose **one receive owner**, then **parse/route** each datagram to appropriate queues/handlers. For a scalable non-blocking server, typically choose **one NIO receive loop** with `Selector` and processing queues.

**Senders also need coordination:** Two concurrent sending threads can each send a separate datagram, but business ordering is not guaranteed by UDP. Do not rely on "sequential `send` calls" as an arrival-order contract.

## 15. UDP still requires data validation and load limits

`DatagramSocket`/`DatagramChannel` are transport APIs; they **do not automatically encrypt or authenticate packets**. In an application receiving UDP from an untrusted network:

- Bound datagram size per protocol; use buffers large enough for the application's maximum payload.
- Validate packet length, message header/version, field lengths, charset, and encoding before processing.
- Do not immediately trust `sender SocketAddress` as proof of identity: address/port may not prove an authenticated principal.
- When integrity/authentication is needed, use an appropriate security protocol (such as DTLS in architectures with supported implementations) instead of treating connected UDP as secure.
- Prevent replay, rate-limit, and guard against resource exhaustion at the application layer.
- Do not store sensitive information in unencrypted UDP messages; distinguish local-loopback demos from real network environments.
- Do not try to read the remainder of a truncated datagram: that packet has already been consumed and cannot be recovered by a second receive.
- Design ACK/retry/idempotency if specific delivery semantics are needed; avoid infinite retries that amplify load.

**This lesson does not endorse internal APIs or techniques to swap out legacy socket implementations.** JEP 373 is a JDK 15 improvement milestone; it does not eliminate the need to ensure application correctness when running on a modern JVM.

## 16. When to choose which API?

| Scenario | Suitable choice |
| --- | --- |
| Small UDP client, simple packet-handling code | `DatagramSocket` + `DatagramPacket` |
| Same endpoint while reusing existing packet send/receive code | `DatagramChannel.open()` then `channel.socket()` in blocking mode |
| Server handling many UDP endpoints in one event loop | Non-blocking `DatagramChannel` + `Selector` |
| Sending/receiving `ByteBuffer`, easy integration with NIO pipeline | `DatagramChannel` |
| Wanting `setSoTimeout` for packet-style blocking receive | `DatagramSocket`/socket view when channel is blocking |
| Wanting non-blocking deadlines for a channel | `Selector.select(timeout)` + state machine |
| Switching between channel and socket view by phase | Only when clearly managing `configureBlocking`, selector registration, and ownership |
| Already have an ordinary `DatagramSocket` and want to auto-obtain a channel | **No direct conversion**; redesign endpoint creation |
| Wanting guaranteed packet delivery/ordering | UDP APIs are insufficient; design a protocol or choose an appropriate guaranteed transport |

**More APIs on the same endpoint is not always better.** If you only need NIO, using `DatagramChannel` directly is usually simpler than creating a socket view and switching back to the channel. The socket view is especially useful when **integrating with a library that expects a `DatagramSocket`** while the endpoint is created and managed at the NIO layer.

## 17. Common misconceptions to avoid

1. **"`new DatagramSocket().getChannel()` always has a channel starting in Java 15."** False: the getter can still return `null`, even after JEP 373.
2. **"`channel.socket()` opens an extra UDP port."** False: it returns a view of the **same endpoint**.
3. **"`DatagramSocket` was removed/deprecated because JEP 373 says legacy."** False: JEP 373 improved the **implementation**; the DatagramSocket API remains supported.
4. **"You can call `socket.receive` on the view after `configureBlocking(false)`."** False: `IllegalBlockingModeException`.
5. **"Non-blocking `socket.send` will send a partial packet."** False: calling the socket API on a non-blocking channel is a mode error; use the channel API.
6. **"`channel.receive` always waits until a packet arrives."** False: in non-blocking mode it can return `null`.
7. **"`setSoTimeout` bounds `channel.receive`."** False: it applies to `DatagramSocket.receive`.
8. **"`channel.read` works before `connect`."** False: requires connected state, otherwise throws `NotYetConnectedException`.
9. **"`UDP connect` performs a handshake and guarantees delivery."** False: connect selects/filters a peer; UDP remains unreliable.
10. **"A completed `send` means the other side received it."** False: the result only indicates the local send operation; it does not confirm delivery.
11. **"`DatagramPacket` can read the whole buffer, ignoring `getLength`."** False: only bytes from offset to length are valid payload.
12. **"If the receive buffer is small, the next `receive` gets the rest of the packet."** False: excess datagram bytes are truncated.
13. **"After receiving into `ByteBuffer`, read immediately without `flip`."** False: you must switch from write mode to read mode.
14. **"`ByteBuffer` after `send` stays at its original position."** Do not assume so; the channel consumes `remaining` bytes and updates position accordingly.
15. **"`channel.register(selector, OP_READ)` while channel is blocking."** False: must switch to non-blocking before registering.
16. **"Re-enabling blocking while a valid selector key still exists."** Can throw `IllegalBlockingModeException`; cancel registration first.
17. **"`view.close()` does not affect the channel."** False: the channel is closed too.
18. **"`channel.close()` does not affect the socket view."** False: the view also reports closed.
19. **"Two readers on the same endpoint will each get their own message type."** False: packets are consumed by whichever reader grabs them first; route at the application layer.
20. **"`PortUnreachableException` is guaranteed to be thrown if the peer is not running."** False: depends on ICMP/OS, no guarantee.
21. **"No need to handle datagram sizing or input trust."** False: UDP packets can be lost, truncated, spoofed, or contain invalid payloads.
22. **"Using the channel adapter upgrades UDP to reliable."** False: these are just **two Java interfaces for the same UDP transport**.

## 18. Practice exercises and pass criteria

**Exercise 1 — Two views.** Open a `DatagramChannel`, get `channel.socket()`, and compare `getChannel()`. **Pass** when results show the same channel and matching local ports.

**Exercise 2 — Ordinary socket.** Create `new DatagramSocket(0)`, call `getChannel()`. **Pass** when recognizing it returns `null` and explaining why an existing arbitrary socket cannot be turned into a channel.

**Exercise 3 — Socket → Channel.** Use an ordinary socket to send to the channel; receive via `ByteBuffer`. **Pass** when reading exact bytes with `flip` and identifying the sender's `SocketAddress`.

**Exercise 4 — Channel → Socket.** Send a `ByteBuffer` via `channel.send` to an ordinary socket. **Pass** when using `DatagramPacket.getOffset/getLength` to decode accurately without treating excess buffer as payload.

**Exercise 5 — Adapter receive.** Send a third packet to the same channel endpoint and receive via `channel.socket().receive`. **Pass** when demonstrating the channel and adapter share one port and do not compete simultaneously.

**Exercise 6 — Connect.** Connect via `socketView.connect(peer)`, check `channel.isConnected()`, use `channel.write/read`, then disconnect. **Pass** when recognizing UDP connect has no TCP handshake.

**Exercise 7 — Blocking restriction.** Switch the channel to `configureBlocking(false)` and call `socketView.send/receive`. **Pass** when both throw `IllegalBlockingModeException`, then use the channel API properly.

**Exercise 8 — Selector.** Register the non-blocking channel with `SelectionKey.OP_READ` and `select(timeout)`. **Pass** when observing readiness, calling `channel.receive`, and handling `null` properly.

**Exercise 9 — Restoring blocking.** Cancel the selector key / close the selector before calling `configureBlocking(true)`. **Pass** when no `IllegalBlockingModeException` occurs from an active registration.

**Exercise 10 — Timeout.** Configure `view.setSoTimeout(100)` while blocking and wait with no packets arriving. **Pass** when catching `SocketTimeoutException` and understanding the endpoint is not closed just due to timeout.

**Exercise 11 — Buffer too small.** Send the string `abcdefgh` (8 bytes) but receive with a 3-byte buffer. **Pass** when getting `abc` and not treating the remaining 5 bytes as a second datagram.

**Exercise 12 — Closing a view.** Close `socketView` and check `channel.isOpen()`; try the reverse. **Pass** when understanding the shared underlying resource and releasing via a single owner.

**Exercise 13 — Unreliable packet transmission.** Design a version/length header, UTF-8 validation, payload caps, and retry/idempotency. **Pass** when explicitly stating UDP does not guarantee delivery, ordering, or authenticity.

**Exercise 14 — Concurrency.** Describe an event loop reading packets and routing to handlers instead of thread A reading the channel and thread B reading the socket view. **Pass** when explaining why two readers do not guarantee intended distribution.

## 19. Applicable official documentation

- [JEP 373 — Reimplement the Legacy DatagramSocket API (JDK 15)](https://openjdk.org/jeps/373): internal JDK 15 implementation change, not a mechanism to turn arbitrary `DatagramSocket`s into channels.
- [Oracle Java SE 25 — DatagramSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html): `getChannel()`, `send`, `receive`, `setSoTimeout`, `connect`/`disconnect`, `close`, and `IllegalBlockingModeException`.
- [Oracle Java SE 25 — DatagramChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html): `open`, `socket()`, `bind`, `send/receive`, `read/write`, non-blocking, buffer truncation, connected peer.
- [Oracle Java SE 25 — DatagramPacket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramPacket.html): packet structure, `getOffset()`, `getLength()`, and reading a single datagram.
- [Oracle Java SE 25 — Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html) and [SelectionKey](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SelectionKey.html): non-blocking I/O, `OP_READ`, readiness selection, and cancelling registrations.
- [Oracle Java SE 25 — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `limit`, `remaining`, and `flip`.
- [Oracle Java SE 25 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/StandardSocketOptions.html): `SO_RCVBUF`/`SO_SNDBUF`/`SO_REUSEADDR`/`SO_BROADCAST`.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): UDP's foundation of independent datagrams; does not provide TCP-like reliability.

**Remember:** To combine `DatagramSocket` with `DatagramChannel` on the **same endpoint**, **open the channel first and call `channel.socket()`**. Ordinary `DatagramSocket`s do not automatically have a channel; **`getChannel() == null` is normal**. The socket view can only use `send/receive` when the channel is **blocking**; for `Selector`/non-blocking you must use the channel API. Both views share bind/connect/close and the receive queue, so manage a single I/O owner, control `ByteBuffer`/packet lengths, timeouts, read contention, and the inherent limitations of UDP.