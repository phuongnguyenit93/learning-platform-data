# Definition–Use (Def-Use) Chains and Overwritten Assignments

## Learning Objectives

A Java program can compile and run successfully while still containing ineffective assignments, wrong value reads, or uses of unchecked data. To detect such situations, static analysis tracks **where a value is created, which control paths it follows, and where it is read**. Two foundational concepts are **definition–use** (abbreviated **def-use**) and **an assignment overwritten before being used** (*overwritten assignment*, commonly called a **dead store** when the assigned value is no longer observed).

After this lesson, you will be able to:

- Distinguish a **definition** (*def*) from a **use** of a variable in a Java expression or intermediate representation.
- Identify **def-use** and **use-def** relationships, even when multiple assignments can reach the same read point after an `if` branch or loop.
- Apply **reaching definitions** and **live variables** analyses to explain why an assignment is overwritten or no longer needed.
- Distinguish redundant assignments from computations or calls that have **side effects**, exceptions, or observable impact.
- Read *dead store* style warnings, evaluate *false positives*, write test cases, and handle findings in IDE, build, and CI for a Java project.

This lesson belongs to the **Data Flow** chapter of the module on static analysis of Java source code and bytecode. The terms def-use, reaching definitions, and liveness are introduced on local variables and intermediate code first, then extended to object references, bytecode, and interprocedural analysis.

## 1. What Are Definition, Use, and Overwrite?

### 1.1. Definition (*def*)

A **definition** is an operation that creates or assigns a new value to an analyzed storage location. In the simple case of Java local variables, these operations include variable initialization, assignments, increment/decrement, or parameters received at method entry.

```java
static int calculate(int input) { // input has a value when the method is called
    int price = 100;              // d1: defines price
    price = input + 20;           // d2: new definition for price
    return price;                 // u1: uses price
}
```

For ease of analysis, each definition site is given a distinct label **d1**, **d2**. At `return price`, the value comes from **d2** on the method's normal execution path; d1 was overwritten with no intervening read.

Note: the term *definition* in data-flow analysis is broader than a Java variable declaration statement. `price = input + 20` is a **new definition** even though it does not declare a new Java variable.

### 1.2. Use (*use*)

A **use** occurs when a statement **reads the current value** of a variable to compute an expression, test a condition, pass an argument, write data, or return.

```java
int count = 3;             // d1: defines count
int doubled = count * 2;   // u1: reads count; d2: defines doubled
if (doubled > 5) {         // u2: reads doubled
    System.out.println(count); // u3: reads count
}
```

Two common kinds appear in traditional data-flow analysis:

- **c-use (*computational use*)**: uses a value in calculations or operations, such as `count * 2`, passing a parameter, or `return count`.
- **p-use (*predicate use*)**: uses a value to decide a condition or branch, such as `if (doubled > 5)` or a loop condition. Some models attach p-uses to **CFG edges** rather than nodes.

The c-use/p-use classification is useful when designing tests for *all-defs/all-uses* criteria, but should not be confused with mandatory Java language syntax rules.

### 1.3. Read and Write Can Occur Together in One Statement

```java
int total = 10; // d1
total += 5;     // u1: reads old total, then d2: writes new total
total++;        // u2: reads old total, then d3: writes new total
return total;   // u3
```

The statement `total += 5` is conceptually equivalent to `total = total + 5` for the `int` local variable in this example. It **both uses and defines** `total`. Therefore, you cannot treat every assignment as a write-only, non-reading action.

For more complex expressions, Java's evaluation order and side effects matter. In practical analysis, tools often lower expressions into multiple operations in an intermediate representation (IR) to pinpoint exact read/write points.

## 2. Def-Use and Use-Def Chains

A **def-use link** connects a definition `d` to a use `u` if there exists a **model-feasible control path** from `d` to `u` along which the variable is **not redefined before `u` reads it**.

In other words, the value created at `d` can be the value observed by `u`.

Two queries run in opposite directions:

| Concept | From where to where? | Question |
| --- | --- | --- |
| **Def-use chain** | From a definition `d` to reads `u` that can receive `d`'s value | "Where can the value assigned here be read?" |
| **Use-def chain** | From a read `u` back to definitions `d` that can supply the value | "Which assignments could have produced the value read here?" |

Given the code:

```java
int fee = 10;          // d1
int amount = fee + 5;  // u1 reads fee; d2 assigns amount
fee = 20;              // d3
return amount + fee;   // u2 reads amount; u3 reads fee
```

We have:

- **Def-use of `fee` at d1:** d1 → u1. It does **not** reach u3 because d3 overwrites it.
- **Def-use of `fee` at d3:** d3 → u3.
- **Use-def of `fee` at u1:** d1 only.
- **Use-def of `fee` at u3:** d3 only.
- **Def-use of `amount` at d2:** d2 → u2.

A variable may appear multiple times in source, yet **each definition has its own "lifetime"**. Def-use analysis cares about the value of each assignment, not just the variable name.

## 3. Branching Example: One Read Receives Values from Multiple Definitions

Consider a basic fee calculation method:

```java
static int calculateFee(int base, boolean vip) {
    int fee = 10;             // d1

    if (vip) {
        fee = 0;              // d2
    }

    int amount = base + fee;  // u1: reads fee; d3: defines amount
    fee = 99;                 // d4: overwrites fee
    return amount;            // u2: reads amount
}
```

The same read location of `fee` at u1 can observe two values:

- If `vip == false`: d1 → u1, so `fee = 10`.
- If `vip == true`: d1 executes, but d2 overwrites it before u1; thus d2 → u1, so `fee = 0`.

Even though d1 is overwritten **on the VIP branch**, d1 is **still needed on the non-VIP branch**. You must not delete d1 simply because you see another assignment to the same variable.

By contrast, d4 (`fee = 99`) has no subsequent read of `fee` on normal execution paths: the method only returns `amount`. For an `int` local variable and a constant assignment without side effects, this is a removable **dead store**.

### 3.1. Constructing the Basic-Block-Level CFG

The method can be represented with blocks:

```mermaid
flowchart TD
    E([Entry]) --> B1["B1: fee = 10 (d1)<br/>if vip"]
    B1 -->|true| B2["B2: fee = 0 (d2)"]
    B1 -->|false| B3["B3: amount = base + fee (u1, d3)<br/>fee = 99 (d4)<br/>return amount (u2)"]
    B2 --> B3
    B3 --> X([Exit])
```

At entry to B3, there are two **predecessors**: B1 and B2. To determine which definitions can reach u1, the analyzer must merge information from both branches.

| Read point | Reaching definitions | Explanation |
| --- | --- | --- |
| u1: read `fee` in `base + fee` | d1 or d2 | d1 on `vip == false` branch, d2 on `vip == true` branch |
| u2: read `amount` at `return` | d3 | No other assignment to `amount` |
| After d4, before `return` | d4 is the reaching definition of `fee` | Yet no further use of `fee` exists before exit |

**A definition "reaching the end" does not mean its value is being used.** This is why *reaching definitions* (which definitions can arrive) must be distinguished from *liveness* (which values still need to be read in the future).

### 3.2. Three Properties to Keep Separate

1. **Reachability:** Is there any control path to a statement/block?
2. **Reaching definition:** Can a specific definition supply a value to the current point without being overwritten along the way?
3. **Liveness:** Can the current value of a variable be read on a continuing path **before the variable is reassigned**?

A statement can be **reachable** and be a **reaching** definition at method exit yet still be a **dead store** because its value is never read.

## 4. Reaching Definitions Analysis: Basic Equations

To compute which definitions can reach a point, we use **forward data-flow analysis** on the CFG.

Suppose:

- `D` is the set of definitions of interest in the method.
- `IN[B]` is the set of definitions that can reach **the start of block** B.
- `OUT[B]` is the set of definitions that can reach **after block** B.
- `GEN[B]` are the last definitions in B that can still reach the end of B.
- `KILL[B]` are other definitions of variables redefined in B, eliminated from the reaching state at the end of the block by assignments in B.

For simple local variables, ignoring aliases and mid-statement exceptions, the equations are:

```text
IN[B]  = union(OUT[P]) for every predecessor P of B
OUT[B] = GEN[B] union (IN[B] - KILL[B])
```

This uses **union** because reaching definitions is a **may-analysis**: as long as **one path** supplies definition d to B, d can be in `IN[B]`.

Typically, method entry is initialized with parameter/input definitions fitting the model; the exact initialization set must be explicitly defined by the tool.

### 4.1. GEN/KILL on a Simple Block

```text
B:
    x = 1    // d1
    y = x+2  // u1, d2
    x = 3    // d3
```

At the **end of B**, the reaching definition of `x` is d3, not d1. Hence:

- `GEN[B]` contains d2 and d3.
- `KILL[B]` contains other definitions of `x` and `y` that can be overwritten while passing through B; exact storage of KILL depends on IR conventions.
- **Even though d1 is not in `GEN[B]`, it still reaches u1 inside B.** Therefore, when building def-use chains, statements must be processed in order within a block, not solely using block entry/exit sets.

If a block contains multiple assignments to the same variable, the final definition can propagate out of the block, while earlier definitions can still supply values to **intervening** reads.

### 4.2. Step-by-Step Computation on the Fee Example

In `calculateFee`, considering only definitions of `fee`:

- B1 assigns d1, so after B1: `OUT[B1] = {d1}`.
- B2 assigns d2, overwriting d1, so after B2: `OUT[B2] = {d2}`.
- B3 has two predecessors; at the **start of B3**, `IN[B3] = {d1, d2}`.
- After B3 reads `fee` at u1 and assigns d4, at the **end of B3**, the reaching definition of `fee` is d4.

Summary table:

| Block | `IN` for `fee` | Relevant operations | `OUT` for `fee` |
| --- | --- | --- | --- |
| B1 | No local definition of `fee` yet | d1: `fee = 10` | {d1} |
| B2 | {d1} | d2: `fee = 0` | {d2} |
| B3 | {d1, d2} | u1 reads `fee`, then d4 assigns `fee = 99` | {d4} |

The set {d1, d2} at B3 **does not mean** both assignments execute to supply u1 in the same run. It means **either one** can be the source of the read, depending on the branch.

### 4.3. Why Is a Fixed Point Needed in Loops?

```java
static int sum(int[] numbers) {
    int total = 0;                  // d1
    for (int n : numbers) {
        total = total + n;          // u1 reads total; d2 assigns total
    }
    return total;                   // u2 reads total
}
```

At the loop header, on the first iteration `total` comes from d1; on subsequent iterations it comes from d2 of the **previous iteration**. At read u2 after the loop, d1 can reach if the array is empty, whereas d2 can reach if at least one iteration ran.

```mermaid
flowchart TD
    E([Entry]) --> B1["B1: total = 0 (d1)"]
    B1 --> B2{"B2: more elements?"}
    B2 -->|Yes| B3["B3: read total (u1)<br/>total = total + n (d2)"]
    B3 --> B2
    B2 -->|No| B4["B4: return total (u2)"]
    B4 --> X([Exit])
```

The CFG has a **back edge** B3 → B2, so information at B2 depends on B3's own output. The analyzer typically iterates `IN/OUT` calculations across blocks until the definition sets stabilize (**fixed point**). Because a method's definition set is finite and set union is monotonic in this problem, standard algorithms converge.

Distinguish the **static definition site d2** from **multiple dynamic executions** of that assignment: one label d2 describes a statement location in the program, without creating a new static definition per loop iteration.

## 5. Liveness Analysis: Which Assignment Can Be Removed?

**Live variable analysis** is a **backward** data-flow analysis. At a program point, variable `x` is **live** if there exists a continuing execution path along which the current value of `x` is read **before the next overwrite**.

For local variables, the per-block equations are typically written:

```text
OUT[B] = union(IN[S]) for every successor S of B
IN[B]  = USE[B] union (OUT[B] - DEF[B])
```

Where:

- `USE[B]` contains variables **read before being defined** in B.
- `DEF[B]` contains variables **defined** in B.
- Union reflects the requirement that **at least one continuing path uses the value**.

Here `IN/OUT` are **sets of live variables**, unlike `IN/OUT` in reaching definitions which are **sets of definitions**. The two problems share notation yet differ in data domain and propagation direction.

### 5.1. Walking Backward from Use to Assignment

```java
static int compute() {
    int score = 5;    // d1
    score = 10;       // d2
    return score;     // u1
}
```

Starting at `return score`, `score` is live before u1. Walking backward to d2, d2 supplies the value for u1. **Immediately before d2**, the old value from d1 is no longer needed because d2 overwrites it before any read. Hence d1 is a dead store.

Point-by-point table:

| Location | Which value of `score` will still be read in the future? | Conclusion |
| --- | --- | --- |
| Before `return score` | Value created by d2 | `score` live |
| After d2 | Value created by d2 | d2 is used |
| Before d2 | Value created by d1 | Not live: d2 overwrites it |
| After d1 | Value created by d1 | No read before d2; d1 is a dead store |

This does not mean "variable `score` is useless"; **only one definition d1 is useless** along the paths and observations of this example.

### 5.2. Definition Overwritten on All Paths

```java
static int finalCount(boolean ready) {
    int count = 10;       // d1
    if (ready) {
        count = 20;       // d2
    } else {
        count = 30;       // d3
    }
    return count;         // u1
}
```

Every normal path from d1 to u1 goes through **d2 or d3**, meaning a new definition of `count` occurs before the read. Thus d1 is a dead store, even though d2 and d3 do not appear in the same branch.

By contrast:

```java
static int finalCount(boolean ready) {
    int count = 10;       // d1
    if (ready) {
        count = 20;       // d2
    }
    return count;         // u1
}
```

If `ready == false`, u1 reads d1's value. Therefore d1 is **not a dead store**. An analysis that merely checks "is there a later assignment to `count`?" while ignoring path conditions will draw the wrong conclusion.

### 5.3. Frequently Confused Concepts

| Concept | Definition | Example |
| --- | --- | --- |
| **Overwritten assignment** | Value is reassigned before a relevant read on a path | `x = 1; x = 2;` |
| **Dead store** | A store/assignment creating a value unused across the execution paths under consideration | `x = 1; x = 2; return x;` — the first assignment |
| **Dead code** | Code that cannot be executed, or in a broader optimization sense can be removed without changing observable behavior | Unreachable branch; pure unused computation |
| **Unused variable** | Variable name with no meaningful read in the inspected scope | `int temp = 7; return 0;` |
| **Dead assignment with side-effecting RHS** | Assigned value is unused, but evaluating the right-hand side has effects that must be preserved | `x = logAndFetch(); x = 2;` |

The exact scope of "dead store" can vary across tools. One rule may report only local variables, whereas another analyzes object fields, resources, or memory through aliases. When reading a warning, check the **specific rule description** instead of guessing from its short name.

## 6. When Can a Redundant Assignment Be Deleted?

Consider:

```java
static int result() {
    int value = 1;
    value = 2;
    return value;
}
```

The assignment `value = 1` can be removed in this snippet if only method behavior matters, because:

1. `value` is a local variable.
2. There is no read of the value 1.
3. `value = 1` has no side effects or exceptions.
4. `value = 2` executes before every read of `value`.

We can write:

```java
static int result() {
    int value = 2;
    return value;
}
```

However, **the written value being unused** is not enough to conclude **the entire statement can be deleted**.

### 6.1. Right-Hand Side Has Side Effects

```java
static int result() {
    int value = sendAuditEvent(); // Return value is discarded, but call may write logs
    value = 2;
    return value;
}
```

Deleting the entire `sendAuditEvent()` call could lose logs, database writes, I/O operations, or intentional exceptions. If only the return value is unused, a valid transformation can be:

```java
static int result() {
    sendAuditEvent(); // Preserve side effects; only drop storing return value
    return 2;
}
```

This is **safe only after confirming** the change does not break variable scope requirements, evaluation order, and related effects. An analyzer may suggest dropping the value store, but has no blanket license to delete the entire call.

### 6.2. Right-Hand Side Can Throw an Exception

```java
static int result(int divisor) {
    int x = 100 / divisor; // Result x is unused, but divisor = 0 fails
    x = 5;
    return x;
}
```

Deleting the division changes behavior for `divisor == 0` from throwing `ArithmeticException` to returning 5. Thus, "value `x` is overwritten" does not mean the division can be removed while preserving semantics.

A proper refactoring must distinguish **the effects of evaluating the expression**, **the stored value**, and **the program's goal**.

### 6.3. Writing to Object Fields, Arrays, or Shared Data

```java
static void update(Account account) {
    account.status = "PENDING";
    account.status = "ACTIVE";
}
```

At first glance, the first assignment looks like a dead store. But for object fields, check:

- Can the field be observed between the two assignments under concurrency and the Java Memory Model?
- Is the field `volatile`? Two volatile writes are two distinct memory actions and must not be arbitrarily deleted.
- Can getters, callbacks, instrumented code, or other threads observe intermediate state?
- Can accessing the field/array cause exceptions or other effects?

An **alias and effects analysis** may be necessary to evaluate heap assignments. Do not apply safety conclusions meant for local `int` variables to every object write.

### 6.4. Fixing a "Dead Store" While Losing Business Intent

```java
int tax = calculateTax(order);
tax = 0;
return subtotal;
```

Even though `tax`'s value does not affect the return result, this may indicate **missing tax calculation logic**, not merely a redundant statement. Rather than automatically deleting the first computation, a reviewer should ask: "Was tax supposed to be added to the final price?"

Tools can only detect value-use relationships per their model; **business intent** must be verified against contracts, specifications, and tests.

## 7. Def-Use on Java Bytecode and SSA

Analyses often do not operate directly on source lines. Bytecode tools such as SpotBugs can build a CFG from `.class` files, tracking local variable slots and the operand stack. One Java statement can correspond to several JVM instructions.

### 7.1. Illustrative Source Code and Bytecode Sequence

```java
static int overwritten() {
    int number = 7;
    number = 9;
    return number;
}
```

**Illustrative** bytecode might look like:

```text
0: bipush 7       // push 7 onto operand stack
2: istore_0       // d1: store into local slot 0
3: bipush 9       // push 9 onto operand stack
5: istore_0       // d2: store into same slot 0
6: iload_0        // u1: load from local slot 0
7: ireturn
```

D1 does not supply a value to `iload_0` because a second `istore_0` lies on the path. This is a def-use relationship at the **bytecode slot level**, which does not necessarily match the source variable count/names after all compiler optimizations.

This instruction sequence is illustrative; exact offsets and optimizations vary across `javac` versions. When inspecting bytecode alone, source variable names may also be absent if debug information was stripped.

### 7.2. SSA Makes Definition Relationships Easier to See

In **Static Single Assignment (SSA)** form, each SSA variable name is defined **exactly once**. For:

```java
int fee = 10;
if (vip) {
    fee = 0;
}
return fee;
```

A conceptual SSA representation is:

```text
entry:
    fee_1 = 10
    if vip goto vip_block else goto join

vip_block:
    fee_2 = 0
    goto join

join:
    fee_3 = phi(fee_1 from entry, fee_2 from vip_block)
    return fee_3
```

The `phi` function is SSA IR notation to **select the value corresponding to the predecessor edge actually taken into the block**. It is not a Java function to write in source code.

SSA makes clear which version each read depends on. Yet SSA **does not by itself verify** which paths are feasible or make heap side effects disappear. The analyzer still needs to understand the CFG, aliases, and effects where required.

## 8. Def-Use as a Foundation for Security and Code Quality Analysis

Def-use relationships are not only for finding redundant assignments. The same idea—"where a value comes from and where it is read"—tracks **untrusted data sources** to **dangerous uses**.

### 8.1. Example: HTTP Data to a SQL Sink

```java
String email = request.getParameter("email");  // source: external data
String sql = "SELECT id FROM users WHERE email='" + email + "'";
Statement statement = connection.createStatement();
ResultSet rows = statement.executeQuery(sql);   // sink: SQL execution
```

A *taint* analysis can mark `email` as untrusted, follow string concatenation defining `sql`, and see `sql` passed into the execution call. Def-use edges show the value propagation path, while API models identify `executeQuery` as a sink of concern.

Fix using a parameterized query:

```java
String sql = "SELECT id FROM users WHERE email = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    try (ResultSet rows = ps.executeQuery()) {
        // Process results
    }
}
```

This approach separates input data from **SQL structure**. Do not try to "sanitize" via manual filtering plus string concatenation and treat it as equivalent to parameterization.

### 8.2. Other Applications of the Same Principle

| Analysis | Role of def-use | Question |
| --- | --- | --- |
| **Nullness** | Track `null` values or checked states to dereference points | "Is there a path to `obj.method()` where `obj` can still be `null`?" |
| **Taint analysis** | Track untrusted sources through definitions and reads | "Along which path does an HTTP value reach a SQL sink?" |
| **Constant propagation** | Determine constant values flowing from definition to use | "Can this read be replaced with a safe constant?" |
| **Dead store** | Find definitions reaching no meaningful read before overwrite/exit | "Is this assignment actually needed?" |
| **Def-use testing** | Design tests exercising paths from definitions to uses | "Which definition–use pairs has the test suite covered?" |
| **Program slicing** | Trace backward to definitions influencing a value or observation point | "Which statements could contribute to a wrong result?" |

In interprocedural problems, values can also travel across parameters, return values, fields, or collections. Then the analyzer needs **call summaries, call graphs, alias/points-to analysis, and library models**; local-variable def-use within one method is insufficient for whole-system inference.

## 9. Where Can the Analysis Go Wrong?

### 9.1. False Positive: Warning When the Assignment Is Meaningful

A tool may lack information about libraries, threads, reflection, or I/O effects and assume a field assignment is unused. Yet the action may be observed by another component. Inspect **access paths, model scope, and effects** before treating it as a true dead store.

For example, with two `volatile` writes, you must not arbitrarily delete the first write as though it were an unshared local variable.

### 9.2. False Negative: Missing a Use Path or Effect

If a tool fails to model callbacks, reflection, native code, or aliases adequately, it can miss an important read. A source-level checker and a bytecode-level checker can differ in sensitivity and retained information.

Similarly, a rule may only inspect **local variables** and not report array/heap writes, even though values are conceptually overwritten there too.

### 9.3. Results Depend on the Question Asked

Reaching definitions is a **may-analysis**: it collects every definition that can arrive. Liveness also typically uses the criterion "there exists a continuing path that reads". If a tool over-approximates the CFG too broadly, it may assume an infeasible read path exists, preventing an assignment from being flagged as a dead store. Missing key edges can skew conclusions in the opposite direction.

Therefore:

1. Identify the flagged rule, variable, and **assignment location**.
2. Draw or inspect the CFG to trace **paths after the assignment**.
3. Locate all **reads of that value before a new definition**.
4. Check RHS computation, exceptions, I/O, shared state, and business intent.
5. Decide whether to fix, add tests, or suppress with justification and narrow scope.

**No warnings** does not mean the tool has proven the whole program bug-free or free of redundant stores.

## 10. Bringing Def-Use Checks into IDE, Build, and CI

Liveness and reaching definitions are typically executed **inside** compilers, IDEs, or analyzers; developers do not write per-variable equations manually in projects.

- **IDE:** use unused-value/dead-assignment warnings to spot mistakes on the spot. When an auto-fix is offered, verify the edit preserves required calls and effects.
- **Build:** source analyzers can construct CFGs from AST/IR; bytecode tools like SpotBugs require compiled `.class` files. Specific dead-store rules depend on version/configuration.
- **Pull requests and CI:** display rule IDs, locations, and definition–use paths if supported by the tool; prioritize new warnings and business-logic risks.
- **Code review:** ask why a second assignment exists, whether the first was a forgotten computation or intentional side effect, and whether tests cover the relevant branch.
- **Maintenance:** manage baselines, suppression rationales, and rule changes after upgrades. A suppression should apply at the narrowest possible scope.

With Maven:

```bash
mvn -B clean verify
```

This command only runs phases and plugins configured/bound in the lifecycle. It **does not automatically enable** every dead-store rule of PMD, SpotBugs, or SonarJava. When using bytecode tools, compilation must finish before analysis. With Gradle, configure tasks and dependencies on the same principle.

After fixing a dead store, re-run the analysis and appropriate test suites. If logic changed, add a **regression test** for the buggy branch. For purely removing an effect-free constant assignment on a local variable, writing a new test solely to repeat what analysis and review already proved may not be necessary.

## 11. Practice Exercises

### Exercise 1 — Listing Def-Use Chains

```java
static int score(boolean boosted) {
    int points = 4;       // d1
    if (boosted) {
        points = 9;       // d2
    }
    int result = points * 2; // u1 reads points; d3 defines result
    return result;        // u2 reads result
}
```

**Task:** state which definitions can reach u1, the def-use chains of d1/d2, and whether d1 is a dead store.

**Solution hint:** u1 can receive d1 if `boosted == false` and d2 if `boosted == true`; d1 → u1 and d2 → u1 are two potential links along different paths. d1 is **not** a dead store because the non-boosted branch uses it.

### Exercise 2 — Distinguishing Redundant Assignment from Side Effects

```java
static int run() {
    int code = writeLogAndGetCode(); // d1
    code = 200;                      // d2
    return code;                     // u1
}
```

**Task:** is d1's result read? Can the entire first statement be deleted?

**Solution hint:** u1 only reads d2; the value produced by d1 is discarded. However, `writeLogAndGetCode()` may write logs or throw an exception. Do not delete the call unless proven safe to omit. You can keep the call and drop the variable store when semantics allow.

### Exercise 3 — Branches Overwriting on All Paths

```java
static int choose(boolean left) {
    int value = 1;        // d1
    if (left) {
        value = 2;        // d2
    } else {
        value = 3;        // d3
    }
    return value;         // u1
}
```

**Task:** does d1 reach u1? Show a behavior-preserving refactoring.

**Solution hint:** there is no normal path from d1 to u1 without passing through d2 or d3; d1 is a dead store. You can write:

```java
static int choose(boolean left) {
    int value;
    if (left) {
        value = 2;
    } else {
        value = 3;
    }
    return value;
}
```

Both branches assign `value`, so Java accepts it under *definite assignment* rules. A shorter refactor is `return left ? 2 : 3;`.

### Exercise 4 — Loops and Reading Old Values

```java
static int sumFirstN(int n) {
    int total = 0;         // d1
    for (int i = 1; i <= n; i++) {
        total += i;        // u1 reads total; d2 writes total
    }
    return total;          // u2 reads total
}
```

**Task:** at u2, which definitions of `total` can reach? Why is d1 not a dead store?

**Solution hint:** d1 reaches u2 if the loop does not run (e.g. `n <= 0`); d2 reaches u2 if iterations run. D1 also reaches u1 on the first iteration. D2 is used on subsequent iterations or at return; relationships across dynamic executions must be modeled via CFG back edges.

### Exercise 5 — Which Warning Should Be Investigated First?

Suppose an analyzer flags dead stores in two places:

1. `int retries = 1; retries = 3; return retries;`
2. `int status = sendPayment(); status = 0; return status;`

**Task:** which case is likely a simple cleanup? Which case requires business logic and effect review?

**Solution hint:** (1) `retries = 1` has no side effects and is unconditionally overwritten in the example, so removing it is usually safe. (2) check whether `sendPayment()` transfers funds, records transactions, throws exceptions, or whether `status` was supposed to be checked. This bug may indicate **ignoring a critical transaction result**, not merely redundant code.

## 12. Key Takeaways

- **Def** creates a new value; **use** reads an existing value. A statement like `x += 1` has both a use and a def.
- A **def-use chain** answers "where can this definition be read?"; a **use-def chain** answers "which definitions can supply a value to this read?".
- **Reaching definitions** propagates definition sets forward through the CFG and merges at branches. A read after `if` can receive values from **multiple definitions**.
- **Liveness** works backward to check whether the current value can still be read before being overwritten. This is a key basis for finding **dead stores**.
- **Being overwritten on one branch** is not enough to delete an initial assignment; **all relevant paths** and intermediate reads must be considered.
- **An assigned value being unused** does not mean the **RHS expression** or write operation can be safely deleted: side effects, exceptions, evaluation order, and concurrency behavior must be preserved.
- Def-use also supports **nullness, taint tracking, constant propagation, program slicing**, and data-flow testing.
- When encountering a warning, trace **definition → CFG paths → reads/overwrites → side effects → business contract** before fixing or suppressing.

Understanding the relationship between definitions and uses moves you from "seeing an assignment that looks redundant" to **accurately explaining which values remain live on which execution paths**. That is the foundation for more reliable static analysis of Java source code and bytecode, while helping reviewers distinguish safe code optimizations from accidentally deleting behavior the application relies on.
