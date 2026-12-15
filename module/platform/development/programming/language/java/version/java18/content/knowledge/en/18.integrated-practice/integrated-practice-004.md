# Integrating a Resolver Provider to Map Test Hostnames to Fixtures and Verifying in Isolated JVMs

## 1. Exercise Objective

Since **Java 18**, the JDK provides the **Internet-Address Resolution SPI** (JEP 418), consisting of `InetAddressResolverProvider` and `InetAddressResolver`. These APIs remain supported on modern JDKs, allowing customization of how `java.net.InetAddress` resolves hostnames to IP addresses and performs reverse lookups.

This integrated lab builds a small provider to:

1. Map test-environment hostnames to fixed fixture IPs.
2. Prevent undeclared fixture hostnames from leaking to external DNS.
3. Delegate hostnames outside the fixture namespace to the JDK's built-in resolver.
4. Register the provider using `ServiceLoader`.
5. Compare **two separate JVM processes**: a JVM without the provider loaded and a JVM with the provider.
6. Verify forward lookup, reverse lookup, missing-host lookup, address policy, and caching.

This is a lesson on Java networking and API contract verification, not a DNS server or production network routing system.

> **Requirement:** JDK 18 or later. Use only public APIs and the current SPI mechanism; do not use internal `sun.net.spi.nameservice` classes or unsupported legacy mechanisms.

## 2. Hostname Fixtures and Solution Options

Suppose the application needs two hostnames for testing:

| Hostname | IPv4 Fixture | Purpose |
| --- | --- | --- |
| `alpha.fixture.test` | `127.0.0.42` | Simulated service A |
| `beta.fixture.test` | `127.0.0.43` | Simulated service B |
| `missing.fixture.test` | No mapping | Testing `UnknownHostException` |

The `.test` suffix is reserved by IANA for testing, not production service domains. Addresses in `127.0.0.0/8` belong to IPv4 loopback. In this lab, we only resolve hostnames; no TCP services need to listen on those IPs.

| Hostname Handling Option | Scope | When to Use |
| --- | --- | --- |
| Editing OS hosts file | May affect multiple processes on the machine | Manual experiments on a dedicated machine |
| `-Djdk.net.hosts.file=...` | JVM's built-in resolver reads the specified hosts file | Fixed mapping tests without needing a custom SPI |
| `InetAddressResolverProvider` | System-wide resolver within **a single JVM** | Testing custom resolution logic, fallback, SPI discovery |
| Injecting an app resolver interface | Per component | Unit tests when application code controls where the resolver is called |

If you only need to map a few names to IPs, `jdk.net.hosts.file` is usually simpler. Here we intentionally write a provider to practice SPI, ServiceLoader, fallback, and process-level isolation.

## 3. The `InetAddressResolverProvider` Contract

Components:

- `InetAddress`: application API called via `getByName`, `getAllByName`, and `getCanonicalHostName`.
- `InetAddressResolverProvider`: factory for a custom resolver.
- `InetAddressResolver`: implements `lookupByName` and `lookupByAddress`.
- `InetAddressResolver.LookupPolicy`: describes IPv4/IPv6 address families and preference order.
- `InetAddressResolverProvider.Configuration`: provides `builtinResolver()` for delegation.

Processing flow:

```text
InetAddress.getAllByName(host)
             |
             v
JVM system-wide resolver
             |
             v
FixtureResolverProvider
             |
             +-- host in fixture.test?
             |          |
             |          +-- Mapped & policy allows IPv4
             |          |          |
             |          |          v
             |          |    Return 127.0.0.x
             |          |
             |          +-- Unmapped name
             |                     |
             |                     v
             |             UnknownHostException
             |
             +-- host outside fixture namespace
                        |
                        v
            configuration.builtinResolver()
```

According to the API, after VM initialization completes, the first lookup that requires resolution causes `InetAddress` to use `ServiceLoader` via the **system class loader** to locate providers. The first provider found creates the system-wide resolver; if none is found, the JDK uses the built-in resolver.

Discovery order across multiple providers is implementation-specific. This lab packages only one provider so results never depend on ordering.

Note: very early lookups before VM bootstrap completes may still use the built-in resolver. Do not design tests expecting the provider to intercept every JVM bootstrap step.

## 4. Test Project Layout

```text
resolver-lab/
├── src/
│   ├── demo/
│   │   ├── FixtureResolverProvider.java
│   │   └── ResolverProbe.java
│   └── META-INF/
│       └── services/
│           └── java.net.spi.InetAddressResolverProvider
├── lab-hosts
└── build/
    ├── classes/
    └── fixture-provider.jar
```

- `FixtureResolverProvider.java`: SPI implementation.
- `ResolverProbe.java`: verification program with assertions.
- `src/META-INF/services/...`: ServiceLoader registration file.
- `lab-hosts`: dedicated hosts file to test the fallback branch without querying public DNS.
- `build/classes`: compiled classes **without** the service descriptor.
- `build/fixture-provider.jar`: classes **and** the service descriptor.

Key point: the baseline must run with `build/classes`, while the provider test must run with the JAR. If both classpaths contain the service descriptor, you are no longer testing two different resolver configurations.

## 5. `FixtureResolverProvider` Code

Create `src/demo/FixtureResolverProvider.java`:

```java
package demo;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Locale;
import java.util.Objects;
import java.util.stream.Stream;

public final class FixtureResolverProvider
        extends InetAddressResolverProvider {

    private static final byte[] ALPHA = {127, 0, 0, 42};
    private static final byte[] BETA  = {127, 0, 0, 43};

    public FixtureResolverProvider() {
        // ServiceLoader needs a public no-arg constructor.
    }

    @Override
    public String name() {
        return "fixture-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration);

        // Do not call InetAddress.getByName here:
        // installation is itself triggered by name lookup.
        InetAddressResolver builtIn = configuration.builtinResolver();
        System.err.println("[fixture-provider] installed");

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {

                Objects.requireNonNull(host);
                Objects.requireNonNull(policy);
                String key = normalize(host);

                if (key.equals("fixture.test")
                        || key.endsWith(".fixture.test")) {
                    byte[] bytes = switch (key) {
                        case "alpha.fixture.test" -> ALPHA;
                        case "beta.fixture.test" -> BETA;
                        default -> null;
                    };

                    boolean supportsIPv4 =
                        (policy.characteristics() & LookupPolicy.IPV4) != 0;

                    if (bytes == null || !supportsIPv4) {
                        throw new UnknownHostException(host);
                    }

                    System.err.println("[fixture-provider] forward " + key);

                    // Build from bytes, with no recursive DNS lookup.
                    return Stream.of(InetAddress.getByAddress(key, bytes));
                }

                return builtIn.lookupByName(host, policy);
            }

            @Override
            public String lookupByAddress(byte[] address)
                    throws UnknownHostException {

                Objects.requireNonNull(address);
                if (address.length != 4 && address.length != 16) {
                    throw new IllegalArgumentException(
                        "IP length must be 4 or 16 bytes"
                    );
                }

                if (Arrays.equals(address, ALPHA)) {
                    System.err.println("[fixture-provider] reverse alpha");
                    return "alpha.fixture.test";
                }
                if (Arrays.equals(address, BETA)) {
                    System.err.println("[fixture-provider] reverse beta");
                    return "beta.fixture.test";
                }

                return builtIn.lookupByAddress(address);
            }
        };
    }

    private static String normalize(String host) {
        String key = host.toLowerCase(Locale.ROOT);
        return key.endsWith(".")
            ? key.substring(0, key.length() - 1)
            : key;
    }
}
```

### 5.1. Avoiding Recursive Name Lookups

In `lookupByName`, use:

```java
InetAddress.getByAddress(key, bytes)
```

This method constructs an `InetAddress` from raw IP bytes without invoking the resolver for name lookup. Calling `InetAddress.getByName(host)` here could loop back into the system-wide resolver currently handling the request, causing recursion.

In `get(Configuration)`, only capture `builtinResolver()`—do not perform lookups or complex networking calls. The Javadoc specifically recommends keeping provider initialization simple to avoid deadlocks and class-loading cycles.

### 5.2. Protecting the Fixture Namespace

The conditional intercepts the entire `fixture.test` zone:

```java
if (key.equals("fixture.test") || key.endsWith(".fixture.test")) {
    // Known fixtures succeed, other names fail locally.
}
```

As a result, `missing.fixture.test` never falls through to the built-in resolver or DNS. Test domain names cannot leak externally due to a typo.

`normalize` canonicalizes casing with `Locale.ROOT` and strips a trailing dot if present. Consequently, `ALPHA.FIXTURE.TEST` and `alpha.fixture.test.` are treated as the same fixture.

### 5.3. `LookupPolicy` and the IPv4-Only Limit

`LookupPolicy.characteristics()` supplies bit flags `IPV4`, `IPV6`, `IPV4_FIRST`, and `IPV6_FIRST`.

Since the lab only has IPv4 fixtures:

- When the policy allows IPv4: return the single IPv4 address.
- When the policy allows only IPv6: throw `UnknownHostException`.
- Never fabricate a corresponding IPv6 address.
- No multi-address sorting is needed because each fixture currently has one address.

When extending to dual-stack, filter results by family and honor preference flags when both IPv4 and IPv6 exist.

### 5.4. Reverse Lookup and Fallback

`lookupByAddress(byte[])` accepts IPv4 (4 bytes) or IPv6 (16 bytes). From raw bytes `{127,0,0,42}`, it returns `alpha.fixture.test`; from `{127,0,0,43}`, it returns `beta.fixture.test`.

For other IPs or hostnames outside the fixture namespace, delegate to the built-in resolver provided by `Configuration`:

```java
return builtIn.lookupByName(host, policy);
return builtIn.lookupByAddress(address);
```

Do not replace those calls with `InetAddress.getAllByName` or `getCanonicalHostName` inside the resolver: those system-wide APIs can re-enter the active provider.

## 6. Registering the Provider with ServiceLoader

Create the file at the exact path:

```text
src/META-INF/services/java.net.spi.InetAddressResolverProvider
```

File content (one line):

```text
demo.FixtureResolverProvider
```

The filename must match **the fully qualified name of the service interface**; the contents must be the fully qualified class name of the provider.

Requirements:

- The provider class must be `public` and have a `public` no-argument constructor.
- The descriptor file must be packaged on the classpath or in the JAR of the JVM that uses the provider.
- Include only one provider in tests that require deterministic results.
- If the class name in the descriptor is wrong, `ServiceLoader` may throw `ServiceConfigurationError`.

For named modules, an alternative is declaring it in `module-info.java`:

```java
module demo.fixture.resolver {
    provides java.net.spi.InetAddressResolverProvider
        with demo.FixtureResolverProvider;
}
```

The main exercise uses the classpath and `META-INF/services` rather than configuring a module path at the same time to avoid added complexity.


## 7. `ResolverProbe` Program: Assertions per JVM

Create `src/demo/ResolverProbe.java`:

```java
package demo;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

public final class ResolverProbe {
    private ResolverProbe() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                "Usage: ResolverProbe baseline|fixture"
            );
        }

        switch (args[0]) {
            case "baseline" -> baseline();
            case "fixture" -> fixture();
            default -> throw new IllegalArgumentException(
                "Unknown mode: " + args[0]
            );
        }
    }

    private static void baseline() throws Exception {
        assertAddress("delegated.example.test", "127.0.0.88");
        expectUnknown("alpha.fixture.test");
        System.out.println("PASS baseline");
    }

    private static void fixture() throws Exception {
        assertAddress("alpha.fixture.test", "127.0.0.42");
        assertAddress("beta.fixture.test", "127.0.0.43");
        assertAddress("ALPHA.FIXTURE.TEST", "127.0.0.42");

        // Fallback to the built-in resolver / hosts file.
        assertAddress("delegated.example.test", "127.0.0.88");

        // Unknown fixture names cannot be sent to DNS.
        expectUnknown("missing.fixture.test");

        // This object has no pre-supplied hostname.
        InetAddress raw = InetAddress.getByAddress(
            new byte[] {127, 0, 0, 42}
        );
        assertEquals(
            "alpha.fixture.test",
            raw.getCanonicalHostName(),
            "reverse lookup"
        );

        System.out.println("PASS fixture");
    }

    private static void assertAddress(
            String hostname, String expected) throws Exception {

        InetAddress[] addresses = InetAddress.getAllByName(hostname);
        if (addresses.length != 1) {
            throw new AssertionError(
                hostname + ": expected one address, got "
                + Arrays.toString(addresses)
            );
        }

        assertEquals(
            expected,
            addresses[0].getHostAddress(),
            hostname
        );
        System.out.println("PASS " + hostname + " -> " + expected);
    }

    private static void expectUnknown(String hostname)
            throws Exception {

        try {
            InetAddress.getAllByName(hostname);
        } catch (UnknownHostException expected) {
            System.out.println("PASS unknown: " + hostname);
            return;
        }
        throw new AssertionError(
            "Expected UnknownHostException: " + hostname
        );
    }

    private static void assertEquals(
            String expected, String actual, String label) {

        if (!expected.equals(actual)) {
            throw new AssertionError(
                label + ": expected=" + expected
                + ", actual=" + actual
            );
        }
    }
}
```

Assertions throw `AssertionError` directly without using the `assert` keyword, so the `-ea` JVM flag is not needed.

### 7.1. Distinguishing the Two Modes

| Mode | Classpath | Key Outcome |
| --- | --- | --- |
| `baseline` | Compiled classes only, no service descriptor | `alpha.fixture.test` throws `UnknownHostException`. |
| `fixture` | JAR containing provider and descriptor | Alpha/beta return fixture IPs, unknown fixture fails, fallback and reverse lookup work. |

The test compares **IP values** rather than merely checking that lookup succeeds, so incorrect mappings are caught.

### 7.2. Why Does Reverse Lookup Use `getCanonicalHostName`?

The object:

```java
InetAddress raw = InetAddress.getByAddress(
    new byte[] {127, 0, 0, 42}
);
```

is constructed without a hostname. `getCanonicalHostName()` uses the system-wide resolver to perform a reverse lookup; the JDK may also verify the result via a forward lookup.

If instead you used:

```java
InetAddress known = InetAddress.getByAddress(
    "alpha.fixture.test", new byte[] {127, 0, 0, 42}
);
System.out.println(known.getHostName());
```

then `getHostName()` can return the hostname already stored in the object without calling `lookupByAddress`. Thus it is not a reliable reverse-lookup test.

## 8. A Custom Hosts File Tests Fallback Without DNS

Create `lab-hosts` in the `resolver-lab` root directory:

```text
127.0.0.88 delegated.example.test
```

When launching the JVM, pass:

```text
-Djdk.net.hosts.file=<absolute-path-to-lab-hosts>
```

Java Networking documentation describes specifying a custom hosts file for `InetAddress`, suitable for tests that should not rely on network DNS.

As a result:

- The built-in resolver knows `delegated.example.test = 127.0.0.88`.
- The built-in resolver does **not** have `alpha.fixture.test`.
- The baseline JVM checks results without the provider.
- The fixture JVM uses the provider for `alpha.fixture.test` and delegates `delegated.example.test` via `configuration.builtinResolver()`.

No OS hosts file edits or administrative privileges are required. Keep the test file limited to dummy hostnames and IPs.

## 9. Compiling and Running on Linux/macOS

From `resolver-lab`:

```sh
mkdir -p build/classes

javac -encoding UTF-8 -d build/classes \
    src/demo/FixtureResolverProvider.java \
    src/demo/ResolverProbe.java
```

`javac` only compiles classes; it **does not** automatically copy the service descriptor from `src/META-INF/services` into `build/classes`.

Package a JAR containing both classes and the descriptor:

```sh
jar --create --file build/fixture-provider.jar \
    -C build/classes . \
    -C src META-INF/services/java.net.spi.InetAddressResolverProvider
```

Inspect it:

```sh
jar --list --file build/fixture-provider.jar
```

You should see at least:

```text
demo/FixtureResolverProvider.class
demo/ResolverProbe.class
META-INF/services/java.net.spi.InetAddressResolverProvider
```

The anonymous class implementing the resolver will produce an additional class file such as `FixtureResolverProvider$1.class`; that is normal compilation output.

### 9.1. JVM A: Baseline Without Service Descriptor

```sh
java -Djdk.net.hosts.file="$PWD/lab-hosts" \
    -cp build/classes \
    demo.ResolverProbe baseline
```

Illustrative output:

```text
PASS delegated.example.test -> 127.0.0.88
PASS unknown: alpha.fixture.test
PASS baseline
```

In this JVM, the provider class is on the classpath without a service descriptor; `ServiceLoader` does not scan arbitrary classes to infer a provider.

### 9.2. JVM B: With Provider

```sh
java -Djdk.net.hosts.file="$PWD/lab-hosts" \
    -cp build/fixture-provider.jar \
    demo.ResolverProbe fixture
```

Illustrative output:

```text
[fixture-provider] installed
[fixture-provider] forward alpha.fixture.test
PASS alpha.fixture.test -> 127.0.0.42
PASS beta.fixture.test -> 127.0.0.43
PASS ALPHA.FIXTURE.TEST -> 127.0.0.42
PASS delegated.example.test -> 127.0.0.88
PASS unknown: missing.fixture.test
[fixture-provider] reverse alpha
PASS fixture
```

The `[fixture-provider]` lines are written to stderr, whereas `PASS` lines are written to stdout. The ordering after a terminal or CI interleaves both streams may differ from this example; do not write tests that depend on log ordering.

If an assertion fails, the exception aborts `main` and a standard Java launcher exits with a non-zero code.

## 10. Compiling and Running on Windows PowerShell

From `resolver-lab`, create the build directory and compile:

```powershell
New-Item -ItemType Directory -Force -Path 'build\classes' | Out-Null
javac -encoding UTF-8 -d build/classes src/demo/FixtureResolverProvider.java src/demo/ResolverProbe.java
```

Package and inspect the JAR:

```powershell
jar --create --file build/fixture-provider.jar -C build/classes . -C src META-INF/services/java.net.spi.InetAddressResolverProvider
jar --list --file build/fixture-provider.jar
```

Store the absolute path in a variable:

```powershell
$hosts = (Resolve-Path '.\lab-hosts').Path
```

Run baseline in JVM A:

```powershell
java "-Djdk.net.hosts.file=$hosts" -cp build/classes demo.ResolverProbe baseline
if ($LASTEXITCODE -ne 0) {
    throw "Baseline JVM failed"
}
```

Run fixture in JVM B:

```powershell
java "-Djdk.net.hosts.file=$hosts" -cp build/fixture-provider.jar demo.ResolverProbe fixture
if ($LASTEXITCODE -ne 0) {
    throw "Fixture JVM failed"
}
```

Each `java` invocation starts a fresh JVM. Because each command's classpath has only one entry, there is no need to handle Windows (`;`) versus Unix (`:`) classpath separators.

## 11. Why Are Separate JVMs Required?

The resolver is installed **JVM-wide**, not per test method or per thread. A provider is selected when `InetAddress` initializes the system-wide resolver after bootstrap and is then used for subsequent lookups.

Do not write tests assuming:

```java
// Not a valid isolation strategy:
// 1. Resolve a name, installing a resolver.
// 2. Load a provider JAR dynamically.
// 3. Expect the existing JVM to switch resolver.
```

Loading a JAR with a custom class loader does not guarantee replacing an already-installed resolver. This mechanism's `ServiceLoader` uses the **system class loader**, and `InetAddress` also caches both positive and negative resolution results.

The correct model:

```text
Test runner
    |
    +-- JVM A
    |     classpath: build/classes
    |     resolver: built-in
    |     alpha.fixture.test -> UnknownHostException
    |
    +-- JVM B
          classpath: build/fixture-provider.jar
          resolver: fixture provider
          alpha.fixture.test -> 127.0.0.42
```

In JUnit or other test frameworks, fork a subprocess for scenarios requiring different resolver configurations. Never rely on test-case execution order within a single JVM.

### 11.1. Optional Self-Forking with `ProcessBuilder`

The following can be saved as `ForkedResolverTest.java` to automate both runs:

```java
import java.nio.file.Path;
import java.util.List;

public final class ForkedResolverTest {
    static int run(Path javaExe, Path hosts, String cp, String mode)
            throws Exception {

        List<String> command = List.of(
            javaExe.toString(),
            "-Djdk.net.hosts.file=" + hosts.toAbsolutePath(),
            "-cp",
            cp,
            "demo.ResolverProbe",
            mode
        );

        Process child = new ProcessBuilder(command)
            .inheritIO()
            .start();

        return child.waitFor();
    }

    public static void main(String[] args) throws Exception {
        boolean windows = System.getProperty("os.name")
            .startsWith("Windows");

        Path javaExe = Path.of(
            System.getProperty("java.home"),
            "bin",
            windows ? "java.exe" : "java"
        );

        Path hosts = Path.of("lab-hosts");

        int baseline = run(
            javaExe, hosts, "build/classes", "baseline"
        );
        int fixture = run(
            javaExe, hosts, "build/fixture-provider.jar", "fixture"
        );

        if (baseline != 0 || fixture != 0) {
            throw new AssertionError(
                "Child JVM failures: " + baseline + ", " + fixture
            );
        }
        System.out.println("PASS isolated JVM runs");
    }
}
```

In CI, add timeouts and terminate timed-out child processes so jobs never hang indefinitely. For the basic lab, the two `java` commands in Section 9 or 10 are enough to verify both JVMs separately.


## 12. Summary Test Matrix

| Case | Baseline JVM | Fixture JVM | Verification Criterion |
| --- | --- | --- | --- |
| `alpha.fixture.test` | Not found | `127.0.0.42` | Only the JVM with the provider applies the fixture. |
| `beta.fixture.test` | Not found | `127.0.0.43` | Provider returns the second mapping accurately. |
| `ALPHA.FIXTURE.TEST` | Unmapped | `127.0.0.42` | Case-insensitive hostname handling. |
| `missing.fixture.test` | Unmapped | `UnknownHostException` | No fallback to DNS. |
| `delegated.example.test` | `127.0.0.88` | `127.0.0.88` | Fallback to built-in resolver configured with hosts file. |
| Raw IP `127.0.0.42` reverse | Depends on built-in mapping | `alpha.fixture.test` | Both fixture directions are consistent. |

There are two levels of claims:

- **About the contract:** the provider is discovered by `ServiceLoader` and installed system-wide; `lookupByName` and `lookupByAddress` must obey the API.
- **About the fixture data:** specific hostnames and IPs are defined strictly by this lab. They are not real server IPs and do not require listening network services.

Do not use `ping` as the sole test for the SPI. The OS `ping` utility does not run inside the JVM hosting the provider and may use a different resolver. The proper verification is calling `InetAddress` **inside the JVM where the provider is loaded**.

## 13. Negative Cases and Lookup Policy Boundaries

### 13.1. Unknown Fixtures Must Not Be Delegated

Critical guard:

```java
if (bytes == null || !supportsIPv4) {
    throw new UnknownHostException(host);
}
```

If there is no mapping, the provider throws `UnknownHostException`, even if the built-in resolver could resolve a similarly named host. This is intentional to avoid creating dependencies outside the fixture boundary.

### 13.2. Never Fabricate IPv6 When Fixtures Are Missing

`LookupPolicy` can request IPv4, IPv6, or both. The lab's provider has only IPv4 entries.

If a policy allows only IPv6, returning IPv4 would violate the family expectation, so the provider rejects the lookup. When extending to dual-stack:

1. Supply valid IPv6 fixtures (16 bytes).
2. Return only the requested address family.
3. Order IPv4/IPv6 according to preference flags if present.
4. Keep reverse mappings consistent.
5. Test on environments both with and without OS IPv6 support.

Never force tests to pass by pretending an IPv4 address is IPv6.

### 13.3. Never Fabricate Reverse Lookup Results

`lookupByAddress` knows only the two fixture byte arrays. For any other address, it delegates. This is more accurate than returning an arbitrary hostname for every IP. An unmapped reverse lookup may throw `UnknownHostException`, depending on built-in resolver behavior.

## 14. Why Does Caching Make Results Appear Unchanged?

`InetAddress` caches both positive and negative forward/reverse lookups. If you edit a fixture in code or update a hosts file and keep running in the same process, lookups may return stale cached results.

Relevant security properties:

| Property | Function |
| --- | --- |
| `networkaddress.cache.ttl` | Cache duration for successful lookups. |
| `networkaddress.cache.negative.ttl` | Cache duration for failed lookups. |
| `networkaddress.cache.stale.ttl` | Retention behavior for stale results where supported and configured. |

These are JDK **security properties**, not regular system properties. Do not pass `-Dnetworkaddress.cache.ttl=0` and claim caching is disabled: Oracle explicitly states these properties cannot be set via `-D` or `System.setProperty()`.

In this lab, the simplest and most consistent approach is to **start a fresh JVM for each configuration**. There is no need to alter JDK-wide cache policy just to run a fixture test.

If you need to tune TTLs in a real system, use the documented JDK security property mechanism and evaluate the performance and reliability impact.

## 15. Safety Principles When Implementing the SPI

A custom resolver affects all name resolution across the JVM, not just a single test method. Mistakes can have broad impact:

- Failing to resolve hostnames of services outside the fixture.
- Returning the wrong IP and connecting to the wrong target.
- Calling `InetAddress.getByName` inside the provider and triggering infinite recursion.
- Running complex logic in the constructor or `get` and causing deadlocks or class-loader cycles.
- Letting unmapped fixture hostnames fall through to real DNS or the built-in resolver.
- Ignoring IPv4/IPv6 policies.
- Accidentally shipping a fixture provider inside a production JAR.
- Treating startup logs as the sole proof instead of assertions.

Recommendations:

1. Keep the constructor and `get(Configuration)` lightweight with no network calls.
2. Place fixture names in a dedicated namespace under `.test`.
3. Never delegate hostnames in the fixture namespace that lack a mapping.
4. Use `InetAddress.getByAddress` to construct addresses from known bytes.
5. Delegate through `configuration.builtinResolver()`, not system-wide `InetAddress`.
6. Honor `LookupPolicy`, `UnknownHostException`, null checks, and raw IP length validation.
7. Do not package multiple providers if tests require knowing which provider is active.
8. Fork a JVM when switching provider configurations instead of fighting the cache.
9. Never store credentials, sensitive hostnames, or production addresses in fixtures.
10. Never confuse DNS resolution with TCP/HTTP connectivity: resolving an IP does not guarantee a service is reachable.

## 16. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Missing `[fixture-provider] installed` | Descriptor absent from classpath/JAR or another provider was picked | Check `jar --list` and the descriptor |
| `ServiceConfigurationError` | Wrong class name, missing public no-arg constructor, or missing dependency | Verify package/classpath and service descriptor contents |
| Fixture JVM still cannot find alpha | Provider not installed, wrong mapping, or policy disallows IPv4 | Check startup stderr, correct JAR, and policy |
| Baseline JVM resolves alpha fixture | Service file copied into `build/classes` or hosts file contains alpha mapping | Strictly separate baseline classpath and hosts file |
| Fallback fails to resolve delegated hostname | Wrong hosts file path, missing delegation, or empty file | Use absolute path and verify file mappings |
| Reverse lookup returns numeric IP | Name not found or bidirectional mapping unverified | Check `lookupByAddress` alongside forward mapping |
| Not every lookup appears in provider logs | Caching, special lookup paths, or interleaved output streams | Run a fresh JVM with unqueried names and assertions |
| Slow tests or network dependence | External hosts falling through to outside network | Configure `jdk.net.hosts.file` with test names |
| Passes standalone, fails in shared suite | Shared JVM already chose another resolver or populated cache | Fork each configuration into a child JVM |
| IPv6-only lookup fails | Lab specifies IPv4-only fixtures | Add IPv6 entries if the scenario requires them |
| Multiple providers give unstable results | Provider discovery order is unspecified | Package only one provider in tests |
| `java.net.spi` lacks expected APIs | Running pre-18 JDK or compiler/runtime version mismatch | Check `java -version` and `javac -version` |

### 16.1. CI Verification Checklist

- [ ] Both JVMs use the same intended JDK and correct Java launcher path.
- [ ] Baseline classpath contains no service descriptor.
- [ ] Fixture JAR contains both the provider class and the service descriptor.
- [ ] Hosts file exists at the path passed at JVM startup.
- [ ] Baseline reports `UnknownHostException` for alpha.
- [ ] Fixture returns exact IP bytes for alpha and beta.
- [ ] Unknown fixture fails inside the provider.
- [ ] Fallback for non-fixture hostnames returns `127.0.0.88`.
- [ ] Reverse lookup for `127.0.0.42` returns alpha.
- [ ] Both processes exit with code 0.
- [ ] No external network calls occur outside the test scope.
- [ ] Neither cached results nor stale process outputs are used as evidence.

## 17. Self-Check Exercises

1. Add `gamma.fixture.test` mapped to `127.0.0.44`, including reverse lookup and assertions.
2. Test `ALPHA.FIXTURE.TEST.` (with a trailing dot) and explain the role of `normalize`.
3. Remove a known entry and launch a fresh JVM; verify `UnknownHostException`.
4. Add `other.example.test` to `lab-hosts` and verify built-in fallback.
5. Omit the service descriptor from the fixture JAR to observe that `ServiceLoader` does not discover the provider.
6. Change the class name in the descriptor to a nonexistent class; observe the discovery error.
7. Explain why ordering across multiple providers cannot serve as a deterministic test basis.
8. Re-run the test in a fresh JVM after changing a fixture; contrast with caching risks in a long-lived JVM.
9. Write a test runner that forks two JVMs using `ProcessBuilder` and checks exit codes.
10. Extend the fixture data to include IPv6 and filter by `LookupPolicy`.
11. Demonstrate that calling `getHostName()` on an `InetAddress` constructed with a hostname does not necessarily trigger a reverse lookup.
12. Explain the difference between resolving a hostname and having a TCP service actually listening on that IP.
13. Compare pros and cons of `jdk.net.hosts.file` versus a custom `InetAddressResolverProvider` for a CI test.
14. Write an exercise report containing JDK version, both launch commands, classpaths, returned addresses, expected exceptions, and exit codes.

**Completion criteria:** you implement a public `InetAddressResolverProvider`, register it via `ServiceLoader`, verify fixture hostname/IP and reverse mappings, preserve fallback to the built-in resolver, block unknown fixtures from reaching DNS, and execute both resolver configurations in **two separate JVMs** with verifying assertions.

## 18. References

- [OpenJDK JEP 418 — Internet-Address Resolution SPI](https://openjdk.org/jeps/418): introduces the SPI in Java 18 and its design motivation.
- [Oracle Java SE 26 — InetAddressResolverProvider](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): ServiceLoader, system-wide resolver selection timing, startup, and deadlocks.
- [Oracle Java SE 26 — InetAddressResolver](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html): forward/reverse lookup contracts and exceptions.
- [Oracle Java SE 26 — LookupPolicy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.LookupPolicy.html): IPv4/IPv6 flags and ordering.
- [Oracle Java SE 25 — Configuration API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html): retrieving the built-in resolver for delegation.
- [Oracle Java SE 26 — InetAddress API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/InetAddress.html): `getAllByName`, `getByAddress`, and `getCanonicalHostName`.
- [Oracle Java SE 26 — Networking Properties](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/doc-files/net-properties.html): TTL/caching and security properties.
- [Oracle Java Networking](https://docs.oracle.com/en/java/javase/25/core/java-networking.html): `jdk.net.hosts.file` in hostname mapping tests.
- [IANA — .test](https://www.iana.org/domains/root/db/test): domain reserved for testing.
