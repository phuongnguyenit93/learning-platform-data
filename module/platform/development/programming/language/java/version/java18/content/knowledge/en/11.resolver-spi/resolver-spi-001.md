# JEP 418 and the Three Components: `InetAddressResolver`, `InetAddressResolverProvider`, and `Configuration`

> **Scope:** Java 18 introduced the **Internet-Address Resolution SPI** (JEP 418). This remains a standard API in modern JDKs for changing how `java.net.InetAddress` resolves hostnames and IP addresses. This lesson focuses on `InetAddressResolver`, `InetAddressResolverProvider`, `InetAddressResolverProvider.Configuration`, and the contract to preserve when implementing them.

## 1. The Problem JEP 418 Solves

When an application calls `InetAddress.getByName("example.com")` or `InetAddress.getAllByName("example.com")`, the JDK must find IP addresses for the hostname (**forward lookup**). Conversely, finding a hostname from an IP address is a **reverse lookup**. The default resolver relies on the operating system configuration and naming services provided by the environment; typical applications do not need to know these details.

Some systems, however, need custom policies, such as:

- Reading internal name mappings from the application's configuration store.
- Using a test environment resolver to avoid depending on public DNS.
- Forwarding most queries to the built-in resolver, while handling an internal domain separately.
- Providing specialized name resolution while allowing existing code to continue using `InetAddress`.

**JEP 418** introduces a public extension point in `java.net.spi`. Instead of depending on internal JDK classes, an application registers a **provider** that creates a **resolver** for `InetAddress` to use.

Key point: this SPI defines how **hostname ↔ IP address** resolution works **within the JVM**; it does not create a DNS server and does not replace other parts such as TLS verification, routing, or TCP connections.

## 2. The Three Components and Their Responsibilities

| Component | Type and Location | Responsibility |
|---|---|---|
| `InetAddressResolver` | Interface `java.net.spi.InetAddressResolver` | Performs forward lookup via `lookupByName` and reverse lookup via `lookupByAddress`. |
| `InetAddressResolverProvider` | Abstract class `java.net.spi.InetAddressResolverProvider` | Acts as the service provider/factory. The JDK discovers the provider using `ServiceLoader` and calls `get(Configuration)` to obtain a resolver. |
| `InetAddressResolverProvider.Configuration` | Nested interface inside the provider | Supplies platform configuration to `get`; allows retrieving the default resolver via `builtinResolver()` and the local hostname via `lookupLocalHostName()`. |

Relationship:

~~~text
Application → InetAddress.getAllByName("service.demo.invalid")
                      │
                      ▼
             JVM-wide resolver
                      ▲
                      │ created once when initializing the resolver
    ServiceLoader → InetAddressResolverProvider.get(Configuration)
                      │
                      ├── Configuration.builtinResolver()
                      └── Configuration.lookupLocalHostName()
~~~

### `InetAddressResolver`: Performing Lookups

The contract has exactly two primary methods:

~~~java
Stream<InetAddress> lookupByName(
        String host,
        InetAddressResolver.LookupPolicy lookupPolicy)
        throws UnknownHostException;

String lookupByAddress(byte[] addr)
        throws UnknownHostException;
~~~

- **`lookupByName`:** takes a **hostname** and a lookup policy; returns a `Stream<InetAddress>` containing matching addresses. If no IP is found, it throws `UnknownHostException`. Do not assume the `host` parameter is always a valid domain name; the API does not validate names itself. String-formatted IP addresses are typically handled separately by `InetAddress` before a name lookup is needed.
- **`lookupByAddress`:** takes an IP address as bytes in **network byte order** (4 bytes for IPv4, 16 bytes for IPv6) and returns the corresponding hostname; throws `UnknownHostException` if no mapping exists. Invalid lengths must be handled per the `IllegalArgumentException` contract, while a `null` argument results in `NullPointerException`.
- **Bidirectional separation:** supporting forward lookup does not mean reverse lookup is automatically available. Implementers must decide how to handle both methods.
- **Preserving the error contract:** do not return a fake hostname when resolution fails; use `UnknownHostException` appropriately. Silently ignoring missing data easily leads to behavior that diverges from the default resolver.

### `LookupPolicy`: IP Family Filter and Ordering

`InetAddressResolver.LookupPolicy.characteristics()` returns a bitmask describing the request:

| Bitmask | Meaning |
|---|---|
| `LookupPolicy.IPV4` | Look up and return IPv4 addresses. |
| `LookupPolicy.IPV6` | Look up and return IPv6 addresses. |
| `LookupPolicy.IPV4_FIRST` | If both IP families are present, prioritize IPv4 in the result order. |
| `LookupPolicy.IPV6_FIRST` | If both IP families are present, prioritize IPv6 in the result order. |

Example of creating a valid policy in code that uses the API:

~~~java
import java.net.spi.InetAddressResolver.LookupPolicy;

LookupPolicy policy = LookupPolicy.of(
        LookupPolicy.IPV4 | LookupPolicy.IPV6 | LookupPolicy.IPV6_FIRST);
~~~

`LookupPolicy.of(...)` requires at least one of the `IPV4` or `IPV6` bits, and does not allow both `IPV4_FIRST` and `IPV6_FIRST` to be set simultaneously. If no ordering preference is selected, results follow the system order. When implementing a resolver, you must filter IP families and sort according to the policy when multiple addresses are present; do not return IPv4 when the request only allows IPv6.

### `InetAddressResolverProvider`: Selecting and Creating the Resolver

A provider is a concrete class extending `InetAddressResolverProvider`, with a **no-argument** constructor, implementing:

~~~java
public abstract InetAddressResolver get(Configuration configuration);
public abstract String name();
~~~

- `get(Configuration)` creates/returns the resolver used by `InetAddress`. Errors or exceptions during resolver creation **are propagated to the call that triggered the lookup**, and are not automatically treated as a request to fall back to the default resolver.
- `name()` provides an identifying name for the provider (the API also allows returning `null`). A clear name aids diagnostics.
- Once the JVM is fully initialized and the first eligible lookup requires a resolver, the JDK uses `ServiceLoader` to locate providers via the **system class loader**. **The first provider found** is selected; the discovery order among multiple providers is an implementation detail and should not be relied upon.
- If no provider is found, the JDK uses the built-in resolver. The selection is **JVM-wide**, not a separate resolver per lookup call.
- Lookups occurring before JVM startup completes use the built-in resolver. Avoid performing network lookups or complex initialization directly in the constructor or provider `get` method, as this can cause initialization cycles and deadlocks.

### `Configuration`: Anchor for Delegation

`Configuration` is passed directly into `get(Configuration)` by the JDK; it is not a configuration class instantiated by the application.

- `configuration.builtinResolver()` returns the JDK's built-in `InetAddressResolver`. This is the **right** way to handle names not managed by the custom resolver.
- `configuration.lookupLocalHostName()` reads the localhost name from the system configuration; useful when a resolver needs to recognize the local machine's name. This value is a **name**, not an IP address.
- Do not call `InetAddress.getByName(...)` back from within `lookupByName(...)` to "fall back": doing so can route back into the custom resolver and cause infinite recursion. Call methods on the resolver obtained from `builtinResolver()`.

## 3. Runnable Example: Mapping One Hostname and Delegating the Rest

The following example maps `service.demo.invalid` to `203.0.113.9`, an address in the range reserved for documentation; it requires no contact with a real service. All other hostnames are forwarded to the default resolver. For the managed hostname, the example only supports IPv4 and throws a clear error if the policy requests IPv6 only.

Illustrative code structure (you can create a small standalone project):

~~~text
src/
├── demo.resolver/
│   ├── module-info.java
│   └── demo/resolver/MappingResolverProvider.java
└── Demo.java
~~~

**`src/demo.resolver/module-info.java`**

~~~java
module demo.resolver {
    provides java.net.spi.InetAddressResolverProvider
            with demo.resolver.MappingResolverProvider;
}
~~~

The `provides ... with ...` clause registers the implementation via **JPMS** so `ServiceLoader` can discover it. The package containing the provider does not need to be `exports`-ed just to use the provider mechanism.

**`src/demo.resolver/demo/resolver/MappingResolverProvider.java`**

~~~java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.stream.Stream;

public final class MappingResolverProvider extends InetAddressResolverProvider {
    private static final String DEMO_HOST = "service.demo.invalid";
    private static final byte[] DEMO_IP = {(byte) 203, 0, 113, 9};

    // ServiceLoader requires a no-argument constructor.
    public MappingResolverProvider() {}

    @Override
    public String name() {
        return "demo-mapping-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {
                if (!DEMO_HOST.equalsIgnoreCase(host)) {
                    return builtin.lookupByName(host, policy);
                }

                // The demo host only has an IPv4 record.
                if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(
                            host + " does not have an IPv6 address");
                }

                // getByAddress(host, bytes) only constructs the object; no DNS lookup.
                return Stream.of(InetAddress.getByAddress(host, DEMO_IP));
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                if (Arrays.equals(addr, DEMO_IP)) {
                    return DEMO_HOST;
                }
                return builtin.lookupByAddress(addr);
            }
        };
    }
}
~~~

In this example, `DEMO_IP` is IPv4; returning a single address means there is no need to sort multiple results. For a real resolver containing both IPv4 and IPv6, implement filtering/sorting according to the full `LookupPolicy`. `null` arguments or invalid byte lengths are passed to the built-in resolver on non-matching branches, preserving API contract handling.

**`src/Demo.java`**

~~~java
import java.net.InetAddress;

public class Demo {
    public static void main(String[] args) throws Exception {
        InetAddress service = InetAddress.getByName("service.demo.invalid");
        System.out.println("Forward: " + service.getHostAddress());

        byte[] rawIp = {(byte) 203, 0, 113, 9};
        InetAddress ip = InetAddress.getByAddress(rawIp);
        System.out.println("Reverse: " + ip.getCanonicalHostName());
    }
}
~~~

Compile and run with **JDK 18 or later** (example below uses PowerShell):

~~~powershell
New-Item -ItemType Directory -Force -Path mods/demo.resolver, out | Out-Null
javac -d mods/demo.resolver src/demo.resolver/module-info.java src/demo.resolver/demo/resolver/MappingResolverProvider.java
javac -d out src/Demo.java
java --module-path mods --add-modules demo.resolver -cp out Demo
~~~

Expected output when the provider is loaded:

~~~text
Forward: 203.0.113.9
Reverse: service.demo.invalid
~~~

`--add-modules demo.resolver` ensures the module containing the provider is included in the module graph when running a classpath application. If the registration configuration is omitted or the provider module is not resolved, calls to the `.invalid` hostname will not find the example mapping. `InetAddress.getByAddress(byte[])` merely creates an IP object; the subsequent `getCanonicalHostName()` operation demonstrates reverse name resolution.

For a pure **classpath** application, you can register the provider via a `META-INF/services/java.net.spi.InetAddressResolverProvider` file containing the exact implementation class name. These are the two standard service registration mechanisms; the example uses JPMS to avoid manually copying service resource files.

## 4. Behavior to Understand Before Production Use

**Activation scope.** The provider is chosen when `InetAddress`'s name lookup mechanism initializes the JVM-wide resolver. Running code that loads a provider *after* the resolver has already been selected will not switch the active resolver. Package and register the provider before application startup, and check whether another provider exists on the class/module path.

**No ordering guarantee across providers.** Because only the first provider is chosen and the order is implementation-defined, do not register multiple providers assuming "provider A runs first, B is fallback". If you want domain-based fallback, build one resolver and call `configuration.builtinResolver()` for the remainder, as in the example.

**Caching.** `InetAddress` caches both successes and failures. Therefore, modifying a mapping inside a custom resolver does not mean every `getByName` call immediately sees the new IP. The security properties `networkaddress.cache.ttl`, `networkaddress.cache.stale.ttl`, and `networkaddress.cache.negative.ttl` control cache policy. These are **security properties**, not properties you can arbitrarily set via `-Dnetworkaddress.cache.ttl=...` or `System.setProperty(...)`.

**Stability and security.** A custom resolver affects every component in the JVM that goes through `InetAddress`. When using external data sources, enforce timeouts, define clear errors, avoid fallback loops, and do not log sensitive information. A hostname → IP mapping provided by a resolver does not by itself prove server identity; security protocols must still verify server identity using appropriate mechanisms.

**Testing.** You should test forward/reverse lookups; managed/unmanaged hostnames; IPv4/IPv6 and ordering; nonexistent names; invalid inputs; when no provider is present; and when multiple providers exist at runtime. Spawn a fresh JVM for tests that change providers or cache state, since they have process-level lifecycles.

## 5. Self-Check Questions

1. Why should you not call `InetAddress.getAllByName(host)` as a fallback directly inside `lookupByName`? What is the alternative?
2. When `LookupPolicy` only contains `IPV6`, what must a resolver do if it only has an IPv4 record for a hostname?
3. If no provider is registered, which resolver will `InetAddress` use? What happens if `get(Configuration)` throws an exception?
4. Why might adding the provider module to the module path without resolving it cause the example to have no effect?
5. How can caching cause mapping changes to be observed with a delay?

**Key takeaway:** `InetAddressResolver` performs lookups, `InetAddressResolverProvider` creates the resolver and is discovered via `ServiceLoader`, and `Configuration` provides a safe delegation point to the built-in resolver. That is the API contract that remains useful on newer JDKs for testing and controlling name resolution.

## References

- [OpenJDK JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [JDK 25: `InetAddressResolver`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [JDK 25: `InetAddressResolverProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [JDK 25: `InetAddressResolverProvider.Configuration`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html).
- [JDK 25: `InetAddressResolver.LookupPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html).
- [JDK 25: `InetAddress` and caching policy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html).
