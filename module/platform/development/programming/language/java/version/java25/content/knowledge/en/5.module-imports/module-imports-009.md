# Choosing Module Import for Clarity, Project Conventions, and Maintainability

## 1. The Problem: Do Fewer Import Lines Automatically Mean Higher Maintainability?

In Java, a single operation can require multiple types coming from different packages:

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
~~~

With **Java 25**, public types in packages exported by the `java.base` module can be brought into reference scope with one line:

~~~java
import module java.base;
~~~

This is a **module import declaration** under JEP 511, an **official** feature starting in Java 25, no longer preview. However, shrinking four lines down to one is **not enough to conclude** the new style is better for every file: importing by module widens the usable name set, increases the chance of name collisions, and sometimes obscures which APIs a class depends on.

The lesson **Choosing Module Import for Clarity, Project Conventions, and Maintainability** belongs to the **Module import** chapter of the **JAVA_VERSION_JAVA25** module. The content selects knowledge **that remains accurate and useful in Java 25 and beyond**, without applying older instructions requiring `--enable-preview` for JEP 511.

Module `JAVA_VERSION_JAVA25` also covers compact source files, instance main, flexible constructors, `ScopedValue`, the key derivation API, AOT cache, and JFR. In this lesson, those capabilities appear only as **context where Java types are used**; the focus is writing imports so readers understand dependencies and builds remain stable as projects grow.

### After this lesson you can

1. State the exact meaning of `import module M;`, especially **export** and **readability** requirements.
2. Distinguish module import, single-type import, package wildcard import, and `requires` in `module-info.java`.
3. Decide when to prefer `import module java.base;` or a business module, and when to use an explicit list of type imports.
4. Detect collisions such as `List`, `Date`, or other same-named types from different modules/packages.
5. Establish import conventions suitable for short scripts, compact source files, JPMS modules, shared libraries, and multi-team projects.
6. Keep code readable when adding dependencies or upgrading JDK versions without accidentally changing which type gets resolved.
7. Write build/CI checks and code review workflows when migrating from one import style to another.

> **Technical scope:** Java SE 25/JDK 25, JEP 511, and Java Language Specification (JLS) §7.5.5. Examples are self-contained, using APIs included in the JDK; one example with custom modules is purely illustrative. On Java 25, `import module` **does not require `--enable-preview`**.

## 2. What Does Module Import Do Under Java 25?

Syntax:

~~~java
import module java.base;
~~~

Or in general:

~~~text
import module <module-name>;
~~~

Under JLS §7.5.5, a **single-module-import declaration** makes **`public` top-level class/interface** types in packages exported by the specified module to the current compilation unit referenceable by **simple name** (*on demand*).

It also includes public types from packages exported by related modules when they are read via **`requires transitive`** in the imported module's dependency chain.

Example:

~~~java
import module java.base;

class InventorySummary {
    public static void main(String[] args) {
        Map<String, Integer> stock = Map.of(
            "book", 3,
            "pen", 12
        );

        List<String> lowStock = stock.entrySet().stream()
            .filter(entry -> entry.getValue() < 5)
            .map(Map.Entry::getKey)
            .toList();

        System.out.println(lowStock);
    }
}
~~~

When run with JDK 25:

~~~bash
java InventorySummary.java
~~~

`Map` belongs to `java.util`, `List` also belongs to `java.util`, and `Stream` is used through Java SE collection APIs. Public types of packages exported by `java.base` sit in the import candidate set.

**It does not mean** the JVM must load every class in `java.base` at execution time. `import` is a mechanism supporting **source-code name resolution**, not an eager-load instruction for all classes.

### Foundational limitations

- Only **accessible** types can be used. `import module` cannot break JPMS `exports` boundaries.
- Does not automatically import **static methods/fields**. To call `emptyList()` instead of `Collections.emptyList()`, you still need `import static java.util.Collections.emptyList;` or the full name.
- Does not automatically bring every **nested class** into scope directly like a single-type import. You can use `Map.Entry` or import the nested type explicitly when needed.
- Does not make a module a runtime dependency. **Module readability** must be satisfied independently.
- Does not affect other Java files in the same package; `import` scope is strictly within the **compilation unit** containing it.
- Does not create new JDK APIs, nor change algorithms, performance, or JAR loading merely from changing import statements.

## 3. Four Ways to Bring Types into Reference Scope

Suppose a class uses `List`, `Map`, and `Collectors`.

| Style | Example | Name Scope Introduced | Characteristics |
| --- | --- | --- | --- |
| Single-type | `import java.util.List;` | One specific type | Clear type origin, easy to review |
| Package on-demand | `import java.util.*;` | Accessible types of one package | More concise, yet excludes subpackages |
| Module on-demand | `import module java.base;` | Accessible types in exported packages and eligible transitive dependencies | Concise when using many packages of one module |
| Fully qualified name | `java.util.List<String>` | Only that specific reference site | Unambiguous at point of use, verbose if repeated |

**Do not confuse the two wildcard styles:**

~~~java
import java.util.*;       // Does not import java.util.stream.Stream.
import module java.base;  // Can make Stream available via java.util.stream.
~~~

`java.util.*` names a single package and **does not traverse into all subpackages**. `import module java.base` covers packages exported by that module, not an arbitrary package tree.

### Comparative example

**Per-type imports:**

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;

public class MapReport {
    public static void main(String[] args) {
        Map<Character, String> grouped = Stream.of(
                "apple", "banana", "cherry")
            .collect(Collectors.toMap(
                text -> text.charAt(0),
                Function.identity()));

        System.out.println(grouped);
    }
}
~~~

**Module import:**

~~~java
import module java.base;

public class MapReport {
    public static void main(String[] args) {
        Map<Character, String> grouped = Stream.of(
                "apple", "banana", "cherry")
            .collect(Collectors.toMap(
                text -> text.charAt(0),
                Function.identity()));

        System.out.println(grouped);
    }
}
~~~

Both versions target the **same types, same logic, and same output**. How “good” one is should be judged by source comprehension, number of types used, ambiguity risk, and repository conventions.

## 4. Decision Tree: When Should You Use Module Import?

~~~mermaid
flowchart TD
    A[Need types from a readable module?] --> B{Module clear and exported?}
    B -- No --> X[Resolve requires / dependencies / exports]
    B -- Yes --> C{Using only a few types with important origins?}
    C -- Yes --> D[Prefer single-type imports]
    C -- No --> E{Using multiple packages in one cohesive module?}
    E -- No --> D
    E -- Yes --> F{Prone to name collisions or sensitive public API?}
    F -- Yes --> G[Use explicit imports or combine]
    F -- No --> H{Project/toolchain accepts Java 25?}
    H -- No --> D
    H -- Yes --> I[Consider import module]
    I --> J[Compile + review + check conventions]
    G --> J
    D --> J
~~~

### Short rules for development teams

1. **Few types, origin matters:** use `import java.util.List;`, `import java.time.Instant;`.
2. **Many types from one cohesive module:** consider `import module java.base;` or `import module java.xml;`.
3. **Common names prone to collisions:** keep single-type imports for `List`, `Date`, `Element`, `Label` or use fully qualified names at sensitive sites.
4. **Public APIs, libraries, long-lived code:** prioritize explicitness; do not rewrite imports en masse just for fewer lines.
5. **Small compact source files:** accept the implicit `java.base` import; do not add a redundant import line.
6. **Multiple modules/library versions:** get `module-info.java` and the dependency graph right first; imports only shorten names.
7. **Repositories with a style guide:** follow the current convention or update it via a dedicated RFC/PR, rather than mixing styles ad hoc.

## 5. Scenario A — Experimental Programs, Learning Examples

If a program is a single file using many collections, streams, and date/time types from `java.base`, module import is very practical.

File `DailyNotes.java`:

~~~java
import module java.base;

public class DailyNotes {
    public static void main(String[] args) {
        List<String> tasks = List.of(
            "Read code",
            "Run tests",
            "Review PR");

        Map<Integer, String> index = new LinkedHashMap<>();
        for (int i = 0; i < tasks.size(); i++) {
            index.put(i + 1, tasks.get(i));
        }

        LocalDate today = LocalDate.now();

        index.forEach((key, value) ->
            System.out.println(today + " #" + key + ": " + value));
    }
}
~~~

Run:

~~~bash
java DailyNotes.java
~~~

Here, `List`/`Map`/`LinkedHashMap` belong to `java.util` and `LocalDate` belongs to `java.time`. Instead of four single-type imports, one `import module java.base;` fits because all types live in the same standard module and the main goal is reading program logic.

### When using a Java 25 compact source file

File `QuickNotes.java`:

~~~java
void main() {
    List<String> tasks = List.of("Compile", "Test", "Deploy");
    Map<String, Integer> lengths = tasks.stream()
        .collect(Collectors.toMap(
            Function.identity(),
            String::length));

    IO.println(lengths);
}
~~~

Run:

~~~bash
java QuickNotes.java
~~~

This is a **compact source file** (JEP 512). Under Java SE 25, a compact compilation unit already **implicitly imports on demand public types in packages exported by `java.base`**, equivalent to `import module java.base;`. Thus `List`, `Map`, `Collectors`, and `Function` work without explicit imports.

**Do not add `import module java.base;` mechanically** when the compilation unit already has the equivalent implicit import. If converting to an explicit class, add the required imports or choose module import per conventions.

## 6. Scenario B — Business Code in a Long-Lived Project

A small service may use only a few standard types:

~~~java
package vn.acme.orders;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderSnapshot(
        UUID orderId,
        Instant createdAt,
        List<String> items) {
}
~~~

For a **public contract** like `OrderSnapshot`, explicit import names help:

- Reviewers see which API types are used without inspecting an entire module.
- Analysis tools and code navigation easily cross-check nominal dependencies.
- Risk of misidentifying a same-named type when adding new imports/modules is lower.
- API changes across releases can be compared clearly across PRs.

`import module java.base;` **is also valid Java** for the snippet above, yet the lines saved are negligible. This is a **maintainability convention recommendation**, not a language requirement.

### Scenario prone to choosing the wrong type

A controller receives both JDBC data and domain objects, using `Date` and `Time` in many places. With a broad module import, readers must determine whether it means `java.util.Date`, `java.sql.Date`, a `java.time` type, or another class. For code with business and temporal meaning, choose modern types **fit for purpose** (such as `LocalDate`, `Instant`, or a specific JDBC type), and import explicitly or write canonical names on collisions.

**Imports cannot fix a domain model.** Switching from `java.util.Date` to `java.time.Instant` is an **API change**, not merely a style change.

## 7. Scenario C — Using Specialized Modules in the JDK

Not every module import is as broad as `java.base`.

### 7.1. `java.sql` example without a real database

File `JdbcInfo.java`:

~~~java
import module java.sql;
import java.util.Enumeration;

public class JdbcInfo {
    public static void main(String[] args) {
        Enumeration<Driver> drivers = DriverManager.getDrivers();

        int count = 0;
        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();
            System.out.println(driver.getClass().getName());
            count++;
        }

        System.out.println("Available JDBC drivers: " + count);
    }
}
~~~

`Driver` and `DriverManager` belong to `java.sql`, while `Enumeration` belongs to `java.util`, so the example explicitly imports `java.util.Enumeration`. This combination keeps type origins clear and avoids unnecessarily relying on `requires transitive` chains. Note that a clean JDK may have no third-party JDBC drivers, so `count = 0` is **normal**, not a sign that `import module` failed.

Run:

~~~bash
java JdbcInfo.java
~~~

If a real application connects to PostgreSQL, the driver JAR and database configuration must still be on the classpath/module path. `import module java.sql;` **does not load drivers**, open database connections, or configure datasources.

### 7.2. `java.xml` example

File `XPathReport.java`:

~~~java
import module java.xml;

public class XPathReport {
    public static void main(String[] args) throws Exception {
        XPath xpath = XPathFactory.newInstance().newXPath();
        String xml = "<catalog><item>Java 25</item></catalog>";

        InputSource source = new InputSource(new StringReader(xml));
        String value = xpath.evaluate("/catalog/item", source);

        System.out.println(value);
    }
}
~~~

`XPath`/`XPathFactory` are exported from packages in `java.xml`. `InputSource` is also in a package exported by `java.xml`, whereas `StringReader` belongs to `java.base` and enters scope if the module graph permits transitive reading.

To **avoid relying on an unnecessary transitive assumption** when production code uses `StringReader`, add an explicit import:

~~~java
import module java.xml;
import java.io.StringReader;
~~~

This exemplifies the convention of **combining module import with single-type import** to highlight API roles where needed. No rule forces every import in a file to share the same form.

> Technical note: module import only takes effect when the module is **read** by the current code. On the classpath, common Java SE modules such as `java.sql`/`java.xml` are typically in the resolved module set. In a named JPMS module, this depends on `module-info.java` and `requires`.

## 8. Crucial Boundary: `import module` Differs from Module `requires`

Two declarations look similar yet **serve two different layers**:

~~~java
import module java.sql;
~~~

~~~java
module vn.acme.reporting {
    requires java.sql;
}
~~~

| Statement | Where Used | Meaning |
| --- | --- | --- |
| `import module java.sql;` | A Java source file | Allows using simple names from read exported packages |
| `requires java.sql;` | Inside `module-info.java` of a named module | Declares module dependency and module readability |
| `requires transitive java.sql;` | Inside `module-info.java` | Readers of the current module also read `java.sql` |
| `exports vn.acme.reporting.api;` | Inside `module-info.java` | Permits other modules to access public types of the exported package |
| `opens ...` | Inside `module-info.java` | Controls opening a package for deep reflection per JPMS rules |

**You cannot replace `requires java.sql;` with `import module java.sql;`** if the source belongs to a named module that lacks permission to read `java.sql`. Under the JLS, module import causes a compile-time error when the imported module is not read by the current module.

### 8.1. Compilable named Java module example

Structure:

~~~text
module-import-demo/
└── src/
    └── main/
        └── java/
            ├── module-info.java
            └── vn/
                └── acme/
                    └── reporting/
                        └── Main.java
~~~

`module-info.java`:

~~~java
module vn.acme.reporting {
    requires java.sql;
}
~~~

`vn/acme/reporting/Main.java`:

~~~java
package vn.acme.reporting;

import module java.sql;
import java.util.Enumeration;

public class Main {
    public static void main(String[] args) {
        int count = 0;
        Enumeration<Driver> drivers = DriverManager.getDrivers();

        while (drivers.hasMoreElements()) {
            System.out.println(drivers.nextElement().getClass().getName());
            count++;
        }

        System.out.println("Detected drivers: " + count);
    }
}
~~~

Compile from the example root directory:

~~~bash
javac --release 25 -d out \
    src/main/java/module-info.java \
    src/main/java/vn/acme/reporting/Main.java
~~~

Run:

~~~bash
java --module-path out --module vn.acme.reporting/vn.acme.reporting.Main
~~~

This command requires no external JDBC driver just to list drivers. `requires java.sql;` lets the named module read `java.sql`; `import module java.sql;` resolves simple names.

### 8.2. What if `requires` is removed?

Keep `import module java.sql;` in `Main.java` while deleting `requires java.sql;` in `module-info.java`. Inside named module `vn.acme.reporting`, the compiler is not allowed to use an unread module, so the build fails. Do not patch over it with `--add-reads` across environments if that dependency is part of the long-term design: **declaring `requires` explicitly** is the right choice for a named module.

## 9. Imports Do Not Bypass `exports` or `public` Visibility

A JPMS library might declare:

~~~java
module vn.acme.catalog {
    exports vn.acme.catalog.api;
}
~~~

And keep its implementation in:

~~~text
vn.acme.catalog.api.Product
vn.acme.catalog.internal.ProductStore
~~~

Suppose the consuming module declares:

~~~java
module vn.acme.orders {
    requires vn.acme.catalog;
}
~~~

In a source file of `vn.acme.orders`:

~~~java
import module vn.acme.catalog;
~~~

Public top-level types from `vn.acme.catalog.api` can become import candidates. Types in `vn.acme.catalog.internal` are **not exported**, so they cannot be used merely via a module import statement.

A `public class` also does not imply its package is exported by JPMS. To access it from another named module, both **type accessibility** and appropriate **readability/export** are required.

### Qualified exports and `requires transitive`

Hypothetical example:

~~~text
module catalog {
    exports api;
    exports special to orders;
    requires transitive pricing;
    requires audit;
}
~~~

If `orders` reads `catalog`, importing module `catalog` can bring in public types from `api`, `special` (because it is exported specifically to `orders`), and exported packages of `pricing` in the transitive read set. It does **not** import packages exported only to other modules or types from `audit` if `catalog` only has a regular `requires audit`.

This is why module import is not simply equivalent to “importing every package in the JAR.” It reflects **JPMS contracts** and module read relationships.

~~~mermaid
flowchart LR
    O[Module orders] -->|requires| C[Module catalog]
    C -->|exports api| P[Public API types]
    C -->|exports special to orders| S[Qualified API types]
    C -->|requires transitive| R[Module pricing]
    C -->|requires| A[Module audit]
    R -->|exports| T[Pricing public API]
    A -.->|Not added by default via import catalog| X[Audit public API]
~~~

When a library changes `exports` or `requires transitive`, the **set of simple names** from `import module ...` can also change. For many repositories, that is a factor to weigh when choosing module imports in long-lived code.

## 10. Name Collisions: The Biggest Clarity Concern

Module import is **on-demand**: names are resolved only when actually used. If two modules/packages have top-level types with the same simple name, the compiler may report an **ambiguous reference**.

### 10.1. Example of `List` from `java.util` and `java.awt`

File `AmbiguousList.java`:

~~~java
import module java.base;
import module java.desktop;

class AmbiguousList {
    public static void main(String[] args) {
        List<String> values = List.of("a", "b");
        System.out.println(values);
    }
}
~~~

On JDK 25, `List` could be `java.util.List` (interface) or `java.awt.List` (class). The compiler does not pick one type based on the author's “seemingly reasonable intent”; an ambiguous reference error occurs.

Run to observe the controlled failure:

~~~bash
javac --release 25 AmbiguousList.java
~~~

This is an **intentionally uncompilable example**; do not commit it into production build branches.

### 10.2. Fixing with single-type import

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

class ResolvedList {
    public static void main(String[] args) {
        List<String> values = List.of("a", "b");
        System.out.println(values);
    }
}
~~~

`import java.util.List;` supplies an explicit choice for simple name `List`, resolving the collision from the module imports.

If the file genuinely needs **both** types, you can write:

~~~java
import java.util.List;

class BothLists {
    void use() {
        List<String> items = List.of("a", "b");
        java.awt.List awtList = new java.awt.List();
        awtList.add(items.get(0));
    }
}
~~~

Depending on the UI or runtime environment, `java.awt.List` may require a graphical environment; this is a **type-resolution example**, not a guide for running GUIs on headless servers.

### 10.3. Even a single module import can cause name collisions

Ambiguity does not only occur when importing **two modules**. One module can export **multiple packages** containing types with the same simple name.

For instance, `java.desktop` exports packages containing `Element` from `javax.swing.text` and `javax.swing.text.html.parser`. A file with only:

~~~java
import module java.desktop;

class ParseModel {
    Element element;  // Potentially ambiguous without choosing a specific type
}
~~~

Can be fixed by:

~~~java
import module java.desktop;
import javax.swing.text.Element;
~~~

**Review convention:** after replacing multiple single-type imports with a module import, **recompile all sources using collision-prone simple names**, including names that did not collide under the previous imports.

### 10.4. Java 25 also introduces new types with familiar names

Oracle Java 25 examples cite `Label`, appearing in both `java.lang.classfile.Label` (from `java.base`) and `java.awt.Label` (from `java.desktop`). This illustrates the risk when exported API sets **grow across JDK releases**.

If code relates to the bytecode/class-file API, use an explicit name such as:

~~~java
import java.lang.classfile.Label;
~~~

If code belongs to AWT, use:

~~~java
import java.awt.Label;
~~~

Do not rely merely on the habit “`Label` must be AWT” after introducing broad module imports.

## 11. Name-Resolution Order and How to Fix Errors

When the compiler encounters a simple name like `List`, it applies scope, shadowing, and import rules per the JLS. For module imports, the key points are:

1. Types declared in an enclosing scope, types in the same package, and shadowing rules can govern lookup.
2. An explicit **single-type import** can resolve ambiguities from module imports.
3. A **package on-demand import** can take precedence over a module on-demand import under Java 25 rules.
4. Two types sharing the same simple name from module imports without a clearer choice cause a compile-time error.
5. Two different conflicting single-type imports are **not** rescued by adding a module import.

To reduce cognitive load for readers, projects should adopt a predictable convention: if a simple name could belong to multiple packages, **prefer per-type imports**; do not force reviewers to memorize every shadowing rule.

### Example where package import beats module import

~~~java
import module java.desktop;
import java.util.*;

class PackageWins {
    java.util.List<String> items =
        List.of("one", "two");
}
~~~

The line `import java.util.*;` allows `java.util.List` to be chosen from the package import under current rules. Still, in long-lived code, a **clearer** variant is usually:

~~~java
import module java.desktop;
import java.util.List;
~~~

Adding a single-type import directly signals intended usage and helps review tools understand it.

> `java.util.List<String>` is used on the field declaration in the example to emphasize the canonical name; once a suitable package or single-type import is selected, you can shorten it to `List<String>`.

## 12. `import module java.se`: Should You Use It for Every Program?

`java.se` is an **aggregator module**: it exports no packages directly yet transitively requires other Java SE modules, so `import module java.se;` can bring **very many** public types into scope.

~~~java
import module java.se;

class AllJavaSe {
    public static void main(String[] args) {
        System.out.println(LocalDate.now());
    }
}
~~~

According to Java 25 documentation, for programs in the **unnamed module/classpath**, note that `java.se` is not in the usual **default root modules** set; for example, you must make that module resolve with `--add-modules java.se`:

~~~bash
java --add-modules java.se AllJavaSe.java
~~~

In a named module, the right approach is declaring the corresponding dependency/readability in `module-info.java` intentionally, rather than expecting an import to activate the whole platform.

### Why not use `java.se` by default?

- **Overly broad dependency intent:** a class using only `Map` and `LocalDate` does not make its dependencies clearer by importing all of Java SE.
- **Name collisions:** more packages can bring `List`, `Date`, `Element`, and `Label` from disparate contexts into scope.
- **Hard to control in reviews:** module graph or JDK changes can introduce extra types into the candidate set.
- **Relies on launch/module-resolution configuration:** adds environmental conditions to explain.
- **Hard-to-maintain code conventions:** developers might assume they can use any platform type without considering module design.

`import module java.se;` remains a valid choice for **experiments, small utilities, or special sources genuinely needing APIs from many standard modules**. It is not “forbidden syntax”—just wider in scope than most production files need.

## 13. Is Module Import Needed in `module-info.java`?

Java SE 25 allows import declarations inside a **modular compilation unit**, i.e., a file containing a `module` declaration. For example, a library utility providing a service implementation using `Driver` from `java.sql`:

~~~java
import module java.sql;

module vn.acme.jdbc {
    requires transitive java.sql;
    provides Driver with vn.acme.jdbc.AcmeDriver;
}
~~~

This example illustrates using the simple name `Driver` in `provides`, assuming `AcmeDriver` is a valid implementation of `java.sql.Driver` and all service/module rules are met.

However, when reviewing a **module descriptor**, many teams will prefer:

~~~java
module vn.acme.jdbc {
    requires transitive java.sql;
    provides java.sql.Driver
        with vn.acme.jdbc.AcmeDriver;
}
~~~

The name `java.sql.Driver` keeps the service relationship explicit in the module's most important architectural file. **There is no rule mandating** the second form, yet it is easier to read for JPMS newcomers and avoids treating `import module` as a substitute for `requires`.

## 14. Import Conventions Suited to Each Project Type

An effective style guide should answer: which code favors module imports, which code requires explicit type imports, what to do on ambiguity, and who owns convention changes.

| Code Category | Default Choice to Consider | Reason |
| --- | --- | --- |
| Single-file short demo/CLI | `import module java.base;` or compact source implicit import | Reduces noise, focuses on algorithm |
| Example manipulating many `java.xml` APIs | `import module java.xml;` | Module API is fairly cohesive |
| File using only 2–4 types | Single-type imports | Easy to see dependencies |
| Public domain contract, DTO, library API | Single-type imports | Stability and clarity are critical |
| Code containing `List`, `Date`, `Element`, `Label` | Single-type or canonical names | Avoids ambiguity |
| Named module using JPMS | Explicit `requires`/`exports`; choose imports per file | Avoids mixing two layers of responsibility |
| Code receiving many transitive dependencies | Explicit imports for key types | Avoids hiding actual dependencies |
| Generated code | Follow versioned generator/template | Avoids noisy diffs on regeneration |
| Stable legacy code | Convert only when concrete benefit exists | Avoids adding risk merely for new style |
| Multi-JDK / un-upgraded compiler project | Keep syntax understood by lowest release | JDK < 25 does not accept final syntax under the same rules |

These are **team recommendations**, not Java limitations. A repository may permit broader module import usage if backed by proper tests, IDE support, and review conventions.

### Sample short policy for project documentation

> **Java 25 import convention**
>
> - Use single-type imports for public APIs, domain models, and key module boundaries.
> - Allow `import module java.base;` in demos, compact utilities, or files using enough Java SE packages to improve readability.
> - Allow `import module M;` with cohesive JPMS libraries when the project declares explicit dependency/readability and compile tests.
> - When a simple-name collision occurs, add an explicit single-type import or canonical name; do not leave ambiguous names.
> - Avoid `import module java.se;` by default in production code.
> - Do not use `--enable-preview` for JEP 511 on JDK 25.
> - Do not perform bulk import rewrites in the same PR as library/build upgrades or large business-logic refactors.

A short policy with **explicit exceptions** is usually easier to follow than an absolute ban.

## 15. Maintainability When Libraries and Module Graphs Change

Two kinds of changes are worth noting:

### 15.1. A library adds newly exported packages/types

Suppose an earlier version of module `vn.acme.catalog` exported a single package. The new release exports an additional package containing a `Result` type that collides with a type from another module. Source uses:

~~~java
import module vn.acme.catalog;
import module vn.acme.analysis;

class Workflow {
    Result output;
}
~~~

If `Result` previously resolved yet now has a colliding type, upgrading may require adding an explicit import. This is a **compile-time risk**, so CI builds will catch it if all sources are recompiled.

**Mitigation:** prefer `import vn.acme.catalog.api.Result;` in public or long-lived code, and run module integration tests before bumping versions.

### 15.2. A library changes `requires transitive` or qualified exports

When a provider adjusts `requires transitive`, packages indirectly inside module import scope can also change. Source using a type from an indirect dependency may compile thanks to transitive imports, yet cannot assume that remains an immutable contract forever.

**Mitigation:** if your code **directly depends** on an API, call it out in review and pick suitable imports; in a named module, evaluate whether the dependency warrants a direct `requires` instead of relying purely on a transitive chain.

### 15.3. What do code reviews see?

A single `import module java.base;` line is very short, yet **does not itemize each type** used by the file. That is not inherently bad; many languages support grouped imports. Still, in large Java codebases, reviewers need to:

- Identify exact types locally via IDE/Javadoc when names are common.
- Spot out-of-boundary APIs, such as domain code starting to use XML/desktop/JDBC.
- Understand module import as a **syntactic convenience**, not an architectural change or permission escalation.
- Know when to revert to single-type imports to make intent clearer.

More important than import line count is the **cognitive cost of reading and modifying code**.

## 16. Organizing Imports in a Repository

Java does not enforce a single presentation order. Use a consistent formatter/linter so PRs do not churn file headers.

### A sample import grouping

~~~java
package vn.acme.reports;

import java.time.LocalDate;
import java.util.Map;

import module java.sql;

import static java.util.Objects.requireNonNull;
~~~

If the team wants **standard → module imports → static** ordering, document it. If the project formatter orders them differently or does not yet parse Java 25 syntax, do not edit imports manually only to have the formatter revert them. Upgrading IDE/linter/formatter versions appropriately is the necessary step.

**Recommended consistency rules:**

1. Mixing single-type and module imports in one file is acceptable.
2. Do not write a redundant module import merely duplicating types already imported through another mechanism.
3. Do not force every Java 25 file to use module imports; choose by purpose.
4. Do not write two single-type imports sharing the same simple name; use canonical names where needed.
5. On ambiguity, prefer the approach that makes **type intent** clearest in source and CI.
6. Configure the IDE's **import organizer** not to auto-collapse whole files into wildcards if the style guide disallows it.
7. Across multiple repositories, establish shared conventions while allowing exceptions by artifact kind (scripts, demos, libraries, services).

## 17. Safe Import Migration Workflow

Suppose a file has 10 import lines belonging to `java.base`, and the team wants to test switching to `import module java.base;`.

### Step 1 — Identify the motivation

Does it clearly improve readability? Or is it just to “use a new feature”? If source has only three imports and a sensitive API contract, the benefit may be too small.

### Step 2 — Verify the toolchain

~~~bash
java -version
javac -version
~~~

Use **JDK 25** for the lesson; if building with Maven/Gradle, verify matching compiler/toolchain and release target. When `--release` is lower than 25, final module import syntax may not be supported for that target.

### Step 3 — Make a small-scope change

Before:

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
~~~

After:

~~~java
import module java.base;
~~~

Avoid changing class logic, public APIs, or dependency versions in the same step whenever possible.

### Step 4 — Inspect simple names

Search for `List`, `Date`, `Element`, `Label`, and collision-prone names in source. If needed, keep some single-type imports while using module import for other types.

### Step 5 — Compile and run tests

For a standalone file:

~~~bash
javac --release 25 -encoding UTF-8 -d out InventorySummary.java
java --class-path out InventorySummary
~~~

For a build-tool project, run build/tests via the repository's wrapper and target JDK:

~~~bash
./mvnw clean verify
~~~

Or:

~~~bash
./gradlew clean test
~~~

Do **not** run both if the project uses only one build tool. On Windows, use `mvnw.cmd` or `gradlew.bat` depending on the shell.

### Step 6 — Review diff and commit intentionally

An ideal diff changes only import declarations and explicit imports needed to resolve colliding names. If a formatter alters thousands of unrelated lines, adjust the style plugin before merging.

### Step 7 — Verify on version upgrades

When upgrading the JDK or JPMS libraries, **recompile all sources** to detect new ambiguities. An already-compiled JAR will not “change meaning on its own” from import edits in source; imports only affect compilation.

## 18. Maven, Gradle, and JDK 25 Requirements

### Maven

In `pom.xml` with a Maven Compiler Plugin version supporting Java 25:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Run the build using the Maven Wrapper configured with compatible plugin versions and JDK:

~~~bash
./mvnw -version
./mvnw clean verify
~~~

### Gradle

With a Gradle release supporting Java 25:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
    options.encoding = 'UTF-8'
}
~~~

Commands:

~~~bash
./gradlew --version
./gradlew clean test
~~~

**Distinction:** JDK 25 is used to **compile**, whereas `--release 25` sets the Java language/API target. A team that must support older runtimes **should not** convert all imports into `import module` if the older target release does not understand this syntax.

For JPMS projects using custom named modules, Maven/Gradle must still manage **module path, `module-info.java`, and dependencies**. Module import does not replace that role.

## 19. Tests for Collisions and Readability

A style check should be more reliable than counting import lines.

### 19.1. Positive compile test

`Positive.java`:

~~~java
import module java.base;

class Positive {
    public static void main(String[] args) {
        Map<String, Integer> values = Map.of("a", 1);
        System.out.println(values);
    }
}
~~~

Run:

~~~bash
javac --release 25 Positive.java
java Positive
~~~

Output must contain `{a=1}`.

### 19.2. Negative compile test

`Negative.java`:

~~~java
import module java.base;
import module java.desktop;

class Negative {
    List<String> items;
}
~~~

Run:

~~~bash
javac --release 25 Negative.java
~~~

This is an **intentional compile-error test** due to ambiguous `List`. If automated, the script must treat a **non-zero exit code as the expected outcome** for this test file; do not place it in a production source set.

### 19.3. Resolution test

`Resolved.java`:

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

class Resolved {
    List<String> items = List.of("ok");
}
~~~

Run:

~~~bash
javac --release 25 Resolved.java
~~~

It is valid thanks to single-type import `java.util.List`. Add `main` if you need to run it as a program; here the goal is **verifying compile-time type resolution**.

### 19.4. Tests when upgrading libraries

In the pipeline, verify:

- Source compiles with JDK 25 (independent of whatever JDK is installed on a developer's machine).
- Module path or classpath includes all required readable modules.
- Imports do not introduce ambiguity after dependency graph changes.
- Tests confirm logic is unchanged; API behavior/public signatures did not change due to import refactoring.
- Formatters/static analysis support Java 25 syntax.
- No `--enable-preview` is applied to JEP 511 from copying old preview-era configurations.

## 20. Misconceptions to Discard

### Misconception 1: “`import module` loads all classes into RAM”

**False.** Import is **compile-time name lookup**, not runtime class loading/eager-loading. Memory usage and lazy class loading depend on other code and JVM behavior.

### Misconception 2: “`import module` replaces `requires`”

**False.** Named modules still need readability/exports. The compiler errors if importing a module that the module cannot read.

### Misconception 3: “A module import is a package wildcard”

**False.** It exposes public top-level types from **multiple exported packages** of a module plus permitted transitive exports.

### Misconception 4: “`import module` sees internal packages too”

**False.** JPMS exports/accessibility still apply; a `public` class in an unexported package does not become a module's public API.

### Misconception 5: “Importing only `java.base` can never be ambiguous”

**Not guaranteed.** A single module can export multiple packages sharing simple names. Other imports and declarations in the file also affect lookup.

### Misconception 6: “`import module java.se` is always best”

**Not guaranteed.** `java.se` is overly broad for much business code; in the unnamed module you must also ensure the aggregator is resolved. Prefer a specific module or per-type imports by context.

### Misconception 7: “You may never mix module import with single-type imports”

**False.** Mixing is an official way to resolve colliding names and increase clarity. Teams may have stylistic policies, yet it is not a language restriction.

### Misconception 8: “Module import applies automatically to the whole package”

**False.** An import is scoped strictly to the compilation unit containing it. Sibling files in the same package do not inherit module imports from one another.

### Misconception 9: “All module import syntax in Java 25 is still preview”

**False.** JEP 511 is **final** in Java 25. Instructions requiring `--enable-preview` are historical context, not for these Java 25 exercises.

### Misconception 10: “Changing imports means the source needs no tests”

**False.** Even when stylistic, code may stop compiling due to type ambiguity, module readability, or unsupported toolchains; recompiling and testing are mandatory before merging.

## 21. Tiered Practice Exercises

### Exercise A — Comparing three styles

Create a program handling `List`, `Map`, `Stream`, and `LocalDate` in three ways: single-type imports, package wildcard imports, and `import module java.base;`. Compare import line counts, ease of tracing type origins, and diff size when adding a new type.

**Pass when:** all three versions compile on JDK 25 and you explain why `java.util.*` does not include `java.util.stream.Stream`.

### Exercise B — Designing repository conventions

A team has three areas:

- `examples/` containing short programs.
- `domain-api/` containing public records and DTOs.
- `integration/` containing adapters using SQL/XML.

Propose a policy for each area and list two reasonable exceptions.

**Pass when:** the policy neither bans module imports outright nor forces all production code to use module imports.

### Exercise C — Fixing ambiguity

Use `AmbiguousList.java` and confirm the compiler reports an error. Add `import java.util.List;` and recompile. Find additional examples like `java.util.Date`/`java.sql.Date` or `java.awt.Label`/`java.lang.classfile.Label`.

**Pass when:** you explain why one explicit import resolves the colliding name.

### Exercise D — JPMS boundary

Create module `vn.acme.reporting` with `requires java.sql;` and source containing `import module java.sql;`. Compile/run, then remove `requires java.sql;` and observe the compiler.

**Pass when:** you distinguish **readability** from **name importing** and fix the module descriptor instead of abusing `--add-reads`.

### Exercise E — Code review and migration

Pick a file with 10 single-type imports from `java.base`. Draft a trial PR converting to module import with a checklist: readability benefit, ambiguity risk, JDK target, formatter, tests, and release compatibility.

**Pass when:** the PR is narrowly scoped, tests run, and the rationale is not merely “new syntax.”

### Exercise F — Compact source file

Create `QuickNotes.java` with `void main()`, `List`, and `Collectors` without declaring imports. Run on Java 25, then convert it into an explicit class and verify the needed imports.

**Pass when:** you understand that compact source files automatically receive an implicit `java.base` module import in Java 25, while not all ordinary classes have that privilege.

### Completion checklist

- [ ] Understand `import module M;` syntax and compilation-unit scope.
- [ ] Know module import brings only public top-level types from readable exported packages.
- [ ] Distinguish module import, package wildcard, and single-type import.
- [ ] Do not confuse `import module` with `requires` / `exports` in JPMS.
- [ ] Predict and resolve `List`/`Date`/`Element`/`Label` ambiguities.
- [ ] Know when to use `java.base`, `java.sql`, `java.xml`, and when to avoid overly broad `java.se`.
- [ ] Have separate conventions for examples/compact sources versus public APIs and large codebases.
- [ ] Do not put `--enable-preview` into finalized Java 25 JEP 511 lessons.
- [ ] Run compiler and tests with a compatible JDK/toolchain when changing import styles.
- [ ] Can articulate the maintainability benefits and risks of each decision.

## 22. Official References

1. [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): specification and motivation for making module import an official feature in Java 25.
2. [Oracle Java 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): `java.base`, `java.se`, type ambiguity, and compact source file examples.
3. [JLS Java SE 25 §7.5.5 — Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): scope, exports, transitive readability, named/unnamed modules, and ambiguity.
4. [JLS Java SE 25 §7.3 — Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3): ordinary, compact, and modular compilation units.
5. [JLS Java SE 25 §7.7 — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7): `requires`, `requires transitive`, `exports`, `opens`.
6. [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): JEP 511 is a permanent feature in Java 25.
7. [JDK 25 `javac` Tool Guide](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): compiling with `--release 25` and module path.

**Expected outcome:** learners not only know how to write `import module java.base;`, but also know **when to use and when not to use it** to optimize clarity, team conventions, and code resilience across JDK/library upgrades. A good import decision expresses dependency intent, is easy to review, avoids ambiguity, and is proven by compiling and testing on Java 25.
