# Checking Nulls, Invalid Address Lengths, and Unresolved Lookups

> **Scope:** **Resolver SPI** chapter of Java 18 (JEP 418). This lesson focuses on the error contract of `java.net.spi.InetAddressResolver` on modern JDKs: distinguishing `null` arguments, invalid-length IP address byte arrays, and structurally valid hostnames/IPs with no resolution results. These three situations have distinct exception types; implementations must report the right error so callers can handle them properly. Only supported public APIs are used.

## 1. Why Must We Distinguish the Three Error Categories?

The Resolver SPI allows the JDK to use a custom name resolver. The `InetAddressResolver` interface has two lookup directions:

~~~java
Stream<InetAddress> lookupByName(
        String host,
        InetAddressResolver.LookupPolicy lookupPolicy)
        throws UnknownHostException;

String lookupByAddress(byte[] addr)
        throws UnknownHostException;
~~~

- **Forward lookup:** hostname → one or more IP addresses.
- **Reverse lookup:** IP address as bytes → hostname.

When a lookup fails, not all causes are alike. For example:

| Situation | Meaning | Contract Exception |
|---|---|---|
| Caller passes `null` | Required argument is missing. | `NullPointerException` |
| IP array does not have 4 or 16 bytes | Data is not a valid IPv4/IPv6 representation per the API. | `IllegalArgumentException` |
| Structurally valid host/IP, yet no matching name or address found | Lookup yielded no result. | `UnknownHostException` |

Classification diagram:

~~~text
Resolver call
      │
      ▼
Is an argument null?
  ├── Yes ──▶ NullPointerException
  └── No
       │
       ▼
Is raw IP length valid? (lookupByAddress only)
  ├── No  ──▶ IllegalArgumentException
  └── Yes
       │
       ▼
Matching resolution result exists?
  ├── No  ──▶ UnknownHostException
  └── Yes ──▶ Result per contract
~~~

The key point is that `NullPointerException` and `IllegalArgumentException` report **input** errors, whereas `UnknownHostException` reports that the resolver found no result. Do not collapse all of them into one generic exception, do not return `null`, and do not return an empty stream to mask a failed lookup.

## 2. Null Arguments: NullPointerException

The Resolver SPI Javadoc specifies that required arguments must not be `null`:

- `lookupByName(host, lookupPolicy)`: neither `host` nor `lookupPolicy` may be `null`.
- `lookupByAddress(addr)`: `addr` must not be `null`.

Examples:

~~~java
resolver.lookupByName(null, policy); // NullPointerException
resolver.lookupByName("api.example.test", null); // NullPointerException
resolver.lookupByAddress(null); // NullPointerException
~~~

Implementations should check for `null` at the start of each method:

~~~java
Objects.requireNonNull(host, "host");
Objects.requireNonNull(lookupPolicy, "lookupPolicy");
Objects.requireNonNull(addr, "addr");
~~~

Each method validates only its own parameters. There is no need to check `addr` in forward lookup or check `host` in reverse lookup.

### Why Validate Early?

1. **Clear error location:** the stack trace points to the resolver's input contract, not a comparison or array operation deep inside.
2. **Avoid querying data sources when arguments are already invalid:** prevents unnecessary DNS, database, or service discovery calls.
3. **Clear messages:** you can supply parameter names such as `"host"` or `"addr"` in the exception message.

`Objects.requireNonNull` belongs to `java.util.Objects`, a longstanding Java API still supported on modern JDKs:

~~~java
import java.util.Objects;

byte[] addr = Objects.requireNonNull(input, "addr");
~~~

Do not do this:

~~~java
if (addr == null) {
    return null; // Contract violation
}
~~~

`null` does not mean "hostname not found". It is an invalid argument and must be reported with `NullPointerException`.

## 3. Invalid Address Length: IllegalArgumentException

`lookupByAddress(byte[])` accepts an IP address as a byte array in **network byte order**:

- IPv4: exactly **4 bytes**.
- IPv6: exactly **16 bytes**.

Examples:

| Byte Array | Meaning | Length Check Result |
|---|---|---|
| `{(byte) 192, 0, 2, 10}` | IPv4 | Valid |
| 16 bytes of `2001:db8::10` | IPv6 | Valid |
| `{1, 2, 3}` | Only 3 bytes | `IllegalArgumentException` |
| `{1, 2, 3, 4, 5}` | 5 bytes | `IllegalArgumentException` |
| Empty array | 0 bytes | `IllegalArgumentException` |

A `null` array is handled first with `NullPointerException`; a non-null array of the wrong length is handled with `IllegalArgumentException`.

Validation pattern:

~~~java
static void validateAddress(byte[] addr) {
    Objects.requireNonNull(addr, "addr");

    if (addr.length != 4 && addr.length != 16) {
        throw new IllegalArgumentException(
                "IP address must contain exactly 4 or 16 bytes");
    }
}
~~~

Do not use `UnknownHostException` for wrong-length arrays. `UnknownHostException` means the lookup could not find a hostname, whereas a 3-byte array is not yet a valid IPv4/IPv6 address with which to begin a lookup.

### Distinguishing from InetAddress.getByAddress

An easily confused API is `InetAddress.getByAddress(byte[])`. The two methods have different contracts:

| API | Purpose | Invalid Length |
|---|---|---|
| `InetAddressResolver.lookupByAddress(byte[])` | Reverse-looks up an address to a hostname. | `IllegalArgumentException` |
| `InetAddress.getByAddress(byte[])` | Constructs an `InetAddress` object from raw bytes, no DNS lookup. | `UnknownHostException` |

Example:

~~~java
byte[] invalid = {1, 2, 3};

// InetAddress factory has its own exception contract:
InetAddress.getByAddress(invalid); // UnknownHostException

// Resolver SPI reports invalid argument length:
resolver.lookupByAddress(invalid); // IllegalArgumentException
~~~

Do not infer the Resolver SPI's exception from the `InetAddress` factory's exception. Read the exact Javadoc of the method you are implementing.

## 4. No Resolution Result: UnknownHostException

`UnknownHostException` is a checked exception in `java.net`, used when no corresponding address or hostname can be found.

### For Forward Lookup

`lookupByName(host, policy)` throws `UnknownHostException` when:

- The hostname is unknown to the resolver's data source.
- The hostname exists, but has no addresses belonging to the IP family requested by the policy.
- The resolution source cannot supply a matching address.

Example: the hostname has only IPv4, yet the caller requests IPv6 only. The existence of an IPv4 address does not make the result valid for an IPv6-only policy.

~~~java
if (matchingAddresses.isEmpty()) {
    throw new UnknownHostException(
            "No address matching lookup policy for " + host);
}
return matchingAddresses.stream();
~~~

Do not return `Stream.empty()` to indicate not found. The lookup contract requires an exception when no address is found. An empty stream makes it difficult for callers to distinguish "hostname does not exist" from an implementation that erroneously returns an empty result.

### For Reverse Lookup

`lookupByAddress(addr)` throws `UnknownHostException` when:

- The address is exactly 4 or 16 bytes, yet has no hostname mapping.
- The resolver queried its data source and found no hostname.
- The resolver cannot supply a name corresponding to that address.

~~~java
String host = reverseMap.get(addressKey);
if (host == null) {
    throw new UnknownHostException(
            "No hostname registered for the address");
}
return host;
~~~

Do not return `null`, an empty string, or an IP string to pretend reverse lookup succeeded. If an application wants to display the IP when no hostname exists, the caller can catch `UnknownHostException` and decide how to display it.

### Data Source Errors and Root Causes

If a resolver uses a database or service discovery, connection failures can cause a lookup to fail. The implementation should preserve cause information by attaching a cause when appropriate:

~~~java
try {
    return directory.lookup(host);
} catch (DirectoryUnavailableException e) {
    UnknownHostException failure =
            new UnknownHostException("Unable to resolve host: " + host);
    failure.initCause(e);
    throw failure;
}
~~~

This illustrates how to preserve a cause when mapping a data source error to a lookup error. Only translate errors when they genuinely mean the resolver cannot supply a result per contract; do not arbitrarily turn programming bugs like `NullPointerException` or `IllegalStateException` into `UnknownHostException`.

## 5. Java 18+ Example: A Resolver Demonstrating All Three Cases

The example uses a static mapping table to avoid depending on external DNS:

- `api.lab.invalid` ↔ IPv4 `192.0.2.10`.
- `api6.lab.invalid` ↔ IPv6 `2001:db8::10`.
- `missing.lab.invalid` has no mapping.
- Another valid-length address distinct from the two above also has no hostname.

Save as `ResolverErrorDemo.java`:

~~~java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;

public final class ResolverErrorDemo {
    private static final String HOST4 = "api.lab.invalid";
    private static final String HOST6 = "api6.lab.invalid";

    private static final byte[] IP4 = {(byte) 192, 0, 2, 10};
    private static final byte[] IP6 = {
            0x20, 0x01, 0x0d, (byte) 0xb8,
            0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10
    };

    private static InetAddress address(String host, byte[] raw) {
        try {
            // Construct object from bytes without performing DNS lookup.
            return InetAddress.getByAddress(host, raw);
        } catch (UnknownHostException impossible) {
            throw new AssertionError(impossible);
        }
    }

    private static final InetAddress ADDR4 = address(HOST4, IP4);
    private static final InetAddress ADDR6 = address(HOST6, IP6);

    static final class DemoResolver implements InetAddressResolver {
        @Override
        public Stream<InetAddress> lookupByName(
                String host, LookupPolicy policy)
                throws UnknownHostException {
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            int flags = policy.characteristics();
            List<InetAddress> candidates;

            if (HOST4.equalsIgnoreCase(host)) {
                candidates = List.of(ADDR4);
            } else if (HOST6.equalsIgnoreCase(host)) {
                candidates = List.of(ADDR6);
            } else {
                throw new UnknownHostException("Unknown host: " + host);
            }

            List<InetAddress> matching = candidates.stream()
                    .filter(ip ->
                            (ip instanceof Inet4Address
                                    && (flags & LookupPolicy.IPV4) != 0)
                            || (ip instanceof Inet6Address
                                    && (flags & LookupPolicy.IPV6) != 0))
                    .toList();

            if (matching.isEmpty()) {
                throw new UnknownHostException(
                        "No address matching policy for " + host);
            }

            return matching.stream();
        }

        @Override
        public String lookupByAddress(byte[] addr)
                throws UnknownHostException {
            Objects.requireNonNull(addr, "addr");

            if (addr.length != 4 && addr.length != 16) {
                throw new IllegalArgumentException(
                        "IP address must contain 4 or 16 bytes");
            }

            if (Arrays.equals(addr, IP4)) {
                return HOST4;
            }
            if (Arrays.equals(addr, IP6)) {
                return HOST6;
            }

            throw new UnknownHostException(
                    "No hostname for the supplied IP address");
        }
    }

    private static void testForward(
            DemoResolver resolver, String host, LookupPolicy policy) {
        try (Stream<InetAddress> result =
                     resolver.lookupByName(host, policy)) {
            System.out.println("Forward OK: "
                    + result.map(InetAddress::getHostAddress).toList());
        } catch (NullPointerException e) {
            System.out.println("Forward NPE: " + e.getMessage());
        } catch (UnknownHostException e) {
            System.out.println("Forward UnknownHostException: "
                    + e.getMessage());
        }
    }

    private static void testReverse(
            DemoResolver resolver, byte[] addr) {
        try {
            System.out.println("Reverse OK: "
                    + resolver.lookupByAddress(addr));
        } catch (NullPointerException e) {
            System.out.println("Reverse NPE: " + e.getMessage());
        } catch (IllegalArgumentException e) {
            System.out.println("Reverse IAE: " + e.getMessage());
        } catch (UnknownHostException e) {
            System.out.println("Reverse UnknownHostException: "
                    + e.getMessage());
        }
    }

    public static void main(String[] args) {
        DemoResolver resolver = new DemoResolver();
        LookupPolicy ipv4 = LookupPolicy.of(LookupPolicy.IPV4);
        LookupPolicy ipv6 = LookupPolicy.of(LookupPolicy.IPV6);

        // Forward: success.
        testForward(resolver, HOST4, ipv4);

        // Forward: null argument.
        testForward(resolver, null, ipv4);

        // Forward: null policy.
        testForward(resolver, HOST4, null);

        // Forward: hostname not in table.
        testForward(resolver, "missing.lab.invalid", ipv4);

        // Forward: hostname exists, but policy disallows IPv4 family.
        testForward(resolver, HOST4, ipv6);

        // Reverse: success.
        testReverse(resolver, IP4);

        // Reverse: null.
        testReverse(resolver, null);

        // Reverse: invalid length.
        testReverse(resolver, new byte[] {1, 2, 3});

        // Reverse: valid length, but no hostname.
        testReverse(resolver, new byte[] {(byte) 192, 0, 2, 99});
    }
}
~~~

Compile and run with JDK 18 or later:

~~~shell
javac ResolverErrorDemo.java
java ResolverErrorDemo
~~~

Output will look like:

~~~text
Forward OK: [192.0.2.10]
Forward NPE: host
Forward NPE: policy
Forward UnknownHostException: Unknown host: missing.lab.invalid
Forward UnknownHostException: No address matching policy for api.lab.invalid
Reverse OK: api.lab.invalid
Reverse NPE: addr
Reverse IAE: IP address must contain 4 or 16 bytes
Reverse UnknownHostException: No hostname for the supplied IP address
~~~

The output shows that the three error categories are not interchangeable:

- `NullPointerException`: caller omitted a required argument.
- `IllegalArgumentException`: raw address length is neither 4 nor 16 bytes.
- `UnknownHostException`: input is structurally valid, yet no resolution result was found.

The example calls `DemoResolver` directly, verifying the implementation's contract without depending on a provider or `InetAddress` cache. For the JDK to use a custom resolver JVM-wide, supply it via an `InetAddressResolverProvider` and register the service per JEP 418.

## 6. Catching Exceptions on the Caller Side

Callers should catch the appropriate error type based on the next action:

~~~java
try {
    Stream<InetAddress> addresses =
            resolver.lookupByName(host, policy);
    // Consume stream here.
} catch (NullPointerException e) {
    // Fix input data or API call bug.
} catch (UnknownHostException e) {
    // Report unresolvable; try fallback source if design allows.
}
~~~

For reverse lookup:

~~~java
try {
    String host = resolver.lookupByAddress(rawAddress);
    System.out.println(host);
} catch (NullPointerException e) {
    // Null input: caller bug.
} catch (IllegalArgumentException e) {
    // Wrong raw IP length: check data.
} catch (UnknownHostException e) {
    // Valid IP, but no hostname.
}
~~~

In practice, `NullPointerException` and `IllegalArgumentException` typically indicate programming bugs or bad input data; do not automatically retry network calls with the same data. `UnknownHostException` may be a normal result when a name does not exist, or it may indicate the resolution source is temporarily unavailable; retry policies should rely on the cause and data source type, avoiding infinite retries.

Do not catch generic `Exception` and return `null` to let the caller continue. That erases the distinction between input errors, empty lookup results, and programming errors.

## 7. Error Contract Testing Checklist

| Method | Input | Expected Result |
|---|---|---|
| `lookupByName` | `host == null` | `NullPointerException` |
| `lookupByName` | `policy == null` | `NullPointerException` |
| `lookupByName` | Nonexistent hostname | `UnknownHostException` |
| `lookupByName` | Hostname has IPv4, yet policy is IPv6-only | `UnknownHostException` |
| `lookupByName` | Hostname has matching addresses | Stream containing addresses per policy |
| `lookupByAddress` | `addr == null` | `NullPointerException` |
| `lookupByAddress` | 0, 3, 5, 15, or 17-byte array | `IllegalArgumentException` |
| `lookupByAddress` | 4-byte array with mapping | Returns hostname |
| `lookupByAddress` | 16-byte array with mapping | Returns hostname |
| `lookupByAddress` | 4/16-byte array without mapping | `UnknownHostException` |

Test both IPv4 and IPv6, both mapped and unmapped addresses. For byte arrays, do not test only 3-byte arrays; include lengths 0, 5, 15, and 17 to make sure boundaries are checked properly.

## 8. Common Implementation Mistakes

| Mistake | Why It Is Wrong | How to Fix |
|---|---|---|
| Returning `null` when an argument is null | Masks contract violation. | Throw `NullPointerException`. |
| Throwing `UnknownHostException` for wrong-length arrays | Confuses structural error with missing hostname. | Throw `IllegalArgumentException`. |
| Returning `Stream.empty()` when no IP exists | Fails to report lookup failure per contract. | Throw `UnknownHostException`. |
| Returning empty string when reverse lookup has no name | Caller thinks resolution succeeded. | Throw `UnknownHostException`. |
| Catching all exceptions and returning default values | Loses root cause and hides bugs. | Preserve exact exception type and cause. |
| Calling `InetAddress.getByName()` inside the resolver for fallback | May recurse back into the resolver itself. | Use `Configuration.builtinResolver()`. |
| Applying `InetAddress.getByAddress` contract to SPI | The two APIs have different exceptions. | Read the Javadoc of the exact method. |

## 9. Self-Assessment Questions

1. Why must `lookupByAddress(null)` throw `NullPointerException` rather than `UnknownHostException`?
2. Which two exceptions must a 3-byte array and an unmapped 4-byte array produce?
3. If a hostname has IPv4 yet the policy requests only IPv6, should the resolver return an empty stream or throw an exception?
4. Why can `InetAddress.getByAddress(new byte[] {1, 2, 3})` and `resolver.lookupByAddress(new byte[] {1, 2, 3})` throw two different exception types?
5. When a resolver's data source encounters a connection error, why is it important to keep the cause inside `UnknownHostException`?
6. When should a caller retry `UnknownHostException`, and why should it not retry `NullPointerException` or `IllegalArgumentException`?

**Takeaway:** Classify errors according to the contract: `null` argument → `NullPointerException`; reverse lookup array length not 4 or 16 bytes → `IllegalArgumentException`; no matching resolution result → `UnknownHostException`. Preserving this distinction makes resolvers easy to test, allows callers to handle errors properly, and keeps data source failures diagnosable.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolver` – lookup and exception contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 26: `InetAddress` – `getByAddress` and `UnknownHostException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html).
- [Java SE 26: `UnknownHostException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/UnknownHostException.html).
- [Java SE 26: `Objects.requireNonNull`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Objects.html).
