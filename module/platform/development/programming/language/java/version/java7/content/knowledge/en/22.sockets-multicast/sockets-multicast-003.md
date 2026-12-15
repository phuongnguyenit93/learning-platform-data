# Java 7 — Sockets and Multicast: Standard Options and Platform Differences

## 1. Goal and Scope

Java NIO.2 expanded networking APIs in Java 7 and introduced `java.net.StandardSocketOptions` to configure **standard socket options** with explicit data types. These APIs continue to be used on Java 17+ for TCP, UDP, multicast datagrams, and related network channels.

A program may call `setOption` successfully on one operating system yet fail or produce a different result on another. **The word "standard" does not mean every option works on every socket type, every Java version, or every platform.**

This lesson explains:

1. The concepts of `SocketOption<T>`, `StandardSocketOptions`, `NetworkChannel`, `supportedOptions()`, `getOption()`, and `setOption()`.
2. Options applicable to TCP client, TCP server, UDP, multicast, and asynchronous sockets; avoiding channel-type confusion.
3. `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `SO_LINGER`, `SO_REUSEADDR`.
4. `SO_REUSEPORT` added in **Java 9**, with no guarantee of platform support.
5. `SO_BROADCAST`, `IP_TOS`, and the multicast options `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`.
6. IPv4/IPv6 differences, network interfaces, wildcard bind, multicast group membership, and source filtering.
7. Places the Java API marks as **hint**, **system-dependent**, **implementation-specific**, or **unsupported**.
8. Why `DatagramChannel` receives UDP datagrams with message boundaries, unlike a TCP byte stream.
9. How to check capabilities at runtime and handle `UnsupportedOperationException`, `IllegalArgumentException`, `IOException`.
10. Safe testing methods on loopback/localhost without depending on the Internet or assuming identical behavior across Windows/Linux/macOS, VPNs, containers, or cloud.
11. Hands-on exercises, a production checklist, a QA matrix, and links to official documentation.

**Topic:** "Standard options and platform differences," within the parent topic "Sockets and multicast." Complete programs compile with `javac --release 17`. Outdated practices that are no longer appropriate are not recommended; `SO_REUSEPORT` is explicitly noted as Java 9+ rather than misattributed to Java 7.

## 2. The Socket Option Selection Model

### 2.1. `SocketOption<T>` Is a Typed Key

`java.net.SocketOption<T>` represents an option name and its corresponding value type. For example:

| SocketOption | Java Type | Example |
| --- | --- | --- |
| `StandardSocketOptions.TCP_NODELAY` | `Boolean` | `true` |
| `StandardSocketOptions.SO_KEEPALIVE` | `Boolean` | `true` |
| `StandardSocketOptions.SO_SNDBUF` | `Integer` | `16_384` |
| `StandardSocketOptions.SO_RCVBUF` | `Integer` | `16_384` |
| `StandardSocketOptions.SO_REUSEADDR` | `Boolean` | `true` |
| `StandardSocketOptions.SO_REUSEPORT` | `Boolean` | `true` when supported |
| `StandardSocketOptions.IP_MULTICAST_IF` | `NetworkInterface` | Selected NIC |
| `StandardSocketOptions.IP_MULTICAST_TTL` | `Integer` | `1` |
| `StandardSocketOptions.IP_MULTICAST_LOOP` | `Boolean` | `true` |

`setOption` has a generic type parameter: an option of type `SocketOption<Integer>` requires an `Integer` value, and an option of type `SocketOption<NetworkInterface>` requires a `NetworkInterface`.

### 2.2. `NetworkChannel` Advertises Actual Capabilities

`java.nio.channels.NetworkChannel` defines:

```java
Set<SocketOption<?>> options = channel.supportedOptions();
T current = channel.getOption(option);
channel.setOption(option, value);
```

This is a **generic illustrative snippet**, requiring a `channel` variable of a network channel type, an `option` variable of type `SocketOption<T>`, and appropriate imports. It is not a standalone runnable class.

- `supportedOptions()` lists options supported by the channel instance/provider.
- `setOption(option,value)` requests configuring the option.
- `getOption(option)` reads the value currently reported by the provider.
- `getOption` does not guarantee that the network/driver will enforce every request at the packet level.
- Some options are supported on one channel type but not on another.
- Some options may only take effect when set **before bind/connect**.

### 2.3. Minimum Rule for Safety

```java
if (channel.supportedOptions().contains(
        StandardSocketOptions.SO_REUSEPORT)) {
    channel.setOption(StandardSocketOptions.SO_REUSEPORT, true);
}
```

This is a Java 9+ illustrative snippet, valid in Java 17. `supportedOptions` helps avoid calling unsupported options; it **does not promise** that binding the same port will succeed, because OS policy and permissions still govern it.

Do not use `option.name()` and manually map a `String` to values, especially when generic types are already provided and vendor-specific options may vary.

## 3. Distinguishing Network Channels

| API | Purpose | Typical Options | What Not to Assume |
| --- | --- | --- | --- |
| `SocketChannel` | TCP stream client/accepted socket | `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `SO_REUSEADDR`, `SO_LINGER` | Multicast options do not apply to TCP |
| `ServerSocketChannel` | TCP listener | `SO_RCVBUF`, `SO_REUSEADDR` | `TCP_NODELAY` does not apply to the listener per the standard option list |
| `AsynchronousSocketChannel` | Asynchronous TCP | `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `SO_REUSEADDR` | Does not support `SO_LINGER` by default |
| `AsynchronousServerSocketChannel` | Asynchronous TCP listener | `SO_RCVBUF`, `SO_REUSEADDR` | Not a UDP/multicast channel |
| `DatagramChannel` | UDP datagram, IPv4/IPv6, multicast | `SO_BROADCAST`, `IP_TOS`, `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`, buffers/reuse | Does not support `TCP_NODELAY` |
| `MulticastChannel` | Interface for joining/leaving groups | Implemented by `DatagramChannel` | No separate `MulticastChannel.open` class |

Some other Java channels (such as Unix-domain `SocketChannel` on supported OSes) have **different option sets**. Do not lump everything into one list and call them unconditionally.

### 3.1. Java 7 and Modern Java

- `StandardSocketOptions` and `MulticastChannel`: **Since Java 7**.
- `DatagramChannel` and `SocketChannel` existed earlier and were extended with NIO.2 option APIs.
- `AsynchronousSocketChannel`, `AsynchronousServerSocketChannel`: **Java 7**.
- `StandardSocketOptions.SO_REUSEPORT`: **Java 9**; original Java 7 does not have this constant.
- The demos compile with `--release 17` to use all current features and do not claim `--release 7` compatibility.

## 4. Program A — Inspecting Supported Options Yourself

Save **`OptionCatalogDemo.java`**:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.*;

public final class OptionCatalogDemo {
    public static void main(String[] args) throws Exception {
        try (SocketChannel tcp = SocketChannel.open();
             ServerSocketChannel server = ServerSocketChannel.open();
             DatagramChannel udp =
                     DatagramChannel.open(StandardProtocolFamily.INET);
             AsynchronousSocketChannel async =
                     AsynchronousSocketChannel.open();
             AsynchronousServerSocketChannel asyncServer =
                     AsynchronousServerSocketChannel.open()) {

            System.out.println("tcpNoDelay=" +
                    tcp.supportedOptions().contains(
                            StandardSocketOptions.TCP_NODELAY));
            System.out.println("tcpKeepAlive=" +
                    tcp.supportedOptions().contains(
                            StandardSocketOptions.SO_KEEPALIVE));
            System.out.println("serverReuseAddr=" +
                    server.supportedOptions().contains(
                            StandardSocketOptions.SO_REUSEADDR));
            System.out.println("udpBroadcast=" +
                    udp.supportedOptions().contains(
                            StandardSocketOptions.SO_BROADCAST));
            System.out.println("udpMulticastIf=" +
                    udp.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_IF));
            System.out.println("udpMulticastTtl=" +
                    udp.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_TTL));
            System.out.println("tcpMulticastIf=" +
                    tcp.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_IF));
            System.out.println("udpTcpNoDelay=" +
                    udp.supportedOptions().contains(
                            StandardSocketOptions.TCP_NODELAY));
            System.out.println("asyncNoDelay=" +
                    async.supportedOptions().contains(
                            StandardSocketOptions.TCP_NODELAY));
            System.out.println("asyncLinger=" +
                    async.supportedOptions().contains(
                            StandardSocketOptions.SO_LINGER));
            System.out.println("asyncServerReuse=" +
                    asyncServer.supportedOptions().contains(
                            StandardSocketOptions.SO_REUSEADDR));
            System.out.println("reusePortOnUdp=" +
                    udp.supportedOptions().contains(
                            StandardSocketOptions.SO_REUSEPORT));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OptionCatalogDemo.java
java OptionCatalogDemo
```

**Verified stdout on JDK 24/Windows, compiled with `--release 17`:**

```text
tcpNoDelay=true
tcpKeepAlive=true
serverReuseAddr=true
udpBroadcast=true
udpMulticastIf=true
udpMulticastTtl=true
tcpMulticastIf=false
udpTcpNoDelay=false
asyncNoDelay=true
asyncLinger=false
asyncServerReuse=true
reusePortOnUdp=false
```

### 4.1. Meaning of the Results Table

- `tcpNoDelay=true` because `TCP_NODELAY` applies to TCP.
- `udpTcpNoDelay=false` because UDP does not use TCP's Nagle algorithm.
- `tcpMulticastIf=false` because a TCP `SocketChannel` does not use UDP IP multicast membership.
- `asyncNoDelay=true` yet `asyncLinger=false` on this runtime: **do not assume every TCP option applies uniformly to asynchronous sockets**.
- `reusePortOnUdp=false` is **a capability of the tested runtime/OS**, not that the API lacks `SO_REUSEPORT`. The constant is present in Java 17, but the channel does not support it.
- To be portable, production programs should inspect `supportedOptions` on the **actual channel** rather than hardcoding comparisons against one test machine's output.

### 4.2. Why Not Print Option Counts as a Contract?

A JDK may provide vendor-specific options or differing capabilities. `supportedOptions()` can change when switching JDKs, operating systems, socket types, or protocol families. Tests should check meaningful properties, not assert a fixed option count.

## 5. TCP_NODELAY: Controls Nagle, Not "Speed Up Every Connection"

`StandardSocketOptions.TCP_NODELAY` belongs to TCP stream sockets. When set to `true`, it disables Nagle's mechanism, which coalesces small TCP segments to reduce overhead.

Things to understand:

- Can be helpful for workloads sending small messages where Nagle impacts latency.
- Does not guarantee request latency will decrease in every system.
- Can increase packet count/overhead when sending many small byte chunks.
- Does not replace protocol framing, sensible batching, TCP tuning, or application performance measurement.
- Does not apply to UDP `DatagramChannel`.
- Default is `false` per the Java 17 API; turning it back off after enabling may have system-dependent behavior in some implementations.

**Recommendation:** Test under real workloads and check `supportedOptions()`. Do not enable blindly just because the name contains "NODELAY."

## 6. SO_KEEPALIVE: Probes Idle Connections, Not an Application Heartbeat

`StandardSocketOptions.SO_KEEPALIVE` is a `Boolean` for TCP, allowing the OS to use a keepalive mechanism when the connection is idle.

- Default is typically `false` per the API.
- Probe interval and behavior are **system-dependent** and can be very long.
- Does not confirm a request has been processed by the server.
- Does not replace business timeouts, message ACKs, application-layer heartbeats, or reconnect logic.
- Does not guarantee immediate detection of network loss when a peer sleeps, NAT changes, or a firewall drops the connection.

If a service must detect a dead peer within seconds, design heartbeats, timeouts, and recovery at the application layer; do not think `SO_KEEPALIVE=true` means "ping every second."

## 7. SO_SNDBUF and SO_RCVBUF: Hints, Not Values Forced Verbatim on the OS

`SO_SNDBUF` and `SO_RCVBUF` take an `Integer` representing the OS-level send/receive buffer size.

Example:

```java
socket.setOption(StandardSocketOptions.SO_SNDBUF, 16_384);
int actual = socket.getOption(StandardSocketOptions.SO_SNDBUF);
```

This is an **illustrative snippet**; `socket` must be a network channel supporting the option. In the Java docs:

- The configured size is a **hint**.
- The OS may adjust it according to minimum, maximum, scaling, and system policy.
- `getOption` reports the observed size; it **does not assert equality with the requested value**.
- Defaults and valid ranges may differ among Windows/Linux/macOS.
- Changing after bind may be unsupported or fail to take effect as the application expects.
- For UDP, buffers can affect burst absorption and practical datagram size limits, without replacing MTU/fragmentation/packet-loss handling.
- For TCP, the receive buffer can relate to the TCP receive window, which does not mean a single application `read` call will receive that exact buffer amount.

### 7.1. Do Not Treat SO_RCVBUF as an Application Message Buffer

A TCP server reading via `ByteBuffer.allocate(4096)` might receive 10, 100, or 4096 bytes per read, regardless of whether you set `SO_RCVBUF` to 64 KiB. TCP is a byte stream; framing must be handled by the application.

UDP is different: one `receive` consumes **one datagram**. If the `ByteBuffer` is smaller than the datagram, the excess bytes of that datagram may be **discarded**, not carried over to the next `receive`.

## 8. SO_LINGER: Avoid Using Arbitrarily

`StandardSocketOptions.SO_LINGER` takes an integer number of seconds:

- Negative value: disables linger.
- Non-negative value (0 or greater): requests linger-on-close per OS semantics.
- Maximum linger interval is platform-dependent; implementations may cap it.
- This option is **for sockets in blocking mode**. Java docs state that close behavior with linger enabled on a non-blocking socket is undefined.
- Do not treat `SO_LINGER=0` as a general way to "ensure everything is sent" — it can cause resets/loss of unsent data.
- `AsynchronousSocketChannel` does not list `SO_LINGER` in its standard options in Java 17.

In the TCP demo below, the code sets `SO_LINGER=-1` to **keep it disabled**, avoiding risky close policies when there is no business requirement.

## 9. Program B — Configuring TCP Options

Save **`TcpOptionDemo.java`**:

```java
import java.net.*;
import java.nio.channels.*;

public final class TcpOptionDemo {
    public static void main(String[] args) throws Exception {
        try (SocketChannel tcp = SocketChannel.open()) {
            tcp.setOption(StandardSocketOptions.TCP_NODELAY, true);
            tcp.setOption(StandardSocketOptions.SO_KEEPALIVE, true);
            tcp.setOption(StandardSocketOptions.SO_SNDBUF, 16384);
            tcp.setOption(StandardSocketOptions.SO_RCVBUF, 16384);
            tcp.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            tcp.setOption(StandardSocketOptions.SO_LINGER, -1);

            System.out.println("noDelay=" +
                    tcp.getOption(StandardSocketOptions.TCP_NODELAY));
            System.out.println("keepAlive=" +
                    tcp.getOption(StandardSocketOptions.SO_KEEPALIVE));
            System.out.println("reuseAddress=" +
                    tcp.getOption(StandardSocketOptions.SO_REUSEADDR));
            System.out.println("sendBufferPositive=" +
                    (tcp.getOption(StandardSocketOptions.SO_SNDBUF) > 0));
            System.out.println("receiveBufferPositive=" +
                    (tcp.getOption(StandardSocketOptions.SO_RCVBUF) > 0));
            System.out.println("lingerDisabled=" +
                    (tcp.getOption(StandardSocketOptions.SO_LINGER) < 0));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 TcpOptionDemo.java
java TcpOptionDemo
```

**Verified stdout on JDK/Windows:**

```text
noDelay=true
keepAlive=true
reuseAddress=true
sendBufferPositive=true
receiveBufferPositive=true
lingerDisabled=true
```

### 9.1. Why Print "buffer positive" Instead of Exact 16384?

Although 16384 is requested, Java docs specify this as a hint and actual socket buffers may differ. Portable tests do not assert equality. In real applications, you can log the actual buffer size for environment diagnostics, but do not turn one OS's literal number into a system-wide contract.

### 9.2. Why Not Connect?

The example isolates setting/reading options without needing the Internet or a server. `SocketChannel.open` creates the channel; some options can be set before connect. When a real connection is needed, call `connect`, perform I/O, and close per protocol.

## 10. SO_REUSEADDR: Controls Bind, Depends on Socket Type and OS

`StandardSocketOptions.SO_REUSEADDR` can be used with TCP listeners and UDP sockets, but **its semantics are not identical**:

- For TCP, typically relates to the ability to rebind an address/port while a prior connection is in `TIME_WAIT`.
- For UDP, typically used to allow multiple sockets/programs to bind the same address for multicast reception.
- Default is **system-dependent**.
- Should be set **before bind/connect** to take effect; docs state changing it after bind has no effect for this option.
- Must not be seen as a way to bypass all conflicts or port permissions.
- Does not guarantee every OS allows multiple TCP listeners to bind the exact same endpoint when `SO_REUSEADDR` is enabled.

### 10.1. SO_REUSEADDR Is Not the Same as SO_REUSEPORT

| Aspect | `SO_REUSEADDR` | `SO_REUSEPORT` |
| --- | --- | --- |
| Available since | `StandardSocketOptions` Java 7 | **Java 9** |
| Type | `Boolean` | `Boolean` |
| Common use | Bind reuse/`TIME_WAIT`, UDP multicast membership | On some OSes, sharing the same IP:port among listeners/sockets |
| Semantics | OS- and socket-type-dependent | OS- and socket-type-dependent |
| Can be enabled after bind for desired effect? | No | No |
| Supported by every `DatagramChannel`? | Standard option available for UDP/IP | **No**, must check `supportedOptions` |
| Replaces port security/permissions? | No | No |

**Having the `SO_REUSEPORT` constant does not mean `supportedOptions().contains(SO_REUSEPORT)==true`.** For example, the Windows test machine has this constant on Java 17, yet `DatagramChannel` reports **false**.

## 11. Program C — Configuring a TCP Listener Before Bind

Save **`ServerOptionsDemo.java`**:

```java
import java.net.*;
import java.nio.channels.*;

public final class ServerOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (ServerSocketChannel server = ServerSocketChannel.open()) {
            server.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            server.setOption(StandardSocketOptions.SO_RCVBUF, 16384);
            server.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));

            System.out.println("reuseAddress=" +
                    server.getOption(StandardSocketOptions.SO_REUSEADDR));
            System.out.println("recvBufferPositive=" +
                    (server.getOption(StandardSocketOptions.SO_RCVBUF) > 0));
            System.out.println("bound=" +
                    (server.getLocalAddress() != null));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ServerOptionsDemo.java
java ServerOptionsDemo
```

**Verified stdout:**

```text
reuseAddress=true
recvBufferPositive=true
bound=true
```

### 11.1. Why Use Loopback and Port 0?

`InetAddress.getLoopbackAddress()` restricts the listener to the local host in the demo. Port `0` asks the OS to assign a free port, avoiding accidentally occupying another service's port.

### 11.2. Using SO_REUSEADDR Does Not Mean a Test Must Bind Two Servers

Simultaneously binding the same endpoint is OS-dependent. Do not write portable QA tests that require two TCP listeners to bind the same port simply because `SO_REUSEADDR` is enabled.

## 12. SO_BROADCAST and IP_TOS: Datagram Options, Not Multicast Membership

### 12.1. SO_BROADCAST

`SO_BROADCAST` is for sending **IPv4 broadcast datagrams**, not a prerequisite for joining an IP multicast group. Its initial value is `false` per `StandardSocketOptions`.

- Enable only when the application needs broadcast and network policy permits it.
- Many OSes or sandboxed environments may deny broadcast or require special privileges.
- Broadcast differs in meaning from multicast: broadcast targets an IPv4 network scope, whereas multicast targets a group address and memberships.
- Do not send broadcasts onto a real LAN just to check option existence; safe testing should use local options or a controlled network.

### 12.2. IP_TOS

`IP_TOS` is an `Integer` representing the ToS octet/traffic class hint in the IPv4 IP header.

- This is a **hint**: the implementation/network may ignore certain values.
- There is no guarantee that setting `IP_TOS=16` causes traffic to be prioritized on every router/switch.
- Behavior with TCP streams or IPv6 sockets is not uniformly defined in Java 17 docs.
- Validate value ranges/option support; do not equate this option with a Quality of Service SLA.

## 13. Three Important Multicast Options

### 13.1. IP_MULTICAST_IF — Outgoing Interface

`StandardSocketOptions.IP_MULTICAST_IF` has type `SocketOption<NetworkInterface>`. It selects **the network interface for sending multicast datagrams**; it does not automatically register receive membership.

```java
datagram.setOption(StandardSocketOptions.IP_MULTICAST_IF, netIf);
```

This is an illustrative snippet; `datagram` is a `DatagramChannel` for an IP socket, and `netIf` must be a valid `NetworkInterface` on the machine.

The default value may be `null`, meaning the OS selects the outgoing interface based on routing. On multi-NIC machines (Wi‑Fi/Ethernet/VPN), defaults vary; select an explicit interface when the protocol requires it.

### 13.2. IP_MULTICAST_TTL — IPv4 TTL / IPv6 Hop Limit

`IP_MULTICAST_TTL` takes an `Integer` in the range **0..255**:

- IPv4: TTL of outgoing multicast packets.
- IPv6: hop limit of outgoing multicast packets.
- TTL `0`: packet is not sent onto the network; may be delivered locally depending on implementation.
- Default is typically `1`, but do not hardcode without querying.
- Larger values allow a wider hop scope per TTL, **without forcing routers/firewalls to forward multicast**.
- Changing/querying before bind may be system-dependent; e.g., set on the appropriate channel and inspect the result.
- For an IPv6 socket sending to an IPv4 group, how the TTL option affects IPv4 depends on the system.

### 13.3. IP_MULTICAST_LOOP — Multicast Loopback

`IP_MULTICAST_LOOP` takes a `Boolean`:

- `true` enables loopback of multicast datagrams per OS semantics.
- Default is typically `true`.
- **Exact semantics are system-dependent**, including whether loopback applies on the send or receive side, and IPv6/IPv4 handling.
- Do not use this option as a security control; it does not authenticate group participants.
- Reading back `true` does not prove a local receiver will definitely get the packet if the NIC, bind, group, OS/firewall, or network policy is unsuitable.

## 14. Program D — UDP/Multicast Option Values

Save **`DatagramOptionsDemo.java`**:

```java
import java.net.*;
import java.nio.channels.*;

public final class DatagramOptionsDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel udp =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            udp.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            udp.setOption(StandardSocketOptions.SO_BROADCAST, true);
            udp.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
            udp.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
            udp.setOption(StandardSocketOptions.IP_TOS, 16);
            udp.setOption(StandardSocketOptions.SO_RCVBUF, 16384);
            udp.bind(new InetSocketAddress(0));

            System.out.println("reuseAddress=" +
                    udp.getOption(StandardSocketOptions.SO_REUSEADDR));
            System.out.println("broadcast=" +
                    udp.getOption(StandardSocketOptions.SO_BROADCAST));
            System.out.println("multicastTtl=" +
                    udp.getOption(StandardSocketOptions.IP_MULTICAST_TTL));
            System.out.println("multicastLoop=" +
                    udp.getOption(StandardSocketOptions.IP_MULTICAST_LOOP));
            int tos = udp.getOption(StandardSocketOptions.IP_TOS);
            System.out.println("tosWithinRange=" +
                    (tos >= 0 && tos <= 255));
            System.out.println("receiveBufferPositive=" +
                    (udp.getOption(StandardSocketOptions.SO_RCVBUF) > 0));
            System.out.println("boundPortPositive=" +
                    (((InetSocketAddress) udp.getLocalAddress())
                            .getPort() > 0));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 DatagramOptionsDemo.java
java DatagramOptionsDemo
```

**Verified stdout with an IPv4 UDP channel on JDK/Windows:**

```text
reuseAddress=true
broadcast=true
multicastTtl=1
multicastLoop=true
tosWithinRange=true
receiveBufferPositive=true
boundPortPositive=true
```

### 14.1. What Is a Request, and What Is a Guarantee?

`setOption(IP_TOS,16)` is a request/hint; the test only requires `getOption` to be within `0..255`, not that the returned value is always strictly `16`.

`multicastTtl=1` and `multicastLoop=true` are **values reported back by the provider on the test machine**. That does not prove a datagram actually traverses firewalls/routers or loops back. This demo **does not send multicast onto the LAN**.

### 14.2. Why Specify ProtocolFamily?

`DatagramChannel.open(StandardProtocolFamily.INET)` creates an IPv4 UDP channel. If you intend to use an IPv6 multicast group, choose `INET6` when supported by the runtime. Do not expect an IPv6 socket to accept IPv4 multicast groups uniformly across OSes.

## 15. Invalid Option Values and Unsupported Options

`NetworkChannel.setOption` has two distinct failure categories:

1. Option **is not in the channel's supported set** → `UnsupportedOperationException`.
2. Option is supported, but the value is invalid (e.g., negative TTL or 256) → `IllegalArgumentException`.

Special cases may also throw `IOException`/`SocketException` when the OS cannot apply the setting, or `ClosedChannelException` if the channel is closed. Do not catch all errors broadly and pretend success.

### 15.1. Existing Constant Does Not Prove Provider Support

`StandardSocketOptions.TCP_NODELAY` is a valid Java constant, but passing it to `DatagramChannel.setOption` makes no sense: that is UDP, which does not use TCP Nagle.

`StandardSocketOptions.IP_MULTICAST_TTL` is only valid for datagram-oriented IP sockets; do not try to set it on a TCP socket.

### 15.2. Data Type Must Also Match

`SocketOption<T>` lets the compiler check the value type. For example, `IP_MULTICAST_TTL` requires `Integer`, not `Boolean`; `IP_MULTICAST_IF` requires `NetworkInterface`, not a `String` interface name. If you have text input, parse/validate before calling `setOption`.

## 16. Program E — Verifying Option Errors

Save **`OptionValidationDemo.java`**:

```java
import java.net.*;
import java.nio.channels.*;

public final class OptionValidationDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel udp =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            boolean badTtl = false, badBigTtl = false;
            boolean badBuffer = false, unsupported = false;

            try {
                udp.setOption(StandardSocketOptions.IP_MULTICAST_TTL, -1);
            } catch (IllegalArgumentException e) {
                badTtl = true;
            }
            try {
                udp.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 256);
            } catch (IllegalArgumentException e) {
                badBigTtl = true;
            }
            try {
                udp.setOption(StandardSocketOptions.SO_SNDBUF, -1);
            } catch (IllegalArgumentException e) {
                badBuffer = true;
            }
            try {
                udp.setOption(StandardSocketOptions.TCP_NODELAY, true);
            } catch (UnsupportedOperationException e) {
                unsupported = true;
            }

            System.out.println("negativeTtlRejected=" + badTtl);
            System.out.println("ttl256Rejected=" + badBigTtl);
            System.out.println("negativeSendBufferRejected=" + badBuffer);
            System.out.println("tcpNoDelayOnUdpRejected=" + unsupported);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OptionValidationDemo.java
java OptionValidationDemo
```

**Verified stdout:**

```text
negativeTtlRejected=true
ttl256Rejected=true
negativeSendBufferRejected=true
tcpNoDelayOnUdpRejected=true
```

Key takeaway: TTL values must be in `0..255`. For an invalid negative send buffer size, the provider rejects it. `TCP_NODELAY` is not supported by a UDP channel. **Avoid depending on exact exception messages**; test based on exception types.

## 17. UDP Datagrams Are Not Like a TCP Byte Stream

**A major misconception:** Both UDP `DatagramChannel` and TCP `SocketChannel` use `ByteBuffer`, yet they have different semantics.

### 17.1. TCP Has a Continuous Byte Stream

If a TCP sender writes 5 bytes and the receiver uses a 3-byte buffer, the remainder of the byte stream **remains available for subsequent reads**. You must use framing to determine application message boundaries.

### 17.2. UDP Has Datagram Boundaries

`DatagramChannel.receive(dst)` receives **one datagram**. If the datagram is 5 bytes but `dst` only has 3 bytes remaining, the excess part of the datagram **is discarded** per the API. A subsequent `receive` call will not automatically receive the leftover 2 bytes of the previous datagram.

```text
Datagram #1 = H E L L O, receiver buffer 3
receive #1  = H E L      remaining L O of the datagram is discarded

Datagram #2 = Z
receive #2  = Z          not L O
```

**A large `SO_RCVBUF` does not fix a destination `ByteBuffer` that is too small.** The OS receive buffer and the application's `ByteBuffer.remaining` are two separate limits.

## 18. Program F — Clearly Observing UDP Datagram Truncation

Save **`UdpDatagramBoundaryDemo.java`**:

```java
import java.net.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;

public final class UdpDatagramBoundaryDemo {
    static String receiveUntil(DatagramChannel ch, ByteBuffer b)
            throws Exception {
        long deadline = System.nanoTime() + 2_000_000_000L;
        while (System.nanoTime() < deadline) {
            b.clear();
            SocketAddress remote = ch.receive(b);
            if (remote != null) {
                b.flip();
                byte[] part = new byte[b.remaining()];
                b.get(part);
                return new String(
                        part, StandardCharsets.US_ASCII);
            }
            Thread.sleep(2);
        }
        throw new IllegalStateException("No datagram");
    }

    public static void main(String[] args) throws Exception {
        try (DatagramChannel receiver =
                     DatagramChannel.open(StandardProtocolFamily.INET);
             DatagramChannel sender =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {

            receiver.bind(new InetSocketAddress(
                    InetAddress.getLoopbackAddress(), 0));
            receiver.configureBlocking(false);
            SocketAddress address = receiver.getLocalAddress();

            int count = sender.send(ByteBuffer.wrap(
                    "HELLO".getBytes(StandardCharsets.US_ASCII)),
                    address);
            String first = receiveUntil(receiver,
                    ByteBuffer.allocate(3));

            int next = sender.send(ByteBuffer.wrap(
                    "Z".getBytes(StandardCharsets.US_ASCII)),
                    address);
            String second = receiveUntil(receiver,
                    ByteBuffer.allocate(8));

            System.out.println("sendFirst=" + count);
            System.out.println("firstReceived=" + first);
            System.out.println("sendSecond=" + next);
            System.out.println("secondReceived=" + second);
            System.out.println("firstDatagramTruncated=" +
                    first.equals("HEL"));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 UdpDatagramBoundaryDemo.java
java UdpDatagramBoundaryDemo
```

**Verified stdout on loopback:**

```text
sendFirst=5
firstReceived=HEL
sendSecond=1
secondReceived=Z
firstDatagramTruncated=true
```

### 18.1. Why Does This Differ from "Partial TCP Write"?

The UDP sender sends **one datagram** `HELLO` of 5 bytes. The receiver using a 3-byte buffer sees only `HEL`; the two bytes `LO` are discarded per `receive` semantics. The next datagram `Z` remains independent.

With TCP, partial reads are normal and unread bytes remain in the stream; with UDP, a truncated datagram **cannot be reassembled by the next `receive` call** once discarded.

### 18.2. Why Does the Code Use Non-Blocking Receive and a Deadline?

The example should not block indefinitely if an environment blocks UDP loopback. `configureBlocking(false)` makes `receive` return `null` when no datagram is ready; `receiveUntil` polls until a short deadline and then errors. `Thread.sleep` here is solely for this test program, not a high-performance server design.

### 18.3. The True Limit Is Byte Length

When a UDP body is UTF-8, the application must avoid cutting mid-character; yet even with ASCII `HELLO`, truncation loses data. Enforce byte counts/MTU/payload limits per protocol. Do not think increasing `SO_RCVBUF` lets you transmit arbitrarily large datagrams.

## 19. Multicast: Group Address Differs from Local Interface

IP multicast sends **a datagram to a group address** for hosts that have joined the group according to network capabilities.

`MulticastChannel.join(group, netIf)` takes two pieces of information:

- `group`: multicast address, e.g., `239.255.10.17` (IPv4).
- `netIf`: specific `NetworkInterface` on the local machine to join/receive on.

`IP_MULTICAST_IF` also takes a `NetworkInterface`, but primarily selects the **outgoing interface** when sending multicast. **Setting the outgoing interface does not automatically join the group.**

### 19.1. How to Choose a Network Interface

Use `NetworkInterface.getNetworkInterfaces()` and then check:

- `isUp()` — the interface is active.
- `supportsMulticast()` — the interface is reported by the platform as multicast-capable.
- `isLoopback()` — whether it is loopback.
- `getInterfaceAddresses()` — whether it has an IPv4/IPv6 address matching the group.
- Filter by product requirements (Wi‑Fi/Ethernet/VPN/container) rather than arbitrarily picking the first NIC.

On some machines/cloud zones, no suitable interface exists. **Never fabricate an interface name like "eth0" or "en0" and assume every machine has it.**

### 19.2. IPv4 and IPv6 Protocol Families

`DatagramChannel.open(StandardProtocolFamily.INET)` creates an IPv4 channel; `INET6` creates an IPv6 channel when supported by the runtime.

Java `MulticastChannel` states there is no guarantee an IPv6 channel can join/receive an IPv4 group, or vice versa. Choose a protocol family matching the group address. In IPv6-restricted environments, opening `INET6` may fail.

### 19.3. Wildcard Bind Before Join

Java 17 documentation recommends:

1. Open `DatagramChannel` with the appropriate `ProtocolFamily`.
2. Set `SO_REUSEADDR=true` **before bind** so multiple group members can bind the same address/port when allowed by the OS.
3. Bind to the **wildcard address** and desired port (e.g., `new InetSocketAddress(port)`).
4. Choose `IP_MULTICAST_IF` if outgoing multicast is needed.
5. Call `join(group, netIf)` and retain the `MembershipKey`.
6. When finished, `key.drop()` and close the channel.

**If you bind to a specific address instead of wildcard, multicast reception may be implementation-specific.** Do not alter a multicast design to bind to `127.0.0.1` and conclude the group does not work.

## 20. MembershipKey and Group Lifecycle

`MulticastChannel.join(group,netIf)` returns a `MembershipKey`:

- `key.isValid()` checks whether the membership key is still valid.
- `key.drop()` leaves the group.
- Closing the channel also cancels memberships per lifecycle.
- One channel can join multiple groups if supported by the provider/OS.
- Rejoining the same group and interface per the API may return the existing key rather than creating unbounded duplicates.
- `join(group,interface,source)` supports source-specific multicast when the underlying platform supports source filtering; may throw `UnsupportedOperationException` if unsupported.
- `MembershipKey.block(source)`/`unblock(source)` also depend on source-filtering support; do not assume every network has IGMPv3/MLDv2.

### 20.1. Membership Is Not a Security Boundary

Any participant compatible with the network configuration can send datagrams to the group. Multicast UDP does not inherently provide TLS, authentication, or reliable delivery. For sensitive data, you need a protocol verifying sender, integrity, encryption, or a more suitable transport mechanism.

### 20.2. Do Not Use IP_MULTICAST_LOOP for Access Control

`IP_MULTICAST_LOOP` only concerns whether multicast packets loop back, with OS-dependent semantics. It does not authenticate users, block unknown senders, or replace network ACLs/firewalls.

## 21. Program G — Conditionally Joining an IPv4 Multicast Group

Save **`MulticastInterfaceDemo.java`**:

```java
import java.net.*;
import java.nio.channels.*;
import java.util.*;

public final class MulticastInterfaceDemo {
    public static void main(String[] args) throws Exception {
        Enumeration<NetworkInterface> interfaces =
                NetworkInterface.getNetworkInterfaces();
        NetworkInterface candidate = null;

        while (interfaces != null && interfaces.hasMoreElements()) {
            NetworkInterface ni = interfaces.nextElement();
            if (!ni.isUp() ||
                !ni.supportsMulticast() ||
                ni.isLoopback()) continue;

            for (InterfaceAddress address : ni.getInterfaceAddresses()) {
                if (address.getAddress() instanceof Inet4Address) {
                    candidate = ni;
                    break;
                }
            }
            if (candidate != null) break;
        }

        boolean found = candidate != null;
        System.out.println("candidateFound=" + found);

        if (!found) {
            System.out.println("joinAttempted=false");
            System.out.println("joinSucceeded=not-applicable");
            return;
        }

        try (DatagramChannel dc =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
            dc.bind(new InetSocketAddress(0));
            dc.setOption(StandardSocketOptions.IP_MULTICAST_IF, candidate);
            dc.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);

            InetAddress group =
                    InetAddress.getByName("239.255.10.17");
            boolean succeeded = false;

            try {
                MembershipKey key = dc.join(group, candidate);
                succeeded = key.isValid();
                key.drop();
            } catch (java.io.IOException |
                     UnsupportedOperationException e) {
                succeeded = false;
            }

            System.out.println("joinAttempted=true");
            System.out.println("joinSucceeded=" + succeeded);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 MulticastInterfaceDemo.java
java MulticastInterfaceDemo
```

**Observed stdout on the test machine:**

```text
candidateFound=true
joinAttempted=true
joinSucceeded=true
```

**Do not hardcode this stdout set for every machine.** On CI/containers without a qualifying IPv4 interface, the program may print:

```text
candidateFound=false
joinAttempted=false
joinSucceeded=not-applicable
```

If an interface exists but OS/network policy denies joining, `joinSucceeded` may be `false`. The program only tests membership and drops it; it **does not transmit multicast packets onto the network**. This is a more constrained capability probe than arbitrarily sending broadcast/multicast onto a corporate network.

### 21.1. Why Is `supportsMulticast()==true` Not Enough by Itself?

That is a platform-reported flag; it does not guarantee firewalls, routers, Wi‑Fi APs, VLANs, Docker bridges, or VPNs will carry multicast from another host. Integration tests on the product's actual network path are required.

## 22. SO_REUSEPORT: Constant Presence Is Guaranteed, OS Support Is Not

`SO_REUSEPORT` was added in **Java 9**. It is a `Boolean` option allowing some platforms to share the same address and port among multiple sockets.

- TCP: typically involves multiple listening sockets on the same address/port.
- UDP: typically allows multiple sockets to bind the same address/port.
- How incoming packets/connections are distributed depends on the OS/kernel.
- Requirements around same user/process, privileges, bind address, option timing, or load-balancing behavior can differ.
- Java does not promise identical semantics across Linux, macOS, Windows, and custom providers.
- On the test machine, `DatagramChannel.supportedOptions().contains(SO_REUSEPORT)==false`; that is why **you must not call `setOption` unconditionally**.

### 22.1. What to Do When Unsupported?

- If `SO_REUSEPORT` is merely an optimization: skip the optimization with logging/metrics.
- If port sharing is a mandatory requirement: fail configuration explicitly, or change architecture to a single listener/dispatcher.
- Do not use `SO_REUSEADDR` as a full substitute because the two options have different semantics.
- Do not try binding the same random port in production to "check"; design explicit capability checks and separate environment tests.

## 23. Program H — OptionalReusePortDemo.java

```java
import java.net.*;
import java.nio.channels.*;

public final class OptionalReusePortDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel udp =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            boolean supported = udp.supportedOptions().contains(
                    StandardSocketOptions.SO_REUSEPORT);
            boolean enabled = false;

            if (supported) {
                udp.setOption(StandardSocketOptions.SO_REUSEPORT, true);
                enabled = Boolean.TRUE.equals(
                        udp.getOption(StandardSocketOptions.SO_REUSEPORT));
            }

            udp.bind(new InetSocketAddress(0));

            System.out.println("supported=" + supported);
            System.out.println("enabledWhenSupported=" +
                    (!supported || enabled));
            System.out.println("bound=" +
                    (udp.getLocalAddress() != null));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OptionalReusePortDemo.java
java OptionalReusePortDemo
```

**Verified stdout on Windows/JDK test:**

```text
supported=false
enabledWhenSupported=true
bound=true
```

### 23.1. Explaining the Expression `!supported || enabled`

This checks: "If the OS/channel advertised support, setting/getting the option succeeded; if unsupported, the code **deliberately skipped** it." Thus `enabledWhenSupported=true` when `supported=false` **does not mean `SO_REUSEPORT` was enabled**.

A real application should log separately:

- `supported`,
- `enabled` if supported,
- bind/use-case status,
- backend config requiring fallback or fail-fast.

### 23.2. Do Not Guess from OS Name

Check capability on the actual channel. The OS and JDK version are part of diagnostic context, but native policy/driver/runtime/container ultimately govern behavior.

## 24. AsynchronousSocketChannel: Which Options Actually Exist?

`AsynchronousSocketChannel` (Java 7+) is an asynchronous TCP stream channel, not a multicast/UDP channel.

The standard options described in Java 17 docs include:

- `SO_SNDBUF`, `SO_RCVBUF`,
- `SO_KEEPALIVE`,
- `SO_REUSEADDR`,
- `TCP_NODELAY`.

Implementation-specific options may exist, but **`SO_LINGER` and `IP_MULTICAST_IF` are not in the promised standard list** for `AsynchronousSocketChannel`. Applications should always check `supportedOptions()` before relying on optional capabilities.

### 24.1. Options Before or After Connect?

Some socket options can be set before connect; others only make sense when the connection is in the right state. Safe approach:

- Options affecting bind/reuse: set before bind/connect.
- Options like `TCP_NODELAY`/`SO_KEEPALIVE`: check support, set as required.
- Remember `connect`/I/O can still fail even if `setOption` succeeded.
- Do not use `setOption` as a "peer reachable" test.

## 25. Program I — AsyncSocketOptionDemo.java

Save **`AsyncSocketOptionDemo.java`**:

```java
import java.net.*;
import java.nio.channels.*;

public final class AsyncSocketOptionDemo {
    public static void main(String[] args) throws Exception {
        try (AsynchronousSocketChannel client =
                     AsynchronousSocketChannel.open()) {
            client.setOption(StandardSocketOptions.SO_KEEPALIVE, true);
            client.setOption(StandardSocketOptions.TCP_NODELAY, true);

            System.out.println("keepAlive=" +
                    client.getOption(StandardSocketOptions.SO_KEEPALIVE));
            System.out.println("noDelay=" +
                    client.getOption(StandardSocketOptions.TCP_NODELAY));
            System.out.println("supportsLinger=" +
                    client.supportedOptions().contains(
                            StandardSocketOptions.SO_LINGER));
            System.out.println("supportsMulticast=" +
                    client.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_IF));
            System.out.println("connected=" +
                    (client.getRemoteAddress() != null));
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AsyncSocketOptionDemo.java
java AsyncSocketOptionDemo
```

**Verified stdout:**

```text
keepAlive=true
noDelay=true
supportsLinger=false
supportsMulticast=false
connected=false
```

`connected=false` is expected: opening a channel and setting socket options **does not automatically connect** to a remote host. `supportsLinger=false` is characteristic of the tested runtime and aligns with the asynchronous socket's standard option set; do not take every `SocketChannel` option and apply it blindly to `AsynchronousSocketChannel`.

## 26. IPv4 and IPv6 Cannot Be Merged into One Unconditional Config

### 26.1. ProtocolFamily Must Match the Group Address

For an IPv4 group, prefer:

```java
DatagramChannel ch =
        DatagramChannel.open(StandardProtocolFamily.INET);
```

For an IPv6 group, prefer:

```java
DatagramChannel ch =
        DatagramChannel.open(StandardProtocolFamily.INET6);
```

These are illustrative snippets; each channel must be closed. A runtime might not support `INET6`. Joining an IPv4 multicast group from an IPv6 channel is implementation-specific.

### 26.2. Outgoing Interface and NIC Scope

IPv6 multicast is often sensitive to **interface/scope**: the same group address on different interfaces may not correspond to the same reception scope. Choose the right `NetworkInterface` and check OS/network topology.

### 26.3. IPv6 TTL Is Actually Hop Limit

The API uses the common name `IP_MULTICAST_TTL`, but for IPv6 it sets the hop limit. Do not treat TTL/hop count as a guarantee that multicast reaches every router within that hop count; policies/firewalls/network equipment can still block it.

## 27. Program J — FamilyCapabilitiesDemo.java

```java
import java.net.*;
import java.nio.channels.*;

public final class FamilyCapabilitiesDemo {
    public static void main(String[] args) throws Exception {
        try (DatagramChannel ipv4 =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            System.out.println("ipv4Opened=" + ipv4.isOpen());
            System.out.println("ipv4Multicast=" +
                    ipv4.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_IF));
        }

        boolean ipv6 = false;
        boolean ipv6Multicast = false;
        try (DatagramChannel ch =
                     DatagramChannel.open(StandardProtocolFamily.INET6)) {
            ipv6 = ch.isOpen();
            ipv6Multicast = ch.supportedOptions().contains(
                    StandardSocketOptions.IP_MULTICAST_IF);
        } catch (UnsupportedOperationException |
                 java.io.IOException e) {
            // IPv6 is unavailable in the current environment.
        }

        System.out.println("ipv6Available=" + ipv6);
        System.out.println("ipv6MulticastWhenAvailable=" +
                (!ipv6 || ipv6Multicast));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FamilyCapabilitiesDemo.java
java FamilyCapabilitiesDemo
```

**Observed stdout on JDK/Windows QA:**

```text
ipv4Opened=true
ipv4Multicast=true
ipv6Available=true
ipv6MulticastWhenAvailable=true
```

On runtimes without IPv6, `ipv6Available` may be `false`. `ipv6MulticastWhenAvailable=true` when IPv6 is unavailable simply means the logic **skipped checking the IPv6-dependent capability**. It does not prove the machine has IPv6 multicast.

### 27.1. IPv6 Availability Is Not Enough to Send/Receive Multicast

Successfully opening an `INET6` channel does not prove the network has IPv6 multicast routes, interface support, group join permissions, or router multicast traversal. Controlled integration tests on the target infrastructure are required.

## 28. SO_REUSEADDR and Multicast: Standard Configuration Order

When multiple receivers need to register for a multicast group on the same port:

```java
try (DatagramChannel dc =
             DatagramChannel.open(StandardProtocolFamily.INET)) {
    dc.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    dc.bind(new InetSocketAddress(5000));  // wildcard + port.
    dc.setOption(StandardSocketOptions.IP_MULTICAST_IF, netIf);

    InetAddress group = InetAddress.getByName("239.255.10.17");
    MembershipKey key = dc.join(group, netIf);
    try {
        // Read UDP datagrams per bounded protocol.
    } finally {
        key.drop();
    }
}
```

**This is an illustrative snippet**; `netIf` must be a valid `NetworkInterface` supporting IPv4 multicast; port `5000` might already be in use; no receive loop is implemented to avoid blocking and test conflicts. For a runnable local demo, use `MulticastInterfaceDemo` above.

### 28.1. Why Is Wildcard Bind Important?

Java `MulticastChannel` notes that binding to a specific address can make multicast reception **implementation-specific**. Use wildcard when you want to receive datagrams sent to the group, and then check membership/interface/port.

### 28.2. Setting Options After Bind May Have No Effect

Java docs state that changing `SO_REUSEADDR` and `SO_REUSEPORT` after bind does not alter their effect on the bind. Therefore, set them before bind. Do not try to "fix" a bind failure by setting the option after `bind` failed and expecting the previous operation to retry automatically.

### 28.3. Source-Specific Multicast Is Optional

`dc.join(group,netIf,source)` depends on IGMPv3/MLDv2, OS, and protocol family. If the platform does not support source filtering, the API may throw `UnsupportedOperationException`. The design must have an explicit fallback or report missing capability rather than assuming filtering was applied.

## 29. Platform Differences to Check Layer by Layer

| Difference Layer | Example | Verification Method |
| --- | --- | --- |
| OS socket API | Linux/Windows/macOS bind/reuse differ | Integration tests on deployed OS |
| JDK/runtime | Providers return different option sets | `supportedOptions()`, Java version |
| Java target | `SO_REUSEPORT` added in Java 9 | `javac --release 17` / source compatibility |
| Protocol family | IPv4 vs IPv6 | `StandardProtocolFamily.INET`/`INET6` |
| Network interfaces | Wi‑Fi/Ethernet/VPN/virtual NICs | `NetworkInterface` enumeration |
| Container/network namespace | Host NIC not visible inside container | Inspect interfaces inside runtime |
| Cloud platform | Multicast/broadcast may not be routed | Check network policy, test real network |
| Firewall/ACL | Group/UDP traffic blocked | Firewall rules, metrics, captures |
| Application socket type | TCP/UDP/listener/async | Only set supported options |
| Buffer sizing | OS adjusts/clamps size | `getOption` then measure throughput |
| Multicast scope | TTL/hop-limit, IGMP/MLD | Test group routing and membership |
| Source-specific multicast | OS lacks filter support | Catch `UnsupportedOperationException`, test capability |
| Permissions | Disallows broadcast/binding privileged port | Catch exceptions, deployment policy |
| QoS | `IP_TOS` ignored/rewritten | Network measurements; do not promise SLAs |
| Receive loopback | `IP_MULTICAST_LOOP` system-dependent | Test on exact NIC + OS |

### 29.1. Do Not Hardcode Interface Names

Names like `eth0`, `en0`, `Wi-Fi`, `Ethernet` are not cross-platform standards. Select by attributes and config. If an interface name comes from operator input, use `NetworkInterface.getByName(...)` and check for `null`/`isUp()/supportsMulticast()` before setting.

### 29.2. Do Not Hardcode SO_REUSEPORT Support from OS Name

There are differences across kernels, system policies, JDK builds, and socket types. Runtime `supportedOptions` testing is more reliable than guessing solely from "Linux" or "Windows."

### 29.3. Do Not Confuse Multicast/Broadcast with Guaranteed Discovery

Multicast discovery can be blocked by VLAN isolation, Wi‑Fi APs, container bridging, and firewalls even when local join succeeds. If a product needs reliable discovery over the Internet or cloud, consider an appropriate registry/discovery service rather than treating multicast as universal connectivity.

## 30. When an Option Is Unsupported: Fallback or Fail-Fast?

Set policy based on option importance:

**Performance-only options** like `TCP_NODELAY` or `SO_SNDBUF`:
- If unsupported and the app remains functionally correct, you can use the default and log/emit metrics.
- If performance is a mandatory SLA, test performance and fail configuration deliberately.

**Options affecting network correctness**, such as choosing the right multicast interface or family:
- If unable to join the right group/interface, report failure rather than faking success.
- If an IPv6 group is unsupported, do not silently switch to an IPv4 group without corresponding config/protocol support.

**Options available only on certain OSes**, such as `SO_REUSEPORT`:
- If a multi-listener architecture is strictly required, fail fast or change the design.
- If optional, skip and continue with a single listener.

### 30.1. Exceptions You May Encounter

| Exception | Common Cause |
| --- | --- |
| `UnsupportedOperationException` | Option not supported by channel/provider |
| `IllegalArgumentException` | Value out of range (TTL -1/256, negative size...), or invalid type/value |
| `ClosedChannelException` | Channel closed before get/set option |
| `IOException`/`SocketException` | OS cannot fulfill request |
| `UnsupportedAddressTypeException` | Incompatible address/protocol family combination |
| `IllegalArgumentException` on join | Group is not multicast or incompatible family |
| `UnsupportedOperationException` on source-specific join | Platform does not support source filtering |
| `SecurityException` | Security policy restricts operation, if present in environment |
| `UnknownHostException` | Group/hostname fails DNS resolution when using hostnames |

**Do not catch everything and continue as if it were set successfully.** If the option is important, log category + config and stop, or use a verified fallback.

## 31. Difference Between "Option Accepted" and "Network Works as Expected"

Even when:

```java
dc.setOption(StandardSocketOptions.IP_MULTICAST_LOOP, true);
System.out.println(dc.getOption(
        StandardSocketOptions.IP_MULTICAST_LOOP)); // true
```

this still **does not prove a local receiver has received a multicast packet**. Many other conditions remain:

- Suitable interface and working route/IGMP/MLD.
- Group with the right family, scope, and port.
- Receiver bound to wildcard with a still-valid membership.
- Firewall/router/AP/VPN not dropping packets.
- No socket receive buffer overflow.
- Sufficient application datagram buffer space.
- Appropriate OS loopback semantics and provider behavior.
- An actual sender transmitting to the right destination and outgoing interface.

### 31.1. Readable Options vs. Packet Captures

`getOption` reads socket-layer configuration. To verify along the network path, you need end-to-end tests, packet statistics, packet captures in authorized environments, and no secret data sent. Do not infer QoS from a single boolean.

### 31.2. Diagnostic Logs Need Privacy

You may log the option name, whether it is supported, actual buffer size, protocol family, authorized interface name, and exception category. Do not automatically log payloads, tokens, or host credentials; personal IP addresses may be protected data depending on the product.

## 32. Testing Properly: Unit, Integration, and Deploy QA

### 32.1. Unit Tests

Verify logic:

- If `supportedOptions` lacks a mandatory option, return a configuration error.
- If an optional option is missing, skip and emit metrics.
- TTL outside `0..255` is rejected before setting.
- Do not send multicast without selecting the right network interface.
- Do not use `DatagramChannel` for `TCP_NODELAY`.
- Do not misinterpret receiving a small UDP datagram when the destination buffer truncates it.
- Distinguish IPv4/IPv6 and missing candidate NICs.

### 32.2. Loopback Tests

- TCP options can be set/retrieved on the runtime.
- UDP unicast send/receive over loopback.
- Test datagram boundary/truncation with a small buffer.
- Verify option discovery and `UnsupportedOperation`.
- No need to send real multicast onto the LAN to test logic.

### 32.3. Multicast Integration Tests

- Select an actual NIC that is up and supports multicast.
- Set reuse before wildcard bind.
- Set `IP_MULTICAST_IF` for the sender when needed.
- Join the group and hold the `MembershipKey`.
- Send a small, bounded test payload with a unique test ID.
- Verify the receiver matches the right group/interface/port.
- Test `loop` true/false separately; do not assume identical semantics across OSes.
- Test IPv4/IPv6 separately with proper routing.
- Close/drop keys; do not leak resources.

**Do not run multicast integration tests on a production LAN without authorization**, as group traffic can affect other devices. Use a lab or staging environment with group addresses/ports assigned by the network team.

### 32.4. Deploy Checks

- Runtime has the right Java version.
- Whether containers have NIC/multicast support.
- Actual `SO_REUSEPORT` behavior.
- Firewalls, routes, VPNs, and IGMP snooping.
- Buffer limits/throughput fit the workload.
- Logs observing applied options and actual values.
- Not depending on a single OS-specific exception subclass.

## 33. QA Matrix of the 10 Runnable Programs

| Program | Primary Subject | Verified on JDK24 Windows |
| --- | --- | --- |
| `OptionCatalogDemo` | `NetworkChannel.supportedOptions` | TCP/UDP/async have different option sets; UDP `SO_REUSEPORT` false |
| `TcpOptionDemo` | `SocketChannel` | `TCP_NODELAY`/`KEEPALIVE`/`REUSEADDR` true; buffers positive |
| `ServerOptionsDemo` | `ServerSocketChannel` | `SO_REUSEADDR` before bind; loopback port assigned |
| `DatagramOptionsDemo` | `DatagramChannel` `INET` | Multicast TTL 1, LOOP true, BROADCAST true, `IP_TOS` in range |
| `OptionValidationDemo` | Invalid/unsupported options | TTL -1/256, negative SNDBUF, `TCP_NODELAY`-on-UDP rejected |
| `UdpDatagramBoundaryDemo` | UDP unicast loopback | 5-byte `HELLO` datagram truncated to `HEL` due to 3-byte buffer; `Z` datagram independent |
| `OptionalReusePortDemo` | `SO_REUSEPORT` gating | False on test Windows; skipped instead of failing |
| `AsyncSocketOptionDemo` | `AsynchronousSocketChannel` | `KEEPALIVE`/`NODELAY` true; no multicast/linger support in test |
| `MulticastInterfaceDemo` | NIC + multicast membership | Qualifying interface found, join/drop succeeded on test machine |
| `FamilyCapabilitiesDemo` | `INET` vs `INET6` | Both opened on test machine; not hardcoded for other runtimes |

The programs compile with `javac --release 17 -encoding UTF-8`, without requiring Internet access. The tests use loopback or local group join; they do not send broadcast/multicast onto a real LAN. Environment values such as `reusePortOnUdp=false` and `joinSucceeded=true` **are only results on the test machine**, not Java API guarantees.

### 33.1. What Not to Assert

- Socket send buffer is always exactly 16384 just because `setOption(16384)` was called.
- A machine always has three network interfaces or a NIC named `eth0`.
- `SO_REUSEPORT` is always supported simply because the constant exists.
- Every OS receives multicast loopback when the option is `true`.
- Every machine has IPv6 and multicast routing.
- UDP datagrams are never lost or duplicated.
- Successful multicast join means every router will forward packets.
- All socket types support the same set of options.

## 34. Common Mistakes

1. Using `TCP_NODELAY` on UDP → unsupported option.
2. Using `IP_MULTICAST_TTL` on TCP → wrong channel type.
3. Not checking `supportedOptions` and calling `SO_REUSEPORT` everywhere.
4. Confusing `SO_REUSEADDR` and `SO_REUSEPORT` as having identical semantics.
5. Setting reuse options after `bind` and expecting retroactive changes.
6. Treating the requested buffer size as a value the OS must preserve literally.
7. Treating `SO_KEEPALIVE` as an application-layer heartbeat with short timeouts.
8. Unconditionally enabling `TCP_NODELAY` thinking it is always faster.
9. Enabling `SO_LINGER` on a non-blocking socket and relying on undefined close behavior.
10. Treating `IP_TOS` as guaranteed QoS.
11. Enabling `SO_BROADCAST` and sending to a multicast group, thinking the two concepts are the same.
12. Setting `IP_MULTICAST_IF` but forgetting `join(group,interface)` on the receiver.
13. Hardcoding interface name `eth0` for both Windows and macOS.
14. Binding a multicast receiver to a specific IP without checking wildcard behavior.
15. Opening `INET6` and joining an IPv4 group without checking support.
16. Assuming multicast TTL=1 always reaches every LAN host.
17. Assuming `IP_MULTICAST_LOOP=true` guarantees local packet reception.
18. Using `SO_RCVBUF` to mask a destination `ByteBuffer` that is too small for UDP `receive`.
19. Calling `DatagramChannel.receive` repeatedly to fetch truncated bytes from the previous datagram.
20. Failing to bound payload/frame/retries, causing DoS or memory pressure.
21. Failing to close `DatagramChannel`, `SocketChannel`, or `MembershipKey`.
22. Treating a multicast group as a secure/authenticated channel.
23. Treating default option values as fixed across OSes.
24. Copying Windows test stdout as a golden test for every machine.
25. Attributing `SO_REUSEPORT` to Java 7: it was actually added in Java 9.
26. Failing to distinguish "`setOption` returned successfully" from "the remote received the datagram."
27. Not checking exceptions when the OS denies privileged operations.
28. Using a performance option as an excuse to skip benchmarks/network metrics.

## 35. Hands-On Exercises

**Exercise 1.** Can `SocketOption<NetworkInterface>` accept a NIC name as a `String` directly? **No**; look up the specific `NetworkInterface`.

**Exercise 2.** Why doesn't `StandardSocketOptions` mean every option is supported? **Because socket type, provider, OS, and protocol family differ.**

**Exercise 3.** Name the method that checks which options a channel supports. **`supportedOptions()`**.

**Exercise 4.** `SO_SNDBUF` is set to 16384 but `get` returns 32768; is that a Java bug? **Not necessarily**; the option is a hint and the OS adjusts it.

**Exercise 5.** What mechanism does `TCP_NODELAY=true` disable? **TCP's Nagle algorithm**.

**Exercise 6.** Why not enable `NODELAY` for every system? **It can increase packet overhead; benchmarking is needed.**

**Exercise 7.** Does `SO_KEEPALIVE=true` guarantee detecting a dead peer in 2 seconds? **No**, timing is OS-dependent.

**Exercise 8.** How should `SO_LINGER` be used on a non-blocking channel? **Do not rely on undefined close behavior; use only with a clear reason, preferring blocking-mode semantics.**

**Exercise 9.** Does `SO_REUSEADDR` load-balance multiple TCP listeners like `SO_REUSEPORT`? **No**; semantics differ by OS.

**Exercise 10.** In which version did `SO_REUSEPORT` first appear? **Java 9**, not Java 7.

**Exercise 11.** `supportedOptions` returns `false` for `SO_REUSEPORT`. Should you set it anyway and catch/ignore all errors? **Check capability first; if optional, skip; if mandatory, fail configuration.**

**Exercise 12.** Is multicast IF a group address or a local NIC? **A local `NetworkInterface` for sending**; it does not join a group.

**Exercise 13.** What is the valid range for IPv4 multicast TTL? **`0..255`**.

**Exercise 14.** Does `TTL=1` guarantee a packet reaches machines on the same LAN? **No**; routing/firewalls/group membership also determine delivery.

**Exercise 15.** Does `IP_MULTICAST_LOOP=true` promise every local receiver sees the packet? **No**, semantics are system-dependent.

**Exercise 16.** Is joining an IPv4 multicast group from an IPv6 channel portable? **No**, choose the matching `ProtocolFamily`.

**Exercise 17.** Should a multicast receiver bind to wildcard or a specific address? **Wildcard is recommended**; a specific address may be implementation-specific.

**Exercise 18.** When multiple multicast receivers need to bind the same port, which option should be set before bind? **`SO_REUSEADDR=true`**, while still accounting for OS policy.

**Exercise 19.** Which method joins a group? **`DatagramChannel.join(group,netIf)`** via the `MulticastChannel` API.

**Exercise 20.** How do you leave a group? **`MembershipKey.drop()`** or closing the channel.

**Exercise 21.** Is source-specific multicast guaranteed to be supported on every OS? **No**, it may throw `UnsupportedOperationException`.

**Exercise 22.** Can you receive the remaining `LO` bytes of a `HELLO` UDP datagram truncated on the first `receive`? **No**, the excess of the datagram is discarded.

**Exercise 23.** Does a 3-byte TCP receive buffer permanently lose the remaining 2 bytes of a 5-byte stream? **No**, the TCP stream still holds the bytes for subsequent reads if the connection remains active.

**Exercise 24.** Is `SO_BROADCAST` used to join a multicast group? **No**, IPv4 broadcast differs from multicast.

**Exercise 25.** Does `IP_TOS=16` guarantee network priority at routers? **No**, it is only a hint.

**Exercise 26.** Should you rely on the exception message `"Connection refused"` to choose OS-specific logic? **No**; classify by exception/cause and connectivity state.

**Exercise 27.** Why not hardcode the first NIC in an enumeration? **Order/capabilities/routes vary; select by configuration and capability.**

**Exercise 28.** Does a successful local multicast join guarantee the cloud network supports group routing? **No**.

**Exercise 29.** If an optimization option is unsupported while the app remains correct, what behavior is appropriate? **Skip with logging/metrics or use the default.**

**Exercise 30.** If an option is a mandatory correctness requirement, what should you do? **Fail fast or use a verified explicit fallback; do not fake success.**

**Exercise 31.** In cross-platform tests, should you assert an exact `SO_RCVBUF` value? **No**, assert only contract invariants and measure the actual value separately.

**Exercise 32.** State why UDP multicast does not inherently guarantee confidentiality/authentication/reliability. **UDP multicast is datagram group delivery; there is no built-in TLS/ACK/app identity.**

## 36. Pre-Project Checklist

- [ ] Choose the right channel: TCP client/server, asynchronous TCP, UDP, or multicast.
- [ ] Use `supportedOptions()` before relying on an option.
- [ ] Use the right `SocketOption<T>` type (`Boolean`, `Integer`, `NetworkInterface`).
- [ ] Set `SO_REUSEADDR`/`SO_REUSEPORT` before bind if needed.
- [ ] Do not assume `SO_REUSEPORT` is available just because Java 17 defines the constant.
- [ ] Do not attribute `SO_REUSEPORT` to Java 7; the milestone is Java 9.
- [ ] Do not trust `SO_SNDBUF`/`SO_RCVBUF` to preserve exact requested sizes.
- [ ] Enable `TCP_NODELAY` only after understanding trade-offs and benchmarking.
- [ ] Do not use `SO_KEEPALIVE` instead of an application heartbeat.
- [ ] Do not rely on `SO_LINGER` on non-blocking sockets.
- [ ] With UDP, do not use TCP-specific options.
- [ ] With multicast, choose a `ProtocolFamily` matching the group.
- [ ] Check that `NetworkInterface` is up, supports multicast, and matches the IP family.
- [ ] Consider explicit outgoing `IP_MULTICAST_IF` on multi-NIC machines.
- [ ] Set TTL/hop limit for the right scope; do not use TTL in place of security.
- [ ] Do not treat `LOOP=true` as proof of reception.
- [ ] Bind wildcard and enable reuse before bind for multicast receivers when needed.
- [ ] Drop `MembershipKey` and close `DatagramChannel`.
- [ ] Do not assume source-filter multicast is supported.
- [ ] Do not use `SO_BROADCAST` instead of multicast join.
- [ ] Do not treat `IP_TOS` as guaranteed QoS.
- [ ] Ensure the UDP receive buffer can hold a full datagram you want to keep intact.
- [ ] Do not treat UDP like a TCP stream or TCP like message-oriented UDP.
- [ ] Test IPv4, IPv6, NICs, and VPN/container/cloud separately.
- [ ] Have a fallback or fail-fast for unsupported mandatory options.
- [ ] Bound datagram size, memory, bandwidth, and resource exhaustion.
- [ ] Do not send multicast/broadcast onto a production LAN for ad-hoc testing.
- [ ] Configure authentication/encryption if data is sensitive.
- [ ] Safely log supported/actual option values and failure categories.
- [ ] Ensure `--release 17` target in examples and CI.
- [ ] Use current public Java APIs; do not depend on JDK internal classes.

## 37. Official Java 17 Documentation

- [`StandardSocketOptions`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardSocketOptions.html): option list, typed values, system-dependent details, Java 9 milestone for `SO_REUSEPORT`.
- [`SocketOption<T>`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/SocketOption.html): option name and type.
- [`NetworkChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/NetworkChannel.html): `supportedOptions`, `getOption`, `setOption`, and `bind`.
- [`SocketChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/SocketChannel.html): stream sockets and standard TCP option list.
- [`ServerSocketChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/ServerSocketChannel.html): TCP listener options/bind.
- [`AsynchronousSocketChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousSocketChannel.html): asynchronous TCP option list.
- [`AsynchronousServerSocketChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousServerSocketChannel.html): asynchronous listener option list.
- [`DatagramChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html): UDP datagrams, IPv4/IPv6 family, multicast option list.
- [`MulticastChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MulticastChannel.html): joining/leaving groups, wildcard bind, `SO_REUSEADDR`, family/platform dependencies.
- [`MembershipKey`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MembershipKey.html): `isValid`/`drop`/source filtering.
- [`NetworkInterface`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/NetworkInterface.html): choosing a network interface by capability.
- [`StandardProtocolFamily`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardProtocolFamily.html): `INET`, `INET6`.
- [`DatagramSocket`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/DatagramSocket.html): comparing UDP, multicast, and platform dependencies.

**Summary:** Standard option names form a shared typed API, **without erasing the differences among TCP/UDP/multicast, OS, NIC, and Java version**. First choose the right channel/protocol family, check `supportedOptions()`, set options at the right time (especially before bind), read actual values if needed, and test real functionality in the target environment. `SO_REUSEPORT` is Java 9+ and may not be supported; `SO_SNDBUF`/`SO_RCVBUF` are only hints; `IP_MULTICAST_IF`, `TTL`, and `LOOP` do not create group membership or guarantee multicast delivery. On unreliable networks, you must add framing, validation, resource limits, and application-layer security.