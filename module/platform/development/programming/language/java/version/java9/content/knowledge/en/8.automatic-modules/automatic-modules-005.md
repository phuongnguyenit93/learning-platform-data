# Relationship Between Named Modules and Code on the Class Path

## 1. The big picture

Starting in Java 9, the Java Platform Module System (JPMS) distinguishes between code organized into **named modules** and code running under the traditional class path model.

When running a modular application, classes on the class path belong to the **unnamed module** of the class loader that loaded them. The unnamed module has no module name to declare in `module-info.java`. It is how JPMS represents code that still uses the class path.

Access in the two directions between named modules and the class path is asymmetric:

- Code on the class path belongs to the unnamed module and can read resolved named modules. This code can access public types in packages that a named module has exported.
- Named modules do not read the unnamed module by default. Therefore, code in a named module cannot directly import and use types located in a library that is only on the class path.
- You can temporarily add a readability relationship from a named module to the unnamed module using the `--add-reads` option.
- A JAR without `module-info.class` placed on the module path can become an **automatic module**. An automatic module is a named module with an automatic descriptor, not an unnamed module.

These are essential rules when migrating an application from the class path to JPMS or when a system must combine modular code with legacy libraries.

## 2. What is the unnamed module?

Every class loader has a corresponding unnamed module. Classes that the class loader loads from the class path belong to its unnamed module.

Key characteristics:

- The unnamed module has no module name.
- It has no `module-info.java` file or explicit module descriptor.
- You cannot write `requires unnamed` in a module descriptor, because the unnamed module has no name to reference.
- The unnamed module reads named modules.
- Packages of the unnamed module are exported, so code in other modules can access their public types if an appropriate readability relationship exists.
- Classes on the class path are still subject to standard Java access rules such as `public`, `protected`, package-private, and `private`.

If an application uses multiple class loaders, each class loader has its own unnamed module. Thus, two sets of classes both coming from the class path but loaded by two different class loaders do not necessarily belong to the same unnamed module.

## 3. Access relationships between the two models

| Access Direction | Default | Main Conditions |
|---|---|---|
| Class path / unnamed module → named module | Allowed | The named module must be resolved; the package to use must be exported |
| Named module → class path / unnamed module | Disallowed | Must add readability via `--add-reads` or use an appropriate bridge module |
| Named module → automatic module on module path | Allowed | The named module declares `requires` on the automatic module name |
| Class path → unexported package of named module | Disallowed | Can temporarily expand exports with `--add-exports` |
| Deep reflection into non-public members | Not by default | Requires package openness via `opens` or appropriate `--add-opens` |

Three concepts should not be confused:

- **Readability:** whether the current module has permission to read the other module in the module graph.
- **Exports:** whether a package is exposed so other modules can access its public types.
- **Opens:** whether a package is opened for reflection, particularly deep reflection.

Having readability does not automatically make all packages public. A package must still be exported for regular access.

## 4. First direction: class path using a named module's API

The unnamed module reads named modules in the runtime environment. Therefore, code on the class path can use the public API of a named module if the package containing that API has been exported.

There are two conditions:

1. The named module must be present on the module path and resolved.
2. The package containing the API must be exported in the module descriptor.

### 4.1. The API module

Structure:

~~~text
src/
└── com.example.api/
    ├── module-info.java
    └── com/example/api/Greeting.java
~~~

File `src/com.example.api/module-info.java`:

~~~java
module com.example.api {
    exports com.example.api;
}
~~~

File `src/com.example.api/com/example/api/Greeting.java`:

~~~java
package com.example.api;

public final class Greeting {
    public static String message() {
        return "named API";
    }
}
~~~

Compile the module:

~~~bash
javac --release 17 --module-source-path src -d mods -m com.example.api
~~~

After this command, the directory `mods/com.example.api` contains `module-info.class` and `Greeting.class`.

### 4.2. Program on the class path

File `cp-src/com/example/client/Main.java`:

~~~java
package com.example.client;

import com.example.api.Greeting;

public class Main {
    public static void main(String[] args) {
        System.out.println("classpath -> " + Greeting.message());
    }
}
~~~

Compile the class-path code and tell `javac` which named module must be resolved:

~~~bash
javac --release 17 --module-path mods --add-modules com.example.api -d cp-out cp-src/com/example/client/Main.java
~~~

Run the application:

~~~bash
java --module-path mods --add-modules com.example.api --class-path cp-out com.example.client.Main
~~~

Output:

~~~text
classpath -> named API
~~~

In the example:

- `com.example.api` is a named module.
- `com.example.client.Main` belongs to the unnamed module because it is run from the class path.
- `--add-modules com.example.api` adds the API module to the root set so it is resolved.
- `exports com.example.api` allows class-path code to access the public type `Greeting`.

If the API package is not exported, the class path cannot use public types in that package through normal access, even though the module is present on the module path.

## 5. Second direction: named module using code on the class path

By default, a named module does not read the unnamed module. Suppose a legacy library `legacy.jar` sits on the class path:

~~~text
legacy.jar
└── com/example/legacy/LegacyHelper.class
~~~

A named module cannot declare:

~~~java
module com.example.app {
    requires unnamed;
}
~~~

This syntax is invalid because the unnamed module has no name. If the named module directly imports `com.example.legacy.LegacyHelper`, `javac` cannot resolve that package to a dependency readable by the module.

To support a migration step, you can add readability using `--add-reads`.

### 5.1. Class-path library source

File `legacy-src/com/example/legacy/LegacyHelper.java`:

~~~java
package com.example.legacy;

public final class LegacyHelper {
    public static String value() {
        return "classpath library";
    }
}
~~~

Compile and package the library:

~~~bash
javac --release 17 -d legacy-out legacy-src/com/example/legacy/LegacyHelper.java
jar --create --file legacy.jar -C legacy-out .
~~~

### 5.2. Named module calling the class-path library

File `named-src/com.example.named/module-info.java`:

~~~java
module com.example.named {
}
~~~

File `named-src/com.example.named/com/example/named/Main.java`:

~~~java
package com.example.named;

public final class Main {
    public static void main(String[] args) {
        System.out.println(com.example.legacy.LegacyHelper.value());
    }
}
~~~

Compile with `--add-reads`:

~~~bash
javac --release 17 --class-path legacy.jar --module-source-path named-src --add-reads com.example.named=ALL-UNNAMED -d named-out -m com.example.named
~~~

Run with the same readability relationship:

~~~bash
java --class-path legacy.jar --module-path named-out --add-reads com.example.named=ALL-UNNAMED -m com.example.named/com.example.named.Main
~~~

Output:

~~~text
classpath library
~~~

`ALL-UNNAMED` designates all unnamed modules. This option creates an additional readability relationship for the specified named module.

You must pass `--add-reads` at both compile time and runtime:

- At compile time, `javac` needs to know the named module is allowed to read types in the unnamed module.
- At runtime, the JVM needs the same readability relationship to enforce module access checks.

If added at only one phase, the application may fail to compile or fail to launch in the other phase.

### 5.3. When to use `--add-reads`?

`--add-reads` is a compatibility measure when migrating legacy applications. It does not modify the module descriptor and does not turn a class-path library into a named module.

Keep the scope limited:

~~~bash
--add-reads com.example.named=ALL-UNNAMED
~~~

This option applies to all unnamed modules. If the system uses multiple class loaders, understand that `ALL-UNNAMED` has a broader scope than a single library or a specific class loader.

When possible, move dependencies to modular JARs or automatic modules so that the named module can declare dependencies explicitly via `requires`.

## 6. Distinguishing class path from automatic modules

A JAR without `module-info.class` can participate in two different models depending on placement:

| JAR Location | How JPMS Treats It |
|---|---|
| On the class path | Classes belong to the class loader's unnamed module |
| On the module path | Can be treated as an automatic module |

An automatic module is a named module with an automatically synthesized descriptor:

- Has a module name.
- Can be required by other named modules using `requires`.
- Name can be specified via the `Automatic-Module-Name` manifest attribute or derived from the JAR name.
- Automatically exports its packages.
- Has broad readability to other modules according to automatic module rules.

Automatic modules are useful when placing a legacy library on the module path before the library has an explicit module descriptor.

### 6.1. Example using an automatic module

Suppose `legacy.jar` has neither `module-info.class` nor `Automatic-Module-Name`. With the file name `legacy.jar`, the JDK can derive the automatic module name `legacy`.

A named module can declare:

~~~java
module com.example.app {
    requires legacy;
}
~~~

Compile:

~~~bash
javac --release 17 --module-path legacy.jar --module-source-path src -d out -m com.example.app
~~~

Run on Windows:

~~~powershell
java --module-path "legacy.jar;out" -m com.example.app/com.example.app.Main
~~~

On Linux or macOS, the module path separator is a colon:

~~~bash
java --module-path legacy.jar:out -m com.example.app/com.example.app.Main
~~~

For long-term projects, set a stable `Automatic-Module-Name` attribute in the library's manifest rather than relying on the derived JAR file name. Once the library supports JPMS fully, an explicit module descriptor provides better control over dependencies and package exports.

**An automatic module is not an unnamed module.** A JAR on the class path belongs to the unnamed module; that same JAR on the module path can become an automatic module.

## 7. Options for expanding access permissions

Three common options solve three different problems:

| Option | Effect | Use Case |
|---|---|---|
| `--add-reads` | Adds a readability relationship | A named module needs to read the unnamed module or another module |
| `--add-exports` | Exports an additional package to a target module | Code needs access to public types in an otherwise unexported package |
| `--add-opens` | Opens a package for reflection at runtime | A framework needs deep reflection into non-public members |

Example opening an internal package to the class path:

~~~bash
--add-exports com.example.api/com.example.api.internal=ALL-UNNAMED
~~~

This option can be used in `javac` and `java` to allow code in the unnamed module to access public types in the specified package.

Example opening a package for reflection:

~~~bash
--add-opens com.example.api/com.example.api.internal=ALL-UNNAMED
~~~

`--add-opens` is a runtime option for reflection. It does not allow importing the package at compile time and does not replace `--add-reads`.

Do not use these options to expose all internals of an application unnecessarily. They are configuration adjustments useful for integration or migration, but they can weaken JPMS encapsulation boundaries.

## 8. Diagram for choosing an integration model

~~~text
Legacy library / code
       |
       v
Placed on class path?
       |
       +-- Yes --> Belongs to unnamed module
       |             |
       |             +-- Classpath client calling named API:
       |             |      named module resolved
       |             |      + exported package
       |             |
       |             +-- Named module calling classpath:
       |                    needs --add-reads ...=ALL-UNNAMED
       |
       +-- No, placed on module path
                     |
                     +-- Has module-info.class:
                     |      explicit named module
                     |
                     +-- No module-info.class:
                            automatic module
~~~

The diagram emphasizes that JAR deployment location determines which module the classes belong to. Merely switching from class path to module path can alter how JPMS resolves dependencies and checks access.

## 9. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| Classpath code cannot find named module | Module has not been resolved | Add the module to the module path and use `--add-modules` if needed |
| Classpath code cannot access API | API package is not exported | Export the required package in the module descriptor |
| Named module cannot import class on class path | Named module does not read unnamed module by default | Add `--add-reads module=ALL-UNNAMED` at compile and runtime during migration |
| `requires unnamed` is invalid | Unnamed module has no name | Use `--add-reads` or move the dependency to an automatic/named module |
| Added `--add-exports` but still lacks readability | Confusing export with a read edge | Verify both readability and exports; use `--add-reads` when a named module must read the unnamed module |
| Used `--add-opens` to fix an import error | Confusing reflection with source-code access | Use appropriate exports/readability; `opens` only serves reflection |
| JAR works on class path but fails to resolve on module path | Automatic module name or dependencies differ from expectations | Check `jar --describe-module`, manifest, and module name |
| Program runs in IDE but fails on deployment | IDE and run command configure class path/module path differently | Inspect compile, runtime, module path, and extra options |
| Multiple class loaders have different unnamed modules | Assuming all class-path classes belong to one module | Inspect actual class loaders and `ALL-UNNAMED` scope |

## 10. Principles for migrating legacy applications to JPMS

- Identify which libraries remain on the class path and which modules already have descriptors.
- Prioritize defining clear public APIs in named modules and exporting the right packages.
- Allow class-path code to call named APIs during migration by resolving the appropriate modules.
- If a named module must call a library that stays on the class path, treat `--add-reads` as temporary and limit its scope.
- If a legacy library can be placed on the module path, consider using an automatic module and declaring explicit `requires`.
- When you control a library, add a module descriptor to define dependencies and exports accurately.
- Use `--add-exports` only for internal packages strictly needed for integration; avoid depending on unsupported packages.
- Use `--add-opens` only when a framework needs deep reflection and no suitable public API exists.
- Test both compile-time and runtime using the exact deployment command.
- Remove unneeded `--add-reads`, `--add-exports`, or `--add-opens` options once migration is complete.

## 11. Verification checklist

- Identify whether classes reside on the class path or module path.
- Identify the class loader and unnamed module owning class-path classes.
- Verify whether named modules have been resolved.
- Check whether API packages are exported.
- If a named module calls the class path, check readability and the `--add-reads` option.
- Distinguish JARs on the class path from automatic modules on the module path.
- Use `jar --describe-module` to inspect descriptors or automatic module names.
- Verify `--add-exports` and `--add-opens` are used for their intended purposes.
- Re-run both `javac` and `java` commands in the actual deployment environment.

## 12. References

- [Java Language Specification — Unnamed Modules](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.7.5) — rules on unnamed modules.
- [Java Language Specification — Automatic Modules](https://docs.oracle.com/javase/specs/jls/se24/html/jls-7.html#jls-7.7.6) — rules on automatic modules.
- [Java Compiler — javac](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — `--add-reads`, `--add-exports`, module path, and module source path.
- [Java Launcher — java](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — runtime options for the module graph and access permissions.