# Using Module Imports in Unnamed Module Code

## 1. Goal: Leveraging Module Imports Without Converting Your Entire App to JPMS

**Module Import Declarations** allow writing `import module M;` to bring public types from packages exported by module `M` into the name scope of a Java file. Notably: **the file containing this statement does not have to belong to a named module**. A traditional program running on the **classpath** (inside the **unnamed module**) can still use this syntax.

This lesson belongs to the **Import module** chapter of the **`JAVA_VERSION_JAVA23`** module. The module surveys enhancements introduced around Java 23 that remain valuable on modern JDKs—especially syntax, Javadoc Markdown, libraries, and tooling—so this lesson focuses on **current practical usage**, while clearly flagging JDK 23/24 preview requirements that are no longer needed once the feature became standard on newer JDKs.

By the end of this lesson, you will be able to:

1. Distinguish **unnamed module**, **unnamed package**, **ordinary class**, and **compact source file**.
2. Write `import module java.base;` and `import module java.sql;` in code **without `module-info.java`**.
3. Understand that `import module` is strictly an **on-demand import of type names**, not `requires`, does not download dependencies, and does not guarantee unresolved modules are activated.
4. Use `--add-modules java.se` when a root module is not selected by default.
5. Resolve name collisions such as `java.util.List` and `java.awt.List`.
6. Set up compile/run/test workflows for **JDK 23 preview**, **JDK 24 second preview**, and **JDK 25/27 final** without mixing outputs.

> **Status as of November 2026:** **Java 23 — JEP 476 (Preview); Java 24 — JEP 494 (Second Preview); Java 25 — JEP 511 (Final); Java 26/27 — still final.** Java 23 and 24 are non-LTS releases past their regular update cycles: suitable for historical lab reproduction or migration testing, not recommended for new products. For modern production code, use a **supported JDK**, such as Java 25 LTS. **No `--enable-preview` is needed on JDK 25+ solely for a module import declaration.**

## 2. What Is the Unnamed Module Really?

Since Java 9, the Java Platform Module System (JPMS) lets you divide code into **named modules** declared via `module-info.java`. Yet traditional Java code continues running on the **classpath**.

An **unnamed module** is a nameless module created by the JVM for a class loader. Classes loaded by that loader from the classpath that **do not belong to a named module** reside in that loader's unnamed module. Therefore:

- A `Hello.java` file without `module-info.java` compiles and runs like any ordinary application.
- A `src/demo/app/Hello.java` file declaring `package demo.app;` **still belongs to an unnamed module** if built and run on the classpath.
- **Unnamed module** does not mean **unnamed package**. A class can belong to a **named** package while its module is **unnamed**.
- Each class loader can have its own unnamed module. When referring to "the unnamed module", keep in mind multiple unnamed modules can exist at runtime.

### Two Independent Organizational Dimensions

| Concept | Has a Name? | Determined By | Example |
| --- | --- | --- | --- |
| **Unnamed package** | No package name | File omits `package ...;` | `Hello.java` |
| **Named package in unnamed module** | Named package, unnamed module | Has `package demo.app;`, yet class runs on classpath | `demo.app.Hello` |
| **Named module** | Named module | `module-info.java` and packaging/module path | `module com.acme.app { ... }` |
| **Compact source file** | Implicit class per modern spec | Simple/compact source file syntax of the JDK | `void main() { ... }` on JDK 25+ |

**Do not confuse:** "`import module java.base;`" **does not** make the class containing that import part of module `java.base`. It merely enables using **short names** for eligible exported Java types.

### Inspecting the Module at Runtime

```java
// Fragment inside a Java method running on the classpath.
Module current = YourClass.class.getModule();
System.out.println(current.isNamed()); // false
System.out.println(current.getName()); // null

Module platform = String.class.getModule();
System.out.println(platform.getName()); // java.base
```

`YourClass` is a placeholder name, not an existing file. In Section 5, we will run a complete example using `getModule()` similarly to confirm the application class **remains in the unnamed module**.

## 3. Syntax `import module M;`: Importing Type Names, Not Importing a "Module into the Project"

General syntax:

```java
import module java.base;
```

Under Java 25 JLS `7.5.5`, a **single-module-import declaration** provides on-demand importing for **public top-level classes and interfaces** in:

1. Packages **exported by module `M` to the module containing the source**.
2. Packages exported by modules that the current module **reads by virtue of reading `M`**, such as modules `M` **`requires transitive`**.

**It does not arbitrarily import every class in the JDK.** `public`, `exports`, and module graph/readability rules remain enforced. An **unexported** package cannot be accessed simply by writing `import module`.

### Comparing Three Import Styles

```java
// Import one specific type:
import java.util.List;

// Import-on-demand all public top-level types
// from ONE package:
import java.util.*;

// Import-on-demand public top-level types
// from MULTIPLE packages exported by a module:
import module java.base;
```

**These are three independent approaches** shown in one code block; do not place all three together in a real file. `import module java.base;` is handy when using `List`, `Map`, `Stream`, `Collectors`, `Function`, etc., across multiple packages exported by `java.base`.

### Neither `import static` Nor Automatic Dependency Downloading

- `import module java.base;` **does not** automatically import **static methods** in the module. For example, to call `emptyList()` unqualified, you still need `import static java.util.Collections.emptyList;`, or call `Collections.emptyList()`.
- `import module com.acme.lib;` **does not** download a dependency from Maven Central or bundle a JAR for your app. Module `com.acme.lib` must already be **present and observable/resolved** at build and run time.
- `import module java.sql;` **does not** create a database connection, install a JDBC driver, or replace URL, credentials, and connection-pool configuration.
- `import module` **does not** grant access to unexported internal packages. `--add-exports` serves a different purpose, and relying on internal APIs should not be the path for new code.

### Why Does Module Import Still Work in the Unnamed Module?

```text
                  Source on classpath
                           |
                 (unnamed module)
                           |
                  import module M;
                           |
                  Compiler / module graph
                           |
          +----------------+----------------+
          |                                 |
       M exports                         requires
       package p1                        transitive N
          |                                 |
     public types                      N exports p2
          |                                 |
          +---------------+-----------------+
                          |
               Type names usable
               in the compilation unit

       Creates NO module-info.java or named module
```

An unnamed module can **read** named modules in the module graph, provided **the module is properly resolved/observable** and its packages are exported. Thus **`import module M;` and `--add-modules M` solve two distinct problems**: the import declaration handles **type names in source**, while the compiler/launcher option **brings the module into the graph** when needed.

## 4. Compatibility Matrix: Legacy Preview vs Final Usage

| Version | `import module` Status | Compile | Run | Notes |
| --- | --- | --- | --- | --- |
| **JDK 23** | **Preview — JEP 476** | `javac --enable-preview --release 23` | `java --enable-preview` | Use exact JDK 23 compiler and runtime |
| **JDK 24** | **Second Preview — JEP 494** | `javac --enable-preview --release 24` | `java --enable-preview` | Use exact JDK 24 compiler and runtime |
| **JDK 25** | **Final — JEP 511** | `javac --release 25` | `java` | No preview needed for module imports |
| **JDK 26/27** | **Final** | `javac --release 26/27` per target | `java` | Use matching JDK and stable APIs |

**Preview rule:** `--enable-preview` enables only **the preview features of that compiler's own JDK release**. Running `javac 27 --release 23 --enable-preview` **cannot** reproduce JDK 23 preview semantics. If you genuinely need to run a **Java 23 preview** example, use **`javac`/`java` from JDK 23**. When upgrading to JDK 25/27, **recompile from source** under the final specification; never deploy JDK 23 preview `.class` artifacts as modern production programs.

### Verify the Toolchain Instead of Trusting IDE Language Levels

```bash
java -version
javac -version
java -XshowSettings:properties -version

# Linux/macOS:
command -v java
command -v javac
```

**PowerShell:**

```powershell
java -version
javac -version
Get-Command java -All
Get-Command javac -All
```

IDE project language level, `JAVA_HOME`, the Maven/Gradle daemon, and executables on `PATH` **can all differ**. To test multiple JDKs, define custom variables like `JDK23_HOME`, `JDK24_HOME`, `JDK25_HOME`, and `JDK27_HOME` pointing to actual installations; these are **not** default variables created by Java.

**Bash, invoking an exact compiler:**

```bash
"$JDK23_HOME/bin/javac" -version
"$JDK25_HOME/bin/java" -version
```

**PowerShell, invoking an exact compiler:**

```powershell
& "$env:JDK23_HOME\bin\javac.exe" -version
& "$env:JDK25_HOME\bin\java.exe" -version
```

Do not use untrusted JDK 23 archives in production just to run syntax that is already final in Java 25.

## 5. Practice A: Ordinary Class in the Unnamed Module Using `java.base`

Create **`ClasspathModuleImportDemo.java`** in your practice directory. No `package` is needed, and **do not create `module-info.java`**:

```java
import module java.base;

public class ClasspathModuleImportDemo {
    public static void main(String[] args) {
        // List, Map, TreeMap come from java.util;
        // Collectors comes from java.util.stream.
        List<String> words = List.of("pear", "apple", "kiwi");

        Map<Integer, List<String>> byLength = words.stream()
                .collect(Collectors.groupingBy(
                        String::length,
                        TreeMap::new,
                        Collectors.toList()));

        Module appModule = ClasspathModuleImportDemo.class.getModule();
        System.out.println("unnamed=" + !appModule.isNamed());
        System.out.println("moduleName=" + appModule.getName());
        System.out.println("javaBase=" + String.class.getModule().getName());
        System.out.println("lengths=" + byLength);
    }
}
```

### Using the **JDK 23** Compiler/Runtime to Reproduce Preview

**Bash:**

```bash
mkdir -p out/23-basic

"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-basic ClasspathModuleImportDemo.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-basic ClasspathModuleImportDemo
```

**Windows PowerShell:**

```powershell
New-Item -ItemType Directory -Force out/23-basic | Out-Null
& "$env:JDK23_HOME\bin\javac.exe" --enable-preview --release 23 -d out/23-basic ClasspathModuleImportDemo.java
& "$env:JDK23_HOME\bin\java.exe" --enable-preview -cp out/23-basic ClasspathModuleImportDemo
```

**Expected output:**

```text
unnamed=true
moduleName=null
javaBase=java.base
lengths={4=[pear, kiwi], 5=[apple]}
```

These lines represent **expected logical output**, not a transcript executed on the current host. Because `TreeMap::new` is used, length keys appear in ascending order. `ClasspathModuleImportDemo` belongs to the **unnamed module** even though the compiler accepted `import module java.base;`; conversely, `String` belongs to named module `java.base`.

### Running the Same Source on Finalized **JDK 25**

```bash
mkdir -p out/25-basic
"$JDK25_HOME/bin/javac" --release 25 \
    -d out/25-basic ClasspathModuleImportDemo.java
"$JDK25_HOME/bin/java" -cp out/25-basic ClasspathModuleImportDemo
```

**No `--enable-preview` is needed on JDK 25.** On JDK 27, use `--release 27` with JDK 27's `java`/`javac` and a separate **`out/27-basic`** directory. Never share one `out` directory between Java 23 preview bytecode and Java 25 final bytecode.

### Why Didn't This Example Need `--add-modules java.base`?

`java.base` is the **foundational module resolved by default** in every modular or unnamed program. What JDK 23/24 needed extra was the **preview syntax flag**, not resolving `java.base`. You **do not** have to switch your project to the module path or create `module-info.java` just to use this language convenience.

## 6. Practice B: Named Package Still Inside the Unnamed Module

Create **`src/demo/client/SqlModuleImportClasspath.java`**:

```java
package demo.client;

import module java.sql;

public final class SqlModuleImportClasspath {
    public static void main(String[] args) {
        // java.sql directly exports java.sql.*;
        Connection.class.getName();

        // java.sql has requires transitive to java.logging/java.xml;
        // their corresponding exported public types can be imported.
        Logger logger = Logger.getLogger("demo.client");
        String xmlNs = XMLConstants.XML_NS_URI;

        System.out.println("unnamed="
                + !SqlModuleImportClasspath.class.getModule().isNamed());
        System.out.println("sql=" + Connection.class.getModule().getName());
        System.out.println("logging=" + logger.getClass().getModule().getName());
        System.out.println("xml=" + XMLConstants.class.getModule().getName());
        System.out.println("xmlNs=" + xmlNs);
    }
}
```

**Why these short names work:**

- `Connection` comes from package `java.sql` exported by module `java.sql`.
- `Logger` comes from package `java.util.logging` of module `java.logging`; `java.sql` declares **`requires transitive java.logging`**.
- `XMLConstants` comes from package `javax.xml` of `java.xml`; `java.sql` declares **`requires transitive java.xml`**.
- `package demo.client;` sets the class's package name; it **does not change the class's module** while running on the classpath.

**No real JDBC connection is required** to run this example. `Connection.class` merely references the interface, needing no JDBC driver, database URL, username, password, or network access.

### Compiling and Running on JDK 23

```bash
mkdir -p out/23-sql

"$JDK23_HOME/bin/javac" --enable-preview --release 23 \
    -d out/23-sql src/demo/client/SqlModuleImportClasspath.java

"$JDK23_HOME/bin/java" --enable-preview \
    -cp out/23-sql demo.client.SqlModuleImportClasspath
```

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force out/23-sql | Out-Null
& "$env:JDK23_HOME\bin\javac.exe" --enable-preview --release 23 -d out/23-sql src/demo/client/SqlModuleImportClasspath.java
& "$env:JDK23_HOME\bin\java.exe" --enable-preview -cp out/23-sql demo.client.SqlModuleImportClasspath
```

**Expected result:**

```text
unnamed=true
sql=java.sql
logging=java.logging
xml=java.xml
xmlNs=http://www.w3.org/XML/1998/namespace
```

Notably, `demo.client.SqlModuleImportClasspath` **still reports `getModule().getName() == null`**. This proves that a **named package** is not a **named module**, and `import module java.sql` does not change which module the application class belongs to.

### Why Can Module Import Pull In APIs Transitively?

`java.sql` exposes public APIs that interact with packages from other modules, such as logging and XML. When `java.sql`'s module descriptor requires another module with `requires transitive`, code reading `java.sql` also reads those dependencies **under JPMS rules**. Module import declarations leverage that graph to bring eligible type names into scope.

**Do not over-extrapolate:** `import module M;` will **not** import on demand *every package* from dependencies that `M` only requires with plain `requires`. On-demand import follows **readability and exports when reading `M`**; unexported packages and non-transitively read dependencies remain excluded.

## 7. When Is `--add-modules` Actually Needed in the Unnamed Module?

Classpath applications have a set of **default root modules**. On Oracle/OpenJDK JDKs, many system modules with **unqualified exports** are picked as default roots for the unnamed module, such as `java.sql`. However, **not every observable module enters the graph automatically**.

**Classic case: `java.se`**. The aggregator module `java.se` **exports no packages itself**; it primarily declares `requires transitive` edges to the other Java SE modules. Because `java.se` is not in the default root module set for the unnamed module, when writing:

```java
import module java.se;
```

in a **classpath app**, you normally must request resolving the aggregator module:

```bash
--add-modules java.se
```

This is an **option passed to `javac`/`java`**, not a line of Java source.

### Java 25 Example: `JavaSeClasspathDemo.java`

```java
import module java.se;
import java.util.List; // Explicitly pick java.util.List to avoid java.awt.List.

public class JavaSeClasspathDemo {
    public static void main(String[] args) {
        List<String> labels = List.of("a", "b");
        LocalDate date = LocalDate.of(2026, 11, 29);

        System.out.println("unnamed="
                + !JavaSeClasspathDemo.class.getModule().isNamed());
        System.out.println("labels=" + labels);
        System.out.println("date=" + date);
        System.out.println("sql=" + Connection.class.getModule().getName());
    }
}
```

**Why add `import java.util.List;`?** `java.se` spans many standard modules, including `java.desktop` with `java.awt.List`, while `java.base` has `java.util.List`. A **single-type import** explicitly picks `java.util.List` rather than hitting a collision.

**On JDK 25**, compile and run:

```bash
mkdir -p out/25-java-se
"$JDK25_HOME/bin/javac" --release 25 \
    --add-modules java.se \
    -d out/25-java-se JavaSeClasspathDemo.java

"$JDK25_HOME/bin/java" --add-modules java.se \
    -cp out/25-java-se JavaSeClasspathDemo
```

**Expected result:**

```text
unnamed=true
labels=[a, b]
date=2026-11-29
sql=java.sql
```

Here **`--add-modules java.se` is still necessary even though module import became final in Java 25**. The two flags serve independent purposes:

- `--enable-preview`: enables **preview syntax of the compiler/runtime version**; **not** needed for module imports on JDK 25.
- `--add-modules java.se`: adds a **root module**, needed when it is not selected by default and code wants to import APIs transitively through `java.se`.

### Migration Note from JDK 23 to 25 Regarding `java.se`

**Starting in JDK 24**, module `java.se` gained **`requires transitive java.base`** so `import module java.se;` includes public types from `java.base` under module-import rules. **Before JDK 24**, `java.se` lacked a transitive edge to `java.base`; do not copy a snippet relying on JDK 25's import set back to JDK 23 expecting type names to resolve identically. On JDK 23, **add `import module java.base;` or explicit imports** for types needed from `java.base`, along with preview flags.

**Avoid using `import module java.se;` across production files** merely to trim a few import lines. It widens the name space dramatically, invites ambiguity, and obscures dependencies; in large codebases, prefer **targeted module imports** (like `java.sql`) or explicit imports.

## 8. Handling Name Collisions in the Unnamed Module

Module import is a form of **on-demand import**. When two modules export two types sharing the same **simple name**, the Java compiler cannot tell which type you mean from the short name alone.

### Wrong: Import Both `java.base` and `java.desktop`, Then Use `List`

```java
import module java.base;
import module java.desktop;

public class AmbiguousListDemo {
    List<?> data; // Compile error: java.util.List or java.awt.List?
}
```

**This example intentionally fails to compile.** Both `java.util.List` (interface) and `java.awt.List` (GUI class) are public top-level types in exported packages. The ambiguity occurs during **compiler name resolution**, not in the JVM or module loader.

### Right: Use a Single-Type Import to Select the Specific Type

```java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolvedListDemo {
    List<String> words = List.of("red", "green");

    public static void main(String[] args) {
        System.out.println(
                new ResolvedListDemo().words); // [red, green]
    }
}
```

`import java.util.List;` is a **single-type import** and takes precedence over matching on-demand imports. **You do not need to delete the module imports** if the file genuinely uses many other public types from both modules, though if only a few types are needed, **explicit imports are usually clearer**.

### Second Approach: Use the Fully Qualified Name at the Use Site

```java
import module java.base;
import module java.desktop;

public class QualifiedListDemo {
    java.util.List<String> words =
            java.util.List.of("red", "green");
}
```

Package qualification resolves the ambiguity without needing a single-type import. **Do not switch to `java.awt.List` in a headless application just to dodge a collision**: it is a GUI widget, not a drop-in collection replacement for `java.util.List`.

### A Single Module Can Also Supply Two Colliding Types

Per the example in **JLS Java 25**, `import module java.desktop;` alone can create ambiguity on `Element`: `javax.swing.text` defines interface `Element`, while `javax.swing.text.html.parser` defines class `Element`. Thus **module import does not guarantee zero collisions even when importing only one module**.

**Systematic resolution steps:**

1. Read the compiler message and identify all candidates sharing the simple name.
2. Prefer `import foo.bar.Type;` for the primary type.
3. Use package-qualified names when both colliding types are truly needed in one file.
4. Avoid scattering `import module java.se;` across applications with stable explicit imports.
5. Watch **type names in scope** during code reviews; when upgrading the JDK, newly exported types can surface new ambiguities.

## 9. Module Import Differs Completely from Named-Module Dependencies

**The exact same source with `import module java.sql;`** has different dependency wiring depending on whether it lives in an **unnamed module** or a **named module**.

### Unnamed Module / Classpath App

```text
src/demo/client/SqlModuleImportClasspath.java
     |
     +-- package demo.client;
     +-- import module java.sql;
     |
javac [preview flags on JDK 23/24] -d out ...
java  [preview flags on JDK 23/24] -cp out demo.client...
     |
     +-- class belongs to unnamed module
     +-- java.sql resolved from the JDK
```

**Without `module-info.java`**, your code does not declare `requires java.sql` at the module-declaration level. This is the setup targeted by this lesson.

### Named Module / JPMS App

```java
// module-info.java, illustrating a modularized application:
module com.acme.report {
    requires java.sql;
}
```

In a named module, `requires java.sql;` declares the **module dependency**. Inside a source file of that module, `import module java.sql;` only **helps with type names** and **does not replace** module readability. Compile and run commands require appropriate module paths and graphs. **Do not** create `module-info.java` solely to use module imports in a classpath program.

### With Third-Party Libraries

Suppose a team receives a fictional named-module JAR named **`com.acme.catalog`** from a vendor. The source syntax can be:

```java
import module com.acme.catalog;
```

This **does not** download the artifact from Maven. First, the build tool must fetch the JAR and put it on the **module path** (or configure the toolchain appropriately); in a classpath app, if the module **is not among the default roots**, you may need **`--add-modules com.acme.catalog`** at compile and run time.

**Illustrative command—works only with a real JAR in `libs`:**

```bash
javac --module-path libs \
    --add-modules com.acme.catalog \
    -d out/25-client Client.java

java --module-path libs \
    --add-modules com.acme.catalog \
    -cp out/25-client Client
```

**Both `Client.java` and the `com.acme.catalog` JAR are not provided in this lesson**; these commands only show the configuration pattern. A JAR may be an explicit named module or an automatic module whose real name must be verified—never guess a module name from a Maven `groupId`. To fetch artifacts, use Maven/Gradle dependency management with pinned versions; do not treat `import module` as a package manager.

**If the JAR sits only on `-cp`**, its classes belong to the unnamed module and **do not** automatically form a module named `com.acme.catalog`. You cannot write `import module com.acme.catalog;` for a nonexistent module name; use ordinary package imports instead, or move the JAR onto the module path under a planned migration policy.

### Checking Real Module Names and Exports

```bash
java --list-modules
java --describe-module java.sql
java --describe-module java.se

# With a real JAR:
jar --describe-module --file libs/catalog.jar
```

`jar --describe-module` inspects explicit or automatic module descriptors; `libs/catalog.jar` is illustrative only. Do not rely on **unexported** packages in production code just because internal JVM flags can expose them.

## 10. A Project Can Have `package ...;` and Still Belong to the Unnamed Module

A common misconception is that a program must **omit `package`** to belong to the unnamed module. That is false.

```java
package com.example.report;

import module java.base;

public class Report {
    public static void main(String[] args) {
        List<String> titles = List.of("A", "B");
        System.out.println(titles);
        System.out.println(Report.class.getModule().isNamed());
    }
}
```

**When placed on the classpath** without `module-info.java`, this prints:

```text
[A, B]
false
```

To run it, you must supply the **fully qualified main class** `com.example.report.Report`, not `java Report`:

```bash
# Assuming the file is at src/com/example/report/Report.java
javac --release 25 -d out/25-packaged \
    src/com/example/report/Report.java
java -cp out/25-packaged com.example.report.Report
```

These commands use a **JDK 25 compiler/runtime** because module import is final. If using **JDK 23**, replace with `--enable-preview --release 23` at compile time and `java --enable-preview` at run time, into a **separate** output folder.

### Distinguishing from Compact Source Files

In **Java 25**, JEP 512 finalized **Compact Source Files and Instance Main Methods**; files without an explicit class declaration implicitly import public types from `java.base`. However, **that is a separate feature**:

```java
// Compact source file, JDK 25+ (illustrative):
void main() {
    System.out.println(List.of("A", "B"));
}
```

A `Report.java` file containing `public class Report` **does not automatically receive all `java.base` imports merely because it is in the unnamed module**. Inside an **ordinary compilation unit**, you still need `import module java.base;` or explicit package/type imports. **Unnamed module ≠ implicitly declared class ≠ unnamed package**.

## 11. Configuring Maven According to Feature Status

For a Maven project **without `module-info.java`**, you can keep the standard Maven layout:

```text
maven-classpath-app/
├── pom.xml
└── src/
    ├── main/java/com/example/report/Report.java
    └── test/java/com/example/report/ReportTest.java
```

**A classpath Maven build** does not silently turn code into a named module simply because a file uses `import module`. Still, the compiler plugin, Surefire, and toolchain must use a **compatible JDK**.

### Java 23 Preview Study Profile

The configuration below is an **excerpt for `pom.xml`**, not a complete POM:

```xml
<properties>
    <maven.compiler.release>23</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.14.1</version>
            <configuration>
                <release>23</release>
                <enablePreview>true</enablePreview>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.3</version>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

**Condition for this config to work:** Maven Compiler Plugin must actually invoke **JDK 23's `javac`**, and the test JVM must support Java 23 preview. `<release>23</release>` **does not select a JDK 23 compiler on its own**; configure Maven Toolchains or launch Maven with the matching JDK and verify the output.

**If the project already uses JaCoCo or Java agents:** Surefire's `argLine` may already hold values set by other plugins. **Merge** `--enable-preview` with those arguments instead of overwriting them and dropping agents/coverage. Integration tests via Failsafe may need similar settings.

### Production Profile on JDK 25+

Since module imports are **final from JDK 25**, the compiler section simplifies to:

```xml
<configuration>
    <release>25</release>
    <!-- Do not enable preview solely for import module. -->
</configuration>
```

For stable JDK 27 builds, use `<release>27</release>` with a matching JDK 27 compiler. **Remove obsolete preview flags** from the compiler, Surefire, Failsafe, and JVM launchers. **Do not remove `--enable-preview`** if the codebase still uses **another feature** genuinely in preview on that release.

### If the Lesson Uses `java.se`

Add the root module to compiler and test JVM in that **specific** profile:

```xml
<!-- Inside maven-compiler-plugin configuration -->
<compilerArgs>
    <arg>--add-modules</arg>
    <arg>java.se</arg>
</compilerArgs>

<!-- Inside maven-surefire-plugin configuration -->
<argLine>--add-modules java.se</argLine>
```

This **snippet targets `import module java.se;` examples** and should not be applied indiscriminately to every classpath app. When launching a built JAR outside Maven, `java --add-modules java.se ...` is still required if the app relies on it and it is not resolved by default. For examples using only `java.base` or `java.sql` on a standard JDK, `--add-modules java.se` is generally unnecessary.

## 12. Configuring Gradle Java Toolchains for Classpath Projects

With Gradle **Groovy DSL**, select a **JDK 23 toolchain** and enable preview for `src/main/java`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(23)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 23
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

**Pick a Gradle wrapper compatible with JDK 23** and ensure the toolchain is available. The JDK running the Gradle daemon may differ from the target toolchain; do not inspect `JAVA_HOME` alone.

With **Gradle/JDK 25** when source uses only **finalized** module imports:

```groovy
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
}
```

**No `--enable-preview` is needed** in compiler, `Test`, or `JavaExec` solely for `import module`. If the code uses `java.se` in the unnamed module, add `--add-modules java.se` to `options.compilerArgs` and `jvmArgs` respectively:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += ['--add-modules', 'java.se']
}
tasks.withType(Test).configureEach {
    jvmArgs '--add-modules', 'java.se'
}
tasks.withType(JavaExec).configureEach {
    jvmArgs '--add-modules', 'java.se'
}
```

**Cleanest setup:** separate Java 23 preview examples and Java 25 final examples into **two subprojects or profiles**. Do not enable preview flags globally across a multi-project Gradle build just for one historical Java 23 lab. Older JDKs/toolchains may need isolated installation for study or CI migration testing.

## 13. Test Matrix and Pass Criteria

| Job | Source | Compiler/Runtime | Compiler Flags | Runtime Flags |
| --- | --- | --- | --- | --- |
| `java23-unnamed-base` | `ClasspathModuleImportDemo` | **JDK 23** | `--enable-preview --release 23` | `--enable-preview` |
| `java23-named-package` | `SqlModuleImportClasspath` | **JDK 23** | `--enable-preview --release 23` | `--enable-preview` |
| `java24-preview` | Compatible JDK 24 source | **JDK 24** | `--enable-preview --release 24` | `--enable-preview` |
| `java25-final` | `ClasspathModuleImportDemo` | **JDK 25** | `--release 25` | No preview |
| `java25-java-se` | `JavaSeClasspathDemo` | **JDK 25** | `--release 25 --add-modules java.se` | `--add-modules java.se` |
| `java27-final` | `ClasspathModuleImportDemo` | **JDK 27** | `--release 27` | No preview |
| `java27-java-se` | `JavaSeClasspathDemo` | **JDK 27** | `--release 27 --add-modules java.se` | `--add-modules java.se` |

**Technical checks to perform:**

1. Print `java -version`, `javac -version`, JDK vendor/build, and executable path.
2. Separate `out/23-*`, `out/24-*`, `out/25-*`, `out/27-*`; **do not mix class files**.
3. Confirm `isNamed() == false` for the classpath application class, even when it has a `package`.
4. Confirm `String.class.getModule().getName()` is `java.base`, and `Connection` is `java.sql`.
5. Ensure preview flags are enabled only on JDKs where the feature is still in preview.
6. Verify `java.se` is present and resolved when code uses `import module java.se;`.
7. Use **single-type imports** or qualified names to resolve ambiguity.
8. Inspect module descriptors and exports when upgrading JDKs or adding third-party JARs/modules.
9. Run regressions on a **product-supported JDK**, rather than treating non-LTS JDK 23 as a default production environment.

### Checking the Class-File Target When Debugging Version Errors

```bash
"$JDK23_HOME/bin/javap" -verbose \
    -classpath out/23-basic ClasspathModuleImportDemo
```

Java 23 uses **class-file major version 67**; Java 24 is **68**, Java 25 is **69**, and Java 27 is **71**. Preview-dependent classes may carry **minor version 65535**, though **do not infer from `--enable-preview` alone** that every class file must have minor 65535: inspect the actual output with `javap`.

When upgrading the JDK, **recompile** under the finalized specification. `--release 23` on a newer compiler does not restore Java 23 preview support and will error if `--enable-preview` is combined with a target older than the compiler.

## 14. Common Issues When Using Module Imports in the Unnamed Module

| Symptom or Misconception | Likely Cause | Resolution |
| --- | --- | --- |
| "Using `import module` means I must create `module-info.java`." | Confused **import declaration** with **module declaration** | Keep classpath app if appropriate; `import module` works in the unnamed module |
| "Having `package demo.client` makes the class a named module." | Confused **named package** with **named module** | Check `getModule().isNamed()`; classpath code remains in the unnamed module |
| `import module java.base;` fails to compile on JDK 22 | JDK 22 lacks module import declaration syntax | Use JDK 23/24 preview or JDK 25+ final |
| `preview features are disabled` on JDK 23 | Forgot preview flag at compile time | `javac --enable-preview --release 23` |
| `import module` rejected on JDK 24 | JDK 24 was still second preview | `javac --enable-preview --release 24` |
| Passing `--enable-preview` on JDK 25 for `import module` | Leftover flag from Java 23 even though finalized | Drop the flag if no other preview feature is used |
| Compiled with JDK 25, run on JDK 23 | Older JVM cannot read major version 69 | Build for the matching JDK/class-file target or upgrade runtime |
| `java.se` unresolved in classpath app | Not in default root set | Add `--add-modules java.se` at compile and run |
| `import module com.acme.catalog;` reports module not found | Module missing from module path or not observable | Check JAR/module name, `--module-path`, `--add-modules` |
| `package ... is not visible` | Package unexported or module graph forbids access | Use public exported APIs; avoid arbitrary `--add-exports` |
| `List` ambiguous after importing `java.base` and `java.desktop` | Both `java.util.List` and `java.awt.List` present | Add `import java.util.List;` or use package-qualified name |
| `Element` ambiguous even with only `java.desktop` | Two exported packages define `Element` | Choose a single-type import or qualified name |
| `Logger` not found despite importing `java.sql` | Unexpected JDK/module graph or build tool using wrong JDK | Check `java --describe-module java.sql`, compiler JDK, and exports |
| Calling static method unqualified after `import module` | Module imports are not static imports | Use `Type.method()` or `import static ...` |
| `No suitable driver` / JDBC connect fails | `import module java.sql` does not install a JDBC provider | Add a JDBC driver dependency and valid connection settings |
| `Report.java` fails with `java Report` | Class has `package com.example.report` | Run `java -cp out com.example.report.Report` |
| Compact source imports `List` while ordinary class does not | JDK 25 compact sources have implicit `java.base` module import | Distinguish compact sources from ordinary compilation units |
| Maven `<release>23</release>` fails on preview | Maven may be running a non-JDK-23 `javac` | Configure toolchain and verify the actual compiler |
| `java --list-modules` shows JAR/module yet import fails | **Observable** ≠ **resolved/read/exported** | Check roots, module path, and readability |

**Do not infer a feature's status on one JDK from compiler errors on another.** Check `java -version` and `javac -version` first, then inspect the module graph and imports.

## 15. Self-Check Exercises

### Exercise 1 — Module vs Package

Class `demo.client.Report` resides at `src/demo/client/Report.java`, declares `package demo.client;`, is built with `javac -d out`, and runs via `java -cp out demo.client.Report` without `module-info.java`. Does it belong to a named or unnamed module?

**Answer:** **Unnamed module**. The class has a **named package**, yet the module assigned by the class loader for classpath code has no name.

### Exercise 2 — When Does the Syntax Work?

Is `import module java.base;` official in Java 23? Which flags are needed?

**Answer:** Not yet; **JEP 476 was preview**, compiled with a **JDK 23** compiler using `--enable-preview --release 23` and run under the matching runtime preview setup.

### Exercise 3 — Why Doesn't Java 25 Need Preview?

When moving `ClasspathModuleImportDemo.java` to JDK 25, does it still need `--enable-preview`?

**Answer:** **No**, because module imports became **final in JDK 25**. If an app uses **another preview feature**, the preview flag is due to that other feature.

### Exercise 4 — Does Module Import Create Dependencies?

A classpath file contains `import module java.se;`. If `java.se` isn't in the graph yet, must you immediately convert the code to a named module?

**Answer:** **Not required**. You can pass `--add-modules java.se` at compile and run time for a classpath app; adopting a named module is an architectural choice, not a syntax requirement.

### Exercise 5 — Java SQL and Dependent Libraries

Why does `import module java.sql;` let you use `Logger` from `java.logging`?

**Answer:** `java.sql` declares **`requires transitive java.logging`**; the compiler imports on demand public top-level types from exported packages read transitively along the graph. It is not because `java.sql` defines `Logger`.

### Exercise 6 — Ambiguous `List` Package

What error occurs when you write `import module java.base; import module java.desktop;` and use `List`, and how do you fix it?

**Answer:** **Ambiguous simple name**, because both `java.util.List` and `java.awt.List` enter scope. Fix with `import java.util.List;` or write `java.util.List` at the use site.

### Exercise 7 — `requires` and Module Import

In `module com.acme.app { requires java.sql; }`, what does `requires java.sql` do that `import module java.sql;` does not?

**Answer:** `requires` declares **readability/dependency** in a **named module**, whereas `import module` only manages **type names** within a compilation unit. Never try to replace graph declarations with import declarations.

### Exercise 8 — Java 25 Compact Source Files

Why can `void main() { System.out.println(List.of(1, 2)); }` in Java 25 use `List` without writing `import module java.base;`?

**Answer:** That is a **compact source file**, which has an implicit `import module java.base;` under JEP 512. Ordinary classes on the classpath do not receive that broad implicit import.

### Exercise 9 — Newer Compiler and Old Preview

Can you reproduce the JDK 23 preview with `javac 27 --enable-preview --release 23`?

**Answer:** **No**. Preview flags apply only to the **compiler's current release**. To study JEP 476 historically, use **JDK 23**; to build new apps, compile source with **JDK 25/27** per the final spec.

### Exercise 10 — Third-Party Library

A JAR containing a public class sits on the classpath. Is writing `import module some.jar;` valid to import its public types?

**Answer:** **No**. `import module` expects a **recognized module name** that is observable/resolved in the graph; a classpath JAR does not automatically become a named module. Use package imports, or place the dependency on the module path as a named/automatic module with the proper module name and flags.

### Checklist for Real-World Applications

- [ ] Confirm code actually runs on the **classpath/unnamed module**, not confusing it with an unnamed package.
- [ ] Use `import module java.base;` or `java.sql` only when on-demand scope clarifies code.
- [ ] Inspect `getModule().isNamed()` rather than guessing from `package`.
- [ ] JDK 23/24: pass `--enable-preview` on the **matching compiler/release** if using module imports.
- [ ] JDK 25+: do not keep preview flags **solely for already-final module imports**.
- [ ] Verify the imported module is **observable, resolved, readable**, and exports public packages.
- [ ] Pass `--add-modules` only when an unselected root module is needed (especially `java.se`).
- [ ] Do not mistake `import module` for `requires` or a Maven dependency downloader.
- [ ] Have a clear strategy for resolving `List`/`Element` and other type-name collisions.
- [ ] Keep module imports **intentional**; avoid `java.se` across large production files.
- [ ] Separate JDK 23 preview output from JDK 25/27 final output and verify the runtime target.
- [ ] Compile, test, and run on a **supported JDK** per product policy.

## 16. Official Documentation Still Applicable

1. [Oracle Java 23 — Module Import Declarations (Preview)](https://docs.oracle.com/en/java/javase/23/language/module-import-declarations.html): source introducing JEP 476, `import module java.base`, transitive packages, and ambiguity resolution.
2. [Oracle Java 24 — Module Import Declarations (Second Preview)](https://docs.oracle.com/en/java/javase/24/language/module-import-declarations.html): Java 24 still in preview; changes around `java.se` and `java.base`.
3. [Oracle Java 25 — Module Import Declarations (Final)](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): modern usage, importing Java SE modules, and type-import precedence.
4. [Oracle Java 25 — JLS `7.5.5: Single-Module-Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.5.5): formal rules, scope, export/readability, unnamed-module sources, and ambiguity.
5. [OpenJDK — JEP 476 (Preview)](https://openjdk.org/jeps/476), [JEP 494 (Second Preview)](https://openjdk.org/jeps/494), [JEP 511 (Final)](https://openjdk.org/jeps/511): history and feature status across Java 23–25.
6. [Oracle Java 25 — `java.lang.Module`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Module.html): `isNamed`, `getName`, and the per-class-loader unnamed module model.
7. [Oracle Java 25 — `java.lang.module`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): default root modules, module graph, and resolution rules for classpath code.
8. [Oracle Java 25 — `javac` Manual](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--add-modules`, module path, and classpath.
9. [Oracle Java 23 — Preview Features](https://docs.oracle.com/en/java/javase/23/language/preview-language-and-vm-features.html): `--enable-preview` at compile/run time and compiler-release restrictions.
10. [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) and [Java 27 — Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): module imports finalized in Java 25.
11. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): distinguishing implicit `java.base` imports in compact source files from ordinary classes.
12. [Gradle — JVM Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) and [Apache Maven — Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): configuring JDK compiler / `--release` for versioned examples.

**Conclusion:** A file inside the **unnamed module** can freely write `import module M;` to use short names for public APIs exported by module `M`. However, **importing does not create a named module, does not replace dependencies/readability, and does not auto-resolve absent modules**. On JDK 23/24 account for preview mode; **JDK 25+ is official**, so use stable syntax/APIs and configure the module graph explicitly for your actual needs.
