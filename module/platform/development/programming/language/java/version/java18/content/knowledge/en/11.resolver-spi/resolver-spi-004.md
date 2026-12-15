# `LookupPolicy.characteristics()`: Reading Address Family and Result Ordering Bitmasks

> **Scope:** **Resolver SPI** chapter of Java 18 (JEP 418). `InetAddressResolver.LookupPolicy` remains a public API on modern JDKs to describe the requested address families and result ordering for forward lookups. This lesson focuses on `characteristics()`, how to read individual bits, how to combine flags, and how a resolver applies the policy in `lookupByName`. Examples use public APIs without depending on internal JDK classes.

## 1. Role of `LookupPolicy` in the Resolver SPI

When an application requests resolution for a hostname, the result can contain multiple addresses:

- IPv4, such as `192.0.2.10`.
- IPv6, such as `2001:db8::10`.
- Multiple addresses of the same IP family, depending on the data source and network configuration.

Not every caller wants both address families or the same ordering. One application may support only IPv4; another may support both IPv4/IPv6 while preferring IPv6.

JEP 418 provides `InetAddressResolver.LookupPolicy` to express that requirement. The JDK passes the policy into:

~~~java
Stream<InetAddress> lookupByName(
        String host,
        InetAddressResolver.LookupPolicy lookupPolicy)
        throws UnknownHostException;
~~~

`LookupPolicy` describes two aspects:

1. **Address families to query:** IPv4, IPv6, or both.
2. **Ordering between the two families:** IPv4 first, IPv6 first, or system order.

Processing flow diagram:

~~~text
Caller
  │
  │ InetAddress.getAllByName("api.example.test")
  ▼
InetAddressResolver.lookupByName(host, policy)
  │
  ├── policy.characteristics()
  │       │
  │       ├── IPV4 / IPV6 bits
  │       └── IPV4_FIRST / IPV6_FIRST bits
  │
  ▼
Resolver filters IP families and orders per policy
  │
  ▼
Stream<InetAddress>
~~~

`LookupPolicy.characteristics()` returns the set of flags as an `int`. This is how you read the caller's request; the method does not query DNS, construct addresses, or mutate the policy.

## 2. The Four Characteristic Bits and Their Values

The JDK exposes four `int` constants on `InetAddressResolver.LookupPolicy`:

| Constant | Decimal Value | 4-bit Binary Form | Meaning |
|---|---:|---|---|
| `IPV4` | 1 | `0001` | Request lookup for IPv4 addresses. |
| `IPV6` | 2 | `0010` | Request lookup for IPv6 addresses. |
| `IPV4_FIRST` | 4 | `0100` | Return IPv4 addresses before IPv6 addresses. |
| `IPV6_FIRST` | 8 | `1000` | Return IPv6 addresses before IPv4 addresses. |

The bits are independent flags, so they can be combined with the bitwise OR operator (`|`). For example:

~~~java
int characteristics =
        LookupPolicy.IPV4 | LookupPolicy.IPV6 | LookupPolicy.IPV6_FIRST;

LookupPolicy policy = LookupPolicy.of(characteristics);
~~~

The combined value is `11` (binary `1011`):

~~~text
IPV4          0001
IPV6          0010
IPV6_FIRST    1000
              ----
OR            1011  = 11
~~~

Avoid hardcoding the numbers `1`, `2`, `4`, `8` in application code. Use the constant names to convey intent and avoid depending on hard-to-read magic numbers.

## 3. Reading Individual Bits with `characteristics()`

Core snippet:

~~~java
int flags = lookupPolicy.characteristics();

boolean wantsIpv4 =
        (flags & LookupPolicy.IPV4) != 0;

boolean wantsIpv6 =
        (flags & LookupPolicy.IPV6) != 0;

boolean ipv4First =
        (flags & LookupPolicy.IPV4_FIRST) != 0;

boolean ipv6First =
        (flags & LookupPolicy.IPV6_FIRST) != 0;
~~~

The bitwise AND operator (`&`) retains bits present in both operands. If the result is non-zero, the flag is enabled.

Example of a policy requesting both families and preferring IPv6:

~~~java
LookupPolicy policy = LookupPolicy.of(
        LookupPolicy.IPV4
                | LookupPolicy.IPV6
                | LookupPolicy.IPV6_FIRST);

int flags = policy.characteristics();

System.out.println((flags & LookupPolicy.IPV4) != 0);       // true
System.out.println((flags & LookupPolicy.IPV6) != 0);       // true
System.out.println((flags & LookupPolicy.IPV4_FIRST) != 0); // false
System.out.println((flags & LookupPolicy.IPV6_FIRST) != 0); // true
~~~

**Do not compare the entire value with `==` to test a single flag.** For example, a policy containing both `IPV4` and `IPV6` has value `3`, so `flags == LookupPolicy.IPV4` is false even though the IPv4 bit is set. The right check is `(flags & LookupPolicy.IPV4) != 0`.

You can read all flags once and use them during filtering/sorting. There is no need to call `characteristics()` repeatedly for the same operation.

## 4. Combining Bitmasks: Valid Policies

The table below shows common combinations. The "Value" column helps visualize how OR works; in real code, continue using the constants.

| Requirement | Expression | Value |
|---|---|---:|
| IPv4 only | `IPV4` | 1 |
| IPv6 only | `IPV6` | 2 |
| Both, system order | `IPV4 | IPV6` | 3 |
| Both, IPv4 first | `IPV4 | IPV6 | IPV4_FIRST` | 7 |
| Both, IPv6 first | `IPV4 | IPV6 | IPV6_FIRST` | 11 |
| IPv4 only, with IPv4-first flag also set | `IPV4 | IPV4_FIRST` | 5 |

### Validity Conditions When Calling `LookupPolicy.of(int)`

`LookupPolicy.of(int characteristics)` is the factory method that creates a policy. The Javadoc specifies:

- At least one of the `IPV4` or `IPV6` bits must be set. If no address family bit is present, the policy is invalid.
- `IPV4_FIRST` and `IPV6_FIRST` cannot be set simultaneously. These two ordering requirements conflict.
- If neither ordering flag is set, the result order is **system order**.
- If the bitmask is invalid, the factory throws `IllegalArgumentException`.

Valid examples:

~~~java
LookupPolicy ipv4Only =
        LookupPolicy.of(LookupPolicy.IPV4);

LookupPolicy ipv6Only =
        LookupPolicy.of(LookupPolicy.IPV6);

LookupPolicy dualStack =
        LookupPolicy.of(LookupPolicy.IPV4 | LookupPolicy.IPV6);

LookupPolicy dualStackV4First =
        LookupPolicy.of(LookupPolicy.IPV4
                | LookupPolicy.IPV6
                | LookupPolicy.IPV4_FIRST);
~~~

Invalid examples:

~~~java
// No address family requested.
LookupPolicy.of(0);

// Cannot request both orderings simultaneously.
LookupPolicy.of(LookupPolicy.IPV4
        | LookupPolicy.IPV6
        | LookupPolicy.IPV4_FIRST
        | LookupPolicy.IPV6_FIRST);
~~~

Both calls above throw `IllegalArgumentException`. Let the official factory perform validation rather than constructing a fake policy or passing ad-hoc bitmask integers.

An ordering flag when only one IP family is requested produces no cross-family ordering effect because the result contains no other family. Still, for readability, set ordering flags only when an ordering preference actually needs to be expressed.

## 5. What Does "System Order" Mean?

If neither `IPV4_FIRST` nor `IPV6_FIRST` is set, the policy requests system order. The resolver should not impose an IPv4/IPv6 preference that contradicts that order.

For the platform's built-in resolver, the default order is built upon system properties governing how IPv4/IPv6 addresses are returned. An important property is:

`java.net.preferIPv6Addresses`

Per modern JDK networking properties documentation:

| Value | Meaning |
|---|---|
| `false` (default) | Prefer IPv4 when a hostname has both IPv4 and IPv6. |
| `true` | Prefer IPv6 when possible. |
| `system` | Preserve the address order returned by the system-wide resolver. |

This property is checked when the JVM starts. To change the default behavior, configure it via runtime arguments, for example:

~~~shell
java -Djava.net.preferIPv6Addresses=true -jar app.jar
~~~

Notes:

- This is a platform default configuration; it is not a way to mutate an already-created `LookupPolicy` object.
- A custom resolver must still read and enforce the policy passed into `lookupByName`.
- Do not assume every environment produces the same order when using system order; results also depend on the OS and platform resolver.
- Do not confuse `java.net.preferIPv6Addresses` with socket-type selection configuration. They target different networking settings.

## 6. Applying the Bitmask in `lookupByName`

A resolver must use the address family bits to filter results, and then apply the ordering bits. Reading the policy without acting on it breaks the SPI contract.

The example below uses the simulated hostname `dual.lab.invalid` with two IPv4 addresses and one IPv6 address from documentation ranges. Data is created from bytes using `InetAddress.getByAddress`, without querying external DNS.

Save as `LookupPolicyDemo.java`:

~~~java
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public class LookupPolicyDemo {
    private static final String HOST = "dual.lab.invalid";

    private static InetAddress address(String host, int... octets) {
        byte[] bytes = new byte[octets.length];
        for (int i = 0; i < octets.length; i++) {
            if (octets[i] < 0 || octets[i] > 255) {
                throw new IllegalArgumentException("Invalid IP octet");
            }
            bytes[i] = (byte) octets[i];
        }
        try {
            return InetAddress.getByAddress(host, bytes);
        } catch (UnknownHostException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    // Intentionally put IPv6 first in the source to see the policy's effect.
    private static final List<InetAddress> CANDIDATES = List.of(
            address(HOST, 0x20, 0x01, 0x0d, 0xb8,
                    0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10),
            address(HOST, 192, 0, 2, 10),
            address(HOST, 192, 0, 2, 11)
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

        // Step 1: filter addresses by the requested families.
        List<InetAddress> selected = new ArrayList<>();
        for (InetAddress candidate : CANDIDATES) {
            boolean isIpv4 = candidate instanceof Inet4Address;
            boolean isIpv6 = !isIpv4; // demo data only has Inet4/Inet6

            if ((isIpv4 && wantsIpv4) || (isIpv6 && wantsIpv6)) {
                selected.add(candidate);
            }
        }

        if (selected.isEmpty()) {
            throw new UnknownHostException(
                    "No address matching policy for " + host);
        }

        // Step 2: stably sort by family if requested by the caller.
        if (ipv4First) {
            selected.sort(Comparator.comparingInt(
                    (InetAddress ip) -> ip instanceof Inet4Address ? 0 : 1));
        } else if (ipv6First) {
            selected.sort(Comparator.comparingInt(
                    (InetAddress ip) -> ip instanceof Inet4Address ? 1 : 0));
        }
        // No FIRST bit: preserve system/source order.

        return selected.stream();
    }

    private static void run(String label, LookupPolicy policy)
            throws UnknownHostException {
        int flags = policy.characteristics();
        String binary = String.format("%4s",
                Integer.toBinaryString(flags)).replace(' ', '0');

        try (Stream<InetAddress> result = lookupByName(HOST, policy)) {
            System.out.println(label + " | mask=" + flags
                    + " (0b" + binary + ") | "
                    + result.map(InetAddress::getHostAddress).toList());
        }
    }

    public static void main(String[] args) throws Exception {
        run("IPv4 only",
                LookupPolicy.of(LookupPolicy.IPV4));

        run("IPv6 only",
                LookupPolicy.of(LookupPolicy.IPV6));

        run("System order",
                LookupPolicy.of(LookupPolicy.IPV4 | LookupPolicy.IPV6));

        run("IPv4 first",
                LookupPolicy.of(LookupPolicy.IPV4
                        | LookupPolicy.IPV6
                        | LookupPolicy.IPV4_FIRST));

        run("IPv6 first",
                LookupPolicy.of(LookupPolicy.IPV4
                        | LookupPolicy.IPV6
                        | LookupPolicy.IPV6_FIRST));
    }
}
~~~

Compile and run with JDK 18 or later:

~~~shell
javac LookupPolicyDemo.java
java LookupPolicyDemo
~~~

Output will look like:

~~~text
IPv4 only | mask=1 (0b0001) | [192.0.2.10, 192.0.2.11]
IPv6 only | mask=2 (0b0010) | [2001:db8:0:0:0:0:0:10]
System order | mask=3 (0b0011) | [2001:db8:0:0:0:0:0:10, 192.0.2.10, 192.0.2.11]
IPv4 first | mask=7 (0b0111) | [192.0.2.10, 192.0.2.11, 2001:db8:0:0:0:0:0:10]
IPv6 first | mask=11 (0b1011) | [2001:db8:0:0:0:0:0:10, 192.0.2.10, 192.0.2.11]
~~~

The example illustrates three distinct things:

1. `IPV4`/`IPV6` determines **which addresses are kept**.
2. `IPV4_FIRST`/`IPV6_FIRST` determines **which group comes first** when both families exist.
3. When no `FIRST` flag is present, source order is preserved. In the example, the source intentionally puts IPv6 first to make this behavior clear.

This is a function demonstrating the filtering and sorting contract, not a provider registered with the JVM. For `InetAddress` to use a custom resolver, the implementation must be supplied via an `InetAddressResolverProvider` and the `ServiceLoader`/JPMS mechanism per JEP 418.

## 7. Common Mistakes When Reading and Handling Bitmasks

| Mistake | Why It Is Wrong | Correct Approach |
|---|---|---|
| Using `flags == IPV4` to check for IPv4 | The bitmask can contain multiple flags simultaneously. | Use `(flags & IPV4) != 0`. |
| Using `&&` to combine two constants | `&&` is a logical operator, not a bitwise combiner. | Use `|`. |
| Using `||` instead of bitwise OR | The expression produces a boolean, not a bitmask. | Use `|`. |
| Skipping IP family flags and only sorting | May return IPv4/IPv6 addresses the caller did not ask for. | Filter first, sort second. |
| Enabling both `IPV4_FIRST` and `IPV6_FIRST` | Two conflicting ordering requirements. | Choose one or neither. |
| Enabling neither `IPV4` nor `IPV6` | No address family to query. | Enable at least one IP family flag. |
| Forcing IPv4 first by default when no FIRST flag is set | Breaks the system order requirement. | Preserve system/source order. |
| Hardcoding bitmask numbers in code | Hard to read and error-prone. | Use the public constants. |
| Thinking `characteristics()` changes network settings itself | The method only returns the policy's value. | Configure the policy at creation and enforce it in the resolver. |

## 8. Verification Checklist

| Case | What to Verify |
|---|---|
| `LookupPolicy.of(IPV4)` | Keeps only IPv4 addresses. |
| `LookupPolicy.of(IPV6)` | Keeps only IPv6 addresses. |
| `IPV4 | IPV6` | Keeps both families. |
| `IPV4_FIRST` | IPv4 precedes IPv6 if both families yield results. |
| `IPV6_FIRST` | IPv6 precedes IPv4 if both families yield results. |
| No FIRST bit | Does not impose a priority order. |
| `LookupPolicy.of(0)` | Throws `IllegalArgumentException`. |
| Both FIRST bits | Throws `IllegalArgumentException`. |
| Hostname has no matching address | Resolver throws `UnknownHostException`. |
| Policy is `null` | `lookupByName` throws `NullPointerException`. |

When testing a real resolver, include an IPv4-only hostname, an IPv6-only hostname, one with both, and one with no matching records. Do not test only a dual-stack hostname, as that alone does not prove the resolver filters IP families correctly.

## 9. Self-Assessment Questions

1. Why is `(flags & LookupPolicy.IPV4) != 0` more accurate than `flags == LookupPolicy.IPV4`?
2. Which bitmask value represents both IPv4 and IPv6, preferring IPv6? Write the expression using constants.
3. If neither `IPV4_FIRST` nor `IPV6_FIRST` is set, how must the resolver interpret the result ordering?
4. Why is a policy containing both ordering bits considered invalid?
5. Does `characteristics()` perform a DNS lookup or mutate the policy?
6. If the caller requests only IPv6 yet the resolver returns both IPv4 and IPv6, which contract has been violated?

**Takeaway:** `characteristics()` returns an `int` bitmask. Use `&` to read each flag, use `|` to combine requirements, filter by `IPV4`/`IPV6` first, and then apply `IPV4_FIRST`/`IPV6_FIRST` ordering. If no ordering flag is set, honor system order. This is the public API contract from Java 18 that still applies on modern JDKs.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolver.LookupPolicy` – `characteristics()` and `of(int)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html).
- [Java SE 26: `InetAddressResolver` – `lookupByName` contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 26: Constant Field Values – `LookupPolicy` bits](https://docs.oracle.com/en/java/javase/26/docs/api/constant-values.html).
- [Java SE 26: Networking Properties – `java.net.preferIPv6Addresses`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html).
