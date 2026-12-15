# `Configuration.lookupLocalHostName()`: Reading the Local Hostname and Knowing When to Use It

> **Scope:** **Resolver SPI** chapter of Java 18 (JEP 418). This lesson explains `InetAddressResolverProvider.Configuration.lookupLocalHostName()`, a public API still supported on modern JDKs. The method reads the local hostname from system configuration and returns a `String`; it is useful when a custom resolver needs to recognize or handle the local machine name specially. The lesson also distinguishes this method from `builtinResolver()`, `InetAddress.getLocalHost()`, and loopback addresses.

## 1. What Is the Local Hostname?

A computer can involve several distinct name and address concepts:

- **Machine hostname:** the name assigned to the machine by the operating system or network configuration, e.g., `dev-box` or `dev-box.example.test`.
- **Loopback name:** the conventional name `localhost`, typically mapped to a loopback address.
- **Local IP address:** an IPv4/IPv6 address assigned to one or more network interfaces.
- **Loopback address:** the network stack's internal address, usually `127.0.0.1` or `::1`.

These values are related but not synonymous. A machine's hostname may be a short name, a fully qualified name, or a custom-configured name; it is not an IP address.

JEP 418 adds the Internet-Address Resolution SPI so `InetAddress` can use a custom resolver. When the JDK calls `InetAddressResolverProvider.get(Configuration)`, the provider receives a configuration object with two methods:

~~~java
InetAddressResolver builtinResolver();
String lookupLocalHostName();
~~~

- `builtinResolver()` returns the JDK's built-in resolver.
- `lookupLocalHostName()` reads the local hostname from system configuration and returns a `String`.

This lesson focuses on the second method. It supplies the **local machine name**; it does not supply a list of IP addresses, does not return an `InetAddress`, and does not perform a forward lookup for that name itself.

## 2. Contract of lookupLocalHostName()

Signature:

~~~java
String lookupLocalHostName();
~~~

The Javadoc describes the method as reading the localhost name from system configuration. The method takes no parameters and declares no checked exceptions.

| Property | Meaning |
|---|---|
| Return type | `String` local hostname. |
| Source | System/platform configuration. |
| Performs IP lookup? | No. The method only returns a name. |
| Returns a resolver? | No. The resolver is obtained via `builtinResolver()`. |
| Where used? | Inside the provider, typically when implementing `get(Configuration)`. |
| Version | Available since Java 18, continues in modern JDKs. |

Do not assume the returned value is always a dotted FQDN, always `localhost`, or always identical to the reverse DNS name of an address. The API only promises to return the local hostname per system configuration. Naming depends on the runtime environment.

Example:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    String localHostName = configuration.lookupLocalHostName();

    // Can use localHostName to recognize the local machine name
    // in the application's resolution policy.
    ...
}
~~~

If a custom resolver has no need to handle the local hostname specially, you do not need to call this method. You can simply use `configuration.builtinResolver()` to delegate lookups.

## 3. Distinguishing Three Commonly Confused APIs

### 3.1. lookupLocalHostName(): Obtaining the Machine Name

~~~java
String localName = configuration.lookupLocalHostName();
~~~

The result is a hostname string from system configuration. For example, the value might be `build-agent-07`. From that string, the resolver can decide which data source or special mapping to use.

### 3.2. InetAddress.getLocalHost(): Obtaining the Local Machine's Address

~~~java
InetAddress localAddress = InetAddress.getLocalHost();
System.out.println(localAddress.getHostAddress());
~~~

This is a high-level API that returns an `InetAddress` representing the local machine. Obtaining the address involves name resolution; if the local hostname cannot resolve to an address, the call may throw `UnknownHostException`.

It is not a replacement for `lookupLocalHostName()`: one returns a name, while the other returns an address object.

### 3.3. InetAddress.getLoopbackAddress(): Obtaining the Loopback Address

~~~java
InetAddress loopback = InetAddress.getLoopbackAddress();
System.out.println(loopback.getHostAddress());
~~~

This method returns the loopback address, not a LAN address or an address reachable from other machines. It does not read the operating system's hostname.

Comparison table:

| API | Result | When to Use |
|---|---|---|
| `Configuration.lookupLocalHostName()` | `String` hostname | Need the local machine name from system configuration. |
| `InetAddress.getLocalHost()` | `InetAddress` | Need a resolved address for the local machine. |
| `InetAddress.getLoopbackAddress()` | Loopback `InetAddress` | Need the loopback address for local machine-internal communication. |
| `Configuration.builtinResolver()` | `InetAddressResolver` | Need to delegate lookups to the built-in resolver. |

Do not treat `localhost`, the local hostname, and the loopback address as the same value. They may point to the same host in one setup, yet their API roles differ.

## 4. When Does a Custom Resolver Need the Local Hostname?

`lookupLocalHostName()` is useful when a custom resolver needs to know the name the platform uses to refer to the current machine itself. Common scenarios:

1. **Application-configured local mapping:** the resolver has a private address catalog and needs to bind the local hostname to addresses managed by the application.
2. **Local hostname policy:** the local name is handled by a different data source or rule than external hostnames.
3. **Environment testing:** a test wants to recognize the current hostname without hardcoding the runner's machine name.
4. **Service discovery integration:** the resolver needs to flag the local node in a node catalog, then use addresses from the application's inventory or registry.

For example, an application has a data table:

~~~text
system hostname: build-agent-07
application-managed addresses:
  IPv4: 192.0.2.70
  IPv6: 2001:db8::70
~~~

The resolver can use the hostname read from the system to look up the corresponding record in the application's configuration table.

**This method does not find the machine's IP address on its own.** If the resolver needs to return an IP, it must still obtain the address from an appropriate source or delegate to the built-in resolver. Never fabricate an arbitrary address solely because the hostname is known.

If the application has no special rule for the local hostname, let the built-in resolver handle that name like any other hostname.

## 5. Reading the Hostname Once in get(Configuration)

The provider receives configuration when the JDK installs the JVM-wide resolver. The standard practice is to read the hostname inside `get(Configuration)`, then store the string in an immutable variable used by the resolver:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    Objects.requireNonNull(configuration, "configuration");

    String localHostName = configuration.lookupLocalHostName();
    InetAddressResolver builtin = configuration.builtinResolver();

    return new LocalAwareResolver(localHostName, builtin);
}
~~~

Benefits:

- The resolver already has the local name ready when handling lookups.
- No need to re-query configuration on every lookup.
- Does not depend on a hostname hardcoded in source.
- Easy to unit-test by passing a hostname value into the resolver's constructor.

Keep provider initialization simple. Do not call name resolution APIs such as `InetAddress.getByName()` or `InetAddress.getLocalHost()` during constructor/provider initialization just to find the hostname; `Configuration` already provides a dedicated method for this information. Complex initialization can increase the risk of class-loading cycles or deadlocks while the JDK is installing the resolver.

### Handling Empty or Unusable Hostnames

The Javadoc describes the return value as the local hostname, but does not mandate rules allowing an application to assume a fixed format. If the resolver has a special branch for the local name, validate the value before using it:

~~~java
boolean hasLocalHostName =
        localHostName != null && !localHostName.isBlank();
~~~

If no suitable value is available to identify the local name, skip the special branch and delegate to the built-in resolver. Do not assign a fake hostname to the machine.

## 6. Java 18+ Example: A Resolver Aware of the Local Hostname

The example below illustrates a resolver with custom mappings for the OS-provided hostname. The addresses `192.0.2.70` and `2001:db8::70` belong to documentation ranges and serve purely as illustrative data; replace them with addresses from your application's actual inventory or configuration.

The provider obtains the local hostname via `lookupLocalHostName()` and the built-in resolver via `builtinResolver()`:

~~~java
package demo.resolver;

import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class LocalHostAwareProvider
        extends InetAddressResolverProvider {

    private static final byte[] LOCAL_IPV4 = {
            (byte) 192, 0, 2, 70
    };

    private static final byte[] LOCAL_IPV6 = {
            0x20, 0x01, 0x0d, (byte) 0xb8,
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x70
    };

    public LocalHostAwareProvider() {
    }

    @Override
    public String name() {
        return "local-host-aware-demo";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");

        // Read local hostname from system configuration.
        String localHostName = configuration.lookupLocalHostName();

        // Keep built-in resolver to handle remaining names/addresses.
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {
                Objects.requireNonNull(host, "host");
                Objects.requireNonNull(policy, "policy");

                // Missing local name or non-matching hostname:
                // delegate directly to the built-in resolver.
                if (localHostName == null
                        || localHostName.isBlank()
                        || !localHostName.equalsIgnoreCase(host)) {
                    return builtin.lookupByName(host, policy);
                }

                int flags = policy.characteristics();
                boolean wantsIpv4 =
                        (flags & LookupPolicy.IPV4) != 0;
                boolean wantsIpv6 =
                        (flags & LookupPolicy.IPV6) != 0;
                boolean ipv4First =
                        (flags & LookupPolicy.IPV4_FIRST) != 0;
                boolean ipv6First =
                        (flags & LookupPolicy.IPV6_FIRST) != 0;

                List<InetAddress> ipv4 = new ArrayList<>();
                List<InetAddress> ipv6 = new ArrayList<>();

                if (wantsIpv4) {
                    ipv4.add(InetAddress.getByAddress(
                            localHostName, LOCAL_IPV4));
                }
                if (wantsIpv6) {
                    ipv6.add(InetAddress.getByAddress(
                            localHostName, LOCAL_IPV6));
                }

                List<InetAddress> result = new ArrayList<>();

                if (ipv4First) {
                    result.addAll(ipv4);
                    result.addAll(ipv6);
                } else if (ipv6First) {
                    result.addAll(ipv6);
                    result.addAll(ipv4);
                } else {
                    // Default source order for demo data: IPv4 then IPv6.
                    result.addAll(ipv4);
                    result.addAll(ipv6);
                }

                if (result.isEmpty()) {
                    throw new UnknownHostException(
                            "No address for local hostname: " + host);
                }

                return result.stream();
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                Objects.requireNonNull(addr, "addr");

                if (addr.length != 4 && addr.length != 16) {
                    throw new IllegalArgumentException(
                            "IP address must contain 4 or 16 bytes");
                }

                if (localHostName != null
                        && Arrays.equals(addr, LOCAL_IPV4)) {
                    return localHostName;
                }
                if (localHostName != null
                        && Arrays.equals(addr, LOCAL_IPV6)) {
                    return localHostName;
                }

                return builtin.lookupByAddress(addr);
            }
        };
    }
}
~~~

Points to observe:

- `lookupLocalHostName()` is called inside `get(Configuration)`, not per lookup.
- The resolver uses this name to recognize the local hostname.
- When the hostname matches, the resolver uses its custom data and still filters per `LookupPolicy`.
- For other hostnames, the resolver forwards the hostname and policy unchanged to the built-in resolver.
- Reverse lookups for the two demo addresses return the local hostname.
- Addresses outside the custom data are delegated to the built-in resolver.
- `InetAddress.getByAddress(host, bytes)` constructs objects from known bytes; it does not perform a DNS lookup.

The example only illustrates how to connect the system hostname with application data. The two documentation addresses are not real addresses of the running machine. In a production deployment, replace them with system-managed addresses and verify they genuinely belong to the local hostname.

## 7. Contrast with Calling getLocalHost() Inside the Provider

`InetAddress.getLocalHost()` is a high-level API for obtaining the local machine's address. It does not merely return a hostname string. To produce an `InetAddress`, the JVM must determine the machine's name and resolve that name into an address.

During custom resolver initialization, calling additional `InetAddress` resolution APIs can trigger the JVM-wide resolver mechanism while the resolver is still being installed. This is a sensitive initialization window. A provider should use the information supplied directly by `Configuration` when it only needs the local hostname.

Usage contrast:

~~~java
// Obtain machine name from JDK-supplied configuration:
String hostName = configuration.lookupLocalHostName();

// Obtain built-in resolver to perform lookups:
InetAddressResolver builtin = configuration.builtinResolver();

// Do not use high-level resolution APIs to look up the name while installing the provider:
InetAddress local = InetAddress.getLocalHost();
~~~

If you need the real local address, design an appropriate data source and resolution flow; do not mistake `lookupLocalHostName()` for having returned that address. Inside the resolver, when fallback is needed for unmanaged hostnames or addresses, call `builtinResolver()` directly instead of looping back through `InetAddress.getByName()` or `getCanonicalHostName()`.

## 8. Limitations and Operational Notes

| Consideration | How to Handle |
|---|---|
| Local hostname may not be an FQDN | Do not append a domain or assume a dot is present. |
| `localhost` is not necessarily the system hostname | Compare against the value read from configuration; handle aliases separately if needed. |
| A hostname is not an IP address | Need a mapping source or resolver to obtain IPs. |
| A machine can have multiple addresses/interfaces | Use a reliable inventory or configuration to supply the IP list. |
| Hostname can vary across environments | Read from Configuration when creating the resolver; test per environment. |
| Reverse DNS may not return the same hostname | Do not treat reverse lookup as identity verification. |
| Local hostname does not prove host trustworthiness | Still authenticate connections using proper security mechanisms. |
| Provider is initialized JVM-wide | Do not assume changing the hostname mid-process updates the running resolver. |

In particular, the local name read from system configuration is merely an identifier. It is not cryptographic proof of machine identity, does not confirm which IP address the process is using, and does not replace TLS certificate verification.

## 9. Verification Checklist

| Test Case | What to Verify |
|---|---|
| Configuration returns a valid local hostname | Provider preserves the exact value for the resolver to use. |
| Queried hostname matches local name | Local handling branch is selected. |
| Hostname differs from local name | Calls the built-in resolver with policy unchanged. |
| Local name is null or blank | Does not enter the special local branch; falls back per design. |
| IPv4-only policy | Returns only local IPv4 addresses. |
| IPv6-only policy | Returns only local IPv6 addresses. |
| Policy has FIRST | Address group ordering obeys the flag. |
| Reverse lookup of local address | Returns local hostname per mapping. |
| Reverse lookup of out-of-scope address | Delegates to the built-in resolver. |
| `InetAddress.getLocalHost()` | Separately tests resolving the local hostname to an address. |
| Fresh JVM | Re-test after changing provider or hostname configuration. |

When unit testing, separate the resolver logic into a class accepting `localHostName` and `builtinResolver` via its constructor. That allows testing with fixed hostnames without depending on the test runner machine's hostname. Provider integration tests should run in a fresh JVM because the resolver is installed process-wide.

## 10. Self-Assessment Questions

1. Does `lookupLocalHostName()` return a hostname or an IP address?
2. How does `lookupLocalHostName()` differ from `builtinResolver()`?
3. Why cannot `localhost` be used as a substitute for every local hostname?
4. When should a custom resolver read the local hostname from Configuration?
5. If you know the local hostname but not its IP, where must the resolver obtain the address?
6. Why is `InetAddress.getLocalHost()` not a replacement for `lookupLocalHostName()`?
7. Why should you not call high-level resolution APIs while the provider is being initialized?
8. Is a local hostname sufficient to prove a server's identity during a TLS connection?

**Takeaway:** `Configuration.lookupLocalHostName()` reads the local hostname from system configuration and returns a `String`. Use it when a custom resolver needs to recognize or handle the local machine name specially. The method does not return an IP, does not replace `builtinResolver()`, and is not equivalent to `InetAddress.getLocalHost()`. If addresses are needed, the resolver must use application data or delegate lookups appropriately; always avoid calling back into `InetAddress` resolution APIs while installing the resolver.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolverProvider.Configuration` – `lookupLocalHostName()` and `builtinResolver()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html).
- [Java SE 26: `InetAddressResolverProvider` – JVM-wide resolver initialization](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 26: `InetAddress` – `getLocalHost()` and local address APIs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html).
