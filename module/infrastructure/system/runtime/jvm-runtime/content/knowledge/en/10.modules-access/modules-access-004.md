# Module Graph Resolution and Module Layers at Startup

When a Java application runs on the module path, the JVM does not simply load every JAR it finds. The Java launcher and module system identify root modules, locate dependent modules, check `requires` relationships, and then construct a valid **module graph**. From the resolved configuration, the JVM creates a **module layer** so modules are loaded and executed by appropriate class loaders.

Distinguishing these two concepts explains why a module present on disk may not be included in the runtime graph, why `requires transitive` affects module readability, why service providers are sometimes not linked automatically, and why an application can fail before `main()` runs.

This lesson belongs to the **Modules and Access** chapter of the RUNTIME_JVM_RUNTIME module. The focus is on the startup resolution process, the roles of root modules and observable modules, service binding, readability/exports/opens relationships, and how to create layers programmatically via the API.

After this lesson, you will be able to:

- Explain how a module graph, module configuration, and module layer differ.
- Identify root modules and observable modules on the module path and runtime image.
- Describe how `requires`, `requires transitive`, and `requires static` affect resolution and readability.
- Explain `exports`, `opens`, `uses`, and `provides` during application execution.
- Use launcher options to observe or adjust the module graph.
- Create `Configuration` and `ModuleLayer` programmatically using Java APIs.
- Diagnose missing-module errors, package conflicts, service binding issues, and module access errors.

## 1. From Module Descriptor to Module Graph

A module has a name and a descriptor specifying its relationships and access permissions. For ordinary named modules, the descriptor is declared in `module-info.java` and compiled into `module-info.class`.

Example:

```java
module com.acme.report {
    requires com.acme.data;
    requires transitive com.acme.api;

    exports com.acme.report.api;
    opens com.acme.report.model to com.acme.json;

    uses com.acme.api.Formatter;
}
```

This descriptor states that:

- `com.acme.report` requires module `com.acme.data`.
- Modules that depend on and read `com.acme.report` can also read `com.acme.api` via the `requires transitive` relationship.
- Package `com.acme.report.api` is exported so modules reading `com.acme.report` can access public types in that package according to Java rules.
- Package `com.acme.report.model` is opened for deep reflection from `com.acme.json`.
- The module uses a service of type `com.acme.api.Formatter`.

When the JVM launches a modular application, the module system must determine which modules belong to the runtime configuration. The result is a resolved dependency graph, not a list of all JARs sitting in a directory.

### 1.1. Three Concepts to Separate

| Concept | Role |
|---|---|
| Module descriptor | Declares module name, dependencies, package exports/opens, and service usage/provision. |
| Module graph / configuration | The set of discovered and resolved modules along with their dependency, readability, and service binding relationships. |
| Module layer | The runtime environment containing the modules of a configuration, bound to one or more parent layers and class loaders. |

`Configuration` represents the resolution result. `ModuleLayer` is the runtime structure created from that configuration. One configuration can be used to create layers with different class loader mappings; therefore, the graph and the layer are closely related but are not the same object.

## 2. Which Modules Does the Module System Search?

Before resolving dependencies, the module system needs to know which modules can be found. This set is commonly called **observable modules**.

Common module sources include:

- **System modules:** modules in the JDK runtime image, typically located via `ModuleFinder.ofSystem()`.
- **Application modules:** modules on the module path, typically specified with `--module-path` or `-p`.
- **Automatic modules:** JARs without `module-info.class` placed on the module path can be treated as automatic modules.
- **Parent configurations/layers:** when creating a new layer via the API, modules in parent layers can participate in resolution through existing relationships.

The module path can contain exploded module directories or modular JARs. The classpath is a different mechanism: code on the classpath belongs to the unnamed module of its corresponding class loader, rather than a regular named module with a descriptor.

### 2.1. Named Module

A named module has an explicit descriptor. Module names must be unique within a configuration. The descriptor tells the module system which modules it requires, which packages it exports, and which services it provides or uses.

To inspect the descriptor inside a JAR:

```bash
jar --describe-module --file libs/com.acme.api.jar
```

To view modules in the runtime image:

```bash
java --list-modules
```

### 2.2. Automatic Module

A JAR without a descriptor placed on the module path can become an automatic module. Its module name is usually taken from the `Automatic-Module-Name` attribute in the manifest if present; otherwise, the name can be derived from the filename according to Java's rules.

Automatic modules have broad characteristics to assist migration:

- They read other modules in the configuration according to automatic module rules.
- Their packages are broadly exported.
- They can depend on many modules that an explicit module could not declare in the same way.

This helps legacy libraries operate on the module path, at the cost of reduced encapsulation and explicitness. When possible, migrate libraries to explicit module descriptors or establish a stable automatic module name in the manifest.

### 2.3. Unnamed Module and Classpath

Code running on the classpath belongs to the unnamed module tied to the corresponding class loader. An unnamed module has no fixed module name and is not declared with `module-info.java`. It can broadly read eligible modules in its layer and exports its own packages under unnamed module rules.

This is why an application can use the classpath alongside some named modules, yet `-cp` must not be confused with `--module-path`. If you need JPMS dependency control and encapsulation, package code as named modules.

## 3. Determining Root Modules

Module resolution starts from a set of **root modules**. From these roots, the module system follows dependencies to find and bring required modules into the configuration.

For an application launched with:

```bash
java --module-path mods -m com.acme.app/com.acme.app.Main
```

module `com.acme.app` is the primary root. The module system reads its descriptor, locates modules declared via `requires`, and then continues processing dependencies of those modules.

Additional root modules can be added with `--add-modules`:

```bash
java --module-path mods \
     --add-modules com.acme.tools,com.acme.metrics \
     -m com.acme.app/com.acme.app.Main
```

Common special values include:

| Value | General Meaning |
|---|---|
| Module name | Adds the named module to the root set. |
| `ALL-DEFAULT` | Adds modules exporting at least one unqualified package to specific modules, as defined by the launcher. |
| `ALL-SYSTEM` | Adds all observable system modules. |
| `ALL-MODULE-PATH` | Adds all modules found on the module path as roots. |

Do not use `ALL-MODULE-PATH` as a default workaround. It can pull unnecessary modules into runtime, expand the resolved module scope, and make conflicts or misconfigurations harder to identify. Prefer explicit roots and dependencies declared in descriptors.

### 3.1. `--limit-modules`

`--limit-modules` restricts the set of observable system modules along with the modules required by the dependency closure of the roots. It is commonly used to construct smaller runtime environments or verify whether an application accidentally depends on unexpected JDK modules.

Example:

```bash
java --limit-modules java.base,java.logging \
     --module-path mods \
     -m com.acme.app/com.acme.app.Main
```

This is only an illustrative example. If `com.acme.app` or a dependency requires another module, resolution will fail. Determine the actual module closure before applying limits in production.

## 4. Resolution Follows `requires` Relationships

Once root modules and module finders are established, the module system resolves dependencies declared in descriptors. An explicit module typically must directly declare the modules it needs to read.

```java
module com.acme.app {
    requires com.acme.service;
}

module com.acme.service {
    requires com.acme.api;
}

module com.acme.api {
    exports com.acme.api;
}
```

If `com.acme.app` is the root, resolution must find `com.acme.service` and `com.acme.api`. If a mandatory dependency does not exist in the set of observable modules, resolution fails before the application enters `main()`.

### 4.1. Regular `requires`

`requires M` declares that the current module depends on module `M`. The current module reads `M`, and resolution must find `M` when this relationship is required at runtime.

This is a direct dependency. If module A needs C's API through B, B reading C does not automatically mean A reads C. A should declare a direct dependency, or B should use `requires transitive` if C's API appears in the contract B exposes to consumers.

### 4.2. `requires transitive`

`requires transitive M` both declares a dependency and propagates readability of `M` to modules that read the current module. It is appropriate when the current module's public API exposes types from `M`.

Example:

```java
module com.acme.service {
    requires transitive com.acme.api;
    exports com.acme.service.api;
}

module com.acme.app {
    requires com.acme.service;
}
```

If types in `com.acme.service.api` have methods accepting or returning types from `com.acme.api`, propagating readability allows `com.acme.app` to read the API module via the service dependency.

Do not attach `transitive` to every dependency. Use it only when the dependent module is genuinely part of the API consumers need to access.

### 4.3. `requires static`

`requires static M` expresses a dependency needed at compile time that may be absent at runtime. If module `M` is present in the runtime configuration, the readability relationship applies; if absent, this dependency does not necessarily fail resolution.

Example:

```java
module com.acme.app {
    requires static com.acme.annotations;
}
```

This is useful for annotations or tools needed only at compile time. However, if runtime code actually invokes a class from the optional module when that module is missing, the application can still fail to load the class. `requires static` does not automatically make every use of a dependency safe when the module is absent.

## 5. Resolution Graph and Readability Are Not the Same Concept

The module graph describes which modules are included in the configuration and their dependency relationships. Readability determines which module can read which other module when checking access to types and members.

Example:

```text
com.acme.app ──requires──> com.acme.service
com.acme.service ──requires transitive──> com.acme.api
```

Once the graph is resolved, `com.acme.app` reads `com.acme.service`; because the second dependency is transitive, `com.acme.app` also reads `com.acme.api`. If `com.acme.service` only declared `requires com.acme.api`, app would not automatically gain readability to API merely because service reads API.

One module reading another is still not enough to access all of its packages. Packages must also be exported or opened appropriately.

## 6. `exports` and `opens` Determine Which Types Are Accessible

`exports` and `opens` are two different mechanisms.

| Directive | Purpose | Access Scope |
|---|---|---|
| `exports p` | Publishes API in package `p`. | Allows modules reading the current module to access public types and permitted public members under Java rules. |
| `exports p to M` | Selective export. | Only listed modules get access to the package's public API. |
| `opens p` | Allows deep reflection on package `p` at runtime. | Supports reflective access to non-public members per reflection/module rules. |
| `opens p to M` | Selective package opening. | Only specified modules receive deep reflection permission. |
| `open module M` | Opens all packages of the module for deep reflection. | Does not equate to exporting all packages as a compile-time API. |

Example:

```java
module com.acme.domain {
    exports com.acme.domain.api;
    opens com.acme.domain.model to com.acme.json;
}
```

Consumers can use public APIs in `com.acme.domain.api`. Framework `com.acme.json` can use deep reflection on the model package under the opened mechanism. Other modules do not automatically receive deep reflection permission into that package.

`--add-exports` and `--add-opens` can add runtime permissions for compatibility or diagnostic purposes:

```bash
java --add-exports java.base/sun.nio.ch=ALL-UNNAMED \
     --add-opens java.base/java.lang=ALL-UNNAMED \
     -jar legacy-app.jar
```

This is an example for code on the classpath (unnamed module). Do not add sweeping JDK internal packages to production configurations. Identify which library needs access and prefer upgrading the library to use supported APIs.

## 7. Service Binding: `uses`, `provides`, and `--bind-services`

JPMS supports service providers through `uses` and `provides` in module descriptors. This connects the module graph with the `ServiceLoader` mechanism.

Example API module:

```java
module com.acme.codec.api {
    exports com.acme.codec.api;
}
```

Application module using the service:

```java
module com.acme.app {
    requires com.acme.codec.api;
    uses com.acme.codec.api.Codec;
}
```

Module providing an implementation:

```java
module com.acme.codec.json {
    requires com.acme.codec.api;
    provides com.acme.codec.api.Codec
        with com.acme.codec.json.JsonCodec;
}
```

`uses` declares the service type the module needs. `provides ... with ...` declares the provider implementation. The provider class does not necessarily need to export its implementation package to consumers; service binding and `ServiceLoader` can instantiate the provider under module system rules.

### 7.1. Why Might a Provider Not Appear?

Simply having the provider module on the module path is not enough to guarantee it enters the configuration. When resolving only `requires` dependencies, provider modules are not always selected if no dependency path leads to them.

Service binding can pull provider modules and their dependencies into the graph when a module uses the corresponding service. In the API, `Configuration.resolveAndBind()` performs resolution with service binding. On the launcher, `--bind-services` requests binding observable service provider modules along with their dependencies.

Example:

```bash
java --module-path mods \
     --bind-services \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

`--bind-services` does not replace `uses` in an explicit module descriptor. A module using a service must declare the service type properly in its module descriptor; when running on the classpath/unnamed module, corresponding provider discovery rules differ.

### 7.2. Service Binding and `ServiceLoader`

Once the provider module has been brought into the layer, the application can use:

```java
ServiceLoader<Codec> codecs = ServiceLoader.load(Codec.class);

for (Codec codec : codecs) {
    System.out.println(codec.getClass().getName());
}
```

In a named module, `uses` is a critical declaration so the module system knows which service the module consumes. When a provider does not appear, check `uses`, `provides`, the module path, service binding, and the class loader/layer where `ServiceLoader` is searching.

## 8. The Resolution Process at Startup

At a high level, launching an application on the module path proceeds as follows:

1. The launcher reads options such as `--module-path`, `--module`, `--add-modules`, `--limit-modules`, and `--bind-services`.
2. The module finder locates observable modules from system modules and the module path.
3. The launcher identifies root modules, typically the main module specified by `-m` plus any additional roots.
4. The module system reads descriptors, finds `requires` dependencies, and constructs the graph.
5. If service binding is enabled, matching provider modules and their dependencies are considered for inclusion in the graph.
6. Resolution checks constraints such as mandatory dependencies, module names, packages, and module relationships.
7. From the resolved configuration, the launcher creates the boot layer and maps modules to class loaders according to runtime policy.
8. The launcher locates the main class in the specified module and begins execution.

```mermaid
flowchart TD
    A[Launcher options] --> B[ModuleFinder: system + module path]
    B --> C[Select root modules]
    C --> D[Read requires and resolve dependencies]
    D --> E{--bind-services enabled?}
    E -->|Yes| F[Add service provider modules and dependencies]
    E -->|No| G[Continue with resolved graph]
    F --> H[Configuration]
    G --> H
    H --> I[Check constraints and package constraints]
    I --> J[Define boot ModuleLayer]
    J --> K[Select main class and run application]
```

Exact ordering may differ between the launcher and APIs, but this model helps identify which stage caused a failure: module discovery, dependency resolution, service binding, layer creation, or application execution.

## 9. Important Launcher Options

| Option | Role |
|---|---|
| `--module-path` or `-p` | Specifies where to locate named/automatic application modules. |
| `--module` or `-m` | Specifies the module and optional main class to run. |
| `--add-modules` | Adds root modules beyond the default root set. |
| `--limit-modules` | Limits the set of observable system modules. |
| `--bind-services` | Performs service binding during resolution to bring eligible provider modules into the graph. |
| `--show-module-resolution` | Prints information about resolved modules and related relationships during startup. |
| `--add-reads` | Adds a readability relationship between a source module and a target module. |
| `--add-exports` | Exports a package of a source module to a target module. |
| `--add-opens` | Opens a package of a source module for deep reflection from a target module. |
| `--patch-module` | Augments or overrides the contents of a module in special scenarios. |

Example observing resolution:

```bash
java --module-path mods \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

When the launcher reports a missing module, check root names, the module path, module names inside descriptors, and mandatory dependencies. When resolution succeeds yet the application encounters `IllegalAccessError` or `InaccessibleObjectException`, check readability and exports/opens rather than continuing to add module paths.

## 10. Creating Module Layers with the Java API

Java provides APIs in `java.lang.module` and `java.lang.ModuleLayer` to locate modules, resolve configurations, and create new layers programmatically.

Key classes:

- `ModuleFinder`: locates modules from the system image, directories, or JARs.
- `ModuleReference`: reference to a discovered module.
- `Configuration`: resolution result of a module graph.
- `ModuleLayer`: runtime layer containing defined modules.
- `ModuleLayer.Controller`: controller object for a layer to add certain reads/exports/opens relationships within API permissions.

### 10.1. Finding Modules and Resolving a Configuration

Example assuming plugin modules reside in a `plugins` directory and need the parent boot configuration:

```java
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.Set;

ModuleFinder finder = ModuleFinder.of(Path.of("plugins"));
Configuration parent = ModuleLayer.boot().configuration();

Configuration configuration = parent.resolve(
        finder,
        ModuleFinder.of(),
        Set.of("com.acme.plugin")
);
```

Parameters of `resolve` include:

1. A "before" finder containing new module sources to search first.
2. An "after" finder used for modules after the parent configuration under the API model.
3. The set of root modules to resolve.

In this example, `com.acme.plugin` is the root. Its dependencies are searched across the finders and parent configuration. If a mandatory module is not found or the graph is invalid, resolution throws an error such as `FindException` or `ResolutionException`.

If service binding is needed, use `resolveAndBind()`:

```java
Configuration configuration = parent.resolveAndBind(
        finder,
        ModuleFinder.of(),
        Set.of("com.acme.plugin")
);
```

`resolveAndBind()` considers observable service providers under service binding rules, based on services used by modules in the graph.

### 10.2. Creating a Layer with One Class Loader

```java
import java.util.List;

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithOneLoader(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader()
);

ModuleLayer pluginLayer = controller.layer();
```

`defineModulesWithOneLoader()` maps all new modules in the configuration to a single shared class loader (along with the supplied parent loader relationship). This is suitable when modules in the layer can share namespaces and packages under loader constraints.

### 10.3. Creating a Layer with Many Class Loaders

```java
import java.util.List;

ModuleLayer.Controller controller = ModuleLayer.defineModulesWithManyLoaders(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader()
);

ModuleLayer pluginLayer = controller.layer();
```

`defineModulesWithManyLoaders()` creates separate loaders for new modules in the layer according to API rules. This is useful when class loader isolation at the module level is needed, though it does not mean every dependency is completely isolated: modules still maintain readability and parent layer relationships.

### 10.4. Supplying a Custom Class Loader Mapping

`ModuleLayer.defineModules()` accepts a mapping function from module name to class loader. This is more flexible but requires the designer to ensure the chosen loader is consistent with modules, packages, and parent relationships. If modules with conflicting packages are mapped to the same loader, layer creation can fail.

### 10.5. A Layer Does Not Automatically Replace the Thread Context Class Loader

Creating a `ModuleLayer` does not automatically make every framework or `ServiceLoader` in the application use the new layer's loader. When discovery against a plugin layer is needed, pass the appropriate loader/layer explicitly or set the thread context class loader within the scope of the work and restore it afterward.

## 11. Boot Layer and Child Layers

The launcher creates the boot layer from the runtime module graph when starting a modular application. You can obtain this layer with:

```java
ModuleLayer boot = ModuleLayer.boot();
```

An application can create child layers to load plugins or dynamic module groups. A child layer can have one or more parent layers. Modules in a child layer can read modules from parents according to configured dependencies and visibility.

Conceptual example:

```text
Boot layer
├── java.base
├── java.logging
├── com.acme.api
└── com.acme.host
     |
     +-- Plugin layer A
     |    └── com.acme.plugin.a
     |
     +-- Plugin layer B
          └── com.acme.plugin.b
```

Two plugin layers can use different implementation versions if the graph, packages, and class loaders are designed properly. APIs exchanged between the host and plugins should reside in the shared boot/parent layer to preserve consistent class identity.

### 11.1. Adding reads/exports/opens via Controller

`ModuleLayer.Controller` provides methods such as `addReads`, `addExports`, and `addOpens` to adjust module relationships within the controller's authority.

Illustrative example:

```java
Module hostModule = Host.class.getModule();
Module pluginModule = pluginLayer.findModule("com.acme.plugin")
        .orElseThrow();

controller.addReads(pluginModule, hostModule);
```

This operation mutates readability relationships at runtime. It should not be used as a substitute for a proper descriptor when that relationship is a stable part of the design. For long-term public APIs, declare `requires`, `exports`, or `opens` in the descriptor.

## 12. Common Errors When Resolving Graphs or Creating Layers

| Error | Typical Stage | Cause to Inspect |
|---|---|---|
| `FindException` | Finding modules | Module not found, wrong module path, unreadable JAR/module descriptor, or module lookup failure. |
| `InvalidModuleDescriptorException` | Reading descriptor | Invalid `module-info.class` or module metadata. |
| `ResolutionException` | Resolving graph | Graph fails resolution constraints, such as package conflicts or incompatible module constraints; missing modules are typically reported via `FindException`. |
| `LayerInstantiationException` | Creating layer | Unable to map modules into a valid loader/layer, e.g., package and class loader constraints violated. |
| `IllegalAccessError` | Linking/execution | Module cannot read another module or package is not appropriately exported. |
| `InaccessibleObjectException` | Runtime reflection | Package is not opened for deep reflection from the accessing module. |
| `ServiceConfigurationError` | Service discovery | Invalid provider, inability to instantiate provider, or mismatched service configuration. |
| `NoClassDefFoundError` | Loading/linkage after resolution | Runtime class/dependency cannot be supplied by the corresponding loader. |

Exact error messages depend on JDK version and launch path. Read the root cause (`Caused by`) and determine which stage failed before changing module descriptors.

### 12.1. Missing Required Module

If module `com.acme.service` declares `requires com.acme.api` yet the API module is absent from the module path or an appropriate parent configuration, resolution cannot complete. Verify the actual module name with `jar --describe-module`, rather than relying solely on the JAR filename.

### 12.2. Split Packages and Loader Mapping

Two modules containing the same package can conflict during resolution or layer creation, especially when mapped to the same class loader. Consolidate the package into one module, adjust package boundaries, or redesign the loader mapping. Do not try to resolve split packages by adding `--add-exports`; exporting does not merge two packages into one.

### 12.3. Readability Exists but Package Is Not Exported

Module A has `requires B`, yet if B does not export the package containing the type A accesses, A still cannot use public types in that package under module rules. Add the appropriate export in B's descriptor or use a qualified export if permission is meant only for A.

### 12.4. Reflection Requires Opens

A framework may locate a class yet fail to access private fields/constructors via reflection. In that case, check `opens` or `--add-opens`; adding `requires` or `--add-exports` may not solve deep reflection.

### 12.5. Provider Is Not Linked

If a provider module exists on the module path yet no `requires` path reaches it, the provider might not be included in the configuration. Check `uses` on the consumer, `provides` on the provider, and use service binding (`resolveAndBind()` or `--bind-services`) when appropriate.

## 13. Tools for Observing Module Resolution

### 13.1. Viewing Modules in the Runtime Image

```bash
java --list-modules
```

This command lists observable modules according to the runtime and current launcher options. When inspecting application modules, pass the corresponding `--module-path` with the command.

### 13.2. Viewing Descriptors in a JAR

```bash
jar --describe-module --file mods/com.acme.app.jar
```

Check the module name, `requires`, `exports`, `opens`, `uses`, and `provides`. For automatic modules, the tool may report the module name derived from the JAR.

### 13.3. Viewing the Graph at Startup

```bash
java --module-path mods \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

The output shows which modules are resolved and which modules serve as dependencies. When needed, combine with `--bind-services` to verify whether provider modules enter the graph.

### 13.4. Static Dependency Analysis

```bash
jdeps --module-path mods --check com.acme.app
```

`jdeps` helps analyze dependencies and certain module issues at the bytecode level. It does not replace running the application with the actual launcher options, class loaders, and service binding.

### 13.5. Inspecting from Java Code

```java
ModuleLayer layer = ModuleLayer.boot();

layer.modules().stream()
        .map(Module::getName)
        .sorted()
        .forEach(System.out::println);
```

You can use `layer.findModule("com.acme.api")` to look up a module by name, or `layer.configuration()` to inspect the resolved configuration. For child layers, inspect parent layers and the specific module's loader as well.

## 14. Lab Exercise: Resolving a Plugin Module at Startup

Create three small modules:

```text
mods/
├── com.acme.codec.api.jar
├── com.acme.codec.json.jar
└── com.acme.app.jar
```

API module:

```java
module com.acme.codec.api {
    exports com.acme.codec.api;
}
```

```java
package com.acme.codec.api;

public interface Codec {
    String name();
}
```

Provider module:

```java
module com.acme.codec.json {
    requires com.acme.codec.api;
    provides com.acme.codec.api.Codec
        with com.acme.codec.json.JsonCodec;
}
```

```java
package com.acme.codec.json;

import com.acme.codec.api.Codec;

public final class JsonCodec implements Codec {
    public String name() {
        return "json";
    }
}
```

Application module:

```java
module com.acme.app {
    requires com.acme.codec.api;
    uses com.acme.codec.api.Codec;
}
```

```java
package com.acme.app;

import com.acme.codec.api.Codec;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader.load(Codec.class)
                .forEach(codec -> System.out.println(codec.name()));
    }
}
```

### Step 1: Compile Modules

Compile the API first, then use a module path containing the API to compile the provider and app. You can use `javac --module-source-path` if organizing sources in a module layout, or build each module individually into corresponding output directories.

### Step 2: Run Without Service Binding

```bash
java --module-path mods \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

Observe the graph. The app module requires the API, yet the provider is not necessarily resolved just because the provider JAR sits on the module path.

### Step 3: Run With Service Binding

```bash
java --module-path mods \
     --bind-services \
     --show-module-resolution \
     -m com.acme.app/com.acme.app.Main
```

Observe that the provider module is pulled into the graph and `ServiceLoader` discovers `JsonCodec`.

### Step 4: Try Removing `uses`

Remove `uses com.acme.codec.api.Codec` from the app descriptor, recompile, and run with `--bind-services`. The provider may no longer be linked as before; when code in a named module calls `ServiceLoader.load(Codec.class)` without the module declaring `uses`, the API rejects the request with `IllegalCallerException`. This demonstrates that the consumer descriptor is part of the module contract.

### Step 5: Create a Child Layer via the API

Write a host class that uses `ModuleFinder.of(pluginPath)`, calls `resolveAndBind()` with the plugin root module, and then creates a layer via `defineModulesWithOneLoader()` or `defineModulesWithManyLoaders()`. Use `layer.modules()` to print the created modules and use `ServiceLoader.load(layer, Codec.class)` when discovering providers in a specific layer.

### Results Table to Record

| Run | Root Modules | Service Binding | Resolved Modules/Providers | Result |
|---|---|---|---|---|
| A | `com.acme.app` | Off | Record actual graph | Note whether the provider appears. |
| B | `com.acme.app` | On | Record actual graph | Verify provider and `ServiceLoader` output. |
| C | `com.acme.app` | On, `uses` removed | Record actual graph | Compare errors/warnings and provider discovery. |
| D | Plugin root in API | `resolveAndBind()` | Record configuration/layer | Check parent layer, loader mapping, and service discovery. |

## 15. Process for Diagnosing Module Startup Errors

When an application fails to start on the module path, isolate the problem by stage:

1. **Check the launcher command.** Verify `--module-path`, `-m`, root modules, and additional environment variables.
2. **Check module descriptors.** Use `jar --describe-module` to confirm module names and directives.
3. **Check observable modules.** Confirm JARs are on the right module path, system modules exist in the runtime image, and derived module names match expectations.
4. **Check dependency closure.** Trace each `requires`, especially transitive dependencies and `requires static`.
5. **Check service binding.** Verify `uses`, `provides`, `--bind-services`, or `resolveAndBind()`.
6. **Check readability and package access.** Distinguish missing `requires`, missing `exports`, and missing `opens`.
7. **Check layer and loader mapping.** For dynamic layers, inspect parent layers, root modules, single-loader/multi-loader choice, and split packages.
8. **Observe the graph.** Use `--show-module-resolution`, `jdeps`, and `Configuration`/`ModuleLayer` APIs to determine which modules were resolved.
9. **Reproduce with the exact JDK and artifacts.** Use the same runtime image, module path, flags, and deployment order as the failing environment.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Every JAR on the module path is automatically resolved. | The module path supplies observable modules; roots and dependency/service binding decide which modules enter the configuration. |
| `requires transitive` is just another syntax for `requires`. | It propagates readability to modules that read the current module. |
| `requires static` guarantees the optional class is always present at runtime. | It allows the dependency to be absent at runtime; if code actually uses the missing class, errors can still occur. |
| `exports` and `opens` are identical. | `exports` publishes APIs; `opens` enables runtime deep reflection. |
| `--bind-services` automatically finds every provider regardless of consumers. | Service binding relies on declared service usage and observable providers according to module system rules. |
| Module graph and module layer are the same thing. | Configuration represents resolution results; a layer is the runtime structure created from a configuration. |
| `--add-exports` fixes a module missing from the module path. | It only adjusts related package export/readability; it does not supply missing modules/JARs. |
| Creating a new layer automatically makes frameworks use that layer's loader. | Appropriate layers/loaders must be passed to service discovery, or the TCCL adjusted within the needed scope. |
| `--add-modules ALL-MODULE-PATH` is the best way to fix missing modules. | It widens the root set; identify actual dependencies and declare them properly in descriptors. |

## 17. Self-Check

**Scenario 1:** `com.acme.app` is the root and declares `requires com.acme.service`. `com.acme.service` declares `requires com.acme.api`. Which modules must be present in the configuration?

**Hint:** App, service, and API must all be resolved because this is a mandatory dependency closure.

**Scenario 2:** Module B declares `requires transitive C`; module A only has `requires B`. Does A read C?

**Hint:** Yes. `transitive` propagates readability to modules reading B.

**Scenario 3:** Module A reads B, but B does not export package `p`. Can A access public types in `p`?

**Hint:** Not under normal module rules; readability does not substitute for exports.

**Scenario 4:** A framework needs to access private fields via reflection. Should you check `exports` or `opens`?

**Hint:** `opens` allows deep reflection; qualified opens can be used if only that framework needs access.

**Scenario 5:** A provider module is on the module path yet does not appear in the layer. What should be checked?

**Hint:** `uses` on the consumer, `provides` on the provider, service binding via `--bind-services` or `resolveAndBind()`, and the module finder.

**Scenario 6:** `Configuration.resolve()` succeeds, yet layer creation fails. What should be checked?

**Hint:** Loader mapping, package constraints, parent layers, and `LayerInstantiationException` details.

## Conclusion

Module resolution begins from root modules, locates dependencies within observable modules, and produces a configuration representing the resolved graph. `requires` establishes dependencies; `requires transitive` propagates readability; `requires static` allows runtime-optional dependencies. `exports` controls public APIs, `opens` controls deep reflection, and `uses`/`provides` connects service providers with service binding. From the configuration, the JVM creates module layers and maps modules to class loaders. When diagnosing startup errors, identify whether the failure lies in module discovery, dependency resolution, service binding, access permissions, or layer creation; then inspect the exact descriptors, launcher options, and runtime graph.
