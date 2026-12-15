# `LookupPolicy.of()`: Valid Combinations of `IPV4`, `IPV6`, `IPV4_FIRST`, and `IPV6_FIRST`

> **Scope:** This lesson belongs to the **Resolver SPI** chapter of Java 18 (JEP 418). `InetAddressResolver.LookupPolicy` remains a public API on modern JDKs for describing address families and result ordering in forward lookups. The focus is on the `LookupPolicy.of(int)` factory, the four characteristic bits, valid/invalid combinations, and how to verify them in Java. Only currently supported APIs are used, without relying on internal classes or legacy mechanisms.

## 1. Why Do We Need to Create a `LookupPolicy`?

A hostname can resolve to multiple addresses. For example, a dual-stack host has both IPv4 and IPv6:

~~~text
api.example.test
   ├── IPv4: 192.0.2.40
   ├── IPv4: 192.0.2.41
   └── IPv6: 2001:db8::40
~~~

A caller might need one of the following requirements:

- Query only IPv4 addresses.
- Query only IPv6 addresses.
- Query both families and prefer IPv4.
- Query both families and prefer IPv6.
- Query both families, leaving the order to the system.

JEP 418 provides `InetAddressResolver.LookupPolicy` to express those requirements. A policy object is passed into:

~~~java
Stream<InetAddress> lookupByName(
        String host,
        InetAddressResolver.LookupPolicy lookupPolicy)
        throws UnknownHostException;
~~~

The factory `LookupPolicy.of(int characteristics)` creates a policy object from a bitmask. This method only **constructs and validates the request configuration**; it performs no DNS lookup, opens no network connection, and does not filter addresses itself.

## 2. The Four Bitmask Constants

`InetAddressResolver.LookupPolicy` exposes four `int` constants:

| Constant | Value | Binary Bit | Meaning |
|---|---:|---|---|
| `IPV4` | 1 | `0001` | Request lookup for IPv4 addresses. |
| `IPV6` | 2 | `0010` | Request lookup for IPv6 addresses. |
| `IPV4_FIRST` | 4 | `0100` | Request the resolver to return IPv4 before IPv6. |
| `IPV6_FIRST` | 8 | `1000` | Request the resolver to return IPv6 before IPv4. |

The bits can be combined using bitwise OR (`|`). For example, requesting both IPv4 and IPv6 while preferring IPv6:

~~~java
import java.net.spi.InetAddressResolver.LookupPolicy;

LookupPolicy policy = LookupPolicy.of(
        LookupPolicy.IPV4
                | LookupPolicy.IPV6
                | LookupPolicy.IPV6_FIRST);
~~~

The OR operation yields mask `1011` (decimal `11`):

~~~text
IPV4          0001
IPV6          0010
IPV6_FIRST    1000
              ----
OR            1011 = 11
~~~

In application code, use the constant names instead of writing `1`, `2`, `4`, `8` directly. Named constants clarify intent and reduce bit-combining errors.

## 3. Rules for `LookupPolicy.of(int)` to Accept a Mask

The Javadoc defines two main rules for `characteristics`:

1. At least one of the two address family bits, `IPV4` or `IPV6`, must be enabled.
2. `IPV4_FIRST` and `IPV6_FIRST` must not be enabled simultaneously.

If either rule is violated, `LookupPolicy.of(...)` throws `IllegalArgumentException`.

### 3.1. Choosing the Address Family

There are three valid choices for the two address family bits:

| Address Family Bits | Mask | Requirement |
|---|---:|---|
| `IPV4` | 1 | IPv4 only. |
| `IPV6` | 2 | IPv6 only. |
| `IPV4 | IPV6` | 3 | Both IPv4 and IPv6. |

Mask `0` is invalid because the caller requested no address family:

~~~java
LookupPolicy.of(0); // IllegalArgumentException
~~~

Enabling only an ordering bit without an address family bit is also invalid:

~~~java
LookupPolicy.of(LookupPolicy.IPV4_FIRST); // IllegalArgumentException
LookupPolicy.of(LookupPolicy.IPV6_FIRST); // IllegalArgumentException
~~~

### 3.2. Choosing the Result Ordering

There are three choices for the ordering bits:

| Ordering Bit | Mask | Requirement |
|---|---:|---|
| No FIRST bit | 0 | System order. |
| `IPV4_FIRST` | 4 | IPv4 comes before IPv6. |
| `IPV6_FIRST` | 8 | IPv6 comes before IPv4. |

Enabling both FIRST bits is disallowed because the two ordering requirements conflict:

~~~java
LookupPolicy.of(
        LookupPolicy.IPV4
                | LookupPolicy.IPV6
                | LookupPolicy.IPV4_FIRST
                | LookupPolicy.IPV6_FIRST); // IllegalArgumentException
~~~

If no FIRST bit is set, the policy requests **system order**. The resolver should honor the system order it uses instead of imposing IPv4-first or IPv6-first.

### 3.3. There Are Nine Valid Combinations

Combining the three address family choices with the three ordering choices yields nine combinations:

| Address Family | System Order | IPv4 First | IPv6 First |
|---|---:|---:|---:|
| IPv4 only | 1 | 5 | 9 |
| IPv6 only | 2 | 6 | 10 |
| IPv4 and IPv6 | 3 | 7 | 11 |

The masks in the table are constructed as follows:

~~~java
int ipv4System = LookupPolicy.IPV4;
int ipv4First = LookupPolicy.IPV4 | LookupPolicy.IPV4_FIRST;
int ipv4Ipv6First = LookupPolicy.IPV4 | LookupPolicy.IPV6_FIRST;

int ipv6System = LookupPolicy.IPV6;
int ipv6Ipv4First = LookupPolicy.IPV6 | LookupPolicy.IPV4_FIRST;
int ipv6First = LookupPolicy.IPV6 | LookupPolicy.IPV6_FIRST;

int dualSystem = LookupPolicy.IPV4 | LookupPolicy.IPV6;
int dualIpv4First = dualSystem | LookupPolicy.IPV4_FIRST;
int dualIpv6First = dualSystem | LookupPolicy.IPV6_FIRST;
~~~

When only one address family is requested, a FIRST flag makes no ordering difference between two families because the result lacks the other family. Those masks still satisfy the two validity conditions in the Javadoc; in application code, choosing system order for the single-family case usually expresses intent more clearly.

## 4. Invalid Masks

The following cases all result in `IllegalArgumentException`:

| Mask | Why It Is Invalid |
|---:|---|
| 0 | Neither `IPV4` nor `IPV6` is enabled. |
| 4 | Only `IPV4_FIRST`, no address family. |
| 8 | Only `IPV6_FIRST`, no address family. |
| 12 | No address family and both FIRST bits enabled. |
| 15 | Both families present, yet both `IPV4_FIRST` and `IPV6_FIRST` enabled. |

Verification examples:

~~~java
LookupPolicy.of(0);
LookupPolicy.of(LookupPolicy.IPV4_FIRST);
LookupPolicy.of(LookupPolicy.IPV6_FIRST);

LookupPolicy.of(LookupPolicy.IPV4 | LookupPolicy.IPV6
        | LookupPolicy.IPV4_FIRST | LookupPolicy.IPV6_FIRST);
~~~

Do not invent bits outside the four constants defined by the public API. The meaning and validity of undocumented bits are not a contract an application can rely on.

## 5. Java 18+ Example: Creating and Verifying Combinations

This example creates all nine valid policies, prints each mask in decimal/binary, and tests several invalid cases. The program only exercises the policy creation API; it performs no DNS queries.

Save as `LookupPolicyOfDemo.java`:

~~~java
import java.net.spi.InetAddressResolver.LookupPolicy;

public final class LookupPolicyOfDemo {
    private static final int[] FAMILIES = {
            LookupPolicy.IPV4,
            LookupPolicy.IPV6,
            LookupPolicy.IPV4 | LookupPolicy.IPV6
    };

    private static final String[] FAMILY_NAMES = {
            "IPv4 only",
            "IPv6 only",
            "IPv4 + IPv6"
    };

    private static final int[] ORDERS = {
            0,
            LookupPolicy.IPV4_FIRST,
            LookupPolicy.IPV6_FIRST
    };

    private static final String[] ORDER_NAMES = {
            "system order",
            "IPv4 first",
            "IPv6 first"
    };

    private static String binary(int mask) {
        return String.format("%4s",
                Integer.toBinaryString(mask)).replace(' ', '0');
    }

    private static void showValidPolicies() {
        for (int i = 0; i < FAMILIES.length; i++) {
            for (int j = 0; j < ORDERS.length; j++) {
                int mask = FAMILIES[i] | ORDERS[j];

                // Factory validates the mask and creates LookupPolicy.
                LookupPolicy policy = LookupPolicy.of(mask);

                // characteristics() returns the policy's flag set.
                int actual = policy.characteristics();
                if (actual != mask) {
                    throw new AssertionError("Unexpected characteristics");
                }

                System.out.printf(
                        "%-12s %-13s mask=%2d (0b%s)%n",
                        FAMILY_NAMES[i], ORDER_NAMES[j],
                        actual, binary(actual));
            }
        }
    }

    private static void expectInvalid(String label, int mask) {
        try {
            LookupPolicy.of(mask);
            throw new AssertionError(
                    label + " should have been rejected");
        } catch (IllegalArgumentException expected) {
            System.out.println(label + " -> IllegalArgumentException");
        }
    }

    public static void main(String[] args) {
        System.out.println("Valid policies:");
        showValidPolicies();

        System.out.println();
        System.out.println("Invalid policies:");
        expectInvalid("No address family", 0);
        expectInvalid("IPv4_FIRST without family",
                LookupPolicy.IPV4_FIRST);
        expectInvalid("IPv6_FIRST without family",
                LookupPolicy.IPV6_FIRST);
        expectInvalid("Both ordering flags",
                LookupPolicy.IPV4 | LookupPolicy.IPV6
                        | LookupPolicy.IPV4_FIRST
                        | LookupPolicy.IPV6_FIRST);
    }
}
~~~

Compile and run with JDK 18 or later:

~~~shell
javac LookupPolicyOfDemo.java
java LookupPolicyOfDemo
~~~

Output will look like:

~~~text
Valid policies:
IPv4 only    system order  mask= 1 (0b0001)
IPv4 only    IPv4 first    mask= 5 (0b0101)
IPv4 only    IPv6 first    mask= 9 (0b1001)
IPv6 only    system order  mask= 2 (0b0010)
IPv6 only    IPv4 first    mask= 6 (0b0110)
IPv6 only    IPv6 first    mask=10 (0b1010)
IPv4 + IPv6  system order  mask= 3 (0b0011)
IPv4 + IPv6  IPv4 first    mask= 7 (0b0111)
IPv4 + IPv6  IPv6 first    mask=11 (0b1011)

Invalid policies:
No address family -> IllegalArgumentException
IPv4_FIRST without family -> IllegalArgumentException
IPv6_FIRST without family -> IllegalArgumentException
Both ordering flags -> IllegalArgumentException
~~~

Things to observe:

- Every valid policy has at least one address family bit.
- No policy contains both FIRST bits simultaneously.
- `characteristics()` lets you read back the created mask.
- `of(...)` does not call the resolver; no network or hostname is needed to verify these rules.

## 6. Using a Policy Inside a Resolver

Once a policy is created, the JDK passes it into `lookupByName`. The implementation must use the two groups of bits for two separate jobs:

1. Filtering addresses: keep IPv4 if `IPV4` is set; keep IPv6 if `IPV6` is set.
2. Sorting: if `IPV4_FIRST` is set, put the IPv4 group first; if `IPV6_FIRST` is set, put the IPv6 group first; if neither FIRST bit is set, preserve system order.

Condensed logic example:

~~~java
int flags = policy.characteristics();

boolean needIpv4 = (flags & LookupPolicy.IPV4) != 0;
boolean needIpv6 = (flags & LookupPolicy.IPV6) != 0;
boolean ipv4First = (flags & LookupPolicy.IPV4_FIRST) != 0;
boolean ipv6First = (flags & LookupPolicy.IPV6_FIRST) != 0;

// Filter candidates by needIpv4 and needIpv6.
// Next, if ipv4First then the IPv4 group goes first.
// If ipv6First then the IPv6 group goes first.
// If both are false then preserve system order.
~~~

Do not use equality comparison to test a single bit:

~~~java
// Wrong when flags contains multiple flags at once:
if (flags == LookupPolicy.IPV4) {
    // ...
}

// Correct:
if ((flags & LookupPolicy.IPV4) != 0) {
    // ...
}
~~~

Also do not use `&&` or `||` to combine masks. Those two operators return booleans; bitwise OR needs `|`, and bitwise AND needs `&`.

## 7. Distinguishing Application-Created Policy from Platform Default Policy

`LookupPolicy.of(...)` constructs a policy from flags specified by the caller. It does not change JVM-wide settings and does not write system properties.

The JDK has a platform-wide default policy; how this policy is initialized is influenced by network settings and system properties related to IPv4/IPv6, such as `java.net.preferIPv4Stack` and `java.net.preferIPv6Addresses`. That is `InetAddress`'s default selection mechanism.

If an application creates a policy itself and passes it to a resolver, the resolver must enforce the exact policy received. Do not confuse setting `java.net.preferIPv6Addresses` with calling `LookupPolicy.of(IPV4 | IPV6 | IPV6_FIRST)`: one configures the platform default, while the other creates a specific policy object.

## 8. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Passing only `IPV4_FIRST` or `IPV6_FIRST` | No address family requested; factory rejects it. | Enable at least `IPV4` or `IPV6`. |
| Enabling both FIRST bits | Conflicting orderings; factory rejects it. | Choose one ordering or system order. |
| Using `+` to combine flags | Addition does not clearly convey bitmask semantics and breaks on duplicate flags. | Use bitwise OR `|`. |
| Using `==` to check one flag in a mask | Fails to detect the flag when multiple bits are set. | Use bitwise AND `&`. |
| Thinking `of(...)` performs a lookup | Leads to designing network waits at the wrong stage. | Apply the policy later inside `lookupByName`. |
| Assuming FIRST is meaningful with only one family | Misinterprets ordering. | Understand that an ordering flag does not synthesize addresses from the other family. |
| Hardcoding obscure mask numbers | Code becomes hard to maintain. | Combine named constants. |
| Using undocumented bits outside the public API | Relies on unguaranteed behavior. | Use only the four documented flags. |

## 9. Checklist and Self-Assessment Questions

Before using a policy, verify:

- [ ] At least one of `IPV4` or `IPV6` is enabled.
- [ ] `IPV4_FIRST` and `IPV6_FIRST` are not enabled simultaneously.
- [ ] Flags are combined using bitwise OR.
- [ ] Flags are read using bitwise AND.
- [ ] The resolver filters address families correctly before returning results.
- [ ] The resolver honors FIRST ordering or system order.
- [ ] Tests cover both valid cases and `IllegalArgumentException`.

Self-assessment questions:

1. Why is `LookupPolicy.of(0)` invalid?
2. Which mask requests both IPv4 and IPv6 while preferring IPv6?
3. Why is `IPV4 | IPV6 | IPV4_FIRST | IPV6_FIRST` rejected?
4. Can you create an IPv4-only policy combined with `IPV6_FIRST`? What happens to the result order?
5. Does `characteristics()` perform a name lookup?
6. Why should you not use `flags == LookupPolicy.IPV4` to test the IPv4 bit?

**Takeaway:** `LookupPolicy.of(int)` accepts a bitmask with at least one address family flag (`IPV4` or `IPV6`), and must not contain both ordering flags (`IPV4_FIRST`, `IPV6_FIRST`). Three address-family choices combined with three ordering choices yield nine valid combinations. Use named constants to build the mask, then pass the policy into `lookupByName` so the resolver filters and orders addresses.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolver.LookupPolicy` – `of(int)` and `characteristics()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html).
- [Java SE 26: Constant Field Values – IPV4, IPV6, IPV4_FIRST, IPV6_FIRST values](https://docs.oracle.com/en/java/javase/26/docs/api/constant-values.html).
- [Java SE 26: `InetAddressResolver` – `lookupByName` contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
