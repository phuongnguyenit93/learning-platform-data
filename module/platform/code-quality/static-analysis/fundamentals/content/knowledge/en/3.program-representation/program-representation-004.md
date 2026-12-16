# Expression, Statement, Declaration Nodes, and Parent–Child Relationships

In the **Program Representation** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module, we need to understand how a static analyzer converts Java code into structured units to apply rules. The broader goal of the module is to master static analysis of source code and bytecode, control flow, data flow, abstract interpretation, and bug/security risk detection—and then evaluate warnings, spot *false positives*, and bring Java analysis tools into IDEs, builds, and CI.

This lesson focuses on **expression nodes**, **statement nodes**, **declaration nodes**, and **parent–child relationships** in an *Abstract Syntax Tree* (**AST**). They form the foundational layer for writing and reading rules based on program structure.

## 1. Why does static analysis need program representations?

A machine can read source code as a string of characters, split it into tokens, or parse it into a tree. However, to answer "which `if` is this call inside?", "is this expression a return value or a standalone statement?", or "where is this variable declared?", we need a structured representation.

Example:

```java
class MessageService {
    void send(boolean enabled) {
        if (enabled) {
            log("ready");
        }
    }

    void log(String message) {
        System.out.println(message);
    }
}
```

In plain text, `log("ready")` is a slice of characters. In an AST, it is a **method invocation node**, placed under an **expression statement node**, which sits inside an **`if` block**, inside the **body of method `send`**, inside the **class declaration `MessageService`**. Those relationships enable contextual warnings, such as "calls to `log(...)` inside a specific kind of method" or "`if` statement missing curly braces."

| Representation | Primary content | What does it retain? | Commonly used for |
|---|---|---|---|
| **Text** | Lines/characters | Whitespace, newlines, comments | Formatting checks, string search |
| **Tokens** | Keywords, identifiers, operators, literals | Lexical units | Token/style rules, preprocessing |
| **CST** (*Concrete Syntax Tree*) | Grammar structure close to original code | Typically preserves separators and many syntactic details | Parsers, formatters, source reconstruction |
| **AST** | Language-meaningful structure | Declarations, statements, expressions, and nesting relationships | Pattern detection, structural rules, foundation for semantic analysis |

An AST is called "abstract" because it typically omits details unnecessary for rules, such as certain grouping parentheses or comments. **How parentheses, comments, node names, and source positions are kept varies by parser**; there is no single universal Java AST across all tools.

## 2. Three core node categories

### 2.1. Declaration nodes

Declaration nodes describe where a program entity is **introduced/defined**: class, interface, record, method, constructor, field, local variable, parameter, etc.

```java
class Invoice {                       // class declaration
    private int total;                // field declaration

    int addTax(int tax) {             // method and parameter declaration
        int result = total + tax;     // local variable declaration
        return result;
    }
}
```

Common declaration node examples: `ClassDeclaration`, `MethodDeclaration`, `FieldDeclaration`, `VariableDeclaration`, `Parameter`. Some APIs share a single node kind across multiple positions; for example, **`VariableTree`** in the `javac` syntax tree API can appear for fields, local variables, and parameters. Therefore, inspect both **node kind and parent position** to understand its role.

In `int result = total + tax;`, the whole construct is a variable declaration containing an **initializer expression** `total + tax`. The name `total` *used* on the right-hand side is not a new declaration; it is a name-reference node that must be resolved to the appropriate declaration during semantic analysis.

### 2.2. Statement nodes

Statements represent an execution step or control-flow construct inside a method, constructor, or initializer body. Example:

```java
if (amount > 0) {                    // if statement
    sum += amount;                   // expression statement
} else {
    return;                          // return statement
}
```

Common forms: `if`, `for`, `while`, `switch`, `try`, `throw`, `return`, `break`, `continue`, **block** `{ ... }`, and **expression statement** (an expression used as a statement). Some nodes like `switch` or lambdas are structured differently depending on Java version, syntax used, and parser.

A **block** (`Block`) is a statement node containing a list of child statements in source order. For instance, the body of an `if` may be a `Block` or a single statement. This matters for rules requiring `{}`.

### 2.3. Expression nodes

Expressions produce or compute a value, including literals, variable names, arithmetic/logical operations, method invocations, field accesses, object creations, ternary operators, lambdas, etc.

```java
int count = items.size() + 1;
//          ^^^^^^^^^^^^^^^^^  addition expression
//          ^^^^^^^^^^^^       method invocation expression

boolean valid = count > 0 && enabled;
//              ^^^^^^^^^^^^^^^^^^^^  logical AND expression
```

An expression can sit inside another expression: `items.size()` is the left operand of `+`; `count > 0` is the left operand of `&&`. Those connections are **parent–child edges** in the AST.

**Expressions are not statements by default.** For example:

```java
repository.save(entity);            // call under ExpressionStatement
return repository.save(entity);     // call under ReturnStatement
var saved = repository.save(entity); // call under variable declaration
```

All three contain a *method invocation* node, yet their direct parents and usage contexts differ. Conversely, not every Java expression can stand alone as a statement: Java permits only specific *statement expressions* (such as assignments, increments/decrements, method calls, object creations), disallowing a standalone statement like `a + b;`.

### 2.4. Not every node belongs strictly to one of the three categories

An AST also contains root `CompilationUnit` (file), `Package`, `Import`, `Type`, `Modifier`, annotations, labels, patterns, or grammar-dependent nodes. Libraries may categorize nodes differently: for instance, a local variable declaration may be represented as a statement wrapping a variable declaration, or the variable declaration itself may appear in statement position. **The three-group classification is a learning model, not the full class hierarchy of every AST API.**

## 3. Reading an AST: from large declarations to small expressions

Look at the program:

```java
class OrderService {
    private int processed = 0;

    void process(String orderId) {
        if (orderId != null && !orderId.isBlank()) {
            processed++;
            audit(orderId);
        }
    }

    void audit(String id) { /* example */ }
}
```

A **simplified illustrative AST representation**:

```text
CompilationUnit
└── ClassDeclaration: OrderService
    ├── FieldDeclaration: processed
    │   └── Initializer: IntegerLiteral(0)
    ├── MethodDeclaration: process
    │   ├── Parameter: orderId (String)
    │   └── Block
    │       └── IfStatement
    │           ├── Condition: BinaryExpression (&&)
    │           │   ├── BinaryExpression (!=)
    │           │   │   ├── Name(orderId)
    │           │   │   └── NullLiteral
    │           │   └── UnaryExpression (!)
    │           │       └── MethodInvocation: orderId.isBlank()
    │           └── Then: Block
    │               ├── ExpressionStatement
    │               │   └── PostfixExpression: processed++
    │               └── ExpressionStatement
    │                   └── MethodInvocation: audit(orderId)
    └── MethodDeclaration: audit
        ├── Parameter: id (String)
        └── Block
```

Declarations, expressions, and child order may use different node names in `javac`, JavaParser, or other parsers. The diagram omits modifiers, return types, method names as separate nodes, and details of `MethodInvocation` for readability; it is **not an exact AST dump of any specific library**.

From the tree above, at the syntactic level we can conclude:

- `IfStatement` is a child of `Block` inside `process`.
- `BinaryExpression (&&)` is a child in the condition branch of `IfStatement`.
- `MethodInvocation: audit(orderId)` sits inside an `ExpressionStatement`; that statement sits inside the `then` block.
- Both `orderId.isBlank()` and `audit(orderId)` are invocation expressions, but their parent positions, roles in the AST, and possible execution timings differ.

From the tree alone, you cannot conclude `orderId.isBlank()` is always called: Java uses **short-circuiting** for `&&`, so the right-hand side is evaluated only when the left-hand side is `true`. Modeling that requires understanding operator semantics and control-flow relationships.

## 4. Parent–child relationships and paths from the root

In a rooted-tree AST, a **parent node** holds one or more **child nodes** via roles such as `condition`, `then`, `else`, `body`, `initializer`, `leftOperand`, `rightOperand`, or `arguments`. Each child normally has one direct parent in the tree; nodes sharing a parent are *siblings*.

For example, with `return price * quantity + fee;`:

```text
ReturnStatement
└── BinaryExpression (+)
    ├── BinaryExpression (*)
    │   ├── Name(price)
    │   └── Name(quantity)
    └── Name(fee)
```

- The direct parent of `Name(price)` is `BinaryExpression (*)`; `ReturnStatement` is an **ancestor**, not the direct parent.
- Children `Name(price)` and `Name(quantity)` are siblings in the multiplication.
- The path from `Name(price)` up to the root via `(*) → (+) → return` tells a rule that this name is used inside a return expression, though it does not by itself prove the expression is type-valid.

In an ordered AST, child position also carries meaning: swapping the operands of `a - b` to `b - a` changes the result; reordering statements in a block can alter behavior. When comparing subtrees, check **node kind, child role, and child order** if the rule depends on them.

### 4.1. Identifying where the same expression sits

| Java code | Call expression | Common direct parent | What a rule can infer |
|---|---|---|---|
| `send();` | `send()` | `ExpressionStatement` | Call written as a standalone statement |
| `return send();` | `send()` | `ReturnStatement` | Call's return value is returned |
| `var x = send();` | `send()` | variable declaration/initializer | Value initializes a variable |
| `if (send()) { ... }` | `send()` | `IfStatement`/`ParenthesizedExpression` depending on parser | Value used as a condition |
| `print(send());` | `send()` | outer call `print(...)` | Value passed as an argument to another call |

Do not write rules relying on a single hardcoded parent type if the AST API inserts intermediate nodes (such as parentheses, casts, or declarations). When broad context is needed, walk up the **ancestor chain** while checking relevant branches.

### 4.2. Blocks and single statements are two distinct structures

```java
if (ready) submit();

if (ready) {
    submit();
}
```

Both are syntactically valid Java, yet in the first example the `then` child is typically an `ExpressionStatement`, whereas in the second the `then` child is a `Block` containing an `ExpressionStatement`. A rule requiring "`if` statements must have `{}`" should inspect the **node kind of the `then` child**, not count newlines. When checking `else` branches, consider `else if (...)`: some style policies allow `else` to contain an `IfStatement` directly.

## 5. Walking the AST: traversing down to children and tracing up to parents

Two common operations when building rules:

1. **Traversing down** from the root to locate target nodes: `Class` → `Method` → `Block` → `If` → `MethodInvocation`. Typically uses a *visitor* or *tree scanner* for depth-first traversal.
2. **Walking up** from a matched node to its parent or ancestors: checking which `return`, `if`, `try`, or `method` contains it. In some libraries, parents are stored directly; in other APIs, you maintain a **path/stack** during traversal.

Example using the syntax tree API bundled with the JDK (`com.sun.source.tree`, `com.sun.source.util`). The program accepts a `.java` file path, prints method invocations alongside their direct parent node kind, and warns on `if` branches not using a `Block`:

```java
import com.sun.source.tree.*;
import com.sun.source.util.JavacTask;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import java.util.List;
import javax.tools.JavaCompiler;
import javax.tools.StandardJavaFileManager;
import javax.tools.ToolProvider;

public class AstWalk {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Usage: java AstWalk <file.java>");
        }

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("Run with a JDK containing javac");
        }

        try (StandardJavaFileManager files =
                 compiler.getStandardFileManager(null, null, null)) {
            var sources = files.getJavaFileObjectsFromStrings(List.of(args[0]));
            JavacTask task = (JavacTask) compiler.getTask(
                null, files, null, List.of("-proc:none"), null, sources);

            for (CompilationUnitTree unit : task.parse()) {
                new TreePathScanner<Void, Void>() {
                    @Override
                    public Void visitMethodInvocation(MethodInvocationTree call,
                                                      Void unused) {
                        TreePath parent = getCurrentPath().getParentPath();
                        String parentKind = parent == null
                            ? "ROOT"
                            : parent.getLeaf().getKind().name();
                        System.out.println("Call " + call.getMethodSelect()
                            + " | parent " + parentKind);
                        return super.visitMethodInvocation(call, unused);
                    }

                    @Override
                    public Void visitIf(IfTree node, Void unused) {
                        if (node.getThenStatement().getKind() != Tree.Kind.BLOCK) {
                            System.out.println("If missing block: "
                                + node.getCondition());
                        }
                        return super.visitIf(node, unused);
                    }
                }.scan(unit, null);
            }
        }
    }
}
```

Compile and run on **JDK 11+**:

```bash
javac AstWalk.java
java AstWalk Example.java
```

`task.parse()` creates the syntax tree; the code above only inspects structure. It **does not** run type analysis (`analyze()`), does not handle parser error formatting properly, and does not prove which library entity a method resolves to. `TreePathScanner` maintains the path to the current node, so `getParentPath()` yields the exact parent in `javac`'s tree. With plain `TreeScanner`, do not assume a parent path is available.

Production rules typically also add line/column locations, handle missing files or syntax errors, respect rule configurations, and handle generated source. The example merely demonstrates **one concrete AST operation that can be performed**.

## 6. Practical rules based on nodes and parent–child relationships

### 6.1. Detecting forbidden calls in the right places

Suppose a team wants to flag `System.out.println` inside business methods:

```java
// System.out.println("for debugging"); // comment
String template = "System.out.println(x)"; // string
System.out.println("real output");       // real call
```

String search flags all three. An AST creates a **call node** only for the last line (assuming the lines sit in valid Java context), cutting false warnings from comments/literals. Still, looking only at the name `println` could confuse a custom object's API with `java.io.PrintStream.println`; accurately identifying the call requires **symbol and type resolution**, not just walking the tree.

### 6.2. Rules based on ancestor positions

Suppose you check whether an `openResource()` call lies inside a `try`. An AST rule can walk up to `TryStatement`; however, the presence of `try` **does not guarantee the resource is closed**. You must distinguish `try-with-resources` from plain `try`, and if the goal is proving resource closure on all paths, data-flow/resource analysis is required.

### 6.3. Rules checking empty `catch` blocks

```java
try {
    process();
} catch (RuntimeException ignored) {
    // ignored
}
```

With an AST, you can find `CatchClause`, fetch its `Block`, and count child statements. Comments usually do not count as statements, so the block is empty of statements. This is a **signal** for reviewers, not automatic proof of a bug: some systems intentionally ignore an exception type in a narrow scope. Rules need explicit exception policies to avoid *false positives*.

## 7. Distinguishing tree relationships from semantic and control-flow relationships

A common mistake is treating parent–child edges in an AST as every relationship in the program. In reality, different models answer different questions:

| Relationship | Example | Where to read it from? |
|---|---|---|
| **Syntactic parent–child** | `return` contains expression `foo()` | AST |
| **Reference to declaration** | Does `value` in `return value` point to a local variable or field? | Symbol table / name resolution |
| **Expression type** | Is `value` a `String` or `int`? | Type attribution / semantic model |
| **Invocation target** | Which method can `service.run()` execute? | Call graph, type/dispatch resolution |
| **Control flow** | Which branch can `if` take, and which statement follows? | Control Flow Graph (**CFG**) |
| **Data flow** | Which assignments and calls does `input` pass through before reaching `executeQuery`? | Data Flow Graph, taint analysis |

Example:

```java
class Demo {
    private String value = "field";

    String read() {
        String value = "local";
        return value;
    }
}
```

`Name(value)` in `return value` is a **syntactic child** of `ReturnStatement`, yet it refers to the **local variable** declared in the preceding statement, not the same-named field. A plain AST does not have a parent–child edge from `Name(value)` to the variable declaration; that link is a **symbol relationship** that must be resolved by scope.

Similarly:

```java
if (user != null) {
    user.send();
}
afterward();
```

In the AST, `if` and `afterward()` may be sibling statements in a block. In the CFG, execution splits from the `if` condition into two branches and merges before `afterward()`. Those control edges are **distinct from** parent–child edges, even though the CFG is built using information from the AST or bytecode.

When aiming to warn on `NullPointerException` or SQL injection, the tree is only the starting point to locate expressions, declarations, and calls. Proving "could be `null` on this path" or "untrusted data reaches JDBC" usually requires **semantics, CFG, data-flow analysis, and sometimes abstract interpretation**, not merely node counting.

## 8. Source AST vs. representations in bytecode analysis

- **Source `.java` analysis:** lexer/parser builds an AST from Java syntax. Declaration, statement, and expression nodes stay close to how the author wrote the code, supporting warnings pinned to lines/columns and fix suggestions. Type information may require the right JDK version, classpath, and dependencies.
- **Bytecode `.class` or `.jar` analysis:** input consists of compiled JVM instructions, operand stack operations, jumps, and calls. Tools may build a CFG or **intermediate representation (IR)** to reason. Bytecode does not preserve the original source AST, comments, or exact `if`/`for` syntax; a decompiler can reconstruct *an* equivalent structure, but cannot guarantee restoration of the original syntax.

Therefore, **do not equate** a Java source AST node with a bytecode instruction. One Java expression may produce many JVM instructions; nor does one bytecode instruction necessarily correspond to a standalone AST node. Even so, both approaches can support control-flow analysis, data-flow analysis, and bug detection.

## 9. Pitfalls when writing and reading AST rules

1. **Confusing direct parent with ancestor:** a call might sit under `UnaryExpression`, `BinaryExpression`, or another call before reaching `IfStatement`. Trace the exact path.
2. **Confusing syntactic shape with behavior:** having the same `MethodInvocation` node kind does not mean the same method is called; type/symbol info is required to identify the API.
3. **Overlooking intermediate constructs:** parentheses, casts, annotations, switch variants, or lambdas can add node layers depending on parser and Java version.
4. **Assuming comments are always AST nodes:** many parsers strip comments from the primary AST. If a rule demands exact whitespace/comments, use an API preserving lexical trivia or CST/tokens.
5. **Confusing child list order with execution order:** `&&`, `||`, `?:`, `try/finally`, `throw`, `return`, and loops require specific execution rules rather than naive left-to-right traversal.
6. **Ignoring incomplete or generated code:** IDEs may parse partially typed files; annotation processors and code generation can introduce constructs at other stages. Understand your tool's pipeline.
7. **False alarms from overly broad criteria:** seeing an empty `catch` or blockless `if` may be a style issue rather than a functional bug. Specify the rule and exception handling clearly.

## 10. Bringing AST knowledge into IDEs, builds, and CI

For a new Java rule, you can follow this workflow:

1. **Draft criteria on sample code:** identify target nodes, required child roles, and ancestors; prepare positive and negative test snippets.
2. **Choose the information layer:** if checking `if`/`catch` shape alone, AST often suffices; if needing overloads, types, `null`, or data provenance, add semantic models or CFG/taint as required.
3. **Pin locations:** use the *source span* of the right node so warnings point to the exact expression/statement; avoid flagging the entire method when precise coordinates exist.
4. **Integrate:** run the rule in the IDE for early feedback and configure compatibly in build/CI for reproducible results; ensure JDK, classpath, parser version, and rulesets match the project.
5. **Triage warnings:** read the message, line/column, surrounding tree, and rule conditions; confirm real bugs, fix the root cause, and re-run. If a *false positive*, document the reason and use narrowly scoped suppression only when truly necessary.

Not every tool exposes direct access to the exact same AST API. Checkstyle, PMD, Error Prone, and javac each have their own mechanisms; consult the API docs for the version in use before porting sample code to production rules.

## 11. Self-check exercises

Read the snippet:

```java
class Report {
    int total(int price, int quantity) {
        int amount = price * quantity;
        if (amount > 100) {
            return discount(amount);
        }
        return amount;
    }

    int discount(int value) { return value - 10; }
}
```

**Question 1.** Is `price * quantity` a declaration, statement, or expression? Which node contains it?

**Question 2.** What is the common direct parent node kind of the call `discount(amount)`? Which ancestors enclose it?

**Question 3.** Do `return amount;` and `return discount(amount);` share the same root statement node kind? How do their child expressions differ?

**Question 4.** To conclude that `discount(amount)` calls `Report.discount(int)`, is looking at parent–child relationships alone sufficient?

**Question 5.** To determine whether every execution path of `total(...)` returns a value, why is merely scanning for `ReturnStatement` insufficient?

### Suggested answers

1. `price * quantity` is a **multiplication expression**; it sits in the initializer expression of the **local variable declaration** `amount`.
2. In many ASTs, `discount(amount)` is a child expression of **`ReturnStatement`** (possibly with intermediate nodes depending on parser). Its ancestors include the `then` block, `IfStatement`, the body of method `total`, class declaration `Report`, and the file root.
3. Both are **`ReturnStatement`**; the first inside `if` contains a **method invocation**, while the second contains a **name-reference expression** `amount`.
4. **Insufficient.** Name/symbol and type resolution are needed to identify the exact target method, especially in programs with overloading, inheritance, or duplicate names.
5. The AST shows that `return` statements **exist**, but does not by itself prove every execution path reaches a `return`. Branches, exceptions, loops, or method exits must be examined using **control-flow analysis**; for example, `total` has a `return` after `if`, yet could still exit via an exception if a call fails.

**Key takeaway:** expressions compute values; statements organize actions and control; declarations introduce entities; parent–child relationships describe **nested code structure**. An AST tells you *how code is written and where nodes sit*; to know *what a reference points to, what can run, and where data can flow*, you must add appropriate semantic relationships and analysis models.
