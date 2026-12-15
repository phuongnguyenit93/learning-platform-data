# Registering Providers on the Classpath with META-INF/services (ServiceLoader)

## 1. The problem: plugging in implementations without changing caller code

Suppose an application defines a `Greeter` interface. When compiling the application, we want the caller code to know only this interface; at runtime, libraries can supply one or more implementation classes. Java provides the Service Provider Interface (SPI) mechanism and `java.util.ServiceLoader` to locate implementations satisfying a service contract.

When a provider is deployed on the **classpath**, the standard registration method is placing a properly named **resource file** inside the `META-INF/services/` directory. Inside the file, each line specifies the fully qualified name of an implementation class. `ServiceLoader` relies on this resource to discover providers in directories or JARs on the relevant class loader's classpath.

This mechanism has existed since Java 6, yet it **remains a standard, actively supported API in modern JDKs**. It is especially useful for plugins, adapters, encoders, formatters, and many cases where implementations are assembled via libraries.

**Roles to distinguish:**

| Component | Responsible for |
| --- | --- |
| Service type | Interface or abstract class representing the shared contract, e.g., `demo.spi.Greeter` |
| Provider class | Public class implementing the service, e.g., `demo.impl.EnglishGreeter` |
| Provider-configuration file | Resource `META-INF/services/<service-name>` listing provider names |
| Consumer | Application calling `ServiceLoader.load(Greeter.class)` and using providers via the interface |
| Runtime classpath/class loader | Determines which resources and provider classes can actually be found |

Simply creating a class that `implements Greeter` **does not automatically register** it. Similarly, creating a valid configuration file without placing it on the runtime classpath prevents `ServiceLoader` from finding the provider.

## 2. Exact rules for META-INF/services

For the service type `demo.spi.Greeter`, the resource name and location are:

~~~text
META-INF/services/demo.spi.Greeter
~~~

Example file contents:

~~~text
# Each line is the fully qualified binary name of a provider class
demo.impl.EnglishGreeter
demo.impl.VietnameseGreeter
~~~

Rules to remember:

1. **The file name** must be the *fully qualified binary name* of the service type, not the implementation class name. For a regular top-level interface, that is package name + interface name, such as `demo.spi.Greeter`. If the service type is a nested class, the binary name uses `$`.
2. **Each line inside** is a *fully qualified binary name* of a provider class. Do not add `.class`, `new`, `implements`, commas, or other Java syntax.
3. The file must be encoded in **UTF-8**. Save as UTF-8 without BOM to avoid adding unwanted characters before a provider name.
4. Blank lines and spaces/tabs surrounding a provider name are ignored. `#` begins a comment through the end of the line, including after a provider name.
5. Duplicate provider names within one file or across configuration files for the same service are ignored during provider discovery; do not repeat entries to boost priority.
6. Provider classes may reside in a different JAR than the configuration file, provided the appropriate class loader can see both the configuration and the class to load.
7. On the classpath, a provider is a public class compatible with the service type with a **public, no-argument constructor**; `ServiceLoader` instantiates it when needed. The `public static provider()` factory method mechanism is for providers in **named modules**, not a replacement for the constructor in this classpath example.

**Common pitfall:** the file lives at `src/main/resources/META-INF/services/...` in a build project, but in the actual runtime output/JAR it must be at the **classpath root**: `META-INF/services/...`. If packaged as `resources/META-INF/services/...`, ServiceLoader will not read it by default.

## 3. Complete example: a service and two providers on the classpath

The following example uses Java 17+ and requires no external libraries. Directory tree:

~~~text
spi-demo/
├── src/
│   └── main/
│       ├── java/
│       │   └── demo/
│       │       ├── spi/
│       │       │   └── Greeter.java
│       │       ├── impl/
│       │       │   ├── EnglishGreeter.java
│       │       │   └── VietnameseGreeter.java
│       │       └── app/
│       │           └── Main.java
│       └── resources/
│           └── META-INF/
│               └── services/
│                   └── demo.spi.Greeter
~~~

### 3.1. Defining the service contract

`src/main/java/demo/spi/Greeter.java`:

~~~java
package demo.spi;

public interface Greeter {
    String id();
    String greet(String name);
}
~~~

`id()` tells the application which variant a provider handles; `greet()` is the shared behavior. The consumer does not need to import any implementation to use this contract.

### 3.2. Writing the first provider

`src/main/java/demo/impl/EnglishGreeter.java`:

~~~java
package demo.impl;

import demo.spi.Greeter;

public final class EnglishGreeter implements Greeter {
    public EnglishGreeter() {
    }

    @Override
    public String id() {
        return "en";
    }

    @Override
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

The class is `public`, implements the service properly, and declares an explicit `public` no-argument constructor.

### 3.3. Writing the second provider

`src/main/java/demo/impl/VietnameseGreeter.java`:

~~~java
package demo.impl;

import demo.spi.Greeter;

public final class VietnameseGreeter implements Greeter {
    public VietnameseGreeter() {
    }

    @Override
    public String id() {
        return "vi";
    }

    @Override
    public String greet(String name) {
        return "Xin chao, " + name + "!";
    }
}
~~~

Here, ASCII strings are used so console output matches across systems; the UTF-8 requirement for the service configuration file still applies.

### 3.4. Registering providers via resource without editing the consumer

`src/main/resources/META-INF/services/demo.spi.Greeter`:

~~~text
# Greeter implementations on the classpath
demo.impl.EnglishGreeter
demo.impl.VietnameseGreeter
~~~

The file name is **`demo.spi.Greeter`**, matching the `Greeter` interface; the lines inside are the fully qualified names of the **two implementation classes**, with exact casing.

### 3.5. Consumer code depending only on the service type

`src/main/java/demo/app/Main.java`:

~~~java
package demo.app;

import demo.spi.Greeter;
import java.util.ServiceLoader;

public class Main {
    public static void main(String[] args) {
        ServiceLoader<Greeter> greeters =
                ServiceLoader.load(Greeter.class);

        int count = 0;
        for (Greeter greeter : greeters) {
            System.out.println(
                    greeter.id() + " -> " + greeter.greet("An"));
            count++;
        }
        System.out.println("providers=" + count);
    }
}
~~~

There is no `new EnglishGreeter()` or `new VietnameseGreeter()` in the consumer. When the loop runs, `ServiceLoader` discovers and instantiates providers from the registered names.

## 4. Compiling, placing resources on the classpath, and running

Run the commands from the `spi-demo` directory. The `javac` command below uses relative paths and works on JDK 17+:

~~~bash
javac -encoding UTF-8 -d out src/main/java/demo/spi/Greeter.java src/main/java/demo/impl/EnglishGreeter.java src/main/java/demo/impl/VietnameseGreeter.java src/main/java/demo/app/Main.java
~~~

This creates `.class` files under `out/demo/...`; **`javac` does not automatically copy** `src/main/resources`. You must place `META-INF/services` into `out`, because `out` is the classpath root of this example.

On Linux/macOS (Bash):

~~~bash
cp -R src/main/resources/META-INF out/
java -cp out demo.app.Main
~~~

On Windows (PowerShell):

~~~powershell
Copy-Item -Recurse src/main/resources/META-INF out/
java -cp out demo.app.Main
~~~

Exact output when using the example configuration:

~~~text
en -> Hello, An!
vi -> Xin chao, An!
providers=2
~~~

If you have **not copied** the `META-INF/services/demo.spi.Greeter` resource into `out` and no matching provider exists elsewhere on the classpath, running the same application produces only:

~~~text
providers=0
~~~

Having no providers is not automatically an exception: the iterator simply yields no elements. The application needs a strategy if the service is mandatory, such as reporting a configuration error or using an explicitly chosen default implementation.

### 4.1. Packaging into a JAR and inspecting the resource

After copying the resource into `out`, run the following commands (available on JDK 17+):

~~~bash
jar --create --file greeter-demo.jar -C out .
jar --list --file greeter-demo.jar
java -cp greeter-demo.jar demo.app.Main
~~~

The output of `jar --list` must include the path:

~~~text
META-INF/services/demo.spi.Greeter
~~~

`java -cp greeter-demo.jar demo.app.Main` produces the same output with two providers. This is an important verification step: **inspect the final JAR that gets executed**, not just the project's source paths.

In Maven or Gradle projects following the `src/main/resources` convention, the standard resource-processing step puts the resource into the artifact. Even so, always verify the final artifact, especially when custom packaging or JAR-merging steps are involved.

## 5. How does ServiceLoader discover and instantiate providers?

Overview of the classpath processing flow:

1. The consumer calls `ServiceLoader.load(Greeter.class)`. By default, this uses the current thread's **thread context class loader**.
2. During iteration (`iterator`/for-each), the loader locates `META-INF/services/demo.spi.Greeter` resources visible to that class loader.
3. The loader reads each valid provider name, loads the class, verifies compatibility with the service type, and instantiates it using the public no-argument constructor.
4. The provider is returned via a `Greeter`-typed reference and added to the **ServiceLoader instance's own cache**.

`ServiceLoader` is **lazy**: calling `load` only creates the loader; locating and instantiating providers happens on demand when iterating or calling APIs that trigger queries. Never assume all providers are instantiated right at the `load` call.

### 5.1. Ordering and provider selection

With a single configuration file in the example, providers appear in the order of the two lines: English, then Vietnamese. If multiple JARs register the same service, the order of configuration files depends on how the class loader locates resources; **never use discovery order across JARs as a business rule**.

When multiple providers exist, select using capabilities declared on the interface (such as `id()`) rather than assuming "the first provider is best." For example, place the following snippet inside an application method:

~~~java
Greeter selected = null;
for (Greeter candidate : ServiceLoader.load(Greeter.class)) {
    if ("vi".equals(candidate.id())) {
        selected = candidate;
        break;
    }
}
if (selected == null) {
    throw new IllegalStateException("Missing vi Greeter provider");
}
System.out.println(selected.greet("An"));
~~~

This snippet illustrates selection; it is **not a standalone Java file**. When run in a program containing the `VietnameseGreeter` provider, it prints `Xin chao, An!`.

### 5.2. Caching and reload

A `ServiceLoader` object caches providers instantiated during iteration. Iterating the same loader again can reuse cached instances; creating a new `ServiceLoader` creates a separate cache.

`reload()` clears the cache so subsequent iterations locate and instantiate providers again. However, `reload()` **does not automatically add new JARs to the classpath** or alter a class loader's resource visibility. If a system supports runtime-changing plugins, class loader and lifecycle management are separate responsibilities.

`ServiceLoader` is not safe for concurrent use by multiple threads on the same instance. When concurrency is needed, establish proper ownership boundaries and synchronization.

### 5.3. When you need to specify a class loader

You can call:

~~~java
ServiceLoader<Greeter> loader =
        ServiceLoader.load(Greeter.class, myClassLoader);
~~~

This is an illustrative snippet where `myClassLoader` is a `ClassLoader` initialized elsewhere. It is useful in plugin environments with isolated class loaders. When creating a loader with the single-argument overload, `ServiceLoader.load(Greeter.class)` uses the current context class loader; a provider present on disk but invisible to that class loader will still not be found.

## 6. Common errors and how to check them

| Symptom | Common cause | How to verify/fix |
| --- | --- | --- |
| `providers=0` | Missing config file or file not at classpath root | Use `jar --list --file ...`, verify exact `META-INF/services/demo.spi.Greeter` |
| `providers=0` | Wrong service name in file name (provider name instead of interface name, wrong package/casing) | Match `Greeter.class.getName()` exactly against the file name |
| `providers=0` | Running with a different classpath than build, or resource omitted during packaging | Check `-cp` argument and executed artifact contents |
| `ServiceConfigurationError` during iteration | Wrong provider name, class missing/not visible to class loader | Audit each line's fully qualified name and runtime dependencies |
| `ServiceConfigurationError` during iteration | Provider does not implement service, lacks public no-arg constructor, or constructor fails | Fix class/constructor declaration; inspect error cause |
| Some providers disappear after merging JARs | Files named `META-INF/services/<service>` overwrite each other instead of merging | Configure packaging tool to preserve/merge service descriptor contents |
| Different provider counts across environments | Different runtime classpaths, resources, or class loaders | Check artifacts, dependencies, and respective context class loaders |

**Distinguish two cases:** "no provider found" leads to an empty iteration; "configuration found, but configuration/provider is invalid" typically leads to `ServiceConfigurationError` during discovery or instantiation. Do not catch configuration errors and silently pretend no provider exists when that service is mandatory.

To see how many descriptors the class loader finds for a service, you can run this diagnostic snippet inside a method when debugging (with `java.util.*` imported):

~~~java
ClassLoader cl = Thread.currentThread().getContextClassLoader();
String resourceName = "META-INF/services/" + Greeter.class.getName();
Enumeration<java.net.URL> locations = cl.getResources(resourceName);
while (locations.hasMoreElements()) {
    System.out.println(locations.nextElement());
}
~~~

This is only a **diagnostic snippet** (which can throw `IOException`), not a standalone program. It helps identify config files on the classpath, though you still must verify that the corresponding provider classes can be loaded.

## 7. Boundary with the modern Java module system (JPMS)

This lesson focuses on **registering providers with META-INF/services when running on the classpath**. Java 9 and later also support providing services via **named modules**, and the two should not be confused:

| Deployment environment | How providers are declared |
| --- | --- |
| Non-named-module classes/JARs running on `-cp` | `META-INF/services/<service-name>` file |
| Explicit named module on the module path | `provides ... with ...` directive in `module-info.java`; consumer module declares `uses ...` |
| JAR without `module-info.class` used as an automatic module on the module path | Providers can be derived from `META-INF/services` under automatic module rules |

Illustrative `module-info.java` syntax for a **provider module** (not used in the classpath demo above):

~~~java
module demo.provider {
    requires demo.api;
    provides demo.spi.Greeter
        with demo.impl.EnglishGreeter, demo.impl.VietnameseGreeter;
}
~~~

If the consumer application is a named module, it must declare `uses demo.spi.Greeter;` in its module descriptor. Providers in a named module are declared with `provides`; do not expect a `META-INF/services` descriptor alone to substitute for named-module declaration rules. Conversely, a modular JAR running **on the classpath** is still treated as a classpath JAR.

**Practical choice:** if the application and plugins are deployed via the classpath, `META-INF/services` remains a standard, valid mechanism; if the entire system uses named modules, use the corresponding `uses`/`provides` semantics.

## 8. Principles for applying this in projects

- Design a **small, stable service interface with enough information to select providers**; separate shared behavior from implementations.
- Put `META-INF/services` into **resources** so the build tool packages it like normal resources; verify its location in the final JAR.
- Providers should have a public no-argument constructor and avoid heavy/unnecessary work at instantiation time. Avoid depending on ordering across different configuration files.
- If multiple libraries contribute providers for the same service, configure "fat/shaded JAR" steps to **merge** descriptors; do not let the last provider overwrite earlier entries.
- When implementing dynamically loaded plugins, account for **class loaders, lifecycle, caching, and concurrency**; configuration files only handle registration, not hot reload.
- Handle missing providers explicitly and distinguish them from **broken providers**. Provider selection should rely on capabilities published through the contract.

## 9. Self-check

**Question 1:** If the interface is `com.app.spi.ExportService` and the implementation is `com.app.csv.CsvExporter`, what is the classpath registration file name?

**Answer:** `META-INF/services/com.app.spi.ExportService`; the file contains a single line `com.app.csv.CsvExporter`.

**Question 2:** If `CsvExporter.class` is already in the JAR without a registration file, will `ServiceLoader.load(ExportService.class)` automatically discover the class by the name "CsvExporter"?

**Answer:** No. In classpath deployments, there must be a valid descriptor visible to the class loader (or another corresponding service registration mechanism).

**Question 3:** In the demo example, if you delete the line `demo.impl.VietnameseGreeter` from the resource and rebuild from scratch, what output remains?

**Answer:**

~~~text
en -> Hello, An!
providers=1
~~~

**Question 4:** Why can `jar --list` show the resource file yet `ServiceConfigurationError` still occur during iteration?

**Answer:** The resource is just a list of names; it does not prove that the implementation classes can be loaded, have compatible types, and have a public no-argument constructor. You must verify both runtime dependencies/class loader and the provider class itself.

**Question 5:** Should "first implementation found" be used as a critical plugin selection rule in a multi-JAR system?

**Answer:** No. Resource ordering across JARs depends on the class loader; select using service metadata/capabilities or an explicit priority configuration.

## 10. Official references

- [Java SE 26 — ServiceLoader: Deploying service providers on the class path](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/ServiceLoader.html)
- [Java SE 26 — JAR File Specification: META-INF/services](https://docs.oracle.com/en/java/javase/26/docs/specs/jar/jar.html)
- [Java SE 27 — Java Platform specification index](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html)

The run and packaging examples use current JDK 17+ tools. The classpath `META-INF/services` mechanism still applies on modern Java without relying on deprecated Java utilities or deployment paths.
