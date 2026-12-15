# Service Discovery with `ServiceLoader` in the Java Module System

`ServiceLoader` is Java's standard API for locating and loading implementations of a service at runtime. In JPMS, this mechanism integrates with module descriptors: the consuming module declares `uses`, and the providing module declares `provides ... with ...`. As a result, an application can consume a shared API contract without depending directly on each implementation module.

This model fits plugins, drivers, format converters, storage backends, processors, and replaceable components. The application module knows only the service interface; provider modules can be added, replaced, or packaged separately as long as they conform to the contract.

## 1. Components of a Service

A service design typically has three roles:

1. **Service API:** a public interface or abstract class describing the contract that implementations must follow.
2. **Service provider:** a class that implements the contract and is registered in the module descriptor.
3. **Service consumer:** a module that locates providers and uses them via the `ServiceLoader` API.

Example with a greeting service:

```text
com.acme.greeter.api
    └── com.acme.greeter.api.Greeter

com.acme.greeter.provider
    └── com.acme.greeter.provider.FriendlyGreeter

com.acme.app
    └── com.acme.app.Main
```

The API module defines the `Greeter` type. The provider module implements that type. The application module depends only on the API and requests the `Greeter` service; it does not need to know the class name `FriendlyGreeter`.

## 2. Declaring the Consumer with `uses`

A module that calls `ServiceLoader` must declare the service it uses in `module-info.java`:

```java
module com.acme.app {
    requires com.acme.greeter.api;
    uses com.acme.greeter.api.Greeter;
}
```

`requires` establishes readability to the module containing the service type so the consumer can compile and reference `Greeter`. `uses` declares that the module needs to locate implementations of that service at runtime.

For a named module, omitting `uses` can cause `ServiceLoader` to throw `ServiceConfigurationError` when attempting to create or iterate the service loader. `uses` does not add a direct dependency on the provider module and does not by itself make the provider part of the module graph.

A module can declare multiple `uses` directives, one for each service type. A single service type can also be used by multiple consumer modules.

## 3. Registering a Provider with `provides ... with ...`

The module containing the implementation declares the provider in `module-info.java`:

```java
module com.acme.greeter.provider {
    requires com.acme.greeter.api;
    provides com.acme.greeter.api.Greeter
        with com.acme.greeter.provider.FriendlyGreeter;
}
```

Meaning:

- `requires com.acme.greeter.api` allows the provider to read and implement the service interface.
- `provides` specifies the service type that the module supplies.
- `with` lists one or more provider classes in that module.

A constructor-style provider class must be `public` and have a `public` no-argument constructor. Java also supports a provider method: a provider class may declare a `public static` method named `provider` with no parameters that returns an implementation compatible with the service type. This is useful when creating the implementation requires a factory or when the implementation type should not be instantiated directly by consumers.

The package containing the provider class does not need to be `exports`. `ServiceLoader` can load a provider registered by the module descriptor without turning the implementation package into public API. This keeps implementation details encapsulated inside the module.

## 4. Service API and Provider Class

The service type should be a small, stable contract that does not depend on concrete implementation classes. Example:

```java
package com.acme.greeter.api;

public interface Greeter {
    String greet(String name);
}
```

The API module must export the package containing the interface so consumers and providers can read the public type:

```java
module com.acme.greeter.api {
    exports com.acme.greeter.api;
}
```

The provider implements the contract:

```java
package com.acme.greeter.provider;

import com.acme.greeter.api.Greeter;

public final class FriendlyGreeter implements Greeter {
    public FriendlyGreeter() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

The provider module only needs to `requires` the API module and declare `provides` for the service. There is no need to export the `com.acme.greeter.provider` package unless another public API requires that package.

## 5. Finding Providers with `ServiceLoader`

A consumer can find the first provider as follows:

```java
package com.acme.app;

import com.acme.greeter.api.Greeter;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader.load(Greeter.class)
                .findFirst()
                .ifPresentOrElse(
                        greeter -> System.out.println(greeter.greet("Ada")),
                        () -> System.out.println("No Greeter provider found"));
    }
}
```

`ServiceLoader.load(Greeter.class)` creates a loader for the service type. `findFirst()` locates the first provider; the result is an `Optional`, so the program must decide what to do when no provider is present.

Other ways to iterate:

```java
for (Greeter greeter : ServiceLoader.load(Greeter.class)) {
    System.out.println(greeter.greet("Ada"));
}
```

Or use `stream()` to work with provider metadata before creating an instance:

```java
ServiceLoader.load(Greeter.class)
        .stream()
        .forEach(provider -> {
            System.out.println(provider.type().getName());
            Greeter greeter = provider.get();
            System.out.println(greeter.greet("Ada"));
        });
```

`ServiceLoader` loads and instantiates providers on demand during iteration. `Provider.type()` lets you inspect the provider type before calling `Provider.get()` to create an instance. Do not assume all providers are instantiated immediately upon calling `ServiceLoader.load(...)`.

## 6. How JPMS Finds Providers at Startup

In named modules, providers are registered via `provides` in the module descriptor. When the consumer module is a root and declares `uses`, module resolution with service binding searches for matching provider modules on the module path and adds them to the module graph.

Because of this, the consumer does not need to declare `requires com.acme.greeter.provider` just to locate the service. The provider module can be bound into the graph through service binding while the application's direct dependency remains the service API.

Conceptual flow:

```text
com.acme.app
    | requires
    v
com.acme.greeter.api
    ^
    | requires
com.acme.greeter.provider

com.acme.app -- uses Greeter
com.acme.greeter.provider -- provides Greeter with FriendlyGreeter
```

To observe the resolver, you can run:

```shell
java --show-module-resolution --module-path out -m com.acme.app/com.acme.app.Main
```

In the output, a line such as `com.acme.app binds com.acme.greeter.provider` indicates that the provider module was bound via service binding. The output may also contain many bind lines for system services provided by the JDK.

## 7. Complete Example with Three Named Modules

The following example consists of an API, a provider, and an application. The provider package is not exported; the application declares only `requires` on the API and `uses` for the service.

Source structure:

```text
workspace/
└── src/
    ├── com.acme.greeter.api/
    │   ├── module-info.java
    │   └── com/acme/greeter/api/Greeter.java
    ├── com.acme.greeter.provider/
    │   ├── module-info.java
    │   └── com/acme/greeter/provider/FriendlyGreeter.java
    └── com.acme.app/
        ├── module-info.java
        └── com/acme/app/Main.java
```

**1. `src/com.acme.greeter.api/module-info.java`:**

```java
module com.acme.greeter.api {
    exports com.acme.greeter.api;
}
```

**2. `src/com.acme.greeter.api/com/acme/greeter/api/Greeter.java`:**

```java
package com.acme.greeter.api;

public interface Greeter {
    String greet(String name);
}
```

**3. `src/com.acme.greeter.provider/module-info.java`:**

```java
module com.acme.greeter.provider {
    requires com.acme.greeter.api;
    provides com.acme.greeter.api.Greeter
        with com.acme.greeter.provider.FriendlyGreeter;
}
```

**4. `src/com.acme.greeter.provider/com/acme/greeter/provider/FriendlyGreeter.java`:**

```java
package com.acme.greeter.provider;

import com.acme.greeter.api.Greeter;

public final class FriendlyGreeter implements Greeter {
    public FriendlyGreeter() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
```

**5. `src/com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires com.acme.greeter.api;
    uses com.acme.greeter.api.Greeter;
}
```

**6. `src/com.acme.app/com/acme/app/Main.java`:**

```java
package com.acme.app;

import com.acme.greeter.api.Greeter;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader.load(Greeter.class)
                .findFirst()
                .ifPresentOrElse(
                        greeter -> System.out.println(greeter.greet("Ada")),
                        () -> System.out.println("No Greeter provider found"));
    }
}
```

### Compiling

Run from the `workspace/` directory using JDK 17 or later:

```shell
javac --module-source-path src -d out -m com.acme.greeter.api,com.acme.greeter.provider,com.acme.app
```

This command compiles the three modules into `out/`. `com.acme.app` does not declare `requires com.acme.greeter.provider`; the provider is found via service binding.

### Running

```shell
java --module-path out -m com.acme.app/com.acme.app.Main
```

Stdout:

```text
Hello, Ada!
```

The example was compiled and run on JDK 24.0.2. The provider module is bound into the graph by the resolver thanks to `uses`/`provides`, even though the consumer declares no direct dependency on the provider module.

## 8. Multiple Providers and Implementation Selection

A service can have multiple providers. A provider module can register multiple classes in the same directive:

```java
provides com.acme.greeter.api.Greeter with
        com.acme.greeter.provider.FriendlyGreeter,
        com.acme.greeter.provider.FormalGreeter;
```

Or multiple distinct modules can each provide the same service. The consumer can iterate over all providers and apply selection rules based on application configuration, environment, capabilities, or custom metadata.

Do not rely on provider discovery order to determine the default implementation. If ordering has business significance, express priority via explicit application metadata or configuration and sort according to that rule.

Example iterating over providers:

```java
ServiceLoader.load(Greeter.class)
        .forEach(greeter -> System.out.println(greeter.greet("Ada")));
```

## 9. Using `ServiceLoader` with a Custom `ModuleLayer`

An application can create custom module layers to load plugins independently from the boot layer. When service providers live in a custom layer, use the overload taking `ModuleLayer`:

```java
ServiceLoader<Greeter> loader =
        ServiceLoader.load(pluginLayer, Greeter.class);
```

This overload searches for providers in the specified layer and its parent layers. It fits plugin architectures with an independent loading lifecycle, where provider modules are resolved into a layer outside the boot layer.

Do not assume `ServiceLoader.load(Greeter.class)` will search providers in every layer created by the application. Pass the right layer when you know which layer owns the providers. When creating the layer, ensure the API module is shared properly with the plugin layer so the service type seen by the consumer and the provider is the exact same type.

## 10. ServiceLoader on the Classpath and Module Path

JPMS module descriptors are the direct way to register providers for named modules:

- Consumer named module: `uses com.acme.greeter.api.Greeter;`.
- Provider named module: `provides com.acme.greeter.api.Greeter with ...;`.

Java still supports provider configuration for applications running on the classpath or libraries that are not explicit named modules using the file `META-INF/services/<fully-qualified-service-name>`. This file contains the fully qualified name of each provider class, one provider per line. This is `ServiceLoader`'s compatibility mechanism; for named modules, prefer declaring `uses` and `provides` in `module-info.java` so the module graph clearly expresses service relationships.

Do not mix the two mechanisms arbitrarily. Determine whether an artifact is a named module or a classpath JAR and use the corresponding registration mechanism.

## 11. Common Errors and Diagnostics

| Problem | Common Cause | Resolution |
|---|---|---|
| No provider found. | Provider module is not on the module path, lacks `provides`, or was not resolved into the layer being searched. | Check the module descriptor, module path, and module layer. |
| `ServiceConfigurationError` stating the consumer does not declare `uses`. | Named module calls `ServiceLoader` without a `uses` directive for the service type. | Add `uses` to the consumer's module descriptor. |
| `ServiceConfigurationError` when creating provider. | Provider class does not satisfy constructor/provider method requirements or provider initialization failed. | Inspect the provider class, public constructor, provider method, and underlying exception. |
| Provider fails to compile. | Provider module does not read the service API module. | Add `requires` to the module containing the service type. |
| Consumer cannot import the service interface. | Package containing the service type is not exported or consumer lacks readability. | Export the package in the API module and declare `requires` in the consumer. |
| Consumer tries to import provider class and fails. | Provider package is not exported; this is usually intentional to hide the implementation. | Consumer should use the service interface; export the provider package only if it is genuinely public API. |
| Providers in plugin layer are not visible. | Using the default loader instead of a loader for the layer containing the provider. | Use `ServiceLoader.load(pluginLayer, ServiceType.class)`. |
| Only one provider seen despite multiple implementations. | Code calls `findFirst()` and stops after the first provider. | Iterate over the iterator/stream if all providers are needed. |
| Error occurs while iterating providers. | Providers are instantiated lazily and errors surface only when an instance is requested. | Inspect the stack trace at `iterator`, `Provider.get()`, or when using the provider. |

`ServiceConfigurationError` is `ServiceLoader`'s configuration/loading error; preserve the nested cause to distinguish missing declarations, missing classes, and errors inside a provider constructor.

## 12. Performance, Lifecycle, and Usage Safety

- **Lazy loading:** providers are discovered and instantiated on demand. Avoid assuming all providers are already created as soon as you obtain `ServiceLoader`.
- **Caching:** a `ServiceLoader` caches loaded providers. Call `reload()` to clear the cache and allow rediscovering providers; this operation does not reinstall modules or modify a module layer.
- **Thread safety:** `ServiceLoader` is not designed for concurrent use from multiple threads without synchronization. If concurrent access is required, manage loader creation/iteration and share providers according to the application's thread-safety policy.
- **Provider side effects:** constructors or provider methods may run when a provider is instantiated. Keep initialization lightweight, avoid global side effects, and release resources properly according to lifecycle.
- **Trusting providers:** provider code runs with the process's privileges. Place only modules/JARs from trusted sources on the module path; `ServiceLoader` is a discovery mechanism, not a security sandbox.
- **Stable contract:** the service API should minimize dependencies on implementations and account for binary compatibility when upgrading API versions.

## 13. Implementation Checklist

- The service type is an interface/abstract class with a clear contract in an exported package.
- The consumer named module declares `requires` on the service API and `uses` with the exact service type.
- The provider module declares `requires` on the service API and `provides ... with ...` with the exact class.
- The provider satisfies the public no-argument constructor requirement or provides a valid provider method.
- The provider package is exported only if consumers genuinely need public API from that package.
- The provider module can be located and resolved in the active module layer.
- Use `ServiceLoader.load(service)` for the default layer; use `ServiceLoader.load(layer, service)` for a specific plugin layer.
- Handle missing providers, multiple providers, and provider instantiation failures.
- Test on the real module path and inspect module resolution when needed.

## References

- [Java API — `ServiceLoader` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/ServiceLoader.html)
- [Java Language Specification — Service Providers and `provides` Directives (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/specs/jls/jls-7.html)
- [Java Launcher — Module Resolution and Service Binding (JDK 24)](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html)
- [Java API — `ModuleLayer` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ModuleLayer.html)