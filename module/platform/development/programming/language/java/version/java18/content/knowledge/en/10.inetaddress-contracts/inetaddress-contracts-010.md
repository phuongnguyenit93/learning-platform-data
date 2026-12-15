# Caching Successful and Failed Results in InetAddress

> **Chapter:** `InetAddress` Contracts — **Module:** `JAVA_VERSION_JAVA18`. This lesson explains hostname caching in `InetAddress`, how to adjust retention times for successful/failed results, and how to handle stale results when refresh fails. Security properties still used on modern JDKs are presented per Java SE 27 documentation; `networkaddress.cache.stale.ttl` specifically is a capability available in JDKs newer than Java 18.

An application calling `InetAddress.getByName("api.example.test")` multiple times does not necessarily perform name resolution multiple times. `InetAddress` maintains a JVM-level cache to avoid repeatedly calling naming services, reducing latency and load. The cache stores both successful and failed results; as a result, it can cause an application to keep using an old IP after DNS changes, or keep receiving errors right after a hostname is fixed.

To diagnose properly, distinguish `InetAddress`'s cache from caches in the OS, DNS resolver, proxy, or other networking libraries. In addition, TTLs must be configured using **Java security properties**, not treated as ordinary system properties.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why `InetAddress` caches both successful and failed resolution results.
2. Distinguish positive cache, negative cache, and stale positive results.
3. Configure `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl` properly.
4. Understand `networkaddress.cache.stale.ttl` on supporting JDKs and avoid mistaking it for a Java 18 feature.
5. Analyze how caching affects DNS changes, `UnknownHostException` errors, and resolver providers.
6. Test caching in a fresh JVM, recognize the limits of timing measurements, and avoid internal APIs/properties.

## 2. Why Does InetAddress Need a Cache?

Each name resolution may have to go through the JVM resolver, hosts configuration, OS naming service, or DNS backend. Those operations incur latency and can fail transiently. Caching lets subsequent calls reuse the result of an earlier lookup.

`InetAddress` caches results for both:

- **Forward lookups:** hostname → one or more IP addresses.
- **Reverse lookups:** IP address → hostname.
- **Successful results:** found addresses or names.
- **Failed results:** lookups that found no result.

`192.0.2.0/24` and `2001:db8::/32` are documentation address ranges used only for illustration in this lesson.

```mermaid
flowchart TD
    A["Application calls InetAddress lookup"] --> B{"Valid entry in JVM cache?"}
    B -->|"Positive entry"| C["Return cached address/name"]
    B -->|"Negative entry"| D["Return cached failure"]
    B -->|"Cache miss / expired"| E["Call resolver / naming service"]
    E -->|"Success"| F["Store positive result per TTL"]
    E -->|"Failure"| G["Store negative result per TTL"]
    F --> H["Return result to application"]
    G --> I["Throw error to application"]
```

The diagram illustrates the general principle. The resolver mechanism, internal cache, and underlying caches may differ by JDK, OS, and provider. A cache hit means the current call does not need to access the naming service again.

## 3. Positive Cache: Storing Successful Results

`networkaddress.cache.ttl` specifies the number of seconds to retain **successful** resolution results in the `InetAddress` cache.

| Value | Meaning |
|---:|---|
| Positive integer, e.g., `30` | Keep result for that many seconds |
| `0` | Do not cache successful results |
| `-1` or other negative number | Cache forever per property contract |
| Unset | Use implementation/JDK default |

There is no single positive default value across all implementations. The Java SE specification describes the default as implementation-specific; check the security properties file of the exact JDK deployed rather than hardcoding one number for every environment.

### 3.1. DNS Changes While the JVM Still Returns the Old IP

Suppose at time T0, the resolver returns:

```text
api.example.test -> 192.0.2.10
```

Later, DNS administrators update the record:

```text
api.example.test -> 192.0.2.20
```

If the JVM still holds a positive cache entry for this name, subsequent calls may continue returning `192.0.2.10` until the entry expires or is replaced according to cache policy. Updating authoritative DNS does not force caches inside running Java processes to change immediately.

This matters for services whose IPs change during deployment/failover, load balancers returning multiple addresses, frequently changing containers/pods, or internal services moving endpoints while a JVM runs long-term.

Too long a TTL can cause the application to hold stale addresses for a long time; too short a TTL increases naming service call volume and can raise latency or system load.

## 4. Negative Cache: Storing Failed Resolution Results

`networkaddress.cache.negative.ttl` specifies the number of seconds to retain **failed** resolution results. Per modern JDK documentation, the default value for this property is `10` seconds.

| Value | Meaning |
|---:|---|
| Positive integer, e.g., `5` | Keep resolution failure for that many seconds |
| `0` | Do not cache failed results |
| `-1` or other negative number | Cache failures forever |
| Unset | Defaults to `10` seconds per JDK documentation |

### 4.1. Why Does a Recently Fixed Hostname Still Fail?

1. T0: the application calls `getByName("api.example.test")` when the name does not yet exist.
2. The resolver finds no address; `UnknownHostException` is thrown and the failure is cached.
3. T1: an administrator adds a valid DNS record or hosts mapping.
4. T2: the application calls again while the negative cache entry is still active.
5. The JVM may continue returning the cached error without performing a new lookup.
6. After the negative entry expires, the next lookup gets a chance to query the naming service again.

This is why you should not conclude "DNS is still broken" from a single retry right after fixing configuration.

### 4.2. Infinite Negative Caching Can Prolong Errors

If `networkaddress.cache.negative.ttl=-1` is set, a single failed lookup can be retained forever in the JVM cache. This is generally unsuitable for hostnames that may appear after a service starts or when DNS is updated.

Do not set an infinite negative TTL unless your operational model truly requires it and you have evaluated recovery behavior. For systems with dynamic hostnames, a finite negative TTL generally lets the application retry after transient failures.

## 5. Stale Positive Cache on JDKs Newer Than Java 18

Some modern JDKs support the `networkaddress.cache.stale.ttl` security property. This property allows retaining and using an **expired successful result** when the normal TTL expires and refreshing the hostname fails.

**JDK 21+:** `networkaddress.cache.stale.ttl` is documented in JDK 21 and later; it is not part of the networking properties documented for Java 18. When running on Java 18, do not assume this property has any effect.

| Value | Meaning on supporting JDKs |
|---:|---|
| Positive integer | Allows retaining stale names for the configured duration |
| `0` or unset | Do not use stale names |
| Negative number | Ignored per property contract |

A name is considered **stale** when the TTL of its successful result has expired and the lookup to refresh it fails. Stale caching is useful when a system prefers continuing with the old address during a temporary resolver outage rather than failing immediately.

If the stale TTL is larger than the positive TTL, the positive TTL acts as the refresh period. For example:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.stale.ttl=300
```

The JVM can attempt a refresh every 30 seconds while retaining the old result up to the 300-second stale window. If the refresh succeeds, the new result replaces the old one; if the refresh fails, the JDK can continue using the stale entry within the allowed window. Check your exact JDK's documentation because the stale TTL default is implementation-specific.

**Trade-off:** stale caching improves fault tolerance during transient naming service disruptions, but may retain outdated IPs. Do not enable it merely to hide DNS errors; consider whether an old endpoint could have been decommissioned, reassigned to another owner, or become unsafe.

## 6. These Are Java Security Properties, Not System Properties

The three properties:

- `networkaddress.cache.ttl`
- `networkaddress.cache.negative.ttl`
- `networkaddress.cache.stale.ttl` (supporting JDKs newer than Java 18)

are **security properties**. Do not configure them with:

```text
java -Dnetworkaddress.cache.ttl=30 ...
```

and do not rely on:

```java
System.setProperty("networkaddress.cache.ttl", "30");
```

These are not the proper configuration mechanisms for these security properties. Place them in the JDK's `java.security` file or an additional security properties file loaded at JVM startup.

### 6.1. Additional Configuration for Java 18+

Create `resolver-security.properties`:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
```

Run the program:

```text
java -Djava.security.properties=file:/absolute/path/resolver-security.properties ResolveHost.java api.example.test
```

`-Djava.security.properties=<URL>` loads an extra security properties file to override/supplement default configuration per the JDK mechanism. Use a single `=` for a supplemental file. The double `==` syntax replaces the entire default security properties and is generally inappropriate for a standalone TTL configuration example.

### 6.2. Adding Stale TTL on Supporting JDKs

On a JDK that supports `networkaddress.cache.stale.ttl`, you can add:

```properties
networkaddress.cache.ttl=30
networkaddress.cache.negative.ttl=5
networkaddress.cache.stale.ttl=300
```

Do not add the stale TTL line to a Java 18 configuration expecting it to work; verify this property in the target JDK's documentation. Security properties are applied at startup/cache initialization; changing them after the JVM has begun resolving names is not a reliable way to test.

## 7. JVM Cache Differs from OS and DNS Caches

A name resolution request may pass through multiple cache layers:

| Layer | Scope | Controlled by |
|---|---|---|
| `InetAddress` cache | Within the JVM process | `networkaddress.cache.*` security properties |
| OS/resolver cache | Per runtime environment | DNS client service, system resolver, and OS configuration |
| Recursive DNS resolver cache | Shared by multiple clients | DNS record TTL and resolver policy |
| HTTP client/proxy/service mesh cache | Per library or network component | Individual client/proxy/mesh configuration |

Therefore, changing `InetAddress` TTLs does not flush the OS cache or recursive DNS resolver cache. Similarly, `nslookup` or `dig` can show fresh results while the JVM continues returning a cached entry.

Java's TTL is a cache policy at the JVM layer; it is not the same as the authoritative DNS record TTL. The OS resolver or a custom provider may also maintain its own cache.

## 8. Impact on `InetAddressResolverProvider`

Starting in Java 18, `InetAddressResolverProvider` can replace the resolver used inside the JVM. The `InetAddress` cache affects how often the resolver is invoked:

| Call | State | Can provider be called? |
|---|---|---|
| First hostname lookup, cache miss | No entry yet | Yes |
| Repeat lookup within positive TTL | Positive cache hit | No need to call again |
| Repeat lookup within negative TTL | Negative cache hit | No need to call again |
| Lookup after entry expiration | Needs refresh | May be called again |
| Stale lookup when refresh fails on supporting JDK | Has stale positive entry | JDK may return stale result per policy |

Thus, if a provider logs or counts how many times `lookupByName` is invoked, that count may be lower than how many times the application called `InetAddress.getByName`/`getAllByName`. Reverse lookups are cached as well; forward lookups are not the only ones affected.

Caching does not change the provider contract, but it changes when and how often the backend is queried. When testing a provider, use dedicated fixture hostnames and run each scenario in a fresh JVM so earlier results do not affect subsequent ones.

## 9. Observing Repeated Lookups

The following program measures the duration of each call. It is an observational tool, not absolute proof of a cache hit: timing also depends on the resolver, OS cache, DNS, CPU, and network state.

```java
import java.net.InetAddress;
import java.net.UnknownHostException;

public class AddressCacheProbe {
    public static void main(String[] args) {
        String host = args.length > 0 ? args[0] : "localhost";

        for (int i = 1; i <= 5; i++) {
            long start = System.nanoTime();
            try {
                InetAddress[] addresses = InetAddress.getAllByName(host);
                long elapsed = System.nanoTime() - start;

                System.out.printf(
                        "Attempt %d: %d address(es), %.3f ms%n",
                        i, addresses.length, elapsed / 1_000_000.0);
                for (InetAddress address : addresses) {
                    System.out.println("  " + address.getHostAddress());
                }
            } catch (UnknownHostException e) {
                long elapsed = System.nanoTime() - start;
                System.out.printf(
                        "Attempt %d: failed after %.3f ms (%s)%n",
                        i, elapsed / 1_000_000.0, e.getClass().getSimpleName());
            }
        }
    }
}
```

Run:

```text
java AddressCacheProbe.java localhost
java AddressCacheProbe.java example.com
```

You may see the first call take longer than subsequent calls, yet do not assert from timing alone that the JVM cache caused it; the OS or resolver also caches. To accurately test how many times the provider is invoked, use a test provider with a counter and a fixture hostname not previously looked up in that JVM.

## 10. The Cache Has No Public API for Arbitrary Clearing

`InetAddress` provides no general public API to flush the entire cache or evict a specific hostname's entry. When you need a clean test process:

1. Start a fresh JVM for each new scenario.
2. Set security properties before the JVM performs its first lookup.
3. Use distinct fixture hostnames between tests if data isolation is needed.
4. Also control underlying OS/resolver caches if the test needs to observe the backend.

Do not rely on reflection to access private cache fields, or internal properties such as `sun.net.inetaddr.ttl` / `sun.net.inetaddr.negative.ttl`. Those are private implementation details, not standard configuration APIs to use in modern code. There is no guarantee they will continue working across JDK versions.

## 11. Choosing TTLs Based on Operational Needs

| Need | Consideration | Risks to evaluate |
|---|---|---|
| Frequently changing endpoints | Finite positive TTL matching deployment cadence | Too short increases lookups; too long retains old IPs |
| Stable internal hostnames | Longer TTL if data and change procedures are controlled | Emergency changes may reach the application slowly |
| Transient DNS errors | Short, finite negative TTL | Too short can generate excessive lookups during backend outages |
| Slow resolver needing load reduction | Negative TTL can reduce repeated lookups | Temporary failures may remain cached |
| Preferring continuity during resolver disruptions | Consider stale TTL on supporting JDKs | May continue using an old IP that is no longer valid |
| Security-sensitive endpoints | TTL and stale policy must match threat model | Long/stale caches may keep an IP whose ownership changed |

There is no single optimal TTL set for all applications. Consider DNS propagation time, required failover time, resolver stability, retry behavior, and whether stale addresses remain safe to connect to.

Infinite caching reduces lookups but holds results indefinitely; infinite negative caching can make errors persist for the JVM's lifetime; stale caching improves resilience but uses expired addresses. Do not pick values simply to make a local test run faster.

## 12. Self-Check Exercises

1. Which results does `networkaddress.cache.ttl` control? How do `0` and `-1` differ?
2. Why might a hostname just added to DNS still throw `UnknownHostException` in the same JVM?
3. What is the default `networkaddress.cache.negative.ttl` according to modern JDK documentation?
4. Why must these TTLs be configured via security properties instead of `-Dnetworkaddress.cache.ttl`?
5. What does `networkaddress.cache.stale.ttl` do when a refresh lookup fails? Is this property part of the Java 18 baseline?
6. Why can `dig` return a new result while a Java application still returns the old IP?
7. How does caching affect the number of times `InetAddressResolverProvider.lookupByName` is called?
8. Is there a public API to evict an arbitrary `InetAddress` cache entry?

**Completion criteria:** You can explain positive/negative/stale caching, configure security properties properly, distinguish JVM caching from underlying caches, and diagnose why DNS changes do not immediately take effect inside an application.

## 13. Authoritative References

- [InetAddress — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/InetAddress.html): description of positive, negative, and stale name caching.
- [Networking Properties — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/doc-files/net-properties.html): contract for the three `networkaddress.cache.*` security properties.
- [Networking Properties — Java SE 18](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/net/doc-files/net-properties.html): positive and negative caching in the Java 18 baseline.
- [InetAddressResolver — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html): resolver SPI since Java 18 and its impact on lookups.
- [JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver provider added in Java 18.
