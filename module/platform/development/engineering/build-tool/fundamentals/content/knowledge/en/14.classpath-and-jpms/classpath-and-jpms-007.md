# The Module Path and the Role of module-info.java in JPMS

Starting in Java 9, the Java Platform Module System (JPMS) added a module model featuring named modules, declared dependencies, and control over which packages are exposed. When running an application under JPMS, the JVM can locate modules on the **module path**, read module descriptors, and construct a module graph with explicit read relationships.

Two components must be understood together:

- **Module path**: where Java locates the modules required for compilation or runtime.
- **`module-info.java`**: the file describing a module's identity, the modules it requires, the packages it exposes, the packages it opens for reflection, and the services it uses or provides.

The module path is not merely another way of writing the classpath. The classpath collects classes and resources under the traditional mechanism; the module path allows the JVM to recognize module boundaries and enforce rules for reading, exporting packages, and access. A project can use the module path, the classpath, or combine both during migration.

## 1. What problem does JPMS solve?

Before JPMS, Java applications typically placed JARs and class directories on the classpath. The classpath lacked formal dependency descriptions between libraries. The JVM searched for classes across classpath locations and classloaders; packages could collide across multiple JARs, and knowing which libraries were needed often had to be inferred from build scripts or runtime configuration.

JPMS introduces a module model with three primary capabilities:

1. **Explicit dependencies**: modules declare other modules they need to read using `requires`.
2. **Encapsulation**: modules expose only packages declared via `exports`; other packages remain internal.
3. **Service binding**: modules declare services they consume and providers they supply using `uses` and `provides`.

A module has a name and a descriptor. The JVM uses the descriptor together with the module path to resolve the module graph before running the application.

~~~text
Module path
    |
    v
Module finder
Locate modules and read descriptors
    |
    v
Module resolution
Select root modules and dependency closure
    |
    v
Module graph
requires / readability
    |
    v
Access checks
exports / opens
    |
    v
Application execution
~~~

JPMS does not completely replace a dependency manager like Gradle. Gradle remains responsible for downloading dependencies, selecting versions, building classpaths/module paths for tasks, and packaging artifacts. JPMS adds a module model at the Java platform level.

## 2. What is the module path?

The **module path** is the search path that the Java compiler and JVM use to locate modules. The module path can contain:

- Modular JARs containing `module-info.class`.
- Exploded modules: directories containing a module's contents with its descriptor at the root.
- Automatic modules: JARs without an explicit descriptor placed on the module path and treated by Java as automatic modules.
- Other module locations supported by the Java environment's module finder.

When compiling, the module path is usually passed via `--module-path` or its short form `-p`. When running the application, the JVM also accepts a module path to find required modules.

Example:

~~~shell
javac --module-path mods -d out ...
java --module-path mods -m com.example.app/com.example.app.Main
~~~

In this example, `mods` is the location containing module dependencies. The `-m` flag instructs Java to run module `com.example.app` with main class `com.example.app.Main`.

### The module path is not a mandatory special directory

The name `mods` is just an example. A module path is one or more path entries supplied by the caller. You can place module JARs in `lib`, `modules`, `build/modules`, or another directory.

On Windows, the separator between multiple path entries is usually a semicolon (`;`); on Linux/macOS, it is usually a colon (`:`). Let the build tool or scripts construct paths appropriate for the operating system.

A module path can hold many modules. When running a module, Java locates the module with the matching name, reads its descriptor, and continues resolving the modules that the descriptor requires.

### Module path and where JARs are stored are not the same concept

A JAR can sit in the Gradle dependency cache, a repository's `libs/` directory, or a deployment directory. It only participates on the module path when a task or Java command places that file on the module path and Java recognizes it as a module.

Similarly, having a JAR file on the module path does not mean every class inside that JAR is loaded immediately when the application starts. Module resolution determines the required modules; classloaders load classes on demand during execution.

## 3. How do the classpath and module path differ?

The two mechanisms can coexist, yet they follow different rules.

| Aspect | Classpath | Module path |
|---|---|---|
| Unit located | Classes, resources, and packages from directories/JARs | Named modules or automatic modules |
| Dependency description | No mandatory JPMS descriptor | Module descriptor declares `requires` |
| Package boundaries | No explicit module boundaries | Packages belong to a module |
| Exposing packages | Follows traditional class access rules | Module must `exports` packages to consumers |
| Reflection | No corresponding module boundary | `opens` controls deep reflection |
| Dependency graph | Usually determined by build tool and runtime classpath | JVM resolves module graph from descriptors and root modules |
| Encapsulation | Internal packages are not protected by JPMS | Unexported packages stay hidden from other modules |

### The classpath creates the unnamed module

Classes on the classpath are treated as belonging to the **unnamed module** of the corresponding classloader. The unnamed module has no `module-info.java` and declares no JPMS dependencies.

This model allows legacy applications and libraries to keep running on modern Java. However, the unnamed module does not provide package encapsulation like a named module.

A traditional application can run as follows:

~~~shell
java -cp "lib/*;app-classes" com.example.app.Main
~~~

This is an example for Windows; on Linux/macOS, the classpath separator is usually `:`. Classes are searched via the classpath and belong to the unnamed module.

### Named modules must declare readability

A named module generally reads only modules connected to it in the module graph under JPMS rules, such as via `requires`. A module does not automatically read every module on the module path simply because the JARs reside in the same directory.

This keeps dependencies explicit and restricts access. It also explains why a class can exist inside a JAR yet code in a named module is still not allowed to use that package: the module may not read the module containing the class, or the package may not be exported.

### Classpath and module path can be used simultaneously

During migration, an application may have named modules on the module path and legacy libraries on the classpath. However, a named module does not automatically read the unnamed module. If a named module needs to access the classpath, options such as `--add-reads com.example.app=ALL-UNNAMED` may be needed while planning to migrate that library into an appropriate module.

Do not use permission-widening flags as a long-term fix for every dependency. They are useful during migration or intentional integration; over the long term, define clear module descriptors and module paths for the application.

## 4. What is module-info.java?

`module-info.java` is the source file declaring a module descriptor. It sits at the root of the module's source root, outside any Java packages.

Example layout:

~~~text
src/
  main/
    java/
      module-info.java
      com/
        example/
          app/
            Main.java
          app/
            api/
              GreetingService.java
~~~

In a module source set, `module-info.java` is not inside `com/example/...`. When compiled, the Java compiler generates `module-info.class` at the root of the module output. When packaged into a modular JAR, the descriptor sits at the root of the JAR.

Example descriptor contents:

~~~java
module com.example.app {
    requires java.net.http;
    requires com.example.shared;

    exports com.example.app.api;
}
~~~

This declares:

- The module name is `com.example.app`.
- The module needs to read `java.net.http`.
- The module needs to read `com.example.shared`.
- Package `com.example.app.api` is exposed to other modules.

Module names usually follow hierarchical reverse-domain naming, such as `com.example.orders`. A module name is a JPMS identifier; it does not have to match the Gradle project name, Maven artifact ID, or JAR filename.

### module-info.java does not contain business code

The module descriptor describes only the structure of a module and its relationships. It is not a place to write Java classes, algorithms, or request handlers.

Business code remains in classes and interfaces inside the module's packages. `module-info.java` declares which packages are exposed and which modules this module needs to compile and run.

### A module has one primary descriptor

A named module has one descriptor used to establish its name and module directives. In a standard source project, the file is `module-info.java`. When compiled, the descriptor becomes `module-info.class`.

JARs without `module-info.class` can still be used on the classpath or treated as automatic modules when placed on the module path. A library lacking a descriptor does not mean Java cannot use it; how Java handles it depends on JAR placement and metadata.

## 5. Directives in module-info.java

A module descriptor supports directives to describe dependencies, package access, and services.

| Directive | Purpose |
|---|---|
| `requires` | Declares a module dependency and readability to that module |
| `requires transitive` | Allows consumers of the current module to read this dependency as well |
| `requires static` | Dependency required at compile time that may be absent at runtime |
| `exports` | Exposes a package to other modules |
| `exports ... to` | Exposes a package only to specified modules |
| `opens` | Allows deep reflection into a package |
| `opens ... to` | Opens a package only to specified modules |
| `open module` | Opens all packages of the module for deep reflection |
| `uses` | Declares that the module uses a service |
| `provides ... with` | Declares a provider for a service |

### requires: declaring a module dependency

Example:

~~~java
module com.example.app {
    requires java.net.http;
    requires com.example.shared;
}
~~~

Module `com.example.app` needs to read the two declared modules. If a required module cannot be found or resolved, compilation or execution can fail with a module resolution error.

`java.base` is implicitly required by every module, so you usually do not need to write `requires java.base;`.

`requires` defines relationships between modules in JPMS. It does not automatically download dependencies from Maven Central or other repositories. Locating and downloading artifacts remains the job of build tools or distribution mechanisms.

### requires transitive: passing readability to consumers

Use `requires transitive` when a module exposes a public API that depends on types from another module and wants consumers to read that dependency through the current module.

~~~java
module com.example.library {
    requires transitive com.example.publicmodel;
    exports com.example.library.api;
}
~~~

Suppose the public API of `com.example.library` uses types from `com.example.publicmodel`. Consumers requiring `com.example.library` can read `com.example.publicmodel` via the transitive relationship.

This is a JPMS readability mechanism. It plays a role analogous to the concept of an exposed API dependency in build tools, though `requires transitive` and Gradle's `api` should not be viewed as interchangeable declarations. Gradle configurations and JPMS descriptors operate at two different layers; a project needs proper configuration for both dependency resolution and the module graph.

### requires static: compile-time dependency optional at runtime

`requires static` declares a dependency needed to compile the module that may be absent from the runtime configuration:

~~~java
module com.example.app {
    requires static com.example.annotations;
}
~~~

This directive is useful for certain annotations or tools needed only at compile time. If runtime code actually needs a class from that module, its absence at runtime can still cause an error when the class is used.

`requires static` does not automatically place a JAR onto the module path; the build must still supply the dependency at compile time and decide whether to include it at runtime.

## 6. exports: exposing packages to other modules

JPMS enforces encapsulation at the package level. A package belonging to a named module can only be accessed normally by another module if that package is exported.

Example:

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
}
~~~

The module exposes package `com.example.catalog.api`. Public classes in that package can be used by modules that read this module according to Java access control rules.

Other packages such as `com.example.catalog.internal` are not automatically exposed merely because they reside in the same JAR.

### exports does not automatically export subpackages

If you declare:

~~~java
exports com.example.catalog.api;
~~~

only package `com.example.catalog.api` is exported. Package `com.example.catalog.api.internal` is a distinct package and is not automatically exported.

When designing APIs, expose only the packages consumers genuinely need. Keeping implementation/internal packages unexported reduces external coupling and allows internal refactoring with less impact on consumers.

### Qualified exports

You can expose a package to only specific modules:

~~~java
module com.example.catalog {
    exports com.example.catalog.spi to com.example.plugin.one, com.example.plugin.two;
}
~~~

This is a **qualified export**. Only the listed modules can access the package via the module descriptor's export mechanism.

This is useful when an internal API is meant for specific integration modules. However, listing consumers increases coupling between modules; use it only when there is a clear architectural reason.

## 7. opens: allowing deep reflection

`exports` and `opens` address two different needs.

- `exports` permits access to public types and members of a package under standard Java rules.
- `opens` allows frameworks or other code to use deeper reflection, including accessing non-public members as permitted by JPMS.

Certain serialization, dependency injection, or ORM frameworks require reflection to read/write fields or invoke non-public constructors. In a named module, the package may need to be opened to the corresponding framework module.

Example:

~~~java
module com.example.orders {
    requires com.fasterxml.jackson.databind;

    exports com.example.orders.api;
    opens com.example.orders.model to com.fasterxml.jackson.databind;
}
~~~

The API package is exported for other modules to call. The model package is opened to Jackson so the framework can perform necessary reflection.

### Qualified opens

The `opens ... to` directive restricts reflection permissions to specific modules:

~~~java
opens com.example.orders.model to com.example.orm;
~~~

This narrows the scope of opening compared to opening the entire module.

### open module

You can open all packages of a module for deep reflection:

~~~java
open module com.example.legacy.integration {
    requires com.example.framework;
}
~~~

With `open module`, all packages are opened for reflection. You do not need individual `opens` directives inside an open module; if only a few packages need reflection, individual `opens` directives limit permissions better.

`open module` does not mean every package is exported as a public API. Reflection access and compile-time package visibility are two separate concepts.

## 8. uses and provides: connecting ServiceLoader

JPMS supports the service provider mechanism so a module can use an interface/service without depending directly on concrete implementations.

For example, an application module using a service:

~~~java
module com.example.checkout {
    requires com.example.payment.api;
    uses com.example.payment.api.PaymentProvider;
}
~~~

A provider module implementing the service:

~~~java
module com.example.payment.card {
    requires com.example.payment.api;

    provides com.example.payment.api.PaymentProvider
        with com.example.payment.card.CardPaymentProvider;
}
~~~

The application can discover providers via `ServiceLoader`:

~~~java
ServiceLoader<PaymentProvider> providers =
    ServiceLoader.load(PaymentProvider.class);

for (PaymentProvider provider : providers) {
    provider.process();
}
~~~

The interface, method, and class names here are illustrative examples. In real projects, service APIs and provider implementations must reside in appropriate packages and modules.

The `uses` directive declares the service the module consumes. The `provides` directive declares the implementation supplied. This mechanism lets an application depend on abstractions and lets providers be added or swapped via the module path without modifying caller code.

## 9. Module resolution and the module graph

When launching a named module, Java must identify the root modules and then resolve dependencies declared via `requires`.

Example:

~~~text
Root module: com.example.app
        |
        +--> requires com.example.orders
        |         |
        |         +--> requires com.example.shared
        |
        +--> requires java.net.http
~~~

The module graph can contain:

- Root modules specified to run or added via corresponding module flags.
- Required modules pulled in along the chain of `requires`.
- Platform JDK modules found in the runtime image/module system.
- Provider modules needed for service binding per configuration and launch setup.

If a required module is missing, module resolution fails before the application runs normally. If two modules share the same name or the configuration has invalid package conflicts, resolution can also fail.

### The module path can contain more modules than the resolved graph

A module path directory may contain more JARs than the modules ultimately included in the graph. Java resolves modules based on requirements and root modules; the physical presence of a JAR on the module path does not mean that module is always resolved or its classes loaded.

Similarly, resolving a module graph does not mean every class in every module is initialized or executed. Resolution and class loading are two separate phases.

### Selecting the root module

When running a main module:

~~~shell
java --module-path mods -m com.example.app/com.example.app.Main
~~~

`com.example.app` is the module requested to run. The JVM resolves the modules it needs through its descriptor.

You can add root modules with `--add-modules` when a module is not pulled in through ordinary dependencies, such as a service provider module or an optional module requested by configuration.

## 10. Modular JARs and automatic modules

### Modular JARs

A modular JAR contains `module-info.class` at the root of the JAR. This descriptor defines the module name and its directives.

You can inspect the descriptor using the `jar` tool:

~~~shell
jar --describe-module --file build/libs/catalog.jar
~~~

This command prints the module description Java reads from the JAR. If the JAR is a modular JAR, the descriptor info is used to determine the module name, `requires`, `exports`, and related directives.

### Automatic modules

Many older libraries do not yet contain `module-info.class`. When placing such a JAR on the module path, Java can treat it as an **automatic module**.

The automatic module name is determined preferentially from the `Automatic-Module-Name` manifest attribute if present; otherwise, Java derives the name from the JAR filename according to module naming rules.

Automatic modules help older libraries join the module path during migration. However, they do not provide strict encapsulation like explicit named modules:

- Packages of an automatic module are exported under automatic module rules.
- Automatic modules can broadly read other modules.
- Module names derived from filenames can be unstable if the file is renamed.
- APIs and dependencies are not explicitly described by an author-supplied descriptor.

When building a new library or when you control library releases, consider providing an explicit module descriptor. For third-party libraries, check `Automatic-Module-Name` and actual module info before writing `requires`.

### Automatic module names vs. artifact names

Do not guess module names from Maven/Gradle coordinates. Artifact IDs, JAR filenames, and module names are distinct identifiers. Use `jar --describe-module` or library metadata to verify the exact module name.

## 11. Example of a two-module application

Suppose an application has two modules:

- `com.example.shared`: holds shared data types and APIs.
- `com.example.app`: holds the main class and uses shared.

Source layout:

~~~text
src/
  com.example.shared/
    module-info.java
    com/example/shared/Message.java
  com.example.app/
    module-info.java
    com/example/app/Main.java
~~~

Shared module:

~~~java
module com.example.shared {
    exports com.example.shared;
}
~~~

Class in shared:

~~~java
package com.example.shared;

public class Message {
    public String text() {
        return "Hello from a module";
    }
}
~~~

App module:

~~~java
module com.example.app {
    requires com.example.shared;
}
~~~

Main class:

~~~java
package com.example.app;

import com.example.shared.Message;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Message().text());
    }
}
~~~

Here, `com.example.app` declares `requires com.example.shared`, and the shared module exports the package containing `Message`. These two conditions allow app to read shared and access public classes in the exported package.

If `requires` is omitted, app lacks the appropriate readability edge. If `exports` is omitted, app can read shared but cannot access the unexported package.

## 12. Compiling and running with javac/java

With the multi-module layout above, you can compile from the source root directory:

~~~shell
javac --module-source-path src -d out -m com.example.shared,com.example.app
~~~

Where:

- `--module-source-path src` specifies the directory tree containing module sources.
- `-d out` specifies the output directory.
- `-m` selects the modules to compile.

After compilation, the output directory may look like:

~~~text
out/
  com.example.shared/
    module-info.class
    com/example/shared/Message.class
  com.example.app/
    module-info.class
    com/example/app/Main.class
~~~

Running the application:

~~~shell
java --module-path out -m com.example.app/com.example.app.Main
~~~

The JVM locates `com.example.app` in `out`, reads its descriptor, resolves `com.example.shared`, and runs the main class.

### When external module dependencies exist

Suppose the application needs a modular JAR library located in `mods`. You can compile with that module path:

~~~shell
javac --module-path mods --module-source-path src -d out -m com.example.app
~~~

When running, the module path must contain both the internal module output and external dependencies:

~~~shell
java --module-path "out;mods" -m com.example.app/com.example.app.Main
~~~

The path line uses `;` to illustrate Windows. On Linux/macOS, path entries are typically separated by `:`.

If compilation or execution fails to find a module, verify the actual module name, JAR location, descriptor, module path, and modules required by the descriptor.

## 13. Creating and inspecting modular JARs

After compiling, you can package a module's contents into a JAR. For example, if the module output is `out/com.example.shared`:

~~~shell
jar --create --file mods/com.example.shared.jar -C out/com.example.shared .
~~~

This command packages the module output contents. Because `module-info.class` resides at the root of the output directory, it will reside at the root of the JAR.

Inspect:

~~~shell
jar --describe-module --file mods/com.example.shared.jar
jar --list --file mods/com.example.shared.jar
~~~

The first command displays the module descriptor; the second lists the archive contents.

A JAR only becomes an explicit modular JAR when it contains a valid descriptor. Naming a file like a module or creating a module-named directory cannot replace `module-info.class`.

## 14. Integrating the module path with Gradle

Gradle manages dependencies and configures tasks. When using the Java plugin with source code containing `module-info.java`, Gradle can infer the module path for appropriate Java tasks based on project structure and dependencies.

Configuration example:

~~~groovy
plugins {
    id 'java'
}

java {
    modularity.inferModulePath = true
}
~~~

`modularity.inferModulePath` controls whether Gradle infers the module path for Java tasks. When enabled, Gradle can classify eligible dependencies to place on the module path rather than constructing only a traditional classpath. Exact behavior also depends on the Gradle version, JDK, source set structure, and resolved dependencies.

Do not assume every dependency is automatically placed on the module path simply because the project contains `module-info.java`. Check the Gradle version, modularity configuration, and actual compiler arguments.

### What Gradle and JPMS are each responsible for

| Component | Responsibility |
|---|---|
| Gradle dependency configuration | Declaring dependencies, versions, and compile/runtime/test scopes |
| Gradle dependency resolution | Selecting components, versions, and variants; downloading artifacts |
| Gradle Java tasks | Setting compiler/runtime arguments and classpath/module path |
| `module-info.java` | Declaring module name, `requires`, `exports`, `opens`, and service directives |
| Java module resolution | Locating modules, resolving `requires`, and building the module graph |
| JVM classloader | Loading classes/resources when code or frameworks need them |

Gradle may download a JAR successfully yet JPMS still reports an error if the module name is wrong, the module descriptor lacks `requires`, a package is unexported, or the module path is misconfigured.

Conversely, a descriptor may be written properly yet Gradle fails to resolve a dependency due to a wrong repository, version, or configuration. When debugging, determine whether the error belongs to Gradle dependency resolution or Java module resolution.

### Checking a dependency's module name

With an existing JAR:

~~~shell
jar --describe-module --file path/to/library.jar
~~~

Use the output to determine the exact module name for `requires`. Do not use dependency coordinates or filenames as module names without checking.

### Multi-module Gradle projects

A multi-project Gradle build is not automatically a multi-module JPMS application. These two concepts are distinct:

- A Gradle project/subproject is a build configuration unit.
- A JPMS module is a Java module unit described by a module descriptor.

A Gradle subproject can produce a modular JAR, or it can produce only a traditional JAR. A Gradle project can also contain multiple source sets or artifacts depending on configuration. To use JPMS, configure Java sources/module descriptors and tasks appropriately; simply having `include 'app', 'shared'` in settings does not create `requires` relationships.

## 15. Common JPMS errors

| Symptom | Common cause | Inspection direction |
|---|---|---|
| `module not found` | Module missing from module path or wrong module name | Check path, JARs, and `jar --describe-module` |
| `module does not read` / package not visible | Missing `requires` or readability edge | Check descriptor and module graph |
| Package not exported | Target module does not export the needed package | Add appropriate `exports` if it is part of the API |
| Reflection denied | Package not opened to the framework | Use `opens` with an appropriate scope |
| `FindException` or module resolution failure | Duplicate module names, missing dependency, or invalid module path config | Check module path and descriptors |
| Split package | Multiple named modules contain the same package in one module configuration | Separate packages or reorganize modules |
| Automatic module name not found | Guessed module name from artifact ID/filename | Inspect descriptor/manifest with `jar` |
| Compiles cleanly yet runtime lacks module | Compile module path and runtime module path differ | Compare compile/run configurations |
| Test fails with reflective access error | Test framework needs package opened for reflection | Check test runtime/module config and open packages narrowly |

### Split packages

A package must not be shared across multiple named modules within the same module configuration. If two modular JARs both contain package `com.example.shared`, module resolution can fail due to a split package.

The traditional classpath often permits the same package to appear across multiple JARs, though that can cause class shadowing and classpath-order sensitivity. When migrating to JPMS, organize packages cleanly so each package belongs to one appropriate module.

### Unexported package errors and reflection errors are two different things

If code in another module wants to call public classes in a package, the package's owning module needs `exports`. If a framework needs to access private fields or constructors via deep reflection, the package may need `opens`.

Do not add `open module` for every access error. Opening all packages weakens encapsulation. Identify which framework module needs access and open only the required packages.

## 16. Escape-hatch options when migrating legacy applications

Java provides several command-line flags to adjust the module graph or access permissions. They are helpful during migration and integration.

| Option | Effect |
|---|---|
| `--add-modules` | Adds modules to the set of root modules to resolve |
| `--add-reads` | Adds a readability relationship |
| `--add-exports` | Exports a package to specified modules as exported API |
| `--add-opens` | Opens a package for deep reflection |
| `--patch-module` | Supplements or patches contents into an existing module |

Example:

~~~shell
java --add-opens com.example.app/com.example.app.model=ALL-UNNAMED ...
~~~

This option opens package `com.example.app.model` of module `com.example.app` to code in the unnamed module for reflection. It is commonly used when a legacy framework running on the classpath needs reflective access into a named module.

These options alter permissions or the module graph at runtime. They do not replace proper module descriptors and should not be added indiscriminately. Whenever possible, fix module descriptors or dependency configuration to declare needed relationships explicitly.

## 17. Designing module-info.java intentionally

A well-designed descriptor exposes minimal APIs and declares accurate dependencies.

Example:

~~~java
module com.example.orders {
    requires java.net.http;
    requires transitive com.example.money.api;

    exports com.example.orders.api;
    opens com.example.orders.persistence to com.example.orm;

    uses com.example.orders.spi.PaymentProvider;
}
~~~

You can read the descriptor piece by piece:

- `requires java.net.http`: module uses the JDK HTTP client API.
- `requires transitive com.example.money.api`: module's public API depends on types from the money API and wants consumers to read that module.
- `exports com.example.orders.api`: exposes the API package.
- `opens ... to com.example.orm`: grants the ORM reflective access into the persistence package.
- `uses ...`: module looks up providers for the `PaymentProvider` service.

If the module itself supplies a provider, add a corresponding `provides ... with ...` directive.

### Organizational principles

- Each module should have a clearly explainable responsibility.
- Export only packages that consumers genuinely need.
- Keep implementation packages unexported.
- Use `requires transitive` when a dependency is genuinely part of the compile API that consumers must read.
- Use `opens` for targeted reflection; avoid opening the entire module if only one package needs it.
- Use service abstractions to reduce direct coupling to provider implementations.
- Verify external dependency module names instead of guessing.
- Distinguish the Gradle dependency graph from the JPMS module graph.

## 18. Workflow for verifying the module path and descriptors

When a project uses JPMS or is migrating from the classpath, follow these steps:

1. **Identify source modules**: locate `module-info.java` in source roots and read the module name.
2. **Identify dependencies**: list `requires` directives and service directives.
3. **Check JAR module names**: use `jar --describe-module` to verify actual module names.
4. **Inspect compile module path**: see which module path the compiler/task receives and which dependencies are placed on it.
5. **Inspect runtime module path**: compare runtime configuration with compile configuration; do not assume they are identical.
6. **Verify the module graph**: ensure required modules are located and read properly.
7. **Check exports/opens**: verify accessed packages are exported or opened to the right modules.
8. **Verify artifacts**: confirm modular JARs contain `module-info.class` at the root and have the intended descriptors.
9. **Check class loading**: if the module graph is valid yet errors persist, inspect classloaders, classpath/module path, and when classes load.

Useful commands:

~~~shell
java --list-modules
jar --describe-module --file path/to/library.jar
javac --module-path mods --module-source-path src -d out -m com.example.app
java --module-path mods -m com.example.app/com.example.app.Main
~~~

`java --list-modules` lists modules present in the current runtime image/JDK. It does not list modules from every project or every JAR on the machine.

## 19. Common misconceptions

| Easily confused | Accurate understanding |
|---|---|
| Module path is just another name for classpath | Module path searches modules with descriptor/automatic-module semantics and participates in module resolution |
| Every JAR on the module path is an explicit named module | JARs without a descriptor may be treated as automatic modules |
| `module-info.java` is where Java code is written | It is a descriptor declaring module structure and access permissions |
| `requires` downloads dependencies from repositories | `requires` describes module readability; Gradle/repositories supply artifacts |
| `exports` and `opens` are the same | `exports` exposes APIs; `opens` grants deep reflection access |
| Exporting a package also exports subpackages | Each package must be exported individually if needed |
| A Gradle subproject is automatically a JPMS module | Gradle projects and JPMS modules are two separate concepts |
| Having a JAR on the module path means all classes are loaded | Module resolution and class loading are two separate stages |
| Module name always equals artifact ID | Module names are declared in descriptors or derived under automatic module rules |
| `requires transitive` is identical to Gradle `api` | They operate at different layers: JPMS readability vs. Gradle dependency variants |
| `open module` is the fix for every reflection error | Open only the specific packages for the specific modules needing reflection |
| Having `module-info.java` guarantees the build uses the module path | Compiler/runtime tasks must be configured and supplied with an appropriate module path |

## 20. Quick reference table

| Want to know... | Check... |
|---|---|
| What is the module named? | The `module ...` line in `module-info.java` or `jar --describe-module` |
| Which modules does it need? | `requires` directives |
| Which packages can consumers call? | `exports` directives |
| Which packages can frameworks reflect into? | `opens` directives or `open module` |
| Which services does the module consume? | `uses` |
| Which services does the module supply? | `provides ... with ...` |
| Is the JAR a modular JAR? | Presence of `module-info.class` at the root of the JAR |
| What is a legacy JAR's automatic module name? | Manifest `Automatic-Module-Name` or `jar --describe-module` |
| Where do compiler/JVM find modules? | `--module-path` or Gradle task configuration |
| Which modules are resolved? | Root modules and the closure of `requires` |
| Why is a package inaccessible? | Readability, `exports`, `opens`, and classloader |

The module path provides modules for Java to locate and resolve; `module-info.java` describes how a module participates in that system. Separating these two aspects lets you tell whether an error stems from Gradle not supplying the right artifact, Java failing to find a module, a missing read edge in the module graph, an unexported/unopened package, or a runtime classloader failing to load a class.
