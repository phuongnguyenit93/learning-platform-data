# Testing Behavior on Both the Class Path and the Module Path in Java

Starting in Java 9, JPMS (Java Platform Module System) added the module path and module descriptors to control dependencies, module readability, and exposed packages. However, the classpath remains supported for running traditional Java applications and assisting incremental migration.

The key point is that **the same JAR can behave differently depending on where it is placed**:

- On the **classpath**, classes are loaded into the class loader's unnamed module. Even if the JAR contains `module-info.class`, that descriptor is not used to establish module boundaries in that run.
- On the **module path**, a modular JAR with `module-info.class` becomes a named module; directives such as `requires` and `exports` are enforced.
- A JAR without a module descriptor placed on the module path is recognized as an automatic module; placed on the classpath, it belongs to the unnamed module.

Therefore, testing an application on both paths helps uncover differences in dependency resolution, package encapsulation, and compatibility when migrating from the classpath to JPMS.

## 1. How do the classpath and module path differ?

| Criterion | Classpath | Module path |
|---|---|---|
| How specified | `-cp` or `--class-path` | `--module-path` |
| Class-loading model | Classes on the classpath belong to the unnamed module corresponding to the class loader | Modular JARs or directories are resolved into named modules or automatic modules |
| `module-info.class` in modular JAR | Not used to create a named module in a classpath run | Used as the module descriptor |
| `requires` | Does not establish readability relationships in a classpath run | Establishes dependencies and readability between named modules |
| `exports` | Not enforced as a module boundary for classes on the classpath | Governs which packages other modules can read and use as API |
| Unexported packages | Public classes can still be accessed from the classpath if standard Java access rules are met | Other modules cannot access the package across JPMS boundaries |
| JAR without descriptor | Resides in the unnamed module | Becomes an automatic module |
| Encapsulation | Flexible and compatible with the longstanding classpath ecosystem | Clear module boundaries, explicitly declared dependencies |

### 1.1. The classpath creates the unnamed module

When running via the classpath, classes loaded from the classpath belong to the unnamed module of the corresponding class loader. The unnamed module reads observable modules and its packages are exposed under unnamed module rules.

If a JAR contains `module-info.class` yet is placed on the classpath, the module descriptor does not participate in the module graph. The `requires`, `exports`, `opens`, `uses`, and `provides` directives in the descriptor do not enforce JPMS boundaries for that run.

This does not erase Java access rules. The keywords `private`, `protected`, package-private, and `public` still have meaning; the classpath simply does not enforce encapsulation boundaries between named modules the way the module path does.

### 1.2. The module path creates named modules or automatic modules

A modular JAR with `module-info.class` is recognized as a named module. The module descriptor specifies:

- The module name.
- Modules to read via `requires`.
- Packages exposed via `exports`.
- Packages opened for reflection via `opens`.
- Services consumed or provided via `uses` and `provides`.

A JAR without `module-info.class` placed on the module path becomes an automatic module. Its name comes from the `Automatic-Module-Name` attribute in the manifest if present; otherwise, the name is derived from the JAR file name.

An automatic module still has a name and participates in the module graph. It reads observable modules and automatically exports its own packages. It serves as a useful bridge for unmodularized libraries.

## 2. Example: running the same modular JARs on both paths

This example has two modules:

- `com.example.greeter` provides the `Greeting` API.
- `com.example.app` uses that API and declares `requires com.example.greeter`.

Both JARs are compiled and packaged once. Afterward, we run these exact same JAR files on the classpath and the module path to compare.

### 2.1. Source structure

~~~text
src/
├── com.example.greeter/
│   ├── module-info.java
│   └── com/example/greeter/
│       ├── api/
│       │   └── Greeting.java
│       └── internal/
│           └── InternalMessage.java
└── com.example.app/
    ├── module-info.java
    └── com/example/app/
        └── Main.java
~~~

### 2.2. Library module

File `src/com.example.greeter/module-info.java`:

~~~java
module com.example.greeter {
    exports com.example.greeter.api;
}
~~~

The module exposes only package `com.example.greeter.api`. Package `com.example.greeter.internal` is kept internal.

File `src/com.example.greeter/com/example/greeter/api/Greeting.java`:

~~~java
package com.example.greeter.api;

public final class Greeting {
    private Greeting() {
    }

    public static String message(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

File `src/com.example.greeter/com/example/greeter/internal/InternalMessage.java`:

~~~java
package com.example.greeter.internal;

public final class InternalMessage {
    private InternalMessage() {
    }

    public static String value() {
        return "Internal package detail";
    }
}
~~~

`InternalMessage` is public, but the package containing this class is not exported in the module descriptor.

### 2.3. Application module

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.greeter;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.greeter.api.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeting.message("Ada"));
    }
}
~~~

The application only imports the exported API. The `requires` relationship lets module `app` read module `greeter`.

## 3. Compiling and packaging modular JARs

From the directory containing `src`, create output directories:

~~~bash
mkdir -p out mods
~~~

Compile both modules at once:

~~~bash
javac -d out --module-source-path src -m com.example.greeter,com.example.app
~~~

After compilation, the output structure looks like:

~~~text
out/
├── com.example.greeter/
│   ├── module-info.class
│   └── com/example/greeter/
│       ├── api/Greeting.class
│       └── internal/InternalMessage.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

Package each module into a JAR:

~~~bash
jar --create --file mods/com.example.greeter.jar -C out/com.example.greeter .
jar --create --file mods/com.example.app.jar -C out/com.example.app .
~~~

You can inspect the library's descriptor:

~~~bash
jar --describe-module --file mods/com.example.greeter.jar
~~~

Key output:

~~~text
com.example.greeter
exports com.example.greeter.api
requires java.base mandated
contains com.example.greeter.internal
~~~

URI paths or exact first-line details may vary by file location and JDK version. The directives show that package `api` is exported, while package `internal` is merely contained in the module.

## 4. Running the same JARs on the classpath

The classpath does not create named modules from descriptors inside JARs. Put both JARs on the classpath:

On Windows PowerShell, the classpath separator is a semicolon:

~~~powershell
java -cp "mods/com.example.app.jar;mods/com.example.greeter.jar" com.example.app.Main
~~~

On Linux or macOS, the classpath separator is a colon:

~~~bash
java -cp "mods/com.example.app.jar:mods/com.example.greeter.jar" com.example.app.Main
~~~

Stdout output:

~~~text
Hello, Ada!
~~~

The application still runs because:

- Class `Main` is found on the classpath.
- Class `Greeting` is found in the library JAR.
- Both JARs are loaded as classpath content belonging to the unnamed module.
- `module-info.class` in the two JARs is not used to create named modules in this run.
- `requires` relationships and `exports` boundaries are not enforced as they are when running on the module path.

Note that the public API must still satisfy Java access rules. The classpath does not turn private members into public ones; it simply does not enforce named-module package boundaries.

## 5. Running the same JARs on the module path

Put the `mods` directory on the module path:

~~~bash
java --module-path mods -m com.example.app/com.example.app.Main
~~~

Stdout output:

~~~text
Hello, Ada!
~~~

This run differs from the classpath run:

- `com.example.app` and `com.example.greeter` are named modules.
- The JVM reads `module-info.class` in each JAR.
- Module `app` must read `com.example.greeter` per `requires`.
- Module `greeter` only exposes package `com.example.greeter.api`.
- Package `internal` is not exported and is protected by JPMS boundaries.

The same set of JARs can run in both modes, but access checking and dependency resolution work differently.

## 6. Verifying unexported packages

To clearly observe the difference in encapsulation, try importing the public class `InternalMessage` in an unexported package.

Test code:

~~~java
package com.example.probe;

import com.example.greeter.internal.InternalMessage;

public class ClasspathProbe {
    public static void main(String[] args) {
        System.out.println(InternalMessage.value());
    }
}
~~~

### 6.1. Compiling and running on the classpath

~~~bash
javac -cp mods/com.example.greeter.jar -d cp-probe-out cp-probe-src/com/example/probe/ClasspathProbe.java
~~~

On Windows PowerShell:

~~~powershell
java -cp "cp-probe-out;mods/com.example.greeter.jar" com.example.probe.ClasspathProbe
~~~

On Linux or macOS:

~~~bash
java -cp "cp-probe-out:mods/com.example.greeter.jar" com.example.probe.ClasspathProbe
~~~

Stdout output:

~~~text
Internal package detail
~~~

The classpath allows the probe to use the public class in this package because `greeter`'s module descriptor is not enforced when the JAR is on the classpath. Standard Java access rules still apply.

### 6.2. Compiling the same code on the module path

Create a module descriptor for the probe:

~~~java
module com.example.probe {
    requires com.example.greeter;
}
~~~

Place `module-info.java` and `ClasspathProbe.java` in the source structure of module `com.example.probe`, then compile:

~~~bash
javac --module-path mods --module-source-path probe-module-src -d probe-module-out -m com.example.probe
~~~

The compiler rejects access to the `internal` package because module `greeter` does not export that package. The diagnostic looks like:

~~~text
error: package com.example.greeter.internal is not visible
(package com.example.greeter.internal is declared in module com.example.greeter, which does not export it)
~~~

If the package truly needs to be API, module `greeter` must expose it with `exports`. If it is an implementation detail, keep the package unexported and provide an appropriate public API.

Do not add `exports` merely to silence a compiler error. Exporting a package turns it into an API surface that other modules can depend on.

## 7. JARs without a module descriptor on both paths

A legacy library may not contain `module-info.class`.

The same JAR participates in runtime differently:

| JAR Location | How the module system handles it |
|---|---|
| Classpath | Classes belong to the class loader's unnamed module |
| Module path | JAR becomes a named automatic module |

### 7.1. Automatic-Module-Name

Library authors can add the `Automatic-Module-Name` attribute to the manifest:

~~~text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy
~~~

Package the library and inspect:

~~~bash
jar --create --file libs/legacy-utils.jar --manifest manifest.mf -C legacy-classes .
jar --describe-module --file libs/legacy-utils.jar
~~~

Illustrative output:

~~~text
No module descriptor found. Derived automatic module.

com.example.legacy automatic
requires java.base mandated
contains com.example.legacy
~~~

When the manifest contains `Automatic-Module-Name`, that value is used as the automatic module name. If this attribute is absent, the name is derived from the JAR file name and can change when the file name changes.

A named module can depend on an automatic module via `requires`:

~~~java
module com.example.autoapp {
    requires com.example.legacy;
}
~~~

Compile and run the consumer module with the JAR on the module path:

~~~bash
javac --module-path libs --module-source-path src-auto -d out-auto -m com.example.autoapp
java --module-path "libs;out-auto" -m com.example.autoapp/com.example.autoapp.Main
~~~

In the example above, the module path separator on Windows is a semicolon. On Linux or macOS, replace it with a colon.

An automatic module automatically exports its packages and reads observable modules in the configuration. It is a transitional mechanism for libraries without descriptors to join the module path. When possible, authors should migrate to an explicit named module to control `requires` and `exports` more clearly.

## 8. Differences in compatibility and choosing a path

| Scenario | Classpath | Module path |
|---|---|---|
| Legacy app without module-info.java | Runs directly in the traditional way | Requires modularizing the app or using appropriate modules |
| Library with module-info.class | Descriptor is not used on the classpath | Becomes a named module |
| Library without descriptor | Belongs to the unnamed module | Becomes an automatic module |
| Wanting to protect implementation packages | No module boundary for those packages | Can keep packages unexported |
| Wanting dependencies declared explicitly | No `requires` in classpath runtime | Use `requires` in the module descriptor |
| Incremental system migration | Supports unmodularized components | Can combine named modules with automatic modules |

### 8.1. When should you keep using the classpath?

The classpath remains appropriate when:

- The application or library does not yet need a module descriptor.
- Current tooling or deployment environments are classpath-based.
- Migrating a large system incrementally.
- Dependencies cannot yet be placed on the module path in the current setup.

### 8.2. When should you use the module path?

The module path is appropriate when:

- You want to declare dependencies explicitly via `requires`.
- You want to expose APIs via `exports` and keep internal packages unexported.
- You want to detect missing dependencies during module resolution.
- You want to package the runtime or application according to the module graph.
- You need JPMS service integration via `uses` and `provides`.

### 8.3. Combining classpath and module path during migration

An application might still need classpath libraries while part of the application is already a named module. However, a named module does not automatically read the unnamed module. If temporary integration is needed, you can grant readability at runtime:

~~~bash
java --add-reads com.example.app=ALL-UNNAMED --module-path mods -cp legacy-utils.jar -m com.example.app/com.example.app.Main
~~~

This option creates an additional read relationship from `com.example.app` to the unnamed module. It does not export packages of the named module and does not replace long-term dependency design.

When possible, move the dependency to the module path so it becomes a named module or automatic module, then declare `requires` using the actual module name.

## 9. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| ClassNotFoundException when running on classpath | Missing JAR or wrong classpath path | Check `-cp`, class name, and OS-specific separator |
| Module not found when running on module path | Module missing from module path or module name mismatch | Check module name with `jar --describe-module` and `--module-path` configuration |
| Package is not visible when compiling module | Source module does not export package or target module does not read source module | Check `exports` and `requires` |
| App works on classpath but fails when moving to module path | App relies on unexported packages or undeclared dependencies | Identify API packages, add required `requires`/`exports`, or adjust API usage |
| Same JAR has a different module name than expected | Automatic module gets its name from manifest or file name | Set a stable `Automatic-Module-Name` and inspect with `jar --describe-module` |
| Classpath works but module path cannot find dependency | Dependency was only added to classpath or is absent from module path | Put dependency on module path and declare appropriate `requires` |
| Module descriptor exists in JAR yet app still runs as classpath | JAR is being placed on the classpath | Inspect run command; use `--module-path` and `-m` to run a named module |

## 10. Verification workflow when migrating an application to JPMS

1. Identify the exact JARs and versions being run.
2. Use `jar --describe-module` to inspect module descriptors or automatic module names.
3. Run the current set of JARs on the classpath and record the results.
4. Put modular JARs on the module path, declare `requires`, and re-run the application.
5. Check which public packages need `exports`; keep implementation packages unexported if they do not need to be exposed.
6. For unmodularized libraries, check `Automatic-Module-Name` or the derived automatic module name.
7. Verify actual runtime dependencies; a JAR with a valid descriptor can still miss another dependency on the module path.
8. Run integration tests to detect reflection, service, or resource accesses that depend on class-loading behavior.
9. Remove the classpath or temporary compatibility options only after dependencies have been migrated and thoroughly tested.

## 11. Checklist

- [ ] Identified which JARs reside on the classpath and which reside on the module path.
- [ ] Inspected module descriptors using `jar --describe-module`.
- [ ] Understood that `module-info.class` does not create a named module when a JAR is on the classpath.
- [ ] Distinguished the unnamed module from automatic modules.
- [ ] Checked `Automatic-Module-Name` for unmodularized libraries.
- [ ] Verified `requires` and `exports` when running on the module path.
- [ ] Checked whether internal packages are unexpectedly accessed.
- [ ] Run the same artifacts on both paths when compatibility is needed.
- [ ] Verified dependencies and resources under the actual runtime configuration.

## 12. References

- [Java SE 26 — java command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): classpath, module path, and running modules options.
- [Java SE 26 — javac command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html): compiling modules and configuring the module path.
- [Java SE 26 — jar command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html): creating, listing, and describing modules in JARs.
- [Java Language Specification, Java SE 26 — Modules](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html): rules for module declarations, named modules, automatic modules, and unnamed modules.
- [Dev.java — Organizing Code into Modules](https://dev.java/learn/organizing/modules/): practical JPMS guide.