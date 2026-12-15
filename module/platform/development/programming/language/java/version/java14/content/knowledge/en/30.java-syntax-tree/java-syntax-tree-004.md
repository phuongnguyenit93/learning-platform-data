# Reading Case Bodies and Label Expressions in the Java Syntax Tree

## 1. Problem Statement and Goals

A Java code analysis tool often needs to **inspect the structure of `case` branches**, rather than simply searching for the literal text `case` with a regular expression. For example, given:

~~~java
String label = switch (score) {
    case 1, 2 -> "low";
    case 3 -> {
        yield "medium";
    }
    default -> "other";
};
~~~

We need to answer:

- Is this a **`switch expression`** or a **`switch statement`**?
- Does `case 1, 2` have **two label expressions** or two separate case nodes?
- Does `case 1, 2 -> "low"` have an **expression-style body** or a list of statements?
- Does `case 3 -> { yield ...; }` represent a **`BlockTree`** or a `YieldTree` directly?
- How is `default` represented differently from `case 1`?
- With modern syntax like `case String s when s.length() > 3 ->` or `case null, default ->`, which API reads **patterns, default, and guards** completely?

The goal of this lesson is to use the JDK's **Compiler Tree API** (`com.sun.source.tree`, `com.sun.source.util`) to read **label expressions** and **bodies** of `CaseTree`, forming the foundation for linters, static analyzers, code navigation, refactoring, and switch statistics tools.

**Scope:** The parent topic is **"Java Syntax Tree"**, and the direct topic is **"Reading case bodies and label expressions"**. The focus is on **the AST of `switch`**, not writing a new switch statement for business logic.

**Currency:** `switch` expressions were standardized in **Java 14** (JEP 361); `SwitchExpressionTree`, `CaseTree.getExpressions()`, `getBody()`, and `getCaseKind()` are still usable. On **Java 21+**, current APIs `CaseTree.getLabels()` and `getGuard()` provide better support for pattern/`null`/`default` labels. This lesson includes **two standalone examples**: the first compiled with **`--release 17`**, and the second with **`--release 21`**. Do not use JDK 17 preview APIs in the Java 17 program.

## 2. How Does an AST Differ from Raw Source Text?

An **Abstract Syntax Tree (AST)** represents syntactic structure using typed nodes. For example:

~~~java
switch (n) {
    case 8, 9 -> System.out.println("near");
    default -> {
        System.out.println("far");
    }
}
~~~

Conceptual view:

~~~text
SwitchTree
├── expression: n
└── cases
    ├── CaseTree: RULE
    │   ├── labels: 8, 9
    │   └── body: ExpressionStatementTree
    │       └── MethodInvocationTree
    └── CaseTree: RULE
        ├── label: default
        └── body: BlockTree
            └── ExpressionStatementTree
~~~

Important takeaway: **both branches use `->`, yet their bodies have different AST shapes**. If you only grab the text after `->`, a tool can easily confuse a method call with a block or lose the structure of `yield`.

The Compiler Tree API resides in the **`jdk.compiler`** module; the public API packages are named `com.sun.source.*`. This is the documented JDK API for reading ASTs, **distinct** from using internal implementation classes `com.sun.tools.javac.*`, which are not stable application APIs.

### 2.1. Key Components

| API / Node | Role |
| --- | --- |
| `JavaCompiler` and `ToolProvider` | Obtains the JDK compiler to create compilation tasks |
| `JavacTask` | `parse()` Java source into `CompilationUnitTree`; can call `analyze()` when semantic checks are needed |
| `CompilationUnitTree` | AST root of a source file |
| `TreePathScanner` | Traverses the AST while maintaining the path to the current node |
| `SwitchTree` | **Switch statement** node |
| `SwitchExpressionTree` | **Switch expression** node |
| `CaseTree` | A `case`/`default` syntactic group inside a switch |
| `ExpressionTree` | Expression node type, e.g., literal, identifier, binary expression |
| `StatementTree` | Statement node type, e.g., block, break, yield, invocation statement |
| `CaseLabelTree` | General label type in Java 21+ |
| `SourcePositions` / `LineMap` | Character offsets, line numbers, and columns in the source file |

**Note:** An AST reflects **syntax**, not the evaluated value of every label expression. The node for `case 1 + 2` may be a `BinaryTree`; the constant value 3 is a matter of evaluation / semantic analysis, not merely calling `toString()`.

## 3. `SwitchTree` and `SwitchExpressionTree`: Both Have Cases, Different Roles

### 3.1. Switch Statement

~~~java
switch (n) {
    case 0 -> System.out.println("zero");
    default -> System.out.println("other");
}
~~~

AST node: **`SwitchTree`**, extending `StatementTree`.

Two key methods:

~~~java
ExpressionTree selector = switchTree.getExpression();
List<? extends CaseTree> cases = switchTree.getCases();
~~~

This is a **snippet**, where `switchTree` is a `SwitchTree` object retrieved from the AST. `selector` is the expression inside `switch (...)`; `cases` holds the `CaseTree` nodes in order of appearance.

### 3.2. Switch Expression

~~~java
String category = switch (n) {
    case 1, 2 -> "low";
    default -> "other";
};
~~~

AST node: **`SwitchExpressionTree`**, extending `ExpressionTree`.

~~~java
ExpressionTree selector = switchExpression.getExpression();
List<? extends CaseTree> cases = switchExpression.getCases();
~~~

This is a **snippet**, where `switchExpression` is a `SwitchExpressionTree` object.

**Do not confuse `SwitchTree` with `SwitchExpressionTree`.** Both have `getExpression()` and `getCases()`, yet their parent node types differ. `Tree.Kind.SWITCH` and `Tree.Kind.SWITCH_EXPRESSION` also differ. When writing a scanner, override **both `visitSwitch` and `visitSwitchExpression`** if you need to analyze every switch in a project.

### 3.3. Why Not Just Search for the Keyword "switch"?

A program can contain:

~~~java
int result = switch (a) {
    case 1 -> 10;
    default -> 0;
};

switch (a) {
    case 1 -> System.out.println("one");
    default -> System.out.println("other");
}
~~~

They look visually similar, but:
- The first expression **produces a value** assigned to `result`.
- The second statement **performs an action**.
- Both still use `CaseTree`, yet the **case bodies** can have different node kinds.

In a syntax analyzer, always start from the AST node type rather than inferring from `toString()` on the whole switch.

## 4. `CaseTree`: The Node to Read Correctly

`CaseTree` represents a branch or label group in a switch. APIs used in this lesson:

| Method | Returned Data | When to Use? |
| --- | --- | --- |
| `getCaseKind()` | `CaseTree.CaseKind.RULE` or `STATEMENT` | Determine **arrow `->`** vs. **colon `:`** syntax |
| `getExpressions()` | `List<? extends ExpressionTree>` | Read **traditional expression labels** in code targeting Java 17/Java 14 |
| `getBody()` | `Tree` or `null` | Read the **body** of a **`RULE`** case |
| `getStatements()` | `List<? extends StatementTree>` or `null` | Read the **statements** of a **`STATEMENT`** case |
| `getLabels()` | `List<? extends CaseLabelTree>` | **Java 21+**: read general labels including constant, pattern, default |
| `getGuard()` | `ExpressionTree` or `null` | **Java 21+**: `when` guard condition of a pattern case |
| `getExpression()` | `ExpressionTree` or `null` | **Deprecated**; should not be used for new tools |

**Important rule:** `getBody()` and `getStatements()` **are not two equivalent ways to read the same data**. Inspect `getCaseKind()` first, then call the corresponding method.

### 4.1. Two Forms of `CaseKind`

~~~text
CaseTree.CaseKind
├── RULE       : case 1, 2 -> expression / statement / block / throw
└── STATEMENT  : case 1, 2: statements
~~~

**`RULE`** corresponds to arrow syntax:

~~~java
case 1, 2 -> "low"
case 3 -> { yield "medium"; }
case 4 -> throw new IllegalStateException()
~~~

**`STATEMENT`** corresponds to colon syntax:

~~~java
case 1:
    perform();
    break;
~~~

These are **case syntax fragments inside a switch**, not standalone Java files.

### 4.2. Do Not Blindly Infer from `null`

For a `RULE` case:
- `getBody()` returns a `Tree` describing what follows `->`.
- `getStatements()` returns **`null`**.

For a `STATEMENT` case:
- `getStatements()` returns **a list of statements**, which may be **empty**.
- `getBody()` returns **`null`**.

**Easy mistake:** Writing `caseTree.getStatements().size()` without checking `CaseKind` throws a `NullPointerException` when encountering `->` syntax.

## 5. Reading Case Label Expressions with `getExpressions()`

### 5.1. Single Label

~~~java
case 3 -> "three";
~~~

`caseTree.getExpressions()` contains one expression, e.g., a `LiteralTree` for the integer literal `3`.

### 5.2. Multiple Labels in the Same Case

~~~java
case 1, 2 -> "low";
~~~

This is **one `CaseTree`** with **two `ExpressionTree` nodes in `getExpressions()`**. It differs from two consecutive branches written with colons.

Safe handling example:

~~~java
List<? extends ExpressionTree> labels = caseTree.getExpressions();

for (ExpressionTree label : labels) {
    System.out.println("Label kind: " + label.getKind());
}
~~~

This is a **snippet inside a method that already has `caseTree`**, requiring imports for `java.util.List` and `com.sun.source.tree.ExpressionTree`. If the label is a literal, `getKind()` can be `INT_LITERAL`, `STRING_LITERAL`, etc.

### 5.3. The `default` Branch in the Classic Expression API

~~~java
default -> "other";
~~~

With `getExpressions()`, **the returned list is empty** for `default`:

~~~java
String display = caseTree.getExpressions().isEmpty()
        ? "default"
        : caseTree.getExpressions().toString();
~~~

This is illustrative code. It fits **traditional switch examples on Java 17**. On **Java 21+**, especially for `case null, default` or pattern labels, use `getLabels()` for a complete representation instead of assuming every empty expression list means "standalone default."

### 5.4. Do Not Use Deprecated `getExpression()`

`CaseTree.getExpression()` is **deprecated**. It returns only **the first expression** when a case has multiple labels, or `null` for `default`. If a tool needs all labels in `case 1, 2, 3`, this API **loses data**.

**Use instead:**
- `getExpressions()` for expression-style case labels in programs targeting Java 17.
- `getLabels()` for Java 21+ tools that need to analyze patterns, `null`, `default`, and new label types.

Do not build new parsers around `getExpression()`; it is no longer suitable for full switch analysis.

## 6. Reading the Body of a `RULE` Case with `getBody()`

### 6.1. Arrow Returning an Expression

~~~java
case 1, 2 -> "low";
~~~

`getBody()` is a **`STRING_LITERAL`** node. It is neither a `List<StatementTree>` nor a `ReturnTree`.

### 6.2. Arrow Followed by a Block

~~~java
case 3 -> {
    int x = n + 1;
    yield "value" + x;
}
~~~

`getBody()` is a **`BlockTree`**. Statements inside the block are retrieved via:

~~~java
Tree body = caseTree.getBody();

if (body instanceof BlockTree block) {
    for (StatementTree statement : block.getStatements()) {
        System.out.println(statement.getKind());
    }
}
~~~

This is a snippet assuming `caseTree` exists and `Tree`, `BlockTree`, `StatementTree` are imported. Pattern matching for `instanceof` in this form is stable on Java 17.

Inside the example block:
- There is a variable declaration `int x = n + 1`.
- There is a `YieldTree` with expression `"value" + x` (kind **`PLUS`**).
- `yield` **supplies the value of the switch expression**, not a `return` from the method.

**Do not check `getBody().getKind() == YIELD` just because the block contains the `yield` keyword**. The node directly after `->` is **`BLOCK`**, while `YieldTree` lies deeper inside the block.

### 6.3. Arrow Followed by a Method-Call Statement

~~~java
case 8, 9 -> System.out.println("near");
~~~

In an arrow-style switch **statement**, `getBody()` is typically an **`EXPRESSION_STATEMENT`**, containing a `MethodInvocationTree`. This differs from a switch **expression** returning a value directly via an expression.

### 6.4. Arrow Followed by `throw`

~~~java
case 100 -> throw new IllegalArgumentException();
~~~

`getBody()` is a **`ThrowTree`** (kind `THROW`). Analysis code therefore needs to accept **multiple `Tree` types**, not only `ExpressionTree` and `BlockTree`.

### 6.5. Do Not Use `toString()` as a Parser Substitute

`Tree.toString()` is useful for **debug printing**, but it does not guarantee preserving whitespace, comments, or source formatting. A serious linter should:
- Inspect `getKind()` and real node interfaces.
- Traverse child nodes with `TreeScanner`/`TreePathScanner`.
- Use `SourcePositions` when exact source slices are needed.
- Not run regex on `getBody().toString()` to decide whether a block contains `yield`.

## 7. Reading the Body of a `STATEMENT` Case with `getStatements()`

### 7.1. A Case Containing Multiple Statements

~~~java
switch (n) {
    case 1:
        System.out.println("one");
        break;
    default:
        System.out.println("other");
}
~~~

For `case 1:`, `getCaseKind() == STATEMENT` and `getStatements()` is a list that can include:
- `EXPRESSION_STATEMENT` for the print call.
- `BREAK` for `break;`.

For `default:`, the method also returns the statement list belonging to that branch.

### 7.2. An Empty Case Is Not an API Error

~~~java
switch (n) {
    case 0:
    case 1:
        System.out.println("small");
        break;
    default:
        System.out.println("other");
}
~~~

The AST typically has **two consecutive `CaseTree` nodes**:
- `case 0:` has an **empty statement list**.
- `case 1:` has **two statements**: the invocation and `break`.

This is traditional switch statement syntax allowing **fall-through**. It is **not AST-equivalent** to:

~~~java
case 0, 1 -> System.out.println("small");
~~~

Here there is **one `RULE` `CaseTree`** with **two labels**, and no colon-style fall-through.

### 7.3. A Colon Case Can Also Have Multiple Label Expressions

~~~java
case 1, 2:
    System.out.println("small");
    break;
~~~

This is **one `STATEMENT` `CaseTree`**, `getExpressions()` has **two expression nodes**, and `getStatements()` holds the statements. Distinguish **"multiple labels in one case"** from **"multiple consecutive case nodes"**.

### 7.4. A Switch Expression Can Still Use Colon Cases

In a switch expression, **colon** branches can also use `yield`:

~~~java
int result = switch (n) {
    case 0: yield 10;
    case 1, 2: yield 20;
    default: yield 30;
};
~~~

Here:
- The parent node is **`SwitchExpressionTree`**.
- The `CaseTree` nodes all have kind **`STATEMENT`**.
- `getStatements()` contains **`YieldTree`**.
- `getBody()` returns `null`.

**Important:** Do not equate "switch expression" with "every case must be `RULE`." **The parent switch kind** and **the case syntax form** are **two independent classification dimensions**.

## 8. Complete Java 17+ Example: Traversing `SwitchTree` and `CaseTree`

The following example creates **an in-memory Java source file**, invokes `javac` via `JavaCompiler`/`JavacTask`, and traverses the AST to read:
- Whether it is a switch statement or switch expression.
- Each list of **case label expressions**.
- Whether the syntax is **`RULE`** or **`STATEMENT`**.
- The **body** node kind or corresponding statement count.
- `yield` nodes inside block bodies.

Use JDK 17+ with the **`jdk.compiler` module**. No `Sample.java` file on disk is needed because the example uses `SimpleJavaFileObject`.

**Save to `SwitchAstReader17.java`:**

~~~java
import java.io.IOException;
import java.net.URI;
import java.util.List;
import java.util.stream.Collectors;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;
import com.sun.source.tree.CaseTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.ExpressionTree;
import com.sun.source.tree.SwitchExpressionTree;
import com.sun.source.tree.SwitchTree;
import com.sun.source.tree.Tree;
import com.sun.source.tree.YieldTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;

public final class SwitchAstReader17 {
    private static final String SOURCE = """
        class Sample {
            static String level(int n) {
                return switch (n) {
                    case 1, 2 -> "low";
                    case 3 -> {
                        int x = n + 1;
                        yield "value" + x;
                    }
                    default -> "other";
                };
            }

            static void log(int n) {
                switch (n) {
                    case 0:
                    case 1:
                        System.out.println("small");
                        break;
                    default:
                        System.out.println("big");
                }
            }

            static void arrows(int n) {
                switch (n) {
                    case 8, 9 -> System.out.println("near");
                    default -> {
                        System.out.println("far");
                    }
                }
            }
        }
        """;

    private static final class SourceFile extends SimpleJavaFileObject {
        SourceFile() {
            super(URI.create("string:///Sample.java"), JavaFileObject.Kind.SOURCE);
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return SOURCE;
        }
    }

    private static String labels(CaseTree c) {
        List<? extends ExpressionTree> labels = c.getExpressions();
        return labels.isEmpty()
                ? "default"
                : labels.stream()
                        .map(Object::toString)
                        .collect(Collectors.joining(", "));
    }

    private static void printCase(CaseTree c) {
        String payload;
        if (c.getCaseKind() == CaseTree.CaseKind.RULE) {
            Tree body = c.getBody();
            payload = "body=" + (body == null ? "null" : body.getKind().name());
            if (c.getStatements() != null) {
                throw new IllegalStateException(
                        "Arrow rule has statement list");
            }
        } else {
            payload = "statements=" + c.getStatements().size();
            if (c.getBody() != null) {
                throw new IllegalStateException(
                        "Colon case has a rule body");
            }
        }

        System.out.println("  labels=[" + labels(c) + "] form="
                + c.getCaseKind() + " " + payload);
    }

    public static void main(String[] args) throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "Use a JDK, not a stripped runtime");
        }

        JavacTask task = (JavacTask) compiler.getTask(
                null, null, null,
                List.of("-proc:none", "--release", "17"),
                null, List.of(new SourceFile()));

        for (CompilationUnitTree unit : task.parse()) {
            new TreePathScanner<Void, Void>() {
                @Override
                public Void visitSwitchExpression(
                        SwitchExpressionTree tree, Void p) {
                    System.out.println("SWITCH_EXPRESSION");
                    for (CaseTree c : tree.getCases()) {
                        printCase(c);
                    }
                    return super.visitSwitchExpression(tree, p);
                }

                @Override
                public Void visitSwitch(SwitchTree tree, Void p) {
                    System.out.println("SWITCH_STATEMENT");
                    for (CaseTree c : tree.getCases()) {
                        printCase(c);
                    }
                    return super.visitSwitch(tree, p);
                }

                @Override
                public Void visitYield(YieldTree tree, Void p) {
                    System.out.println("    yield expression="
                            + tree.getValue().getKind());
                    return super.visitYield(tree, p);
                }
            }.scan(unit, null);
        }
    }
}
~~~

### 8.1. Compiling and Running

~~~bash
javac -encoding UTF-8 --release 17 SwitchAstReader17.java
java SwitchAstReader17
~~~

**Exact stdout verified on JDK 24, compiled targeting `--release 17`:**

~~~text
SWITCH_EXPRESSION
  labels=[1, 2] form=RULE body=STRING_LITERAL
  labels=[3] form=RULE body=BLOCK
  labels=[default] form=RULE body=STRING_LITERAL
    yield expression=PLUS
SWITCH_STATEMENT
  labels=[0] form=STATEMENT statements=0
  labels=[1] form=STATEMENT statements=2
  labels=[default] form=STATEMENT statements=1
SWITCH_STATEMENT
  labels=[8, 9] form=RULE body=EXPRESSION_STATEMENT
  labels=[default] form=RULE body=BLOCK
~~~

### 8.2. Explaining the First Lines

**`SWITCH_EXPRESSION`**: the scanner reached the `SwitchExpressionTree` node of the `level` method.

**`labels=[1, 2] form=RULE body=STRING_LITERAL`**: a single `CaseTree` has two labels `1` and `2`; the direct body is the string literal expression `"low"`.

**`labels=[3] form=RULE body=BLOCK`**: what follows the arrow is a block, not a `YieldTree` directly.

**`yield expression=PLUS`**: the scanner continues traversing the block and finds `YieldTree` containing the string-concatenation expression `"value" + x`, node kind `PLUS`. Because `visitSwitchExpression` calls `super.visitSwitchExpression(...)`, traversal descends into child nodes.

**`labels=[default]`**: displayed by custom formatting when `getExpressions()` is empty; there is no `default` literal inside `getExpressions()` in Java 17.

### 8.3. Explaining the Colon-Style Switch Statement

**`labels=[0] form=STATEMENT statements=0`**: the first case is a separate label group with no statements between its colon and the next case.

**`labels=[1] form=STATEMENT statements=2`**: the second case contains a method invocation and `break`.

**`labels=[default] form=STATEMENT statements=1`**: the default branch contains one statement that prints to the screen.

That **case 0 has no statements** does not mean it is ignored at runtime: in a colon-style switch statement, execution can **fall through** to the statements of the following case. The AST displays syntactic structure without simulating full control flow.

### 8.4. Explaining the Arrow-Style Switch Statement

**`labels=[8, 9] form=RULE body=EXPRESSION_STATEMENT`**: what follows the arrow is an invocation statement.

**`labels=[default] form=RULE body=BLOCK`**: what follows the arrow is a block containing one statement.

**You should not expect `getBody()` to always return `ExpressionTree`**. The return type is `Tree` because a valid rule body can be an expression, statement, block, or throw.

### 8.5. Why Didn't the Scanner Read Other Files?

The source lives in the text block `SOURCE` and is wrapped in `SimpleJavaFileObject`. `JavacTask.parse()` turns the source into an AST. In this example, the program calls neither `task.analyze()` nor `task.generate()`, since only `switch` syntax is needed; generating `Sample.class` is unnecessary.

**Note:** `JavacTask.parse()` can still return a tree when the source has errors; in a production tool, use a diagnostic listener/collector and check for errors before trusting the structure or suggesting refactorings.

## 9. Cleanly Separating Labels and Bodies in a Code Analyzer

A processing method should inspect **`CaseKind` first**:

~~~java
static void inspectCase(CaseTree c) {
    if (c.getCaseKind() == CaseTree.CaseKind.RULE) {
        Tree body = c.getBody();
        if (body != null) {
            System.out.println("Arrow body kind=" + body.getKind());
        }
    } else {
        List<? extends StatementTree> statements = c.getStatements();
        if (statements != null) {
            System.out.println("Colon statement count="
                    + statements.size());
        }
    }
}
~~~

This is a **snippet inside a class**, requiring imports for `CaseTree`, `Tree`, `StatementTree`, and `List`. It avoids dereferencing `null` and does not assume a minimum statement count of 1.

### 9.1. Do Not Put Labels in the Same Node Set as Statements

A case label is **not** the "first statement" in `getStatements()`. Labels specify which branch matches and are read from `getExpressions()` or `getLabels()`. Conversely, `yield`, `break`, and method calls belong in **body/statements**, not in label expressions.

### 9.2. Do Not Confuse Label Count with `CaseTree` Count

~~~java
case 1, 2, 3 -> "group";
~~~

One `CaseTree`; `getExpressions().size() == 3` in the standard constant-expression scenario.

~~~java
case 1:
case 2:
case 3:
    System.out.println("group");
    break;
~~~

Three consecutive `CaseTree` nodes (as analyzed in the verified example), where earlier branches can have **empty statement lists**.

A tool counting "branches" must define what it wants to count:
- **Number of `CaseTree` nodes** (number of syntactic groups).
- **Number of label alternatives**.
- **Number of bodies containing statements**.
- Or **number of reachable execution paths** (deeper control-flow analysis).

Those numbers are not always equal.

## 10. Reading Modern Labels with `getLabels()` on Java 21+

Since Java 21, switch label kinds have grown richer:
- Constant labels, including the `null` literal.
- Pattern labels such as `case String s` or `case Integer n`.
- Default labels, including `case null, default`.
- `when` guards attached to a pattern case.

Thus **`CaseTree.getLabels()`** returns a list of **`CaseLabelTree`**, and `getGuard()` returns the guard condition when present.

### 10.1. Interfaces to Know

| Java 21+ API | Role |
| --- | --- |
| `CaseLabelTree` | Superinterface of current case labels |
| `ConstantCaseLabelTree` | Label that is a constant expression, including `null` |
| `PatternCaseLabelTree` | Pattern label; use `getPattern()` |
| `DefaultCaseLabelTree` | The `default` part of a label |
| `CaseTree.getLabels()` | Reads **all label alternatives** under a general type |
| `CaseTree.getGuard()` | Reads **the expression after `when`**, or `null` if absent |

### 10.2. Why Not Force `getExpressions()` to Handle Patterns?

`getExpressions()` returns `ExpressionTree`, whereas `PatternCaseLabelTree` holds a **`PatternTree`**, not a traditional constant label expression. Using `getLabels()` prevents tools from losing pattern or default information when handling new syntax.

**Version caution:** In some JDKs prior to Java 21, pattern-switch APIs carried **preview** status. This lesson requires still-applicable knowledge, so **production examples targeting Java 21+** use **stabilized APIs** and do not recommend enabling JDK 17 previews.

## 11. Complete Java 21+ Example: Patterns, Guards, `null`, and `default`

The following example also parses source **in memory**, using Java 21 syntax and the `getLabels()`/`getGuard()` APIs.

**Save as `SwitchLabelsReader21.java`:**

~~~java
import java.io.IOException;
import java.net.URI;
import java.util.List;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;
import com.sun.source.tree.CaseLabelTree;
import com.sun.source.tree.CaseTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.ConstantCaseLabelTree;
import com.sun.source.tree.PatternCaseLabelTree;
import com.sun.source.tree.SwitchExpressionTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;

public final class SwitchLabelsReader21 {
    private static final String SOURCE = """
        class ModernSample {
            static String describe(Object value) {
                return switch (value) {
                    case String s when s.length() > 3 -> "long text";
                    case Integer n -> "number";
                    case null, default -> "other";
                };
            }
        }
        """;

    private static final class SourceFile extends SimpleJavaFileObject {
        SourceFile() {
            super(URI.create("string:///ModernSample.java"),
                    JavaFileObject.Kind.SOURCE);
        }

        @Override
        public CharSequence getCharContent(boolean ignoreEncodingErrors) {
            return SOURCE;
        }
    }

    public static void main(String[] args) throws IOException {
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK required");
        }

        JavacTask task = (JavacTask) compiler.getTask(
                null, null, null,
                List.of("-proc:none", "--release", "21"),
                null, List.of(new SourceFile()));

        for (CompilationUnitTree unit : task.parse()) {
            new TreePathScanner<Void, Void>() {
                @Override
                public Void visitSwitchExpression(
                        SwitchExpressionTree tree, Void p) {
                    System.out.println("SWITCH_EXPRESSION");
                    for (CaseTree c : tree.getCases()) {
                        System.out.println("  labels count="
                                + c.getLabels().size() + " guard="
                                + (c.getGuard() == null
                                ? "none" : c.getGuard()));

                        for (CaseLabelTree label : c.getLabels()) {
                            String detail = switch (label) {
                                case ConstantCaseLabelTree constant ->
                                    "constant="
                                            + constant.getConstantExpression();
                                case PatternCaseLabelTree pattern ->
                                    "pattern=" + pattern.getPattern();
                                default -> "kind=" + label.getKind();
                            };
                            System.out.println("    " + detail);
                        }
                    }
                    return super.visitSwitchExpression(tree, p);
                }
            }.scan(unit, null);
        }
    }
}
~~~

### 11.1. Compiling and Running

~~~bash
javac -encoding UTF-8 --release 21 SwitchLabelsReader21.java
java SwitchLabelsReader21
~~~

**Exact stdout verified on JDK 24 with `--release 21`:**

~~~text
SWITCH_EXPRESSION
  labels count=1 guard=s.length() > 3
    pattern=String s
  labels count=1 guard=none
    pattern=Integer n
  labels count=2 guard=none
    constant=null
    kind=DEFAULT_CASE_LABEL
~~~

### 11.2. Explaining Each Branch

**`case String s when s.length() > 3`**:
- `getLabels()` has one `PatternCaseLabelTree`.
- `getPattern()` is `String s`.
- `getGuard()` is the expression `s.length() > 3`.
- The guard is a **separate `ExpressionTree`**, not a second label.

**`case Integer n`**:
- One `PatternCaseLabelTree`.
- `getGuard() == null`.
- Variable `n` is declared in the pattern.

**`case null, default`**:
- `getLabels().size() == 2`.
- One `ConstantCaseLabelTree` whose constant expression is the `null` literal.
- One `DefaultCaseLabelTree`, kind `DEFAULT_CASE_LABEL`.
- Do not treat this like an empty `getExpressions()` list as with a standalone `default`.

### 11.3. Why Does the Example Use a `switch` Over Label Objects?

The snippet:

~~~java
String detail = switch (label) {
    case ConstantCaseLabelTree constant -> "...";
    case PatternCaseLabelTree pattern -> "...";
    default -> "...";
};
~~~

uses **pattern matching for switch**, stabilized in Java 21. It is compiled with `--release 21` and is **not** part of the Java 17 program in Section 8. It demonstrates both **analyzing modern syntax** and **using valid Java 21 syntax in the tool itself**.

### 11.4. When Should You Inspect the Guard?

If you write a linter detecting missing condition checks or refactoring a pattern branch:
- Read the **pattern label** to know the type/variable.
- Read the **guard** to know the `when` condition if present.
- Read the **body** according to `CaseKind`.
- Do not fold `when` into `PatternTree` text via string manipulation.

Whether the guard has the right type, which scope pattern variables occupy, and whether it compiles are matters of **semantic analysis**; `parse()` only provides the syntax tree.

## 12. Reading Line/Column Positions and Exact Source Ranges

When building code navigation or error reporting, `toString()` is not enough to determine locations. Use **`Trees.getSourcePositions()`** together with **`CompilationUnitTree.getLineMap()`**.

### 12.1. Offset Positions

~~~java
SourcePositions positions =
        Trees.instance(task).getSourcePositions();

long start = positions.getStartPosition(unit, caseTree);
long end = positions.getEndPosition(unit, caseTree);
~~~

This is a **snippet inside a parsed compilation task**, requiring imports for `com.sun.source.util.Trees`, `SourcePositions`, and variables `task`, `unit`, `caseTree`. Offsets are measured in character units of the source file. An unavailable position can be **`Diagnostic.NOPOS`**; check before using.

### 12.2. Converting to Line Numbers

~~~java
if (start != Diagnostic.NOPOS && unit.getLineMap() != null) {
    long line = unit.getLineMap().getLineNumber(start);
    System.out.println("case starts at line " + line);
}
~~~

This is a **snippet** requiring `import javax.tools.Diagnostic`. `LineMap` returns source lines and columns, not UTF-8 byte counts. If you need an exact source slice for refactoring, keep the original **source contents** and slice using valid offset bounds rather than slicing `toString()` output.

### 12.3. Real Verification with Colon Cases Containing `yield`

A separate check on JDK 24 analyzed the source:

~~~java
int result = switch (n) {
    case 0: yield 10;
    case 1, 2: yield 20;
    default: yield 30;
};
~~~

AST output (extracting **`CaseKind`/labels/statements/line** from the test utility):

~~~text
kind=STATEMENT labels=0 stmts=1 first=YIELD line=4
kind=STATEMENT labels=1,2 stmts=1 first=YIELD line=5
kind=STATEMENT labels= stmts=1 first=YIELD line=6
~~~

The line numbers belong to the **specific test file** that placed the switch inside a class and method, not the line numbers of the abbreviated snippet above. Key point: **a switch expression can perfectly well contain `STATEMENT`-kind `CaseTree` nodes, with `YieldTree` inside `getStatements()`**.

## 13. Scanner: Avoiding Missed Nodes or Double Counting

### 13.1. Call `super` to Traverse Child Nodes

In the Section 8 example, each override ends with:

~~~java
return super.visitSwitchExpression(tree, p);
~~~

This allows the scanner to descend into **child nodes**, including case bodies and `yield`. Replacing it with `return null` can **miss nested switches, yields, and body expressions**, depending on your visitor design.

### 13.2. Do Not Process Cases Twice by Mistake

If you:
1. Loop over `tree.getCases()` in `visitSwitchExpression` and increment `count`.
2. Also override `visitCase` and increment `count`.
3. Then call `super.visitSwitchExpression`.

Each `CaseTree` will be counted **twice**. Choose either:
- **Strategy A:** aggregate directly in `visitSwitch`/`visitSwitchExpression` and use `visitCase` only for needed child analysis; or
- **Strategy B:** override `visitCase` once and inspect the parent via `TreePathScanner.getCurrentPath()`, without looping and incrementing again.

### 13.3. Nested Switches

~~~java
switch (a) {
    case 1 -> {
        switch (b) {
            case 2 -> System.out.println("nested");
            default -> System.out.println("other");
        }
    }
    default -> { }
}
~~~

Two `SwitchTree` nodes are nested. `TreePathScanner` maintains the **parent–child path**, letting you tell which switch owns a case. Do not rely on a single global `currentSwitch` field and forget to restore it upon exiting a nested switch.

### 13.4. `TreeScanner` or `TreePathScanner`?

| Tool | When Is It Useful? |
| --- | --- |
| `TreeScanner<R,P>` | Traversing nodes and collecting simple data without needing ancestor paths |
| `TreePathScanner<R,P>` | Needing the **path to the current node**, using `Trees.getElement(...)`, or semantic info |
| Direct `TreeVisitor` | Wanting low-level control over every node without default scanning |

The lesson's examples choose `TreePathScanner` because it scales cleanly to multi-file and nested analysis tools.

## 14. An AST Parser Is Not a Semantic Checker

### 14.1. `parse()` Reads Structure Only

`JavacTask.parse()` builds an AST from source; it does not fully verify:
- Whether the switch selector type is valid.
- Whether case constants have duplicate values.
- Whether a pattern is dominated/shadowed or whether coverage is exhaustive.
- Whether a `yield` expression's type matches the switch expression.
- Whether pattern variables are in valid scope.
- What value constant folding of a case expression produces.

To resolve these semantic questions, call `analyze()` on a suitable compilation task and use `Trees`/`TypeMirror`/`Element` alongside diagnostics when needed. Do not write a linter claiming "the switch compiled cleanly" just because `parse()` returned a `CompilationUnitTree`.

### 14.2. Collecting and Checking Diagnostics

One way to configure the compiler:

~~~java
DiagnosticCollector<JavaFileObject> diagnostics =
        new DiagnosticCollector<>();

JavaCompiler.CompilationTask compilation =
        compiler.getTask(
                null, fileManager, diagnostics, options, null, sources);

JavacTask task = (JavacTask) compilation;
Iterable<? extends CompilationUnitTree> units = task.parse();
~~~

This is a **snippet**; variables `compiler`, `fileManager`, `options`, and `sources` must be prepared, along with importing `javax.tools.DiagnosticCollector` and `JavaFileObject`. Use diagnostics to check for errors and inspect source locations.

**Note:** When analyzing code with many errors, `javac` may produce `ErroneousTree` nodes or incomplete information. A production tool must **handle missing or malformed trees defensively**, without throwing NPEs or making invalid refactorings.

### 14.3. Do Not Use Regex Instead of a Parser

A regex looking for `case .* ->` easily gets fooled by:
- `"case 1 ->"` inside a string literal.
- Comments.
- Nested switches.
- Pattern guards with complex expressions.
- Multiline blocks.
- `case null, default` syntax.
- Line breaks and Unicode escapes.

The compiler AST solves much of this syntactic complexity. When modifying source while preserving comments and whitespace, you can combine **AST + source ranges**, though a careful rewrite/refactoring mechanism is still required.

## 15. Common Mistakes When Reading `CaseTree`

| Mistake | What Can Go Wrong | Correct Approach |
| --- | --- | --- |
| Overriding only `visitSwitch` | Misses switch expressions | Override `visitSwitchExpression` as well |
| Treating every case as `RULE` | `getBody()` returns `null` for colon cases | Check `getCaseKind()` |
| Calling `getStatements().size()` on an arrow case | `NullPointerException` | Use `getBody()` when `RULE` |
| Assuming every `RULE` body is an `ExpressionTree` | Fails on `BlockTree`, `ThrowTree`, `ExpressionStatementTree` | Check `Tree.Kind` or `instanceof` |
| Assuming `yield` is always the direct body | Skips blocks containing `YieldTree` | Traverse children of `BlockTree` |
| Using deprecated `getExpression()` | Loses labels after the first | Use `getExpressions()` / `getLabels()` |
| Assuming `getExpressions().isEmpty()` always means standalone default | Cannot represent modern syntax fully | On Java 21+, use `getLabels()` |
| Counting `case 0: case 1:` as one `CaseTree` | Wrong node count in colon grouping | Iterate `getCases()` and test |
| Mistaking `case 1, 2 ->` for two `CaseTree` nodes | Miscounts syntactic groups | One `CaseTree` with two label expressions |
| Using `getStatements()` to read `case -> { ... }` | Misses statements inside the block | Call `getBody()`, then cast to `BlockTree` if applicable |
| Treating the AST as evaluated constant results | Misdiagnoses case values | Combine with semantic analysis |
| Calling `Tree.toString()` and running regex | Breaks on comments/formatting/nesting | Traverse typed nodes and source positions |
| Using `getLabels()` in `--release 17` code | Preview/version-specific API; not stable for older targets | Use stable Java 21+ or `getExpressions()` for classic Java 17 code |
| Treating `getGuard()` as a label | Mixes up label count and `when` condition | Read the guard separately |
| Ignoring `Diagnostic.NOPOS` | Invalid offsets, potential crash when slicing source | Validate position values |
| Treating successful parse as valid code | Misses type, dominance, and exhaustiveness errors | Check diagnostics and semantic analysis |
| Using `com.sun.tools.javac.*` implementation internals | JDK compatibility risk | Use documented `com.sun.source.*` APIs |
| Running tool on a runtime missing `jdk.compiler` | `ToolProvider.getSystemJavaCompiler()` can be `null` | Run on a JDK or runtime containing the compiler module |

## 16. Java 14 Context and Language Evolution Over Time

### 16.1. Why Is Java 14 a Milestone?

**JEP 361** standardized switch expressions in Java 14:
- A switch can **return a value**.
- `->` branches prevent unintended fall-through in the common case.
- A switch expression block can use **`yield`** to deliver a value to the switch.
- The compiler AST provides `SwitchExpressionTree` and `YieldTree`.

This is **still current knowledge**, not an obsolete feature. Using `yield` must also be distinguished from `return`: `yield` delivers a value out of the **switch expression**, whereas `return` returns from the enclosing method or lambda.

### 16.2. Java 21 Expands the Label Set

**Pattern matching for switch** was standardized in Java 21. The AST must distinguish:
- Constant case labels.
- Pattern case labels.
- `default` labels.
- `when` guards.

On Java 21+, `CaseTree.getLabels()` and `getGuard()` are the right ways to read them. Do not teach **Java 17 preview flags** as the standard approach for modern projects.

### 16.3. Which APIs Should Be Avoided?

- **Deprecated `CaseTree.getExpression()`:** do not build new tools depending on it.
- Unexported internal compiler implementation classes: do not rely on member fields specific to one build.
- Preview pattern switch syntax from older JDKs: do not use as an official model.
- Regex string parsing instead of typed ASTs when structure matters.

Instead, choose an **explicit target JDK level** and follow the Javadoc of that version.

## 17. Practice Exercises with Answers

### Exercise 1 — Identifying the Parent Node

~~~java
String v = switch (n) {
    case 1 -> "one";
    default -> "other";
};
~~~

**Question:** Is the switch AST node a `SwitchTree` or a `SwitchExpressionTree`?

**Answer:** `SwitchExpressionTree`, because the switch produces a value assigned to `v`. The child branches are still `CaseTree` nodes.

### Exercise 2 — Two Labels in One Case

~~~java
case 1, 2 -> "small";
~~~

**Question:** How many `CaseTree` nodes are there? What is `getExpressions().size()` in Java 17?

**Answer:** One `CaseTree`; two expression labels, so the size is **2**.

### Exercise 3 — What Is the Rule Body?

~~~java
case 1 -> {
    yield "one";
}
~~~

**Answer:** `getCaseKind() == RULE`; `getBody().getKind() == BLOCK`. `YieldTree` is **inside the block**, not the direct body.

### Exercise 4 — Colon Case and `null`

~~~java
case 0:
case 1:
    System.out.println("small");
    break;
~~~

**Answer:** `CaseTree` for `case 0:` is `STATEMENT` and has **0 statements** in the example; `case 1:` has **2 statements**. `getBody() == null` for both.

### Exercise 5 — `getStatements` Error

~~~java
if (caseTree.getStatements().size() > 0) {
    // ...
}
~~~

**Question:** Why is this code prone to crashing?

**Answer:** If the case uses `->`, `getStatements()` returns `null`. Check `getCaseKind()` first, then use `getBody()` or `getStatements()` accordingly.

### Exercise 6 — `default` on Java 21+

~~~java
case null, default -> "other";
~~~

**Question:** How many elements does `getLabels()` return and of what types?

**Answer:** **2**: a `ConstantCaseLabelTree` for `null` and a `DefaultCaseLabelTree` for `default`. Do not infer from `getExpressions()` that this is merely a standalone default.

### Exercise 7 — Is a Guard a Second Label?

~~~java
case String s when s.length() > 3 -> "long";
~~~

**Answer:** No. `getLabels()` has **one pattern label**, while `getGuard()` returns the **`ExpressionTree`** representing `s.length() > 3`.

### Exercise 8 — Colon Case Inside a Switch Expression

~~~java
int out = switch (n) {
    case 1: yield 10;
    default: yield 0;
};
~~~

**Answer:** The parent node is `SwitchExpressionTree`, each `CaseTree` has `CaseKind.STATEMENT`, and `getStatements()` contains `YieldTree`. You cannot infer `CaseKind.RULE` solely from the parent node type.

### Exercise 9 — Checking Syntax Analysis Errors

You call `task.parse()` and receive a `CompilationUnitTree`. Can you claim the code compiles cleanly, has no missing cases, and has no duplicate case labels?

**Answer:** **No.** `parse()` provides the AST; type validation, exhaustiveness, and duplicate constant checks require diagnostics and semantic analysis.

### Exercise 10 — Counting Label Alternatives

A tool counts `case` elements in:

~~~java
switch (n) {
    case 1, 2 -> System.out.println("a");
    case 3 -> System.out.println("b");
    default -> System.out.println("c");
}
~~~

**Answer:** **3 `CaseTree` nodes**, yet **4 label alternatives** if counting `default` as one alternative alongside `1`, `2`, and `3` individually. The tool must specify what it intends to count.

### Exercise 11 — Choosing APIs Targeting Java 17

A linter application is compiled with `--release 17` and only needs to read `case` branches with traditional constant labels.

**Answer:** `CaseTree.getExpressions()` together with `getCaseKind()`, `getBody()`, and `getStatements()`. Do not use Java 21 APIs in code targeting Java 17.

### Exercise 12 — Locating Source

You need to highlight the exact line of `case 3 ->` when displaying a diagnostic.

**Answer:** `Trees.instance(task).getSourcePositions().getStartPosition(unit, caseTree)`, then `unit.getLineMap().getLineNumber(start)` when the position is valid and not `Diagnostic.NOPOS`.

## 18. Checklist When Writing a Switch Analysis Tool

- [ ] Use the **`jdk.compiler` Compiler Tree API**, not compiler implementation internals.
- [ ] Override both **`visitSwitch`** and **`visitSwitchExpression`** when scanning all switches.
- [ ] Distinguish the **parent node** from each case's **`CaseKind`**.
- [ ] For **`RULE`**, read `getBody()` and check the kind before casting.
- [ ] For **`STATEMENT`**, read `getStatements()` and accept empty lists.
- [ ] Read all expression labels with **`getExpressions()`** when targeting Java 17.
- [ ] Do not use deprecated **`getExpression()`**.
- [ ] For **Java 21+** targets, use **`getLabels()`** to support constant, pattern, null, and default labels.
- [ ] Read **`getGuard()`** separately; do not treat guards as labels.
- [ ] Distinguish `case 1, 2 ->` from `case 1: case 2:`.
- [ ] For switch expressions, handle `YieldTree` both inside `BlockTree` and in colon case statement lists.
- [ ] Use a scanner strategy that **avoids double counting** and does not miss nested switches.
- [ ] When modifying source, use **`SourcePositions`/`LineMap`** and check `NOPOS`.
- [ ] Include diagnostics and semantic analysis when concluding whether code is valid.
- [ ] Compile and test the tool with the **appropriate `--release`**; do not use preview syntax by default.
- [ ] Test on source with `default`, multiple labels, empty statement lists, blocks, throws, yields, patterns, and guards.
- [ ] Do not treat `Tree.toString()` as an exact representation of source or a parser replacement.
- [ ] Do not conclude a case definitely executes at runtime solely from the AST; that is a separate control-flow/runtime problem.

## 19. Summary

**Reading case bodies and labels** means combining the right APIs:

1. **`SwitchTree` / `SwitchExpressionTree`** for the switch node; call `getCases()` to obtain `CaseTree` nodes.
2. **`CaseTree.getCaseKind()`** to distinguish **`RULE` (`->`)** and **`STATEMENT` (`:`)**.
3. **`getBody()`** for `RULE`; the body may be an expression, block, statement, or throw.
4. **`getStatements()`** for `STATEMENT`; the list can be empty and can contain `YieldTree` when the parent node is a switch expression.
5. **`getExpressions()`** for label expressions in Java 17 APIs; **do not use deprecated `getExpression()`**.
6. **`getLabels()` and `getGuard()` from Java 21** to fully handle constant/pattern/null/default labels and `when`.
7. **`TreePathScanner`, `SourcePositions`, and diagnostics** to scale from an exercise into a serious source analysis tool.

**Linter correctness** requires not confusing label count with `CaseTree` count, not omitting `default` branches, not calling body APIs for the wrong `CaseKind`, and not assuming a parsed tree proves program validity. These principles remain valid across current JDKs.

**Official, still-applicable sources:**
- [Oracle Java SE 25 — CaseTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): `getLabels`, `getGuard`, `getExpressions`, `getBody`, `getStatements`, `getCaseKind`.
- [Oracle Java SE 17 — CaseTree](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): label expression and body APIs suited to Java 17.
- [Oracle Java SE 25 — SwitchTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/SwitchTree.html): switch statement AST.
- [Oracle Java SE 25 — SwitchExpressionTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/SwitchExpressionTree.html): switch expression AST.
- [Oracle Java SE 25 — Package com.sun.source.tree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/package-summary.html): modern labels and AST nodes.
- [Oracle Java SE 21 — Module jdk.compiler](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/module-summary.html): Compiler Tree API public surface.
- [Oracle Java SE 25 — JavacTask](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html): `parse()` and `analyze()`.
- [Oracle Java SE 25 — SourcePositions](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/SourcePositions.html): reading AST positions.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): standardized feature since Java 14.
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): pattern switches stabilized in Java 21.
