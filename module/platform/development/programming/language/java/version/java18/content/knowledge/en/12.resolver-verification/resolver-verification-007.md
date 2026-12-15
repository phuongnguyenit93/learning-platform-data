# Testing IPv4, IPv6, Priority Ordering, and Invalid LookupPolicy Matrix

## 1. Testing Objective

Java 18 introduced the **Internet-Address Resolution SPI** under JEP 418. On modern JDKs, `InetAddressResolver` receives a `LookupPolicy` on every hostname lookup. The policy describes two independent requirements:

1. **Allowed address families:** IPv4, IPv6, or both.
2. **Ordering between the two families:** IPv4 first, IPv6 first, or system order when no priority flag is set.

This lesson directly verifies the `InetAddressResolver.lookupByName` contract using a deterministic dual-stack fixture. We pass each policy into the resolver, verify the returned IP families, verify the ordering when a preference is requested, and verify the exception thrown for invalid policies.

We do not use public DNS or depend on whether the test machine has working IPv6. All addresses are constructed directly from fixture bytes; this is a test of resolution logic, not network connectivity.

## 2. Reading the Four LookupPolicy Flags Correctly

`InetAddressResolver.LookupPolicy` defines four constants:

| Flag | Meaning |
| --- | --- |
| `IPV4` | Requests the resolver to look up and allow returning IPv4 addresses |
| `IPV6` | Requests the resolver to look up and allow returning IPv6 addresses |
| `IPV4_FIRST` | When returning both families, place IPv4 before IPv6 |
| `IPV6_FIRST` | When returning both families, place IPv6 before IPv4 |

The two address-family flags and the two ordering flags are separate groups. An ordering flag **does not add** an address family to the result. For example, `IPV4 | IPV6_FIRST` still requests only IPv4; if the resolver has IPv4, it returns IPv4 without also searching for IPv6.

### Validity Rules for LookupPolicy.of

The `LookupPolicy.of(int characteristics)` factory builds a policy from a bit mask. Per the current Javadoc:

- At least one of `IPV4` or `IPV6` must be present.
- Both family flags may be set to request both IPv4 and IPv6.
- Either `IPV4_FIRST` or `IPV6_FIRST` may be set to choose which family comes first.
- If neither ordering flag is set, the policy requests system order.
- `IPV4_FIRST` and `IPV6_FIRST` must not be set simultaneously.
- Violating any of these conditions causes `LookupPolicy.of` to throw `IllegalArgumentException`.

Examples table:

| Bit Mask | Valid? | Interpretation |
| --- | --- | --- |
| `IPV4` | Yes | IPv4 only |
| `IPV6` | Yes | IPv6 only |
| `IPV4` \| `IPV6` | Yes | Both families, system order |
| `IPV4` \| `IPV6` \| `IPV4_FIRST` | Yes | Both families, IPv4 first |
| `IPV4` \| `IPV6` \| `IPV6_FIRST` | Yes | Both families, IPv6 first |
| `IPV4` \| `IPV6_FIRST` | Yes | IPv4 only; `IPV6_FIRST` flag does not add IPv6 |
| `0` | No | No address family selected |
| `IPV4_FIRST` | No | Ordering flag present without a family flag |
| `IPV4` \| `IPV4_FIRST` \| `IPV6_FIRST` | No | Both priority orders requested simultaneously |
| `IPV4` \| `IPV6` \| `IPV4_FIRST` \| `IPV6_FIRST` | No | Conflicting priority flags |

Distinguish the two failure points:

- `LookupPolicy.of(...)` validates the bit mask and rejects invalid combinations **when constructing the policy**.
- `lookupByName(...)` receives a valid policy and applies it to filter and order results. The resolver does not need to re-check combinations already rejected by the factory.

## 3. Deterministic Dual-Stack Fixture

Use reserved hostnames for testing:

| Hostname | IPv4 | IPv6 |
| --- | --- | --- |
| `dual.qa.invalid` | `192.0.2.70` | `2001:db8::70` |
| `v4-only.qa.invalid` | `192.0.2.80` | None |
| `v6-only.qa.invalid` | None | `2001:db8::80` |
| `missing.qa.invalid` | None | None |

`.invalid` is a reserved domain; `192.0.2.0/24` is an IPv4 range reserved for documentation; `2001:db8::/32` is an IPv6 range reserved for documentation. These values do not represent connectable endpoints.

In the fixture, the source data for `dual.qa.invalid` maintains a fixed order of IPv6 followed by IPv4. This is simply the **fixture's source order** so repeated runs are stable. When a policy has neither `IPV4_FIRST` nor `IPV6_FIRST`, the test checks only that both families appear; it does not assert a universal system order across all JDKs/machines.

## 4. Implementing a Resolver That Honors Both Families and Ordering

Exercise layout:

```text
resolver-policy-matrix/
  src/demo/resolver/
    DualStackResolver.java
    LookupPolicyMatrixCheck.java
```

Create `src/demo/resolver/DualStackResolver.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Stream;

public final class DualStackResolver implements InetAddressResolver {
    private static final String DUAL = "dual.qa.invalid";
    private static final String V4_ONLY = "v4-only.qa.invalid";
    private static final String V6_ONLY = "v6-only.qa.invalid";

    private static final byte[] DUAL_V4 =
            {(byte) 192, 0, 2, 70};
    private static final byte[] V4_ONLY_ADDRESS =
            {(byte) 192, 0, 2, 80};

    private static final byte[] DUAL_V6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x70
    };
    private static final byte[] V6_ONLY_ADDRESS = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, (byte) 0x80
    };

    // Source order of the dual-stack fixture: IPv6 before IPv4.
    private static final Map<String, List<byte[]>> RECORDS = Map.of(
            DUAL, List.of(DUAL_V6, DUAL_V4),
            V4_ONLY, List.of(V4_ONLY_ADDRESS),
            V6_ONLY, List.of(V6_ONLY_ADDRESS)
    );

    @Override
    public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
            throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");

        int flags = policy.characteristics();
        boolean wantsV4 = (flags & LookupPolicy.IPV4) != 0;
        boolean wantsV6 = (flags & LookupPolicy.IPV6) != 0;
        boolean v4First = (flags & LookupPolicy.IPV4_FIRST) != 0;
        boolean v6First = (flags & LookupPolicy.IPV6_FIRST) != 0;

        List<byte[]> record = RECORDS.get(host.toLowerCase(Locale.ROOT));
        if (record == null) {
            throw new UnknownHostException(host);
        }

        List<InetAddress> sourceOrder = new ArrayList<>();
        List<InetAddress> ipv4 = new ArrayList<>();
        List<InetAddress> ipv6 = new ArrayList<>();

        for (byte[] rawAddress : record) {
            boolean isV4 = rawAddress.length == 4;
            boolean isV6 = rawAddress.length == 16;

            if ((isV4 && wantsV4) || (isV6 && wantsV6)) {
                InetAddress address = InetAddress.getByAddress(host, rawAddress);
                sourceOrder.add(address);
                if (isV4) {
                    ipv4.add(address);
                } else {
                    ipv6.add(address);
                }
            }
        }

        if (sourceOrder.isEmpty()) {
            throw new UnknownHostException(
                    host + " does not have requested IP family");
        }

        if (v4First) {
            ipv4.addAll(ipv6);
            return ipv4.stream();
        }

        if (v6First) {
            ipv6.addAll(ipv4);
            return ipv6.stream();
        }

        // No priority flag: preserve order from the resolver's data source.
        return sourceOrder.stream();
    }

    @Override
    public String lookupByAddress(byte[] address)
            throws UnknownHostException {
        Objects.requireNonNull(address, "address");
        if (address.length != 4 && address.length != 16) {
            throw new IllegalArgumentException("IP requires 4 or 16 bytes");
        }

        for (var entry : RECORDS.entrySet()) {
            for (byte[] raw : entry.getValue()) {
                if (Arrays.equals(address, raw)) {
                    return entry.getKey();
                }
            }
        }
        throw new UnknownHostException("IP not present in fixture");
    }
}
```

### Why Does the Resolver Maintain Three Lists?

- `sourceOrder` preserves the natural order from the data source. When no priority flag is set, the resolver returns this list.
- `ipv4` contains only IPv4 addresses permitted by the policy.
- `ipv6` contains only IPv6 addresses permitted by the policy.

If the policy requests IPv4 first, the resolver appends IPv6 after IPv4. If it requests IPv6 first, the resolver appends IPv4 after IPv6. If only one family is requested, the other list is empty and the result contains only the selected family.

`InetAddress.getByAddress(host, rawAddress)` creates an address from available bytes without calling DNS resolution. This avoids nested lookups inside the resolver and keeps the fixture network-independent.

## 5. Matrix Verification Program

Create `src/demo/resolver/LookupPolicyMatrixCheck.java`:

```java
package demo.resolver;

import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Arrays;
import java.util.List;

public final class LookupPolicyMatrixCheck {
    private static final String DUAL = "dual.qa.invalid";
    private static final byte[] DUAL_V4 =
            {(byte) 192, 0, 2, 70};
    private static final byte[] DUAL_V6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x70
    };

    @FunctionalInterface
    private interface CheckedLookup {
        void run() throws UnknownHostException;
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static List<InetAddress> lookup(
            DualStackResolver resolver, String host, int flags)
            throws UnknownHostException {
        LookupPolicy policy = LookupPolicy.of(flags);
        require(policy.characteristics() == flags,
                "characteristics() must return the exact bit mask");
        return resolver.lookupByName(host, policy).toList();
    }

    private static void expectUnknown(CheckedLookup operation) {
        try {
            operation.run();
            throw new AssertionError("Must throw UnknownHostException");
        } catch (UnknownHostException expected) {
            // Expected outcome.
        }
    }

    private static void expectNullPointer(CheckedLookup operation) {
        try {
            operation.run();
            throw new AssertionError("Must throw NullPointerException");
        } catch (NullPointerException expected) {
            // Expected outcome.
        }
    }

    private static void expectInvalidPolicy(int flags, String label) {
        try {
            LookupPolicy.of(flags);
            throw new AssertionError(
                    "LookupPolicy.of must reject: " + label);
        } catch (IllegalArgumentException expected) {
            // Expected outcome.
        }
    }

    private static void assertBothFamilies(List<InetAddress> addresses) {
        require(addresses.size() == 2,
                "Dual-stack must have exactly two addresses: " + addresses);

        long v4Count = addresses.stream()
                .filter(Inet4Address.class::isInstance).count();
        long v6Count = addresses.stream()
                .filter(Inet6Address.class::isInstance).count();

        require(v4Count == 1 && v6Count == 1,
                "Must have one IPv4 and one IPv6: " + addresses);
    }

    private static void assertOrder(
            List<InetAddress> addresses, boolean ipv4First) {
        assertBothFamilies(addresses);
        if (ipv4First) {
            require(addresses.get(0) instanceof Inet4Address,
                    "IPv4 must come first");
            require(addresses.get(1) instanceof Inet6Address,
                    "IPv6 must come second");
        } else {
            require(addresses.get(0) instanceof Inet6Address,
                    "IPv6 must come first");
            require(addresses.get(1) instanceof Inet4Address,
                    "IPv4 must come second");
        }
    }

    private static void assertSingleAddress(
            List<InetAddress> addresses, Class<?> family, byte[] expected) {
        require(addresses.size() == 1,
                "Expected exactly one address: " + addresses);
        require(family.isInstance(addresses.get(0)),
                "Wrong address family: " + addresses.get(0).getClass());
        require(Arrays.equals(expected, addresses.get(0).getAddress()),
                "Wrong IP bytes: " + addresses.get(0).getHostAddress());
    }

    public static void main(String[] args) throws Exception {
        DualStackResolver resolver = new DualStackResolver();

        // A. Request IPv4 only.
        var ipv4 = lookup(resolver, DUAL, LookupPolicy.IPV4);
        assertSingleAddress(ipv4, Inet4Address.class, DUAL_V4);

        // B. Request IPv6 only.
        var ipv6 = lookup(resolver, DUAL, LookupPolicy.IPV6);
        assertSingleAddress(ipv6, Inet6Address.class, DUAL_V6);

        // C. Request both without forcing order.
        var systemOrder = lookup(
                resolver, DUAL, LookupPolicy.IPV4 | LookupPolicy.IPV6);
        assertBothFamilies(systemOrder);
        // Do not assert first element: system order depends on source/impl.

        // D. Force IPv4 before IPv6.
        var v4First = lookup(resolver, DUAL,
                LookupPolicy.IPV4 | LookupPolicy.IPV6
                        | LookupPolicy.IPV4_FIRST);
        assertOrder(v4First, true);

        // E. Force IPv6 before IPv4.
        var v6First = lookup(resolver, DUAL,
                LookupPolicy.IPV4 | LookupPolicy.IPV6
                        | LookupPolicy.IPV6_FIRST);
        assertOrder(v6First, false);

        // F. Ordering flag does not add an excluded address family.
        var v4OnlyV6First = lookup(resolver, DUAL,
                LookupPolicy.IPV4 | LookupPolicy.IPV6_FIRST);
        assertSingleAddress(v4OnlyV6First, Inet4Address.class, DUAL_V4);

        // G. IPv4-only host queried with IPv6 policy.
        expectUnknown(() -> resolver.lookupByName(
                "v4-only.qa.invalid",
                LookupPolicy.of(LookupPolicy.IPV6)));

        // H. IPv6-only host queried with IPv4 policy.
        expectUnknown(() -> resolver.lookupByName(
                "v6-only.qa.invalid",
                LookupPolicy.of(LookupPolicy.IPV4)));

        // I. Hostname not present in fixture.
        expectUnknown(() -> resolver.lookupByName(
                "missing.qa.invalid",
                LookupPolicy.of(LookupPolicy.IPV4 | LookupPolicy.IPV6)));

        // J. LookupPolicy.of must reject invalid bit masks.
        expectInvalidPolicy(0, "neither IPV4 nor IPV6 selected");
        expectInvalidPolicy(LookupPolicy.IPV4_FIRST,
                "priority flag only, no address family");
        expectInvalidPolicy(
                LookupPolicy.IPV4 | LookupPolicy.IPV6
                        | LookupPolicy.IPV4_FIRST | LookupPolicy.IPV6_FIRST,
                "both IPV4_FIRST and IPV6_FIRST set");

        // K. Null contract of lookupByName.
        expectNullPointer(() -> resolver.lookupByName(
                null, LookupPolicy.of(LookupPolicy.IPV4)));
        expectNullPointer(() -> resolver.lookupByName(
                DUAL, null));

        System.out.println("PASS: IPV4 only");
        System.out.println("PASS: IPV6 only");
        System.out.println("PASS: both families without forced order");
        System.out.println("PASS: IPV4_FIRST");
        System.out.println("PASS: IPV6_FIRST");
        System.out.println("PASS: priority flag does not add an address family");
        System.out.println("PASS: unavailable family and unknown host");
        System.out.println("PASS: invalid LookupPolicy masks");
        System.out.println("PASS: null host and policy");
    }
}
```

### Why Does the System-Order Test Avoid Comparing the First Element?

The policy `IPV4 | IPV6` includes neither `IPV4_FIRST` nor `IPV6_FIRST`. According to the Javadoc, this requests system order. Natural order can depend on the underlying resolver, operating system, and configuration. The fixture uses a deterministic source order of IPv6 then IPv4 for repeatability, but the test requires only that both families are present. Only the two policies with priority flags carry explicit ordering assertions.

## 6. Expected Matrix and How to Read Results

| Case | Policy | Required Result |
| --- | --- | --- |
| A | `IPV4` | One IPv4 |
| B | `IPV6` | One IPv6 |
| C | `IPV4` \| `IPV6` | One IPv4 and one IPv6; no forced order |
| D | `IPV4` \| `IPV6` \| `IPV4_FIRST` | IPv4 precedes IPv6 |
| E | `IPV4` \| `IPV6` \| `IPV6_FIRST` | IPv6 precedes IPv4 |
| F | `IPV4` \| `IPV6_FIRST` | IPv4 only; priority flag does not expand families |
| G | `IPV6` on IPv4-only hostname | `UnknownHostException` |
| H | `IPV4` on IPv6-only hostname | `UnknownHostException` |
| I | Any valid policy on missing hostname | `UnknownHostException` |
| J | Mask lacking a family or having both ordering flags | `IllegalArgumentException` at `LookupPolicy.of` |
| K | `null` host or policy | `NullPointerException` at resolver |

Cases A–F test how the resolver applies valid policies. Cases G–I test that it does not return the wrong address family or non-existent data. Case J verifies the JDK factory contract, and case K verifies the null contract of `lookupByName`.

### Expected Run Output

```text
PASS: IPV4 only
PASS: IPV6 only
PASS: both families without forced order
PASS: IPV4_FIRST
PASS: IPV6_FIRST
PASS: priority flag does not add an address family
PASS: unavailable family and unknown host
PASS: invalid LookupPolicy masks
PASS: null host and policy
```

If a case fails, read the `AssertionError` message to distinguish wrong family, wrong IP bytes, wrong ordering, or missing exception. Checking only element count is insufficient: a resolver could return two IPv4 addresses and still satisfy size 2. This test verifies both the runtime types `Inet4Address`/`Inet6Address` and the IP bytes.

## 7. Compiling and Running on JDK 18+

This is a direct contract test requiring no service descriptor or provider JAR. The test constructs `DualStackResolver` with `new` and passes explicit policies to `lookupByName`. Consequently, each case controls the exact bit mask and is unaffected by the JVM's system-wide resolver.

From the `resolver-policy-matrix` directory, run on Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
javac --release 18 -d out src/demo/resolver/DualStackResolver.java src/demo/resolver/LookupPolicyMatrixCheck.java
java -cp out demo.resolver.LookupPolicyMatrixCheck
```

On Bash/Linux/macOS:

```bash
mkdir -p out
javac --release 18 -d out src/demo/resolver/DualStackResolver.java src/demo/resolver/LookupPolicyMatrixCheck.java
java -cp out demo.resolver.LookupPolicyMatrixCheck
```

Expected output:

```text
PASS: IPV4 only
PASS: IPV6 only
PASS: both families without forced order
PASS: IPV4_FIRST
PASS: IPV6_FIRST
PASS: priority flag does not add an address family
PASS: unavailable family and unknown host
PASS: invalid LookupPolicy masks
PASS: null host and policy
```

`--release 18` confirms the example uses only APIs available in Java 18 or earlier. `LookupPolicy` is a public API in `java.net.spi`; no internal module opens, reflection, or special JVM flags are needed.

## 8. Why Test Directly Before Testing via InetAddress?

`InetAddress.getAllByName(host)` does not accept a `LookupPolicy` argument. The JVM builds the platform policy from IPv4/IPv6-related system properties and passes that policy to the installed resolver. Therefore, calling only `InetAddress.getAllByName` in a test does not let you explicitly force each bit-mask combination as in the matrix above.

The two test layers serve different purposes:

| Scope | Invocation | What Is Proven |
| --- | --- | --- |
| Contract/unit test | `resolver.lookupByName(host, LookupPolicy.of(flags))` | Resolver filters IP families and orders results correctly for the passed policy |
| SPI integration test | `InetAddress.getAllByName(host)` in a fresh JVM | Provider is installed and JVM applies its platform policy during resolution |

In a separate integration suite, you can run each system-property configuration in a fresh child JVM, because the platform lookup policy is initialized when `InetAddress` initializes. Properties to examine include:

- `java.net.preferIPv4Stack`: requests an IPv4-only stack when `true`; affects IPv6 availability.
- `java.net.preferIPv6Addresses`: `true` prefers IPv6, `false` prefers IPv4, and `system` preserves the address order returned by the OS per the networking properties documentation.

Set properties before JVM startup, for example:

```powershell
java -Djava.net.preferIPv6Addresses=true -cp "app-classes;provider.jar" your.package.InetAddressCheck
```

`your.package.InetAddressCheck` is your application's integration test main class; this command illustrates passing the property before JVM startup.

Do not change properties after `InetAddress` has initialized and expect the platform policy to be recomputed. Also do not assert that the same system policy yields identical order across all OSes, because stack configuration and underlying resolver sources can differ.

## 9. Resolver Implementation Bugs to Avoid

### 9.1. Always Returning Both IPv4 and IPv6

Wrong:

```java
// Wrong: ignores address families not requested by LookupPolicy.
return Stream.of(ipv4Address, ipv6Address);
```

If the policy specifies only `IPV4`, the resolver must not include IPv6. Check each flag bit before adding an address to the result.

### 9.2. Filtering Families but Ignoring Ordering

A resolver can return the right two addresses yet still violate the contract if the policy specifies `IPV6_FIRST` and IPv4 comes first. Tests must verify the type at the first and last positions, not merely the size or set membership.

### 9.3. Treating Default Ordering as IPv4-First

When neither `IPV4_FIRST` nor `IPV6_FIRST` is present, the policy requests system order. Do not assume every JDK or OS returns IPv4 first. If your resolver wraps a backend with its own natural order, preserve the backend's order when no priority flag is set; the lesson's fixture also refrains from asserting this order.

### 9.4. Assuming an Ordering Flag Enables Its Address Family

`IPV4 | IPV6_FIRST` does not request both families. It requests IPv4 and puts IPv6 first if both are present, but since IPv6 was not requested, the result contains only IPv4. Family flags govern filtering; priority flags govern ordering only.

### 9.5. Constructing an Invalid Policy and Pushing It to the Resolver

`LookupPolicy.of` already validates the bit mask. If a mask omits both families or sets conflicting priority flags, the factory throws `IllegalArgumentException` and never constructs a policy. Unit tests should verify the exception at the factory itself rather than expecting the resolver to receive a malformed policy object.

### 9.6. Confusing Policy Errors with Hostnames Having No Addresses

These two errors occur at different stages:

- `IllegalArgumentException`: invalid bit mask, thrown when calling `LookupPolicy.of`.
- `UnknownHostException`: valid policy, but the resolver finds no matching addresses for the requested hostname/family.

Do not catch a generic `Exception` for both; doing so can mask logic errors and cause false-positive passes.

## 10. Checklist and Extension Exercise

- [ ] IPv4-only policy returns exactly one `Inet4Address`.
- [ ] IPv6-only policy returns exactly one `Inet6Address`.
- [ ] Dual-family policy returns one IPv4 and one IPv6.
- [ ] `IPV4_FIRST` places IPv4 before IPv6.
- [ ] `IPV6_FIRST` places IPv6 before IPv4.
- [ ] When no priority flag is set, tests do not impose a fixed order.
- [ ] Priority flags do not cause unrequested address families to appear.
- [ ] A single-family host queried for the other family throws `UnknownHostException`.
- [ ] `LookupPolicy.of(0)` and masks with both priority flags throw `IllegalArgumentException`.
- [ ] A `null` host or policy causes the resolver to throw `NullPointerException`.

**Exercise:** Add a hostname `v4-multi.qa.invalid` with two IPv4 addresses and `v6-multi.qa.invalid` with two IPv6 addresses. Extend the fixture to verify that the resolver preserves intra-family order while still placing the preferred family first when both families are requested. Add single-family policy checks to guarantee addresses of the other family do not leak into the result.

**Completion Criteria:** The test matrix demonstrates IPv4/IPv6 filtering, priority ordering, system order when unforced, invalid bit-mask exceptions, and missing-address exceptions. The example code runs standalone on JDK 18 or later without relying on public DNS.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): introduces the resolver SPI in Java 18.
- [Javadoc InetAddressResolver.LookupPolicy – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html): the four flags, bit-mask combination rules, and `IllegalArgumentException`.
- [Javadoc InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): address-family contract, return ordering, and `lookupByName` exceptions.
- [Javadoc InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): name resolution API using the JVM-wide resolver.
- [Core Libraries Developer Guide – Java SE 25](https://docs.oracle.com/en/java/javase/25/core/java-core-libraries-developer-guide.pdf): system properties affecting IPv4/IPv6 selection and ordering.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737), [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849): domains and IP ranges reserved for documentation/testing.
