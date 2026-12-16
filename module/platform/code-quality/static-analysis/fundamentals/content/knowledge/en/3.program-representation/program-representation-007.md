# Intermediate Representation (IR) and the Purpose of Normalizing Operations

In Java static analysis, tools do not necessarily reason directly over individual characters of source code. Instead, they often transform source code or bytecode into an **Intermediate Representation** (**IR**) to make explicit the operations, values, and execution paths that checking rules need to observe.

IR is a key part of the **Program Representation** chapter: it explains the bridge between the Java syntax developers write and models such as control-flow graphs (CFGs), data-flow analysis, abstract interpretation, or untrusted-data detection (*taint analysis*). This lesson focuses on why **normalizing operations** is necessary and how to read common IR forms; it does not require building a full compiler.

After this lesson, you can:

- Explain what IR is and why ASTs and bytecode are not always convenient for every static analysis rule.
- Read **three-address code**, **basic block**, and **SSA** (*Static Single Assignment*) representations.
- Lower a branching Java snippet into simple operations and understand the role of `φ` (*phi*) nodes.
- Recognize semantics that must be preserved during normalization: evaluation order, side effects, short-circuiting, exceptions, and numeric types.
- Understand how IR helps tools detect bugs, verify API contracts, and map warnings back to the right source lines.

## 1. What is IR and where does it sit in the analysis pipeline?

**IR is a data structure describing a program in a form suited for one or more subsequent processing steps.** It may be a simple list of instructions, a graph of blocks, a type-annotated structure, or a static single-assignment form. There is no single universal IR format used across all compilers or static analyzers.

A typical workflow when analyzing source code:

```mermaid
flowchart LR
    A[Java source code] --> B[Syntactic and type analysis]
    B --> C[AST or typed tree]
    C --> D[Lowering and normalization]
    D --> E[IR and CFG]
    E --> F[Dataflow / abstract interpretation]
    F --> G[Warnings and source locations]
```

Another tool may start from bytecode:

```mermaid
flowchart LR
    A[.class file / JVM bytecode] --> B[Decode instructions and type info]
    B --> C[Build CFG and convert stack to intermediate values]
    C --> D[Analysis IR]
    D --> E[Bug / security detection rules]
```

Both diagrams are **conceptual models**, not mandatory step-by-step orders for every tool. Some syntactic rules run directly on the AST; some bytecode analyses run directly on JVM instructions; one system may maintain multiple IR forms across different stages.

### Comparing representations

| Representation | Prominent information | Advantages | Points to note |
| --- | --- | --- | --- |
| **Source code** | Author-written syntax, variable names, comments | Easy to relate to intent and warning lines | Many ways of writing can express the same behavior |
| **AST** (*Abstract Syntax Tree*) | Structure of expressions, statements, operators | Good for syntax rules, type checks, style conventions | Jumps, intermediate values, and exception paths may remain implicit |
| **JVM bytecode** | VM instructions, operand stack, local slots | Analyzes compiled classes, including many libraries | Source names and structures may be lost/transformed; stack-based operations |
| **Instruction-level IR** | Small operations and temporary variables | Convenient for tracking values, assignments, and calls | Must specify how side effects and exceptions are represented |
| **CFG/SSA** | Control paths, defined and used values | Suited for dataflow, branch reasoning, optimizations | Requires accurate models for memory, loops, aliasing, and calls |

IR is not automatically "more detailed" than every other representation. IR is **purpose-built**: some forms stay close to source syntax for understandable diagnostics, some lower toward machine-like operations for flow analysis, and some are tailored to verifying a specific property.

## 2. Why normalize operations?

Java provides many concise constructs: ternary operators, `&&`, `||`, `++`, `+=`, nested expressions, calls inside expressions, enhanced loops, and `try-with-resources`. To human readers, they are convenient; to an algorithm asking "where did this value come from?" or "which branch can reach this call?", converting them into a simple set of operations enables consistent handling.

**Normalization** may include the following steps:

| Source construct | Possible IR form | Analysis purpose |
| --- | --- | --- |
| `result = (a + b) * c` | `t1 = a + b; t2 = t1 * c; result = t2` | Clear definition points for each operation and temporary value |
| `if (condition) ... else ...` | Conditional jump + blocks + merge edges | Construct CFG and analyze per path |
| `a != null && a.isReady()` | Null check; call `isReady()` only on the remaining branch | Preserve short-circuit evaluation, infer nullability |
| `x = object.field` | Field-read operation with base object | Track heap state and reference relationships |
| `foo(bar())` | Separate calls in evaluation order | Track exceptions, side effects, and data sources |
| `try`/`catch`/`finally` | Exception edges and mandatory control paths | Find exit paths missing resource cleanup |

**Important:** the IR lines below are *explanatory pseudocode*, not compilable Java syntax or a fixed format of any specific tool. Transformations must preserve Java semantics at the level required for analysis; do not arbitrarily reorder calls or turn short-circuit branches into unconditional evaluation.

### 2.1. Splitting expressions into small operations

Java code:

```java
int total = (price + shipping) * quantity;
```

Simple three-address IR:

```text
t1 = price + shipping
t2 = t1 * quantity
total = t2
```

Each statement performs one primary operation, and the creation points of `t1` and `t2` are explicit. The name **three-address code** comes from instructions typically having one destination and up to two source operands; not every IR instruction is forced to have exactly three addresses.

Value-range analysis can propagate state through each instruction: from the value ranges of `price` and `shipping` to `t1`, then combining with `quantity` to infer `t2`. If the goal is warning about Java integer overflow, the analyzer must apply rules matching Java's 32-bit `int`, rather than assuming unbounded mathematical integers.

### 2.2. Making short-circuit conditions explicit

```java
static boolean eligible(Account account) {
    return account != null && account.isActive();
}
```

With `&&`, Java evaluates `account.isActive()` only if `account != null` is `true`. Block-based IR can express this as:

```text
B0:
    t0 = (account != null)
    if t0 goto B1 else B_false

B1:
    t1 = invoke account.isActive()
    if t1 goto B_true else B_false

B_true:
    return true

B_false:
    return false
```

If a tool instead modeled this as `t0 = (account != null); t1 = account.isActive(); return t0 && t1`, it would fabricate a path calling `isActive()` when `account == null`. Such flawed modeling can produce **false positives** for null dereference, and more importantly misrepresents actual behavior.

### 2.3. Making evaluation order and side effects explicit

```java
int result = nextId() + computePrice();
```

In Java, operands are evaluated left to right. If `nextId()` or `computePrice()` mutates state, that order can affect the result. An appropriate representation is:

```text
t0 = invoke nextId()
t1 = invoke computePrice()
t2 = t0 + t1
result = t2
```

Do not arbitrarily swap the two calls just because adding two already-computed numbers is commutative. Similarly, `x++` evaluates to the **old value** of `x` while updating `x` afterward; `++x` yields the new value. IR must preserve this accurately if used to reason about behavior.

## 3. End-to-end example: from Java to three-address IR and CFG

Consider the following method:

```java
static int adjustedScore(int raw) {
    int normalized;
    if (raw < 0) {
        normalized = 0;
    } else {
        normalized = raw;
    }
    return normalized * 2;
}
```

An algorithm wants to know which values `normalized` can hold at the multiplication. Java's `if` construct can be lowered into **basic blocks**: straight-line sequences of instructions with no mid-block entry branches and no branching before the block ends.

```text
B0 (entry):
    t0 = raw < 0
    if t0 goto B1 else B2

B1 (negative):
    normalized = 0
    goto B3

B2 (nonnegative):
    normalized = raw
    goto B3

B3 (join):
    t1 = normalized * 2
    return t1
```

Corresponding control-flow graph:

```mermaid
flowchart TD
    B0["B0: raw < 0 ?"] -->|True| B1["B1: normalized = 0"]
    B0 -->|False| B2["B2: normalized = raw"]
    B1 --> B3["B3: return normalized * 2"]
    B2 --> B3
```

**Edges** in a CFG represent possible control transfers between blocks. Block `B3` has two predecessors (`B1` and `B2`), so analysis at `B3` must combine information arriving from both paths. A CFG may add exception edges when operations inside a block can throw exceptions and the tool accounts for them.

From the example, IR normalizes three things:

1. The condition `raw < 0` becomes an explicit operation and branch.
2. The two assignments to `normalized` happen on **two distinct paths**.
3. The use of `normalized` sits at a merge point; the tool has a clean basis to aggregate values reaching there.

Making paths explicit helps detect missing initialization on a branch, unreachable paths, or unsafe operations. For Java local variables, the compiler already enforces certain *definite assignment* checks; extended static analysis becomes valuable when data flows through fields, calls, or more complex relationships.

## 4. SSA: each value is defined once

In **Static Single Assignment (SSA)** form, each versioned variable name is assigned exactly once in the IR. If source code assigns `normalized` on both branches, SSA produces distinct versions and a merge operation.

```text
B0:
    raw0 = parameter(raw)
    cond0 = raw0 < 0
    if cond0 goto B1 else B2

B1:
    normalized1 = 0
    goto B3

B2:
    normalized2 = raw0
    goto B3

B3:
    normalized3 = φ(B1: normalized1, B2: normalized2)
    result0 = normalized3 * 2
    return result0
```

`φ` (*phi*) at the start of `B3` means: if control arrives from `B1`, use `normalized1`; if from `B2`, use `normalized2`. It is a **concept for merging definitions along CFG edges**, not a `phi(...)` function call in Java code. In some IR designs, *block parameters* or alternative naming conventions replace phi syntax while expressing the same idea.

| Aspect | IR with repeated assignments | SSA |
| --- | --- | --- |
| Assignments in two branches | `normalized = 0` or `normalized = raw` | `normalized1`, `normalized2` defined separately |
| Value at branch merge point | Must trace backward to reaching assignments | `normalized3 = φ(...)` explicitly lists value sources |
| Locating where a value is created | Multiple assignments may share the same name | Each SSA name has a single definition site |
| Best suited for | Many classic data-flow algorithms | Building definition–use chains and scalar optimizations/reasoning |

**Distinguish two kinds of "merging":** `φ` in SSA selects *the concrete value according to the predecessor edge*; the *join* operator in abstract interpretation combines *approximate information* of abstract states. A dataflow analyzer can operate without SSA, and having SSA does not automatically provide nullability or taint analysis.

In particular, SSA for local variables **does not mean** the entire heap state is written only once. For example, `order.status = "PAID"` mutates object state, and two references can point to the same object. Analyzing heap mutations requires field load/store models, aliasing, and sometimes memory SSA or dedicated abstract memory states.

## 5. JVM bytecode and the need to lower into easy-to-reason IR

JVM bytecode operates primarily via an **operand stack**: instructions push values onto the stack, pop values to compute, invoke methods, or return. This suits the virtual machine, whereas algorithms tracing value provenance usually find temporary-variable IR more intuitive.

Java example:

```java
static int increment(int x) {
    return x + 1;
}
```

Conceptual bytecode (illustrative for a `static` method with `x` in slot 0):

```text
iload_0     // Push int from local slot 0 onto the operand stack
iconst_1    // Push constant 1 onto the stack
iadd        // Pop two ints from the stack, add under JVM int semantics
ireturn     // Return the int at the top of the stack
```

A corresponding temporary-variable IR:

```text
t0 = x + 1
return t0
```

A bytecode analyzer can build *definition–use* relationships: `t0` is produced from parameter `x` and constant `1`; `return` uses `t0`. On complex code, tools must handle stack merges at control branches, exception tables, call dispatch, and type validity.

**Do not treat bytecode as an exact copy of source code.** Compilation can insert synthetic instructions, turn expressions into branches, apply generic *type erasure*, and lower constructs like lambdas. Local variable names or source line info depend on compilation metadata. Consequently, warnings on bytecode may point to less obvious source locations when mapping info is missing.

Analyzing `.class` files also does not guarantee a tool understands all runtime behavior: reflection, `invokedynamic`, native code, unmodeled libraries, or dynamic class loading can make interprocedural reasoning difficult.

## 6. How does IR serve data-flow analysis and abstract interpretation?

After representing a program with blocks and operations, an analyzer can update an **abstract state** at each point. For instance, to find invocations on potentially `null` values, a simple nullability domain has three states:

| Abstract state | Meaning |
| --- | --- |
| `NULL` | Value is definitely null on the path under consideration |
| `NON_NULL` | Value is definitely non-null |
| `MAYBE_NULL` | May be null or non-null, or not yet sufficiently known |

Consider:

```java
static int safeLength(String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
```

CFG-style IR:

```text
B0:
    c0 = text == null
    if c0 goto B_null else B_present

B_null:
    return 0

B_present:
    t0 = invoke text.length()
    return t0
```

Suppose before `B0`, `text` is `MAYBE_NULL`. On the edge to `B_null`, the condition lets the analyzer conclude `text == NULL`; that branch returns immediately. On the edge to `B_present`, the analysis refines `text == NON_NULL` before the `length()` call, so it can conclude no null dereference occurs at this site if the condition is modeled properly.

If two paths carrying `NULL` and `NON_NULL` merge before a dereference, the **join** operation typically yields `MAYBE_NULL`:

```text
NULL ⊔ NON_NULL = MAYBE_NULL
```

That is why explicit CFG structure and condition operations support more accurate analysis than merely scanning lines for `.length()`.

Algorithmically, many analyses assign entry/exit states to each block, apply **transfer functions** for instructions, and propagate states across CFG edges iteratively until nothing significant changes (*fixed point*). In the presence of loops, analyses may require joins or *widening* to guarantee termination. This is the foundational idea; each engine differs in abstract domains, algorithms, and bounds.

### IR and untrusted-data (taint) analysis

Explicit operations help taint analysis follow values through assignments, expressions, calls, and return results:

```java
String name = request.getParameter("name");
String command = "process " + name;
new ProcessBuilder("sh", "-c", command).start(); // Shell interprets command string.
```

Simplified IR:

```text
t0 = invoke request.getParameter("name")  // source
t1 = concat("process ", t0)                // propagation
invoke ProcessBuilder("sh", "-c", t1).start() // sink
```

If a tool has matching models for the Servlet API, string concatenation, and invoking a POSIX shell interpreter via `sh -c`, it can report the path from source to sink. However, merely normalizing into IR does **not automatically** detect vulnerabilities; appropriate rules, API models, and analysis policies are still required. For untrusted data entering OS commands, prefer avoiding passing that data into a shell command altogether: choose a fixed executable, pass data as separate arguments through the appropriate API, and validate values against a contract. Do not assume simple string filtering is sufficient.

## 7. Preserving semantics when lowering representations

Normalizing operations helps because the structure becomes uniform, but losing critical semantics can make analysis results wrong. Common points to check in Java:

| Semantics to preserve | Example risk if mis-modeled | Consequence for analysis |
| --- | --- | --- |
| **Evaluation order** | Reordering two calls with side effects | Wrong data and branch conditions |
| **Short-circuiting** | Always evaluating the right-hand side of `&&` or `||` | False null warnings, missed guard conditions |
| **Exceptions** | Missing edges when `read()`, `parse()`, or API calls throw | Missed exit paths and resource leaks |
| **`finally` and `try-with-resources`** | Omitting cleanup on `return` or `throw` | Wrong resource ownership and release tracking |
| **Overflow, casts** | Treating `int` as unbounded integers or forgetting `long`/`int` conversions | Wrong value-range inference |
| **Heap reads/writes and aliasing** | Treating two references as independent objects | Missed state mutations through aliases |
| **Concurrency and memory** | Ignoring `volatile`, locks, memory ordering, or thread interactions | Invalid conclusions on races/visibility |
| **Dynamic/library calls** | Assuming all call targets are known | False negatives or overly strong claims |

### How exceptions affect resource analysis

```java
static String readLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);
    String line = reader.readLine();
    reader.close();
    return line;
}
```

Even though `reader.close()` is present, `readLine()` can throw `IOException`, skipping the close. An IR used to detect resource leaks must model **exception edges** from `readLine()` exiting the method. A simpler fix expressing intent more clearly:

```java
static String readLine(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
```

Here the language guarantees the closing mechanism via `try-with-resources`. An IR model may lower this to `try/finally` or another cleanup operation; exact representation depends on the compiler/analyzer. Do not assume calling `close()` will always **succeed** or that the underlying resource never fails; the argument here is that the obligation to invoke close is structurally guaranteed.

### Normalization is not the same as optimization

- **Normalization / lowering:** transforms constructs into clearer operations for analysis; the goal is preserving relevant behavior.
- **Optimization:** attempts to transform a program to improve properties like speed or size, within the bounds of preserving semantics.
- **Abstraction:** intentionally discards details unneeded for the analyzed property to yield finite states or tractable computation.

A tool may apply all three, yet they answer different questions. In particular, **abstraction** trades precision in a controlled way: for example, knowing only `MAYBE_NULL` rather than every exact string value.

## 8. How does IR relate to warnings in Java tools?

In theory, rules often attach to **points in the IR**, but developers need to read warnings on **source code lines**. Tools therefore usually store mappings from IR instructions/blocks to tokens, AST nodes, line numbers, or bytecode offsets; for multi-step analyses, warnings may include a sequence of locations proving the issue.

For example, `account != null && account.isActive()`:

1. **Source location:** expression `account.isActive()` in Java code.
2. **IR location:** the call inside a block reachable only when `account != null`.
3. **Analysis conclusion:** on the path entering the call block, `account` is `NON_NULL`; no NPE should be reported for this expression itself.

In the resource example, a leak warning might point to the opening line `Files.newBufferedReader(path)` or an exit point; the real evidence is **a CFG path from opening the resource to exiting the method without guaranteed closure**.

When investigating a warning, ask:

1. Which source location does the warning point to and what operation does it correspond to (call, division, field read, return)?
2. Which branches/conditions can reach that operation?
3. Where was the value created? Which temporaries, assignments, phis, or calls did it pass through?
4. Do exceptions, side effects, heap state, or library calls alter the conclusion?
5. Does the warning reflect a real bug, a missing assumption in the model, or an inconclusive case?

This also underpins identifying **false positives** (the tool warns of a risk that cannot occur under upheld conditions) and **false negatives** (a real bug is not reported). For instance, omitting a null-check edge can create a false positive; omitting a reflective call can sever a data path and cause a false negative. IR alone is not enough: effectiveness depends on IR construction quality, library models, and each rule's algorithm.

When integrating IDEs, builds, or CI, remember analyzers have different entry points. Syntax rules may need only the AST; bytecode analysis needs `.class` files; large-scale data-flow analysis may need classpath, library contracts, and dedicated configuration. Do not assume running `mvn verify` or `gradlew check` enables every kind of analysis automatically; the project must configure tools and wire them into the corresponding pipeline.

## 9. Practice: normalize and check meaning yourself

### Exercise 1: convert a condition into blocks

Given Java code:

```java
static int nonNegativeLength(String text) {
    if (text == null || text.isEmpty()) {
        return 0;
    }
    return text.length();
}
```

Sketch block-based IR and indicate when `text.isEmpty()` is evaluated. Why does a rule that simply scans for `.isEmpty()` without accounting for short-circuiting easily draw the wrong conclusion?

**Reference answer:**

```text
B0:
    c0 = text == null
    if c0 goto B_zero else B_checkEmpty

B_checkEmpty:
    c1 = invoke text.isEmpty()
    if c1 goto B_zero else B_len

B_zero:
    return 0

B_len:
    t0 = invoke text.length()
    return t0
```

`text.isEmpty()` runs only when `text != null`, because `||` evaluates its right-hand side only when the left-hand side is `false`. Without that guarding edge, an analyzer might falsely warn about an NPE. At `B_len`, it can deduce `text != null` and that `text` is non-empty (according to the `String.isEmpty()` model).

### Exercise 2: use SSA to read a merge point

Given Java code:

```java
static int choose(int a, int b, boolean preferA) {
    int chosen = preferA ? a : b;
    return chosen + 1;
}
```

Write SSA IR with two branches and one phi operation. State where `chosen` at the return point can come from.

**Reference answer:**

```text
B0:
    if preferA goto B1 else B2
B1:
    chosen1 = a
    goto B3
B2:
    chosen2 = b
    goto B3
B3:
    chosen3 = φ(B1: chosen1, B2: chosen2)
    result0 = chosen3 + 1
    return result0
```

`chosen3` takes its value from `a` or `b` depending on the control branch. Adding `1` uses `int`, so it can overflow under Java semantics if the chosen value is `Integer.MAX_VALUE`; SSA by itself does not prove the addition is safe.

### Exercise 3: spot the limits of an IR model

An analyzer assumes `readLine()` throws no exceptions and sees `close()` afterward. It concludes no resource leak is possible. Is this conclusion trustworthy?

**Answer:** No. If `readLine()` actually throws an exception, control flow can exit the method before `close()` executes. Missing exception edges in the IR or API model leads to missing real risks. Review exit paths and consider `try-with-resources`.

## 10. Key takeaways

- IR is a **representation for computation and reasoning**, not a fixed language. Tools may use multiple IRs for different goals.
- Normalization makes operations, temporaries, branches, calls, and merge points explicit, simplifying CFG, dataflow, and bug-detection rules.
- Three-address code breaks down complex expressions; CFG describes possible control transfers; SSA provides a single definition per value name and uses phi to join paths.
- SSA phi differs from abstract-state join. A good IR still needs abstract domains, transfer functions, and library models to answer bug or security questions.
- Evaluation order, short-circuiting, exceptions, numeric types, heap/aliasing, and concurrency are semantics that must not be casually dropped.
- When reading a warning, trace **source location → IR operation → control/data paths → rule assumptions** to verify before fixing or suppressing.

**Conclusion:** IR turns diverse Java expressions into a structured operational model, enabling static analysis of source code and bytecode to operate consistently. Understanding why normalization is needed and which semantics must be preserved provides the foundation for deeper study of CFGs, dataflow, abstract interpretation, and warnings in IDEs, builds, and CI.
