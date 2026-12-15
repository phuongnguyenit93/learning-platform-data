# InetAddress.getByName() and getAllByName(): Single-Address or All-Address Results

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson focuses on two name resolution methods still used in modern JDKs: `InetAddress.getByName(String)` and `InetAddress.getAllByName(String)`. Main practice code runs on **Java 18 and later**; notes on newer APIs explicitly state the version.

## 1. Learning Objectives

After this lesson, you can:

1. Properly distinguish the **single result** of `getByName` from the **result array** of `getAllByName`.
2. Explain that "all addresses" means **all addresses returned by the active resolver for that lookup**, not an immutable list of IPs or every server of a service worldwide.
3. Observe IPv4/IPv6, address ordering, IP literal cases, empty hostnames, and `UnknownHostException` errors.
4. Choose the appropriate API for displaying network info, connecting to multi-address services, and building repeatable tests.
5. Recognize the effects of the JVM cache, IPv4/IPv6 policies, and custom resolvers introduced in Java 18.

## 2. Placing the Two Signatures Side by Side

```java
public static InetAddress   getByName(String host) throws UnknownHostException;
public static InetAddress[] getAllByName(String host) throws UnknownHostException;
```

| Criterion | `getByName(host)` | `getAllByName(host)` |
|---|---|---|
| Return type | `InetAddress` | `InetAddress[]` |
| Number of observed addresses | **One** address | **All addresses returned by the resolver**, typically one or more |
| When hostname has both A and AAAA | Receives one address matching resolver/JVM policy | May receive both IPv4 and IPv6 if supported and returned by the resolver |
| When hostname has multiple IPs | Does not expose remaining addresses to the application | Allows the application to iterate over the returned addresses |
| When input is a valid IP literal | Returns the corresponding address object | Returns an array containing the corresponding literal address |
| When `host == null` or `host.isEmpty()` | Returns the loopback address | Returns an array containing the loopback address |
| When hostname cannot be resolved | Throws `UnknownHostException` | Throws `UnknownHostException` |
| Suitable for | Needing a single address to observe/consume | Wanting to see the result set and decide how to try, classify, or select |

An `InetAddress` object represents an **IP address** and may additionally store a hostname; it does not represent an open socket. Neither method **creates a TCP connection, verifies TLS, or checks service health**.

To understand this better, suppose the resolver returns two addresses for `api.example.test`:

```text
api.example.test
  ├─ 192.0.2.10   (IPv4)
  └─ 2001:db8::10 (IPv6)

getByName(host)    → one InetAddress
getAllByName(host) → InetAddress[] containing the returned addresses
```

`192.0.2.0/24` (IPv4) and `2001:db8::/32` (IPv6) are ranges **reserved for documentation**, not public Internet targets for testing real connectivity.

## 3. "All Addresses" Depends on the Active Resolver

When passed a **hostname** (such as `example.com`), both methods ask the JVM's resolver to translate the name into IPs. Java 18 introduced `java.net.spi.InetAddressResolverProvider` (JEP 418), allowing the default resolver to be replaced by a custom provider. If the application does not configure a suitable provider, Java uses the built-in resolver based on the runtime environment's configuration and naming services.

```mermaid
flowchart TD
    A["Application passes hostname"] --> B["InetAddress name resolution cache"]
    B -->|"Valid cached data"| C["Cached result"]
    B -->|"Lookup needed"| D["Resolver selected for JVM"]
    D -->|"Default"| E["OS config, hosts, naming services..."]
    D -->|"Custom"| F["InetAddressResolverProvider / InetAddressResolver"]
    E --> G["IPs found per lookup policy"]
    F --> G
    G --> H["Cache and build result"]
    C --> H
    H --> I{"Method called?"}
    I -->|"getByName"| J["One InetAddress"]
    I -->|"getAllByName"| K["InetAddress[]"]
```

The diagram outlines the general path for a **hostname**. With a **valid IP literal** (e.g., `192.0.2.10`), the JDK checks the IP format and creates the corresponding address without needing hostname resolution through DNS.

### Why Can the Same Name Yield Different Results?

- The `hosts` file, DNS, VPN, corporate network, container policies, or a custom resolver may return different data.
- DNS may return multiple A (IPv4) and AAAA (IPv6) records, varying by region, time, or load-balancing policy.
- The JVM has a **cache for successful and failed results**; two calls do not necessarily trigger two new queries.
- JVM and OS IPv4/IPv6 configurations can affect which address families are permitted and their ordering.

Therefore, `getAllByName` only reflects **the address array at the moment of observation according to the JVM's resolver and policy**. It does not guarantee seeing every endpoint, every IP DNS has ever published, or that addresses will remain unchanged later.

## 4. Complete Example: Same Hostname, Two Ways to Observe

Create the file `AddressLookup.java`:

```java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.net.UnknownHostException;

public class AddressLookup {
    public static void main(String[] args) {
        String host = args.length > 0 ? args[0] : "localhost";
        if (host == null || host.isBlank()) {
            throw new IllegalArgumentException("Hostname must not be blank");
        }

        try {
            // Each method is a separate API call.
            InetAddress one = InetAddress.getByName(host);
            InetAddress[] all = InetAddress.getAllByName(host);

            System.out.printf("host=%s%n", host);
            System.out.printf("getByName: %s (%s)%n",
                    one.getHostAddress(), family(one));

            System.out.printf("getAllByName: %d address(es)%n", all.length);
            for (int i = 0; i < all.length; i++) {
                System.out.printf("  [%d] %s (%s)%n",
                        i, all[i].getHostAddress(), family(all[i]));
            }
        } catch (UnknownHostException e) {
            System.err.println("Resolver could not return an address for: " + host);
            System.err.println("Details: " + e.getMessage());
        }
    }

    private static String family(InetAddress address) {
        if (address instanceof Inet4Address) return "IPv4";
        if (address instanceof Inet6Address) return "IPv6";
        return "IP";
    }
}
```

Run using the Java source-file launcher available prior to Java 18:

```text
java AddressLookup.java localhost
java AddressLookup.java example.com
java AddressLookup.java 192.0.2.10
```

**How to interpret the output:**

- For `localhost`, the machine may return `127.0.0.1`, `::1`, or both. Do not expect identical output across Windows, Linux, and macOS.
- For `example.com`, if the machine can resolve external Internet names, multiple addresses may be returned, but **the count, IP family, and order are not fixed**.
- For `192.0.2.10`, this is an IP literal: `getByName` returns `192.0.2.10`; `getAllByName` returns an array containing that address. Creating the object does not prove that IP is reachable.

Do not write tests like `assertEquals("93.184.215.14", InetAddress.getByName("example.com").getHostAddress())`: real records can change and the test environment may use a different resolver.

### Can You Assert That `one` Equals `all[0]`?

In a stable result set, `getByName` typically picks an address according to the order provided by the resolver/JVM. However, **two separate calls** in the example above can observe different results if data or cache changes, so do not turn `one.equals(all[0])` into a system invariant. If you need to use **the exact observed result set**, call `getAllByName` once and work with the returned array.

```java
InetAddress[] addresses = InetAddress.getAllByName(host);
InetAddress selected = addresses[0]; // First address in this lookup
```

Taking `[0]` here ensures **consistency with the received array**, but does not guarantee that address is IPv4, most available, closest, or unchanged over time.

## 5. IPv4/IPv6: Multiple IPs Do Not Mean Only One Address Family

`InetAddress` has two common subclasses:

| Subclass | IP Type | Literal Example | Byte count from `getAddress()` |
|---|---|---|---|
| `Inet4Address` | IPv4 | `192.0.2.10` | 4 |
| `Inet6Address` | IPv6 | `2001:db8::10` | 16 |

When an application needs to inspect **every address provided by the resolver**, call `getAllByName` and classify by type:

```java
import java.net.Inet4Address;
import java.net.Inet6Address;
import java.net.InetAddress;
import java.util.ArrayList;
import java.util.List;

public class AddressFamilies {
    public static void main(String[] args) throws Exception {
        String host = args.length > 0 ? args[0] : "localhost";
        if (host.isBlank()) throw new IllegalArgumentException("Empty host");

        InetAddress[] addresses = InetAddress.getAllByName(host);
        List<Inet4Address> ipv4 = new ArrayList<>();
        List<Inet6Address> ipv6 = new ArrayList<>();

        for (InetAddress address : addresses) {
            if (address instanceof Inet4Address a4) {
                ipv4.add(a4);
            } else if (address instanceof Inet6Address a6) {
                ipv6.add(a6);
            }
        }

        System.out.println("IPv4 count: " + ipv4.size());
        System.out.println("IPv6 count: " + ipv6.size());
        for (InetAddress address : addresses) {
            System.out.println(address.getHostAddress());
        }
    }
}
```

### JVM Address Preference Policy

Two **system properties** remain useful on modern JDKs:

| Property | Practical meaning |
|---|---|
| `java.net.preferIPv6Addresses=false` (default) | When both address families are present, normally prioritizes IPv4 addresses in the result list. |
| `java.net.preferIPv6Addresses=true` | Prioritizes IPv6 addresses when available. |
| `java.net.preferIPv6Addresses=system` | Preserves the order returned by the system resolver. |
| `java.net.preferIPv4Stack=true` | Requests using the IPv4 stack; unsuitable for IPv6-only targets. |

They are read **when the JVM starts**. Test each configuration in a fresh process:

```text
java -Djava.net.preferIPv6Addresses=true AddressLookup.java localhost
java -Djava.net.preferIPv6Addresses=system AddressLookup.java localhost
```

The order may not differ if the resolver only returns one address family or the environment does not support IPv6. Do not expect `getByName` to always pick IPv4 or `getAllByName` to always return both A and AAAA.

If you need to follow a specific selection rule, take the array and filter/prioritize addresses according to clear criteria. Even so, selecting an IP for an **actual connection** must also handle unreachable backends and TCP-layer timeouts; name resolution does not confirm that a connection will succeed.

## 6. Important Edge Cases

### 6.1. `null` and Empty Strings Both Yield Loopback

According to the Javadoc contract, neither method treats `null` or `""` as a hostname error:

```java
InetAddress a = InetAddress.getByName(null);
InetAddress b = InetAddress.getByName("");
InetAddress[] c = InetAddress.getAllByName(null);
InetAddress[] d = InetAddress.getAllByName("");

System.out.println(a.isLoopbackAddress()); // true
System.out.println(b.isLoopbackAddress()); // true
System.out.println(c.length);              // 1
System.out.println(d[0].isLoopbackAddress()); // true
```

The loopback address may be `127.0.0.1` or `::1`. **Always validate input yourself** when business logic requires a real hostname:

```java
static InetAddress[] resolveRequiredHost(String host)
        throws UnknownHostException {
    if (host == null || host.isBlank()) {
        throw new IllegalArgumentException("host must have content");
    }
    return InetAddress.getAllByName(host);
}
```

`String.isBlank()` also catches whitespace-only strings; for strings like `"  example.com  "`, the application should establish explicit normalization rules before resolving. Never accidentally turn an empty input into an operation targeting the **local machine**.

### 6.2. Valid IP Literals Are a Special Case

Both methods accept a hostname **or** a string representation of an IPv4/IPv6 address. If the input is a valid IP literal, the JDK only checks the address format; it does not need to go through hostname lookup.

```java
InetAddress ipv4 = InetAddress.getByName("192.0.2.10");
InetAddress[] ipv6 = InetAddress.getAllByName("2001:db8::10");

System.out.println(ipv4.getHostAddress());  // 192.0.2.10
System.out.println(ipv6.length);            // 1
System.out.println(ipv6[0] instanceof java.net.Inet6Address); // true
```

If you only want to **parse an IP literal**, use a dedicated API when appropriate:

- On **Java 18**, `InetAddress.getByAddress(byte[])` creates an address from exactly 4 or 16 bytes and performs no name lookup.
- Starting in **Java 22 and later**, `InetAddress.ofLiteral(String)` only parses IPv4/IPv6 literals, throws `IllegalArgumentException` if invalid, and performs no reverse lookup. **Do not use this method when source code must compile on Java 18.**

Do not use `getByName(input)` as a check for "input must only be an IP": a valid hostname can also resolve successfully.

### 6.3. When a Hostname Cannot Be Resolved

For nonexistent names or when the resolver cannot return an address, both methods throw `UnknownHostException`:

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public class UnknownHostDemo {
    public static void main(String[] args) {
        String host = "no-such-host.invalid";
        try {
            InetAddress[] addresses = InetAddress.getAllByName(host);
            System.out.println("Address count: " + addresses.length);
        } catch (UnknownHostException e) {
            System.out.println("No resolution result: " + host);
        }
    }
}
```

`.invalid` is a domain reserved for invalid names by DNS convention, suitable for illustrating normal errors. However, a **custom resolver** or local name configuration could theoretically assign an address to such a name. Do not assert that `UnknownHostException` has only one cause: misspelled names, VPN/DNS configuration, inactive naming services, or cached lookup failures can all contribute.

### 6.4. Hostname and Result Are Not Synonymous

`getHostAddress()` yields the IP string for observation. `getHostName()` may return the known name or perform a reverse lookup in some situations; `getCanonicalHostName()` may look up the fully qualified name via the resolver. Neither reverse-name operation **should be used to assert that an IP is owned by the original hostname**.

If the goal is to inspect the result of `getByName`/`getAllByName`, print `getHostAddress()` and `getClass().getSimpleName()`; do not inadvertently turn an experiment into a reverse DNS test.

## 7. Results Can Be Cached: Two Calls Do Not Guarantee Two Lookups

`InetAddress` caches both **successful** and **unsuccessful** results. TTLs are governed by **Java security properties**; an underlying resolver or operating system may also maintain its own cache.

| Security property | Meaning |
|---|---|
| `networkaddress.cache.ttl` | Cache duration for successful name resolution results (seconds); `0` for no caching, `-1` to cache forever. Default depends on implementation/configuration. |
| `networkaddress.cache.negative.ttl` | Cache duration for failed name resolution results (seconds); default is typically 10 seconds per JDK documentation. |
| `networkaddress.cache.stale.ttl` | On supporting JDKs, may allow using an old successful result for a period when refresh fails. Check the policy of the running JDK. |

These are **security properties**, not system properties that you can assume will be changed by `System.setProperty("networkaddress.cache.ttl", ...)` or `-Dnetworkaddress.cache.ttl=...`. Configure them via `java.security` or a security properties file loaded **at startup**, and verify using the API/configuration on the exact JDK you are using.

Example configuration file for **testing**, not a recommended default:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
```

```text
java -Djava.security.properties=lookup-security.properties AddressLookup.java example.com
```

`lookup-security.properties` is a file containing the two property lines above and must be located in the directory where the command is run (or specified with an absolute path). When comparing lookups, note that the **JVM TTL is not the same as the DNS TTL** from a DNS server.

### What Happens If DNS Changes from A to B?

1. The Java process may still receive **A** because the cache is still valid.
2. When the cache needs refreshing, the resolver may return **B** or the updated address set.
3. A subsequent `getByName` call still reveals only **one** address according to the new data.
4. A subsequent `getAllByName` call may reveal **multiple** new addresses, but only after the JVM/resolver actually observes the change.

Therefore, you cannot prove a resolver is "always calling DNS" merely by placing two consecutive calls in a loop.

## 8. Controlled Testing Using `jdk.net.hosts.file`

To study **one IP versus multiple IPs** without relying on external Internet DNS, the JDK supports `jdk.net.hosts.file`. When this system property is enabled, the built-in name resolver reads mappings from a **specified hosts file** instead of the normal OS resolver mechanism. This mechanism is particularly useful in testing and is not intended to replace DNS in normal deployments.

Create a text file `lab-hosts`:

```text
# IP               Hostname
192.0.2.10         multi.example.test
192.0.2.11         multi.example.test
2001:db8::10       multi.example.test
192.0.2.20         single.example.test
```

Run both cases using fresh JVMs:

```text
java -Djdk.net.hosts.file=lab-hosts AddressLookup.java multi.example.test
java -Djdk.net.hosts.file=lab-hosts AddressLookup.java single.example.test
```

The expected outcome regarding **count** is that `getByName` displays only one IP, whereas `getAllByName` can list the mappings matching the addresses and JDK policy. Do not hardcode IP order or assume IPv6 is always returned if the platform/policy does not allow it. This test hosts file does not make documentation addresses reachable servers.

If the `lab-hosts` file does not exist, or the queried name is not in the mapping and has no suitable resolution path, the lookup may throw `UnknownHostException`. When using `jdk.net.hosts.file`, do not expect calls to automatically fall back to external DNS.

**Java 18+ note:** when `jdk.net.hosts.file` is set, the JDK uses the hosts file mechanism instead of normal `InetAddressResolverProvider` selection. Keep hosts-file tests separate from custom provider tests.

## 9. Which API Should You Choose When Programming?

| Problem | Preferred API | Reason |
|---|---|---|
| Display a single illustrative address | `getByName` | Simple interface when only one result is needed. |
| List a host's IPs for diagnostics | `getAllByName` | Can print the entire actual IPv4/IPv6 array. |
| Prioritize IPv4/IPv6 under custom policy | `getAllByName` then filter/evaluate | Avoids locking into a single JVM choice. |
| Multiple addresses exist and fallback connections are needed | `getAllByName` combined with timeout-bounded connection logic | Can try another address when the chosen address fails to connect. |
| Create address from 4/16 IP bytes without querying DNS | `getByAddress(byte[])` on Java 18 | Accepts IP bytes, checks length, and creates object; does not parse string syntax. |
| Parse only IP literal strings, rejecting hostnames | `ofLiteral(String)` from Java 22; on Java 18 you must validate literal syntax yourself before calling the appropriate API | Avoids confusing successful hostname resolution with the input string actually being an IP literal. |
| Call an HTTPS service | `HttpClient` / protocol-appropriate client | The client must handle TCP, TLS, HTTP, and proxies; resolving the name alone is insufficient. |

### Common Misconceptions

- **"`getByName` returns the website's primary IP."** There is no guaranteed "primary IP" across all environments; address order can be affected by resolver policy.
- **"`getAllByName` returns every IP of the service."** It only returns the address set from the resolver/JVM at that moment, which may not cover all backends.
- **"Picking `getAllByName()[0]` gives you failover."** It does not. The application still needs a connection strategy, timeouts, controlled retries, and proper error handling.
- **"Hostname resolves means the server is alive."** Name resolution does not open a connection or check TLS/HTTP.
- **"Always call `getByName` before `getAllByName` to warm the cache."** There is no such requirement; an extra call adds work and could observe data at different times.
- **"Resolving the IP means the HTTPS URL has a valid identity."** False. TLS identity must be verified against the hostname/certificate while establishing the secure connection.

## 10. Practice Exercises

**Exercise 1 — Observing the two methods.** Run `AddressLookup.java` with `localhost`, `192.0.2.10`, and `example.com`. Record the counts, IPv4/IPv6 types, and ordering. Why should you not hardcode `example.com`'s IP set in automated tests?

**Exercise 2 — Special inputs.** Try calling `getByName(null)`, `getByName("")`, `getAllByName(null)`, and `getAllByName("")`. Do the calls throw errors? Why should business programs still block empty inputs?

**Exercise 3 — IPv4/IPv6.** Run `AddressFamilies.java` with `java.net.preferIPv6Addresses` set to `false`, `true`, and `system`. State which conditions would prevent you from observing any difference.

**Exercise 4 — Local resolver.** Use `lab-hosts` from section 8 with `multi.example.test`. Try changing an address and starting a **new JVM** before measuring again; explain why working in the same JVM can be misleading due to caching.

**Exercise 5 — Design decision.** A hostname returns 4 IPs, two of which cannot connect over TCP. Why might using only `getByName` hide the other options? Is `getAllByName` alone enough to guarantee connection success? Name the missing components.

### Self-Check Questions

1. How do `getByName` and `getAllByName` differ in **return type** and **address count**?
2. For `InetAddress.getAllByName("2001:db8::10")`, is a DNS query needed?
3. Why might a call to `getAllByName` return only **one** address even when the name is used for a distributed system?
4. What happens when either function receives `null` or an empty string?
5. Should you expect `getByName(host)` to always return IPv4 before IPv6?
6. Why does updating a DNS record not necessarily change the result inside the JVM immediately?

**Pass criterion:** You can accurately explain that `getByName` returns **one `InetAddress`**, while `getAllByName` returns an **array of `InetAddress` objects per the selected resolver**, handle edge cases properly, and observe results on your current JDK without relying on fixed addresses of public services.

## 11. Authoritative References

- [`InetAddress` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): `getByName`, `getAllByName`, `getByAddress`, `ofLiteral`, and caching contract.
- [`InetAddress` — Java SE 18 API](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/InetAddress.html): verify what compiles/runs directly from Java 18.
- [`InetAddressResolver` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html): Java 18+ resolver mechanism and address policies.
- [Networking Properties — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/doc-files/net-properties.html): `java.net.preferIPv6Addresses` and `java.net.preferIPv4Stack`.
- [Java Networking — Java SE 18](https://docs.oracle.com/en/java/javase/18/core/java-networking.html): how to configure `jdk.net.hosts.file` for testing.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): name resolution provider mechanism introduced in Java 18 and continuing in use.
