# Verifying That Analysis, Formatting, and Testing Tools Understand New Java Syntax

## 1. Why Can Valid Java Code Still Cause Tooling Failures?

When upgrading the Java language version or introducing a new construct into a project, situations like these can occur:

- `javac` from a newer JDK **compiles cleanly**, yet a static analysis tool reports `unexpected token`.
- The IDE underlines `record`, `switch` expressions, or pattern matching in red, even though the command-line build succeeds.
- The formatter refuses to parse a file or **alters the content of a text block** when re-indenting.
- A syntax analysis tool scans the file yet **misses** a new AST node kind, rendering rule checks unreliable.
- Unit tests still pass because old code runs, while files using new syntax are not actually compiled by the active build configuration.
- CI uses a different JDK than a developer's machine: code formatted on one machine fails to compile on another runner.
- The parser understands the syntax, yet **name resolution, type checking, module access**, or runtime execution later uncovers an error.

The issue is not simply "which Java version?" Each component has **its own language support level**: compiler, parser/AST, static analyzer, formatter, IDE, build plugin, and runtime.

**Lesson goal:** establish a workflow to verify that a tool genuinely **recognizes new syntax, preserves program semantics, and tests it properly**, rather than seeing a file saved cleanly and assuming all tools support it.

**Version scope:** the content uses APIs currently maintained in Java SE 17/25/26 documentation. Examples run on **Java 17+**, without relying on obsolete preview APIs. For syntax newer than Java 17, select a compatible JDK and tool version; do not confuse the source language version with the JDK version running the tool.

## 2. Three Levels That Must Be Verified Independently

A tool operating on Java code can "support syntax" at multiple levels that must not be conflated.

| Level | Question to Answer | Typical Check |
| --- | --- | --- |
| **Lexical and Syntactic** | Can the tool tokenize/parse the file and build the right AST nodes? | Parse fixture, count `Tree.Kind`, zero error diagnostics/`ERRONEOUS` |
| **Semantic / Type Checking** | Are names, types, scopes, control flow, and access rules valid? | `javac --release ...`, `JavacTask.analyze()`, intentional error tests |
| **Runtime Behavior** | Does the program preserve its behavior after analysis/formatting? | Run tests, compare outputs, edge cases, and whitespace-sensitive data |

A static analyzer also has a fourth level: **analysis rules** must actively recognize the new nodes. A parser may produce `SWITCH_EXPRESSION` properly, yet a rule looking only for `SWITCH` statements will **skip** switch expressions. Thus "parses without error" is not enough to prove the tool checks logic or enforces quality.

Another example: a formatter might preserve the AST for ordinary nodes, yet if it **shifts indentation inside a Java text block** improperly, the runtime `String` value can change. Therefore "no formatting error" must be paired with **behavioral testing**.

### What Is and Is Not in the Syntax Tree (AST)?

In the `jdk.compiler` module, `com.sun.source.tree` provides interfaces describing the **abstract syntax tree (AST)** of Java source. Examples include:

- `CompilationUnitTree`: a compilation unit / file.
- `ClassTree`: class, interface, enum, or record depending on `Tree.Kind`.
- `MethodTree`, `VariableTree`: declarations.
- `SwitchTree`: switch statement.
- `SwitchExpressionTree`: value-returning switch **expression**.
- `YieldTree`: `yield` supplying a value from a switch expression branch.
- `BindingPatternTree`: binding pattern such as `obj instanceof String s`.
- `LiteralTree`: literals, including string literals.

**An AST is not a character-for-character copy of source code.** Comments, line breaks, spacing positions, and full token layout are not necessarily modeled as separate nodes. Consequently, a tool that edits or formats code while preserving comments and whitespace may also need a **token stream, source positions, raw source text, or a concrete syntax tree**, rather than calling `Tree.toString()` and expecting everything intact.

## 3. Stable Java Constructs to Include in a Fixture Suite

For a module covering Java 14, several constructs have important historical links:

| Feature | Official Stabilized Version | Source Cue | Compiler Tree API Indicator |
| --- | --- | --- | --- |
| Switch expressions | **JDK 14**, JEP 361 | `var x = switch (n) { ... };` | `Tree.Kind.SWITCH_EXPRESSION` |
| `yield` in switch expressions | Same as switch expression, JDK 14 | `yield value;` | `Tree.Kind.YIELD` |
| Text blocks | **JDK 15**, JEP 378 | Opening/closing `"""` with multiline content | `LiteralTree` with `Tree.Kind.STRING_LITERAL`; **no separate kind guaranteeing text-block origin** |
| Records | **JDK 16**, JEP 395 | `record Point(int x, int y) {}` | `ClassTree` with `Tree.Kind.RECORD` |
| Pattern matching for `instanceof` | **JDK 16**, JEP 394 | `obj instanceof String s` | `Tree.Kind.BINDING_PATTERN` |
| Sealed classes | **JDK 17**, JEP 409 | `sealed interface ... permits ...` | `ClassTree`/`ModifiersTree`; inspect modifiers/permits rather than a separate `SEALED` kind |
| Record patterns and pattern matching for switch | **JDK 21**, JEP 440/441 | Record deconstruction or `case String s ->` | Pattern/case nodes in the corresponding API version |

**Do not treat Java 14 preview syntax as if it were official Java 14 syntax.** Text blocks, records, and several pattern features went through preview stages before being finalized in later Java releases. For modern projects, select the **minimum stable release actually containing each feature** and pass the corresponding `--release`.

For instance, code combining switch expressions + text blocks + records + pattern `instanceof` should be compiled with **`--release 17`** (or an appropriate higher level), **not** `--release 14` without changing the source.

**Warning about `Tree.Kind`:** AST enum constants also have their own `@since` history. For example, `SWITCH_EXPRESSION` and `YIELD` date from JDK 14; `RECORD` and `BINDING_PATTERN` from JDK 16. If a plugin is compiled against an older API version, it cannot directly reference enum constants absent in that version. Supporting newer Java requires updating the **JDK/compiler API the plugin targets and runs on**, not merely toggling a UI option.

## 4. Setting Up a Reference Source Fixture

A fixture should be small yet exercise the **exact** constructs under test:

- Use a single Java file whose name matches its public class.
- Target a specific Java version, e.g., **`--release 17`**.
- Include at least one switch expression and one `yield` branch.
- Include a `record` and a binding pattern for `instanceof`.
- Include a text block whose exact value is verified at runtime.
- Include a **valid compilation case** and an **intentional compilation failure** at a lower language level.
- Keep unrelated dependencies out of the fixture to avoid classpath noise.

Create **`SyntaxFixture.java`**:

~~~java
public class SyntaxFixture {
    record Point(int x, int y) {}

    static String classify(Object obj) {
        if (obj instanceof Point p && p.x() > 0) {
            return switch (p.y()) {
                case 0 -> "zero";
                default -> {
                    yield """
                            positive
                            """;
                }
            };
        }
        return "other";
    }

    public static void main(String[] args) {
        System.out.println("zero=" + classify(new Point(2, 0)));
        System.out.println("otherCase=" +
                classify(new Point(2, 3)).replace("\n", "\\n"));
        System.out.println("fallback=" + classify("not a point"));
    }
}
~~~

Run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 SyntaxFixture.java
java SyntaxFixture
~~~

**Verified stdout targeting Java 17:**

~~~text
zero=zero
otherCase=positive\n
fallback=other
~~~

Explanation:

1. `record Point` forces the parser to recognize record declarations.
2. `obj instanceof Point p` exercises binding patterns, where `p` is in scope when the condition holds.
3. `switch (p.y())` sits on the right-hand side of `return`, making it a **switch expression** rather than a switch statement.
4. `default -> { yield ...; }` contains a **`YieldTree`**, not a `ReturnTree`.
5. The text block yields the String `"positive\n"` with a trailing newline. `replace("\n", "\\n")` simply prints two characters (`\` and `n`) to stdout instead of a literal line break.
6. Testing value 0, value 3, and a non-matching object exercises the main paths.

**Scope of claim:** this program compiled and ran in a JDK 24 environment using `javac --release 17`. It does not claim every formatter/linter on the Internet handles this file; each tool needs its own verification.

## 5. Inspecting the AST with `ToolProvider`, `JavacTask`, and `TreePathScanner`

Java SE / JDK provides useful built-in APIs without needing external parser libraries for basic checks:

- `javax.tools.ToolProvider.getSystemJavaCompiler()` locates the system Java compiler. Returns **`null`** if the runtime omits the compiler (e.g., a custom runtime image without the `jdk.compiler` module).
- `javax.tools.JavaCompiler` and `StandardJavaFileManager` configure compiler tasks and source file lists.
- `javax.tools.DiagnosticCollector` captures error/warning diagnostics, distinguishing "parsed an AST" from "valid source."
- `com.sun.source.util.JavacTask` runs `parse()` and `analyze()`.
- `com.sun.source.util.TreePathScanner` traverses nodes while maintaining the tree path.
- `Tree.Kind` identifies switch expression, yield, record, binding pattern nodes, etc.
- `Trees.instance(task).getSourcePositions()` paired with `CompilationUnitTree.getLineMap()` finds node positions in the source file.

This is the **JDK-documented Compiler Tree API**, distinct from importing internal `com.sun.tools.javac.*` packages that are not public Java SE APIs.

Create **`AstSyntaxCheck.java`** alongside `SyntaxFixture.java`:

~~~java
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.Tree;
import com.sun.source.tree.LiteralTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import java.nio.file.Path;
import java.util.EnumMap;
import java.util.Map;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class AstSyntaxCheck {
    public static void main(String[] args) throws Exception {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Need JDK with jdk.compiler");
        }

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();

        try (StandardJavaFileManager files =
                     compiler.getStandardFileManager(diagnostics, null, null)) {
            var javaFileObjects =
                    files.getJavaFileObjects(Path.of(args[0]));

            JavacTask task = (JavacTask) compiler.getTask(
                    null, files, diagnostics,
                    java.util.List.of("--release", "17", "-proc:none"),
                    null, javaFileObjects);

            var units = task.parse();
            Map<Tree.Kind, Integer> counts =
                    new EnumMap<>(Tree.Kind.class);
            int[] textBlockValueHits = {0};
            long[] recordLine = {-1};
            Trees trees = Trees.instance(task);

            for (CompilationUnitTree unit : units) {
                new TreePathScanner<Void, Void>() {
                    @Override
                    public Void scan(Tree tree, Void unused) {
                        if (tree != null) {
                            counts.merge(tree.getKind(), 1, Integer::sum);
                            if (tree.getKind() == Tree.Kind.RECORD) {
                                long start = trees.getSourcePositions()
                                        .getStartPosition(unit, tree);
                                recordLine[0] =
                                        unit.getLineMap().getLineNumber(start);
                            }
                        }
                        return super.scan(tree, unused);
                    }

                    @Override
                    public Void visitLiteral(
                            LiteralTree literal, Void unused) {
                        if ("positive\n".equals(literal.getValue())) {
                            textBlockValueHits[0]++;
                        }
                        return super.visitLiteral(literal, unused);
                    }
                }.scan(unit, null);
            }

            task.analyze();

            long errors = diagnostics.getDiagnostics().stream()
                    .filter(d -> d.getKind() == Diagnostic.Kind.ERROR)
                    .count();

            System.out.println("compilerErrors=" + errors);
            System.out.println("switchExpressions=" +
                    counts.getOrDefault(Tree.Kind.SWITCH_EXPRESSION, 0));
            System.out.println("yieldNodes=" +
                    counts.getOrDefault(Tree.Kind.YIELD, 0));
            System.out.println("recordNodes=" +
                    counts.getOrDefault(Tree.Kind.RECORD, 0));
            System.out.println("bindingPatterns=" +
                    counts.getOrDefault(Tree.Kind.BINDING_PATTERN, 0));
            System.out.println("textBlockLiteralValueFound=" +
                    (textBlockValueHits[0] == 1));
            System.out.println("recordLinePositive=" +
                    (recordLine[0] > 0));
            System.out.println("erroneousNodes=" +
                    counts.getOrDefault(Tree.Kind.ERRONEOUS, 0));

            if (errors != 0 || recordLine[0] < 1 ||
                counts.getOrDefault(Tree.Kind.SWITCH_EXPRESSION, 0) != 1 ||
                counts.getOrDefault(Tree.Kind.YIELD, 0) != 1 ||
                counts.getOrDefault(Tree.Kind.RECORD, 0) != 1 ||
                counts.getOrDefault(Tree.Kind.BINDING_PATTERN, 0) != 1 ||
                counts.getOrDefault(Tree.Kind.ERRONEOUS, 0) != 0 ||
                textBlockValueHits[0] != 1) {
                throw new AssertionError("AST feature recognition mismatch");
            }
        }
    }
}
~~~

Compile the analyzer and fixture in the same directory:

~~~bash
javac --release 17 -encoding UTF-8 SyntaxFixture.java AstSyntaxCheck.java
java AstSyntaxCheck SyntaxFixture.java
~~~

**Verified stdout:**

~~~text
compilerErrors=0
switchExpressions=1
yieldNodes=1
recordNodes=1
bindingPatterns=1
textBlockLiteralValueFound=true
recordLinePositive=true
erroneousNodes=0
~~~

### Explaining the Checks

- **`compilerErrors=0`:** `task.analyze()` was invoked after `parse()`, rather than only walking a half-checked syntax tree. Name-resolution and type-checking errors are also captured in diagnostics.
- **`switchExpressions=1`:** the parser must emit **`Tree.Kind.SWITCH_EXPRESSION`** in value-returning positions, not confuse it with a `SWITCH` statement.
- **`yieldNodes=1`:** the scanner recognizes `yield` distinctly without conflating it with `return` or `break`.
- **`recordNodes=1`:** `record Point` is represented as a `ClassTree` with kind `RECORD`, not an ordinary class.
- **`bindingPatterns=1`:** `instanceof Point p` creates a binding pattern node, not merely an old-style `instanceof` expression.
- **`textBlockLiteralValueFound=true`:** `LiteralTree.getValue()` holds the processed `String` value (including newline). A text block is **still treated by the AST as a string literal**, so you cannot rely on `Tree.Kind.STRING_LITERAL` alone to assert triple-quote syntax in source.
- **`recordLinePositive=true`:** the source positions API finds the start offset of the record declaration and a positive line number. This lets linters or tools attach diagnostics to real positions.
- **`erroneousNodes=0`:** no `Tree.Kind.ERRONEOUS` nodes were encountered. Combined with `compilerErrors=0`, this is a useful sanity check, though **insufficient to prove the absence of runtime or logic bugs**.

**Note on `-proc:none`:** in this example, the task disables annotation processing to check the fixture's AST without external processors. In real builds, annotation processors may themselves need testing; do not disable them in production builds just because this example passes `-proc:none`.

### Limitations of AST Checks

- Counting nodes does not prove a security or quality rule **actually inspected that branch**.
- `Tree.Kind` describes **structure**, not all comments, whitespace, or textual layout.
- `getSourcePositions()` can return **`-1`** if a node's position is unavailable. Robust tools handle that rather than assuming positive offsets.
- An AST visitor overriding only `visitSwitch(...)` **will not** automatically handle `visitSwitchExpression(...)`; check the scanner API and test both.
- Tree APIs can add new node types across JDK releases; plugins should cover new kinds and fall back safely rather than silently skipping them while reporting "all checks passed."

## 6. Verifying Language-Level Enforcement with Negative Tests

A newer JDK may parse modern source by default, yet **your product might only support an older Java target**. You must verify that the compiler actually enforces the configured version.

Using `TextBlockIndentDemo.java` from Section 8 (which uses text blocks, standard since Java 15), run:

~~~bash
javac --release 17 -encoding UTF-8 TextBlockIndentDemo.java
~~~

This succeeds because text blocks arrived in Java 15 and target Java 17 supports them.

Running the same source with:

~~~bash
javac --release 14 -encoding UTF-8 TextBlockIndentDemo.java
~~~

**must fail**. On the tested JDK 24, the compiler emits an error that text blocks are not supported in `-source 14`. That does not mean the program is broken on Java 17; it proves the **negative test** catches version mismatches as designed.

Negative checks can be automated in CI scripts:

~~~text
Compile with supported release 17   => expected PASS
Compile same new-syntax source with release 14 => expected FAIL
~~~

Do not rely on matching an exact diagnostic sentence across all JDKs: compiler messages vary by version, locale, and vendor. In CI, check for a **non-zero exit code** and verify the error category relates to a version mismatch rather than doing byte-for-byte stderr matching.

### Why Use `--release` Instead of Only `--source`/`--target`?

`--release 17` controls:

- Source syntax belonging to Java 17.
- Target class file version during compilation.
- Public Java SE APIs available in that target release.

Passing only `--source 17 -target 17` while letting a newer JDK's APIs leak onto the compilation classpath can allow code to call new APIs **absent in Java 17** and still compile; at runtime on Java 17 it will fail. Thus, the default for projects built on a newer JDK while targeting an older runtime is the appropriate **`--release`**.

With Maven, configure:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

This XML is a **`pom.xml` excerpt**, not a complete Maven file. With Gradle, configure Java toolchains / compile release according to your Gradle version and verify in CI. Do not set an IDE language level in isolation and assume the whole toolchain honors it.

**Preview features:** if a project intentionally experiments with a preview feature on **the specific JDK in use**, consult `javac --enable-preview` documentation with matching source/release flags and test accordingly. Do not take Java 14 preview syntax and apply legacy preview flags to Java 17 or JDK 25 as general practice. This lesson focuses on stabilized features to avoid unnecessary preview requirements.

## 7. Testing Formatters: More Than Checking Whitespace Tweaks

A **formatter** reads source code and emits formatted code following style rules. Example: **google-java-format**, published by Google. According to its documentation, the tool uses **`jdk.compiler` to parse Java**, so the JVM running the formatter must support the source file's newer Java syntax. Current project guidance requires **JDK 21+ to run modern releases of the formatter**, and in practice you must run a JDK **at least as high as the source language version being formatted**, paired with a formatter version supporting that syntax.

Reference command once you have `google-java-format-all-deps.jar`:

~~~bash
java -jar google-java-format-all-deps.jar --dry-run --set-exit-if-changed SyntaxFixture.java
~~~

This is a **reference integration command from the formatter's README**, **not a command executed during this lesson**: the test environment used only the JDK without an external formatter JAR supplied. Install and pin the exact version, check the formatter's required Java runtime, and consult `--help` for your version.

Flags:

- `--dry-run`: checks formatting without modifying files.
- `--set-exit-if-changed`: reflects formatting differences in the exit code, useful for CI.
- Use `--replace` only when **you actually want to rewrite source files**, not for read-only checks.
- Pin the formatter version in your build so IDEs and CI do not fight over formatting algorithm changes.

### A Solid Formatter Check Must Pass at Least Five Tests

1. **Parses the syntax:** pass `SyntaxFixture.java` to the formatter; no `unsupported syntax` errors or crashes.
2. **Formatted output compiles:** formatted source still compiles with `javac --release 17`.
3. **Runtime output stays identical:** `zero=zero`, `otherCase=positive\n`, and `fallback=other` remain unchanged.
4. **Idempotence:** running the formatter a second time makes no further changes, i.e., `F(F(source)) == F(source)` byte-for-byte. If every run keeps editing lines, builds become unstable.
5. **No loss of important source data:** comments, Javadoc, literal values, escapes, line continuations, text blocks, annotations, license headers, and code positions stay intact.

A cleaner diff **is not enough proof** of program equivalence. Formatters may reorder imports (in some modes) or affect commented/annotated code. Review diffs after formatting files with new syntax rather than blindly accepting large changes because the tool reported "format passed."

### The Special Text Block Problem

In text blocks, **indentation** can change **string values** because Java strips *incidental whitespace* based on the positions of the closing `"""` delimiter and content lines. If a formatter shifts a content line without preserving the relative indentation relationship, the runtime `String` can change.

A short runnable test in the next section demonstrates this difference. This does not imply every formatter has a bug, but rather **why semantic preservation must be tested** instead of trusting formatting diffs alone.

## 8. Java 17+ Example 3: One Space Can Change a Text Block's Value

Create **`TextBlockIndentDemo.java`**:

~~~java
public class TextBlockIndentDemo {
    public static void main(String[] args) {
        String original = """
                x
                """;
        String shiftedContent = """
                 x
                """;

        System.out.println("original=" +
                original.replace(" ", "_").replace("\n", "\\n"));
        System.out.println("shifted=" +
                shiftedContent.replace(" ", "_").replace("\n", "\\n"));
        System.out.println("sameValue=" +
                original.equals(shiftedContent));
    }
}
~~~

Run:

~~~bash
javac --release 17 -encoding UTF-8 TextBlockIndentDemo.java
java TextBlockIndentDemo
~~~

**Verified stdout:**

~~~text
original=x\n
shifted=_x\n
sameValue=false
~~~

There is only **one extra space before `x`** on the second content line. The closing delimiter line stayed in place, so when Java strips common leading indentation:

- `original` receives `"x\n"`.
- `shiftedContent` receives `" x\n"` (with a leading space).
- The two strings differ; the demo replaces spaces with `_` when printing so the difference is clearly visible.

These are **two syntactically valid literals**. A formatter altering layout this way without preserving meaning cannot be proven safe merely by running a parser.

For sources containing JSON, SQL, or templates in text blocks, whitespace changes can break outputs, checksums, snapshots, query semantics, or protocols. When upgrading a formatter, add **exact string content tests** and test sites where text blocks are used.

**AST point to remember:** both strings in the example have node kind `STRING_LITERAL`. If a verification tool only **counts `STRING_LITERAL` nodes**, both versions look identical, whereas `LiteralTree.getValue()` and runtime execution reveal different values. Thus comparing raw AST shapes or node counts cannot replace semantic value tests.

## 9. Static Analyzers and Linters: Grammar Support Differs from Rule Support

**Parser:** reads Java syntax structure.  
**Linter:** applies rules for style, structure, naming, complexity, or code smells.  
**Semantic analyzer:** needs type resolution/symbols to catch deeper issues.

A tool like **Checkstyle** uses its own parser with a suite of style rules. Current project documentation states that **Checkstyle 14.x runs on Java 21+** and supports parsing language features **up to Java 25**; preview feature support may vary. This clearly illustrates that:

- **The Java version running the linter** and **the Java syntax the linter understands** are not necessarily the same version.
- A given linter version can understand syntax up to a specific level even if the JVM running it is newer.
- You cannot assume Checkstyle 14.x automatically understands **every** feature added after Java 25; consult the tool's release notes.
- Beyond grammar support, you must verify that **rules** handle new AST nodes properly.

**How to verify a linter in a project:**

1. Identify the pinned linter version and the Java runtime executing it.
2. Check the "Supported Java Language Version" table or release notes for that **exact pinned version**.
3. Run the linter on fixtures containing your active syntax; fail on parse errors.
4. Create **positive rule tests** with intentional violations to confirm the rule triggers on the new construct.
5. Create **negative rule tests** with valid code to avoid false positives on records, switch expressions, or pattern variables.
6. Log results in CI and keep linter versions pinned; upgrade on a dedicated branch when adopting newer syntax.

### Example of a Rule Silently Skipping Without a Parse Error

A legacy rule checks only:

~~~java
if (tree.getKind() == Tree.Kind.SWITCH) {
    // Check number of branches in switch statement.
}
~~~

This is **illustrative code**, not a complete program. When encountering:

~~~java
int label = switch (code) {
    case 1 -> 10;
    default -> 20;
};
~~~

the node has kind **`SWITCH_EXPRESSION`**, not `SWITCH`. If the rule is supposed to inspect both statements and expressions without an updated visitor, it **silently skips** the node without emitting any parse error.

A more general check:

~~~java
Tree.Kind kind = tree.getKind();
if (kind == Tree.Kind.SWITCH ||
        kind == Tree.Kind.SWITCH_EXPRESSION) {
    // Rule handles both forms of switch;
    // still must distinguish expression branches, yield, and control-flow rules.
}
~~~

That snippet only outlines **rule-authoring direction**; it does not prove the visitor handles every `case` and `yield` properly. You need tests for each switch style: classic statements, arrow expressions, block branches with `yield`, default/exhaustiveness, and pattern cases when supported by the language version.

### The IDE Must Also Be Treated as a Distinct Tool

When the terminal runs `javac --release 17` cleanly yet the IDE still underlines errors:

- Check **Project SDK**, **module SDK**, **language level**, and **build tool JVM**.
- Verify whether the IDE's parser/indexer version supports the Java syntax in use.
- Verify Maven/Gradle compiler targets align with IDE settings.
- Refresh the project model or invalidate caches **only after** verifying settings, rather than treating "clear caches" as a substitute for upgrading the IDE.
- Treat the CLI compiler as the **reliable baseline**, then inspect IDE linting, formatting, and plugins separately.

## 10. Required Testing Matrix for New Syntax

A helpful checklist when changing Java language levels:

| Test Type | Input | Expected Outcome |
| --- | --- | --- |
| **Positive compile** | Source with new syntax, supported `--release` | Compiles cleanly |
| **Negative compile** | Same source with `--release` lacking support | Compilation fails with appropriate version error |
| **AST recognition** | Fixture with switch/record/pattern | Expected node kinds, zero error diagnostics |
| **Semantic analyze** | Valid source with complete symbols/types | Zero errors after `analyze()` |
| **Rule detects violation** | New source with an intentional linter violation | Linter reports violation without skipping |
| **Rule accepts valid** | New source with no rule violations | Linter emits no false positives |
| **Formatter parse** | Fixture covering target syntax | No crashes / unsupported grammar |
| **Formatter compile** | Formatted source | Matching `javac --release` passes |
| **Formatter idempotent** | Formatting output a second time | Zero additional changes |
| **Semantic preservation** | Code before/after formatting | Identical tests, string values, and data |
| **Runtime tests** | Switch branches, patterns, text blocks | Correct stdout and behavior |
| **Build reproducibility** | CI runner with pinned versions | Identical source/artifacts/test results per contract |
| **Multi-JDK matrix** | JDK versions on the project's support list | Passes on real runtimes for target versions |

Testing **both directions** is essential:

- Valid new syntax must be accepted **when it is valid**.
- Invalid syntax, rule violations, or wrong language-level usage must be rejected **when they ought to be rejected**.

If a linter always prints "0 warnings" because it skipped files using new syntax, there is no proof it understands the code. Verify scanned file counts or include intentionally violating fixtures in the test suite.

## 11. Choosing Compilers, Formatters, and Analyzers: Do Not Measure Versions with One Number

A Java 17 project can simultaneously involve:

- JDK 24 or JDK 25 **to run the build**;
- compiler target **`--release 17`**;
- a modern formatter requiring **JDK 21+ to execute**;
- a linter supporting Java grammar up to **Java 25**;
- production runtime running **Java 17**;
- an IDE configured with **JDK 26** while keeping the project language level at **Java 17**.

Each combination is valid if **properly configured and tested**, yet you cannot say "the project uses Java 17 so every tool runs Java 17" or "JDK 26 on the machine turns source into Java 26 syntax."

To stay aligned, document at least the following in build docs:

~~~text
Project language release: 17
Compiler JDK on CI: a supported JDK providing --release 17
Application runtime: Java 17+ per project support policy
Formatter: pinned tool version + required runtime JDK
Linter/analyzer: pinned version + grammar support + required runtime JDK
IDE language level: 17
Preview language features: disabled unless explicitly approved
~~~

This list is a **descriptive template**, not a configuration file for any specific build system.

**Separating meanings of "version":**

- **Language feature support**: does the parser understand the required grammar?
- **Runtime compatibility**: do class files and APIs run on production Java?
- **Tool runtime requirement**: which JRE/JDK does the formatter/linter need just to launch?
- **Compiler API compatibility**: which JDK version's nodes and methods does a `jdk.compiler`-based tool rely on?
- **Rule coverage**: once the parser understands it, do the rules analyze the nodes properly?

Checking only one `java -version` line leaves the other four questions unanswered.

## 12. Sample CI Workflow for Stable Java Syntax

This is a conceptual workflow; exact task names differ across Maven/Gradle/CI systems:

~~~text
Resolve toolchain:
  pin JDK/compiler and formatter/linter versions
        |
        v
Compile source at configured --release
        |
        v
Parse + analyze syntax fixtures
        |
        v
Format check (dry-run only)
        |
        v
Static analysis + positive/negative rule tests
        |
        v
Run unit/integration tests, exact text-block values
        |
        v
Optionally test runtime on supported JDK matrix
        |
        v
Package / publish if all gates pass
~~~

A basic set of commands can be run locally:

~~~bash
javac --release 17 -encoding UTF-8 SyntaxFixture.java AstSyntaxCheck.java TextBlockIndentDemo.java
java SyntaxFixture
java AstSyntaxCheck SyntaxFixture.java
java TextBlockIndentDemo
~~~

These commands were verified to compile and run in a JDK 24 environment targeting Java 17. Third-party format-checks and linters were not executed in this environment, as they require a project's specific binary and pinned version.

If using Maven/Gradle:

- Configure `--release 17` through compiler plugins/toolchains.
- Place syntax fixtures and AST checks into test sources or custom verification tasks.
- Start CI with a **non-mutating format check** command.
- Run static analysis after verifying the tool supports the syntax.
- Run tests against built artifacts, not only IDE-cached compiled files.
- Enforce fail-fast per stage: a formatter parse error must not turn into "format check skipped," and a linter crash must not turn into "0 violations."
- Monitor diagnostic summaries: how many files were scanned, which rules ran, and whether any source directories were excluded.

### Considerations When Using Annotation Processors

Some tools generate source code during builds. If fixtures include only hand-written files, parser/linter failures on generated code can go unnoticed. Clarify source sets:

- `src/main/java` and `src/test/java`.
- `module-info.java` if the project is modular.
- Generated Java sources produced by annotation processors, if shipped/checked.
- Multi-release JAR sources per language level, if the project uses them.
- Scripts, snippets, or source fragments compiled by IDEs/tools under separate rules.

Do not blindly force a formatter over generated code without a policy, yet **explicitly define** which parts tools must check and why.

## 13. Diagnosing Failures: How Parser, Analyzer, Formatter, and Tests Differ

| Symptom | Where to Check First | Likely Cause |
| --- | --- | --- |
| `javac` reports `records are not supported in -source 14` | Compiler `--release` target | Java 14 did not have stable records |
| Formatter reports unexpected token on `record` | Formatter version, JDK running tool | Tool's parser lacks record support |
| Checkstyle fails parsing `yield` | Language support and Checkstyle config/version | Grammar/rule version mismatch |
| AST scanner counts `switchExpressions=0` despite fixture having one | Visitor/AST API and scanned fixture | Rule checks only `SWITCH` or scanned wrong file |
| Parses cleanly, `analyze()` reports symbol error | Classpath/module path and type rules | Missing dependency, visibility, or type error |
| Formatter finishes, yet text block differs | Diff / `LiteralTree.getValue()` | Whitespace/escapes altered |
| Compiles cleanly, yet fails on Java 17 CI | `--release` and actual runtime JDK | Used APIs/bytecode beyond target or untested runtime |
| IDE shows red squiggles while CLI passes | IDE language level / plugin cache | Tooling config mismatch or outdated parser |
| Linter reports 0 yet intentional violation passes | Source inclusion / rule config | File or rule was not executed |
| AST has `ERRONEOUS` yet tool reports success | Diagnostic checking logic | Tool checked node counts without inspecting errors |

Troubleshooting should start with **minimal evidence**:

1. Identify the **JDK running the compiler** and the **JDK running the formatter/linter**.
2. Isolate a short fixture containing the exact failing syntax.
3. Run `javac --release R` as the baseline.
4. Run the parser/analyzer/linter on **the exact same file** and capture the error message.
5. If the tool fails to parse, confirm whether the grammar is supported in that version, then **upgrade the tool** or adjust the source language level.
6. If it parses yet the rule does not fire, add positive/negative rule tests or fix the visitor.
7. If the formatter alters semantics, pin/revert the formatter version, file a bug, and **do not trust its output** until verified.
8. Re-run compilation and tests before making it a default CI gate.

**Do not work around issues by blindly enabling `--enable-preview`**, since preview flags belong specifically to preview features in a particular JDK. They do not fix outdated parsers/linters or buggy formatters.

## 14. Common Misconceptions

**Mistake 1 — "`javac` compiles it, so every tool understands modern Java."**  
False. Formatters, linters, IDE parsers, and analyzers may use different grammars or JDKs.

**Mistake 2 — "If the formatter outputs a file, semantics were preserved."**  
Not enough. Compilation, tests, and text block/escape value checks are required.

**Mistake 3 — "Checking `SWITCH` in the AST covers all forms of switch."**  
False. Switch statements and switch expressions have distinct node kinds.

**Mistake 4 — "Text blocks have `Tree.Kind.TEXT_BLOCK`."**  
Do not assume this. The Java Compiler Tree API represents them as `STRING_LITERAL`; inspect literal values and source spans to distinguish original syntax.

**Mistake 5 — "Identical AST node counts prove two sources have the same meaning."**  
False. Two literals with different content can have the exact same number of `STRING_LITERAL` nodes.

**Mistake 6 — "A record is just a regular class, so checking `Tree.Kind.CLASS` suffices."**  
False. `ClassTree` has kind `RECORD` for record declarations.

**Mistake 7 — "Passing the parser means type checking passed."**  
False. You need `analyze()` or full compilation to check symbols and types.

**Mistake 8 — "A linter reporting zero issues means it checked every file."**  
False. Confirm file inclusion and rule coverage, ideally with an intentionally violating test.

**Mistake 9 — "`--release 17` and the JDK running the formatter are the same version."**  
Not necessarily. Compiler target, tool runtime, and parser grammar are three separate configuration layers.

**Mistake 10 — "A formatter can only make harmless whitespace changes."**  
False for text blocks, escapes, lexical grammar, and comment placement; semantic preservation must be verified.

**Mistake 11 — "All Java 14 preview syntax works identically in Java 17."**  
False. Use only syntax stabilized in the target release, referencing the corresponding JDK docs.

**Mistake 12 — "If Java 17 tests pass, code using Java 21 features will also run on Java 17."**  
False. Source grammar, class file versions, and APIs must match the target runtime.

**Mistake 13 — "Handling `record` requires importing internal `com.sun.tools.javac.*`."**  
Unnecessary for basic AST tasks; public Tree APIs reside in `com.sun.source.tree` and `com.sun.source.util` in `jdk.compiler`.

**Mistake 14 — "`--dry-run` formats the code into the file."**  
No. Dry-run checks without modifying source files. Applying changes requires the write option and re-running tests.

**Mistake 15 — "If the IDE is green, CI will definitely pass."**  
False. CI has independent toolchains and plugin versions.

**Mistake 16 — "Just upgrade the JDK, no need to upgrade the linter."**  
False. Tools maintain their own parsers/ASTs and grammar support; an outdated linter can still fail on new syntax.

**Mistake 17 — "Every warning is a language syntax error."**  
No. Warnings cover style, deprecation, annotation processing, or runtime policies; classify them rather than labeling everything a syntax error.

**Mistake 18 — "Testing only valid code paths is enough."**  
No. Negative tests are essential to prove linters/validators actually **detect** syntax or rule violations instead of skipping them.

## 15. Pre-Merge Checklist for Code Using New Java Syntax

1. **Identify the specific syntax**: switch expressions, `yield`, text blocks, records, patterns, sealed classes, or newer features?
2. **Record the stable JDK release** containing that syntax; do not guess from module age or old preview status.
3. **Pin `--release`** for the compiler and confirm the compiler version supports that release.
4. **Verify `ToolProvider`/JDK compiler availability** if an analyzer relies on `jdk.compiler`.
5. **Compile positive fixtures** containing the feature and exercise real runtime branches.
6. **Compile negative fixtures** at an unsupported release to verify the version gate.
7. **Inspect AST kinds**: are `SWITCH_EXPRESSION`, `YIELD`, `RECORD`, `BINDING_PATTERN` present when used by the fixture?
8. **Check diagnostics**: zero errors and zero `ERRONEOUS` nodes after parse/analyze.
9. **Test linter rules**: new source with an intentional violation must trigger; clean source must pass.
10. **Verify the formatter**: compatible version/runtime, dry-run passes after formatting.
11. **Verify idempotence**: formatting twice yields zero additional diffs.
12. **Re-run compile and runtime tests after formatting**, especially for text blocks, escaped strings, and critical comments.
13. **Compare source values** against `LiteralTree.getValue()` if a tool risks altering literals.
14. **Verify scanned files** in CI: main, test, `module-info`, and generated code per policy.
15. **Check IDE language level** matches the build tool; do not treat the IDE alone as the source of truth.
16. **Lock the version matrix** and retain evidence in CI logs before rolling out new syntax across a large codebase.

## 16. Practice Exercises

**Exercise 1 — Switch AST.**  
In `SyntaxFixture.java`, change `return switch` into a `switch` statement assigning to a variable with equivalent behavior. Re-run the AST checker. How must you update the `SWITCH_EXPRESSION` expectation? Why might `YIELD` disappear?

*Hint:* a switch statement has `Tree.Kind.SWITCH`, distinct from a switch expression, and typically uses assignment/`break`.

**Exercise 2 — Record vs. Class.**  
Replace `record Point(int x, int y)` with an ordinary class having a constructor and matching accessors. Re-run the scanner. How must you update the `RECORD` expectation? Would you need additional behavioral tests for `equals()/hashCode()/toString()` to fully replicate record semantics?

*Hint:* replacing a record with a class does not automatically generate full record semantics unless written explicitly.

**Exercise 3 — Text Block.**  
Add one leading space to the content line before `positive` while leaving the closing delimiter in place. Re-run the program and check the exact `String`. Why might AST kind counts stay unchanged?

*Hint:* inspect `LiteralTree.getValue()`, not only `Tree.Kind.STRING_LITERAL`.

**Exercise 4 — Negative Release.**  
Compile the fixture with `--release 14` and explain why certain constructs were not stable language features then. Then try a source variant using only switch expressions without records, patterns, or text blocks. Does it compile with `--release 14`?

*Hint:* switch expressions have been stable since Java 14.

**Exercise 5 — Linter Coverage.**  
A rule searches only for `Tree.Kind.SWITCH`. Place a switch statement and a switch expression into two separate fixtures and require the rule to flag both. What result proves the rule is missing one?

*Hint:* the parser succeeds, yet one AST branch is never visited by the rule.

**Exercise 6 — Formatter Safety.**  
Run your chosen formatter on the text block file, save the diff, recompile/retest, and format a second time. Prove `F(F(source)) == F(source)` and that the `String` value stays unchanged; if not, what must the pipeline do?

*Hint:* block the merge or upgrade/change the formatter version rather than automatically applying semantics-breaking output.

**Exercise 7 — Toolchain Matrix.**  
For an application targeting Java 17 whose linter requires JRE 21 to run, specify the compiler target, linter JDK, and production runtime. Which versions must match strictly, and which only need compatibility?

*Hint:* tool runtime >= tool requirement; source/bytecode/APIs must match production runtime; not every Java process has to run the same JDK.

## 17. Knowledge Check Questions

**Question 1.** Which module houses the Compiler Tree API in the JDK?  
**Answer:** `jdk.compiler`, containing `com.sun.source.tree` and `com.sun.source.util`.

**Question 2.** Which API retrieves the system Java compiler inside a Java program?  
**Answer:** `ToolProvider.getSystemJavaCompiler()`; returns `null` if no compiler is present in the runtime.

**Question 3.** Do `Tree.Kind.SWITCH_EXPRESSION` and `Tree.Kind.SWITCH` mean the same thing?  
**Answer:** No. One is a value-producing expression, and the other is a statement.

**Question 4.** Does a record declaration have `Tree.Kind.CLASS` or `Tree.Kind.RECORD` in the modern Tree API?  
**Answer:** `RECORD`.

**Question 5.** Does a text block necessarily have a distinct AST kind different from a string literal?  
**Answer:** No. `LiteralTree` for a text block is still `STRING_LITERAL`; to verify its content, read `getValue()`.

**Question 6.** Why call `JavacTask.analyze()` after `parse()` in a compiler test?  
**Answer:** To also verify name/type resolution and collect semantic diagnostics, not merely syntax parsing.

**Question 7.** Does `--release 17` automatically switch a formatter to Java 17?  
**Answer:** No. `--release` is a compiler option; formatters have their own runtime and tool versions.

**Question 8.** Does a formatter completing without errors prove a text block retained its value?  
**Answer:** Not yet. Exact string behavior tests and diff inspection are needed.

**Question 9.** What can happen if a static analyzer scans `SWITCH` but not `SWITCH_EXPRESSION`?  
**Answer:** False negatives: a valid construct is silently missed by the rule.

**Question 10.** Should `javac --release 14 TextBlockIndentDemo.java` succeed?  
**Answer:** No. Text blocks became stable in Java 15; source using text blocks is invalid at language level 14.

**Question 11.** Why are two test suites needed: valid source and source with intentional rule violations?  
**Answer:** Valid source checks for false positives, while violating source confirms the rule actually detects issues and that the file was scanned.

**Question 12.** In CI, why run the formatter with `--dry-run`?  
**Answer:** To verify formatting compliance without rewriting source files, combining with exit status to fail builds on style drift.

**Question 13.** Can you assume from the name `com.sun.source.tree` that it is private compiler internals?  
**Answer:** No. This is the documented Tree API in `jdk.compiler`, distinct from implementation internals `com.sun.tools.javac.*`.

**Question 14.** Is "upgrading the JDK on the build machine" enough for an old AST plugin to understand new syntax?  
**Answer:** No. The plugin must be built and tested against the corresponding node kinds and rules, and the parser tool must support the grammar.

## Official References and Tools

- **Oracle Java SE 17 — `com.sun.source.tree`:** interfaces representing the AST of Java source, from `CompilationUnitTree` to `SwitchExpressionTree` and `YieldTree`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/tree/package-summary.html
- **Oracle Java SE 25 — `Tree.Kind`:** supported kinds, including `SWITCH_EXPRESSION`, `YIELD`, `RECORD`, `BINDING_PATTERN`, and `STRING_LITERAL`: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/Tree.Kind.html
- **Oracle Java SE 17 — `JavacTask`:** `parse()` and `analyze()` stages of a compiler task: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html
- **Oracle Java SE 17 — `TreePathScanner`:** tree traversal and managing node paths: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/TreePathScanner.html
- **Oracle Java SE 17 — `ToolProvider`:** system provider for the Java compiler; `getSystemJavaCompiler()` can return `null`: https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/ToolProvider.html
- **Oracle Java SE 17 — `JavaCompiler` and `DiagnosticCollector`:** compiler API and error diagnostics: https://docs.oracle.com/en/java/javase/17/docs/api/java.compiler/javax/tools/JavaCompiler.html
- **OpenJDK JEP 361 — Switch Expressions** (final JDK 14): https://openjdk.org/jeps/361
- **OpenJDK JEP 378 — Text Blocks** (final JDK 15): https://openjdk.org/jeps/378
- **OpenJDK JEP 394 — Pattern Matching for instanceof** (final JDK 16): https://openjdk.org/jeps/394
- **OpenJDK JEP 395 — Records** (final JDK 16): https://openjdk.org/jeps/395
- **OpenJDK JEP 409 — Sealed Classes** (final JDK 17): https://openjdk.org/jeps/409
- **google-java-format — README:** formatting tool, runtime/compiler parser requirements, `--dry-run`, and `--set-exit-if-changed`: https://github.com/google/google-java-format/blob/master/README.md
- **Checkstyle — official documentation:** JRE/JDK requirement table, Java language syntax support levels, and parser/rule limits: https://checkstyle.org/
- **Apache Maven — Guide to Targeting a Java Version:** using `maven.compiler.release` / `--release` to control syntax, class files, and target APIs: https://maven.apache.org/guides/mini/guide-java-target.html
