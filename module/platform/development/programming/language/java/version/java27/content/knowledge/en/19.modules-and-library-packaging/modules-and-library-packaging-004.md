# Named modules, unnamed modules, and automatic modules in Java 27

The Java Platform Module System (**JPMS**) lets you organize code and libraries into named modules, declare dependencies, and decide which packages are public API. A modern Java program does not have to be fully modularized: code on the **class path** is still supported, and a JAR without a descriptor can be used as an **automatic module** on the **module path**. Therefore, understanding all three module forms is essential when developing libraries, integrating dependencies, or migrating an application to a modular structure.

This lesson belongs to the **Modules and Library Packaging** chapter of the **Java 27 and related topics** learning module. The content focuses solely on standardized JPMS mechanisms currently in force; it does not use internal APIs or preview features. Concepts originating in Java 9 remain active parts of the platform and are presented to explain interoperability, **not as a recommendation to keep creating dependencies lacking module contracts when better options exist**.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **explicit named modules**, **automatic modules**, and **unnamed modules**.
- Understand the difference between `--module-path` and `--class-path` at compile time and runtime.
- Write `module-info.java` with `requires`, `exports`, `opens`, and basic directives.
- Explain why a module that **reads** a dependency may still not have access to all packages of that dependency.
- Compile, package, and run two named modules using `javac`, `jar`, and `java`.
- Use a named module from a program on the class path and place an unmodularized JAR onto the module path when transitioning.
- Identify the limitations of automatic modules, module naming errors, overlapping packages, reflection issues, and `jlink` constraints.
- Plan a migration path from a class path configuration to explicit modules without breaking library contracts.

## 2. How do modules, packages, and JARs differ?

Three concepts often appear together but solve different problems:

| Concept | Role | Example |
|---|---|---|
| **Package** | Group of classes/interfaces and name management | `com.example.greetings` |
| **JAR** | File format storing classes, resources, and metadata | `greetings.jar` |
| **Module** | Unit for dependency configuration and API encapsulation | `com.example.greetings` |

A module typically contains multiple packages, of which only some are exported via `exports`. A JAR is a **container**: it can be a modular JAR with `module-info.class`, a regular JAR placed on the class path, or treated as an automatic module when placed on the module path.

**A JAR is not synonymous with a module.** The same JAR can be classified differently depending on its contents and how it is placed into the runtime environment.

Conceptual layout of a library:

```text
com.example.greetings (module)
├── com.example.greetings
│   └── Greeter.java                 // Client-facing API
└── com.example.greetings.internal
    └── MessageFormatter.java       // Internal implementation
```

If the descriptor only has `exports com.example.greetings`, other modules can use eligible public types in the API package but cannot by default import classes in the `.internal` package.

## 3. Why does JPMS need three kinds of modules?

JPMS must satisfy two goals simultaneously:

1. **Clear module design for modern code:** libraries have stable names and explicitly declare dependencies, APIs, and reflection openings.
2. **Allowing unmodularized code to keep working and migrate incrementally:** many applications and libraries still use the class path or JARs without descriptors.

Three kinds of modules support these cases:

| Kind | Origin | Named? | Has `module-info.class`? | Typical location |
|---|---|---|---|---|
| **Explicit named module** | Module declared with `module-info.java` | Yes | Yes | Module path or runtime image |
| **Automatic module** | JAR without a descriptor placed on the module path | Yes | No | Module path |
| **Unnamed module** | Classes/JARs on the class path, associated with an unnamed module by the class loader | No | No | Class path |

Common point of confusion: **an automatic module is still a named module**. The term `named module` in documentation is sometimes used broadly to cover both explicit and automatic modules; when precision matters, specify **explicit named** or **automatic named**.

## 4. Explicit named module: explicitly declared module

An explicit named module defines its module descriptor via `module-info.java`. When compiled, it becomes `module-info.class`.

Example:

```java
module com.example.greetings {
    exports com.example.greetings;
}
```

The module name is `com.example.greetings`. `exports` allows code in other modules to access types and members permitted by Java access rules from package `com.example.greetings`, provided the consuming module also reads this module.

An application module depending on it:

```java
module com.example.app {
    requires com.example.greetings;
}
```

Here:

- `requires` expresses a dependency by module name.
- `exports` expresses which API package is available to clients.
- The two directives have **different roles** and usually work together.

### 4.1. Descriptors do not contain methods or classes

`module-info.java` uses module declaration syntax, not an ordinary Java class. You do not define constructors or methods in this file. APIs and implementations remain inside Java packages.

### 4.2. No need to write `requires java.base`

Module `java.base` is the foundation of Java modules and is implicitly read by language rules. Normally you do not need to write:

```java
// No need to add manually in every module:
// requires java.base;
```

However, if you use another module, such as `java.sql`, declare the appropriate dependency in the descriptor:

```java
module com.example.database.client {
    requires java.sql;
}
```

Using `java.sql` here is merely an example of a current standard module, unrelated to any specific driver library.

## 5. Readability and accessibility: two separate layers of checks

In JPMS, for code in module A to use a public class from module B, the main conditions normally required are:

1. Module A **reads** module B (*readability*).
2. The package containing that class is **exported** by B to A.
3. The class/member has appropriate Java visibility (e.g., public class and public method).
4. The class is present in the module configuration being compiled/run.

Diagram:

```mermaid
flowchart LR
    A["Module A"] -->|"requires B: readability"| B["Module B"]
    B -->|"exports api package"| P["B.api: public API"]
    B --- I["B.internal: not exported"]
    A -. "Cannot import via JPMS" .-> I
```

Example descriptor:

```java
module com.example.library {
    exports com.example.library.api;
}
```

A `public` class in `com.example.library.internal` still **does not automatically become part of the module's API** just because it carries the `public` keyword.

**Important distinction:** `requires` creates a module read relationship; `exports` controls normal accessibility of public/protected types and members across modules. `opens` relates to reflection and does not replace `exports` for compile-time `import` statements.

## 6. Key directives in `module-info.java`

| Directive | Meaning | When used |
|---|---|---|
| `requires other.module;` | Read another module | Direct dependency |
| `requires transitive other.module;` | Propagates readability of the dependency to modules reading the current module | Library exposing a dependency's types in its API |
| `requires static other.module;` | Dependency required at compile time but not mandatory to resolve at runtime | A genuinely runtime-optional dependency with proper design |
| `exports p;` | Export package `p` to other modules | General API |
| `exports p to m;` | Export package `p` only to module `m` | API with restricted consumers |
| `opens p;` | Allow deep reflection into package `p` at runtime | Frameworks with legitimate needs |
| `opens p to m;` | Open package `p` only to module `m` | Scoped reflection |
| `uses ServiceType;` | Declare that the module consumes a service | ServiceLoader |
| `provides ServiceType with Impl;` | Declare one or more providers for a service | Plugin/service implementation |

Example combining several directives:

```java
module com.example.store {
    requires java.logging;

    exports com.example.store.api;
    opens com.example.store.model to com.example.serializer;
}
```

This example illustrates the concept. To compile a descriptor containing `opens ... to com.example.serializer`, you must have packages/modules matching the scenario and handle corresponding compiler messages. **Do not copy an illustrative example and expect every hypothetical module to exist automatically.**

### 6.1. `requires transitive` does not automatically export all packages

Suppose `com.example.facade` declares:

```java
module com.example.facade {
    requires transitive com.example.greetings;
    exports com.example.facade;
}
```

Another module with `requires com.example.facade` can be granted readability to `com.example.greetings`. However, it can still access only the packages that `com.example.greetings` actually exports to it. `requires transitive` **does not turn a dependency's internal packages into public API**.

### 6.2. `requires static` is not an arbitrary fix for missing modules

With `requires static`, the dependency is required at compile time but does not have to be resolved at runtime. If runtime code actually invokes a class from that dependency when the dependency is absent, the application can still fail. Use this directive only when the execution flow is designed to handle an optional dependency.

### 6.3. `opens` differs from `exports`

A reflection framework may need access to non-public fields or constructors. `opens` permits deep reflection under JPMS rules; `exports` only serves normal access and reflective access to eligible public members.

```java
module com.example.model {
    exports com.example.model.api;
    opens com.example.model.internal to com.example.serializer;
}
```

`com.example.model.internal` does not thereby become a package that can be imported from normal code in `com.example.serializer`.

## 7. How do module path and class path differ?

### 7.1. Class path

`--class-path` (or `-cp`) specifies locations containing classes/JARs under the traditional class-loading model. Code loaded from the class path typically belongs to the **unnamed module** of the corresponding class loader.

```bash
java --class-path classes Main
```

When using the class path, a JAR with automatic module name metadata does not become an automatic module just because of its manifest attribute. **Where the JAR is placed determines its role.**

### 7.2. Module path

`--module-path` (or `-p`) provides locations to find named modules: modular JARs, exploded modules, or JARs treated as automatic modules.

```bash
java --module-path modules --module com.example.app/com.example.app.Main
```

`--module` (abbreviated `-m`) identifies the module and, if needed, the class containing the `main` method.

### 7.3. The module path is not a "renamed class path"

Putting JARs on the module path can change:

- The module names the JVM uses for resolution.
- Readability relationships and export/open permissions.
- How package conflicts are detected.
- Conditions for reflection to access non-public members.
- The ability to build a runtime image with tools like `jlink`.

Therefore, changing every `-cp` to `-p` without checking dependencies and packages can prevent the program from running.

## 8. Complete example: two explicit named modules

Create two modules:

- `com.example.greetings`: library exporting a greeting API.
- `com.example.app`: application calling the library.

### 8.1. Directory layout

```text
project/
├── src/
│   ├── com.example.greetings/
│   │   ├── module-info.java
│   │   └── com/example/greetings/Greeter.java
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/Main.java
├── build/
│   ├── com.example.greetings/
│   └── com.example.app/
└── dist/
```

`build` and `dist` are output directories created by the learner; they are not source content files of the lesson in the repository.

### 8.2. Library module: `module-info.java`

File `src/com.example.greetings/module-info.java`:

```java
module com.example.greetings {
    exports com.example.greetings;
}
```

File `src/com.example.greetings/com/example/greetings/Greeter.java`:

```java
package com.example.greetings;

import java.util.Objects;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        Objects.requireNonNull(name, "name");
        return "Xin chào, " + name + "!";
    }
}
```

### 8.3. Application module: `module-info.java`

File `src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.greetings;
}
```

File `src/com.example.app/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.greetings.Greeter;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Greeter.greet("Java 27"));
    }
}
```

### 8.4. Compiling with `javac`

From the `project` directory, create output directories first. Example on PowerShell:

```powershell
New-Item -ItemType Directory -Force build/com.example.greetings, build/com.example.app, dist | Out-Null
```

On POSIX shells like Bash, you can use:

```bash
mkdir -p build/com.example.greetings build/com.example.app dist
```

Compile the library:

```bash
javac -d build/com.example.greetings src/com.example.greetings/module-info.java src/com.example.greetings/com/example/greetings/Greeter.java
```

Compile the application, specifying the module path containing the compiled module:

```bash
javac --module-path build -d build/com.example.app src/com.example.app/module-info.java src/com.example.app/com/example/app/Main.java
```

Run:

```bash
java --module-path build --module com.example.app/com.example.app.Main
```

Output:

```text
Xin chào, Java 27!
```

**Explanation:** `build` contains subdirectories, each an exploded module with `module-info.class` at its root. When compiling the application, the compiler sees `com.example.greetings` via the module path. When running, the JVM resolves the application module along with its declared dependencies.

### 8.5. Packaging into modular JARs

Create JARs for the library and application:

```bash
jar --create --file dist/com.example.greetings.jar -C build/com.example.greetings .
jar --create --file dist/com.example.app.jar -C build/com.example.app .
```

Inspect the descriptors in the JARs:

```bash
jar --describe-module --file dist/com.example.greetings.jar
jar --describe-module --file dist/com.example.app.jar
```

Run with the JAR directory on the module path:

```bash
java --module-path dist --module com.example.app/com.example.app.Main
```

The output is still:

```text
Xin chào, Java 27!
```

The library JAR has `module-info.class`, so it is an **explicit named module**. It does not depend on whether the JAR filename matches the module name exactly; the official name comes from the descriptor.

## 9. Unnamed module: code on the class path

An **unnamed module** is JPMS's mechanism for code that does not reside in a named module. Classes and JARs placed on the traditional class path are associated with an unnamed module managed by the class loader.

Key characteristics:

- Has no module name to write after `requires`.
- Has no separate `module-info.java`.
- Every unnamed module **reads every observable module** per platform rules; however, readability does not automatically ensure every named module on the module path has been **resolved**.
- An unnamed module **exports** and **opens** its packages.
- Classes in an unnamed module can use exported APIs from eligible resolved named modules.
- A named module **cannot write a `requires` directive pointing to an unnamed module**.

### 9.1. Example checking a class's module

File `LegacyMain.java`:

```java
public class LegacyMain {
    public static void main(String[] args) {
        Module current = LegacyMain.class.getModule();

        System.out.println("Named: " + current.isNamed());
        System.out.println("Name: " + current.getName());
    }
}
```

Compile and run on the class path:

```bash
javac LegacyMain.java
java --class-path . LegacyMain
```

Output:

```text
Named: false
Name: null
```

`getName()` returns `null` for an unnamed module. This is one way to identify it at runtime; when an application uses custom class loaders, do not assume there is only a single unnamed module in the entire JVM.

### 9.2. Do not confuse unnamed module with unnamed package

A `LegacyMain` class without a `package` declaration belongs to the **unnamed package**. However, a class with `package com.example.legacy;` can still belong to an **unnamed module** if loaded from the class path.

The word "unnamed" here refers to different levels:

- **Unnamed package:** a class with no package name.
- **Unnamed module:** a class not belonging to a named module.

A class-path application can still organize packages fully following standard Java conventions.

### 9.3. Why must the class path still be understood?

Many libraries are distributed as JARs without descriptors; build tools and deployment environments may also use the class path. Understanding unnamed modules helps you **integrate, diagnose, and migrate** those components—it does not mean you should arbitrarily drop module boundaries when designing a library that needs strong encapsulation.

## 10. Unnamed client using an explicit named module

A client on the class path wanting to use `com.example.greetings` must ensure the library module is resolved and its API package is exported.

Continue using `dist/com.example.greetings.jar` from section 8.

Create `legacy-src/LegacyClient.java`:

```java
import com.example.greetings.Greeter;

public class LegacyClient {
    public static void main(String[] args) {
        System.out.println(Greeter.greet("Client class path"));
    }
}
```

Create `build/legacy-client` beforehand, e.g., in PowerShell:

```powershell
New-Item -ItemType Directory -Force build/legacy-client | Out-Null
```

Compile:

```bash
javac --module-path dist --add-modules com.example.greetings -d build/legacy-client legacy-src/LegacyClient.java
```

Run:

```bash
java --module-path dist --add-modules com.example.greetings --class-path build/legacy-client LegacyClient
```

Output:

```text
Xin chào, Client class path!
```

### 10.1. Why is `--add-modules` needed?

`--module-path dist` specifies where modules **can be found**. It does not mean the JVM resolves **every** module in that directory into the graph by default.

`--add-modules com.example.greetings` selects this module as an additional root, ensuring it is resolved and available for the client in the unnamed module to use. Once the library is resolved, package `com.example.greetings` is exported, so class-path code can access its public API.

Do not confuse:

- `--module-path`: where to find modules.
- `--add-modules`: add modules to the root set for resolution.
- `requires` in a descriptor: declare a dependency of a named module.

## 11. Reverse limitation: a named module using the class path

An explicit named module **cannot** write:

```java
// Invalid: there is no module name corresponding to "classpath".
// module com.example.app {
//     requires ALL-UNNAMED;
// }
```

`ALL-UNNAMED` is a special token accepted by certain launcher options, **not a valid module name to put in a `requires` directive**.

If an explicit module application needs to use code available only on the class path, sustainable approaches are typically:

1. Find a library version with an explicit module descriptor.
2. If unavailable, see if the library can safely run as an **automatic module** on the module path.
3. Convert/package a dependency with a verified module descriptor if you control the code or have a valid build path.

There are temporary compatibility options, such as `--add-reads com.example.app=ALL-UNNAMED` in appropriate contexts, but they are ways to **adjust the module graph at compile/run time**, not substitutes for explicit dependency design. Nor do they create a module name you can put in `requires`.

## 12. Automatic module: descriptorless JAR on the module path

An **automatic module** is a transition mechanism for a JAR without `module-info.class` when placed on the module path. JPMS synthesizes a logical descriptor and assigns a name to the JAR.

Important properties of an automatic module:

1. It is a **named module** even though the JAR has no explicit descriptor.
2. Its name comes from the `Automatic-Module-Name` manifest attribute if present; otherwise, the name is derived from the JAR filename.
3. The module is considered to read all modules in the configuration; when loaded into the JVM, it also reads unnamed modules.
4. When loaded into the JVM, all packages of an automatic module are treated as **exported** and **open**.
5. It lacks the strict API boundaries of an explicit module deliberately declaring each `exports`/`opens`.
6. Using an automatic module is an **integration/transition** step, not a replacement for a long-term module descriptor when encapsulation control is needed.

### 12.1. Note on the `ModuleDescriptor` API

An easily misunderstood technical detail: `ModuleDescriptor.exports()` and `opens()` on an automatic module may return empty sets even though at runtime its packages are treated as exported and open under automatic module rules. Therefore, **do not infer that "empty `exports()`" means packages are closed** if the descriptor has `isAutomatic() == true`.

You can inspect:

```java
Module module = SomeLibraryClass.class.getModule();

System.out.println(module.getName());
System.out.println(module.isNamed());

var descriptor = module.getDescriptor();
System.out.println(descriptor != null && descriptor.isAutomatic());
```

In the illustrative snippet, `SomeLibraryClass` represents a class from a specific library and must be replaced with an actual class name when used.

## 13. `Automatic-Module-Name` and deriving names from JARs

### 13.1. Preferring the name declared in the manifest

A JAR without `module-info.class` can declare:

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy
```

When the JAR is placed on the module path, the module name used is `com.example.legacy`. This is a **manifest attribute**, not the contents of `module-info.java`.

Benefits:

- The module name does not depend on how the JAR file is named across version changes.
- An explicit module application can declare `requires com.example.legacy;`.
- Makes it easier to plan migrating the library to an explicit module while keeping the same name.

However, **`Automatic-Module-Name` does not automatically provide strong encapsulation**. The library remains an automatic module until it has a proper explicit descriptor.

### 13.2. When `Automatic-Module-Name` is absent

If a JAR lacks both a descriptor and that attribute, the module name is derived from the filename.

Conceptual examples:

| JAR filename | Derived module name |
|---|---|
| `simple-tool.jar` | `simple.tool` |
| `text-utils-1.2.jar` | `text.utils` |
| `customer_api.jar` | `customer.api` |

The rules include stripping the `.jar` extension, stripping recognized version suffixes, replacing non-alphanumeric characters with dots, and collapsing consecutive dots. Invalid or colliding names can cause errors.

**Do not guess the name** of an arbitrary JAR. Use the tool:

```bash
jar --describe-module --file path/to/library.jar
```

The output tells you whether the JAR has a descriptor or is recognized as an automatic module, along with the associated module name.

### 13.3. Same JAR, two placement options

| Where a descriptorless JAR is placed | How JPMS treats it |
|---|---|
| `--class-path library.jar` | Classes belong to the class loader's unnamed module |
| `--module-path library.jar` | JAR can become a named automatic module |
| JAR with `module-info.class` on module path | Explicit named module |

Outcome also depends on JAR contents: for example, a JAR containing classes in the unnamed package may be invalid to put on the module path as an automatic module. Putting a JAR on the module path is not always a guaranteed-success operation.

## 14. Example: building an automatic module with a stable name

This section is an **independent example** using module name `com.example.legacy` and application `com.example.autocli`.

### 14.1. Creating a library without `module-info.java`

Source layout:

```text
legacy-src/
└── com/example/legacy/Formatter.java

legacy-manifest.mf

src/
└── com.example.autocli/
    ├── module-info.java
    └── com/example/autocli/Main.java
```

File `legacy-src/com/example/legacy/Formatter.java`:

```java
package com.example.legacy;

public final class Formatter {
    private Formatter() {
    }

    public static String label(int number) {
        return "Mã #" + number;
    }
}
```

This library **has no** `module-info.java`.

File `legacy-manifest.mf` (save as plain text, leaving a blank line after the final attribute line):

```text
Manifest-Version: 1.0
Automatic-Module-Name: com.example.legacy

```

### 14.2. Compiling and packaging the JAR

Create `legacy-classes` and `auto-modules` directories first. With PowerShell:

```powershell
New-Item -ItemType Directory -Force legacy-classes, auto-modules | Out-Null
```

With Bash:

```bash
mkdir -p legacy-classes auto-modules
```

Compile the library class:

```bash
javac -d legacy-classes legacy-src/com/example/legacy/Formatter.java
```

Package the JAR with the manifest:

```bash
jar --create --file auto-modules/legacy-formatter.jar --manifest legacy-manifest.mf -C legacy-classes .
```

Inspect:

```bash
jar --describe-module --file auto-modules/legacy-formatter.jar
```

Because the JAR has no `module-info.class` yet sets `Automatic-Module-Name` in the manifest, JPMS can recognize it as an automatic module named `com.example.legacy` when placed on the module path.

### 14.3. Creating an explicit module application depending on the automatic module

File `src/com.example.autocli/module-info.java`:

```java
module com.example.autocli {
    requires com.example.legacy;
}
```

File `src/com.example.autocli/com/example/autocli/Main.java`:

```java
package com.example.autocli;

import com.example.legacy.Formatter;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Formatter.label(27));
    }
}
```

Create the application compilation directory **outside** `auto-modules` (PowerShell):

```powershell
New-Item -ItemType Directory -Force build/com.example.autocli | Out-Null
```

Or Bash:

```bash
mkdir -p build/com.example.autocli
```

Compile the application:

```bash
javac --module-path auto-modules -d build/com.example.autocli src/com.example.autocli/module-info.java src/com.example.autocli/com/example/autocli/Main.java
```

Package the application into a modular JAR and place it in the same module directory as the automatic JAR:

```bash
jar --create --file auto-modules/com.example.autocli.jar -C build/com.example.autocli .
```

Run with a module path containing only the packaged modules:

```bash
java --module-path auto-modules --module com.example.autocli/com.example.autocli.Main
```

Output:

```text
Mã #27
```

**Explanation:** app is an explicit named module; the dependency JAR is an automatic named module. `requires com.example.legacy` is valid because the JAR on the module path has a module name, even without an explicit descriptor.

### 14.4. Limitations of the example

`Formatter` can be used through the automatic module because all packages of an automatic module are treated as exported. If the library has many internal packages, they may also be exported/opened, contrary to strict encapsulation goals. When converting the library into an explicit module, the author should only `exports` intentional API packages and specify what needs `opens` for frameworks.

## 15. Direct comparison of the three module forms

| Criterion | Explicit named | Automatic named | Unnamed |
|---|---|---|---|
| Module name | Declared in descriptor | Manifest or derived from JAR name | None |
| `module-info.class` | Yes | No | No |
| Typical location | Module path / runtime image | Module path | Class path |
| Dependencies | Declared via `requires` and module graph | Resolved by JVM with broad read rules | Does not declare `requires` |
| Reading other modules | Per graph, `requires`, and granted readability | Reads modules in configuration, and unnamed at runtime | Reads observable modules per unnamed rules |
| Exported packages | Only packages exported per descriptor | All packages treated as exported | All packages exported |
| Opened packages | Per `opens` / `open module` | All packages treated as open | All packages open |
| Can be target of `requires` | Yes | Yes | No |
| Suitable for stable module API | Yes | Transition step only | Provides no module descriptor |
| Linked directly into runtime image by `jlink` | Possible, if graph is linkable | No | Not as a module |

The table describes standard JPMS compile/runtime behavior. Tools may provide extra options to adjust the graph, but that does not turn an unnamed module into an explicit module or add a descriptor to an automatic JAR.

## 16. Readability, resolution, and access are not the same thing

A common mental error is: "If the JVM sees the JAR, every class in the JAR must be usable." In reality there are several steps:

```mermaid
flowchart TD
    A["Is JAR/module on search path?"] --> B{"Is module resolved?"}
    B -->|No| C["Module not yet in graph"]
    B -->|Yes| D{"Does caller module read dependency?"}
    D -->|No| E["Readability error"]
    D -->|Yes| F{"Is package exported to caller?"}
    F -->|No| G["Not accessible as public API"]
    F -->|Yes| H{"Does Java visibility allow it?"}
    H -->|No| I["private/package-private/protected restriction"]
    H -->|Yes| J["Normal access allowed"]
```

### 16.1. Resolution

A module on `--module-path` is not necessarily added to the module graph. `requires` from root modules or `--add-modules` can make a module part of the resolved configuration.

### 16.2. Readability

A named module may need to declare `requires`, receive `requires transitive` from the graph, or be granted readability by an appropriate mechanism.

### 16.3. Accessibility

Even when a module is read, only appropriately exported packages can be accessed normally from other modules. Java modifiers such as `public` and `private` still apply.

### 16.4. Reflection

Deep reflection has its own rules involving `opens`, `open module`, automatic/unnamed modules, and runtime override options. Do not assume `exports` permits all forms of reflective access.

## 17. Encapsulation and reflection when migrating libraries

Some frameworks need to access non-public fields, constructors, or methods via reflection. With an explicit module, you must decide which packages are opened:

```java
module com.example.inventory {
    exports com.example.inventory.api;
    opens com.example.inventory.model to com.example.serializer;
}
```

In this example:

- Clients use the API in `com.example.inventory.api`.
- The serializer is allowed deep reflection into `com.example.inventory.model` under module rules.
- Unspecified modules do not automatically receive the same deep open access.

### 17.1. `open module`

You can declare:

```java
open module com.example.openmodel {
    exports com.example.openmodel.api;
}
```

`open module` opens every package for deep reflection at runtime, yet **does not automatically export all packages for normal importing by other code**. This is a broad decision; if only one package needs reflection, `opens package to specific.module` is more restrictive.

### 17.2. Automatic/unnamed modules have weaker boundaries

Because automatic and unnamed modules open packages under their own rules, an application may work while a dependency is an automatic JAR yet fail with reflection errors when that dependency becomes an explicit module without declaring appropriate `opens`.

The proper fix is to identify which framework needs access and update descriptors/architecture. Do not default to options that open every package or code accessing internal APIs as a long-term solution.

## 18. `ServiceLoader` in a modularized library

JPMS supports a provider-based service model through `uses` and `provides`. Here is a brief example showing that a module descriptor can describe more structure than ordinary dependencies.

API module:

```java
module com.example.service.api {
    exports com.example.service.api;
}
```

Suppose package `com.example.service.api` has interface `FormatterService`:

```java
package com.example.service.api;

public interface FormatterService {
    String format(String input);
}
```

Provider module:

```java
module com.example.service.provider {
    requires com.example.service.api;

    provides com.example.service.api.FormatterService
        with com.example.service.provider.DefaultFormatter;
}
```

Consumer module:

```java
module com.example.service.consumer {
    requires com.example.service.api;
    uses com.example.service.api.FormatterService;
}
```

`ServiceLoader` can locate providers according to the module configuration and appropriate service binding. **You do not necessarily have to export the package containing the provider implementation**, because the provider is declared via `provides` under service rules. A complete plugin system also needs to handle whether provider modules are brought into the configuration, module layers, and cases where no provider is found.

This example only illustrates descriptors, not a full `ServiceLoader` program. The focus of this lesson remains the three kinds of modules and their boundaries.

## 19. Identifying modules at runtime

Java provides current APIs in `java.lang.Module` and `java.lang.module.ModuleDescriptor` to inspect a class's module.

Standalone method example:

```java
static void inspect(Class<?> type) {
    Module module = type.getModule();

    System.out.println("Class: " + type.getName());
    System.out.println("Named: " + module.isNamed());
    System.out.println("Module name: " + module.getName());

    var descriptor = module.getDescriptor();

    if (descriptor != null) {
        System.out.println("Automatic: " + descriptor.isAutomatic());
        System.out.println("Open: " + descriptor.isOpen());
    } else {
        System.out.println("Unnamed module (no descriptor)");
    }
}
```

Run it on an application class, a dependency class, and `String.class` to compare. `String.class` belongs to `java.base`, a platform named module.

Notes:

- `Class.getModule()` returns the `Module` object for that class.
- `Module.isNamed()` identifies whether the module is named.
- `Module.getName()` returns `null` for an unnamed module.
- `Module.getDescriptor()` can return `null` for an unnamed module.
- `ModuleDescriptor.isAutomatic()` distinguishes automatic from explicit named modules.

Module inspection is useful for diagnostics, but normal business logic should not branch on "automatic vs. explicit" just to compensate for unclear dependency design.

## 20. Diagnostic and module inspection tools

### 20.1. `jar --describe-module`

```bash
jar --describe-module --file dist/com.example.greetings.jar
```

Used to check whether a JAR has a descriptor and view published module information.

### 20.2. `java --list-modules`

```bash
java --list-modules
```

This command lists modules found in the current runtime image. It does not automatically list every JAR you downloaded or every JAR in an arbitrary directory.

### 20.3. `java --show-module-resolution`

```bash
java --show-module-resolution --module-path dist --module com.example.app/com.example.app.Main
```

This option prints module resolution details, useful for tracing dependencies and which modules were selected as roots.

### 20.4. `jdeps`

`jdeps` helps analyze class/JAR dependency relationships to assist modularization assessments:

```bash
jdeps --module-path dist --module com.example.app
```

Results must be read alongside actual descriptors; static analysis tools do not prove that all reflection paths or dynamic loading are fully described.

### 20.5. `java --validate-modules`

```bash
java --module-path dist --validate-modules
```

Can help detect certain module issues on the module path. You still need to compile, run, and test the application; no single command proves the entire graph is valid across all environments.

## 21. Common errors and how to handle them

| Symptom | Possible cause | How to check |
|---|---|---|
| `module not found` | Module missing from module path, wrong name, or unresolved | Check `--module-path`, descriptor, automatic name, `jar --describe-module` |
| `package ... is not visible` | Caller does not read dependency or package not exported | Check `requires`, `exports`, qualified exports |
| `does not read` in compiler/runtime message | Missing readability | Add dependency matching the contract |
| `ClassNotFoundException` / `NoClassDefFoundError` | Class not in appropriate environment or missing dependency | Check class/module path and runtime graph |
| `InaccessibleObjectException` | Deep reflection into unopened package | Check `opens`/which framework needs access |
| JAR works on class path but fails on module path | Overlapping packages, wrong module name, differing descriptor/reflective access | Inspect JAR with `jar`, analyze graph |
| Two libraries share the same module name | Colliding automatic JAR/manifest names or descriptors | Change version, pick library with stable name |
| Split package between named modules | Same package appears in multiple related modules, causing resolution/compile conflict | Separate, rename packages, or replace dependency |
| `jlink` rejects an automatic module | Automatic modules cannot be linked directly | Use explicit modular dependency or another runtime strategy |
| Code in explicit module needs a class on the class path | Named module cannot `requires` an unnamed module | Consider automatic/explicit module or controlled transition |

### 21.1. Split packages

A **split package** occurs when a package has classes spread across multiple modules/JARs. Under JPMS, split packages across named modules can cause conflicts when resolving the module graph or compiling types. Do not design libraries with multiple named modules owning the same package just because the class path used to allow splitting like that.

### 21.2. Colliding module names

Two JARs with different filenames can still produce the same automatic module name. For example, `data-utils-1.0.jar` and `data-utils-2.0.jar` may both derive `data.utils`. Placing both on the same module path can cause errors or cause one version to shadow the other depending on lookup mechanisms and context. You must resolve the dependency graph to **one explicitly chosen version**.

### 21.3. Do not overuse `--add-exports` and `--add-opens`

These two options can help with compatibility or diagnostics:

- `--add-exports` adjusts compile/runtime access within an appropriate scope.
- `--add-opens` adjusts runtime deep reflection permissions.

However, relying on unnecessary access widening weakens module boundaries. When building a library, prefer writing proper descriptors rather than putting flags that open internal packages into every deployment command.

## 22. Automatic modules and `jlink`

`jlink` creates custom runtime images from a module graph. It is a useful tool when an application has appropriately modularized dependencies.

However, **an automatic module cannot be linked directly into a runtime image by `jlink`** like an explicit module. An application may compile and run with an automatic JAR on the module path yet still be rejected by the link tool.

If you encounter an error like:

```text
Error: automatic module cannot be used with jlink: some.module
```

Practical ways to handle it:

1. Find a library release that has an explicit module descriptor.
2. If you control the library source, build and test an appropriate module descriptor.
3. If the dependency cannot yet be modularized, use another packaging/distribution strategy with an appropriate runtime; do not pretend an automatic module is an explicit module.
4. Re-verify services, reflection, resources, and packages after conversion.

Do not "fix" this simply by adding the automatic module name to `--add-modules`: that does not create the explicit descriptor `jlink` requires.

## 23. Migration roadmap for libraries and applications

You can migrate incrementally without converting every dependency at once:

```mermaid
flowchart TD
    A["Class path / unnamed module application"] --> B["Inventory dependencies and packages"]
    B --> C["Check modular JARs and module names"]
    C --> D["Test remaining dependencies as automatic modules"]
    D --> E["Create module-info.java for owned modules"]
    E --> F["Verify requires / exports / opens / services"]
    F --> G["Compile and test on module path"]
    G --> H["Package and check runtime / jlink if needed"]
```

### Step 1. Inventory dependencies

Identify which JARs are used, their versions, package names, and reflection/service-loading mechanisms. Check whether libraries already ship explicit modular JARs.

### Step 2. Stabilize module names

For libraries that are not yet explicit modules but need to be called from modularized applications, `Automatic-Module-Name` is a transitional way to stabilize the name. If modifying a library yourself, ensure the module name is compatible with the planned future explicit module name.

### Step 3. Modularize owned components one by one

Add `module-info.java` to your application or library, exporting only API packages, declaring `requires` explicitly, and using `opens` only where genuinely required.

### Step 4. Verify at compile time and runtime

Errors to look for:

- Missing or misspelled module dependencies.
- Unexported packages.
- Reflection targeting unopened packages.
- Service providers not discovered.
- Duplicate packages across dependencies.
- Runtime image failing to link automatic modules.

### Step 5. Preserve upgradeability

When replacing an automatic module with an explicit module, try to keep the module name stable; if removing an export for a package previously used unintentionally, assess client impact and establish a versioning/migration plan.

**Not every application has to convert to JPMS.** When packaging a library for third parties, the important thing is defining compatibility targets and dependency manageability. Avoid mechanically modularizing just to have a `module-info.java`.

## 24. Common misconceptions

| Misconception | Reality |
|---|---|
| A "named module" always has `module-info.class` | Automatic modules have names without an explicit descriptor |
| A JAR on the class path becomes automatic if its manifest sets a name | Automatic modules form when descriptorless JARs are placed on the module path |
| Every JAR on the module path is an explicit module | JARs without descriptors are typically automatic modules |
| `requires` means access to all packages | Also depends on `exports` and Java visibility |
| `opens` means clients can `import` the package | `opens` serves reflective access, not compile-time exports |
| `public class` means public API across modules | The package containing the class must be appropriately exported |
| Class path no longer works in Java 27 | Class path and unnamed modules remain supported |
| Unnamed modules only contain classes in the unnamed package | Classes in named packages can still belong to an unnamed module |
| Unnamed modules can write `requires` in `module-info` | Unnamed modules have no explicit descriptor |
| Automatic modules have the same encapsulation as explicit modules | Automatic modules treat all packages as exported and open |
| `Automatic-Module-Name` creates an explicit modular JAR | It only stabilizes the automatic module's name |
| `--module-path` always resolves all JARs found there | Resolution is driven by roots and the dependency graph |
| The JVM never needs `--add-modules` | Class-path code may need to add root modules |
| `jlink` works with any automatic module | Automatic modules cannot be linked directly |
| Empty `ModuleDescriptor.exports()` means an automatic module exports nothing | Automatic modules receive special runtime handling |
| Module name always matches the JAR filename | Explicit uses the descriptor name; automatic uses manifest/derived name |
| Modularization eliminates the need for tests | You must still test reflection, resources, services, and compatibility |

## 25. Practice exercises

### Exercise 1. Identify module kinds

Classify the following cases:

1. `com.example.shop.jar` containing `module-info.class`, placed on the module path.
2. `legacy-utils.jar` without a descriptor, placed on the class path.
3. `legacy-utils.jar` without a descriptor, placed on the module path.
4. A class loaded from `--class-path classes`.
5. A JAR without a descriptor whose manifest contains `Automatic-Module-Name`, placed on the class path.

Explain the role of module names and file placement.

### Exercise 2. Write two explicit modules

Create module `com.example.mathlib` exporting package `com.example.mathlib` with class `Calculator` having method `sum(int, int)`. Create module `com.example.app` using it via `requires`. Compile and run on the module path.

### Exercise 3. Test `exports`

In the library from Exercise 2, create package `com.example.mathlib.internal` with a public class `HiddenMath` without exporting the package. Try importing the class from the application module and explain the error. Then consider why you should not just export the internal package to "make the error go away."

### Exercise 4. Client on the class path

Compile a `LegacyClient` on the class path that calls the API from module `com.example.mathlib`. Use `--module-path` and `--add-modules` appropriately. Explain why merely adding the module directory to the path is not enough in all cases.

### Exercise 5. Automatic JAR

Package a JAR without `module-info.class` but with manifest `Automatic-Module-Name: com.example.legacy`. Run `jar --describe-module`, then create an explicit module application with `requires com.example.legacy;`. Compare the behavior when placing the JAR on the class path.

### Exercise 6. Automatic module names and versions

Create a JAR named `reports-utils-1.0.jar` and check the derived module name. Rename it to `reports-utils-2.0.jar` and compare. Then add `Automatic-Module-Name` with a different name to see that the manifest takes precedence over the filename-derived name.

### Exercise 7. Readability and `exports`

Suppose module A `requires B`; B has an exported package `b.api` and an unexported package `b.internal`. Can module A import a `public class` in each package? If using deep reflection into `b.internal`, which additional directive must be considered?

### Exercise 8. Diagnose a package conflict

Two JAR libraries both contain package `com.example.common`. When putting both on the module path, what error might occur? Propose a fix that does not depend on JAR search order.

### Exercise 9. Inspect modules at runtime

Write a method printing `type.getModule().getName()`, `isNamed()`, and `getDescriptor().isAutomatic()` when the descriptor is non-null. Test with a class on the class path, a class in an explicit module, and a class from an automatic JAR.

### Exercise 10. Migration plan

You are responsible for a large application with 20 dependencies, some using reflection and service loading. Describe how to:

- Classify JARs that are already explicit vs. not yet explicit.
- Determine stable module names.
- Modularize self-managed code.
- Test package visibility and reflection.
- Handle automatic module errors with `jlink` if a runtime image is needed.
- Preserve compatibility for clients using the old public API.

## 26. Summary

An **explicit named module** declares its name, dependencies, and API surface via `module-info.java`. This is the appropriate mechanism when modularizing a library with clear `requires`, `exports`, and `opens` boundaries.

An **unnamed module** is the compatibility model for code on the **class path**. It has no name for an explicit module to target with `requires`, while allowing class-path applications to continue using eligible packages from resolved modules.

An **automatic module** is a **transitional named module** formed when a JAR without a descriptor is placed on the **module path**. It gets its name from `Automatic-Module-Name` or a derived JAR name, yet reads very broadly and treats all packages as exported/open. Thus, automatic modules assist incremental dependency integration but do not provide the strong encapsulation of a carefully designed descriptor.

Three aspects to distinguish whenever diagnosing JPMS issues are **where modules are found**, **which modules are resolved/read**, and **which packages are accessible**. When packaging Java 27 libraries, proactively design module names, API exports, reflection opens, dependency graphs, and migration strategies so the library is easy to maintain and deploy.

## References

- [Java Language Specification, Java SE 27 — Section 7: Packages and Modules](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-7.html)
- [Java SE 27 API — java.lang.module.ModuleDescriptor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleDescriptor.html)
- [Java SE 27 API — java.lang.module.ModuleFinder](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleFinder.html)
- [Java SE 27 API — java.lang.Module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Module.html)
- [Java SE 27 Tool — java launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Java SE 27 Tool — javac](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Java SE 27 Tool — jar](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html)
- [Java SE 27 Tool — jdeps](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html)
- [Java SE 27 Tool — jlink](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html)
