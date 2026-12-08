# Compiling Java Modules Using modulepath and modulesourcepath

Starting in Java 9, the Java platform has a module system (Java Platform Module System, JPMS). An application can be divided into named modules, where each module declares which packages it exposes externally and which modules it needs to use. When compiling a project with this structure, the compiler must know two groups of locations: where compiled or packaged modules are located as dependencies, and where the source code of the modules being compiled resides.

Apache Ant supports these two concepts in the `<javac>` task via `modulepath` and `modulesourcepath`. **`modulepath` specifies where to find dependent modules; `modulesourcepath` specifies where to find the source code of multiple modules.** These two attributes have different roles and must be configured to match the project's directory structure.

## 1. Java Modules and module-info.java

A Java module is a named unit described by a `module-info.java` file. This file sits at the root of the module's source directory and declares the module name along with dependency relationships or accessibility rules.

Example of a module named `com.acme.model`:

```text
src/
└── com.acme.model/
    ├── module-info.java
    └── com/
        └── acme/
            └── model/
                └── Person.java
```

Contents of `module-info.java`:

```java
module com.acme.model {
    exports com.acme.model;
}
```

The declaration above means:

- The module name is `com.acme.model`.
- Package `com.acme.model` is exported so other modules can use public types in that package.
- Any other packages in the module, if present, do not automatically become public APIs for other modules.

Another module can declare a dependency:

```java
module com.acme.service {
    requires com.acme.model;
    exports com.acme.service;
}
```

`requires com.acme.model` states that module `com.acme.service` needs module `com.acme.model`. The compiler must locate the required module and see that the needed packages are exported appropriately.

### 1.1. Common Directives in module-info.java

| Directive | Meaning |
|---|---|
| `module name { ... }` | Declares a named module |
| `requires other.module;` | Declares a dependency on another module |
| `requires transitive other.module;` | Declares a dependency and passes readability of that module to modules depending on the current module |
| `requires static other.module;` | Declares a dependency required at compile time that may be optional at runtime per `static` semantics |
| `exports package.name;` | Allows other modules to access public types in the package |
| `exports package.name to other.module;` | Exports the package only to the specified modules |
| `opens package.name;` | Allows deep reflective access to the package per module rules |
| `uses service.Type;` | Declares that the module uses a service |
| `provides service.Type with impl.Type;` | Declares an implementation provided for a service |

In this article, the most important directives during compilation are `requires` and `exports`: `requires` identifies module dependencies, while `exports` specifies which packages other modules are allowed to use.

## 2. Distinguishing modulepath and modulesourcepath

These two Ant attributes correspond to two `javac` compiler options:

| Ant `<javac>` | `javac` Option | Purpose |
|---|---|---|
| `modulepath` | `--module-path` or `-p` | Locate existing compiled modules to serve as compilation dependencies |
| `modulesourcepath` | `--module-source-path` | Locate source code of modules being compiled together |

You can visualize this as:

```text
                  Ant's javac
                       |
          +------------+------------+
          |                         |
          v                         v
     modulepath               modulesourcepath
          |                         |
          v                         v
  Compiled modules          Sources of modules
  or module JARs            being compiled
          |                         |
          +------------+------------+
                       |
                       v
               Check requires,
               exports and compile
                       |
                       v
                 destdir output
```

`modulepath` is not where you declare source directories of multiple modules. Likewise, `modulesourcepath` is not where packaged dependency JARs live. Confusing these two roles can cause the compiler to report that a module or module source code cannot be found.

### 2.1. What Does the Module Path Contain?

The module path can contain:

- Modular JARs containing `module-info.class`.
- Exploded module directories, i.e., directories containing compiled modules and the `module-info.class` descriptor file.
- JARs without a module descriptor that are treated as automatic modules when placed on the module path.

A JAR without `module-info.class` can become an automatic module. Its automatic module name may be taken from the `Automatic-Module-Name` manifest attribute or derived from the JAR filename. Names derived from filenames can be fragile when archives are renamed; if used long-term as a module dependency, inspect the actual module name and prefer stable module name metadata or a proper modular build.

### 2.2. What Does the Module Source Path Contain?

The module source path contains source directories organized by module. Each module typically has its own directory containing `module-info.java` and its package directory tree.

Example:

```text
src/
├── com.acme.model/
│   ├── module-info.java
│   └── com/acme/model/Person.java
└── com.acme.service/
    ├── module-info.java
    └── com/acme/service/PersonService.java
```

When using the pattern `src/*`, `*` represents the name of each module in the module source path. This is a convention of `--module-source-path`, not a wildcard for finding arbitrary `.java` files in any directory.

## 3. JDK and Ant Version Requirements

Java modules belong to JPMS, introduced to the platform in Java 9. Therefore, a JDK supporting module compilation is needed to compile sources containing `module-info.java`.

In Ant's `<javac>` task, the following attributes have been supported since Ant 1.9.7:

- `modulepath` and `modulepathref`.
- `modulesourcepath` and `modulesourcepathref`.
- Nested elements `<modulepath>` and `<modulesourcepath>`.

If using an older Ant version, these attributes may not be recognized. Check versions with:

```bash
ant -version
java -version
javac -version
```

Ensure `ant`, `java`, and `javac` come from the appropriate JDK environment. If Ant is launched with a Java runtime different from the expected compiler JDK, inspect `JAVA_HOME`, `PATH`, and how the `<javac>` task selects the compiler.

## 4. Compiling a Single Module with modulepath

If a project has only a single module source to compile, you can use `srcdir` like a traditional javac task and declare `modulepath` for dependent modules.

Suppose the layout is:

```text
single-module-app/
├── build.xml
├── lib/
│   └── com.acme.logging.jar
└── src/
    └── com.acme.app/
        ├── module-info.java
        └── com/acme/app/Main.java
```

`module-info.java`:

```java
module com.acme.app {
    requires com.acme.logging;
}
```

The `com.acme.logging` module resides in `lib/com.acme.logging.jar`. We declare the module path in Ant:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="single-module-app" default="compile" basedir=".">

    <property name="src.dir" location="src/com.acme.app"/>
    <property name="lib.dir" location="lib"/>
    <property name="mods.dir" location="build/mods"/>

    <path id="application.modulepath">
        <pathelement location="${lib.dir}/com.acme.logging.jar"/>
    </path>

    <target name="compile">
        <mkdir dir="${mods.dir}/com.acme.app"/>

        <javac srcdir="${src.dir}"
               destdir="${mods.dir}/com.acme.app"
               modulepathref="application.modulepath"
               source="17"
               target="17"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

</project>
```

When running:

```bash
ant compile
```

Ant invokes the compiler with the source tree of module `com.acme.app`, places the JAR `com.acme.logging.jar` onto the module path, and writes outputs into the exploded module directory `build/mods/com.acme.app`. For a single module, `srcdir` is the module's source directory; `modulepath` supplies the modules referenced by `requires`.

The `source` and `target` values in the example are 17 to illustrate a project using Java 17. Choose language levels appropriate for your project's JDK and Ant versions. With Ant versions supporting javac's `release` attribute, you can prefer `release` to compile against a target Java version's APIs.

### 4.1. Declaring modulepath Directly

For a single dependency, you can write:

```xml
<javac srcdir="src/com.acme.app"
       destdir="build/mods/com.acme.app"
       modulepath="lib/com.acme.logging.jar"
       source="17"
       target="17"
       includeantruntime="false"/>
```

### 4.2. Declaring modulepath with a Nested Element

If multiple module dependencies are needed, a nested `<modulepath>` is easier to extend:

```xml
<javac srcdir="src/com.acme.app"
       destdir="build/mods/com.acme.app"
       source="17"
       target="17"
       includeantruntime="false">
    <modulepath>
        <pathelement location="lib/com.acme.logging.jar"/>
        <pathelement location="lib/com.acme.metrics.jar"/>
    </modulepath>
</javac>
```

You can declare a separate Path with an `id` and use `modulepathref`, as in the complete example above, if multiple targets need the same module path.

## 5. Compiling Multiple Modules Together with modulesourcepath

When a repository contains multiple module sources and you want the compiler to process them in the same pass, use `modulesourcepath`. This attribute tells the compiler the directory pattern containing the modules' source code.

Example project with two modules:

```text
multi-module-app/
├── build.xml
├── lib/
│   └── com.acme.logging.jar
├── src/
│   ├── com.acme.model/
│   │   ├── module-info.java
│   │   └── com/acme/model/Person.java
│   └── com.acme.service/
│       ├── module-info.java
│       └── com/acme/service/PersonService.java
└── build/
```

Module descriptor of `com.acme.model`:

```java
module com.acme.model {
    exports com.acme.model;
}
```

Module descriptor of `com.acme.service`:

```java
module com.acme.service {
    requires com.acme.model;
    requires com.acme.logging;
    exports com.acme.service;
}
```

Here `com.acme.service` needs source module `com.acme.model` and packaged module `com.acme.logging`. Ant configuration:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="multi-module-app" default="compile-modules" basedir=".">

    <property name="src.root" location="src"/>
    <property name="mods.dir" location="build/mods"/>
    <property name="lib.dir" location="lib"/>

    <path id="external.modulepath">
        <pathelement location="${lib.dir}/com.acme.logging.jar"/>
    </path>

    <target name="compile-modules">
        <mkdir dir="${mods.dir}"/>

        <javac modulesourcepath="${src.root}/*"
               destdir="${mods.dir}"
               modulepathref="external.modulepath"
               source="17"
               target="17"
               includeantruntime="false"
               encoding="UTF-8"/>
    </target>

</project>
```

Run:

```bash
ant compile-modules
```

Ant passes `modulesourcepath` to the compiler to locate module sources beneath `src`. The `*` is substituted with each module's name. The compiler reads the `module-info.java` files, analyzes `requires`, and compiles the source modules in the same pass. `modulepathref` provides the external `com.acme.logging` module.

### 5.1. Why Is srcdir Not Used in the Multi-Module Example?

Traditional `srcdir` describes a regular source tree. When compiling multiple named modules, the compiler needs to know the boundaries between module sources to read `module-info.java` and module relationships correctly. `modulesourcepath` expresses that structure.

In Ant, `srcdir` is optional if `modulesourcepath` is declared. If both `srcdir` and `modulesourcepath` are used, identify clearly which extra source roots the project needs; avoid configuring both paths under the assumption that they mean the same thing.

### 5.2. Output Directories by Module

With `destdir="build/mods"`, the compiler creates separate output directories for each module, for example:

```text
build/
└── mods/
    ├── com.acme.model/
    │   ├── module-info.class
    │   └── com/acme/model/Person.class
    └── com.acme.service/
        ├── module-info.class
        └── com/acme/service/PersonService.class
```

Each subdirectory is an exploded module: it contains `module-info.class` and the classes belonging to that module. The `build/mods` directory holds the compiled modules; when another step needs to use them as dependencies, this directory can be placed on the module path according to the corresponding module layout.

## 6. Using modulepathref and modulesourcepathref

When a buildfile has multiple targets or tasks using the same module path, declare a Path with an `id` and reference it.

Example declaring a module path:

```xml
<path id="external.modulepath">
    <pathelement location="lib/com.acme.logging.jar"/>
    <pathelement location="lib/com.acme.metrics.jar"/>
</path>
```

Referencing via the `modulepathref` attribute:

```xml
<javac srcdir="src/com.acme.app"
       destdir="build/mods/com.acme.app"
       modulepathref="external.modulepath"
       source="17"
       target="17"
       includeantruntime="false"/>
```

Or using a nested element:

```xml
<javac srcdir="src/com.acme.app"
       destdir="build/mods"
       source="17"
       target="17"
       includeantruntime="false">
    <modulepath refid="external.modulepath"/>
</javac>
```

For the module source path, a separate Path can be declared:

```xml
<path id="all.module.sources">
    <pathelement location="src/*"/>
</path>
```

Then use:

```xml
<javac modulesourcepathref="all.module.sources"
       destdir="build/mods"
       source="17"
       target="17"
       includeantruntime="false"/>
```

Or nested `<modulesourcepath refid="all.module.sources"/>`. In the example, the Path contains the `src/*` pattern per module source path rules; it is not a list of JARs.

## 7. Understanding modulesourcepath Patterns

`modulesourcepath` is a path-like structure. For a uniform module source layout, `*` can mark the module name position.

Example:

```xml
<javac modulesourcepath="src/*"
       destdir="build/mods"
       source="17"
       target="17"
       includeantruntime="false"/>
```

The compiler interprets `*` as the module name portion in the source layout. For module `com.acme.model`, the corresponding directory is `src/com.acme.model`; for `com.acme.service`, the corresponding directory is `src/com.acme.service`.

Module source path patterns can also use brace alternatives to represent multiple uniformly structured source locations. For example, Ant documentation shows patterns of the form:

```xml
<javac modulesourcepath="${src}/*/{gen,classes}"
       destdir="${build}"
       source="17"
       target="17"
       includeantruntime="false"/>
```

The meaning of this pattern depends on the project's actual source layout. `*` is the module name marker; choices inside `{...}` describe alternative directory branches. Do not confuse this with FileSet wildcards like `**/*.java`.

If modules do not share a uniform layout, use multiple specific source paths or reorganize the source tree so the pattern stays easy to understand. A clear `modulesourcepath` helps the compiler identify the right module sources and reduces errors from scanning wrong directories.

## 8. Distinguishing modulepath from classpath

Java still supports the traditional classpath. When compiling an application without module descriptors, dependencies are normally placed on the `classpath`. For source code belonging to a named module, dependencies are declared with `requires` and must be resolved according to module path rules.

| Criterion | `classpath` | `modulepath` |
|---|---|---|
| Target items | Classes and resources on the classpath; code typically belongs to the unnamed module | Named modules or automatic modules |
| How dependencies are declared | Source code references classes available on the classpath | `module-info.java` declares `requires` |
| Package access control | No JPMS module boundaries between JARs on the classpath | Packages must be exported appropriately by the module |
| Ant configuration | `<classpath>` or `classpathref` in the task | `<modulepath>` or `modulepathref` in `<javac>` |
| javac option | `--class-path` or `-classpath` | `--module-path` or `-p` |

A regular JAR can be placed on the classpath and become part of the unnamed module. If a JAR without `module-info.class` is placed on the module path, Java can treat it as an automatic module. These two approaches have different semantics; do not move a dependency from classpath to module path without checking its module name and package accessibility.

### 8.1. When to Use classpath vs. When to Use modulepath?

- Project does not use `module-info.java` and has not migrated to JPMS: typically use classpath.
- Module declares `requires`: supply the required module on the module path or within the set of module sources being compiled.
- Module depends on non-modular JARs: can use automatic modules on the module path or keep dependencies on classpath depending on design and compatibility.
- Need to compile multiple module sources in the same pass: use `modulesourcepath` for sources and `modulepath` for existing module dependencies.

## 9. Compiling Each Module Separately

Not every project needs to compile all modules at once. Another option is compiling a base module first, then putting its output on the module path when compiling dependent modules.

Suppose there are two modules:

```text
src/
├── com.acme.model/
└── com.acme.service/
```

We can split this into two targets:

```xml
<property name="src.root" location="src"/>
<property name="mods.dir" location="build/mods"/>

<target name="compile-model">
    <mkdir dir="${mods.dir}/com.acme.model"/>
    <javac srcdir="${src.root}/com.acme.model"
           destdir="${mods.dir}/com.acme.model"
           source="17"
           target="17"
           includeantruntime="false"/>
</target>

<target name="compile-service" depends="compile-model">
    <mkdir dir="${mods.dir}/com.acme.service"/>
    <javac srcdir="${src.root}/com.acme.service"
           destdir="${mods.dir}/com.acme.service"
           source="17"
           target="17"
           includeantruntime="false">
        <modulepath>
            <pathelement location="${mods.dir}"/>
        </modulepath>
    </javac>
</target>
```

In this approach, module `com.acme.model` is compiled first. Its output directory becomes an exploded module on the module path when compiling `com.acme.service`.

Compiling each module separately can be useful when modules have clear build lifecycles or when outputs need independent caching. In return, the buildfile must manage target ordering and each module's output. If you want the compiler to analyze multiple module sources in one pass, `modulesourcepath` usually expresses the intent more directly.

## 10. Common Errors When Using modulepath and modulesourcepath

| Message or Symptom | Possible Cause | Resolution |
|---|---|---|
| `module not found: ...` | Required module in `requires` is not on the module path or in module sources | Check `modulepath`, `modulesourcepath`, module names, and JAR paths |
| `package ... is not visible` | Needed package is not exported by the providing module | Check `exports` in the providing module's `module-info.java` |
| `package ... is declared in module ..., which does not export it` | Module contains the package but does not export it to the calling module | Add appropriate `exports` or use another public API |
| `module-info.java` or module source not found | `modulesourcepath` pattern does not match directory layout | Check module directory location, module name, and `*` pattern |
| Ant reports unrecognized `modulepath` attribute | Ant version is too old | Use Ant 1.9.7 or later and verify which javac task is loaded |
| Compiler reports module syntax error | Using older JDK/compiler or source level does not support modules | Use JDK 9+ and configure an appropriate source level |
| Module compiles fine but fails at runtime | Runtime module path differs from compile module path or missing dependencies | Align module path at runtime and inspect module descriptors |
| `FindException` or error reading module | Corrupted JAR/module descriptor, invalid archive on module path, or duplicate module name | Check JARs, `module-info.class`, module names, and items on the module path |
| `ResolutionException` or split package | Multiple modules contain the same package or module graph cannot be resolved | Determine which module owns the package and adjust module boundaries |

### 10.1. Module Not Found Error

Suppose `module-info.java` has:

```java
module com.acme.service {
    requires com.acme.logging;
}
```

But Ant did not include `com.acme.logging.jar` in `modulepath`. The compiler will fail to find the required module. Check:

1. Does the JAR file exist at the declared location?
2. Is the JAR a valid modular JAR or automatic module?
3. Is the actual module name exact (`com.acme.logging`)?
4. Was the Path passed properly to `modulepath` or `modulepathref`?
5. Was the JAR accidentally placed only on `classpath` while the source uses `requires`?

You can use the `jar` tool to inspect the module descriptor:

```bash
jar --describe-module --file lib/com.acme.logging.jar
```

This command checks the module name and module metadata published by the JAR. For JARs without an explicit descriptor, output can show the automatically derived module name.

### 10.2. Unexported Package Error

If a dependency module contains package `com.acme.logging.internal` but exports only `com.acme.logging.api`, the calling module is not permitted to use that internal package under module access rules.

Review `module-info.java` of the providing module. Export only packages that truly represent shared APIs. Adding `exports` for internal packages just to silence compile errors exposes implementation details and creates hard-to-maintain dependencies.

### 10.3. Mismatched Module Source Path Pattern

If the actual layout is:

```text
src/modules/com.acme.model/module-info.java
src/modules/com.acme.service/module-info.java
```

then the pattern `src/*` does not point to the right location. You must use:

```xml
<javac modulesourcepath="src/modules/*"
       destdir="build/mods"
       source="17"
       target="17"
       includeantruntime="false"/>
```

Always verify the pattern against the real location of the module directories, not just the repository root.

## 11. Inspecting the Compiler Command Ant Executes

When you need to see how Ant passes module path and module source path, increase the logging level:

```bash
ant -verbose compile-modules
ant -debug compile-modules
```

Detailed log levels show selected source files, the compiler used, and task details. Depending on the compiler adapter and how Ant invokes javac, command display formatting may vary.

To compare directly with the JDK, the two corresponding javac options are:

```text
--module-path
--module-source-path
```

Conceptual example with source root `src` and module dependencies in `lib`:

```bash
javac --module-path lib --module-source-path 'src/*' -d build/mods \
  src/com.acme.model/module-info.java \
  src/com.acme.model/com/acme/model/Person.java \
  src/com.acme.service/module-info.java \
  src/com.acme.service/com/acme/service/PersonService.java
```

On Windows PowerShell, you can write:

```powershell
javac --module-path lib --module-source-path "src/*" -d build/mods src/com.acme.model/module-info.java src/com.acme.model/com/acme/model/Person.java src/com.acme.service/module-info.java src/com.acme.service/com/acme/service/PersonService.java
```

When running directly in a shell, keep the module source path pattern as a single argument so the shell does not expand `*` into a list of directories. In Ant, passing the value to `modulesourcepath` lets the task manage paths via Ant's own mechanism.

## 12. Workflow for Organizing Module Builds in Ant

A practical workflow can be broken into steps:

1. Define the module source layout and `module-info.java` locations.
2. Verify each module declares `requires` and `exports` properly.
3. Classify dependencies into source modules compiled together and packaged modules.
4. Put packaged modules on `modulepath`.
5. Put the multi-module source tree on `modulesourcepath`.
6. Choose `destdir` as the common output directory; the compiler creates separate outputs per module.
7. Run the compile target and inspect module resolution messages if errors occur.
8. Use the same module set and compatible dependency versions when running or packaging the application.

Overview diagram:

```mermaid
flowchart TD
    A["module-info.java and sources of each module"] --> B["modulesourcepath"]
    C["Module JARs and exploded module dependencies"] --> D["modulepath"]
    B --> E["Ant javac"]
    D --> E
    E --> F["Check requires and exports"]
    F --> G["Compile modules"]
    G --> H["destdir: per-module output"]
```

## 13. Principles for Maintainable Configuration

- Use JDK 9 or later for JPMS sources and Ant 1.9.7 or later to use module path attributes in the javac task.
- Use `modulepath` for existing module dependencies; use `modulesourcepath` for the source tree of multiple modules.
- Place `module-info.java` at the source root of each module.
- Name module directories consistently with the module name declared in the descriptor for readability and easy lookup.
- Declare `requires` matching true dependencies; do not dump every JAR onto the module path indiscriminately.
- Export necessary public packages and limit exporting internal packages.
- Reuse Paths via `id`, `modulepathref`, and `modulesourcepathref` when multiple targets share the same configuration.
- Choose a dedicated `destdir` for module outputs to avoid mixing classes of multiple modules into one shared directory.
- Align dependencies and module paths across compile, test, and runtime.
- Check the module name of automatic modules before using them in `requires`.

## 14. Conclusion

In Apache Ant, `modulepath` and `modulesourcepath` serve two different parts of Java module compilation. `modulepath` corresponds to `--module-path`, providing existing module dependencies. `modulesourcepath` corresponds to `--module-source-path`, helping the compiler find sources for multiple modules under a module-named directory structure.

For a single module source, you can use `srcdir` combined with `modulepath`. For multiple module sources compiled in the same pass, use `modulesourcepath` and place outputs in `destdir`; add `modulepath` when those modules depend on external JARs or precompiled modules. When source, dependency, and module descriptor boundaries are configured properly, Ant can coordinate the compiler to validate `requires`/`exports` relationships and produce separate per-module outputs consistently.

## References

- [Apache Ant — Javac Task](https://ant.apache.org/manual/Tasks/javac.html)
- [Oracle — The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Oracle — Java Platform Module System](https://docs.oracle.com/javase/9/docs/api/java/lang/module/package-summary.html)
