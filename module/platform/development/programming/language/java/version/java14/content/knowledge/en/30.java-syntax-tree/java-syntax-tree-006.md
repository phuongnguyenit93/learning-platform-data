# Analyzing Nested Java Syntax Trees While Preserving Control Context

## 1. Problem to Solve

In Java, a statement can sit deep inside multiple nested constructs: method → labeled loop → `if` branch → `switch` → `case` branch → `break`. If an analysis tool simply counts `if`, `for`, `return`, `yield`, or `break` statements **without remembering the enclosing structures**, it can easily misreport the statement's meaning.

Example:

```java
outer:
for (int i = 0; i < 2; i++) {
    if (i == 0) {
        switch (i) {
            case 0 -> { break outer; }
            default -> {}
        }
    } else {
        continue outer;
    }
}
```

Both statements share the label `outer`, yet their meanings differ:

- `break outer` terminates the **entire labeled statement `outer: for (...) ...`**.
- `continue outer` advances to the **next iteration** of the loop labeled `outer`.
- The intervening `switch` is **not the target** of `break outer`, even though it is closer in AST depth.
- An unlabeled `continue` in a context with multiple loops targets the **nearest** eligible enclosing loop.

Similarly, a `return` inside a lambda body **does not exit the method containing the lambda**; a `yield` completes a **`switch` expression**, not the entire method.

This lesson shows how to use the **Java Compiler Tree API** to traverse an AST (*Abstract Syntax Tree*), maintain **control context** when entering and exiting nested constructs, and identify control targets at the **syntactic** level. It also draws a clear line between **AST traversal** and a **Control-Flow Graph (CFG)**: walking a tree does not automatically construct a complete runtime execution model.

**Version context:** `switch` expressions and `yield` became standard features in **Java 14** (JEP 361), making them classic examples for nested control analysis. `TreePathScanner` in the `jdk.compiler` module remains a supported API on modern JDKs. The complete program uses **Java 17+**, without relying on preview features or internal implementation classes `com.sun.tools.javac.*`.

## 2. Distinguishing AST, Parent Path, and Control Context

These three concepts are related, yet **not synonymous**:

| Component | What Does It Describe? | What Does It Not Solve on Its Own? |
| --- | --- | --- |
| **AST** | Syntactic structure: `IfTree`, `ForLoopTree`, `SwitchTree`, `ReturnTree`, etc. | Actual execution order, iteration counts, which paths are feasible |
| **`TreePath`** | Chain of nodes from the compilation unit to the current node | Does not directly deduce targets of `break`, `continue`, `return`, or exception edges |
| **Control Context** | Logical state maintained by the analyzer: current method/lambda, `then/else` branch, loop/case/switch, active labels | Does not prove data flow, reachability, or runtime side effects |

A tool should use **`TreePathScanner` to walk the tree properly** and use a **lifecycle-managed context stack/frame** to represent the details relevant to the analysis question.

For example, analyzing a `break` statement might have the context:

```text
METHOD:evaluate
  > LABEL:outer
  > LOOP
  > IF_THEN
  > SWITCH_STMT
  > CASE
  > IF_THEN
  > BREAK
```

The statement sits deep inside a `switch`, yet the control target of `break outer` is still the **labeled statement `outer`**. If an analyzer only remembers "the nearest control node is `switch`," the analysis will be wrong.

### Why Not Match Braces Using String Scanning?

Regular expressions or counting `{`/`}` in raw source text are easily tripped up by comments, strings, text blocks, lambdas, annotations, and braceless `if` syntax. Java also has the *dangling else* rule: an `else` binds grammatically to the nearest `if` lacking an `else`, not merely by indentation or whitespace.

Use a **Java parser matching the language version** to obtain the tree structure before analyzing context.

## 3. Still-Applicable APIs: `com.sun.source.tree` and `TreePathScanner`

Key types to know:

| API | Role |
| --- | --- |
| `javax.tools.ToolProvider.getSystemJavaCompiler()` | Obtains the Java compiler provided by the JDK |
| `com.sun.source.util.JavacTask` | Compiler task providing `parse()` and `analyze()` |
| `com.sun.source.tree.CompilationUnitTree` | AST root of a source file |
| `TreePathScanner<R,P>` | Visitor that traverses the tree and automatically updates `TreePath` for the current node |
| `TreePathScanner.getCurrentPath()` | Retrieves the AST path of the node currently handled by the visitor |
| `IfTree` | Condition, `then` branch, and `else` branch |
| `ForLoopTree`, `WhileLoopTree`, `EnhancedForLoopTree` | Loop nodes |
| `LabeledStatementTree` | Labeled statement, e.g., `outer: for (...)` |
| `SwitchTree` | `switch` **statement** |
| `SwitchExpressionTree` | Value-producing `switch` **expression** |
| `CaseTree` | A `case`/branch inside a `switch` |
| `BreakTree`, `ContinueTree`, `ReturnTree`, `YieldTree` | Control-transfer statements |

For programs running on the **classpath**, you do not need to import compiler internal packages. For modular programs with `module-info.java`, the module using the Tree API must declare a dependency on `jdk.compiler` (and any other required modules).

```java
module ast.example {
    requires jdk.compiler;
}
```

This is an **illustrative module descriptor**, not used alongside running the simple classpath `Main.java` below.

**Note:** `TreePathScanner` differs from `TreeScanner` in automatically maintaining the **current path**. From a `visitXxx` method, call `super.visitXxx` to visit children, or explicitly call `scan(child, p)` when you need to control ordering and context. If you scan children manually and also call `super` as usual, nodes may be analyzed **twice**.

## 4. Control-Flow Rules to Remember Before Implementing

| Statement | Target Under Java Semantics | Common Nesting Pitfall |
| --- | --- | --- |
| `break;` | Nearest eligible enclosing loop or **switch statement** | Does not target `if` or a switch expression |
| `break label;` | Matching **labeled statement** | Can exit out of multiple nested constructs |
| `continue;` | Nearest eligible enclosing loop | Does not target `switch` or `if` |
| `continue label;` | Matching labeled loop | The label must be attached to a valid **iteration statement** |
| `return;` / `return value;` | Current executable entity: method/constructor or lambda depending on context and valid return form | `return` inside a lambda does not exit the outer method |
| `yield expr;` | Nearest valid enclosing `switch` expression | Not `return`; cannot exit a `switch` statement |
| `throw expr;` | Transfers via exception handling mechanism | Requires accounting for `catch`/`finally` and implicit exception edges |
| `if` / `else` | Selects branch based on runtime condition value | AST contains both branches; does not say which executes |
| `for` / `while` / `do` | Iterates while condition permits | AST traversal visits each node **once**; does not simulate iteration counts |
| `try` / `catch` / `finally` | Normal flow and abrupt completion flow | `finally` can execute even on `return`/`break` and can alter completion behavior |

These rules are grounded in the Java Language Specification, especially **normal/abrupt completion** (`14.1`) and `break`/`continue`/`return`/`yield` (`14.15`–`14.17`, `14.21`).

**Important boundary:** a `switch` **statement** and a `switch` **expression** are two distinct AST node types. When a tool looks only for the `switch` token and treats them as one kind, `break`/`yield` analysis will fail.

## 5. Designing the Context Stack

An intuitive implementation maintains a `Deque<Frame>`:

```java
record Frame(String type, String label) {}

Deque<Frame> frames = new ArrayDeque<>();
```

This is an illustrative declaration inside a class/method with appropriate imports; it is not a standalone program.

Each frame represents a layer of context, for example:

- `METHOD:evaluate`: name of the method currently analyzed.
- `LAMBDA`: marks a lambda body boundary.
- `LABEL:outer`: a labeled statement is in scope.
- `LOOP`: currently inside a loop.
- `IF_THEN` or `IF_ELSE`: which branch an AST node belongs to.
- `SWITCH_STMT` or `SWITCH_EXPR`: distinguishes statements from expressions.
- `CASE` or `DEFAULT`: position within a case.

Stack management rules:

1. **Upon entering** a context-bearing node, `push(frame)`.
2. **Traverse** child nodes while the frame stays on the stack.
3. **Upon exiting** the node, `pop()`.
4. Use `try/finally` to guarantee popping even if the visitor throws an exception.
5. When entering a **different executable entity** (method, lambda, initializer, or nested class), prevent resolving jump targets across invalid boundaries.
6. Do not use a single global boolean like `insideLoop`: it cannot represent nesting depth, multiple loops, or scope boundaries.

Helper pattern:

```java
private Void inside(String type, String label, Supplier<Void> visit) {
    frames.push(new Frame(type, label));
    try {
        return visit.get();
    } finally {
        frames.pop();
    }
}
```

With this pattern, a `break` inside a `switch` nested in a `for` can walk backward from the innermost frame to outer frames cleanly. Upon exiting the `switch`, the `SWITCH_STMT` frame is popped on time and does not "leak" into subsequent statements.

## 6. Complete Java 17+ Program: Analyzing Nested Constructs

The following program uses `JavaCompiler` and `JavacTask` to parse **a simulated Java source file stored in memory**, then uses `TreePathScanner` to record control-transfer statements.

The illustrative scanner tracks `METHOD`, `LAMBDA`, `LABEL`, `LOOP`, `IF_THEN`, `IF_ELSE`, `SWITCH_STMT`, `SWITCH_EXPR`, and `CASE/DEFAULT` separately. On valid test input, it locates the nearest appropriate target for `break`, `continue`, `return`, and `yield`.

### Complete File `Main.java`

```java
import com.sun.source.tree.*;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
import java.net.URI;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.Iterator;
import java.util.List;
import java.util.function.Supplier;
import javax.tools.*;

public class Main {
    record Frame(String type, String label) {
        String display() {
            return label.isEmpty() ? type : type + ":" + label;
        }
    }

    static class ContextScanner extends TreePathScanner<Void, Void> {
        private final Deque<Frame> frames = new ArrayDeque<>();

        private Void inside(String type, String label, Supplier<Void> visit) {
            frames.push(new Frame(type, label));
            try {
                return visit.get();
            } finally {
                frames.pop();
            }
        }

        private String context() {
            List<String> parts = new ArrayList<>();
            Iterator<Frame> iterator = frames.descendingIterator();
            while (iterator.hasNext()) {
                parts.add(iterator.next().display());
            }
            return String.join(" > ", parts);
        }

        private String nearest(String... types) {
            for (Frame frame : frames) {
                for (String type : types) {
                    if (frame.type().equals(type)) {
                        return frame.display();
                    }
                }
                if (frame.type().equals("METHOD")
                        || frame.type().equals("LAMBDA")) {
                    break;
                }
            }
            return "UNRESOLVED";
        }

        private String labeled(String label) {
            for (Frame frame : frames) {
                if (frame.type().equals("LABEL")
                        && frame.label().equals(label)) {
                    return frame.display();
                }
                if (frame.type().equals("METHOD")
                        || frame.type().equals("LAMBDA")) {
                    break;
                }
            }
            return "UNRESOLVED";
        }

        private void report(String operation, String target) {
            System.out.println(operation + " -> " + target
                    + " | " + context()
                    + " | ast=" + getCurrentPath().getLeaf().getKind());
        }

        @Override
        public Void visitMethod(MethodTree tree, Void p) {
            return inside("METHOD", tree.getName().toString(),
                    () -> super.visitMethod(tree, p));
        }

        @Override
        public Void visitLambdaExpression(LambdaExpressionTree tree, Void p) {
            return inside("LAMBDA", "",
                    () -> super.visitLambdaExpression(tree, p));
        }

        @Override
        public Void visitLabeledStatement(LabeledStatementTree tree, Void p) {
            return inside("LABEL", tree.getLabel().toString(),
                    () -> super.visitLabeledStatement(tree, p));
        }

        @Override
        public Void visitForLoop(ForLoopTree tree, Void p) {
            return inside("LOOP", "",
                    () -> super.visitForLoop(tree, p));
        }

        @Override
        public Void visitWhileLoop(WhileLoopTree tree, Void p) {
            return inside("LOOP", "",
                    () -> super.visitWhileLoop(tree, p));
        }

        @Override
        public Void visitDoWhileLoop(DoWhileLoopTree tree, Void p) {
            return inside("LOOP", "",
                    () -> super.visitDoWhileLoop(tree, p));
        }

        @Override
        public Void visitEnhancedForLoop(EnhancedForLoopTree tree, Void p) {
            return inside("LOOP", "",
                    () -> super.visitEnhancedForLoop(tree, p));
        }

        @Override
        public Void visitIf(IfTree tree, Void p) {
            scan(tree.getCondition(), p);
            inside("IF_THEN", "",
                    () -> scan(tree.getThenStatement(), p));
            if (tree.getElseStatement() != null) {
                inside("IF_ELSE", "",
                        () -> scan(tree.getElseStatement(), p));
            }
            return null; // Already scanned each child once.
        }

        @Override
        public Void visitSwitch(SwitchTree tree, Void p) {
            return inside("SWITCH_STMT", "",
                    () -> super.visitSwitch(tree, p));
        }

        @Override
        public Void visitSwitchExpression(SwitchExpressionTree tree, Void p) {
            return inside("SWITCH_EXPR", "",
                    () -> super.visitSwitchExpression(tree, p));
        }

        @Override
        public Void visitCase(CaseTree tree, Void p) {
            String branch = tree.getExpressions().isEmpty()
                    ? "DEFAULT" : "CASE";
            return inside(branch, "", () -> super.visitCase(tree, p));
        }

        @Override
        public Void visitBreak(BreakTree tree, Void p) {
            String target = tree.getLabel() == null
                    ? nearest("LOOP", "SWITCH_STMT")
                    : labeled(tree.getLabel().toString());
            report("BREAK", target);
            return super.visitBreak(tree, p);
        }

        @Override
        public Void visitContinue(ContinueTree tree, Void p) {
            String target = tree.getLabel() == null
                    ? nearest("LOOP")
                    : labeled(tree.getLabel().toString());
            report("CONTINUE", target);
            return super.visitContinue(tree, p);
        }

        @Override
        public Void visitReturn(ReturnTree tree, Void p) {
            report("RETURN", nearest("LAMBDA", "METHOD"));
            return super.visitReturn(tree, p);
        }

        @Override
        public Void visitYield(YieldTree tree, Void p) {
            report("YIELD", nearest("SWITCH_EXPR"));
            return super.visitYield(tree, p);
        }
    }

    public static void main(String[] args) throws Exception {
        String source = """
                class Sample {
                    static int evaluate(int x) {
                        outer:
                        for (int i = 0; i < 2; i++) {
                            if (x > 0) {
                                switch (i) {
                                    case 0 -> {
                                        if (x > 10) break outer;
                                    }
                                    default -> {}
                                }
                            } else {
                                continue outer;
                            }
                        }
                        return switch (x) {
                            case 0 -> 0;
                            default -> {
                                if (x < 0) yield -1;
                                yield x;
                            }
                        };
                    }

                    static java.util.function.IntUnaryOperator op() {
                        return n -> {
                            if (n < 0) return -1;
                            return n + 1;
                        };
                    }
                }
                """;

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "A JDK with jdk.compiler is required");
        }

        JavaFileObject file = new SimpleJavaFileObject(
                URI.create("string:///Sample.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignoreEncodingErrors) {
                return source;
            }
        };

        DiagnosticCollector<JavaFileObject> diagnostics =
                new DiagnosticCollector<>();
        JavacTask task = (JavacTask) compiler.getTask(
                null, null, diagnostics,
                List.of("--release", "17", "-proc:none"),
                null, List.of(file));

        Iterable<? extends CompilationUnitTree> units = task.parse();
        task.analyze(); // Validate source, without generating class files.
        if (diagnostics.getDiagnostics().stream().anyMatch(
                d -> d.getKind() == Diagnostic.Kind.ERROR)) {
            throw new IllegalStateException(
                    "Sample source has Java errors");
        }

        ContextScanner scanner = new ContextScanner();
        for (CompilationUnitTree unit : units) {
            scanner.scan(unit, null);
        }
    }
}
```

**Compile and run with JDK 17 or newer:**

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main
```

The program requires a **JDK with a compiler**; a stripped runtime lacking `jdk.compiler` may not provide `ToolProvider.getSystemJavaCompiler()`. `-proc:none` disables annotation processor execution for the demo task, preventing a simple test source from triggering unnecessary annotation processing.

### Exact Verified Stdout

```text
BREAK -> LABEL:outer | METHOD:evaluate > LABEL:outer > LOOP > IF_THEN > SWITCH_STMT > CASE > IF_THEN | ast=BREAK
CONTINUE -> LABEL:outer | METHOD:evaluate > LABEL:outer > LOOP > IF_ELSE | ast=CONTINUE
RETURN -> METHOD:evaluate | METHOD:evaluate | ast=RETURN
YIELD -> SWITCH_EXPR | METHOD:evaluate > SWITCH_EXPR > DEFAULT > IF_THEN | ast=YIELD
YIELD -> SWITCH_EXPR | METHOD:evaluate > SWITCH_EXPR > DEFAULT | ast=YIELD
RETURN -> METHOD:op | METHOD:op | ast=RETURN
RETURN -> LAMBDA | METHOD:op > LAMBDA > IF_THEN | ast=RETURN
RETURN -> LAMBDA | METHOD:op > LAMBDA | ast=RETURN
```

**Verification:** the program was compiled with `javac --release 17` and ran successfully on a modern JDK; all **8 lines** match the output above. The program analyzes **a `Sample` class embedded as a string literal**, without executing `Sample.evaluate(...)` or `Sample.op()`.

## 7. How to Read the Output Without Confusing It with Runtime Order

### 7.1. Two Kinds of Labeled Loop Transfer

`BREAK -> LABEL:outer` comes from the statement inside `case 0` of the `switch statement`, inside `IF_THEN`, inside the `for` labeled `outer`. It exits the entire labeled statement.

`CONTINUE -> LABEL:outer` appears in the `else` branch of `if (x > 0)`. It advances to the next iteration of the labeled `for` loop.

A tool that merely logs "break inside switch" would report the wrong target for `break outer`; a tool that omits `IF_ELSE` would lose the fact that `continue outer` lies in the opposite branch from `break outer`.

### 7.2. `return switch (...)` Creates Two Control Layers

The snippet:

```java
return switch (x) {
    case 0 -> 0;
    default -> {
        if (x < 0) yield -1;
        yield x;
    }
};
```

has an **outer `ReturnTree`** and an **inner `SwitchExpressionTree`**. The `yield` statements supply values to the switch expression; the **method's `return`** returns the final value to the method's caller.

`TreePathScanner` traversal **prints the `RETURN` event before the `YIELD` events** because the `ReturnTree` visitor runs before the scanner descends into its child expression. That is **tree-traversal order**, **not execution order**. At runtime, the `switch` expression must be evaluated to produce its value before `return` completes.

**Do not use AST log order to conclude that "return happens before yield" at runtime.**

### 7.3. `return` Inside a Lambda Differs from Method `return`

In `op()`:

```java
return n -> {
    if (n < 0) return -1;
    return n + 1;
};
```

- The outer `return n -> ...` returns **a functional interface object** from `op()`.
- The two `return` statements in the **lambda body** return results when **the lambda is invoked**, rather than exiting `op()` at lambda creation time.
- The scanner stack displays `METHOD:op > LAMBDA`. When resolving the target of a `return` inside a lambda, resolution must stop at the nearest `LAMBDA`.

Do not walk backward from `ReturnTree` to the nearest `MethodTree` in `TreePath` while skipping `LambdaExpressionTree`, as that assigns the wrong control target.

## 8. Why Scan `if` in Three Separate Parts?

`IfTree` provides three components:

```java
tree.getCondition()
tree.getThenStatement()
tree.getElseStatement()
```

`getElseStatement()` may return `null` if there is no `else` branch.

In the example program:

```java
@Override
public Void visitIf(IfTree tree, Void p) {
    scan(tree.getCondition(), p);
    inside("IF_THEN", "",
            () -> scan(tree.getThenStatement(), p));
    if (tree.getElseStatement() != null) {
        inside("IF_ELSE", "",
                () -> scan(tree.getElseStatement(), p));
    }
    return null;
}
```

This design makes sense because:

1. The condition is scanned **outside** the `IF_THEN`/`IF_ELSE` frames. The condition is evaluated to decide the branch, rather than belonging to either branch's body.
2. When scanning `then`, `IF_THEN` is pushed.
3. When scanning `else`, `IF_ELSE` is pushed.
4. Frames are popped after each child scan finishes; siblings never inherit the wrong frame.
5. Returning `null` prevents calling `super.visitIf(...)` afterward, because all children have already been scanned once; otherwise conditions and branches would be scanned a second time.

If an analysis needs to know **when it is inside a condition expression**, it can wrap `scan(tree.getCondition(), p)` in a separate `IF_CONDITION` frame, rather than placing the condition under `IF_THEN`.

### `else if` Is Actually an `if` Nested Inside `else`

```java
if (a) {
    actionA();
} else if (b) {
    actionB();
} else {
    actionC();
}
```

This is an **illustrative snippet**; variables and methods would need to be declared in a real program. In the AST, `else if (b)` is an **`IfTree` inside `getElseStatement()` of `if (a)`**. A scanner may record the nested context `IF_ELSE > IF_THEN` for `actionB()`.

Do not flatten `if` and `else if` into independent branches while forgetting prior conditions. When building path conditions, `actionB`'s branch also carries **`!a && b`** under a simple side-effect-free interpretation.

### "Dangling Else"

```java
if (a)
    if (b)
        actionA();
    else
        actionB();
```

By Java grammar, the `else` binds to **`if (b)`**, not `if (a)`. This is a syntactic illustration. `IfTree.getElseStatement()` reflects the parser's resolved structure; do not guess from text indentation.

## 9. Handling Loops and Labels with Accurate Scoping

In the example, `visitForLoop` pushes `LOOP` before calling `super.visitForLoop`. That tells descendants they reside inside a loop construct. For a more detailed analyzer, however, you may distinguish the four phases of `for`:

```text
for (
    initializer;   // runs once upon entering the loop
    condition;     // checked before each iteration
    update         // runs after body / eligible continue
) {
    body;           // loop body
}
```

An advanced visitor can push `FOR_INIT`, `FOR_CONDITION`, `FOR_UPDATE`, and `FOR_BODY` when scanning each part. Do not conclude that an expression in `update` and a statement in `body` execute the same number of times or in the same order merely because both share a `ForLoopTree` parent.

**`continue` does not simply "jump to the top of the file."** In a basic `for` loop, after a valid `continue`, the update expressions execute per loop rules before the condition is re-checked for the next iteration. In `while`/`do`/enhanced `for`, continuation differs in execution structure. A basic AST scanner only identifies the **target loop**, without creating full CFG edges.

### Label Target Table

| Valid Code Pattern | Meaning |
| --- | --- |
| `outer: for (...) { break outer; }` | Exits labeled statement `outer` |
| `outer: for (...) { continue outer; }` | Continues loop labeled `outer` |
| `label: { break label; }` | `break` can exit a labeled block |
| `label: { continue label; }` | **Invalid** because `continue` labels require an iteration statement |
| `for (...) { switch (...) { case ...: break; } }` | Unlabeled `break` exits the nearest `switch statement` |
| `for (...) { if (...) continue; }` | Unlabeled `continue` targets the nearest loop |

In the demo, `labeled(String)` only searches for a **named label** on the stack and prints the target. It is applied to **source that already passed `JavacTask.analyze()` with zero errors**, so the example is valid. **For a production analyzer**, also record the **kind of labeled statement** and specifically verify that the target of `continue label` is a loop rather than blindly accepting a block or switch label.

In addition, source code may contain nested labels with the same name or inner classes, lambdas, or methods. You must resolve the **nearest active label within the same executable entity**, avoiding resolving across invalid boundaries.

## 10. `switch statement` and `switch expression` Have Different Semantics

Java has both:

```java
switch (day) {
    case 1 -> System.out.println("Monday");
    default -> System.out.println("Other");
}
```

and:

```java
String name = switch (day) {
    case 1 -> "Monday";
    default -> "Other";
};
```

These are two illustrative snippets inside a method where `day` has an appropriate type. The first is a **`SwitchTree`**, and the second is a **`SwitchExpressionTree`**.

Differences:

- `SwitchTree` represents a **statement**; unlabeled `break` rules apply to switch statements. With `case L -> ...`, the rule form does not fall through across rules like colon statement groups.
- `SwitchExpressionTree` must produce a value or complete abruptly per language rules; it uses direct expressions in `->` branches or `yield` in blocks.
- `yield` targets the **nearest valid `switch expression`**, not just any `switch`.
- `break label` and `continue label` resolve to enclosing constructs, yet **cannot arbitrarily jump out across a switch expression boundary**; the compiler enforces the language's control-transfer restrictions.
- In Java 21+, pattern matching for switch is standardized and introduces more complex case labels and guards; analyzers should update AST handling for their target JDK rather than assuming every case is an integer constant.

### Intentional Limitation of `visitCase` in the Example

```java
String branch = tree.getExpressions().isEmpty()
        ? "DEFAULT" : "CASE";
```

This distinguishes **constant case vs. default** for the Java 17 demo input. It is **not a general label analyzer** for all pattern cases in newer JDKs. When extending, consult `CaseTree.getLabels()` and `CaseLabelTree` types in your target JDK, and test `case null, default`, guarded patterns, and multi-label cases.

Do not use `tree.toString()` as an auxiliary parser to find `"default"` or extract conditions: printing the AST back to text is not guaranteed to reflect exact source or semantic properties.

## 11. Why Does `TreePathScanner` Help Preserve Context Accurately?

When overriding `visitBreak(BreakTree tree, ...)`, `getCurrentPath().getLeaf()` is the `BreakTree` node currently being scanned. From `TreePath`, you can inspect the parent:

```java
TreePath current = getCurrentPath();
TreePath parentPath = current.getParentPath();
Tree parent = parentPath == null ? null : parentPath.getLeaf();
```

This is a snippet **inside a subclass of `TreePathScanner`**, requiring imports for `com.sun.source.tree.Tree` and `com.sun.source.util.TreePath`. When calling `TreePathScanner.scan(Tree, p)` from visitors, the path is maintained while descending into children and restored upon returning.

**Yet `TreePath` alone is still not enough to determine every statement's target:**

- A `break outer` may walk past multiple parents (`IfTree`, `BlockTree`, `SwitchTree`) before reaching the matching `LabeledStatementTree`.
- A `return` in a lambda must stop at the lambda before reaching the enclosing method.
- Analysis across `catch`, `finally`, and conditional branches needs to store logical state, not merely `Tree.Kind`.
- When rescanning a subtree in another scope or another analysis pass, the tool's context must be **initialized for that entry point**; never reuse leftover stack state from a prior pass.

The advantage of combining `TreePathScanner` + a frame stack is that one part captures **formal syntactic structure**, while the other tracks **the domain question the analyzer aims to answer**.

### Starting the Scan

In the complete program:

```java
for (CompilationUnitTree unit : units) {
    scanner.scan(unit, null);
}
```

`scan` initializes the path from the root. By the `TreePathScanner` contract, `getCurrentPath()` only holds a meaningful path when called inside a visitor callback during an active scan. Do not call `getCurrentPath()` after the entire scan finishes expecting it to point to the last `break` node.

## 12. Method, Lambda, Class, and Initializer Boundaries

An analyzer with only a loop/if stack can fail on:

```java
void outer() {
    Runnable action = () -> {
        while (true) {
            return; // Exits only this lambda invocation.
        }
    };
    action.run();
    // outer() can still continue afterward.
}
```

This is an illustrative Java snippet. `return` inside a block-bodied lambda exits only that lambda execution; it is not a "non-local return" from `outer()`.

Similarly, a method inside a **local class or anonymous class** is a separate executable entity. Do not let a `break`, `continue`, or `yield` resolve its target against loop frames from the method enclosing that class declaration.

**Production strategy:**

1. Upon entering `MethodTree`, create a new control scope with its own identifier, saving/restoring outer lexical context if reporting lexical containment.
2. Upon entering `LambdaExpressionTree`, create a return boundary and scope for loops/switches inside the lambda; never resolve jumps across a lambda.
3. Upon entering `ClassTree`, distinguish the **lexical structure containing the declaration** from the **execution paths of that class's methods/initializers**. You can reset the execution control stack while keeping enclosing class metadata separately.
4. For static/instance initializers, push an appropriate execution context frame rather than attributing statements to the nearest enclosing method.
5. After every scope, use `finally` to restore scanner state.

**Limitation of the demo program:** it prints accurate results for the analyzed sample source; it **does not implement complete state isolation** for local/anonymous classes, initializers, pattern switches, or every newer statement form. Therefore, do not present it as a complete static analyzer for all Java 21+ syntax.

## 13. `try`, `catch`, `finally`, and Abrupt Flow

In Java source:

```java
static int find(boolean fail) {
    try {
        if (fail) return 1;
        throw new IllegalStateException("problem");
    } catch (IllegalStateException ex) {
        return 2;
    } finally {
        System.out.println("cleanup");
    }
}
```

This is a valid Java method, though **not part of `Sample` in the main demo**. Accurate analysis must distinguish:

- `try` is the guarded region.
- `catch` handles matching exceptions only.
- `finally` normally runs when leaving `try`/`catch` along both normal and many abrupt completion paths, except in halting/abnormal situations where the runtime has no chance to execute it.
- `return 1` or `return 2` belongs to `find`, yet before the return completes, `finally` may execute.
- If `finally` itself throws an exception or completes abruptly, it can override the original completion reason.

**Example:** printing `RETURN -> METHOD:find` upon seeing a `ReturnTree` in the AST is accurate for the statement's **syntactic target**. It would be wrong, however, to conclude "whenever `return` is reached, the method returns immediately and skips `finally`."

### `try-with-resources`

`try (resource) { ... }` also involves resource-closing logic, including suppressed exceptions. For a CFG, the analyzer must model the corresponding close and exception edges; a raw AST alone does not expand those implicit execution paths.

Extending the visitor:

```java
@Override
public Void visitCatch(CatchTree tree, Void p) {
    return inside("CATCH", "",
            () -> super.visitCatch(tree, p));
}
```

This snippet lives **inside `ContextScanner`** using the `inside` helper; it does not yet classify exception types. To attach a separate `FINALLY` frame, override `visitTry` and scan `getResources()`, `getBlock()`, `getCatches()`, and `getFinallyBlock()` under their respective frames **once per child**, without calling `super.visitTry` and scanning `finally` a second time.

Also, **method calls** inside `try` can throw exceptions even when the AST has no explicit `ThrowTree`, so a CFG needs method/exception semantics as well.

## 14. Conditional Expressions Are Also Control Flow

Do not look solely at `if` and `switch` statements. Java has expressions that alter whether subexpressions get evaluated:

- `a && b`: when `a` is false, `b` is not evaluated.
- `a || b`: when `a` is true, `b` is not evaluated.
- `condition ? thenExpr : elseExpr`: selects one of two expressions.
- `switch` expression: one of the branches produces the value.
- Lambda: its body may **not execute** when the lambda expression is created.
- Method call that throws: execution can complete abruptly.

Example:

```java
if (value != null && value.length() > 3) {
    use(value);
}
```

This is a snippet; `value` and `use` must be declared in a concrete program. The AST contains a `BinaryTree` (`AND`) with both operands, yet **that does not mean `value.length()` always runs**. Building a CFG requires short-circuit edges and propagating `value != null` into the right-hand operand to reason about dereference safety.

For the ternary operator:

```java
int result = ok ? left() : right();
```

Both `left()` and `right()` are in the AST, but only the chosen branch is evaluated at runtime. A context-preserving visitor should override `visitConditionalExpression` and scan `getCondition()`, `getTrueExpression()`, and `getFalseExpression()` separately under appropriate frames.

**Once again:** AST traversal **is not** simulation of all runtime paths. Nullness, definite assignment, resource lifecycles, and reachability require **path conditions and data flow** or a proper CFG.

## 15. Do Not Confuse an AST Walker with a CFG / Data-Flow Engine

A tool can visit every node accurately and still not know which statements will execute for a given input.

```java
int f(int x) {
    if (x > 0) {
        return x;
    }
    return -x;
}
```

This is an illustrative method, not a standalone program. `TreePathScanner` sees **two `ReturnTree` nodes**. That does not mean a single call `f(1)` executes both returns. A CFG represents the conditional branch and the two distinct completion paths.

| Need | Is AST + Context Stack Enough? | When Is More Needed? |
| --- | --- | --- |
| Listing which method/loop/case contains `break`, `continue`, `yield` | Usually yes, if syntax and scopes are handled thoroughly | For complex targets, semantic checks are also needed |
| Classifying whether a statement is in `if` then vs. else | Yes | If feasibility conditions are needed, path condition analysis is required |
| Determining whether `return` belongs to a lambda or method | Yes, with proper scope frames | General analysis needs full class/initializer boundaries |
| Counting `for`/`while`/`switch` syntax constructs | Yes | Does not count runtime execution iterations |
| Proving a statement is unreachable | **Not from AST scan alone** | Check feasible paths / abrupt completion or CFG |
| Checking if variable `x` is definitely assigned before use | No | Definite-assignment / data-flow analysis |
| Finding exception paths to `catch`/`finally` | Incomplete | Exception-flow graph, method effects |
| Finding resource leaks across all paths | No | CFG + resource state analysis |
| Detecting untrusted data reaching an SQL sink | No | Interprocedural taint / data-flow analysis |

A serious analyzer design typically consists of:

1. Parse source and obtain the AST.
2. Validate syntax/semantics with the compiler using the appropriate `--release`/toolchain.
3. Attach parent scopes, symbols, and source positions.
4. Construct a representation of **basic blocks** and **edges** for `if`/`else`/loop/`break`/`continue`/`return`/`throw`/`yield`.
5. Handle exceptional edges, `finally`, and short-circuiting.
6. Run data-flow analysis to a fixpoint over loops, tracking required conditions/facts.
7. Report results with locations and reasons, never confusing "present in the AST" with "will execute."

**Steps 4–6 go beyond the AST scanner example in this lesson.** Accurately stating your tool's boundaries is just as important as printing the right context for the cases it does support.

## 16. Attaching Findings to Source Positions

For a linter or IDE plugin, printing `METHOD > IF_THEN > CASE` is not enough; users need the **file and line/column**.

The Java Compiler API provides `Trees` and `SourcePositions` to look up offsets in source. Usage pattern inside a visitor with `CompilationUnitTree unit` and `Tree tree`:

```java
Trees trees = Trees.instance(task);
SourcePositions positions = trees.getSourcePositions();

long offset = positions.getStartPosition(unit, tree);
if (offset >= 0 && unit.getLineMap() != null) {
    long line = unit.getLineMap().getLineNumber(offset);
    long column = unit.getLineMap().getColumnNumber(offset);
    System.out.println(line + ":" + column);
}
```

This is an **illustrative integration snippet**, requiring imports for `com.sun.source.util.Trees`, `com.sun.source.util.SourcePositions`, and having `task`/`unit`/`tree` in scope. `getStartPosition(...)` may return a negative value when a position is undefined, so check before converting to line/column. With multiple source files, always use **the compilation unit containing that node**, never another file's `LineMap`.

If you need declarations or symbols rather than syntax alone, `Trees.getElement(TreePath)` can supply semantic information after the compiler has analyzed appropriately; some nodes have no corresponding element. Do not guess label targets from `tree.toString()` when proper APIs and context are available.

## 17. Testing the Scanner by Structure, Not Only Line Numbers

A solid test suite should include both nested contexts and contexts that **must not be inherited**:

| Test Case | Expected Result |
| --- | --- |
| `for` containing `if`, `switch statement`, and `break outer` | Target is `LABEL:outer`, not `SWITCH_STMT` |
| `continue outer` in `else` | Target is `LABEL:outer` and context includes `IF_ELSE` |
| `return switch(...)` | `ReturnTree` binds to `METHOD`; `YieldTree` binds to `SWITCH_EXPR` |
| Lambda inside a method | `return` in lambda binds to `LAMBDA`, not the outer `METHOD` |
| Multiple nested loops | Unlabeled `continue;` and `break;` target the nearest eligible loop/statement |
| Labeled block | `break label` is valid; `continue label` is invalid if not a loop |
| `else if` | AST shows inner `IfTree` inside the `else` branch of the outer `IfTree` |
| `if` without `else` | Never dereference `getElseStatement() == null` |
| Nested `switch expression` with `yield` | `yield` targets the nearest valid switch expression |
| Method in local/anonymous class | Never mixes up loops/labels from the outer method |
| `try`/`catch`/`finally` | Accounts for cleanup and abrupt completion; does not assume `return` finishes immediately |
| `&&` and `||` | Does not assume both operands always evaluate |
| Input with syntax/semantic errors | Reports diagnostics instead of assuming the returned AST is valid |
| Class using newer JDK features | Uses matching `--release`, without applying old JDK rules to newer syntax |

### Preserving the Stack Across Every Exit Path

A common bug when prototyping an analyzer:

```java
frames.push(new Frame("LOOP", ""));
scan(tree.getStatement(), p);
frames.pop();
```

If `scan(...)` throws an exception, `pop()` is skipped, causing the `LOOP` frame to "leak" onto subsequent nodes if an outer layer catches the exception and continues. Use `try/finally`, as in the helper in the complete program, to preserve stack invariants.

Keep in mind that **the mutable stack in the demo must not be shared concurrently** across multiple scans on multiple threads. To analyze multiple compilation units in parallel, use a **separate scanner/context per task**, or synchronize/pass state safely.

## 18. Common Pitfalls in Nested Analysis

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Scanning raw text instead of parsing | Breaks on braces, `else`, `case`, lambdas, comments | Use the Java Compiler Tree API |
| Having only a boolean `insideLoop = true` | Loses depth and loop identity | Use a per-scope frame stack |
| Pushing a frame and forgetting to pop | Context leaks to siblings / other nodes | Use `try/finally` |
| Calling `scan` on children manually and also `super.visitIf` | Analyzes nodes twice | Choose **one** traversal mechanism per child |
| Assuming every `break` inside a switch exits the switch | `break label` can exit an outer construct | Resolve labels by scope |
| Allowing `continue label` to target a labeled block | Violates Java rules | Verify the label attaches to an iteration statement |
| Treating `return` in a lambda as a method return | Wrong executable entity | Enforce a `LAMBDA` boundary |
| Treating `yield` as `return` | Confuses switch expression exit with method exit | Distinguish `YieldTree` and `ReturnTree` |
| Merging `SwitchTree` and `SwitchExpressionTree` | Wrong `break`/`yield` rules | Use exact node types |
| Treating visitor order as runtime order | `RETURN` can print before `YIELD` | Treat as DFS AST traversal only |
| Ignoring `finally` | Wrong return/exception paths | Model exception flow if needed |
| Ignoring `&&`, `||`, `?:` | Wrong feasibility/side-effect conclusions | Model short-circuiting |
| Using `tree.toString()` as source location | Wrong file/line, formatting-dependent | Use `SourcePositions` + `LineMap` |
| Ignoring diagnostics | Analyzes broken or untyped code | Use `JavacTask.analyze()` / `DiagnosticCollector` |
| Treating the demo scanner as a complete CFG | Wrong reachability and data-flow conclusions | Build a proper CFG and flow analysis separately |
| Relying on unstable compiler internals | Hard to upgrade JDKs | Prefer public `com.sun.source.*` APIs |

## 19. Exercises and Answers

**Exercise 1.** In the main example, `break outer` is inside a `switch statement`. Why wasn't its target reported as `SWITCH_STMT`?

**Answer:** `break` is **labeled**. Its target is the `LabeledStatementTree` named `outer`, not the nearest breakable statement. `SWITCH_STMT` remains in the **context path**, but it is not the jump target.

**Exercise 2.** Change `break outer` to `break;` at the same spot in the source. How should the target change?

**Answer:** An unlabeled `break;` exits the nearest `switch statement`, since it sits inside `switch (i)`. The scanner should report `SWITCH_STMT` (assuming valid source and no other changes).

**Exercise 3.** Why are the two `yield` statements in `return switch (...)` not two `return` statements of the method?

**Answer:** `yield` produces the value for the `switch expression`. The enclosing `return` outside the switch expression returns the value for the method. Only one matching branch executes at runtime; the AST scanner visits both `yield` declarations in the source.

**Exercise 4.** Why can `IF_ELSE > IF_THEN` be a valid context?

**Answer:** In an `else if` chain, an inner `IfTree` sits inside the `else` branch of the outer `IfTree`; the `then` branch of the inner `if` has the nested context `IF_ELSE > IF_THEN`.

**Exercise 5.** If `scan(tree.getThenStatement(), p)` finishes and the scanner moves on to `else`, yet `IF_THEN` remains on the stack, what goes wrong?

**Answer:** The `else` branch would be reported as nested inside `then`, corrupting path conditions. Frames must be popped after scanning each branch, ideally via `try/finally`.

**Exercise 6.** For `return n -> { return n + 1; };` inside a method, how many return targets exist?

**Answer:** Two distinct executable entities: the outer `return` exits the method, whereas the `return` inside the lambda exits only that lambda invocation.

**Exercise 7.** If the program prints `RETURN` before `YIELD`, can we conclude that runtime executes `return` before `yield`?

**Answer:** No. The visitor sees the outer `ReturnTree` node before descending into its child `SwitchExpressionTree` during AST traversal. Runtime evaluation order is a different matter.

**Exercise 8.** To prove a variable is non-null on every path reaching a method call, is `TreePathScanner` alone enough?

**Answer:** No. You must handle branching conditions, short-circuiting, loops, exceptions, and data-flow/path conditions; AST nesting information is only an input.

**Exercise 9.** Should `continue label;` be used with the label of a plain block?

**Answer:** No. Java allows `continue label` only to target a valid iteration statement; `break label` is what can exit a labeled statement such as a block.

**Exercise 10.** When building a linter that reports the exact line containing a `break`, what should you use?

**Answer:** Use `getCurrentPath()` to locate the node, `Trees.getSourcePositions()` to retrieve the offset, and `CompilationUnitTree.getLineMap()` to convert to line/column; check for undefined position values.

## 20. Checklist When Writing an Analysis Tool

Before concluding that a control-context analysis is accurate, verify:

1. Is the source parsed with a parser matching the supported Java version?
2. Is **AST nesting** separated from **runtime control flow**?
3. Are `TreePath` and a dedicated context stack maintained, with push/pop in `finally`?
4. For `if`, are condition/`then`/`else` separated without scanning children twice?
5. For `for`/`while`/`do`/enhanced `for`, are loop scopes and execution phases preserved where needed?
6. For labeled `break`/`continue`, are labels resolved within **valid scopes** and loop vs. block targets distinguished?
7. For `switch statement` vs. `switch expression`, are `break` and `yield` distinguished?
8. For lambdas/methods/classes/initializers, are invalid non-local jump targets prevented?
9. For `return`/`throw`, is `finally` accounted for when claiming runtime order or completion?
10. For `&&`/`||`/`?:`, is short-circuiting modeled when data-flow is required?
11. Are compiler diagnostics checked and source positions validated?
12. Do tests include nested branches and cases where context must **not** be inherited?
13. Is it clearly documented that the current algorithm performs **AST analysis**, not full CFG/data-flow analysis?

**Key takeaway:** analyzing nested Java syntax requires **both the AST path and a control-context stack**. `TreePathScanner` lets you traverse source structure cleanly; a frame stack identifies which branch, loop, label, lambda, and `switch` a statement belongs to. `break`, `continue`, `return`, and `yield` have **different semantic targets**. To reason about actual execution paths, feasibility, or data correctness, you must build **CFG/exception-flow/data-flow** analyses rather than inferring from visitor order.

### Official Still-Applicable References

- [Java SE 21 — TreePathScanner](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/com/sun/source/util/TreePathScanner.html)
- [Java SE 21 — TreePath](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/com/sun/source/util/TreePath.html)
- [Java SE 21 — Java Compiler Tree interfaces](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/com/sun/source/tree/package-summary.html)
- [Java SE 21 — JavacTask](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html)
- [Java SE 21 — Trees, SourcePositions](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.compiler/com/sun/source/util/Trees.html)
- [Java Language Specification, Chapter 14 — Control statements and abrupt completion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html)
- [JEP 361 — Switch Expressions, final in JDK 14](https://openjdk.org/jeps/361)
