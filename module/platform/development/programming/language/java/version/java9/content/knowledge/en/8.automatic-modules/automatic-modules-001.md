# JARs on the Class Path and the Unnamed Module

## Objective

In the Java Platform Module System (JPMS), a JAR placed on the **class path** is loaded as code belonging to the **unnamed module** of the corresponding class loader. That JAR does not become a named module simply because the application also uses JPMS or because the JAR has a name similar to a module.

Understanding this boundary helps you choose the right way to run legacy Java applications, integrate non-modular libraries, and migrate gradually to named modules. This article focuses on behavior still supported in modern JDKs.

## 1. What is the class path?

The class path is the list of directories and JARs where the compiler or JVM searches for Java classes. Commonly used options:

- `javac --class-path` or `javac -cp`: specifies where to find classes/JARs when compiling.
- `java --class-path` or `java -cp`: specifies where to find classes/JARs when running.
- `-classpath` is the full-form equivalent of `-cp`.

For example, an application can be compiled and run using the class path as follows:

```powershell
javac -cp lib/greeter.jar -d app-classes app-src/com/example/app/Main.java
java -cp "app-classes;lib/greeter.jar" com.example.app.Main
```

On Windows, the separator between class path entries is the semicolon `;`. On Linux and macOS, use the colon `:`:

```bash
java -cp "app-classes:lib/greeter.jar" com.example.app.Main
```

Each entry can be a directory containing `.class` files or a JAR. The JVM uses a class loader to find classes when the application needs to load them. If a class is present at compile time but the corresponding JAR or directory is missing at runtime, the application may encounter `NoClassDefFoundError`; explicit class-loading calls may also throw `ClassNotFoundException`.

## 2. How is the unnamed module formed?

JPMS assigns classes loaded by a class loader to a corresponding module. For code loaded from the class path, the classes belong to the **unnamed module** associated with that class loader.

Key characteristics:

- The unnamed module has no module name and has no `module-info.java` to declare `requires`, `exports`, or `opens`.
- Class-path classes loaded by the same class loader belong to that loader's unnamed module. A different class loader has its own unnamed module.
- The unnamed module is considered to read all resolved modules in the runtime configuration; its packages are exported and opened according to the unnamed module rules.
- For a typical class-path application, the `Main` class usually belongs to the unnamed module of the application class loader.

This can be observed directly via the `Class.getModule()` API: `Module.isNamed()` returns `false` and `Module.getName()` returns `null` for an unnamed module.

## 3. A JAR on the class path vs. a JAR on the module path

The location of a JAR determines how JPMS treats it:

| JAR Location | How the JVM Classifies It | How Dependencies Are Declared |
|---|---|---|
| `--class-path` | Classes belong to the class loader's unnamed module | No module name to write in `requires` |
| `--module-path`, JAR with `module-info.class` | Explicit named module | `requires module.name;` |
| `--module-path`, JAR without module descriptor | Automatic module | Can use the automatic module name in `requires` |

A non-modular JAR placed on the module path can be treated by JPMS as an **automatic module**. Its name is taken from the `Automatic-Module-Name` attribute in the manifest if present; otherwise, the name is derived from the JAR file name according to module naming rules. An automatic module has a name, exports its packages, and reads other named modules. This serves as a bridge for migrating legacy libraries.

If that same JAR is placed on the class path, its classes still belong to the unnamed module. The JAR is not automatically converted into an automatic module. Therefore, `requires` in a module descriptor cannot directly reference a JAR that is only on the class path.

## 4. Complete runnable example: a JAR library on the class path

The following example creates a library without `module-info.java`, packages it into a JAR, and calls it from a class-path application. Both the application and the library belong to the unnamed module of the application class loader.

Project structure:

```text
project/
├── lib-src/
│   └── com/example/greeter/Greeter.java
├── lib-classes/
├── lib/
│   └── greeter.jar
├── app-src/
│   └── com/example/app/Main.java
└── app-classes/
```

**Library — `lib-src/com/example/greeter/Greeter.java`**

```java
package com.example.greeter;

public final class Greeter {
    private Greeter() {}

    public static String message() {
        return "Hello from a class-path JAR";
    }
}
```

**Application — `app-src/com/example/app/Main.java`**

```java
package com.example.app;

import com.example.greeter.Greeter;

public class Main {
    public static void main(String[] args) {
        System.out.println(Greeter.message());
        System.out.println("moduleName=" + Main.class.getModule().getName());
        System.out.println("isNamed=" + Main.class.getModule().isNamed());
    }
}
```

On Windows PowerShell, run from the `project` directory:

```powershell
New-Item -ItemType Directory -Force lib-classes, lib, app-classes
javac -d lib-classes lib-src/com/example/greeter/Greeter.java
jar --create --file lib/greeter.jar -C lib-classes .
javac -cp lib/greeter.jar -d app-classes app-src/com/example/app/Main.java
java -cp "app-classes;lib/greeter.jar" com.example.app.Main
```

On Linux or macOS, you can create the directories with `mkdir -p lib-classes lib app-classes`. The compilation and packaging commands remain the same; the run command replaces the class path separator with `:`:

```bash
java -cp "app-classes:lib/greeter.jar" com.example.app.Main
```

Stdout:

```text
Hello from a class-path JAR
moduleName=null
isNamed=false
```

The output confirms that the `Main` class is loaded in the unnamed module: the module name is `null`, and `isNamed()` returns `false`. The `Greeter` library is found via the JAR on the class path.

## 5. Class-path application using a named module's API

The unnamed module can read named modules that have been resolved in the runtime configuration. If a class-path application needs to use a module on the module path, that module must be included in the root modules at startup if it is not already required by another module. Use `--add-modules` to request resolution of that module.

For example, an API module with descriptor:

```java
module com.example.api {
    exports com.example.api;
}
```

The `com.example.api` package must be exported without restriction (or to the receiving module). A class-path application can call `public` types in the exported package:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println(com.example.api.Greeting.message());
        System.out.println("unnamed=" + !Main.class.getModule().isNamed());
    }
}
```

Assuming the module is compiled into `mods` and the application classes into `app-classes`, the run command is:

```bash
java --module-path mods --add-modules com.example.api -cp app-classes com.example.app.Main
```

This is a convenient direction of interaction when keeping a legacy application on the class path while wanting to use modularized APIs. The unnamed module can read resolved named modules; the named module's packages must still be properly exported.

## 6. Named module using a JAR on the class path

The reverse direction has different rules. Named modules **do not automatically read the unnamed module**, so a named module cannot simply write `requires` to depend on a JAR sitting on the class path.

During a compatibility phase, you can add a read relationship using the option:

```text
--add-reads com.example.app=ALL-UNNAMED
```

`ALL-UNNAMED` is a special target of the `--add-reads` option, representing unnamed modules. For example, the application's descriptor can still be:

```java
module com.example.app {
}
```

Suppose `Main.java` in module `com.example.app` calls `com.example.greeter.Greeter` from `lib/greeter.jar`. Compile on Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force out
javac --module-source-path src --class-path lib/greeter.jar --add-reads com.example.app=ALL-UNNAMED -d out -m com.example.app
```

Run the application:

```powershell
java --module-path out --class-path lib/greeter.jar --add-reads com.example.app=ALL-UNNAMED -m com.example.app/com.example.app.Main
```

On Linux or macOS, the directory creation command is `mkdir -p out`; the remaining `javac` and `java` options are the same.

With `--add-reads`, the example runs successfully and outputs:

```text
Hello from a class-path JAR
moduleName=com.example.app
isNamed=true
```

If `--add-reads` is omitted, module `com.example.app` does not read the unnamed module containing `Greeter`; accessing the class at runtime may fail with an `IllegalAccessError` stating that the calling module does not read the unnamed module. This option only adds a readability relationship. It does not turn the JAR into a named module, does not automatically provide missing classes, and does not replace package exports.

`--add-reads ...=ALL-UNNAMED` is appropriate as an intentional compatibility bridge. For new modular applications, dependencies should be moved to named modules or automatic modules on the module path so that dependencies are clearly declared and controlled.

## 7. Automatic modules as a transitional option for legacy JARs

If a library does not yet have `module-info.java`, you can place the JAR on the module path so JPMS creates an automatic module. Then a named application module can declare `requires` on the automatic module name instead of depending on the unnamed module.

For example, the library's manifest can specify a stable name:

```text
Automatic-Module-Name: com.example.greeter
```

The application module then declares:

```java
module com.example.app {
    requires com.example.greeter;
}
```

Place `greeter.jar` on `--module-path` so it is resolved as an automatic module. Use `jar --describe-module --file lib/greeter.jar` to inspect the module name recognized by the JDK.

Automatic modules enable incremental migration, though they remain a bridge: they export all packages and read other named modules. When the library can be modified, it is best to provide an explicit module descriptor defining exported APIs and required dependencies. Do not confuse an automatic module with an unnamed module: an automatic module has a name and can be referenced by `requires`; an unnamed module has no name to declare in a descriptor.

## 8. Common errors

- **`ClassNotFoundException` or `NoClassDefFoundError`:** verify that the JAR is on the runtime class path, the path is correct, and the class exists inside the JAR.
- **`module not found`:** if the error occurs when resolving `requires`, check the module path and module name. A JAR only on the class path does not satisfy a named `requires`.
- **`IllegalAccessError` between a named and an unnamed module:** check whether the calling module needs to read the class path. In compatibility scenarios, use `--add-reads module.name=ALL-UNNAMED` in both compile and runtime configurations.
- **Package not accessible:** verify whether the named module's package is exported. `--add-reads` does not automatically export packages.
- **Works on development machine but fails on deployment:** compare the class path/module path of build and run commands; do not assume compile-time dependencies are automatically present at runtime.
- **Two versions of the same class or library:** remove duplicate JARs and control class-path ordering. The class path does not provide explicit module boundaries to isolate versions and packages.
- **JAR works on the class path but cannot be used in `requires`:** check whether the JAR is on the class path or module path. To use it as a module, move the JAR to the module path and verify its automatic module name or descriptor.

## 9. Path to migrating legacy applications to JPMS

1. **Inventory dependencies.** Record JARs, versions, packages used, and libraries that have module descriptors.
2. **Keep the application running stably on the class path first.** Verify the build/runtime class path and eliminate duplicate JARs.
3. **Try placing legacy libraries on the module path.** Check automatic module names using `jar --describe-module`; set a stable name via `Automatic-Module-Name` if you publish the library.
4. **Modularize incrementally.** Create module descriptors, declare `requires`, and export only the APIs actually needed.
5. **Reduce temporary bridges.** Evaluate and remove `--add-reads ...=ALL-UNNAMED` once dependencies have become named modules.
6. **Test both build and runtime.** Run on the exact target JDK, testing the module path, class path, service loading, and real execution paths.

You do not need to migrate the entire system at once. Part of the application can remain on the class path while some libraries are already named modules, provided the module path contains the required modules and API packages are properly exported.

## Comparison summary

| Question | JAR on the class path | JAR on the module path |
|---|---|---|
| Which module does it belong to? | Unnamed module of the class loader | Named or automatic module |
| Does it have a name for `requires`? | No | Yes |
| Is `module-info.java` used for resolution? | No | Yes if it is an explicit module; an automatic module is derived for a JAR without a descriptor |
| Can a named module read it by default? | No | According to module relationships and automatic/explicit module rules |
| Best suited for | Legacy class-path applications and libraries | Modular applications and libraries migrating to JPMS |

## References

1. [Java Language Specification, Java SE 24 — Unnamed Modules](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.7.5), unnamed module rules and readability.
2. [Java Platform Module System — ModuleFinder](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/module/ModuleFinder.html), finding modules from the module path.
3. [Java SE 24 API — Module](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Module.html), API for checking module name, named/unnamed status, and module relationships.
4. [The java Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), `--class-path`, `--module-path`, `--add-modules`, and `--add-reads` options.
5. [The javac Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html), class path, module path, and module source path options.
6. [The jar Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html), creating JARs and inspecting module descriptors.