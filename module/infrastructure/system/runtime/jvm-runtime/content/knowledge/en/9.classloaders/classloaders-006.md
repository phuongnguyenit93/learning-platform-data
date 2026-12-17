# Resource loading, ServiceLoader, and component discovery

Java applications often need to read resources bundled alongside classes or JARs: configuration files, templates, schemas, messages, certificates, plugin metadata, and extension lists. An application may also need to locate implementations of an interface to select an appropriate encoder, driver, processor, or plugin at runtime.

Java provides two related sets of mechanisms:

- **Resource loading:** locating and reading resources through `Class`, `ClassLoader`, or `Module`.
- **Service discovery:** discovering implementations of a service, typically via `ServiceLoader` and the Java Service Provider Interface (SPI).

Understanding which class loader is searching for a resource, how resource paths are interpreted, and which class loader `ServiceLoader` uses prevents errors such as files not found in JARs, discovering only one plugin, type-incompatible providers, or applications behaving differently between an IDE and deployment environments.

This lesson belongs to the **Class Loaders** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, the memory model, and GC to threading mechanisms and resource management; while practicing reading GC logs, thread dumps, heap dumps, and Java Flight Recorder to explain errors and optimize runtime behavior.

After this lesson, you will be able to:

- Distinguish resource loading via `Class`, `ClassLoader`, and `Module`.
- Determine how to write relative and absolute resource paths.
- Read resources from class output directories or JARs using safe streams.
- Find multiple resources with the same name using `getResources` and understand class loader effects.
- Declare service providers on the classpath and module path.
- Use `ServiceLoader` to locate, iterate, and instantiate providers.
- Understand the role of the thread context class loader in applications with plugins or frameworks.
- Design a component discovery workflow with controlled error handling, lifecycle management, and compatibility.

## 1. What is a resource and where is it stored?

A resource is data that an application needs to read at runtime that is not necessarily class bytecode. Examples include:

- Configuration files such as properties, YAML, or JSON.
- Email, HTML, or report templates.
- XML schemas, JSON Schemas, or test data.
- Localization and internationalization message files.
- Metadata describing plugins or service providers.
- Default data files packaged inside a JAR.

Resources are usually packaged with the application in a class output directory or inside a JAR:

~~~text
application/
+-- com/example/Main.class
+-- com/example/config/Defaults.class
+-- app.properties
+-- templates/
|   +-- invoice.html
+-- META-INF/
    +-- services/
        +-- com.example.spi.Formatter
~~~

In a JAR, these items are archive entries. They are not necessarily standalone files on the filesystem once the application is deployed.

### Resource paths are logical names

Resource APIs look up resources by pathname, for example:

~~~text
app.properties
com/example/config/defaults.properties
templates/invoice.html
META-INF/services/com.example.spi.Formatter
~~~

Resource names normally use forward slashes `/` as separators, even on Windows. Do not use backslashes to construct resource names by filesystem conventions.

Resource names are usually case-sensitive when stored in JARs or on case-sensitive filesystems. `config/app.properties` and `Config/app.properties` can be two distinct names.

### Resources are not necessarily Files

A resource can come from:

- A class output directory.
- A JAR on the classpath.
- A module in a runtime image.
- A custom class loader.
- A resource mechanism provided by a framework or container.

Therefore, do not assume every resource URL can be converted into a `java.io.File` or `java.nio.file.Path`. URLs may use `file:`, `jar:`, `jrt:`, or another implementation-provided protocol.

## 2. Three common ways to locate resources

Java offers multiple APIs to locate resources. The API choice determines how the path is interpreted and which class loader is used.

### 2.1. Class.getResource

`Class.getResource` searches relative to the class's package if the name does not start with `/`. If the name starts with `/`, the name is interpreted from the root of the resource namespace.

~~~java
package com.example.config;

public class Settings {
    public void load() {
        var relative = Settings.class.getResource("defaults.properties");
        var absolute = Settings.class.getResource("/app.properties");
    }
}
~~~

The two calls look for:

- `defaults.properties` in the package resource `com/example/config/`.
- `app.properties` from the root of the resource namespace.

When a resource sits in the same package as the class, relative syntax is often convenient. When a resource sits at the classpath root or module resource namespace root, use a path starting with `/`.

### 2.2. ClassLoader.getResource

`ClassLoader.getResource` takes a resource name without a leading `/`. The name is searched from the root of the class loader's resource namespace.

~~~java
ClassLoader loader = Settings.class.getClassLoader();

var defaults = loader.getResource(
        "com/example/config/defaults.properties");

var appConfig = loader.getResource("app.properties");
~~~

If you pass `/app.properties` to `ClassLoader.getResource`, that name is not interpreted the same way as `Class.getResource`. Omit the leading `/`.

`ClassLoader.getResource` returns a `URL` or `null` if the resource is not found.

### 2.3. Module.getResourceAsStream

For applications using the Java Platform Module System (JPMS), `Module` provides an API to retrieve resources inside the module:

~~~java
Module module = Settings.class.getModule();

try (var input = module.getResourceAsStream(
        "com/example/config/defaults.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }
    // Read the input stream.
}
~~~

The resource name passed to `Module.getResourceAsStream` is resolved from the module root and has no leading `/`.

Resources in packages of a named module are subject to module encapsulation rules. Certain resources in unopened packages may be inaccessible via resource APIs from other modules. When designing modules, explicitly decide which packages should be opened if resources must be accessed from other modules via the corresponding mechanism.

### Quick comparison

| API | Path interpretation | Lookup mechanism |
|---|---|---|
| `Class.getResource("x")` | Relative to the class's package | Class loader/module associated with the class |
| `Class.getResource("/x")` | From the resource namespace root | Class loader/module associated with the class |
| `ClassLoader.getResource("x")` | From the root, no leading `/` | The invoked class loader |
| `Module.getResourceAsStream("x")` | From the module root, no leading `/` | Resources belonging to that module |

If you are unsure which class loader is in use, start from a class representing the component or pass a loader explicitly instead of relying on an implicit loader.

## 3. Reading resources safely with streams

A common approach is obtaining an `InputStream` and reading data. Always close streams using `try`-with-resources.

Example reading properties with UTF-8:

~~~java
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class AppConfig {
    public static Properties load() {
        Properties properties = new Properties();

        try (InputStream input =
                     AppConfig.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing resource: /app.properties");
            }

            try (var reader = new InputStreamReader(
                    input, StandardCharsets.UTF_8)) {
                properties.load(reader);
            }
        } catch (java.io.IOException e) {
            throw new IllegalStateException("Cannot read app.properties", e);
        }

        return properties;
    }
}
~~~

Here:

- `getResourceAsStream` returns `null` if the resource is not found.
- `InputStreamReader` explicitly specifies UTF-8 to read Unicode content.
- `try`-with-resources ensures both reader and stream are closed.
- Exceptions are wrapped with resource details for easier diagnostics.

Note: `Properties.load(InputStream)` uses the legacy ISO-8859-1 encoding rule. If a properties file is saved as UTF-8, use `Properties.load(Reader)` with `InputStreamReader` and `StandardCharsets.UTF_8` as shown.

### Reading text as a String

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;

static String readText(String name) throws IOException {
    try (InputStream input =
                 Main.class.getResourceAsStream(name)) {
        if (input == null) {
            throw new IOException("Resource not found: " + name);
        }

        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
~~~

`readAllBytes` suits resources of small, bounded size. For large files, continuous streams, or unbounded content, read with a buffer rather than loading everything into memory.

### Reading URLs and handling protocols

If a URL is needed:

~~~java
var url = Main.class.getResource("/templates/invoice.html");

if (url == null) {
    throw new IllegalStateException("Template not found");
}

try (var input = url.openStream()) {
    // Read resource content.
}
~~~

Do not do the following by default:

~~~java
// Do not assume a resource URL is always a file on disk.
var file = new java.io.File(url.toURI());
~~~

When an application runs from a JAR, the URL may look like `jar:file:...!/templates/invoice.html`, which is not a regular filesystem path. If you only need to read data, use `URL.openStream` or `getResourceAsStream`. Convert to `Path` only after confirming the protocol is `file` or mounting the JAR filesystem properly.

## 4. Finding one or many identically named resources

`ClassLoader.getResource` returns the first matching resource found by the loader. In applications with multiple JARs, there may be multiple resources with the same name.

For example, two libraries both contain:

~~~text
META-INF/app/extensions.properties
~~~

If you only call `getResource`, the application receives only one URL according to the class loader's search order. To list all identically named resources, use `getResources`.

~~~java
import java.io.IOException;
import java.net.URL;
import java.util.Enumeration;

static void listExtensionMetadata(ClassLoader loader)
        throws IOException {
    Enumeration<URL> resources =
            loader.getResources("META-INF/app/extensions.properties");

    while (resources.hasMoreElements()) {
        URL url = resources.nextElement();
        System.out.println(url);

        try (var input = url.openStream()) {
            // Read metadata at this URL.
        }
    }
}
~~~

### Why is getResources important?

An application may be assembled from multiple JARs:

~~~text
application
|
+-- app.jar
|   +-- META-INF/app/extensions.properties
|
+-- plugin-a.jar
|   +-- META-INF/app/extensions.properties
|
+-- plugin-b.jar
    +-- META-INF/app/extensions.properties
~~~

`getResources` discovers all identically named metadata visible to the class loader. The application can merge those declarations into a single component list.

### Resource order should not be treated as a contract

By default, `ClassLoader` usually delegates to its parent loader before searching locally. However, custom class loaders can alter the search strategy or order.

Do not assume URL ordering will always match between an IDE, application server, plugin container, and standalone runtime. If order carries business meaning, declare explicit priority in metadata and sort after reading rather than relying on enumeration order.

### Duplicate resource names can cause wrong configurations

If two JARs both contain `app.properties`, `getResource` may return a different file from the one the developer is viewing in the project. When investigating:

1. Print the actual resource URL.
2. Use `getResources` to see how many copies exist.
3. Check which class loader is searching.
4. Check the classpath/module path ordering.
5. Define rules for selecting or merging configurations.

## 5. Service Provider Interface (SPI) and ServiceLoader

Resource loading locates data. `ServiceLoader` locates implementations of a service interface following a standard Java convention.

An SPI typically consists of:

- An interface or abstract service published by an API module.
- One or more providers implementing the service.
- Metadata describing providers for runtime discovery.
- A consumer using `ServiceLoader` to locate and use providers.

For example, an application needs report formatters:

~~~java
package com.example.spi;

public interface ReportFormatter {
    String format(Report report);
}
~~~

First provider:

~~~java
package com.example.csv;

import com.example.spi.Report;
import com.example.spi.ReportFormatter;

public final class CsvFormatter implements ReportFormatter {
    public String format(Report report) {
        return "CSV:" + report.title();
    }
}
~~~

Second provider:

~~~java
package com.example.json;

import com.example.spi.Report;
import com.example.spi.ReportFormatter;

public final class JsonFormatter implements ReportFormatter {
    public String format(Report report) {
        return "JSON:" + report.title();
    }
}
~~~

The consumer does not need to import each implementation directly. It can discover providers via `ServiceLoader`.

~~~java
import java.util.ServiceLoader;
import com.example.spi.ReportFormatter;

ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class);

for (ReportFormatter formatter : loader) {
    System.out.println(formatter.getClass().getName());
}
~~~

This model reduces compile-time coupling between consumers and individual providers. The consumer only needs to know the service interface.

## 6. Declaring providers on the classpath

For applications using the classpath or unnamed modules, `ServiceLoader` looks for configuration files following the convention:

~~~text
META-INF/services/<fully-qualified-service-name>
~~~

For the service `com.example.spi.ReportFormatter`, the filename is:

~~~text
META-INF/services/com.example.spi.ReportFormatter
~~~

Example contents:

~~~text
com.example.csv.CsvFormatter
com.example.json.JsonFormatter
~~~

Each line holds the fully qualified name of a provider class. The file is read as UTF-8; whitespace and comment lines starting with `#` are allowed.

A provider JAR may have the structure:

~~~text
report-csv.jar
+-- com/example/csv/CsvFormatter.class
+-- META-INF/
    +-- services/
        +-- com.example.spi.ReportFormatter
~~~

When this JAR is on the classpath visible to the class loader used by `ServiceLoader`, the declared provider can be discovered.

### Requirements for providers on the classpath

For a provider declared in a `META-INF/services` file on the classpath:

- The provider name must be the exact binary name of the class.
- The provider must be locatable by the class loader used to load the service.
- The provider class must be `public`, concrete, and implement the service type.
- The provider needs a `public` no-argument constructor for `ServiceLoader` to instantiate it via the classpath provider mechanism.
- The service interface must have the exact same class identity that the provider implements.

If the class cannot be loaded or instantiated, `ServiceLoader` can throw `ServiceConfigurationError` while iterating providers.

### Multiple JARs declaring the same service

Each JAR can contain a `META-INF/services` file with the same service name. `ServiceLoader` aggregates all declarations found by the class loader.

Example:

~~~text
provider-csv.jar
  META-INF/services/com.example.spi.ReportFormatter
    com.example.csv.CsvFormatter

provider-json.jar
  META-INF/services/com.example.spi.ReportFormatter
    com.example.json.JsonFormatter
~~~

The consumer can discover both providers without modifying code when adding a new JAR to the runtime environment, provided the class loader and packaging configuration are correct.

## 7. Declaring providers on the module path

With JPMS, providers can be declared in module descriptors instead of `META-INF/services` files.

API module defining the service interface and exporting the API package:

~~~java
module com.example.report.api {
    exports com.example.spi;
}
~~~

Consumer module declaring service usage:

~~~java
module com.example.report.app {
    requires com.example.report.api;
    uses com.example.spi.ReportFormatter;
}
~~~

Provider module declaring an implementation:

~~~java
module com.example.report.csv {
    requires com.example.report.api;

    provides com.example.spi.ReportFormatter
        with com.example.csv.CsvFormatter;
}
~~~

Syntax:

~~~java
uses <service-type>;
provides <service-type> with <provider-type>;
~~~

### Provider classes in named modules

A provider declared in a module descriptor must follow `ServiceLoader` provider rules. Typically, the provider class is `public` with a `public` no-argument constructor. A named module can also declare a `public static` provider method named `provider` returning the service type; in this case, the class supplying the method does not need to directly implement the service interface.

Example provider method:

~~~java
package com.example.csv;

import com.example.spi.ReportFormatter;

public final class CsvProvider {
    public static ReportFormatter provider() {
        return new CsvFormatter();
    }
}
~~~

Module descriptor:

~~~java
module com.example.report.csv {
    requires com.example.report.api;

    provides com.example.spi.ReportFormatter
        with com.example.csv.CsvProvider;
}
~~~

A provider method is useful when constructing an implementation requires a factory, configuration, or selecting a specific object.

### uses is a consumer-side declaration

In named modules, the module calling `ServiceLoader` must declare `uses` for the service type. Without this declaration, service lookup in a module context can fail with a service configuration error.

The provider module must be resolved into the module layer in use. Simply having a JAR file sitting somewhere on disk does not mean the provider module was added to the layer or is visible to the runtime.

### ServiceLoader by module layer

When an application creates a dedicated module layer, use the overload accepting `ModuleLayer`:

~~~java
ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(moduleLayer, ReportFormatter.class);
~~~

This suits plugin systems using module layers to load an independent group of modules. It binds provider discovery to the layer rather than relying solely on the default context class loader.

## 8. Iterating providers and instantiation timing

`ServiceLoader` supports iterating providers via an iterator or a stream.

### Iterator

~~~java
ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class);

for (ReportFormatter formatter : loader) {
    String output = formatter.format(report);
    System.out.println(output);
}
~~~

Providers are discovered and instantiated lazily as needed during iteration. Instantiation can execute constructors or provider methods, so iteration is not always a pure metadata operation.

`ServiceLoader` caches already-loaded providers inside the loader instance. Subsequent iterations can reuse cached providers.

### Stream and Provider

Java 9 and later provide streams to inspect provider information before instantiation:

~~~java
ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class);

loader.stream()
        .map(ServiceLoader.Provider::type)
        .forEach(type -> System.out.println(type.getName()));
~~~

`Provider.type()` returns the provider type. When an instance is needed, call `Provider.get()`:

~~~java
loader.stream()
        .filter(provider ->
                provider.type().getName().contains("Csv"))
        .map(ServiceLoader.Provider::get)
        .forEach(formatter -> System.out.println(formatter.getClass()));
~~~

Streams enable filtering based on type metadata prior to instantiating providers. However, parsing provider configuration and loading classes may still occur while traversing the stream.

### Lazy providers do not mean errors never occur

Some errors surface only when `ServiceLoader` actually advances to a problematic provider:

- Provider class not found.
- Provider lacks a valid constructor or provider method.
- Provider is incompatible with the service type.
- Constructor or provider method throws an exception.
- Metadata declares a wrong class name or invalid syntax.

Service configuration errors are typically represented by `ServiceConfigurationError`. Preserve the underlying cause when logging to diagnose the root issue.

### reload()

`ServiceLoader` has a `reload()` method to clear its cache of loaded providers, allowing the next iteration to re-discover providers using the loader's mechanism.

~~~java
loader.reload();
~~~

`reload()` does not add new JARs to the classpath of an already-created class loader, nor does it alter an already-resolved module layer. To discover new plugins, an application usually needs to create an appropriate class loader or module layer, and then create a new `ServiceLoader` or reload within a scope able to see those providers.

`ServiceLoader` is not designed for safe concurrent use from multiple threads without external synchronization. Avoid sharing a single `ServiceLoader` instance across multiple threads iterating or calling `reload`.

## 9. Thread context class loader

In simple applications, the current class's class loader is usually sufficient for finding dependencies. However, in frameworks, application servers, executors, or plugin systems, library code may need to locate classes/resources belonging to the application calling it.

Java provides the **thread context class loader (TCCL)** to pass class loading context along a thread.

Getting TCCL:

~~~java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
~~~

Setting TCCL:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    runFrameworkOperation();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

TCCL is commonly used by frameworks or libraries to locate providers, drivers, or resources in the application's context. For example, `ServiceLoader.load(Service.class)` uses the current thread's context class loader per API specification.

### Why is TCCL important?

Suppose:

- The framework is loaded by a parent class loader.
- A plugin is loaded by a child class loader.
- The framework calls a library that needs to discover a provider supplied by the plugin.

If the library uses only its own defining class loader, it may not see providers in the child loader. TCCL lets the container set the appropriate loader so framework code can locate providers in the application's context.

### Avoid unintended TCCL mutations

If you change TCCL, always restore the old value in `finally`. Otherwise, a thread reused in a thread pool can retain the class loader of a previous plugin or application.

This can cause:

- Resources or providers being looked up in the wrong application.
- Old application class loaders being retained.
- Memory leaks when redeploying applications in a container.
- Hard-to-reproduce behavior because only certain threads carry a different context loader.

## 10. Component and plugin discovery

`ServiceLoader` is the standard choice when components can be modeled by a service interface. However, some systems require richer metadata such as display names, priorities, capabilities, versions, or activation conditions.

You can build a registry using custom metadata resources.

For example, each JAR contains:

~~~text
META-INF/app/components.properties
~~~

Contents:

~~~properties
component.csv=com.example.csv.CsvFormatter
component.json=com.example.json.JsonFormatter
~~~

The application can use `getResources` to find all metadata files, read them, and build a registry. If using properties with Unicode, read with a `Reader` and UTF-8 as shown earlier.

A custom index format might contain:

~~~text
com.example.csv.CsvFormatter
com.example.json.JsonFormatter
~~~

Each line describes a component. This is an application-defined convention; the JVM does not automatically interpret these custom metadata files.

### ServiceLoader or custom registry?

| Need | Suitable mechanism |
|---|---|
| Locate implementations of an interface | `ServiceLoader` |
| Providers can be added via new JARs | `ServiceLoader` or metadata registry |
| Need extra metadata like priority, capabilities | `ServiceLoader` combined with annotations/config, or custom registry |
| Need to find all same-named resources across multiple JARs | `ClassLoader.getResources` |
| Need to scan classes by annotation | Dedicated scanning library/framework or build-time metadata index |
| Plugins isolated via module layers | `ServiceLoader.load(ModuleLayer, Service)` |
| Need explicit class loader control for plugins | `ServiceLoader.load(service, pluginLoader)` or dedicated loader |

Java SE does not provide a standard API to scan the entire classpath and automatically discover all classes bearing arbitrary annotations. Classpath scanning is typically implemented by frameworks walking JARs/directories or reading build-time generated indexes. Distinguish framework mechanisms from standard JVM features.

## 11. Designing plugins with dedicated class loaders

A simple plugin system can use one class loader per plugin:

~~~text
Application
|
+-- API / Service interface (parent loader)
|
+-- Plugin loader A
|   +-- Plugin A implementation
|   +-- Plugin A dependencies
|
+-- Plugin loader B
    +-- Plugin B implementation
    +-- Plugin B dependencies
~~~

The key point is that the service interface should be defined in a shared loader, usually the parent loader. Plugins can implement that interface with classes in their own loaders.

If a plugin bundles a copy of the service interface and the child loader redefines that interface, the provider may not be recognized as an implementation of the service type the application expects. Two classes with the same name but different defining class loaders are still two different types.

### Example: loading providers with an explicit loader

~~~java
ClassLoader pluginLoader = createPluginClassLoader(pluginPath);

ServiceLoader<ReportFormatter> loader =
        ServiceLoader.load(ReportFormatter.class, pluginLoader);

for (ReportFormatter formatter : loader) {
    register(formatter);
}
~~~

This snippet illustrates the concept. `createPluginClassLoader` must be designed with an appropriate parent, delegation rules, permissions, and loader closing lifecycle.

### Closing URLClassLoader

When using `URLClassLoader` to load plugins from JARs, `URLClassLoader` implements `Closeable`. When a plugin is unloaded and no longer used, close the loader:

~~~java
try (var pluginLoader = new java.net.URLClassLoader(
        pluginUrls,
        ReportFormatter.class.getClassLoader())) {

    ServiceLoader<ReportFormatter> services =
            ServiceLoader.load(ReportFormatter.class, pluginLoader);

    for (ReportFormatter formatter : services) {
        register(formatter);
    }
}
~~~

This example only demonstrates closing a loader after use. In real applications, you cannot close the loader immediately upon exiting a block if plugin providers or classes are still in use. You need a shutdown sequence to stop the plugin and release threads, callbacks, executors, resources, and references before closing the loader.

Closing `URLClassLoader` releases the resources managed by the loader; it does not itself guarantee plugin classes are unloaded immediately. Class unloading depends on the class loader becoming unreachable and appropriate GC conditions.

### Threads and resources can keep a plugin alive

A plugin may fail to unload if references remain from:

- Threads actively executing plugin code.
- `ThreadLocal` values on thread pools.
- TCCL on shared threads.
- Static registries of the application.
- Listeners or callbacks not unregistered.
- Executors or timers created by the plugin.
- Cached and retained `ServiceLoader`/provider instances.

When supporting plugin reloads, clearly establish ownership of threads, listeners, caches, and provider instances, and clean up references before discarding the loader.

## 12. Common errors in resource loading and service discovery

| Symptom | Possible cause | How to check |
|---|---|---|
| `getResource` returns `null` | Wrong path, wrong casing, or resource not packaged | Print resource name, inspect JAR contents and class output |
| `Class.getResource` searches wrong location | Confusing package-relative paths with paths starting with `/` | Check the class's package and add/remove leading `/` appropriately |
| `ClassLoader.getResource` cannot find resource | Included leading `/` or called wrong loader | Use root-relative name without leading `/`, verify loader |
| Resource readable in IDE but missing in JAR | Build failed to copy resource or resource outside source/resource root | Inspect JAR using an archive listing tool |
| Reading resource from JAR throws `FileNotFound` | Converted a `jar:` URL into `File` | Use `openStream` or `getResourceAsStream` |
| Only one metadata file found | Used `getResource` instead of `getResources` | List all URLs sharing the name |
| `ServiceLoader` does not discover provider | Missing `META-INF/services` or missing `uses`/`provides` in module | Inspect JAR/module descriptors and loader |
| `ServiceConfigurationError` | Wrong provider name, unloadable class, or constructor/provider method error | Read cause and inspect metadata |
| Provider not assignable | Service interface loaded by a different loader | Check defining loaders of service and provider |
| New plugin does not appear after reload | Current class loader/module layer does not see the new JAR | Create an appropriate loader/layer and a corresponding `ServiceLoader` |
| Plugin does not unload after redeploy | Threads, TCCL, `ThreadLocal`, or registries still retain loader | Clean up lifecycle and inspect heap dump/GC roots |

### Inspecting JAR contents

You can use the JDK command:

~~~bash
jar tf application.jar
~~~

Look for paths such as:

~~~text
app.properties
templates/invoice.html
META-INF/services/com.example.spi.ReportFormatter
~~~

If a resource does not appear in the entry list, the issue lies in packaging or build configuration prior to resource lookup in the JVM.

### Printing the actual resource source

~~~java
var url = Main.class.getResource("/app.properties");
System.out.println("app.properties = " + url);
~~~

If multiple copies exist:

~~~java
var loader = Main.class.getClassLoader();
var all = loader.getResources("app.properties");

while (all.hasMoreElements()) {
    System.out.println(all.nextElement());
}
~~~

The URL reveals whether the resource came from a directory, a JAR, or another protocol. This is a quick diagnostic step when the runtime environment selects the wrong configuration.

## 13. Workflow for investigating undiscovered services

When `ServiceLoader` fails to find a provider, check in order:

1. **Service type:** confirm the exact interface or abstract service requested by the consumer.
2. **Provider metadata:** for the classpath, check the `META-INF/services` filename and the provider names on each line.
3. **Module descriptor:** for named modules, check `uses` in the consumer and `provides ... with ...` in the provider.
4. **Runtime packaging:** verify the provider JAR/module is actually in the classpath or module layer being used.
5. **Class loader:** print the defining loaders of the service interface and provider class; verify loaders see the same service type.
6. **Provider construction:** check for a `public` no-argument constructor or `public static` `provider` method matching the provider type.
7. **Iterating providers:** add logging around the iterator/stream because failures may surface only when loading or instantiating a provider.
8. **Provider dependencies:** verify classes needed by the constructor/provider method are present and compatible.
9. **Module layer:** if using JPMS, verify the provider module was resolved into the layer.
10. **Caching and reloading:** check whether a `ServiceLoader` instance holds stale cached entries; create an appropriate loader if the plugin set changed.

Do not inspect only the service descriptor file in project sources. Inspect the descriptor inside the final JAR and which class loader is actually reading that descriptor.

## 14. Self-check exercises

### Exercise 1: Relative and absolute resource paths

A class in package `com.example.config` needs to read `defaults.properties` in the same package and `app.properties` at the root of the resource namespace.

**Question:** Write the two appropriate `Class.getResource` calls. If using `ClassLoader.getResource`, how must the paths change?

**Hint:** `Class.getResource` allows package-relative paths or paths starting with `/`; `ClassLoader.getResource` uses root-relative names without a leading `/`.

### Exercise 2: Locating duplicate resource names

Two JARs both contain `META-INF/app/extensions.properties`. The application only reads the file from the first JAR.

**Question:** Why can `getResource` return only a single URL? Use `getResources` to list all metadata and propose a merging approach.

**Hint:** Do not rely on enumeration order if priority is a business rule.

### Exercise 3: Declaring ServiceLoader on the classpath

You have an interface `PaymentProcessor` and two implementations `CardProcessor` and `WalletProcessor`.

**Question:** What should the service descriptor filename and contents be? What conditions must providers meet for `ServiceLoader` to instantiate them?

**Hint:** The path sits under `META-INF/services` and the filename is the fully qualified name of the service interface.

### Exercise 4: Declaring services on the module path

An application module uses `ReportFormatter`, while another module provides `CsvFormatter`.

**Question:** Which directive must the consumer declare? Which directive must the provider module declare?

**Hint:** Distinguish `uses` from `provides ... with ...`.

### Exercise 5: Provider not discovered in a plugin

A framework lives in a parent class loader, a plugin lives in a child class loader, and the plugin contains a service provider. `ServiceLoader.load(Service.class)` does not find the provider.

**Question:** What is the role of the thread context class loader? Try using the overload accepting an explicit class loader and verify the service interface is shared from the parent loader.

**Hint:** Same class name alone is not enough; the defining class loader determines class identity.

### Exercise 6: Plugin fails to unload

After reloading a plugin, a heap dump still shows the old class loader as reachable.

**Question:** Which references could keep the loader alive? Propose an order for stopping threads, clearing `ThreadLocal`, restoring TCCL, removing listeners, and closing `URLClassLoader`.

**Hint:** Closing a loader does not automatically clear all references to already-loaded classes or objects.

## 15. Key takeaways for resource loading and component discovery

When a resource or provider cannot be found, answer four questions:

1. **What is the exact resource/service name?** Check packages, slashes `/`, casing, and the service binary name.
2. **Who is searching?** Identify the `Class`, `ClassLoader`, `Module`, or thread context class loader being used.
3. **Where is the resource/provider packaged?** Check output directories, JAR entries, service descriptors, or module descriptors.
4. **How is the lifecycle managed?** Close streams, manage provider caches, stop plugin threads, and release class loaders when needed.

Use `Class` or `Module` when a resource belongs to a specific component; use `ClassLoader` when choosing a loader or looking up resources by name; use `getResources` when aggregating metadata across multiple JARs. Use `ServiceLoader` for standard SPIs and custom registries when custom metadata is needed. With plugins, treat class loaders, TCCL, threads, and provider instances as part of the component lifecycle to prevent discovery failures and memory leaks during deployment or reload.
