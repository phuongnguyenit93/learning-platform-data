# Distinguishing `RULE` and `STATEMENT` Forms of `CaseTree` in the Java Syntax Tree

> **Java 14 — Java Syntax Tree.** `CaseTree` belongs to the Compiler Tree API (`com.sun.source.tree`, module `jdk.compiler`). When analyzing a `case`/`default` branch, `getCaseKind()` returns **`CaseTree.CaseKind.RULE`** if the source code uses an arrow `->`, or **`CaseTree.CaseKind.STATEMENT`** if it uses a colon `:`. This distinction determines how AST data is accessed: `RULE` reads `getBody()`; `STATEMENT` reads `getStatements()`. Switch expressions and arrow rules were standardized in **Java 14, JEP 361**. This lesson presents **only knowledge still applicable on current JDKs**, avoiding preview or legacy APIs as substitutes for newer stabilized APIs. The main programs use Java 17; official pattern switch examples use Java 21+.

## 1. Learning Outcomes

You will learn how to:

1. Identify `RULE` (`case X -> ...`) and `STATEMENT` (`case X: ...`) cases both syntactically and in the AST.
2. Distinguish `CaseTree.getCaseKind()` from `Tree.getKind()`.
3. Use `getBody()` and `getStatements()` properly without causing a `NullPointerException`.
4. Understand that `getBody()` can contain an expression, block, throw statement, or expression statement, not always a `BlockTree`.
5. Distinguish **two independent dimensions**: the enclosing switch kind (statement vs. expression) and the branch's `CaseKind` (`RULE` vs. `STATEMENT`).
6. Understand fall-through in colon-style switches, no fall-through in arrow rules, `break`, and `yield`.
7. Traverse real ASTs via `JavacTask.parse()` and `TreePathScanner.visitCase()`.
8. Read cases with empty statement lists, multiple labels, `default`, and case guards.
9. Avoid deprecated `getExpression()`; choose `getExpressions()` or `getLabels()` according to the target JDK.
10. Apply these concepts to static analysis and refactoring with boundary tests and source-version correctness.

## 2. Java 14 Context: Language and Compiler Tree API

Java has long had colon-style `case X:` switch statements. Java 12 and 13 previewed switch expressions and arrow rules, and in **Java 14** JEP 361 finalized switch expressions, arrow switch rules, and `yield`. `CaseTree` existed before Java 14 and was updated to model both case forms; you should not say the entire interface was "first introduced in Java 14."

APIs still valid on modern JDKs:

| Type | Role |
| --- | --- |
| `CaseTree` | AST node for a `case`/`default` in a switch statement or expression. |
| `CaseTree.CaseKind` | Enum with two values: `RULE` and `STATEMENT`. |
| `Tree.Kind` | Broader enum describing AST node kinds such as `CASE`, `SWITCH`, `SWITCH_EXPRESSION`, `BLOCK`. |
| `SwitchTree` | AST node for a switch statement. |
| `SwitchExpressionTree` | AST node for a switch expression. |
| `BlockTree` | Node for a `{ ... }` block, with its own `getStatements()` method. |
| `StatementTree` | Parent type of statement nodes. |
| `JavacTask` | Compiler tool interface for parsing and analyzing Java source. |
| `TreePathScanner` | AST visitor/traversal class where `visitCase` can be overridden. |
| `ToolProvider` | Obtains the system Java compiler from the JDK. |

**`RULE`** and **`STATEMENT`** are the names of the two syntactic forms of a case, **not** the names of the two switch kinds. A switch statement itself permits both `RULE` and `STATEMENT`, and so does a switch expression.

## 3. Distinguishing by Looking at Source Code

`RULE` (arrow):

~~~java
int value = switch (number) {
    case 0 -> 10;
    case 1 -> {
        yield 20;
    }
    default -> 30;
};
~~~

`STATEMENT` (colon):

~~~java
int value = switch (number) {
    case 0:
        yield 10;
    case 1:
        yield 20;
    default:
        yield 30;
};
~~~

These are **two code snippets** inside a method where `int number` is defined. **Both are switch expressions**: the `->` vs. `:` token determines `CaseKind`, not whether the switch produces a value.

In switch statements, both forms are also valid:

~~~java
switch (number) {
    case 0 -> System.out.println("zero");
    default -> System.out.println("other");
}
~~~

~~~java
switch (number) {
    case 0:
        System.out.println("zero");
        break;
    default:
        System.out.println("other");
}
~~~

**You cannot mix `case 0 ->` and `case 1:` in the same switch block.** Per the Java Language Specification, a switch block uses one of the two forms: *switch rules* or *switch labeled statement groups*.

### Comparison Table

| Property | `RULE` | `STATEMENT` |
| --- | --- | --- |
| Syntax form | `case X -> body` | `case X: statements` |
| Enum value | `CaseTree.CaseKind.RULE` | `CaseTree.CaseKind.STATEMENT` |
| Reading contents | `caseTree.getBody()` | `caseTree.getStatements()` |
| Non-applicable method | `getStatements() == null` | `getBody() == null` |
| Data shape | A single `Tree`: expression/statement/block | `List<? extends StatementTree>` |
| Empty contents | A block inside `RULE` may have an empty list if valid in context | The case's statement list may be empty, e.g., grouped labels |
| Fall-through to next case | No | Possible |
| Valid in switch statement | Yes | Yes |
| Valid in switch expression | Yes | Yes |
| Linter checks | Body kind and descendants | Statement list and flow across labels |

## 4. API Contract: `getCaseKind()`, `getBody()`, `getStatements()`

Methods:

~~~java
CaseTree.CaseKind kind = caseTree.getCaseKind();
Tree body = caseTree.getBody();
List<? extends StatementTree> statements =
        caseTree.getStatements();
~~~

This is a **Java snippet**, assuming `caseTree` is declared beforehand with appropriate imports.

Per the Javadoc:

- `getCaseKind()` returns `RULE` or `STATEMENT`.
- For **`RULE`**, `getBody()` returns the `Tree` after the arrow, while `getStatements() == null`.
- For **`STATEMENT`**, `getStatements()` returns a list (possibly `size() == 0`), while `getBody() == null`.
- `CaseTree.getStatements()` differs from `BlockTree.getStatements()`: a `RULE` can have a block body, yet `CaseTree.getStatements()` **is still `null`**.
- `getExpressions()` returns constant expression labels; for `default`, it returns an empty list.
- `getLabels()` and `getGuard()` are official APIs as of Java 21 for modern case labels and guards.
- `getExpression()` is **deprecated** and should not be used in new tools.

Safe handling snippet:

~~~java
if (caseTree.getCaseKind() == CaseTree.CaseKind.RULE) {
    Tree body = caseTree.getBody();
    // Analyze body based on Tree.Kind.
} else {
    List<? extends StatementTree> statements =
            caseTree.getStatements();
    // statements may be empty.
}
~~~

**Common mistake:**

~~~java
caseTree.getStatements().size(); // RULE -> NullPointerException
caseTree.getBody().getKind();     // STATEMENT -> NullPointerException
~~~

The two lines above are **intentionally erroneous snippets** showing why you must check `CaseKind` before reading.

### `getKind()` Is Not `getCaseKind()`

~~~java
caseTree.getKind();      // Tree.Kind.CASE
caseTree.getCaseKind();  // CaseTree.CaseKind.RULE or STATEMENT
~~~

`Tree.getKind()` states that the node is of type **`CASE`**, not whether it uses `:` or `->`. Do not compare `Tree.Kind.CASE` against `CaseTree.CaseKind.RULE`, as they are two different enums.

## 5. A `RULE` Body Is Not Necessarily a Block

Forms of arrow rules:

~~~java
int result = switch (code) {
    case 0 -> 10;
    case 1 -> {
        int temporary = 19;
        yield temporary + 1;
    }
    default -> throw new IllegalArgumentException();
};
~~~

This is a **code snippet** assuming variable `code` exists.

| Case | `getBody().getKind()` |
| --- | --- |
| `case 0 -> 10;` | `Tree.Kind.INT_LITERAL` |
| `case 1 -> { ... }` | `Tree.Kind.BLOCK` |
| `default -> throw ...;` | `Tree.Kind.THROW` |
| `case 2 -> System.out.println(2);` in a switch statement | `Tree.Kind.EXPRESSION_STATEMENT` |

The contract of `CaseTree.getBody()` returns `Tree`, not always `BlockTree`. Only call `BlockTree.getStatements()` when the body is a `BlockTree`:

~~~java
Tree body = caseTree.getBody();
if (body instanceof BlockTree block) {
    for (StatementTree statement : block.getStatements()) {
        // Analyze statements inside the body block.
    }
}
~~~

This is a snippet placed inside a `RULE` branch, assuming imports are present. Pattern matching for `instanceof` has been standard since Java 16 and runs on Java 17. **Do not** use `caseTree.getStatements()` to read the body block of a `RULE`.

`RULE` **does not fall through** to the next rule. An arrow block can still `throw`, `yield`, or `return` depending on context. In a switch statement, an expression after an arrow must be a *statement expression* such as a method invocation or assignment; `case 1 -> 10;` in a switch statement is invalid syntax, though valid in a switch expression.

## 6. `STATEMENT` and Empty Statement Lists

Colon-style switch statement:

~~~java
switch (number) {
    case 0:
    case 1:
        System.out.println("zero or one");
        break;
    default:
        System.out.println("other");
}
~~~

This is a snippet assuming variable `int number` exists.

| Case | `CaseKind` | `getStatements().size()` |
| --- | --- | ---: |
| `case 0:` | `STATEMENT` | 0 |
| `case 1:` | `STATEMENT` | 2 |
| `default:` | `STATEMENT` | 1 |

`case 0:` has an empty list, not `null`. It intentionally falls through to the shared handling in `case 1:`. If `number == 0`, the statements after `case 1:` run until `break`.

Distinction:

- `RULE`: `getStatements() == null` because the API does not use that field.
- `STATEMENT`: `getStatements()` is a list that **may be empty**.
- A `default:` label is still valid even though `getExpressions()` is empty.

When analyzing fall-through, do not assume every statement group without `break` is a bug: it might end with `return`, `throw`, `yield`, or conditional branching logic. The AST shows structure; control-flow conclusions require deeper analysis.

### `yield` Differs from `break`

In a switch expression, `yield expression;` passes a value from a block or colon statement group out to the switch expression. In a colon switch statement, `break;` typically terminates the switch and prevents falling through into the next branch.

The syntax `break 10;` to return a value was experimented with during early development of switch expressions, but **is not valid Java 14+ standard syntax**. Use `yield 10;`.

## 7. Two Independent Dimensions: Outer Switch and Inner Case

This is the central point of the lesson:

| Outer Switch | `CaseKind` | Example |
| --- | --- | --- |
| `SwitchTree` (switch statement) | `RULE` | `case 1 -> System.out.println("x");` |
| `SwitchTree` (switch statement) | `STATEMENT` | `case 1: System.out.println("x"); break;` |
| `SwitchExpressionTree` (switch expression) | `RULE` | `case 1 -> 10;` |
| `SwitchExpressionTree` (switch expression) | `STATEMENT` | `case 1: yield 10;` |

**All four combinations are valid.** In the AST:

- `SwitchTree.getKind() == Tree.Kind.SWITCH`.
- `SwitchExpressionTree.getKind() == Tree.Kind.SWITCH_EXPRESSION`.
- `CaseTree.getKind() == Tree.Kind.CASE`.
- `CaseTree.getCaseKind()` determines `RULE` or `STATEMENT`.

An analyzer that needs to know the **switch kind** must inspect the ancestor node via `TreePathScanner.getCurrentPath()` or visitor context. Do not infer the outer switch from `CaseKind`.

### Standalone Example 1 — Switch Statement Containing `RULE`, Switch Expression Containing `STATEMENT`

Create **`SwitchFormVsCaseKindDemo.java`**:

~~~java
public class SwitchFormVsCaseKindDemo {
    static String ruleInStatement(int value) {
        StringBuilder answer = new StringBuilder();
        switch (value) {
            case 1 -> answer.append("one");
            default -> answer.append("other");
        }
        return answer.toString();
    }

    static int statementInExpression(int value) {
        return switch (value) {
            case 1:
                yield 100;
            default:
                yield -1;
        };
    }

    public static void main(String[] args) {
        System.out.println("statementWithRule="
                + ruleInStatement(1));
        System.out.println("expressionWithColon="
                + statementInExpression(1));
    }
}
~~~

Run:

~~~bash
javac --release 17 SwitchFormVsCaseKindDemo.java
java SwitchFormVsCaseKindDemo
~~~

**Exact stdout:**

~~~text
statementWithRule=one
expressionWithColon=100
~~~

This is runnable proof that **the switch kind does not dictate `CaseKind`**. A linter that looks only at `SwitchExpressionTree` and assumes `RULE` will misanalyze the second method.

## 8. Standalone Example 2 — Building and Traversing the AST with the JDK Compiler API

This example does not require creating a separate source file to analyze: the entire `Example` source resides in a Java text block. `JavacTask.parse()` builds the AST; `TreePathScanner.visitCase()` traverses the branches.

Create **`CaseKindAstDemo.java`**:

~~~java
import com.sun.source.tree.CaseTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.Tree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
import java.net.URI;
import java.util.List;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;

public class CaseKindAstDemo {
    static JavaFileObject source(String name, String code) {
        return new SimpleJavaFileObject(
                URI.create("string:///" + name + ".java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignored) {
                return code;
            }
        };
    }

    public static void main(String[] args) throws Exception {
        String code = """
            class Example {
                int value(int x) {
                    return switch (x) {
                        case 0 -> 10;
                        case 1 -> { yield 20; }
                        default -> 30;
                    };
                }
                void action(int x) {
                    switch (x) {
                        case 0:
                            System.out.println("zero");
                            break;
                        default:
                            System.out.println("other");
                    }
                }
            }
            """;

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException(
                    "A JDK with jdk.compiler is required");
        }

        JavacTask task = (JavacTask) compiler.getTask(
                null, null, null,
                List.of("-proc:none", "--release", "17"),
                null, List.of(source("Example", code)));

        for (CompilationUnitTree unit : task.parse()) {
            new TreePathScanner<Void, Void>() {
                @Override
                public Void visitCase(CaseTree node, Void ignored) {
                    if (node.getCaseKind()
                            == CaseTree.CaseKind.RULE) {
                        Tree body = node.getBody();
                        System.out.println("RULE body="
                                + body.getKind()
                                + " statements="
                                + node.getStatements());
                    } else {
                        System.out.println("STATEMENT body="
                                + node.getBody()
                                + " statements="
                                + node.getStatements().size());
                    }
                    return super.visitCase(node, ignored);
                }
            }.scan(unit, null);
        }
    }
}
~~~

Compile and run with a full JDK supporting Java 17:

~~~bash
javac --release 17 CaseKindAstDemo.java
java CaseKindAstDemo
~~~

**Exact stdout, verified on OpenJDK 21:**

~~~text
RULE body=INT_LITERAL statements=null
RULE body=BLOCK statements=null
RULE body=INT_LITERAL statements=null
STATEMENT body=null statements=2
STATEMENT body=null statements=1
~~~

Explanation:

1. The first switch expression has three rules: literal `10`, block `{ yield 20; }`, and literal `30`.
2. Those rules have `getBody()` matching each `Tree.Kind`; `getStatements()` is `null` for all of them.
3. The second switch statement has two colon cases, with statement lists of length 2 and 1 respectively, and `getBody()` is `null`.
4. The `println("zero")` and `println("other")` calls inside `Example`'s source **are not executed**, because `parse()` only constructs the AST.
5. `ToolProvider.getSystemJavaCompiler()` can return `null` on a stripped runtime without `jdk.compiler`, so checking for `null` is required.
6. `-proc:none` disables annotation processing; `--release 17` selects a stable source level without requiring `--enable-preview`.

**Parsing does not guarantee semantic correctness.** Code can parse yet have type errors, duplicate labels, pattern dominance errors, or lack exhaustiveness. Tools require diagnostics and `analyze()` when semantic validation is part of the goal.

## 9. Standalone Example 3 — A `STATEMENT` with Zero Statements

Create **`ColonEmptyGroupDemo.java`**:

~~~java
import com.sun.source.tree.CaseTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
import java.net.URI;
import java.util.List;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;

public class ColonEmptyGroupDemo {
    public static void main(String[] args) throws Exception {
        String code = """
            class Example {
                void handle(int n) {
                    switch (n) {
                        case 0:
                        case 1:
                            System.out.println("shared");
                            break;
                        default:
                            System.out.println("other");
                    }
                }
            }
            """;

        JavaFileObject src = new SimpleJavaFileObject(
                URI.create("string:///Example.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignore) {
                return code;
            }
        };

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler required");
        }
        JavacTask task = (JavacTask) compiler.getTask(
                null, null, null,
                List.of("-proc:none", "--release", "17"),
                null, List.of(src));

        for (CompilationUnitTree unit : task.parse()) {
            new TreePathScanner<Void, Void>() {
                @Override
                public Void visitCase(CaseTree node, Void unused) {
                    System.out.println(node.getCaseKind()
                            + " labels=" + node.getExpressions().size()
                            + " statements="
                            + node.getStatements().size());
                    return super.visitCase(node, unused);
                }
            }.scan(unit, null);
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 ColonEmptyGroupDemo.java
java ColonEmptyGroupDemo
~~~

**Exact stdout, verified on OpenJDK 21:**

~~~text
STATEMENT labels=1 statements=0
STATEMENT labels=1 statements=2
STATEMENT labels=0 statements=1
~~~

Meaning:

- `case 0:` is `STATEMENT` and has an **empty** statement list.
- `case 1:` is also `STATEMENT` and holds the two shared statements.
- `default:` is `STATEMENT` with one statement; `getExpressions()` is empty because `default` is not a constant expression label.
- `getStatements().size() == 0` does not mean `RULE`; `RULE` returns **`null`**.
- `getExpressions().size() == 0` does not mean "unlabeled branch"; `default` is a valid label.

## 10. Reading Labels with the Right API as the JDK Evolves

`CaseTree.getExpression()` is **deprecated**; it returns only the first expression and cannot handle multiple labels or pattern cases. For Java 17 code with constant labels, use:

~~~java
List<? extends ExpressionTree> expressions =
        caseTree.getExpressions();
~~~

This snippet requires importing `ExpressionTree` and `List`. `case 1, 2 -> ...` has multiple expression labels, while `default -> ...` yields an empty list.

### JDK 21+ Pattern Matching for Switch

**JEP 441** standardized pattern matching for switch in Java 21. Cases can use type patterns, `case null`, and `when` guards; the current Compiler Tree API provides:

- `caseTree.getLabels()`: list of `CaseLabelTree` objects, including `default` and patterns.
- `caseTree.getGuard()`: the case's guard expression, or `null`.
- `getExpressions()`: suitable for constant-case expressions, **not a general API for all pattern labels**.
- `getCaseKind()`: still the way to distinguish `RULE` and `STATEMENT`, independent of labels and guards.

Do not write `--release 17` code calling Java 21 label/guard APIs and treat them as stable in 17. Use JDK 21+ for official pattern switches rather than relying on old previews.

### Standalone Example 4 — JDK 21 Pattern Labels and Guards

Create **`ModernCaseLabelsDemo.java`**:

~~~java
import com.sun.source.tree.CaseTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePathScanner;
import java.net.URI;
import java.util.List;
import javax.tools.JavaCompiler;
import javax.tools.JavaFileObject;
import javax.tools.SimpleJavaFileObject;
import javax.tools.ToolProvider;

public class ModernCaseLabelsDemo {
    public static void main(String[] args) throws Exception {
        String code = """
            class Example21 {
                static int classify(Object value) {
                    return switch (value) {
                        case null -> 0;
                        case String s when !s.isEmpty() -> 1;
                        default -> -1;
                    };
                }
            }
            """;

        JavaFileObject file = new SimpleJavaFileObject(
                URI.create("string:///Example21.java"),
                JavaFileObject.Kind.SOURCE) {
            @Override
            public CharSequence getCharContent(boolean ignored) {
                return code;
            }
        };

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK required");
        }
        JavacTask task = (JavacTask) compiler.getTask(
                null, null, null,
                List.of("-proc:none", "--release", "21"),
                null, List.of(file));

        for (CompilationUnitTree unit : task.parse()) {
            new TreePathScanner<Void, Void>() {
                @Override
                public Void visitCase(CaseTree node, Void ignored) {
                    System.out.println("kind=" + node.getCaseKind()
                            + " labels=" + node.getLabels().size()
                            + " guard=" + (node.getGuard() != null));
                    return super.visitCase(node, ignored);
                }
            }.scan(unit, null);
        }
    }
}
~~~

Run with JDK 21+:

~~~bash
javac --release 21 ModernCaseLabelsDemo.java
java ModernCaseLabelsDemo
~~~

**Exact stdout, verified on OpenJDK 21:**

~~~text
kind=RULE labels=1 guard=false
kind=RULE labels=1 guard=true
kind=RULE labels=1 guard=false
~~~

All three cases are `RULE` because they use `->`; only `case String s when ...` has a guard. Having a guard does not change `CaseKind`. Do not run `javac --release 21` using a JDK 17 compiler, as JDK 17 does not support release 21.

## 11. Writing a Visitor / Linter

Instead of searching for `"case ..."` with regex, use `visitCase` to analyze structure accurately even with multiline source, comments, nested switches, and pattern labels.

Handling pattern:

~~~java
@Override
public Void visitCase(CaseTree node, Void unused) {
    switch (node.getCaseKind()) {
        case RULE -> {
            Tree body = node.getBody();
            // Inspect body.getKind() and descendant nodes.
        }
        case STATEMENT -> {
            for (StatementTree statement : node.getStatements()) {
                // Inspect statements.
            }
        }
    }
    return super.visitCase(node, unused);
}
~~~

This is a **snippet to place inside a `TreePathScanner` class**, not a standalone program. `super.visitCase` continues traversing descendant nodes; if you manually call `scan(body, ...)` and also call `super.visitCase`, you could **count or inspect nodes twice**.

### Determining the Outer Switch

`TreePathScanner.getCurrentPath()` returns the current path; walk ancestor nodes to locate the nearest `SwitchTree` or `SwitchExpressionTree`. That determines the outer switch **independently of** `CaseKind`. Use `Tree.Kind.SWITCH` and `Tree.Kind.SWITCH_EXPRESSION` directly rather than guessing from colons or arrows.

### Fall-Through Warnings Need Semantic Awareness

To build a "missing break" rule:

1. Check `CaseKind` and exclude fall-through risk between `RULE` branches.
2. For `STATEMENT`, inspect `getStatements()` and consider grouped labels.
3. Check control-flow paths: `break`/`return`/`throw`/`yield`, loops, `if`/`else`, and exception paths.
4. Do not automatically flag `case 0: case 1: ...` with an empty list as a bug.
5. If automatically converting a colon switch to an arrow switch, verify that **semantics stay unchanged**; intentional fall-through could otherwise be lost.
6. When source uses pattern variables (Java 21+), respect JLS scoping, dominance, and fall-through rules.

Example:

~~~java
switch (x) {
    case 0:
    case 1:
        run();
        break;
    default:
        other();
}
~~~

This is a snippet with assumed variables and methods. `case 0:` has no statements, yet **that is intentional label grouping**. A regex rule checking for "case missing break immediately beneath label" produces a false positive here.

## 12. Common Mistakes

| Mistake | Cause | Fix |
| --- | --- | --- |
| Comparing `getKind()` with `RULE` | `getKind()` returns `Tree.Kind.CASE` | Use `getCaseKind()`. |
| Comparing `getCaseKind()` with `Tree.Kind.CASE` | Mixing up two enums | Distinguish node kind from case form. |
| Calling `getStatements().size()` on `RULE` | Returns `null` | Read only for `STATEMENT`. |
| Calling `getBody().getKind()` on `STATEMENT` | Returns `null` | Read only for `RULE`. |
| Always casting `RULE` body to `BlockTree` | Body can be literal, throw, or expression statement | Check `Tree.Kind` or `instanceof`. |
| Assuming `STATEMENT` always has statements | Grouped labels have an empty list | Allow `size == 0`. |
| Treating `RULE` = switch expression | Switch statements also use `RULE` | Inspect ancestor switch separately. |
| Treating `STATEMENT` = switch statement | Switch expressions also use colon + `yield` | Inspect ancestor switch separately. |
| Mixing `:` and `->` in one switch block | Violates JLS | Use one form per switch block. |
| Adding `break` to an arrow case | `RULE` does not fall through | Do not add needlessly. |
| Using `break value;` | Old preview, no longer valid syntax | Use `yield value;`. |
| Using `getExpression()` | Deprecated | Use `getExpressions()` or `getLabels()`. |
| Using `getExpressions()` for all pattern labels | API cannot fully express patterns | On Java 21+, use `getLabels()`. |
| Using `getLabels()` under `--release 17` | API stabilized in Java 21 | Target Java 21+ when needed. |
| Not checking compiler for `null` | Custom runtime missing `jdk.compiler` | Use a full JDK or valid module image. |
| Assuming `parse()` proves code compiles | Parsing differs from semantic analysis | Collect diagnostics and run `analyze()`. |
| Scanning the same descendants twice | Both manually traversing and calling `super.visitCase` | Pick one traversal strategy. |
| Matching cases with regex | Breaks on comments, strings, nesting | Use the AST API. |

## 13. Boundary Testing

| Source Case | `CaseKind` | AST Behavior |
| --- | --- | --- |
| `case 0 -> 10;` | `RULE` | Body `INT_LITERAL`, statements `null`. |
| `case 0 -> { yield 10; }` | `RULE` | Body `BLOCK`; block contains `YieldTree`. |
| `case 0 -> throw new IllegalStateException();` | `RULE` | Body `THROW`. |
| `case 0 -> println();` in switch statement | `RULE` | Body is an expression statement. |
| `case 0: println(); break;` | `STATEMENT` | Body `null`, 2 statements. |
| `case 0: case 1: println(); break;` | `STATEMENT` | List of size 0, then list of size 2. |
| `default: println();` | `STATEMENT` | Empty expression labels, 1 statement. |
| `case 1: yield 10;` in switch expression | `STATEMENT` | List contains `YieldTree`. |
| `case String s when ... -> 1;` Java 21+ | `RULE` | Pattern label + guard, expression body. |

A proper AST test suite must verify **all four combinations** of outer switch statement/expression × `CaseKind` `RULE`/`STATEMENT`, rather than generalizing from one common pattern.

## 14. How to Run the Demos

Each `public class` must be saved in a file of the same name and run from the directory containing that file. The examples use public JDK APIs and require no external dependencies or preview flags.

Java 17:

~~~bash
javac --release 17 SwitchFormVsCaseKindDemo.java
java SwitchFormVsCaseKindDemo

javac --release 17 CaseKindAstDemo.java
java CaseKindAstDemo

javac --release 17 ColonEmptyGroupDemo.java
java ColonEmptyGroupDemo
~~~

Java 21+:

~~~bash
javac --release 21 ModernCaseLabelsDemo.java
java ModernCaseLabelsDemo
~~~

All four demos were actually compiled and run on **OpenJDK 21**. In the parser demos, the `Example` source snippets inside `String` literals are only parsed, **not executed**.

If building the analyzer as a named module, declare dependencies:

~~~java
module org.example.asttool {
    requires java.compiler;
    requires jdk.compiler;
}
~~~

This is an **illustrative module descriptor**, not required when running the classpath demos. `java.compiler` contains `javax.tools`; `jdk.compiler` contains `com.sun.source.tree` and `com.sun.source.util`.

## 15. Exercises with Answers

**1. What is `case 1 -> 10;`?** — `RULE`. The body is an expression; do not use `getStatements()`.

**2. What is `case 1: yield 10;` inside a switch expression?** — `STATEMENT`. A switch expression can use colon style.

**3. What does `getStatements() == null` indicate?** — By contract it is `RULE`; if a non-null empty list is returned, it may be a `STATEMENT` grouped label.

**4. How do you read statements in a `RULE` with `{ int x = 1; yield x; }`?** — Read `getBody()`; if the body is a `BlockTree`, call `block.getStatements()`; `CaseTree.getStatements()` remains `null`.

**5. Does `Tree.Kind.CASE` tell you whether the branch uses `:` or `->`?** — No, you must use `getCaseKind()`.

**6. Is a `case 0:` with an empty list before `case 1:` definitely a bug?** — No; it can be grouped labels with intentional fall-through.

**7. Should `getExpression()` be used in a new analyzer?** — No; it is deprecated. Use `getExpressions()` for constant labels or `getLabels()` on Java 21+.

**8. What `CaseKind` does `case String s when !s.isEmpty() -> 1` return in Java 21?** — `RULE`; `getGuard() != null`.

**9. Why does `CaseKindAstDemo` output not print `zero`?** — The program only parses `Example`'s source; it does not execute its methods.

**10. Can every `case X:` be converted to `case X ->` with find-and-replace?** — No; fall-through and control flow can change, so semantic analysis is required.

## 16. Proper Usage Checklist

- [ ] Source and APIs match standard Java 14+; not relying on old previews?
- [ ] `CaseTree.getCaseKind()` used to determine `RULE`/`STATEMENT`?
- [ ] `Tree.getKind()` used only for node kinds (`CASE`, `SWITCH`, `BLOCK`, ...)?
- [ ] `RULE` reads `getBody()`, without accessing `getStatements()` as a list?
- [ ] `STATEMENT` reads `getStatements()`, without calling `getBody().getKind()`?
- [ ] Empty `STATEMENT` lists handled properly?
- [ ] `RULE` body checked via `Tree.Kind` before casting?
- [ ] Outer `SwitchTree`/`SwitchExpressionTree` distinguished independently?
- [ ] Two case forms not mixed in one switch block?
- [ ] Understand `break`, `yield`, and fall-through?
- [ ] Deprecated `getExpression()` API replaced?
- [ ] For Java 21+ pattern switches, using `getLabels()`/`getGuard()`?
- [ ] Compiler and `--release` compatible with source level?
- [ ] Checking that `ToolProvider.getSystemJavaCompiler()` is non-null?
- [ ] When semantic correctness is needed, collecting diagnostics and calling `analyze()`?
- [ ] Visitor not traversing descendants twice?
- [ ] Tests covering arrow literal/block/throw, empty colon, default, and pattern guards?

## 17. Official Still-Applicable References

1. [Oracle JDK 25 — `CaseTree`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): `getCaseKind`, `getBody`, `getStatements`, `getExpressions`, `getLabels`, `getGuard`.
2. [Oracle JDK 25 — `CaseTree.CaseKind`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.CaseKind.html): the two forms `RULE` and `STATEMENT`.
3. [Oracle JDK 14 — `CaseTree`](https://docs.oracle.com/en/java/javase/14/docs/api/jdk.compiler/com/sun/source/tree/CaseTree.html): comparing the API in the Java 14 module context.
4. [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): finalizing switch expressions, arrow rules, and `yield` in Java 14.
5. [JLS SE 25 — `14.11 Switch Statements`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11): switch rules, statement groups, and fall-through.
6. [JLS SE 25 — `15.28 Switch Expressions`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28): expression switches and `yield`.
7. [Oracle JDK 25 — `TreePathScanner`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/TreePathScanner.html): visitor and AST traversal.
8. [Oracle JDK 25 — `JavacTask`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.compiler/com/sun/source/util/JavacTask.html): `parse`/`analyze`.
9. [Oracle JDK 25 — `ToolProvider`](https://docs.oracle.com/en/java/javase/25/docs/api/java.compiler/javax/tools/ToolProvider.html): compiler provider, which can be `null` when runtime lacks `jdk.compiler`.
10. [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): pattern switches and `when` guards standard since Java 21.

**Conclusion:** For `CaseTree`, **`RULE` = `->` → read `getBody()`**; **`STATEMENT` = `:` → read `getStatements()`**. Either a switch statement or a switch expression can contain either form depending on how the block is written. Do not confuse `Tree.Kind` with `CaseKind`, do not dereference methods that return `null` for the wrong case form, and use modern label APIs matching your JDK when analyzing pattern switches.
