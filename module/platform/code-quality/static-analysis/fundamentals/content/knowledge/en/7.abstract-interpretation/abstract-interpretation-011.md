# Examining an Example Where Abstraction Introduces Unreal States

## Learning Objectives

Static analysis needs to reason about many inputs and execution paths of a program without running each case individually. **Abstract interpretation** accomplishes this by replacing concrete program state sets with a simpler representation, such as variable value intervals or potentially `null` states.

In return, an abstract representation can cover **combinations of values that never occur when the program runs**. These are called **spurious states**—or, in this context, **unreal states introduced by approximation**. Understanding how they arise helps readers of Java warnings distinguish risks backed by real execution paths from *false positive* alarms caused by information loss.

This lesson belongs to the **Abstract Interpretation** chapter of module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. It focuses on a Java example walked through step by step, then connects it to control flow, data flow, merging, integer semantics, risk analysis, and warning-triage workflows in IDEs, builds, and CI.

After this lesson, you will be able to:

1. Write down the **concrete** state set at a program point.
2. Construct an **abstract** state using the interval domain and identify a state allowed by the model yet impossible in reality.
3. Trace arithmetic over the interval domain to explain a spurious division-by-0 warning.
4. Distinguish **having spurious states** from **already having a false positive**, or from the program actually having a bug.
5. Compare ways to reduce precision loss via path-sensitive analysis, relational domains, discrete domains, or code restructuring.
6. Trace backward from a warning to branch conditions to reach an evidence-backed conclusion.

## 1. Why Can an Abstract Model Contain Unreal States?

In static analysis, a **concrete state** can be understood as the values of variables and relevant state components at an execution point. For example, `(x=1, y=2)` specifies both values of `x` and `y` simultaneously.

A tool does not necessarily store every value pair completely. With the **interval domain**, a tool may store only:

```text
x ∈ [1, 2]
y ∈ [2, 3]
```

Two individual intervals tell us `x` lies from 1 to 2 and `y` lies from 2 to 3. Yet they **do not record the relationship** between the two variables: can `x=2` occur together with `y=2`?

Without additional constraints, the abstract state is interpreted as covering all value pairs satisfying both intervals:

```text
{(1,2), (1,3), (2,2), (2,3)}
```

If the program can only produce `(1,2)` and `(2,3)`, the two pairs `(1,3)` and `(2,2)` are **unreal states** appearing due to approximation.

Note: this is not a computation bug in Java. The tool knows less about the program so it must permit extra possibilities to avoid dropping real execution paths.

## 2. Core Java Example: A Division-by-0 Warning That Can Be Spurious

Consider the self-contained method below:

```java
public final class AbstractStateDemo {
    public static int calculate(boolean first) {
        int x;
        int y;

        if (first) {
            x = 1;
            y = 2;
        } else {
            x = 2;
            y = 3;
        }

        return 100 / (y - x);
    }
}
```

With type `boolean`, parameter `first` has only two values `true` and `false`. The method neither reads external state nor modifies `x`/`y` after assigning them. Therefore, we can **exhaustively** list the states of both variables right before `return`:

| `first` | Branch executed | `x` | `y` | `y - x` | `100 / (y - x)` |
| --- | --- | ---: | ---: | ---: | ---: |
| `true` | `if` branch | 1 | 2 | 1 | 100 |
| `false` | `else` branch | 2 | 3 | 1 | 100 |

**Conclusion about the real program:** at `return`, the denominator is always 1. No valid input causes division by 0 in this method. The small numbers used here do not cause `int` overflow, so the conclusion does not rely on arithmetic assumptions differing from Java semantics.

Concrete state set at the merge point:

```text
C = {(x=1, y=2), (x=2, y=3)}
```

### 2.1. Building the CFG and Identifying the Merge Point

```mermaid
flowchart TD
    E([Entry]) --> Q{"first?"}
    Q -- "true" --> T["T: x = 1; y = 2"]
    Q -- "false" --> F["F: x = 2; y = 3"]
    T --> J(("J: join"))
    F --> J
    J --> D["D: 100 / (y - x)"]
    D --> X([Normal exit])
```

Each Java run takes **one** of the two branches `T` or `F`. Point `J` is where the two control flows converge; the tool needs to combine information obtained from both branches.

| Point on CFG | State on `true` branch | State on `false` branch |
| --- | --- | --- |
| After assigning `x` | `x = 1` | `x = 2` |
| After assigning `y` | `(x=1, y=2)` | `(x=2, y=3)` |
| Before `return` if kept per path | `y-x = 1` | `y-x = 1` |

If the analyzer keeps these two states separate up to subtraction, both paths yield denominator 1. However, a **non-relational analysis** usually stores one interval per variable and joins each interval upon reaching `J`.

### 2.2. Performing Join in the Interval Domain

On branch `T`:

```text
x ∈ [1, 1]
y ∈ [2, 2]
```

On branch `F`:

```text
x ∈ [2, 2]
y ∈ [3, 3]
```

In the interval domain, the join of two non-empty intervals is computed via the smallest lower bound and largest upper bound:

```text
[a, b] ⊔ [c, d] = [min(a, c), max(b, d)]
```

Thus at `J`:

```text
x: [1, 1] ⊔ [2, 2] = [1, 2]
y: [2, 2] ⊔ [3, 3] = [2, 3]
```

If each variable is stored independently, the set of value pairs the model **permits** is:

| | `x=1` | `x=2` |
| --- | --- | --- |
| `y=2` | **Real:** `(1,2)` | **Spurious:** `(2,2)` |
| `y=3` | **Spurious:** `(1,3)` | **Real:** `(2,3)` |

Notably, `(x=2, y=2)` is a combination where **each individual value does appear in the program**, yet the two **never appear simultaneously**. It appears only after losing the correlation between `x` and `y` at the join.

### 2.3. Propagating Intervals Through Subtraction and Division

For two small integer intervals that do not overflow, interval subtraction is:

```text
[a, b] - [c, d] = [a - d, b - c]
```

Since `y ∈ [2,3]` and `x ∈ [1,2]`:

```text
y - x ∈ [2, 3] - [1, 2]
      ∈ [2 - 2, 3 - 1]
      ∈ [0, 2]
```

The interval `[0,2]` contains `0`. A tool relying solely on this interval can emit a warning at the division:

> Possible division by zero.

**This is how a potential false-positive warning forms:** the tool predicts a zero-denominator case, yet that case requires `(x=2,y=2)`, which **no execution path ever creates**.

Compare three layers of information:

| Question | Answer |
| --- | --- |
| Which pairs can the real program produce? | `(1,2)` or `(2,3)` |
| Which pairs does the interval domain represent after join? | `(1,2)`, `(1,3)`, `(2,2)`, `(2,3)` |
| What can the real denominator `y-x` equal? | Only `1` |
| What denominator does the interval domain compute? | `[0,2]` |
| Is division by 0 actually feasible? | No, given the code and input range above |
| What can a warning based solely on `[0,2]` be? | **False positive** if a rule reports division-by-0 risk |

**Java does not execute both branches at once.** The spurious combination exists only inside the analysis model. Distinguishing this is critical when reading static analysis output.

## 3. Precisely Describing the Abstraction Concept

Let `C` be the set of concrete states that can occur at a point, and `A` be an abstract state. Two operations are commonly denoted:

- `α` (*abstraction*): turns concrete information into an abstract representation.
- `γ` (*concretization*): the set of concrete states represented by an abstract state.

The coverage condition required for an abstraction that is **sound** for the property considered:

```text
C ⊆ γ(α(C))
```

In the example:

```text
C = {(1,2), (2,3)}

α(C) = (x ∈ [1,2], y ∈ [2,3])

γ(α(C)) = {(1,2), (1,3), (2,2), (2,3)}
```

Indeed `C ⊆ γ(α(C))`, yet `C ≠ γ(α(C))`. The difference:

```text
γ(α(C)) \ C = {(1,3), (2,2)}
```

consists precisely of the states **added by approximation**. With larger domains, enumerating the entire difference may be impractical; here the small set lets us see each case.

### 3.1. Soundness Does Not Mean "Every Warning Is a Real Bug"

An *over-approximation* model strives not to drop real states, even when that means containing spurious states. Hence:

- A **warning** can indicate a real bug or a path existing only in the approximate model.
- A **safety proof** can be very strong if backed by a sound covering model: when the analysis confirms no error state exists even in the larger set, the real states have no such error either, **under the scope and assumptions of the analysis**.
- Soundness must tie to Java semantics, libraries, environment, call targets, exception models, and the checked property. One must not assume every commercial analyzer is sound for every rule.

A **spurious state** does not automatically create a false positive: a false positive occurs only when from that spurious state the tool **emits a wrong warning**. If the tool does not warn, it is simply extra approximation slack.

### 3.2. Do Not Confuse Three Phenomena

| Phenomenon | What happens | In the example |
| --- | --- | --- |
| Unreal (spurious) state | Model allows a combination absent at runtime | `(x=2,y=2)` |
| Infeasible path | Sequence of conditions/branches has no input satisfying all of them | Taking `x=2` from `else` yet `y=2` from `if` in one call |
| False positive | Rule emits a warning based on an unreal possibility | Division-by-0 warning due to interval `[0,2]` |

All three are related, yet not synonymous: an infeasible path can arise from contradictory conditions directly in the CFG without needing a join; a false alarm can also come from inaccurate library models or call graphs.

## 4. Where Is Information Lost, and How to Check Step by Step

The operation causing information loss **is not subtraction itself**. Subtraction merely propagates imprecision that already existed earlier. To find the root cause:

1. **On each branch:** check whether `x` and `y` are still known exactly. At `T` and `F`, each value pair is a single unique concrete state.
2. **At the join point:** check whether the analyzer merges **state pairs** or merges **each variable independently**.
3. **After join:** if the relation `y = x + 1` vanished, the analyzer no longer knows `y-x` is always 1.
4. **At subtraction:** converts the post-join state into interval `[0,2]`, putting `0` into the abstract result set.
5. **At division:** the rule detects the denominator can be 0 and generates a warning.
6. **Check concrete paths:** for `y-x=0` among states assigned in source code, `x=y` is required. Both branches have `y=x+1`, so no valid input can be found.

Progression diagram:

```mermaid
flowchart TD
    S["Two real pairs: (1,2), (2,3)"] --> J["Join per variable independently"]
    J --> A["Intervals: x=[1,2], y=[2,3]"]
    A --> SP["Adds spurious pair (2,2)"]
    SP --> D["Infers y-x in [0,2]"]
    D --> W["Analyzer: denominator may be 0"]
    W --> V["Check both branches: y-x is always 1"]
    V --> R["Conclusion: division-by-0 warning is spurious in this example"]
```

At every step, state clearly whether a result **belongs to the real program or to the analysis domain**. Saying "subtraction can equal 0" is true **under the interval model** yet false **under the method's concrete state set**.

## 5. Second Example: Even One Variable Can Have Spurious Values

Information loss does not happen solely because of multi-variable relationships. Even for a single variable, the interval domain can introduce values lying between two branches:

```java
static boolean impossibleValue(boolean flag) {
    int value;
    if (flag) {
        value = 0;
    } else {
        value = 10;
    }
    return value == 5;
}
```

In reality `value ∈ {0,10}`. Yet interval join gives `[0,0] ⊔ [10,10] = [0,10]`. This interval contains `5`; an analyzer having only intervals may fail to prove `return value == 5` always returns `false`.

This is information loss about **"gaps" in the value set**: the discrete set `{0,10}` is not the whole interval `[0,10]`. Meanwhile, in `calculate`, even though each individual variable domain stores its endpoint values accurately, the analysis still loses **the correlation between two variables**.

Both phenomena commonly appear together in large programs: losing discrete value sets and losing inter-variable relationships during merges.

## 6. Another Example with Nullness Analysis

Java static analysis does not track only integers. Suppose:

```java
static int guardedLength(boolean ready) {
    String text;
    boolean canUse;

    if (ready) {
        text = "hello";
        canUse = true;
    } else {
        text = null;
        canUse = false;
    }

    if (canUse) {
        return text.length();
    }
    return 0;
}
```

Real states:

| Branch | `canUse` | `text` | Calls `length()`? |
| --- | --- | --- | --- |
| `ready=true` | `true` | Non-null | Yes, safe |
| `ready=false` | `false` | `null` | No |

After a non-relational join, the analyzer can store `canUse ∈ {true,false}` and `text ∈ {NULL, NON_NULL}`. This model adds the state `(canUse=true, text=NULL)`. If the analyzer cannot recover the correlation upon hitting `if (canUse)`, it may report `Possible NullPointerException` at `text.length()`.

What needs to be proved to evaluate the warning is:

```text
canUse == true  ⇒  text != null
```

No run violates that relation in the illustrative code. When a tool warns at such a spot, check whether the constraint still holds across **all** variable-modifying statements, side-effecting calls, and real execution paths of the scanned revision. In real systems, relying only on the intention "this flag is always true when the string has a value" is not enough.

## 7. Approaches to Reducing Spurious States

Not all tools pick the same approximation. On the same program, the following domains and techniques yield different precision:

| Analysis approach | Info retained in `calculate` | Result at division | Trade-off |
| --- | --- | --- | --- |
| Non-relational intervals | `x∈[1,2], y∈[2,3]` | `y-x∈[0,2]`, may warn | Fast, compact, loses correlation |
| Keeping branches separate (*path-sensitive/disjunctive states*) | `(1,2)` or `(2,3)` | Both branches yield `1` | Many states, prone to path explosion |
| Relational abstract domain | Can retain invariant `y-x=1` | Proves denominator is nonzero | Higher analysis/representation cost |
| Symbolic reasoning / SMT | Preserves branch conditions | Query `y-x=0` can be proved unsatisfiable | Depends on model and resource limits |
| Backward refinement from warning site | Uses error condition to trace back to inputs | Eliminates error path if constraints conflict | Extra effort; not always possible |

### 7.1. Path-Sensitive Analysis

Keep the two pairs separate:

```text
T: (x=1, y=2) -> y-x=1
F: (x=2, y=3) -> y-x=1
```

After computing the difference on each branch, the analyzer can merge into a constant domain `diff = 1`. In this example, that suffices to prove the division never has a 0 denominator.

### 7.2. Relational Domains

Even without keeping concrete pairs, a domain expressive enough for linear relations can store:

```text
y = x + 1
1 <= x <= 2
```

Directly yielding `y-x=1`. Relational domains such as *difference constraints*, *octagons*, or *polyhedra* can express certain relationships between variables, though actual capability varies by domain and implementation. Do not assume every analyzer using a relational domain solves every complex Java expression.

### 7.3. Clarifying Invariants by Computing Before Merging

The method can be rewritten so the information needed for division is produced **on each branch**, before merging:

```java
public static int calculateClearer(boolean first) {
    int gap;
    if (first) {
        int x = 1;
        int y = 2;
        gap = y - x; // 1
    } else {
        int x = 2;
        int y = 3;
        gap = y - x; // 1
    }
    return 100 / gap;
}
```

An analyzer using constant or interval domains can deduce `gap ∈ [1,1]` on both branches and still get `[1,1]` after join. This style **does not guarantee every tool stays silent**, yet directly exposes the required invariant and often helps both human reviewers and tools.

This is a valid transformation for the pure example above. In real code, before refactoring check evaluation order, exceptions, side effects, overflow, and any contract changes; do not alter a program merely to hide warnings.

### 7.4. Limitations of "Adding a Guard"

A guard such as `if (gap == 0) throw ...;` may make the tool see the risky path as controlled. Yet a guard does not prove whether the original model was right or wrong: it **changes the handling path if denominator 0 occurs**. In this lesson, we could already prove the denominator is always 1; good investigation first proves the invariant and checks its scope.

In particular, `assert gap != 0;` is not an automatic substitute for runtime validation, because **Java assertions can be disabled** at runtime. Do not rely on assertions to protect untrusted data when the contract requires always-active checks.

## 8. Join, Widening, and Other Sources of Approximation

The spurious state in the example was created by **join in the independent interval domain**. Yet that is not the only source of precision loss:

- **Join** merges information from multiple CFG predecessors. When the domain cannot represent exact unions, the result contains extra states.
- **Widening** at loops can enlarge a domain beyond join to converge. It can also add unreal values.
- **Mixing call contexts** (*context-insensitive analysis*) can merge results from multiple callers and attribute wrong relationships to individual call sites.
- **Coarse heap/alias models** may treat two references as the same object even when they differ in reality.
- **Call graph over-approximation** can include call targets that never occur at runtime, or miss targets when the model is incomplete.
- **Library models** may use broad assumptions about return values, nullability, exceptions, or untrusted data.

Do not conclude "the issue is join" before identifying **where** information was first lost. For an interprocedural warning, the cause may appear in the call model before reaching the merge point.

In interval-based analysis, `join` usually gives the smallest upper bound covering two intervals; `widening` can actively push bounds to infinity or predefined thresholds. The two operators have different purposes, though both can reduce precision.

## 9. Distinguishing False Positives from Real Bugs

Change the example just slightly:

```java
static int hasRealRisk(boolean first) {
    int x;
    int y;
    if (first) {
        x = 1;
        y = 1; // Real zero denominator
    } else {
        x = 2;
        y = 3;
    }
    return 100 / (y - x);
}
```

When `first=true`, `y-x=0` and Java throws `ArithmeticException`. This is a **feasible path**; a division-by-0 warning is a *true positive* if the rule accurately describes the risk. That the analyzer still has to join or widen intervals **does not erase the fact** that a concrete input triggers the bug.

| Check question | Original `calculate` | `hasRealRisk` |
| --- | --- | --- |
| Is there a real state with `y-x=0`? | No | Yes, when `first=true` |
| Is there an input reproducing `ArithmeticException`? | No | Yes |
| Does the analyzer seeing 0 in the interval suffice to conclude a real bug? | Not yet | Not yet; concrete path must be checked |
| After inspecting branch paths, classification of division-by-0 warning | False positive | True positive |

**Seeing no failures when running a few tests** does not prove a warning wrong either. In `calculate`, safety could be proved by exhausting both values of the boolean parameter and all statements; in systems with large inputs, object state, concurrent threads, or libraries, such a proof is much harder.

## 10. Practice Verifying the Java Example

The JUnit 5 tests below illustrate both runs of the safe method and a failing run of the variant:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class AbstractStateDemoTest {
    @Test
    void bothBranchesOfSafeExampleReturnOneHundred() {
        assertEquals(100, AbstractStateDemo.calculate(true));
        assertEquals(100, AbstractStateDemo.calculate(false));
    }

    @Test
    void changedExampleReallyCanDivideByZero() {
        assertThrows(ArithmeticException.class,
                () -> hasRealRisk(true));
    }

    private static int hasRealRisk(boolean first) {
        int x, y;
        if (first) {
            x = 1;
            y = 1;
        } else {
            x = 2;
            y = 3;
        }
        return 100 / (y - x);
    }
}
```

The two values `true`/`false` cover the entire input domain of the **illustrative `calculate` method**, yet the value of testing still depends on the build being run and what the test observes. To evaluate a warning in production code, inspect data paths, environment, entry points, and API contracts; do not overgeneralize from a simple example.

If an analyzer emits a warning at `return 100 / (y - x);`, record:

```text
Rule: possible division by zero
Sink: division 100 / (y - x)
State per branch: (1,2) or (2,3)
Analysis state after join: x∈[1,2], y∈[2,3]
Source of spurious state: lost y=x+1 relation at join
Refutation: on both branches, y-x=1
Decision for this example: false positive
```

Such a concrete investigation record is better than merely writing "the tool gave a false alarm", because others can re-verify it after the code or analysis configuration changes.

## 11. Workflow for Triaging Warnings Originating from Spurious States

In IDEs, during builds, and in CI, proceed systematically:

1. **Read the rule and flagged location.** Identify the sensitive operation (*sink*), e.g., division, dereference, SQL query, bounds check, or use of tainted data.
2. **Find all paths to the sink.** Using the CFG, check branches, loops, exceptions, and called methods. Do not infer path feasibility from CFG shape alone.
3. **Record each state before the merge point.** In the example: `(1,2)` and `(2,3)`. In real code, also record path conditions, parameter constraints, and relevant invariants.
4. **Identify the abstract model.** Is the tool using intervals, nullness, taint, constant propagation, or a relational domain? Is it *path-sensitive* or *context-sensitive*?
5. **Inspect the join and subsequent operations.** Pinpoint exactly which info was lost: discrete value sets, inter-variable correlation, data origin, aliasing, or safety guards.
6. **Search for a concrete counterexample.** If the tool provides a faulty path, try satisfying all its conditions simultaneously. In the example, requiring `x=y` contradicts assignments on every branch.
7. **Consider full Java semantics.** Check `int`/`long` overflow, casts, integer division, exceptions, heap mutations, and libraries if relevant. In this small-number example there is no overflow.
8. **Classify with evidence.** If a real error path exists, fix it; if proven infeasible, consider improving the model, rewriting code to expose the invariant, or adding a narrowly scoped suppression with explanation.
9. **Verify artifacts.** For bytecode tools, ensure scanned class files match source and dependencies. Save rule ID, analyzer version, commit, and data-flow trace if provided.
10. **Prevent regression.** Add boundary tests where needed and save evidence in reviews. When changing branch logic or input contracts, re-check old false-positive conclusions.

A similar case in security: a taint analysis merging flow from untrusted input with validated data may view data reaching a sink as still risky. There are real dangerous paths and there are paths existing only in the approximate model; evaluating them requires tracing **source → branches/transformations → sink** along with path conditions, not just staring at a "tainted" label.

## 12. Self-Check

**Question 1.** Why is `(x=2,y=2)` a spurious state in `calculate`?

**Answer:** `x=2` happens only in the `else` branch, where `y=3`; `y=2` happens only in the `if` branch, where `x=1`. A single run cannot take values from two different branches.

**Question 2.** After joining the intervals of both variables, what interval does the analyzer estimate for the denominator?

**Answer:** `y-x ∈ [2,3]-[1,2]=[0,2]`. Zero is a possibility from approximation, not a real denominator value.

**Question 3.** If the analyzer stored the full pair set `{(1,2),(2,3)}`, would it still warn about division by 0 in the example?

**Answer:** There would be no need to warn from these two states, since `y-x=1` on both pairs. A specific tool's actual output still depends on its rules and assumptions.

**Question 4.** Can we conclude a warning is a false positive as soon as we see the interval domain contains spurious states?

**Answer:** Not yet. You must determine which state triggered the warning and whether **another real path** exists causing the issue. An abstract domain can simultaneously contain spurious states and real error states.

**Question 5.** How does a spurious state differ from a runtime bug?

**Answer:** A spurious state is represented by the tool yet cannot occur in any valid execution within the considered scope; a runtime bug has a concrete execution path causing a violation. A spurious state can cause a tool to warn falsely, yet does not itself cause a runtime failure.

**Question 6.** How can the invariant `y-x=1` be preserved across the merge?

**Answer:** Keep the two path states separate, use a relational abstract domain capable of expressing `y-x=1`, use symbolic reasoning, or compute the difference within each branch before joining.

**Question 7.** Why can a "sound analysis result" still report falsely?

**Answer:** Sound over-approximation covers all real states and may additionally contain spurious states. Warnings triggered by spurious states are false positives, even while the model safely covers the set of real behaviors.

**Question 8.** In `hasRealRisk`, which value proves the division-by-0 risk is real?

**Answer:** `first=true` produces `x=1, y=1`, so the denominator is 0 and Java throws `ArithmeticException`.

## Takeaways

- **Abstraction can introduce unreal states** when the chosen domain does not retain enough information about the concrete state set.
- **Joining independent intervals can lose correlation:** in the example, real states are only `(1,2)` or `(2,3)`, yet the model adds `(2,2)` and infers the denominator may be 0.
- **Having spurious states does not automatically mean having a false alarm**; a false positive occurs when a rule infers a risk from an infeasible path.
- **Sound over-approximation preserves real possibilities**, potentially trading off redundant warnings. Path-sensitive/relational analyses retain more precision, yet usually consume more resources.
- **Investigate warnings using per-branch states and invariants**, checking against Java semantics, rules, artifacts, and runtime conditions before fixing or suppressing.
