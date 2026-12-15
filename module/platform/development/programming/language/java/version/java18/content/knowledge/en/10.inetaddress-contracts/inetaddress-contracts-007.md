# getHostAddress(), getHostName(), and getCanonicalHostName(): Address Representation and Reverse Lookup

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson distinguishes three ways of reading information from an IP address object: the IP string, the attached hostname, and the canonical name found via reverse lookup. These APIs remain usable on modern JDKs; the custom resolver section is based on the SPI introduced in Java 18.

Three methods have similar-sounding names but serve different purposes. `getHostAddress()` formats the IP address into a string without needing to find a name. `getHostName()` returns the known hostname or may perform a reverse lookup if the object has no hostname yet. `getCanonicalHostName()` attempts to find the canonical name of the address via the reverse resolution mechanism. Used incorrectly, a log line meant only to print an IP can accidentally trigger a slow network lookup; or an application can mistake a reverse name for proof of server authenticity.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately distinguish `getHostAddress`, `getHostName`, and `getCanonicalHostName`.
2. Explain how a hostname pre-attached to an object differs from a name found via reverse lookup.
3. Describe the role of PTR records and the limitations of reverse DNS.
4. Understand `InetAddressResolver.lookupByAddress(byte[])` in the Java 18+ resolver SPI.
5. Avoid unnecessary reverse lookups in logging, metrics, and request handling paths.
6. Avoid using reverse or canonical names to verify server identity; know when TLS hostname verification is required.

## 2. Three Methods, Three Contracts

| Method | Result | Can invoke resolver? | When to use |
|---|---|---|---|
| `getHostAddress()` | String representation of the object's IP address | Does not need reverse lookup | Logging addresses, displaying IPs, diagnostics |
| `getHostName()` | Attached/remembered hostname; if unknown, may perform reverse lookup | Yes, if a name lookup is needed | When the application needs a hostname and accepts lookup cost |
| `getCanonicalHostName()` | Canonical name if found; otherwise returns the IP address string | May perform reverse lookup | When trying to obtain a canonical name; not for security identity |

Example for an address object:

```text
IP address:            192.0.2.10
Attached hostname:     api.example.test
Canonical name found:  node-10.example.test
```

The three lines above can differ. The hostname attached to the object is the name the application used when creating the address; the canonical name may be the result of a reverse lookup. They are not necessarily equal, and there is no guarantee that a reverse lookup always returns a name.

### 2.1. `getHostAddress()`: IP Representation, No Name Lookup

`getHostAddress()` returns the address in text form:

```java
import java.net.InetAddress;

public class HostAddressExample {
    public static void main(String[] args) throws Exception {
        InetAddress address = InetAddress.getByName("localhost");
        System.out.println(address.getHostAddress());
    }
}
```

The output can be `127.0.0.1` or `::1` depending on the resolver and machine configuration. The method does not need reverse DNS to produce the IP string.

For scoped IPv6 addresses, the returned string may include a scope identifier, such as `fe80::1%12`. The scope is routing information needed in some link-local scenarios; do not strip it if the application needs to reconstruct the exact scoped address. IPv6 strings may be shortened differently while still representing the same address.

**Practical rule:** if you only want to write an IP into logs or metrics, use `getHostAddress()`. Do not call `getHostName()` just to get a "more readable" string.

### 2.2. `getHostName()`: Known Hostname or Reverse Lookup

According to the API contract:

- If the `InetAddress` was created from a hostname, that hostname is remembered and `getHostName()` returns the known name.
- If the object has no attached hostname, the method may perform a reverse name lookup and return the found name.

Example where a hostname was attached during resolution:

```java
InetAddress address = InetAddress.getByName("localhost");

System.out.println(address.getHostAddress()); // IP
System.out.println(address.getHostName());    // Attached name if retained
```

Conversely, if the object is created from bytes without a hostname:

```java
byte[] raw = {(byte) 192, 0, 2, 10};
InetAddress address = InetAddress.getByAddress(raw);

System.out.println(address.getHostAddress()); // 192.0.2.10
System.out.println(address.getHostName());    // May require reverse lookup
```

Do not assume the second call always returns a hostname. If the resolver finds no name, the result may be the IP address string. With an attached hostname, the method can return that name without needing a reverse lookup.

### 2.3. `getCanonicalHostName()`: Attempting to Find the Canonical Name

`getCanonicalHostName()` attempts to obtain the canonical name for the IP address. This may require a reverse lookup through the naming service currently used by the JVM. If no name can be determined, the method returns the IP representation.

```java
InetAddress address = InetAddress.getByName("localhost");

System.out.println("IP:        " + address.getHostAddress());
System.out.println("Host:      " + address.getHostName());
System.out.println("Canonical: " + address.getCanonicalHostName());
```

Do not write tests requiring the canonical result to always be a fixed string. The name can depend on the hosts file, DNS/PTR configuration, OS resolver, custom provider, VPN, and cache. On one machine, canonical may be `localhost`; on another, it may be a fully qualified hostname or the IP string itself.

## 3. Reverse Lookup and PTR Records

Forward lookup and reverse lookup operate in opposite directions:

```mermaid
flowchart LR
    A["Hostname: api.example.test"] -->|"Forward lookup (A / AAAA)"| B["IPv4 / IPv6 address"]
    B -->|"Reverse lookup (PTR or naming service)"| C["Found hostname"]
```

In DNS, reverse lookups are typically based on **PTR** records:

- IPv4 uses the special domain `in-addr.arpa`, reversing the order of the octets. For example, `192.0.2.10` is queried under `10.2.0.192.in-addr.arpa`.
- IPv6 uses `ip6.arpa`, representing the address as reversed hexadecimal nibbles. The query name has 32 nibbles separated by dots.

PTR records are managed by the reverse DNS zone. The administrator of the IP address block (or a delegated entity) configures PTR; the owner of an A/AAAA record does not necessarily control the corresponding reverse zone. Therefore:

1. A hostname having A/AAAA records does not mean the IP must have a PTR record.
2. PTR may return a different name from the original hostname.
3. An address may have multiple PTR records, or reverse data may change per configuration.
4. Having no PTR does not mean the IP is inactive or the service is broken.

**Important:** `InetAddress` calls the JVM/platform name resolution mechanism. That mechanism may rely on DNS, the hosts file, or another naming service. You cannot assert that every call to `getHostName` or `getCanonicalHostName` sends a DNS PTR query over the network.

## 4. An Attached Hostname Is Not a Reverse Name

A common source of confusion is the `InetAddress.getByAddress(String host, byte[] addr)` overload:

```java
byte[] ip = {(byte) 192, 0, 2, 10};

InetAddress labelled = InetAddress.getByAddress(
        "api.example.test", ip);

System.out.println(labelled.getHostAddress()); // 192.0.2.10
System.out.println(labelled.getHostName());    // api.example.test
```

`getByAddress(host, bytes)` only attaches the supplied name to the object. It does not call the resolver to verify the hostname, does not check A/AAAA, and does not prove the name maps to the passed bytes. `getHostName()` can return that attached name instead of performing a reverse lookup.

Comparing three ways of creating the object:

| Creation method | Can hostname be pre-stored? | Meaning when calling `getHostName()` |
|---|---|---|
| `InetAddress.getByName("api.example.test")` | Yes, if the hostname was used for resolution and attached to the result | Usually returns the known hostname |
| `InetAddress.getByAddress(bytes)` | No | May perform reverse lookup |
| `InetAddress.getByAddress("api.example.test", bytes)` | Yes, matching the exact string passed | Returns the attached name; no DNS verification |

`getCanonicalHostName()` aims to obtain the canonical name via reverse lookup; do not use `getHostName()` on an object with an arbitrary label to infer real identity.

## 5. Java 18 Custom Resolver: `lookupByAddress`

JEP 418 added the `java.net.spi.InetAddressResolverProvider` SPI in Java 18. `InetAddressResolver` has two lookup entry points:

- `lookupByName(String, LookupPolicy)` for forward resolution from hostname to addresses.
- `lookupByAddress(byte[])` for reverse resolution from address to hostname.

When `getHostName()` needs a name for an object with no remembered hostname, or `getCanonicalHostName()` needs the canonical name, the custom resolver can receive a `lookupByAddress` call. The provider can delegate to the built-in resolver using the `builtinResolver` obtained from `Configuration`.

Illustrative body example:

```java
public String lookupByAddress(byte[] address)
        throws UnknownHostException {
    System.out.println("Reverse lookup requested");
    return builtin.lookupByAddress(address);
}
```

This is a method body inside an `InetAddressResolver` implementation, not a complete provider class. `builtin` must be obtained from `configuration.builtinResolver()` when the provider is created. Do not call `InetAddress.getByName` inside `lookupByAddress` as an alternative lookup; that is a forward lookup and does not fulfill the reverse contract. Also do not call `getHostName` or `getCanonicalHostName` on an object inside the provider, as that can create a resolver loop.

### 5.1. Not Every Call Causes the Provider to Run

| Operation | Can call `lookupByAddress`? | Reason |
|---|---|---|
| `getHostAddress()` | No | Only formats IP bytes |
| `getHostName()` with attached hostname | Usually not needed | Name is already present on the object |
| `getHostName()` on bytes-only object | Yes | May need to look up reverse name |
| `getCanonicalHostName()` | Yes | Attempts to find canonical name via reverse lookup |
| `getByAddress(byte[])` | No at creation time | Only creates object from bytes |
| `getByAddress(host, bytes)` | No at creation time | Only attaches passed hostname |

Do not deduce how many times the provider was invoked from how many times the application called methods. Attached names, object state, caching, and the selected resolver all affect the actual path. To observe, use test addresses and a logging provider, then test each case separately.

## 6. Reverse Lookups Can Be Slow and Blocking

Reverse lookup depends on the environment's naming service. If there is no PTR record, DNS is slow, a VPN is unavailable, or the resolver does not respond, the name lookup can take a long time. Neither `getHostName()` nor `getCanonicalHostName()` provides a separate timeout parameter.

Example of why an implicit reverse lookup should not be placed in a request-handling loop:

```java
for (InetAddress clientAddress : clientAddresses) {
    // May perform reverse lookup and block the thread.
    log.info("Client: {}", clientAddress.getHostName());
}
```

If the goal is only to log the IP, use:

```java
for (InetAddress clientAddress : clientAddresses) {
    log.info("Client IP: {}", clientAddress.getHostAddress());
}
```

If business logic truly needs the hostname, place the lookup appropriately: do not block event loops, apply timeouts at the calling layer if the architecture supports it, record failures/latency, and avoid redundant calls. Do not treat reverse lookup as a free string-formatting operation.

## 7. Security: Reverse DNS Does Not Authenticate Identity

Do not use `getHostName()` or `getCanonicalHostName()` to decide whether a connection is trustworthy:

- PTR records can be configured by whoever manages the IP range, not necessarily by the owner of the original hostname.
- The reverse name may differ from the URL hostname or service name the application expects.
- DNS records can change, be misconfigured, or be controlled by an untrusted party.
- A returned canonical name is not a cryptographic certificate and does not prove the connected peer owns that name.

For HTTPS, server identity verification must rely on the **target hostname** and TLS certificate validation (trust chain, SAN/hostname, validity period, and security policy). Reverse lookup does not replace TLS hostname verification.

If an application receives an address from an untrusted source, treat the reverse hostname as metadata for display/diagnostics. Do not use it to bypass allowlists, grant permissions, select tenants, or alter security policies.

## 8. Comprehensive Example: Comparing the Three Methods

Create the file `HostNameMethods.java`:

```java
import java.net.InetAddress;

public class HostNameMethods {
    public static void main(String[] args) throws Exception {
        String host = args.length > 0 ? args[0] : "localhost";

        InetAddress fromHost = InetAddress.getByName(host);
        byte[] raw = fromHost.getAddress();
        InetAddress fromBytes = InetAddress.getByAddress(raw);
        InetAddress withLabel = InetAddress.getByAddress(host, raw);

        print("fromHost", fromHost);
        print("fromBytes", fromBytes);
        print("withLabel", withLabel);
    }

    private static void print(String label, InetAddress address) {
        System.out.println("[" + label + "]");
        System.out.println("  address:   " + address.getHostAddress());
        System.out.println("  hostname:  " + address.getHostName());
        System.out.println("  canonical: " + address.getCanonicalHostName());
    }
}
```

Run:

```text
java HostNameMethods.java localhost
java HostNameMethods.java example.com
```

This is an observational program, not a test with fixed output. Hostname/canonical outputs can depend on the environment. Note:

1. `fromHost` has the hostname attached from the initial resolution.
2. `fromBytes` was created from bytes and carries no input hostname; calling `getHostName` may trigger a reverse lookup.
3. `withLabel` carries the passed name; `getHostName` can return that name without verifying DNS.
4. `getCanonicalHostName` can perform a reverse lookup in all cases; the result may differ from the attached hostname.

Do not use `example.com` or public domains as fixtures expecting fixed PTR results. For automated tests, use a mock resolver/provider or an internal DNS environment with controlled data.

## 9. Choosing an API by Purpose

| Purpose | API to use | Reason |
|---|---|---|
| Log an IP address | `getHostAddress()` | Needs no reverse lookup |
| Display the hostname used to create the object | `getHostName()` | Returns remembered hostname if present |
| Attempt to get the canonical name of the address | `getCanonicalHostName()` | Performs reverse/canonical lookup objective |
| Authenticate an HTTPS server | HTTP/TLS client with URL hostname and certificate verification | Reverse DNS does not verify identity |
| Avoid lookups on the request path | `getHostAddress()` | Only formats the IP |
| Test Java 18+ reverse resolver | `InetAddressResolver.lookupByAddress` | Proper SPI entry point for reverse lookup |

## 10. Self-Check Exercises

1. How does `getHostAddress()` differ from `getHostName()` in returned data and lookup capability?
2. An `InetAddress` was created via `getByName("api.example.test")`. Why can `getHostName()` return the original name without a reverse lookup?
3. An `InetAddress` was created via `getByAddress(byte[])`. What can happen when calling `getHostName()`?
4. What does `getCanonicalHostName()` return if the resolver cannot find a name?
5. Must a PTR record exist whenever a hostname has an A/AAAA record?
6. Why cannot reverse DNS be used to verify the identity of an HTTPS peer?
7. In a Java 18+ resolver provider, which method serves reverse lookups?
8. Why can calling `getHostName()` to log thousands of connections cause slowdowns?

**Completion criteria:** You distinguish IP strings, attached hostnames, and canonical names; know which methods can trigger reverse lookups; understand the role of `lookupByAddress`; and select the right API to avoid latency or identity-verification bugs.

## 11. Authoritative References

- [InetAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): contracts for `getHostAddress`, `getHostName`, and `getCanonicalHostName`.
- [InetAddress — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/InetAddress.html): confirms the APIs exist in the Java 18 baseline.
- [InetAddressResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html): `lookupByAddress` contract for custom resolvers.
- [InetAddressResolverProvider — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider configuration and lifecycle.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): name resolution and reverse lookup SPI added in Java 18.
