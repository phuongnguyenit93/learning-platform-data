# Limiting the Module Set and Adding Root Modules in JPMS

In the Java Platform Module System (JPMS), the JVM handles two separate questions: **which modules can be found** and **which modules are included in the module graph at startup**. The `--limit-modules` option restricts the set of observable modules. The `--add-modules` option adds root modules so the resolver starts resolving additional modules along with their dependencies.

Understanding this difference helps produce leaner module graphs, launch plugin or support modules not directly named in `requires`, and diagnose missing-module errors. Both options have been available since Java 9 and remain supported in current JDKs.

## 1. Observable Modules, Root Modules, and the Module Graph

Before using the two options, distinguish three concepts:

- **Observable module:** a module that the module finder can locate in the runtime image, module path, or corresponding module sources. A module must be observable before the resolver can select it.
- **Root module:** a module chosen as a starting point of the resolution process. When launching with `-m`, the specified application module is the initial root. `--add-modules` adds other roots.
- **Resolved module graph:** the set of modules placed by the resolver into the module layer, consisting of roots and their required dependencies. `requires` relationships are resolved along this graph.

For example, the application `com.acme.app` has `requires java.logging`. When running the application, `com.acme.app` is the initial root; the resolver proceeds to pull `java.logging` and its required dependencies into the graph. A module `com.acme.extra` may be found on the module path yet remain unresolved if it is not a root and is not pulled in by dependencies or service binding rules.

Conceptual graph:

```text
Initial root: com.acme.app
        |
        | requires java.logging
        v
   java.logging
        |
        v
    java.base

Module com.acme.extra may be observable on the module path
but is not resolved unless selected as a root.
```

`--limit-modules` adjusts the set of observable modules. `--add-modules` adjusts the set of root modules. Limiting a module within the observable set does not automatically turn it into a root.

## 2. Limiting the Module Set with `--limit-modules`

Syntax:

```shell
java --limit-modules module[,module...] <other options>
```

`--limit-modules` restricts the universe of observable modules to the listed modules together with their transitive dependencies. Necessary dependencies are still retained so the selected modules can function.

Example:

```shell
java --module-path mods \
     --limit-modules java.base,java.logging,com.acme.app,com.acme.extra \
     -m com.acme.app/com.acme.app.Main
```

In this example, the runtime considers only the stated set of modules and their dependencies. If `com.acme.app` needs `java.logging`, that dependency remains in the observable set. Modules not belonging to the limited set or their dependencies cannot be selected by the resolver in that run.

### Effects and Limitations

- Narrows the module universe observable by the application, helping uncover unexpected dependencies or test the application against a controlled set of modules.
- The list takes **module names**, separated by commas; not package names, JAR names, or directory paths.
- Custom modules must be locatable via `--module-path` or another valid module source. Simply naming a module in `--limit-modules` does not conjure that module.
- Transitive dependencies of listed modules are still included in the observable set, even when each dependency is not listed individually.
- A module excluded from the observable set cannot be re-added as a root via `--add-modules` in the same run.

`--limit-modules` does not edit `module-info.java`, does not alter module `requires` relationships, and does not delete JARs from disk. It is a configuration for the launch's module universe.

## 3. Adding Root Modules with `--add-modules`

Syntax:

```shell
java --add-modules module[,module...] <other options>
```

`--add-modules` instructs the resolver to add the specified modules to the root set alongside the initial root. From these roots, the resolver proceeds to resolve required dependencies.

For example, an application launches with `-m com.acme.app/com.acme.app.Main`, yet needs a support module `com.acme.extra` present on the module path even though the application does not declare `requires com.acme.extra`:

```shell
java --module-path mods \
     --add-modules com.acme.extra \
     -m com.acme.app/com.acme.app.Main
```

`com.acme.extra` is resolved as an additional root. This makes the module appear in the module layer, yet **does not automatically create a readability edge from `com.acme.app` to `com.acme.extra`**. If source code in `com.acme.app` needs to import public types from `com.acme.extra`, the application module must still declare `requires com.acme.extra;` in `module-info.java` (or use another suitable access mechanism).

### Special Names

`--add-modules` supports the following special values:

| Value | Meaning |
|---|---|
| `ALL-DEFAULT` | All observable modules that export at least one package in an unqualified manner. |
| `ALL-SYSTEM` | All observable system modules. |
| `ALL-MODULE-PATH` | All modules found on the module path. |

Example:

```shell
java --module-path mods --add-modules ALL-MODULE-PATH -m com.acme.app/com.acme.app.Main
```

This command adds all modules on the module path as roots. It is useful when you need to bring many plugin or extension modules into the graph, though it can make the graph significantly larger. When only a few modules are needed, naming them explicitly keeps control of the root set clear.

`ALL-DEFAULT`, `ALL-SYSTEM`, and `ALL-MODULE-PATH` are values for `--add-modules`; do not use them as normal module names in `module-info.java`.

## 4. Combining `--limit-modules` and `--add-modules`

Both options can be used together:

```shell
java --module-path mods \
     --limit-modules java.base,java.logging,com.acme.app,com.acme.extra \
     --add-modules com.acme.extra \
     -m com.acme.app/com.acme.app.Main
```

Order of reasoning:

1. `--limit-modules` defines the observable module universe.
2. The module specified by `-m` is the initial root.
3. `--add-modules` adds `com.acme.extra` as an additional root, provided that module remains observable and locatable.
4. The resolver resolves the roots along with required dependencies to construct the module graph.

If `com.acme.extra` is not in the observable set after applying the limit, or is absent from the module path, the resolver cannot add it as a root and the application will fail during module layer initialization.

## 5. Runnable Example: Limiting the Module Universe and Adding a Root

The example has two independent modules:

- `com.acme.app` is the main application and declares `requires java.logging`.
- `com.acme.extra` is an extension module, not directly required by `com.acme.app`.

Source structure:

```text
workspace/
└── src/
    ├── com.acme.app/
    │   ├── module-info.java
    │   └── com/acme/app/Main.java
    └── com.acme.extra/
        ├── module-info.java
        └── com/acme/extra/Extra.java
```

**Application module — `src/com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires java.logging;
}
```

**Runner class — `src/com.acme.app/com/acme/app/Main.java`:**

```java
package com.acme.app;

import java.util.logging.Level;
import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName()).setLevel(Level.OFF);

        boolean extraResolved =
                ModuleLayer.boot().findModule("com.acme.extra").isPresent();

        System.out.println("com.acme.extra resolved: " + extraResolved);
    }
}
```

**Extension module — `src/com.acme.extra/module-info.java`:**

```java
module com.acme.extra {
    exports com.acme.extra;
}
```

**Extension module class — `src/com.acme.extra/com/acme/extra/Extra.java`:**

```java
package com.acme.extra;

public final class Extra {
    private Extra() {
    }

    public static String name() {
        return "extra";
    }
}
```

### Compile

Run from the `workspace/` directory using JDK 17 or later:

```shell
javac --module-source-path src -d out -m com.acme.app,com.acme.extra
```

This command compiles both modules into `out/`. `com.acme.app` has a dependency on `java.logging`; `com.acme.extra` is not a dependency of the application.

### Running When Only Limiting the Observable Set

```shell
java --module-path out \
     --limit-modules java.base,java.logging,com.acme.app,com.acme.extra \
     -m com.acme.app/com.acme.app.Main
```

Stdout:

```text
com.acme.extra resolved: false
```

`com.acme.extra` is in the observable set because it was named in `--limit-modules`, yet it is not a root and is not pulled in by dependencies of `com.acme.app`. Therefore, this module is not yet in the boot layer.

### Running When Adding the Extension Module as a Root

```shell
java --module-path out \
     --limit-modules java.base,java.logging,com.acme.app,com.acme.extra \
     --add-modules com.acme.extra \
     -m com.acme.app/com.acme.app.Main
```

Stdout:

```text
com.acme.extra resolved: true
```

In this run, `com.acme.extra` is an additional root, so it appears in `ModuleLayer.boot()`. The application still does not have readability to package `com.acme.extra`; the example only checks whether the module has been resolved.

The example was compiled and run on JDK 24.0.2. The same observable set produces `false` without adding a root and `true` when using `--add-modules com.acme.extra`.

## 6. Inspecting the Module Universe and Module Graph

Useful diagnostic options:

| Command | Purpose |
|---|---|
| `java --list-modules` | Lists observable modules and exits. |
| `java --show-module-resolution ...` | Prints resolver information about roots and resolved dependencies at startup. |
| `java --module-path mods --describe-module com.acme.extra` | Displays the descriptor, exported packages, and dependencies of a module. |
| `java --validate-modules` | Checks consistency of observable modules and exits. |
| `java --dry-run ...` | Creates the VM and loads the main class without executing the `main` method body; useful for checking startup configuration. |

Example:

```shell
java --module-path out \
     --limit-modules java.base,java.logging,com.acme.app,com.acme.extra \
     --list-modules
```

`--list-modules` tells you which modules are observable. It does not assert that every listed module has been resolved into the boot layer. To inspect the actual graph, use `--show-module-resolution` or query `ModuleLayer.boot()` as in the previous example.

## 7. Common Errors

| Error or Misconception | Result | Resolution |
|---|---|---|
| Thinking `--limit-modules` automatically resolves every module in the list. | A module may be observable yet not in the module graph. | Add required modules with `--add-modules` or declare `requires`. |
| Using `--add-modules` for a non-observable module. | The resolver cannot find the module or cannot create the boot layer. | Ensure the module is on the module path and not excluded by `--limit-modules`. |
| Thinking `--add-modules` automatically grants the application permission to read the module. | Application code cannot import or access the module's types just because it was resolved. | Declare `requires` if the application needs readability to that module. |
| Omitting a dependency in `--limit-modules` and thinking the dependency will be excluded. | Necessary transitive dependencies can still appear in the observable universe. | Understand that the option keeps the listed modules along with their dependencies. |
| Using `ALL-MODULE-PATH` when only one plugin module is needed. | Many unnecessary modules become roots. | Use explicit module names to control the graph. |
| Confusing `--list-modules` with the list of resolved modules. | Misdiagnosis because observable modules are not necessarily roots. | Use `--show-module-resolution` or `ModuleLayer.boot().findModule(...)`. |
| Assuming `--limit-modules` shrinks the installed JDK. | The runtime image size does not change. | If a custom runtime image is needed, use `jlink` and specify root modules for the image. |

## 8. Usage Checklist

- Identify the launching application module and default roots before adding modules.
- Use `--limit-modules` to restrict the module universe to required modules along with their dependencies.
- Ensure any module you want to add as a root remains observable and locatable on the module path.
- Use `--add-modules` for modules that need to be resolved even though they are not pulled in via `requires`.
- Use `ALL-MODULE-PATH`, `ALL-SYSTEM`, or `ALL-DEFAULT` only when the entire corresponding group is truly needed.
- Remember that an added root does not automatically create a readability edge; declare `requires` if code needs to read the module's API.
- Verify the observable set with `--list-modules` and the actual graph with `--show-module-resolution` or `ModuleLayer.boot()`.
- Test with the exact module path and limits intended for deployment to catch missing dependencies.

## References

- [Java Launcher — `--add-modules`, `--limit-modules` and module options (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Java Language Specification — Module Declarations and Dependences (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html)
- [Java Platform Module System — `ModuleLayer` API (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ModuleLayer.html)
- [The `javac` Command — Module Source Path (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)