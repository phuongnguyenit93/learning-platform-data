# Live Variables (Liveness) and Values Never Read

## Learning Objectives

After this lesson, you will be able to:

- Explain variable **liveness** at a program point and why a written value that is never read can signal a **dead store**.
- Compute **USE**, **DEF**, **IN**, and **OUT** sets on a control-flow graph (CFG) using the two equations of **backward data-flow analysis**.
- Distinguish unused variables, assignments overwritten before being read, values still needed on some branches, and unreachable code.
- Analyze loops by iterating to a **fixed point**, recognizing cases where line-by-line inspection is insufficiently accurate.
- Read Java warnings about unused values while preserving **side effects**, exceptions, and program behavior when fixing them.

This lesson belongs to the **Data Flow** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module covers static analysis of Java source code and bytecode—from control flow, data flow, and abstract interpretation to bug detection, security risks, false positive evaluation, and tool integration into IDE, build, and CI. Liveness is a classic data-flow problem: it answers **"can the current value of a variable still be used before being replaced?"**

## 1. "Live Variable" Is Information About a Value's Future

A variable `v` is **live** at a point `p` if there exists **at least one execution path feasible in the model under consideration** from `p` to a **read of the current value of `v`** along which `v` has not yet been reassigned. If no such path exists, `v` is **dead** at `p`.

Notice three parts of this definition:

1. It is a property **at a specific location**, not a permanent label for the entire variable.
2. It considers the **current value**: after a new assignment, the old value may no longer be needed even if the same variable name continues to be used.
3. In standard *may-liveness* analysis, **just one path that can read the value** suffices for the variable to be considered live; it does not require all paths to read it.

Example:

```java
static int example() {
    int count = 10;   // Writes value 10
    count = 20;       // Overwrites 10 without reading 10
    return count;     // Reads value 20
}
```

Immediately after `count = 10`, the value **10** is no longer needed: all normal paths to `return count` pass through `count = 20`. Immediately after `count = 20`, the value **20** is live because `return` reads it. This is an example of a **dead store** (a write producing a value that is never read).

Because `10` is a literal with no side effects, the snippet above can be simplified to:

```java
static int example() {
    int count = 20;
    return count;
}
```

However, not every write whose result goes unread can have its entire line deleted; we will examine exceptions and side effects later.

### Liveness Does Not Mean "Has Ever Been Read"

```java
int score = 5;
System.out.println(score);
score = 8;
```

The value `5` **was read**, yet after the `println` call and before `score = 8`, it is **no longer live** if there are no remaining reads of that old value. Conversely, before `println`, the value `5` is live. Analysis must evaluate **at the point of interest**, not merely count variable occurrences across the method.

## 2. Three Easily Confused Issues: Unused Variable, Dead Store, Unreachable Code

| Concept | What is the tool suspecting? | Example | Meaning |
|---|---|---|---|
| **Unused variable** | A variable is declared but has no useful reads in the analyzed scope | `int scratch = 2;` then `scratch` is unused | The variable may be removable, or the wrong variable name was used. |
| **Dead store** | An assignment produces a value that no path reads before it is replaced or goes out of scope | `x = 1; x = 2; return x;` | Variable `x` is still used, but the value from the first assignment is not. |
| **Unreachable code** | No valid control path reaches the statement | A statement placed after an unconditional `return` | A reachability issue, distinct from whether a value is read. |

Standalone examples:

```java
static int unusedVariable() {
    int temporary = 123;
    return 7;
}

static int deadStore(boolean flag) {
    int result = 0;
    if (flag) {
        result = 1;
    } else {
        result = 2;
    }
    return result;
}
```

In `unusedVariable()`, variable `temporary` is never read. In `deadStore()`, variable `result` **is read** in `return`, but the initially assigned value **0** is never read because every normal path to `return` reassigns `result`. You must identify **which specific assignment** is the target of the warning.

Not every warning proves a functional bug. A dead store might indicate redundant code, wasted computation, a missing use of a value, or half-edited logic. Classification depends on program intent and context.

## 3. Reading and Writing Variables: USE and DEF

In traditional liveness analysis, we track variables or values represented as variables in an intermediate representation (IR).

- **USE**: the program needs to **read** the variable's current value.
- **DEF**: the program **assigns/defines a new value** for the variable.

For simple statements:

| Statement | USE | DEF | Explanation |
|---|---|---|---|
| `x = 5;` | ∅ | {`x`} | Writes a new value to `x`. |
| `y = x + 1;` | {`x`} | {`y`} | Reads `x`, defines `y`. |
| `x = x + 1;` | {`x`} | {`x`} | Reads old value then writes new value to the same variable. |
| `x++;` | {`x`} | {`x`} | Increment uses the old value of `x`. |
| `if (x > 0) ...` | {`x`} | ∅ | Condition reads `x`. |
| `return y;` | {`y`} | ∅ | Reads `y` to produce the return value. |
| `System.out.println(x);` | {`x`} | ∅ | Reads `x` to pass to call; call may also have side effects. |

The symbol **∅** denotes the empty set. The table assumes simple local variables and expressions without other side effects. In real Java, a statement like `array[index++] = compute();` both reads and writes `index`, reads `array`, and may throw exceptions; tools must split it into appropriate operations.

### USE and DEF of a Basic Block

Suppose a basic block contains:

```java
int y = x + 1;
int z = y * 2;
```

We define the **USE of the block** as variables read **before being defined within that block**. Since `y` is assigned before `z` reads it:

```text
USE[B] = {x}
DEF[B] = {y, z}
```

This does not mean `y` is "unused". It is used **inside the block**, so it does not require an incoming value of `y` entering the block from outside. Distinguishing per-statement USE from block-level **USE[B]** helps interpret liveness equations accurately.

## 4. Liveness Equations on a CFG

For each basic block `B`, let:

- **IN[B]**: the set of variables whose values must be preserved **immediately before entering B**.
- **OUT[B]**: the set of variables whose values must be preserved **immediately after leaving B**.
- **USE[B]**: variables read in B before B defines them.
- **DEF[B]**: variables defined by B.
- **succ(B)**: successor blocks reachable via control edges leaving B.

For **may-liveness**, in a normal control-flow model:

\[
\operatorname{OUT}[B] =
\bigcup_{S\in\operatorname{succ}(B)} \operatorname{IN}[S]
\]

\[
\operatorname{IN}[B] =
\operatorname{USE}[B] \cup
\left(\operatorname{OUT}[B]\setminus\operatorname{DEF}[B]\right)
\]

Reading the equations:

1. A value must stay live **after B** if **any successor block** needs that value upon entry.
2. A value must stay live **before B** if B itself reads it before defining it, or if the value must stay live after B and B does not overwrite it.

At method exit when tracking only **local variables**, we usually set `OUT[Exit] = ∅`: no local variable reads happen after the method finishes. Return values and side effects must be captured as USEs at the appropriate statements **before Exit**.

**This is a backward analysis** because information from successor blocks propagates backward to predecessor blocks. By contrast, *reaching definitions* normally propagates information forward from definitions. The term "liveness" refers to whether a value **may be needed in the future**, not whether an object remains alive on the heap or for Java's garbage collector.

### Meaning of the Union Operator ∪

In an `if/else`, if **one** branch can read the current value, that value is considered live at the branch point. This is a **may** union:

```java
static void logWhenEnabled(boolean enabled) {
    int code = 7;
    if (enabled) {
        System.out.println(code);
    }
}
```

Immediately after `code = 7`, the value `7` is **live** because a path `enabled == true` reaches `println(code)` without overwriting `code`, even though the `false` branch does not read it.

Replacing `∪` with intersection here would wrongly conclude `code` is dead because not every branch reads it. A different **must-liveness** problem has its own meaning, but that is not the may-liveness equation studied here.

## 5. Hand-Tracing IN/OUT with `if/else`

Consider the method:

```java
static int finalPrice(boolean premium) {
    int discount = 0;       // Write D0
    int total = 100;

    if (premium) {
        discount = 20;      // D1
    } else {
        discount = 5;       // D2
    }

    int result = total - discount;
    return result;
}
```

Here is a simplified CFG with **normal paths only**:

```text
       [B0: discount=0; total=100]
                    |
             [B1: premium ?]
               /         \
            true         false
             |             |
             v             v
    [B2: discount=20] [B3: discount=5]
              \           /
               \         /
                v       v
 [B4: result=total-discount; return result]
                    |
                  [Exit]
```

Construct USE and DEF sets using the **whole-block** definitions:

| Block | USE | DEF | Successors |
|---|---|---|---|
| B0 | ∅ | {`discount`, `total`} | B1 |
| B1 | {`premium`} | ∅ | B2, B3 |
| B2 | ∅ | {`discount`} | B4 |
| B3 | ∅ | {`discount`} | B4 |
| B4 | {`total`, `discount`} | {`result`} | Exit |

In B4, `return result` **reads `result`**, yet `result` was defined immediately prior **within B4**, so `result` is not in **USE[B4]**. That does not turn the assignment to `result` into a dead store: `return` uses that value inside the block.

Starting from Exit and working backward:

1. After B4 there are no local variable uses left: `OUT[B4] = ∅`; hence `IN[B4] = {total, discount}`.
2. B2/B3 must preserve `total` because B4 needs it, while they **redefine `discount`**: `IN[B2] = IN[B3] = {total}`.
3. B1 has two branches; their union is `{total}`. Because the condition reads `premium`, `IN[B1] = {premium, total}`.
4. B0 flows to B1. Before B0, it defines `total` and `discount` but not `premium`, so `IN[B0] = {premium}`.

Result table:

| Block | IN | OUT |
|---|---|---|
| **B0** | {`premium`} | {`premium`, `total`} |
| **B1** | {`premium`, `total`} | {`total`} |
| **B2** | {`total`} | {`total`, `discount`} |
| **B3** | {`total`} | {`total`, `discount`} |
| **B4** | {`total`, `discount`} | ∅ |

### Exact Conclusion About Write D0

`discount` is **not in OUT[B0]**. Every normal path from B0 to B4 goes through B2 or B3, where `discount` is redefined before being read. Therefore, **the value `0` from D0 is a dead store**.

One fix is declaring without initializing:

```java
static int finalPrice(boolean premium) {
    int discount;
    int total = 100;

    if (premium) {
        discount = 20;
    } else {
        discount = 5;
    }

    int result = total - discount;
    return result;
}
```

Java still accepts this code because `discount` **is assigned on all normal paths before being read**. Liveness answers whether the old value is needed; **definite assignment** checks whether every read has a definition on all paths. These are two distinct questions.

Note: a tool could also run constant propagation and fold `total = 100`, yet that **does not make the `total` assignment a dead store under source-level liveness**. B4 genuinely reads `total`.

## 6. One Branch Still Needs the Value: Do Not Delete the First Assignment

Consider a small change:

```java
static int finalPrice(boolean premium) {
    int discount = 0;
    if (premium) {
        discount = 20;
    }
    return 100 - discount;
}
```

If `premium == false`, the value `0` flows straight to `return` and is read. If `premium == true`, it is overwritten with `20`. Under may-liveness analysis, **the initial value is live** because a path still reads it.

| Path | Value of `discount` at `return` | Assignment used |
|---|---:|---|
| `premium == false` | 0 | Initial assignment |
| `premium == true` | 20 | Assignment inside `if` |

This is why the rule "if a variable is assigned twice, remove the first" is **wrong**. Tools need a CFG and path-based analysis. Relying purely on text search easily yields false positives.

### Adding a Branch with `return`

```java
static int f(boolean stop) {
    int value = 5;
    if (stop) {
        return 0;
    }
    return value;
}
```

When `stop == true`, the value `5` is not read; when `stop == false`, it is read. Because a path using the value exists, it is **not a dead store**. A warning that inspects only the early-return path and concludes `value = 5` is useless misses the remaining branch.

## 7. Loops and Fixed Points

A loop's CFG contains a **back edge**, allowing liveness information from the loop body to influence the loop condition and earlier iterations. A single end-to-start pass over the code cannot always finish the computation.

Example:

```java
static int sumUpTo(int n) {
    int sum = 0;
    int i = 0;

    while (i < n) {
        sum = sum + i;
        i = i + 1;
    }

    return sum;
}
```

In the loop body, `sum = sum + i` has **USE {sum, i}** and **DEF {sum}**; `i = i + 1` also **reads the old value** before writing the new one. Hence `sum` and `i` can be live along the back edge: values from a previous iteration affect the next iteration. At the same time, `sum` after the loop is read in `return sum`.

Simplified CFG:

```text
        [sum=0; i=0]
              |
         [i < n ?] <-------------+
          /       \              |
        true      false          |
         |          |            |
         v          v            |
  [sum=sum+i]  [return sum]       |
         |                       |
       [i=i+1] ------------------+
```

### Solving by Iteration

For each block, initialize `IN = OUT = ∅`. Then repeatedly update:

```text
OUT[B] = union(IN[S] for S in successors(B))
IN[B]  = USE[B] union (OUT[B] - DEF[B])
```

Iterate until **no set changes**. This is called a **fixed point**. With a finite variable set and monotonic set-union transfer functions like those above, iterating from empty stops at the **least fixed point** under set inclusion. In real implementations, a worklist recomputes only potentially affected blocks; initialization or block traversal order may affect speed without changing the solution to the same equation system.

**Note on precision:** Classic liveness solves over edges **present in the CFG**, generally assuming each edge can be taken. A CFG may contain infeasible paths due to correlated conditions; in such cases, may-liveness results are **conservative**: they can mark a value as live even if no actual runtime execution reads it. Path-sensitive analysis or condition reasoning can reduce spurious results, at higher resource cost.

### Is Initialization Before a Loop a Dead Store?

Consider:

```java
static int lastOrMinusOne(int[] values) {
    int last = -1;
    for (int value : values) {
        last = value;
    }
    return last;
}
```

If `values` is empty, the loop does not run and `return last` reads **-1**; if elements exist, each iteration writes `last`, and the final result is read. Thus **the initialization `last = -1` is not a dead store**. On iterations before the last, earlier writes to `last` are overwritten before being read, which is different from claiming "the entire assignment statement in the loop is useless" because the final write produces the return value.

## 8. Dead Stores and Side Effects: Do Not Delete Expressions Mechanically

Liveness analyzes whether **the value assigned to a variable** is read. It **does not by itself prove that the expression producing that value can be omitted**.

### Expressions That Can Throw Exceptions

```java
static void validateInput(String raw) {
    int parsed = Integer.parseInt(raw);
    System.out.println("validated");
}
```

Variable `parsed` is unread after assignment. Yet `Integer.parseInt(raw)` can throw `NumberFormatException` if the string is not a valid integer. Deleting `int parsed = ...` altogether removes validation and alters behavior.

If the true intent is only to validate parseability without needing the result, one may consider:

```java
static void validateInput(String raw) {
    Integer.parseInt(raw); // Preserves potential exception-throwing behavior.
    System.out.println("validated");
}
```

Because `parseInt` returns a value and the call is used as an **expression statement**, this remains valid Java. Still, check whether ignoring the parsed value fits the design. For production code, test invalid-input behavior before and after refactoring.

### Expressions with Side Effects

```java
static void sendAudit() {
    System.out.println("AUDIT");
}

static void process() {
    boolean unused = recordAndCheck();
    System.out.println("DONE");
}

static boolean recordAndCheck() {
    sendAudit();
    return true;
}
```

The return value assigned to `unused` is unread, but `recordAndCheck()` has a **logging** side effect. If the goal is purely calling it for its side effect, you can write `recordAndCheck();` and drop the variable. You must not drop the call itself if the system still needs that audit action.

Behaviors to check before deleting an assignment:

| Effect category | Example | Risk if deleting the whole line |
|---|---|---|
| **Exceptions** | `Integer.parseInt(raw)` | Drops validation, changes error output |
| **I/O, database** | `repository.save(entity)` | Data is no longer persisted |
| **State mutation** | `counter.incrementAndGet()`, `list.remove(0)` | State is no longer updated |
| **Synchronization & threads** | Lock, wait, or signal calls | Alters concurrency ordering/behavior |
| **Volatile reads/writes** | Accessing a `volatile` field | May alter visibility and memory ordering |
| **Allocation, class initialization** | Object instantiation or `static` access triggering class initialization | Changes exceptions or initialization side effects |

For example, `int ignored = expensive();` is a dead store **for its return value**, which is not enough to know whether `expensive()` is *pure*. Only after proving an expression has no observable effects (and violates no other requirements) can you consider removing it completely.

### Local Variables Differ from Fields, Heap, and Shared Objects

```java
class Job {
    volatile boolean finished;

    void complete() {
        finished = true;
    }
}
```

A write `finished = true` with no read inside the same method **does not mean it is a dead store**: other methods or threads may read that field. Field/heap analysis requires **aliasing**, visibility scope, concurrency, and Java Memory Model rules. The basic liveness analysis above applies most cleanly to **local variables** or IR temporaries; do not automatically draw the same conclusions for field or array writes.

Even for a local variable holding a reference:

```java
java.util.List<String> items = new java.util.ArrayList<>();
items.add("A");
items = new java.util.ArrayList<>();
```

Reassigning reference `items` does not undo `add("A")`; the old object may involve other side effects or remain referenced elsewhere if it escaped. Optimizing or refactoring such code requires inspecting **objects** and **side-effect traces**, not just live variable sets.

## 9. Combining Liveness with Other Static Analyses

Liveness is a **may-analysis** of future value demand. It complements rather than replaces the following analyses:

| Analysis | Typical direction | Primary question |
|---|---|---|
| **Liveness** | Backward | Can the current value be read before being overwritten? |
| **Reaching definitions** | Forward | Which definitions can supply a value to the read? |
| **Definite assignment** | Forward, "must-assign" reasoning | Has the variable definitely been assigned before reading? |
| **Constant propagation** | Forward | At this point, what constant value can be inferred for the variable? |
| **Nullness analysis** | Can be forward and/or interprocedural | Is the reference here definitely `null`, non-`null`, or maybe `null`? |
| **Taint analysis** | Usually forward along data flows | Can untrusted data reach a sensitive sink? |

Example:

```java
int limit = 10;
limit = 20;
System.out.println(limit);
```

- **Liveness**: value `10` is dead immediately after the first assignment.
- **Reaching definitions**: definition `limit = 20` supplies the `println` call; `limit = 10` does not reach that read.
- **Constant propagation**: at `println`, `limit == 20` can be inferred.

Analyses can support one another. In particular, a **dead store warning** is not the same as an **uninitialized variable warning**. Removing an initialization is only valid if all remaining reads remain validly initialized.

## 10. Triaging Warnings About Unread Values in Java

An illustrative warning might look like this (not a mandatory format for any specific tool):

```text
File: src/main/java/example/OrderService.java
Line: 38
Rule: UNUSED_ASSIGNMENT
Message: Value assigned to "status" is never read before reassignment.
Severity: Medium
```

Investigate in sequence:

1. **Identify exactly which write** is flagged. A variable being read elsewhere does not refute that *this specific write* is useless.
2. **Trace all normal paths** from after the write to a read, an overwrite, or method exit.
3. **Read the CFG around branches and loops**: are there paths skipping `if`, skipping the loop, `break`, `continue`, `return`, or `throw`?
4. **Inspect the RHS expression**: are there exceptions, I/O, data writes, side effects, `volatile` accesses, or concurrency operations?
5. **Check the tool's model**: does it understand relevant library methods, aliases, generics, lambdas, exceptions, and interprocedural call paths?
6. **Choose a fix matching intent**: drop the redundant assignment, keep the call needed for side effects, fix the variable actually meant to be read, or document/suppress an evidenced false positive.
7. **Verify**: re-run analysis and appropriate tests for conditional paths, especially invalid input cases.

### A Warning Is a Signal, Not Yet a Verdict of a Bug

An `unused assignment` warning can be:

- **A true positive for the dead-store rule**, yet **causing no functional bug**: e.g., assigning constant `10` then overwriting with `20`.
- **A true positive and a sign of a logic bug**: the author computed a result into one variable but returned the wrong variable.
- **A false positive**: the tool's CFG or data model missed a feasible read path, such as a read on another branch not tracked accurately.
- **Insufficient evidence**: the RHS call or referenced object has side effects while the tool only warns about the ignored value. Read carefully **what the rule actually claims**; having side effects does not automatically mean an "unused return value" warning is wrong.

Distinguish **severity** from **confidence**: how serious an issue would be is not how certain it is to be a bug. In CI, avoid turning every dead-store hint into a "production bug" conclusion.

## 11. From Source Code to Bytecode and Analysis Tools

In Java, the compiler can represent local variable accesses using instructions loading/storing values into JVM *local variable slots* (such as the `iload`/`istore` instruction families for appropriate integer types). Bytecode analysis tools can construct a CFG from bytecode branches and run liveness on slots or on an IR lifted from bytecode.

However, keep these points in mind:

- The compiler may introduce temporaries, change representation forms, and optimize in its own way; **you cannot infer from a bytecode warning that source code has an exact 1-to-1 corresponding variable**.
- Local variable debug names may be absent from `.class` files, so analysis results must map back sensibly to source lines.
- One slot can be reused for multiple variables across disjoint live ranges; bytecode tools must respect **scopes and IR structure**, rather than treating each slot as a single source variable forever.
- Exceptions, synchronization, library calls, and heap data flow can create edges or behaviors not fully captured by a liveness model restricted to local variables on normal paths.

**Source** analyzers may have clearer ASTs, name/type bindings, and declaration sites; **bytecode** analyzers can operate on compiled libraries and operations after compiler lowering to IR. In both cases, what matters remains **which value model is read, which writes replace values, and which paths are actually considered**.

In the **IDE**, dead-store warnings are helpful while the author still has full context to catch mistakes. In **build and CI**, teams should configure rules, scope, and baselines clearly; prioritize noteworthy new findings, document exceptions, and avoid using raw warning counts in place of risk assessment.

## 12. Self-Check Exercises

Assume each snippet is a valid Java method or fragment in an appropriate context. Consider **the value of the asked assignment**, not merely whether the variable name appears in another statement.

### Scenario A — Unconditional Overwrite

```java
static int a() {
    int x = 3;  // A1
    x = 8;      // A2
    return x;
}
```

Question: Is A1 a dead store? Which value is live before `return`?

### Scenario B — Skippable Branch

```java
static int b(boolean special) {
    int x = 3;       // B1
    if (special) {
        x = 8;       // B2
    }
    return x;
}
```

Question: Is B1 a dead store?

### Scenario C — Read Only in One Branch

```java
static void c(boolean enabled) {
    int code = 42;
    if (enabled) {
        System.out.println(code);
    }
}
```

Question: Is `code` live immediately after initialization, even though when `enabled == false` it is not read?

### Scenario D — Unused Value with Exception

```java
static void d(String input) {
    int ignored = Integer.parseInt(input);
    System.out.println("OK");
}
```

Question: Can the entire assignment statement be deleted without changing behavior?

### Scenario E — Loop That May Not Execute

```java
static int e(int[] values) {
    int last = -1;  // E1
    for (int value : values) {
        last = value;
    }
    return last;
}
```

Question: Is E1 a dead store, or is there a path using `-1`?

### Scenario F — Read Before Self-Overwrite

```java
static int f(int initial) {
    int count = initial;
    count += 2;
    return count;
}
```

Question: Is the initially assigned `initial` value considered dead before `count += 2`?

### Scenario G — Two Definitions and One Read

```java
static int g(boolean choose) {
    int value;
    if (choose) {
        value = 10;
    } else {
        value = 20;
    }
    return value;
}
```

Question: At the join point before `return`, is `value` live? Can either assignment be omitted arbitrarily?

### Answers with Explanations

| Exercise | Answer |
|---|---|
| **A** | A1 is a **dead store** because `x = 8` unconditionally overwrites it before `return`. Value **8** is live right before the read. |
| **B** | B1 is **not** a dead store: the `special == false` branch reaches `return x` without overwriting; value **3** can still be read. |
| **C** | **Yes**. This is **may-liveness**: the `enabled == true` path alone suffices for `code` to be live. |
| **D** | **Cannot automatically delete the whole line**: `parseInt` can throw `NumberFormatException`. Keeping the call as a standalone statement can be considered if consistent with the contract. |
| **E** | E1 is **not** a dead store: the array can be empty so the loop does not execute; then `return last` reads **-1**. |
| **F** | **No**. `count += 2` reads the old value of `count` then writes the new value; the initial value is needed. |
| **G** | `value` is **live** before `return`. At the join point, the value can be **10** or **20**. The two branches are selected independently by `choose`; omitting one assignment leaves the variable potentially uninitialized and alters behavior. |

## 13. Checklist When Handling a Dead Store Warning

- **Is the warning about the variable or a specific assignment?** A variable may still be used after an old value has died.
- **After the assignment, is there any path reading the value before it is overwritten?** Check all `if`, `switch`, loop, and exit edges.
- **Is the variable read before or after being defined in the same basic block?** Determine `USE[B]` in the proper order.
- **Is one non-reading branch enough to conclude dead?** No: under may-liveness, **one reading path** suffices.
- **Does the assigned expression have side effects or throw exceptions?** If so, fixing the target store must not accidentally remove the expression's effects.
- **Is this a local variable or a shared field/object?** Fields and the heap can be read outside the inspected scope.
- **After fixing, are remaining reads validly initialized?** Check definite assignment and test edge cases.
- **Is the result based on source or bytecode?** Cross-check Java version, CFG, and the warning's underlying representation.

**Takeaway:** liveness is a **backward** data-flow analysis: read-demand information travels from the future to the past through the CFG. An assignment is a dead store when **the value created by that assignment** cannot be read before being replaced or leaving the analyzed scope. This detection helps clean up code and spot logic bugs, while deciding whether to delete or fix still requires checking **feasible paths, side effects, exceptions, and program contracts**.
