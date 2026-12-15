# Testing IPv4, IPv6, and Unsupported Protocol Families in Java

## 1. Purpose of the Tests

When a Java application uses TCP/UDP, asking "does the machine have networking?" is not enough. A runtime may be able to parse an IPv6 address string yet fail to open an IPv6 socket; a machine may have IPv6 enabled while a service binds only IPv4; or a **protocol family** may be represented as a Java enum constant yet be unsupported by the socket API in use.

After this lesson, you should be able to:

1. Distinguish an **IPv4 address**, an **IPv6 address**, a **socket protocol family**, and a **TCP/UDP transport protocol**.
2. Design independent tests: **parse address → open socket with proper family → bind → send/receive data → check errors**.
3. Verify behavior on the **actual JDK + OS + JVM configuration**, rather than assuming support merely because Java exposes the API class.
4. Properly test the **unsupported family** scenario (`UnsupportedOperationException`) and distinguish it from mismatched addresses, bind failures, or timeouts.
5. Record **PASS, FAIL, or conditional SKIP** so CI never masks a mandatory IPv6 requirement.

The `InetAddress`, `Inet4Address`, `Inet6Address`, `StandardProtocolFamily`, `DatagramSocket`, `DatagramChannel` APIs and `java.net` configuration properties below remain supported in modern JDKs. Examples run on **Java 17+** and can be checked on JDK 21; nothing relies on internal JDK APIs.

## 2. Four Frequently Confused Concepts

| Concept | Example | Meaning |
| --- | --- | --- |
| **IPv4 address** | `127.0.0.1` | 32-bit IP address; `InetAddress` returns `Inet4Address` when resolving a valid literal. |
| **IPv6 address** | `::1` | 128-bit IP address; corresponds to `Inet6Address`. |
| **Protocol family** | `StandardProtocolFamily.INET`, `INET6`, `UNIX` | Selects the address/socket family for APIs accepting `ProtocolFamily`. `INET` is for IPv4; `INET6` is for IPv6. |
| **Transport protocol** | TCP or UDP | Defines transport mechanics. `SocketChannel` uses TCP, `DatagramChannel` uses UDP; protocol family does not turn TCP into UDP. |

Two loopback addresses used in this lesson:

- `127.0.0.1`: IPv4 loopback, packets stay on the local machine.
- `::1`: IPv6 loopback, also stays on the local machine, **if the OS/JVM allows IPv6 sockets**.

Do not equate `localhost` with a single fixed address: depending on OS, resolver, JVM config, and `/etc/hosts`, `localhost` may resolve to IPv4, IPv6, or both. To test each family separately, use the literals `127.0.0.1` and `::1` to eliminate DNS variables.

`0.0.0.0` and `::` are **wildcard bind addresses** (listening across eligible interfaces); do not use them as target server addresses in application protocols. In URLs/URIs, an IPv6 literal with a port usually must be wrapped in square brackets, such as `http://[::1]:8080/`. Those brackets are URI syntax, not part of the IP address bytes.

**An important fact:** `InetAddress.getByName("::1")` can instantiate `Inet6Address` even when the machine **cannot open an IPv6 socket**. Successful address parsing only validates syntax/representation; it does not test the network stack's capabilities.

## 3. Defining the Test Contract Before Writing Code

Instead of a single test checking `instanceof Inet6Address`, separate the layers of evidence:

| Test ID | Condition | Action | Expected result |
| --- | --- | --- | --- |
| T1 — IPv4 parse | JDK has Java networking API | Parse `127.0.0.1` | `Inet4Address`, no network connection needed. |
| T2 — IPv6 parse | JDK has Java networking API | Parse `::1` | `Inet6Address`; do not infer OS IPv6 support. |
| T3 — IPv4 bind | IPv4 loopback available | `DatagramChannel.open(INET)` and bind loopback/port `0` | Socket created and bound successfully. |
| T4 — IPv4 UDP round trip | IPv4 loopback available | Send `PING` to local receiving socket | Receives exact 4 UTF-8 bytes and matching source address. |
| T5 — IPv6 bind | IPv6 is a required **or optional** capability | `DatagramChannel.open(INET6)` and bind `::1` | PASS when available; classify failure per environment requirements. |
| T6 — IPv6 UDP round trip | T5 succeeded | Send/receive `PING` over `::1` | Receives exact payload; on error, do not assume bind alone guarantees communication. |
| T7 — Unsupported family | JDK 17+ | `DatagramChannel.open(UNIX)` | `UnsupportedOperationException` for Unix-domain datagrams per current API. |

In T3/T5, port `0` asks the OS to pick an available **ephemeral port**, reducing collisions with other processes. In T4/T6, tests still configure a **timeout**; network tests must never hang indefinitely.

T7 is a **negative test**: the test PASSES specifically when the API rejects an unsupported family. Unlike T5, this is not an "environment missing IPv6" case. `UNIX` is the family for Unix-domain sockets; Java supports this socket type via **stream** `SocketChannel`/`ServerSocketChannel` on compatible platforms, whereas `DatagramChannel` does not support **Unix-domain datagrams**. Do not infer that "UNIX was completely removed from Java."

## 4. APIs and Exceptions to Understand

### 4.1. Parsing and Classifying Addresses

```java
InetAddress v4 = InetAddress.getByName("127.0.0.1");
InetAddress v6 = InetAddress.getByName("::1");

boolean isIPv4 = v4 instanceof Inet4Address;
boolean isIPv6 = v6 instanceof Inet6Address;
```

This is an **illustrative snippet**, not a standalone runnable file; imports and the complete program follow later. Passing an IP literal to `getByName` requires no DNS lookup; by contrast, calling `getByName("example.com")` or `getAllByName(...)` depends on the resolver/DNS, caching, and address-preference policies.

Do not distinguish IPv4 from IPv6 by checking the string length of `getHostAddress()`: IPv6 has compressed forms, optional *scope* IDs, and equivalent representations. Use `Inet4Address`/`Inet6Address` or `getAddress().length` (4 vs. 16 bytes) as needed.

### 4.2. Opening a Socket Bound to a Family

```java
try (DatagramChannel channel =
         DatagramChannel.open(StandardProtocolFamily.INET6)) {
    channel.bind(new InetSocketAddress(
            InetAddress.getByName("::1"), 0));
}
```

This is also an **illustrative snippet**. `DatagramChannel.open(ProtocolFamily)` opens a UDP channel for the specified family. The API may throw:

- **`UnsupportedOperationException`:** the requested family is not supported, e.g. `INET6` when IPv6 is unavailable, or `UNIX` for UDP datagrams.
- **`IOException`:** I/O error during open/bind, e.g. unable to bind address, insufficient resources, or port unavailable.
- **`UnsupportedAddressTypeException`:** the address passed to the channel does not match what the channel accepts, such as attempting to bind an IPv6 address to an IPv4-only channel on implementations that enforce this check.

`UnsupportedOperationException` and `UnsupportedAddressTypeException` are both unchecked exceptions yet **have distinct meanings**. `UnknownHostException` is an address-resolution failure; `SocketTimeoutException` waiting on UDP is a timeout; neither by itself proves the OS lacks family support.

### 4.3. OS Support and Reachability Are Two Different Layers

If `DatagramChannel.open(INET6)` succeeds, we only know the JDK/OS allows creating the channel; we still must `bind`. If `bind` succeeds, we know the local address is valid; yet we still do not know whether firewalls, network routes, or remote servers permit traffic. Hence you must separate **socket capability tests**, **loopback tests**, **DNS tests**, and **remote integration tests**.

## 5. Runnable Java 17+ Test Program

The file **`IpFamilyTests.java`** below checks:

- Parsing IPv4 and IPv6 literals.
- Opening/binding UDP channels with `INET` and `INET6`.
- Sending/receiving UTF-8 datagrams over loopback with a timeout.
- Negative test: `UNIX` is unsupported in `DatagramChannel`.
- Printing clear status if the environment cannot use IPv6.

```java
import java.io.IOException;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.StandardProtocolFamily;
import java.nio.channels.DatagramChannel;
import java.nio.charset.StandardCharsets;

public final class IpFamilyTests {
    private static void udpLoopback(String label, InetAddress address)
            throws IOException {
        try (DatagramSocket receiver =
                     new DatagramSocket(new InetSocketAddress(address, 0));
             DatagramSocket sender =
                     new DatagramSocket(new InetSocketAddress(address, 0))) {
            receiver.setSoTimeout(1500);

            byte[] sent = "PING".getBytes(StandardCharsets.UTF_8);
            sender.send(new DatagramPacket(
                    sent, sent.length, address, receiver.getLocalPort()));

            byte[] buffer = new byte[64];
            DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
            receiver.receive(packet);

            String result = new String(packet.getData(), packet.getOffset(),
                    packet.getLength(), StandardCharsets.UTF_8);
            if (!"PING".equals(result)
                    || !address.equals(packet.getAddress())) {
                throw new AssertionError(
                        label + " received unexpected datagram");
            }
            System.out.println(label + ": UDP loopback PASS");
        }
    }

    private static void verifyIp(String label,
                                 StandardProtocolFamily family,
                                 InetAddress address) throws IOException {
        try (DatagramChannel channel = DatagramChannel.open(family)) {
            channel.bind(new InetSocketAddress(address, 0));
            System.out.println(label + ": channel bind PASS");
        }
        udpLoopback(label, address);
    }

    public static void main(String[] args) throws IOException {
        InetAddress ipv4 = InetAddress.getByName("127.0.0.1");
        InetAddress ipv6 = InetAddress.getByName("::1");
        if (!(ipv4 instanceof Inet4Address)
                || !(ipv6 instanceof Inet6Address)) {
            throw new AssertionError("Unexpected address family");
        }
        System.out.println("Address classes: PASS");

        verifyIp("IPv4", StandardProtocolFamily.INET, ipv4);

        try {
            verifyIp("IPv6", StandardProtocolFamily.INET6, ipv6);
        } catch (UnsupportedOperationException | IOException ex) {
            System.out.println("IPv6: UNAVAILABLE_OR_ERROR ("
                    + ex.getClass().getSimpleName() + ")");
        }

        try (DatagramChannel unexpected =
                     DatagramChannel.open(StandardProtocolFamily.UNIX)) {
            throw new AssertionError("UNIX datagram unexpectedly supported");
        } catch (UnsupportedOperationException expected) {
            System.out.println("UNIX datagram: UNSUPPORTED (expected)");
        }
    }
}
```

**Program walkthrough:**

1. The two literals `127.0.0.1` and `::1` explicitly select each address family without depending on `localhost`.
2. `verifyIp` attempts `DatagramChannel.open(family)` and `bind`; only if that succeeds does it test real UDP.
3. `udpLoopback` binds two sockets on the same local address with distinct ephemeral ports; the sender transmits `PING` to `receiver.getLocalPort()`.
4. `setSoTimeout(1500)` prevents infinite hangs; on timeout, the exception propagates to `main`.
5. On receipt, the program slices the **exact payload region** via `getOffset()` and `getLength()`, then checks the source IP against the expected loopback address.
6. `try-with-resources` closes channels/sockets even when assertions fail.
7. For IPv4, failures propagate out of `main`: this test treats IPv4 unavailability as an environment/test failure. For IPv6, the example **logs a diagnostic** so the operator can decide whether IPv6 support is mandatory or optional.
8. The `UNIX` negative test passes when `UnsupportedOperationException` is thrown; if the API unexpectedly accepts Unix-domain datagrams, the program throws `AssertionError` to signal that the test assumption needs review.

**Example limitations:** This is an environment-capability probe, **not a complete automated suite covering all application requirements**. It uses loopback and does not prove external reachability; sending a `PING` payload does not replace load, fragmentation, packet loss, security, or dual-stack testing on real networks.

## 6. Compiling, Running, and Interpreting Output

Use JDK 17 or newer (e.g., JDK 21). Save the file strictly as `IpFamilyTests.java` and run from its directory:

```bash
javac --release 17 -encoding UTF-8 IpFamilyTests.java
java IpFamilyTests
```

On an environment verified with **OpenJDK 21 on Linux with IPv4 and IPv6 loopback enabled**, stdout is:

```text
Address classes: PASS
IPv4: channel bind PASS
IPv4: UDP loopback PASS
IPv6: channel bind PASS
IPv6: UDP loopback PASS
UNIX datagram: UNSUPPORTED (expected)
```

**Do not treat this as mandatory stdout on every machine.** If IPv6 is unavailable or disabled by JVM configuration, output can be:

```text
Address classes: PASS
IPv4: channel bind PASS
IPv4: UDP loopback PASS
IPv6: UNAVAILABLE_OR_ERROR (UnsupportedOperationException)
UNIX datagram: UNSUPPORTED (expected)
```

The `UNAVAILABLE_OR_ERROR` line is **diagnostic data**, not a PASS for an IPv6 requirement. If your application **requires IPv6 support**, CI must FAIL upon seeing this line (for instance, change the `catch` block to throw `AssertionError` after logging the cause). If the project **deliberately does not require IPv6 on that runner**, classify it as SKIP with a reason and run IPv6 tests on another runner that has IPv6.

### Testing an IPv4-Only Configuration in a Fresh Process

```bash
java -Djava.net.preferIPv4Stack=true IpFamilyTests
```

On OpenJDK 21 Linux, this command yields IPv4 PASS, IPv6 reporting `UNAVAILABLE_OR_ERROR (UnsupportedOperationException)`, and the UNIX negative test still PASSES. The `java.net.preferIPv4Stack` property is read at **JVM startup**; do not expect `System.setProperty(...)` after sockets are active to reconfigure the network stack.

In PowerShell, use the same `javac`/`java` commands when the JDK is on `PATH`. To compare multiple JDKs, invoke full paths to each executable or configure your toolchain, recording `java --version` for **every run**, not just on a developer's laptop.

## 7. JVM Networking Properties: Test Rather Than Guess

Two properties affecting IPv4/IPv6 are:

| Property | Typical values | Effect | What cannot be concluded |
| --- | --- | --- | --- |
| `java.net.preferIPv4Stack` | Default `false`; set `true` when explicitly desiring IPv4-only | When `true`, uses IPv4-only sockets; cannot reach IPv6-only hosts directly using that stack. | `false` **does not prove** OS/CI has IPv6. |
| `java.net.preferIPv6Addresses` | Default `false`; may be `true` or `system` | Affects address ordering when a hostname has both IPv4 and IPv6; `system` follows OS order. | `true` **does not enable IPv6** if IPv6 sockets are unsupported. |

Per current `java.net` documentation, both properties are evaluated **once at startup**. Hence each configuration combination must run in a **separate JVM**. If a test mutates these properties between cases within one JVM and assumes the stack switches accordingly, results may be invalid.

Example of separate runs:

```bash
java IpFamilyTests
java -Djava.net.preferIPv4Stack=true IpFamilyTests
java -Djava.net.preferIPv6Addresses=true IpFamilyTests
java -Djava.net.preferIPv6Addresses=system IpFamilyTests
```

Because this program uses IP literals, the `preferIPv6Addresses` variants **do not necessarily produce different output**. They primarily matter when evaluating how the resolver returns and orders addresses for hostnames with both A and AAAA records. Do not treat changes (or lack of changes) in loopback output as evidence about DNS.

In real applications, besides JVM properties, also record OS configuration, IPv6 interfaces, container networking, firewalls, DNS, and sandbox policies. Results on a local workstation do not guarantee identical behavior in CI or production.

## 8. Scoping DNS and Address-Selection Tests Properly

A solid DNS test separates:

- **DNS resolution:** which addresses does `InetAddress.getAllByName(host)` return; is each `Inet4Address` or `Inet6Address`?
- **Address selection:** does the client pick one address, try each sequentially, or implement fallback?
- **Transport:** does TCP/UDP connectivity to the chosen address actually succeed?
- **Service:** is the server listening on that protocol family?

Illustrative snippet showing how to inspect the family of resolved addresses (inside a program importing `java.net.*` and `java.util.*`):

```java
InetAddress[] addresses = InetAddress.getAllByName("localhost");
for (InetAddress address : addresses) {
    String family = address instanceof Inet6Address ? "IPv6" : "IPv4";
    System.out.println(family + " " + address.getHostAddress());
}
```

This snippet is **not a standalone program** and the list order/length is **environment-dependent output**. Do not assert that `localhost` always has two addresses or that IPv6 precedes IPv4.

For applications connecting to real hostnames, test handling of A-only, AAAA-only, dual A/AAAA where one path fails, DNS failure, and DNS record changes. Isolate each test in a controlled environment rather than relying on public Internet services outside the test suite's control.

**IPv4-mapped IPv6 addresses** and dual-stack sockets allow an IPv6 socket to handle IPv4 traffic on certain platforms/configurations. However, never infer that opening `INET6` means the application accepts both IPv4 and IPv6 on every OS. If dual-stack is required, test **both real IPv4 and IPv6 clients and servers**, port binds, wildcards, interfaces, firewalls, and v6-only configs in the target environment.

## 9. Negative Testing: Incompatible Family or Address

At least three distinct cases must be labeled accurately.

### 9.1. Family Unsupported by the API

`DatagramChannel.open(StandardProtocolFamily.UNIX)` is a valid negative test on JDK 17+: Java supports Unix-domain **stream** sockets in suitable configurations, whereas `DatagramChannel.open` documentation states **Unix domain sockets are not supported** for datagram channels. `UnsupportedOperationException` here is the expected outcome, not a network outage.

`StandardProtocolFamily.UNIX` was added in JDK 16. If you need source that compiles directly on JDK 15, do not reference this enum constant in JDK-15-only source; this lab uses `--release 17` to illustrate the Unix-domain socket boundary in modern APIs.

### 9.2. Family Exists in the API, Unavailable in OS/JVM

`DatagramChannel.open(StandardProtocolFamily.INET6)` may throw `UnsupportedOperationException` when IPv6 is disabled or unavailable. That does not mean `INET6` is deprecated. The accurate conclusion is **unavailable in the tested runtime/configuration**.

Inspect `java.net.preferIPv4Stack`, `::1` bindability, interface configuration, and container settings. Do not "fix" the test by arbitrarily switching it to `INET`, as that stops verifying the IPv6 requirement.

### 9.3. Mismatched Channel and Address

For instance, opening an `INET` (IPv4) channel and trying to bind the IPv6 address `::1` is an **address-family mismatch**. An implementation may report `UnsupportedAddressTypeException`; other exceptions vary by step and environment. To test this case, explicitly specify both the **channel family** and **address type** rather than relying on OS error text.

Common exceptions are not interchangeable:

| Signal | Interpretation | What to inspect |
| --- | --- | --- |
| `UnsupportedOperationException` from `open(INET6)` | Family unsupported by provider/OS at runtime. | JVM flags, OS/container IPv6, provider. |
| `UnsupportedOperationException` from `open(UNIX)` on UDP | Negative test PASS for current datagram API. | `DatagramChannel.open` contract. |
| `UnsupportedAddressTypeException` | Address type incompatible with channel/socket. | Match `INET`/`INET6` with `Inet4Address`/`Inet6Address`. |
| `BindException`/`SocketException` | Cannot bind address/port or native socket error. | Local address, port, interface, permissions, stack. |
| `UnknownHostException` | Cannot parse/resolve host. | IP literal, DNS, hosts file, resolver. |
| `SocketTimeoutException` | UDP receive timed out; no datagram seen. | Source/destination, route, firewall, server, timeout. |
| Sent without error, nothing received | UDP has no delivery guarantee; wrong family/port, dropped packet, or silent server. | Separate send, receive, and app protocol; log and test layer by layer. |

Do not write a single `catch (Exception)` block declaring everything "unsupported family": doing so blinds CI to real deployment or configuration errors.

## 10. PASS, SKIP, and FAIL Policy for CI

IPv6 expectations must be driven by **product requirements**, not a desire for green test runs.

| Situation | Decision | Rationale |
| --- | --- | --- |
| IPv4 is a baseline requirement, T3/T4 fails | **FAIL** | Fails fundamental application runtime requirements. |
| IPv6 is mandatory in production, T5/T6 fails | **FAIL** | Required capability missing; fix or change the runner. |
| Dedicated IPv4-only runner, IPv6 is tested on a separate runner | **SKIP with reason** on that runner | Precondition absent; real IPv6 verification must still run elsewhere. |
| `DatagramChannel.open(UNIX)` throws `UnsupportedOperationException` | **PASS** negative test | API rejects unsupported family per contract. |
| Negative `UNIX` test unexpectedly opens | **FAIL / investigate** | Contract or platform behavior changed relative to test assumptions. |
| Parsing `::1` yields `Inet6Address` while IPv6 bind fails | **DO NOT auto-PASS** | Parsing does not prove socket creation; apply the IPv6 requirement policy. |
| Hostname test resolves differently across runners | **Record environment data and investigate** | A/AAAA order may vary; not automatic proof of an app bug. |

In JUnit 5 or other test frameworks, assumptions can **skip an optional environment test**. Use assumptions strictly for truly optional conditions and always record a reason. Mandatory tests must use assertions to FAIL when preconditions are missing. The CLI example above prints diagnostics and **does not automatically fail** when IPv6 is unavailable; to use it as a required gate, modify the IPv6 `catch` block per your approved policy.

Tag tests separately as `ipv4`, `ipv6`, `dual-stack`, and `unsupported-family`, run them on target OSes/containers/JDKs, and preserve stdout/stderr alongside `java --version`. For UDP, keep loopback round-trip tests separate from two-host integration tests; never treat a localhost PASS as proof that production network paths work.

## 11. Design Practices for Reliable Tests

### Avoid Fixed Ports

Bind port `0` to obtain an OS-assigned port and send to `receiver.getLocalPort()`. This prevents collisions during parallel CI runs. If you need to test whether the application binds a configured port, use an isolated integration test with explicit service lifecycle management.

### Always Bound Wait Times

UDP `receive` can block indefinitely. `DatagramSocket.setSoTimeout` caps waiting so tests terminate and report diagnostics; a timeout does not prove the peer never received the request. For non-blocking `DatagramChannel`, the proper timeout mechanism is a `Selector`/deadline—do not assume `DatagramSocket` timeout behavior works identically through a channel.

### Validate Exact Bytes

A `DatagramPacket` buffer is often larger than the received payload. Use `getOffset()` and `getLength()` rather than decoding the entire buffer. For multi-byte or binary protocols, verify length, schema, and checksums where applicable; a `PING` payload tests only minimal round-trip connectivity.

### Do Not Ignore Security Configurations

Loopback only tests local transport; it does not represent firewalls, NAT, IPv6 link-local scoping, routing, multicast, or malformed traffic from untrusted clients. For IPv6 link-local (`fe80::/10`), addresses may require an interface-bound **zone/scope ID**; do not treat unscoped link-local literals as portable fixtures. For public IPs, test only against systems and address ranges you are authorized to probe.

### Do Not Rely Solely on Exception Names

Restricted permissions, missing interfaces, bad bind addresses, or missing IPv6 can fail at different stages. Tests should log **which step was reached** (parse/open/bind/send/receive), family, address, JDK, and OS. On unexpected errors, preserve the full stack trace or root cause in CI reports.

### Do Not Infer "IPv6 Unsupported" from DNS

Seeing no AAAA record for a hostname **does not prove** the host lacks IPv6; conversely, having an AAAA record **does not prove** the address is reachable. Classify DNS and socket capabilities independently.

## 12. Scaling Up to a Production-Quality Test Suite

Once the example program passes, organize a layered test suite:

1. **Unit:** IPv4/IPv6 parsing, `Inet4Address`/`Inet6Address` checks, `[::1]` URI formatting, input validation—no network needed.
2. **Local integration:** IPv4/IPv6 loopback bind and send/receive on matching runners, with bounded timeouts and socket cleanup.
3. **Negative/contract:** `open(UNIX)` rejected for `DatagramChannel`; IPv6 never marked PASS when unsupported by the runner; address-family mismatches reported as configuration/type errors.
4. **Dual-stack integration:** run the real service, test both IPv4 and IPv6 clients against the configured endpoint, inspecting server binds, firewalls, and fallback behavior if required.
5. **DNS integration:** simulate A-only, AAAA-only, dual A/AAAA, and DNS failures using a controlled resolver; assert the selection rules your code commits to, not generic resolver ordering.
6. **Transport fault:** inject packet loss, delay, reordering, or duplication at the appropriate test boundary to verify application UDP timeout/retry/idempotency logic.
7. **Deployment:** execute tests on JDKs, kernels, base images, and network modes matching production, not solely on developer machines.

You can capture a run summary table for each execution:

```text
JDK version/vendor: <actual java --version output>
OS/container: <actual platform and network mode>
JVM flags: <relevant -D or runtime flags>
IPv4 parse / bind / UDP: PASS | FAIL
IPv6 parse / bind / UDP: PASS | FAIL | SKIP (reason)
UNIX datagram negative test: PASS | FAIL
Dual-stack application test: PASS | FAIL | NOT_RUN
Evidence: <logs/test report from this exact run>
```

This is a **report template**, not program stdout. Populate values from observed evidence, never assumptions.

## 13. Self-Check Exercises

1. Why can `InetAddress.getByName("::1") instanceof Inet6Address` return `true` while `DatagramChannel.open(INET6)` still throws `UnsupportedOperationException`?
2. What is the difference between `StandardProtocolFamily.INET6` and the TCP/UDP protocols? Why does `DatagramChannel.open(UNIX)` failing not imply Unix-domain stream sockets are unsupported?
3. If `IPv6: UNAVAILABLE_OR_ERROR` appears in CI, when is SKIP valid and when must it FAIL? Who defines that rule?
4. What explains a case where **bind succeeds** yet an IPv6 client on another machine still cannot reach the service?
5. Why must `java -Djava.net.preferIPv4Stack=true ...` and `java ...` run in two separate JVM processes?
6. Why can a `localhost` test produce different results across Windows, Linux, and containers even with unchanged application code?
7. What test would you add to catch a service accidentally binding IPv4-only after IPv6 rollout?

## 14. Official Reference Documentation

- [Oracle Java API — DatagramChannel (JDK 25): open(ProtocolFamily), unsupported family, and Unix-domain datagrams](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/DatagramChannel.html).
- [Oracle Java API — StandardProtocolFamily (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/StandardProtocolFamily.html).
- [Oracle Java API — InetAddress (JDK 21): loopback, parsing, getAllByName, IP addresses](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/InetAddress.html).
- [Oracle Java API — DatagramSocket (JDK 21): bind, send, receive, and SO_TIMEOUT](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/DatagramSocket.html).
- [Oracle Java — Networking Properties (JDK 21): preferIPv4Stack, preferIPv6Addresses](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/doc-files/net-properties.html).
- [Oracle Java API — UnixDomainSocketAddress (JDK 21)](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/UnixDomainSocketAddress.html).

**Key takeaway:** IPv4/IPv6 testing must separate **address type**, **family accepted by API/OS**, **bind**, **real send/receive**, and **product requirements**. An `UnsupportedOperationException` is only meaningful when you know which exact call threw it: either a passing negative test (`UNIX` with datagrams), or a signal to fix the environment or FAIL a mandatory IPv6 check.
