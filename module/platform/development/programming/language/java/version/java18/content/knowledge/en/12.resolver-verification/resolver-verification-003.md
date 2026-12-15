# Running Separate Child JVMs per Provider Configuration to Isolate Process-Wide Resolver State

## 1. The Problem: The Resolver Is JVM-Wide

Java 18 introduced the **Internet-Address Resolution SPI (JEP 418)**. When an application uses `InetAddress` to resolve hostnames, an `InetAddressResolverProvider` can supply an `InetAddressResolver` to replace the built-in resolver. This API contract still applies on modern JDKs.

According to the Javadoc, **each JVM maintains only one system-wide resolver**: after the JVM finishes booting, the first lookup via `InetAddress` may trigger `ServiceLoader` (using the system class loader), select the first provider found, and invoke `get(Configuration)`. Provider discovery order is unspecified; if no provider is found, the built-in resolver is used.

This has a direct consequence for testing. Suppose the same hostname `svc.qa.invalid` has two desired configurations:

| Configuration | Provider | Hostname | Fixed IP |
| --- | --- | --- | --- |
| `alpha` | `AlphaProvider` | `svc.qa.invalid` | `192.0.2.10` |
| `beta` | `BetaProvider` | `svc.qa.invalid` | `192.0.2.20` |

The `.invalid` domain and the `192.0.2.0/24` range are reserved for testing/documentation. These addresses serve only for **name resolution testing**; they must not be used as expectations for real network connections.

If you run `alpha` in one JVM and then change the service descriptor, class loader, or system property to run `beta` in the **same JVM**, `InetAddress` does not automatically re-select the system-wide resolver. Moreover, this class caches both positive and negative resolution results, so a new call may not even reach the resolver.

**How to isolate:** Each provider configuration is run in a **fresh child JVM**, with its classpath and service descriptor fixed at launch time.

```text
Parent JVM: ForkRunner
    |
    +-- Child JVM alpha:
    |     classpath = classes + provider-alpha
    |     service descriptor -> AlphaProvider
    |     InetAddress("svc.qa.invalid") -> 192.0.2.10
    |     exit code 0 if PASS
    |
    +-- Child JVM beta:
          classpath = classes + provider-beta
          service descriptor -> BetaProvider
          InetAddress("svc.qa.invalid") -> 192.0.2.20
          exit code 0 if PASS
```

Each child JVM has its own `static` state, JVM-wide resolver, and `InetAddress` cache. They still share certain OS-level resources such as the filesystem, OS-external DNS caches, or network connections; the fixture in this lesson **does not query external DNS** to avoid those dependencies.

## 2. Success Criteria

For each child JVM:

1. `InetAddress.getAllByName("svc.qa.invalid")` returns exactly the one expected IPv4 address.
2. The provider is installed via `ServiceLoader`, not instantiated manually in the test.
3. The counter in `provider.get(Configuration)` for the selected variant equals **1**, and for the other variant equals **0**.
4. Names absent from the table throw `UnknownHostException` without falling back to public DNS.
5. The child JVM exits with code `0` when assertions pass; the parent program checks the exit code and timeout.

Do not place both providers on the same classpath expecting the JVM to try both in turn: **only the first provider found is selected**, and the order is implementation-specific.

## 3. Sample Project Layout (Java 18+)

The examples use plain Java without requiring Maven, Gradle, or JUnit:

```text
resolver-forks/
  src/demo/resolver/
    FixtureResolver.java
    AlphaProvider.java
    BetaProvider.java
    ChildProbe.java
    ForkRunner.java
  out/
    classes/
    provider-alpha/META-INF/services/java.net.spi.InetAddressResolverProvider
    provider-beta/META-INF/services/java.net.spi.InetAddressResolverProvider
```

All Java code is compiled together into `out/classes`. The two service descriptors are placed in **two separate directories**; each child launch includes only one descriptor directory on its classpath.

### 3.1. Shared Resolver with Deterministic Mapping Table

Create `src/demo/resolver/FixtureResolver.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Stream;

final class FixtureResolver implements InetAddressResolver {
    static final String HOST = "svc.qa.invalid";

    private final byte[] ipv4;

    FixtureResolver(int lastOctet) {
        if (lastOctet < 0 || lastOctet > 255) {
            throw new IllegalArgumentException("IPv4 octet out of range");
        }
        this.ipv4 = new byte[] {(byte) 192, 0, 2, (byte) lastOctet};
    }

    @Override
    public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
            throws UnknownHostException {
        Objects.requireNonNull(host, "host");
        Objects.requireNonNull(policy, "policy");

        boolean acceptsIPv4 =
                (policy.characteristics() & LookupPolicy.IPV4) != 0;

        if (!HOST.equalsIgnoreCase(host) || !acceptsIPv4) {
            throw new UnknownHostException(host);
        }

        // Create InetAddress directly from bytes, without querying DNS.
        return Stream.of(InetAddress.getByAddress(HOST, ipv4));
    }

    @Override
    public String lookupByAddress(byte[] bytes)
            throws UnknownHostException {
        Objects.requireNonNull(bytes, "bytes");
        if (bytes.length != 4 && bytes.length != 16) {
            throw new IllegalArgumentException("IP requires 4 or 16 bytes");
        }
        if (Arrays.equals(bytes, ipv4)) {
            return HOST;
        }
        throw new UnknownHostException("IP not present in fixture");
    }
}
```

`FixtureResolver` adheres to the current API contract: `lookupByName` returns addresses only when the hostname and IP family match the policy, while `lookupByAddress` handles valid IPv4/IPv6 byte arrays and the corresponding errors. This lesson intentionally uses IPv4 to focus on **JVM isolation**; verifying IPv4/IPv6 ordering should have dedicated contract tests with fixed `LookupPolicy` instances.

Important: use `InetAddress.getByAddress(HOST, ipv4)` because it **creates an address from existing data** without triggering a nested hostname resolution cycle while the resolver is serving a query.

### 3.2. AlphaProvider and BetaProvider

Create `src/demo/resolver/AlphaProvider.java`:

```java
package demo.resolver;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.concurrent.atomic.AtomicInteger;

public final class AlphaProvider extends InetAddressResolverProvider {
    private static final AtomicInteger INSTALLATIONS = new AtomicInteger();

    public AlphaProvider() {}

    @Override
    public String name() {
        return "fixture-alpha";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        INSTALLATIONS.incrementAndGet();
        return new FixtureResolver(10);
    }

    public static int installations() {
        return INSTALLATIONS.get();
    }
}
```

Create `src/demo/resolver/BetaProvider.java`:

```java
package demo.resolver;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.concurrent.atomic.AtomicInteger;

public final class BetaProvider extends InetAddressResolverProvider {
    private static final AtomicInteger INSTALLATIONS = new AtomicInteger();

    public BetaProvider() {}

    @Override
    public String name() {
        return "fixture-beta";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        INSTALLATIONS.incrementAndGet();
        return new FixtureResolver(20);
    }

    public static int installations() {
        return INSTALLATIONS.get();
    }
}
```

Both classes have a public no-arg constructor compatible with `ServiceLoader`. The `INSTALLATIONS` counter increments in `get(Configuration)` to distinguish **the provider selected by the JVM** from a provider that merely exists on the classpath. This counter does not measure `lookupByName` invocations, because caching can satisfy multiple `InetAddress` calls without invoking the resolver again.

## 4. Program Inside the Child JVM

`src/demo/resolver/ChildProbe.java` accepts the `alpha` or `beta` variant and tests the real path from `InetAddress` through `ServiceLoader`.

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

public final class ChildProbe {
    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 1, "Requires one variant: alpha/beta");
        String variant = args[0];
        boolean alpha = "alpha".equals(variant);
        require(alpha || "beta".equals(variant),
                "Invalid variant: " + variant);

        byte[] expected = new byte[] {
            (byte) 192, 0, 2, (byte) (alpha ? 10 : 20)
        };

        // InetAddress itself must trigger the provider via ServiceLoader.
        InetAddress[] resolved =
                InetAddress.getAllByName(FixtureResolver.HOST);

        require(resolved.length == 1, "Expected exactly one IPv4 address");
        require(Arrays.equals(resolved[0].getAddress(), expected),
                "Wrong provider/IP: " + Arrays.toString(resolved));

        // The unselected provider class may still be on the classpath;
        // its get(Configuration) must not be called.
        int countA = AlphaProvider.installations();
        int countB = BetaProvider.installations();
        require(countA == (alpha ? 1 : 0),
                "Wrong AlphaProvider installation count");
        require(countB == (alpha ? 0 : 1),
                "Wrong BetaProvider installation count");

        try {
            InetAddress.getAllByName("missing.qa.invalid");
            throw new AssertionError("Missing UnknownHostException");
        } catch (UnknownHostException expectedFailure) {
            // Absent hostname must be rejected by the fixture.
        }

        System.out.printf(
                "PASS child=%s pid=%d ip=%s installs=%d/%d%n",
                variant, ProcessHandle.current().pid(),
                resolved[0].getHostAddress(), countA, countB);
    }
}
```

**Why are both the IP and the counters needed?** If the service descriptor is missing, `InetAddress` may fall back to the built-in resolver and fail on the fixture hostname. If the JVM selects the wrong provider, the IP and counter values will not match. The negative case `missing.qa.invalid` alone is not enough to prove the SPI worked, because the default resolver may also fail to find it.

`ProcessHandle.current().pid()` prints the PID for diagnostics without asserting a fixed PID value. The program throws `AssertionError` directly so it does not depend on whether `-ea` is enabled for the `assert` keyword.

## 5. Parent JVM Orchestrating via ProcessBuilder

File `src/demo/resolver/ForkRunner.java`:

```java
package demo.resolver;

import java.io.File;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

public final class ForkRunner {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                "Usage: ForkRunner <classes> <alpha-services> <beta-services>");
        }

        Path classes = Path.of(args[0]).toAbsolutePath().normalize();
        Path alphaServices = Path.of(args[1]).toAbsolutePath().normalize();
        Path betaServices = Path.of(args[2]).toAbsolutePath().normalize();

        for (Path directory :
                new Path[] {classes, alphaServices, betaServices}) {
            if (!Files.isDirectory(directory)) {
                throw new IllegalArgumentException(
                        "Missing directory: " + directory);
            }
        }

        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT).contains("win");
        Path javaExecutable = Path.of(
                System.getProperty("java.home"),
                "bin", windows ? "java.exe" : "java");

        fork(javaExecutable, classes, alphaServices, "alpha");
        fork(javaExecutable, classes, betaServices, "beta");

        System.out.println("PASS: two configurations in two child JVMs");
    }

    private static void fork(Path javaExecutable, Path classes,
                             Path serviceDir, String variant)
            throws Exception {
        String childClasspath = classes + File.pathSeparator + serviceDir;

        ProcessBuilder builder = new ProcessBuilder(
                javaExecutable.toString(),
                "-Djava.net.preferIPv4Stack=true",
                "-cp", childClasspath,
                "demo.resolver.ChildProbe",
                variant
        );

        // Route stdout/stderr directly to console to avoid filling a pipe.
        builder.inheritIO();

        Process child = builder.start();
        if (!child.waitFor(20, TimeUnit.SECONDS)) {
            child.destroyForcibly();
            child.waitFor(5, TimeUnit.SECONDS);
            throw new AssertionError("Child JVM " + variant + " timed out");
        }

        if (child.exitValue() != 0) {
            throw new AssertionError(
                    "Child JVM " + variant + " exit=" + child.exitValue());
        }
    }
}
```

### Key Code Decisions

- **Same JDK:** `java.home/bin/java` takes the executable from the parent JVM runtime. On Windows it picks `java.exe`; on Linux/macOS it picks `java`.
- **Dedicated Classpath:** Each child JVM gets `out/classes` and exactly one service descriptor directory. Having both provider classes present causes no conflict because only one is declared via `META-INF/services`.
- **Individual Arguments:** `ProcessBuilder` receives each argument separately; paths with spaces will not break the command because no shell command string is concatenated.
- **IPv4 at Startup:** `-Djava.net.preferIPv4Stack=true` helps the IPv4 fixture behave reliably on IPv4-capable hosts. On IPv6-only operating systems, use an appropriate IPv6 fixture and policy.
- **I/O:** `inheritIO()` forwards child stdout/stderr to the parent console. If switching to pipes to capture output, you must drain the streams continuously or redirect to files to avoid blocking on a full pipe.
- **Timeout:** `waitFor(20, TimeUnit.SECONDS)` sets a bound, `destroyForcibly()` terminates on timeout, and any non-zero exit code is propagated as a failure in the parent JVM.

Do not substitute threads, `ThreadLocal`, or a new class loader for a child JVM when the goal is process-wide resolver isolation: they still share the same JVM and the same system-wide resolver.

## 6. Compiling and Running on Windows PowerShell

From the `resolver-forks` directory, create all five Java files as shown above, then run:

```powershell
$javaFiles = @(
  "src/demo/resolver/FixtureResolver.java",
  "src/demo/resolver/AlphaProvider.java",
  "src/demo/resolver/BetaProvider.java",
  "src/demo/resolver/ChildProbe.java",
  "src/demo/resolver/ForkRunner.java"
)

New-Item -ItemType Directory -Force -Path `
  "out/classes", `
  "out/provider-alpha/META-INF/services", `
  "out/provider-beta/META-INF/services" | Out-Null

javac --release 18 -d out/classes $javaFiles

Set-Content -Encoding Ascii `
  -Path "out/provider-alpha/META-INF/services/java.net.spi.InetAddressResolverProvider" `
  -Value "demo.resolver.AlphaProvider"

Set-Content -Encoding Ascii `
  -Path "out/provider-beta/META-INF/services/java.net.spi.InetAddressResolverProvider" `
  -Value "demo.resolver.BetaProvider"

java -cp out/classes demo.resolver.ForkRunner `
  out/classes out/provider-alpha out/provider-beta
```

Both service descriptors must be files **without file extensions**, each containing exactly one provider class name. `javac --release 18` prevents accidentally using APIs introduced after Java 18.

In Bash on Linux/macOS, use the equivalent commands:

```bash
mkdir -p out/classes out/provider-alpha/META-INF/services \
         out/provider-beta/META-INF/services

javac --release 18 -d out/classes src/demo/resolver/*.java

printf '%s\n' 'demo.resolver.AlphaProvider' \
  > out/provider-alpha/META-INF/services/java.net.spi.InetAddressResolverProvider

printf '%s\n' 'demo.resolver.BetaProvider' \
  > out/provider-beta/META-INF/services/java.net.spi.InetAddressResolverProvider

java -cp out/classes demo.resolver.ForkRunner \
  out/classes out/provider-alpha out/provider-beta
```

**Expected** output (PID varies by machine and run):

```text
PASS child=alpha pid=1234 ip=192.0.2.10 installs=1/0
PASS child=beta pid=5678 ip=192.0.2.20 installs=0/1
PASS: two configurations in two child JVMs
```

Because `ForkRunner` spawns two processes, the first two lines have different PIDs. An exit code of 0 from both is required for the final line to be printed.

To run each child individually on Windows PowerShell:

```powershell
java -Djava.net.preferIPv4Stack=true `
  -cp "out/classes;out/provider-alpha" `
  demo.resolver.ChildProbe alpha

java -Djava.net.preferIPv4Stack=true `
  -cp "out/classes;out/provider-beta" `
  demo.resolver.ChildProbe beta
```

On Linux/macOS, the classpath separator is `:` instead of `;`. In Java code, `File.pathSeparator` handles this difference.

## 7. Deliberate Failure Testing to Prove Reliability

| Action | Expected Outcome | Meaning |
| --- | --- | --- |
| `alpha` uses `AlphaProvider` descriptor | PASS, IP `192.0.2.10`, counters `1/0` | Loaded right provider A |
| `beta` uses `BetaProvider` descriptor | PASS, IP `192.0.2.20`, counters `0/1` | Loaded right provider B |
| `beta` JVM mistakenly points to `provider-alpha` | FAIL due to wrong IP and counters | Detects wrong classpath |
| Remove descriptor from `alpha` JVM | FAIL on positive hostname case | Detects missing SPI registration |
| Put both descriptors in one JVM | No guarantee which provider is selected | Detects ambiguous test configuration |
| Change descriptor after first lookup | Does not install new resolver | Demonstrates JVM-wide limit |
| Use `InetAddress.getByName("192.0.2.10")` instead of hostname | May only parse IP literal | Test does not exercise SPI |
| Child does not finish within time limit | `ForkRunner` FAIL | Verifies timeout enforcement |
| Child hits an assertion failure | `ForkRunner` FAIL due to non-zero exit code | Propagates failure to test runner |

A good verification test must **fail when wired incorrectly**. You can run `ChildProbe beta` with the `provider-alpha` classpath to confirm it catches the error, rather than relying only on the two default passes.

### Anti-pattern: Changing a Property in the Same JVM

```java
System.setProperty("resolver.demo.profile", "alpha");
InetAddress.getAllByName("svc.qa.invalid");

System.setProperty("resolver.demo.profile", "beta");
InetAddress.getAllByName("svc.qa.invalid");
```

Changing a property **does not make `InetAddress` re-run `ServiceLoader`**. If an already-installed resolver reads a property on every call, that resolver's own behavior may change, but that is not equivalent to selecting a different provider; caching can also mask the change. Creating a new `URLClassLoader` and calling `ServiceLoader.load(...)` manually does not replace the system-wide resolver either.

In production applications with multiple custom resolvers, you must distinguish **creating a new instance for unit testing** from **installing a JVM-wide resolver for `InetAddress`**. Only the latter verifies the integration flow through the SPI.

## 8. Integrating into JUnit and CI Pipelines

A suitable model for real projects:

1. **Unit/contract tests:** Instantiate `InetAddressResolver` directly and test `lookupByName`/`lookupByAddress` with deterministic `LookupPolicy` instances. These tests do not necessarily need a child JVM per test method.
2. **SPI integration tests:** Run each provider configuration in a fresh forked JVM with its own classpath, a single service descriptor, and a positive fixture hostname.
3. **CI:** Collect stdout, stderr, exit code, profile name, JDK version, PID, and corresponding classpath. Any non-zero exit code or timeout must fail the task.
4. **Parallel execution:** Multiple child JVMs can run concurrently, provided mutable config files, network ports, and OS resources remain separated.

### Caching

`InetAddress` caches both positive and negative name resolution results. `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl` are **security properties** and cannot be reliably configured via `-D...` or `System.setProperty`. When the goal is to switch **providers**, each fresh child JVM provides a clean initial state, which is clearer than trying to alter TTLs and re-query within the same JVM.

If the focus shifts to **testing caching behavior**, use a dedicated suite with security properties configured from the proper source and rules for measuring resolver call counts.

### Provider Registration and Initialization

`InetAddress` loads providers using the system class loader and chooses the first provider found; order is unstable if multiple providers exist. Providers should have a simple constructor and `get(Configuration)`, avoiding hostname resolution in static initializers or during provider installation to prevent call loops or deadlocks.

The Javadoc also specifies that lookups occurring **before the JVM finishes booting** may use the built-in resolver. The example triggers the fixture hostname from `main` in each child JVM, after boot completes, to test the intended SPI.

Do not combine `-Djdk.net.hosts.file=...` with tests checking the SPI: on OpenJDK implementations, this setting may select a hosts-file-based resolver instead of the custom provider. Each suite should verify only one resolution mechanism at a time.

### Assurance Boundaries

Separating JVMs isolates JVM-owned resolvers and caches; it **does not isolate the entire operating system**. Do not use TEST-NET IPs to assert the existence of HTTP, TCP, TLS, or a real server. If network communication must be tested, start a test server on loopback or an isolated test network with connectable endpoints.

## 9. Practice Checklist and Extension Exercise

- [ ] Each variant runs in its own JVM with an observable PID.
- [ ] Each child has exactly one `InetAddressResolverProvider` descriptor on its classpath.
- [ ] The positive case actually calls `InetAddress.getAllByName(hostname)`.
- [ ] Both the IP and the `provider.get(Configuration)` counters match.
- [ ] The negative case throws `UnknownHostException` without DNS fallback.
- [ ] The parent JVM checks timeout, exit code, and displays child error output.
- [ ] Testing with the wrong descriptor actually FAILS.
- [ ] There is no expectation of changing the JVM-wide resolver after it has been selected.

**Exercise:** Add a `GammaProvider` mapping `svc.qa.invalid` to `192.0.2.30`, create a `provider-gamma` descriptor, and spawn a third child JVM. Then intentionally point the `gamma` JVM to the `alpha` descriptor: confirm the child FAILS due to mismatched IP/counters.

**Completion Criteria:** Two providers are tested via SPI in two independent JVMs; each variant returns the right IP; misconfiguration, timeout, or assertion errors are detected by the parent JVM; all examples run on JDK 18 or later without public DNS.

## 10. Self-Check Questions

1. Why are two tests in the same JVM not guaranteed to select `AlphaProvider` and `BetaProvider` in turn?
2. Which `InetAddress` states are freshly initialized when spawning a child JVM?
3. Why must `ChildProbe` check both the IP and the provider counters?
4. What is the difference between a separate `ClassLoader` and a separate JVM process in this lesson?
5. If a test is served from cache, must the number of `InetAddress.getAllByName` calls equal the number of `resolver.lookupByName` calls?
6. When should you test `InetAddressResolver` directly instead of running an integration suite through `InetAddress`?

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): SPI introduced in Java 18.
- [Javadoc InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): JVM-wide resolver, ServiceLoader, provider initialization, and first-selection semantics.
- [Javadoc InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): `lookupByName` and `lookupByAddress` contracts.
- [Javadoc InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): name lookup and caching.
- [Javadoc ProcessBuilder – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ProcessBuilder.html): spawning child JVMs, arguments, I/O, and process management.
- [Java Networking Properties – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html): cache security properties.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606), [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737): reserved domain and IPv4 range for documentation.
