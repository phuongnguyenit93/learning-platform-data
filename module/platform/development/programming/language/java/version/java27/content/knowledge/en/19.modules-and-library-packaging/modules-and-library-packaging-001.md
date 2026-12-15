# Classpath, module path, and dependency resolution

> **Scope:** Java 27, chapter **Modules and Library Packaging**. This lesson covers the classpath, module path, Java Platform Module System (JPMS), dependency resolution, accessibility via `requires`/`exports`/`opens`, along with the compilation and JAR packaging workflow. JPMS has been an official mechanism since Java 9 (JEP 261) and remains in effect in Java 27. Examples use standard features and do not require preview.

## 1. Why distinguish between classpath and module path?

A Java application typically depends on multiple packages and libraries. At compile time, `javac` must locate the declarations of referenced classes; at runtime, the JVM must load the bytecode and required resources.

Java supports two ways of organizing dependency search paths:

- **Classpath** is the traditional list of directories and JARs containing classes/resources. Application code on the classpath belongs to an **unnamed module**.
- **Module path** is the set of locations containing **named modules** that JPMS can observe and select into the module graph. Modules have a descriptor, dependencies, and explicit package boundaries.

The classpath **is still supported in Java 27**; it has not been deprecated just because JPMS was introduced. A small program, code compatible with unmodularized libraries, or an application whose classpath is managed by a build tool can still use the classpath. When explicit encapsulation, modular JARs, and custom runtime images are needed, the module path provides a more suitable mechanism.

| Topic | Classpath | Module path |
| --- | --- | --- |
| Search structure | Classes/JARs by package hierarchy | Named modules in module hierarchy |
| Dependency contract | Organized by build/loader | Has `module-info` and `requires` |
| Public package boundary | Primarily via Java access modifiers | Also has `exports`, `opens`, and readability |
| Entity name to look up | Class name, package | Module name and class within module |
| JAR without descriptor | Loaded as a classpath JAR | Can become an automatic module |
| Launch mode | `java -cp ... MainClass` | `java -p ... -m module/MainClass` |
| Download libraries from repository | Not automatic | Also not automatic |

**Do not equate** placing a JAR on a path with its dependencies taking effect in the module graph.

## 2. Distinguishing package, JAR, and module

- **Package**: namespace containing classes/interfaces, for example `com.acme.greetings`.
- **JAR**: archive file that can contain classes/resources; a JAR can be on the classpath or module path.
- **Module**: a named group of packages with dependency/access rules, described via `module-info.java` when it is an explicit module.
- **Module descriptor**: declares the module name, dependencies, exported/opened packages, and service information.
- **Module graph**: the set of resolved modules along with readability relationships.
- **Module layer**: a region of module configuration at runtime; basic applications typically use the boot layer created by the launcher.

A modular JAR contains `module-info.class` at the root of the archive. A JAR without a descriptor when placed on the **module path** can be recognized by JPMS as an **automatic module**, whereas on the **classpath** it still belongs to the unnamed module.

### 2.1. Three questions for class access

For code in module A to use a class from module B:

1. Is B **found and resolved** in the configuration?
2. Does A **read** module B?
3. Does B **export the package** containing that class to A, and does the class/member itself have appropriate Java access permissions?

If any required condition is missing, merely writing `public class` or adding `import` is not enough. Using `opens` for reflection is a separate condition and will be covered separately.

## 3. Classpath in Java 27

Equivalent options:

- `--class-path`
- `-classpath`
- `-cp`

Example:

~~~text
sample/
├── classes/com/acme/app/Main.class
└── lib/common-utils.jar
~~~

Running on Windows PowerShell:

~~~powershell
java --class-path "classes;lib/common-utils.jar" com.acme.app.Main
~~~

Running on Linux/macOS:

~~~bash
java --class-path "classes:lib/common-utils.jar" com.acme.app.Main
~~~

| Operating system | Classpath entry separator |
| --- | --- |
| Windows | Semicolon `;` |
| Linux/macOS | Colon `:` |

The entry separator differs from `/` or `\\` which separate directories inside a path.

### 3.1. Compile classpath and runtime classpath

Suppose `Main.java` calls an API from `common-utils.jar`. Compile:

~~~bash
javac --class-path lib/common-utils.jar -d classes src/com/acme/app/Main.java
~~~

Run (Linux/macOS example):

~~~bash
java --class-path "classes:lib/common-utils.jar" com.acme.app.Main
~~~

The compiler needs to find type declarations at compile time; the runtime needs to load classes at execution time. In real projects, build tools can configure different sets of dependencies for compile, runtime, and test.

### 3.2. Classpath does not automatically scan all JARs in a directory

The path `lib` does **not automatically** mean all JAR files inside it are added to the classpath.

You can use the wildcard entry `"lib/*"`, which the Java launcher expands to the JARs in that directory. This wildcard does not scan recursively, and the order of JARs is not guaranteed. Do not design a program relying on one of two JARs containing the same binary class always being found first.

For `java -jar app.jar`, the launcher uses rules to locate the main class and dependencies from the JAR manifest; it does not treat an external `--class-path` the same way as normal main-class execution mode. Check the manifest or packaging tool configuration if the program uses `-jar`.

## 4. Module path and named modules

`--module-path` (abbreviated `-p`) specifies where to find compiled application modules.

Example:

~~~text
mods/
├── com.acme.greetings/
│   ├── module-info.class
│   └── com/acme/greetings/Greetings.class
└── com.acme.app/
    ├── module-info.class
    └── com/acme/app/Main.class
~~~

Run:

~~~bash
java --module-path mods --module com.acme.app/com.acme.app.Main
~~~

Short form:

~~~bash
java -p mods -m com.acme.app/com.acme.app.Main
~~~

`com.acme.app` before `/` is the **module name**; `com.acme.app.Main` is the class name to run. Having a module on the module path does **not** mean it is guaranteed to be resolved: the graph starts from root module(s) and module selection rules.

### 4.1. Commonly confused paths

| Option | Purpose |
| --- | --- |
| `--class-path` | Locate classes/resources for code running on the classpath |
| `--module-path` | Locate existing named/automatic modules for compile/run |
| `--module-source-path` | Help `javac` locate `.java` sources of modules by source hierarchy |
| `-d` (in `javac`) | Specify the output directory for compiled classes |

Do not put `.java` files directly on the module path and expect the JVM to compile the entire application. Also do not use `--module-source-path` to point to already compiled JARs.

## 5. Module descriptor: module-info.java

Library with a public API:

~~~java
module com.acme.greetings {
    exports com.acme.greetings;
}
~~~

Application calling the library:

~~~java
module com.acme.app {
    requires com.acme.greetings;
}
~~~

Common directives:

| Directive | Meaning | Example |
| --- | --- | --- |
| `requires` | Module directly depends on a named module | `requires java.sql;` |
| `requires transitive` | Propagates readability of the dependency to modules that read the current module | `requires transitive com.acme.api;` |
| `requires static` | Required at compile time, may be absent at runtime | `requires static com.acme.annotations;` |
| `exports` | Allows external code to access the package's public/protected API | `exports com.acme.api;` |
| `exports ... to` | Restricts export to specific named modules | `exports com.acme.testing to com.acme.tests;` |
| `opens` | Allows reflective access to the package at runtime | `opens com.acme.model;` |
| `opens ... to` | Opens the package only to the listed named modules | `opens com.acme.model to com.example.mapper;` |
| `uses` | Module consumes a service | `uses com.acme.spi.Converter;` |
| `provides ... with` | Module provides an implementation for a service | `provides com.acme.spi.Converter with com.acme.impl.CsvConverter;` |

Every named module (except `java.base`) has an implicit dependency on `java.base`. There is no need to repeat `requires java.base;` in ordinary descriptors.

### 5.1. requires and exports go in different directions

~~~java
module com.acme.library {
    requires java.logging;
    exports com.acme.library.api;
}
~~~

- The library **reads** `java.logging`, but a client using the library does not automatically read `java.logging`.
- `com.acme.library.api` is exported so other code can use the public API once it has readability.
- `com.acme.library.internal` is not exported automatically, even if it contains a `public class`.

### 5.2. exports is not the same as opens

`exports` serves normal access at compile time and runtime. `opens` is mainly used for reflection at runtime (for instance, when a framework needs to access private fields/constructors).

- `opens com.acme.model;` does **not** automatically allow another module to `import com.acme.model.Customer;` at compile time.
- `exports com.acme.model;` does **not** automatically allow deep reflection on private fields from another module.

It is best to open only the packages that need reflection using `opens ... to` if the framework module is known. Do not declare `open module` for the entire library just to fix a local reflection error.

## 6. Complete example: two modules from source to application

The example uses two explicit named modules. The paths below are an **illustrative structure for learners to practice on their own**; they are not files outside the lesson scope being edited by a worker.

### 6.1. Source layout

~~~text
demo/
├── src/
│   ├── com.acme.greetings/
│   │   ├── module-info.java
│   │   └── com/acme/greetings/Greetings.java
│   └── com.acme.app/
│       ├── module-info.java
│       └── com/acme/app/Main.java
├── mods/                  # compile output
└── lib/                   # packaged JAR output
~~~

**File `src/com.acme.greetings/module-info.java`**

~~~java
module com.acme.greetings {
    exports com.acme.greetings;
}
~~~

**File `src/com.acme.greetings/com/acme/greetings/Greetings.java`**

~~~java
package com.acme.greetings;

import java.util.Objects;

public final class Greetings {
    private Greetings() {}

    public static String hello(String name) {
        return "Xin chào, " + Objects.requireNonNull(name, "name");
    }
}
~~~

**File `src/com.acme.app/module-info.java`**

~~~java
module com.acme.app {
    requires com.acme.greetings;
}
~~~

**File `src/com.acme.app/com/acme/app/Main.java`**

~~~java
package com.acme.app;

import com.acme.greetings.Greetings;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        System.out.println(Greetings.hello("Java 27"));
    }
}
~~~

### 6.2. Preparing output directories

With PowerShell on Windows:

~~~powershell
New-Item -ItemType Directory -Force -Path mods/com.acme.greetings,mods/com.acme.app,lib | Out-Null
~~~

With Bash on Linux/macOS:

~~~bash
mkdir -p mods/com.acme.greetings mods/com.acme.app lib
~~~

Run the following commands from the `demo/` directory; source paths must match the described directory tree.

### 6.3. Compiling the library

~~~bash
javac -d mods/com.acme.greetings src/com.acme.greetings/module-info.java src/com.acme.greetings/com/acme/greetings/Greetings.java
~~~

The output includes `mods/com.acme.greetings/module-info.class` and the `Greetings` class. This is an **exploded module** in a directory, which does not need to be packaged into a JAR to be used via the module path.

### 6.4. Compiling the application with the library on the module path

~~~bash
javac --module-path mods -d mods/com.acme.app src/com.acme.app/module-info.java src/com.acme.app/com/acme/app/Main.java
~~~

The compiler finds the module `com.acme.greetings` from `mods` and checks `requires` in the app's descriptor. If the module path is missing in this step, the app cannot find the required named module in the example.

### 6.5. Running

~~~bash
java --module-path mods --module com.acme.app/com.acme.app.Main
~~~

Output:

~~~text
Xin chào, Java 27
~~~

What happens:

1. The launcher selects `com.acme.app` as the **root module**.
2. The resolver reads `requires com.acme.greetings;`.
3. JPMS locates `com.acme.greetings` among observable module sources.
4. The graph verifies that app reads greetings and greetings exports the API package.
5. The JVM starts the main class, and the call to `Greetings.hello` is valid.

### 6.6. Compiling multiple modules at once

When the source tree follows the module hierarchy above, you can use:

~~~bash
javac --module-source-path src -d mods --module com.acme.greetings,com.acme.app
~~~

`--module-source-path` is for a module-oriented source layout; output is organized by module name. In real projects, choose **one** consistent compilation strategy to avoid stale classes left over from another build method.

## 7. Packaging into modular JARs

A modular JAR has `module-info.class` at the root of the archive. After completing the compilation step:

~~~bash
jar --create --file lib/com.acme.greetings.jar -C mods/com.acme.greetings .
jar --create --file lib/com.acme.app.jar -C mods/com.acme.app .
~~~

Inspect the descriptors:

~~~bash
jar --describe-module --file lib/com.acme.greetings.jar
jar --describe-module --file lib/com.acme.app.jar
~~~

Run from the two JARs:

~~~bash
java --module-path lib --module com.acme.app/com.acme.app.Main
~~~

The module name in `module-info.java` is what determines the name of an **explicit module**, not the archive filename. For example, the file `greetings-2.0.jar` can still contain the module `com.acme.greetings`.

A modular JAR placed on `--class-path` can still be used as a classpath JAR in an application that does not use JPMS; in that case, the descriptor is not used to enforce the corresponding named-module boundaries. This is useful for libraries that want to support both deployment modes.

## 8. How JPMS resolves dependencies

Module resolution builds a configuration of named modules rather than simply loading every JAR it sees.

~~~text
System modules + user module path
              │
              ▼
       Observable modules
              │
              ▼
       Root module(s)
              │
              ▼
     Follow required dependencies
              │
              ▼
        Resolved modules
              │
              ▼
       Readability graph
              │
              ▼
  Check conflicts/access rules
              │
              ▼
   Valid → compile or launch
   Invalid → resolution error
~~~

### 8.1. Observable does not mean resolved

A module can be **observable** (found on the module path or system module path) without being included in the **resolved configuration** if it is not in the root set or the dependency closure selected by resolution.

This is why having a JAR file on the module path is not enough for `Class.forName` or source code in an arbitrary module to automatically access it.

### 8.2. Root modules

With:

~~~bash
java --module-path lib --module com.acme.app/com.acme.app.Main
~~~

`com.acme.app` is the root module, and its required dependencies are brought into the graph according to the resolution algorithm.

For a program on the classpath, a module on the module path can be explicitly added to the root set:

~~~bash
java --module-path lib --add-modules com.acme.greetings --class-path client/classes com.acme.client.Main
~~~

`--add-modules` does not turn `client/classes` into a named module; it instructs JPMS to additionally resolve the named module `com.acme.greetings`.

### 8.3. Readability differs from a module's presence in the graph

Suppose:

~~~text
com.acme.app ──requires──▶ com.acme.catalog
                                │
                             requires
                                ▼
                           com.acme.model
~~~

App reads catalog, but **does not automatically read model** just because catalog requires model. If app needs to directly import classes from model, app must declare `requires com.acme.model;` or catalog must have `requires transitive com.acme.model;`.

Example:

~~~java
module com.acme.catalog {
    requires transitive com.acme.model;
    exports com.acme.catalog;
}
~~~

When app reads catalog, the `transitive` dependency gives app readability to model. However, model must still **export** the package that app wants to import: readability does not replace exports.

### 8.4. requires static

~~~java
module com.acme.app {
    requires static com.acme.annotations;
}
~~~

A `requires static` dependency must be available **at compile time**, but may be absent at runtime. This is suitable when annotations or APIs are only used at build time or for an explicitly designed optional feature.

Do not interpret this as "the JVM will allow any call to an absent library". If runtime code actually loads a class from a missing module, linking or class-loading errors can still occur.

## 9. Unnamed module: code on the classpath

Code loaded from the classpath belongs to the **unnamed module**, rather than a named module declared via `module-info.java`.

An unnamed module can read **resolved** named modules and access the public API of packages exported to it. However, an unnamed module does not cause all JARs on the module path to be resolved automatically.

Example of a client running on the classpath that needs to use a named-module library:

~~~bash
java --module-path lib --add-modules com.acme.greetings --class-path client/classes com.acme.client.Main
~~~

The prerequisite is that the client actually has `com.acme.client.Main` in `client/classes` and the modular JAR library is present in `lib`. Depending on how the client is compiled, the module path and `--add-modules` may also need to be configured at compile time.

**The reverse direction has an important limitation:** an explicit named module cannot declare `requires` on an unnamed module, because an unnamed module has no name. Placing a dependency JAR on the classpath and writing `requires my.jar;` is invalid if `my.jar` is not a resolvable module name.

This is why migrating an application to JPMS when many libraries still work only on the classpath requires planning. There is no need to "open everything" with override flags if part of the application can remain on the classpath during the transition.

## 10. Automatic modules: using JARs without descriptors on the module path

A JAR without `module-info.class` can become an **automatic module** if placed on the module path and recognized by the module finder.

Suppose:

~~~text
lib/
└── vendor-json-2.3.jar    # JAR without module-info.class
~~~

JPMS assigns an automatic module name based on the JAR's information. There are two cases:

1. The JAR has the manifest attribute `Automatic-Module-Name`: the declared name is used.
2. The JAR lacks this attribute: the name is derived from the filename according to JDK rules.

Example manifest:

~~~text
Automatic-Module-Name: com.vendor.json
~~~

A consuming module can declare:

~~~java
module com.acme.app {
    requires com.vendor.json;
}
~~~

This only holds when the JAR on the module path is recognized with the exact **module name `com.vendor.json`**, and the resolution configuration matches. Before using a guessed name, verify with:

~~~bash
jar --describe-module --file lib/vendor-json-2.3.jar
~~~

### 10.1. Access permissions of an automatic module

Automatic modules are designed to support gradual migration to JPMS:

- Export the packages in the JAR so other named modules can use the public API.
- Open the packages according to automatic module semantics for reflective access.
- Broadly read other resolved modules as well as the unnamed module.
- Do not require recompiling the source JAR to add `module-info.java`.

However, an automatic module has a **broader public API boundary** than an explicit module. It is a compatibility tool and should not be treated as proof that the library has well-designed module boundaries.

### 10.2. Risks when using automatic modules

| Risk | Example | Mitigation |
| --- | --- | --- |
| Unstable module name | Renaming `vendor-json-2.3.jar` can change the derived name | Prefer JARs with `Automatic-Module-Name` or an explicit descriptor |
| Split package | Two JARs contain the same package | Check dependency/package ownership |
| Internal API access | Legacy JAR uses `sun.*` or JDK internals | Use `jdeps --jdk-internals` to inspect |
| Incompatible reflection | Framework needs deep reflection into another named module | Configure properly scoped `opens` |
| Hard-to-determine dependencies | JAR relies heavily on reflection/ServiceLoader | Test runtime in release configuration |

Do not use the package name `com.vendor.json` to guess the automatic module name; inspect the actual artifact because these two names do not necessarily match.

## 11. Split packages: the same package in multiple modules

A **split package** is a situation where a single package name exists across multiple modules.

Example:

~~~text
alpha.jar (module alpha)
└── com/acme/shared/Parser.class

beta.jar (module beta)
└── com/acme/shared/Formatter.class
~~~

Even though `Parser` and `Formatter` are two different classes, the package `com.acme.shared` is split across two modules. If a client module reads both `alpha` and `beta` and both export that package to the client, JPMS may reject the graph because there is no single package source.

Solutions:

1. Rename packages so each module has distinct ownership, if you control the source code.
2. Merge the package into one module when appropriate.
3. Remove duplicate JAR versions or dependencies containing repackaged classes.
4. Inspect shaded/relocated libraries, multi-release JARs, or automatic modules.
5. Do not try to solve split-package errors with `--add-opens`, because the issue is package ownership/readability, not missing reflective access.

The classpath may once have "gotten past" overlapping class situations thanks to a specific search order, but that is not a safe dependency design. JPMS exposes module organization errors clearly.

## 12. Readability, exports, and reflection are three distinct axes

Consider the application `com.acme.app` using the library `com.acme.library`:

| Question | Mechanism | What happens if missing |
| --- | --- | --- |
| Does app read library? | `requires` or readability graph | App cannot see the desired module/type |
| Does library export the API package to app? | `exports`/qualified exports | Package is not visible from outside |
| Is a framework allowed to access private fields via reflection? | `opens`/qualified opens | Runtime denies deep reflection |

Example of a library exposing only the necessary API:

~~~java
module com.acme.library {
    exports com.acme.library.api;
    exports com.acme.library.testing to com.acme.tests;
    opens com.acme.library.model to com.example.mapper;
}
~~~

- Modules that read library can use the public API in `com.acme.library.api`.
- Only `com.acme.tests` receives the qualified export of `testing`.
- `com.example.mapper` is granted reflective access to the `model` package, but `opens` does not grant normal compile-time access.

The module names `com.acme.tests` and `com.example.mapper` are examples only. In a real application, you must use the exact module names found at runtime.

### 12.1. Compatibility flags and usage limits

| Flag | Effect | Example |
| --- | --- | --- |
| `--add-modules` | Adds root modules to resolve | `--add-modules com.acme.library` |
| `--add-reads` | Adds a module read edge | `--add-reads com.acme.app=ALL-UNNAMED` |
| `--add-exports` | Allows access to public API in a package | `--add-exports com.acme.library/com.acme.library.internal=ALL-UNNAMED` |
| `--add-opens` | Opens a package for runtime deep reflection | `--add-opens com.acme.library/com.acme.library.model=ALL-UNNAMED` |

`ALL-UNNAMED` refers to unnamed modules such as code on the classpath. `--add-opens` and `--add-exports` are used for migration, testing, or compatibility cases, not as default advice to open internal JDK packages.

If the application owns both sides of the dependency, prefer fixing the descriptor and API structure. Using compatibility flags requires a documented reason, scope, and tests; a compile-time `import` error cannot be solved solely by `--add-opens`.

## 13. Class loading is not the same as module resolution

There are two related but distinct phases:

- **Module resolution** selects named modules and establishes the module configuration/readability graph.
- **Class loading/linking** loads specific classes, verifies bytecode, and links references when needed at runtime.

A resolved module may still deny other code access to an unexported package. A module may export a package, yet the app may not read it. In addition, reflection may be blocked even when a class is public and its package is exported, if access to a non-public member is requested while the package is not opened.

Therefore, do not jump to the conclusion that "`ClassNotFoundException` means the JAR is missing somewhere on the machine." You must check the **class loader**, **module graph**, and **visibility**.

## 14. Module inspection commands in Java 27

### 14.1. Listing system modules

~~~bash
java --list-modules
~~~

These are the modules present in the **current runtime image**, typically including `java.base`, `java.logging`, and `java.sql`. When using a custom runtime image, the actual list may be smaller than the full JDK.

### 14.2. Viewing a module descriptor

~~~bash
java --describe-module java.sql
~~~

For user modules, provide the appropriate module path:

~~~bash
java --module-path lib --describe-module com.acme.greetings
~~~

### 14.3. Observing the graph at startup

~~~bash
java --show-module-resolution --module-path lib --module com.acme.app/com.acme.app.Main
~~~

`--show-module-resolution` prints resolution information during startup, helping identify which modules become roots and which dependencies are selected. This is a debugging tool, not a stable output format for long-term parsing.

### 14.4. Inspecting a module in a JAR

~~~bash
jar --describe-module --file lib/com.acme.greetings.jar
~~~

Used to verify that the JAR has a descriptor and its actual module name.

### 14.5. jdeps: analyzing bytecode dependencies

~~~bash
jdeps --module-path lib --summary lib/com.acme.app.jar
jdeps --module-path lib --print-module-deps lib/com.acme.app.jar
~~~

The `jdeps` tool helps inspect dependencies at the class/package/module level. For unmodularized JARs, it is very useful for auditing before migration.

Checking for JDK internal dependencies:

~~~bash
jdeps --jdk-internals lib/legacy-helper.jar
~~~

**Limitation:** `jdeps` analyzes visible bytecode references. It is not guaranteed to list all classes loaded by string name via reflection, service providers, or dynamically configured plugins. Static analysis must therefore be supplemented by integration tests.

### 14.6. jlink and jpackage at release time

- `jar` packages and inspects modular JARs.
- `jlink` can create a custom runtime image from a compatible module graph.
- `jpackage` creates platform-specific application packages/installers.

These tools **do not replace accurate dependency determination**. A successfully built custom image does not guarantee that all dependencies loaded only via reflection/dynamic configuration are present.

## 15. Common resolution errors

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `module not found` | Wrong module name; module path does not include dependency | `jar --describe-module`, `--module-path` |
| `package ... is not visible` | Missing readability or unexported package | `requires`, `exports` |
| `ClassNotFoundException` | Class loader cannot find requested class | Classpath, module graph, binary class name |
| `NoClassDefFoundError` | Missing class at runtime or loading/initialization failure | Runtime dependencies, root cause of error |
| `InaccessibleObjectException` | Deep reflection into unopened module/package | `opens` / qualified opens; update framework |
| Split-package/readability conflict | Two modules with overlapping package are read in the same graph | Inspect JARs and fix package/module |
| `ServiceConfigurationError` | Mismatched provider/service declaration or instantiation failure | `uses`/`provides`, JAR descriptor, provider |
| Module is on path but unusable | Not resolved, or package not exported | Root modules, `--add-modules`, graph, `exports` |
| Library runs on classpath but fails modular | Code depends on unexported API or reflection is blocked | Test in `java -m` mode, check boundaries |

Some errors occur at compile time, some when the launcher builds the graph, and some only at runtime during class loading. When investigating, preserve the **stack trace and cause**, and do not reduce every error to "missing JAR".

## 16. Dependency managers differ from the JPMS resolver

Maven or Gradle is responsible for selecting, downloading, and arranging artifact dependencies. The JPMS resolver processes **modules that are already observable in the current environment**.

~~~text
Maven / Gradle
    ├─ Declare dependencies + scopes
    ├─ Select versions and download artifacts
    └─ Configure compile/runtime/test paths
                       │
                       ▼
JPMS in javac/java
    ├─ Observe system/user modules
    ├─ Select root modules
    ├─ Resolve requires graph
    └─ Check readability and package boundaries
~~~

`requires com.acme.greetings;` **does not automatically download** a library from a repository. Conversely, merely declaring a dependency in a build script does not mean modular source code has the appropriate `requires`/`exports`.

For large projects, let the build tool manage artifact versions, scopes, and classpath/module path, while descriptors define named-module boundaries. Avoid mixing `compileOnly`/`runtimeOnly` sets with `requires static` without verifying packaging results; exact configuration depends on the plugins/build tool in use.

## 17. Incremental migration plan from classpath to JPMS

You do not need to modularize an entire large application all at once.

**Step 1 — Inventory:** identify JARs, versions, overlapping packages, JDK internal APIs, reflection, and service loaders. Use `jar --describe-module`, `jdeps`, and dependency reports.

**Step 2 — Design module boundaries:** group packages by responsibility, decide on API vs. internal packages, and avoid splitting a package across multiple modules.

**Step 3 — Add descriptors for owned code:**

~~~java
module com.acme.catalog {
    requires java.logging;
    exports com.acme.catalog.api;
}
~~~

**Step 4 — Handle third-party libraries:** prefer explicit modules, consider automatic modules for unmodularized JARs, and keep some components on the classpath if needed during transition. Check automatic module names and split packages.

**Step 5 — Test as actually distributed:** run in modular mode:

~~~bash
java --module-path lib --module com.acme.app/com.acme.app.Main
~~~

If tests only use the classpath, you may miss runtime module-boundary errors. Verify service loading, reflection, and environment configuration.

**Step 6 — Finalize release:** when using `jlink`/`jpackage`, verify required JDK modules, provider classes, and native resources in the runtime image. Do not assume static analysis sees every dynamic dependency.

## 18. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming all JARs in `lib` are automatically on the classpath | Runtime cannot find classes | Specify exact entries or wildcard |
| Assuming all JARs on the module path are automatically resolved | Needed module may not be in the graph | Check root modules and `--add-modules` |
| Using `public` and thinking every module can import it | Visibility error | Add appropriate readability and export |
| Thinking `requires` is transitive by default | Clients do not read indirect dependencies | Declare directly or use `requires transitive` if API needs it |
| Putting JAR only on classpath and declaring `requires` | Named module does not exist | Use modular/automatic JAR on module path |
| Guessing automatic module name from package | Incorrect module name | Check `jar --describe-module` |
| Using `opens` instead of `exports` to fix imports | Compilation still fails | Export public API; `opens` is only for reflection |
| Opening the whole module when framework needs one package | Unnecessary loss of encapsulation | Qualified `opens` for the specific framework/package |
| Two modules exporting the same package to a client | Split-package conflict | Reorganize package ownership |
| Testing on classpath but releasing on module path | JPMS errors appear only at runtime | Run integration tests in the actual launch mode |
| Thinking `jdeps` detects all runtime dependencies | Misses reflection/plugins | Run integration tests and check dynamic configs |
| Using `--add-exports/--add-opens` as default fix | Hard to maintain, overly broad access | Fix API/module descriptor when possible |
| Confusing JPMS with a dependency manager | No control over artifact versions | Separate build-time dependency resolution from JPMS module resolution |

## 19. Classpath and module path review checklist

- [ ] Determined whether the application uses classpath or module path at release.
- [ ] Both compile and runtime have all dependencies configured per scope.
- [ ] `--class-path`, `--module-path`, and `--module-source-path` are used in the right context.
- [ ] Every explicit module has a valid `module-info.java`.
- [ ] `requires` clauses match the actual module names of dependencies.
- [ ] Public API packages are exported; internal packages are not unnecessarily exposed.
- [ ] `requires transitive` is used only when clients should read the dependency through the library API.
- [ ] `requires static` is used only when a missing module at runtime is a valid case.
- [ ] Reflection frameworks are only granted appropriate `opens`.
- [ ] Automatic module names have been verified on the actual artifacts.
- [ ] No conflicting split packages exist in the resolved graph.
- [ ] Not relying on classpath/wildcard ordering to handle multiple JAR versions.
- [ ] Tested startup, class loading, service loading, and reflective access in the actual mode.
- [ ] Can use `--show-module-resolution` and `jdeps` to troubleshoot issues.
- [ ] Understood that module graph semantics differ from build-tool dependency resolution.
- [ ] Any JPMS override compatibility flags have a clear reason and scope.
- [ ] If building a custom runtime image, verified all required JDK modules and dynamic dependencies.

## 20. Official references

- [JLS Java SE 27 — Chapter 7: Packages and Modules](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html) — module descriptors, `requires`, `exports`, `opens`, and unnamed modules.
- [Java SE 27 — java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `--module-path`, `--module`, `--add-modules`, `--show-module-resolution`, and launching.
- [Java SE 27 — javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--class-path`, `--module-path`, `--module-source-path`, and compile-time dependency search.
- [Java SE 27 — jar Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html) — modular JARs and `--describe-module`.
- [Java SE 27 — jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — bytecode/module dependency analysis and JDK internals.
- [Java SE 27 API — java.lang.module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/package-summary.html) — resolution and readability graph.
- [Java SE 27 API — ModuleDescriptor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/ModuleDescriptor.html) — descriptors of named/automatic modules.
- [JEP 261 — Module System](https://openjdk.org/jeps/261) — design and implementation of JPMS.
- [JEP 200 — The Modular JDK](https://openjdk.org/jeps/200) — organizing the JDK into modules.

**Conclusion:** Both the classpath and the module path have their place in Java 27. The classpath organizes class lookup by path; the module path with JPMS solves **named modules, root selection, requires graphs, and access control via exports/opens**. When troubleshooting dependency issues, ask in order: where is the artifact, has the module been resolved, does the caller read that module, is the package exported to the right target, and is reflection required. Separating these questions makes building, packaging libraries, and operating applications much more reliable.
