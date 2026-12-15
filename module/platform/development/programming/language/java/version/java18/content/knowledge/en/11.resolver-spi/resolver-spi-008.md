# Implementing a Provider with No-Argument Constructor, get(Configuration), and name()

> **Scope:** **Resolver SPI** chapter of Java 18 (JEP 418). This lesson guides you through implementing `java.net.spi.InetAddressResolverProvider` on modern JDKs, focusing on the no-argument constructor, `get(Configuration)`, `name()`, and how to register the provider for JDK discovery. These APIs remain supported; examples use JPMS and `ServiceLoader` without relying on internal classes or legacy mechanisms.

## 1. The Provider Is the Entry Point for the JDK to Obtain a Custom Resolver

JEP 418 introduces the Internet-Address Resolution SPI to change how `InetAddress` resolves hostnames and IP addresses. The SPI has two roles:

- **Provider** (`InetAddressResolverProvider`): discovered by the JDK as a service provider and creates the resolver.
- **Resolver** (`InetAddressResolver`): performs forward lookups and reverse lookups.

High-level flow:

~~~text
Application calls InetAddress.getByName(host)
                 │
                 ▼
       InetAddress resolution mechanism
                 │
                 ▼
       Discover provider via ServiceLoader
                 │
                 ▼
       Instantiate provider via no-argument constructor
                 │
                 ▼
       provider.get(Configuration)
                 │
                 ▼
       Returned InetAddressResolver
                 │
                 ▼
       lookupByName(...) / lookupByAddress(...)
~~~

The provider does not directly handle each query via `get(...)`. `get(Configuration)` is the resolver creation point; subsequent lookups are invoked on the resolver returned by the provider.

If no suitable provider exists, the JDK uses the built-in resolver. When a custom provider exists, provider selection belongs to `InetAddress`'s resolver initialization mechanism; ordinary applications continue calling familiar APIs such as `InetAddress.getByName(...)`.

## 2. The Three Required Parts of a Provider

A concrete provider extends `InetAddressResolverProvider` and implements two abstract methods:

~~~java
public abstract class InetAddressResolverProvider {
    public InetAddressResolverProvider() {
        // No-argument constructor.
    }

    public abstract InetAddressResolver get(Configuration configuration);

    public abstract String name();
}
~~~

The snippet above only illustrates the API signatures. In an application, you create a subclass:

~~~java
public final class DemoResolverProvider
        extends InetAddressResolverProvider {

    public DemoResolverProvider() {
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        // Create and return the resolver.
    }

    @Override
    public String name() {
        return "demo-resolver";
    }
}
~~~

| Component | Contract and Responsibility |
|---|---|
| No-argument constructor | Allows the service loading mechanism to instantiate the provider. |
| `get(Configuration)` | Receives configuration provided by the JDK and returns an `InetAddressResolver`. |
| `name()` | Returns the provider name to aid diagnostics. This name is not a selection ordering or fallback mechanism. |

The provider should be lightweight and require no custom constructor parameters. Dependencies needed by the resolver can be read from appropriate application configuration or initialized inside `get(...)`; do not assume `ServiceLoader` performs dependency injection automatically.

## 3. No-Argument Constructor and Service Loading Rules

`ServiceLoader` needs a standard way to instantiate a provider without knowing application-specific constructor signatures. For `InetAddressResolverProvider`, provide a public no-argument constructor:

~~~java
public final class DemoResolverProvider
        extends InetAddressResolverProvider {

    public DemoResolverProvider() {
        // May be empty.
    }

    // get(...) and name() are implemented below.
}
~~~

A few notes:

- The constructor must be accessible to the service loading mechanism and take no arguments.
- Do not place network initialization, DNS queries, or waits for external services in the constructor.
- Do not rely on provider instantiation order to coordinate multiple resolvers.
- Do not call `InetAddress.getByName(...)` inside the constructor; doing so can trigger resolution while the provider is still being initialized.
- The provider should hold minimal state. If shared state exists, ensure thread safety when the resolver is used by multiple threads.

Lacking an appropriate no-argument constructor is a provider configuration error; the JDK cannot instantiate the implementation per the service loading contract.

## 4. get(Configuration): Creating the Resolver and Receiving Platform Configuration

`get(Configuration)` is the provider's primary method:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    // Use configuration to obtain the built-in resolver or local host info.
    // Return an InetAddressResolver.
}
~~~

The `configuration` argument is a nested interface inside `InetAddressResolverProvider`, passed in by the JDK. Two useful methods:

| Method | Purpose |
|---|---|
| `configuration.builtinResolver()` | Obtains the JDK's built-in resolver to delegate hostnames/addresses not managed by the custom provider. |
| `configuration.lookupLocalHostName()` | Retrieves the local machine's hostname from system configuration; useful when the resolver needs to recognize the local name. |

### Using builtinResolver as Fallback

If a custom resolver only manages certain internal hostnames, retain the built-in resolver and call it directly when a hostname is outside the managed scope:

~~~java
InetAddressResolver builtin = configuration.builtinResolver();

// Inside the resolver:
if (isManagedHost(host)) {
    return lookupManagedHost(host, policy);
}
return builtin.lookupByName(host, policy);
~~~

This is delegation per the SPI contract. Do not use `InetAddress.getAllByName(host)` from inside `lookupByName(...)` as a fallback. That call can route back into the active custom resolver and cause recursion.

Similarly, in `lookupByAddress(...)`, call `builtin.lookupByAddress(addr)` to delegate reverse lookups. Do not call `InetAddress.getByAddress(addr).getCanonicalHostName()` as a fallback; `getCanonicalHostName()` can re-trigger JVM-wide reverse lookup.

### Using lookupLocalHostName When Needed

`configuration.lookupLocalHostName()` returns the local hostname from system configuration. A provider can use this information if its resolution policy needs special handling for the local hostname. Not every provider needs to call this method; do not assume the value is an IP address or use it as a substitute for security identity checks.

## 5. name(): Identifier for Diagnostics

The provider must implement:

~~~java
@Override
public String name() {
    return "demo-resolver";
}
~~~

The provider name serves diagnostic purposes, helping operators identify which implementation is in use when analyzing configurations and logs. Choose a name that is:

- Stable across restarts.
- Short, describing the resolver's source or purpose.
- Free of passwords, tokens, sensitive internal hostnames, or secrets.
- Independent of provider discovery order.

Do not treat `name()` as a routing key. The JDK does not use this name to decide which hostnames a provider handles, nor does it use it to prioritize among multiple providers. Provider selection rules belong to service loading.

## 6. Complete Example: Provider Handling One Hostname and Delegating the Rest

The following example maps `service.lab.invalid` to IPv4 `203.0.113.9`, an address in the range reserved for documentation. Other hostnames are forwarded to the built-in resolver. The example demonstrates both forward and reverse lookups, and enforces the IPv4 policy.

Module structure:

~~~text
src/
├── demo.resolver/
│   ├── module-info.java
│   └── demo/resolver/DemoResolverProvider.java
└── Demo.java
~~~

### 6.1. Registering the Provider in module-info.java

File `src/demo.resolver/module-info.java`:

~~~java
module demo.resolver {
    provides java.net.spi.InetAddressResolverProvider
            with demo.resolver.DemoResolverProvider;
}
~~~

`provides ... with ...` declares that the `demo.resolver` module provides an implementation for the `InetAddressResolverProvider` service. The package containing the provider does not need to be `exports`-ed solely for service loading to discover the provider.

### 6.2. Implementing the Provider

File `src/demo.resolver/demo/resolver/DemoResolverProvider.java`:

~~~java
package demo.resolver;

import java.net.InetAddress;
import java.net.UnknownHostException;
import java.net.spi.InetAddressResolver;
import java.net.spi.InetAddressResolver.LookupPolicy;
import java.net.spi.InetAddressResolverProvider;
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Stream;

public final class DemoResolverProvider
        extends InetAddressResolverProvider {

    private static final String DEMO_HOST = "service.lab.invalid";
    private static final byte[] DEMO_IP = {
            (byte) 203, 0, 113, 9
    };

    // ServiceLoader requires a public no-argument constructor.
    public DemoResolverProvider() {
    }

    @Override
    public String name() {
        return "demo-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        Objects.requireNonNull(configuration, "configuration");

        // Keep the built-in resolver to handle queries outside the demo scope.
        InetAddressResolver builtin = configuration.builtinResolver();

        // Return the implementation that performs lookups.
        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {
                Objects.requireNonNull(host, "host");
                Objects.requireNonNull(policy, "policy");

                if (!DEMO_HOST.equalsIgnoreCase(host)) {
                    return builtin.lookupByName(host, policy);
                }

                int flags = policy.characteristics();
                if ((flags & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(
                            host + " has no IPv4 address for this policy");
                }

                // Create InetAddress from bytes without performing DNS lookup.
                return Stream.of(
                        InetAddress.getByAddress(host, DEMO_IP));
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                Objects.requireNonNull(addr, "addr");

                if (addr.length != 4 && addr.length != 16) {
                    throw new IllegalArgumentException(
                            "IP address must contain 4 or 16 bytes");
                }

                if (Arrays.equals(addr, DEMO_IP)) {
                    return DEMO_HOST;
                }

                return builtin.lookupByAddress(addr);
            }
        };
    }
}
~~~

Points to note:

- The no-argument constructor allows the service loader to instantiate the provider.
- `get(Configuration)` retrieves the built-in resolver before creating the custom resolver.
- Hostnames within the demo scope are handled locally.
- Other hostnames are delegated to `builtinResolver`.
- `lookupByAddress` returns the demo name for the managed IP and delegates other IPs.
- Wrong-length arrays and null arguments are handled per the API contract.
- No reverse calls to `InetAddress.getByName(...)` or `getCanonicalHostName()` for fallback.

### 6.3. Application Using InetAddress Normally

File `src/Demo.java`:

~~~java
import java.net.InetAddress;

public class Demo {
    public static void main(String[] args) throws Exception {
        InetAddress service =
                InetAddress.getByName("service.lab.invalid");

        System.out.println("Forward: " + service.getHostAddress());

        byte[] rawIp = {(byte) 203, 0, 113, 9};
        InetAddress ip = InetAddress.getByAddress(rawIp);

        System.out.println("Reverse: " + ip.getCanonicalHostName());
    }
}
~~~

The application does not need to construct the provider itself or invoke `ServiceLoader` directly. When the service is registered and the provider module is resolved at runtime, `InetAddress` uses the resolver supplied by the provider.

### 6.4. Compiling and Running with JPMS

PowerShell example, run from the directory containing `src`:

~~~powershell
New-Item -ItemType Directory -Force -Path mods/demo.resolver, out | Out-Null
javac -d mods/demo.resolver src/demo.resolver/module-info.java src/demo.resolver/demo/resolver/DemoResolverProvider.java
javac -d out src/Demo.java
java --module-path mods --add-modules demo.resolver -cp out Demo
~~~

Expected output when the provider is loaded:

~~~text
Forward: 203.0.113.9
Reverse: service.lab.invalid
~~~

`--add-modules demo.resolver` brings the provider module into the module graph when the application runs on the classpath. If the provider module is not resolved or lacks the `provides` declaration, the JDK does not discover the provider under this configuration; the example's `.invalid` hostname will not be mapped.

## 7. Registering a Provider on the Classpath

If the application does not use a JPMS module descriptor, you can register the service via a configuration file:

~~~text
META-INF/services/java.net.spi.InetAddressResolverProvider
~~~

The file content is the fully qualified class name, one provider per line:

~~~text
demo.resolver.DemoResolverProvider
~~~

Place this file on the runtime classpath, typically packaged as:

~~~text
META-INF/
└── services/
    └── java.net.spi.InetAddressResolverProvider
~~~

Conditions to maintain:

- The provider class is present on the classpath used for service discovery.
- The service implementation class has a public no-argument constructor per the classpath `ServiceLoader` mechanism.
- The service file content must match the exact package and class name, case-sensitively.
- Do not allow duplicate or unintended providers to appear on the classpath simultaneously.

Choose the registration method suited to your application packaging. For named modules, use `provides ... with ...`; for classpath, use `META-INF/services/...`. Avoid accidentally placing multiple providers on the runtime if provider selection rules are not clearly controlled.

## 8. Multiple Providers, Lifecycle, and Thread Safety

`InetAddress` uses a JVM-wide resolver. Providers are discovered via service loading; if multiple providers exist, the first provider discovered in `ServiceLoader` order is chosen. Do not rely on this unguaranteed order to design fallback between providers.

If multiple data sources need to be handled, create **one provider** and combine the multiple sources inside the resolver it returns. For example: look up internal hostnames first, then delegate to the built-in resolver. This ensures priority rules are defined within the implementation itself.

A resolver can be called concurrently by multiple threads in the JVM. Therefore:

- Prefer stateless resolvers or immutable data.
- If using a cache or mutable data structures, synchronize properly or use thread-safe structures.
- Do not retain a consumed `Stream` to reuse across subsequent queries.
- Do not perform long-blocking network work inside the constructor or during provider creation.
- Keep fallback direct via `builtinResolver()` to avoid recursion.

Changing the classpath/module path after the resolver has been initialized will not swap the active provider. When testing changes to service registration or caching, launch a fresh JVM process so results are not affected by previously initialized state.

## 9. Common Mistakes

| Mistake | Consequence | Correct Approach |
|---|---|---|
| Missing a public no-argument constructor | `ServiceLoader` cannot instantiate the provider under classpath configuration. | Provide a no-argument constructor. |
| Placing network logic in the constructor | Increases risk of initialization errors and resolution loops. | Keep the constructor lightweight; create the resolver in `get`. |
| Returning `null` from `get(Configuration)` | The JDK has no valid resolver to use. | Return an `InetAddressResolver` implementation. |
| Omitting `builtinResolver()` when fallback is needed | Hostnames outside custom scope may fail to resolve. | Delegate directly to the built-in resolver. |
| Calling `InetAddress.getByName()` inside the resolver for fallback | Can call back into the resolver itself, causing recursion. | Use `builtinResolver().lookupByName(...)`. |
| Treating `name()` as priority order | The provider name does not control service selection. | Register a single provider and coordinate sources internally. |
| Module declares `provides` yet is not resolved at runtime | Service provider is not discovered in the module graph. | Add the module to the module path and resolve it. |
| Wrong class name in service file | Classpath service loader cannot load the provider. | Use the exact fully qualified class name. |
| Using non-thread-safe mutable state | Concurrent lookups can cause race conditions. | Use immutable data or proper synchronization. |

## 10. Provider Verification Checklist

| Item | What to Verify |
|---|---|
| Constructor | Public, no-argument, and performs no network work. |
| Inheritance | Provider class extends `InetAddressResolverProvider`. |
| `get(Configuration)` | Returns a valid `InetAddressResolver`. |
| `Configuration` | Obtains `builtinResolver()` for fallback when needed. |
| `name()` | Returns a stable name useful for diagnostics. |
| JPMS | Has `provides ... with ...` and the module is resolved. |
| Classpath | Has service descriptor at the right path with the right class name. |
| Forward lookup | Custom hostnames are mapped; out-of-scope hostnames fall back. |
| Reverse lookup | Custom IPs are mapped; out-of-scope IPs fall back. |
| Errors | Nulls, invalid IP lengths, and not-found cases throw the right exceptions. |
| Runtime | Test in a fresh JVM when changing providers. |

## 11. Self-Assessment Questions

1. Why does a provider need a no-argument constructor?
2. How does `get(Configuration)` differ from `lookupByName(...)`?
3. When should you use `configuration.builtinResolver()`?
4. What kind of information does `lookupLocalHostName()` provide?
5. Does `name()` control provider ordering or selection?
6. Why can calling `InetAddress.getAllByName(...)` from inside a resolver as a fallback cause recursion?
7. How do a module descriptor and a classpath service descriptor differ?
8. Why should you use a single provider coordinating multiple sources rather than relying on the order of multiple providers?

**Takeaway:** The provider is the service-loading entry point; the no-argument constructor lets the JDK instantiate the provider; `get(Configuration)` creates the resolver and supplies a safe fallback path via `builtinResolver()`; `name()` aids diagnostics. Register the provider via JPMS `provides ... with ...` or classpath `META-INF/services/java.net.spi.InetAddressResolverProvider`, and let the application continue using `InetAddress`.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolverProvider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 26: `InetAddressResolverProvider.Configuration`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html).
- [Java SE 26: `InetAddressResolver`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 26: `ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html).
