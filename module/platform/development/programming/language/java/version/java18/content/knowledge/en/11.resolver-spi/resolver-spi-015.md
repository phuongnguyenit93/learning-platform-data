# When the JVM-Wide Resolver Is Installed: After VM Initialization and Upon the First Lookup

## Objectives

After this lesson, you will be able to:

- Distinguish **VM initialization completed**, **the first address lookup requiring a resolver**, and **subsequent lookups**.
- Explain when Java selects an `InetAddressResolver` from the SPI and why that selection is **JVM-wide**.
- Register an `InetAddressResolverProvider` from process startup, observe when `get(...)` is called, and avoid recursive initialization.
- Analyze commonly confused scenarios: lookups during startup, IP literals, address caching, multiple providers, and configuration changes while an application is running.

**Scope:** Since Java 18, JEP 418 provides the Internet-Address Resolution SPI with `java.net.spi.InetAddressResolverProvider` and `java.net.spi.InetAddressResolver`. This remains the current mechanism on newer JDKs that support this SPI. This lesson focuses on `java.net.InetAddress`'s resolver selection timing, without conflating this SPI with every OS DNS mechanism or external library.

## 1. Three Moments to Distinguish

An `InetAddressResolverProvider` is a service provider; its `get(Configuration)` method creates or returns an `InetAddressResolver` that actually handles lookup requests. Java only needs to select a resolver once for a JVM during the normal initialization flow.

| Moment | Key Behavior | Consequence |
| --- | --- | --- |
| **While the VM is still initializing** | Lookups needed for the bootstrap process may use the JDK's built-in resolver. | You cannot infer that a custom provider was already discovered just because a networking operation ran very early. |
| **After VM initialization, before the first lookup needing a resolver** | JVM-wide SPI selection has not necessarily run yet; the provider must be ready for Java to discover when needed. | Service/provider configuration must be present in the launch environment. |
| **First lookup after VM initialization that needs a resolver** | `InetAddress` initializes the JVM's resolver: locates a provider via the service mechanism, obtains the resolver via `get(...)`, or uses the built-in resolver if no suitable provider exists. | The resolver is selected and used for subsequent resolutions in the JVM. |
| **Subsequent lookups** | `InetAddress` continues using the established resolver selection, depending on whether a lookup reaches the resolver or is handled directly by cache/literal addresses. | There is no public mechanism to swap the JVM-wide provider merely by editing a service file at runtime. |

The core point is **a lookup must actually pass through the resolver**. Calling an API named "getByName" does not guarantee a DNS query or custom resolver lookup method ran: numeric IP addresses can be parsed directly, and cached names may not need to call the resolver again.

### Timeline

~~~text
JVM startup
    |
    |  May need lookups while VM is bootstrapping
    |  -> built-in resolver serves startup needs
    v
VM initialization completes
    |
    |  Provider configured on classpath/module path
    |  but not necessarily instantiated yet
    v
First lookup needing a resolver after VM initialization
    |
    +--> Search for InetAddressResolverProvider
    |       |
    |       +--> Provider exists: call provider.get(configuration)
    |       |                      -> obtain custom resolver
    |       |
    |       +--> No provider: use built-in resolver
    v
Selected resolver for the JVM
    |
    +--> Subsequent InetAddress requests use the same selection
         (cache/literals may reduce the number of resolver calls)
~~~

**Real-world example:** an application configures DNS settings inside `main`, yet a library already called `InetAddress.getByName(...)` earlier. Once a provider has been selected, modifying a config file or adding a service-providing JAR in the same process does not make `InetAddress` re-select. Therefore, provider setup must be part of the **launch configuration**, and verification tests must run in a **fresh JVM**.

## 2. What Does "JVM-Wide" Mean?

`InetAddressResolverProvider` is not selected per `InetAddress` object, per business class, or per request. The selected resolver belongs to `InetAddress`'s address lookup mechanism within the Java process.

Practical consequences:

1. Multiple threads calling `InetAddress.getByName` or `InetAddress.getAllByName` in the same JVM are all affected by the selected resolver. The resolver implementation must handle concurrent access appropriately.
2. Creating new `InetAddress` instances, creating new application class loaders, or calling `ServiceLoader.reload()` on a separate `ServiceLoader` instance **does not** change the resolver `InetAddress` uses.
3. If multiple providers exist, do not rely on unguaranteed discovery order to decide which provider wins. Configure one explicit provider for the process.
4. This scope applies to the address resolution path through the `InetAddress` API. A library with its own DNS client or resolver does not necessarily go through this SPI.

In many applications, `main` starts after VM initialization has completed. However, frameworks, class loaders, static initializers, or libraries may trigger lookups before your intended business code executes. Thus, never rely on the assumption "the first call in my function is the first in the JVM".

## 3. Registering the Provider Before Lookup

There are two standard registration methods in the Java ecosystem: via a service descriptor on the classpath or a service declaration in a named module. Choose the one matching your application packaging.

### Method A: Classpath and `META-INF/services`

In the JAR containing the provider, create the resource:

~~~text
META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

The content is the fully qualified provider class name, for example:

~~~text
demo.resolver.LoggingResolverProvider
~~~

This JAR must appear on the appropriate classpath **at JVM startup**. Placing a similarly named file in an arbitrary folder does not automatically register the service; it must sit at the right resource path in inputs visible to Java's service loading mechanism.

### Method B: Named Module

A module containing the provider can declare:

~~~java
module demo.resolver {
    provides java.net.spi.InetAddressResolverProvider
        with demo.resolver.LoggingResolverProvider;
}
~~~

The module containing the provider must be resolved when running the application. For a module acting solely as a service provider and not directly referenced by the main module, ensure the launch configuration includes that module in the resolved module set, such as using `--add-modules` when appropriate.

**Note:** This is **service provider** registration, not a direct call to replace the `InetAddress` resolver. Executing `new LoggingResolverProvider()` in application code does not install the resolver for the JVM.

## 4. Example Observing Installation Timing

The provider below simply logs when asked to supply a resolver, then returns the JDK's built-in resolver. This lets us verify the SPI lifecycle while keeping normal address resolution.

~~~java
package demo.resolver;

import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolverProvider;

public final class LoggingResolverProvider
        extends InetAddressResolverProvider {

    @Override
    public String name() {
        return "logging-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        System.out.println("[SPI] get(): selecting resolver for JVM");
        return configuration.builtinResolver();
    }
}
~~~

Assuming the provider is registered as above, use a test program:

~~~java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;

public final class Main {
    public static void main(String[] args) {
        System.out.println("[main] before lookup A");
        lookup("example.com");

        System.out.println("[main] before lookup B");
        lookup("openjdk.org");
    }

    private static void lookup(String host) {
        try {
            InetAddress.getByName(host);
        } catch (UnknownHostException e) {
            System.out.println("[main] failed to resolve " + host);
        }
    }
}
~~~

Compile and package the classes along with the `META-INF/services` resource into a JAR. Run the program in a **fresh JVM** with a JDK supporting the SPI, e.g.:

~~~sh
java --class-path demo.jar demo.resolver.Main
~~~

When no other lookup has triggered resolver selection earlier, output may look like:

~~~text
[main] before lookup A
[SPI] get(): selecting resolver for JVM
[main] before lookup B
~~~

The `get()` log appears once upon successful resolver initialization, not repeatedly on every `getByName` call. Whether the two domain names resolve or fail depends on the network environment; testing **provider selection timing** only requires observing the log. In environments with early lookups, the SPI log line may precede the first line of `main`. That is valid output and must be analyzed alongside startup code and application configuration.

If you do **not** see the SPI log, check in order: service descriptor at the right path and class name, provider class on the classpath or module path, provider module resolved, and whether another provider is being discovered first. Also re-run in a fresh process so prior selections do not interfere.

## 5. Why Avoid Lookups While Creating the Provider?

A common design mistake is initializing the provider by calling the very `InetAddress` APIs that need the resolver:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    // DO NOT DO THIS: can re-trigger the resolver initialization flow.
    try {
        InetAddress.getByName("example.com");
    } catch (java.net.UnknownHostException ignored) {
        // DNS failure does not eliminate the risk of recursive initialization.
    }
    return configuration.builtinResolver();
}
~~~

The core issue is **circular dependency**: while `InetAddress` is initializing the resolver, `get(...)` asks `InetAddress` to resolve a name. Depending on execution paths and implementation versions, this can cause initialization to fail or behave unpredictably. Catching `UnknownHostException` does not eliminate the circular dependency. Likewise, avoid calling address lookups inside the provider's static initializer or constructor.

If you want to extend the built-in resolver, obtain the original object via:

~~~java
InetAddressResolver builtin = configuration.builtinResolver();
~~~

Then build an `InetAddressResolver` whose lookup methods forward to `builtin` and add the necessary logic. Calling `InetAddress.getByName` from inside a custom resolver's name-resolution method can loop back into that same resolver and cause recursion. Delegate directly through the built-in resolver's `InetAddressResolver` API.

Additionally, avoid performing slow work, DNS-dependent network access, or complex configuration loading inside `get(...)`. This initialization path may run on the very first thread needing a lookup; if it takes long or fails, the impact ripples across all components using `InetAddress`.

## 6. Scenarios to Analyze

| Scenario | Conclusion to Draw |
| --- | --- |
| A lookup request occurs while the VM is still initializing | The built-in resolver may serve the bootstrap phase; do not treat this event as proof the provider was installed. |
| Application calls `InetAddress.getByName("127.0.0.1")` first | Literal addresses may be parsed directly; not a reliable test of when the SPI activates. |
| Repeatedly calling the same domain no longer prints resolver logs | Cache may be returning results. That does not mean the JVM-wide resolver was swapped or disabled. |
| A lookup occurred after VM initialization, and then the provider JAR was copied into the folder | Java does not automatically reload and replace the selected resolver. Launch a new process with the proper service config. |
| Two providers are registered together | Avoid depending on runtime provider order; eliminate ambiguity in configuration. |
| Provider returns a custom-written resolver | Must handle both name-to-address and address-to-name per the `InetAddressResolver` contract, while honoring IPv4/IPv6 policies and concurrency. |
| `InetAddress.getByName` gives unexpected results | Distinguish DNS/network failures, service discovery errors, caching, and bugs in the custom resolver. Do not blame every resolution failure on SPI installation timing. |

### Minimal Verification Procedure

1. Package the provider and declare the service properly on a current JDK (JDK 18 or later).
2. Add logging in the provider's constructor and `get(...)`, as well as before application sections calling `InetAddress`.
3. Launch a **fresh Java process**, using a real hostname when testing the resolution path. Do not use an IP literal as the primary test.
4. Observe when `get(...)` logs and correlate it with the **entire JVM's** first lookup activity, including startup libraries. Avoid drawing conclusions based solely on call order in one application function.
5. Perform multiple lookups in the same JVM, then launch a fresh JVM after changing provider configuration. Observe that selection re-runs only when the new JVM initializes its resolver path.

## 7. Self-Assessment Questions

**Question 1.** A library looked up a hostname during application startup, and only later did `main` call a function configuring the service provider. Can you guarantee `InetAddress` will pick that provider?

**Answer:** No. The SPI is discovered by the JVM's resolver initialization mechanism when needed; once selection has occurred, there is no public reconfiguration call to replace it. Include the provider in the launch configuration from the beginning.

**Question 2.** Why does `get(...)` log only once, even across a hundred network requests?

**Answer:** `get(...)` supplies the resolver when Java initializes the JVM-wide choice, not an API called per hostname. Subsequent requests either call the already-selected resolver or retrieve results from cache.

**Question 3.** Why avoid calling `InetAddress.getByName` inside `get(Configuration)`?

**Answer:** It can demand the resolver while the resolver itself is being initialized, creating a circular dependency. To retain default lookup behavior, use `configuration.builtinResolver()` to delegate.

## Takeaways

- **VM initialization finished** and **first lookup needing a resolver** are two distinct milestones.
- During bootstrap, Java may need the built-in resolver. After VM initialization, SPI resolver selection runs when the resolution mechanism actually needs it.
- **One resolver selection serves JVM-wide scope**; register the provider properly before launch and use a fresh JVM to test different configurations.
- Observe `provider.get(...)` logs alongside lookup results, while always accounting for caching, IP literals, early initialization, and DNS availability.

**References:** JEP 418 — Internet-Address Resolution SPI (`https://openjdk.org/jeps/418`); Java API `java.net.spi.InetAddressResolverProvider`, `java.net.spi.InetAddressResolver`, and `java.net.InetAddress` for your target JDK version.
