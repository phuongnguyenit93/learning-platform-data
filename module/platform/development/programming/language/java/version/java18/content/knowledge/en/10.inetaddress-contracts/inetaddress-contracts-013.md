# java.net.preferIPv4Stack and java.net.preferIPv6Addresses: Effects to Verify per JDK

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson distinguishes two system properties controlling socket family selection and IPv4/IPv6 address priority ordering in the JDK's networking stack. Both remain documented in Java 18 and modern JDKs. Actual behavior also depends on the OS, resolver, network configuration, and client libraries.

Two similarly named properties control two different decisions:

- `java.net.preferIPv4Stack` determines whether the application uses IPv4-only sockets or IPv6 sockets capable of dual-stack when the OS supports IPv6.
- `java.net.preferIPv6Addresses` determines IPv4/IPv6 priority ordering when a hostname has both address types and both families are available.

Both default to `false` and are checked **once when the JVM starts**. Therefore, configure them via the `-D` launcher flag or corresponding startup configuration; mutating `System.setProperty` after the JVM has initialized networking is not a reliable way to change behavior.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish socket family from the order of addresses returned when resolving a hostname.
2. Accurately interpret the three modes of `java.net.preferIPv6Addresses`: `false`, `true`, and `system`.
3. Predict the impact of `java.net.preferIPv4Stack=true` on IPv6-only and dual-stack server connections.
4. Configure both system properties before the JVM starts.
5. Observe addresses via `InetAddress.getAllByName` and distinguish lookup results from TCP connectivity.
6. Design separate tests for each configuration on the exact target JDK and deployment network environment.

## 2. Two Properties Control Two Different Layers

| Property | Primary decision | Default | When read |
|---|---|---:|---|
| `java.net.preferIPv4Stack` | Use IPv4-only sockets or dual-stack-capable IPv6 sockets | `false` | Once at JVM startup |
| `java.net.preferIPv6Addresses` | Prefer IPv4 or IPv6 addresses when both are available | `false` | Once at JVM startup |

Do not use these two names interchangeably. One property governs the native socket type used by the networking stack; the other governs address priority ordering in name resolution results.

## 3. `java.net.preferIPv4Stack`: Choosing IPv4-Only or Dual-Stack Sockets

### 3.1. Default `false`

When IPv6 is available on the operating system, the JDK defaults to using IPv6 sockets. On platforms supporting dual-stack, these sockets can connect to and accept connections from both IPv4 and IPv6 hosts.

This enables a single socket to serve or connect to both address families without the application having to create separate IPv4 and IPv6 sockets. Actual dual-stack capability still depends on OS support and socket configuration on that platform.

### 3.2. Setting `true`

If `java.net.preferIPv4Stack=true` is set, the application requests IPv4-only sockets when IPv4 is available. An important consequence is that the application cannot communicate with IPv6-only hosts through those sockets.

Example:

```text
java -Djava.net.preferIPv4Stack=true -jar app.jar
```

Do not enable this option merely because a hostname has an IPv4 address. It is a process-wide socket protocol-scope choice that can affect both clients and servers inside the same JVM.

### 3.3. What This Property Does Not Do

- Does not enable IPv4 on an OS without IPv4.
- Does not fix interface configuration, routes, firewalls, or NAT.
- Does not add A records for a hostname.
- Does not turn an IPv6-only service into an IPv4 service.
- Does not replace verifying the OS's actual dual-stack capability.

If the environment lacks IPv4 or IPv6, results also depend on the address families provided by the OS and the JDK implementation. Do not interpret the property name as a command that reconfigures the OS network stack.

## 4. `java.net.preferIPv6Addresses`: Prioritizing Address Order

This property applies when a hostname has both IPv4 and IPv6 addresses and IPv6 is available on the OS.

| Value | Meaning |
|---|---|
| `false` (default) | Prefer IPv4 addresses first to maintain compatibility with legacy applications |
| `true` | Prefer IPv6 addresses first when possible |
| `system` | Preserve the address order returned by the system-wide resolver |

Example hostname with two records:

```text
service.example.test
    A     -> 192.0.2.40
    AAAA  -> 2001:db8::40
```

With `false`, the JDK defaults to prioritizing IPv4 first. With `true`, the JDK prioritizes IPv6 first if that family is available. With `system`, the order from the system-wide resolver is preserved.

`192.0.2.0/24` and `2001:db8::/32` are address ranges reserved for documentation; examples do not represent reachable public servers.

### 4.1. This Property Does Not Enable IPv6

Setting `java.net.preferIPv6Addresses=true` does not enable IPv6 on the machine, assign an IPv6 address to an interface, or create AAAA records. If the OS does not support IPv6 or the hostname has no IPv6 address, the JDK cannot prioritize a nonexistent IPv6 address.

It also does not guarantee that TCP connections will succeed over IPv6. Routes, firewalls, the target service, network policies, and how the client tries addresses still determine connection outcomes.

### 4.2. `system` Means Keeping the Resolver's Order, Not Preferring IPv6

`java.net.preferIPv6Addresses=system` does not mean "prefer IPv6 according to OS config". It instructs the JDK to preserve the address order returned by the system-wide resolver. The resolver may return IPv4 first or IPv6 first depending on the OS and its configuration.

## 5. How the Two Properties Interact

`java.net.preferIPv4Stack` constrains the socket family; `java.net.preferIPv6Addresses` orders address families when both are needed. When configured together, read them in order:

1. Determine whether the OS supports IPv4 and IPv6.
2. Determine whether the socket stack is restricted to IPv4-only by `preferIPv4Stack`.
3. Only when both families are usable does `preferIPv6Addresses` govern priority order.

| `preferIPv4Stack` | `preferIPv6Addresses` | Interpretation |
|---|---|---|
| `false` | `false` | Dual-stack default when OS supports it; IPv4 prioritized first |
| `false` | `true` | Dual-stack when OS supports it; IPv6 prioritized first |
| `false` | `system` | Dual-stack when OS supports it; preserve system resolver order |
| `true` | `false` | Request IPv4-only sockets; cannot reach IPv6-only hosts |
| `true` | `true` | Request IPv4-only; IPv6 preference cannot expand a restricted family |
| `true` | `system` | Request IPv4-only; resolver order does not make sockets dual-stack |

If `preferIPv4Stack=true` and the OS has IPv4, the IPv4-only socket requirement dominates. Also setting `preferIPv6Addresses=true` does not restore IPv6-only connectivity.

## 6. Configuring at the Right Time: Before JVM Startup

Networking Properties specifies that both properties are checked only once at startup. Therefore, the standard way to configure them is via the launcher's `-D` flag.

Examples of each configuration:

```text
# Default: dual-stack when OS supports it, IPv4 first
java -Djava.net.preferIPv4Stack=false -Djava.net.preferIPv6Addresses=false -jar app.jar

# Dual-stack, prefer IPv6 first
java -Djava.net.preferIPv4Stack=false -Djava.net.preferIPv6Addresses=true -jar app.jar

# Request IPv4-only sockets
java -Djava.net.preferIPv4Stack=true -jar app.jar

# Dual-stack, preserve system resolver order
java -Djava.net.preferIPv6Addresses=system -jar app.jar
```

### 6.1. `System.setProperty` After Startup Is Not How to Change Policy

The following is not guaranteed to change networking policy:

```java
System.setProperty("java.net.preferIPv6Addresses", "true");
```

If the property was already read by the JDK during startup, changing it later does not make the initialized policy re-read it. Similarly, reading `System.getProperty` after calling the setter only reports the value in system properties; it does not prove the networking stack changed its family choice or address ordering.

To compare values, run each configuration in a fresh JVM. Do not use `Security.setProperty` for these two properties: they are **system properties**, unlike `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl` which are security properties.

## 7. Observing Configured Values in the Process

The following code prints the explicit values of the two system properties:

```java
public class IpPreferenceSettings {
    public static void main(String[] args) {
        System.out.println("java.version = " +
                System.getProperty("java.version"));
        System.out.println("java.vendor = " +
                System.getProperty("java.vendor"));
        System.out.println("java.net.preferIPv4Stack = " +
                System.getProperty("java.net.preferIPv4Stack"));
        System.out.println("java.net.preferIPv6Addresses = " +
                System.getProperty("java.net.preferIPv6Addresses"));
    }
}
```

If a property returns `null`, it means no explicit value is present in System Properties; JDK documentation specifies the default of both as `false`. The read value does not prove the OS has IPv6, dual-stack is enabled, or actual routes work.

## 8. Checking Address Order from the Resolver

Use `InetAddress.getAllByName` to inspect all addresses returned by the JVM for a hostname:

```java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;

public class AddressOrderProbe {
    public static void main(String[] args) throws UnknownHostException {
        if (args.length != 1) {
            throw new IllegalArgumentException("Hostname required");
        }

        InetAddress[] addresses = InetAddress.getAllByName(args[0]);
        for (int i = 0; i < addresses.length; i++) {
            InetAddress address = addresses[i];
            String family = address instanceof Inet4Address ? "IPv4"
                    : address instanceof Inet6Address ? "IPv6"
                    : "Unknown";

            System.out.printf("%d. %-7s %s%n",
                    i + 1, family, address.getHostAddress());
        }
    }
}
```

Run with a test hostname that has both A and AAAA records:

```text
java AddressOrderProbe.java service.example.test
```

Results depend on DNS, the system resolver, network stack, JDK, and startup configuration. To test `preferIPv6Addresses`, compare list ordering across separate JVMs run with `false`, `true`, and `system`. A hostname with only A records or only AAAA records is insufficient to test priority ordering between the two families.

`InetAddress.getByName` returns only one address; when testing order, use `getAllByName`. Do not hardcode a specific order or IP address as an expectation across all machines.

## 9. Testing Actual Connectivity

The resolved address list and TCP connectivity are two separate steps. After observing addresses, attempt connecting to a dual-stack endpoint you manage or are permitted to probe.

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;

public class ConnectEachAddress {
    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException("Hostname and port required");
        }

        String host = args[0];
        int port = Integer.parseInt(args[1]);

        for (InetAddress address : InetAddress.getAllByName(host)) {
            try (Socket socket = new Socket()) {
                socket.connect(new InetSocketAddress(address, port), 2_000);
                System.out.printf("CONNECTED %-24s %s%n",
                        address.getHostAddress(),
                        socket.getRemoteSocketAddress());
            } catch (IOException e) {
                System.out.printf("FAILED    %-24s %s: %s%n",
                        address.getHostAddress(),
                        e.getClass().getSimpleName(),
                        e.getMessage());
            }
        }
    }
}
```

Example run:

```text
java ConnectEachAddress.java service.example.test 443
```

This is a sequential per-address probe, not a Happy Eyeballs implementation. An HTTP application or client library may have its own retry, timeout, or parallel connection strategy. Do not use this probe's output to conclude every Java client will pick the same address.

## 10. Impact When Creating Server Sockets

`java.net.preferIPv4Stack` can also affect server-side sockets:

- With dual-stack sockets and a supporting OS, an IPv6 wildcard socket can accept both IPv4 and IPv6 connections.
- With `preferIPv4Stack=true`, an IPv4-only socket cannot accept connections to an IPv6-only address.

If a server must serve both IPv4 and IPv6 clients, verify actual socket binds, the OS, and firewalls. Do not rely solely on the system property value or assume every OS handles dual-stack identically.

An appropriate test is to start the server in a JVM under each configuration, log the bound address, and test connecting independently from an IPv4 client and an IPv6 client. If using containers, check the container's network namespace and port mappings; a JVM property does not enable IPv6 for a container on its own.

## 11. What the Two Properties Do Not Control

| Component | Controlled by the two properties? |
|---|---|
| Which A/AAAA records DNS has | No |
| Whether interfaces have IPv4/IPv6 configured | No |
| Routes to IPv4/IPv6 networks | No |
| Firewalls, security groups, NAT | No |
| DNS positive/negative cache TTL | No |
| Order in which the resolver returns addresses (within `preferIPv6Addresses` scope) | Influenced per preference choice |
| Socket family requested by the JDK (within `preferIPv4Stack` scope) | Influenced |
| Retry/Happy Eyeballs strategy of every client library | Not guaranteed |

In particular, `java.net.preferIPv6Addresses` does not replace designing fallback. If IPv6 addresses are prioritized but the IPv6 path is down, the application needs a proper connection strategy; merely changing address order does not guarantee fast enough fallback.

## 12. Verification Procedure by JDK and Environment

1. **Record runtime:** save `java.vendor`, `java.runtime.version`, `java.vm.version`, and `java.home`.
2. **Record OS/network:** verify OS IPv4/IPv6 support, interfaces, routes, and firewalls in the real runtime environment.
3. **Prepare a dual-stack test endpoint:** ensure the same hostname has both A and AAAA records and a listening service on both endpoints.
4. **Run fresh JVMs for each configuration:** default, IPv6 preference, system order, and IPv4-only if needed.
5. **Observe resolver:** use `InetAddress.getAllByName` to record families and order.
6. **Test TCP per family:** connect to IPv4 and IPv6 endpoints on the same port or respective ports.
7. **Test server bind:** confirm the server accepts connections over the required families.
8. **Repeat inside container/VM:** if deployed there, perform tests directly inside the actual network namespace.
9. **Record results:** save JVM flags, address output, TCP results, and OS configuration for reproducibility.

## 13. Self-Check Exercises

1. On what decision do `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses` differ?
2. Why can `preferIPv4Stack=true` prevent an application from connecting to an IPv6-only host?
3. Does `preferIPv6Addresses=true` enable IPv6 on the OS?
4. Which order does the `system` value of `preferIPv6Addresses` preserve?
5. Why must both properties be set before the JVM starts?
6. Why is `System.setProperty` after startup not a valid test for these two properties?
7. Why must `InetAddress.getAllByName` be used instead of `getByName` to observe ordering?
8. If the resolver returns IPv6 first but TCP connect fails, which additional layers should you inspect?
9. If a server binds IPv4-only, what happens to an IPv6-only client?

**Completion criteria:** You distinguish socket family from address ordering, configure both system properties at startup, observe lookup results, and separately verify TCP connectivity over IPv4/IPv6 in the actual deployment environment.

## 14. Authoritative References

- [Networking Properties — Java SE 18](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/doc-files/net-properties.html): contract, defaults, and the rule that both properties are read once at startup.
- [Networking Properties — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html): confirms current behavior of IPv4/IPv6 protocol properties.
- [Java Networking — Java SE 18](https://docs.oracle.com/en/java/javase/18/core/java-networking.html): description of dual-stack sockets and IPv4/IPv6 address selection.
- [InetAddress — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html): name resolution APIs and address lists.
- [OpenJDK InetAddress source](https://github.com/openjdk/jdk/blob/master/src/java.base/share/classes/java/net/InetAddress.java): how modern JDKs initialize lookup policy from both system properties and OS support state.
