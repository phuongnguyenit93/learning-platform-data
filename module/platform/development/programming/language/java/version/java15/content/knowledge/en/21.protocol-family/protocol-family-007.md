# Testing IPv4, IPv6, and Dual-Stack Configuration in Java 15+

## 1. Objectives and Scope

A Java service may run on an IPv4-only machine, an IPv6-only machine, or a **dual-stack** machine (having both address families). However, the operating system having IPv6 does not automatically guarantee an open Java socket will accept both IPv4 and IPv6 clients. The socket's **protocol family**, the `bind` address, JVM configuration, OS settings, namespaces/containers, and firewalls can all affect the outcome.

This lesson progresses from the standard `java.net.StandardProtocolFamily` API to practical testing:

1. Distinguish `INET` (IPv4) and `INET6` (IPv6) when creating network channels.
2. Distinguish **IP address, socket protocol family, bind address, and dual-stack policy**.
3. Use `Inet4Address`, `Inet6Address`, `DatagramChannel`, and `Selector` to test UDP loopback for each family.
4. Verify whether an IPv6 channel bound to the **wildcard `::`** receives **IPv4** datagrams sent to `127.0.0.1`.
5. Test the JVM properties `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses` at **startup time**.
6. Design a test matrix covering TCP, UDP, IPv4-only, IPv6-only, dual-stack, containers/CI, and environments without IPv6.
7. Avoid turning a single loopback result into a conclusion about every OS or public network connectivity.

This Java networking knowledge **still applies to Java 15 and current JDKs**. The complete code compiles with `javac --release 17` to run reliably on Java 17 and above, without preview APIs or constants introduced only after Java 17.

## 2. Terms Not to Conflate

| Concept | Meaning | Examples and pitfalls |
|---|---|---|
| **IPv4 address** | 32-bit Internet Protocol address | `127.0.0.1` is IPv4 loopback |
| **IPv6 address** | 128-bit Internet address | `::1` is IPv6 loopback, not the same address as `127.0.0.1` |
| **`InetAddress`** | Java abstraction representing an IP address | Has two subclasses: `Inet4Address` and `Inet6Address` |
| **`ProtocolFamily`** | Protocol family requested for a socket/channel | `StandardProtocolFamily.INET` or `INET6` |
| **Bind** | Associates a socket with a local address/port | Binding `127.0.0.1` differs from binding `::1` and from binding wildcard |
| **Wildcard address** | Listens on eligible local addresses of the network family | `0.0.0.0` is IPv4 wildcard; `::` is IPv6 wildcard |
| **Dual stack host** | A machine running both IPv4 and IPv6 | Does not mean every `INET6` socket automatically accepts IPv4 |
| **Dual stack socket** | An IPv6 socket that can communicate with both IPv6 and IPv4 peers if the stack supports it | May use internal IPv4-mapped addresses; depends on OS/JVM config |
| **Dual listener** | Two separate sockets/listeners for IPv4 and IPv6 | Often easier to control bind permissions and policies across OSes |
| **DNS A/AAAA** | A points to IPv4; AAAA points to IPv6 | Resolution order does not prove a service listens on both |
| **Loopback test** | Client/server run on the same machine or network namespace | Does not prove cross-host paths, firewalls, LBs, or NAT |

**Three independent statements:**

- `new InetSocketAddress(InetAddress.getByName("::1"), port)` can create an IPv6 address object even if the process's network stack **does not support IPv6**.
- `DatagramChannel.open(StandardProtocolFamily.INET6)` requests an IPv6-family channel, but **has not chosen a local bind address yet** and does not prove it will accept IPv4.
- A socket bound to `::` can be **dual-stack** or **IPv6-only** depending on the system; you must test actual IPv4 connections/datagram reception.

## 3. `StandardProtocolFamily.INET` and `INET6`

The `java.net.StandardProtocolFamily` enum has been supported since Java 7, before Java 15, and remains in use on current JDKs:

```java
import java.net.StandardProtocolFamily;
import java.nio.channels.DatagramChannel;

try (DatagramChannel udp4 = DatagramChannel.open(StandardProtocolFamily.INET);
     DatagramChannel udp6 = DatagramChannel.open(StandardProtocolFamily.INET6)) {
    // udp4 requests IPv4; udp6 requests IPv6.
}
```

The snippet above is an **illustrative code fragment**; it can throw if IPv6 is unsupported, has no bind/send/receive steps, and is not a complete test program.

- **`INET`** requests an Internet Protocol Version 4 socket. A `DatagramChannel` opened with `INET` **cannot send to a real `Inet6Address`**. In tested OpenJDK builds, sending to `::1` via `INET` throws `UnsupportedAddressTypeException`.
- **`INET6`** requests an Internet Protocol Version 6 socket. When the OS supports dual-stack, an IPv6 socket may also handle IPv4 datagrams/connections via native IPv4-mapped mechanisms. **Do not assume** an IPv6 socket is always IPv6-only.
- **`DatagramChannel.open()`** without a family argument uses the JDK's default selection; the effect can depend on JVM flags and platform capabilities. To test intentionally, explicitly specify `INET` or `INET6`.
- Similarly, TCP has `ServerSocketChannel.open(StandardProtocolFamily.INET)`, `ServerSocketChannel.open(StandardProtocolFamily.INET6)`, and `SocketChannel.open(family)`.

Do not mistake **`INET6`** for the name of **a guaranteed dual-stack mode**, nor mistake `INET` for a flag that enables IPv6. If a real application must guarantee accepting only IPv6, using `INET6` **is not sufficient** when IPv4-mapped connections can still be accepted.

### Checking the `IPV6_V6ONLY` Option

Operating systems may provide a native **`IPV6_V6ONLY`** socket option controlling whether an IPv6 socket accepts IPv4-mapped traffic. However, in **Java SE 26**, `java.net.StandardSocketOptions` **does not have a standard, portable `IPV6_V6ONLY` constant**. Do not write:

```java
// DOES NOT COMPILE with standard Java SE StandardSocketOptions:
channel.setOption(StandardSocketOptions.IPV6_V6ONLY, true);
```

This is an **anti-example**. If a framework or JNI/native extension lets you set an OS-specific option, that is a different API with different portability. To avoid relying on native-specific features, you can run **two separate listeners** (IPv4/IPv6) with explicitly managed ports/collisions, or deploy a probe verifying actual dual-stack behavior in the target environment.

## 4. Choosing Test Addresses: Literals Instead of `localhost`

For loopback, use the two exact addresses:

```text
IPv4 loopback: 127.0.0.1
IPv6 loopback: ::1
IPv4 wildcard: 0.0.0.0
IPv6 wildcard: ::
```

**`127.0.0.1` and `::1` are not interchangeable.** Both are loopback addresses, yet they belong to two different address spaces; a socket bound only to `::1` does not automatically receive datagrams sent to `127.0.0.1`.

To construct **the exact Java objects** without depending on DNS or hosts file configuration:

```java
// Illustrative snippet in a method declaring throws UnknownHostException.
InetAddress ipv4 = InetAddress.getByAddress(new byte[] {127, 0, 0, 1});
byte[] rawIpv6 = new byte[16];
rawIpv6[15] = 1;   // ::1
InetAddress ipv6 = InetAddress.getByAddress(rawIpv6);
```

These operations construct `Inet4Address` and `Inet6Address` instances respectively, yet **are not a measure of network capability**. A JVM launched with `-Djava.net.preferIPv4Stack=true` can still parse/create IPv6 address objects while opening or binding an `INET6` socket is unavailable.

The expressions `InetAddress.getByName("127.0.0.1")` and `InetAddress.getByName("::1")` are also IP literals rather than DNS hostnames requiring lookup; however, using `getByAddress` keeps the example independent of any address resolver.

**Do not use `InetAddress.getLoopbackAddress()` to decide an IPv6 test.** That API returns a loopback address suitable per runtime configuration; it is not guaranteed to always be `::1`. When testing both protocol families, pick each actual address explicitly.

## 5. Bind: Specific Addresses and Wildcards Have Different Meanings

### 5.1. Binding to a Specific Address

Example:

```java
DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET6);
channel.bind(new InetSocketAddress(InetAddress.getByName("::1"), 0));
```

This is only an illustrative snippet; in real code, close the channel with `try-with-resources`. `0` asks the OS to pick an available local port. Binding `::1` only accepts traffic sent to the IPv6 loopback. Do not equate this with listening on all IPv6 interfaces of the machine.

### 5.2. Binding to a Wildcard

```java
byte[] allZeroes = new byte[16]; // ::
InetAddress ipv6Any = InetAddress.getByAddress(allZeroes);
DatagramChannel channel = DatagramChannel.open(StandardProtocolFamily.INET6);
channel.bind(new InetSocketAddress(ipv6Any, 0));
```

This snippet illustrates the **IPv6 wildcard**; after binding, receive packets and close the channel per its lifecycle. On an OS with dual-stack sockets, this is the case that can also receive IPv4 packets via an IPv6 socket. On an IPv6-only socket system, IPv4 packets will not reach this channel.

**Security concern:** `::` and `0.0.0.0` are wildcards that can expose a service across more network interfaces than expected. Use wildcards only when policy genuinely wants to listen on all eligible interfaces, verify firewall/ACL rules, and bind within the target container namespace. To test dual-stack behavior without exposing data externally, use dummy payloads on **loopback and OS-assigned ports**, never production services.

### 5.3. A Dual-Stack Host Does Not Guarantee a Dual-Stack Listener

A host with both IPv4 and IPv6 can:

- Permit IPv4/IPv6 on **two separate sockets**.
- Permit an `INET6` socket bound to the wildcard to receive **both IPv4 and IPv6**.
- Configure IPv6 sockets as **v6-only**, so IPv4 is not received even though a separate IPv4 socket still works.
- Disable IPv6 for the JVM via `java.net.preferIPv4Stack=true`, even if the OS has IPv6.
- Have network policy/firewall/container isolation blocking one family even though addresses exist.

Only by **testing both actual communication paths** can you confirm a deployment meets its own dual-stack requirements.

## 6. JVM Properties Controlling IPv4/IPv6

Java has two current system properties described in the Java SE 26 documentation. They are **evaluated at JVM startup**, so pass them with `-D` before the main class name.

| Property | Typical values | Practical effect |
|---|---|---|
| `java.net.preferIPv4Stack` | `false` (default) | When IPv6 is supported, allows Java to use native IPv6 sockets capable of dual-stack per platform |
| `java.net.preferIPv4Stack=true` | `true` | Requests IPv4-only sockets; the application cannot communicate with IPv6-only hosts |
| `java.net.preferIPv6Addresses` | `false` (default) | When a hostname has both A/AAAA records, defaults to **preferring IPv4 addresses** for compatibility |
| `java.net.preferIPv6Addresses=true` | `true` | When both IPv4/IPv6 exist, prefers **IPv6 addresses** when resolving hostnames |
| `java.net.preferIPv6Addresses=system` | `system` | Honors the address order returned by the platform/resolver |

**The two properties have different responsibilities:**

- `preferIPv4Stack` is a **stack/socket choice** and can make `INET6` unsupported.
- `preferIPv6Addresses` is an **address-ordering choice during hostname resolution**; it does not enable IPv6 on the OS, configure `IPV6_V6ONLY`, or turn a listener bound to `127.0.0.1` into an IPv6 listener.
- `preferIPv6Addresses=system` only concerns resolver order and **does not guarantee** connecting successfully to every address.
- `System.setProperty(...)` after networking classes have initialized is **not** a reliable way to change these two properties' behavior; launch a **new JVM** for each configuration under test.

Examples on Bash:

```bash
java -Djava.net.preferIPv4Stack=true -cp . ProtocolFamilyProbe
java -Djava.net.preferIPv6Addresses=true -cp . ProtocolFamilyProbe
java -Djava.net.preferIPv6Addresses=system -cp . ProtocolFamilyProbe
```

On **Windows PowerShell**, quote the entire `-D...` argument to prevent the parser from misinterpreting dots and equals signs:

```powershell
java '-Djava.net.preferIPv4Stack=true' -cp . ProtocolFamilyProbe
java '-Djava.net.preferIPv6Addresses=true' -cp . ProtocolFamilyProbe
java '-Djava.net.preferIPv6Addresses=system' -cp . ProtocolFamilyProbe
```

These commands only work after compiling `ProtocolFamilyProbe.java` in section 9; they represent runs of **the same program under separate JVMs**. If you use a launcher/systemd/container/orchestration tool, pass the properties **to the actual Java process** rather than modifying another process.

## 7. Building a Test Matrix Is More Valuable Than a Single Test

Split testing into at least four independent checks:

| Test ID | Server/listener | Client/sender | What to prove | Correct interpretation |
|---|---|---|---|---|
| **T1 / IPv4** | `INET` bind `127.0.0.1:0` | `INET` sends to that IPv4 port | IPv4 datagram round-trip on loopback | Verifies the local IPv4 path works |
| **T2 / IPv6** | `INET6` bind `[::1]:0` | `INET6` sends to IPv6 loopback | IPv6 datagram round-trip | Verifies the IPv6 loopback path actually works |
| **T3 / family mismatch** | `INET` channel | Attempts to send to `[::1]` | An IPv4-only channel cannot send to an IPv6 peer | Avoids assuming “family converts automatically” |
| **T4 / dual stack** | `INET6` bind `[::]:0` | `INET` sends to `127.0.0.1:port` | Whether an IPv6 wildcard socket receives IPv4 packets | Result depends on OS/JVM; do not guess beforehand |

**Keep two outcome types distinct:**

- **PASS**: the payload actually arrived, and its content and origin were verified.
- **NO_PACKET / UNAVAILABLE_OR_ERROR**: does not prove one single configuration. Could be IPv6-only OS, IPv6 disabled, firewall, provider, container, timeout, or test environment blocking sockets.

Because UDP is connectionless and has no transport ACK, **a successful send does not mean the receiver received anything**. The probe must wait for I/O readiness, read, and compare payload bytes — not merely call `sender.send()` and print PASS.

## 8. How to Test Using NIO Without Hanging Threads

`DatagramChannel` supports `configureBlocking(false)` and registering `SelectionKey.OP_READ` with a `Selector`. To keep a smoke test from hanging forever if IPv6 is blocked or packets do not arrive, use a bounded `selector.select(timeoutMillis)`.

Experiment diagram:

```text
DatagramChannel receiver (INET or INET6)
    |
    +-- bind(loopbackAddress, port=0) -> OS selects port
    +-- configureBlocking(false)
    +-- register(selector, OP_READ)
    |
DatagramChannel sender of same family
    +-- send(PAYLOAD, receiverLocalAddress)
    |
selector.select(1200)
    |
    +-- 0 keys ready     -> NO_PACKET (do not infer cause)
    +-- read ready       -> receiver.receive(ByteBuffer)
                             |
                             +-- exact full bytes match -> PASS
                             +-- different bytes        -> WRONG_PAYLOAD
```

**Limitation of a smoke test:** you cannot guarantee with absolute certainty that stray UDP datagrams will never hit an ephemeral loopback port, though the risk in a local test run is low; the program checks payload bytes and uses an OS-chosen port without relying on public network hosts. When strict CI isolation is needed, isolate the network namespace and control packet-sending processes.

### Why Is `SelectionKey.OP_READ` Not Receiving the Data Itself?

`Selector` reports **readability**, yet the app still must call `DatagramChannel.receive(ByteBuffer)` and compare the actual payload. `receive()` on a non-blocking channel can return `null` if no datagram is present at call time; do not interpret `null` as EOF like a TCP stream. The test marks PASS only if `origin != null` **and** the entire payload matches.

### Choosing `port=0` and Scope

Binding port 0 lets the OS pick a free port. Do not use a hardcoded port like 8080 for this probe; hardcoded ports easily collide with other services and prove nothing more about protocol families. Testing the `::` wildcard still requires considering the bind surface, though data sent goes only to `127.0.0.1`.

## 9. Complete Java 17+ Program: IPv4, IPv6, and Dual UDP

The following example **has no external service or DNS dependencies** and uses NIO `DatagramChannel`. The code runs on an IPv4-only runtime: when `INET6` is unsupported, it reports **UNAVAILABLE_OR_ERROR_...** instead of assuming IPv6 works.

Create the file **`ProtocolFamilyProbe.java`** (UTF-8):

```java
import java.io.IOException;
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ProtocolFamily;
import java.net.SocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.util.Arrays;

public final class ProtocolFamilyProbe {
    private static final byte[] PAYLOAD =
            "family-probe".getBytes(StandardCharsets.UTF_8);

    private static InetAddress ipv4Loopback() throws IOException {
        return InetAddress.getByAddress(new byte[] {127, 0, 0, 1});
    }

    private static InetAddress ipv6Loopback() throws IOException {
        byte[] address = new byte[16];
        address[15] = 1;
        return InetAddress.getByAddress(address);
    }

    private static InetAddress ipv6Any() throws IOException {
        return InetAddress.getByAddress(new byte[16]);
    }

    private static String udpRoundTrip(ProtocolFamily family, InetAddress address) {
        try (DatagramChannel receiver = DatagramChannel.open(family);
             DatagramChannel sender = DatagramChannel.open(family);
             Selector selector = Selector.open()) {
            receiver.bind(new InetSocketAddress(address, 0));
            receiver.configureBlocking(false);
            receiver.register(selector, SelectionKey.OP_READ);
            sender.bind(new InetSocketAddress(address, 0));

            int sent = sender.send(ByteBuffer.wrap(PAYLOAD), receiver.getLocalAddress());
            if (sent != PAYLOAD.length) {
                return "SEND_INCOMPLETE";
            }
            if (selector.select(1200) == 0) {
                return "NO_PACKET";
            }
            ByteBuffer buffer = ByteBuffer.allocate(64);
            SocketAddress origin = receiver.receive(buffer);
            buffer.flip();
            byte[] actual = new byte[buffer.remaining()];
            buffer.get(actual);
            return origin != null && Arrays.equals(actual, PAYLOAD)
                    ? "PASS" : "WRONG_PAYLOAD";
        } catch (IOException | UnsupportedOperationException error) {
            return "UNAVAILABLE_OR_ERROR_" + error.getClass().getSimpleName();
        }
    }

    private static String udpDualStack() {
        try (DatagramChannel receiver =
                    DatagramChannel.open(StandardProtocolFamily.INET6);
             DatagramChannel sender =
                    DatagramChannel.open(StandardProtocolFamily.INET);
             Selector selector = Selector.open()) {
            receiver.bind(new InetSocketAddress(ipv6Any(), 0));
            receiver.configureBlocking(false);
            receiver.register(selector, SelectionKey.OP_READ);
            sender.bind(new InetSocketAddress(ipv4Loopback(), 0));

            int port = ((InetSocketAddress) receiver.getLocalAddress()).getPort();
            int sent = sender.send(ByteBuffer.wrap(PAYLOAD),
                    new InetSocketAddress(ipv4Loopback(), port));
            if (sent != PAYLOAD.length) {
                return "SEND_INCOMPLETE";
            }
            if (selector.select(1200) == 0) {
                return "NO_PACKET";
            }
            ByteBuffer buffer = ByteBuffer.allocate(64);
            SocketAddress origin = receiver.receive(buffer);
            buffer.flip();
            byte[] actual = new byte[buffer.remaining()];
            buffer.get(actual);
            return origin != null && Arrays.equals(actual, PAYLOAD)
                    ? "ACCEPTS_IPV4" : "WRONG_PAYLOAD";
        } catch (IOException | UnsupportedOperationException error) {
            return "UNAVAILABLE_OR_ERROR_" + error.getClass().getSimpleName();
        }
    }

    private static String ipv4ChannelToIpv6() {
        try (DatagramChannel channel =
                    DatagramChannel.open(StandardProtocolFamily.INET)) {
            channel.bind(new InetSocketAddress(ipv4Loopback(), 0));
            channel.send(ByteBuffer.wrap(PAYLOAD),
                    new InetSocketAddress(ipv6Loopback(), 9));
            return "UNEXPECTED_SEND";
        } catch (IOException | UnsupportedOperationException
                 | java.nio.channels.UnsupportedAddressTypeException error) {
            return "REJECTED_" + error.getClass().getSimpleName();
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.println("literal4=" + (ipv4Loopback() instanceof Inet4Address));
        System.out.println("literal6=" + (ipv6Loopback() instanceof Inet6Address));
        System.out.println("udp4=" + udpRoundTrip(StandardProtocolFamily.INET,
                ipv4Loopback()));
        System.out.println("udp6=" + udpRoundTrip(StandardProtocolFamily.INET6,
                ipv6Loopback()));
        System.out.println("inetToIpv6=" + ipv4ChannelToIpv6());
        System.out.println("dualUdp=" + udpDualStack());
        System.out.println("preferIPv4Stack="
                + System.getProperty("java.net.preferIPv4Stack", "<unset>"));
        System.out.println("preferIPv6Addresses="
                + System.getProperty("java.net.preferIPv6Addresses", "<unset>"));
    }
}
```

### 9.1. Compile and Run

```bash
javac --release 17 -encoding UTF-8 ProtocolFamilyProbe.java
java -cp . ProtocolFamilyProbe
```

Run a separate JVM using only the IPv4 stack:

```bash
java -Djava.net.preferIPv4Stack=true -cp . ProtocolFamilyProbe
```

On Windows PowerShell, quote the argument `'-Djava.net.preferIPv4Stack=true'` as in section 6.

### 9.2. Stdout **Observed** on Windows / OpenJDK Zulu 24.0.2

This is the **exact output of a verification run on a tested dual-stack environment**, not stdout guaranteed invariant across all JDKs/OSes:

```text
literal4=true
literal6=true
udp4=PASS
udp6=PASS
inetToIpv6=REJECTED_UnsupportedAddressTypeException
dualUdp=ACCEPTS_IPV4
preferIPv4Stack=<unset>
preferIPv6Addresses=<unset>
```

**Do not hardcode expectations `udp6=PASS` or `dualUdp=ACCEPTS_IPV4` in CI running on unverified systems**. If IPv6 is disabled, `udp6` may report unavailable/error. If IPv6 sockets enforce an `IPV6_V6ONLY` policy, `dualUdp` may report `NO_PACKET`. If a firewall/namespace blocks packets, results can also differ. The string `<unset>` only means **the corresponding property was not passed to the JVM**, not that the running JVM lacks default policies.

### 9.3. Reading Each Result Without Over-Concluding

- **`literal4=true`, `literal6=true`**: the code constructed objects of classes `Inet4Address` and `Inet6Address` from raw literal bytes. It does not prove bind capability or network connectivity.
- **`udp4=PASS`**: the IPv4 `INET` loopback pair sent, received, and matched bytes accurately.
- **`udp6=PASS`**: the IPv6 `INET6` pair on `::1` sent and received properly in the test environment.
- **`inetToIpv6=REJECTED_UnsupportedAddressTypeException`**: an IPv4-only `INET` channel cannot send to an IPv6 peer in the tested JDK.
- **`dualUdp=ACCEPTS_IPV4`**: the wildcard-bound `INET6` channel received a datagram sent by an `INET` channel to `127.0.0.1`. This is evidence of **dual-stack loopback UDP in the running environment**.
- **`preferIPv4Stack=<unset>`**: the property was not explicitly passed; on the tested JDK, IPv6 remained usable.
- **`preferIPv6Addresses=<unset>`**: resolver preference was left at its default; this is not evidence about any hostname having A/AAAA records.

Specifically, `ACCEPTS_IPV4` **does not prove** the listener accepts IPv4 from external hosts through a load balancer, NAT, or firewall; the test only sent to **loopback**. Nor does it prove a TCP listener in the same application is dual-stack, because TCP and UDP have separate sockets, options, and ports.

### 9.4. Reference Output When Enabling IPv4-Only Stack

In a separate JVM with:

```text
-Djava.net.preferIPv4Stack=true
```

an `Inet6Address` from a literal can still be created, yet opening `DatagramChannel.open(INET6)` may throw `UnsupportedOperationException`. A brief test on Windows/OpenJDK 24 confirmed `v6Literal=true` while `INET6` channels were **unavailable**. When running the main program, the `udp6`/`dualUdp` lines may look like:

```text
udp6=UNAVAILABLE_OR_ERROR_UnsupportedOperationException
dualUdp=UNAVAILABLE_OR_ERROR_UnsupportedOperationException
preferIPv4Stack=true
```

That is a **conditional sample output**, not a full transcript promised for every OS/JDK. The important thing to test is that **the IPv4-only stack actually prevents IPv6 access**, rather than merely checking `System.getProperty` values.

## 10. Why Should IPv4-Mapped IPv6 Not Be Used as Direct Evidence?

On OSes supporting dual-stack, an IPv6 socket may internally represent an IPv4 peer as an **IPv4-mapped IPv6** address `::ffff:127.0.0.1`. However, Java's `InetAddress`/`Inet6Address` **does not return a separate mapped `Inet6Address` object that way**: the Java SE 26 Javadoc states that mapped literals are converted into IPv4 `Inet4Address` when entering the API.

Example:

```java
InetAddress mappedInput = InetAddress.getByName("::ffff:127.0.0.1");
// Java may return Inet4Address due to normalization of mapped literals.
```

Do not use `mappedInput instanceof Inet6Address` as a test of whether the OS has dual-stack. The Java API normalizes address representations, whereas **socket binding policy** is a separate matter.

**Proper test:** open `INET6`, bind `::`, have an `INET` sender actually send to the IPv4 address on the same port, then receive and compare packets as in section 9. Simply parsing the string `::ffff:...` transmits no network packets and proves nothing about a dual-stack data path.

## 11. TCP Must Be Tested Separately with `ServerSocketChannel`

Although the complete example uses **UDP** to probe protocol families, a **TCP** server faces similar concerns:

```java
// Illustrative snippet in a method with java.net.* / java.nio.channels.* imports:
try (ServerSocketChannel server =
             ServerSocketChannel.open(StandardProtocolFamily.INET6)) {
    server.bind(new InetSocketAddress(InetAddress.getByName("::"), 0));
    // To prove TCP dual-stack, test connecting from both
    // SocketChannel.open(INET) -> 127.0.0.1:serverPort
    // SocketChannel.open(INET6) -> [::1]:serverPort
    // and check whether accept() receives both.
}
```

This snippet **is not a complete program**: it lacks an accept loop, clients, timeouts, and selected-key cleanup. Avoid unbounded blocking `accept()` in tests; use **non-blocking `ServerSocketChannel` + `Selector.OP_ACCEPT`**, or bound client/thread execution for deterministic results.

**A minimal TCP dual-stack smoke test** should verify:

1. An `INET6` server bound to wildcard `::` on an **ephemeral port**.
2. An **IPv6** client attempting to connect to `::1:port`; the server must accept it.
3. An independent **IPv4** client attempting to connect to `127.0.0.1:port`; the server must accept it.
4. When the server does not accept IPv4, classify the error (**refused / timeout / unavailable**) rather than immediately blaming `IPV6_V6ONLY` alone.
5. For real applications, also test ingress via load balancer/proxy, SSL/TLS if applicable, and non-loopback network addresses.

If you want completely portable results and strict policy enforcement, you can start **two separate listeners** for IPv4 and IPv6 with managed ports/binds. Note that an OS may treat a dual-stack IPv6 wildcard listener as occupying the corresponding IPv4 port as well; this can cause the second IPv4 listener's **bind to fail**. Do not simply enable `SO_REUSEADDR` and assume the issue is safely resolved, especially when multiple processes could claim the same port.

## 12. DNS, `localhost`, and Resolver Rules

A hostname can have both **A** and **AAAA** DNS records:

```text
example.internal. A     192.0.2.10
example.internal. AAAA  2001:db8::10
```

These are **documentation example addresses**, not live running endpoints. In real environments, `InetAddress.getAllByName(hostname)` returns the addresses seen by the resolver per OS and JVM configuration. If you only call `InetAddress.getByName(hostname)` and connect to the first result, the application may **skip a working family** due to resolver order.

A useful check:

```java
// Illustrative when hostname is an already configured String.
for (InetAddress address : InetAddress.getAllByName(hostname)) {
    System.out.println(address.getClass().getSimpleName()
            + " " + address.getHostAddress());
}
```

This prints the **observed resolution order**, yet you still must actually attempt TCP connect or UDP receive to prove network reachability. Do not snapshot `getAllByName("localhost")` as fixed expected output across all OSes because hosts files, DNS configs, JVM flags, and resolver policies differ.

### Client Dual-Stack Is Not Automatic “Fallback” in Every API

If a client receives multiple A/AAAA addresses, you need a policy to **try the next address on failure**, manage an overall deadline, and avoid unintended replays/side effects. Some client libraries implement their own connection strategies; do not assume every `SocketChannel.connect` or `DatagramChannel.send` automatically tries all A/AAAA records. At the TCP layer, modern implementations may use **Happy Eyeballs**-style strategies depending on the library/protocol, which you must verify for the specific library in use.

For UDP, a successful send **does not promise the peer exists or received the packet**, so falling back across addresses also requires deadlines and application logic (ACK/application response if required by the protocol).

## 13. IPv6 Scope, URLs, and Firewalls: Often-Overlooked Configuration Bugs

### 13.1. IPv6 Link-Local Needs a Scope

An IPv6 link-local address typically looks like `fe80::...` and is valid only within one interface scope. Many environments need a **scope ID or network interface** (e.g., `%eth0`) to identify the right link. An unscoped link-local address may be unroutable or bind/connect to an unintended interface.

Java provides `Inet6Address` APIs that store scope IDs/interfaces; obtain the network interface from proper configuration rather than embedding a developer machine's interface name in production. In the `::1` loopback tests above, **no scope is needed**.

### 13.2. IPv6 Literals in URIs Need Square Brackets

When using URLs/URIs:

```text
http://127.0.0.1:8080/
http://[::1]:8080/
```

The `[` and `]` brackets are necessary because IPv6 addresses contain `:`, the same character used to separate ports in URIs. In Java's `new InetSocketAddress(InetAddress, port)`, you do not add brackets manually because address and port are two separate arguments.

### 13.3. Network Paths Beyond Loopback

Also test according to your deployment:

- Host firewalls, security groups, Kubernetes NetworkPolicy, load balancer listeners, and inbound rules for **each family**.
- Whether the container/network namespace actually has IPv6; seeing IPv6 on the host machine alone is not enough.
- IPv4 NAT and IPv6 routing/neighbor discovery; egress and ingress configurations may differ.
- Proxies/LBs with dual-stack listeners whose backends are IPv4-only (or vice versa).
- TLS/certificate hostnames when using TCP/TLS; connecting to an IP literal may behave differently from hostname identity verification.
- Public, private, or link-local addresses; loopback tests do not prove routing across subnets.

**Do not test binding `::` in production without checking ACLs first**: it can open ports on IPv6 interfaces that were previously unexposed.

## 14. JVM and OS Configuration: Running a Test Matrix

Run tests on the **same host or target container environment**, changing **one factor at a time**.

| Scenario | Configuration | Expected behavior to check |
|---|---|---|
| **Baseline** | Neither `java.net.prefer...` property set | `INET` works; `INET6` if OS supports it; dual-stack is platform-dependent |
| **IPv4-only Java stack** | `-Djava.net.preferIPv4Stack=true` | `INET` still works; IPv6 channels/connections disallowed by runtime |
| **Prefer IPv6 resolver** | `-Djava.net.preferIPv6Addresses=true` | A/AAAA order prefers IPv6 if present; does not mean sockets are dual-stack |
| **System resolver order** | `-Djava.net.preferIPv6Addresses=system` | Honors OS resolver order; test empirically without hardcoding output |
| **IPv6-only socket policy** | OS config enforcing `IPV6_V6ONLY` | Binding `::` accepts IPv6, rejects IPv4 on that same socket |
| **Dual socket policy** | OS/JVM permits IPv4-mapped on IPv6 socket | Bind `::` and test an `INET` sender: test `dualUdp=ACCEPTS_IPV4` |
| **Container lacking IPv6** | Network namespace without IPv6 | `INET6` may fail even though the host OS has IPv6 |
| **Public ingress** | Firewall/LB/proxy configured for A/AAAA/IPv4/IPv6 | Verify from real clients on each family, not only from the server itself |

**Do not modify system-wide IPv6 configuration on a shared machine just to run a unit test.** When testing IPv6-only vs. dual-stack policies, use an isolated test environment managed by operations and record OS/kernel flags. `StandardSocketOptions.IPV6_V6ONLY` **does not exist as a portable constant** to toggle directly in standard Java JCA/NIO.

### Inspecting Network Info on the OS

- On Linux, use `ip -4 addr` and `ip -6 addr` to view addresses; `ss -lnt` / `ss -lnu` to view listening TCP/UDP sockets. Appropriate permissions/namespace scope are required.
- On Windows, use `Get-NetIPAddress -AddressFamily IPv4` and `Get-NetIPAddress -AddressFamily IPv6`; inspect listening TCP via `Get-NetTCPConnection`, and UDP via `Get-NetUDPEndpoint`.
- On macOS, use `ifconfig` and corresponding socket/network inspection tools.

These tools **only observe configuration and socket state**; they do not replace packet send/receive testing. When testing a service over the network, capture results from **real IPv4 clients and real IPv6 clients**, keeping test traffic and permissions scoped appropriately.

## 15. Common Errors and Diagnostic Guidance

| Symptom | Possible cause | How to handle |
|---|---|---|
| `Inet6Address` created yet `INET6` fails to open | IPv6 unsupported or `preferIPv4Stack=true` | Check JVM startup flags and OS; do not treat address object parsing as connectivity testing |
| `UnsupportedOperationException` on `DatagramChannel.open(INET6)` | Provider/platform does not support the requested family | Report environment capability clearly; do not silently fall back to IPv4 when policy requires IPv6 |
| `UnsupportedAddressTypeException` when `INET` sends to IPv6 | IPv4 channel does not accept IPv6 addresses | Use `INET6`/matching address or separate listeners/clients |
| `BindException: Address already in use` | Port in use, or a dual-stack IPv6 listener claimed the IPv4 port | Use port 0 in tests, design bind policy, and stop stale listeners |
| `BindException` binding a specific IPv6 address | Address does not belong to current interface/namespace or blocked by policy | Check `ip -6 addr`, IPv6 scope, and bind permissions |
| `udp4=PASS`, `udp6=UNAVAILABLE` | IPv6 disabled/unconfigured in JVM or OS | Inspect startup properties, capability, and network state |
| `udp6=PASS` yet `dualUdp=NO_PACKET` | IPv6 socket may be v6-only or IPv4 is blocked | Test IPv4 sender / IPv6 wildcard in same namespace; inspect OS firewall/policy |
| `dualUdp=ACCEPTS_IPV4` yet external clients cannot connect | Loopback does not prove external network ingress | Check LB, firewall, bind address, security groups, and real routing |
| `localhost` picks IPv4 sometimes and IPv6 other times | Hosts/DNS/resolver order and JVM props differ | Use IP literals to test each family; inspect `getAllByName` |
| Calling `System.setProperty("java.net.preferIPv6Addresses", ...)` mid-test has no effect | Property is read at JVM startup | Launch separate processes with `-D`; do not rely on runtime mutation |
| IPv6 URL parse error | Missing `[::1]` brackets when combining IPv6 literal and port | Use `http://[::1]:port/` |
| UDP send succeeds yet receiver sees nothing | UDP does not promise delivery; timeout/firewall/port mismatch | Use receive + payload match; verify sender/receiver/timeout |
| `selector.select(1200)` test occasionally misses data | Test running on overloaded OS/CI or blocked sockets | Check environment, adjust timeout reasonably; do not infer missing family |
| IPv6 link-local fails to route | Missing appropriate scope ID/interface | Use `Inet6Address` with exact scope matching the network interface |
| IPv4-mapped literal yields `Inet4Address` | Java normalizes `::ffff:...` to IPv4 | Do not use `instanceof Inet6Address` on mapped literals to determine OS mode |
| `SO_REUSEADDR` enabled yet two listeners fail to bind | Socket port ownership and dual-stack depend on OS | Design bind/ports explicitly, check startup order, and avoid port contention |

A single exception can have multiple causes; do not conclude “IPv6 does not exist at all” just because one `bind` failed or one UDP test received no packet.

## 16. Designing Resilient Dual-Stack Services

### 16.1. Choose One of Two Architectures

**Single dual-stack-capable IPv6 wildcard listener:**

- Simpler in socket/port count.
- Can accept both IPv4 and IPv6 if OS/JVM permits.
- Difficult to enforce IPv6-only vs. IPv4-mapped precisely using **standard Java socket options**.
- Must be verified empirically on the exact deployment environment and monitored for regressions when changing OS/container/JDK.

**Two separate listeners (`INET` and `INET6`):**

- Cleanly separates address policies, ACLs, logging, and metrics per family.
- Does not rely on assuming IPv6 wildcards accept IPv4.
- May require separate ports or OS-level IPv6-only configuration to avoid port-binding conflicts on the same port.
- Requires coordinating lifecycle, routing, health checks, and metrics across both listeners.

There is no single choice for every application. When strict policy and high portability are required, choose **two explicitly managed paths** or use a framework with clear guarantees and test across all target platforms.

### 16.2. Avoid Being “IPv6 Capable” on the Host While IPv4-Only in the App

A host having an IPv6 interface does not guarantee the app:

- Resolves AAAA records properly.
- Opens `INET6` sockets instead of `INET`.
- Binds `::` or the required IPv6 address.
- Accepts IPv6 clients through firewalls/LBs.
- Handles bracketed IPv6 URL literals.
- Avoids hardcoded IPv4 address parsing or IPv4-only regexes.
- Configures metrics, logs, and ACLs that work with IPv6 (including scoped addresses).

Test **end-to-end** from real clients, not just running `InetAddress.getByName("::1")` once.

### 16.3. Use Safe Data and IDs in Logs

Log probe outcomes (`ipv4_pass`, `ipv6_pass`, `dual_udp_accepts_ipv4`, error type), JDK version, network namespace, and permitted JVM configuration. Do not log real payloads, tokens, private keys, or request bodies. In multi-tenant test environments, avoid printing interface details or public addresses beyond what is authorized.

## 17. Pre-Release Testing Checklist

- [ ] Test IPv4 loopback `INET`: actually send/receive packets and verify exact bytes.
- [ ] Test IPv6 loopback `INET6`: do not only parse `::1`; bind/send/receive or connect.
- [ ] Verify `INET` cannot use an IPv6 address as IPv4.
- [ ] Test IPv6 wildcard `::` with an IPv4 sender on the same port to confirm dual-stack socket behavior if needed.
- [ ] If production uses TCP, test TCP IPv4/IPv6 connect + accept separately; UDP probes are not a substitute.
- [ ] Pass `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses` **at JVM startup**, not set at runtime mid-test.
- [ ] Test A and AAAA records, resolver order, and client fallback strategy if using hostnames.
- [ ] Test from clients **on external networks**, not only loopback, through LB/firewall/container.
- [ ] Check IPv6-only OS policies and port conflicts when running one or two listeners.
- [ ] Ensure every wildcard bind complies with ACLs and does not accidentally expose services externally.
- [ ] Gracefully mark IPv6 skipped/unavailable in unsupported CI; do not mask errors in environments where IPv6 is mandatory.
- [ ] Use socket/selector timeouts in tests, port 0, and close all resources via `try-with-resources`.
- [ ] Do not infer OS dual-stack from `instanceof Inet6Address` or from a single system property value.
- [ ] Record JDK version, OS/network namespace, and configuration changes between runs when investigating regressions.

## 18. Summary

**Protocol family is a choice made when creating a socket/channel, not a certificate that the service is dual-stack.** `StandardProtocolFamily.INET` is for IPv4; `INET6` is for IPv6 and on some systems permits communicating with IPv4 via a native dual-stack socket. **Binding `::1`, binding `::`, and binding `127.0.0.1` have different meanings**, and OS IPv6 support does not mean one listener handles both families.

A reliable practice is to **test four scenarios** (IPv4, IPv6, mismatch, and dual IPv6 wildcard + IPv4 sender), vary `-Djava.net.preferIPv4Stack` and `-Djava.net.preferIPv6Addresses` in **separate JVMs**, observe real socket outcomes, and verify from external clients beyond loopback during deployment. Do not over-extrapolate from DNS order, raw address objects, or a single UDP `send()`.

### Official Documentation Still Applicable

- [Oracle Java SE 26 — `StandardProtocolFamily`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardProtocolFamily.html): `INET` and `INET6`.
- [Oracle Java SE 26 — `DatagramChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/DatagramChannel.html), [`ServerSocketChannel`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/ServerSocketChannel.html), [`Selector`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html).
- [Oracle Java SE 26 — Networking Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html): `java.net.preferIPv4Stack`, `java.net.preferIPv6Addresses`, and JVM startup behavior.
- [Oracle Java SE 26 — `InetAddress`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html), [`Inet6Address`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Inet6Address.html): IPv6 literals/scopes, IPv4-mapped normalization.
- [Oracle Java SE 26 — `StandardSocketOptions`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/StandardSocketOptions.html): standard socket options; no portable `IPV6_V6ONLY`.