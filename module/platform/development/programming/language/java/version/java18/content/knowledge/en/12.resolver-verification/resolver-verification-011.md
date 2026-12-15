# Configuring TTL in an Isolated Test Environment Without Relying on Internal Cache Clearing

## 1. Objective and Context

Since Java 18, the **Internet-Address Resolution SPI** (JEP 418) has allowed applications to supply an `InetAddressResolverProvider` so `InetAddress` uses a custom resolver. This mechanism remains useful on modern JDKs for testing name resolution contracts.

When testing `InetAddress` caching, a common difficulty is that **a second lookup of the same hostname can return a cached result**, so mutating a fixture or invoking the resolver again may not immediately change the outcome. Using reflection to clear private JDK cache fields makes tests brittle because internal implementation details can change.

This lesson builds a repeatable test environment by **starting a fresh JVM for each TTL configuration**. Each JVM loads its own security properties file and uses a mock provider; all lookups go through `InetAddress.getAllByName`, which is the cached API path under test.

After this lesson, you will be able to:

- Configure **positive TTL** and **negative TTL** using Java security properties.
- Distinguish a single `InetAddressResolverProvider.get(Configuration)` call from multiple `InetAddressResolver.lookupByName(...)` calls.
- Verify cache-enabled and cache-disabled behavior via actual resolver invocation counts.
- Run both cache states in **two independent JVM processes**, without relying on internal cache clearing, Java agents, reflection, or `--add-opens`.
- Understand why wall-clock TTL expiration tests require attention to latency and timers.

> Scope: uses only public APIs still supported on modern JDKs. Examples rely on the SPI contract introduced in Java 18 and current security properties.

## 2. TTL Is a Security Property

`InetAddress` caches both **positive** and **negative** hostname resolution results. The following Java security properties control retention duration:

| Property | Meaning | Lesson Values |
| --- | --- | --- |
| `networkaddress.cache.ttl` | Duration to retain positive name resolution results | `120` seconds when enabled; `0` when disabled |
| `networkaddress.cache.negative.ttl` | Duration to retain failed results (`UnknownHostException`) | `120` seconds when enabled; `0` when disabled |
| `networkaddress.cache.stale.ttl` | Duration to retain an expired positive entry when refresh fails | `0` to eliminate stale-entry variables |

For positive/negative TTLs, `0` disables caching and negative values, per the networking properties documentation, cache forever. Positive values are measured in **seconds**. The default positive TTL may depend on the JDK; the default negative TTL in Java SE 25 documentation is 10 seconds. This lesson sets explicit values so it does not depend on defaults.

`networkaddress.cache.stale.ttl` is also a current security property. When `0` or unset, stale names are not used. If stale TTL exceeds positive TTL, positive TTL can act as a refresh interval; that is a separate test, so the main lesson sets stale TTL to `0`.

**Security property vs. system property:**

```text
# Correct: JVM argument to load a security properties file.
-Djava.security.properties=file:/.../cache-enabled.security

# Wrong for this purpose: only sets a system property, does not change the TTL security property.
-Dnetworkaddress.cache.ttl=120
```

`System.setProperty("networkaddress.cache.ttl", "120")` also fails to configure the cache TTL. `Security.setProperty(...)` can set a security property before the JDK reads the policy, but it is sensitive to initialization timing. Loading a security properties file **before `main` runs** makes the test more reproducible.

Per Oracle documentation, `-Djava.security.properties=<URL>` **appends** the file to the default security configuration and lets duplicate keys in the extra file override earlier values. Do not use the double-equals form (`java.security.properties==<URL>`), as it replaces the entire master security configuration.

## 3. Designing an Isolated Test Environment

The example uses two hostnames under `.invalid` and an IPv4 address in the `192.0.2.0/24` documentation range:

| Hostname | Fixture Behavior | Tests |
| --- | --- | --- |
| `hit.ttl-test.invalid` | Returns IPv4 `192.0.2.17` | Positive result caching |
| `miss.ttl-test.invalid` | Throws `UnknownHostException` | Negative result caching |

The fixture resolver handles names directly, requiring no public DNS or access to real endpoints.

Project layout:

```text
ttl-isolation-demo/
  src/demo/ttl/
    ProbeCounters.java
    TtlFixtureResolver.java
    TtlFixtureProvider.java
    TtlChildCheck.java
    TtlIsolatedRunner.java
  config/
    cache-enabled.security
    cache-disabled.security
  out/
    demo/ttl/
    META-INF/services/
      java.net.spi.InetAddressResolverProvider
```

File `config/cache-enabled.security`:

```properties
networkaddress.cache.ttl=120
networkaddress.cache.negative.ttl=120
networkaddress.cache.stale.ttl=0
```

File `config/cache-disabled.security`:

```properties
networkaddress.cache.ttl=0
networkaddress.cache.negative.ttl=0
networkaddress.cache.stale.ttl=0
```

The parent program `TtlIsolatedRunner` launches two child JVMs:

```mermaid
flowchart TD
    A[TtlIsolatedRunner] --> B["Child JVM A: TTL 120/120"]
    A --> C["Child JVM B: TTL 0/0"]
    B --> D["TtlChildCheck cached"]
    C --> E["TtlChildCheck uncached"]
    D --> F["JVM A's own provider + resolver + cache"]
    E --> G["JVM B's own provider + resolver + cache"]
```

Each JVM has its own cache, provider instance, and static counters. The two runs differ only in **TTL enabled/disabled**; hostnames, resolver, invocation counts, and API calls stay identical.

## 4. Test Provider and Resolver with Counters

To measure real behavior through `InetAddress`, we need counters for **the provider installation phase** and **the resolver per-hostname handling phase**. We do not need `System.setProperty` to store measurement data because all code runs on the same classpath inside one child JVM; static counters suffice.

### 4.1. Counters

Create `src/demo/ttl/ProbeCounters.java`:

```java
package demo.ttl;

import java.util.concurrent.atomic.AtomicInteger;

final class ProbeCounters {
    static final AtomicInteger PROVIDER_CREATED = new AtomicInteger();
    static final AtomicInteger PROVIDER_GETS = new AtomicInteger();
    static final AtomicInteger POSITIVE_LOOKUPS = new AtomicInteger();
    static final AtomicInteger NEGATIVE_LOOKUPS = new AtomicInteger();

    private ProbeCounters() {
    }
}
```

`AtomicInteger` makes each increment atomic; the lesson runs lookups sequentially so it does not depend on multi-thread scheduling. Each child JVM gets its own `ProbeCounters` copy initialized to 0.

### 4.2. Resolver Returning Intentional Success or Failure

Create `src/demo/ttl/TtlFixtureResolver.java`:

```java
package demo.ttl;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.util.Objects;
import java.util.stream.Stream;

public final class TtlFixtureResolver implements InetAddressResolver {
    private static final String HIT = "hit.ttl-test.invalid";
    private static final String MISS = "miss.ttl-test.invalid";
    private static final byte[] FIXTURE_IP = {(byte) 192, 0, 2, 17};

    @Override
    public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
            throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");

        if (HIT.equals(host)) {
            ProbeCounters.POSITIVE_LOOKUPS.incrementAndGet();
            if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                throw new UnknownHostException(
                        "Policy does not allow fixture IPv4");
            }
            // No nested lookup: construct InetAddress directly from bytes.
            return Stream.of(InetAddress.getByAddress(host, FIXTURE_IP));
        }

        if (MISS.equals(host)) {
            ProbeCounters.NEGATIVE_LOOKUPS.incrementAndGet();
            throw new UnknownHostException(
                    "Fixture has no address for " + host);
        }

        throw new UnknownHostException("Host outside fixture: " + host);
    }

    @Override
    public String lookupByAddress(byte[] addr)
            throws UnknownHostException {
        Objects.requireNonNull(addr, "addr");
        if (addr.length != 4 && addr.length != 16) {
            throw new IllegalArgumentException(
                    "IPv4 must have 4 bytes, IPv6 must have 16 bytes");
        }
        throw new UnknownHostException(
                "This fixture has no reverse mapping");
    }
}
```

The resolver accesses neither DNS nor the network. The two counters increment only when `lookupByName` **is actually called** for the corresponding fixture hostname. A positive lookup returns an `InetAddress`, while a negative lookup throws `UnknownHostException`; these are precisely the two result types that `InetAddress`'s cache can store.

### 4.3. Provider Discovered by the JDK via ServiceLoader

Create `src/demo/ttl/TtlFixtureProvider.java`:

```java
package demo.ttl;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Objects;

public final class TtlFixtureProvider extends InetAddressResolverProvider {
    public TtlFixtureProvider() {
        ProbeCounters.PROVIDER_CREATED.incrementAndGet();
    }

    @Override
    public String name() {
        return "ttl-isolation-fixture";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        ProbeCounters.PROVIDER_GETS.incrementAndGet();
        return new TtlFixtureResolver();
    }
}
```

Register the provider with a file having no extension:

```text
out/META-INF/services/java.net.spi.InetAddressResolverProvider
```

Exact single-line content:

```text
demo.ttl.TtlFixtureProvider
```

For classpath execution, the descriptor must reside at the **root of the classpath output**. Per the `InetAddressResolverProvider` contract, the JDK discovers providers via the system class loader, installs the resolver from the first provider selected, and routes subsequent lookups to this system-wide resolver. Consequently, `PROVIDER_GETS` and `POSITIVE_LOOKUPS`/`NEGATIVE_LOOKUPS` measure **two distinct phases**.

## 5. Child JVM Verifying Cache-Enabled and Cache-Disabled States

Create `src/demo/ttl/TtlChildCheck.java`:

```java
package demo.ttl;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.security.Security;

public final class TtlChildCheck {
    private static final String HIT = "hit.ttl-test.invalid";
    private static final String MISS = "miss.ttl-test.invalid";
    private static final int REPEATS = 4;

    private static void require(boolean ok, String message) {
        if (!ok) {
            throw new AssertionError(message);
        }
    }

    private static void verifySecurityProperties(boolean cacheEnabled) {
        String ttl = cacheEnabled ? "120" : "0";

        require(ttl.equals(Security.getProperty("networkaddress.cache.ttl")),
                "Wrong positive TTL: "
                + Security.getProperty("networkaddress.cache.ttl"));

        require(ttl.equals(
                        Security.getProperty("networkaddress.cache.negative.ttl")),
                "Wrong negative TTL: "
                + Security.getProperty("networkaddress.cache.negative.ttl"));

        require("0".equals(
                        Security.getProperty("networkaddress.cache.stale.ttl")),
                "Stale TTL must be 0 in this test");
    }

    private static void verifyPositive(boolean cacheEnabled)
            throws Exception {
        for (int attempt = 1; attempt <= REPEATS; attempt++) {
            InetAddress[] results = InetAddress.getAllByName(HIT);
            require(results.length == 1, "Fixture must have exactly one IPv4");
            require("192.0.2.17".equals(results[0].getHostAddress()),
                    "Wrong fixture address");

            int expected = cacheEnabled ? 1 : attempt;
            require(ProbeCounters.POSITIVE_LOOKUPS.get() == expected,
                    "Wrong positive lookup count at attempt " + attempt);
            require(ProbeCounters.PROVIDER_GETS.get() == 1,
                    "Provider.get must be called once");
            require(ProbeCounters.PROVIDER_CREATED.get() == 1,
                    "Provider constructor must be called once");
        }
    }

    private static void verifyNegative(boolean cacheEnabled)
            throws Exception {
        for (int attempt = 1; attempt <= REPEATS; attempt++) {
            try {
                InetAddress.getAllByName(MISS);
                throw new AssertionError("Fixture must throw UnknownHostException");
            } catch (UnknownHostException expectedFailure) {
                // Same exception type whether from resolver or negative cache.
            }

            int expected = cacheEnabled ? 1 : attempt;
            require(ProbeCounters.NEGATIVE_LOOKUPS.get() == expected,
                    "Wrong negative lookup count at attempt " + attempt);
            require(ProbeCounters.PROVIDER_GETS.get() == 1,
                    "Cache must not cause JDK to reinstall provider");
        }
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 1,
                "Usage: TtlChildCheck cached | uncached");
        require("cached".equals(args[0]) || "uncached".equals(args[0]),
                "Mode must be cached or uncached");

        boolean cacheEnabled = "cached".equals(args[0]);

        // Read actual configuration before calling InetAddress for the first time.
        verifySecurityProperties(cacheEnabled);

        require(ProbeCounters.PROVIDER_CREATED.get() == 0,
                "Provider already initialized before test");
        require(ProbeCounters.PROVIDER_GETS.get() == 0,
                "Resolver already installed before test");
        require(ProbeCounters.POSITIVE_LOOKUPS.get() == 0,
                "Positive resolver counter did not start at 0");
        require(ProbeCounters.NEGATIVE_LOOKUPS.get() == 0,
                "Negative resolver counter did not start at 0");

        verifyPositive(cacheEnabled);
        verifyNegative(cacheEnabled);

        int expectedLookups = cacheEnabled ? 1 : REPEATS;
        require(ProbeCounters.POSITIVE_LOOKUPS.get() == expectedLookups,
                "Wrong total positive lookups");
        require(ProbeCounters.NEGATIVE_LOOKUPS.get() == expectedLookups,
                "Wrong total negative lookups");

        System.out.println("Mode: " + args[0]);
        System.out.println("Provider created: "
                + ProbeCounters.PROVIDER_CREATED.get());
        System.out.println("Provider get: "
                + ProbeCounters.PROVIDER_GETS.get());
        System.out.println("Positive lookups: "
                + ProbeCounters.POSITIVE_LOOKUPS.get());
        System.out.println("Negative lookups: "
                + ProbeCounters.NEGATIVE_LOOKUPS.get());
        System.out.println("PASS: isolated TTL verification");
    }
}
```

The program checks the **effective security properties** via `Security.getProperty`; simply checking the config filename or command-line variables is insufficient. If the file failed to load, the test stops immediately with `AssertionError` rather than silently using the default TTL.

Resolver execution counts are checked after **each** call:

- `cached` mode: one positive and one negative lookup on the first call; the next three calls hit the cache, so the counters remain 1.
- `uncached` mode: every call reaches the resolver; counters increment 1, 2, 3, 4.
- Both modes expect `PROVIDER_CREATED == 1` and `PROVIDER_GETS == 1` once lookups begin.

The test runs calls sequentially to avoid concurrency variables. A 120-second TTL is chosen so all four calls complete well before entry expiration; no `Thread.sleep` or cache clearing is needed.

## 6. Parent Program Launching Two Independent JVMs

To prevent one test from inadvertently reusing another test's cache, create `src/demo/ttl/TtlIsolatedRunner.java`. This class does not call `InetAddress` to resolve anything; it simply prepares two Java commands and launches each child JVM:

```java
package demo.ttl;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;

public final class TtlIsolatedRunner {
    private static String javaExecutable() {
        String name = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win")
                ? "java.exe" : "java";
        return Path.of(System.getProperty("java.home"), "bin", name)
                .toString();
    }

    private static void launch(String mode, String configFile)
            throws Exception {
        Path securityFile = Path.of("config", configFile)
                .toAbsolutePath().normalize();
        if (!Files.isRegularFile(securityFile)) {
            throw new IllegalStateException(
                    "Missing config file: " + securityFile);
        }

        List<String> command = List.of(
                javaExecutable(),
                "-Djava.security.properties=" + securityFile.toUri(),
                "-Djava.net.preferIPv4Stack=true",
                "-cp",
                System.getProperty("java.class.path"),
                "demo.ttl.TtlChildCheck",
                mode
        );

        System.out.println("Running isolated JVM: " + mode);
        Process process = new ProcessBuilder(command)
                .inheritIO()
                .start();
        int exitCode = process.waitFor();

        if (exitCode != 0) {
            throw new AssertionError(
                    "Child JVM failed: mode=" + mode
                    + ", exitCode=" + exitCode);
        }
    }

    public static void main(String[] args) throws Exception {
        launch("cached", "cache-enabled.security");
        launch("uncached", "cache-disabled.security");
        System.out.println("PASS: both child JVMs");
    }
}
```

Three details ensure test isolation:

1. `securityFile.toUri()` produces a valid `file:` URL from the path on the running OS. There is no manual path-separator concatenation.
2. `new ProcessBuilder(command)` launches a **new OS process**. It is not a Java method call in the same class loader; static counters and caches from the first child JVM do not exist in the second.
3. `process.waitFor()` checks the exit code. If a child JVM reports a TTL configuration error or assertion failure, the runner fails rather than treating the whole suite as PASS.

The two child JVMs run sequentially so console output is ordered cleanly; the lifetime of the first child process has no effect on the TTL of the second.

## 7. Compiling and Running

The examples use `javac --release 18` to restrict APIs to Java 18, remaining compatible with Java 18 and newer platforms. No Gradle, third-party libraries, or internal module opens are required.

From the `ttl-isolation-demo` directory, on **Windows PowerShell**:

```powershell
New-Item -ItemType Directory -Force -Path out, config, "out/META-INF/services" | Out-Null

javac --release 18 -d out src/demo/ttl/ProbeCounters.java src/demo/ttl/TtlFixtureResolver.java src/demo/ttl/TtlFixtureProvider.java src/demo/ttl/TtlChildCheck.java src/demo/ttl/TtlIsolatedRunner.java

$descriptor = "out/META-INF/services/java.net.spi.InetAddressResolverProvider"
[System.IO.File]::WriteAllText(
  $descriptor,
  "demo.ttl.TtlFixtureProvider" + [Environment]::NewLine,
  [System.Text.UTF8Encoding]::new($false)
)

@(
  "networkaddress.cache.ttl=120",
  "networkaddress.cache.negative.ttl=120",
  "networkaddress.cache.stale.ttl=0"
) | Set-Content -Encoding Ascii -Path config/cache-enabled.security

@(
  "networkaddress.cache.ttl=0",
  "networkaddress.cache.negative.ttl=0",
  "networkaddress.cache.stale.ttl=0"
) | Set-Content -Encoding Ascii -Path config/cache-disabled.security

java -cp out demo.ttl.TtlIsolatedRunner
```

**Bash/Linux/macOS**:

```bash
mkdir -p out/META-INF/services config
javac --release 18 -d out src/demo/ttl/ProbeCounters.java src/demo/ttl/TtlFixtureResolver.java src/demo/ttl/TtlFixtureProvider.java src/demo/ttl/TtlChildCheck.java src/demo/ttl/TtlIsolatedRunner.java

printf '%s\n' 'demo.ttl.TtlFixtureProvider' > out/META-INF/services/java.net.spi.InetAddressResolverProvider

printf '%s\n' 'networkaddress.cache.ttl=120' 'networkaddress.cache.negative.ttl=120' 'networkaddress.cache.stale.ttl=0' > config/cache-enabled.security
printf '%s\n' 'networkaddress.cache.ttl=0' 'networkaddress.cache.negative.ttl=0' 'networkaddress.cache.stale.ttl=0' > config/cache-disabled.security

java -cp out demo.ttl.TtlIsolatedRunner
```

The service descriptor is written as UTF-8 without BOM. PowerShell 5.1 can emit a BOM with some UTF-8 write methods, so the example uses `UTF8Encoding(false)`. Both security properties files contain only ASCII characters; `Set-Content -Encoding Ascii` is suitable for this configuration data.

## 8. Expected Output and Significance

When running `java -cp out demo.ttl.TtlIsolatedRunner`, the two child JVMs print in turn:

```text
Running isolated JVM: cached
Mode: cached
Provider created: 1
Provider get: 1
Positive lookups: 1
Negative lookups: 1
PASS: isolated TTL verification
Running isolated JVM: uncached
Mode: uncached
Provider created: 1
Provider get: 1
Positive lookups: 4
Negative lookups: 4
PASS: isolated TTL verification
PASS: both child JVMs
```

Observation matrix:

| Measurement After 4 Queries for the Same Hostname | TTL 120 Seconds | TTL 0 Seconds |
| --- | ---: | ---: |
| Number of child JVMs | 1 | 1 |
| Number of provider instances created | 1 | 1 |
| Number of `provider.get(Configuration)` calls | 1 | 1 |
| Number of `lookupByName` calls for successful hostname | 1 | 4 |
| Number of `lookupByName` calls for failing hostname | 1 | 4 |
| Number of times caller receives address successfully | 4 | 4 |
| Number of times caller receives `UnknownHostException` | 4 | 4 |

**Key point:** TTL changes how many times `lookupByName` is called, but it does not cause the provider to be reinitialized on every cache miss. The provider's job is to install the JVM-wide resolver, while the resolver performs individual name resolutions. On a cache hit, the result is returned before the resolver has to process another lookup.

Both the positive and negative groups query the **exact same hostname** within each group. Thus, the difference in counters comes from cache policy, not from changing the cache key.

The negative cache case can be misleading: all four calls throw `UnknownHostException`, even though the resolver actually threw only once in cached mode. The caller observing four errors does not mean the resolver handled four lookups.

## 9. When You Need to Test Exact TTL Expiration Timing

The `120` and `0` modes are well suited for verifying **cached vs. uncached** without relying on clocks. Testing expiration and refresh requires a separate test with careful attention to timing variance.

Extension example: create `config/cache-short.security` in a **new child JVM**:

```properties
networkaddress.cache.ttl=1
networkaddress.cache.negative.ttl=1
networkaddress.cache.stale.ttl=0
```

In a variant of `TtlChildCheck` for short TTLs, you could do:

```java
InetAddress.getAllByName("hit.ttl-test.invalid");
// Immediately after the first call: positive resolver counter = 1.

Thread.sleep(2_000L);

InetAddress.getAllByName("hit.ttl-test.invalid");
// After the 1-second TTL expires: expect resolver to be called again.
```

This is an expiration test exercise and **not** a snippet to run directly inside the two main modes, because `TtlChildCheck` currently accepts only `cached` or `uncached`. Add an `expires` mode and corresponding `Security.getProperty` checks if you want to automate it.

For wall-clock-based tests:

- Measure elapsed intervals with `System.nanoTime()` if elapsed-time diagnostics are needed.
- Use a wait longer than the TTL to avoid boundary races; do not deduce from `Thread.sleep(1_000)` that exactly one second elapsed and every scheduler behaved as desired.
- Run a fresh JVM and use a fresh fixture hostname to isolate state; do not attempt to mutate `InetAddress`'s cache map directly.
- When testing stale TTL, simulate both a **failed refresh** and the stale-retention policy; that is additional behavior beyond standard positive/negative caching.

For integration tests requiring high stability, prefer the basic 120/0 TTL checks for exact assertions and isolate time-based expiration checks in a separate suite with generous timing margins.

## 10. Common Errors and Diagnostics

| Symptom | Causes to Check |
| --- | --- |
| `Security.getProperty("networkaddress.cache.ttl")` differs from file | `java.security.properties` argument may be missing, file URL malformed, or file not loaded |
| Set `-Dnetworkaddress.cache.ttl=0` yet still caching | That is a **system property**; the JVM needs a **security property** |
| Ran cached then uncached in same JVM and results did not change | Both cases are reusing the already-initialized cache, policy, or resolver |
| `PROVIDER_GETS == 0` after querying hostname | Missing service descriptor at classpath root, wrong provider name, or another provider selected |
| `POSITIVE_LOOKUPS == 0` even though API returned an address | May have queried an IP literal, received a cached result, or not used the fixture provider |
| Cache enabled yet lookup count always increases | TTL not loaded, hostname changed between calls, entry expired, or environment uses a different path |
| Cache disabled yet lookup count does not increase | TTL `0` not actually in effect or calling an API outside the hostname resolution path |
| `UnknownHostException` appears four times | Only shows the caller received the error four times; check `NEGATIVE_LOOKUPS` to see how often the resolver ran |
| Wrong results when running multiple tests in parallel | Tests may be sharing one JVM/cache and overlapping lookups; use separate JVMs and separate fixtures |
| `ProcessBuilder` fails to launch child JVM | Check `java.home/bin/java`, classpath, and existence of the security property file |

### 10.1. Do Not Clear the Cache via Reflection

Some legacy code attempts to access private fields on `InetAddress` or open modules via `--add-opens` to clear the cache map. That depends on a specific JDK's internal layout, is blocked by strong encapsulation, and risks clearing state shared with other tests.

In this lesson, simply launching two fresh JVMs suffices. Old cache layers, negative entries, and static resolvers from the previous JVM terminate with that process.

### 10.2. Do Not Call the Resolver Directly When Measuring InetAddress Caching

```java
// Tests resolver logic, DOES NOT measure InetAddress caching.
TtlFixtureResolver resolver = new TtlFixtureResolver();
resolver.lookupByName(
        "hit.ttl-test.invalid",
        InetAddressResolver.LookupPolicy.of(
                InetAddressResolver.LookupPolicy.IPV4));
```

Direct calls bypass `InetAddress`'s cache. To measure JDK-level TTL, call `InetAddress.getByName` or `InetAddress.getAllByName` with a real hostname.

Likewise, `InetAddress.getByAddress(bytes)` only constructs an object from IP bytes, and `InetAddress.getByName("192.0.2.17")` takes an IPv4 literal that is parsed directly; neither is suitable for proving the forward resolver ran.

### 10.3. Do Not Change Configuration After the Cache Has Initialized

Even if `Security.setProperty` updates a value readable via `Security.getProperty`, an already-initialized cache policy or cache object does not necessarily re-read it. Changing the property and calling the same hostname in the same JVM does not prove the new TTL took effect.

When testing a different TTL, swap the security property file and **start a fresh child JVM**.

### 10.4. Do Not Confuse JDK Caching with Network Caching

The lesson's fixture does not query public DNS, so the counters measure strictly how many times the JDK called the resolver SPI. In a real system, a custom resolver may also call the built-in resolver, OS, DNS server, or service discovery; each layer may have its own caching policy.

If provider counters stay unchanged while real DNS traffic occurs, identify which layer initiated the request. This lesson proves only `InetAddress` caching behavior along the hostname-to-custom-resolver path.

## 11. Checklist and Extension Exercises

- [ ] Each TTL case runs in **a fresh JVM** with its own security properties.
- [ ] The cache-enabled file sets positive/negative TTL to `120` and stale TTL to `0`.
- [ ] The cache-disabled file sets positive/negative TTL to `0`.
- [ ] The child JVM verifies the active TTL via `Security.getProperty` before lookups.
- [ ] The service descriptor is at `out/META-INF/services` with the exact provider name.
- [ ] Each JVM instantiates one provider and calls `get(Configuration)` once.
- [ ] In cached mode, four queries for the positive hostname call the resolver once.
- [ ] In cached mode, four queries for the negative hostname call the resolver once.
- [ ] In uncached mode, each hostname is processed by the resolver four times.
- [ ] All negative cases throw `UnknownHostException` to the caller.
- [ ] No reflection, private cache access, `--add-opens`, or cache-clearing hacks are used.
- [ ] No public DNS is required, and no network-dependent runs occur.

**Exercise 1:** Add a third mode `expires` with both positive/negative TTL set to 1 second. In a separate child JVM, look up a hostname, wait long enough, and look it up again. Record the counters before and after; explain why this test needs timing margins and should not replace the entire cache-on/cache-off suite.

**Exercise 2:** Write a test with two distinct positive hostnames. Repeat one hostname several times in cached mode and query the other hostname once. Explain cache keying by hostname, and confirm the provider installation count still does not increase for the second hostname.

**Exercise 3:** Add checks for both `Security.getProperty("networkaddress.cache.ttl")` and `System.getProperty("networkaddress.cache.ttl")` in the child JVM. Explain why only the first reflects the security property governing the cache.

**Completion Criteria:** You can swap TTLs without touching JDK internals; run each configuration in an isolated JVM; verify both positive and negative caching via resolver counters; and distinguish provider installation from actual hostname resolution counts.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver SPI mechanism introduced in Java 18.
- [InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): positive/negative caching, TTLs, and name resolution APIs.
- [Networking Properties – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html): positive, negative, and stale address cache security properties.
- [The Security Properties File – Java SE 25](https://docs.oracle.com/en/java/javase/25/security/security-properties-file.html): loading files via `java.security.properties`, append/override syntax, and security property values.
- [InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): `lookupByName`/`lookupByAddress` contract.
- [InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider SPI, discovery, and `get(Configuration)`.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) and [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737): `.invalid` domain and TEST-NET IPv4 addresses for examples.
