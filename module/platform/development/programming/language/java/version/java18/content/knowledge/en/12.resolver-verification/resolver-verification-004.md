# Proving Provider Loading with Initialization Markers and Call Counters

## 1. What Needs to Be Proven

Java 18 introduced the **Internet-Address Resolution SPI** under JEP 418. On modern JDKs, applications can still supply an `InetAddressResolverProvider` to create an `InetAddressResolver` used by `InetAddress`.

When testing a custom resolver, a matching IP result alone does not prove the provider was loaded. We must distinguish four milestones:

1. **Class loaded:** the JVM located and loaded the provider's bytecode.
2. **Class initialized:** the static initializer (`<clinit>`) has run.
3. **Provider instantiated and selected:** `ServiceLoader` created an instance; `InetAddress` called `get(Configuration)` to obtain the resolver.
4. **Resolver received queries:** `lookupByName` or `lookupByAddress` was actually invoked.

A static initializer proves the class was initialized; the constructor proves an instance was created; `get(Configuration)` is the strong signal that `InetAddress` used the provider to install the JVM-wide resolver; lookup counters prove queries reached the resolver.

### Condensed Provider Lifecycle

```text
First hostname resolution after JVM boot
        |
        v
InetAddress needs system-wide resolver
        |
        v
ServiceLoader locates provider via system class loader
        |
        v
Initialize class -> static initializer
        |
        v
Instantiate provider -> constructor
        |
        v
InetAddress calls provider.get(Configuration)
        |
        v
Install JVM-wide resolver
        |
        v
lookupByName(host, policy) / lookupByAddress(bytes)
```

According to the Java SE 25 Javadoc, a JVM run maintains one system-wide resolver. Providers are located via `ServiceLoader` and the system class loader; discovery order is implementation-dependent, and the first provider found is used. If no provider is found, the built-in resolver is selected. If initializing a custom resolver fails, the error propagates to the caller that triggered initialization. Lookups before JVM boot completes may use the built-in resolver.

## 2. Choosing the Right Observable Signals

| Signal | What Does It Prove? | Sufficient to Prove Provider Selection? |
| --- | --- | --- |
| `-Xlog:class+load=info` | Class bytecode was loaded | No |
| Static initializer | Class was initialized | Not yet |
| Constructor counter | Provider instance was created | Not necessarily |
| `get(Configuration)` counter | `InetAddress` asked the provider to create a resolver | **Yes** |
| `lookupByName` counter | Hostname query entered the resolver | **Yes, for that query** |
| `lookupByAddress` counter | Reverse query entered the resolver | **Yes, for that query** |
| Correct IP returned | Resolution output matches | Insufficient on its own |

Do not rely on `name()` alone as proof: the API requires a provider to return a name or `null`, but invoking this method cannot substitute for signals from `get(Configuration)` and lookups.

**Biggest trap:** If a test calls `new ProbeProvider()`, `Class.forName("...", true, ...)`, or a static method on the provider before calling `InetAddress`, the test itself initializes the provider. The static initializer then runs even if `InetAddress` never selected the provider. `ProbeProvider.class` may cause the class to be loaded/resolved, though a class literal itself does not run the static initializer. This lesson observes via prefixed system properties and avoids referencing the provider class in test code.

## 3. Provider with Markers and Counters

The example uses hostname `probe.qa.invalid` and documentation IP `192.0.2.42`. The `.invalid` domain and `192.0.2.0/24` range are reserved for examples/testing; do not use this IP to test real network connections.

Layout:

```text
resolver-probe/
  src/demo/resolver/
    ProbeProvider.java
    ProviderProbe.java
  out/
    META-INF/services/
      java.net.spi.InetAddressResolverProvider
```
File `src/demo/resolver/ProbeProvider.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Stream;

public final class ProbeProvider extends InetAddressResolverProvider {
    private static final String PREFIX = "demo.resolver.probe.";

    private static final AtomicInteger CONSTRUCTOR_COUNT =
            new AtomicInteger();
    private static final AtomicInteger GET_COUNT =
            new AtomicInteger();
    private static final AtomicInteger FORWARD_COUNT =
            new AtomicInteger();
    private static final AtomicInteger REVERSE_COUNT =
            new AtomicInteger();

    private static final String HOST = "probe.qa.invalid";
    private static final byte[] ADDRESS = {(byte) 192, 0, 2, 42};

    static {
        // Only proves the class has been initialized.
        System.setProperty(PREFIX + "initialized", "true");
    }

    public ProbeProvider() {
        publish("constructor.count", CONSTRUCTOR_COUNT.incrementAndGet());
    }

    @Override
    public String name() {
        return "resolver-probe";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");
        publish("get.count", GET_COUNT.incrementAndGet());
        return new ProbeResolver();
    }

    private static void publish(String key, int value) {
        // Test-only observation channel within the same JVM.
        System.setProperty(PREFIX + key, Integer.toString(value));
    }

    private static final class ProbeResolver implements InetAddressResolver {
        @Override
        public Stream<InetAddress> lookupByName(String host, LookupPolicy policy)
                throws UnknownHostException {
            Objects.requireNonNull(host, "host");
            Objects.requireNonNull(policy, "policy");

            publish("lookup.forward.count",
                    FORWARD_COUNT.incrementAndGet());

            boolean ipv4Allowed =
                    (policy.characteristics() & LookupPolicy.IPV4) != 0;
            if (!HOST.equalsIgnoreCase(host) || !ipv4Allowed) {
                throw new UnknownHostException(host);
            }

            // Build from known bytes, no nested DNS call.
            return Stream.of(InetAddress.getByAddress(HOST, ADDRESS));
        }

        @Override
        public String lookupByAddress(byte[] address)
                throws UnknownHostException {
            Objects.requireNonNull(address, "address");
            publish("lookup.reverse.count",
                    REVERSE_COUNT.incrementAndGet());
            if (address.length != 4 && address.length != 16) {
                throw new IllegalArgumentException("IP requires 4 or 16 bytes");
            }

            if (Arrays.equals(address, ADDRESS)) {
                return HOST;
            }
            throw new UnknownHostException("IP not present in fixture");
        }
    }
}
```

The four counters play distinct roles:

- `CONSTRUCTOR_COUNT` increments when a provider instance is created. With a single provider on the classpath, the expected value is 1.
- `GET_COUNT` increments inside `get(Configuration)`. This is direct evidence that `InetAddress` called the provider to install the system-wide resolver.
- `FORWARD_COUNT` increments whenever `lookupByName` actually executes. Both positive and negative cases are counted.
- `REVERSE_COUNT` increments whenever `lookupByAddress` executes. The test triggers reverse lookup via `InetAddress.getCanonicalHostName()`.

The static initializer sets the `initialized=true` marker. It proves the class was initialized, **not by itself** that the resolver was selected. The `get.count` counter and lookup results supply the missing proof.

Properties use the `demo.resolver.probe.` prefix to avoid colliding with application properties. This is a test-only observation channel for sequential tests in an isolated JVM; do not use system properties as production metrics.
## 4. Registering the Provider with ServiceLoader

Service descriptor file **without a file extension**:

```text
META-INF/services/java.net.spi.InetAddressResolverProvider
```

Contents:

```text
demo.resolver.ProbeProvider
```

The file must be on the test JVM's classpath. If the application uses a named module, the provider can be registered via `provides java.net.spi.InetAddressResolverProvider with demo.resolver.ProbeProvider;` in `module-info.java`, following the appropriate module structure.

The provider is a concrete class with a no-arg constructor. This lesson registers only **one provider** to avoid depending on discovery order when multiple providers are present. Do not combine `-Djdk.net.hosts.file` with this SPI check because a hosts-file-based resolver can alter the resolution path under test.

## 5. Observing Without Self-Initializing the Provider in the Test

The test code uses only `System.getProperty` to read markers/counters; it does not import the provider, call static methods, or instantiate the provider. This matters because class initialization in Java can be triggered by the test's own actions, creating false evidence.

The test sequence is deliberate:

1. Read the marker before lookup and confirm it does not yet exist in the fresh JVM.
2. Call `InetAddress.getAllByName("probe.qa.invalid")` to trigger hostname resolution.
3. Verify the static marker, constructor counter, and `get.count`.
4. Call `InetAddress.getCanonicalHostName()` on an address constructed from bytes to check reverse lookup.
5. Query a negative hostname separately to confirm the resolver is called and throws `UnknownHostException`.

Do not use an IP literal as the forward test input: `InetAddress` can parse the address immediately without calling `lookupByName`. For the reverse test, `InetAddress.getByAddress(byte[])` creates an IP object without name resolution; `getCanonicalHostName()` is an API that uses the system-wide resolver to perform a reverse lookup.
## 6. Test Program in a Fresh JVM

File `src/demo/resolver/ProviderProbe.java`:

```java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.util.Arrays;

public final class ProviderProbe {
    private static final String PREFIX = "demo.resolver.probe.";

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static String property(String name) {
        return System.getProperty(PREFIX + name);
    }

    private static void expectCount(String name, int expected) {
        String actual = property(name);
        require(Integer.toString(expected).equals(actual),
                name + ": expected " + expected + ", actual " + actual);
    }

    private static int count(String name) {
        String value = property(name);
        require(value != null, "Missing counter " + name);
        return Integer.parseInt(value);
    }

    public static void main(String[] args) throws Exception {
        // Test does not reference ProbeProvider before the first lookup.
        require(property("initialized") == null,
                "Provider already initialized before test");
        require(property("constructor.count") == null,
                "Provider already instantiated before test");

        // 1. Positive hostname lookup through the real InetAddress API.
        InetAddress[] found =
                InetAddress.getAllByName("probe.qa.invalid");

        require(found.length == 1, "Expected exactly one address");
        require("192.0.2.42".equals(found[0].getHostAddress()),
                "Wrong address: " + Arrays.toString(found));

        // 2. Verify provider lifecycle milestones.
        require("true".equals(property("initialized")),
                "Static initializer did not run");
        expectCount("constructor.count", 1);
        expectCount("get.count", 1);
        expectCount("lookup.forward.count", 1);

        // 3. Reverse lookup via API that uses the system-wide resolver.
        InetAddress raw = InetAddress.getByAddress(
                new byte[] {(byte) 192, 0, 2, 42});
        String reverse = raw.getCanonicalHostName();
        require("probe.qa.invalid".equals(reverse),
                "Wrong reverse lookup: " + reverse);
        expectCount("lookup.reverse.count", 1);

        // 4. Absent hostname must reach the resolver and fail.
        int beforeMissing = count("lookup.forward.count");
        try {
            InetAddress.getAllByName("missing.qa.invalid");
            throw new AssertionError("Must throw UnknownHostException");
        } catch (UnknownHostException expected) {
            // Expected outcome.
        }
        expectCount("lookup.forward.count", beforeMissing + 1);
        expectCount("get.count", 1);

        System.out.println("PASS provider.initialized=true");
        System.out.println("PASS provider.constructor.count=1");
        System.out.println("PASS provider.get.count=1");
        System.out.println("PASS resolver.forward.count >= 2");
        System.out.println("PASS resolver.reverse.count=1");
    }
}
```

**Key point:** the test does not import, call static methods on, or instantiate `ProbeProvider`. It only reads system properties via `System.getProperty`. The descriptor is the sole place declaring the provider name; `InetAddress` discovers and instantiates the provider when the test performs the first hostname lookup.

If the test references the provider earlier, the initial marker assertion will fail. This catches false positives where test code itself triggers the static initializer.
## 7. Compiling and Running the Test

From the `resolver-probe` directory, create both Java files as shown above and the service descriptor from section 4.

### PowerShell on Windows

```powershell
New-Item -ItemType Directory -Force -Path "out/META-INF/services" | Out-Null
javac --release 18 -d out src/demo/resolver/ProbeProvider.java src/demo/resolver/ProviderProbe.java
Set-Content -Encoding Ascii -Path "out/META-INF/services/java.net.spi.InetAddressResolverProvider" -Value "demo.resolver.ProbeProvider"
java -Djava.net.preferIPv4Stack=true -cp out demo.resolver.ProviderProbe
```

### Bash on Linux/macOS

```bash
mkdir -p out/META-INF/services
javac --release 18 -d out src/demo/resolver/ProbeProvider.java src/demo/resolver/ProviderProbe.java
printf '%s\n' 'demo.resolver.ProbeProvider' > out/META-INF/services/java.net.spi.InetAddressResolverProvider
java -Djava.net.preferIPv4Stack=true -cp out demo.resolver.ProviderProbe
```

`--release 18` restricts compilation APIs to Java 18; the code runs on JDK 18 or later. `-Djava.net.preferIPv4Stack=true` is passed before the main class so the IPv4 fixture matches the process's resolution policy. Each `java` invocation starts a fresh JVM, so markers and counters start empty.

Expected output:

```text
PASS provider.initialized=true
PASS provider.constructor.count=1
PASS provider.get.count=1
PASS resolver.forward.count >= 2
PASS resolver.reverse.count=1
```

If `get.count` does not appear, check the service descriptor, classpath/module-path, fully qualified class name, and initialization errors. If the initialization marker is present without `get.count`, the provider class was initialized, but there is no evidence `InetAddress` invoked the provider to install the resolver.

## 8. Observing Class Loading with Unified Logging

The static marker indicates that the class was **initialized**. If you need separate proof of the **class loading** phase, HotSpot unified logging can display both class load and class initialization events:

```powershell
java -Xlog:class+load=info,class+init=info -Djava.net.preferIPv4Stack=true -cp out demo.resolver.ProviderProbe 2>&1 | Select-String -Pattern "ProbeProvider|ProbeResolver"
```

On Bash:

```bash
java -Xlog:class+load=info,class+init=info -Djava.net.preferIPv4Stack=true -cp out demo.resolver.ProviderProbe 2>&1 | grep -E 'ProbeProvider|ProbeResolver'
```

Logs can contain many lines from JDK libraries. Filtering by class name shows the exact events to verify. The `-Xlog` syntax is current unified logging on modern JDKs.

**Proper interpretation:**

- `class,load` lines prove the JVM loaded the class bytecode.
- `class,init` lines and the system property marker prove the class was initialized.
- The constructor counter proves a provider instance was created.
- `get.count=1` proves `InetAddress` asked the provider for a resolver to install JVM-wide.
- `lookup.forward.count`/`lookup.reverse.count` prove each query type actually reached the resolver.

Class load logs do not replace the `get(Configuration)` counter. A class may be loaded or initialized by other code without being chosen as the system-wide resolver.

## 9. Understanding Counters, Caching, and Misleading Cases

### 9.1. API Call Count Does Not Equal Resolver Execution Count

`InetAddress` caches both positive and negative name resolution results. Calling the same hostname twice while the cache entry is valid can return the second result from cache without calling `lookupByName` again.

Therefore:

- `get.count` counts the provider creating a resolver; in the isolated JVM of this example, 1 is expected.
- `lookup.forward.count` counts actual resolver invocations; it does not necessarily equal the number of times the application calls `getAllByName`.
- `lookup.reverse.count` can also be masked on subsequent calls by reverse caching.
- Tests use a fresh JVM, fresh positive hostnames, and fresh negative hostnames to measure initial calls without relying on a previous run's TTL.

If you need to test caching, create a separate suite and configure security properties before the JVM starts. `networkaddress.cache.ttl`, `networkaddress.cache.negative.ttl`, and `networkaddress.cache.stale.ttl` are **security properties**; do not set them via `-D...` or `System.setProperty` expecting the JDK to apply them. Default values and retention durations may depend on the implementation/JDK.

### 9.2. Do Not Self-Initialize the Provider in the Test

The following operations can cause the static initializer to run before the lookup you want to observe:

```java
// These operations invalidate the test conditions:
new ProbeProvider();
Class.forName("demo.resolver.ProbeProvider", true,
        ClassLoader.getSystemClassLoader());
ProbeProvider.someStaticMethod();
```

Do not use them before calling `InetAddress.getAllByName`. The test in this lesson only reads properties by string name; it holds no class-level reference to the provider. The descriptor supplies the class name for `ServiceLoader` to find.

Note: `ProbeProvider.class` can cause the JVM to load/resolve class metadata, but a class literal itself **does not execute the static initializer**. If measuring the class-loading phase specifically, avoid even that before recording your baseline; if measuring initialization, observe the static marker.

### 9.3. Distinguishing Load, Initialize, Instantiate, and Install

| Milestone | Signal | Interpretation |
| --- | --- | --- |
| Load | Unified log `class+load` | Bytecode was loaded into the JVM |
| Initialize | `static` marker | Static block ran |
| Instantiate | Constructor counter | Provider instance was created |
| Install | Counter inside `get(Configuration)` | `InetAddress` obtained resolver from provider |
| Use | Counter inside `lookupByName`/`lookupByAddress` | A query actually entered the resolver |

A constructor counter alone does not prove provider selection because other code could instantiate it manually. A static marker alone is insufficient because the test could initialize the class. Combining marker, constructor, `get`, and lookup counters in a clean process yields clear evidence.

### 9.4. Reading Initialization Errors

If `get(Configuration)` throws an exception or error, `InetAddress` does not install the custom resolver and the error propagates to the caller that triggered the lookup. Do not treat falling back to the built-in resolver after a `get` error as success. When a test fails, preserve stack traces and markers before concluding the provider was not loaded.

### 9.5. Keeping Markers Simple

`System.setProperty` is solely a diagnostic channel in this example. It mutates global JVM state, can conflict with other tests, and is unsuitable for production metrics. Use a dedicated prefix, run tests sequentially in fresh JVMs, and do not reuse these keys outside the suite.

For concurrent tests or real applications, use properly scoped logging or metrics. `AtomicInteger` ensures thread-safe increments, but publishing snapshots to system properties is not a full telemetry protocol.

## 10. Checklist and Self-Check Questions

- [ ] The provider is registered only once in the service descriptor or module descriptor.
- [ ] The test runs in a fresh JVM, and before lookup the initialization marker and constructor counter do not exist.
- [ ] The test does not call `new ProbeProvider()` or static methods on the provider before lookup.
- [ ] The hostname used is a name, not an IP literal.
- [ ] Returned IPs match the fixture.
- [ ] The static marker and constructor counter appear after the first lookup.
- [ ] `get.count` confirms `InetAddress` installed the resolver from the provider.
- [ ] Forward/reverse counters confirm the resolver methods were called.
- [ ] Negative tests use a separate hostname and assert `UnknownHostException`.
- [ ] Lookup counts are not inferred from API call counts because `InetAddress` caches results.

**Exercise:** Create a second provider with its own markers. Place both descriptors on the same classpath, run the test, and observe which provider is selected. Repeat across different JDKs/implementations; explain why you should not rely on provider discovery order. Then remove the descriptors and re-run: the marker, constructor, and `get.count` must not appear, and the fixture hostname must not resolve successfully.

**Completion Criteria:** You can independently prove that the class initialized, the provider was instantiated, `InetAddress` called `get(Configuration)`, and the resolver received forward/reverse lookups. The test distinguishes SPI registration errors from resolver logic bugs and is not misled by cached results.

## References

- [JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418): resolver SPI API introduced in Java 18.
- [Javadoc InetAddressResolverProvider – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): JVM-wide resolver lifecycle, provider discovery via system class loader, and when `get(Configuration)` is called.
- [Javadoc InetAddressResolver – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html): forward and reverse lookup contract.
- [Javadoc InetAddress – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/InetAddress.html): `getAllByName`, `getCanonicalHostName`, and caching.
- [Java Networking Properties – Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/doc-files/net-properties.html): security properties controlling hostname caching.
- [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) and [RFC 5737](https://www.rfc-editor.org/rfc/rfc5737): domains and IPv4 addresses reserved for documentation/testing.
