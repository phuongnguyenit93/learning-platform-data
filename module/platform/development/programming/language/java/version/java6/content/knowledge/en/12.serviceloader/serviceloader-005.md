# ServiceLoader — Lazy Loading When Iterating Providers

## Learning objectives

After this lesson, you will be able to:

- Accurately explain **lazy loading** in `java.util.ServiceLoader`: discovering and instantiating providers only when the program actually iterates to them, rather than instantiating all of them immediately upon calling `load(...)`.
- Distinguish the stages `ServiceLoader.load(...)`, `iterator()`, `hasNext()`, `next()`, `findFirst()`, and `stream()`, especially the difference between **finding the provider class** and **creating the provider instance**.
- Build a working Service Provider Interface (SPI) on the classpath using `META-INF/services`, run it, and observe when constructors are invoked.
- Understand `ServiceLoader` caching, the effects and limits of `reload()`, as well as pitfalls around selection order, configuration, concurrency, and class loaders.
- Use `ServiceLoader.Provider` with `stream()` (current API since Java 9) to filter providers before instantiating objects when appropriate.

This lesson uses Java 17+ for practice. `ServiceLoader` and the SPI mechanism described below remain supported APIs in modern Java and do not rely on deprecated mechanisms.

## 1. ServiceLoader and service providers

Suppose an application has a `Renderer` interface, while multiple libraries can supply different implementations: plain text, HTML, PDF, etc. The application does not want to depend directly on the class names of every implementation.

In the SPI model:

- **Service type**: an interface or abstract class publishing the contract, e.g., `Renderer`.
- **Provider**: a class (or module-declared provider mechanism) capable of producing an object implementing the contract.
- **Provider registration**: declaration telling the runtime which library provides the service; on the classpath this is a `META-INF/services/<fully.qualified.Service>` file, and in a named module it is `provides ... with ...`.
- **Consumer**: code calling `ServiceLoader.load(Renderer.class)` and iterating the discovered providers.

Conceptual flow:

```text
Consumer
   |
   | ServiceLoader.load(Renderer.class)
   v
ServiceLoader<Renderer>  -- creates the loader object
   |
   | iterator / stream / findFirst, when actually traversed
   v
Provider registration metadata on classpath or in modules
   |
   | up to the required provider
   v
Provider loaded/instantiated on demand
   |
   v
Renderer handed to the consumer for use
```

**Lazy loading does not mean everything happens at `load(...)`**. `ServiceLoader` holds the machinery for finding providers, while lookup, validation, and instantiation occur during iteration. The word "load" in the method name does not mean all providers are pre-instantiated.

## 2. Which calls actually trigger work?

| Call | What to understand |
| --- | --- |
| `ServiceLoader.load(Renderer.class)` | Creates a `ServiceLoader` using the current **thread context class loader** to locate the service; does not immediately iterate and instantiate all providers. The call may still validate service access conditions, especially with named modules. |
| `loader.iterator()` | Creates an iterator over traversable providers; obtaining the iterator itself does not require instantiating all providers. |
| `iterator.hasNext()` | May locate resources, read configuration, identify the next provider, and load class metadata; **may throw configuration errors**. Never assume `hasNext()` is completely free or performs no I/O. |
| `iterator.next()` | Returns the next provider; if not yet cached, the provider is instantiated via its mechanism. This is typically where constructors/provider factories run. |
| `for (Renderer r : loader)` loop | Uses the iterator implicitly. Full traversal instantiates needed providers sequentially; an early `break` avoids instantiating unvisited providers. |
| `loader.findFirst()` | Returns an `Optional<Renderer>` containing the first provider (if present); may instantiate the first provider without needing to instantiate the remaining ones. |
| `loader.stream()` | Returns a `Stream<ServiceLoader.Provider<Renderer>>`; as the stream is processed, provider descriptors are discovered lazily; call `Provider.get()` to obtain an instance. |
| `loader.reload()` | Clears the loader's cache; subsequent traversals look up providers on demand again. This is **not** a command to force the JVM to unload classes or destroy old instances. |

A common point of confusion: `hasNext()` may perform **discovery/metadata reading**, while `next()` may perform **instantiation**. Thus you cannot conclude "nothing happened" just because the program has not called `next()`. Conversely, calling `load(...)` does not mean every constructor has run.

## 3. Runnable example: instantiating providers only when actually traversed

We build a classpath application with two providers. Using a single configuration file listing two classes in order makes the example's output easy to verify. This is the classpath SPI mechanism **still supported today**.

### 3.1. File layout

```text
service-demo/
├── src/
│   └── demo/
│       ├── spi/
│       │   └── Renderer.java
│       ├── providers/
│       │   ├── PlainRenderer.java
│       │   └── HtmlRenderer.java
│       └── App.java
└── resources/
    └── META-INF/
        └── services/
            └── demo.spi.Renderer
```

The registration file name **must match** the fully qualified name of the service type: `demo.spi.Renderer`. The `META-INF/services` path must appear at the classpath root or inside a JAR run on the classpath. The registration file uses UTF-8.

### 3.2. Service interface

File `src/demo/spi/Renderer.java`:

```java
package demo.spi;

public interface Renderer {
    String name();
}
```

### 3.3. Two providers

File `src/demo/providers/PlainRenderer.java`:

```java
package demo.providers;

import demo.spi.Renderer;

public class PlainRenderer implements Renderer {
    public PlainRenderer() {
        System.out.println("[ctor] PlainRenderer");
    }

    @Override
    public String name() {
        return "plain";
    }
}
```

File `src/demo/providers/HtmlRenderer.java`:

```java
package demo.providers;

import demo.spi.Renderer;

public class HtmlRenderer implements Renderer {
    public HtmlRenderer() {
        System.out.println("[ctor] HtmlRenderer");
    }

    @Override
    public String name() {
        return "html";
    }
}
```

Printing in the constructor serves as an observer to reveal when instances are created. In a real application, logging on every instantiation is unnecessary.

### 3.4. Registering providers

File `resources/META-INF/services/demo.spi.Renderer` contains **exactly two lines**:

```text
demo.providers.PlainRenderer
demo.providers.HtmlRenderer
```

For classpath providers, each line is a **fully qualified class name**, not a display name or arbitrary string. Provider classes in this example must be public, implement the service type, and have a public no-argument constructor. `#` starts a comment in the configuration file; blank lines are ignored.

### 3.5. Consumer observing lazy loading and caching

File `src/demo/App.java`:

```java
package demo;

import demo.spi.Renderer;
import java.util.Iterator;
import java.util.ServiceLoader;

public class App {
    public static void main(String[] args) {
        ServiceLoader<Renderer> loader = ServiceLoader.load(Renderer.class);
        System.out.println("after load");

        Iterator<Renderer> it = loader.iterator();
        System.out.println("after iterator");

        System.out.println("has provider: " + it.hasNext());

        Renderer first = it.next();
        System.out.println("first: " + first.name());

        Renderer again = loader.iterator().next();
        System.out.println("cached instance: " + (again == first));

        loader.reload();

        Renderer restarted = loader.iterator().next();
        System.out.println("fresh after reload: " + (restarted != first));
    }
}
```

To run with PowerShell on Windows, from the `service-demo` directory:

```powershell
javac -d out src\demo\spi\Renderer.java src\demo\providers\PlainRenderer.java src\demo\providers\HtmlRenderer.java src\demo\App.java
New-Item -ItemType Directory -Force out\META-INF\services | Out-Null
Copy-Item resources\META-INF\services\demo.spi.Renderer out\META-INF\services\
java -cp out demo.App
```

If compiling or running in an IDE, ensure the `resources` directory is included on the output classpath. With only `.class` files and missing `META-INF/services/demo.spi.Renderer`, ServiceLoader will not discover these two providers through this classpath mechanism.

**Verified output when compiled/run on JDK 24**; the same code works on Java 17+:

```text
after load
after iterator
has provider: true
[ctor] PlainRenderer
first: plain
cached instance: true
[ctor] PlainRenderer
fresh after reload: true
```

### 3.6. Reading the timeline

1. `after load` appears immediately after creating the loader: no `[ctor]` line yet.
2. `after iterator` appears right after obtaining the iterator: still no instance created.
3. `has provider: true` confirms provider configuration exists to traverse. `hasNext()` may have checked provider metadata, yet `PlainRenderer`'s constructor has not run.
4. `it.next()` fetches the first uncached provider, printing `[ctor] PlainRenderer`.
5. A new iterator from the **same loader** encounters the cached provider; `again == first` returns `true` and does not print the constructor again.
6. `reload()` clears the loader's cache. The subsequent `next()` creates another object, so the constructor prints a second time and the reference comparison returns `true`.
7. **There is no `[ctor] HtmlRenderer`** because the program never iterated to the second provider.

This result demonstrates the primary benefit: an application can declare many providers while paying instantiation cost only for the ones it actually uses.

**Limitation of the demo:** Because this uses a single classpath configuration file, the order of the two lines decides the first provider. With multiple JARs or multiple named modules, discovery order can be affected by class loaders, module layers, and resource order; do not use the demo result to claim `findFirst()` always returns a "highest-priority" provider in every environment.

## 4. Full iteration, early stopping, and `findFirst()`

### 4.1. Iterating with for-each

```java
ServiceLoader<Renderer> loader = ServiceLoader.load(Renderer.class);

for (Renderer renderer : loader) {
    if ("plain".equals(renderer.name())) {
        System.out.println("Selected " + renderer.name());
        break;
    }
}
```

**This is an illustrative snippet to place inside a consumer method**, along with imports and providers like the previous demo. The loop instantiates providers step by step as iteration proceeds. If a matching provider appears late, earlier providers must already be instantiated so the consumer can call `name()` and decide whether to use them. `break` only prevents accessing subsequent providers; it does not "undo" instances already created.

When any single provider suffices:

```java
Renderer renderer = ServiceLoader.load(Renderer.class)
        .findFirst()
        .orElseThrow(() -> new IllegalStateException("No Renderer provider"));
```

`findFirst()` is convenient only when arbitrary order is acceptable or deployment explicitly controls order. If no provider exists, it returns `Optional.empty()`; the example calls `orElseThrow(...)` to turn the missing case into a clear application error.

### 4.2. Do not confuse "needing only one" with "loading only one class"

A provider may need to be **discovered or type-checked** before the consumer knows whether it fits; searching can involve I/O, metadata access, and class loading. "Lazy" focuses on avoiding unnecessary work—primarily **not instantiating every provider**—rather than promising that only a single class file or configuration will ever be examined.

## 5. Filtering by provider type before instantiation with `stream()`

Since Java 9, `ServiceLoader.stream()` returns provider descriptors with two key operations:

- `provider.type()`: exposes the provider type for filtering by class, annotation, or suitable metadata **without invoking the constructor/provider factory yet**.
- `provider.get()`: obtains an instance. This is the instantiation point when an instance is not supplied otherwise.

Example **replacement snippet in the consumer**, reusing the demo classes and configuration:

```java
import java.util.ServiceLoader;
import demo.spi.Renderer;

// Inside a method:
Renderer html = ServiceLoader.load(Renderer.class)
        .stream()
        .filter(p -> p.type().getName()
                .equals("demo.providers.HtmlRenderer"))
        .findFirst()
        .map(ServiceLoader.Provider::get)
        .orElseThrow(() -> new IllegalStateException("No HTML renderer"));

System.out.println(html.name());
```

Step-by-step meaning:

1. `stream()` supplies a stream of descriptors; intermediate operations like `filter(...)` do not execute until the terminal operation `findFirst()`.
2. The predicate uses `p.type().getName()`. In this classpath demo, that is the provider class name. The runtime may **load class metadata**, without needing to instantiate an object merely to check its name.
3. `findFirst()` stops upon finding a matching descriptor; the pipeline does not examine subsequent elements.
4. `map(ServiceLoader.Provider::get)` only then creates/retrieves the selected provider's instance; constructors of non-matching providers do not need to run.
5. If no provider matches, `orElseThrow(...)` expresses the missing-extension error clearly.

**Subtle detail:** `ServiceLoader.Provider.type()` can return the **return type of the provider factory method** in named modules, not necessarily the class declaring the factory. Therefore, comparing class names as above is an example tied to two concrete classpath providers. When building extensible selection mechanisms, prefer contract/annotations or stable, documented metadata rather than relying on arbitrary implementation names.

Operations such as `sorted(...)` or `toList()` over all descriptors can cause the runtime to **discover/inspect every provider**, even before `get()` is called. Lazy optimization should consider both discovery and instantiation costs. `Provider.get()` does not promise "the same object on every call"; if you need to retain a single instance, explicitly manage the object's lifecycle after receiving it.

## 6. ServiceLoader caching and `reload()`

A `ServiceLoader` stores loaded providers during iteration; on subsequent `iterator()` calls, cached providers are yielded first, and any remaining ones continue to be discovered and instantiated on demand.

```java
ServiceLoader<Renderer> loader = ServiceLoader.load(Renderer.class);

Renderer a = loader.iterator().next();
Renderer b = loader.iterator().next();

System.out.println(a == b); // true: provider is cached in this loader
```

In the example with a public constructor, the second iteration from the **same loader** reuses the cached instance. However:

- Two calls to `ServiceLoader.load(Renderer.class)` create **two separate loaders**, not an application-wide cache.
- `reload()` **clears the current loader's cache**; new iterations can rediscover and recreate providers. Objects already held by the application do not vanish or automatically stop working just because `reload()` was called.
- **Iterators/streams created before `reload()` must be discarded**. Old iterators/streams may throw `ConcurrentModificationException` if used after the cache is cleared; create a new iterator/stream.
- `reload()` **does not automatically install plugins**, alter the module graph, or guarantee that a newly placed JAR on the classpath will be seen by the current class loader. It simply makes subsequent lookups run again within the existing loader's scope.
- Descriptor/provider caching through `stream()` has different semantics from retaining instances via `iterator()`; do not assume both API paths or repeated `Provider.get()` calls share instances identically unless the contract states so.

Only call `reload()` for a clear reason, such as when the application controls a dynamic provider environment that genuinely updates provider visibility. Do not call it before every request: doing so defeats caching and can invalidate in-use iterators.

## 7. Registering providers in modern Java applications

### Case A: Classpath (practical example)

- Use `META-INF/services/demo.spi.Renderer` as in Section 3.
- Classpath providers must be accessible from the appropriate class loader, compatible with the service type, and have a public no-argument constructor.
- When building a JAR, ensure `META-INF/services` actually resides in the artifact. If a packaging tool merges multiple JARs, it must preserve provider entries; if configuration files are lost or overwritten, some providers will not be discovered.

### Case B: Named modules (JPMS, usable on Java 9+)

Applications use module descriptors rather than relying on classpath registration files. Example **illustrative `module-info.java` configuration snippets**, not a standalone runnable project:

```java
// module-info.java of the module containing the service API
module demo.spi {
    exports demo.spi;
}
```

```java
// module-info.java of the module containing the provider
module demo.providers {
    requires demo.spi;
    provides demo.spi.Renderer with demo.providers.PlainRenderer;
}
```

```java
// module-info.java of the consumer module
module demo.app {
    requires demo.spi;
    uses demo.spi.Renderer;
}
```

The `uses` directive in the **consumer module** and `provides ... with ...` in the **provider module** are part of the JPMS contract. A provider can have a public no-argument constructor or (in an appropriate named module) use a `public static provider()` no-argument method per the API contract. In practice, keep provider implementations encapsulated so consumers are not required to depend directly on implementation modules just to instantiate them.

If the system uses dynamic module layers, `ServiceLoader.load(layer, Renderer.class)` can discover providers in the specified layer and its parent layers. You must understand layer structure and module resolution mechanics; `reload()` alone does not reconfigure module layers.

**Note on ordering:** Across multiple modules in a layer, provider order between modules is **not guaranteed**. On the classpath, the order of provider files depends on `ClassLoader.getResources(...)`; within a single file, line order is preserved. Therefore, never rely on "whichever provider happens to come first" to enforce business rules such as priority, safety, or compatibility.

## 8. Handling errors at the right time

`ServiceConfigurationError` can be thrown **during iteration**, rather than necessarily at `load(...)`. Common causes include:

- Missing, misnamed, invalid UTF-8, or malformed `META-INF/services/<service>` file. If **no valid registration exists**, `ServiceLoader` typically just sees no providers; however, a configuration that **exists but is malformed** can produce `ServiceConfigurationError`.
- A provider class name in the configuration does not exist, is inaccessible through the class loader, fails to implement the service type, or lacks a public no-argument constructor for classpath providers.
- A constructor/provider factory throws an exception, or a factory method in a named module returns `null` or violates the contract.
- A modular consumer lacks `uses` or lacks module dependencies required to see the service type/provider.

During iteration, if you want to report errors with context:

```java
import java.util.ServiceConfigurationError;
import java.util.ServiceLoader;
import demo.spi.Renderer;

// Inside a method:
try {
    for (Renderer renderer : ServiceLoader.load(Renderer.class)) {
        System.out.println(renderer.name());
    }
} catch (ServiceConfigurationError error) {
    throw new IllegalStateException(
            "Cannot load Renderer providers; check SPI configuration", error);
}
```

Catching errors at the **iteration/terminal operation call** is important because `hasNext()`, `next()`, or `stream()` processing may be where lookup and instantiation occur. Continuing iteration after an error is only best-effort in Java, with no guarantee of clean recovery; do not silently ignore serious configuration errors.

**No provider found** should be separated from **misconfigured provider or instantiation failure**. For applications with a valid fallback, `findFirst().orElse(defaultRenderer)` can be used; do not treat every `ServiceConfigurationError` as "no plugin."

## 9. Common misconceptions and design mistakes

| Misconception | Correct understanding |
| --- | --- |
| "`load(...)` instantiates all implementations." | It creates the loader; discovery/instantiation occurs during actual traversal. |
| "`hasNext()` does no significant work." | It can locate resources, read configs, load metadata, and throw errors. |
| "Using `for-each` means always lazy so it uses few resources." | Iterating to completion instantiates every provider encountered. Stop early or filter descriptors when appropriate. |
| "`findFirst()` always picks the best implementation." | There is no general priority policy. Discovery order depends on implementation/registration and environment. |
| "`stream().filter(p -> ...)` must have created the provider to inspect it." | Using only `p.type()` and metadata usually needs only type info; calling `p.get()` requires an instance. |
| "Every `iterator()` call creates all providers from scratch." | The loader caches instances; a new iterator replays cached providers first, then discovers the rest. |
| "`reload()` unloads classes and hot-swaps all plugins." | It clears the cache; it does not replace class loaders, module graphs, or objects already handed to the application. |
| "One shared `ServiceLoader` can be used from multiple threads without coordination." | **ServiceLoader is not thread-safe**. Manage ownership, sequential/synchronized access, or create loaders per context. |

An important note when optimizing performance: **lazy discovery** does not mean **lazy business initialization**. If a provider's constructor opens network connections, initializes heavy subsystems, or reads entire datasets, that cost hits at `next()`/`Provider.get()`. For very expensive resources, design the service type as a **lightweight factory** and let the factory create business resources on actual demand.

## 10. Project adoption checklist

1. **Confirm the extension point**: clear service interface, consumer knows only the contract, implementations provided by provider modules/JARs.
2. **Register appropriately for packaging**: classpath → `META-INF/services`; named module → `provides`, consumer → `uses`.
3. **Traverse only as far as needed**: pick `findFirst()` when the first provider suffices; use `stream()` and `Provider.type()` when filtering without instantiating yet.
4. **Do not treat `hasNext()` as side-effect-free**: it can be where I/O or configuration errors arise.
5. **Account for caching**: keep `ServiceLoader` appropriately when reuse is desired; do not call `reload()` arbitrarily; do not use old iterators/streams after reload.
6. **Explicitly handle missing providers and config errors**: `Optional.empty()` differs from `ServiceConfigurationError`.
7. **Do not depend on out-of-contract ordering**: if selection by priority/capability is wanted, publish explicit criteria rather than merely calling `findFirst()`.
8. **Respect class loaders and concurrency**: `load(service)` uses the thread context class loader; do not share a loader without synchronization; do not cache one JVM-wide loader across applications with different TCCLs.
9. **Measure performance with real work**: discovery time, number of constructors called, activated plugin cost; do not infer from API names.

## 11. Self-check

**Question 1.** There are 10 registered providers. After `ServiceLoader.load(MyService.class)`, have 10 constructors definitely run?

**Answer:** No. `load` returns a loader; iteration performs discovery/instantiation. Only if all 10 providers are traversed can instantiation occur sequentially.

**Question 2.** A program calls `iterator().hasNext()` and does not call `next()`. Can we claim no I/O occurred and no configuration file was read?

**Answer:** No. `hasNext()` can locate/read configuration and load provider info; it only means the provider instance has not yet been created.

**Question 3.** Do two calls to `loader.iterator().next()` always return the same object?

**Answer:** For the same loader, the same first provider, and before `reload()`, the iterator returns the cached instance as shown in the demo. Do not apply that conclusion to **two different loaders** or arbitrary `Provider.get()` calls through `stream()`.

**Question 4.** If you want to prefer a provider annotated with `@Preferred` without instantiating unselected providers, which API should you use?

**Answer:** Use `loader.stream()`, filter descriptors via `Provider.type()` and annotations, and then call `Provider.get()` on the chosen provider. Keep in mind inspecting metadata still has class loading/inspection cost.

**Question 5.** After `loader.reload()`, should you continue using an iterator created beforehand?

**Answer:** No. Create a new iterator/stream; reusing an old one can throw `ConcurrentModificationException`.

## Current reference documentation

- [Oracle Java SE 26 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html): contract, discovery timing, caching, iterator, stream, reload, modules/classpath.
- [Oracle Java SE 26 — `ServiceLoader.Provider`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.Provider.html): `type()` and `get()`.
- [Oracle Java SE 26 — `ServiceConfigurationError`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceConfigurationError.html): provider configuration error hierarchy.

**Key takeaway:** `ServiceLoader` enables **discovering and instantiating providers on demand during traversal**. Choose `iterator()/findFirst()` when instances are needed directly; choose `stream()` to filter provider info before `get()`; understand caching and `reload()`; and do not confuse lazy loading with a guarantee against discovery, I/O, or errors in `hasNext()`.
