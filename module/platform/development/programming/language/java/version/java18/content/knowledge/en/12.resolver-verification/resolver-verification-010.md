# Measuring Provider Invocation Counts When Positive or Negative Caching Is Active

## 1. Questions to Answer When Measuring Caching

Java 18 introduced the **Internet-Address Resolution SPI** under JEP 418. On modern JDKs, `InetAddress` can use an implementation registered via `InetAddressResolverProvider` to perform name and address resolution.

When testing caching, separate three events:

1. **Provider discovered and resolver installed:** `InetAddress` finds the provider, instantiates it, and calls `get(Configuration)` to obtain the resolver.
2. **Resolver performs lookup:** `InetAddress` calls `lookupByName(host, policy)` when a hostname needs resolution.
3. **Cache serves result:** `InetAddress` returns a positive result or replays a stored failure without calling the resolver again.

`provider.get(Configuration)` is not a hostname lookup counter. Within a JVM, the provider is used to install the system-wide resolver; subsequent lookups enter that installed resolver. While caching is active, querying the same hostname again may not call `lookupByName` again.

This lesson measures two distinct cases:

- **Positive cache:** the resolver returns an address successfully on the first call; subsequent calls receive the address from cache.
- **Negative cache:** the resolver throws `UnknownHostException` on the first call; subsequent calls receive the cached error without calling the resolver again.

We also run a TTL-0 configuration as a control. When caching is disabled, querying the same hostname multiple times hits the resolver multiple times.

## 2. Three Security Properties Related to the Address Cache

`InetAddress` caches both positive and negative name resolution results. Caching improves performance and security; repeated resolutions do not necessarily contact the naming service or resolver provider.

| Security Property | Applies To | Values |
| --- | --- | --- |
| `networkaddress.cache.ttl` | Positive results | Seconds to retain positive entries; `0` disables caching, negative value caches forever |
| `networkaddress.cache.negative.ttl` | Negative results | Seconds to retain negative errors; `0` disables caching, negative value caches forever |
| `networkaddress.cache.stale.ttl` | Expired positive entries that may continue to be used when refresh fails | `0` or unset means do not use stale entries |

The default positive TTL can depend on the JDK implementation and configuration; the default negative cache TTL in Java SE 25 documentation is 10 seconds. Tests must not rely on defaults. We explicitly set 60 seconds for cache-on and 0 seconds for cache-off for reproducible results.

**These are Java security properties, not system properties.** Do not configure them using:

- `-Dnetworkaddress.cache.ttl=60`
- `-Dnetworkaddress.cache.negative.ttl=60`
- `System.setProperty("networkaddress.cache.ttl", "60")`

Those approaches do not set the corresponding security properties. Use an extra security properties file or `Security.setProperty(...)` before the cache policy is read. In this lesson, a dedicated config file per run avoids class initialization ordering dependencies and avoids modifying the JDK's `java.security` file.

### 2.1. Two Configuration Files Dedicated to the Test

Create `cache-on.security`:

```properties
networkaddress.cache.ttl=60
networkaddress.cache.negative.ttl=60
networkaddress.cache.stale.ttl=0
```

Create `cache-off.security`:

```properties
networkaddress.cache.ttl=0
networkaddress.cache.negative.ttl=0
networkaddress.cache.stale.ttl=0
```

The JVM loads an extra file via system property `java.security.properties=<URL>`. This file is **appended** to the default security properties; matching keys in the extra file override earlier values. Do not use the double-equals syntax `java.security.properties==...` in this lesson, as that replaces the JDK's entire master security properties file.

Each run uses one config file and a fresh JVM. `InetAddress` retains its cache per process; changing a security property after the cache policy has been read does not make the active cache change its TTL.

## 3. Fixture Data and Project Layout

Use two fixed hostnames:

| Hostname | Resolver Behavior | Result |
| --- | --- | --- |
| `cache-positive.qa.invalid` | Succeeds | `192.0.2.150` |
| `cache-negative.qa.invalid` | Fails | `UnknownHostException` |

`.invalid` is a special-purpose reserved domain; `192.0.2.0/24` is the TEST-NET range reserved for documentation. The resolver does not call public DNS and sends no traffic to the fixture address.

Directory layout:

```text
inetaddress-cache-counter/
  src/demo/cache/
    CacheProbeProvider.java
    CacheProbeResolver.java
    CacheProbeCheck.java
  out/
    META-INF/services/
      java.net.spi.InetAddressResolverProvider
  cache-on.security
  cache-off.security
```

Service descriptor `META-INF/services/java.net.spi.InetAddressResolverProvider` contains a single line:

```text
demo.cache.CacheProbeProvider
```

The test calls `InetAddress.getAllByName` with the exact same hostname in the same JVM. Do not add a trailing dot, change casing between calls, or alter the lookup policy within a measurement run. That guarantees every call uses the same lookup key from the application's perspective.

## 4. Provider and Resolver with Separate Counters

Create `src/demo/cache/CacheProbeProvider.java`:

```java
package demo.cache;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

public final class CacheProbeProvider extends InetAddressResolverProvider {
    private static final String PREFIX = "demo.cacheprobe.";
    private static final AtomicInteger CONSTRUCTOR_COUNT = new AtomicInteger();
    private static final AtomicInteger GET_COUNT = new AtomicInteger();

    public CacheProbeProvider() {
        System.setProperty(PREFIX + "provider.construct.count",
                Integer.toString(CONSTRUCTOR_COUNT.incrementAndGet()));
    }

    @Override
    public String name() {
        return "positive-negative-cache-probe";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        System.setProperty(PREFIX + "provider.get.count",
                Integer.toString(GET_COUNT.incrementAndGet()));
        return new CacheProbeResolver();
    }
}
```

Create `src/demo/cache/CacheProbeResolver.java`:

```java
package demo.cache;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class CacheProbeResolver implements InetAddressResolver {
    private static final String PREFIX = "demo.cacheprobe.";
    private static final String POSITIVE_HOST = "cache-positive.qa.invalid";
    private static final String NEGATIVE_HOST = "cache-negative.qa.invalid";
    private static final byte[] POSITIVE_ADDRESS =
            {(byte) 192, 0, 2, (byte) 150};

    private final AtomicInteger positiveCount = new AtomicInteger();
    private final AtomicInteger negativeCount = new AtomicInteger();

    private static void publish(String key, int count) {
        System.setProperty(PREFIX + key, Integer.toString(count));
    }

    @Override
    public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
            throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");

        if (POSITIVE_HOST.equals(host)) {
            publish("resolver.positive.count",
                    positiveCount.incrementAndGet());

            if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                throw new UnknownHostException(
                        "Fixture requires policy allowing IPv4");
            }

            // Build address from bytes, no nested lookup.
            return Stream.of(InetAddress.getByAddress(host, POSITIVE_ADDRESS));
        }

        if (NEGATIVE_HOST.equals(host)) {
            publish("resolver.negative.count",
                    negativeCount.incrementAndGet());
            throw new UnknownHostException(
                    "Fixture has no address for " + host);
        }

        throw new UnknownHostException("Host outside fixture: " + host);
    }

    @Override
    public String lookupByAddress(byte[] addr) throws UnknownHostException {
        Objects.requireNonNull(addr, "addr");
        throw new UnknownHostException(
                "Test measures forward lookups only");
    }
}
```

The provider has two independent counters:
- `provider.construct.count`: number of provider instances created.
- `provider.get.count`: number of times the JDK called `get(Configuration)` to obtain the resolver.

The resolver has two other counters:

- `resolver.positive.count`: number of positive hostname lookups that entered the resolver.
- `resolver.negative.count`: number of negative hostname lookups that entered the resolver.

Do not use `provider.get.count` to infer how many times the resolver ran. Cache hits can hold both lookup counters constant while the provider remains installed as normal.

## 5. Program Measuring Positive and Negative Caching

Create `src/demo/cache/CacheProbeCheck.java`:

```java
package demo.cache;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.security.Security;
import java.util.Arrays;

public final class CacheProbeCheck {
    private static final String PREFIX = "demo.cacheprobe.";
    private static final String POSITIVE_HOST = "cache-positive.qa.invalid";
    private static final String NEGATIVE_HOST = "cache-negative.qa.invalid";
    private static final String EXPECTED_ADDRESS = "192.0.2.150";
    private static final int ATTEMPTS = 5;

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static int count(String key) {
        String value = System.getProperty(PREFIX + key);
        return value == null ? 0 : Integer.parseInt(value);
    }

    private static void assertCount(String key, int expected) {
        int actual = count(key);
        require(actual == expected,
                key + ": expected " + expected + ", actual " + actual);
    }

    private static void verifyPositiveCache(boolean cacheEnabled)
            throws Exception {
        for (int attempt = 1; attempt <= ATTEMPTS; attempt++) {
            InetAddress[] addresses = InetAddress.getAllByName(POSITIVE_HOST);
            require(addresses.length == 1,
                    "Positive fixture must return exactly one IPv4");
            require(EXPECTED_ADDRESS.equals(addresses[0].getHostAddress()),
                    "Wrong fixture IP: " + Arrays.toString(addresses));

            int expectedResolverCalls =
                    cacheEnabled ? 1 : attempt;
            assertCount("resolver.positive.count", expectedResolverCalls);
            assertCount("provider.get.count", 1);
            assertCount("provider.construct.count", 1);
        }
    }

    private static void verifyNegativeCache(boolean cacheEnabled)
            throws Exception {
        for (int attempt = 1; attempt <= ATTEMPTS; attempt++) {
            try {
                InetAddress.getAllByName(NEGATIVE_HOST);
                throw new AssertionError(
                        "Negative fixture must throw UnknownHostException");
            } catch (UnknownHostException expected) {
                // Both fresh resolver errors and cached replay errors are valid.
            }

            int expectedResolverCalls =
                    cacheEnabled ? 1 : attempt;
            assertCount("resolver.negative.count", expectedResolverCalls);
            assertCount("provider.get.count", 1);
            assertCount("provider.construct.count", 1);
        }
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 1,
                "Usage: CacheProbeCheck <cached|uncached>");

        boolean cacheEnabled;
        if ("cached".equals(args[0])) {
            cacheEnabled = true;
        } else if ("uncached".equals(args[0])) {
            cacheEnabled = false;
        } else {
            throw new IllegalArgumentException(
                    "Mode must be cached or uncached");
        }

        // Verify security properties before the first InetAddress call.
        String expectedTtl = cacheEnabled ? "60" : "0";
        require(expectedTtl.equals(
                        Security.getProperty("networkaddress.cache.ttl")),
                "Positive TTL was not loaded properly");
        require(expectedTtl.equals(
                        Security.getProperty("networkaddress.cache.negative.ttl")),
                "Negative TTL was not loaded properly");
        require("0".equals(
                        Security.getProperty("networkaddress.cache.stale.ttl")),
                "Stale TTL must be 0 in this test");

        assertCount("provider.construct.count", 0);
        assertCount("provider.get.count", 0);
        assertCount("resolver.positive.count", 0);
        assertCount("resolver.negative.count", 0);

        verifyPositiveCache(cacheEnabled);
        verifyNegativeCache(cacheEnabled);

        int expectedCalls = cacheEnabled ? 1 : ATTEMPTS;
        assertCount("resolver.positive.count", expectedCalls);
        assertCount("resolver.negative.count", expectedCalls);
        assertCount("provider.get.count", 1);
        assertCount("provider.construct.count", 1);

        System.out.println("Mode: " + args[0]);
        System.out.println("Positive resolver calls: "
                + count("resolver.positive.count"));
        System.out.println("Negative resolver calls: "
                + count("resolver.negative.count"));
        System.out.println("Provider constructor calls: "
                + count("provider.construct.count"));
        System.out.println("Provider get(Configuration) calls: "
                + count("provider.get.count"));
        System.out.println("PASS: positive and negative cache counters");
    }
}
```

The program queries the same hostname five times in each group. With cache-on, the first call invokes the resolver; the next four must be cache hits. With cache-off, all five calls hit the resolver. `provider.get.count` must remain 1 in both modes, because the system-wide resolver is installed once and reused.

## 6. Compiling and Running Both Modes in Two Fresh JVMs

From the `inetaddress-cache-counter` directory, compile the three classes and create the service descriptor.

### Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path "out/META-INF/services" | Out-Null
javac --release 18 -d out src/demo/cache/CacheProbeResolver.java src/demo/cache/CacheProbeProvider.java src/demo/cache/CacheProbeCheck.java

$descriptor = "out/META-INF/services/java.net.spi.InetAddressResolverProvider"
[System.IO.File]::WriteAllText($descriptor, "demo.cache.CacheProbeProvider" + [Environment]::NewLine, [System.Text.UTF8Encoding]::new($false))

@("networkaddress.cache.ttl=60", "networkaddress.cache.negative.ttl=60", "networkaddress.cache.stale.ttl=0") | Set-Content -Encoding Ascii -Path cache-on.security
@("networkaddress.cache.ttl=0", "networkaddress.cache.negative.ttl=0", "networkaddress.cache.stale.ttl=0") | Set-Content -Encoding Ascii -Path cache-off.security

$cacheOnPath = (Resolve-Path .\cache-on.security).Path
$cacheOnUrl = ([System.Uri]$cacheOnPath).AbsoluteUri
java "-Djava.security.properties=$cacheOnUrl" -Djava.net.preferIPv4Stack=true -cp out demo.cache.CacheProbeCheck cached

$cacheOffPath = (Resolve-Path .\cache-off.security).Path
$cacheOffUrl = ([System.Uri]$cacheOffPath).AbsoluteUri
java "-Djava.security.properties=$cacheOffUrl" -Djava.net.preferIPv4Stack=true -cp out demo.cache.CacheProbeCheck uncached
```

### Bash/Linux/macOS

```bash
mkdir -p out/META-INF/services
javac --release 18 -d out src/demo/cache/CacheProbeResolver.java src/demo/cache/CacheProbeProvider.java src/demo/cache/CacheProbeCheck.java
printf '%s\n' 'demo.cache.CacheProbeProvider' > out/META-INF/services/java.net.spi.InetAddressResolverProvider

printf '%s\n' 'networkaddress.cache.ttl=60' 'networkaddress.cache.negative.ttl=60' 'networkaddress.cache.stale.ttl=0' > cache-on.security
printf '%s\n' 'networkaddress.cache.ttl=0' 'networkaddress.cache.negative.ttl=0' 'networkaddress.cache.stale.ttl=0' > cache-off.security

java -Djava.security.properties="file:$PWD/cache-on.security" -Djava.net.preferIPv4Stack=true -cp out demo.cache.CacheProbeCheck cached
java -Djava.security.properties="file:$PWD/cache-off.security" -Djava.net.preferIPv4Stack=true -cp out demo.cache.CacheProbeCheck uncached
```

Each Java command launches a separate process. Do not combine both modes in the same JVM, because `InetAddress`'s cache and TTL policy are retained per process. `-Djava.security.properties` loads the extra file; `-Djava.net.preferIPv4Stack=true` keeps the fixture on IPv4 so results produce one fixed address.

## 7. Expected Output and How to Read Counters

With five calls per hostname in each group, expected values:

| Counter | Cache-on: TTL 60 | Cache-off: TTL 0 |
| --- | ---: | ---: |
| `resolver.positive.count` | 1 | 5 |
| `resolver.negative.count` | 1 | 5 |
| `provider.construct.count` | 1 | 1 |
| `provider.get.count` | 1 | 1 |

Cache-on mode console output:

```text
Mode: cached
Positive resolver calls: 1
Negative resolver calls: 1
Provider constructor calls: 1
Provider get(Configuration) calls: 1
PASS: positive and negative cache counters
```

Cache-off mode console output:

```text
Mode: uncached
Positive resolver calls: 5
Negative resolver calls: 5
Provider constructor calls: 1
Provider get(Configuration) calls: 1
PASS: positive and negative cache counters
```

Interpretation:

- On the first query for `cache-positive.qa.invalid`, the resolver returns `192.0.2.150`. With TTL 60, the next four calls receive the positive result from cache; `resolver.positive.count` stays 1.
- On the first query for `cache-negative.qa.invalid`, the resolver throws `UnknownHostException`. With negative TTL 60, the next four calls receive the cached error; `resolver.negative.count` stays 1.
- `provider.get.count` stays 1 in both modes. The JDK installs the resolver once; cache hits or misses do not reinstall the provider.
- With TTL 0, every call enters the resolver. Thus both lookup counters reach 5, while both provider counters remain 1.

This measures the number of times **the resolver receives a lookup through `InetAddress`**, not DNS packet counts, network accesses, or OS-level DNS lookups.

## 8. Conditions for Meaningful Measurements

### 8.1. Same Hostname and Same JVM

Positive and negative caches are keyed by hostname. Within each group, use the exact same hostname and run calls sequentially. Constructing a different hostname each time can cause cache misses and increment counters even when caching is enabled.

### 8.2. One JVM per TTL Configuration

Do not run cache-on and then switch to cache-off in the same process. `InetAddress` retains its cache and the cache policy is read during initialization. Use two independent processes as in section 6 so each mode begins with a clean initial state.

`InetAddress` provides no public API to arbitrarily clear positive/negative caches. To keep tests reproducible, use fresh JVMs and fresh fixture hostnames when re-testing initial state.

### 8.3. Do Not Call the Resolver Directly

The following bypasses `InetAddress` caching:

```java
CacheProbeResolver resolver = new CacheProbeResolver();
resolver.lookupByName(
        "cache-positive.qa.invalid",
        InetAddressResolver.LookupPolicy.of(
                InetAddressResolver.LookupPolicy.IPV4));
```

This is a resolver unit test, not a cache test. To measure JDK caching, every call must go through `InetAddress.getByName` or `InetAddress.getAllByName`.

### 8.4. Do Not Run Concurrently When Counting Precisely

Concurrent calls for the same hostname may overlap while a cache entry is being populated. That makes the measured resolver invocation count depend on thread scheduling and coordination. The example uses a sequential loop so each subsequent call observes the entry already stored by the preceding call.

### 8.5. Do Not Confuse Java's Cache with DNS/OS Caches

In this example, the custom provider returns fixture results or throws errors directly; it does not call the built-in resolver. Therefore, the Java counters measure exactly how many times the SPI received requests. If using the built-in resolver or forwarding to DNS, the OS cache, DNS forwarder, and naming service may introduce additional cache layers underneath.

## 9. Common Failures

| Symptom | Causes to Check |
| --- | --- |
| `resolver.positive.count` increases every call despite TTL 60 | Security properties file not loaded, TTL overridden, stale policy, or hostname changed |
| `resolver.negative.count` increases every call despite negative TTL 60 | Negative TTL not loaded or hostname/lookup context differs |
| `provider.get.count` is 1 but resolver count is 0 | No lookup reached the resolver, or measuring literal-parsing / raw-IP object APIs |
| `provider.get.count` is 0 | Misplaced/invalid service descriptor, provider not discovered, or no hostname lookup executed |
| `provider.get.count` greater than 1 in one test JVM | Check for multiple provider instances/init paths or another class loader/runtime; do not assume it is a lookup count |
| Cache-on fails to replay errors | Verify resolver actually threw `UnknownHostException`, negative TTL, and identical hostname |
| Cache-off still shows only one lookup | Effective TTL is not 0 or second call did not take the same API path |
| Java command runs yet counters are missing | Check service descriptor is under `out/META-INF/services`, provider class is on system classpath, and provider name matches |
| TTL unchanged despite `-Dnetworkaddress.cache.ttl=0` | It is a security property; `-D` does not set security property values |

### Verifying Actual Security Properties

The program checks `Security.getProperty(...)` before the first `InetAddress` call. If the value is not 60 or 0 as required by the mode, the program aborts with `AssertionError` instead of producing misleading measurements.

You can instruct the JVM to print security properties during startup for diagnostics:

```powershell
java -Djava.security.debug=properties "-Djava.security.properties=$cacheOnUrl" -Djava.net.preferIPv4Stack=true -cp out demo.cache.CacheProbeCheck cached
```

Use this debug option only when investigating configuration; logs can include many other JDK security properties.

## 10. Checklist and Extension Exercise

- [ ] Provider constructor is called exactly once per JVM.
- [ ] `provider.get(Configuration)` is called exactly once to install the resolver.
- [ ] Positive hostname returns the right IP across all five calls.
- [ ] With positive TTL 60, `lookupByName` runs only once for that hostname.
- [ ] Negative hostname throws `UnknownHostException` across all five calls.
- [ ] With negative TTL 60, `lookupByName` runs only once for that hostname.
- [ ] With both TTLs set to 0, the resolver is invoked five times for each hostname.
- [ ] Both modes run in two separate JVMs.
- [ ] Cache properties are confirmed via `Security.getProperty`.
- [ ] Test does not call the resolver directly and does not vary hostnames across calls.
- [ ] Service descriptor is discovered via the system class loader.
- [ ] Fixture does not depend on public DNS.

**Exercise:** Change both TTLs from 60 to 2 seconds and add another call after waiting at least 3 seconds in the same JVM. Observe both positive and negative resolver counters increment after the entries expire. Then try setting `networkaddress.cache.stale.ttl` higher than the positive TTL and make the resolver fail on refresh; describe the difference between a valid cache hit and serving a stale result after refresh failure.

**Completion Criteria:** You can prove with counters that positive and negative caches suppress repeated lookups before TTL expiration; distinguish provider installation count from resolver request counts; configure TTLs properly via security properties; and explain why the two modes require independent JVMs.

## References

- [Javadoc InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): caching of positive and negative name resolution results, and TTL security properties.
- [Networking Properties – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html): positive, negative, and stale address caches; confirms these are security properties.
- [The Security Properties File – Java SE 25](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html): loading an extra security properties file via `java.security.properties`, append/override behavior, and setting properties programmatically.
- [Javadoc InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): contract for resolver lookup methods.
- [Javadoc InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider SPI and `get(Configuration)`.
- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): introduces the resolver SPI in Java 18.
