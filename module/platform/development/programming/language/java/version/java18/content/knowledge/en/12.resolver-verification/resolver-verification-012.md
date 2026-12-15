# Verifying That Errors in the Constructor or get(Configuration) Propagate to the Caller Triggering the Lookup

> **Learning Scope:** This lesson belongs to the **Resolver Verification** chapter of `JAVA_VERSION_JAVA18`, part of the Java 18 knowledge track that remains useful on modern JDKs. The focus is experimentally proving that errors during `InetAddressResolverProvider` initialization — in the constructor or `get(Configuration)` — **are not silently ignored**: the first `InetAddress` operation that triggers resolver setup will observe the failure. The lesson uses public APIs from JEP 418 and `ServiceLoader`, avoiding internal or legacy techniques.

## 1. Stating the Exact Contract to Verify

JEP 418 introduced the Internet-Address Resolution SPI in Java 18:

- `InetAddressResolverProvider` is the service provider discovered by the JDK and used to create a resolver.
- `InetAddressResolver` is the object that actually executes `lookupByName` and `lookupByAddress`.
- `InetAddressResolverProvider.Configuration` provides the built-in resolver via `builtinResolver()` and the local host name via `lookupLocalHostName()`.

Per the current `InetAddressResolverProvider` Javadoc:

1. After the VM finishes booting, an `InetAddress` call that **requires a name lookup** may trigger installation of the JVM-wide resolver.
2. The JDK uses `ServiceLoader` with the **system class loader** to discover providers. The first provider found in implementation-dependent order is selected.
3. The JDK instantiates the provider and then calls `get(Configuration)` to obtain an `InetAddressResolver`. The returned resolver becomes the shared resolver across the JVM.
4. **If no provider is found**, the JDK uses the built-in resolver.
5. **If a provider is found but instantiating the resolver throws an error or exception**, the JVM-wide resolver **is not set on that attempt**, and the error is propagated to the caller of the operation that triggered the lookup.

Points (4) and (5) are **different**. A constructor failure or `get` failure must not be treated as a signal to "just pick the built-in resolver".

Diagram:

~~~text
First InetAddress lookup needed after JVM boot
                       │
                       ▼
          ServiceLoader searches providers
                │              │
                │ Found        └── Not found
                ▼                       │
       Instantiate provider             ▼
                │                 Use built-in
                ▼
       provider.get(Configuration)
                │
          ┌─────┴─────────┐
          │               │
       Succeeds       Throws error
          │               │
          ▼               ▼
  Install JVM-wide    Do not install
     resolver         on this attempt
          │               │
          ▼               ▼
     Continue        Error propagates
    name lookup      to triggering caller
~~~

**Scope of Conclusion:** This is the behavior during **resolver installation**, not the contract for a query that has already entered `lookupByName` or `lookupByAddress`. An `UnknownHostException` when looking up a non-existent hostname is a **lookup-stage** failure, distinct from a provider initialization error.

## 2. Distinguishing Three Error Sources

| Error Source | Phase | Behavior Observed by Triggering Caller |
|---|---|---|
| No provider present | Discovery | JDK uses built-in resolver; not a custom resolver initialization error. |
| Provider constructor throws | Instantiating provider via `ServiceLoader` | Lookup-triggering call fails; may observe `ServiceConfigurationError` wrapping the cause. |
| `get(Configuration)` throws | Obtaining resolver from instantiated provider | Lookup-triggering call receives the error; no silent fallback per contract. |
| `lookupByName` throws `UnknownHostException` | Hostname resolution after resolver is installed | Normal lookup failure, not evidence of constructor/`get` failure. |
| `lookupByAddress` throws `UnknownHostException` | Reverse IP resolution after resolver is installed | Reverse lookup failure, not a provider creation error. |

### Why Can the Observed Exception Type Differ?

The provider's constructor is invoked by `ServiceLoader` through the service loading mechanism. If the constructor throws `IllegalStateException`, the outer wrapper may be `ServiceConfigurationError` or another service-loading error. Conversely, `get(Configuration)` may propagate the thrown error directly.

Therefore, to verify the **root cause**, you should not write only:

~~~java
catch (IllegalStateException expected) {
    // Not sufficient for both constructor and get failures.
}
~~~

Instead, inspect the **cause chain** (`getCause()`) and look for a fixed marker message intentionally produced by the test. Do not assume the stack trace and outermost exception class will be identical across all JDKs.

## 3. Designing a Test Independent of External DNS

We use one provider with three modes, selected via the system property `demo.fail`:

| `demo.fail` Value | Intentional Behavior | Expectation |
|---|---|---|
| `none` | Constructor/`get` succeed, resolver returns address for test name. | Lookup returns `192.0.2.45`. |
| `constructor` | Provider constructor throws `IllegalStateException` containing marker `DEMO_CONSTRUCTOR_FAILED`. | `InetAddress.getByName` observes the error; marker appears in cause chain. |
| `get` | Constructor succeeds, `get(Configuration)` throws `IllegalStateException` containing marker `DEMO_GET_FAILED`. | `InetAddress.getByName` observes the error; marker appears in cause chain. |

The test hostname is `probe.lab.invalid` and the address is `192.0.2.45` (documentation range). The provider returns this data directly in `none` mode, so no network or real DNS is needed.

**Important Rule:** Run each mode in **a fresh JVM process**. The JVM-wide resolver is set only when a lookup needs it; changing `System.setProperty` in the same JVM after the first lookup is not a reliable way to recreate initialization behavior.

## 4. Test Project Structure on the Classpath

The example uses JDK 18 or later with a standard `META-INF/services` resource:

~~~text
resolver-init-verification/
├── src/
│   ├── verify/
│   │   └── resolver/
│   │       └── ProbeProvider.java
│   └── ProbeMain.java
├── resources/
│   └── META-INF/
│       └── services/
│           └── java.net.spi.InetAddressResolverProvider
└── build/
    ├── classes/
    ├── app/
    └── probe-provider.jar
~~~

Exact contents of `resources/META-INF/services/java.net.spi.InetAddressResolverProvider`:

~~~text
verify.resolver.ProbeProvider
~~~

This file is UTF-8; a single line contains the **fully qualified implementation class name**. The **filename** must be the fully qualified name of the **service** (`java.net.spi.InetAddressResolverProvider`), not the `ProbeProvider` class name.

The provider and application can share the same classpath, though separating a JAR cleanly illustrates the service discovery step. This lesson uses the classpath rather than `module-info.java`; for named modules, register with `provides ... with ...`.

## 5. Provider Class Capable of Controlled Failure

File `src/verify/resolver/ProbeProvider.java`:

~~~java
package verify.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Stream;

public final class ProbeProvider extends InetAddressResolverProvider {
    private static final String HOST = "probe.lab.invalid";
    private static final byte[] IP = {(byte) 192, 0, 2, 45};

    // Public, no-arg: compatible with ServiceLoader on the classpath.
    public ProbeProvider() {
        if ("constructor".equals(System.getProperty("demo.fail", "none"))) {
            throw new IllegalStateException("DEMO_CONSTRUCTOR_FAILED");
        }
    }

    @Override
    public String name() {
        return "probe-provider";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        if ("get".equals(System.getProperty("demo.fail", "none"))) {
            throw new IllegalStateException("DEMO_GET_FAILED");
        }

        Objects.requireNonNull(configuration, "configuration");
        InetAddressResolver builtIn = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {
                Objects.requireNonNull(host, "host");
                Objects.requireNonNull(policy, "policy");

                if (!HOST.equalsIgnoreCase(host)) {
                    return builtIn.lookupByName(host, policy);
                }

                if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(
                            "No requested IPv4 address for " + host);
                }

                // Create address from bytes, do not trigger DNS.
                return Stream.of(InetAddress.getByAddress(HOST, IP));
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                Objects.requireNonNull(addr, "addr");
                if (addr.length != 4 && addr.length != 16) {
                    throw new IllegalArgumentException(
                            "IP address must contain 4 or 16 bytes");
                }

                if (Arrays.equals(addr, IP)) {
                    return HOST;
                }

                return builtIn.lookupByAddress(addr);
            }
        };
    }
}
~~~

**Explaining the three branches:**

- `demo.fail=constructor`: the JDK cannot instantiate `ProbeProvider`; resolver initialization does not complete.
- `demo.fail=get`: the provider is instantiated, yet fails to return a resolver; resolver installation does not complete.
- `demo.fail=none`: the provider returns a real resolver, handles `probe.lab.invalid`, and delegates other names to `Configuration.builtinResolver()`.

The `System.getProperty` calls and string comparisons exist solely to select the failure mode in this test. In production, constructors and `get` should be lightweight and never throw intentionally; do not perform network lookups or wait on threads during provider initialization.

## 6. Program Verifying That Errors Reach the Caller

File `src/ProbeMain.java`:

~~~java
import java.net.InetAddress;

public final class ProbeMain {
    private static final String HOST = "probe.lab.invalid";
    private static final String EXPECTED_IP = "192.0.2.45";

    private static String expectedMarker(String mode) {
        return switch (mode) {
            case "constructor" -> "DEMO_CONSTRUCTOR_FAILED";
            case "get" -> "DEMO_GET_FAILED";
            default -> null;
        };
    }

    private static boolean printAndFindMarker(
            Throwable failure, String marker) {
        boolean found = false;
        int depth = 0;

        // Only the test harness catches Throwable to observe both Error and Exception.
        // Production code should not catch Throwable indiscriminately.
        for (Throwable current = failure;
                current != null && depth < 16;
                current = current.getCause(), depth++) {
            System.out.println(
                    "CAUSE[" + depth + "] "
                    + current.getClass().getName()
                    + ": " + current.getMessage());

            if (current.getMessage() != null
                    && current.getMessage().contains(marker)) {
                found = true;
            }
        }
        return found;
    }

    public static void main(String[] args) {
        String mode = System.getProperty("demo.fail", "none");
        String marker = expectedMarker(mode);

        if (!mode.equals("none")
                && !mode.equals("constructor")
                && !mode.equals("get")) {
            throw new IllegalArgumentException(
                    "Unsupported demo.fail value: " + mode);
        }

        try {
            // This call may trigger JVM-wide resolver installation.
            InetAddress resolved = InetAddress.getByName(HOST);

            if (marker != null) {
                throw new AssertionError(
                        "Expected provider initialization to fail: " + mode);
            }

            if (!EXPECTED_IP.equals(resolved.getHostAddress())) {
                throw new AssertionError(
                        "Unexpected resolution: " + resolved);
            }

            System.out.println("PASS: lookup succeeded -> "
                    + resolved.getHostAddress());
        } catch (Throwable failure) {
            if (marker == null) {
                throw new AssertionError(
                        "Lookup unexpectedly failed", failure);
            }

            boolean found = printAndFindMarker(failure, marker);
            if (!found) {
                throw new AssertionError(
                        "Failure did not contain expected marker: "
                        + marker, failure);
            }

            System.out.println(
                    "PASS: caller observed provider failure (" + mode + ")");
        }
    }
}
~~~

Why does the harness **not** catch only `UnknownHostException`?

- Errors in the constructor or `get` are **resolver initialization** errors, not necessarily hostname resolution errors.
- A provider can throw unchecked exceptions; `ServiceLoader` can wrap constructor errors in `ServiceConfigurationError`.
- In verification code, `catch (Throwable)` lets us print both `Error` and `Exception`. This choice is restricted to the **test harness**, not recommended error handling in applications.

The harness counts a run as **PASS** when:
- `none` mode returns `192.0.2.45`, or
- an error mode includes the corresponding marker in the throwable/cause chain received by the **caller**.

If the marker is missing, the harness throws `AssertionError`, preventing false passes when the provider was not loaded, another provider was selected, or an error happened for an unrelated reason.

## 7. Compiling, Packaging, and Running Three Separate JVMs

The following commands are for **Windows PowerShell**, executed from the `resolver-init-verification` directory.

### 7.1. Compiling the Application and Provider

~~~powershell
New-Item -ItemType Directory -Force -Path build/classes, build/app |
    Out-Null

javac -d build/classes src/verify/resolver/ProbeProvider.java
javac -d build/app src/ProbeMain.java
~~~

### 7.2. Packaging the Provider with Its Service Descriptor

~~~powershell
jar --create --file build/probe-provider.jar -C build/classes . -C resources .
jar --list --file build/probe-provider.jar
~~~

At minimum you must see:

~~~text
verify/resolver/ProbeProvider.class
META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

If the JAR contains `ProbeProvider.class` without the `META-INF/services` resource, `ServiceLoader` will not discover the provider. If the class name inside the resource has the wrong package, initialization will fail to satisfy the test condition.

### 7.3. Running the Successful Baseline (Control)

~~~powershell
java -Ddemo.fail=none -cp "build/app;build/probe-provider.jar" ProbeMain
~~~

Expected:

~~~text
PASS: lookup succeeded -> 192.0.2.45
~~~

This step confirms the registration mechanism works. Without a passing baseline control, you cannot conclude that a failed lookup was caused by the intentional error in the constructor or `get`.

### 7.4. Triggering a Constructor Error

~~~powershell
java -Ddemo.fail=constructor -cp "build/app;build/probe-provider.jar" ProbeMain
~~~

Output looks like:

~~~text
CAUSE[0] java.util.ServiceConfigurationError: ...
CAUSE[1] java.lang.IllegalStateException: DEMO_CONSTRUCTOR_FAILED
PASS: caller observed provider failure (constructor)
~~~

**Note:** The two `CAUSE` lines above illustrate the case where a constructor error is wrapped in `ServiceConfigurationError`. The actual exception chain and stack trace may vary; the more stable verification condition is that **the caller observes the error** and the marker `DEMO_CONSTRUCTOR_FAILED` appears in the cause chain.

### 7.5. Triggering a get(Configuration) Error

~~~powershell
java -Ddemo.fail=get -cp "build/app;build/probe-provider.jar" ProbeMain
~~~

Output looks like:

~~~text
CAUSE[0] java.lang.IllegalStateException: DEMO_GET_FAILED
PASS: caller observed provider failure (get)
~~~

In this case the constructor succeeds, yet `get(Configuration)` throws before returning an `InetAddressResolver`. The lookup that triggers resolver installation must receive the error rather than silently switching to the built-in resolver.

### 7.6. Equivalent Commands on Linux/macOS

The classpath separator on Linux/macOS is `:` instead of `;`:

~~~shell
java -Ddemo.fail=none -cp "build/app:build/probe-provider.jar" ProbeMain
java -Ddemo.fail=constructor -cp "build/app:build/probe-provider.jar" ProbeMain
java -Ddemo.fail=get -cp "build/app:build/probe-provider.jar" ProbeMain
~~~

Each `java` command creates a fresh JVM. Do **not** change the property between lookups in the same process expecting the JDK to reload the provider.

## 8. Interpreting Results Properly: Observe Propagation, Do Not Guess Fallback Mechanics

These conditions must be verified together:

| Case | Verification Signal | What Can Be Concluded |
|---|---|---|
| `demo.fail=none` | Address `192.0.2.45` is returned. | The custom provider was used in the baseline JVM. |
| `demo.fail=constructor` | Caller receives throwable/cause containing `DEMO_CONSTRUCTOR_FAILED`. | Constructor error was not swallowed; resolver installation failed on that attempt. |
| `demo.fail=get` | Caller receives throwable/cause containing `DEMO_GET_FAILED`. | `get` error was not swallowed; resolver installation failed on that attempt. |
| Missing service descriptor | `probe.lab.invalid` is not mapped by the demo provider. | Provider may not have been discovered; do **not** use this outcome as a propagation test. |
| Another provider on classpath | Demo provider's marker may not appear. | Control the classpath; do not infer the demo provider was selected. |

**Do not over-infer:** The contract confirms that the JVM-wide resolver is not set when creating the custom resolver fails and that the error propagates to the caller. It does **not guarantee** retry counts, error ordering under concurrent initialization across threads, or the exact `ServiceLoader` wrapper class on every JDK. Do not write tests that rely on re-initialization behavior within the **same JVM**.

The distinction between the two scenarios:

~~~text
No provider present         -> select built-in resolver
Provider fails to construct -> do not install resolver; caller receives error
~~~

Therefore, a provider that wants to "fall back to default" must **return a resolver successfully**, and then delegate inside the resolver:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    return configuration.builtinResolver();
}
~~~

This snippet is a valid configuration when the intent is to use the built-in resolver; however, it does not test error propagation because `get` does not throw.

## 9. Issues That Commonly Skew Verification

| Testing Mistake | Why It Skews Conclusions | How to Fix |
|---|---|---|
| Failing to package `META-INF/services` | JDK cannot locate the test provider. | Check `jar --list` and exact resource path. |
| Writing short class name instead of fully qualified name | `ServiceLoader` cannot instantiate the right provider. | Write `verify.resolver.ProbeProvider`. |
| Running multiple modes in the same JVM | Resolver may already have been installed on the first attempt. | Each mode is a separate `java` invocation. |
| Using an IP literal instead of a hostname | JDK may handle literals without going through the custom resolver. | Use `probe.lab.invalid`. |
| Using `localhost` as the sole hostname | Some resolution paths handle local routing specially. | Use a dummy hostname recognized by the provider. |
| Catching only `UnknownHostException` | Misses errors during provider initialization. | Harness inspects `Throwable` and cause chain. |
| Matching only the outermost throwable class | Constructor errors can be wrapped by `ServiceLoader`. | Search for marker along the `getCause()` chain. |
| Multiple providers present | First provider in discovery order may not be the test provider. | Control the classpath; prefer a single provider. |
| Throwing inside `lookupByName` instead of constructor/`get` | Verifies lookup failure, not initialization failure. | Intentionally throw inside constructor or `get`. |
| Assuming provider failure falls back to built-in | Contradicts Javadoc contract. | Distinguish absent provider from failing provider. |
| Running test before VM finishes booting | JDK may use built-in resolver for lookups during bootstrap. | Trigger lookup from `main` in a fresh JVM. |

## 10. Practical Design Mindset: Avoid Creating Failures in the First Place

The verification exercise throws intentionally; production code must minimize risk:

- **Simple public no-arg constructor:** avoid DNS, sockets, HTTP, databases, and heavy framework initialization.
- **Lightweight static initializer:** avoid dependencies that might call back into `InetAddress` during provider loading.
- **Concise `get(Configuration)`:** obtain `builtinResolver()` and build a resolver with immutable data; do not call `InetAddress.getByName()` to "test connectivity" here.
- **Delegate at the right layer:** for hostnames outside your domain, call `builtIn.lookupByName(host, policy)`; for IPs outside your domain, call `builtIn.lookupByAddress(addr)`.
- **Do not fake success states:** avoid catching all exceptions and returning `null`, `Stream.empty()`, or arbitrary addresses.
- **Safe logging:** you may log the provider name and failing phase, but do not put sensitive information into markers or stack traces.
- **Controlled heavy resource initialization:** perform it at an appropriate stage with explicit timeouts and synchronization instead of blocking resolver installation.

The Javadoc recommends keeping provider initialization as simple as possible to avoid deadlocks and class-loading cycles. That remains current guidance for JDKs after Java 18.

## 11. Verification Checklist and Self-Assessment Questions

### Checklist

- [ ] JDK used for testing supports JEP 418 (Java 18+).
- [ ] Provider is a `public`, non-abstract class with a `public` no-arg constructor.
- [ ] Service file exists at `META-INF/services/java.net.spi.InetAddressResolverProvider`.
- [ ] Service file contents are `verify.resolver.ProbeProvider`, matching package and class name.
- [ ] Provider JAR is on the application classpath.
- [ ] `none` test resolves `192.0.2.45`.
- [ ] `constructor` test delivers the constructor failure marker to the caller.
- [ ] `get` test delivers the `get(Configuration)` failure marker to the caller.
- [ ] Test harness inspects the cause chain rather than demanding a single fixed exception class.
- [ ] The three modes run in **three fresh JVMs**.
- [ ] `UnknownHostException` from a non-existent hostname is not treated as proof of constructor/`get` failure.
- [ ] Provider creation errors are not treated as a trigger to fall back to the built-in resolver.

### Self-Assessment Questions

1. Distinguish the scenario where `ServiceLoader` **finds no provider** from the scenario where a provider is found yet its constructor throws.
2. Why is `InetAddress.getByName("probe.lab.invalid")` better than an IP literal for triggering verification?
3. Why can a constructor error appear wrapped as a `ServiceConfigurationError`?
4. Why should you search for the marker in the `getCause()` chain instead of catching only `IllegalStateException`?
5. If `get(Configuration)` throws an exception, does the JDK guarantee automatic installation of the built-in resolver?
6. If you run `demo.fail=none` and then change the property to `get` in the same JVM, why is the result unreliable for verifying initialization?
7. How do you design a provider that "handles internal hostnames only, and delegates other names to default" without throwing inside `get`?
8. Why does an `UnknownHostException` thrown from `lookupByName` not prove a provider initialization failure?

**Conclusion:** Under the Resolver SPI introduced in Java 18, an error in a provider's constructor or in `get(Configuration)` is a **resolver initialization failure** and is observable by the caller that triggered the `InetAddress` lookup. If no provider exists, the JDK uses the built-in resolver; if a provider is found yet creating the resolver fails, **no silent fallback is guaranteed**. Use a provider with controlled failure modes, run each mode in a fresh JVM, and inspect the throwable/cause chain to prove the contract.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 25: `InetAddressResolverProvider` – lifecycle, constructors, `get(Configuration)`, and error propagation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 26: `InetAddressResolverProvider` – contract maintained on modern JDKs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 25: `InetAddressResolver` – forward/reverse lookup](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 25: `ServiceLoader` – service provider configuration and loading errors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html).
