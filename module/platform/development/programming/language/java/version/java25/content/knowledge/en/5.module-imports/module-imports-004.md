# Relationship Between Module Import, Readability, and the Module Dependency Graph

## 1. Why Distinguish Three Mechanism Layers?

This lesson belongs to the **Module import** chapter of the **JAVA_VERSION_JAVA25** module. When learning Java 25 with a modern development focus—from compact source files, module imports, and flexible constructor bodies to `ScopedValue`, the KDF API, AOT cache, and JFR—an important issue is not conflating syntax that keeps source code concise with the dependency and encapsulation mechanisms of the Java Platform Module System (JPMS).

**JEP 511 — Module Import Declarations** has become an **official feature in Java 25**. The syntax:

~~~java
import module java.base;
~~~

allows using short names for `public` types in packages exported by module `java.base`. However, this statement itself **does not add a module to the resolution graph, does not create a `requires` edge, does not open internal packages, and does not turn an inaccessible type into an accessible one**.

These are three independent yet related questions:

1. **Module resolution:** which modules are present in the **resolved module graph**?
2. **Readability and accessibility:** does the module containing the current source **read** the module providing the type, and is that package/type **exported, public, and accessible**?
3. **Name import:** once access rights are valid, can a type be referenced by its **short name** instead of its fully qualified name?

> Right mindset: **resolve/read/export are prerequisites for accessibility; import is only a name-usage mechanism.** If module conditions are missing, adding an `import module ...;` line cannot fix the issue.

After this lesson, you will be able to:

- Explain JEP 511 in Java 25 and why `--enable-preview` is not needed.
- Distinguish `import module M;` from `requires M;` and `requires transitive M;`.
- Trace the path from root modules (*roots*) to the resolution graph and readability edges.
- Explain how `exports` and `exports ... to ...` determine which packages/types can actually be imported.
- Analyze why `requires transitive` of an imported module affects the set of types brought into scope.
- Predict compile errors caused by missing `requires`, missing exports, wrong module paths, or colliding type names.
- Use `java --describe-module`, `--show-module-resolution`, `jdeps`, and compilation tests to verify the graph.
- Design stable module relationships without abusing `--add-reads` / `--add-exports` or internal APIs.

## 2. JEP 511 in Java 25: What Is Module Import?

### 2.1. Syntax and scope

Java 25 supports the **single-module-import declaration**:

~~~java
import module <module-name>;
~~~

Example:

~~~java
import module java.base;

public class Summary {
    public static void main(String[] args) {
        List<String> values = List.of("Java", "25");
        Path output = Path.of("summary.txt");
        System.out.println(values + " -> " + output);
    }
}
~~~

`List` belongs to `java.util` and `Path` belongs to `java.nio.file`. Both packages are exported by `java.base`, so one `import module java.base;` statement replaces two regular import statements.

**Key characteristics:**

- The import statement affects **one compilation unit** (the single Java source file containing that statement); it does not automatically apply to the entire package or project.
- Imports **on demand** (*on demand*) accessible `public` top-level types from exported packages.
- Beyond the named module, it also considers packages exported by modules that **the current module reads by virtue of reading the imported module**, primarily via `requires transitive` chains.
- Does not import static fields/methods. For instance, `Collections.emptyList()` must still be called through type `Collections`, or use `import static` if a direct method name is needed.
- Is not a command to load all classes into memory; the compiler resolves names at compile time.
- Module import has been **final** since Java 25. Do not use `--enable-preview` merely for `import module`.

Standard reference: JLS Java SE 25 §7.5.5 and JEP 511.

### 2.2. Comparison with familiar import forms

| Statement | Scope of names brought into source file | Creates a `requires` edge? |
| --- | --- | --- |
| `import java.util.List;` | One specific `List` type | **No** |
| `import java.util.*;` | Accessible types in package `java.util` | **No** |
| `import module java.base;` | Types from exported packages of `java.base` and applicable transitive scope | **No** |
| `import static java.lang.Math.max;` | Static member `max` | **No** |
| `requires java.sql;` in `module-info.java` | Declares module dependency, creating direct readability | **Yes** |
| `requires transitive java.sql;` | Declares dependency and propagates readability to modules depending on this module | **Yes** |

**Do not equate `import module java.base;` with `requires java.base;`.** `java.base` is implicitly read by every other named module under JPMS. Meanwhile, bringing types from `java.util` and `java.nio.file` into short-name scope is the job of the import statement.

### 2.3. The case of compact source files

JEP 512 (also **final** in Java 25) allows compact source files with an implicit class. The JLS specifies that every **compact compilation unit** is treated as already having:

~~~java
import module java.base;
~~~

Therefore, this snippet:

~~~java
// Demo.java, compact source file
void main() {
    List<String> words = List.of("module", "import");
    Path p = Path.of("notes.txt");
    IO.println(words + " / " + p);
}
~~~

is valid in Java 25 when running `java Demo.java`, without an explicit import statement and **without preview**.

**Distinction:** an ordinary compilation unit still implicitly imports `java.lang.*` as before; it **is not implicitly treated as having `import module java.base;`**. Do not assume every ordinary Java file starting from Java 25 automatically knows `List` and `Path` by short name.

## 3. Three Layers: Resolution, Readability, Accessibility, Then Import

### 3.1. What graph does module resolution produce?

The Java module system resolves root modules (*root modules*) and the modules they depend on. A module can be **observable** (known to the JDK or on the module path) yet remain **unresolved** in the graph for a specific run/compilation.

Suppose:

~~~java
// module-info.java of com.acme.app
module com.acme.app {
    requires com.acme.contract;
}
~~~

And:

~~~java
// module-info.java of com.acme.contract
module com.acme.contract {
    requires transitive java.logging;
    requires java.xml;
    exports com.acme.contract.api;
}
~~~

The module graph may contain `com.acme.app`, `com.acme.contract`, `java.logging`, `java.xml`, and `java.base` along with other runtime dependencies. Distinguish between **a resolved module** and **a module read by a specific module**.

`com.acme.app` reads `com.acme.contract` because of `requires`. It also reads `java.logging` via `com.acme.contract`'s `requires transitive`. However, it **does not implicitly read `java.xml`** merely because `com.acme.contract` has a plain `requires java.xml`.

### 3.2. Readability is a directed graph

“Readable” edges are computed from `requires` and expanded along `requires transitive`. Using a diagram:

~~~mermaid
flowchart LR
    A["com.acme.app"] -->|"requires"| B["com.acme.contract"]
    B -->|"requires transitive"| L["java.logging"]
    B -->|"requires"| X["java.xml"]
    A -.->|"propagated readability"| L
    A -.- Z["NO implicit readability to java.xml"]
~~~

The dashed line from `com.acme.app` to `java.logging` is an inferred relationship, **not** a `requires java.logging;` line automatically added to the app's `module-info.java`.

We need two main concepts:

- `requires M;`: the current module reads module M (along with transitive readability carried by M).
- `requires transitive N;` in M: every module reading M will also read N. This is useful when M's public API uses types exported by N.

**Warning:** “A has resolved C” does not mean “A reads C.” Resolution concerns whether a module is present in the graph; readability is a module's ability to access names and types of another module.

### 3.3. Exports determine which packages are visible from outside

Even when A **reads** B, A can only use types that are actually accessible from B.

Example:

~~~java
module com.acme.contract {
    requires transitive java.logging;
    exports com.acme.contract.api;
}
~~~

Inside that module:

~~~text
com.acme.contract
├── api/
│   └── Message.java       // public record Message(...)
└── internal/
    └── SecretEngine.java  // public class, but package is NOT exported
~~~

From `com.acme.app`:

- `com.acme.contract.api.Message` is accessible because `com.acme.app` reads module `com.acme.contract`, package `api` is exported, and the type itself is `public`.
- `com.acme.contract.internal.SecretEngine` **cannot** be used directly because package `internal` is not exported, even though the class is declared `public`.

`import module com.acme.contract;` **does not change this outcome**.

A qualified export:

~~~java
exports com.acme.contract.friend to com.acme.app;
~~~

allows only module **`com.acme.app`** to see package `friend` as specified, not all other modules. Module import still respects export conditions targeting the current module.

### 3.4. Why does `opens` not replace `exports`?

`opens` and `open module` are for reflective access under JPMS rules. For example, a serialization/DI framework may need reflective access to a package. However:

~~~java
opens com.acme.contract.internal to com.fasterxml.jackson.databind;
~~~

does **not** turn types in that package into a compile-time API for `import module com.acme.contract;`. Do not use `opens` to “fix” a missing-type error through module import.

| Mechanism | Primary Effect | Sufficient to use `public` type names from another module in source? |
| --- | --- | --- |
| `requires` | Declares dependency and readability | Also requires appropriate `exports` |
| `requires transitive` | Propagates readability to consuming modules | Also requires appropriate `exports` |
| `exports p;` | Allows access to public types in package p from modules reading this module | Yes, when readability and access are both satisfied |
| `exports p to A;` | Selective export to A | Yes, only for A when readability is satisfied |
| `opens p;` | Permits reflective access per JPMS rules | **Does not** replace compile-time `exports` |
| `import module M;` | Brings valid type names into scope of a compilation unit | **Does not** add permissions or dependencies |

## 4. Where Exactly Does `import module M` Pull Types From?

JLS 25 §7.5.5 states that `import module M;` brings into scope, *on demand*, `public` top-level types in:

1. Packages **exported by M to the current module**.
2. Packages exported by **modules that the current module reads by virtue of reading M**, thanks to **`requires transitive`** relationships.

Important: the condition `the current module already reads M` must hold first. If M is not read, `import module M;` is a compile-time error. Seeing a module listed in `java --list-modules` does not mean any arbitrary named module can import it directly.

### 4.1. Theoretical five-module example

The model used by the JLS to explain the semantics (renaming packages for readability):

~~~java
module M0 {
    requires M1;
}

module M1 {
    exports p1;
    exports p2 to M0;
    exports p3 to M3;
    requires transitive M4;
    requires M5;
}

module M4 { exports p10; }
module M5 { exports p11; }
~~~

In a source file belonging to module M0:

~~~java
package client;

import module M1;

// Can use public types of p1 and p2.
// Can use public types of p10 (via requires transitive M4).
// Does not automatically get types of p3 because it is exported to M3, not M0.
// Does not automatically get types of p11 because M1 only requires M5, not transitive.
class Example { }
~~~

Interpretation table:

| Package | Where declared | Does M0 read the module containing the package? | Exported to M0? | Can `import module M1` bring it into scope? |
| --- | --- | --- | --- | --- |
| `p1` | M1 | Yes | Yes, general export | **Yes** |
| `p2` | M1 | Yes | Yes, qualified export to M0 | **Yes** |
| `p3` | M1 | Yes | **No**, only to M3 | **No** |
| `p10` | M4 | Yes, via M1 `requires transitive M4` | Yes | **Yes** |
| `p11` | M5 | **No**, M1 only `requires M5` | Yes | **No** |

**Do not confuse:** `M5` may still be **resolved** in the graph because M1 needs it to work; that does not make M0 read M5. For M0 to use APIs from M5, readability must be designed for M0, usually via direct `requires M5;` or by changing M1's contract when architecturally justified.

### 4.2. Standard example: `java.sql` pulls in transitive exported packages

Oracle Java 25 documentation illustrates:

~~~java
import module java.sql;
~~~

This statement not only imports types like `java.sql.Connection` and `java.sql.DriverManager`, but can also bring short names from `java.logging` and `java.xml` into scope because `java.sql` uses `requires transitive` on those modules.

In a named module:

~~~java
module com.acme.dbclient {
    requires java.sql;
}
~~~

And:

~~~java
package com.acme.dbclient;

import module java.sql;

import java.util.Objects;

class ApiTypes {
    Connection connection;
    java.util.logging.Logger logger;
    org.w3c.dom.Document xmlDocument;

    void check() {
        Objects.requireNonNull(connection);
    }
}
~~~

`Connection`, `Logger`, and `Document` all come from exported packages accessible after reading `java.sql` and the transitive modules it brings along. Writing fully qualified names for `Logger`/`Document` here is to keep the example clear; short names can be tested when there are no conflicts.

If `requires java.sql;` is removed from `module-info.java`, `import module java.sql;` will not create a read edge for `com.acme.dbclient`, and the code will fail to compile.

**Note:** the classpath/unnamed module has its own rules for root modules/readability, so a file run like `java File.java` can use `import module java.sql;` smoothly without a `module-info.java`. Do not use the behavior of a classpath application to conclude that a named module also reads `java.sql` automatically.

## 5. Reproducible Practice: Two Named Modules

We create a small project solely to prove that **with the same `import module`, access rights depend on `module-info.java`**. No external libraries, no preview flags, and no special data files are needed.

### 5.1. Directory layout

~~~text
src/
├── com.acme.contract/
│   ├── module-info.java
│   └── com/acme/contract/
│       ├── api/Message.java
│       └── internal/SecretEngine.java
└── com.acme.cli/
    ├── module-info.java
    └── com/acme/cli/Main.java
~~~

Design intent:

- `com.acme.contract` is the module providing the contract and exporting an API.
- `com.acme.cli` is the module consuming the contract.
- Contract propagates readability of `java.logging` to the client via `requires transitive java.logging`.
- Contract uses `java.xml` internally, without advertising that dependency as part of the client API.
- Package `internal` is not exported.

### 5.2. API provider module

File `src/com.acme.contract/module-info.java`:

~~~java
module com.acme.contract {
    requires transitive java.logging;
    requires java.xml;

    exports com.acme.contract.api;
}
~~~

File `src/com.acme.contract/com/acme/contract/api/Message.java`:

~~~java
package com.acme.contract.api;

public record Message(String text) { }
~~~

File `src/com.acme.contract/com/acme/contract/internal/SecretEngine.java`:

~~~java
package com.acme.contract.internal;

public final class SecretEngine {

    public String secret() {
        return "not an exported API";
    }
}
~~~

Even though `SecretEngine` is `public`, package `internal` is not exported. Code outside the module should not use this type directly.

### 5.3. API consumer module

File `src/com.acme.cli/module-info.java`:

~~~java
module com.acme.cli {
    requires com.acme.contract;
}
~~~

File `src/com.acme.cli/com/acme/cli/Main.java`:

~~~java
package com.acme.cli;

import module com.acme.contract;

public class Main {

    public static void main(String[] args) {
        Message message = new Message("Hello Java 25");

        // Logger is brought into scope by module import because
        // com.acme.contract requires transitive java.logging.
        Logger logger = Logger.getLogger(Main.class.getName());

        logger.info(message.text());
    }
}
~~~

Why is `Message` valid? Because the CLI module reads `com.acme.contract` and package `com.acme.contract.api` is exported. Why is `Logger` valid? Because CLI reads `java.logging` **through** the transitive dependency provided by contract, and `java.util.logging` is exported.

### 5.4. Compiling and running

In the root directory containing `src`:

~~~bash
java -version
javac -version

javac --release 25 --module-source-path src -d mods \
  -m com.acme.contract,com.acme.cli

java --module-path mods \
  -m com.acme.cli/com.acme.cli.Main
~~~

Lines ending in `\` use Linux/macOS shell line continuation. In PowerShell, run each command on **a single line**:

~~~powershell
javac --release 25 --module-source-path src -d mods -m com.acme.contract,com.acme.cli
java --module-path mods -m com.acme.cli/com.acme.cli.Main
~~~

Expected output includes a message from `java.util.logging.Logger`, such as:

~~~text
INFO: Hello Java 25
~~~

Log/timestamp formatting may vary by runtime. Verify that the JDK is actually 25, since `import module` only became official syntax in Java 25.

### 5.5. Three intentional failure experiments

**Experiment A — Remove `requires com.acme.contract;` from CLI:**

~~~java
module com.acme.cli {
    // no longer requires com.acme.contract
}
~~~

Now `import module com.acme.contract;` **does not grant read access**. The compiler must report an error regarding an unreadable module or inaccessible type. Fix by restoring `requires`, **not** by adding `import module` again.

**Experiment B — Remove `exports com.acme.contract.api;` from contract:**

~~~java
module com.acme.contract {
    requires transitive java.logging;
    requires java.xml;
    // no exports com.acme.contract.api;
}
~~~

CLI still reads contract, but `Message` is no longer an API exported to other modules. `import module` does not bypass encapsulation. Fix with `exports` per API design requirements; do not broaden `opens` or `--add-exports` as the primary approach.

**Experiment C — Try using `SecretEngine`:**

~~~java
// In Main.java
SecretEngine engine = new SecretEngine(); // Invalid!
~~~

Package `com.acme.contract.internal` is not exported. Even if you add:

~~~java
import com.acme.contract.internal.SecretEngine;
~~~

the compiler still forbids using this API from the CLI module under JPMS rules. The cause is **accessibility**, not a missing import statement. Expose a public method in contract's API instead if that capability truly needs to be provided.

### 5.6. Transitive vs. non-transitive experiment

In the current contract module:

~~~java
requires transitive java.logging;
requires java.xml;
~~~

`java.util.logging.Logger` can enter `com.acme.cli` via `import module com.acme.contract;`. However, `org.w3c.dom.Document` from `java.xml` is **not** brought into scope by that import, because contract only has `requires java.xml;`, which does not propagate readability to CLI.

If CLI genuinely needs to work directly with the XML API, a clear choice is to declare:

~~~java
module com.acme.cli {
    requires com.acme.contract;
    requires java.xml;
}
~~~

and then:

~~~java
import org.w3c.dom.Document;
~~~

Or `import module java.xml;` once the module is readable. Do not change contract to `requires transitive java.xml;` merely to save import lines if XML is **not** part of contract's public API.

## 6. `requires transitive`: An API Design Tool, Not a Way to Shorten Imports at Any Cost

An API module may use types from another module in its **public signatures**:

~~~java
// module com.acme.contract
module com.acme.contract {
    requires transitive java.logging;
    exports com.acme.contract.api;
}
~~~

Suppose contract's public API has:

~~~java
package com.acme.contract.api;

import java.util.logging.Logger;

public interface LogAware {
    Logger logger();
}
~~~

When the client only `requires com.acme.contract;`, it reads `java.logging` via the transitive requirement and can therefore use `Logger` in API signatures without being forced to write `requires java.logging;` itself.

**Sound design:** use `requires transitive` when dependency N is part of the API that consumers of M need to read. Plain `requires` should suffice for M's implementation details.

**Do not equate** propagating readability with “re-exporting a package”: module M does not become the owner of N's packages; Java merely allows consuming modules to read N along the graph. And `import module M;` does not turn N into a binary part of M.

### A lifecycle example during API refactoring

Initially `com.acme.contract` defined its own `LoggerAdapter` type. Later, the team moved the logging contract to `com.acme.logging.api`:

~~~java
module com.acme.contract {
    requires transitive com.acme.logging.api;
    exports com.acme.contract.api;
}
~~~

Clients still `requires com.acme.contract;`, yet also read `com.acme.logging.api` through the transitive relationship. Depending on exports structure, `import module com.acme.contract;` can also bring short names of exported types from the new API module into scope. This helps during controlled refactoring; renaming types, packages, or signatures still requires compatibility testing.

## 7. `import module java.se`: The Aggregator Module Case

`java.se` is a module aggregating the standard components of Java SE. It exports no packages of its own, yet has many `requires transitive` edges to other Java SE modules; in Java 25, `java.se` also includes a transitive dependency on `java.base`. Therefore:

~~~java
import module java.se;
~~~

can bring short names of exported types from many Java SE modules into the same compilation unit. However, two points require attention:

**First: the module must be resolved/read.** For classpath/unnamed module applications, `java.se` is **not in the default root module set**. Oracle Java 25 documentation instructs adding:

~~~bash
javac --release 25 --add-modules java.se Example.java
java --add-modules java.se Example
~~~

For a named module, design explicitly:

~~~java
module com.acme.example {
    requires java.se;
}
~~~

**Second: an overly broad type scope easily causes ambiguity.** For example, both `java.util.List` and `java.awt.List` share the short name `List`, and `java.lang.classfile.Label` and `java.awt.Label` share `Label`. `import module java.se;` can pull far more colliding types into scope than focused imports.

Therefore, **do not use `java.se` by default just to “import everything” in large applications**. Use specific module imports or single-type imports when you want API dependencies to remain transparent.

## 8. Name Collisions and Precedence Rules

When multiple modules have `public` top-level types with the same name, module import cannot guess which one you mean.

### 8.1. Example `List`: `java.base` vs. `java.desktop`

~~~java
import module java.base;
import module java.desktop;

class AmbiguousTypes {

    // COMPILE ERROR: List could be java.util.List or java.awt.List.
    List items;
}
~~~

Both modules have exported packages containing a type named `List`. Resolution:

~~~java
import module java.base;
import module java.desktop;

import java.util.List;

class FixedTypes {
    List<String> items = List.of("A", "B");
    java.awt.List awtList; // use fully qualified name when AWT is genuinely needed
}
~~~

An explicit **single-type-import** selects `java.util.List` over the two on-demand options. Or keep both with fully qualified names so readers do not have to guess.

### 8.2. Sometimes a single module import still causes ambiguity

JLS Java 25 cites the example of `import module java.desktop;` and the name `Element`: packages `javax.swing.text` and `javax.swing.text.html.parser` both export a type named `Element`. Multiple `import module` declarations are not needed to encounter a conflict.

Do not confuse the compiler reporting `reference to Element is ambiguous` with an unreadable-module error. The proper fix is **single-type-import** or **fully qualified name**, not `--add-reads` or `--add-exports`.

### 8.3. Recommended code review rules

- Use module import when it significantly reduces boilerplate for cohesive APIs within the same module.
- If multiple colliding names appear, add explicit imports for frequently used types.
- If the name list becomes hard to read, switch back to per-type imports; clear code usually matters more than saving a few lines.
- Do not use `import module java.se;` as a default substitute for explicit imports in public libraries.
- Keep public types in exported packages; avoid importing another module's internals via options that open encapsulation.

## 9. Classpath, Module Path, and Automatic Modules

### 9.1. Unnamed module

Traditional files or JARs on the classpath typically belong to the **unnamed module**. In this context, source code can still use Java 25 module imports:

~~~java
// XmlCheck.java, no module-info.java
import module java.xml;

public class XmlCheck {
    public static void main(String[] args) throws Exception {
        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        System.out.println(factory.getClass().getName());
    }
}
~~~

The example uses `DocumentBuilderFactory` from `javax.xml.parsers`, a package exported by `java.xml`.

~~~bash
javac --release 25 XmlCheck.java
java XmlCheck
~~~

`java.xml` is a standard module resolved by default in typical classpath contexts; if using a trimmed runtime image, verify that the module is still present. Having no `module-info.java` **does not mean JPMS is completely bypassed**: the JDK still uses the module graph to manage system modules.

### 9.2. Named module

When `module-info.java` is present, `requires` is an explicit dependency contract. A named module **does not automatically read every module on the module path**. For example:

~~~java
module com.acme.xmlapp {
    requires java.xml;
}
~~~

Only after reading `java.xml` does `import module java.xml;` become valid inside that module's code. Migrating an application from the classpath to the module path can expose dependencies previously assumed to be “implicitly available.”

### 9.3. Automatic modules

A JAR without `module-info.class` can be treated as an **automatic module** on the module path. It gets a module name, exports packages under automatic-module rules, and has different readability configuration from an explicit named module.

`import module M;` can be used with that module **if M is resolved and read**. However, an automatic module name derived from a JAR filename or manifest may change when the library ships an official module descriptor. Do not design public APIs around unstable automatic module names without assessing risk. Prefer libraries with stable module names.

### 9.4. `--add-modules` vs. `--add-reads`

| Option | Primarily affects what? | Equivalent to `requires` in source? |
| --- | --- | --- |
| `--module-path` | Where observable modules are located | **No** |
| `--add-modules M` | Adds module to the root/resolution set | **No**; does not by itself make named module A read M |
| `--add-reads A=B` | Adds a readability edge for module A in that run/compilation | Override only; does not replace the contract in `module-info.java` |
| `--add-exports M/p=A` | Opens access to package `p` from M to A in a specific context | Not equivalent to designing a public export |
| `--add-opens M/p=A` | Permits deeper reflective access | **Does not** import types for compilation |
| `import module M;` | Brings short names of valid types into source file scope | **Does not** alter the module graph |

Flags like `--add-reads` / `--add-exports` have special roles when migrating legacy systems or testing compatibility. **Do not treat them as default configuration** to bypass modern module API boundaries. Prefer fixing `module-info.java` and designing proper exports.

## 10. Using JDK 25 Tools to See the Real Graph

When suspecting a wrong module path, dependency, or import, do not read IDE error messages alone. Use the tools of the active JDK.

### 10.1. Checking version, present modules, and descriptors

~~~bash
java -version
javac -version
java --list-modules
java --describe-module java.sql
java --describe-module java.se
~~~

`--list-modules` shows modules observable in the runtime image, **not** the readability relationships of a specific application.

`--describe-module java.sql` shows the `requires` and `exports` directives of the JDK module. With JDK 25, look for `requires transitive` entries pointing to indirectly imported modules.

### 10.2. Printing the resolution process

With the two-module project compiled in Section 5:

~~~bash
java --show-module-resolution --module-path mods \
  -m com.acme.cli/com.acme.cli.Main
~~~

The output lists modules and relationships pulled into resolution. Look for `com.acme.cli`, `com.acme.contract`, and `java.logging` / `java.xml`, then compare against `module-info.java`. **Do not conclude readability merely by seeing a module name appear**; trace the `requires` and `requires transitive` paths.

### 10.3. Analyzing dependencies with `jdeps`

~~~bash
jdeps --module-path mods --module com.acme.cli
~~~

`jdeps` inspects class/module dependencies at the bytecode level. It can confirm which packages/types a class actually depends on, though it is not a tool for checking full *source-level import* semantics. A module import may bring many types into scope while source uses only one; `jdeps` focuses on **actual post-compilation dependencies**, not listing “every name that could be imported.”

### 10.4. Three error classes and how to tell them apart

| Message / Symptom | Cause Class | Resolution |
| --- | --- | --- |
| `module M is not read by the current module` | Readability | Add appropriate `requires M;` or fix `requires transitive` path |
| `module not found: M` | Resolution / module path / version | Check module existence, module path, and root resolution |
| `package p is not visible` or `package p is not exported` | Accessibility / exports | Use API from an exported package, or adjust module contract if owner agrees |
| `cannot find symbol T` when module is right | Import scope, type name, or missing dependency | Verify T is public/exported, full name, and right JDK |
| `reference to T is ambiguous` | Multiple same-named types imported on demand | Add explicit single-type import or use fully qualified name |
| `class file has wrong version` / unrecognized syntax | Wrong compiler/JDK version | Verify `javac -version`, Gradle/Maven toolchain |
| Green in IDE, fails in CI | Different classpath/module path or missing `module-info` in pipeline | Compare compile tasks, flags, and module dependencies |

Do not add `--enable-preview` to the compile command to “fix” `import module` on JDK 25: JEP 511 is final. If the compiler still rejects the syntax, verify **which JDK is actually running** first.

## 11. Module Design Rules to Apply

### 11.1. Design readability where the module contract is owned

If module `orders` provides an API for `billing`, a sound model is:

~~~java
// orders/module-info.java
module com.example.orders {
    exports com.example.orders.api;
}
~~~

~~~java
// billing/module-info.java
module com.example.billing {
    requires com.example.orders;
}
~~~

Inside billing:

~~~java
package com.example.billing;

import module com.example.orders;

// Use public types in com.example.orders.api as needed.
class BillingService { }
~~~

Do not add `requires transitive com.example.orders;` in `billing` unless **modules reading billing also need to read orders as part of billing's public API**. This avoids needlessly expanding the dependency graph.

### 11.2. Public API and implementation details

For a library, **export the fewest packages necessary**. Do not export an `internal` package merely because one class in a consuming module accesses it directly. If multiple modules need a type, move that type into an intentional API package and test compatibility.

The shorter a module import is, the easier it becomes to obscure that a module is using many parts of an API; therefore in production code, combine it with checks:

- `module-info.java` has the right `requires` for every dependency.
- Corresponding `exports` truly belong to the public contract.
- No unintended dependency cycles.
- No reliance on `--add-exports` in the launcher to reach JDK internals.
- No using `requires transitive` solely to avoid explicit imports in client code.
- Dependencies resolve properly locally, in CI, and in runtime images (including `jlink`).

### 11.3. When should you choose module import?

**Consider it** when a module has multiple exported packages that a client uses as a cohesive API, such as `java.sql` or `java.xml`. Concise syntax helps sample code, CLI utilities, and apps using many types from one module.

**Consider per-type imports** when production code is small, needs to state dependencies precisely, or faces name collisions. There is no rule forcing a switch from `import java.util.List;` to `import module java.base;` in Java 25.

**Do not treat it as a “module dependency manager”:** module import does not download Maven/Gradle dependencies, does not place JARs on the module path, does not replace `requires`, and does not cause modules to resolve automatically at runtime.

## 12. Relation to Other Applicable Java 25 Capabilities

This topic sits within the modern Java 25 track, so place `import module` in the broader picture without applying instructions from older previews:

| Java 25 Capability | Status in JDK 25 | Relation to Module Import / Graph |
| --- | --- | --- |
| Module import declarations — JEP 511 | **Final** | Resolves short names of exported types from read modules |
| Compact source files — JEP 512 | **Final** | Compact units implicitly import `java.base` |
| Flexible constructor bodies — JEP 513 | **Final** | Separate language feature; does not alter readability |
| Scoped Values — JEP 506 | **Final** | Runtime API in JDK library; requires no new module import if used from `java.base` |
| Key Derivation Function API — JEP 510 | **Final** | Use public API and matching JDK module; no preview needed |
| AOT cache — JEP 514/515 | JDK 25 runtime option | Optimizes startup; does not alter name scope or `requires` in source |
| JFR observability | Runtime tool | Observes behavior; does not grant module permissions |
| Vector API — JEP 508 | **Incubator** in JDK 25 | Module `jdk.incubator.vector` must be resolved/read; `import module` does not replace `--add-modules` or `requires` |

**Remember:** do not pass `--enable-preview` for JEP 511 or 512 in Java 25. The Java 23/24 preview rounds have ended; when learning JDK 25, rely on the corresponding JLS/Javadoc. Other experimental features still have their own opt-in procedures, which are not requirements of module import.

## 13. Comprehensive Practice Lab

**Context:** the team builds a Java 25 application consisting of `com.acme.contract` and `com.acme.cli`. The task is to spot places where source imports and module dependencies get confused.

### Part A — Valid baseline

1. Create the source tree from Section 5.
2. Compile with JDK 25 without enabling preview.
3. Run the CLI module and confirm the log uses `Message` and `Logger`.
4. Open the module descriptor and explain why `Logger` is imported via `requires transitive java.logging`.

**Pass** when you can explain both read paths: CLI → contract and CLI → logging via contract.

### Part B — Testing a readability error

1. Remove `requires com.acme.contract;` in CLI while keeping `import module com.acme.contract;`.
2. Compile and record the error about the unread module.
3. Restore `requires` and recompile.

**Pass** when you demonstrate that **import does not create `requires`**.

### Part C — Testing an exports error

1. Remove `exports com.acme.contract.api;` from contract while keeping `requires`.
2. Try using `Message` from CLI.
3. Record the error and restore `exports`.
4. Try importing `SecretEngine` from the internal package.

**Pass** when you explain why a class being `public` is insufficient when its package is not exported.

### Part D — Testing transitivity

1. Keep `requires transitive java.logging`, verify `Logger` works in CLI.
2. Temporarily change to `requires java.logging` (non-transitive); recompile.
3. If CLI truly needs the logging API, add `requires java.logging;` in CLI itself and check the import/type-name mechanism; or restore `transitive` if logging is part of the API contract.
4. Explain why `java.xml` is not read by CLI by default even though contract `requires java.xml`.

**Pass** when distinguishing contract's own dependencies from dependencies propagated via the public API.

### Part E — Testing name collisions

1. Write a file importing `java.base` and `java.desktop`.
2. Use `List` and observe the ambiguity error.
3. Add `import java.util.List;` and recompile.
4. Explain why changing imports does not alter the module graph.

**Pass** when resolving the error solely through **name binding**, without VM flags.

### Part F — Tracing the graph

1. Run `java --describe-module com.acme.contract` on the appropriate module path.
2. Use `java --show-module-resolution` when running the application.
3. Use `jdeps` to identify the types/packages actually used by classes.
4. Cross-check with the table in Section 4 to explain how resolved and readable modules differ.

**Pass** when delivering conclusions backed by compiler, module descriptor, and runtime resolution evidence.

## 14. Self-Assessment Questions

1. In Java 25, does `import module M;` automatically create `requires M;`? Why?
2. How do the three conditions resolution, readability, and accessibility differ?
3. Is a module shown by `java --list-modules` automatically read by every named module?
4. Why can `public class SecretEngine` in an unexported package still not be used from another module?
5. Which modules does `requires transitive N;` affect, and when should it be used in a public API?
6. Why does the client read `java.logging` from `com.acme.contract` yet not automatically read `java.xml` in the example?
7. Which modules besides `java.sql` can `import module java.sql;` bring short names from?
8. What does `import module java.se;` mean when `java.se` itself exports no packages? Why might classpath code need `--add-modules java.se`?
9. How does `exports p to A;` differ from `exports p;`?
10. Why does `opens p;` not automatically let compiled code access types in that package?
11. When both `java.util.List` and `java.awt.List` are imported on demand, what is the clearest fix for the ambiguity error?
12. How do `--module-path`, `--add-modules`, and `--add-reads` differ?
13. Why does `jdeps` not necessarily list every type that an `import module M;` statement **could** bring into scope?
14. Which types from `java.base` does a Java 25 compact source file receive automatically, and does it require preview?
15. When migrating from the classpath to named modules, why can previously compiling code suddenly fail with visibility/readability errors?
16. How do you design a contract module without overusing `requires transitive`?
17. When does `import module` offer clear value, and when are per-type imports better?
18. Before upgrading a JDK or building a trimmed runtime image, which modules must you verify are present and resolved?

## 15. References

- [Java SE 25 JLS §7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): import definition, requirement that the module be read, transitive packages, and ambiguity examples.
- [Java SE 25 JLS §7.7.1 — Dependences](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7.1): `requires`, `requires transitive`, and implicit dependence on `java.base`.
- [Oracle Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `java.base`, `java.sql`, `java.se`, and ambiguity examples.
- [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): design of the feature finalized in Java 25.
- [Java SE 25 — java.lang.module API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): module resolution and readability graph.
- [Java SE 25 JLS §7.3 — Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3): implicit module import in compact compilation units.
- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): compact source files as an official feature since Java 25.
- [Oracle JDK 25 java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `--module-path`, `--add-modules`, `--show-module-resolution`.
- [Oracle JDK 25 javac command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--module-source-path`, `--release 25`, and named module compilation.
- [Oracle JDK 25 jdeps command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html): inspecting module/package dependencies at the bytecode level.
