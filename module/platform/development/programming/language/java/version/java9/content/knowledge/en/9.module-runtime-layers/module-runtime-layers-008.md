# Organizing Service-Based Plugin Discovery in Module Layers

## Objectives

JPMS allows applications to load plugin modules at runtime without placing all plugins on the application's module path at startup. A suitable structure is to place the plugin contract in a stable API module, place plugins in a separate directory, create a child **ModuleLayer** from the modules found in that directory, and use **ServiceLoader** to discover implementations.

After this lesson, you will be able to:

- Design a service API shared by the host and plugins.
- Declare the consumer side with uses and the provider side with provides ... with ....
- Scan module descriptors to locate modules providing a service.
- Resolve dependencies and create a dynamic ModuleLayer at runtime.
- Use ServiceLoader.load(layer, Service.class) to discover providers in a layer.
- Handle scenarios with no plugins, failed module resolution, or misconfigured providers.
- Choose an appropriate class loader strategy and manage plugin lifecycles.

Examples use JPMS APIs from Java 9 and are compiled/run against a Java 17 or later baseline.

## 1. Service-Based Plugin Architecture

A modular plugin architecture typically has three parts:

1. **Service API:** a module defining the interface or abstract service type understood by both host and plugins.
2. **Host application:** the module consuming the service, discovering plugin modules, and creating layers to load them.
3. **Plugin modules:** independent modules implementing the service and declaring providers in their module descriptors.

~~~text
Boot layer
├── com.acme.plugin.api
│   └── com.acme.plugin.api.Plugin
└── com.acme.host
    └── com.acme.host.Main

Plugin directory
└── com.acme.plugin.csv.jar
    ├── module-info.class
    └── com.acme.plugin.csv.CsvPlugin

Child ModuleLayer
└── com.acme.plugin.csv
    └── provider of com.acme.plugin.api.Plugin
~~~

The service API and host are launched in the boot layer. Plugins are discovered from a dedicated directory, resolved into a new configuration, and loaded in a child layer. Plugins can still read the service API in the parent layer through module relationships.

This organization allows plugins to be deployed independently, module descriptors to be inspected prior to instantiation, and layer creation timing to be controlled.

## 2. Declaring the Service Contract

The service API is the stable contract between host and plugins. The interface should express the operations the host truly needs without depending on specific classes of individual plugins.

Example Plugin.java:

~~~java
package com.acme.plugin.api;

public interface Plugin {
    String name();
    String process(String input);
}
~~~

The API module exports the package containing the interface:

~~~java
module com.acme.plugin.api {
    exports com.acme.plugin.api;
}
~~~

Both the host and plugins declare requires com.acme.plugin.api. As a result, both reference the single service type definition loaded from the parent layer.

The service contract should be designed carefully:

- Keep method names and semantics stable across versions.
- Clearly specify input types, output types, and error representations.
- Do not let the public API depend on a plugin's private implementation classes.
- When incompatible changes are necessary, define explicit versioning or a new service contract.
- Avoid passing objects belonging to a plugin-specific class loader across the API if the host cannot read that type.

The service API is the connection point between modules. If the host and plugin load two separate copies of the same interface, provider objects may be type-incompatible despite having identical class names. Therefore, keep the service API in a parent layer and use that exact service class when calling ServiceLoader.

## 3. Declaring the Consumer Side with uses

A module calling ServiceLoader must declare the service it consumes in module-info.java.

Example module descriptor for com.acme.host:

~~~java
module com.acme.host {
    requires com.acme.plugin.api;
    uses com.acme.plugin.api.Plugin;
}
~~~

The two directives play distinct roles:

- requires com.acme.plugin.api establishes readability so the host can reference the Plugin interface.
- uses com.acme.plugin.api.Plugin declares the host as a consumer of that service.

For a named module, if code invokes ServiceLoader for a service whose module descriptor lacks the corresponding uses directive, provider lookup can fail with ServiceConfigurationError. The uses declaration is part of the module contract, not an optional comment line.

## 4. Declaring the Provider Side with provides

Each plugin is a named module and declares its service provider with provides ... with ....

Example module descriptor for the CSV plugin:

~~~java
module com.acme.plugin.csv {
    requires com.acme.plugin.api;
    provides com.acme.plugin.api.Plugin
        with com.acme.plugin.csv.CsvPlugin;
}
~~~

Implementation CsvPlugin.java:

~~~java
package com.acme.plugin.csv;

import com.acme.plugin.api.Plugin;

public final class CsvPlugin implements Plugin {
    public String name() {
        return "CSV";
    }

    public String process(String input) {
        return "processed " + input;
    }
}
~~~

Key points to remember:

- The plugin module must be able to read the service API, so it declares requires com.acme.plugin.api.
- provides specifies the service type and the provider implementation.
- A constructor-based provider class must be a public class with a public no-argument constructor.
- The package containing the provider does not need to be exported if the host does not call the implementation class directly.
- ServiceLoader instantiates providers on demand; finding a module descriptor does not mean all plugins have been initialized.

JPMS also supports static provider methods under ServiceLoader rules. In that approach, the class named in provides has a public static provider() method returning a compatible service type. The simple constructor approach in the example above is usually easier to understand and test.

## 5. Finding Plugin Modules with ModuleFinder

ModuleFinder provides a way to locate modules from module path locations. You can create a finder from a directory containing modular JARs or exploded modules:

~~~java
ModuleFinder finder = ModuleFinder.of(Path.of("plugins"));
~~~

ModuleFinder.of(directory) searches for modules in the specified directory. A common layout is a flat directory containing modular JARs:

~~~text
application/
├── mods/
│   ├── com.acme.plugin.api.jar
│   └── com.acme.host.jar
└── plugins/
    ├── com.acme.plugin.csv.jar
    └── com.acme.plugin.json.jar
~~~

The mods directory holds the host and service API resolved into the boot layer. The plugins directory holds plugins to be loaded dynamically. Do not place plugins on the host's startup module path if the goal is to create a separate child layer.

You can list the discovered module references:

~~~java
Set<ModuleReference> references = finder.findAll();
~~~

Each ModuleReference has a descriptor to read the module name, requires, exports, uses, and provides without initializing any plugin classes.

This is useful when building a plugin registry: the host can inspect metadata before creating layers or invoking provider constructors.

## 6. Discovering Providers from Module Descriptors

To find plugin modules providing a specific service, iterate through ModuleDescriptor.provides() of the module references:

~~~java
String serviceName = Plugin.class.getName();

Set<String> roots = finder.findAll().stream()
        .filter(reference -> reference.descriptor().provides().stream()
                .anyMatch(provides -> provides.service().equals(serviceName)))
        .map(reference -> reference.descriptor().name())
        .collect(Collectors.toSet());
~~~

This snippet:

1. Retrieves the descriptor of each module in the plugin directory.
2. Inspects the provides list.
3. Keeps only modules declaring a service type matching the Plugin class name.
4. Collects module names to use as roots during resolution.

Inspecting descriptors does not require loading implementation classes. This allows the host to distinguish plugin modules from supporting library modules residing in the same directory.

If no roots are found, the application should handle it explicitly:

~~~java
if (roots.isEmpty()) {
    System.out.println("No plugins found");
    return;
}
~~~

Do not create an empty layer and assume plugins were loaded. Having no plugins present is a normal state in an extensible system.

## 7. Resolving Dependencies and Creating a Child ModuleLayer

After identifying root modules, resolve them along with their dependencies. Use the boot layer's configuration as the parent:

~~~java
ModuleLayer parent = ModuleLayer.boot();

Configuration configuration = parent.configuration()
        .resolve(finder, ModuleFinder.of(), roots);
~~~

Parameters of resolve:

- finder locates plugin modules and their dependencies.
- ModuleFinder.of() is an empty finder for the second lookup location.
- roots are the names of plugin modules to include in the new configuration.

The Configuration resolver checks requires and builds a resolvable module graph. Dependencies already present in the parent configuration can be reused from the parent; new modules are discovered via the plugin finder.

Then create the layer:

~~~java
ModuleLayer pluginLayer =
        ModuleLayer.defineModulesWithOneLoader(
                configuration,
                List.of(parent),
                ClassLoader.getSystemClassLoader())
        .layer();
~~~

The new layer has the boot layer as its parent. Plugin modules in the configuration are defined and loaded by the class loader created by the API.

### Choosing a Class Loader Strategy

JPMS provides common ways to define layers:

| API | Class Loader Organization | When Suitable |
|---|---|---|
| defineModulesWithOneLoader | One class loader for modules in the new layer | Plugins are closely related, share dependencies, and do not require separate loaders |
| defineModulesWithManyLoaders | One class loader per module in the new layer | Class loading scope must be separated between modules |
| defineModules | Application supplies a function mapping module names to class loaders | System has a custom class-loader strategy |

A single loader for all plugins is usually simpler. Multiple loaders separate class loading, but make configuration, communication, and diagnostics more complex.

ModuleLayer and class loaders are not a security sandbox. Untrusted plugins should not be executed directly in the same process merely because they live in a separate layer. If strong trust boundaries are required, consider running plugins in separate processes or OS environments.

## 8. Loading Providers from the Right ModuleLayer

When plugins reside in a child layer, use the overload accepting a ModuleLayer:

~~~java
ServiceLoader<Plugin> loader =
        ServiceLoader.load(pluginLayer, Plugin.class);
~~~

This is an essential point of the dynamic plugin model. Standard ServiceLoader.load(Plugin.class) relies on the thread context class loader; it does not substitute for specifying the layer explicitly when providers live in a custom ModuleLayer.

ServiceLoader.load(pluginLayer, Plugin.class) searches for providers in the specified layer and its parent layers. Consequently, providers in the child layer can be discovered while the service type remains the Plugin class loaded in the parent layer.

Provider iteration is lazy: a provider is typically instantiated when the iterator requests the next element. Therefore, configuration errors might surface only while iterating the ServiceLoader rather than when creating the ServiceLoader object.

Example:

~~~java
for (Plugin plugin : ServiceLoader.load(pluginLayer, Plugin.class)) {
    System.out.println(plugin.name());
}
~~~

If you need to inspect provider metadata before instantiating instances, you can use ServiceLoader.stream() and ServiceLoader.Provider.type(). This is useful for registries that want to inspect annotations or class names before calling Provider.get().

Provider iteration order should not be treated as business priority order. If an application requires deterministic ordering, retrieve providers, read metadata such as name or priority, and sort according to application-defined rules.

## 9. Complete Example: Host Loading a Plugin in a Child Layer

The example consists of three modules:

- com.acme.plugin.api: service interface.
- com.acme.host: application consuming the service.
- com.acme.plugin.csv: plugin implementing the service.

### Directory Structure

~~~text
src/
├── com.acme.plugin.api/
│   ├── module-info.java
│   └── com/acme/plugin/api/Plugin.java
├── com.acme.host/
│   ├── module-info.java
│   └── com/acme/host/Main.java
└── com.acme.plugin.csv/
    ├── module-info.java
    └── com/acme/plugin/csv/CsvPlugin.java
~~~

### Service API

src/com.acme.plugin.api/module-info.java:

~~~java
module com.acme.plugin.api {
    exports com.acme.plugin.api;
}
~~~

src/com.acme.plugin.api/com/acme/plugin/api/Plugin.java:

~~~java
package com.acme.plugin.api;

public interface Plugin {
    String name();
    String process(String input);
}
~~~

### Host Module

src/com.acme.host/module-info.java:

~~~java
module com.acme.host {
    requires com.acme.plugin.api;
    uses com.acme.plugin.api.Plugin;
}
~~~

src/com.acme.host/com/acme/host/Main.java:

~~~java
package com.acme.host;

import com.acme.plugin.api.Plugin;
import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import java.util.List;
import java.util.ServiceConfigurationError;
import java.util.ServiceLoader;
import java.util.Set;
import java.util.stream.Collectors;

public class Main {
    public static void main(String[] args) {
        Path pluginDirectory =
                Path.of(args.length == 0 ? "plugins" : args[0]);

        try {
            ModuleFinder finder = ModuleFinder.of(pluginDirectory);
            String serviceName = Plugin.class.getName();

            Set<String> roots = finder.findAll().stream()
                    .filter(reference -> reference.descriptor().provides()
                            .stream()
                            .anyMatch(provides ->
                                    provides.service().equals(serviceName)))
                    .map(reference -> reference.descriptor().name())
                    .collect(Collectors.toSet());

            if (roots.isEmpty()) {
                System.out.println("No plugins found");
                return;
            }

            ModuleLayer parent = ModuleLayer.boot();
            var configuration = parent.configuration()
                    .resolve(finder, ModuleFinder.of(), roots);

            ModuleLayer pluginLayer =
                    ModuleLayer.defineModulesWithOneLoader(
                            configuration,
                            List.of(parent),
                            ClassLoader.getSystemClassLoader())
                    .layer();

            try {
                for (Plugin plugin :
                        ServiceLoader.load(pluginLayer, Plugin.class)) {
                    try {
                        System.out.println(
                                plugin.name() + ": "
                                + plugin.process("JPMS"));
                    } catch (RuntimeException pluginError) {
                        System.err.println(
                                "Plugin failed: " + plugin.name()
                                + " - " + pluginError.getMessage());
                    }
                }
            } catch (ServiceConfigurationError error) {
                System.err.println(
                        "Plugin configuration error: "
                        + error.getMessage());
                System.exit(2);
            }
        } catch (java.lang.module.FindException
                | java.lang.module.ResolutionException error) {
            System.err.println(
                    "Cannot resolve plugin modules: "
                    + error.getMessage());
            System.exit(1);
        }
    }
}
~~~

The host performs the steps in sequence: find module references, select roots providing the target service, resolve dependencies, create the layer, and then load providers using the layer-accepting ServiceLoader overload.

### Plugin Module

src/com.acme.plugin.csv/module-info.java:

~~~java
module com.acme.plugin.csv {
    requires com.acme.plugin.api;
    provides com.acme.plugin.api.Plugin
        with com.acme.plugin.csv.CsvPlugin;
}
~~~

src/com.acme.plugin.csv/com/acme/plugin/csv/CsvPlugin.java:

~~~java
package com.acme.plugin.csv;

import com.acme.plugin.api.Plugin;

public final class CsvPlugin implements Plugin {
    public String name() {
        return "CSV";
    }

    public String process(String input) {
        return "processed " + input;
    }
}
~~~

Package com.acme.plugin.csv does not need exports because the host only interacts through the Plugin interface. Providers are instantiated by ServiceLoader according to the provides declaration in the module descriptor.

### Compiling and Packaging

Open a terminal in the directory containing src/:

~~~bash
javac --release 17 -d out --module-source-path src -m com.acme.plugin.api,com.acme.host,com.acme.plugin.csv
~~~

Create directories for startup modules and plugins:

~~~bash
mkdir mods
mkdir plugins
~~~

Package the service API and host into mods:

~~~bash
jar --create --file mods/com.acme.plugin.api.jar -C out/com.acme.plugin.api .
jar --create --file mods/com.acme.host.jar --main-class com.acme.host.Main -C out/com.acme.host .
~~~

Package the plugin separately into plugins:

~~~bash
jar --create --file plugins/com.acme.plugin.csv.jar -C out/com.acme.plugin.csv .
~~~

Verify provider metadata:

~~~bash
jar --describe-module --file plugins/com.acme.plugin.csv.jar
~~~

The output should contain lines similar to:

~~~text
com.acme.plugin.csv
requires com.acme.plugin.api
requires java.base mandated
provides com.acme.plugin.api.Plugin with com.acme.plugin.csv.CsvPlugin
~~~

### Running the Host

At the root directory of the example:

~~~bash
java --module-path mods -m com.acme.host plugins
~~~

The host is loaded from mods. The plugins directory is passed as an application argument, so the plugin JAR is discovered and loaded into a child layer at runtime.

Exact stdout with one CSV plugin:

~~~text
CSV: processed JPMS
~~~

If the plugin directory is empty, stdout is:

~~~text
No plugins found
~~~

The example was compiled with javac --release 17 and run on JDK 24. The CSV plugin is discovered from provides in the descriptor, loaded through a child ModuleLayer, and invoked successfully through the service API in the parent layer.

## 10. resolve and resolveAndBind

Two common methods on Configuration are resolve and resolveAndBind.

- **resolve** resolves root modules and their requires dependencies.
- **resolveAndBind** performs resolution and adds a service binding step for services used within the module graph being resolved.

In the example, the host actively scans provides to select root plugin modules. Therefore, resolve is sufficient: each plugin is explicitly selected, and plugin dependencies are resolved alongside it.

resolveAndBind is useful when the resolution model needs to automatically add providers for services used by modules in the graph being resolved. It does not replace root module design, plugin directory checks, or calling ServiceLoader. Choose the method based on how the system determines the set of modules to load.

## 11. Error Handling and Plugin Operations

### No Plugins Present

Having zero providers is a valid state. The host can continue running with baseline functionality, display a message, or refuse to start depending on product requirements.

### Missing Dependencies

ModuleFinder or configuration resolution can fail if a plugin is missing a required module, has an invalid module descriptor, or has conflicting dependencies.

Log the module name and plugin path clearly so diagnostics are traceable. Avoid catching every RuntimeException and ignoring it, as that can mask real configuration bugs.

### ServiceConfigurationError

ServiceLoader can throw ServiceConfigurationError when a provider is invalid, cannot be instantiated, does not satisfy the service type, or has inconsistent service declarations.

Catch errors around provider iteration. If a plugin fails, host policy may be to halt the entire loading process or record the failing plugin and continue with other plugins. Choose a clear and consistent policy.

### Errors During Plugin Execution

A provider may instantiate successfully yet throw an exception inside a business method. Handle these errors individually per plugin if plugins are independent and the host permits continuation.

One plugin should not break the entire pipeline merely because of an isolated input or processing error.

### Lifecycle and Reloading Plugins

ModuleLayer has no close method to immediately unload a plugin. Whether a layer and class loader can be reclaimed depends on no references remaining to them, as well as to threads, context class loaders, callbacks, caches, and resources created by the plugin.

If reloading is needed:

1. Stop sending new requests to the old plugin.
2. Ask the plugin to stop its work and close resources it manages.
3. Stop threads or executors belonging to the plugin per the lifecycle contract.
4. Remove listeners, callbacks, and references from the host.
5. Create a new layer for the new plugin version.
6. Retain references to the old layer only while active work genuinely still needs it.

If strict reloading or isolation is required, running each plugin or group of plugins in a separate process may be easier to manage. A separate ModuleLayer alone does not guarantee immediate unloading or security isolation.

## 12. Design Principles to Maintain

- Place the service interface in a stable API module in a parent layer.
- Host declares requires and uses for the service type.
- Plugins declare requires API and provides ... with ... in their module descriptors.
- Scan metadata before instantiating providers.
- Explicitly select root modules and check dependencies during resolution.
- Use ServiceLoader.load(layer, service) for providers in custom layers.
- Do not rely on provider order to determine business priority.
- Define separate error policies for module resolution, provider creation, and plugin invocations.
- Do not treat ModuleLayer or class loaders as a security boundary.
- Design lifecycles so the host can stop plugins and release references when needed.

## Conclusion

JPMS combines module descriptors, ModuleFinder, Configuration, ModuleLayer, and ServiceLoader to build a dynamic plugin mechanism. The service API provides a shared contract; uses and provides declare consumer and provider sides; ModuleFinder locates plugin JARs; Configuration.resolve resolves dependencies; ModuleLayer creates the child module loading environment; ServiceLoader.load(layer, service) finds providers in that layer.

This organization gives the host control over when and which modules are loaded, keeps plugins separate from the boot layer, and communicates through a stable service API. In production implementations, add error handling, lifecycle management, and dependency testing so the plugin system behaves predictably on modern JDKs.