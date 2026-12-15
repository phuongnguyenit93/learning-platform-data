# Providers via Constructor or Provider Method

## 1. Service Providers in JPMS

The Java Platform Module System (JPMS) supports the service model through two directives in a module descriptor:

- **uses**: the consuming module declares the service type it requires.
- **provides ... with ...**: the providing module declares the service type and the corresponding provider types.

At runtime, an application typically uses **java.util.ServiceLoader** to discover and obtain service implementations. This allows application modules to depend on an API contract while implementation modules can be added or replaced independently.

A provider in a named module can be instantiated in one of two ways:

1. **Public no-argument constructor**: the provider class directly implements the service and has a public no-argument constructor.
2. **Public static provider method**: the provider class declares a public static method named exactly `provider` with no parameters that returns an object whose type is the service type or a subtype of the service type.

Both mechanisms are supported in JPMS today. A provider method is especially useful when creating the implementation requires a factory, needs to hide the implementation class, or when the provider class should not have a public constructor.

## 2. Components of the Service Model

An application using JPMS services typically has four components:

| Component | Responsibility |
|---|---|
| Service API | Declares the interface or abstract class needed by the application |
| Consumer module | Declares `uses` and calls `ServiceLoader` |
| Provider module | Declares `provides ... with ...` in `module-info.java` |
| Provider type | Creates an implementation via a constructor or a `provider()` method |

Workflow:

1. The consumer declares the service type with `uses`.
2. The provider module declares the service type and provider type with `provides`.
3. When the module graph is resolved with service binding, matching providers can be included in the configuration.
4. The consumer calls `ServiceLoader.load(ServiceType.class)`.
5. ServiceLoader locates providers in the appropriate module layer and creates provider instances as the application iterates through the results.

The consumer only needs to know the service API. It does not need to import provider classes or declare `requires` directly on each provider module.

## 3. Approach 1 — Provider Class Using a Public No-Argument Constructor

This is the straightforward approach when the implementation is a regular class and can be instantiated via a no-argument constructor.

### 3.1. Service API

Suppose the service has the interface:

~~~java
package com.example.greeting.api;

public interface GreetingService {
    String greet(String name);
}
~~~

The API module exports the package containing the service type:

~~~java
module com.example.greeting.api {
    exports com.example.greeting.api;
}
~~~

Both the consumer and the provider must read this API module.

### 3.2. Provider Implementation

The provider class must:

- Be a public class.
- Implement the service interface or extend the service type.
- Have a public no-argument constructor.
- Be declared in the provider's module descriptor.

Example:

~~~java
package com.example.greeting.constructor;

import com.example.greeting.api.GreetingService;

public final class ConstructorGreetingProvider
        implements GreetingService {

    public ConstructorGreetingProvider() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name;
    }
}
~~~

The public no-argument constructor is essential. ServiceLoader uses this constructor to create an instance when the provider is requested.

### 3.3. Declaring `provides`

The `module-info.java` file of the implementation module:

~~~java
module com.example.greeting.constructor {
    requires com.example.greeting.api;

    provides com.example.greeting.api.GreetingService
        with com.example.greeting.constructor.ConstructorGreetingProvider;
}
~~~

Directive structure:

~~~java
provides <service-type>
    with <provider-type>;
~~~

Where:

- `service-type` is the interface or abstract class used by the consumer.
- `provider-type` is the class that implements the service and has a public no-argument constructor.

The provider module must `requires` the module containing the service type in order to compile the implementation.

## 4. Approach 2 — Provider Class Using a `public static provider()` Method

JPMS also allows a provider class to supply a factory method instead of a public no-argument constructor.

This method must satisfy the following conditions:

- The method name is exactly **provider**.
- The method has **public static** modifiers.
- It accepts no parameters.
- The return type is the service type or a subtype assignable to the service type.
- The provider class must be public in order to be declared in `provides`.

The provider class is not required to implement the service interface. Nor does it need a public no-argument constructor when it has a valid provider method.

### 4.1. Provider Method Example

~~~java
package com.example.greeting.factory;

import com.example.greeting.api.GreetingService;

public final class FactoryGreetingProvider {

    private FactoryGreetingProvider() {
    }

    public static GreetingService provider() {
        return name -> "Welcome, " + name;
    }
}
~~~

In this example:

- `FactoryGreetingProvider` does not implement `GreetingService`.
- The class constructor is private.
- The `provider()` method is public static and takes no parameters.
- The method returns a `GreetingService` object, here a lambda.

Because the interface has only one abstract method, a lambda can be used to create the implementation. If the service has multiple abstract methods, the provider method can return a class that fully implements that service.

### 4.2. Declaring `provides` for a Provider Method

File `module-info.java`:

~~~java
module com.example.greeting.factory {
    requires com.example.greeting.api;

    provides com.example.greeting.api.GreetingService
        with com.example.greeting.factory.FactoryGreetingProvider;
}
~~~

In the `provides` directive, you still declare the provider class name. ServiceLoader will invoke the `provider()` method to obtain the service object.

A key distinction: `with` always points to the registered provider type. With the constructor approach, the provider type itself is the implementation. With a provider method, the provider type can simply serve as a factory, and the returned object is the actual implementation.

## 5. Comparing the Two Provider Creation Approaches

| Criterion | Constructor | Provider method |
|---|---|---|
| Provider class implements service | Yes | Not required |
| How instance is created | Public no-argument constructor | Public static `provider()` |
| Instance creation parameters | None | None |
| Return type | Not applicable | Service type or subtype |
| Public no-argument constructor | Required | Not required if a valid provider method exists |
| Can hide implementation class | More limited | Can return a different implementation |
| Best suited for | Simple implementations with direct instantiation | Needing a factory, selecting an implementation, or encapsulating object creation |

If a provider class declares a valid provider method, ServiceLoader uses that method to obtain the service instance. If there is no provider method, provider instantiation relies on the public no-argument constructor.

Use a constructor when the implementation is simple and needs no creation logic. Use a provider method when you need control over service creation or want to separate the provider type from the implementation type.

## 6. Complete Example with Two Providers

The example consists of four modules:

~~~text
src/
├── com.example.greeting.api/
│   ├── module-info.java
│   └── com/example/greeting/api/GreetingService.java
├── com.example.greeting.constructor/
│   ├── module-info.java
│   └── com/example/greeting/constructor/ConstructorGreetingProvider.java
├── com.example.greeting.factory/
│   ├── module-info.java
│   └── com/example/greeting/factory/FactoryGreetingProvider.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

### 6.1. API Module

File `src/com.example.greeting.api/module-info.java`:

~~~java
module com.example.greeting.api {
    exports com.example.greeting.api;
}
~~~

File `src/com.example.greeting.api/com/example/greeting/api/GreetingService.java`:

~~~java
package com.example.greeting.api;

public interface GreetingService {
    String greet(String name);
}
~~~

### 6.2. Constructor-Based Provider Module

File `src/com.example.greeting.constructor/module-info.java`:

~~~java
module com.example.greeting.constructor {
    requires com.example.greeting.api;

    provides com.example.greeting.api.GreetingService
        with com.example.greeting.constructor.ConstructorGreetingProvider;
}
~~~

File `src/com.example.greeting.constructor/com/example/greeting/constructor/ConstructorGreetingProvider.java`:

~~~java
package com.example.greeting.constructor;

import com.example.greeting.api.GreetingService;

public final class ConstructorGreetingProvider
        implements GreetingService {

    public ConstructorGreetingProvider() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name;
    }
}
~~~

### 6.3. Provider-Method-Based Provider Module

File `src/com.example.greeting.factory/module-info.java`:

~~~java
module com.example.greeting.factory {
    requires com.example.greeting.api;

    provides com.example.greeting.api.GreetingService
        with com.example.greeting.factory.FactoryGreetingProvider;
}
~~~

File `src/com.example.greeting.factory/com/example/greeting/factory/FactoryGreetingProvider.java`:

~~~java
package com.example.greeting.factory;

import com.example.greeting.api.GreetingService;

public final class FactoryGreetingProvider {

    private FactoryGreetingProvider() {
    }

    public static GreetingService provider() {
        return name -> "Welcome, " + name;
    }
}
~~~

### 6.4. Consumer Module

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.greeting.api;

    uses com.example.greeting.api.GreetingService;
}
~~~

The consumer declares `uses` because it calls ServiceLoader to find implementations of GreetingService.

The consumer does not need to declare:

~~~java
requires com.example.greeting.constructor;
requires com.example.greeting.factory;
~~~

Provider discovery happens through service binding when the provider modules are present on the module path and the module graph is resolved appropriately.

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.greeting.api.GreetingService;
import java.util.ServiceLoader;

public final class Main {
    public static void main(String[] args) {
        ServiceLoader.load(GreetingService.class)
            .stream()
            .map(provider -> provider.get().greet("Linh"))
            .sorted()
            .forEach(System.out::println);
    }
}
~~~

Here:

- `ServiceLoader.load(GreetingService.class)` requests discovery of providers for the service.
- `stream()` returns `ServiceLoader.Provider` objects.
- `provider.get()` creates or retrieves the corresponding service instance.
- `sorted()` keeps the example output in a deterministic order, independent of provider discovery order.

## 7. Compiling and Running the Example

Open a terminal in the directory containing `src`.

Compile all four modules with the current JDK while targeting Java 17 APIs:

~~~bash
javac --release 17 --module-source-path src -d out -m com.example.greeting.api,com.example.greeting.constructor,com.example.greeting.factory,com.example.app
~~~

Output structure:

~~~text
out/
├── com.example.greeting.api/
│   ├── module-info.class
│   └── com/example/greeting/api/GreetingService.class
├── com.example.greeting.constructor/
│   ├── module-info.class
│   └── com/example/greeting/constructor/ConstructorGreetingProvider.class
├── com.example.greeting.factory/
│   ├── module-info.class
│   └── com/example/greeting/factory/FactoryGreetingProvider.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

Run the application:

~~~bash
java --module-path out -m com.example.app/com.example.app.Main
~~~

Output:

~~~text
Hello, Linh
Welcome, Linh
~~~

The example was compiled with `javac --release 17` and ran successfully on JDK 24.0.2. The output confirms that ServiceLoader finds both the constructor-based provider and the provider using the provider() method.

## 8. Service Binding and the Module Graph

When running a modular application, provider modules must be present on the module path or in an appropriate module layer.

With the Java launcher, module resolution includes service binding. If a root module declares `uses` for a service, observable modules that declare `provides` for the corresponding service can be added to the configuration.

You can observe this process with:

~~~bash
java --show-module-resolution --module-path out -m com.example.app/com.example.app.Main
~~~

In the output, look for lines similar to:

~~~text
com.example.app binds com.example.greeting.factory
com.example.app binds com.example.greeting.constructor
~~~

The module names and line ordering depend on the JDK environment and the modules present on the module path.

If you create a module layer manually via the Java API, use `Configuration.resolveAndBind(...)` when you want resolution with service binding. `Configuration.resolve(...)` only handles regular resolution relationships and does not perform the same service binding step.

## 9. Does the Provider Package Need `exports`?

A service provider module does not need to export the package containing the provider type solely for ServiceLoader to locate and instantiate the provider.

In the example:

- The API module exports the `com.example.greeting.api` package because the consumer must read the GreetingService interface.
- The constructor module does not export the `com.example.greeting.constructor` package.
- The factory module does not export the `com.example.greeting.factory` package.

Providers are still discovered via the `provides` directive. As a result, implementations can be kept hidden inside modules while consumers only see the exported service contract.

Do not export implementation packages unless other modules genuinely need to use classes in those packages directly.

## 10. Provider Methods and Provider Constructors on the Classpath

When an application does not yet use named modules and places libraries on the classpath, ServiceLoader still supports provider configuration files:

~~~text
META-INF/services/com.example.greeting.api.GreetingService
~~~

This file contains the fully qualified name of each provider class, one provider per line. The classpath provider mechanism uses a public no-argument constructor.

The `public static provider()` provider method is a mechanism declared via `provides ... with ...` in a named module descriptor. Therefore, if you want to use a provider method, package the module with `module-info.class` and run it on the module path.

Both approaches are supported by Java; choose the one that matches your application's deployment model.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| No provider found | Missing `provides` directive, provider module missing from module path, or service binding did not add the module to the layer | Check descriptor, module path, and module layer |
| Consumer cannot use ServiceLoader in a named module | Missing `uses` directive in the consumer module | Declare `uses service.type;` |
| Provider constructor invocation fails | Provider class is not public or lacks a public no-argument constructor | Check visibility and constructor |
| Provider method not recognized | Wrong method name, method is not public/static, has parameters, or incompatible return type | Use the exact signature `public static ServiceType provider()` |
| Provider method returns null | Factory method failed to create a valid service instance | Return a valid implementation; handle configuration errors clearly |
| Provider class does not implement service while configured for constructor style | Provider has no provider method and does not satisfy the constructor form | Implement the service and provide a public no-arg constructor, or write a provider method |
| Cannot access service type | API module has not exported the package containing the service | Export the API package needed by consumers |
| Consumer has to `requires` every provider module | Confusing API dependency with service dependency | Consumer uses `requires` on API and `uses` on service; provider declares `provides` |
| ServiceLoader reports configuration error | Invalid provider type or provider method, or provider instantiation failed | Inspect the root cause in `ServiceConfigurationError` and check the descriptor/provider |

If no provider is present, ServiceLoader may return an empty set of providers. If the descriptor or provider implementation is invalid, iterating over providers may throw `ServiceConfigurationError`. Distinguish between the absence of a provider and a provider that exists but cannot be instantiated.

## 12. Design Principles

- Place the service interface in a separate API module and export only the API package.
- Have the consumer declare `uses`; do not depend directly on implementation classes.
- Have the provider module declare `requires` on the service API and `provides` for the provider type.
- Use a public no-argument constructor when the provider is a direct, simple implementation.
- Use `public static provider()` when a factory is needed or when you want to separate the provider type from the implementation type.
- Keep implementation packages closed; export them only when there is a genuine API need.
- Place provider modules on the module path or in the module layer resolved by the application.
- Test cases with multiple providers without assuming provider discovery order.
- Verify descriptors, service binding, and ServiceLoader results during deployment.

## 13. Summary

A named module providing a service can register a provider in two ways:

- **Constructor:** public provider class, implements the service, and has a public no-argument constructor.
- **Provider method:** public provider class with a parameterless `public static provider()` method returning the service type or a subtype. The provider class is not required to implement the service and does not need a public no-argument constructor.

In both cases, the provider module declares `provides`, while the consumer module declares `uses`. ServiceLoader is responsible for locating and obtaining implementations in the appropriate module layer.

## References

- [ServiceLoader — Java SE 24 API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/ServiceLoader.html) — rules for provider constructors, provider methods, and service loading.
- [Module Declaration — Java Language Specification](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.7) — syntax of `uses` and `provides` in module descriptors.
- [Java Compiler — javac](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — compiling named modules using module source path and module path.