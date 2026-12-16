# Value Interval and Nullability Abstraction

## 1. Why Does Static Analysis Need to Abstract Values?

A Java program receives unknown inputs, can branch many ways, and can loop many times. If we tried to run the program on **every** input and record every state, we would face an enormous—or mathematically infinite, in models with unbounded memory, I/O, and loop counts—state space. Static analysis needs a concise way to represent many states at once.

**Abstract interpretation** is a reasoning framework that replaces a set of concrete states with a more tractable **abstract state**. Two commonly used forms of information in Java code analysis are:

- **Value interval:** instead of knowing the exact number an `int` variable equals, the tool knows it lies within an interval, such as `count ∈ [0, 10]`.
- **Nullability (nullness):** instead of knowing a specific object address, the tool knows whether a reference is definitely `null`, definitely **not `null`**, or **may be `null`**.

The lesson **Value Interval and Nullability Abstraction** belongs to the **Abstract Interpretation** chapter in module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. These abstract domains help tools detect `null` dereferences, always-true/always-false conditions, divisions with potentially `0` denominators, out-of-bounds indices, and infeasible paths. They also provide the basis for explaining **false positives** when integrating Java analyzers into IDEs, builds, and CI.

After this lesson, you will be able to:

1. Convert a concrete value set into an interval representation and a nullness state.
2. Understand precision order, *join*, *meet*, and *transfer functions*.
3. Track state across assignments, `if` branches, array reads, method calls, and loops.
4. Describe why *fixpoints*, *widening*, and sometimes *narrowing* are needed.
5. Evaluate Java warnings based on the limitations of abstract domains, especially overflow, inter-variable relationships, and state mutation.

## 2. From Concrete Value Sets to an Abstract State

Suppose `level` in a program can only take the concrete values `{2, 4, 7}`. We can replace the entire set with the interval **`[2, 7]`**. This representation is compact yet **loses information**: `[2, 7]` also includes `3`, `5`, and `6`, even though those values do not belong to the original set at all.

```text
Concrete set that can occur:  {2, 4, 7}
Interval abstraction:         [2, 7]
Extra values introduced:      {3, 5, 6}
```

For references:

```java
String name = chooseDefault ? "guest" : null;
```

Without knowing `chooseDefault`, the tool can describe `name` with the state **MaybeNull**. This state represents both `null` and any non-`null` reference compatible with the variable's type.

### 2.1. Conservatism and the Goal of Soundness

An **over-approximating** analysis tries to ensure that every runtime state within the model's scope lies in the set of states represented by the abstract result. If an analysis is **sound with respect to a property and stated assumptions**, a conclusion of "no errors of that kind" carries proof value within the model. However, over-approximation can retain extra states that do not actually occur, so it can still report **false positives**.

Two conceptual mappings:

- **Abstraction `α`:** goes from a concrete state set to an abstract value, e.g., `α({2, 4, 7}) = [2, 7]`.
- **Concretization `γ`:** explains which states an abstract value represents, e.g., `γ([2, 7]) = {2, 3, 4, 5, 6, 7}` in the `int` domain.

An abstract interpretation meeting the over-approximation goal must preserve the relation: **the real value set lies inside the set described by `γ`** at every significant program point. Not every practical analysis tool is strictly sound across all of Java: reflection, native code, concurrent mutation, missing classpath configuration, or resource limits can affect conclusions. Therefore, one must know a tool's **scope and assumptions** before treating its results as a guarantee.

## 3. Value Interval Domain: `Interval`

### 3.1. Elements of the Domain

An interval element is usually written `[l, u]`, where `l` is the lower bound and `u` is the upper bound (`l <= u`). A simple interval domain contains:

| Notation | Meaning | Concrete set represented |
| --- | --- | --- |
| `[5, 5]` | Variable is definitely `5` | `{5}` |
| `[0, 10]` | Variable is from `0` to `10`, inclusive | `{0, 1, ..., 10}` |
| `[−∞, 4]` | Has upper bound, lower bound unknown | All numbers not exceeding `4` in the modeled number domain |
| `⊤` (*top*) | No useful bounds on value known | All possible values of the type under consideration |
| `⊥` (*bottom*) | No value/state | Empty set `∅` |

The symbols `−∞` and `+∞` above are commonly used when introducing intervals over **mathematical integers**. When analyzing Java `int`, actual values only run from `Integer.MIN_VALUE` to `Integer.MAX_VALUE`; a representation of `⊤` for `int` may correspond to that finite interval. Do not interpret `+∞` as a value storable in a Java `int` variable.

### 3.2. Precision Order and `join`

Write `a ⊑ b` if `a` is **at least as precise as** `b`, meaning `γ(a) ⊆ γ(b)`. For example:

```text
[2, 2] ⊑ [0, 10] ⊑ ⊤
⊥ ⊑ [2, 2]
```

When two control paths merge, tools usually use **join `⊔`** to find an interval containing both states:

```text
[2, 4] ⊔ [8, 10] = [2, 10]
[5, 5] ⊔ [9, 9] = [5, 9]
⊥ ⊔ [3, 7]      = [3, 7]
```

For non-empty intervals, join takes the **smaller lower bound** and the **larger upper bound**. As a result, all values from both branches are preserved; in return, merging may introduce values that are only approximation possibilities.

### 3.3. `meet` for Narrowing by Conditions

**Meet `⊓`** in the interval domain corresponds to the intersection of two intervals if that intersection is non-empty:

```text
[0, 10] ⊓ [5, 20] = [5, 10]
[0, 10] ⊓ [20, 30] = ⊥
```

Suppose at a program point we know `x ∈ [0, 10]`. When taking the branch `if (x >= 7)`, the tool can narrow the state to `x ∈ [7, 10]`. On the `else` branch, the state becomes `x ∈ [0, 6]`. This is **branch refinement/filtering**: an `if` condition supplies new information, though narrowing must match the Java semantics of the expression.

## 4. Interval Transfer Functions for Assignments and Arithmetic

A *transfer function* describes how a statement updates the abstract state. In the interval domain over mathematical integers, we can illustrate:

| Expression or statement | Input state | Output state / prediction |
| --- | --- | --- |
| `x = 5;` | `x` unknown | `x = [5, 5]` |
| `y = x + 3;` | `x = [2, 6]` | `y = [5, 9]` |
| `z = a - b;` | `a = [8, 12]`, `b = [1, 3]` | `z = [5, 11]` |
| `w = a * b;` | `a = [2, 4]`, `b = [−3, 5]` | `w = [−12, 20]` |
| `if (x < 4)` taking true branch | `x = [0, 9]` | `x = [0, 3]` |
| `if (x < 4)` taking false branch | `x = [0, 9]` | `x = [4, 9]` |

The addition/subtraction/multiplication rules in the table above assume **no overflow when representing the result**. A sound Java analyzer must use fixed-width signed integer semantics, or widen the result to a safer interval when wrap-around can occur.

### 4.1. Multiplication and Division Are More Complex Than Addition

Given two intervals `[a, b]` and `[c, d]` over mathematical integers, the bounding interval of their product typically takes the minimum and maximum of the four products `ac`, `ad`, `bc`, `bd`. Division requires additionally watching for **a potentially `0` denominator**:

```java
static int ratio(int numerator, int denominator) {
    return numerator / denominator;
}
```

If `denominator ∈ [−2, 3]`, this domain **includes `0`**; hence the division may throw `ArithmeticException`. If there is a check:

```java
if (denominator == 0) {
    throw new IllegalArgumentException("zero denominator");
}
return numerator / denominator;
```

On the normal path reaching the division, the denominator is **not `0`**. A **single-interval domain** cannot accurately represent the union of two segments `[-2, -1] ∪ [1, 3]` as one interval; joining them into `[-2, 3]` includes `0` again. The analyzer may need **separate branch tracking**, a domain holding sets of intervals, or an auxiliary *non-zero* property to keep the denominator safe.

### 4.2. Java Operations Are Not Always Like Mathematical Integer Operations

```java
int max = Integer.MAX_VALUE;
int wrapped = max + 1;       // Integer.MIN_VALUE
long wider = (long) max + 1; // 2147483648L
```

Concluding `max + 1 ∈ [2147483648, 2147483648]` is **incorrect** for an expression of Java type `int`. A tool can choose an interval domain over **bit-vectors with overflow**, or use a conservative rule: when wrap-around is possible and cannot be represented accurately by one interval, widen to a domain covering all outcomes that can actually occur. For addition intended to fail on overflow, `Math.addExact` expresses the error via an exception.

A misleading pattern:

```java
static boolean appearsObvious(int n) {
    return n + 1 > n;
}
```

The path returning `false` **is feasible** when `n == Integer.MAX_VALUE`. Condition analysis that forgets `int` overflow rules can mistakenly eliminate a valid execution path.

## 5. Nullness Domain: `Null`, `NonNull`, `MaybeNull`

For Java reference types, the nullness abstract domain is commonly presented with four states:

| State | Meaning | Typical example |
| --- | --- | --- |
| **`⊥`** | No execution state reaches this point | Branch proven infeasible |
| **`Null`** | Reference is definitely `null` | `String s = null;` |
| **`NonNull`** | Reference is definitely not `null` | `String s = "ok";` or `s = new String("ok");` on successful assignment path |
| **`MaybeNull` = `⊤`** | May be `null` or non-`null` | Parameter `String s` without an additional contract |

Order graph of the nullness domain:

```mermaid
flowchart BT
    B["⊥: no state"] --> N["Null"]
    B --> P["NonNull"]
    N --> T["MaybeNull (⊤)"]
    P --> T
```

`Null` and `NonNull` **are incomparable** in precision order: both are more specific than `MaybeNull`, yet neither state contains the other. Therefore:

```text
Null    ⊔ NonNull = MaybeNull
Null    ⊓ NonNull = ⊥
NonNull ⊔ NonNull = NonNull
⊥       ⊔ Null    = Null
```

Do not interpret `MaybeNull` as "a NullPointerException will definitely happen". It only says **the analysis has not ruled out the possibility of `null`**; actual feasibility still depends on paths, calls, invariants, and type information.

### 5.1. Assignments Change Nullness

```java
String a = null;        // a: Null
String b = "hello";     // b: NonNull
String c = input;       // c: MaybeNull if input has no contract
c = new String("ok");  // c: NonNull if object creation succeeds
```

These results apply **after the statement completes normally**. An object creation operation can throw an error or exception; abnormal paths must be examined separately if modeled by the tool. Reassigning `c` changes the nullness state of **variable `c`**, without automatically changing the earlier variable `input`.

### 5.2. Branching Is the Strongest Source of Null Information

```java
static int lengthOrZero(String input) {
    if (input == null) {
        return 0;
    }
    return input.length();
}
```

At method entry, without annotations/contracts, `input: MaybeNull`. On the true branch of `input == null`, the state is narrowed to `Null` and returns; on the false branch, the state becomes `NonNull`. Thus, at `input.length()`, the tool can prove the access **safe with respect to `input`'s nullability**.

```mermaid
flowchart TD
    E["Entry: input = MaybeNull"] --> Q{"input == null?"}
    Q -- "True" --> N["input = Null"]
    Q -- "False" --> P["input = NonNull"]
    N --> R["return 0"]
    P --> M["input.length()"]
    M --> X["return result"]
```

Similarly, the following patterns can narrow nullness if the analyzer understands their semantics:

```java
if (input != null && !input.isBlank()) {
    System.out.println(input.length());
}

String checked = java.util.Objects.requireNonNull(input);
System.out.println(checked.length());
```

`&&` short-circuits: `input.isBlank()` is not called when `input == null`. `Objects.requireNonNull(input)` **throws `NullPointerException`** on the `input == null` path; on the normal return path, the result is `NonNull`. This does not mean the operation turns a `null` value into a valid string.

### 5.3. Why Is `String` Being a Valid Type Not Enough to Infer `NonNull`?

```java
String text = null; // Valid at compile time
// text.length();    // If executed, throws NullPointerException
```

Java reference types do not themselves guarantee non-nullness. Annotations such as `@Nullable` and `@NonNull` can provide additional contracts, but their meaning and enforcement depend on the annotation suite and tool. Unless explicit rules or contracts exist, external reference parameters usually need to be treated as potentially `null`.

## 6. Combining Intervals and Nullness in the Same State

Program analysis needs to track **multiple variables at the same time**. An abstract state can be a mapping:

```text
σ# = {
    count -> [0, 10],
    amount -> [5, 5],
    name -> NonNull,
    optionalName -> MaybeNull
}
```

The notation `σ#` reads as an *abstract environment*. Appropriate primitive variables use the interval domain; reference variables use the nullness domain. A **Cartesian product of abstract domains (product domain)** can hold both kinds of information at a program point. If components are updated/merged independently, this analysis usually **does not preserve relationships between two variables**.

Example:

```java
static void handle(String name, int count) {
    if (name == null) {
        return;
    }
    if (count < 0 || count > 10) {
        return;
    }
    System.out.println(name.length());
    System.out.println(count);
}
```

At the print statements, along every normal path reaching that location:

- `name = NonNull`, because the `name == null` branch already returned.
- `count ∈ [0, 10]`, because all negative values and values greater than `10` already returned.

This is a **conclusion about paths reaching that code**, not a claim that all inputs are accepted. If `name == null` or `count` is out of range, the program returns early. The state set after the two conditions has been filtered accordingly.

## 7. Data-Flow Analysis on a CFG Using Abstract States

To apply these domains to a method, the analyzer typically builds a CFG of basic blocks and control edges. At each node, it maintains:

- **`IN[n]`:** abstract state able to enter node `n`.
- **`OUT[n]`:** state after applying the effect of node `n`.
- **Transfer function `F_n`:** transforms `IN[n]` into `OUT[n]`; for branches, separate filter functions may exist on the true/false edges.

For *forward data-flow analysis*, the conceptual equations are:

```text
IN[n]  = JOIN( states from all incoming edges to n )
OUT[n] = F_n(IN[n])
```

At the `Entry` node, set the initial state per input contracts. For nodes with no reachable path, the state is `⊥` (no execution). When a node has multiple predecessors, `JOIN` merges information from all remaining feasible paths. In CFGs containing loops, results depend on each other and usually require iterative computation to reach a **fixpoint**.

### 7.1. Example: Two Branches Merge and Lose Precision

```java
static int choose(boolean enabled) {
    int value;
    if (enabled) {
        value = 2;
    } else {
        value = 8;
    }
    return value;
}
```

Path-by-path analysis:

| Location | Path `enabled == true` | Path `enabled == false` |
| --- | --- | --- |
| After assignment | `value = [2, 2]` | `value = [8, 8]` |
| Immediately at branch merge | `value = [2, 2] ⊔ [8, 8] = [2, 8]` | Same merged state `[2, 8]` |

The actual return value can only be `2` or `8`, yet the **interval domain** represents it as `[2, 8]`; values from `3` to `7` are *spurious possibilities due to approximation*. If after the merge there is `if (value == 5)`, a single-interval analyzer may fail to prove this branch infeasible.

That is a **source of false positives**, not a bug in Java. To preserve `{2, 8}` more accurately, the tool needs a domain representing discrete sets, multiple intervals, or path-separated states.

### 7.2. Example: Nullness at a Branch Merge Point

```java
static int count(String input, boolean reset) {
    String current = input;
    if (reset) {
        current = "new";
    }
    return current.length();
}
```

Without a contract on `input`, `input = MaybeNull`. On the `reset == true` branch, `current = NonNull`; the other branch keeps `current = MaybeNull`. At the merge point: `NonNull ⊔ MaybeNull = MaybeNull`. A **possible null dereference** warning at `current.length()` has a feasible path: `reset == false` and `input == null`.

If preceding code proves `input != null`, for example via `Objects.requireNonNull(input)`, then both branches will have `current = NonNull` and the tool can eliminate the corresponding warning on the **normal continuation path**.

### 7.3. Pseudocode of a Data-Flow Solver

```text
set state[Entry] according to preconditions
set state[other nodes] = ⊥
worklist = [Entry]

while worklist is not empty:
    n = pop a node from worklist
    for each edge n -> m:
        candidate = transfer_and_refine(n, edge, state[n])
        updated = join(state[m], candidate)
        if updated changed state[m]:
            state[m] = updated
            add m to worklist
```

This is **illustrative pseudocode**: real tools may use traversal orders, widening at loop headers, post-exception states, callee summaries, and many other optimizations. `JOIN` must preserve possibilities consistent with the model; a path cannot be dropped merely because it did not appear in the first few passes.

## 8. Loops, Fixpoints, Widening, and Narrowing

Consider a loop:

```java
static int iterations() {
    int i = 0;
    while (i < 100) {
        i++;
    }
    return i;
}
```

When tracking bounds of `i` at the loop header, reasoning passes may gradually expand the result:

```text
First time:         i ∈ [0, 0]
After adding edge:  i ∈ [0, 1]
After adding edge:  i ∈ [0, 2]
...
```

For this program one could step up to bound `100`, but general loops may need a huge number of iterations or have unknown bounds. When an interval domain includes infinite bounds or long ascending chains, **widening (`▽`)** is commonly used to move quickly to a stable approximation.

For example, a simple interval widening rule over mathematical integers may widen an increasing upper bound to `+∞`:

```text
[0, 0] ▽ [0, 1] = [0, +∞]
```

This is an **illustrative widening rule**, not a mandatory result of every analyzer. In a Java program with fixed-width integers, `+∞` represents "no useful upper bound yet", not a value Java can hold. When handling `i++`, the analyzer must still ensure the approximation covers possible overflow effects in other programs.

After widening, a tool may use **narrowing (`△`)** and loop condition `i < 100` to recover part of the precision. On the path **entering the body** of the example loop, `i < 100` is known; on the path **exiting the loop**, `i >= 100` is known. If the analysis handles the initial assignment, condition, and increment strongly enough, it can prove `i` finally equals `100`.

In general analysis, one must still distinguish:

- **Widening:** relaxes the approximation to force convergence, possibly losing useful bounds.
- **Narrowing:** attempts to tighten the approximation after a stable state is reached; not guaranteed to recover all lost information.
- **Fixpoint:** a state that no longer changes under the algorithm's update operations; does not imply the result is the tightest possible concrete value set.

### 8.1. Why Is Array Bounds Checking Not Just an Independent Interval?

```java
static int read(int[] values, int index) {
    if (values == null) {
        return -1;
    }
    if (index < 0 || index >= values.length) {
        return -1;
    }
    return values[index];
}
```

The code has complete `null` and index checks on the normal path to `values[index]`. However, an interval domain tracking only `index ∈ [0, Integer.MAX_VALUE]` **does not automatically express** the relation `index < values.length`. To prove array access valid, the tool needs to retain the correlated constraint between index and array length, or have a specialized rule recognizing this check pattern. If merging states loses that relationship, it may emit a false positive despite full guards.

For a non-`null` `int[]`, Java guarantees `values.length >= 0` and `values.length <= Integer.MAX_VALUE`. When `index < 0` or `index >= values.length`, the `return` branch blocks the access. Thus, on the path reaching `values[index]` we know **`0 <= index < values.length`**; this is stronger than knowing only the interval of `index` alone.

## 9. Relational Limitations: When Separate Domains Lose Connections

A **simple product domain** keeps each variable's state but does not necessarily retain **correlations between variables**. For example:

```java
static int linked(boolean flag) {
    String text;
    int mode;
    if (flag) {
        text = "ready";
        mode = 1;
    } else {
        text = null;
        mode = 0;
    }
    if (mode == 1) {
        return text.length();
    }
    return 0;
}
```

On every execution reaching `text.length()`, `mode == 1` only happens when `flag == true`, where `text = "ready"`. Hence reading `text.length()` cannot cause an NPE. Yet after **merging the two paths too early**, an independent product domain may hold:

```text
text = MaybeNull
mode = [0, 1]
```

When filtering by `mode == 1`, the interval domain narrows `mode` to `[1, 1]`, but **`text` remains `MaybeNull`**. The analyzer can construct a spurious state combining `mode == 1` and `text == null`; in reality, that combination does not exist in the example. An NPE warning here is a **false positive due to lost correlation**.

| Real path | `text` | `mode` | Reaches `text.length()`? |
| --- | --- | --- | --- |
| `flag == true` | `NonNull` | `[1, 1]` | Yes, and null-safe |
| `flag == false` | `Null` | `[0, 0]` | No, because `mode != 1` |
| Independent merge | `MaybeNull` | `[0, 1]` | Insufficient info to prove safety |

Techniques that can mitigate this include **path-sensitive analysis**, keeping multiple states at join points, relational domains between variables, *trace partitioning*, or dedicated rules inferring inter-variable relationships. They usually consume more memory or time than a simple interval/nullness domain.

### 9.1. Nullness Analysis Does Not Replace Alias Analysis

```java
class Holder {
    String value;
}

static int fetch(Holder first, Holder second) {
    if (first == null || second == null) {
        return 0;
    }
    first.value = "ready";
    second.value = null;
    return first.value.length();
}
```

If `first` and `second` point to the same `Holder`, the write `second.value = null` makes `first.value` become `null` too, so the last line can throw `NullPointerException`. If they point to different objects, the last line is null-safe.

An analysis that tracks `first.value` as `NonNull` after the first assignment **without considering aliasing** will miss the buggy case. To handle fields/heap properly, a model is needed to determine which references **may point to the same object**, along with side effects of calls.

### 9.2. Method Calls and Stability of Nullness

```java
class Session {
    String token;

    void invalidate() {
        token = null;
    }

    int unsafeLength() {
        if (token == null) {
            return 0;
        }
        invalidate();
        return token.length(); // May throw NullPointerException
    }
}
```

The state `token = NonNull` after the check **is no longer valid** after `invalidate()` because the method modified the field. An interprocedural analyzer can use side-effect summaries (*method summaries*) to update state. If a tool does not know the callee body or ignores possible heap mutations, results can be unsound. For variables/state shared across threads, concurrency models and synchronization guarantees must also be considered.

## 10. A Complete Example Combining Two Domains

Consider a method computing an adjusted value with input checks:

```java
static int adjust(String description, int delta) {
    if (description == null) {
        return -1;
    }
    if (delta < 0 || delta > 20) {
        return -2;
    }
    if (delta == 0) {
        return description.length();
    }
    return delta;
}
```

Suppose any `int delta` and `null` can be passed to the method. Initially:

```text
description = MaybeNull
delta       = ⊤int
```

Perform the analysis **on normal-completion paths**:

| Program point | `description` | `delta` | Notes |
| --- | --- | --- | --- |
| Entry | `MaybeNull` | `⊤int` | No additional input constraints |
| `description == null` branch | `Null` | `⊤int` | `return -1`, this path ends |
| After `if (description == null)` | `NonNull` | `⊤int` | No `description == null` path continues |
| **False** branch of `delta < 0 || delta > 20` | `NonNull` | `[0, 20]` | All out-of-range values returned `-2` |
| `delta == 0` branch | `NonNull` | `[0, 0]` | `description.length()` is null-safe |
| `delta != 0` branch | `NonNull` | `[1, 20]` | Returns `delta`, no dereference |

If an analyzer supports per-branch narrowing, it can conclude `description.length()` does not dereference `null`. Interval information also shows `delta` on the final path is only from `1` to `20`.

**Note:** do not jump to saying "the return value of `adjust` is always in `[-2, 20]`". When `delta == 0`, the return value is `description.length()`, which can be greater than `20`. An important exercise in abstract analysis is distinguishing the **interval of an input** from the **interval of a return expression** after considering every path.

If return paths are merged using an interval domain without bounding `String` length, a very wide abstract result may remain even though the `-1`, `-2`, and `delta` branches are quite tight. Result quality depends on how accurately the library method `String.length()` is modeled.

### 10.1. Why Not Use a Single Shared State for the Entire Method?

If `description = MaybeNull` at method entry is merged with `description = NonNull` after the check and treated as equivalent at every line, the tool ignores **control order**. Proper data-flow analysis must attach abstract information to **each CFG location and edge**, or apply an equivalent technique preserving path-context sensitivity.

Only then is `NonNull` at `description.length()` meaningful; a variable can be `MaybeNull` at entry yet guaranteed `NonNull` at a specific use site.

## 11. Differences Between Java Source and Bytecode Analysis

On source code, an analyzer can start from the Java AST and resolve types, calls, and annotations; then build a CFG and run interval/nullness analysis. On JVM bytecode, it may have to recover the same semantics from variable load/store instructions, condition checks, and calls:

| Java concept | Common bytecode indicator | Information to recover |
| --- | --- | --- |
| `if (value == null)` | `ifnull` or equivalent jump | `Null` state on true edge, `NonNull` on false edge |
| `if (value != null)` | `ifnonnull` or equivalent jump | Nullness constraints on edges |
| `if (x < 10)` | Value load instructions and `if_icmp...` / `if...` | Which interval can follow each branch |
| `i++` | `iinc` or equivalent add/store instructions | Interval transfer function with JVM integer semantics |
| `array[index]` | `iaload`, `aaload`, or matching element read instruction | `array != null`, valid index; `aaload` can yield `null` |
| `object.method()` | `invokevirtual`, `invokeinterface`, or corresponding instruction | Receiver may be `null`; polymorphic call resolution |

Source example:

```java
static int length(String value) {
    if (value == null) {
        return 0;
    }
    return value.length();
}
```

When inspecting bytecode with `javap -c`, you may see a `null` check instruction, jump instructions, and a call to `String.length()`. The compiler is allowed to use a different equivalent jump orientation, so **one should not assume a single fixed opcode sequence**. What matters is accurately reconstructing the edge along which `value` is confirmed non-`null`.

Tools like **SpotBugs** analyze bytecode; source-based analyzers, such as **SonarJava** rule sets, can exploit additional source structure and semantics. Rule sets, library models, and precision vary across tools, so one must not infer that every tool uses the exact interval/nullness domains illustrated here.

## 12. Nullness, Value Intervals, and Security Risk Analysis

These two domains provide useful information, yet **are not sufficient to replace untrusted data-flow analysis (taint analysis)**. A string can be definitely `NonNull` and have a valid length while its contents still carry dangerous data if concatenated directly into an SQL query.

```java
import java.sql.SQLException;
import java.sql.Statement;

static void lookup(Statement statement, String userInput)
        throws SQLException {
    if (statement == null || userInput == null) {
        return;
    }
    if (userInput.length() > 100) {
        return;
    }
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + userInput + "'");
}
```

On the path to `executeQuery`, nullness tells us `statement = NonNull`, `userInput = NonNull`; length analysis may know `userInput.length() ∈ [0, 100]`. These constraints **do not prove** the string has been sanitized against SQL injection. If `userInput` is untrusted, direct concatenation into the SQL string remains dangerous.

An appropriate way to pass **values** into a JDBC query is using placeholders and `PreparedStatement`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static void lookupSafely(Connection connection, String userInput)
        throws SQLException {
    String sql = "SELECT id FROM users WHERE name = ?";
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, userInput);
        try (var rows = statement.executeQuery()) {
            while (rows.next()) {
                System.out.println(rows.getLong("id"));
            }
        }
    }
}
```

In security analysis, domains can be combined as a **product domain**: nullness tells whether a dereference may be safe, intervals help filter length/index conditions, and the taint domain tracks data from **source** to **sink** and how parameterization/sanitization affects it. A warning path must also be **feasible on the CFG**; `null` or length checks do not by themselves prove data is untainted.

## 13. Reading Warnings and Identifying False Positives

Suppose an analyzer reports `possible null dereference` at `s.length()` or `possible array index out of bounds` at `a[i]`. To evaluate it, proceed in order:

| Step | Question | What may need checking |
| --- | --- | --- |
| 1. Identify node | Which read/write/call does the warning belong to? | Code location, rule ID, tool message |
| 2. Type and domain | Is the variable an integer, reference, or another type? | `int`/`long`, declared type, nullability, initial value |
| 3. Control path | Which branches can reach the failure point? | `if`, `switch`, `return`, loops, `throw`, `catch` |
| 4. State at use site | Does the tool know `x ∈ [a,b]` or `ref = NonNull`? | Guard conditions, reassignments, `join` results |
| 5. Lost relationships | Is a relation needed between `i` and `a.length`, or between `flag` and `ref`? | Correlation-losing join, path sensitivity |
| 6. Heap and calls | Are there aliases, field writes, libraries, or polymorphism changing state? | Points-to, side effects, method contracts |
| 7. Language model | Are there overflow, unboxing, division by `0`, or exceptions? | Exact Java/JVM semantics |
| 8. Conclusion | Is there a concrete input reproducing the bug, or proof the path is excluded? | Feasible path, sample value, UNSAT constraints, model limits |

### 13.1. A Warning Can Be True Even When the Approximation Is Very Broad

```java
static int firstCharCode(String input) {
    return input.charAt(0);
}
```

If `input` can be `null`, calling `charAt` can throw `NullPointerException`. Even when `input = NonNull`, an empty string still makes `charAt(0)` throw `StringIndexOutOfBoundsException`. **Two different kinds of information** are needed: nullness for the receiver and the relationship between index `0` and `input.length()`.

### 13.2. A Warning Can Be False Due to State Merging

In the `linked(flag)` example from Section 9, after join, `text = MaybeNull`, yet the `mode == 1` path actually only happens when `text` is non-`null`. If an analyzer uses only independent domains without keeping the link between `mode` and `text`, the warning may be a false positive. To verify, write out the **concrete paths** and check whether any executable combination `mode == 1 && text == null` exists.

### 13.3. No Warnings Does Not Mean Proof of Safety

An analysis may skip libraries lacking summaries, bound loop iterations, ignore reflection, or apply heuristics to reduce runtime. Do not equate **"no bugs reported"** with **"all buggy inputs excluded"**. When using results in IDEs, builds, and CI, check details such as analyzer version, enabled rules, target JDK, classpath, annotations, and scope of scanned code.

## 14. Practice Exercises

Try reasoning on paper before opening the solutions. For interval exercises, assume **no overflow** unless the problem states otherwise.

### Exercise 1 — Joining Two Intervals

One branch assigns `x ∈ [1, 3]`, the other assigns `x ∈ [8, 10]`. After merging branches, what abstract interval does `x` have? If the program then checks `x == 5`, does a single-interval domain immediately eliminate this branch?

### Exercise 2 — Narrowing by Condition

Before `if`, we know `x ∈ [−2, 7]` and `x` has type `int`. Compute the state of `x` on the true and false branches of:

```java
if (x >= 0) {
    // true branch
} else {
    // false branch
}
```

### Exercise 3 — Joining Nullness

```java
static int example(String input, boolean replace) {
    String s = input;
    if (replace) {
        s = "ok";
    }
    return s.length();
}
```

If `input` is `MaybeNull`, what state does `s` have after `if`? Is there an input causing an NPE?

### Exercise 4 — Do Not Forget Overflow

```java
int n = Integer.MAX_VALUE;
int next = n + 1;
```

What is the exact interval of `next`? Why should `[2147483648, 2147483648]` not be used as the interval of `int next`?

### Exercise 5 — Product Domain and Correlation

```java
static int correlated(boolean ok) {
    String message = null;
    int status = 0;
    if (ok) {
        message = "ready";
        status = 1;
    }
    if (status == 1) {
        return message.length();
    }
    return 0;
}
```

Is there any real path where `message.length()` receives `message == null`? Why might an analyzer keeping only `message = MaybeNull`, `status = [0,1]` emit a false alarm?

### Exercise 6 — Array Index Analysis

```java
static int checkedRead(int[] data, int i) {
    if (data == null) return -1;
    if (i < 0 || i >= data.length) return -1;
    return data[i];
}
```

On the path to `data[i]`, which conditions are needed to prove safety? Is `i`'s interval alone enough to express all of them?

### Exercise 7 — Value Set Without Zero

Suppose `denominator` can only be `−2`, `−1`, `1`, or `3`. What is the smallest single interval covering all four numbers? If this interval is used to detect division-by-`0` risk, could the result be a false positive?

### Exercise 8 — Aliasing and Field Nullness

```java
class Data {
    String text;
}

static int getLength(Data a, Data b) {
    if (a == null || b == null) return 0;
    a.text = "x";
    b.text = null;
    return a.text.length();
}
```

What happens if `a == b`? Why would a nullness analysis tracking only variable names without considering aliasing miss the bug?

<details>
<summary>Answers and explanations</summary>

1. Join is `[1, 10]`. The two actual branches only have values in `[1,3]` or `[8,10]`, yet the single interval `[1,10]` contains `5`; thus the interval domain alone after join does not rule out `x == 5`.
2. True branch: `x ∈ [0, 7]`. False branch: `x ∈ [−2, −1]`. Together these two parts form the entire known input value set.
3. After `if`, `s = MaybeNull` because one path assigns a non-null string while the other keeps `input` which can be null. Input `replace == false` and `input == null` causes an NPE at `s.length()`.
4. `next ∈ [Integer.MIN_VALUE, Integer.MIN_VALUE]`, i.e., `[-2147483648, -2147483648]`. Java `int` addition overflows; the value `2147483648` cannot be represented as an `int`.
5. There is no such path: `status == 1` only holds when `ok == true`, at which point `message = "ready"`. After an independent join, the two domains can mistakenly combine `status == 1` with `message == null` and produce a false positive.
6. On the access path we have `data != null` and `0 <= i < data.length`. An interval for `i` alone cannot retain the inequality depending on `data.length`; a relation between index and array length or a specialized rule is needed.
7. The smallest single interval is `[−2, 3]`, which includes `0` even though the real set does not contain `0`. If an analyzer considers only that interval, it may report a false division-by-`0` risk; retaining path info, interval sets, or *non-zero* facts is better.
8. If `a` and `b` point to the same object, `b.text = null` turns `a.text` into `null`, so the last line throws an NPE. A *points-to/alias* model is needed to recognize that two references may point to the same object.

</details>

## 15. Takeaways When Studying Abstract Interpretation

The **interval domain** maintains an interval enclosing possible numeric values; the **nullness domain** distinguishes `Null`, `NonNull`, `MaybeNull`, and the unreachable state `⊥`. **Transfer functions** update state across assignments, computations, and calls; **`if` branches** can narrow state; **join** merges states where multiple paths reconverge. For loops, tools find a **fixpoint**, potentially using **widening** to converge and **narrowing** to regain some precision.

These two domains are useful because they condense many states, yet they do not automatically preserve all inter-variable relationships, replace alias analysis, bypass Java overflow semantics, or prove safety against injection. When reading warnings from an IDE, build, or CI, locate the **abstract state at the exact use site**, path conditions, side effects, and information lost due to `join`. That is the disciplined way to explain both real bugs and false positives in Java static analysis.
