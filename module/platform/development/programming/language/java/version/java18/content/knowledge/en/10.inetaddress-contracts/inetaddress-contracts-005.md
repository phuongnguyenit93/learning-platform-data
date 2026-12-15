# IP Literals and Hostnames: Paths That May Bypass Calling the Resolver Provider

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson clarifies the difference between IP literal strings and hostnames, APIs that construct `InetAddress` directly, and when a resolver provider may be invoked. Core examples run from **Java 18**; the `InetAddress.ofLiteral` API introduced in **Java 22** is noted separately.

When reading Java code containing `InetAddress.getByName("...")`, many assume that every input is sent to DNS or `InetAddressResolverProvider`. That is incorrect. The input string may be an **IP literal** already representing an address; the JDK can parse it directly and create an `InetAddress` without performing a hostname lookup. Several other APIs also create addresses from bytes or obtain loopback without resolving names.

Distinguishing these paths helps you understand why a custom provider does not observe every call, write accurate resolver tests, and avoid misusing an IP-parsing API as a hostname resolution mechanism.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish an **IP literal** (`192.0.2.10`, `2001:db8::10`) from a **hostname** (`api.example.test`).
2. Explain why `getByName` and `getAllByName` can handle literals without calling the resolver provider for a name lookup.
3. Choose `getByAddress`, `getLoopbackAddress`, or `ofLiteral` when you want to construct/parse addresses directly.
4. Distinguish forward hostname resolution from reverse lookup via `getHostName` and `getCanonicalHostName`.
5. Recognize that caching and higher-level networking layers can make the provider invocation count differ from the API call count.
6. Design and test `InetAddressResolverProvider` without assuming the provider receives every input.

## 2. How Does an IP Literal Differ from a Hostname?

| Input type | Example | Meaning |
|---|---|---|
| IPv4 literal | `192.0.2.10` | The string itself already represents an IPv4 address |
| IPv6 literal | `2001:db8::10` | The string itself already represents an IPv6 address |
| Hostname | `api.example.test` | A name that must be translated by a resolver into one or more addresses |
| Local name | `localhost` | Still a hostname; may be handled by hosts or a resolver |

`192.0.2.0/24` and `2001:db8::/32` are address ranges reserved for documentation. They illustrate IP syntax without pointing to a real Internet server.

A useful way to remember this:

- **IP literal:** "Here is the address; parse this string into an address structure."
- **Hostname:** "Here is a name; ask the name resolution mechanism to find the address."

A hostname can be mapped by the hosts file, OS resolver, DNS, or a custom resolver. Therefore, "hostname lookup" is not synonymous with "a DNS packet is definitely sent over the network".

## 3. Paths That Can Bypass the Forward Resolver

### 3.1. `getByName` and `getAllByName` Accept IP Literals

These two familiar methods accept both hostnames and IP literals:

```java
InetAddress one = InetAddress.getByName("192.0.2.10");
InetAddress[] all = InetAddress.getAllByName("2001:db8::10");

System.out.println(one.getHostAddress()); // 192.0.2.10
System.out.println(all.length);           // 1
System.out.println(all[0].getHostAddress()); // 2001:db8::10
```

When a string is recognized as a **valid IP literal**, the JDK parses the address directly. No hostname lookup is needed, so the resolver provider does not have to handle a forward lookup for this input. `getAllByName` returns an array containing the single literal address; it does not look up other addresses for that IP.

Conversely, when the input is `api.example.test`, Java needs to resolve the name if there is no valid cached result. In that case, the resolver selected for the JVM can participate.

This explains a common observation when writing a logging provider:

```text
getByName("192.0.2.10")        -> creates address from literal, no lookupByName
getByName("api.example.test")  -> may call lookupByName if cache does not return a result
```

Not seeing a `lookupByName` log when testing an IP literal **is not a sign that the provider is broken**.

### 3.2. `getByAddress` Creates an Address from Bytes

If the program already has the address bytes, it can create an `InetAddress` without resolving a hostname:

```java
import java.net.InetAddress;

public class AddressFromBytes {
    public static void main(String[] args) throws Exception {
        byte[] ipv4 = {(byte) 192, 0, 2, 10};
        InetAddress address4 = InetAddress.getByAddress(ipv4);

        byte[] ipv6 = new byte[] {
                0x20, 0x01, 0x0d, (byte) 0xb8,
                0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x10
        };
        InetAddress address6 = InetAddress.getByAddress(ipv6);

        System.out.println(address4.getHostAddress()); // 192.0.2.10
        System.out.println(address6.getHostAddress()); // 2001:db8::10
    }
}
```

Contract of `getByAddress(byte[])`:

- A 4-byte array creates an IPv4 address.
- A 16-byte array creates an IPv6 address.
- Any length other than 4 or 16 bytes causes `UnknownHostException`.
- No hostname lookup is required to create the address.

The API also has an overload `getByAddress(String host, byte[] addr)`. It creates an address from bytes and attaches the `host` string as the name associated with the object; that string **is not resolved or verified** to prove it actually points to the passed bytes.

```java
byte[] ip = {(byte) 192, 0, 2, 10};
InetAddress address =
        InetAddress.getByAddress("api.example.test", ip);

System.out.println(address.getHostAddress()); // 192.0.2.10
System.out.println(address.getHostName());    // api.example.test
```

This is a way to attach a name label to an address object, not a DNS check. Do not use this overload to assert that the hostname's record points to that IP.

### 3.3. `getLoopbackAddress` Needs No Hostname Lookup

When you need the local machine's loopback address, use:

```java
InetAddress loopback = InetAddress.getLoopbackAddress();
System.out.println(loopback.getHostAddress());
System.out.println(loopback.isLoopbackAddress());
```

This method returns an appropriate loopback address, which may be IPv4 or IPv6 depending on the environment/configuration. It does not need to resolve the name `localhost`.

Do not confuse them:

| API | Purpose | Requires hostname lookup? |
|---|---|---|
| `InetAddress.getLoopbackAddress()` | Obtain loopback address | No |
| `InetAddress.getByName("localhost")` | Resolve hostname `localhost` | May go through resolver/cache |
| `InetAddress.getLocalHost()` | Obtain local hostname then resolve corresponding address | May require hostname lookup |

`localhost` is a hostname, whereas loopback is an address type. In an application that only needs to bind to loopback, `getLoopbackAddress()` expresses intent more clearly.

Another special case: `getByName(null)`, `getByName("")`, `getAllByName(null)`, and `getAllByName("")` return the loopback address per the API contract. This is not proof that an empty hostname was resolved. If business logic requires a mandatory hostname, check for `null`/empty strings before calling the API.

### 3.4. `InetAddress.ofLiteral` Since Java 22

Starting in **Java 22**, `InetAddress.ofLiteral(String)` provides a dedicated API to create an address from an IP literal string:

```java
import java.net.InetAddress;

public class ParseLiteral {
    public static void main(String[] args) {
        InetAddress address = InetAddress.ofLiteral("2001:db8::10");
        System.out.println(address.getHostAddress());
    }
}
```

`ofLiteral` only accepts IPv4/IPv6 literal strings. If the string is not a valid literal, the API throws `IllegalArgumentException`; it does not invoke the resolver to check whether the string might be a hostname.

**Version compatibility:** do not call `InetAddress.ofLiteral` in code that must compile on Java 18 or Java 21. On Java 18, the available option is `getByAddress(byte[])` if your input is already in bytes. If the input is a string and business rules strictly accept only IP literals, use a literal parser/validator compatible with the Java 18 baseline before creating the address; do not use `getByName` as a literal validator because valid hostnames can also resolve successfully.

## 4. When Is the Resolver Provider Called?

Java 18 added the `java.net.spi.InetAddressResolverProvider` SPI (JEP 418). The provider creates an `InetAddressResolver`, with main entry points:

- `lookupByName(String, LookupPolicy)` for forward hostname resolution.
- `lookupByAddress(byte[])` for reverse resolution from an address to a name.

`lookupByName` is designed to receive a **hostname**, not an IP literal string. When calling `InetAddress` APIs with a valid literal, the JDK handles the address before the hostname lookup path. If calling a custom resolver's method directly with an IP string, do not expect the provider to parse literals itself; follow the SPI contract and pass only hostnames.

A practical classification:

| Operation | Needs forward hostname lookup? | Likely provider involvement |
|---|---|---|
| `getByName("api.example.test")`, cache miss | Yes | Yes, via `lookupByName` |
| `getAllByName("api.example.test")`, cache miss | Yes | Yes, via `lookupByName` |
| `getByName("192.0.2.10")` with valid literal | No | No need to call `lookupByName` |
| `getAllByName("2001:db8::10")` with valid literal | No | No need to call `lookupByName` |
| `getByAddress(byte[])` | No | No |
| `getLoopbackAddress()` | No | No |
| `getByName("api.example.test")`, cache hit | No new lookup needed | Provider may not be called for that call |
| `getHostName()` when reverse lookup is needed | Not a forward lookup | May call `lookupByAddress` |
| `getCanonicalHostName()` when reverse lookup is needed | Not a forward lookup | May call `lookupByAddress` |

A provider is part of the **JVM's name resolution mechanism**, not a hook intercepting every `InetAddress` creation. If an application needs to enforce policies across both hostnames and IP literals (for example, rejecting an IP range), validate the input at the application layer before calling networking APIs.

### 4.1. Caching Also Makes Provider Calls Fewer Than API Calls

`InetAddress` caches both successful and failed lookup results. When a hostname already has a valid cached result, a `getByName` or `getAllByName` call can be answered without calling the provider again.

For example:

```text
Call 1: getByName("api.example.test") -> cache miss -> resolver/provider is called
Call 2: getByName("api.example.test") -> cache hit  -> provider may not be called
Call 3: getAllByName("api.example.test") -> cache hit -> provider may not be called
```

Therefore, the number of log lines in `lookupByName` does not equal the number of times the application called `InetAddress`. To test a provider, use dedicated test hostnames, control cache/security properties, and start a fresh JVM between scenarios. Do not use public DNS as a fixture expecting fixed results.

## 5. Forward Lookup and Reverse Lookup Are Two Different Paths

Methods that return a hostname string from an `InetAddress` have distinct behaviors:

| Method | Meaning | Can trigger reverse lookup? |
|---|---|---|
| `getHostAddress()` | Returns the object's IP address string | No |
| `getHostName()` | Returns the attached/remembered hostname; if absent, may try looking up a name from the address | Yes |
| `getCanonicalHostName()` | Attempts to find the canonical name for the address | Yes |

Example:

```java
InetAddress literal = InetAddress.getByName("192.0.2.10");
System.out.println(literal.getHostAddress()); // No reverse lookup needed

// The next two calls may trigger a reverse lookup depending on known-name state:
System.out.println(literal.getHostName());
System.out.println(literal.getCanonicalHostName());
```

If an `InetAddress` was created via `getByAddress("api.example.test", bytes)`, `getHostName()` can return the attached name without querying the resolver. That still does not verify that the name has a matching DNS record. `getCanonicalHostName()` can perform a reverse lookup per its API contract.

Do not use reverse DNS as proof of server identity. For HTTPS, endpoint authentication relies on the URL hostname and a valid TLS certificate (SAN/trust chain), not on the reverse name returned for an IP.

## 6. Do Not Confuse "Not Calling the Resolver" with "No Network Activity"

Parsing an IP literal only avoids **hostname lookup** at the `InetAddress` layer. It does not prove the address is reachable, nor does it eliminate subsequent network steps:

1. Creating an `InetAddress` from `192.0.2.10` sends no packets to that address.
2. Opening a `Socket` to an IP and port still performs a TCP connection.
3. An HTTPS connection still requires a TLS handshake and certificate verification.
4. Sending HTTP still requires the server to process the request and return a response.

Similarly, `InetSocketAddress` has multiple ways to be constructed:

```java
InetAddress ip = InetAddress.getByName("192.0.2.10");
InetSocketAddress numericEndpoint = new InetSocketAddress(ip, 443);

InetSocketAddress unresolved =
        InetSocketAddress.createUnresolved("api.example.test", 443);

System.out.println(numericEndpoint.isUnresolved()); // false
System.out.println(unresolved.isUnresolved());      // true
```

`createUnresolved` creates an endpoint holding a hostname that is **not resolved** at creation time. The unresolved state only retains the name; it does not find an IP on its own and does not magically make hostname connections work.

With standard socket APIs, an unresolved endpoint **is not automatically resolved on connect**: `Socket.connect` throws `UnknownHostException` if the `InetSocketAddress` is unresolved; `SocketChannel.connect` throws `UnresolvedAddressException`. To use a socket directly, the application must resolve the hostname first and create the endpoint with an `InetAddress`. A high-level client may manage the resolution step according to its own contract.

When using an HTTP client or proxy, the actual path also depends on the client and proxy. A proxy may resolve the destination hostname on the proxy side; hence you should not infer that every URL access involving an IP/hostname triggers the same local resolver sequence. This lesson describes the paths of `InetAddress` and direct socket APIs.

## 7. Example Observing Paths with a Custom Resolver

When testing `InetAddressResolverProvider`, separate input types to observe:

| Input | What to verify |
|---|---|
| `resolver-test.example.test` | Does a hostname cache miss trigger `lookupByName`? |
| `192.0.2.10` | Does a literal go through `lookupByName`? |
| `2001:db8::10` | Does an IPv6 literal go through `lookupByName`? |
| `localhost` | How does the resolver/provider handle local names in the test environment? |
| Address created via `getByAddress`, then calling `getCanonicalHostName()` | When is `lookupByAddress` called? |

A logging provider for testing might conceptually look like:

```java
public Stream<InetAddress> lookupByName(
        String host, LookupPolicy policy) throws UnknownHostException {
    System.out.println("forward lookup: " + host);
    return builtin.lookupByName(host, policy);
}

public String lookupByAddress(byte[] address)
        throws UnknownHostException {
    System.out.println("reverse lookup requested");
    return builtin.lookupByAddress(address);
}
```

This is only an illustrative method body inside an `InetAddressResolver`; real code must obtain `builtin` from `Configuration.builtinResolver()` when the provider is initialized and implement full SPI/service registration. Do not call `InetAddress.getByName(host)` inside `lookupByName` to fall back, as it can loop back into the custom resolver itself and cause recursion. Use the provided built-in resolver directly.

**Expected outcomes to interpret correctly:**

- Calling with an uncached hostname: forward lookup log may appear.
- Calling with a valid literal: no forward lookup log needed.
- Calling the hostname again while cache is valid: not necessarily a new log.
- Calling a reverse method when the name is not stored: reverse lookup log may appear.

Do not treat the log count as a promise about the number of DNS queries sent over the network: the built-in resolver may use hosts, OS cache, or another naming mechanism.

## 8. Common Misconceptions

| Misconception | Reality |
|---|---|
| Every `getByName` calls DNS | Valid literals can be parsed directly; hostnames can use cache, hosts, or non-DNS resolvers. |
| `getAllByName("192.0.2.10")` lists all IPs of the machine | It returns a single-element array matching the literal, not interface or DNS records. |
| A provider must see every `InetAddress` creation | The provider only participates in lookup paths managed by the SPI; `getByAddress`, loopback, and literal fast paths do not need a forward lookup. |
| Not seeing provider logs means service registration failed | The input may be a literal or a cached hostname result. |
| `getByAddress("api.example.test", bytes)` verifies the hostname | It only attaches the name to the object; it does not check DNS. |
| `getHostAddress()` calls reverse DNS | It only formats the IP address. |
| `getCanonicalHostName()` is how you verify a server | Reverse lookup does not replace TLS hostname verification. |
| Creating an `InetAddress` from a literal means the IP is reachable | It is only an address object; TCP/TLS/HTTP connections are separate steps. |
| `createUnresolved` allows sockets to skip DNS | It only defers/avoids lookup at endpoint construction time; direct socket `connect` still requires a resolved address. |

Only syntactically valid literals take the IP-parsing branch. Do not use nonstandard or malformed numeric strings as IP representations; if you need to accept literals, validate with a literal parser rather than guessing that any numeric-looking string is recognized as an IP.

## 9. API Selection Guide

| Need | Appropriate API | Notes |
|---|---|---|
| Resolve a hostname | `InetAddress.getByName(host)` or `getAllByName(host)` | Resolver/provider may participate if lookup is needed and cache does not answer. |
| Parse an IP literal from string on Java 22+ | `InetAddress.ofLiteral(text)` | Rejects hostnames, performs no name resolution. |
| Create address from bytes on Java 18+ | `InetAddress.getByAddress(bytes)` | No lookup; length must be 4 or 16 bytes. |
| Attach a known hostname label to a byte address | `InetAddress.getByAddress(host, bytes)` | Does not verify the relationship between hostname and IP. |
| Obtain loopback | `InetAddress.getLoopbackAddress()` | No need to resolve `localhost`. |
| Create socket endpoint from existing IP | `new InetSocketAddress(inetAddress, port)` | No forward hostname lookup needed. |
| Keep hostname unresolved in an endpoint | `InetSocketAddress.createUnresolved(host, port)` | Lookup may occur later when starting a connection via a client that supports it. |

If the business requirement is "input must be an IP literal", use a literal parser or validate syntax before creating the address. If the requirement is "input may be a hostname", use `getByName`/`getAllByName` and handle `UnknownHostException`. Do not mix the two contracts into a single check.

## 10. Self-Check Exercises

1. Why might `InetAddress.getByName("192.0.2.10")` not call `InetAddressResolver.lookupByName`?
2. What does the array returned by `getAllByName("192.0.2.10")` mean? Why does it not return all IPs of a host?
3. Compare `getByAddress(byte[])` and `getByAddress(host, byte[])`. Does the second overload verify the hostname?
4. Why does `getLoopbackAddress()` take a different path from `getByName("localhost")`?
5. A provider logged once for a hostname. Why might subsequent calls not log again?
6. How do `getHostAddress()`, `getHostName()`, and `getCanonicalHostName()` differ in their potential to trigger a reverse lookup?
7. Why cannot `InetAddress.ofLiteral` be used in code that must compile on Java 18?
8. Does `InetSocketAddress.createUnresolved` make connecting to a hostname not require a resolver?

**Completion criteria:** You can identify whether an input is an IP literal or a hostname, predict when forward/reverse resolvers may be called, choose APIs appropriate to your JDK version, and clearly explain why creating an address is not synonymous with connecting to a service.

## 11. Authoritative References

- [InetAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): `getByName`, `getAllByName`, `getByAddress`, `getLoopbackAddress`, and `ofLiteral`.
- [InetAddress — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/InetAddress.html): APIs available in the Java 18 baseline.
- [InetAddressResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html): forward and reverse lookup via the resolver SPI.
- [InetAddressResolverProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): mechanism for providing a custom resolver.
- [InetSocketAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetSocketAddress.html): resolved endpoints and `createUnresolved`.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver provider added in Java 18.
