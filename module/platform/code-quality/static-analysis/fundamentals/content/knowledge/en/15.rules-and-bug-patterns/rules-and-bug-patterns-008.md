# Distinguishing Correctness Defects, Code Smells, Convention Violations, and Design Metrics

A Java static analysis report can contain very different kinds of findings: **"possible `NullPointerException`"**, **"method is too long"**, **"variable name does not follow camelCase"**, or **"cyclomatic complexity is 18"**. All of them deserve attention, yet they cannot be treated as the same kind of **defect** or given the same fix priority.

This lesson sits in the **Rules and Bug Patterns** chapter of the `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS` module. The module aims to explain static analysis of source code and bytecode, control and data flow, rules for detecting bugs and security risks, as well as how to read warnings, identify false positives, and integrate Java tools into the IDE, build, and CI. To use results properly, one must first distinguish four categories:

1. **Correctness defect** (*correctness defect / bug*): behavior that can violate a specification or contract.
2. **Code smell** (*code smell*): structural indicator making code hard to understand, hard to change, or error-prone over time; not necessarily an active bug.
3. **Convention violation** (*convention/style violation*): code not conforming to naming, layout, or team-selected practices; may not alter behavior.
4. **Design metric** (*design metric*): a number describing an aspect of code, used for observation and setting review thresholds; **not a defect by itself**.

After this lesson, you can classify warnings by meaning rather than dashboard color; explain the connections among **rule**, **metric**, **warning**, and **evidence**; read Java examples; evaluate confidence, impact, and warning thresholds; and design IDE/build/CI policies that avoid turning every finding into a fake "bug."

## 1. Four Categories: All Signals, Yet Different Questions

| Category | Core question | Java examples | Evidence needed to conclude | Usually appropriate response |
| --- | --- | --- | --- | --- |
| **Correctness defect** | Does the program behave contrary to its contract or safety property? | Dereferencing a possibly null receiver; out-of-bounds array access; insecure API misuse | Paths, Java semantics, preconditions, reproducing input, or proof | Investigate and fix according to actual impact |
| **Code smell** | Does the structure make code hard to maintain or reason about? | Long Method, Duplicate Code, God Class, deep nesting | Design context, responsibilities, churn, testability | Plan refactoring, prioritizing actively changing areas |
| **Convention violation** | Does code match agreed-upon standards? | Variable named `user_name` instead of `userName` per team style | Clear style rule and applicability scope | Formatter, linter, or fix alongside code edits |
| **Design metric** | What quantitative value does the code have? Does it cross a review threshold? | Cyclomatic complexity = 12, method length = 110 lines | Formula, measurement scope, tool version, thresholds, trends | Observe, compare, select review/refactoring targets |

These four categories **are not completely isolated**. An overly complex method may harbor a real logic bug; a convention violation around exception handling can affect safety; a metric threshold can trigger a code-smell warning. Still, **the origin of evidence** and **the meaning of the conclusion** must remain separated.

### From a Finding to a Justified Conclusion

```text
Rule or metric detects a signal
              │
              ▼
      Warning / measurement
              │
              ▼
Read semantics, paths, contracts, context
              │
              ├── Confirmed correctness defect
              ├── Hazard requiring further check
              ├── Code smell / design debt worth addressing
              ├── Convention violation
              └── Metric to monitor, no immediate action needed
```

Do not automatically turn every `finding` into a `defect`. **A warning is the output of an executed rule**, not a program execution proving a failure occurs.

## 2. Correctness Defects: There Must Be a Violated Behavior or Contract

A **correctness defect** is a divergence between actual or possible behavior and an accepted **specification/contract**. A specification might be: "never return null," "never withdraw more than the balance," "every request is authorized," or "valid inputs do not cause exceptions."

Consider an example:

```java
static int lengthOf(String input) {
    return input.length();
}
```

If the contract allows callers to pass `null` while requiring the method to return `0` when input has no value, then `lengthOf(null)` throws `NullPointerException` and **violates the contract**. It can be fixed as:

```java
static int lengthOf(String input) {
    return input == null ? 0 : input.length();
}
```

Yet if the API contract states "`input` must be non-null," the question changes: **the caller passing null violates the precondition**, and the method can proactively validate via `Objects.requireNonNull(input)`. One must determine **who is responsible for checking** before labeling a defect.

### A Bug Pattern Differs from a Confirmed Bug

A tool may match the pattern:

```text
MethodInvocation:
  receiver type = String
  receiver nullness = MAYBE_NULL
```

And emit "possible null dereference." In abstract interpretation, `MAYBE_NULL` can arise from merged branches, an unmodeled caller, or an overly broad library summary. Thus:

- **Finding / candidate:** the tool could not rule out an error path.
- **Reproduced behavior:** running a specific build with concrete inputs and observing the NPE.
- **Confirmed defect:** verified behavior **that also** contradicts a requirement or safety property.
- **False positive:** evidence showing the warning does not correspond to a real error within the defined scope.

This is not an excuse to ignore unreproduced warnings. It is a reason to **separate result confidence** from potential severity.

### Logic Bug Example That Is Not a Syntax Error

```java
static boolean canWithdraw(int balance, int amount) {
    return amount >= 0 && amount >= balance; // Wrong if amount <= balance was intended
}
```

The code compiles, yet if the contract is "allow withdrawing a non-negative amount not exceeding a non-negative balance," the comparison `amount >= balance` is inverted.

With `balance = 100` and `amount = 20`, the result is `false` when it should allow withdrawal. With `balance = 100` and `amount = 150`, the result is `true` when it should reject.

Fix matching intent:

```java
static boolean canWithdraw(int balance, int amount) {
    return balance >= 0 && amount >= 0 && amount <= balance;
}
```

**Detecting this bug requires knowing the contract**; not every `>=` expression is suspicious. Static analysis can spot some unusual conditional patterns, yet cannot deduce every business rule on its own.

## 3. Code Smells: Mainly About Changeability and Understandability

A **code smell** is a sign that code may suffer from structural, responsibility-splitting, or testability issues. It is a **hypothesis to inspect**, not proof that an input produces wrong outputs.

Common examples:

- **Long Method:** a method handles too many steps, making the whole flow hard to grasp.
- **Large Class / God Class:** a class takes on many responsibilities and depends on many parts of the system.
- **Duplicate Code:** identical logic copied in multiple places; updating one copy easily misses others.
- **Long Parameter List:** hard to remember parameter order and when related parameters belong together.
- **Feature Envy:** a method relies excessively on data/behavior of another object.
- **Deep Nesting:** deeply nested branches make conditions hard to follow.
- **Primitive Obsession:** passing primitives/strings everywhere for a domain concept needing dedicated constraints.

### Example: A Method Holding Multiple Responsibilities

```java
static void handleOrder(
        Order order,
        Repository repository,
        MailSender mailSender,
        AuditWriter auditWriter) {

    if (order == null || order.items().isEmpty()) {
        throw new IllegalArgumentException("order invalid");
    }

    repository.save(order);
    mailSender.sendConfirmation(order.customerEmail());
    auditWriter.record("Order created: " + order.id());
}
```

Here `Order`, `Repository`, `MailSender`, and `AuditWriter` are hypothetical application types. The method expresses three responsibilities: **persisting data**, **sending notification**, and **writing audit**. Depending on architecture, this may be a **reasonable orchestrating application service**, or a sign that one class is accumulating too many roles. One cannot call `handleOrder` a bug merely because it makes three calls.

A refactoring option could split components along domain boundaries:

```java
final class OrderService {
    private final OrderRepository orders;
    private final OrderNotifier notifier;
    private final AuditService audit;

    void create(Order order) {
        validate(order);
        orders.save(order);
        notifier.confirm(order);
        audit.recordCreation(order.id());
    }

    private void validate(Order order) {
        if (order == null || order.items().isEmpty()) {
            throw new IllegalArgumentException("order invalid");
        }
    }
}
```

Types in the example are illustrative. Splitting into multiple methods **does not automatically fix** consistency across DB saving, email sending, and audit logging. If the requirement is "DB succeeds yet email fails still requires recovery," transactions, outbox/idempotency, or retries per contract must still be addressed. **Structural refactoring and functional bug fixing are two different activities.**

### Code Smells Are Not Measured by Length Alone

A 100-line method performing a linear data-table mapping may be easier to read than a 20-line method packed with nested ternaries and side effects. "Long Method" is a useful signal, yet **a line threshold cannot replace judgment of understandability**.

Some smells reflect **future change risk** rather than current inaccuracy. When scheduling fixes, prioritize areas that **change frequently, suffer recurring defects, and are hard to test**, rather than forcing immediate edits to every method exceeding a threshold.

## 4. Convention Violations: Need Not Change Runtime Behavior

A **coding convention / style rule** concerns formatting or team-agreed consistency rules: naming, braces, import order, whitespace, line length, class layout, mandatory Javadoc, etc.

```java
final class order_processor {
    private int MAX_ITEMS = 100;

    int Calc_Total(int first_item,int second_item){
        return first_item + second_item;
    }
}
```

The snippet is syntactically valid Java (ignoring outside program context). It may violate common conventions:

- Class names in `UpperCamelCase`: `OrderProcessor`.
- Method and parameter names in `lowerCamelCase`: `calculateTotal`, `firstItem`, `secondItem`.
- Sensible whitespace and brace formatting.
- Constants declared `static final` if truly class constants; changing `MAX_ITEMS` to `static final` **can change semantics** if the field was previously mutable, so it is not merely formatting.

A **strictly naming/layout** adjustment might look like:

```java
final class OrderProcessor {
    private int maxItems = 100;

    int calculateTotal(int firstItem, int secondItem) {
        return firstItem + secondItem;
    }
}
```

This example still does not promise absolute compatibility: renaming public APIs, classes looked up via reflection or frameworks by name, fields serialized by name, or external configurations can affect runtime/integration. In real projects, check API scope and how refactoring tools update references.

### Conventions Differ from Language Rules

- Missing a mandatory `;` or type errors rejected by the compiler are **compile errors**, not merely "style."
- Placing braces differently with the exact same control flow is typically a **style choice**.
- Requiring `try-with-resources` can be framed as a **best-practice rule** with correctness impact (resource leaks), not mere aesthetics.
- `if (authorized);` might originate from poor indentation style, yet the empty `if` body creates **concrete control semantics** that can become a correctness defect.

Do not automatically classify a rule as "style" merely from the tool's name or category tag. Read the **detection condition** and **consequence**.

## 5. Design Metrics: Numbers Are Not Verdicts

**Design metrics** turn a code property into numerical measurements observable over time. They can guide selection of areas for review or refactoring, yet **do not prove code is buggy**.

| Metric | What concept does it measure? | Appropriate interpretation | Must not infer |
| --- | --- | --- | --- |
| **Lines of Code (LOC)** | Size per line-counting rules | Large code units may need decomposition for manageability | More lines always means bad or buggy |
| **Cyclomatic complexity** | Number of linearly independent paths in CFG under a definition | Many branches increase comprehension/testing effort | M = 15 means 15 bugs exist |
| **Cognitive complexity** | Reading difficulty of control flow under a tool's heuristic | Heavy nesting and flow jumps hinder readability | All tools use the same formula |
| **Coupling** | Degree of dependency among classes/modules | Broad coupling can amplify change propagation | High dependency count means wrong domain logic |
| **Cohesion** | Extent to which class members serve one responsibility | Low cohesion may suggest splitting the class | One LCOM number decides good/bad design |
| **Depth of Inheritance (DIT)** | Depth of a class in an inheritance hierarchy | Deep inheritance can make behavior hard to trace | Deep inheritance is always a bug |
| **Duplication ratio** | Fraction of code flagged as duplicated | Opportunity to reuse or unify logic | Every similar block must be extracted into a shared helper |
| **Fan-in / fan-out** | Incoming/outgoing dependencies of a component per model | Identifies central hubs or change-propagation zones | High values always require blocking CI |

**Note:** metric names can have multiple **definitional variants**. For instance, "LOC" can count physical lines, non-blank lines, non-comment lines, or statements; "coupling" can count classes, packages, dependencies, or call edges. When comparing reports, keep **the same formula, scope, configuration, and tool version**.

## 6. What Specifically Is Cyclomatic Complexity?

For a control-flow graph (*CFG*) satisfying standard counting assumptions, cyclomatic complexity can be computed as:

\[
M = E - N + 2P
\]

Where:
- `E`: number of CFG edges.
- `N`: number of CFG nodes.
- `P`: number of connected components under the chosen convention (for a single-component method CFG, `P = 1`).

For simple method CFGs and a consistent condition-counting rule:

\[
M \approx 1 + \text{number of binary decision points}
\]

The `≈` reminds us that **tools apply different counting rules** for `&&`, `||`, `switch`, `catch`, `?:` ternary operators, pattern matching, or exception edges.

### Manual Counting Example

```java
static int calculateDiscountedPrice(
        int price, boolean member, boolean coupon) {

    if (price < 0) {          // Decision 1
        throw new IllegalArgumentException();
    }

    int discounted = price;
    if (member) {             // Decision 2
        discounted -= 10;
    }
    if (coupon) {             // Decision 3
        discounted -= 5;
    }
    return Math.max(discounted, 0);
}
```

If a simple counting rule treats **each `if` as one binary decision** without descending into `Math.max`'s implementation, we get:

\[
M = 1 + 3 = 4
\]

The value `4` is **complexity under this counting model**, not the exact number of required test inputs or a proof of bug-freeness. To test paths thoroughly, one still needs to check `price` values, `member`/`coupon` combinations, and exception-branch behavior.

Another tool may increment counts for compound boolean operators, exception edges, or custom rules. Read **the tool's definition before enforcing thresholds**.

### A Metric Is Not a Minimum Test Count Guaranteeing Quality

Cyclomatic complexity is often used to think about **basis path testing**: the number of independent paths tied to CFG structure. Yet:

- One path may require multiple boundary inputs to verify properly.
- Some paths in an abstract CFG may be infeasible due to contradicting conditions.
- A method with low complexity can still contain serious bugs.
- Test coverage proves what was executed, not that all properties hold.

A sound goal is using metrics as **signals to prioritize testing and review**, not a mechanical quota like "reaching 4 means safe."

## 7. Cognitive Complexity and Cyclomatic Complexity Are Not the Same

Two methods with similar branch counts can differ in readability:

```java
static boolean independentChecks(int a, int b, int c) {
    if (a < 0) {
        return false;
    }
    if (b < 0) {
        return false;
    }
    if (c < 0) {
        return false;
    }
    return true;
}
```

```java
static boolean nestedChecks(int a, int b, int c) {
    if (a >= 0) {
        if (b >= 0) {
            if (c >= 0) {
                return true;
            }
        }
    }
    return false;
}
```

Both examples contain three `if` statements. Under the simple count above, each method has `M = 4`. Yet `nestedChecks` has deeper nesting, typically requiring the reader to keep multiple conditions in mind. A **cognitive complexity** metric may score them differently by penalizing nesting depth.

Do not state a specific cognitive complexity number without specifying the tool's formula/version. **Cognitive complexity is a readability heuristic**, not an equivalent formula to `E - N + 2P`.

### Refactoring Still Requires Knowing Semantics

`independentChecks` and `nestedChecks` above return the same results for three `int` parameters with no side effects in conditions. However, if expressions are replaced by calls with side effects, automatically restructuring can change evaluation order or invocation counts. Do not assume "flattening nesting is always safe" without checking conditions, exceptions, and side effects.

## 8. Coupling, Cohesion, and Class Size

**Coupling** is how strongly a component depends on other components. **Cohesion** is how closely members within a component serve a coherent responsibility.

Example class:

```java
final class UtilityCenter {
    void exportCsv(...) { /* ... */ }
    void sendEmail(...) { /* ... */ }
    void resetPassword(...) { /* ... */ }
    void calculateTax(...) { /* ... */ }
}
```

This is a **sketch snippet** using `...`, not compilable Java. It illustrates a hypothetical class bundling unrelated responsibilities. That may represent a **Large Class / Low Cohesion smell**. A clean design might split it into `CsvExporter`, `EmailService`, `AccountSecurityService`, and `TaxCalculator` along responsibility and domain boundaries.

However, one cannot claim low cohesion from method names alone. A facade orchestrating multiple services can be a valid abstraction despite high dependency counts. To evaluate, check:
- Do methods operate on a shared, cohesive set of state?
- Does the component have one primary reason to change?
- Do dependency edges form cycles across packages/modules?
- Do tests require mocking or wiring an excessive number of dependencies?
- How many parts of the class do typical domain changes touch?

Metrics such as CBO (*Coupling Between Objects*), LCOM (*Lack of Cohesion of Methods*), and WMC (*Weighted Methods per Class*) have multiple definitions and implementations. **Comparing trends on the same tool is more meaningful than taking one number and labeling it "bad design."**

## 9. One Code Snippet Can Belong to Multiple Categories Simultaneously

Consider an intentionally flawed example:

```java
final class order_handler {
    int process_order(boolean authorized, int quantity) {
        if (authorized);                    // ① Empty if body
        {
            if (quantity > 0) {             // ② A processing branch
                System.out.println("Processed");
                return quantity;
            }
        }
        return 0;
    }
}
```

Suppose the **business contract** requires never processing an order when `authorized == false`.

| Observation | Primary classification | Explanation |
| --- | --- | --- |
| `if (authorized);` has an empty body | **Correctness defect candidate** with strong syntactic evidence | The subsequent block is not governed by `authorized`; if quantity is positive, an unauthorized caller still triggers processing |
| `order_handler` and `process_order` violate standard camelCase | **Convention violation**, if required by team | Not the direct cause of the authorization bug |
| Extra nested block after empty `if` | Potential **code smell** hurting readability | Misleads readers about condition scope |
| Two `if` statements create branches | **Metric**, e.g., M=3 under simple counting | The number does not prove bug severity |
| `println` here | Illustrative action | Does not itself represent real payment or an exploited vulnerability |

A concrete test demonstrates the flaw in the illustrative version:

```java
order_handler handler = new order_handler();
int result = handler.process_order(false, 2);
// result == 2: the method processed the unauthorized case
```

If "processing" in this example means printing the message and returning the quantity, this **violates the stated contract**. Do not extrapolate a `println` into claiming a live payment system was compromised.

Fixing intent to enforce authorization before processing:

```java
final class OrderHandler {
    int processOrder(boolean authorized, int quantity) {
        if (!authorized || quantity <= 0) {
            return 0;
        }
        System.out.println("Processed");
        return quantity;
    }
}
```

This fix involves two distinct changes:
1. **Correctness fix:** enforce the authorization guard prior to processing logic.
2. **Convention/structure cleanup:** clearer names and flow.

The fix **intentionally alters behavior** for inputs `authorized == false` and `quantity > 0`; it is a bug fix, not a semantics-preserving refactor. In a real application, add a regression test for the unauthorized case and verify sensitive side effects do not execute.

## 10. How Do Tools Detect Each Category?

The **detection mechanism** determines the kind of evidence obtained. Several possibilities:

| Mechanism | Available information | Suited for | Weaknesses to watch |
| --- | --- | --- | --- |
| **Text/token/formatter** | Characters, tokens, layout | Whitespace conventions, naming heuristics, comments | Lacks full semantic understanding |
| **AST pattern** | Structure of `if`, `try`, `catch`, expressions | Nesting smells; suspicious syntactic shapes | May lack types or paths |
| **Type/symbol resolution** | Static types, overloads, target declarations | API misuse, reference comparisons, context-aware naming | Does not know runtime values |
| **CFG / data-flow** | Branches, def–use, state at program points | NPE, resource misuse, unchecked values | Approximations can over- or under-report |
| **Alias/taint/interprocedural** | Heap, calls, source–sink paths | Security/data-flow risks, side effects | Needs framework/library models, resource-intensive |
| **Metric computation** | Node/edge/counting rules, size, dependencies | Complexity, LOC, coupling, duplication | Numbers are not directly bugs |

For instance, a rule catching **naming convention violations** may only need an AST to know whether a declaration is a class or method. A rule for "`String == String`" needs **type information** so it does not falsely flag all `==` operators. A rule for "possible null dereference" needs **data flow**; a rule for "feasible SQL injection" may also need **source–sink/aliasing** and API models.

Some tools **compile thresholds into warning rules** when a metric exceeds a limit: that is a **metric threshold**, not proof of a bug. Reading a rule's assigned category tag is only the first step; inspect the **detection logic and message**.

## 11. Severity, Confidence, and Priority: Three Distinct Axes

A dashboard may show "Critical," "High," "Major," or colored badges. Yet those labels reflect the **tool's or team's classification policy**, without guaranteeing equivalence across engines.

- **Severity / impact:** if the issue is real, how severe is its impact on security, data, operations, or correctness?
- **Confidence:** is analytical evidence strong enough to believe the finding is a real bug? Is there a witness, proof, or merely a heuristic?
- **Priority:** when should the team address it, factoring in likelihood, blast radius, workload, deadlines, and release risk?

Examples:

| Finding | Potential impact | Detection confidence | Sensible action |
| --- | --- | --- | --- |
| Source–sink path to concatenated SQL query | Potentially high if reaching a real API with attacker-controlled input | Depends on path/model completeness | Prioritize verifying and fixing if feasible |
| Semicolon after `if (authorized)` | Potentially high when breaking access control | High syntactically, requires verifying intent | Check contract and write tests |
| Naming outside team convention | Usually low at runtime | Very high relative to style rule | Autofix/formatter if safe |
| Complexity above threshold | Predicts maintenance difficulty, not direct failure | High numerically if formula matches | Review, test, refactor by risk |
| Duplicate code across two modules | Risk of unsynchronized edits | Depends on similarity and divergence reason | Consider unifying or accepting intentional duplication |

**High severity does not imply high confidence.** A tool may label an **unverified** security path as critical, while a style violation has near-100% certainty yet low impact.

Do not turn a ranking table into "every Critical is a true positive" or "every Info can be ignored."

## 12. Code Smells and Metrics Are Related, Not Identical

A smell may be flagged using a **numeric threshold**:

```text
Rule: Long Method
Condition: method length > chosen threshold
Output: "Review method responsibilities"
```

Yet the metric "method length = 94 nonblank lines" and the conclusion "the method has a Long Method smell" differ:

1. **Metric**: measurement output under a published definition.
2. **Threshold rule**: compares the measurement against an organization-chosen limit.
3. **Finding**: a "needs review" warning.
4. **Design judgment**: the reviewer decides whether splitting actually helps.

A method can be long because it handles many configuration cases linearly and is thoroughly tested. A class can have high coupling because it intentionally serves as a **composition root** or integration adapter. These cases do not by themselves prove poor design.

### Risk of Turning Thresholds into Targets

If a team mandates "every method must be under 30 lines," developers may split one method into ten meaningless helpers just to pass CI. This **lowers LOC per method** while making data flow harder to trace and increasing call depth.

Similarly, chasing "cyclomatic complexity must stay below 10" can push branches into callback tables or unnecessary abstractions. Lowering a local number does not guarantee a more understandable system.

Good thresholds serve as **review signals**, calibrated by code kind, defect history, churn, and real maintainability value—not sacred numbers enforced blindly everywhere.

## 13. When Does a Convention Violation Become a Correctness Issue?

There is no immutable wall between "style" and "correctness." The same rule can carry **different implications** depending on context.

Examples:

- **Missing braces around an `if` body:** often just convention; yet if someone later adds a second statement and misreads branch scope, a bug arises.
- **Suppressing compiler/annotation warnings without reason:** can hide a type or nullness issue; this is not mere formatting.
- **Swallowing an exception:** may appear as a logging convention, yet can discard rollback/cancellation signals.
- **Naming a field outside a serializer contract:** can break JSON binding, reflection, or persistence mapping relying on naming conventions; here the violation has runtime consequences.
- **Misleading variable names:** do not alter JVM semantics directly, yet can cause developers to implement the wrong contract.

Thus, when classifying a finding, ask:

1. Is there an **input/execution path** leading to unintended behavior?
2. Is there an **internal/external contract** depending on that convention?
3. Did the tool prove a bug or warn about conditions that make future bugs likely?
4. If we waive the finding, are we accepting **present runtime risk** or **maintenance debt**?

A "naming convention" finding can become a bug in name-driven frameworks, yet one must not assume every rename is a "bug fix."

## 14. Triage: Evidence Needed for Each Finding Type

Apply a consistent **initial triage** step, then branch into specialized resolution.

### For Correctness Defects

1. **Identify the property:** division by zero, nullness, business constraint, resource leak, or untrusted data reaching a sink?
2. **Trace the path:** inputs, CFG branches, assignments, aliases, calls, and exceptions.
3. **Check contracts:** does a precondition prevent the error path? Do callers/frameworks enforce it?
4. **Verify:** unit/integration test, concrete replay, or sound argument within the model scope.
5. **Prioritize by impact:** block release if a critical violation is confirmed or risk exceeds policy.

### For Code Smells

1. **Inspect actual responsibilities:** how many reasons does the class/method have to change?
2. **Assess testability:** must excessive dependencies be wired just to test core logic?
3. **Check change history:** does this area frequently produce defects, merge conflicts, or multi-file edits?
4. **Plan refactoring:** split responsibilities, revise data representation, or remove duplication when worthwhile.
5. **Protect behavior:** ensure regression tests first, then verify contracts were not accidentally altered.

### For Convention Violations

1. Have team standards been **agreed upon and applied** to this module?
2. Is this pure style or does it affect APIs/tooling?
3. Do formatters/quick fixes preserve semantics and integrations?
4. Can it be handled in bulk safely rather than reviewing each occurrence manually?

### For Metrics

1. What are the formula and reporting scope?
2. Is the threshold **advisory or a gate**?
3. Is the value anomalous relative to **that same module over time**?
4. Do corroborating signals—churn, hard tests, defect history, review feedback—support acting on it?
5. Does lowering the metric genuinely improve quality or merely "game" the threshold?

Never label a metric-config relaxation **"fixed"** when code quality did not change; nor label an accurate complexity measurement **"false positive"** simply because the team prefers not to refactor. The latter may be an **unsuitable threshold** or a **justified accepted finding**.

## 15. False Positives and False Negatives Apply Differently

For **correctness defects**, false positive has a clear meaning: the tool reports a bug that, under the verified scope and contract, **cannot occur**. False negative means a real defect exists yet the tool **fails to detect it**.

For **smells** and **style**, "false positive" is often used more loosely:

- A rule says "This name fails the regex" and the name truly fails it: the detection is **accurate per the rule**, even if the team holds an unencoded exception.
- A rule says "Method > 80 lines" and the count is accurate: not a calculation bug; the reviewer simply judges **no refactoring is needed**.
- A heuristic rule flags "Feature Envy" on what is intentionally a facade: it may be **inappropriate per design policy**, requiring explanation of design criteria.

Therefore, separate statuses:

| Status | Meaning |
| --- | --- |
| **Confirmed defect** | Evidence of behavior/contract violation |
| **Potential bug** | Hazardous path/pattern needing further verification |
| **False positive (behavioral)** | Runtime bug warning proven infeasible within verified scope |
| **Valid style violation** | Accurately violates an active convention |
| **Accepted exception** | Justified exception for style/smell, not a bug |
| **Metric threshold exceeded** | Number crossed attention limit; does not itself confirm a defect |
| **Needs investigation** | Insufficient evidence or unclear models/call paths |

Especially with security SAST, never treat every unreproduced finding as a false positive; fixtures, framework models, or test permissions may simply be missing. Keep status as **unverified** until sufficient evidence exists.

## 16. Rules in the IDE, Build, and CI Should Be Designed Differently

A Java quality setup usually combines multiple detection approaches:

- **Compiler and type checks:** reject syntactically or semantically invalid language constructs.
- **Formatters and style linters:** keep conventions uniform automatically.
- **AST/type-aware bug patterns:** catch suspicious Java/API usage.
- **Deeper data-flow/SAST:** identify runtime, security, nullness, resource, and source–sink risks.
- **Metric dashboards:** track complexity, duplication, coupling, and trends.

Tools such as **Checkstyle**, **PMD**, **Error Prone**, **SpotBugs**, and deeper SAST engines differ in code representations and capabilities. Never infer "tool A only checks style" or "tool B proves all nullness" from names or broad summaries. Inspect **rules, versions, classpath, scanned modules, and model limits**.

### Sample Quality Gate Policy

| Finding category | In IDE | In build/CI | Notes |
| --- | --- | --- | --- |
| Compile and mandatory type errors | Shown immediately | **Fail** | Cannot ship valid artifacts when the compiler rejects code |
| High-confidence bug patterns | Highlight + explanation | May fail for selected/triaged rules | Watch for contract-based exceptions |
| High-risk security findings | Warning and path trace | Priority review; may gate by risk policy | Do not substitute severity for full verification |
| Pure style | Formatter/autofix | Fail or auto-format if team agreed | Avoid large formatting diffs masking logic changes |
| Code smells | Review hint | Warn, backlog/refactor on new changes | Do not necessarily block every legacy commit |
| Metrics exceeding threshold | Show number and hotspots | Report trends; selective gate if justified | Do not call numbers "confirmed bugs" |

This is a **classification suggestion**, not a mandatory config or default description of any product.

### New-Code Policy and Baselines

Large projects often carry legacy findings. Turning on "fail everything" immediately can keep CI perpetually red without driving prioritized fixes.

A sensible policy often:
- Records a **baseline** of existing warnings.
- Prevents **new high-impact defects** in changed code, with transparent review/exception mechanisms.
- Enforces formatting/style on new and touched code.
- Monitors metric trends by module and high-churn areas.
- Schedules test-backed refactoring for accumulated design debt.

A baseline does not "erase" bugs. It helps manage legacy debt while keeping new code cleaner.

## 17. A Good Quality Gate Avoids Two Extremes

### Extreme 1: Every Finding Fails CI

If every style, smell, and metric warning blocks builds just like an authorization bug, teams fall into counterproductive habits:
- Mass-suppressing warnings just to turn CI green.
- Spending time gaming metric numbers rather than fixing real bugs.
- Splitting code into hard-to-read helpers solely to dip under a threshold.
- Developing alert fatigue where critical issues drown in dashboard noise.

### Extreme 2: Caring Only About Reproduced Bugs

Ignoring every finding that lacks a reproducing test sacrifices the value of **conservative static analysis**, which can reveal security paths or rare states difficult to trigger in tests.

A balanced policy:
1. Classifies the **nature of each finding**.
2. Assigns **impact** and **confidence** separately.
3. Sets **gate conditions** by risk, not dashboard color.
4. Documents **rationale** when accepting exceptions.
5. Audits major rule-engine or baseline changes to avoid introducing new false negatives.

## 18. Recording Results and Evidence So Others Can Verify

A sample triage record:

```text
Finding:
  id: JAVA-EXAMPLE-001
  rule: empty-if-body
  category: candidate-correctness-defect
  source: OrderHandler.processOrder
  location: IfStatement with EmptyStatement as body

Evidence:
  syntax: if (authorized);  // block after is unconditional
  contract: do not process unauthorized orders
  test input: authorized=false, quantity=2
  observed behavior (in example): method returns 2

Disposition:
  confirmed defect under declared contract
  change: remove empty-body mistake; enforce authorization guard
  regression test: assert unauthorized is not processed

Separate findings:
  naming conventions: class/method name
  structural smell: unnecessary nested block
  metric: branch count according to the selected counting rule
```

The ID, location, and output above are an **illustrative example**, not the result of an actual scan. The record intentionally stores separately:
- **Tool-generated warning**.
- **Code/path/test evidence**.
- **Contract serving as the basis for judgment**.
- **Team decision**.
- **Related style/smell/metric findings kept distinct from the bug**.

If only a "High" label and "Fixed" status are saved, future engineers cannot tell whether the team fixed a behavioral bug, changed a formatter, or lowered a metric threshold.

## 19. Exercises: Classifying, Explaining, and Deciding Actions

### Exercise 1 — Classifying Four Findings

A tool outputs:

```text
A. Possible NullPointerException at customer.name.length()
B. Class OrderService has 60 methods
C. Field order_id violates configured lowerCamelCase convention
D. Cyclomatic complexity of process() is 14
```

Assign the best-fitting category to each finding. For finding A, what information is needed before confirming it as a bug?

### Exercise 2 — Contracts Change Conclusions

```java
static int sizeOf(String text) {
    return text.length();
}
```

If the API accepts only `text != null`, is this definitely a bug? What if the API specifies `null` must return `0`?

### Exercise 3 — A Smell That Is Not a Bug

Class `ReportCoordinator` calls five different services to generate a report. Can we conclude it is a God Class solely from having five dependencies? State at least two design pieces of evidence to inspect.

### Exercise 4 — Cyclomatic Measurement

```java
static int classify(int x) {
    if (x < 0) {
        return -1;
    }
    if (x == 0) {
        return 0;
    }
    return 1;
}
```

Under the convention **1 + number of binary `if`s**, compute cyclomatic complexity. What does that number prove, and what does it **not** prove?

### Exercise 5 — Two Ways of Writing the Same Behavior

Compare `independentChecks` and `nestedChecks` in Section 7. Why can both methods share the same simple cyclomatic complexity score yet differ in reading difficulty?

### Exercise 6 — Real Bug or Style?

```java
static int authorize(boolean allowed, int amount) {
    if (allowed);
    {
        return amount;
    }
}
```

If the contract is "do not return the amount when `allowed == false`," classify the finding. Without that contract, what can a tool still verify from syntax?

### Exercise 7 — Security Triage

An analyzer reports SQL injection due to a call `Statement.executeQuery(sql)`. However, `sql` is assigned the constant `"SELECT 1"` with no other writes or aliases. What can be concluded about the warning within that scope? What could change the conclusion?

### Exercise 8 — Choosing a CI Policy

A legacy project has 200 naming warnings and 4 new NPE warnings with paths. Should all 204 warnings be treated identically to block releases? Propose a prioritization and baseline approach.

### Exercise 9 — Thresholds Are Not the Goal

A 120-line method is split into ten 12-line helpers, yet the overall flow becomes harder to follow. Which metric dropped? Why can we not conclude quality definitely improved?

### Exercise 10 — Evaluating Different Tools

Tool A reports `complexity = 11`, while Tool B reports `complexity = 14` for the same method. Does this prove one tool is wrong? Which factors should be compared?

### Suggested Solutions

1. A: **correctness defect** candidate; needs nullness, CFG, caller/preconditions, and execution paths. B: possible Large Class **code smell**; 60 is a size measurement. C: **convention violation**. D: complexity **metric**; with a threshold, adds a review finding.
2. Not necessarily an implementation bug if callers must guarantee non-null; explicit guards can still help. If the contract permits null and requires returning 0, the method violates it because `sizeOf(null)` throws NPE.
3. Not yet. A coordinator/facade may be sound. Check actual responsibilities, independent changeability, shared state cohesion, change history, and testability.
4. There are 2 `if`s, so `M = 3` under the stated counting rule. The number describes branch structure; it does not prove three bugs exist or that all inputs are tested.
5. Both methods have three `if`s, yielding the same simple score. The nested version stacks multiple conditions, making it harder to read; cognitive complexity distinguishes them.
6. Under the stated contract, the empty `if` body causes the method to return `amount` regardless of `allowed`: a **correctness defect**. Without knowing the contract, the tool still confirms **empty `if`-body syntax**, yet cannot infer intent alone.
7. If the query is truly fixed and data flow cannot modify it, a SQL injection report based solely on `executeQuery` is a false positive in the verified scope. Check whether aliases, callbacks, frameworks, input sources, or summaries were missed.
8. Do not equate them. Prioritize verifying/fixing the 4 new NPE warnings by impact; baseline legacy naming warnings and enforce conventions on new code with formatter support. Block releases only on justified quality-gate criteria.
9. **LOC per method** dropped, potentially clearing a Long Method threshold; yet overall complexity, call depth, and flow comprehension may have worsened.
10. Does not prove either wrong. Compare CFG definitions, handling of `&&`/`||`, `switch`, `catch`, ternary operators, exceptions, generated code, and tool versions/configs.

**Takeaway:** **Correctness defects** ask whether the program violates behavior or contracts; **code smells** suggest maintainability concerns; **convention violations** check against team standards; **design metrics** quantify structure to monitor and prioritize reviews. One line of code can touch multiple categories, yet **warnings, numbers, hazards, and confirmed bugs are not the same thing**. When integrating Java static analysis into the IDE, build, or CI, read the **rule category, evidence, severity, confidence, scope, and thresholds**, then decide on behavioral fixes, refactoring, formatting, or monitoring with clear justification.
