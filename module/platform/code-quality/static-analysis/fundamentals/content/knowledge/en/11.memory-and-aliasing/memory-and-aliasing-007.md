# Strong Updates, Weak Updates, and Conditions for Use

## Learning Objectives

In Java, an assignment like `value = 7` is fairly easy to analyze if `value` is a standalone local variable. However, when encountering `reference.field = 7`, `array[index] = 7`, or a call that may mutate an object, a static analyzer must answer a crucial question: **which exact memory cell is the write modifying?** Without certainty, treating a write as completely replacing old values can cause the tool to **miss bugs**.

This is why memory and alias analysis use two kinds of state transitions:

- **Strong update:** there is sufficient evidence that the target cell is definitely written, so old facts about **that exact cell** can be **discarded** and replaced with the new facts.
- **Weak update:** the write may affect one or more memory cells; for every cell that may be affected, **both the old value possibilities and the new value possibilities must be kept**.

This lesson belongs to the **Memory and Aliasing** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. These principles are used in static analysis of source code/bytecode, CFGs, data flow, abstract interpretation, bug and security rules, as well as warning triage in IDEs, builds, and CI.

After this lesson, you will be able to:

1. Distinguish **concrete object**, **abstract memory location**, **points-to set**, **may-alias**, and **must-alias**.
2. Write the transition formulas for strong updates and weak updates, and compute the abstract state after a Java write.
3. Identify **sufficient conditions** to strong-update an abstract memory cell and understand why a single-element `points-to` set is not always enough.
4. Trace reference paths through assignments, field accesses, arrays, and method calls.
5. Recognize the consequences of incorrect updates: **false negatives** when old possibilities are invalidly discarded, or **false positives** when too many non-existent possibilities are retained.
6. Apply alias/heap verification steps to investigate warnings about nullness, dangerous values, resources, and untrusted data.

## 1. Objects and References in Java

Java manages objects through **references**. Two reference variables can point to the same object; when one variable is used to modify a field, the other variable observes that change.

```java
public final class AliasIntroduction {
    static final class Box {
        int value;
        Box(int initial) {
            this.value = initial;
        }
    }

    static int example() {
        Box first = new Box(3);
        Box second = first;     // Two references to the same object.
        second.value = 7;
        return first.value;    // 7, not 3.
    }
}
```

In the example, `first == second` is `true` because both hold references to the same object. The assignment `second = first` **copies the reference value**, not the object. Saying "Java passes references by reference" is inaccurate: Java always **passes arguments by value**; for reference-type variables, that value points to an object that caller and callee can both access.

### 1.1. A Simplified Abstract Heap Model

To reason formally, let us denote:

- `Pt(v)`: the **set of abstract locations** that reference `v` may point to (*points-to set*).
- `H(ℓ.f)`: abstract information about the value of field `f` on the object at location `ℓ`.
- `⊔`: **join** (least upper bound / merge operation) in the abstract domain in use.
- `⊥`: no feasible state; a cell with an unknown value is not equivalent to `⊥`.

An analysis state can be described by `(Env, Pt, H)`: variable and reference mappings together with abstract heap values. Real tools may use different representations, yet these three components suffice for illustration.

```text
Before write:
Pt(first)  = {ℓA}
Pt(second) = {ℓA}
H(ℓA.value) = {3}

Statement: second.value = 7

After write:
H(ℓA.value) = {7}
```

If `ℓA` represents **exact one concrete object**, and all paths reaching the write use reference `second` pointing to that object, we can **strong-update** its field. The value 3 is removed from the field's facts.

## 2. How Do Strong Updates and Weak Updates Differ?

Consider a write `p.value = 7` and let `V = {7}` represent the new value.

**Strong update** on a cell definitely known to be written:

```text
H'(ℓ.value) = V
```

**Weak update** on a cell that *may* be written:

```text
H'(ℓ.value) = H(ℓ.value) ⊔ V
```

Memory cells definitely unaffected must remain unchanged. When `Pt(p)` contains multiple candidates, a conservative model may apply a weak update to each candidate.

| Property | Strong update | Weak update |
| --- | --- | --- |
| Knowledge of write target | Concrete memory cell is **definitely and uniquely** written in the considered state | A cell may be written, or may not be |
| Pre-write information | **Discarded** for the definitely written cell | **Retained** and joined with new information |
| Reason | No path preserves the old value of that exact cell after the write | There is a path preserving the old value in that cell because the write may target another cell |
| Precision | Usually higher when validly applied | More conservative; can introduce unrealizable possibilities |
| Risk if misused | May drop real values → false negative / unsound | Can over-report, yet preserves needed possibilities if transfer is sound |

**Do not interpret a weak update as the JVM executing both writes.** At runtime, a field assignment on a concrete object mutates only that object's field. A weak update is an **analyzer computation** when which object is targeted is unknown.

### 2.1. Placing the Transition in an Abstract State

Suppose the assignment executes normally, the receiver is non-null, and `Pt(p) = {ℓA, ℓB}`. For each `ℓ`:

```text
H'(ℓA.value) = H(ℓA.value) ⊔ {7}
H'(ℓB.value) = H(ℓB.value) ⊔ {7}
```

We must not replace both cells with `{7}` because a single execution targets only one object. For any specific cell, the possibility that it was not the write target **must retain the old value**.

When evaluating `p.value = 7`, Java can throw `NullPointerException` if `p == null`. The formulas above describe the **normal write-completion path**. A complete analysis must also model exceptional branches and expression evaluation order.

## 3. Core Example: Two Objects, One Reference with an Unknown Target

Consider the following Java method:

```java
public final class UpdateDemo {
    static final class Box {
        int value;
        Box(int initial) {
            value = initial;
        }
    }

    static int sumAfterWrite(boolean chooseLeft) {
        Box left = new Box(0);
        Box right = new Box(10);
        Box selected = chooseLeft ? left : right;

        selected.value = 7;
        return left.value + right.value;
    }
}
```

There are only two cases:

| `chooseLeft` | Actual target of `selected` | `left.value` after write | `right.value` after write | Return value |
| --- | --- | ---: | ---: | ---: |
| `true` | `left` | 7 | 10 | 17 |
| `false` | `right` | 0 | 7 | 7 |

In no case are `left` and `right` **simultaneously** changed to 7. Nor do both remain unchanged: the assignment completed on one object.

### 3.1. Points-To Before the Write

Let `ℓL` and `ℓR` be two **distinct** abstract locations, each uniquely representing one concrete object created by the two `new` statements in the example (considering a single invocation without merging other invocations):

```text
Pt(left)     = {ℓL}
Pt(right)    = {ℓR}
Pt(selected) = {ℓL, ℓR}

H(ℓL.value) = {0}
H(ℓR.value) = {10}
```

```mermaid
flowchart LR
    S["selected"] -->|"may"| L["ℓL: left.value = 0"]
    S -->|"may"| R["ℓR: right.value = 10"]
    LV["left"] -->|"must"| L
    RV["right"] -->|"must"| R
```

It is known only that `selected` may point to **one of the two** objects. Therefore, an analysis that does not separate paths must use a **weak update**.

### 3.2. Computing the Weak Update per Cell

The write `selected.value = 7` carries `V = {7}`. If the domain is represented by sets of possible constants:

```text
H'(ℓL.value) = {0}  ⊔ {7} = {0, 7}
H'(ℓR.value) = {10} ⊔ {7} = {7, 10}
```

If an **interval** domain is used instead of discrete sets:

```text
H'(ℓL.value) = [0, 7]
H'(ℓR.value) = [7, 10]
```

These abstract states **cover** both real outcomes. They also admit combinations that do not occur at runtime, such as `(left.value=7, right.value=7)` when viewing the two cells independently. This loss of **correlation** can prevent the analyzer from proving a condition on the sum, even though we already computed the two concrete outcomes as 17 and 7.

### 3.3. Why Is Strong-Updating Both Cells Wrong?

If written mistakenly as:

```text
H'(ℓL.value) = {7}
H'(ℓR.value) = {7}
```

the analyzer would claim the return value is always 14. Yet in both actual executions, the sum is **17 or 7**, never 14. That analysis **eliminated every true outcome** and is no longer a sound over-approximation.

The opposite flaw can also occur: if an analyzer is overly conservative and treats the write as potentially not happening, or merges more locations than needed, even more unrealizable values remain. Update rules should be chosen based on actual aliasing evidence, not merely a preference for "stronger is always better."

### 3.4. What If Control-Flow Paths Are Split?

A **path-sensitive** analysis can keep two states:

```text
Branch chooseLeft == true:
    Pt(selected) = {ℓL}
    strong update ℓL.value = 7
    ℓR.value = 10

Branch chooseLeft == false:
    Pt(selected) = {ℓR}
    strong update ℓR.value = 7
    ℓL.value = 0
```

Each branch knows the target precisely, so **within each branch state**, a strong update can be performed. When merging the two states afterward, the analyzer must still retain **both possibilities**. If fields are joined independently, results revert to `{0,7}` and `{7,10}`; if relational state between the two fields is retained, the analyzer knows the sum belongs only to `{7,17}`.

```mermaid
flowchart TD
    E([Entry]) --> C{"chooseLeft?"}
    C -- "true" --> T["selected = left; strong update ℓL.value = 7"]
    C -- "false" --> F["selected = right; strong update ℓR.value = 7"]
    T --> JT["Actual state: (7,10), sum = 17"]
    F --> JF["Actual state: (0,7), sum = 7"]
    JT --> J["Join: retain both states or approximate"]
    JF --> J
    J --> X([Return])
```

**Takeaway:** strong vs. weak update depends on **target-location precision in the analysis state at the write site**, not on the syntax `.value = 7` itself.

## 4. Conditions for Strong Update: Is a Single Target Enough?

A common sufficient condition to strong-update an abstract heap cell is:

1. **The write target is definitely determined** on the analyzed execution path; there is no choice among different cells.
2. **The abstract location is a singleton concrete location**: the represented cell does not merge multiple distinct concrete cells of which only some are written.
3. **The write actually completes** on the considered path: not skipped due to conditions, prior exceptions, or alternate paths.
4. **Exact field/index and aliasing semantics** are modeled. Upon updating, all other references pointing to that cell must observe the new value.
5. The model under consideration does not omit interference that could invalidate the conclusion (such as effects of other threads in multithreaded analysis).

If any of these essential factors is not proved, tools generally must perform a weak update or split/refine the state.

### 4.1. A Singleton Points-To Set Is Not Always Enough

Suppose `Pt(p) = {ℓLoop}`, yet `ℓLoop` is a **summary location**, representing **multiple concrete objects allocated at the same `new` line across loop iterations**. A points-to set having **one abstract element** does not mean runtime has only **one object**.

Example:

```java
import java.util.ArrayList;
import java.util.List;

final class AllocationSiteDemo {
    static final class Box {
        int value;
    }

    static int run() {
        List<Box> boxes = new ArrayList<>();
        for (int i = 0; i < 2; i++) {
            boxes.add(new Box()); // Same allocation site, creates two objects.
        }
        boxes.get(0).value = 7;
        return boxes.get(1).value; // 0
    }
}
```

In this code, executing `new Box()` twice creates **two distinct objects**, despite sharing the same source/bytecode location. A heap abstraction based purely on allocation sites may merge both into `ℓLoop`:

```text
ℓLoop ≈ {object created in iteration 0, object created in iteration 1}
```

Upon seeing `boxes.get(0).value = 7`, if the tool knows only that the target belongs to `ℓLoop` without distinguishing the first object from the second, **it must not strong-update all of `ℓLoop.value` to 7**: that would wrongly assign 7 to the second object. A weak update or a finer heap abstraction—such as splitting by object, call path, or loop iteration when possible—is required.

**The true condition is "singleton concrete object/cell," not merely "one node in the points-to graph."** This is the critical difference between a *singleton abstract object* and a *summary abstract object*.

### 4.2. Must-Alias Does Not Mean Knowing Which Single Object It Is

```java
static void updateThroughAlias(Box left, Box right, boolean chooseLeft) {
    Box selected = chooseLeft ? left : right;
    Box alias = selected;      // selected and alias must-alias on normal path.
    alias.value = 7;
}
```

`selected` and `alias` definitely reference the same object **in each execution**. Yet if `left` and `right` can be distinct and the analyzer does not know which side was chosen, `Pt(alias)` still has multiple targets. A **must-alias relationship between two variables** is insufficient to aggressively overwrite the fields of **both** `left` and `right`.

The tool can preserve the fact "reading `selected.value` after `alias.value=7` yields 7" if there is no intervening side effect and they are definitely the same non-null reference. However, updating individual **candidate heap cells** must still respect the possibility that only one of them was written.

### 4.3. Local Variables Differ from Heap Fields

For a primitive local variable `int count`, the assignment `count = 7` on a considered path normally replaces the old value of **that local slot**. Example:

```java
static int localOverwrite(int input) {
    int count = input;
    count = 7;              // count is now definitely 7.
    return count;
}
```

There is no aliasing to a Java primitive local variable slot the way there is for object fields. However, when merging **multiple paths** where only one path executes the assignment, the result still requires joining states across paths:

```java
static int conditionalOverwrite(int input, boolean enabled) {
    int count = input;
    if (enabled) {
        count = 7;
    }
    return count; // 7 or input depending on enabled.
}
```

On the `enabled=true` branch, `count=7` is a valid strong update; **after the join point**, one cannot assert every execution has `count=7`.

## 5. Arrays: Is the Index Known Precisely?

An array write is also a memory update:

```java
static int sumAfterArrayWrite(boolean first) {
    int[] values = {0, 10};
    int index = first ? 0 : 1;
    values[index] = 7;
    return values[0] + values[1];
}
```

If `index=0`, the array becomes `[7,10]` and returns 17; if `index=1`, it becomes `[0,7]` and returns 7.

In an analysis that does not split paths:

```text
Index may be {0,1}
H(array[0]) before = {0}
H(array[1]) before = {10}

weak update:
H'(array[0]) = {0,7}
H'(array[1]) = {10,7}
```

**When can a strong update happen?** When the analyzer proves the array object is unique, `index` is exact, and the write statement completes normally, it can strongly update `array[0]` or `array[1]` accordingly.

For large arrays, some tools do not keep every element as its own cell, instead using an **array summary location** that merges indices into a single domain. Then `values[0] = 7` may need weak-update handling in the summary domain if the model has no separate cell for element 0.

Additionally, Java has failure paths like `NullPointerException` and `ArrayIndexOutOfBoundsException`. A write that fails to complete due to an error cannot be modeled as a successful update in the state prior to exiting via exception.

## 6. Field Sensitivity, Aliasing, and the Call Graph

### 6.1. Distinguishing Each Field

```java
static final class Session {
    int quota;
    boolean verified;
}

static void approve(Session session) {
    session.verified = true;
}
```

A **field-sensitive** analysis can track `session.quota` and `session.verified` separately. A **field-insensitive** analysis may merge fields into a broader representation, reducing cost while losing precision. Even with field sensitivity, the analyzer still needs to know which object `session` points to in order to decide strong vs. weak update.

### 6.2. Effects of Interprocedural Calls

```java
static void setSafe(Box box) {
    box.value = 7;
}

static int invoke(Box original) {
    Box alias = original;
    setSafe(alias);
    return original.value;
}
```

If `original` is non-null and not overwritten after the call, the value read at the end of `invoke` is 7: `alias` and `original` point to the same object. An interprocedural analyzer seeking to understand this must **inline** the body of `setSafe` or use a **summary** describing the effect `box.value := 7` on the object pointed to by the parameter, together with exceptional paths when the receiver is null.

With a polymorphic call graph, `setSafe` may be replaced by a virtual method call across multiple implementations; the analyzer must consider feasible targets. Missing a target that can modify the field risks missing bug-triggering paths.

### 6.3. Abstract Identification by Allocation Site

Common heap-summarization strategies:

| Representation strategy | Advantage | Risk for updates |
| --- | --- | --- |
| By **allocation site** | Compact, scalable | Multiple runtime objects at the same site get merged; strong update may be invalid |
| By **object/context sensitivity** | Further separates objects by receiver/call context | Higher cost; summary locations can still exist |
| **Access paths** like `p.next.value` | Close to Java syntax, convenient for describing fields | Aliasing and heap mutations can shift an access path to a different cell |
| **Field-insensitive heap** | Very compact | Easily conflates properties, causing spurious warnings |
| **Array index-sensitive** | Distinguishes some elements | Memory cost; symbolic indices may still be imprecise |

No strategy allows "always strong update." Update policy must match the expressiveness and guarantees of the heap model.

## 7. Connecting to May-Alias, Must-Alias, Points-To, and Join

**May-alias** means "two references **can** point to the same object in at least one execution"; **must-alias** means "two references **definitely** point to the same object across all feasible states at the point considered" (with proper null handling). **No-alias** means there is no feasible state where they point to the same object.

| Relation | Example | Consequence when writing `p.field = v` |
| --- | --- | --- |
| No-alias | Two distinct fresh objects, proved distinct | Writing through `p` does not affect the object pointed to by `q` |
| Must-alias | `q = p` with no reassignment | Writing through `p` is observed through `q` if receiver is valid |
| May-alias | `p` may pick one of two objects | Usually requires weak update for each candidate cell in the merged state |
| Unknown target | Reflection / native code / missing library model | Must use conservative approximation over heap regions that could be modified |

### 7.1. Joining After Branches Can Lose Precision

In `UpdateDemo`, keeping two separate states gives each branch a single write target. However, merging `Pt(selected)` into `{ℓL, ℓR}` **before the write** forces the analyzer to weak-update both cells. Thus, the order of **state splitting / joining / executing writes** affects how much information is preserved.

```text
Path-split analysis:
  path A: strong update ℓL
  path B: strong update ℓR
  join the two states after writing

Early-merge analysis:
  Pt(selected) = {ℓL, ℓR}
  weak update ℓL and ℓR
```

If fields are ultimately joined independently, the end results may match. Yet if an analysis retains **conditional correlations** between write targets and values, it can prove additional properties that a non-relational weak-update analysis cannot.

### 7.2. Weak Update Is Over-Approximation, Not an "Algorithm Bug"

Keeping `{0,7}` for `left.value` does not claim the field holds **both values simultaneously**. It means: because the analyzer does not know which execution path was taken, after the write the field **may still be 0 or may have become 7**.

When building bug-finding tools, retaining such possibility sets is usually necessary to **avoid missing real dangerous paths**. Over-reporting is a common trade-off of conservative approximation.

## 8. Impact on Bug-Finding and Security Rules

### 8.1. False Positive Warnings Due to Weak Update

Suppose a check establishes that `selected` points to a single concrete object on the current path, yet the analyzer merged that object with others into a summary location. After `selected.value = 7`, it may know only `selected.value ∈ {old,7}`. If `100 / selected.value` immediately follows, the analyzer may warn about division by zero because old values include 0.

In single-threaded Java with no interference altering the receiver or field between the two statements, **if the write completes normally and the read uses the same object/field**, the actual value read is 7. A division-by-zero warning caused solely by retaining old values of that same object may be a false positive. Check whether the analysis missed aliasing, interfering calls, other threads, or exception possibilities before concluding.

### 8.2. False Negatives from Wrong Strong Updates

Suppose a field stores an "is verified" state:

```java
static final class Account {
    boolean verified;
}

static boolean mayRemainUnverified(Account a, Account b, boolean chooseA) {
    a.verified = false;
    b.verified = false;

    Account selected = chooseA ? a : b;
    selected.verified = true;

    return !a.verified || !b.verified;
}
```

If `a` and `b` are **two distinct objects**, after the write only one object is marked `verified=true`; the return expression evaluates to `true`. If `a==b`, both names point to the same object, so the return expression evaluates to `false`. This illustrates how **input aliasing conditions change the outcome**.

An analyzer that wrongly performs a strong update on **both** candidate objects might conclude `a.verified` and `b.verified` are both `true` even when they are distinct, thereby missing the unverified state. This is an example of false-negative risk from an unsound update rule. In real security code, "having validated one reference" must not be treated as proof that every potentially related object was validated.

### 8.3. Taint Tracking

Interprocedural summaries can track **tainted** data in an object's field. If a reference `selected` can point to multiple objects and `selected.payload` is replaced with a sanitized value, clearing taint on **all** potentially pointed-to objects is unsafe: another object may still hold unsanitized data.

Conversely, keeping taint on an object definitely replaced with a safe value can cause over-reporting. To classify accurately, inspect whether the "sanitization" operation is genuinely safe for the concrete sink; **assigning a new field value is not automatically a sanitizer**.

### 8.4. Resources and Object State

A tool tracking `OPEN`/`CLOSED` state of files, streams, or connections faces the same issue. If `close()` is called through a may-alias reference, one cannot assume every resource in the points-to set has closed. The summary of `close()` must be applied to feasible target objects while accounting for exception paths and modeled library behavior.

## 9. Concurrency and Limits of Heap Analysis

The earlier examples assumed **sequential execution** or controlled single-threaded state. In multithreaded programs, a field can be modified by another thread. The conclusion "immediately after writing, reading definitely yields 7" is no longer obvious if races or synchronization effects apply.

An analyzer seeking to detect **data races** must additionally model object sharing, happens-before order, `synchronized`, `volatile`, atomics, and the **Java Memory Model**. Concurrency cannot be solved merely by looking at points-to set sizes.

Some tools model threads conservatively, some restrict analysis to sequential code, and some have dedicated concurrency rules. When reading warnings, inspect the **scope and assumptions of the analyzer**, rather than assuming a strong update from a single-threaded path holds across all execution schedules.

## 10. How to Investigate a Warning Related to Aliasing and Updates

When a tool reports `Possible null dereference`, `Division by zero`, `Resource leak`, or `Untrusted data reaches sink` after a write, follow this workflow:

1. **Pinpoint the read and write locations.** Identify which field/array element/resource state is written, where it is read, and what statements intervene.
2. **Construct the points-to set at the write.** How many objects can the receiver point to? Can it be null? Does the set come from branches, polymorphism, library summaries, or reflection?
3. **Distinguish singleton from summary locations.** Can a points-to element represent multiple concrete objects? Does the allocation site execute multiple times or get context-merged?
4. **Verify may-/must-alias.** Which variables definitely point to the same object, which only possibly do, and which are definitely distinct objects?
5. **Inspect the heap transfer.** Did the analyzer perform a strong or weak update? Which old facts were dropped, which were kept, and what join occurred?
6. **Trace the CFG.** Does the write complete normally on every path to the read? Are there branches skipping the assignment, exceptions, or loops altering state?
7. **Check interprocedural effects.** Can calls between the write and read modify the field? Do helper summaries accurately model heap, aliases, and exceptions?
8. **Check Java semantics and concurrency.** Are array indices, nulls, overflow, expression evaluation order, or other threads' accesses involved?
9. **Construct a concrete counterexample.** If the tool provides an error trace, find inputs satisfying all conditions and producing that alias graph. If impossible, check for correlation loss or abstraction points.
10. **Decide and record evidence.** Fix the bug if the path is feasible; for proved false positives, consider model refinement, refactoring for clearer ownership, or a justified narrow suppression.

### Triage Checklist at the Write Site

| Question | Yes | No / not yet proved |
| --- | --- | --- |
| Is a single **concrete cell** known to be the target? | Strong grounds to consider strong update | Weak update or refine/split paths |
| Does that abstract location represent **one** concrete cell? | No summary-location barrier | Must not strong-update the entire summary cell |
| Does the write complete on the considered path? | Old value of target cell can be discarded | Must retain unwritten path or exceptions |
| Are other aliases to the same object updated consistently? | Subsequent reads can be modeled accurately | Risk of false positive/false negative |
| Are all relevant side effects/interleavings handled? | Conclusion fits model scope | Retain uncertainty and state assumptions |

## 11. Java Practice Exercises

A few JUnit 5 tests help verify the *actual runtime behavior* of the examples:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MemoryUpdateTest {
    @Test
    void strongUpdateThroughMustAliasChangesSameObject() {
        assertEquals(7, AliasIntroduction.example());
    }

    @Test
    void mayAliasWritesExactlyOneOfTwoObjects() {
        assertEquals(17, UpdateDemo.sumAfterWrite(true));
        assertEquals(7, UpdateDemo.sumAfterWrite(false));
    }

    @Test
    void arrayIndexChoiceChangesOneElement() {
        assertEquals(17, sumAfterArrayWrite(true));
        assertEquals(7, sumAfterArrayWrite(false));
    }

    private static int sumAfterArrayWrite(boolean first) {
        int[] values = {0, 10};
        int index = first ? 0 : 1;
        values[index] = 7;
        return values[0] + values[1];
    }
}
```

The tests exercise two input values for each illustrative method. They do not directly verify joins or points-to sets **inside an analyzer**; to evaluate static results, inspect the states computed by the tool and compare them with the actual outcome sets. This lesson has not executed an automated build or test run.

## 12. Self-Check Questions

**Question 1.** What is the most important difference between a strong update and a weak update?

**Answer:** A strong update removes old information for a **cell definitely written**; a weak update preserves old possibilities joined with the new value because the cell considered **might not be the target** of the write.

**Question 2.** Given `Pt(selected)={ℓL,ℓR}`, `H(ℓL.value)={0}`, `H(ℓR.value)={10}`, and statement `selected.value=7`, what does an independent constant-set analysis obtain?

**Answer:** `H'(ℓL.value)={0,7}` and `H'(ℓR.value)={7,10}`. One cannot aggressively replace both with `{7}`.

**Question 3.** In `UpdateDemo.sumAfterWrite`, what are the two actual return values?

**Answer:** `17` when `chooseLeft=true` and `7` when `chooseLeft=false`. Never are both fields updated to 7.

**Question 4.** Why is `Pt(p)` having only one element insufficient for a strong update?

**Answer:** That single element may be a **summary location**, representing multiple concrete objects such as objects created at the same allocation site across loop iterations. Writing one object does not mean writing all of them.

**Question 5.** If `q=p`, yet `p` may point to `ℓL` or `ℓR`, can both heap cells be strong-updated simultaneously?

**Answer:** No. `q` and `p` must-alias each other in any single execution, yet the target still has two possibilities at the merged analysis level.

**Question 6.** Given `values[index]=7` and `index∈{0,1}`, if the two elements are initially `0` and `10`, what do weak updates yield for the elements?

**Answer:** Element 0 has possibilities `{0,7}`; element 1 has possibilities `{10,7}`. At runtime, only one element is written per execution.

**Question 7.** Why must the summary of a helper returning `void` still describe effects on the heap?

**Answer:** The helper can modify fields of an object to which the caller still holds a reference. Omitting side effects can cause the analyzer to use stale field values when the caller reads after the call.

**Question 8.** How can a weak update cause a false positive?

**Answer:** It can retain an old value in a cell that a real path definitely overwrote, causing the analyzer to keep believing a dangerous value can still appear. Concluding a warning is false requires proving the write, aliasing, and read path actually guarantee excluding that value.

**Question 9.** How can an erroneous strong update be dangerous for security rules?

**Answer:** If one of several objects is "marked validated," an improper strong update across all objects erases the possibility that other objects remain unvalidated, leading to a false negative.

## Key Takeaways

- **Strong update** is valid only when the target cell is known with certainty and the write genuinely replaces the value of the **exact concrete cell** being modeled.
- **Weak update** retains both old and new values for cells that **may be written**, avoiding wrongly dropping real states.
- **A points-to singleton is insufficient** if the node is a summary object representing multiple concrete objects; **must-alias between two variables** likewise does not imply knowing a unique target heap cell.
- **Path sensitivity, heap abstraction, field/index sensitivity, and interprocedural summaries** determine what information survives a write.
- When handling Java warnings in IDEs, builds, or CI, trace **write target → points-to/alias → strong/weak transfer → read point → execution path**, then classify false positives or true positives with concrete evidence.
