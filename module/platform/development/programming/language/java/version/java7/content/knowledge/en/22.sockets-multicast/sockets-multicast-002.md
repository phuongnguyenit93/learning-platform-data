# Sockets and Multicast in Java: Querying Support via supportedOptions()

## 1. Goal and Practical Scenario

A Java service must run on Windows, Linux, and various container environments. It has TCP connection streams and a UDP multicast sender/receiver component. The developer wants to:

- Enable `TCP_NODELAY` for TCP connections when the socket supports it.
- Configure `SO_RCVBUF` to reduce the risk of overload when many UDP packets arrive.
- Set `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`, or `IP_MULTICAST_IF` when using multicast.
- Consider `SO_REUSEPORT` without **assuming** every OS/JDK supports it.
- Avoid using TCP options on UDP, or vice versa.
- Not treat the existence of an API named `setOption` as proof that every `SocketOption` is valid.

To discover **which socket options the current network object supports**, Java NIO.2 provides:

```java
Set<SocketOption<?>> options = channel.supportedOptions();
```

This is **illustrative code**: `channel` must be an already-created `NetworkChannel`, and you must import `java.net.SocketOption` and `java.util.Set`. On Java 9+, the `java.net` classes `Socket`, `ServerSocket`, and `DatagramSocket` also have `supportedOptions()` directly.

**Key point:** `supportedOptions()` returns the set of **capabilities advertised for that specific socket/channel**. This set can depend on the socket type, provider, operating system, and JDK version. It is not a list of "Java options that exist," not the result of checking actual network permissions, and **does not** guarantee that every value passed to `setOption` will be accepted or have a measurable effect.

This lesson clarifies how to query capabilities, the type model of `SocketOption<T>`, differences between TCP/UDP/multicast, checking before configuring, responding to errors, and running practical Java 17 tests **without needing to send packets over the network**.

The `NetworkChannel`, `SocketOption`, and `StandardSocketOptions` APIs have existed since **Java 7** and are still used today. The extension `java.net.Socket/ServerSocket/DatagramSocket.supportedOptions()` has existed since **Java 9**. The standalone example in this lesson compiles with `--release 17`.

## 2. `NetworkChannel` and the `supportedOptions()` Contract

`NetworkChannel` belongs to the `java.nio.channels` package and represents a channel bound to a network socket. It declares these methods:

| Method | Role | Key Thing to Remember |
| --- | --- | --- |
| `supportedOptions()` | Returns `Set<SocketOption<?>>` supported by the channel | Capability query; does not send packets or bind |
| `getOption(SocketOption<T>)` | Reads the current value of an option | Requires a valid option; may fail if unsupported or channel is closed |
| `setOption(SocketOption<T>,T)` | Requests setting an option | Type-safe in `T`; still must handle invalid values/I/O |
| `bind(SocketAddress)` | Binds local address | Some options may need to be set **before bind** |
| `getLocalAddress()` | Reads the bound address | Not an option lookup |
| `close()`, `isOpen()` | Manages channel lifecycle | `supportedOptions()` is specified to still return the set after the channel is closed |

Main `NetworkChannel` implementations:

- `SocketChannel`: TCP client/server-side connected stream channel.
- `ServerSocketChannel`: TCP listener accepting incoming connections.
- `DatagramChannel`: UDP unicast/broadcast/multicast depending on type and configuration.
- `AsynchronousSocketChannel`: stream socket with asynchronous I/O API.
- `AsynchronousServerSocketChannel`: asynchronous server socket.

`MulticastChannel` is a subinterface of `NetworkChannel`; `DatagramChannel` implements `MulticastChannel` to support joining multicast groups according to the contract and platform capabilities.

**There is no single invariant option list for all implementations.** For example, `IP_MULTICAST_TTL` makes sense for UDP multicast, not as a configuration option for a regular TCP `SocketChannel`.

### 2.1. Reading the Full Supported List

```java
try (DatagramChannel udp = DatagramChannel.open()) {
    for (SocketOption<?> option : udp.supportedOptions()) {
        System.out.println(option.name() + " : "
                + option.type().getSimpleName());
    }
}
```

This is an **illustrative snippet inside a method handling `IOException`**, requiring imports for `DatagramChannel` and `SocketOption`. `name()` returns the option name, and `type()` returns the value type's class. Do not rely on the iteration order of a `Set` being stable; if you need readable, diffable output, **sort by name**.

### 2.2. Use `contains` Instead of String Comparison

```java
if (udp.supportedOptions().contains(
        StandardSocketOptions.IP_MULTICAST_TTL)) {
    // Can consider getOption/setOption for TTL.
}
```

This is an illustrative snippet with `udp` of type `DatagramChannel` and `StandardSocketOptions` imported. Use **the exact `SocketOption` constant** rather than `option.name().equals("IP_MULTICAST_TTL")`:

- Avoids typos/mismatched option names.
- Preserves the `SocketOption<Integer>` type information.
- Avoids confusing a standard option with a similarly named provider-defined option.
- The compiler catches type errors at `setOption` calls.

**Do not mutate or add options to the returned set.** `supportedOptions` is capability metadata; adding a `SocketOption` to an application-owned collection does not give the socket additional native features.

### 2.3. `supportedOptions` Remains Queryable After Close

Per the `NetworkChannel` contract, calling `supportedOptions()` **after the channel is closed still returns the set of supported options**. This differs from `getOption` or `setOption`: calling them on a closed channel may throw `ClosedChannelException`.

Therefore:

```java
Set<SocketOption<?>> saved = channel.supportedOptions();
channel.close();
boolean same = channel.supportedOptions().equals(saved);
```

This is an **illustrative snippet** with `channel` declared as `NetworkChannel` inside a method handling `IOException`. It checks **capability metadata** and does not mean a closed channel can still be used for configuration or communication.

## 3. `SocketOption<T>` and Option Data Types

`SocketOption<T>` is an interface representing a socket option; `T` denotes **the data type of the option's value**. The API has:

```java
String name();
Class<T> type();
```

Common types:

| Option Constant | Type `T` | Brief Meaning |
| --- | --- | --- |
| `StandardSocketOptions.TCP_NODELAY` | `Boolean` | Enable/disable Nagle's mechanism on TCP |
| `StandardSocketOptions.SO_KEEPALIVE` | `Boolean` | Enable/disable OS TCP keep-alive |
| `StandardSocketOptions.SO_REUSEADDR` | `Boolean` | Local address reuse rules, system-dependent |
| `StandardSocketOptions.SO_REUSEPORT` | `Boolean` | Port reuse when supported by system; since Java 9 |
| `StandardSocketOptions.SO_BROADCAST` | `Boolean` | Allow UDP broadcast transmission, not multicast |
| `StandardSocketOptions.SO_RCVBUF` | `Integer` | Receive buffer capacity hint in bytes |
| `StandardSocketOptions.SO_SNDBUF` | `Integer` | Send buffer capacity hint in bytes |
| `StandardSocketOptions.SO_LINGER` | `Integer` | Wait time when closing some sockets with unsent data |
| `StandardSocketOptions.IP_TOS` | `Integer` | IP Type of Service; meaning depends on network/platform |
| `StandardSocketOptions.IP_MULTICAST_TTL` | `Integer` | TTL for IP multicast datagrams |
| `StandardSocketOptions.IP_MULTICAST_LOOP` | `Boolean` | Configure multicast loopback |
| `StandardSocketOptions.IP_MULTICAST_IF` | `NetworkInterface` | Interface for sending multicast datagrams |

Not every option in this table is supported by every object. The table only lists **the API types and meanings of standard constants**.

### 3.1. The Compiler Helps Catch Type Mismatches

```java
SocketOption<Boolean> delay = StandardSocketOptions.TCP_NODELAY;
SocketOption<Integer> ttl = StandardSocketOptions.IP_MULTICAST_TTL;
SocketOption<NetworkInterface> outgoing =
        StandardSocketOptions.IP_MULTICAST_IF;
```

This is an illustrative snippet requiring imports for `SocketOption`, `StandardSocketOptions`, and `NetworkInterface`. A call like:

```java
tcp.setOption(StandardSocketOptions.TCP_NODELAY, Boolean.TRUE);
```

is valid for the **`Boolean` type**, but still requires the TCP channel to support it and be in a suitable state. Conversely, passing an `Integer` to `TCP_NODELAY` violates the generic type and is caught by the compiler in strongly typed Java code.

### 3.2. Correct Data Type Is Not Enough for Valid Configuration

`SocketOption<Integer>` does not mean any integer is valid:

- `IP_MULTICAST_TTL` has a specified TTL range; you cannot pass a negative or huge number and expect acceptance.
- Buffer sizes must obey provider/OS constraints; the actual size may be adjusted.
- `SO_LINGER` has specific semantics for negative vs. non-negative values.
- `IP_TOS` useful values depend on the protocol and network.

Thus checking `supportedOptions().contains(option)` only answers **whether the option name is supported**, not "is the value you chose always valid."

## 4. Differences Among TCP, TCP Server, and UDP/Multicast

| Object | Typically Relevant Options | Do Not Assume |
| --- | --- | --- |
| `SocketChannel` | `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `SO_REUSEADDR` | Has every option of `DatagramChannel` |
| `ServerSocketChannel` | `SO_RCVBUF`, `SO_REUSEADDR` and others depending on implementation | TCP listener can configure `TCP_NODELAY` on the listening channel itself |
| `DatagramChannel` | `SO_SNDBUF`, `SO_RCVBUF`, `SO_BROADCAST`, `SO_REUSEADDR`, `IP_MULTICAST_IF/TTL/LOOP` | Supports `TCP_NODELAY` or every network capability |
| `AsynchronousSocketChannel` | Options suitable for stream sockets and provider | Can set IP multicast options just because the class name has "socket" |
| `AsynchronousServerSocketChannel` | Options suitable for TCP listeners and provider | Has the exact same option set as `AsynchronousSocketChannel` |

Actual sets **may contain extended options** beyond `StandardSocketOptions`. For example, a system might expose detailed TCP keep-alive options or OS-specific socket handling. Do not hardcode the count or names of all elements without verification.

### 4.1. `SocketChannel` and `TCP_NODELAY`

`TCP_NODELAY` applies to TCP stream sockets. Check before configuring:

```java
if (tcp.supportedOptions().contains(
        StandardSocketOptions.TCP_NODELAY)) {
    boolean original =
            tcp.getOption(StandardSocketOptions.TCP_NODELAY);
    tcp.setOption(StandardSocketOptions.TCP_NODELAY, true);
    boolean effective =
            tcp.getOption(StandardSocketOptions.TCP_NODELAY);
    System.out.println("TCP_NODELAY effective = " + effective);
    tcp.setOption(StandardSocketOptions.TCP_NODELAY, original);
}
```

This is an **illustrative snippet** with an open `tcp` of type `SocketChannel` and a method handling `IOException`. Reading the value back can confirm configuration intent, but **does not** prove an application will have lower latency. For request/response protocols, also measure throughput, packetization, and CPU usage.

### 4.2. `ServerSocketChannel` Has a Separate Listener Role

A listening server socket **is not the same** as a specific connected TCP socket. `TCP_NODELAY` affects a TCP connection, not a default setting you simply invoke directly on every server listener.

When you need to configure each accepted connection:

```java
try (ServerSocketChannel listener = ServerSocketChannel.open()) {
    // listener.bind(...) in a context with proper permissions and address.
    SocketChannel accepted = listener.accept();
    if (accepted != null) {
        try (accepted) {
            if (accepted.supportedOptions().contains(
                    StandardSocketOptions.TCP_NODELAY)) {
                accepted.setOption(
                        StandardSocketOptions.TCP_NODELAY, true);
            }
        }
    }
}
```

This is **illustrative code, not standalone runnable**: you must bind the listener to a suitable address before `accept` and handle `IOException`; if no connection arrives, `accept()` in blocking mode can wait. Do not use this snippet as an automated test without a client.

### 4.3. `DatagramChannel` and Multicast Options

UDP multicast has specialized options:

- `IP_MULTICAST_IF` — selects the **outgoing network interface** for multicast datagrams.
- `IP_MULTICAST_TTL` — adjusts **TTL/hop-limit** per the option contract.
- `IP_MULTICAST_LOOP` — enables/adjusts loopback of multicast datagrams per platform.
- `SO_REUSEADDR` — often considered when multiple processes want to bind the address/port used for multicast, with OS-dependent semantics.
- `SO_RCVBUF` — relates to the receive buffer; does not guarantee zero packet loss if the application processes slowly.

`SO_BROADCAST` relates to **UDP broadcast**, not joining a multicast group. Even though it sits on `DatagramChannel`, do not use `SO_BROADCAST` as a "multicast enable flag."

### 4.4. `SO_REUSEPORT` and Availability

`StandardSocketOptions.SO_REUSEPORT` has existed since **Java 9** and does not exist in Java 7/8. Do not assume this option is provided on every OS or every socket type. Before designing multiple listeners on the same port, you need to:

1. Check `supportedOptions().contains(SO_REUSEPORT)` **on the exact socket**.
2. Configure at the right time, typically **before `bind`**.
3. Handle `setOption`, `bind`, and permission/OS restrictions.
4. Actually test traffic distribution behavior and application consistency.

**`SO_REUSEADDR` is not synonymous with `SO_REUSEPORT`**; the semantics of both are platform-dependent. Presence in `supportedOptions` is not enough to guarantee that binding multiple sockets to the same port behaves identically on every machine.

## 5. Check Before Configuring, Without Swallowing Errors

A useful generic helper:

```java
static <T> boolean setWhenAvailable(
        NetworkChannel channel, SocketOption<T> option, T value)
        throws IOException {
    if (!channel.supportedOptions().contains(option)) {
        return false; // Option absent: caller decides fallback.
    }
    channel.setOption(option, value);
    return true;
}
```

This is an illustrative method to place inside a Java class, importing `NetworkChannel`, `SocketOption`, and `IOException`. It returns `false` only when the option **is not listed**; errors from `setOption` still propagate, avoiding the situation of reporting "unsupported" to mask parameter, permission, or closed-socket errors.

Example using the helper:

```java
boolean configured = setWhenAvailable(
        udp, StandardSocketOptions.IP_MULTICAST_LOOP, true);
if (!configured) {
    // Per application policy: warn or reject multicast feature.
}
```

This is an illustrative snippet with `udp` as an open `DatagramChannel`, and the method handling `IOException`. Choose `true`/`false` only after understanding loopback semantics and product needs; do not set flags arbitrarily just because they are supported.

### 5.1. The Question: "Mandatory or Optional?"

Before writing `if (supported) set...`, classify the **business requirement**:

- **Optimization option**: such as buffer tunables or `TCP_NODELAY`. If unsupported, you can skip **and record** for telemetry.
- **Mandatory feature**: such as a communication mechanism requiring a specific multicast interface. If unsupported or unconfigurable, **fail fast** instead of running in a state that violates the contract.
- **Security/distribution risk**: such as port reuse. If the option is missing, do not silently switch to another port-opening approach with different semantics without approval.

The decision when unsupported may be fallback, disabling a feature, or failing configuration. **No single policy fits every option.**

### 5.2. Do Not Catch Only `UnsupportedOperationException`

A `setOption` call can fail for other reasons:

```java
try {
    udp.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
} catch (UnsupportedOperationException ex) {
    // Provider/socket does not support the option.
} catch (IllegalArgumentException ex) {
    // Invalid value.
} catch (java.nio.channels.ClosedChannelException ex) {
    // Wrong channel lifecycle: already closed.
} catch (IOException ex) {
    // I/O error interacting with the system.
}
```

This is an illustrative snippet inside a method with `udp` and corresponding imports. Depending on the API, other conditions such as access permissions may throw appropriate exceptions. Do not lump everything into "option unsupported": permission and lifecycle errors can be operational incidents that must be reported seriously.

### 5.3. `getOption` Is Not an Unfailable Read Either

`getOption` can also throw `UnsupportedOperationException`, `ClosedChannelException`, or `IOException`. One call to `supportedOptions()` returning `true` does not guarantee the channel stays open afterward; another thread might close the channel right before the read.

**Preflight checks do not replace error handling at the actual operation.**

## 6. Multicast: Checking Options Does Not Mean Joining a Group Succeeds

This is a distinction to maintain in the *Sockets and Multicast* chapter.

`DatagramChannel` can implement `MulticastChannel` and list `IP_MULTICAST_TTL`. However, to **receive datagrams sent to a group**, the application also needs a different flow:

1. Verify a **valid multicast group address** and protocol family (IPv4 or IPv6).
2. Choose an existing, suitable `NetworkInterface`; verify state/capabilities per OS and network conditions.
3. Create a `DatagramChannel` for the appropriate protocol family.
4. Consider bind/reuse options, typically configured **before bind** when needed.
5. Bind the local address/port per the target.
6. Call `channel.join(groupAddress, networkInterface)` to join the group; retain the `MembershipKey` and manage drop/close.
7. Send/receive datagrams and handle timeouts, packet loss, network routing, firewalls, TTL, and loopback per contract.
8. Close the channel to release resources when done.

`supportedOptions()` only answers **which options the socket exposes**; it **does not verify** that routers will forward multicast, firewalls allow traffic, the NIC supports the group, or a `join(...)` call is guaranteed to succeed.

### 6.1. Option Types vs. Joining a Group

| API/Concept | What Does It Do? |
| --- | --- |
| `supportedOptions()` | Discovers options advertised by the channel itself |
| `setOption(IP_MULTICAST_IF, iface)` | Selects the interface for sending multicast datagrams |
| `setOption(IP_MULTICAST_TTL, ttl)` | Sets the TTL for multicast datagrams |
| `setOption(IP_MULTICAST_LOOP, flag)` | Configures multicast loopback handling |
| `channel.join(group, iface)` | Requests joining a group on an interface and returns a `MembershipKey` if successful |
| `MembershipKey.drop()` | Leaves the membership represented by the key |
| `channel.send(buffer, destination)` | Sends a datagram to a destination address |
| `channel.receive(buffer)` | Receives a datagram if available; may block depending on mode |

**Calling `setOption(IP_MULTICAST_IF,...)` is not calling `join`.** A multicast-only sender may need to select an outgoing interface without necessarily joining the group to receive. A multicast receiver needs a membership model and an appropriate bind address.

### 6.2. IPv4/IPv6 Must Be Chosen Correctly

`DatagramChannel.open(StandardProtocolFamily.INET)` requests an IPv4 channel; `INET6` requests IPv6 if supported by the system. Per the API contract, if the family is unsupported by the provider/OS, `open(family)` may throw `UnsupportedOperationException` or an appropriate I/O error.

If you want to join an IPv6 group, do not rely solely on a default `DatagramChannel.open()` and assume the protocol family will fit. Choose deliberately and handle errors. Do not treat an IPv4 multicast address as an IPv6 group simply because both contain the word "multicast."

### 6.3. Checking `NetworkInterface` Is Only a Preparatory Step

If an application needs a specific interface, it can use `NetworkInterface.getByName(name)` or interface discovery APIs; then check `iface != null` and `iface.supportsMulticast()` as appropriate, along with operational status and matching address family.

However, **`supportsMulticast() == true` does not prove the network path to the group works**. There are still firewalls, switches/routers, and membership configurations.

### 6.4. TTL and Loopback Are Not Measures of Network Connectivity

`TTL=1` is often chosen to keep multicast scope local, but it does not replace topology analysis. Multicast loopback affects how sent packets are handled in the local host environment; it does not mean every process can receive them or that all packets are delivered.

To prove multicast works, you need an **end-to-end test with sender/receiver and a suitable network**, not just `getOption(IP_MULTICAST_TTL)==1`.

## 7. Option Timing: Before Bind, Before Connect, and After Open

Even if an option is supported, **configuration timing** can matter:

- `SO_REUSEADDR` and `SO_REUSEPORT` usually need to be set **before bind** to take effect as expected. Changing them after bind may not alter the behavior of an already-bound address.
- `SO_RCVBUF`/`SO_SNDBUF` are buffer-size adjustment requests; the OS may clamp or round them. Some implementations have timing constraints.
- `TCP_NODELAY` can generally be configured on an open stream socket; actual effect must be measured.
- `IP_MULTICAST_TTL`, `IP_MULTICAST_LOOP`, and `IP_MULTICAST_IF` serve multicast datagrams and have provider-specific conditions.

Example of binding with a capability check:

```java
try (DatagramChannel udp = DatagramChannel.open()) {
    if (udp.supportedOptions().contains(
            StandardSocketOptions.SO_REUSEADDR)) {
        udp.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    }
    udp.bind(new java.net.InetSocketAddress(0));
    // Configure and use per product contract.
}
```

This is an illustrative snippet inside a method handling `IOException`. `new InetSocketAddress(0)` asks the OS to pick an ephemeral port. Neither sending nor joining multicast occurs here; it merely shows a bind-related option configured **before bind** when supported.

### 7.1. Buffer Size Is a Request, Not a Resource Guarantee

`SO_SNDBUF`/`SO_RCVBUF` return an `Integer` in bytes, but can be adjusted by the OS. Therefore, when optimizing UDP throughput:

1. Set the desired value (valid, per requirements).
2. Read back via `getOption`.
3. Measure dropped packets, throughput, latency, queues, and memory.
4. Do not treat the read-back value alone as proof that the application will not lose packets.

Some operating systems may adjust sizes larger or smaller. `supportedOptions` does not provide the maximum possible byte size.

### 7.2. Keep-Alive Is Not an Instant Connection Checker

If `SO_KEEPALIVE` is supported and enabled, the OS may probe the peer periodically after an idle interval per platform policy; it is not an application heartbeat with a fixed deadline. Do not assume `setOption(SO_KEEPALIVE,true)` means every dead connection is detected within seconds.

## 8. Java 7 and Modern Java: Choose the Right API, Avoid Legacy Traps

### 8.1. On NIO Channels

Since **Java 7**, you can directly use:

```java
SocketChannel tcp = SocketChannel.open();
Set<SocketOption<?>> options = tcp.supportedOptions();
```

This is an illustrative snippet; imports and closing the channel are required. No extra module is needed just to call `supportedOptions` on a standard `NetworkChannel`.

### 8.2. On `java.net.Socket`, `ServerSocket`, and `DatagramSocket`

Since **Java 9**, traditional socket classes have a direct option API using `SocketOption<T>`:

```java
try (Socket socket = new Socket()) {
    Set<SocketOption<?>> options = socket.supportedOptions();
    if (options.contains(StandardSocketOptions.TCP_NODELAY)) {
        socket.setOption(StandardSocketOptions.TCP_NODELAY, true);
    }
}
```

This is an illustrative snippet inside a method handling `IOException`; no TCP connection has been made yet. `Socket.supportedOptions()` is not an API from Java 7. Similar code can be used on `ServerSocket` and `DatagramSocket` with their respective options.

### 8.3. Do Not Use the Deprecated `jdk.net.Sockets` API in New Code

The `jdk.net` module previously provided `jdk.net.Sockets.supportedOptions(Class<?>)` for `java.net` classes. In modern Java, this utility is **deprecated**, and `supportedOptions(Class)` is marked for removal.

In modern Java source code, use **`socket.supportedOptions()`** directly (Java 9+) or **`channel.supportedOptions()`** on `NetworkChannel`. New designs should not depend on deprecated `jdk.net.Sockets` helpers just to probe options.

### 8.4. Extended Options Are Platform-Dependent Data

Some JDKs/OSes return additional options outside the `StandardSocketOptions` constants, such as detailed TCP keep-alive options. Extended options may belong to `jdk.net.ExtendedSocketOptions` or internal implementations.

Safe approach:

- If the application only needs a **standard option**, check the exact `StandardSocketOptions` constant.
- If you deliberately need an **extended option**, manage module availability, JDK version, and explicit fallbacks.
- Do not parse option name strings and cast values arbitrarily for everything.
- Do not assume an option present on machine A exists on machine B.
- Do not try to set every option in the list; some may be read-only or require special privileges/contexts.

**Practical Special Note:** The main APIs in this lesson are all currently applicable. Deprecated utilities are mentioned only to **avoid using them** in new designs, not as solutions to follow.

## 9. Standalone Java 17+ Example — Discovering TCP/UDP/Async and Checking Options

This program does not send network packets, does not bind public ports, does not connect to the Internet, and does not join multicast groups. It only:

1. Opens `SocketChannel` (TCP), `ServerSocketChannel`, IPv4 `DatagramChannel`, `AsynchronousSocketChannel`, and `AsynchronousServerSocketChannel`.
2. Calls `supportedOptions()` on each channel, printing the count and sorted name list for TCP/UDP.
3. Uses `SocketOption.name()/type()` to display value types.
4. Checks `TCP_NODELAY` on TCP, `IP_MULTICAST_TTL` on UDP, and that the multicast option is **absent** on the TCP channel in the test environment.
5. For supported options, calls `setOption`/`getOption` with the right type and restores the original value.
6. When an option is unsupported, verifies `getOption` throws `UnsupportedOperationException` in the test case.
7. Closes the channel and confirms `supportedOptions()` still returns metadata afterward.
8. Opens `Socket`, `ServerSocket`, and `DatagramSocket` from `java.net` to illustrate the direct query API available since Java 9.
9. Uses assertions to catch broken expectations; closes all resources via `try-with-resources`.

**Do not hardcode option counts or extended names as success criteria.** The returned list varies by OS/JDK; the test only verifies API concepts and example support conditions.

Create **`SupportedOptionsDemo.java`**:

```java
import java.io.IOException;
import java.net.DatagramSocket;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketOption;
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.AsynchronousServerSocketChannel;
import java.nio.channels.AsynchronousSocketChannel;
import java.nio.channels.DatagramChannel;
import java.nio.channels.NetworkChannel;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.util.Set;

public final class SupportedOptionsDemo {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void display(String kind, NetworkChannel channel) {
        Set<SocketOption<?>> options = channel.supportedOptions();
        System.out.println(kind + " option count = " + options.size());
        System.out.println(kind + " options sorted = "
                + options.stream().map(SocketOption::name).sorted().toList());
    }

    private static void tryTcpOption(SocketChannel tcp) throws IOException {
        SocketOption<Boolean> option = StandardSocketOptions.TCP_NODELAY;
        if (!tcp.supportedOptions().contains(option)) {
            System.out.println("TCP_NODELAY unavailable = true");
            return;
        }
        boolean before = tcp.getOption(option);
        tcp.setOption(option, !before);
        boolean changed = tcp.getOption(option);
        check(changed != before, "TCP_NODELAY did not change");
        tcp.setOption(option, before);
        System.out.println("TCP_NODELAY changed and restored = true");
    }

    private static void tryMulticastOption(DatagramChannel udp)
            throws IOException {
        SocketOption<Integer> option = StandardSocketOptions.IP_MULTICAST_TTL;
        if (!udp.supportedOptions().contains(option)) {
            System.out.println("multicast TTL unavailable = true");
            return;
        }
        int before = udp.getOption(option);
        udp.setOption(option, 1);
        int now = udp.getOption(option);
        check(now == 1, "IP_MULTICAST_TTL not applied");
        udp.setOption(option, before);
        System.out.println("multicast TTL=1 roundtrip = true");
    }

    public static void main(String[] args) throws Exception {
        Set<SocketOption<?>> saved;
        DatagramChannel postClose;
        try (SocketChannel tcp = SocketChannel.open();
             ServerSocketChannel server = ServerSocketChannel.open();
             DatagramChannel udp = DatagramChannel.open(StandardProtocolFamily.INET);
             AsynchronousSocketChannel asyncTcp =
                     AsynchronousSocketChannel.open();
             AsynchronousServerSocketChannel asyncServer =
                     AsynchronousServerSocketChannel.open()) {
            display("TCP", tcp);
            display("UDP", udp);
            System.out.println("TCP_NODELAY type = "
                    + StandardSocketOptions.TCP_NODELAY.type().getSimpleName());
            System.out.println("IP_MULTICAST_IF type = "
                    + StandardSocketOptions.IP_MULTICAST_IF.type().getSimpleName());
            System.out.println("TCP supports TCP_NODELAY = "
                    + tcp.supportedOptions().contains(StandardSocketOptions.TCP_NODELAY));
            System.out.println("UDP supports IP_MULTICAST_TTL = "
                    + udp.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_TTL));
            System.out.println("TCP supports IP_MULTICAST_TTL = "
                    + tcp.supportedOptions().contains(
                            StandardSocketOptions.IP_MULTICAST_TTL));
            System.out.println("server supports SO_RCVBUF = "
                    + server.supportedOptions().contains(StandardSocketOptions.SO_RCVBUF));
            System.out.println("async TCP options available = "
                    + !asyncTcp.supportedOptions().isEmpty());
            System.out.println("async server options available = "
                    + !asyncServer.supportedOptions().isEmpty());

            tryTcpOption(tcp);
            tryMulticastOption(udp);
            if (!tcp.supportedOptions().contains(
                    StandardSocketOptions.IP_MULTICAST_TTL)) {
                try {
                    tcp.getOption(StandardSocketOptions.IP_MULTICAST_TTL);
                    throw new AssertionError(
                            "Unsupported option unexpectedly succeeded");
                } catch (UnsupportedOperationException expected) {
                    System.out.println(
                            "unsupported TCP getOption rejected = true");
                }
            }

            saved = Set.copyOf(udp.supportedOptions());
            postClose = udp;
        }
        check(postClose.supportedOptions().equals(saved),
                "closed options changed");
        System.out.println("options after channel close = true");

        try (Socket socket = new Socket();
             ServerSocket server = new ServerSocket();
             DatagramSocket datagram =
                     new DatagramSocket((java.net.SocketAddress) null)) {
            System.out.println("Socket direct options available = "
                    + !socket.supportedOptions().isEmpty());
            System.out.println("ServerSocket direct options available = "
                    + !server.supportedOptions().isEmpty());
            System.out.println("DatagramSocket direct options available = "
                    + !datagram.supportedOptions().isEmpty());
        }
        System.out.println("checks = PASS");
    }
}
```

Compile and run with **JDK 17 or later**:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 SupportedOptionsDemo.java
java SupportedOptionsDemo
```

### 9.1. Exact Stdout of a Verified Run

Below is the output from an actual compilation and run on Windows/JDK 17. **The option list, counts, and some true/false values are platform-specific data**, not stdout guaranteed to be identical on every machine.

```text
TCP option count = 11
TCP options sorted = [IP_TOS, SO_KEEPALIVE, SO_LINGER, SO_OOBINLINE, SO_RCVBUF, SO_REUSEADDR, SO_SNDBUF, TCP_KEEPCOUNT, TCP_KEEPIDLE, TCP_KEEPINTERVAL, TCP_NODELAY]
UDP option count = 9
UDP options sorted = [IP_DONTFRAGMENT, IP_MULTICAST_IF, IP_MULTICAST_LOOP, IP_MULTICAST_TTL, IP_TOS, SO_BROADCAST, SO_RCVBUF, SO_REUSEADDR, SO_SNDBUF]
TCP_NODELAY type = Boolean
IP_MULTICAST_IF type = NetworkInterface
TCP supports TCP_NODELAY = true
UDP supports IP_MULTICAST_TTL = true
TCP supports IP_MULTICAST_TTL = false
server supports SO_RCVBUF = true
async TCP options available = true
async server options available = true
TCP_NODELAY changed and restored = true
multicast TTL=1 roundtrip = true
unsupported TCP getOption rejected = true
options after channel close = true
Socket direct options available = true
ServerSocket direct options available = true
DatagramSocket direct options available = true
checks = PASS
```

### 9.2. Why Do Extended Names Appear?

In the test environment, names such as `SO_OOBINLINE`, `TCP_KEEPIDLE`, `TCP_KEEPINTERVAL`, `TCP_KEEPCOUNT`, and `IP_DONTFRAGMENT` appeared in the option set. **Do not use 11 and 9 as assertion thresholds on other machines.** An implementation may add, omit, or expose a different set of extended options.

The printed names are **runtime metadata**. Not every name there should or can be set to an arbitrary value; when designing a feature around a specific option, read that option's contract and test the actual get/set operations with error handling.

### 9.3. Why Test `TCP_NODELAY` Without Connecting?

The program aims to verify **option configuration on an open TCP socket**, not to measure network behavior. `SocketChannel.open()` creates an unconnected channel. The tested provider allows getting/setting `TCP_NODELAY` on this channel.

The fact that the setter and getter work does not prove future connections will have better performance; drawing conclusions about TCP latency requires end-to-end benchmarks with a real protocol and workload.

### 9.4. Why Does `IP_MULTICAST_TTL` Appear on UDP?

A `DatagramChannel` opened with `INET` is an IP datagram channel, suitable for multicast when the environment supports it. In the test run, `IP_MULTICAST_TTL` was in `supportedOptions()`; the code read the initial value, set `TTL=1`, verified via `getOption`, and then restored it.

**No packets were sent** and **no group was joined**. This only tests socket option capability and operation.

### 9.5. Why Check an Unsupported Option on TCP?

Because `TCP` did not list `IP_MULTICAST_TTL`, the code deliberately tried `tcp.getOption(IP_MULTICAST_TTL)` and verified `UnsupportedOperationException`. This clearly shows that a valid constant in `StandardSocketOptions` may still **not be supported by a specific channel type**.

This check is guarded by `!supportedOptions().contains(...)` so it does not enforce a non-portable assumption. If another provider has unusual characteristics, the test does not assume it must have the exact same option set as Windows.

### 9.6. Why Check After Closing the Channel?

`supportedOptions()` is a query of **the advertised capability set**, which per the Java API still works after close. The test saves a snapshot of the UDP set, closes the channel via `try-with-resources`, and compares the result.

This does not mean `getOption` and `setOption` still work. After close, those are I/O/configuration operations on a non-open channel and may be rejected with `ClosedChannelException`.

### 9.7. Why Include `Socket`, `ServerSocket`, and `DatagramSocket`?

Socket classes in `java.net` have had `supportedOptions()` directly since Java 9. The program prints the availability of the option sets on these three objects to illustrate the modern API, avoiding dependence on the deprecated `jdk.net.Sockets` utilities.

Do not mistake three unconnected/unbound constructors for a complete networking program; the goal is **capability introspection**, not performing communication.

### 9.8. Limitations of the Example

The runtime environment must allow creating the relevant channels/sockets and have IPv4 for `DatagramChannel.open(INET)`. A runtime that restricts network permissions or lacks a protocol family may throw an error when opening. The option list and the behavior of some setters also depend on provider/OS differences.

The program fails the test if an advertised capability fails the provider's verification operation in the fixture. That is an **environment signal to investigate**, not a reason to hardcode the option list.

## 10. From Capability Discovery to Safe Production Configuration

A system should proceed step by step:

```text
Business goal: need to configure option X
        |
        v
Select the right socket/channel type and protocol family
        |
        v
Open socket/channel, determine ownership
        |
        v
supportedOptions().contains(X) ?
        |
        +-- No --> fallback or report missing mandatory feature
        |
        +-- Yes --> check value, configuration timing, permissions
                       |
                       v
                  setOption(X, value)
                       |
                       +-- Exception --> report error/rollback/conditional fallback
                       |
                       +-- Success --> getOption(X) if confirmation needed
                                            |
                                            v
                                  Test actual network behavior
```

The diagram only describes the **decision flow**; having the OS/provider accept `setOption` does not yet guarantee the network behaves as expected.

### 10.1. Optional Optimization vs. Mandatory Feature

For example, if `SO_RCVBUF` does not reach the desired size, the application might continue running while monitoring packet drops. By contrast, if a product requires multicast over a specific interface and selecting `IP_MULTICAST_IF` fails, continuing to send on the default interface could send data to the wrong place. Only the application knows which fallbacks are permitted.

### 10.2. Reading Back Is Only One Verification Step

For quantitative options like buffer sizes, `getOption` can return an effective value adjusted by the OS. Throughput correctness must not be inferred from the getter alone; you must measure real load, errors, dropped packets, latency, and ultimate availability.

### 10.3. Collecting Useful Telemetry

In multi-machine environments, you can log once at startup:

- Java version and OS.
- Socket/channel type and protocol family.
- Whether **mandatory** options are present.
- Which **optimization** options were enabled or skipped.
- Requested values and read-back values (when meaningful).
- Configuration errors and fallback policy.
- Which multicast/broadcast/reuse-port features were actually tested.

Do not log or publicly transmit sensitive network addresses, interfaces, topology, or configurations unless necessary. Do not log the entire option set for every packet — it is relatively static metadata over the socket lifecycle, and repeated logging wastes resources.

## 11. Limitations That `supportedOptions()` Cannot Resolve

| Question to Answer | Can `supportedOptions()` Answer It? | What Else Is Needed? |
| --- | --- | --- |
| Does the object support option name X? | **Yes**, via `contains(X)` | Check on the exact socket/channel |
| Is value X=Y valid? | **No** | Follow option docs and handle `setOption` |
| Can the option be changed after bind? | **Not completely** | Read contract and configure at the right time |
| Does the OS adjust buffer size? | **No** | `getOption` after setter; measure in practice |
| Does the network support multicast on a specific interface? | **No** | Check NIC, join, firewall, routing, sender/receiver test |
| Can two processes bind the same port? | **No** | Configure before bind, test `bind` and OS semantics |
| Does the TCP connection work? | **No** | `connect`/`accept` and real I/O |
| Is UDP dropping packets? | **No** | Sequence numbers, counters, monitoring, end-to-end measurement |
| Is the socket open? | **No** | `isOpen`, while handling races |
| Does an option improve performance? | **No** | Benchmark with the right workload |
| Is the option set fixed across JDKs/OSes? | **No** | Runtime introspection in the target environment |
| Does joining a multicast group succeed? | **No** | `join(group, iface)` and handle I/O |
| Does an option require special privileges? | **No** | Read docs/provider, check exceptions and permissions |
| Is every option in the set settable? | **No** | Some options are read-only or have runtime-dependent behavior |

**The supported set is a condition for choosing a configuration path, not proof of every operational condition.**

## 12. Errors and Exceptions to Distinguish

| Error/Situation | When Can It Occur? | Suggested Response |
| --- | --- | --- |
| `UnsupportedOperationException` | Option not supported by socket/channel; or unsupported family/provider | Feature fallback or reject per contract |
| `IllegalArgumentException` | Value invalid for the option | Fix configuration; do not retry the same value |
| `ClosedChannelException` | Channel already closed during get/set/bind | Fix lifecycle management |
| `IOException` | System I/O or network error | Report cause, conditional retry |
| `SecurityException` | Access restricted in environments enforcing it | Do not bypass permissions; report configuration |
| `NullPointerException` | `null` option name per API contract; in some cases `null` value may be valid | Do not pass `null` name; read docs for values |
| `AlreadyBoundException` | Attempting to bind an already-bound socket/channel | Fix bind lifecycle; do not solve by tweaking options arbitrarily |
| `UnsupportedAddressTypeException` | Incompatible address type | Choose matching protocol family/address |
| `FileSystemAlreadyExistsException` | Not a socket-options issue | Do not confuse other resource errors with socket capabilities |
| `BindException`/`SocketException` | Bind or actual network operation failed | Check port, permissions, OS, interface, and policy |

You do not need to catch all exceptions in every snippet; catch **the types with clear recovery actions**, and let the rest propagate to the management layer. Avoid `catch (Exception) { }` that ignores failure and continues as if configuration succeeded.

### 12.1. Check-Then-Act Still Has a Race

If thread A calls `supportedOptions()` and thread B closes the channel before A calls `setOption()`, the option set may still report "supported," yet the configuration call fails. Do not treat a capability preflight as a transaction locking the socket state.

### 12.2. Do Not Treat Every Error as "Option Unsupported"

An `IOException` while setting an option differs from `UnsupportedOperationException`. For instance, an OS refusing a buffer adjustment or a closed channel needs distinct error reporting; faking a fallback by assuming "unsupported" can hide a lifecycle bug or missing system permissions.

## 13. Exercises and Answers

### Exercise 1 — Querying Capability

To find out whether a `DatagramChannel` supports multicast TTL, which API should you use?

**Answer:** `udp.supportedOptions().contains(StandardSocketOptions.IP_MULTICAST_TTL)`. This checks the option on the channel itself, not an end-to-end multicast test.

### Exercise 2 — TCP and UDP

A TCP `SocketChannel` is created successfully. Can you infer that it supports `IP_MULTICAST_TTL` because it is a constant in `StandardSocketOptions`?

**Answer:** No. The constant existing in Java only describes an option type; each channel supports its own set. UDP multicast and TCP are two different types.

### Exercise 3 — Getter and Setter

After `supportedOptions` includes `SO_RCVBUF`, the program calls `setOption(SO_RCVBUF, 10_000_000)`. Is `getOption` guaranteed to return exactly `10,000,000`?

**Answer:** No. Buffer sizes can be clamped or rounded by the OS. Read back after setting if needed, and measure real load.

### Exercise 4 — Type-Safety

Is `StandardSocketOptions.IP_MULTICAST_LOOP` of type `SocketOption<Boolean>` or `SocketOption<Integer>`?

**Answer:** `SocketOption<Boolean>`. TTL is `SocketOption<Integer>`; outgoing interface is `SocketOption<NetworkInterface>`.

### Exercise 5 — Java 7 and Java 9

Can you call `SocketChannel.supportedOptions()` in Java 7? Can you use `new Socket().supportedOptions()` with Java 7 source?

**Answer:** The first is possible because `NetworkChannel` has existed since Java 7. The second is **not**, because the direct `supportedOptions` API on `java.net.Socket` was added in Java 9.

### Exercise 6 — After Close

A channel is closed. Can `supportedOptions()` still be called? Is `getOption()` guaranteed to work?

**Answer:** Per the `NetworkChannel` contract, `supportedOptions()` still returns the set after close. `getOption`/`setOption` depend on an open channel and may throw `ClosedChannelException`.

### Exercise 7 — Multicast Join

`IP_MULTICAST_TTL` is in the supported set. Does that prove sender and receiver have joined the group and packets cross routers?

**Answer:** No. You need interface configuration, `join` on the receiver, proper binding, appropriate firewall/routing, and real send/receive testing.

### Exercise 8 — SO_BROADCAST

Does enabling `SO_BROADCAST` on UDP automatically make the socket a member of a multicast group?

**Answer:** No. Broadcast and multicast are different. Group membership is managed via `MulticastChannel.join` and `MembershipKey` when appropriate.

### Exercise 9 — Capability Detected, Set Failed

`supportedOptions.contains(option) == true`, yet `setOption` throws `IllegalArgumentException`. Should you conclude "option unsupported"?

**Answer:** No. The option may be supported while the value is invalid. Fix validation; do not conflate value errors with unsupported errors.

### Exercise 10 — SO_REUSEPORT

Should `SO_REUSEPORT` be enabled unconditionally on every machine running JDK 17?

**Answer:** No. This option was added in Java 9, and support/semantics depend on the OS/provider and socket type. Check on the instance, set before bind when needed, handle errors, and test the actual bind workflow.

### Exercise 11 — Extended Options

The list printed on Linux contains several options not seen on Windows. Is Java broken?

**Answer:** Not necessarily. `supportedOptions()` may return standard options plus extended options provided by the implementation/platform. Do not hardcode the element count.

### Exercise 12 — Generic Return Type

Why does the code use `Set<SocketOption<?>>` instead of `Set<SocketOption<Boolean>>`?

**Answer:** Because a channel can have options of multiple value types: `Boolean`, `Integer`, `NetworkInterface`. The `?` wildcard represents a heterogeneous set, while each constant's generic type keeps getters/setters type-safe.

### Exercise 13 — Choosing a Network Interface

If multicast is required on NIC `eth0` and that interface is not found, should you pick an arbitrary interface and send anyway?

**Answer:** Not if the contract requires a specific NIC. Fail informatively or apply an intentionally designed fallback; do not send data over an unexpected NIC.

### Exercise 14 — Default TTL

`getOption(IP_MULTICAST_TTL)` returns `1` on one machine. Can you hardcode that the default on every OS/JDK is 1?

**Answer:** Not from a single observation. Read the contract/provider and explicitly configure the desired value when appropriate, while handling errors and system limits.

### Exercise 15 — Introspection and Actual Behavior

A channel reports `TCP_NODELAY` as supported and `setOption` succeeds. Is that enough to conclude throughput or latency will always improve?

**Answer:** No. It depends on the protocol, packet sizes, workload, and network. Benchmark end-to-end.

### Exercise 16 — Do Not Use Deprecated Utilities

In Java 17, to query options on a `DatagramSocket`, should you use `jdk.net.Sockets.supportedOptions(DatagramSocket.class)` or `datagram.supportedOptions()`?

**Answer:** Use `datagram.supportedOptions()` directly. The `jdk.net.Sockets` utility is deprecated and is not the modern solution for new code.

### Exercise 17 — Configuring Before Bind

`SO_REUSEADDR` is present in the set. Why is setting it before `bind` often important?

**Answer:** Because its semantics/effect may be applied by the OS at bind time; changing it after bind may not produce the desired effect. Checking support does not replace choosing the right timing.

### Exercise 18 — Safe Testing

Why does the complete example only toggle TTL and `TCP_NODELAY` without sending multicast to a real address?

**Answer:** The goal of the lesson is **querying support and testing option getters/setters**, not testing multicast infrastructure. Sending or joining a group can require network policies and affect the network; integration tests must use an authorized environment with explicit sender/receiver and cleanup.

## 14. Checklist for Adopting supportedOptions in Applications

- [ ] Choose the right type: `SocketChannel`, `ServerSocketChannel`, `DatagramChannel`, or async channel.
- [ ] On Java 7 use `NetworkChannel.supportedOptions`; on `java.net.Socket` use the direct API from Java 9.
- [ ] Query on the **actual instance**, not a guessed set based on class name.
- [ ] Use `contains(StandardSocketOptions.X)` instead of comparing option name strings.
- [ ] Respect `SocketOption<T>` and use the right `Boolean`/`Integer`/`NetworkInterface` type.
- [ ] Handle unsupported cases per **product policy**: fallback, disable, or fail fast.
- [ ] Do not confuse a supported option with every value being valid.
- [ ] Do not confuse get/set option with verifying bind, connect, multicast join, or network reachability.
- [ ] Distinguish `TCP_NODELAY` and `SO_KEEPALIVE` for TCP from `IP_MULTICAST_*` for UDP multicast.
- [ ] Remember `SO_BROADCAST` does not join a multicast group.
- [ ] Read the contract and choose the right configuration timing, especially reuse options before bind.
- [ ] For buffer sizes, read back the effective value and measure workload; do not trust the setter to guarantee exact capacity.
- [ ] For `SO_REUSEPORT`, check runtime support and handle Java version/OS differences.
- [ ] Verify IPv4/IPv6 family and a suitable network interface before joining a group.
- [ ] Handle `UnsupportedOperationException`, `IllegalArgumentException`, `ClosedChannelException`, and `IOException` semantically.
- [ ] Do not treat `supportedOptions()` after close as a sign the channel is still usable.
- [ ] Do not hardcode counts/names of extended options from one machine's stdout.
- [ ] Do not depend on deprecated `jdk.net.Sockets` in new code.
- [ ] Do not log the full option set on every packet; inspect capabilities at startup or socket creation.
- [ ] Never automatically enable every option in the set; some options are specialized or restricted by privileges.
- [ ] Verify mandatory behavior with integration tests in a real network environment.
- [ ] Manage resources with `try-with-resources`; do not create/close sockets without clear ownership.
- [ ] Introspection tests do not need to send packets or join groups; multicast tests require an authorized environment.
- [ ] Use JDK 17+ for complete examples; core `NetworkChannel` API since Java 7 and `java.net.Socket.supportedOptions` since Java 9.

## 15. Official Java Documentation

- [Java SE 17 — NetworkChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/NetworkChannel.html): `supportedOptions`, `getOption`, `setOption`, channel lifecycle, and exceptions.
- [Java SE 17 — SocketOption](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/SocketOption.html): generic type and `name()/type()`.
- [Java SE 17 — StandardSocketOptions](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/StandardSocketOptions.html): standard options and meanings.
- [Java SE 17 — DatagramChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/DatagramChannel.html): supported options and UDP/multicast.
- [Java SE 17 — MulticastChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/MulticastChannel.html): joining groups and membership.
- [Java SE 17 — Socket](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/Socket.html): direct option API on `java.net.Socket` since Java 9.
- [Java SE 17 — jdk.net.Sockets](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.net/jdk/net/Sockets.html): details on deprecated API to avoid in new code.

## 16. Summary

`supportedOptions()` is the tool for discovering **the capabilities a socket actually advertises on the object in use**. It returns `Set<SocketOption<?>>` so the program can check the exact `StandardSocketOptions` constants and avoid requesting options with the wrong type or that are unsupported. For TCP, pay attention to options such as `TCP_NODELAY`; for UDP/multicast, distinguish `IP_MULTICAST_IF`, `IP_MULTICAST_TTL`, and `IP_MULTICAST_LOOP`. Results can vary by socket type, provider, OS, and JDK; extended options are not a universal contract across machines.

**Checking support is not the end of the process**: validate types and values, call `setOption` at the right time, handle exceptions, read back when appropriate, and measure/test actual networking behavior. A UDP socket supporting multicast TTL does not prove group join or packet delivery works; a TCP socket accepting `TCP_NODELAY` does not prove latency improved.

By separating **capability discovery → safe configuration → effect verification → end-to-end testing**, Java applications stay portable without falling into the assumption that "every socket supports every option" or relying on deprecated APIs.