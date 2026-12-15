# `lookupByName(host, policy)`: Returning an Address `Stream` and Reporting `UnknownHostException`

> **Scope:** This lesson belongs to the **Resolver SPI** chapter of Java 18 (JEP 418). The `java.net.spi.InetAddressResolver` API remains useful on modern JDKs for applications to customize how hostnames are resolved into IPs. The focus is on the **forward lookup** contract of `lookupByName(String, LookupPolicy)`, how to filter/order addresses, and how to report errors accurately. Examples use only APIs available since JDK 18, avoiding internal or deprecated mechanisms.

## 1. Where Does `lookupByName` Fit in Name Resolution?

When application code calls `InetAddress.getByName("api.example.com")` or `InetAddress.getAllByName("api.example.com")`, the JDK may use the JVM-level resolver to find matching IP addresses. JEP 418 extends `InetAddress` with a service-provider interface (SPI), allowing you to register an `InetAddressResolverProvider` to supply a custom `InetAddressResolver` implementation.

In the `java.net.spi.InetAddressResolver` interface, the forward resolution method has the signature:

~~~java
Stream<InetAddress> lookupByName(
        String host,
        InetAddressResolver.LookupPolicy lookupPolicy)
        throws UnknownHostException;
~~~

Example scenario: a staging system needs to map the hostname `api.lab.invalid` to a test IP address controlled by the application. The resolver can return IPv4/IPv6 records from internal data, but must strictly adhere to the contract `InetAddress` expects.

~~~text
Application code
    │ InetAddress.getAllByName("api.lab.invalid")
    ▼
InetAddress (JDK cache and resolution mechanism)
    │
    ▼
InetAddressResolver.lookupByName(host, policy)
    │
    ├── Matching IPs exist → Stream<InetAddress> per policy
    └── No matching IPs → UnknownHostException
~~~

**Distinction:** `lookupByName` is an SPI method, not a public method on `InetAddress` for everyday application calls. To have `InetAddress` use a custom resolver, you must register an appropriate provider. This lesson demonstrates the resolver contract directly for ease of testing; registering a provider is a separate integration step.

## 2. Input and Output Contract

| Part | API Requirement | Safe Implementation |
|---|---|---|
| `host` | Hostname to look up; must not be `null`. | Check `Objects.requireNonNull(host)`; use consistent hostname matching rules. |
| `lookupPolicy` | IP family and result ordering policy; must not be `null`. | Read `lookupPolicy.characteristics()`, then apply the relevant flag bits. |
| Result | `Stream<InetAddress>` containing IPs for the hostname belonging to the requested families, in the appropriate order. | Return a stream of valid `InetAddress` instances; avoid `null` elements, wrong IP families, or wrong ordering. |
| No addresses | Throw `UnknownHostException`. | Check the filtered result; if no matching IP exists, throw the exception. |
| `null` arguments | Throw `NullPointerException` if either argument is `null`. | Validate both arguments early, before performing lookups or opening resources. |

### `host` Is a Hostname, Not an IP String

The Javadoc requires `host` to be a hostname such as `"www.example.com"`, not the textual representation of an IP address. The API **does not validate the passed name itself**; if it receives a string like `"192.0.2.10"`, the resolver might not find a mapping and throw `UnknownHostException`. This differs from `InetAddress.getByName("192.0.2.10")`: the high-level API recognizes IP literals and handles them without going through SPI name resolution.

Another common point of confusion: `InetAddress.getByName(null)` has its own contract and may return the loopback address; whereas calling `InetAddressResolver.lookupByName(null, policy)` **directly** violates the SPI contract and must throw `NullPointerException`.

### Why Return a `Stream` Yet Still Validate the Result?

`Stream<InetAddress>` represents an ordered sequence of IP addresses that is consumed once, such as when a hostname has both A (IPv4) and AAAA (IPv6) records. A resolver can collect the addresses into a list and return `list.stream()`. This is an easy way to guarantee error conditions and ordering.

**Do not use `Stream.empty()` as a "hostname not found" signal.** The method contract specifies throwing `UnknownHostException` when no IP is found. Returning an empty stream can cause errors to surface later in the caller layer, losing cause information. Likewise, do not return `null` or a stream containing `null` elements.

Determine errors **before returning the stream** rather than designing a lazy pipeline that waits until consumption to detect failures. `UnknownHostException` is a checked exception; handling it lazily inside stream operations easily leads to wrapping the error in an unchecked exception that is hard to trace.

## 3. Understanding and Applying `LookupPolicy`

`InetAddressResolver.LookupPolicy` describes which IP families to query and the ordering preference. Call `characteristics()` to retrieve the bitmask flags.

| Flag | Meaning |
|---|---|
| `LookupPolicy.IPV4` | Request IPv4 addresses. |
| `LookupPolicy.IPV6` | Request IPv6 addresses. |
| `LookupPolicy.IPV4_FIRST` | When returning both IP families, place IPv4 before IPv6. |
| `LookupPolicy.IPV6_FIRST` | When returning both IP families, place IPv6 before IPv4. |

Example:

~~~java
import java.net.spi.InetAddressResolver.LookupPolicy;

// IPv4 only
LookupPolicy ipv4Only = LookupPolicy.of(LookupPolicy.IPV4);

// Allow both IPv4/IPv6, prefer IPv6
LookupPolicy dualStackV6First = LookupPolicy.of(
        LookupPolicy.IPV4 | LookupPolicy.IPV6 | LookupPolicy.IPV6_FIRST);
~~~

`LookupPolicy.of(int)` rejects invalid configurations with `IllegalArgumentException`:

- At least one of `IPV4` or `IPV6` must be selected.
- `IPV4_FIRST` and `IPV6_FIRST` cannot be selected simultaneously.
- Bits other than the valid flags are also rejected.

If no `_FIRST` flag is set, the policy requests "system" order; the data source or platform resolver determines the appropriate order, and you should not assume all machines prefer the same IP family. In the static-data example below, this case preserves the input record order.

Several scenarios to distinguish:

| Hostname Data | Policy | Valid Result |
|---|---|---|
| Has IPv4 and IPv6 | `IPV4` | Only `Inet4Address` instances. |
| Has IPv4 and IPv6 | `IPV6` | Only `Inet6Address` instances. |
| Has IPv4 and IPv6 | `IPV4 | IPV6 | IPV6_FIRST` | IPv6 addresses before IPv4 addresses. |
| Only IPv4 | `IPV6` | Throws `UnknownHostException` since no IP of the requested family exists. |
| Hostname does not exist | Any valid policy | Throws `UnknownHostException`. |

**Do not infer IP family from string characters** (colons `:` or dots `.`), since resolver data should already be `InetAddress` objects. Use `instanceof Inet4Address` and `instanceof Inet6Address` to filter accurately.

## 4. Java 18+ Example: An Independently Testable Resolver

The snippet below creates a resolver with two simulated hostnames:

- `dual.lab.invalid` has IPv4 `192.0.2.10` and IPv6 `2001:db8::10`.
- `v4only.lab.invalid` has only IPv4 `192.0.2.20`.

The addresses belong to ranges reserved for documentation. The program performs no external DNS queries: `InetAddress.getByAddress(host, byte[])` **creates an address object from known bytes**, without verifying via lookup. This makes contract testing deterministic.

Save as `ResolverLookupExample.java`:

~~~java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class ResolverLookupExample {
    private static final String DUAL_HOST = "dual.lab.invalid";
    private static final String V4_HOST = "v4only.lab.invalid";

    private static InetAddress address(String host, byte[] raw) {
        try {
            // Does not call DNS: only creates InetAddress from bytes.
            return InetAddress.getByAddress(host, raw);
        } catch (UnknownHostException e) {
            throw new AssertionError("Invalid test IP bytes", e);
        }
    }

    private static final InetAddress DUAL_V4 = address(
            DUAL_HOST, new byte[] {(byte) 192, 0, 2, 10});

    private static final InetAddress DUAL_V6 = address(
            DUAL_HOST, new byte[] {
                    0x20, 0x01, 0x0d, (byte) 0xb8,
                    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10
            });

    private static final InetAddress ONLY_V4 = address(
            V4_HOST, new byte[] {(byte) 192, 0, 2, 20});

    static final class DemoResolver implements InetAddressResolver {
        @Override
        public Stream<InetAddress> lookupByName(
                String host, LookupPolicy policy) throws UnknownHostException {
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            // 1. Retrieve known addresses for the hostname.
            List<InetAddress> candidates;
            if (DUAL_HOST.equalsIgnoreCase(host)) {
                candidates = List.of(DUAL_V4, DUAL_V6);
            } else if (V4_HOST.equalsIgnoreCase(host)) {
                candidates = List.of(ONLY_V4);
            } else {
                throw new UnknownHostException("Unknown host: " + host);
            }

            // 2. Filter by the IP families requested by the caller.
            int flags = policy.characteristics();
            List<InetAddress> matches = new ArrayList<>();
            for (InetAddress candidate : candidates) {
                boolean allowV4 = candidate instanceof Inet4Address
                        && (flags & LookupPolicy.IPV4) != 0;
                boolean allowV6 = candidate instanceof Inet6Address
                        && (flags & LookupPolicy.IPV6) != 0;
                if (allowV4 || allowV6) {
                    matches.add(candidate);
                }
            }

            // 3. No addresses remaining after filtering is also a lookup failure.
            if (matches.isEmpty()) {
                throw new UnknownHostException(
                        "No address of requested family for " + host);
            }

            // 4. Honor IP family preference; stable sort within each family.
            if ((flags & LookupPolicy.IPV4_FIRST) != 0) {
                matches.sort(Comparator.comparingInt(
                        a -> a instanceof Inet4Address ? 0 : 1));
            } else if ((flags & LookupPolicy.IPV6_FIRST) != 0) {
                matches.sort(Comparator.comparingInt(
                        a -> a instanceof Inet6Address ? 0 : 1));
            }

            // 5. Return a non-empty stream containing the filtered addresses.
            return matches.stream();
        }

        @Override
        public String lookupByAddress(byte[] addr)
                throws UnknownHostException {
            Objects.requireNonNull(addr, "addr");
            if (addr.length != 4 && addr.length != 16) {
                throw new IllegalArgumentException("Invalid IP length");
            }
            // Example only implements forward lookup.
            throw new UnknownHostException("Reverse lookup not configured");
        }
    }

    private static void show(
            DemoResolver resolver, String host, LookupPolicy policy) {
        try (Stream<InetAddress> addresses =
                     resolver.lookupByName(host, policy)) {
            System.out.println(host + " -> "
                    + addresses.map(InetAddress::getHostAddress).toList());
        } catch (UnknownHostException e) {
            System.out.println(host + " -> UnknownHostException: "
                    + e.getMessage());
        }
    }

    public static void main(String[] args) {
        DemoResolver resolver = new DemoResolver();
        show(resolver, DUAL_HOST,
                LookupPolicy.of(LookupPolicy.IPV4));
        show(resolver, DUAL_HOST,
                LookupPolicy.of(LookupPolicy.IPV6));
        show(resolver, DUAL_HOST,
                LookupPolicy.of(LookupPolicy.IPV4 | LookupPolicy.IPV6
                        | LookupPolicy.IPV6_FIRST));
        show(resolver, V4_HOST,
                LookupPolicy.of(LookupPolicy.IPV6));
        show(resolver, "missing.lab.invalid",
                LookupPolicy.of(LookupPolicy.IPV4));
    }
}
~~~

Compile and run with JDK 18 or newer:

~~~shell
javac ResolverLookupExample.java
java ResolverLookupExample
~~~

Observations to look for in the output:

1. With `IPV4`, the dual host returns only `192.0.2.10`.
2. With `IPV6`, the dual host returns only the address starting with `2001:db8:`.
3. With `IPV6_FIRST` and both IP families requested, the IPv6 address must appear before the IPv4 address.
4. With an IPv4-only hostname when `IPV6` is requested, the program catches `UnknownHostException`.
5. With an unmapped hostname, the program also catches `UnknownHostException`.

The IPv6 textual formatting produced by `getHostAddress()` may differ from the original shortened notation; verify using address objects/bytes when strict testing is needed.

The example calls `DemoResolver.lookupByName(...)` **directly**. It demonstrates how to write and test the SPI contract, and does not automatically install the resolver into the JVM's `InetAddress`. To use it JVM-wide, place the implementation behind an `InetAddressResolverProvider` and register it via JPMS `provides ... with ...` or `ServiceLoader` service configuration.

## 5. Proper Error Handling: When to Throw `UnknownHostException`?

`UnknownHostException` is a checked exception indicating that an IP address could not be found for the hostname under the requested policy. This is normal behavior for a name resolver, and does not automatically imply DNS or the network is broken.

| Case | Handling |
|---|---|
| Name does not exist in resolver data | `throw new UnknownHostException(host)` or add relevant details. |
| Record exists, but not for the IP family requested by the policy | `UnknownHostException`; do not return the wrong IP family. |
| Entire data source fails to provide a valid IP | `UnknownHostException` with a concise reason; consider attaching a cause if there is an underlying error. |
| `host == null` or `policy == null` | `NullPointerException` per the API contract. |
| `LookupPolicy.of(...)` receives invalid flags | `IllegalArgumentException` immediately when creating the policy. |
| Matching IP found | Non-empty stream, correct IP family and ordering; no exception thrown. |

Incorrect examples:

~~~java
// Contract violation: no address, yet returns an empty stream.
return Stream.empty();

// Contract violation: ignores IPv6-only requirement.
return Stream.of(ipv4Address);

// Incorrect error reporting: turns "not found" into null.
return null;
~~~

Correct example:

~~~java
if (matchingAddresses.isEmpty()) {
    throw new UnknownHostException(
            "No address matching lookup policy for " + host);
}
return matchingAddresses.stream();
~~~

Note: infrastructure errors such as timeouts or unreachable data sources can also cause resolution to fail. The resolver should provide enough context for diagnostics while avoiding writing configuration secrets or sensitive data directly into exception messages.

## 6. Integration with Provider, Fallback, and Cache

If a custom resolver only manages a set of internal hostnames, it can **delegate remaining names** to the built-in resolver supplied by the JDK via `InetAddressResolverProvider.Configuration.builtinResolver()`:

~~~java
// Inside InetAddressResolverProvider.get(configuration) implementation:
InetAddressResolver builtin = configuration.builtinResolver();

// Inside InetAddressResolver.lookupByName(...) implementation:
if (isManagedHost(host)) {
    return customResolver.lookupByName(host, policy);
}
return builtin.lookupByName(host, policy);
~~~

This is an **illustrative snippet**, assuming `isManagedHost` and `customResolver` already exist; a complete standalone runnable example is in Section 4.

Do not call `InetAddress.getAllByName(host)` from inside `lookupByName(...)` as a fallback. When the custom provider is active, that call can route back to the current resolver, causing recursion and potentially an infinite loop.

`InetAddress`'s caching mechanism can hold successful or failed lookup results for a period of time. Consequently, modifying a custom resolver's data does not guarantee that results from `InetAddress.getByName(...)` calls will change immediately. Testing `lookupByName(...)` directly verifies the implementation's contract; testing through `InetAddress` verifies both provider integration and caching behavior. Keep these two goals separate.

Provider selection applies at the JVM level; do not assume each `getByName` call re-selects a provider. If multiple providers are present, selection order is not a reliable fallback mechanism.

## 7. Contract Testing Checklist

| Test Case | What to Verify |
|---|---|
| Both IPv4 and IPv6 present; IPv4-only policy | No `Inet6Address` in the stream. |
| Both IPv4 and IPv6 present; IPv6-only policy | No `Inet4Address` in the stream. |
| Both families; `IPV4_FIRST` | All IPv4 addresses appear before IPv6 addresses. |
| Both families; `IPV6_FIRST` | All IPv6 addresses appear before IPv4 addresses. |
| Nonexistent hostname | Throws `UnknownHostException`. |
| IPv4 only; IPv6-only requested | Throws `UnknownHostException`. |
| `host == null` | Throws `NullPointerException`. |
| `policy == null` | Throws `NullPointerException`. |
| No ordering preference policy | Does not unconditionally enforce IPv4-first or IPv6-first. |
| Integration via provider | Test in a fresh JVM to avoid providers/cache initialized from previous runs. |

You can verify ordering using `toList()` and verify types using `instanceof`. Avoid comparing literal IPv6 strings because multiple textual forms represent the same address.

## 8. Self-Assessment Questions

1. Why does `lookupByName` return `Stream<InetAddress>` instead of a single `InetAddress`?
2. A hostname has an A record but no AAAA record. With an `IPV6` policy, should it return `Stream.empty()` or throw `UnknownHostException`? Why?
3. Does `LookupPolicy.IPV6_FIRST` change the result when the caller only requests IPv4?
4. Why does using `InetAddress.getByName(...)` as a fallback inside a custom resolver risk creating a recursive loop?
5. Why might tests calling the custom resolver directly and tests calling `InetAddress.getAllByName(...)` observe different results when caching is enabled?

**Takeaway:** Implementing `lookupByName(host, policy)` properly means: **accept valid hostname arguments; resolve addresses from the data source; filter IP families; honor ordering; return a non-empty stream; or throw `UnknownHostException` when no suitable IP is found**. These conditions remain the foundation for using the Resolver SPI on modern JDKs.

## Official References

- [OpenJDK JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 25: `InetAddressResolver` — `lookupByName` contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 25: `InetAddressResolver.LookupPolicy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html).
- [Java SE 25: `InetAddressResolverProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 25: `InetAddress` — getByName/getAllByName, caching](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html).
