# `TreeVisitor` and `TreeScanner` for Switch Expressions and `yield` in the Java Syntax Tree (Java 14+)

## 1. Why Understand the Syntax Tree of a Switch Expression?

In modern Java, `switch` can be either a **statement** (`switch statement`) or a **value-producing expression** (`switch expression`). Inside a switch expression, `yield` transfers a value from a branch back to the entire `switch` expression. These constructs are especially significant when writing source code analysis tools, linters, refactoring tools, code rule checkers, or compiler plugins.

Consider the example:

```java
int score = switch (level) {
    case 1 -> 10;
    case 2 -> {
        int temporary = 20;
        yield temporary;
    }
    default -> 0;
};
```

We might want to ask:

- How many **switch expressions** does the snippet have, as distinct from **switch statements**?
- Does the `case 1 -> 10` branch create a `YieldTree` node?
- Where does `yield temporary;` appear in the AST?
- How do we traverse every child node without forgetting selectors, case bodies, or nested expressions?
- If we need to analyze a single node, should we use **`TreeVisitor`** or **`TreeScanner`**?
- Why are there newer visitor methods such as `visitSwitchExpression` and `visitYield`?

Those questions belong to the **Java Compiler Tree API** in the **`jdk.compiler`** module, with interfaces in `com.sun.source.tree` and utility visitors in `com.sun.source.util`. These APIs remain maintained in modern JDKs; there is no need to access internal implementation classes `com.sun.tools.javac.tree.JCTree` for standard tasks.

**Lesson focus:** use `TreeVisitor` to dispatch by node kind, use `TreeScanner` to traverse the entire tree, and properly handle **`SwitchExpressionTree`, `YieldTree`, `SwitchTree`, and `CaseTree`**.

### Version Milestones and Still-Applicable Knowledge

- **Switch expressions and `yield` were standardized in Java 14** under JEP 361. They underwent preview in earlier releases, but **current guidance does not require `--enable-preview`**.
- The Tree API of `jdk.compiler` includes `TreeVisitor.visitSwitchExpression(...)`, `visitYield(...)`, and corresponding nodes. They exist and are supported in JDK 17, 21, and 25.
- The hands-on code below uses stable syntax/APIs, compiled with **`javac --release 17`**, and also tested with **`--release 14`** on a modern JDK.
- Do not use obsolete approaches such as returning switch expression results via `break value;` from old preview stages, or the **deprecated** `CaseTree.getExpression()`.

## 2. From Java Code to an Abstract Syntax Tree (AST)

An **Abstract Syntax Tree** is a structure representing source code syntax using nodes, where each node has a kind and parent–child relationships.

For example, given:

```java
int answer = switch (x) {
    case 1 -> 10;
    case 2 -> {
        yield x * 2;
    }
    default -> -1;
};
```

Simplified diagram:

```text
VariableTree: answer
└── SwitchExpressionTree  [Kind.SWITCH_EXPRESSION]
    ├── selector: IdentifierTree(x)
    ├── CaseTree [CaseKind.RULE]
    │   ├── label: 1
    │   └── body: LiteralTree(10)
    ├── CaseTree [CaseKind.RULE]
    │   ├── label: 2
    │   └── body: BlockTree
    │       └── YieldTree [Kind.YIELD]
    │           └── value: BinaryTree(x * 2)
    └── CaseTree [CaseKind.RULE]
        ├── label: default
        └── body: UnaryTree(-1)
```

This diagram shows only the relevant nodes for learning, not a complete dump for every compiler/JDK. The important points are:

1. **`SwitchExpressionTree`** represents the **entire** `switch (...) { ... }` expression.
2. Its **`getExpression()`** is the **selector** (here `x`), not the final result of the switch.
3. **`getCases()`** is the list of `CaseTree` nodes.
4. A case of the form `-> expression`: the body is directly an **expression tree**, with no explicit `yield` statement.
5. A case of the form `-> { ... yield expression; }`: the body is a `BlockTree` containing a **`YieldTree`** inside.
6. `YieldTree.getValue()` yields the **expression** placed after the `yield` keyword.

### Overview of Node Types

| AST Type | What Is It? | `getKind()` | Visitor Method |
| --- | --- | --- | --- |
| `SwitchExpressionTree` | **Value-returning** `switch` | `Tree.Kind.SWITCH_EXPRESSION` | `visitSwitchExpression` |
| `SwitchTree` | **Statement** `switch` | `Tree.Kind.SWITCH` | `visitSwitch` |
| `CaseTree` | A `case`/`default` branch | `Tree.Kind.CASE` | `visitCase` |
| `YieldTree` | A `yield expression;` statement | `Tree.Kind.YIELD` | `visitYield` |
| `BlockTree` | A `{ ... }` statement block | `Tree.Kind.BLOCK` | `visitBlock` |
| `BreakTree` | A `break;` statement | `Tree.Kind.BREAK` | `visitBreak` |
| `ReturnTree` | A `return ...;` statement | `Tree.Kind.RETURN` | `visitReturn` |

**Do not lump `SwitchExpressionTree` and `SwitchTree` together just because both use the `switch` keyword**. If a linter overrides only `visitSwitch(SwitchTree, ...)`, it **misses switch expressions**.

## 3. `TreeVisitor<R, P>`: Visitor Dispatch by Node Type

The interface:

```java
com.sun.source.tree.TreeVisitor<R, P>
```

provides a set of `visitXxx(node, p)` methods. When you call:

```java
R result = node.accept(visitor, parameter);
```

the node dispatches control to the visitor method matching the **actual runtime type of the node**. This is the *visitor pattern*.

Two generic type parameters:

- **`R`**: the return type of a visit. If no return value is needed, use `Void`.
- **`P`**: the type of an extra parameter passed through visits; if unused, use `Void`.

Example returning a `String`:

```java
TreeVisitor<String, Void> classifier = ...;
String description = node.accept(classifier, null);
```

This is a **snippet**: `node` and `classifier` must already exist. This pattern is handy when you want to know whether a single node is a switch expression or a switch statement without **traversing all descendants**.

### Two Methods Specific to Java 14+

```java
R visitSwitchExpression(SwitchExpressionTree node, P p)
R visitYield(YieldTree node, P p)
```

Alongside these, `visitSwitch(SwitchTree node, P p)` already existed for switch statements.

**Watch out for Java's evolution:** The `TreeVisitor` Javadoc warns that **new node types may be added in future Java releases**, meaning a class that **implements `TreeVisitor` directly** can break source compatibility on JDK upgrades because it would have to implement newly added methods.

For everyday analysis code, you should:

- Extend **`SimpleTreeVisitor<R,P>`** when you only need dispatch and handling for a few node kinds.
- Extend **`TreeScanner<R,P>`** when you need to **traverse an entire subtree**.
- Extend **`TreePathScanner<R,P>`** when you need to know the parent nodes / path of the current node.
- Implement `TreeVisitor` directly only if you have a specific reason and are prepared to maintain all methods as JDKs add new node types.

### `SimpleTreeVisitor` Is Not a Full-Tree Scanner

Example:

```java
TreeVisitor<String, Void> classifier =
        new SimpleTreeVisitor<String, Void>("other") {
    @Override
    public String visitSwitchExpression(
            SwitchExpressionTree node, Void p) {
        return "expression";
    }

    @Override
    public String visitSwitch(SwitchTree node, Void p) {
        return "statement";
    }
};
```

This is a **snippet** requiring imports from `com.sun.source.tree` and `com.sun.source.util`. For a `SwitchExpressionTree`, `node.accept(classifier, null)` returns `"expression"`. For a `SwitchTree`, it returns `"statement"`. For any non-overridden node kind, `SimpleTreeVisitor("other")` supplies the default value.

**`SimpleTreeVisitor` does not automatically find every switch in a source file.** To descend from `CompilationUnitTree` into classes, methods, blocks, expressions, and yields, use `TreeScanner`.

## 4. `TreeScanner<R,P>`: Automatic Descent into Child Nodes

`com.sun.source.util.TreeScanner<R,P>` is an implementation of `TreeVisitor` designed to **traverse child nodes**.

Usage:

```java
class CountingScanner extends TreeScanner<Void, Void> {
    int switchExpressions;

    @Override
    public Void visitSwitchExpression(
            SwitchExpressionTree node, Void unused) {
        switchExpressions++;
        return super.visitSwitchExpression(node, unused);
    }
}
```

This example is a snippet inside a file with appropriate imports. The line `super.visitSwitchExpression(node, unused)` **is crucial**: it lets the scanner continue traversing **the selector and child cases**, including nested switch expressions, yields inside blocks, and subexpressions.

After instantiating the scanner:

```java
CountingScanner scanner = new CountingScanner();
scanner.scan(compilationUnit, null);
System.out.println(scanner.switchExpressions);
```

`compilationUnit` must be a `CompilationUnitTree` obtained from the Java compiler. This counts all `SWITCH_EXPRESSION` nodes in the supplied tree, not just switches at predetermined locations.

### What Happens If You Forget `super.visitXxx(...)`?

Suppose:

```java
@Override
public Void visitSwitchExpression(
        SwitchExpressionTree node, Void p) {
    switchExpressions++;
    return null; // Does not traverse descendants!
}
```

This snippet illustrates **intentionally stopping traversal**. The scanner records the switch expression at the current node, but **does not descend into its cases and yields**. It will also miss any nested switch expression inside one of its case branches.

Sometimes skipping children is intentional (e.g., pruning irrelevant subtrees); however, if your task is to **count everything**, you must call `super` or explicitly scan all children yourself.

### How Does `TreeScanner` Return Values?

Per the Javadoc, default visit methods typically:

- Traverse child nodes in **left-to-right order**.
- When multiple children exist, combine results via `reduce(R r1, R r2)`.
- The default `reduce` typically retains the result of the **last scanned child node**, rather than summing counts automatically.

Therefore, **do not simply override `visitYield` to `return 1` and assume `scanner.scan(unit, null)` returns the total yield count**. For counting tasks, there are two options:

1. **Use counter fields inside the scanner** (as in the Section 8 program) with `TreeScanner<Void,Void>`.
2. Or design `TreeScanner<Integer,Void>` with `visitYield`, `reduce`, and default values consistently implemented to sum across the tree.

The first approach is clearer and less error-prone for newcomers to the Compiler Tree API.

## 5. `SwitchExpressionTree` vs. `SwitchTree`: Differences in the AST

There are two valid source forms:

```java
// Switch expression: produces a value.
int code = switch (x) {
    case 1 -> 10;
    default -> 0;
};

// Switch statement: performs actions.
switch (x) {
    case 1 -> System.out.println("one");
    default -> System.out.println("other");
}
```

This is a **snippet inside a method with variable `x`**. First notice: **using `->` does not automatically turn a switch statement into a switch expression**. You must look at the **syntactic role of the entire switch**.

| Criterion | `SwitchExpressionTree` | `SwitchTree` |
| --- | --- | --- |
| Syntactic origin | `return switch (...) { ... };`, `var v = switch (...) ...` | `switch (...) { ... }` as a statement |
| Superinterface | `ExpressionTree` | `StatementTree` |
| `Tree.Kind` | `SWITCH_EXPRESSION` | `SWITCH` |
| Visitor | `visitSwitchExpression(...)` | `visitSwitch(...)` |
| Selector | `getExpression()` | `getExpression()` |
| Cases | `getCases()` | `getCases()` |
| Uses `yield` | Yes, to return a value from a block or statement group | No, a switch statement itself is not a yield target |
| Uses `break;` | Does not use `break` to produce a value | Can use `break;` per switch statement syntax |

**`yield` delivers a value to the nearest valid enclosing switch expression** (per JLS control-flow rules); it does not act as a `return` from the method. A switch expression can appear inside a `return`, an assignment, or a larger expression; `yield` completes only **that switch expression**.

### Two APIs to Read Switch Expression Data

```java
ExpressionTree selector = node.getExpression();
List<? extends CaseTree> cases = node.getCases();
```

This snippet assumes `node` has type `SwitchExpressionTree` with `List` and tree types imported.

- `getExpression()` is the expression inside `switch(selector)`.
- `getCases()` is the list of `CaseTree` nodes, not a "list of result values."
- To know what a case returns, you must examine **`CaseTree.getBody()`**, `getStatements()`, `YieldTree.getValue()`, and child expressions; you cannot call `getCases().size()` and deduce runtime results.

**An AST reflects syntax.** It does not evaluate the selector, know runtime variable values, execute branches, or compute final results when code uses variables or methods.

## 6. `CaseTree`: Distinguishing `->` Branches and `:` Branches

`CaseTree` provides:

```java
CaseTree.CaseKind getCaseKind()
Tree getBody()
List<? extends StatementTree> getStatements()
```

**Do not confuse `CaseKind.STATEMENT` with `SwitchTree`**: `CaseKind.STATEMENT` means a **colon-labeled `case :`**, which can appear **right inside a switch expression**.

### 6.1. `CaseKind.RULE`: Arrow `->` Branch

Example:

```java
return switch (x) {
    case 1 -> 10;
    case 2 -> {
        yield x * 2;
    }
    default -> -1;
};
```

All three cases satisfy:

```java
caseTree.getCaseKind() == CaseTree.CaseKind.RULE
```

Yet `getBody()` returns different node types:

- `case 1 -> 10`: a **`LiteralTree`**, which is an `ExpressionTree`.
- `case 2 -> { yield x * 2; }`: a **`BlockTree`**, containing a `YieldTree`.
- `default -> -1`: a **`UnaryTree`**, which is an `ExpressionTree`.

For a `RULE` case, `getStatements()` returns **`null`**, so the following code fails:

```java
// Anti-pattern: throws NullPointerException on a RULE case.
for (StatementTree statement : caseTree.getStatements()) {
    ...
}
```

The right way is to check `getCaseKind()` and inspect `getBody()` when it is `RULE`.

### 6.2. `CaseKind.STATEMENT`: Colon `:` Branch

Example:

```java
return switch (x) {
    case 1:
        yield "one";
    default:
        yield "other";
};
```

This is still a **switch expression**, even though the cases use colons `:`. With `CaseKind.STATEMENT`:

- `getStatements()` returns the statement list for that case, e.g., containing a `YieldTree`.
- `getBody()` returns **`null`**.
- Your code must understand **statement-group** structure and switch expression completion rules. Never equate every `:` case with a switch statement.

Example handling both forms:

```java
@Override
public Void visitCase(CaseTree node, Void p) {
    if (node.getCaseKind() == CaseTree.CaseKind.RULE) {
        Tree body = node.getBody();          // Could be an expression, block...
        // Handle depending on body type.
    } else {
        List<? extends StatementTree> list = node.getStatements();
        // Handle statements in this group.
    }
    return super.visitCase(node, p);        // Still scan all child nodes.
}
```

This is a **snippet** requiring imports for `Tree`, `StatementTree`, `CaseTree`, and `List`. It only illustrates the API shape; for counting tasks, `TreeScanner` traverses children automatically without manually calling `scan` on each member.

### Case Labels in Modern Java

- `CaseTree.getExpressions()` returns **constant case label expressions** per the API; for a default case, the list can be empty. It works well for classic cases (like `case 1, 2`), but does not cover all modern pattern label kinds.
- `CaseTree.getExpression()` is **deprecated**: do not use it as a new access pattern, since a case can have multiple labels and it returns only the first.
- Starting in **Java 21**, `CaseTree.getLabels()` and `CaseLabelTree` interfaces handle modern switch label forms, including patterns and `default`, **not a stable API for programs that must remain compatible with Java 14/17**.
- For tools analyzing Java 21+ pattern switches, rely on `getLabels()` when the target JDK supports it. In this Java 14/17 lesson, the examples focus on constant-label switches and avoid preview APIs.

## 7. `YieldTree`: When Does a `yield` Node Exist?

A `YieldTree` represents precisely the statement:

```java
yield expression;
```

Main API:

```java
ExpressionTree getValue()
```

**Example:**

```java
case 2 -> {
    int twice = x * 2;
    yield twice;
}
```

In the AST, `yield twice;` creates a **`YieldTree`**; `getValue()` returns an `IdentifierTree` for `twice`, **not** the block and not the runtime result of `twice`.

Conversely:

```java
case 1 -> 10;
```

is a **direct expression body**, **needing no `yield`**, so **there is no `YieldTree` in this case**. This is why counting "each rule case as one yield" is wrong.

### Similar-Looking Statements Do Not All Create `YieldTree`

| Syntax | AST Node | Meaning |
| --- | --- | --- |
| `yield x;` | `YieldTree` | Supplies `x` as the value of the enclosing switch expression |
| `return x;` | `ReturnTree` | Returns from the matching method or lambda; different semantics |
| `break;` | `BreakTree` | Exits the statement target; does not produce a switch expression value |
| `throw new RuntimeException();` | `ThrowTree` | Exits by throwing an exception |
| `case 1 -> 10` | Expression tree in `CaseTree.getBody()` | Arrow-rule expression without a yield statement |
| `case 2 -> { yield x; }` | `BlockTree` containing `YieldTree` | Block needs `yield` to supply a value |

**Do not use the old preview syntax `break 123;`** to return a switch expression value. That was an experiment before Java 14 standardized `yield`, and is not valid current syntax.

### Visiting `yield` in a Scanner

```java
@Override
public Void visitYield(YieldTree node, Void p) {
    System.out.println("yield expression: " + node.getValue());
    return super.visitYield(node, p);
}
```

This snippet prints the **syntactic structure** via `toString()`, not a computed runtime value. Call `super.visitYield` to continue traversing **the expression inside the yield**, because that expression itself might contain nodes of interest.

### Avoid Confusing a Subexpression with the Value of the Whole Switch

A switch expression can contain:

```java
int answer = switch (x) {
    case 1 -> 10;
    default -> {
        int value = compute();
        yield value;
    }
};
```

`YieldTree.getValue()` gives the AST of the identifier `value`. It **does not automatically resolve symbols or evaluate `compute()`**. If a tool needs types, symbols, or flow analysis, it must use the compiler's semantic phase, `Trees`, `TreePath`, and the corresponding APIs; syntactic `TreeScanner` alone is not enough.

## 8. Complete Java 17+ Program: Classifying with `TreeVisitor`, Counting with `TreeScanner`

The program below **does not modify any source file in your project**. It creates a Java code string in memory and asks the Java Compiler API to parse it into a `CompilationUnitTree`.

The sample source contains:

1. A **switch expression** with a direct rule body (`case 1 -> 10`) and two blocks containing `yield`.
2. A **switch expression** using colon statement groups with two `yield` statements.
3. A **switch statement** using arrow rules to print to the console if executed (though the program **only parses** it, without executing it).

After scanning, the scanner must count **2 switch expressions, 1 switch statement, 4 yield nodes, 5 rule cases, 2 colon cases, and 1 arrow expression body**.

Create **`SwitchTreeScannerDemo.java`**:

```java
import com.sun.source.tree.*;
import com.sun.source.util.JavacTask;
import com.sun.source.util.SimpleTreeVisitor;
import com.sun.source.util.TreeScanner;
import java.net.URI;
import java.util.ArrayList;
import java.util.List;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;

public class SwitchTreeScannerDemo {
    static class Counter extends TreeScanner<Void, Void> {
        int expressions;
        int statements;
        int yields;
        int rules;
        int statementGroups;
        int arrowExpressionBodies;
        List<String> descriptions = new ArrayList<>();

        // Direct TreeVisitor only classifies the node passed in.
        TreeVisitor<String, Void> dispatcher =
                new SimpleTreeVisitor<String, Void>("other") {
                    @Override
                    public String visitSwitchExpression(
                            SwitchExpressionTree node, Void p) {
                        return "expr:" + node.getCases().size();
                    }
                    @Override
                    public String visitSwitch(SwitchTree node, Void p) {
                        return "stmt:" + node.getCases().size();
                    }
                };

        @Override
        public Void visitSwitchExpression(
                SwitchExpressionTree node, Void p) {
            expressions++;
            descriptions.add(node.accept(dispatcher, null));
            return super.visitSwitchExpression(node, p);
        }

        @Override
        public Void visitSwitch(SwitchTree node, Void p) {
            statements++;
            descriptions.add(node.accept(dispatcher, null));
            return super.visitSwitch(node, p);
        }

        @Override
        public Void visitCase(CaseTree node, Void p) {
            if (node.getCaseKind() == CaseTree.CaseKind.RULE) {
                rules++;
                if (node.getBody() instanceof ExpressionTree) {
                    arrowExpressionBodies++;
                }
            } else {
                statementGroups++;
            }
            return super.visitCase(node, p);
        }

        @Override
        public Void visitYield(YieldTree node, Void p) {
            yields++;
            return super.visitYield(node, p);
        }
    }

    public static void main(String[] args) throws Exception {
        String source = String.join("\n",
            "class Sample {",
            "  int classify(int x) {",
            "    return switch (x) {",
            "      case 1 -> 10;",
            "      case 2 -> { int twice = x * 2; yield twice; }",
            "      default -> { yield -1; }",
            "    };",
            "  }",
            "  String word(int x) {",
            "    return switch (x) {",
            "      case 1: yield \"one\";",
            "      default: yield \"other\";",
            "    };",
            "  }",
            "  void announce(int x) {",
            "    switch (x) {",
            "      case 1 -> System.out.println(\"one\");",
            "      default -> System.out.println(\"other\");",
            "    }",
            "  }",
            "}"
        );

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Run with a JDK");
        }

        // Java file resides in memory; no Sample.java needed on disk.
        JavaFileObject file = new SimpleJavaFileObject(
                URI.create("string:///Sample.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignoreErrors) {
                return source;
            }
        };

        JavacTask task = (JavacTask) compiler.getTask(
                null, null, null,
                List.of("--release", "17", "-proc:none"),
                null, List.of(file));

        Counter counter = new Counter();
        for (CompilationUnitTree unit : task.parse()) {
            counter.scan(unit, null);
        }

        if (counter.expressions != 2 || counter.statements != 1 ||
                counter.yields != 4 || counter.rules != 5 ||
                counter.statementGroups != 2 ||
                counter.arrowExpressionBodies != 1) {
            throw new AssertionError(
                    "Unexpected AST shape: " + counter.descriptions);
        }

        System.out.println("switchExpressions=" + counter.expressions);
        System.out.println("switchStatements=" + counter.statements);
        System.out.println("yieldNodes=" + counter.yields);
        System.out.println("ruleCases=" + counter.rules);
        System.out.println("statementCases=" + counter.statementGroups);
        System.out.println(
                "arrowExpressionBodies=" + counter.arrowExpressionBodies);
        System.out.println("dispatch=" + counter.descriptions);
    }
}
```

### 8.1. Compiling and Running

Use JDK 17+ (a full JDK, including `jdk.compiler`):

```bash
javac --release 17 -encoding UTF-8 SwitchTreeScannerDemo.java
java --add-modules jdk.compiler SwitchTreeScannerDemo
```

**Exact output verified on Windows JDK 24:**

```text
switchExpressions=2
switchStatements=1
yieldNodes=4
ruleCases=5
statementCases=2
arrowExpressionBodies=1
dispatch=[expr:3, expr:2, stmt:2]
```

You can also compile the same source with:

```bash
javac --release 14 -encoding UTF-8 SwitchTreeScannerDemo.java
```

**Test result:** building with `--release 14` also succeeded on JDK 24. This matches the fact that the feature and AST APIs have been standard since Java 14 without requiring preview flags. The program runs on a real JDK containing `jdk.compiler`, not a stripped JRE without a compiler.

### 8.2. Why Use `JavaCompiler` and `JavacTask.parse()`?

`ToolProvider.getSystemJavaCompiler()` retrieves the compiler included in the JDK. `SimpleJavaFileObject` holds the source in memory via `getCharContent(...)`. `getTask(...)` creates a task, which is cast to `JavacTask` to call `parse()`.

`parse()` returns one or more **`CompilationUnitTree`** instances; each unit is the syntax tree root for a Java file. The scanner starts with `counter.scan(unit, null)` and descends through all descendants automatically.

**This program only parses the source**; it does not compile `Sample`, does not execute `announce`, and does not load `Sample` into the JVM. The `System.out.println("one")` statements inside the sample source string are **parsed syntax**, and do not appear in the AST demo's stdout.

**Limitation:** `parse()` does not mean **type checking, symbol resolution, and semantic analysis** are complete. When building a real linter, use `DiagnosticCollector` to inspect parse/compile diagnostics and consider `task.analyze()`, `Trees`, or APIs providing semantic data as needed. For this example, the source is intentionally valid and node counts are verified by assertions.

### 8.3. Why Does `TreeVisitor` Return `[expr:3, expr:2, stmt:2]`?

Inside the scanner's `visitSwitchExpression`:

```java
descriptions.add(node.accept(dispatcher, null));
```

`accept` invokes `dispatcher.visitSwitchExpression(node, null)`. Inside `visitSwitch`, it invokes `dispatcher.visitSwitch(node, null)`. Each reads `node.getCases().size()`:

- Switch expression `classify`: **3** cases.
- Switch expression `word`: **2** cases.
- Switch statement `announce`: **2** cases.

Here `SimpleTreeVisitor` **classifies the current node** without traversing child cases. The outer `TreeScanner` is responsible for locating nodes across the source file.

### 8.4. Why Are There `4` Yield Nodes?

- `classify`: `case 2 -> { ... yield twice; }` has **1 `YieldTree`**.
- `classify`: `default -> { yield -1; }` has **1 `YieldTree`**.
- `word`: `case 1: yield "one";` has **1 `YieldTree`**.
- `word`: `default: yield "other";` has **1 `YieldTree`**.
- `classify`: `case 1 -> 10;` does **not** create a `YieldTree`.
- `announce` is a switch statement; it has no `yield`.

Total is **4**, not 7 (number of cases) and not 2 (number of switch expressions). That is why you must visit **`YieldTree` explicitly** rather than inferring from `case` branch counts.

### 8.5. Why `ruleCases=5` and `statementCases=2`?

- `classify` has 3 arrow cases `->` → 3 `RULE`.
- `word` has 2 colon cases `:` → 2 `STATEMENT`.
- `announce` has 2 arrow cases `->` → 2 `RULE`.

Thus `RULE = 3 + 2 = 5`, and `STATEMENT = 2`.

**Note:** `statementCases` in the code is the **count of `CaseKind.STATEMENT`**, not the count of `SwitchTree`. That distinction often causes confusion when writing AST analyzers.

### 8.6. Why Only `arrowExpressionBodies=1`?

In the code:

```java
if (node.getBody() instanceof ExpressionTree) {
    arrowExpressionBodies++;
}
```

Body types:

- `classify: case 1 -> 10`: `LiteralTree` is an **`ExpressionTree`** → increments by 1.
- `classify: case 2 -> { ... }`: `BlockTree` → does not increment.
- `classify: default -> { ... }`: `BlockTree` → does not increment.
- `announce: case 1 -> System.out.println("one")`: body is a **statement expression** of type `ExpressionStatementTree`, not a direct `ExpressionTree` → does not increment.
- `announce: default -> System.out.println("other")`: same `ExpressionStatementTree` → does not increment.

This demonstrates that **an arrow rule does not automatically have an `ExpressionTree` body**. It can be an expression, statement, block, or throw statement depending on context. When analyzing, use **`instanceof` against AST types** or `getKind()`, rather than casting blindly.

## 9. `TreeScanner` with Nested Switch Expressions: Avoiding Missed Nodes and Double Counting

Example of one switch expression inside a case of another switch expression:

```java
int result = switch (x) {
    case 1 -> switch (x + 1) {
        case 2 -> 22;
        default -> 0;
    };
    default -> 99;
};
```

This is a snippet inside a method with variable `x`. If a scanner overrides `visitSwitchExpression` and always calls `super.visitSwitchExpression`, it will see:

- One **outer switch expression**.
- One **inner switch expression** inside the body of `case 1`.

**Two switch expression nodes**, not one. If you forget to call `super` on the outer node, the scanner will not descend into the nested switch.

### Attributing Yields to the Right Switch Expression

A scanner counting total `YieldTree` nodes across an entire compilation unit is simple. However, if you want to report **how many yields belong to each switch expression**, you cannot collect every `yield` in the outer switch's subtree and claim all of them return values to the outer switch.

Reason: a switch expression can be **nested inside** another switch expression; a `yield` belongs to the **nearest target switch expression according to the JLS**. For a real linter, you need **parent–child relationships / AST paths** to determine the yield target.

In that case, consider **`TreePathScanner<R,P>`**, which extends `TreeScanner` and maintains the `TreePath` to the current node. Inside `visitYield`, you can walk `getCurrentPath().getParentPath()` to find the appropriate enclosing `SwitchExpressionTree`.

Minimal idea:

```java
// Snippet inside a subclass of TreePathScanner<Void, Void>.
@Override
public Void visitYield(YieldTree node, Void p) {
    TreePath parent = getCurrentPath().getParentPath();
    while (parent != null) {
        if (parent.getLeaf() instanceof SwitchExpressionTree target) {
            // target is the nearest ancestor switch expression.
            recordYieldFor(target, node.getValue());
            break;
        }
        parent = parent.getParentPath();
    }
    return super.visitYield(node, p);
}
```

This is an **illustrative snippet**, requiring `recordYieldFor` to be defined and importing `TreePath` and `TreePathScanner`. It shows why the parent path is used; it is not a standalone compilable class. **`TreePathScanner.getCurrentPath()` only works properly when the scan was started from a valid `scan(...)` call**, not if you invoke `visitYield` directly on your own without initializing the path.

If you need to validate `yield` across method/lambda boundaries, follow the JLS and use proper diagnostics/semantic analysis; walking parents is strictly the structural lookup step.

## 10. Getting Line/Column Positions of Switches and Yields

A source analysis tool often wants to report:

```text
Sample.java:12:5 — switch expression contains a yield statement
```

`TreeScanner` only walks the AST; it does not track line/column positions itself. Supporting APIs:

- `com.sun.source.util.Trees`: bridge to AST, source positions, and types/symbols via an appropriate compiler task.
- `com.sun.source.util.SourcePositions`: looks up `getStartPosition(unit, tree)` and `getEndPosition(unit, tree)` offsets.
- `CompilationUnitTree.getLineMap()`: converts source offsets to line/column numbers.
- `TreePathScanner`: retrieves the path when node context is needed during traversal.

Illustrative snippet when you already have `CompilationUnitTree unit` and `Trees trees`:

```java
long offset = trees.getSourcePositions()
        .getStartPosition(unit, yieldNode);

if (offset >= 0) {
    long line = unit.getLineMap().getLineNumber(offset);
    long column = unit.getLineMap().getColumnNumber(offset);
    System.out.println(line + ":" + column);
}
```

This snippet **is not standalone** because `trees` and `yieldNode` must be obtained inside an analysis program. It does not make `yieldNode` an executed statement; its purpose is to record **source location metadata**.

**Note:** Synthetic nodes or parser errors can lack defined positions (`-1`), so do not assume every offset is valid. If exact source rewriting is needed, also consider comments, whitespace, and the limitations of the Tree API model; the AST is not a byte-for-byte copy of the source.

## 11. Pitfalls with Modern APIs and Versions

### 11.1. `CaseTree.getExpression()` Is Deprecated

Using `getExpression()` on `CaseTree` is a poor choice for new code because a case can have **multiple labels**. In the Java 25 Javadoc, the method is marked **`@Deprecated`** and recommends `getExpressions()` for expression labels.

**Do not confuse:** `SwitchExpressionTree.getExpression()` is not deprecated in the same sense; it is the switch's **selector**. Same method name, different interfaces, different meanings.

### 11.2. Pattern Labels and Preview APIs

Java 21 standardized pattern matching for switch; the Tree API provides more suitable case label nodes. Specifically, `CaseTree.getLabels()` has been a stable API since Java 21, whereas in earlier JDKs it went through preview / reflective preview stages.

If your compiler tool must build with `--release 14` or `--release 17`, **do not use `getLabels()` just because you saw it in the Java 25 Javadoc**. This lesson's demo intentionally uses `getCaseKind()` and `getBody()`, which were already stable earlier.

If your goal is to analyze **Java 21+ pattern switches**, develop and test on the corresponding target JDK, adding logic to inspect `CaseLabelTree`, guards, and modern pattern AST nodes. Do not apply the assumption "every case label is a constant `ExpressionTree`" to all modern syntax.

### 11.3. `TreeVisitor` May Add Methods in Future JDKs

When Java adds new node kinds such as a new pattern syntax, the `TreeVisitor` interface may be extended. A class written with `implements TreeVisitor<R,P>` directly must implement all newly added methods; otherwise, the code can suffer source-compatibility failures when upgrading JDKs.

**Extending `TreeScanner` or `SimpleTreeVisitor`** is the practical choice for most linters and source analysis tools. These utility classes inherit default behavior for many nodes and reduce boilerplate.

### 11.4. `com.sun.source.*` Differs from Internal `com.sun.tools.javac.*` APIs

The `com.sun.source.tree` and `com.sun.source.util` packages belong to the publicly documented Java Compiler Tree API of the `jdk.compiler` module. By contrast, implementation classes like `com.sun.tools.javac.tree.JCTree` are compiler internals, restricted by module encapsulation and subject to change across JDKs.

When you only need to **read and analyze the AST**, prefer `com.sun.source.*`. Do not add `--add-exports` to reach internals when public APIs already solve the problem.

### 11.5. A Parser Is Not a Type Checker

`JavacTask.parse()` returns an AST **even when syntax has errors**, potentially including `ErroneousTree` nodes or diagnostics. Do not treat node counts alone as proof of valid source.

For production tools:

1. Provide a `DiagnosticCollector<JavaFileObject>` to inspect parser/compilation errors.
2. Check `Diagnostic.Kind.ERROR` if invalid source must be rejected.
3. If your logic needs types or symbols, use compiler semantic analysis and `Trees`/`TreePath` appropriately.
4. Do not execute analyzed user code — the syntax tree is data about the source.
5. Bound linter inputs and handle multiple compilation units and exceptions properly.
6. Consider resource usage when scanning very large projects.

## 12. Workflow for Building a Switch Expression Analysis Rule with `TreeScanner`

Suppose you want to build a rule **"count switch expressions and yield statements per file"**:

1. Create a `JavaCompiler` task for each source or group of sources.
2. Parse into `CompilationUnitTree`.
3. Create a `TreeScanner<Void,Void>` with counters.
4. Override `visitSwitchExpression` to count switch expressions.
5. Override `visitYield` to count yield statements.
6. Override `visitSwitch` separately if statements must be distinguished.
7. Override `visitCase` when classifying `RULE`/`STATEMENT` is needed.
8. **Call `super.visitXxx`** in each override so descendants are not skipped.
9. After scanning each file, emit the report. If reusing one scanner across files, reset counters or instantiate a fresh scanner per file.
10. If per-node location reporting is needed, use `TreePathScanner` and `SourcePositions`.
11. Test across **arrow expression bodies**, **arrow blocks with yield**, **colon cases with yield**, and **switch statements**.
12. Keep builds on supported JDK/target source levels and avoid deprecated or preview APIs.

### Additional Scenarios to Test

| Scenario | Scanner Expectation |
| --- | --- |
| `case 1 -> 10;` in a switch expression | Counts **switch expression**; no `YieldTree` in this case |
| `case 2 -> { yield 20; }` | Counts **1 `YieldTree`** |
| `case 1: yield "one";` | `CaseKind.STATEMENT`, yet **still** inside a switch expression |
| `switch(x) { case 1 -> print(); ... }` | `SwitchTree`, **not** `SwitchExpressionTree` |
| Switch expression nested in a switch expression | Counts both when `super` is called |
| `throw new IllegalStateException()` in a rule | `ThrowTree`, not `YieldTree` |
| `return switch(...) { ... };` | `ReturnTree` containing `SwitchExpressionTree` |
| Multiple labels `case 1,2 -> ...` | One `CaseTree` with multiple labels, not two case trees |
| Pattern/guard case in Java 21+ | Do not assume all labels are constants; requires modern APIs |
| Syntactically invalid source | May contain diagnostics/`ErroneousTree`; do not treat counts as valid code |

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Overriding only `visitSwitch` | Misses `switch expression` | Add `visitSwitchExpression` |
| Searching for keyword `yield` in source text | Confuses comments, strings, or context | Use `YieldTree` via the AST |
| Assuming every `case ->` creates a `YieldTree` | Overcounts yields | `YieldTree` exists only for explicit `yield` statements |
| Thinking colon `case :` occurs only in switch statements | Misclassifies switch expressions | Inspect `SwitchExpressionTree` and `CaseKind` independently |
| Calling `getStatements()` on a `RULE` case and iterating | Likely NPE since it returns `null` | `RULE` uses `getBody()` |
| Calling `getBody()` on a `STATEMENT` case and casting | Likely `null` | `STATEMENT` uses `getStatements()` |
| Not calling `super.visitSwitchExpression` | Misses nested yields and switches in subtree | Call `super` when full traversal is needed |
| Not calling `super.visitYield` | Misses nodes inside the yielded expression | Call `super` or manually scan the intended scope |
| Using `TreeScanner<Integer,Void>` without understanding `reduce` | Result is not the total node count | Use counters or override `reduce` properly |
| Implementing `TreeVisitor` directly and missing new methods | Compatibility issues on JDK upgrade | Extend `SimpleTreeVisitor`/`TreeScanner` |
| Using `CaseTree.getExpression()` in new code | Deprecated API, misses multi-label cases | Choose `getExpressions()`/`getLabels()` per JDK |
| Using `getLabels()` in a tool targeting JDK 17 | Preview/unstable API in older versions | Use only with compatible stable JDK/target |
| Inferring runtime value from `YieldTree.getValue().toString()` | AST is syntax, does not execute code | Use semantic analysis or separate runtime tests |
| Assuming `parse()` equals type-checking | Source can still contain errors | Check diagnostics and semantic phase if needed |
| Thinking `break value` is current syntax | Old preview stage ended | Use `yield` in Java 14+ |
| Accessing internal `JCTree` to read a switch | Fragile implementation and module export dependency | Prefer `com.sun.source.*` |
| Scanning nested switches and attributing all yields to outer switch | Wrong yield target | Use `TreePathScanner`/context stack |
| Inspecting raw `switch` text to tell statement vs. expression | Same keyword, similar syntax | Use AST node kind |

## 14. Quality Checklist for AST Tools

- [ ] Only using stabilized `jdk.compiler` APIs on supported target JDKs?
- [ ] Distinguishing `SwitchExpressionTree` from `SwitchTree`?
- [ ] Overriding `visitSwitchExpression` and `visitYield` as required?
- [ ] Calling `super.visitXxx` to traverse descendants when needed?
- [ ] Understanding `yield` is only an explicit statement, not present for every arrow-expression case?
- [ ] Separating `CaseKind.RULE` and `CaseKind.STATEMENT`?
- [ ] Avoiding `getBody()`/`getStatements()` on the wrong `CaseKind`?
- [ ] Not using deprecated `CaseTree.getExpression()` in new code?
- [ ] Using `getLabels()` only when the target JDK stably supports pattern labels?
- [ ] Using `TreePathScanner`/context stack when parent chains or yield targets are needed?
- [ ] Using `SourcePositions` and `LineMap` when reporting error positions?
- [ ] Collecting parser/compiler diagnostics?
- [ ] Not treating the AST as runtime execution or completed type checking?
- [ ] Testing arrow switch statements, arrow/colon switch expressions, and nested switches?
- [ ] Verifying stdout and node counts with runnable programs?
- [ ] Avoiding internal javac implementation classes when public APIs suffice?

## 15. Self-Check Questions

**1. Is a `switch` with `case ->` always a `SwitchExpressionTree`?**

No. `case ->` can also be used in a `switch statement`. The AST kind of the enclosing switch determines `SwitchTree` vs. `SwitchExpressionTree`.

**2. Does `case 1 -> 10` have a `YieldTree`?**

No. That is a direct expression body. `YieldTree` corresponds only to a `yield expression;` statement present in the source.

**3. What body type does `case 2 -> { yield 20; }` produce?**

`CaseTree.getBody()` is a `BlockTree` containing a `YieldTree` whose `getValue()` is the expression tree for the literal `20`.

**4. What `CaseKind` does `case 1: yield "one";` inside a switch expression have?**

`CaseKind.STATEMENT` because it uses colon syntax, **even though the enclosing switch is an expression**.

**5. Why can `getStatements()` throw a `NullPointerException` when called on a `RULE` case?**

Because `getStatements()` is specified to return **`null`** for rule cases. Use `getBody()` for `RULE`.

**6. What is the main difference between `SimpleTreeVisitor` and `TreeScanner`?**

`SimpleTreeVisitor` processes/dispatches on the given node without scanning all children automatically. `TreeScanner` actively traverses descendants, making it suitable for linters collecting statistics across an entire source file.

**7. When overriding `TreeScanner.visitSwitchExpression`, what happens if you do not call `super`?**

Cases and descendants may not be scanned; you will miss yields or nested switch expressions inside that node.

**8. Is the number of `YieldTree` nodes equal to the number of cases in a switch expression?**

No. A rule case can return a value directly without `yield`, a block can have multiple conditional branches with `yield`, and colon cases can contain `yield`.

**9. When you need to know which switch expression owns a `yield` in nested switches, what should you use?**

Use `TreePathScanner` and the ancestor path, or maintain an accurate context stack during traversal.

**10. Is `JavacTask.parse()` enough to determine the type of every expression?**

No. Parsing mainly produces a syntactic AST. For types and symbols, use semantic analysis and the corresponding `Trees`/`TreePath` APIs while checking diagnostics.

**11. Is `CaseTree.getExpression()` still a good choice when analyzing modern Java?**

No. It is deprecated; use `getExpressions()` for constant labels, or `getLabels()` when targeting newer stable APIs that support pattern labels.

**12. Is `--enable-preview` needed when using `switch expression` and `yield` in Java 17+?**

No. They have been standardized since Java 14.

## 16. Official Still-Applicable Sources

- [Oracle Java 25 API — TreeVisitor](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/TreeVisitor.html): generic visitor, `visitSwitchExpression`, `visitYield`, compatibility warning when new methods are added to the interface.
- [Oracle Java 25 API — TreeScanner](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/TreeScanner.html): `scan`, descendant traversal, `reduce`, visit methods.
- [Oracle Java 25 API — SimpleTreeVisitor](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/SimpleTreeVisitor.html): single-node visitor with default value.
- [Oracle Java 25 API — TreePathScanner](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/TreePathScanner.html): maintaining parent path while traversing the AST.
- [Oracle Java 25 API — SwitchExpressionTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/SwitchExpressionTree.html): `getExpression()` and `getCases()`.
- [Oracle Java 25 API — YieldTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/YieldTree.html): `getValue()` of a yield statement.
- [Oracle Java 25 API — CaseTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): `CaseKind`, `getBody()`, `getStatements()`, deprecated `getExpression()`, and labels APIs.
- [Oracle Java 25 API — JavacTask](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html): `parse()` and compiler phases.
- [Oracle Java 14 — Switch Expressions](https://docs.oracle.com/en/java/javase/14/language/switch-expressions.html) and [OpenJDK JEP 361](https://openjdk.org/jeps/361): semantics of switch expressions and `yield`, standard since Java 14.
- [Oracle Java 17 API — CaseTree](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): checking stable APIs when older source/target compatibility is required.

**Key takeaway:** `TreeVisitor` determines **which node type is being visited**, while `TreeScanner` walks **across the entire AST**. Use `visitSwitchExpression` for switch expressions, `visitYield` for `yield` statements, and `visitSwitch` for switch statements; do not mistake `case -> expression` for a `YieldTree`. Combine `CaseTree.getCaseKind()` with `getBody()/getStatements()` to handle both case syntaxes accurately, and call `super.visitXxx` whenever you want to continue traversing descendants.
