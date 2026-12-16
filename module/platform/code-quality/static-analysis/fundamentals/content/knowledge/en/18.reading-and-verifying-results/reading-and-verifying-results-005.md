# Tracing Branch Conditions and Tool Assumptions

## Learning Objectives

A static analysis warning such as **“Possible division by zero”**, **“Possible null dereference”**, or **“Untrusted input reaches SQL query”** does not by itself prove a bug can happen in the real program. Conversely, a report with zero warnings does not prove all paths are safe. Result readers must understand **which conditions bring the program to the error site** and **which assumptions the analyzer relied on during inference**.

This lesson belongs to the **Reading and Verifying Results** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. Its content connects directly to control flow, data flow, abstract interpretation, symbolic execution, Java bytecode analysis, bug/security warnings, false positives, and bringing tools into IDEs, builds, and CI.

After this lesson, you will be able to:

1. Read a trace in the order **entry → branches → assignments/state updates → calls → sink/exception**.
2. Write **path conditions** for each branch and verify whether the error-triggering condition is feasible or contradictory.
3. Distinguish **facts deduced from code**, **assumptions supplied by contracts/models**, and **cases lacking sufficient information**.
4. Spot false positives caused by merging states that have lost correlation or by overly coarse summaries.
5. Spot false negatives that can arise when a tool makes wrong assumptions about callees, heap, Java numeric types, or scanned scope.
6. Turn a suspected error path into a test input, compile triage evidence, and interpret results within the analyzer's true limits.

## 1. A Trace Is More Than a List of Source Lines

When an analyzer emits a warning, it may involve:

- **Error location** (*sink*): an operation requiring a safety condition, such as a non-zero divisor or a non-`null` reference.
- **Data origin** (*source*): parameter, callee return value, field, HTTP data, or computed value.
- **Control-flow edges**: `true`/`false` branches taken, and points where `return`/`throw` eliminates a path from further analysis.
- **State flow**: assignments, arithmetic constraints, heap mutations, and aliases affecting the sink.
- **Assumptions**: preconditions, annotations, library models, entry points, call targets, exploration bounds.
- **Tool conclusion**: suspicious path exists, proved infeasible, inconclusive, or code segment left unanalyzed.

A path that looks plausible by **line numbers** can still be **infeasible** when all branch conditions are considered simultaneously. Therefore, do not read a trace top-to-bottom merely like a story; check the constraints and verify against Java semantics.

### 1.1. Question Framework When Opening a Finding

| Question | Evidence to Look For | Mistake to Avoid |
| --- | --- | --- |
| Where is the bug reported? | Rule ID, method, bytecode/source location, sink | Fixing the reported line while ignoring the source cause |
| Where does the dangerous value come from? | Assignment, parameter, field, return value | Treating the variable at the sink as an isolated constant |
| Which branches must it traverse? | `if`, `switch`, loops, `return`, `throw` | Combining mutually exclusive branches |
| What property is required at the sink? | `denominator != 0`, `ref != null`, valid index | Confusing “potentially dangerous” with “definitely buggy” |
| What did the tool assume? | Summaries, annotations, call graph, Java model | Treating assumptions as verified facts |
| Is there a real counterexample? | Reproducible input + path + state | Relying on one passing run to dismiss all paths |
| Did the run complete? | Scope, timeouts, classpath, suppressions, report | Treating “0 findings” as a safety certificate |

## 2. Symbolic State and Path Conditions

For an analyzer performing symbolic reasoning, we can describe a simplified state:

```text
State = (pc, σ, PC, H, assumptions)

pc          : program/CFG location
σ           : map from variables to concrete values or symbolic expressions
PC          : path condition, conjunction of chosen branch constraints
H           : model of heap, fields, arrays, and aliases (if needed)
assumptions : contracts, models, and bounds currently used by the analyzer
```

The **path condition** (`PC`) is the condition required for the traversed path to actually execute. At an `if (C)` statement:

```text
Taking true branch:   PC' = PC ∧ C
Taking false branch:  PC' = PC ∧ ¬C
```

If the tool proves a branch has an **UNSAT** `PC'`, that branch is infeasible **under the semantics and model used**. If `SAT`, a solution exists for the formula; you must still verify the solution corresponds to a real execution path when heap, external calls, or assumptions are approximated.

### 2.1. Assignments and Constraints Must Travel Together

Example:

```java
int value = input;
if (input > 10) {
    value = input - 10;
}
if (value == 0) {
    // ...
}
```

We cannot just look at `value == 0` at the end; we must know **which branch** computed it:

| First Branch | Branch Condition | Expression for `value` | Added Condition `value == 0` | Result |
| --- | --- | --- | --- | --- |
| `input > 10` | `X > 10` | `X - 10` | `X - 10 == 0` | **Infeasible**: requires `X=10` yet `X>10` |
| `input <= 10` | `X <= 10` | `X` | `X == 0` | **Feasible**: `X=0` |

In this example, subtracting `input-10` causes no overflow issue on the `input>10` branch for `int`: the result stays in `[1, Integer.MAX_VALUE-10]`. When a transformation risks overflow, apply Java 32-bit arithmetic rather than substituting mathematical integers.

## 3. Core Example: One Real Warning and One Potentially Spurious Warning

Consider the following self-contained Java class:

```java
public final class BranchTraceDemo {
    private BranchTraceDemo() {}

    // No division-by-zero path on either branch.
    public static int safeRatio(boolean premium) {
        int quota;
        int reserved;

        if (premium) {
            quota = 10;
            reserved = 9;
        } else {
            quota = 6;
            reserved = 5;
        }

        return 100 / (quota - reserved);
    }

    // Contains a genuinely feasible division-by-zero path.
    public static int riskyRatio(int requested, boolean premium) {
        if (requested < 0) {
            return -1;
        }
        int denominator = premium ? requested : requested + 1;
        return 100 / denominator;
    }
}
```

First, distinguish **runtime reality** from **hypothetical analyzer output**:

- `safeRatio`: `premium=true` gives `quota-reserved=10-9=1`; `premium=false` gives `6-5=1`. There is no third boolean value.
- `riskyRatio`: `requested=0` and `premium=true` bypasses the first guard, sets `denominator=0`, and divides by 0, throwing `ArithmeticException`.
- An overly coarse analyzer **might** falsely warn on `safeRatio` if it forgets the relationship between `quota` and `reserved`. This **does not assert that any specific product will warn falsely**.

### 3.1. Path Diagram

```mermaid
flowchart TD
    S(["safeRatio(premium)"]) --> SP{"premium?"}
    SP -- "true" --> ST["quota=10; reserved=9"]
    SP -- "false" --> SF["quota=6; reserved=5"]
    ST --> SD["100 / (quota-reserved) = 100 / 1"]
    SF --> SD

    R(["riskyRatio(requested,premium)"]) --> RC{"requested < 0?"}
    RC -- "true" --> RR["return -1"]
    RC -- "false: requested >= 0" --> RP{"premium?"}
    RP -- "true" --> RT["denominator=requested"]
    RP -- "false" --> RF["denominator=requested+1 (int)"]
    RT --> RE["100 / denominator"]
    RF --> RE
    RE --> RX{"denominator == 0?"}
    RX -- "yes" --> EX["ArithmeticException"]
    RX -- "no" --> OK["Normal return"]
```

The `denominator == 0?` node in the diagram is a **check added by the analyst to reason about division**, not an `if` statement in the Java code.

## 4. Tracing a Real Error Path: `riskyRatio`

Let `R` be `requested` (`int`) and `P` be `premium` (`boolean`). To reach the division, execution must **not** enter the early return branch:

```text
PC_1 = ¬(R < 0) = (R >= 0)
```

The ternary expression `P ? R : R+1` creates two cases:

| Branch | Path Condition | Denominator at Sink | Can It Equal 0? |
| --- | --- | --- | --- |
| `P=true` | `R >= 0 ∧ P` | `R` | **Yes**, when `R=0` |
| `P=false` | `R >= 0 ∧ ¬P` | `R+1` in `int` | **No** for all `int` `R >= 0` |

### 4.1. Formulating the Dangerous Path

Branch `premium=true`:

```text
PC_sink = (R >= 0) ∧ P
Violation = (denominator == 0) = (R == 0)

Query = (R >= 0) ∧ P ∧ (R == 0)
      = SAT

Witness: R = 0, P = true
```

Expressed in Java steps:

```text
1. Call riskyRatio(0, true)
2. requested < 0 is false
3. premium is true
4. denominator = requested = 0
5. 100 / 0 -> ArithmeticException
```

This is a **true positive** for a “division by zero” rule if the warning describes this path accurately. No need to guess priority or rewrite everything: we already have a **concrete input** and a **matching constraint chain**.

### 4.2. Proving the Other Branch Does Not Divide by Zero

The `premium=false` branch has:

```text
PC_sink = (R >= 0) ∧ ¬P
Denominator = int32(R + 1)
Violation = (int32(R + 1) == 0)
```

Under 32-bit integer arithmetic, `R+1==0` has solution `R=-1` modulo `2^32`, which **contradicts** `R>=0`. Therefore, the `premium=false` branch cannot divide by zero.

**Very subtle detail:** never conclude `R>=0 ⇒ R+1>0` for Java `int`. When `R=Integer.MAX_VALUE`, `R+1` overflows to `Integer.MIN_VALUE`, which is **negative yet still non-zero**. What must be proved at this sink is **non-zero**, not “always positive”.

### 4.3. Writing a Before/After State Table per Branch

| Step | Accumulated Condition | Relevant Value | Assessment |
| --- | --- | --- | --- |
| Entry | `true` | `R` any `int`; `P` any boolean | Unknown |
| Past `if (R < 0)` via false edge | `R >= 0` | `R` non-negative | Path still reaches division |
| Choose `P=true` | `R >= 0 ∧ P` | `denominator = R` | Could be 0 |
| Check sink | `R >= 0 ∧ P ∧ R=0` | `denominator=0` | **SAT** |
| Java test | `R=0, P=true` | `100/0` | Throws `ArithmeticException` |

During triage, this table is usually far more informative than merely writing “variable could be zero”: it explains **why** it can be zero and **which branch** must be examined.

## 5. Tracing a Potentially Spurious Warning: `safeRatio`

`safeRatio` contains two **correlated** value pairs:

```text
If premium=true:   (quota,reserved)=(10,9)
If premium=false:  (quota,reserved)=(6,5)
```

On each branch:

```text
PC_true  = premium      => quota-reserved = 10-9 = 1
PC_false = ¬premium     => quota-reserved = 6-5  = 1
```

No path exists with `quota-reserved=0`. If the tool preserves the two states separately up to the sink, or maintains the relational invariant `quota=reserved+1`, it can prove the division safe.

### 5.1. Losing Correlation When Joining Intervals

A **non-relational** analyzer might merge the branches as follows:

```text
quota    ∈ [6,10]
reserved ∈ [5,9]

Independent interval analysis:
quota - reserved ∈ [6-9, 10-5] = [-3,5]
```

The interval `[-3,5]` **contains 0**. However, the pair `(quota=6,reserved=6)` allowed by independent intervals **never occurs** in the real program. A warning based solely on zero falling inside that interval is a **false positive** for this specific code.

| Representation | State Kept by Analyzer | Can It Imagine Zero Denominator? | Precision |
| --- | --- | --- | --- |
| Separate branches | `(10,9)` or `(6,5)` | No | Preserves correlation |
| Relational `quota-reserved=1` | Denominator always 1 | No | Sufficient for rule |
| Independent intervals | `quota∈[6,10]`, `reserved∈[5,9]` | Yes, **but spurious** | Conservative, loses info |

**Do not conclude an analyzer lost information during join merely from a rule name or severity.** Check the trace, abstract state, rule implementation, or run a comparative config experiment when supported by the tool.

### 5.2. A Hypothetical Trace Requiring Verification

Suppose a report prints:

```text
Rule: Possible division by zero
Method: safeRatio(boolean)
Sink: 100 / (quota - reserved)
quota ∈ [6,10]
reserved ∈ [5,9]
possible denominator = 0
```

This is a **self-constructed example**, not the report format of any specific product.

The reviewer should ask:

1. Does the trace point to **a concrete branch** producing `quota=reserved`?
2. If it claims `quota=6` and `reserved=6`, which branch assigned `reserved=6`?
3. Was the `premium` constraint dropped when the two branches converged?
4. Can we prove the invariant `quota-reserved=1` across **all** paths?
5. Is there any method mutating `quota` or `reserved` after the branch? In the current code, **no**.

After inspecting both paths, we conclude there is no division by zero. Yet if the same formula sat on a **heap modifiable by another thread**, or if a call with side effects sat between the assignment and the division, assumptions would need re-checking; do not blindly transfer conclusions about local primitives to every situation.

## 6. Truth Tables and Short-Circuiting: Which Branch Actually Runs?

In Java, `&&` and `||` evaluate left-to-right and **short-circuit**. Analyzers must preserve the condition of the earlier operand when deciding whether the later operand executes.

```java
static boolean safelyHasText(String text) {
    return text != null && !text.isBlank();
}

static boolean unsafeHasText(String text) {
    return text != null || !text.isBlank();
}
```

| Case | `text != null` | With `&&` | With `||` |
| --- | --- | --- | --- |
| `text == null` | `false` | RHS **does not run** → `false` | RHS **runs** → NPE |
| `text == ""` | `true` | `isBlank()` runs → result `false` | RHS **does not run** → `true` |
| `text == "ok"` | `true` | `isBlank()` runs → result `true` | RHS **does not run** → `true` |

Assume Java 11+ here for `String.isBlank()`.

The null-dereference path in `unsafeHasText` has the formula:

```text
PC = (text == null)              // LHS of || is false
Sink = text.isBlank()            // RHS must evaluate
Violation = (text == null)
PC ∧ Violation = SAT
```

Conversely, in `safelyHasText`, executing `text.isBlank()` requires `text!=null`. The null case **never reaches the sink**, even though `isBlank` sits on the same Java line.

### 6.1. A Guard After the Sink Cannot Protect the Earlier Sink

```java
static int wrongOrder(String value) {
    if (value.length() > 0 && value != null) {
        return 1;
    }
    return 0;
}
```

When `value==null`, `length` executes **before** `value != null`. A trace merely noting “the method has a null check condition” is insufficient; check **evaluation order and whether the condition dominates the sink**.

### 6.2. `return`, `throw`, and Exception Edges

```java
static int guardedDivision(int count) {
    if (count <= 0) {
        throw new IllegalArgumentException("count");
    }
    return 100 / count;
}
```

The **normal** path reaching the division has `count>0`. The `count<=0` path **already threw an exception** and cannot proceed to the division. If an analyzer mistakenly merges states before and after `throw`, it may warn about a spurious zero divisor; a sound trace must explicitly record the **abnormal termination**.

Similarly, a call may throw `IOException` and jump through `finally` or into `catch`; merely reading source lines top-to-bottom without an exception CFG can miss cleanup paths or real error paths.

## 7. Checking Assumptions: What Is Proved vs. What Is Trusted?

One of the most important tasks in result verification is separating three categories of information:

- **PROVEN:** consequences logically deduced from branches, assignments, and the semantic model under consideration.
- **ASSUMED:** contracts, annotations, summaries, or premises accepted by the tool from external sources or users.
- **UNKNOWN:** values/effects missing information, bounded by scope, unmodeled, or left undecided by the solver.

Example of an external method annotated non-null:

```java
String name = externalService.currentName();
return name.length();
```

If the analyzer trusts the contract “`currentName()` always returns non-null on normal completion”, it may **not report an NPE**. Yet that can be an **assumption** about the implementation, not proof that the library code was inspected. If the runtime implementation occasionally returns null, the wrong contract creates a **false negative** risk.

### 7.1. Matrix of Common Assumptions

| Assumption Type | Example | What If Wrong? | How to Check |
| --- | --- | --- | --- |
| **Entry point / precondition** | `amount > 0` assumed always true from callers | Misses 0 or negative inputs | Inspect all callers and external entry points |
| **Nullness contract** | Annotation states non-null return | Misses null dereference | Cross-check implementation, tests, and API docs |
| **Method summary** | Helper modeled as modifying no fields | Misses heap effects | Check body/callee/summary and aliasing |
| **Call graph** | Interface call has only implementation A | Misses buggy implementation B | Check dependency injection, dynamic dispatch, runtime types |
| **Library/native model** | Method neither throws nor has side effects | Misses real exception/state paths | Docs, bytecode, stubs/models |
| **Integer semantics** | `int` treated as unbounded mathematical integers | Wrong reasoning about overflow | Use Java 32-bit/bit-vector semantics and check boundaries |
| **Heap/alias** | Two fields or receivers treated as independent | Breaks correlations or misses alias writes | Check points-to, ownership, and field sensitivity |
| **Concurrency** | Only one thread mutates state | Misses races/interleavings | Confirm thread confinement, locks, happens-before |
| **Taint model** | Input treated as trusted or sanitizer valid | Misses dangerous flows | Check source, propagation, sanitizer, sink in context |
| **Analysis scope** | All relevant classes were scanned | Incomplete results due to excluded code | Check targets, classpath, and run status |

This is not a list claiming “all assumptions are wrong”. Many assumptions are **valid design contracts**. The key is that reviewers must know which assumptions are active so they **do not interpret results beyond what those assumptions permit**.

### 7.2. Models Can Be Conservative or Optimistic

When a callee's body is unavailable, an analyzer may:

1. Treat an `int` return as any `int`, reference returns as `MAYBE_NULL`, and heap as potentially mutated: **conservative** for those properties, prone to extra warnings.
2. Use a trusted summary/annotation to preserve precise relations and lower cost.
3. Assume the method “mutates nothing, throws nothing” without basis: **optimistic**, risking missed bugs.
4. Report `UNKNOWN` or `INCOMPLETE` rather than claiming safety when information is missing.

There is no single policy across all products/rules. When analyzing false positives or false negatives, determine **what the specific tool actually did** on unknown calls rather than guessing simply because the code calls a library.

## 8. Method Calls Can Invalidate Prior Constraints

Consider an object with a reference field:

```java
public final class CallbackExample {
    static final class Holder {
        String name;
    }

    static int lengthAfterCallback(Holder holder, Runnable callback) {
        if (holder.name == null) {
            return 0;
        }

        callback.run();
        return holder.name.length();
    }

    static int trigger() {
        Holder holder = new Holder();
        holder.name = "ok";
        return lengthAfterCallback(holder, () -> holder.name = null);
    }
}
```

Calling `trigger()` has a **real** NPE path:

```text
1. holder.name = "ok"
2. Check holder.name == null is false
3. callback.run() writes holder.name = null
4. holder.name.length() -> NullPointerException
```

Here we already know `holder` and `callback` are non-null inside `trigger`, so no null-receiver exception masks the path under study. Crucially, **the constraint from the guard at step 2 no longer holds after step 3**.

### 8.1. Tracing Heap and Aliasing

Let `ℓH` represent the `Holder` object:

```text
Before guard:
    H(ℓH.name) = NON_NULL

After false guard:
    H(ℓH.name) = NON_NULL

After actual callback.run():
    H(ℓH.name) = NULL

At sink:
    requires H(ℓH.name) != NULL -> violated
```

An analyzer that keeps `holder.name != null` from the guard yet **wrongly assumes the callback cannot alter the heap** will miss the NPE. That is a **false negative risk due to an inaccurate summary/side-effect model**.

Conversely, if a tool treats every callback as “able to mutate any field”, it may emit spurious warnings on callbacks that genuinely have no reference or path to `holder`. Eliminating such false positives requires **proving** the callback cannot mutate the relevant field, not relying solely on method names.

### 8.2. Bringing in Multithreaded Programs

Even without callbacks, a shared field can be modified by another thread between the check and the read. The Java Memory Model, `volatile`, monitors/`Lock`s, atomic snapshots, and ownership all affect whether a nullness conclusion remains valid.

Never equate a sequential proof over a local variable with a proof over a shared mutable field. **Invariance of the relationship between guard and sink is an assumption requiring verification** whenever side effects or concurrency exist.

## 9. Interprocedural Calls: Does the Guard Belong to Caller or Callee?

Example:

```java
static int normalize(int amount) {
    if (amount <= 0) {
        return 0;
    }
    return amount;
}

static int guarded(int amount) {
    if (amount <= 0) {
        return 0;
    }
    return 100 / normalize(amount);
}

static int unguarded(int amount) {
    return 100 / normalize(amount);
}
```

In `guarded`, paths reaching `normalize` already have `amount>0`. Inside the callee, the `amount<=0` branch is infeasible, so `normalize(amount)=amount>0`. The division is safe within this code's scope.

In `unguarded`, `amount=0` can enter the callee, return 0, and trigger NPE? **No**: this is **`ArithmeticException` from division by zero**, not NPE. Distinguishing the exact error type is the first step in reading a warning.

### 9.1. A Summary Can Make All the Difference

| Summary of `normalize` | In Caller `guarded` | Consequence |
| --- | --- | --- |
| Says only returns `int` | Could be 0 | Safety not yet proved |
| Says `return >= 0` | Still could be 0 | Possible spurious warning |
| Says `amount > 0 ⇒ return = amount` | Denominator definitely positive | Proves safety |
| Falsely says `return > 0` in all cases | Masks `amount=0` path in `unguarded` | Can cause false negative |

It is not automatically true that “inlining analysis” is always exact or “summaries” are always coarse. **Context sensitivity, path sensitivity, and abstract domain** determine whether the analyzer preserves caller constraints across callees.

### 9.2. Call Graph and Polymorphism

```java
interface DivisorPolicy {
    int divisor(int count);
}

final class PositivePolicy implements DivisorPolicy {
    public int divisor(int count) {
        return count == 0 ? 1 : count;
    }
}

final class IdentityPolicy implements DivisorPolicy {
    public int divisor(int count) {
        return count;
    }
}

final class PolicyConsumer {
    static int calculate(DivisorPolicy policy, int count) {
        return 100 / policy.divisor(count);
    }
}
```

With `count=0` and receiver `IdentityPolicy`, there is a division-by-zero path; with receiver `PositivePolicy`, there is no division-by-zero path from `count=0`. A trace picking only `PositivePolicy` must explain **why `IdentityPolicy` is infeasible** within the scanned entry points.

If the call graph omits a callable implementation, bugs can be missed. If the call graph includes an implementation unreachable in real context, the analyzer may produce spurious warnings. These questions concern **dynamic-type assumptions and call graph construction**, not just the semantics of division.

## 10. Checking Java Arithmetic and Exceptions Before Trusting the Solver

A warning on an arithmetic expression must examine **Java's exact value domain**.

### 10.1. `int` Overflow

```java
static boolean wrapsAround(int value) {
    return value + 1 < value;
}
```

With `value=Integer.MAX_VALUE`, `value+1` becomes `Integer.MIN_VALUE` under 32-bit `int` arithmetic, making the condition `true`. An analyzer using unbounded mathematical integers might wrongly deduce that `X+1<X` is unsatisfiable.

This is not a problem of the solver “not running long enough”; it is a **wrong assumption about operator semantics**.

### 10.2. Division, Arrays, and Auto-Unboxing

| Sink | Minimum Safety Condition | Exceptions to Consider |
| --- | --- | --- |
| `a / b` with `int` | `b != 0` | `ArithmeticException` if `b=0` |
| `array[index]` | `array != null` and `0<=index<array.length` | NPE or `ArrayIndexOutOfBoundsException` |
| `boxed + 1` with `Integer` | `boxed != null` before unboxing | NPE |
| `optional.get()` | `optional != null` and value present | NPE or `NoSuchElementException` |
| `Integer.parseInt(text)` | String is a valid representation within `int` range | `NumberFormatException` |

Do not conclude a trace is wrong simply because a branch is not visible in **source**: the compiler can generate auto-unboxing, array checks, or try-with-resources handling logic in bytecode. When a tool analyzes bytecode, map source lines to the actual instruction the rule treats as the sink.

### 10.3. What Do SAT, UNSAT, UNKNOWN, and Timeout Mean?

| Reasoning Outcome | What Can Be Stated | What Remains Unestablished |
| --- | --- | --- |
| **SAT** | Formula has a solution under the model | Solution is a real runtime path if the model has inaccurate approximations |
| **UNSAT** | Formula has no solution under the model | Model accurately covers all real behaviors, if flawed assumptions remain |
| **UNKNOWN** | Solver could not decide | Path is safe or dangerous |
| **Timeout** | Not solved within budget | Error condition is infeasible |
| **Not analyzed** | Rule/scope did not run on relevant code | No bugs exist |

**Do not equate UNSAT unconditionally with FALSE POSITIVE.** To refute a warning for the real program, you must be confident the **formula and model** faithfully capture relevant Java paths—including heap, external calls, overflow, exceptions, and concurrency where applicable.

## 11. A Step-by-Step Trace Verification Workflow

When encountering a finding, walk through these steps, recording both evidence and unknowns.

1. **Identify rule and sink.** Record rule name, Java/bytecode location, violation kind: NPE, division, array index, resource, or security sink.
2. **Check scope and run status.** Is the class/method an analysis target? Is the rule enabled? Did the job finish or time out, get skipped, or use a stale report?
3. **Write the sink's safety contract.** E.g., `denominator!=0`, `receiver!=null`, or SQL data not concatenated into syntax.
4. **Identify value origin.** Trace parameters, assignments, branches, fields, arrays, and callees producing the value at the sink.
5. **List branches in evaluation order.** Write `true/false` edges and the exact conditions needed to enter each edge; remember `&&`/`||`, ternary, `switch`, `return`, and `throw`.
6. **Accumulate the path condition.** Record states of individual variables, not just variable names; update symbolic expressions on reassignment.
7. **Look for contradictory constraints.** Does it simultaneously require `x>0` and `x<=0`, or combine values from mutually exclusive branches?
8. **List tool assumptions.** Summaries, annotations, call graph, nullness, heap/alias, Java integer semantics, threading, and libraries.
9. **Check state at the sink.** Check whether a genuine solution exists for `PC ∧ Violation`, or only a coarse abstract model containing spurious states.
10. **Attempt to reproduce the error path.** If a witness is found, create a test with inputs and state matching the trace's assumptions; if none is found yet, do not treat a negative test run as proof.
11. **Classify and fix the right cause.** For real bugs, fix guards, contracts, or code; for spurious warnings, clarify constraints/models or suppress narrowly with justification.
12. **Archive evidence and regression checks.** Record commit, JDK/analyzer/version, classpath, rule ID, configuration, trace path, assumptions, and verification results.

### 11.1. Warning Reading Sheet Template

```text
Finding ID / Rule:
Module / Class / Method:
Source or bytecode location:
Sink and safety requirement:
Initial assumptions and entry point:
Value origin:
Chosen branches in order:
Path condition (PC):
Heap/callee side effects:
Tool/library/annotation assumptions:
PC ∧ violation: SAT / UNSAT / UNKNOWN / not available
Witness or counterproof:
Scan completion and scope:
Decision: true positive / false positive / inconclusive
Fix, tests, or justification for suppression:
```

This sheet does not require every analyzer to emit an SMT model. If the tool only displays a few steps, you can **manually trace** the rest in source/bytecode, while distinguishing what was **reported by the tool** from what was **inferred by the reviewer**.

## 12. Complete Triage Example: Warning at Division

Suppose an **illustrative** report reads:

```text
Rule: POSSIBLE_ZERO_DIVISOR (hypothetical name)
Method: BranchTraceDemo.safeRatio(boolean)
Sink: 100 / (quota-reserved)
Abstract quota: [6,10]
Abstract reserved: [5,9]
Potential denominator: [-3,5]
```

### 12.1. Step 1 — Read the Condition at the Sink

Property to prove:

```text
quota - reserved != 0
```

Do not change this to “quota is always greater than 0”, because even when `quota>0`, two values could still be equal in another program.

### 12.2. Step 2 — Trace Back All Assignments

The code has exactly two pairs:

```text
premium=true:  quota=10, reserved=9
premium=false: quota=6,  reserved=5
```

### 12.3. Step 3 — Cross-Check Constraints Against the Trace

If the trace proposes `quota=6` and `reserved=6`, ask which branch assigned `reserved=6`. No branch does. That is a **spurious state** from joining independent intervals.

### 12.4. Step 4 — Check Assumptions That Could Alter the Conclusion

- `premium` is boolean; only two branches exist.
- `quota` and `reserved` are local `int`s, never reassigned after the `if`.
- No side-effecting call or other thread can write to **those two local primitives**.
- Both `10-9` and `6-5` stay within `int` range without overflow.
- Such a method takes no external data able to alter those literals.

Thus, both branches yield denominator 1. If the analyzer reported division by zero **solely because of independent intervals**, the warning is a false positive for this version of the code.

### 12.5. Step 5 — Contrast with a Real Warning

In `riskyRatio(0,true)`:

```text
requested = 0
requested < 0 = false
premium = true
denominator = requested = 0
100 / 0 -> ArithmeticException
```

This path has a witness, not an artifact of a join. The reasonable action is checking the contract: is `requested` allowed to be 0? If not, validate input; if so, redefine the calculation to handle a zero denominator intentionally.

### 12.6. Fixes Depending on Contract

If the API requires a positive count:

```java
static int ratioRequirePositive(int requested, boolean premium) {
    if (requested <= 0) {
        throw new IllegalArgumentException("requested must be positive");
    }
    int denominator = premium ? requested : requested + 1;
    return 100 / denominator;
}
```

In Java `int`, with `requested>0`, the non-premium branch can overflow at `requested=Integer.MAX_VALUE`: the denominator becomes `Integer.MIN_VALUE` (non-zero), yet the result may make no business sense. Hence, **blocking division by zero is not enough to guarantee all other arithmetic properties**.

If the API allows `requested=0`, it could return a sentinel, a result type expressing “cannot compute”, or a business-specific rule; never pick returning 0 just to silence a warning.

## 13. Reproducing Tests and Counterproofs

JUnit 5 example corresponding to `BranchTraceDemo`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class BranchTraceDemoTest {
    @Test
    void safeRatioIsSafeOnBothBooleanBranches() {
        assertEquals(100, BranchTraceDemo.safeRatio(true));
        assertEquals(100, BranchTraceDemo.safeRatio(false));
    }

    @Test
    void riskyRatioHasAConcreteZeroDivisor() {
        assertThrows(ArithmeticException.class,
                () -> BranchTraceDemo.riskyRatio(0, true));
    }

    @Test
    void riskyRatioNormalPathsCanReturn() {
        assertEquals(-1, BranchTraceDemo.riskyRatio(-1, true));
        assertEquals(50, BranchTraceDemo.riskyRatio(2, true));
        assertEquals(33, BranchTraceDemo.riskyRatio(2, false));
        assertEquals(100, BranchTraceDemo.riskyRatio(0, false));
    }

    @Test
    void callbackMayInvalidateEarlierNullCheck() {
        assertThrows(NullPointerException.class, CallbackExample::trigger);
    }
}
```

In `safeRatio`, the two test cases simultaneously test **the entire boolean domain of its sole parameter**; the safety conclusion for division is reinforced by reasoning over both branches. In `riskyRatio`, the test cases represent only **some** `int` values; they do not mean all inputs were tested.

At this Knowledge authoring step, the code is provided for learners to practice; **no build, JUnit, or Content QA run has been executed**.

### 13.1. If a Test Fails to Reproduce the Warning

Do not rush to mark “false positive”. Possibly:

- The test did not traverse the exact **branch** described by the trace.
- Mocked data differs from production state or caller contracts.
- The bug depends on aliasing, callbacks, external environment, or thread interleaving.
- The tool used an overly broad approximation and no real witness exists.
- The analyzer genuinely found a bug, yet the test failed to initialize required conditions.

To refute a warning, you need a **counterproof for all relevant feasible paths** or clear determination that the **rule's applicability premises are unmet**, not merely showing one run threw no exception.

## 14. Reading Results in IDE, Build, and CI

### 14.1. IDE

IDEs usually show warnings next to a source line. Prioritize inspecting the **state-creating lines**, interprocedural call paths, and nullness/range info provided by the plugin. If there is only a “possible null” tooltip, manually construct guards and checks as shown above.

An IDE may analyze open files or an unbuilt code snapshot out of sync with CI. Do not use a warning discrepancy between IDE and pipeline as proof one side is wrong without checking source snapshots, dependencies, and rule configurations.

### 14.2. Build

Check whether the tool runs on source or bytecode. For bytecode, auto-unboxing, exception edges, and try-with-resources may be represented differently by the compiler than in `.java` text. Confirm exact JDK, version, classpath, and class target. A trace pointing to line numbers must be matched against an artifact from the same revision.

If a warning disappears after switching build profiles, possible reasons include:

- The tool gained extra data and proved the old path infeasible.
- Files/classes/rules were excluded from scope.
- Dependencies or method summaries changed.
- Different suppressions, baselines, or filters applied.
- The job did not complete or used a stale report.

### 14.3. CI

A practical recording template:

| Field | Information to Record |
| --- | --- |
| **Code** | Commit SHA, module, FQN of class/method |
| **Tool** | Analyzer name/version and rule ID |
| **Build** | JDK, source/bytecode target, dependencies/classpath |
| **Scope** | Source sets, excludes, entry points, inspected classes/methods |
| **Run** | Completed, incomplete, timeout, skipped, cached |
| **Trace** | Source values, branch conditions, sink, method/heap effects |
| **Assumptions** | Annotations, contracts, library models, concurrency model |
| **Verdict** | True positive, proved false positive, or inconclusive |
| **Action** | Code fix, regression tests, model improvement, or justified suppression |

**Green CI does not mean “all paths are safe”.** Quality gates may only block findings above a severity threshold or new issues; other findings may sit in a baseline. Examine raw reports and analysis completion status, not just pass/fail.

## 15. Self-Check Exercises

**Question 1.** In `riskyRatio`, what condition leads to the division?

**Answer:** Execution must take the false edge of `requested < 0`, meaning `requested>=0`. The program then selects the `premium` branch to determine the denominator.

**Question 2.** What is a concrete witness for division by zero in `riskyRatio`?

**Answer:** `requested=0, premium=true`. The denominator equals 0 and the division throws `ArithmeticException`.

**Question 3.** Why can we not conclude the `premium=false` branch always has a positive denominator?

**Answer:** `requested+1` can overflow `int` when `requested=Integer.MAX_VALUE`, wrapping to `Integer.MIN_VALUE`. That branch still never has a zero denominator when `requested>=0`.

**Question 4.** Why might an analyzer using independent intervals warn on `safeRatio`?

**Answer:** It retains `quota∈[6,10]` and `reserved∈[5,9]` and infers their difference lies in `[-3,5]`, which contains 0. Yet the only actual pairs are `(10,9)` and `(6,5)`, whose difference is always 1.

**Question 5.** When `PC ∧ violation` is SAT, can we always find a real runtime error path?

**Answer:** Not necessarily. If the formula was constructed from overly broad abstract states, wrong aliases, or inaccurate library assumptions, the solution may describe a spurious state; feasibility must be checked against Java code.

**Question 6.** Does `UNSAT` from a solver automatically prove safety when a tool models `int` as unbounded integers?

**Answer:** Not for all Java properties. UNSAT only holds relative to the model; for overflow, an unbounded-integer model can wrongly prune away real paths.

**Question 7.** In `safelyHasText`, when is `!text.isBlank()` evaluated?

**Answer:** Only when `text != null` is true. That is the short-circuiting effect of `&&`.

**Question 8.** Why is `holder.name != null` before `callback.run()` insufficient to guarantee `holder.name.length()` is safe?

**Answer:** The callback can mutate the same object via aliasing, setting the field to null between the guard and the sink. Interprocedural side-effect modeling is required.

**Question 9.** If a method has a non-null return annotation, has the analyzer verified its implementation?

**Answer:** Not by default. The analyzer may **trust the annotation as a contract**. If the contract is wrong, analysis may miss NPEs.

**Question 10.** Why is a trace stating “may be null” not enough to conclude false positive?

**Answer:** You must check whether a real path carries null to the sink. “May be null” could represent either a feasible bug or a spurious state after a join; analyze branch conditions, aliases, and assumptions.

**Question 11.** If a tool times out and reports no issues, what is the right conclusion?

**Answer:** No safety proof exists for the unanalyzed portion; the result is **incomplete/inconclusive**, not “proved bug-free”.

**Question 12.** When handling a security taint warning, what additional conditions besides Java branches must be found?

**Answer:** Untrusted source, taint propagation path, whether any sanitizer is effective for the specific sink, call graph, library models, and whether real data can reach the sink.

**Question 13.** Why can looking only at line numbers in a stack-like trace mislead?

**Answer:** Line numbers do not fully encode branch conditions, state transformations, exception edges, heap aliases, or callee contracts. You must reconstruct states and `PC` along the described path.

**Question 14.** When should a warning be suppressed?

**Answer:** Only after obtaining evidence that the rule does not apply or the violating path is infeasible within the relevant scope, accompanied by a specific rationale note. Never suppress merely because a few runs showed no errors.

## Key Takeaways

- **A useful trace needs paths and states:** entry → branches → assignments/heap → calls → sink. A list of line numbers is insufficient.
- **Accumulate path conditions** to separate truly feasible error paths from spurious states caused by joins or overly coarse summaries.
- **Verify assumptions** about contracts, annotations, Java numeric types, callees, aliases, concurrency, and scope before trusting SAT/UNSAT conclusions or a warning.
- **True positives** need feasible error paths; **false positives** need counterproofs; **UNKNOWN/incomplete** is not a claim of safety.
- For Java in **IDE, build, and CI**, record **rule ID → branch conditions → models/assumptions → counterexample or proof → decision and tests**, so fixes or suppressions remain auditable.
