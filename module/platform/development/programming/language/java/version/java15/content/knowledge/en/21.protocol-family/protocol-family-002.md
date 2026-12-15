# ServerSocketChannel.open with ProtocolFamily in Java

**`ServerSocketChannel.open(ProtocolFamily family)`** creates an NIO server socket channel for the **specified network protocol family**. This overload was added in **Java 15** and remains present in modern Java. Instead of only calling `ServerSocketChannel.open()` and letting the runtime pick a default Internet socket, an application can explicitly request **`StandardProtocolFamily.INET`** (IPv4) or **`INET6`** (IPv6), provided the environment supports it.

Starting in **Java 16**, `StandardProtocolFamily.UNIX` was added via JEP 380 to create **Unix-domain stream sockets** for same-machine IPC. You must distinguish the two milestones accurately: **the `open(ProtocolFamily)` method has existed since Java 15; specifically, the `UNIX` value and Unix-domain socket APIs arrived in Java 16**. Do not write code using `UNIX` and claim it compiles on JDK 15.

This topic belongs to the **Protocol family** group. The lesson explains how to select a family, the `open → bind → accept` mechanism, corresponding address types, blocking/non-blocking behavior, compatibility, and common mistakes, accompanied by a Java 17+ program runnable over TCP IPv4 loopback.

## 1. What Are ServerSocketChannel and ProtocolFamily?

`ServerSocketChannel` belongs to the `java.nio.channels` package and is used for a **stream-oriented listening socket**. With `INET` or `INET6`, it is a server socket for **TCP/IP**. With `UNIX` from JDK 16+, it is a **Unix-domain stream socket** listening channel for inter-process communication on one machine.

**Do not confuse with UDP:** UDP uses `DatagramSocket` or `DatagramChannel`, not `ServerSocketChannel.accept()`. Even though the name `ProtocolFamily` sounds broad, it **does not turn ServerSocketChannel into a UDP server**.

`java.net.ProtocolFamily` is an **interface** describing a protocol family. The JDK provides the `java.net.StandardProtocolFamily` enum with standard values:

| Family | Socket type | Typical address type | Java milestone | Notes |
| --- | --- | --- | --- | --- |
| `INET` | Internet IPv4 | `InetSocketAddress` with IPv4 address | Existed before Java 15 | TCP IPv4 on `ServerSocketChannel` |
| `INET6` | Internet IPv6 | `InetSocketAddress` with IPv6 address | Existed before Java 15 | Depends on OS/JVM IPv6 support |
| `UNIX` | Unix-domain local stream socket | `UnixDomainSocketAddress` | **Java 16** | Same-machine IPC; platform-dependent support |

The names `INET`/`INET6` **do not represent “TCP” and “UDP”**. They represent the **IPv4 and IPv6 address/protocol families**. The channel class itself determines whether communication is **stream** or **datagram**.

Examples of different choices:

```java
// TCP listening socket, IPv4:
ServerSocketChannel tcp4 =
        ServerSocketChannel.open(StandardProtocolFamily.INET);

// TCP listening socket, IPv6:
ServerSocketChannel tcp6 =
        ServerSocketChannel.open(StandardProtocolFamily.INET6);

// UDP channel, IPv4 — different API:
DatagramChannel udp4 =
        DatagramChannel.open(StandardProtocolFamily.INET);
```

These are **illustrative snippets**; they require importing `java.net.StandardProtocolFamily`, `java.nio.channels.ServerSocketChannel`, and `DatagramChannel`, handling `IOException`, and **closing the created channels**. They are not standalone programs; a complete runnable program is in section 5.

## 2. API Signature and New Additions from Java 15

Public signature:

```java
public static ServerSocketChannel open(ProtocolFamily family)
        throws IOException;
```

The method takes a `ProtocolFamily` and returns **a new `ServerSocketChannel`, open but unbound**. According to the modern Java SE API, the call creates the channel via:

```java
SelectorProvider.provider().openServerSocketChannel(family)
```

That is **how it operates per the API**, purely as explanatory code; learners do not need to instantiate `SelectorProvider` directly. The family directs the **JVM's default provider** to create a socket with the appropriate protocol family. A custom provider might not support a given family; you cannot assume every provider behaves identically.

Comparison:

| API | Meaning | Next step |
| --- | --- | --- |
| `ServerSocketChannel.open()` | Creates default Internet server channel | `bind(...)` then `accept()` |
| `ServerSocketChannel.open(INET)` | Requests IPv4 family | `bind(IPv4 InetSocketAddress)` then accept |
| `ServerSocketChannel.open(INET6)` | Requests IPv6 family | Check IPv6 support, bind to compatible address |
| `ServerSocketChannel.open(UNIX)` | Creates Unix-domain server (JDK **16+**) | Bind with `UnixDomainSocketAddress` |
| `SocketChannel.open(family)` | Creates **client** socket channel per family | `connect(remoteAddress)` |
| `DatagramChannel.open(family)` | Creates **datagram** channel | Use UDP send/receive, **not accept** |

`open()` does not choose “IPv4 forever”; network configuration and the provider can dictate how the default Internet channel behaves. **Use `open(INET)` when you must enforce IPv4**, such as when a system only exposes an IPv4 listening endpoint. Use `INET6` when IPv6 is part of the deployment contract.

**INET6 does not guarantee the same dual-stack policy in every environment.** Whether an IPv6 socket accepts IPv4-mapped connections depends on OS/JVM/configuration; if an application needs IPv6-only or both IPv4 and IPv6, verify the actual policy, bind address, and test accordingly. Do not infer “INET6 = guaranteed to accept only IPv6” for every runtime.

## 3. Basic Usage: open → bind → accept

Sequence for a TCP IPv4 server:

```java
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;

try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.INET)) {

    server.bind(new InetSocketAddress("127.0.0.1", 8080));

    try (SocketChannel peer = server.accept()) {
        // Read/write bytes through peer.
    }
}
```

This is a **short API-flow example**, not a self-terminating demo. `accept()` will **wait for a connection** if no client connects; port 8080 might also already be in use, causing bind to fail.

### Step-by-Step State

**`open(family)`:**

- Channel is open: `server.isOpen() == true`.
- Unbound: `server.getLocalAddress() == null`.
- Cannot validly call `accept()` yet; doing so throws `NotYetBoundException`.
- Newly created channel defaults to **blocking mode**.

**`bind(address, backlog)`:**

- Attaches the listening socket to a local address matching the family, e.g., IPv4 loopback + port.
- `backlog` is the requested length of the pending connections queue; actual behavior and limits are decided by the implementation/OS.
- Port `0` asks the OS to assign an **ephemeral port**; after binding, retrieve the actual port via `getLocalAddress()`.
- `bind(null)` automatically chooses an address according to each socket type's contract; for security and to avoid ambiguity, choose an explicit local bind address when you need to control connection scope.

**`accept()`:**

- In blocking mode, waits for an incoming connection; on success, returns a **`SocketChannel` connected to the client**, not the listener itself.
- In non-blocking mode, if no connection is pending, it **returns `null`** immediately.
- The returned `SocketChannel` is initially in **blocking mode**, even if the listener is non-blocking.
- The listener continues to be used for accepting **subsequent connections**.

**Important:** Creating the channel **does not** open a port for clients to connect; only when **`bind` succeeds** does the listener have a valid local address/port.

## 4. Address Type Must Match the Family

`ProtocolFamily` and `SocketAddress` are two parts of the same configuration decision.

**IPv4 (Java 15+):**

```java
try (ServerSocketChannel s =
         ServerSocketChannel.open(StandardProtocolFamily.INET)) {

    s.bind(new InetSocketAddress(
            InetAddress.getByName("127.0.0.1"), 0));
}
```

This is an illustrative snippet requiring imports for `InetAddress`, `InetSocketAddress`, `StandardProtocolFamily`, `ServerSocketChannel`, and exception handling. IPv4 loopback is **`127.0.0.1`**, intended only for same-machine connections when network policy permits.

**IPv6 (Java 15+ if platform supports it):**

```java
try (ServerSocketChannel s =
         ServerSocketChannel.open(StandardProtocolFamily.INET6)) {

    s.bind(new InetSocketAddress(
            InetAddress.getByName("::1"), 0));
}
```

`::1` is the IPv6 loopback. If the runtime disables IPv6 or the platform does not support it, `open(INET6)` may throw `UnsupportedOperationException`; `bind` may also fail due to network or OS configuration. **Do not promise this snippet runs on every machine.**

**Unix domain (Java 16+, platform-dependent):**

```java
try (ServerSocketChannel s =
         ServerSocketChannel.open(StandardProtocolFamily.UNIX)) {

    s.bind(UnixDomainSocketAddress.of("/path/to/service.sock"));
}
```

This is **illustrative code**, requiring imports for `UnixDomainSocketAddress`, `StandardProtocolFamily`, and `ServerSocketChannel`. On real systems, the path must be valid, the parent directory must exist, and you must manage cleaning up the socket file when no longer needed. Closing the channel does not mean **every platform automatically deletes the Unix-domain socket pathname**. Do not arbitrarily delete a path that may belong to another process.

**Do not bind a `UnixDomainSocketAddress` to an `INET` channel**, nor pass an `InetSocketAddress` to a `UNIX` channel. Address/family compatibility is checked at runtime; errors may be `UnsupportedAddressTypeException` or an appropriate I/O/socket exception.

## 5. Complete Java 17+ Program: IPv4 Loopback Server and Client

The example below is written to **run standalone in a single process**. It does not occupy a fixed port, requires no Internet access, requires no Unix-domain sockets, and spawns no extra threads:

1. Opens a listener via **`ServerSocketChannel.open(INET)`**.
2. Verifies the listener is unbound and that `accept()` before bind throws `NotYetBoundException`.
3. Binds to `127.0.0.1`, port `0`; the OS assigns an ephemeral port.
4. Opens **`SocketChannel.open(INET)`** on the client side and connects to the bound endpoint.
5. The listener accepts the connection and receives `"ping"` from the client.
6. The server replies `"pong"` and the client reads it back.
7. All channels are closed automatically with **try-with-resources**.

Save the file **`ProtocolFamilyServerDemo.java`** as UTF-8:

```java
import java.io.EOFException;
import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.NotYetBoundException;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

public class ProtocolFamilyServerDemo {
    private static void send(SocketChannel channel, String text)
            throws IOException {
        ByteBuffer bytes = StandardCharsets.UTF_8.encode(text);
        while (bytes.hasRemaining()) {
            channel.write(bytes);
        }
    }

    private static String receive(SocketChannel channel, int count)
            throws IOException {
        ByteBuffer bytes = ByteBuffer.allocate(count);
        while (bytes.hasRemaining()) {
            if (channel.read(bytes) < 0) {
                throw new EOFException("peer closed before full message");
            }
        }
        bytes.flip();
        return StandardCharsets.UTF_8.decode(bytes).toString();
    }

    public static void main(String[] args) throws Exception {
        try (ServerSocketChannel server =
                     ServerSocketChannel.open(StandardProtocolFamily.INET)) {

            System.out.println("open=" + server.isOpen());
            System.out.println("initiallyBound=" +
                    (server.getLocalAddress() != null));

            try {
                server.accept();
                System.out.println("acceptBeforeBind=unexpected");
            } catch (NotYetBoundException expected) {
                System.out.println("acceptBeforeBind=NotYetBoundException");
            }

            InetAddress loopback = InetAddress.getByName("127.0.0.1");
            server.bind(new InetSocketAddress(loopback, 0), 8);

            InetSocketAddress address =
                    (InetSocketAddress) server.getLocalAddress();
            System.out.println("ipv4=" +
                    (address.getAddress() instanceof Inet4Address));
            System.out.println("portAssigned=" + (address.getPort() > 0));

            try (SocketChannel client =
                         SocketChannel.open(StandardProtocolFamily.INET)) {
                client.connect(address);

                try (SocketChannel accepted = server.accept()) {
                    System.out.println("accepted=" + (accepted != null));
                    System.out.println("acceptedBlocking=" +
                            accepted.isBlocking());

                    send(client, "ping");
                    System.out.println("serverReceived=" +
                            receive(accepted, 4));

                    send(accepted, "pong");
                    System.out.println("clientReceived=" +
                            receive(client, 4));
                }
            }
        }
    }
}
```

Compile and run with **JDK 17+** (the command is also compatible in principle with Java 15 APIs because it only uses `INET`):

```bash
javac -encoding UTF-8 ProtocolFamilyServerDemo.java
java ProtocolFamilyServerDemo
```

**Exact output verified on JDK 24 in an environment with IPv4 loopback:**

```text
open=true
initiallyBound=false
acceptBeforeBind=NotYetBoundException
ipv4=true
portAssigned=true
accepted=true
acceptedBlocking=true
serverReceived=ping
clientReceived=pong
```

### Explaining the Results

- `open=true`: the channel was created and opened successfully.
- `initiallyBound=false`: `open` **does not auto-bind** an address.
- `acceptBeforeBind=NotYetBoundException`: calling `accept` before `bind` is an invalid state.
- `ipv4=true`: the server bound an `Inet4Address` loopback address.
- `portAssigned=true`: the OS selected a non-zero port; the program does not have to guess or hard-code a port.
- `accepted=true`: a TCP client actually connected to the listener.
- `acceptedBlocking=true`: the accepted channel starts in blocking mode.
- `serverReceived=ping` and `clientReceived=pong`: bidirectional byte communication succeeded.

### Why Must Read/Write Loops Be Used?

**TCP is a byte stream, not a datagram.** A single call to `SocketChannel.write(ByteBuffer)` **is not guaranteed** to write all bytes; a single `read` call is also not guaranteed to return a complete logical message.

In the program, `send` loops while the buffer still has bytes. `receive` reads **exactly `count` bytes** and throws `EOFException` if the peer closes early. This is only a demo protocol with fixed 4-byte messages. In real applications, you must implement **message framing** (length-prefix or escaped delimiter), size limits, timeouts, and partial read/write handling.

If the machine/container forbids binding or using TCP loopback, the program may throw `IOException`; that is a network environment restriction, not proof the API does not exist.

## 6. Choosing Between INET, INET6, and UNIX by Requirement

A decision guideline:

| Problem | Family to consider | Notes |
| --- | --- | --- |
| Server needs to listen on **IPv4** explicitly | `INET` | Bind specific IPv4 address and check firewall |
| Server needs to listen on **IPv6** | `INET6` | Check OS IPv6 support, address, and dual-stack policy |
| IPC between processes on the **same machine** | `UNIX` from JDK 16+ | Appropriate when platform supports Unix-domain stream sockets |
| Server needs default Internet API compatibility | `open()` | Does not enforce family; behavior depends on provider/OS |
| **UDP** protocol server | Do not use `ServerSocketChannel` | Use `DatagramChannel.open(family)` |
| Running on JDK **15** | `INET`/`INET6` | **No `StandardProtocolFamily.UNIX` in Java 15** |

Unix-domain sockets use a local pathname and have no IP port concept like TCP. It is **not TCP over loopback**: in terms of the stream interface, the two look similar, but the addressing scheme and socket options differ. When using IPC over Unix-domain sockets, applications must handle filesystem path permissions, directory ownership, path cleanup, and platform limits.

### JEP 380 Does Not Change the Java 15 Milestone of open(ProtocolFamily)

Accurate timeline:

- **Java 15:** `ServerSocketChannel.open(ProtocolFamily)` and `SocketChannel.open(ProtocolFamily)` are already present; practical choices are `INET` and `INET6`.
- **Java 16 — JEP 380:** adds `UNIX` and `UnixDomainSocketAddress`; these family-aware overloads can henceforth create Unix-domain stream sockets on supported platforms.
- **Java 17+ to modern:** these APIs continue to be supported; verify specific runtime configuration before using `INET6` or `UNIX`.

**Do not cite JEP 380 to conclude that `open(ProtocolFamily)` first appeared in Java 16.** The two milestones are related, but they are **two different parts of the API**.

## 7. Blocking and Non-Blocking with Selector

`ServerSocketChannel` is a `SelectableChannel`. By default:

```java
ServerSocketChannel server =
        ServerSocketChannel.open(StandardProtocolFamily.INET);

System.out.println(server.isBlocking()); // true
```

The snippet above only illustrates state; remember to close the channel after use. When the server is in blocking mode and bound, `accept()` can block indefinitely until a client connects (or an error/close occurs).

If building an event loop with `Selector`, switch the listener to non-blocking before registering:

```java
try (ServerSocketChannel server =
         ServerSocketChannel.open(StandardProtocolFamily.INET);
     Selector selector = Selector.open()) {

    server.bind(new InetSocketAddress("127.0.0.1", 0));
    server.configureBlocking(false);
    server.register(selector, SelectionKey.OP_ACCEPT);

    int readyCount = selector.select(1000);
    if (readyCount > 0) {
        // Iterate selectedKeys and handle OP_ACCEPT, then accept.
    }
}
```

This is **illustrative code showing NIO configuration** and requires imports for `Selector`, `SelectionKey`, `ServerSocketChannel`, `StandardProtocolFamily`, and `InetSocketAddress`. The complete program in section 5 uses blocking mode to keep the code easy to study.

Important:

1. `ServerSocketChannel.validOps()` supports **`SelectionKey.OP_ACCEPT`**, not `OP_READ`/`OP_WRITE` for transferring data on the listener.
2. If the listener is **non-blocking** and no connection has arrived, `accept()` returns **`null`**.
3. When `accept` succeeds, the returned `SocketChannel` is **blocking**, even if the listener is non-blocking. To register the accepted channel for `OP_READ`/`OP_WRITE`, call `accepted.configureBlocking(false)` first.
4. `Selector.select(timeout)` is the selector's **event wait timeout**; it is not a substitute for application-level timeouts, flow control, or overall request deadlines.
5. Once a `SelectionKey` is processed, the event loop must properly manage and remove the selected-key entry. The abbreviated pattern above does not handle the full connection lifecycle on its own.

For a program with only one listener and one client, blocking mode is generally simpler to follow. Selector is appropriate when you need to multiplex many connections using non-blocking I/O.

## 8. Socket Options and socket() Differ Across Families

`ServerSocketChannel` has the APIs:

```java
server.supportedOptions();
server.setOption(StandardSocketOptions.SO_RCVBUF, 64 * 1024);
```

This is illustrative code requiring a `server` instance and importing `java.net.StandardSocketOptions`. **Do not assume every socket family supports the exact same set of options.**

According to the modern Javadoc:

| Family | Typical options that may be supported |
| --- | --- |
| Internet `INET`/`INET6` | `SO_RCVBUF`, `SO_REUSEADDR` |
| Unix-domain `UNIX` | `SO_RCVBUF` |
| Other providers | May include implementation-specific options |

If an application needs a specific option, check **`supportedOptions()`** and handle `UnsupportedOperationException` when unsupported; do not simply force every channel to use the same configuration. Options belonging to the **listening socket** also do not default to being identical to all options of an accepted `SocketChannel`.

One notable difference:

```java
java.net.ServerSocket traditional = server.socket();
```

For an Internet channel, `socket()` returns a corresponding `ServerSocket` for using the traditional socket API. However, for a **Unix-domain `ServerSocketChannel`**, `socket()` **may throw `UnsupportedOperationException`** per the API contract; do not assume `java.net.ServerSocket` can represent every family.

In new NIO code, prefer operating directly on `ServerSocketChannel`, `bind`, `accept`, and `setOption` rather than going through `socket()` unnecessarily.

## 9. Notable Exceptions

| Operation/scenario | Possible error/exception | How to handle |
| --- | --- | --- |
| `open(null)` | `NullPointerException` | Do not pass `null` as `ProtocolFamily` |
| Family unsupported by runtime/provider | `UnsupportedOperationException` | Check platform, JDK version, and choose an **intentional** fallback |
| OS/resource failure on `open` | `IOException` | Check socket resources, permissions, and configuration |
| `accept()` before `bind()` | `NotYetBoundException` | Call `bind` first |
| `bind` when already bound | `AlreadyBoundException` | Manage single bind and channel lifecycle clearly |
| Bind to a port already in use | Usually `BindException` | Choose a valid port, check other listeners |
| Address incompatible with family | `UnsupportedAddressTypeException` or corresponding socket/I/O error | Use the right `InetSocketAddress` or `UnixDomainSocketAddress` |
| `accept` after `close` | `ClosedChannelException` | Do not reuse a closed channel |
| Another thread closes channel during `accept` | `AsynchronousCloseException` | Handle lifecycle termination instead of blindly retrying |
| Current thread interrupted during blocking accept | `ClosedByInterruptException` per contract | Maintain proper cancellation/interrupt policy |
| Non-blocking server has no pending connection | **`accept()==null`** | Do not treat `null` as a disconnect error |

Catch exceptions at the **semantically accurate level**; do not use a broad `catch(Exception)` and report “IPv6 not supported” for all failures. Specifically:

- `UnsupportedOperationException` on `open(INET6)` signals that the provider does not support that family.
- `IOException` on `bind` can reflect a port already in use, permissions, address configuration, or network issues.
- `NotYetBoundException` is an **API ordering error**, not “the TCP server has no clients yet”.

## 10. Network Scope and Security When Binding

Choosing `ProtocolFamily` does not automatically bring TLS, authentication, or firewall rules. The **bind address** determines how broadly the socket is exposed on the network, combined with OS/firewall policy.

Examples:

| Bind address | Typical meaning |
| --- | --- |
| `127.0.0.1` | IPv4 loopback; accepts only local connections |
| `0.0.0.0` | IPv4 wildcard; may listen on all eligible IPv4 interfaces |
| `::1` | IPv6 loopback |
| `::` | IPv6 wildcard; reachability also depends on dual-stack/firewall |
| Unix-domain pathname | Local IPC by path; check ownership, permissions, symlink/path collisions |

**Do not open a server on `0.0.0.0` or `::` just to “make it work”** if the service is not supposed to accept connections from outside the machine. The runnable example in section 5 uses **IPv4 loopback** to avoid exposing a port to external networks.

When moving to production, add as required:

- Restrict connection sources using firewall/network policies or explicit bind addresses.
- **TLS** for connections needing confidentiality/integrity over TCP/IP; `INET`/`INET6` families do not enable TLS automatically.
- Application-level authentication/authorization, connection count limits, timeouts, and message size limits.
- Do not read a TCP stream as “each read is a message”; framing is required.
- Always close resources: listener, accepted channels, selector, and buffers according to lifecycle.
- With Unix-domain sockets, control **path, owner, permissions, cleanup, and unauthorized process access to the pathname**; local IPC does not make every client trustworthy.

## 11. Checklist for Choosing a Server Family

- [ ] Determine whether the service is a **TCP stream** or **UDP datagram**. If UDP, do not choose `ServerSocketChannel`.
- [ ] Clearly define the requirement: **IPv4, IPv6, or local Unix-domain IPC**.
- [ ] If targeting Java 15: only use `INET`/`INET6` with this overload; `UNIX` requires **JDK 16+**.
- [ ] Verify runtime/provider support for the family, especially IPv6 or Unix-domain.
- [ ] Create the listener with `ServerSocketChannel.open(family)` and **bind before accept**.
- [ ] Choose an explicit local address if access scope must be limited; use port 0 for demos or tests.
- [ ] Read back `getLocalAddress()` when you need the OS-assigned port.
- [ ] Use `try-with-resources` to close sockets and connections properly.
- [ ] When using a non-blocking selector, register **`OP_ACCEPT`**, handle `accept()==null`, and switch accepted channels to non-blocking if needed.
- [ ] Inspect `supportedOptions()` instead of assuming identical options across INET/UNIX.
- [ ] Do not assume IPv6 sockets support dual-stack identically on every platform.
- [ ] Define application-layer timeouts, framing, validation, and resource limits.
- [ ] Test on the real deployment OS/JDK/runtime image, not just on a dev machine.

## 12. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| `open(ProtocolFamily)` first appeared in Java 16 | The method has existed since **Java 15**; the **UNIX family** arrived in Java 16 |
| `INET` = TCP and `INET6` = UDP | `INET`/`INET6` distinguish IPv4/IPv6; ServerSocketChannel is a stream socket |
| `open(INET)` automatically binds to a port | You must call `bind(...)` |
| An open channel can immediately call `accept` | Unbound channels throw `NotYetBoundException` |
| `SocketChannel.accept` creates a listener | `accept` is a method on `ServerSocketChannel` returning a `SocketChannel` |
| `INET6` always accepts only IPv6 | Dual-stack/platform policies must be verified |
| `open(UNIX)` can bind `InetSocketAddress` | Use `UnixDomainSocketAddress` with Unix-domain channels |
| `socket()` supports all families | For Unix-domain channels, the API may throw `UnsupportedOperationException` |
| A non-blocking listener returns non-blocking accepted channels | Accepted channels start **blocking** |
| Non-blocking `accept` with no connections hangs | It returns `null`; handle it properly |
| `read(ByteBuffer)` returns exactly one message | TCP is a byte stream; framing and partial read/write handling are needed |
| Choosing `INET` secures traffic automatically | There is no TLS or authorization yet; bind and network still need configuration |

## 13. Exercises and Answers

**Exercise 1.** An application is required to run on **JDK 15**. Can you write `ServerSocketChannel.open(StandardProtocolFamily.INET)`? Can you write `open(StandardProtocolFamily.UNIX)`?

**Exercise 2.** A server calls `open(INET)` and then immediately calls `accept()` without calling `bind()`. What happens?

**Exercise 3.** A program uses `ServerSocketChannel.open(INET6)` on a machine that does not support IPv6. What might the API report and what should the application do?

**Exercise 4.** A server binds `127.0.0.1:0`. Where do you get the actual port, and does port 0 mean the server listens on port 0?

**Exercise 5.** The server has been switched to non-blocking mode and calls `accept()` when there is no pending connection. What is the result?

**Exercise 6.** A non-blocking listener receives a `SocketChannel`. If you want to use `Selector` to monitor reads/writes on the accepted channel, what must you watch out for?

**Exercise 7.** A team wants to use `ServerSocketChannel` to receive UDP datagrams for a telemetry service. Is that the right API?

**Exercise 8.** A service uses a Unix-domain socket with path `/tmp/demo.sock`. Does simply closing `ServerSocketChannel` guarantee every OS deletes the path and prevents anyone else from accessing it?

**Answers:**

1. `open(INET)` **yes**, because the overload has existed since Java 15. `StandardProtocolFamily.UNIX` **no**, it does not exist in JDK 15; it requires Java 16+ and platform support.
2. `accept()` throws **`NotYetBoundException`**. You must bind a local address first.
3. It may throw `UnsupportedOperationException` because the family is unsupported. Diagnose the environment, check IPv6 requirements, and choose an **intentional** fallback rather than silently switching families if doing so violates the contract.
4. After binding, call `(InetSocketAddress) server.getLocalAddress()`, then `getPort()`. Port 0 requests that the **OS pick an ephemeral port**, not a fixed listening port of 0.
5. It returns **`null`**, rather than blocking indefinitely; wait for events using a Selector or appropriate mechanism.
6. The accepted channel starts **blocking**; you must call `configureBlocking(false)` before registering `OP_READ`/`OP_WRITE` with `Selector`.
7. No. Use `DatagramChannel` or `DatagramSocket` for UDP; `ServerSocketChannel` is a stream listening channel.
8. No. Check filesystem/OS policy, access permissions, ownership, and manage pathname cleanup safely; do **not** assume close deletes the socket file on all platforms.

## Current Reference Documentation

- [Oracle Java SE 26 — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html): `open(ProtocolFamily)` (`@since 15`), `bind`, `accept`, `getLocalAddress`, options, and non-blocking semantics.
- [Oracle Java SE 26 — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html): `INET`, `INET6`, `UNIX` (`@since 16`).
- [Oracle Java SE 26 — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html): family-based client channel, `connect`, `read`, `write`.
- [Oracle Java SE 26 — SelectorProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/spi/SelectorProvider.html): default provider and `openServerSocketChannel(ProtocolFamily)`.
- [Oracle Java SE 26 — UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html): Unix-domain address type from Java 16.
- [OpenJDK — JEP 380: Unix-Domain Socket Channels](https://openjdk.org/jeps/380): adds Unix-domain stream sockets in Java 16.
- [Oracle Java SE 15 — ServerSocketChannel](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/ServerSocketChannel.html): milestone introducing the `open(ProtocolFamily)` overload in Java 15.