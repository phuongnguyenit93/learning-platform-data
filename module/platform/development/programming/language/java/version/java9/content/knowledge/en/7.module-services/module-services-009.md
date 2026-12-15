# Service Discovery with ModuleLayer

In JPMS, `ModuleLayer` allows creating a layer of modules at runtime based on a resolved module graph. An application can use this mechanism to load extension modules from a plugin directory, locate service providers, and keep extensions inside a child module layer with a well-defined relationship to its parent layer.

By combining `ModuleFinder`, `Configuration.resolveAndBind(...)`, `ModuleLayer.defineModulesWithOneLoader(...)`, and `ServiceLoader.load(layer, Service.class)`, an application can discover services from dynamically loaded modules without compiling directly against implementation classes. The service contract remains shared through an API module.

This lesson uses current JPMS APIs, and the examples run on Java 17 or later. The modules in the example run inside a single JVM; ModuleLayer organizes module resolution and loading, and does not create a separate process or sandbox.

## Learning Objectives

After this lesson, you will be able to:

- Explain the roles of `ModuleLayer`, `Configuration`, and `ModuleFinder`.
- Distinguish between the boot module layer, the application module layer, and dynamically created child module layers.
- Resolve a plugin module along with its dependencies.
- Use `resolveAndBind` to bind providers according to `uses` and `provides` directives.
- Create a new module layer with an appropriate class loader.
- Use `ServiceLoader.load(layer, serviceType)` to find providers in a module layer and its parent layers.
- Maintain identical service API identity between the calling module and provider modules.
- Handle resolution errors, provider errors, and plugin lifecycle.

## 1. What Is ModuleLayer?

### 1.1. The Module Graph and Runtime Module Layers

JPMS describes modules using `module-info.java`. A descriptor declares the module name, dependencies, exported packages, service usage, and service providers. At runtime, the JVM must resolve these modules into a valid graph.

There are three related concepts:

- **ModuleFinder:** locates resolvable modules from a module path, module directory, or other module source.
- **Configuration:** represents a resolved module graph, containing the selected modules and their dependency relationships.
- **ModuleLayer:** represents the modules defined in the JVM along with their corresponding class loaders and relationships to parent module layers.

The workflow can be visualized as:

~~~text
Module source / plugin directory
          |
          v
     ModuleFinder
          |
          v
 Configuration.resolve / resolveAndBind
          |
          v
       Configuration
          |
          v
 ModuleLayer.defineModules...
          |
          v
     ModuleLayer
          |
          v
 ServiceLoader.load(layer, Service.class)
~~~

`Configuration` answers which modules are present and how dependencies are satisfied. `ModuleLayer` turns that configuration into modules that can be loaded and used at runtime.

### 1.2. Parent and Child Relationships

A ModuleLayer can have one or more parent layers. A child layer can read modules from its parent layer according to the resolved module graph. A common plugin pattern is:

~~~text
Parent layer
├── greeting.api
└── launcher.app
       |
       v
Child layer
├── plugin.feature
└── greeting.provider
~~~

In this example, the API module resides in the parent layer. The feature and provider modules reside in the child layer. The provider depends on the same API module used by the application, so the service type is shared identically between the two layers.

The parent layer can be the boot layer, an application layer, or a previously created application layer. Do not assume `ModuleLayer.boot()` is always the right parent layer. Select the layer containing the service API that providers need to implement. You can obtain that layer with:

~~~java
ModuleLayer parent = Greeter.class.getModule().getLayer();
~~~

This allows the provider to resolve its dependency to the exact module containing `Greeter`, even when the application is launched in an application layer above the boot layer.

### 1.3. ModuleLayer Is Not a Process or Sandbox

Modules in the same JVM still share process resources and can interact through any APIs they are permitted to access. ModuleLayer organizes the module graph, package encapsulation, and class loading; it does not isolate untrusted plugin code like a separate process.

If you need to run untrusted plugins, use process boundaries or containers with proper resource controls. Do not treat ModuleLayer as a security boundary.

## 2. ModuleFinder: Where Are Modules Located?

### 2.1. Finding Modules from a Module Path

`ModuleFinder` is the abstraction for locating modules by name. Common ways to create a finder include:

~~~java
ModuleFinder systemFinder = ModuleFinder.ofSystem();
ModuleFinder pathFinder = ModuleFinder.of(Path.of("mods"));
ModuleFinder pluginFinder = ModuleFinder.of(Path.of("plugins"));
~~~

- `ModuleFinder.ofSystem()` locates the JDK's system modules.
- `ModuleFinder.of(path...)` locates modules in the specified locations. Paths can be modular JARs or directories containing compiled modules.
- `find(moduleName)` returns an `Optional<ModuleReference>`.
- `findAll()` returns the modules that the finder can locate.

A plugin directory can contain multiple compiled modules as exploded modules or modular JARs. In the example, `plugins/` contains the directories `greeting.provider/` and `plugin.feature/`, each with `module-info.class` at the module root.

### 2.2. Checking a Module Before Resolution

You can verify that a module exists:

~~~java
ModuleReference reference = pluginFinder.find("greeting.provider")
        .orElseThrow(() ->
                new IllegalArgumentException("Plugin module not found"));
~~~

Finding a `ModuleReference` only confirms that the finder sees the module. The module can still fail to resolve if dependencies are missing, names conflict, version requirements do not match, or the configuration is invalid.

### 2.3. Preventing the Plugin Path from Shadowing the API Module

When a plugin module declares `requires greeting.api;`, the resolver must use the exact API module already loaded by the application. If the plugin finder is searched before the parent configuration, a duplicate copy of `greeting.api` could be selected into the child layer.

That creates two distinct API modules and two distinct identities of the `Greeter` type. A provider implementing the child layer's copy will be incompatible with the service interface used by the application in the parent layer.

When plugin dependencies should be satisfied from the parent first, pass the plugin finder in the `after` parameter of the resolve method:

~~~java
parent.configuration().resolveAndBind(
        ModuleFinder.of(),
        pluginFinder,
        Set.of("plugin.feature")
);
~~~

The `before` parameter is searched before parent configurations; the `after` parameter is searched after parent configurations. Placing the plugin finder in `after` ensures API modules already present in the parent take precedence. This is essential for preserving a single service type across layers.

## 3. Configuration: Resolving the Module Graph

### 3.1. resolve and resolveAndBind

Once you have a ModuleFinder, the application must create a Configuration:

~~~java
Configuration configuration = parent.configuration().resolve(
        beforeFinder,
        afterFinder,
        roots
);
~~~

`resolve` resolves root modules and their required dependencies to form a valid graph.

`resolveAndBind` performs resolution and adds a service binding step. This step inspects `uses` directives in the resolved module graph and searches for matching provider modules via `provides` directives in the finders. Discovered providers can be added to the graph along with their dependencies.

Example:

~~~java
Configuration configuration = parent.configuration().resolveAndBind(
        ModuleFinder.of(),
        pluginFinder,
        Set.of("plugin.feature")
);
~~~

If `plugin.feature` declares `uses com.acme.greeter.api.Greeter;` and the finder has a module declaring `provides ... Greeter ...`, service binding can add the provider to the configuration.

### 3.2. What Are Root Modules?

The `roots` parameter is the set of module names the application wants to bring into the configuration. The resolver starts from these roots and adds required dependencies.

For example:

- `plugin.feature` is a root because the application wants to load that feature.
- `greeting.api` is already in the parent layer and is used as the plugin's dependency.
- `greeting.provider` is added through service binding because the feature module uses the service supplied by the provider.

If a provider is the direct target to load, you can list the provider's name in roots. If you want service binding to select providers from modules that use the service, put the service-consuming module in roots and use `resolveAndBind`.

### 3.3. Service Binding Does Not Skip Dependencies

A provider must still satisfy all of its dependencies. If a provider requires a module absent from the parent and plugin finders, resolution fails. `resolveAndBind` does not automatically download libraries from the internet or guess missing dependencies.

Handle these errors explicitly:

- `FindException`: the finder could not locate a module or a module reference is invalid.
- `ResolutionException`: the module graph could not be resolved due to missing or conflicting dependencies.
- `LayerInstantiationException`: the layer could not be created with the chosen configuration or class loaders.

## 4. Creating a ModuleLayer

### 4.1. defineModulesWithOneLoader

Once you have a Configuration, create the module layer:

~~~java
ModuleLayer layer = parent.defineModulesWithOneLoader(
        configuration,
        ClassLoader.getSystemClassLoader()
);
~~~

This method creates the modules in the configuration and uses one class loader for the new modules in the layer. The passed-in class loader acts as the parent loader for the loader created for the layer.

Choosing one loader works well when plugin modules can share a single class loader. This is usually straightforward for a tightly related group of plugins.

### 4.2. Other Ways to Create a Layer

JPMS provides other options:

- `defineModulesWithManyLoaders(...)`: creates a separate class loader for each module in the layer.
- `defineModules(...)`: allows the application to supply a function mapping module names to class loaders.
- Overloads creating a layer with multiple parent layers when an architecture needs to merge multiple module graphs.

Choose a loader creation strategy based on class sharing, dependencies, and plugin loading requirements. Multiple loaders can create cleaner class-loading boundaries, but also complicate type sharing across modules.

### 4.3. ModuleLayer Is Immutable After Creation

Once a layer is created, new modules cannot be added to that layer's module graph by mutating the layer directly. To load another group of plugins, the application creates a new Configuration and ModuleLayer with an appropriate parent.

Multiple layers can share the same API in the parent layer. Creating a new layer does not automatically replace instances already in use from an older layer.

### 4.4. Inspecting Modules in a Layer

You can inspect the created modules:

~~~java
layer.findModule("greeting.provider");
layer.modules();
layer.findLoader("greeting.provider");
~~~

- `findModule` returns an `Optional<Module>`.
- `modules` returns the set of modules belonging directly to that layer.
- `findLoader` returns the class loader used for the specified module.

`layer.modules()` lists only modules in the current layer and does not include modules in parent layers. To inspect parent modules, access the corresponding parent layer.

## 5. Declaring Services in JPMS

### 5.1. Service API Declared in a Separate Module

A service is the contract used by consumers. Example:

~~~java
package com.acme.greeter.api;

public interface Greeter {
    String greet(String name);
}
~~~

The API module exports the package containing the service:

~~~java
module greeting.api {
    exports com.acme.greeter.api;
}
~~~

Both providers and consumers reference the API module. Keeping the API stable allows swapping providers without forcing consumers to know concrete implementation classes.

### 5.2. Provider Declares provides

The implementation module declares:

~~~java
module greeting.provider {
    requires greeting.api;

    provides com.acme.greeter.api.Greeter
            with com.acme.greeter.provider.FriendlyGreeter;
}
~~~

Provider class:

~~~java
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
~~~

With this provider class registration style, the provider class must be public and have a public no-argument constructor. The implementation package does not need to be exported solely so ServiceLoader can instantiate the provider via the `provides` declaration.

JPMS also supports provider methods: a module can declare a provider class with a public static `provider()` method returning the service type. This is useful when you want to create the service with a factory or when the implementation class is not directly a provider class instantiated via a regular constructor.

### 5.3. Consumer Declares uses

The module using the service declares:

~~~java
module launcher.app {
    requires greeting.api;
    uses com.acme.greeter.api.Greeter;
}
~~~

The `uses` directive states explicitly that this module consumes the service. When calling ServiceLoader from a named module, the calling module must declare `uses` for the corresponding service.

## 6. Combining ServiceLoader with ModuleLayer

### 6.1. Locating Providers in a Specific Layer

When providers reside in a child layer, use the overload taking ModuleLayer:

~~~java
ServiceLoader<Greeter> loader =
        ServiceLoader.load(layer, Greeter.class);
~~~

This overload searches for providers in the specified layer and its parent layers. It fits when an application wants to discover providers within a specific plugin layer.

If you use `ServiceLoader.load(Greeter.class)`, provider lookup depends on that API's loader context and does not explicitly express which plugin layer to query. In multi-layer architectures, pass the layer explicitly.

### 6.2. Providers Are Loaded on Demand

ServiceLoader does not necessarily instantiate all providers immediately when the loader is created. Providers are discovered and instantiated when the application traverses the loader or calls operations such as `findFirst()`, `iterator()`, or `stream()`.

Example:

~~~java
Greeter greeter = ServiceLoader.load(layer, Greeter.class)
        .findFirst()
        .orElseThrow(() ->
                new IllegalStateException("No Greeter provider"));
~~~

If multiple providers exist, you can iterate over all of them:

~~~java
for (Greeter greeter : ServiceLoader.load(layer, Greeter.class)) {
    System.out.println(greeter.greet("Ada"));
}
~~~

Provider order should not be used as a business priority rule if the application needs a deterministic choice. When provider selection is needed, add explicit metadata or configuration to determine the choice.

### 6.3. Providers Do Not Need to Export Implementation Packages

A provider module can keep implementation classes in unexported packages. The consumer only needs to know the service interface. This prevents the application from importing classes like `FriendlyGreeter` and becoming coupled to implementation packages.

The core requirement is that the service type must have the same class/module identity on both the consumer and provider sides. Therefore, the provider module must read the exact API module in the parent layer rather than loading another copy of the API into the child layer.

## 7. Complete Example: Discovering Greeter in a Child ModuleLayer

The example has four modules:

- `greeting.api`: publishes the Greeter interface in the parent layer.
- `launcher.app`: creates the plugin layer and locates the service.
- `plugin.feature`: root module requested to load; declares uses Greeter.
- `greeting.provider`: supplies the implementation and is added to the child layer by service binding.

Source structure:

~~~text
src/
├── greeting.api/
│   ├── module-info.java
│   └── com/acme/greeter/api/Greeter.java
├── launcher.app/
│   ├── module-info.java
│   └── com/acme/launcher/Main.java
├── plugin.feature/
│   ├── module-info.java
│   └── com/acme/feature/FeatureMarker.java
└── greeting.provider/
    ├── module-info.java
    └── com/acme/greeter/provider/FriendlyGreeter.java
~~~

### 7.1. Module greeting.api

File `src/greeting.api/module-info.java`:

~~~java
module greeting.api {
    exports com.acme.greeter.api;
}
~~~

File `src/greeting.api/com/acme/greeter/api/Greeter.java`:

~~~java
package com.acme.greeter.api;

public interface Greeter {
    String greet(String name);
}
~~~

### 7.2. Module greeting.provider

File `src/greeting.provider/module-info.java`:

~~~java
module greeting.provider {
    requires greeting.api;

    provides com.acme.greeter.api.Greeter
            with com.acme.greeter.provider.FriendlyGreeter;
}
~~~

File `src/greeting.provider/com/acme/greeter/provider/FriendlyGreeter.java`:

~~~java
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
~~~

The package `com.acme.greeter.provider` is not exported. The application receives only the Greeter interface.

### 7.3. Module plugin.feature

File `src/plugin.feature/module-info.java`:

~~~java
module plugin.feature {
    requires greeting.api;
    uses com.acme.greeter.api.Greeter;
}
~~~

File `src/plugin.feature/com/acme/feature/FeatureMarker.java`:

~~~java
package com.acme.feature;

public final class FeatureMarker {
    private FeatureMarker() {
    }

    public static String id() {
        return "catalog-feature";
    }
}
~~~

The feature module is the root requested to load by the application. The `uses` directive states that this module needs the Greeter service; service binding can locate the matching provider in the plugin finder.

### 7.4. Module launcher.app

File `src/launcher.app/module-info.java`:

~~~java
module launcher.app {
    requires greeting.api;
    uses com.acme.greeter.api.Greeter;
}
~~~

File `src/launcher.app/com/acme/launcher/Main.java`:

~~~java
package com.acme.launcher;

import com.acme.greeter.api.Greeter;
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.ServiceLoader;
import java.util.Set;

public final class Main {
    public static void main(String[] args) {
        // Parent must contain the exact service API that providers will implement.
        ModuleLayer parent = Greeter.class.getModule().getLayer();

        // plugins/ is the directory containing compiled plugin modules.
        ModuleFinder pluginFinder = ModuleFinder.of(Path.of("plugins"));

        // Search plugin.feature after the parent configuration to reuse greeting.api
        // from the parent; service binding adds greeting.provider.
        Configuration configuration = parent.configuration()
                .resolveAndBind(
                        ModuleFinder.of(),
                        pluginFinder,
                        Set.of("plugin.feature")
                );

        ModuleLayer layer = parent.defineModulesWithOneLoader(
                configuration,
                ClassLoader.getSystemClassLoader()
        );

        Greeter greeter = ServiceLoader.load(layer, Greeter.class)
                .findFirst()
                .orElseThrow(() ->
                        new IllegalStateException("No Greeter provider"));

        System.out.println(greeter.greet("Ada"));
        System.out.println(
                "provider module=" + greeter.getClass().getModule().getName()
        );
        System.out.println(
                "child layer modules=" + layer.modules().stream()
                        .map(module -> module.getName())
                        .sorted()
                        .toList()
        );
        System.out.println(
                "provider reads parent API="
                        + greeter.getClass().getModule()
                                .canRead(Greeter.class.getModule())
        );
    }
}
~~~

### 7.5. Compiling and Running with Java 17+

From the directory containing `src`, compile the API and launcher into the main module path:

~~~bash
javac --release 17 --module-source-path src -d mods -m greeting.api,launcher.app
~~~

Compile the provider and feature into the plugin directory, using the compiled API as the module path:

~~~bash
javac --release 17 --module-path mods --module-source-path src -d plugins -m greeting.provider,plugin.feature
~~~

Run the launcher. The `plugins` directory must be in the working directory because the code uses `Path.of("plugins")`:

~~~bash
java --module-path mods -m launcher.app/com.acme.launcher.Main
~~~

Stdout output:

~~~text
Hello, Ada!
provider module=greeting.provider
child layer modules=[greeting.provider, plugin.feature]
provider reads parent API=true
~~~

The output shows:

1. `plugin.feature` was chosen as the root of the child configuration.
2. `resolveAndBind` located the provider module with `provides Greeter` because the feature declares `uses Greeter`.
3. The provider was created in the child layer and reads the exact service API from the parent.
4. `ServiceLoader.load(layer, Greeter.class)` located the provider in the child layer.
5. The application only invokes the Greeter interface without depending on the FriendlyGreeter implementation class.

## 8. Choosing Class Loaders and Sharing Classes

### 8.1. One Loader or Many Loaders?

`defineModulesWithOneLoader` generally works well when plugin modules need to share classes within the same group. `defineModulesWithManyLoaders` can be suitable when you need separate class loaders per module.

Loader choice affects class identity. Two classes with the same fully qualified name defined by two different class loaders are still two distinct types in the JVM.

### 8.2. Keeping the Service API in the Parent Layer

A common mistake is placing the API module into the plugin finder when the API already exists in the parent. If the resolver creates a duplicate API in the child layer, the provider may implement a different Greeter type than the one used by the launcher.

To avoid this mistake:

- Keep the API module in the parent layer.
- Compile providers against the exact same API module.
- Pass the plugin finder in the `after` parameter when the parent configuration should take precedence.
- Use `ServiceLoader.load(layer, Greeter.class)` with the exact service class imported by the launcher from the parent.
- Check `providerModule.canRead(serviceType.getModule())` when diagnosing issues.

Do not bundle a copy of the service API inside each plugin unless the architecture deliberately uses an independent API with a separate identity.

### 8.3. Plugin Class Loader

You can retrieve the loader for a module in a layer:

~~~java
ClassLoader loader = layer.findLoader("greeting.provider");
~~~

Do not assume every module across every layer uses the same loader. If multiple loaders are used, look up by the specific module to load rather than holding onto an arbitrary shared loader.

## 9. Multiple Providers and Service Selection

### 9.1. A Service Can Have Multiple Providers

A service can have multiple modules declaring `provides`. When those providers are present in the layer or its parent layers, ServiceLoader can return multiple implementations.

Iterate over providers:

~~~java
ServiceLoader<Greeter> loader =
        ServiceLoader.load(layer, Greeter.class);

for (Greeter greeter : loader) {
    System.out.println(greeter.greet("Ada"));
}
~~~

If providers need to be prioritized by configuration, do not rely on discovery order. Design explicit metadata, provider names, or selection configuration.

### 9.2. Lazy Loading and Provider Errors

ServiceLoader can defer instantiating providers until the application iterates. Errors can surface when a provider is instantiated or when metadata is read, for example:

- A constructor-style provider lacks a public no-argument constructor.
- A provider cannot be loaded due to missing dependencies or class loader issues.
- A constructor or provider method throws an exception.
- A module descriptor declares the wrong service type or implementation.

Provider configuration errors are typically reported via `ServiceConfigurationError`. Catch and log them at the plugin loading boundary if the application must continue operating when one plugin fails.

### 9.3. Do Not Use Implementation Class Names as a Plugin Contract

Consumers should depend on the service interface. If a consumer references `FriendlyGreeter` directly, the benefits of service discovery are lost and swapping providers becomes difficult.

Keeping the API small, stable, and separated from implementation packages allows adding providers without modifying consumer code.

## 10. Plugin Lifecycle and Updates

### 10.1. Creating a New Layer for a New Plugin Version

ModuleLayer has no operation to add modules to an existing layer. When a different version of a plugin needs to be loaded, the application can create a new layer with a new module finder and configuration.

The application must decide when to switch to the new layer, how to manage service instances, and how to stop using instances from the old layer.

### 10.2. No Guarantee of Immediate Unloading

Java provides no general operation to force-unload a ModuleLayer. A plugin's class loader and classes can only be reclaimed when no references hold them and the JVM can garbage-collect that loader.

To facilitate resource reclamation:

- Stop using service instances belonging to the old layer.
- Close resources opened by the plugin, such as files, sockets, executors, or threads.
- Clear references to classes, objects, callbacks, and class loaders from the old layer.
- Avoid letting threads or static registries in the parent hold objects from the child layer.

Even when no references remain, the timing of garbage collection is not guaranteed.

### 10.3. ModuleLayer Does Not Manage Business Lifecycle

Layers only organize modules and class loading. An application still needs a lifecycle contract if plugins must start, stop, release resources, or receive configuration.

You can define a dedicated service such as `PluginLifecycle` with `start()` and `stop()`, or a plugin management interface with clear responsibilities. Do not assume that dropping references to a ModuleLayer automatically runs cleanup.

## 11. Common Errors and How to Handle Them

| Symptom | Common Cause | How to Check or Resolve |
| --- | --- | --- |
| `FindException` | Plugin finder cannot see the module | Check module path, exploded module directory, and module name |
| `ResolutionException` | Missing dependency or conflicting module graph | Check requires clauses and modules present in parent/plugin finders |
| No provider found | Missing `provides`, `uses`, provider not bound, or searching the wrong layer | Check descriptors, roots, resolveAndBind, and the layer passed to ServiceLoader |
| Provider incompatible with service type | API loaded as two different module/class identities | Place API in parent, prioritize parent using `after` finder |
| `ServiceConfigurationError` | Invalid provider class or instantiation failure | Check constructor/provider method and runtime dependencies |
| `LayerInstantiationException` | Configuration cannot form a layer with the chosen class loaders | Check packages, module graph, and loader mapping |
| Old plugin still retained | Objects, threads, or loaders still referenced | Design explicit cleanup and clear references |

Some errors appear only when ServiceLoader actually traverses providers. Therefore, tests should run through fetching and invoking the service, rather than stopping right after Configuration or ModuleLayer creation.

## 12. ModuleLayer Design Checklist

- [ ] Distinguish between ModuleFinder, Configuration, and ModuleLayer.
- [ ] Identify the right parent layer containing the service API.
- [ ] Place plugin modules in the proper finder and module path.
- [ ] Select roots that reflect the feature modules to load.
- [ ] Use resolveAndBind when service binding is needed.
- [ ] Understand the ordering of the before finder, parent configuration, and after finder.
- [ ] Declare `uses` in modules that consume the service.
- [ ] Declare `provides ... with ...` in provider modules.
- [ ] Use `ServiceLoader.load(layer, Service.class)` to query the exact layer.
- [ ] Keep service API identity consistent between parent and child.
- [ ] Choose one-loader or many-loaders according to class-sharing needs.
- [ ] Handle resolution errors and provider instantiation errors.
- [ ] Have a procedure for stopping plugins and releasing resources.
- [ ] Do not treat ModuleLayer as a sandbox or an instant-unload mechanism.