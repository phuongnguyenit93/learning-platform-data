# Analysis Inlining vs. Using Summaries

## Learning Objectives

A method call can hide facts critical to static analysis: whether a return value may be zero, whether a parameter is checked for null, whether an object's state is mutated, which exceptions may escape, or whether untrusted data reaches a sensitive operation. Looking solely at statements in the **caller**, a tool cannot always answer these questions.

In **interprocedural analysis**, two common approaches are:

- **Analysis inlining**: stepping into the **callee**'s body at the call site and analyzing the paths inside it under the current context.
- **Using summaries** (*function/method summaries*): replacing re-traversal of the entire callee body with an abstract description of the method's inputs, outputs, exceptions, and effects.

This belongs to the **Interprocedural Analysis** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The lesson connects with CFGs, data flow, abstract interpretation, symbolic execution, security warnings, and running Java tools in IDE, build, and CI.

After this lesson, you can:

1. Distinguish **analysis inlining** from **compiler/JIT optimization inlining**, as well as from isolated single-method analysis.
2. Describe propagating state from caller arguments to callee parameters and bringing return info, exceptions, and side effects back to the caller.
3. Construct a **summary** containing preconditions, return-value relations, object effects, and abnormal exits.
4. Identify when a coarse summary loses constraints at a **specific call site**, causing false positives; and when an accurate summary suffices to avoid inlining.
5. Explain trade-offs in speed, reusability, context sensitivity, recursion, polymorphic calls, and libraries.
6. Read an interprocedural warning and determine whether to inspect the callee body, the summary, or call graph assumptions.

## 1. A Call Is an Information Boundary

Short example:

```java
static int doubleOrZero(int value) {
    if (value < 0) {
        return 0;
    }
    return value * 2;
}

static int caller(int amount) {
    int result = doubleOrZero(amount);
    return 100 / result;
}
```

In `caller`, the denominator does not come from a literal or local assignment, but from the result of `doubleOrZero(amount)`. To assess the possibility of **division by zero**, the analyzer must know something about the called method.

- If `amount < 0`, `doubleOrZero` returns 0 and `caller` divides by 0.
- If `amount == 0`, the method also returns 0.
- If `amount > 0`, `int` multiplication can **overflow**; one must not automatically infer the result is always positive solely because `amount` is positive. Here, for positive numbers, multiplying by 2 cannot produce exact 0 in `int`, yet it can yield a negative result due to overflow.

The point to remember is not the specific arithmetic of multiplying by 2, but that **the contract and behavior of the callee directly determine safety in the caller**. A tool can expand the body to compute on the spot at the call site, or use facts inferred and stored beforehand.

### Glossary Table

| Concept | Meaning | Example |
| --- | --- | --- |
| **Caller** | Method containing the call | `caller` |
| **Callee** | Method being called | `doubleOrZero` |
| **Call site** | Specific location of the call statement | `doubleOrZero(amount)` |
| **Actual argument** | Argument expression at the call site | `amount` |
| **Formal parameter** | Parameter declared in the callee | `value` |
| **Return value** | Value passed back by the callee | `result` receives the outcome |
| **Side effect** | Observable change beyond the return value | Writing an object field, closing a stream |
| **Summary** | Abstract description for reasoning about a call | `value < 0 ⇒ return = 0` |

## 2. What Is Analysis Inlining?

**Analysis inlining** means that at a call site, the analyzer follows control flow into the callee body as if the callee's operations were spliced into the caller's analysis. Input states are **bound to callee parameters**, and when the callee exits, results return to the point after the call.

Conceptual steps:

1. Encounter a call in the caller and identify possible callees.
2. Map **actual arguments → formal parameters**, along with relevant receiver/heap state.
3. Analyze the callee's CFG or symbolic paths under the known input constraints.
4. Separate and process **normal return** paths, **thrown exceptions**, and object/state effects.
5. Map the return result and post-call heap back to the caller.
6. Resume analysis at the statement following the call site, or on the appropriate exception edge.

```mermaid
flowchart LR
    A["Caller: x has constraints"] --> C["Call site: helper(x)"]
    C --> P["Bind callee parameter to value of x"]
    P --> B{"Analyze branches inside helper"}
    B --> R["Normal return + heap state"]
    B --> T["Throw / exceptional exit"]
    R --> N["Continue caller after call"]
    T --> X["Caller's exceptional edge"]
```

**Do not confuse with compiler inlining:** a compiler or JIT may replace a call with callee code to optimize runtime execution speed. *Analysis inlining* is a choice made by the **analysis tool** to understand program behavior; it does not necessarily alter source, bytecode, or machine code, nor does any runtime optimization have to occur.

An analyzer operating on bytecode can still inline **in its reasoning** by stepping into the target method's CFG. Literally copying Java lines of the callee into the caller is not required.

## 3. Core Example: Same Callee, Two Different Call Sites

Consider the following Java code:

```java
public final class QuantityAnalysis {
    private QuantityAnalysis() {}

    static int clampNonNegative(int value) {
        if (value <= 0) {
            return 0;
        }
        return value;
    }

    static int guardedUnitCost(int requested) {
        if (requested <= 0) {
            return 0;
        }
        int quantity = clampNonNegative(requested);
        return 100 / quantity;
    }

    static int uncheckedUnitCost(int requested) {
        int quantity = clampNonNegative(requested);
        return 100 / quantity;
    }
}
```

Here, `clampNonNegative` has simple behavior, touches no heap, causes no side effects, and throws no exceptions along ordinary integer paths:

```text
if value <= 0:  return 0
if value > 0:   return value
```

The difference lies in the **context of the call site**:

| Caller | Constraint right before call | Callee result | Division |
| --- | --- | --- | --- |
| `guardedUnitCost` | `requested > 0` because the `requested <= 0` branch already returned | `quantity = requested > 0` | **No division by 0** |
| `uncheckedUnitCost` | No guard filtering out `requested <= 0` | `quantity = 0` when `requested <= 0` | **Can divide by 0** |

Example inputs:

```java
QuantityAnalysis.guardedUnitCost(5);    // 20
QuantityAnalysis.guardedUnitCost(0);    // 0, early return
QuantityAnalysis.guardedUnitCost(-3);   // 0, early return

QuantityAnalysis.uncheckedUnitCost(5);  // 20
QuantityAnalysis.uncheckedUnitCost(0);  // ArithmeticException
QuantityAnalysis.uncheckedUnitCost(-3); // ArithmeticException
```

### 3.1. Inlining at the Guarded Call Site

Suppose input `requested = Q` is a symbolic `int`. After:

```java
if (requested <= 0) {
    return 0;
}
```

paths still reaching the call carry the constraint:

```text
PC_call = (Q > 0)
```

When inlining `clampNonNegative(Q)`:

```text
Callee parameter: value = Q

Callee true branch:
    PC = (Q > 0) ∧ (Q <= 0)    -> UNSAT / infeasible

Callee false branch:
    PC = (Q > 0) ∧ (Q > 0)     -> feasible
    return Q

Back in caller:
    quantity = Q
    quantity > 0
```

At `100 / quantity`, the analyzer already knows the denominator is **nonzero**. In this specific code, no overflow or transformation changes `quantity`.

### 3.2. Inlining at the Unguarded Call Site

For `uncheckedUnitCost(Q)`, the initial condition does not restrict the sign of `Q`:

```text
PC_call = true

Callee true branch:
    Q <= 0
    return 0

Callee false branch:
    Q > 0
    return Q
```

After returning to the caller:

```text
Path 1: Q <= 0, quantity = 0
Path 2: Q > 0,  quantity = Q > 0
```

Path 1 can reach the division with a zero denominator. A capable tool can generate counterexample `Q = 0`, matching actual Java execution.

### 3.3. Comparison Diagram of the Two Call Sites

```mermaid
flowchart TD
    G["guardedUnitCost(Q)"] --> GC{"Q <= 0?"}
    GC -- "true" --> GR["return 0"]
    GC -- "false: Q > 0" --> GCall["clampNonNegative(Q)"]
    GCall --> GResult["Callee <= 0 branch infeasible: return Q"]
    GResult --> GSafe["100 / Q, Q > 0: no division by 0"]

    U["uncheckedUnitCost(Q)"] --> UCall["clampNonNegative(Q)"]
    UCall --> UQ{"Q <= 0?"}
    UQ -- "true" --> UZero["return 0: quantity = 0"]
    UQ -- "false" --> UPositive["return Q > 0"]
    UZero --> UError["100 / 0: ArithmeticException"]
    UPositive --> USafe["100 / Q: no division by 0"]
```

**Conclusion:** inlining allows the same callee to be analyzed under **different constraints at each call site**. That often preserves precise information that an overly simple summary would drop.

## 4. What Is a Method Summary?

A **method summary** is an abstract representation enabling inference of a method's effects **without traversing its entire body at every call site**.

A summary can describe:

- **Preconditions:** constraints on parameters, receiver, or heap.
- **Return value:** constants, numeric intervals, parameter relations, or nullness/taint attributes.
- **Exceptions:** when throws can occur and which exception types are modeled.
- **Heap effects:** fields/objects that may be read, written, or have state altered.
- **Other effects:** resources closed/opened, locks, sink calls, or security properties.

There is no single summary format across all tools. In data-flow analysis, a summary can be viewed as a reusable **abstract state transformer**:

```text
Summary_f : abstract input state -> abstract normal/exceptional outcomes
```

In symbolic analysis, a summary can be a relation between input and output values; in rule-based systems, it may consist of annotations/contracts such as "normal return is non-null," "first parameter propagates taint to result," or "method always throws on invalid input."

### 4.1. Coarse Summary vs. Relational Summary

For `clampNonNegative`, a **sound but coarse** summary is:

```text
normal return: result >= 0
does not modify heap
```

This summary suffices to rule out negative results, yet **cannot rule out 0**. Applied directly in `guardedUnitCost`, the analyzer knows `requested > 0` yet knows only `quantity >= 0`, so it may still warn about division by zero at `100 / quantity`.

A **more precise summary preserving the relation with the argument**:

```text
if value <= 0, result = 0
if value > 0,  result = value
does not modify heap
```

Applying this relational summary at the `requested > 0` call site makes only the second branch feasible, yielding `result = requested > 0`. The analyzer proves the denominator is nonzero **without opening the callee body**.

| Summary form | What is inferred when `requested > 0` | Proves division is safe? |
| --- | --- | --- |
| Knows only return type `int` | Result could be any `int` | No |
| `return >= 0` | Result in non-negative range, could still be 0 | Not yet |
| Conditional relation with parameter | `return = requested > 0` | **Yes**, in this example |

**Key lesson:** using summaries does not automatically mean lower precision. A summary retaining the needed relations can reach the same conclusion as inlining. What decides precision is **summary expressiveness, the abstract domain, and how it is applied at the call site**.

### 4.2. Summary of a Method That Throws Exceptions

Consider:

```java
static int requirePositive(int amount) {
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    return amount;
}

static int costPerUnit(int total, int amount) {
    int divisor = requirePositive(amount);
    return total / divisor;
}
```

Illustrative summary:

```text
Input: amount = A

Normal outcome:
    A > 0
    return = A

Exceptional outcome:
    A <= 0
    throw IllegalArgumentException

Heap effect:
    does not write/mutate object state
```

In `costPerUnit`, only the **normal return path** continues to the division. The `amount <= 0` path exited abnormally, so `divisor = 0` cannot enter a normal path to trigger a spurious warning. A tool retaining only "`requirePositive` returns `int`" or carelessly merging normal and exceptional outcomes can lose this guarantee.

## 5. Propagating Information Through a Summary at a Call Site

Applying a summary is not merely "reading a comment string." It requires matching the **caller context** with the summary's input conditions:

```text
Caller call site:
    quantity = clampNonNegative(requested)
    Caller PC: requested > 0

Bind:
    summary.value := caller.requested

Select summary branches:
    (requested > 0) ∧ (value <= 0)  -> infeasible
    (requested > 0) ∧ (value > 0)   -> feasible

Postcondition:
    quantity = requested > 0
```

When a method involves object state, the summary must also match **receiver**, heap locations, alias relations, and field updates. At polymorphic calls, it must account for **possible call targets** rather than just one hoped-for implementation.

### 5.1. Summaries Must Not Store Only the Return Value

Example of heap effects:

```java
public final class ConfigExample {
    static final class Config {
        int divisor;
    }

    static void fixZero(Config config) {
        if (config == null) {
            throw new IllegalArgumentException("config");
        }
        if (config.divisor == 0) {
            config.divisor = 1;
        }
    }

    static int calculate(Config config) {
        fixZero(config);
        return 100 / config.divisor;
    }
}
```

A summary saying **only that `fixZero` returns `void`** tells the caller nothing about `config`'s state. A useful summary must model:

```text
If config == null:
    exceptional exit: IllegalArgumentException

If normal exit:
    config != null
    config.divisor != 0
    if initial divisor == 0, field is set to 1
    if initial divisor != 0, field stays unchanged
```

In a single-threaded program with no unmodeled interference between the call and the division, `config.divisor != 0` suffices to rule out division by zero. **If the object is shared and another thread can modify `divisor` concurrently**, that assumption may no longer hold. Summaries must be interpreted within the semantics and concurrency model supported by the tool.

In Java, object references are passed **by value**, yet caller and callee can still point to the same object. Updating `config.divisor` in the callee is observable in the caller; that is why heap effects cannot be ignored.

### 5.2. Security Data-Flow Summaries

In *taint* analysis, a method that forwards or concatenates untrusted input can have a summary:

```text
String decorate(String input):
    taint(return) depends on taint(input)
    not treated as a sanitizer
```

Example:

```java
static String buildSql(String owner) {
    return "SELECT id FROM accounts WHERE owner = '" + owner + "'";
}

static void queryAccount(java.sql.Connection connection, String userInput)
        throws java.sql.SQLException {
    String sql = buildSql(userInput);
    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet results = statement.executeQuery(sql)) {
        while (results.next()) {
            System.out.println(results.getLong("id"));
        }
    }
}
```

If `userInput` comes from an untrusted HTTP source, the analyzer can follow the summary **taint propagates from `owner` to the returned string**, then to sink `executeQuery`. Taint crossing two methods highlights the importance of interprocedural analysis. This indicates a **SQL injection risk path**, not proof that the system has already been exploited. In real applications, use parameterized queries (`PreparedStatement`) instead of concatenating input values directly into SQL syntax.

A wrong summary claiming "this function cleans input" can cause **false negatives**, while a coarse summary claiming "every result from helpers is tainted" increases **false positives**. You need to know how sources, sinks, sanitizers, and APIs are modeled.

## 6. Comparing Inlining and Summaries: When to Use Which?

| Aspect | Analysis inlining | Using summaries |
| --- | --- | --- |
| Mechanism | Enters and analyzes callee CFG/body at call site | Applies a precomputed or declared description |
| Caller context | Typically leverages call-site constraints directly | Depends on whether the summary retains relations/context sensitivity |
| Result reuse | May re-analyze callee many times without caching | One summary can be reused across many call sites |
| Cost when callee is large and called often | Can grow substantially | Usually cheaper if summaries are compact |
| Precision | Can be high at the call site, still bounded by domain and depth limits | Can be very high with expressive summaries; coarse if too much is merged |
| Libraries without bodies | Hard or impossible to inline directly | Can use contracts, stubs, library models |
| Recursion | Prone to unbounded expansion without bounds | Can iterate summaries to a fixed point or use specialized techniques |
| Code changes | Must re-analyze affected regions | Must recompute/invalidate dependent summaries and caches |
| Debugging warnings | Easy to view path inside callee body if trace is emitted | Requires knowing meaning, assumptions, and origin of the summary |

**Neither option always wins across all problems.** Real tools commonly **combine** both: inline small helpers at the call site, and use summaries for large libraries, heavily called methods, or recursive SCCs. Summaries can also be synthesized from one inlined pass and then reused.

### 6.1. Example of Reuse Benefits

Suppose `validate` contains 30 branches and is called from 500 sites. Expanding all branches of `validate` at every call site could generate an enormous number of paths/states. If a summary is accurate enough for the checked rule, the tool can compute the summary once (or for a bounded number of contexts) and apply it at all call sites.

However, if `validate`'s result strongly depends on caller conditions, a single overly coarse summary can lose key facts. In such cases, **parameterized summaries** or **context-sensitive summaries** are a better strategy.

### 6.2. A Summary Can Be Context-Independent or Context-Sensitive

- **Context-insensitive summary:** merges callee behavior across callers; usually compact, yet prone to including states that never occur at a given call site.
- **Parameterized summary:** states general input–output relations, such as `value > 0 ⇒ result = value`, automatically specializing upon application.
- **Context-sensitive summary:** computes/stores separate summaries by call string, receiver type, abstract argument values, or other features.

Similarly, **inlining does not automatically guarantee path sensitivity**. An analyzer might step into a callee body and then join branches prematurely, losing key relationships anyway. Path sensitivity, context sensitivity, and numeric domain precision are separate axes.

## 7. Call Graphs and Polymorphic Calls Affect Both Strategies

To inline or apply a summary, the analyzer must first know **possible callees**. For `static`/`private` calls and non-dynamically-dispatched cases, the target is usually clear. With interfaces or overrides, one call site can have multiple implementations:

```java
interface Normalizer {
    int normalize(int value);
}

final class StrictNormalizer implements Normalizer {
    public int normalize(int value) {
        return value <= 0 ? 1 : value;
    }
}

final class PermissiveNormalizer implements Normalizer {
    public int normalize(int value) {
        return value <= 0 ? 0 : value;
    }
}

final class NormalizerUsage {
    static int compute(Normalizer normalizer, int requested) {
        int count = normalizer.normalize(requested);
        return 100 / count;
    }
}
```

If `normalizer` can be `PermissiveNormalizer`, input `requested = 0` can lead to division by zero. If only `StrictNormalizer` is possible and the receiver is definitely non-null, the division has no zero-denominator risk in the studied code.

An interprocedural analyzer must:

1. Determine **possible call targets** from the call graph.
2. Inline each target, or apply each target's summary.
3. Combine results appropriately with receiver possibilities and caller constraints.

If the call graph **misses** a real target, the tool risks **missing bugs**. If it **over-includes** implementations never instantiated or passed, some warnings may be false positives. Reflection, dynamic proxies, dependency injection, and dynamic class loading make target resolution harder; summaries alone do not solve call graph construction.

## 8. Recursive Cycles, Depth Bounds, and Fixed Points

Two methods can call each other, or one method can call itself:

```java
static int countdown(int n) {
    if (n <= 0) {
        return 0;
    }
    return 1 + countdown(n - 1);
}
```

We **cannot infinitely expand** `countdown`'s body for all `n`. A tool can:

- Bound inlining depth or recursion unrolling count, then fall back to a conservative abstract value.
- Compute summaries per **strongly connected component** (SCC) of the call graph, iterating to a **fixed point**.
- Use widening or other convergence techniques for infinite ascending chains.
- Infer invariants/relations via abstract interpretation or bounded symbolic reasoning.

Note: the illustrative Java code can throw `StackOverflowError` for very large positive `n` due to recursion depth, and `int` arithmetic can have overflow semantics. A summary stating only "returns a count" while ignoring stack limits, exceptions, or abnormal paths is **insufficient** if a rule specifically checks those hazards.

Therefore, interpret summaries within **the scope of the property being checked** and the analysis bounds; no simple summary automatically captures every aspect of the JVM.

## 9. Soundness and Limits of Summaries

A **sound** summary for a given rule must cover the callee's real outcomes within the modeled scope. When exact behavior is unknown, the analyzer may be forced to retain extra possibilities.

Example:

```text
Accurate relational summary:
    x <= 0 -> result = 0
    x > 0  -> result = x

Coarse summary that omits no values:
    result >= 0

Wrong summary that can miss bugs:
    result > 0    // False when x <= 0
```

In `uncheckedUnitCost`, the last summary can cause the analyzer to **suppress warning** about division by zero even though `requested=0` is a real counterexample. That is no longer "conservative approximation causing false positives," but an **unsound model causing false negatives**.

In `guardedUnitCost`, the coarse summary `result >= 0` still covers all actual possibilities, yet can prevent the tool from proving the denominator nonzero. Thus:

| Kind of information | In `guardedUnitCost` | In `uncheckedUnitCost` |
| --- | --- | --- |
| Sufficiently precise inlining | Proves safety | Detects real risk |
| Accurate relational summary | Proves safety | Detects real risk |
| Coarse summary `return >= 0` | May warn falsely | Still can warn of risk |
| Wrong summary `return > 0` | May not warn, yet invalid across all callers | **May miss real bug** |

Do not conclude every specific tool always produces this exact table: tools use different domains, rules, and heuristics. The table illustrates the technical cause of **retaining or losing information**.

### 9.1. Summary Quality Depends on Version and Environment

A summary computed from an older callee version becomes untrustworthy when code, dependencies, annotations, or framework behavior change. In cached or *incremental analysis* systems, there must be a mechanism to **invalidate summaries** by dependency and context.

Similarly, if an analyzer sees only part of the classpath or fails to load library bytecode, it may fall back to substitute models. When investigating a warning, record the exact classes/JARs/revisions and settings that produced or selected the summary.

## 10. From Warning to Evidence: Reading an Interprocedural Trace

Suppose at `guardedUnitCost` we see a warning:

```text
Rule: Possible division by zero
Caller: guardedUnitCost(int)
Call: clampNonNegative(requested)
Sink: 100 / quantity
Possible quantity: [0, Integer.MAX_VALUE]
```

This is a **hypothetical report sample**, not the fixed format of any single analyzer. Investigate:

1. **What does the caller know before the call site?** The `requested <= 0` branch already executed `return`, so remaining paths have `requested > 0`.
2. **What does the callee do for positive inputs?** `clampNonNegative` returns the argument itself, not 0.
3. **Does the current summary preserve relations?** Interval `[0, Integer.MAX_VALUE]` only says non-negative, not enough to exclude 0.
4. **Is the error path reproducible?** Getting `quantity=0` requires `requested<=0` in the callee; yet the caller rules out that condition before calling.
5. **Assessment:** for the side-effect-free code studied, the division-by-zero path in `guardedUnitCost` is infeasible. A warning based purely on an overly coarse summary may be a **false positive**.

If a similar warning appears in `uncheckedUnitCost`:

```text
requested = 0
clampNonNegative(0) = 0
100 / 0 -> ArithmeticException
```

This is a **true positive** when the rule accurately describes division-by-zero possibility. Do not suppress both merely because they share the same callee.

### 10.1. Common Causes to Check

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Division-by-zero warning in guarded caller | Summary tracks only non-negative range, losing `return = input` for positive inputs | Inspect caller guard, callee body, postconditions, and analysis bounds |
| Bug missed in unguarded caller | Wrong summary claims result is always positive, or misses right callee | Construct `requested=0`, check call graph/model |
| Null warning after null-checking helper | Retains only return type or ignores throwing path | Inspect normal/exceptional outcomes and nullness contract |
| Warning after `void`-returning helper | Fails to model side effects on fields/heap | Check receiver, aliases, and heap summary |
| Warning occurs only with interfaces | Call graph has multiple implementations | List targets actually feasible at the call site |
| Warning changes when changing dependencies/JDK | Summaries, bytecode, or source out of sync | Inspect artifacts, classpath, caches, and CI config |

## 11. Integrating Strategies into IDE, Build, and CI

Some Java tools work on **source/AST during compilation**, some on **bytecode**, and some build intermediate representations with interprocedural data-flow models. One cannot deduce whether a tool "always inlines" or "always uses summaries" merely from whether it scans source or bytecode.

A sensible workflow:

- **In IDE:** prioritize fast feedback; simple rules may run intraprocedurally, while others use summaries/cached data or inline small callees.
- **In build/pull requests:** use complete classpaths and consistently configured checks; prioritize new warnings and preserve data/call paths when tools support them.
- **In deep CI scans:** can increase interprocedural budget, exploration depth, context sensitivity, or library modeling per tool/rule.
- **During security review:** examine untrusted data *sources*, intermediate helpers, sanitizers, and sinks; check which summaries propagated or broke taint paths.

When recording reports, useful facts include **rule ID, caller/callee, call site, input conditions, normal/exceptional paths, side effects, classpath/artifact versions, and suppression rationale if any**. That enables the team to reproduce or re-evaluate when code or summaries change.

### Additional Tests for Both Callers

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class QuantityAnalysisTest {
    @Test
    void guardedCallerNeverDividesByZero() {
        assertEquals(0, QuantityAnalysis.guardedUnitCost(0));
        assertEquals(0, QuantityAnalysis.guardedUnitCost(-3));
        assertEquals(20, QuantityAnalysis.guardedUnitCost(5));
    }

    @Test
    void uncheckedCallerCanDivideByZero() {
        assertThrows(ArithmeticException.class,
                () -> QuantityAnalysis.uncheckedUnitCost(0));
        assertThrows(ArithmeticException.class,
                () -> QuantityAnalysis.uncheckedUnitCost(-3));
    }
}
```

These tests illustrate specific cases. For `guardedUnitCost`, absence of division by zero for **all `int requested`** is proved by the guard and callee body, not solely by three test cases. Tests were not executed while authoring this lesson; the example is provided for learners to verify in a project with JUnit 5.

## 12. Checklist: Choosing Inlining or Summaries During Investigation

| Question | If answer is "yes" | Action |
| --- | --- | --- |
| Is the callee small, body available, with few branches? | Can be analyzed directly at low cost | Try inlining / detailed call trace |
| Is the callee invoked in many places? | Re-analysis can be expensive | Prefer reusable summaries |
| Does the caller have special guards? | Outcome depends on context | Use relational summaries, context sensitivity, or inlining |
| Are there exceptions or field mutations? | Return value alone is insufficient | Require normal/exceptional and heap summaries |
| Is the callee a virtual/interface method? | May have multiple targets | Inspect call graph and per-target summaries |
| Is there recursion, call cycles, or large libraries? | Deep inlining may blow up cost | Check fixed points, bounds, and library summaries |
| Are there false warnings near call sites? | May stem from lost relations | Trace guards backward, test counterexamples, inspect summaries |
| Missing warning even when a test reproduces the bug? | May stem from wrong summary or dropped call path | Check soundness/models/bounds |

## 13. Self-Check Questions

**Question 1.** How does analysis inlining differ from compiler/JIT inlining?

**Answer:** Analysis inlining steps into the callee body during reasoning at a call site without changing the executable program. Compiler/JIT inlining is a runtime code-execution optimization.

**Question 2.** Why does `guardedUnitCost` never divide by zero for any `int` parameter?

**Answer:** For `requested <= 0`, the caller returns 0 before the call; for `requested > 0`, the callee returns that exact positive value, keeping the denominator nonzero.

**Question 3.** Is the summary `return >= 0` for `clampNonNegative` wrong? Why can it still cause false warnings?

**Answer:** It is sound yet **overly coarse**: it permits 0 at a call site where the caller already excluded non-positive inputs. It fails to retain the relation between positive inputs and return values.

**Question 4.** Which two outcomes must a useful summary of `requirePositive` preserve?

**Answer:** Normal return when `amount > 0` with `result = amount`; exceptional exit when `amount <= 0` throwing `IllegalArgumentException`. An exception must never be treated as a normal return of 0.

**Question 5.** Why is the summary of `void fixZero(Config config)` still important?

**Answer:** Because the callee can mutate `config.divisor` on the heap. After the call, the caller reads object state, not just a return value.

**Question 6.** If an interface has two implementations and one can return 0, what should the analyzer do?

**Answer:** Determine feasible implementations from the call graph/context. If the zero-returning implementation can be called, keep the division-by-zero possibility; if infeasible, a sufficiently precise analysis may prune it.

**Question 7.** Is deep inlining feasible for all recursive calls?

**Answer:** Not in general: recursion may lack a finite expansion depth. Bounds, fixed points, recursive summaries, or other approximations are needed.

**Question 8.** When a division-by-zero warning appears in the caller, what information besides the `return` line should you inspect?

**Answer:** Caller conditions before the call site, actual/formal arguments, callee return/throw paths, summary relations, possible aliasing/heap mutations, call targets, and rule/analyzer limits.

## Key Takeaways

- **Analysis inlining** passes caller context into the callee and returns with results, exceptions, and side effects; it differs from compiler/JIT optimization.
- **Summaries** enable reusing knowledge of a callee across many call sites, yet must accurately capture input–output relations and state effects.
- **Coarse summaries can cause false positives**, whereas wrong summaries or missing call graph targets can cause false negatives.
- **No single strategy is universally best**: choosing and combining inlining and summaries depends on rules, sensitivity, code complexity, libraries, and resource limits.
- When reading Java warnings in **IDE, build, or CI**, trace **caller guard → callee/summary → normal/exceptional result → sink** and always check for a feasible bug path before fixing or suppressing.
