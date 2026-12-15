# Caching and ServiceLoader.reload() in Java

## 1. Objectives and real-world scenario

`java.util.ServiceLoader<S>` is Java's standard SPI (Service Provider Interface) mechanism for discovering and using **service providers**. An application only needs to know the service interface/type `S`, while implementations can be published via `META-INF/services` on the classpath or declared with `provides ... with ...` in a Java module.

`ServiceLoader` maintains a **per-loader-instance cache**, enabling subsequent iterations to reuse providers already found and, for `iterator()`, reuse already-instantiated **instances**. When a system can add providers at runtime, `reload()` clears these caches so subsequent iterations rediscover providers lazily.

An important question in plugin applications is: "After registering a new plugin or changing configuration, why does `ServiceLoader` still return the old provider?" Answering accurately requires distinguishing **ServiceLoader's cache**, **class/resource visibility of the ClassLoader or ModuleLayer**, and **instances already retained by the application**. `reload()` only addresses the first layer.

After this lesson, you will be able to:

- Explain caching and `lazy discovery/instantiation`.
- Know precisely what `reload()` clears, when it refreshes, and what it does not do automatically.
- Recognize that old `Iterator`/`Stream` objects become invalid after `reload()`.
- Write a Java 17+ program verifying instance reuse, reload, and provider lifecycle.
- Design a safe refresh operation for an application registry, handling configuration errors, class loaders, and concurrent access.

> Scope: API behaviors maintained in modern Java. Examples run on Java 17+; `ServiceLoader` dates back to Java 6, while `stream()`, `findFirst()`, and `Provider<S>` appeared in Java 9.

## 2. What does ServiceLoader cache?

Suppose `Greeting` is the service interface and `HelloGreeting` is a properly registered provider.

```java
ServiceLoader<Greeting> loader = ServiceLoader.load(Greeting.class);
```

Creating `loader` **does not mean every provider is instantiated immediately**. Lookup, loading, and instantiation happen when the application iterates the loader or processes its stream.

### 2.1. Iterating with `iterator()`

`loader.iterator()` returns an iterator over `Greeting` objects. Per the Javadoc:

1. The iterator first yields **provider instances already in this `ServiceLoader`'s cache**, in the order they were previously instantiated.
2. Once cached entries are exhausted, the iterator continues **locating and instantiating** unloaded providers, one by one as needed.
3. Newly instantiated providers obtained through the iterator are added to the cache so later iterations can reuse them.

Consequently, once a loader has found the first provider, calling `loader.findFirst()` again returns the cached provider. `findFirst()` is a convenience method built on the iterator and does not require scanning all providers.

```java
Greeting a = loader.findFirst().orElseThrow();
Greeting b = loader.findFirst().orElseThrow();
// For a provider instantiated via a normal constructor:
// a == b: true before the cache is cleared.
```

**The cache belongs to the `loader` instance**, not a global registry. Two calls to `ServiceLoader.load(Greeting.class)` create separate loader objects with independent cache state; reloading loader A must not be expected to refresh loader B.

### 2.2. Iterating with `stream()` (Java 9+)

`loader.stream()` returns `Stream<ServiceLoader.Provider<Greeting>>`. Each `Provider<S>` is a descriptor with `type()` and `get()`:

```java
long providerTypes = loader.stream().count();
```

This line can locate providers to count them **without instantiating service objects**. When an instance is needed, call `Provider.get()`:

```java
List<Greeting> instances = loader.stream()
        .map(ServiceLoader.Provider::get)
        .toList();
```

`stream()` has a mechanism for caching providers discovered in previous stream operations. It is **not the same** as the instance cache used by `iterator()`; do not assume `Provider.get()` always returns the same object as `iterator()`, or that calling `get()` multiple times always yields the same instance. For ordinary providers, each `get()` may instantiate an instance; modular providers can also be supplied by a `provider()` factory method, and the factory controls which instance is returned.

**When testing caching, identify whether you are testing `iterator()` or `stream()`.** Checking constructor call counts through `iterator()` is straightforward; if you need to confirm discovery without instantiation, use `stream().count()` with a provider under your control.

### 2.3. Cache timeline

| Point in time | Relevant state |
| --- | --- |
| `ServiceLoader.load(...)` | Creates a loader object; providers are not necessarily discovered/instantiated yet. |
| `iterator().next()` or `findFirst()` | Locates/instantiates provider as needed; instance is added to the iterator cache. |
| Iterating `iterator()` again | Cached instances are returned before looking up the remaining providers. |
| `stream()` | Returns a lazy stream of descriptors; stream processing discovers providers; `get()` obtains instances. |
| `loader.reload()` | Clears this loader's caches; **does not re-instantiate immediately**. |
| New `loader.iterator()` or `loader.stream()` after reload | Begins rediscovering providers lazily. |

A loader may have loaded only a subset of providers. If a loop stops at the first element, do not assume it has instantiated all remaining providers.

## 3. What exactly does `ServiceLoader.reload()` do?

```java
loader.reload();
```

Per the current Java SE contract, `reload()` **clears the provider cache of that specific `loader` object**. **Subsequent** calls to `iterator()` or `stream()` re-run provider discovery lazily, just like the initial state of a fresh loader. When traversed via the iterator, providers will be instantiated again as needed.

For a provider instantiated via constructor without maintaining its own singleton, you typically observe:

```text
load -> findFirst -> instance #1
     -> findFirst -> still instance #1 (cached)
reload()         -> cache cleared
     -> findFirst -> instance #2
```

`reload()` does **not** have the following effects:

- **Does not invoke constructors immediately** upon calling `reload()`; instantiation happens on the next read traversal.
- **Does not destroy, close, or update already-returned objects**. If the application holds `Greeting old`, `old` remains a reference to the old object and can still be used according to the provider's own contract.
- **Does not update collections/snapshots already stored by the application**; for instance, a `List<Greeting>` collected before reload does not change on its own.
- **Does not reload bytecode or replace `ClassLoader`/`ModuleLayer`**. A new provider is only found if the class/resource loading context can actually see it.
- **Does not refresh every `ServiceLoader` in the JVM**; it is not a system-wide cache purge.
- **Does not make multithreaded changes safe**: calling `reload()` concurrently with iteration on the same `ServiceLoader` is unsafe.

When using a provider whose factory method may return a singleton, **do not treat `old != refreshed` as a general API guarantee**. The contract guarantees that the cache is cleared and discovery runs again when needed; final object identity also depends on how the provider creates objects. The self-built example below intentionally uses a constructor that creates a new object each time, so identity assertions are meaningful within the example's scope.

## 4. Iterator and stream lifecycles when reload is called

### 4.1. Iterators obtained *before* reload must be discarded

`reload()` invalidates iterators already obtained from that loader. The Javadoc states that calling `hasNext()` or `next()` on an old iterator after clearing the cache throws `ConcurrentModificationException`.

```java
Iterator<Greeting> oldIterator = loader.iterator();
loader.reload();

// Do not continue using oldIterator.
Iterator<Greeting> freshIterator = loader.iterator();
while (freshIterator.hasNext()) {
    Greeting provider = freshIterator.next();
    // Use providers loaded from the fresh traversal.
}
```

This is iterator **invalidation** due to cache modification; it can occur even on a **single thread** and does not prove two threads are contending. In production code, finish an iteration pass before reloading rather than intentionally using the exception to coordinate lifecycle.

### 4.2. Streams obtained *before* reload must also be discarded

The source `Spliterator` of `loader.stream()` is fail-fast when the loader's cache has been cleared; processing an old stream after reload can throw `ConcurrentModificationException`. The right way is to create a **new stream** after reload:

```java
loader.reload();

List<Class<? extends Greeting>> types = loader.stream()
        .map(ServiceLoader.Provider::type)
        .toList();
```

A `Stream` is normally single-use; do not hoard streams for long-term reuse. If the application needs to keep a list of descriptors or instances, take a snapshot with a dedicated refresh design. Never store an iterator/stream inside a registry across multiple `reload()` calls.

### 4.3. References to old instances are not invalidated

Invalidating old `Iterator` and `Stream` objects **does not mean old provider objects are destroyed**. If a caller already holds a provider from before reload, it can still invoke methods on that provider. Whether continued use is safe depends on the provider's resources and business contract, completely separate from `ServiceLoader`'s cache.

For example, if a provider holds a network connection or file handle, `ServiceLoader.reload()` does not automatically call `close()`. The application must define a process to stop accepting tasks, wait for in-flight tasks, close resources, and swap the registry when needed.

## 5. Runnable Java 17+ demo: cache, reload, and iterator

This example consists of a service interface, a provider published via a `META-INF/services` file, and a main program. The provider uses a counter to illustrate instantiation; there is only one provider in the demo so there is no dependency on multi-provider iteration order.

### 5.1. File layout

```text
service-loader-demo/
├── src/
│   └── demo/
│       ├── spi/
│       │   └── Greeting.java
│       ├── impl/
│       │   └── HelloGreeting.java
│       └── Main.java
└── resources/
    └── META-INF/
        └── services/
            └── demo.spi.Greeting
```

The configuration file name equals the **fully qualified name of the service interface**; its content is the **fully qualified name of the provider class**. The `resources` directory must be on the runtime classpath. This is the classpath SPI convention still supported in modern Java.

**File `src/demo/spi/Greeting.java`:**

```java
package demo.spi;

public interface Greeting {
    String hello();
}
```

**File `src/demo/impl/HelloGreeting.java`:**

```java
package demo.impl;

import demo.spi.Greeting;

public final class HelloGreeting implements Greeting {
    private static int created;
    private final int id;

    public HelloGreeting() {
        id = ++created;
    }

    @Override
    public String hello() {
        return "hello#" + id;
    }

    public static int createdCount() {
        return created;
    }
}
```

This is a public provider with a public no-argument constructor, fitting loading via `META-INF/services`. The static counter only illustrates a **single-threaded** program; it is not a thread-safe instance-counting technique for multithreaded applications.

**File `resources/META-INF/services/demo.spi.Greeting`**, containing one exact line:

```text
demo.impl.HelloGreeting
```

**File `src/demo/Main.java`:**

```java
package demo;

import demo.spi.Greeting;
import demo.impl.HelloGreeting;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        ServiceLoader<Greeting> loader =
                ServiceLoader.load(Greeting.class);

        // findFirst() uses the iterator and caches the loader's instance.
        Greeting first = loader.findFirst().orElseThrow();
        Greeting again = loader.findFirst().orElseThrow();
        System.out.println("cached same instance: " + (first == again));

        // Obtain an iterator then clear the cache: this iterator becomes invalid.
        Iterator<Greeting> oldIterator = loader.iterator();
        loader.reload();

        // Providers are discovered and instantiated upon re-access, not
        // immediately at reload().
        Greeting afterReload = loader.findFirst().orElseThrow();
        System.out.println(
                "new instance after reload: " + (first != afterReload));

        // reload does not destroy previously returned objects.
        System.out.println("old instance: " + first.hello());
        System.out.println("new instance: " + afterReload.hello());

        try {
            oldIterator.hasNext();
            System.out.println("old iterator: unexpectedly valid");
        } catch (ConcurrentModificationException expected) {
            System.out.println("old iterator: invalidated");
        }

        // stream() discovers provider types; count does not call Provider.get().
        long discovered = loader.stream().count();
        System.out.println("provider types: " + discovered);
        System.out.println(
                "constructed instances: " + HelloGreeting.createdCount());
    }
}
```

### 5.2. Compiling and running

Create an `out` directory for `.class` files. Run the commands from the `service-loader-demo` root directory.

**Linux/macOS (shell):**

```bash
mkdir -p out
javac -encoding UTF-8 -d out \
  src/demo/spi/Greeting.java \
  src/demo/impl/HelloGreeting.java \
  src/demo/Main.java
java -cp "out:resources" demo.Main
```

**Windows (PowerShell):**

```powershell
New-Item -ItemType Directory -Force out | Out-Null
javac -encoding UTF-8 -d out src/demo/spi/Greeting.java src/demo/impl/HelloGreeting.java src/demo/Main.java
java -cp "out;resources" demo.Main
```

The classpath separator is `:` on Linux/macOS and `;` on Windows. Both `out` and `resources` must be on the classpath so the JVM finds both classes and the SPI configuration file.

**Exact stdout when running the demo with one provider as above:**

```text
cached same instance: true
new instance after reload: true
old instance: hello#1
new instance: hello#2
old iterator: invalidated
provider types: 1
constructed instances: 2
```

Interpreting the results:

1. `cached same instance: true`: two `findFirst()` calls on the same loader return the exact cached instance.
2. `new instance after reload: true`: in the **demo provider using a constructor**, after reload and subsequent access, the JVM creates a second object.
3. `old instance: hello#1`: the `first` reference remains usable; reload does not destroy the old instance.
4. `old iterator: invalidated`: the iterator obtained before reload must be discarded.
5. `provider types: 1` and `constructed instances: 2`: counting with `stream()` inspects provider metadata without calling `Provider.get()`, so it does not construct a third instance.

**Note:** `first != afterReload` is a controlled characteristic of `HelloGreeting` specifically. With providers created by a factory method or managing singletons, do not assert that every provider must yield a new identity after reload.

## 6. When can reload discover new providers?

The `reload()` contract allows **rediscovery** of providers, but whether actual changes are detected still depends on the **publication source** and **class-loading context**:

| Situation | Expected outcome |
| --- | --- |
| Loader caches an instance and SPI file/class is already visible | A new traversal rediscovers the provider; for the demo constructor, a new instance is created. |
| Adding a provider to a classpath location **invisible** to the current loader | `reload()` does not fix the classpath or class loader, so there is no guarantee the new provider will appear. |
| Using a class loader/plugin manager that supports adding classes and resources at runtime | Once the new provider source actually becomes visible, `reload()` can help rediscover it; verify the actual loader mechanism. |
| Replacing `.class` bytes beneath a class already loaded by the JVM | `reload()` does not replace bytecode of loaded classes; it is not a hot-swap mechanism. |
| Changing `ModuleLayer` or module configuration | A loader bound to an old module context does not automatically switch layers; create a loader for the new context when needed. |
| Two `ServiceLoader`s for the same service type | `reload()` clears only the cache of the specific object it is called on; the other loader keeps its own cache. |

### ClassLoader and modules are critical boundaries

`ServiceLoader.load(Greeting.class)` uses the calling thread's **thread context class loader** at the time the loader is created. If a plugin system has its own class loader, you can specify it explicitly:

```java
ServiceLoader<Greeting> loader =
        ServiceLoader.load(Greeting.class, pluginClassLoader);
```

This snippet is an API example assuming the application has already created a suitable `pluginClassLoader`. Changing the context class loader after creating `loader` does not automatically switch that object's discovery context. If new classes/resources or a different class loader are needed, you may have to create a **new ServiceLoader** bound to the new class loader.

With **named modules** (JPMS), the consumer module declares `uses demo.spi.Greeting;`, while the provider module declares `provides demo.spi.Greeting with demo.impl.HelloGreeting;`. There is a `ServiceLoader.load(ModuleLayer, Class)` overload to discover providers from the specified layer and its parent layers. `reload()` remains only a cache-clearing operation on the current loader; it does not create or update module layers.

A broken SPI configuration (wrong class name, provider not implementing the service, missing valid constructor/provider method, malformed config file, blocked resource) can throw `ServiceConfigurationError` during traversal; calling `reload()` repeatedly will not fix a broken configuration.

## 7. Designing a refreshable registry in an application

Many applications do not iterate `ServiceLoader` directly on every request; instead, they build a shared registry. In that case, you must distinguish **the internal ServiceLoader cache** from **the registry's snapshot**.

The following example is an **illustrative snippet**, not a standalone runnable program because the application must define the `Plugin` interface. It uses an internally held loader, a list published to readers, and an exclusive `refresh()` method. This is an idea for a system with a single refresh point; it is not a lifecycle coordination solution for every kind of plugin.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.ServiceLoader;

final class PluginRegistry {
    private final ServiceLoader<Plugin> loader =
            ServiceLoader.load(Plugin.class);
    private volatile List<Plugin> active = List.of();

    // Do not expose the loader directly outside this class.
    synchronized void refresh() {
        loader.reload();

        List<Plugin> next = new ArrayList<>();
        for (Plugin plugin : loader) {
            next.add(plugin);
        }

        // Publish a structural snapshot after successful traversal.
        active = List.copyOf(next);
    }

    List<Plugin> snapshot() {
        return active;
    }
}
```

Meaning:

- `refresh()` clears the cache first, loads the new provider list, and only then publishes the list for readers.
- If an error occurs during loading, the `active = ...` assignment has not occurred; the previous snapshot remains intact. However, `loader`'s internal buffer may already be partially loaded, so the next refresh should proactively refresh it.
- `volatile` ensures other threads see the new list reference once published. It **does not make the `Plugin` instances inside thread-safe**, does not close old plugins, and does not resolve requests currently using an older version.
- `synchronized` prevents two concurrent `refresh()` runs on the same registry, yet this class also assumes **nothing else** concurrently accesses `loader`. `ServiceLoader` itself is not thread-safe.
- `List.copyOf(next)` only makes the list unmodifiable and copies **structure**; provider objects themselves may still be mutable. If old providers must be disposed of, the application must design its own resource/lifecycle management mechanism.

A common mistake is writing only:

```java
loader.reload();
// A previously saved List<Plugin> still holds the old instances!
```

For a refresh to actually take effect for registry users, you must **re-fetch providers and update the reference/snapshot used by the application**. For systems requiring zero-downtime version transitions, additional coordination with in-flight requests using old providers and a policy to close resources once unused are needed.

## 8. Testing caching and reload against the contract

The demo can be converted into JUnit Jupiter tests. The example below **uses the exact `Greeting`/`HelloGreeting` fixture created in Section 5**, assuming the test classpath includes `resources/META-INF/services` and the compiled classes. This JUnit snippet is not a standalone program; the project needs JUnit Jupiter.

```java
import demo.spi.Greeting;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.ServiceLoader;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ServiceLoaderReloadTest {
    @Test
    void iteratorCacheReusesInstanceUntilReload() {
        ServiceLoader<Greeting> loader =
                ServiceLoader.load(Greeting.class);

        Greeting first = loader.findFirst().orElseThrow();
        Greeting cached = loader.findFirst().orElseThrow();
        assertSame(first, cached);

        loader.reload();

        Greeting refreshed = loader.findFirst().orElseThrow();
        // Applies only because the fixture has a public constructor creating new instances.
        assertNotSame(first, refreshed);
        assertTrue(first.hello().startsWith("hello#"));
        assertTrue(refreshed.hello().startsWith("hello#"));
    }

    @Test
    void iteratorCreatedBeforeReloadIsInvalid() {
        ServiceLoader<Greeting> loader =
                ServiceLoader.load(Greeting.class);
        Iterator<Greeting> oldIterator = loader.iterator();

        loader.reload();

        assertThrows(ConcurrentModificationException.class,
                oldIterator::hasNext);

        // Creating a new iterator is the right way to reuse after reload.
        assertTrue(loader.iterator().hasNext());
    }

    @Test
    void streamCanInspectProviderType() {
        ServiceLoader<Greeting> loader =
                ServiceLoader.load(Greeting.class);

        long count = loader.stream()
                .filter(provider -> provider.type().getName()
                        .equals("demo.impl.HelloGreeting"))
                .count();

        assertEquals(1L, count);
    }
}
```

Only use `assertNotSame` when you **control** how the provider is instantiated as in this fixture. With real plugins, if a provider uses `provider()` returning a singleton, tests should focus on the cache being invalidated and discovery running again, rather than forcing a new object identity.

You can summarize a short test matrix:

| Case | Verification condition |
| --- | --- |
| Cached instance before reload | Repeat `findFirst()` on the same loader with a constructor-controlled provider; receive the same object. |
| Cache after reload | Call `reload()`; the next `findFirst()` instantiates the provider on demand. |
| Old iterator | After reload, `hasNext()`/`next()` on the old iterator are invalid, throwing `ConcurrentModificationException`. |
| Old stream | Do not use a stream created before reload; create a new stream for the new discovery pass. |
| Old references | Providers already held by the application are not automatically closed or replaced. |
| Multiple loaders | Each instance maintains an independent cache; do not assume reloading one loader changes another. |
| New provider | Test with a class loader or module layer that actually sees the new provider; reload alone is insufficient if the class is invisible. |
| Broken configuration | Traversal can throw `ServiceConfigurationError`; log the cause and handle at the plugin boundary. |

## 9. Common mistakes and how to avoid them

**Confusing lazy with eager.** `ServiceLoader.load(...)` does not load all providers immediately. If you need to load everything to validate configuration at startup, iterate completely or process the stream with a terminal operation. Traversal can slow startup or trigger constructors/provider factories, so decide explicitly when it happens.

**Calling `reload()` mid-iteration.** Iterators/streams created before reload must be discarded. Organize refresh as a separate phase, finishing the current traversal before clearing the cache.

**Believing reload turns every existing reference into a new instance.** Old objects held by the application stay old objects; already-built lists do not update on their own. The registry must refresh its snapshot and manage lifecycle if needed.

**Assuming reload automatically installs new JARs/plugins.** If the current class loader and module layer do not see new code/resources, rediscovery has nothing new to find. Check the class-loading context, `META-INF/services` sources, `uses/provides`, and plugin update mechanisms before concluding `reload()` is broken.

**Assuming `stream()` and `iterator()` have identical instance semantics.** `stream()` emits descriptors; `Provider.get()` retrieves instances. Avoid asserting identity across the two APIs or assuming repeated `get()` calls always reuse the same object.

**Treating provider order as a global contract.** Java defines certain ordering rules per source, yet does not guarantee order across all modules in the same layer. When provider choice matters, use explicit criteria (identifier, capability, application-defined priority) instead of assuming "first provider" is always right in a multi-plugin system.

**Ignoring thread safety.** `ServiceLoader` is not safe for concurrent use across multiple threads. Synchronize access so discovery/reload are serialized, or use a structurally immutable registry snapshot that prevents readers from touching the loader. Synchronize provider access separately if the provider itself is not thread-safe.

**Swallowing `ServiceConfigurationError` as "not found".** When a provider is misconfigured, errors may surface in `hasNext()`, `next()`, or stream processing. `findFirst()` returns `Optional.empty()` when no valid provider is found; that does not mean configuration errors are converted into `empty`. If a plugin is optional, handle errors at the system boundary with clear cause logging; attempting subsequent providers is only best-effort per the API docs, with no guarantee of full recovery.

**Keeping a global ServiceLoader at the wrong scope.** `ServiceLoader.load(service)` relies on the thread context class loader. In environments hosting multiple applications/plugins with different class loaders, caching a loader at JVM scope can cause provider visibility bugs and retain class loaders longer than needed. Scope caches appropriately to the application/plugin and class loader lifetime.

## 10. Self-check questions

1. Call `reload()` and do not touch `iterator()` or `stream()`; are new providers instantiated immediately? **No.** Rediscovery and instantiation are lazy.
2. Call `findFirst()` twice on the same loader with the cache intact; can the instance be reused? **Yes.** The iterator cache stores instantiated objects and yields them first on the next traversal.
3. Does calling `reload()` destroy the `first` object returned beforehand? **No.** The application still holds the reference and manages its lifecycle itself.
4. What happens if `hasNext()` is called on an old iterator after reload? **`ConcurrentModificationException`** per the API contract; discard old iterators.
5. Does calling `reload()` on loader A clear loader B's cache? **No.** Each `ServiceLoader` manages its own cache.
6. Put a JAR in a directory inaccessible to the active class loader and call `reload()`; is the new plugin guaranteed to appear? **No.** Provider visibility must be solved first.
7. Does `stream().count()` necessarily instantiate providers? **No.** The stream iterates `Provider` metadata; to obtain an instance, call `Provider.get()`.
8. Why does `List<Plugin> active` not change when only `loader.reload()` is called? **Because that is data stored separately by the application.** You must iterate again and publish a new snapshot.

## Official API documentation

- [Java SE 26 — `java.util.ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): `iterator()`, `stream()`, `findFirst()`, `reload()`, lazy discovery, errors, and concurrency.
- [Java SE 26 — `ServiceLoader.Provider<S>`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.Provider.html): `type()` and `get()`.
- [Java SE 26 — `java.lang.ClassLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassLoader.html): class and resource loading used in classpath-based SPI.

Key point to remember when building modern systems: `reload()` is an operation that **clears the cache and allows rediscovery on next access** for a single `ServiceLoader` object. Finding new plugins, replacing old providers, and thread safety are design responsibilities at the class-loading and application-registry layers.
