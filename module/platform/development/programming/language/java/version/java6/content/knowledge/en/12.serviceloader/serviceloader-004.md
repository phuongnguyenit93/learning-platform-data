# ServiceLoader.load and the ClassLoader Used for Provider Discovery in Java

## 1. The nature of ServiceLoader and the discovery problem

`java.util.ServiceLoader<S>` is Java's standard mechanism for **discovering and loading implementations** (service providers) of a service type `S`, typically an interface or abstract class. Caller code depends only on the service contract; implementations are packaged and registered separately. A service may have zero, one, or multiple providers.

Three components to distinguish:

- **Service contract:** the public type the application wants to use, such as `Greeting`.
- **Provider:** the class implementing the service, such as `HelloGreeting`.
- **Registration and visibility scope:** the `META-INF/services/<service-name>` file when running on the classpath, or a `provides ... with ...` declaration in a named module. The `ClassLoader` and module layer determine which providers are visible.

`ServiceLoader.load(...)` **creates a loader object to perform discovery**; it does not necessarily instantiate every provider immediately. Lookup/instantiation generally happens **on demand** when iterating via `iterator()`, calling `findFirst()`, or processing `stream()`.

`ServiceLoader` does not scan all classes and guess which ones implement an interface. It relies on valid provider registration and the class-loading context. Therefore, having an implementation class in a JAR is not enough: the provider must be registered and visible from the loader/module layer being used.

The goal of this lesson is to understand two key overloads:

```java
ServiceLoader<MyService> defaults =
        ServiceLoader.load(MyService.class);

ServiceLoader<MyService> explicit =
        ServiceLoader.load(MyService.class, someClassLoader);
```

This is an API illustration; `MyService` and `someClassLoader` must be defined in your own program.

## 2. Which ClassLoader does ServiceLoader.load(Service.class) use?

The overload:

```java
ServiceLoader<S> loader = ServiceLoader.load(ServiceType.class);
```

is equivalent in class loader selection to:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
ServiceLoader<S> loader =
        ServiceLoader.load(ServiceType.class, contextLoader);
```

Here `S` and `ServiceType` are merely placeholder notation, not built-in classes. The key point is that **`load(Class<S>)` uses the current thread's context class loader**, or *Thread Context ClassLoader* (TCCL), at the time the `ServiceLoader` is created.

The TCCL is the class loader associated with a thread via `Thread.getContextClassLoader()`/`setContextClassLoader(...)`. It is useful when a library or framework executes under one class loader but needs to discover providers loaded by an external application or plugin class loader.

**Do not confuse these loaders:**

| Expression | Meaning |
| --- | --- |
| `Thread.currentThread().getContextClassLoader()` | Context class loader attached to the current thread; `ServiceLoader.load(Service.class)` uses this loader. |
| `MyService.class.getClassLoader()` | The loader that defined the service type; may differ from TCCL. |
| `ClassLoader.getSystemClassLoader()` | The JVM's system/application class loader; does not always see plugins in isolated class loaders. |
| `ServiceLoader.load(MyService.class, pluginLoader)` | Uses the explicitly specified `pluginLoader` as the starting point for provider discovery. |

TCCL is **not automatically identical** to the loader that defined the interface, especially in applications with containers, plugins, or multiple class loaders. If you want to use a specific plugin's loader, it is usually best to pass it explicitly when plugin boundaries are clearly managed.

A practical note: do not store a `ServiceLoader` created with the default overload in a singleton shared across multiple applications/plugins that have different TCCLs; that instance retains the discovery context from creation time and can select the wrong provider or hold references preventing class loaders from being garbage-collected.

## 3. What does ServiceLoader.load(Service.class, ClassLoader loader) do?

The overload:

```java
ServiceLoader<MyService> services =
        ServiceLoader.load(MyService.class, pluginLoader);
```

uses `pluginLoader` as the **starting point** for finding providers. For providers on the classpath (unnamed modules), Java searches for `META-INF/services/<fully-qualified-service-name>` registration resources via the loader's resource lookup and loads provider classes visible to that loader.

For providers in **named modules**, modern Java's algorithm also considers providers declared in modules associated with the class loader and relevant module layers; therefore, this mechanism cannot be described simply as scanning a JAR directory.

Several consequences follow:

1. A loader can only find providers within its accessible scope. `ClassLoader.getSystemClassLoader()` does not automatically discover every JAR loaded by a separate child class loader.
2. Providers must match the **runtime identity** of the service. In Java, two types with the same fully qualified name defined by two different class loaders are **two incompatible types**. Packaging duplicate copies of the `Greeting` interface in both host and plugin easily causes a `not a subtype` error.
3. With `load(service, null)`, the API uses the **system class loader** (or bootstrap loader if there is no system loader); `null` does not mean scanning every class loader.
4. Provider discovery differs from `Class.forName("...")`: the latter loads a class by a name you supply, whereas `ServiceLoader` discovers classes via a service contract and registration metadata.

You can picture it as:

```text
Application calls ServiceLoader.load(Greeting.class, pluginLoader)
       |
       +-- class loader scope / associated named modules
       |
       +-- providers registered in META-INF/services (classpath)
       |
       +-- verify provider properly implements Greeting
       |
       +-- iterator(), findFirst(), stream() -> load/instantiate on demand
```

## 4. Registering providers on the classpath

Suppose the service is:

```java
package demo.spi;

public interface Greeting {
    String greet(String name);
}
```

One implementation is:

```java
package demo.impl;

import demo.spi.Greeting;

public class HelloGreeting implements Greeting {
    @Override
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

When using the classpath, the provider is registered with a **resource file** whose name matches the fully qualified service name:

```text
META-INF/services/demo.spi.Greeting
```

UTF-8 file contents (one provider per line):

```text
demo.impl.HelloGreeting
```

Rules to remember:
- The resource name is the **fully qualified name of the service**, not the provider name; provider names go **inside** the file.
- The file contains fully qualified provider class names, one per line; blank lines and `#` comments are supported.
- If there are multiple providers, list each on its own line; duplicate provider names are ignored.
- For classpath providers, the implementation must be a public class implementing the service with a public no-argument constructor (the default constructor of a public class without explicit constructors also qualifies).
- The resource file must be on the **classpath of the class loader being used**. When packaged in a JAR, it resides at `META-INF/services/...` inside the JAR, not only in the source directory.

If a provider has valid code but lacks this file, `ServiceLoader` normally **returns an empty result set**, without automatically reporting that an implementation "should have existed."

## 5. Runnable example: plugin ClassLoader, default overload, and explicit overload

The following example runs on **JDK 17+** and requires no external libraries. We compile the service and host application into `out/host`, and the implementation into `out/plugin`. When running the host, the plugin is **not on the application classpath**, so the default overload initially cannot see the provider; a separate `URLClassLoader` will see it.

### 5.1. File layout

Create these exact files/directories:

```text
src/
  demo/
    spi/
      Greeting.java
    impl/
      HelloGreeting.java
    app/
      Main.java
out/
  host/
  plugin/
    META-INF/
      services/
        demo.spi.Greeting
```

`out/host` is left empty before compilation. The file `out/plugin/META-INF/services/demo.spi.Greeting` contains exactly one line: `demo.impl.HelloGreeting`.

### 5.2. Service contract

`src/demo/spi/Greeting.java`:

```java
package demo.spi;

public interface Greeting {
    String greet(String name);
}
```

### 5.3. Plugin provider

`src/demo/impl/HelloGreeting.java`:

```java
package demo.impl;

import demo.spi.Greeting;

public class HelloGreeting implements Greeting {
    @Override
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

The class declares no constructor, so Java provides a public default constructor because the class is public. It satisfies `ServiceLoader`'s classpath provider requirement.

### 5.4. Host application and managing Thread Context ClassLoader

`src/demo/app/Main.java`:

```java
package demo.app;

import demo.spi.Greeting;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) throws Exception {
        // Only out/host is on the classpath when the application starts.
        boolean defaultFound =
                ServiceLoader.load(Greeting.class).findFirst().isPresent();
        System.out.println("defaultFound=" + defaultFound);

        URL pluginUrl = Path.of("out/plugin").toAbsolutePath().toUri().toURL();

        // Parent sees the service contract in out/host.
        try (URLClassLoader pluginLoader = new URLClassLoader(
                new URL[] { pluginUrl }, Greeting.class.getClassLoader())) {

            Greeting explicit =
                    ServiceLoader.load(Greeting.class, pluginLoader)
                            .findFirst()
                            .orElseThrow();

            System.out.println("explicit=" + explicit.greet("Lan"));

            Thread thread = Thread.currentThread();
            ClassLoader previous = thread.getContextClassLoader();
            try {
                // load(Greeting.class) will use the new TCCL.
                thread.setContextClassLoader(pluginLoader);

                Greeting viaContext =
                        ServiceLoader.load(Greeting.class)
                                .findFirst()
                                .orElseThrow();

                System.out.println("context=" + viaContext.greet("Lan"));
            } finally {
                // TCCL is thread state: always restore it.
                thread.setContextClassLoader(previous);
            }
        }
    }
}
```

`URLClassLoader` is intentionally used here to create an isolated plugin scope on the classpath. Its constructor receives `Greeting`'s loader as parent, ensuring the host and provider share **the exact same service type**. `try-with-resources` closes the `URLClassLoader` when done; `finally` restores TCCL even if an error occurs.

### 5.5. Compiling, running, and verifying output

From the root directory containing `src` and `out`:

```bash
javac -d out/host src/demo/spi/Greeting.java src/demo/app/Main.java
javac -cp out/host -d out/plugin src/demo/impl/HelloGreeting.java
java -cp out/host demo.app.Main
```

The directories `out/host` and `out/plugin` must exist beforehand, along with the registration file `out/plugin/META-INF/services/demo.spi.Greeting` shown above. On Windows, Linux, and macOS, these three commands each pass a **single path** to `-cp`, so there is no classpath separator difference.

Exact output:

```text
defaultFound=false
explicit=Xin chào, Lan!
context=Xin chào, Lan!
```

**Why?**

1. When running `java -cp out/host`, the main thread's default TCCL only sees the host classpath; it does not see the registration resource or provider class in `out/plugin`. Thus `defaultFound=false`.
2. `new URLClassLoader(..., Greeting.class.getClassLoader())` additionally knows the `out/plugin` URL. `ServiceLoader.load(Greeting.class, pluginLoader)` reads the registration file, loads the provider, and creates an instance: printing `explicit=...`.
3. After temporarily setting TCCL to `pluginLoader`, the short overload `ServiceLoader.load(Greeting.class)` also discovers that provider: printing `context=...`.
4. Finally, TCCL is restored and the plugin loader is closed. This prevents context leaks into subsequent processing.

**Do not confuse:** `setContextClassLoader` only changes how thread context lookups resolve. It does not make the provider part of `out/host` or reload already-defined classes.

## 6. ServiceLoader in the Java module system (JPMS, Java 9+)

Modern Java supports discovering providers in **named modules**. With this path, registration typically lives in `module-info.java` instead of `META-INF/services` files.

Hypothetical example with three named modules:

`demo.spi/module-info.java`:

```java
module demo.spi {
    exports demo.spi;
}
```

`demo.provider/module-info.java`:

```java
module demo.provider {
    requires demo.spi;
    provides demo.spi.Greeting with demo.impl.HelloGreeting;
}
```

`demo.app/module-info.java`:

```java
module demo.app {
    requires demo.spi;
    uses demo.spi.Greeting;
}
```

The three `module-info.java` snippets above **illustrate declarations of different modules**, not three files placed together in a single source folder. The Java sources `Greeting`, `HelloGreeting`, and `Main` must be compiled/packaged along a proper module path when migrating the classpath example above into a modular application.

Meaning:
- `exports` exposes the package containing the service contract to consumers/providers.
- `requires` declares a dependency on the module containing the service.
- `provides ... with ...` registers a provider at the module level; the implementation package usually **does not need to be exported**.
- `uses ...` is a required declaration in the consumer module if it calls `ServiceLoader.load` for that service; omitting `uses` can cause `ServiceConfigurationError`.
- The runtime must **resolve** the provider module into the appropriate module layer. Do not just drop a JAR into an arbitrary directory and expect it to be discovered.

`ServiceLoader.load(service, loader)` can also discover providers in named modules following the JDK's module/class loader rules, not only `META-INF/services`. If an application builds a custom **ModuleLayer** and wants to find providers in that layer and its parent layers, the appropriate API is:

```java
ServiceLoader<Greeting> loader =
        ServiceLoader.load(pluginLayer, Greeting.class);
```

This is an illustrative snippet assuming `pluginLayer` is already a valid `ModuleLayer`. This overload only searches for providers in **named modules** of the given layer and its ancestor layers; it does not scan providers in unnamed modules on the classpath. That is why *ClassLoader-based discovery* must be distinguished from *ModuleLayer-based discovery* in JPMS-enabled plugin applications.

## 7. Lazy instantiation, caching, stream, and reload

`ServiceLoader` performs discovery/instantiation **lazily**:
- `ServiceLoader.load(...)` creates a loader for the service. Do not mistake it for scanning and instantiating all providers right away.
- A `for (Greeting g : serviceLoader)` loop or `iterator()` yields provider instances on demand. Created instances are cached inside **that ServiceLoader instance**.
- `findFirst()` returns the first provider or `Optional.empty()` if none exist. With multiple providers, do not treat the "first" provider as a durable business priority unless you fully control ordering rules.
- `stream()` returns `ServiceLoader.Provider<S>` objects; `Provider.type()` reads the provider type, and `Provider.get()` obtains an instance. You can filter by metadata before instantiating providers.
- `reload()` clears the ServiceLoader's provider cache. Subsequent iterations rediscover providers; it **does not automatically add JARs to a class loader, alter module layers, or replace classes already loaded by the JVM**.

Illustrating Java 9+ style provider selection:

```java
ServiceLoader<Greeting> loader = ServiceLoader.load(Greeting.class);
loader.stream()
        .map(ServiceLoader.Provider::get)
        .forEach(greeting -> System.out.println(greeting.greet("Lan")));
```

The snippet above belongs inside a method with access to `Greeting`, using a context loader that has registered providers. With multiple providers, the number of lines and order depend on the environment. For business-driven provider selection, define explicit criteria (name, capability, config), handle the zero-provider case, and avoid relying on unguaranteed ordering.

`ServiceLoader` **does not guarantee thread safety**. Do not share one loader instance while calling `reload()` and iterating from different threads. When calling `reload()`, older iterators/streams may be invalidated; create a new iterator/stream after `reload()`.

## 8. Debugging when a provider is not discovered

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| No provider (`findFirst().isEmpty()`) | Not registered, wrong resource name/location, provider outside loader scope, module unresolved | Verify `META-INF/services/<FQCN>` or `uses/provides`, classpath/module path, TCCL/explicit loader. |
| Service file exists but provider not found | Resource is in source folder but missing from output JAR/classpath, or loader cannot see it | Inspect JAR/output to verify path; check `loader.getResources(...)` for classpath cases. |
| `ServiceConfigurationError: Provider ... not found` | Wrong FQCN, missing provider class/dependency | Check package/class name, runtime classpath, and provider dependencies. |
| `ServiceConfigurationError: ... not a subtype` | Provider does not implement runtime service, or two copies of service class defined by two loaders | Have plugins share the service contract via a parent/shared loader; do not package duplicate interface copies. |
| Constructor/provider error | Classpath provider not public or lacks public no-arg constructor; or provider instantiation fails | Fix provider, inspect root cause of `ServiceConfigurationError`. |
| Named module calling `load` fails | Caller module lacks `uses` or lacks access to service type | Declare appropriate `uses` and `requires` in `module-info.java`. |
| Provider visible in one environment but not another | Different TCCL, classpath/module path, or module layer | Compare active loader and actual runtime artifacts. |

For classpath-registered providers, one way to diagnose resources is:

```java
ClassLoader cl = Thread.currentThread().getContextClassLoader();
var urls = cl.getResources("META-INF/services/demo.spi.Greeting");
while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
```

This is a **diagnostic snippet** and should be placed in a method with `throws IOException` or proper exception handling. The printed URLs depend on the runtime. It only verifies **classpath-style service files** accessible to that loader, and does not enumerate providers registered via `provides` in named modules.

When encountering `ServiceConfigurationError`, remember that the error may surface only when starting to iterate `iterator`, calling `findFirst`, or processing `stream`, even though the earlier `ServiceLoader.load` call returned an object. Exceptions due to missing `uses` in a named module can be caught eagerly when calling `load`.

Do not handle provider configuration errors by catching `ServiceConfigurationError` and silently ignoring everything. It may reflect a serious deployment error. Record the service, loader, artifact, and cause to fix the root issue.

## 9. Safe design and avoiding common mistakes

1. **Keep the service contract in one shared place.** The parent loader needs to see the interface; plugins should not carry a duplicate copy of the service class under a different loader.
2. **Do not treat TCCL as immutable global state.** It belongs to a thread. When temporarily changing it in a framework or executor, always restore it in `finally`. For asynchronous execution, do not assume the next thread inherits the desired context.
3. **Do not rely on the first provider when multiple implementations exist.** Order depends on modules, loaders, and service files; select providers by explicit business policy.
4. **Do not treat `reload` as class hot-reloading.** Loading new plugin artifacts may require updating a separate class loader/module layer structure and managing plugin resources and lifecycles.
5. **Treat providers as executable code.** A provider's constructor/factory can run arbitrary logic. Only load trusted plugins, control artifacts and dependencies; `ServiceLoader` is not a security sandbox.
6. **Watch loader lifetimes.** Retaining caches/static references to old class loaders, service loaders, or providers can prevent GC after a plugin is unloaded. For `URLClassLoader`s you create, manage closing resources appropriately.
7. **Do not mix classpath and module path configurations without checking.** Classpath providers register via `META-INF/services`; providers in named modules declare `provides`. Their discovery scopes can differ.
8. **Do not assume the result count is one.** A service contract can have 0, 1, or many providers. The application must define how to handle missing providers or multiple choices.

## 10. Self-check

**Question 1.** `ServiceLoader.load(Greeting.class)` is called on a thread whose TCCL is `pluginLoader`. Which class loader is used to start discovery?

**Answer:** `pluginLoader`, because the single-argument overload uses `Thread.currentThread().getContextClassLoader()`.

**Question 2.** A JAR contains `demo.impl.HelloGreeting`, but has no `META-INF/services/demo.spi.Greeting` and the provider is not declared in a named module. Will calling `ServiceLoader.load(Greeting.class)` alone find it?

**Answer:** No. The mere existence of an implementation class does not mean it has been registered as a provider.

**Question 3.** `Greeting` is loaded by the host loader, while a plugin bundles an extra copy of `demo.spi.Greeting` and uses its loader to redefine that copy. What is the risk?

**Answer:** The two classes can have distinct runtime identities despite having the same name; the provider risks being treated as not a subtype of the `Greeting` required by the host.

**Question 4.** Does calling `serviceLoader.reload()` make a JAR not yet added to the class loader become an available provider?

**Answer:** No. `reload()` only clears `ServiceLoader`'s cache; artifact visibility is still determined by the class loader/module layer.

## 11. Official documentation

- [Oracle Java SE 17 — ServiceLoader](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/ServiceLoader.html): provider lookup rules for classpath/named modules, `load` overloads, TCCL, `iterator`, `stream`, `reload`, and configuration errors.
- [Oracle Java SE 25 — ClassLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassLoader.html): class and resource loading, system loader, class loader delegation hierarchy.
- [Oracle Java SE 17 — ModuleLayer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ModuleLayer.html): module layers when building JPMS-based plugin architectures.
