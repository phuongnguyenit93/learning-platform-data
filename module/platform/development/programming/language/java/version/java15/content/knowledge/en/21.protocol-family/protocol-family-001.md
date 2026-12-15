# SocketChannel.open(ProtocolFamily) in Java 15+: Choosing the Protocol Family When Opening a Socket Channel

> **Parent topic: Protocol family.** Starting in **Java 15**, `java.nio.channels.SocketChannel` has the `SocketChannel.open(ProtocolFamily family)` overload. Instead of only requesting a default Internet socket channel, an application can **specify the protocol family** when creating the channel: `StandardProtocolFamily.INET` (IPv4), `INET6` (IPv6), or, starting in **Java 16**, `UNIX` (Unix-domain stream socket). This is a way to select the socket type supported by the operating system/`SelectorProvider`; it **is not yet a connection to a remote peer** and does not by itself guarantee that IPv6 or Unix-domain sockets will be available in every environment.

This lesson uses knowledge and APIs still supported in modern Java. The standalone programs below compile with `javac --release 17` and were tested with JDK 24; any results depending on IPv6/Unix-domain sockets have their platform conditions clearly noted.

## 1. Objectives

After this lesson, you can:

1. Explain what `ProtocolFamily` is and why `SocketChannel.open(family)` takes **a family** rather than a remote address.
2. Distinguish `StandardProtocolFamily.INET`, `INET6`, `UNIX`, and the **Java 15 vs. Java 16** version milestones.
3. Compare the three overloads `SocketChannel.open()`, `open(ProtocolFamily)`, and `open(SocketAddress)` regarding their state after opening.
4. Open **compatible client and server channels** using `SocketChannel.open(family)` and `ServerSocketChannel.open(family)`, followed by `bind`/`connect`/`accept`.
5. Use `InetSocketAddress` properly for Internet sockets and `UnixDomainSocketAddress` for Unix-domain sockets.
6. Read/write a TCP or Unix-domain **byte stream** using `ByteBuffer` with loops that handle partial I/O.
7. Recognize `UnsupportedOperationException` (unsupported family), `UnsupportedAddressTypeException` (incompatible address type), `NotYetConnectedException`, and `IOException`.
8. Distinguish **protocol family**, **transport semantics (stream vs. datagram)**, **blocking/non-blocking**, **network availability**, and **authentication**.
9. Consider portability, filesystem paths/permissions for Unix-domain sockets, and resource management with `try-with-resources`.

## 2. What Is ProtocolFamily?

`java.net.ProtocolFamily` is an interface describing a **communication protocol family**. In the JDK, the `java.net.StandardProtocolFamily` enum implements that interface:

| Family | Meaning | Typical address type | Version notes |
| --- | --- | --- | --- |
| `StandardProtocolFamily.INET` | Internet Protocol Version 4 family, IPv4 | `InetSocketAddress` containing an `Inet4Address` | Existed before Java 15; `SocketChannel.open(family)` overload added in **Java 15** |
| `StandardProtocolFamily.INET6` | Internet Protocol Version 6 family, IPv6 | `InetSocketAddress` containing an `Inet6Address` | Availability depends on OS, VM, and configuration |
| `StandardProtocolFamily.UNIX` | Unix-domain local IPC, `AF_UNIX` | `UnixDomainSocketAddress` using a filesystem path | JDK NIO channel support added in **Java 16** / JEP 380 |

**Key point:** A family is **not** a hostname, port number, proxy, DNS resolver, or URL. `INET` and `INET6` indicate the Internet socket type; the specific address and port only appear when calling `bind(...)` or `connect(...)`.

### 2.1. Family Is Not Synonymous with TCP/UDP

`SocketChannel` is a **stream-oriented connecting channel**:
- With `INET`/`INET6`, this is normally a **TCP socket**.
- With `UNIX`, it is a **Unix-domain stream socket**, used for same-machine IPC.
- To send/receive **UDP datagrams**, use `DatagramChannel`/`DatagramSocket` — not `SocketChannel`.
- Do not infer that `SocketChannel.open(StandardProtocolFamily.UNIX)` creates a Unix-domain *datagram* socket. The JDK support here is a **stream socket channel**; Unix-domain datagrams are not provided as an equivalent replacement in this standard NIO API.

In other words, **the choice of channel class** determines the I/O model (stream or datagram); **the family** selects the appropriate protocol/address group within that model.

### 2.2. Why Specify a Family When Parameterless `open()` Exists?

`SocketChannel.open()` creates an Internet socket channel according to the default provider/configuration. Depending on the environment, the socket may support IPv4/IPv6 according to OS and JVM mechanisms. If a protocol explicitly requires IPv4, IPv6, or a Unix-domain stream, the overload accepting `ProtocolFamily` helps **express that requirement right at channel creation time**, instead of trying arbitrarily afterward.

Example:

~~~java
// Illustrative snippet inside a method declaring throws IOException.
// Required imports are shown in the complete examples below.
SocketChannel ipv4 =
    SocketChannel.open(StandardProtocolFamily.INET);
SocketChannel ipv6 =
    SocketChannel.open(StandardProtocolFamily.INET6);
SocketChannel local =
    SocketChannel.open(StandardProtocolFamily.UNIX);
~~~

Each call may open a channel successfully or fail depending on the supported families. In real code, **close channels** using `try-with-resources`; do not use the illustrative snippet above verbatim because it does not release resources.

## 3. Signature and Contract of `SocketChannel.open(ProtocolFamily)`

API:

~~~java
// API signature, not a standalone program.
public static SocketChannel open(ProtocolFamily family)
        throws IOException
~~~

It behaves equivalently to asking the **system-wide default `SelectorProvider`** to open a socket channel via `openSocketChannel(family)`. The result is a `SocketChannel` that:
- **Is open** (`isOpen() == true`) upon successful creation.
- **Is not connected** (`isConnected() == false`).
- Is in **blocking mode by default**, unless the application calls `configureBlocking(false)`.
- Has no peer yet; you must call `connect(remote)` (and manage connection establishment if non-blocking).
- Opening does not prove that the remote host is alive, that the port has a listener, or that authorization will succeed.

### 3.1. Overload Comparison Table

| Call | How is family/remote determined? | After returning successfully |
| --- | --- | --- |
| `SocketChannel.open()` | Provider creates default **Internet protocol socket** | **Open, not connected** |
| `SocketChannel.open(StandardProtocolFamily.INET)` | Requests the IPv4 family | **Open, not connected** |
| `SocketChannel.open(StandardProtocolFamily.INET6)` | Requests the IPv6 family | **Open, not connected** |
| `SocketChannel.open(StandardProtocolFamily.UNIX)` | Requests a Unix-domain stream socket (Java 16+) | **Open, not connected** |
| `SocketChannel.open(remoteAddress)` | Based on `SocketAddress`; current API accepts Internet/Unix-domain addresses | **Connected**, if no error occurs |
| `ServerSocketChannel.open(family)` | Opens a server channel of the same family | **Open, unbound**; requires `bind()` before `accept()` |

**Do not confuse** `open(ProtocolFamily)` with `open(SocketAddress)`. They share the same name, but the second overload can **connect immediately while opening**.

### 3.2. Important Exceptions

- `NullPointerException`: `family == null`.
- `UnsupportedOperationException`: `SelectorProvider` or the platform does not support the specified family; for example, `INET6` when IPv6 is unavailable.
- `IOException`: an I/O issue when opening the socket channel or during subsequent operations.
- `UnsupportedAddressTypeException`: when `connect/bind` uses a `SocketAddress` incompatible with the socket channel.
- `NotYetConnectedException`: reading/writing on a channel that is not yet connected.
- `UnresolvedAddressException`: an Internet remote address is unresolved when calling `connect` under its contract.
- `AlreadyConnectedException` or `ConnectionPendingException`: calling `connect` in an invalid state.
- `ConnectException` or another `IOException`: remote unreachable/refused, depending on the situation.
- `ClosedChannelException` and interruption/async-close conditions during channel operation.

Do not write a `catch (Exception)` and silently switch to another family if the protocol or security policy requires a fixed family. Log actionable errors and **fall back only** when the application has defined a safe, compatible alternative.

## 4. Pairing Client and Server with the Same Family

A `SocketChannel` is either a client-side connecting endpoint or a channel accepted by a server. To listen for new connections, use `ServerSocketChannel`. Minimal flow:

~~~text
Server                                          Client
------                                          ------
ServerSocketChannel.open(family)                SocketChannel.open(family)
        |                                               |
bind(local SocketAddress)                       connect(remote SocketAddress)
        |                                               |
accept() -> SocketChannel peer                          |
        |                                               |
read/write ByteBuffer  <------ byte stream ------> read/write ByteBuffer
        |                                               |
close peer / server                              close client
~~~

### 4.1. Address Types Must Match

| Family/Socket | Appropriate `SocketAddress` typically used | Should not be used |
| --- | --- | --- |
| `INET` | `new InetSocketAddress(ipv4, port)` | `UnixDomainSocketAddress` |
| `INET6` | `new InetSocketAddress(ipv6, port)` | `UnixDomainSocketAddress` |
| `UNIX` | `UnixDomainSocketAddress.of(path)` | `InetSocketAddress` |

**Nuance on dual stack:** `INET6` may interact with IPv4-mapped addresses depending on OS and VM settings. **Do not assert** that “INET6 always rejects every IPv4 endpoint” across all platforms. If a protocol requires pure IPv6, use an explicit IPv6 literal/address and verify with corresponding integration tests and OS configuration.

### 4.2. Opening Does Not Mean Binding or Connecting

- `ServerSocketChannel.open(family)`: creates a channel to act as a listener, but it is **unbound**.
- `server.bind(address)`: binds the server socket to a local address; for Internet sockets, port `0` can be used so the OS selects an ephemeral port.
- `SocketChannel.open(family)`: not yet connected; socket options can be configured or a local address bound if needed.
- `client.connect(remote)`: initiates the connection. **In blocking mode**, when it returns successfully, the channel is connected.
- `server.accept()`: returns a new connected `SocketChannel`; the server listener remains open to accept additional connections.
- `client.getRemoteAddress()` can be called after connecting to inspect the remote address; its address type reflects the family.

## 5. Example 1 — Selecting IPv4 with `INET` and Exchanging a TCP Stream

This program uses `StandardProtocolFamily.INET` on **both the listener and the client**, binds to the IPv4 loopback `127.0.0.1` on an ephemeral port, and exchanges `PING`/`PONG`.

**File `ExplicitFamilyIPv4Demo.java` — standalone, Java 17+:**

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

public class ExplicitFamilyIPv4Demo {
    static void writeFully(SocketChannel channel, String data)
            throws Exception {
        ByteBuffer buffer = StandardCharsets.UTF_8.encode(data);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }

    static String readExactly(SocketChannel channel, int count)
            throws Exception {
        ByteBuffer buffer = ByteBuffer.allocate(count);
        while (buffer.hasRemaining()) {
            if (channel.read(buffer) == -1) {
                throw new IllegalStateException(
                        "Unexpected end of stream");
            }
        }
        buffer.flip();
        return StandardCharsets.UTF_8.decode(buffer).toString();
    }

    public static void main(String[] args) throws Exception {
        try (SocketChannel defaultChannel = SocketChannel.open()) {
            System.out.println("defaultOpenNotConnected=" +
                    !defaultChannel.isConnected());
        }

        InetAddress loopback = InetAddress.getByAddress(
                new byte[] {127, 0, 0, 1});

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(
                         StandardProtocolFamily.INET);
             SocketChannel client =
                     SocketChannel.open(StandardProtocolFamily.INET)) {

            server.bind(new InetSocketAddress(loopback, 0));
            System.out.println("explicitOpenNotConnected=" +
                    !client.isConnected());

            client.connect(server.getLocalAddress());

            try (SocketChannel peer = server.accept()) {
                System.out.println("bothConnected=" +
                        (client.isConnected() && peer.isConnected()));
                System.out.println("remoteIsInetSocketAddress=" +
                        (client.getRemoteAddress()
                                instanceof InetSocketAddress));

                writeFully(client, "PING");
                System.out.println("serverRead=" +
                        readExactly(peer, 4));

                writeFully(peer, "PONG");
                System.out.println("clientRead=" +
                        readExactly(client, 4));
            }
        }
    }
}
~~~

**Run from the directory containing the file:**

~~~bash
javac --release 17 -encoding UTF-8 ExplicitFamilyIPv4Demo.java
java ExplicitFamilyIPv4Demo
~~~

**Verified stdout with JDK 24/Windows IPv4 loopback:**

~~~text
defaultOpenNotConnected=true
explicitOpenNotConnected=true
bothConnected=true
remoteIsInetSocketAddress=true
serverRead=PING
clientRead=PONG
~~~

### 5.1. Explanation

**`defaultOpenNotConnected=true`:** Parameterless `open()` only opens an Internet socket channel. It does not automatically send a SYN packet to any specific remote host.

**`explicitOpenNotConnected=true`:** Similarly, `open(INET)` selects the family at creation time, yet still does not know the remote endpoint; hence `isConnected() == false` before `connect()`.

**`bothConnected=true`:** `client.connect(...)` in blocking mode establishes a connection to the bound listener; `server.accept()` returns a connected server-side channel.

**`serverRead=PING`, `clientRead=PONG`:** The two channels exchange a byte stream. The `writeFully`/`readExactly` loops are essential because a single `write` or `read` call **is not guaranteed to process all bytes to be transferred** at once.

### 5.2. What Makes the Example Produce Stable Output?

- The server binds to `127.0.0.1` instead of a hostname that might resolve differently to IPv4 or IPv6.
- Port `0` lets the OS pick a free port, avoiding hardcoded port dependencies.
- Everything runs on a single machine, and the listener is already bound before `connect`.
- It uses the default blocking mode, avoiding unnecessary `Selector` logic.
- It sends exact 4 ASCII bytes per message and reads exact 4 bytes via a loop.
- It automatically closes client, peer, and listener with `try-with-resources`.

The result was verified in an environment with IPv4 loopback. If an OS/network sandbox blocks socket binding, the program can still throw `IOException`; that is an environmental issue, not proof that `open(INET)` was removed from Java.

## 6. Example 2 — Selecting IPv6 with `INET6` and Handling Unsupported Platforms

You must not assume every host has IPv6 enabled. Java and the OS may prohibit or disable IPv6. Therefore, this example creates an IPv6 loopback endpoint `::1` and accounts for unavailability instead of assuming it always succeeds.

**File `ExplicitFamilyIPv6Demo.java` — Java 17+:**

~~~java
import java.io.IOException;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

public class ExplicitFamilyIPv6Demo {
    static void send(SocketChannel channel, String text)
            throws IOException {
        ByteBuffer buffer = StandardCharsets.UTF_8.encode(text);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }

    static String readFour(SocketChannel channel)
            throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(4);
        while (buffer.hasRemaining()) {
            if (channel.read(buffer) < 0) {
                throw new IOException("Unexpected EOF");
            }
        }
        buffer.flip();
        return StandardCharsets.UTF_8.decode(buffer).toString();
    }

    public static void main(String[] args) throws Exception {
        InetAddress ipv6 = InetAddress.getByName("::1");
        System.out.println("literalIsIPv6=" +
                (ipv6 instanceof Inet6Address));

        try (ServerSocketChannel server =
                     ServerSocketChannel.open(
                         StandardProtocolFamily.INET6);
             SocketChannel client =
                     SocketChannel.open(
                         StandardProtocolFamily.INET6)) {

            server.bind(new InetSocketAddress(ipv6, 0));
            client.connect(server.getLocalAddress());

            try (SocketChannel peer = server.accept()) {
                send(client, "PING");
                System.out.println("ipv6RoundTrip=" +
                        "PING".equals(readFour(peer)));
            }
        } catch (UnsupportedOperationException | IOException ex) {
            System.out.println("ipv6Unavailable=" +
                    ex.getClass().getSimpleName());
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 ExplicitFamilyIPv6Demo.java
java ExplicitFamilyIPv6Demo
~~~

**Observed stdout on JDK 24 with working IPv6 loopback:**

~~~text
literalIsIPv6=true
ipv6RoundTrip=true
~~~

On a system with IPv6 disabled or encountering a network/bind error, the second line may instead be:

~~~text
ipv6Unavailable=UnsupportedOperationException
~~~

or an `IOException` subtype name, depending on the actual cause. **There is no single fixed “unavailable” output across all platforms.**

### 6.1. Beware of Dual-Stack Systems

`INET6` specifies the requested family; on some platforms, an IPv6 socket can also support IPv4-mapped connections, while on others it cannot. Be sure to:
- Use `::1` when you want to test IPv6 loopback.
- Do not rely on the hostname `localhost` to infer which address version is chosen.
- Verify behavior against the actual OS/VM, including settings like `java.net.preferIPv4Stack` if your application uses related properties.
- If an IPv6-only requirement is a **security/network policy**, configure and test at the corresponding OS/socket/network layer; choosing `ProtocolFamily` alone does not define all firewall/identity rules.

### 6.2. Do Not “Fall Back to IPv4” Unconditionally

Some applications allow IPv4/IPv6 dual support; others mandate IPv6 due to network architecture. When `open(INET6)` fails:
- If the protocol **permits** IPv4, you may implement a fallback strategy to `INET` with logging and tests.
- If the protocol **requires** IPv6-only, you must **fail closed** rather than silently redirecting traffic, because doing so could violate deployment/security constraints.

This is an application-level decision, not a retry/fallback behavior guaranteed by `SocketChannel.open(family)`.

## 7. Example 3 — Unix-Domain Stream Socket: `StandardProtocolFamily.UNIX` from Java 16

**JEP 380** introduced Unix-domain socket channels in JDK **16**. They use `UnixDomainSocketAddress` containing a filesystem path rather than an IP/port, and are suitable for **same-host IPC**. The `open(ProtocolFamily)` API has existed since Java 15; however, the `UNIX` family enum constant and its accompanying Unix-domain address type were added in Java 16.

This means:
- Source code using `StandardProtocolFamily.UNIX` requires JDK **16+**.
- Examples in this lesson use `--release 17` to ensure full API availability and keep the code Java LTS-compatible.
- On an OS/VM that does not support Unix-domain socket channels, opening may throw `UnsupportedOperationException`, or bind/connect operations may encounter `IOException`.
- This is a **stream socket**, not a Unix-domain datagram socket.
- `SocketChannel.socket()` does not apply to Unix-domain socket channels; calling this method may throw `UnsupportedOperationException`. Use NIO `SocketChannel` directly.

### 7.1. Complete Code — `UnixFamilyRoundTripDemo.java`

This program creates a dedicated temporary directory, uses the path `rpc.sock`, opens a server/client via `UNIX`, and exchanges `PING`/`PONG`. It closes the channels and attempts to clean up the filesystem path in `finally`.

~~~java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class UnixFamilyRoundTripDemo {
    static void writeFully(SocketChannel ch, String text)
            throws Exception {
        ByteBuffer buffer = StandardCharsets.UTF_8.encode(text);
        while (buffer.hasRemaining()) {
            ch.write(buffer);
        }
    }

    static String readExactly(SocketChannel ch, int length)
            throws Exception {
        ByteBuffer buf = ByteBuffer.allocate(length);
        while (buf.hasRemaining()) {
            if (ch.read(buf) < 0) {
                throw new IllegalStateException("Unexpected EOF");
            }
        }
        buf.flip();
        return StandardCharsets.UTF_8.decode(buf).toString();
    }

    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("java-uds-");
        Path path = directory.resolve("rpc.sock");

        try {
            UnixDomainSocketAddress address =
                    UnixDomainSocketAddress.of(path);

            try (ServerSocketChannel server =
                     ServerSocketChannel.open(
                         StandardProtocolFamily.UNIX);
                 SocketChannel client =
                     SocketChannel.open(
                         StandardProtocolFamily.UNIX)) {

                server.bind(address);
                client.connect(address);

                try (SocketChannel accepted = server.accept()) {
                    System.out.println("unixConnected=" +
                            (client.isConnected()
                                    && accepted.isConnected()));
                    System.out.println("unixRemoteAddressType=" +
                            (client.getRemoteAddress()
                                    instanceof UnixDomainSocketAddress));

                    writeFully(client, "PING");
                    System.out.println("serverRead=" +
                            readExactly(accepted, 4));

                    writeFully(accepted, "PONG");
                    System.out.println("clientRead=" +
                            readExactly(client, 4));
                }
            }
        } catch (UnsupportedOperationException ex) {
            System.out.println("unixUnsupported=true");
        } finally {
            Files.deleteIfExists(path);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 UnixFamilyRoundTripDemo.java
java UnixFamilyRoundTripDemo
~~~

**Verified stdout on JDK 24/Windows with Unix-domain sockets:**

~~~text
unixConnected=true
unixRemoteAddressType=true
serverRead=PING
clientRead=PONG
~~~

When the platform does not support `UNIX` and throws `UnsupportedOperationException`, the program prints the following instead of running the exchange flow:

~~~text
unixUnsupported=true
~~~

**Note:** Other errors such as a socket path that is too long, permissions, bind collisions, or OS I/O errors are intentionally not hidden by the demo. The example may throw `IOException` when encountering them; these are real errors to inspect rather than labeling them “UNIX unsupported”.

### 7.2. A Unix-Domain Socket Path Is Not an Ordinary Data File

`UnixDomainSocketAddress.of(path)` only **creates an address**; it does not open a channel or connect. `server.bind(address)` attaches the listener to a socket name in the filesystem. After use:
- Close accepted/client/server channels in the proper order.
- Clean up the socket path when appropriate; do not delete **a path not owned by your application**.
- Note that operating systems impose a **name/path length limit** for sockets (typically around 100 bytes; platform-dependent).
- If the app uses a fixed path, check for collisions, permissions, ownership, and *pre-creation/path hijacking* risks. Create an application-owned directory with an appropriate policy.
- A Unix-domain socket is host-local IPC and **does not automatically guarantee** peer identity or authorization. For sensitive data, evaluate OS permissions, peer credentials, and appropriate protocol checks.
- Creating a randomized temporary directory helps avoid collisions during tests; in production, a well-defined path and lifecycle policy are needed.

### 7.3. Why Not Use a Port Like TCP?

Unix-domain stream sockets are identified by a filesystem path (e.g., `/run/myservice.sock` or a corresponding path on Windows), rather than IP + TCP port. Therefore:

~~~java
// Illustrates the correct address type:
UnixDomainSocketAddress address =
    UnixDomainSocketAddress.of(Path.of("/run/myservice.sock"));

// Do not use InetSocketAddress for a UNIX SocketChannel:
SocketChannel channel =
    SocketChannel.open(StandardProtocolFamily.UNIX);
~~~

This snippet only illustrates types. Before `connect(address)`, a corresponding `UNIX` listener must exist, and the path may require permissions and existence; opening a channel does not create a server.

## 8. Example 4 — Family Opening Errors, Unconnected State, and Address Mismatch

The following example demonstrates:
- `open((ProtocolFamily)null)` is rejected.
- `open(INET)` starts disconnected; reading immediately causes `NotYetConnectedException`.
- Using `UnixDomainSocketAddress` on an `INET` socket fails due to mismatch.
- `socket()` on `INET` provides a `java.net.Socket` adapter.
- `socket()` on `UNIX` has no Internet socket adapter.

**File `FamilyBoundaryDemo.java` — standalone Java 17+:**

~~~java
import java.net.ProtocolFamily;
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.NotYetConnectedException;
import java.nio.channels.SocketChannel;
import java.nio.channels.UnsupportedAddressTypeException;
import java.nio.file.Path;

public class FamilyBoundaryDemo {
    public static void main(String[] args) throws Exception {
        try {
            SocketChannel.open((ProtocolFamily) null);
            System.out.println("nullFamilyRejected=false");
        } catch (NullPointerException expected) {
            System.out.println("nullFamilyRejected=true");
        }

        try (SocketChannel inet =
                     SocketChannel.open(StandardProtocolFamily.INET)) {
            System.out.println("inetStartsDisconnected=" +
                    !inet.isConnected());
            System.out.println("inetSocketAdapterPresent=" +
                    (inet.socket() != null));

            try {
                inet.read(ByteBuffer.allocate(1));
                System.out.println("unconnectedReadRejected=false");
            } catch (NotYetConnectedException expected) {
                System.out.println("unconnectedReadRejected=true");
            }

            try {
                inet.connect(UnixDomainSocketAddress.of(
                        Path.of("not-a-real.sock")));
                System.out.println("mismatchedAddressRejected=false");
            } catch (UnsupportedAddressTypeException expected) {
                System.out.println("mismatchedAddressRejected=true");
            }
        }

        try (SocketChannel unix =
                     SocketChannel.open(StandardProtocolFamily.UNIX)) {
            System.out.println("unixStartsDisconnected=" +
                    !unix.isConnected());
            try {
                unix.socket();
                System.out.println("unixSocketAdapterUnavailable=false");
            } catch (UnsupportedOperationException expected) {
                System.out.println("unixSocketAdapterUnavailable=true");
            }
        } catch (UnsupportedOperationException expected) {
            System.out.println("unixFamilyUnavailable=true");
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 FamilyBoundaryDemo.java
java FamilyBoundaryDemo
~~~

**Verified stdout on JDK 24 with both `INET` and `UNIX` available:**

~~~text
nullFamilyRejected=true
inetStartsDisconnected=true
inetSocketAdapterPresent=true
unconnectedReadRejected=true
mismatchedAddressRejected=true
unixStartsDisconnected=true
unixSocketAdapterUnavailable=true
~~~

If the OS/JVM does not support `UNIX`, the final branch may simply print:

~~~text
unixFamilyUnavailable=true
~~~

after the `INET` lines. Other I/O exceptions should be investigated separately; not every failure should be treated as an unsupported feature.

### 8.1. Why Does `null` Not Mean “Default”?

`SocketChannel.open()` is the parameterless overload for requesting a default Internet socket. `SocketChannel.open((ProtocolFamily)null)` is **not** interpreted as the default overload; it throws `NullPointerException`.

To avoid overload confusion in code holding a `ProtocolFamily family` variable, validate input configuration and only call `open()` if the application truly **intends** not to specify a family.

### 8.2. Why Does `socket()` Differ?

`SocketChannel.socket()` is a bridge to `java.net.Socket` when the channel is an Internet protocol socket. For a Unix-domain channel, that adapter is unsupported according to the Javadoc.

If you are writing an API abstraction shared by `INET` and `UNIX`, avoid hard-coupling to `java.net.Socket`; reading, writing, and closing directly through `SocketChannel` and the appropriate `SocketAddress` types will be more consistent.

## 9. Blocking vs. Non-Blocking: Family Does Not Dictate How Waiting Works

Both Internet socket channels and Unix-domain socket channels participate in the NIO model. `open(family)` does not automatically make I/O **non-blocking**:

~~~java
// Illustrative snippet inside a method, not a standalone program.
try (SocketChannel ch =
        SocketChannel.open(StandardProtocolFamily.INET)) {
    ch.configureBlocking(false);

    // Once you have a compatible remote address:
    boolean connectedImmediately = ch.connect(remote);

    if (!connectedImmediately) {
        // In practice: register Selector/OP_CONNECT,
        // then call finishConnect() once ready.
    }
}
~~~

**Correct rules:**

- Channels are created in **blocking mode** by default.
- In blocking mode, `connect(remote)` waits until setup completes or fails.
- In non-blocking mode, `connect(remote)` may return `false` while the connection is pending.
- Use `Selector` and `SelectionKey.OP_CONNECT`, and call `finishConnect()` to complete per contract. Do not treat `connect() == false` as a failed connection.
- Do not call `read/write` as if the connection were complete when `isConnected() == false`.
- For stream I/O, `read/write` can be partial. In non-blocking mode, `read` may return `0`; do not write an infinite busy-spin loop without an event loop or timeout.

`family` is only the protocol/socket class choice; blocking, selector, buffering, and framing are separate design axes.

## 10. TCP/Unix-Domain Is a Byte Stream and Does Not Preserve Message Boundaries

The two examples above exchange `PING` and `PONG` with a known 4-byte size for simplicity. In real applications, one `write` call **does not correspond** to one `read` call. TCP and Unix-domain streams do not remember application message boundaries.

Example:

~~~text
Sender:
    write("HELLO")
    write("WORLD")

Receiver may observe:
    read("HELLOWORLD")
or
    read("HEL"), read("LOWOR"), read("LD")
...
~~~

You must have **framing**:
- Length prefix: payload byte count followed by the payload.
- Delimiter with clear escaping, for text-based protocols.
- A standardized format such as HTTP framing when appropriate.

Ensure:
1. Safe length parsing with a maximum frame size limit.
2. `readFully` reads the exact required bytes and handles EOF mid-frame.
3. `writeFully` does not assume a single `write` sends everything.
4. Standard encoding such as UTF-8.
5. Timeouts, backpressure, flow control, and peer disconnect handling.

Do not use plain newlines for arbitrary binary data without escaping rules. Changing the family from `INET` to `UNIX` **does not** turn a byte stream into message-oriented datagrams.

## 11. Provider/OS Support: Do Not Look Only at the Enum

`SocketChannel.open(family)` calls `SelectorProvider.provider().openSocketChannel(family)`. The default provider is selected according to JDK configuration and can vary across platforms or deployment environments. The Javadoc for `SelectorProvider.openSocketChannel(ProtocolFamily)` specifies that the default implementation may reject unsupported families.

### 11.1. Things to Check Before Deployment

| Factor | Questions to answer |
| --- | --- |
| Java version | Running at least **Java 15** for the overload, and **Java 16** if using `UNIX`? |
| JVM provider | Does the provider support the requested family; is a custom provider in use? |
| IPv6 | Is IPv6 enabled on the OS/VM/container/network namespace? |
| Internet bind/connect | Are IP/interface and port available, and allowed by firewall/ACL? |
| Unix-domain sockets | Does the OS support `AF_UNIX`, is the path valid, and are file/directory permissions appropriate? |
| Unix-domain path length | Does the resolved absolute path exceed the platform limit? |
| Unix socket cleanup | Is the socket path properly cleaned up upon crash/restart? |
| Selector/non-blocking | Does the event loop handle pending connects and partial reads/writes properly? |
| Error policy | Do you distinguish unsupported family, wrong address, connection refused, permission denied, timeout, and shutdown? |

**Do not treat `StandardProtocolFamily.valueOf("UNIX")` succeeding as proof that the OS supports Unix-domain sockets.** The enum constant existing in the JDK does not guarantee native socket creation/bind/connect will succeed.

### 11.2. Beware of `java.net.preferIPv4Stack`

Depending on the JVM/platform, the `java.net.preferIPv4Stack` system property can affect which stack Internet sockets use. Deployments pinning a specific family should run integration tests against the actual configuration.

Do not automatically toggle that property to “fix” errors without understanding IPv4/IPv6 constraints and deployment policy. If users genuinely need IPv6, verify OS IPv6, network namespace, interfaces, and firewall.

### 11.3. `UnsupportedOperationException` Differs from `IOException`

- `UnsupportedOperationException`: The requested family **is not supported** by the provider/platform in that situation.
- `IOException`: A concrete I/O failure during creation, bind, connect, accept, or transfer.
- `UnsupportedAddressTypeException`: Invalid channel/address pairing; usually a programming or configuration bug.
- `NotYetConnectedException`: Channel state violation when performing I/O.

Do not log “UNIX unsupported” when the real cause is **Permission denied** or a path collision. In multi-platform systems, accurate error classification is key to troubleshooting.

## 12. Security: Choosing a Family Does Not Authenticate the Peer

### 12.1. Internet TCP Sockets

`SocketChannel.open(INET)` or `open(INET6)` only determines the network protocol family. It:
- Does not enable TLS automatically.
- Does not verify certificates or hostnames.
- Does not prove the remote server has the expected identity merely because TCP connect succeeded.
- Does not check application authorization.
- Does not turn `InetSocketAddress` into a signed identity.

For sensitive traffic, use TLS with certificate/hostname validation and appropriate policies, or a properly designed transport/security layer.

### 12.2. Unix-Domain Sockets

Unix-domain IPC usually does not traverse the network outside the host, but **local** does not mean “nobody else can access it”:
- If the filesystem path resides in a public directory, another process could squat on the name or spoof the listener.
- File permissions and ownership must be designed per OS.
- If peer verification is needed, use OS peer credentials/socket options where supported alongside a trust policy; do not infer identity from the path string.
- Close and clean up the path promptly, and do not delete a socket path that the application does not own.
- In containers, clearly determine mount namespace/path visibility and who can access the socket.

**Same process/machine** guarantees neither a trusted service nor that binary payloads do not need validation.

## 13. Which Overload Should You Choose in an Application?

| Requirement | Recommended API |
| --- | --- |
| Need a default Internet socket channel without pinning IPv4/IPv6 | `SocketChannel.open()` |
| Pin IPv4 family because the protocol/deployment requires it | `SocketChannel.open(StandardProtocolFamily.INET)` |
| Pin IPv6 family and check IPv6 availability | `SocketChannel.open(StandardProtocolFamily.INET6)` |
| Use local Unix-domain stream IPC (Java 16+) | `SocketChannel.open(StandardProtocolFamily.UNIX)` |
| Know remote `InetSocketAddress`, want to create and connect immediately | `SocketChannel.open(remote)` |
| Know remote `UnixDomainSocketAddress`, want to open/connect immediately (Java 16+) | `SocketChannel.open(remote)` |
| Server/listener of the same family | `ServerSocketChannel.open(family)` then `bind` |
| UDP/datagram transport | `DatagramChannel.open(...)` or `DatagramSocket`, **not** `SocketChannel` |

### 13.1. Should You Always Call `open(ProtocolFamily)`?

Not necessarily. For HTTP clients, database drivers, or high-level libraries, it is usually better to use a maintained library/protocol client so it manages DNS, IPv4/IPv6, connect timeouts, TLS, pooling, and retries appropriately.

`open(family)` is useful when you are directly building a network client/server/IPC component and have a specific reason to select a family. Avoid hardcoding `INET6` when your product wants dual-stack and an IPv6 environment is not guaranteed.

## 14. Common Mistakes

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| Assuming `open(INET)` is already connected to the server | It only creates the channel; no remote yet | Call `connect(remote)` |
| Assuming `open(ProtocolFamily)` chooses UDP/TCP | Family differs from transport model | Choose `SocketChannel` for streams or `DatagramChannel` for UDP |
| Using `StandardProtocolFamily.UNIX` and passing `InetSocketAddress` | Incompatible address type | Use `UnixDomainSocketAddress.of(path)` |
| Using `StandardProtocolFamily.INET` and passing `UnixDomainSocketAddress` | Family mismatch | Use the right Internet address type |
| Mistaking `open(SocketAddress)` for creating an unconnected socket | That overload creates and connects | Choose the overload matching your intent |
| Assuming `INET6` is available on every machine | IPv6 may be disabled or unsupported | Handle `UnsupportedOperationException` / `IOException` |
| Assuming Java 15 has `StandardProtocolFamily.UNIX` | Unix-domain socket support arrived in **Java 16** | Use JDK 16+; this lesson uses Java 17+ |
| Assuming the existence of the `UNIX` enum is enough | OS/provider/path might not support it | Test bind/connect in integration tests |
| Calling `channel.socket()` for `UNIX` | `java.net.Socket` adapter is unsupported | Use NIO `SocketChannel` |
| Using `open(null)` to select the default | `null` is rejected | Use the `open()` overload |
| Reading/writing before `connect/finishConnect` | Channel is not yet connected | Check state and finish connecting |
| Treating `connect() == false` as a failure | In non-blocking mode, that means pending | `Selector`/`OP_CONNECT` then `finishConnect()` |
| Assuming one `write` == one `read` | Streams do not preserve message boundaries | Framing and partial read/write handling |
| Hardcoding a very long Unix-domain path | OS imposes path length limits | Keep paths short and check platform limits |
| Forgetting to delete the socket path | Subsequent binds may fail | Clean up after closing; verify owner/path |
| Automatically falling back to IPv4 when IPv6 fails | May violate protocol/security policy | Fail or fall back only when designed to do so |
| Assuming Internet TCP connect provides authentication | Connect is not TLS | Secure transport and verify peers |
| Assuming a Unix-domain path is inherently trusted | Other processes may access it if permissions are weak | Directory permissions, peer checks if needed |

## 15. Exercises with Answers

**Question 1.** `SocketChannel.open(StandardProtocolFamily.INET)` returns a channel successfully. What is `isConnected()`?

**Answer:** `false`. `open(family)` only creates the channel; `connect(remote)` is needed to establish a connection.

**Question 2.** What is the difference between `SocketChannel.open()` and `SocketChannel.open(StandardProtocolFamily.INET6)`?

**Answer:** `open()` creates a default Internet socket according to the provider/platform; `open(INET6)` explicitly requests the IPv6 family and may be unsupported if IPv6 is unavailable. Both start out unconnected.

**Question 3.** Will code using `StandardProtocolFamily.UNIX` run on Java 15?

**Answer:** **No** on standard Java 15 JDKs: the `open(ProtocolFamily)` overload appeared in 15, whereas the `UNIX` enum constant and Unix-domain channel support were added in Java 16. Use Java 16+; this lesson's examples use 17+.

**Question 4.** Why is `SocketChannel.open(StandardProtocolFamily.UNIX).socket()` not a standard way to communicate?

**Answer:** `socket()` is a `java.net.Socket` adapter for Internet protocol sockets and does not support Unix-domain channels per API. Use NIO `SocketChannel` and `ByteBuffer`.

**Question 5.** If you want to bind a listener on IPv4 loopback with an OS-chosen port, which APIs must you use?

**Answer:** `ServerSocketChannel.open(StandardProtocolFamily.INET)` then `bind(new InetSocketAddress(ipv4Loopback, 0))`. Then the client uses `SocketChannel.open(INET)`/`connect(server.getLocalAddress())`, and the server calls `accept()`.

**Question 6.** Why can `SocketChannel.open(StandardProtocolFamily.INET6)` fail before calling `connect`?

**Answer:** The provider/platform may not support IPv6 or may have IPv6 disabled; the contract allows `UnsupportedOperationException`, in addition to I/O errors. `open(family)` already requests creating a native socket of that family.

**Question 7.** `SocketChannel.open(StandardProtocolFamily.INET)` followed by `connect(UnixDomainSocketAddress.of(path))` is rejected. How do you fix it?

**Answer:** Open a `UNIX` channel (Java 16+) and use `UnixDomainSocketAddress`, or if Internet communication is intended, use an appropriate `InetSocketAddress`. Do not force mismatched address types.

**Question 8.** A program runs `write("HELLO")` then `write("WORLD")`. Can the receiver get `"HELLOWORLD"` in a single `read`?

**Answer:** **Yes**. Neither TCP nor Unix-domain streams preserve message boundaries; you must use length-prefix or delimiter framing if separate messages are needed.

**Question 9.** Does non-blocking `connect(remote)` returning `false` prove the server refused the connection?

**Answer:** **No**. The connection may simply be pending; monitor readiness with `Selector`, call `finishConnect()`, and handle actual errors.

**Question 10.** Does `SocketChannel.open(StandardProtocolFamily.INET)` guarantee encrypted data and server authentication?

**Answer:** **No**. It only creates an Internet TCP stream channel of the requested family. TLS, peer identity verification, and authorization must be added by an appropriate protocol/library.

**Question 11.** A Unix-domain socket uses a filesystem path. Can you allow all users/processes on the same machine to access it since it is local IPC?

**Answer:** You should not assume so. Check directory/socket ownership and permissions as well as peer verification policies. “Local” is not synonymous with “trusted”.

**Question 12.** If a tool/server must run on OSes where Unix-domain sockets might not be supported, how should you design it?

**Answer:** Detect actual support via open/bind/connect with proper error handling; if policy permits, provide a localhost TCP option with proper authentication; otherwise, fail with a clear reason. Do not assume `UNIX` always works just because the enum constant exists.

## 16. Key Takeaways

- **`SocketChannel.open(ProtocolFamily)` was added in Java 15**; it chooses the socket family on open and **does not auto-connect**.
- **`INET` = IPv4, `INET6` = IPv6** as the family selection; availability and dual-stack behavior depend on OS/VM.
- **`UNIX` = Unix-domain stream IPC from Java 16**, using `UnixDomainSocketAddress` instead of `InetSocketAddress`, and not using `socket()` like Internet channels.
- **`SocketChannel` is stream-oriented**, not UDP; family differs from transport model.
- **Proper API pairing:** `ServerSocketChannel.open(family)` → `bind`/`accept`; `SocketChannel.open(family)` → `connect`; handle partial `read/write`.
- **Distinguish overloads:** `open()` and `open(family)` start unconnected; `open(remote)` returns connected if successful.
- **Proper error handling:** unsupported family, address mismatch, pending/unconnected state, and I/O errors cannot be lumped together.
- **Do not overlook security:** family chooses networking/IPC, and does not automatically provide TLS, authentication, or authorization; Unix paths also need permission/ownership policies.
- **Java 17+ examples** verified on JDK 24 are modern and do not rely on deprecated APIs.

## 17. Current Official Documentation

- [Java SE 26 — `SocketChannel`: `open()`, `open(ProtocolFamily)`, `open(SocketAddress)`, `connect`, and `socket()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Java SE 26 — `ServerSocketChannel`: `open(ProtocolFamily)` and `bind`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [Java SE 26 — `SelectorProvider`: `openSocketChannel(ProtocolFamily)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/spi/SelectorProvider.html)
- [Java SE 26 — `StandardProtocolFamily`: INET, INET6, UNIX](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html)
- [Java SE 26 — `UnixDomainSocketAddress`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnixDomainSocketAddress.html)
- [Java SE 26 — `DatagramChannel` to distinguish UDP from stream channels](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html)
- [JEP 380 — Unix-Domain Socket Channels (Java 16)](https://openjdk.org/jeps/380)
- [Java SE 15 — `SocketChannel.open(ProtocolFamily)` introduced in JDK 15](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/SocketChannel.html)
