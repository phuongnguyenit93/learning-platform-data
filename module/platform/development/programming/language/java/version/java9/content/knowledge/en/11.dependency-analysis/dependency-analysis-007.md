# Adding Dependencies Loaded via Services or Reflection

## Goal

In the Java Platform Module System (JPMS), `requires` describes dependencies known when designing and compiling a module. An application may need to add implementations or plugins known only at runtime. Two common approaches are **loading implementations via services (`ServiceLoader`)** and **looking up classes by name and invoking them with reflection**.

Neither approach automatically turns an arbitrary JAR into a resolved dependency. If a plugin is a named module, the application must still discover the module, resolve the dependency graph, and create a `ModuleLayer` before loading classes. Only then do services or reflection select and use the implementation.

## 1. Three Steps to Distinguish

For plugins packaged as separate modules, the runtime workflow has three steps:

1. **Discovery:** `ModuleFinder` locates modules on a module path and provides `ModuleReference`/descriptors.
2. **Resolution and layer creation:** `Configuration.resolve(...)` validates dependencies of the root modules; `ModuleLayer` creates the runtime configuration and class loaders for the new modules.
3. **Implementation lookup:** `ServiceLoader` finds providers declared in descriptors, or reflection loads classes by name from the layer's class loader.

`ServiceLoader` and reflection handle selecting implementations. They do not replace module resolution and do not automatically supply missing dependencies at runtime.

## 2. Loading Implementations via Services with ServiceLoader

`ServiceLoader` fits well when an application defines a stable interface or service contract while other modules supply implementations that can be installed later.

In JPMS, both sides declare the service in module descriptors:

- The service-consuming module uses `uses package.name.ServiceType;`.
- The implementation-providing module uses `provides package.name.ServiceType with package.name.ProviderType;`.

The service type must be accessible from the consuming module, usually by exporting the API package from the module containing the interface. The provider can live in an unexported internal package; `ServiceLoader` can instantiate providers declared in the descriptor.

Example descriptor of the application module:

```java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.GreetingService;
}
```

Descriptor of the plugin module:

```java
module com.example.plugin {
    requires com.example.spi;
    requires java.logging;
    provides com.example.spi.GreetingService
            with com.example.plugin.internal.GreetingProvider;
}
```

The provider module may require its own dependencies such as `java.logging`, configuration libraries, or other API modules. Those dependencies must be present in sources reachable by the resolver; a `provides` declaration does not fetch them automatically.

### Why Use ServiceLoader?

- A service interface lets the application depend on a contract rather than implementation class names.
- Providers can be added or replaced without modifying consumer code.
- Module descriptors explicitly advertise which services are used and which modules provide them.
- `ServiceLoader` supports multiple providers and instantiates providers on demand.

For applications running entirely on the class path, traditional service providers can also be declared via `META-INF/services/<interface-name>` files. When using named modules, declare `uses` and `provides` in `module-info.java`.

## 3. Finding Plugins and Creating a ModuleLayer

When plugins are not placed in the boot layer at startup, the application can locate plugins in a separate directory, resolve them along with their dependencies, and create a child layer.

```java
ModuleFinder finder = ModuleFinder.of(Path.of("plugins"));

Configuration configuration = ModuleLayer.boot()
        .configuration()
        .resolve(
                finder,
                ModuleFinder.of(),
                Set.of("com.example.plugin"));

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader());
ModuleLayer pluginLayer = controller.layer();
```

Meaning:

- `ModuleFinder.of(Path.of("plugins"))` locates modules inside the plugin directory.
- `ModuleLayer.boot().configuration()` is the already-booted parent configuration containing platform modules and API modules the application requested.
- `resolve(...)` starts from the root module `com.example.plugin` and resolves its required dependencies.
- `ModuleLayer.defineModulesWithOneLoader(...)` defines the resolved modules in a new layer using a single shared class loader for that layer.

If a required dependency is absent from the module path or parent configuration, resolution fails before any provider is loaded. You may encounter `FindException` or `ResolutionException`; check module names, the module path, and `requires` directives.

`defineModulesWithManyLoaders(...)` is an alternative when each module in the layer needs its own class loader. Choose the layer creation method based on class loader isolation and type-sharing requirements; a layer is not a security sandbox.

## 4. Finding Services in a ModuleLayer

When providers reside in a child layer, use the `ServiceLoader.load(layer, ServiceType.class)` overload to specify the layer to search. This is critical for dynamic plugins: the `load(ServiceType.class)` overload relies on the context class loader and does not explicitly target the newly created plugin layer.

```java
ServiceLoader<GreetingService> services =
        ServiceLoader.load(pluginLayer, GreetingService.class);

GreetingService service = services.findFirst()
        .orElseThrow(() -> new IllegalStateException("No greeting provider found"));

System.out.println(service.greet("Ada"));
```

`ServiceLoader` can find providers in the specified layer and its parent layers. Iterating over and instantiating providers may happen lazily; configuration or instantiation errors can surface while iterating, typically as `ServiceConfigurationError`.

If the application supports multiple plugins providing the same service, iterate over all providers instead of calling `findFirst()`. If ordering carries business meaning, define an explicit priority policy in the application rather than relying on filesystem order.

## 5. Complete Example: Service Provider in a Plugin Layer

The example involves three modules:

- `com.example.spi`: exports the `GreetingService` interface.
- `com.example.app`: consumes the service, locates the plugin, and creates a child layer.
- `com.example.plugin`: provides the implementation and also depends on `java.logging`.

Directory structure:

```text
project/
├── src/
│   ├── com.example.spi/
│   │   ├── module-info.java
│   │   └── com/example/spi/GreetingService.java
│   ├── com.example.app/
│   │   ├── module-info.java
│   │   └── com/example/app/Main.java
│   └── com.example.plugin/
│       ├── module-info.java
│       └── com/example/plugin/internal/GreetingProvider.java
├── out/
├── plugin-out/
└── plugins/
    └── com.example.plugin.jar
```

**`src/com.example.spi/module-info.java`**

```java
module com.example.spi {
    exports com.example.spi;
}
```

**`src/com.example.spi/com/example/spi/GreetingService.java`**

```java
package com.example.spi;

public interface GreetingService {
    String greet(String name);
}
```

**`src/com.example.app/module-info.java`**

```java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.GreetingService;
}
```

**`src/com.example.app/com/example/app/Main.java`**

```java
package com.example.app;

import com.example.spi.GreetingService;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.List;
import java.util.ServiceLoader;
import java.util.Set;

public class Main {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: Main <plugin-directory>");
            return;
        }

        ModuleFinder finder = ModuleFinder.of(Path.of(args[0]));
        var configuration = ModuleLayer.boot().configuration()
                .resolve(finder, ModuleFinder.of(), Set.of("com.example.plugin"));

        ModuleLayer pluginLayer = ModuleLayer.defineModulesWithOneLoader(
                configuration,
                List.of(ModuleLayer.boot()),
                ClassLoader.getSystemClassLoader()).layer();

        ServiceLoader<GreetingService> services =
                ServiceLoader.load(pluginLayer, GreetingService.class);
        GreetingService service = services.findFirst()
                .orElseThrow(() -> new IllegalStateException("No provider found"));

        System.out.println("service=" + service.greet("Ada"));
        System.out.println("providerModule=" + service.getClass().getModule().getName());
        System.out.println("pluginInBoot="
                + ModuleLayer.boot().findModule("com.example.plugin").isPresent());
        System.out.println("pluginInChild="
                + pluginLayer.findModule("com.example.plugin").isPresent());
    }
}
```

**`src/com.example.plugin/module-info.java`**

```java
module com.example.plugin {
    requires com.example.spi;
    requires java.logging;
    provides com.example.spi.GreetingService
            with com.example.plugin.internal.GreetingProvider;
}
```

**`src/com.example.plugin/com/example/plugin/internal/GreetingProvider.java`**

```java
package com.example.plugin.internal;

import com.example.spi.GreetingService;
import java.util.logging.Logger;

public final class GreetingProvider implements GreetingService {
    private static final Logger LOG =
            Logger.getLogger(GreetingProvider.class.getName());

    public GreetingProvider() {}

    @Override
    public String greet(String name) {
        LOG.fine("Greeting requested");
        return "Hello, " + name + " from dynamic service";
    }
}
```

### Compiling and Packaging

Run in Windows PowerShell from the `project` directory:

```powershell
New-Item -ItemType Directory -Force out, plugin-out, plugins
javac --module-source-path src -d out -m com.example.spi,com.example.app
javac --module-path out --module-source-path src -d plugin-out -m com.example.plugin
jar --create --file plugins/com.example.plugin.jar -C plugin-out/com.example.plugin .
java --module-path out -m com.example.app/com.example.app.Main plugins
```

The plugin module is compiled separately into `plugin-out` and packaged into `plugins`, so it is not in the boot layer when the application starts. `com.example.spi` is in `out` and the boot layer because the application declares `requires com.example.spi`.

On Linux or macOS, the equivalent directory creation command is `mkdir -p out plugin-out plugins`; the remaining `javac`, `jar`, and `java` commands are unchanged.

Stdout on JDK 24.0.2:

```text
service=Hello, Ada from dynamic service
providerModule=com.example.plugin
pluginInBoot=false
pluginInChild=true
```

The output confirms the provider was found in the child layer. The plugin module is absent from the boot layer; it is resolved and defined only when the application creates the child layer.

## 6. Loading Classes with Reflection

Reflection fits cases where the implementation name is known only at runtime, such as configuration specifying a class name, frameworks inspecting annotations, or an application integrating plugins that do not implement a shared service interface.

For a plugin inside a `ModuleLayer`, use that module's class loader instead of calling `Class.forName(name)` with the default class loader:

```java
ClassLoader pluginLoader = pluginLayer.findLoader("com.example.plugin");
Class<?> type = Class.forName(
        "com.example.plugin.api.PluginEntry",
        true,
        pluginLoader);

Object instance = type.getDeclaredConstructor().newInstance();
```

This only loads a class from an already-resolved and defined module. Reflection does not locate modules, resolve dependencies, or introduce a new JAR into a layer. Module dependencies still must be provided when creating the configuration.

### Exports and opens Have Different Roles

JPMS controls access at the package level:

- `exports package.name;` allows other modules to access `public` types and members in the package under readability rules. This is the choice for public APIs.
- `opens package.name;` allows deep reflection into members of the package at runtime, including non-`public` members. It does not allow other code to compile against the package as a regular API.
- `opens package.name to target.module;` opens the package only to the named target module.
- `open module name { ... }` opens all packages of the module for deep reflection; use only when broad access is genuinely needed.

Example plugin opening an internal package only to the application module:

```java
module com.example.plugin {
    requires com.example.spi;
    opens com.example.plugin.internal to com.example.app;
}
```

The application can access a private method via reflection:

```java
ClassLoader loader = pluginLayer.findLoader("com.example.plugin");
Class<?> secret = Class.forName(
        "com.example.plugin.internal.Secret", true, loader);
Method method = secret.getDeclaredMethod("value");
method.setAccessible(true);
Object result = method.invoke(null);
```

If the package is not opened to the calling module, `setAccessible(true)` can throw `InaccessibleObjectException`. Plain `exports` does not permit reflection to access private members. For dynamic plugins, scoped `opens` declarations in descriptors are usually easier to control than opening the entire module.

## 7. Reflection Example with an Opened Package

Add to the plugin descriptor:

```java
module com.example.plugin {
    requires com.example.spi;
    requires java.logging;
    provides com.example.spi.GreetingService
            with com.example.plugin.internal.GreetingProvider;
    opens com.example.plugin.internal to com.example.app;
}
```

Add class **`src/com.example.plugin/com/example/plugin/internal/Secret.java`**:

```java
package com.example.plugin.internal;

public final class Secret {
    private Secret() {}

    private static String value() {
        return "opened-private-method";
    }
}
```

After creating `pluginLayer` as in the previous example, add the following snippet to `Main.main`:

```java
Class<?> secret = Class.forName(
        "com.example.plugin.internal.Secret",
        true,
        pluginLayer.findLoader("com.example.plugin"));
Method method = secret.getDeclaredMethod("value");
method.setAccessible(true);
System.out.println("reflection=" + method.invoke(null));
```

Add the import `java.lang.reflect.Method`. Full stdout:

```text
service=Hello, Ada from dynamic service
providerModule=com.example.plugin
pluginInBoot=false
pluginInChild=true
reflection=opened-private-method
```

If you remove `opens com.example.plugin.internal to com.example.app;`, calling `method.setAccessible(true)` fails with `InaccessibleObjectException` because the plugin module does not open the internal package to the application module.

## 8. Choosing ServiceLoader or Reflection?

| Criterion | ServiceLoader | Reflection by class name |
|---|---|---|
| Contract | Shared interface/service type | May have no shared interface |
| JPMS declarations | `uses` and `provides` | `requires` for static dependencies; dynamic modules still need resolution/layer |
| Implementation selection | Discovers declared providers automatically | Application reads class name from configuration or metadata |
| Type checking | Service interface available at compile time | Typically must check type, constructor, and methods at runtime |
| Package permissions | Declared provider can reside in an unexported package | Public access needs export/readability; deep reflection needs opens |
| Common errors | Missing provider, `ServiceConfigurationError` | `ClassNotFoundException`, `NoSuchMethodException`, `InvocationTargetException`, `InaccessibleObjectException` |

Prefer `ServiceLoader` when designing new extension points because the contract is explicit and providers are declared in descriptors. Use reflection when a framework or configuration genuinely requires class names, introspection, or metadata-driven member access.

## 9. Error Handling and Checklist of Things to Verify

- **Module not found:** check whether `ModuleFinder` finds the JAR/module and whether names in the root set match the descriptor.
- **Missing dependency:** check that all `requires` of the plugin and transitive dependencies exist in the finder or parent configuration.
- **No service provider:** confirm the consumer declares `uses`, the provider declares `provides`, the service type matches identically, and the plugin module is in the layer passed to `ServiceLoader.load`.
- **`ServiceConfigurationError`:** inspect the provider class, constructor, service type, and initialization errors in the provider.
- **`ClassNotFoundException`:** check the class name and the class loader obtained from the right layer/module.
- **`NoSuchMethodException`:** verify the method or constructor name, parameter types, and visibility.
- **`InaccessibleObjectException`:** check whether the package has `opens` to the calling module; `exports` does not substitute for `opens` on private members.
- **`InvocationTargetException`:** inspect `getCause()` to find the actual exception thrown inside the invoked method.
- **Class loader mismatch:** do not cast against a service interface loaded by a different class loader than the one the provider implements; two classes with the same name in different class loaders are distinct types.

Do not catch all errors and continue as if the plugin loaded. Log the module name, provider/class name, and root cause for diagnostics.

## 10. Design Principles

1. Define a small, stable service API and place it in a separate module so both the application and providers can depend on it.
2. Have the application declare `uses`; have plugin modules declare `provides` and all required `requires`.
3. Resolve plugin modules before creating a layer; do not expect `ServiceLoader` or reflection to find missing dependencies automatically.
4. Use `ServiceLoader.load(layer, Service.class)` when providers live in a dynamic layer.
5. Use reflection by name only with clear justification; validate types and method signatures before invocation.
6. Export packages for public APIs; open only internal packages that truly require deep reflection.
7. Package plugins and dependencies in a controlled module path structure, avoiding duplicate module names in the same finder.
8. Do not treat module layers or reflection as a security sandbox. For untrusted plugins, isolate using OS processes or OS-level mechanisms.

## References

1. [Java SE 25 API — ServiceLoader](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/ServiceLoader.html), locating providers across module layers and class loaders.
2. [Java SE 25 API — ModuleLayer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ModuleLayer.html), creating layers and class loaders for dynamic modules.
3. [Java SE 25 API — Configuration](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/Configuration.html), resolving dependency graphs.
4. [Java SE 25 API — ModuleFinder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleFinder.html), locating modules on module paths.
5. [Java SE 25 API — Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html), readability, exports, and opens.
6. [Java SE 25 API — AccessibleObject](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html), controlling reflective access.
7. [Java Language Specification — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7), `requires`, `uses`, `provides`, `exports`, and `opens` directives.
