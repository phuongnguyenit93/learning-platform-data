# Same Code Snippet, Different Results Across Models

> **Context:** This lesson belongs to the **Analysis Sensitivity** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module. The module explains static analysis of Java source code and bytecode—from control flow, data flow, and abstract interpretation to bug detection and security risks—and guides reading warnings, identifying false positives, and deploying tools in IDEs, builds, and CI. This lesson answers a practical question: **Why can two tools, or two configurations of the same tool, produce different conclusions when checking the exact same Java snippet?**

Not every difference is a tool bug. Different analysis models retain different kinds of information: **statement order, per-path conditions, method calling contexts, object identities, field names, and array indices**. When information is merged too early, a model can admit states that cannot happen in reality, generating spurious warnings. When real behavior is omitted, a model can produce unsound conclusions.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the concept of **analysis sensitivity** and distinguish it from **abstract domains**, **soundness levels**, and **rule scope**.
2. Trace the same Java method under three models: **flow-insensitive**, **flow-sensitive yet path-insensitive**, and **path-sensitive**.
3. State clearly why a `Possible null dereference` warning can appear under a coarse model yet disappear under a model preserving conditional correlation.
4. Compare **context-insensitive/context-sensitive** across multiple call sites, and **object-sensitive/object-insensitive** in object-oriented Java.
5. Compare **field-sensitive/field-insensitive**, **array-index-sensitive/index-insensitive**, and levels of **heap alias** handling.
6. Understand why higher precision generally costs more time and memory, and distinguish **false positives** due to approximation from **false negatives** due to missing modeling.
7. Read warning traces from IDE, build, and CI and decide whether to fix code, improve models, or suppress with justification.

## 1. One Program, Many Abstract Views

View a program as a set of feasible execution paths. Each concrete run has an input, a sequence of states, and an outcome. Static analysis must reason about many paths at once, so it must choose how to **encode information**.

For instance, before a dereference `name.length()`, a tool may know:

- Which statements assign to `name`;
- Whether `name` can receive `null`;
- Whether `name` receives `null` only when `enabled == false`;
- Whether `enabled` currently equals `true` on the path reaching the dereference;
- Which call returned `name` and what arguments that call received;
- Whether `name` resides in a field shared across other references.

A model knowing **more relationships** can prove more properties, though that does not mean it always runs fast or catches every bug.

### 1.1. Dimensions for Distinguishing State

| Analysis Dimension | Question the Model Attempts to Distinguish | Example Information Lost When Merged |
| --- | --- | --- |
| **Flow sensitivity** | Value at *which point in time*, before or after assignment? | Old `null` value vs. new `"ready"` value |
| **Path sensitivity** | Which conditions held true/false on the current path? | `enabled=true ⇒ name!=null` |
| **Context sensitivity** | Which caller/call site did this method invocation come from? | `identity("ok")` vs. `identity(null)` |
| **Object sensitivity** | Which runtime/abstract receiver object? | `good.name` vs. `bad.name` |
| **Field sensitivity** | Which field on the same object? | `profile.first` vs. `profile.second` |
| **Array-index sensitivity** | Which element of the same array? | `names[0]` vs. `names[1]` |
| **Heap/alias sensitivity** | Which expressions may point to the same object? | Does writing via `alias` affect `owner`? |
| **Exception sensitivity** (ability to model exceptional edges) | Did the call complete normally or throw an error? | Assigning from a return value even though the call threw an exception |

These names are **design axes**, not linear levels from “low to high.” A tool can be flow-sensitive yet context-insensitive; field-sensitive yet array-index-insensitive; path-sensitive on some rules but not others.

**Terminology note:** Some literature uses slightly different technical definitions for *object sensitivity*, *heap sensitivity*, or *exception sensitivity*. When comparing products, read the tool's actual model instead of inferring solely from labels.

## 2. Central Example: Same Java Code, Three Models Report Differently

Consider the method:

```java
static int displayLength(boolean enabled) {
    String label = null;

    if (enabled) {
        label = "ready";
    }

    if (enabled) {
        return label.length();
    }

    return 0;
}
```

**Truth under Java semantics:** This method **does not throw `NullPointerException`** at `label.length()`. Proof across both boolean inputs:

| `enabled` | After first `if` | Enters second `if`? | Result |
| --- | --- | --- | --- |
| `true` | `label = "ready"` | Yes | Returns `5` |
| `false` | `label = null` | No | Returns `0` |

There are only two feasible paths:

```text
enabled = true:
  label = null
  label = "ready"
  return label.length()  // 5

enabled = false:
  label = null
  skip label = "ready"
  skip label.length()
  return 0
```

No path satisfies `enabled == true` at `label.length()` while keeping `label == null`.

### 2.1. CFG and the Point of Correlation Loss

```mermaid
flowchart TD
    A["Entry: label = null"] --> B{"enabled?"}
    B -->|"true"| C["label = ready"]
    B -->|"false"| D["No assignment to label"]
    C --> E["Join after first if"]
    D --> E
    E --> F{"enabled?"}
    F -->|"true"| G["return label.length()"]
    F -->|"false"| H["return 0"]
```

At join point `E`, if the analyzer keeps only two **independent** properties:

```text
enabled ∈ {true, false}
label   ∈ {null, non-null}
```

it creates four combinations, including **infeasible** ones:

```text
(enabled = true, label = null)      // Cannot occur at join
(enabled = true, label = non-null)  // Possible
(enabled = false, label = null)     // Possible
(enabled = false, label = non-null) // Cannot occur at join
```

The spurious combination `(true, null)` is why a coarse model can warn of an NPE in the second `if (enabled)` branch.

## 3. Model A: Flow-Insensitive

**Flow-insensitive analysis** does not fully distinguish the order of updates to a variable across program locations. A simple model may collect all values ever assigned to `label`:

```text
Assignments observed:
  label = null
  label = "ready"

Summary for label in method:
  label ∈ {Null, NonNull}
        = MaybeNull
```

At `label.length()`, this model may conclude:

```text
label may be null
=> possible null dereference
```

**Outcome in the example:** the warning can be a **false positive**, because no execution path delivers `null` to `length()`.

However, one must not assert that *every* flow-insensitive tool will always warn here. A scanner may combine syntactic rules, custom condition proofs, or heuristics to suppress the warning even if its main data-flow engine is flow-insensitive. Here we are comparing a **hypothetical model that merely retains the set of assigned values**.

### 3.1. Why Does Ordering Information Matter?

Even without branches:

```java
static int lengthAfterOverwrite() {
    String text = null;
    text = "ok";
    return text.length(); // Safe in Java
}
```

A model knowing only that `text` received both `null` and `"ok"` may over-warn. A model knowing `"ok"` was assigned **after** `null`, before the read, can discard the old value.

## 4. Model B: Flow-Sensitive yet Path-Insensitive

**Flow-sensitive analysis** respects execution order: a new assignment can replace an old value along a given path. However, a **path-insensitive** model typically merges branch information at joins without preserving full correlation between conditions and data.

On `displayLength`:

**Before the first `if`:**

```text
label = Null
enabled = UnknownBoolean
```

**`enabled == true` branch:**

```text
label = NonNull
```

**`enabled == false` branch:**

```text
label = Null
```

**Join in a non-relational nullability domain:**

```text
Null ⊔ NonNull = MaybeNull
```

At the second `if (enabled)`, a model no longer knows that `enabled == true` always accompanies `label != null`. On taking the `true` branch, it only has:

```text
enabled == true
label == MaybeNull
```

And may warn:

```text
Possible null dereference at label.length()
```

**Outcome:** the model respected assignment order, yet **can still produce a false positive** due to losing correlation between `enabled` and `label`.

### 4.1. Distinguishing What Is Being Proved

The issue is not the assignment `label = "ready"`. The model knows it exists and happens on the true branch. The issue is that **the fact “true branch taken” no longer accompanies the value after the join**.

An analyzer can still be path-insensitive overall while using local rules, relational analysis, or *conditional refinement* strong enough to eliminate this case. Thus “flow-sensitive/path-insensitive” does not let us predict every warning without knowing the tool's abstract domain and transfer functions.

## 5. Model C: Path-Sensitive

**Path-sensitive analysis** retains path information or path-constraining conditions.

On the main example:

```text
Path P1:
  enabled = true
  label = "ready"
  if (enabled) = true
  label.length() = 5

Path P2:
  enabled = false
  label = null
  if (enabled) = false
  return 0
```

When examining `label.length()`, path `P2` is already excluded because it does not enter the branch. On path `P1`, `label != null`.

The error condition can be written as:

\[
(enabled = true) \land (label = null)
\]

combined with the relation produced by the snippet:

\[
enabled = true \Rightarrow label = \text{"ready"}
\]

The two constraints contradict. A symbolic executor or analyzer preserving sufficient correlation can conclude **there is no feasible NPE path** here.

### 5.1. Table of the Three Models on the Exact Same Code

| Illustrative Model Configuration | State at `label.length()` | NPE Warning? | Assessment |
| --- | --- | --- | --- |
| A — flow-insensitive, simple value set | `MaybeNull` | May warn | Spurious due to ignoring order |
| B — flow-sensitive, path-insensitive, non-relational nullability | `MaybeNull` | May warn | Spurious due to lost branch correlation |
| C — flow-sensitive, path-sensitive, preserves conditions | `NonNull` on all paths to sink | No warning needed | Matches actual behavior |

**Takeaway:** At the exact same line `label.length()`, outcomes differ because **models retain different information**, not because Java changes how it executes.

## 6. A Path-Sensitive Model Also Has Costs and Limits

When there are many independent branches:

```java
static int flags(boolean a, boolean b, boolean c) {
    int score = 0;
    if (a) score += 1;
    if (b) score += 2;
    if (c) score += 4;
    return score;
}
```

Three independent conditions yield up to 8 combinations. With `n` independent boolean branches, combinations can reach `2^n`. A symbolic executor keeping every path separate can consume substantial memory and solver time.

Common techniques used:

- Merging paths at selected joins to save resources;
- Using **path conditions** to prune contradictory branches;
- Capping depth, loop iterations, or analysis time;
- Using invariants, summaries, or abstract domains to preserve needed facts instead of all paths;
- Choosing high sensitivity for critical rules and lower sensitivity for others.

Hence, **path-sensitive does not mean all paths are explored**. Depth caps, loop models, libraries, and solver status must be checked.

### 6.1. Abstract Negatives and Positives

For an **over-approximating sound** analysis within a defined scope:

- If the model proves **no error state exists** at the inspected site, safety can be concluded for that property.
- If the model contains an error state, we only know **the bug is not ruled out**; spurious states can cause false positives.

An execution-evidence-oriented analysis like symbolic execution can find concrete buggy inputs, yet a model `SAT` result still needs verification of assumptions/libraries/Java semantics when used as evidence for a real system.

## 7. Flow Sensitivity: Comparing Two Versions with the Same Assignments

Consider:

```java
static int safeOverwrite() {
    String value = null;
    value = "safe";
    return value.length();
}

static int unsafeOverwrite() {
    String value = "safe";
    value = null;
    return value.length();
}
```

Both methods contain the assignments `null` and `"safe"`, differing only in **order**.

| Model | `safeOverwrite` | `unsafeOverwrite` |
| --- | --- | --- |
| Merges values method-wide, ignoring location | May conclude both `MaybeNull` | May conclude both `MaybeNull` |
| Tracks flow with valid strong updates | `NonNull` at read | `Null` at read |

Actual outcomes:

- `safeOverwrite()` returns `4`.
- `unsafeOverwrite()` throws `NullPointerException`.

An order-preserving model can distinguish both **the safe case** and **the real bug**. A flow-insensitive model may over-warn on the first method and fail to establish certainty on the second.

### 7.1. Flow-Sensitive Does Not Mean Path-Sensitive

`safeOverwrite` has no branches: flow sensitivity suffices. `displayLength` has **two correlated conditionals**: flow sensitivity with premature branch merging may fall short.

When addressing a false positive, identify whether **the missing fact is ordering or path conditions**. Enabling path sensitivity across all rules when only local strong updates are needed wastes resources.

## 8. Context Sensitivity: Same Callee, Two Different Callers

Context sensitivity concerns **who called the method, at which site, and with what facts**.

```java
static String identity(String input) {
    return input;
}

static int safeCaller() {
    return identity("ok").length();
}

static int unsafeCaller() {
    return identity(null).length();
}
```

**Reality:**

- `safeCaller()` returns `2`.
- `unsafeCaller()` throws `NullPointerException`.

### 8.1. Coarse Context-Insensitive Summary

If all calls to `identity` are merged:

```text
Input observed across call sites:
  input ∈ {NonNull, Null}

Method summary (coarse):
  return ∈ {NonNull, Null} = MaybeNull
```

Applying the coarse summary to both callers:

```text
safeCaller: identity("ok") returns MaybeNull  → possible NPE
unsafeCaller: identity(null) returns MaybeNull → possible NPE
```

The warning in `safeCaller` is a **false positive**. The warning in `unsafeCaller` is right about bug possibility, though the summary lacks precision to prove `null` definitely occurs.

### 8.2. Context-Sensitive Analysis

A model tracking per-call-site information:

```text
Context of safeCaller:
  identity.input = NonNull
  identity.return = NonNull

Context of unsafeCaller:
  identity.input = Null
  identity.return = Null
```

Therefore:

| Call Site | Inferred Return | Warning |
| --- | --- | --- |
| `safeCaller` | `NonNull` | No NPE warning needed |
| `unsafeCaller` | `Null` | Real NPE bug |

### 8.3. Relational Summaries Can Substitute for Cloning Contexts

A good summary can express:

```text
identity(arg0):
  return == arg0
```

Even without analyzing `identity`'s body separately for each caller, the tool applies the **return equals argument** relation at each call site. It eliminates the false positive in `safeCaller` and identifies the bug in `unsafeCaller`.

**Key reminder:** Context sensitivity is not the only remedy. Expressiveness of **method summaries**, ability to retain input/return relations, and summary application strategies matter just as much.

## 9. Call Strings, Object Sensitivity, and Dynamic Dispatch

Context-sensitive algorithms can distinguish contexts in several ways:

- **Call-site sensitivity:** inspects the `call` location leading to the method.
- **Call-string sensitivity:** keeps a sequence of recent call sites, usually bounded by length `k`.
- **Object sensitivity:** uses receiver-object information to separate instance-method contexts.
- **Type/points-to sensitivity:** combines target object sets with call graphs and the heap.

Do not assume two tools both labeled “context-sensitive” distinguish all of these dimensions identically.

### 9.1. Receiver Affects Instance Method Outcome

```java
static final class Reader {
    private final String text;

    Reader(String text) {
        this.text = text;
    }

    String read() {
        return text;
    }
}

static int safeReader() {
    Reader safe = new Reader("data");
    return safe.read().length();
}

static int unsafeReader() {
    Reader unsafe = new Reader(null);
    return unsafe.read().length();
}
```

If the analyzer merges the `Reader` objects from both call sites into a single abstract object with `text = MaybeNull`, it may warn of NPE in both. If it distinguishes the receiving objects/contexts:

```text
Receiver r1: text = NonNull → read() returns NonNull
Receiver r2: text = Null    → read() returns Null
```

then `safeReader` is safe, whereas `unsafeReader` has a real bug.

**Accurate distinction:** Object sensitivity has several definitions. This example highlights **distinguishing receiver/heap objects**; an implementation may achieve this via heap abstraction, instance-method contexts, or both, rather than a single “object-sensitive” flag.

### 9.2. Dynamic Targets Alter the Call Graph

```java
interface Mapper {
    String map(String value);
}

final class SafeMapper implements Mapper {
    public String map(String value) {
        return value == null ? "" : value.trim();
    }
}

final class NullMapper implements Mapper {
    public String map(String value) {
        return null;
    }
}

static int mappedLength(Mapper mapper, String value) {
    return mapper.map(value).length();
}
```

If `mapper` is a non-null `SafeMapper`, the return path is non-null. If `mapper` is `NullMapper`, `length()` throws NPE. If `mapper` itself is `null`, an NPE occurs **right when calling `map`**, before any return value exists.

A call-graph model that is:

- Too broad: assumes `NullMapper` can be called at a site that actually always receives `SafeMapper` → potential false positive.
- Too narrow: misses `NullMapper` at a site that can receive either → potential false negative.
- Backed by sharper points-to/dispatch analysis: distinguishes the appropriate receiver set per call site.

**Call graph precision** closely relates to sensitivity, yet does not coincide with any single dimension.

## 10. Object Sensitivity and Distinguishing Two Objects with the Same Field

Consider the code:

```java
static final class Profile {
    String name;
}

static int readKnownProfile() {
    Profile known = new Profile();
    Profile unknown = new Profile();

    known.name = "Ada";
    unknown.name = null;

    return known.name.length(); // 3
}
```

Two `Profile` objects are created at two separate `new` expressions. `known.name` differs from `unknown.name` despite sharing the same field name.

### 10.1. Coarse Heap Model: Mixes All Objects of the Same Class

An ultra-simple **object-insensitive** model might store:

```text
Profile.name ∈ {Null, NonNull}
```

It does not distinguish `known` from `unknown`, so it may warn of NPE at `known.name.length()`.

### 10.2. Object-Distinguishing Heap Model

Let `o1` be `known`'s object and `o2` be `unknown`'s object:

```text
Heap[o1, name] = NonNull
Heap[o2, name] = Null

PointsTo(known)   = {o1}
PointsTo(unknown) = {o2}
```

At `known.name.length()`, only `Heap[o1,name]` is read. There is no longer any reason for an NPE warning.

**This illustrates object-level precision in heap analysis.** One should not assume allocation-site analysis always confuses two `new` expressions at different locations; a standard allocation-site-sensitive model can distinguish them. Spurious warnings here arise when **the chosen model intentionally merges both objects**.

## 11. Field Sensitivity: One Object, Two Different Fields

Another example separates **object sensitivity** from **field sensitivity**:

```java
static final class Person {
    String first;
    String middle;
}

static int firstLength() {
    Person person = new Person();

    person.first = "Linh";
    person.middle = null;

    return person.first.length(); // 4
}
```

There is only **one object**. Distinguishing objects is insufficient: **fields `first` and `middle`** must be distinguished.

### 11.1. Field-Insensitive Model

A very coarse model might merge both reference fields into:

```text
Heap[person, any String field] = MaybeNull
```

With that model, reading `person.first` can evaluate to `MaybeNull` and emit a spurious warning.

### 11.2. Field-Sensitive Model

```text
Heap[person, first]  = NonNull
Heap[person, middle] = Null
```

At `person.first.length()`, the value is definitely non-`null`.

| Model | Conclusion on `person.first` | Consequence |
| --- | --- | --- |
| Merged fields | May be `null` because `person.middle` is `null` | Possible false positive |
| Separate fields | `NonNull` | No NPE warning needed |

**An extension:** For `person.first.middle`, the receiver of each dereference step must be tracked. Field-sensitive does not automatically guarantee receivers are non-null or all interprocedural side effects were accounted for.

## 12. Array-Index Sensitivity: Same Array, Two Elements

```java
static int firstNameLength() {
    String[] names = new String[2];

    names[0] = "Ada";
    names[1] = null;

    return names[0].length(); // 3
}
```

**Reality:** element `0` is non-null; element `1` is null; the method returns `3`.

### 12.1. Index-Insensitive Model

If all array elements are merged into a single slot:

```text
Array[a1, any index] = MaybeNull
```

the model may report an NPE at `names[0].length()`.

### 12.2. Index-Sensitive Model

```text
Array[a1, 0] = NonNull
Array[a1, 1] = Null
```

This model proves `names[0].length()` is null-safe.

### 12.3. Symbolic Indices Complicate the Model

```java
static int readName(String[] names, int index) {
    return names[index].length();
}
```

With unknown `index`, a tool may need to simultaneously track:

1. Can `names` be `null`?
2. Is `0 <= index < names.length` guaranteed?
3. Can `names[index]` be `null`?
4. Is there a path throwing an exception before `length()` due to an invalid index?

An index-sensitive analyzer may know `names[0]` and `names[1]` yet still need **range** analysis or **path conditions** to determine the actual index. A label “array-index-sensitive” does not guarantee solving arbitrary index expressions.

## 13. Aliases, Strong Updates, and Weak Updates

**Aliasing** occurs when two references can point to the same object. A heap write must be handled differently depending on whether the **target memory slot** is known with certainty.

### 13.1. One Definite Object: Strong Update

```java
static final class Box {
    String text;
}

static int safeWrite() {
    Box box = new Box();

    box.text = null;
    box.text = "ok";

    return box.text.length(); // 2
}
```

If `box` is a distinct object, the analyzer knows the second write definitely replaces field `text`:

```text
Heap[o1, text] = Null
Strong update with "ok":
Heap[o1, text] = NonNull
```

A **flow-sensitive, field-sensitive, object-aware** model can confirm safety.

### 13.2. Multiple Possible Objects: Weak Update

```java
static int chooseBox(boolean flag) {
    Box left = new Box();
    Box right = new Box();

    left.text = "L";
    right.text = null;

    Box selected = flag ? left : right;
    selected.text = "READY";

    return left.text.length();
}
```

Actual paths:

| `flag` | After `selected.text = "READY"` | `left.text.length()` |
| --- | --- | --- |
| `true` | `left.text = "READY"` | `5` |
| `false` | `right.text = "READY"`; `left.text = "L"` | `1` |

A model that does not keep both paths separate knows only that `selected` may point to `left` or `right`. At the write, both possibilities must be covered via a **weak update**:

```text
Before:
  Heap[left, text]  = {"L"}
  Heap[right, text] = {null}

May points-to(selected) = {left, right}

After weak update:
  Heap[left, text]  = {"L", "READY"}
  Heap[right, text] = {null, "READY"}
```

Despite losing the relation between `flag` and the field value, the analyzer still sees `left.text` is always non-`null` and can rule out an NPE at `left.text.length()`.

**Lesson:** A weak update does not inevitably cause a false positive. Spurious warnings appear only when the lost information matters to the property being proved.

### 13.3. When Must Strong Updates Not Be Used?

One must not overwrite the entire state of an abstract object if it represents **multiple runtime objects** and the write affects only one of them. For instance, a `new Box()` allocation site inside a loop can create many merged objects. Even if the points-to set has a single abstract object, a strong update without uniqueness checks can **erase values that still exist**, leading to false negatives.

Flow sensitivity, object distinction, aliases, and strong-update conditions must be evaluated together.

## 14. Domain Precision and Sensitivity Are Two Different Issues

When looking at the same snippet and seeing tools report differently, the cause is not always path/context/field sensitivity. Sometimes the cause is the **abstract domain**.

```java
static int divideSafely(boolean positive) {
    int divisor = positive ? 1 : -1;
    return 10 / divisor;
}
```

The concrete value set of `divisor` is `{-1, 1}`.

### 14.1. Interval Domain Can Introduce Spurious Values

An **interval** domain joins both branches:

```text
[-1, -1] ⊔ [1, 1] = [-1, 1]
```

`[-1,1]` contains `0` even though runtime only sees `-1` and `1`. A checker relying solely on intervals may report division by zero.

### 14.2. Disjoint-Set Domain or Non-Zero Property Can Prove Safety

A domain retaining small value sets:

```text
divisor ∈ {-1, 1}
```

or a property:

```text
divisor is DefinitelyNonZero
```

can rule out division by zero.

**Both models can be equally flow-sensitive and path-insensitive.** The difference lies in **how the domain represents value sets after join**, not necessarily in path sensitivity.

### 14.3. Cause Classification Guide

| Spurious Warning | Related Missing Information |
| --- | --- |
| Assigned `null` then `"ok"`, yet still warned | Statement order, strong update (**flow sensitivity**) |
| Same `enabled` guards write and read, yet still warned | Conditional correlation (**path/relational precision**) |
| `identity("ok")` mixed with `identity(null)` | Caller context or non-relational summary |
| Two distinct objects have fields merged | Heap/object abstraction |
| Field `first` mixed with `middle` | Field sensitivity |
| `names[0]` mixed with `names[1]` | Array-index sensitivity |
| Set `{-1,1}` turned into interval `[-1,1]` | Abstract domain/join precision |
| Analyzer misses call/reflection | Missing call graph or model (not merely “low sensitivity”) |

**Diagnosing the exact missing dimension** helps choose an effective solution, avoiding expensive options that do not address the root cause.

## 15. Exception Edges Also Affect Conclusions on the Same Code

A Java example:

```java
static int parseOrDefault(String text) {
    int value = 10;

    try {
        value = Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return value;
    }

    return value;
}
```

Two kinds of paths:

- **Normal:** `parseInt` returns an integer; assignment `value = result` completes; returns parsed number.
- **Exceptional:** `parseInt` throws `NumberFormatException` before completing the assignment; `catch` returns the initial `10`.

With `text = "oops"`, `parseOrDefault` returns `10`.

An analyzer properly handling **exceptional flow** knows `value` did not receive a “parsed value” along the exception edge. A model ignoring exceptions may:

- Miss the path returning `10`;
- Infer a wrong return value range;
- Or report infeasible conditions by mixing pre-call and post-call assignments.

**This is not solely flow/path sensitivity:** appropriate **exceptional edges** must be modeled for the rule's target. `javac`, the bytecode verifier, and bug checkers have different responsibilities; a bytecode checker can construct handler edges from the exception table yet still miss certain library behaviors without summaries.

### 15.1. Java Semantics Must Be Preserved in the Model

Even with high sensitivity, an analyzer using wrong semantics can reach wrong conclusions. Example:

```java
static boolean wraps(int n) {
    return n + 1 < n;
}
```

With `n = Integer.MAX_VALUE`, the result is `true` due to Java `int` overflow. An unbounded mathematical integer model would claim `n+1<n` is always false—a **false negative** if searching for wraparound behavior.

Similarly, nullability, short-circuiting, array bounds, casts, unchecked exceptions, and heap effects must be considered when within rule scope.

## 16. Results Table Across All Examples

The table below summarizes **possible outcomes of the illustrative models**, not a promise that every product with a given label will warn identically.

| Code to Analyze | Coarse Model | Model Retaining Needed Info | Runtime Truth |
| --- | --- | --- | --- |
| `displayLength(enabled)` | Merges branches, `label=MaybeNull` → may warn NPE | Preserves `enabled ⇒ label!=null` at read | No NPE |
| `safeOverwrite()` | Merges assigned values → may warn NPE | Flow-sensitive strong update | No NPE |
| `unsafeOverwrite()` | Knows only `MaybeNull` | Flow-sensitive concludes `Null` at read | NPE |
| `safeCaller()` calling `identity("ok")` | Shared summary `MaybeNull` → may warn | Context/relational summary | No NPE |
| `unsafeCaller()` calling `identity(null)` | Shared summary `MaybeNull` | Context/relational summary | NPE |
| `readKnownProfile()` | Merges all `Profile.name` → may warn | Distinguishes objects `o1` and `o2` | No NPE |
| `firstLength()` | Merges `first` and `middle` → may warn | Field-sensitive | No NPE |
| `firstNameLength()` | Merges array elements → may warn | Index-sensitive | No NPE |
| `divideSafely()` | Interval contains 0 → may warn division by 0 | Domain keeps set `{-1,1}` or `NonZero` | No division by 0 |
| `parseOrDefault("oops")` | Ignores exception edge → wrong result | Models exceptional flow | Returns `10` |

In the table, **may warn** is a conditional prediction about a specific model. When working with real tools, inspect the rule, level of flow/path/context sensitivity, and actual traces produced by the tool.

## 17. Analysis Sensitivity and False Positives / False Negatives

Conclusions are commonly organized into four categories:

| Outcome | Meaning |
| --- | --- |
| **True positive** | Warning reflects a real bug or contract violation |
| **False positive** | Warning issued, yet the flagged path/state cannot actually occur |
| **False negative** | A real bug exists, yet the tool fails to detect it |
| **True negative** | No bug exists, and the tool does not warn |

### 17.1. Raising Sensitivity Can Reduce False Positives

In `displayLength`, keeping the correlation between `enabled` and `label` eliminates the spurious state. In `identity`, separating call sites or using relational summaries avoids leaking `null` from one caller to another.

### 17.2. Raising Sensitivity Does Not Guarantee Zero False Positives

Even when path-sensitive:

- The call graph may still include an infeasible target;
- Intervals may still introduce spurious values;
- A library may be modeled with an unknown return;
- Heap abstraction may still merge multiple objects;
- The analyzer may merge paths to stay within resource budgets.

### 17.3. An Incomplete Model Can Produce False Negatives

Suppose an analyzer ignores the override `NullMapper.map`, omits unchecked exceptions, or fails to track fields mutated inside a callee. That is a **missing real-behavior path** issue, not simply “too little context.”

A theoretically sound **over-approximating** analysis must cover all behaviors within its defined scope and assumptions. Yet real tools use heuristics, resource caps, and partial models; each rule's policy must be checked.

### 17.4. Zero Warnings Is Not System-Wide Proof of Safety

“Zero warnings in build” is strong only when it is clear:

- Which properties were checked?
- Which files, classes, dependencies, and tool versions were scanned?
- Were dynamic dispatch, reflection, native calls, concurrency, and environment modeled?
- Did the engine time out or stop at a depth cap?
- What soundness guarantees, under what conditions, does the analysis have?

Do not extrapolate local evidence into an absolute guarantee about the software.

## 18. Cost Trade-offs: More Sensitive Is Not Always Better

High sensitivity often enables proving more precise properties for certain bug classes. Yet the model usually has to store more data and process more cases.

| Sensitivity Increase | Cost That May Increase | When Useful |
| --- | --- | --- |
| Flow-sensitive | Per-CFG-point state, fixed-point updates | Definite assignment, nullability after reassignment |
| Path-sensitive | State/path count; solver; path merging | Correlated conditions, avoiding false paths |
| Context-sensitive | Call graph and summaries across callers | Same library called with different preconditions |
| Object-sensitive | More abstract objects and contexts | Java polymorphism, factories, instance state |
| Field-sensitive | Heap slots per field | Independently initialized fields |
| Array-index-sensitive | Heap/value slots per index; index constraints | Small arrays, constant/well-bounded indices |
| Precise alias/heap | Points-to, heap summaries, strong/weak updates | Resource ownership, mutable objects, taint via fields |
| Detailed exceptions | Exception edges, handler matching, throw-path heap effects | Cleanup, parsing/validation, error APIs |
| Richer numerical domains | Complex joins/transfers, memory/time | Bounds, overflow, divide-by-zero, invariants |

**There is no universal “enable first” priority across all projects.** If the bug is mainly at `field`, context sensitivity may not be the right lever. If a false positive stems from path conditions, sharpening range domains may not eliminate it.

In CI, we must also balance **runtime, acceptable noise level, and rule trustworthiness**. An analysis is useful when it delivers warnings of high enough quality for the development team to act on, not merely because it runs a complex algorithm.

## 19. Reading the Same Warning Under Three Configurations

Suppose a tool produces an illustrative alert:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Method: displayLength(boolean enabled)
Location: return label.length()
Abstract state: label = MaybeNull
Trace: entry -> first-if join -> second-if true -> dereference
```

This is a simulated example, not a standard format of any product.

### 19.1. Configuration A Case

The analyzer only noted that `label` received both `null` and `"ready"`. The warning may come from flow-insensitive analysis.

**Evidence to look for:** is `"ready"` always assigned before any path reaches `length()`? If yes, the warning is spurious due to ignoring order.

### 19.2. Configuration B Case

The analyzer tracks flow, giving `label = MaybeNull` after join, yet loses the correlation between `enabled` and `label`.

**Evidence to look for:** which branch sets `label != null`, and does the condition at the read force that branch to have run? If yes, the warning is spurious due to lost correlation.

### 19.3. Configuration C Case

The analyzer retains paths and conditions. Any real trace reaching `label.length()` must satisfy `enabled == true`, hence `label = "ready"`. No feasible NPE condition exists.

**Action:** If the code is already right and the team wants to keep a useful rule active for other cases, prefer clarifying the invariant via design or suitable configuration rather than disabling the rule project-wide. For example, one can rewrite to keep the relation in a local expression:

```java
static int displayLength(boolean enabled) {
    if (!enabled) {
        return 0;
    }

    String label = "ready";
    return label.length();
}
```

The new code is behaviorally equivalent to the main example while making clear that `label` is created only after `enabled == true` is established. Simpler analyzers can also easily verify `label != null`.

**Note:** Refactoring to clarify invariants is useful, yet one should not make code harder to understand merely to “please a tool” when the analysis has limits.

## 20. Warning Triage Workflow in IDE, Build, and CI

When encountering a data-flow-dependent warning, follow this sequence:

1. **Identify the sink:** dereference, division by zero, array access, use-after-close resource, or SQL execution?
2. **Identify the reported state:** `MaybeNull`, numeric interval, tainted, unknown, closed/open?
3. **Locate sources and assignments:** before/after which statements does the state arise? Is it a strong or weak update?
4. **Inspect the CFG:** which join merges branches? Which branches `return/throw` early and never reach the sink?
5. **Check path conditions:** is there a `flag ⇒ value!=null` correlation or a guard excluding the error path?
6. **Check the call chain:** do multiple callers share the callee, and does the summary merge arguments/returns?
7. **Check receiver and heap:** do two objects/fields/array elements actually alias?
8. **Check exceptions and APIs:** can a throw path leave an assignment incomplete, or is a library modeled too coarsely?
9. **Look for a witness:** is there a concrete input and call order producing the bug? If not, can the error path be proved infeasible?
10. **Decide on resolution:** fix the real bug, improve API/guards, tune analysis settings, or suppress locally with a specific justification.
11. **Verify in pipeline:** compile, run tests, compare warnings before/after under the same tool version and configuration; keep regression tests for real bugs.

Specifically distinguish **“the model is not precise enough to prove safety”** from **“the program genuinely has a buggy path.”** A trace ending in `MaybeNull` does not by itself prove an input exists making the reference `null`.

### 20.1. When Is It a Real Bug?

```java
static int realBug(boolean flag) {
    String label = null;

    if (flag) {
        label = "ready";
    }

    return label.length(); // flag=false causes NPE
}
```

Unlike `displayLength`, this method **always** reaches the dereference whether `flag` is true or false.

Input `flag=false` is a witness for a real bug. A path-sensitive model will warn accurately. A coarse model can also warn accurately about the **possibility** of a bug, even if it cannot point to the exact path.

What matters in review is **checking warnings against feasible conditions**, rather than judging by algorithm complexity.

### 20.2. Tests Verifying Both Cases

Illustrative JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class SensitivityExampleTest {
    static int displayLength(boolean enabled) {
        String label = null;
        if (enabled) {
            label = "ready";
        }
        if (enabled) {
            return label.length();
        }
        return 0;
    }

    static int realBug(boolean flag) {
        String label = null;
        if (flag) {
            label = "ready";
        }
        return label.length();
    }

    @Test
    void safeForBothBooleanInputs() {
        assertEquals(5, displayLength(true));
        assertEquals(0, displayLength(false));
    }

    @Test
    void realBugCanBeReproduced() {
        assertThrows(NullPointerException.class, () -> realBug(false));
    }
}
```

With a boolean having only two values, the test on `displayLength` covers both parameter cases; yet on a general program with large inputs/heap/concurrency, **finite tests do not prove all behaviors safe**. Static analysis and testing complement each other.

## 21. Choosing Sensitivity by Problem and Budget

A large Java system may require a layered strategy:

| Task | Sensitivity to Consider | Why |
| --- | --- | --- |
| Fast checks while typing | Local flow-sensitive analysis, low-cost rules | Fast feedback, easy to understand |
| Nullability across APIs | Relational summaries, appropriate context/points-to | Reduces mixing callers |
| Resource leak/use-after-close checks | Flow + alias + exceptional paths + ownership | Resource states across multiple paths |
| SQL injection/taint analysis | Interprocedural, field/heap-aware, source-to-sink | Data flows through methods/fields/collections |
| Range/bounds analysis | Range domain, path refinement, loops/fixpoint | Must prove index conditions |
| Periodic deep SAST | Deeper paths/contexts with larger budgets | Finds long chains hard to verify |
| CI checking new changes | Stable rules, clear baseline and budget | Avoids noisy alerts and keeps runtime bounded |

These are **organizational suggestions**, not a guarantee that every product lets you toggle individual sensitivities. Many tools fix techniques at the rule or pipeline level without exposing matching configuration switches.

### 21.1. Useful Metrics When Comparing Configurations

- Number of new warnings on the same commit, file set, and dependencies;
- Rate of warnings with a witness or reproduction path;
- Rate of triaged warnings confirmed as false positives;
- Number of real bugs detected on a validation benchmark;
- Runtime, memory usage, timeouts/skipped paths;
- Trace quality and ability to pinpoint source–sink;
- Result stability across repeated runs with the same configuration.

**Do not evaluate by lowest warning count:** a tool missing bugs can look “cleaner” yet provide no greater safety. Conversely, many unverified warnings do not mean a tool finds more real bugs.

## 22. Practice Exercises

### Exercise 1 — Distinguishing Flow-Insensitive and Flow-Sensitive

```java
static int example() {
    String message = null;
    message = "done";
    return message.length();
}
```

Which analysis needs to retain what information to prove safety? If both values of `message` are simply merged, what could the result be?

### Exercise 2 — Identifying Path Correlation

```java
static int example(boolean ready) {
    String token = null;
    if (ready) {
        token = "x";
    }
    if (ready) {
        return token.length();
    }
    return 0;
}
```

Is there a runtime bug? Why might a flow-sensitive yet path-insensitive analysis in a simple nullability domain still warn?

### Exercise 3 — Context-Insensitive Summary Trap

```java
static String echo(String value) {
    return value;
}
static int valid() {
    return echo("ok").length();
}
static int invalid() {
    return echo(null).length();
}
```

In which method is the warning a false positive if a shared summary returns `MaybeNull`? Write a more accurate relational summary.

### Exercise 4 — Same Object, Different Fields

```java
static final class Record {
    String id;
    String note;
}
static int example() {
    Record record = new Record();
    record.id = "A1";
    record.note = null;
    return record.id.length();
}
```

Does the tool need field sensitivity or object sensitivity to distinguish `id` and `note` in this single object? What is the actual return value of the method?

### Exercise 5 — Same Field, Different Objects

```java
static final class Record {
    String id;
}
static int example() {
    Record a = new Record();
    Record b = new Record();
    a.id = "A1";
    b.id = null;
    return a.id.length();
}
```

If a heap model merges both objects of the same class, why can a warning appear? What accurate measure fits?

### Exercise 6 — Array Indices and Nullability

```java
static int example() {
    String[] labels = new String[2];
    labels[0] = "ok";
    labels[1] = null;
    return labels[0].length();
}
```

What are the value sets of `labels[0]` and `labels[1]`? What might an index-insensitive model conclude?

### Exercise 7 — Domain or Path Sensitivity?

```java
static int example(boolean flag) {
    int d = flag ? -2 : 2;
    return 10 / d;
}
```

If a checker uses interval `[-2,2]` and reports division by zero, is the cause necessarily a lack of path sensitivity? Name a domain that can eliminate the warning without keeping two separate paths.

### Exercise 8 — Strong Update and Weak Update

```java
static int example(boolean flag) {
    Box a = new Box();
    Box b = new Box();
    a.text = "A";
    b.text = null;

    Box selected = flag ? a : b;
    selected.text = "READY";
    return a.text.length();
}
```

What values should a flow-sensitive model that does not separate both paths retain in `a.text` and `b.text` after the write? Is there a real NPE?

### Exercise 9 — Exceptions

```java
static int parse(String text) {
    int result = 9;
    try {
        result = Integer.parseInt(text);
    } catch (NumberFormatException error) {
        return result;
    }
    return result;
}
```

What is the return value for `text="bad"`? Why can an analyzer ignoring exceptional edges infer wrongly?

### Exercise 10 — Warning Triage

A tool reports `POSSIBLE_NULL_DEREFERENCE` in `safeCaller` when `identity("ok").length()` is called. The report notes `identity`'s input is `MaybeNull` because “caller A and caller B merged.” Identify the lost information, the false-positive evidence, and two improvement directions.

### Exercise 11 — Distinguishing a Real Bug from a Spurious Warning

```java
static int maybeCrash(boolean enabled) {
    String value = null;
    if (enabled) {
        value = "ok";
    }
    return value.length();
}
```

Provide an input causing the error. Explain why both coarse and precise analyses can warn accurately.

### Exercise 12 — Choosing Sensitivity for Security Checks

A data flow in a Java application goes from an HTTP request, through a setter updating a field on a service object, and is later read by another method to concatenate into a SQL string. List at least three analysis capabilities needed to trace this flow and how to fix the code to mitigate SQL injection risk.

### Suggested Answers

- **Exercise 1:** Flow-sensitive tracks order and strong-updates `message` to `NonNull` before `length()`. Merging `null` and `"done"` can yield `MaybeNull` and a spurious warning. Runtime returns `4`.
- **Exercise 2:** No NPE: when `ready=true`, `token="x"`; `false` never reaches the dereference. A join model losing `ready=true ⇒ token!=null` may over-warn.
- **Exercise 3:** The warning in `valid` is a false positive; `invalid` has a real bug. Good summary: `return == arg0`.
- **Exercise 4:** Needs **field sensitivity**; object sensitivity alone does not separate `id`/`note`. Returns `2`.
- **Exercise 5:** Needs **object/heap location separation**; merging `a.id` and `b.id` into one slot lets `b`'s null value cause a spurious warning. Actual result `2`.
- **Exercise 6:** `labels[0]=NonNull`, `labels[1]=Null`. Index-insensitive may assign `MaybeNull` to all elements and warn falsely at index 0.
- **Exercise 7:** Not necessarily. The interval domain loses `d∈{-2,2}`; a disjoint-set domain or `DefinitelyNonZero` property can rule out the warning without splitting paths.
- **Exercise 8:** Weak update yields `a.text∈{"A","READY"}`, `b.text∈{null,"READY"}`; `a.text` is always non-null, so no NPE occurs at that read.
- **Exercise 9:** Returns `9`. The assignment from `parseInt` does not complete when an exception is thrown, so `result` stays 9 on entering `catch`.
- **Exercise 10:** Lost caller context or a summary lacking input–return relations. `"ok"` is non-null and `identity` returns its argument unchanged. Can use summary `return==arg0` or separate call-site contexts; then verify the report.
- **Exercise 11:** `enabled=false` leaves `value==null` at `length()`, causing a real NPE. High sensitivity helps pinpoint the witness, not necessarily eliminate the warning.
- **Exercise 12:** Needs HTTP source models, interprocedural data propagation, heap/field aliasing, taint flow to SQL sinks, and JDBC library modeling; prefer `PreparedStatement` with bound parameters rather than directly concatenating user data into SQL syntax.

## 23. Summary

- **The same Java snippet under different models can produce different warnings**, because the levels of information retained about flow, paths, callers, receivers, fields, indices, and aliases differ.
- **Flow sensitivity** preserves assignment order; **path sensitivity** preserves conditional correlation; **context sensitivity** separates invocations; **object/field/array sensitivity** separates memory slots.
- In `displayLength`, a coarse model may warn of NPE due to `label=MaybeNull`, yet any path reaching `label.length()` satisfies `enabled=true` and `label="ready"`, making the warning a **false positive**.
- **Abstract domains** are a separate choice: interval `[-1,1]` can admit `0` even when the real set is `{-1,1}`. Not every imprecision is cured by increasing path sensitivity.
- Higher sensitivity can cut false positives yet **increases cost** and does not automatically fix gaps in library models, exceptions, concurrency, or Java overflow.
- Warnings can be real bugs or spurious paths; find **feasible inputs, traces, conditions, call chains, heap locations, and the model used** before deciding.
- When integrating static analysis into IDE/build/CI, compare configurations on the same source code and rules, tracking **detection quality, false positive counts, timeouts, and operational cost**, not merely warning counts.

**Terms:** analysis sensitivity, flow-sensitive, flow-insensitive, path-sensitive, path-insensitive, context-sensitive, context-insensitive, call-site sensitivity, object sensitivity, field sensitivity, array-index sensitivity, points-to, aliasing, strong update, weak update, abstract domain, relational invariant, false positive, false negative, soundness, precision, method summary, dynamic dispatch.

**Foundational references:** These techniques belong to data-flow analysis and abstract interpretation theory; they can be cross-referenced with the *Java Language Specification* for conditionals, invocations, null dereferences, array accesses, and abrupt/exceptional completion. Result tables in this lesson are **well-defined pedagogical models**, not mandatory claims about internal configurations or algorithms of SpotBugs, PMD, Sonar, or any specific product.
