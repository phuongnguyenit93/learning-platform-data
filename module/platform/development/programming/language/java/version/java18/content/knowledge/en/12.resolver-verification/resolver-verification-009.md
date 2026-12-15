# Verifying IP Literals and getByAddress() to Avoid Falsely Concluding the Provider Was Bypassed

## 1. The Problem: An InetAddress Object Does Not Imply a Name Resolution Occurred

Java 18 introduced the **Internet-Address Resolution SPI** under JEP 418. On modern JDKs, hostname and address resolution operations via `InetAddress` can be routed to an `InetAddressResolverProvider` implementation.

When writing tests for the SPI, distinguish two operations:

- **Constructing an address object:** the program already holds an `InetAddress` representing a specific IP.
- **Resolving a name or address:** `InetAddress` invokes the system-wide resolver to translate a hostname to IPs or an IP to a hostname.

Not every API returning an `InetAddress` needs to invoke the resolver. If a test uses an IP literal or `getByAddress(...)`, the `lookupByName` counter staying unchanged is the expected behavior. You cannot conclude from that that the provider is uninstalled or that the JDK ignored the provider.

This lesson uses a test provider with forward/reverse counters and compares the following call paths:

1. A real fixture hostname via `InetAddress.getByName`/`getAllByName`.
2. IPv4 and IPv6 literals via `getByName`/`getAllByName`.
3. Raw IP bytes via `getByAddress(byte[])`.
4. Pre-supplied hostname via `getByAddress(String, byte[])`.
5. Explicit reverse lookup via `getCanonicalHostName()`.

## 2. API and Resolver Behavior Matrix

| API | Input | Calls `lookupByName`? | Calls `lookupByAddress`? |
| --- | --- | --- | --- |
| `InetAddress.getByName("node.qa.invalid")` | Hostname | Yes, if resolution is needed and not cached | No |
| `InetAddress.getAllByName("node.qa.invalid")` | Hostname | Yes, if resolution is needed and not cached | No |
| `InetAddress.getByName("192.0.2.42")` | Valid IPv4 literal | No | No |
| `InetAddress.getAllByName("2001:db8::42")` | Valid IPv6 literal | No | No |
| `InetAddress.getByAddress(byte[])` | Raw 4/16-byte IP | No | No; API performs no reverse lookup |
| `InetAddress.getByAddress(host, byte[])` | Caller-supplied hostname and IP bytes | No; does not verify hostname | No |
| `address.getHostAddress()` | Existing IP object | No | No |
| `address.getCanonicalHostName()` | Existing IP object | Not directly as an initial forward request; resolver performs reverse lookup | Yes |
| `address.getHostName()` | Object with attached hostname | No if hostname is remembered; otherwise performs reverse lookup | Yes when reverse lookup is needed |

The table above describes the path when the cache does not already supply a result. For normal hostnames, `InetAddress`'s positive/negative cache can prevent an API call from triggering another resolver call. Therefore, resolver-counting tests must run in a fresh JVM using previously unqueried fixture hostnames.

### Two Easily Confused Details

- `getByName` and `getAllByName` are name resolution APIs, yet when the argument is a **valid IP literal**, the JDK only validates address syntax and builds the object from the literal. `InetAddressResolver.lookupByName` is defined to receive hostnames, not textual IPs.
- `getByAddress(byte[])` constructs an object from raw bytes and performs no reverse lookup. To look up the hostname for that IP, call `getCanonicalHostName()` or `getHostName()` on an object that has no pre-attached hostname.

## 3. Fixture and Provider with Counters

Test data:

| Purpose | Value |
| --- | --- |
| Hostname triggering forward lookup | `node.qa.invalid` |
| Hostname returned by reverse resolver | `reverse-node.qa.invalid` |
| IPv4 | `192.0.2.42` |
| IPv6 | `2001:db8::42` |
| Valid IP without reverse mapping | `192.0.2.99` |

`.invalid`, `192.0.2.0/24`, and `2001:db8::/32` are reserved for documentation/testing. This lesson sends no packets to these addresses and does not depend on public DNS.

Directory structure:

```text
inetaddress-literal-probe/
  src/demo/literal/
    LiteralProbeProvider.java
    LiteralProbeResolver.java
    LiteralPathCheck.java
  resources/META-INF/services/
    java.net.spi.InetAddressResolverProvider
```

### 3.1. Resolver

Create `src/demo/literal/LiteralProbeResolver.java`:

```java
package demo.literal;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class LiteralProbeResolver implements InetAddressResolver {
    private static final String PREFIX = "demo.literalprobe.";

    private static final String NODE = "node.qa.invalid";
    private static final String REVERSE_NODE = "reverse-node.qa.invalid";

    private static final byte[] IPV4 = {(byte) 192, 0, 2, 42};
    private static final byte[] IPV6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x42
    };
    private final AtomicInteger nameCount = new AtomicInteger();
    private final AtomicInteger addressCount = new AtomicInteger();

    private static void publish(String key, int value) {
        System.setProperty(PREFIX + key, Integer.toString(value));
    }

    @Override
    public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
            throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");

        publish("lookup.name.count", nameCount.incrementAndGet());

        if (!NODE.equalsIgnoreCase(host)
                && !REVERSE_NODE.equalsIgnoreCase(host)) {
            throw new UnknownHostException(host);
        }

        int flags = policy.characteristics();
        InetAddress ipv4 = null;
        InetAddress ipv6 = null;

        if ((flags & LookupPolicy.IPV4) != 0) {
            ipv4 = InetAddress.getByAddress(host, IPV4);
        }
        if ((flags & LookupPolicy.IPV6) != 0) {
            ipv6 = InetAddress.getByAddress(host, IPV6);
        }

        List<InetAddress> result = new ArrayList<>(2);
        if ((flags & LookupPolicy.IPV4_FIRST) != 0) {
            if (ipv4 != null) result.add(ipv4);
            if (ipv6 != null) result.add(ipv6);
        } else if ((flags & LookupPolicy.IPV6_FIRST) != 0) {
            if (ipv6 != null) result.add(ipv6);
            if (ipv4 != null) result.add(ipv4);
        } else {
            // Fixture preserves source order IPv4 then IPv6 when unforced.
            if (ipv4 != null) result.add(ipv4);
            if (ipv6 != null) result.add(ipv6);
        }

        if (result.isEmpty()) {
            throw new UnknownHostException(
                    "Policy did not request an address family present in fixture");
        }

        return result.stream();
    }

    @Override
    public String lookupByAddress(byte[] addr) throws UnknownHostException {
        Objects.requireNonNull(addr, "addr");
        if (addr.length != 4 && addr.length != 16) {
            throw new IllegalArgumentException(
                    "IP address must contain 4 or 16 bytes");
        }

        publish("lookup.address.count", addressCount.incrementAndGet());

        if (Arrays.equals(addr, IPV4) || Arrays.equals(addr, IPV6)) {
            return REVERSE_NODE;
        }

        throw new UnknownHostException(
                "No hostname for IP " + Arrays.toString(addr));
    }
}
```

The resolver increments `lookup.name.count` only when `lookupByName` is actually called and `lookup.address.count` only when `lookupByAddress` is actually called. When returning addresses for forward lookups, it uses `InetAddress.getByAddress(host, bytes)` to construct results directly without nested resolution.
## 4. Registering the Provider to Observe Real Lookups

Create `src/demo/literal/LiteralProbeProvider.java`:

```java
package demo.literal;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Objects;

public final class LiteralProbeProvider extends InetAddressResolverProvider {
    private static final String PREFIX = "demo.literalprobe.";

    public LiteralProbeProvider() {
        System.setProperty(PREFIX + "provider.constructed", "true");
    }

    @Override
    public String name() {
        return "literal-path-probe";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        System.setProperty(PREFIX + "provider.get.count", "1");
        return new LiteralProbeResolver();
    }
}
```

Create a service descriptor without a file extension:

```text
META-INF/services/java.net.spi.InetAddressResolverProvider
```

Contents:

```text
demo.literal.LiteralProbeProvider
```

In the test, do not reference `LiteralProbeProvider` directly. The provider is discovered via the descriptor when `InetAddress` needs the system-wide resolver. The test reads only system properties by string key, avoiding initializing the provider before the lookup being observed.

## 5. Program Checking the Call Paths

Create `src/demo/literal/LiteralPathCheck.java`:

```java
package demo.literal;

import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

public final class LiteralPathCheck {
    private static final String PREFIX = "demo.literalprobe.";
    private static final String NODE = "node.qa.invalid";
    private static final String REVERSE_NODE = "reverse-node.qa.invalid";
    private static final String UNVERIFIED = "unverified.qa.invalid";

    private static final byte[] IPV4 = {(byte) 192, 0, 2, 42};
    private static final byte[] IPV6 = {
        0x20, 0x01, 0x0d, (byte) 0xb8,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x42
    };
    private static final byte[] UNKNOWN_IPV4 = {
        (byte) 192, 0, 2, 99
    };

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static String property(String key) {
        return System.getProperty(PREFIX + key);
    }

    private static int count(String key) {
        String value = property(key);
        return value == null ? 0 : Integer.parseInt(value);
    }

    private static void assertAddress(
            InetAddress address, Class<?> family, byte[] expected) {
        require(family.isInstance(address),
                "Wrong address family: " + address.getClass().getName());
        require(Arrays.equals(expected, address.getAddress()),
                "Wrong IP bytes: " + address.getHostAddress());
    }

    public static void main(String[] args) throws Exception {
        // Start in a fresh JVM: no provider or lookup has run yet.
        require(property("provider.get.count") == null,
                "Resolver already initialized before test");
        require(count("lookup.name.count") == 0,
                "Forward lookup already ran before test");
        require(count("lookup.address.count") == 0,
                "Reverse lookup already ran before test");

        // A. Fixture hostname must go through the system-wide resolver.
        InetAddress[] byName = InetAddress.getAllByName(NODE);
        require(byName.length > 0, "Fixture hostname must have addresses");
        require("true".equals(property("provider.constructed")),
                "Provider constructor did not run");
        require("1".equals(property("provider.get.count")),
                "InetAddress did not ask provider for resolver");

        int nameCountAfterHostname = count("lookup.name.count");
        require(nameCountAfterHostname >= 1,
                "Fixture hostname did not reach lookupByName");

        // B. IPv4/IPv6 literals are parsed directly without calling lookupByName.
        InetAddress ipv4Literal = InetAddress.getByName("192.0.2.42");
        assertAddress(ipv4Literal, Inet4Address.class, IPV4);

        InetAddress[] ipv4Literals = InetAddress.getAllByName("192.0.2.42");
        require(ipv4Literals.length == 1, "IPv4 literal must yield one result");
        assertAddress(ipv4Literals[0], Inet4Address.class, IPV4);

        InetAddress[] ipv6Literals = InetAddress.getAllByName("2001:db8::42");
        require(ipv6Literals.length == 1, "IPv6 literal must yield one result");
        assertAddress(ipv6Literals[0], Inet6Address.class, IPV6);

        require(count("lookup.name.count") == nameCountAfterHostname,
                "IP literal incremented forward lookup");
        require(count("lookup.address.count") == 0,
                "IP literal must not trigger reverse lookup");

        // C. Raw IP bytes construct InetAddress without calling reverse lookup.
        InetAddress raw4 = InetAddress.getByAddress(IPV4);
        InetAddress raw6 = InetAddress.getByAddress(IPV6);
        assertAddress(raw4, Inet4Address.class, IPV4);
        assertAddress(raw6, Inet6Address.class, IPV6);
        require(count("lookup.name.count") == nameCountAfterHostname,
                "getByAddress(byte[]) called forward lookup");
        require(count("lookup.address.count") == 0,
                "getByAddress(byte[]) called reverse lookup");

        // D. Host overload attaches caller-supplied hostname without verifying it.
        InetAddress suppliedHost = InetAddress.getByAddress(UNVERIFIED, IPV4);
        require(UNVERIFIED.equals(suppliedHost.getHostName()),
                "Caller-supplied hostname must be remembered");
        require(count("lookup.name.count") == nameCountAfterHostname,
                "getByAddress(host, bytes) resolved hostname");
        require(count("lookup.address.count") == 0,
                "getHostName on pre-named object triggered reverse lookup");

        // E. Invalid byte-array length is rejected directly by getByAddress.
        try {
            InetAddress.getByAddress(new byte[3]);
            throw new AssertionError("3-element byte array must be rejected");
        } catch (UnknownHostException expected) {
            // Contract of InetAddress.getByAddress.
        }
        require(count("lookup.name.count") == nameCountAfterHostname,
                "Invalid-length getByAddress called resolver");
        require(count("lookup.address.count") == 0,
                "Invalid-length getByAddress called resolver");

        // F. Only getCanonicalHostName triggers reverse lookup for a raw IP.
        require(REVERSE_NODE.equals(raw4.getCanonicalHostName()),
                "Wrong IPv4 reverse hostname");
        require(count("lookup.address.count") >= 1,
                "Canonical lookup did not go through lookupByAddress");

        // G. Valid IP without hostname: facade returns IP literal.
        InetAddress unknown = InetAddress.getByAddress(UNKNOWN_IPV4);
        String canonicalUnknown = unknown.getCanonicalHostName();
        require(unknown.getHostAddress().equals(canonicalUnknown),
                "Failed reverse lookup must return textual IP");
        require(count("lookup.address.count") >= 2,
                "Unmapped address did not go through reverse resolver");

        System.out.println("PASS: hostname uses lookupByName");
        System.out.println("PASS: IPv4 and IPv6 literals bypass lookupByName");
        System.out.println("PASS: getByAddress(byte[]) does not reverse lookup");
        System.out.println("PASS: getByAddress(host, bytes) trusts supplied host");
        System.out.println("PASS: invalid raw length is rejected without resolver");
        System.out.println("PASS: getCanonicalHostName uses lookupByAddress");
        System.out.println("PASS: unknown reverse mapping returns textual IP");
        System.out.println("Provider get count: " + property("provider.get.count"));
        System.out.println("Forward lookup count: " + count("lookup.name.count"));
        System.out.println("Reverse lookup count: " + count("lookup.address.count"));
    }
}
```

The program intentionally queries the fixture hostname first to confirm the provider is installed. Only afterward does it measure literal and raw-byte paths. That prevents counters from being misread if the provider had never been initialized.
## 6. Compiling and Running on JDK 18+

Each run must use a fresh JVM so the provider is discovered from scratch and counters start at zero.

### Windows PowerShell

From the `inetaddress-literal-probe` directory:

```powershell
New-Item -ItemType Directory -Force -Path "out/META-INF/services" | Out-Null
javac --release 18 -d out src/demo/literal/LiteralProbeResolver.java src/demo/literal/LiteralProbeProvider.java src/demo/literal/LiteralPathCheck.java

$descriptor = "out/META-INF/services/java.net.spi.InetAddressResolverProvider"
$contents = "demo.literal.LiteralProbeProvider" + [Environment]::NewLine
[System.IO.File]::WriteAllText($descriptor, $contents, [System.Text.UTF8Encoding]::new($false))

java -cp out demo.literal.LiteralPathCheck
```

### Bash/Linux/macOS

```bash
mkdir -p out/META-INF/services
javac --release 18 -d out src/demo/literal/LiteralProbeResolver.java src/demo/literal/LiteralProbeProvider.java src/demo/literal/LiteralPathCheck.java
printf '%s\n' 'demo.literal.LiteralProbeProvider' > out/META-INF/services/java.net.spi.InetAddressResolverProvider
java -cp out demo.literal.LiteralPathCheck
```

The descriptor file is written in UTF-8 without BOM. Avoid file-writing methods that might inadvertently add a BOM; `ServiceLoader` reads service configuration files as UTF-8.

Expected output:

```text
PASS: hostname uses lookupByName
PASS: IPv4 and IPv6 literals bypass lookupByName
PASS: getByAddress(byte[]) does not reverse lookup
PASS: getByAddress(host, bytes) trusts supplied host
PASS: invalid raw length is rejected without resolver
PASS: getCanonicalHostName uses lookupByAddress
PASS: unknown reverse mapping returns textual IP
Provider get count: 1
Forward lookup count: implementation-dependent, at least 1
Reverse lookup count: at least 2
```

The final forward lookup count may exceed 1 because the implementation may verify the reverse hostname with a forward resolution. What matters in this lesson are the counter assertions captured **before the reverse lookup**: IP literals and `getByAddress` do not increment `lookup.name.count` or `lookup.address.count`.
## 7. Reading Counters at Each Stage

| Stage | `provider.get.count` | `lookup.name.count` | `lookup.address.count` |
| --- | ---: | ---: | ---: |
| Fresh JVM, `InetAddress` unused | Absent | 0 | 0 |
| Call `getAllByName("node.qa.invalid")` | 1 | Increments | 0 |
| Call `getByName("192.0.2.42")` | 1 | Unchanged | 0 |
| Call `getAllByName("2001:db8::42")` | 1 | Unchanged | 0 |
| Call `getByAddress(byte[])` | 1 | Unchanged | 0 |
| Call `getByAddress(host, bytes)` then `getHostName()` | 1 | Unchanged | 0 |
| Call `getCanonicalHostName()` on mapped raw IP | 1 | May increment due to forward confirmation | Increments |
| Call `getCanonicalHostName()` on unmapped raw IP | 1 | Typically unchanged if reverse fails immediately | Increments |

`provider.get.count` signals that `InetAddress` requested the resolver from the provider. It is not a lookup count. `lookup.name.count` and `lookup.address.count` indicate whether each resolver method actually ran.

A provider may already have been installed on the first hostname lookup, and subsequent APIs that parse IP literals or build objects from raw bytes do not call the resolver. That is the expected API behavior.

## 8. Cases That Commonly Lead to Wrong Conclusions

### 8.1. Using an IP Literal to Test the Forward Resolver

Wrong target:

```java
// This is a valid IP literal, not a fixture hostname.
InetAddress address = InetAddress.getByName("192.0.2.42");
```

This call tests only the IP literal parser and object creation. To verify `lookupByName` runs, use a non-literal hostname such as `node.qa.invalid` and inspect the counter.

### 8.2. Calling getByAddress and Expecting the Reverse Counter to Increase

`InetAddress.getByAddress(byte[])` only creates an object from IP bytes. The Javadoc explicitly states this method performs no reverse lookup. Afterward, `getHostAddress()` likewise only formats the IP bytes into a string.

To test `lookupByAddress`, call `getCanonicalHostName()` or `getHostName()` on an object created from raw bytes without a pre-attached hostname.

### 8.3. Attaching a Hostname to the Object and Calling getHostName

`InetAddress.getByAddress(host, bytes)` accepts a caller-supplied hostname. This API neither uses the system-wide resolver to check the address nor validates the hostname. Therefore:

```java
InetAddress address = InetAddress.getByAddress(
        "unverified.qa.invalid",
        new byte[] {(byte) 192, 0, 2, 42});

System.out.println(address.getHostName());
// unverified.qa.invalid: the name supplied by the caller and remembered.
```

This output does not prove the hostname exists in DNS or that the provider resolved the name. For a real reverse lookup, create the object with `getByAddress(byte[])` and call `getCanonicalHostName()`.

### 8.4. Confusing getHostAddress with getHostName

- `getHostAddress()` returns the IP string from existing bytes; no hostname lookup is needed.
- `getHostName()` returns the pre-attached hostname if constructed with one; otherwise, it may perform a reverse lookup.
- `getCanonicalHostName()` asks the system-wide resolver to perform a reverse lookup and returns the textual IP if no name is found.

Consequently, when testing the reverse resolver, `getCanonicalHostName()` expresses intent more clearly.

### 8.5. Using a Null or Empty-String Hostname

Per the `InetAddress` contract, `getByName(null)` and `getByName("")` return the loopback address. That is a special case, not a hostname for testing a provider. Use a dedicated fixture hostname.

### 8.6. Using a Malformed IP String as a Hostname Case

Only **valid** IP literals are recognized and handled directly by the parser. An IP-like string with invalid syntax is not a good fixture for testing a provider. Use `.invalid` hostnames for intentional forward cases; use valid literals to test the parser path.

## 9. Scope of Each API and What Cannot Be Inferred

| Observation | What Can Be Concluded | What Cannot Be Concluded |
| --- | --- | --- |
| `getByName` returns IPv4 literal | Parser accepted literal and constructed address | Provider `lookupByName` ran |
| `getAllByName` returns IPv6 literal | Parser accepted IPv6 literal | Resolver looked up IPv6 via DNS |
| `getByAddress(byte[])` returns object | IP bytes have valid length and object was created | A reverse hostname exists or resolver ran |
| `getByAddress(host, bytes)` returns object | Object constructed from bytes and caller-supplied hostname | Hostname exists or maps to those IP bytes |
| `getCanonicalHostName()` returns fixture hostname | Reverse resolver supplied a usable hostname | A public DNS PTR record exists |
| `getCanonicalHostName()` returns IP literal | Resolver could not provide a matching hostname | Provider is not installed |

`lookupByAddress` is a resolver contract; implementations are not required to query DNS PTR records. A resolver can retrieve hostnames from a hosts file, internal database, or service discovery. The `InetAddress` API simply provides the facade for reverse lookups.

## 10. Checklist and Extension Exercise

- [ ] Fixture hostname goes through `lookupByName` and increments the counter.
- [ ] Valid IPv4 literal increments neither forward nor reverse counter.
- [ ] Valid IPv6 literal increments neither forward nor reverse counter.
- [ ] `getByAddress(byte[])` constructs an object without invoking the reverse resolver.
- [ ] `getByAddress(host, bytes)` does not verify the caller-supplied hostname.
- [ ] `getHostAddress()` returns only the textual IP.
- [ ] `getHostName()` on an object with an attached hostname returns the remembered name.
- [ ] `getCanonicalHostName()` on a raw IP object invokes the reverse resolver.
- [ ] An IP without a reverse mapping makes the facade return the textual IP.
- [ ] A wrong-length byte array is rejected by `InetAddress.getByAddress` without calling the resolver.
- [ ] Tests run in a fresh JVM and do not depend on public DNS.

**Exercise:** Add a fixture hostname `alias.qa.invalid` mapped to the same IP as `node.qa.invalid`. Compare `InetAddress.getByName("alias.qa.invalid")`, `InetAddress.getByAddress("alias.qa.invalid", bytes)`, and `InetAddress.getByAddress(bytes)`. Record the forward/reverse counters and explain why the three object-creation paths have different hostname origins.

**Completion Criteria:** You can distinguish the IP literal parser, raw-byte object creation, pre-attached hostnames, and true lookups via the system-wide resolver. When provider counters do not increase, you can identify which API created the object without the resolver and redesign the test to target the right path.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): introduces the resolver SPI in Java 18.
- [Javadoc InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): contracts for `getByName`, `getAllByName`, `getByAddress`, `getHostName`, `getCanonicalHostName`, and IP literals.
- [Javadoc InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): contracts for `lookupByName` accepting hostnames and `lookupByAddress` accepting IP bytes.
- [Javadoc InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): JVM-wide resolver installation mechanism.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737), [RFC 3849](https://www.rfc-editor.org/rfc/rfc3849): domains and IP ranges reserved for documentation/testing.
