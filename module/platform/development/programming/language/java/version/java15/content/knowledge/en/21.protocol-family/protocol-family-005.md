# SelectorProvider and Opening Channels by Protocol Family (Java 15)

> **Objective:** Understand the role of `java.nio.channels.spi.SelectorProvider` in NIO; distinguish **provider**, **ProtocolFamily**, **channel kind**, and **socket address**; know how to open `SocketChannel`, `ServerSocketChannel`, and `DatagramChannel` with the right `INET`/`INET6` protocol family, coordinate with `Selector`, handle unsupported providers/families, and recognize Unix-domain stream socket support in modern Java. This lesson belongs to Java 15's **Protocol family** group. The presented APIs **remain applicable today**, without relying on internal `sun.nio.*` classes or deprecated mechanisms; test programs use **Java 17+** with preview disabled.

## 1. What Is Directly Related to Java 15?

`SelectorProvider` has existed since **Java 1.4** to supply NIO implementations for selectable channels and selectors. `ProtocolFamily` along with `StandardProtocolFamily.INET`/`INET6` and `SelectorProvider.openDatagramChannel(ProtocolFamily)` have existed since **Java 7**.

The key addition in **Java 15** is two provider methods for **opening TCP-style stream channels by protocol family**:

~~~java
SelectorProvider provider = SelectorProvider.provider();

SocketChannel client =
        provider.openSocketChannel(StandardProtocolFamily.INET);

ServerSocketChannel server =
        provider.openServerSocketChannel(StandardProtocolFamily.INET);
~~~

This is an **in-method snippet**, requiring imports for `java.nio.channels.*`, `java.nio.channels.spi.SelectorProvider`, `java.net.StandardProtocolFamily`, and `IOException`/channel-closing management.

Also added in Java 15 are the static factories that delegate to the default provider:

~~~java
SocketChannel client =
        SocketChannel.open(StandardProtocolFamily.INET);

ServerSocketChannel server =
        ServerSocketChannel.open(StandardProtocolFamily.INET);
~~~

Both `open(ProtocolFamily)` APIs are marked **Since: 15** in the Javadoc. When no family is specified, `SocketChannel.open()` and `ServerSocketChannel.open()` use the system's default Internet protocol socket behavior.

**Do not attribute all of NIO/providers/families to Java 15.** Distinguish the timeline milestones:

| API / feature | Available since | Meaning |
| --- | --- | --- |
| `SelectorProvider`, `SocketChannel`, `ServerSocketChannel`, `DatagramChannel`, `Selector` | Java 1.4 | NIO provider architecture and selectable channels |
| `ProtocolFamily`, `StandardProtocolFamily.INET`/`INET6` | Java 7 | Representation of IPv4/IPv6 protocol families |
| `DatagramChannel.open(ProtocolFamily)` | Java 7 | Opens a UDP channel with an explicit IP family |
| `SelectorProvider.openDatagramChannel(ProtocolFamily)` | Java 7 | Provider factory for UDP by family |
| `SelectorProvider.openSocketChannel(ProtocolFamily)` | **Java 15** | Provider factory for stream client selecting a family |
| `SelectorProvider.openServerSocketChannel(ProtocolFamily)` | **Java 15** | Provider factory for stream server selecting a family |
| `SocketChannel.open(ProtocolFamily)`, `ServerSocketChannel.open(ProtocolFamily)` | **Java 15** | Static factories delegating to the default provider |
| `StandardProtocolFamily.UNIX`, Unix-domain socket channels | **Java 16** | Local interprocess communication via filesystem paths |
| `SelectorProvider.provider()` / `Selector.open()` | Pre-Java 15 APIs | Obtains the default provider and a selector supplied by the provider |

**Learning significance:** Java 15 gave stream channel APIs the ability to **request a specific protocol family**, matching the earlier datagram API. On modern Java, the three commonly seen standard families are `INET`, `INET6`, and `UNIX`, but **not every channel kind supports every family**.

## 2. Distinguish Four Concepts Before Writing Code

| Concept | Definition | Examples |
| --- | --- | --- |
| **SelectorProvider** | Implementation supplier for selectors/channels | `SelectorProvider.provider()` |
| **ProtocolFamily** | Socket protocol family requested when creating a channel | `StandardProtocolFamily.INET`, `INET6`, `UNIX` |
| **Channel kind** | Transport model / endpoint kind being created | `DatagramChannel` (datagram), `SocketChannel` (stream client), `ServerSocketChannel` (stream listener) |
| **SocketAddress** | Concrete address used for bind/connect/send | `InetSocketAddress` (IP+port), `UnixDomainSocketAddress` (path) |

**A family is not synonymous with a transport.** `INET` means selecting the **IPv4** address family; it does not mean TCP or UDP on its own. The channel kind decides the I/O model:

- `DatagramChannel` with `INET`: **UDP/IPv4**.
- `SocketChannel` with `INET`: **TCP/IPv4 stream**.
- `ServerSocketChannel` with `INET`: **TCP/IPv4 listener**.
- `SocketChannel` or `ServerSocketChannel` with `UNIX`: **Unix-domain stream socket** when supported by JDK/OS.
- `DatagramChannel` with `UNIX`: **unsupported** under current JDK APIs.

**A provider is not a network protocol.** `SelectorProvider` is the mechanism for selecting Java NIO's **I/O implementation**. Choosing a different provider does not encrypt connections, turn UDP into TCP, or make an unsupported family supported.

## 3. Standard Protocol Families: INET, INET6, UNIX

Java defines `java.net.ProtocolFamily` and `java.net.StandardProtocolFamily`:

~~~java
StandardProtocolFamily.INET
StandardProtocolFamily.INET6
StandardProtocolFamily.UNIX
~~~

**`INET`:** The **IPv4** family. For reliable test programs, usually bind `127.0.0.1` with port `0` so the OS picks a free local port. This is a loopback configuration and does not accept connections from external networks.

**`INET6`:** The **IPv6** family. Can bind the IPv6 loopback `::1` when OS/JVM support it. Do not assume every runtime has IPv6; some machines/configurations disable IPv6 or use JVM properties affecting the IP stack. Opening this family may throw `UnsupportedOperationException` or `IOException`.

**`UNIX`:** The **Unix-domain socket** family for local IPC, added in **Java 16**, not Java 15. With `SocketChannel`/`ServerSocketChannel`, the address is typically a `UnixDomainSocketAddress` holding a filesystem path. Support depends on platform/provider, and **`DatagramChannel.open(UNIX)` cannot be used** in current JDKs.

| Family | Compatible address | DatagramChannel | SocketChannel | ServerSocketChannel |
| --- | --- | --- | --- | --- |
| `INET` | `InetSocketAddress` using IPv4 | Yes, when OS supports IPv4 | Yes | Yes |
| `INET6` | `InetSocketAddress` using IPv6 | Yes if IPv6 is enabled | Yes if IPv6 is enabled | Yes if IPv6 is enabled |
| `UNIX` (Java 16+) | `UnixDomainSocketAddress` | **Unsupported** | Yes if platform/provider supports | Yes if platform/provider supports |

**Do not equate INET6 with “IPv4+IPv6 always work together”.** IPv4-mapped IPv6, dual-stack, socket options, and multicast depend on OS/JVM. When a protocol requires IPv4 or IPv6, choose the family explicitly and verify via an actual test rather than inferring from an unbound `getLocalAddress()`.

## 4. What Is `SelectorProvider.provider()`?

~~~java
import java.nio.channels.spi.SelectorProvider;

SelectorProvider defaultProvider = SelectorProvider.provider();
~~~

`provider()` returns the **JVM-wide singleton default provider** at runtime. The first invocation selects the provider following the Javadoc's lookup sequence; subsequent calls return the **same provider instance**.

Broadly speaking, the provider is selected via:

1. The JVM system property `java.nio.channels.spi.SelectorProvider` if defined, pointing to the corresponding provider class name.
2. Service-provider configuration in `META-INF/services/java.nio.channels.spi.SelectorProvider` when discovered by the runtime.
3. If no alternative configuration exists, **the default provider supplied by the JDK/platform**.

**Do not configure a custom provider just to choose IPv4/IPv6.** Use `open(StandardProtocolFamily.INET/INET6)` first. Configuring an alternate provider is specialized work for custom I/O implementations, requiring knowledge of constructors, class loading, modules, provider compatibility, and JVM lifetime.

**Do not instantiate internal implementation classes like `sun.nio.ch.*` directly.** Those class names are not stable public APIs. Application code should use **`SelectorProvider.provider()` or the static factories** so the JDK selects the right implementation.

### Static Factories Are the Entry Point to the Default Provider

The static factories use the default provider:

~~~java
DatagramChannel dc = DatagramChannel.open(StandardProtocolFamily.INET);
SocketChannel sc = SocketChannel.open(StandardProtocolFamily.INET);
ServerSocketChannel ssc =
        ServerSocketChannel.open(StandardProtocolFamily.INET);
Selector selector = Selector.open();
~~~

By design, they correspond to calling:

~~~java
SelectorProvider p = SelectorProvider.provider();

DatagramChannel dc = p.openDatagramChannel(StandardProtocolFamily.INET);
SocketChannel sc = p.openSocketChannel(StandardProtocolFamily.INET);
ServerSocketChannel ssc =
        p.openServerSocketChannel(StandardProtocolFamily.INET);
Selector selector = p.openSelector();
~~~

These are **two ways to create new objects that are equivalent in requested provider**, **not the same channel object**. In real code, place channels/selectors in `try-with-resources` to close them. Do not copy both blocks consecutively into the same method with duplicate variable names as shown above.

## 5. Three Family-Aware Provider Factory Methods and Compatibility Milestones

| Provider method | Return type | Since | General behavior |
| --- | --- | --- | --- |
| `openDatagramChannel(ProtocolFamily family)` | `DatagramChannel` | 1.7 | Creates a datagram channel with the selected family; rejects unsupported families |
| `openSocketChannel(ProtocolFamily family)` | `SocketChannel` | **15** | Creates an unconnected stream client with the selected family |
| `openServerSocketChannel(ProtocolFamily family)` | `ServerSocketChannel` | **15** | Creates an unbound stream listener with the selected family |
| `openSelector()` | `AbstractSelector` | 1.4 | Creates a selector tied to the provider |
| `openDatagramChannel()` | `DatagramChannel` | 1.4 | No family specified; chosen by platform/provider |
| `openSocketChannel()` | `SocketChannel` | 1.4 | Default Internet protocol stream client |
| `openServerSocketChannel()` | `ServerSocketChannel` | 1.4 | Default Internet protocol stream listener |

### Why Can the Two New Stream Overloads Throw UnsupportedOperationException on Custom Providers?

The `SelectorProvider` Javadoc defines the **default implementation** of `openSocketChannel(ProtocolFamily)` and `openServerSocketChannel(ProtocolFamily)` to **check that family is non-null and then throw `UnsupportedOperationException`**. A custom provider wishing to support family-aware factories must supply appropriate overrides.

Therefore:

- **An older provider** may still support parameterless `openSocketChannel()`, yet **not support** `openSocketChannel(INET)`.
- A family name being a standard enum constant **does not guarantee every provider supports it**.
- Catching `UnsupportedOperationException` in the right scope reports **lack of support**, not a reason to silently switch to another transport/family when the contract mandates a specific family.
- `openDatagramChannel(ProtocolFamily)` has existed since Java 7 and is an **abstract method** on the provider, without a similar default implementation to the two stream overloads above.

**Clarifying the API boundary:** Differences in **Since milestones** and **default implementations** are why it matters to understand the Java 15 additions rather than treating every provider factory as completely uniform overloads.

## 6. Newly Created Channels Still Need Bind/Connect

**Opening a channel does not complete a connection.**

For a TCP client:

~~~java
try (SocketChannel client =
             SocketChannel.open(StandardProtocolFamily.INET)) {
    System.out.println(client.isConnected()); // false
    client.connect(remoteInetSocketAddress);
}
~~~

`remoteInetSocketAddress` is a valid `InetSocketAddress` supplied by the application; the code only illustrates in-method usage. `SocketChannel.open(INET)` creates an **unconnected** socket. To transfer data, you must `connect` to a server.

For a TCP server:

~~~java
try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.INET)) {
    server.bind(new InetSocketAddress(
            InetAddress.getByName("127.0.0.1"), 0));
    // server.accept() can wait for incoming connections.
}
~~~

A newly opened server channel is **unbound**. Calling `accept()` before `bind(...)` throws `NotYetBoundException`. Port `0` during bind lets the OS choose; retrieve the actual port with `server.getLocalAddress()`.

For UDP:

~~~java
try (DatagramChannel udp =
             DatagramChannel.open(StandardProtocolFamily.INET)) {
    udp.bind(new InetSocketAddress(
            InetAddress.getByName("127.0.0.1"), 0));
    // udp.receive(buffer) to receive; udp.send(buffer, target) to send.
}
~~~

A newly opened `DatagramChannel` is **unconnected**; `send(ByteBuffer,target)` and `receive(ByteBuffer)` can be used even without `connect`. `DatagramChannel`'s `read`/`write` require a **connected peer**. Explicit `bind` gives control over the local address; some I/O operations can auto-bind if unbound.

**Do not mix up addresses:** `INET/INET6` use `InetSocketAddress`, whereas Unix-domain streams use `UnixDomainSocketAddress`. Providing the wrong address type can cause `UnsupportedAddressTypeException`; family and address are **two things that must match**.

## 7. Complete Java 17+ Program: Default Provider, UDP, TCP, and Selector

Create the file **ProtocolFamilyProviderDemo.java**; the program uses **IPv4 loopback** so it does not depend on IPv6 or Unix-domain support. It verifies:

1. `SelectorProvider.provider()` returns the **same singleton**.
2. `DatagramChannel.open(INET)` and `provider.openDatagramChannel(INET)` share the same provider.
3. `provider.openSelector()` creates a selector from the same provider, usable with the channel.
4. UDP sends a datagram, the selector signals readable, and the exact bytes are received.
5. `provider.openServerSocketChannel(INET)` and `provider.openSocketChannel(INET)` create TCP endpoints, connect, and transfer data successfully.
6. `DatagramChannel.open(UNIX)` is rejected with `UnsupportedOperationException` per current APIs.

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.net.SocketAddress;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.channels.spi.SelectorProvider;
import java.nio.charset.StandardCharsets;

public class ProtocolFamilyProviderDemo {
    public static void main(String[] args) throws Exception {
        SelectorProvider provider = SelectorProvider.provider();
        System.out.println("defaultProviderSingleton="
                + (provider == SelectorProvider.provider()));

        InetAddress ipv4Loopback = InetAddress.getByName("127.0.0.1");

        try (DatagramChannel receiver =
                     provider.openDatagramChannel(StandardProtocolFamily.INET);
             DatagramChannel sender =
                     DatagramChannel.open(StandardProtocolFamily.INET);
             Selector selector = provider.openSelector();
             ServerSocketChannel server =
                     provider.openServerSocketChannel(StandardProtocolFamily.INET);
             SocketChannel client =
                     provider.openSocketChannel(StandardProtocolFamily.INET)) {

            System.out.println("receiverProviderMatches="
                    + (receiver.provider() == provider));
            System.out.println("senderProviderMatches="
                    + (sender.provider() == provider));
            System.out.println("selectorProviderMatches="
                    + (selector.provider() == provider));
            System.out.println("serverProviderMatches="
                    + (server.provider() == provider));
            System.out.println("clientProviderMatches="
                    + (client.provider() == provider));
            System.out.println("datagramInitiallyUnconnected="
                    + !receiver.isConnected());
            System.out.println("clientInitiallyUnconnected="
                    + !client.isConnected());

            receiver.bind(new InetSocketAddress(ipv4Loopback, 0));
            receiver.configureBlocking(false);
            receiver.register(selector, SelectionKey.OP_READ);

            sender.send(
                    ByteBuffer.wrap(
                            "udp-v4".getBytes(StandardCharsets.UTF_8)),
                    receiver.getLocalAddress());

            int selected = selector.select(3000);
            if (selected == 0) {
                throw new AssertionError("No readable datagram");
            }

            ByteBuffer udpData = ByteBuffer.allocate(64);
            SocketAddress udpSender = receiver.receive(udpData);
            if (udpSender == null) {
                throw new AssertionError("Receive returned no datagram");
            }
            udpData.flip();
            String udpMessage =
                    StandardCharsets.UTF_8.decode(udpData).toString();

            System.out.println("udpPayload=" + udpMessage);
            System.out.println("udpSenderPresent=" + (udpSender != null));
            System.out.println("receiverIpv4="
                    + (((InetSocketAddress) receiver.getLocalAddress())
                            .getAddress() instanceof java.net.Inet4Address));

            selector.selectedKeys().clear();

            server.bind(new InetSocketAddress(ipv4Loopback, 0));
            client.connect(server.getLocalAddress());
            try (SocketChannel accepted = server.accept()) {
                System.out.println("tcpConnected="
                        + (client.isConnected() && accepted.isConnected()));
                System.out.println("acceptedProviderMatches="
                        + (accepted.provider() == provider));

                ByteBuffer outgoing = ByteBuffer.wrap(
                        "tcp-v4".getBytes(StandardCharsets.UTF_8));
                while (outgoing.hasRemaining()) {
                    client.write(outgoing);
                }

                ByteBuffer incoming = ByteBuffer.allocate(64);
                int size = accepted.read(incoming);
                if (size <= 0) {
                    throw new AssertionError("No TCP data");
                }
                incoming.flip();

                System.out.println("tcpPayload="
                        + StandardCharsets.UTF_8.decode(incoming));
            }
            System.out.println("serverIpv4="
                    + (((InetSocketAddress) server.getLocalAddress())
                            .getAddress() instanceof java.net.Inet4Address));
        }

        try {
            DatagramChannel.open(StandardProtocolFamily.UNIX).close();
            System.out.println("unixDatagram=UNEXPECTED");
        } catch (UnsupportedOperationException expected) {
            System.out.println("unixDatagram=UnsupportedOperationException");
        }
    }
}
~~~

Run in the directory containing the file, with Java 17+:

~~~bash
javac --release 17 -encoding UTF-8 ProtocolFamilyProviderDemo.java
java ProtocolFamilyProviderDemo
~~~

**Stdout compiled and verified in an environment with IPv4 loopback and the default provider:**

~~~text
defaultProviderSingleton=true
receiverProviderMatches=true
senderProviderMatches=true
selectorProviderMatches=true
serverProviderMatches=true
clientProviderMatches=true
datagramInitiallyUnconnected=true
clientInitiallyUnconnected=true
udpPayload=udp-v4
udpSenderPresent=true
receiverIpv4=true
tcpConnected=true
acceptedProviderMatches=true
tcpPayload=tcp-v4
serverIpv4=true
unixDatagram=UnsupportedOperationException
~~~

**Environment note:** Network policies may block even loopback connections in a sandbox, causing network/timeout errors despite valid code and APIs. `selector.select(3000)` waits for readiness up to about 3 seconds; it **does not guarantee the datagram arrived in every environment**. The program asserts if no packet arrives instead of printing a false success.

## 8. Explaining the Results: Provider Identity Is Not Channel Identity

`defaultProviderSingleton=true` confirms two calls to `SelectorProvider.provider()` in the same JVM return the **same provider object**.

`receiverProviderMatches`, `senderProviderMatches`, `selectorProviderMatches`, `serverProviderMatches`, and `clientProviderMatches` all being true show that:

- The channel created via `provider.openDatagramChannel(INET)` holds a reference to that provider.
- The channel created via **static** `DatagramChannel.open(INET)` was created by the **same default provider**.
- The selector created via `provider.openSelector()` belongs to that provider.
- Both stream client/server channels opened via the provider belong to the default provider.
- The channel returned by `server.accept()` also belongs to the corresponding provider in the test environment.

**Key point:** `receiver.provider() == sender.provider()` being true **does not mean receiver == sender**. They are **two distinct UDP sockets** that merely share the same provider implementation. Do not infer same port, same queue, same peer, or same connection from provider identity.

### `INET` and IPv4 Addresses

In the example, `INET` together with `InetAddress.getByName("127.0.0.1")` ensures the actual bound address is IPv4. `receiverIpv4=true` and `serverIpv4=true` verify `Inet4Address` after binding. Do not rely on internal provider strings to identify a family; use standard APIs and the desired addresses.

### Why Did Both the UDP Message and TCP Message Succeed?

Both used `INET`, yet:

- UDP sent **one datagram** `udp-v4` and received it with `DatagramChannel.receive`; `Selector` reported readiness of the non-blocking channel.
- TCP established a **stream connection** via `client.connect(server.getLocalAddress())` and `server.accept()`; then `write` and `read` transferred the bytes `tcp-v4`.

This is practical proof that **protocol family and channel kind are independent**. Choosing IPv4 does not automatically turn all channels into UDP or TCP.

### `unixDatagram=UnsupportedOperationException`

The JDK supports `UNIX` for stream channels on suitable platforms, and **does not** support `UNIX` in `DatagramChannel.open(ProtocolFamily)`. This **does not** mean no Unix-domain datagram API exists anywhere in the world; only that **Java's current DatagramChannel specification** does not permit it.

## 9. SelectorProvider and Selector: Must Have Compatible Providers

A selector and channel can be registered together via:

~~~java
SelectorProvider provider = SelectorProvider.provider();

try (DatagramChannel dc =
             provider.openDatagramChannel(StandardProtocolFamily.INET);
     Selector selector = provider.openSelector()) {
    dc.configureBlocking(false);
    SelectionKey key = dc.register(selector, SelectionKey.OP_READ);
    // Wait on selector.select(timeout) then process readiness.
}
~~~

This is an **in-method illustrative snippet**. With no sender, adding an unbounded `select()` call would hang.

### Registration Rules

1. The channel must be **selectable** and in **non-blocking mode** before `register`.
2. `interestOps` must be among the operations supported by the channel. For datagrams, reading/writing: `OP_READ` and `OP_WRITE`.
3. The selector must belong to a **compatible provider** for the selectable channel. Using another incompatible custom provider causes `register` to throw **`IllegalSelectorException`**.
4. `selector.select(timeout)` reports readiness and **does not read bytes automatically**; you must call `channel.receive/read`.
5. After handling `selectedKeys`, you must **remove/update handled keys** so stale readiness is not reprocessed.
6. When finished, close the selector and channels; use `try-with-resources` and do not hold file descriptors indefinitely.

**Do not use `SelectionKey.OP_ACCEPT` for `DatagramChannel`.** `OP_ACCEPT` is only valid for server socket channels supporting accept; `OP_CONNECT` applies to socket channels during non-blocking connect. `validOps()` indicates the valid interest operations.

### Common Mistake During Registration

~~~java
DatagramChannel udp =
        DatagramChannel.open(StandardProtocolFamily.INET);
Selector selector = Selector.open();

// udp.register(selector, SelectionKey.OP_READ);
// Wrong if udp is still blocking.
~~~

Calling register while blocking causes **`IllegalBlockingModeException`**. You must do:

~~~java
udp.configureBlocking(false);
udp.register(selector, SelectionKey.OP_READ);
~~~

This is illustrative code; close `udp`/`selector` or put them in `try-with-resources`. Switching a channel **back to blocking** while it still has valid selector registrations is also invalid; cancel the keys and wait for deregistration to process first.

## 10. IPv6 Is a Capability to Check, Not a Guaranteed Default

Example explicitly selecting IPv6:

~~~java
try (DatagramChannel ipv6 =
             DatagramChannel.open(StandardProtocolFamily.INET6)) {
    // Can bind to ::1 when IPv6 is permitted.
}
~~~

**Do not** rely on family-less `DatagramChannel.open()` and guess that the JVM picked IPv6 (or supports both IPv4 and IPv6 simultaneously). The Javadoc states that when no argument is passed, the family is **platform- and configuration-dependent**. If a program joins an **IPv6 multicast group**, the datagram socket's family must match that group.

### Multi-Environment Deployment Practice

If the application requires IPv6:

- Request `StandardProtocolFamily.INET6` **explicitly**.
- Use the corresponding `Inet6Address`/`InetSocketAddress`.
- Verify open/bind/connect capability in the **real environment**.
- Handle `UnsupportedOperationException` or `IOException` when support is absent.
- If IPv6 is a **mandatory requirement**, do not silently fall back to IPv4 and claim the security/network contract is preserved.
- If the protocol permits both, design an **intentional fallback policy**, log the actual family, and test connectivity.

**Do not repeat a rule like “INET6 always includes INET”** as a Java rule: IPv4-mapped IPv6 and dual-stack interactions vary by OS, JVM, and socket configuration.

## 11. Unix-Domain Stream Channels in Java 16+: Distinguish Accurately from Java 15

`StandardProtocolFamily.UNIX` and Unix-domain socket channels were standardized **starting in Java 16**, building on the family-selection overloads introduced in Java 15. They remain supported in modern Java.

~~~java
try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.UNIX);
     SocketChannel client =
             SocketChannel.open(StandardProtocolFamily.UNIX)) {
    // To communicate for real, the server must bind using UnixDomainSocketAddress.
    // Then the client connects to the same UnixDomainSocketAddress.
}
~~~

This is an **illustrative snippet**. It only checks **opening stream endpoints**, without binding/connecting or sending data. On unsupported platforms, `open(UNIX)` can throw `UnsupportedOperationException` or `IOException`.

In real usage:

- Use `UnixDomainSocketAddress.of(path)` for a **filesystem path** address.
- Check path length limits for the OS; Unix-domain socket name limits typically vary across platforms.
- Manage permissions, filesystem access rights, and socket file lifecycle.
- After closing the server socket, the pathname file may remain on disk; the application must clean it up per policy if it created the path.
- Do not pass `InetSocketAddress` for a Unix-domain endpoint or `UnixDomainSocketAddress` for an IP endpoint.
- Do not look for `DatagramChannel.open(UNIX)` as a way to open a Unix datagram socket with standard Java NIO.

**Subtle point:** `openSocketChannel(ProtocolFamily)` existing since **Java 15** does not mean `StandardProtocolFamily.UNIX` existed in Java 15 itself. Examples here use Java 17 to test both the Java 15 milestone and **Java 16+** capabilities still current today without conflating timelines.

## 12. Second Program: Conditionally Probing Family Support

Create the file **ProtocolFamilyOptionalDemo.java**. It does not bind, open real network ports, or create Unix socket files. Its goal is to check **whether the provider supports opening channels by family**, not to test peer connectivity.

~~~java
import java.io.IOException;
import java.net.StandardProtocolFamily;
import java.nio.channels.DatagramChannel;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.channels.spi.SelectorProvider;

public class ProtocolFamilyOptionalDemo {
    public static void main(String[] args) throws Exception {
        SelectorProvider provider = SelectorProvider.provider();

        try (DatagramChannel datagram6 =
                     provider.openDatagramChannel(StandardProtocolFamily.INET6)) {
            System.out.println("ipv6Available=true");
            System.out.println("ipv6ProviderMatches="
                    + (datagram6.provider() == provider));
        } catch (UnsupportedOperationException | IOException unsupported) {
            System.out.println("ipv6Available=false");
        }

        try (ServerSocketChannel server =
                     provider.openServerSocketChannel(StandardProtocolFamily.UNIX);
             SocketChannel client =
                     provider.openSocketChannel(StandardProtocolFamily.UNIX)) {
            System.out.println("unixStreamAvailable=true");
            System.out.println("unixProviderMatches="
                    + (server.provider() == provider
                    && client.provider() == provider));
        } catch (UnsupportedOperationException | IOException unsupported) {
            System.out.println("unixStreamAvailable=false");
        }

        try (DatagramChannel unsupported =
                     provider.openDatagramChannel(StandardProtocolFamily.UNIX)) {
            System.out.println("unixDatagram=UNEXPECTED");
        } catch (UnsupportedOperationException expected) {
            System.out.println("unixDatagram=UnsupportedOperationException");
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 ProtocolFamilyOptionalDemo.java
java ProtocolFamilyOptionalDemo
~~~

**Stdout from the test environment run:**

~~~text
ipv6Available=true
ipv6ProviderMatches=true
unixStreamAvailable=true
unixProviderMatches=true
unixDatagram=UnsupportedOperationException
~~~

**Do not treat `ipv6Available=true` and `unixStreamAvailable=true` as mandatory output on every OS.** If the platform lacks support, the program can print `ipv6Available=false` or `unixStreamAvailable=false` instead, by design. Furthermore, **being able to open a channel** does not prove bind/listen/connect and needed options all work; to conclude deployment readiness, test those steps.

**Distinguishing support probing from standard behavior:** For `DatagramChannel`, `UNIX` is unsupported per API; the program prints `unixDatagram=UnsupportedOperationException` on the tested JDK. For `SocketChannel`/`ServerSocketChannel`, Unix-domain stream support is OS/provider-dependent, so it is not fixed as an assertion.

## 13. Network Contracts: TCP Stream and UDP Datagram Despite Same Family

Choosing `INET` for both UDP and TCP does not give both APIs the same semantics.

### UDP / DatagramChannel

- Each `send(ByteBuffer,target)` transmits **one datagram** to the target (if successful).
- `receive(ByteBuffer)` receives **one datagram** and returns the sender's address.
- If the receive buffer is too small, excess datagram bytes can be **discarded**, not left behind as a subsequent chunk.
- UDP does not guarantee delivery, ordering, deduplication, confidentiality, or peer identity.
- UDP can be `connect`ed to pick a default peer, yet that is **not a TCP handshake**.

### TCP / SocketChannel

- TCP provides an **ordered stream of bytes** within a connection, without preserving the boundaries of each `write` as packet messages.
- A `read` call can read **fewer bytes** than the sender's `write`, especially with larger payloads or non-blocking I/O.
- The example in section 7 used the very short string `tcp-v4`, so a single `read` happened to suffice in the test environment; **do not use that assumption as framing for a real protocol**.
- Production code needs explicit **message framing** (fixed-length header, length prefix, escaped delimiter, or protocol parser) and a read loop until complete message/EOF/error.
- `SocketChannel.connect` in non-blocking mode may require `finishConnect`; use `SelectionKey.OP_CONNECT` when implementing an NIO event loop.

**Separating semantics from family:** `INET6` changes addresses to IPv6, yet does not turn TCP into datagrams or turn UDP into a reliable connection.

## 14. Common Errors and How to Handle Them

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| `UnsupportedOperationException` opening a family | Provider/OS does not support the family; e.g., `UNIX` on datagram | Check compatibility; fall back only when protocol allows |
| `IOException` on open/bind/connect | Resource limits, OS policy, network config | Report real error, clean up, retry if policy permits |
| `NullPointerException` with null family | API requires non-null `ProtocolFamily` | Validate configuration before calling factory |
| `UnsupportedAddressTypeException` | Mismatched family and address type | Pair `INET/INET6` with `InetSocketAddress`, `UNIX` with `UnixDomainSocketAddress` |
| `BindException` | Port/path already in use or forbidden | Use port 0 in tests; free resources / fix permissions |
| `NotYetBoundException` on `server.accept` | Server channel is not bound yet | Bind address before accepting |
| `NotYetConnectedException` on `client.read/write` | Stream client is not connected yet | Complete `connect`/`finishConnect` properly |
| `IllegalBlockingModeException` on register | Channel is still in blocking mode | `configureBlocking(false)` then register |
| `IllegalSelectorException` on register | Channel and selector belong to incompatible providers | Create them from the same provider |
| `IllegalArgumentException` on interestOps | Invalid operations for the channel kind | Check `validOps()` |
| `ClosedChannelException` | Channel already closed | Stop I/O, create a new channel if needed |
| Non-blocking UDP `receive` returns `null` | No datagram ready yet | Wait for `Selector` or retry per event loop |
| TCP `read` returns fewer bytes | Stream does not preserve message boundaries | Implement framing + read loop |
| IPv6 does not run despite valid code | OS/JVM disabled IPv6 or wrong address | Feature detection, inspect actual config |
| Unix socket path fails to bind | Unsupported OS, long path/permissions, or stale file | Use valid path, clean up per ownership |
| Selector shows readiness yet app sees no data | Readiness may change due to another thread reading/closing | Check returned state; do not assume data stays ready forever |

**Do not catch all exceptions and turn them into success.** A factory failing to open a channel is a configuration/support or resource error that must be handled specifically. If a family is a security requirement (e.g., local-only IPC), **do not automatically fall back to an IP network socket**, unintentionally expanding the access surface.

## 15. Custom SelectorProvider: When Is It Actually Needed?

`java.nio.channels.spi` is a **service-provider interface (SPI)**. A custom provider can implement I/O multiplexing for specialized environments and override the factories. This is for very specific needs, not a required step to use `StandardProtocolFamily.INET`.

The relationship can be viewed as:

~~~text
Application
   |
   +-- DatagramChannel.open(INET)
   +-- SocketChannel.open(INET)
   +-- ServerSocketChannel.open(INET)
   +-- Selector.open()
             |
             v
    SelectorProvider.provider()
             |
             +-- openDatagramChannel(family)
             +-- openSocketChannel(family)
             +-- openServerSocketChannel(family)
             +-- openSelector()
             |
             v
       OS / JDK I/O implementation
~~~

**Benefit of the public abstraction:** The application does not need to know the concrete underlying classes; the JDK can evolve implementations across releases while preserving the public API contract.

**If you truly use a custom provider:**

- Ensure the created selector and channels are **compatible**.
- Understand that `openSocketChannel(ProtocolFamily)` and `openServerSocketChannel(ProtocolFamily)` have default methods that **throw `UnsupportedOperationException`** if not overridden; testing only the family-less overloads is insufficient.
- Use a consistent provider for resources you want to multiplex together.
- Do not let configuration code randomly swap providers while the application is running. `provider()` is the default instance selected at JVM/provider initialization.
- Do not depend on `sun.nio.ch.*` names or private impl classes; they have no compatibility guarantee.
- Test on the actual deployment JDKs/providers; do not assume a third-party provider supports all standard families.

**For most modern Java code**, the static factory methods are enough; only access `SelectorProvider.provider()` directly when you genuinely need to check provider identity, create consistent resources, or integrate SPIs.

## 16. Availability and Security Are Not Inferred from the Family Name

Choosing `INET`, `INET6`, or `UNIX` determines the **protocol and address scope**, yet does not automatically apply security controls.

- **INET/INET6:** Limit binds to loopback when serving only local tests/services; binding a wildcard can make the app reachable over other network interfaces. Firewalls/network policies still need to be designed.
- **UNIX:** Typically relies on filesystem paths and OS permissions; control who can create/access the socket path, handle leftover files after closing, and do not assume local means automatically authenticated clients.
- **TCP:** Does not encrypt automatically. If confidentiality/integrity is needed, use TLS or an appropriate secure protocol.
- **UDP:** Does not guarantee delivery, authenticity, or confidentiality. Use appropriate protection (such as DTLS if deployment architecture supports it), message validation, and replay/rate limiting as needed.
- **Provider:** Can be configured by the runtime environment. Avoid accepting arbitrary provider names from user input that could load untrusted code.
- **Fallback:** Reject unsupported configurations per policy. For example, a service requiring local-only `UNIX` **should not silently open an `INET` wildcard**, altering the security boundary.

In production servers, add logging/analyzers for the actual family, bind address, and provider identity **without logging sensitive packet data** to verify that protocol selection is correct.

## 17. Checklist for Choosing the Right Provider/Family Before Deployment

| Question | Passing criteria |
| --- | --- |
| What is the minimum Java version? | Java 15+ for stream `open(ProtocolFamily)`; Java 16+ for `UNIX`; example code uses Java 17 |
| Is the transport UDP or TCP stream? | Right `DatagramChannel` or `SocketChannel/ServerSocketChannel` |
| Need IPv4 or IPv6? | Choose `INET`/`INET6`; matching bind/connect addresses |
| Need Unix-domain IPC? | Stream sockets only, platform supported, valid path/permissions |
| Using a custom SelectorProvider? | Confirm family-overload support and selector compatibility |
| Do selector and channel share the same provider? | `channel.provider() == selector.provider()` in the single default provider case |
| Is the channel switched to non-blocking? | `configureBlocking(false)` before registering |
| Are the right selection operations chosen? | `OP_READ`/`OP_WRITE`/`OP_CONNECT`/`OP_ACCEPT` matching `validOps()` |
| After opening, are bind/connect done properly? | Server binds before accept; stream client connects before I/O |
| Is ByteBuffer managed properly? | `position`/`limit`/`flip`; TCP partial reads/writes, UDP truncation |
| Does the platform actually support IPv6/Unix domain? | Test open **and** bind/connect as needed; handle unsupported cleanly |
| Could fallback break security requirements? | Never silently turn local Unix IPC into a network socket |
| Are resources cleaned up? | `try-with-resources` for channels/selectors; Unix path cleanup if created |
| Tested across JDK/OS/provider changes? | Regression tests on both supported and unsupported environments |

## 18. Common Misconceptions

1. **“SelectorProvider first appeared in Java 15.”** False: the class has existed since Java 1.4; the two stream overloads taking `ProtocolFamily` arrived in Java 15.
2. **“`openDatagramChannel(ProtocolFamily)` is a new Java 15 API.”** False: it has existed since Java 7.
3. **“`StandardProtocolFamily.UNIX` is a Java 15 constant.”** False: added in **Java 16**.
4. **“Family `INET` always means UDP.”** False: UDP vs. TCP depends on the channel kind.
5. **“`INET6` definitely supports both IPv4 and IPv6 simultaneously.”** False: dual-stack depends on platform/config.
6. **“`DatagramChannel.open(UNIX)` works because the JDK supports Unix-domain sockets.”** False: DatagramChannel does not support UNIX per Javadoc.
7. **“`SocketChannel.open(INET)` is already connected.”** False: `connect` is needed.
8. **“`ServerSocketChannel.open(INET)` is already listening.”** False: `bind` is needed.
9. **“Two channels with the same `provider()` use the same endpoint.”** False: provider is the implementation; each factory opens a new channel.
10. **“You can register a blocking channel with a Selector.”** False: non-blocking mode is required.
11. **“Selector reporting ready means the payload is read automatically.”** False: the application must call `receive/read`.
12. **“Every third-party provider supports `openSocketChannel(INET)` because it has parameterless open.”** False: the default method of a custom provider's family overload may throw UnsupportedOperationException.
13. **“Specifying a protocol family switches the provider implementation.”** False: family is a factory input; the default provider remains whatever the JVM selected.
14. **“`SelectorProvider.provider()` creates a new provider every time.”** False: it returns the JVM's default singleton.
15. **“Changing the system property after the provider is chosen switches existing channels' providers.”** False: the provider is chosen at initialization and bound to created objects.
16. **“`INET` and `UNIX` use the same SocketAddress type.”** False: IP uses `InetSocketAddress`, Unix IPC uses `UnixDomainSocketAddress`.
17. **“One TCP write means the peer reads exactly one message.”** False: TCP is a byte stream; framing is required.
18. **“A successful UDP send proves the packet reached the destination.”** False: UDP packets can be lost, delayed, duplicated, or reordered.
19. **“A UNIX local socket automatically provides TLS or full authentication.”** False: appropriate policies and checks are required.
20. **“If UNIX is unsupported, falling back to an INET wildcard is equivalent.”** False: that can expose the service to external networks.
21. **“`Selector` works with any option without checking validOps.”** False: interest ops must match the channel kind.
22. **“Opening an IPv6 channel proves end-to-end IPv6 protocol works.”** False: you must test bind/connect/route and policy if required.

## 19. Practice Exercises and Passing Criteria

**Exercise 1 — Distinguish API chronology.** Tabulate `SelectorProvider`, `openDatagramChannel(ProtocolFamily)`, `openSocketChannel(ProtocolFamily)`, `openServerSocketChannel(ProtocolFamily)`, and `StandardProtocolFamily.UNIX`. **Pass** when you accurately state Java 1.4/7/15/16 milestones without calling everything “new in Java 15”.

**Exercise 2 — Default provider identity.** Call `SelectorProvider.provider()` twice and compare with `==`. **Pass** when it evaluates to `true` and you explain why the default provider is shared JVM-wide.

**Exercise 3 — Static factory vs. provider factory.** Open `DatagramChannel.open(INET)` and `provider.openDatagramChannel(INET)`. **Pass** when both have `provider()==defaultProvider` yet are **not** the same channel object.

**Exercise 4 — TCP via provider.** Use `provider.openServerSocketChannel(INET)` and `provider.openSocketChannel(INET)`, bind loopback/port 0, connect, and accept. **Pass** when you send/receive `tcp-v4` and distinguish a TCP stream from a datagram.

**Exercise 5 — UDP and Selector.** Create a receiver via the provider, configure non-blocking, register `OP_READ`, and send a packet from another channel. **Pass** when you receive `udp-v4`, the sender address is non-null, and you know `Selector` does not read on the app's behalf.

**Exercise 6 — Blocking mode.** Try `register` while the channel is blocking, then switch to non-blocking. **Pass** when you explain `IllegalBlockingModeException` and fix the ordering.

**Exercise 7 — INET6 support.** Run `ProtocolFamilyOptionalDemo` on two different environments if available. **Pass** when you understand support is platform-dependent and `ipv6Available=false` is not a compile error.

**Exercise 8 — UNIX support.** Run `openSocketChannel(UNIX)` and `openServerSocketChannel(UNIX)` in Java 17+, if supported. **Pass** when you know the actual address is `UnixDomainSocketAddress` and `DatagramChannel.open(UNIX)` is unsupported.

**Exercise 9 — Wrong family/address.** Try passing a Unix-domain address to an IP channel or vice versa. **Pass** when you recognize `UnsupportedAddressTypeException` and avoid dangerous fallback.

**Exercise 10 — Custom provider.** An older custom provider opens parameterless `SocketChannel` fine, yet `openSocketChannel(INET)` throws `UnsupportedOperationException`. **Pass** when you explain the default implementation since Java 15 and the need to override it to support the family overload.

**Exercise 11 — TCP framing.** Split a large message across multiple writes; the reader uses an accumulating loop. **Pass** when it does not assume one `read` gets the full message, whether the family is `INET` or `INET6`.

**Exercise 12 — Multicast.** Design a UDP channel that needs to join an IPv4 or IPv6 group. **Pass** when you pick the protocol family matching the group address and network interface rather than relying on the parameterless default.

**Exercise 13 — Cleanup.** Use `try-with-resources` for client, server, UDP channels, and selector; manage the Unix socket path if applicable. **Pass** when no sockets/file descriptors are leaked and no paths outside ownership are left behind.

**Exercise 14 — Security decision.** A service must permit only local IPC via Unix-domain sockets. **Pass** when if UNIX is unsupported, the application fails clearly rather than silently opening a TCP network socket with a wildcard bind.

## 20. Official Documentation (Still Current)

- [Java SE 25 — SelectorProvider](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/spi/SelectorProvider.html): default provider, SPI, `openDatagramChannel(ProtocolFamily)` (since 1.7), `openSocketChannel(ProtocolFamily)` and `openServerSocketChannel(ProtocolFamily)` (since **15**), default behavior of custom providers.
- [Java SE 15 — SelectorProvider](https://docs.oracle.com/en/java/javase/15/docs/api/java.base/java/nio/channels/spi/SelectorProvider.html): cross-reference for when the two family-aware stream overloads appeared in Java 15.
- [Java SE 25 — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/StandardProtocolFamily.html): `INET`, `INET6`, `UNIX`, and the Java 16 milestone for `UNIX`.
- [Java SE 25 — DatagramChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html): `open(ProtocolFamily)`, IP/multicast family, non-blocking events, `UNIX` limitation.
- [Java SE 25 — SocketChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SocketChannel.html): `open(ProtocolFamily)`, stream connect/read/write, and Unix-domain support.
- [Java SE 25 — ServerSocketChannel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/ServerSocketChannel.html): `open(ProtocolFamily)`, bind/accept, and family-specific behavior.
- [Java SE 25 — Selector](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html): provider, readiness, selectedKeys, cancellation, and selection.
- [Java SE 25 — UnixDomainSocketAddress](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/UnixDomainSocketAddress.html): filesystem path for Unix-domain IPC.
- [Java SE 25 — ProtocolFamily](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/ProtocolFamily.html): interface representing a protocol family.

**Takeaway:** `SelectorProvider` is the **NIO implementation provider**, while `ProtocolFamily` is the **parameter choosing the address/protocol family**; they are not the same thing. **Java 15 added `openSocketChannel(ProtocolFamily)` and `openServerSocketChannel(ProtocolFamily)`**, whereas the datagram overload has existed since Java 7. `INET`/`INET6` are for IP sockets, and `UNIX` (added in Java 16) is for **local stream IPC**, not `DatagramChannel`. Opening a channel by family **does not bind or connect yet**; using `Selector` requires configuring non-blocking mode and keeping provider compatibility. Test and explicitly handle unsupported families without silently altering security/network contracts.