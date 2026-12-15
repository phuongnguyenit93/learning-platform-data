# Purpose and Official Status of Module Import Declarations in Java 25

## 1. Context: Why Did Java Add Module Import?

In traditional Java, when a file needs to use multiple types from multiple packages, developers must declare each type or each package individually:

~~~java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
~~~

In a small program using collections, streams, files, time, or basic APIs, the `import` section is sometimes almost as long as the main logic. Meanwhile, the **Java Platform Module System (JPMS)** already divides the Java SE API into modules such as `java.base`, `java.sql`, and `java.desktop`. Each module explicitly declares the packages it exposes via `exports`.

**Module import declarations** leverage this API boundary to allow importing public types from packages exported by a module with a single declaration:

~~~java
import module java.base;
~~~

The key point: `import module java.base;` **allows source code to reference permitted types by their simple names**; it does not mean every class is loaded into memory, a new library is automatically downloaded, or the program is split into modules.

This lesson belongs to the **Module import** chapter of the `JAVA_VERSION_JAVA25` course module. The direct topic is **“Purpose and Official Status of Module Import Declarations in Java 25”**. The content focuses on syntax that has become a standard feature in Java 25 and remains useful for modern Java development; outdated preview syntax is not used as the default choice.

### After this lesson, learners can

1. Accurately explain the purpose and scope of `import module M;`.
2. Identify the **final/permanent** status of JEP 511 in Java 25, distinguishing it from earlier preview stages.
3. Compare module import with single-type import, wildcard package import, `import static`, and JPMS `requires`.
4. Apply module import on the classpath or in a named module under the condition that the module is **readable**.
5. Detect type-name ambiguities and choose an appropriate resolution.
6. Decide when module import improves code readability and when explicit imports are more appropriate.
7. Write and compile examples on JDK 25 **without using `--enable-preview`**.

## 2. Official Status in Java 25

Module import declarations went through an incubation/preview and finalization process:

| Java Version | JEP | Status of Module Import |
| --- | --- | --- |
| Java 23 | JEP 476 | First preview |
| Java 24 | JEP 494 | Second preview |
| **Java 25** | **JEP 511** | **Final / permanent** |

This is historical development context to understand stability, **not advice to keep using Java 23/24 previews**. Starting from **Java 25**, module import declarations are an official language feature and can be compiled normally without enabling a preview flag just for using this feature.

Example:

~~~bash
# JDK 25: compile using the finalized syntax.
javac --release 25 FruitSummary.java
java FruitSummary
~~~

If source code uses `import module` while the build tool is still configured with `--release 21` or `--release 24`, the syntax will not be accepted at that target source level. Upgrading the **JDK running the compiler** to 25 while still compiling with `--release 21` does not mean you can use Java 25 syntax in a Java 21-compatible artifact.

**Distinguish two questions:**

- “Is JDK 25 a long-term support release?” — speaks to the JDK lifecycle and vendor policy.
- “Is module import a stable feature in JDK 25?” — **yes**, because JEP 511 is finalized. Whether to use it also depends on source compatibility, module readability, and code readability.

An official feature is not automatically mandatory for every codebase; explicit imports are still supported and continue to be valuable.

## 3. Standard Syntax and Exact Effect

The syntax is:

~~~java
import module M;
~~~

Where `M` is a **module name readable** from the module containing the current compilation unit. For example:

~~~java
import module java.base;
import module java.sql;
~~~

According to the Java 25 specification, a module import provides **on-demand access by simple name** to public top-level types belonging to:

1. Packages exported by module `M` to the current module.
2. Packages exported by other modules that the current module reads **by virtue of reading `M`**, such as through `M`'s `requires transitive` dependencies.

Limitations to understand precisely:

- Applies only to **public top-level classes and interfaces** in exported and accessible packages.
- Does not import private/package-private types merely because they reside in the same module.
- Does not bypass `exports` restrictions or JPMS strong encapsulation.
- Does not act like `import static`; static methods/constants do not automatically become usable by simple name just because the module is imported.
- Does not import every package on the module path; scope depends on the module name and declared readability relationships.
- Takes effect in the **compilation unit containing the declaration**, not across the whole project or every class in the package.
- Is not a runtime instruction to load or initialize all classes of a module.

**“On demand” does not mean “load everything.”** The compiler considers matching types when resolving names in source code, while class loading and execution still follow JVM rules.

## 4. First Example: One Line Replacing Many Imports

Create `FruitSummary.java`:

~~~java
import module java.base;

public class FruitSummary {

    public static void main(String[] args) {
        List<String> fruits =
                List.of("apple", "apricot", "banana", "blueberry");

        Map<Character, Long> counts = fruits.stream()
                .collect(Collectors.groupingBy(
                        name -> name.charAt(0),
                        TreeMap::new,
                        Collectors.counting()));

        counts.forEach((initial, count) ->
                System.out.println(initial + ": " + count));
    }
}
~~~

Types used in the example:

| Type | Package | Module |
| --- | --- | --- |
| `List`, `Map`, `TreeMap` | `java.util` | `java.base` |
| `Collectors` | `java.util.stream` | `java.base` |
| `String`, `Long`, `System` | `java.lang` | `java.base` |

In an ordinary Java source file, `java.lang` is already implicitly imported. The added value of module import shows clearly for `java.util` and `java.util.stream`: there is no longer a need to write separately:

~~~java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;
~~~

Compile and run on JDK 25:

~~~bash
javac --release 25 FruitSummary.java
java FruitSummary
~~~

Expected output:

~~~text
a: 2
b: 2
~~~

The example uses no experimental or preview APIs. It also needs no `module-info.java` because the class is on the classpath/unnamed module in this simple scenario and `java.base` is always the foundational module readable by Java code.

### What matters in this example

`import module java.base;` does not change the stream algorithm, collection structure, or execution result. **The main benefit lies in code expressiveness**, reducing boilerplate and making it convenient when writing examples, utilities, or trying out new APIs. Do not infer that module import automatically makes streams faster or reduces memory.

## 5. Comparison with Four Related Import Forms

| Syntax | Effect | What Does It Not Do? |
| --- | --- | --- |
| `import java.util.List;` | Imports a single type by canonical name | Does not import `Map` or types from other packages |
| `import java.util.*;` | Imports accessible types of one package on demand | Does not import `java.util.stream.*` |
| `import module java.base;` | Imports public types on demand in packages exported from a readable module | Does not open internal packages or put every module on the classpath |
| `import static java.util.Collections.emptyList;` | Imports one static member | Does not import other types merely through static import |
| `requires java.sql;` in `module-info.java` | Declares a **readability dependency** of a named module | Does not automatically bring types like `java.sql.Connection` into scope by simple name |

The most common point of confusion is that **`import module` and `requires` solve two different problems**:

- `requires M;` is part of the JPMS module descriptor, determining which modules the current module can read.
- `import module M;` is a declaration **inside a Java source file**, determining which accessible types can be referenced by simple name in that file.

For a **named module**, if a required `requires` is missing, merely adding `import module` does not make the module readable. For the **unnamed module** on the classpath, root module selection and module resolution have their own rules; do not assume every arbitrary module will always be readable merely because it is present on the module path.

### Wildcard package import vs. module import

~~~java
import java.util.*;
~~~

Can reference `List`, but does not automatically import `Collectors` from `java.util.stream`, because a wildcard package import does not cover subpackages.

~~~java
import module java.base;
~~~

Can reference both `List` and `Collectors` because **both packages are exported by `java.base`**; not because Java treats subpackages as children of `java.util` when importing.

## 6. Module Import Is Not a JPMS Module Declaration

These are two different files:

~~~java
// File module-info.java
module com.example.reporting {
    requires java.sql;
}
~~~

~~~java
// File com/example/reporting/ReportRunner.java
package com.example.reporting;

import module java.sql;

public class ReportRunner {
    public static void main(String[] args) throws Exception {
        // Can use the simple name of an accessible type
        // from a package exported by java.sql.
        Class<Connection> connectionType = Connection.class;
        System.out.println(connectionType.getName());
    }
}
~~~

In this example:

- `module-info.java` establishes the dependency on `java.sql`.
- `import module java.sql;` allows the type `java.sql.Connection` to be referenced as `Connection` specifically within `ReportRunner.java`.
- `Class` and `System` belong to `java.lang`, implicitly imported as usual in Java.
- There is no need to create a database connection just to verify that the compiler recognizes the API.
- If `requires java.sql;` is removed from the descriptor, the named module cannot read `java.sql` as required by the example; `import module java.sql;` does not fix the missing dependency on its own.

### How to organize and compile a sample named module

~~~text
src/
└── com.example.reporting/
    ├── module-info.java
    └── com/example/reporting/ReportRunner.java
~~~

One way to compile using JDK 25:

~~~bash
javac --release 25 --module-source-path src \
  -d out -m com.example.reporting

java --module-path out \
  -m com.example.reporting/com.example.reporting.ReportRunner
~~~

This approach uses **module-source-path** with the proper module directory structure, without needing Maven/Gradle to understand the concept. For real projects, use a build tool that supports Java 25 and JPMS rather than manually running compile commands for an entire repository.

## 7. Importing from Transitively Required Modules

An important difference of module import compared to package wildcard import is that it can work with **packages exported by modules read indirectly** by virtue of reading module `M`.

According to the Java 25 documentation, `java.sql` has transitively readable dependencies involving `java.logging` and `java.xml`. A declaration:

~~~java
import module java.sql;
~~~

can allow referencing accessible public top-level types in packages exported by those modules, without adding `import module java.xml;` just to shorten names.

Minimal classpath example on JDK 25:

~~~java
// File SqlModuleImports.java
import module java.sql;

public class SqlModuleImports {
    public static void main(String[] args) {
        // java.sql
        System.out.println(Connection.class.getName());

        // java.util.logging, exported by java.logging
        System.out.println(Logger.class.getName());

        // javax.xml.parsers, exported by java.xml
        System.out.println(DocumentBuilder.class.getName());
    }
}
~~~

Here `Connection`, `Logger`, and `DocumentBuilder` are used to verify type resolution; the program does not connect to a DB or parse XML. The relevant JDK modules must still be in the readable module graph under the corresponding compile/runtime configuration.

**Do not infer transitive relationships merely from a module's name.** To see which modules a module requires, inspect its descriptor:

~~~bash
java --describe-module java.sql
~~~

Look for `requires transitive ...` in the output. The specification determines the imported type set by **actual readability**, not by guessing that “`java.sql` surely imports all Java modules.”

## 8. The `java.se` Scenario and Module Resolution

`java.se` is an aggregator module describing the Java SE API, convenient for examples that need many standard APIs. A declaration:

~~~java
import module java.se;
~~~

can import on demand types belonging to many readable Java SE modules that export the corresponding public packages.

However, when compiling a class **on the classpath/unnamed module**, `java.se` is not necessarily a default root module. Java 25 documentation notes adding:

~~~bash
javac --release 25 --add-modules java.se SeExample.java
~~~

And when running a class depending on the added modules, you can use:

~~~bash
java --add-modules java.se SeExample
~~~

In a modular project with descriptors, declare appropriate `requires` and inspect the module graph; do not treat `import module java.se;` as a way to bypass JPMS dependency declarations.

**Design decision:** in a multi-module application, importing too broad a Java SE set can make type names in a source file hard to track and increase ambiguity risk. For multi-API tutorials, using `java.se` can reduce boilerplate, but you must pay attention to module resolution.

## 9. Access Boundaries: Only Accessible Types Are Available

Suppose a library is defined as:

~~~java
// Library's module-info.java
module com.example.library {
    exports com.example.library.api;
    // Does not export com.example.library.internal
}
~~~

~~~java
// Package com.example.library.api
package com.example.library.api;

public class PublicService {
}
~~~

~~~java
// Package com.example.library.internal
package com.example.library.internal;

public class HiddenService {
}
~~~

Another module that declares:

~~~java
import module com.example.library;
~~~

cannot thereby use `HiddenService` from the unexported package. Even when an internal class is `public` in source code, JPMS still prevents access from other modules.

Additional constraints:

- A **qualifiedly exported** package (`exports p to ...`) is accessible only to the specified modules.
- A package-private type does not become public because of a module import.
- Importing types does not grant access to private members.
- `opens` for reflection is a different concept from `exports`; `import module` does not grant package-opening permissions for reflective access.

Within the same named module, code can reference types of that same module according to normal accessibility rules; do not confuse that mechanism with a promise that importing another module exposes internal packages.

## 10. Resolving Ambiguous Type Names

Because module import imports many packages on demand, two types with the **same simple name** can appear. Examples among still-supported APIs:

- `java.util.List` (collection interface) in `java.base`.
- `java.awt.List` (GUI component) in `java.desktop`.
- `java.lang.classfile.Label` and `java.awt.Label` also share the same simple name.

Example illustrating the error:

~~~java
import module java.base;
import module java.desktop;

public class AmbiguousTypes {
    List<String> values; // Error: java.util.List or java.awt.List?
}
~~~

The compiler cannot choose a type based solely on the simple name `List`. This is why very broad imports are not always better than explicit imports.

### Approach 1 — Prefer an explicit single-type import

~~~java
import module java.base;
import module java.desktop;
import java.util.List;

public class ResolvedTypes {
    List<String> values = List.of("one", "two");
    java.awt.List awtList; // Use fully qualified name when disambiguation is needed.
}
~~~

The single-type import `import java.util.List;` clarifies intent and takes precedence over on-demand imports during name resolution. `java.awt.List` is used here solely as an example of an existing name conflict, **not as advice to build new UI applications with AWT**.

### Approach 2 — Keep the fully qualified name at the use site

~~~java
import module java.base;
import module java.desktop;

public class ExplicitTypes {
    java.util.List<String> items = java.util.List.of("one");
}
~~~

This approach avoids adding a single-type import and fits well when there is only one use site or the code needs to clearly distinguish two APIs.

### Approach 3 — Narrow the module import scope

If the source file does not use desktop APIs, remove `import module java.desktop;` rather than keeping it just for convenience. In large programs, a few explicit imports help reviewers quickly identify which APIs a file depends on.

**Short rule:** an ambiguity error should be resolved by **narrowing import scope**, **explicit imports**, or **fully qualified names**, not by disabling compiler checks or renaming classes in libraries.

## 11. Combining with Compact Source Files in Java 25

Java 25 also finalized **Compact Source Files and Instance Main Methods** (JEP 512). The two features relate usefully:

- An **ordinary class** like `FruitSummary` must declare a module import if it wants to import types in `java.base` beyond the usual implicit imports.
- A **compact source file** automatically has the effect equivalent to importing on demand all public top-level types from packages exported by `java.base`. Therefore, it is not necessary to write `import module java.base;` additionally.

Example `MiniCollections.java`:

~~~java
void main() {
    var items = List.of("Java", "25", "module import");
    IO.println(items.stream().collect(Collectors.joining(" / ")));
}
~~~

Run on JDK 25:

~~~bash
java MiniCollections.java
~~~

Here `List` and `Collectors` work thanks to the implicit module import mechanism of compact source files, and `IO` is the built-in `java.lang.IO` class in Java 25.

Do not assume in reverse that **every ordinary class** gets full `java.base` imports by default. For an ordinary class, `java.lang.*` is still implicitly imported under long-standing Java rules; other packages such as `java.util` are not automatically imported for the file simply because they reside in `java.base`.

Both JEP 511 and JEP 512 became finalized features in Java 25. They form a useful combination for learning, trying APIs, demos, or small utilities; they are not a reason to restructure packages/modules of an enterprise system without a real need.

## 12. Source Level, Compiler, and Packaging

Module import is a **Java source syntax feature**, so it requires a toolchain that understands Java 25. There is no requirement to migrate an application to JPMS named modules just to use it.

### 12.1. Checking the Java compiler

~~~bash
java -version
javac -version
~~~

If using JDK 25 and you want to use module imports:

~~~bash
javac --release 25 FruitSummary.java
java FruitSummary
~~~

If the compiler runs on a JDK older than 25, it may not recognize the syntax or may only support a different preview version. In projects with multiple JDKs, distinguish between the version of the **`javac` process**, the **compiler target/source release**, and the **JRE actually running the artifact**.

### 12.2. In Maven

Example configuring source/target API level for Java 25:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
~~~

Prerequisites: the Maven Compiler Plugin, annotation processors, and related plugins must support JDK 25; the actual Maven/JDK must match. Editing `pom.xml` alone does not automatically upgrade the compiler runtime.

### 12.3. In Gradle

An illustrative Java 25 toolchain configuration:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}
~~~

Use a Gradle version and plugins compatible with Java 25. Verify that the toolchain resolves and that compile/test tasks actually run with the target JDK. In multi-module builds, a library module committed to supporting Java 21 **cannot** arbitrarily use `import module` in source compiled with `--release 21`.

### 12.4. When Java 21 compatibility is required

A library whose API is shared across Java 21 applications should continue compiling with `--release 21` and must not introduce Java 25 syntax into shared source. Java 25 can be used **to run the compiler or runtime in a test environment**, yet `--release 21` still restricts source/language/API to target 21.

You cannot “compile” `import module` down to separate bytecode for JVM 21 to understand if the compiler at `--release 21` does not even accept the syntax. If you want to use Java 25 in a separate internal portion, separate source sets/artifacts and define clear compatibility policies rather than accidentally breaking older consumers.

## 13. When Is Module Import Worth Using?

JEP 511 itself is a stable feature; **concrete benefits determine whether to adopt it**.

| Context | Assessment | Reason |
| --- | --- | --- |
| Java 25 lessons, new API examples | Very suitable | Reduces boilerplate, helps focus on the idea |
| Small utility/CLI running Java 25 | Suitable | One concise declaration for many standard APIs |
| Prototype using many packages of one module | Suitable | Easy to test features without editing many imports |
| Short test/demo in a Java 25 repo | Depends on style guide | Quick to write, though reviewers still need to know type origins |
| Large business-logic source file | Consider carefully | Explicit imports may communicate dependencies better |
| Named module with tightly controlled JPMS dependencies | Consider carefully | `requires` remains mandatory; broad imports do not replace boundaries |
| Library that must compile for Java 21 | Not suitable | Java 25 source fails `--release 21` |
| File using many types with colliding names | Usually prefer explicit imports | Avoids ambiguity and reduces readability issues |
| Module exporting very many packages | Consider carefully | One import line can obscure where types originate |

**Do not automatically replace every `import java.util.List;` with `import module java.base;`.** Doing so can create large Git diffs without improving maintainability. In a multi-contributor codebase, the goal is improving readability and engineering quality, not maximizing deleted import lines.

### A pragmatic team convention

- Allow module imports in tutorials, demos, experimental code, and small utilities.
- In large business modules, prefer explicit imports if they help reviewers recognize dependencies.
- When hitting ambiguity, prefer an explicit single-type import or a fully qualified type rather than broadening imports further.
- Do not use module import to hide or bypass `module-info.java`.
- Do not mix Java 25 source-level syntax into artifacts committed to Java 21 source compatibility.
- When upgrading JDK/IDE/plugins, run compile/tests to confirm that formatters, source analyzers, and compilers properly support the syntax.

## 14. Common Misconceptions and Errors

### “`import module java.base;` imports every library in the JDK”

No. `java.base` is only the base module. APIs such as JDBC or desktop belong to other modules. To use other types by simple name, you need the appropriate module import **and** that module must be read.

### “The right syntax is `import module java.base.*;`”

No. The standard syntax is:

~~~java
import module java.base;
~~~

Do not append `.*` after the module name. `import module` is not a new asterisk-based version of package wildcards.

### “Because JDK 25 is an LTS release, the feature is still in preview”

No. JEP 511 is finalized in Java 25; `--enable-preview` is not needed. Some **other features** in JDK 25 may still be preview/incubator, but you should not generalize that to module import declarations.

### “Module import also adds `requires` automatically”

No. For a named module, `module-info.java` must declare dependencies for JPMS readability. The compiler will not automatically add a dependency because a source file writes `import module M;`.

### “Module import lets you access internal packages”

No. `exports`, qualified exports, access modifiers, and encapsulation rules still apply. It is not equivalent to `opens`, `--add-opens`, or `--add-exports`.

### “More module imports always make source code easier to read”

Not necessarily. If two APIs share type names like `List` or `Label`, the compiler may report an ambiguity. Specific imports can be easier to read and require fewer conflict resolutions.

### “Module imports automatically import static methods”

No. To call `emptyList()` without a prefix, you still need the corresponding static import:

~~~java
import module java.base;
import static java.util.Collections.emptyList;

public class StaticImportExample {
    public static void main(String[] args) {
        List<String> names = emptyList();
        System.out.println(names);
    }
}
~~~

Without `import static`, you can still call `Collections.emptyList()` because the `Collections` type is accessible via `java.base`.

### “Just importing module `java.se` requires no configuration”

No. The `java.se` module may not be in the default root modules of the unnamed module. In classpath examples, Java 25 documentation instructs adding `--add-modules java.se` when compiling. In a named module, you must check `requires`/readability in the descriptor.

### “Module import speeds up startup or shrinks bytecode”

There is no such guarantee. This is primarily a **source-level name resolution** feature. When evaluating startup, throughput, GC, AOT cache, or JFR, measure the actual JVM mechanisms involved. Do not claim performance gains merely from changing imports without benchmark evidence.

### “Every class implicitly imports `java.base`”

No. **Compact source files** have implicit `java.base` module import behavior in Java 25; ordinary classes do not automatically import all packages of `java.base`. Distinguish the two source forms.

## 15. Guided Hands-On Practice

### Part A — Confirm the finalized feature

1. Using JDK 25, run `java -version` and `javac -version`.
2. Create `FruitSummary.java` as in Section 4.
3. Compile with `javac --release 25 FruitSummary.java`, run it, and record the output.
4. Try compiling with `--release 21` in a test environment. Expect the compiler to reject the module import syntax.
5. Explain why **`--enable-preview` is not needed** when using JEP 511 in Java 25.
6. Inspect `java --describe-module java.base` to see exported packages.

### Part B — Understand module exports and transitive readability

1. Compile the `SqlModuleImports.java` example from Section 7.
2. Inspect `java --describe-module java.sql` and identify its transitive dependencies.
3. In a named module, remove `requires java.sql;` and try compiling; record the error and restore `requires`.
4. Explain why `import module java.sql;` does not automatically add a dependency.
5. If using `java.se` on the classpath, check the difference with and without `--add-modules java.se`.

### Part C — Resolve ambiguity

1. Compile `AmbiguousTypes.java` from Section 10 and record which type name the compiler reports as ambiguous.
2. Add `import java.util.List;` and recompile.
3. Use the fully qualified name `java.awt.List` for a separate field without launching a GUI.
4. Remove `import module java.desktop;` and note how much simpler the source becomes when desktop APIs are unneeded.
5. Describe the import review rule you want to apply for your team.

### Part D — Combine with compact source

1. Create `MiniCollections.java` as in Section 11 and run it with `java MiniCollections.java`.
2. Explain why `List` and `Collectors` do not require declaring `import module java.base;` in a compact source file.
3. Convert the example into an ordinary class with a static `main` and try compiling without module import.
4. Add `import module java.base;` back and compare.

### Self-assessment questions

1. In which Java version and under which JEP were module import declarations finalized?
2. Why should you not pass `--enable-preview` just to use `import module` on Java 25?
3. Does `import java.util.*;` import `java.util.stream.Collectors`? Why?
4. Does a module import load all classes into the JVM at program startup?
5. How do `import module java.sql;` and `requires java.sql;` differ?
6. How does `requires transitive` affect the set of packages brought into scope by module import?
7. Why can `import module java.base;` together with `import module java.desktop;` make `List` ambiguous?
8. Why does `import module` not allow access to unexported internal packages?
9. When is `import static` still necessary?
10. Why might a named module be unable to use `import module M;` even though `M` is on the module path?
11. For a library still supporting Java 21, why should Java 25 syntax not be placed in shared source?
12. When is an explicit import list still easier to maintain than a module import?

## 16. Checklist for Adopting Module Import in a Project

- [ ] Compiler/toolchain supports Java 25 and uses the right `--release`/source level.
- [ ] The feature is understood as **JEP 511 final**, not confused with the Java 23/24 previews.
- [ ] Module `M` exists, is resolved, and is readable in the compilation unit using `import module M;`.
- [ ] For named modules, `module-info.java` has the appropriate `requires`.
- [ ] No reliance on internal packages, `opens`, or restricted access modifiers.
- [ ] Checked for simple-name collisions after adding module imports.
- [ ] When ambiguities arise, chose explicit import, fully qualified type, or narrowed scope.
- [ ] Not expecting module import to replace `import static`.
- [ ] Not confusing ordinary classes with compact source files that have implicit `java.base` module import.
- [ ] Source compatibility with consumers still on older JDKs has been verified.
- [ ] Maven/Gradle/IDE/linter/annotation processors can parse Java 25 source.
- [ ] Evaluated code readability; did not refactor the whole repo merely for new syntax.
- [ ] Compilation and tests pass with no unexpected runtime behavior changes.

**Completion criteria:** learners understand `import module M;` as an **official syntax starting in Java 25**, enabling the use of simple names for public top-level types from packages exported by a readable module, including relevant exports through transitive readability where applicable. Learners must distinguish **name imports** from **JPMS dependencies**, resolve ambiguities, and choose module imports when they genuinely make source code easier to write and read.

## 17. Official Documentation and Ongoing Applicability

- [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): the JEP introducing the feature into Java 25 with final status.
- [Oracle Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): guide on syntax, scope, ambiguity, and `java.sql` / `java.se` examples.
- [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms that module import declarations became a permanent feature in Java 25.
- [Oracle Java SE 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): relationship with implicit import of `java.base`.
- [Java SE 25 — java.lang.module API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html): foundation of module resolution/readability.
- [Java SE 25 — javac](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--module-source-path`, `--add-modules`, and named module compilation.

**Knowledge freshness note:** for code targeting Java 25, JEP 511 is **final**; do not cite Java 23/24 preview guides to claim `--enable-preview` is still required. When moving code to newer JDKs or updating IDEs/build tools, check documentation for the **actual target JDK**, but do not treat module import as a legacy feature or something to avoid merely because it was introduced through preview stages.
