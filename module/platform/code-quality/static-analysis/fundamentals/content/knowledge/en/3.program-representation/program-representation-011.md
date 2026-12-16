# Tree Traversal, Pattern Matching, and Structural Code Querying at a Conceptual Level

In **program representation**, Java source code is not merely a string of characters: after parsing, it is represented as structures capturing statements, expressions, and nesting relationships. Consequently, static analysis tools can answer questions such as: "Which methods call `System.out.println`?", "Which `if` branches contain a comparison with `null`?", or "Is a method invoked on a variable just determined to be `null`?". Three foundational operations are **tree traversal**, **pattern matching**, and **structural querying**.

This lesson belongs to the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, focusing on how tools understand source code/bytecode, find bug patterns and security risks, and emit readable, evaluable warnings. The goal here is **mastering the principles**, independent of any specific Java library's API.

After this lesson, you can:
- Distinguish an abstract syntax tree (AST) from raw text, concrete syntax trees (CSTs), and control/data-flow representations.
- Explain preorder and postorder traversal, and why a rule may need ancestor context or information from child nodes.
- Write pattern specifications for method calls, expressions, and statements, combining patterns with **parent–child** and **ancestor–descendant** relationships.
- Recognize when syntactic structure alone suffices versus when name/type lookup or data-flow analysis is required.
- Assess scope, false positives, and false negatives of a detection rule; visualize how results are reported across IDEs, builds, and CI.

## 1. From Java text to tree representations

Consider a valid Java snippet:

```java
class Invoice {
    static void print(String customer, int amount) {
        if (customer == null) {
            System.out.println(customer.length());
        }
        if (amount > 1000) {
            System.out.println("large order");
        }
    }
}
```

A tool searching solely for the string `println` detects lines containing that word, yet cannot tell for sure whether it is a **method call**, which call it is, or whether it sits inside an `if` branch. A parser converts the snippet into an AST to represent structural relationships:

```text
CompilationUnit
└─ ClassDeclaration: Invoice
   └─ MethodDeclaration: print
      └─ Block
         ├─ IfStatement
         │  ├─ condition: BinaryExpression (==)
         │  │  ├─ left: NameExpression (customer)
         │  │  └─ right: NullLiteral
         │  └─ then: Block
         │     └─ ExpressionStatement
         │        └─ MethodInvocation: println
         │           ├─ receiver: System.out
         │           └─ argument[0]: MethodInvocation: length
         │              └─ receiver: customer
         └─ IfStatement
            ├─ condition: BinaryExpression (>)
            │  ├─ left: NameExpression (amount)
            │  └─ right: IntegerLiteral (1000)
            └─ then: Block
               └─ ExpressionStatement
                  └─ MethodInvocation: println
                     ├─ receiver: System.out
                     └─ argument[0]: StringLiteral ("large order")
```

This is a **simplified AST diagram for conceptual learning**, not verbatim output from a parser. One library may name nodes `MethodCallExpr`, another `MethodInvocation`; `System.out` may be split into `FieldAccess` and `Name`. What matters is that each node carries a **kind**, **attributes**, **children**, and **source location**.

| Representation | Central information | Useful when |
| --- | --- | --- |
| **Text / tokens** | Characters, keywords, punctuation, names | Fast search, formatting, checking lexical rules |
| **CST / parse tree** | Detailed grammar structure; typically retains punctuation and tokens | Formatters, transformations preserving text layout |
| **AST** | Statements, expressions, declarations, and meaningful syntactic relations | Linters, refactoring, matching call patterns, structural checks |
| **Symbol table and type info** | Identity of variables/methods/classes, scopes, types | Distinguishing identical names pointing to different entities |
| **CFG / data-flow graph** | Possible execution paths and value propagation | Nullness, taint analysis, abstract interpretation, cross-branch bugs |

An AST typically omits syntactic details unnecessary for understanding the program, though how much parentheses, comments, and positions are kept varies by tool. Nor does a tree automatically represent **all execution paths**: from `if` in an AST we see two syntactic branches, whereas a CFG models paths the program can traverse at runtime.

### Properties of a node

An AST node can carry the following information:
- **Kind**: `IfStatement`, `BinaryExpression`, `MethodInvocation`, `VariableDeclaration`...
- **Attributes**: operator `==`, callee name `println`, literal value `1000`.
- **Child roles**: `condition`, `thenBranch`, `receiver`, `argument[0]`, rather than an unlabeled list of children.
- **Context**: parent, ancestors, enclosing method/class.
- **Location**: file and line/column span so tools can pin warnings, if source info remains available.

Do not confuse a **written name in code** with a **resolved identifier**. The string `println` by itself does not prove the call targets `java.io.PrintStream.println`; receiver, types, and method resolution must be checked.

## 2. Tree traversal: visiting nodes in a deliberate order

**Tree traversal** walks through nodes following a systematic rule, usually starting from the root and visiting children. For an AST with `N` nodes, a full traversal typically takes around **O(N)** time, excluding extra per-node work. Memory cost depends on traversal strategy and tree depth.

### Preorder traversal

We process the **parent node before its children**:

```text
visit(node):
    process(node)
    for child in node.children:
        visit(child)
```

Preorder fits when enclosing context is needed **before** inspecting children. For example:
- Upon entering `MethodDeclaration`, record the current method name.
- Upon entering `IfStatement`, record that nodes below belong to a conditional branch.
- Upon encountering `MethodInvocation`, attach warnings with its enclosing method.

### Postorder traversal

We process **child nodes before the parent node**:

```text
visit(node):
    for child in node.children:
        visit(child)
    process(node)
```

Postorder is useful when a parent's result must be **aggregated from its children**. For example, a rule computing "does this expression contain a method call?" can collect results from each sub-expression and combine them at the parent expression.

### Breadth-first traversal and Visitors

**Breadth-first** traversal visits nodes at the same depth first, typically using a queue; it helps when finding nodes nested closest to the root. On very deep trees, recursion risks stack overflow; explicit loops with a stack or queue manage memory cleanly.

Many AST libraries provide a **Visitor** mechanism: each node kind gets its own callback, such as `visitIf`, `visitMethodInvocation`, `visitClassDeclaration`. A Visitor is not a bug-finding algorithm itself; it is a way to **organize traversal** to avoid repeating child-walking boilerplate. Some APIs traverse children automatically while others require explicit recursive calls; understand your library's traversal contract so you neither skip nor double-visit nodes.

## 3. Pattern matching: from a condition to a sub-structure

A **node pattern** is a set of conditions identifying a desired node or subtree. There are multiple levels:

| Level | Example question | Typical condition |
| --- | --- | --- |
| **By node kind** | Which `if` statements exist? | `node.kind == IfStatement` |
| **By attribute** | Which comparisons with `null` exist? | `BinaryExpression(operator ==, operand NullLiteral)` |
| **By subtree shape** | Which `println` calls pass a `length()` call as argument? | `MethodInvocation(println, argument[0] = MethodInvocation(length))` |
| **By structural context** | Which `println` calls sit inside an `if` body? | `MethodInvocation` having an ancestor of kind `IfStatement` |
| **With semantic resolution** | Which calls actually write to `System.out`? | Receiver resolves to field `java.lang.System.out` |
| **With data flow** | Can a method be invoked on a `null` value? | Check path conditions, def–use, and variable state |

### Pattern 1: detecting calls named `println`

Simple pattern:

```text
match(node) =
    node.kind == MethodInvocation
    AND node.methodName == "println"
```

It matches `System.out.println(...)` in the example, yet also matches `printer.println(...)` on another object. If the goal is a policy "do not log directly to standard output in server code," comparing **method name** alone is insufficient.

Upgrading to a structural pattern:

```text
match(node) =
    node.kind == MethodInvocation
    AND node.methodName == "println"
    AND structuralShape(node.receiver) == "System.out"
```

This pattern is more specific, yet can still miss aliases:

```java
var output = System.out;
output.println("hello"); // Receiver is not written directly as System.out
```

For strict rules, tracing `output` to `java.lang.System.out` or at least resolving the receiver's symbol may be necessary. This steps beyond **purely syntactic matching**.

### Pattern 2: finding expressions comparing with `null`

Matches expressions corresponding to both `customer == null` and `null == customer`:

```text
match(node) =
    node.kind == BinaryExpression
    AND node.operator == "=="
    AND (
        node.left.kind == NullLiteral
        OR node.right.kind == NullLiteral
    )
```

The pattern deliberately handles **both operand orders**. Matching only the text `x == null` would miss `null == x`. Still, comparing with `null` is **not a bug by itself**; detecting dangerous dereferences requires inspecting conditions, branches, and variable state.

### Pattern 3: constant expressions in conditions

Selecting `if` statements with conditions shaped like `amount > 1000`:

```text
match(node) =
    node.kind == IfStatement
    AND node.condition.kind == BinaryExpression
    AND node.condition.operator == ">"
    AND node.condition.right.kind == IntegerLiteral
    AND node.condition.right.value == 1000
```

This matches a specific syntactic shape; it does not mean "every comparison checking an amount above 1,000." Code written as `1000 < amount`, `amount > LIMIT`, or `amount >= 1001` has a different shape despite equivalent meaning in certain contexts. Catching such variants requires expression normalization, constant folding, or additional alternative patterns.

## 4. Structural querying: connecting nodes by relationships

**Pattern matching** usually asks "which node satisfies a condition?". **Structural querying** adds relationships to answer "where does a node sit, what does it relate to, and within what scope?".

Common relationships:

- `parent(a, b)`: `a` is the direct parent of `b`.
- `ancestor(a, b)`: `a` is an ancestor of `b` across one or more levels.
- `childAt(a, role, b)`: `b` is a child of `a` in role `role` (e.g., `condition`, `argument[0]`).
- `enclosingMethod(n, m)`: call or expression `n` lies within method declaration `m`.
- `before(a, b)`: `a` precedes `b` in source position; **does not automatically mean** `a` executes before `b`.
- `resolvesTo(n, symbol)`: name or call `n` refers to a resolved symbol.

Example query "find `println` calls inside an `if` branch" in a conceptual query notation:

```text
SELECT call, enclosingIf
WHERE
    kind(call) == MethodInvocation
    AND name(call) == "println"
    AND kind(enclosingIf) == IfStatement
    AND ancestor(enclosingIf.thenBranch, call)
```

This is **declarative pseudocode**, not runnable SQL or CodeQL syntax. This query finds a **nesting** relationship. It does not prove the `if` condition can hold at runtime, nor does it yet know whether output targets `System.out`.

### Parent–child vs. ancestor–descendant

With:

```java
if (ready) {
    try {
        System.out.println("ok");
    } finally {
        cleanup();
    }
}
```

The `println` call sits beneath `IfStatement`, yet is **not a direct child**: `Block`, `TryStatement`, `ExpressionStatement`, etc. lie in between. If a query insists on direct parent–child, it misses this match. Use ancestor–descendant when **arbitrary nesting depth** applies, and use role-specific child relations when exact shape is required by the rule.

### Source order differs from control order

In Java:

```java
if (flag) {
    use();
}
prepare();
```

`use()` is written **before** `prepare()`, yet not every execution invokes `use()`. AST ordering serves syntactic analysis; knowing whether one statement can execute before or after another—or the variable state reaching a point—requires a **CFG** and data-flow analysis.

## 5. Context-carrying tree traversal: example of a simple rule

A linter may detect `System.out.println` calls **inside method bodies** and report source locations. Illustrative pseudocode:

```text
function scan(node, context):
    nextContext = context

    if kind(node) == MethodDeclaration:
        nextContext = context.withMethod(node.name)

    if kind(node) == MethodInvocation
       and node.name == "println"
       and syntacticReceiver(node) == "System.out":
        report(
            rule = "AvoidStdoutInApplicationCode",
            location = node.sourceRange,
            method = nextContext.methodName,
            message = "Consider a configured logger"
        )

    for child in children(node):
        scan(child, nextContext)
```

This is a **context-carrying preorder traversal**: upon entering a method, update the method name; upon encountering a call, use that context to build the warning. A real implementation should scope context explicitly so values do not leak across sibling methods.

**Rule scope** should be defined upfront: for instance, a CLI tool may intentionally write to `System.out`, whereas a service project mandates a configured logger. Rules must not treat every `println` as a severe bug automatically. If matching only syntactic `System.out`, document that aliases and equivalent forms may be missed.

An actionable finding should include **rule ID**, file, line/column, code snippet, risk description, and a concise recommendation. It may also include confidence, explanatory path, and reasoned suppression support when provided by the rule.

## 6. From syntactic structure to semantics and data flow

AST answers **"how is the code structurally written?"** well. It does not by itself fully answer **"which values can reach here at runtime?"**.

In the opening example:

```java
if (customer == null) {
    System.out.println(customer.length());
}
```

From the AST, three patterns match:
1. `IfStatement` with condition `customer == null`.
2. `MethodInvocation` named `length` with written receiver `customer`.
3. The `length` call inside the `then` branch of that `if`.

After matching, a nullness analyzer must verify that both `customer` positions refer to **the same variable**, that the value is not reassigned, and that the branch is reachable. Here, entering the `then` branch leaves parameter `customer` as `null`, and `customer.length()` will throw `NullPointerException` (unless execution exits beforehand; there is no such step here).

With slightly more complex code:

```java
if (customer == null) {
    customer = "guest";
}
System.out.println(customer.length());
```

A rule checking only "is there a `null` comparison and a `length` call on the same name?" easily **false-alarms**. Control-flow and data-flow analysis must observe `customer = "guest"` on the matching branch to conclude safety under the available facts.

In security analyses, AST queries can locate **sources** like `request.getParameter(...)` and **sinks** like `Statement.executeQuery(...)`. However, detecting **SQL injection** risk requires checking whether untrusted data truly flows from source to sink across assignments, calls, and branches, and whether proper parameterization/handling occurred. Two calls appearing in the same method are **insufficient** to prove a taint path exists.

| Question | Minimum mechanism typically needed |
| --- | --- |
| Is there a `println` call inside a method? | AST traversal, node kind and callee name selection |
| Which method/class does that call target? | Symbol and type resolution |
| Is the call inside a specific `if` branch? | Ancestor–descendant relation and branch roles |
| Can a variable be `null` at the call site? | CFG, def–use, nullness analysis |
| Can request data reach a SQL query? | Interprocedural data flow, taint source–sink, library models |
| Does a condition always hold on all considered paths? | Path reasoning, abstract domains, or property verification within a defined scope |

## 7. Structural querying in Java bytecode analysis

Tools do not always receive `.java` source files. With `.class` files, a tool reads the **constant pool**, class/method declarations, type *descriptors*, and bytecode instruction lists. For instance, a method call is represented by an invoke opcode paired with a reference to owner, name, and descriptor.

At the bytecode level, tools can "walk class → method → instructions" to find suspicious call instructions. However, **a bytecode instruction stream is not a source AST**: a single Java expression may compile into many instructions; `if`, loops, or complex operators need not retain the source syntax tree shape.

For example, an AST rule might ask "is `new X(...)` inside a `return`?". With bytecode alone, a tool must rely on allocation instructions, stack flow, local variables, and the CFG to reconstruct an equivalent relationship. Source details such as local variable names, comments, or exact statement boundaries may be absent; location info may depend on preserved debug attributes.

Hence, **"tree traversal"** in this lesson primarily refers to **source-level ASTs**. Bytecode analyzers still walk structures and match patterns, but their object models and relationship representations differ. In the Java ecosystem, source analyzers and bytecode analyzers may use different rules to catch the same class of bugs.

## 8. Accuracy and performance of queries

A simple tree walk is typically linear in node count. Yet a query becomes expensive if, at **every node**, it re-scans entire subtrees for ancestors or descendants, or triggers type resolution and interprocedural call tracking.

Practical design techniques:

- **Filter early by node kind:** inspect only `MethodInvocation` if the rule targets calls.
- **Carry context during traversal:** record the active method, class, or branch instead of repeatedly walking up ancestors.
- **Index structures:** map calls by name, node kind, symbol, or file to serve multiple queries.
- **Specify conditions precisely:** distinguish `descendant` from `direct child`, `name` from `resolved symbol`, and `source order` from `control flow`.
- **Scope intentionally:** select application code, tests, generated code, or dependencies appropriate to the rule; document unanalyzed regions.
- **Escalate to deep analysis on demand:** use AST matching to shortlist candidates, then run symbol resolution/data-flow only on those candidates.

Optimizations must preserve query semantics. For instance, replacing `ancestor` with `parent` for speed can cause **false negatives** by skipping deeply nested code. Conversely, dropping receiver checks can cause **false positives** by matching unrelated methods with the same name.

### Common sources of skew

| Skew type | Example | Mitigation |
| --- | --- | --- |
| **Matching name instead of symbol** | `println` on an object other than `System.out` | Resolve receiver, type, or symbol when required by the rule |
| **Missing equivalent shapes** | Checking `x == null` without `null == x` | Broaden patterns or normalize expressions |
| **Confusing direct vs. indirect relations** | `println` nested inside `try` under `if` | Choose the right ancestor/descendant relation |
| **Ignoring legitimate contexts** | Flagging `System.out` in a CLI tool meant to write stdout | Filter scope/test code or configure rules per project |
| **Treating syntax as runtime proof** | Source and sink calls appear in the same file | Combine with CFG and data-flow analysis |
| **Ignoring generated/transformed code** | Annotation processor emits code after a build step | Clarify pre/post-generation analysis and select proper inputs |

A good analysis result states not only *which pattern matched* but also **what conclusion that pattern suffices to support**. Syntax-only rules should be framed as patterns worth reviewing. Nullness or security warnings should include paths, data provenance, and assumptions so readers can triage false positives accurately.

## 9. Practice designing a new query

Consider the code:

```java
class Report {
    void show(int total, java.io.PrintStream output) {
        if (total > 1000) {
            output.println("high");
        }
        System.out.println("done");
    }
}
```

**Q1.** How many nodes does a `MethodInvocation` pattern with name `println` match? Is that enough to conclude all of them write to `System.out`?

**Q2.** What does the query "find `println` calls having an `IfStatement` ancestor" return? If changed to "`IfStatement` is the direct parent of the call," is it still accurate?

**Q3.** Write a conceptual condition to match `total > 1000` in the AST. What is needed to also catch `1000 < total`?

**Q4.** To know whether `total` can be negative upon reaching the comparison, is traversing the AST alone enough? Why?

**Suggested answers:**
1. It matches **two** calls named `println`. Only the second explicitly writes `System.out` as receiver; `output.println` has a parameter receiver that could point to many different `PrintStream` instances.
2. It returns `output.println("high")` because it sits inside the `if` branch. Direct parent–child is inaccurate: `Block` and `ExpressionStatement` sit between `IfStatement` and the call.
3. Match `BinaryExpression(operator = '>', left = Name(total), right = IntegerLiteral(1000))` inside the `condition` of an `IfStatement`. Add an inverted-operand pattern with `<` or perform a safe normalization pass.
4. **Not enough.** One must determine possible sources and value ranges of the parameter or assignments, then apply data-flow/abstract-domain analysis and execution-path information.

**Key takeaway:** the AST is a map of code structure, traversal walks the map, pattern matching picks points of interest, and structural queries connect points via syntactic and contextual relationships. Concluding about **method identity**, **runtime values**, or **security risks** usually requires upgrading with symbol resolution, CFG, and data flow; knowing that boundary helps write accurate rules and evaluate warnings on solid evidence.
