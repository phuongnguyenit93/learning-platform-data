# ServiceLoader, `uses`, and `provides` for extensible architectures

In Java 27, many applications need to **allow adding new ways to implement a capability without modifying core code**. For example, a report exporter may support multiple formatters; a data processor may add decoders; or a server application may pick a different storage strategy per deployment environment.

The Java Platform Module System (**JPMS**) provides **service binding** combined with the `java.util.ServiceLoader` API. One module declares its **consumption** of a service with `uses`, another declares its **provision** of the service with `provides ... with ...`, and application code uses `ServiceLoader` to discover providers at runtime.

Three roles to distinguish:

- **Service / SPI (Service Provider Interface)**: an interface or abstract class describing the **contract** that multiple implementations can fulfill.
- **Provider**: a concrete implementation, or a provider factory that produces an object implementing the service.
- **Consumer**: code that wants to find and use providers through the shared contract without directly referencing implementation class names.

This lesson belongs to the **Modules and Library Packaging** chapter of Java 27. All examples prefer the service-loading mechanism stabilized since Java 9, without using legacy extension directory/endorsed standards mechanisms and without needing preview features.

## 1. Why do applications need service providers?

Suppose a text-exporting application has two choices:

- **Plain formatter**: preserves text as-is.
- **Uppercase formatter**: converts text to uppercase.

An implementation-coupled design looks like:

```java
if (mode.equals("plain")) {
    return new PlainFormatter().format(text);
}
return new UpperFormatter().format(text);
```

Whenever a new implementation is added, core code must know the concrete class name and modify the conditional branch. If the core library is distributed separately, this creates a reverse dependency from core to plugin.

With an SPI architecture, the application only needs to know `TextFormatter`, while providers are registered in separate modules. When a new provider is included in the **resolved module set at runtime**, `ServiceLoader` can discover it without consumer code calling `new` on that class directly.

```mermaid
flowchart TD
    APP["com.example.format.app\nConsumer"] -->|uses| SPI["com.example.format.api\nTextFormatter"]
    PLAIN["com.example.format.plain\nPlainFormatter"] -->|provides| SPI
    UPPER["com.example.format.upper\nUpperFormatter"] -->|provides| SPI
    APP -. "ServiceLoader discovers" .-> PLAIN
    APP -. "ServiceLoader discovers" .-> UPPER
```

**ServiceLoader is a service discovery and instantiation mechanism**, not a full dependency injection container: it does not automatically manage arbitrary dependencies, business lifecycles, or isolation for untrusted plugins.

## 2. `requires`, `exports`, `uses`, and `provides` do different jobs

These directives all live in `module-info.java`, but they are not interchangeable.

| Directive | Purpose | Example |
|---|---|---|
| `requires` | Declares a module dependency to read packages/types exposed by another module | `requires com.example.format.api;` |
| `exports` | Exposes a package so other modules can access `public` types in that package | `exports com.example.format.spi;` |
| `uses` | Declares that this module **consumes** a service and has permission to discover providers | `uses com.example.format.spi.TextFormatter;` |
| `provides ... with ...` | Declares that this module **provides** a service via one or more providers | `provides ...TextFormatter with ...PlainFormatter;` |
| `opens` | Allows reflective access per JPMS rules | Not needed solely for `ServiceLoader` to invoke properly registered providers |

A common misconception is thinking the consumer must write `requires com.example.format.plain;` in order to use the provider. **That is unnecessary**: the consumer only depends on the module containing `TextFormatter`; finding providers is handled by `ServiceLoader` and module resolution.

Conversely, a provider usually writes `requires com.example.format.api;` to implement and reference the service type. A module with `provides` must contain the declared provider within **that same module**; it cannot point to an implementation belonging to another module.

### Distinguishing three dependency levels

1. **Compile-time dependency**: both the app module and plugin modules need the `TextFormatter` contract.
2. **Service-use dependency**: the app module declares `uses TextFormatter`; this is not a direct `requires` on plugins.
3. **Runtime configuration**: providers must actually be present and **resolved** in the module layer (or appropriately configured on the class path); merely placing an arbitrary JAR on disk does not make the provider available.

## 3. Example structure: 4 named modules

We will build a minimal application with four modules:

| Module | Responsibility |
|---|---|
| `com.example.format.api` | Publishes the `TextFormatter` SPI |
| `com.example.format.plain` | Provider that keeps content unchanged |
| `com.example.format.upper` | Provider that converts content to uppercase |
| `com.example.format.app` | Consumer that finds and runs formatters |

Source directory layout (each module has its own `module-info.java`):

```text
src/
├── com.example.format.api/
│   ├── module-info.java
│   └── com/example/format/spi/TextFormatter.java
├── com.example.format.plain/
│   ├── module-info.java
│   └── com/example/format/plain/PlainFormatter.java
├── com.example.format.upper/
│   ├── module-info.java
│   └── com/example/format/upper/UpperFormatter.java
└── com.example.format.app/
    ├── module-info.java
    └── com/example/format/app/Main.java
```

Module and package names in this lesson are examples only. Keep them **consistent across module declarations, `package` statements in source, and `javac`/`java` commands**.

### 3.1. API module publishing the service contract

File `src/com.example.format.api/module-info.java`:

```java
module com.example.format.api {
    exports com.example.format.spi;
}
```

File `src/com.example.format.api/com/example/format/spi/TextFormatter.java`:

```java
package com.example.format.spi;

public interface TextFormatter {
    String id();
    String format(String input);
}
```

`exports com.example.format.spi` lets providers and the app reference `TextFormatter` directly. The API only describes behavior; it has no constructor of a concrete formatter and contains no logic registering implementations.

The `id()` method provides a business identifier so consumers can select a provider by configuration. Do not use the discovery order of providers as an identifier name.

### 3.2. First provider module: `PlainFormatter`

File `src/com.example.format.plain/module-info.java`:

```java
module com.example.format.plain {
    requires com.example.format.api;

    provides com.example.format.spi.TextFormatter
        with com.example.format.plain.PlainFormatter;
}
```

File `src/com.example.format.plain/com/example/format/plain/PlainFormatter.java`:

```java
package com.example.format.plain;

import com.example.format.spi.TextFormatter;
import java.util.Objects;

public final class PlainFormatter implements TextFormatter {
    public PlainFormatter() {
    }

    @Override
    public String id() {
        return "plain";
    }

    @Override
    public String format(String input) {
        return Objects.requireNonNull(input, "input");
    }
}
```

`provides TextFormatter with PlainFormatter` registers the provider with JPMS. Here `PlainFormatter` is a `public` class, **implements** the service interface, and has a **public no-argument constructor**. This is the constructor-based provider pattern (*provider constructor*).

Notice `module-info.java` **does not `exports com.example.format.plain;`**. The purpose of SPI is for consumers to invoke via `TextFormatter`; there is no need to expose the implementation package. `ServiceLoader` can still instantiate properly declared providers without adding `opens` just to make it work.

### 3.3. Second provider module: `UpperFormatter`

File `src/com.example.format.upper/module-info.java`:

```java
module com.example.format.upper {
    requires com.example.format.api;

    provides com.example.format.spi.TextFormatter
        with com.example.format.upper.UpperFormatter;
}
```

File `src/com.example.format.upper/com/example/format/upper/UpperFormatter.java`:

```java
package com.example.format.upper;

import com.example.format.spi.TextFormatter;
import java.util.Locale;
import java.util.Objects;

public final class UpperFormatter implements TextFormatter {
    public UpperFormatter() {
    }

    @Override
    public String id() {
        return "upper";
    }

    @Override
    public String format(String input) {
        return Objects.requireNonNull(input, "input")
                .toUpperCase(Locale.ROOT);
    }
}
```

`Locale.ROOT` makes uppercase conversion independent of the machine's default locale. For content requiring language-specific rules, use the application's appropriate locale; here it simply illustrates distinct providers.

### 3.4. Application module: `uses` and `ServiceLoader`

File `src/com.example.format.app/module-info.java`:

```java
module com.example.format.app {
    requires com.example.format.api;

    uses com.example.format.spi.TextFormatter;
}
```

File `src/com.example.format.app/com/example/format/app/Main.java`:

```java
package com.example.format.app;

import com.example.format.spi.TextFormatter;
import java.util.Comparator;
import java.util.List;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        List<TextFormatter> formatters = ServiceLoader
                .load(TextFormatter.class)
                .stream()
                .map(ServiceLoader.Provider::get)
                .sorted(Comparator.comparing(TextFormatter::id))
                .toList();

        if (formatters.isEmpty()) {
            throw new IllegalStateException(
                    "Không tìm thấy provider TextFormatter");
        }

        for (TextFormatter formatter : formatters) {
            System.out.println(formatter.id() + " -> "
                    + formatter.format("Java 27"));
        }
    }
}
```

App does not import `PlainFormatter` or `UpperFormatter`. It knows only `TextFormatter` and uses `ServiceLoader` to discover providers. Sorting by `id()` gives a **deterministic** demonstration output; the service loader's discovery order is not a reliable priority mechanism.

### Note on example integrity

These four modules are **four separate compilation units**, not four classes mixed into one `.java` file. Each code sample must be saved with the matching `package` and location shown in the directory tree. With modularized sources, the run command must specify `--module-path` and select the main module by exact name.

## 4. Compiling and running the multi-module example with JDK 27

The commands below assume you have created the full `src/` tree from section 3, are standing at the example root directory, and have JDK 27 in `PATH`. The syntax uses standard `javac` and `java` commands without relying on Gradle or Maven.

### Compiling with module source path

Create the output directory once:

```text
mkdir out
```

Then compile all four modules together:

```bash
javac --module-source-path src -d out -m com.example.format.api,com.example.format.plain,com.example.format.upper,com.example.format.app
```

`--module-source-path src` tells the compiler that each direct subdirectory of `src` corresponds to a named module. `-m` selects the modules to compile; `-d out` creates output organized by module name.

After compiling, the directory tree will contain module directories with `module-info.class`:

```text
out/
├── com.example.format.api/
├── com.example.format.plain/
├── com.example.format.upper/
└── com.example.format.app/
```

**If using Windows PowerShell**, `mkdir out` and the `javac` command above still work as shown. There is no need for `*.java` globbing syntax or OS-specific file-search commands.

### Running the consumer and adding providers to the resolved module set

```bash
java --module-path out --add-modules com.example.format.plain,com.example.format.upper --module com.example.format.app/com.example.format.app.Main
```

In this command:

- `--module-path out` specifies where to find compiled named modules.
- `--module com.example.format.app/com.example.format.app.Main` identifies the module and main class.
- `--add-modules com.example.format.plain,com.example.format.upper` **explicitly** brings both plugins into the resolved module set for the example, without relying on assuming every JAR on the module path is loaded.

Expected output:

```text
plain -> Java 27
upper -> JAVA 27
```

The fact that app declares no `requires` on the two providers is **intentional**. During normal execution, the Java module resolver can also bring providers into the configuration via *service binding*, yet explicitly listing providers in this exercise helps control exactly which modules are present. In real applications, clearly decide the strategy for selecting provider modules at launch/build time.

### Inspecting module resolution

You can add `--show-module-resolution` to view resolved modules and dependency/service links at runtime:

```bash
java --show-module-resolution --module-path out --add-modules com.example.format.plain,com.example.format.upper --module com.example.format.app/com.example.format.app.Main
```

The output lines depend on module graph contents and JDK version. This tool is useful when `ServiceLoader` fails to find a provider even though you placed code or JARs on the module path.

## 5. Role of `uses` and `provides` in the discovery mechanism

The same service type appears in **three different module descriptors**, yet its role in each place is distinct:

**API module:**

```java
module com.example.format.api {
    exports com.example.format.spi;
}
```

**Consumer module:**

```java
module com.example.format.app {
    requires com.example.format.api;
    uses com.example.format.spi.TextFormatter;
}
```

**Provider module:**

```java
module com.example.format.plain {
    requires com.example.format.api;
    provides com.example.format.spi.TextFormatter
        with com.example.format.plain.PlainFormatter;
}
```

This creates an architecture in which **the consumer knows the service interface without needing to know implementations**. Providers know the contract they supply without needing to import the app.

### Constraints on `provides`

Under the Java Language Specification, a valid provider in a named module must obey these core rules:

1. The type in `provides ... with ProviderType` must be **`public`** and a valid top-level or `static` nested type.
2. The provider must be declared in the **same module** containing the `provides` directive.
3. If using a **provider constructor**, the provider class must be a subtype of the service and have a `public` no-argument constructor.
4. If using a **provider method**, the provider type must have a `public static` method named `provider` with no parameters, returning a valid subtype of the service. The provider type itself does not have to implement the interface.
5. You cannot specify two `provides` clauses for the same service in one module, or list duplicate providers in one `with`.
6. The service type must be valid and accessible from the declaring module; do not declare an enum as a service.

**Important:** The provider class **does not need its package exported (`exports`) or opened (`opens`) to consumers**, as long as the provider is properly registered and meets `ServiceLoader` requirements. Opening implementation packages to every module generally forfeits the encapsulation benefits JPMS provides.

### What happens if `uses` is missing?

When code in **an explicit named module** calls `ServiceLoader.load(TextFormatter.class)` without that module declaring `uses TextFormatter`, `ServiceLoader` can throw `ServiceConfigurationError` stating that the module does not declare use of the service.

This is a key difference between merely importing an interface at compile time and declaring service usage in the module descriptor. Adding `requires api` **does not substitute for** `uses SPI`.

## 6. Provider constructor vs. provider factory method

A named module has two current ways to instantiate a service provider.

### Approach A: Provider constructor

The `PlainFormatter` example above implements the service directly:

```java
public final class PlainFormatter implements TextFormatter {
    public PlainFormatter() { }

    @Override
    public String id() { return "plain"; }

    @Override
    public String format(String text) { return text; }
}
```

When a provider needs to be instantiated, `ServiceLoader` can call the **public no-argument constructor**. The constructor should not perform heavy work or unnecessary side effects if enumerating providers can happen during application startup.

### Approach B: Static provider method named `provider`

A named module can also declare a factory class as the provider type:

```java
package com.example.format.factory;

import com.example.format.spi.TextFormatter;
import java.util.Objects;

public final class FormatterFactory {
    private FormatterFactory() {
    }

    public static TextFormatter provider() {
        return new SpecialFormatter();
    }
}

final class SpecialFormatter implements TextFormatter {
    @Override
    public String id() {
        return "special";
    }

    @Override
    public String format(String input) {
        return "[" + Objects.requireNonNull(input, "input") + "]";
    }
}
```

Place this code in `FormatterFactory.java`. `SpecialFormatter` is a package-private class implementing `TextFormatter` inside the same provider module, keeping the implementation package hidden. The provider module's descriptor will have:

```java
provides com.example.format.spi.TextFormatter
    with com.example.format.factory.FormatterFactory;
```

This is an **alternative design variant**, not an addition to the four-module example sources run in section 4. Class `FormatterFactory` is `public`, method `provider()` is `public static`, **takes no parameters**, and returns an object compatible with the service type. The factory class **does not need to implement** `TextFormatter` and does not need a public no-args constructor because `ServiceLoader` uses the factory method.

A provider factory is useful when creating an implementation requires selection logic, internal configuration, or pre-prepared objects. However, do not assume `ServiceLoader` passes dependencies into `provider()`: it **takes no arguments**. If initialization is complex, place that responsibility explicitly inside the factory or a deliberate configuration mechanism.

**Scope of support:** The provider factory method applies to providers declared via `provides` in an **explicit named module**. For providers listed in `META-INF/services` on the class path or belonging to an automatic module, this provider factory method mechanism is not used in the same way.

## 7. `ServiceLoader` discovery, instantiation, and provider caching

`ServiceLoader<S>` implements `Iterable<S>`, so it can be used with `for-each` or `stream()` to discover providers. Providers are **lazily instantiated** when actually requested; merely creating a `ServiceLoader` does not mean all implementations have been instantiated.

### Simple approach: iterate over all

```java
ServiceLoader<TextFormatter> loader =
        ServiceLoader.load(TextFormatter.class);

for (TextFormatter formatter : loader) {
    System.out.println(formatter.id());
}
```

In an explicit named module, the caller must declare the appropriate `uses`. `ServiceLoader.load(Class<S>)` uses the thread context class loader to begin searching; class loader/module layer details can affect the set of discovered providers in applications with complex class-loading architectures.

### `stream()` and `Provider<S>`

`ServiceLoader.stream()` returns `Stream<ServiceLoader.Provider<S>>`, not directly `Stream<S>`.

```java
ServiceLoader<TextFormatter> loader =
        ServiceLoader.load(TextFormatter.class);

List<String> formatterTypes = loader.stream()
        .map(provider -> provider.type().getName())
        .toList();

List<TextFormatter> instances = loader.stream()
        .map(ServiceLoader.Provider::get)
        .toList();
```

- `provider.type()` reports the type published by the service provider; with a provider factory, this may be the **return type** of `provider()` rather than the factory class itself.
- `provider.get()` supplies an instance of the service, invoking the constructor or factory method as needed.
- `stream()` is especially useful when inspecting type metadata before instantiating, though it should not be viewed as guaranteeing that no provider errors can occur.

`Provider.get()` does not necessarily return the same instance across repeated calls in all instantiation styles; whether a factory holds a singleton or creates a new object is the provider's decision.

### Caching, `findFirst()`, and `reload()`

`ServiceLoader` maintains a cache of providers already loaded during traversal. Subsequent calls to `iterator()` or `stream()` on the **same loader** yield cached providers first before searching for undiscovered ones.

```java
ServiceLoader<TextFormatter> loader =
        ServiceLoader.load(TextFormatter.class);

var maybeFirst = loader.findFirst(); // Optional<TextFormatter>
loader.reload();                     // clears current cache
```

- `findFirst()` merely retrieves the first provider in discovery order, **not** the "best provider."
- `reload()` clears the cache so the loader can re-run discovery/instantiation under the current class loader and module layer context.
- After `reload()`, any in-use iterators/streams should not continue to be used; some cases can throw `ConcurrentModificationException`.
- `ServiceLoader` is **not thread-safe**; do not access or call `reload()` concurrently on the same instance without proper synchronization.

**`reload()` is not hot deployment:** Copying a new JAR into the module path directory after the JVM has started **does not add that module to the boot layer**. True dynamic plugin loading requires a module layer/class loader strategy, restarting, or a dedicated plugin mechanism designed for load/unload lifecycles.

## 8. Choosing the right provider without relying on discovery order

A real application typically has configuration such as `formatter=upper`. **Do not use `findFirst()` to guess the right choice**, because provider ordering across multiple modules or module layers is not guaranteed to be identical across environments.

Provide a stable identifier on the SPI (`id()` in the example), look up providers by configuration, check for duplicates, and report meaningful errors:

```java
import com.example.format.spi.TextFormatter;
import java.util.HashMap;
import java.util.Map;
import java.util.ServiceLoader;

static TextFormatter chooseFormatter(String requestedId) {
    Map<String, TextFormatter> byId = new HashMap<>();

    for (TextFormatter formatter :
            ServiceLoader.load(TextFormatter.class)) {
        TextFormatter previous =
                byId.putIfAbsent(formatter.id(), formatter);

        if (previous != null) {
            throw new IllegalStateException(
                    "Trùng formatter id: " + formatter.id());
        }
    }

    TextFormatter selected = byId.get(requestedId);
    if (selected == null) {
        throw new IllegalArgumentException(
                "Không hỗ trợ formatter id: " + requestedId);
    }
    return selected;
}
```

Place this method inside a class belonging to a **module that declares `uses TextFormatter`**. The snippet illustrates a standalone helper method, not a complete Java file. Building the `id -> provider` map should be extracted into a registry class with an appropriate lifecycle if the application performs frequent lookups.

Other design options:

- **Fail fast:** if a required provider is missing, fail at startup.
- **Explicit default:** if no configuration is provided, use a defined default `id` rather than relying on `ServiceLoader` ordering.
- **Multiple providers processing together:** collect into a list and apply according to an intentional rule.
- **Priority by capability:** expose an API describing capability/version rather than using Java class names or JAR locations as rules.

If the system needs priority levels, store them in an explicit typed contract and handle conflicts. **Registration order is not a business priority policy.**

## 9. Packaging each module into a modular JAR

Section 4 ran from **exploded modules** (class directories). When distributing libraries or plugins, each module can be packaged into a **modular JAR** containing `module-info.class`.

Create the output directory:

```text
mkdir mlib
```

Then build each JAR from its compiled module directory:

```bash
jar --create --file mlib/com.example.format.api.jar -C out/com.example.format.api .
jar --create --file mlib/com.example.format.plain.jar -C out/com.example.format.plain .
jar --create --file mlib/com.example.format.upper.jar -C out/com.example.format.upper .
jar --create --file mlib/com.example.format.app.jar -C out/com.example.format.app .
```

The resulting JARs look like:

```text
mlib/
├── com.example.format.api.jar
├── com.example.format.plain.jar
├── com.example.format.upper.jar
└── com.example.format.app.jar
```

Inspect the packaged provider's descriptor:

```bash
jar --describe-module --file mlib/com.example.format.plain.jar
```

The output will show the module name, `requires`, and `provides` (formatting depends on tool version). To view the full dependency graph, you can use `jdeps` or `java --show-module-resolution` depending on your diagnostic goal.

Run from the modular JARs:

```bash
java --module-path mlib --add-modules com.example.format.plain,com.example.format.upper --module com.example.format.app/com.example.format.app.Main
```

The expected output remains:

```text
plain -> Java 27
upper -> JAVA 27
```

**Two important packaging rules:**

1. Having JARs on `--module-path` **does not mean** their modules are all resolved. Ensure provider modules participate in the runtime module configuration, such as adding them to `--add-modules` or using appropriate service binding.
2. A module providing a provider **does not need to export its implementation package** just so `ServiceLoader` can instantiate it. Export only packages that are genuinely public API.

In multi-module projects using Maven/Gradle, build tools can automate compilation and packaging, while the `module-info.java` contracts stay the same.

## 10. When packaging JARs on the class path: `META-INF/services`

In the Java ecosystem, some third-party libraries are still distributed as JARs on the **class path**. `ServiceLoader` supports declaring providers through a configuration file. This mechanism is still **supported** for interoperability with class-path libraries, though it should not be confused with `provides` in explicit named modules.

Path inside the JAR:

```text
META-INF/services/com.example.format.spi.TextFormatter
```

Configuration file contents (UTF-8):

```text
com.example.format.plain.PlainFormatter
com.example.format.upper.UpperFormatter
```

Each line is the fully qualified binary name of a provider class; blank lines and comments starting with `#` are supported. Provider classes must be accessible via the class loader in use, implement the right service type, and have a **public no-argument constructor** under class-path provider rules.

Points to distinguish:

| Named modular JAR | JAR on class path |
|---|---|
| Contains `module-info.class` | Typically has no explicit module descriptor |
| Registered via `provides Service with Provider` in `module-info.java` | Registered via `META-INF/services/<service-binary-name>` |
| Explicit named-module consumer declares `uses Service` | Code in unnamed module has no `module-info.java` |
| Provider can use a public constructor or `public static provider()` per named-module rules | Class-path provider config uses a public no-args constructor, **not** a named-module provider method |
| Has strong encapsulation via `exports`/`opens` | Lacks JPMS named-module strong encapsulation |

In Java 27, **both service deployment approaches remain current**. When building a modular system from scratch, `provides`/`uses` generally fits JPMS best. When integrating class-path libraries, `META-INF/services` enables compatibility, though you must check how class loaders, the module path, and unnamed modules interact.

**Automatic modules** are an intermediate case: a JAR without an explicit descriptor placed on the module path can be treated as an automatic module. Service providers of an automatic module rely on the corresponding JAR/class-path service configuration and do not support declaring a provider factory method via `provides` like an explicit named module. For new libraries with strict encapsulation requirements, consider shipping an explicit modular JAR.

## 11. `jlink` and the role of service binding when packaging runtimes

A modular application can be packaged into a **custom runtime image** using `jlink`. When building an image, note that a module declaring `uses` does not mean every provider is **automatically included in the image**.

Example (assuming valid modular JARs are in `mlib` and `jlink` comes from JDK 27):

**Option 1 — List the providers to package explicitly:**

```bash
jlink --module-path mlib --add-modules com.example.format.app,com.example.format.plain,com.example.format.upper --output format-runtime
```

**Option 2 — Let `jlink` pull in providers via service binding:**

```bash
jlink --module-path mlib --add-modules com.example.format.app --bind-services --output format-runtime-bound
```

`--bind-services` allows `jlink` to pull in modules providing services used by resolved modules, along with their dependencies. It **can** make the image include more modules than expected. If the goal is packaging only a pre-approved set of plugins, listing them explicitly is usually easier to control.

Note that `jlink` does not necessarily perform service binding by default like a normal `java` invocation. Thus an application that finds providers when run on the full JDK may miss providers in a trimmed image if they were not included at link time.

You can inspect packaged modules:

```bash
format-runtime/bin/java --list-modules
```

On Windows, the executable path is written `format-runtime\bin\java.exe`. The two `jlink` commands are two options producing **two different output directories**, not sequential commands updating the same image.

**Deployment note:** Image creation can depend on the JDK module path, supported JAR/module forms, and provider/toolchain constraints. When distributing a runtime image, you are responsible for rebuilding the image when security updates or plugin changes occur.

## 12. `ModuleLayer` and dynamically loaded plugins: advanced extensibility

`ServiceLoader.load(TextFormatter.class)` in our example operates within the current class loader/module layer configuration. For plugins that must be loaded **after the application has started**, you cannot simply copy a JAR into a folder, call `reload()`, and expect the new module to appear in the boot layer.

An advanced plugin architecture can:

1. Receive new JARs through a vetting, verification, and approval workflow.
2. Use `ModuleFinder` and `Configuration` to resolve a new module graph.
3. Create a child **`ModuleLayer`** with an appropriate class loader.
4. Look up providers via `ServiceLoader.load(layer, TextFormatter.class)`.
5. Manage lifecycle, resources, versions, and releasing the layer/class loader when no longer needed.

This is an **advanced architectural problem**, not just a `ServiceLoader` overload. Defining layers, readability edges, class loaders, and type visibility must be designed carefully; in particular, the service type must be resolved consistently between consumer and provider.

`ServiceLoader.load(ModuleLayer layer, Class<S> service)` searches for providers in the specified layer and its parent layers per contract. It **does not** search for providers in unnamed modules on the class path via this overload.

If the application does not truly require dynamically loaded plugins, **restarting after updating the module set** is usually much simpler than building a runtime layer management system.

## 13. Handling `ServiceConfigurationError` and missing-provider policies

`ServiceLoader` can fail not only on `load`, but also **during iteration** or **when retrieving an instance**. For example:

- A declared provider class cannot be loaded.
- The provider lacks a valid public no-args constructor when constructor instantiation is required.
- The provider factory method has the wrong signature, returns `null`, or throws an exception during instantiation.
- A `META-INF/services` configuration is invalid or the listed class is incompatible with the service.
- Code in an explicit named module calls service loading without declaring an appropriate `uses`.

These situations can be reported with **`ServiceConfigurationError`**, a subtype of `Error`, **not** `IOException` or `RuntimeException`. Because configuration errors may arise only after iteration begins, merely wrapping `ServiceLoader.load(...)` in a `try` block is insufficient to control failures at initialization boundaries.

Example at an application startup boundary:

```java
import com.example.format.spi.TextFormatter;
import java.util.ArrayList;
import java.util.List;
import java.util.ServiceConfigurationError;
import java.util.ServiceLoader;

static List<TextFormatter> loadFormatters() {
    try {
        List<TextFormatter> found = new ArrayList<>();

        for (TextFormatter formatter :
                ServiceLoader.load(TextFormatter.class)) {
            found.add(formatter);
        }

        if (found.isEmpty()) {
            throw new IllegalStateException(
                    "Không có TextFormatter provider được cấu hình");
        }
        return List.copyOf(found);
    } catch (ServiceConfigurationError error) {
        throw new IllegalStateException(
                "Cấu hình plugin TextFormatter không hợp lệ", error);
    }
}
```

This illustrative method must be placed in a class belonging to a module with `uses TextFormatter`. Turning `ServiceConfigurationError` into a startup failure with a clear message is an application policy decision, not a recommendation to catch and silently ignore broken providers.

### No provider vs. broken provider

- **No provider:** iteration may yield an empty list; choose to fail, apply an intentional fallback, or disable the feature.
- **Declared provider fails to load/instantiate:** `ServiceConfigurationError` may be thrown; do not casually treat this as "no plugins installed."
- **Provider instantiates successfully but produces wrong output:** this is a business-logic or implementation-contract bug, requiring separate testing and observability.

If a system has multiple plugins and wants to continue past a broken provider, skipping errors must be designed very carefully, with logging, metrics, and compatibility policies; do not assume every `ServiceLoader` error can be safely recovered from.

## 14. Plugin architecture is not a security sandbox

JPMS excels at **API encapsulation and readability control** between named modules. However, just because an implementation package is not exported via `exports` does not mean a third-party plugin runs inside an **OS-privilege-isolated sandbox**.

Provider code runs inside the application's JVM, can perform I/O, spawn threads, consume CPU/memory, and interact with APIs it can access. Therefore:

1. Load plugins only from trusted sources with an approval and version-management process.
2. Use minimal, clear SPI contracts; do not pass sensitive data to plugins unnecessarily.
3. Validate inputs/outputs across the boundary between consumer and provider.
4. Monitor processing times, errors, resource usage, and dependencies loaded by plugins.
5. If you must run **untrusted** code, consider **isolation via processes/containers or OS security mechanisms**, rather than treating `ServiceLoader` and `module-info.java` as a sandbox.

**Encapsulation** protects code and API boundaries; it does not replace operational risk management when letting external code execute inside the same JVM.

## 15. Common configuration errors and diagnosis

| Symptom | Common cause | How to check |
|---|---|---|
| `ServiceLoader` finds no providers | Provider module unresolved or service config missing | Check `--module-path`, `--add-modules`, `--show-module-resolution`, and `provides` |
| Compiler cannot see `TextFormatter` | Missing `requires` on API module or API package missing `exports` | Check both descriptor and `package` |
| `ServiceConfigurationError` reports missing `uses` | Caller in explicit named module has not declared service use | Add `uses <service-type>;` to the module calling `ServiceLoader` |
| Provider fails to instantiate | Wrong constructor/factory or throws exception | Check `public`, return type, `provider()` method, and cause logs |
| Provider has `provides` yet app still fails to run | Module graph/module path incorrect, provider fails on load | Use `jar --describe-module` and `--show-module-resolution` |
| Plugin order varies across runs | No global ordering is guaranteed | Select by `id`/config, not iteration position |
| New JAR added to folder is unseen by `reload()` | New module does not automatically join an already resolved layer | Restart or design a dynamic loading layer |
| Provider runs on full JDK yet is missing in `jlink` image | Image lacks the provider module | Add provider to `--add-modules` or evaluate `--bind-services` |
| App module has to import concrete implementations | SPI/registration contract not decoupled properly | Import only the service interface; keep implementations in plugin modules |
| Class-path library has `META-INF/services` yet is not found | Wrong service filename, wrong class name, or class loader cannot see resource | Check UTF-8, resource path, and provider loadability |

### Four-step diagnostic workflow

1. **Module descriptors:** correct `uses` on consumer; correct `provides` on provider; correct `exports` on API module.
2. **Packaging:** verify each JAR contains `module-info.class` and required classes/resources; inspect with `jar --describe-module`.
3. **Resolution:** use `java --show-module-resolution` and confirm the plugin is actually in the module graph.
4. **Runtime:** place error handling at load/iteration boundaries, log stack traces and module/provider identities; inspect provider-selection logic, duplicate IDs, and instantiation.

Do not reflexively open `exports`/`opens` on whole modules if the real root cause is that the provider module was never resolved.

## 16. Testing service binding by contract

Because providers are loaded from runtime configuration, you must test **both the API and the packaging/launch configuration**. Unit testing an isolated provider class will not catch missing `provides` or `uses` declarations.

| Scenario | Expectation |
|---|---|
| Both plain and upper providers present | `ServiceLoader` finds two providers with matching `id`s |
| Selecting `id = "upper"` | Output is converted to uppercase using `Locale.ROOT` |
| No providers resolved | App raises the "no provider" policy error |
| Two providers declare duplicate `id` | Registry detects configuration error |
| Provider lacks public no-args constructor and has no valid provider method | Fails to instantiate; may throw `ServiceConfigurationError` |
| Consumer lacks `uses` in explicit named module | `ServiceLoader` reports configuration error |
| Provider module does not export implementation package | Provider still works via declared SPI |
| Packaged as modular JARs and run from `--module-path` | Results match exploded modules |
| Custom image built without providers | Behavior when providers are missing in image is verified |
| Calling `reload()` after providers were loaded | Loader cache is cleared; do not assume new modules resolve automatically |

A simple pure-logic check on a loaded provider:

```java
TextFormatter formatter = chooseFormatter("upper");
String output = formatter.format("Java 27");

if (!"JAVA 27".equals(output)) {
    throw new AssertionError("Uppercase provider returned wrong output");
}
```

Here `chooseFormatter` is the helper defined in section 8. For integration testing, run the application using the exact module path/JAR configuration matching deployment, rather than only calling `new UpperFormatter()` directly.

**Note:** The test examples above are illustrative. The step authoring this content has not run a Content QA pass or executed the project's Gradle/build; verifying the release environment belongs to a separate testing process.

## 17. SPI/plugin design checklist in Java 27

- [ ] Does the service interface have a clear name, purpose, and contract stable enough for external providers to implement?
- [ ] Does the API module export only the necessary public packages?
- [ ] Does the consumer only `requires` the API and `uses` the service, without importing concrete implementations?
- [ ] Does each provider module declare `requires` on the API and `provides ... with ...` appropriately?
- [ ] Does the provider have a valid public no-args constructor or `public static` no-args `provider()` method?
- [ ] Can implementation packages remain unexported to protect encapsulation?
- [ ] Are providers included in the module graph/runtime image, rather than merely sitting on disk?
- [ ] Is there a policy for zero providers, multiple providers, or duplicate `id`s?
- [ ] Is selection independent of discovery order for defaults or priority?
- [ ] Is `ServiceConfigurationError` handled at the application boundary with diagnostic details?
- [ ] Is it understood that `reload()` does not load a new named module into the boot layer?
- [ ] Has plugin code trustworthiness been evaluated without treating JPMS as a sandbox?
- [ ] Tested with exploded modules, modular JARs, and (if used) custom runtime images?

## 18. Practice exercises

**Exercise 1 — Add a new provider.** Add module `com.example.format.bracket` with an implementation wrapping text in square brackets, e.g., `"Java 27" -> "[Java 27]"`. Register via `provides`, compile with the module source path, and add the new module to `--add-modules`. The app should print an extra line without importing the implementation class.

**Exercise 2 — Select provider by configuration.** Replace the version that prints all providers with one accepting an `id` from command-line arguments, e.g., `upper`. Reject unknown `id`s and detect duplicate `id`s; do not pick a default with `findFirst()`.

**Exercise 3 — Test missing `uses`.** Remove `uses com.example.format.spi.TextFormatter;` from the app module, recompile/rerun, and record the error. Restore `uses` and explain why `requires com.example.format.api;` alone is insufficient.

**Exercise 4 — Provider factory.** Write another provider module having `public static TextFormatter provider()` inside a `public` factory class, without using a public factory constructor. Verify `ServiceLoader` returns an appropriate instance.

**Exercise 5 — Package JARs.** Use `jar --create` to package all four modules, inspect with `jar --describe-module`, and run the application via `--module-path mlib`. Intentionally omit one provider from `--add-modules`, observe the module graph, and compare with service binding at launch.

**Exercise 6 — Custom runtime image.** Build two images with `jlink`: one explicitly listing provider modules and one using `--bind-services`. Check `--list-modules` and compare which providers can be loaded. Do not assume both images have the same size.

**Exercise 7 — Risk analysis.** Describe a plugin that receives sensitive data and makes an outbound HTTP call. Explain why `exports`/`provides` cannot prevent all such behavior and propose appropriate review/isolation policies.

## 19. Official references

- [Java SE 27 — `java.util.ServiceLoader`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.html): SPI/providers, lazy loading, `load`, `stream`, `findFirst`, `reload`, and configuration errors.
- [Java SE 27 — `ServiceLoader.Provider<S>`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.Provider.html): `type()` and `get()` on the provider handle.
- [Java Language Specification, Java SE 27 — Chapter 7: Packages and Modules](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html): module declarations, `requires`, `exports`, `uses`, and `provides`.
- [Java SE 27 — `java.lang.ModuleLayer`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ModuleLayer.html): module sets in layers and dynamic layer architecture.
- [Java SE 27 — `java.lang.module.ModuleFinder`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleFinder.html): locating modules to build configurations.
- [Java SE 27 — `java.lang.module.Configuration`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/Configuration.html): module graphs, resolution, and service binding.
- [JDK 27 — `jar` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html): creating and inspecting modular JARs.
- [JDK 27 — `jlink` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): runtime images, `--add-modules`, and `--bind-services`.

**Conclusion:** In Java 27 extensible architectures, `ServiceLoader` connects **a stable contract** with **multiple providers declared in separate modules**. `uses` states who consumes the service; `provides ... with ...` states who supplies it; `requires`/`exports` maintain module-level API accessibility. A reliable plugin system also requires controlling module resolution, JAR/runtime packaging, configuration-based provider selection, error handling, lifecycle, and security. Those parts determine whether the extension mechanism works reliably beyond simple examples.
