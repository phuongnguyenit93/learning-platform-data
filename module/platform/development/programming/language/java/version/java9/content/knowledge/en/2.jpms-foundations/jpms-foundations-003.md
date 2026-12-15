# Named Modules, Automatic Modules, and Unnamed Modules in Java (JPMS)

JPMS (Java Platform Module System) was introduced in Java 9 and remains part of the current Java platform. Modules group packages into a named unit, declare dependencies, and specify which packages are exposed to other modules. As a result, an application can describe a clear dependency graph and restrict access to internal implementation details.

The three kinds to distinguish are **explicitly declared named modules**, **automatic modules**, and **unnamed modules**. Which module kind a JAR participates as depends on where the JAR is placed: the module path or the classpath.

## 1. Comparing the Three Module Kinds

| Kind | When Created | Name and Descriptor | Ability to Read Other Modules | Package Accessibility |
|---|---|---|---|---|
| Explicit named module | Module has a descriptor and is placed on the module path or in a runtime image | Has a name; declared in `module-info.java` and compiled to `module-info.class` | Reads only modules declared via `requires` and inferred readability relations | Only `exports`ed packages are regular API; `opens` grants runtime reflection access |
| Automatic module | JAR without a module descriptor is placed on the module path | Has an automatic name; taken from `Automatic-Module-Name` in the manifest or derived from the JAR filename | Reads all observable modules in the configuration, including the unnamed module | Automatically `exports` and `opens` all packages |
| Unnamed module | Classes and JARs loaded from the classpath | Has no name and no module descriptor | Reads all observable modules | Automatically `exports` and `opens` all packages belonging to that module |

A JAR without `module-info.class` on the **module path** becomes an automatic module. That same JAR on the **classpath** belongs to the unnamed module. A modular JAR with `module-info.class`, when placed on the classpath, is also treated as classpath content; its descriptor does not participate in the module graph for that run.

All three forms belong to the current JPMS model. Automatic modules support incremental migration to the module path; the unnamed module preserves the ability to run applications and libraries via the classpath.

## 2. Explicitly Declared Named Modules

An explicit named module has a descriptor named `module-info.java` at the root directory of the source module. The descriptor declares the module name, dependencies, and package boundaries. When compiled, the descriptor becomes `module-info.class` inside the compiled module or modular JAR.

### Example Structure

The example has two modules: a library module providing the `Greeting` API and an application module using that API.

~~~text
src/
├── com.example.greeter/
│   ├── module-info.java
│   └── com/example/greeter/Greeting.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/Main.java
~~~

Descriptor of the library module:

~~~java
module com.example.greeter {
    exports com.example.greeter;
}
~~~

The `exports` line exposes package `com.example.greeter` to other modules. Unexported packages remain part of the internal implementation.

API class:

~~~java
package com.example.greeter;

public class Greeting {
    public static String message() {
        return "Hello from a named module";
    }
}
~~~

Descriptor of the application:

~~~java
module com.example.app {
    requires com.example.greeter;
}
~~~

The `requires` line establishes a readability relationship from `com.example.app` to `com.example.greeter`. The application can use `public` types in packages exported by the library module.

Application runner class:

~~~java
package com.example.app;

import com.example.greeter.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
~~~

Compile both modules from the directory containing `src`:

~~~bash
javac -d out --module-source-path src -m com.example.greeter,com.example.app
~~~

Run the application module:

~~~bash
java --module-path out -m com.example.app/com.example.app.Main
~~~

Stdout output:

~~~text
Hello from a named module
~~~

The example uses JPMS syntax stable since Java 9 and runs on Java 17 or later. The module path points to the `out` directory containing the compiled modules; the `-m` option specifies the module and the main class.

### Key Directives in `module-info.java`

- **`requires module.name`**: declares a direct dependency and allows the current module to read the named module. Every ordinary module has an implicit dependency on `java.base`.
- **`requires transitive module.name`**: in addition to reading the dependency module, the current module passes that readability relationship to other modules that depend on it. Used when types in the current module's public API depend on types from that other module.
- **`requires static module.name`**: a dependency required at compile time that may be absent at runtime. Use only when the design genuinely permits that dependency to be absent at runtime.
- **`exports package.name`**: exposes a package to modules that read the current module. Recipients can be restricted via `exports package.name to module.a, module.b`.
- **`opens package.name`**: opens a package for runtime reflective access. `opens package.name to framework.module` can be used to restrict which framework is allowed deep access.
- **`open module module.name`**: opens all packages of the module for runtime reflective access. This does not replace `exports` and does not automatically make packages importable APIs at compile time.
- **`uses service.Type`**: declares that the module consumes a service via `ServiceLoader`.
- **`provides service.Type with implementation.Type`**: declares an implementation provided for that service.

### How Do `exports` and `opens` Differ?

`exports` serves ordinary API access. When another module reads the current module, `public` and `protected` types in the exported package can be accessed according to Java rules.

`opens` serves runtime reflection. It allows frameworks or libraries deep access to types and members in the package, including non-public members, under JPMS reflection access rules. `opens` does not allow another module's source code to import that package as an ordinary API.

Do not export or open all packages just to make access errors disappear. Expose the necessary APIs and open the exact packages for frameworks that genuinely need reflection.

## 3. Automatic Modules

An automatic module is created when a JAR without a module descriptor is placed on the module path. It is a **named module** in the JPMS graph, so other modules can write `requires` to depend on it.

### Naming Rules

The module name is determined in order:

1. If the JAR's manifest has the `Automatic-Module-Name` attribute, that value is used as the module name.
2. Without this attribute, the module name is derived from the JAR filename according to automatic module naming rules.

Manifest example:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy
~~~

If a JAR on the module path has module name `com.example.legacy`, an explicit named module can declare:

~~~java
module com.example.app {
    requires com.example.legacy;
}
~~~

The JAR must be on the module path to be recognized as an automatic module. If placed on the classpath, it belongs to the unnamed module and `Automatic-Module-Name` does not create a separate module in the JPMS graph.

### Readability and Packages

An automatic module has three important characteristics:

- It reads all observable modules in the configuration, including the unnamed module. Thus, it can act as a bridge when part of an application has moved to the module path while another part remains on the classpath.
- It automatically exports all packages, so modules reading it can access public APIs according to Java rules.
- It automatically opens all packages for runtime reflection.

Automatic modules are still subject to module system validation rules, such as package conflicts in the module graph. Automatically exporting and opening every package gives it a broader encapsulation boundary than an explicit named module.

### When to Use?

An automatic module is useful when a dependency does not yet provide a module descriptor, yet the application needs to place that dependency on the module path. This enables incremental migration without having to modularize every library at once.

If you develop a library, you should publish a stable `Automatic-Module-Name` so module-path users can depend on a clear name. When a library transitions to an explicit named module, the module name and exported packages may be adjusted by the author; therefore, do not treat the export-everything behavior of an automatic module as a long-term API contract. In particular, think carefully before using `requires transitive` with an automatic module.

You can inspect the descriptor or module name recognized by the JDK with:

~~~bash
jar --describe-module --file path/to/library.jar
~~~

## 4. Unnamed Modules

The unnamed module is the module the JVM creates for classes loaded from the classpath. It has no name for other modules to reference in a `requires` directive and requires no `module-info.java`.

In typical application execution, classes on the classpath loaded by the same class loader belong to that class loader's unnamed module. Each class loader has its own unnamed module. Therefore, do not think of the unnamed module as a single shared name usable in `module-info.java`.

### Readability and Packages

The unnamed module:

- Reads all observable modules in the configuration.
- Exports all packages belonging to the unnamed module.
- Opens all packages belonging to the unnamed module for runtime reflection.

The key point is **asymmetric access direction**: code in the unnamed module can read named modules and use packages exported by named modules. Conversely, a named module cannot declare `requires` to read the unnamed module because the unnamed module has no name. By default, code in a named module therefore cannot see classes that exist only on the classpath.

During a temporary migration step, a readability edge can be added at runtime with the option:

~~~bash
java --add-reads com.example.app=ALL-UNNAMED --module-path mods -m com.example.app/com.example.app.Main
~~~

This option lets the named module `com.example.app` read classes belonging to the unnamed module. Use this only when integration is needed during a transition phase; the cleaner design is to move the appropriate dependency onto the module path so it becomes a named module or automatic module.

### When to Use?

The classpath and the unnamed module remain suitable for applications that do not yet need explicit module boundaries, tools running classpath code, and gradual migrations of large systems. There is no need to add `module-info.java` just to keep ordinary Java programs running.

## 5. Relationships Among the Three Module Kinds

| Code Executing In | Can Read Explicit Named Module | Can Read Automatic Module | Can Read Unnamed Module |
|---|---|---|---|
| Explicit named module | Yes, with appropriate `requires` | Yes, with `requires` using the automatic module name | Not by default; cannot declare `requires` for the unnamed module |
| Automatic module | Yes, because an automatic module reads all observable modules | Yes, because it reads all observable modules | Yes |
| Unnamed module | Yes, because it reads all observable modules | Yes | Yes |

Module readability does not equate to permission to access every type in that module. For regular API access, the current module must read the target module and the target package must be exported. For a framework to gain deep reflective access, the target package must be opened to the module performing reflection.

Three rules to remember:

1. **`requires` creates readability** between named modules.
2. **`exports` defines API packages** that other modules can use normally.
3. **`opens` grants runtime reflection access** to the opened package.

## 6. Choosing a Module Kind for a Project

| Scenario | Suitable Choice | Reason |
|---|---|---|
| New application or library needing clear dependency boundaries | Explicit named module | Proactively declare dependencies, APIs, and internal packages |
| Dependency is a JAR without a module descriptor that must sit on the module path | Automatic module | Can participate in the module graph while waiting for the dependency to be modularized |
| Application or library continues running on the classpath | Unnamed module | Preserves classpath loading and existing compatibility |
| Migrating a large system incrementally | Mix of module kinds | Can move some components to the module path first, then replace automatic modules with explicit descriptors |

Some practical guidelines:

- For new modules, declare direct dependencies and export only packages that are genuinely API.
- Use `requires transitive` when a dependency appears in the public API and users of the current module need to read that dependency.
- Use `opens` only for packages where a framework needs reflection; prefer scoped opening with `opens ... to ...`.
- For unmodularized libraries, check the module name provided by the JAR before writing `requires`.
- If you are a library author, declare a stable `Automatic-Module-Name` to support users who are migrating.
- You do not need to convert the entire project to JPMS at once. The classpath remains a valid way to run; the module path pays off when explicit dependency management and encapsulation are needed.

## 7. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Module not found | JAR or module is missing from the module path, or the name in `requires` does not match the actual module name | Check the module path and run `jar --describe-module` to inspect the module name |
| Package is not visible or package not accessible | Current module does not read the target module, or target package is not exported | Add `requires` and check `exports` in `module-info.java` |
| Framework cannot access fields or constructors via reflection | Package is not opened to the framework module | Use `opens package to framework.module` with the right package and module |
| Named module cannot find a class present only on the classpath | Named modules do not read the unnamed module by default | Move the dependency onto the module path or use `--add-reads ...=ALL-UNNAMED` during migration |
| Split package or package conflict | The same package appears in multiple named modules resolved into the same configuration | Consolidate the package into one module or adjust module boundaries |

## 8. References

- [Dev.java — Modules](https://dev.java/learn/organizing/modules/): overview of JPMS, module path, classpath, services, and how to build modules.
- [Dev.java — Automatic Modules](https://dev.java/learn/organizing/modules/automatic-module/): naming rules, readability, `exports`, and `opens` of automatic modules.
- [Dev.java — The Unnamed Module](https://dev.java/learn/organizing/modules/unnamed-module/): behavior of classpath code and read direction between the unnamed module and named modules.
- [Java Language Specification, Java SE 26 — Chapter 7: Packages and Modules](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html): official specification for module declarations, dependencies, exports, opens, and unnamed modules.
