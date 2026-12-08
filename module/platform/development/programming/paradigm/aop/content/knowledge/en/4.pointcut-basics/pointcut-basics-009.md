# Distinguishing Inclusion Conditions from Exclusion Conditions in AOP Pointcuts

> **Learning Objective:** Understand that **inclusion** conditions define the candidate scope of join points to which an AOP policy is intended to apply, while **exclusion** conditions remove from that scope the points that should not receive it. Know how to express this with set logic, combine AND/OR/NOT, handle overlapping rules, test boundary cases, and distinguish an excluded point from a point not supported by the AOP tool in the first place.

## 1. The Problem: "Where to Apply?" and "Except Where?"

Suppose an application has many order-processing operations. We want to measure the duration of **order-submission** methods, yet avoid measuring **internal test** operations or calls originating from a task flow with a different purpose.

The policy can be stated as follows:

> **Include:** method execution points that submit orders. **Exclude:** order-submission points belonging to test environments or internal operations that do not need measurement.

The two clauses answer different questions:

- **Inclusion condition** determines: *"Which points are candidates for the policy?"*
- **Exclusion condition** determines: *"Among those candidates, which points must be skipped?"*

A pointcut can express both by combining conditions. If the inclusion clause is omitted or weak, the scope can become too broad; if exclusion exceptions are missing, advice can run in unwanted places. Conversely, excluding too much can strip the policy of essential coverage.

A **pointcut** only determines the selected set of points. It does not decide whether advice logs, measures time, or audits; those behaviors belong to another part of Aspect-Oriented Programming (AOP).

## 2. Reviewing the Four Related Components

| Component | Responsibility | Example |
|---|---|---|
| **Join point** | An execution point/event recognizable by the AOP model | One execution of `submitOrder(...)` |
| **Pointcut** | Condition filtering join points | Select `submitOrder` except certain contexts |
| **Advice** | Behavior running at selected points | Record duration and outcome |
| **Aspect** | Modularizes pointcut and advice for a cross-cutting concern | Order-operation measurement aspect |

An actual activity in the program is not necessarily a join point supported by the tool in use. A pointcut **only filters** points within the tool's join point model. Beyond that, actual coverage also depends on weaving scope and execution paths.

In this article, we first assume a **valid candidate join point set** to understand inclusion and exclusion logic. Later sections separate out the limitations encountered when moving from theory to execution.

## 3. The Core Expression: Included AND NOT Excluded

Notation:

- `J`: the set of join points the AOP model can consider within the scope examined.
- `I(j)`: **inclusion** condition at join point `j`.
- `E(j)`: **exclusion** condition at join point `j`.
- `P(j)`: final pointcut result.

Standard formula:

```text
P(j) = I(j) AND NOT E(j)
```

Or in set form:

```text
Include = { j in J | I(j) is true }
Exclude = { j in J | E(j) is true }

Matched = Include \ Exclude
        = Include ∩ (J \ Exclude)
```

How to read it: start with all points in **Include**, then **remove** those simultaneously in **Exclude**. A point is selected only when it is **included** and **not excluded**.

### 3.1. Truth Table

| Include I | Exclude E | I AND NOT E | Decision |
|---|---|---|---|
| False | False | False | Not selected: outside the included domain |
| False | True | False | Not selected: inclusion condition still unsatisfied |
| True | False | **True** | **Selected** |
| True | True | False | Not selected: removed by exclusion exception |

The last row is critical: **a join point matching the inclusion condition is not guaranteed to be selected in the end**. If it also matches the exclusion condition, it is excluded.

The second row is meaningful too: excluding a point outside `Include` **does not change** the `Matched` set. An exclusion condition need not be a subset of `Include` for the expression to make sense, though the part of `Exclude` outside `Include` has no current effect.

### 3.2. Visualizing the Two Filtering Steps

```text
Join point set in model scope J
                    |
                    v
           Inclusion condition I
                    |
                    v
           Candidate set Include
                    |
                    v
      Remove points satisfying E (NOT E)
                    |
                    v
               Matched
                    |
                    v
       Advice applies at matching points
```

The diagram is **logical**, not required to describe the physical evaluation order of every AOP engine. A tool may optimize, analyze structural parts first, simplify, or evaluate dynamic conditions at runtime.

## 4. What Forms Do Inclusion Conditions Usually Take?

Inclusion conditions define the **intended scope** of a cross-cutting concern. Criteria that AOP models may support include:

- **Join point kind:** method execution, method call site, constructor execution, field access, etc., if supported by the model.
- **Code scope:** class, type group, package, component, or module.
- **Name/signature:** method name, parameter types, return type, or declaration traits.
- **Metadata:** declaration markers, such as annotations, if readable by the tool.
- **Dynamic context:** argument types/values, involved objects, or control-flow state, if supported.

Tool-independent phrasing example:

```text
I = METHOD_EXECUTION
    AND module = "orders"
    AND methodName STARTS_WITH "submit"
```

We care only about **method execution points submitting orders in the `orders` module**. If there is a `cancelOrder()` method, even in the same module, it does not belong to `Include`. If there is a `submitReport()` in the `reports` module, it also does not belong to `Include`.

**Do not use an inclusion condition like "all methods" when the requirement truly applies to one functional group.** The broader the scope, the harder it is to know how many unintended points get intercepted as the system grows.

## 5. What Problems Do Exclusion Conditions Solve?

Exclusion conditions are **intentional exceptions** to the inclusion scope. Valuable examples include:

- Skipping methods that only serve internal operations not needing observation.
- Skipping operations belonging to a test mode with a separate measurement scope.
- Skipping high-frequency methods where advice cost outweighs benefit.
- Skipping points with separate handling mechanisms to avoid duplicate recording.
- Skipping activities whose data should not enter the recording policy.

Example:

```text
E = isInternalOperation
    OR tier = "TEST"
```

Combined:

```text
P = I AND NOT E
  = I AND NOT (isInternalOperation OR tier = "TEST")
```

Note carefully: these are **two exclusion conditions** joined by OR, so **either one being true** excludes the point. If AND were used inside E:

```text
E = isInternalOperation AND tier = "TEST"
```

then only cases that are **both internal and TEST** are excluded; many points the author meant to exclude could still be selected. Read every operator accurately rather than vaguely thinking "there is a negation."

## 6. Inclusion Is Not Synonymous with "Everything Not Excluded"

Compare:

```text
P1 = includeOrders AND NOT excludeTests
P2 = NOT excludeTests
```

The two expressions are **not equivalent**. `P1` selects only non-excluded `orders` operations. `P2` is the complement across the entire **domain J where the expression is evaluated**, so it can select many join points outside `orders`.

Suppose J contains method executions of `orders`, `reports`, and `inventory`. If `excludeTests` checks only a TEST marker, `P2` can select `reports` and `inventory` outside TEST as well. In a large system, that is usually an unintended scope.

**Design principle:** prefer a clear, meaningful inclusion domain, and then add necessary exceptions. A standalone `NOT E` condition is occasionally valid, yet requires deliberately accepting a **very broad** complement of E over J.

### 6.1. Negation Depends on the Domain

Mathematically:

```text
NOT E = J \ E
```

This does not mean "every event in the world except E." It is only the complement **within the join point set considered by the AOP model**. If the tool does not support field-set join points, writing `NOT excludeFieldWrites` does not turn field writes into new join points.

This is easy to misunderstand when combining wildcards with negation.

## 7. Operator Precedence and Parentheses

Suppose:

- `A`: points in the `orders` module.
- `B`: points in the `invoices` module.
- `E`: points marked internal.

We want to include A or B, **while excluding internal points in both groups**:

```text
P = (A OR B) AND NOT E
```

If grouped wrongly:

```text
P_wrong = A OR (B AND NOT E)
```

then every point in A is still selected even if it belongs to E; only B undergoes the exclusion condition. The two expressions yield different results.

| A | B | E | (A OR B) AND NOT E | A OR (B AND NOT E) |
|---|---|---|---|---|
| True | False | True | **False** | **True** |
| False | True | True | False | False |
| True | False | False | True | True |
| False | True | False | True | True |

Pointcut expression languages may specify different operator precedences or restrict operations. **Explicit parentheses** clarify intent and avoid relying on readers memorizing a specific syntax's rules.

## 8. Combining Multiple Conditions: AND, OR, NOT

Given sub-inclusions `I1`, `I2` and exclusions `E1`, `E2`:

```text
P = (I1 OR I2) AND NOT (E1 OR E2)
```

The expression above means:

1. Select candidates belonging to **at least one** of the two groups `I1`, `I2`.
2. Exclude points satisfying **any** exclusion condition, `E1` or `E2`.

By De Morgan's laws:

```text
NOT (E1 OR E2) = (NOT E1) AND (NOT E2)
NOT (E1 AND E2) = (NOT E1) OR (NOT E2)
```

So it can be written logically equivalently as:

```text
P = (I1 OR I2) AND (NOT E1) AND (NOT E2)
```

However, this guarantees equivalence only when the parts are **pure logical predicates with identical evaluation semantics**. If a mechanism permits side-effecting conditions or unusual error/value semantics, verify separately. By design, keep selection expressions predictable and avoid side effects.

### 8.1. Broader Inclusion Tends to Expand the Result Set

If `I1` is a subset of `I2` and `Exclude` stays unchanged:

```text
(I1 \ E) ⊆ (I2 \ E)
```

Expanding `Include` does not lose previously selected points under set semantics. It can increase the selected points.

### 8.2. Broader Exclusion Tends to Narrow the Result Set

If `E1` is a subset of `E2` and `Include` stays unchanged:

```text
(I \ E2) ⊆ (I \ E1)
```

Adding exclusion exceptions can reduce coverage, but cannot increase it on its own. This serves as a directional sanity check when editing pointcuts: if widening `Exclude` unexpectedly increases matched points, review logic, syntax, or dynamic conditions.

## 9. Java 17 Example: Inclusion/Exclusion Filtering on Simulated Join Points

To focus on **selection logic**, the following program models each candidate event with a `record`. It uses `Predicate` to express `Include`, `Exclude`, and coverage factors. This is a **pure-Java filter simulation**, not a real AOP weaving tool.

The example intentionally checks additionally:

- `model`: does the event belong to the **join point kind assumed to be supported by the mechanism**?
- `woven`: is the relevant code **assumed** to be inside interception scope?
- `include`: does the event belong to the selected group?
- `exclude`: does the event belong to the exception group?

Save file `PointcutIncludeExcludeDemo.java`:

```java
import java.util.List;
import java.util.function.Predicate;

public class PointcutIncludeExcludeDemo {
    enum Kind {
        METHOD_EXECUTION,
        CONSTRUCTOR_EXECUTION
    }

    record Candidate(
            String id,
            Kind kind,
            String module,
            String action,
            boolean internal,
            String tier,
            boolean woven
    ) {}

    static String flag(boolean value) {
        return value ? "Y" : "N";
    }

    public static void main(String[] args) {
        Predicate<Candidate> model =
                c -> c.kind() == Kind.METHOD_EXECUTION;

        Predicate<Candidate> include =
                c -> "orders".equals(c.module())
                        && c.action().startsWith("submit");

        Predicate<Candidate> exclude =
                c -> c.internal() || "TEST".equals(c.tier());

        Predicate<Candidate> selected =
                model.and(include)
                        .and(exclude.negate())
                        .and(Candidate::woven);

        List<Candidate> cases = List.of(
                new Candidate("orderVIP", Kind.METHOD_EXECUTION,
                        "orders", "submitOrder", false, "VIP", true),
                new Candidate("orderTest", Kind.METHOD_EXECUTION,
                        "orders", "submitOrder", false, "TEST", true),
                new Candidate("internal", Kind.METHOD_EXECUTION,
                        "orders", "submitOrder", true, "VIP", true),
                new Candidate("cancel", Kind.METHOD_EXECUTION,
                        "orders", "cancelOrder", false, "VIP", true),
                new Candidate("constructor", Kind.CONSTRUCTOR_EXECUTION,
                        "orders", "submitOrder", false, "VIP", true),
                new Candidate("unwoven", Kind.METHOD_EXECUTION,
                        "orders", "submitOrder", false, "VIP", false)
        );

        for (Candidate c : cases) {
            System.out.printf(
                    "%s: model=%s include=%s exclude=%s woven=%s -> advice=%s%n",
                    c.id(),
                    flag(model.test(c)),
                    flag(include.test(c)),
                    flag(exclude.test(c)),
                    flag(c.woven()),
                    flag(selected.test(c))
            );
        }
    }
}
```

Run with Java 17 or newer:

```bash
javac PointcutIncludeExcludeDemo.java
java PointcutIncludeExcludeDemo
```

Stdout output:

```text
orderVIP: model=Y include=Y exclude=N woven=Y -> advice=Y
orderTest: model=Y include=Y exclude=Y woven=Y -> advice=N
internal: model=Y include=Y exclude=Y woven=Y -> advice=N
cancel: model=Y include=N exclude=N woven=Y -> advice=N
constructor: model=N include=Y exclude=N woven=Y -> advice=N
unwoven: model=Y include=Y exclude=N woven=N -> advice=N
```

**Interpretation:**

- **`orderVIP`** is in the model, included, not excluded, and within assumed weaving scope, so it is selected.
- **`orderTest`** satisfies `Include` but has tier TEST, so `Exclude` is true and it is not selected.
- **`internal`** satisfies `Include` but is an internal operation, so `Exclude` is true and it is not selected.
- **`cancel`** fails `Include`; even without an exclusion exception, it is not selected.
- **`constructor`** has attributes matching `Include` by name/module, yet **differs in join point kind** from what the assumed model supports, so it does not qualify.
- **`unwoven`** satisfies the conceptual pointcut conditions, yet is marked outside weaving scope, so no advice fires in the simulation.

The example's `selected` function combines **pointcut conditions and simulated model/deployment conditions** to explain the final outcome. In a real AOP tool, boundaries like join point model and weaving scope may be handled outside the pointcut expression; they **are not necessarily predicates users have to write manually**.

### 9.1. Difference Between a Selection Function and Advice

The program above merely computes an `advice=Y/N` label for illustration. It **performs no aspect weaving** and attaches no behavior to real methods. In AOP, the pointcut identifies points; advice is the part that actually measures time, traces, or audits once points are selected and interception is active.

The educational role of this Java snippet is clarifying **inclusion/exclusion logic** and why a point is not applied. Do not treat `Predicate.test()` returning true as proof that any AOP runtime will definitely run advice.

## 10. Distinguishing "Not Included" from "Excluded"

Both cases produce the same **not selected** outcome, yet their cause and fix differ.

**Not included:** `cancelOrder()` does not belong to the `submit*` inclusion rule. If requirements change to cover `cancelOrder` too, you must **expand `Include`** or add a matching inclusion group.

**Excluded:** `submitOrder("TEST")` already belongs to `Include` but is removed by the `Exclude` policy. If it must apply in TEST, you must **narrow or edit `Exclude`**.

This is a critical distinction in troubleshooting. Knowing only "there is no log," a developer might edit the wrong part of the pointcut and create unintended coverage.

| State | Include | Exclude | Where to Investigate |
|---|---|---|---|
| Outside predefined scope | False | False or True | Check `Include` definition |
| Hit an exception | True | True | Check `Exclude` definition |
| Logically eligible | True | False | Check join point model, weaving, and runtime path if advice does not run |
| Unsupported join point kind | May match description | May be False | Choose appropriate join point kind / supported mechanism |

Exclusion conditions are usually meant to handle **exceptions inside the inclusion domain**, not act as a substitute for defining that domain.

## 11. Does Exclusion Always Take Precedence Over Inclusion?

For **a single properly defined pointcut expression**:

```text
P = I AND NOT E
```

a point belonging to both I and E **is not selected**. Logically, E wins within **this expression** because all of P evaluates to false.

However, do not overgeneralize this into "an exclusion pointcut can turn off every aspect in the system." Suppose there are **two independent pointcuts**:

```text
P_A = I AND NOT E
P_B = B
```

A point excluded from `P_A` **can still match `P_B`** and trigger advice bound to `P_B`. In a system with multiple aspects, each policy has its own selection domain.

Some environments have extra enable/disable settings, ordering, or custom dispatching mechanisms. Those are not implicit logical negations. Therefore, always state **which pointcut/aspect an exception belongs to**.

## 12. Over-Exclusion and Under-Exclusion

### 12.1. Over-Exclusion

Example:

```text
I = all order submit operations
E = all operations called from internal processing
```

If nearly every submit operation routes through an internal coordinator class, E can remove **nearly all of `Include`**, rendering the observation policy useless.

**How to control:** measure the actual matched set, maintain a table of must-select and must-exclude cases; define exceptions strictly by exact meaning rather than overly generic class/method names.

### 12.2. Under-Exclusion

Suppose a policy must skip both `submitDraft()` and `submitTestOrder()`, yet E describes only `submitDraft()`. Then `submitTestOrder()` is still selected if it falls under I.

**How to control:** enumerate all exception groups thoroughly and test each group. Do not rely on seeing one single test case excluded.

### 12.3. Overly Broad Inclusion with Patchwork Exclusion

Some expressions start from "every method" and exclude long lists of names, packages, and exceptions. They become hard to maintain when new features arrive; a new method easily slips into `Include` because no matching `Exclude` condition exists yet.

Stronger designs usually start from a **sufficiently specific inclusion region**, then remove real exceptions. If you rely on an ever-growing exclusion list, review whether the inclusion condition actually reflects the policy's true intent.

## 13. Pointcut Testing Must Include Positive and Negative Cases

Testing a pointcut with just one "applied successfully" case is insufficient. You need:

- **Positive cases:** points that must be included and not excluded.
- **Negative cases outside `Include`:** points naturally outside policy scope.
- **Negative cases due to `Exclude`:** points inside `Include` that must be removed.
- **Boundary cases:** similar names, overloads, `null` values, metadata in different locations, and dynamic conditions.
- **Technical coverage cases:** logically eligible points constrained by join point kind, weaving scope, or call path.

Example test table:

| Join Point / Condition | Expected | Reason |
|---|---|---|
| `orders.submit("VIP")` | Selected | Matches `Include`, does not match `Exclude` |
| `orders.submit("TEST")` | Not selected | In `Include`, properly excluded by `Exclude` |
| `orders.cancel("VIP")` | Not selected | Outside `Include` |
| Internal submit operation | Not selected | Properly excluded by `Exclude` |
| `reports.submit("VIP")` | Not selected | Different module scope |
| Operation with `null` data | Depends on defined condition | Requires explicit rule for `null` |
| Selected point whose call bypasses interception boundary | May not trigger advice | Verify mechanism and runtime path |

Do not equate "`P(j)` is true" with "advice definitely ran." An execution triggers advice only when the model and interception mechanism **actually observe** that point.

## 14. Edge Cases: Overloading, Metadata, Dynamic Values

### 14.1. Overloaded Methods

```java
void submit(String id);
void submit(String id, boolean dryRun);
```

This is an **illustrative declaration snippet**, not a standalone program. If `Include` checks only the name `submit`, it can match **both signatures**. If you want to exclude `dryRun=true`, `Exclude` must inspect appropriate context (if supported by the tool), or the design contract should separate the two methods' purposes clearly.

A pointcut selecting exact signatures must rely on join point kind and parameter types, not just leading letters in a name.

### 14.2. Metadata Can Reside on Different Declarations

A marker used for `Include`/`Exclude` conditions can appear on an interface, implementing class, or specific method. Not every mechanism reads metadata the same way. If a point "marked as an exception" is still selected, determine **where the tool reads metadata** before concluding the NOT expression is wrong.

### 14.3. Dynamic Arguments and `null`

```text
E = tier == "TEST"
```

This condition does not by itself define how to handle `null`, missing arguments, or subtypes. In Java, a null-safe string check is `"TEST".equals(tier)`. Do not assume every pointcut DSL uses Java syntax or identical comparison rules.

### 14.4. Conditions on Caller, Callee, and Target Object

An operation can be called from many places. If `Exclude` is "skip calls originating from an internal caller," clarify whether that is a condition at a **method call join point**, a **method execution join point with control-flow context**, or another observation. The same method name does not guarantee both selection models carry the same caller information.

## 15. When Should Exclusion Conditions Be Used?

Exclusion conditions are helpful when:

1. The inclusion policy has a **stable main domain** with only a few small, well-defined exceptions.
2. Exceptions have a concrete **architectural or contractual reason**, such as avoiding duplicate observation of an already-measured boundary.
3. Excluded points can be described using **stable, testable** conditions with minimal reliance on accidental names.
4. Every exception is reviewed when adding call paths or changing functionality.

If exclusions are used to patch an overly generic `Include`, make the pointcut unreadable, or mask an unwoven execution path, revisit the design. `Exclude` **cannot cure** an unsupported join point kind or an interception setup that misses the desired points.

### 15.1. Intent-Expressing Names

Names like `orderSubmissionOperations` and `internalDiagnosticOperations` (purely conceptual names) are usually easier to understand than unexplained wildcard strings. A named expression should answer:

- "Which business logic or boundary does this policy cover?"
- "Why does the excluded group not need advice?"
- "How will someone adding a new method know whether this rule applies?"

## 16. Interaction Between Multiple Pointcuts and Multiple Advices

One join point can be selected by multiple pointcuts simultaneously. For example:

```text
P_metrics = submitOperations AND NOT testOperations
P_audit   = sensitiveOperations
```

A sensitive `submit` operation can match both. Being excluded from `P_metrics` due to TEST **does not automatically exclude it from `P_audit`**.

Furthermore, advices running on the same join point can affect observation order, return values, exceptions, or original execution counts (especially around advices capable of orchestrating proceeds). **Inclusion/exclusion is a selection rule, not an automatic advice-ordering rule.**

When coverage policies carry safety or audit requirements, inspect each aspect and their coordination, rather than merely checking that one log line appeared.

## 17. Distinguishing "Excluded" from "Outside the Join Point Model"

Consider three cases yielding the same result "no advice":

**Case A — Outside `Include`:** pointcut selects execution of `submit*`, yet `cancelOrder()` executes.

**Case B — Excluded by `Exclude`:** pointcut selects `submit*` except tier TEST; `submitOrder("TEST")` executes.

**Case C — Outside model/weaving:** pointcut appears to select all `submit*`, yet the actual operation is a direct field assignment while the tool only intercepts interface method calls via proxies; or the method call goes directly to the target object without a proxy.

The fixes differ:

| Case | Layer to Change If Advice Is Wanted |
|---|---|
| Outside `Include` | Inclusion condition |
| Excluded by `Exclude` | Exclusion condition |
| Unsupported join point kind | Model/tool or design boundary |
| Supported point but unwoven | Code-processing scope / weaving configuration |
| Call bypasses interception mechanism | Execution path, object access pattern, or weaving technique |

Even when `NOT excluded` is true, it never turns an out-of-model operation into a join point. That limit is **independent** of the set logic of `Include`/`Exclude`.

## 18. Static Matching vs. Dynamic Matching

Some conditions can rely on ahead-of-time structure, such as method name or declaring class. Other conditions require runtime data, such as argument values, object state, or control flow.

Example:

```text
I_static  = methodName starts with "submit"
E_static  = method belongs to diagnostic group
E_dynamic = runtime tier equals "TEST"

P = I_static AND NOT (E_static OR E_dynamic)
```

During actual evaluation, a tool can filter out points failing static structure first and then inspect dynamic data. However, **timing, optimization level, and condition expressiveness** depend on the tool.

A dynamic exclusion condition must not be viewed as an invariant property of a method: for the same `submitOrder(String)`, calls with `"VIP"` and `"TEST"` can yield different selection outcomes.

Be careful in asynchronous environments too: thread-local context can change or fail to propagate across tasks. If `Exclude` depends on context, specify exactly **at which join point it is read**.

## 19. Optimizing Expressions Without Changing Semantics

A multi-condition pointcut can be written in equivalent forms:

```text
P = I AND NOT (E1 OR E2)
P = I AND NOT E1 AND NOT E2
```

For pure predicates, both forms have the same logical result. Readers can choose whichever is clearer. However:

- Do not assume the pointcut language shares Java's symbols or precedence.
- Do not write selection conditions with side effects depending on evaluation order.
- Do not widen the inclusion domain merely to "optimize" if it breaks policy intent.
- Do not remove `Exclude` conditions without proving they are redundant within the **current `Include` domain**.

If `E2` only matters outside `Include`, it may have **no effect right now**; yet removing it from the policy could alter behavior when `Include` expands in the future. Rely on contracts and tests, not just one sample dataset.

## 20. Preserving Business Outcomes and Accurate Observation

A pointcut selecting the right points does not mean the aspect is implemented properly. When advice participates in execution flow, verify:

- Is the original operation's **return value** preserved according to contract?
- Are **exceptions** preserved, classified, or intentionally transformed?
- Is the **execution count** of the original business logic right?
- When **`Exclude` holds**, is advice completely skipped as desired?
- Is **recorded data** appropriate and free of sensitive data leaks?
- Is the **overhead** of evaluating dynamic conditions and advice acceptable?

In particular, never place a mandatory check on a pointcut at risk of missing paths without verifying coverage. `Exclude` exists to bound a policy, yet a loose exception can inadvertently open a control "hole" if the policy concerns correctness or safety.

## 21. Process for Building a Pointcut with Include and Exclude

1. **Write a single purpose sentence:** e.g., "Measure order-submission duration in the `orders` module, excluding internal diagnostics and TEST mode."
2. **Identify the join point kind:** execution or call, which method or event kind? Does the tool support it?
3. **Define `Include` independently:** first select the exact business region to cover.
4. **List `Exclude` with clear reasons:** which unwanted behavior does each exception prevent?
5. **Combine logically with parentheses:** `P = I AND NOT (E1 OR E2)` if the requirement is removing points matching any exception.
6. **List positive and negative cases:** full matches, outside `Include`, matching both `Include`/`Exclude`, and boundary cases.
7. **Verify model and weaving:** a pointcut can be logically right yet never fire on an actual execution path.
8. **Test advice and business behavior:** preserve results, exceptions, invocation counts, and accurate point observation.
9. **Review when changing APIs or adding call paths:** a new method can slip into `Include` or `Exclude` unexpectedly.

These steps turn a pointcut into **an explainable, verifiable selection contract**, rather than an unreadable wildcard string.

## 22. Self-Check Exercises

### Exercise 1: Reading the Formula

Given:

```text
I = methodName STARTS_WITH "process"
E = isInternal OR tier = "TEST"
P = I AND NOT E
```

Which points are selected?

| Point | isInternal | tier | Result |
|---|---|---|---|
| `processOrder` | false | VIP | **Selected** |
| `processOrder` | false | TEST | Not selected |
| `processOrder` | true | VIP | Not selected |
| `cancelOrder` | false | VIP | Not selected |

**Explanation:** only the first row satisfies `Include` and fails `Exclude`.

### Exercise 2: Parentheses

A pointcut must select operations in A or B while excluding all internal operations E. Which expression do you pick?

```text
(1) (A OR B) AND NOT E
(2) A OR (B AND NOT E)
```

**Answer:** (1). With (2), a point in A is always selected, even when E is true.

### Exercise 3: Overly Broad Negation

Given `P = NOT isTest`. Why can the policy become too broad?

**Answer:** it is the complement of `isTest` over the entire join point domain J. Non-TEST points belonging to many business groups can also be selected. You need an `Include` defining the policy domain.

### Exercise 4: Two Independent Aspects

Point `j` matches both `I` and `E` in `P_A = I AND NOT E`. Yet `j` also matches `P_B` of another aspect. Can Advice B run?

**Answer:** yes, it can. `Exclude` inside `P_A` prevents the point from being selected **by `P_A`**, not a mechanism disabling advices of other pointcuts.

### Exercise 5: Troubleshooting Missing Logs

`submitOrder("VIP")` satisfies `Include` and is outside `Exclude`, yet advice does not run. Name three other possibilities.

**Hint:** the needed join point kind is absent from the tool's model; the code/object lies outside weaving scope; the call path does not pass through the interception mechanism in use. Also verify whether the test case actually triggers a real join point.

### Exercise 6: Scope Change

Previously only `submitOrder` was measured. Now `cancelOrder` must also be measured, except in TEST. Which part must change?

**Answer:** expand `Include` to cover `cancelOrder` and keep `Exclude` for TEST, assuming no new exceptions. Then test both groups.

### Exercise 7: Exclusion Making a Policy Empty

If every point in `Include` also belongs to `Exclude`, how many points remain selected?

**Answer:** none; `Include \ Exclude = ∅`. This can be an intentional configuration, though usually it signals a review is needed if the policy is expected to provide coverage.

## 23. Takeaways

**Include** answers "which join points lie within the policy scope?". **Exclude** answers "within that scope, which join points must be skipped?". The standard formula for reading both condition groups is:

```text
Selected = Include AND NOT Exclude
SelectedSet = IncludeSet \ ExcludeSet
```

When multiple groups exist, use **AND/OR/NOT with clear parentheses**, test both selected and excluded cases, and ensure the meanings of static/dynamic conditions fit.

Finally, remember that a point being **not selected** can stem from being **outside `Include`**, **inside `Exclude`**, **outside the join point model**, **unwoven**, or **on an execution path bypassing interception**. Distinguishing the exact cause is the key to designing and diagnosing pointcuts accurately.
