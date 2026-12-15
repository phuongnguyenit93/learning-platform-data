# Class Identity in Multi-Loader and Modular Environments

In Java, a class's fully qualified name alone is not enough to identify a type at runtime. The JVM also considers the class loader that defined the class. Therefore, two classes with the same binary name but defined by two different class loaders are two distinct types: they are not interchangeable in assignments, casts, or `instanceof` checks.

JPMS adds another layer of organization: modules and ModuleLayers. The same module name can appear in two independent ModuleLayers. When a module is defined in each layer with its own class loader, the classes inside also have distinct identities. Understanding the relationship between binary name, defining class loader, Module, and ModuleLayer helps prevent `ClassCastException`, linkage errors, and loading the wrong API version in plugin applications.

This lesson focuses on current class identity and module identity mechanisms, with examples runnable on Java 17 or later.

## Learning Objectives

After this lesson, you will be able to:

- Explain why class identity depends on both the binary name and the defining class loader.
- Distinguish class name, class loader, runtime package, Module, and ModuleLayer.
- Describe how parent delegation affects finding and defining classes.
- Understand why the same class name can represent two incompatible types.
- Recognize cast errors, `ClassCastException`, `ClassNotFoundException`, and `LinkageError` in multi-loader environments.
- Use APIs such as `Class.getClassLoader()`, `Class.getModule()`, `Module.getLayer()`, and `ModuleLayer.findLoader()` for diagnostics.
- Create two independent ModuleLayers containing the same module name and verify class identity.
- Design API boundaries so plugins properly share data types and interfaces.

## 1. Class Identity in the JVM

### 1.1. Binary Name Alone Is Not Enough to Identify a Class

A Java class has a binary name, for example:

~~~text
com.acme.model.Token
~~~

The binary name is the fully qualified name of the type according to Java rules. However, when the JVM loads a class, the type's identity is also bound to the class loader that defined it.

You can remember the rule as:

~~~text
Class identity = binary name + defining class loader
~~~

Two classes simply having the same name are not necessarily the same type. If loader A defines `com.acme.model.Token` and loader B also defines a class with that binary name, the JVM considers them two different classes.

This has direct consequences:

- `ClassA == ClassB` returns `false`.
- `ClassA.isAssignableFrom(ClassB)` returns `false` if there is no compatible inheritance relationship.
- An object of ClassB cannot be cast to ClassA.
- `instanceof ClassA` does not match an object created from ClassB.
- Two classes can have identical names, fields, and methods yet remain incompatible.

### 1.2. Who Is the Defining Class Loader?

The defining class loader is the loader that actually creates the class definition in the JVM, typically via `defineClass(...)`. A loader may ask its parent or another loader to find a class. The loader that finds and returns the class is not necessarily the defining loader of that class.

For example, a child loader calls `loadClass("java.lang.String")`. Parent delegation passes the request up to the bootstrap loader, and the bootstrap loader defines String. The child loader merely receives back the existing Class object.

Therefore, it is necessary to distinguish:

- **Initiating loader:** the loader that initiates the request to load the class.
- **Defining loader:** the loader that actually defines the class.

When checking identity, `Class.getClassLoader()` returns the class's defining loader. For classes defined by the bootstrap loader, the return value is `null`.

### 1.3. The Class Object Is the Runtime Representation of a Type

Each loaded type has a representing `java.lang.Class` object. You can compare two types using:

~~~java
Class<?> first = objectA.getClass();
Class<?> second = objectB.getClass();

System.out.println(first == second);
System.out.println(first.getName());
System.out.println(first.getClassLoader());
~~~

Do not rely solely on comparing `getName()` to decide whether two objects have the same type. Compare Class objects or use appropriate assignability checks.

## 2. ClassLoader and Type Namespaces

### 2.1. Each Loader Creates Its Own Namespace

A class loader manages finding, loading, and defining classes. When two independent loaders define a class with the same binary name, each loader creates a separate type in its own namespace.

~~~text
Loader A
└── com.acme.model.Token  -> Class A

Loader B
└── com.acme.model.Token  -> Class B
~~~

Although both classes have the same binary name, Class A and Class B are not identical. The JVM does not merge them simply because their package and class names match.

Within the same defining loader, attempting to redefine a class that already has the same binary name typically results in a `LinkageError` due to duplicate class definition. Two different loaders can define classes with the same name without encountering a definition conflict in that way.

### 2.2. Parent Delegation

Standard ClassLoaders typically use the parent-first model:

1. Check whether the class has already been loaded by the loader.
2. Ask the parent loader to load the class.
3. If the parent cannot find it, the current loader finds and defines the class.

This model helps ensure platform types and shared APIs are loaded consistently. For example, multiple plugins can see the same API interface from a parent loader.

A custom class loader may alter the search order, such as child-first for certain plugin libraries. This is useful when a plugin needs its own library version, but it can also easily create two copies of the same API or data type.

Do not change delegation arbitrarily. Determine which packages must be shared and which packages need isolation before implementing a custom loader.

### 2.3. Common Loaders

In a modern JVM, the following are commonly encountered:

| Loader | Role |
| --- | --- |
| Bootstrap loader | Loads core runtime platform classes |
| Platform class loader | Loads Java platform modules and libraries |
| System/Application class loader | Loads classes from the application class path or module path according to launch configuration |
| Custom class loader | Loads classes from application-managed sources, such as plugins, dynamically generated bytecode, or custom class repositories |

You can inspect some standard loaders:

~~~java
System.out.println(String.class.getClassLoader());
System.out.println(ClassLoader.getPlatformClassLoader());
System.out.println(ClassLoader.getSystemClassLoader());
~~~

`String.class.getClassLoader()` typically prints `null` because String is defined by the bootstrap loader. The platform and system loaders are concrete ClassLoader objects.

### 2.4. Runtime Package and Package-Private Access

Package-private access is not based solely on the package name string in source code. A runtime package is determined by both the package name and the defining class loader. Therefore, two classes with the same package name but defined by two different loaders do not belong to the same runtime package.

For example, two classes both declaring:

~~~java
package com.acme.internal;
~~~

but loaded by loader A and loader B cannot access each other's package-private members. A package-private class in loader A does not become accessible just because a class in loader B also has the same package name.

This is a key reason why plugins with separate class loaders need explicit public APIs to exchange data.

## 3. Module Identity and ModuleLayer

### 3.1. Modules Are Units of Encapsulation and Access Control

In JPMS, a module has a name and a descriptor. The descriptor declares dependencies, exported packages, opened packages, and services that the module uses or provides.

A class defined in a named module can retrieve its runtime module:

~~~java
Module module = SomeType.class.getModule();

System.out.println(module.getName());
System.out.println(module.isNamed());
System.out.println(module.getLayer());
~~~

`Class.getModule()` returns the Module object associated with the class. The Module object provides the module name, named/unnamed status, and the layer containing that module.

### 3.2. Module Name Is Not Module Object Identity

The module name is the name declared in `module-info.java`, such as `sample.model`. This name identifies the module within a configuration/layer graph, but it is not a globally unique identifier across all ModuleLayers in the JVM.

Two independent ModuleLayers can contain two instances of a module with the same name `sample.model`. In that case:

- `firstModule.getName()` and `secondModule.getName()` can be equal.
- `firstModule == secondModule` is still `false`.
- The two Module objects belong to two different ModuleLayers.
- Classes defined by separate loaders in the two layers also have distinct class identities.

Therefore, logs that record only the module name may be insufficient to distinguish two loaded instances. When diagnosing plugins, log the module name, layer, and class loader.

### 3.3. ModuleLayer Organizes the Runtime Module Graph

A ModuleLayer is a collection of modules defined in the JVM along with relationships to parent layers. A layer can be created from a Configuration:

~~~java
Configuration configuration = ModuleLayer.boot()
        .configuration()
        .resolve(
                pluginFinder,
                ModuleFinder.of(),
                Set.of("sample.model")
        );

ModuleLayer layer = ModuleLayer.boot()
        .defineModulesWithOneLoader(
                configuration,
                ClassLoader.getSystemClassLoader()
        );
~~~

In the example above, `ModuleFinder` locates the plugin module, `resolve` builds a valid configuration, and `defineModulesWithOneLoader` defines the module in the new layer using a loader created by the layer.

Commonly used APIs:

- `ModuleLayer.boot()`: gets the boot layer.
- `ModuleLayer.findModule(name)`: finds a module directly in the layer.
- `ModuleLayer.findLoader(name)`: gets the loader used for the module in the layer.
- `ModuleLayer.modules()`: gets the modules belonging directly to the current layer.
- `Module.getLayer()`: finds the layer containing a named module.

`ModuleLayer.modules()` does not automatically include modules from parent layers. To inspect parent modules, traverse the parent layer relationships.

### 3.4. One Loader and Many Loaders

JPMS provides multiple ways to define modules in a layer:

- `defineModulesWithOneLoader`: uses one class loader for the new modules in the layer.
- `defineModulesWithManyLoaders`: creates a separate loader for each new module.
- `defineModules`: allows the application to supply a function mapping module names to loaders.

A shared loader makes it easier for modules in the layer to share class loading. Many loaders create separate namespaces per module, but increase API design and type-exchange requirements.

Regardless of the chosen approach, class identity must still be understood in terms of binary name and defining loader. ModuleLayer does not merge two classes defined by two different loaders.

## 4. Class Identity in Named Modules

### 4.1. Same Module Name in Two Layers Can Still Be Two Different Types

Suppose a module `sample.model` contains:

~~~java
package com.acme.model;

public final class Token {
    public String value() {
        return "shared-name";
    }
}
~~~

An application can locate that module from the same plugin directory and create two independent ModuleLayers. Each layer defines `sample.model` with its own loader.

~~~text
Boot layer
   |
   +-------------------------+
   |                         |
   v                         v
Layer A                  Layer B
sample.model             sample.model
Loader A                 Loader B
   |                         |
   v                         v
com.acme.model.Token     com.acme.model.Token
Class A                  Class B
~~~

Both classes have the same binary name and module name, but different defining loaders. Therefore, the Class objects differ, and an object created from Class B cannot be cast to Class A.

### 4.2. Module Encapsulation Still Applies

A class loader can find and load a class, but loading successfully does not automatically grant API access across module boundaries.

For another module to access a public type in the usual way, the package-owning module must export that package and the calling module must read that module. `requires` establishes readability; `exports` makes the package accessible for normal access.

`opens` is for deep reflection into a package. It does not export the package, does not make classes the same type, and does not change class identity.

### 4.3. Classpath and Unnamed Modules

Code running on the classpath typically belongs to the unnamed module of the corresponding class loader. Each class loader has its own unnamed module. Therefore, the same class name loaded by two custom loaders can also belong to two different unnamed modules.

You can check with:

~~~java
Module module = SomeType.class.getModule();

System.out.println(module.isNamed());
System.out.println(module.getName());
~~~

For an unnamed module, `isNamed()` is `false` and `getName()` returns `null`. Do not use the module name to distinguish classes in unnamed modules; check the defining loader and the Class object.

## 5. Loading Classes and Diagnosing Identity

### 5.1. ClassLoader.loadClass

Once you have an appropriate loader, you can request loading a class:

~~~java
ClassLoader loader = layer.findLoader("sample.model");
Class<?> type = loader.loadClass("com.acme.model.Token");
~~~

`loadClass` takes a binary name and returns a Class object. It can throw `ClassNotFoundException` if the loader cannot find the class. This operation does not imply that the module has exported the package to the calling module.

### 5.2. Class.forName

Overloads of `Class.forName` behave differently:

~~~java
Class<?> typeA = Class.forName("com.acme.model.Token");

Class<?> typeB = Class.forName(
        "com.acme.model.Token",
        false,
        loader
);

Class<?> typeC = Class.forName(
        module,
        "com.acme.model.Token"
);
~~~

- `Class.forName(String)` finds the class using the caller's loader and initializes the class.
- `Class.forName(String, boolean, ClassLoader)` lets you specify the loader and choose whether to initialize.
- `Class.forName(Module, String)` finds the class in a specific module; returns `null` if the module does not contain that class and does not initialize the class.

When working with multiple layers, specifying the module or loader explicitly helps avoid accidentally loading a class from the application loader instead of the plugin loader.

### 5.3. Inspection APIs

| API | Information |
| --- | --- |
| `type.getName()` | Binary name of the class |
| `type.getClassLoader()` | Defining class loader; may be `null` for the bootstrap loader |
| `type.getModule()` | Module object containing the class |
| `type.getModule().getName()` | Module name, or `null` for an unnamed module |
| `type.getModule().getLayer()` | ModuleLayer containing the named module |
| `type.isAssignableFrom(other)` | Checks type assignability based on type hierarchy |
| `type.isInstance(object)` | Checks whether an object is an instance of the type |
| `layer.findLoader(moduleName)` | Loader used by the layer for the module |

When logging plugin errors, include at least the binary name, module name, ModuleLayer, and defining loader. When an exact comparison is needed, compare Class objects and Module objects directly.

## 6. Runnable Example: Same Module Name, Different Class Identity

This example compiles a single `sample.model` module into a plugin directory. The application creates two independent ModuleLayers from that same module, then loads the same binary name through each layer's loader.

Source structure:

~~~text
src/
├── sample.model/
│   ├── module-info.java
│   └── com/acme/model/Token.java
└── launcher.app/
    ├── module-info.java
    └── com/acme/launcher/Main.java
~~~

### 6.1. The sample.model Module

File `src/sample.model/module-info.java`:

~~~java
module sample.model {
    exports com.acme.model;
}
~~~

File `src/sample.model/com/acme/model/Token.java`:

~~~java
package com.acme.model;

public final class Token {
    public String value() {
        return "shared-name";
    }
}
~~~

The package is exported so the example can use the public type across module boundaries. Exporting does not turn the two loaded copies in the two layers into the same Class object.

### 6.2. The launcher.app Module

File `src/launcher.app/module-info.java`:

~~~java
module launcher.app {
}
~~~

File `src/launcher.app/com/acme/launcher/Main.java`:

~~~java
package com.acme.launcher;

import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.Set;

public final class Main {
    private static ModuleLayer createLayer(ModuleFinder finder) {
        Configuration configuration = ModuleLayer.boot()
                .configuration()
                .resolve(
                        finder,
                        ModuleFinder.of(),
                        Set.of("sample.model")
                );

        return ModuleLayer.boot().defineModulesWithOneLoader(
                configuration,
                ClassLoader.getSystemClassLoader()
        );
    }

    public static void main(String[] args) throws Exception {
        ModuleFinder finder = ModuleFinder.of(Path.of("plugins"));

        ModuleLayer firstLayer = createLayer(finder);
        ModuleLayer secondLayer = createLayer(finder);

        Class<?> first = firstLayer.findLoader("sample.model")
                .loadClass("com.acme.model.Token");

        Class<?> second = secondLayer.findLoader("sample.model")
                .loadClass("com.acme.model.Token");

        Object secondInstance = second.getDeclaredConstructor()
                .newInstance();

        System.out.println("binary name=" + first.getName());
        System.out.println("same binary name="
                + first.getName().equals(second.getName()));
        System.out.println("same module name="
                + first.getModule().getName()
                        .equals(second.getModule().getName()));
        System.out.println("same Module object="
                + (first.getModule() == second.getModule()));
        System.out.println("same ModuleLayer="
                + (first.getModule().getLayer()
                        == second.getModule().getLayer()));
        System.out.println("same defining loader="
                + (first.getClassLoader() == second.getClassLoader()));
        System.out.println("same Class object=" + (first == second));
        System.out.println("assignable="
                + first.isAssignableFrom(second));

        try {
            first.cast(secondInstance);
            System.out.println("cross-layer cast=unexpected success");
        } catch (ClassCastException expected) {
            System.out.println("cross-layer cast=ClassCastException");
        }
    }
}
~~~

`createLayer` resolves the same module name from the same finder each time it is called. Each `defineModulesWithOneLoader` call creates a new layer and a new loader. Therefore, the two loaded classes have the same name but different defining loaders.

### 6.3. Compiling and Running with Java 17+

From the directory containing `src`, compile the plugin module into the `plugins` directory:

~~~bash
javac --release 17 --module-source-path src -d plugins -m sample.model
~~~

Compile the launcher application into the `mods` directory:

~~~bash
javac --release 17 --module-source-path src -d mods -m launcher.app
~~~

Run the application from the project directory so the relative `plugins` path is found:

~~~bash
java --module-path mods -m launcher.app/com.acme.launcher.Main
~~~

Stdout output:

~~~text
binary name=com.acme.model.Token
same binary name=true
same module name=true
same Module object=false
same ModuleLayer=false
same defining loader=false
same Class object=false
assignable=false
cross-layer cast=ClassCastException
~~~

The output demonstrates:

1. Both classes have the same binary name.
2. Both Module objects have the same module name but different identities.
3. The two ModuleLayers and defining class loaders are different.
4. The two Class objects are different and are not assignment-compatible.
5. Casting an object from the second layer to the Class from the first layer causes `ClassCastException`.

## 7. Common Errors in Multi-Loader Environments

### 7.1. ClassCastException Despite Matching Class Names

The cause is usually an object created from a class version defined by another loader. Check:

~~~java
System.out.println(object.getClass().getName());
System.out.println(object.getClass().getClassLoader());
System.out.println(expectedType.getClassLoader());
System.out.println(expectedType.isInstance(object));
~~~

The architectural solution is to use a shared API loaded from a parent loader or parent layer. Avoid having both the application and plugins load separate copies of interfaces or DTOs they need to exchange.

### 7.2. LinkageError from Duplicate Definitions in the Same Loader

If a single loader attempts to define the same binary name multiple times, the JVM may throw `LinkageError`. Check the class cache, lookup order, and `findClass` logic of your custom loader.

If you need to load two independent versions, use two loaders or two layers with clear boundaries, while designing APIs to exchange data through a common type.

### 7.3. ClassNotFoundException and NoClassDefFoundError

- `ClassNotFoundException` typically occurs when the application calls a class-loading API by name and the loader cannot find the class.
- `NoClassDefFoundError` occurs when the JVM requires a dependency class whose definition cannot be provided at runtime.
- `LinkageError` is the category of linkage errors that can appear when a class is loaded but definitions or linkage constraints are incompatible.

Distinguish class-lookup errors from identity errors and module-resolution errors. They can have different root causes even though they appear during plugin loading.

### 7.4. Accidentally Loading an API from a Child Layer

If a plugin packages a copy of an API that the application already has in a parent layer, the resolver or a custom loader may create two copies of the API. The provider may implement the child-layer interface while the consumer expects the parent-layer interface.

A safer design:

- Place the shared API module in the parent layer.
- Have plugins declare `requires shared.api;`.
- Do not repackage the shared API inside each plugin.
- When resolving plugins, prefer the API module already present in the parent configuration.
- Use service interfaces or DTOs defined by the parent to pass data across plugin boundaries.

### 7.5. Module Access Errors Are Not Class Identity Errors

A class may already be loaded, yet the calling module may still be disallowed from accessing its package or members. Check the directives:

- `requires` establishes readability between modules.
- `exports` exposes packages for normal Java access.
- `opens` grants deep reflection access to packages for the specified scope.

Adding `opens` does not fix a ClassCastException caused by two loaders defining two separate types. Similarly, exporting a package does not merge two ModuleLayers.

## 8. API Design for Plugin Applications

### 8.1. Place Shared Types in the Parent

If the application and plugins need to exchange data, place interfaces and DTOs in an API module that both read from the parent. For example:

~~~java
package com.acme.plugin.api;

public interface Plugin {
    PluginResult execute(PluginRequest request);
}
~~~

`PluginRequest` and `PluginResult` should also belong to the shared API module if they cross loader boundaries. Providers in child layers implement the interface from the parent and accept objects defined by the parent.

### 8.2. Keep Implementations in the Child

Implementation classes, private libraries, and internal details of a plugin can reside in the child layer. You do not need to export an implementation package just for ServiceLoader to instantiate a provider declared with `provides`.

This keeps the application dependent only on the API contract, while plugins can swap implementations without altering shared data types.

### 8.3. Avoid Passing Internal Types Across Boundaries

If a plugin returns an object whose class was defined in a child loader, the consumer should not try to cast that object to a similarly named class loaded in the parent. Convert data to a shared DTO, return a shared interface, or use platform types such as String, primitives, and collections holding shared API types.

### 8.4. Managing Multiple Plugin Versions

Two independent layers can hold two plugin versions with the same module name. This provides the basis for deploying a new version alongside an old version in the same JVM, though the application must explicitly manage instances, threads, callbacks, and resources of each layer.

There is no general operation to force unloading a ModuleLayer. A class loader can only be reclaimed when no references remain and the JVM can garbage-collect it. Stop services, close resources, and drop references before expecting an old loader to be collected.

## 9. Diagnostic Checklist

- [ ] Compare the binary names of the two classes.
- [ ] Compare `Class.getClassLoader()` to identify the defining loaders.
- [ ] Compare Class objects using `==`.
- [ ] Use `isAssignableFrom` or `isInstance` to verify compatibility.
- [ ] Check `Class.getModule()` and the module name.
- [ ] Inspect the Module object and ModuleLayer, not just the module name.
- [ ] Verify whether the API module is being shared from the parent layer.
- [ ] Check the module path, ModuleFinder, and class loader delegation.
- [ ] Distinguish class-not-found errors, linkage errors, cast errors, and module-access errors.
- [ ] Use shared interfaces/DTOs defined by the parent to communicate across plugins.
- [ ] Do not treat ModuleLayer as a security sandbox or an immediate unloading mechanism.
