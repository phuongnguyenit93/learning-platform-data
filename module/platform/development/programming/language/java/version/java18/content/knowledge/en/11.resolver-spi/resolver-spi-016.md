# Multiple Coexisting Providers: Implementation-Dependent Discovery Order and Avoiding Ambiguous Selection

> **Chapter:** Resolver SPI  
> **Applies to:** Java 18 and later, including modern JDKs that still support `java.net.spi.InetAddressResolverProvider`.

## 1. Problem: An Application with Multiple Name Resolution Providers

Since Java 18, the **Internet-Address Resolution SPI** (JEP 418) allows integrating a custom address resolver through `java.net.spi.InetAddressResolverProvider`. When an application calls `InetAddress.getByName(...)`, `InetAddress.getAllByName(...)`, or APIs using `InetAddress`'s name resolution mechanism, the JVM may use the `InetAddressResolver` supplied by the installed provider.

In a real application, multiple libraries or modules may simultaneously package providers. For example:

- `corp-dns.jar` bundles a provider resolving names on the corporate network.
- `observability-dns.jar` bundles a provider logging DNS diagnostics.
- Another module declares a provider to alter lookup strategies in test environments.

If multiple providers appear simultaneously at runtime, assuming which provider gets used based on **class name, JAR name, dependency order, or `ServiceLoader` enumeration output** can cause the application to behave differently when changing packaging, environments, or JDK builds.

**Key principle:** the `InetAddressResolverProvider` API contract provides no portable priority mechanism for applications to designate the winning provider by name, weight, or list position. Never build application correctness upon selection order when multiple providers exist.

## 2. Distinguishing Provider Discovery from Resolver Usage

| Concept | Meaning | What You Can Rely On |
| --- | --- | --- |
| **Registration** | Placing a provider where Java can locate it, e.g., `provides ... with` in a module or a service file on the classpath | You can control artifact contents and runtime images |
| **Discovery** | Service loading mechanism recognizing available providers | You can inspect which providers are present; do not infer application priority from it |
| **Selection** | `InetAddress`'s mechanism deciding which resolver gets used | When multiple providers coexist, no stable selection order is guaranteed by the API |
| **Lookup** | Selected resolver executing `lookupByName` or `lookupByAddress` | You can observe actual calls via instrumentation inside the resolver |

This SPI involves two primary types:

- `InetAddressResolverProvider`: base class for supplying a resolver; implements `name()` and `get(Configuration)`.
- `InetAddressResolver`: interface performing name-to-address resolution via `lookupByName(...)`, and address-to-name via `lookupByAddress(...)`.

`Configuration.builtinResolver()` supplies the platform's built-in resolver so a provider can delegate or fall back. If no custom provider is installed, `InetAddress` uses the platform's default resolution mechanism.

**Scope note:** multiple IPv4/IPv6 addresses returned from *a single lookup* is a matter of address ordering and `LookupPolicy`; it is distinct from *multiple providers* being discovered together. Do not conflate these two types of ordering.

## 3. Where Do Providers Come From?

### 3.1. Applications Using the Java Platform Module System (JPMS)

In `module-info.java`, a service-providing module can declare:

```java
module vn.example.resolver {
    provides java.net.spi.InetAddressResolverProvider
        with vn.example.resolver.OnlyResolverProvider;
}
```

The provider must be packaged and instantiable by the service mechanism per JPMS rules. Having multiple modules declaring `provides` increases the number of available providers, yet **creates no application-controlled priority order**.

### 3.2. Applications Using the Classpath

For a JAR running on the classpath, the service registration file has the path:

```text
META-INF/services/java.net.spi.InetAddressResolverProvider
```

The file content can be the provider class name:

```text
vn.example.resolver.OnlyResolverProvider
```

An application with multiple JARs containing this service file may discover multiple providers. When building a fat JAR or performing shading, check **merging of `META-INF/services` files**: incorrect merging can drop a provider or retain an unwanted one. Either outcome can make deployment differ from expectations.

### 3.3. Why Should You Not Depend on Order?

Even if one run sees provider A before B, that does not prove A will always be chosen across every JVM or packaging format. Service discovery order can be affected by classpath layout, module path, class loaders, and implementation details. Moreover, the order printed by diagnostic tools **is not a guarantee** of how `InetAddress` chooses a provider.

In particular, a provider's `name()` is an identifier for the SPI, **not** a `priority` parameter or a name-comparison tie-breaker across multiple providers. Do not name a provider `000-first`, `primary`, or similar expecting Java to prioritize it automatically.

## 4. Unambiguous Design: A Single Provider Selecting Strategy Internally

A simple and controllable solution is to **package exactly one `InetAddressResolverProvider`** in the runtime and have that provider select behavior through explicit configuration. The example below illustrates two modes: using the JVM's built-in resolver or wrapping the built-in resolver to log calls. Both delegate actual lookups to the existing resolver, thus avoiding inventing DNS rules or breaking `LookupPolicy`.

```java
package vn.example.resolver;

import java.net.UnknownHostException;
import java.net.InetAddress;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.stream.Stream;

public final class OnlyResolverProvider extends InetAddressResolverProvider {
    @Override
    public String name() {
        return "app-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        InetAddressResolver builtin = configuration.builtinResolver();
        String mode = System.getProperty("app.resolver.mode", "platform");

        return switch (mode) {
            case "platform" -> builtin;
            case "trace" -> new InetAddressResolver() {
                @Override
                public Stream<InetAddress> lookupByName(
                        String host, LookupPolicy lookupPolicy)
                        throws UnknownHostException {
                    System.err.println("[resolver] lookupByName: " + host);
                    return builtin.lookupByName(host, lookupPolicy);
                }

                @Override
                public String lookupByAddress(byte[] address)
                        throws UnknownHostException {
                    System.err.println("[resolver] lookupByAddress");
                    return builtin.lookupByAddress(address);
                }
            };
            default -> throw new IllegalArgumentException(
                    "Unsupported app.resolver.mode: " + mode);
        };
    }
}
```

To use this class, register only **one** provider via `module-info.java` or `META-INF/services` as in Section 3. At startup, specify the mode:

```bash
java -Dapp.resolver.mode=platform -cp "app.jar:resolver.jar" vn.example.Main
java -Dapp.resolver.mode=trace    -cp "app.jar:resolver.jar" vn.example.Main
```

> The commands above illustrate classpath syntax on operating systems using `:`. On Windows, the classpath separator is `;`. `vn.example.Main` represents the application's entry-point class.

In real applications, configuration can switch between an internal resolver and the platform resolver. When implementing lookups yourself, you must honor the `InetAddressResolver` contract, including `UnknownHostException`, `LookupPolicy`, IPv4/IPv6 address families, and reverse lookup behavior. The example above avoids those pitfalls by delegating all resolution.

**Why is this deterministic?** The runtime has only one available provider, and the operating mode is decided by an explicit `app.resolver.mode` property value. Changing dependency order will not force the JVM to choose between two competing providers.

## 5. When Multiple Strategies Must Be Coordinated

If you need corporate DNS, logging, and fallback, combine them **inside one resolver** instead of registering three competing `InetAddressResolverProvider`s:

```text
InetAddress
    |
    v
OnlyResolverProvider
    |  (explicit configuration)
    v
Coordinating Resolver
    |-- look up internal names when matching managed domain
    |-- delegate to builtinResolver() for other names
    `-- log/record metrics on the processing path
```

For example, a policy might be: look up names in `*.corp.example` via an internal source; delegate all other names to `builtinResolver()`. This policy must be intentionally implemented and tested separately, especially for resolution failures, reverse lookups, caching, and nonexistent internal names. Do not automatically assume every error from internal DNS should fall back to public DNS, as that could leak internal names.

If multiple libraries declare the SPI, there are two practical options: strip registrations of unselected providers from deployment artifacts, or turn those libraries into components invoked directly by **one** coordinating provider. Merely reordering dependencies to force a provider choice is fragile.

## 6. Observing and Verifying on a Real JVM

### 6.1. Checking Present Providers

The snippet below uses `ServiceLoader` to help diagnose which providers the specified class loader can discover:

```java
import java.net.spi.InetAddressResolverProvider;
import java.util.ServiceLoader;

public class ListResolverProviders {
    public static void main(String[] args) {
        ServiceLoader.load(
                InetAddressResolverProvider.class,
                ClassLoader.getSystemClassLoader())
            .stream()
            .map(ServiceLoader.Provider::type)
            .map(Class::getName)
            .forEach(System.out::println);
    }
}
```

This is a **presence check**, not proof of which provider `InetAddress` selected. Results also depend on the class loader and packaging under inspection; when running under the module system, also check which modules declare `provides`.

### 6.2. Verifying the Resolver Is Actually Invoked

1. Create a deployment where the runtime has exactly one provider, then enable `-Dapp.resolver.mode=trace`.
2. Launch a **fresh JVM**, call `InetAddress.getByName("example.com")` or a dedicated test hostname.
3. Observe the log `[resolver] lookupByName: ...`; this log proves the resolver method executed.
4. Re-run the same test with `platform` and compare results. If changing the provider list during testing, spawn a fresh JVM for each configuration.

**Why a fresh JVM?** Resolver initialization and `InetAddress` caching mechanisms can cause repeated tests in the same process not to take the expected lookup path. A cache hit does not prove the provider disappeared; likewise, merely seeing the provider class loaded does not prove its resolver served a query.

### 6.3. Scenarios to Include in Deployment Tests

| Scenario | What to Verify |
| --- | --- |
| Classpath/module path has exactly one provider | Resolver is invoked with the expected configuration |
| Two dependencies accidentally register the SPI | Packaging check detects and blocks ambiguous configuration |
| Fat JAR/shading modifies `META-INF/services` content | Desired provider remains registered, neither duplicated nor dropped |
| Cache serves subsequent calls without hitting the resolver | Do not misdiagnose provider status solely from log counts |
| IPv4/IPv6 lookups and reverse lookups | Custom provider complies with `LookupPolicy` and API contract |
| Changing JDK version/runtime image | Re-verify provider list and observed behavior |

In CI, you can add an artifact or module-path validation rule: **only one provider is allowed to appear** in the application if system architecture requires a deterministic resolver. This rule is simpler than trying to predict JVM selection order.

## 7. Common Misconceptions

- **"The provider printed first by `ServiceLoader` will always be used."** False: diagnostic listings do not establish a selection contract for `InetAddress`.
- **"`name()` sets priority."** False: there is no SPI convention using the name to determine priority order.
- **"Ordering JARs or dependencies guarantees picking the right provider."** False: ordering can shift with packaging and deployment mechanics.
- **"Just leave multiple providers and see which one the JVM picks."** Insufficient for production: observing one run does not guarantee stable behavior across environments.
- **"No logs means the provider did not run."** Not necessarily: caching, different lookup paths, or alternate branches may prevent logging.
- **"Implementing the SPI means you don't need the default resolver."** Untrue in many designs: `Configuration.builtinResolver()` is the sanctioned way to delegate and reduce custom implementation scope.

## 8. Takeaways and Self-Check

**Deployment rule:** package one `InetAddressResolverProvider`, configure strategies explicitly, use `builtinResolver()` when delegation is needed, and verify with an actual lookup in a fresh JVM. Never infer priority from discovery order.

**Self-check questions:**

1. Two JARs both declare `InetAddressResolverProvider`; why is `ServiceLoader`'s printed order not proof of the JVM's selection?
2. If you need both a DNS-monitoring resolver and an internal resolver, how do you use both while guaranteeing intentional strategy selection?
3. Why should you measure `lookupByName` calls in a fresh JVM when testing provider changes?
4. For an application packaged as a fat JAR, what must you check inside `META-INF/services/java.net.spi.InetAddressResolverProvider`?

**Standard reference to check when upgrading JDKs:** JEP 418 *Internet-Address Resolution SPI* and the Javadoc of `java.net.spi.InetAddressResolverProvider`, `java.net.spi.InetAddressResolver`, and `java.net.InetAddress` for the exact JDK version running your application.
