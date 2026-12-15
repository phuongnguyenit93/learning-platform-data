# StandardProtocolFamily.INET and INET6: Choosing IPv4/IPv6 Protocol Families in Java 15+

## 1. Objectives and Scope

In network programming, the question **“does this socket use IPv4 or IPv6?”** is distinct from **“does this socket use TCP or UDP?”**. TCP and UDP are transport protocols, whereas IPv4/IPv6 are IP protocol families that determine the address type and how the operating system creates the underlying socket.

Java represents protocol families via the `java.net.ProtocolFamily` interface and the constants in the **`java.net.StandardProtocolFamily`** enum:

~~~java
StandardProtocolFamily.INET  // Internet Protocol version 4 (IPv4)
StandardProtocolFamily.INET6 // Internet Protocol version 6 (IPv6)
~~~

These constants are used to select the IP family when creating **NIO network channels**. This topic belongs to **Java 15's Protocol family** group because Java 15 added overloads for selecting `ProtocolFamily` to `SocketChannel` and `ServerSocketChannel`, allowing TCP code to proactively choose IPv4/IPv6. `DatagramChannel.open(ProtocolFamily)` has existed since Java 7; one should not claim Java 15 invented `StandardProtocolFamily` or IPv6 in Java.

These APIs remain supported on modern JDKs. This lesson explains the concepts, usage with **UDP/TCP**, DNS and dual-stack, error cases, and provides a Java 17+ example compiled and tested on IPv4 and IPv6 loopbacks.

**Quick takeaway:** `INET` selects an **IPv4** socket family; `INET6` selects an **IPv6** socket family. However, **`INET6` does not promise “IPv6-only”** on all operating systems: dual-stack capability and the scope of accepted IPv4 addresses still depend on the platform, network configuration, and how the socket is bound.

## 2. ProtocolFamily, IP Addresses, and Transport Protocols

### 2.1. ProtocolFamily Is a Contract for Choosing the Socket Family

`ProtocolFamily` is an interface with a `name()` method, and `StandardProtocolFamily` is an enum containing standard families supported by Java. The two constants covered here are:

| Constant | IP family | Example loopback address | Address length | Corresponding address class |
| --- | --- | --- | --- | --- |
| `StandardProtocolFamily.INET` | IPv4 | `127.0.0.1` | 32 bits | `Inet4Address` |
| `StandardProtocolFamily.INET6` | IPv6 | `::1` | 128 bits | `Inet6Address` |

`InetAddress` is the parent type representing an address; its two subtypes `Inet4Address` and `Inet6Address` distinguish the two IP versions. `InetSocketAddress` combines an **IP address and port number** for use in `bind`/`connect`/`send`.

Example of recognizing literal IPs without DNS hostname lookup:

~~~java
InetAddress ipv4 = InetAddress.getByName("127.0.0.1");
InetAddress ipv6 = InetAddress.getByName("::1");

System.out.println(ipv4 instanceof Inet4Address); // true
System.out.println(ipv6 instanceof Inet6Address); // true
~~~

The snippet above only parses literal addresses into address objects; **obtaining an `Inet6Address` does not prove the machine can open or bind an IPv6 socket**. Socket usability depends on the operating system and JVM configuration.

### 2.2. INET and INET6 Do Not Mean TCP and UDP

| Operation | Transport | Selecting IPv4 | Selecting IPv6 |
| --- | --- | --- | --- |
| `DatagramChannel.open(family)` | UDP datagrams | `DatagramChannel.open(INET)` | `DatagramChannel.open(INET6)` |
| `SocketChannel.open(family)` | TCP client | `SocketChannel.open(INET)` | `SocketChannel.open(INET6)` |
| `ServerSocketChannel.open(family)` | TCP server | `ServerSocketChannel.open(INET)` | `ServerSocketChannel.open(INET6)` |

These are three **different APIs**. Calling `DatagramChannel.open(INET6)` is still **UDP over IPv6**, not TCP. Calling `SocketChannel.open(INET)` is still **TCP over IPv4**, not UDP.

`StandardProtocolFamily` also has `UNIX` on modern Java supporting Unix-domain sockets, but that is a **different family**, not IPv4/IPv6; `DatagramChannel` does not support Unix-domain sockets via `open(UNIX)` per the official API. This lesson focuses strictly on `INET` and `INET6`.

## 3. Java Version Milestones: Which Knowledge Still Applies?

- **Java 7:** `DatagramChannel.open(ProtocolFamily)` was provided to explicitly select a protocol family for datagram channels; `StandardProtocolFamily.INET` and `INET6` also date back to this era.
- **Java 15:** `SocketChannel.open(ProtocolFamily)` and `ServerSocketChannel.open(ProtocolFamily)` were added, allowing explicit protocol family selection when creating TCP channels. This is the part most directly relevant in a Java 15 module.
- **Java 15 / JEP 373:** the internal implementation of `DatagramSocket`/`MulticastSocket` was reimplemented for easier maintenance, but it **did not change the fundamental meaning** of `INET`/`INET6` and did not require migrating all applications to NIO.
- **Java 17 and current releases:** these methods still exist. The standalone example below uses `javac --release 17` to ensure Java 17+ syntax/API compatibility.

Do not replace these standard APIs with outdated libraries or JDK internal socket APIs. `ProtocolFamily`, `StandardProtocolFamily`, and the `open(family)` overloads are the official choices when **explicit IP family selection** is required.

## 4. Choosing a Family When Opening a UDP DatagramChannel

### 4.1. UDP/IPv4

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.channels.DatagramChannel;

try (DatagramChannel receiver =
        DatagramChannel.open(StandardProtocolFamily.INET)) {
    InetAddress v4 = InetAddress.getByName("127.0.0.1");
    receiver.bind(new InetSocketAddress(v4, 0));
    // You can call receive(ByteBuffer) to read a datagram.
}
~~~

This is an illustrative snippet **without `main`**. Selecting `INET` requests an IPv4-family channel. `bind(new InetSocketAddress(v4, 0))` binds on the **IPv4 loopback** with a dynamic port (port `0` lets the OS assign one). Use `receiver.getLocalAddress()` to inspect the actual address/port after binding.

### 4.2. UDP/IPv6

~~~java
InetAddress v6 = InetAddress.getByName("::1");
try (DatagramChannel receiver =
        DatagramChannel.open(StandardProtocolFamily.INET6)) {
    receiver.bind(new InetSocketAddress(v6, 0));
    // Can receive datagrams on IPv6 loopback.
}
~~~

This illustrative snippet assumes `InetAddress`, `InetSocketAddress`, `StandardProtocolFamily`, and `DatagramChannel` are imported as above. `::1` is the **IPv6 loopback**, not a public Internet address.

Creating `INET6` may be rejected when the platform does not support IPv6; `DatagramChannel.open(INET6)` may throw `UnsupportedOperationException`. If the family can be created but bind/connect/send fails due to network or OS permissions, you may receive an `IOException` or an appropriate subtype.

### 4.3. Parameterless DatagramChannel.open()

~~~java
DatagramChannel defaultChannel = DatagramChannel.open();
~~~

With the parameterless factory, **the underlying socket's family is a platform/configuration-dependent choice**, and should not be assumed to be IPv4 or IPv6-only by default. In applications needing strict control over the **socket family** or using IP multicast, use `open(family)` and verify the runtime environment.

`receive(ByteBuffer)` and `send(ByteBuffer, SocketAddress)` operate on **datagrams**, not a TCP stream. A `receive` may receive fewer bytes than the original datagram if the buffer is too small; excess bytes are **discarded**, not left for the next read. Contrast this with TCP `read(ByteBuffer)`, which can read piecemeal from a stream.

## 5. Choosing a Family When Opening TCP SocketChannel and ServerSocketChannel

### 5.1. IPv4-Only TCP Server and Client

~~~java
InetAddress v4 = InetAddress.getByName("127.0.0.1");

try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.INET);
     SocketChannel client =
             SocketChannel.open(StandardProtocolFamily.INET)) {
    server.bind(new InetSocketAddress(v4, 0));
    client.connect(server.getLocalAddress());

    try (SocketChannel accepted = server.accept()) {
        // accepted is the TCP connection from the client.
        // You can use read(ByteBuffer) and write(ByteBuffer).
    }
}
~~~

This is an illustrative snippet requiring the appropriate `import` statements. Because new channels default to **blocking**, `connect` and `accept` wait according to blocking semantics. `accept` returns the server-side `SocketChannel`, which should be closed with `try-with-resources`. Proper timeout/non-blocking mechanisms or thread coordination are needed if the application cannot block indefinitely.

### 5.2. Specifying IPv6 for TCP

~~~java
InetAddress v6 = InetAddress.getByName("::1");

try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.INET6);
     SocketChannel client =
             SocketChannel.open(StandardProtocolFamily.INET6)) {
    server.bind(new InetSocketAddress(v6, 0));
    client.connect(server.getLocalAddress());
    try (SocketChannel accepted = server.accept()) {
        // TCP connection running over IPv6 loopback.
    }
}
~~~

Unlike the `SocketChannel.open(remoteAddress)` factory, the `open(family)` overload **does not auto-connect**; you must call `connect(remote)`. With `ServerSocketChannel.open(family)`, you must call `bind(...)` before `accept()`.

Both `open(ProtocolFamily)` overloads on TCP channels are **APIs from Java 15**, not unofficial extensions. Selecting a family does not enable TLS or authenticate peers; security and application protocols must still be designed separately.

## 6. Does INET6 Mean IPv6-Only?

**You cannot conclude that from the name `INET6` alone.** It selects the **IPv6 socket family**, but operating systems and JDKs may configure **dual-stack** mode so that an IPv6 socket also accepts or sends via IPv4-mapped addresses under suitable conditions.

Common cases:

1. **INET/IPv4:** the socket belongs to the IPv4 family; it cannot directly bind to an `Inet6Address` such as `::1`.
2. **INET6/IPv6:** supports IPv6 addresses like `::1` when IPv6 is available.
3. **INET6 dual-stack:** on some configurations, an IPv6 socket can communicate with IPv4 peers; this is **not guaranteed solely by the `INET6` enum constant**.
4. **INET6 IPv6-only:** this can result from OS configuration, platform characteristics, or bind address; do not extrapolate one machine's behavior to every machine.

**Binding to `::1` and binding to the IPv6 wildcard `::` are two different operations.** `::1` is solely the IPv6 loopback; the wildcard applies to permitted interfaces per network configuration and has different dual-stack implications. Likewise, `127.0.0.1` and `0.0.0.0` differ: loopback and wildcard cannot be used interchangeably when reasoning about listening scope.

If an application has a security requirement **to accept only IPv6**, check bind/firewall/OS policies and verify empirically that IPv4 connections cannot get through; do not assume `open(INET6)` alone fulfills the requirement. Socket options can depend on provider/platform; **do not assume Java's `StandardSocketOptions` provides a portable `IPV6_V6ONLY` switch across all JDKs**.

## 7. Standalone Example: UDP and TCP Across Both IP Families

Hands-on example:

- Verify two literal addresses create `Inet4Address` and `Inet6Address` properly.
- Test UDP `DatagramChannel.open(INET)` on `127.0.0.1` and TCP `ServerSocketChannel`/`SocketChannel` with `INET`.
- Intentionally bind an IPv6 address to `DatagramChannel.open(INET)` to verify the **family mismatch** case.
- If IPv6 can be opened/bound, test both UDP and TCP with `INET6` on `::1`.
- If IPv6 is unavailable, print **`SKIP(...)`** for the two IPv6 checks instead of claiming the program is broken or claiming IPv6 was tested successfully.

Create the file **`ProtocolFamilyDemo.java`** (saved as UTF-8):

~~~java
import java.io.IOException;
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.channels.UnsupportedAddressTypeException;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public class ProtocolFamilyDemo {
    private static int passed;

    private static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError(label);
        passed++;
        System.out.println(label + "=PASS");
    }

    private static boolean udpEcho(
            StandardProtocolFamily family, InetAddress loopback) throws Exception {
        try (DatagramChannel receiver = DatagramChannel.open(family);
             DatagramChannel sender = DatagramChannel.open(family)) {
            receiver.bind(new InetSocketAddress(loopback, 0));
            sender.bind(new InetSocketAddress(loopback, 0));
            receiver.configureBlocking(false);

            byte[] message = "Hi".getBytes(StandardCharsets.UTF_8);
            int sent = sender.send(ByteBuffer.wrap(message), receiver.getLocalAddress());
            ByteBuffer dst = ByteBuffer.allocate(32);
            SocketAddress source = null;
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);
            while (source == null && System.nanoTime() < deadline) {
                source = receiver.receive(dst);
                if (source == null) Thread.sleep(5);
            }
            dst.flip();
            return source instanceof InetSocketAddress
                    && sent == message.length
                    && "Hi".equals(StandardCharsets.UTF_8.decode(dst).toString());
        }
    }

    private static boolean tcpEcho(
            StandardProtocolFamily family, InetAddress loopback) throws Exception {
        try (ServerSocketChannel server = ServerSocketChannel.open(family);
             SocketChannel client = SocketChannel.open(family)) {
            server.bind(new InetSocketAddress(loopback, 0));
            client.connect(server.getLocalAddress());
            try (SocketChannel accepted = server.accept()) {
                ByteBuffer src = ByteBuffer.wrap(new byte[]{79, 75});
                while (src.hasRemaining()) client.write(src);

                ByteBuffer dst = ByteBuffer.allocate(2);
                while (dst.hasRemaining()) {
                    if (accepted.read(dst) < 0) throw new IOException("Early EOF");
                }
                dst.flip();
                return "OK".equals(StandardCharsets.UTF_8.decode(dst).toString());
            }
        }
    }

    public static void main(String[] args) throws Exception {
        InetAddress v4 = InetAddress.getByName("127.0.0.1");
        InetAddress v6 = InetAddress.getByName("::1");
        check("ipv4LiteralType", v4 instanceof Inet4Address);
        check("ipv6LiteralType", v6 instanceof Inet6Address);
        check("udpInet", udpEcho(StandardProtocolFamily.INET, v4));
        check("tcpInet", tcpEcho(StandardProtocolFamily.INET, v4));

        try (DatagramChannel onlyV4 =
                     DatagramChannel.open(StandardProtocolFamily.INET)) {
            try {
                onlyV4.bind(new InetSocketAddress(v6, 0));
                throw new AssertionError("INET unexpectedly bound IPv6");
            } catch (UnsupportedAddressTypeException expected) {
                check("inetRejectsIpv6Bind", true);
            }
        }

        try {
            check("udpInet6", udpEcho(StandardProtocolFamily.INET6, v6));
        } catch (UnsupportedOperationException | IOException notAvailable) {
            System.out.println("udpInet6=SKIP(" + notAvailable.getClass().getSimpleName() + ")");
        }
        try {
            check("tcpInet6", tcpEcho(StandardProtocolFamily.INET6, v6));
        } catch (UnsupportedOperationException | IOException notAvailable) {
            System.out.println("tcpInet6=SKIP(" + notAvailable.getClass().getSimpleName() + ")");
        }
        System.out.println("TOTAL_PASS=" + passed);
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 -encoding UTF-8 ProtocolFamilyDemo.java
java ProtocolFamilyDemo
~~~

**Exact stdout on a test environment with working IPv6**, compiled with `--release 17` and run on JDK 24:

~~~text
ipv4LiteralType=PASS
ipv6LiteralType=PASS
udpInet=PASS
tcpInet=PASS
inetRejectsIpv6Bind=PASS
udpInet6=PASS
tcpInet6=PASS
TOTAL_PASS=7
~~~

If the machine does not support IPv6, the example may instead print:

~~~text
udpInet6=SKIP(UnsupportedOperationException)
tcpInet6=SKIP(UnsupportedOperationException)
~~~

or print a corresponding `IOException` class name for each IPv6 check. These lines are **fallback branches**, not mandatory stdout across all environments. When both IPv6 branches are skipped, `TOTAL_PASS` equals **5** rather than 7. **`SKIP` does not count as a successful IPv6 test.**

### Technical Details in the Program

**UDP:**

- `DatagramChannel.open(family)` creates two datagram channels of the same IP family, bound to the matching loopback type.
- `port 0` assigns a free dynamic port, avoiding hardcoded fixed ports.
- The receiver is switched to **non-blocking** via `configureBlocking(false)`; when no packet is available, `receive(dst)` can return `null`.
- The loop uses a **3-second deadline** to prevent hanging indefinitely during testing. After receiving, `ByteBuffer.flip()` prepares the buffer for reading.
- `send(ByteBuffer, SocketAddress)` sends a single datagram. If the UDP buffer is too small, excess data is truncated rather than remaining as part of a stream for a subsequent `receive`.

**TCP:**

- `ServerSocketChannel.open(family)` and `SocketChannel.open(family)` create server/client sockets of the chosen family; `bind` attaches the server to loopback/ephemeral port.
- `connect` followed by `accept` forms the two TCP endpoints. The program sends the two bytes `'O'`/`'K'`.
- `SocketChannel.write`/`read` operate on a **byte stream**, so `while (hasRemaining())` loops handle partial reads/writes instead of assuming one call always suffices.
- Server, client, and accepted channel are all closed via `try-with-resources`.

**Testing address incompatibility:**

- `DatagramChannel.open(INET)` attempts to bind `InetSocketAddress(::1, 0)`.
- In the tested runtime, the operation is rejected with **`UnsupportedAddressTypeException`**.
- In other environments/providers, the networking error details might differ, but **do not design a program expecting an IPv4 socket to bind successfully to the IPv6 loopback**.

**Testing IPv6 conditionally based on machine capability:**

- `UnsupportedOperationException` on `open(INET6)` signals that the family is not supported on the system.
- `IOException` during bind/connect/send/receive can reflect network policy, permissions, or I/O issues.
- The program prints `SKIP` to demonstrate not assuming IPv6 is always available. In production CI, **log the reason and define a clear policy**: if IPv6 functionality is mandatory, `SKIP` must be treated as failing deployment readiness rather than accepted silently.

## 8. DNS, localhost, and System Properties Affecting IPv4/IPv6

When handling a hostname rather than a numeric address, DNS may return both **A (IPv4)** and **AAAA (IPv6)** records. JVM configuration can affect the preferred address order:

- **`java.net.preferIPv4Stack`:** defaults to `false`. If set to `true` at JVM startup, Java prefers IPv4-only sockets per the Networking Properties documentation; the application will not be able to communicate with **IPv6-only** hosts.
- **`java.net.preferIPv6Addresses`:** adjusts address preference/ordering when a hostname has both IPv4 and IPv6 records; it **does not automatically convert an `INET` socket to `INET6`** and does not fix lack of OS IPv6 support.

Example command-line configuration syntax:

~~~bash
java -Djava.net.preferIPv4Stack=true ProtocolFamilyDemo
~~~

In **Windows PowerShell**, you can quote the JVM argument to preserve the entire string:

~~~powershell
java '-Djava.net.preferIPv4Stack=true' ProtocolFamilyDemo
~~~

Do not treat `java.net.preferIPv4Stack` as a toggle that can be switched back and forth after sockets have been opened: networking properties of this kind are evaluated by the JVM at startup. Launch a new process when testing different configurations.

**Do not use `InetAddress.getByName("localhost")` to implicitly assume you will get `127.0.0.1` or `::1` on every machine.** The order and address type can be governed by hosts files, resolvers, DNS, and JVM properties. Examples in this lesson use **literals `"127.0.0.1"` and `"::1"`** to establish clear test targets independent of DNS.

If you need to connect to a service having both A and AAAA records, a robust approach is to retrieve the candidate address list and try permitted connections per policy/timeouts; **do not just try one arbitrary address** and do not assume the OS will switch protocols automatically once a socket's family is locked.

## 9. UDP Multicast: Family Must Match the Group Address

`DatagramChannel.open(family)` is especially useful when working with **IP multicast**. The Javadoc recommends selecting a family matching the multicast group address the channel will join.

| Multicast group | IP multicast family | Channel to use |
| --- | --- | --- |
| IPv4 group (within `224.0.0.0/4`) | IPv4 multicast | `DatagramChannel.open(StandardProtocolFamily.INET)` |
| IPv6 group (within `ff00::/8`) | IPv6 multicast | `DatagramChannel.open(StandardProtocolFamily.INET6)` |

Actually joining multicast also requires a compatible `NetworkInterface` and membership configuration via `MulticastChannel.join(...)`; merely opening a channel with `INET`/`INET6` **does not join any multicast group**. Network interface, multicast scope, firewall, and router concerns must still be handled.

Because multicast depends on host network configuration and permissions, the runnable test **does not** require multicast to work. Test portability is improved by using two **unicast loopback** addresses to independently demonstrate IPv4/IPv6 family selection.

## 10. Common Errors and Diagnostics

| Symptom | Possible cause | How to handle |
| --- | --- | --- |
| `DatagramChannel.open(INET6)` throws `UnsupportedOperationException` | IPv6 is unsupported or disabled on the platform/JVM | Check IPv6 support and JVM/OS config; if IPv6 is mandatory, do not silently fall back to IPv4. |
| `INET` socket cannot bind `::1` | IPv4 family is incompatible with `Inet6Address` | Use `INET6` for IPv6, or a suitable IPv4 address for `INET`. |
| Creating `INET6` succeeds but connecting still fails | IPv6 route/firewall/peer/listener is incompatible despite family availability | Check actual bind, address/port, OS networking, and the specific exception. |
| `INET6` socket receives some IPv4 connections | Platform may use dual-stack/IPv4-mapped addresses | Do not infer IPv6-only; check security policy and test dual-stack behavior empirically. |
| `localhost` resolves differently than expected | Resolver/hosts/JVM prioritize IPv4 or IPv6 differently | Use literal addresses in tests; for real hosts, handle A/AAAA lists intentionally. |
| `getByName("::1")` succeeds but `open(INET6)` fails | Parsing a literal does not prove IPv6 socket support | Separate address parsing checks from real network checks. |
| `BindException: Address already in use` | Fixed port is already bound by another process, or reuse policy | Use port `0` in tests; for real servers, manage ports/reuse explicitly. |
| TCP `SocketChannel.open(INET6)` cannot connect to IPv4-only server | Incompatible family/address; dual-stack differs across OSes | Use a family/address matching the peer or design compatible listeners for each family. |
| UDP `receive` returns `null` in tests | `DatagramChannel` is non-blocking and no datagram has arrived yet | Use `Selector`/deadline polling loop or blocking mode as required. |
| TCP reads fewer bytes than sent | TCP is a stream and `read` can return partial data | Loop until enough bytes arrive per protocol framing/length. |
| UDP receives truncated bytes | Buffer too small, causing excess datagram bytes to be discarded | Choose buffer size and protocol payload limits appropriately; do not treat UDP like a TCP stream. |
| Using `Inet6Address` to specify a port number | `Inet6Address` holds only an IP address, no port | Use `InetSocketAddress(ip, port)`. |
| Choosing `INET6` but unable to join IPv4 multicast group | Family/group mismatch | Choose `INET` for IPv4 multicast, `INET6` for IPv6 multicast. |

### Assumptions You Should Not Put into Production Code

- “If `INET6` opens successfully, the socket only accepts IPv6” — **insufficient grounds**.
- “`INET` is TCP and `INET6` is UDP” — **wrong conceptual layer**.
- “Java 15 introduced `DatagramChannel.open(ProtocolFamily)`” — **wrong version milestone**.
- “Parameterless `DatagramChannel.open()` always uses IPv4” — **not guaranteed by the API**.
- “An IPv6 address is two IPv4 addresses concatenated” — **incorrect representation model**.
- “Passing on loopback proves every router/firewall supports IPv6” — **outside test scope**.
- “Just changing `java.net.preferIPv6Addresses` in code turns an `INET` socket into IPv6” — **incorrect**.
- “Java `StandardSocketOptions` always has an `IPV6_V6ONLY` option to toggle dual-stack” — **no such portable contract exists in the StandardSocketOptions set used in the examples**.

## 11. Checklist for Project Testing

1. **Define the goal:** does the app need IPv4-only, IPv6-only, or dual-stack? Does it need UDP or TCP?
2. **Choose the family explicitly:** use `DatagramChannel.open(INET/INET6)` or TCP `SocketChannel`/`ServerSocketChannel.open(family)` when the family is contractually significant.
3. **Bind the right address:** `Inet4Address` with the corresponding IPv4 loopback/wildcard; `Inet6Address` with the corresponding IPv6 loopback/wildcard.
4. **Avoid resolver dependencies in unit tests:** use `127.0.0.1` and `::1`; keep DNS/hostname tests in a separate group.
5. **Handle IPv6 unavailability:** classify `UnsupportedOperationException`/`IOException`; distinguish SKIP for optional environments from FAIL when IPv6 is mandatory.
6. **Test both UDP and TCP if the program uses both:** do not take UDP success as proof that a TCP listener definitely works.
7. **Test mismatches:** try an incompatible address family and verify the program rejects it rather than silently changing families.
8. **Verify actual dual-stack behavior:** for an `INET6` listener, separately verify whether it accepts IPv4 according to policy, bind, and OS.
9. **Manage resources:** always close channels via `try-with-resources`; use port `0` for tests; use timeouts/deadlines to prevent CI hangs.
10. **Verify application protocol:** TCP needs framing; UDP needs loss/retry design if required; choosing an IP family does not provide reliability or security.
11. **Track deployment environment:** JDK version, OS, IPv6 enabled, `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses` properties, container/firewall configuration.
12. **Bound your conclusions:** succeeding on loopback is local evidence and does not prove external Internet endpoints have working DNS/routing/ACLs.

## 12. Current Official Documentation

- [Java SE 26 — StandardProtocolFamily](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html): `INET`, `INET6`, and standard protocol families.
- [Java SE 26 — ProtocolFamily](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/ProtocolFamily.html): naming contract of protocol families.
- [Java SE 26 — DatagramChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html): `open(ProtocolFamily)` (since Java 7), default family, multicast, `receive`, and `send`.
- [Java SE 26 — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html): `open(ProtocolFamily)` (since Java 15), `connect`, `read`, `write`.
- [Java SE 26 — ServerSocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html): `open(ProtocolFamily)` (since Java 15), `bind`, `accept`.
- [Java SE 26 — Inet4Address / Inet6Address](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html): IP addresses and literal/hostname forms.
- [Java SE 26 — Networking Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html): `java.net.preferIPv4Stack`, `java.net.preferIPv6Addresses`.
- [JEP 373 — Reimplement the Legacy Datagram Socket API](https://openjdk.org/jeps/373): Java 15 milestone for internal UDP socket implementation; not a change to the meaning of family enums.

**Conclusion:** `StandardProtocolFamily.INET` represents **IPv4**, and `INET6` represents **IPv6**. They select the address family when creating **TCP or UDP channels**, while the transport type is determined by `SocketChannel`/`ServerSocketChannel` or `DatagramChannel`. Testing a family properly must cover address type, bind/connect/send/receive operations, environment IPv6 capability, and dual-stack policy — not merely comparing enum names.