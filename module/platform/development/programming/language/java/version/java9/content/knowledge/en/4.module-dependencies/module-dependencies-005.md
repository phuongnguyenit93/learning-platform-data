# Root Modules and the Graph Resolution Process

## Objectives

JPMS does not automatically load every module just because it appears on the module path. When launching a named-module application, the module system starts from a set of **root modules**, follows `requires` directives to determine which modules are needed, and then validates and constructs a runnable module configuration.

That process is called **module resolution**. The result is a configuration consisting of the selected modules together with the required dependency relationships. This configuration forms the basis for the JVM to establish readability and load classes in a module layer.

After this lesson, you will be able to:

- Explain root modules and how the launcher selects roots.
- Distinguish modules located on the module path from modules that are actually resolved.
- Describe how the module system follows `requires` to build the dependency closure.
- Understand the roles of `--module`, `--add-modules`, `--limit-modules`, and `--module-path`.
- Distinguish the set of resolved modules from readability between modules.
- Use JDK tools to observe and diagnose module resolution.

The examples use current JPMS syntax and are compatible with JDK 17 and later.

## 1. What Is a Root Module?

A **root module** is a module chosen as a starting point when the module system resolves a configuration. A root can be the application module specified at launch or a module explicitly added via a launcher option.

For example, the command:

~~~bash
java --module-path mods --module com.example.app/com.example.app.Main
~~~

specifies:

- `--module-path mods`: where to find application modules.
- `--module com.example.app/com.example.app.Main`: runs class Main belonging to module `com.example.app`.
- `com.example.app` is the application's root module for this launch.

Being a root does not mean the module does not depend on other modules. A root is simply the starting point for the module system to trace dependencies.

If `com.example.app` declares:

~~~java
module com.example.app {
    requires com.example.model;
}
~~~

then `com.example.app` is the root, while `com.example.model` is brought into the configuration due to the `requires` relationship.

Initial graph:

~~~text
Root: com.example.app

com.example.app ──requires──> com.example.model
        │                              │
        └──────── implicit requires ───┤
                                       ▼
                                   java.base
~~~

Every named module, except `java.base`, has an implicit dependency on `java.base`. Therefore, `java.base` always appears in the configuration of a typical modular application.

## 2. Module Path and the Set of Observable Modules

Before tracing dependencies, the module system needs to determine which modules can be found.

Common module sources:

- **System modules**: modules belonging to the current runtime image/JDK, such as `java.base`, `java.logging`, `java.sql`.
- **Application modules**: modular JARs or compiled module directories placed on `--module-path`.
- **Upgrade module path**: a mechanism to replace certain system modules in specialized deployment scenarios; ordinary applications typically only need the module path.

A module sitting on the module path is merely a module that can be found. It is not necessarily included in the running configuration.

For example, the `mods` directory has three modules:

~~~text
mods/
├── com.example.app/
├── com.example.model/
└── com.example.audit/
~~~

If app only declares `requires com.example.model`, the audit module is not automatically resolved just because it sits next to the other two modules.

This ensures the application brings into the configuration only the modules relevant to the root set and their dependencies.

### The Module Descriptor Is the Source of Dependency Declarations

The module descriptor resides in `module-info.class`, compiled from `module-info.java`. It declares the module name and directives such as:

~~~java
module com.example.app {
    requires com.example.model;
    requires java.logging;
}
~~~

The module system uses the descriptor to locate dependencies by **module name**. Package names, class names, or JAR file names do not substitute for the module name in a `requires` directive.

## 3. The Graph Resolution Process

Module resolution can be understood through the following steps.

### Step 1: Determine the Set of Observable Modules

The module system locates modules in the configured sources, such as system modules and the application module path. `ModuleFinder` is the standard API used to find module references from these sources.

Each module name must resolve to a matching module within the set of observable modules. If a mandatory dependency cannot be found, resolution fails.

### Step 2: Select the Root Set

The root set is the starting set of modules for a resolution pass. When running a named module with `--module`, the specified application module is a root. The `--add-modules` option can supplement additional roots.

Example:

~~~bash
java --module-path mods --add-modules com.example.audit --module com.example.app/com.example.app.Main
~~~

At this point the root set consists of:

~~~text
com.example.app
com.example.audit
~~~

Both modules are requested for resolution. That does not automatically create a readability relationship between them: app does not read audit unless app's descriptor declares an appropriate relationship.

### Step 3: Follow `requires` Directives

For each root, the module system reads the module descriptor and locates the required modules. The descriptors of the located dependency modules are inspected in turn to follow their dependencies.

Example:

~~~text
Root: com.example.app

com.example.app
    └── requires com.example.service
            └── requires com.example.model
                    └── implicit requires java.base
~~~

The set of modules to resolve is the closure of the root set across mandatory dependencies. The process continues until no new dependencies remain to be added.

`requires transitive` is also a dependency, and the requested module must still be resolved. The `transitive` modifier additionally affects readability: modules reading the current module also read the propagated dependency.

### Step 4: Handle Optional Dependencies and Service Binding

Dependencies declared with `requires static` must be present at compile time, yet may be absent at runtime. If an optional module is absent in the runtime environment, its absence does not automatically cause module resolution to fail. Code using the optional integration must be designed not to load or call classes of the dependency when the dependency is absent.

Services are a separate mechanism. A module consuming a service declares `uses`; a module providing an implementation declares `provides ... with ...`. These directives are not like a direct `requires` edge. The `Configuration.resolveAndBind` API can extend resolution by finding and binding modules that provide required services. The `jlink` tool has the `--bind-services` option for the purpose of building runtime images.

### Step 5: Validate the Configuration

The module system checks the selected configuration. Several situations can cause resolution to fail:

- A mandatory dependency is not found.
- Duplicate module names exist in the observable configuration.
- The dependency graph forms an invalid cycle.
- Modules read conflicting packages simultaneously under module system rules.
- The descriptor or module artifact is invalid.

When the configuration is invalid, the JVM does not proceed to launch the application as if dependencies were resolved.

### Step 6: Create the Configuration and Module Layer

The resolution result is represented by `Configuration`. When running a normal application, the launcher uses the boot configuration to construct the JVM module environment.

In applications that need plugins or independently loaded module groups, the `ModuleLayer` API can create new layers from a `Configuration`. Each layer can have parent relationships with other layers and has class loaders chosen according to how the layer is defined.

Creating custom layers is an advanced need; normal applications do not need to implement module resolution themselves because the Java launcher performs this step.

## 4. Root Set Differs from Dependency Closure

These two concepts are often confused:

- **Root set**: the modules selected directly as starting points.
- **Dependency closure**: the modules brought in due to the roots and the modules those dependencies further require.

Example:

~~~text
Root set:
{ com.example.app }

Dependency closure:
{ com.example.app, com.example.service, com.example.model, java.base }
~~~

If audit is added via `--add-modules`:

~~~text
Root set:
{ com.example.app, com.example.audit }

Dependency closure:
{ com.example.app, com.example.audit, com.example.service,
  com.example.model, java.base }
~~~

The root set contains only the directly selected modules. Dependencies appearing in the closure do not automatically become roots.

Similarly, a module present on the module path that does not belong to the root set or closure may not be included in the configuration.

## 5. Launcher Options Affecting Resolution

### `--module-path`

Specifies where to locate application modules:

~~~bash
java --module-path mods --module com.example.app/com.example.app.Main
~~~

Multiple paths can be specified, separated by the operating system's path separator. On Windows use a semicolon; on Linux and macOS use a colon.

### `--module` or `-m`

Specifies the main module and main class:

~~~bash
java --module-path mods --module com.example.app/com.example.app.Main
~~~

Module `com.example.app` becomes the application's root.

### `--add-modules`

Adds one or more modules to the root set:

~~~bash
java --module-path mods --add-modules com.example.audit --module com.example.app/com.example.app.Main
~~~

Multiple module names can be specified, separated by commas. The special token `ALL-MODULE-PATH` selects all modules found on the module path as roots:

~~~bash
java --module-path mods --add-modules ALL-MODULE-PATH --module com.example.app/com.example.app.Main
~~~

Use this token intentionally because it may pull many modules into the configuration that are unnecessary for the application.

### `--limit-modules`

Limits the set of observable modules during resolution:

~~~bash
java --limit-modules java.base,java.logging --module-path mods --module com.example.app/com.example.app.Main
~~~

If a mandatory dependency is excluded from the observable module set, resolution may fail. This option is useful when you want to restrict which system modules can be used in the runtime environment.

### `--show-module-resolution`

Displays the resolved modules and relationships:

~~~bash
java --show-module-resolution --module-path mods --module com.example.app/com.example.app.Main
~~~

Output typically includes lines such as:

~~~text
root com.example.app ...
com.example.app requires com.example.model ...
~~~

In addition to application modules, the output may include system modules and service binding relationships established by the JDK.

## 6. Hands-On Example: A Module Not Selected as a Root

The example has three modules. App depends on model; audit is independent and is not required by app.

Directory structure:

~~~text
module-demo/
└── src/
    ├── com.example.model/
    │   ├── module-info.java
    │   └── com/example/model/Customer.java
    ├── com.example.audit/
    │   ├── module-info.java
    │   └── com/example/audit/Audit.java
    └── com.example.app/
        ├── module-info.java
        └── com/example/app/Main.java
~~~

### Module model

File `src/com.example.model/module-info.java`:

~~~java
module com.example.model {
    exports com.example.model;
}
~~~

File `src/com.example.model/com/example/model/Customer.java`:

~~~java
package com.example.model;

public record Customer(String id) {
}
~~~

### Module audit

File `src/com.example.audit/module-info.java`:

~~~java
module com.example.audit {
    exports com.example.audit;
}
~~~

File `src/com.example.audit/com/example/audit/Audit.java`:

~~~java
package com.example.audit;

public final class Audit {
    public static String status() {
        return "audit-ready";
    }
}
~~~

### Module app

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.model;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.model.Customer;

public class Main {
    public static void main(String[] args) {
        System.out.println("Customer " + new Customer("C-001").id());
    }
}
~~~

### Compiling All Three Modules

Run from the `module-demo` directory:

~~~bash
javac -d out --module-source-path src -m com.example.model,com.example.audit,com.example.app
~~~

The compile command builds three modules into the `out` directory. Compiling audit does not mean audit will always be resolved when running app.

### Running with app as the Default Root

~~~bash
java --show-module-resolution --module-path out --module com.example.app/com.example.app.Main
~~~

The root set contains `com.example.app`. The model module is resolved because app declares `requires com.example.model`. Audit is present on the module path, yet is not in app's closure, so it is not selected.

Program stdout output:

~~~text
Customer C-001
~~~

### Adding audit to the Root Set

Run again:

~~~bash
java --show-module-resolution --module-path out --add-modules com.example.audit --module com.example.app/com.example.app.Main
~~~

Now `com.example.audit` is also resolved as an additional root. App still prints the same output:

~~~text
Customer C-001
~~~

App does not read audit merely because audit has been brought into the configuration. To use audit's public API, app still needs an appropriate readability relationship and the corresponding package must be exported.

## 7. Readability Graph and Resolved Module Set

Module resolution and readability are closely related yet answer two different questions:

- **Resolved module set**: which modules have been selected and resolved in the configuration?
- **Readability graph**: which module is permitted to read which module?

For example, `--add-modules com.example.audit` can bring audit into the resolved module set without making app read audit. Conversely, `requires transitive` propagates readability from an already-resolved dependency to modules reading the current module.

A module wishing to use public types from another module must satisfy both conditions:

1. The providing module must be present in the configuration, and the consuming module must read it.
2. The package containing the type must be exported to the consuming module.

`exports` does not select roots and does not automatically pull a module into the dependency closure. `opens` only controls reflective access at runtime and does not replace dependencies or readability.

## 8. Automatic Modules and the Classpath During Resolution

When a JAR without an explicit module descriptor is placed on the module path, it may be treated as an **automatic module**. The module name is derived according to the module system's naming rules or determined via JAR metadata.

Automatic modules are a mechanism to help transition libraries from the classpath to the module path. They have broader readability/export rules than explicit named modules and can make the graph larger. For new modules, prefer modular JARs with explicit `module-info.java` files.

JARs placed on the classpath belong to the unnamed module. The unnamed module has its own readability rules; it does not automatically become a named module. When learning or deploying JPMS, clearly determine whether the application uses the classpath or the module path to avoid misinterpreting resolution results.

## 9. Common Errors and How to Diagnose Them

### Module Not Found

Example: `java.lang.module.FindException: Module com.example.model not found`.

Check the module name in `requires`, the location of the modular JAR or exploded module, and the `--module-path` path.

### Module Is on the Module Path but Not Resolved

This is usually the expected behavior if the module does not belong to the root set or dependency closure. If that standalone module is needed in the configuration, add it with `--add-modules`.

### Missing Dependency Due to Module Limits

`--limit-modules` can make a required module no longer observable. Check the limited module set and the `requires` directives in the dependency chain.

### Dependency Graph Contains a Cycle

If module A requires B and B in turn requires A, the module system cannot resolve a valid configuration. Extract a shared abstraction into a third module or adjust dependency boundaries to eliminate the cycle.

### Duplicate Modules or Package Conflicts

Check for JARs with duplicate module names, split packages across multiple modules read simultaneously, and stale artifacts left on the module path.

### Inspection Tools

~~~bash
# Display modules and dependencies resolved at startup
java --show-module-resolution --module-path out --module com.example.app/com.example.app.Main

# Validate consistency of observable modules
java --validate-modules --module-path out

# View the descriptor of a modular JAR
jar --describe-module --file mods/com.example.app.jar

# Analyze module dependencies from bytecode
jdeps --print-module-deps app.jar
~~~

`--show-module-resolution` is most useful when you need to determine the actual roots and dependencies. `jar --describe-module` helps inspect a packaged descriptor; `jdeps` assists in analyzing bytecode dependencies to cross-check against the module design.

## 10. Design and Operational Principles

- Choose roots according to the functionality actually needed at runtime; avoid adding every module on the module path to the root set without a reason.
- Declare direct dependencies in `module-info.java`; keep the dependency graph clear and free of cycles.
- Use `requires transitive` when a dependency is part of a public API that consumers need to read.
- Use `requires static` for optional runtime dependencies and ensure code handles the module's absence.
- Distinguish resolved modules from modules to which the application has readability.
- Keep the module path consistent across build, test, and production environments.
- When using `--limit-modules`, verify the entire dependency closure before deployment.
- For plugins or dynamically loaded modules, explore `Configuration` and `ModuleLayer` instead of trying to mutate the boot layer after the JVM has started.
- Observe resolution with `--show-module-resolution` when encountering errors that only surface at runtime.

## Summary

A root module is the starting point of module resolution. The Java launcher selects the main module as a root and can add roots with `--add-modules`. The module system locates observable modules on system modules and the module path, follows `requires` dependencies to build the dependency closure, validates consistency, and creates the module configuration for the JVM. A module present on the module path is not necessarily resolved; a resolved module is not necessarily read by the app. Clearly understanding the root set, dependency closure, and readability graph gives you precise control over which modules are present and which module is permitted to use another module's API.

## Official References

- [Java SE 26 — The java Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java SE 26 API — Configuration](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/Configuration.html)
- [Java SE 26 API — ModuleFinder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleFinder.html)
- [Java SE 26 API — ModuleLayer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ModuleLayer.html)
- [Java Language Specification 26 — Chapter 7: Packages and Modules](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html)