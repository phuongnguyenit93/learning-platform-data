# Readable Dependencies and Exported Packages in the JPMS Model

JPMS (Java Platform Module System) adds a layer of organization and access control to Java applications. In the module model, simply having a library present on the module path is not enough for another module to use it. The consuming module must have permission to **read** the providing module, and the providing module must **export** the package containing the API the consumer needs to access.

These two rules are declared in the **module-info.java** file. The **requires** clause establishes readability between modules; the **exports** clause exposes a package to other modules. Understanding these two concepts clearly helps explain errors such as a module not reading another module, an unexported package, or a library existing in the dependency graph while source code still cannot import a class.

## 1. JPMS and module boundaries

Before JPMS, Java typically organized source code using packages and the classpath. Packages group classes into namespaces, yet a package alone does not create a module boundary carrying dependency metadata and access controls.

JPMS introduces the **named module**. A module has:

- A unique module name in the module graph.
- Packages and classes belonging to that module.
- Modules that it requires to read.
- Packages that it exports to other modules.
- Optionally, rules opening packages for reflection.

For example, an application can be split into two modules:

~~~text
project/
├── geometry/
│   └── src/main/java/
│       ├── module-info.java
│       └── com/example/geometry/api/Point.java
└── app/
    └── src/main/java/
        ├── module-info.java
        └── com/example/app/Main.java
~~~

Module **com.example.geometry** provides the geometry API. Module **com.example.app** uses that API. JPMS requires both sides to declare the proper relationships: the app module must read geometry, and geometry must export the package containing `Point`.

A module can reside in a compiled module directory, inside a JAR with a module descriptor, or as an automatic module placed on the module path.

## 2. Module descriptors and module-info.java

The **module-info.java** file is the module descriptor. It sits at the root of the module's source set, outside package directories.

A minimal descriptor:

~~~java
module com.example.geometry {
}
~~~

The name following the **module** keyword is the module name. This name is the identifier used in `requires`, `exports`, `opens`, `uses`, and `provides` clauses.

A descriptor can declare:

~~~java
module com.example.geometry {
    requires java.logging;
    exports com.example.geometry.api;
}
~~~

In this example:

- **requires java.logging** declares that the geometry module needs to read the `java.logging` module.
- **exports com.example.geometry.api** exposes the API package to other modules that read geometry.

The module name does not necessarily match the package name, group ID, or JAR filename. When using the module path, distinguish the module name in the descriptor from the artifact coordinates of a dependency.

## 3. What is readability?

**Readability** is the relationship indicating whether a module can read types and APIs supplied by another module.

If module A declares:

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

then module **com.example.app** reads module **com.example.geometry**. Consequently, source code in app can reference public types belonging to packages that geometry has exported.

You can visualize this as:

~~~text
com.example.app
       |
       | requires
       v
com.example.geometry
~~~

Readability does not automatically make all packages of the geometry module public. The app module can read geometry, yet it can only access packages that are appropriately exported.

Therefore, separate two questions:

1. **Does the app module read geometry?** Determined by `requires` and readability relationships.
2. **Can the app module access the needed package in geometry?** Determined by `exports` and normal Java access rules.

If either condition is unsatisfied, importing or accessing a type can fail.

## 4. requires: declaring module dependencies

The **requires** clause creates a module dependency and makes the current module read the required module.

Example:

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

At compile time and runtime, the geometry module must be present in the module graph and located on the module path or through an appropriate module source.

A module can require multiple modules:

~~~java
module com.example.app {
    requires com.example.geometry;
    requires java.net.http;
    requires java.logging;
}
~~~

Directly required modules must be resolved in the module graph. If a mandatory module is missing, the JVM or compiler can report a module-not-found error.

### requires does not replace exports

Suppose geometry has the descriptor:

~~~java
module com.example.geometry {
}
~~~

App declares:

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

App reads geometry, yet if geometry does not export package **com.example.geometry.api**, app still cannot use types in that package as a public API. An `exports` clause must be added on the geometry side.

## 5. exports: exposing packages to other modules

The **exports** clause makes public types in the specified package accessible to modules that read the current module, subject to standard Java access rules.

Geometry module:

~~~java
module com.example.geometry {
    exports com.example.geometry.api;
}
~~~

API class:

~~~java
package com.example.geometry.api;

public class Point {
    private final double x;
    private final double y;

    public Point(double x, double y) {
        this.x = x;
        this.y = y;
    }

    public double distanceFromOrigin() {
        return Math.sqrt(x * x + y * y);
    }
}
~~~

App module:

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

App code can use the `Point` class:

~~~java
package com.example.app;

import com.example.geometry.api.Point;

public class Main {
    public static void main(String[] args) {
        Point point = new Point(3, 4);
        System.out.println(point.distanceFromOrigin());
    }
}
~~~

Here, app reads geometry via **requires**, and `Point` can be imported because package **com.example.geometry.api** is exported.

### Exporting a package does not make every class public

`exports` only opens a package under module rules. Java language access rules remain in effect:

- Classes must be declared **public** to be accessible from another package.
- Constructors, methods, and fields must also have appropriate visibility.
- **private** members remain private.
- Unexported packages remain closed to ordinary access from other modules.

## 6. How are unexported packages encapsulated?

A module can contain internal packages without exporting them:

~~~text
com.example.geometry
├── com.example.geometry.api
└── com.example.geometry.internal
~~~

Descriptor:

~~~java
module com.example.geometry {
    exports com.example.geometry.api;
}
~~~

Package **com.example.geometry.internal** is not exported. Other modules cannot import types from this package as a public API, even if those types are declared `public`.

This organization lets libraries keep implementation details inside the module and expose only stable APIs. Teams can refactor internal classes without forcing consumers to depend on those details.

Diagram:

~~~text
com.example.geometry
├── api       [exported]
└── internal  [not exported]
~~~

Consuming modules can only use exported public APIs. Keeping internal packages unexported reduces coupling and prevents other applications from depending on implementation details.

## 7. Qualified exports: exporting a package only to specified modules

A package does not always need to be exposed to every module. **Qualified exports** restrict an exported package to one or a specific group of modules.

Example:

~~~java
module com.example.geometry {
    exports com.example.geometry.api;
    exports com.example.geometry.spi to com.example.plugin;
}
~~~

In this example:

- **com.example.geometry.api** is exported to all modules reading geometry.
- **com.example.geometry.spi** is exported only to module **com.example.plugin**.

The plugin module must have a matching descriptor:

~~~java
module com.example.plugin {
    requires com.example.geometry;
}
~~~

When plugin reads geometry, it can access public types in the SPI package exported specifically to it. Another module, even if it has **requires com.example.geometry**, does not automatically gain access to that SPI package.

Qualified exports are useful when a library has a public API for all consumers yet wants to supply an SPI or integration API only to a controlled set of modules.

If the target module has not been resolved in the module graph, the compiler or runtime may emit a warning about a non-existent or unread target module. The names in the `to` clause must be module names, not packages or artifact names.

## 8. requires transitive: propagating readability through an API

Normally, if module A requires B, that does not mean module C requiring A automatically reads B.

Suppose:

~~~text
app -> library -> data-api
~~~

Descriptors:

~~~java
module com.example.data {
    exports com.example.data.api;
}
~~~

~~~java
module com.example.library {
    requires com.example.data;
    exports com.example.library.api;
}
~~~

~~~java
module com.example.app {
    requires com.example.library;
}
~~~

App reads library. Yet a plain `requires` from library to data does not automatically propagate readability to app.

This causes an issue if library's public API uses types belonging to data-api:

~~~java
package com.example.library.api;

import com.example.data.api.Record;

public interface Repository {
    Record findById(String id);
}
~~~

A consumer using `Repository` may need access to the `Record` type in the API signature. In that case, the library module can declare:

~~~java
module com.example.library {
    requires transitive com.example.data;
    exports com.example.library.api;
}
~~~

**requires transitive** both causes library to read data and allows modules reading library to also read data transitively.

Readability graph:

~~~text
com.example.app
       |
       | requires
       v
com.example.library
       |
       | requires transitive
       v
com.example.data
~~~

When app requires library, app also reads data because library declared the dependency as transitive.

### When should you use requires transitive?

Use it when a dependency is part of the API that consumers need to see. Examples:

- Types from the dependency appear in parameters or return types of public methods.
- A public interface extends an interface from another module.
- A public class extends or implements a type from another module.
- A public API uses annotations or types that consumers must reference at compile time.

Do not mark every dependency as transitive simply to shorten consumer build scripts. Doing so widens the readability graph and creates indirect consumer dependencies on modules that the library's API may not actually need to expose.

## 9. requires static: dependencies needed at compile time yet optional at runtime

The **requires static** clause denotes a dependency required when compiling the current module that does not have to be present at runtime.

Example:

~~~java
module com.example.library {
    requires static com.example.annotations;
    exports com.example.library.api;
}
~~~

This can fit annotations or tools needed only at compile time, provided the application does not need that module at runtime.

Understand clearly:

- The compiler still needs to locate the required module when compiling the module declaring **requires static**.
- At runtime, that module is not required to be present solely because of the `requires static` clause.
- If that module is present in the runtime module graph, readability can still be established according to JPMS rules.
- If runtime code actually needs classes from that module while the module is absent, the application can still fail when loading or using those classes.

For instance, if a library only uses annotations in source code and those annotations are unnecessary at runtime, `requires static` may fit. However, if code calls methods of that module at runtime, you cannot rely on `requires static` to omit the module from runtime.

## 10. Combining requires, transitive, and static

These modifiers solve different problems:

| Clause | Meaning |
|---|---|
| **requires M** | Current module needs to read M at compile time and runtime |
| **requires transitive M** | Current module needs M and passes readability of M to modules reading it |
| **requires static M** | M is needed at compile time but optional at runtime |
| **requires static transitive M** | Combines compile-time dependency optional at runtime with transitive readability when the module is present |

Example:

~~~java
module com.example.library {
    requires transitive com.example.data;
    requires static com.example.annotations;
}
~~~

The library module exposes types from data to consumers, while needing annotations only at compile time per the library's design.

Choose modifiers based on how the dependency is used, not simply based on whether that module appears in Gradle's dependency graph. Gradle dependency declarations and JPMS `requires` are related, yet they are two distinct configuration layers.

## 11. How does exports differ from opens?

**exports** exposes a package for normal access from other modules. **opens** permits deep reflection on types and members within a package at runtime, under JPMS reflection access rules.

Example:

~~~java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal;
}
~~~

- Package **com.example.model.api** is exposed as a standard API.
- Package **com.example.model.internal** is opened for deep reflection at runtime without becoming a standard compile-time API.

Frameworks may use reflection to access non-public constructors, fields, or methods—for example, to instantiate objects, map data, or inject dependencies. In the module system, such deep reflection can be blocked unless the package is opened appropriately.

### Qualified opens

You can open a package only to a specific framework module:

~~~java
module com.example.model {
    opens com.example.model.internal to com.example.orm;
}
~~~

Then module **com.example.orm** receives deep reflection rights to the opened package. Other modules do not gain this permission merely because they read the model module.

### Open module

You can open all packages of a module for deep reflection using:

~~~java
open module com.example.model {
    exports com.example.model.api;
}
~~~

An open module makes its packages open for deep reflection under JPMS rules. This does not mean every package is exported as a compile-time API. **opens** and **exports** still serve distinct purposes.

| Clause | Normal compile-time access | Deep reflection at runtime |
|---|---|---|
| **exports package** | Yes, for public types and accessible members | Does not automatically permit all private access |
| **opens package** | Does not make package a public API | Yes |
| **exports p to m** | Only module m can access package p's API | Does not automatically open private members |
| **opens p to m** | Does not expose compile-time API | Only module m can perform deep reflection into p |

If the compiler reports that a package is not exported, adding `opens` does not solve the import issue. If a framework reports it cannot access private fields via reflection, `exports` may not suffice; appropriate `opens` is needed.

## 12. Both readability and exports must be satisfied

Suppose app wants to use **com.example.geometry.api.Point**. There are four basic cases:

| App requires geometry? | Geometry exports package api? | Result |
|---|---|---|
| Yes | Yes | App can access public APIs in the package |
| Yes | No | App reads the module, but the package is not exposed |
| No | Yes | Package is exported, but app lacks the corresponding readability dependency |
| No | No | Neither condition required to use the package is present |

Two declarations working together:

~~~java
// geometry/module-info.java
module com.example.geometry {
    exports com.example.geometry.api;
}
~~~

~~~java
// app/module-info.java
module com.example.app {
    requires com.example.geometry;
}
~~~

Only when both readability and package export are satisfied can app code use the geometry API as in the example.

## 13. Module path and classpath

JPMS distinguishes the **module path** and the **classpath**.

- **Module path** is where the JVM/compiler finds named modules, including explicit modules and automatic modules.
- **Classpath** is where classes and JARs are found under the traditional classpath model. Classes on the classpath belong to the unnamed module.

When using the module path, a JAR can be an explicit module if it contains a module descriptor, or an automatic module if it lacks a descriptor yet is placed on the module path and a module name can be determined.

### Explicit module

A JAR containing **module-info.class** compiled from `module-info.java`. The module descriptor specifies the module name, `requires`, and `exports`.

### Automatic module

A regular JAR without a module descriptor placed on the module path can become an automatic module. Its module name can be determined from the manifest entry **Automatic-Module-Name** or derived from the JAR name under module naming rules.

Automatic modules have semantics easier to integrate with legacy libraries: they read observable named modules and export their own packages. However, this is a transition mechanism; do not view automatic modules as fully designed modules with explicit API boundaries.

### Unnamed module

Classes on the classpath belong to the unnamed module. The unnamed module can read observable named modules under JPMS rules, and its packages are not gated by `exports` like a named module.

A named module cannot declare **requires** on the unnamed module. Therefore, when an application migrates to JPMS, legacy dependencies on the classpath may need to move to the module path as automatic modules or be replaced with versions containing module descriptors.

## 14. Compiling and running modules with javac/java

Suppose a project has two modules:

~~~text
src/
├── com.example.geometry/
│   ├── module-info.java
│   └── com/example/geometry/api/Point.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

Geometry module:

~~~java
module com.example.geometry {
    exports com.example.geometry.api;
}
~~~

App module:

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

Compile the geometry module:

~~~bash
javac -d mods/com.example.geometry \
    src/com.example.geometry/module-info.java \
    src/com.example.geometry/com/example/geometry/api/Point.java
~~~

Compile app with geometry on the module path:

~~~bash
javac --module-path mods \
    -d mods/com.example.app \
    src/com.example.app/module-info.java \
    src/com.example.app/com/example/app/Main.java
~~~

Run the app module:

~~~bash
java --module-path mods \
    -m com.example.app/com.example.app.Main
~~~

The **--module-path** option tells the compiler or JVM where to find modules. The **-m** or **--module** option specifies the module and main class to run.

If the geometry module does not export the API package or the app module lacks `requires`, compilation will fail even though the directory containing the classes already exists.

## 15. Gradle and module-info.java

With the Gradle Java plugin, the module descriptor typically resides at:

~~~text
src/main/java/module-info.java
~~~

Example multi-module project with projects **geometry** and **app**. The app module declares a project dependency in its build script:

~~~kotlin
dependencies {
    implementation(project(":geometry"))
}
~~~

At the same time, app's module descriptor must declare the JPMS relationship:

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

The geometry module exports its API package:

~~~java
module com.example.geometry {
    exports com.example.geometry.api;
}
~~~

Gradle dependencies declare project dependencies so Gradle knows build relationships and required artifacts. The **requires** clause in `module-info.java` describes JPMS readability. These two declaration layers serve related purposes yet do not replace each other.

Gradle's Java plugin provides module path inference for modular projects. It can be configured explicitly in a Groovy build script:

~~~groovy
java {
    modularity.inferModulePath = true
}
~~~

Exact inference support and behavior depend on the Gradle version, Java plugin, and how source sets are configured. When a build does not place dependencies on the module path as expected, inspect the Gradle version, `module-info.java` location, and compile task logs.

## 16. Common JPMS errors

| Message or symptom | Common cause | Resolution direction |
|---|---|---|
| **module not found** | Required module is missing from the module path or module name is wrong | Check module path, module name, and artifacts |
| **module does not read** | Current module has not declared `requires` for the module containing the needed type | Add appropriate `requires` in `module-info.java` |
| **package is not visible** | Module is read, yet the needed package is not exported | Export the package in the providing module or use appropriate qualified exports |
| **package is declared in module ... but module does not export it** | Package belongs to a named module yet is not exposed to the consumer | Check `exports` in the module descriptor |
| **does not open ... to ...** | Framework needs deep reflection, yet the package is not opened | Open the package to the framework module via `opens` or appropriate runtime config |
| **module not found at runtime** | Module was present at compile time but missing from the runtime module path | Check runtime module path and deployment dependencies |
| **automatic module name changes** | Module name inferred from JAR filename is unstable after artifact rename | Use `Automatic-Module-Name` or an explicit module descriptor |
| **split package** | The same package appears across multiple named modules incompatibly with module rules | Consolidate packages or adjust module boundaries |

Do not fix every JPMS error by immediately adding **--add-exports** or **--add-opens**. These options can be useful for compatibility with legacy libraries or in test environments, yet you should identify the specific source module, target module, and package. For modules your team controls, prefer fixing the module descriptor.

## 17. How to diagnose readability and export issues

When a module cannot use a type from another module, follow this order:

1. Identify which package and module the type belongs to.
2. Confirm the dependency artifact is present on the module path.
3. Check the module name in the provider's `module-info.java`.
4. Check whether the consumer has `requires` for the provider.
5. Check whether the provider has `exports` for the package containing the type.
6. If using qualified exports, verify the consumer's module name is in the target list.
7. If the error occurs when a framework uses reflection, check `opens` rather than only checking `exports`.
8. If the module is only needed at compile time, consider `requires static`; if the API needs to pass readability to consumers, consider `requires transitive`.
9. Verify the runtime module path contains the required modules when running the application.
10. For legacy JARs, determine whether it is an automatic module or still resides in the unnamed module on the classpath.

You can use JDK tools to inspect a module descriptor:

~~~bash
jar --describe-module --file path/to/library.jar
~~~

For a module resolved on a module path:

~~~bash
java --module-path mods --describe-module com.example.geometry
~~~

These commands reveal the module name and which packages are exported/opened according to the descriptor.

## 18. Principles to remember

- JPMS uses named modules to declare dependencies and enforce package boundaries.
- **requires** creates readability: the current module can read the required module.
- **exports** exposes a package to other modules; it does not add dependencies to the graph by itself.
- **requires transitive** propagates readability of a dependency to modules reading the current module.
- **requires static** requires a module at compile time without requiring its presence at runtime.
- **qualified exports** expose a package only to specified modules.
- **opens** permits deep reflection at runtime; it does not replace `exports` for compile-time access.
- Unexported packages keep implementation details inside the module.
- The classpath holds the unnamed module; the module path holds explicit or automatic modules.
- Gradle project dependencies describe build relationships, whereas `requires` in a module descriptor describes JPMS readability.
- When diagnosing, always check the module path, `requires`, and `exports`; for reflective frameworks, also check `opens`.

JPMS governs library usage through two separate questions: can the consuming module read the providing module, and has the providing module exported the required package? When both conditions are declared properly, an application can use public APIs while implementation details stay encapsulated inside the module.
