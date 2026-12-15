# How IPv4, IPv6, and Address Ordering Affect Callers

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson explains how the JVM returns IPv4/IPv6 addresses, the meaning of ordering in the `InetAddress[]` array, dual-stack configurations still used on modern JDKs, and how callers choose addresses to connect. All core APIs exist since Java 18; the resolver SPI introduced in Java 18 continues to apply.

A hostname can map to multiple addresses. There may be multiple IPv4 (A) records, multiple IPv6 (AAAA) records, or both families. When an application sees only one address or always tries the first address, the returned order can directly affect connection success, latency, and fallback behavior.

What must be clearly understood is that **address family**, **address order**, and **socket usability** are three related but distinct issues. Preferring IPv6 does not prove the IPv6 network is functioning properly; preferring IPv4 does not make an IPv6-only service reachable.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish IPv4, IPv6, dual-stack, and scoped addresses.
2. Read the output of `InetAddress.getAllByName()` and understand the address ordering returned by the JVM.
3. Accurately explain the two system properties `java.net.preferIPv6Addresses` and `java.net.preferIPv4Stack`.
4. Understand `InetAddressResolver.LookupPolicy` and the responsibilities of a custom resolver since Java 18.
5. Design address selection/fallback with timeouts without blindly depending on element `[0]`.
6. Test IPv4/IPv6 behavior on your target JDK and deployment network environment.

## 2. IPv4, IPv6, and Dual-Stack

**IPv4** uses 32-bit addresses, typically written as four decimal numbers, e.g., `192.0.2.10`. **IPv6** uses 128-bit addresses, typically written in colon-separated hexadecimal format, e.g., `2001:db8::10`.

| Concept | Meaning | Example |
|---|---|---|
| IPv4 | 32-bit address family | `192.0.2.10` |
| IPv6 | 128-bit address family | `2001:db8::10` |
| Dual-stack | Machine/application can use both IPv4 and IPv6 | A hostname returns both A and AAAA |
| IPv4-only | Uses only IPv4 sockets | Cannot connect directly to IPv6-only targets |
| IPv6-only | Environment with only IPv6 capability; may require transition mechanisms like NAT64 to reach some IPv4 targets | Mobile or enterprise networks configured as IPv6-only |
| Link-local IPv6 | Address meaningful only on a specific network link | `fe80::1%<scope>` |

The addresses `192.0.2.0/24` and `2001:db8::/32` are documentation ranges, suitable for illustration but not Internet server IPs usable for real connections.

A hostname can resolve to multiple addresses:

```text
service.example.test
    ├── 192.0.2.10       IPv4
    ├── 192.0.2.11       IPv4
    ├── 2001:db8::10     IPv6
    └── 2001:db8::11     IPv6
```

This is an illustrative example of address count and families. Real DNS may return fewer, more, only one family, or an address set that changes over time and query location.

### 2.1. Address and Socket Are Two Different Concepts

`InetAddress` represents an IP address. It is not a network connection, does not represent a TCP port, and does not prove that the address is reachable.

- `Inet4Address` represents IPv4.
- `Inet6Address` represents IPv6.
- `InetAddress.getAddress()` returns the address bytes: 4 bytes for IPv4, 16 bytes for IPv6.
- `InetAddress.getHostAddress()` returns the address string for observation.
- `Socket` or a higher-level client API performs the actual connection to an address and port.

Therefore, seeing an `Inet6Address` in the result array does not prove the machine has an IPv6 route to that destination.

## 3. How Does the JVM Return and Order Addresses?

`InetAddress.getAllByName(host)` returns an address array supplied by the JVM's resolver. For hostnames, the resolver may rely on OS mechanisms or a custom provider. Starting in Java 18, the `InetAddressResolverProvider` SPI allows replacing the default resolver.

```mermaid
flowchart TD
    A["Application calls getAllByName(host)"] --> B["JVM's resolver"]
    B --> C["Apply address family policy"]
    C --> D["IPv4 / IPv6 address set"]
    D --> E["Apply ordering per policy"]
    E --> F["InetAddress[] in returned order"]
    F --> G["Caller picks one address or tries multiple addresses"]
    G --> H["Socket / HTTP client connects to target"]
```

`getByName(host)` returns a single `InetAddress`. When an application needs to inspect all results and choose how to use them, call `getAllByName(host)` once and process that array. Do not call both methods separately and assume the results of the two lookups are always identical.

### 3.1. Order Is an Important Part of the Result

Suppose the resolver returns:

```text
[
  2001:db8::10,  // IPv6
  192.0.2.10,    // IPv4
  2001:db8::11   // IPv6
]
```

If the application takes `addresses[0]`, it chooses IPv6. If the order changes so IPv4 comes first, the same code chooses IPv4. Thus, ordering affects **which address is tried first**, without asserting that it is the fastest or even connectable.

There is no immutable IP order across all machines, JVMs, and resolutions. Order depends on lookup policy, OS capabilities, the active resolver, and JVM startup configuration.

### 3.2. Two System Properties Controlling IPv4/IPv6 Behavior

The JDK provides two important properties:

| Property | Default | Meaning |
|---|---|---|
| `java.net.preferIPv6Addresses` | `false` | When both families can be used, chooses whether to prioritize IPv6 or IPv4 addresses. |
| `java.net.preferIPv4Stack` | `false` | When set to `true`, requests IPv4-only sockets; the application cannot connect directly to IPv6-only targets. |

These properties are checked **once at JVM startup**. Set them with `-D` on the Java launch command so the behavior is determined from the beginning. Changing them via `System.setProperty()` after networking classes have initialized is not a reliable configuration method.

`java.net.preferIPv6Addresses` accepts three values:

| Value | Behavior |
|---|---|
| `false` | Prioritizes IPv4 before IPv6 when both families are available; this is the default. |
| `true` | Prioritizes IPv6 before IPv4 when both families are available. |
| `system` | Preserves the order returned by the system-wide resolver. |

Examples running the same program in separate JVMs:

```text
java AddressOrder.java example.com
java -Djava.net.preferIPv6Addresses=true AddressOrder.java example.com
java -Djava.net.preferIPv6Addresses=system AddressOrder.java example.com
java -Djava.net.preferIPv4Stack=true AddressOrder.java example.com
```

The last command requests an IPv4-only stack. If the hostname has only IPv6 addresses, the application may not receive suitable IPv6 addresses or be able to connect using IPv4-only sockets. Do not set this property merely because you want IPv4 to appear first in a list.

**Important limitation:** if the OS does not support IPv6, the hostname has only one address family, or the resolver returns only one IP, changing `preferIPv6Addresses` may produce no observable difference. The property specifies a preference policy; it does not enable IPv6 on a network interface, create routes, or fix firewalls.

## 4. Observing Address Families and Ordering in Java

Create the file `AddressOrder.java`:

```java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;

public class AddressOrder {
    public static void main(String[] args) {
        String host = args.length > 0 ? args[0] : "localhost";
        if (host.isBlank()) {
            throw new IllegalArgumentException("Hostname must not be blank");
        }

        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            int ipv4Count = 0;
            int ipv6Count = 0;

            System.out.println("Host: " + host);
            for (int i = 0; i < addresses.length; i++) {
                InetAddress address = addresses[i];
                String family;

                if (address instanceof Inet4Address) {
                    family = "IPv4";
                    ipv4Count++;
                } else if (address instanceof Inet6Address) {
                    family = "IPv6";
                    ipv6Count++;
                } else {
                    family = "Unknown";
                }

                System.out.printf("[%d] %-7s %s%n",
                        i, family, address.getHostAddress());
            }

            System.out.printf("Total: %d IPv4, %d IPv6%n",
                    ipv4Count, ipv6Count);
        } catch (UnknownHostException e) {
            System.err.println("Could not resolve: " + host);
        }
    }
}
```

Run:

```text
java AddressOrder.java localhost
java AddressOrder.java example.com
```

To compare policies, re-run each command with a property from section 3.2. Each run uses a new JVM, so properties are read at startup.

When inspecting results, note:

- How many addresses are in the array.
- Whether both IPv4 and IPv6 are present or only one family.
- Which family appears first.
- The active network configuration and JDK.

Do not copy an observed order into a fixed test expectation. One machine may return only IPv4 loopback, while another has both `::1` and `127.0.0.1`.

## 5. How Does Address Ordering Affect the Caller?

### 5.1. When Using Only `getByName`

`getByName(host)` returns a single address. If the application uses that address to create a socket, the connection depends on the chosen address family. In a dual-stack environment, an IPv6 address chosen first may run into trouble if the IPv6 route is broken while IPv4 still works; the reverse situation can also happen.

```java
InetAddress address = InetAddress.getByName("service.example.test");
Socket socket = new Socket();
socket.connect(new InetSocketAddress(address, 443), 2_000);
```

This snippet tries only **one address**. If the connection fails, the application does not automatically know about remaining addresses in DNS to try next.

### 5.2. When Using `getAllByName`

The application can inspect the list and try each address according to an explicit policy. The following example tries sequentially with a timeout per address:

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.UnknownHostException;

public class ConnectWithFallback {
    public static void main(String[] args) throws Exception {
        if (args.length != 2 || args[0].isBlank()) {
            throw new IllegalArgumentException(
                    "Usage: java ConnectWithFallback.java <host> <port>");
        }

        String host = args[0];
        int port = Integer.parseInt(args[1]);
        if (port < 1 || port > 65_535) {
            throw new IllegalArgumentException("Port must be from 1 to 65535");
        }

        InetAddress[] addresses = InetAddress.getAllByName(host);
        IOException lastFailure = null;

        for (InetAddress address : addresses) {
            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(address, port), 2_000);
                System.out.printf("Connected successfully to %s:%d%n",
                        address.getHostAddress(), port);
                return;
            } catch (IOException e) {
                lastFailure = e;
                System.err.printf("Could not connect to %s: %s%n",
                        address.getHostAddress(), e.getClass().getSimpleName());
            }
        }

        throw new IOException("No address could be connected: " + host,
                lastFailure);
    }
}
```

Run against a server and port you are authorized to test:

```text
java ConnectWithFallback.java localhost 8000
java ConnectWithFallback.java example.com 443
```

This is a simple fallback example, not an optimal algorithm for every application:

- The 2-second timeout applies **per connection attempt**. If there are multiple addresses, total wait time can exceed 2 seconds.
- `getAllByName` can block during name resolution, and the API itself has no DNS timeout parameter.
- Sequential connection attempts can be slower than a strategy that tries multiple addresses with controlled concurrency.
- A connection error could be a timeout, connection refused, route failure, or network policy. Log the cause for diagnosis.
- Once connected, the snippet exits; it has not yet performed TLS or an application protocol.

In systems with strict latency requirements, set an **overall deadline** for the entire operation and allocate remaining time to each attempt. You can consider a Happy Eyeballs style strategy (RFC 8305), which staggers IPv6 and IPv4 attempts to avoid waiting too long on a broken address family. Do not implement complex connection racing manually if the HTTP client or networking library you use already provides a suitable, tested connection mechanism.

### 5.3. Do Not Confuse Resolution Order with Connection Order

The array from `getAllByName` indicates the address order returned by the resolver. The caller can:

1. Use the first address.
2. Try each address sequentially.
3. Prioritize one address family per application configuration.
4. Use a high-level client with its own connection strategy.

Therefore, two applications running on the same JDK and receiving the same IP array can still behave differently because they use that array differently. With `Socket`, passing an `InetAddress` directly into `InetSocketAddress` specifies exactly one IP. Do not assume the `InetSocketAddress(host, port)` constructor or a single `Socket.connect` call will automatically try the entire array that `getAllByName` might return.

## 6. Custom Resolvers and LookupPolicy Since Java 18

Java 18 added the `java.net.spi.InetAddressResolverProvider` SPI (JEP 418). The resolver selected for the JVM receives `InetAddressResolver.LookupPolicy` in `lookupByName`.

`LookupPolicy` describes two groups of information:

| Group | Constant | Meaning |
|---|---|---|
| Address family to query | `IPV4` | Request IPv4 addresses |
| Address family to query | `IPV6` | Request IPv6 addresses |
| Result order | `IPV4_FIRST` | Put IPv4 before IPv6 |
| Result order | `IPV6_FIRST` | Put IPv6 before IPv4 |

`IPV4` and `IPV6` can be combined to request both families. At least one address-family bit must be set. `IPV4_FIRST` and `IPV6_FIRST` are ordering choices; if neither FIRST bit is set, system order is used. `IPV4_FIRST` and `IPV6_FIRST` must not be set simultaneously.

A custom resolver must honor the passed policy: filter out unrequested address families and return results in the appropriate order. Thus, if an application installs a custom provider, the observed behavior depends on the provider logic as well as the OS resolver.

Do not implement a provider just to reorder a few elements in an array if existing system properties suffice. A provider is a JVM-wide configuration with broad impact on lookups across the process; use it only when you genuinely need a custom name resolution policy and test the entire application.

## 7. IPv6 Scope: Addresses May Need Interface Information

Some IPv6 addresses, especially **link-local** addresses in `fe80::/10`, are only meaningful on a specific interface or link. When using this type of address, a scope identifier (such as an interface name or index) can be essential to select the right path.

Do not strip the scope when storing or reconstructing addresses if the application needs to preserve semantics. `Inet6Address` provides `getScopeId()` and `getScopedInterface()` to inspect the scope of a scoped address.

Inspection example:

```java
import java.net.Inet6Address;
import java.net.InetAddress;

public class Ipv6ScopeInfo {
    public static void main(String[] args) throws Exception {
        for (InetAddress address :
                InetAddress.getAllByName(args.length > 0 ? args[0] : "localhost")) {
            if (address instanceof Inet6Address ipv6) {
                System.out.println("Address: " + ipv6.getHostAddress());
                System.out.println("Scope ID: " + ipv6.getScopeId());
                System.out.println("Interface: " + ipv6.getScopedInterface());
            }
        }
    }
}
```

Not every IPv6 address has a meaningful scope ID; global unicast addresses generally do not require an interface scope like link-local ones. Do not treat a scope ID observed on one machine as an index portable across machines.

## 8. Testing Behavior in a Real Environment

### 8.1. Comparing Across Separate JVMs

Run the `AddressOrder` program from section 4 in four cases:

```text
java AddressOrder.java localhost
java -Djava.net.preferIPv6Addresses=true AddressOrder.java localhost
java -Djava.net.preferIPv6Addresses=system AddressOrder.java localhost
java -Djava.net.preferIPv4Stack=true AddressOrder.java localhost
```

Record the address families and order. If you see no difference, check:

- Does the machine support IPv6 and is IPv6 enabled on the active interface?
- Does the resolver return both address families for the hostname?
- Are you using `localhost`, a name that may map to only one family on the current machine?
- Is there a custom provider or hosts configuration affecting the result?

### 8.2. Creating Local Test Data

To observe multiple mappings without relying on public DNS, you can use the JDK's `jdk.net.hosts.file` property. Create `lab-hosts`:

```text
192.0.2.10       dual.example.test
192.0.2.11       dual.example.test
2001:db8::10     dual.example.test
2001:db8::11     dual.example.test
```

Run:

```text
java -Djdk.net.hosts.file=lab-hosts AddressOrder.java dual.example.test
java -Djdk.net.hosts.file=lab-hosts -Djava.net.preferIPv6Addresses=true AddressOrder.java dual.example.test
```

The hosts-file property is a JDK testing mechanism. When enabled, the JDK uses the built-in hosts-file resolver instead of the normal system resolver; do not treat this as a way to configure DNS for production. When testing a custom `InetAddressResolverProvider`, keep this test separate because `jdk.net.hosts.file` affects resolver selection.

The IPs in the file are documentation addresses and cannot be used to prove real routing. The goal of this test is to observe **family filtering and result ordering**.

### 8.3. Testing Connectivity Address by Address

After observing the array, use `ConnectWithFallback` with a hostname and port of a service you control. Record which IPs connect successfully and which time out or are refused. Do not use a `ping` or `InetAddress.isReachable()` check to substitute for a TCP check to the actual application port.

Results may differ across Wi-Fi, VPN, cellular, containers, and CI runners. An IPv6 address present in DNS without an available IPv6 route can still fail to connect; that does not make the DNS record wrong.

## 9. Design Choices for Callers

| Requirement | Approach |
|---|---|
| Application only needs to display IPs | Use `getAllByName` to show available addresses; do not claim any single address is unique. |
| Application only supports IPv4 | Consider `java.net.preferIPv4Stack=true` at startup if IPv4-only is truly needed; note the limitation of not reaching IPv6-only targets. |
| Application needs dual-stack | Keep defaults where appropriate; test both IPv4 and IPv6 in the deployment environment. |
| Application has an IPv6-first policy | Set `java.net.preferIPv6Addresses=true` at startup and verify actual IPv6 connectivity; prepare fallback if required by business logic. |
| Need to preserve system order | Set `java.net.preferIPv6Addresses=system` at startup and understand that system order can still vary by environment. |
| Service has multiple IPs and needs fault tolerance | Use the full result set, overall deadline, per-attempt timeout, logging, and controlled fallback. |
| Using HTTP(S) | Prefer an appropriate HTTP client; do not manually replace the hostname with an IP if doing so breaks SNI or TLS hostname verification. |

### Design Mistakes to Avoid

- Taking only `getAllByName(host)[0]` and treating it as the service's permanent address.
- Enabling `preferIPv4Stack=true` to "fix DNS" when the real issue is routing, firewall, or IPv6 service availability.
- Enabling `preferIPv6Addresses=true` without checking IPv6 networking, then blaming DNS for all timeouts.
- Assuming `preferIPv6Addresses=system` produces the same order on all machines; it only preserves the order supplied by the system-wide resolver.
- Retrying sequentially with long timeouts, causing user requests to drag on proportional to the number of addresses.
- Using an IP obtained from DNS for HTTPS while forgetting to verify the original hostname in TLS.
- Hardcoding public IP addresses into automated tests.

## 10. Self-Check Exercises

1. A hostname has two A records and two AAAA records. Why is `getByName` insufficient to display all four addresses?
2. How do `java.net.preferIPv6Addresses=true` and `java.net.preferIPv4Stack=true` differ? Why cannot they be treated as two ways of writing the same option?
3. When `java.net.preferIPv6Addresses=system` is set, who determines the final order received by the JVM?
4. If the first element of the array is IPv6 but the machine has no IPv6 route to the target, what can happen? What must the application do to try the next address?
5. Why does a 2-second timeout per address not mean the maximum total connection time is 2 seconds?
6. How does `LookupPolicy.IPV4_FIRST` differ from `LookupPolicy.IPV4`?
7. Why is a scope ID important for some link-local IPv6 addresses?

**Completion criteria:** You can explain why the same hostname can have multiple addresses, read the order returned by the JVM accurately, distinguish address family preference from socket restriction, and design connection fallback aligned with the application's deadline.

## 11. Authoritative References

- [InetAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): contract for returning addresses and name resolution methods.
- [Inet6Address — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/Inet6Address.html): scope ID and interface of IPv6 addresses.
- [InetAddressResolver.LookupPolicy — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html): address family filtering and result ordering; available since Java 18.
- [Networking Properties — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/doc-files/net-properties.html): `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses`.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver SPI added in Java 18.
- [RFC 8305 — Happy Eyeballs Version 2](https://www.rfc-editor.org/rfc/rfc8305): principles for reducing latency when attempting connections across multiple address families.
