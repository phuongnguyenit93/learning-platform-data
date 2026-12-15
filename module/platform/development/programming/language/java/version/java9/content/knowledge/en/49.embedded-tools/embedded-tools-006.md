# `ModuleTree` and `module-info.java` Directives in the Java AST

## 1. Why Do Java Analysis Tools Need `ModuleTree`?

Since Java 9, the Java Platform Module System (JPMS) places module declarations in `module-info.java`. A source code analyzer, architectural rule checker, IDE, or compiler plugin may need to inspect **what the module is named, which modules it depends on, which packages it exports, which packages it opens, and which services it registers** without resorting to fragile regular expressions.

The JDK Java Compiler Tree API in the `jdk.compiler` module provides the `com.sun.source.tree.ModuleTree` interface to represent the **abstract syntax tree (AST)** of a module declaration. This API was introduced in Java 9 and remains publicly supported in modern JDKs (Java 17+, Java 21, Java 25).

Example source file:

~~~java
module com.example.billing {
    requires java.sql;
    requires transitive java.logging;
    exports com.example.billing.api;
    opens com.example.billing.internal to com.example.json;
    uses com.example.billing.spi.PaymentGateway;
    provides com.example.billing.spi.PaymentGateway
            with com.example.billing.impl.CardGateway;
}
~~~

The corresponding syntax tree has a `CompilationUnitTree` containing a `ModuleTree`; inside `ModuleTree.getDirectives()` are child nodes: `RequiresTree`, `ExportsTree`, `OpensTree`, `UsesTree`, and `ProvidesTree`.

~~~text
CompilationUnitTree  (represents the module-info.java file)
    └── getModule() -> ModuleTree
          ├── getModuleType(): STRONG or OPEN
          ├── getName(): ExpressionTree (com.example.billing)
          ├── getAnnotations(): List<AnnotationTree>
          └── getDirectives(): List<DirectiveTree>
                 ├── RequiresTree
                 ├── RequiresTree
                 ├── ExportsTree
                 ├── OpensTree
                 ├── UsesTree
                 └── ProvidesTree
~~~

**Distinction in essence:** the AST reflects the **written source code**; it is not the table of modules actually resolved at runtime. `ModuleTree` is used to parse `module-info.java`; `java.lang.module.ModuleDescriptor` is used when reading descriptors/modules from packaged artifacts; `javax.lang.model.element.ModuleElement` provides a program-element representation once the compiler has performed semantic analysis. These three layers answer different questions.

## 2. Current Interfaces and Their Relationships

The core types live in `com.sun.source.tree`. Every node implements `Tree`, exposing `getKind()` and `accept(TreeVisitor, ...)`.

| Interface | AST Content | Key API |
| --- | --- | --- |
| `CompilationUnitTree` | A Java compilation unit, including a module declaration if present | `getModule()`, `getSourceFile()`, `getLineMap()` |
| `ModuleTree` | Declaration `module ... { ... }` or `open module ... { ... }` | `getName()`, `getModuleType()`, `getAnnotations()`, `getDirectives()` |
| `DirectiveTree` | Common supertype of directives inside a module | `getKind()`, `accept(...)` |
| `RequiresTree` | Module dependency | `getModuleName()`, `isStatic()`, `isTransitive()` |
| `ExportsTree` | Package exported at module boundary | `getPackageName()`, `getModuleNames()` |
| `OpensTree` | Package opened for runtime access, especially reflective access | `getPackageName()`, `getModuleNames()` |
| `UsesTree` | Service consumed by the module | `getServiceName()` |
| `ProvidesTree` | Service provider implementations | `getServiceName()`, `getImplementationNames()` |

Two distinct enums are easily confused:

- `moduleTree.getKind()` returns `Tree.Kind.MODULE`: **this indicates the node's syntactic tree kind**.
- `moduleTree.getModuleType()` returns `ModuleTree.ModuleKind.STRONG` for a normal `module` declaration, or `ModuleTree.ModuleKind.OPEN` for `open module`: **this indicates whether the module is open**.
- `directive.getKind()` is one of `Tree.Kind.REQUIRES`, `EXPORTS`, `OPENS`, `USES`, or `PROVIDES`. It **does not** return `ModuleTree.ModuleKind`.

`ModuleTree.getAnnotations()` returns annotations declared on the module, such as annotations with `@Target(ElementType.MODULE)`; the list is empty if none are present. `getName()` and the module/package/service names are `ExpressionTree`s, not resolved module objects.

**Version note:** the JDK warns that `Tree` interfaces may evolve as the Java language evolves. Use the `com.sun.source.*` interfaces exported by `jdk.compiler` and compile/test on your target JDK; avoid casting to internal `com.sun.tools.javac.*` implementation classes or relying on their internal details.

## 3. Reading Each Directive Type Correctly

### 3.1. `requires`: Reading the Module and Two Modifiers

Example:

~~~java
module com.example.feature {
    requires java.sql;
    requires transitive java.logging;
    requires static java.xml;
}
~~~

For each `RequiresTree` node:

| Syntax | `getModuleName()` | `isStatic()` | `isTransitive()` |
| --- | --- | --- | --- |
| `requires java.sql;` | `java.sql` | `false` | `false` |
| `requires transitive java.logging;` | `java.logging` | `false` | `true` |
| `requires static java.xml;` | `java.xml` | `true` | `false` |

- `requires` establishes a dependency so one module can read another module.
- `requires transitive` allows modules that read the current module to also read the required module under transitive readability rules.
- `requires static` marks a dependency required at compile time but optional at runtime; it **does not** refer to Java's `static` class/member keyword nor forbid runtime linkage to that module.
- Syntactically, both modifiers may appear together on one directive; the two boolean flags in the AST let tools distinguish them.

AST nodes store only what the author wrote. A named module's implicit dependency on `java.base` **is not synthesized** into `getDirectives()` when the source file does not explicitly write `requires java.base`. If you need the fully resolved module graph, use the semantic model or descriptor/runtime APIs rather than inferring it from syntax nodes.

### 3.2. `exports`: Public Packages, Not Deep Reflection

~~~java
module com.example.catalog {
    exports com.example.catalog.api;
    exports com.example.catalog.internal.spi to com.example.consumer;
}
~~~

`ExportsTree.getPackageName()` retrieves the package name; `getModuleNames()` retrieves the list of **permitted target modules**.

- For `exports p;`, `getModuleNames() == null` because the package is exported unconditionally to every module that can read this module.
- For `exports p to a, b;`, the list contains the names `a` and `b`.
- **Do not misinterpret `null` as “no module is allowed”**: here `null` means unrestricted by a target module list.
- `exports` governs compile-time and runtime access to public types/members under module rules; it does not substitute for `opens` when a library needs deep reflection.

### 3.3. `opens`: Opening Packages at Runtime

~~~java
module com.example.catalog {
    opens com.example.catalog.dto;
    opens com.example.catalog.model to com.example.serializer;
}
~~~

`OpensTree.getPackageName()` is the opened package; `getModuleNames()` is:

- `null` when `opens p;` opens the package to all modules;
- a list of target module names when `opens p to m1, m2;`.

A package is `opens`-ed to allow reflective access at runtime under JPMS, which **does not mean that package is `exports`-ed for ordinary compile-time client code**. Nor does exporting a package implicitly grant deep reflection.

As a design practice, prefer opening only the specific packages needed by specific frameworks/modules rather than opening everything for convenience.

### 3.4. `uses` and `provides`: Service Declarations

~~~java
module com.example.payment {
    uses com.example.payment.spi.PaymentGateway;
    provides com.example.payment.spi.PaymentGateway
            with com.example.payment.impl.CardGateway,
                 com.example.payment.impl.BankGateway;
}
~~~

- `UsesTree.getServiceName()` is the service type name used by the module.
- `ProvidesTree.getServiceName()` is the service interface/abstract type name.
- `ProvidesTree.getImplementationNames()` is a **list** of declared implementations, not just a single name.
- These nodes describe **declarations** for Java service loading; they do not instantiate services, invoke `ServiceLoader.load`, or prove that provider classes validly implement the service. Those checks require semantic analysis or runtime execution.

The two directives are independent: a module may only consume a service, only provide one, or do both depending on its design.

### 3.5. `open module` vs. `opens package`

~~~java
open module com.example.plugins {
    requires java.logging;
    exports com.example.plugins.api;
}
~~~

Here `ModuleTree.getModuleType() == ModuleTree.ModuleKind.OPEN`. An `open module` opens **all packages** for deep reflection at runtime; however, packages are not automatically exported for source-level access. Do not write `opens ...` inside an `open module` because JPMS syntax/rules disallow it.

Conversely:

~~~java
module com.example.plugins {
    opens com.example.plugins.config to com.example.serializer;
}
~~~

is a `STRONG` module that opens only the specified package to the target module. AST analysis must inspect **both** `getModuleType()` and `getDirectives()`; you cannot check only for `OpensTree` to determine whether a package is open.

## 4. A Complete Program Reading `module-info.java` via the Compiler AST

### 4.1. Source File to Analyze

Create a test directory and save `module-info.java` as follows:

~~~java
module demo.viewer {
    requires java.logging;
    requires transitive java.sql;
    requires static java.xml;
    exports demo.api;
    exports demo.spi to demo.consumer;
    opens demo.internal to demo.reflection;
    uses demo.spi.Codec;
    provides demo.spi.Codec with demo.impl.SimpleCodec;
}
~~~

This is a **syntax-illustration fixture** without packages `demo.api`, `demo.spi`, interface `Codec`, or modules `demo.consumer` and `demo.reflection`. The program below **only parses**, so it can still read the AST. **Do not treat this fixture as a compiled or runnable modular application**: if semantic analysis or code generation were invoked, the compiler would require valid modules, packages, and classes.

### 4.2. The `ModuleTreeDemo.java` Program

Save **`ModuleTreeDemo.java`** in the same directory:

~~~java
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.DirectiveTree;
import com.sun.source.tree.ExportsTree;
import com.sun.source.tree.ExpressionTree;
import com.sun.source.tree.ModuleTree;
import com.sun.source.tree.OpensTree;
import com.sun.source.tree.ProvidesTree;
import com.sun.source.tree.RequiresTree;
import com.sun.source.tree.UsesTree;
import com.sun.source.util.JavacTask;

import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class ModuleTreeDemo {
    private static String targets(List<? extends ExpressionTree> names) {
        return names == null
                ? "ALL"
                : names.stream().map(Object::toString)
                        .collect(Collectors.joining(", "));
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass module-info.java path");
        }
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Run with a JDK");
        }

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        try (StandardJavaFileManager files = compiler.getStandardFileManager(
                diagnostics, Locale.ROOT, StandardCharsets.UTF_8)) {
            Iterable<? extends JavaFileObject> sources =
                    files.getJavaFileObjects(Path.of(args[0]).toFile());
            JavacTask task = (JavacTask) compiler.getTask(
                    null, files, diagnostics, List.of("-proc:none"), null, sources);

            for (CompilationUnitTree unit : task.parse()) {
                ModuleTree module = unit.getModule();
                if (module == null) {
                    throw new IllegalArgumentException("No module declaration");
                }
                System.out.println("Module: " + module.getName()
                        + " (" + module.getModuleType() + ")");

                for (DirectiveTree directive : module.getDirectives()) {
                    switch (directive.getKind()) {
                        case REQUIRES -> {
                            RequiresTree d = (RequiresTree) directive;
                            System.out.println("REQUIRES " + d.getModuleName()
                                    + ": static=" + d.isStatic()
                                    + ", transitive=" + d.isTransitive());
                        }
                        case EXPORTS -> {
                            ExportsTree d = (ExportsTree) directive;
                            System.out.println("EXPORTS " + d.getPackageName()
                                    + " -> " + targets(d.getModuleNames()));
                        }
                        case OPENS -> {
                            OpensTree d = (OpensTree) directive;
                            System.out.println("OPENS " + d.getPackageName()
                                    + " -> " + targets(d.getModuleNames()));
                        }
                        case USES -> {
                            UsesTree d = (UsesTree) directive;
                            System.out.println("USES " + d.getServiceName());
                        }
                        case PROVIDES -> {
                            ProvidesTree d = (ProvidesTree) directive;
                            System.out.println("PROVIDES " + d.getServiceName()
                                    + " -> " + targets(d.getImplementationNames()));
                        }
                        default -> throw new IllegalStateException(
                                "Unknown directive: " + directive.getKind());
                    }
                }
            }

            for (Diagnostic<? extends JavaFileObject> d
                    : diagnostics.getDiagnostics()) {
                if (d.getKind() == Diagnostic.Kind.ERROR) {
                    throw new IllegalArgumentException(
                            "Syntax error: " + d.getMessage(Locale.ROOT));
                }
            }
        }
    }
}
~~~

Why this implementation is structured this way:

1. `ToolProvider.getSystemJavaCompiler()` retrieves the Java compiler included in the JDK. In a stripped runtime image without `jdk.compiler`, this can be `null`, so the tool reports the missing compiler clearly.
2. `StandardJavaFileManager` opens the file with `UTF-8` encoding and closes resources using `try-with-resources`.
3. `compiler.getTask(...)` creates a compilation task. With the standard JDK compiler, the task is a `JavacTask`, allowing `parse()` to produce an AST without generating `.class` files for the fixture.
4. `-proc:none` disables annotation processing in the compiler task; the example calls only `parse()`. This avoids accidentally triggering analyze/generate phases when the goal is purely syntax inspection.
5. `CompilationUnitTree.getModule()` is checked before iterating directives. This method returns `null` for ordinary sources lacking a module declaration; an implementation that does not support the API may throw `UnsupportedOperationException` per the interface contract. The example targets `javac` on current JDKs.
6. `switch (directive.getKind())` casts safely to the corresponding subtype without relying on internal `javac` classes.
7. For `exports`/`opens`, `targets(null)` prints `ALL` because unqualified directives have no target list; when `to` is present, it prints the module names.
8. The program inspects diagnostics and rejects inputs with syntax errors; returning a syntax tree from `parse()` **does not by itself prove the input is syntactically or semantically valid**.

### 4.3. Compiling and Running

From the directory containing both source files, using JDK 17+:

~~~bash
javac -encoding UTF-8 ModuleTreeDemo.java
java ModuleTreeDemo module-info.java
~~~

No third-party dependencies or `--add-exports` flags are needed. The `jdk.compiler` module exports the `com.sun.source.tree` and `com.sun.source.util` packages required by this API. On the classpath with a full JDK, the program can invoke them directly as shown.

**Exact stdout** on JDK 24 for the fixture above:

~~~text
Module: demo.viewer (STRONG)
REQUIRES java.logging: static=false, transitive=false
REQUIRES java.sql: static=false, transitive=true
REQUIRES java.xml: static=true, transitive=false
EXPORTS demo.api -> ALL
EXPORTS demo.spi -> demo.consumer
OPENS demo.internal -> demo.reflection
USES demo.spi.Codec
PROVIDES demo.spi.Codec -> demo.impl.SimpleCodec
~~~

The output does not include `requires java.base` because it is an implicit dependency, not a directive written in the fixture. Nor does the parser verify the existence of `demo.consumer`, `demo.spi.Codec`, or provider validity: that belongs to semantic analysis.

If packaging the **analysis tool** `ModuleTreeDemo` as its own named module, an appropriate module descriptor would be:

~~~java
module demo.inspector {
    requires java.compiler;
    requires jdk.compiler;
}
~~~

`java.compiler` provides `javax.tools`; `jdk.compiler` provides the Tree API and `JavacTask`. This is the **tool's** descriptor, not the fixture descriptor that the tool reads. Both must be placed in proper source/module path locations when building a real modular project.

## 5. Using a Visitor Instead of a Manual `switch`

When a tool only needs to record dependencies, you can use `TreePathScanner` (or `TreeScanner`) to traverse the tree:

~~~java
// Illustrative snippet placed after parse(), given variable `unit` of type CompilationUnitTree.
new com.sun.source.util.TreePathScanner<Void, Void>() {
    @Override
    public Void visitRequires(RequiresTree directive, Void unused) {
        System.out.println("Dependency: " + directive.getModuleName());
        return super.visitRequires(directive, unused);
    }

    @Override
    public Void visitProvides(ProvidesTree directive, Void unused) {
        System.out.println("Service: " + directive.getServiceName());
        return super.visitProvides(directive, unused);
    }
}.scan(unit, null);
~~~

This is a **code snippet inside a parsing program**, using the same `RequiresTree` and `ProvidesTree` imports as Section 4; it does not run standalone. The visitor framework walks the syntax tree from the compilation unit. You can also override `visitModule`, `visitExports`, `visitOpens`, or `visitUses` to collect the exact directives of interest.

When parent context or node path information is needed, `TreePathScanner` provides `TreePath` (the path from root to current node). If you only need tree aggregation without the path, `TreeScanner` is usually sufficient. For straightforward rules, iterating `module.getDirectives()` directly is easier to read and more explicit.

**Do not assume `Tree.toString()` preserves original source text with comments and whitespace.** `ExpressionTree.toString()` is handy for illustrating or logging names, but the AST is not a full-fidelity text-preserving format. Use `SourcePositions` when you need to map nodes to spans in the original file.

## 6. Getting Line/Column Positions for `module-info.java` Linter Suggestions

In a linter, a message like “this package is opened too broadly” is far more useful when it points to the exact directive. `Trees.instance(task).getSourcePositions()` combined with `CompilationUnitTree.getLineMap()` yields exact source positions.

~~~java
// Illustrative snippet in scope with:
// JavacTask task, CompilationUnitTree unit, DirectiveTree directive.
com.sun.source.util.SourcePositions positions =
        com.sun.source.util.Trees.instance(task).getSourcePositions();
long offset = positions.getStartPosition(unit, directive);
if (offset != javax.tools.Diagnostic.NOPOS && unit.getLineMap() != null) {
    long line = unit.getLineMap().getLineNumber(offset);
    long column = unit.getLineMap().getColumnNumber(offset);
    System.out.println("Line " + line + ", column " + column);
}
~~~

Some nodes may have no defined position, so always check against `Diagnostic.NOPOS`. For source-editing tools, also use `getEndPosition(...)` and preserve encoding, line endings, and whitespace; never mutate source text by modifying AST objects directly.

You can use `DiagnosticCollector<JavaFileObject>` to report parse or compiler errors; each diagnostic provides `Kind`, position, source, code, and message. When analyzing external source files, use diagnostics to reject automated suggestions if syntax errors exist rather than guessing from parser error recovery.

## 7. From Syntax to Semantics: Where Is the Boundary?

Suppose a source file declares:

~~~java
module demo.missing {
    requires something.not.installed;
    exports demo.missing.api;
    provides demo.missing.spi.Plugin with demo.missing.impl.PluginA;
}
~~~

`JavacTask.parse()` can construct a `ModuleTree` representing all directives because the **syntax** is valid. However, `requires something.not.installed` may reference a module absent from the module path, `demo.missing.api` may not exist, or the provider may fail to satisfy the contract. To confirm the module is valid, you must run `analyze()` with proper sources, dependencies, and compiler options, and check diagnostics, or actually compile the module.

Decision table:

| Tool Question | Appropriate Data Source |
| --- | --- |
| “Which directives **are written** in `module-info.java`?” | `JavacTask.parse()` → `CompilationUnitTree.getModule()` → `ModuleTree.getDirectives()` |
| “Which line declares `opens p;`?” | AST `SourcePositions` and `LineMap` |
| “Does the provider class validly implement the service interface?” | Compiler `analyze()`/type model; inspect diagnostics with full dependencies |
| “Which modules are resolved, and how many layers exist?” | `ModuleLayer`, `java.lang.Module`, and `java.lang.module.ModuleDescriptor` |
| “What does the descriptor inside a built JAR/runtime module say?” | `ModuleDescriptor` or tools such as `jar --describe-module` |
| “What about a JAR without `module-info.java` placed on the module path?” | It can become an **automatic module**; do not assume a corresponding source `ModuleTree` exists |
| “Does a class in the unnamed module have a `ModuleTree`?” | There is no `module-info.java` source declaration for the unnamed module |

Do not equate `ModuleTree.getModuleType() == STRONG` with concluding that **all packages are actually closed**. You still must inspect `opens`/`exports`; furthermore, Java command-line flags can adjust runtime accessibility. The AST reflects only source declarations, not runtime adjustments.

`ModuleDescriptor` has a different information structure from the AST; it may include information synthesized or inferred by the compiler/runtime from the module artifact. A **source** linter should query the AST; a **build-artifact** checker should query the actual descriptor.

## 8. Designing a Small Architectural Rule Check

Example requirement: “Restrict unconditional `opens` in business modules.”

Reasonable implementation steps:

1. Use `JavaCompiler`/`JavacTask.parse()` to read each `module-info.java` within the designated project scope.
2. Check `module.getModuleType()`. If `OPEN`, report a policy violation because **all packages** are opened for deep reflection; check whether an approved exception applies.
3. For `STRONG`, iterate `getDirectives()`. When `getKind() == Tree.Kind.OPENS`, cast to `OpensTree`.
4. If `getModuleNames() == null`, flag an **unconditional opens**. If a target module list exists, check it against an allowlist or architectural rules.
5. Use `SourcePositions` to pinpoint the file and line. Do not automatically rewrite source files if diagnostics are not clean or because the tool lacks full knowledge of framework dependencies.
6. When you also need to verify that the module actually compiles and providers are valid, add a separate semantic compile/integration test step.

Example check logic inside the `for (DirectiveTree directive : module.getDirectives())` loop:

~~~java
// Illustrative snippet in a program that has variable `module` of type ModuleTree.
if (module.getModuleType() == ModuleTree.ModuleKind.OPEN) {
    System.out.println("Policy: entire module is open");
}
for (DirectiveTree directive : module.getDirectives()) {
    if (directive.getKind() == com.sun.source.tree.Tree.Kind.OPENS) {
        OpensTree opened = (OpensTree) directive;
        if (opened.getModuleNames() == null) {
            System.out.println("Policy: unqualified opens "
                    + opened.getPackageName());
        }
    }
}
~~~

This tool only **detects syntactic patterns**; it does not prove a security vulnerability or architectural defect on its own. Many serialization, dependency injection, or proxy frameworks require opened packages. Policy rules should weigh use cases, trust levels, and target modules before failing a build.

## 9. Common Mistakes When Analyzing `ModuleTree`

| Symptom or Mistake | Cause | Resolution |
| --- | --- | --- |
| `CompilationUnitTree.getModule() == null` | Parsing a normal Java file without a module declaration | Verify the file is `module-info.java`; treat `null` as expected for ordinary compilation units. |
| Compiler unavailable in environment | Running on a minimal runtime image lacking `jdk.compiler` | Use a full JDK or build an image containing the required compiler module. |
| `getModuleNames() == null` interpreted as “exported/opened to nobody” | `exports p;`/`opens p;` has no `to` clause | Interpret `null` as **open to all eligible modules**, not an empty list. |
| Using `module.getKind()` to distinguish `open module` | `Tree.Kind.MODULE` applies to both | Use `getModuleType()` and the `OPEN`/`STRONG` enum. |
| Linter checks only `OpensTree` and misses `open module` | `open module` is a module-wide attribute, not nested `opens` nodes | Check `ModuleKind.OPEN` before iterating directives. |
| Assuming `parse()` validates dependencies and service implementations | Parsing only builds the syntax tree | Run `analyze()`/compile with the proper module path and check diagnostics for semantics. |
| Using regex to parse `module-info.java` | Comments, annotations, multiline formatting, modifiers, and service lists break regex | Use the AST aligned with current Java grammar. |
| Calling internal `com.sun.tools.javac.tree.JCTree` APIs | Couples to internals and module export restrictions | Use only `com.sun.source.tree`/`com.sun.source.util` exported by `jdk.compiler`. |
| Linter fabricates `requires java.base` in the “written” list | Confuses implicit readability with source AST | Report explicit and implicit separately if needed; do not mutate `getDirectives()` assumptions. |
| Reporting tree errors when the parser recovered from bad syntax | `parse()` may return a tree despite error diagnostics | Inspect `DiagnosticCollector`; avoid treating source as valid just because nodes exist. |
| Claiming a package exists because `exports p;` is present | AST holds only the syntactic package symbol | Defer existence verification to semantic analysis/build. |
| Compiling a Tree API tool without `jdk.compiler` in its module descriptor | Tool's named module is missing `requires jdk.compiler` | Declare the tool's module dependency and run with a JDK. |

## 10. Self-Check Practice Exercises

**Exercise 1.** For `requires static java.sql;`, what are the values of `RequiresTree.isStatic()` and `isTransitive()`?

Answer: `true` and `false`. Here `isStatic` is a module dependency modifier; it has nothing to do with `static` fields or `static` methods.

**Exercise 2.** `exports demo.api;` and `exports demo.api to demo.client;` have the same `getPackageName()`. How do you distinguish them?

Answer: `getModuleNames()` is `null` for the directive without `to`; for the directive with `to`, it contains `demo.client`.

**Exercise 3.** A source file declares `open module x { requires java.sql; }`. What does `getModuleType()` return? Are there any `OpensTree` nodes?

Answer: It returns `OPEN`, and there need not be any `OpensTree`. All packages in an open module are open for deep reflection under JPMS even without individual `opens` directives.

**Exercise 4.** Is `ModuleTree.getDirectives()` guaranteed to contain a `requires java.base` node?

No. If the source file does not write that directive, the AST does not synthesize a node merely because runtime has an implicit dependency on `java.base`.

**Exercise 5.** When parsing a fixture containing `provides SomeService with MissingClass;`, does having no parse error mean the provider is valid?

No. The parser checks syntax; symbol resolution, accessibility, `implements` relationships, and provider instantiation belong to semantic analysis.

**Exercise 6.** When should you use `ModuleDescriptor` instead of `ModuleTree`?

When you want the **module descriptor of a built artifact or runtime module**. `ModuleTree` is suited for tools reading/diagnosing **source declarations**.

**Exercise 7.** A linter wants to find which line has an `opens` directive. Should it rely on `toString()` or `SourcePositions`?

Rely on `SourcePositions` together with `LineMap`; `toString()` is not guaranteed to preserve original whitespace and comments.

## 11. Supported API and Semantics Documentation

- [JDK 25 — `com.sun.source.tree.ModuleTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/ModuleTree.html)
- [JDK 25 — `ModuleTree.ModuleKind` (`STRONG`/`OPEN`)](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/ModuleTree.ModuleKind.html)
- [JDK 25 — `DirectiveTree` and subtypes](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/DirectiveTree.html)
- [JDK 25 — `RequiresTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/RequiresTree.html)
- [JDK 25 — `ExportsTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/ExportsTree.html)
- [JDK 25 — `OpensTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/OpensTree.html)
- [JDK 25 — `UsesTree` and `ProvidesTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/UsesTree.html)
- [JDK 25 — `JavacTask.parse()`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html)
- [JDK 25 — `CompilationUnitTree.getModule()`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CompilationUnitTree.html)
- [JDK 25 — `SourcePositions` and `Trees`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/SourcePositions.html)
- [JDK 25 — Module `jdk.compiler`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/module-summary.html)
- [JLS `7.7` — Module Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.7)