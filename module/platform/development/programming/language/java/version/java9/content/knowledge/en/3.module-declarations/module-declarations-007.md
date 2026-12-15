# ModuleDescriptor and Reading Declaration Metadata

JPMS (Java Platform Module System) describes a module via a `module-info.java` file. When compiled, this declaration is stored as `module-info.class` at the module root. `ModuleDescriptor` in `java.lang.module` provides an immutable model for reading that compiled metadata: module name, dependencies, exported packages, packages opened for reflection, and service declarations.

`ModuleDescriptor` remains the standard API in current Java versions. When inspecting a module located on a module path, the common approach is to use `ModuleFinder` to locate the module and then retrieve its descriptor from `ModuleReference`. This avoids manually decoding the binary structure of `module-info.class`.

## 1. Information contained in ModuleDescriptor

| API | Meaning |
| --- | --- |
| `name()` | The declared module name. |
| `modifiers()`, `isOpen()`, `isAutomatic()` | Module modifiers and flags. |
| `requires()` | Modules that the current module reads according to dependency declarations. |
| `exports()` | Packages exposed to other modules for public-type access. |
| `opens()` | Packages opened for deep reflective access at runtime. |
| `uses()` | Services that the module looks up through the service mechanism. |
| `provides()` | Services that the module provides along with implementation classes. |
| `packages()` | Set of packages belonging to the module. |
| `version()`, `rawVersion()` | Module version if declared in the descriptor. |
| `mainClass()` | Declared main class if present. |

Version and main class attributes are optional. Applications should not infer a product's release version solely from `ModuleDescriptor.version()` unless the packaging process explicitly sets a module version.

### `requires`, `exports`, and `opens`

- `requires` declares a dependency relationship. `requires transitive` propagates dependency readability to modules that depend on the current module. `requires static` allows a dependency to be required only at compile time and optionally absent at runtime.
- `exports` exposes a package so code in other modules can access public types. If `targets()` is empty, the package is exported unqualified to other modules; if target names are present, it is a qualified export.
- `opens` permits deep reflection on a package at runtime. `opens` does not replace `exports`: a package can be opened so frameworks can read/write members via reflection without becoming a public compile-time API.
- `open module` opens all packages for reflection. `isOpen()` indicates whether the descriptor has this modifier; it differs from opening only selected packages via `opens`.

The `requires()`, `exports()`, `opens()`, `uses()`, and `provides()` sets reflect the compiled descriptor. For normal modules, the descriptor may also show `java.base` as a dependency with the `MANDATED` modifier, even though `requires java.base` does not appear in the source file.

## 2. Finding descriptors with ModuleFinder

`ModuleFinder.of(Path...)` searches for modules in specified locations, such as modular JARs or compiled module directories. `ModuleFinder.ofSystem()` finds modules in the running JDK. Each result is a `ModuleReference`; call `descriptor()` to retrieve metadata.

Short example reading the descriptor of the `java.sql` module in the current JDK:

```java
import java.lang.module.ModuleDescriptor;
import java.lang.module.ModuleFinder;

ModuleDescriptor descriptor = ModuleFinder.ofSystem()
        .find("java.sql")
        .orElseThrow(() -> new IllegalStateException("java.sql not found"))
        .descriptor();

System.out.println(descriptor.name());
System.out.println(descriptor.requires());
System.out.println(descriptor.exports());
```

The first output is `java.sql`. Dependency and export sets depend on the running JDK version, so read them directly rather than hardcoding an entire JDK release's output into your program.

## 3. Program to read a descriptor from a modular JAR

The following example takes a module path entry, locates modules there, and prints the key parts of each descriptor. Sets are sorted so output is easy to compare across runs.

**ModuleDescriptorInspector.java**

```java
import java.lang.module.ModuleDescriptor;
import java.lang.module.ModuleFinder;
import java.lang.module.ModuleReference;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.Set;
import java.util.TreeSet;

public class ModuleDescriptorInspector {
    public static void main(String[] args) {
        if (args.length != 1) {
            System.err.println("Usage: java ModuleDescriptorInspector <module-path-entry>");
            return;
        }

        Set<ModuleReference> modules = ModuleFinder.of(Path.of(args[0])).findAll();
        if (modules.isEmpty()) {
            throw new IllegalArgumentException("No modules found at: " + args[0]);
        }

        modules.stream()
                .sorted(Comparator.comparing(ref -> ref.descriptor().name()))
                .forEach(ModuleDescriptorInspector::printDescriptor);
    }

    private static void printDescriptor(ModuleReference reference) {
        ModuleDescriptor descriptor = reference.descriptor();

        System.out.println("Module: " + descriptor.name());
        System.out.println("Automatic: " + descriptor.isAutomatic());
        System.out.println("Open: " + descriptor.isOpen());
        System.out.println("Version: " + descriptor.version()
                .map(version -> version.toString()).orElse("(not declared)"));
        System.out.println("Main class: " + descriptor.mainClass().orElse("(not declared)"));

        System.out.println("Requires:");
        descriptor.requires().stream()
                .sorted(Comparator.comparing(ModuleDescriptor.Requires::name))
                .forEach(requirement -> System.out.println("  " + requirement.name()
                        + " " + new TreeSet<>(requirement.modifiers())));

        System.out.println("Exports:");
        descriptor.exports().stream()
                .sorted(Comparator.comparing(ModuleDescriptor.Exports::source))
                .forEach(export -> System.out.println("  " + export.source()
                        + " -> " + targetText(export.targets())));

        System.out.println("Opens:");
        descriptor.opens().stream()
                .sorted(Comparator.comparing(ModuleDescriptor.Opens::source))
                .forEach(open -> System.out.println("  " + open.source()
                        + " -> " + targetText(open.targets())));

        printStrings("Packages", descriptor.packages());
        printStrings("Uses", descriptor.uses());

        System.out.println("Provides:");
        if (descriptor.provides().isEmpty()) {
            System.out.println("  (none)");
        } else {
            descriptor.provides().stream()
                    .sorted(Comparator.comparing(ModuleDescriptor.Provides::service))
                    .forEach(provide -> System.out.println("  " + provide.service()
                            + " with " + String.join(", ", new TreeSet<>(provide.providers()))));
        }
        System.out.println();
    }

    private static void printStrings(String title, Set<String> values) {
        System.out.println(title + ":");
        if (values.isEmpty()) {
            System.out.println("  (none)");
            return;
        }
        new TreeSet<>(values).forEach(value -> System.out.println("  " + value));
    }

    private static String targetText(Set<String> targets) {
        return targets.isEmpty() ? "ALL" : String.join(", ", new TreeSet<>(targets));
    }
}
```

### Creating a sample module to inspect

Create the following source structure:

```text
src/
└── com.example.orders/
    ├── module-info.java
    └── com/example/orders/
        ├── api/Order.java
        └── internal/OrderRepository.java
```

**src/com.example.orders/module-info.java**

```java
module com.example.orders {
    requires java.sql;
    exports com.example.orders.api;
    opens com.example.orders.internal;
}
```

**src/com.example.orders/com/example/orders/api/Order.java**

```java
package com.example.orders.api;

public record Order(String id) {
}
```

**src/com.example.orders/com/example/orders/internal/OrderRepository.java**

```java
package com.example.orders.internal;

public final class OrderRepository {
}
```

In PowerShell, run from the directory containing `src`:

```powershell
New-Item -ItemType Directory -Force -Path out, build | Out-Null
javac -d out --module-source-path src -m com.example.orders
jar --create --file build/com.example.orders.jar -C out/com.example.orders .
javac --release 17 ModuleDescriptorInspector.java
java ModuleDescriptorInspector build/com.example.orders.jar
```

With the sample module above, the inspector program output is:

```text
Module: com.example.orders
Automatic: false
Open: false
Version: (not declared)
Main class: (not declared)
Requires:
  java.base [MANDATED]
  java.sql []
Exports:
  com.example.orders.api -> ALL
Opens:
  com.example.orders.internal -> ALL
Packages:
  com.example.orders.api
  com.example.orders.internal
Uses:
  (none)
Provides:
  (none)
```

`java.base [MANDATED]` is the implicit dependency of a normal module. `java.sql []` is a directly declared dependency with no modifiers. `ALL` in the inspector output means `targets()` is empty, i.e., an unqualified export/open without specific target module names.

## 4. Reading a descriptor differs from resolving and accessing a module

`ModuleDescriptor` only describes a module's metadata. Successfully reading a descriptor does not prove that all dependencies have been resolved, that the module has been loaded into a runtime layer, or that a specific class can be accessed. Locating modules, resolving the dependency graph, and creating a `ModuleLayer` are separate JPMS steps.

`ModuleReference.location()` can supply the URI of the module's location if available. `ModuleReference.open()` opens a `ModuleReader` to list or read resources inside the module. Use `ModuleReader` when resource contents are needed; use `descriptor()` when declaration metadata is needed.

When you already have the raw bytes of a `module-info.class` file, `ModuleDescriptor.read(InputStream)` or its `ByteBuffer` overload can read the descriptor at a lower level. For JAR paths or module paths, `ModuleFinder` is usually more suitable because it discovers and creates `ModuleReference` instances following JPMS rules.

## 5. Command-line tools for quick inspection

- `jar --describe-module --file build/com.example.orders.jar` displays the descriptor packaged inside the JAR.
- `java --module-path build/com.example.orders.jar --describe-module com.example.orders` asks the runtime to describe the module along the specified module path.
- `java --describe-module java.sql` inspects the descriptor of the JDK module named `java.sql` in the current runtime.

These commands are useful when checking artifacts before running an application. If the result differs from `module-info.java`, verify the newly built JAR, the module path, and the actual artifact being executed.

## 6. Common misconceptions

1. **Treating `exports` and `opens` as equivalent:** `exports` serves public-type access across modules; `opens` serves deep reflection at runtime. Only open packages when a framework or use case genuinely requires it.
2. **Treating a descriptor as a resolution result:** a descriptor records the declarations of an individual module. To inspect a resolved graph, examine the corresponding `Configuration` or `ModuleLayer`.
3. **Assuming version or main class are always present:** either field may be absent. Handle `Optional` rather than calling `get()` unconditionally.
4. **Checking only the module name:** when diagnosing access errors, inspect `requires`, `exports`, `opens`, and target modules together. A matching module name alone does not prove a package is accessible.
5. **Parsing binary structures manually instead of using the API:** `module-info.class` has its own class-file structure. Use `ModuleFinder` and `ModuleDescriptor` to avoid depending on format details.

When building dependency checking tools, module path audits, or encapsulation error diagnostics, `ModuleDescriptor` can serve as a structured source of metadata. Record the module name, `requires` relationships, `exports`/`opens` scopes, and the JAR source being inspected so results can be cross-checked against deployed artifacts.
