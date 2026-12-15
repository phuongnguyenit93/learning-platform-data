# `Class.getModule()` and `java.lang.Module` Information

Starting in Java 9, every running class or interface is associated with a module in the Java Platform Module System (JPMS). The `Class.getModule()` API returns the `java.lang.Module` object representing the module that contains that type. From this object, a program can inspect the module's name, descriptor, module layer, class loader, packages, and existing read/exports/opens relationships at runtime.

`Module` also provides several methods for adding module relationships at runtime, such as `addReads`, `addExports`, and `addOpens`. These changes support dynamic integration and frameworks; they do not modify the compiled `module-info.class` file.

## 1. What Does `Class.getModule()` Return?

Syntax:

```java
Module module = SomeClass.class.getModule();
```

The method returns the module of which that class or interface is a member. For example:

```java
Module stringModule = String.class.getModule();
Module appModule = Main.class.getModule();

System.out.println(stringModule.getName());
System.out.println(appModule.getName());
```

`String` belongs to the `java.base` module; `Main` belongs to the application module if compiled and run as a named module.

### Array Types and Primitive Types

The `Class` object of an array type belongs to the same module as its element type. Primitive types belong to `java.base`:

```java
String.class.getModule();       // java.base
String[].class.getModule();     // java.base
int.class.getModule();          // java.base
```

This is runtime module information. `getModule()` does not inspect package names or class names to infer a module.

## 2. Named Modules and Unnamed Modules

JPMS has two common cases:

- **Named module:** has a name and a module descriptor. It is typically declared with `module-info.java` and placed on the module path or located in the runtime image.
- **Unnamed module:** contains classes loaded from the classpath by a class loader. Each class loader has its own unnamed module; classes on the classpath do not become a named module merely because they are packaged in a JAR.

Inspection example:

```java
Module module = Main.class.getModule();

System.out.println("name = " + module.getName());
System.out.println("named = " + module.isNamed());
System.out.println("descriptor = " + module.getDescriptor());
System.out.println("layer = " + module.getLayer());
```

For a named module, `getName()` returns the module name, `isNamed()` is `true`, `getDescriptor()` returns the descriptor, and `getLayer()` typically returns the module layer containing that module.

For an unnamed module, `getName()`, `getDescriptor()`, and `getLayer()` return `null`; `isNamed()` is `false`. You should not call `getDescriptor().name()` without checking `getDescriptor()` first.

## 3. Key Information from `java.lang.Module`

`Module` is a runtime object. The following methods are commonly used when inspecting module structure:

| Method | Returned Information |
| --- | --- |
| `getName()` | Module name; `null` if it is an unnamed module |
| `isNamed()` | Whether the module is a named module |
| `getDescriptor()` | `ModuleDescriptor` of a named module; `null` for an unnamed module |
| `getClassLoader()` | The module's class loader; `null` if loaded by the bootstrap class loader |
| `getLayer()` | The `ModuleLayer` containing the module; `null` if the module does not belong to a layer |
| `getPackages()` | Set of package names belonging to the module, including unexported packages |
| `canRead(other)` | Whether the current module has readability to `other` |
| `isExported(packageName, other)` | Whether the package is exported to the target module |
| `isOpen(packageName, other)` | Whether the package is open for deep reflection from the target module |

`getPackages()` lists packages belonging to the module, which does not mean all of those packages are public APIs. To check access permissions from another module, you must also check `isExported` or `isOpen`.

### Reading the Descriptor with `getDescriptor()`

`ModuleDescriptor` provides the statically declared configuration of a named module, for example:

- Module name and version.
- `requires` dependencies.
- `exports` or `opens` packages.
- Services that the module `uses`.
- Service implementations that the module `provides`.

Example:

```java
Module module = Main.class.getModule();
ModuleDescriptor descriptor = module.getDescriptor();

if (descriptor != null) {
    System.out.println("module = " + descriptor.name());
    descriptor.requires().forEach(requirement ->
            System.out.println("requires " + requirement.name()));
}
```

The descriptor describes the compiled directives. Relationships added dynamically via the `Module` API or launcher options are not written back to `module-info.class`.

## 4. Checking Relationships Between Modules

The following three method groups answer three different questions:

### `canRead(Module other)` — readability

```java
boolean readable = appModule.canRead(otherModule);
```

The result indicates whether the current module can read the target module in the module graph. Every named module has an implicit dependency on `java.base`, so `appModule.canRead(String.class.getModule())` is typically `true`.

Readability is a condition of the module graph; it does not automatically export packages and does not automatically open deep reflection access.

### `isExported(String packageName, Module other)` — public API access

```java
boolean exported = libraryModule.isExported("com.example.api", appModule);
```

A `true` result means the package is exported to the target module (either unqualified or via a matching qualified export). This is package-level access under module rules; code must still obey Java access rules such as `public`, `protected`, package-private, and `private`.

### `isOpen(String packageName, Module other)` — deep reflection

```java
boolean open = libraryModule.isOpen("com.example.model", appModule);
```

A `true` result means the package is open to the target module for deep reflection on non-`public` members. `opens` serves a different purpose from `exports`: export exposes an API for code to use; open permits deep reflection at runtime.

| Question | Inspection API | Related Directive |
| --- | --- | --- |
| Can module A read module B? | `canRead(B)` | `requires` |
| Does module B export the package to A? | `isExported(package, A)` | `exports` |
| Does module B open the package for deep reflection from A? | `isOpen(package, A)` | `opens` |

## 5. Complete Example: Reading Module Information at Runtime

This example runs as a named module. It inspects the application module, the platform module `java.base`, the `java.lang` package, and the application's descriptor.

### Directory Structure

```text
src/
└── com.example.moduleinfo/
    ├── module-info.java
    └── com/example/moduleinfo/Main.java
```

`src/com.example.moduleinfo/module-info.java`:

```java
module com.example.moduleinfo {
    requires java.logging;
    exports com.example.moduleinfo;
}
```

`src/com.example.moduleinfo/com/example/moduleinfo/Main.java`:

```java
package com.example.moduleinfo;

import java.lang.module.ModuleDescriptor;

public class Main {
    public static void main(String[] args) {
        Module app = Main.class.getModule();
        Module base = String.class.getModule();

        System.out.println("app name = " + app.getName());
        System.out.println("app named = " + app.isNamed());
        System.out.println("base name = " + base.getName());
        System.out.println("app reads java.base = " + app.canRead(base));
        System.out.println("java.lang exported to app = "
                + base.isExported("java.lang", app));
        System.out.println("java.lang open to app = "
                + base.isOpen("java.lang", app));
        System.out.println("app package present = "
                + app.getPackages().contains("com.example.moduleinfo"));
        System.out.println("app layer is boot = "
                + (app.getLayer() == ModuleLayer.boot()));

        ModuleDescriptor descriptor = app.getDescriptor();
        System.out.println("descriptor name = " + descriptor.name());
        System.out.println("requires java.logging = "
                + descriptor.requires().stream().anyMatch(requirement ->
                        requirement.name().equals("java.logging")));
    }
}
```

Compile and run from the directory containing `src/`:

```bash
mkdir -p out
javac --module-source-path src -d out -m com.example.moduleinfo
java --module-path out --module com.example.moduleinfo/com.example.moduleinfo.Main
```

Output:

```text
app name = com.example.moduleinfo
app named = true
base name = java.base
app reads java.base = true
java.lang exported to app = true
java.lang open to app = false
app package present = true
app layer is boot = true
descriptor name = com.example.moduleinfo
requires java.logging = true
```

The output shows that `java.lang` is exported to the application but is not open for deep reflection. These are two distinct permissions. `app.getLayer()` points to the boot layer because the application module was launched in the initial layer.

## 6. Inspecting Classes Running on the Classpath

For classes running on the classpath, `Class.getModule()` returns the unnamed module of the class loader that loaded the class.

```java
Module module = ClasspathMain.class.getModule();

System.out.println("name = " + module.getName());
System.out.println("named = " + module.isNamed());
System.out.println("descriptor = " + module.getDescriptor());
System.out.println("layer = " + module.getLayer());
```

Typical output:

```text
name = null
named = false
descriptor = null
layer = null
```

This helps frameworks distinguish classes belonging to a named module from classes running in an unnamed module. You must not assume that every result of `getModule()` has a name or descriptor.

## 7. Modifying Readability at Runtime with `Module.addReads()`

In addition to reading module graph state, `Module` provides APIs to add certain relationships at runtime:

- `addReads(other)`: adds readability from the current module to the target module.
- `addExports(packageName, other)`: exports a package from the current module to the target module.
- `addOpens(packageName, other)`: opens a package of the current module for deep reflection from the target module.
- `addUses(service)`: adds a service dependence for the current module.

These methods are caller-sensitive: the calling code must execute inside the very module being modified. If another module tries to call them to alter the relationships of a target module, the call can throw `IllegalCallerException`. Agent tools have `Instrumentation.redefineModule` to adjust other modules under instrumentation privileges.

Dynamic changes affect only the module graph and access permissions of the current process; they do not modify `module-info.java` or JARs on disk. For deployment configuration, launcher options such as `--add-reads`, `--add-exports`, and `--add-opens` can also add relationships at startup.

### Example: Adding Readability Without a Static `requires` Declaration

In this example, the application does not declare `requires com.example.library`. The library module is resolved separately using `--add-modules`; the application adds readability at runtime and then uses reflection to invoke an API exported specifically to the application.

`src/com.example.library/module-info.java`:

```java
module com.example.library {
    exports com.example.library to com.example.app;
}
```

`src/com.example.library/com/example/library/Api.java`:

```java
package com.example.library;

public final class Api {
    private Api() { }

    public static String value() {
        return "loaded dynamically";
    }
}
```

`src/com.example.app/module-info.java`:

```java
module com.example.app {
}
```

`src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) throws Exception {
        Module app = Main.class.getModule();
        Module library = ModuleLayer.boot()
                .findModule("com.example.library")
                .orElseThrow(() -> new IllegalStateException("Library module not found"));

        System.out.println("reads before = " + app.canRead(library));
        app.addReads(library);
        System.out.println("reads after = " + app.canRead(library));

        Class<?> api = Class.forName("com.example.library.Api");
        System.out.println(api.getMethod("value").invoke(null));
    }
}
```

Compile both modules:

```bash
mkdir -p out
javac --module-source-path src -d out -m com.example.library,com.example.app
```

Run the application and include `library` in the set of modules to resolve:

```bash
java --module-path out --add-modules com.example.library \
    --module com.example.app/com.example.app.Main
```

Output:

```text
reads before = false
reads after = true
loaded dynamically
```

`--add-modules` causes `library` to be resolved and discoverable in the boot layer. It does not automatically create readability from `app` to `library`; calling `app.addReads(library)` is what adds the read edge at runtime. The package is qualified-exported to `com.example.app`, so once readability is established, the application can access the public API via reflection.

This example illustrates runtime modification. In normal applications, you should declare `requires` statically if a dependency is a required part of the design; use `addReads` only when dynamic linking is truly needed.

## 8. `ModuleLayer` and Module Location at Runtime

`ModuleLayer` is a collection of resolved modules along with their dependency relationships. `ModuleLayer.boot()` returns the boot layer containing the system modules resolved when the runtime starts.

`Module.getLayer()` indicates which layer a module belongs to. From a layer, you can look up a module by name:

```java
ModuleLayer layer = ModuleLayer.boot();
Module javaSql = layer.findModule("java.sql")
        .orElseThrow(() -> new IllegalStateException("java.sql is unavailable"));

System.out.println(javaSql.getName());
```

Custom module layers can be created when an application loads plugins or independent groups of modules. When working with plugins, inspect the module name, layer, class loader, and read/exports/opens relationships rather than merely comparing class names.

## 9. Common Errors and How to Handle Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `getName()` returns `null` | The class belongs to an unnamed module | Check `isNamed()` before using the module name |
| `getDescriptor()` returns `null` | Unnamed modules do not have a module descriptor | Check for `null` before accessing the descriptor |
| `canRead()` is `true` but class cannot be accessed | Readability does not mean the package is exported | Check `isExported` and Java access rules |
| `isExported()` is `true` but deep reflection fails | Export does not replace `opens` | Check `isOpen` or configure `opens` with the appropriate scope |
| `addReads()` throws `IllegalCallerException` | Calling code is not running in the module being modified | Perform the change from within that module or use an appropriate instrumentation mechanism |
| `findModule()` does not find the module | The module has not been resolved into the searched layer | Check the module path and root options such as `--add-modules` |
| Package appears in `getPackages()` but cannot be imported | The package might not be exported | Check the descriptor and `isExported` |

## 10. Usage Guidelines

1. Use `SomeClass.class.getModule()` to determine the actual module containing a class at runtime.
2. Check `isNamed()` before assuming a module has a name or descriptor.
3. Use `getDescriptor()` to read the static configuration of a named module; do not confuse it with runtime modifications.
4. Use `canRead`, `isExported`, and `isOpen` for three distinct questions: readability, API visibility, and deep reflection.
5. Prefer declaring dependencies, exports, and opens explicitly in `module-info.java` for a stable architecture.
6. Use `addReads`, `addExports`, `addOpens`, and `addUses` APIs for deliberate, scope-controlled runtime scenarios.
7. When developing plugin systems, inspect both `ModuleLayer` and class loaders because they affect how modules are loaded and found.

## Summary

- `Class.getModule()` is the starting point for finding the module of a class or interface at runtime.
- `java.lang.Module` provides the name, descriptor, class loader, layer, packages, and module relationship state.
- An unnamed module has `null` for `name`, `descriptor`, and `layer`.
- `canRead`, `isExported`, and `isOpen` check readability, export, and open reflection access.
- `addReads`/`addExports`/`addOpens` APIs can add relationships at runtime, but do not modify compiled descriptors.

## References

- [Java SE 17 API — `Class.getModule()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#getModule())
- [Java SE 17 API — `java.lang.Module`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Module.html)
- [Java SE 17 API — `ModuleLayer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/ModuleLayer.html)
- [Java SE 17 API — `ModuleDescriptor`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/module/ModuleDescriptor.html)