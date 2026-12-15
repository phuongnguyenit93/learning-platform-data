# Doclet API in `jdk.javadoc.doclet` — Building Custom Javadoc Generators (Java 9+)

## 1. What Is a Doclet and When Do You Need One?

`javadoc` is the standard JDK tool for analyzing **Java declarations and documentation comments** in source code. The component responsible for turning that parsed model into output is called a **doclet**. By default, the tool runs the **Standard Doclet**, generating HTML pages describing the selected modules, packages, classes, interfaces, methods, and API members.

In some systems, default HTML is not the desired output. For example:

- Exporting an **API inventory to Markdown, JSON, or an organization-defined format**.
- Auditing modules, packages, types, and public API descriptions against custom rules.
- Checking for the presence of Javadoc on critical classes or methods and producing a report.
- Extracting declaration metadata for an internal developer portal while keeping descriptions inside Java source.

The **Doclet API** lets you replace `javadoc`'s output stage with a custom Java class. The standard API lives in **package `jdk.javadoc.doclet`, module `jdk.javadoc`**, introduced in **Java 9** and still present in modern JDK releases.

```text
Java sources + /** Javadoc */ + module-info.java
                       │
                       ▼
                  javadoc tool
               parses declarations
                       │
                       ▼
                DocletEnvironment
            ┌──────────┴──────────┐
            │                     │
     StandardDoclet        Custom Doclet implements Doclet
            │                     │
         HTML docs        Markdown / JSON / reports / checks
```

A doclet **does not have to write its own Java parser**: it receives the already-parsed model through standard APIs. A doclet does not even have to produce HTML; it can simply detect violations and report errors.

**Scope clarification:** This lesson covers the **current Doclet API in `jdk.javadoc.doclet`**. The legacy `com.sun.javadoc` package belonged to an older API and has been superseded; do not use that legacy approach in modern JDK code.

## 2. Three API Layers Working Together in a Custom Doclet

A doclet combines these layers:

| Layer | Representative APIs | Purpose |
| --- | --- | --- |
| **Doclet lifecycle** | `Doclet`, `Doclet.Option`, `DocletEnvironment`, `Reporter` | Accepts configuration, executes, returns status, and emits diagnostics. |
| **Language Model API** | `javax.lang.model.element.*`, `javax.lang.model.type.*`, `javax.lang.model.util.*` | Accesses modules, packages, classes, methods, parameter types, modifiers, and Java type relationships. |
| **Compiler Tree / DocTree API** | `com.sun.source.util.DocTrees`, `com.sun.source.doctree.DocCommentTree` | Inspects Javadoc comment structure: summary sentence, `@param`/`@return` tags, inline tags, source positions. |

Illustrative flow: `DocletEnvironment.getIncludedElements()` returns the types selected for documentation; `TypeElement.getQualifiedName()` gives a class's fully qualified name; `DocTrees.getDocCommentTree(type)` returns the class's comment tree if present. For finer detail, `TypeElement.getEnclosedElements()` iterates methods and fields, filtered with `environment.isIncluded(member)`.

**Do not confuse a doclet with an annotation processor.** Annotation processors (JSR 269) run during compilation's annotation-processing phase, primarily to generate code or validate build-time constraints. A doclet is invoked by the `javadoc` tool to analyze code and **generate documentation or reports**. Both use `javax.lang.model`, yet their lifecycles, goals, and invocation mechanisms are distinct.

## 3. The `Doclet` Contract and Execution Lifecycle

A custom class implements `jdk.javadoc.doclet.Doclet` and provides a **public no-argument constructor** so the tool can instantiate it. The interface has five methods:

| Method | When Called and What It Does |
| --- | --- |
| `init(Locale locale, Reporter reporter)` | Called on initialization; stores `Reporter` for emitting categorized diagnostics. |
| `getName()` | Returns a short identifier name (without spaces) for the doclet. |
| `getSupportedOptions()` | Returns the options supported by the doclet, or `Set.of()` if none. |
| `getSupportedSourceVersion()` | Declares the Java source version supported by the doclet; typically `SourceVersion.latestSupported()`. |
| `run(DocletEnvironment environment)` | Entry point that performs the work; returns `true` on success or `false` on failure. |

The tool roughly executes in this sequence:

```text
javadoc -doclet tools.ApiSummaryDoclet ...
         │
         ▼
Load class and instantiate via no-arg constructor
         │
         ▼
init(locale, reporter)
         │
         ▼
getSupportedOptions() + getSupportedSourceVersion()
         │
         ▼
Parse sources and prepare environment
         │
         ▼
run(DocletEnvironment) → write output and return success/failure
```

Do not construct a `DocletEnvironment` manually from application code or invoke `run()` bypassing the initialization protocol: the environment and lifecycle are managed by the `javadoc` tool.

`Reporter` supports:

```java
reporter.print(Diagnostic.Kind.NOTE, "Generated summary");
reporter.print(Diagnostic.Kind.WARNING, element, "Missing API comment");
reporter.print(Diagnostic.Kind.ERROR, "Cannot write output");
```

This is an **illustrative excerpt**, assuming `reporter` was provided via `init`, `element` is a valid `Element`, and `javax.tools.Diagnostic` is imported. Compared to printing directly to `System.out` or `System.err`, `Reporter` lets the tool manage severity levels, source locations, and diagnostic formatting. Exact stdout/stderr routing depends on the execution environment.

## 4. `DocletEnvironment`: The Most Important Input

`DocletEnvironment` represents a single `javadoc` invocation. It supplies element sets, model utilities, and selection controls:

| API | What to Understand |
| --- | --- |
| `getSpecifiedElements()` | Elements **explicitly specified** on the `javadoc` command line, serving as the starting point for selection. |
| `getIncludedElements()` | **Modules, packages, and types** included for documentation by selection rules; do not assume it lists all methods/fields directly. |
| `isIncluded(Element e)` | Determines whether a specific element falls within documentation scope, including methods and fields. |
| `isSelected(Element e)` | Determines whether an element passes visibility/selection options. |
| `getDocTrees()` | Supplies `DocTrees` to inspect Javadoc comments and source trees. |
| `getElementUtils()` | `Elements` utility for querying symbols, types, packages, and modules. |
| `getTypeUtils()` | `Types` utility for inspecting types, inheritance relationships, and transforming `TypeMirror`s. |
| `getSourceVersion()` | Source version used to parse the input sources. |
| `getModuleMode()` | Module documentation detail level (`API` or `ALL`) depending on `javadoc` options. |
| `getJavaFileManager()` | File manager used during the tool invocation. |
| `getFileKind(TypeElement)` | Source kind for the type, represented as `JavaFileObject.Kind`. |

**Specified**, **selected**, and **included** have distinct meanings: elements named directly in the command are *specified*; visibility rules determine whether an element is *selected*; only elements satisfying both scope and selection rules are *included* in output. Options such as `--show-members`, `--show-types`, `--show-packages`, and `--show-module-contents` govern which elements are documented.

For **Java modules**, `module-info.java` is represented by `ModuleElement`; packages and types are `PackageElement` and `TypeElement`. You can read module/package comments when sources include them. **Do not equate modules with packages**: a module has a name and directives such as `requires`/`exports`/`opens`, whereas a package groups types.

## 5. Complete Program: Writing a Doclet That Exports a Class List to a File

Let us build a small Java module project and a custom doclet that **extracts class names together with their first Javadoc sentence** into a text file. This is pure **Java 17+**, uses no internal APIs or external libraries, and runs with standard `javac` and `javadoc` from a modern JDK.

### 5.1. Directory Structure

```text
doclet-demo/
├── tools/
│   └── ApiSummaryDoclet.java
├── src/
│   └── com.example.greeting/
│       ├── module-info.java
│       └── com/
│           └── example/
│               └── greeting/
│                   └── GreetingService.java
└── tool-classes/            (created by javac)
```

`tool-classes` holds the **compiled doclet classes**; `src` holds the **source code of the module being analyzed**. These two roles are separate: the doclet is the *tool*, while `com.example.greeting` is the *target being documented*.

### 5.2. File `src/com.example.greeting/module-info.java`

```java
/** Demonstration module for a custom doclet. */
module com.example.greeting {
    exports com.example.greeting;
}
```

The `exports` directive makes this package part of the module's public API. In real projects, directives and documentation choices can be more complex.

### 5.3. File `src/com.example.greeting/com/example/greeting/GreetingService.java`

```java
package com.example.greeting;

/** Provides a greeting service. */
public class GreetingService {
    /** Returns a greeting for a user.
     * @param name user name
     * @return greeting text
     */
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

The demo doclet reads **class-level** comments and omits the `greet` method from the summary file. Traversing methods in detail is covered later.

### 5.4. File `tools/ApiSummaryDoclet.java`

```java
package tools;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.stream.Collectors;
import javax.lang.model.SourceVersion;
import javax.lang.model.element.ElementKind;
import javax.lang.model.element.TypeElement;
import javax.tools.Diagnostic;
import jdk.javadoc.doclet.Doclet;
import jdk.javadoc.doclet.DocletEnvironment;
import jdk.javadoc.doclet.Reporter;

public final class ApiSummaryDoclet implements Doclet {
    private Reporter reporter;
    private Path output = Path.of("api-summary.txt");

    @Override
    public void init(Locale locale, Reporter reporter) {
        this.reporter = reporter;
    }

    @Override
    public String getName() {
        return "ApiSummary";
    }

    @Override
    public Set<? extends Option> getSupportedOptions() {
        return Set.of(new Option() {
            @Override
            public int getArgumentCount() {
                return 1;
            }

            @Override
            public String getDescription() {
                return "File to receive the API summary";
            }

            @Override
            public Kind getKind() {
                return Kind.STANDARD;
            }

            @Override
            public List<String> getNames() {
                return List.of("-summary-file");
            }

            @Override
            public String getParameters() {
                return "<file>";
            }

            @Override
            public boolean process(String option, List<String> arguments) {
                output = Path.of(arguments.get(0));
                return true;
            }
        });
    }

    @Override
    public SourceVersion getSupportedSourceVersion() {
        return SourceVersion.latestSupported();
    }

    @Override
    public boolean run(DocletEnvironment environment) {
        List<TypeElement> types = environment.getIncludedElements().stream()
                .filter(e -> e.getKind() == ElementKind.CLASS)
                .map(e -> (TypeElement) e)
                .sorted(Comparator.comparing(
                        t -> t.getQualifiedName().toString()))
                .toList();

        List<String> lines = new ArrayList<>();
        lines.add("# API summary");

        for (TypeElement type : types) {
            var comment =
                    environment.getDocTrees().getDocCommentTree(type);
            String sentence = comment == null ? "(no Javadoc)" :
                    comment.getFirstSentence().stream()
                            .map(Object::toString)
                            .collect(Collectors.joining()).trim();
            lines.add("- " + type.getQualifiedName() + ": " + sentence);
        }

        try {
            Files.write(output, lines, StandardCharsets.UTF_8);
            reporter.print(Diagnostic.Kind.NOTE,
                    "Wrote " + types.size() + " type(s) to " + output);
            return true;
        } catch (IOException e) {
            reporter.print(Diagnostic.Kind.ERROR,
                    "Unable to write " + output + ": " + e.getMessage());
            return false;
        }
    }
}
```

Key points explained:

1. Because the `public final` class defines no explicit constructor, Java supplies a **public no-argument constructor**, satisfying `javadoc`'s instantiation requirement.
2. `init` saves `Reporter`; a doclet run uses the tool's reporter instance.
3. `getSupportedOptions` declares **one** option `-summary-file <file>` taking one argument. `process` runs before `run` when the user supplies the option and updates the output path.
4. `getSupportedSourceVersion` returns `SourceVersion.latestSupported()`, the newest Java version supported by the running tool. If your doclet has stricter constraints, declare the exact supported version.
5. `environment.getIncludedElements()` retrieves eligible elements; the example filters by **`ElementKind.CLASS`** so only classes are emitted, excluding interfaces/records/enums.
6. `TypeElement.getQualifiedName()` gives the package-qualified name. `sorted(...)` keeps output **deterministic** rather than depending on the iteration order of `Set` returned by `javadoc`.
7. `getDocCommentTree(type)` returns the Javadoc tree if present; when absent, the code outputs `(no Javadoc)` rather than throwing a `NullPointerException`.
8. `getFirstSentence()` retrieves the comment nodes belonging to the opening sentence. The example joins `toString()` to produce a **simple summary**, not a full Markdown/HTML renderer: if comments contain inline tags or complex markup, a production doclet must traverse `DocTree` nodes and escape characters for the target format.
9. `Files.write` writes the report in UTF-8. `Reporter` reports success or failure; `run` returns a boolean so the tool knows the outcome.

The example assumes trusted projects and inputs; in real build systems, validate output paths and guard against overwriting sensitive files.

### 5.5. Compiling and Running

From the **`doclet-demo` directory** structured as shown above:

```bash
javac --release 17 -d tool-classes tools/ApiSummaryDoclet.java
javadoc -quiet -doclet tools.ApiSummaryDoclet -docletpath tool-classes -summary-file api-summary.txt --module-source-path src --module com.example.greeting
```

The first command compiles **the doclet**; it does not need a `main` method and does not require compiling the demo module to `.class` files first. In the second command:

- `-doclet tools.ApiSummaryDoclet`: specifies the doclet's fully qualified class name.
- `-docletpath tool-classes`: tells the tool where to find the doclet class and its dependencies (distinct from the path to the documented sources).
- `-summary-file api-summary.txt`: the **custom option** registered by `getSupportedOptions`.
- `--module-source-path src`: path to the module source hierarchy; here the module sits in `src/com.example.greeting`.
- `--module com.example.greeting`: selects the module to analyze.
- `-quiet`: suppresses some routine tool messages; **does not disable `Reporter`**, so diagnostics are still printed.

After a successful run, the **exact contents of `api-summary.txt`** are:

```text
# API summary
- com.example.greeting.GreetingService: Provides a greeting service.
```

You will also see a diagnostic note, for example:

```text
Note: Wrote 1 type(s) to api-summary.txt
```

That note is emitted via `Reporter` and may appear on stderr or the tool's diagnostic stream. This program was verified on OpenJDK 24: compiled cleanly with `javac --release 17`, executed `javadoc` against the module source, and produced the exact file and message shown.

**Because a custom doclet was chosen**, this invocation generates **only the text report** written by your code; it **does not generate the Standard Doclet's HTML pages**. If you need both standard HTML and a custom report, run `javadoc` twice or integrate both steps in your build system.

## 6. Custom Options via `Doclet.Option`

A custom doclet can accept `javadoc`'s built-in flags while declaring its own options via `getSupportedOptions()`. A `Doclet.Option` defines:

| Method | Role in the Example |
| --- | --- |
| `getNames()` | List of accepted option names, here `List.of("-summary-file")`; valid aliases may also be registered. |
| `getArgumentCount()` | Number of arguments consumed, here **1**. |
| `getParameters()` | Parameter placeholder shown in help output, here `<file>`. |
| `getDescription()` | Short description of what the flag does. |
| `getKind()` | Option category: `STANDARD`, `EXTENDED`, or `OTHER`. |
| `process(String, List<String>)` | Parses/records arguments; returns `true` if valid, `false` on error. |

Practical rule: **`getNames` only declares names; `process` must apply the configuration.** Flags have no effect on their own. To support multiple options, return a `Set` containing multiple `Option` objects, each with its own argument count and handler.

For inputs coming from users or CI, validate:

- That the `Path` is valid and the output location is writable; do not let untrusted input dictate arbitrary filesystem paths.
- That filename/extension fits the format, and handle existing files and overwrite policy cleanly.
- That the process has write permissions and parent directories exist.
- Clear `Diagnostic.Kind.ERROR` messages when options are malformed or files cannot be written, returning `false` from `run` on execution failure.

Never invoke `run` inside `process`: while processing options, a complete `DocletEnvironment` does not exist yet.

## 7. Moving from Classes to Modules, Packages, and API Members

The example exported only **classes** because it filtered on `ElementKind.CLASS`. When building a real API documentation generator, handle all relevant element kinds:

| Element Kind | Model Interface | Example Data |
| --- | --- | --- |
| Module | `ModuleElement` | Module name and `requires`, `exports`, `uses`, `provides` directives. |
| Package | `PackageElement` | Package name, enclosing module, package comment. |
| Class/interface/record/enum | `TypeElement` | Qualified name, modifiers, superclass, interfaces, annotations, enclosed elements. |
| Method/constructor | `ExecutableElement` | Name, parameters, return type, type parameters, thrown types. |
| Field/parameter | `VariableElement` | Name, type, and enclosing type/method. |

A proper way to traverse methods (a **non-standalone** excerpt inside `run(DocletEnvironment environment)`, given a checked `TypeElement type` and imports for `Element`, `ElementKind`):

```java
for (Element member : type.getEnclosedElements()) {
    if (member.getKind() == ElementKind.METHOD
            && environment.isIncluded(member)) {
        var comment =
                environment.getDocTrees().getDocCommentTree(member);
        String methodName = member.getSimpleName().toString();
        // Depending on your goal, check comment == null and parse the DocTree.
    }
}
```

`getIncludedElements()` supplies modules, packages, and types; **do not assume every method is already listed directly in it**. Iterate `getEnclosedElements()` and check `isIncluded(member)` to respect visibility and documentation scope rules.

For modules, `getModuleMode()` reports the configured module detail level. Meanwhile `--show-module-contents api|all`, `--show-packages exported|all`, and `--show-members ...` filter which elements enter the doclet. These govern **which elements are selected for analysis**; the custom doclet still decides **how to format them** and how to interpret Javadoc comments.

## 8. Retrieving and Processing Javadoc Comments Semantically

Javadoc comments have structured parts:

```java
/** Returns a personalized greeting.
 * @param name non-null name
 * @return greeting text
 * @throws IllegalArgumentException when name is blank
 */
public String greet(String name) {
    if (name.isBlank()) {
        throw new IllegalArgumentException("blank");
    }
    return "Hello, " + name;
}
```

`DocTrees.getDocCommentTree(element)` returns a `DocCommentTree`, from which you can read:

- `getFirstSentence()`: nodes of the opening sentence (used for summaries).
- `getBody()`: remaining body nodes of the description.
- `getBlockTags()`: `@param`, `@return`, `@throws`, `@since`, and other block tags.
- Typed nodes such as `TextTree`, `LinkTree`, `LiteralTree`, `ParamTree`, and `ReturnTree`: preserve structure so you can write a visitor and emit the target format cleanly.

When Javadoc is absent, `getDocCommentTree(...)` can return `null`. A production doclet should distinguish **missing comments** from **malformed comments**, and avoid calling `toString()` on the whole tree and treating it as valid Markdown or HTML.

When converting to HTML, Markdown, or JSON:

1. Use `DocTree` or `DocTreePath` to inspect node kinds, target element references, and text.
2. **Escape** special characters for the output format (HTML entities or JSON escaping) rather than interpolating raw Javadoc strings unsafely.
3. Resolve `{@link ...}` and `@see` via the **symbol model** and doc scope instead of guessing URLs.
4. Emit diagnostics tied to an `Element` or `DocTreePath` via `Reporter` whenever possible so authors can pinpoint the exact spot to fix.
5. Account for source language, encoding, and sentence-breaking rules; `getFirstSentence` follows locale/tool sentence segmentation rules.

**Demo limitation:** joining `getFirstSentence().stream().map(Object::toString)` is simple and works when comments are plain text. With complex inline tags, use a real visitor/renderer for accurate Markdown output.

## 9. How `Doclet` Differs from Standard Doclet and `Taglet`

| Need | Approach |
| --- | --- |
| Need standard API HTML | Run default `javadoc` (**Standard Doclet**); no custom Doclet needed. |
| Need custom rendering for **one custom tag** inside default HTML | Look into `jdk.javadoc.doclet.Taglet` and register it with the Standard Doclet. |
| Need to **replace the entire output format** with JSON, Markdown, or a report | Implement `Doclet` and run `javadoc -doclet ...`. |
| Need to validate Javadoc quality without generating HTML | A custom doclet can inspect elements, emit diagnostics, and return `false` on policy violations. |
| Need to decompile or transform compiled bytecode | A doclet is not a bytecode tool; use an appropriate bytecode API/tool instead. |

The key distinction is that a **Taglet extends how the Standard Doclet renders a single tag**, whereas a **Doclet controls the entire output and generation pipeline**. Do not write a custom Doclet that re-implements all of Standard Doclet's HTML, cross-linking, search, and indexing when all you want is one custom tag.

## 10. Integrating with Builds and Tests

In CI or build scripts, organize execution in stages:

```text
javac compile custom doclet
          ↓
javadoc -doclet <FQN> -docletpath <classes-or-jar> ...
          ↓
read/verify generated artifact
          ↓
publish only if success and checks pass
```

Practical guidelines:

- **Pin the JDK version** used to compile and run `javadoc`. `getSupportedSourceVersion()` reflects the running tool; for reproducible output, lock and verify the JDK version in CI.
- **Sort elements before writing.** Many methods return `Set`; iteration order is not a stable serialization guarantee. Sort by qualified name, for instance.
- **Test against a minimal source fixture.** Create a module with one documented class, one undocumented class, a method with `@param`, and custom tags; verify both outputs and diagnostics.
- **Do not equate exit code 0 with data quality.** Also verify output file existence, encoding, element counts, absence of out-of-scope elements, and protection against unintended overwrites.
- **Restrict the custom doclet's execution environment.** A doclet is **Java code that can write files and run operations with the privileges of the `javadoc` process**. Run only trusted doclets and constrain input/output paths in CI.
- **Preserve comment semantics:** if output contains links, HTML/Markdown, or external API references, apply consistent escaping and resolution rules.
- **Separate tool output from diagnostics.** `Reporter` is for notes/warnings/errors; dedicated output files hold the structured content for downstream consumers.

If a project migrates from non-modular Java to Java modules, re-check `--module-source-path`, `--module`, `--module-path`, and `exports`. A `module-info.java` placed in the wrong directory structure can prevent `javadoc` from finding the module even when the Java files inside compile cleanly.

## 11. Common Mistakes and Solutions

| Error or Misconception | Cause and Solution |
| --- | --- |
| `javadoc: error - Cannot find doclet class ...` | Wrong FQN, `-docletpath` does not point to the `.class` dir or JAR, or compiled directory structure does not match the package. |
| `ClassNotFoundException` / `NoClassDefFoundError` | Missing doclet class or dependency on `-docletpath`. Check packaging and classpath entries. |
| `module not found` | `--module-source-path` does not match layout, module name on CLI differs from `module-info.java`, or missing module dependency. |
| Custom doclet runs but produces no HTML files | With `-doclet`, your doclet owns all output. If it writes only a text file, no standard HTML is generated. |
| `getIncludedElements()` has no methods | It holds modules/packages/types; iterate `getEnclosedElements()` and check `isIncluded(member)`. |
| `getDocCommentTree(type) == null` | Element lacks Javadoc or source comment is missing; always check for `null` first. |
| Comments with `{@link}` print raw tag syntax | `toString()` is not a full renderer; use a `DocTree` visitor and resolve references. |
| `-summary-file` is unrecognized | Doclet forgot to register the `Option`, or declared name differs from the CLI flag. |
| `getSupportedOptions()` returns the option yet path has no effect | `process` only runs what you code; store the parsed value and use it inside `run`. |
| `run` throws `IOException` | Output directory missing or read-only; report error via `Reporter`, handle failure cleanly, and do not report success. |
| Output changes between runs on identical sources | Iterating an unsorted `Set`, differing JDK/locale/selection flags, or timestamps; lock settings and sort deterministically. |
| Summary misses a package's public API | `exports`, `--show-*` rules, visibility, or `isIncluded` filtered differently than expected; check module directives and options. |

A systematic debugging approach starts with a tiny module and one class like the demo, confirms `javadoc` locates `-docletpath` and sources, and then expands step by step: classes → methods → module directives → links and metadata. That quickly isolates whether a bug belongs to **element selection**, **comment parsing**, or **output writing**.

## 12. Knowledge Check

**Question 1.** You want to export a list of all public classes in a module to a text file without generating standard HTML. Should you write a custom `Doclet`? **Yes**. Use `DocletEnvironment` to retrieve included types and write your own output format. The example uses `ElementKind.CLASS` and qualified names.

**Question 2.** To inspect `@param` tags on every method, is iterating `getIncludedElements()` enough? **No**. You must iterate the members of each `TypeElement`, apply `isIncluded`, and then read `DocCommentTree` and its block tags.

**Question 3.** Why might `-summary-file` be accepted via `getSupportedOptions()` yet have no effect on output? **Because** an `Option` only declares names and argument counts; your code in `process` and `run` must store and apply the value.

**Question 4.** If your report needs full Markdown with resolved `{@link}` references and code snippets, is concatenating `DocTree.toString()` enough? **No**. You need to inspect `DocTree` node types, resolve links, handle escaping/formatting, and test the output.

**Question 5.** Is a custom doclet an extension of the compiler or of `javadoc`? **Of the `javadoc` tool**. It shares language-model APIs with the compiler, yet runs inside the doclet lifecycle to produce documentation.

## Applicable Official References

- Oracle Java SE 26 — [Package `jdk.javadoc.doclet`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/package-summary.html): Doclet API scope, selected/specified/included terms, and element selection.
- Oracle Java SE 26 — [Interface `Doclet`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/Doclet.html): constructor, lifecycle, five methods, and `run`.
- Oracle Java SE 26 — [`Doclet.Option`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/Doclet.Option.html): accepting and processing custom options.
- Oracle Java SE 26 — [`DocletEnvironment`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/DocletEnvironment.html): module/package/type elements, `DocTrees`, `isIncluded`, and model utilities.
- Oracle Java SE 26 — [`Reporter`](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.javadoc/jdk/javadoc/doclet/Reporter.html): emitting diagnostics anchored to source elements.
- Oracle Java SE 26 — [The `javadoc` Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javadoc.html): `-doclet`, `-docletpath`, `--module-source-path`, `--module`, and Java source parsing.

**Key takeaway:** `jdk.javadoc.doclet.Doclet` is the standard extension point since **Java 9** for replacing `javadoc`'s output stage. `DocletEnvironment` supplies the module/package/type model and `DocTrees` for reading Javadoc; `Doclet.Option` handles configuration; `Reporter` emits diagnostics; and `run` writes the result. When you only need default HTML or one custom tag, rely on the Standard Doclet's built-in extension features instead of rewriting an entire doc generator.
