# Filtering the Right Address Families and Preserving Requested Order in Forward Lookups

> **Scope:** **Resolver SPI** chapter of Java 18 (JEP 418). This lesson focuses on the `InetAddressResolver.lookupByName(host, policy)` contract: returning only the requested IP families, ordering IPv4/IPv6 groups per `LookupPolicy`, and preserving stable order within each group. The APIs in this lesson remain supported on modern JDKs; examples use the public `java.net.spi` API without internal classes or legacy mechanisms.

## 1. Two Independent Requirements of a Forward Lookup

A hostname can have multiple addresses, such as a dual-stack server:

~~~text
api.lab.invalid
  ├── IPv6: 2001:db8::10
  ├── IPv4: 192.0.2.10
  ├── IPv4: 192.0.2.11
  └── IPv6: 2001:db8::11
~~~

When calling `InetAddress.getAllByName("api.lab.invalid")`, an application may receive multiple results. The resolver must satisfy two aspects of `LookupPolicy`:

1. **Address family filtering:** the caller requests IPv4, IPv6, or both.
2. **Inter-family ordering:** if both families are present, the caller may request IPv4 first, IPv6 first, or system order.

These two tasks must be handled separately. The `IPV4` and `IPV6` flags determine which addresses are retained; the `IPV4_FIRST` and `IPV6_FIRST` flags determine which group goes first when the result contains both families.

~~~text
lookupByName(host, policy)
          │
          ▼
Read policy.characteristics()
          │
          ├── IPV4 / IPV6: filter address families
          │
          └── IPV4_FIRST / IPV6_FIRST: order groups
          │
          ▼
Stream<InetAddress> in requested order
~~~

Method signature in `InetAddressResolver`:

~~~java
Stream<InetAddress> lookupByName(
        String host,
        InetAddressResolver.LookupPolicy lookupPolicy)
        throws UnknownHostException;
~~~

`lookupByName` returns a `Stream<InetAddress>`. The resolver must ensure the stream contains addresses matching the hostname and policy, never returns addresses of a family excluded by the caller, and orders results as requested.

## 2. Reading the Policy Before Processing Results

The four constants of `InetAddressResolver.LookupPolicy` are:

| Constant | Value | Meaning |
|---|---:|---|
| `IPV4` | 1 | Allow returning IPv4 addresses. |
| `IPV6` | 2 | Allow returning IPv6 addresses. |
| `IPV4_FIRST` | 4 | Place the IPv4 group before IPv6. |
| `IPV6_FIRST` | 8 | Place the IPv6 group before IPv4. |

Read the bitmask using bitwise AND (`&`):

~~~java
int flags = policy.characteristics();

boolean wantsIpv4 = (flags & LookupPolicy.IPV4) != 0;
boolean wantsIpv6 = (flags & LookupPolicy.IPV6) != 0;

boolean ipv4First = (flags & LookupPolicy.IPV4_FIRST) != 0;
boolean ipv6First = (flags & LookupPolicy.IPV6_FIRST) != 0;
~~~

Create policies with `LookupPolicy.of(...)`, combining flags with OR (`|`):

~~~java
// IPv4 only
LookupPolicy ipv4Only = LookupPolicy.of(LookupPolicy.IPV4);

// IPv6 only
LookupPolicy ipv6Only = LookupPolicy.of(LookupPolicy.IPV6);

// Both, IPv4 first
LookupPolicy dualV4First = LookupPolicy.of(
        LookupPolicy.IPV4 | LookupPolicy.IPV6 | LookupPolicy.IPV4_FIRST);

// Both, IPv6 first
LookupPolicy dualV6First = LookupPolicy.of(
        LookupPolicy.IPV4 | LookupPolicy.IPV6 | LookupPolicy.IPV6_FIRST);

// Both, system order
LookupPolicy dualSystemOrder = LookupPolicy.of(
        LookupPolicy.IPV4 | LookupPolicy.IPV6);
~~~

A valid policy must set at least one address family bit and must not set both `IPV4_FIRST` and `IPV6_FIRST` simultaneously. `LookupPolicy.of(...)` throws `IllegalArgumentException` if those conditions are violated. Details on creating policies are covered in the `LookupPolicy.of()` lesson; here we focus on how the resolver enforces the policy.

## 3. Filtering the Right IP Families

Never simply check whether the list has addresses and return all of them. If the caller requests IPv6, also returning IPv4 violates the policy even if IPv4 is reachable.

Use the concrete type of each address to identify its family:

- `Inet4Address`: IPv4.
- `Inet6Address`: IPv6.

Filtering example:

~~~java
List<InetAddress> selected = new ArrayList<>();

for (InetAddress candidate : candidates) {
    if (candidate instanceof Inet4Address && wantsIpv4) {
        selected.add(candidate);
    } else if (candidate instanceof Inet6Address && wantsIpv6) {
        selected.add(candidate);
    }
}
~~~

Expected result table:

| Initial Candidate | IPv4-Only Policy | IPv6-Only Policy | Both-Families Policy |
|---|---|---|---|
| `192.0.2.10` | Keep | Drop | Keep |
| `2001:db8::10` | Drop | Keep | Keep |
| `192.0.2.11` | Keep | Drop | Keep |
| `2001:db8::11` | Drop | Keep | Keep |

**Do not infer IP family from the display string.** The `InetAddress` type already indicates whether the address is IPv4 or IPv6. Nor should you assume every object that is not an `Inet4Address` is IPv6; checking `Inet6Address` explicitly keeps branches clear and safer.

If no matching addresses remain after filtering, the resolver must throw `UnknownHostException`. Do not return `Stream.empty()` to represent no address found; that breaks the lookup error contract.

~~~java
if (selected.isEmpty()) {
    throw new UnknownHostException(
            "No address matching lookup policy for " + host);
}
~~~

## 4. Preserving Requested Order via Stable Partition

After filtering, the resolver handles ordering:

- `IPV4_FIRST`: all IPv4 addresses precede all IPv6 addresses.
- `IPV6_FIRST`: all IPv6 addresses precede all IPv4 addresses.
- No `FIRST` flag: preserve system order.

When reordering between groups, **preserve the original order within each group**. This is a stable partition: moving the IPv4 or IPv6 group as a whole without reversing addresses of the same family.

Example input:

~~~text
Data source:
IPv6-A, IPv4-A, IPv4-B, IPv6-B
~~~

Results by policy:

| Policy | Result |
|---|---|
| IPv4 only | IPv4-A, IPv4-B |
| IPv6 only | IPv6-A, IPv6-B |
| IPv4 and IPv6, `IPV4_FIRST` | IPv4-A, IPv4-B, IPv6-A, IPv6-B |
| IPv4 and IPv6, `IPV6_FIRST` | IPv6-A, IPv6-B, IPv4-A, IPv4-B |
| IPv4 and IPv6, no `FIRST` flag | IPv6-A, IPv4-A, IPv4-B, IPv6-B |

This can be implemented by building two per-family lists and concatenating them:

~~~java
List<InetAddress> ipv4 = new ArrayList<>();
List<InetAddress> ipv6 = new ArrayList<>();

for (InetAddress candidate : candidates) {
    if (candidate instanceof Inet4Address && wantsIpv4) {
        ipv4.add(candidate);
    } else if (candidate instanceof Inet6Address && wantsIpv6) {
        ipv6.add(candidate);
    }
}

List<InetAddress> ordered = new ArrayList<>();

if (ipv4First) {
    ordered.addAll(ipv4);
    ordered.addAll(ipv6);
} else if (ipv6First) {
    ordered.addAll(ipv6);
    ordered.addAll(ipv4);
} else {
    // System order: filter while preserving original source order.
    for (InetAddress candidate : candidates) {
        if ((candidate instanceof Inet4Address && wantsIpv4)
                || (candidate instanceof Inet6Address && wantsIpv6)) {
            ordered.add(candidate);
        }
    }
}
~~~

This approach preserves order within each group because the loop iterates over the source in its initial order. When no `FIRST` bit is set, the final loop also preserves the source order after filtering.

With the built-in resolver, system order is determined by the platform and system configuration. With a custom resolver backed by its own data source, clearly define the source order used as system order for that implementation. If you need to delegate unmanaged names to the built-in resolver, call `configuration.builtinResolver().lookupByName(host, policy)`; do not call `InetAddress.getAllByName(host)` back from inside the resolver, as it can route back to the currently running resolver.

## 5. Java 18+ Example: Verifiable Address Filtering and Ordering

The example below uses the simulated hostname `dual.lab.invalid` and addresses from documentation ranges. No DNS or network connection is needed. The data source intentionally places IPv6 first to highlight the difference between system/source order, IPv4-first, and IPv6-first.

Save as `AddressOrderDemo.java`:

~~~java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class AddressOrderDemo {
    private static final String HOST = "dual.lab.invalid";

    private static InetAddress address(String host, int... octets) {
        if (octets.length != 4 && octets.length != 16) {
            throw new IllegalArgumentException("IPv4 needs 4 bytes; IPv6 needs 16");
        }

        byte[] raw = new byte[octets.length];
        for (int i = 0; i < octets.length; i++) {
            if (octets[i] < 0 || octets[i] > 255) {
                throw new IllegalArgumentException("Invalid IP octet");
            }
            raw[i] = (byte) octets[i];
        }

        try {
            // Create InetAddress from bytes without performing a DNS lookup.
            return InetAddress.getByAddress(host, raw);
        } catch (UnknownHostException impossible) {
            throw new AssertionError(impossible);
        }
    }

    // Source order explicitly defined in this example: IPv6, IPv4, IPv4, IPv6.
    private static final List<InetAddress> SOURCE_ORDER = List.of(
            address(HOST, 0x20, 0x01, 0x0d, 0xb8,
                    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10),
            address(HOST, 192, 0, 2, 10),
            address(HOST, 192, 0, 2, 11),
            address(HOST, 0x20, 0x01, 0x0d, 0xb8,
                    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x11)
    );

    static Stream<InetAddress> lookupByName(
            String host, LookupPolicy policy) throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");

        if (!HOST.equalsIgnoreCase(host)) {
            throw new UnknownHostException("Unknown host: " + host);
        }

        int flags = policy.characteristics();
        boolean wantsIpv4 = (flags & LookupPolicy.IPV4) != 0;
        boolean wantsIpv6 = (flags & LookupPolicy.IPV6) != 0;
        boolean ipv4First = (flags & LookupPolicy.IPV4_FIRST) != 0;
        boolean ipv6First = (flags & LookupPolicy.IPV6_FIRST) != 0;

        List<InetAddress> ipv4 = new ArrayList<>();
        List<InetAddress> ipv6 = new ArrayList<>();

        for (InetAddress candidate : SOURCE_ORDER) {
            if (candidate instanceof Inet4Address && wantsIpv4) {
                ipv4.add(candidate);
            } else if (candidate instanceof Inet6Address && wantsIpv6) {
                ipv6.add(candidate);
            }
        }

        List<InetAddress> result = new ArrayList<>();

        if (ipv4First) {
            result.addAll(ipv4);
            result.addAll(ipv6);
        } else if (ipv6First) {
            result.addAll(ipv6);
            result.addAll(ipv4);
        } else {
            // No FIRST bit: preserve source order after filtering.
            for (InetAddress candidate : SOURCE_ORDER) {
                if ((candidate instanceof Inet4Address && wantsIpv4)
                        || (candidate instanceof Inet6Address && wantsIpv6)) {
                    result.add(candidate);
                }
            }
        }

        if (result.isEmpty()) {
            throw new UnknownHostException(
                    "No address matching policy for " + host);
        }

        // List.stream() preserves the list's encounter order.
        return List.copyOf(result).stream();
    }

    private static void show(String label, LookupPolicy policy)
            throws UnknownHostException {
        try (Stream<InetAddress> addresses = lookupByName(HOST, policy)) {
            System.out.println(label + ": "
                    + addresses.map(InetAddress::getHostAddress).toList());
        }
    }

    public static void main(String[] args) throws Exception {
        show("IPv4 only",
                LookupPolicy.of(LookupPolicy.IPV4));

        show("IPv6 only",
                LookupPolicy.of(LookupPolicy.IPV6));

        show("System/source order",
                LookupPolicy.of(LookupPolicy.IPV4 | LookupPolicy.IPV6));

        show("IPv4 first",
                LookupPolicy.of(LookupPolicy.IPV4
                        | LookupPolicy.IPV6
                        | LookupPolicy.IPV4_FIRST));

        show("IPv6 first",
                LookupPolicy.of(LookupPolicy.IPV4
                        | LookupPolicy.IPV6
                        | LookupPolicy.IPV6_FIRST));
    }
}
~~~

Compile and run with JDK 18 or later:

~~~shell
javac AddressOrderDemo.java
java AddressOrderDemo
~~~

Sample output:

~~~text
IPv4 only: [192.0.2.10, 192.0.2.11]
IPv6 only: [2001:db8:0:0:0:0:0:10, 2001:db8:0:0:0:0:0:11]
System/source order: [2001:db8:0:0:0:0:0:10, 192.0.2.10, 192.0.2.11, 2001:db8:0:0:0:0:0:11]
IPv4 first: [192.0.2.10, 192.0.2.11, 2001:db8:0:0:0:0:0:10, 2001:db8:0:0:0:0:0:11]
IPv6 first: [2001:db8:0:0:0:0:0:10, 2001:db8:0:0:0:0:0:11, 192.0.2.10, 192.0.2.11]
~~~

Points to observe:

- IPv4-only contains no IPv6 addresses.
- IPv6-only contains no IPv4 addresses.
- The two FIRST policies change the position of address **groups**, without reversing element order within a group.
- Without FIRST, the result preserves the example's source order after filtering.

This implementation directly demonstrates the `lookupByName` algorithm; for `InetAddress` in the JVM to use this resolver, package the implementation inside an `InetAddressResolverProvider` and register the service per JEP 418. The example does not alter the JVM-wide resolver itself.

## 6. Stream Contract and Handling Empty Results

After filtering and ordering, the resolver returns a stream with the established encounter order. Things to uphold:

- The stream must not be `null`.
- Do not return `null` elements.
- Do not return addresses belonging to a family disallowed by the policy.
- If no matching address is found, throw `UnknownHostException`.
- Do not consume the stream and return the already-used stream; a stream can be consumed only once.
- If a stable snapshot is needed, collect results into a separate list and return `List.copyOf(result).stream()` as in the example.

Do not use `parallelStream()` for processing and assume all consumption operations will preserve order. If parallel streams are used internally, understand encounter order semantics and use order-preserving operations. For typically small address lists, sequential processing is simpler and easier to verify.

A `null` `host` or `policy` argument throws `NullPointerException`. If the hostname does not exist or has no addresses matching the policy, throw `UnknownHostException`. Neither error should be replaced by `Stream.empty()` or `null`.

## 7. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Returning all candidates without filtering IP families | Violates IPv4-only or IPv6-only requirements. | Filter by `IPV4`/`IPV6` before returning. |
| Sorting first and forgetting to filter | Results may still contain disallowed IP families. | Determine the matching address set first. |
| Using `flags == LookupPolicy.IPV4` | Fails to detect the IPv4 bit when multiple flags are in the mask. | Use `(flags & LookupPolicy.IPV4) != 0`. |
| Always forcing IPv4 first | Breaks IPv6-first or system-order policies. | Sort groups only when the corresponding FIRST bit is set. |
| Reversing the entire list | Same-family addresses also get reordered unnecessarily. | Stable partition, preserving order within each group. |
| Assuming source order is identical across all environments | System-order results may vary by platform. | Honor system order or the actual resolver source order. |
| Returning `Stream.empty()` when no matching IP exists | Fails to report lookup error per the contract. | Throw `UnknownHostException`. |
| Calling `InetAddress.getAllByName(host)` as fallback inside the resolver | Can route back to the current resolver and cause recursion. | Use the built-in resolver from `Configuration.builtinResolver()`. |
| Consuming the stream before returning it | Caller receives a spent stream and cannot read it. | Create a new stream from a result snapshot. |

## 8. Verification Checklist

| Test Case | Expected Result to Verify |
|---|---|
| `IPV4`-only policy | All elements are `Inet4Address`. |
| `IPV6`-only policy | All elements are `Inet6Address`. |
| Both families, `IPV4_FIRST` | All IPv4 precede IPv6. |
| Both families, `IPV6_FIRST` | All IPv6 precede IPv4. |
| Both families, no FIRST | Preserves system/source order. |
| Multiple addresses of the same family | Preserves source order within the group. |
| No matching addresses | Throws `UnknownHostException`. |
| `host == null` | Throws `NullPointerException`. |
| `policy == null` | Throws `NullPointerException`. |
| Unmanaged hostname | Delegates properly to the built-in resolver if fallback is designed. |

When testing, use at least one hostname with both IPv4 and IPv6, one single-family hostname, and one hostname with no addresses. Verify both the **set of elements** and their **order**; checking only the result count does not prove the resolver obeys the policy.

## 9. Self-Assessment Questions

1. Why must filtering IP families and sorting order be two separate steps?
2. If the policy only has `IPV6`, may the resolver also return IPv4 when IPv6 cannot connect?
3. What does `IPV4_FIRST` require sorting? Does it permit reordering IPv4 addresses within the same group?
4. When no FIRST bit is set, which order must the resolver respect?
5. Why is returning `Stream.empty()` not equivalent to throwing `UnknownHostException`?
6. Why should you not call `InetAddress.getAllByName(host)` from `lookupByName` itself as a fallback?

**Takeaway:** First filter by `IPV4` and `IPV6`; next order groups according to `IPV4_FIRST` or `IPV6_FIRST`; if no FIRST flag is present, preserve system order. Stable partitioning prioritizes the requested address family while preserving address order within each group. Return a non-empty stream in encounter order or throw `UnknownHostException` when no matching address exists.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolver` – `lookupByName` contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 26: `InetAddressResolver.LookupPolicy` – address family and ordering flags](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html).
- [Java SE 26: `InetAddressResolverProvider.Configuration` – built-in resolver](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html).
