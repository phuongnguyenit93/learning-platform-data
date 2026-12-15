# No Provider vs. Provider Initialization Failure: Built-in Resolver Fallback vs. Propagated Errors

**Chapter:** Resolver SPI  
**Scope:** Java 18 introduced the Internet-Address Resolution SPI (JEP 418); the contract of `java.net.spi.InetAddressResolverProvider` and `java.net.spi.InetAddressResolver` remains supported on modern JDKs.

## Learning Objectives

After this lesson, you will be able to:

- Explain when `InetAddress` uses the built-in resolver and when it attempts to install a provider-supplied resolver.
- Distinguish three outcome groups: **no provider found**, **provider found but initialization failed**, and **resolver active yet hostname lookup failed**.
- Build a standalone experiment to observe an exception from `get(Configuration)` propagating out of `InetAddress.getByName(...)`.
- Diagnose `ServiceLoader` configuration errors without confusing them with the absence of a provider.

## 1. `InetAddress`'s Resolver Selection Contract

Since Java 18, `InetAddress` supports an SPI allowing applications to supply how hostnames and IP addresses are resolved. `InetAddressResolverProvider` is the **factory** that creates an `InetAddressResolver`, while the resolver performs forward (hostname → IP) and reverse (IP → hostname) lookups.

During a JVM run, once the VM has completed initialization and the first `InetAddress` call requires a lookup, setting up the system resolver follows this contract:

1. Use `ServiceLoader` with the **system class loader** to locate `InetAddressResolverProvider`.
2. **No provider found:** install the JDK's built-in resolver as the system-wide resolver.
3. **Provider found:** instantiate the selected provider and call `provider.get(configuration)` to obtain the resolver. If successful, the returned resolver is installed for subsequent lookups.
4. **Creating the resolver from the found provider throws an error or exception:** the system resolver is **not set** on that attempt; the error/exception propagates to the caller of the `InetAddress` operation that triggered the lookup.

If multiple providers exist, discovery order is an implementation detail; do not assume an ordering or expect automatic failover to the next provider if the chosen provider breaks.

`InetAddress` may use the built-in resolver for lookups occurring **before JVM initialization completes**. This is a startup detail documented separately in the API specification, not a recovery rule when provider initialization fails.

`ServiceLoader` finds services via the provider registration mechanism: classpath applications typically place `META-INF/services/java.net.spi.InetAddressResolverProvider` in a JAR/resource directory; explicit module applications use the appropriate `provides ... with ...` declaration.

### Decision Diagram

```mermaid
flowchart TD
    A["Lookup needing a resolver after JVM startup"] --> B["ServiceLoader searches InetAddressResolverProvider"]
    B --> C{"Provider found?"}
    C -- "No" --> D["Select built-in resolver"]
    C -- "Yes" --> E["Instantiate provider and call get(Configuration)"]
    E --> F{"Resolver creation succeeded?"}
    F -- "Yes" --> G["Install resolver returned by provider"]
    F -- "Error / exception" --> H["Resolver not installed; propagate error to caller"]
    D --> I["Perform lookup"]
    G --> I
```

The crucial point is the fallback condition: **no provider found** is different from **provider found but initialization failed**. The second branch surfaces the error so callers/operators detect broken configuration or provider code.

## 2. Comparing Cases to Distinguish

| State | Correct Behavior per API | Diagnostic Signal |
| --- | --- | --- |
| No provider discovered | Selects the JDK built-in resolver | Lookups follow the machine's name resolution config; may succeed or throw `UnknownHostException` depending on hostname |
| Provider discovered, provider object instantiation fails | Does not silently switch to the built-in resolver as in the "no provider" branch | `ServiceLoader` may throw `ServiceConfigurationError`; inspect root cause |
| Provider object created, yet `get(Configuration)` throws `RuntimeException` or `Error` | Does not set the system resolver on that attempt; propagates error to the caller that triggered lookup | Stack trace passes through resolver setup and includes the cause from `get` |
| Provider initializes successfully and returns resolver | Uses that resolver for subsequent lookups | Results follow the resolver implementation |
| Resolver is installed, yet hostname is not found | **Lookup** error per `lookupByName` contract, not an **initialization** error | Typically `UnknownHostException` |

**Note:** A service file with invalid content, a missing provider class, or a broken constructor is **not equivalent** to having no provider registered. That can be a service configuration error that must be investigated rather than assumed to mean no provider exists.

## 3. Minimal Experiment: Two Configurations, Two JVMs

This example uses a lookup program and a provider that intentionally throws an error from `get(Configuration)`. No `InetAddressResolver` implementation is needed since this lesson only tests the failed-initialization branch.

Example directory layout:

```text
resolver-demo/
├── src/
│   └── demo/
│       ├── Lookup.java
│       └── BrokenProvider.java
└── broken/
    └── META-INF/
        └── services/
            └── java.net.spi.InetAddressResolverProvider
```

**`src/demo/Lookup.java`**

```java
package demo;

import java.net.InetAddress;

public final class Lookup {
    public static void main(String[] args) throws Exception {
        System.out.println("BEFORE_LOOKUP");
        InetAddress address = InetAddress.getByName("localhost");
        System.out.println("RESOLVED=" + address.getHostAddress());
        System.out.println("AFTER_LOOKUP");
    }
}
```

**`src/demo/BrokenProvider.java`**

```java
package demo;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;

public final class BrokenProvider extends InetAddressResolverProvider {
    public BrokenProvider() {
        // Simple constructor to isolate the failure at get(...).
    }

    @Override
    public String name() {
        return "broken-provider-demo";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        System.out.println("PROVIDER_GET_CALLED");
        throw new IllegalStateException("DEMO_RESOLVER_INIT_FAILED");
    }
}
```

**`broken/META-INF/services/java.net.spi.InetAddressResolverProvider`**

```text
demo.BrokenProvider
```

The registration file contains the **fully qualified class name**, saved as UTF-8; do not append `.class` or `.java`. It sits under `broken` so we can explicitly add or omit provider registration via the classpath.

### Step 1 — Compile Once

In `resolver-demo`, run on a JDK supporting this SPI (Java 18 or later):

```shell
javac -d out src/demo/Lookup.java src/demo/BrokenProvider.java
```

After compiling, `out` contains only `.class` files. Having `BrokenProvider` on the classpath **does not automatically register** it as a service: `ServiceLoader` still needs the corresponding registration metadata.

### Step 2 — No Provider: Built-in Resolver

```shell
java -cp out demo.Lookup
```

Because there is no service registration file on the classpath in this run, `ServiceLoader` does not discover `BrokenProvider`. The lookup executes via the built-in resolver. Typical sample output:

```text
BEFORE_LOOKUP
RESOLVED=127.0.0.1
AFTER_LOOKUP
```

`localhost` may return `::1` or another address depending on machine configuration and IPv4/IPv6 preference. The exact IP value is not the test criterion; what to verify is that the program **does not print** `PROVIDER_GET_CALLED`, and resolution follows the built-in resolver's configuration.

### Step 3 — Provider Present, Yet Resolver Initialization Fails

Run in a **fresh JVM process**, this time adding the `broken` directory to the classpath:

**Windows (semicolon classpath separator):**

```shell
java -cp "out;broken" demo.Lookup
```

**Linux/macOS (colon classpath separator):**

```shell
java -cp "out:broken" demo.Lookup
```

Expected output looks like (stack trace abbreviated):

```text
BEFORE_LOOKUP
PROVIDER_GET_CALLED
Exception in thread "main" java.lang.IllegalStateException: DEMO_RESOLVER_INIT_FAILED
    ...
```

`AFTER_LOOKUP` is not printed because `get(Configuration)` threw an exception. The message `DEMO_RESOLVER_INIT_FAILED` originates from the provider itself, proving resolver initialization ran and the error propagated to the caller of `InetAddress.getByName`. The JDK **does not silently fall back to the built-in resolver to retry this lookup**.

Each case must run in a **separate JVM**: the resolver used by `InetAddress` is process-wide and is normally selected once when the first post-bootstrap lookup is needed. Merely changing the classpath or registration resources while a process is running does not recreate a clean experiment.

## 4. When the Constructor Fails, the Exception May Be Wrapped

Replace `BrokenProvider`'s constructor in the experiment with:

```java
public BrokenProvider() {
    throw new IllegalStateException("DEMO_PROVIDER_CTOR_FAILED");
}
```

Recompile and run with the classpath containing `broken`. When `ServiceLoader` cannot instantiate the provider, the error is typically reported as `java.util.ServiceConfigurationError`, with an inner cause pointing to `DEMO_PROVIDER_CTOR_FAILED`; `get(Configuration)` is not called.

Distinction from the previous example:

- **Failure in constructor / class loading / service config:** provider discovery or instantiation failed; `ServiceLoader` may wrap the cause in `ServiceConfigurationError`.
- **Failure thrown from `get(Configuration)`:** the `InetAddressResolverProvider` documentation specifies that the error or exception propagates to the caller that triggered the lookup.
- Both belong to the **error path of a selected provider**, not the "no provider found" case.

Therefore, when troubleshooting, inspect the **entire cause chain** (`getCause()`) and stack trace instead of guessing solely from the outermost exception name.

## 5. Intentional Delegation vs. Automatic Fallback

The `InetAddressResolverProvider.Configuration` API provides `builtinResolver()`. A provider can **intentionally** return or delegate to the built-in resolver:

```java
@Override
public InetAddressResolver get(Configuration configuration) {
    return configuration.builtinResolver();
}
```

In this case **a provider was found and `get` ran successfully**; the provider itself chose to use the built-in resolver. This is explicit application-programmed behavior, completely different from the runtime silently skipping a failing provider during initialization. To fall back for specific hostnames, a provider can build a custom resolver that delegates individual lookups to `builtinResolver()` according to its own rules.

Do not swallow all exceptions in `get` with a `catch` block returning the built-in resolver: doing so hides real configuration bugs. Only use delegation when it is an intentional policy with proper logging and monitoring.

## 6. Diagnostic Procedure for a Real Incident

1. **Identify the failure phase.** If you see `UnknownHostException` while resolving a hostname, check DNS, hosts file, resolver policy, and queried name. If the stack trace stops at `ServiceLoader`, provider constructor, or `get(Configuration)`, prioritize diagnosing provider deployment/initialization errors.
2. **Verify registration path.** For classpath, confirm `META-INF/services/java.net.spi.InetAddressResolverProvider` sits at the resource root and the declared class exists. For explicit modules, check `provides java.net.spi.InetAddressResolverProvider with ...;` and confirm the module is present at runtime.
3. **Isolate the provider.** In a test run, leave only one provider to avoid JVM/implementation-dependent selection order. Check traces in the constructor and `get`.
4. **Spawn a fresh JVM for each scenario.** Compare a setup without provider registration, a setup with a healthy provider, and a setup with a provider intentionally throwing an error; do not rely on swapping service files within the same process.
5. **Keep initialization simple.** Avoid performing complex `InetAddress` lookups right inside the constructor or provider initialization due to class-loading cycle or deadlock risks. Use tests and logs to catch errors early.

### Self-Check Questions

**1. No provider is on the service-loading path, yet a hostname query fails. Is this an SPI initialization error?**  
No. The built-in resolver may have been selected successfully; hostname lookup failure is a separate issue and may manifest as `UnknownHostException`.

**2. A provider has valid registration metadata, yet `get` throws `IllegalStateException`. Is the JVM obligated to retry with the built-in resolver?**  
No. The SPI contract specifies that initialization errors/exceptions propagate to the caller that triggered the lookup and the system resolver is not set by that failed attempt.

**3. Does a provider returning `configuration.builtinResolver()` mean "no provider discovered"?**  
No. The provider was discovered and selected; it intentionally supplies the built-in resolver.

**4. Why is seeing `ServiceConfigurationError` insufficient to conclude DNS is broken?**  
Because this exception can occur when `ServiceLoader` fails to read metadata, load the class, or instantiate the provider—before any ordinary DNS lookup is ever performed.

## References

- [JDK 27 — `InetAddressResolverProvider`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html): provider selection rules, built-in resolver selection, and error propagation from initialization.
- [JDK 27 — `InetAddressResolverProvider.Configuration`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html): `builtinResolver()` and intentional delegation.
- [JDK 27 — `InetAddressResolver`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/net/spi/InetAddressResolver.html): `lookupByName`/`lookupByAddress` lookup contracts and `UnknownHostException`.
- [JDK 27 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.html): service provider registration mechanism and service loading errors.
