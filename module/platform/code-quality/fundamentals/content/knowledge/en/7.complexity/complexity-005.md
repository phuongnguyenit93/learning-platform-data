# Nesting Depth, Implicit Dependencies, and Overlapping Conditions

## 1. Why Do These Three Factors Make Source Code Hard to Understand and Change?

A method may be only a few dozen lines long and still be very hard to maintain. Readers must hold multiple layers of `if` statements in mind, deduce which conditions can be true together, and track down where a configuration variable or global state comes from. When editing one branch, they cannot be sure whether another branch is affected. When an incident occurs, operators also struggle to explain why the system chose a specific result.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to **understand the attributes that determine whether source code is reliable, understandable, and modifiable**. This lesson in the **Complexity** chapter examines three sources that increase reasoning burden:

1. **Nesting depth:** the number of control levels a reader must keep track of at a given point in the code.
2. **Implicit dependencies:** data, configuration, resources, or runtime conditions that affect the outcome yet are not visible in the contract or call path.
3. **Overlapping conditions:** multiple conditions that can hold simultaneously, intersect, or shadow one another, where evaluation order changes behavior.

These three factors often appear together. A deep conditional chain easily hides assumptions, while an implicit dependency makes each condition harder to verify. The goal when improving code is to **reduce how much information must be held in mind to understand behavior**, while faithfully protecting business rules.

After this lesson, you will be able to recognize these symptoms, distinguish essential complexity from implementation complexity, and improve Java code using guard clauses, decision tables, clear data types, dependency boundaries, and edge-case tests.

## 2. Complexity Has Multiple Dimensions, Not Just Line Count

**Logical complexity** relates to execution paths and condition combinations. **Cognitive complexity** relates to the effort a reader spends understanding the flow. **Dependency complexity** relates to relationships and ripple effects across components. They are related, not identical.

| Perspective | Common signs | Why does it matter? |
| --- | --- | --- |
| Control flow | Many `if`, `else`, `switch`, loops, `catch` blocks | Many paths must be reasoned about and tested |
| Nesting depth | `if` inside `if`, loops inside branches, error handling inside loops | Readers must remember conditions of enclosing blocks |
| Conditional expressions | Combining `&&`, `||`, `!` across multiple precedence levels | Hard to tell which dataset enters which branch |
| Dependencies | Functions reading global variables, clocks, environment, DB, or hidden state | Hard to reproduce outcomes, test in isolation, and predict impact |
| State | Multiple boolean flags combining into different states | Easy for meaningless or unhandled combinations to emerge |
| Side effects | A single function validates, writes, and sends notifications | Unclear what completed when an error occurs mid-way |

**Cyclomatic complexity** typically relates to the number of linearly independent paths in a control-flow graph; **cognitive complexity** is a different assessment focusing on difficulty caused by control-flow breaks and nesting. Tools use specific calculation rules, so do not treat the two metrics as the same quantity. A low-branch function depending on an unexpectedly changing global variable can still be hard to understand despite a low cyclomatic score.

Do not confuse **essential complexity** with **implementation complexity**. A tax calculation rule with many legal exceptions may genuinely require many cases; renaming functions will not make those cases vanish. However, writing that rule as deeply nested blocks without a condition table and with hidden configurations adds unnecessary complexity.

## 3. Nesting Depth: Readers Must Remember Too Many Conditions

### 3.1. Why Are Deeply Nested `if` Statements Hard to Follow?

Consider a hypothetical order-processing rule: allow shipping preparation only if the order is **not cancelled**, **not held for fraud review**, **paid**, and **has inventory reserved**. At the same time, the system must return a specific reason when it cannot proceed yet.

```java
Decision decide(Order order) {
    if (order != null) {
        if (!order.cancelled()) {
            if (!order.fraudHold()) {
                if (order.paid()) {
                    if (order.stockReserved()) {
                        return Decision.READY;
                    } else {
                        return Decision.WAITING_STOCK;
                    }
                } else {
                    return Decision.WAITING_PAYMENT;
                }
            } else {
                return Decision.MANUAL_REVIEW;
            }
        } else {
            return Decision.CANCELED;
        }
    }
    throw new IllegalArgumentException("order must not be null");
}
```

This snippet expresses the rule, yet whenever reading the deepest part, the reader must remember every enclosing condition. Adding a new condition like `addressVerified` bloats indentation and `else` branches further. Moving one branch also risks changing the priority order of rejection reasons.

**Nesting is not inherently wrong.** A loop over order lines with a boundary check inside is often reasonable. The problem arises when depth adds no proportional clarity and makes reasoning about each path costly.

### 3.2. Using Guard Clauses for Early-Exit Cases

A **guard clause** checks a condition at the start of a function or right before the guarded block, exiting the current execution path if the condition is not satisfied. Applying this to the rule above:

```java
Decision decide(Order order) {
    if (order == null) {
        throw new IllegalArgumentException("order must not be null");
    }
    if (order.cancelled()) {
        return Decision.CANCELED;
    }
    if (order.fraudHold()) {
        return Decision.MANUAL_REVIEW;
    }
    if (!order.paid()) {
        return Decision.WAITING_PAYMENT;
    }
    if (!order.stockReserved()) {
        return Decision.WAITING_STOCK;
    }
    return Decision.READY;
}
```

Each check carries a single clear meaning. Upon reaching `return READY`, the reader can conclude all prior blocking cases have been excluded. Body depth no longer grows with the number of conditions.

A crucial requirement for safe refactoring is **preserving priority order and behavior**. In this example, if an order is both cancelled and on fraud hold, the result remains `CANCELED` because that condition is evaluated first. This ordering is a business decision of the example, not a universal law for all systems.

### 3.3. When Guard Clauses May Not Fit

- Steps requiring rollback or resource closing could be skipped if a `return` is misplaced. Use `try-with-resources`, `finally`, or proper transaction boundaries rather than relying on cleanup code at the end of a method.
- If multiple exit points produce different side effects, flow can become harder to control. In that case, separate **making the decision** from **executing the decision**.
- An algorithm with a naturally tree-like structure, such as syntax-tree traversal, may naturally need nesting or recursion; flattening every branch is not always more readable.
- Splitting a function into generically named helpers like `handlePart1()` and `handlePart2()` only turns reasoning load into file jumping.

The goal of guard clauses is to make the **main path and exclusion conditions clear**, not to chase an indentation target at all costs.

## 4. Overlapping Conditions: When Multiple Branches Hold at Once

### 4.1. `if`, `else if`, and Independent `if`s Express Different Contracts

```java
if (score >= 80) {
    category = "HIGH";
} else if (score >= 60) {
    category = "MEDIUM";
} else {
    category = "LOW";
}
```

Here, `score >= 80` **also satisfies** `score >= 60`. Because of `else if`, only the first matching branch runs. Ordering from highest threshold to lowest is part of the contract. Reversing the order would prevent `HIGH` from ever being chosen for scores of 80 or above.

If written as independent `if` statements, multiple branches can execute and overwrite the result:

```java
if (score >= 80) {
    category = "HIGH";
}
if (score >= 60) {
    category = "MEDIUM"; // Overwrites HIGH when score >= 80.
}
```

Not all overlapping conditions are wrong: independent `if`s are right when you truly want **multiple concurrent actions**. Determine whether this is *mutually exclusive classification*, *independent tasks*, or *precedence rules* before choosing the construct.

### 4.2. Shadowed Conditions and Unreachable Branches

```java
if (amount > 100) {
    return FeeBand.HIGH;
} else if (amount > 200) {
    return FeeBand.VERY_HIGH; // Unreachable.
}
```

Every value above 200 is already above 100, so the second branch can never run. Having multiple `else if` branches does not guarantee intervals are handled correctly. To classify by thresholds 100 and 200, check the higher threshold first and clearly define boundary equality.

### 4.3. Multiple Boolean Flags Create State Combinations

Suppose an order has four boolean attributes: `cancelled`, `fraudHold`, `paid`, and `stockReserved`. Combinatorially, four independent flags yield up to \(2^4 = 16\) combinations, though not every combination is meaningful or requires distinct handling.

For example, an order might simultaneously be cancelled and flagged for fraud risk. If one branch returns `CANCELED` and another returns `MANUAL_REVIEW`, precedence must be explicitly defined. If certain states are **invalid**—for example, business data forbids a cancelled order from transitioning further—protect that invariant rather than using arbitrary `if` ordering to mask bad data.

### 4.4. Decision Tables Clarify Priority Order

For the fulfillment rule in Section 3, we can construct a decision table. The symbol `—` means that value does not affect the row's outcome **because higher-priority conditions have already decided it**.

| Priority | Cancelled | Fraud hold | Paid | Stock reserved | Result |
| --- | --- | --- | --- | --- | --- |
| 1 | Yes | — | — | — | `CANCELED` |
| 2 | No | Yes | — | — | `MANUAL_REVIEW` |
| 3 | No | No | No | — | `WAITING_PAYMENT` |
| 4 | No | No | Yes | No | `WAITING_STOCK` |
| 5 | No | No | Yes | Yes | `READY` |

The table exposes the **intentional overlap** of conditions: rows are ordered, and each row is evaluated only after excluding preceding rows. It also guides writing tests where pairs of conditions hold simultaneously, such as `cancelled=true` and `fraudHold=true`. For higher-dimensional rules, a decision table or truth table helps catch gaps and contradictions before writing code.

### 4.5. Long Boolean Expressions Usually Need Naming or Rule Separation

```java
// Hard to explain during review:
if ((paid && reserved || managerOverride) && !fraudHold && !cancelled) {
    // ...
}
```

Under Java operator precedence, `&&` binds tighter than `||`, so the condition above equals `((paid && reserved) || managerOverride) && !fraudHold && !cancelled`. Does `managerOverride` allow bypassing both payment and stock reservation, or only one specific check? Without confirming the business rule, **you cannot assert** this grouping is right.

You can name confirmed clauses:

```java
boolean normalRequirementsMet = paid && reserved;
boolean isBlocked = fraudHold || cancelled;
boolean canProceed = (normalRequirementsMet || managerOverride) && !isBlocked;
```

Naming aids discussion, though it does not by itself settle what `managerOverride` is allowed to bypass. When policies have many cases and change frequently, a status enum, domain result type, or well-tested policy object can fit better than an overly long boolean expression.

Additionally, Java uses **short-circuit evaluation** for `&&` and `||`: the right-hand side may not execute. Do not rely on side effects inside a condition if skipping the right-hand side alters data or critical logging.

## 5. Complete Java Example: Flattening Flow While Preserving Decision Order

A Java 17+ implementation can express the confirmed rules with concrete data types. Place the following in `OrderFulfillmentPolicy.java` in a real project:

```java
import java.util.Objects;

public final class OrderFulfillmentPolicy {
    private OrderFulfillmentPolicy() {}

    public record Order(
            boolean cancelled,
            boolean fraudHold,
            boolean paid,
            boolean stockReserved) {}

    public enum Decision {
        CANCELED,
        MANUAL_REVIEW,
        WAITING_PAYMENT,
        WAITING_STOCK,
        READY
    }

    /**
     * Priority order: cancelled > fraud review > payment > stock.
     * Function only makes a decision; it does not write to DB or emit events.
     */
    public static Decision decide(Order order) {
        Objects.requireNonNull(order, "order");

        if (order.cancelled()) {
            return Decision.CANCELED;
        }
        if (order.fraudHold()) {
            return Decision.MANUAL_REVIEW;
        }
        if (!order.paid()) {
            return Decision.WAITING_PAYMENT;
        }
        if (!order.stockReserved()) {
            return Decision.WAITING_STOCK;
        }
        return Decision.READY;
    }
}
```

This class brings three concrete benefits:

- **Low nesting depth:** all conditions sit at the same level, and the completion path at the bottom is easy to spot.
- **Intentional overlap behavior:** priority order appears in both code and decision table; `cancelled` exits before `fraudHold`.
- **Few implicit dependencies:** `decide` needs only the supplied `Order` object, reading no clock, database, global variable, or configuration to compute its result.

This is a hypothetical policy for learning purposes. A real application must also verify `Order` reflects the latest state, protect business invariants, and manage transactions when acting on the decision. **A pure function returning `READY` does not by itself guarantee safe shipping under concurrency.**

### 5.1. Testing Priority Order and Boundary Conditions

The following JUnit 5 tests illustrate how to protect the contract rather than testing only the happy path:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderFulfillmentPolicyTest {
    @Test
    void canceledTakesPriorityOverFraudHoldAndPayment() {
        var order = new OrderFulfillmentPolicy.Order(true, true, false, false);

        assertEquals(OrderFulfillmentPolicy.Decision.CANCELED,
                OrderFulfillmentPolicy.decide(order));
    }

    @Test
    void fraudHoldTakesPriorityOverMissingPayment() {
        var order = new OrderFulfillmentPolicy.Order(false, true, false, false);

        assertEquals(OrderFulfillmentPolicy.Decision.MANUAL_REVIEW,
                OrderFulfillmentPolicy.decide(order));
    }

    @Test
    void unpaidOrderWaitsForPaymentEvenWhenStockIsNotReserved() {
        var order = new OrderFulfillmentPolicy.Order(false, false, false, false);

        assertEquals(OrderFulfillmentPolicy.Decision.WAITING_PAYMENT,
                OrderFulfillmentPolicy.decide(order));
    }

    @Test
    void paidOrderWithoutStockWaitsForStock() {
        var order = new OrderFulfillmentPolicy.Order(false, false, true, false);

        assertEquals(OrderFulfillmentPolicy.Decision.WAITING_STOCK,
                OrderFulfillmentPolicy.decide(order));
    }

    @Test
    void eligibleOrderIsReady() {
        var order = new OrderFulfillmentPolicy.Order(false, false, true, true);

        assertEquals(OrderFulfillmentPolicy.Decision.READY,
                OrderFulfillmentPolicy.decide(order));
    }
}
```

Notably, the first two tests have **two overlapping conditions simultaneously true** to verify priority. If someone accidentally swaps guard clause order, the tests detect the change. The remaining tests protect the ordering of missing payment versus missing stock. In a real system, add `null` tests, data-invariant tests, and integration tests for state updates if the policy participates in a transaction.

## 6. Implicit Dependencies: Function Inputs Do Not Reflect Everything Affecting the Outcome

A function that appears to take only `expiresAt` while calling `Instant.now()` inside will produce different results over real time. A class using a mutable singleton may return outcomes depending on test execution order. A method calling a database or reading an environment variable unannounced in its signature is hard to use, test, and operate safely.

### 6.1. Commonly Hidden Dependencies

| Dependency | Symptoms | Risks | How to make explicit |
| --- | --- | --- | --- |
| System clock | `System.currentTimeMillis()`, `Instant.now()` inside logic | Time-dependent tests; hard to simulate exact deadline | Pass `Clock` or `Instant` at the boundary |
| Default timezone, locale | `ZoneId.systemDefault()`, string/number formatting without locale | Results differ across runtime environments | Choose timezone or locale per business contract |
| Env vars / hidden config | `System.getenv()` called deep in a function | Unclear which config affects behavior | Load and validate config at boundary, pass config object |
| Global state | Mutable `static` fields, stateful singletons | Tests interfere with each other, race conditions | Reduce shared state, manage lifecycle explicitly |
| Database / network | Business logic directly calls repositories or clients everywhere | Slow tests, results tied to infrastructure | Separate I/O boundaries, declare dependencies via constructor |
| Implicit transaction | Function assumes caller already opened a transaction | Updates may cease to be atomic | Clarify transaction contract at the responsible layer |
| Prior call order | Function only works after `initialize()` or `load()` | Easy to break when called out of order | Represent valid state via types or contracted APIs |
| Thread context | `ThreadLocal`, security context, request scope | Function behaves differently across threads | Make context boundary explicit and pass needed data |

Not every dependency must become a parameter on every function. An application still needs logging, transactions, DI frameworks, and shared configuration. What matters is that **readers know where they enter, what they affect, and at which boundary they are managed**.

### 6.2. Avoid Calling the Clock Directly Inside Testable Rules

Original example:

```java
boolean isExpired(Instant expiresAt) {
    return !Instant.now().isBefore(expiresAt);
}
```

Results can change between two runs with the same `expiresAt`. Right at the expiration boundary, tests become flaky because `now` is uncontrolled.

Inject the dependency via constructor and express the rule in a Java 17+ class:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ExpirationPolicy {
    private final Clock clock;

    public ExpirationPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    public boolean isExpired(Instant expiresAt) {
        Objects.requireNonNull(expiresAt, "expiresAt");
        return !clock.instant().isBefore(expiresAt);
    }
}
```

In production, callers can construct `new ExpirationPolicy(Clock.systemUTC())`. In tests:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationPolicyTest {
    @Test
    void expiresAtExactDeadline() {
        Instant deadline = Instant.parse("2026-11-16T08:00:00Z");
        Clock frozenClock = Clock.fixed(deadline, ZoneOffset.UTC);
        ExpirationPolicy policy = new ExpirationPolicy(frozenClock);

        assertTrue(policy.isExpired(deadline));
    }

    @Test
    void doesNotExpireBeforeDeadline() {
        Instant deadline = Instant.parse("2026-11-16T08:00:00Z");
        Clock frozenClock = Clock.fixed(
                Instant.parse("2026-11-16T07:59:59Z"), ZoneOffset.UTC);

        assertFalse(new ExpirationPolicy(frozenClock).isExpired(deadline));
    }
}
```

Here, complexity does not disappear completely: the class still has a `Clock` dependency. Yet the dependency becomes **visible, controllable, and deterministically testable**. Whether to pass `Clock` to the constructor or pass `Instant now` as a parameter depends on policy reuse and architecture; both can work well.

### 6.3. Hidden Dependencies Also Affect Operations

If a function depends on the server's default timezone, identical requests may return different results after deploying to a new region. If logic reads a feature flag from a mutable singleton with no config version trace, operators struggle to explain why two nodes return different results. For external dependencies, define timeouts, error classification, retry counts, observability, and idempotency when operations have side effects.

Hiding these details from a public API can be an intentional design choice. However, the module boundary must clearly document **where configuration loads, where I/O runs, where transactions are managed, and how decisions are logged** so the system stays diagnosable in production.

## 7. Three Sources of Complexity Can Amplify Each Other

Consider a hypothetical function checking refund eligibility:

```java
boolean canRefund(Order order) {
    if (order != null) {
        if (ConfigManager.current().refundEnabled()) {
            if (order.paid() && !order.refunded()
                    || order.managerOverride()) {
                if (Instant.now().isBefore(order.refundDeadline())) {
                    return true;
                }
            }
        }
    }
    return false;
}
```

This snippet intentionally illustrates several problems at once:

- **Nesting:** four check levels obscure which conditions are mandatory to return `true`.
- **Implicit dependencies:** `ConfigManager.current()` and `Instant.now()` cause outcomes to vary with external state; tests cannot control them without substitution hooks.
- **Overlapping conditions:** because `&&` binds tighter than `||`, `managerOverride` bypasses both `paid` and `!refunded`. If the intent was only to bypass `paid`, the expression is already wrong.
- **Collapsed behavior:** `false` could mean missing order, disabled feature, already refunded, or past deadline; callers cannot distinguish why.

You cannot fix this safely with a single mechanical pass to guard clauses. First ask **which conditions `managerOverride` is allowed to bypass**, whether `refunded` may ever be bypassed, and what UTC cutoff defines the deadline. Only after confirming the contract can you choose the right expression, clause names, result type, and dependency injection approach.

The diagram below shows why these factors make changes harder:

```mermaid
flowchart TD
    A[Business rules have many cases] --> B[Conditions can overlap]
    C[Clock and config are hard to control] --> D[Execution paths depend on environment]
    B --> E[Deeply nested branches and poor observability]
    D --> E
    E --> F[Hard to determine impact scope when editing]
    F --> G[Tests miss cases and regressions go unnoticed]
```

When improving, address each source of complexity: **rewrite rules in domain terms**, **make dependencies explicit**, and then **reduce nesting** while verifying behavior. Practical order may vary depending on which aspect carries the greatest risk.

## 8. Safe Refactoring Workflow for Code with Many Branches and Dependencies

### Step 1 — State the Current Contract Clearly

List inputs, outputs, exceptions, side effects, and all environment-dependent conditions. In particular, identify cases where **multiple conditions hold at once**. If current behavior is unclear or potentially buggy, separate two goals: *preserving behavior during restructuring* versus *fixing a business rule*. Mixing both makes reviews struggle to distinguish regressions from intentional changes.

### Step 2 — Draw a Decision Table or Enumerate States

With four boolean flags, you do not necessarily need 16 separate tests if multiple combinations share behavior due to priority; however, you must explain **why** cases are grouped. Document edge cases and intersecting conditions. If a combination of values must not exist, add validation or invariants instead of silently processing bad data as normal.

### Step 3 — Lock Down Preserved Behavior with Tests

Write unit tests for pure rules, regression tests for historical bugs, and integration tests for database or network effects. For time dependencies, use a fixed clock; for configuration, pass explicit values; for concurrency, add contention tests or storage-boundary tests. **A test merely asserting `return true` cannot prove an external transaction completed.**

### Step 4 — Make Dependencies and Inputs Explicit

Move `System.getenv`, `Instant.now`, global state reads, or network clients to controllable locations. Use constructor injection, methods accepting explicit data, or narrowly scoped context objects. Avoid creating a giant `Context` holding every service if that merely hides dependencies under a generic name.

### Step 5 — Reduce Nesting Meaningfully

Apply guard clauses for exclusion conditions, name long clauses, and separate pure calculation from side-effect execution. Do not extract every `if` into a method; extract only when the new name conveys a distinct rule or responsibility.

### Step 6 — Check Compatibility, Rollout, and Observability

Renaming public APIs, changing error ordering, or altering return types can break existing callers even when new code reads better. Verify contracts, prepare migration paths, monitor relevant metrics, and plan rollback if running in production. After changes, track key business outcomes to spot misordered conditions.

```mermaid
flowchart TD
    A[Inspect code and list dependencies] --> B[Write decision table and invariants]
    B --> C[Write tests for main paths and overlapping conditions]
    C --> D[Make clock, config, and state sources explicit]
    D --> E[Reduce nesting or extract meaningful rules]
    E --> F[Run tests and verify contract]
    F --> G{Matches committed behavior?}
    G -->|Yes| H[Review changes and monitor after release]
    G -->|No| I[Fix discrepancies and re-verify]
    I --> F
```

## 9. Measuring Complexity: Useful Signals That Do Not Decide Alone

Metrics such as nesting depth, cyclomatic complexity, cognitive complexity, parameter count, function length, and dependency count help **locate where to read closely**. However, they are review aids, not proof that a function is right or wrong.

| Metric or observation | Helps detect | What it does not prove |
| --- | --- | --- |
| Nesting depth | Paths forcing readers to hold many conditions in mind | That every deep structure is wrong or must be flattened |
| Cyclomatic complexity | Linearly independent paths related to control flow | That all condition combinations are adequately tested |
| Cognitive complexity | Measures cognitive load under a specific tool's rules | That all readers perceive reading difficulty identically |
| Dependency count | Degree of coupling across classes and services | That every dependency is unnecessary or needs constructor injection |
| Boolean flag count | Potential for many state combinations | That every combination is valid or needs its own test |
| Edit frequency in same area | Hotspots prone to regressions | That the root cause is line count or branch count |

A table-driven decision function with many clear business cases can have high cyclomatic complexity yet still be easy to review compared to a short function reading hidden configs. Conversely, a low score cannot save a wrongly grouped condition that causes the app to skip a safety check.

When a tool warns a metric exceeds a threshold, inspect **overlapping conditions, dependencies, and tests** before choosing a refactoring. Avoid optimizing scores by slicing one function into pieces named `partA` and `partB` without lowering domain comprehension effort.

## 10. Common Trade-offs and Mistakes

| Improvement technique | Benefit | Risk if applied mechanically |
| --- | --- | --- |
| Guard clauses | Lower nesting, clear main path | Altered priority order; skipped cleanup steps |
| Extract method | Names rules, enables reuse and testing | Readers must jump across too many tiny functions |
| Combine conditions with `&&` and `||` | Concise code | Obscures precedence, semantics, and short-circuiting |
| Decision tables | Exposes overlapping and missing cases | Tables go stale if not tied to tests and contracts |
| Typed enums/states | Reduces ambiguous boolean combinations | Can be overkill for a genuinely binary flag |
| Constructor injection | Makes dependencies visible, testable, replaceable | Bloated constructors may signal too many responsibilities |
| Separate pure logic from I/O | Fast tests and better predictability | Still need integration tests for transactions and real side effects |
| Rule engines | Can manage volatile rules | Adds another language and operational layer; often harder to debug than code |

Warning signs to avoid in particular:

- **“Refactoring” while changing business logic:** turning `&&` into `||` because it looks shorter without confirming precedence rules.
- **Disguising dependencies:** replacing `ConfigManager.current()` with `context.getConfig()` when `context` is still a mutable singleton holding everything, failing to clarify data sources.
- **Hiding side effects behind check names:** an `isAllowed()` method that logs transactions, mutates the database, or calls side-effecting APIs.
- **Pruning branches with defaults:** catching every `Exception` and returning `false`, misreporting infrastructure failures as business rejections.
- **Replacing one messy boolean with several:** flag count rises without a state model or invariant controlling combinations.
- **Missing boundary definitions:** using `>` instead of `>=` without agreeing on exact deadline or threshold behavior.

Good changes should reduce **how hard the code is to explain**. A reviewer should be able to say aloud: “If the order is cancelled, stop; otherwise check fraud risk first; then require payment and stock; when all conditions hold, it is ready.” If the rule still cannot be stated after refactoring, the problem may lie in unclear business requirements or an unsuitable state model.

## 11. Scenario Exercises and Self-Assessment Questions

### Exercise 1 — Identify Precedence Shadowing

Given the code:

```java
if (age >= 18) {
    return "ADULT";
} else if (age >= 65) {
    return "SENIOR";
}
return "MINOR";
```

Identify which branch is unreachable, rewrite with proper thresholds, and test at ages `17`, `18`, `64`, and `65`. Explain why merely changing `else if` to `if` can produce two overlapping outcomes if the method writes data instead of returning immediately.

### Exercise 2 — Modeling Overlapping Conditions

An order qualifies for free standard shipping if the customer is a priority member **or** meets the value threshold. However, express delivery always adds a surcharge and some regions do not support express delivery. Clearly define whether “free shipping” waives the express surcharge, then build a decision table for overlapping cases before choosing `if` structures or a policy class.

### Exercise 3 — Finding Implicit Dependencies

A unit test checking deadlines occasionally fails on CI yet always passes on the author's machine. The function uses `LocalDateTime.now()` and `ZoneId.systemDefault()`. List the environmental factors involved, pick time/timezone types matching the contract, and propose how to test with a fixed clock.

### Exercise 4 — Refactoring Live Production Code

A refund handler has three nested `if` levels, reads `System.getenv("REFUND_ENABLED")`, queries a database, and sends a request to a payment gateway, returning only a `boolean` to its caller. Describe how to separate business rules from I/O, what outcomes should be represented (including unknown state after timeout), observability hooks, and integration tests to prevent duplicate refunds.

### Exercise 5 — Metrics vs. Semantics

Two functions have equal cyclomatic complexity. Function A is a short classification table with completely explicit inputs; Function B reads multiple global states and includes a condition with multiple negations. Explain why you cannot conclude both functions are equally readable from the metric alone, and state what additional evidence you would inspect.

### Quick Review Questions

1. At the deepest branch, how many enclosing conditions must the reader remember?
2. Are any branches unreachable or valid only due to `else if` ordering?
3. When two conditions hold together, is the priority outcome defined and tested?
4. Do any boolean flags actually need a third state or a state-transition model?
5. Does the function still depend on an unexpressed clock, timezone, config, transaction, thread context, or mutable object?
6. Do guard clauses or extracted methods clarify a real business concept?
7. Does the refactoring preserve committed behavior, or accidentally change priority order, exceptions, or side effects?
8. Do unit and integration tests cover boundaries, real dependencies, and high-consequence paths?

## 12. Key Takeaways

Source code complexity is not just statement count. **Deep nesting** increases conditions held in memory; **implicit dependencies** make behavior unpredictable and hard to reproduce; **overlapping conditions** let branch ordering dictate outcomes and leave testing gaps.

To improve, start with **business contracts and decision tables**, make data sources and dependencies explicit, and then reduce nesting via guard clauses or meaningful methods. Use tests to protect both main paths and overlapping cases. Understandable and modifiable code lets the next developer explain **why a branch runs, what it depends on, and what happens when a condition changes**, rather than guessing through nested blocks and hidden state.
