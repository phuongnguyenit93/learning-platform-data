# Relationship Between `import module`, `requires`, and Module Readability

> **Module:** `JAVA_VERSION_JAVA24` · **Chapter:** Module Imports.
>
> **Objective:** distinguish bringing type names into source code scope, declaring inter-module dependencies, and API access permissions; use `requires`/`requires transitive` alongside `import module`; know how to compile on JDK 24 and safely upgrade to newer JDKs.

**Key point:** `import module M;` enables using short names for public types belonging to packages exported by module `M` and related modules under `requires transitive` rules. It **does not automatically add a module read edge, does not replace `requires`, and does not expose unexported packages**. In a named module, before writing `import module M;`, the source code must be able to *read* module `M`.

This knowledge falls within the scope of Java 24 yet remains relevant to current JDKs: **JEP 494** placed Module Import Declarations into its **second preview in JDK 24**, while **JEP 511** standardized the syntax in **JDK 25**. Starting with JDK 25, `import module` is an official language feature and does not require `--enable-preview` just to use this syntax. This distinction matters when choosing JDKs for CI, build tools, and deployment.

## 1. Three Different Questions When Using an API from a Module

Consider an application that wants to use the type `java.sql.Connection`:

| Question | Governing Mechanism | Prerequisite |
| --- | --- | --- |
| **Is the module found and included in the resolution graph?** | Module resolution, module path, root modules | The module must be *observable* and resolved by the build/runtime configuration |
| **Does the application module have permission to read the module containing the type?** | JPMS readability, `requires`, `requires transitive`, and unnamed module rules | The application's module must *read* the module containing the API |
| **Can the type be referenced and used by its short name?** | `exports`, `public` access level, `import module`, or regular `import` | The package must be appropriately exported; imports only help resolve simple names |

Flow to evaluate whether source code can use an API:

```text
Is the module found on the module path / in the runtime?
                       |
                       v
Is the module resolved and does the current module read it?
                       |
                       v
Does the containing module export the package to the current module?
                       |
                       v
Is the type public/accessible and its name resolved?
                       |
             +---------+---------+
             |                   |
     Qualified name      Short name via import
             |                   |
             +---------+---------+
                       v
           The compiler can use the type
```

If any access prerequisite is missing, adding a regular import or `import module` cannot fix the module relationship by itself. A readable module also does **not** mean every package inside it is accessible: `exports` is what controls package-level API exposure.

## 2. `import module M;`: Only Imports Type Names, Does Not Declare Dependencies

In a Java source file, the syntax:

```java
import module java.sql;
```

brings into naming scope, **on demand**, the *public top-level types* of:

1. Packages that module `java.sql` exports to the module containing the current file.
2. Packages exported by modules that the current module reads **by virtue of reading `java.sql`**, i.e., the relevant `requires transitive` dependencies.

`import module` takes effect only within the **compilation unit** containing it. Another Java file in the same package must still declare its own import if it wants to use short names. Non-`public` types, unexported packages, or elements inside unreadable modules will not become usable merely through an import.

What does **not** happen when adding `import module`:

- Does not automatically add `requires M;` to `module-info.java`.
- Does not automatically place module `M` into the root modules set if it has not been resolved.
- Does not grant access to internal packages that only have `opens` without `exports`.
- Does not change how other modules read the application's module.
- Does not import static methods or static fields like `import static`.

**JLS rule:** if `M` *is not read by the current module*, `import module M;` causes a compile-time error. This is central to distinguishing an import from a dependency.

## 3. `requires` Declares a Read Relationship in `module-info.java`

Suppose the application's `module-info.java` has the following contents:

```java
module com.example.app {
    requires java.sql;
}
```

This is a **named module**. The `requires java.sql;` declaration establishes a dependency on module `java.sql` and allows `com.example.app` to *read* that module once resolution succeeds.

Then, source code inside the application can use:

```java
package com.example.app;

import module java.sql;

public class Main {
    public static void main(String[] args) {
        Connection connection = null; // java.sql.Connection
        System.out.println(connection);
    }
}
```

Here:

- `requires java.sql;` establishes **readability**.
- Module `java.sql` exports package `java.sql`, so `Connection` is an accessible type.
- `import module java.sql;` lets you write `Connection` instead of `java.sql.Connection`.

You can remove `import module java.sql;` while keeping `requires java.sql;`, and then use `import java.sql.Connection;` or `java.sql.Connection`. That demonstrates that readability and naming style are two separate concerns.

### 3.1. Why Does Adding Only `import module` Fail?

If you modify `module-info.java` to:

```java
module com.example.app {
    // Missing requires java.sql;
}
```

while keeping `import module java.sql;` in `Main.java`, the program **does not compile cleanly**: module `com.example.app` does not read `java.sql`. Even writing `java.sql.Connection` as a fully qualified name cannot bypass module access rules.

**Normal fix:** properly declare `requires java.sql;` in `module-info.java`, ensure `java.sql` is resolved, and use imports according to your source organization. Do not pick `--add-reads` as a routine configuration workaround; that is a specialized tool for controlled integration or migration scenarios.

### 3.2. `java.base` Is the Foundational Case

Every named module (except `java.base` itself) has an implicit readability relationship to `java.base`. Therefore you can write:

```java
import module java.base;

public class BaseExample {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình");
        System.out.println(names);
    }
}
```

Here `List` is `java.util.List`. `import module java.base` does not require an extra `requires java.base;` declaration in an ordinary module. It does **not** mean importing all of Java SE: `java.sql`, `java.desktop`, and `java.xml` are separate modules.

## 4. `requires transitive`: Dependencies Propagated to Consumers

A module A typically declares only `requires B;` when A itself needs to use B. If A's public API **exposes types from B in its signatures**, A should usually declare `requires transitive B;` so that modules reading A also read B.

Diagram:

```text
module com.example.client
    requires com.example.api
              |
              v
module com.example.api
    requires transitive java.sql
              |
              v
module java.sql
    requires transitive java.logging
    requires transitive java.xml
```

After the module graph is resolved, `com.example.client` reads `com.example.api`, and also reads `java.sql`, `java.logging`, and `java.xml` due to the `requires transitive` edges.

**Example with two `module-info.java` files from two different modules:**

```java
// com.example.api/module-info.java
module com.example.api {
    requires transitive java.sql;
    exports com.example.api;
}
```

```java
// com.example.client/module-info.java
module com.example.client {
    requires com.example.api;
}
```

In the client module, even without a direct `requires java.sql;`, Java establishes readability of `java.sql` through `com.example.api`. Thus, a class in the client **can** write `import module java.sql;`, or `import module com.example.api;` to use types exported through the transitive chain, provided there is no name ambiguity.

Conversely, if `com.example.api` uses a **non-transitive** `requires java.sql;`, a client that only `requires com.example.api;` **does not automatically read `java.sql`**. If the client actually needs to use types from `java.sql`, either re-evaluate the API design or declare a direct dependency in the client.

| Declaration in module A | Does A itself read B? | Does module C with only `requires A;` automatically read B? |
| --- | --- | --- |
| `requires B;` | Yes | No, unless another read edge exists |
| `requires transitive B;` | Yes | Yes, due to implied readability |
| `requires static B;` | Yes at compile time; the dependency may be absent at runtime | No transitivity without also adding the `transitive` modifier |
| No `requires B;` | Not by direct relation, except via implicit rules or another path in the graph | Not via A |

**Note:** `requires static` is a *compile-time* dependency that is optional at *runtime*, not an import keyword. Even if the compiler accepts the source, runtime execution can still fail if the code actually invokes the API when the optional module is absent; verify the relevant execution paths.

## 5. Why Can `import module` Bring Types from Other Modules into Scope?

An example stable since Java 9 is the `java.sql` module. In JDK 24, its descriptor contains:

```java
// Excerpt of dependency relationships, not the complete module descriptor
module java.sql {
    requires transitive java.logging;
    requires transitive java.xml;
    requires transitive java.transaction.xa;
    exports java.sql;
    exports javax.sql;
}
```

Consequently, code that **already reads `java.sql`** can use one import to bring type names of packages exported by those modules into scope:

```java
import module java.sql;

public class SqlExample {
    public static void main(String[] args) {
        Connection connection = null; // from java.sql
        Logger logger = Logger.getLogger(SqlExample.class.getName()); // java.util.logging
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance(); // javax.xml.parsers
        logger.info("connection=" + connection
                + ", xmlFactory=" + factory.getClass().getSimpleName());
    }
}
```

Here `Logger` and `DocumentBuilderFactory` come from **other modules**, but `java.sql` declares transitive dependencies on them. This is the practical value of module imports: not having to list every package across a public API chain separately.

**If using the code in a named module**, `requires java.sql;` (or another valid read path) is still needed in the descriptor. If used on the classpath/unnamed module, system modules in the default root set are usually already readable, including `java.sql`; for modules not resolved by default, configure `--add-modules` additionally.

## 6. `exports` and `opens`: Being Readable Is Not Enough to Be Usable

Suppose `com.example.library` has:

```java
module com.example.library {
    exports com.example.library.api;
    exports com.example.library.partner to com.example.client;
    opens com.example.library.internal;
}
```

Even when the client `requires com.example.library;` and writes `import module com.example.library;`:

| Package | In `com.example.client` | In an external unspecified module |
| --- | --- | --- |
| `com.example.library.api` | Can use `public` types | Can use `public` types if readable |
| `com.example.library.partner` | Can use `public` types if readability is satisfied | Cannot use that package solely via import |
| `com.example.library.internal` | Cannot be imported as a normal API solely because of `opens` | Cannot be imported as a normal API solely because of `opens` |

`exports` determines compile-time API access between modules; `opens` primarily serves runtime reflective access. Access permissions also depend on `public` visibility of classes, methods, and related members. A `public class` in an unexported package still cannot be used freely from another module.

In particular, `requires transitive` **does not turn an internal package into an exported package**. It only extends read relationships in the graph.

## 7. Named Module, Unnamed Module, and the `java.se` Aggregator Module

| Context | What to Know Before Using Module Import |
| --- | --- |
| **Named module**: has `module-info.java` | Must have a valid read path via `requires`, transitivity, or other JPMS rules; verify `exports` |
| **Unnamed module**: code run on the classpath | No need to write `module-info.java`; the unnamed module reads all resolved modules, though this does not mean every module on the system is resolved by default |
| **`java.base`** | Always the foundational module that named modules normally read implicitly |
| **`java.se`** | An *aggregator* module with `requires transitive` dependencies on Java SE modules, including `java.base` starting in JDK 24; not a default root for the unnamed module |

For example, `import module java.se;` can bring public packages from all of Java SE into scope. However, when compiling a file in the unnamed module and importing `java.se`, ensure it is actually resolved, e.g., by specifying `--add-modules java.se` in the build configuration. For a named module, declaring `requires java.se;` is how the corresponding read relationship is established.

Do not confuse `import module java.se` with `requires java.se;`: one shortens **type name imports**, while the other is a **module dependency relationship**. Using overly broad imports also increases the chance of simple name collisions, so in large libraries or applications it is usually better to import the specific modules/APIs the code actually uses.

## 8. When Two Modules Export the Same Type Name: Ambiguous Import Error

For example, both `java.util.List` and `java.awt.List` are public types. When importing both modules:

```java
import module java.base;
import module java.desktop;

public class Ambiguous {
    List items; // Error: List could be java.util.List or java.awt.List
}
```

If both modules are readable by the source file, using the short name `List` causes an ambiguity error. Appropriate solution:

```java
import module java.base;
import module java.desktop;
import java.util.List; // Single-type import explicitly specifies List

public class Unambiguous {
    List<String> items = List.of("A", "B");
    java.awt.List legacyUiList; // Fully qualified name if the AWT type is truly needed
}
```

In JDK 24, **type-import-on-demand** such as `import java.util.*;` was specified to take precedence over the corresponding module import when names collide. This rule is preserved after standardization. Even so, in long-term API development, importing the specific type `import java.util.List;` or writing a fully qualified name is usually clearer when conflicts occur.

## 9. Full Walkthrough on JDK 24 and Re-running on Newer JDKs

### 9.1. Experiment with a Named Module

Create the example layout in a dedicated practice directory:

```text
src/
  com.example.app/
    module-info.java
    com/example/app/Main.java
```

Contents of `module-info.java`:

```java
module com.example.app {
    requires java.sql;
}
```

Contents of `Main.java`:

```java
package com.example.app;

import module java.sql;

public class Main {
    public static void main(String[] args) {
        Connection connection = null;
        Logger logger = Logger.getLogger(Main.class.getName());
        logger.info("connection = " + connection);
    }
}
```

**Compile and run with JDK 24 specifically:**

```bash
java --version
javac --enable-preview --release 24 --module-source-path src -d out -m com.example.app
java --enable-preview --module-path out -m com.example.app/com.example.app.Main
```

`--enable-preview` and `--release 24` are used together because `import module` **was still preview in JDK 24**. If you try to compile code using Java 24 preview features with a different JDK and `--release 24`, javac's preview restrictions will block it; use JDK 24 itself for this section.

**Demonstrate the difference:** temporarily delete the `requires java.sql;` line in the descriptor, recompile, and observe the error; restore `requires` and recompile. Then try removing only `import module java.sql;` while adding `import java.sql.Connection;` and `import java.util.logging.Logger;` to see how type name imports can change while the module read configuration remains valid.

### 9.2. Compiling the Same Idea on JDK 25 and Newer

From **JDK 25**, JEP 511 standardized module imports, so with JDK 25 you can use:

```bash
javac --release 25 --module-source-path src -d out -m com.example.app
java --module-path out -m com.example.app/com.example.app.Main
```

If running **JDK 26/27 or newer**, use a `--release` matching your actual compatibility target and supported by the JDK compiler. Do not pass `--enable-preview` to "enable" a finalized feature; only use that flag if the code simultaneously uses **another feature** that is still preview on the exact JDK compiling it.

**Controlled upgrades:** verify Java versions across the compiler, runtime, IDE, Maven/Gradle toolchain, test JVM, and module path. Run tests on the target JDK because passing compilation does not replace testing startup, service loading, reflective access, or framework interactions.

## 10. Systematic Module Error Diagnosis

| Message or Symptom | Question to Check | Appropriate Action |
| --- | --- | --- |
| `module M is not read` or compiler reports package/module not visible | Does the current module read `M` after resolution? | Check `module-info.java` and `requires`/transitive paths |
| `module not found: M` | Is the module on the module path or inside the runtime image? | Check the runtime, build dependencies, and `--module-path` |
| `package ... is not visible` | Is the module readable, and is the package properly `exports`ed? | Use only exported APIs; avoid relying on internal packages |
| `reference to List is ambiguous` | Were multiple modules imported containing types with the same simple name? | Choose a single-type import or a fully qualified name |
| Cannot use `import module` on JDK 24 | Is preview enabled for the exact JDK 24 compiler/runtime? | Use `--enable-preview --release 24` when compiling with JDK 24 |
| Cannot use `import module java.se;` on the classpath | Is `java.se` resolved as a root module? | Specify `--add-modules java.se` where appropriate in the configuration |

Useful inspection commands:

```bash
java --version
javac --version
java --list-modules
java --describe-module java.sql
jdeps --module-path out --module com.example.app
```

`java --describe-module java.sql` shows the actual `requires transitive` and `exports` of the active JDK. `jdeps` helps analyze dependencies of a compiled application; for small examples it may not be needed yet. These tools aid diagnosis without modifying descriptors.

## 11. Practice Exercises and Review Questions

1. **Predict the outcome:** in a module with `requires java.sql;`, write `import module java.sql;` and use `Connection`, `Logger`, and `DocumentBuilderFactory`. Explain which module each type name comes from.
2. **Intentional error test:** remove `requires java.sql;` from the named module while keeping the import. Identify which of the three layers—resolution, readability, or import—fails.
3. **Compare module graphs:** how does a client with `requires api;` and an api with `requires sql;` differ from an api with `requires transitive sql;`? When does the client need to add `requires sql;`?
4. **Verify encapsulation:** does a package that is only `opens` to a framework have its types brought into normal usage scope by a module import? Why or why not?
5. **Upgrading:** contrast JEP 494 with JEP 511 and rewrite the build commands when moving from JDK 24 to JDK 25+.
6. **Readability:** why does `import module java.base;` in a named module not require an explicit `requires java.base;` declaration, whereas `java.sql` normally does?
7. **Name collisions:** demonstrate two ways to resolve `java.util.List` and `java.awt.List` when using module imports.

You can consider the lesson mastered if you can explain: **`requires` determines which modules are readable; `exports` determines which packages are usable; `import module` determines which valid types can be called by short names inside a Java file.**

## 12. Official Sources to Verify Current Status

The links below distinguish the **JDK 24** specification from the standardized status in newer JDKs, helping avoid applying outdated preview guidance:

- [Oracle JDK 24 — Module Import Declarations (Second Preview), JLS §7.5.5](https://docs.oracle.com/en/java/javase/24/docs/specs/module-import-declarations-jls.html): rules requiring readable modules, imports from exports and transitive dependencies, and name ambiguity.
- [Oracle JDK 24 — Module Import Declarations](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): `java.base`, `java.sql`, `java.se` examples and preview flags.
- [Oracle JDK 24 API — module java.sql](https://docs.oracle.com/en/java/javase/24/docs/api/java.sql/module-summary.html): direct verification of `requires transitive java.logging`, `java.xml`, and `java.transaction.xa`.
- [Oracle JDK 24 API — module java.se](https://docs.oracle.com/en/java/javase/24/docs/api/java.se/module-summary.html): modules listed under `requires transitive` by `java.se`.
- [JEP 494 — Module Import Declarations (Second Preview)](https://openjdk.org/jeps/494): status at JDK 24.
- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) and [Oracle JDK 25 — Java Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): finalized feature starting in JDK 25.
- [Oracle JDK 26 — Module Import Declarations](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html): current usage without preview flags.
- [Dev.java — Implied Readability with requires transitive](https://dev.java/learn/organizing/modules/implied-readability/): explanation of module readability relationships in JPMS.

**Takeaway when applying to projects:** check `module-info.java` and the module graph first; next verify `exports`; finally optimize import lines. Reducing imports benefits code readability without removing Java's encapsulation and module constraints.
