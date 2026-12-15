# YieldTree for Branch Result Statements in the Java Syntax Tree

## Objectives

When writing Java source analysis tools (linters, code analyzers, IDE plugins, refactoring tools, or project rule checkers), you should not simply search for the text `yield` in source files. The Java compiler represents source code as an **Abstract Syntax Tree** (AST), in which a **`yield expression;`** statement has its own node named **`com.sun.source.tree.YieldTree`**.

`YieldTree` represents **a statement that delivers a value back to the enclosing `switch` expression**, which differs from:

- A `case X -> expression` branch, where the expression itself is directly the result, with **no explicit `yield` statement**.
- `return expression;`, which returns a result from a matching method or lambda, **not** the result of a switch expression.
- `break;` in a switch statement, which exits the control flow of a statement.
- A `Thread.yield()` call, which hints to the scheduler to yield the CPU and is **unrelated** to switch expressions and `YieldTree`.

**Java 14 Milestone:** Switch expressions became a standard feature in **Java 14** under **JEP 361**, and `yield` is the statement that produces a value from a switch expression. `YieldTree` and `Tree.Kind.YIELD` belong to the JDK's **Compiler Tree API**, used in current syntax analysis tools. You do not need `--enable-preview` when compiling code using switch expressions on Java 17+.

After this lesson, you will be able to:

1. Identify accurately where a `yield` statement appears in Java code and in the AST.
2. Understand `YieldTree extends StatementTree`, `getKind() == Tree.Kind.YIELD`, and `getValue()` returning `ExpressionTree`.
3. Distinguish `YieldTree`, `SwitchExpressionTree`, `SwitchTree`, `CaseTree`, and `BlockTree`.
4. Use `TreePathScanner.visitYield(...)` to retrieve each node along with its ancestor path.
5. Find the **nearest enclosing switch expression** that receives the value of a `yield`, even with nested switch expressions.
6. Determine the **source line** of a `yield` using `Trees.getSourcePositions()` and `CompilationUnitTree.getLineMap()`.
7. Understand why **counting `YieldTree` nodes is not equivalent to counting value-producing branches** and why `parse()` alone is insufficient to validate all semantic errors.
8. Compile and run a **Java 17+** example consisting of a real `switch` program and an AST scanner with verified stdout.

This lesson focuses on APIs **still supported on modern JDKs**. Do not use the legacy preview syntax `break value`, do not call internal implementation classes such as `com.sun.tools.javac.tree.JCTree` to build portable tools, and do not assume every value in a switch is represented by a `YieldTree`.

## 1. Recap: How Do Switch Expressions Produce Results?

A `switch` can be either a **statement** or an **expression**.

### 1.1. Switch Statement

~~~java
// Illustrative snippet inside a method.
switch (status) {
    case 0 -> System.out.println("new");
    default -> System.out.println("other");
}
~~~

The `switch` above executes actions. By itself, it **is not used as a value-producing expression**. In the Compiler Tree API, this syntax is represented by **`SwitchTree`**; its node kind is `Tree.Kind.SWITCH`.

### 1.2. Switch Expression

~~~java
// Illustrative snippet inside a method.
int fee = switch (level) {
    case 0 -> 10;
    case 1 -> 20;
    default -> 30;
};
~~~

This is **an expression** producing a value of type `int`. The AST contains a **`SwitchExpressionTree`** with kind `Tree.Kind.SWITCH_EXPRESSION`.

**Key point:** With `case 0 -> 10;`, the expression `10` immediately to the right of the arrow is already the branch result. There is no `yield` in the source, so the parser **does not create a `YieldTree` for this branch**. If a tool scans only `YieldTree` nodes to find all switch results, it will miss this kind of branch.

### 1.3. Blocks Require an Explicit `yield`

~~~java
// Illustrative snippet inside a method.
int fee = switch (level) {
    case 0 -> 10;
    case 1 -> {
        int base = 20;
        yield base + 1;
    }
    default -> throw new IllegalArgumentException("unknown level");
};
~~~

The `case 1` branch has multiple statements. Inside that block, `yield base + 1;` **supplies the value of the switch expression**. That statement is represented by a **`YieldTree`** node in the AST.

The `default -> throw ...` branch completes by throwing an exception and **does not require an additional `yield` statement**.

### 1.4. Colon Syntax Remains Valid

~~~java
// Illustrative snippet inside a method.
int fee = switch (level) {
    case 0:
        yield 10;
    case 1:
        yield 20;
    default:
        yield 30;
};
~~~

This is a **switch expression** using *switch-labeled statement groups*, not a switch statement. Colon syntax **is still supported in Java**, though many modern codebases prefer the `->` form because it avoids fall-through risks and is easier to read.

**Do not mix** `case X -> ...` and `case Y: ...` branches **within the same switch block**. The examples above are separate switch expressions and follow different structural rules.

## 2. What Is `YieldTree`?

According to `jdk.compiler/com.sun.source.tree.YieldTree`:

~~~java
public interface YieldTree extends StatementTree {
    ExpressionTree getValue();
}
~~~

This is an **abbreviated API signature** for learning the structure; the JDK source also includes inherited methods from `Tree` such as `getKind()` and `accept(...)`.

| Component | Type / Value | Meaning |
|---|---|---|
| `YieldTree` | AST interface | A node representing the `yield expression;` statement |
| `StatementTree` | Superinterface | `yield` is a **statement**, even though it supplies a value |
| `Tree.Kind.YIELD` | Node kind | Explicitly identifies a yield statement |
| `getValue()` | `ExpressionTree` | The expression written after `yield` |
| `TreeVisitor.visitYield(...)` | Visitor method | Receives a yield node in an AST visitor |
| `TreeScanner.visitYield(...)` | Recursive hook | Visits every yield node in the source tree |
| `TreePathScanner.visitYield(...)` | Hook with parent path | Visits a yield and finds its owning switch expression |
| `SourcePositions` | Source position API | Determines the node's offset in the file, not a computed runtime value |

### 2.1. The Return Type of `getValue` Matters

Given:

~~~java
yield base + 1;
~~~

Conceptual AST structure:

~~~text
YieldTree                       (kind: YIELD)
  getValue() -> ExpressionTree  (kind: PLUS)
      IdentifierTree            (base)
      LiteralTree               (1)
~~~

`getValue()` **does not return a computed numeric value**. It returns the **expression syntax tree**. Therefore, you can read `getValue().getKind()` as `PLUS` and descend into child nodes, but you cannot deduce what `base + 1` evaluates to without semantic information and the value of `base`.

Similarly, for `yield calculate(n);`, `getValue()` is a `MethodInvocationTree`, **not the return value when the method runs**.

### 2.2. `YieldTree` Is Not an `ExpressionTree`

Even though `yield` "returns a value" to a switch expression, its grammatical structure is still:

~~~text
yield Expression ;
~~~

Therefore:

- `YieldTree` **extends `StatementTree`**, not `ExpressionTree`.
- The **inner `Expression`** is retrieved via `getValue()`.
- A complete switch expression is **`SwitchExpressionTree extends ExpressionTree`**.
- A switch statement is **`SwitchTree extends StatementTree`**.

Mistaking `YieldTree` for an expression tree can cause visitor or transformer code to skip or mishandle child nodes.

### 2.3. `yield` Is Neither `return` Nor `break`

| Statement | AST Node | Control Target |
|---|---|---|
| `yield expression;` | `YieldTree` | Nearest appropriate enclosing switch expression |
| `return expression;` | `ReturnTree` | Method/lambda return target |
| `break;` | `BreakTree` | Matching enclosing loop or switch statement |
| `throw expression;` | `ThrowTree` | Transfers control via an exception |
| `Thread.yield();` | `MethodInvocationTree` inside an expression statement | Calls scheduler API; unrelated to switch |

A `yield` statement **cannot** be used to produce a result from a **standalone switch statement**. Conversely, inside a switch expression, `break` cannot replace `yield` to supply a result.

There are other control-flow restrictions specified by the Java Language Specification: `yield` cannot cross a method, constructor, initializer, or lambda boundary to "return" to an outer switch expression. It transfers control to the **nearest switch expression according to grammatical rules**, not just any switch visible in the file.

## 3. Related Tree Nodes

| Node / API | What is it for? | Key distinction |
|---|---|---|
| `CompilationUnitTree` | Represents a Java compilation unit file | Root for AST traversal of a file |
| `MethodTree` | Method or constructor declaration | Can contain multiple switches |
| `SwitchExpressionTree` | A **value-producing** switch | `getExpression()` is the selector; `getCases()` returns cases |
| `SwitchTree` | A switch **statement** | Has cases, but is not a value-producing expression |
| `CaseTree` | A `case` or `default` branch/group | `getCaseKind()` distinguishes `RULE` and `STATEMENT` |
| `BlockTree` | A `{ ... }` block | Can contain local variables, `if`, and `YieldTree` |
| `YieldTree` | A `yield value;` statement | `getValue()` is an expression AST |
| `ExpressionTree` | A branch expression or yielded expression | Can be a literal, binary op, invocation, or another switch expression |
| `TreePath` | A chain of nodes from root to the current node | Used to find actual ancestor nodes |
| `LineMap` | Maps offsets to source line/column | Useful for lint location reporting |

### 3.1. Use `CaseTree` So Results Are Not Missed

In the Java 17+ API, `CaseTree.CaseKind` has two fundamental values:

- `RULE`: form `case X -> body`; `caseTree.getBody()` returns the node after the arrow, which may be an **`ExpressionTree`**, **`BlockTree`**, or **`ThrowTree`**.
- `STATEMENT`: form `case X: statements`; `caseTree.getStatements()` returns the statements of the case group.

If you are writing a linter rule "every branch must produce a value":

- For **RULE + expression body**: that is a result expression **without going through `YieldTree`**.
- For **RULE + block body**: there may be one or more `yield` statements along control paths, or a path that only `throw`s.
- For **STATEMENT group** in a switch expression: typically uses `yield` or `throw` to complete properly.
- For a **switch statement**: it has no requirement to "return a value" like a switch expression does.

Do not count `YieldTree` nodes alone to determine exhaustiveness or proper control flow of an entire switch expression. Real analysis must examine structure and **control-flow paths**; `javac` already enforces the corresponding semantic rules.

### 3.2. Version Notes for the API

Since Java 14, `CaseTree.getCaseKind()`, `getBody()`, and `getExpressions()` are the appropriate APIs for handling both case forms. `CaseTree.getExpression()` is an older getter marked deprecated in recent JDKs; do not build new code on it when better alternatives exist.

Since Java 21, `CaseTree.getLabels()` models modern case labels better, including patterns and default labels. If your tool must run on Java 17, do not use APIs newer than your baseline; if parsing Java 21+ syntax, check the Javadoc of the **running JDK** to handle patterns and guards correctly.

## 4. Visualizing the AST of a Switch Expression

Given:

~~~java
int total = switch (kind) {
    case 0 -> 10;
    case 1 -> {
        int base = 20;
        yield base + 1;
    }
    default -> throw new IllegalArgumentException();
};
~~~

Conceptual structure:

~~~text
VariableTree: total
  initializer -> SwitchExpressionTree (SWITCH_EXPRESSION)
    selector -> IdentifierTree: kind
    cases:
      CaseTree (RULE, case 0)
        body -> LiteralTree: 10
               [NO YieldTree]
      CaseTree (RULE, case 1)
        body -> BlockTree
          VariableTree: base = 20
          YieldTree (YIELD)
            getValue() -> BinaryTree (PLUS)
      CaseTree (RULE, default)
        body -> ThrowTree
               [NO YieldTree]
~~~

This diagram is conceptual, not actual compiler-printed output. It illustrates why an analyzer that only handles `YieldTree` will **miss expression-only cases** and **not see `throw` branches**.

With **nested** switch expressions, each `yield` belongs to the **nearest valid enclosing switch expression**. Therefore, when reporting errors or associating a result-producing expression with a switch, inspect the **ancestor node path** rather than picking the first switch in the file.

## 5. How to Use `TreePathScanner.visitYield`

`TreePathScanner<R,P>` resides in `com.sun.source.util`, in the `jdk.compiler` module. It is a visitor that scans nodes while maintaining the **`TreePath`** of the current node.

To detect a yield:

~~~java
// Snippet inside a visitor class, not a standalone program.
@Override
public Void visitYield(YieldTree node, Void ignored) {
    ExpressionTree value = node.getValue();
    System.out.println("kind=" + node.getKind());       // YIELD
    System.out.println("valueKind=" + value.getKind()); // Depends on expression
    return super.visitYield(node, ignored);
}
~~~

**Why call `super.visitYield`?** So the visitor continues traversing the child expression `getValue()`. If the yielded expression contains a **nested** switch expression, omitting the `super` call could cause the tool to miss deeper `yield` statements.

If you intentionally want to detect only `yield` statements at the current level and not scan children, you may choose a different strategy. However, document that scope clearly so you do not undercount while assuming full-tree coverage.

### 5.1. Finding the Switch Expression That Owns a `yield`

Inside `visitYield`, `getCurrentPath()` is the path to the current yield node. You can walk upward:

~~~java
// Illustrative snippet inside visitYield.
TreePath owner = getCurrentPath().getParentPath();

while (owner != null
        && owner.getLeaf().getKind() != Tree.Kind.SWITCH_EXPRESSION) {
    owner = owner.getParentPath();
}

// owner holds the nearest switch expression, if one exists.
~~~

This is an operation that searches the **nearest AST path**, not a full control-flow graph reconstruction. For valid source code with a yield statement, the JLS defines its target switch expression. For semantically invalid source code, a tree may still be produced during the parse phase; do not claim that finding a switch expression proves the code will compile.

### 5.2. Getting Source Positions

`Trees.getSourcePositions()` provides start/end offsets of nodes; `CompilationUnitTree.getLineMap()` converts an offset to line/column numbers:

~~~java
// Illustrative snippet inside a visitor, with trees/unit obtained from JavacTask.
SourcePositions positions = trees.getSourcePositions();

long offset = positions.getStartPosition(unit, node);
long line = unit.getLineMap().getLineNumber(offset);
~~~

- `offset` is a character position within the compilation unit, not a "line number" by itself.
- `line` is the source line number, 1-based when a `LineMap` is available.
- For synthetic nodes or unpositioned constructs, the API may return `Diagnostic.NOPOS`; production tools should handle missing positions.
- If you need to slice the **exact original source text** for display, use start/end positions on the source text. `Tree.toString()` is a compiler-generated representation and is **not guaranteed to preserve all whitespace or comments**.

## 6. Example Program 1: Switch Expressions and Switch Statement

To test both runtime behavior and the AST, create **`SwitchFixture.java`** as follows. The program includes:

- An arrow expression branch **without `yield`**.
- An arrow **block** with `yield`.
- A switch expression **nested inside** another switch expression.
- Branches with `if` and multiple `yield` paths.
- A switch expression using **colon statements**.
- A separate switch **statement** that produces no value.

### 6.1. Complete `SwitchFixture.java`

~~~java
public final class SwitchFixture {
    public static int arrow(int n) {
        return switch (n) {
            case 0 -> 10;
            case 1 -> {
                int base = 20;
                yield base + 1;
            }
            case 3 -> {
                int inner = switch (n % 2) {
                    case 0 -> 200;
                    default -> {
                        yield 201;
                    }
                };
                yield inner + 3;
            }
            default -> {
                if (n < 0) {
                    yield -1;
                }
                yield n * 2;
            }
        };
    }

    public static int colon(int n) {
        return switch (n) {
            case 0:
                yield 100;
            case 1:
                yield 101;
            default:
                throw new IllegalArgumentException("unexpected: " + n);
        };
    }

    public static void statement(int n) {
        switch (n) {
            case 0 -> System.out.println("statement=zero");
            default -> System.out.println("statement=other");
        }
    }

    public static void main(String[] args) {
        System.out.println("arrow(0)=" + arrow(0));
        System.out.println("arrow(1)=" + arrow(1));
        System.out.println("arrow(3)=" + arrow(3));
        System.out.println("arrow(-2)=" + arrow(-2));
        System.out.println("colon(1)=" + colon(1));
        statement(0);
    }
}
~~~

Compile and run with JDK 17+:

~~~bash
javac --release 17 -encoding UTF-8 SwitchFixture.java
java SwitchFixture
~~~

**Verified stdout:**

~~~text
arrow(0)=10
arrow(1)=21
arrow(3)=204
arrow(-2)=-1
colon(1)=101
statement=zero
~~~

Explanation:

1. `arrow(0)` takes the value `10` directly after the arrow, **with no yield statement**.
2. `arrow(1)` enters the block, creates `base=20`, then executes `yield base + 1`, resulting in `21`.
3. `arrow(3)` has an inner switch expression: `3 % 2 = 1`, inner default executes `yield 201`; then outer `yield inner + 3` produces `204`. **These two yields have two different switch owners**.
4. `arrow(-2)` enters `if (n < 0)` and executes `yield -1`; the `yield n * 2` afterward is not executed on that path.
5. `colon(1)` executes `yield 101` from the statement group; no `break` is needed to produce a result.
6. `statement(0)` simply prints a message using a **`SwitchTree`**, not a `SwitchExpressionTree`.

**Each execution chooses only one branch**, yet the AST still contains all explicit yield statements present in the source. Therefore, **the number of `YieldTree` nodes in source is not the number of yield statements executed in a single run**.

## 7. Example Program 2: Traversing the AST with the Java Compiler API

Create a second file **`YieldTreeInspector.java`** in the same directory as `SwitchFixture.java`. This is a standalone Java program that reads **source code** without running the analyzed class. It uses:

- `ToolProvider.getSystemJavaCompiler()` and `StandardJavaFileManager` to prepare the source file.
- `JavacTask.parse()` to obtain a `CompilationUnitTree`.
- `TreePathScanner` to count switch expressions, switch statements, and yield statements.
- `YieldTree.getValue()` to inspect the AST kind of the yielded expression.
- `TreePath` to find the nearest enclosing switch expression.
- `SourcePositions` and `LineMap` to print the line numbers of the yield and target switch.

### 7.1. Complete `YieldTreeInspector.java`

~~~java
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.SwitchExpressionTree;
import com.sun.source.tree.SwitchTree;
import com.sun.source.tree.Tree;
import com.sun.source.tree.YieldTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.SourcePositions;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.List;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public final class YieldTreeInspector {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Pass one Java source path");
        }
        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("A JDK is required");
        }
        try (StandardJavaFileManager manager = compiler.getStandardFileManager(
                null, null, StandardCharsets.UTF_8)) {
            Iterable<? extends JavaFileObject> files =
                    manager.getJavaFileObjects(new File(args[0]));
            JavacTask task = (JavacTask) compiler.getTask(
                    null, manager, null, List.of("-proc:none", "--release", "17"),
                    null, files);
            Trees trees = Trees.instance(task);
            SourcePositions positions = trees.getSourcePositions();

            for (CompilationUnitTree unit : task.parse()) {
                class Visitor extends TreePathScanner<Void, Void> {
                    int expressions;
                    int statements;
                    int yields;
                    @Override
                    public Void visitSwitchExpression(
                            SwitchExpressionTree node, Void ignored) {
                        expressions++;
                        return super.visitSwitchExpression(node, ignored);
                    }
                    @Override
                    public Void visitSwitch(SwitchTree node, Void ignored) {
                        statements++;
                        return super.visitSwitch(node, ignored);
                    }
                    @Override
                    public Void visitYield(YieldTree node, Void ignored) {
                        yields++;
                        TreePath owner = getCurrentPath().getParentPath();
                        while (owner != null
                                && owner.getLeaf().getKind() != Tree.Kind.SWITCH_EXPRESSION) {
                            owner = owner.getParentPath();
                        }
                        long yieldLine = unit.getLineMap().getLineNumber(
                                positions.getStartPosition(unit, node));
                        long switchLine = owner == null ? -1 :
                                unit.getLineMap().getLineNumber(
                                        positions.getStartPosition(unit, owner.getLeaf()));
                        System.out.println("yield#" + yields
                                + " line=" + yieldLine
                                + " valueKind=" + node.getValue().getKind()
                                + " value=" + node.getValue()
                                + " switchLine=" + switchLine);
                        return super.visitYield(node, ignored);
                    }
                }
                Visitor v = new Visitor();
                v.scan(unit, null);
                System.out.println("switchExpressions=" + v.expressions);
                System.out.println("switchStatements=" + v.statements);
                System.out.println("explicitYields=" + v.yields);
            }
        }
    }
}
~~~

### 7.2. Compiling and Running the Inspector

You can compile both source files at once:

~~~bash
javac --release 17 -encoding UTF-8 \
  SwitchFixture.java YieldTreeInspector.java
~~~

Run the inspector on the source file:

~~~bash
java YieldTreeInspector SwitchFixture.java
~~~

**Verified output when compiled with `--release 17` and run on JDK 24:**

~~~text
yield#1 line=7 valueKind=PLUS value=base + 1 switchLine=3
yield#2 line=13 valueKind=INT_LITERAL value=201 switchLine=10
yield#3 line=16 valueKind=PLUS value=inner + 3 switchLine=3
yield#4 line=20 valueKind=INT_LITERAL value=-1 switchLine=3
yield#5 line=22 valueKind=MULTIPLY value=n * 2 switchLine=3
yield#6 line=30 valueKind=INT_LITERAL value=100 switchLine=28
yield#7 line=32 valueKind=INT_LITERAL value=101 switchLine=28
switchExpressions=3
switchStatements=1
explicitYields=7
~~~

**Important observations in the output:**

- There are **three** `SwitchExpressionTree` nodes: the outer expression of `arrow`, the nested `switch (n % 2)`, and the expression in `colon`.
- There is **one** `SwitchTree`: the `statement` method uses a switch to call `println`.
- There are **seven** explicit `YieldTree` nodes. The `case 0 -> 10` branch **does not create a `YieldTree`**.
- `yield#2` on line 13 belongs to the **nested switch starting on line 10**.
- `yield#3` on line 16 belongs to the **outer switch starting on line 3**.
- Two different `yield` statements can produce different values depending on the control path, such as in the `if` inside `default`.

In the JDK output tested, `yield -1` was reported as `valueKind=INT_LITERAL`. **Do not infer from this output that every negative numeric literal must have the exact same internal shape in every compiler**, especially for generated source or varied syntactic contexts; always check the actual AST.

Line numbers and `node.getValue().toString()` strings are **source/compiler representations**. Changing line numbers, formatting, or JDK versions can change printed output. The API-stable properties are `Tree.Kind` and node relationships, not log formatting.

### 7.3. Why Does This Code Accurately Detect Yields?

From `task.parse()`, each `CompilationUnitTree` contains the AST of the parsed file. `v.scan(unit, null)` recursively traverses nodes, and whenever it encounters a `YieldTree`, it invokes `visitYield`. In that callback:

1. Increment `yields`.
2. Obtain `getCurrentPath().getParentPath()`.
3. Walk up the tree to the nearest `Tree.Kind.SWITCH_EXPRESSION`.
4. Read the start positions of the `YieldTree` and owning switch using `SourcePositions`.
5. Retrieve the syntactic expression kind from `node.getValue().getKind()`.
6. Call `super.visitYield(...)` to visit child nodes.

**Do not just take the first switch in the file** as the owner: source files can contain multiple switch expressions, deeply nested or located in different methods.

### 7.4. Why Not "Evaluate" `node.getValue`?

For `yield base + 1`, `getValue()` is a `PLUS` operator tree. The inspector only prints syntax; it **does not execute the analyzed program** and does not know the runtime value of `base`.

To infer expression types or resolve symbols, a tool may require the **`analyze()`** phase, `Trees.getTypeMirror(TreePath)`, and a full compiler context. To reason about complex control flow or constant propagation, additional analysis beyond `YieldTree.getValue()` is required.

Using `parse()` to locate syntax nodes is the purpose of the demo; it **does not guarantee the source code is valid with respect to types or control flow**. A production-quality analyzer must consume diagnostics, handle parse errors, and invoke appropriate compiler phases.

## 8. Common Misconceptions Around `YieldTree`

### 8.1. Direct Arrow Expressions Have No `YieldTree`

~~~java
// Illustrative snippet.
int result = switch (x) {
    case 1 -> 100;
    default -> 200;
};
~~~

There is one `SwitchExpressionTree` and `CaseTree` nodes, yet **zero `YieldTree` nodes**. This is still a valid switch expression that produces a value for `result`.

If your linter's goal is to collect **every result expression** of a switch, you must collect:

- The expression body of `case ... -> expression`.
- `YieldTree.getValue()` from `yield` statements that actually belong to that switch expression.

Do not infer the total number of results solely from `YieldTree`.

### 8.2. Arrow Blocks Need `yield` or `throw` on Appropriate Paths

~~~java
// INTENTIONALLY INVALID: block has a path completing normally without yield.
int result = switch (x) {
    case 1 -> {
        System.out.println("one");
        // Missing yield or throw.
    }
    default -> 0;
};
~~~

`javac` rejects this because a switch expression must produce a result when completing normally. Placing `yield` in only one `if` branch while leaving another execution path that fails to return a value can also be invalid.

Fixed version:

~~~java
// Illustrative snippet.
int result = switch (x) {
    case 1 -> {
        System.out.println("one");
        yield 1;
    }
    default -> 0;
};
~~~

### 8.3. Do Not Write Bare `case -> yield expression`

~~~java
// INTENTIONALLY INVALID:
int result = switch (x) {
    case 1 -> yield 1;
    default -> 0;
};
~~~

In an arrow rule, `yield` is a **statement**, not an expression allowed directly after the arrow in a switch expression. Use `case 1 -> 1;` or a block:

~~~java
int result = switch (x) {
    case 1 -> {
        yield 1;
    }
    default -> 0;
};
~~~

This pattern helps a linter distinguish an **expression body** from a **block containing a `YieldTree`**.

### 8.4. `yield` Inside an `if` Within a Switch Expression

~~~java
// Illustrative snippet inside a method.
int result = switch (x) {
    default -> {
        if (x < 0) {
            yield -1;
        }
        yield 1;
    }
};
~~~

There are **two `YieldTree` nodes** in the source, yet a single execution **passes through only one**. If a tool reports "number of yields executed at runtime," counting AST nodes alone is wrong; the AST shows **where statements are declared**, not execution frequency.

### 8.5. `yield` Inside Nested Switch Expressions

~~~java
// Illustrative snippet inside a method.
int result = switch (x) {
    default -> {
        int inner = switch (x % 2) {
            default -> {
                yield 7;    // Belongs to the inner switch expression.
            }
        };
        yield inner + 1;     // Belongs to the outer switch expression.
    }
};
~~~

The AST contains two `YieldTree` nodes, but each is bound to a **different switch target**. This is why you use `TreePathScanner` to walk up the parent path rather than assigning every yield to the closest switch by **source line proximity**, which is unreliable when nested.

### 8.6. `Thread.yield()` Does Not Create a `YieldTree`

~~~java
// Illustrative snippet.
Thread.yield();
~~~

This is a call to `java.lang.Thread.yield()`. The Compiler Tree API represents this call as a `MethodInvocationTree` inside an expression statement. **There is no `YieldTree`**.

Sharing the same identifier name is not enough to determine AST node kind; distinguish via syntax and node kind.

### 8.7. `yield` Is a Restricted Identifier

`yield` is a **restricted identifier** in modern Java syntax and should not be used as an unqualified method name in ways that obscure readability. A method call like `Thread.yield()` with a dot qualifier **differs** from the `yield expression;` statement.

Do not write an analyzer using a regex `/yield/` and assume every text match is a yield statement. Comments, method names, string literals, and expressions can contain that word without any relation to an AST `YieldTree`.

## 9. Semantic Rules to Remember When Analyzing `YieldTree`

### 9.1. `yield` Requires a Valid Switch-Expression Target

The Java Language Specification states that `yield` transfers control to the **nearest enclosing switch expression** according to grammatical structure. If no valid target exists, it is a compile-time error.

Intentionally invalid example:

~~~java
// INTENTIONALLY INVALID: standalone switch statement produces no result.
switch (x) {
    case 1 -> {
        yield 1;
    }
    default -> {}
}
~~~

Here `switch` is a statement, not an expression; a statement itself cannot receive a `yield` value.

**Note:** You should not make the sweeping claim that "any `YieldTree` appearing inside a `SwitchTree` is invalid": in complex nesting, there can be a **switch statement nested inside a switch expression**, and a `yield` might legitimately target the enclosing switch expression according to JLS rules. To understand the target, inspect the ancestor path and semantic checks rather than checking just one ancestor and jumping to conclusions.

### 9.2. Cannot Jump Across Lambda or Method Boundaries

~~~java
// INTENTIONALLY INVALID if yield tries to return to the outer switch expression.
int result = switch (x) {
    default -> {
        java.util.function.IntSupplier s = () -> {
            yield 1;
        };
        yield s.getAsInt();
    }
};
~~~

A `yield` inside a lambda cannot jump out to deliver a value to a switch expression outside the lambda. This is a **compile-time error**. Instead, the lambda uses `return 1;`, and the outer block executes `yield s.getAsInt();`.

**Takeaway for analyzers:** walking up ancestors to find the nearest switch is a syntactic step, but if you cross a lambda, method, constructor, or initializer boundary, you must respect JLS control-flow limits. Do not treat the presence of an ancestor `SWITCH_EXPRESSION` anywhere above as sufficient for valid source code.

### 9.3. A `yield` Expression Cannot Be `void`

~~~java
// INTENTIONALLY INVALID: println returns void.
int result = switch (x) {
    default -> {
        yield System.out.println("hello");
    }
};
~~~

A `yield` must provide a value compatible with the target switch expression; you cannot yield a `void` expression. The AST may still contain a `YieldTree` after the parse phase, so **analyze/type checking** must catch this error.

### 9.4. Exhaustiveness and Result Types Are Not Decided by `YieldTree`

A switch expression must be **exhaustive** (covering input values according to Java rules). The `yield` statements across branches must supply values compatible with the switch expression's target type in its context.

`YieldTree.getValue()` cannot tell you "every selector value has a branch" or "the switch expression type is definitely `int`" without analyzing `CaseTree`, the selector, and type attribution.

For instance, `default -> throw new ...` allows a branch to terminate via an exception **without needing a yield**. A linter finding fewer yields than cases does not mean the switch lacks a result.

## 10. Practical Guide to Building a `YieldTree`-Based Linter

### 10.1. Choose the Analysis Question First

Different goals require different traversal approaches:

| Question | Appropriate AST / API |
|---|---|
| How many explicit `yield` statements exist? | `visitYield`, count `YieldTree` |
| What is the syntactic expression of each yield? | `YieldTree.getValue()` and expression subtrees |
| Which line is the yield on? | `SourcePositions` + `LineMap` |
| Which switch expression owns the yield? | `TreePathScanner`, find nearest valid `SWITCH_EXPRESSION` |
| How many switch expressions exist? | `visitSwitchExpression` |
| How many switch statements exist? | `visitSwitch` |
| Does an arrow case return an expression directly? | `CaseTree.getCaseKind()` + `getBody()` |
| Which statements are in a colon case? | `CaseTree.getStatements()` |
| What is the type of the yielded value? | Semantic analysis phase + `Trees.getTypeMirror(TreePath)` |
| Do all paths produce a result? | Control-flow/semantic analysis, not just counting yields |
| What is the exact original source snippet of the yield? | Start/end positions on source text |
| How many times does yield execute at runtime? | Runtime instrumentation/profiling, not AST count |

### 10.2. Do Not Mutate the AST via Internal Casts

The Compiler Tree API exposes `com.sun.source.tree.*` interfaces provided by the JDK for reading syntax trees. The Javadoc warns that **these interfaces may evolve as the language develops**, so tools need version compatibility tests.

Do not depend unnecessarily on `com.sun.tools.javac.tree.JCTree` or internal compiler implementation classes just to read a `yield` node. Internal APIs can change or remain unexported; using `YieldTree`, `TreePathScanner`, and `JavacTask` keeps code clean and suitable for source analysis tools.

You should also **avoid implementing `Tree` yourself** or mutating existing nodes in place to "rewrite" a switch expression. The Compiler Tree API primarily provides an **AST view**, not a stable mutable builder API for arbitrary AST transformations. For code rewriting, choose infrastructure designed for source rewriting and semantic verification.

### 10.3. Do Not Conflate Parse, Analyze, and Execute Phases

These are three distinct activities:

1. **Parse**: builds the AST structure from source. `JavacTask.parse()` is the focus of the demo.
2. **Analyze**: checks types, symbol resolution, control flow, and compile-time errors. You can use `JavacTask.analyze()` together with compiler diagnostics if the tool requires it.
3. **Execute**: runs bytecode on the JVM; this **does not happen** merely because you call `parse()` or `analyze()`.

**Do not execute untrusted user source inside a linter** just to discover what a yield expression would return: the code could have side effects, I/O, or untrusted input.

When analyzing generated code or code being actively edited in an IDE, handle syntax errors and unresolved symbols gracefully to avoid crashes; the AST may contain `ErroneousTree` nodes or lack valid positions.

## 11. Modular Projects and JDK Environment Requirements

The inspector example uses two groups of APIs:

- `javax.tools.JavaCompiler`, `JavaFileObject`, `ToolProvider`: module **`java.compiler`**.
- `com.sun.source.tree.*`, `com.sun.source.util.JavacTask`/`Trees`: module **`jdk.compiler`**.

When writing **`module-info.java`** for a modular Java tool, you may need:

~~~java
// Illustrative snippet for a tool's module-info.java; do not use
// with the classpath example above unless modularizing the project.
module example.yield.inspector {
    requires java.compiler;
    requires jdk.compiler;
}
~~~

`ToolProvider.getSystemJavaCompiler()` requires a **JDK/runtime with a compiler**; in a runtime image built with `jlink` without the corresponding compiler module, it may return `null`. The example explicitly checks this case with a clear exception.

When packaging a linter as an application, ensure the runtime includes `jdk.compiler` and `java.compiler`, not just `java.base`. Running on a newer JDK lets you parse newer syntax; AST nodes and `CaseTree` APIs also evolve alongside the language.

**Recommendation:** choose the **JDK toolchains** you want to support, test on target versions, and do not assume every syntax construct parses identically across old and new JDKs. The example restricts input syntax with `--release 17` for stable results on Java 17 code.

## 12. Common Pitfalls

| Symptom / Misconception | Cause | Resolution |
|---|---|---|
| Counting `yield` with regex | Matches comments, strings, `Thread.yield` | Use `YieldTree` in the AST |
| Finding no `YieldTree` for `case 0 -> 10` | Branch returns an expression directly without `yield` | Read `CaseTree.getBody()` for `RULE` |
| Treating `YieldTree` as `ExpressionTree` | `yield` is a statement wrapping an expression | Use `node.getValue()` |
| Thinking `getValue()` is a runtime result | API returns a syntactic `ExpressionTree` | Use syntax only, or combine with type analysis if needed |
| Equating `YieldTree` count to value-producing branches | Arrow-expression and `throw` branches have no `YieldTree` | Analyze both `CaseTree` and control flow |
| Associating `yield` with the nearest switch by line number | Nested switch expressions break line-proximity heuristics | Walk up `TreePath` to the proper owner |
| Treating `SwitchTree` like `SwitchExpressionTree` | A statement is not a value-producing expression | Distinguish `visitSwitch` and `visitSwitchExpression` |
| Using `break 10` instead of `yield 10` | Old preview syntax, not applicable to modern Java | Use `yield` or an arrow expression |
| Using `return` inside a block to return a switch value | `return` exits the method, not equivalent to `yield` | Use `yield` in switch expressions |
| Writing bare `case -> yield x;` | `yield` is a statement, not an expression body | Use `case -> x;` or `case -> { yield x; }` |
| Missing `yield` on one path of a block | Switch expression fails to complete with a value | Ensure `yield` or `throw` on all appropriate paths |
| `yield` crossing a lambda or method boundary | Cannot jump across execution boundaries | Use `return` inside the lambda and `yield` outside |
| Yielding a `void` expression | Switch expression requires a value | Use a value-producing expression |
| Assuming `task.parse()` success means fully valid source | Parsing is not full semantic analysis | Inspect diagnostics and use `analyze()` when needed |
| Treating `Tree.toString()` as exact source | AST pretty-printing may alter spacing/comments | Use source positions on original text |
| Assuming `LineMap` always has valid positions | Generated/erroneous trees may lack positions | Check `Diagnostic.NOPOS` |
| Running inspector on a JRE without a compiler | `ToolProvider.getSystemJavaCompiler() == null` | Run on a JDK or runtime containing `jdk.compiler` |
| Using `CaseTree.getExpression()` in new code | Deprecated in current JDKs | Use `getExpressions()`/`getLabels()` per baseline |
| Implementing or mutating `Tree` manually | AST view is not a guaranteed stable builder API | Use dedicated source rewriting tools |
| Counting all parsed code as executed | AST contains branches not taken at runtime | Distinguish syntax counts from execution paths |

## 13. Exercises and Solutions

**Question 1.** What node does `YieldTree` represent?

**Answer:** A **`yield expression;` statement**. It is a `StatementTree` with kind `Tree.Kind.YIELD`; `getValue()` returns the `ExpressionTree` of the yielded expression.

**Question 2.** Does `case 1 -> 100;` in a switch expression require a `YieldTree`?

**Answer:** No. `100` is directly the expression body of the rule case; to collect it, use `CaseTree.getBody()`, not only `YieldTree` scanning.

**Question 3.** What nodes are in `case 1 -> { int n = 2; yield n * 3; }`?

**Answer:** A `RULE` `CaseTree` whose body is a `BlockTree`; inside the block are a `VariableTree` and a **`YieldTree`**, with `getValue()` being a binary expression (`n * 3`).

**Question 4.** A file has three switch expressions and seven yield statements. Does one run execute seven yields?

**Answer:** That cannot be inferred. The AST counts **statement declarations**, whereas runtime executes only the selected branches. A single case may even have multiple yields in different `if` branches.

**Question 5.** Does `Thread.yield()` create a `YieldTree`?

**Answer:** No. That is a method invocation inside an expression statement; having the identifier name `yield` does not determine the AST kind.

**Question 6.** What should you use to find the target switch expression of a `yield` in nested switches?

**Answer:** Use `TreePathScanner.getCurrentPath()`, walk up `TreePath` to the nearest `Tree.Kind.SWITCH_EXPRESSION`, and apply semantic rules if needed.

**Question 7.** Does `YieldTree.getValue()` return the number `204` at runtime when the expression is `inner + 3`?

**Answer:** No. It returns the `ExpressionTree` describing `inner + 3`; runtime values only exist when the program runs with concrete data.

**Question 8.** Is a `switch statement` a valid yield target like a switch expression?

**Answer:** No. `yield` produces the result of a **switch expression**. A standalone switch statement has no result to receive a yield.

**Question 9.** Why is `JavacTask.parse()` not enough to prove a `yield` is valid?

**Answer:** Parsing builds the AST; validity of types, control flow, exhaustiveness, and control boundaries still requires semantic analysis and compiler diagnostics.

**Question 10.** Which APIs do you call to get the line number of a `YieldTree`?

**Answer:** `Trees.getSourcePositions().getStartPosition(unit, node)` to get the source offset, followed by `unit.getLineMap().getLineNumber(offset)`. Production tools must handle unknown positions.

**Question 11.** Is using `return 1` instead of `yield 1` inside an arrow block of a switch expression equivalent?

**Answer:** No. `return` targets the enclosing method or lambda, whereas `yield` targets the switch expression. Do not use `return` as a branch result mechanism.

**Question 12.** Should you directly use `com.sun.tools.javac.tree.JCTree` to access a yield node?

**Answer:** That is unnecessary. Use `com.sun.source.tree.YieldTree` and the public visitor APIs in `jdk.compiler`; still run compatibility tests because the Compiler Tree API can evolve.

**Question 13.** Can a linter rule "every switch branch produces a result" be implemented by checking that every `CaseTree` contains at least one `YieldTree`?

**Answer:** No. Arrow rules with expression bodies return values without `yield`, `throw` branches return no value, and a block with `yield` on one path but missing on another can still be invalid. You must analyze **each case form and control flow**.

## Official References

- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): switch expressions standardized in Java 14, with the `yield` statement.
- [Oracle Java 25 — YieldTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/YieldTree.html): `YieldTree extends StatementTree` and `getValue()`.
- [Oracle Java 25 — Tree.Kind](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/Tree.Kind.html): `YIELD` and `SWITCH_EXPRESSION` kinds.
- [Oracle Java 25 — SwitchExpressionTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/SwitchExpressionTree.html): selector `getExpression()` and `getCases()`.
- [Oracle Java 25 — CaseTree](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): `CaseKind.RULE`/`STATEMENT`, `getBody()`/`getStatements()`, current APIs.
- [Oracle Java 25 — TreeScanner](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/TreeScanner.html): `visitYield`, `visitSwitchExpression`, and child scanning rules.
- [Oracle Java 17 — TreePathScanner](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/TreePathScanner.html): ancestor path tracking and `getCurrentPath()`.
- [Oracle Java 17 — JavacTask](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html): `parse()`, `analyze()`, and compiler tasks.
- [Oracle Java 17 — Trees](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/Trees.html): `getSourcePositions()`, `getTypeMirror()`, and tree utilities.
- [Oracle Java 17 — SourcePositions](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.compiler/com/sun/source/util/SourcePositions.html): start/end positions of syntax trees.
- [Oracle Java 17 — JLS 14.21: The yield Statement](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.21): yield target, compile-time error conditions, and control-flow restrictions.
- [Oracle Java 17 — JLS 15.28: Switch Expressions](https://docs.oracle.com/javase/specs/jls/se17/html/jls-15.html#jls-15.28): semantic rules for switch expressions.
- [Oracle Java 26 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/26/language/switch-expressions-statements.html): syntax guidance still applicable on modern JDKs.

**Key takeaway:** `YieldTree` represents **the `yield expression;` statement itself**, not every result across all switch branches. Use `getValue()` to retrieve the **yielded expression AST**, `visitYield` to locate yield statements, and `TreePathScanner` to match each yield with its **nearest valid switch expression**. Branches written `case -> expression` have no `YieldTree`, `throw` branches do not yield, and a standalone switch statement is not a value-producing target. Combine `CaseTree` analysis, source positions, and semantic diagnostics whenever building an accurate linter.
