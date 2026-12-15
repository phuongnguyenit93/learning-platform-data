# Declaring the Provider Side with provides ... with

## Objectives

The Java Platform Module System (JPMS) supports a service model so that one module can publish an implementation of a contract while another module uses that contract without depending directly on the implementation module.

The `provides ... with ...` directive is declared in `module-info.java` of the service-providing module. It tells the module system which implementation that module supplies for a service type. On the consuming side, a module declares `uses` and typically uses `java.util.ServiceLoader` to discover providers at runtime.

After this lesson, you will be able to:

- Distinguish between service type, service consumer, and service provider.
- Write the `provides Service with Provider` directive in a module descriptor.
- Identify the required dependency between a provider module and the module containing the service API.
- Understand why the provider package does not necessarily need to be exported.
- Combine `provides`, `uses`, and `ServiceLoader` in a multi-module application.
- Verify that a provider is resolved, packaged, and discovered at runtime.
- Choose an appropriate provider constructor or provider method and handle common errors.

The examples use current JPMS syntax and compile with `javac --release 17` or later.

## 1. The Service Model in JPMS

A service system typically has three roles:

1. **Service type**: the public contract, usually an interface or abstract class. For example, `Greeter`.
2. **Service provider**: a module that supplies one or more implementations of the service type.
3. **Service consumer**: a module that needs to use the service without depending directly on a concrete implementation.

This can be visualized as:

~~~text
                 Service API module
                com.example.greeter.api
                          ▲
                 requires│
                          │
       ┌──────────────────┴──────────────────┐
       │                                     │
Provider module                       Consumer module
com.example.greeter.provider           com.example.greeter.app
       │                                     │
       │ provides Greeter                    │ uses Greeter
       │ with FriendlyGreeter                │
       └──────────────────┐       ┌──────────┘
                          ▼       ▼
                       ServiceLoader
~~~

The provider module depends on the module containing the service API in order to implement the interface. The consumer module also reads the API module, but does not need to declare `requires` on the provider module.

This design separates the contract from the implementation. Implementations can be swapped or new providers added without modifying consumer source code, as long as the providers follow the same service contract.

## 2. Syntax of `provides ... with ...`

The directive is placed in `module-info.java` of the providing module:

~~~java
module com.example.greeter.provider {
    requires com.example.greeter.api;

    provides com.example.greeter.api.Greeter
        with com.example.greeter.provider.FriendlyGreeter;
}
~~~

Structure:

~~~java
provides <service-type> with <provider-class>;
~~~

Where:

- `service-type` is the service type that the module publishes.
- `provider-class` is the provider class registered by the module.
- `requires` declares a dependency on the module owning the service type so the provider can implement the contract.
- This directive belongs to the module descriptor and is compiled into metadata in `module-info.class`.

A module can provide multiple service types using multiple `provides` directives. A single service type can also have multiple provider classes in the same directive:

~~~java
module com.example.codec.provider {
    requires com.example.codec.api;

    provides com.example.codec.api.Codec
        with com.example.codec.provider.JsonCodec,
             com.example.codec.provider.XmlCodec;
}
~~~

Each listed provider must satisfy JPMS provider rules. At runtime, a consumer can receive multiple providers for the same service type.

## 3. Requirements for a Provider Class

With the standard approach, a provider class:

- Is a public class.
- Implements the service type.
- Has a public no-argument constructor.
- Can be instantiated by the service loading mechanism.

Example:

~~~java
package com.example.greeter.provider;

import com.example.greeter.api.Greeter;

public final class FriendlyGreeter implements Greeter {
    public FriendlyGreeter() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

The public no-argument constructor allows ServiceLoader to instantiate the provider. If the constructor does not exist, is not public, or requires parameters, a constructor-style provider will not satisfy discovery rules.

### 3.1. Using a Provider Method

JPMS also supports a provider method. Instead of the provider class directly implementing the service type, the class declared in `provides` can provide a method:

~~~java
package com.example.greeter.provider;

import com.example.greeter.api.Greeter;

public final class GreeterFactory {
    private GreeterFactory() {
    }

    public static Greeter provider() {
        return new FriendlyGreeter();
    }
}
~~~

Module descriptor:

~~~java
module com.example.greeter.provider {
    requires com.example.greeter.api;

    provides com.example.greeter.api.Greeter
        with com.example.greeter.provider.GreeterFactory;
}
~~~

A provider method must be a `public static` method named `provider`, taking no parameters and having a return type compatible with the service type. In this case, the class listed in `provides` does not need to implement the service interface directly.

A provider method is useful when you need control over instantiation, want to return a configured implementation, or want to hide the actual implementation class. If no custom instantiation logic is needed, a public no-argument constructor is usually simpler.

## 4. The Service Type Must Be Exported to the Consumer

The service type typically resides in a separate API module:

File `com.example.greeter.api/module-info.java`:

~~~java
module com.example.greeter.api {
    exports com.example.greeter.api;
}
~~~

File `com.example.greeter.api/com/example/greeter/api/Greeter.java`:

~~~java
package com.example.greeter.api;

public interface Greeter {
    String greet(String name);
}
~~~

The API module exports the package containing the interface so both providers and consumers can use this type.

The provider module must read the API module:

~~~java
module com.example.greeter.provider {
    requires com.example.greeter.api;

    provides com.example.greeter.api.Greeter
        with com.example.greeter.provider.FriendlyGreeter;
}
~~~

The consumer module must also read the API module. The provider implementation's package does not need to be exported to the consumer just so ServiceLoader can discover the provider. The module descriptor already advertises the service relationship via `provides`; the implementation can remain inside an internal package of the provider module.

This is a key encapsulation point: the consumer depends on the public interface, while the implementation class can be kept hidden inside the provider module.

## 5. The Consuming Side: `uses` and `ServiceLoader`

The module using the service declares the `uses` directive:

~~~java
module com.example.greeter.app {
    requires com.example.greeter.api;

    uses com.example.greeter.api.Greeter;
}
~~~

`uses` records the service type that the module requires. For a named module, this declaration is part of the module descriptor and must be present when the module uses ServiceLoader for that service.

Consumer source code:

~~~java
package com.example.greeter.app;

import com.example.greeter.api.Greeter;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        Greeter greeter = ServiceLoader.load(Greeter.class)
                .findFirst()
                .orElseThrow(() ->
                        new IllegalStateException("No Greeter provider found"));

        System.out.println(greeter.greet("JPMS"));
        System.out.println("provider module="
                + greeter.getClass().getModule().getName());
    }
}
~~~

`ServiceLoader.load(Greeter.class)` creates a service loader for the service type. Providers are located when iterating over the results; discovery and instantiation are lazy. `findFirst()` is appropriate in an example with only one provider. If the application supports multiple providers, iterate over all of them or apply your own selection rule.

You can iterate over providers:

~~~java
ServiceLoader<Greeter> loader = ServiceLoader.load(Greeter.class);

for (Greeter greeter : loader) {
    System.out.println(greeter.greet("JPMS"));
}
~~~

Or use a stream to inspect provider metadata before requesting an instance:

~~~java
ServiceLoader.load(Greeter.class)
        .stream()
        .forEach(provider -> System.out.println(provider.type().getName()));
~~~

Do not rely on provider ordering as an application priority rule. If provider ordering or selection has business significance, define explicit criteria in the application.

## 6. Complete Example with Three Modules

This example creates three independent modules:

- `com.example.greeter.api`: defines the Greeter interface.
- `com.example.greeter.provider`: supplies FriendlyGreeter using `provides ... with ...`.
- `com.example.greeter.app`: declares `uses` and invokes ServiceLoader.

Directory structure:

~~~text
module-demo/
└── src/
    ├── com.example.greeter.api/
    │   ├── module-info.java
    │   └── com/example/greeter/api/Greeter.java
    ├── com.example.greeter.provider/
    │   ├── module-info.java
    │   └── com/example/greeter/provider/FriendlyGreeter.java
    └── com.example.greeter.app/
        ├── module-info.java
        └── com/example/greeter/app/Main.java
~~~

### 6.1. API Module

File `src/com.example.greeter.api/module-info.java`:

~~~java
module com.example.greeter.api {
    exports com.example.greeter.api;
}
~~~

File `src/com.example.greeter.api/com/example/greeter/api/Greeter.java`:

~~~java
package com.example.greeter.api;

public interface Greeter {
    String greet(String name);
}
~~~

### 6.2. Provider Module

File `src/com.example.greeter.provider/module-info.java`:

~~~java
module com.example.greeter.provider {
    requires com.example.greeter.api;

    provides com.example.greeter.api.Greeter
        with com.example.greeter.provider.FriendlyGreeter;
}
~~~

File `src/com.example.greeter.provider/com/example/greeter/provider/FriendlyGreeter.java`:

~~~java
package com.example.greeter.provider;

import com.example.greeter.api.Greeter;

public final class FriendlyGreeter implements Greeter {
    public FriendlyGreeter() {
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

The provider module does not declare `exports com.example.greeter.provider`. The consumer does not need direct access to the implementation class.

### 6.3. Consumer Module

File `src/com.example.greeter.app/module-info.java`:

~~~java
module com.example.greeter.app {
    requires com.example.greeter.api;

    uses com.example.greeter.api.Greeter;
}
~~~

File `src/com.example.greeter.app/com/example/greeter/app/Main.java`:

~~~java
package com.example.greeter.app;

import com.example.greeter.api.Greeter;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        Greeter greeter = ServiceLoader.load(Greeter.class)
                .findFirst()
                .orElseThrow(() ->
                        new IllegalStateException("No Greeter provider found"));

        System.out.println(greeter.greet("JPMS"));
        System.out.println("provider module="
                + greeter.getClass().getModule().getName());
    }
}
~~~

Notice that the app module only `requires com.example.greeter.api`. It does not need `requires com.example.greeter.provider`; the provider is discovered via service binding.

### 6.4. Compiling

Run in the `module-demo` directory:

~~~bash
javac --release 17 -d out --module-source-path src -m com.example.greeter.api,com.example.greeter.provider,com.example.greeter.app
~~~

The command compiles all three modules. `--release 17` checks source and platform APIs against Java 17, even when the compiler runs on a newer JDK.

### 6.5. Running from Exploded Modules

~~~bash
java --module-path out --module com.example.greeter.app/com.example.greeter.app.Main
~~~

Stdout output:

~~~text
Hello, JPMS!
provider module=com.example.greeter.provider
~~~

The Java launcher resolves the app module and its dependencies. Because app declares `uses Greeter`, the module system can bind the provider module supplying this service when that provider module is observable on the module path.

You can observe the resolution process:

~~~bash
java --show-module-resolution --module-path out --module com.example.greeter.app/com.example.greeter.app.Main
~~~

In the output, a line appears with the form:

~~~text
com.example.greeter.app binds com.example.greeter.provider ...
~~~

Actual paths in the output vary by machine and packaging. The `binds` line shows that the provider module was linked because the service is used.

## 7. Packaging as Modular JARs

After compiling, each module can be packaged:

~~~bash
mkdir mods
jar --create --file mods/com.example.greeter.api.jar -C out/com.example.greeter.api .
jar --create --file mods/com.example.greeter.provider.jar -C out/com.example.greeter.provider .
jar --create --file mods/com.example.greeter.app.jar -C out/com.example.greeter.app .
~~~

Run from the modular JARs:

~~~bash
java --module-path mods --module com.example.greeter.app/com.example.greeter.app.Main
~~~

Stdout output matches the previous example:

~~~text
Hello, JPMS!
provider module=com.example.greeter.provider
~~~

Inspect the packaged module descriptor:

~~~bash
jar --describe-module --file mods/com.example.greeter.provider.jar
~~~

The output will include module information and the service-providing directive, for example:

~~~text
provides com.example.greeter.api.Greeter with com.example.greeter.provider.FriendlyGreeter
~~~

This verifies that `provides` is included in the descriptor of the modular JAR, rather than relying only on the JAR file containing the implementation class.

## 8. Service Binding During Module Resolution

Service binding is the step in module resolution that locates modules providing services declared via `uses` by already-resolved modules.

For a named-module application launched with the Java launcher:

1. The app module is the root specified via `--module`.
2. The module system resolves normal dependencies such as `requires`.
3. It reads the `uses` directives of resolved modules.
4. Matching observable provider modules on the module path are bound into the configuration.
5. ServiceLoader finds providers in the active module layer.

Consequently, in the example above, the provider can be bound even though app does not declare `requires com.example.greeter.provider`.

If the provider module is not in an observable module source, the service loader will not find that provider. If multiple provider modules exist for the same service, multiple implementations can be discovered.

### 8.1. Service Binding with a Custom ModuleLayer

A plugin application can create its own module layers. When resolving a configuration manually, use `Configuration.resolveAndBind(...)` if you need to bind providers for used services.

`Configuration.resolve(...)` resolves dependencies based on module relationships; `resolveAndBind(...)` adds the service binding step. Once you have a Configuration, the application can create a layer using the `ModuleLayer` API.

Outline example:

~~~java
Configuration configuration = parent.configuration()
        .resolveAndBind(
                beforeFinder,
                ModuleFinder.of(pluginPath),
                Set.of("com.example.plugin"));

ModuleLayer layer = parent.defineModulesWithOneLoader(
        configuration,
        ClassLoader.getSystemClassLoader());
~~~

This is an illustrative skeleton for a plugin layer; `parent`, `beforeFinder`, and `pluginPath` must be set up according to the actual application.

When loading services in the new layer, specify that layer:

~~~java
ServiceLoader<Greeter> loader =
        ServiceLoader.load(layer, Greeter.class);
~~~

This ensures discovery runs in the proper layer rather than defaulting to the main application's layer.

### 8.2. Creating a Runtime Image with jlink

When creating a custom runtime image for an application that uses service providers, the `--bind-services` option instructs jlink to link provider modules and their needed dependencies:

~~~bash
jlink --module-path mods --add-modules com.example.greeter.app --bind-services --output runtime-image
~~~

Then run with the Java launcher inside the image:

~~~bash
runtime-image/bin/java --module com.example.greeter.app/com.example.greeter.app.Main
~~~

On Windows:

~~~powershell
.\runtime-image\bin\java.exe --module com.example.greeter.app/com.example.greeter.app.Main
~~~

Use `--bind-services` only when the runtime image needs providers discovered through service binding. The module path must contain the appropriate modules for jlink to locate and link them.

## 9. Distinguishing `provides`, `uses`, `requires`, `exports`, and `opens`

| Directive | Role | Where Usually Declared |
|---|---|---|
| `provides S with P` | Publishes provider P for service S | Provider module |
| `uses S` | Declares that the module needs to use service S | Consumer module |
| `requires M` | Declares dependency and readability on module M | Module needing M |
| `exports p` | Exposes package p for normal API access | Module owning the package |
| `opens p` | Allows reflective access to package p at runtime | Module owning the package |

These directives answer different questions:

- `requires` indicates which module reads which module.
- `exports` determines which packages can be used directly by other modules.
- `opens` controls reflective access.
- `uses` describes the need to consume a service.
- `provides` registers an implementation for that service.

Do not add `exports` for a provider package just so ServiceLoader can discover the implementation. Nor should you add `requires` from the consumer to the provider simply because the consumer needs the service; let the consumer depend on the service API.

## 10. Multiple Providers and Implementation Selection

A service can have multiple providers:

~~~java
module com.example.provider.bundle {
    requires com.example.codec.api;

    provides com.example.codec.api.Codec
        with com.example.codec.json.JsonCodec,
             com.example.codec.xml.XmlCodec;
}
~~~

The consumer can iterate over all of them:

~~~java
ServiceLoader<Codec> codecs = ServiceLoader.load(Codec.class);

for (Codec codec : codecs) {
    System.out.println(codec.getClass().getName());
}
~~~

ServiceLoader does not define provider order as a business priority policy. If you need to choose between JSON and XML, have the consumer read configuration or metadata and select according to application rules.

If a provider has configuration or expensive initialization, you can use a provider method or a factory class to control object creation. Avoid unintended side effects when providers are discovered or instantiated.

## 11. Common Errors and How to Handle Them

### Consumer Missing `uses`

The module calls ServiceLoader for a service type, but its descriptor does not declare `uses`.

Fix: add the exact service type to `uses` in the consumer's module-info.java. The name must be the fully qualified name of the service type.

### Provider Module Missing `requires` on Service API

The provider class cannot read the service type or cannot implement the interface.

Fix: add `requires` for the module owning the service type in the provider module.

### Provider Class Does Not Satisfy Instantiation Rules

The provider class does not have a public no-argument constructor and does not have a valid provider method.

Fix: add a public no-argument constructor, or use a public static method named `provider` with no parameters and a compatible service return type.

### Service API Does Not Export Its Package

Consumers or providers cannot access the service type because the package containing the interface is not exported.

Fix: export the API package in the module owning the service interface. You do not need to export the provider implementation package just so ServiceLoader can locate the implementation.

### Provider Module Not Found

The provider module is not on the module path or is not part of the observable module set.

Fix: check paths, module names, and the modular JAR descriptor. If the application uses a custom ModuleLayer, inspect the module finder and the `resolveAndBind` call.

### No Provider Found at Runtime

`ServiceLoader` returns no providers and the code reports no implementation available.

Check:

- Has the consumer declared `uses` for the right service type?
- Has the provider module declared `provides` with the right service name and provider class?
- Can the provider module be found on the module path/layer?
- Does the provider class or provider method satisfy the rules?
- Does the service API share the same module/type identity in the consumer and provider layers?

### `ServiceConfigurationError`

ServiceLoader can throw `ServiceConfigurationError` if the provider configuration is invalid, the provider is invalid, or provider instantiation fails. Inspect the root cause and check the descriptor, constructor/provider method, and provider dependencies.

### Multiple Providers While Using `findFirst()`

`findFirst()` only takes the first provider in discovery order. Do not use it to implicitly express priority if the application has multiple implementations. Iterate over all of them or apply an explicit selector.

## 12. Quick Pre-Release Checklist

- [ ] The service API resides in a separate module and exports the package containing the service type.
- [ ] The provider module declares `requires` on the service API module.
- [ ] The provider module has `provides Service with Provider` with exact fully qualified names.
- [ ] The provider class has a public no-arg constructor or a valid provider method.
- [ ] The consumer module declares `uses Service`.
- [ ] The consumer depends only on the service API unless direct access to an implementation is required.
- [ ] The provider package is not exported more broadly than necessary.
- [ ] The provider module is on the module path or in the appropriate module layer.
- [ ] Service binding has been verified using `--show-module-resolution`.
- [ ] The descriptor has been verified using `jar --describe-module`.
- [ ] ServiceLoader has been tested on the actual runtime image if the application uses jlink.
- [ ] If multiple providers exist, selection rules are defined rather than relying on discovery order.

## Summary

`provides Service with Provider` is declared in a provider module to advertise an implementation for a service type. The consumer module declares `uses Service` and uses `ServiceLoader` to locate providers. The provider module reads the service API via `requires`; the consumer also reads the API without needing to depend directly on the implementation module. The provider package can remain unexported because service binding relies on module descriptors. When running named modules, service binding can automatically link observable providers; for custom layers use `Configuration.resolveAndBind`, and when building runtime images you can use `jlink --bind-services`.

## Official References

- [Java Language Specification 26 — §7.7.4 The provides Directive](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html#jls-7.7.4)
- [Java SE 26 API — ServiceLoader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [Java SE 26 API — Configuration.resolveAndBind](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/Configuration.html)
- [Java SE 26 API — ModuleLayer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ModuleLayer.html)
- [Java SE 26 API — ModuleDescriptor.Provides](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleDescriptor.Provides.html)
- [The java Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [The jar Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html)
- [The jlink Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)