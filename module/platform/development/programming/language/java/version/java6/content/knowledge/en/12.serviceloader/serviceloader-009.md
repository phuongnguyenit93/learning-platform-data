# ServiceLoader: ClassLoader Scope and Provider Lifecycle

## 1. Problem to solve

`java.util.ServiceLoader<S>` is the mechanism for discovering and using **service providers** (classes or factories providing implementations of a service). Instead of coupling an application to implementation class names, code only needs to know the service contract, such as `Greeting` or `Codec`. At runtime, `ServiceLoader` locates providers declared for that service within the appropriate scope.

Two critical questions when using this mechanism in plugin systems, servers, multi-application JVMs, or JPMS (Java Platform Module System):

1. **Search scope:** which providers are visible, depending on which `ClassLoader` or `ModuleLayer`?
2. **Provider lifecycle:** when are providers instantiated, where are they cached, what does `reload()` actually change, and who must clean up resources?

The concepts below apply to modern Java (Java **17+**). Java 9+ module system features and `ServiceLoader.stream()` are also covered as current APIs. You do not need the obsolete `jre/lib/ext` extension directory mechanism to understand `ServiceLoader`.

## 2. Distinguishing three objects often loosely called "loaders"

| Component | Role | Caches provider instances? |
| --- | --- | --- |
| `ClassLoader` | Defines Java classes, locates resources like `META-INF/services/...`, determines class visibility/identity | Not `ServiceLoader`'s provider cache |
| `ModuleLayer` | Set of resolved named modules mapped to class loaders; defines modular provider lookup scope | Not `ServiceLoader`'s instance cache |
| `ServiceLoader<S>` | Uses the chosen scope to locate providers, then creates/caches providers on demand | **Yes**, per `ServiceLoader` object |

**Search scope ≠ cache scope.** Two `ServiceLoader<Greeting>` objects using the same `ClassLoader` see the same list of providers, yet maintain separate caches and can instantiate **two distinct provider instances**. Conversely, changing the thread context class loader after creating a `ServiceLoader` does not automatically switch the search scope of the already-created loader.

Regarding **class identity**, a Java type is not identified by its fully qualified name alone: inside the JVM, a class definition is paired with **the class loader that defined it**. Two copies of `com.example.spi.Greeting` with the same name defined by two different class loaders can be two distinct types. A provider visible on the classpath must still be compatible with the exact `Class<Greeting>` passed to `ServiceLoader` by the consumer. Therefore, in plugin architectures, the service API is typically shared via a common/parent class loader, while implementation classes can be loaded by dedicated loaders.

## 3. Ways to choose provider scope

### 3.1. `ServiceLoader.load(Service.class)`: using the thread context class loader (TCCL)

The convenience call:

~~~java
ServiceLoader<Greeting> services = ServiceLoader.load(Greeting.class);
~~~

is equivalent in scope to:

~~~java
ClassLoader context = Thread.currentThread().getContextClassLoader();
ServiceLoader<Greeting> services = ServiceLoader.load(Greeting.class, context);
~~~

Both snippets are **illustrative** assuming `Greeting` is already declared. The TCCL is the class loader attached to the executing thread **at the moment `load` is called**. It can differ from the loader that defined the consumer class; for example, a framework or server may assign an application-specific TCCL for the active request.

Practical consequences:

- On threads with different TCCLs, the same `ServiceLoader.load(Greeting.class)` call can discover different sets of providers.
- The `ServiceLoader` object is bound to the loader chosen when `load` was called. If the thread later changes its TCCL, `reload()` still uses the old scope; to search under the new TCCL, create a **new ServiceLoader**.
- Do not cache a `ServiceLoader` created with this overload at **JVM-wide** scope when multiple applications/tenants with different TCCLs coexist. Oracle warns against both selecting the wrong provider and holding references that leak class loaders.

If integration code actively swaps TCCL, **restore the previous loader in a `finally` block** afterward to avoid polluting a reused thread. In executor or async environments, never assume worker threads automatically share the submitting thread's TCCL.

### 3.2. `ServiceLoader.load(Service.class, classLoader)`: choosing an explicit ClassLoader

~~~java
ClassLoader scope = Greeting.class.getClassLoader();
ServiceLoader<Greeting> services =
        ServiceLoader.load(Greeting.class, scope);
~~~

This illustrative snippet does not depend on TCCL. A plugin host can pass a loader dedicated to a specific plugin to find providers. However, the scope is not simply "only classes inside that exact loader":

- For **classpath/unnamed modules**, `ServiceLoader` locates `META-INF/services/<binary-name-of-service>` files via `ClassLoader.getResources` and loads listed provider names. Provider classes must be visible and assignable to the service type requested by the caller.
- For **named modules**, `ServiceLoader` also finds providers declared in modules associated with the loader, parent loaders, and (per JPMS rules) modules in the same module layer that those loaders participate in. A layer spanning multiple class loaders can contribute providers from other loaders in **that same layer**.
- Discovery order follows API rules and resource/module sources; **never use incidental order to represent business priority**.

Note: the overload accepts `null` for the class loader parameter with its own fallback to the system class loader (or bootstrap if needed); it is not syntax for "find no providers." In examples and real applications, pass an intentional loader.

### 3.3. `ServiceLoader.load(ModuleLayer, Service.class)`: choosing a module layer

~~~java
ServiceLoader<Greeting> services =
        ServiceLoader.load(ModuleLayer.boot(), Greeting.class);
~~~

This snippet is a standalone API example of **selecting a layer**, without providing a concrete provider yet. The `load(layer, service)` overload:

- Finds providers in **named modules** of the specified layer and its **ancestor layers**.
- **Does not find** providers from unnamed modules/classpath merely because they exist in the same JVM.
- A single layer may involve multiple class loaders; this is a query across **module structure**, distinct from simply walking a class loader tree.
- Guarantees no absolute order across modules in the same layer. When selecting by capability or priority, use information published by the service/provider itself.

For consumer code inside an **explicit named module**, `module-info.java` must declare `uses` for the service; the module containing the service must be readable (`requires` if needed). The provider module declares `provides ... with ...`. Illustrative **declaration snippets**, each belonging to a different `module-info.java` file:

~~~java
// API module: com.example.spi
module com.example.spi {
    exports com.example.spi;
}
~~~

~~~java
// Consumer module: com.example.app
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.Greeting;
}
~~~

~~~java
// Provider module: com.example.greeting.english
module com.example.greeting.english {
    requires com.example.spi;
    provides com.example.spi.Greeting
        with com.example.greeting.english.EnglishGreeting;
}
~~~

These module descriptors illustrate the contract, yet are **not a standalone runnable project** since the `Greeting` and `EnglishGreeting` sources are omitted. In a named module, a provider can be instantiated via a **public no-args constructor** or, where applicable, a public static no-args `provider()` returning the service type. For providers configured on the **classpath** via `META-INF/services`, implement a public provider class with a public no-args constructor as in the Section 5 example.

### 3.4. `loadInstalled` serves a different purpose

`ServiceLoader.loadInstalled(Service.class)` in modern Java uses the **platform class loader** (equivalent to passing `ClassLoader.getPlatformClassLoader()`). It normally **does not see** ordinary providers on the application classpath/module path. Do not use it as the default way to find application plugins, and do not follow outdated advice about the removed `jre/lib/ext` directory.

## 4. Lifecycle: discover → instantiate → cache → reload

### 4.1. Creating a loader object does not instantiate providers

~~~text
ServiceLoader.load(...)
    │ creates a ServiceLoader object for the chosen scope
    ▼
iterator() / stream()
    │ discovers providers on demand
    ├─ iterator.next() → instantiates provider (if not cached)
    │                   → caches instance in ServiceLoader
    └─ stream() → traverses Provider<S> metadata on demand
                  → Provider.get() when an instance is actually needed
    ▼
repeating iterator() on the same ServiceLoader
    → reuses cached provider instances
    ▼
reload()
    → clears that ServiceLoader's cache
    → next loop re-discovers/re-instantiates within the original scope
~~~

`ServiceLoader.load(...)` creates an object for discovery; provider constructors are **usually not invoked immediately**. With `iterator()`, lookup/instantiation happens as the iterator is consumed: cached providers are yielded first, and uncached ones are instantiated on demand.

Difference between the two access paths:

- `iterator()` yields **`S` instances**. The `ServiceLoader` object caches created provider instances; calling `iterator()` again on the **same** loader returns cached instances.
- `stream()` (Java 9+) returns `ServiceLoader.Provider<S>`, allowing you to inspect `type()` or filter providers before calling `get()` to obtain an instance. Do not confuse stream entry/descriptor caching with a promise that every `Provider.get()` call must return the exact same object. If the application needs singleton semantics, manage the lifecycle explicitly per its contract.

### 4.2. What does `reload()` do?

~~~java
services.reload();
~~~

`reload()` **clears the provider cache** of **that exact `ServiceLoader` object**. The next iteration or stream pass re-discovers providers and instantiates them when needed. For a provider with a public constructor returning a fresh instance like the Section 5 example, a new instance is created after `reload`.

`reload()` does **not** automatically:

- close resources/`close()` old provider instances;
- revoke provider references already held by callers;
- change the class loader/TCCL/module layer bound to that `ServiceLoader` object;
- unload classes, replace bytecode, install new JARs, or build new module layers;
- synchronize caches of other `ServiceLoader` instances.

If an application updates providers dynamically, `reload` only helps to the extent providers are **currently discoverable by that class loader/module layer scope**. Typically a new loader/layer must be configured when new plugins fall outside the old scope.

**Do not use old iterators/streams after `reload()`.** The API requires discarding them; continuing to use them can throw `ConcurrentModificationException`. Create a new iterator/stream after reloading.

### 4.3. Instance lifecycle is separate from the cache

A provider may open connections, thread pools, or file handles when instantiated. `ServiceLoader` only handles **discovering, creating, and caching**; it **provides no unified `start/stop/close` lifecycle for providers**. If a service holds resources, design an explicit contract—such as an interface extending `AutoCloseable`—and have the component owning the provider call `close()` when retiring it.

Do not assume `reload()` freed resources. An old instance can remain active if callers retain references. Since each `ServiceLoader` has its own cache, two loaders seeing the same provider class can hold **two distinct instances**, unless the provider factory explicitly returns a shared instance; the API does not automatically enforce a JVM-wide singleton.

## 5. Runnable Java 17+ example: observing caching and lifecycle

This example uses **classpath SPI** to run with the JDK without requiring a separate module setup. Create four files in the exact layout:

~~~text
spi-demo/
├── Greeting.java
├── HelloProvider.java
├── Demo.java
└── META-INF/
    └── services/
        └── Greeting
~~~

**File `Greeting.java`:**

~~~java
public interface Greeting {
    String greet();
}
~~~

**File `HelloProvider.java`:**

~~~java
public final class HelloProvider implements Greeting {
    private static int created = 0;
    private final int id;

    public HelloProvider() {
        id = ++created;
        System.out.println("constructor #" + id);
    }

    public static int createdCount() {
        return created;
    }

    @Override
    public String greet() {
        return "hello-" + id;
    }
}
~~~

**File `META-INF/services/Greeting`** must contain exactly one line, the binary name of the provider. For this default-package example, that name is:

~~~text
HelloProvider
~~~

In real projects using packages, the file name must be the **fully qualified binary name of the service**, while each line is the **binary name of a provider**; e.g., `META-INF/services/com.example.spi.Greeting` containing `com.example.provider.EnglishGreeting`. Provider-configuration files must use **UTF-8** encoding. Do not use `module-info.java` in this classpath example.

**File `Demo.java`:**

~~~java
import java.util.ServiceLoader;

public final class Demo {
    public static void main(String[] args) {
        ClassLoader scope = Greeting.class.getClassLoader();

        ServiceLoader<Greeting> services =
                ServiceLoader.load(Greeting.class, scope);

        System.out.println("after load: " + HelloProvider.createdCount());

        Greeting first = services.iterator().next();
        System.out.println("first: " + first.greet());

        Greeting again = services.iterator().next();
        System.out.println("same cached: " + (first == again));

        services.reload();
        Greeting fresh = services.iterator().next();
        System.out.println("new after reload: " + (first != fresh));
        System.out.println("old still works: " + first.greet());

        ServiceLoader<Greeting> independent =
                ServiceLoader.load(Greeting.class, scope);
        Greeting other = independent.iterator().next();
        System.out.println("separate cache: " + (fresh != other));
    }
}
~~~

In the `spi-demo` directory (with `META-INF` directly inside), run:

~~~bash
javac Greeting.java HelloProvider.java Demo.java
java -cp . Demo
~~~

Expected **exact** stdout when only one provider is declared in the configuration file above and run from the sample directory:

~~~text
after load: 0
constructor #1
first: hello-1
same cached: true
constructor #2
new after reload: true
old still works: hello-1
constructor #3
separate cache: true
~~~

**Interpreting each milestone:**

1. `after load: 0` proves creating a `ServiceLoader` does not trigger the provider constructor.
2. The first `iterator().next()` creates `HelloProvider #1`. The next call on the **same** `ServiceLoader` returns that instance (`same cached: true`).
3. After `services.reload()`, the next `next()` creates `HelloProvider #2`; the `first` object still exists and can still be invoked.
4. Creating a second `ServiceLoader` with the same `scope` creates a separate cache, hence `constructor #3`. Same ClassLoader **does not mean same provider instance**.

**The output intentionally depends on the test configuration.** If you add another provider or run with a classpath containing a different `META-INF/services/Greeting` file, `iterator().next()` may select a different provider; in that case do not use the stdout above to infer discovery order. The example ensures determinism by keeping only one provider configuration in the working directory.

## 6. Designing lifecycle boundaries when integrating plugins

### Scoping per application/plugin

- **Choose loaders/layers per actual usage context.** If plugins have separate class loaders, the host should control where `ServiceLoader.load(service, pluginLoader)` or `load(pluginLayer, service)` is called. Never let a single global `ServiceLoader` serve mixed applications with different scopes.
- **Share the service API properly.** If host and plugin create two independent copies of the `Greeting` class, the provider may fail to cast/assign to the host's service type despite matching names. Ensure the service API is visible via a shared loader.
- **Define provider ownership.** Only the component authorized to stop a provider and drop references should manage lifecycle/`close`. If caches or thread pools are tied to a provider, plan their release.
- **Do not treat `reload` as hot-swap.** Deploying new plugin versions requires a strategy to update class loaders/module layers and references to old providers; `reload` only resets `ServiceLoader`'s cache.
- **Do not cache providers/ServiceLoaders indefinitely** in a JVM-wide singleton when plugins can be unloaded. References from singletons, threads, static holders, or caches can pin class loaders/plugins and prevent GC.

### Threading and errors

- `ServiceLoader` is **not thread-safe**. Do not let multiple threads concurrently call `iterator()`, `stream()`, `findFirst()`, or `reload()` on the same instance without proper synchronization. If parallelism is needed, synchronize lifecycle access or use separate loaders.
- Thread safety of a **provider instance** is the provider's own contract, not something automatically granted by being instantiated or cached by `ServiceLoader`.
- Locating/reading config/instantiating providers can fail **during iteration**, not just at `load()`. `ServiceConfigurationError` can come from `iterator().hasNext()/next()`, `stream()` consumption, or `Provider.get()`. Because it is an **`Error`**, handle it purposefully at the plugin boundary instead of catching `Exception` and ignoring it.
- If the application must select providers by quality, capability, version, or priority, define criteria in service metadata/contracts. Do not assume `findFirst()` always returns a "default" implementation in every environment.

## 7. Common errors and how to identify them

| Symptom | Possible cause | How to inspect |
| --- | --- | --- |
| No classpath provider found | Wrong `META-INF/services` name, resource missing in packaging, class loader cannot see JAR | Check resource name, UTF-8 content, and passed class loader |
| Provider exists, yet `ServiceConfigurationError` | Class cannot be loaded, wrong service type, invalid constructor, provider method failed | Inspect root cause and stack trace during iterator/stream execution; verify service class identity |
| TCCL sees provider on one thread, not on another | Two threads have different context loaders | Print/inspect `getContextClassLoader()` at the moment `load` is called |
| Called `reload()` yet new plugin still missing | Provider/JAR is outside current scope | Check class loader/module layer; a new loader/layer may be needed |
| Old connections remain after `reload()` | Old provider is still held by caller; `reload` does not close | Identify owner and invoke shutdown/close per contract |
| Plugin does not unload and memory grows | Caches/global references/threads retain class loader/provider | Inspect reference graph, bound cache scope, and clean up |
| `findFirst()` result varies across runtimes | No business priority order is guaranteed | Select using explicit metadata/rules |

## 8. Self-check

1. **Must two `ServiceLoader`s with the same `ClassLoader` argument share provider instances?** No; each `ServiceLoader` manages its own cache.
2. **Why does changing TCCL on a thread and calling `reload` on an old loader not change its provider scope?** Because the loader object captured the scope chosen at creation time.
3. **Can `load(layer, service)` find providers in `META-INF/services` on an unnamed module?** No; that overload searches named modules in the layer and its ancestors.
4. **Does `reload()` call `close()`/`shutdown()`?** No; the provider's owner must do that explicitly.
5. **Must `stream().filter(p -> ...p.type()...)` create instances before filtering?** No; metadata/type can be inspected first, calling `Provider.get()` afterward.
6. **Should one `ServiceLoader` be shared across multiple threads without synchronization?** No; `ServiceLoader` is not thread-safe.
7. **Are classes with the same name but different defining class loaders always type-compatible?** No; they need the same service API definition or proper class loader delegation.

## 9. Official API documentation (currently applicable)

- [Java SE 25 — `ServiceLoader`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html): class loader/layer overloads, provider discovery, caching, reload, and concurrency.
- [Java SE 25 — `ServiceLoader.Provider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.Provider.html): inspecting `type()` and calling `get()` when an instance is needed.
- [Java SE 25 — `ModuleLayer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ModuleLayer.html): scope of named modules and class loaders attached to a layer.

Remember the three boundary layers: **ClassLoader/ModuleLayer determines where providers are searched; ServiceLoader manages the per-instance cache; the application manages provider resource lifecycles.**
