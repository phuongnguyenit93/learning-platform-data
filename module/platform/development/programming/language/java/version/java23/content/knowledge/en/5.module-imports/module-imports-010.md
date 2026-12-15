# `exports` Rules: `import module` Does Not Open Internal Access

## 1. Objectives, Scope, and Core Principle

When you write `import module java.base;`, you can directly use `List`, `Map`, or `Collectors` without listing `java.util.*` and `java.util.stream.*`. However, this **grants no additional permission** to access internal JDK packages. **Module import** syntax primarily changes **how a compilation unit looks up type names**; meanwhile, **module readability, `exports`, `opens`, and Java access modifiers** continue governing what code is allowed to use.

This lesson belongs to the **Import module** chapter of the **`JAVA_VERSION_JAVA23`** unit. The unit examines enhancements introduced around Java 23 that remain valuable in modern JDKs, distinguishing standardized capabilities from previews. Consequently, examples use **module imports finalized in Java 25**; Java 23 is referenced to understand the **JEP 476 preview** milestone, rather than recommending old preview modes for new projects.

After this lesson, you will be able to:

1. Explain which types `import module M;` actually imports and which it **does not**.
2. Distinguish **`requires`, `requires transitive`, `exports`, `exports ... to`, and `opens`**.
3. Understand the filter pipeline: **module read → package exported to current module → type is `public`**.
4. Prove that `java.base` does not export `jdk.internal.misc`, even if you write `import module java.base;`.
5. Test `java.sql` with packages exported from modules it reads via `requires transitive`.
6. Resolve **name collision** errors such as `java.util.List` and `java.awt.List` when importing multiple modules.
7. Distinguish **direct compile-time access** from **runtime deep reflection**.
8. Fix module configuration errors using **public APIs and proper dependency declarations**, rather than opening internal packages arbitrarily.

**Core message:**

```text
import module M;
       |
       +-- Brings accessible public top-level types
       |   into the name-lookup scope of the current source file.
       |
       +-- DOES NOT auto-edit module-info.java.
       +-- DOES NOT add exports or opens to module M.
       +-- DOES NOT bypass public/package-private/private.
       +-- DOES NOT grant access to jdk.internal.*.
       +-- DOES NOT replace module readability checks.
```

## 2. Feature Status Across JDK Releases

| JDK | JEP | Status of `import module` | How to Use |
| --- | --- | --- | --- |
| **Java 23** | **JEP 476** | **First preview** | Both `javac` and `java` from **JDK 23** with preview flags for historical labs |
| **Java 24** | **JEP 494** | **Second preview** | Treat only as an intermediate milestone, not the final API/grammar |
| **Java 25** | **JEP 511** | **Standardized (final)** | `import module M;` **requires no `--enable-preview`** |
| **Java 26–27** | Standard language rules | Maintained | Consult matching JLS and Javadoc/JDK toolchain |

For projects **using JDK 25 or later**, examples in this lesson compile with:

```bash
javac --release 25 ModuleExportDemo.java
java ModuleExportDemo
```

Meanwhile, to **reproduce the Java 23 preview** with `import module` source:

```bash
# Both executables must come from JDK 23:
javac --enable-preview --release 23 ModuleExportDemo.java
java --enable-preview ModuleExportDemo
```

You cannot pass `--enable-preview --release 23` to a JDK 25 `javac` to emulate Java 23 language preview: newer compilers enable preview only **for the compiler's own release**. Likewise, if you already compiled a class carrying the Java 23 preview marker **67.65535**, a Java 25 JVM will not load it as-is; **recompile from source**.

**Lasting takeaway:** knowledge of **JPMS exports, access control, and readability** remains valuable even after module-import syntax became final. Do not enable `--enable-preview` merely because this unit's title mentions Java 23.

## 3. Understanding `import module M;` Precisely

### 3.1. `import` Is a Name-Resolution Rule, Not Permission Granting

In **JLS 7.5.5 — Single-Module-Import Declarations** from Java 25 onward, the syntax:

```java
import module M;
```

imports **on demand** **`public` top-level classes and interfaces** in:

1. **Packages module `M` exports to the current module**.
2. Packages exported from **modules the current module reads by reading `M`**, typically via `requires transitive`.

An `import` does not take effect project-wide: it only allows type names to be written as **simple names** inside **the compilation unit containing the `import`**.

**There is no "load every class in the module into memory" step when writing an import.** It is a syntactic declaration for compile-time name resolution. Class loading, module resolution, and code execution are handled separately by the JVM per context.

### 3.2. Three Filters Determining Whether a Type Can Be Used

```text
       Module A wants to use type T from Module B
                        |
              [1] Does A read B?
                  |          |
                 No         Yes
                  |          |
           Module not     [2] Is package containing T
            visible        exported by B to A?
                              |             |
                             No            Yes
                              |             |
                       Inaccessible    [3] Is T public?
                                       |           |
                                      No          Yes
                                       |           |
                                Inaccessible    Can call
                                   from A    accessible API
```

There is also a **fourth filter** when accessing a member: constructors, fields, and methods must have valid **access modifiers** (`public`, `protected`, and specific rules)—a `public` class does not expose every member inside it.

### 3.3. Scope of Module Import

| What You Write | Effect |
| --- | --- |
| `import java.util.List;` | One specific type, unambiguous priority |
| `import java.util.*;` | Accessible types from **one package** |
| `import module java.base;` | Accessible types of **packages exported by `java.base`** |
| `requires java.sql;` | Current module **reads `java.sql`** |
| `exports com.example.api;` | Your module **exports a package** so other modules can use its public API |
| `opens com.example.internal;` | Allows **runtime deep reflection**, **does not** grant compile-time type import access |

You cannot replace `requires`/`exports` simply by adding import lines. Conversely, a module can read another module and call its API using full names **without** needing `import module`.

## 4. Runnable Example: `java.base` Exposes Only Exported APIs

### 4.1. Complete Single File — Java 25+ Without Preview

In a separate practice project, create **`ModuleExportDemo.java`**:

```java
import module java.base;

public final class ModuleExportDemo {
    public static void main(String[] args) {
        List<String> values = List.of("java", "module", "exports");

        String text = values.stream()
            .map(String::toUpperCase)
            .collect(Collectors.joining(" "));

        System.out.println(text);
        System.out.println("count=" + values.size());
    }
}
```

**JDK:** Java 25+; `import module` is **standard from JEP 511**. **Dependencies:** JDK only. **No preview flags required.** `List` and `Collectors` are `public` types in packages exported by `java.base` (`java.util`, `java.util.stream`).

Run:

```bash
javac --release 25 ModuleExportDemo.java
java ModuleExportDemo
```

Output:

```text
JAVA MODULE EXPORTS
count=3
```

Note: although this source can be studied from Java 23's JEP 476, **recommended practice for new programs** is the **finalized syntax on modern JDKs**, without carrying over historical preview flags.

### 4.2. What `import module java.base;` Does NOT Do

```java
import module java.base;

// INTENTIONALLY INVALID snippet for illustration; does NOT compile.
class IllegalInternalAccess {
    jdk.internal.misc.Unsafe instance;
}
```

The compiler responds similarly to:

```text
package jdk.internal.misc is not visible
(package jdk.internal.misc is declared in module java.base,
 which does not export it to the unnamed module)
```

**Why?** `jdk.internal.misc` exists inside `java.base`, yet **is not exported to application code in the unnamed module**. `import module` searches only exported packages; even writing the **fully qualified name** `jdk.internal.misc.Unsafe` cannot bypass JPMS access checks.

**Key takeaway:** a module containing a package **does not mean** the module exports that package. Seeing internal APIs in Javadoc or source search **does not** mean they are supported public APIs.

### 4.3. `public` and `exports` Are Two Independent Conditions

Suppose module `com.demo.lib` contains:

```java
// module-info.java (illustrative, not a standalone created file)
module com.demo.lib {
    exports com.demo.lib.api;
    // Does NOT export com.demo.lib.internal.
}
```

Even if `com.demo.lib.internal.InternalUtil` is declared `public`, another module **still cannot call it directly** when `com.demo.lib.internal` is not exported to it.

Conversely, inside an exported package, a **package-private top-level class** remains inaccessible from other modules. **`exports` does not turn a package-private class into `public`**, nor does it expose private fields or methods.

## 5. `requires` and `requires transitive`: Which Public APIs Are Traversed?

### 5.1. Distinguishing Two Dependency Kinds

Consider a hypothetical model:

```java
// module-info.java of m.api (illustrative)
module m.api {
    exports m.api.contract;
    requires transitive m.shared;
    requires m.impl;
}
```

```text
  module m.client
     requires m.api
          |
          v
     module m.api ---- requires transitive ----> module m.shared
          |
          +---------- requires ----------------> module m.impl
```

When `m.client` reads `m.api`:

- Packages `m.api` **exports to `m.client`** contribute types through `import module m.api;`.
- Packages **`m.shared` exports and `m.client` reads via the `requires transitive` edge** also contribute types.
- Plain `requires m.impl` is only an internal dependency of `m.api`; it **does not** cause `m.client` to read `m.impl` through `m.api`.

This is a core JPMS design pattern: a library can **re-export a dependency API** via `requires transitive` when its public signatures reference types from that module. Still, the corresponding packages must satisfy **export-to-current-module** rules.

### 5.2. Real Example: `import module java.sql;`

Per Oracle's JDK 25 documentation, `java.sql` declares useful transitive dependencies on `java.logging` and `java.xml`. Hence a single module import brings types from those related APIs into scope:

```java
import module java.sql;

public final class SqlExportDemo {
    public static void main(String[] args) {
        Connection connection = null; // java.sql
        Logger logger = Logger.getLogger("lesson"); // java.logging
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance(); // java.xml

        System.out.println("connection=" + (connection == null));
        System.out.println("logger=" + logger.getName());
        System.out.println("xmlFactory=" + (factory != null));
    }
}
```

**JDK:** Java 25+. No JDBC driver, database connection, XML file, or credentials are required because this only demonstrates **resolving type names and public APIs**. Tooling may load a JDK XML parser provider, without parsing XML or opening network connections.

```bash
javac --release 25 SqlExportDemo.java
java SqlExportDemo
```

Expected:

```text
connection=true
logger=lesson
xmlFactory=true
```

**Do not conclude that `import module java.sql;` opens every implementation class in `java.sql` or `java.xml`.** It brings only public top-level types from exported packages satisfying readability into name scope.

### 5.3. Does Module Import Auto-Declare a Dependency?

**No.** Inside source belonging to **named module** `m.client`:

```java
// src/m.client/module-info.java
module m.client {
    requires m.api;
}
```

```java
// src/m.client/m/client/Client.java
package m.client;

import module m.api;

public class Client {
    // Can use public types exported by m.api to m.client.
}
```

If `module-info.java` lacks `requires m.api;` (or another valid readability path), `import module m.api;` **does not replace** configuring that dependency. The JLS specifies a compile-time error when `m.api` is not read by the current module.

For **classpath/unnamed-module** code, module resolution follows different rules; certain standard modules are resolved by default. Never copy a hypothetical `module-info.java` verbatim onto a classpath program.

## 6. How Do `exports`, `exports ... to`, and `opens` Differ?

### 6.1. Unqualified Export vs Qualified (`to`) Export

Consider a module:

```java
// module-info.java (illustrative)
module demo.provider {
    exports demo.provider.api;
    exports demo.provider.friend to demo.friendclient;
    opens demo.provider.internal to demo.friendclient;
}
```

Here:

- `exports demo.provider.api;`: public/protected API of package `demo.provider.api` is accessible to **other modules**, provided readability and Java access checks pass.
- `exports demo.provider.friend to demo.friendclient;`: **qualified export**, granting package access exclusively to **the module named `demo.friendclient`**. Other modules gain no access simply by importing `demo.provider`.
- `opens demo.provider.internal to demo.friendclient;`: grants **deep reflection** on that package at **runtime** to `demo.friendclient`; **it does not export the package for client Java code to use types at compile time**.

From `demo.friendclient`'s perspective:

```java
import module demo.provider;

// Public types of demo.provider.api are imported on demand.
// Public types of demo.provider.friend are also imported on demand,
// because this module is listed in "to demo.friendclient".
//
// Types in demo.provider.internal are NOT imported via opens.
```

**There is no concept of "every package in a module is public" in JPMS.** The module descriptor is part of the library owner's contract. Consumers cannot expand that contract with an import statement.

### 6.2. Access-Rights Decision Table

Suppose module A wants to use package P from module B, and A already reads B:

| B's Configuration for P | Can A Use Public Types Directly? | Does A Have Deep Reflection into P? |
| --- | --- | --- |
| `exports P;` | **Yes** | Not by default into private members |
| `exports P to A;` | **Yes**, because A is the target | Not by default into private members |
| `exports P to C;` (A ≠ C) | **No** | **No**, unless a matching `opens` exists |
| `opens P;` | **Not via `opens` alone** | **Yes**, per reflective access rules |
| `opens P to A;` | **Not via `opens` alone** | **Yes**, for A |
| Neither `exports` nor `opens` | **No** | **No** (barring same-module or special mechanisms) |

**Distinction:** `exports` makes public API accessible for **compile-time** and ordinary runtime linkage, as well as ordinary reflection on already-accessible public members. `opens` governs runtime **deep reflection** into non-public members—**not package import rights**.

### 6.3. Java Visibility Levels Still Apply

Even with:

```java
module demo.provider {
    exports demo.provider.api;
}
```

and a class:

```java
package demo.provider.api;

public final class PublicFacade {
    public static String title() {
        return "public";
    }

    private static String secret() {
        return "private";
    }
}
```

Other modules can call `PublicFacade.title()` (if they read the module) yet **cannot** call `PublicFacade.secret()` directly, because that member is `private`. `exports` never turns `private` into `public`.

Likewise, a top-level class without `public` remains package-private even inside an exported package.

### 6.4. Do Not Confuse Opening Reflective Access with Type Importing

Suppose a framework needs access to a **private field** in a package marked `opens ... to framework.module`. The framework can use reflection once the module permits it, yet `import module ...` inside the framework's source **does not create this permission**.

Structural example:

```java
// Library's module-info.java:
module demo.provider {
    exports demo.provider.api;
    opens demo.provider.internal to demo.framework;
}
```

When reasoning about access, answer each question separately:

1. Does the client **read** the target module?
2. Does the target package have matching **`exports`** for **compile-time type access**?
3. If using reflection: does the package have matching **`opens`** for **deep reflection**?
4. Do type and member visibility modifiers permit it?

Never jump from "it has `opens`" to "internal classes can be referenced by simple name".

## 7. Mini-Project Illustrating Qualified Exports: Two Real Modules

This section is a **hands-on exercise for the learner's own directory**. It creates **two named modules**: a provider with a public API, an API exported exclusively to one specific client, and an internal package opened only for reflection.

### 7.1. Source Layout

```text
module-import-lab/
  src/
    demo.provider/
      module-info.java
      demo/provider/api/Visible.java
      demo/provider/friend/Friendly.java
      demo/provider/internal/InternalConfig.java
    demo.friendclient/
      module-info.java
      demo/friendclient/Main.java
  mods/                          # created by javac
```

**JDK:** JDK 25+ for standard `import module`; no external libraries. If another project still uses JDK 23 preview, it needs JDK 23-specific flags and should upgrade to a final JDK when appropriate.

### 7.2. Provider Module

File `src/demo.provider/module-info.java`:

```java
module demo.provider {
    exports demo.provider.api;
    exports demo.provider.friend to demo.friendclient;
    opens demo.provider.internal to demo.friendclient;
}
```

File `src/demo.provider/demo/provider/api/Visible.java`:

```java
package demo.provider.api;

public final class Visible {
    private Visible() {}

    public static String message() {
        return "public-api";
    }
}
```

File `src/demo.provider/demo/provider/friend/Friendly.java`:

```java
package demo.provider.friend;

public final class Friendly {
    private Friendly() {}

    public static String message() {
        return "qualified-api";
    }
}
```

File `src/demo.provider/demo/provider/internal/InternalConfig.java`:

```java
package demo.provider.internal;

// public type is still restricted by module encapsulation.
public final class InternalConfig {
    private static final String TOKEN = "demo-only";

    private InternalConfig() {}
}
```

**Why is `InternalConfig` still `public`?** To isolate the effect of **`exports`**, without mixing in a package-private class error. Even though the class is `public`, package `demo.provider.internal` is **unexported**, so the client cannot write `InternalConfig x;` via either module import or full name.

### 7.3. Client Module

File `src/demo.friendclient/module-info.java`:

```java
module demo.friendclient {
    requires demo.provider;
}
```

File `src/demo.friendclient/demo/friendclient/Main.java`:

```java
package demo.friendclient;

import module demo.provider;

public final class Main {
    public static void main(String[] args) {
        System.out.println(Visible.message());
        System.out.println(Friendly.message());
    }
}
```

This code accesses `Visible` via **unqualified export** and `Friendly` via **qualified export specifically to this client module**. It does not import `InternalConfig` because `opens` **grants no compile-time access**.

### 7.4. Compiling and Running on JDK 25+

From `module-import-lab` in Bash:

```bash
javac --release 25 \
    --module-source-path src \
    -d mods \
    -m demo.provider,demo.friendclient

java --module-path mods \
    -m demo.friendclient/demo.friendclient.Main
```

On Windows PowerShell, run **single-line** commands:

```powershell
javac --release 25 --module-source-path src -d mods -m demo.provider,demo.friendclient
java --module-path mods -m demo.friendclient/demo.friendclient.Main
```

Expected result:

```text
public-api
qualified-api
```

**Requirements:** folder structure matching module and package names, Java 25+ toolchain, module source path `src`, and module output `mods`. `-m` in `javac` selects modules to compile; `-m` in `java` selects the **main module / main class**—two distinct flags.

### 7.5. Attempting to Access the Internal Type: An Error by Design

If you add this line to `Main.main`:

```java
// INTENTIONALLY INVALID: package is not exported by demo.provider.
System.out.println(
    demo.provider.internal.InternalConfig.class.getName()
);
```

The compiler rejects it because `demo.provider.internal` **is not exported** to `demo.friendclient`. Even though `module-info.java` contains:

```java
opens demo.provider.internal to demo.friendclient;
```

...it still grants **no** ordinary source access to `InternalConfig`. To provide direct public API access, the library owner must **intentionally export an appropriate API** (or expose a public facade) rather than relying on reflection as a shortcut.

### 7.6. Qualified Exports Apply Strictly to Exact Module Names

If you add a third module `demo.otherclient` with `requires demo.provider;`:

- `Visible` in `demo.provider.api` is accessible.
- `Friendly` in `demo.provider.friend` is **not** accessible, because the package exports only to `demo.friendclient`.
- `InternalConfig` remains directly inaccessible because it is unexported.

**There is no "inherited permission" simply because `demo.otherclient` has a similar name or shared prefix.** `exports ... to` checks **exact module names**.

### 7.7. If Reflection Is Needed, Make It Deliberate and Tested Separately

With `opens demo.provider.internal to demo.friendclient;`, reflection code inside `demo.friendclient` can perform deeper operations under JPMS rules:

```java
// Illustrative fragment inside Main.main, not a standalone source file.
Class<?> type =
    Class.forName("demo.provider.internal.InternalConfig");
var field = type.getDeclaredField("TOKEN");
field.setAccessible(true);
System.out.println(field.get(null));
```

Yet **reflective capability does not mean direct import access**. This snippet illustrates the security model; **never** use deep reflection to reach into internal packages of a third-party dependency against its API contract. You must also assess process privileges, sensitive data, and upgrade fragility. The value `demo-only` is purely illustrative, not a real secret.

## 8. Name Collisions When Importing Multiple Modules

### 8.1. Problem: Overly Broad Imports Can Cause Ambiguity

`java.base` exports package `java.util` containing interface **`java.util.List`**. `java.desktop` exports package `java.awt` containing class **`java.awt.List`**. If you write:

```java
import module java.base;
import module java.desktop;

public final class AmbiguousListDemo {
    // INTENTIONALLY INVALID: compiler cannot pick java.util.List or java.awt.List.
    List value;
}
```

You can hit an error like:

```text
reference to List is ambiguous
both class java.awt.List in java.awt
and interface java.util.List in java.util match
```

This is a **name-resolution** error, not a security error or missing package export. Both `List` types are accessible from exported packages. Broader module imports simply **increase simple-name collision chances**.

### 8.2. Fixing with an Explicit Single-Type Import

Create `AmbiguityFixedDemo.java`:

```java
import module java.base;
import module java.desktop;
import java.util.List; // Pick the exact type needed.

public final class AmbiguityFixedDemo {
    public static void main(String[] args) {
        List<String> names = List.of("public", "api");
        System.out.println(names);
    }
}
```

**JDK:** 25+; requires `java.desktop` in the runtime image, opens no AWT window, and needs no `--enable-preview`.

```bash
javac --release 25 AmbiguityFixedDemo.java
java AmbiguityFixedDemo
```

Expected:

```text
[public, api]
```

**Why is the collision resolved?** `import java.util.List;` is an explicit **single-type import**, which takes precedence over matching on-demand imports in name resolution. When using multiple modules, explicitly import colliding types or write full names where confusion is likely.

### 8.3. A Single Module Can Also Produce Collisions

Per the JLS, `import module java.desktop;` alone can cause ambiguity on **`Element`**, because different exported packages within that module define types sharing the simple name. Hence:

- Not every ambiguity error comes from **two import statements**.
- The compiler reports ambiguity only when a simple name appears in a context requiring resolution—not necessarily at the `import module` line itself.
- You do not have to delete `import module`; add a **single-type import** or use a full name where needed.

### 8.4. Using Full Names When Code Needs Both Types

```java
// Illustrative fragment inside a method needing both List types:
java.util.List<String> items = java.util.List.of("a", "b");
java.awt.List awtList = new java.awt.List();
```

This is a **method fragment**. Actually instantiating `java.awt.List` may require a GUI environment; **do not run it in headless CI** solely to prove type names can be distinguished. In IDE/compiler checks, use `java.util.List` or place `java.awt.List` inside an appropriate GUI test.

## 9. Checking Real `exports` from Module Descriptors

### 9.1. Using `java --describe-module`

The `java` launcher can print module descriptor details:

```bash
java --describe-module java.base
java --describe-module java.sql
```

On PowerShell, you can filter:

```powershell
java --describe-module java.base | Select-String 'exports java.util','jdk.internal.misc'
java --describe-module java.sql | Select-String 'requires'
```

**Reading the output properly:**

- `exports java.util`: `java.util` is exported without target-module restrictions.
- A line like `qualified exports ... to ...` for an internal package is a **targeted export**, not public API for arbitrary programs.
- `requires transitive` lines explain why a module import pulls in types from other modules.
- Seeing a package name listed in a descriptor **does not automatically mean it is exported to your module**.

Do not rely on a single JDK 25 output to assume every vendor or JDK 27 build has identical internal module contents. Packages outside the public Java SE API can vary across JDK releases.

### 9.2. From Language Syntax to the Module Graph

When analyzing a library:

```text
source file:
  import module some.library;
          |
          v
consumer's module-info.java:
  requires some.library;
          |
          v
library's module descriptor:
  exports package.api;
  exports package.friend to consumer.name;
  requires transitive shared.contract;
          |
          v
specific Java type:
  public class/interface?
  method/field accessible?
```

**These are four separate verification layers.** If `import module` fails to make a type accessible, check **readability**, **package exports**, and **Java visibility** in order rather than blindly tweaking imports.

### 9.3. Sources for Verification

| Source | Question Answered |
| --- | --- |
| `java --describe-module M` | Which packages does module `M` export, and which modules does it require? |
| Library's `module-info.java` | Read, export, open, and service policies |
| Javadoc API docs | Which types are officially published as public API, and in which version? |
| JLS `7.5.5` | Which public top-level types does a module import bring into scope? |
| JLS `6.6` and `7.7.2` | How do access modifiers, `exports`, and `opens` affect access? |
| `jdeps` in full workflows | Which modules do classes/JARs depend on, and do they touch internal APIs? |

Do not treat decompiled library internals as an "official contract" unless the author explicitly publishes those classes as public API.

## 10. Distinguishing Command-Line Flags That Alter the Module Graph

`import module` **does not** share the purpose of any of these JVM/compiler flags:

| Mechanism | Role | Is This an Effect of `import module`? |
| --- | --- | --- |
| `--add-modules` | Adds root modules / makes modules resolved | **No** |
| `--add-reads` | Adds a readability edge in a specific context | **No** |
| `--add-exports` | Grants extra access to a specified package | **No** |
| `--add-opens` | Opens a package for runtime reflection to specified targets | **No** |
| `--enable-preview` | Enables preview features **of the running JDK release** | **No** from Java 25 onward |
| `--module-path` | Specifies where to locate named modules | **No**; environment configuration only |

**Important note on `--add-exports`:** this is an encapsulation override intended for controlled tooling or migration, **not a standard way** to rely on `jdk.internal.*` long-term. It does not convert an internal API into a **Java SE supported public API**, offers no future-release compatibility guarantee, and introduces security/maintenance risk.

**Similarly, `--add-opens`** grants runtime reflection to target modules, yet **never lets source code import types from a package that is only `opens`**. Avoid using these flags as a default "fix for module import errors".

### 10.1. Special Case: `import module java.se;`

`java.se` is an **aggregator module**; it does not directly export packages like `java.base`, relying instead on **`requires transitive`** to gather Java SE modules. On modern JDKs, `import module java.se;` brings many public API types into on-demand scope.

For **unnamed-module** code, `java.se` may **not belong to the default root modules**, requiring `--add-modules java.se` to resolve it per Oracle's Java 25 guide.

**Do not treat aggregator imports as privilege escalation.** It expands only the set of **accessible exported API names**, can increase ambiguity, never opens internal packages, and never replaces named-module dependency metadata.

### 10.2. When a Runtime Image Is Stripped Down

A custom runtime image built with `jlink` includes only a chosen subset of modules. If an application needs `java.sql`/`java.desktop` yet the image lacks that module, adding `import module java.sql;` in source cannot fix it. Configure the runtime image and module resolution to match dependencies, verifying with:

```bash
java --list-modules
```

**This is a runtime module-presence issue**, not an import-syntax issue. Do not confuse "the compiler found the type" with "the runtime image contains that module".

## 11. Distinguishing `exports` from Other Encapsulation and Security Mechanisms

### 11.1. Imports and Module Exports Are Not a Sandbox

JPMS enforces module boundaries and restricts direct access to unexported packages, yet:

- Module imports **grant no** network, file I/O, database, or private-field permissions.
- `exports` **performs no** per-user or business-object authorization checks.
- An exported `public` method can still trigger side effects needing separate controls.
- `opens` governs runtime reflection, not a promise that frameworks should read arbitrary data.
- Java 24+ **permanently disabled the Security Manager** (JEP 486); a JVM with module boundaries cannot serve as a security sandbox for untrusted bytecode.

When running **untrusted plugins or third-party code**, use proper process/VM/container isolation, OS permissions, and resource limits rather than relying on omitted internal-package imports.

### 11.2. Using Public APIs Is the Safe Upgrade Path

If you want functionality currently called from a `jdk.internal.*` class:

1. Identify the **actual goal** of the code: bytecode manipulation, I/O, concurrency, cryptography, foreign memory, etc.
2. Find the equivalent **Java SE or supported public JDK API** on your target JDK.
3. Check Javadoc/JEP and final vs preview status.
4. Test on the exact target runtime/vendor.
5. If no public API exists, redesign that dependency rather than adding `--add-exports` permanently.

For instance, instead of manipulating bytecode with internal JDK compiler classes or internal-dependent libraries, Java 24+ provides the **standard Class-File API (`java.lang.classfile`, JEP 484)** for reading, generating, and transforming `.class` files. Still, **pick the API matching your actual problem**; the Class-File API does not replace every feature of every internal JDK class.

### 11.3. `exports` Does Not Automatically Share Everything at Runtime

JPMS also includes:

- **Services (`uses`/`provides`)**: defines service provider mechanisms; `import module` does not invoke `ServiceLoader`.
- **Reflection**: depends on `opens` or ordinary accessibility in context.
- **Resources**: resource access follows module/class-loader APIs and separate rules, not type imports.
- **Native access**: follows its own policy; module imports grant no native-access permissions.

When debugging a large system, never assume that because "source has `import module foo;`", service providers, resources, reflection, and native libraries are all automatically ready.

## 12. Diagnosing Errors at the Right Access Layer

### 12.1. Error: Package Declared in Module, Yet Unexported

Message like:

```text
package jdk.internal.misc is not visible
(package jdk.internal.misc is declared in module java.base,
 which does not export it to the unnamed module)
```

**Diagnosis:** the module is found and the package exists, yet **it is not exported to the current module**. Adding `import module java.base;` does not alter that access restriction.

**Resolution:** find an appropriate public API in an exported package; if your own team authors the module, intentionally design and export a small **facade** instead of exposing internal packages unnecessarily.

### 12.2. Error: Module Not Read by Current Module

Suppose named module `client.app` has source:

```java
package client.app;

import module partner.api;

public final class Client {
    // ...
}
```

yet `module-info.java` neither declares a dependency on `partner.api` nor makes it readable otherwise.

**Diagnosis:** even if `partner.api` exports the right packages, **module readability** has not been established. The JLS requires the imported named module to be readable.

**Resolution:** add `requires partner.api;` to the module descriptor **if it is an intentional dependency**, ensure the module is on the module path, and rebuild. Never use `opens` or `--add-exports` as a substitute for a missing dependency.

### 12.3. Error: Class Is Not `public`

Suppose `demo.provider.api` is exported and contains:

```java
package demo.provider.api;

class PackagePrivateHelper {
    // Missing public modifier.
}
```

Clients in other modules cannot use that type by simple name or full name because **Java's type access modifier** forbids it. **`exports` makes accessible only types and members permitted by Java access rules**.

**Resolution:** call a public facade or API intended by the library. Avoid flipping an internal helper to `public` solely to satisfy a consumer import.

### 12.4. Error: Module Import Contains Multiple `List` Types

Message like:

```text
reference to List is ambiguous
both java.awt.List and java.util.List match
```

**Diagnosis:** both types are accessible yet share a simple name. Fix with:

```java
import java.util.List;
```

or write `java.util.List` at the use site rather than adding more wildcard imports.

### 12.5. Error: Module Missing from Runtime Image

`java --list-modules` omits a required module, or the app reports a missing module at launch. This is typically a **module resolution / runtime image** issue, not a package export issue.

**Resolution:** verify `--module-path`, `--add-modules` where appropriate, the `jlink` runtime image, deployment artifact, and dependency graph. Do not drop `requires` hoping an import makes the JVM load classes from an absent module.

### 12.6. Error: Reflection Lacks Open-Package Permission

Suppose a framework calls `setAccessible(true)` and hits **`InaccessibleObjectException`**. The package may **not be `opens` to the calling module**; this is **deep reflection access** and differs from compile-time `package not visible`.

**Resolution:** if you own the module, consider `opens package to framework.module;` with minimal scope and a security review. For third-party libraries, consult official/vendor documentation before adding `--add-opens`.

### 12.7. Error: Missing Preview Flags When Compiling Java 23

The following command is **INTENTIONALLY INVALID on JDK 23**:

```bash
javac --release 23 ModuleExportDemo.java
```

Because `import module` was **preview in JDK 23**, you need:

```bash
# Only when running on actual JDK 23:
javac --enable-preview --release 23 ModuleExportDemo.java
java --enable-preview ModuleExportDemo
```

Conversely, on **finalized** JDK 25+, the right commands are:

```bash
javac --release 25 ModuleExportDemo.java
java ModuleExportDemo
```

Do not blindly carry Java 23 preview flags into every modern Java project.

### 12.8. Error Classification Table

| Symptom | Layer to Inspect | Can `import module` Fix It? |
| --- | --- | --- |
| Module not found at compile time | Module observability / path | **No**; needs proper dependency/path |
| Module not readable | `requires` / module graph | **No** |
| Package not exported | `exports` / `exports ... to` | **No** |
| Package-private type | Java access modifiers | **No** |
| Private method inaccessible | Java member access | **No** |
| Simple name ambiguous | Name resolution | Add explicit import or fully qualified name |
| `InaccessibleObjectException` | Runtime `opens` / reflection | **No** |
| `UnsupportedClassVersionError` | Class-file version / JVM | **No** |
| `NoClassDefFoundError` | Runtime availability / dependencies | **No** |
| Internal JDK API asks for `--add-exports` | Unsupported internal dependency | **No**; redesign with public API |

## 13. Testing Workflow: Verifying Both Acceptance and Rejection

### 13.1. Examples Verified Against Current JDK Semantics

In an environment with **OpenJDK 25.0.1**:

1. `import module java.base;` allows `List` and `Stream` from publicly exported packages.
2. `import module java.sql;` allows `Connection`, `Logger`, and `DocumentBuilderFactory` via related exports and readability.
3. `import module java.base;` alongside `java.desktop` causes ambiguity on simple name `List`.
4. `jdk.internal.misc.Unsafe` is inaccessible from the unnamed module because `java.base` does not export that package to it.

**Tests 3 and 4 are expected to fail compilation.** In CI, use negative compilation tests checking diagnostic patterns and a **non-zero** compiler exit code—never treat those failures as a reason to bypass encapsulation.

### 13.2. Checks Worth Including in Real Project CI

| ID | Test | Pass Criteria |
| --- | --- | --- |
| **M01** | Build `ModuleExportDemo` on JDK 25+ | No preview flags; compiles cleanly |
| **M02** | Run `ModuleExportDemo` | Prints `JAVA MODULE EXPORTS`, `count=3` |
| **M03** | `SqlExportDemo` using transitive APIs | Compiles and runs; prints expected states |
| **M04** | `AmbiguityFixedDemo` with `import java.util.List;` | Compiles and runs without ambiguity |
| **M05** | `AmbiguousListDemo` with only two module imports | Compiler detects `List` as ambiguous |
| **M06** | Direct access to `jdk.internal.misc.Unsafe` | Compiler rejects due to unexported package |
| **M07** | `demo.provider` and `demo.friendclient` project | Builds and runs; prints `public-api` and `qualified-api` |
| **M08** | Client tries referencing `InternalConfig` by full name | Compiler rejects due to unexported package |
| **M09** | Third module other than `demo.friendclient` uses `Friendly` | Compiler rejects non-matching qualified export |
| **M10** | Inspect module descriptors | `exports` and `requires transitive` match design |
| **M11** | Reflection test per actual `opens` | Only the granted target module holds access |
| **M12** | Integration on target runtime image | No missing named modules or dependencies |

**Distinction:** Java 25+ is the **finalized language baseline** for these examples; if a product supports multiple JDKs or vendors, run integration tests on all supported JDKs and runtime images. Compiling with `--release 25` alone does not prove every target JDK 25 environment contains the required modules, providers, or libraries.

### 13.3. Checklist When Upgrading JDKs

```text
1. java --version, javac --version
2. module-info.java and module path
3. java --describe-module <name>
4. public API docs and exports / qualified exports
5. import names, ambiguous / simple names
6. negative compilation tests for internal packages
7. runtime linkage / reflection / service dependencies
8. record tested JDKs; never extrapolate from a different JDK
```

### 13.4. Do Not Widen `exports` Just to Avoid Fixing Imports

When consumers complain that `import module foo` cannot see a helper:

- Check whether the helper belongs to the **public contract** or is merely an implementation detail.
- If it should be public, add a **public facade** in an exported package or design a **qualified export** to the target module.
- If only needed for framework reflection, consider a **qualified `opens`** rather than exporting the entire package.
- If the issue is missing module readability, add **`requires`** for the right dependency.
- If it is merely a name collision, fix it with a **single-type import**.

This preserves **consistent encapsulation** instead of trading security and maintainability to save one import line.

## 14. Practice Exercises and Answers

### Exercise 1 — What Does `import module` Import?

**Question:** Does `import module java.base;` automatically import every class in the JDK into your source file?

**Answer:** **No**. It imports on demand only `public` top-level types in accessible/exported packages of `java.base` (plus eligible transitive readability rules), **not** the entire JDK and **without** bypassing JPMS access.

### Exercise 2 — Internal JDK Class

**Question:** After `import module java.base;`, is `jdk.internal.misc.Unsafe` usable in an ordinary classpath application?

**Answer:** No; `jdk.internal.misc` is not exported by `java.base` to the unnamed module. Writing the full name still cannot bypass `exports`.

### Exercise 3 — Exported Package with Non-Public Type

**Question:** Module A exports package `a.api` containing top-level `class Helper` (without `public`). Can Module B import `Helper`?

**Answer:** **No**, because Java type visibility is not met. `exports` never modifies a class's access modifier.

### Exercise 4 — Qualified Export

**Question:** Does `exports a.friend to b.partner;` grant access to both `b.partner` and `b.partner.tests`?

**Answer:** Only **`b.partner`**; `b.partner.tests` is a **different module name** and does not inherit access.

### Exercise 5 — Opening a Package for Reflection

**Question:** Does `opens a.internal to b.framework;` cause `import module a;` to bring `a.internal.InternalType` into scope in `b.framework`?

**Answer:** No. `opens` grants a form of **runtime reflective access**, not package exports for ordinary compile-time access.

### Exercise 6 — Transitive Readability

**Question:** `m.api` has `requires transitive m.contract` and `requires m.impl`. `m.consumer` only has `requires m.api`. Which modules' exported public types can `import module m.api;` include?

**Answer:** Types from `m.api` and **`m.contract`** subject to exports/readability; it **does not pull in `m.impl`** via a plain `requires m.impl`.

### Exercise 7 — `List` Collision

**Question:** Given `import module java.base; import module java.desktop;` and `List<String> names;`, what happens?

**Answer:** Simple name `List` is ambiguous between `java.util.List` and `java.awt.List`. Fix with `import java.util.List;` or use the fully qualified name.

### Exercise 8 — Missing Dependency in `module-info.java`

**Question:** Named module `m.client` does not read `m.api`, yet `Client.java` contains `import module m.api;`. What must be fixed?

**Answer:** Declare the proper dependency (`requires m.api;` or valid readability path) and supply the module on the module path; do not expect `import` to create a `requires` edge.

### Exercise 9 — Does `--add-exports` Standardize an Internal API?

**Question:** If a program runs after passing `--add-exports`, should that internal API be considered a stable public API?

**Answer:** **No**. That is an encapsulation override; it does not make the API a supported Java SE contract and risks breaking on JDK upgrades. Replace it with a public API whenever possible.

### Exercise 10 — Verifying with Tools

**Question:** How do you verify that `java.base` exports `java.util` to all modules while not exporting `jdk.internal.misc` to the unnamed module?

**Hint:** Run `java --describe-module java.base` and inspect `exports` vs `qualified exports`; test with `JavaCompiler` or JShell using public `List` vs `jdk.internal.misc.Unsafe`. Do not merely look up class names in the JDK source tree.

### Exercise 11 — Qualified Export Project

**Task:** Create Section 7's project on JDK 25+, run `demo.friendclient`, then add a reference to `InternalConfig` in source.

**Expected answer:** the original prints `public-api`, `qualified-api`; once a direct reference to the internal package is added, the compiler **rejects it**. Do not bypass with `--add-exports`; review `opens` and `exports`.

### Exercise 12 — Upgrading from Java 23 Preview

**Question:** A library still carries preview class files `67.65535`. To run on JDK 25 where module imports are final, is adding `--enable-preview` at launch enough?

**Answer:** **No**. Recompile from source targeting JDK 25, update any changed APIs, verify `module-info.java`, and run build/regression tests; never reuse preview class files from a different release.

## 15. Checklist for Using Module Imports in Applications

```text
[ ] Verified JDK 25+ if using finalized module imports
[ ] If reproducing Java 23 preview, compiler and runtime are both JDK 23 + flags
[ ] Module import is strictly on-demand name resolution, granting no new permissions
[ ] Current module reads the target module (module-info requires / readability)
[ ] Package is exported properly to the current module
[ ] Qualified exports ... to match the EXACT consumer module name
[ ] Public top-level type and member access modifiers permit access
[ ] Never confuse opens with exports or module imports
[ ] Use deep reflection only when permitted by the module owner and justified
[ ] Verify requires transitive when using APIs depending on another module
[ ] Never assume plain requires M lets consumers read every dependency of M
[ ] Resolve List/Element/Label collisions with explicit imports
[ ] Never try to access jdk.internal.* merely via import module java.base
[ ] Never include --add-exports/--add-opens as default configuration
[ ] Inspect java --describe-module, --module-path, and runtime image
[ ] Test both valid code and negative compile tests
[ ] Never treat JPMS as an authorization layer or untrusted-code sandbox
[ ] Update JEP/JLS/Javadoc references to match target JDK on upgrades
```

## 16. Official Sources

- [Java SE 25 JLS 7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): scope of public top-level types, exports to current module, and transitive readability.
- [Java SE 25 JLS 7.7.2 — Exported and Opened Packages](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7.2): `exports`, qualified exports, `opens`, and compile vs runtime differences.
- [Java SE 25 JLS 6.6 — Access Control](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.6): visibility of types and members.
- [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `java.base`, `java.sql` transitive dependencies, `java.desktop` ambiguity, and fixes.
- [OpenJDK JEP 476 — Module Import Declarations (Preview)](https://openjdk.org/jeps/476): **preview status in Java 23** and motivation.
- [OpenJDK JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): **second preview status in Java 24**.
- [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): syntax **finalized in Java 25**.
- [Java SE 23 — Module Import Declarations, Preview JLS](https://docs.oracle.com/javase/specs/jls/se23/preview/specs/module-import-declarations-jls.html): specification corresponding to **Java 23 preview**.
- [Oracle JDK 25 — `java.base` module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html): exported packages and Java SE APIs in `java.base`.
- [Oracle JDK 25 — `java.sql` module](https://docs.oracle.com/en/java/javase/25/docs/api/java.sql/module-summary.html): dependencies/transitive exports for database, logging, XML.
- [Oracle JDK 27 — Java Language Specification, Packages and Modules](https://docs.oracle.com/javase/specs/jls/se27/html/jls-7.html): reference for module import and export rules in newer JDKs.
- [OpenJDK JEP 261 — Module System](https://openjdk.org/jeps/261): foundational principles of JPMS, the module graph, and module descriptors.
- [OpenJDK JEP 484 — Class-File API](https://openjdk.org/jeps/484): example of a standard Java 24 API replacing internal dependencies when handling class files.
- [OpenJDK JEP 486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486): Java 24+ security boundary; JPMS is not a sandbox for untrusted code.

**Summary:** `import module M;` merely makes **public top-level types of exported and readable packages** convenient to reference by **simple names** within a source file. It **never adds `requires`, modifies `exports`, performs `opens`, or grants access to internal JDK packages**. `requires transitive` can expose **types in dependencies' exported packages** without bypassing visibility; qualified exports apply strictly to **named target modules**, while `opens` enables runtime deep reflection. In new projects use **JDK 25+** with finalized module imports; when testing historical Java 23 previews, use matching JDK 23 and separate flags, then recompile on upgrade. When debugging errors, verify in order: **readability → exports → public visibility → name ambiguity → runtime availability** rather than opening internal packages unconditionally.
