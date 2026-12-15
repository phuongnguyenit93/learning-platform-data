# Inspecting Module Sets with `--list-modules` and `--describe-module`

The Java Platform Module System (JPMS) provides commands to inspect the modules observable by the runtime and read the descriptor of each module. Two key commands are:

- `java --list-modules`: lists the observable modules in the runtime image and on the module path.
- `java --describe-module <module-name>`: displays the description of a module by module name.

When you need to inspect a specific JAR without looking up the module via the module path, also use `jar --describe-module --file <jar-file>`.

## 1. Distinguishing Module Path, Observable Modules, and Resolved Modules

JPMS searches for modules from two main sources:

- **Runtime image**: the modules bundled with the running JDK/JRE, typically starting with `java.` or `jdk.`.
- **Module path**: application or library modules supplied via the `--module-path` (`-p`) option. The module path can contain modular JARs and exploded module directories.

The concept of an **observable module** means a module that the module system can find from those sources. A module appearing in `--list-modules` is not necessarily resolved or loaded into the current application.

For example, a modular JAR on the module path may appear in the list even if the application has not declared `requires` on it. `--list-modules` helps verify observability, not provide a full report of the resolved dependency graph.

## 2. `java --list-modules` — Listing Modules

Syntax:

```bash
java --list-modules
java --module-path mods --list-modules
```

The first command lists observable modules from the runtime image. The second adds observable modules in the `mods` directory on the module path.

For example, the runtime image might contain modules such as:

```text
java.base@24.0.2
java.compiler@24.0.2
java.logging@24.0.2
java.sql@24.0.2
java.xml@24.0.2
jdk.compiler@24.0.2
jdk.jartool@24.0.2
```

The displayed version depends on the running JDK. The full list is usually much longer; the example above only extracts a few representative lines.

If the module path contains an application module, the corresponding entry may appear as:

```text
com.example.inventory file:///.../mods/com.example.inventory.jar
```

An automatic module JAR may be marked `automatic`:

```text
legacy.utils@2.1 file:///.../mods/legacy-utils-2.1.jar automatic
```

To filter for a module name in PowerShell:

```powershell
java --module-path mods --list-modules | Select-String 'java.sql|com.example.inventory'
```

On Bash or a similar shell:

```bash
java --module-path mods --list-modules | grep -E 'java.sql|com.example.inventory'
```

### Things to Remember About `--list-modules`

- The list includes observable modules, not only the modules actively used by the application.
- A module on the module path can appear even if it has not been resolved.
- A JAR on the classpath belongs to the unnamed module; it is not listed as a separate named module.
- The module name and JAR filename are not necessarily identical, especially for automatic modules.

## 3. `java --describe-module` — Viewing a Module's Descriptor

Syntax:

```bash
java --describe-module java.base
java --describe-module java.sql
java --module-path mods --describe-module com.example.inventory
```

The argument is the **module name**, not the JAR path. For a module on the module path, pass the same module path when looking it up. For runtime image modules such as `java.sql`, there is no need to specify a module path.

Abbreviated example when running `java --describe-module java.sql`:

```text
java.sql@24.0.2
exports java.sql
exports javax.sql
requires java.logging transitive
requires java.xml transitive
requires java.base mandated
requires java.transaction.xa transitive
uses java.sql.Driver
```

The output helps read the main components of the descriptor:

| Line in Output | Meaning |
| --- | --- |
| `java.sql@24.0.2` | Module name and version (if present) |
| `exports java.sql` | Package exported unconditionally to other modules |
| `qualified exports ... to ...` | Package exported only to the specified modules |
| `requires other.module` | Dependency on another module |
| `requires other.module transitive` | Dependency whose readability is propagated to modules reading the current module |
| `requires other.module static` | Dependency required only at compile time; may be absent at runtime if unused |
| `requires java.base mandated` | Implicit dependency added by the module system |
| `opens package.name` | Package opened for deep reflection at runtime |
| `uses service.Type` | Module consumes a service via ServiceLoader |
| `provides service.Type with Impl` | Module provides an implementation for a service |
| `contains package.name` | Package resides in the module but is not exported as public API |
| `main-class ...` | Main class declared in the descriptor or JAR metadata |

Not every module has all of the lines above. The output reflects the actual descriptor and may differ across JDK versions.

`java --describe-module` displays the necessary directives on its own; do not add the `--verbose` option to this command.

## 4. `jar --describe-module` — Inspecting a JAR Directly

`java --describe-module` looks up a module by name in the runtime image or on the module path. If you want to view the descriptor of the exact JAR file being released, use the `jar` tool:

```bash
jar --describe-module --file mods/com.example.inventory.jar
```

Example output:

```text
com.example.inventory jar:file:///.../com.example.inventory.jar!/module-info.class
exports com.example.inventory
requires java.base mandated
main-class com.example.inventory.Main
```

The output indicates that the JAR contains `module-info.class`, the module name, exported packages, dependencies, and the main class if present. This approach is useful when verifying an artifact after building or before releasing.

### Comparing the Two Describe Commands

| Command | Looks up by | Suitable when |
| --- | --- | --- |
| `java --describe-module com.example.inventory` | Observable module name | You want to see the module the runtime finds on the module path or runtime image |
| `jar --describe-module --file mods/com.example.inventory.jar` | Specific JAR file | You want to verify the descriptor actually packaged inside the artifact |

## 5. Complete Example: Building and Inspecting a Modular JAR

We create the `com.example.inventory` module, export the `com.example.inventory` package, and include a main class for testing.

### Directory Structure

```text
src/
└── com.example.inventory/
    ├── module-info.java
    └── com/example/inventory/
        ├── InventoryService.java
        └── Main.java
```

### `src/com.example.inventory/module-info.java`

```java
module com.example.inventory {
    exports com.example.inventory;
}
```

### `src/com.example.inventory/com/example/inventory/InventoryService.java`

```java
package com.example.inventory;

public final class InventoryService {
    private InventoryService() { }

    public static String status() {
        return "ready";
    }
}
```

### `src/com.example.inventory/com/example/inventory/Main.java`

```java
package com.example.inventory;

public class Main {
    public static void main(String[] args) {
        System.out.println("inventory status = " + InventoryService.status());
    }
}
```

### Compiling and Packaging

Create two output directories `out` and `mods`. In Windows PowerShell:

```powershell
New-Item -ItemType Directory -Path out, mods -Force | Out-Null
```

In Bash:

```bash
mkdir -p out mods
```

Compile the module:

```bash
javac --module-source-path src -d out -m com.example.inventory
```

`--module-source-path src` specifies the directory containing the module source trees; `-m` selects the module to compile. The output is placed in `out/com.example.inventory`.

Package into a modular JAR:

```bash
jar --create --file mods/com.example.inventory.jar \
    --main-class com.example.inventory.Main \
    -C out/com.example.inventory .
```

`module-info.class` resides at the root of the input directory `out/com.example.inventory`, so it is packaged at the root of the JAR.

### Running the Module

```bash
java --module-path mods --module com.example.inventory
```

Result:

```text
inventory status = ready
```

### Listing and Describing the Newly Created Module

List modules on the module path:

```bash
java --module-path mods --list-modules
```

In the list, look for the line containing `com.example.inventory` and the path to the JAR.

Describe by module name:

```bash
java --module-path mods --describe-module com.example.inventory
```

Typical output:

```text
com.example.inventory file:///.../mods/com.example.inventory.jar
exports com.example.inventory
requires java.base mandated
```

Inspect the JAR directly:

```bash
jar --describe-module --file mods/com.example.inventory.jar
```

Typical output:

```text
com.example.inventory jar:file:///.../com.example.inventory.jar!/module-info.class
exports com.example.inventory
requires java.base mandated
main-class com.example.inventory.Main
```

The `file:///...` path varies by machine. What matters is that the module name, directives, and `module-info.class` are read properly.

## 6. Automatic Modules: Recognizing JARs Without `module-info.class`

A JAR without a module descriptor can still be placed on the module path as an **automatic module**. This mechanism helps integrate existing library JARs during migration to JPMS.

If a JAR has no `module-info.class` and does not declare a module name in its manifest, the runtime derives the name from the filename. For example:

```text
legacy-utils-2.1.jar
```

can be derived as module `legacy.utils`, version `2.1`. If the manifest has the `Automatic-Module-Name` attribute, the name declared there is used instead of the filename-derived name.

Place the JAR on the module path:

```text
mods/
├── com.example.inventory.jar
└── legacy-utils-2.1.jar
```

List modules:

```bash
java --module-path mods --list-modules
```

In the output, the automatic module is marked:

```text
legacy.utils@2.1 file:///.../mods/legacy-utils-2.1.jar automatic
```

Describe using the Java launcher:

```bash
java --module-path mods --describe-module legacy.utils
```

Typical output:

```text
legacy.utils@2.1 file:///.../mods/legacy-utils-2.1.jar automatic
requires java.base mandated
contains org.example.legacy
```

Inspect the JAR directly:

```bash
jar --describe-module --file mods/legacy-utils-2.1.jar
```

The output begins with the message:

```text
No module descriptor found. Derived automatic module.
```

Automatic modules have their own compatibility rules, in which their packages are implicitly exported and the module can read all observable modules. Whenever possible, libraries should provide an explicit module descriptor to clearly declare dependencies and exported APIs.

## 7. Inspecting the Module Graph When Running an Application

`--list-modules` shows which modules are observable; `--describe-module` shows the descriptor of a module. If you need to observe the dependency resolution process when the application starts, use:

```bash
java --show-module-resolution --module-path mods --module com.example.inventory
```

This option prints lines such as `root`, `requires`, and `binds` to show the root module and the dependencies resolved or bound during that run. The output can be lengthy due to service binding.

To verify the consistency of the module configuration on the module path:

```bash
java --validate-modules --module-path mods
```

This command checks the module configuration and exits; when there are no errors, it typically prints nothing. If there is a conflict or invalid configuration, the runtime prints diagnostics to address.

## 8. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| `Module ... not found` | Wrong module name or module is not in the runtime image / module path | Check the name in `--list-modules`, the `--module-path` path, and the derived name of automatic modules |
| JAR does not appear in `--list-modules` | Wrong module path directory, JAR is not an observable module, or JAR is on the classpath | Check the path and try `jar --describe-module --file ...` |
| Module name differs from JAR name | Name in `module-info.class`, `Automatic-Module-Name`, or automatic module name derivation rules | Use `jar --describe-module --file ...` |
| `No module descriptor found` | JAR does not contain `module-info.class` | Check whether the JAR is recognized as an automatic module |
| Module appears in the list but the application cannot use it | The module may only be observable and not yet resolved; or required `requires`/exports are missing | Read the descriptor with `--describe-module`, view resolution with `--show-module-resolution` |
| Descriptor is not as expected | Inspecting the wrong JAR or a stale artifact | Use `jar --describe-module --file` on the exact freshly built file |

## 9. Practical Verification Workflow

1. Run `java --list-modules` to view the modules provided by the runtime.
2. If the application uses external libraries, add the module path and run `java --module-path mods --list-modules`.
3. Determine the exact module name from the list; do not guess the name from the JAR filename.
4. Run `java --module-path mods --describe-module module.name` to inspect `exports`, `requires`, `opens`, `uses`, and `provides`.
5. Use `jar --describe-module --file path/to/library.jar` to verify the descriptor in the actual artifact.
6. When you need to know which dependencies are resolved at startup, use `--show-module-resolution`.
7. Run `--validate-modules` if you need to check for conflicts in the module path configuration.

## Key Takeaways

- `--list-modules` lists observable modules; it does not mean all of them have been resolved or loaded.
- `--describe-module` looks up by module name and displays its descriptor.
- `jar --describe-module --file` inspects a JAR directly.
- Automatic modules are marked `automatic`; their name can come from the manifest or be derived from the JAR filename.
- `--show-module-resolution` is used to observe the resolved graph at startup; `--validate-modules` is used to validate configuration.

## References

- [Java Launcher — JDK 24 Tool Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html)
- [The `jar` Command — JDK 24 Tool Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html)
- [Java Platform Module System API — `java.lang.module`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/module/package-summary.html)