# NetworkChannel and SocketOption Configuration — Modern Java NIO

## 1. Why Is NetworkChannel Needed?

When building TCP/UDP applications, you must choose a local address and port, set socket buffer sizes, enable or disable TCP keepalive, decide whether to use TCP_NODELAY, or configure a multicast interface. These properties differ across a **TCP listener**, a **TCP connection**, and a **UDP socket**.

Java NIO defines the `java.nio.channels.NetworkChannel` interface for these common operations:

- `bind(SocketAddress)`: binds the socket to a local address.
- `getLocalAddress()`: gets the currently bound local address.
- `setOption(SocketOption<T>, T)`: sets a socket configuration option.
- `getOption(SocketOption<T>)`: reads a socket configuration option.
- `supportedOptions()`: queries which options a **specific channel** supports.
- `close()` and `isOpen()`: from the `Channel` superinterface.

Illustrative example inside a method that handles `IOException`:

~~~java
try (DatagramChannel udp =
             DatagramChannel.open(StandardProtocolFamily.INET)) {
    NetworkChannel channel = udp;

    channel.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    channel.setOption(StandardSocketOptions.SO_RCVBUF, 16384);

    channel.bind(new InetSocketAddress(
            InetAddress.getLoopbackAddress(), 0));

    int actualBufferSize =
            channel.getOption(StandardSocketOptions.SO_RCVBUF);
}
~~~

You need to import `java.net.*` and `java.nio.channels.*`. The code uses **IPv4 UDP on loopback** and does not send datagrams onto the Internet. This is a snippet inside a method, **not** a standalone runnable class.

**Important:** `NetworkChannel` **does not define `read`, `write`, `send`, `receive`, or `accept`**. Data-transfer operations belong to the implementing classes. This interface unifies **socket configuration**, without erasing the differences between TCP and UDP.

### Learning Objectives

1. Understand the relationship between `NetworkChannel`, `SocketOption`, and the types of socket channels.
2. Use `bind` and `getLocalAddress`, and distinguish loopback from wildcard.
3. Understand that `SocketOption<T>` provides compile-time type safety.
4. Know common `StandardSocketOptions` and their corresponding value types.
5. Do not set `TCP_NODELAY` on a server listener, or set multicast options on a TCP connection.
6. Check `supportedOptions()` to write more portable programs.
7. Understand that `SO_RCVBUF`/`SO_SNDBUF` are hints and the value read back may differ from the request.
8. Configure `SO_REUSEADDR`, `SO_REUSEPORT`, and know OS limitations.
9. Configure `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`.
10. Distinguish multicast from UDP broadcast.
11. Handle errors for unsupported options, invalid values, and closed channels.
12. Test with `ServerSocketChannel`, `SocketChannel`, `DatagramChannel`, and the asynchronous channels.
13. Do not use deprecated/legacy APIs in place of the current approach.

**Versions:** `NetworkChannel` and `SocketOption<T>` have existed since **Java 7** and remain supported. This lesson prioritizes **Java 17+**, and current documentation is cross-referenced against **Oracle Java SE 26**. The ten complete Java programs in this lesson were compiled with `javac -encoding UTF-8 --release 17` and run on JDK 17; one generic type-error example is intentionally rejected by `javac`.

## 2. Classes Implementing NetworkChannel

~~~text
Channel
  └── NetworkChannel
       ├── ServerSocketChannel             (TCP listener)
       ├── SocketChannel                   (TCP connection)
       ├── AsynchronousServerSocketChannel (asynchronous listener)
       ├── AsynchronousSocketChannel       (asynchronous connection)
       └── MulticastChannel
            └── DatagramChannel           (UDP)
~~~

The diagram shows only the relationships relevant to this topic, not the entire Java inheritance tree.

| Channel Type | Network Role | Notable Options |
| --- | --- | --- |
| `ServerSocketChannel` | TCP listener accepting connections | `SO_RCVBUF`, `SO_REUSEADDR` |
| `SocketChannel` | TCP client/accepted connection | `SO_RCVBUF`, `SO_SNDBUF`, `SO_KEEPALIVE`, `TCP_NODELAY`, `SO_REUSEADDR`, `SO_LINGER` |
| `AsynchronousServerSocketChannel` | Asynchronous TCP listener | `SO_RCVBUF`, `SO_REUSEADDR` |
| `AsynchronousSocketChannel` | Asynchronous TCP connection | `SO_RCVBUF`, `SO_SNDBUF`, `SO_KEEPALIVE`, `TCP_NODELAY`, `SO_REUSEADDR` |
| `DatagramChannel` | UDP/unicast/broadcast/multicast | `SO_RCVBUF`, `SO_SNDBUF`, `SO_REUSEADDR`, `SO_BROADCAST`, `IP_TOS`, `IP_MULTICAST_*` |

This list shows **the standard options on IP sockets according to the Javadoc**. Extended options or `SO_REUSEPORT` may appear **depending on the OS/provider**. Do not hardcode the number of options, and do not assume UNIX-domain sockets share the same options as IPv4/IPv6.

`MulticastChannel extends NetworkChannel`; `DatagramChannel implements MulticastChannel`. Multicast is an **IP datagram** group mechanism, not an add-on mode for a TCP listener.

Sources: [NetworkChannel Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/NetworkChannel.html), [DatagramChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html), [MulticastChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/MulticastChannel.html).

## 3. What Is SocketOption<T>?

`java.net.SocketOption<T>` represents an option that has a **name** and a **data type**:

~~~java
SocketOption<Boolean> reuse =
        StandardSocketOptions.SO_REUSEADDR;

SocketOption<Integer> receiveBytes =
        StandardSocketOptions.SO_RCVBUF;

SocketOption<NetworkInterface> outgoingIf =
        StandardSocketOptions.IP_MULTICAST_IF;
~~~

This is an illustrative snippet inside a method that has imported `java.net.*`.

| Option | Type T | Meaning |
| --- | --- | --- |
| `SO_REUSEADDR` | `Boolean` | OS-dependent address reuse |
| `SO_REUSEPORT` | `Boolean` | Port reuse if supported |
| `SO_RCVBUF` | `Integer` | Requested receive buffer size in bytes |
| `SO_SNDBUF` | `Integer` | Requested send buffer size in bytes |
| `SO_KEEPALIVE` | `Boolean` | Enables TCP keepalive probes |
| `TCP_NODELAY` | `Boolean` | Disables Nagle when true |
| `SO_LINGER` | `Integer` | Linger on TCP socket close, channel-dependent |
| `SO_BROADCAST` | `Boolean` | Allows UDP broadcast |
| `IP_TOS` | `Integer` | IP traffic class/Type of Service |
| `IP_MULTICAST_IF` | `NetworkInterface` | Interface used to send multicast |
| `IP_MULTICAST_TTL` | `Integer` | TTL/hop limit 0..255 |
| `IP_MULTICAST_LOOP` | `Boolean` | Local multicast loopback |

The fact that an option exists in `StandardSocketOptions` **does not** mean every channel accepts it. Having a value of the **right generic type** also **does not** mean it lies within the valid range.

### 3.1. Example 1 — Inspecting Option Name and Type

Create `OptionMetadataDemo.java`:

~~~java
import java.net.*;

public class OptionMetadataDemo {
    public static void main(String[] args) {
        SocketOption<Boolean> flag =
                StandardSocketOptions.SO_REUSEADDR;
        SocketOption<Integer> size =
                StandardSocketOptions.SO_RCVBUF;
        SocketOption<NetworkInterface> iface =
                StandardSocketOptions.IP_MULTICAST_IF;

        System.out.println("flagName=" + flag.name());
        System.out.println("flagType=" + flag.type().getSimpleName());
        System.out.println("sizeName=" + size.name());
        System.out.println("sizeType=" + size.type().getSimpleName());
        System.out.println("ifaceType=" + iface.type().getSimpleName());
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 OptionMetadataDemo.java
java OptionMetadataDemo
~~~

Stdout:

~~~text
flagName=SO_REUSEADDR
flagType=Boolean
sizeName=SO_RCVBUF
sizeType=Integer
ifaceType=NetworkInterface
~~~

`name()` and `type()` describe the option itself; these methods **do not** hold the state of any socket. State is read via `channel.getOption(option)` on a **specific channel**.

### 3.2. The Compiler Prevents Passing the Wrong Type

The following code **intentionally does not compile**:

~~~java
// Intentionally wrong: SO_RCVBUF requires Integer, not Boolean.
datagram.setOption(StandardSocketOptions.SO_RCVBUF, true);
~~~

With `datagram` of type `DatagramChannel`, Java 17 `javac` rejects the call because `SocketOption<Integer>` does not match `Boolean`. A compiler test confirmed this.

Correct way:

~~~java
datagram.setOption(StandardSocketOptions.SO_RCVBUF, 8192);
datagram.setOption(StandardSocketOptions.SO_REUSEADDR, true);
~~~

These snippets are **illustrative code inside a method**, not standalone runnable classes. Generic types protect you from **type mismatches**, while value ranges, OS support, and channel state still must be checked at runtime.

## 4. bind and getLocalAddress: Local Address Is Not Remote Address

`NetworkChannel.bind(SocketAddress)` associates the socket with a local address. `getLocalAddress()` returns the address to which the socket is bound, or `null` if not yet bound.

~~~java
channel.bind(new InetSocketAddress(
        InetAddress.getLoopbackAddress(), 0));
~~~

- `InetAddress.getLoopbackAddress()`: address for **local loopback**.
- Port `0`: asks the OS to choose a **free ephemeral port**; you must read the assigned port back via `getLocalAddress()`.
- `bind(null)` or binding a wildcard: can create a socket listening on **multiple network interfaces** depending on the channel type, which is **not the same** as loopback.
- Calling `bind` again on an already-bound channel typically throws `AlreadyBoundException`.
- Closing the channel means the address binding no longer belongs to an open listener/socket.

**Do not confuse bind with connect:** A TCP client's `SocketChannel.connect(remote)` establishes a connection to a peer, whereas `bind(local)` selects the local source address. UDP `DatagramChannel.send(buffer,target)` does not necessarily require connecting beforehand.

### 4.1. Setting Options Before/After Bind

`SO_REUSEADDR` usually needs to be set **before binding**, especially when multiple multicast receivers share a port or on server restart. For `SO_RCVBUF`, the documentation notes that requesting a larger size (and the TCP receive window) may depend on timing relative to connect/bind.

Do not apply a blanket rule such as "every option can only be set before bind" or "every option can be changed after bind." Read the Javadoc for both the **option** and the **channel type**.

## 5. Example 2 — Configuring UDP via NetworkChannel and Binding Loopback

Create `UdpNetworkChannelDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;

public class UdpNetworkChannelDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel datagram =
                DatagramChannel.open(StandardProtocolFamily.INET)) {
            NetworkChannel net = datagram;

            System.out.println("beforeBind=" +
                    (net.getLocalAddress() == null));

            System.out.println("supportsReuse=" +
                    net.supportedOptions().contains(
                            StandardSocketOptions.SO_REUSEADDR));

            net.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            net.setOption(StandardSocketOptions.SO_RCVBUF, 16384);

            net.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));

            InetSocketAddress local =
                    (InetSocketAddress) net.getLocalAddress();

            System.out.println("boundLoopback=" +
                    local.getAddress().isLoopbackAddress());
            System.out.println("assignedPort=" +
                    (local.getPort() > 0));
            System.out.println("reuseEnabled=" +
                    net.getOption(StandardSocketOptions.SO_REUSEADDR));
            System.out.println("receiveBufferPositive=" +
                    (net.getOption(StandardSocketOptions.SO_RCVBUF) > 0));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 UdpNetworkChannelDemo.java
java UdpNetworkChannelDemo
~~~

Verified stdout on JDK 17:

~~~text
beforeBind=true
supportsReuse=true
boundLoopback=true
assignedPort=true
reuseEnabled=true
receiveBufferPositive=true
~~~

**Analysis:**

1. `DatagramChannel.open(INET)` creates an unbound UDP/IPv4 channel.
2. Assigns it to a `NetworkChannel net` variable to demonstrate using the common API.
3. Checks support and enables `SO_REUSEADDR` before binding.
4. Requests `SO_RCVBUF=16384`; the OS may choose a different size.
5. Binds to loopback/dynamic port and retrieves the actual `InetSocketAddress`.
6. Reads back the reuse flag and verifies the receive buffer has a positive value.
7. Try-with-resources closes the channel; no public service is opened and no datagram is sent onto the Internet.

**Key takeaway:** Calling `setOption` is a **socket configuration**, not a command to send a UDP packet.

## 6. Comparing Options of a TCP Listener and a TCP Connection

A TCP server involves two channel types:

~~~text
ServerSocketChannel        (listener; bind and accept)
        |
        +-- accept()
                 |
                 v
          SocketChannel   (accepted TCP connection)

SocketChannel client      (client-side TCP connection)
        |
        +-- connect(serverAddress)
~~~

- On the listener, `SO_REUSEADDR`/`SO_RCVBUF` are typically useful.
- On each connection, `TCP_NODELAY`/`SO_KEEPALIVE`/`SO_SNDBUF` and other TCP options have their own meaning.
- Setting an option on a client `SocketChannel` **does not mean** the server-side accepted `SocketChannel` has the same option value.
- `TCP_NODELAY=true` **disables Nagle's algorithm**; it does not eliminate all buffering and does not make TCP preserve message boundaries.
- `SO_KEEPALIVE=true` enables the OS's TCP probe mechanism; it is **not** an application heartbeat, TLS, or authentication.

## 7. Example 3 — TCP Listener, Client, and Accepted Connection

Create `TcpChannelOptionsDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;

public class TcpChannelOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (ServerSocketChannel server = ServerSocketChannel.open();
             SocketChannel client = SocketChannel.open()) {

            NetworkChannel listener = server;
            listener.setOption(StandardSocketOptions.SO_REUSEADDR, true);

            server.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));

            client.setOption(StandardSocketOptions.TCP_NODELAY, true);
            client.setOption(StandardSocketOptions.SO_KEEPALIVE, true);
            client.connect(server.getLocalAddress());

            try (SocketChannel accepted = server.accept()) {
                accepted.setOption(StandardSocketOptions.TCP_NODELAY, true);

                System.out.println("serverReuse=" +
                        listener.getOption(
                                StandardSocketOptions.SO_REUSEADDR));
                System.out.println("serverSupportsNodelay=" +
                        listener.supportedOptions().contains(
                                StandardSocketOptions.TCP_NODELAY));
                System.out.println("clientNodelay=" +
                        client.getOption(StandardSocketOptions.TCP_NODELAY));
                System.out.println("clientKeepalive=" +
                        client.getOption(StandardSocketOptions.SO_KEEPALIVE));
                System.out.println("acceptedNodelay=" +
                        accepted.getOption(StandardSocketOptions.TCP_NODELAY));
                System.out.println("clientConnected=" + client.isConnected());
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 TcpChannelOptionsDemo.java
java TcpChannelOptionsDemo
~~~

Stdout:

~~~text
serverReuse=true
serverSupportsNodelay=false
clientNodelay=true
clientKeepalive=true
acceptedNodelay=true
clientConnected=true
~~~

`ServerSocketChannel` listens rather than transmitting a session's TCP bytes, so `TCP_NODELAY` is not in the listener's standard option set. A connected `SocketChannel` is where `TCP_NODELAY` is configured. Setting the option separately on the accepted channel demonstrates that **the two ends of a connection are configured independently**.

**Security:** The listener only binds to loopback on an OS-assigned port; socket options do not provide TLS. Do not expose to the Internet without a firewall, authentication, and proper protocol framing.

## 8. supportedOptions Before setOption

`NetworkChannel.supportedOptions()` returns a `Set<SocketOption<?>>`. Options present in this set are advertised as supported by the channel/provider; however, the value you request may still be invalid or rejected by the OS for another reason.

Recommended workflow:

~~~text
1. Choose the right channel and protocol family
2. Check supportedOptions().contains(option)
3. Validate the value: type, numeric range, interface, policy
4. Choose timing: before/after bind/connect
5. Call setOption(option, value)
6. Call getOption(option) to inspect the effective value
7. Measure behavior on the target OS/runtime
~~~

Do not assume `supportedOptions().size()` is fixed across Windows, Linux, macOS, or providers. Do not turn a performance-only option into a hard dependency if your application has a reasonable fallback; conversely, if an option is **mandatory** for business requirements, fail fast when it is unavailable.

### 8.1. Exceptions to Handle

| Situation | Error Type |
| --- | --- |
| Channel does not support the option | `UnsupportedOperationException` |
| Option value out of range | `IllegalArgumentException` |
| Channel is closed | `ClosedChannelException` |
| Passing `null` option name | `NullPointerException` |
| OS/socket error | `IOException` or subclass |
| Re-binding an already bound channel | `AlreadyBoundException` |
| Binding an incompatible address type | `UnsupportedAddressTypeException` or provider-specific error |

Do not swallow these errors with `catch(Exception ignored)`. Log the cause so you can distinguish "missing option," "invalid config," and "network environment failure."

## 9. Example 4 — Unsupported Option, Negative Buffer, and Null

Create `UnsupportedOptionDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;

public class UnsupportedOptionDemo {
    public static void main(String[] args) throws Exception {
        try (ServerSocketChannel server = ServerSocketChannel.open();
             DatagramChannel udp =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {

            boolean serverNoNodelay =
                    !server.supportedOptions().contains(
                            StandardSocketOptions.TCP_NODELAY);

            boolean unsupportedRejected = false;
            try {
                server.setOption(StandardSocketOptions.TCP_NODELAY, true);
            } catch (UnsupportedOperationException e) {
                unsupportedRejected = true;
            }

            boolean invalidBufferRejected = false;
            try {
                udp.setOption(StandardSocketOptions.SO_RCVBUF, -1);
            } catch (IllegalArgumentException e) {
                invalidBufferRejected = true;
            }

            boolean nullOptionRejected = false;
            try {
                udp.getOption(null);
            } catch (NullPointerException e) {
                nullOptionRejected = true;
            }

            System.out.println("serverNoNodelay=" + serverNoNodelay);
            System.out.println("unsupportedRejected=" + unsupportedRejected);
            System.out.println("negativeBufferRejected=" +
                    invalidBufferRejected);
            System.out.println("nullOptionRejected=" +
                    nullOptionRejected);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 UnsupportedOptionDemo.java
java UnsupportedOptionDemo
~~~

Stdout:

~~~text
serverNoNodelay=true
unsupportedRejected=true
negativeBufferRejected=true
nullOptionRejected=true
~~~

On the tested provider, the errors occur at the time of the method call. An option typed as `Integer` still rejects negative values; generic typing does not replace value validation. In production, avoid using exceptions as a routine way to discover options; check `supportedOptions()` first instead.

## 10. Three Multicast Options to Distinguish

For a `DatagramChannel` with an appropriate protocol family:

| Option | Data Type | Meaning |
| --- | --- | --- |
| `IP_MULTICAST_IF` | `NetworkInterface` | Network interface used to **send** multicast |
| `IP_MULTICAST_TTL` | `Integer` | TTL/hop limit from 0 to 255 |
| `IP_MULTICAST_LOOP` | `Boolean` | Enables/disables loopback of multicast packets on the local host |

Meanwhile, `SO_BROADCAST` is for **IPv4 UDP broadcast**, not a multicast membership.

### 10.1. TTL Is a Hop Limit, Not Seconds

For IPv4 multicast, TTL affects the number of hops a datagram can traverse; for IPv6, it is the hop limit. `IP_MULTICAST_TTL=1` **is not a 1-second timeout**. `TTL=0` does not send the datagram out onto the network but may deliver locally. TTL does not replace firewalls, authentication, or data control.

### 10.2. IP_MULTICAST_LOOP Has Direct Semantics

~~~java
udp.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
~~~

`true` means **enable** loopback as defined by `StandardSocketOptions`. This is a hint to the network stack; it does not guarantee that every OS/interface delivers multicast back to the socket identically. Do not use the inverted semantics of the old `MulticastSocket.setLoopbackMode(boolean disable)` method (**deprecated since Java 14**) in new code.

### 10.3. NetworkInterface for Multicast

Before joining a group, select an interface that actually exists, is UP, and supports multicast. In the illustrative snippet below, `interfaceName` and `port` are already-declared configuration variables:

~~~java
NetworkInterface ni = NetworkInterface.getByName(interfaceName);

if (ni == null || !ni.isUp() || !ni.supportsMulticast()) {
    throw new IllegalStateException("Unavailable multicast interface");
}

try (DatagramChannel dc =
             DatagramChannel.open(StandardProtocolFamily.INET)) {
    dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    dc.bind(new InetSocketAddress(port));
    dc.setOption(StandardSocketOptions.IP_MULTICAST_IF, ni);
    dc.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
    dc.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);

    InetAddress group = InetAddress.getByName("239.255.0.1");
    MembershipKey membership = dc.join(group, ni);
    try {
        // Receive/decode datagrams according to the application protocol.
    } finally {
        membership.drop();
    }
}
~~~

This is an **illustrative snippet, not a standalone runnable class**; import `java.net.*` and `java.nio.channels.*` and handle `IOException`. Do not hardcode an interface name like `eth0` because machines have different NICs.

According to the `MulticastChannel` Javadoc:

- Choose `StandardProtocolFamily.INET`/`INET6` matching the group address.
- For a **multicast receiver**, typically bind to a **wildcard address**, because binding to a specific interface address may not receive multicast on some OSes.
- Enable `SO_REUSEADDR` **before binding** if multiple members receive on the same address/port.
- `MembershipKey.drop()` leaves the group; closing the channel also invalidates memberships.
- Routing, firewall rules, and multicast support from the VM/container/VPN/network may be required.
- Do not infer that TTL/loopback are security mechanisms; they only control scope/looping.

To avoid depending on a real multicast network, the next standalone runnable Java example **only tests setting/getting options**, without joining or sending multicast onto an external network.

## 11. Example 5 — Multicast TTL, Loopback, and Broadcast Options

Create `MulticastOptionsDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;

public class MulticastOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel udp =
                DatagramChannel.open(StandardProtocolFamily.INET)) {

            udp.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
            udp.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
            udp.setOption(StandardSocketOptions.SO_BROADCAST, false);

            System.out.println("supportsMulticastIF=" +
                    udp.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_IF));
            System.out.println("multicastTTL=" +
                    udp.getOption(StandardSocketOptions.IP_MULTICAST_TTL));
            System.out.println("multicastLoop=" +
                    udp.getOption(StandardSocketOptions.IP_MULTICAST_LOOP));
            System.out.println("broadcastEnabled=" +
                    udp.getOption(StandardSocketOptions.SO_BROADCAST));
            System.out.println("isBound=" +
                    (udp.getLocalAddress() != null));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MulticastOptionsDemo.java
java MulticastOptionsDemo
~~~

Stdout:

~~~text
supportsMulticastIF=true
multicastTTL=1
multicastLoop=true
broadcastEnabled=false
isBound=false
~~~

Calling `setOption` does not automatically create a multicast membership, no datagram is sent/received, and the channel remains unbound in this fixture. `SO_BROADCAST=false` also does not mean multicast is disabled: broadcast and multicast have different semantics.

## 12. Using UDP Loopback to Verify Socket Operation

UDP consists of **datagrams**, not a TCP byte stream. A call to `DatagramChannel.send(buffer,target)` sends one datagram to the destination address; `receive(buffer)` returns the sender's address or `null` if the channel is in nonblocking mode and no datagram is available.

UDP does not guarantee that packets are delivered, ordered, or never lost. A receive buffer that is too small can truncate the payload. `SO_RCVBUF` can help under burst traffic, but it does not turn UDP into a reliable transport.

## 13. Example 6 — Local UDP Send and Receive with SO_RCVBUF

Create `UdpLoopbackDemo.java`:

~~~java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.util.concurrent.*;

public class UdpLoopbackDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel receive =
                DatagramChannel.open(StandardProtocolFamily.INET);
             DatagramChannel send =
                DatagramChannel.open(StandardProtocolFamily.INET)) {

            receive.setOption(StandardSocketOptions.SO_RCVBUF, 8192);
            receive.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            send.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));

            receive.configureBlocking(false);

            ByteBuffer payload = ByteBuffer.wrap(
                    "UDP".getBytes(StandardCharsets.US_ASCII));
            int written = send.send(payload, receive.getLocalAddress());

            ByteBuffer buf = ByteBuffer.allocate(16);
            SocketAddress source = null;
            long deadline =
                    System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

            while (source == null && System.nanoTime() < deadline) {
                source = receive.receive(buf);
                if (source == null) {
                    Thread.sleep(10);
                }
            }

            if (source == null) {
                throw new AssertionError(
                        "UDP loopback reception timed out");
            }

            buf.flip();
            System.out.println("sentBytes=" + written);
            System.out.println("received=" +
                    StandardCharsets.US_ASCII.decode(buf));
            System.out.println("sourceIsLoopback=" +
                    ((InetSocketAddress) source)
                            .getAddress().isLoopbackAddress());
            System.out.println("receiveBufferPositive=" +
                    (receive.getOption(StandardSocketOptions.SO_RCVBUF) > 0));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 UdpLoopbackDemo.java
java UdpLoopbackDemo
~~~

Verified stdout:

~~~text
sentBytes=3
received=UDP
sourceIsLoopback=true
receiveBufferPositive=true
~~~

**Explanation:**

1. Two `DatagramChannel`s open IPv4 and bind to loopback/dynamic ports.
2. The receiver requests an 8192-byte receive buffer.
3. The receiver switches to nonblocking mode.
4. The sender sends three ASCII bytes `UDP` to the receiver.
5. The polling loop has a 3-second deadline; if no packet has arrived yet, `receive` returns `null`.
6. After receiving, `flip()` prepares the `ByteBuffer` for decoding.
7. The source address is verified to be loopback.
8. The specific `SO_RCVBUF` value is not printed because the OS may adjust it.

In production code, use a `Selector`/event loop instead of sleep-based polling, and enforce packet size limits, loss handling, rate limits, and input validation. This pattern is intended only for local integration testing.

## 14. NetworkChannel Applied to Asynchronous TCP

`AsynchronousServerSocketChannel` is also a `NetworkChannel`, but **acts only as a TCP listener**. `AsynchronousSocketChannel` is a TCP connection and supports options such as `TCP_NODELAY` and `SO_KEEPALIVE`.

Asynchronous channels perform accept/connect/read/write operations via `Future` or `CompletionHandler`. That does not change how options are configured:

~~~java
NetworkChannel listener = asyncServer;
listener.setOption(StandardSocketOptions.SO_REUSEADDR, true);

NetworkChannel client = asyncClient;
client.setOption(StandardSocketOptions.TCP_NODELAY, true);
~~~

The snippet above illustrates usage inside a method with already-open `asyncServer`/`asyncClient`. `TCP_NODELAY` remains a **connection** option, not a listener option.

## 15. Example 7 — SocketOption on Asynchronous Channels

Create `AsyncOptionsDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.util.concurrent.*;

public class AsyncOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousServerSocketChannel server =
                AsynchronousServerSocketChannel.open();
             AsynchronousSocketChannel client =
                AsynchronousSocketChannel.open()) {

            NetworkChannel listener = server;
            listener.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            server.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));

            NetworkChannel connection = client;
            connection.setOption(StandardSocketOptions.TCP_NODELAY, true);
            connection.setOption(StandardSocketOptions.SO_KEEPALIVE, true);

            Future<AsynchronousSocketChannel> pending = server.accept();

            client.connect(server.getLocalAddress())
                    .get(5, TimeUnit.SECONDS);

            try (AsynchronousSocketChannel accepted =
                    pending.get(5, TimeUnit.SECONDS)) {
                System.out.println("serverReuse=" +
                        listener.getOption(
                                StandardSocketOptions.SO_REUSEADDR));
                System.out.println("clientNodelay=" +
                        connection.getOption(
                                StandardSocketOptions.TCP_NODELAY));
                System.out.println("clientKeepalive=" +
                        connection.getOption(
                                StandardSocketOptions.SO_KEEPALIVE));
                System.out.println("acceptedOpen=" + accepted.isOpen());
                System.out.println("serverDoesNotHaveNodelay=" +
                        !server.supportedOptions().contains(
                                StandardSocketOptions.TCP_NODELAY));
            }
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 AsyncOptionsDemo.java
java AsyncOptionsDemo
~~~

Stdout:

~~~text
serverReuse=true
clientNodelay=true
clientKeepalive=true
acceptedOpen=true
serverDoesNotHaveNodelay=true
~~~

The program binds the server to loopback, connects the client, receives a separate channel via `Future` accept, and automatically closes resources. Client options are **not automatically applied** to the accepted-side channel; if needed, configure the accepted channel separately according to session policy.

## 16. Writing a Type-Safe Generic Helper

Use a shared helper when multiple classes configure `NetworkChannel`:

~~~java
static <T> void setIfSupported(
        NetworkChannel ch, SocketOption<T> option, T value)
        throws IOException {
    if (!ch.supportedOptions().contains(option)) {
        throw new UnsupportedOperationException(
                option.name() + " not supported");
    }
    ch.setOption(option, value);
}
~~~

This is an illustrative method; import `java.io.IOException`, `java.net.SocketOption`, and `java.nio.channels.NetworkChannel`.

`<T>` binds the option's type to the value's type at compile time. This is better than creating a `Map<String,Object>` and manually casting every value to `Boolean`/`Integer` without type checking.

### 16.1. Example 8 — Runnable setIfSupported Helper

Create `SocketOptionHelperDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;
import java.io.*;

public class SocketOptionHelperDemo {
    static <T> void setIfSupported(
            NetworkChannel ch,
            SocketOption<T> option,
            T value) throws IOException {
        if (!ch.supportedOptions().contains(option)) {
            throw new UnsupportedOperationException(
                    option.name() + " not supported");
        }
        ch.setOption(option, value);
    }

    public static void main(String[] args) throws Exception {
        try (DatagramChannel udp =
                DatagramChannel.open(StandardProtocolFamily.INET)) {

            setIfSupported(
                    udp, StandardSocketOptions.SO_REUSEADDR, true);
            setIfSupported(
                    udp, StandardSocketOptions.SO_RCVBUF, 8192);

            System.out.println("reuse=" +
                    udp.getOption(StandardSocketOptions.SO_REUSEADDR));
            System.out.println("bufferSizePositive=" +
                    (udp.getOption(StandardSocketOptions.SO_RCVBUF) > 0));
            System.out.println("optionCountNonzero=" +
                    !udp.supportedOptions().isEmpty());
            System.out.println("optionTypes=" +
                    StandardSocketOptions.SO_REUSEADDR.type()
                            .getSimpleName() + "/" +
                    StandardSocketOptions.SO_RCVBUF.type()
                            .getSimpleName());
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 SocketOptionHelperDemo.java
java SocketOptionHelperDemo
~~~

Stdout:

~~~text
reuse=true
bufferSizePositive=true
optionCountNonzero=true
optionTypes=Boolean/Integer
~~~

In production, choose a policy based on your goal: if a required option is unsupported, fail fast; if it is a performance hint, you can fall back and log a warning. Even if the helper checks `supportedOptions`, `setOption` can still throw `IllegalArgumentException`/`IOException` due to the value or environment.

## 17. supportedOptions After Close Differs from set/get After Close

The `NetworkChannel` Javadoc states that `supportedOptions()` continues to return the option set **after the channel is closed**. However, `getOption`/`setOption` can **no longer interact with the socket** at that point and may throw `ClosedChannelException`. A closed channel cannot be fixed by setting `SO_REUSEADDR` again.

### 17.1. Example 9 — Options on a Closed Channel Are Rejected

Create `ClosedChannelOptionsDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;

public class ClosedChannelOptionsDemo {
    public static void main(String[] args) throws Exception {
        DatagramChannel dc =
                DatagramChannel.open(StandardProtocolFamily.INET);
        dc.close();

        boolean setClosed = false;
        boolean getClosed = false;

        try {
            dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
        } catch (ClosedChannelException ex) {
            setClosed = true;
        }

        try {
            dc.getOption(StandardSocketOptions.SO_REUSEADDR);
        } catch (ClosedChannelException ex) {
            getClosed = true;
        }

        System.out.println("closed=" + !dc.isOpen());
        System.out.println("setRejected=" + setClosed);
        System.out.println("getRejected=" + getClosed);
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ClosedChannelOptionsDemo.java
java ClosedChannelOptionsDemo
~~~

Stdout:

~~~text
closed=true
setRejected=true
getRejected=true
~~~

This is a **lifecycle** error, not a missing option. In multithreaded applications, clear ownership is needed so one thread does not close a channel while another thread is still configuring it or sending/receiving.

## 18. Multicast TTL: Right Type Does Not Guarantee Right Value

`IP_MULTICAST_TTL` is a `SocketOption<Integer>`, but its valid range is **0..255**. Therefore:

~~~java
dc.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
~~~

has the right type and a valid value; whereas:

~~~java
dc.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 256);
~~~

can **compile** but is rejected at runtime.

### 18.1. Example 10 — Testing Out-of-Range TTL

Create `MulticastTtlValidationDemo.java`:

~~~java
import java.net.*;
import java.nio.channels.*;

public class MulticastTtlValidationDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel dc =
                DatagramChannel.open(StandardProtocolFamily.INET)) {

            boolean invalidRejected = false;
            try {
                dc.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 256);
            } catch (IllegalArgumentException e) {
                invalidRejected = true;
            }

            dc.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);

            System.out.println("tooLargeTtlRejected=" + invalidRejected);
            System.out.println("validTtl=" +
                    dc.getOption(StandardSocketOptions.IP_MULTICAST_TTL));
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MulticastTtlValidationDemo.java
java MulticastTtlValidationDemo
~~~

Stdout:

~~~text
tooLargeTtlRejected=true
validTtl=1
~~~

**Lesson:** `SocketOption<T>` checks **type**, but you must still validate **range**, option support, protocol family, and environment policy. Especially with configuration from files or APIs, do not merely parse an `Integer` and pass it straight to the kernel.

## 19. Common Pitfalls to Distinguish

### 19.1. SO_REUSEADDR Is Not Equivalent to SO_REUSEPORT

`SO_REUSEADDR` supports certain address reuse scenarios depending on the OS and socket protocol. `SO_REUSEPORT` has existed since **Java 9**, and support depends on the OS/provider. Do not enable `SO_REUSEPORT` unconditionally.

Illustrative snippet checking support:

~~~java
if (channel.supportedOptions().contains(
        StandardSocketOptions.SO_REUSEPORT)) {
    channel.setOption(StandardSocketOptions.SO_REUSEPORT, true);
} else {
    // Design without depending on SO_REUSEPORT.
}
~~~

There is no fixed output because the OS may or may not support it. Neither option **unconditionally grants permission to bind the same port**, nor replaces application security isolation.

### 19.2. SO_RCVBUF/SO_SNDBUF Are Requests, Not Guarantees

If you set `SO_RCVBUF=65536`, the OS may clamp/round it, and some platforms interpret the value differently. Use `getOption()` to inspect the effective value and benchmark when optimizing.

The socket buffer size does not mean a single TCP `read`/`write` will always transfer that many bytes; TCP is a stream and partial I/O can still occur. With UDP, a buffer that is too small can cause dropped/truncated datagrams, but a large buffer does not replace application-level flow control.

### 19.3. TCP_NODELAY and SO_KEEPALIVE Are Not Security

- `TCP_NODELAY=true` disables Nagle's algorithm; TCP still buffers and does not preserve message boundaries.
- `SO_KEEPALIVE=true` enables OS-level TCP probes; intervals and policies can vary across machines.
- Neither provides TLS, certificate verification, authentication, or an application heartbeat.
- Evaluate latency/throughput impact via benchmarks; do not blindly enable every flag.

### 19.4. Broadcast Differs from Multicast

`SO_BROADCAST` is for UDP broadcast; multicast uses group addresses and interface membership. `IP_MULTICAST_LOOP=true` is not `SO_BROADCAST=true`. If an application sends multicast, do not just set loop/TTL and forget to choose the group address, interface, and network policy.

### 19.5. IP_TOS Does Not Guarantee End-to-End Quality of Service

`IP_TOS` is a ToS/traffic class hint for the network stack. Routers, OSes, and intermediate networks may interpret it differently or ignore it. Do not use `IP_TOS` as a security measure or a promise that packets will always be prioritized.

### 19.6. Do Not Use SO_TIMEOUT as a StandardSocketOption

`SO_TIMEOUT` appears in some blocking socket APIs and the implementation-level `SocketOptions` interface, but there is **no** `StandardSocketOptions.SO_TIMEOUT` constant. Do not invent fake options for `NetworkChannel`; choose a timeout mechanism appropriate for `Selector`, asynchronous read/write overloads, `Future`, or the specific socket API.

## 20. Legacy Patterns to Avoid per Special Note

Prefer **APIs that remain supported**:

- `NetworkChannel.setOption/getOption/supportedOptions` on NIO channels.
- `StandardSocketOptions` instead of numeric option IDs from the implementation-level `java.net.SocketOptions`.
- Avoid `jdk.net.Sockets` static helpers: that class has been **deprecated since Java 16**, and modern sockets have direct APIs.
- Avoid `MulticastSocket.setLoopbackMode(boolean disable)` (**deprecated since Java 14**). Use `setOption(StandardSocketOptions.IP_MULTICAST_LOOP,true/false)` so semantics are not accidentally inverted.
- If using `jdk.net.ExtendedSocketOptions`, note that it is a JDK/platform-dependent extension and must not be assumed present on every runtime.
- Do not hardcode NIC names, effective receive buffer sizes, `supportedOptions` ordering, or the number of extension options.
- Do not turn a loopback example into an unintended public listener when moving to production.

## 21. Common Mistakes and How to Handle Them

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Using `NetworkChannel` as a read/write class | No read/write/send API on the interface | Use `SocketChannel`/`DatagramChannel` of the right type |
| `setOption(SO_RCVBUF,true)` | `javac` error due to wrong type | Positive `Integer` |
| Setting `TCP_NODELAY` on `ServerSocketChannel` | `UnsupportedOperationException` | Set on the TCP connection |
| Ignoring `supportedOptions` | Fails across OSes/providers | Check first, fallback/fail-fast |
| Passing `TTL=256` | `IllegalArgumentException` | Limit to `0..255` |
| Trying to set/get on a closed channel | `ClosedChannelException` | Manage lifecycle |
| Setting `SO_RCVBUF` and asserting exact equality | OS may adjust it | Read back and benchmark |
| Using `SO_REUSEPORT` without checking | `UnsupportedOperationException` | Check `supportedOptions` |
| Confusing `true` on `IP_MULTICAST_LOOP` with disable | Wrong enable/disable behavior | `true` enables local loopback |
| Confusing multicast TTL with a timer | Misconfiguration | TTL is a hop limit |
| Binding wildcard when only loopback is intended | May expose service on network interfaces | Bind explicitly to the desired address |
| Hardcoding interface names | Not portable | `NetworkInterface.getByName` and validation |
| Calling nonblocking `receive` without checking `null` | Logic bugs/spin loop | `Selector`/deadline |
| Treating `SO_KEEPALIVE` as authentication or TLS | Design vulnerability | TLS, protocol authentication |
| Using `SO_BROADCAST` instead of IP multicast config | Wrong packet destination type | Distinguish broadcast and multicast |
| Not closing `MembershipKey`/channel | Resource/membership leaks | `drop`/`close` in `finally` |
| Relying on deprecated `jdk.net.Sockets` | Legacy path | Direct methods on channel |

## 22. Pre-Deployment Checklist

1. Did you choose the right `NetworkChannel` class for TCP listener, TCP connection, UDP, or asynchronous?
2. Did you distinguish `bind(local)` from `connect(remote)`?
3. Did you choose loopback, wildcard, or a production interface intentionally?
4. Did you bind port `0` for integration tests instead of hardcoding ports prone to conflicts?
5. Did you use `SocketOption<T>` with the right `Boolean`/`Integer`/`NetworkInterface` type?
6. Did you check `supportedOptions()` for optional or OS-dependent options?
7. Did you validate TTL `0..255` and positive buffer sizes?
8. Did you set `SO_REUSEADDR` before binding where needed?
9. Did you distinguish `SO_REUSEADDR` from `SO_REUSEPORT`?
10. Did you avoid setting `TCP_NODELAY` on listeners?
11. Did you configure the accepted-side TCP connection separately if needed?
12. Did you remember `SO_RCVBUF`/`SO_SNDBUF` are hints, not guaranteed values?
13. Did you check `getOption`/actual effective values?
14. For multicast, did you use the right `INET`/`INET6` protocol family?
15. Did you verify the NIC is up and `supportsMulticast`?
16. Do you understand multicast receivers typically bind wildcard?
17. Did you handle `MembershipKey`/`drop`/`close`?
18. Do you understand `IP_MULTICAST_LOOP=true` enables loopback?
19. Did you distinguish `SO_BROADCAST` and `IP_MULTICAST_*`?
20. Did you handle `UnsupportedOperationException`, `IllegalArgumentException`, `IOException`?
21. Did you handle `ClosedChannelException` and avoid races between configuration and closing?
22. Did you avoid deprecated APIs such as `jdk.net.Sockets` and `setLoopbackMode`?
23. Do you have TLS/authentication/firewall/quotas when serving external networks?
24. Did you actually benchmark before treating socket options as performance optimizations?
25. Did you test on the deployed JDK/OS/provider/network interfaces?

## 23. Self-Check Knowledge Questions

**1.** What is the primary responsibility of `NetworkChannel`?  
**Answer:** Binding a local address and managing socket options.

**2.** Can `SocketOption<Boolean>` be set with an `Integer`?  
**Answer:** No, the generic type prevents type mismatches.

**3.** What type of value does `SO_RCVBUF` take?  
**Answer:** `Integer` in bytes, typically required to be positive.

**4.** Is `getOption(SO_RCVBUF)` guaranteed to equal the requested value?  
**Answer:** No, the OS may adjust it.

**5.** Is calling `NetworkChannel.bind(null)` equivalent to binding loopback?  
**Answer:** No, it can bind to a wildcard address.

**6.** What does port `0` mean in `bind`?  
**Answer:** Asks the OS to assign an available port; retrieve the port via `getLocalAddress`.

**7.** Does `TCP_NODELAY` belong to a TCP listener or connection?  
**Answer:** A TCP connection, not a `ServerSocketChannel` listener.

**8.** Does `SO_KEEPALIVE` provide authentication?  
**Answer:** No, it is a TCP probe mechanism.

**9.** When should you check `supportedOptions`?  
**Answer:** When setting an option that may not be supported by the channel/OS/provider.

**10.** Is `SO_REUSEPORT` guaranteed to be supported just because you are using Java 17?  
**Answer:** No; check `supportedOptions`.

**11.** Does multicast `TTL=1` mean one second?  
**Answer:** No, it is a TTL/hop limit.

**12.** Is multicast `TTL=256` valid?  
**Answer:** No, valid values are from `0` to `255`.

**13.** What does `IP_MULTICAST_LOOP=true` do?  
**Answer:** Enables multicast loopback under the modern option semantics.

**14.** What type does `IP_MULTICAST_IF` have?  
**Answer:** `NetworkInterface`.

**15.** Should a multicast receiver choose a protocol family matching the group?  
**Answer:** Yes, per the `MulticastChannel` Javadoc recommendation.

**16.** Does `SO_BROADCAST` mean joining a multicast group?  
**Answer:** No.

**17.** What can `getOption` throw on a closed channel?  
**Answer:** `ClosedChannelException`.

**18.** Can `supportedOptions` still be called after close?  
**Answer:** The `NetworkChannel` Javadoc specifies it still returns the supported set.

**19.** Do socket options replace TLS?  
**Answer:** No.

**20.** To send/receive UDP, can you call `read`/`write` on the `NetworkChannel` interface?  
**Answer:** No. Use `DatagramChannel` and its corresponding methods.

**21.** Why can a type-correct setting still fail at runtime?  
**Answer:** Out-of-range value, unsupported option, or OS/I/O failure.

**22.** What should new code do instead of `MulticastSocket.setLoopbackMode`?  
**Answer:** Use `StandardSocketOptions.IP_MULTICAST_LOOP` on modern socket/channel APIs.

**23.** Why does the UDP loopback example have a deadline when receiving?  
**Answer:** Nonblocking `receive` may return `null`; the deadline prevents waiting forever.

**24.** Does `TCP_NODELAY=true` remove TCP stream semantics?  
**Answer:** No; TCP remains a byte stream and requires protocol framing.

**25.** What is the most important takeaway?  
**Answer:** Configure network channels according to **socket type, typed options, actual support, and lifecycle**, rather than applying one list of flags to every channel.

## 24. Official Sources

- [Oracle Java SE 26 — NetworkChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/NetworkChannel.html): `bind`, `getLocalAddress`, `setOption`/`getOption`/`supportedOptions`, and exceptions.
- [Oracle Java SE 26 — SocketOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/SocketOption.html): generic type `T`, `name()`, and `type()`.
- [Oracle Java SE 26 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardSocketOptions.html): standard options and constraints.
- [Oracle Java SE 26 — DatagramChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html): UDP, send/receive, option support, multicast.
- [Oracle Java SE 26 — MulticastChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/MulticastChannel.html): join, `NetworkInterface`, protocol family, and wildcard bind.
- [Oracle Java SE 26 — MembershipKey](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/MembershipKey.html): dropping membership.
- [Oracle Java SE 26 — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html): TCP connection options.
- [Oracle Java SE 26 — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html): TCP listener options.
- [Oracle Java SE 26 — AsynchronousSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): asynchronous TCP connection options.
- [Oracle Java SE 26 — AsynchronousServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): asynchronous listener options.
- [Oracle Java SE 26 — NetworkInterface](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/NetworkInterface.html): multicast support and network interface state.
- [Oracle Java SE 26 — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html): `INET`/`INET6`.
- [Oracle Java SE 26 — ClosedChannelException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ClosedChannelException.html): closed channel error.
- [Oracle Java SE 26 — jdk.net.Sockets](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.net/jdk/net/Sockets.html): deprecated, do not use as primary API.
- [Oracle Java SE 26 — MulticastSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/MulticastSocket.html): explains why to avoid deprecated `setLoopbackMode`.
- [Oracle Java SE 17 — NetworkChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/NetworkChannel.html): cross-reference for Java 17 API used in examples.
- [Oracle Java SE 7 — NetworkChannel](https://docs.oracle.com/javase/7/docs/api/java/nio/channels/NetworkChannel.html): confirms the API has existed since Java 7.

**Summary:** `NetworkChannel` is the interface for network configuration via `bind`/`getLocalAddress`/`setOption`/`getOption`/`supportedOptions`. `SocketOption<T>` provides **type safety**; `StandardSocketOptions` provides current options. Each TCP/UDP channel type has a different supported set; the OS may adjust results, especially buffer hints. Multicast requires the right `NetworkInterface`, protocol family, TTL, loopback, and `MembershipKey`. Socket flags **do not replace security, TLS, or real network testing**.