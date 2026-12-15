# Testing IPv4 and IPv6 Channels Across Supported Environments (Java NIO)

Java can communicate over TCP and UDP using **IPv4** or **IPv6** via channels in `java.nio.channels`. Since **Java 15**, `SocketChannel.open(ProtocolFamily)` and `ServerSocketChannel.open(ProtocolFamily)` allow choosing the protocol family explicitly. `DatagramChannel.open(ProtocolFamily)` has existed since Java 7 and continues to be supported. These APIs remain valuable on modern JDKs; this exercise uses **Java 17+**, without requiring new applications to target Java 15 itself.

The goal is to test actual **TCP** connections and **UDP** packets over IPv4/IPv6, detect whether the environment supports them, and structure tests/CI so that a programming bug is never disguised as "the machine lacks IPv6".

> **Principle:** Supporting IPv4 does not imply IPv6 support. Working IPv6 loopback (`::1`) also **does not** prove the host has external IPv6 Internet connectivity. JVM capabilities, OS configuration, network namespaces/containers, firewalls, and routing must be verified in the actual runtime environment.

## 1. Distinguishing APIs and Address Families

| API | Transport | IP Family Selection | Notes |
| --- | --- | --- | --- |
| `ServerSocketChannel.open(StandardProtocolFamily.INET)` | TCP server | IPv4 | `open(ProtocolFamily)` overload added in Java 15 |
| `ServerSocketChannel.open(StandardProtocolFamily.INET6)` | TCP server | IPv6 | Can throw `UnsupportedOperationException` if IPv6 is unsupported |
| `SocketChannel.open(StandardProtocolFamily.INET)` | TCP client | IPv4 | Opens an unconnected channel, then call `connect(...)` |
| `SocketChannel.open(StandardProtocolFamily.INET6)` | TCP client | IPv6 | Socket family is explicit; must still connect to a matching address |
| `DatagramChannel.open(StandardProtocolFamily.INET)` | UDP | IPv4 | Supports `ProtocolFamily` since Java 7 |
| `DatagramChannel.open(StandardProtocolFamily.INET6)` | UDP | IPv6 | Can fail when the platform lacks IPv6 |
| `SocketChannel.open()`, `ServerSocketChannel.open()`, `DatagramChannel.open()` | TCP/UDP | Provider/platform default | Never rely on no-arg overloads to claim both families were tested |

`StandardProtocolFamily.INET` specifies the IPv4 address family, and `StandardProtocolFamily.INET6` specifies IPv6. These specify **the socket protocol family**, not hostnames. JVM support for a family does not mean every address in that family can be bound or routed.

### Suitable Addresses for Local Machine Testing

| Purpose | IPv4 | IPv6 |
| --- | --- | --- |
| Loopback, local host or current namespace only | `127.0.0.1` (within `127.0.0.0/8`) | `::1` |
| Wildcard when listening on multiple interfaces | `0.0.0.0` | `::` |
| Connecting to a real server | IPv4 address or DNS A record | IPv6 address or DNS AAAA record |

**Prefer numeric loopback addresses** in this test. `localhost` can resolve to IPv4, IPv6, or both depending on hosts files, DNS resolvers, and JVM policies, obscuring which IP family is actually being tested. In basic tests, avoid wildcards because they can open ports on unintended interfaces.

`Inet4Address` represents IPv4 and `Inet6Address` represents IPv6; the literals `127.0.0.1` and `::1` do not depend on the Internet. When embedding IPv6 addresses in URLs, wrap them in brackets like `http://[::1]:8080`; however, for `new InetSocketAddress("::1", port)` or `InetAddress.getByName("::1")`, **do not** add URL brackets.

## 2. What Makes an IPv4/IPv6 Test Meaningful?

A solid IPv4/IPv6 test does more than instantiate channels:

1. **Open the right channel family:** call `open(INET)` or `open(INET6)` rather than relying on defaults.
2. **Bind the right address:** bind the TCP server or UDP receiver to `127.0.0.1` or `::1` on **port 0** so the OS allocates a free port.
3. **Retrieve the actual port:** inspect `getLocalAddress()` after `bind`; avoid hardcoding ports so parallel CI runs never collide.
4. **Exchange real data:** TCP client `connect` and `write`, server `accept` and `read`; UDP sender `send`, receiver `receive`.
5. **Assert the payload:** compare received bytes/characters against sent data, such as the ASCII string `ping`.
6. **Classify outcomes cleanly:** IPv4 must pass when required by the environment; IPv6 may `SKIP` only when declared **optional** and a capability check shows the environment is not ready. If the product contract requires IPv6, never `SKIP`.

**TCP is a byte stream**: a single `write` does not guarantee the peer receives all bytes in a single `read`; use loops and framing rules. **UDP is datagram-based**: each `send` transmits one message, without delivery, ordering, or deduplication guarantees. On loopback, UDP normally arrives very quickly, yet tests must still enforce finite timeouts.

## 3. Java 17+ Program Testing TCP and UDP Across Both IP Families

Create **`ChannelFamilyLab.java`** with the complete program below. It exercises only local loopback, requiring no Internet or external servers, and offers two modes:

- **Default:** IPv4 must PASS; IPv6 runs if the host can open and bind TCP/UDP on `::1`, otherwise reports `SKIPPED`.
- **`--require-ipv6`:** IPv6 is mandatory. Missing IPv6 loopback or IPv6 test failure exits with an error—suited for CI pipelines committed to IPv6.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.ByteBuffer;
import java.nio.channels.DatagramChannel;
import java.nio.channels.SelectionKey;
import java.nio.channels.Selector;
import java.nio.channels.ServerSocketChannel;
import java.nio.channels.SocketChannel;
import java.nio.charset.StandardCharsets;

public final class ChannelFamilyLab {
    private ChannelFamilyLab() {
    }

    public static void main(String[] args) throws Exception {
        boolean requireIPv6 =
                args.length == 1 && "--require-ipv6".equals(args[0]);

        if (args.length > 1 || (args.length == 1 && !requireIPv6)) {
            throw new IllegalArgumentException(
                    "Usage: java ChannelFamilyLab [--require-ipv6]");
        }

        exercise(StandardProtocolFamily.INET, "127.0.0.1");

        if (!canBindIPv6Loopback()) {
            if (requireIPv6) {
                throw new IllegalStateException(
                        "IPv6 loopback is required but unavailable");
            }
            System.out.println("INET6: SKIPPED (IPv6 loopback unavailable)");
        } else {
            // Capability passed. Failures in the test below must FAIL the job.
            exercise(StandardProtocolFamily.INET6, "::1");
        }
    }

    static boolean canBindIPv6Loopback() {
        try (ServerSocketChannel tcp =
                     ServerSocketChannel.open(StandardProtocolFamily.INET6);
             DatagramChannel udp =
                     DatagramChannel.open(StandardProtocolFamily.INET6)) {

            InetAddress local = InetAddress.getByName("::1");
            tcp.bind(new InetSocketAddress(local, 0));
            udp.bind(new InetSocketAddress(local, 0));
            return true;

        } catch (UnsupportedOperationException | IOException unavailable) {
            // Capability gate only for optional IPv6 mode.
            System.err.println("IPv6 bind check: "
                    + unavailable.getClass().getSimpleName());
            return false;
        }
    }

    static void exercise(StandardProtocolFamily family, String address)
            throws IOException {
        InetAddress loopback = InetAddress.getByName(address);

        testTcp(family, loopback);
        testUdp(family, loopback);

        System.out.println(family + ": TCP=PASS, UDP=PASS");
    }

    static void testTcp(StandardProtocolFamily family, InetAddress loopback)
            throws IOException {
        try (ServerSocketChannel server =
                     ServerSocketChannel.open(family)) {
            // Bind exact loopback and obtain an OS-assigned free port.
            server.bind(new InetSocketAddress(loopback, 0));

            try (SocketChannel client = SocketChannel.open(family)) {
                client.connect(server.getLocalAddress());

                try (SocketChannel accepted = server.accept()) {
                    ByteBuffer outgoing =
                            StandardCharsets.US_ASCII.encode("ping");
                    while (outgoing.hasRemaining()) {
                        client.write(outgoing);
                    }

                    ByteBuffer incoming = ByteBuffer.allocate(4);
                    while (incoming.hasRemaining()) {
                        if (accepted.read(incoming) < 0) {
                            throw new EOFException("TCP stream ended early");
                        }
                    }

                    incoming.flip();
                    String result = StandardCharsets.US_ASCII
                            .decode(incoming).toString();

                    if (!"ping".equals(result)) {
                        throw new IOException("Unexpected TCP payload");
                    }
                }
            }
        }
    }

    static void testUdp(StandardProtocolFamily family, InetAddress loopback)
            throws IOException {
        try (DatagramChannel receiver = DatagramChannel.open(family);
             DatagramChannel sender = DatagramChannel.open(family);
             Selector selector = Selector.open()) {

            receiver.bind(new InetSocketAddress(loopback, 0));
            receiver.configureBlocking(false);
            receiver.register(selector, SelectionKey.OP_READ);

            ByteBuffer outgoing =
                    StandardCharsets.US_ASCII.encode("ping");
            int sent = sender.send(outgoing, receiver.getLocalAddress());
            if (sent != 4) {
                throw new IOException("Could not send 4 UDP bytes");
            }

            // Wait at most 5 seconds so a test never hangs forever.
            if (selector.select(5_000) == 0) {
                throw new IOException("UDP receive timed out");
            }

            ByteBuffer incoming = ByteBuffer.allocate(16);
            if (receiver.receive(incoming) == null) {
                throw new IOException("UDP packet not available");
            }

            incoming.flip();
            String result = StandardCharsets.US_ASCII
                    .decode(incoming).toString();
            if (!"ping".equals(result)) {
                throw new IOException("Unexpected UDP payload");
            }
        }
    }
}
~~~

In the directory containing the file, run with JDK 17 or newer:

~~~bash
javac --release 17 ChannelFamilyLab.java
java ChannelFamilyLab
~~~

When the machine **supports both IPv4 and IPv6 loopback**, exact stdout is:

~~~text
INET: TCP=PASS, UDP=PASS
INET6: TCP=PASS, UDP=PASS
~~~

If the environment **cannot bind IPv6 loopback** while IPv4 works, stdout is:

~~~text
INET: TCP=PASS, UDP=PASS
INET6: SKIPPED (IPv6 loopback unavailable)
~~~

In that case stderr also prints a diagnostic line starting with `IPv6 bind check:` followed by the actual exception class name; **do not assume exact exception message wording**, as it varies by OS/JDK. If IPv4 fails, the program exits with an error and **does not** report PASS. If the IPv6 capability check passed yet TCP/UDP transmission fails, the program also fails—never converting a runtime failure into SKIP.

To make the test job enforce IPv6:

~~~bash
java ChannelFamilyLab --require-ipv6
~~~

If the environment supports IPv4 only, this throws `IllegalStateException` after running IPv4. In CI, that is an **intentional FAIL** because IPv6 support is mandatory. Distinguish this from an optional IPv6 job running on an IPv4-only runner.

### Why Is the Code Written This Way?

- `new InetSocketAddress(loopback, 0)` binds to the specific loopback address on dynamic port 0. Read the assigned port via `server.getLocalAddress()` or `receiver.getLocalAddress()`.
- The TCP client uses `SocketChannel.open(family)` and the server uses `ServerSocketChannel.open(family)`, genuinely exercising the `ProtocolFamily` overloads added in Java 15.
- `accept()` accepts the TCP connection after `connect()`. The program uses default blocking TCP channels; this is a sequential loopback test, **not** a concurrent multi-client server.
- `while (outgoing.hasRemaining())` handles partial `write`s. The TCP read loop continues until all four bytes arrive or throws `EOFException` if the peer closes early.
- UDP uses `DatagramChannel.open(family)` for both sender and receiver. `Selector.select(5000)` bounds packet waiting; `configureBlocking(false)` is required before registering with a `Selector`.
- `try-with-resources` closes channels and the selector even on failure, freeing ports for re-runs.
- `canBindIPv6Loopback()` tests only **opening and binding at that moment**; returning `true` does not guarantee subsequent transfers succeed, so `exercise(INET6, "::1")` must still run. In mandatory CI jobs, bind failures must likewise fail the job.

In real applications, enforce timeouts across **the full** TCP lifecycle (`connect`, `accept`, and `read`), such as non-blocking channels + `Selector` with deadlines or test-runner timeouts. The sample bounds UDP waiting, whereas blocking TCP calls could still stall on environmental hangs. Never ship the sample verbatim as a production server.

## 4. Checking Whether an Environment Supports IPv6

Three distinct levels of checks exist and cannot substitute for one another:

| Level | How to Check | What It Proves |
| --- | --- | --- |
| **API/JDK** | Call `ServerSocketChannel.open(INET6)`, `SocketChannel.open(INET6)` | Whether the JVM/provider accepts IPv6 socket families at runtime |
| **Local bind** | Bind TCP/UDP to `::1` on port 0 | Whether IPv6 loopback works in the current **network namespace** |
| **Remote network** | Connect to a real IPv6 endpoint and exchange data | Whether path routing, firewall, and DNS work for that target endpoint |

A container may enable IPv4 TCP/UDP while its namespace lacks IPv6 loopback or external IPv6 routes. Host IPv6 support does not imply **container** IPv6 support. Likewise, an interface having an IPv6 address does not prove a service port is reachable. The most reliable check for any capability is **actually transferring data over the corresponding channel**.

To inspect OS configuration, depending on platform:

~~~bash
# Linux: inspect IPv4/IPv6 addresses on interfaces
ip -4 address
ip -6 address

# macOS: inspect loopback interface
ifconfig lo0
~~~

In **PowerShell on Windows**:

~~~powershell
Get-NetIPAddress -AddressFamily IPv4
Get-NetIPAddress -AddressFamily IPv6
~~~

Diagnostic commands provide only **configuration evidence**; they do not guarantee `SocketChannel.connect`/`DatagramChannel.receive` will succeed. In locked-down environments, commands may be absent or restricted. Your Java test remains the authoritative verification of application behavior.

To test a service from another machine, use a **real interface IPv4/IPv6 address** with matching bind configuration, firewall rules, and routing. Neither `127.0.0.1` nor `::1` on a server is reachable from another machine; loopback addresses always loop back within the sender's own host/namespace.

## 5. Dual-Stack Behavior and Java System Properties

A common misconception is that **choosing `INET6` proves a socket accepts only IPv6**. On some OSes, an IPv6 socket can also accept IPv4 connections via IPv4-mapped IPv6 addresses under system dual-stack policies. Platform bind rules and socket options govern exact behavior. Testing `::1` verifies a genuine IPv6 path, yet if a project needs an **IPv6-only listener**, test socket options and incoming IPv4 connections explicitly.

Two common JVM properties:

| Property | Practical Effect |
| --- | --- |
| `-Djava.net.preferIPv4Stack=true` | Instructs the JVM to prefer **IPv4-only sockets**; when set, you **cannot** assume IPv6 sockets will work |
| `-Djava.net.preferIPv6Addresses=true` | Changes **address preference order** when a hostname has both A and AAAA records; does not create IPv6 routes or force a server to receive IPv6 |
| `-Djava.net.preferIPv6Addresses=system` | Uses the order returned by the OS/resolver when available; useful when respecting system ordering |

These properties are read **at JVM startup**. Pass `-D` options before the main class in a **fresh JVM process** when comparing; calling `System.setProperty` after startup is not a reliable test of these two flags.

For observational testing in a lab environment only:

~~~bash
java -Djava.net.preferIPv4Stack=true ChannelFamilyLab
java -Djava.net.preferIPv6Addresses=true ChannelFamilyLab
~~~

The first command may mark IPv6 unavailable; the second **does not change literal addresses** `127.0.0.1` or `::1` in the program because there is no hostname A/AAAA selection involved. That illustrates why IP-family tests should use literals paired with `StandardProtocolFamily`.

**Never write IPv6 tests using `InetAddress.getByName("localhost")`**: it can return an IPv4 address and let the test pass falsely. If you need to test dual-stack DNS resolution, write a dedicated DNS test with assertions matched to your resolver and network topology.

## 6. JUnit Testing and CI Strategy

Place `ChannelFamilyLab.java` under `src/main/java` (or an appropriate project package). The listing below is a **JUnit Jupiter test class**, not a program with `main`. When both files share a package, `exercise` and `canBindIPv6Loopback` can stay package-private as written.

**File `src/test/java/ChannelFamilyLabTest.java`:**

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.net.StandardProtocolFamily;
import org.junit.jupiter.api.Assumptions;
import org.junit.jupiter.api.Test;

class ChannelFamilyLabTest {
    @Test
    void ipv4LoopbackTcpAndUdp() throws Exception {
        ChannelFamilyLab.exercise(
                StandardProtocolFamily.INET, "127.0.0.1");
    }

    @Test
    void ipv6LoopbackWhenEnvironmentSupportsIt() throws Exception {
        Assumptions.assumeTrue(
                ChannelFamilyLab.canBindIPv6Loopback(),
                "IPv6 loopback is unavailable on this runner");

        ChannelFamilyLab.exercise(
                StandardProtocolFamily.INET6, "::1");
    }

    @Test
    void ipv6MustWorkOnDedicatedIpv6Runner() throws Exception {
        // Enable this test only in jobs configured to require IPv6;
        // remove @Test on optional matrix runners.
        assertTrue(ChannelFamilyLab.canBindIPv6Loopback(),
                "Runner is required to support IPv6 loopback");
        ChannelFamilyLab.exercise(
                StandardProtocolFamily.INET6, "::1");
    }
}
~~~

**Project integration note:** the three tests illustrate **two distinct policies**. `ipv6MustWorkOnDedicatedIpv6Runner` **should not run unconditionally on every optional runner**; put it only in mandatory IPv6 suites/profiles/jobs (or gate it via environment variables). Running all tests on an IPv4-only runner will intentionally fail the last test. Never downgrade a mandatory IPv6 requirement into `assumeTrue` across all jobs, or CI will report green even when the requirement is unmet.

CI can be structured into two groups:

1. **General compatibility job:** runs mandatory IPv4 tests and environment-gated optional IPv6 tests. Report executed count, **skipped** count, OS/JDK, and skip reason.
2. **Mandatory IPv6 job:** runner/container/network namespace provides IPv6 loopback; run `java ChannelFamilyLab --require-ipv6` or assert IPv6 capability before testing TCP/UDP. Any bind or transfer failure fails the job.

If the product requires **off-host IPv6**, add an integration job against a reachable IPv6 endpoint on a real test network. Loopback tests verify only the local host stack. For multi-JDK products, select the target JDK for your test runner; Java 15 introduced TCP `open(ProtocolFamily)`, while new deployments should use a vendor-supported JDK.

### When to Use `Assumptions.assumeTrue`?

In JUnit, a failed assumption marks the test **skipped/aborted**, not proven passing on IPv6. This is valid only when IPv6 is *optional* and CI monitors skip counts. If a feature requires IPv6, use an assertion so the build FAILS. Configure your test framework and build tool for the target JDK, and never confuse "0 failed tests" with "every test actually ran".

## 7. Common Mistakes and Fixes

| Symptom | Interpretation | Investigation / Action |
| --- | --- | --- |
| `UnsupportedOperationException` from `open(INET6)` | Provider/platform does not support the requested socket family | Check OS, container IPv6, and startup properties; SKIP only if IPv6 is optional |
| `BindException` or `SocketException` binding `::1` | IPv6 loopback not ready, address absent from namespace, or socket bind error | Verify address/interface and network namespace; preserve error type info |
| `ConnectException: Connection refused` | No server listening on that address/port or connection refused | Check bind, allocated port, target address, and server readiness timing |
| TCP `read` returns `-1` before full data | Peer closed the stream | Check protocol logic, partial I/O, and socket close ordering |
| UDP `receive` times out with no packet | Packet lost or dropped, wrong destination, network/filter rules | Check `send`, actual port, firewall, timeout; do not assume "IPv6 unsupported" |
| Code uses `localhost` and claims "IPv6 passed" | Resolver returned IPv4 | Use `::1` and `INET6` directly; separate DNS tests |
| Server listens on `::` yet IPv4 clients connect | Platform-dependent dual-stack behavior | Check IPv6-only policy and test both families explicitly |
| Works on local JDK but fails in CI | Different JDK/OS/namespace, Docker IPv6, DNS, or properties | Log runtime JDK, OS, bind address, container version, and test network |
| Test hangs | Blocking TCP `accept/read` or unresponsive network | Use non-blocking + `Selector`, timeouts, and deadlines in production/CI |
| "Address already in use" | Hardcoded ports across parallel test runs | Bind port `0` and query local address; close channels with try-with-resources |
| Treating UDP like TCP | UDP does not guarantee delivery or order | Add retry/ACK when needed; test messages rather than stream reads |

**Avoid:** catching all `IOException`s in an IPv6 test and printing `SKIP`. Once the capability check confirms binding `::1` works, a later `IOException` during data transfer may indicate a code bug, routing issue, port mismatch, firewall, or timeout. Fail the test and investigate. Gate/skip only when policy treats IPv6 as optional and environment checks show it unavailable.

## 8. Hands-on Checklist

- [ ] Selected **JDK 17+** (includes both TCP `open(ProtocolFamily)` APIs from Java 15); verified `java --version` and `javac --version`.
- [ ] Used `StandardProtocolFamily.INET` with `127.0.0.1` and `INET6` with `::1`, never inferring family from `localhost`.
- [ ] Bound **port 0**, read the actual port from the channel, and closed resources via `try-with-resources`.
- [ ] Tested **TCP** connection establishment and full byte transfer; tested **UDP** actual packet send/receive with finite timeout.
- [ ] Respected **TCP stream vs. UDP datagram** semantics; added framing and end-to-end deadlines for real apps.
- [ ] Distinguished **supported**, **unsupported/skipped**, and **functional failure**; skipped IPv6 only when optional.
- [ ] If CI advertises IPv6 support, configured a **`--require-ipv6`** job or mandatory assertion that fails when unavailable.
- [ ] Tested dual-stack, DNS/AAAA, global IPv6 addresses, and firewalls/routing separately when product features require them.
- [ ] Avoided internal hacks or legacy unsupported APIs, preferring documented Java NIO channels and system properties verified on the target environment.

Testing `INET` and `INET6` explicitly with channels and deterministic loopback addresses isolates **protocol-family selection bugs** from DNS and Internet routing issues. When an environment supports IPv6, both TCP and UDP transfers must succeed; when unsupported, report SKIP or FAIL transparently per product contract.

## Official Documentation

- [Java SE 25 – `ServerSocketChannel.open(ProtocolFamily)`, since Java 15](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/ServerSocketChannel.html)
- [Java SE 25 – `SocketChannel.open(ProtocolFamily)`, since Java 15](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/SocketChannel.html)
- [Java SE 25 – `DatagramChannel.open(ProtocolFamily)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html)
- [Java SE 25 – `StandardProtocolFamily.INET` and `INET6`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/StandardProtocolFamily.html)
- [Java SE 25 – Networking Properties, `preferIPv4Stack` and `preferIPv6Addresses`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html)
- [Java SE 25 – `Selector`/`SelectionKey` and non-blocking I/O](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/Selector.html)
- [JEP 373 – Reimplement Legacy DatagramSocket API (Java 15), modern networking stack context](https://openjdk.org/jeps/373)
