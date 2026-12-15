# DocLint, DocTree, and Javadoc Quality in Java

Javadoc is not merely descriptive text for readers browsing an API website. When written and checked properly, it becomes a **readable contract for the library**: users understand what a method does, what inputs it accepts, what it returns, which exceptions it can throw, and which invariants must hold. In modern JDKs, two key tools for this work are **DocLint** and **DocTree**:

- **DocLint** checks common errors in documentation comments: Javadoc syntax, API references, missing tags, HTML structure, and certain accessibility issues.
- **DocTree API** represents comment content as an **abstract syntax tree (AST)** so tools can analyze tags, links, HTML, and code examples structurally rather than splitting strings with regex.
- **The Javadoc tool** uses a doclet to read source and generate documentation. **StandardDoclet** is the default doclet, producing HTML; custom Doclets/Taglets allow building custom output formats or content extensions.

These tools continue to be maintained. The DocTree API has existed since Java 8; the modern Doclet API since Java 9; `{@snippet}` since JDK 18; Markdown documentation comments with `///` were added in JDK 23. This article focuses on capabilities still applicable in modern JDKs while distinguishing what runs on Java 8 versus what requires a newer JDK.

## 1. Where does Javadoc sit in the development workflow?

Javadoc is a **JDK tool**, not a runtime mechanism executing inside the JVM whenever an application calls a method. It reads source code and documentation comments, analyzes program structure, and produces HTML or other outputs through a doclet.

~~~text
Java source
  |
  +-- declarations: class, method, field, package, module
  |
  +-- documentation comments: /** ... */ or /// ...
             |
             v
       Javadoc tool
             |
             +--> DocLint: checks common errors
             |
             +--> DocTree / language model: structure for analysis
             |
             v
       Doclet (default: StandardDoclet)
             |
             v
       HTML API documentation
~~~

This creates three distinct kinds of checks:

1. **Java compilation:** are the program's syntax and types valid?
2. **Documentation checking:** are comments syntactically valid, and are tags and references valid?
3. **Content quality review:** do users understand the API contract and use it correctly?

DocLint strongly assists step 2. It does not prove step 3, nor does it replace the compiler for source code.

### 1.1. Javadoc comments differ from regular comments

~~~java
// Comment for source readers; Javadoc does not treat this as API documentation.

/* Regular multi-line comment; not a Javadoc comment. */

/**
 * Documentation comment attached to the declaration immediately below.
 */
public final class AccountService {
}
~~~

A traditional Javadoc comment begins with `/**` and must be placed immediately before the declaration it describes. If separated by another declaration or misplaced, the tool may fail to attach it to the intended API.

Javadoc recognizes comments for modules, packages, classes, interfaces, constructors, methods, annotation elements, enum members, and fields. A declaration has only one recognized documentation comment; if multiple consecutive comments appear, the one closest to the declaration is used.

### 1.2. Package-level and module-level documentation

For packages, the current approach is using `package-info.java`:

~~~java
/**
 * Provides services for account operations.
 *
 * <p>The package exposes the public service contract.
 */
package com.example.account;
~~~

`package.html` is only supported for historical compatibility; new projects should use `package-info.java`.

For modules, documentation comments can be placed in `module-info.java`:

~~~java
/**
 * Provides the public account API.
 */
module com.example.account {
    exports com.example.account;
}
~~~

Supplementary documentation can also be placed in a package's or module's `doc-files` directory. Modern JDKs support HTML and Markdown files in this structure.

## 2. What does DocLint check?

DocLint is a checker integrated into Javadoc and javac. It reports errors or warnings in documentation comments, especially issues that could break links, emit invalid HTML, or omit important information.

In modern JDKs, the main check groups include:

| Group | Checks | Example error |
| --- | --- | --- |
| `accessibility` | Common HTML accessibility issues | Image missing `alt`, table missing appropriate caption |
| `html` | Malformed HTML structure or missing closing tags | Block element inside inline element, missing `</p>` |
| `missing` | Missing documentation comments or required tags | Method missing `@param`, `@return`, or description |
| `reference` | Invalid API references in Javadoc | `{@link}` cannot find method, wrong `@param` name |
| `syntax` | Invalid Javadoc syntax | Invalid tag, unescaped `<`, `>`, or `&` |

### 2.1. Where is DocLint enabled by default?

Distinguish the two commands:

- **`javadoc`:** DocLint is enabled by default in the modern Javadoc tool. Specific groups can be specified with `-Xdoclint:...` or disabled with `-Xdoclint:none`.
- **`javac`:** DocLint is not enabled by default. To check documentation comments during compilation, you must pass `-Xdoclint` or `-Xdoclint:all`.

Therefore, successfully building source with `javac` **does not prove** Javadoc is valid. Conversely, running Javadoc successfully does not prove code examples in comments have been compiled and tested.

### 2.2. Running check groups explicitly

~~~bash
javadoc -Xdoclint:all -d build/docs src/main/java/com/example/ExampleApi.java
~~~

`-Xdoclint:all` requests all check groups. You can select specific groups:

~~~bash
javadoc -Xdoclint:html,syntax,reference -d build/docs src/main/java/com/example/ExampleApi.java
~~~

Or run checks during compilation:

~~~bash
javac -Xdoclint:all -d build/classes src/main/java/com/example/ExampleApi.java
~~~

For public API projects, documentation checks should be kept in CI rather than run manually only before a release.

### 2.3. Turning warnings into errors in CI

Javadoc has the `-Werror` option to fail the build on warnings:

~~~bash
javadoc -Xdoclint:all -Werror -d build/docs src/main/java/com/example/ExampleApi.java
~~~

In multi-package projects:

~~~bash
javadoc -Xdoclint:all -Werror -d build/docs -sourcepath src/main/java -subpackages com.example
~~~

**Do not enable `-Werror` blindly on legacy codebases** before reviewing existing warnings. Fix real warnings, identify packages with legacy docs needing phased remediation, and then set clear CI thresholds. Do not disable DocLint entirely just to get a green build.

### 2.4. Scope of checked declarations

Javadoc only processes modules/packages/types/members within the input set and selected visibility scope. Options `-public`, `-protected`, `-package`, `-private` affect what is included in the documentation. When checking a public API, ensure the right packages and visibility are passed to the build command.

In javac, `-Xdoclint:all/private` can extend checks to private declarations; javac DocLint's default access scope is private. Thus even a private constructor without a comment can produce a warning when fully enabled.

### 2.5. Limitations of DocLint

DocLint does not attempt to fix comments and is not a full HTML validator. It detects a set of common issues within the Javadoc context; it does not guarantee all HTML, CSS, accessibility, external links, or translations are flawless.

A quality documentation pipeline may also need:
- Checking external links and links to dependency documentation.
- An appropriate HTML validator or accessibility checker.
- API content review by someone who understands the domain.
- Compiling/testing code snippets.
- Reviewing generated HTML after a JDK upgrade.

## 3. Common DocLint error examples

### 3.1. Missing `@param` or `@return`

~~~java
/**
 * Calculates the total amount.
 *
 * @param quantity number of items
 */
public static long total(long quantity) {
    return quantity * 100L;
}
~~~

The method returns `long` but is missing `@return`. The `missing` group can warn about this.

Complete version:

~~~java
/**
 * Calculates the total amount for the requested quantity.
 *
 * @param quantity number of items; must not be negative
 * @return the total amount in minor currency units
 * @throws IllegalArgumentException if quantity is negative
 */
public static long total(long quantity) {
    if (quantity < 0) {
        throw new IllegalArgumentException("quantity must be non-negative");
    }
    return quantity * 100L;
}
~~~

`@param` descriptions should state meaning, units, and valid conditions. `@return` should explain what the returned value represents. `@throws` should explain the actual conditions causing the exception.

### 3.2. Referencing a wrong method or parameter name

~~~java
/**
 * Returns a display name.
 *
 * @param userName input name
 * @return the display name
 * @see #normalize(String)
 */
public static String displayName(String name) {
    return name.trim();
}
~~~

Here `@param userName` does not match parameter `name`; `#normalize(String)` may not exist. The `reference` group helps catch these errors.

### 3.3. Unbalanced or invalid HTML structure

~~~java
/**
 * <p>Returns the result.
 * <b>Important</p>
 */
public String result() {
    return "ok";
}
~~~

The snippet opens `<b>` but closes with `</p>`; HTML structure is unbalanced. Use valid HTML5 and properly close elements requiring end tags.

### 3.4. Angle brackets in generic types

~~~java
/**
 * Returns a List<String> of names.
 */
public List<String> names() {
    return List.of();
}
~~~

In traditional Javadoc, `<String>` can be misinterpreted as an HTML tag. Use `{@code}` or HTML escaping:

~~~java
/**
 * Returns a {@code List<String>} of names.
 */
public List<String> names() {
    return List.of();
}
~~~

`{@code}` is suited for type names, expressions, and short code. Do not turn entire explanatory paragraphs into HTML entities when an inline tag expresses the intent cleanly.

### 3.5. Do not use suppression to hide design issues

`@SuppressWarnings("doclint:missing")` or a specific group can be used when a case genuinely cannot be documented per general rules. However, suppression must have a clear reason and narrow scope.

Do not place `@SuppressWarnings("doclint")` on a large class just to silence all warnings. Doing so loses signal about broken links, wrong parameters, and malformed HTML on members inside.

## 4. Writing quality Javadoc: content matters more than tag count

A good comment answers the questions API consumers need to know: what problem the API solves, what inputs mean, what units apply, whether null is allowed, what the method returns, which conditions cause exceptions, whether there are side effects/I/O/blocking or state mutations, and whether a safe usage example is provided.

### 4.1. The first sentence is the summary sentence

StandardDoclet typically uses the first sentence of the description as the summary in API pages and summary tables. The first sentence should be concise yet informative, clearly stating what the declaration does.

~~~java
/**
 * Returns the account balance in minor currency units.
 *
 * <p>The value is read from the current transaction snapshot.
 */
public long balance() {
    return 0L;
}
~~~

Avoid starting with generic filler like “This method is used to...” when you can state the behavior directly. Since JDK 10, `{@summary ...}` lets you explicitly specify the summary fragment instead of relying on the first-sentence heuristic.

### 4.2. Write `@param` in domain terms

Do not merely repeat the variable name:

~~~java
@param timeout timeout
~~~

State units and bounds:

~~~java
@param timeout maximum wait time in milliseconds; must be non-negative
~~~

If a value represents percentages, bytes, epoch milliseconds, currency in minor units, or a namespaced ID, state it explicitly.

### 4.3. Write `@return` semantically

Do not just write “the result”. Mention whether the value can be null, measurement units, element ordering in collections, whether collections are mutable or immutable if that is part of the contract, what sentinel values mean, and whether the result is a snapshot or live view.

~~~java
/**
 * Returns the users matching the query.
 *
 * @return an immutable list ordered by creation time ascending;
 *         the list is empty when no user matches
 */
public List<User> search(String query) {
    return List.of();
}
~~~

### 4.4. Write `@throws` by condition

`@throws IllegalArgumentException` should not just say “if invalid”. State which inputs or states are considered invalid.

~~~java
/**
 * Parses an account identifier.
 *
 * @param value textual identifier
 * @return parsed identifier
 * @throws IllegalArgumentException if value is blank or has an invalid format
 */
public AccountId parse(String value) {
    return AccountId.of(value);
}
~~~

Documentation must match the implementation and actual contract. Do not list an exception merely because an internal helper might throw it; describe exceptions the caller can observe and needs to handle.

### 4.5. Use `@deprecated` alongside the annotation

For APIs no longer recommended, use both the `@Deprecated` annotation and the `@deprecated` tag to explain the reason and migration path:

~~~java
/**
 * Reads the legacy account code.
 *
 * @deprecated Use {@link #accountId()} instead.
 */
@Deprecated(since = "2.4", forRemoval = false)
public String legacyCode() {
    return accountId().toString();
}
~~~

The tag should explain why the API is deprecated and which API to migrate to. If there is a planned removal timeline or compatibility change, note it clearly per the project's versioning policy.

### 4.6. `@inheritDoc` for overridden methods

When overriding a method that already has a strong contract, `{@inheritDoc}` can inherit the description from the supertype:

~~~java
/**
 * {@inheritDoc}
 *
 * <p>This implementation uses the local cache before querying storage.
 */
@Override
public User find(UserId id) {
    return cache.find(id);
}
~~~

Do not use `{@inheritDoc}` to hide the fact that a subclass method adds parameters, exceptions, or altered behavior not described in the parent contract.

### 4.7. Linking APIs properly

- `{@link Type#method(Type)}`: inline link, typically rendered in code font.
- `{@linkplain Type#method(Type) readable label}`: link with normal text label.
- `@see`: creates a “See Also” reference entry.
- `{@code ...}`: renders code literally.
- `{@literal ...}`: renders text literally without interpreting HTML/Javadoc tags.

Use references with explicit types and signatures to avoid linking to the wrong overload. When generating docs across multiple modules or external dependencies, configure external Javadoc links matching versions so links resolve.

## 5. HTML, accessibility, and page structure

Modern Javadoc emits HTML5. HTML inside documentation comments must be valid and appropriate for where it renders.

Do not place block elements like `<p>`, `<div>`, `<ul>` inside inline elements like `<code>`, `<span>`, `<b>` in ways that break structure. Use `<code>` for short snippets or `{@code}` for safety.

~~~java
/**
 * Supported account states:
 * <ul>
 *   <li>ACTIVE — account can be used.</li>
 *   <li>LOCKED — authentication is blocked.</li>
 *   <li>CLOSED — account is no longer available.</li>
 * </ul>
 */
public enum AccountState {
    ACTIVE, LOCKED, CLOSED
}
~~~

If adding images in Javadoc, provide meaningful `alt` text. Assets can be placed in `doc-files` per package/module. For tables, provide clear captions or header structures so users of assistive technology can understand the content.

## 6. Markdown documentation comments since JDK 23

JDK 23 added support for writing Javadoc comments in Markdown via consecutive lines starting with `///`:

~~~java
/// Returns the total amount.
///
/// The method uses integer arithmetic and returns minor units.
///
/// @param quantity number of items
/// @return the total in minor currency units
public long total(long quantity) {
    return quantity * 100L;
}
~~~

StandardDoclet supports CommonMark alongside Javadoc tags and links. You can use Markdown headings, lists, tables, fenced code blocks, and inline formatting.

**Compatibility limit:** `///` documentation comments are a JDK 23+ feature. If a library still builds on JDK 8, 11, 17, or 21, continue using `/** ... */` for source compatibility or upgrade the JDK toolchain before switching syntax. Do not confuse the Java release targeted by the code with the Javadoc tool version processing the source.

To create a blank line inside a Markdown Javadoc comment, that line must also begin with `///`:

~~~java
/// First paragraph.
///
/// Second paragraph.
public void execute() {
}
~~~

A completely blank line without `///` can terminate the documentation comment. Markdown comments can still use HTML when needed and inline/block Javadoc tags.

## 7. Code snippets with `{@snippet}`

`{@snippet}` was added in JDK 18 to embed code examples into documentation in a structured way. It supports inline, external file, or hybrid snippets.

~~~java
/**
 * Creates a greeting.
 *
 * {@snippet :
 * String name = "Lan";
 * String message = "Hello, " + name;
 * System.out.println(message);
 * }
 *
 * @return a greeting for the supplied user
 */
public String greeting() {
    return "Hello";
}
~~~

For longer examples, files can be placed in `snippet-files` alongside package sources or configured via `--snippet-path`. When using external snippets, you can specify `file` or `class` and select the region to display.

~~~java
/**
 * Example:
 *
 * {@snippet file="examples/AccountExample.java" region="create"}
 */
public final class AccountService {
}
~~~

Snippets support markup comments such as `@highlight`, `@replace`, `@link`, `@start`, and `@end` to mark regions, emphasize lines, or link to APIs.

**Javadoc does not replace testing code snippets.** Do not assume every fragment inside `{@snippet}` has been compiled or executed. Some snippets intentionally contain `...`, abbreviated imports, or depend on context. For examples meant to be runnable, place source in a compilable/testable directory, use external or hybrid snippets, run the compiler/tests in CI, and run Javadoc to verify syntax, links, and generated HTML.

## 8. DocTree: representing Javadoc as an AST

If a tool only needs to search for simple keywords, reading raw text might suffice. However, when you need to tell whether a segment is `@param`, `{@link}`, an HTML element, `@snippet`, or plain text, using the **DocTree AST** is far more reliable than regex.

| API | Role |
| --- | --- |
| `DocCommentTree` | Root node of a documentation comment, containing main description, first sentence, and block tags |
| `DocTree` | Common interface of nodes in the comment tree |
| `DocTree.Kind` | Node kind such as `TEXT`, `LINK`, `PARAM`, `RETURN`, `THROWS`, `START_ELEMENT`, `SNIPPET` |
| `DocTrees` | Bridge to comment trees of declarations and the language model |
| `DocTreeScanner` | Visitor traversing child nodes of a DocTree |
| `DocTreePathScanner` | Visitor maintaining the path from root to the current node |
| `DocTreePath` | Path inside the doc tree, useful when resolving references |
| `DocTreeFactory` | Creates DocTree nodes |
| `DocSourcePositions` | Obtains source positions of nodes in a documentation comment |

`DocTree`, `DocTrees`, and related APIs have existed since Java 8. In the modern JDK module system, compiler tree packages reside in module `jdk.compiler`. Tools using these APIs must run on a JDK containing the compiler module; minimal runtime images do not necessarily include it.

A comment like:

~~~java
/**
 * Returns {@link String#trim()} output.
 *
 * @param value input text
 * @return normalized text
 */
~~~

can be represented as a tree containing text nodes, link nodes, param nodes, and return nodes. An API checker can locate all `@param` nodes, match parameter names against declarations, verify link nodes, or tally `@throws` without manually parsing braces and HTML tags.

### 8.1. Obtaining DocCommentTree via DocTrees

~~~java
JavacTask task = (JavacTask) compiler.getTask(...);
Iterable<? extends CompilationUnitTree> units = task.parse();

DocTrees docTrees = DocTrees.instance(task);

DocCommentTree comment =
        docTrees.getDocCommentTree(treePath);
~~~

`treePath` identifies a declaration inside the compilation unit. `DocTrees` also has overloads accepting `Element` or `FileObject`. The choice depends on whether the tool works with syntax trees, the language model, or standalone documentation files.

### 8.2. Use visitors instead of manually traversing node lists

`DocTreeScanner` automatically invokes visitors for child nodes structurally. If parent/child context or reference resolution is needed, `DocTreePathScanner` maintains the path to the current node. This is the right approach for writing Javadoc coverage checkers, broken API link reporters, annotation-driven tag validators, API indexers, or metadata exporters.

## 9. Complete Java program: DocTreeAudit

The `DocTreeAudit.java` program below uses the compiler API to read a source file, retrieve documentation comments, and traverse the DocTree. It:
1. Uses `ToolProvider` to obtain the system Java compiler.
2. Creates a `JavacTask` and parses the compilation unit.
3. Obtains `DocTrees` from the task.
4. Traverses classes and methods using `TreePathScanner`.
5. Retrieves `DocCommentTree` for each declaration.
6. Prints block tag kinds, parameter names, and references inside `{@link}`.

The program uses APIs available since Java 8 and was compiled/run on OpenJDK 24.

### 9.1. File ExampleApi.java

~~~java
/**
 * Small example API for demonstrating Javadoc analysis.
 *
 * <p>The method uses {@link String#trim()} before returning its result.
 *
 * @since 1.0
 */
public final class ExampleApi {
    private ExampleApi() {
    }

    /**
     * Returns the input without leading or trailing whitespace.
     *
     * @param value the non-null input text
     * @return the normalized text
     * @throws IllegalArgumentException if {@code value} is null
     * @see String#trim()
     */
    public static String normalize(String value) {
        if (value == null) {
            throw new IllegalArgumentException("value must not be null");
        }
        return value.trim();
    }
}
~~~

### 9.2. File DocTreeAudit.java

~~~java
import com.sun.source.doctree.DocCommentTree;
import com.sun.source.doctree.DocTree;
import com.sun.source.doctree.LinkTree;
import com.sun.source.doctree.ParamTree;
import com.sun.source.util.DocTrees;
import com.sun.source.util.DocTreeScanner;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import com.sun.source.tree.ClassTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.MethodTree;

import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

public final class DocTreeAudit {
    private DocTreeAudit() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: DocTreeAudit <Java-source-file>");
        }

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "A full JDK with the system compiler is required");
        }

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager fileManager =
                     compiler.getStandardFileManager(
                             diagnostics, null, StandardCharsets.UTF_8)) {

            Iterable<? extends JavaFileObject> files =
                    fileManager.getJavaFileObjects(new File(args[0]));

            JavacTask task = (JavacTask) compiler.getTask(
                    null,
                    fileManager,
                    diagnostics,
                    Arrays.asList("-proc:none"),
                    null,
                    files);

            Iterable<? extends CompilationUnitTree> units = task.parse();
            DocTrees docTrees = DocTrees.instance(task);

            for (CompilationUnitTree unit : units) {
                new TreePathScanner<Void, Void>() {
                    @Override
                    public Void visitClass(ClassTree node, Void unused) {
                        inspect(getCurrentPath(),
                                "type " + node.getSimpleName(), docTrees);
                        return super.visitClass(node, unused);
                    }

                    @Override
                    public Void visitMethod(MethodTree node, Void unused) {
                        if (node.getReturnType() != null) {
                            inspect(getCurrentPath(),
                                    "method " + node.getName(), docTrees);
                        }
                        return super.visitMethod(node, unused);
                    }
                }.scan(unit, null);
            }
        }
    }

    private static void inspect(
            TreePath path,
            String label,
            DocTrees docTrees) {

        DocCommentTree comment = docTrees.getDocCommentTree(path);
        if (comment == null) {
            System.out.println(label + ": missing");
            return;
        }

        System.out.println(label + ": present");
        for (DocTree tag : comment.getBlockTags()) {
            System.out.println("  blockTag=" + tag.getKind());
            if (tag instanceof ParamTree) {
                ParamTree param = (ParamTree) tag;
                System.out.println("  param=" + param.getName());
            }
        }

        new DocTreeScanner<Void, Void>() {
            @Override
            public Void visitLink(LinkTree link, Void unused) {
                System.out.println("  link=" + link.getReference());
                return super.visitLink(link, unused);
            }
        }.scan(comment, null);
    }
}
~~~

### 9.3. Compile and run

Place both files in the same directory:

~~~bash
javac -encoding UTF-8 DocTreeAudit.java ExampleApi.java
java DocTreeAudit ExampleApi.java
~~~

### 9.4. Verified output

~~~text
type ExampleApi: present
  blockTag=SINCE
  link=String#trim()
method normalize: present
  blockTag=PARAM
  param=value
  blockTag=RETURN
  blockTag=THROWS
  blockTag=SEE
~~~

The output shows the tool read both type-level and method-level comments, and accurately recognized `@param`, `@return`, `@throws`, `@see`, and `{@link}`. It prints the reference structurally; this demo **does not resolve the link to an Element** and does not check type compatibility. To verify targets, semantic context analysis and `DocTreePath` with `DocTrees.getElement(...)` are required.

### 9.5. Limitations of the example

- This is a comment analysis tool, not a custom Doclet.
- It only parses source and traverses declarations in the input file.
- It does not compile business logic, run tests, or guarantee all external links are valid.
- It does not check whether snippets execute.
- To audit an entire module/project, you must expand inputs, source paths, module paths, and error reporting per the build system.

## 10. How do DocTree, Doclet, and Taglet differ?

| Component | Role | When to use |
| --- | --- | --- |
| DocTree API | AST structure of comments for reading/analysis | Writing linters, analyzers, coverage checkers |
| Doclet API | Backend receiving the program and deciding how documentation is generated | Wanting custom HTML output, JSON, reports, or custom formats |
| Taglet API | Handles one custom tag kind inside a doclet | Wanting to add a tag such as `@permission` or `{@badge}` |

### 10.1. StandardDoclet

If no doclet is specified, Javadoc uses `StandardDoclet` to generate HTML API docs. It supports standard Javadoc tags and user-defined Taglets.

### 10.2. Custom Doclet API

The modern Doclet API resides in module `jdk.javadoc` and has existed since JDK 9. An implementation needs:
- A public no-argument constructor.
- `init(Locale, Reporter)`.
- `getSupportedOptions()`.
- `getSupportedSourceVersion()`.
- `run(DocletEnvironment)`.

The Doclet receives `DocletEnvironment` to access elements selected for documentation. When needing to read comments structurally, it can use `DocTrees`; when needing type/package/module information, use the Language Model API.

Custom Doclets are appropriate when StandardDoclet does not fit the output format. If you only need to validate comments, writing a DocTree-based analyzer or running DocLint is usually simpler.

### 10.3. Taglet

A Taglet extends how StandardDoclet renders a custom tag. An inline taglet must return valid flow content; a block taglet usually generates content fitting a definition list. A Taglet does not replace the entire documentation generation process.

Do not build an entire new doclet just to add one simple tag. Choosing the right extension point keeps tooling less coupled and easier to upgrade across JDKs.

## 11. Javadoc quality in real-world APIs

DocLint catches only part of potential issues. For documentation to be genuinely useful, review the following aspects.

### 11.1. Contract and behavior

Describe valid inputs, outputs, nullability, units, side effects, exception conditions, thread safety, blocking, consistency, and bounds that callers need to know.

### 11.2. Compatibility and versioning

Use `@since` to record the version when an API appeared. When changing a contract, update docs alongside source. When deprecating, clearly document the replacement and migration path.

Do not write `@since Java 8` merely because the module is written in Java 8 if the method was actually added in a specific library version. `@since` refers to the API history of the product/library.

### 11.3. Code examples

An example should include enough imports and context to be understood, use current APIs, compile/test cleanly if advertised as runnable, not skip critical resource cleanup or error handling, not hard-code secrets/paths, and show accurate output if output is included.

### 11.4. Links and external references

Link to specific methods/classes when it helps callers understand the contract. For dependency docs, configure external Javadoc links matching their versions. Check both internal and external links in CI; DocLint cannot guarantee external websites remain reachable.

### 11.5. Consistency between source and generated docs

Some content comes from inherited docs, package docs, module docs, external snippets, or Taglets. Reading a method's source comment alone may not reveal everything end users see. Review generated HTML during releases.

## 12. Integrating DocLint into CI

A solid workflow for a Java library can include:

1. Compile source with compiler warnings and DocLint per policy.
2. Run Javadoc for the entire public API.
3. Use `-Xdoclint:all -Werror` to fail the build on warnings.
4. Compile/test standalone snippets if they are promised to be runnable.
5. Check external links, HTML, and accessibility with appropriate tools.
6. Archive generated docs as a build artifact or publish with the release.
7. When upgrading JDKs, review DocLint changes, HTML output, and Markdown/snippet parsing.

### 12.1. Example command for a package-based project

~~~bash
javadoc -Xdoclint:all -Werror -d build/docs -sourcepath src/main/java -subpackages com.example
~~~

If sources use the module path or multiple dependencies, add `--module-path`, `--module`, or appropriate options matching project layout. Do not use an abbreviated command assuming it automatically finds every source/module in the repository.

### 12.2. javac and javadoc have complementary roles

~~~bash
javac -Xdoclint:all -Xlint:all -d build/classes @sources.txt
javadoc -Xdoclint:all -Werror -d build/docs -sourcepath src/main/java -subpackages com.example
~~~

`javac` DocLint is disabled by default, so it must be enabled if checks are desired at compile stage. Javadoc has DocLint enabled by default, though you should rely on explicitly written CI commands and pinned JDK versions.

### 12.3. Maven and Gradle

With Maven/Gradle, configure Javadoc generation in the corresponding lifecycle task and pass StandardDoclet/DocLint options via plugin configuration. Do not rely solely on IDE warning indicators because CI and local IDEs may use different JDKs.

The build should record the JDK used to run Javadoc, the release/source level being documented, included packages/modules, DocLint flags and `-Werror`, external links and snippet paths, output location, and publish policy.

## 13. Distinguishing tool versions

| Feature | Version milestone | Notes |
| --- | --- | --- |
| Traditional `/** ... */` Javadoc comments | Since the earliest Java versions | Still widely supported |
| DocTree/DocTrees compiler APIs | Java 8 | AST and utilities for reading comments |
| Doclet API `jdk.javadoc.doclet` | JDK 9 | Modern API for custom doclets |
| `@summary` | JDK 10 | Explicitly designates the summary |
| `{@snippet}` | JDK 18 | Inline/external/hybrid code snippets |
| Markdown documentation comments `///` | JDK 23 | Requires corresponding Javadoc tool or newer |

If the project requires Java 8 source compatibility, use traditional comments and a compatible toolchain. If using `///` or `{@snippet}`, document the minimum JDK for the **documentation build**, because the toolchain processing docs may need to be newer than the library's runtime target.

## 14. Common mistakes in Javadoc tooling

1. **Confusing `//` comments with Javadoc.** Only `/** ... */` or Markdown documentation comments `///` are recognized by StandardDoclet per their respective rules.
2. **Misplacing comments.** A documentation comment must attach immediately before the declaration.
3. **Thinking compilation success means docs are valid.** `javac` does not enable DocLint by default.
4. **Disabling DocLint to silence warnings.** This can hide broken links, missing tags, and malformed HTML.
5. **Thinking DocLint is a complete HTML validator.** It only checks a set of common errors.
6. **Using regex to parse Javadoc.** Nested inline tags, HTML, braces, and block tags make regex error-prone; use the DocTree AST.
7. **Importing the wrong `DocTreeScanner`.** This class resides in `com.sun.source.util`, not `com.sun.source.doctree`.
8. **Confusing DocTree with Doclet.** DocTree is the comment AST; Doclet is the documentation generation backend.
9. **Confusing Taglet with Doclet.** Taglet handles one tag; Doclet controls the entire output.
10. **Assuming `{@snippet}` automatically compiles code.** Snippets need separate compiler/build tasks when required to be runnable.
11. **Using Markdown `///` with an old Java toolchain.** This feature requires JDK 23+.
12. **Using `{@link}` with the wrong overload.** Specify exact type names and signatures, then run reference DocLint.
13. **Missing `@param <T>` for generic type parameters.** Documenting type parameters differs from value parameters.
14. **Writing `@return` on a void method.** Match tags to the declaration.
15. **Omitting nullability and units.** Callers cannot tell whether null is permitted or whether numbers are in milliseconds or seconds.
16. **Writing `@throws` inconsistent with implementation.** Documentation and behavior must stay aligned.
17. **Using `{@inheritDoc}` for an API with a changed contract.** New or differing behavior must be documented additionally.
18. **Not documenting deprecation migration.** Callers know the API is deprecated but not what to switch to.
19. **Using improper HTML heading levels.** Generated pages can end up with broken structure/accessibility.
20. **Using a Taglet returning block HTML in an inline position.** Output can corrupt HTML.
21. **Not packaging `doc-files`/`snippet-files`.** Generated docs end up missing images, examples, or assets.
22. **Not inspecting generated HTML.** Valid source comments do not guarantee readable final output or working external links.
23. **Using different JDKs locally and in CI.** DocLint, Markdown comment, and snippet support may differ.
24. **Using compiler APIs in a runtime image lacking `jdk.compiler`.** DocTree analyzers require the compiler module in the tool's execution environment.
25. **Dumping all docs into one giant comment.** Separate contract, examples, and guides into appropriate scopes.
26. **Documenting implementation details as contract.** Callers become coupled to unguaranteed behavior.
27. **Not reviewing docs when API behavior changes.** Outdated docs become misleading even while DocLint still passes.

## 15. Javadoc quality checklist

- [ ] Comment attached to the right declaration with the right comment kind?
- [ ] Summary sentence clearly states what the API does?
- [ ] Inputs, outputs, nullability, units, and bounds are clear?
- [ ] `@param` matches every parameter and generic type parameter?
- [ ] `@return` matches return type and explains semantics?
- [ ] `@throws` matches error conditions that can actually occur?
- [ ] Side effects, thread safety, blocking, and consistency documented where callers need them?
- [ ] `{@link}` points to the right type/method/overload?
- [ ] Generic types and `<`, `>` wrapped in `{@code}` or escaped?
- [ ] Valid HTML5 and properly structured elements?
- [ ] Accessibility of images/tables/headings considered?
- [ ] `@deprecated` paired with annotation and explicit replacement?
- [ ] `@since` reflects the real API version?
- [ ] Overrides use `{@inheritDoc}` appropriately?
- [ ] Snippets have enough context and are tested if described as runnable?
- [ ] Javadoc/DocLint runs in CI?
- [ ] Build uses `-Xdoclint:all` and a clear warning policy?
- [ ] `-Werror` enabled once the codebase is ready?
- [ ] Generated HTML and external links verified?
- [ ] DocTree analyzers use AST rather than regex?
- [ ] Tooling depends only on documented JDK APIs, avoiding internal `com.sun.tools.*`?
- [ ] JDK version supporting Markdown/snippet syntax clearly noted?
- [ ] Documentation re-reviewed whenever API contracts change?

**Remember:** DocLint helps catch common errors in documentation comments; DocTree lets tools read comments as an AST; Javadoc/StandardDoclet turns documentation into HTML; Doclet and Taglet are extension points when custom output or tags are needed. A solid build runs strict DocLint in CI, tests snippets with dedicated compilation/test runs, and reviews generated HTML. Javadoc has quality when it accurately describes the contract callers need — not simply when tag counts are met or warnings reach zero.

## Official documentation

- [Oracle JDK 26 — The javadoc Command: DocLint options, groups, -Werror](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html)
- [Oracle JDK 26 — Documentation Comment Specification for the Standard Doclet](https://docs.oracle.com/en/java/javase/26/docs/specs/javadoc/doc-comment-spec.html)
- [Oracle Java SE 26 — DocTree: common interface for documentation syntax tree nodes](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/doctree/DocTree.html)
- [Oracle Java SE 26 — DocCommentTree](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/doctree/DocCommentTree.html)
- [Oracle Java SE 26 — DocTrees: access to documentation comment syntax trees](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/util/DocTrees.html)
- [Oracle Java SE 26 — DocTreeScanner](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/util/DocTreeScanner.html)
- [Oracle Java SE 26 — DocTreePathScanner](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.compiler/com/sun/source/util/DocTreePathScanner.html)
- [Oracle Java SE 26 — Doclet API](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/Doclet.html)
- [Oracle Java SE 26 — StandardDoclet and user-defined Taglets](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/StandardDoclet.html)
- [Oracle JDK 26 — The javac Command: -Xdoclint and access scopes](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [JEP 467 — Markdown Documentation Comments, delivered in JDK 23](https://openjdk.org/jeps/467)
