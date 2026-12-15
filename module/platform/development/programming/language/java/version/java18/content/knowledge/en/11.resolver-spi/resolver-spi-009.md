# `Configuration.builtinResolver()`: Delegating to the Built-in Resolver Without Re-entering InetAddress

> **Scope:** **Resolver SPI** chapter of Java 18 (JEP 418). This lesson explains how to use `InetAddressResolverProvider.Configuration.builtinResolver()` on modern JDKs so a custom resolver can delegate hostnames and IP addresses outside its managed scope to the JDK's built-in resolver. The focus is on avoiding re-entrant loops back into `InetAddress`, handling both forward/reverse lookups, and preserving the API error contract. Only supported public Resolver SPI APIs are used.

## 1. Why Do We Need the Built-in Resolver?

An application may only want to intercept part of name resolution:

- Internal hostnames are mapped from the application's configuration or service discovery.
- External hostnames still need to use the OS/JDK default resolution mechanism.
- Reverse lookups for certain internal addresses need custom names, while other addresses use the built-in resolver.

JEP 418 provides the Internet-Address Resolution SPI to customize how `InetAddress` resolves names. When writing a provider, the `get(Configuration)` method receives a `Configuration` object. Its `builtinResolver()` method returns the built-in resolver supplied by the JDK.

Relationship:

~~~text
Application
  │
  │ InetAddress.getAllByName(host)
  ▼
Custom InetAddressResolver
  │
  ├── Host/IP managed by the application
  │       └── Return results from custom data
  │
  └── Out-of-scope Host/IP
          └── builtinResolver.lookupByName / lookupByAddress
                    │
                    ▼
             JDK built-in resolver
~~~

Key point: both the custom resolver and the built-in resolver implement `InetAddressResolver`. The custom resolver can hold a reference to the built-in resolver and call its SPI methods directly. Consequently, unmanaged lookups continue working via the default mechanism.

## 2. Obtaining the Built-in Resolver Properly in get(Configuration)

Provider signature:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    InetAddressResolver builtin = configuration.builtinResolver();

    return new InetAddressResolver() {
        // lookupByName and lookupByAddress
    };
}
~~~

`configuration.builtinResolver()` returns the built-in `InetAddressResolver`. Capture this reference when creating the custom resolver and close over it in the returned implementation.

This approach has three benefits:

1. **Right-layer delegation:** calls the built-in resolver's SPI directly instead of looping through the high-level `InetAddress` API.
2. **Preserves platform behavior:** hostnames/addresses not managed by the custom resolver are still handled by the built-in mechanism.
3. **Avoids recursion:** does not re-trigger the JVM-wide resolver that the custom provider just registered.

There is no need to create another `ServiceLoader` to locate the built-in resolver. `Configuration` already provides the exact resolver the JDK intends custom providers to build upon.

## 3. Why Calling Back into InetAddress Can Create a Loop?

When a custom provider is active, high-level APIs like `InetAddress.getByName(host)` and `InetAddress.getAllByName(host)` go through `InetAddress`'s resolution mechanism. That mechanism, in turn, invokes the custom resolver.

If inside `lookupByName` itself we call `InetAddress.getAllByName(host)` as a fallback, the flow can become:

~~~text
InetAddress.getAllByName("external.example")
          │
          ▼
CustomResolver.lookupByName(...)
          │
          │ calls back into InetAddress.getAllByName(...)
          ▼
InetAddress.getAllByName("external.example")
          │
          ▼
CustomResolver.lookupByName(...)
          │
          └── repeats ...
~~~

The result is unbounded recursion, which can cause a stack overflow or hang the resolution process.

For reverse lookups, a similar bug can appear when calling `InetAddress.getByAddress(addr).getCanonicalHostName()` from inside `lookupByAddress`. The `getByAddress` factory constructs an address object from bytes, yet `getCanonicalHostName()` can trigger reverse name lookup and loop back into the active resolver.

**Rule:** inside a custom resolver, fall back directly through the `builtin` reference:

~~~java
return builtin.lookupByName(host, policy);
~~~

or:

~~~java
return builtin.lookupByAddress(addr);
~~~

Do not loop back through `InetAddress` to perform the same kind of lookup.

## 4. Delegating Forward Lookups

`lookupByName(host, policy)` receives a hostname and a policy. The custom resolver should clearly define the scope of names it owns:

~~~java
@Override
public Stream<InetAddress> lookupByName(
        String host, LookupPolicy policy)
        throws UnknownHostException {

    Objects.requireNonNull(host, "host");
    Objects.requireNonNull(policy, "policy");

    if (isManagedHost(host)) {
        return lookupManagedHost(host, policy);
    }

    return builtin.lookupByName(host, policy);
}
~~~

In this example:

- `isManagedHost(host)` decides whether the hostname falls under the application's managed zone.
- `lookupManagedHost(host, policy)` resolves from custom data and must obey `LookupPolicy`.
- Out-of-scope names pass `host` and `policy` unchanged to the built-in resolver.

Do not drop the policy when falling back. If the caller requests IPv6 only, the built-in resolver must receive that exact policy to filter results per contract.

### Do Not Swallow UnknownHostException

If the built-in resolver does not find the hostname, it throws `UnknownHostException`. Normally, let that exception propagate to the caller:

~~~java
return builtin.lookupByName(host, policy);
~~~

Do not catch `UnknownHostException` and return `Stream.empty()`, `null`, or a fake address. That turns a not-found error into a contract-violating result.

Only perform additional fallback if the application has a well-defined secondary data source. In that case, specify source ordering, retry conditions, and how to preserve the underlying cause of errors.

## 5. Delegating Reverse Lookups

`lookupByAddress(byte[])` takes an IP address byte array and returns a hostname:

~~~java
@Override
public String lookupByAddress(byte[] addr)
        throws UnknownHostException {

    Objects.requireNonNull(addr, "addr");

    if (addr.length != 4 && addr.length != 16) {
        throw new IllegalArgumentException(
                "IP address must contain 4 or 16 bytes");
    }

    if (isManagedAddress(addr)) {
        return lookupManagedAddress(addr);
    }

    return builtin.lookupByAddress(addr);
}
~~~

Logical sequence:

1. Check `null`.
2. Check 4-byte (IPv4) or 16-byte (IPv6) length.
3. Check whether the address falls within custom scope.
4. If within custom scope, return the corresponding name.
5. Otherwise, call `builtin.lookupByAddress(addr)`.

Do not call `InetAddress.getByAddress(addr).getCanonicalHostName()` in place of step 5. `getCanonicalHostName()` can re-enter the JVM-wide reverse lookup mechanism and cause recursion just like forward lookup.

If the built-in resolver finds no name, let `UnknownHostException` propagate to the caller. Invalid-length addresses remain `IllegalArgumentException`; do not turn structural input errors into not-found errors.

## 6. Complete Example: Custom Hostname with Fallback for Everything Else

The following example manages the hostname `service.lab.invalid` with IPv4 address `203.0.113.9` (documentation range). All other hostnames and addresses are delegated to the built-in resolver.

### 6.1. Provider

~~~java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Stream;

public final class DelegatingResolverProvider
        extends InetAddressResolverProvider {

    private static final String CUSTOM_HOST = "service.lab.invalid";
    private static final byte[] CUSTOM_IP = {
            (byte) 203, 0, 113, 9
    };

    public DelegatingResolverProvider() {
    }

    @Override
    public String name() {
        return "delegating-lab-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");

        // Obtain the built-in resolver once when creating the custom resolver.
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {
                Objects.requireNonNull(host, "host");
                Objects.requireNonNull(policy, "policy");

                if (!CUSTOM_HOST.equalsIgnoreCase(host)) {
                    // Direct fallback without calling InetAddress.getAllByName.
                    return builtin.lookupByName(host, policy);
                }

                int flags = policy.characteristics();

                // Custom host only has IPv4.
                if ((flags & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(
                            CUSTOM_HOST + " has no address for this policy");
                }

                // Construct InetAddress from bytes without triggering DNS lookup.
                return Stream.of(
                        InetAddress.getByAddress(CUSTOM_HOST, CUSTOM_IP));
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                Objects.requireNonNull(addr, "addr");

                if (addr.length != 4 && addr.length != 16) {
                    throw new IllegalArgumentException(
                            "IP address must contain 4 or 16 bytes");
                }

                if (Arrays.equals(addr, CUSTOM_IP)) {
                    return CUSTOM_HOST;
                }

                // Direct fallback without calling getCanonicalHostName.
                return builtin.lookupByAddress(addr);
            }
        };
    }
}
~~~

Points to observe:

- `builtin` is retrieved from `Configuration` inside `get(...)`, then captured by the anonymous resolver.
- The custom hostname is handled separately.
- Other hostnames pass the policy unchanged to the built-in resolver.
- Reverse lookup of the custom IP returns the custom hostname.
- Reverse lookup of other IPs is delegated.
- There are no reverse calls to `InetAddress.getByName`, `getAllByName`, or `getCanonicalHostName` in the fallback methods.

### 6.2. Registering the Provider with JPMS

File `module-info.java`:

~~~java
module demo.resolver {
    provides java.net.spi.InetAddressResolverProvider
            with demo.resolver.DelegatingResolverProvider;
}
~~~

Application using standard APIs:

~~~java
import java.net.InetAddress;

public class Demo {
    public static void main(String[] args) throws Exception {
        InetAddress custom =
                InetAddress.getByName("service.lab.invalid");
        System.out.println(custom.getHostAddress());

        InetAddress external =
                InetAddress.getByName("example.com");
        System.out.println(external.getHostAddress());
    }
}
~~~

The hostname `service.lab.invalid` is handled by the custom resolver. `example.com` is forwarded to the built-in resolver; exact results depend on the runtime environment's DNS and network.

When running with a classpath application, the provider module must be resolved, for example:

~~~shell
java --module-path mods --add-modules demo.resolver -cp out Demo
~~~

You can use the `META-INF/services/java.net.spi.InetAddressResolverProvider` service descriptor when deploying the provider on the classpath instead of a module descriptor.

## 7. lookupLocalHostName Is Not a Fallback Resolver

`Configuration` also provides `lookupLocalHostName()`. This method returns the local hostname per system configuration; it is useful when a custom resolver needs to recognize the local machine's name.

Do not confuse the two methods:

| Method | Return Value | Purpose |
|---|---|---|
| `builtinResolver()` | `InetAddressResolver` | Delegating forward/reverse lookups. |
| `lookupLocalHostName()` | `String` hostname | Obtaining the local hostname per system configuration. |

`lookupLocalHostName()` does not return a resolver and does not replace `builtinResolver()`. Nor should you assume this local name is an IP address or proof of host identity authentication.

## 8. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Calling `InetAddress.getAllByName(host)` inside `lookupByName` | Can loop back into the custom resolver and recurse. | Call `builtin.lookupByName(host, policy)`. |
| Calling `getCanonicalHostName()` inside `lookupByAddress` | Can trigger reverse lookup back into the custom resolver. | Call `builtin.lookupByAddress(addr)`. |
| Dropping policy during fallback | Built-in resolver does not receive the requested IPv4/IPv6 and ordering rules. | Pass `policy` unchanged. |
| Returning `Stream.empty()` when builtin finds nothing | Masks `UnknownHostException`. | Let the exception propagate to the caller. |
| Catching `UnknownHostException` and returning a fake hostname | Caller receives incorrect results. | Preserve the error or attach cause when intentionally mapping errors. |
| Using `builtinResolver()` as a second provider | Confuses the service-loading layer with the resolver layer. | Use the returned `InetAddressResolver` object directly. |
| Obtaining the built-in resolver by creating another `ServiceLoader` | Not guaranteed to yield the JDK's built-in resolver. | Use `Configuration.builtinResolver()`. |
| Skipping null/length checks before fallback | Input errors may be handled differently from the custom contract. | Validate inputs per the method's contract. |

## 9. Verification Checklist

| Test Case | Expected Result |
|---|---|
| Custom hostname | Returns addresses from custom data. |
| Out-of-scope hostname | Calls `builtin.lookupByName(host, policy)`. |
| Custom hostname, yet policy disallows IPv4 | `UnknownHostException`. |
| Custom IP reverse lookup | Returns custom hostname. |
| Out-of-scope IP | Calls `builtin.lookupByAddress(addr)`. |
| Reverse lookup array is `null` | `NullPointerException`. |
| Reverse lookup array is not 4/16 bytes | `IllegalArgumentException`. |
| Builtin finds no hostname/IP | Propagates `UnknownHostException` to caller. |
| Forward fallback | Does not call `InetAddress.getAllByName`. |
| Reverse fallback | Does not call `getCanonicalHostName`. |
| Runtime | Test the provider in a fresh JVM after changing service registration. |

## 10. Self-Assessment Questions

1. What type of object does `Configuration.builtinResolver()` return?
2. Why can calling `InetAddress.getAllByName(host)` from inside `lookupByName` recurse?
3. What is the proper fallback for reverse lookups?
4. Why must `LookupPolicy` be passed unchanged when delegating forward lookups?
5. How does `lookupLocalHostName()` differ from `builtinResolver()`?
6. When the built-in resolver throws `UnknownHostException`, should a custom resolver turn it into `Stream.empty()`? Why?
7. If a custom resolver manages only one hostname, how do you preserve default resolution behavior for everything else?

**Takeaway:** Retrieve the built-in resolver via `configuration.builtinResolver()` inside `get(Configuration)`, hold that reference in the custom resolver, and call `builtin.lookupByName(host, policy)` or `builtin.lookupByAddress(addr)` directly for out-of-scope queries. Never call back into `InetAddress` APIs for fallback, as doing so can route back into the custom resolver and cause recursion. Preserve the policy and exceptions from the built-in resolver.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolverProvider.Configuration` – `builtinResolver()` and `lookupLocalHostName()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html).
- [Java SE 26: `InetAddressResolver` – `lookupByName` and `lookupByAddress`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 26: `InetAddressResolverProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
