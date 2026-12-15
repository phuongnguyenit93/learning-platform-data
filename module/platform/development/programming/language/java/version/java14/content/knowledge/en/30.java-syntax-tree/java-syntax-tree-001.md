# `SwitchExpressionTree`: Reading and Analyzing `switch` Expressions in the Java Syntax Tree

## 1. Goal and Context

**`SwitchExpressionTree`** is an interface in the JDK's **Compiler Tree API**, located in the `com.sun.source.tree` package and the `jdk.compiler` module. This interface represents **a `switch` expression** in the abstract syntax tree (AST) of Java source code. It is **not** a function that executes `switch`, not runtime reflection, and is not responsible for evaluating the value of every branch itself.

Since Java 14, **`switch` expressions have been standardized** (JEP 361): a `switch` can produce **a value** to assign to a variable, `return`, or pass as an argument. The Compiler Tree API provides the `SwitchExpressionTree` node so programs such as static analyzers, IDEs, linters, source code testing tools, and AST analysis utilities can recognize this expression.

Typical Java example:

```java
String label = switch (number) {
    case 0 -> "ZERO";
    case 1, 2 -> "SMALL";
    default -> "OTHER";
};
```

This is an **illustrative code snippet** assuming the variable `number` has already been declared. In the AST, the entire `switch (...) {...}` part on the right-hand side of the assignment is a `SwitchExpressionTree`; the branches inside are `CaseTree` nodes.

**Distinguishing two layers of knowledge:**

- **Java language:** a `switch` expression produces a value, must cover all possible cases according to language rules, and uses `yield` when a block-style branch needs to provide a result.
- **Compiler Tree API:** `SwitchExpressionTree` lets you **inspect source code structure** (the selector expression, cases, and branch syntax style), rather than replacing compilation, type checking, or code execution.

**Special Note — use only still-valid knowledge:** this lesson uses **Java 17+**, `SwitchExpressionTree`, and APIs still supported today. Do not use the `break value` syntax from older preview stages. For analyzing Java 21+ pattern `switch` labels, this lesson distinguishes current APIs by JDK version; do not use Java 17 preview APIs in examples compiled with `--release 17`.

## 2. How Does a Switch Expression Differ from a Switch Statement?

| Criterion | `switch` expression | `switch` statement |
| --- | --- | --- |
| Role | **Expression**, can produce a value | **Statement**, controls execution flow |
| AST tree | `SwitchExpressionTree` | `SwitchTree` |
| Parent AST type | `ExpressionTree` | `StatementTree` |
| `Tree.Kind` | `SWITCH_EXPRESSION` | `SWITCH` |
| Branch outcome | Branch must produce a value or complete abruptly (e.g., `throw`), following exhaustiveness rules | Does not necessarily produce a value |
| Branch syntax | Supports `case ... ->` and `case ... :` groups | Also supports both forms |
| Uses `yield`? | Yes, to supply a value from a block or statement group in a switch expression | Does not use `yield` to return a value for a regular switch statement |

**Important:** You cannot identify a `switch` expression merely by seeing the `->` symbol. Both **switch statements** and **switch expressions** can contain `case ... ->` branches. When analyzing an AST, inspect the **node type**: `SwitchExpressionTree` vs. `SwitchTree`, or `Tree.Kind.SWITCH_EXPRESSION` / `Tree.Kind.SWITCH`.

### 2.1. Runnable Program: Results of `switch`

Save the file **`SwitchRuntimeDemo.java`**:

```java
public class SwitchRuntimeDemo {
    static String label(int n) {
        return switch (n) {
            case 0 -> "ZERO";
            case 1, 2 -> "SMALL";
            default -> {
                yield "OTHER";
            }
        };
    }

    static int points(String category) {
        return switch (category) {
            case "A": yield 10;
            default: yield 1;
        };
    }

    public static void main(String[] args) {
        System.out.println("label0=" + label(0));
        System.out.println("label2=" + label(2));
        System.out.println("label5=" + label(5));
        System.out.println("pointsA=" + points("A"));
        System.out.println("pointsX=" + points("X"));
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 SwitchRuntimeDemo.java
java SwitchRuntimeDemo
```

**Verified output:**

```text
label0=ZERO
label2=SMALL
label5=OTHER
pointsA=10
pointsX=1
```

In both methods, `switch` is an **expression** because its result is used directly after `return`. For `case 0 -> "ZERO"`, the expression after the arrow provides the value directly. For `default -> { yield "OTHER"; }`, the `yield` statement provides the value of the block branch. For `case "A": yield 10;`, `yield` is required because this is a **colon-style statement group**.

### 2.2. Exhaustiveness and Completion Rules

A `switch` expression must handle **every possible input** according to the type/label system of the Java version in use. With an `int` like `label`, the `default` branch covers unlisted values. With an enum, you can list all enum constants exhaustively and the compiler determines that the expression is exhaustive without an explicit `default`.

If a branch completes normally without producing a value for the `switch` expression, the code is invalid. A branch can produce a value via an expression directly after `->`, via `yield`, or complete abruptly via `throw` where appropriate.

**Do not confuse `yield` and `return`:** `yield` delivers a value to the **enclosing `switch` expression**, whereas `return` exits the method (or valid `return` target) rather than returning a result from a block branch of a switch expression.

### 2.3. Fall-Through: Two Non-Uniform Branch Forms

- **Rule branches `case ... ->`** do not fall through to the next rule.
- **Statement-group branches `case ... :`** can exhibit fall-through behavior across labels/groups like a traditional switch, but a switch expression must still complete according to value-producing rules; `yield` is the explicit way to exit with a value.

Therefore, you should not say "all forms of switch expressions never have fall-through." You must **check `CaseTree.CaseKind`** to know whether the code uses rule branches or statement groups.

## 3. Where Does the Compiler Tree API Live?

Interfaces covered in this lesson:

| Interface/API | Module | Role |
| --- | --- | --- |
| `SwitchExpressionTree` | `jdk.compiler` | Node for a switch expression |
| `SwitchTree` | `jdk.compiler` | Node for a switch statement |
| `CaseTree` | `jdk.compiler` | Node for each case/default |
| `YieldTree` | `jdk.compiler` | Node for a `yield expr;` statement |
| `Tree.Kind` | `jdk.compiler` | Classifies the kind of an AST node |
| `CompilationUnitTree` | `jdk.compiler` | Node representing a compilation unit / source file |
| `TreePathScanner` | `jdk.compiler` | Visitor that traverses the tree while maintaining the path to the current node |
| `JavacTask` | `jdk.compiler` | Provides javac's `parse()`, `analyze()`, and `generate()` |
| `JavaCompiler`/`ToolProvider` | `java.compiler` | Obtains the compiler through the Tool API |
| `Trees` and `SourcePositions` | `jdk.compiler` | Retrieves nodes, paths, source positions, and supports advanced analysis |

Commonly used import statements:

```java
import com.sun.source.tree.SwitchExpressionTree;
import com.sun.source.tree.SwitchTree;
import com.sun.source.tree.CaseTree;
import com.sun.source.tree.YieldTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
```

These are **import statements**, not a standalone runnable program. When using interfaces in `com.sun.source.tree`, you are using the **public Compiler Tree API exported by the `jdk.compiler` module**, not internal `com.sun.tools.javac.*` APIs.

### 3.1. JPMS Module

A Java source analysis utility written as a **named module** should declare:

```java
module com.example.asttool {
    requires jdk.compiler;
}
```

Meanwhile, a standard Java application running on the **classpath** on a full JDK can compile and run the examples in this lesson directly with `javac` and `java`, as shown in Section 6.

**Do not confuse the `jdk.compiler` and `java.compiler` modules:**

- `java.compiler` contains `javax.tools.JavaCompiler`, `ToolProvider`, and `JavaFileObject`.
- `jdk.compiler` contains AST interfaces `com.sun.source.tree.*` and `JavacTask`/`TreePathScanner`.

A project with `requires jdk.compiler;` has read access to the required APIs provided by the JDK compiler via its module dependencies; if you also use `javax.tools` directly and want the dependency explicit, you can declare `requires java.compiler;`. **You do not need `--add-exports` for `com.sun.source.tree` because this package is publicly exported.**

**Minimal runtime images:** If you run an AST tool on a custom runtime built with `jlink` that **omits `jdk.compiler`**, `ToolProvider.getSystemJavaCompiler()` can return `null`, and the AST-based program cannot operate normally. To analyze source code, use a **full JDK or a runtime image containing the required compiler modules**, rather than assuming an environment with only `java.base`.

## 4. Structure of `SwitchExpressionTree`

The interface has two primary methods:

```java
ExpressionTree getExpression();
List<? extends CaseTree> getCases();
```

They are defined in the `SwitchExpressionTree` interface; this is an **abbreviated API signature** (not code for re-declaring the interface).

### 4.1. `getExpression()`: The Switch Selector

Given the code:

```java
return switch (status) {
    case 200 -> "OK";
    default -> "OTHER";
};
```

`tree.getExpression()` returns **the selector expression node `(status)`**, not the runtime value of `status`. In the AST, the selector may be a `ParenthesizedTree` wrapping the inner expression; some javac versions render it as `(status)` with parentheses when converted to text.

**Do not confuse two methods with the same name:**

- **`SwitchExpressionTree.getExpression()`**: **current, non-deprecated API** used to retrieve the selector of the entire switch expression.
- **`CaseTree.getExpression()`**: **deprecated**, returns only the first expression of a case branch; replaced by `CaseTree.getExpressions()` for constant case labels in Java 17+.

This distinction is critical when reading examples online and designing linters for multi-label cases.

### 4.2. `getCases()`: The Switch Branches

Example:

```java
String result = switch (n) {
    case 0 -> "ZERO";
    case 1, 2 -> "SMALL";
    default -> "OTHER";
};
```

`getCases()` returns a list of **3 `CaseTree` nodes** in source order: case 0, case 1/2, default. **A case with two labels `1, 2` is still a single `CaseTree`**, not two separate case nodes.

Each `CaseTree` can provide:

| API | What is it used for? | Notes |
| --- | --- | --- |
| `getCaseKind()` | Distinguishes `RULE` and `STATEMENT` | Do not infer from `toString()` text |
| `getExpressions()` | Gets constant expression labels like `1, 2` | Available since Java 14; works with `--release 17` |
| `getBody()` | Gets the node after the arrow in a `RULE` branch | Can be an expression, block, or throw; `null` for `STATEMENT` |
| `getStatements()` | Gets the statement list of a `STATEMENT` branch | Returns `null` for `RULE` branches |
| `getLabels()` | Gets general case-label nodes, including default and patterns | **Stable API since Java 21**; do not use in examples targeting `--release 17` |
| `getGuard()` | Gets the guard condition of a pattern case when present | **API since Java 21** |

In newer Java versions, `CaseTree.getLabels()` is the more appropriate API when a `switch` contains **pattern labels, null labels, and guarded patterns**, not only constant expressions. **`getExpressions()` is still supported but does not represent all Java 21+ pattern capabilities**. The Java 17 example in this lesson only analyzes constant labels and `default`, so using `getExpressions()` is appropriate.

### 4.3. `CaseTree.CaseKind`

There are two core values:

- `RULE`: branches of the form `case X -> expression`, `case X -> { block }`, or `case X -> throw ...`.
- `STATEMENT`: groups of the form `case X: statements`.

Example:

```java
case 0 -> "ZERO";                  // RULE, getBody() is an expression
case 1 -> { yield "SMALL"; }       // RULE, getBody() is BLOCK
case 2: yield "TWO";               // STATEMENT, getStatements() contains YieldTree
```

These lines **illustrate different case kinds across separate switch expressions**; do not combine them verbatim into a single switch because Java does not allow arbitrarily mixing both branch forms in the same switch block.

### 4.4. `YieldTree`

When the compiler encounters `yield value;` inside a switch expression, it creates a **`YieldTree`** node:

```java
yield "OTHER";
```

`YieldTree.getValue()` returns an **`ExpressionTree`** for the expression after `yield` (for example, the string literal `"OTHER"`).

For the rule `case 0 -> "ZERO";`, **no `yield` is needed**, so **no `YieldTree` is created just because the branch produces a value**. This is important when counting `yield` statements in the AST: the count of `YieldTree` nodes is **not** the number of switch expression branches, nor the total number of ways a value is returned.

## 5. Illustrative AST Structure

Given the expression:

```java
switch (n) {
    case 0 -> "ZERO";
    case 1, 2 -> "SMALL";
    default -> { yield "OTHER"; }
}
```

You can visualize the subtree as:

```text
SwitchExpressionTree            kind=SWITCH_EXPRESSION
├── selector: (n)
└── cases: [3 CaseTree]
    ├── CaseTree RULE (label: 0)
    │   └── getBody(): STRING_LITERAL "ZERO"
    ├── CaseTree RULE (labels: 1, 2)
    │   └── getBody(): STRING_LITERAL "SMALL"
    └── CaseTree RULE (default)
        └── getBody(): BLOCK
            └── YieldTree (getValue() = "OTHER")
```

**This is a conceptual diagram**, not a canonical AST string that every JVM must print verbatim. The real javac tree has additional nodes for parentheses, expressions, blocks, and source positions; Section 6 prints concrete, verifiable API properties.

For the colon-style variant:

```java
switch (n) {
    case 0: yield "ZERO";
    default: yield "OTHER";
}
```

the `CaseTree` nodes have `CaseKind.STATEMENT`, `getBody() == null`, and `getStatements()` containing the corresponding `YieldTree`.

## 6. Complete Java 17+ Example: Parsing Source with `JavacTask`

The program below **reads Java source code from an in-memory string**, asks javac to parse it into an AST, and then uses `TreePathScanner` to find `SwitchExpressionTree`, `SwitchTree`, and `YieldTree` nodes.

The analyzed source contains:

1. A switch expression using **arrow rules** (3 cases, one branch with `yield`).
2. A switch expression using **colon statement groups** (2 cases, two `yield` statements).
3. A switch **statement** using arrow rules, to prove that `->` is not synonymous with `SwitchExpressionTree`.

This lesson does not require creating separate source files for the analyzed snippet.

### 6.1. File `SwitchExpressionTreeDemo.java`

```java
import com.sun.source.tree.CaseTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.SwitchExpressionTree;
import com.sun.source.tree.SwitchTree;
import com.sun.source.tree.Tree;
import com.sun.source.tree.YieldTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.stream.Collectors;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class SwitchExpressionTreeDemo {
    static final class Inspector extends TreePathScanner<Void, Void> {
        int expressions;
        int statements;
        int yields;

        @Override
        public Void visitSwitchExpression(SwitchExpressionTree tree, Void unused) {
            expressions++;
            System.out.println("expression#" + expressions
                    + " kind=" + tree.getKind()
                    + " selector=" + tree.getExpression()
                    + " cases=" + tree.getCases().size());
            for (CaseTree c : tree.getCases()) {
                String labels = c.getExpressions().isEmpty()
                        ? "default"
                        : c.getExpressions().stream()
                                .map(Object::toString)
                                .collect(Collectors.joining("|"));
                Tree body = c.getBody();
                int statementCount = c.getStatements() == null
                        ? -1 : c.getStatements().size();
                System.out.println("  case=" + labels
                        + " style=" + c.getCaseKind()
                        + " body=" + (body == null ? "none" : body.getKind())
                        + " statements=" + statementCount);
            }
            return super.visitSwitchExpression(tree, unused);
        }

        @Override
        public Void visitSwitch(SwitchTree tree, Void unused) {
            statements++;
            System.out.println("statement#" + statements
                    + " kind=" + tree.getKind()
                    + " cases=" + tree.getCases().size());
            return super.visitSwitch(tree, unused);
        }

        @Override
        public Void visitYield(YieldTree tree, Void unused) {
            yields++;
            System.out.println("  yield=" + tree.getValue());
            return super.visitYield(tree, unused);
        }
    }

    public static void main(String[] args) throws Exception {
        String source = """
                class Sample {
                    static String byArrow(int n) {
                        return switch (n) {
                            case 0 -> "ZERO";
                            case 1, 2 -> "SMALL";
                            default -> { yield "OTHER"; }
                        };
                    }

                    static String byColon(int n) {
                        return switch (n) {
                            case 0: yield "ZERO";
                            default: yield "OTHER";
                        };
                    }

                    static void asStatement(int n) {
                        switch (n) {
                            case 0 -> System.out.println(n);
                            default -> { }
                        }
                    }
                }
                """;

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Use a full JDK, not a JRE-only runtime");
        }
        JavaFileObject file = new SimpleJavaFileObject(
                URI.create("string:///Sample.java"), JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignoreEncodingErrors) {
                return source;
            }
        };

        try (StandardJavaFileManager files =
                compiler.getStandardFileManager(null, null, StandardCharsets.UTF_8)) {
            JavacTask task = (JavacTask) compiler.getTask(
                    null, files, null, List.of("--release", "17", "-proc:none"),
                    null, List.of(file));
            Inspector inspector = new Inspector();
            for (CompilationUnitTree unit : task.parse()) {
                inspector.scan(unit, null);
            }
            System.out.println("totals=expressions:" + inspector.expressions
                    + ",statements:" + inspector.statements
                    + ",yields:" + inspector.yields);
        }
    }
}
```

### 6.2. Compiling and Running

Use a **full JDK** from Java 17 or later:

```bash
javac --release 17 -encoding UTF-8 SwitchExpressionTreeDemo.java
java SwitchExpressionTreeDemo
```

**Verified output:**

```text
expression#1 kind=SWITCH_EXPRESSION selector=(n) cases=3
  case=0 style=RULE body=STRING_LITERAL statements=-1
  case=1|2 style=RULE body=STRING_LITERAL statements=-1
  case=default style=RULE body=BLOCK statements=-1
  yield="OTHER"
expression#2 kind=SWITCH_EXPRESSION selector=(n) cases=2
  case=0 style=STATEMENT body=none statements=1
  case=default style=STATEMENT body=none statements=1
  yield="ZERO"
  yield="OTHER"
statement#1 kind=SWITCH cases=2
totals=expressions:2,statements:1,yields:3
```

**Note on output:** `selector=(n)` is how javac renders the parenthesized expression node in this example. The string literals and `|` label separator are produced by the display code. Other tools do not necessarily format `Tree.toString()` the same way as javac; if you need to reconstruct exact source code, use source positions rather than comparing a rendered string as an API contract.

### 6.3. Explaining the Output

| Line / Property | Meaning |
| --- | --- |
| `expression#1` | Visitor encounters the first `case ... ->` switch expression |
| `kind=SWITCH_EXPRESSION` | That node has the **expression** kind, distinct from `SWITCH` |
| `selector=(n)` | `getExpression()` returns the **selector node**, not the runtime value `n` |
| `cases=3` | `getCases()` has 3 case nodes; `case 1, 2` occupies only one node |
| `style=RULE` | `CaseTree.getCaseKind()` identifies an arrow branch |
| `body=STRING_LITERAL` | `CaseTree.getBody()` is the literal expression after `->` |
| `body=BLOCK` | The `default -> { ... }` branch has a block containing a `YieldTree` |
| `statement=-1` | **Demo sentinel convention** to display `getStatements() == null` for a rule; **not** a negative Java statement count |
| `expression#2` | Switch expression using `case ... :` groups |
| `style=STATEMENT` | Colon-style branch, `getBody() == null` and `getStatements()` holds a statement list |
| `yield="ZERO"` and `yield="OTHER"` | `YieldTree.getValue()` gives the expression after each `yield` |
| `statement#1 kind=SWITCH` | This is a `SwitchTree` even though it also uses `case ... ->` |
| `totals=expressions:2,statements:1,yields:3` | There are 2 switch expressions, 1 switch statement, and 3 explicit `yield` statements |

**Why are there only 3 `YieldTree` nodes?** In the first switch expression, the two rules `case 0 -> "ZERO"` and `case 1, 2 -> "SMALL"` return values via an **expression body**, so they **do not create a `YieldTree` node**. The default branch has one `yield`. The second switch expression has two `yield` statements, making three in total.

### 6.4. API Techniques Used in the Example

- `ToolProvider.getSystemJavaCompiler()` returns the JDK's compiler. If the environment lacks a compiler (for example, a stripped-down runtime), it returns `null`.
- `SimpleJavaFileObject` overrides `getCharContent(...)` to supply source code **directly in memory**.
- `JavaCompiler.getTask(...)` configures the parser/compilation task; cast to `JavacTask` to call `parse()`.
- `--release 17` makes the target language/API level of the analyzed code explicit, avoiding accidentally accepting newer Java syntax.
- `-proc:none` disables annotation processing in the demo task; this lesson does not need to run processors.
- `TreePathScanner.scan(unit, null)` descends from `CompilationUnitTree` to child nodes, invoking overrides `visitSwitchExpression`, `visitSwitch`, and `visitYield`.
- `super.visitSwitchExpression(...)` / `super.visitSwitch(...)` / `super.visitYield(...)` continues traversing child nodes after recording information. **Omitting `super` calls without explicitly scanning children can miss nested `yield` or switch nodes.**
- `getExpressions()` is used for constant labels; the code does not touch `CaseTree.getLabels()`, which was not yet stable in Java 17 mode.
- `Tree.getKind()` is used instead of parsing internal javac implementation class names.

**No `System.out.println(n)` from `Sample` is executed when running the analyzer:** it is merely **source code inside a string for the parser to read**, while the actual running program is `SwitchExpressionTreeDemo`.

## 7. Is Parsing the AST Enough, or Are Type and Correctness Checks Needed?

`JavacTask.parse()` returns `CompilationUnitTree` instances after **syntactic parsing**, but having a syntax tree alone **does not prove that the analyzed program is valid Java in terms of types and semantics**.

For example, the parser can recognize a `switch` in source code that still contains errors such as:

- Branches of a switch expression that do not cover all values according to exhaustiveness rules.
- A `yield` expression whose type is incompatible.
- A variable named `status` that has never been declared.
- Two duplicate case labels.
- A branch attempting to complete normally without yielding/throwing where required.

**Do not use the count of `CaseTree` nodes alone to decide exhaustiveness.** Exhaustiveness depends on the selector type, labels, and language version, especially with enums, sealed types, and patterns in newer Java versions.

When semantic/type verification is needed:

```java
// Illustrative snippet, assuming task is a valid JavacTask.
Iterable<? extends CompilationUnitTree> units = task.parse();
task.analyze();
```

`analyze()` instructs the compiler to perform semantic analysis. When building a real tool, use `DiagnosticCollector<JavaFileObject>` to collect warnings/errors and inspect `Diagnostic.Kind.ERROR`; do not rely solely on AST node counts. If you need the type of an expression or the symbol of a member, combine `Trees.instance(task)`, `TreePath`, and `TypeMirror` at the appropriate phase.

### Is a Source File Without Syntax Errors Enough?

No. In an IDE, a file parsed while the user is **actively typing** can still produce `ErroneousTree` nodes. The AST may be incomplete. When analyzing nodes, your code must **tolerate incomplete code** and avoid casting nodes under rigid assumptions.

**Using `parse()` for this lesson is intentional:** the main goal is to explore **the shape of the `switch` syntax tree**, not to build a full compiler or a proof of program validity.

## 8. Locating Source Positions and Applying to a Linter

A linter typically wants more than just counting switch expressions; it also wants to report the **file and line** of an issue. The Compiler Tree API provides:

- `TreePathScanner.getCurrentPath()`: path from the root to the current node.
- `Trees.instance(task)`: access to the task's AST utilities.
- `Trees.getSourcePositions()`: queries the start/end offset of a node in source.
- `CompilationUnitTree.getLineMap()`: converts offsets into line/column numbers.

Illustrative snippet placed **inside `visitSwitchExpression`** when the scanner has context:

```java
TreePath path = getCurrentPath();
CompilationUnitTree unit = path.getCompilationUnit();

Trees trees = Trees.instance(task);
long offset = trees.getSourcePositions()
        .getStartPosition(unit, path.getLeaf());

long line = unit.getLineMap().getLineNumber(offset);
System.out.println("switch expression at line " + line);
```

The snippet above **is not standalone**; `task` must be in scope and `com.sun.source.util.TreePath`/`Trees` must be imported. For erroneous nodes or unpositioned synthetic sources, the start offset can be `-1`; in that case, **do not** convert it directly to a line number without checking first.

This is useful for rules such as:

- Counting or limiting the complexity of switch expressions.
- Checking whether a case expression has too many constant labels.
- Detecting switch expressions using `case ... :` groups and suggesting conversion to arrow rules where appropriate.
- Reporting locations of explicit `yield` statements inside block branches.
- Building an AST map for refactoring, documentation, or code review.

**Important limitation:** The Compiler Tree API provides a **read-only view of the AST produced by javac**; it does not provide a standard mechanism to mutate arbitrary nodes directly and regenerate source code while preserving formatting and comments. For refactoring, use a tool designed for rewriting that preserves trivia/comments and re-checks semantics after edits. `Tree.toString()` should not be treated as a lossless serializer of the original source file.

## 9. Java 21+ and the Evolution of Case Labels

Java 21 standardized **pattern matching for switch** (JEP 441). When analyzing modern code containing patterns, null cases, and guards, the modeling of **case labels** is richer than Java 17 constant labels.

Example Java 21+ syntax (illustrative, **not part of the `--release 17` program in Section 6**):

```java
static String classify(Object value) {
    return switch (value) {
        case null -> "NULL";
        case String s when s.length() > 3 -> "LONG_STRING";
        case String s -> "STRING";
        default -> "OTHER";
    };
}
```

This still creates a **`SwitchExpressionTree`** because it is still a switch expression. However, a `CaseTree` can contain a **pattern label** or **null label**, not just constant expressions.

In **JDK 21+**, applicable APIs include:

| API | Purpose |
| --- | --- |
| `CaseTree.getLabels()` | Lists `CaseLabelTree` nodes; handles constant/pattern/default labels |
| `CaseTree.getGuard()` | Gets the `when ...` guard expression when the branch has a guard |
| `ConstantCaseLabelTree` | Constant case label |
| `PatternCaseLabelTree` | Pattern-based case label |
| `DefaultCaseLabelTree` | `default` label |

`getLabels()` and `getGuard()` are **stable APIs as of Java 21**. **Do not use those APIs directly in the Java 17 code of this lesson:** `getLabels()` was a preview API in Java 17, so use it when targeting JDK 21+ with the matching language level. In the Java 17 example, we use `CaseTree.getExpressions()` for constant labels because it remains supported and requires no preview flags.

**Be careful with the `getExpressions().isEmpty()` convention:** in the Java 17 example containing only constant labels and `default`, an empty list indicates the default branch. In a Java 21+ pattern switch, a case **with no constant expressions** is not necessarily `default`; to identify labels accurately, inspect `getLabels()` by node type. That is why a general Java 21+ linter should not reuse the label-classification logic from the Java 17 demo verbatim.

## 10. Common Pitfalls and How to Handle Them

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Seeing `case ->` and assuming every switch is an expression | Switch statements also have arrow rules | Inspect `SwitchExpressionTree`/`SwitchTree` or `Tree.Kind` |
| Confusing `SwitchExpressionTree.getExpression()` with `CaseTree.getExpression()` | Uses a deprecated case API or reads the wrong selector | Use `SwitchExpressionTree`'s method for selector; use `getExpressions()` for case constants |
| Thinking `getExpression()` returns the runtime value | AST only stores syntax | Use compiler/runtime execution to compute values; do not try to eval the AST directly |
| Counting each literal in `case 1,2` as one `CaseTree` | Wrong branch count | `getCases()` has one node for a multi-label branch |
| Assuming `getBody()` is always non-null | For `STATEMENT`, it is `null` | Check `getCaseKind()` first |
| Assuming `getStatements()` is always a list | For `RULE`, it is `null` | Only read the list for `STATEMENT` |
| Thinking every value-producing branch creates a `YieldTree` | Arrow expressions produce values directly | `YieldTree` only appears for explicit `yield` statements |
| Thinking switch expressions never have fall-through | Colon `:` case groups work differently from arrows | Distinguish `RULE` and `STATEMENT` |
| Using `break value` from old preview examples | Not valid current Java syntax | Use `yield` in appropriate branches |
| Omitting `super.visitSwitchExpression(...)` without scanning children | Misses nested yields and switches | Continue traversal after processing the node |
| Using `CaseTree.getLabels()` while compiling `--release 17` | API not stable for that target | Use `getExpressions()` for constant cases in 17; `getLabels()` in 21+ |
| Using `getExpressions().isEmpty()` to detect `default` in Java 21+ pattern switches | Can misclassify pattern/null labels | Use `getLabels()` and label types |
| Treating parsed AST as proof of valid code | May lack type checking, may contain `ErroneousTree` | Run `analyze()` / compiler diagnostics and real tests |
| Comparing `Tree.toString()` to conclude source is unchanged | Formatter/tree representation can differ from original source | Use source positions and original source text |
| Using internal `com.sun.tools.javac.*` instead of Compiler Tree API | Fragile dependency on unexported implementation | Use `com.sun.source.tree.*` and `com.sun.source.util.*` |
| Running parser utility on a JRE/runtime missing `jdk.compiler` | No `JavaCompiler`/`JavacTask` available | Use a JDK or runtime image containing the compiler module |
| Thinking `yield` is `return` | Wrong control-flow analysis | `yield` supplies the value of the enclosing switch expression |
| Relying on case count to determine exhaustiveness | Lacks enum/sealed/pattern type information | Combine with compiler semantic analysis |

## 11. Practice Exercises with Answers

**Question 1.** Which module and package does `SwitchExpressionTree` belong to?  
**Answer:** Module `jdk.compiler`, package `com.sun.source.tree`.

**Question 2.** Does `SwitchExpressionTree` extend `ExpressionTree` or `StatementTree`?  
**Answer:** `ExpressionTree`. `SwitchTree` is the node for a switch statement and extends `StatementTree`.

**Question 3.** Which `Tree.Kind` values correspond to the two types of switch?  
**Answer:** `SWITCH_EXPRESSION` for a switch expression and `SWITCH` for a switch statement.

**Question 4.** What does `SwitchExpressionTree.getExpression()` return?  
**Answer:** The `ExpressionTree` node of the selector in `switch (...)`, **not** the actual value computed at runtime.

**Question 5.** Should `CaseTree.getExpression()` be used in new Java code?  
**Answer:** No. That method is deprecated; use `CaseTree.getExpressions()` for constant expression labels or `getLabels()` for the broader label model on JDK 21+.

**Question 6.** How many `CaseTree` nodes is `case 1, 2 -> "SMALL";`?  
**Answer:** One `CaseTree`, with two constant expressions in `getExpressions()`.

**Question 7.** For `case 0 -> "ZERO";`, what is `getBody()`, and is there a `YieldTree`?  
**Answer:** The body is an `ExpressionTree` of string literal kind; there is no explicit `YieldTree`.

**Question 8.** For `default -> { yield "OTHER"; }`, what node type is `getBody()`?  
**Answer:** A `BlockTree` (`Tree.Kind.BLOCK`), containing one `YieldTree` inside.

**Question 9.** For `case 0: yield "ZERO";`, what is `getCaseKind()`?  
**Answer:** `STATEMENT`; `getBody() == null`, and `getStatements()` contains the `YieldTree` statement.

**Question 10.** Why does `TreePathScanner.visitYield` count fewer nodes than the total number of cases across both switch expressions in the demo?  
**Answer:** Arrow-rule expression bodies return directly without creating a `yield`; only explicit yield statements are counted.

**Question 11.** Does `JavacTask.parse()` guarantee that a switch expression is exhaustive and type-valid?  
**Answer:** No. Parsing only builds the AST; you must inspect `analyze()` and compiler diagnostics for semantic checks.

**Question 12.** Which APIs help find the line number of a `SwitchExpressionTree` in a file?  
**Answer:** `Trees.getSourcePositions()` and `CompilationUnitTree.getLineMap()`, along with `TreePathScanner.getCurrentPath()`.

**Question 13.** Why does the Java 17 code use `getExpressions()` instead of `getLabels()`?  
**Answer:** `getExpressions()` supports constant case labels in Java 17; `getLabels()` became an official API for general labels starting in JDK 21 and was preview in Java 17.

**Question 14.** When analyzing Java 21+ pattern switches, can you assume `getExpressions().isEmpty()` means `default`?  
**Answer:** No. Pattern/null labels may not be represented in the constant expression list; `getLabels()` is required.

## 12. Summary and Official References

**Recognition formula:**

```text
Java source:  switch (...) { case ... }
          |
          v
        JavacTask.parse()
          |
          v
    CompilationUnitTree
          |
          +-- SwitchExpressionTree  [Tree.Kind.SWITCH_EXPRESSION]
          |      +-- getExpression() -> selector
          |      +-- getCases()      -> CaseTree[]
          |               +-- RULE: getBody()
          |               +-- STATEMENT: getStatements()
          |               +-- YieldTree when "yield expr;" is present
          |
          +-- SwitchTree            [Tree.Kind.SWITCH]
                 (switch statement, does not produce an expression value)
```

Key points to remember:

1. **`SwitchExpressionTree` is a syntax node**, not a runtime switch object.
2. **`getExpression()` gets the selector; `getCases()` gets the case nodes**.
3. **`CaseKind.RULE` and `CaseKind.STATEMENT`** determine whether to read `getBody()` or `getStatements()`.
4. **`YieldTree` represents only explicit `yield` statements**, while arrow expressions can produce values without a yield statement.
5. For analyzing Java 17 constant labels, use **`getExpressions()`**; for Java 21+ pattern switches, use **`getLabels()`/`getGuard()`** under the newer API.
6. **AST parsing != semantic validation**; compiler analysis and diagnostics are required if your tool makes conclusions about source correctness.

**Official, still-applicable sources:**

- [Oracle Java SE 17 — `SwitchExpressionTree`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/tree/SwitchExpressionTree.html): `getExpression()`, `getCases()`, extends `ExpressionTree`.
- [Oracle Java SE 25 — `SwitchExpressionTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/SwitchExpressionTree.html): current API.
- [Oracle Java SE 17 — `SwitchTree`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/tree/SwitchTree.html): distinguishing switch statements.
- [Oracle Java SE 17 — `CaseTree`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): `CaseKind`, `getBody()`, `getStatements()`, `getExpressions()`.
- [Oracle Java SE 25 — `CaseTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): `getLabels()` and `getGuard()` current on JDK 21+.
- [Oracle Java SE 17 — `YieldTree`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/tree/YieldTree.html): `getValue()`.
- [Oracle Java SE 17 — `JavacTask`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html): `parse()` and `analyze()`.
- [Oracle Java SE 17 — `TreePathScanner`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/TreePathScanner.html): path-aware AST visitor.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): switch expressions made a standard feature in Java 14.
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): extended label forms in Java 21.
