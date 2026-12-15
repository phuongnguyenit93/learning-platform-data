# Packaging Modular Applications with --module-path and --module

For Java applications using the Java Platform Module System (JPMS), `jpackage` receives built modules via `--module-path` and specifies the entry point with `--module`. The tool uses the main module and its dependency graph to create a runtime image via `jlink`, then produces an application image or native installer with a launcher for the application.

This workflow differs from classpath applications: you do not specify `--input`, `--main-jar`, or `--main-class`. Instead, `--module-path` tells `jpackage` where to find modules, and `--module module-name/main-class` specifies the main module and main class. Modules must be compiled and prepared before running `jpackage`.

This lesson belongs to the **jpackage Basics** chapter of the **JAVA_VERSION_JAVA16** module. `jpackage` became an official tool in Java 16; modular packaging with JPMS, `jlink`, and the options below continue to apply on modern JDKs. The focus is on built modules, the dependency graph, the runtime image, and how to test the application after packaging.

## 1. Modular Applications and Module Descriptors

A modular application has at least one `module-info.java` module descriptor. The descriptor declares the module name, the modules it depends on, exported packages, and services that the module uses or provides.

Example project structure with two modules:

```text
project/
  src/
    com.example.persistence/
      module-info.java
      com/example/persistence/InventoryRepository.java
    com.example.inventory/
      module-info.java
      com/example/inventory/Main.java
  build/
```

The `com.example.persistence` module provides an API for the application module:

```java
module com.example.persistence {
    exports com.example.persistence;
}
```

API class:

```java
package com.example.persistence;

public class InventoryRepository {
    public String findSummary() {
        return "Inventory data is ready";
    }
}
```

The application module declares its dependencies:

```java
module com.example.inventory {
    requires com.example.persistence;
    requires java.logging;
}
```

Main class:

```java
package com.example.inventory;

import com.example.persistence.InventoryRepository;
import java.util.logging.Logger;

public class Main {
    private static final Logger LOG =
            Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        var repository = new InventoryRepository();
        LOG.info(repository.findSummary());
    }
}
```

Here:

- `com.example.inventory` is the main module, containing the main class.
- `com.example.persistence` is a dependency module provided by the project.
- `java.logging` is a JDK module used by the application.
- `exports` allows other modules to access the package's public API.
- `requires` declares module dependencies so the compiler and runtime resolve the module graph.

The module descriptor is part of the built artifact. `jpackage` does not read `module-info.java` files to compile the application itself; it requires module output or modular JARs containing `module-info.class`.

## 2. Distinguishing Module Path and Classpath

Classpath and module path serve two different application loading models:

| Criterion | Classpath | Module Path |
| --- | --- | --- |
| Typical input | JARs without a module descriptor | Modular JARs, JMODs, or compiled module directories |
| Specifying entry point in jpackage | `--main-jar` and optionally `--main-class` | `--module module-name/main-class` |
| Input option in jpackage | `--input` | `--module-path` |
| Dependencies | Classpath and application configuration | Dependency graph declared in module descriptors |
| Runtime image | Set of JDK modules for classpath applications | Main module and transitive dependencies |

A JAR file is not automatically a modular JAR. A modular JAR must contain `module-info.class` in its root directory or a valid descriptor in a multi-release JAR. If a JAR has no descriptor but is placed on the module path, Java may treat it as an automatic module; that does not turn it into an explicit module.

When packaging a modular application, confirm that input modules have valid descriptors and the dependency graph can be linked by `jlink`. Do not use `--input`/`--main-jar` instead of the module path just because the artifact ends in `.jar`.

## 3. Building Modules Before Packaging

Suppose the source tree has the structure shown at the beginning. Use `javac` to compile both modules together:

```powershell
New-Item -ItemType Directory -Force build/mods | Out-Null
javac --module-source-path src -d build/mods -m com.example.persistence,com.example.inventory
```

After building, the output directory looks like:

```text
build/
  mods/
    com.example.persistence/
      module-info.class
      com/example/persistence/InventoryRepository.class
    com.example.inventory/
      module-info.class
      com/example/inventory/Main.class
```

Each subdirectory under `build/mods` is an exploded module: it contains `module-info.class` and the classes belonging to that module. The root `build/mods` directory serves as the module path in subsequent commands.

With Maven or Gradle, the build tool can produce modular JARs or corresponding module output. Regardless of which build tool you use, the result must place the module descriptors and dependency modules where `--module-path` can find them.

## 4. Specifying the Main Module with --module

`--module` (abbreviated `-m`) accepts the main module name and optionally the main class name using the syntax:

```text
module-name/main-class
```

Example:

```powershell
--module com.example.inventory/com.example.inventory.Main
```

Where:

- `com.example.inventory` is the module name declared in `module-info.java`.
- `com.example.inventory.Main` is the fully qualified name of the class with `public static void main(String[] args)`.
- The main module must be discoverable on the module path.

The `/main-class` part can be omitted if the main class was already recorded in the modular JAR's metadata, such as via `jar --main-class` when creating the JAR. For exploded modules or when you want the packaging command to be explicit, specify the main class.

Do not use `--main-class` together with `--module`. The `--main-class` option belongs to the `--main-jar` workflow; for modular apps, the main class goes right after the slash in the `--module` value.

## 5. Specifying the Module Path with --module-path

`--module-path` (abbreviated `-p`) tells `jpackage` where the main module and dependency modules are located. Each element can be:

- A directory containing exploded modules.
- A path to a modular JAR.
- Another valid module location supported by the module tools.

Example with exploded modules:

```powershell
jpackage --type app-image --name Inventory --module-path build/mods --module com.example.inventory/com.example.inventory.Main --dest build/packages
```

If modules reside in multiple locations, you can pass multiple elements in the module path. The path separator depends on the operating system:

| Platform | Module Path Element Separator |
| --- | --- |
| Windows | Semicolon `;` |
| Linux | Colon `:` |
| macOS | Colon `:` |

Example on Windows:

```powershell
jpackage --type app-image --name Inventory --module-path "build/mods;build/external-mods" --module com.example.inventory/com.example.inventory.Main --dest build/packages
```

Each element in the module path must actually contain modules needed by the application. If dependency modules are in modular JARs in a separate directory, add that directory to the module path; do not pass an uncompiled source directory.

## 6. Runtime Image Created from the Dependency Graph

When `--module` is specified, `jpackage` invokes `jlink` to create a runtime image unless you pass `--runtime-image`. The runtime image contains:

- The application's main module.
- Transitive dependency modules required for the main module to work.
- JDK modules pulled in from the dependency graph.
- Additional modules requested via `--add-modules`.

In the example above, the main module `com.example.inventory` requires `com.example.persistence` and `java.logging`. `jlink` resolves the module graph to produce the corresponding runtime; you do not need to re-list every transitive dependency manually if the module descriptors are declared properly.

Diagram:

```mermaid
flowchart TD
    A["Source modules"] --> B["javac"]
    B --> C["Exploded modules / modular JARs"]
    C --> D["--module-path"]
    D --> E["--module main/module.Main"]
    E --> F["jlink resolves module graph"]
    F --> G["Runtime image"]
    G --> H["jpackage application image"]
    H --> I["Native installer"]
```

The runtime image is built for running the application. It is not a full JDK for compiling source code further.

## 7. Adding Modules with --add-modules

Normally, the main module and dependencies declared with `requires` are sufficient to build the runtime. In some cases, the application needs additional modules that are loaded dynamically or do not appear in the static dependency graph. You can specify those modules using `--add-modules`:

```powershell
jpackage --type app-image --name Inventory --module-path build/mods --module com.example.inventory/com.example.inventory.Main --add-modules java.xml --dest build/packages
```

This example adds the `java.xml` module to the root module set passed to `jlink`. Only add modules when the application actually needs them; adding unused modules increases the runtime size and the number of components requiring updates.

`--add-modules` does not replace `requires` in the module descriptor. If a module's source code directly calls APIs from another module, declare the dependency properly using `requires`. `--add-modules` is for adding extra modules to the runtime image when dependencies are not pulled in via the normal module graph.

## 8. Verifying Module Descriptors and the Module Path

Before packaging, confirm that the main module can be found and the dependency graph resolves:

```powershell
java --module-path build/mods --describe-module com.example.inventory
java --module-path build/mods --validate-modules
```

The first command describes the module named `com.example.inventory`. The second validates the modules found on the module path. Then test-run the application:

```powershell
java --module-path build/mods --module com.example.inventory/com.example.inventory.Main
```

Testing with the module launcher helps catch resolution errors, missing package exports, wrong module names, or wrong main classes before packaging.

If the input is a modular JAR, you can inspect the descriptor:

```powershell
jar --describe-module --file build/lib/com.example.inventory.jar
```

The output should confirm the module name, `requires`, `exports`, `uses`, and `provides` directives if the application uses services. The module name in `--module` must match the actual module name, which does not necessarily match the JAR filename.

## 9. Creating an Application Image for a Modular App

After building and verifying the module path, create the application image:

```powershell
jpackage --type app-image --name Inventory --module-path build/mods --module com.example.inventory/com.example.inventory.Main --app-version 1.0.0 --dest build/packages
```

On Windows, the launcher is typically located at:

```powershell
& "build/packages/Inventory/Inventory.exe"
```

The application image contains the launcher and the runtime image built from the module graph. Run the actual launcher to verify the application uses the bundled runtime, rather than testing only with the JDK installed on the build machine.

If you want to create an installer directly, replace `--type app-image` with the platform-appropriate package type, such as `msi` on Windows:

```powershell
jpackage --type msi --name Inventory --module-path build/mods --module com.example.inventory/com.example.inventory.Main --app-version 1.0.0 --dest build/installers
```

Native installers must be built on the target operating system. Windows produces MSI/EXE, macOS produces PKG/DMG, and Linux produces DEB/RPM according to platform capabilities and respective prerequisites.

## 10. Creating a Separate Runtime Image with jlink

In most cases, letting `jpackage` invoke `jlink` automatically is enough. If you need finer control over the runtime or want to reuse a prepared runtime, create a separate runtime beforehand.

Example on Windows:

```powershell
jlink --module-path "$env:JAVA_HOME/jmods;build/mods" --add-modules com.example.inventory --output build/runtime
```

`jlink` takes the main module and transitive dependencies to create a runtime at `build/runtime`. Then pass this runtime to `jpackage`:

```powershell
jpackage --type app-image --name Inventory --module-path build/mods --module com.example.inventory/com.example.inventory.Main --runtime-image build/runtime --dest build/packages
```

When `--runtime-image` is provided, `jpackage` copies the prepared runtime into the application image instead of generating a new runtime. The runtime must be created with a compatible JDK and for the exact target operating system/architecture.

## 11. Notes on Automatic Modules and Third-Party Dependencies

A JAR without `module-info.class` can be treated by Java as an automatic module when placed on the module path. Automatic modules help applications migrate gradually from the classpath to the module path, but they lack an explicit module descriptor for `jlink` to link into a runtime image.

Because `jpackage` uses `jlink` to build the runtime for modular applications, the dependency graph must consist of linkable modules. If `jlink` reports an automatic module error:

1. Check which dependency JARs lack a module descriptor.
2. Prefer library versions with an explicit module descriptor supplied by the library maintainers.
3. Update the module path and `requires` clauses to match the actual module names.
4. Re-run `java --validate-modules` and the packaging command.

Do not simply add the automatic module's name to `--add-modules` expecting to fix the linking error. `--add-modules` selects root modules; it does not turn an automatic module into an explicit module.

If a critical dependency does not yet have a modular release and cannot be converted safely, re-evaluate packaging the application as a classpath app using `--input`/`--main-jar`. The choice of packaging model should reflect the application's actual dependencies.

## 12. ServiceLoader and Service Binding from JDK 25

A modular application can declare a service interface with `uses` and a provider with `provides ... with ...` in the module descriptor. `jlink` provides the `--bind-services` option to link provider modules and their dependencies into the runtime image.

Starting in JDK 25, runtime images created by `jpackage` no longer automatically include service bindings as in earlier releases. If an application relies on providers discovered via service binding, consider passing `--bind-services` to `jlink` via `--jlink-options`.

Example on Windows:

```powershell
jpackage --type app-image --name Inventory --module-path build/mods --module com.example.inventory/com.example.inventory.Main --jlink-options "--strip-native-commands --strip-debug --no-man-pages --no-header-files --bind-services" --dest build/packages
```

When specifying `--jlink-options` yourself, re-pass the default options you want to keep: `--strip-native-commands`, `--strip-debug`, `--no-man-pages`, and `--no-header-files`. Only add `--bind-services` if the application genuinely needs service provider binding; after packaging, test provider loading on the bundled runtime.

## 13. Common Errors When Packaging Modular Apps

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Main module not found | Module path does not contain the main module or module name is wrong | Check `module-info.class` and `--module-path` |
| Module resolution fails | Missing dependency module or wrong name in `requires` | Add module to module path and fix descriptor |
| Package not exported | Dependency module does not export the accessed package | Declare `exports` with the proper API scope |
| Main class not found | Wrong class name after `/` or module lacks recorded main class | Confirm fully qualified name and JAR metadata |
| `jlink` reports automatic module | Dependency JAR lacks an explicit module descriptor | Use modular dependencies or choose an appropriate classpath strategy |
| Runtime missing dynamically loaded module | Module does not appear in the dependency graph | Consider adding `--add-modules` |
| Service provider not found | Runtime lacks service bindings on JDK 25+ | Check `uses`/`provides` and consider `--bind-services` |
| Runs on build machine but fails elsewhere | Runtime or native dependency does not match target platform | Build and test the image on the target OS/CPU |

## 14. Self-Check Exercise

An application has two modules:

- `com.example.billing` contains `com.example.billing.Main`.
- `com.example.storage` provides APIs used by billing.

The module descriptor of billing has:

```java
module com.example.billing {
    requires com.example.storage;
}
```

The modules are built into `build/mods`.

Answer the following:

1. Which option specifies the directory containing the modules?
2. Which `--module` value specifies the main module and main class?
3. Should `--main-jar` be passed along with `--module`?
4. Does the runtime image automatically include `com.example.storage`?
5. If an extra dynamically loaded JDK module is needed, which option is used?
6. If the storage dependency is an automatic module and `jlink` refuses to link it, will merely adding its name to `--add-modules` solve the problem?

**Answers:**

1. `--module-path build/mods`.
2. `com.example.billing/com.example.billing.Main`.
3. No. `--module` and `--main-jar` are mutually exclusive entry point options.
4. Yes, if the storage module is declared via `requires` and can be resolved on the module path; the runtime image includes the main module along with its transitive dependencies.
5. `--add-modules`.
6. No. You need a dependency with an explicit module descriptor or a different packaging approach suited to the application.

## Key Takeaways

**Packaging modular applications with `jpackage` uses `--module-path` to locate built modules and `--module module-name/main-class` to specify the entry point.** `jpackage` uses the main module and dependency graph to create a runtime image with `jlink`; you can add root modules with `--add-modules` or supply a custom runtime via `--runtime-image`. Dependency modules must resolve and link cleanly. Starting in JDK 25, if the application needs service binding, consider `--bind-services` via `--jlink-options` and test providers on the packaged runtime.

## References

- [Oracle Java SE 26 — The jpackage Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jpackage.html)
- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html)
- [Oracle Java SE 26 — The jlink Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jlink.html)
- [Oracle Java SE 26 — The javac Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Oracle Java SE 26 — Module System Specification](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-7.html)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
