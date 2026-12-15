# Keeping the Constructor and get(Configuration) Simple to Avoid Class Loading Cycles or Deadlocks

> **Scope:** **Resolver SPI** chapter of Java 18 (JEP 418). This lesson focuses on the initialization lifecycle of `InetAddressResolverProvider` and the JVM-wide resolver on modern JDKs. The Javadoc recommends keeping provider initialization simple to reduce the risk of deadlocks and class loading cycles. The content explains why constructors, static initializers, and `get(Configuration)` must be lightweight, which calls can re-enter the resolution mechanism, how to use `Configuration` appropriately, and a provider example with safe fallback.

## 1. Why Is Provider Initialization a Sensitive Moment?

The Resolver SPI allows applications to change how `InetAddress` resolves hostnames and IP addresses. The JDK does not create a new provider for every `InetAddress.getByName` call. Each JVM process maintains a single shared resolver JVM-wide.

According to the `InetAddressResolverProvider` Javadoc:

1. After JVM startup completes, the first time an `InetAddress` method needs a lookup, it triggers installation of the JVM-wide resolver.
2. The JDK uses `ServiceLoader` with the system class loader to locate `InetAddressResolverProvider`.
3. The first provider found in implementation-defined order is instantiated and has `get(Configuration)` invoked.
4. The resolver returned by `get` is installed as the JVM-wide resolver.
5. If no provider is found, the JDK uses the built-in resolver.

Lifecycle diagram:

~~~text
JVM startup completes
          │
          ▼
First time InetAddress needs name resolution
          │
          ▼
ServiceLoader locates InetAddressResolverProvider
          │
          ▼
Load class + initialize provider
          │
          ▼
Invoke no-argument constructor
          │
          ▼
Invoke provider.get(Configuration)
          │
          ▼
Install JVM-wide resolver
          │
          ▼
Subsequent lookups use that resolver
~~~

During this phase, the JDK is setting up the very mechanism that networking APIs may need to use. If the constructor, static initializer, or `get` calls APIs requiring name resolution, initializes other classes with network dependencies, or waits on a thread holding a related lock, the system can encounter initialization cycles, re-entrancy, or deadlocks.

The `InetAddressResolverProvider` constructor Javadoc explicitly recommends keeping service implementation initialization as simple as possible to avoid the risk of deadlocks or class loading cycles. This is an intentional API design guideline, not an optional performance micro-optimization.

## 2. No-Argument Constructor: Do Only Minimal Work

A concrete provider subclasses `InetAddressResolverProvider` and has a no-argument constructor for service loading to instantiate:

~~~java
public final class LightweightResolverProvider
        extends InetAddressResolverProvider {

    public LightweightResolverProvider() {
        // Intentionally empty.
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        // Only construct a simple resolver.
    }

    @Override
    public String name() {
        return "lightweight-resolver";
    }
}
~~~

The constructor should:

- Not open sockets, connect to databases, make HTTP calls, or query remote services.
- Not call `InetAddress.getByName`, `InetAddress.getAllByName`, `InetAddress.getLocalHost`, or other APIs that may trigger name resolution.
- Not invoke `ServiceLoader` itself to search for other providers in the same SPI.
- Not spawn threads, wait on a `Future`, wait on a latch, or wait for external resources.
- Not initialize a dependency injection container or heavy library with complex static initializers.
- Not hold application locks while invoking external code that might load classes or resolve names.

Let the constructor create a lightweight provider instance and return immediately. If configuration is needed, read or prepare it at an appropriate stage after the resolver is installed, with clear timeouts and error handling.

## 3. Static Initializers Are Also Part of Initialization

Keeping the constructor empty is not enough if the provider class has heavy static initializers. The JVM must initialize the class before instantiating it; static fields and static blocks can trigger loading other classes.

Example to avoid:

~~~java
public final class RiskyProvider
        extends InetAddressResolverProvider {

    // Avoid: class initialization can trigger a network lookup.
    private static final InetAddress LOCAL =
            InetAddress.getLocalHost();

    // Avoid: creating a client may initialize many dependencies and open connections.
    private static final DirectoryClient CLIENT =
            DirectoryClient.connectFromEnvironment();

    public RiskyProvider() {
    }

    // ...
}
~~~

Initialization forms requiring careful scrutiny:

| Initialization Form | Risk |
|---|---|
| Calling name-resolution APIs in a static field initializer | Can re-enter resolver installation. |
| Loading large frameworks or dependencies in a static block | Can create indirect class-loading cycles. |
| Initializing network clients at static level | Can block waiting for DNS, sockets, or external services. |
| Fetching a singleton from an application-wide container | Container may initialize network-dependent or lock-holding beans. |
| Waiting for another thread to finish static initialization | Can cause lock inversion or deadlock. |

Immutable constants, provider name strings, and small side-effect-free data are generally fine. However, do not call a helper method inside a static initializer unless you know it does not initialize libraries, query hostnames, or load other services.

## 4. get(Configuration): Create the Resolver, Do Not Boot the Whole Application

The Javadoc states that `get(Configuration)` is called by `InetAddress` when installing the JVM-wide resolver. Any error or exception thrown from this method is treated as a resolver initialization failure and propagated back to the caller that triggered the lookup.

Therefore, `get` should do minimal work:

1. Accept the JDK-supplied configuration.
2. Retrieve the built-in resolver if fallback is needed.
3. Read any directly needed configuration info.
4. Create the resolver object with simple initial state.
5. Return the resolver immediately.

Clean pattern:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    InetAddressResolver builtin = configuration.builtinResolver();
    String localName = configuration.lookupLocalHostName();

    return new CustomResolver(builtin, localName);
}
~~~

Only call `lookupLocalHostName()` if the resolver genuinely needs the local hostname. If not needed, omit that line to keep installation even simpler.

Things to avoid inside `get`:

- Calling `InetAddress.getByName` or `getAllByName` to test hostnames.
- Calling `InetAddress.getLocalHost` to look up the machine name.
- Calling `getCanonicalHostName` to test reverse lookups.
- Calling `ServiceLoader.load(InetAddressResolverProvider.class)` to find other providers.
- Synchronously initializing connection pools, HTTP clients, or database pools.
- Waiting on an async task via `Future.get()` or waiting on another component's lock.
- Reading a remote configuration store without a timeout.

`Configuration` already exposes the provider-specific entry points. Use `builtinResolver()` for default lookup delegation and `lookupLocalHostName()` when the local machine name is needed; do not fetch those again by looping through `InetAddress`.

## 5. Calls Likely to Re-enter the Resolver Mechanism

Not every method on `InetAddress` performs a DNS lookup. Distinguish methods that can trigger name resolution from factories that merely build objects from known bytes.

| API | Can Trigger Lookup? | Notes When Called in Constructor or get |
|---|---|---|
| `InetAddress.getByName(host)` | Yes, if the host requires resolution. | Avoid calling. |
| `InetAddress.getAllByName(host)` | Yes. | Avoid calling. |
| `InetAddress.getLocalHost()` | May need to resolve the local hostname. | Avoid calling; use Configuration if only the local name is needed. |
| `InetAddress.getByAddress(bytes)` | Does not perform DNS lookup; creates an address from raw bytes. | Not a fallback resolver; still avoid unnecessary initialization during provider creation. |
| `InetAddress.getCanonicalHostName()` | May perform reverse lookup if canonical name is not yet set. | Avoid calling during provider installation. |
| `Configuration.builtinResolver()` | Not a hostname resolution call; returns the built-in resolver. | Use to keep a fallback reference. |
| `Configuration.lookupLocalHostName()` | Reads local hostname from platform configuration. | Use when the local name is genuinely needed. |

A common mistake is calling `InetAddress.getAllByName(host)` inside `get` intending to "check DNS before creating the resolver". Yet that call itself can be the event that triggers the resolver installation `get` is currently executing. Depending on implementation and initialization state, it can cause re-entrancy or unsafe lock interactions.

Similarly, calling `InetAddress.getLocalHost()` in the constructor just to obtain the local hostname is unnecessary: `Configuration.lookupLocalHostName()` already provides that information.

## 6. Why Can Class Loading Cycles or Deadlocks Occur?

### 6.1. Class Loading Cycles

Suppose a provider needs to initialize a configuration library. That library has a static initializer that calls a network API to determine the hostname. The network API needs a resolver, so the JDK returns to the provider while the provider or its dependency has not finished initializing.

~~~text
Load Provider
    │
    ▼
Provider static initializer
    │
    ▼
Load configuration library
    │
    ▼
Library static initializer calls InetAddress
    │
    ▼
InetAddress needs to install resolver
    │
    └──────────────▶ Provider currently being loaded
                         │
                         └── Initialization cycle
~~~

The JVM synchronizes class initialization, yet that does not make every dependency cycle safe. When classes span multiple threads or depend mutually through static initialization, waiting can result in a state unable to make progress.

### 6.2. Lock Inversion and Deadlock

For example, thread A holds an application lock and triggers the provider; during initialization, the provider calls a library that needs lock B. Meanwhile, thread B holds lock B and calls an API needing the resolver or lock A. The two threads wait on each other.

~~~text
Thread A                         Thread B
--------                         --------
Holds lock A                     Holds lock B
Initializes provider             Calls network API
Waits for lock B                 Waits for resolver/lock A
       │                               │
       └────── waiting on each other ──┘
                   DEADLOCK
~~~

This is an illustrative scenario diagram, not a description of fixed internal locks across every JDK. The takeaway is that the provider initializes on a sensitive `InetAddress` path; holding application locks, waiting on threads, or invoking libraries with network dependencies can form wait cycles.

Do not rely on a specific JDK implementation detail assuming all re-entrant calls will be handled safely. Follow the API's guidance: keep service provider initialization simple.

## 7. Good Example: Lightweight Provider with Resolver Doing Lookups After Installation

The example below manages only the hostname `service.lab.invalid` with documentation address `203.0.113.9`. The constructor is empty; `get` simply retrieves the built-in resolver and constructs a new resolver. Lookups happen inside the resolver's methods after the resolver has been returned and installed.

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

public final class LightweightResolverProvider
        extends InetAddressResolverProvider {

    private static final String MANAGED_HOST = "service.lab.invalid";
    private static final byte[] MANAGED_IPV4 = {
            (byte) 203, 0, 113, 9
    };

    // No networking, no InetAddress calls, no waiting on dependencies.
    public LightweightResolverProvider() {
    }

    @Override
    public String name() {
        return "lightweight-lab-resolver";
    }

    @Override
    public InetAddressResolver get(Configuration configuration) {
        // Only capture the JDK-supplied reference and construct the resolver.
        InetAddressResolver builtin = configuration.builtinResolver();

        return new InetAddressResolver() {
            @Override
            public Stream<InetAddress> lookupByName(
                    String host, LookupPolicy policy)
                    throws UnknownHostException {
                Objects.requireNonNull(host, "host");
                Objects.requireNonNull(policy, "policy");

                if (!MANAGED_HOST.equalsIgnoreCase(host)) {
                    return builtin.lookupByName(host, policy);
                }

                if ((policy.characteristics() & LookupPolicy.IPV4) == 0) {
                    throw new UnknownHostException(
                            MANAGED_HOST + " has no address for this policy");
                }

                // getByAddress creates the object from bytes without DNS lookup.
                return Stream.of(
                        InetAddress.getByAddress(MANAGED_HOST, MANAGED_IPV4));
            }

            @Override
            public String lookupByAddress(byte[] addr)
                    throws UnknownHostException {
                Objects.requireNonNull(addr, "addr");

                if (addr.length != 4 && addr.length != 16) {
                    throw new IllegalArgumentException(
                            "IP address must contain 4 or 16 bytes");
                }

                if (Arrays.equals(addr, MANAGED_IPV4)) {
                    return MANAGED_HOST;
                }

                return builtin.lookupByAddress(addr);
            }
        };
    }
}
~~~

In this example:

- The constructor only creates the provider instance.
- No static initializer invokes networking APIs.
- `get` does not create clients, perform network reads, wait on threads, or call name resolution APIs.
- The built-in resolver is obtained via `Configuration.builtinResolver()`.
- Out-of-scope hostnames are delegated directly to the built-in resolver.
- `InetAddress.getByAddress` only constructs addresses from bytes at lookup time; `getByName` is not used for fallback.

This example illustrates a clean initialization structure. A production resolver may need configuration or larger data sources; separate reading configuration, connecting to services, and managing resources from the constructor/provider installation, and design appropriate timeouts, error handling, and synchronization for the lookup phase.

## 8. If Heavy Resources Are Needed, Initialize Them Under Control

Not every resolver uses only static data. A real-world system may need:

- A client connecting to service discovery.
- Configuration from files or a data store.
- A hostname/IP cache.
- A mutable mapping list.
- Metrics or logging backends.

Organization to consider:

| Task | Appropriate Phase |
|---|---|
| Creating the provider and simple constants | Constructor/static initialization |
| Obtaining the built-in resolver and local name configuration | `get(Configuration)` |
| Creating a small, side-effect-free resolver object | `get(Configuration)` |
| Connecting to remote services | When lookups actually need it, with explicit timeouts; or via a separate app bootstrap step after the JVM is ready |
| Loading large mappings | After resolver initialization, controlled and with error handling |
| Cache refresh | Dedicated, thread-safe management mechanism |
| Logging/metrics | Avoid backends whose static initialization calls back into the resolver |

If using lazy initialization, ensure:

- At most one successful initialization or a clear retry policy.
- Never hold locks while calling external code that might resolve names.
- Never wait on another thread if that thread might need the resolver currently initializing.
- Use timeouts for I/O operations.
- Keep shared data safe when multiple lookups run concurrently.
- Resource initialization errors translate to appropriate lookup exceptions rather than returning fake results.

Lazy initialization does not automatically make code safe. If the initializer still calls `InetAddress.getByName` or waits on a dependency needing the resolver, the cycle may simply be deferred until the first lookup.

## 9. What Happens If the Constructor or get Fails?

According to the `InetAddressResolverProvider` Javadoc:

- If no provider is found, the JDK installs the built-in resolver.
- If a provider is found yet creating the resolver via the constructor or `get` throws an error/exception, resolver installation fails and the error is propagated to the caller that triggered the lookup.
- Do not assume the JDK will silently ignore a failing provider and fall back to the built-in resolver.

Therefore, do not use an exception as a way to say "use the default resolver". If a custom resolver wants fallback, construct and return the resolver successfully, and inside it delegate unmanaged queries via `configuration.builtinResolver()`.

Correct example:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    InetAddressResolver builtin = configuration.builtinResolver();

    return new CustomResolver(builtin);
}
~~~

Wrong example regarding fallback intent:

~~~java
@Override
public InetAddressResolver get(Configuration configuration) {
    // Throwing an error hoping the JDK picks the built-in resolver automatically.
    throw new IllegalStateException("Use built-in resolver instead");
}
~~~

The second approach causes resolver installation to fail; the caller initiating the lookup receives an error. If you want the entire application to use the built-in resolver, do not register a custom provider or implement explicit fallback inside the resolver.

## 10. Pre-Packaging Provider Review Checklist

| Item | Question to Verify |
|---|---|
| Constructor | Is there a public zero-argument constructor doing minimal work? |
| Static fields/blocks | Do they call InetAddress, load frameworks, connect to network, or wait on threads? |
| get(Configuration) | Does it only obtain needed config and build a lightweight resolver? |
| Re-entry | Are `getByName`, `getAllByName`, `getLocalHost`, or `getCanonicalHostName` called during resolver installation? |
| Service loading | Does it invoke ServiceLoader itself to re-discover the same provider SPI? |
| Fallback | Does it use `configuration.builtinResolver()` instead of looping through InetAddress? |
| External dependencies | Do any static initializers or constructors indirectly invoke DNS/network? |
| Locking | Are locks held while loading classes, doing network calls, or waiting on other threads? |
| Failure | Is it understood that exceptions from constructor/get fail resolver installation? |
| Concurrency | Is the returned resolver safe when multiple threads perform lookups simultaneously? |
| Runtime | Has it been tested in a fresh JVM with the proper module path/classpath? |

## 11. Self-Assessment Questions

1. Why does the Javadoc recommend keeping provider initialization as simple as possible?
2. When does `InetAddress` locate and instantiate the provider?
3. Why can calling `InetAddress.getAllByName` inside `get(Configuration)` create a re-entrancy cycle?
4. How can a static initializer cause a class loading cycle even when the constructor is empty?
5. How does `Configuration.builtinResolver()` assist fallback?
6. If `get(Configuration)` throws an exception, is the JDK guaranteed to fall back to the built-in resolver?
7. Why can lazy initialization still deadlock if the initializer calls networking APIs?
8. When should client connections be created or large mappings be loaded?
9. Why should application locks not be held while invoking external libraries during provider initialization?

**Takeaway:** The provider is loaded at the exact moment `InetAddress` installs the JVM-wide resolver. The constructor, static initializers, and `get(Configuration)` must be simple, without calling back into name-resolution APIs, loading heavy frameworks, opening network connections, or waiting on threads. Obtain the built-in resolver via `Configuration.builtinResolver()` for fallback. If custom resolver initialization fails, the exception propagates to the caller that triggered the lookup; the JDK does not guarantee automatic fallback to the built-in resolver in that case.

## Official References

- [OpenJDK JEP 418 – Internet-Address Resolution SPI](https://openjdk.org/jeps/418).
- [Java SE 26: `InetAddressResolverProvider` – provider lifecycle, constructor, and `get(Configuration)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.html).
- [Java SE 26: `InetAddressResolverProvider.Configuration` – built-in resolver](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolverProvider.Configuration.html).
- [Java SE 26: `InetAddressResolver` – forward/reverse lookup contracts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/spi/InetAddressResolver.html).
- [Java SE 26: `ServiceLoader` – discovering and instantiating service providers](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html).
