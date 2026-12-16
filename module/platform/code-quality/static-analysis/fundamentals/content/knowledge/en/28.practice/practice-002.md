# Drawing a Simplified AST, Symbol Table, and CFG for a Small Java Method

When reading a static analysis warning, we often see a Java line and a message such as "possible null dereference", "array index may be out of bounds", or "unreachable code". Yet an analyzer does not just inspect each line in isolation. It analyzes program structure, determines which declaration each variable name refers to, and models the control paths the program can take. Three fundamental representations help us understand that process: **AST (Abstract Syntax Tree)**, **symbol table**, and **CFG (Control Flow Graph)**.

In this practice lesson, you will use a small Java method to construct those three representations yourself. We will go from source code to syntax tree, determine the scope and binding of each variable, and then draw basic blocks and control edges. Finally, we use those same representations to explain several dataflow conclusions an analyzer can draw.

This lesson belongs to the **Comprehensive Practice** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module scope covers static analysis of Java source code and bytecode, control flow, dataflow, abstract interpretation, bug/security rules, reading warnings, and integrating analyzers into builds, IDEs, and CI. This lesson focuses on the foundational skill: turning a small Java method into intermediate structures that can be inspected by eye.

> **Practice Goal:** From a Java method, produce (1) a structured simplified AST, (2) a symbol table with types and scopes, and (3) a CFG with true/false branches, loops, `continue`, `break`, and exit points; then use them to explain value flow and safety conditions.

## 1. Expected Outcomes

After completing this lesson, you will be able to:

1. Distinguish AST from source text, parse tree, symbol table, and CFG.
2. Identify declaration, statement, expression, operator, condition, and call nodes in a Java method.
3. Simplify an AST while preserving the structure needed for the rule being analyzed.
4. Build a symbol table containing name, symbol kind, data type, scope, declaration site, and read/write occurrences.
5. Distinguish a variable name from the symbol it binds to; understand shadowing and local variable lifetimes.
6. Partition a method into basic blocks and connect CFG edges according to execution conditions.
7. Model short-circuit evaluation of the `&&` operator.
8. Correctly handle edges for `return`, `break`, and `continue`.
9. Read a CFG to infer reaching definitions, nullness, array bounds, and unreachable paths.
10. Verify your drawing by tracing each branch and loop, avoiding missed exception paths or conditional edges.

## 2. Distinguishing Four Representations

| Representation | Question answered | Example content |
| --- | --- | --- |
| **Source code** | What characters did the programmer write? | Statements, braces, comments |
| **AST** | What syntactic structure does the program have? | Method, if, while, binary expression, array access |
| **Symbol table** | Which symbol is each identifier, and what are its type and scope? | Parameter `values` has type `int[]` |
| **CFG** | Which step can the program transition to from a given step? | True/false branches, back edge, return, break |

The representations are related but do not replace one another:

- An AST may know a node is a method call, yet semantic analysis is required to know which overload it calls.
- A symbol table can show that `index` is a local variable of type `int`, but cannot by itself tell what value it holds at a specific point.
- A CFG shows control paths, but does not by itself store all runtime values; dataflow/abstract interpretation propagates states across CFG nodes.
- Bytecode has its own control flow and local-variable slots; it can differ from source structure because the compiler generates bridge methods, synthetic code, lambdas, and optimizations.

### 2.1. Parse Tree and AST

A parse tree typically reflects many grammar details, including intermediate nodes that serve only syntax. An AST typically strips away those details to retain meaningful structure for the compiler and analyzer. For example, a statement-terminating semicolon may not be an independent node in the AST; addition is still represented as a binary expression node with two operands.

An analyzer may use a parser's own AST, a compiler tree API, or a normalized intermediate model. Therefore, class/node names in the lesson examples are **conceptual labels**, not commitments to a specific tool's internal API.

### 2.2. Symbol Table and Runtime Memory

A symbol table describes the **static identity** of variables, fields, methods, types, and resolved names. Runtime memory/store describes values at a point during execution. For example:

- Symbol: `total` is a local variable of type `int`, declared at a location in the method.
- Runtime value: on the second iteration, `total` might currently equal `60`.

Do not confuse these two concepts. One symbol can be assigned multiple values across different control paths.

## 3. The Java Method Used Throughout the Lesson

We analyze the following method. Assume this is a method in an ordinary Java class using syntax compatible with Java 8 and above:

```java
static int sumWhileBelowLimit(int[] values, int limit) {
    if (values == null) {
        return 0;
    }

    int total = 0;
    int index = 0;

    while (index < values.length && total < limit) {
        int current = values[index];

        if (current < 0) {
            index++;
            continue;
        }

        if (current > 100) {
            break;
        }

        total += current;
        index++;
    }

    return total;
}
```

### 3.1. Contract and Assumptions

The method takes an integer array and a limit. It:

1. Returns `0` if the array is `null`;
2. Starts with `total = 0` and `index = 0`;
3. Continues while elements remain and the current sum is less than `limit`;
4. Skips negative elements;
5. Stops early when encountering an element greater than `100`;
6. Sums elements from `0` to `100`;
7. Returns the total.

The method **does not guarantee that the final sum is less than or equal to `limit`**. The condition is checked before each iteration; a valid element can push the total past the limit. For instance, `values = [60, 70]` and `limit = 100` can return `130`. We keep this behavior to practice reading the CFG: an analyzer must not infer a false invariant merely from the method name.

Assumptions in this lesson:

- `values` is a normal parameter; the null branch is handled right at the start of the method.
- `values.length` is the fixed length of the array during a single run.
- `int` operations can overflow per Java semantics; the lesson does not add an assumption that the sum always stays within non-overflowing integer bounds.
- External environmental exceptions are not considered, though array access risks are considered if the index condition changes.

### 3.2. Why Choose This Method?

The method has enough constructs for practice while remaining small:

- Method parameters and local variables;
- Null check;
- Variable declarations and assignments;
- Field-like array length access and array indexing;
- Short-circuit logical operator `&&`;
- Two nested `if` statements inside a loop;
- `continue` and `break`;
- Loop back edge and return.

These are constructs commonly encountered in rules for nullness, array bounds, dead code, unreachable branches, and dataflow.

## 4. Reading the Source Before Drawing

Do not start by drawing nodes immediately. First, divide the method into regions:

| Region | Source | Role |
| --- | --- | --- |
| A | Method header | Declares method name, parameters, and return type |
| B | Null guard | Returns early if the array is null |
| C | Initialization | Initializes total and index |
| D | Loop condition | Checks index is within array and total is below limit |
| E | Read element | Reads `values[index]` into current |
| F | Negative branch | Increments index then continues |
| G | Upper-bound branch | Breaks if `current > 100` |
| H | Accumulation | Adds current to total and increments index |
| I | Final return | Returns total after the loop finishes |

A common mistake is treating each source line as a CFG node. That is inaccurate: one line can contain multiple conditions/operations, and one basic block can contain multiple consecutive statements. We will distinguish AST nodes and CFG basic blocks in the following sections.

## 5. Drawing a Simplified AST

An AST describes the nested syntactic structure. For this method, we do not need to list every token or brace. We keep the nodes a rule might care about: declarations, conditions, array accesses, assignments, loop control, and returns.

### 5.1. High-Level AST

```text
MethodDeclaration
├── Modifiers
│   └── static
├── ReturnType
│   └── int
├── Name
│   └── sumWhileBelowLimit
├── Parameters
│   ├── Parameter
│   │   ├── Type: int[]
│   │   └── Name: values
│   └── Parameter
│       ├── Type: int
│       └── Name: limit
└── Body: Block
    ├── IfStatement
    │   ├── Condition: values == null
    │   └── Then: ReturnStatement(0)
    ├── VariableDeclaration: int total = 0
    ├── VariableDeclaration: int index = 0
    ├── WhileStatement
    │   ├── Condition: (index < values.length) && (total < limit)
    │   └── Body: Block
    │       ├── VariableDeclaration: int current = values[index]
    │       ├── IfStatement
    │       │   ├── Condition: current < 0
    │       │   └── Then: Block
    │       │       ├── ExpressionStatement: index++
    │       │       └── ContinueStatement
    │       ├── IfStatement
    │       │   ├── Condition: current > 100
    │       │   └── Then: BreakStatement
    │       ├── ExpressionStatement: total += current
    │       └── ExpressionStatement: index++
    └── ReturnStatement(total)
```

This is an AST **simplified at the statement structure level**. Each expression can be expanded into child nodes; for example:

```text
BinaryExpression: values == null
├── Identifier: values
├── Operator: ==
└── NullLiteral

BinaryExpression: (index < values.length) && (total < limit)
├── BinaryExpression: index < values.length
│   ├── Identifier: index
│   ├── Operator: <
│   └── ArrayLengthAccess
│       └── Identifier: values
└── BinaryExpression: total < limit
    ├── Identifier: total
    ├── Operator: <
    └── Identifier: limit

ArrayAccess
├── Identifier: values
└── Identifier: index
```

### 5.2. Important AST Nodes and Why They Are Retained

| Conceptual node | Example | Analyzer can use it to |
| --- | --- | --- |
| MethodDeclaration | `sumWhileBelowLimit` | Identify method boundary, signature |
| Parameter | `values`, `limit` | Identify input data sources |
| VariableDeclaration | `int total = 0` | Create symbol and initial definition |
| IfStatement | `if (current < 0)` | Create two control branches |
| WhileStatement | `while (...)` | Create loop header and back edge |
| BinaryExpression | `total < limit` | Analyze conditions and constants/ranges |
| ArrayLengthAccess | `values.length` | Identify array length and null-sensitive access |
| ArrayAccess | `values[index]` | Check index/bounds and data read |
| CompoundAssignment | `total += current` | Read old value and write new value |
| Increment | `index++` | Read-modify-write of the index variable |
| ContinueStatement | `continue` | Transfer control to loop continuation |
| BreakStatement | `break` | Exit the loop |
| ReturnStatement | `return total` | Terminate the method |

### 5.3. Expanding Expressions into Sub-ASTs

The assignment `total += current` is not just a "write total" node. Semantically, it reads the current `total`, reads `current`, performs addition, and writes the result to `total`. An AST may represent it as a compound assignment node; a lower-level IR might normalize it into:

```text
oldTotal = read(total)
rightValue = read(current)
newTotal = addInt(oldTotal, rightValue)
write(total, newTotal)
```

Similarly, `index++` is a read-modify-write. When analyzing dataflow, both reading the old value and writing the new value must be accounted for.

### 5.4. An AST Is Not a CFG

In the AST, `continue` sits inside the `if (current < 0)` branch after `index++`. The AST only tells us where it sits in the syntactic structure. The CFG is what shows the edge from that statement returning to the loop condition. Likewise, `break` is a child of the `if` branch in the AST, whereas the CFG connects it to the loop exit point.

### 5.5. Mini-Exercise: Expand a Node Yourself

Expand the condition:

```java
index < values.length && total < limit
```

into two relational nodes and one logical AND node. Then mark the evaluation order. Result:

1. Evaluate `index < values.length` first;
2. If false, do not evaluate the right-hand side;
3. If true, evaluate `total < limit`;
4. The AND result is true only if both sides are true.

This order matters because Java uses short-circuit evaluation for `&&`.

## 6. Building the Symbol Table

A symbol table records declarations and bindings. In this lesson, we build the table for the method and its associated block scopes.

### 6.1. Declared Symbols

| Symbol ID | Name | Kind | Type | Scope | Declaration |
| --- | --- | --- | --- | --- | --- |
| M1 | `sumWhileBelowLimit` | Method | `static int(int[], int)` | Class | Method header |
| P1 | `values` | Parameter | `int[]` | Method | First parameter |
| P2 | `limit` | Parameter | `int` | Method | Second parameter |
| L1 | `total` | Local variable | `int` | Method body | `int total = 0` |
| L2 | `index` | Local variable | `int` | Method body | `int index = 0` |
| L3 | `current` | Local variable | `int` | While body block | `int current = values[index]` |

M1 is the method symbol. P1/P2 are parameter symbols. L1/L2/L3 are local variable symbols. Occurrences of variable names in expressions are resolved to these symbols.

### 6.2. Scope

```text
Class scope
└── Method: sumWhileBelowLimit
    ├── Method scope
    │   ├── Parameter P1: values
    │   ├── Parameter P2: limit
    │   ├── Local L1: total
    │   ├── Local L2: index
    │   └── While body block scope
    │       └── Local L3: current
    └── Return type: int
```

`current` only has scope inside the loop body block. It cannot be referenced after the closing brace of `while`. By contrast, `total` and `index` are declared in the method body so they can be referenced inside the loop and in the final return statement.

### 6.3. Distinguishing Declarations, Reads, and Writes

| Name | Declaration/initialization | Reads | Writes |
| --- | --- | --- | --- |
| `values` | Parameter entry | Null check, `values.length`, `values[index]` | None in method |
| `limit` | Parameter entry | `total < limit` | None in method |
| `total` | Initialized `0` | Loop condition, compound assignment, return | Initialization and `total += current` |
| `index` | Initialized `0` | Loop condition, array access | Initialization, two `index++` branches |
| `current` | Assigned from array element | Two if conditions, compound assignment | Once at declaration per iteration |

Note: a parameter is not reassigned in the method, yet that does not automatically make it `final`. A symbol table may record an "effectively final" attribute if the analyzer needs to check lambda capture; this method has no lambdas.

### 6.4. Binding: Same Name Does Not Mean Same Symbol

If a method has an inner block declaring a variable with the same name, we must handle shadowing per Java rules. For example:

```java
int total = 0;
{
    int local = 1;
    total += local;
}
return total;
```

The name `total` inside the block still binds to symbol L1 in the outer scope; `local` is a new symbol in the child block. If a valid declaration has a colliding name in a nested scope, identifier resolution picks the matching declaration by lexical scope. A symbol table that only stores one method-wide name → type map is insufficient to represent shadowing.

### 6.5. What Else Can a Symbol Table Contain?

Depending on the analyzer/compiler, a symbol table or semantic model may retain:

- Fully qualified type name and generic arguments;
- Declaring class/interface and inheritance;
- Method descriptor/overload;
- Visibility, static/final, annotations;
- Nullness contract and ownership annotations;
- Source location, bytecode location;
- Capture/closure information;
- Constant value or compile-time constant;
- Module/package and classpath origin.

Not all of this information resides in a single table. A compiler typically has multiple semantic structures; "symbol table" in this lesson is a general term for the set of declaration and binding information.

## 7. From AST to CFG

A CFG is a directed graph:

- **Nodes** represent basic blocks or a control unit;
- **Edges** represent possible control transfers;
- **Entry** is the start of the method;
- **Exit** is the end of the method;
- Branches can be labeled with true/false conditions;
- Loops create back edges;
- `return` terminates the method; `break`/`continue` jump to their corresponding control targets.

### 7.1. What Is a Basic Block?

A basic block is a sequence of statements with one entry point and one exit point under normal control flow, with no branches entering mid-block and no branches leaving mid-block. A CFG can group multiple sequential statements into the same block.

In this lesson, we choose small blocks for ease of learning. Therefore, each key condition or operation is typically represented separately. A real compiler may merge/split blocks differently while preserving execution paths.

### 7.2. Numbering Blocks for the Method

| Block | Content | Role |
| --- | --- | --- |
| B0 | Entry | Method start |
| B1 | `values == null?` | Null guard |
| B2 | `return 0` | Early return |
| B3 | `total = 0; index = 0` | Initialization |
| B4 | `index < values.length?` | Left side of loop condition |
| B5 | `total < limit?` | Right side of loop condition |
| B6 | `current = values[index]` | Read element |
| B7 | `current < 0?` | Check negative element |
| B8 | `index++` (negative path) | Skip element |
| B9 | `current > 100?` | Check upper threshold |
| B10 | `break` | Exit loop |
| B11 | `total += current; index++` | Accumulate and increment index |
| B12 | `return total` | Normal completion |
| B13 | Exit | Method exit point |

To make `break` clearer, we can connect the true edge from B9 directly to the post-loop block (B12) instead of needing a separate break node. The table includes B10 to emphasize the statement semantics; in a minimal CFG, B9 true can go directly to B12.

### 7.3. CFG Diagram

```mermaid
flowchart TD
    B0([Entry]) --> B1{"values == null?"}
    B1 -->|true| B2["return 0"]
    B1 -->|false| B3["total = 0; index = 0"]
    B2 --> X([Exit])
    B3 --> B4{"index < values.length?"}
    B4 -->|false| B12["return total"]
    B4 -->|true| B5{"total < limit?"}
    B5 -->|false| B12
    B5 -->|true| B6["current = values[index]"]
    B6 --> B7{"current < 0?"}
    B7 -->|true| B8["index++"]
    B8 --> B4
    B7 -->|false| B9{"current > 100?"}
    B9 -->|true: break| B12
    B9 -->|false| B11["total += current; index++"]
    B11 --> B4
    B12 --> X
```

The diagram expands the `&&` condition into two decisions. This reflects short-circuit evaluation and helps pinpoint exactly where `values.length` can be accessed.

### 7.4. Edge of `continue`

In the `current < 0` branch:

```java
index++;
continue;
```

`continue` skips the rest of the loop body and jumps to the next loop condition check. Thus, the edge from B8 returns to B4. It does **not** go to B9 or B11.

### 7.5. Edge of `break`

In the `current > 100` branch, `break` terminates the innermost enclosing loop and transfers control to the statement after the loop. In this method, the statement after the loop is `return total`, so the break edge goes to B12.

### 7.6. Edge of `return`

The `values == null` branch immediately returns `0`. It does not pass through initialization or the loop. The edge from B2 goes to Exit, not back to B3. This is why a CFG must represent early returns explicitly.

## 8. Short-Circuit Evaluation and Condition CFG

The condition:

```java
index < values.length && total < limit
```

is not equivalent to evaluating both expressions simultaneously. Java evaluates left-to-right and evaluates the right-hand side only when the left-hand side is true.

### 8.1. Why Separate the Two Decision Nodes?

If the left side is false, the loop terminates and the right side is not evaluated. If the left side is true, the program then evaluates `total < limit`. Thus:

| Left side result | Is right side evaluated? | Loop condition result |
| --- | --- | --- |
| False | No | False |
| True | Yes | Equals right side result |

If the left expression contains a side-effecting operation or can throw an exception, this order is even more important. Here, `values.length` would cause an NPE if `values` is null; the null guard at the start of the method provides a control path proving the loop is only reached when `values != null`.

### 8.2. Path-Sensitive Nullness

At B1:

- True branch: `values == null`, method returns;
- False branch: the condition `values != null` is known along the continuing path.

At B4, B5, and B6, the state on every path reaching these blocks has excluded `values == null`. Therefore, accessing `values.length` and `values[index]` has no risk of NPE from the `values` parameter itself being null, provided the CFG is accurate and `values` is not reassigned.

### 8.3. What If the Null Guard Is Removed?

If we delete:

```java
if (values == null) {
    return 0;
}
```

then the CFG no longer has a branch proving `values != null` before B4. The analyzer can report a possible NPE at `values.length`. This is an example of a small AST change altering dataflow state through the CFG.

## 9. Basic Blocks and Complete Edges

To self-check the diagram, list the edges:

| From | To | Condition / meaning |
| --- | --- | --- |
| B0 | B1 | Entry into null guard |
| B1 | B2 | `values == null` |
| B1 | B3 | `values != null` |
| B2 | B13 | Early return |
| B3 | B4 | Initialization complete |
| B4 | B5 | `index < values.length` |
| B4 | B12 | Left side false, loop ends |
| B5 | B6 | `total < limit` |
| B5 | B12 | Right side false, loop ends |
| B6 | B7 | `current` read |
| B7 | B8 | `current < 0` |
| B7 | B9 | `current >= 0` |
| B8 | B4 | Continue after incrementing index |
| B9 | B12 | `current > 100`, break |
| B9 | B11 | `current <= 100` |
| B11 | B4 | Normal iteration complete |
| B12 | B13 | Return total |

The condition `current >= 0` on the false edge of B7 is the negation of `current < 0` for `int`. The condition `current <= 100` on the false edge of B9 is the negation of `current > 100`. We can use these conditions for range reasoning.

### 9.1. Back Edges

The two edges B8 → B4 and B11 → B4 are back edges because they return to the loop condition. Back edges help identify loops in the CFG. An analysis algorithm may use dominator trees or strongly connected components to detect loop regions.

### 9.2. Exit Edges

The method has two return paths:

- Early return at B2 with value `0`;
- Post-loop return at B12 with value `total`.

A standard CFG may group them into a virtual exit node B13. Virtual exit is not a Java statement; it is a technical node giving analysis algorithms a single common termination point.

### 9.3. Exceptional Edges

A practical CFG may need exceptional edges:

- `values.length` and `values[index]` can throw `NullPointerException` if nullness/bounds are unproven;
- Array access can throw `ArrayIndexOutOfBoundsException` if index is out of range;
- `int` arithmetic does not throw an exception on overflow; it wraps according to Java semantics.

In the basic diagram, we omitted exceptional edges to focus on normal control flow. When checking exception-sensitive rules, these edges must be added to exception handlers or an exceptional exit.

## 10. Checking Array Bounds with the CFG

At the loop header, the program checks:

```java
index < values.length
```

Because `index` is initialized to `0` and only increments by `1`, we can infer along normal control paths:

\[
0 \le index \le values.length
\]

At B6, the loop condition branch already required `index < values.length`, so:

\[
0 \le index < values.length
\]

If we also prove `values != null`, the array access `values[index]` is safe from NPE and out-of-bounds in this method under the stated assumptions.

### 10.1. Why Check Every Return Path?

The loop has two paths back to B4:

1. Negative element branch: increments index then continues;
2. Non-negative and not exceeding 100 branch: adds to total, increments index.

Both increment index exactly once. The break branch does not return to the loop. Therefore, no loop path in this method skips incrementing index before returning to B4.

### 10.2. What If `index++` Is Missing on One Branch?

Suppose the code is changed to:

```java
if (current < 0) {
    continue;
}
```

then upon encountering a negative number, `index` does not change. The CFG has a back edge from the negative branch returning to B4 without a new definition for `index`. The method can loop infinitely on the same element. An analyzer can detect a non-progress loop if it has a suitable rule.

### 10.3. What If `index` Is Incremented Twice?

If the negative branch accidentally increments `index` twice, the method skips the next element. Bounds may still be safe, but behavior changes. The CFG together with reaching definitions shows the number of updates before each back edge.

## 11. Dataflow on the CFG: Definitions and Uses

The AST tells us which node is an assignment; the symbol table tells us which symbol it writes; the CFG tells us which nodes can run before/after it. Combining all three enables dataflow analysis.

### 11.1. Definitions

A definition is an operation that creates or updates a symbol's value:

| Definition | Symbol written |
| --- | --- |
| `total = 0` | total |
| `index = 0` | index |
| `current = values[index]` | current |
| `index++` in negative branch | index |
| `total += current` | total |
| `index++` in normal branch | index |

### 11.2. Uses

A use is a place where a symbol's value is read:

| Use | Symbols read |
| --- | --- |
| Null check | values |
| `index < values.length` | index, values |
| `total < limit` | total, limit |
| `values[index]` | values, index |
| `current < 0` | current |
| `current > 100` | current |
| `total += current` | total, current |
| `return total` | total |

A compound assignment both reads and writes the same symbol. If an analyzer only marks `total += current` as a write and forgets the read of `total`, dataflow facts will be incomplete.

### 11.3. Reaching Definitions

Reaching definitions asks: at a given point, which definitions could be the most recent definition of a variable along paths reaching that point?

At `return total`, the value of `total` can come from:

- The initial definition `total = 0` if the loop does not execute;
- One of the `total += current` executions along a loop path.

The initial definition can still reach the return if no iteration adds a value. Each new addition kills the old definition of `total` on that path and creates a new definition.

### 11.4. Live Variables

A variable is live at a point if its current value may be read on some future path before being overwritten. For example:

- `current` is no longer needed after the loop body finishes; each iteration redeclares and reassigns it.
- `total` must be live across the back edge because the next loop condition and the return both read it.
- `index` must be live across the back edge because the loop condition and array access read it.

Liveness can support register allocation, dead-store detection, and several compiler optimizations/analyses.

## 12. Simple Abstract State for the Method

We can attach an abstract state at each CFG node. For example, instead of storing all runtime values, store facts:

```text
values: NULL | NON_NULL | UNKNOWN
index: [lower, upper]
total: [lower, upper]
current: [lower, upper]
```

This is an illustrative abstract domain. A real analyzer might use an interval domain, constant propagation, nullness lattice, symbolic constraints, or a combination of domains.

### 12.1. State After the Null Guard

On the false branch of B1:

```text
values = NON_NULL
limit = UNKNOWN int
```

After initialization B3:

```text
total = 0
index = 0
values = NON_NULL
```

Inside the loop body after both true conditions:

```text
0 <= index < values.length
total < limit
values = NON_NULL
```

After the B7 false branch:

```text
current >= 0
```

After the B9 false branch:

```text
0 <= current <= 100
```

These facts hold only along their respective paths. You must not take a fact from one branch and apply it to all branches after a merge without joining abstract states.

### 12.2. Join at the Loop Header

At B4, state arrives from:

- First entry after B3;
- Negative branch after B8;
- Normal branch after B11.

States are joined to form a general state at the loop header. Across iterations, the analysis must find a fixed point. If the domain is infinite or converges slowly, the analyzer may use widening/limits; in return, some precision may be lost.

### 12.3. Why Might an Analyzer Report MAYBE?

If two branches merge, one knowing a variable is non-null and the other knowing it is null, the merged state may be `MAYBE_NULL`. In the current method, the null guard eliminates null before the loop so the state of `values` remains non-null. If there were a path reassigning `values` in the loop or calling a method with unmodeled side effects, the conclusion could differ.

## 13. Constructing the CFG Step by Step

When drawing a CFG by hand, use this procedure to avoid missing edges:

1. Mark entry and all returns/throws/exits.
2. Find branching conditions: `if`, `while`, `for`, `switch`, conditional expressions, and short-circuit operators.
3. Split blocks at points with multiple successors or multiple predecessors.
4. Connect true/false edges per Java semantics.
5. Connect loop back edges.
6. Route `break`/`continue` to the nearest enclosing loop or target label.
7. If exception analysis is needed, add exceptional edges.
8. Verify every executable statement lies in a reachable block or is explained as unreachable.

### 13.1. Hand Walkthrough for This Method

**Step 1 — Entry and null guard**

- Create B0 as entry.
- Create B1 for `values == null`.
- True goes to B2 (`return 0`), then Exit.
- False goes to B3 (initialization).

**Step 2 — Loop condition**

- Create B4 for `index < values.length`.
- False goes to B12 (`return total`).
- True goes to B5 for `total < limit`.
- False also goes to B12.
- True goes to B6 (read array element).

**Step 3 — Two branches inside the loop**

- B6 goes to B7 (`current < 0`).
- True goes to B8 (`index++`), then back edge to B4.
- False goes to B9 (`current > 100`).
- True of B9 is `break`, goes to B12.
- False goes to B11 (add to total and increment index), then back edge to B4.

**Step 4 — Exit**

- Both B2 and B12 connect to virtual exit B13.
- No edge leads from a return back into the loop.

### 13.2. Statement-by-Statement Check

Re-read the source from top to bottom and mark blocks:

| Statement | Block | Has successors? |
| --- | --- | --- |
| `if (values == null)` | B1 | Has true/false |
| `return 0` | B2 | Only to exit |
| `total = 0; index = 0` | B3 | To loop condition |
| `while condition` | B4/B5 | Has exit/body |
| `current = values[index]` | B6 | To first if |
| `if (current < 0)` | B7 | Has true/false |
| `index++; continue` | B8 | Only back to loop header |
| `if (current > 100)` | B9 | Has break/normal |
| `break` | B10 (conceptual) | To statement after loop |
| `total += current; index++` | B11 | Back to loop header |
| `return total` | B12 | Only to exit |

### 13.3. Completeness Check via Paths

Try tracing the scenarios:

1. Null array: B0 → B1 true → B2 → Exit.
2. Empty array: B0 → B1 false → B3 → B4 false → B12 → Exit.
3. Zero limit: B0 → B1 false → B3 → B4 true (if array non-empty) → B5 false → B12.
4. Negative element: B6 → B7 true → B8 → B4.
5. Element in [0, 100]: B6 → B7 false → B9 false → B11 → B4.
6. Element greater than 100: B6 → B7 false → B9 true → B12.

If a scenario cannot be traced along edges, the CFG is missing or misconnecting an edge.

## 14. Common Mistakes When Drawing AST, Symbol Table, and CFG

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| Treating every line as one AST node | One line can contain multiple expression nodes | Separate statements and expressions by structure |
| Collapsing all names into one string | Fails to distinguish declarations and bindings | Assign a symbol ID to each declaration |
| Using one name → type map for the whole method | Does not model nested scopes/shadowing | Record scope and declaration identity |
| Forgetting short-circuit | Right-hand side might not be evaluated | Separate decision nodes in evaluation order |
| Connecting `continue` to statement after `if` | `continue` skips the rest of the body | Connect to loop continuation/header |
| Connecting `break` to loop condition | `break` exits the loop | Connect to the statement after the loop |
| Connecting `return` to shared exit as a normal successor | `return` does not continue to following statements | Use a terminal edge to virtual exit |
| Forgetting the back edge | Loses loop, breaks dataflow fixed point | Add edge returning to loop header |
| Treating array length as a method call | Does not reflect array length semantics | Represent array length access appropriately |
| Assuming `total` always increases | `int` overflow can wrap to negative values | Use an overflow-aware domain or be cautious |
| Treating absence of findings as proof of safety | Analyzer may lack scope/model or time out | Check diagnostics and scan completeness |
| Omitting exceptional edges in exception rules | Loses throw/handler paths | Add exceptional control flow |

### 14.1. Key Distinctions

- `values.length` is an array length access; it is not a `length()` method call as on some collection/string APIs.
- `values[index]` is an array access; it reads both the array reference and the index and can raise exceptions.
- `total += current` is a compound assignment; it reads `total` before writing the result.
- `index++` has post-increment semantics; in a standalone statement, the expression value is unused yet the variable is still read and written.
- `continue` and `break` can take labels in Java; this lesson uses unlabeled forms whose target is the nearest enclosing loop.

## 15. Inspecting AST and Symbols with the Java Compiler Tree API

When you want to inspect a real AST, you can use the public JDK APIs in the `jdk.compiler` module:

- `com.sun.source.tree` provides interfaces for AST node types;
- `com.sun.source.util.JavacTask` lets you parse/analyze compilation units;
- `TreePathScanner` traverses the tree while tracking the path to the current node;
- `Trees` provides semantic utilities;
- `Element` and `TypeMirror` describe symbols and types after semantic analysis.

### 15.1. General Approach

General workflow:

1. Obtain `JavaCompiler` via `ToolProvider.getSystemJavaCompiler()`.
2. Provide source files and appropriate compiler options.
3. Call `JavacTask.parse()` to create compilation unit trees.
4. Call `JavacTask.analyze()` to perform semantic analysis.
5. Obtain `Trees.instance(task)`.
6. Use `TreePathScanner` to visit `MethodTree`, `VariableTree`, `IfTree`, `WhileLoopTree`, and expression nodes.
7. At each node, get the current `TreePath` and call `Trees.getElement(path)` or `Trees.getTypeMirror(path)` as appropriate.

### 15.2. Conceptual Visitor Example

The snippet below illustrates retrieving the symbol/type of variable declarations. This is the core of a small analysis program; creating the compiler task and printing diagnostics are omitted:

```java
import com.sun.source.tree.VariableTree;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import javax.lang.model.element.Element;

final class VariableSymbolScanner
        extends TreePathScanner<Void, Void> {

    private final Trees trees;

    VariableSymbolScanner(Trees trees) {
        this.trees = trees;
    }

    @Override
    public Void visitVariable(VariableTree node, Void unused) {
        Element symbol = trees.getElement(getCurrentPath());
        String type = symbol == null
                ? "<unresolved>"
                : symbol.asType().toString();

        System.out.println(
                node.getName() + " : " + type);

        return super.visitVariable(node, unused);
    }
}
```

On the sample method, the visitor can see parameters and local declarations. To distinguish symbols by scope, do not store only name/type; keep `Element` identity or generate stable symbol IDs in your pass.

### 15.3. Limitations of the Tree API

`Trees` helps read the AST and semantic bindings, but **does not itself provide a complete CFG for every analysis**. You need a separate control-flow builder or an analyzer/framework with a CFG model. In addition:

- Proper classpath/module path is needed to resolve external types;
- Annotation processing may need to be disabled or configured separately in fixtures;
- Generated sources must be included in the compilation;
- The JDK parser/compiler must support the source level being analyzed;
- Diagnostic/error recovery can produce incomplete trees if the source has errors.

### 15.4. Do Not Hard-Code Node Implementation Names

Use interfaces such as `IfTree`, `WhileLoopTree`, `MethodTree` when working with the Tree API. Avoid depending on internal `javac` implementation class names; they can change across JDK releases.

## 16. Relating Source AST to Bytecode

The compiler lowers the source AST into bytecode. One source statement can become multiple bytecode instructions; multiple source constructs can lower to the same bytecode pattern.

For example:

```java
total += current;
index++;
```

can become a sequence of load, arithmetic, and store instructions. Array access may use opcodes like `iaload`; int addition may use `iadd`; writing a local may use `istore`. Exact opcodes depend on the compiler's bytecode shape.

### 16.1. Source CFG and Bytecode CFG

A source CFG usually maps cleanly to statements and line numbers. A bytecode CFG uses instruction offsets and branch targets. When the compiler emits synthetic instructions, source and bytecode graphs do not always map one-to-one.

### 16.2. A Local Variable Slot Is Not a Symbol ID

A bytecode local variable slot is a storage location for a local value in a frame. One slot can be reused for local variables with non-overlapping lifetimes. Therefore:

- A symbol ID identifies a declaration;
- A local slot identifies a storage position in the bytecode frame at a point in time;
- Names in debug information may be absent if the compiler did not retain debug metadata.

### 16.3. Using `javap` to Inspect Bytecode

After compiling the sample class:

```bash
javac -g Example.java
javap -c -l -p Example
```

- `-c` prints bytecode instructions;
- `-l` prints line number/local variable tables when present;
- `-p` displays non-public members as well.

This output is useful for linking source lines to instruction offsets, but does not replace a source AST or CFG builder.

## 17. Guided Practice

### Step 1 — Copy the method and mark declarations

Underline:

- Method declaration;
- Two parameters;
- Two locals in method scope;
- One local in the loop body.

### Step 2 — Assign symbol IDs

Use the convention:

```text
M1 = method
P1, P2 = parameters
L1, L2, L3 = local variables
```

Do not use the variable name as the unique ID. If another local named `current` is added in a different block, it will be a different symbol.

### Step 3 — Draw the statement-level AST

Include:

- Null-guard `if` and `return`;
- Variable declarations;
- `while` condition/body;
- Two `if` statements in the body;
- Increment, `continue`, `break`;
- Compound assignment and final return.

### Step 4 — Split the loop condition

Draw two decision nodes for `index < values.length` and `total < limit`. Attach true/false edges.

### Step 5 — Connect loop control

- Negative path: increment → continue → loop header;
- Normal path: add → increment → loop header;
- Upper-bound path: break → statement after loop.

### Step 6 — Check paths

Run the six scenarios from Section 13.3 on your diagram. Each scenario must have a path from Entry to Exit.

### Step 7 — Add dataflow facts

Record:

- After null guard false: `values = NON_NULL`;
- After initialization: `total = 0`, `index = 0`;
- Inside body: `0 <= index < values.length`;
- After negative check false: `current >= 0`;
- After upper-bound check false: `current <= 100`.

### Step 8 — Check assumptions

Mark which conclusions depend on:

- Source code not reassigning `values`;
- Loop incrementing `index` on every back-edge path;
- Analyzer having complete CFG edges;
- Not ignoring integer overflow when analyzing the range of `total`.

## 18. Conclusions an Analyzer Can Draw

| Rule / analysis | Evidence from AST/symbol/CFG | Possible conclusion |
| --- | --- | --- |
| Null dereference | Null guard and false edge before array access | `values` is non-null inside the loop |
| Array bounds | Initialization `index=0`, loop condition, increments | `values[index]` is within bounds on the normal path |
| Dead code | CFG reachability | Statements with no incoming path may be unreachable |
| Reaching definitions | Definitions of total/index/current and CFG edges | Determines which values can reach return |
| Taint/dataflow | Parameter symbols and propagation nodes | Tracks data from source to sink if a sink model exists |
| Loop analysis | Back edges and state join | Computes fixed point/invariants |
| Unused variable | Symbol table and use sites | Detects unread declarations |
| Constant/range | Conditions and assignments | Infers range of `current` along branches |

No conclusion rests solely on a rule name. The analyzer needs proper models and scope; the report must state whether analysis completed.

### 18.1. A Warning Can Be a False Positive If Path Correlation Is Lost

In this method, `current` is read from an array element and then checked twice. If an analyzer merges states too early, it can lose correlation:

- The `current < 0` branch already executed `continue`;
- The branch reaching `current > 100` receives only `current >= 0` values.

If the analyzer does not retain path facts, some range conclusions may be less precise. This does not mean every analyzer must track full path-sensitive state; sensitivity is a precision/cost trade-off.

### 18.2. A Warning Does Not Guarantee a Runtime Bug

Static analysis reasons over models and assumptions. A finding may be:

- A true defect with a feasible path;
- A false positive due to missing contracts/models;
- A potential warning because the analyzer could not prove safety;
- Limited by unsupported syntax, missing classpath, or timeout.

Reading a finding must be accompanied by trace, source context, rule semantics, and scan diagnostics.

## 19. Self-Practice Exercises with Answers

### Exercise 1. Count parameters and local variables

How many parameters and how many local variables are in the sample method?

**Answer:** There are 2 parameters (`values`, `limit`) and 3 local variables (`total`, `index`, `current`). The method name and return type are not local variables.

### Exercise 2. Determine the scope of `current`

Can `current` be used in the `return total` statement after the loop?

**Answer:** No. `current` is declared inside the `while` body block, so its scope ends at that block's closing brace. To use its value after the loop, declare the variable in an outer scope and assign it in the loop.

### Exercise 3. Distinguish symbol and identifier

Are the two occurrences of the name `total` in the loop condition and the return statement two separate symbols?

**Answer:** No. Both identifier occurrences bind to the same local variable symbol L1. Each occurrence is a different use site.

### Exercise 4. AST node for array access

What are the main components in `values[index]`?

**Answer:** An `ArrayAccess` node with array expression identifier `values` and index expression identifier `index`. Semantic checks also need the array type, index type, and bindings of both.

### Exercise 5. AST node for compound assignment

Does `total += current` only write `total`, or also read it?

**Answer:** It reads the old value of `total`, reads `current`, adds them per `int` semantics, and writes the new value to `total`. It is a read-modify-write.

### Exercise 6. Short-circuit branch

If `index < values.length` is false, is `total < limit` evaluated?

**Answer:** No. The `&&` operator short-circuits; the right-hand side is evaluated only when the left-hand side is true. The CFG needs a false edge from the first decision to the loop exit.

### Exercise 7. Nullness at array access

What proves `values` is non-null at `values[index]`?

**Answer:** The path reaching the loop goes through the false branch of `values == null`. There is no reassignment of `values` in the method, so the non-null fact remains valid along that path.

### Exercise 8. `continue` edge

Where must `continue` in the negative-current branch go?

**Answer:** To the loop condition/header, after executing `index++`. It skips checking `current > 100` and adding to `total` in the current iteration.

### Exercise 9. `break` edge

Where does `break` in the `current > 100` branch go?

**Answer:** To the statement immediately after `while`, namely `return total`. It does not return to the loop condition.

### Exercise 10. Path with an empty array

If `values.length == 0`, which blocks does the method traverse after initialization?

**Answer:** B3 → B4; the condition `0 < 0` is false, so it goes to B12 and returns `total` equal to `0`. It does not enter the body.

### Exercise 11. Zero limit

If the array has elements but `limit == 0`, does the loop run?

**Answer:** No. After initialization, `total` is `0` and `0 < 0` is false. The left-hand condition may be true, yet the right-hand side is false, so the loop body does not execute.

### Exercise 12. Does the sum never exceed `limit`?

With `values = [60, 70]` and `limit = 100`, what can the result be?

**Answer:** It can be `130`. Before the second iteration, `total = 60` is still less than `100`; the element `70` is added before the loop condition is checked again. The method does not cap the final sum at `100`.

### Exercise 13. Which definitions reach `return`?

Which definitions of `total` can reach B12?

**Answer:** The initial definition `total = 0` if the loop performs no addition; or a definition from `total += current` in an executed iteration. Each compound assignment replaces the previous definition along the corresponding path.

### Exercise 14. Missing index increment

If `index++` is removed before `continue` in the negative-current branch, what is the risk?

**Answer:** The CFG returns to the loop header with the same `index`. If the element at that position remains negative, the method loops infinitely. This is a lack-of-progress defect in the loop.

### Exercise 15. Array bounds

At `values[index]`, which facts help prove the index is valid?

**Answer:** `index` starts at `0`; every back-edge path increments `index` once; the loop body is entered only when `index < values.length`. Combined with the invariant `index >= 0`, we get `0 <= index < values.length`.

### Exercise 16. Integer overflow

Can we assert that `total` always increases after `total += current`?

**Answer:** No. `int` is a 32-bit integer with wraparound per Java; adding a positive number near `Integer.MAX_VALUE` can produce a negative number. Range analysis must model overflow or degrade precision when it cannot be proven.

### Exercise 17. Must the `break` node be separated?

In the CFG, can the true edge of `current > 100` connect directly to `return total`?

**Answer:** Yes. A separate break node is a presentation choice for readability. The CFG must still accurately reflect the loop-exit edge; not every implementation is required to create a basic block containing only `break`.

### Exercise 18. Symbol table missing scope

Is a table storing only `current -> int` without declaration scope sufficient?

**Answer:** No. It does not indicate which block the variable was declared in, where it can be referenced, or whether it is shadowed by another declaration. Declaration identity and scope information are required.

### Exercise 19. Source AST and bytecode slot

Must local variable `index` always reside in the exact same bytecode slot across all compiler versions?

**Answer:** No. Slot assignment is an implementation detail of the compiler and method frame; slots can be reused. Symbol identity is not the same as a local-variable slot.

### Exercise 20. Distinguishing a clean scan from an incomplete scan

The analyzer reports no findings, but logs show missing classpath and one timed-out module. Can we conclude the method is safe?

**Answer:** No. The result is incomplete or has limitations. You must resolve missing classpath/timeouts, verify scope, and read diagnostics before treating the absence of findings as evidence.

## 20. Self-Assessment Checklist for Your Diagrams

### AST

- [ ] Includes method declaration, return type, name, and parameters?
- [ ] Includes all statement nodes: `if`, `while`, declaration, assignment, `continue`, `break`, `return`?
- [ ] Key expressions are decomposed: binary operators, array length, array access, increment, compound assignment?
- [ ] Does not confuse AST with CFG or list every line as one node?

### Symbol Table

- [ ] Has separate symbols for method, parameters, and each local declaration?
- [ ] Has accurate types and scopes for each symbol?
- [ ] Distinguishes declarations from identifier use sites?
- [ ] Records reads/writes, including read-modify-write?
- [ ] Does not overlook shadowing and nested block scopes?

### CFG

- [ ] Has entry, exit, and early return?
- [ ] All true/false conditions have complete edges?
- [ ] Short-circuit operators are split in evaluation order?
- [ ] Includes loop back edges?
- [ ] `continue` returns to loop continuation/header?
- [ ] `break` goes to the statement after the loop?
- [ ] `return` terminates the method?
- [ ] Explicitly notes whether exceptional edges are omitted or modeled?

### Dataflow

- [ ] Identifies definitions and uses of variables?
- [ ] Checks facts per path before joining?
- [ ] Accounts for loop fixed points?
- [ ] Range reasoning considers integer overflow?
- [ ] Does not treat timeouts/unsupported analyses as "no bugs"?

## 21. Summary

1. **AST** describes syntactic structure; keep the nodes needed for declarations, expressions, conditions, and control statements.
2. **Symbol table** links identifier occurrences to declaration symbols, types, and scopes; symbol identity differs from runtime value and bytecode slot.
3. **CFG** describes control paths using basic blocks and directed edges; it must represent branches, short-circuiting, loop back edges, `continue`, `break`, and `return`.
4. **Dataflow** combines definitions/uses with the CFG to infer values that can reach a point.
5. Nullness and array-bounds conclusions depend on facts along the exact path; at merges, abstract states must be joined.
6. Loop analysis requires a fixed point; range analysis must understand Java integer semantics, including overflow.
7. The Java Compiler Tree API helps traverse the AST and resolve symbols, yet a CFG typically requires a separate pass or analysis framework.
8. Source CFGs and bytecode CFGs can differ in shape; a local variable slot is not a symbol identity.
9. A finding must be read together with evidence, rule semantics, source context, and scan completeness.

**Conclusion:** Drawing the AST, symbol table, and CFG for a small method by hand is a direct way to understand how an analyzer turns Java source into an analyzable model. When the three representations are properly connected—AST defining structure, symbol table defining bindings, CFG defining execution paths—you have the foundation to trace dataflow, check nullness/array bounds, explain warnings, and recognize the limits of static analysis results.
