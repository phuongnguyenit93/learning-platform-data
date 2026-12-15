# Discovering Multiple Providers with ServiceLoader — Java 9+ Practice

## 1. Problem Statement: Multiple Implementations, One Shared Contract

Suppose an application needs to process data through **independent plugins**: exporting reports in multiple formats, transforming text, reading file types, or rendering notifications in different styles. The application must discover **all implementations** available in the runtime environment, allowing new providers to be added **without modifying concrete call sites** in the application.

That is the role of the **Service Provider Interface (SPI)** pattern and `java.util.ServiceLoader<S>`:

- **Service:** an interface or abstract class describing shared behavior for the application to consume.
- **Provider:** a class or factory supplying an implementation of the service.
- **Consumer:** the application code calling `ServiceLoader.load(Service.class)`, iterating over providers, and selecting an appropriate implementation.
- **Provider registration:** via `provides ... with ...` in a **named module**, or via `META-INF/services/...` resources when deployed on the **classpath**.
- **Discovery:** the platform locates registered providers through the module system or class loader **without the consumer hardcoding `new ConcreteProvider()`**.

Starting in Java 9, `ServiceLoader` integrates with the Java Platform Module System (**JPMS**) and adds `stream()` along with `ServiceLoader.Provider<S>` to inspect metadata before instantiating objects. `ServiceLoader` itself **existed before Java 9**; what is new and central to Java 9 is integration with **`uses/provides`, the module path, and the Provider stream**. These APIs **remain in active use in current Java SE**.

**Practice goal:** build a `GreetingService` service with **two independent providers** (English and Vietnamese); have the consumer discover both automatically, handle empty or duplicate codes, and print deterministic output **without relying on discovery order**. Then explore classpath distribution, inspecting metadata with `stream()`, error handling, and plugin runtime boundaries.

No DI framework is required for this example. `ServiceLoader` is a standard Java API, though it **does not on its own** provide versioning, security sandboxing, full dependency injection, or hot deployment.

## 2. How It Works

General architecture:

```text
                Consumer
                   |
                   | ServiceLoader.load(GreetingService.class)
                   v
             GreetingService
                   |
         +---------+---------+
         |                   |
         v                   v
  EnglishGreeting      VietnameseGreeting
  (provider A)          (provider B)
         |                   |
         +---------+---------+
                   |
              SPI contract
```

The consumer knows only the interface. Providers can be developed and packaged in separate modules or JARs. `ServiceLoader` discovers providers that are **registered and reachable through the current class loader or module layer**; it does not scan arbitrary JARs across disk or download plugins from the Internet.

### Three distinct events

1. **Provider present on module path/classpath:** the artifact is deployed, though not necessarily visible to the loader.
2. **Provider discovered:** `ServiceLoader` locates a matching `provides` directive or `META-INF/services` entry.
3. **Provider instantiated:** iteration or `Provider.get()` creates an actual instance.

The last two steps happen **lazily** as the application iterates over providers. Calling `ServiceLoader.load(...)` does not mean every provider has already been instantiated. `ServiceLoader.stream()` lets you inspect provider types via `type()` before deciding whether to call `get()`.

### Why discover *multiple* providers?

A service may have **0, 1, or many** providers. When two different implementations exist, an application usually needs to **enumerate all of them**, inspect their names or capabilities, and then **select by explicit criteria** or invoke each provider. Calling `findFirst()` merely because "we only need one" leads to fragile behavior whenever module or provider ordering shifts.

## 3. Practice Project: Four Named Modules

We will build a small project running on **JDK 17+**, using the module syntax introduced in Java 9.

| Module | Role | Relationships |
| --- | --- | --- |
| `demo.api` | Defines the `GreetingService` service | Exports package `demo.api` |
| `demo.english` | English provider | `requires demo.api` and `provides` service |
| `demo.vietnamese` | Vietnamese provider | `requires demo.api` and `provides` service |
| `demo.app` | Consumer, unaware of concrete classes | `requires demo.api` and `uses` service |

File layout:

```text
service-demo/
  src/
    demo.api/
      module-info.java
      demo/api/GreetingService.java
    demo.english/
      module-info.java
      demo/english/EnglishGreeting.java
    demo.vietnamese/
      module-info.java
      demo/vietnamese/VietnameseGreeting.java
    demo.app/
      module-info.java
      demo/app/Main.java
```

All module names, package names, and paths are kept consistent. If you rename anything, update **`module-info.java`**, `package` declarations, and compilation commands accordingly.

### 3.1. Defining the SPI — `demo.api`

File **`src/demo.api/module-info.java`**:

```java
module demo.api {
    exports demo.api;
}
```

File **`src/demo.api/demo/api/GreetingService.java`**:

```java
package demo.api;

public interface GreetingService {
    String code();
    String greet(String name);
}
```

The service has two methods:

- `code()`: a stable identifier such as `"en"` or `"vi"`. The consumer uses this code to select and sort providers instead of relying on class names.
- `greet(String)`: the actual service behavior.

**Why does the API include `code()`?** If a service exposes multiple providers with no distinguishing attribute, consumers often fall back to hardcoding class names, defeating the purpose of SPI. In real systems, the SPI should expose the business attributes needed for selection: supported formats, protocol versions, explicit priority rules, compatibility levels, and so on.

### 3.2. First Provider — `demo.english`

File **`src/demo.english/module-info.java`**:

```java
module demo.english {
    requires demo.api;
    provides demo.api.GreetingService
        with demo.english.EnglishGreeting;
}
```

File **`src/demo.english/demo/english/EnglishGreeting.java`**:

```java
package demo.english;

import demo.api.GreetingService;

public final class EnglishGreeting implements GreetingService {
    public EnglishGreeting() {
    }

    @Override
    public String code() {
        return "en";
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

Note that `EnglishGreeting` is a **public top-level class** with a **public no-argument constructor**. This is the simplest and cleanest provider form for this example. It does not need to export package `demo.english` to the consumer: service loading via `provides` lets the provider implementation stay encapsulated at the module level.

### 3.3. Second Provider — `demo.vietnamese`

File **`src/demo.vietnamese/module-info.java`**:

```java
module demo.vietnamese {
    requires demo.api;
    provides demo.api.GreetingService
        with demo.vietnamese.VietnameseGreeting;
}
```

File **`src/demo.vietnamese/demo/vietnamese/VietnameseGreeting.java`**:

```java
package demo.vietnamese;

import demo.api.GreetingService;

public final class VietnameseGreeting implements GreetingService {
    public VietnameseGreeting() {
    }

    @Override
    public String code() {
        return "vi";
    }

    @Override
    public String greet(String name) {
        return "Xin chào, " + name;
    }
}
```

We now have **two independent provider modules** registering the same `GreetingService`. The consumer does not need `requires demo.english` or `requires demo.vietnamese`; it only requires the service API and declares `uses`. That lets you drop in a third provider module declaring `provides` without modifying the consumer's module descriptor or instantiation code.

**Configuration note:** `provides A with B` must appear inside the *module containing B*. One module cannot `provides` an implementation class belonging to another module. Without a `provides` directive, simply having a class on the module path that implements the interface **is not enough** for `ServiceLoader` to discover it.

### 3.4. Consumer — `demo.app`

File **`src/demo.app/module-info.java`**:

```java
module demo.app {
    requires demo.api;
    uses demo.api.GreetingService;
}
```

File **`src/demo.app/demo/app/Main.java`**:

```java
package demo.app;

import demo.api.GreetingService;

import java.util.Map;
import java.util.ServiceLoader;
import java.util.TreeMap;

public final class Main {
    public static void main(String[] args) {
        Map<String, GreetingService> providers = new TreeMap<>();

        for (GreetingService provider
                : ServiceLoader.load(GreetingService.class)) {

            String code = provider.code();
            GreetingService old =
                    providers.putIfAbsent(code, provider);

            if (old != null) {
                throw new IllegalStateException(
                        "Duplicate provider code: " + code);
            }
        }

        if (providers.isEmpty()) {
            throw new IllegalStateException(
                    "No GreetingService providers found");
        }

        System.out.println("Providers=" + providers.size());
        providers.forEach((code, provider) ->
                System.out.println(
                        code + " -> " + provider.greet("Java")));
    }
}
```

Analysis:

1. `ServiceLoader.load(GreetingService.class)` creates a loader for a service type without naming any provider.
2. The `for (GreetingService provider : ...)` loop **lazily instantiates** providers one by one during iteration.
3. `TreeMap` stores entries keyed by `code()`, so printed output has a **deterministic code order** even though module discovery order is unspecified.
4. `putIfAbsent` catches **two distinct implementations claiming the same code**, preventing whichever provider appears first from silently winning.
5. When zero providers are found, the program fails with a clear message instead of throwing `NullPointerException` or silently running with a missing configuration.
6. The consumer **never imports** `demo.english.EnglishGreeting` or `demo.vietnamese.VietnameseGreeting`. Neither implementation package is exported.

If the SPI allowed a provider to return `null` from `code()`, `TreeMap` would throw on a `null` key; in real applications, enforce in the contract that `code()` must be non-null, non-empty, and unique, and validate these invariants at the boundary.

## 4. Compiling and Running — Verifiable Output

From the `service-demo` directory, run with **JDK 17+**:

```bash
javac --release 17 -encoding UTF-8 --module-source-path src -d mods -m demo.api,demo.english,demo.vietnamese,demo.app
java --module-path mods --module demo.app/demo.app.Main
```

The first `javac` command normally prints nothing when it succeeds. `--module-source-path src` requires the `src/<module-name>/...` layout from Section 3; `-d mods` creates the compiled module output directories.

**Application output (when both providers are present as described):**

```text
Providers=2
en -> Hello, Java
vi -> Xin chào, Java
```

The output order stays stable thanks to `TreeMap`: there is no need to assume `EnglishGreeting` is always discovered before `VietnameseGreeting`. If your terminal does not display Unicode characters properly, check terminal encoding; the source files were compiled with `-encoding UTF-8`.

### Why can provider modules be discovered without the app requiring them?

When the JVM resolves the application's module graph, **service binding** can pull provider modules from the module path into the graph based on `uses` and `provides`. Thus the app only requires `demo.api`, and providers behave as pluggable components. This is a key feature of the Java 9 module system.

If you run in an environment with a restricted module graph or custom layer where provider modules are not resolved, `ServiceLoader` may observe 0 providers. Inspect resolution using:

```bash
java --show-module-resolution --module-path mods --module demo.app/demo.app.Main
```

Depending on the JDK and modules present, the resolution output varies. You should see the provider modules resolved through service binding or declared root modules; do not hardcode the exact log text.

If your runtime or launcher configures resolution differently, you can also explicitly add provider modules as root modules:

```bash
java --module-path mods --add-modules demo.english,demo.vietnamese --module demo.app/demo.app.Main
```

This is a **diagnostic or customization technique when needed**, not a standard requirement for every JPMS application. Never add `requires demo.english` or `requires demo.vietnamese` to the consumer just to force discovery, as doing so defeats the flexibility of SPI.

## 5. Discovery Flows: Iterator and Stream

From the consumer side, Java offers two common ways to traverse providers.

### 5.1. for-each / iterator — use when instances are needed

```java
ServiceLoader<GreetingService> loader =
        ServiceLoader.load(GreetingService.class);

for (GreetingService service : loader) {
    System.out.println(service.code());
}
```

This is a **snippet** requiring `import java.util.ServiceLoader;` and importing `GreetingService`. Each element yielded to the loop is **an instance** of a service provider; the loader typically instantiates each uncached provider as the iterator advances to it.

Advantage: simple and suitable when you must invoke `greet()` or runtime behavior on every provider.

### 5.2. stream() / Provider.type() — inspect before instantiating

`ServiceLoader.stream()` (Java 9+) returns `Stream<ServiceLoader.Provider<S>>`. A `Provider<S>` exposes two key methods:

- `type()`: returns `Class<? extends S>` representing the declared provider type.
- `get()`: returns or instantiates an instance of the provider.

Example listing provider type names:

```java
ServiceLoader<GreetingService> loader =
        ServiceLoader.load(GreetingService.class);

loader.stream()
        .map(p -> p.type().getName())
        .sorted()
        .forEach(System.out::println);
```

**Output for the two providers built in Section 3:**

```text
demo.english.EnglishGreeting
demo.vietnamese.VietnameseGreeting
```

Calling `type()` avoids instantiating the provider instance. However, `ServiceLoader` still has to **discover and load the class metadata/type** to return the `Class` object; do not mistakenly assume zero class loading or validation occurs.

You can sort by provider type name before requesting instances:

```java
List<GreetingService> all = ServiceLoader
        .load(GreetingService.class)
        .stream()
        .sorted(Comparator.comparing(
                p -> p.type().getName()))
        .map(ServiceLoader.Provider::get)
        .toList();
```

This snippet requires importing `java.util.List`, `java.util.Comparator`, `java.util.ServiceLoader`, and the service interface. `Stream.toList()` was added in Java 16+, so this works well on JDK 17+; it is **not** an original Java 9 API. If the code must target Java 9 specifically, use `collect(Collectors.toList())` instead of `toList()`.

**Choosing a selection criterion:** sorting by `Provider.type().getName()` stabilizes order by class name, yet still couples behavior to implementation names. In production applications, it is better to select by **a capability, id, or priority published by the service contract**, like `code()` in the main example. When filtering by annotations on the provider type, `stream().filter(p -> p.type().isAnnotationPresent(...))` is helpful to avoid unnecessary instantiation.

### 5.3. findFirst() is not a priority mechanism

`ServiceLoader.findFirst()` (Java 9+) returns an `Optional<S>` holding the first discovered provider. However, ordering across modules and providers is **generally not guaranteed to be stable**. Therefore:

```java
Optional<GreetingService> maybe =
        ServiceLoader.load(GreetingService.class).findFirst();
```

is valid and useful only when every implementation is interchangeable for the task. It does **not** replace an explicit selection policy such as "always prefer Vietnamese", "prefer the codec with a compatible version", or "prefer the backend meeting SLA". When a selection policy is needed, iterate or evaluate candidates and choose explicitly.

## 6. Multiple Providers on the Classpath: META-INF/services

Not every modern project uses **named modules**. For traditional classpath applications or libraries shipped as non-modular JARs, registration via `META-INF/services` **still applies**.

**Registration differences:**

| Deployment Mode | Where is the provider declared? |
| --- | --- |
| Explicit named module on module path | `provides Service with Implementation` directive in `module-info.java` |
| Classpath / unnamed modules | Resource `META-INF/services/<fully.qualified.ServiceName>` |
| Automatic module | Follows specific rules for service metadata and derived module descriptors; verify actual packaging |

For the service in this example, the resource path must be **exact**:

```text
META-INF/services/demo.api.GreetingService
```

Resource contents, encoded in **UTF-8**, one provider class per line:

```text
demo.english.EnglishGreeting
demo.vietnamese.VietnameseGreeting
```

Do not put `module demo.*` inside the resource file; list only **fully qualified binary class names**. The file has no `.txt` extension. Do not leave it under `src/main/java` and forget to package it: at runtime it must exist on the **classpath** or inside the JAR at `META-INF/services/...`.

### Re-running the same classes via classpath

You can reuse the **4 Java source files** from Section 3 while **omitting `module-info.java`** for the classpath variant. Inside `service-demo`:

```bash
javac --release 17 -encoding UTF-8 -d out src/demo.api/demo/api/GreetingService.java src/demo.english/demo/english/EnglishGreeting.java src/demo.vietnamese/demo/vietnamese/VietnameseGreeting.java src/demo.app/demo/app/Main.java
```

After this command, create `out/META-INF/services/demo.api.GreetingService` and paste the **exact two lines** of provider names shown above. Then run:

```bash
java -cp out demo.app.Main
```

**Stdout when the resource is placed correctly:**

```text
Providers=2
en -> Hello, Java
vi -> Xin chào, Java
```

If you run `java -cp out demo.app.Main` without creating `META-INF/services/demo.api.GreetingService`, both provider classes **are still present in `out`**, yet `ServiceLoader` has no record of registered providers. The example throws `No GreetingService providers found`.

**Packaging rule:** when building provider JARs, preserve the `META-INF/services/...` resource. A JAR containing provider classes without that resource will not be discovered in classpath mode. For explicit modules, prefer `provides` in `module-info.java`; there is no need to duplicate the same provider into a resource file to solve module-path issues.

### Current resource file format

- Encoded in **UTF-8**.
- Each line contains one fully qualified provider binary name; blank lines and surrounding whitespace are ignored.
- `#` begins a comment; everything after `#` on the same line is ignored.
- Duplicate occurrences of **the same provider class name** across service files are deduplicated per the `ServiceLoader` contract.
- A provider with a **different class name returning the same business `code()`** is still treated as a distinct provider; the main example catches duplicate codes when building the map.

When the classpath contains multiple JARs registering the same service, the class loader may see multiple `META-INF/services/...` resources. Never rely on a fixed ordering across JARs, class loaders, or module layers; sort or select according to application policy.

## 7. Additional Example: Discovering Built-In JDK Tool Providers

Beyond custom plugins, modern JDKs include **service providers** right inside JDK tool modules. This quick experiment requires no 4-module setup and is convenient for observing `ServiceLoader.stream()` on your machine.

File **`JdkToolProviders.java`**:

```java
import java.util.List;
import java.util.ServiceLoader;
import java.util.spi.ToolProvider;

public class JdkToolProviders {
    public static void main(String[] args) {
        List<String> names = ServiceLoader
                .load(ToolProvider.class)
                .stream()
                .map(p -> p.type().getName())
                .sorted()
                .toList();

        System.out.println("Provider types=" + names.size());
        names.forEach(System.out::println);
    }
}
```

Compile and run on JDK 17+:

```bash
javac --release 17 JdkToolProviders.java
java JdkToolProviders
```

**There is no fixed stdout across all JDKs.** The number of tool providers and their class names vary across JDK distributions, versions, and runtime images. A full JDK may expose providers for `javac`, `jar`, `javadoc`, and other tools; a trimmed custom runtime image may contain fewer providers.

**Observed in practice:** on OpenJDK 24, multiple implementations of `java.util.spi.ToolProvider` are discovered via `ServiceLoader`. This demonstrates that discovery works across JDK provider modules as well as our own custom classes.

Use `stream()` with `type()` merely to inspect provider types without invoking the tools. When you need to **look up a tool by name**, the service-specific API `ToolProvider.findFirst("javac")` is more appropriate than iterating and matching class names; that is a dedicated API provided by `ToolProvider`.

## 8. Lifecycle, Lazy Loading, and Caching

### 8.1. When is a provider created?

`ServiceLoader.load(service)` creates the loader. Provider discovery and instantiation generally happen **on demand**, when:

- `iterator().hasNext()` / `next()` advances through providers;
- A terminal operation on `stream()` traverses candidates;
- `Provider.get()` requests an instance;
- `findFirst()` locates and instantiates the first provider.

With `stream()`, `type()` lets you evaluate a provider type before calling `get()`, though traversing the stream still discovers and loads class metadata. Never repeat the false claim that "`stream()` never loads classes".

### 8.2. Caching lives inside a single ServiceLoader instance

A `ServiceLoader` maintains a **cache of loaded providers**. On a second iteration over the same loader, instances already cached by the `iterator` are yielded first before discovering remaining unvisited providers. Creating **a new `ServiceLoader`** does not reuse the previous loader's cache.

`reload()` clears the loader's cache so subsequent traversals rediscover and reinstantiate providers. Example:

```java
ServiceLoader<GreetingService> loader =
        ServiceLoader.load(GreetingService.class);

for (GreetingService p : loader) {
    System.out.println(p.code());
}

loader.reload();

for (GreetingService p : loader) {
    System.out.println(p.code());
}
```

This is a **snippet** requiring `GreetingService`, an import of `ServiceLoader`, and accessible providers. After `reload()`, **do not reuse old iterators or streams** from the same loader: they may throw `ConcurrentModificationException` because the cache changed.

**Important limitation:** `reload()` **is not plugin hot deployment**. It does not dynamically add a new module JAR into the current module graph, swap `ModuleLayer` or class loaders, or close old instances retained by the application. If you truly need to load new modules into a running JVM, you must design dedicated module layer/class loader lifecycles and discovery scopes.

### 8.3. Multithreading

`ServiceLoader` **is not thread-safe**. Never let two threads concurrently iterate or call `reload()` on the same instance without synchronization. In server applications, a straightforward pattern is:

1. Discover and validate providers at startup or during a synchronized reconfiguration step;
2. Build an **immutable registry** of approved service implementations or provider descriptors;
3. Expose the registry to worker threads according to each provider's thread-safety guarantees.

A **provider instance** may or may not be thread-safe; `ServiceLoader` **does not** make business methods like `greet()` or plugin APIs thread-safe. The service contract should specify instance lifecycle (singleton/cached/per-request), internal state, and concurrent usage rules.

### 8.4. Class loaders and module layers

`ServiceLoader.load(ServiceType.class)` uses the **thread context class loader** by default. In application servers, plugin hosts, or frameworks with multiple class loaders, an incorrect context class loader can hide providers or retain references too long.

Important overloads:

```java
ServiceLoader.load(ServiceType.class);
ServiceLoader.load(ServiceType.class, someClassLoader);
ServiceLoader.load(someModuleLayer, ServiceType.class);
```

These are **illustrative call signatures** inside a program where `ServiceType`, `someClassLoader`, and `someModuleLayer` are defined. The `ModuleLayer` overload (Java 9+) locates providers in the given layer and its parent layers; it **does not search unnamed modules**. With class-loader overloads, providers may originate from visible named or unnamed modules according to the corresponding rules.

Do not store a `ServiceLoader` bound to plugin A's context class loader in a JVM-wide singleton used by every other application or plugin. Doing so can expose the wrong providers and prevent plugin A's class loader from unloading.

## 9. Designing an SPI for Multiple Implementations: Selecting the Right Provider

A production project should not pick the first provider in an unspecified order. Meaningful strategies include:

| Requirement | Approach |
| --- | --- |
| Invoke **all** providers | Iterate over all; establish display or execution order using a meaningful comparator |
| Select provider by specific `id` | Build an `id → provider` map; reject duplicate IDs |
| Select by format | SPI exposes `supports(format)` or `supportedFormats()` |
| Prioritize by cost or capability | Providers expose appropriate metadata; application sorts or scores candidates |
| No providers present | Report missing configuration or apply an **explicitly documented** fallback |
| Multiple providers tie in priority | Specify an explicit tie-breaker instead of relying on discovery order |
| Invalid provider present | Report configuration failure with context; avoid silently skipping errors that mask deployment bugs |

**Selection example after building the map:**

```java
GreetingService chosen = providers.get("vi");
if (chosen == null) {
    throw new IllegalStateException(
            "Vietnamese provider is not installed");
}
System.out.println(chosen.greet("Java"));
```

This snippet belongs inside a method with a `providers` variable of type `Map<String,GreetingService>`. Output with the example provider is:

```text
Xin chào, Java
```

A low-quality plugin claiming code `vi` does not become trustworthy simply because `ServiceLoader` discovered it. In third-party plugin environments, the application also needs to manage **artifact provenance, signatures/integrity, allowlist configuration, API compatibility, and execution permissions**. Module encapsulation is not a sandbox against malicious code; a plugin executing inside the JVM generally shares significant process privileges.

### Handling duplicate providers

The same **provider class name** appearing twice in `META-INF/services` resources can be deduplicated by `ServiceLoader`. However, if two **different classes both report `code() == "vi"`**, the runtime has no way to know they conflict in business semantics. The `putIfAbsent` check in our main example catches that proactively. Class names or load order must never serve as conflict resolution.

## 10. Provider Constructors and Provider Factories — Exact Rules

For a provider placed inside an **explicit named module**:

- Typically the provider class is `public`, not a non-static inner class, implements the service, and provides a **public no-argument constructor**. `ServiceLoader` instantiates it via that constructor.
- Alternatively, the class may define a **public static no-argument method named `provider`** returning a type assignable to the service; `ServiceLoader` calls that factory method to obtain the instance. In that case, the class containing the factory **does not itself have to implement the service**.
- The provider package may remain unexported; the service mechanism has authorized access to instantiate the provider.
- When a provider factory is used, `ServiceLoader.Provider.type()` may return the **return type of `provider()`**, not the factory class named in `provides`. Do not assume `type()` always equals the class named in `provides`.

Factory declaration example (**illustrative snippet**, not replacing the main project files):

```java
// module-info.java in an explicit provider module:
provides demo.api.GreetingService
    with demo.extra.GreetingFactory;
```

```java
package demo.extra;

import demo.api.GreetingService;

public final class GreetingFactory {
    private GreetingFactory() {
    }

    public static GreetingService provider() {
        return new GreetingService() {
            @Override public String code() {
                return "extra";
            }
            @Override public String greet(String name) {
                return "Hi, " + name;
            }
        };
    }
}
```

The two blocks above **describe another provider module** outside the runnable project in Sections 3–4. To use it, add a module descriptor (`requires demo.api`), place it in the matching path, and compile the new module.

**Crucial difference:** providers on the **classpath** and in **automatic modules** require a suitable provider constructor; the **`provider()` static factory method** described above does not apply in those modes. Do not design a module around a `provider()` factory and expect the exact same JAR to work as-is on the classpath.

## 11. Common Real-World Failures and Checks

| Symptom | Likely Cause | Check / Fix |
| --- | --- | --- |
| `Providers=0` / empty registry | No registration or providers not visible in loader scope | Inspect `provides`, `uses`, module path, `META-INF/services` resource, class loader |
| Named consumer throws `ServiceConfigurationError` immediately on load | Missing `uses Service` or service interface is inaccessible | Check consumer's `module-info.java` and API module exports |
| Provider class exists yet is not discovered | Class present without `provides` or service resource | Check packaging layout, resolved modules, classpath entries |
| `ServiceConfigurationError` during iteration | Wrong provider name, missing constructor/factory, classloader, dependency, or provider threw an error | Inspect cause/stack trace; fix packaging or implementation |
| `NoClassDefFoundError` / `ClassNotFoundException` inside provider | Provider depends on missing or invisible library | Fix module dependencies, classpath, or class loader |
| Provider discovered, business call fails | Bug in provider or violation of SPI contract | Write dedicated contract tests for every provider |
| Print order fluctuates | Discovery order across modules/JARs is generally unspecified | Sort by `code`/priority with an explicit tie-breaker |
| Two providers share code `vi` | Business identifier collision | Detect duplicates and reject or apply explicit policy |
| `reload()` called, new provider JAR still missing | Current module layer/classloader cannot see new modules | Design a new discovery scope or module layer; do not expect `reload` to hot-load |
| Iterating after `reload()` throws `ConcurrentModificationException` | Old iterator/stream invalidated by cache reset | Obtain a fresh iterator/stream from the loader after reload |
| Intermittent failures across multiple threads | `ServiceLoader` is not thread-safe | Synchronize discovery or publish an immutable registry |
| Works on classpath, fails on module path | Missing `uses`/`provides` or different resolved graph | Inspect descriptors, build tasks, and module resolution |
| Works on module path, empty on classpath | Missing `META-INF/services` resource | Package the service configuration resource for classpath mode |

### Why is ServiceConfigurationError worth noting?

`ServiceConfigurationError` is an **`Error`**, not a regular `Exception`. It signals a **broken or invalid provider configuration**: a provider cannot be loaded, lacks a matching constructor or factory, has a malformed resource file, throws during factory execution, or returns `null`.

The error can trigger **during iteration** rather than at `ServiceLoader.load(...)`. Hence:

```java
ServiceLoader<GreetingService> loader =
        ServiceLoader.load(GreetingService.class);
System.out.println("Loader created");
for (GreetingService p : loader) {
    System.out.println(p.code());
}
```

may print `Loader created` and only fail afterward when the iterator tries to obtain the provider. This is an **illustrative snippet**, not a standalone program.

In production code, when adding context:

```java
try {
    for (GreetingService p
            : ServiceLoader.load(GreetingService.class)) {
        System.out.println(p.code());
    }
} catch (java.util.ServiceConfigurationError failure) {
    throw new IllegalStateException(
            "Invalid GreetingService provider configuration",
            failure);
}
```

This snippet illustrates **preserving the underlying cause** when reporting errors at the application boundary. Do not catch `ServiceConfigurationError` and silently `continue`: attempting to skip a broken provider **is not guaranteed to recover safely** and can mask severe packaging corruption. Business exceptions thrown later when invoking `greet()` should likewise have their own handling policy.

## 12. Testing: Verify Every Provider, Not Just the First One

Testing a plugin module setup should include:

1. **Count and identifier verification:** for this sample project, verify there are exactly two providers with codes `en` and `vi`.
2. **Per-provider functional test:** verify `greet("Java")` returns the expected language output for each implementation.
3. **Collision test:** add a third provider returning `code() == "vi"` to verify the registry rejects duplicates.
4. **Missing-provider test:** omit provider modules from the module path or omit `META-INF/services` and verify empty-provider handling.
5. **Packaging-error test:** misspell a class name in the service descriptor to confirm `ServiceConfigurationError` is surfaced cleanly.
6. **Ordering test:** even if discovery order changes, business output remains ordered by `code()` rather than first-seen position.
7. **Isolation/lifecycle test:** if a plugin host uses custom loaders or layers, verify expected provider scoping and class loader release on plugin unload.
8. **JDK compatibility test:** re-run the suite when upgrading JDKs, build plugins, or switching between module and classpath packaging.

In CI, you can execute the command from Section 4 and assert the exact three stdout lines. For the classpath variant, ensure resources are packaged before running; otherwise a "missing provider" failure only tests missing packaging rather than multi-provider discovery.

If you build a registry once at startup and share it across concurrent requests, test thread safety for each provider independently. `ServiceLoader` only manages discovery and instantiation; it cannot guarantee that a plugin's business code is safe for concurrent calls.

## 13. Practical Plugin Design Checklist

- [ ] Define the SPI as a **small, stable interface or abstract class exposing selection metadata**.
- [ ] Have the consumer **depend only on the API module**, using `uses` rather than `requires` for individual providers.
- [ ] Have each explicit provider module declare `provides Service with Implementation` and `requires` the API as needed.
- [ ] Ensure provider classes or factories obey the constructor/`provider()` rules for their deployment mode.
- [ ] When supporting the classpath, package a UTF-8 `META-INF/services/<FQCN>` file.
- [ ] Iterate over all providers when multiple exist; never rely on unspecified discovery order.
- [ ] Define explicit policies for **0 providers**, duplicate IDs, tied capabilities, and incompatible providers.
- [ ] Understand `stream().type()`, `Provider.get()`, iterators, caching, and `reload()`.
- [ ] Never share a single `ServiceLoader` instance across threads without synchronization.
- [ ] Never treat `reload()` as hot deployment for new JARs or modules.
- [ ] Monitor and handle `ServiceConfigurationError` as a packaging/configuration failure.
- [ ] Vet plugin provenance and execution permissions; **JPMS encapsulation is not a security sandbox**.
- [ ] Test every provider individually and re-test whenever class loaders, module layers, or JDKs change.

## 14. Self-Check Questions

1. **Is `ServiceLoader` an entirely new API in Java 9?** No. It existed earlier; Java 9 added JPMS integration, `stream()`, and `Provider<S>`.
2. **Must the consumer import and `new` every provider?** No. The consumer only knows the service; `ServiceLoader` locates registered providers.
3. **Which module declares `uses`?** The service consumer module (`demo.app`).
4. **Which module declares `provides`?** The module containing the provider class.
5. **Do you have to export the provider implementation package?** No; an explicit provider module can keep its implementation package unexported.
6. **Does `ServiceLoader.load(...)` instantiate all providers immediately?** No; discovery and instantiation are generally lazy.
7. **Does `stream().map(p -> p.type().getName())` instantiate all providers?** No; `type()` inspects the type before `get()` is called.
8. **Does `findFirst()` always select the highest-priority provider?** No; discovery order is not guaranteed in general.
9. **How do you guarantee deterministic output with multiple providers?** Sort by a domain attribute such as `code()` or priority, and define duplicate handling.
10. **What is the classpath registration file named?** `META-INF/services/demo.api.GreetingService`, containing fully qualified provider class names.
11. **Is having a provider class on the classpath enough for `ServiceLoader` to discover it?** No, the matching service configuration resource must also be present.
12. **Is a `ServiceLoader` instance thread-safe?** No; synchronize access or build an immutable registry.
13. **Does `reload()` automatically add new JARs to the running JVM's module graph?** No.
14. **Can an explicit named module use a provider factory method?** Yes, via a public static no-arg `provider()` method returning the service type; classpath and automatic modules have different rules.
15. **Why not just catch `Exception`?** `ServiceConfigurationError` extends `Error`, so it requires explicit awareness and handling when adding context.
16. **When a module declares `provides` yet the consumer sees no plugins, what should you check?** Module graph/resolution, `uses` declaration, loader/layer scope, and packaging.

## Official Current Documentation

- Java SE 26 — `java.util.ServiceLoader`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html
- Java SE 26 — `ServiceLoader.Provider` (`type()` and `get()`): https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.Provider.html
- Java SE 26 — `java.util.spi.ToolProvider`: https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/spi/ToolProvider.html
- OpenJDK JEP 261 — Module System: https://openjdk.org/jeps/261
- Dev.java — Decoupling Modules with Services (`uses`, `provides`, service binding): https://dev.java/learn/organizing/modules/services/
- Java Language Specification, Modules/`uses`/`provides`: https://docs.oracle.com/javase/specs/jls/se26/html/jls-7.html#jls-7.7

**Conclusion:** `ServiceLoader` is the standard tool for **discovering multiple implementations of an SPI**. Java 9 enables modules to wire services explicitly via `uses`/`provides` and query provider metadata with `stream()`. In real applications, manage selection order, missing or duplicate providers, packaging, configuration errors, and class-loader/layer lifecycles—rather than depending on "whichever provider shows up first".
