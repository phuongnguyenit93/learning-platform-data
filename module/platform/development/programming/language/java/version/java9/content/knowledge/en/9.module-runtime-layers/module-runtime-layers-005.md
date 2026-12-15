# Resolving with Configuration and Selecting Root Modules

## 1. Where Does Configuration Fit in JPMS?

The Java Platform Module System (JPMS) splits module initialization into steps with distinct responsibilities:

1. **ModuleFinder** discovers observable modules from the module path or runtime image.
2. **Root modules** determine the modules that begin the resolution process.
3. **Configuration** holds the resolved module graph: the roots and the required dependencies found according to module descriptors.
4. **ModuleLayer** creates the runtime module layer, binding the modules in the Configuration to class loaders.

Overall flow:

~~~mermaid
flowchart TD
    A["ModuleFinder: find modules"] --> B["Select root module names"]
    B --> C["Configuration.resolve / resolveAndBind"]
    C --> D["Configuration: resolved graph"]
    D --> E["ModuleLayer: create module layer"]
    E --> F["ClassLoader and runtime module access"]
~~~

**Configuration does not load or initialize classes on its own.** It describes the resolution result and dependency relationships. To use those modules in a new runtime layer, the application proceeds to create a ModuleLayer from that Configuration.

The APIs in this article remain current JPMS APIs. Examples use Java 17+ syntax, though resolution with Configuration and ModuleLayer applies from Java 9 onward.

## 2. ModuleFinder: Where to Find Modules?

ModuleFinder is a lookup source for modules. It does not decide which modules become roots.

Common ways to create a finder:

- **ModuleFinder.of(Path...)**: searches for modules in the specified paths. Paths can be modular JARs or directories containing modules.
- **ModuleFinder.ofSystem()**: searches for modules belonging to the JDK's runtime image.
- **ModuleFinder.of()**: creates an empty finder that finds no modules.
- **ModuleFinder.compose(finders...)**: combines multiple finders into a single lookup source.

Two useful methods for inspecting a finder:

- **find(moduleName)** returns an Optional<ModuleReference> for the requested module name.
- **findAll()** returns the set of ModuleReference objects found by the finder.

Example:

~~~java
ModuleFinder finder = ModuleFinder.of(Path.of("mlib"));

Optional<ModuleReference> reference =
        finder.find("com.acme.orders");

System.out.println(reference.isPresent());
~~~

The name passed to find is the module name in the module descriptor, not a package name or JAR filename. For explicit modules, the name is declared in module-info.java. For automatic modules, the name is derived according to module path naming rules or the Automatic-Module-Name attribute.

## 3. What Is a Root Module?

A root module is a module chosen as a starting point for the resolver to build the dependency graph. Roots are specified by **module name**, for example:

~~~java
Set<String> roots = Set.of("com.acme.orders");
~~~

If orders declares requires com.acme.common, the resolver locates and includes common in the Configuration when that module is found in valid sources. You do not need to place every dependency into roots.

Multiple roots can be selected at once:

~~~java
Set<String> roots = Set.of(
        "com.acme.orders",
        "com.acme.reporting"
);
~~~

Each root is resolved along with its required dependencies. A module added as a root can appear in the Configuration even if no other root requires it directly.

Distinguish three concepts:

- **Root**: a starting point chosen by the application or launcher.
- **Dependency**: a module found by the resolver because another module declares requires.
- **Observable module**: a module within the scope of sources the resolver is permitted to search.

A root name not found in the observable sources causes resolution to fail. Selecting a root does not force the resolver to ignore missing or conflicting dependencies.

## 4. How Does Configuration.resolve() Resolve the Graph?

Configuration is an immutable object representing the resolution result. The API commonly used when creating a child module layer is the instance method:

~~~java
Configuration parentConfiguration =
        ModuleLayer.boot().configuration();

ModuleFinder before = ModuleFinder.of(Path.of("mlib"));
ModuleFinder after = ModuleFinder.of();

Set<String> roots = Set.of("com.acme.orders");

Configuration configuration =
        parentConfiguration.resolve(before, after, roots);
~~~

The three parameters mean:

- **before**: finder searched with priority before the parent Configurations.
- **after**: finder searched after the parent Configurations.
- **roots**: set of module names starting the resolution process.

The lookup order for a module is: the before finder, the parent Configurations, and then the after finder. This arrangement is useful when creating a child module layer: place new modules in before, use the boot layer as parent, and leave after empty if there is no fallback source.

When resolve is called, the resolver performs these main tasks:

1. Finds the roots in observable sources.
2. Reads the module descriptor of each discovered module.
3. Follows requires declarations recursively to find dependencies.
4. Verifies the consistency of the module graph.
5. Returns the Configuration if the graph is valid.

Declarations in module descriptors directly affect the graph:

- **requires X**: X is a mandatory dependency at runtime.
- **requires transitive X**: X remains a dependency; additionally, modules that read the declaring module also gain readability to X under readability rules.
- **requires static X**: a dependency required at compile time that may be absent at runtime. If X is absent at runtime, the resolver does not require finding X; the application must still avoid directly using X's types when X is absent.
- **exports** and **opens** control package accessibility; they do not select roots.
- **uses** and **provides** declare service relationships; they relate to service binding covered in the next section.

If there are multiple parent Configurations, you can use the static overload of Configuration.resolve and pass a list of parents. In the common case with a single parent, the instance method is easy to read and clearly shows which parent Configuration is being extended.

## 5. How Do resolve() and resolveAndBind() Differ?

**Configuration.resolve()** resolves roots and their dependencies via requires. It does not automatically include a provider module just because another module declares uses for a service that the provider implements.

**Configuration.resolveAndBind()** performs dependency resolution and adds a service binding step. The resolver finds provider modules with provides declarations matching services used by modules in the graph. Discovered providers may pull in their own dependencies; those dependencies are resolved in turn.

Example module descriptor of a module consuming a service:

~~~java
module com.acme.app {
    requires com.acme.spi;
    uses com.acme.spi.GreetingProvider;
}
~~~

Module descriptor of the provider:

~~~java
module com.acme.provider {
    requires com.acme.spi;
    provides com.acme.spi.GreetingProvider
        with com.acme.provider.DefaultGreetingProvider;
}
~~~

If the provider resides in the observable finders, resolveAndBind can include the provider in the Configuration even if app does not declare requires com.acme.provider.

Example API call:

~~~java
Configuration configuration =
        ModuleLayer.boot().configuration()
                .resolveAndBind(
                        ModuleFinder.of(Path.of("mlib")),
                        ModuleFinder.of(),
                        Set.of("com.acme.app")
                );
~~~

After creating the layer and loading providers, you can use ServiceLoader with that layer:

~~~java
ServiceLoader<GreetingProvider> providers =
        ServiceLoader.load(layer, GreetingProvider.class);
~~~

Service binding is useful when you want to select providers based on the module path and service contract. If the application does not use services or the provider is already a direct dependency, resolve is usually sufficient.

## 6. Selecting Roots from the Java Launcher

When running a modular application, the launcher selects the main module as a root:

~~~bash
java --module-path mlib \
     -m com.acme.orders/com.acme.orders.Main
~~~

The part before the slash is the module name; the part after is the main class name. If the main class part is omitted, the launcher uses rules to determine the module's main class when appropriately declared.

Additional roots can be added independently of the main module using **--add-modules**:

~~~bash
java --module-path mlib \
     --add-modules com.acme.metrics \
     -m com.acme.orders/com.acme.orders.Main
~~~

Common special values for --add-modules:

- **ALL-DEFAULT**: system modules belonging to the launcher's default set.
- **ALL-SYSTEM**: all observable system modules.
- **ALL-MODULE-PATH**: all modules found on the module path.

Additional roots must still be within the scope of observable modules. The resolver includes their dependencies in the graph according to standard rules.

**--limit-modules** serves a different purpose: it limits the set of observable modules and dependencies allowed to be considered. It is not a direct replacement for selecting roots with -m or --add-modules.

When you need to see which modules the launcher is resolving, you can enable:

~~~bash
java --show-module-resolution \
     --module-path mlib \
     -m com.acme.orders/com.acme.orders.Main
~~~

The displayed output helps identify the roots and resolved dependencies in that run.

## 7. Creating a ModuleLayer from Configuration

Once you have a valid Configuration, the application can create a child module layer. With a single parent layer:

~~~java
ModuleLayer parent = ModuleLayer.boot();

ModuleLayer.Controller controller =
        parent.defineModulesWithOneLoader(
                configuration,
                ClassLoader.getSystemClassLoader()
        );

ModuleLayer layer = controller.layer();
~~~

Options for creating a layer:

- **defineModulesWithOneLoader**: new modules share a single class loader.
- **defineModulesWithManyLoaders**: each new module gets its own class loader.
- **defineModules**: supplies a mapping function from module name to class loader to control loader assignment.

The parent loader argument is the parent of the loaders created for the new layer. Choose a loader strategy based on isolation requirements, class loading capabilities, and interactions between modules.

You can inspect the layer after creation:

~~~java
Optional<Module> appModule =
        layer.findModule("com.acme.orders");

ClassLoader appLoader =
        layer.findLoader("com.acme.orders");

System.out.println(appModule.isPresent());
System.out.println(appLoader);
~~~

**ModuleLayer.Controller** is the control object for the newly created layer. In addition to retrieving the layer via layer(), the controller provides deliberate operations to add read, export, or open relationships at runtime. Only use these operations when the architecture genuinely needs dynamic access; a clear module descriptor design is usually easier to maintain.

Creating a Configuration and creating a ModuleLayer are two separate steps. A Configuration can be inspected beforehand; if you only need to analyze the dependency graph, there is no need to create a layer or load classes yet.

## 8. Complete Example: Selecting a Root and Automatically Resolving Dependencies

The example creates two modules. The app module is the root; the API module is brought into the Configuration because app declares requires.

Directory structure:

~~~text
project/
├── src/
│   ├── com.acme.greet.api/
│   │   ├── module-info.java
│   │   └── com/acme/greet/api/Greeter.java
│   └── com.acme.greet.app/
│       ├── module-info.java
│       └── com/acme/greet/app/Main.java
└── ResolveModules.java
~~~

**API Module**

File src/com.acme.greet.api/module-info.java:

~~~java
module com.acme.greet.api {
    exports com.acme.greet.api;
}
~~~

File src/com.acme.greet.api/com/acme/greet/api/Greeter.java:

~~~java
package com.acme.greet.api;

public final class Greeter {
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

**Application Module**

File src/com.acme.greet.app/module-info.java:

~~~java
module com.acme.greet.app {
    requires com.acme.greet.api;
}
~~~

File src/com.acme.greet.app/com/acme/greet/app/Main.java:

~~~java
package com.acme.greet.app;

import com.acme.greet.api.Greeter;

public final class Main {
    public static void main(String[] args) {
        String name = args.length == 0 ? "JPMS" : args[0];
        System.out.println(new Greeter().greet(name));
    }
}
~~~

**Compiling and Packaging**

From the project directory, create the mods and mlib directories. On Linux/macOS:

~~~bash
mkdir -p mods mlib
~~~

On PowerShell:

~~~powershell
New-Item -ItemType Directory -Force mods, mlib
~~~

Compile both modules:

~~~bash
javac --module-source-path src -d mods \
      -m com.acme.greet.api,com.acme.greet.app
~~~

Package each module into a modular JAR:

~~~bash
jar --create --file mlib/com.acme.greet.api.jar \
    -C mods/com.acme.greet.api .

jar --create --file mlib/com.acme.greet.app.jar \
    -C mods/com.acme.greet.app .
~~~

**Resolution and Layer Creation Program**

The ResolveModules.java file resides outside both modules, in the classpath's unnamed module. The program selects only app as the root. API is found by the resolver through app's requires declaration.

~~~java
import java.lang.module.Configuration;
import java.lang.module.ModuleFinder;
import java.lang.module.ResolvedModule;
import java.nio.file.Path;
import java.util.Set;
import java.util.stream.Collectors;

public class ResolveModules {
    public static void main(String[] args) {
        ModuleLayer parent = ModuleLayer.boot();

        ModuleFinder before = ModuleFinder.of(Path.of("mlib"));
        ModuleFinder after = ModuleFinder.of();

        Set<String> roots = Set.of("com.acme.greet.app");

        Configuration configuration = parent.configuration()
                .resolve(before, after, roots);

        String resolvedNames = configuration.modules().stream()
                .map(ResolvedModule::name)
                .sorted()
                .collect(Collectors.joining(", "));

        System.out.println("Child configuration: " + resolvedNames);

        ModuleLayer.Controller controller =
                parent.defineModulesWithOneLoader(
                        configuration,
                        ClassLoader.getSystemClassLoader()
                );

        ModuleLayer layer = controller.layer();

        System.out.println("App in child layer: "
                + layer.findModule("com.acme.greet.app").isPresent());
        System.out.println("API in child layer: "
                + layer.findModule("com.acme.greet.api").isPresent());
    }
}
~~~

Compile and run the resolution program:

~~~bash
javac ResolveModules.java
java -cp . ResolveModules
~~~

Stdout:

~~~text
Child configuration: com.acme.greet.api, com.acme.greet.app
App in child layer: true
API in child layer: true
~~~

You can run the application directly using the launcher to verify the main class and dependency:

~~~bash
java --module-path mlib \
     -m com.acme.greet.app/com.acme.greet.app.Main
~~~

Stdout:

~~~text
Hello, JPMS!
~~~

The output shows that only com.acme.greet.app needs to be selected as the root; the resolver automatically locates com.acme.greet.api due to the requires relationship. The child Configuration lists only the modules resolved in the child configuration. java.base belongs to the parent boot layer, so it does not appear in this list.

## 9. Inspecting Configuration During Debugging

Several APIs help observe results:

- **configuration.modules()**: set of ResolvedModule instances belonging to the current Configuration.
- **configuration.parents()**: parent Configurations.
- **configuration.findModule(name)**: looks up a ResolvedModule by name.
- **ResolvedModule.name()**: name of the resolved module.
- **ResolvedModule.reference()**: corresponding ModuleReference, which can be used to read the descriptor.
- **ModuleLayer.modules()**: Modules defined in the layer.
- **ModuleLayer.findModule(name)**: finds a Module in the layer.
- **ModuleLayer.findLoader(name)**: gets the class loader of a module in the layer.

When debugging, check in order:

1. Does the finder locate the correct module name?
2. Does the root name match the name in the module descriptor?
3. Are requires declarations satisfied from the finder or parent Configuration?
4. Is there a conflicting split package shared between modules in the same graph?
5. If using services, has the client module declared uses and has the provider declared provides?
6. Is Configuration valid while errors only occur when creating the layer or loading classes? In that case, check class loader selection, parent layer, and package access rules.

## 10. Common Errors and How to Handle Them

| Symptom | Common Cause | What to Check |
|---|---|---|
| FindException | Finder cannot find the module, invalid path, or invalid module | Check module path, module name, and module descriptor |
| ResolutionException | Mandatory dependency not found or conflicting graph | Check requires, parent Configurations, and modules with duplicate packages |
| Root does not appear in Configuration | Wrong name selected or root not in observable sources | Compare root against module name in descriptor and check finder |
| Provider not included in graph | Called resolve only, missing uses/provides, or provider not in lookup sources | Check service descriptor and consider resolveAndBind |
| Module is in Configuration but class not found | Layer not created yet, wrong layer/loader used, or class does not belong to expected module | Check ModuleLayer, findModule, and findLoader |
| Error when creating layer | Inappropriate loader configuration or relationships between modules | Check selected defineModules API and parent loader |

You should not work around errors by arbitrarily adding all modules to roots. Doing so can obscure the true roots, bloat the graph, and pull in unnecessary dependencies. Identify starting modules according to application functionality, and let the resolver handle dependencies based on module descriptors.

## 11. Practical Workflow for Selecting Roots

When using JPMS APIs to create dynamic module layers:

1. Identify the functionality to run and choose the exact module names as roots.
2. Create a ModuleFinder for the application's modules.
3. Choose an appropriate parent Configuration, usually the boot layer's Configuration.
4. Call resolve or resolveAndBind depending on whether the application requires service binding.
5. Inspect the ResolvedModule list to confirm the graph.
6. Create a ModuleLayer with an appropriate class loader strategy.
7. Use the layer to look up modules, load classes, or load service providers.

Roots define the starting scope; requires defines regular dependencies; resolveAndBind adds service providers; ModuleLayer turns the resolved graph into a runtime module environment. Understanding the boundaries of these four components helps you control the module path, dependencies, and dynamic module loading deliberately.