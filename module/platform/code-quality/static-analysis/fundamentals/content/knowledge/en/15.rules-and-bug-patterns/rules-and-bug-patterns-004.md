# Null Dereference, Faulty Conditions, and Invalid Value Usage

## Learning Objectives

Static analysis of Java code often detects **bug patterns** (*bug patterns*) that the compiler does not necessarily reject: accessing a reference that may be `null`, writing a boolean condition that fails to reflect the intended check, or passing an out-of-domain value to an operation or API. All three groups share a common trait: **syntactically valid code can still fail along a specific execution path**.

Within the **Rules and Bug Patterns** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module, this lesson moves from Java semantics to how rules based on ASTs, bytecode, CFGs, data flow, and abstract interpretation detect these risks. Learners also practice reading warnings, identifying *false positives*, and integrating checks into the IDE, build, and CI.

After this lesson, you can:

1. Identify **direct and indirect null dereferences** (method calls, field accesses, array length, auto-unboxing).
2. Accurately analyze short-circuit evaluation of `&&` and `||` to find inverted or unsatisfiable null-check conditions.
3. Identify **invalid values** for array indices, division denominators, data-domain bounds, `Optional` state, and API contracts.
4. Track `NULL`, `NON_NULL`, and `MAYBE_NULL` states and path constraints across the CFG.
5. Distinguish warnings with a **real bug path** from warnings caused by joins, aliasing, interprocedural calls, or imprecise models.
6. Design guards, boundary tests, triage workflows, and appropriate fix/suppression policies for Java projects.

## 1. What Components Make Up a Bug Pattern?

A static analysis rule may inspect:

| Component | Analyzer question | Examples |
| --- | --- | --- |
| **State source** | Where does this value come from? | Parameter, `Map.get`, library call, computation |
| **Path condition** | Which branches were taken before use? | `x == null`, `index >= 0` |
| **Sensitive usage site** (*sink*) | Which operation requires a specific property? | `name.length()` requires `name != null` |
| **Contract** | Which input/output conditions must hold? | `0 <= index < array.length` |
| **Check result** | Is there a feasible path violating the contract? | `index = -1` leads to an invalid access |

Not every rule performs deep reasoning. Some rules match **AST structures** (such as duplicated conditions); some track **data flow** and compute nullness across multiple basic blocks; some use **symbolic execution** or interprocedural models. Hence two tools may produce different results on the same method without either tool necessarily being "broken."

### Three Error Categories in This Lesson

| Category | Manifestation | Possible runtime failure |
| --- | --- | --- |
| **Null dereference** | Method call / field read / unbox when reference is `null` | `NullPointerException` |
| **Faulty condition** | Wrong `&&`/`||`, contradictory condition, missing guard branch, wrong boundary comparison | Selecting the wrong execution path, potentially causing exceptions or business errors |
| **Invalid value** | Out-of-bounds array index, zero denominator, negative input, empty `Optional`, integer overflow | Exception or wrong result / invariant violation |

**Faulty conditions do not always throw exceptions.** A program may run normally yet return wrong results, bypass validation, or accept invalid state. An analyzer evaluates only according to **the property checked by the rule**.

## 2. Null Dereference: Not Just Writing a Dot

In Java, a **reference** can hold the value `null`. When an operation requires an actual object but receives `null`, the JVM typically throws `NullPointerException`.

```java
static int brokenLength(String value) {
    return value.length(); // NPE if value == null.
}
```

A `null` input serves as a counterexample:

```java
brokenLength(null); // NullPointerException
```

However, null dereferences also take less obvious forms:

```java
static int directAndIndirect(
        String text, Integer count, int[] values) {
    int a = text.length();     // Dereferences text.
    int b = count + 1;        // Auto-unboxing count -> int.
    int c = values.length;    // Reading length requires non-null array.
    return a + b + c;
}
```

| Expression | Requirement | When the relevant reference is `null` |
| --- | --- | --- |
| `text.length()` | `text != null` | `NullPointerException` |
| `text.charAt(0)` | `text != null` and valid index | NPE or `StringIndexOutOfBoundsException` depending on the case |
| `count + 1` with `Integer` | `count != null` before auto-unboxing | NPE |
| `values.length` | `values != null` | NPE |
| `values[i]` | Non-null array and valid index | NPE or `ArrayIndexOutOfBoundsException` |
| `optional.get()` | `optional != null` and Optional has a value | NPE if variable is null; `NoSuchElementException` if Optional is empty |

A good rule must recognize **dangerous operations** and **the conditions leading to them**, not merely search for `.length()` in source text.

### 2.1. Common Null Sources in Java Applications

```java
import java.util.Map;

static int quota(Map<String, Integer> quotas, String userId) {
    Integer limit = quotas.get(userId);
    return limit.intValue(); // Possible NPE if no mapping exists.
}
```

`Map.get` returns `null` when no mapping exists; some `Map` implementations also allow mappings to `null` itself. Thus a successful `get` call cannot be treated as proof that the result is non-null.

Other sources include parameters without a non-null contract, library methods that may return null, fields unassigned after initialization, array references with null elements, or branches assigning null as a sentinel.

**Note:** Java requires local variables to be *definitely assigned* before being read. Therefore "reading an uninitialized primitive local variable" is normally a **compile-time error**, not a runtime bug pattern like null dereference. Unassigned reference fields, by contrast, default to `null`.

## 3. Mixing Up `&&` and `||` in Null-Check Conditions

Java's `&&` and `||` operators use **short-circuit evaluation**:

- `A && B` evaluates `B` only if `A` is `true`.
- `A || B` evaluates `B` only if `A` is `false`.
- Evaluation order is **left to right**; this matters when the right-hand side performs a dereference or has side effects.

First buggy example:

```java
static boolean brokenHasText(String text) {
    return text != null || !text.isBlank();
}
```

Suppose the intent is "the string is non-null **and** not solely whitespace." Let us trace:

| Input | `text != null` | Is `text.isBlank()` evaluated? | Actual result |
| --- | --- | --- | --- |
| `null` | `false` | **Yes** (because `||` needs the right side) | **NPE** |
| `""` | `true` | No | `true`, though should be `false` |
| `"  "` | `true` | No | `true`, though should be `false` |
| `"abc"` | `true` | No | `true` |

Fix:

```java
static boolean hasText(String text) {
    return text != null && !text.isBlank();
}
```

When `text == null`, the left side of `&&` is false, so the right side **is not executed**. Only for non-null strings is `isBlank()` called. `String.isBlank()` is available in Java 11 and later.

### 3.1. An Expression Broken in the Opposite Direction

```java
static boolean brokenIsMissing(String text) {
    return text == null && text.isBlank();
}
```

If `text == null`, the left side is true, so Java runs `text.isBlank()` and throws NPE. If `text != null`, the left side is false, so it always returns false. This condition **fails to implement the intent** "null or blank."

Correct check:

```java
static boolean isMissing(String text) {
    return text == null || text.isBlank();
}
```

Here, when `text == null`, `||` short-circuits and avoids dereferencing.

### 3.2. Do Not Mechanically Replace `&&`/`||` with `&`/`|`

Java allows the boolean operators `&` and `|`, but **they evaluate both operands**:

```java
// Risk of NPE when text == null:
boolean valid = text != null & !text.isBlank();

// Short-circuits and avoids calling isBlank if null:
boolean safe = text != null && !text.isBlank();
```

Similar-looking forms can carry very different semantics. If method calls or state mutations appear inside a condition, one must examine both **side effects** and **evaluation order**, not just the truth table.

## 4. Using the CFG to Prove a Null Dereference Path

Consider `brokenIsMissing` above:

```mermaid
flowchart TD
    E([Entry: text]) --> C{"text == null?"}
    C -- "true: text=NULL" --> D["Call text.isBlank()"]
    C -- "false: text!=NULL" --> R["return false"]
    D --> X["NullPointerException"]
    R --> N([Normal exit])
    X --> EX([Exceptional exit])
```

The path to the error has the condition:

```text
PC = (text == null)
Sink = text.isBlank()
Sink requirement = (text != null)

PC ∧ safety requirement = false
```

Conversely, the **error-triggering condition** is `text == null`, which has a concrete satisfying input. The rule can issue an evidenced warning without executing every possible string to know that the branch is hazardous.

### 4.1. Data-Flow Nullness Analysis

A simple nullness abstract domain:

```text
⊥          : infeasible path
NULL       : definitely null
NON_NULL   : definitely non-null
MAYBE_NULL : may be null or non-null
```

Sample transitions and joins:

```text
text = null            => NULL
text = "ready"         => NON_NULL
text = unknownCall()   => MAYBE_NULL (without a sufficiently strong contract)

NULL ⊔ NON_NULL       => MAYBE_NULL
NON_NULL ⊔ NON_NULL   => NON_NULL
⊥ ⊔ NULL              => NULL
```

After a guard such as:

```java
if (text == null) {
    return 0;
}
return text.length();
```

the path reaching `length()` has condition `text != null`, because the null case has terminated. A *flow-sensitive* analyzer can **refine** the state to `NON_NULL` along the remaining path.

### 4.2. Check Order and Protection Scope

```java
// Correct: guard before dereference.
if (text != null && text.length() > 2) {
    use(text);
}

// Wrong: dereference already happens before the guard.
if (text.length() > 2 && text != null) {
    use(text);
}
```

In the wrong branch, `text.length()` is called before executing `text != null`. A guard placed **after** a potentially throwing operation cannot protect the operation **before** it.

Furthermore, checking a reference variable and then re-reading from a **field or getter call** does not necessarily check the same value:

```java
// Between the two getter calls, the result may change; depends on class design.
if (store.currentName() != null) {
    return store.currentName().length();
}
```

If the getter has side effects, reads from an external source, or object state changes between the two calls, the first null check does not reliably guard the second call. A clearer pattern in an appropriate context:

```java
String current = store.currentName();
if (current == null) {
    return 0;
}
return current.length();
```

With local `current` unassigned between guard and dereference, the condition is clearer. However, caching the getter result **can change behavior** if the application relied on two distinct calls; refactor only after checking the contract and side effects.

## 5. Faulty Conditions: Contradictions, Tautologies, and Boundary Thresholds

A branch can be wrong because it is **never true**, **always true**, or **fails to reflect the intended value range**.

### 5.1. Unsatisfiable Condition

```java
static boolean invalidRange(int value) {
    return value < 0 && value > 10; // Always false for every int.
}
```

The constraints `value < 0` and `value > 10` contradict each other. Symbolic analysis can check:

```text
X < 0 ∧ X > 10  => UNSAT
```

If the intent was "value **outside** the range `[0,10]`":

```java
static boolean outsideRange(int value) {
    return value < 0 || value > 10;
}
```

### 5.2. Always-True Condition

```java
static boolean almostAlways(int value) {
    return value >= 0 || value < 0; // Always true for every int.
}
```

For Java integer types, every value is either non-negative or negative. A rule can detect a tautology condition; however, whether the warning needs fixing depends on code intent. If the programmer intended to validate a specific domain, writing a tautology can let dangerous data pass through.

### 5.3. Array Boundary Errors

For an array of length `n`, valid indices are:

```text
0 <= index < n
```

Thus the **invalid** condition is:

```text
index < 0 || index >= n
```

Buggy code:

```java
static int brokenElement(int[] values, int index) {
    if (index < 0 && index >= values.length) {
        throw new IllegalArgumentException("index");
    }
    return values[index];
}
```

For a non-null array, `values.length >= 0`. It is impossible for `index < 0` **and** `index >= values.length` simultaneously, so this guard **fails to catch invalid indices**. When `index=-1` or `index=values.length`, the access throws `ArrayIndexOutOfBoundsException`.

Version with a proper guard:

```java
import java.util.Objects;

static int element(int[] values, int index) {
    Objects.requireNonNull(values, "values");
    if (index < 0 || index >= values.length) {
        throw new IndexOutOfBoundsException("index=" + index);
    }
    return values[index];
}
```

Another JDK API is `Objects.checkIndex(index, values.length)`; this API can perform bounds checks when supported by the target Java/JDK version. In every style, one must clearly decide the null-input contract and expected exception.

### 5.4. Syntactically Valid but Semantically Wrong Condition

```java
static boolean shouldDiscount(int quantity, boolean vip) {
    return vip || quantity >= 100;
}
```

This condition means "VIP customer **or** buying at least 100 items." It is not a bug if that is the real policy. If the policy requires **both**, the operator must be `&&`. An analyzer cannot infer business rules on its own without corresponding contracts, tests, or documentation.

**Note:** not every "suspicious-looking condition" is a bug; one must verify evidence of intent and valid values.

## 6. Invalid Values: Context Determines What Is Wrong

An integer value `0` can be completely valid when counting items, yet **invalid when used as a denominator**. An index `-1` may be a sentinel returned by an API meaning "not found," yet must not be passed directly into an array access.

| Operation | Typical validity condition | What can a violation cause? |
| --- | --- | --- |
| `numerator / denominator` with `int` | `denominator != 0` | `ArithmeticException` |
| `array[index]` | Non-null array and `0 <= index < length` | NPE or `ArrayIndexOutOfBoundsException` |
| `list.get(index)` | `0 <= index < list.size()` | `IndexOutOfBoundsException` |
| `new int[size]` | `size >= 0` and sufficient resources | `NegativeArraySizeException` or resource failure |
| `optional.get()` | `optional != null` and `optional.isPresent()` | NPE or `NoSuchElementException` |
| `Integer.parseInt(text)` | String formatted suitably for `int` | `NumberFormatException` |
| `account.withdraw(amount)` | Per contract, may require `amount > 0` and sufficient balance | Business violation, even without throwing an exception |

### 6.1. Invalid Denominator

```java
static int unsafeAverage(int sum, int count) {
    return sum / count; // Fails when count == 0.
}
```

An explicit contract design:

```java
static int average(int sum, int count) {
    if (count <= 0) {
        throw new IllegalArgumentException("count must be positive");
    }
    return sum / count;
}
```

Checking `count <= 0` is stronger than the minimum needed to **avoid division by zero**; it fits if the API defines sample count as positive. If negative `count` were valid in another problem, that guard would change the contract. Choose validation according to business semantics, not blindly from an analyzer hint.

### 6.2. Failure Due to Overflow Rather Than Null

```java
static boolean brokenFits(int start, int length, int capacity) {
    return start >= 0
            && length >= 0
            && start + length <= capacity;
}
```

With `int`, `start + length` can **overflow 32 bits** and wrap negative, making the final comparison return the wrong result. A safer check uses subtraction while also constraining `capacity >= 0` and `0 <= start <= capacity`:

```java
static boolean fits(int start, int length, int capacity) {
    return capacity >= 0
            && start >= 0
            && start <= capacity
            && length >= 0
            && length <= capacity - start;
}
```

Here `capacity - start` is non-negative and cannot overflow when `0 <= start <= capacity <= Integer.MAX_VALUE`. Rules for invalid values and integer overflow must reason **according to Java integer semantics**, not treat `int` as unbounded mathematical integers.

### 6.3. Distinguishing "No Value" from "Value Equal to 0"

```java
import java.util.OptionalInt;

static OptionalInt findQuota(java.util.Map<String, Integer> limits, String key) {
    Integer value = limits.get(key);
    return value == null ? OptionalInt.empty() : OptionalInt.of(value);
}
```

`OptionalInt.empty()` represents **no quota available**, whereas `OptionalInt.of(0)` represents **a quota exists and equals 0**. These are two distinct cases. The example assumes `limits` and `key` satisfy a non-null contract or are checked by the caller; otherwise calling `limits.get` may raise another error.

Do not use sentinels like `-1` or `0` to represent "missing data" if those values also carry valid meaning, unless the API contract explicitly defines it and callers handle it consistently.

## 7. Case Study: Multiple Bug Patterns Appearing in One Method

Consider an API computing remaining quota. `limits` maps user IDs to quantity limits; `used` is the amount consumed.

### 7.1. Buggy Version

```java
import java.util.Map;

public final class QuotaRules {
    private QuotaRules() {}

    static int brokenRemaining(
            Map<String, Integer> limits, String userId, int used) {
        Integer limit = limits.get(userId);

        if (limit == null && limit < 0) {
            return -1;
        }

        if (used < 0 && used > limit) {
            return -1;
        }

        return limit - used;
    }
}
```

The defects separate into distinct issues:

1. If `limits == null`, `limits.get` throws NPE. This may violate a stated precondition or reflect missing validation at the API boundary.
2. If `limits.get(userId) == null`, `limit == null` is true and Java then tries to **auto-unbox `limit`** to evaluate `limit < 0`, causing an NPE. This is a null dereference **without a dot access on `limit`**.
3. For `limit >= 0`, `used < 0 && used > limit` can never be true. It fails to check whether "`used` is outside `[0, limit]`."
4. `return limit - used` can return a negative number if `used > limit`, or overflow `int` without proper bounds; this violates the quota contract even when the program throws no exception.
5. The code fails to distinguish "no quota exists" from "quota equals 0."

### 7.2. Demonstrating via Inputs

| `limits` | `userId` | `used` | What happens in the buggy version |
| --- | --- | ---: | --- |
| `{"gold":10}` | `"gold"` | 5 | Returns 5 |
| `{}` | `"gold"` | 5 | NPE at the comparison `limit < 0` |
| `{"gold":10}` | `"gold"` | -1 | Second guard is wrong; returns 11, accepting negative usage |
| `{"gold":10}` | `"gold"` | 11 | Second guard is wrong; returns -1 |
| `{"gold":0}` | `"gold"` | 0 | Returns 0, valid case depending on contract |
| `null` | `"gold"` | 0 | NPE at `limits.get` |

Maps are written here in notation for readability, not Java literal syntax. `Map.of("gold", 10)` and `Map.of()` can be used to create the corresponding maps (Java 9+).

**Throwing an NPE does not automatically tell the analyzer how to fix it.** If the contract requires `limits` to be non-null, `Objects.requireNonNull(limits)` may be an intentional input rejection. By contrast, `limit` returned by `get` needs a branch handling a missing mapping according to business rules.

### 7.3. Fixed Version with an Explicit Contract

In this example, we choose the contract:

- `limits` and `userId` must not be null.
- `used` must be non-negative.
- Missing mapping or mapping to `null` means no quota configured: return **empty**.
- Present quota must be non-negative; otherwise report invalid configuration data.
- `used > limit` is rejected.

```java
import java.util.Map;
import java.util.Objects;
import java.util.OptionalInt;

public final class QuotaRulesFixed {
    private QuotaRulesFixed() {}

    static OptionalInt remaining(
            Map<String, Integer> limits, String userId, int used) {
        Objects.requireNonNull(limits, "limits");
        Objects.requireNonNull(userId, "userId");

        if (used < 0) {
            throw new IllegalArgumentException("used must be >= 0");
        }

        Integer limit = limits.get(userId);
        if (limit == null) {
            return OptionalInt.empty();
        }

        if (limit < 0) {
            throw new IllegalStateException("negative quota");
        }
        if (used > limit) {
            throw new IllegalArgumentException("used exceeds quota");
        }
        return OptionalInt.of(limit - used);
    }
}
```

Because after the guards we have `0 <= used <= limit <= Integer.MAX_VALUE`, the difference `limit - used` lies in `[0, Integer.MAX_VALUE]`; there is no `int` overflow in that subtraction. The nullable `Integer limit` is auto-unboxed **only after** `null` has been ruled out.

In the `limit == null` branch, the distinction between **absent key** and **key mapped to null** is merged per the contract chosen above. If business logic must distinguish the two, use `containsKey` and an appropriate `Map` model instead of assuming they are identical.

### 7.4. Guard Chain as a CFG

```mermaid
flowchart TD
    E([Entry]) --> N{"limits or userId null?"}
    N -- "true" --> NP["Throw intentional NullPointerException"]
    N -- "false" --> U{"used < 0?"}
    U -- "true" --> IA["Throw IllegalArgumentException"]
    U -- "false" --> G["limit = limits.get(userId)"]
    G --> M{"limit == null?"}
    M -- "true" --> EM["return OptionalInt.empty()"]
    M -- "false" --> L{"limit < 0?"}
    L -- "true" --> IS["Throw IllegalStateException"]
    L -- "false" --> O{"used > limit?"}
    O -- "true" --> IE["Throw IllegalArgumentException"]
    O -- "false" --> R["return OptionalInt.of(limit-used)"]
```

Looking at the CFG, at the final node we know all required conditions: `limits` can be invoked, `limit != null`, `used >= 0`, `limit >= 0`, and `used <= limit`. These guards **accumulate constraints** to protect the subtraction.

## 8. How Does a Static Analysis Rule Recognize Bug Patterns?

### 8.1. Pattern Matching on AST or Bytecode

A simple rule may match conditions such as:

```java
if (value == null && value.length() > 0) {
    // ...
}
```

If `value == null` is true, the right side is evaluated and dereferences null. Some tools recognize this from boolean structure combined with symbol information, without needing an interprocedural heap model.

In bytecode, conditions, auto-unboxing, and dereferences are represented by instructions and branches. An analyzer can build a CFG from bytecode and map warning locations back to source lines when suitable debug metadata exists. **Do not assume every rule reports the exact same Java line**: sometimes the hazard originates from compiler-generated auto-unboxing or library calls.

### 8.2. Data-Flow Analysis

At each basic block:

```text
IN[B]  = join(OUT[predecessor])
OUT[B] = transfer_B(IN[B])
```

For example, `Map.get` may return `MAYBE_NULL`. After `if (limit == null) return ...;`, the remaining path has `NON_NULL`; if the variable is not overwritten or replaced with another value, the rule can suppress the unboxing warning.

At join points, states from multiple branches can merge. In the nullness domain:

```text
NON_NULL ⊔ NULL = MAYBE_NULL
```

If an analyzer sees only `MAYBE_NULL` at a sink, it may report a *possible* dereference, but one must check whether path constraints rule out the null case when the sink actually executes.

### 8.3. Constraint Analysis and Infeasible Conditions

For the condition:

```java
if (index < 0 && index >= values.length) {
    ...
}
```

If `values` is non-null and the array has length `n >= 0`, the formula:

```text
index < 0 ∧ index >= n ∧ n >= 0
```

has no solution. An analyzer with interval, relational, or symbolic execution reasoning can mark the branch **infeasible**.

In practice, solvers must also understand Java data types, overflow, arrays, aliasing, and methods. Model limits or solver budgets may cause the analyzer to return "inconclusive" rather than proving a condition false.

### 8.4. Interprocedural Analysis and Summaries

```java
static String maybeName(boolean enabled) {
    return enabled ? "ok" : null;
}

static int risky(boolean enabled) {
    return maybeName(enabled).length();
}
```

If `enabled=false`, the call returns null and then dereferences it. An analyzer that inspects only the body of `risky` without a contract or summary for `maybeName` may fail to identify the error path reliably. Inlining the analysis or using summaries that preserve the relation `enabled=false ⇒ result=NULL` helps pinpoint the cause.

If the call graph misses targets, libraries lack models, or a rule is intraprocedural only, results will differ. One cannot infer from a tool's name that every rule performs full interprocedural analysis.

## 9. False Positives and False Negatives: Checking Real Paths

### 9.1. False Positive Due to Lost Correlation Between Variables

```java
static int safeFlaggedLength(boolean enabled) {
    String text;
    boolean canRead;
    if (enabled) {
        text = "ok";
        canRead = true;
    } else {
        text = null;
        canRead = false;
    }
    if (canRead) {
        return text.length();
    }
    return 0;
}
```

The two actual states at the merge point are:

```text
(canRead = true,  text = NON_NULL)
(canRead = false, text = NULL)
```

A non-relational analysis might retain only:

```text
canRead ∈ {true, false}
text ∈ {NULL, NON_NULL}
```

It can imagine the combination **`canRead=true` and `text=NULL`**, even though no path of the method produces that combination. If the rule reports an NPE based on this spurious combination, it is a **false positive once the two actual paths are proven safe**.

### 9.2. True Positives Need Not Be Complex Patterns

```java
static int realProblem(java.util.Map<String, String> users, String key) {
    return users.get(key).length();
}
```

As long as `users` is non-null yet **does not contain `key`**, `get` returns null and `length()` throws NPE. A concrete reproducible input exists:

```java
realProblem(java.util.Map.of(), "missing");
```

The existence of a real error path matters more than the tool saying "maybe null." Conversely, **not observing a failure in a few tests** does not prove a reported path is infeasible.

### 9.3. False Negatives Due to Wrong Assumptions or Missing Scope

An analyzer may miss a hazard if it:

- Treats a potentially null-returning call as `NON_NULL` without a sound contract.
- Ignores auto-unboxing or exception paths in its model.
- Fails to analyze actual callees invoked via interfaces or reflection.
- Fails to model heap/alias mutations between guard and sink.
- Exhausts its path budget yet reports a clean result as if safety were proven.

A **sound over-approximating** abstract analysis preserves all feasible paths within its modeled scope; it may over-report. False negatives, on the other hand, can arise from wrong assumptions, missing models, or dropping real paths. One must separate algorithmic causes from an incomplete scan.

## 10. How to Read and Triage a Java Warning

When the IDE or CI reports `Possible null dereference`, `Condition always false`, `Array index may be out of bounds`, or `Division by zero`, investigate in order:

1. **Identify the rule and sink.** Which line contains the sensitive operation? Is it a method call, auto-unboxing, array access, or division?
2. **Identify the contract.** Must the reference be non-null, or what range must the index satisfy? Do `0`, `-1`, or `null` have valid business meaning?
3. **Trace back the value source.** Which parameter, `Map.get`, helper return, field, external API, or calculation produces the value?
4. **Sketch relevant branches on the CFG.** Note guards before/after the sink; check `&&`, `||`, evaluation order, `return` and `throw` paths.
5. **Write down the error-path condition.** For example `limit == null`, `index < 0`, or `denominator == 0`; check whether inputs exist that satisfy all conditions together.
6. **Check Java semantics.** Auto-unboxing, `int` overflow, exceptions, nullness, aliasing, side effects, statement ordering, and races if relevant.
7. **Inspect the analysis model.** Does the rule handle interprocedural calls, library summaries, call graphs, exception paths, and the annotations in use?
8. **Find a reproducing counterexample.** Use boundary inputs or the model provided by the analyzer; verify on the exact commit, JDK, and dependencies.
9. **Classify using evidence.** If feasible, fix the code/contract; if proven false positive, consider clarifying code, adding summaries/annotations, or narrowly scoped suppression.
10. **Record the outcome in the workflow.** Log rule ID, impact, data path, build version, decision, and regression tests where appropriate.

### 10.1. Remediation Selection Table

| Issue | Preferred fix | Avoid |
| --- | --- | --- |
| `Map.get` returns null then dereferenced | Define "not found" behavior, guard, or return an absence-representing type | Calling `.length()` immediately hoping the key always exists |
| Null check uses wrong `&&`/`||` | Write condition matching truth table and short-circuiting | Flipping operators without checking effects on the other branch |
| Out-of-bounds array index | Check `index < 0 || index >= length` or index-checking API | Using `&&` or forgetting length 0 |
| Possibly zero denominator | Proper guard/contract before division | Using exception catching to mask invalid input |
| Size calculation can overflow | Constrain bounds or use `Math.addExact` where appropriate | Comparing after an addition that can overflow |
| Spurious null warning from join | Preserve path relation, clarify guards, improve model | Broad suppression without proof |

**Suppressing is not fixing.** If suppression is used as supported by the tool, record a specific reason, minimal scope, and review schedule. Avoid adding false non-null annotations merely to silence a warning: it can cause the analyzer to miss real bugs at other call sites.

## 11. Boundary Testing with JUnit 5

The examples below illustrate both dangerous conditions and fixes. One can place `QuotaRules`, `QuotaRulesFixed`, and the helper methods in appropriate sources and use JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import java.util.OptionalInt;
import org.junit.jupiter.api.Test;

class BugPatternsTest {
    @Test
    void wrongNullCheckThrows() {
        assertThrows(NullPointerException.class,
                () -> brokenHasText(null));
        assertTrue(brokenHasText("")); // True value reflects the logic bug.
    }

    @Test
    void correctedTextCheckHandlesNullAndBlank() {
        assertFalse(hasText(null));
        assertFalse(hasText(""));
        assertFalse(hasText("  "));
        assertTrue(hasText("abc"));
    }

    @Test
    void unsafeQuotaCaseHasRealNullPath() {
        assertThrows(NullPointerException.class,
                () -> QuotaRules.brokenRemaining(Map.of(), "gold", 5));
    }

    @Test
    void correctedQuotaUsesExplicitContract() {
        assertEquals(OptionalInt.empty(),
                QuotaRulesFixed.remaining(Map.of(), "gold", 5));
        assertEquals(OptionalInt.of(5),
                QuotaRulesFixed.remaining(Map.of("gold", 10), "gold", 5));
        assertThrows(IllegalArgumentException.class,
                () -> QuotaRulesFixed.remaining(
                        Map.of("gold", 10), "gold", -1));
        assertThrows(IllegalArgumentException.class,
                () -> QuotaRulesFixed.remaining(
                        Map.of("gold", 10), "gold", 11));
    }

    // Helpers below mirror the logic explained above.
    private static boolean brokenHasText(String text) {
        return text != null || !text.isBlank();
    }

    private static boolean hasText(String text) {
        return text != null && !text.isBlank();
    }
}
```

Tests demonstrate real NPEs, wrong boolean behavior, and the contract of the fix. They **do not automatically prove** all paths across a large application are safe. When side effects, frameworks, multithreading, or external data exist, appropriate additional testing and analytical evidence are needed.

### 11.1. Integrating Rules into the IDE, Build, and CI

- **IDE:** displays diagnostics inline so developers can inspect nearby values, guards, and call paths. Note that some rules run only on the file being edited or have analysis limits.
- **Build:** combines compile-time checking with source/bytecode analysis depending on the tool. The Java compiler catches type and definitely-assigned errors, but does not guarantee absence of all null dereferences or business-logic errors.
- **CI:** runs a unified rule set on consistent classpaths and artifacts; prioritizes new or high-impact warnings, records whether scans completed, and compares against baselines.
- **Review:** a warning needs at least rule ID, sink location, suspected data path, triggering condition, and verification result; do not judge solely by rule name or severity level.

Tools in the Java ecosystem such as SpotBugs, Error Prone, or nullness checkers may implement **different kinds of rules**. Consult the documentation for the actual tool and rule version; do not assume one uniform rule ID list or analysis mechanism across every product.

## 12. Self-Check Questions

**Question 1.** In `text != null || !text.isBlank()`, which case throws NPE?

**Answer:** `text == null`. The false left side causes `||` to evaluate the right side; dereferencing `text` throws NPE.

**Question 2.** Why does `text == null && text.isBlank()` fail to check "null or blank"?

**Answer:** When null, the left side is true so it dereferences null; when non-null, the left side is false so blankness is never checked. The right condition for that intent is `text == null || text.isBlank()`.

**Question 3.** Can `int total = boxed + 1;` throw NPE when `boxed` is an `Integer`?

**Answer:** Yes. Java must auto-unbox `Integer` to `int` before addition; if `boxed == null`, unboxing throws NPE.

**Question 4.** Why does `index < 0 && index >= array.length` fail to check for invalid array indices?

**Answer:** Array length is non-negative. An `index` cannot simultaneously be negative and greater than or equal to a non-negative number. The invalid condition to check is `index < 0 || index >= array.length`, after ensuring the array is non-null.

**Question 5.** Does `Integer quota = map.get(key)` guarantee `quota != null` when `map` is non-null?

**Answer:** No. When the key is absent, `Map.get` returns null; some `Map` implementations also allow mappings to null.

**Question 6.** In the buggy `brokenRemaining`, which input triggers an NPE from `limit` itself?

**Answer:** A map not containing `userId`. `limit == null` is true, and then `limit < 0` requires auto-unboxing null.

**Question 7.** Why can `start + length <= capacity` yield the wrong result even when `start` and `length` are non-negative?

**Answer:** `int` addition can overflow 32 bits and wrap to a negative number; the subsequent comparison uses the overflowed value.

**Question 8.** Given states `(canRead=true,text=NON_NULL)` and `(canRead=false,text=NULL)`, is there any path calling `text.length()` on null when guarded by `if(canRead)`?

**Answer:** No. A warning from the spurious combination `(true,NULL)` would be a false positive if the code and assumptions remain unchanged. Non-relational analysis can introduce spurious combinations at joins.

**Question 9.** An analyzer reports `Possible division by zero`. Is that enough evidence to confirm a real bug?

**Answer:** Not yet. One must determine whether a feasible path delivers a zero denominator to the division, considering guards, value constraints, the Java model, and reproducibility.

**Question 10.** Should you add a `@NonNull` annotation to a method that can genuinely return null just to silence a warning?

**Answer:** No. A false contract can cause the analyzer to prune a real bug path and create false negatives at callers. Fix the API, add guards, or represent absence truthfully.

## Takeaways

- **Null dereference** includes direct accesses as well as **auto-unboxing**, array accesses, and APIs requiring non-null objects.
- **`&&` and `||` cannot be swapped arbitrarily**: operand order and short-circuit evaluation determine whether a dereferencing right-hand side executes.
- **Valid values depend on the sink and contract**: an index must lie within bounds, a denominator must be non-zero, and a quota must satisfy business rules.
- **Static analyzer warnings are inferences over a model**; one must distinguish feasible bug paths, spurious states, library/call-graph limits, and incomplete analyses.
- When bringing Java rules into the **IDE, build, and CI**, work from **value source → path conditions → usage site → counterexample/fix → regression tests**, rather than merely silencing warnings.
