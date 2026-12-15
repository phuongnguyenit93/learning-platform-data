# `lookupByAddress(byte[])`: Reverse Lookup with 4- or 16-Byte Lengths and Network Byte Order

> **Scope:** **Resolver SPI** chapter in `JAVA_VERSION_JAVA18`, originating from **JEP 418 – Internet-Address Resolution SPI** (Java 18). This lesson explains the reverse lookup contract of `java.net.spi.InetAddressResolver` under the API still supported on modern JDKs: accepting an IP address as bytes, returning a hostname, and accurately distinguishing data errors from not-found errors. To verify behavior on your current JDK, the examples use only public APIs available since Java 18.

## 1. What Is Reverse Lookup?

**Forward lookup** translates **hostname → IP address**:

~~~text
api.lab.invalid ──lookupByName──▶ 192.0.2.42
~~~

**Reverse lookup** translates **IP address → hostname**:

~~~text
192.0.2.42 ──lookupByAddress──▶ api.lab.invalid
~~~

In traditional DNS, reverse lookup typically relies on **PTR** records. With the Resolver SPI, the mapping source can be DNS, internal configuration data, a service discovery system, or a fixed table for testing. The API does not require contacting DNS.

JEP 418 allows implementing `InetAddressResolver` via `InetAddressResolverProvider` so `InetAddress` uses the application's resolver JVM-wide. The interface has two lookup directions:

~~~java
// Excerpt of the two method signatures of java.net.spi.InetAddressResolver:
Stream<InetAddress> lookupByName(
        String host, InetAddressResolver.LookupPolicy policy)
        throws UnknownHostException;

String lookupByAddress(byte[] addr)
        throws UnknownHostException;
~~~

These are **illustrative method signatures** (the actual interface is already in `java.base`; no need to redeclare it). This lesson focuses on the second method:

~~~java
String lookupByAddress(byte[] addr) throws UnknownHostException;
~~~

Typical call flow when the resolver is integrated:

~~~text
InetAddress (needs the hostname for an IP)
           │
           ▼
InetAddressResolver.lookupByAddress(byte[] addr)
           │
           ├── Success: hostname String
           └── Failure:
                 ├── NullPointerException     (addr == null)
                 ├── IllegalArgumentException (length other than 4/16)
                 └── UnknownHostException     (valid IP, but no name)
~~~

## 2. Input, Output, and Three Error Categories Contract

The Javadoc of `InetAddressResolver.lookupByAddress` specifies:

| Scenario | Correct Result |
|---|---|
| `addr` contains **4 bytes**, maps to a hostname | Return the `String` hostname corresponding to the IPv4 address. |
| `addr` contains **16 bytes**, maps to a hostname | Return the `String` hostname corresponding to the IPv6 address. |
| Valid length, but no hostname found | Throw `UnknownHostException`. |
| Array of length 0, 3, 5, 15, 17 bytes… | Throw `IllegalArgumentException`. |
| `addr == null` | Throw `NullPointerException`. |

**Two things to remember:**

1. **Valid IP length and finding a hostname are two separate issues.** Any 4-byte address has a valid IPv4 structure, but may have no reverse lookup record. In that case, the right error is `UnknownHostException`.
2. **Do not mix input data errors with name resolution errors.** `IllegalArgumentException` signals that the array is not a 4- or 16-byte IP address. `UnknownHostException` signals that the array has a valid IP length, but the resolver found no corresponding hostname.

Input validation should occur at the **start of the method**, before querying the data source:

~~~java
Objects.requireNonNull(addr, "addr");
if (addr.length != 4 && addr.length != 16) {
    throw new IllegalArgumentException(
            "IP address must contain 4 or 16 bytes");
}
~~~

Do not return `null`, an empty string, or a textual IP address such as `"192.0.2.42"` to pretend reverse resolution succeeded when **no** hostname exists. If no mapping is found, throw `UnknownHostException`; the caller will decide whether to display the IP or an appropriate message.

## 3. Network Byte Order: Decoding Each Byte Correctly

### 3.1. IPv4 Is Always 4 Bytes

Network byte order places the most significant byte first: `addr[0]` is the first octet of the IPv4 address. For example:

| Order | `addr[0]` | `addr[1]` | `addr[2]` | `addr[3]` |
|---|---:|---:|---:|---:|
| Unsigned decimal | 192 | 0 | 2 | 42 |
| Hex | `C0` | `00` | `02` | `2A` |

These bytes represent IPv4 **`192.0.2.42`**, from the IP range reserved for documentation.

In Java, the `byte` type is signed, ranging from `-128` to `127`. Thus, byte `0xC0` (192 unsigned) has the Java representation `(byte) 192`, which prints as `-64` as a signed integer:

~~~java
byte[] ipv4 = {(byte) 192, 0, 2, 42};

// When displaying as unsigned octets:
for (byte part : ipv4) {
    System.out.println(Byte.toUnsignedInt(part));
}
// 192, 0, 2, 42
~~~

This **does not** alter the address bits. When comparing raw IP arrays, use `Arrays.equals` or a key that compares by **content**; `byteArray1 == byteArray2` only compares array references.

If you need to construct a 32-bit value for custom processing, handle each byte as unsigned and in the proper position:

~~~java
long unsignedIpv4 =
        ((long) (ipv4[0] & 0xff) << 24)
        | ((long) (ipv4[1] & 0xff) << 16)
        | ((long) (ipv4[2] & 0xff) << 8)
        | (ipv4[3] & 0xffL);
~~~

Here the `& 0xff` operator prevents **sign extension** from corrupting the result. However, for plain reverse lookup, you usually do not need to convert the array to an integer: keeping `byte[]` makes it easier to avoid endianness bugs.

### 3.2. IPv6 Is Always 16 Bytes

An IPv6 address is 128 bits = 16 bytes, split into eight 16-bit groups when displayed as text. Example **`2001:db8::2a`**:

~~~text
Displayed IPv6: 2001:0db8:0000:0000:0000:0000:0000:002a

16 bytes (hex):
20 01  0d b8  00 00  00 00  00 00  00 00  00 00  00 2a
│             │                                        │
└── 2001      └── 0000                    ... ────────┘
~~~

Using a Java array:

~~~java
byte[] ipv6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0,
        0, 0, 0, 0,
        0, 0, 0, 0x2a
};
~~~

The two text forms `2001:db8::2a` and `2001:0db8:0:0:0:0:0:002a` differ only in formatting; they share the same 16 bytes. The `lookupByAddress` API accepts **raw bytes**, so you do not have to parse colons or `::` compression rules yourself.

**Be careful:** Each two-byte group is always in network byte order. Do not swap byte order because the machine runs on a little-endian architecture. For example, `20 01` represents the first group `2001`, not `0120`.

### 3.3. Difference from `InetAddress.getByAddress(byte[])`

Both share "ByAddress", yet have **different contracts**:

| Method | Purpose | On Wrong-Length Array |
|---|---|---|
| `InetAddressResolver.lookupByAddress(byte[])` | Looks up hostname from IP; may use a custom resolver. | `IllegalArgumentException`. |
| `InetAddress.getByAddress(byte[])` | Creates an `InetAddress` object from raw IP; **no reverse lookup**. | `UnknownHostException` per this factory's contract. |

With valid-length data:

~~~java
byte[] raw = {(byte) 192, 0, 2, 42};
InetAddress ip = InetAddress.getByAddress(raw);

System.out.println(ip.getHostAddress()); // 192.0.2.42
~~~

The snippet above only constructs and prints the address. It **does not prove** that `lookupByAddress` or a DNS reverse lookup ran. `getHostName()` can perform a reverse lookup if the object does not yet have a hostname assigned; `getCanonicalHostName()` attempts to determine the fully qualified name via the resolver. However, high-level APIs have extra logic and may return the textual IP itself if no name can be determined.

## 4. Standalone Java 18+ Example: Reverse Mapping Both IPv4 and IPv6

The following example implements `InetAddressResolver` directly to test the contract with deterministic data. Two simulated hostnames use the `.invalid` domain and documentation addresses:

- IPv4 `192.0.2.42` ↔ `service4.lab.invalid`.
- IPv6 `2001:db8::2a` ↔ `service6.lab.invalid`.

Save as `ReverseLookupDemo.java`:

~~~java
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Arrays;
import java.util.HexFormat;
import java.util.Objects;
import java.util.stream.Stream;

public class ReverseLookupDemo {
    private static final String HOST4 = "service4.lab.invalid";
    private static final String HOST6 = "service6.lab.invalid";

    private static final byte[] IP4 = {(byte) 192, 0, 2, 42};
    private static final byte[] IP6 = {
            0x20, 0x01, 0x0d, (byte) 0xb8,
            0, 0, 0, 0,
            0, 0, 0, 0,
            0, 0, 0, 0x2a
    };

    static final class DemoResolver implements InetAddressResolver {
        @Override
        public String lookupByAddress(byte[] addr)
                throws UnknownHostException {
            // Check null before reading array length.
            Objects.requireNonNull(addr, "addr");
            if (addr.length != 4 && addr.length != 16) {
                throw new IllegalArgumentException(
                        "IP address must be 4 or 16 bytes");
            }

            // Arrays.equals compares byte-by-byte values.
            if (Arrays.equals(addr, IP4)) {
                return HOST4;
            }
            if (Arrays.equals(addr, IP6)) {
                return HOST6;
            }

            // Valid address length, but no mapping exists.
            throw new UnknownHostException(
                    "No hostname for raw IP "
                            + HexFormat.of().formatHex(addr));
        }

        @Override
        public Stream<InetAddress> lookupByName(
                String host, LookupPolicy policy)
                throws UnknownHostException {
            // Provide minimal forward lookup so the example is self-contained.
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            int flags = policy.characteristics();
            if (HOST4.equalsIgnoreCase(host)
                    && (flags & LookupPolicy.IPV4) != 0) {
                return Stream.of(InetAddress.getByAddress(HOST4, IP4));
            }
            if (HOST6.equalsIgnoreCase(host)
                    && (flags & LookupPolicy.IPV6) != 0) {
                return Stream.of(InetAddress.getByAddress(HOST6, IP6));
            }
            throw new UnknownHostException(
                    "No suitable address for " + host);
        }
    }

    private static void show(DemoResolver resolver, byte[] raw) {
        String input = raw == null
                ? "null"
                : HexFormat.of().formatHex(raw);
        try {
            System.out.println(input + " -> "
                    + resolver.lookupByAddress(raw));
        } catch (UnknownHostException
                | IllegalArgumentException
                | NullPointerException e) {
            System.out.println(input + " -> "
                    + e.getClass().getSimpleName()
                    + ": " + e.getMessage());
        }
    }

    public static void main(String[] args) {
        DemoResolver resolver = new DemoResolver();

        show(resolver, IP4); // IPv4 finds hostname
        show(resolver, IP6); // IPv6 finds hostname

        // Valid length, but no hostname.
        show(resolver, new byte[] {(byte) 192, 0, 2, 43});

        // Neither IPv4 nor IPv6 data.
        show(resolver, new byte[] {1, 2, 3});

        // Null argument.
        show(resolver, null);
    }
}
~~~

Compile and run with **JDK 18 or later**:

~~~shell
javac ReverseLookupDemo.java
java ReverseLookupDemo
~~~

Sample output:

~~~text
c000022a -> service4.lab.invalid
20010db800000000000000000000002a -> service6.lab.invalid
c000022b -> UnknownHostException: No hostname for raw IP c000022b
010203 -> IllegalArgumentException: IP address must be 4 or 16 bytes
null -> NullPointerException: addr
~~~

Explanation:

- `c000022a` is the four bytes `C0 00 02 2A`, equivalent to `192.0.2.42`.
- The second hex string has **32 digits** = 16 bytes, equivalent to `2001:db8::2a`.
- `c000022b` still has 4 bytes, but no mapping; it must throw a **hostname not found** error rather than a length error.
- Array `01 02 03` has only 3 bytes; reports `IllegalArgumentException` immediately before querying.
- `null` must be handled separately with `NullPointerException`.

The code calls `DemoResolver.lookupByAddress` **directly**, so it does not register a provider, does not depend on DNS, and does not depend on `InetAddress` caching. Implementing `lookupByName` in the example is required because `InetAddressResolver` demands both methods, and it also provides a consistent bidirectional mapping for the demo data.

## 5. Bringing Reverse Lookup into a Real Resolver: Proper Fallback

If a custom resolver only owns certain internal addresses, the proper approach is to handle them first, then **delegate** remaining addresses to the built-in resolver obtained from `InetAddressResolverProvider.Configuration`.

Illustrative structure:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    InetAddressResolver builtIn = configuration.builtinResolver();

    return new InetAddressResolver() {
        @Override
        public String lookupByAddress(byte[] addr)
                throws UnknownHostException {
            Objects.requireNonNull(addr, "addr");
            if (addr.length != 4 && addr.length != 16) {
                throw new IllegalArgumentException("Invalid IP length");
            }

            if (Arrays.equals(addr, INTERNAL_IP)) {
                return INTERNAL_HOST;
            }
            return builtIn.lookupByAddress(addr);
        }

        @Override
        public Stream<InetAddress> lookupByName(
                String host, LookupPolicy policy)
                throws UnknownHostException {
            if (isInternalHost(host)) {
                return lookupInternalAddresses(host, policy);
            }
            return builtIn.lookupByName(host, policy);
        }
    };
}
~~~

This is a **design pattern**, not a standalone program: `INTERNAL_IP`, `INTERNAL_HOST`, `isInternalHost`, and `lookupInternalAddresses` must be defined by the application. A complete standalone runnable implementation is in Section 4.

Do not use the following as a fallback inside `lookupByAddress`:

~~~java
// Do not use as a fallback inside the active resolver itself:
return InetAddress.getByAddress(addr).getCanonicalHostName();
~~~

`InetAddress.getByAddress(addr)` itself **does not perform a reverse lookup**, whereas `getCanonicalHostName()` can go through the JVM-wide resolver, loop back into the currently running `lookupByAddress`, and cause **recursion**. Instead of calling through `InetAddress`, call `configuration.builtinResolver().lookupByAddress(addr)` directly.

Similarly, a name returned by reverse lookup is not guaranteed to forward-resolve back to the original IP. If an application requires bidirectional confirmation, perform deliberate verification and handle discrepancies. Keep in mind an IP can have multiple hostnames, whereas `lookupByAddress` returns only **one String**.

### Do Not Equate Reverse Lookup with Identity Verification

Names returned by a resolver can be influenced by DNS configuration or internal data. Therefore, do not use reverse lookup results as sole proof of server identity, access rights, or connection trustworthiness. For secure protocols, still authenticate using proper mechanisms, such as verifying the authenticated identity in TLS.

## 6. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Checking `addr.length == 4` and forgetting IPv6 | 16-byte IPv6 addresses are rejected. | Accept **4 or 16 bytes**. |
| Treating negative `byte` values as corrupted data | Addresses with octets from 128 to 255 are misread. | Keep bits intact; when unsigned values are needed, use `Byte.toUnsignedInt`. |
| Swapping bytes per CPU architecture | Looks up the wrong address. | Input IP bytes are already in **network byte order**. |
| Comparing `addr == KNOWN_IP` | Two arrays with equal content are treated as different. | Use `Arrays.equals(addr, KNOWN_IP)`. |
| Returning `null` or a fake name when unmapped | Hard to diagnose, breaks the name resolution contract. | Throw `UnknownHostException`. |
| Throwing `UnknownHostException` for a 3-byte array | Masks invalid input data. | Throw `IllegalArgumentException`. |
| Calling `getCanonicalHostName()` to fall back inside the resolver | Can create a recursive loop. | Call the built-in resolver via `Configuration.builtinResolver()`. |
| Assuming `getByAddress(byte[])` already did a reverse lookup | False-positive tests. | Call `lookupByAddress` directly or test the integration layer explicitly. |

**Note on integration testing:** `InetAddress` uses a JVM-wide resolver and has its own name resolution mechanics. When changing provider registration or cache data, test in a fresh JVM process to avoid drawing wrong conclusions from already-initialized state.

## 7. Contract Verification Checklist

| Test Case | Expectation |
|---|---|
| 4-byte IPv4 array, mapped | Returns the correct hostname. |
| 16-byte IPv6 array, mapped | Returns the correct hostname. |
| 4-byte array without mapping | `UnknownHostException`. |
| 16-byte array without mapping | `UnknownHostException`. |
| 0, 3, 5, 15, 17-byte arrays | `IllegalArgumentException`. |
| `null` | `NullPointerException`. |
| Array containing negative Java byte values | Still matches the IP bits properly. |
| Two arrays with different references but identical bytes | Receives the same mapping result. |
| Returned hostname cannot be forward-resolved | Have rules to handle it when bidirectional verification is needed. |
| Address outside custom set | Falls back properly to the built-in resolver if designed to do so. |

You can also add a check verifying **the input array is not mutated**, since the caller may reuse it. If storing `byte[]` as in-memory data or cache keys, consider defensive copying and content-based key comparison to avoid bugs if the array changes after insertion into the data structure.

## 8. Self-Assessment Questions

1. For raw IP `{(byte) 192, 0, 2, 42}`, why does the first element print as `-64` while the actual IP remains `192.0.2.42`?
2. Which two different exception types must `new byte[] {1, 2, 3}` and `new byte[] {(byte) 192, 0, 2, 43}` produce?
3. Why must you not reverse the byte order when receiving an IP address on a little-endian machine?
4. When can `InetAddress.getByAddress(byte[])` succeed while `lookupByAddress(byte[])` still throws `UnknownHostException`?
5. Why should you not call `getCanonicalHostName()` from inside a `lookupByAddress` implementation to handle fallback?
6. Is a hostname returned by reverse lookup enough to prove that the server at that IP is trustworthy? If not, how should it be verified?

**Key takeaway:** `lookupByAddress(byte[])` takes **4 bytes for IPv4 or 16 bytes for IPv6 in network byte order**, returns a hostname `String` if found, throws `UnknownHostException` if unmapped, `IllegalArgumentException` on invalid length, and `NullPointerException` if the array is `null`. This is the public Resolver SPI contract since Java 18, still applicable on modern JDKs.

## References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 25: `InetAddressResolver` – `lookupByAddress(byte[])`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 25: `InetAddressResolverProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 25: `InetAddress` – `getByAddress`, `getHostName`, `getCanonicalHostName`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html).
