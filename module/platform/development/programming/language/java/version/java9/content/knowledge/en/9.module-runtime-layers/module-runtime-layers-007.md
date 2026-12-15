# Mapping Modules to One or Many Class Loaders

In JPMS, **ModuleLayer** models a collection of resolved modules bound to a class loader or group of class loaders. A module does not merely have a name and a descriptor; when defined in a layer, it also has a relationship with the class loader responsible for loading classes belonging to that module.

The key point to understand is the relationship between **Module**, **ModuleLayer**, and **ClassLoader**:

- A module is defined in a ModuleLayer.
- A ModuleLayer can map its modules to one or more class loaders.
- Multiple modules in the same layer can share a single loader.
- A layer can be built on top of a parent layer, allowing an application to create dynamic module structures per plugin or feature group.
- Whether one module can read another module and whether a class loader can load a class are two related but distinct concerns.

This lesson focuses on how JPMS maps modules to loaders, how to inspect the mapping using current APIs, and how to create a new layer with dedicated loaders when dynamically loading modules.

## 1. ModuleLayer and Class Loaders

**ModuleLayer** is a collection of modules created from a resolved configuration. The layer holds the **Module** objects and relationships with parent layers. It also records how modules in the layer are defined and associated with class loaders.

In a typical Java application, system modules are organized in the platform layer. You can obtain the boot layer via:

~~~java
ModuleLayer.boot()
~~~

The boot layer contains modules started with the runtime and modules included in the initial configuration.

A new layer can be created above the boot layer or another layer. Modules in the new layer can be mapped to individual loaders, a shared loader, or a parent loader depending on how the layer is defined.

### 1.1. Which Loader Is a Module Bound To?

Given a **Module** object, call:

~~~java
ClassLoader loader = module.getClassLoader();
~~~

The **Module.getClassLoader()** method returns the class loader responsible for loading classes of that module. For some platform modules loaded by the bootstrap loader, the result can be **null**. Therefore, do not assume every module has a non-null ClassLoader object.

You can check the loader of a specific class using:

~~~java
ClassLoader loader = SomeType.class.getClassLoader();
Module module = SomeType.class.getModule();
~~~

The result shows which module actually defines the class and which loader defined that class. This is useful when diagnosing plugins, class identity, or class-loading failures.

### 1.2. A Layer Can Use Multiple Loaders

A layer does not equate to a single class loader. When defining a layer, the application selects a loader mapping policy. For example:

- **defineModulesWithOneLoader**: new modules in the layer share a single loader created for the layer.
- **defineModulesWithManyLoaders**: each new module is mapped to its own loader.
- **defineModules**: allows the application to supply a function mapping modules to loaders.

These choices affect class loading, package sharing, and plugin isolation. They do not bypass JPMS readability, exports, or opens rules.

## 2. Distinguishing Readability from Class Loading

To understand module-to-loader mapping, separate three concepts.

### 2.1. Readability

Readability answers the question: **can module A read module B?**

A module typically declares this relationship via **requires** in its module descriptor. Readability can be propagated via **requires transitive** or added via appropriate APIs/options.

Readability affects compilation and access to public types from other modules. It does not dictate which loader defines a class.

### 2.2. Export and Access

Exports determine which packages of a module are allowed for normal access from other modules. Opens determine which packages are opened for deep reflection.

An exported package must still obey Java access modifiers. A package opened for reflection does not automatically make its types importable at compile time.

### 2.3. Class Loading and Class Identity

A class loader is responsible for locating and defining classes. In the JVM, the identity of a class is determined by **its fully qualified class name and its defining class loader**.

Therefore, two classes with the same fully qualified name defined by two different loaders are two distinct types. They are not interchangeable in assignments or casts merely because their class names match.

For example, if two plugins each load their own copy of **com.example.api.Task** via two separate loaders, the JVM may treat them as two incompatible types. If two plugins need to exchange objects through the same interface, ensure that interface is defined by a shared loader readable from both sides.

## 3. Inspecting Module and Loader Mappings via APIs

Current APIs allow direct inspection of layers and module loaders.

### 3.1. Getting a Module's Layer

~~~java
Module module = SomeType.class.getModule();
ModuleLayer layer = module.getLayer();
~~~

**Module.getLayer()** returns the layer containing the defined module. Certain special modules might not be bound to an ordinary layer; handle a null result in such cases.

### 3.2. Getting a Module's Class Loader

~~~java
ClassLoader loader = module.getClassLoader();
~~~

The result may be null for modules loaded by the bootstrap loader. If you need to print information:

~~~java
String loaderName = loader == null
    ? "bootstrap"
    : loader.getName();
~~~

**ClassLoader.getName()** has existed since Java 9. A loader's name can be null if the loader was not named; the name serves only for identification/logging, not as a unique identifier.

### 3.3. Iterating Modules in a Layer

~~~java
ModuleLayer layer = ModuleLayer.boot();

layer.modules().stream()
    .sorted(java.util.Comparator.comparing(Module::getName))
    .forEach(module -> {
        ClassLoader loader = module.getClassLoader();
        String loaderName = loader == null
            ? "bootstrap"
            : String.valueOf(loader.getName());

        System.out.println(
            module.getName() + " -> " + loaderName);
    });
~~~

This snippet illustrates how to list modules and loader names. System modules may be distributed across different loaders; do not assume all modules in the boot layer use the same loader.

### 3.4. Inspecting a Specific Class's Loader

~~~java
Class<?> type = SomeType.class;

System.out.println("class=" + type.getName());
System.out.println("module=" + type.getModule().getName());
System.out.println("loader=" + type.getClassLoader());
~~~

This is an appropriate check when a class is not found, loaded twice, or rejected on a cast. Inspect the class name, module, and defining loader together.

## 4. Creating a New ModuleLayer and Choosing Loader Mapping

The workflow for creating a dynamic layer typically includes these steps:

1. Locate the modules to load using **ModuleFinder**.
2. Obtain the parent layer's configuration, usually **ModuleLayer.boot().configuration()**.
3. Resolve the root modules using **Configuration.resolve(...)**.
4. Define the new layer using one of the **ModuleLayer.defineModules...** methods.
5. Obtain the new layer and look up the modules/loaders to use.
6. Instantiate or invoke entry-point classes according to the plugin architecture.

### 4.1. Finding Modules with ModuleFinder

**ModuleFinder.of(path...)** creates a finder from one or more directories/JARs containing modules.

~~~java
ModuleFinder finder = ModuleFinder.of(pluginPath);
~~~

The finder can discover modules from descriptors in module directories or modular JARs. Paths must point to locations containing valid artifacts. For dependent modules, ensure dependencies can also be found via the corresponding finder or in the parent configuration.

### 4.2. Resolving the Configuration

~~~java
Configuration parentConfiguration =
    ModuleLayer.boot().configuration();

Configuration configuration =
    parentConfiguration.resolve(
        finder,
        ModuleFinder.of(),
        Set.of("com.example.plugin"));
~~~

Where:

- **parentConfiguration** is the parent layer's configuration.
- **finder** finds the plugin modules.
- An empty **ModuleFinder.of()** is used as the finder after parent configuration lookup in the resolution order.
- **Set.of(...)** specifies the root module names to resolve.

The result is a Configuration with a resolved dependency graph. Successful resolution does not mean classes have been loaded; defining the new layer establishes the modules and loaders.

### 4.3. Defining a Layer with One Shared Loader

~~~java
ModuleLayer.Controller controller =
    ModuleLayer.defineModulesWithOneLoader(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader());

ModuleLayer pluginLayer = controller.layer();
~~~

New modules in the layer are mapped to a single loader created by the API with the supplied parent loader. This approach is convenient when plugin modules need to share class identity for packages/types shared by design.

### 4.4. Defining a Layer with Many Loaders

~~~java
ModuleLayer.Controller controller =
    ModuleLayer.defineModulesWithManyLoaders(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader());

ModuleLayer pluginLayer = controller.layer();
~~~

This approach creates a separate loader for each new module. It is useful when you want to isolate class loading between plugin modules. However, classes with the same name belonging to two different modules/loaders can become type-incompatible.

### 4.5. Defining a Layer with a Loader Mapping Function

When fine-grained mapping control is needed, you can use the **ModuleLayer.defineModules(...)** overload accepting a mapping function:

~~~java
Function<String, ClassLoader> loaderFunction =
    moduleName -> chooseLoaderFor(moduleName);

ModuleLayer.Controller controller =
    ModuleLayer.defineModules(
        configuration,
        List.of(ModuleLayer.boot()),
        loaderFunction);
~~~

The function receives a module name and returns the loader used to define that module. Returned loaders must satisfy delegation requirements and be able to load classes needed by the module. Do not use an arbitrary mapping function without understanding class identity and the dependency graph.

**Controller** is the control object for the newly defined layer. In basic scenarios, you only need **controller.layer()**. The controller also provides operations to adjust certain module graph relationships at runtime; use these only when there is a clear design requirement.

## 5. Complete Example: Loading a Plugin in a Separate Layer

The example below has two modules:

- **com.example.api** defines the shared interface.
- **com.example.plugin** provides the implementation.

The host application sits outside the plugin code and creates a new layer to locate the provider. The example uses layer-scoped ServiceLoader to discover the implementation.

Directory structure:

~~~text
workspace/
├── api/
│   ├── module-info.java
│   └── com/example/api/Task.java
└── plugin/
    ├── module-info.java
    └── com/example/plugin/UppercaseTask.java
~~~

### 5.1. API Module

File **api/module-info.java**:

~~~java
module com.example.api {
    exports com.example.api;
}
~~~

File **api/com/example/api/Task.java**:

~~~java
package com.example.api;

public interface Task {
    String execute(String input);
}
~~~

### 5.2. Plugin Module

File **plugin/module-info.java**:

~~~java
module com.example.plugin {
    requires com.example.api;

    provides com.example.api.Task
        with com.example.plugin.UppercaseTask;
}
~~~

File **plugin/com/example/plugin/UppercaseTask.java**:

~~~java
package com.example.plugin;

import com.example.api.Task;

public final class UppercaseTask implements Task {
    public UppercaseTask() {
        System.out.println("plugin-created");
    }

    @Override
    public String execute(String input) {
        return input.toUpperCase(java.util.Locale.ROOT);
    }
}
~~~

### 5.3. Host Named Module Creating the Layer and Loading the Provider

The host is also a named module and shares the exact same API definition with the plugin. File **src/com.example.host/module-info.java**:

~~~java
module com.example.host {
    requires com.example.api;
    uses com.example.api.Task;
}
~~~

File **src/com.example.host/com/example/host/Main.java**:

~~~java
package com.example.host;

import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.List;
import java.util.ServiceLoader;
import java.util.Set;

import com.example.api.Task;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass the plugin module path");
        }

        Path pluginPath = Path.of(args[0]);
        ModuleFinder finder = ModuleFinder.of(pluginPath);
        Configuration configuration =
            ModuleLayer.boot().configuration().resolve(
                finder, ModuleFinder.of(), Set.of("com.example.plugin"));

        ModuleLayer.Controller controller =
            ModuleLayer.defineModulesWithOneLoader(
                configuration,
                List.of(ModuleLayer.boot()),
                ClassLoader.getSystemClassLoader());
        ModuleLayer pluginLayer = controller.layer();

        Module pluginModule = pluginLayer.findModule("com.example.plugin")
            .orElseThrow();
        ClassLoader pluginLoader = pluginModule.getClassLoader();

        System.out.println("plugin-module=" + pluginModule.getName());
        System.out.println("plugin-loader=" + String.valueOf(pluginLoader.getName()));

        Task task = ServiceLoader.load(pluginLayer, Task.class)
            .findFirst()
            .orElseThrow(() -> new IllegalStateException("No plugin provider"));
        System.out.println(task.execute("module layer"));
    }
}
~~~

The host must declare **requires com.example.api** to reference the Task type and **uses com.example.api.Task** so ServiceLoader is permitted to locate services. The plugin declares **requires com.example.api** and **provides ... with ...** as in section 5.2. Both host and plugin thus share the same Task definition; do not mix a Task on the classpath with a Task in a named module because the two classes can share a name without sharing identity.

### 5.4. Compiling and Running with the API in the Boot Layer

Complete structure:

~~~text
src/
├── com.example.api/
│   ├── module-info.java
│   └── com/example/api/Task.java
└── com.example.host/
    ├── module-info.java
    └── com/example/host/Main.java

plugin-src/
└── com.example.plugin/
    ├── module-info.java
    └── com/example/plugin/UppercaseTask.java
~~~

The API and plugin descriptors/implementations were declared in sections 5.1 and 5.2. Compile the API together with the host into the boot layer output:

~~~bash
javac -d out --module-source-path src -m com.example.api,com.example.host
~~~

Compile the plugin separately, using the API already on the module path:

~~~bash
javac --module-path out --module-source-path plugin-src -d plugin-out -m com.example.plugin
~~~

Run the host in the boot layer and pass the path containing the plugin module:

~~~bash
java --module-path out -m com.example.host/com.example.host.Main plugin-out
~~~

When resolving the child configuration, the boot layer's configuration is the parent; thus the plugin's com.example.api dependency is resolved from the parent rather than redefining the API in the child layer. ModuleFinder.of(pluginPath) searches only for the plugin in the passed path. ServiceLoader.load(pluginLayer, Task.class) locates the provider belonging to the child layer for the API's service type in the boot layer.

Output on JDK 24.0.2:

~~~text
plugin-module=com.example.plugin
plugin-loader=null
plugin-created
MODULE LAYER
~~~

ClassLoader.getName() may return null; therefore the example uses String.valueOf and does not assume every loader has a name. The plugin-created line appears when ServiceLoader instantiates the provider, not when ModuleLayer is created.

## 6. Common Loader Mapping Strategies

| Strategy | Mapping | When Suitable |
|---|---|---|
| One loader | Multiple modules share one loader | Plugin modules need to share class identity and packages/APIs by design |
| Many loaders | Each module has its own loader | When separating class loading between modules |
| Custom mapping | Mapping function chooses a loader per module | Integrating with existing loaders or custom class-loading policies |

### 6.1. One Loader

Modules in the layer can see classes defined by the same loader according to module access rules. Sharing a loader does not automatically export all packages. Module descriptors still govern which packages are accessible.

### 6.2. Many Loaders

Each module has its own defining loader. This separates class spaces, but can cause cast errors if two modules define two copies of an API that should have been shared.

A useful principle is to place shared interfaces/DTOs in an API module in a parent layer. Plugins depend only on that API; child layers can provide separate implementations while exchanging objects through the shared API type.

### 6.3. Custom Mapping

Custom mapping fits when an application already has plugin-managing loaders or needs dedicated loaders per group. The mapping function must stay consistent with the module graph and delegation. A custom loader cannot bypass JPMS readability/export rules on its own.

## 7. Common Errors When Mapping Modules to Loaders

### 7.1. ClassCastException Despite Identical Class Names

The cause is usually the same class name being defined by two different loaders. Check:

~~~java
System.out.println(typeA.getName());
System.out.println(typeA.getClassLoader());
System.out.println(typeB.getClassLoader());
System.out.println(typeA == typeB);
~~~

If the two defining loaders differ, the two Class objects are not the same type. Share the API via a parent layer or a single shared loader.

### 7.2. NoClassDefFoundError or ClassNotFoundException

Check these possibilities:

- The module containing the dependency was not found in the finder or parent configuration.
- The module was not resolved into the layer.
- The mapped loader cannot load the dependent class through delegation.
- The module or package name was misspelled.
- The class is not inside the expected package/module artifact.

Use **ModuleFinder**, **Configuration.modules()**, **ModuleLayer.modules()**, and **Module.getClassLoader()** to verify each step.

### 7.3. Layer Created Successfully but Service Not Found

Defining a layer does not guarantee providers will be found. Check:

- The consumer module declares **uses** for the service type.
- The provider module declares **provides ... with ...** for the exact service type.
- The provider module was actually resolved and belongs to the layer.
- Use the right overload **ServiceLoader.load(layer, service)** when locating providers in a custom layer.
- The service type is shared through the right module/class loader so provider and consumer reference the same type.

### 7.4. Mixing Up the Module Path and Classpath

Modules on the module path have descriptors and participate in the module graph. Code on the classpath belongs to the unnamed module. A library placed mistakenly on the classpath may not be resolved as a named module and cannot be located by its expected module name.

Check how artifacts are packaged, module path locations, and the actual launch command.

### 7.5. Assuming Each ModuleLayer Always Creates a New Loader

A layer may be defined with an application-supplied loader or parent loader depending on the mapping policy. Therefore, do not deduce the number of loaders merely from the number of layers. Query **Module.getClassLoader()** on each module to verify the actual mapping.

## 8. Lifecycle and Resource Considerations

ModuleLayer is not an automatic plugin-unloading mechanism. The JVM does not provide a simple operation to unload a layer by name. Whether classes and loaders can be reclaimed depends on having no strong references remaining to the loader, layer, classes, instances, threads, thread context class loaders, callbacks, or associated resources.

If building a plugin system with replaceable versions, design a clear lifecycle:

- Stop accepting new work.
- Close services/connections/threads created by the plugin.
- Remove listeners, callbacks, and thread context class loaders referencing the plugin.
- Clear references to instances, Class, Module, ModuleLayer, and ClassLoader when no longer needed.
- Expect the garbage collector to reclaim loaders only when no strong reference paths remain holding them.

Creating separate layers can help isolate class loading, but does not create a security sandbox. Plugin code still executes in the same process and can use permissions granted to the process. For untrusted plugins, use process boundaries or OS-level isolation mechanisms.

## 9. Checklist for Designing Module-to-Loader Mapping

- Identify which API modules must be shared between the host and plugins.
- Place shared APIs in a parent layer or ensure the same defining loader.
- Resolve dependencies before defining the layer.
- Choose one loader, many loaders, or custom mapping based on class identity requirements.
- Verify the actual loader using **Module.getClassLoader()**.
- Verify the layer using **Module.getLayer()** and **ModuleLayer.modules()**.
- Distinguish readability, exports/opens, and class loading.
- Use **ServiceLoader.load(layer, service)** when discovering providers in dynamic layers.
- Diagnose duplicate class-name errors by inspecting defining class loaders.
- Manage plugin lifecycles and drop references when wanting to release loaders.
- Do not treat ModuleLayer as a security sandbox.

**Design principle:** mapping modules to class loaders is a decision about class identity and class-space organization. Use a shared loader when modules need to share the same API types; use separate loaders when class-space separation is needed; use custom mapping when there is a specific class-loading policy. After defining a layer, inspect the actual loaders and module graph via APIs rather than guessing from the number of modules or layers.