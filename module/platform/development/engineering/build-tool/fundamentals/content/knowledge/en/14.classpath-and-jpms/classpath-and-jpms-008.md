# Build Modules and JPMS Modules: Two Boundaries to Distinguish

In Java projects, the word "module" is commonly used for two different concepts. On one side is a **build tool project/module**, such as a subproject in a Gradle multi-project build. On the other side is a **Java Platform Module System (JPMS) module**, described by a `module-info.java` file and recognized by the Java compiler and JVM on the module path.

These two concepts can coexist in the same repository and often work together, yet they are not identical. A Gradle project defines how source code, tasks, dependencies, and artifacts are organized for building. A JPMS module defines a named Java code unit, its exported packages, its required module dependencies, and its compile/runtime access rules.

Confusing these two boundaries makes it easy to assume that adding `include 'domain'` in `settings.gradle` automatically creates a JPMS module, or that declaring `requires com.example.domain` in `module-info.java` makes Gradle download the corresponding dependency. Both assumptions are false. A properly modularized project typically requires configuration in both the build tool and JPMS, each handling its own part of the job.

## 1. Two "module" concepts belong to two different systems

Gradle organizes build work around builds and projects. JPMS organizes Java programs around modules and packages. A Gradle project can produce a JAR that is a JPMS module, yet the Gradle project name does not automatically become the JPMS module name.

| Aspect | Gradle project / build module | JPMS module |
|---|---|---|
| Managing system | Gradle | Java Platform Module System |
| Primary definition | `settings.gradle`, build scripts, plugins | `module-info.java` or automatic module rules |
| Unit of organization | Project within a Gradle build | Named module in the module graph |
| Dependency relationship | Dependency declarations and project dependencies | `requires` directives in module descriptor |
| Access scope | Build logic, source sets, configurations, tasks | Package exports, readability, opens |
| Typical output | Project outputs, JARs, WARs, distributions | Usually modular JARs or module directories |
| When effective | Gradle initialization, configuration, and execution | Java compiler compile-time and JVM runtime |
| Question answered | Which project builds first, which tasks run, which artifact is produced? | Which module reads which module, which packages are accessible? |

You can picture a repository like this:

~~~text
commerce-platform/                 # A Gradle build
├── settings.gradle
├── build.gradle
├── orders-app/                     # A Gradle project
│   ├── build.gradle
│   └── src/main/java/
│       └── module-info.java         # JPMS module descriptor
└── orders-domain/                  # Another Gradle project
    ├── build.gradle
    └── src/main/java/
        └── module-info.java         # Another JPMS module descriptor
~~~

In this example:

- `orders-app` and `orders-domain` are Gradle project paths.
- The two `module-info.java` files define two JPMS modules.
- Gradle manages compiling and producing artifacts for each project.
- JPMS governs module relationships between the JARs during compilation or execution.

The project name might be `orders-domain` while the JPMS module name is `com.example.orders.domain`. The two names serve different purposes and do not need to match.

## 2. A Gradle project is a build organization boundary

A Gradle build can contain a root project and multiple subprojects. This structure is declared in the settings script.

~~~groovy
rootProject.name = 'commerce-platform'

include 'orders-domain'
include 'orders-app'
include 'reporting'
~~~

`include` statements add projects to the build. Each project can have its own build script, plugins, source sets, configurations, tasks, and output directories.

Gradle projects help teams divide source code into clearly scoped responsibilities, manage inter-project dependencies, apply shared plugins or conventions, run tasks by project path, and produce separate artifacts.

Example dependency between two Gradle projects:

~~~groovy
// orders-app/build.gradle
dependencies {
    implementation project(':orders-domain')
}
~~~

This line declares that project `orders-app` depends on the component provided by Gradle project `orders-domain`. Gradle uses that relationship to wire dependencies into the appropriate configurations and task graphs. However, it does not specify which packages in domain are accessible at the Java module level. That is JPMS's responsibility.

### 2.1. A project dependency is not a JPMS directive

A Gradle project dependency helps Gradle place the producer project's output onto the consumer's classpath or module path depending on how the build is configured. Yet the line `implementation project(':orders-domain')` itself does not replace `requires` in the module descriptor.

Conversely, a `requires com.example.orders.domain` directive does not tell Gradle which project or repository provides that module. The compiler can only resolve the module name if the corresponding module has already been placed on the module path of that compilation invocation.

In a modular application, both declarations are normally needed:

~~~groovy
// orders-app/build.gradle
dependencies {
    implementation project(':orders-domain')
}
~~~

~~~java
// orders-app/src/main/java/module-info.java
module com.example.orders.app {
    requires com.example.orders.domain;
}
~~~

The Gradle declaration tells the build where the dependency component resides. The JPMS declaration tells the compiler and JVM that the app module needs to read the domain module.

## 3. A JPMS module is a Java program boundary

JPMS was introduced in Java 9 to add a module system to the Java platform. A JPMS module has a name, contains packages, and can declare:

- Which modules it needs to read via `requires`.
- Which packages are exposed to other modules via `exports`.
- Which packages are opened for reflection via `opens`.
- Which services the module consumes or supplies via `uses` and `provides`.

An explicit (named) module typically has a `module-info.java` descriptor at the root of the module's sources. Once compiled and packaged, the descriptor becomes `module-info.class` inside a modular JAR.

Example:

~~~java
module com.example.orders.domain {
    exports com.example.orders.api;
}
~~~

The module is named `com.example.orders.domain` and exports only package `com.example.orders.api`. Other packages in the module do not automatically become public APIs for other modules.

JPMS provides two key mechanisms:

- **Readability:** whether one module can read another module.
- **Encapsulation/accessibility:** which packages and types other modules can access.

Having a JAR on the filesystem or present in Gradle's dependency graph does not automatically mean every package in that JAR is accessible to other modules.

### 3.1. `requires`: declaring modules to read

~~~java
module com.example.orders.app {
    requires com.example.orders.domain;
    requires java.logging;
    requires java.sql;
}
~~~

The `requires` directive creates a readability relationship from app to domain. The names here are JPMS module names, not Gradle project names or Maven artifactIds. Platform modules like `java.logging` and `java.sql` are supplied by the JDK; third-party modules must be supplied on the module path.

### 3.2. `exports`: which packages are exposed

~~~java
module com.example.orders.domain {
    exports com.example.orders.api;
}
~~~

A consuming module can access public types belonging to the exported package if that module also reads domain. Public classes inside unexported packages do not automatically become APIs accessible to other modules.

This contrasts with the traditional classpath, where public classes are usually visible as long as the JAR is on the classpath and the packages/types are not restricted by other mechanisms.

### 3.3. `opens`: permitting reflection

Some frameworks need reflection to access fields, constructors, or non-public members. JPMS distinguishes exporting a package for normal access from opening a package for reflection.

~~~java
module com.example.orders.domain {
    exports com.example.orders.api;
    opens com.example.orders.internal.persistence;
}
~~~

`opens` opens the package for deep reflection under JPMS rules. You can use qualified opens to open only to a specific module:

~~~java
opens com.example.orders.internal.persistence to org.hibernate.orm.core;
~~~

Do not open an entire module with `open module` if only a few packages require reflection. Over-opening reduces the encapsulation benefits JPMS provides.

## 4. A Gradle project and a JPMS module have no mandatory one-to-one mapping

In many projects, one Java Gradle project produces one JAR containing one JPMS module descriptor. This is a clean convention, but not a rigid rule across the two systems.

Possible arrangements include:

1. One Gradle project produces one modular JAR containing one JPMS module.
2. One Gradle project produces a JAR without a module descriptor; when placed on the module path, it can be treated as an automatic module.
3. One Gradle project produces an artifact used solely on the classpath, not participating in the module graph as a named module.
4. A Gradle build contains multiple projects, each producing a separate JPMS module.
5. A build includes a project containing only build logic, scripts, resources, or tooling, producing no JPMS module at all.
6. One project has multiple source sets or multiple artifacts; how JPMS is structured across those artifacts must be designed explicitly, rather than assuming each source set is an independent module.

Therefore, when someone says "the domain module," clarify whether the context means a Gradle project, a Maven artifact, a JPMS module, or a business domain module in the team's terminology.

## 5. Gradle project name, Maven artifact, and JPMS module name

These three identifiers can differ:

| Name type | Example | Where is it used? |
|---|---|---|
| Gradle project path | `:orders-domain` | Task paths, project dependencies, build structure |
| Maven coordinates | `com.example:orders-domain:1.4.0` | Repositories and dependency declarations |
| JPMS module name | `com.example.orders.domain` | `requires`, module path, and module resolution |

Build script example:

~~~groovy
dependencies {
    implementation 'com.example:orders-domain:1.4.0'
}
~~~

Module descriptor:

~~~java
module com.example.orders.domain {
    exports com.example.orders.api;
}
~~~

There is no mandatory rule that artifactId `orders-domain` must equal module name `com.example.orders.domain`. However, choose a stable, clear JPMS name that avoids collisions with other modules.

### 5.1. Module name of a modular JAR

For an explicit module, the module name is declared in `module-info.java`. This is the most unambiguous source.

If a JAR lacks a descriptor, it can become an automatic module when placed on the module path. The automatic module name can be read from the manifest attribute `Automatic-Module-Name` if present; otherwise, a name is derived from the JAR filename under Java's naming rules.

Manifest example:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy.client
~~~

Declaring `Automatic-Module-Name` keeps the module name stable when the filename or version changes. If a project plans to support JPMS, provide a stable module name rather than relying on filename-derived names.

### 5.2. Automatic modules are not the same as explicit modules

Automatic modules are a compatibility mechanism so legacy JARs can participate on the module path even without `module-info.java`. They have a module name and can be required by named modules, yet their encapsulation and dependency rules differ from explicit modules.

Automatic modules generally read other modules more broadly and export all of their own packages. Thus, they act as a migration bridge rather than a substitute for an explicit module descriptor when strict API boundaries are desired.

## 6. Classpath and module path are two different ways of supplying libraries

The Java compiler and JVM have two primary mechanisms for locating code:

- **Classpath:** a collection of class directories and JARs treated as a classpath. Classes on the classpath belong to the unnamed module in the JPMS model.
- **Module path:** the location containing named modules that the Java module system resolves into a module graph.

Traditional compilation example:

~~~bash
javac -cp libs/orders-domain.jar -d out src/com/example/app/Main.java
~~~

JPMS compilation example:

~~~bash
javac --module-path mods -d out src/module-info.java src/com/example/app/Main.java
~~~

Running on the classpath:

~~~bash
java -cp app.jar:libs/* com.example.app.Main
~~~

Running as a module:

~~~bash
java --module-path mods --module com.example.orders.app/com.example.orders.app.Main
~~~

On Windows, the classpath separator is usually a semicolon; on Unix-like systems, it is usually a colon. Actual launch commands must use the syntax appropriate for the operating system.

### 6.1. Unnamed module

Code on the classpath without a module descriptor is treated as belonging to the unnamed module. In traditional applications, multiple JARs on the classpath combine to form a class-loading environment without explicit named-module boundaries.

A named module cannot declare `requires` on an unnamed module. Consequently, if an application has `module-info.java` while a needed dependency is placed only on the classpath instead of the module path, the compiler may fail to find the required module name.

This is why classpath/module path configuration must remain consistent with module descriptors.

### 6.2. The module path is not just a classpath by another name

When using the module path, the compiler/runtime must resolve the module graph and verify JPMS rules such as:

- Does the required module exist?
- Are there conflicting modules with the same name?
- Are readability relationships valid?
- Is the package exported to the consumer?
- Are there split packages or package conflicts?
- Does the module match runtime and Java version requirements?

The traditional classpath does not enforce this same set of encapsulation and readability rules.

## 7. How does Gradle support JPMS?

Gradle remains the build tool: it manages projects, dependency configurations, the task graph, and artifacts. When a project uses JPMS, Gradle must supply the appropriate module path for compilation and execution tasks.

The Java plugin supports module path inference. You can configure it explicitly in the build script:

~~~groovy
plugins {
    id 'java'
}

java {
    modularity.inferModulePath = true
}
~~~

When inference is enabled, Gradle can recognize dependencies with module descriptors or suitable automatic modules and place them onto the module path for relevant Java tasks according to plugin rules. Exact behavior also depends on the Gradle version, JDK, source set structure, and resolved dependencies.

Do not assume every dependency will automatically go onto the module path solely because the project has `module-info.java`. Check the Gradle version, modularity configuration, and actual compiler arguments.

### 7.1. Gradle dependencies and `requires` must align

Suppose the app project needs domain:

~~~groovy
// orders-app/build.gradle
dependencies {
    implementation project(':orders-domain')
}
~~~

And the module descriptor:

~~~java
// orders-app/src/main/java/module-info.java
module com.example.orders.app {
    requires com.example.orders.domain;
}
~~~

On the domain side:

~~~java
// orders-domain/src/main/java/module-info.java
module com.example.orders.domain {
    exports com.example.orders.api;
}
~~~

Three pieces work together:

1. The settings script includes both Gradle projects in the build.
2. The dependency declaration lets Gradle supply domain's output to app.
3. JPMS descriptors specify that app reads domain and which API packages domain exports.

Without step 2, the compiler may lack the domain module on the module path. Without step 3, Gradle can still build the dependency as a project component, yet JPMS lacks the expected declared module relationship.

### 7.2. A Gradle project dependency does not guarantee the right JPMS module name

The line:

~~~groovy
implementation project(':orders-domain')
~~~

references only a Gradle project path. The JPMS module name must come from the artifact's module descriptor or automatic module rules. Never assume the project name can be used as the value for `requires`.

For example, if the project path is `:orders-domain` while the descriptor declares:

~~~java
module com.acme.sales.domain {
    exports com.acme.sales.domain.api;
}
~~~

then the consumer must use:

~~~java
requires com.acme.sales.domain;
~~~

Not `requires orders-domain;`.

## 8. Gradle `api` / `implementation` vs. JPMS `exports` / `requires`

This is one of the most common points of confusion when modularizing Java.

| Gradle | JPMS | Meaning |
|---|---|---|
| `implementation` | No direct equivalent | Dependency used internally by the Gradle component's implementation |
| `api` | Not synonymous with `exports` | Dependency exposed in the consumer's API/compile contract under the Java Library plugin |
| Project/module dependency | `requires` | One connects components in the build; the other establishes readability between JPMS modules |
| Published API variant | `exports` | One describes dependencies/components for consumer builds; the other exposes a Java package |
| Runtime dependency | `requires` / module resolution | Related, yet at different management layers and not interchangeable |

Example of a library whose public API uses types from another module:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    api project(':money-types')
}
~~~

~~~java
module com.example.orders.domain {
    requires transitive com.example.money.types;
    exports com.example.orders.api;
}
~~~

The two declarations serve two systems:

- Gradle `api` tells Gradle's publication model that the dependency belongs to the consumer's compile API contract.
- JPMS `requires transitive` states that consuming modules reading domain also need readability to the money types module under JPMS rules.
- JPMS `exports` specifies which API packages of domain other modules can access.

Do not replace `api` with `exports`, or replace `requires` with `implementation`. They are not equivalent syntax.

### 8.1. `requires transitive` differs from `api`

`requires transitive` is a JPMS directive. It extends readability: any module reading the current module can also read the transitively required module under module system rules.

Gradle `api` is how a Java Library component publishes a dependency so consumer builds receive that dependency on their compile classpath. The two mechanisms are often used in sync within a modular library, though their scope and effect are distinct.

## 9. Complete example: two Gradle projects producing two JPMS modules

Suppose the repository structure is:

~~~text
commerce-platform/
├── settings.gradle
├── orders-domain/
│   ├── build.gradle
│   └── src/main/java/
│       ├── module-info.java
│       └── com/example/orders/api/Order.java
└── orders-app/
    ├── build.gradle
    └── src/main/java/
        ├── module-info.java
        └── com/example/orders/app/Main.java
~~~

### 9.1. Declaring Gradle projects

File `settings.gradle`:

~~~groovy
rootProject.name = 'commerce-platform'

include 'orders-domain'
include 'orders-app'
~~~

File `orders-domain/build.gradle`:

~~~groovy
plugins {
    id 'java-library'
}

group = 'com.example'
version = '1.0.0'

java {
    modularity.inferModulePath = true
}
~~~

File `orders-app/build.gradle`:

~~~groovy
plugins {
    id 'application'
}

group = 'com.example'
version = '1.0.0'

java {
    modularity.inferModulePath = true
}

dependencies {
    implementation project(':orders-domain')
}

application {
    mainClass = 'com.example.orders.app.Main'
}
~~~

### 9.2. Declaring JPMS module descriptors

File `orders-domain/src/main/java/module-info.java`:

~~~java
module com.example.orders.domain {
    exports com.example.orders.api;
}
~~~

File `orders-app/src/main/java/module-info.java`:

~~~java
module com.example.orders.app {
    requires com.example.orders.domain;
}
~~~

API class in domain:

~~~java
package com.example.orders.api;

public record Order(String id) {
}
~~~

Main class in app:

~~~java
package com.example.orders.app;

import com.example.orders.api.Order;

public class Main {
    public static void main(String[] args) {
        Order order = new Order("ORD-1001");
        System.out.println(order.id());
    }
}
~~~

### 9.3. What happens during the build?

When running:

~~~bash
./gradlew :orders-app:build
~~~

Gradle handles the dependency between the two projects and the task graph to produce the required outputs. During compilation, module descriptors are processed by the compiler; if module path inference is enabled and the dependency is an eligible modular component, Gradle configures the compiler invocation to use the module path according to the Java plugin model.

JPMS checks:

- Whether the module name required by app exists on the module path.
- Whether domain exports package `com.example.orders.api`.
- Whether `Order` is public and resides in an exported package.
- Whether the module descriptors are valid.

If the build succeeds, Gradle produces outputs/artifacts for both projects. Gradle building the project dependency and JPMS validating module descriptors are two distinct parts of the same workflow.

## 10. What happens if only one of the two systems is configured?

### Case A: Gradle dependency exists, but `requires` is missing

Example:

~~~groovy
dependencies {
    implementation project(':orders-domain')
}
~~~

Yet the app module descriptor lacks:

~~~java
requires com.example.orders.domain;
~~~

Gradle still knows app depends on the domain project. However, the named app module does not declare readability to domain. When app source code imports a type from domain, the compiler may report that the package is not declared in the module or that the module cannot read that package, depending on how the module path is configured.

Add the JPMS directive with the exact module name if app genuinely uses domain's API as a named module.

### Case B: `requires` exists, but the Gradle dependency is missing

The module descriptor has:

~~~java
module com.example.orders.app {
    requires com.example.orders.domain;
}
~~~

Yet Gradle does not place the domain artifact/project on the module path and has no matching repository dependency.

The compiler cannot resolve module name `com.example.orders.domain`. The `requires` directive does not download JARs, add projects to the Gradle build, or configure repositories.

Declare the dependency in build logic so Gradle supplies the corresponding module for compile and runtime.

### Case C: Module has a descriptor, but the dependency sits on the classpath

A named module cannot use `requires` to read a module placed only on the classpath as an unnamed module. If the dependency is not placed on the module path, the compiler may fail to find the module name.

Inspect module path inference or compiler arguments rather than only verifying that the JAR file was downloaded.

### Case D: Module resolves, yet package is not exported

Suppose domain has:

~~~java
module com.example.orders.domain {
    // Does not export the api package
}
~~~

App has:

~~~java
module com.example.orders.app {
    requires com.example.orders.domain;
}
~~~

App reads domain, yet cannot access unexported packages. Readability and accessibility are two separate requirements. Adding `requires` does not automatically turn every package into a public API.

Domain must export the appropriate package if it is intended as an API for consumers.

## 11. Classpath, automatic modules, and gradual migration to JPMS

Not every Java dependency has an explicit module descriptor yet. A modern project may mix:

- Explicit named modules with `module-info.class`.
- Automatic modules from non-modularized JARs.
- Dependencies used only on the classpath.
- JDK modules.

When a JAR without a descriptor is placed on the module path, Java can treat it as an automatic module. Its automatic module name may come from manifest `Automatic-Module-Name` or be derived from the JAR filename.

This allows legacy libraries to join the module graph, though it does not enforce strict encapsulation like an explicit module. Automatic module packages are broadly exported and dependency readability is broader.

### 11.1. Transitioning from classpath to module path

A migration path might include:

1. Inventory dependencies and the module name of each JAR.
2. Prefer libraries that already have explicit module descriptors.
3. For non-modularized libraries, check `Automatic-Module-Name` or derived automatic module names.
4. Move dependencies onto the module path in controlled steps.
5. Create `module-info.java` for the project.
6. Declare minimal `requires` and export the right APIs.
7. Handle reflection with narrowly scoped `opens`.
8. Verify compilation, tests, and runtime in module mode.
9. Gradually remove escape-hatch options such as `--add-reads` or `--add-opens` once descriptors are complete.

Do not migrate all dependencies at once if the application uses many legacy libraries, reflective frameworks, or split packages. Migrating in small groups makes it easier to isolate which module causes errors.

### 11.2. `--add-reads`, `--add-exports`, and `--add-opens`

The Java launcher and compiler offer flags to adjust module boundaries in compatibility scenarios:

- `--add-reads`: adds a readability relationship.
- `--add-exports`: exposes a package to target modules as exported API.
- `--add-opens`: opens a package for deep reflection.

Illustrative example:

~~~bash
java --add-opens com.example.orders.domain/com.example.orders.internal=org.example.framework --module-path mods --module com.example.orders.app/com.example.orders.app.Main
~~~

These flags help accommodate legacy frameworks or incremental migration, though overusing them long-term reduces the clarity of module descriptors. Document the reason and restrict which modules receive access.

## 12. Testing in JPMS projects

Tests can introduce several differences from application runtime:

- The test source set has its own dependencies.
- Test frameworks may require reflection into internal packages.
- The test task may run on the classpath or module path depending on configuration and Gradle/plugin versions.
- A test may need packages opened via `opens` or `--add-opens`.
- Test code is not necessarily packaged into the application artifact.

If JUnit or another framework needs reflective access to a named module's package, appropriate module descriptors or JVM arguments may be needed. Avoid opening an entire module to all consumers solely to make tests pass; use test-specific configuration where appropriate.

When tests fail in a modular build, distinguish the error type:

- Gradle failed to resolve a dependency.
- The compiler could not find a module.
- JPMS denied readability or package access.
- Reflection was blocked at runtime.
- The test framework failed to run cleanly in module mode.

Each error category belongs to a different layer and requires checking the right logs or compiler arguments.

## 13. How to inspect module names and module descriptors

Several JDK tools are helpful:

### 13.1. Checking the module inside a JAR

~~~bash
jar --describe-module --file build/libs/orders-domain-1.0.0.jar
~~~

This displays the module descriptor or automatic module metadata recognized by the `jar` tool.

### 13.2. Listing JAR contents

~~~bash
jar tf build/libs/orders-domain-1.0.0.jar
~~~

Look for `module-info.class` to confirm the JAR has an explicit module descriptor. If absent, inspect the manifest for `Automatic-Module-Name`.

### 13.3. Viewing the module graph at runtime

You can use Java launcher diagnostic flags such as `--show-module-resolution` to observe resolved modules:

~~~bash
java --show-module-resolution --module-path mods --module com.example.orders.app/com.example.orders.app.Main
~~~

### 13.4. Checking compiler arguments

When you need to see whether Gradle uses the classpath or module path, enable appropriate logging or inspect the compile task's compiler invocation/arguments. The key is checking whether paths are passed under `--class-path` or `--module-path`, and whether the dependency actually appears on the module path.

Do not conclude JPMS is applied properly simply by looking at the `build/classes` folder layout or confirming the JAR exists.

## 14. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| A Gradle subproject is a JPMS module | A subproject is a build unit; it is a JPMS module only when sources/artifacts are configured for the module system |
| The project name is the JPMS module name | Module names come from descriptors or automatic module rules |
| `implementation project(':domain')` replaces `requires` | One declares a build dependency; the other declares readability |
| `requires` automatically downloads dependencies | JPMS does not replace Gradle repositories or dependency resolution |
| `api` is equivalent to `exports` | `api` controls publication/compile contracts; `exports` exposes packages in JPMS |
| `implementation` is equivalent to `requires` | These two directives belong to different models |
| A JAR on the classpath is a named module | JARs on the classpath belong to the unnamed module; only the module path resolves named/automatic modules |
| `requires` allows access to every package | The target module must also export the relevant package |
| `exports` permits all framework reflection | Deep reflection usually requires `opens` or equivalent permissions |
| Automatic modules behave identically to explicit modules | Automatic modules are a compatibility bridge with different encapsulation rules |
| A repository must have equal numbers of Gradle projects and JPMS modules | There is no mandatory one-to-one mapping |
| Enabling the module path is enough for modules to build cleanly | Module names, dependencies, descriptors, and package access must all match |

## 15. Workflow for designing Gradle and JPMS boundaries

When beginning to modularize an application, decide two sets of questions separately.

**At the build tool level:**

- Which projects need to be separated?
- Which projects produce standalone artifacts?
- How are inter-project dependencies declared?
- Which plugins and source sets are used?
- Which configurations provide compile/runtime dependencies?
- How are artifacts packaged and published?

**At the JPMS level:**

- Which modules need distinct names?
- What are the stable module names?
- Which modules must `requires` which other modules?
- Which packages are public APIs and need `exports`?
- Which packages only need to be opened for reflection?
- Are there automatic modules or legacy classpath dependencies to transition?
- Does the runtime module graph resolve?

Then connect the two models:

1. Declare Gradle project/module dependencies so the build supplies the right components.
2. Place module descriptors in the appropriate source sets.
3. Ensure module names in `requires` match the dependencies' actual module names.
4. Enable/configure module path inference or appropriate compiler arguments.
5. Verify the compile task.
6. Verify the test task and reflection requirements.
7. Verify runtime module resolution.
8. Verify the produced artifact has the right descriptor and contents.

## 16. Checklist for distinguishing the two boundaries

When reading a Java project with many "modules," verify:

- [ ] Is this a Gradle project path, a Maven artifact, or a JPMS module name?
- [ ] In which `settings.gradle` is the subproject included?
- [ ] In which configuration is the build dependency declared?
- [ ] Does the project/artifact have `module-info.java` or an automatic module name?
- [ ] What is the actual module name?
- [ ] Does the consumer have the required Gradle dependency to obtain the artifact?
- [ ] Does the consumer have `requires` with the exact JPMS module name?
- [ ] Is the dependency placed on the module path or the classpath?
- [ ] Is the package to be used exported?
- [ ] Do frameworks need packages opened for reflection?
- [ ] Are Gradle module path inference and toolchain versions identified?
- [ ] Do both tests and runtime execute with the expected module graph?

## Conclusion

Gradle projects and JPMS modules are two independent boundaries that can work together inside the same Java project. Gradle manages build structure, dependency configurations, task graphs, and artifacts. JPMS manages module names, readability, exports, opens, and module graphs at compile time and runtime.

A Gradle project does not automatically become a JPMS module, nor does a project name dictate a module name. Gradle dependency declarations do not replace `requires`, and `requires` does not replace supplying dependencies on the classpath or module path. When both sides are configured properly, Gradle supplies the right artifacts to the compiler and runtime while JPMS enforces explicit access boundaries across application components.
