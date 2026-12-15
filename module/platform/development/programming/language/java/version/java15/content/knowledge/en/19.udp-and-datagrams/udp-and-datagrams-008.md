# `setOption`, `getOption`, and `supportedOptions` with UDP/Datagrams in Java 15+

## 1. Problem: Properly Configuring a UDP Socket

UDP transmits independent **datagrams** without creating a reliable byte stream like TCP. In Java, the two commonly used APIs are:

- `java.net.DatagramSocket`: sends/receives `DatagramPacket` instances, well-suited for direct blocking I/O code.
- `java.nio.channels.DatagramChannel`: NIO datagram channel usable with `Selector`, `ByteBuffer`, and non-blocking models.

When deploying a UDP service, applications often want to adjust send/receive buffer sizes, enable sending/receiving broadcasts, allow address reuse, specify a multicast interface, or set TTL. These settings are called **socket options**.

The three core methods are:

~~~java
Set<SocketOption<?>> options = socket.supportedOptions();
socket.setOption(StandardSocketOptions.SO_RCVBUF, 16 * 1024);
int actual = socket.getOption(StandardSocketOptions.SO_RCVBUF);
~~~

This is an illustrative snippet (assuming `socket` is a valid `DatagramSocket` or `DatagramChannel` with the required imports). The proper mental workflow is:

~~~text
Obtain socket/channel
       │
       ▼
supportedOptions()     Does the socket/OS/provider accept this option?
       │
       ▼
setOption(option, v)   Request configuration change
       │
       ▼
getOption(option)      Read back the actual effective value
       │
       ▼
bind/send/receive      Operate UDP and monitor behavior
~~~

**Key distinction:** `setOption` **requests** a configuration from the system; for settings like buffer sizes, the OS may adjust the value away from what was requested. `getOption` reads back the configured or returned value—it does **not** prove network quality, throughput, or QoS is guaranteed.

### Relevance to Java 15

The methods `DatagramSocket.setOption`, `getOption`, and `supportedOptions` **have existed since Java 9**; they were not introduced for the first time in Java 15. Java 15 upgraded the JDK-level `DatagramSocket` implementation (JEP 373), while using socket options this way is a **standard API supported through current Java versions**.

Avoid the old helper `jdk.net.Sockets.setOption/getOption/supportedOptions`: those helper methods were **deprecated in Java 16**. Modern code should call `DatagramSocket` or `DatagramChannel` directly.

## 2. Understanding the Type of `SocketOption<T>`

`java.net.SocketOption<T>` describes a socket option with **value type `T`**. For example:

~~~java
SocketOption<Integer> receiveBuffer = StandardSocketOptions.SO_RCVBUF;
SocketOption<Boolean> reuseAddress = StandardSocketOptions.SO_REUSEADDR;

String optionName = receiveBuffer.name();    // "SO_RCVBUF"
Class<Integer> type = receiveBuffer.type();  // Integer.class
~~~

`SocketOption<T>` is not the configuration value itself. It is a **typed key** passed to `setOption/getOption`:

~~~java
socket.setOption(StandardSocketOptions.SO_RCVBUF, 8192); // Integer
int size = socket.getOption(StandardSocketOptions.SO_RCVBUF);

socket.setOption(StandardSocketOptions.SO_REUSEADDR, true); // Boolean
boolean enabled = socket.getOption(StandardSocketOptions.SO_REUSEADDR);
~~~

Java uses generics to enforce types at compile time: `SO_RCVBUF` takes `Integer`, not `Boolean`. However, **a matching type does not guarantee a valid value**: for instance, a negative buffer size or an invalid TTL range can still be rejected.

**Do not** fabricate a new `SocketOption` by naming it `"SO_RCVBUF"` and expecting the JVM to treat it as the standard constant. Use official `StandardSocketOptions` constants, and extended options only when backed by a corresponding provider/specification.

## 3. `supportedOptions()`: Checking Before Configuring

`supportedOptions()` returns a `Set<SocketOption<?>>` containing the options **supported** by the socket or channel in the current runtime environment:

~~~java
import java.net.DatagramSocket;
import java.net.SocketOption;
import java.net.StandardSocketOptions;
import java.util.Set;

try (DatagramSocket udp = new DatagramSocket(null)) {
    Set<SocketOption<?>> available = udp.supportedOptions();
    if (available.contains(StandardSocketOptions.SO_RCVBUF)) {
        udp.setOption(StandardSocketOptions.SO_RCVBUF, 16 * 1024);
    }
}
~~~

This example runs standalone inside a method with `throws Exception` or equivalent error handling. The socket is created **unbound** using `new DatagramSocket(null)`, which is convenient for options that should be set before binding a port.

**Notes:**

1. The actual list of options can depend on **socket type, operating system, provider, and configuration**. Do not hardcode the list assuming it is identical on every machine.
2. Just because an option appears in `StandardSocketOptions` **does not mean** every socket type supports it.
3. A platform may support additional provider-specific extended options; those are not necessarily portable.
4. For `DatagramSocket` and `NetworkChannel`, the specification permits calling `supportedOptions()` **after the socket/channel is closed**, still returning the supported set; that differs from continuing to call `setOption/getOption`.
5. `supportedOptions()` checks **capability**, without promising that `setOption` with any value will succeed or that the network will behave as hoped.
6. Avoid logging overly detailed OS/socket-option metadata on production request paths without a diagnostic reason; log at startup and in operational metrics instead.

### 3.1. When Is This Check Mandatory?

Always check beforehand for **platform-dependent** options like `SO_REUSEPORT`. If unsupported, the application must either choose a mode without that feature or fail configuration cleanly, rather than crashing unexpectedly on a request path.

Even for standard options defined for normal IP UDP sockets, checking remains useful across multiple JDKs/vendors/OSes and custom providers.

## 4. `setOption` and `getOption`: Contract and Error Handling

On `DatagramSocket`, the two methods have the conceptual signatures:

~~~java
<T> DatagramSocket setOption(SocketOption<T> name, T value) throws IOException;
<T> T getOption(SocketOption<T> name) throws IOException;
~~~

`setOption` returns **the `DatagramSocket` itself**, allowing chained calls (when appropriate). `getOption` returns a value of the option's type, such as `Integer` or `Boolean`.

On `DatagramChannel`, `setOption` returns **the channel itself**; `getOption` comes from the `NetworkChannel` interface. Example:

~~~java
try (DatagramChannel channel = DatagramChannel.open()) {
    channel.setOption(StandardSocketOptions.SO_BROADCAST, true);
    boolean enabled = channel.getOption(StandardSocketOptions.SO_BROADCAST);
}
~~~

This illustrative snippet requires importing `java.nio.channels.DatagramChannel` and `java.net.StandardSocketOptions`.

### 4.1. Exceptions to Distinguish

| Condition | Typically Specified Exception |
| --- | --- |
| Option not supported by socket/channel | `UnsupportedOperationException` |
| Option value out of range or invalid | `IllegalArgumentException` |
| `name == null` | `NullPointerException` on `DatagramSocket` |
| Socket closed or I/O failure | `IOException` on `DatagramSocket` |
| Channel closed | `ClosedChannelException` (which is an `IOException`) |
| Other I/O error on channel | `IOException` |

Explicit handling example:

~~~java
try {
    udp.setOption(StandardSocketOptions.SO_RCVBUF, 32 * 1024);
    int actual = udp.getOption(StandardSocketOptions.SO_RCVBUF);
    System.out.println("Current receive buffer = " + actual);
} catch (UnsupportedOperationException unsupported) {
    // Environment does not support this option.
} catch (IllegalArgumentException badValue) {
    // Invalid configuration value.
} catch (IOException ioError) {
    // Socket closed or OS reported an I/O error.
}
~~~

This is strictly an **illustrative code snippet** inside a method with `udp` and proper imports. Never silently swallow unrecoverable errors in production: emit appropriate logs/metrics and decide whether to fail or adjust configuration based on the option's criticality.

### 4.2. "Supported" Does Not Mean "Exact Requested Value Is Set"

~~~java
udp.setOption(StandardSocketOptions.SO_RCVBUF, 64 * 1024);
int actual = udp.getOption(StandardSocketOptions.SO_RCVBUF);
~~~

**Do not assume `actual == 65536`.** Buffer sizes are hints to the OS; the kernel may adjust, double, or cap the size. The same applies to `SO_SNDBUF`. When tuning UDP, measure actual throughput/drops/latency rather than judging solely by the number from `getOption`.

## 5. `StandardSocketOptions` Commonly Related to UDP

| Option | Java Type | Meaning for UDP | Warning |
| --- | --- | --- | --- |
| `SO_RCVBUF` | `Integer` | Hint for socket/OS receive buffer size | May be adjusted by OS; **not** the `DatagramPacket` array capacity |
| `SO_SNDBUF` | `Integer` | Hint for socket/OS send buffer size | Actual value and datagram limits are platform-dependent |
| `SO_REUSEADDR` | `Boolean` | Allows reusing local socket addresses where OS supports it | Set **before bind**; does not guarantee two sockets receive unicast on the same port |
| `SO_BROADCAST` | `Boolean` | Permits sending IPv4 broadcast datagrams | May be restricted by OS/privileges/network; **not multicast** |
| `IP_TOS` | `Integer` | Sets Type of Service/traffic class in IP header | Does not guarantee DSCP/QoS or path priority |
| `SO_REUSEPORT` | `Boolean` | Shares a local port via platform-supported mechanisms | **OS/JDK-dependent**; must check `supportedOptions()` |
| `IP_MULTICAST_IF` | `NetworkInterface` | Selects outgoing interface for multicast | Configure only when actually using multicast with a valid interface |
| `IP_MULTICAST_TTL` | `Integer` | Sets TTL/hop limit for multicast (range 0–255) | Does not control TTL of all datagram types |
| `IP_MULTICAST_LOOP` | `Boolean` | Enables/disables loopback of multicast datagrams | Effect is platform-dependent; does not replace `joinGroup` |

**Scope note:** the list above covers UDP-related options per the Java SE specification plus some platform-dependent ones. Whether a specific instance supports an option must be queried via its `supportedOptions()`. Not every system supports `SO_REUSEPORT` or exhibits identical behavior.

### 5.1. TCP-Only Options—Not for UDP

`StandardSocketOptions.TCP_NODELAY` controls **TCP**'s Nagle algorithm; `SO_KEEPALIVE` and `SO_LINGER` relate to connection/stream-oriented sockets. They are not ways to tune a `DatagramSocket`.

~~~java
boolean tcpNoDelaySupported =
        udp.supportedOptions().contains(StandardSocketOptions.TCP_NODELAY);
// For a regular UDP DatagramSocket: false.
~~~

On standard UDP, calling `udp.getOption(StandardSocketOptions.TCP_NODELAY)` throws `UnsupportedOperationException`. Do not catch that error and assume Java lacks TCP features; the mistake is simply **using the wrong socket type**.

### 5.2. `SO_TIMEOUT` Is Not in `StandardSocketOptions`

This is a frequent mistake:

~~~java
udp.setSoTimeout(2000);    // blocking receive timeout: 2000 ms
int ms = udp.getSoTimeout(); // 2000
~~~

`DatagramSocket.setSoTimeout/getSoTimeout` are dedicated methods on `DatagramSocket`; **there is no** `StandardSocketOptions.SO_TIMEOUT` constant to pass to `setOption`.

If `receive(DatagramPacket)` gets no datagram within the configured timeout, it can throw `SocketTimeoutException`. Timeout does **not** automatically resend UDP packets, confirm the peer is alive, or turn UDP into a reliable protocol.

With `DatagramChannel` in non-blocking mode, handle waiting/timeouts using `Selector` or appropriate application logic rather than looking for `getOption(SO_TIMEOUT)`.

## 6. When to Set Options: Especially `SO_REUSEADDR`

Some options must take effect **before the socket is bound**:

~~~java
DatagramSocket receiver = new DatagramSocket(null); // unbound
try (receiver) {
    receiver.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    receiver.setOption(StandardSocketOptions.SO_RCVBUF, 32 * 1024);
    receiver.bind(new InetSocketAddress(9000));
}
~~~

This is an **illustrative snippet**; port 9000 might already be occupied by another application, so our runnable exercise uses **port 0** to let the OS choose a free port.

Why not call `new DatagramSocket(9000)` and then `setOption(SO_REUSEADDR, true)`? Because constructors taking a port **bind immediately**; the specification does not guarantee changing `SO_REUSEADDR` after binding has the expected effect. Similarly, some platforms restrict buffer changes after binding.

### 6.1. `SO_REUSEADDR` Is Not `SO_REUSEPORT`

- `SO_REUSEADDR` permits address reuse in certain scenarios, notably important for multicast on some OSes.
- `SO_REUSEPORT` involves **multiple sockets binding the same port** with OS-specific semantics and potential datagram distribution.
- Even when `true` is observed after `setOption`, **do not infer that unicast packets will be replicated to every socket**. How the kernel distributes and handles packets is platform-dependent.

Before designing multi-worker UDP sharing one port, check `supportedOptions()` and test on the **exact OS/container/JDK** intended for production.

### 6.2. Multicast Requires Configuration Beyond `setOption`

To receive multicast, beyond `SO_REUSEADDR`/`IP_MULTICAST_IF`, you may need to select the right interface, **join the group**, and open firewalls. `DatagramSocket.joinGroup(...)` or `DatagramChannel.join(...)` are the group-joining APIs; merely enabling `IP_MULTICAST_LOOP` does not subscribe to any multicast group.

For complex multicast applications or source-specific multicast, `DatagramChannel` provides more suitable `MulticastChannel` APIs. **Do not send to public multicast networks as part of basic testing**; the example in Section 9 only sends between two sockets on loopback.

## 7. `DatagramSocket` and `DatagramChannel` Share Option Types, Differ in Operational APIs

Both provide `setOption`, `getOption`, and `supportedOptions` working with `SocketOption<T>`. However, never assume their supported option sets are always identical.

| Aspect | `DatagramSocket` | `DatagramChannel` |
| --- | --- | --- |
| Send/receive | `send(DatagramPacket)`, `receive(DatagramPacket)` | `send(ByteBuffer, SocketAddress)`, `receive(ByteBuffer)` |
| Options | Direct methods on `DatagramSocket` | Methods on `NetworkChannel` / `DatagramChannel` |
| Binding | `bind(SocketAddress)` | `bind(SocketAddress)` |
| Receive timeout | `setSoTimeout(int)` | `Selector`/I/O logic and timeouts per NIO design |
| NIO non-blocking | Not the primary channel API | `configureBlocking(false)`, register with `Selector` |
| Multicast | `joinGroup`/`leaveGroup` and multicast options | `MulticastChannel.join` and membership APIs |
| Resource cleanup | `try-with-resources`/`close` | `try-with-resources`/`close` |

### 7.1. Example Configuring a `DatagramChannel`

~~~java
import java.net.StandardProtocolFamily;
import java.net.StandardSocketOptions;
import java.nio.channels.DatagramChannel;
import java.util.Set;
import java.net.SocketOption;

try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
    Set<SocketOption<?>> available = channel.supportedOptions();

    if (available.contains(StandardSocketOptions.SO_BROADCAST)) {
        channel.setOption(StandardSocketOptions.SO_BROADCAST, true);
        boolean enabled =
                channel.getOption(StandardSocketOptions.SO_BROADCAST);
    }

    if (available.contains(StandardSocketOptions.SO_RCVBUF)) {
        channel.setOption(StandardSocketOptions.SO_RCVBUF, 16 * 1024);
        int actual = channel.getOption(StandardSocketOptions.SO_RCVBUF);
    }
}
~~~

This is an **illustrative code snippet** to be placed inside a method handling `IOException`. `StandardProtocolFamily.INET` selects the IPv4 family for the example channel; there is no reason to enable the broadcast option if an application only performs loopback unicast.

Many multicast-related options are also commonly supported by `DatagramChannel`, such as `IP_MULTICAST_TTL` and `IP_MULTICAST_IF`. However, values like `NetworkInterface` are **not portable** across hosts; never hardcode interface names like `en0` or `eth0` everywhere.

## 8. Safe Practices: Which Layer Handles UDP and Options?

In a real UDP server, responsibilities can be separated cleanly:

~~~text
Config (port, interface, buffer, reuse policy, timeout)
        │
        ▼
Initialize DatagramSocket/DatagramChannel
        │
        ▼
Check supportedOptions + setOption + getOption
        │
        ▼
Bind address/port, start receive loop
        │
        ▼
Receive DatagramPacket/ByteBuffer, validate length/source
        │
        ▼
Decode/validate payload, execute business logic
        │
        ▼
Send reply datagram if protocol requires
        │
        ▼
Close/metrics/logging
~~~

**Recommended in production:**

1. Configure options **once at startup** whenever possible, especially pre-bind options.
2. Require only genuinely necessary options. If an option is unsupported, follow a designed fallback or fail-fast at startup.
3. Read back `SO_RCVBUF`/`SO_SNDBUF` rather than assuming the effective size equals the requested value.
4. Use `DatagramPacket.getLength()` and offset accurately when decoding payloads; never treat the whole byte array as the received message.
5. Set datagram size thresholds and buffers large enough for the protocol. The kernel buffer and `DatagramPacket` array are two separate layers; receiving into too small an array discards the remainder of the datagram.
6. Manage request deadlines at the application layer. UDP can still suffer **packet loss, duplication, and reordering**; socket options do not solve reliability, retries, ACKs, or replay protection.
7. Restrict trusted sources, traffic rates, and processing resources to mitigate UDP amplification/DoS, especially if a server sends large replies to potentially spoofed source addresses.
8. Close sockets/channels per lifecycle. Do not keep configuring or reading options after closing merely because `supportedOptions()` still works.

**Setting options does not replace observability:** if packet loss occurs, check traffic rates, processing speed, kernel receive-drop counters (where available), CPU, datagram size, network limits, and retry policies. Enlarging buffers is one limited **tool**, not a cure-all.

## 9. Complete Offline Java 15+/17+ Program Using Loopback

The following program directly demonstrates all **three methods** on `DatagramSocket`, tests a non-UDP option, verifies `supportedOptions` after close, configures a `DatagramChannel`, and performs **one local UDP datagram exchange** between two sockets on the same machine.

For deterministic output, the program **does not print** the OS-assigned port number or OS-adjusted buffer sizes; it prints only boolean conditions. Different JDK/OS installations may support different option sets, so `checks=true` is a result **verified on the test environment**, not a promise that every OS produces identical output.

Save the file as **`DatagramOptionsDemo.java`** with UTF-8 encoding:

~~~java
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.nio.channels.DatagramChannel;
import java.util.Set;

public class DatagramOptionsDemo {
    public static void main(String[] args) throws Exception {
        DatagramSocket receiver = new DatagramSocket(null);
        Set<SocketOption<?>> snapshot = receiver.supportedOptions();
        boolean supportsReceive = snapshot.contains(StandardSocketOptions.SO_RCVBUF);
        boolean supportsReuse = snapshot.contains(StandardSocketOptions.SO_REUSEADDR);
        boolean supportsTcp = snapshot.contains(StandardSocketOptions.TCP_NODELAY);
        boolean sameObject;
        boolean reuseOn;
        boolean bufferPositive;
        boolean bound;
        boolean udpRoundTrip;
        boolean tcpRejected = false;

        try (receiver; DatagramSocket sender = new DatagramSocket()) {
            System.out.println("supportsReceiveBuffer=" + supportsReceive);
            System.out.println("supportsReuseAddress=" + supportsReuse);
            System.out.println("supportsTcpNoDelay=" + supportsTcp);

            DatagramSocket returned = receiver.setOption(
                    StandardSocketOptions.SO_REUSEADDR, true);
            sameObject = returned == receiver;
            reuseOn = receiver.getOption(StandardSocketOptions.SO_REUSEADDR);
            System.out.println("setOptionReturnsSame=" + sameObject);
            System.out.println("reuseAddressEnabled=" + reuseOn);

            receiver.setOption(StandardSocketOptions.SO_RCVBUF, 16 * 1024);
            bufferPositive = receiver.getOption(StandardSocketOptions.SO_RCVBUF) > 0;
            System.out.println("actualReceiveBufferPositive=" + bufferPositive);

            receiver.bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
            receiver.setSoTimeout(2000);
            bound = receiver.getLocalPort() > 0;
            System.out.println("boundToEphemeralPort=" + bound);
            System.out.println("timeoutMillis=" + receiver.getSoTimeout());

            byte[] bytes = "Ping UDP 🌱".getBytes(StandardCharsets.UTF_8);
            DatagramPacket outgoing = new DatagramPacket(
                    bytes, bytes.length, receiver.getLocalSocketAddress());
            sender.send(outgoing);

            byte[] buffer = new byte[128];
            DatagramPacket incoming = new DatagramPacket(buffer, buffer.length);
            receiver.receive(incoming);
            String received = new String(incoming.getData(), incoming.getOffset(),
                    incoming.getLength(), StandardCharsets.UTF_8);
            udpRoundTrip = "Ping UDP 🌱".equals(received);
            System.out.println("udpRoundTrip=" + udpRoundTrip);

            try {
                receiver.getOption(StandardSocketOptions.TCP_NODELAY);
            } catch (UnsupportedOperationException expected) {
                tcpRejected = true;
            }
            System.out.println("tcpOptionRejected=" + tcpRejected);
        }

        boolean afterClose = receiver.supportedOptions().equals(snapshot);
        System.out.println("supportedAfterClose=" + afterClose);

        boolean channelSupportsReceive;
        boolean channelSupportsMulticastTtl;
        boolean channelBroadcastOn;
        boolean channelBufferPositive;
        try (DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET)) {
            Set<SocketOption<?>> channelOptions = channel.supportedOptions();
            channelSupportsReceive = channelOptions.contains(StandardSocketOptions.SO_RCVBUF);
            channelSupportsMulticastTtl =
                    channelOptions.contains(StandardSocketOptions.IP_MULTICAST_TTL);
            System.out.println("channelSupportsReceiveBuffer=" + channelSupportsReceive);
            System.out.println("channelSupportsMulticastTtl=" + channelSupportsMulticastTtl);

            channel.setOption(StandardSocketOptions.SO_BROADCAST, true);
            channelBroadcastOn = channel.getOption(StandardSocketOptions.SO_BROADCAST);
            System.out.println("channelBroadcastEnabled=" + channelBroadcastOn);

            channel.setOption(StandardSocketOptions.SO_RCVBUF, 16 * 1024);
            channelBufferPositive = channel.getOption(StandardSocketOptions.SO_RCVBUF) > 0;
            System.out.println("channelActualBufferPositive=" + channelBufferPositive);
        }

        System.out.println("checks=" + (
                supportsReceive && supportsReuse && !supportsTcp
                && sameObject && reuseOn && bufferPositive && bound && udpRoundTrip
                && tcpRejected && afterClose
                && channelSupportsReceive && channelSupportsMulticastTtl
                && channelBroadcastOn && channelBufferPositive));
    }
}
~~~

### 9.1. Compiling and Running

~~~bash
javac --release 17 -encoding UTF-8 DatagramOptionsDemo.java
java DatagramOptionsDemo
~~~

The code also compiles with Java 15 semantics via `javac --release 15 -encoding UTF-8 DatagramOptionsDemo.java`. During verification, it was compiled with **`--release 15` and `--release 17`**, then executed on **JDK 24**. Exact stdout:

~~~text
supportsReceiveBuffer=true
supportsReuseAddress=true
supportsTcpNoDelay=false
setOptionReturnsSame=true
reuseAddressEnabled=true
actualReceiveBufferPositive=true
boundToEphemeralPort=true
timeoutMillis=2000
udpRoundTrip=true
tcpOptionRejected=true
supportedAfterClose=true
channelSupportsReceiveBuffer=true
channelSupportsMulticastTtl=true
channelBroadcastEnabled=true
channelActualBufferPositive=true
checks=true
~~~

### 9.2. Explaining Key Output Lines

- `supportsReceiveBuffer=true`, `supportsReuseAddress=true`: two standard UDP options present in the set supported by the test environment.
- `supportsTcpNoDelay=false`: a TCP-specific option does not belong to the UDP socket's option set.
- `setOptionReturnsSame=true`: `DatagramSocket.setOption` returns the configured socket itself.
- `reuseAddressEnabled=true`: enabled `SO_REUSEADDR` and read it back before `bind`. **This does not prove two sockets can share the same port on all OSes.**
- `actualReceiveBufferPositive=true`: getter returns a positive buffer size; **the program does not require it to equal exactly 16 KiB** because the kernel may pick another value.
- `boundToEphemeralPort=true`: binding port 0 resolves to a real OS-assigned port; not fixing a port avoids conflicts during study.
- `timeoutMillis=2000`: timeout is configured via `setSoTimeout`, not `setOption`.
- `udpRoundTrip=true`: received the exact UTF-8 string sent over loopback. `DatagramPacket.getLength()` determines the decoded payload length.
- `tcpOptionRejected=true`: `getOption(TCP_NODELAY)` failed with `UnsupportedOperationException`, distinct from I/O errors or invalid values.
- `supportedAfterClose=true`: after closing the socket, querying the supported options set still works; **do not** infer that the socket can continue sending/receiving.
- `channelSupportsMulticastTtl=true`: the test environment's channel supports a multicast option; the program **does not** actually send or join multicast.
- `channelBroadcastEnabled=true`: channel allows enabling `SO_BROADCAST`; this is not proof that broadcast packets pass through firewalls.
- `checks=true`: basic checks, UDP loopback, and channel configuration all passed.

### 9.3. Do Not Hardcode Test-Environment Output into Production Logic

`checks=true` here is the outcome on **one JDK/OS configuration**. On systems supporting only a subset of options, restricting broadcast permissions, or configuring loopback unusually, different results or exceptions may occur. Production applications should have **explicit fallbacks or fail-fast checks**, without hardcoding the count or order of elements in `supportedOptions()`.

## 10. Common Short Patterns

### 10.1. Prefer Setting `SO_REUSEADDR` Before Bind

~~~java
try (DatagramSocket udp = new DatagramSocket(null)) {
    if (udp.supportedOptions().contains(StandardSocketOptions.SO_REUSEADDR)) {
        udp.setOption(StandardSocketOptions.SO_REUSEADDR, true);
    }
    udp.bind(new InetSocketAddress(0));
    // Use udp...
}
~~~

This is an illustrative snippet inside a method handling `IOException`/`SocketException`. For a simple unicast client, **enabling `SO_REUSEADDR` is unnecessary**; enable it only when required for binding, multicast, or verified scenarios.

### 10.2. `SO_REUSEPORT` When Genuinely Supported

~~~java
try (DatagramSocket udp = new DatagramSocket(null)) {
    if (udp.supportedOptions().contains(StandardSocketOptions.SO_REUSEPORT)) {
        udp.setOption(StandardSocketOptions.SO_REUSEPORT, true);
    } else {
        // Choose an architecture that does not require SO_REUSEPORT.
    }
    udp.bind(new InetSocketAddress(0));
}
~~~

Enabling it before `bind` is needed when designing multiple workers receiving on the same port. In production code, option support alone is not enough to determine packet distribution: test on the **specific OS and container mode**.

### 10.3. Enabling `SO_BROADCAST` to Send IPv4 Broadcast

~~~java
if (udp.supportedOptions().contains(StandardSocketOptions.SO_BROADCAST)) {
    udp.setOption(StandardSocketOptions.SO_BROADCAST, true);
}
~~~

This snippet **only configures permission to send broadcasts**—it does not send a datagram or discover subnet broadcast addresses. Do not use broadcast as a substitute for multicast or authenticated service discovery; networks may block broadcast traffic.

### 10.4. Configuring Multicast TTL

~~~java
if (channel.supportedOptions().contains(StandardSocketOptions.IP_MULTICAST_TTL)) {
    channel.setOption(StandardSocketOptions.IP_MULTICAST_TTL, 1);
    int ttl = channel.getOption(StandardSocketOptions.IP_MULTICAST_TTL);
}
~~~

This illustrative snippet belongs inside a method with an already-created `DatagramChannel channel`. TTL=1 is a common example restricting multicast to the local network; it does not guarantee every router/interface handles it identically and **does not** automatically join a multicast group.

## 11. Deployment and Error-Handling Checklist

| Question | How to Verify |
| --- | --- |
| Is the API UDP or TCP? | `DatagramSocket`/`DatagramChannel`; never call `TCP_NODELAY` on UDP |
| Is the option actually supported? | `supportedOptions().contains(option)` |
| Is the value the right type? | `SocketOption<T>` and `StandardSocketOptions` |
| Is the value within valid bounds? | Per Javadoc/OS; catch `IllegalArgumentException` |
| Must the option be set before bind? | `SO_REUSEADDR`/`SO_REUSEPORT` and buffers per policy |
| Is `SO_RCVBUF` the exact requested size? | `getOption(SO_RCVBUF)`; accept kernel adjustments |
| Need a `receive` timeout? | `DatagramSocket.setSoTimeout` instead of `setOption` |
| Need multiple sockets on one port? | Distinguish `SO_REUSEADDR`/`SO_REUSEPORT`, test on OS |
| Need multicast? | Pick interface/TTL, join group, and configure firewall accordingly |
| Socket already closed? | `getOption/setOption` may fail with I/O errors; `supportedOptions` still returns the set |
| Oversized datagram or truncated packet? | Check payload size, `DatagramPacket`, and OS buffer |
| UDP packet loss or reordering? | Must be solved at the protocol level; options do not guarantee delivery |
| Deploying across multiple JDKs/OSes? | Test capability, effective parameters, and behavior on each environment |

### Four Mistakes to Remember

1. **Assuming `setOption` guarantees the exact value:** use `getOption` to read it back, especially for buffer sizes.
2. **Mixing up TCP and UDP options:** `TCP_NODELAY` and `SO_KEEPALIVE` are not tools for UDP problems.
3. **Enabling `SO_REUSEADDR` after binding:** multi-socket behavior may not take effect or may be OS-dependent. Create an unbound socket when pre-bind configuration is needed.
4. **Treating `supportedOptions` as an operational guarantee:** setting an option may succeed while the OS/network still imposes limits; measure and handle unsupported cases cleanly.

## 12. Self-Check Questions

**Q1.** What is `supportedOptions()` used for?  
**Answer:** retrieves the `Set<SocketOption<?>>` supported by that **socket/channel instance**; not a list of all options in Java.

**Q2.** Does `setOption(SO_RCVBUF, 65536)` mean the getter always returns 65536?  
**Answer:** **No**. The OS may adjust the actual size; read it back via `getOption`.

**Q3.** Why call `new DatagramSocket(null)` and then set `SO_REUSEADDR`?  
**Answer:** the socket is unbound; setting reuse before binding follows the platform contract.

**Q4.** Is `DatagramSocket.setOption(StandardSocketOptions.SO_TIMEOUT, 2000)` valid?  
**Answer:** **No**. There is no `StandardSocketOptions.SO_TIMEOUT` constant; use `setSoTimeout(2000)`.

**Q5.** What happens when calling `getOption(StandardSocketOptions.TCP_NODELAY)` on UDP?  
**Answer:** on a standard `DatagramSocket`, the option is unsupported and can throw `UnsupportedOperationException`.

**Q6.** Can `supportedOptions()` be called after closing a socket?  
**Answer:** **Yes**, per the Javadoc, though that does not allow continuing `send/receive/setOption/getOption` on a closed socket.

**Q7.** Does `DatagramChannel` supporting multicast options mean it automatically receives all multicast packets?  
**Answer:** **No**. You typically still need to bind, select an interface, join the group, and configure the network.

## Standard Documentation Still Applicable

- **Oracle Java SE 25 — `DatagramSocket`**, option list, `setOption/getOption/supportedOptions`, and exceptions (Since 9): https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/DatagramSocket.html
- **Oracle Java SE 25 — `DatagramChannel`**, UDP socket options and usage with NIO: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html
- **Oracle Java SE 25 — `NetworkChannel`**, contract for `setOption/getOption/supportedOptions`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/NetworkChannel.html
- **Oracle Java SE 25 — `StandardSocketOptions`**, types and meanings of UDP/TCP/multicast constants: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/StandardSocketOptions.html
- **Oracle Java SE 25 — `SocketOption<T>`**, `name()` and `type()`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/SocketOption.html
- **OpenJDK JEP 373 — Reimplement the Legacy DatagramSocket API**, Java 15 UDP implementation changes: https://openjdk.org/jeps/373