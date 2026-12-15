# Hostname Resolution in Java and the Role of the OS Resolver or Custom Provider

> **Scope:** The `java.net.InetAddress` contract and the `java.net.spi.InetAddressResolverProvider` mechanism introduced in Java 18 (JEP 418), still present in modern JDKs. This lesson focuses on how hostnames are translated into IP addresses, what is decided by the operating system, when to replace the resolver, and the limitations that need to be verified in real-world applications.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish between a **hostname**, an **IPv4/IPv6 address**, a **forward lookup** (hostname → IP), and a **reverse lookup** (IP → hostname).
2. Properly use `InetAddress.getByName`, `getAllByName`, `getHostAddress`, `getHostName`, and `getCanonicalHostName`; recognize environment-dependent results.
3. Explain how Java 18+ selects the **JDK built-in resolver** or an **application-provided `InetAddressResolverProvider`**.
4. Understand name resolution caching, IPv4/IPv6 policies, `UnknownHostException` errors, and how to test without relying on public DNS.
5. Write a small provider that delegates unhandled names to the default resolver without causing recursion.

## 2. What Problem Does InetAddress Solve?

Applications typically know a service name such as `api.example.com`, while the network layer needs an IP address to connect. `InetAddress` is Java's IP address model; its lookup methods translate a hostname into one or more `Inet4Address` / `Inet6Address` objects. A single name may point to multiple IPs, and the list may change over time, network zone, DNS records, or resolver policy.

| Term | Meaning | Example |
|---|---|---|
| Hostname | Logical name to be resolved | `api.example.com` |
| IPv4 / IPv6 literal | IP address already in text form | `192.0.2.10` / `2001:db8::10` |
| Forward lookup | Finding IPs from a hostname | `api.example.com → [IPv4, IPv6, …]` |
| Reverse lookup | Finding a name from an IP address | `192.0.2.10 → hostname, if available` |
| Resolver | Component that performs the lookup | JDK default resolver or custom provider |

`192.0.2.0/24` and `2001:db8::/32` are address ranges reserved for documentation; they are used below for illustration, **not** as production Internet server addresses.

```mermaid
flowchart TD
    A["Application calls InetAddress.getAllByName(host)"] --> B["Check JVM name resolution cache"]
    B -->|Cache still valid| C["Return cached address or error"]
    B -->|Lookup needed| D["JVM system-wide resolver"]
    D --> E{"Custom resolver selected?"}
    E -->|Yes| F["InetAddressResolver from provider"]
    E -->|No| G["JDK built-in resolver"]
    F -->|"May delegate"| G
    G --> H["OS configuration / hosts / naming services"]
    F --> I["Result or UnknownHostException"]
    H --> I
    I --> J["Cache per policy and return to application"]
```

The diagram illustrates the typical lookup flow. The cache may answer before the resolver is called; some operations with **IP literals** only check syntax or create objects without performing a name query.

## 3. API Contract: Which Methods Actually Perform Lookups?

| API | Contract to remember |
|---|---|
| `InetAddress.getByName(host)` | Resolves the hostname and returns **one** address from the result set; `UnknownHostException` when it cannot be resolved. |
| `InetAddress.getAllByName(host)` | Returns an **array of addresses** matching the hostname according to the resolver and JVM address selection/ordering policy. Do not assume a fixed number of elements or a fixed order. |
| `address.getHostAddress()` | Returns the **IP string** of the current object; does not require a reverse lookup. |
| `address.getHostName()` | Returns the name already attached to the object if present; if the name is unknown, may perform a reverse lookup. |
| `address.getCanonicalHostName()` | Attempts to find the fully qualified domain name via the resolver using a reverse lookup; if not found, may return the IP string itself. |
| `InetAddress.getByAddress(bytes)` | Creates an object from **4 IPv4 bytes** or **16 IPv6 bytes**; does not query DNS, throws an error if the length is invalid. |
| `InetAddress.getLoopbackAddress()` | Gets the appropriate loopback address (`127.0.0.1` or `::1`); suitable for local checks. |
| `InetAddress.getLocalHost()` | Gets the current machine's hostname and resolves it; not guaranteed to return the IP of the network interface the application expects. |

A few easily confused details:

- `getByName("192.0.2.10")` and `getByName("2001:db8::10")` accept an **IP literal** and only verify the address format without querying DNS. Starting in **JDK 22**, `InetAddress.ofLiteral(String)` is available to parse literals explicitly; when writing code targeting Java 18, use APIs available since Java 18 such as `getByAddress` for situations where you need to be certain no name lookup occurs.
- `getByName(null)` or `getByName("")` returns the loopback address per the API contract. Therefore, **explicitly check for empty hostnames** if the input must be a valid service name; do not let an empty input inadvertently become a connection to the local machine.
- `getByName` is not synonymous with opening a TCP connection, checking a service port, or verifying a TLS certificate. Successful resolution does not mean the service is reachable.
- `getHostName` may return a name that was already remembered, so it is not suitable for forcing a reverse record check. `getCanonicalHostName` may attempt a reverse lookup, but it is **not** a mechanism for authenticating server identity.

### Example A: Observing Resolution Results

Run `HostnameLookup.java` on **JDK 18 or later**:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public class HostnameLookup {
    public static void main(String[] args) {
        String host = args.length > 0 ? args[0] : "localhost";
        if (host.isBlank()) {
            throw new IllegalArgumentException("Hostname must not be blank");
        }

        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            System.out.println("Host: " + host);
            for (InetAddress address : addresses) {
                System.out.printf("%s (%s)%n",
                        address.getHostAddress(),
                        address.getClass().getSimpleName());
            }
        } catch (UnknownHostException e) {
            System.err.println("Could not resolve host: " + host);
            // Could be due to nonexistent name, naming service failure, network failure, etc.
        }
    }
}
```

Run using the Java source-file launcher:

```text
java HostnameLookup.java localhost
java HostnameLookup.java example.com
```

`localhost` is usually present in the operating system configuration; `example.com` requires an environment capable of resolving external names. The number of IPs and the printed order **may vary** across machines and runs; do not treat this example as a test with fixed IP results.

### Example B: Creating an IP Without Relying on DNS

```java
import java.net.InetAddress;

public class LiteralAddress {
    public static void main(String[] args) throws Exception {
        byte[] ipv4 = {(byte) 192, 0, 2, 10};
        InetAddress address = InetAddress.getByAddress(ipv4);

        System.out.println(address.getHostAddress()); // 192.0.2.10
        System.out.println(address.getAddress().length); // 4
        System.out.println(InetAddress.getLoopbackAddress().isLoopbackAddress()); // true
    }
}
```

Do not use `getCanonicalHostName()` in this test if you want to keep it independent of reverse lookups.

## 4. Default Resolver: Java Delegates to the Runtime Environment

If the application does not register a suitable provider, `InetAddress` uses the **JDK built-in resolver**. This resolver typically calls the platform's name lookup mechanisms; it may use local network configuration, the `hosts` file, and naming services such as DNS depending on the operating system. Therefore, one cannot simply infer that *every* `getAllByName` call sends a DNS query over the network.

On some operating systems, the lookup order and data sources are influenced by the hosts configuration file, system name lookup mechanisms, DNS servers, search domains, VPNs, or container network configurations. Exact behavior is determined by the platform; Java does not promise that results across these environments will be identical.

**Practical consequences:**

1. An `api.internal` record may resolve inside a corporate VPN but throw `UnknownHostException` on a machine not connected to the VPN.
2. A hostname may return both A (IPv4) and AAAA (IPv6) records; the JDK version, network capabilities, and address preference policy affect the returned results.
3. A DNS service may change an IP, yet a Java process may still see the old record due to the **JVM cache** or caching at the OS/resolver layer.
4. `nslookup` / `dig` querying DNS directly may not reflect the same chain of data sources used by the OS name lookup mechanism. When diagnosing, compare results running **directly inside the JVM** as well.

A useful option when **testing local mappings** is the `jdk.net.hosts.file` system property. When configured, the JDK uses the specified hosts file to resolve names through its own mechanism instead of the normal system resolver. For example:

```text
# Contents of lab-hosts file (hosts format)
192.0.2.10 api.lab.test
```

```text
java -Djdk.net.hosts.file=lab-hosts HostnameLookup.java api.lab.test
```

If the specified file does not exist or does not contain the target hostname, the corresponding lookup may receive `UnknownHostException`; it does not fall back to the OS DNS by default. This is a testing tool with a finite name scope, not a mechanism to replace the entire name resolution system for production applications. When testing a **custom provider**, do not enable `jdk.net.hosts.file` because this configuration may cause the JDK to select the hosts file resolver instead of the provider.

## 5. Java 18: How Does a Custom InetAddressResolverProvider Work?

Starting in **Java 18**, JEP 418 adds a public SPI:

- `java.net.spi.InetAddressResolverProvider`: a **factory** that creates a resolver. The implementing class requires a no-arg constructor and two methods: `get(Configuration)` and `name()`.
- `java.net.spi.InetAddressResolver`: the forward lookup contract `lookupByName(String, LookupPolicy)` and reverse lookup contract `lookupByAddress(byte[])`.
- `Configuration.builtinResolver()`: allows a provider to delegate unhandled names to the built-in resolver without calling back into `InetAddress.getByName`.
- `Configuration.lookupLocalHostName()`: retrieves the local hostname from system configuration when truly needed.
- `LookupPolicy`: describes the IPv4/IPv6 address families to return and their priority order. The provider is responsible for respecting this policy.

**Key point:** Java selects **one resolver for the entire JVM**, via `ServiceLoader` using the system class loader when the first lookup occurs after the VM is fully initialized. The first provider found will be used; the discovery order among multiple providers is **not guaranteed**. If no provider is present, the default resolver is used. If a provider's `get(Configuration)` throws an error, the error is propagated to the call that triggered the lookup; do not assume the JDK automatically skips a broken provider. Very early lookups during boot may use the built-in resolver.

There is no public API under this contract to switch providers per `getByName` call or hot-swap the running resolver. Treat the provider as a **process-wide** configuration, and launch a new JVM when testing registration changes.

### 5.1. Understanding LookupPolicy Accurately

`lookupByName` receives a `LookupPolicy` with characteristic bits:

| Constant | Meaning |
|---|---|
| `LookupPolicy.IPV4` | Must look up/return IPv4. |
| `LookupPolicy.IPV6` | Must look up/return IPv6. |
| `LookupPolicy.IPV4_FIRST` | When both address families are present, prioritize IPv4 in the result order. |
| `LookupPolicy.IPV6_FIRST` | When both address families are present, prioritize IPv6 in the result order. |

Read using `policy.characteristics()` and check bits with the `&` operator. `IPV4` and `IPV6` can be combined; `IPV4_FIRST` and `IPV6_FIRST` express **ordering**, not that only that single address family should be looked up. If neither FIRST bit is set, preserve system order. When returning multiple addresses, the provider must filter and order them appropriately; if no address belongs to the requested family, throw `UnknownHostException`.

### 5.2. Provider Example: Mapping Only One Test Hostname

The example uses the documentation address `192.0.2.10` and name `api.lab.test`. The provider answers for this name, handles the reverse direction for the test IP, and delegates all other cases to the default resolver. The code uses only APIs available in **Java 18**.

Create `src/main/java/demo/resolver/LabResolverProvider.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.stream.Stream;

public final class LabResolverProvider extends InetAddressResolverProvider {
    private static final String LAB_HOST = "api.lab.test";
    private static final byte[] LAB_IP = {(byte) 192, 0, 2, 10};

    @Override
    public String name() {
        return "lab-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        // Get the delegate directly: do not call InetAddress.getByName here.
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy) throws UnknownHostException {
                if (!LAB_HOST.equalsIgnoreCase(host)) {
                    return builtin.lookupByName(host, policy);
                }

                // IPv4-only mapping; must respect the requested address family.
                if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(host);
                }
                return Stream.of(InetAddress.getByAddress(LAB_IP));
            }

            @Override
            public String lookupByAddress(byte[] address)
                    throws UnknownHostException {
                if (Arrays.equals(LAB_IP, address)) {
                    return LAB_HOST;
                }
                return builtin.lookupByAddress(address);
            }
        };
    }
}
```

Create `src/main/java/demo/App.java`:

```java
package demo;

import java.net.InetAddress;

public final class App {
    public static void main(String[] args) throws Exception {
        for (InetAddress address : InetAddress.getAllByName("api.lab.test")) {
            System.out.println(address.getHostAddress()); // 192.0.2.10
        }
    }
}
```

Register the provider with `ServiceLoader` using a file **with no extension**:

```text
src/main/resources/META-INF/services/java.net.spi.InetAddressResolverProvider
```

With exact one-line content:

```text
demo.resolver.LabResolverProvider
```

In common Maven/Gradle projects, resources in `src/main/resources` are packaged onto the runtime classpath; verify that `META-INF/services/java.net.spi.InetAddressResolverProvider` is actually present in the build output or JAR. For a **named module**, you can register via `provides java.net.spi.InetAddressResolverProvider with demo.resolver.LabResolverProvider;` in `module-info.java` and ensure the module providing the provider is included in the runtime configuration. The two registration forms are deployment methods depending on the build environment; the code example above uses the classpath.

**Avoid common pitfalls:**

- Do not call `InetAddress.getAllByName(host)` or `getByName(host)` to "fall back" **inside** `lookupByName`: the callback will go through the custom resolver itself and may cause infinite recursion.
- In `get(Configuration)`, avoid operations that trigger lookups, complex class loading, or holding locks for a long time; provider initialization can cause dependency cycles or deadlocks.
- If a provider only declares an IPv4 address like the example, do not return IPv4 when `LookupPolicy` requests IPv6 only. A real-world provider also needs to handle full result ordering, hostname normalization, backend errors, and operational observability.
- Do not rely on provider ordering if the application has multiple implementations on the classpath/module path.

**When do you need a custom provider?** When a Java process needs a specialized resolution policy, such as service discovery in an internal network, mappings in a test environment, a custom hostname backend, or a lookup logging/monitoring layer. For typical applications, prefer using the built-in resolver and standard runtime network configuration.

## 6. Name Resolution Caching Is Part of the Operational Contract

`InetAddress` maintains a cache for both successful and unsuccessful lookups. In addition, the underlying OS or naming service may also have its own cache, so DNS changes may not appear immediately in the application.

| Java security property | Effect | Value semantics |
|---|---|---|
| `networkaddress.cache.ttl` | Duration to keep **successful** resolution results | Seconds; `0` means no caching; negative number caches forever. Default depends on implementation/configuration. |
| `networkaddress.cache.negative.ttl` | Duration to keep **failed** lookups | Seconds; `0` means no caching, negative number caches forever; default is typically `10` seconds per JDK documentation. |
| `networkaddress.cache.stale.ttl` | Allows using a stale successful result when refresh fails | `0`/unset disables it; positive value is the duration to keep stale results; interacts with the positive TTL. |

These three keys are Java **security properties**, not configured directly via `-Dnetworkaddress.cache.ttl=...` or `System.setProperty("networkaddress.cache.ttl", ...)`. They can be set in the JDK's security configuration or via a security properties file loaded at startup. Example of a `resolver-security.properties` file for experimentation:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
networkaddress.cache.stale.ttl=0
```

```text
java -Djava.security.properties=resolver-security.properties -cp <classpath> demo.App
```

These are **illustrative values**, not a general recommendation for all systems. A short TTL causes the backend to be queried more frequently; a long TTL makes the application slow to pick up IP changes. Set the configuration before the first lookup and verify on the exact JDK being deployed.

## 7. IPv4, IPv6, and Address Ordering

On platforms that support both address families, the following system properties can affect how Java selects sockets and orders addresses:

- `java.net.preferIPv6Addresses=true`: prefers IPv6 addresses when appropriate; `system`: preserves the order returned by the system-wide resolver; `false`: normally prefers IPv4.
- `java.net.preferIPv4Stack=true`: requests using the IPv4 stack; unsuitable if connecting to IPv6-only targets is required.

These options are read **at JVM startup**. For example:

```text
java -Djava.net.preferIPv6Addresses=system HostnameLookup.java example.com
```

Do not treat the IP order returned by `getAllByName` as a fixed contract. If a system must connect reliably across multiple addresses, design an appropriate connection/fallback strategy; do not simply pick element `[0]` by default and assume it is the service's long-term address.

## 8. Error Handling, Performance, and Safety

| Symptom | Meaning / Diagnostic Direction |
|---|---|
| `UnknownHostException` | The resolver could not return an address; could be due to wrong hostname, hosts/DNS configuration, VPN, network, negative cache, or custom backend. This exception **does not prove** the host permanently does not exist. |
| Lookup succeeds but connection fails | Name resolution and TCP/TLS connection are separate steps; check destination IP, port, route, firewall, TLS, and connection timeout. |
| DNS changes but Java still returns the old IP | Check the JVM cache, OS cache, and TTL configuration before concluding the provider is broken. |
| Works on one machine, fails on another | Compare JDK version, network settings, hosts file, VPN, DNS/search domain, IPv6 capability, and loaded providers. |
| Slow lookup | Name-based lookup methods of `InetAddress` can **block the calling thread**; plan timeouts/thread limits at the application layer rather than assuming `getByName` has its own timeout parameter. |

When receiving a hostname from an external source, validate the input against business requirements before resolving it. If the hostname is used to decide connections to an internal network or sensitive resources, control **the actual IP address being connected to**, because a name can change IP over time (DNS rebinding). Do not use reverse lookup results or canonical names as proof of identity/security; TLS verification and access policies are separate steps.

## 9. Hands-on Self-Verification

1. Run `HostnameLookup.java` with `localhost`, `example.com`, and a name guaranteed not to exist in the `.invalid` domain. Record the addresses, order, and `UnknownHostException` if any. Explain which environmental factors affect the result.
2. Compare `-Djava.net.preferIPv6Addresses=system` against the default. On a machine without IPv6 or for a hostname with only one address family, explain why the result may not change.
3. Create `lab-hosts` with the mapping `192.0.2.10 api.lab.test`, then test with `-Djdk.net.hosts.file=lab-hosts`. Confirm that the test name works without registering a public DNS record.
4. Register `LabResolverProvider` using `META-INF/services`, start a new JVM, and run `demo.App`. The expected result is `192.0.2.10`. Try another hostname to observe delegation to the default resolver. When doing this experiment, **remove** `jdk.net.hosts.file`.
5. Suppose `api.lab.test` has an IPv4 address but the policy requests IPv6 only. Point out the line of code that must throw `UnknownHostException` and explain why returning IPv4 would violate the contract.

**Completion criteria:** You can clearly explain where Java gets name resolution data, the difference between forward and reverse lookups, why caching causes results to differ over time, how to replace the resolver starting in Java 18, and why there is no single fixed IP order for all environments.

## 10. Authoritative References

- [`InetAddress` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): forward/reverse resolution contract and caching.
- [`InetAddressResolverProvider` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider selection timing and JVM scope.
- [`InetAddressResolver` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html): the two lookup methods.
- [`InetAddressResolver.LookupPolicy` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html): IPv4/IPv6 bits and result ordering.
- [Networking Properties — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/doc-files/net-properties.html): IPv4/IPv6 and cache configuration.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): changes added in Java 18.
