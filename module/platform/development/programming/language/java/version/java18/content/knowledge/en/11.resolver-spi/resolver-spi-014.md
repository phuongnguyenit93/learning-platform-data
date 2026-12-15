# ServiceLoader and the System Class Loader: Scope of Providers Discovered by InetAddress

## 1. Real-World Problem

An application may load libraries using multiple class loaders: the application class loader, a plugin class loader, or a framework-created class loader. If a plugin brings along an `InetAddressResolverProvider` implementation, will `InetAddress.getByName(...)` automatically use that implementation?

**Not necessarily.** Since Java 18, the `java.net.InetAddress` API provides an extension mechanism for resolving hostnames and IP addresses via `java.net.spi.InetAddressResolverProvider`. `InetAddress`'s provider discovery mechanism relies on `ServiceLoader` with the **system class loader**. Therefore, what decides discovery is whether the provider is visible within that service-loading scope; having a private class loader able to load the provider class on its own is not enough.

This lesson focuses on this API contract on modern JDKs, specifically the search scope, how to register, and how to verify which provider is used.

## 2. Three Components to Distinguish

| Component | Role |
| --- | --- |
| `InetAddress` | The API application code calls to resolve hostnames to IP addresses and perform reverse-lookup-related operations. |
| `InetAddressResolverProvider` | Extension point (SPI): supplies an `InetAddressResolver` for `InetAddress` to use. |
| `ServiceLoader` | Java's mechanism for finding implementations registered as service providers, based on the corresponding class loader and module/classpath configuration. |

In this API, `InetAddressResolver` defines two primary operations:

- `lookupByName(String host, InetAddressResolver.LookupPolicy lookupPolicy)` returns a stream of IP addresses matching the lookup policy.
- `lookupByAddress(byte[] addr)` performs a reverse lookup from an IP address to a hostname; may throw `UnknownHostException` when unresolvable.

`InetAddressResolverProvider` supplies `name()` and `get(Configuration)`. Through `Configuration.builtinResolver()`, the provider can obtain the JDK's built-in resolver to delegate queries it does not handle itself.

Key point: this is a **JVM-wide shared resolver** for `InetAddress`, not a resolver chosen separately per `InetAddress` instance, per thread, or per calling class loader.

## 3. How Does the System Class Loader Bound the Discovery Scope?

In many typical applications, the system class loader is the class loader that loads application classes on the classpath. You can inspect it with:

~~~java
ClassLoader systemLoader = ClassLoader.getSystemClassLoader();
System.out.println(systemLoader);
~~~

The JVM does not require every environment to have the same name or implementation class for the system class loader. Rely on `ClassLoader.getSystemClassLoader()` rather than assuming it is always a specific concrete class.

Two ways of invoking `ServiceLoader` must be kept separate:

~~~java
import java.net.spi.InetAddressResolverProvider;
import java.util.ServiceLoader;

// Typical convenience call: uses the thread context class loader.
var byContextLoader = ServiceLoader.load(InetAddressResolverProvider.class);

// Class loader scope used to locate providers for InetAddress.
var bySystemLoader = ServiceLoader.load(
        InetAddressResolverProvider.class,
        ClassLoader.getSystemClassLoader());
~~~

Calling `ServiceLoader.load(Service.class)` typically uses the current thread's **thread context class loader (TCCL)**. However, `InetAddress` does not rely on an application changing the TCCL to select the system resolver. If the TCCL sees the provider while the system class loader does not, a `ServiceLoader` enumeration via TCCL can succeed while `InetAddress` still does not use that provider.

### Common Scenarios

| Provider Location / Packaging | Outcome to Understand |
| --- | --- |
| JAR on the application classpath with an accurate `META-INF/services` declaration | Provider can be discovered via the system class loader. |
| Resolved named module with `provides ... with ...` in the appropriate service-loading scope | Provider can be discovered via the module system's service mechanism. |
| JAR only inside a custom child class loader, not visible to the system class loader | Does not automatically become the provider for `InetAddress`. |
| Only setting TCCL to point to a custom class loader | Insufficient to replace the system resolver used by `InetAddress`. |
| Calling `ServiceLoader.load(..., childLoader)` inside plugin code | Only proves **that ServiceLoader call** sees the provider; not proof `InetAddress` selected it. |
| Multiple providers discovered simultaneously | Only the first discovered provider is used; do not rely on ordering to design the system. |

With the module system, **having a JAR on the module path** does not mean that module has been resolved in the runtime configuration. Nor should you assume a module created in a separate `ModuleLayer`, or a library in an application server's class loader, will automatically be selected as `InetAddress`'s resolver.

High-level flow diagram:

~~~mermaid
flowchart TD
    A["Application code calls InetAddress"] --> B["JVM system resolver"]
    B --> C["ServiceLoader discovers providers in system class loader scope"]
    C --> D{"Provider found?"}
    D -->|Yes| E["Select the first discovered provider"]
    D -->|No| F["Use the JDK built-in resolver"]
    E --> G["Provider creates InetAddressResolver"]
    G --> H["Perform name / address lookup"]
    F --> H
~~~

The diagram depicts **the system resolver initialization decision**; it does not mean every `getByName` call re-runs `ServiceLoader`.

## 4. Example Provider Delegating to the Built-in Resolver

To observe the flow without writing a new DNS resolver, we create a provider that logs and delegates to the built-in resolver. The APIs used in the example have been public since Java 18 and remain relevant on modern JDKs.

File `src/main/java/demo/dns/TracingResolverProvider.java`:

~~~java
package demo.dns;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;
import java.util.stream.Stream;

public final class TracingResolverProvider extends InetAddressResolverProvider {

    public TracingResolverProvider() {
    }

    @Override
    public String name() {
        return "tracing-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        InetAddressResolver delegate = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host,
                    InetAddressResolver.LookupPolicy lookupPolicy)
                    throws UnknownHostException {

                System.err.println("[resolver] lookupByName: " + host);
                return delegate.lookupByName(host, lookupPolicy);
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {

                System.err.println("[resolver] lookupByAddress");
                return delegate.lookupByAddress(addr);
            }
        };
    }
}
~~~

Here:

1. `TracingResolverProvider` is an SPI implementation and has a public no-argument constructor so `ServiceLoader` can instantiate it.
2. `name()` returns the provider's name; setting a name here **does not replace** the service registration mechanism.
3. `get(Configuration)` uses `builtinResolver()` to obtain the built-in resolver, constructing an `InetAddressResolver` with clear behavior.
4. `lookupByName` forwards `lookupPolicy` unchanged to the delegate, avoiding arbitrarily dropping IPv4/IPv6 requirements or ordering preferences.
5. `lookupByAddress` also delegates, keeping reverse lookup coverage intact.

**Do not call `InetAddress.getByName(...)` from inside the `lookupByName(...)` implementation itself to "delegate".** Once the custom resolver is active, that call can route back through the resolver itself and cause recursion. Use `configuration.builtinResolver()` when the goal is to build on the built-in resolver.

This is a learning example: logging on the lookup path can expose queried hostnames. In production deployments, manage log data carefully and ensure the implementation is safe for concurrent use by multiple threads.

## 5. Registering a Provider on the Classpath

When the provider is a standard library, create the service descriptor file in resources:

`src/main/resources/META-INF/services/java.net.spi.InetAddressResolverProvider`

The file content consists solely of the fully qualified provider class name:

~~~text
demo.dns.TracingResolverProvider
~~~

When packaging the JAR, ensure the exact layout is:

~~~text
tracing-resolver.jar
├── demo/dns/TracingResolverProvider.class
├── demo/dns/TracingResolverProvider$1.class
└── META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

The service descriptor filename must be the **fully qualified name of the SPI interface**; its content must point to the exact provider class. Both the provider and descriptor must reside where the system class loader can find them when running the program.

Verification application example:

~~~java
package demo.app;

import java.net.InetAddress;
import java.util.Arrays;

public final class Main {
    public static void main(String[] args) throws Exception {
        System.out.println(Arrays.toString(
                InetAddress.getAllByName("localhost")));
    }
}
~~~

If `app.jar` contains the application and `tracing-resolver.jar` contains the properly packaged provider, you can run it as:

~~~bash
# macOS / Linux: ':' separates classpath entries
java -cp "app.jar:tracing-resolver.jar" demo.app.Main
~~~

~~~powershell
# Windows: ';' separates classpath entries
java -cp "app.jar;tracing-resolver.jar" demo.app.Main
~~~

When `InetAddress` actually calls the resolver and the query is not yet satisfied from cache, standard error output may include a line like:

~~~text
[resolver] lookupByName: localhost
~~~

Do not use a single log line as the sole criterion for conclusions: the JVM may have performed a query before entering `main`, and `InetAddress` results may be cached. Run each test in a **fresh JVM** and cross-check with the diagnostic provider listing.

## 6. Registering via a Named Module

With the Java Platform Module System, the service provider is declared in the **provider module's** `module-info.java`:

~~~java
module demo.resolver {
    provides java.net.spi.InetAddressResolverProvider
        with demo.dns.TracingResolverProvider;
}
~~~

A module that consumes `InetAddress` does not need `uses` merely to call `InetAddress.getByName(...)`. The JDK's internal mechanism uses this service. If an application **directly** calls `ServiceLoader.load(InetAddressResolverProvider.class)` from a separate named module, the module directly calling `ServiceLoader` must declare `uses` per JPMS rules.

When running, ensure the provider module is resolved, for example with the provider module located in the `mods` directory:

~~~bash
java --module-path mods --add-modules demo.resolver \
     -cp app.jar demo.app.Main
~~~

The command above illustrates adding the provider module to the startup configuration. The `mods` directory must contain the properly compiled module artifact; exact layout depends on your build. For a named module declaring `provides`, you do not need to also create `META-INF/services` to substitute for `module-info.java`.

**Note:** If `demo.resolver` is merely present on the module path without being resolved, do not assume `InetAddress` will discover it. Likewise, creating a new module layer after the application has already started will not automatically swap a previously selected provider.

## 7. Selection Timing and the Impact of Multiple Providers

When `InetAddress` establishes the shared resolver, the JDK searches for providers using the mechanism described above. If no valid provider is discovered, the built-in resolver is used. If multiple providers are present, **the first discovered provider** is selected. Discovery order is not a stable priority configuration contract across packaging methods and runtime environments.

Practical consequences:

- Register a single intentional provider per runtime configuration rather than relying on JAR or module ordering.
- Finish packaging and configuring the provider before the JVM begins performing name resolution. Changing the TCCL or adding a JAR to a custom class loader after the resolver has been selected will not replace the active resolver.
- Do not assume you can pick different resolvers per tenant, plugin, or thread by switching the context class loader.
- When testing provider changes, launch a fresh JVM process so measurements reflect the new configuration.
- If a provider has registration errors, initialization errors, or lookup errors, investigate those errors; do not assume the JDK always ignores errors and silently moves to the next provider.

A resolver supplied by a provider may serve multiple concurrent calls. In production implementations, consider thread safety, IPv4/IPv6 policy, `InetAddress` caching, `UnknownHostException` errors, and consistency between forward and reverse lookups.

## 8. Checking the Right Scope Instead of Only Checking Class Presence

The following snippet is a simple diagnostic step to **list** the providers `ServiceLoader` sees through the system class loader:

~~~java
import java.net.spi.InetAddressResolverProvider;
import java.util.ServiceLoader;

public final class ProviderDiagnostics {
    public static void main(String[] args) {
        ClassLoader systemLoader = ClassLoader.getSystemClassLoader();

        ServiceLoader<InetAddressResolverProvider> providers =
                ServiceLoader.load(InetAddressResolverProvider.class, systemLoader);

        providers.stream().forEach(provider ->
                System.out.println(provider.type().getName()));
    }
}
~~~

`provider.type()` lets you inspect the implementation class without calling `provider.get()` yourself. Enumeration helps catch **discovery** errors, though it does not yet prove the entire resolver creation and lookup path succeeds. To test end-to-end, run in a fresh JVM and execute a query via `InetAddress`.

A commonly confusing case is:

~~~java
Thread.currentThread().setContextClassLoader(pluginClassLoader);

// May find the provider because it uses TCCL:
ServiceLoader.load(InetAddressResolverProvider.class);

// Does not mean InetAddress will select the provider inside pluginClassLoader:
InetAddress.getByName("example.com");
~~~

The snippet above only illustrates the difference in **class loader scope**. `pluginClassLoader` is a custom class loader created by the application; this code pattern is not how you install the system resolver.

### Diagnostic Workflow

| Symptom | Where to Check |
| --- | --- |
| Provider class is in the JAR, yet system-loader enumeration is empty | Check `META-INF/services`, fully qualified class name, actual classpath, or resolved state of the named module. |
| Calling `ServiceLoader` via TCCL finds the provider, yet the system loader does not | The provider sits only inside a private class loader's scope; check packaging/JAR loading model. |
| Multiple providers visible | Remove unintended registrations; ensure configuration includes only the desired provider. |
| Provider is listed, yet no name-resolution logs appear | Verify the provider creates the resolver successfully, queries pass through the expected API, check initialization timing and cache; try a fresh JVM. |
| Fails only in a packaged application or framework | Inspect how the framework loads nested JARs, modules, and class loaders. Do not extrapolate from IDE runs. |

## 9. Self-Verification Lab

Run three independent configurations, each in a fresh JVM:

1. **Without loading the provider:** run the application with only `app.jar`. Observe the output of `InetAddress.getAllByName("localhost")`; this is the path using the built-in resolver when no provider is configured.
2. **Loading via system class loader:** add `tracing-resolver.jar` to the classpath or resolve the provider module via JPMS. List providers with `ProviderDiagnostics`, then run a test query and observe the logs.
3. **Loading only via a private class loader:** remove the provider from the system classpath/module configuration, place it in a plugin loader, and compare enumeration via TCCL against enumeration via the system class loader. Observe why seeing a service in a plugin is insufficient to replace the system resolver.

While doing this, answer these questions yourself:

- How does `ServiceLoader.load(Service.class)` differ from `ServiceLoader.load(Service.class, ClassLoader.getSystemClassLoader())`?
- Why does successfully loading the provider class with `Class.forName` still not prove `InetAddress` will use it?
- For named modules, why is merely having the artifact on the module path not necessarily enough?
- Why should a provider test start a fresh JVM?
- Why is using `configuration.builtinResolver()` safer than calling `InetAddress.getByName` back from inside a custom resolver?

## 10. Takeaways

The **discovery scope** of `InetAddressResolverProvider` is bound to `ServiceLoader` via the **system class loader**. The **usage scope** of the selected resolver is JVM-wide. Those two facts explain most cases where a provider works when loaded directly yet is not used by `InetAddress` inside plugins, frameworks, or separate module layers.

For reliable deployment: declare the provider using the service mechanism matching classpath or named module; ensure startup configuration lets the system class loader find the provider; keep only the single intended provider; and verify in a fresh JVM covering both discovery and actual queries.
