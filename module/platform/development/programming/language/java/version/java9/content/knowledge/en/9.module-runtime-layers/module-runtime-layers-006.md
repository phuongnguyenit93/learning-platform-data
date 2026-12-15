# `ModuleLayer.boot()` and Creating Child Module Layers in Java

`ModuleLayer` is the JPMS API used to represent a layer of modules that have been resolved and loaded at runtime. The JVM creates a boot layer on startup; applications can access it via `ModuleLayer.boot()`. When an application needs to load plugins or a group of modules dynamically after startup, it can discover modules, resolve a configuration, and then create a child layer with the boot layer as its parent.

Each layer has its own module graph and parent relationships. Modules in a child layer can read modules in parent layers according to JPMS readability rules, while new modules are defined in the child layer and can use separate class loaders. Layers help organize module loading within the same JVM; they are not a security sandbox or an isolated process.

## 1. What Is a Module Layer?

A module layer is a runtime container for resolved modules. A layer has:

- **Configuration:** the result of resolving the module graph, consisting of root modules and required dependencies.
- **Module objects:** the modules defined in the layer.
- **Class loaders:** loaders associated with modules according to the strategy chosen when creating the layer.
- **Parent layers:** one or more parent layers on which modules in the current layer can depend.

Layers can be organized into a tree or a graph with multiple parents. A common pattern is an application with a boot layer that creates a child layer for each plugin group:

```text
Boot layer (created by the JVM on startup)
├── java.base
├── java.logging
├── resolved application modules
└── Child layer (created by the application at runtime)
    ├── com.acme.plugin.alpha
    └── plugin dependencies
```

A child layer does not modify the contents of the boot layer. New modules are defined in the child layer; modules of the boot layer remain in the initial layer.

## 2. `ModuleLayer.boot()`

`ModuleLayer.boot()` returns the boot layer created by the JVM during startup. This is the starting point for an application to inspect resolved platform and application modules:

```java
ModuleLayer boot = ModuleLayer.boot();

System.out.println("Boot modules: " + boot.modules().size());
System.out.println("java.base present: "
        + boot.findModule("java.base").isPresent());
System.out.println("Boot configuration: " + boot.configuration());
```

Commonly used APIs:

| API | Purpose |
|---|---|
| `ModuleLayer.boot()` | Gets the boot layer of the current JVM. |
| `ModuleLayer.parents()` | Gets the list of direct parent layers. |
| `ModuleLayer.modules()` | Gets the modules defined directly in the current layer. |
| `ModuleLayer.findModule(name)` | Finds a module by name in the layer and its parent layers. |
| `ModuleLayer.configuration()` | Gets the resolved configuration used to create the layer. |
| `ModuleLayer.findLoader(name)` | Gets the class loader associated with the named module in the layer or a parent layer. |

`modules()` lists only modules belonging to the current layer; `findModule()` also searches parent layers. Therefore, when you want to know which layer defines a module, inspect `modules()` of that layer rather than relying solely on `findModule()`.

The boot layer usually has the platform layer as its parent. Do not assume every module discoverable on the module path is already present in the boot layer: a module must be resolved at JVM startup through dependencies or root modules.

## 3. Why Create a Child Layer?

Child layers are useful when an application wants to load modules after startup, for example:

- Plugins installed after the application is already running.
- Alternative implementations for a shared API.
- Multiple plugin groups requiring separate module graphs or class loaders.
- A system that needs to resolve modules from configuration or a plugin directory.
- Testing or running a module version in its own layer without placing it into the boot layer.

If all modules are known upfront and always needed in the process, placing them on the module path and resolving them with the application is usually simpler. Creating dynamic layers fits when module loading lifecycles truly need separation.

## 4. Workflow for Creating a Child Layer

Creating a layer usually involves four steps:

1. **Find modules:** create a `ModuleFinder` pointing to the directory or JARs containing plugins.
2. **Resolve configuration:** use the boot layer's configuration to resolve root modules and dependencies.
3. **Define layer:** choose a class-loader strategy and create the layer with the boot layer as parent.
4. **Load and use:** locate the module/class loader in the child layer and invoke the plugin's API.

Example of key APIs:

```java
ModuleFinder finder = ModuleFinder.of(pluginPath);

Configuration configuration = ModuleLayer.boot()
        .configuration()
        .resolve(finder, ModuleFinder.of(), Set.of("com.acme.plugin"));

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader());

ModuleLayer child = controller.layer();
```

`resolve()` returns a `Configuration`; it does not yet create class loaders or define modules in the JVM. `defineModulesWithOneLoader()` is what creates the layer and runtime modules. The `Controller` object lets the application obtain the newly created layer and, when truly necessary, adjust certain runtime access relationships.

## 5. Finding Modules with `ModuleFinder`

`ModuleFinder` searches for module references in one or more sources. For example:

```java
ModuleFinder finder = ModuleFinder.of(
        Path.of("plugins"),
        Path.of("optional-modules"));
```

`ModuleFinder.of(path)` can locate explicit modular JARs, automatic module JARs, and valid exploded module directories. Each module must have a unique module name within the resolved set.

To inspect the modules seen by the finder:

```java
finder.findAll().forEach(reference ->
        System.out.println(reference.descriptor().name()));
```

Do not confuse `ModuleFinder` with a class loader. A finder only locates and supplies module descriptors and sources; class loaders are created during the define-layer step.

## 6. Resolving the Module Graph with `Configuration`

The boot layer's configuration is the starting point for resolving a child configuration:

```java
Configuration parentConfiguration = ModuleLayer.boot().configuration();

Configuration childConfiguration = parentConfiguration.resolve(
        finder,
        ModuleFinder.of(),
        Set.of("com.acme.plugin"));
```

Parameters of `resolve(before, after, roots)`:

- `before`: finder given priority before modules already in the parent configuration.
- `after`: finder searched after the parent configuration.
- `roots`: names of modules to use as starting points of the graph.

The resolver locates root modules and transitive dependencies via `requires`. If a dependent module is missing, a module name is duplicated, or the graph violates JPMS rules, the resolve step can fail before creating a layer.

### `resolve()` and `resolveAndBind()`

`resolve()` resolves the graph based on root modules and `requires` relationships. `resolveAndBind()` additionally performs service binding: provider modules matching services used by the module graph can be brought into the graph.

```java
Configuration childConfiguration = parentConfiguration.resolveAndBind(
        finder,
        ModuleFinder.of(),
        Set.of("com.acme.plugin.host"));
```

Use `resolveAndBind()` when the plugin architecture relies on `uses`/`provides` and you want the resolver to locate provider modules through service binding. If plugins are selected directly by name and do not need service binding, `resolve()` is usually sufficient.

## 7. Choosing a Class-Loader Strategy When Defining a Layer

JPMS provides three primary ways to define modules in a layer:

| API | Class Loader Assignment | When Suitable |
|---|---|---|
| `defineModulesWithOneLoader(...)` | All new modules in the configuration share one loader. | Tightly coupled module groups or plugins needing a shared loader namespace. |
| `defineModulesWithManyLoaders(...)` | Each new module gets its own loader. | When separating loader namespaces between modules in the layer. |
| `defineModules(..., Function<String, ClassLoader>)` | The application provides a loader for each module name. | Custom class-loader strategies or integrating a specialized loading system. |

All three APIs accept a configuration and a list of parent layers. For `WithOneLoader`/`WithManyLoaders` overloads, the final class loader parameter is the parent loader of the newly created loaders. Choose a parent loader that matches how the application loads shared APIs.

Example with one loader for all plugin modules:

```java
ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
        childConfiguration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader());
ModuleLayer child = controller.layer();
```

Example with a separate loader per module:

```java
ModuleLayer.Controller controller = ModuleLayer.defineModulesWithManyLoaders(
        childConfiguration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader());
ModuleLayer child = controller.layer();
```

Do not choose multiple loaders under the misconception that doing so creates a sandbox. Class loaders separate class-loading namespaces; plugin code still runs inside the same JVM and can use whatever permissions the process allows.

## 8. Obtaining a Class Loader and Calling Classes in a Child Layer

After creating the layer, use `findLoader(moduleName)` to obtain a module's loader. Classes can be loaded using that loader:

```java
ClassLoader pluginLoader = child.findLoader("com.acme.plugin");
Class<?> pluginClass = Class.forName(
        "com.acme.plugin.PluginMain", true, pluginLoader);
```

If the application calls classes via reflection from another module, the package containing the class must be appropriately exported and the class/member must have valid access. A better long-term approach for plugins is to define a stable service API in a parent layer and use `ServiceLoader` to locate implementations, rather than hard-coding class and method names.

Example when the service API is already in the boot layer:

```java
ServiceLoader<PluginService> services =
        ServiceLoader.load(child, PluginService.class);

for (PluginService service : services) {
    service.start();
}
```

The consumer module must declare `uses`; the provider module must declare `provides ... with ...`. When the provider resides in a child layer, pass that layer to `ServiceLoader.load(layer, serviceType)` to find providers in the selected layer and its parent layers.

## 9. Complete Example: Loading a Plugin into a Child Layer

The example below runs a host on the classpath and loads an explicit module plugin from the `plugin-mods` directory. The plugin is defined in a child layer with the boot layer as its parent.

Directory structure:

```text
workspace/
├── plugin-src/
│   └── com.acme.plugin/
│       ├── module-info.java
│       └── com/acme/plugin/PluginMain.java
├── plugin-mods/
└── host-src/
    └── Main.java
```

**1. Plugin module — `plugin-src/com.acme.plugin/module-info.java`:**

```java
module com.acme.plugin {
    exports com.acme.plugin;
}
```

The package is exported so the host on the classpath can invoke the plugin's public class in this example.

**2. Plugin class — `plugin-src/com.acme.plugin/com/acme/plugin/PluginMain.java`:**

```java
package com.acme.plugin;

public final class PluginMain {
    private PluginMain() {
    }

    public static String message() {
        return "Loaded in child layer";
    }
}
```

**3. Host — `host-src/Main.java`:**

```java
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;

public class Main {
    public static void main(String[] args) throws Exception {
        Path pluginPath = Path.of(args[0]);
        ModuleFinder finder = ModuleFinder.of(pluginPath);

        Configuration configuration = ModuleLayer.boot()
                .configuration()
                .resolve(finder, ModuleFinder.of(), Set.of("com.acme.plugin"));

        ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
                configuration,
                List.of(ModuleLayer.boot()),
                ClassLoader.getSystemClassLoader());
        ModuleLayer child = controller.layer();

        ClassLoader pluginLoader = child.findLoader("com.acme.plugin");
        Class<?> pluginClass = Class.forName(
                "com.acme.plugin.PluginMain", true, pluginLoader);
        Object message = pluginClass.getMethod("message").invoke(null);

        System.out.println("boot contains plugin: "
                + ModuleLayer.boot().findModule("com.acme.plugin").isPresent());
        System.out.println("child contains plugin: "
                + child.findModule("com.acme.plugin").isPresent());
        System.out.println(message);
    }
}
```

### Compiling the Plugin and Host

Run from the `workspace/` directory using JDK 17 or later:

```shell
javac --module-source-path plugin-src -d plugin-mods -m com.acme.plugin
javac -d host-classes host-src/Main.java
```

The first command compiles the plugin into the exploded module directory `plugin-mods/com.acme.plugin`. The second command compiles the host as a classpath application.

### Running the Host and Loading the Plugin

```shell
java -cp host-classes Main plugin-mods
```

Stdout:

```text
boot contains plugin: false
child contains plugin: true
Loaded in child layer
```

The example was compiled and run using JDK 24.0.2. The output confirms that `com.acme.plugin` is not defined in the boot layer but exists in the child layer; the host obtained the loader from the child layer and invoked the plugin class.

## 10. Managing Multiple Parent Layers and Module Access

The define-layer APIs accept a list of parent layers, not just a single parent. This allows a child layer to read modules from multiple parent layer branches, provided the configurations and module graphs are compatible.

```java
List<ModuleLayer> parents = List.of(
        ModuleLayer.boot(),
        anotherLayer);

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
        childConfiguration, parents, ClassLoader.getSystemClassLoader());
```

When designing with multiple parents, avoid introducing incompatible versions of the same module name across different branches. Keep service APIs and shared types in a common parent layer to avoid creating two classes with the same name but different identities.

`ModuleLayer.Controller` also provides runtime operations such as `addReads`, `addExports`, `addOpens`, and `addUses`. They adjust module/access relationships for modules belonging to the layer managed by the controller. Use them only when specifically required; prefer declaring dependencies and access in `module-info.java` so the module graph accurately reflects the design.

## 11. Lifecycle and Limitations of Child Layers

Layers do not have a general `close()` API to automatically unload all modules or class loaders. Whether a plugin can be reclaimed from the application depends on the application releasing all references to the layer, modules, class loaders, classes, instances, threads, thread context class loaders, and resources created by the plugin.

To support unloading:

- Avoid holding static references from the boot layer to plugin classes or instances.
- Stop threads, executors, timers, and callbacks created by the plugin before dropping the layer.
- Remove listeners, hooks, and thread context class loaders pointing to the plugin.
- Close resources opened by the plugin, such as files or sockets.
- Do not retain `Class`, `Method`, `ServiceLoader`, provider instances, or class loaders in global caches after a plugin is detached.

Even when no explicit references remain, reclamation of class loaders and class metadata is decided by the garbage collector. Immediate unloading cannot be guaranteed merely by clearing variable references to `ModuleLayer`.

Layers are also not a security boundary. Plugins run within the same process, can consume CPU/memory, and can perform operations permitted to the JVM. If strong security isolation or resource limits are required, use a separate process or container and communicate via IPC.

## 12. Common Errors

| Error | Cause | How to Handle |
|---|---|---|
| `FindException` when creating `ModuleFinder` or resolving. | Invalid module path, corrupted JAR, duplicate module name, or unreadable module source. | Check the module finder and `jar --describe-module`; verify unique module names. |
| `ResolutionException`. | Missing dependency, split package, or inconsistent module graph. | Check `requires`, the module path, and packages belonging to multiple modules. |
| `LayerInstantiationException`. | Configuration incompatible with parent layers or unable to create class loaders/module layer. | Resolve from the configuration of the right parent layers and check the parent list. |
| `IllegalArgumentException` from `findLoader`. | Module name does not belong to the layer or its parents. | Verify the module name and that the layer was created successfully. |
| `ClassNotFoundException`. | Incorrect class name, module missing from configuration, or wrong loader used. | Check package/class name, module name, and `child.findLoader(...)`. |
| `IllegalAccessException`. | Package not exported to caller or class/member not public as accessed. | Export the proper package or use a public service API. |
| Service provider not found in child layer. | Provider not resolved/bound or default loader used instead of the layer containing the provider. | Use `resolveAndBind()` when service binding is needed and `ServiceLoader.load(child, serviceType)`. |
| Unable to unload plugin. | Threads, callbacks, static references, or context class loaders still retain the class loader. | Design a plugin shutdown procedure and release references. |

## 13. Implementation Checklist

- Identify which modules must live in the boot layer and which should be loaded dynamically.
- Place plugin JARs or exploded modules in a source discoverable by `ModuleFinder`.
- Use the configuration of the appropriate parent layer to resolve roots and dependencies.
- Choose `resolveAndBind()` if plugins are discovered via `uses`/`provides`.
- Choose one shared loader, many loaders, or a custom loader according to namespace requirements.
- Create the layer with the proper parent layers and retain `Controller` if runtime access operations are needed.
- Use `child.findLoader()` or `ServiceLoader.load(child, serviceType)` to access plugins.
- Keep service APIs and shared types in a parent layer to avoid class identity mismatches.
- Provide a procedure to stop plugins and release threads/resources/references if unloading is needed.
- Do not treat module layers or class loaders as a security sandbox.

## References

- [Java API — `ModuleLayer` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ModuleLayer.html)
- [Java API — `Configuration` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/module/Configuration.html)
- [Java API — `ModuleFinder` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/module/ModuleFinder.html)
- [Java API — `ServiceLoader` (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/ServiceLoader.html)
- [Java Language Specification — Module Resolution (Java SE 24)](https://docs.oracle.com/en/java/javase/24/docs/specs/jls/jls-7.html)