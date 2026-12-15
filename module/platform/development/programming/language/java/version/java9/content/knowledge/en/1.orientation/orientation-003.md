# Distinguishing JPMS Modules from Packages and Project Build Units

## Objectives

After this lesson, you will be able to distinguish three types of boundaries that often appear together in a Java project:

- **Package** organizes Java names and types, while also participating in access control at the language level.
- **JPMS module** declares dependencies, readability, and which packages are exposed between modules at the Java platform level.
- **Project build unit** organizes compilation, testing, packaging, and dependency management according to tools such as Gradle or Maven.

The three concepts can be used together, but they are declared in different places and solve different problems.

## 1. Quick Comparison

| Criterion | Package | JPMS Module | Build Unit |
|---|---|---|---|
| Role | Groups and namespaces Java types | Creates dependency and encapsulation boundaries at the Java module level | Splits build structure into parts that can be compiled, tested, and packaged |
| Where declared | `package` statement in `.java` files | `module-info.java` | `settings.gradle(.kts)`, `pom.xml`, and corresponding build configs |
| Where name is used | In `package` and `import` | In `module`, `requires`, `exports` | In Gradle or Maven project/module configurations |
| Management scope | Namespace and type access control | Module graph, readability, and exported packages | Source sets, dependencies, tasks, tests, and artifacts |
| Produces a JAR? | No | A module itself is not a packaging tool; a module descriptor can be included in a JAR | Typically produces or participates in producing JAR, WAR, or other artifacts |

For example, a single project may simultaneously contain:

- A Gradle project named **:geometry**;
- A JPMS module named **com.example.geometry**;
- A package named **com.example.geometry.api**.

These three names may relate to one another by project convention, but they are not synonymous.

## 2. Package: Namespace for Java Types

A package is Java's way of grouping classes, interfaces, enums, records, and other types under a namespace. Source files declare a package with the `package` statement:

~~~java
package com.example.geometry.api;

public record Point(int x, int y) {}
~~~

Package names are typically reflected by directory structure, such as **com/example/geometry/api/Point.java**. Directory structure is a common organizational convention; what matters to the compiler is the `package` declaration and how sources are passed into compilation.

Packages serve two primary purposes:

1. Avoid name collisions between types belonging to different namespaces. Two different packages can both contain a type named `Config`.
2. Establish language-level access scope. Types or members without an access modifier are generally accessible only from the same package; `protected`, `public`, and `private` each have their own rules.

A package does **not** by itself declare a dependency graph between groups of code. Placing a class in package **com.example.geometry.api** does not automatically create a module, a Gradle project, or an independent artifact.

You must also distinguish `public` from accessibility across JPMS boundaries. A `public` type still cannot be used by another module if the package containing that type is not exported by the owning module.

## 3. JPMS Module: Boundary at the Java Platform Level

JPMS stands for **Java Platform Module System**. This system was introduced in Java 9 and remains part of modern Java. An explicitly named module declares its contract in the **module-info.java** file.

Example:

~~~java
module com.example.geometry {
    exports com.example.geometry.api;
}
~~~

The file above declares a module named **com.example.geometry** and exports the package **com.example.geometry.api**. It is neither a `package` statement nor a Gradle/Maven configuration.

Common directives in a module descriptor:

| Directive | Meaning |
|---|---|
| requires | Declares a dependent module that the current module needs to read |
| exports | Exposes a package to modules that read this module |
| opens | Allows deep reflective access into a package at runtime |
| uses | Declares that the module uses a service |
| provides ... with ... | Declares an implementation provided for a service |

### `requires` vs. `import`

`requires` uses a **module name** to declare a dependency relationship in the JPMS graph:

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

`import` uses **package and type names** to reference Java types in source code:

~~~java
import com.example.geometry.api.Point;
~~~

Declaring `requires com.example.geometry` does not automatically bring every type in the module into a class's namespace. Source code still imports the types it needs, and that package must be exported by the providing module.

### `exports` vs. `opens`

- `exports` allows code in other modules to use `public` types in the exported package, provided the calling module has read access to the providing module.
- `opens` serves deep reflective access at runtime, often needed by frameworks or libraries that must read/write non-public members via reflection. `opens` does not replace `exports` for normal compile-time importing and API calls.

Consequently, a module can keep internal packages unexported even if classes inside are declared `public`. This is part of strong encapsulation at the module level. Both JPMS access rules and Java access modifiers apply together.

### A Module Can Contain Multiple Packages

A JPMS module commonly contains multiple packages. The module descriptor decides which packages are exported and which modules are required; packages retain their role of organizing types inside the module.

The module name does not have to match package names. For example:

- Module: **com.example.geometry**
- API package: **com.example.geometry.api**
- Internal package: **com.example.geometry.internal**

Avoid placing the same package in multiple named modules participating in the same module layer. That organization creates a split package and can cause compilation or module resolution to fail.

### Module Path and Module Forms

JPMS resolves modules from the **module path**. When compiling or running a modular application, this path can be specified with the **--module-path** option.

In modern Java environments, three cases must be recognized:

- **Explicit module:** A JAR or module input containing a **module-info.class** descriptor compiled from **module-info.java**.
- **Automatic module:** A JAR without a module descriptor placed on the module path. The module name can come from the **Automatic-Module-Name** manifest attribute; if absent, it is derived from the JAR filename. This is a useful compatibility mechanism when gradually migrating libraries to JPMS.
- **Unnamed module:** Code loaded from the classpath belongs to the unnamed module. This execution mode remains supported, though it lacks the same explicit encapsulation contract as an explicit module.

A JAR does not automatically become an explicit module merely by being a JAR. You must consider the module descriptor and where the JAR is placed during compilation or execution.

## 4. Build Unit: Gradle or Maven Boundary

In this article, a **build unit** refers to a Gradle project/subproject or a Maven module. This is a build tool concept, not a type of package or a Java-defined module type.

A build unit typically determines:

- Which source code and source sets are compiled;
- Which dependencies are placed on the compile classpath or runtime classpath/module path;
- Which test, packaging, and build tasks are executed;
- Which artifacts are produced, their versions, and how artifacts are consumed by other projects.

Example with Gradle Kotlin DSL:

~~~kotlin
rootProject.name = "geometry-workspace"
include("geometry", "app")
~~~

The declaration above creates two Gradle subprojects identified as **:geometry** and **:app**. It does **not** automatically create two JPMS modules. For both projects to be explicit JPMS modules, their sources need appropriate module descriptors and the compilation/packaging process must handle those descriptors.

A build unit can:

- Produce a JAR without a module descriptor;
- Produce a modular JAR containing **module-info.class**;
- Manage multiple packages within the same artifact;
- Participate in a large build with many projects and many artifacts.

Thus, the relationship between Gradle/Maven modules and JPMS modules is determined by project organization. A common pattern is one modular JAR per build subproject, though JPMS does not require every build project to map one-to-one to a Java module.

## 5. Runnable Example: Two JPMS Modules

The following example has two explicit modules. Module **com.example.geometry** provides the **Point** type; module **com.example.app** declares the dependency and uses that type.

Directory structure:

~~~text
src/
├── com.example.geometry/
│   ├── module-info.java
│   └── com/example/geometry/api/Point.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

**Geometry module — src/com.example.geometry/module-info.java:**

~~~java
module com.example.geometry {
    exports com.example.geometry.api;
}
~~~

**Exported type — src/com.example.geometry/com/example/geometry/api/Point.java:**

~~~java
package com.example.geometry.api;

public record Point(int x, int y) {}
~~~

**Application module — src/com.example.app/module-info.java:**

~~~java
module com.example.app {
    requires com.example.geometry;
}
~~~

**Main class — src/com.example.app/com/example/app/Main.java:**

~~~java
package com.example.app;

import com.example.geometry.api.Point;

public class Main {
    public static void main(String[] args) {
        System.out.println(new Point(3, 4));
    }
}
~~~

Open a terminal in the directory containing **src/**, use JDK 17 or later, and run:

~~~bash
javac -d out --module-source-path src -m com.example.geometry,com.example.app
java --module-path out -m com.example.app/com.example.app.Main
~~~

Expected output:

~~~text
Point[x=3, y=4]
~~~

This example demonstrates the three conceptual layers:

1. **com.example.geometry** and **com.example.app** are JPMS module names, appearing in **module-info.java** and **requires**.
2. **com.example.geometry.api** and **com.example.app** are packages, appearing in **package** declarations and **import** statements.
3. If the source code of these two modules were placed in two Gradle subprojects, **:geometry** and **:app** would be the build units. Project names may differ from JPMS module names.

The `javac` command compiles both modules from the module source path and outputs into **out**. The `java` command resolves modules from the module path and then runs the main class belonging to the application module. The example was compiled and run on JDK 24; the source uses `record`, so it is compatible with JDK 17 or later.

## 6. How to Identify Them in a Repository

When reading a Java project, look for the corresponding type of declaration:

| Signal in Repository | Concept to Identify |
|---|---|
| `package com.example...;` in `.java` files | Package |
| `module-info.java` with `module`, `requires`, `exports` | JPMS module |
| `include("...")` in `settings.gradle(.kts)` | Gradle project/subproject |
| `modules` in an aggregator POM | Maven module |
| `module-info.class` at JAR root | Compiled and packaged module descriptor |

You can inspect a JAR to check whether a descriptor has been packaged:

~~~bash
jar --describe-module --file geometry.jar
~~~

This command displays the module information recognized by the JDK from the JAR. For a JAR without a descriptor, the output may indicate that it is an automatic module if the JAR is processed in a module path context.

Do not infer boundary types solely from directory names. A directory named `module` may merely be a build subdirectory; a package whose name ends in `.module` is still just a package if there is no module descriptor.

## 7. Common Misconceptions

1. **A package is a JPMS module.** Incorrect. Packages group types; JPMS modules group packages and declare dependency relationships, readability, and exported APIs.
2. **Being `public` allows another module to use it.** Insufficient. The type must also reside in a package exported by the owning module, and the calling module must be able to read that module.
3. **Gradle `include` creates a JPMS module.** Incorrect. It declares a build subproject. A JPMS module is declared with a module descriptor.
4. **Every JAR is an explicit module.** Incorrect. A JAR may have a descriptor, become an automatic module on the module path, or be used on the classpath.
5. **`exports` and `opens` are the same.** Incorrect. `exports` exposes package-level APIs; `opens` allows deep reflective access at runtime.
6. **`requires` replaces `import`.** Incorrect. `requires` declares a module dependency; `import` references types in source code.
7. **The Gradle project name must match the JPMS module name.** Not required. The two names belong to different systems and only need to be configured consistently during the build.

## 8. Choosing the Right Boundary

- Use **packages** to organize namespaces, APIs, and internal code in Java source code.
- Use **JPMS modules** when you need explicit dependency declarations, restricted exported packages, and access control between parts of an application or library.
- Use **build units** to split compilation, testing, packaging, dependency management, and releases according to project needs.

All three boundaries can work together: Gradle splits the project into subprojects; each subproject produces a modular JAR; inside each module, packages separate APIs and implementations. How they map is an architectural choice of the project.

There is no need to add JPMS descriptors merely to rename packages or split Gradle projects. Use JPMS when the benefits of dependency contracts and module encapsulation are genuinely needed; if not yet needed, packages and build structures still fulfill their own roles well.
