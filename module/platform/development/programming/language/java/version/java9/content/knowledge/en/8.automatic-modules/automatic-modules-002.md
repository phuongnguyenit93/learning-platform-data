# JARs Without a Module Descriptor on the Module Path in Java

A JAR that does not contain `module-info.class` but is placed on the **module path** is treated by JPMS as an **automatic module**. The JVM and Java tools synthesize an implicit module descriptor from the JAR name or the `Automatic-Module-Name` attribute in the manifest. As a result, an application using named modules can declare `requires` on a legacy library without modifying the JAR itself.

An important distinction to make from the start: the same JAR placed on the **classpath** belongs to the unnamed module, not an automatic module. Where the JAR is loaded from determines how JPMS views it.

## 1. How is a JAR without a descriptor handled?

JPMS can encounter three kinds of libraries:

| JAR Kind | Location | How Java Views It |
|---|---|---|
| Explicit modular JAR | Module path | Has a real module descriptor, usually `module-info.class`. |
| JAR without a descriptor | Module path | Automatic module; the descriptor is derived when finding modules. |
| JAR without a descriptor | Classpath | Classes belong to the class loader's unnamed module; no automatic module name to use in `requires`. |

An automatic module is a transitional mechanism that allows unmodularized libraries to participate in the module graph. The JAR retains its existing bytecode content; the module descriptor is derived when Java tools discover the JAR on the module path.

`Automatic-Module-Name` in the manifest only provides a stable module name. This attribute is not `module-info.class` and does not turn the JAR into an explicit module.

## 2. Name of an automatic module

JPMS determines the name in priority order:

1. If the manifest has the `Automatic-Module-Name` attribute, use that value as the module name.
2. If this attribute is absent, derive the name from the JAR file name.

### Using `Automatic-Module-Name`

Example library manifest:

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.acme.legacy

```

With a JAR named `legacy-greeting-2.4.1.jar`, the module name remains `com.acme.legacy`, independent of the file name. Library publishers should keep this name stable across releases so applications do not have to change `requires` when the JAR is renamed or upgraded.

The attribute value must be a valid module name using Java identifier components separated by dots. Avoid generic names that can easily collide with other libraries.

### Deriving the name from the file name

If the manifest does not have `Automatic-Module-Name`, Java tools derive the name from the JAR file name. Main rules:

- Remove the `.jar` extension.
- Identify a trailing version suffix and separate the version from the module name.
- Replace non-alphanumeric characters with dots.
- Collapse consecutive dots into a single dot and strip leading/trailing dots.

Examples:

| JAR Name | Derived Automatic Module Name |
|---|---|
| `legacy-greeting-2.4.1.jar` | `legacy.greeting` |
| `http-client-5.3.jar` | `http.client` |
| `acme-json.jar` | `acme.json` |

You should not rely long-term on a file-derived name. Changing artifact naming conventions can change the module name, causing `requires` directives to stop matching. For libraries you publish, declare `Automatic-Module-Name` even before adding a real descriptor.

## 3. Characteristics of an automatic module

An automatic module allows a legacy library to participate in the module graph without modifying source code. However, the derived descriptor has broader characteristics than an explicit module:

- **The JAR's packages are exported.** Other modules with appropriate readability can access `public` types in the automatic module's packages. The JAR lacks `module-info.class` to restrict which packages are exported.
- **An automatic module can read other modules in the module universe.** This allows legacy libraries to continue working when their dependencies are placed on the module path, even though the legacy JAR does not declare individual `requires`.
- **Named module consumers still need `requires`.** To import and use types in an automatic module, the consuming module must declare the automatic module's name in `module-info.java`.
- **No fine-grained API boundaries.** The JAR does not yet declare `exports`, `opens`, `uses`, `provides`, or explicit dependencies via its own module descriptor.
- **Does not automatically become a root just by being on the module path.** The module must be pulled into the module graph via dependencies or explicitly selected as a root, for example with `--add-modules ALL-MODULE-PATH`.

Exporting every package helps compatibility, but reduces encapsulation. When the library can be modified, an explicit module with specific directives is the better long-term design choice.

## 4. Using an automatic module from a named module

Suppose a legacy JAR provides the class:

```java
package com.acme.legacy;

public final class LegacyGreeting {
    private LegacyGreeting() {
    }

    public static String message(String name) {
        return "Hello from a plain JAR, " + name + "!";
    }
}
```

The library is compiled and packaged as `legacy-greeting-2.4.1.jar`, without `module-info.class`, but with a manifest containing:

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.acme.legacy

```

Place the JAR into the module path directory:

```text
workspace/
├── mods/
│   └── legacy-greeting-2.4.1.jar
└── src/
    └── com.acme.app/
        ├── module-info.java
        └── com/acme/app/Main.java
```

The application module declares its dependency using the automatic module name:

**`src/com.acme.app/module-info.java`:**

```java
module com.acme.app {
    requires com.acme.legacy;
}
```

**`src/com.acme.app/com/acme/app/Main.java`:**

```java
package com.acme.app;

import com.acme.legacy.LegacyGreeting;

public class Main {
    public static void main(String[] args) {
        System.out.println(LegacyGreeting.message("Ada"));
    }
}
```

### Compiling and running

Assuming the JAR is in `mods/` and commands are run from `workspace/`:

```shell
javac --module-path mods --module-source-path src -d mods -m com.acme.app
java --module-path mods -m com.acme.app/com.acme.app.Main
```

In the compile command, `--module-path mods` lets the compiler find the automatic module in the JAR. `--module-source-path src` points to the source of the named application module. `-m com.acme.app` selects the module to compile; output is placed in `mods/` alongside the module path so the run command finds both the application and the library.

Stdout:

```text
Hello from a plain JAR, Ada!
```

This example was verified on JDK 24.0.2. The library JAR has no descriptor, `jar --describe-module` recognizes it as an automatic module named `com.acme.legacy`, and the named consumer compiles and runs successfully.

## 5. Without `Automatic-Module-Name`

Suppose the same library is packaged as `legacy-greeting-2.4.1.jar` without the module name attribute in the manifest. The derived name is `legacy.greeting`.

The consumer module must then declare:

```java
module com.acme.app {
    requires legacy.greeting;
}
```

The name in `requires` must match the derived result. Do not assume `artifactId`, a package name, or a class name is the module name if it differs from the derivation rules.

To see the exact name recognized by the JDK, run:

```shell
jar --describe-module --file mods/legacy-greeting-2.4.1.jar
```

For a JAR without a descriptor and without `Automatic-Module-Name`, sample output:

```text
No module descriptor found. Derived automatic module.

legacy.greeting@2.4.1 automatic
requires java.base mandated
contains com.acme.legacy
```

This output confirms the module name is `legacy.greeting`; the version is parsed separately from the file suffix.

## 6. Automatic module vs. unnamed module

This is a common point of confusion when moving applications from the classpath to the module path:

| Aspect | JAR on the classpath | JAR on the module path |
|---|---|---|
| Module containing classes | Unnamed module | Automatic module if without a descriptor. |
| Module name | No explicit module name; `Module.getName()` returns `null`. | Derived name or from `Automatic-Module-Name`. |
| Using `requires` | A named module cannot declare `requires` on an unnamed module. | A named module can declare `requires <automatic-module-name>`. |
| Encapsulation | No package boundaries per an explicit module descriptor. | Packages of an automatic module are broadly exported. |

For example, if the JAR is only added to the classpath, the directive `requires com.acme.legacy;` cannot be used to access it. For a named module to consume the dependency via the module graph, the JAR must be placed on the module path and discoverable as a module.

Do not place the same library on both the classpath and the module path simultaneously in an application without a clear reason. Loading the same classes across different modules/class loaders can cause type, identity, and runtime configuration confusion.

## 7. When is an automatic module added to the module graph?

Having a JAR on the module path only makes the module observable; that does not mean the module is always resolved into the graph.

An automatic module is resolved when:

- An already-resolved named module declares `requires` on it.
- It is selected as a root with `--add-modules`.
- It is pulled in via another applicable module resolution mechanism at launch.

If an application needs to load automatic module plugins not directly mentioned in `requires`, you can add all modules on the module path as roots:

```shell
java --module-path mods --add-modules ALL-MODULE-PATH -m com.acme.app/com.acme.app.Main
```

`ALL-MODULE-PATH` may pull many unnecessary modules into the graph. When plugin module names are known, prefer `--add-modules com.acme.plugin.one,com.acme.plugin.two` to control roots explicitly.

`--add-modules` only requests module resolution. It does not synthesize a `requires` directive in source code and does not replace the readability needed for application code to import types from that module.

## 8. Limitations and common errors

| Issue | Cause | Resolution |
|---|---|---|
| `module not found` during compilation. | JAR is not on the module path, path is wrong, or the name in `requires` does not match. | Check `--module-path` and use `jar --describe-module` to determine the module name. |
| `package ... is not visible`. | Named consumer lacks readability to the automatic module. | Add `requires` with the exact module name in `module-info.java`. |
| Changing JAR version breaks `requires`. | Derived module name depends on the file name. | Publish a stable `Automatic-Module-Name` or move to an explicit descriptor. |
| Two JARs have the same module name. | Manifest or file names produce colliding automatic module names. | Change module names to be unique; inspect all JARs on the module path. |
| Split package or module resolution error. | Same package appears in multiple named/automatic modules. | Reorganize packages so each package belongs clearly to one module. |
| Internal packages broadly accessible. | Automatic modules export all packages. | Create an explicit module descriptor and export only required APIs. |
| Module missing from runtime graph. | JAR is only observable and has not been resolved. | Use `requires` or `--add-modules` as appropriate. |
| Cannot create custom runtime image with automatic JARs. | `jlink` requires modules with explicit descriptors. | Convert dependencies into explicit modules before including them in a runtime image. |

Automatic modules are a migration bridge, not a complete encapsulation mechanism. Do not rely on all packages being exported as a long-term API contract.

## 9. Inspecting JARs and planning migration

### Inspecting module name and descriptor

```shell
jar --describe-module --file mods/legacy-greeting-2.4.1.jar
```

This command tells you whether the JAR has a real descriptor or is an automatic module, along with the module name, version, and detected packages.

### Analyzing dependencies and generating a descriptor draft

`jdeps` can analyze dependencies and help generate a template module descriptor:

```shell
jdeps --print-module-deps --module-path mods legacy-greeting-2.4.1.jar
jdeps --generate-module-info generated-modules legacy-greeting-2.4.1.jar
```

Output from `jdeps` is input for analysis, not a guarantee that the generated descriptor can be used verbatim. Review exported packages, dependencies, `uses`/`provides` services, reflection, and internal APIs before repackaging the JAR.

### Roadmap for migrating from automatic to explicit module

1. Establish a stable module name with `Automatic-Module-Name`.
2. Analyze packages and dependencies with `jar --describe-module` and `jdeps`.
3. Create `module-info.java` with the necessary `requires`, `exports`, `opens`, `uses`, and `provides`.
4. Keep the module name identical to the published `Automatic-Module-Name` so consumers do not have to change `requires`.
5. Compile and test on the module path; verify both public APIs and frameworks requiring reflection.
6. Once the descriptor is complete, publish the explicit modular JAR and test real consumers.

## 10. Checklist when using JARs without a descriptor

- Determine whether the JAR is on the classpath or the module path.
- If it is on the module path without a descriptor, determine the exact automatic module name.
- Prefer a stable `Automatic-Module-Name`; do not rely on the file name if you control the manifest.
- Use `jar --describe-module` to verify the name actually recognized by the JDK.
- Declare `requires` with the exact automatic module name in named consumers.
- Ensure the JAR and its required dependencies are on the module path.
- Check for module name collisions, split packages, and broadly exported packages.
- Use `--add-modules` only when an automatic module must be added as a root outside the dependency graph.
- If `jlink` or strict encapsulation is needed, plan to convert the JAR into an explicit module.

## References

- [Java Platform Module System — ModuleFinder API (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleFinder.html)
- [Java Platform Module System — ModuleDescriptor API (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/module/ModuleDescriptor.html)
- [The `jar` Command — Describe a Module (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jar.html)
- [The `java` Command — Module Path and Root Modules (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [The `jdeps` Command — Dependency Analysis and Module Info Generation (JDK 26)](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jdeps.html)