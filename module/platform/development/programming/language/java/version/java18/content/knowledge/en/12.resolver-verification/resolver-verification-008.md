# Testing Successful Reverse Lookups, Unmapped Addresses, and Invalid Byte-Length Addresses

## 1. Objective and Contract to Verify

Java 18 introduced the **Internet-Address Resolution SPI** under JEP 418. On modern JDKs, `InetAddress` delegates name and address resolution to the system-wide resolver; applications can replace the built-in resolver with an `InetAddressResolverProvider` implementation.

This lesson focuses on the method:

```java
String lookupByAddress(byte[] addr) throws UnknownHostException;
```

This is a reverse lookup: it takes raw IP bytes and returns the corresponding hostname. The JDK 25 contract specifies:

- `addr` uses **network byte order**: the highest-order byte is at `addr[0]`.
- IPv4 must be exactly 4 bytes.
- IPv6 must be exactly 16 bytes.
- If no hostname is found for a valid address, throw `UnknownHostException`.
- If the length is neither 4 nor 16, throw `IllegalArgumentException`.
- If `addr == null`, throw `NullPointerException`.

You must test three outcome groups separately: name found, valid address without a name, and structurally invalid input. Do not collapse them into one generic error because each case has a distinct meaning for callers.

## 2. Fixed Test Dataset

Use documentation-reserved addresses:

| Case | IP Bytes | Expected Result |
| --- | --- | --- |
| IPv4 with hostname | `192.0.2.42` | `api.reverse.qa.invalid` |
| IPv6 with hostname | `2001:db8::42` | `db.reverse.qa.invalid` |
| Valid IPv4 without hostname | `192.0.2.99` | `UnknownHostException` |
| Valid IPv6 without hostname | `2001:db8::99` | `UnknownHostException` |
| Byte array of wrong length | 0, 3, 5, 15, or 17 bytes | `IllegalArgumentException` |
| Null argument | `null` | `NullPointerException` |

The `.invalid` domain is reserved; `192.0.2.0/24` and `2001:db8::/32` are ranges reserved for documentation. The test requires no public DNS or connections to real endpoints.

A structurally valid IP does not necessarily have a hostname. A 4- or 16-byte length only establishes that the value is a valid IPv4/IPv6 representation; the resolver must still locate a matching record before returning a name.

## 3. Resolver for Reverse Lookup and Forward Confirmation

Project structure:

```text
reverse-lookup-contract/
  src/demo/resolver/
    ReverseFixtureResolver.java
    ReverseFixtureProvider.java
    ReverseLookupCheck.java
  resources/META-INF/services/
    java.net.spi.InetAddressResolverProvider
```

Create `src/demo/resolver/ReverseFixtureResolver.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class ReverseFixtureResolver implements InetAddressResolver {
    private static final String PREFIX = "demo.reverse.fixture.";
    private static final String IPV4_HOST = "api.reverse.qa.invalid";
    private static final String IPV6_HOST = "db.reverse.qa.invalid";

    private static final byte[] IPV4 = {(byte) 192, 0, 2, 42};
    private static final byte[] IPV6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x42
    };

    private final boolean publishMetrics;
    private final AtomicInteger reverseCount = new AtomicInteger();
    private final AtomicInteger forwardCount = new AtomicInteger();

    public ReverseFixtureResolver() {
        this(false);
    }

    ReverseFixtureResolver(boolean publishMetrics) {
        this.publishMetrics = publishMetrics;
    }

    private void publish(String key, int value) {
        if (publishMetrics) {
            System.setProperty(PREFIX + key, Integer.toString(value));
        }
    }

    @Override
    public String lookupByAddress(byte[] addr) throws UnknownHostException {
        Objects.requireNonNull(addr, "addr");

        // Validate length before comparing address bytes.
        if (addr.length != 4 && addr.length != 16) {
            throw new IllegalArgumentException(
                    "IP address must contain 4 or 16 bytes");
        }

        publish("reverse.count", reverseCount.incrementAndGet());

        if (Arrays.equals(addr, IPV4)) {
            return IPV4_HOST;
        }
        if (Arrays.equals(addr, IPV6)) {
            return IPV6_HOST;
        }

        throw new UnknownHostException(
                "No hostname for address " + Arrays.toString(addr));
    }

    @Override
    public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
            throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");
        publish("forward.count", forwardCount.incrementAndGet());

        String normalized = host.toLowerCase(Locale.ROOT);
        byte[] address;

        if (IPV4_HOST.equals(normalized)) {
            if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                throw new UnknownHostException(host);
            }
            address = IPV4;
        } else if (IPV6_HOST.equals(normalized)) {
            if ((policy.characteristics() & LookupPolicy.IPV6) == 0) {
                throw new UnknownHostException(host);
            }
            address = IPV6;
        } else {
            throw new UnknownHostException(host);
        }

        // Do not call resolver again: construct directly from fixture bytes.
        return Stream.of(InetAddress.getByAddress(host, address));
    }
}
```

The resolver validates length first, then looks up the mapping. Because of this ordering, a 3-byte array always produces `IllegalArgumentException`; it is never mistaken for a valid address lacking a hostname.

`lookupByName` is also implemented because `InetAddress.getCanonicalHostName()` performs a forward verification step: after the resolver returns a hostname for an IP, `InetAddress` resolves that hostname forward and verifies that it yields the original address. This step helps prevent inconsistent reverse mappings.
## 4. Registering the Resolver for Testing via InetAddress

Create `src/demo/resolver/ReverseFixtureProvider.java`:

```java
package demo.resolver;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Objects;

public final class ReverseFixtureProvider extends InetAddressResolverProvider {
    private static final String PREFIX = "demo.reverse.fixture.";

    public ReverseFixtureProvider() {
        System.setProperty(PREFIX + "provider.constructed", "true");
    }

    @Override
    public String name() {
        return "reverse-lookup-fixture";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        System.setProperty(PREFIX + "provider.get.count", "1");
        return new ReverseFixtureResolver(true);
    }
}
```

Create a service descriptor without a file extension:

```text
resources/META-INF/services/java.net.spi.InetAddressResolverProvider
```

File contents:

```text
demo.resolver.ReverseFixtureProvider
```

The descriptor must sit at the root of the classpath output under `META-INF/services`. In a JAR, this path must likewise be at the archive root. The lesson uses a classpath directory to keep focus on the reverse-lookup contract; JAR packaging uses the exact same service descriptor.

## 5. Directly Testing the lookupByAddress Contract

Create `src/demo/resolver/ReverseLookupCheck.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;

public final class ReverseLookupCheck {
    private static final String PREFIX = "demo.reverse.fixture.";

    private static final byte[] IPV4 = {(byte) 192, 0, 2, 42};
    private static final byte[] IPV6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x42
    };
    private static final byte[] UNKNOWN_IPV4 = {
        (byte) 192, 0, 2, 99
    };
    private static final byte[] UNKNOWN_IPV6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x63
    };

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static void expectUnknown(
            ReverseFixtureResolver resolver, byte[] address) {
        try {
            resolver.lookupByAddress(address);
            throw new AssertionError(
                    "Must throw UnknownHostException for unmapped address");
        } catch (UnknownHostException expected) {
            // Expected outcome.
        }
    }

    private static void expectIllegalLength(
            ReverseFixtureResolver resolver, byte[] address, int length) {
        try {
            resolver.lookupByAddress(address);
            throw new AssertionError(
                    "Must throw IllegalArgumentException for length=" + length);
        } catch (IllegalArgumentException expected) {
            // Expected outcome.
        } catch (UnknownHostException unexpected) {
            throw new AssertionError(
                    "Invalid length must be detected before lookup", unexpected);
        }
    }

    private static void expectNull(ReverseFixtureResolver resolver) {
        try {
            resolver.lookupByAddress(null);
            throw new AssertionError("addr=null must throw NullPointerException");
        } catch (NullPointerException expected) {
            // Expected outcome.
        } catch (UnknownHostException unexpected) {
            throw new AssertionError(
                    "NullPointerException must be detected before lookup",
                    unexpected);
        }
    }

    private static void expectUnknownFacade(
            InetAddress address, String expectedLiteral) {
        String actual = address.getCanonicalHostName();
        require(expectedLiteral.equals(actual),
                "When reverse lookup fails, facade must return IP literal; actual="
                        + actual);
    }

    public static void main(String[] args) throws Exception {
        ReverseFixtureResolver resolver = new ReverseFixtureResolver();

        // A. Successful reverse lookup for IPv4 and IPv6.
        require("api.reverse.qa.invalid".equals(
                        resolver.lookupByAddress(IPV4)),
                "Wrong IPv4 hostname");
        require("db.reverse.qa.invalid".equals(
                        resolver.lookupByAddress(IPV6)),
                "Wrong IPv6 hostname");

        // B. Valid-length address without a hostname.
        expectUnknown(resolver, UNKNOWN_IPV4);
        expectUnknown(resolver, UNKNOWN_IPV6);

        // C. Length other than 4 or 16 bytes.
        for (int length : new int[] {0, 3, 5, 15, 17}) {
            expectIllegalLength(resolver, new byte[length], length);
        }

        // D. Null argument.
        expectNull(resolver);

        // E. InetAddress.getByAddress has its own contract: wrong length throws UnknownHostException.
        try {
            InetAddress.getByAddress(new byte[3]);
            throw new AssertionError(
                    "InetAddress.getByAddress must reject wrong-length byte array");
        } catch (UnknownHostException expected) {
            // Differs from resolver SPI's IllegalArgumentException.
        }

        System.out.println("PASS: IPv4 reverse mapping");
        System.out.println("PASS: IPv6 reverse mapping");
        System.out.println("PASS: valid address without hostname");
        System.out.println("PASS: invalid address lengths");
        System.out.println("PASS: null address");
        System.out.println("PASS: InetAddress.getByAddress invalid length contract");

        // E. Test InetAddress facade with registered resolver.
        // getByAddress(byte[]) creates an object from raw bytes without reverse lookup.
        InetAddress known = InetAddress.getByAddress(IPV4);
        String canonical = known.getCanonicalHostName();
        require("api.reverse.qa.invalid".equals(canonical),
                "getCanonicalHostName must return verified hostname: "
                        + canonical);

        // F. Facade does not throw UnknownHostException to caller.
        // When the resolver finds no name, getCanonicalHostName returns IP literal.
        InetAddress unknown = InetAddress.getByAddress(UNKNOWN_IPV4);
        expectUnknownFacade(unknown, unknown.getHostAddress());

        require("true".equals(
                        System.getProperty(PREFIX + "provider.constructed")),
                "InetAddress did not instantiate provider");
        require("1".equals(
                        System.getProperty(PREFIX + "provider.get.count")),
                "InetAddress did not install resolver from provider");
        require("2".equals(
                        System.getProperty(PREFIX + "reverse.count")),
                "Facade must perform two reverse lookups");
        require("1".equals(
                        System.getProperty(PREFIX + "forward.count")),
                "Successful reverse must include forward confirmation");

        System.out.println("PASS: InetAddress.getCanonicalHostName reverse success");
        System.out.println("PASS: InetAddress fallback to textual IP");
        System.out.println("PASS: provider installed and forward-confirmed");
    }
}
```

Direct tests call `ReverseFixtureResolver.lookupByAddress` to assert the exact exceptions specified by the contract. Facade tests use `InetAddress.getByAddress(byte[])` to construct IP objects without a pre-attached hostname, then call `getCanonicalHostName()` to trigger the system-wide resolver.
## 6. Compiling and Running on JDK 18+

Each run requires a fresh JVM so the provider is discovered cleanly and counters start empty. From the `reverse-lookup-contract` directory, run on Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "out","out/META-INF/services" | Out-Null
javac --release 18 -d out src/demo/resolver/ReverseFixtureResolver.java src/demo/resolver/ReverseFixtureProvider.java src/demo/resolver/ReverseLookupCheck.java

$descriptor = "out/META-INF/services/java.net.spi.InetAddressResolverProvider"
$contents = "demo.resolver.ReverseFixtureProvider" + [Environment]::NewLine
[System.IO.File]::WriteAllText($descriptor, $contents, [System.Text.UTF8Encoding]::new($false))

java -Djava.net.preferIPv4Stack=true -cp out demo.resolver.ReverseLookupCheck
```

Create the descriptor as UTF-8 without BOM. This is compatible with Windows PowerShell 5.1; `Set-Content -Encoding UTF8` on that version can write a BOM.

On Bash/Linux/macOS:

```bash
mkdir -p out/META-INF/services
javac --release 18 -d out src/demo/resolver/ReverseFixtureResolver.java src/demo/resolver/ReverseFixtureProvider.java src/demo/resolver/ReverseLookupCheck.java
printf '%s\n' 'demo.resolver.ReverseFixtureProvider' > out/META-INF/services/java.net.spi.InetAddressResolverProvider
java -Djava.net.preferIPv4Stack=true -cp out demo.resolver.ReverseLookupCheck
```

Expected output:

```text
PASS: IPv4 reverse mapping
PASS: IPv6 reverse mapping
PASS: valid address without hostname
PASS: invalid address lengths
PASS: null address
PASS: InetAddress.getCanonicalHostName reverse success
PASS: InetAddress fallback to textual IP
PASS: provider installed and forward-confirmed
```

Optionally, package the output into a JAR to verify the same service descriptor for deployment:

```powershell
jar --create --file reverse-fixture.jar -C out .
java -Djava.net.preferIPv4Stack=true -cp reverse-fixture.jar demo.resolver.ReverseLookupCheck
```

On Bash use the same `jar` and `java` commands. Because the output directory already holds `META-INF/services` and the classes, the JAR preserves provider registration at the archive root.
## 7. Distinguishing Resolver Errors from InetAddress Outcomes

The two APIs differ on an important contract point:

| Call | Invalid Input / Missing Mapping | Result |
| --- | --- | --- |
| `resolver.lookupByAddress(validButUnmappedBytes)` | 4- or 16-byte IP without a hostname | `UnknownHostException` |
| `resolver.lookupByAddress(wrongLengthBytes)` | Length is not 4 or 16 | `IllegalArgumentException` |
| `resolver.lookupByAddress(null)` | Null argument | `NullPointerException` |
| `InetAddress.getByAddress(wrongLengthBytes)` | Byte array is not 4 or 16 bytes | `UnknownHostException` per `InetAddress.getByAddress`'s own contract |
| `InetAddress.getCanonicalHostName()` | Reverse lookup finds no hostname | Returns IP string; does not throw `UnknownHostException` to caller |

Therefore, tests for invalid byte-array lengths in the SPI must call `lookupByAddress` directly. Do not substitute `InetAddress.getByAddress` expecting the same exception type: it is a different API with a different contract.

### `getByAddress` Does Not Perform a Reverse Lookup

`InetAddress.getByAddress(byte[])` constructs an `InetAddress` object from IP bytes and performs no reverse lookup. Calling `getCanonicalHostName()` is what asks the system-wide resolver for the fully qualified hostname.

`getHostName()` introduces another common pitfall: if an `InetAddress` was created with a hostname, that hostname may be remembered and returned without performing a reverse lookup. To test a real reverse lookup, construct the object from raw bytes using `getByAddress(byte[])` and then call `getCanonicalHostName()`.

### Why Does `getCanonicalHostName` Also Call lookupByName?

After the resolver returns a hostname for an address, `InetAddress` resolves that hostname forward and checks whether it maps back to the original address. If the returned hostname does not map back to the original IP, `InetAddress` rejects the reverse mapping and falls back to the IP string.

That is why the fixture resolver must implement both `lookupByAddress` and `lookupByName`. If you implement only the reverse mapping and omit the forward mapping, facade tests can return the IP literal even when direct calls to `lookupByAddress` return a hostname.

## 8. Caching and Test Stability

`InetAddress` caches both positive and negative hostname resolution results. An `InetAddress` instance also retains its resolved canonical hostname once looked up. Therefore:

- Direct `ReverseFixtureResolver.lookupByAddress` tests are pure contract tests that bypass `InetAddress` caching.
- Facade tests use a fresh `InetAddress` instance for each address requiring a reverse lookup.
- Run integration tests in a fresh JVM so the provider and resolver start from scratch.
- Do not call `InetAddress.getAllByName` beforehand with the same fixture hostname; the forward confirmation inside `getCanonicalHostName` should go through the test resolver.
- Do not infer resolver invocation counts from API call counts when caching can return stale results.

The counters in the example are purely observation signals within a test JVM. They are not a production monitoring API and should not be used as system properties in real applications.

## 9. Common Misconceptions

### 9.1. Valid-Length IP Without a Hostname

This is an `UnknownHostException` case. For example, `192.0.2.99` is exactly 4 bytes long, yet the fixture has no mapping for it. Do not throw `IllegalArgumentException` merely because no record was found.

### 9.2. Wrong-Length Byte Address

This is a structurally invalid input and must throw `IllegalArgumentException`. Check length before consulting the mapping table so it does not accidentally produce `UnknownHostException`.

### 9.3. Confusing SPI Errors with InetAddress.getByAddress Errors

`InetAddress.getByAddress(byte[])` also accepts raw IP bytes, but it constructs an `InetAddress` object rather than performing a reverse lookup. If the byte array length is wrong, that API throws `UnknownHostException` under its own contract. That does not alter the contract of `InetAddressResolver.lookupByAddress`.

### 9.4. Using a Remembered Hostname to Test Reverse Lookup

`InetAddress.getByAddress(host, addr)` creates an object with an attached hostname. `getHostName()` can return the remembered name without calling the resolver. Use `InetAddress.getByAddress(addr)` with raw bytes and call `getCanonicalHostName()` to exercise the real reverse path.

### 9.5. Implementing Reverse Mapping Without Forward Mapping

`InetAddress.getCanonicalHostName()` verifies the returned hostname via a forward lookup. If the name fails to resolve back to the original IP, the facade returns the IP literal. A resolver with a working reverse map but a missing or wrong forward map may still fail to produce the expected result through `InetAddress`.

### 9.6. Treating Reverse Lookup as a DNS PTR Guarantee

`lookupByAddress` is a resolver contract; it does not require implementations to query DNS PTR records. A resolver may consult a hosts file, internal database, service discovery, or another source. What matters is returning the right mapping according to the resolver's policy and data source.

## 10. Checklist and Extension Exercise

- [ ] A mapped 4-byte IPv4 address returns the expected hostname.
- [ ] A mapped 16-byte IPv6 address returns the expected hostname.
- [ ] A valid IPv4 address with no mapping throws `UnknownHostException`.
- [ ] A valid IPv6 address with no mapping throws `UnknownHostException`.
- [ ] Lengths of 0, 3, 5, 15, and 17 bytes throw `IllegalArgumentException`.
- [ ] `addr == null` throws `NullPointerException`.
- [ ] Byte arrays are interpreted in network byte order.
- [ ] `InetAddress.getByAddress(byte[])` does not trigger a reverse lookup.
- [ ] `getCanonicalHostName()` uses the system-wide resolver and returns the hostname when forward confirmation matches.
- [ ] When reverse lookup finds no name, `getCanonicalHostName()` returns the IP string.
- [ ] Integration tests run in a fresh JVM with the provider service descriptor.

**Exercise:** Add a third valid address to the reverse map, but intentionally have it return a hostname that `lookupByName` maps to a different IP. Call `getCanonicalHostName()` on the original address and observe the facade returning the IP literal. Then fix the forward mapping to match the IP and re-run. Explain the role of forward verification in preventing inconsistent reverse mapping results.

**Completion Criteria:** You can accurately distinguish `UnknownHostException`, `IllegalArgumentException`, and `NullPointerException` for `lookupByAddress`; demonstrate successful reverse lookups for IPv4/IPv6; understand the difference between direct resolver calls and `InetAddress.getCanonicalHostName()`; and run the fixture without depending on public DNS.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): introduces the resolver SPI API in Java 18.
- [Javadoc InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): `lookupByAddress` contract, byte order, IPv4/IPv6 lengths, and exceptions.
- [Javadoc InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): `getByAddress`, `getHostName`, `getCanonicalHostName`, reverse lookup, and caching.
- [Javadoc InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): registering the system-wide resolver via the provider SPI.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737), [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849): domains and IP ranges reserved for documentation/testing.
