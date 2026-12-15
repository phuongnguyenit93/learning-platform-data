# Adjusting Module Relationships via ModuleLayer.Controller

## 1. Objectives

The Java Platform Module System (JPMS) determines which modules can read which modules, which packages are exported, and which packages are opened for reflection. These relationships are usually declared statically in module-info.java. However, an application may need to load plugins or additional modules after startup. In such cases, the build-time module graph configuration may not be enough.

ModuleLayer.Controller is the control object returned when creating a module layer using the defineModules APIs of ModuleLayer. Controller allows modifying certain access relationships of the modules belonging to the layer it manages at runtime.

Primary operations:

- addReads: allows a source module to read a target module.
- addExports: exports a package of a source module to a target module.
- addOpens: opens a package of a source module to a target module for deep reflection access.
- layer: gets the ModuleLayer managed by the controller.

In current JDKs, Controller also has enableNativeAccess for modules requiring native access privileges. This permission is independent of reads, exports, and opens.

Controller is useful for plugin systems, dynamically loaded modules, and frameworks that need controlled access adjustments. It is not a replacement for all of module-info.java and is not a security sandbox for untrusted code.

## 2. Distinguishing Module, Configuration, Layer, and Controller

| Component | Role |
|---|---|
| ModuleDescriptor | Describes module name, requires, exports, opens, uses, and provides |
| Configuration | Result of resolving the module dependency graph from ModuleFinders |
| ModuleLayer | Set of modules defined and bound to class loaders at runtime |
| ModuleLayer.Controller | Capability to control access relationships of modules defined in the corresponding layer |

ModuleDescriptor describes a module's configuration. Configuration resolves dependencies between modules. ModuleLayer creates the actual Module objects and class loaders to load classes. Controller is the capability that enables an application to adjust certain relationships of modules in the layer after the layer is created.

A ModuleLayer can have parent layers. Modules in a child layer can read modules in parent layers according to the resolved module graph. A child layer's Controller can only modify source modules belonging to that child layer itself; it cannot be used to modify source modules belonging to the boot layer or parent layers.

## 3. Three Relationships to Distinguish

### 3.1. Readability — addReads

A module must read another module before it can use public types provided by that module in appropriately exported packages.

~~~java
controller.addReads(sourceModule, targetModule);
~~~

This adds a relationship allowing sourceModule to read targetModule. It does not automatically export any packages of targetModule and does not open packages for reflection.

Example: a plugin module loaded after application startup needs to read an existing API module. Controller can add a readability edge from the plugin module to the API module.

### 3.2. Export — addExports

Exports allow a target module to access public types in an exported package of a source module:

~~~java
controller.addExports(
    sourceModule,
    "com.acme.plugin.api",
    targetModule
);
~~~

This is access under Java language rules for public types and public members. It does not allow arbitrary reflection access to private fields or private methods.

If a package is already statically exported in module-info.java to the target module, there is no need to add a dynamic export for that same relationship.

### 3.3. Open — addOpens

Opens allow a target module to use deep reflection on a source module's package, including accessing non-public members when core reflection conditions are satisfied:

~~~java
controller.addOpens(
    sourceModule,
    "com.acme.plugin.internal",
    targetModule
);
~~~

addOpens is commonly needed for dependency injection, object mappers, serializers, ORMs, or frameworks that must access private members via reflection.

opens is not equivalent to exports. A package opened for reflection does not thereby become a public API that can be imported and called at compile time. Conversely, exports does not automatically allow setAccessible on private members of the package.

### Comparison Table

| API | Added Relationship | When Used |
|---|---|---|
| addReads(source, target) | source reads target | Source needs to read types in target |
| addExports(source, package, target) | source exports package to target | Target needs access to public types/members |
| addOpens(source, package, target) | source opens package to target | Target needs deep reflection |

Relationships are directional. addReads(A, B) does not cause B to read A. addExports(A, p, B) and addOpens(A, p, B) grant permission only to B for package p of A.

## 4. Creating a ModuleLayer.Controller

The static defineModules methods on ModuleLayer return a Controller. A common example is defineModulesWithOneLoader:

~~~java
ModuleLayer.Controller controller =
    ModuleLayer.defineModulesWithOneLoader(
        configuration,
        List.of(ModuleLayer.boot()),
        ClassLoader.getSystemClassLoader()
    );

ModuleLayer pluginLayer = controller.layer();
~~~

Parameters:

- configuration is the result of resolving the modules to load.
- List.of(ModuleLayer.boot()) is the list of parent layers.
- ClassLoader.getSystemClassLoader() is the parent class loader used when defining the layer.
- controller.layer() returns the newly defined layer.

Layer creation options:

| API | Class Loader Assignment |
|---|---|
| defineModulesWithOneLoader | New modules share one class loader for the layer |
| defineModulesWithManyLoaders | Each new module gets its own class loader |
| defineModules | Application supplies a Function mapping module names to class loaders |

Choose one loader when plugin modules need to share class loading within the same layer and do not require separate loader isolation. Choose many loaders when you want each module to have its own loader, such as when controlling lifecycles or class conflicts. Use defineModules when the system has a specialized class-loader policy.

Instance methods with the same names on a ModuleLayer may return ModuleLayer directly. If you need a Controller to adjust access relationships, use the static overloads that take a list of parent layers.

## 5. Example: Adjusting reads, exports, and opens

Suppose an application has a separately compiled plugin module. The plugin module does not export its internal package:

~~~java
module com.acme.plugin {
}
~~~

Class in the internal package:

~~~java
package com.acme.plugin.internal;

public final class PluginApi {
    private static final String secret = "module-private";

    private PluginApi() {
    }

    public static String message() {
        return "Hello from dynamic module";
    }
}
~~~

The main application runs on the classpath and creates a layer for the plugin. Then the application adds the necessary relationships using the controller:

~~~java
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;

public final class Main {
    public static void main(String[] args) throws Exception {
        ModuleFinder finder = ModuleFinder.of(Path.of("mods"));

        Configuration configuration =
            ModuleLayer.boot().configuration().resolve(
                finder,
                ModuleFinder.of(),
                Set.of("com.acme.plugin")
            );

        ModuleLayer.Controller controller =
            ModuleLayer.defineModulesWithOneLoader(
                configuration,
                List.of(ModuleLayer.boot()),
                ClassLoader.getSystemClassLoader()
            );

        ModuleLayer layer = controller.layer();

        Module plugin = layer.findModule("com.acme.plugin")
            .orElseThrow();

        Module caller = Main.class.getModule();
        String packageName = "com.acme.plugin.internal";

        System.out.println("before.reads=" + plugin.canRead(caller));
        System.out.println(
            "before.exported=" + plugin.isExported(packageName, caller)
        );
        System.out.println(
            "before.open=" + plugin.isOpen(packageName, caller)
        );

        controller.addReads(plugin, caller);
        controller.addExports(plugin, packageName, caller);
        controller.addOpens(plugin, packageName, caller);

        Class<?> api = layer.findLoader("com.acme.plugin")
            .loadClass(packageName + ".PluginApi");

        Method message = api.getMethod("message");
        Field secret = api.getDeclaredField("secret");
        secret.setAccessible(true);

        System.out.println("after.reads=" + plugin.canRead(caller));
        System.out.println(
            "after.exported=" + plugin.isExported(packageName, caller)
        );
        System.out.println(
            "after.open=" + plugin.isOpen(packageName, caller)
        );
        System.out.println("message=" + message.invoke(null));
        System.out.println("secret=" + secret.get(null));
    }
}
~~~

Explanation:

1. ModuleFinder.of(Path.of("mods")) finds compiled modules in the mods directory.
2. resolve creates a Configuration from the boot configuration with the plugin module selected as root.
3. defineModulesWithOneLoader creates the child layer and returns the controller.
4. controller.layer() gets the new layer.
5. findModule looks up the plugin module in the layer.
6. addReads adds a read relationship from the plugin to the module containing Main.
7. addExports allows the module containing Main to access public types in the internal package.
8. addOpens allows the module containing Main to access private members via reflection.
9. findLoader obtains the plugin module's class loader to load PluginApi.

In the example, the target module is the unnamed module containing Main because Main runs on the classpath. In real modular applications, pass the specific target module of the framework or application module requiring access.

## 6. Compiling and Running the Example

Directory structure:

~~~text
project/
├── src/
│   └── com.acme.plugin/
│       ├── module-info.java
│       └── com/acme/plugin/internal/PluginApi.java
├── mods/
├── app-out/
└── Main.java
~~~

Compile the plugin module targeting Java 17:

~~~bash
mkdir -p mods app-out

javac --release 17 \
  --module-source-path src \
  -d mods \
  -m com.acme.plugin
~~~

Compile the launcher application:

~~~bash
javac --release 17 -d app-out Main.java
~~~

Run from the project directory:

~~~bash
java -cp app-out Main
~~~

Output:

~~~text
before.reads=false
before.exported=false
before.open=false
after.reads=true
after.exported=true
after.open=true
message=Hello from dynamic module
secret=module-private
~~~

The output shows that before adjustment, the plugin does not read the module containing Main, and the package is neither exported nor opened to that module. After calling the controller, all three relationships are established and the corresponding access operations succeed.

## 7. Scope and Limitations of Controller

Controller only permits modifying source modules belonging to the layer managed by that controller itself. The target argument can be another module, such as a module in a parent layer or an unnamed module, but source must belong to the controlled layer.

If source is not in that layer, controller throws IllegalArgumentException. If the package being exported or opened does not exist in the source module, the operation is likewise invalid.

Example checking layer boundaries:

~~~java
Module bootModule = Object.class.getModule();

try {
    controller.addReads(bootModule, caller);
} catch (IllegalArgumentException expected) {
    System.out.println("source outside controlled layer");
}
~~~

java.base belongs to the boot layer, not the new plugin layer. The plugin layer's controller therefore cannot modify the read relationships of java.base.

Additional points to note:

- Controller only adds access relationships; it does not remove existing relationships.
- Changes apply only at runtime within the current process.
- Controller does not modify module-info.class, source code, or JAR artifacts.
- Changes do not allow source code to compile if a package is unexported at compile time. Declare appropriate module descriptors or configure a separate build step.
- Controller does not automatically resolve missing dependencies. The module graph must resolve successfully before the layer is created.
- Controller does not load new modules into an existing layer. To load a different set of modules, resolve and create a new layer.
- Controller provides no rollback mechanism for applied changes. Determine the permissions to grant before invoking it.
- ModuleLayer and controller are not a sandbox isolating malicious code. Plugin code running in the same process can still use APIs granted to it by the runtime.

## 8. Do Not Confuse Controller with the Module API

The Module class also has addReads, addExports, addOpens, and addUses methods. Those are APIs on a Module instance and have caller-based rules.

ModuleLayer.Controller is designed for frameworks or launchers to control source modules belonging to a layer they just created. Therefore, when an application creates dynamic module layers, keep the controller inside the layer management component and grant it only to trusted code.

One common misconception: ModuleLayer.Controller does not have an addUses method. In modern JDKs, Module has its own addUses(Class<?>) method. If a consumer needs to use a service, the explicit static declaration remains uses in module-info.java; the provider declares provides. Do not invent an addUses API on Controller because that API does not exist on this class.

Similarly, Controller does not have addExportsToAllUnnamed or addOpensToAllUnnamed. It grants permission to a specific target module via addExports and addOpens. If you need to open to multiple modules, identify each target module and grant permissions deliberately.

## 9. addOpens and Reflection Frameworks

Frameworks such as dependency injection, ORMs, or serializers may need access to private fields and constructors. In JPMS, public APIs and deep reflection are two separate permissions.

Example of an application module opening a package to a framework directly in its descriptor:

~~~java
module com.acme.model {
    opens com.acme.model.entity to com.acme.orm;
}
~~~

If the package only needs to be opened at runtime after the plugin layer is created, the controller can grant access:

~~~java
controller.addOpens(
    modelModule,
    "com.acme.model.entity",
    ormModule
);
~~~

Prefer qualified opens limited to specific target modules. Opening a package to all modules increases the access surface and makes encapsulation boundaries harder to control.

If only public API calls are needed, use exports instead of opens. If a framework needs to read or write private fields via reflection, use opens. Do not add both if only one permission satisfies the requirement.

## 10. ModuleLayer and ServiceLoader

Module layers are often used to load plugins that provide services. Consumers declare uses and providers declare provides in their module descriptors. After creating a layer, an application can discover providers in that layer:

~~~java
ServiceLoader<PluginService> services =
    ServiceLoader.load(pluginLayer, PluginService.class);

for (PluginService service : services) {
    service.start();
}
~~~

The service-consuming module still needs to declare uses in its module descriptor or satisfy the requirements of Module.addUses. The provider module must be resolved into the layer and declare provides with the matching service type.

Controller does not register providers automatically, does not replace uses/provides, and does not turn an unresolved module into a provider. Its role is to adjust read/export/open relationships once the module layer has been created.

If a plugin layer contains multiple providers, handle the no-provider case and ServiceConfigurationError separately. Provider discovery can be lazy; errors may surface only when iterating the iterator or stream.

## 11. Lifecycle and Access Management

In a plugin system, there should be a component managing the module layer lifecycle:

1. Identify the plugin module and compatible API version.
2. Resolve the module graph before defining the layer.
3. Create the layer using one of the appropriate defineModules* methods.
4. Keep the controller within a trusted management component.
5. Add only the minimal reads, exports, or opens for identified target modules.
6. Instantiate services/plugins and monitor loading errors.
7. When changing the module set is needed, create a new layer and shift traffic according to plan.
8. Drop references to the layer, class loaders, and plugin instances when no longer used.

Java does not provide an operation to unload an individual module from a ModuleLayer. Classes can be reclaimed when their class loader and all associated objects are no longer referenced, though garbage collection is neither synchronous nor guaranteed to occur immediately. Plugin designs must avoid keeping static references, threads, executors, or callbacks pointing to old class loaders.

Do not pass the controller to untrusted plugins. Any code holding the controller can modify the relationships the controller permits within the layer. Treat the controller as a sensitive capability and keep it inside the bootstrap or plugin manager.

## 12. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| IllegalArgumentException: module not in layer | Source module does not belong to the controller's layer | Use the controller returned when creating the exact layer containing source |
| Package does not exist | Package name passed to addExports/addOpens is wrong or module does not contain that package | Check Module.getPackages() and the package name |
| ClassNotFoundException when loading plugin | Module was not resolved or wrong class loader used | Check ModuleFinder, Configuration, and layer.findLoader |
| IllegalAccessException when calling public method | Package not exported to caller or caller does not read source | Check addReads and addExports |
| InaccessibleObjectException on setAccessible | Package not open to module performing reflection | Grant addOpens for the exact target module |
| LayerInstantiationException | Module graph has missing dependencies, duplicate names, or split packages | Check configuration and module path |
| Controller cannot modify boot module | Source belongs to parent/boot layer, outside controller scope | Create an appropriate layer or design static permissions from the source module |
| Changes have no effect at compile time | Controller only modifies runtime state | Declare appropriate requires/exports in the module descriptor or adjust build configuration |

Do not use addOpens to cure every access error. Identify whether the error involves readability, export, or deep reflection, and grant only the exact permission required.

## 13. Implementation Checklist

- [ ] The plugin module resolves successfully before creating the layer.
- [ ] Choose one loader, many loaders, or custom loader according to the architecture.
- [ ] Use static defineModules* when you need to keep ModuleLayer.Controller.
- [ ] The source module passed to controller belongs to the layer managed by that controller.
- [ ] addReads is used only when source genuinely needs to read target.
- [ ] addExports exposes only necessary public APIs to the target module.
- [ ] addOpens is used only when frameworks need deep reflection.
- [ ] Controller is retained by a trusted management component.
- [ ] Do not treat ModuleLayer as a security sandbox.
- [ ] Test the module graph and plugins on a real JDK runtime.
- [ ] Design class loader and plugin lifecycles to avoid retaining unnecessary references.

## References

- [ModuleLayer API — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ModuleLayer.html)
- [ModuleLayer.Controller API — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ModuleLayer.Controller.html)
- [Module API — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html)
- [Configuration API — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/module/Configuration.html)
- [ModuleFinder API — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/module/ModuleFinder.html)
- [The Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)