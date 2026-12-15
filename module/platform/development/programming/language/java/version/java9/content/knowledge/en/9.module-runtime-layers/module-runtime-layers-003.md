# Finding Modules with `ModuleFinder`

## Objectives

The Java Platform Module System (JPMS) provides the `java.lang.module.ModuleFinder` API to find and discover modules from known locations. This API is useful when an application needs to inspect modular libraries, build a plugin list, view module metadata, or prepare a dynamic module configuration.

`ModuleFinder` helps answer the question: **which modules can be found at these locations?** It provides module references and descriptors. Finding a module does not mean the JVM has already resolved all dependencies, created class loaders, or loaded classes of that module.

## 1. What Is `ModuleFinder`?

`ModuleFinder` is an interface in the `java.lang.module` package, introduced with JPMS in Java 9 and still a supported public API in modern JDKs. It provides two main operations:

- `find(String name)`: searches for a module by name and returns an `Optional<ModuleReference>`. If no module with that name is found, the result is `Optional.empty()`.
- `findAll()`: returns a set of `ModuleReference` objects for all modules found by the finder. The set does not guarantee ordering; if deterministic results are needed for display or testing, sort by module name.

Commonly used factory methods:

| Method | Search Scope |
|---|---|
| `ModuleFinder.of(Path... entries)` | Locations on the module path specified by the application: directories containing modules, exploded modules, or modular JARs |
| `ModuleFinder.ofSystem()` | System modules present in the runtime image of the current JDK |
| `ModuleFinder.compose(ModuleFinder... finders)` | Combines multiple finders into a single finder to search across multiple sources |

Example:

```java
ModuleFinder pluginFinder = ModuleFinder.of(Path.of("plugins"));
ModuleFinder systemFinder = ModuleFinder.ofSystem();

boolean pluginExists = pluginFinder.find("com.example.plugin").isPresent();
boolean sqlExists = systemFinder.find("java.sql").isPresent();
```

In the example, `plugins` is a directory containing discoverable modules, while `java.sql` is looked up among the modules of the running JDK.

## 2. Types of Modules a Finder Can Discover

`ModuleFinder.of(...)` locates modules in the paths passed to it. Entries can be:

- **Exploded module:** a compiled directory containing `module-info.class` at its root and packages containing `.class` files.
- **Modular JAR:** a JAR containing `module-info.class`, usually produced from a project that declares a module descriptor.
- **Automatic module:** a JAR without a module descriptor that is placed on the module path. The module name is taken from the `Automatic-Module-Name` manifest attribute if present; otherwise, the name is derived from the JAR filename according to JPMS rules.

A JAR placed on the classpath belongs to the class loader's unnamed module. `ModuleFinder.of(...)` does not turn a JAR that is only on the classpath into a named module. To discover a JAR as a module, pass the path to the JAR itself or to a module path directory containing it into the finder.

Example passing a directory containing multiple modular JARs:

```java
ModuleFinder finder = ModuleFinder.of(Path.of("plugins"));
```

Example passing multiple locations:

```java
ModuleFinder finder = ModuleFinder.of(
        Path.of("plugins"),
        Path.of("vendor-modules"));
```

## 3. `ModuleReference` and `ModuleDescriptor`

When `find` locates a module, the result is a `ModuleReference`. This object represents a discoverable module and provides the metadata needed for further processing.

Important APIs:

- `ModuleReference.descriptor()`: gets the `ModuleDescriptor` describing the module.
- `ModuleReference.location()`: returns an `Optional<URI>` for the module's location if that location can be provided. Do not assume every module has a URI.
- `ModuleReference.open()`: opens a `ModuleReader` to read resources inside the module; the reader must be closed after use.

`ModuleDescriptor` lets you inspect:

- `name()`: the module name.
- `rawVersion()` or `version()`: the version, if declared in the descriptor.
- `requires()`: the required modules.
- `exports()`: the exported packages.
- `opens()`: the packages opened for reflection.
- `uses()` and `provides()`: services that the module uses or provides.
- `packages()`: the set of packages in the descriptor.
- `mainClass()`: the main class, if declared in the descriptor.

Reading a descriptor does not require loading the module's classes. This is a lightweight way to inspect dependency structure and exposed APIs before deciding whether to use the module.

## 4. Complete Example: Finding and Reading the Descriptor of a Modular JAR

This example creates a plugin module named `com.example.plugin`, packages it as a JAR in the `mods` directory, and uses a separate application calling `ModuleFinder` to find the module and read its descriptor.

Project structure:

```text
project/
├── plugin-src/
│   └── com.example.plugin/
│       ├── module-info.java
│       └── com/example/plugin/api/PluginApi.java
├── plugin-out/
├── mods/
│   └── com.example.plugin.jar
├── finder-src/
│   └── com.example.finder/
│       ├── module-info.java
│       └── com/example/finder/Main.java
└── finder-out/
```

### Module to Discover

**`plugin-src/com.example.plugin/module-info.java`**

```java
module com.example.plugin {
    requires java.logging;
    exports com.example.plugin.api;
}
```

**`plugin-src/com.example.plugin/com/example/plugin/api/PluginApi.java`**

```java
package com.example.plugin.api;

import java.util.logging.Logger;

public final class PluginApi {
    private static final Logger LOG = Logger.getLogger(PluginApi.class.getName());

    private PluginApi() {}

    public static String name() {
        LOG.fine("Plugin API was called");
        return "sample-plugin";
    }
}
```

### Application Using `ModuleFinder`

**`finder-src/com.example.finder/module-info.java`**

```java
module com.example.finder {
}
```

**`finder-src/com.example.finder/com/example/finder/Main.java`**

```java
package com.example.finder;

import java.lang.module.ModuleDescriptor;
import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReference;
import java.nio.file.Path;
import java.util.Optional;

public class Main {
    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println("Usage: Main <module-path> <module-name>");
            return;
        }

        ModuleFinder finder = ModuleFinder.of(Path.of(args[0]));
        String target = args[1];

        var moduleNames = finder.findAll().stream()
                .map(reference -> reference.descriptor().name())
                .sorted()
                .toList();
        System.out.println("found=" + moduleNames);
        System.out.println("system-java.sql="
                + ModuleFinder.ofSystem().find("java.sql").isPresent());

        Optional<ModuleReference> found = finder.find(target);
        if (found.isEmpty()) {
            System.out.println("not-found=" + target);
            return;
        }

        ModuleReference reference = found.get();
        ModuleDescriptor descriptor = reference.descriptor();

        System.out.println("name=" + descriptor.name());
        System.out.println("requires=" + descriptor.requires().stream()
                .map(ModuleDescriptor.Requires::name)
                .sorted()
                .toList());
        System.out.println("exports=" + descriptor.exports().stream()
                .map(ModuleDescriptor.Exports::source)
                .sorted()
                .toList());
        System.out.println("locationPresent=" + reference.location().isPresent());
    }
}
```

### Compiling and Packaging

Run from the `project` directory in Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force plugin-out, mods, finder-out
javac --module-source-path plugin-src -d plugin-out -m com.example.plugin
jar --create --file mods/com.example.plugin.jar -C plugin-out/com.example.plugin .
javac --module-source-path finder-src -d finder-out -m com.example.finder
```

On Linux or macOS, create the directories using `mkdir -p plugin-out mods finder-out`; the `javac` and `jar` commands remain the same.

### Finding the Module and Reading Its Descriptor

```powershell
java --module-path finder-out -m com.example.finder/com.example.finder.Main mods com.example.plugin
```

Stdout:

```text
found=[com.example.plugin]
system-java.sql=true
name=com.example.plugin
requires=[java.base, java.logging]
exports=[com.example.plugin.api]
locationPresent=true
```

The output shows that the finder locates the JAR in `mods` and reads its name, dependencies, and exported packages. `java.base` appears in `requires` because every normal module reads this foundational module according to Java rules.

Try searching for a nonexistent name:

```powershell
java --module-path finder-out -m com.example.finder/com.example.finder.Main mods com.example.missing
```

Stdout:

```text
found=[com.example.plugin]
system-java.sql=true
not-found=com.example.missing
```

`find` returns `Optional.empty()` when the module name is not found. Applications can handle this condition explicitly instead of attempting to retrieve a nonexistent `ModuleReference`.

## 5. Finding JDK System Modules

`ModuleFinder.ofSystem()` creates a finder for modules present in the JDK runtime image. It can be used to check which module a standard API belongs to and whether that module is available in the current JDK.

```java
ModuleFinder systemFinder = ModuleFinder.ofSystem();

systemFinder.find("java.sql").ifPresent(reference -> {
    System.out.println(reference.descriptor().name());
});
```

Stdout on a JDK containing the `java.sql` module:

```text
java.sql
```

You should not hard-code the assumption that every JDK contains every non-base module. If an application depends on an optional runtime-image module, check with `ofSystem().find(name)` and handle the case where it is absent.

## 6. From Finding Modules to Resolving a Configuration

`ModuleFinder` only discovers and returns module references. It does not validate the entire dependency graph and does not create a module layer on its own.

When you need to verify that a root module and its required dependencies can be resolved, use `Configuration.resolve(...)`. For example:

```java
ModuleFinder finder = ModuleFinder.of(Path.of("mods"));

var configuration = ModuleLayer.boot().configuration()
        .resolve(
                finder,
                ModuleFinder.of(),
                Set.of("com.example.plugin"));

System.out.println(
        "resolved=" + configuration.findModule("com.example.plugin").isPresent());
```

Here:

- `ModuleLayer.boot().configuration()` is the configuration of the current boot layer, acting as the parent configuration.
- `finder` supplies the new modules to resolve.
- `ModuleFinder.of()` is an empty finder for the secondary lookup location.
- `Set.of("com.example.plugin")` specifies the root module to resolve.

If a required dependency is not found or the module graph is invalid, resolution may throw `FindException` or `ResolutionException`. In that case, supply the missing modules or fix the descriptor before proceeding.

Distinguish three steps:

1. **Find:** discover module references with `ModuleFinder`.
2. **Resolve:** validate and build a valid `Configuration` for root modules and dependencies.
3. **Define/load:** create a `ModuleLayer` and use the layer's class loader to load classes.

## 7. Loading a Plugin into a Dynamic `ModuleLayer`

In a plugin architecture, after finding and resolving modules, an application can create a dedicated layer. A layer groups modules and their class loaders in a runtime configuration independent of the boot layer.

The example below reuses the `com.example.plugin` packaged in the `mods` directory. The application creates a configuration, defines a layer using a single shared class loader for modules in the layer, and then loads the exported API class:

```java
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;

ModuleFinder finder = ModuleFinder.of(Path.of("mods"));

var configuration = ModuleLayer.boot().configuration()
        .resolve(finder, ModuleFinder.of(), Set.of("com.example.plugin"));

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader());

ModuleLayer pluginLayer = controller.layer();
Class<?> api = pluginLayer.findLoader("com.example.plugin")
        .loadClass("com.example.plugin.api.PluginApi");

Object pluginName = api.getMethod("name").invoke(null);
System.out.println("loaded=" + pluginName);
System.out.println("layerContains="
        + pluginLayer.findModule("com.example.plugin").isPresent());
```

Stdout:

```text
loaded=sample-plugin
layerContains=true
```

The example uses reflection to demonstrate class loading. The API package is exported in `module-info.java`, so the public class can be accessed from the calling module. In a real application, design a stable plugin interface and consider `ServiceLoader` with `uses`/`provides` directives instead of relying on hard-coded class names.

`ModuleLayer.defineModulesWithOneLoader` shares a single class loader across the modules of the layer. For plugin systems that require a separate class loader per module, consider `defineModulesWithManyLoaders`. Both choices create layers; neither acts as a security sandbox or process boundary.

## 8. Error Handling and Edge Cases

- **Name not found:** `find(name)` returns `Optional.empty()`. Verify the name in the descriptor or the automatic module name.
- **No modules on the path:** verify that the path exists, points to the right directory/JAR, and contains valid modules.
- **Invalid descriptor or duplicate module names:** lookup may throw `FindException`. Do not treat every error as `Optional.empty()`.
- **Found, but resolution fails:** the finder can read a module's descriptor, yet dependencies of that module may still be missing. Check the outcome of `Configuration.resolve` and report errors.
- **Missing location:** `ModuleReference.location()` is an `Optional<URI>`; use `orElse` or check `isPresent` instead of blindly calling `get()`.
- **Class not found after creating a layer:** check the class name, package, package exports, module layer, and class loader used for loading.
- **JAR only on the classpath:** that JAR belongs to the unnamed module; place the JAR on the module path if you want the finder to discover it as an automatic or explicit module.
- **Unstable result ordering:** `findAll()` returns a `Set`; sort by `descriptor().name()` when displaying or comparing results.

## 9. What `ModuleFinder` Does Not Do

`ModuleFinder` does not:

- load or initialize classes of a module;
- execute static initializer code inside a plugin;
- automatically resolve all dependencies;
- automatically create a `ModuleLayer` or class loader;
- verify whether a plugin is safe to run;
- convert JARs on the classpath into named modules.

Therefore, a successful `find` should not be taken as proof that a plugin can run. You must resolve a configuration, create a layer if required by the architecture, verify APIs, and handle class-loading errors. If a plugin comes from an untrusted source, using a module layer does not replace process-level or OS-level sandboxing.

## 10. Checklist When Building a Plugin Discovery Component

- [ ] The plugin path is clearly defined and points to the expected directory/JARs.
- [ ] Use `ModuleFinder.of(...)` to find modules from that path.
- [ ] Use `findAll()` to list modules and sort module names when displaying them.
- [ ] Use `find(name)` to check for a specific plugin and handle `Optional.empty()`.
- [ ] Read `ModuleDescriptor` to verify name, requires, exports, uses/provides, and required metadata.
- [ ] Handle `FindException` for corrupted JARs, invalid descriptors, or conflicting module names.
- [ ] Resolve the configuration with `Configuration.resolve(...)` before creating a layer.
- [ ] Choose `defineModulesWithOneLoader` or `defineModulesWithManyLoaders` according to the class-loader model.
- [ ] Load classes/APIs only after verifying the required module and package.
- [ ] Do not treat a module layer as a security boundary for untrusted plugin code.

## References

1. [Java SE 25 API — ModuleFinder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleFinder.html), factory methods `of`, `ofSystem`, `compose`, `find`, and `findAll`.
2. [Java SE 25 API — ModuleReference](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleReference.html), descriptor, location, and ModuleReader.
3. [Java SE 25 API — ModuleDescriptor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/ModuleDescriptor.html), module metadata.
4. [Java SE 25 API — Configuration](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/Configuration.html), resolving the module graph.
5. [Java SE 25 API — ModuleLayer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ModuleLayer.html), defining layers and loading modules dynamically.
6. [The jar Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html), creating and inspecting modular JARs.