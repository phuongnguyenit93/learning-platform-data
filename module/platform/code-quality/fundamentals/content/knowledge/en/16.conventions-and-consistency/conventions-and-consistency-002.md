# Distinguishing Style Choices From Correctness Issues

> **Chapter:** Conventions and Consistency  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understanding the properties that determine whether source code is reliable, understandable, and changeable.

During a Java review, one person suggests changing curly brace placement, another wants to rename a variable, and a third spots that the free-shipping condition uses `>` instead of `>=`. All three are comments about code, yet they are **not the same kind of problem**. The first two mainly relate to readability and conventions; the last one can cause customers to be charged the wrong fee right at the business threshold.

Being able to distinguish **style choices** (*style*) from **correctness issues** (*correctness*) helps a team prioritize appropriately. A team still needs consistency in how code is written, but it should not debate whitespace with the same urgency as authorization flaws, pricing bugs, or data loss. Conversely, a change must never be dismissed as "just code style" when it alters return values, exceptions, side effects, or an API contract.

After this lesson, you can:

- Identify issues related to formatting, naming, conventions, structure, correctness, and security.
- Use the **observable behavioral contract** to evaluate whether a change is genuinely style-only.
- Distinguish a behavior-preserving refactor from a business bug fix, even when both make code easier to understand.
- Write review comments that state impact clearly and prioritize testing the parts with real risk.
- Establish conventions and automated tools to reduce unnecessary debate without confusing passing style checks with proof that a program is correct.

## 1. Why Separate Style From Correctness?

Consider two review comments:

> "We should wrap before the operator to match the team's convention."

> "This condition denies free shipping to an order of exactly 500,000 VND even though the specification says **500,000 VND or more**."

The first comment can help keep the codebase consistent, easy to scan visually, and less prone to formatting conflicts. However, changing line breaks without altering Java statements fundamentally leaves program behavior unchanged.

The second comment addresses a **mismatch between implementation and requirements**. It must be handled by understanding the contract, testing boundary values, and fixing the rule—not merely reformatting.

If a team fails to distinguish the two types:

- Reviews can spend excessive time debating personal preferences while critical bugs go unnoticed.
- A risky change gets labeled "cleanup" and skips proper testing.
- Newcomers struggle to tell what is **mandatory** for the program to be right from what is a **shared convention** for collaboration.
- Formatting checks can create a false impression that a pull request is "high quality" despite lacking behavioral evidence.

The goal is not to downplay style. **Consistent conventions reduce the cost of reading and editing code**, especially when multiple people maintain it. But each kind of problem needs its corresponding evidence and priority.

## 2. Layers of Issues in a Code Snippet

A single change can involve multiple quality properties. The table below is a discussion framework, not a rigid classification for every project.

| Issue category | Core question | Java example | How to evaluate |
| --- | --- | --- | --- |
| **Formatting** | Is it presented consistently and readably? | Whitespace, line breaks, curly braces | Against agreed conventions; use a formatter |
| **Naming and expression** | Can readers understand the intent? | `x` instead of `subtotalAfterDiscountVnd` | Against data meaning and consumer context |
| **Structure and maintainability** | Is it hard to change or unnecessarily coupled? | Deeply nested `if`, same rule duplicated across places | Assess control flow, responsibilities, testability |
| **Correctness** | Does behavior satisfy the contract? | `>` instead of `>=` at a threshold | Specification, boundary cases, tests, behavioral review |
| **Security** | Does it allow unauthorized actions or leak data? | Missing order ownership check | Threat analysis, authorization tests, boundary controls |
| **Reliability** | Does the system report and handle failures properly? | Swallowing query errors and returning an empty list | Error testing, post-error state, recoverability |
| **Performance/resources** | Does it meet published operational limits? | Heavy query repeated inside a loop per item | Measure under representative load and configuration |

A single issue **can span multiple rows**. For example, a name `total` that omits currency unit is a readability problem; if a caller passes USD instead of VND as a result, the consequence becomes a correctness issue. Removing a `null` check can simultaneously affect exceptions, reliability, and security depending on context.

**Prioritization rule:** do not conclude a suggestion is purely style from how the diff looks; inspect whether what users or callers can observe changes.

## 3. The Behavioral Contract Is the Boundary

In this lesson, the *observable behavioral contract* covers everything consumers are entitled to rely on:

1. **Inputs and preconditions:** which values are valid, what data types mean, and what units apply.
2. **Return values:** what results are guaranteed and under which conditions.
3. **Exceptions and failures:** when errors are thrown and which error types are meaningful to callers.
4. **Side effects:** data writes, emitted events, emails sent, service calls, or state mutations.
5. **Ordering and invocation count:** which action happens first, and whether repeating an operation is safe.
6. **Properties of returned data:** element order, mutability, consistency if part of the contract.
7. **Other commitments if applicable:** response time limits, concurrency semantics, atomicity, access control, API compatibility.

An edit is considered **style-only** when the commitments that must be preserved remain unchanged within the defined scope. This requires verification when changes are non-trivial—it cannot be assumed merely from a "refactor" label.

### Example: Same Elements, Different Contract

```java
List<String> findSupportedRegions() {
    return new ArrayList<>(regions);
}
```

and:

```java
List<String> findSupportedRegions() {
    return List.copyOf(regions);
}
```

Both methods may return **the same elements**, yet the first returns a list modifiable through the returned reference, while the second returns a list that does not support structural mutation. `List.copyOf` also rejects `null` elements, whereas `new ArrayList<>(regions)` can contain `null`. Therefore, changing one line to look "cleaner" **is not automatically style-only**.

If the contract already specifies that the returned list is immutable and contains no `null`, the change may be appropriate; conditions and actual callers still need verification.

## 4. Java Example: Style Refactor Differs From Bug Fix

Suppose an illustrative rule for standard shipping:

- Order subtotal **after discount**, in VND, must be non-negative.
- Standard fee is **30,000 VND**.
- Free shipping applies when subtotal is **500,000 VND or more**, including exactly 500,000.
- The method writes no data and calls no external systems.

### 4.1. Initial Version: Hard to Read and Has a Boundary Bug

```java
public final class StandardShipping {
    private StandardShipping() {
    }

    public static long calculateFeeVnd(long x) {
        if (x < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        if (x > 500000L) {
            return 0L;
        } else {
            return 30000L;
        }
    }
}
```

Two distinct types of feedback apply here:

- **Readability/style:** parameter `x` poorly conveys meaning; business constants lack names; `else` after `return` can be dropped.
- **Correctness:** the condition `x > 500000L` fails to grant free shipping at **exactly 500,000 VND**. The specification requires `>=`.

If all edits are blended into a single "code cleanup" change, reviewers struggle to tell clarifying expression apart from changing the business rule.

### 4.2. Step A — Clarify Writing While **Preserving Behavior**, Including the Old Bug

```java
public final class StandardShipping {
    private static final long FREE_SHIPPING_THRESHOLD_VND = 500_000L;
    private static final long STANDARD_FEE_VND = 30_000L;

    private StandardShipping() {
    }

    public static long calculateFeeVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }

        return subtotalAfterDiscountVnd > FREE_SHIPPING_THRESHOLD_VND
                ? 0L
                : STANDARD_FEE_VND;
    }
}
```

After this step, parameter and constant names are clearer and the return condition is shorter. Yet **the `>` operator remains intact**. For every valid `long` value the method accepts, the returned branch has the exact same behavior as the previous version.

This is a **readability refactor, not a bug fix**. It still returns **30,000 VND** at 500,000 VND—incorrect behavior according to the example's specification.

Note: renaming a parameter on a `public` method does not alter normal call signatures in Java, though parameter names can appear in documentation, metadata, or certain name-based binding mechanisms. When an API uses those mechanisms, compatibility impact must still be checked.

### 4.3. Step B — Fix the **Business Rule** and Record It as a Behavioral Change

Change a single operator in the readable version:

```java
return subtotalAfterDiscountVnd >= FREE_SHIPPING_THRESHOLD_VND
        ? 0L
        : STANDARD_FEE_VND;
```

The difference is one character, yet it changes the outcome at **500,000 VND**:

| Subtotal after discount | Step A: using `>` | Step B: using `>=` | Per specification |
| --- | ---: | ---: | ---: |
| 499,999 VND | 30,000 | 30,000 | 30,000 |
| **500,000 VND** | **30,000** | **0** | **0** |
| 500,001 VND | 0 | 0 | 0 |
| -1 VND | Exception | Exception | Exception |

Thus, a change that makes code **shorter** can still be a bug fix, while a change that makes code **longer** can still be solely for readability. Changes cannot be classified by line count or how "tidy" a diff looks.

### 4.4. Tests Distinguish the Two Steps

With JUnit 5, tests for the intended business behavior can look like:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class StandardShippingTest {
    @Test
    void amountBelowThresholdPaysStandardFee() {
        assertEquals(30_000L, StandardShipping.calculateFeeVnd(499_999L));
    }

    @Test
    void amountExactlyAtThresholdGetsFreeShipping() {
        assertEquals(0L, StandardShipping.calculateFeeVnd(500_000L));
    }

    @Test
    void amountAboveThresholdGetsFreeShipping() {
        assertEquals(0L, StandardShipping.calculateFeeVnd(500_001L));
    }

    @Test
    void negativeAmountIsRejected() {
        assertThrows(
                IllegalArgumentException.class,
                () -> StandardShipping.calculateFeeVnd(-1L));
    }
}
```

In this example:

- With **Step A**, the test at the exact threshold will **fail**—exposing a **pre-existing bug**, not proving the refactor changed behavior.
- With **Step B**, the threshold test passes, matching the specification.
- The remaining tests protect adjacent values and the input validation policy.

To assess whether a refactor preserved prior behavior, compare before and after within the relevant scope. To assess whether behavior is **correct**, compare against an **independent specification**. The two questions are related but distinct.

**Practice note:** the code snippets and test outcomes here are analyzed from the example's logic, not from actual JUnit or build executions in a project.

## 5. Edits That Look Like Style Yet Can Alter Behavior

### 5.1. Reordering Conditions and *Short-Circuiting*

```java
// Null-guarded:
if (customer != null && customer.isActive()) {
    showDiscount();
}
```

Compared to:

```java
// Can throw NullPointerException:
if (customer.isActive() && customer != null) {
    showDiscount();
}
```

With the `&&` operator, Java evaluates left-to-right and stops early when the left operand is `false`. Swapping the two sides just so it "reads more naturally" changes whether an exception is thrown when `customer == null`.

An example involving side effects:

```java
if (isEligible(order) && reserveInventory(order)) {
    confirmOrder(order);
}
```

Reordering to `reserveInventory(order) && isEligible(order)` could cause the system to **reserve inventory before verifying eligibility**. Even if two expressions have identical truth tables for pure, deterministic functions, real programs also depend on **call order and state**.

### 5.2. Changing How `Boolean` and `null` Are Handled

```java
Boolean enabled = null;

boolean safeDefaultFalse = Boolean.TRUE.equals(enabled); // false
boolean directUnboxing = enabled; // Throws NullPointerException.
```

Replacing `Boolean.TRUE.equals(enabled)` with `enabled` must not be called a purely style "expression simplification" if `null` can occur. The two approaches have different contracts. You must explicitly decide whether `null` is allowed and how it should be handled.

### 5.3. Changing Monetary Arithmetic or Numeric Types

```java
long totalVnd = subtotalVnd + feeVnd;
```

Compared to:

```java
long totalVnd = Math.addExact(subtotalVnd, feeVnd);
```

`Math.addExact` throws `ArithmeticException` on overflow; `+` on `long` wraps around according to Java integer rules. This change improves overflow detection if required by the contract, yet it is **not just style**.

Similarly, for currency requiring decimal precision, switching `BigDecimal` to `double` for shorter code can alter rounding and representation semantics. Choosing numeric types is a **data-modeling and correctness** decision and should not be driven by syntax preference.

### 5.4. Changing How Objects Are Compared

```java
if (status == "PAID") {
    // ...
}
```

and:

```java
if ("PAID".equals(status)) {
    // ...
}
```

For `String`, `==` compares reference identity, whereas `equals` checks content under the `String` contract. Changing `==` to `equals` is usually a **correctness fix** when character-string comparison is required. Even though only one operator changed, the meaning changed.

For `enum`, conversely, `==` is the appropriate way to compare enum constant identity. Do not apply an unthinking "always use equals" rule to every object type.

### 5.5. Changing Collections, Ordering, and Mutability

```java
Map<String, Integer> counts = new LinkedHashMap<>();
```

and:

```java
Map<String, Integer> counts = new HashMap<>();
```

`LinkedHashMap` maintains a deterministic iteration order per the class rules (insertion order by default); `HashMap` makes no guarantee of iteration order. If an API or exported report depends on ordering, changing a single class name **is no longer style**.

Likewise, replacing `new ArrayList<>(items)` with `List.copyOf(items)` can change list mutability and `null`-element handling. When evaluating, examine **what callers are allowed to observe and do with the returned data**.

### 5.6. Changing Exception Catch Blocks

```java
try {
    return repository.findOrders(customerId);
} catch (DataAccessException exception) {
    throw new OrderLookupUnavailableException("Cannot load orders", exception);
}
```

If "simplified" to:

```java
try {
    return repository.findOrders(customerId);
} catch (DataAccessException exception) {
    return List.of();
}
```

then a query failure has been turned into a **valid empty list**. That alters the failure contract, potentially misleading users into thinking no orders exist. It is not a matter of `catch`-block style.

In both snippets, `DataAccessException`, `OrderLookupUnavailableException`, and `repository` are illustrative application components rather than a standalone compilable Java file.

## 6. Naming: Usually Readability, Sometimes Affects Contracts

Renaming `x` to `subtotalAfterDiscountVnd` usually clarifies meaning without changing calculations. Yet naming is not always purely cosmetic.

| Situation | Possibly a style change? | What to check |
| --- | --- | --- |
| Renaming a local variable without changing usages | Usually yes | Are scope and all references preserved? |
| Renaming a parameter in an internal Java method | Usually yes for positional calls | Do Javadoc, reflection, or framework binding depend on the name? |
| Renaming a `public` method | **Not purely style for callers** | Do callers still compile or link? |
| Renaming JSON field `customerId` to `clientId` | A data contract change | Are legacy clients, serializers, and schemas still compatible? |
| Renaming a database column used by another app | Can break the storage contract | Migrations, queries, and related integrations |
| Fixing a misnamed unit `amountUsd` to `amountVnd` | May be an expression or semantic fix | What unit is the data really in; is value conversion needed? |

Good names reduce the chance that developers **misuse data**. For instance, `total` leaves unclear which total it is, while `subtotalAfterDiscountVnd` states both unit and calculation step. Still, renaming may require updating documentation and API consumers; scope the change carefully.

**Do not use nice names to disguise a broken model.** Renaming `amount` to `amountVnd` does not convert a value computed in USD into VND.

## 7. Conventions Have Value When Applied Consistently

A Java codebase may specify:

- Naming rules for classes, methods, constants, and variables.
- Whitespace, line breaks, line length, and brace placement.
- How `import` statements are ordered and file layout.
- How Javadoc is written for public APIs.
- Rules around immutability, `null` handling, method boundaries, and error reporting.
- How tests are organized and named to reflect behavior.

Some of the items above are purely **style**; some carry **design or contract implications**. Distinguish them when choosing how to verify.

### 7.1. Examples of Formatting Choices That Usually Do Not Change Behavior

```java
if (eligible) { return 0L; }
```

and:

```java
if (eligible) {
    return 0L;
}
```

Assuming all other Java tokens and context remain identical, the two presentations execute the same statement. The team can pick one style to keep the codebase consistent. That is a **collaboration convention**, not a business requirement.

Meanwhile:

```java
if (eligible)
    sendEmail();
    markComplete();
```

only `sendEmail()` belongs to the `if` branch; `markComplete()` runs unconditionally. Adding braces around both statements:

```java
if (eligible) {
    sendEmail();
    markComplete();
}
```

**changes behavior**, because `markComplete()` now runs only when `eligible` is true. This may be a great bug fix, but it must not be described as "just adding braces to look neat" if the conditional branch previously differed.

### 7.2. Conventions Reduce Cognitive Load, Not Reasoning

When every file uses the same formatting, readers spend less attention guessing structure. When naming patterns are consistent, readers quickly recognize classes, constants, or actions. Yet **formatting tools do not know whether money is calculated accurately or permissions are checked properly**.

A sensible goal is automating whatever can be standardized by tools so human review can focus on **intent, invariants, side effects, errors, and trade-offs**.

## 8. Distinguishing Convention Checkers From Proof of Correctness

Tools typically operate at different layers:

| Check category | Primary signal | What not to infer |
| --- | --- | --- |
| **Formatter** | Does the code follow the chosen format? | Whether business rules are right |
| **Linter/style checker** | Do names, layout, or coding patterns violate conventions? | That every warning is a runtime bug |
| **Static analyzer** | Are there signs of potential bugs, dangerous patterns, or resource issues? | That zero warnings means zero bugs |
| **Compiler / type checker** | Is code valid per language and type rules? | That a syntactically valid calculation is business-correct |
| **Unit/integration tests** | Does behavior match tested expectations? | That untested scenarios are also correct |
| **Security review / threat analysis** | Are there abuse paths, missing controls, or external risks? | That automated checks cover every threat model |

In Java, teams may consider formatters, Checkstyle/PMD for certain conventions, or bug-finding tools like SpotBugs or Error Prone depending on their environment. **The tool's name does not determine the nature of an issue**: a linter warning might concern layout, or it might catch a pattern likely to cause wrong behavior. Inspect the **rule and rationale** behind each warning.

Never equate a "0 style warnings" metric with proof of "no authorization bugs". Both can matter for quality, yet they serve different goals.

### 8.1. When a Formatter Helps Prevent Review Mistakes

A uniform formatter reduces whitespace-only diffs, curbs preference debates, and helps reviewers see lines where logic genuinely changed.

However, running a formatter across an entire project inside a pull request fixing a billing bug can create a massive diff that hides the critical change. Consider **separating formatting-only commits or pull requests** from behavioral changes, especially in codebases edited by many people.

### 8.2. Static Analysis Is Not an Absolute Stamp of Approval

Code can pass every style rule while returning the wrong result at the `500_000L` boundary. Conversely, code violating a line-length rule is not necessarily wrong in business logic. Quality assessment requires combining **the right kind of evidence** matched to the risk of the change.

## 9. Review: Clarify Severity and Make Actionable Suggestions

A helpful review comment should state:

1. **What is observed:** which line, behavior, or convention.
2. **Why:** why it is a readability, consistency, correctness, security, or risk issue.
3. **Priority:** must it be fixed before merging, or can it be improved later?
4. **Evidence or verification:** agreed convention, example failing input, or test to add.

Examples:

| Feedback type | Helpful phrasing |
| --- | --- |
| Style | "Per the module's formatting convention, we can let the formatter adjust this part." |
| Naming | "`amount` is the post-discount total in VND; rename it so callers don't confuse it with the pre-discount total." |
| Maintainability | "The free-shipping condition appears in two places; please confirm whether they share the same policy and reason to change." |
| Correctness | "The spec states free shipping starts at 500,000 VND, but `>` misses exactly 500,000. We need a boundary test and `>=`." |
| Security | "This endpoint fetches the order from `orderId` without verifying the caller's ownership of the order. We must block unauthorized access and add negative tests." |
| Reliability | "The `catch` block returns an empty list on database error, misleading callers into assuming no orders exist. Propagate or report failure per contract." |

A rigid labeling system is not required. In practice, you can distinguish:

- **Must fix before merge:** contract-breaking bugs, security violations, broken APIs, or unmet agreed quality gates.
- **Should improve:** structures causing significant readability or maintenance risk without yet breaking specified behavior.
- **Minor suggestion:** formatting or naming issues that do not cause serious misinterpretation; prefer automation or addressing alongside related edits.

A style issue can also be **mandatory** if the project chose a convention and CI enforces compliance. "Mandatory by process" does not mean "business bug"; keep the reason clear so both reviewer and author stay aligned.

### 9.1. Do Not Turn Personal Preference Into an Unsourced Standard

A comment like "I prefer `if/else` over the ternary operator" may be personal preference. If the team has an agreed convention for simple expressions, cite it. If not, state the readability goal rather than imposing one syntax as universal truth.

For example, the two forms:

```java
return active && !blocked;
```

and:

```java
if (active && !blocked) {
    return true;
}
return false;
```

with stable primitive boolean variables and no side effects, produce the same result. The first is usually shorter and clearer, yet choosing still depends on context, complexity, and team conventions.

## 10. Refactoring Style Without Mixing It With Bug Fixes

A careful workflow:

### Step 1 — State the Goal of the Change Clearly

For example: "Rename variables and format to make the fee-calculation flow easier to read, **no behavioral changes**." Or: "Fix the free-shipping condition at the exact 500,000 VND threshold." Both goals may appear in the same batch of work, yet they must **be separated in explanation and evidence**.

### Step 2 — Identify the Contract to Preserve

List return values, exceptions, side-effect order, and meaningful boundary cases. For public methods, also consider API names, serialized payloads, and how clients consume them.

### Step 3 — Make Small Changes With Readable Diffs

Format with tools, and improve names and method boundaries where appropriate. Avoid simultaneously changing libraries, architecture, adding side effects, and altering unrelated logic in a hard-to-review patch.

### Step 4 — Verify Behavior Before and After

Run relevant tests when permitted, add boundary cases, and inspect affected call sites. For pure calculations, compare outputs on representative inputs; for side-effecting operations, also verify exceptions, written data, and call counts/ordering.

### Step 5 — Record Intentional Behavioral Changes Separately

If you discover a bug while cleaning up code, describe the bug fix and proving tests clearly. You can split commits:

```text
Commit A: format and rename for readability (behavior-preserving).
Commit B: fix >= 500,000 VND threshold (with regression test).
```

This is a **suggestion for organizing change history**, not a rigid rule. For tiny changes, a team may keep them together if the diff and tests remain clear enough for reviewers to distinguish.

### Step 6 — Do Not Treat Passing Tests as Absolute Proof

A test suite missing the 500,000 VND value will not detect `>` versus `>=` in the example. Similarly, tests might not check state on exceptions or behavior against external services. Both behavior-preserving refactors and correctness verification require **evidence suited to the contract**, not just a generic green checkmark.

## 11. Frequently Debated Cases in Teams

### "Always use a single `return` at the end of a method"

This can be a convention or preference. Guard clauses sometimes clarify error paths and reduce nesting; conversely, multiple exit points after side effects can make state harder to track. Do not judge right or wrong solely by counting `return` statements.

### "Methods must be shorter than N lines"

Length is a readability signal, not proof of correctness. A long method can express a clear sequence; a short expression packed with negations and side effects can be harder to maintain.

### "Adding `final` is always good"

`final` on local variables prevents reassignment and can clarify intent. However, `final` on a reference does not make the referenced object immutable. Evaluation should consider the goal: preventing reassignment, managing shared data, or protecting state? Different goals require different mechanisms.

### "Switching `HashMap` to `LinkedHashMap` is just preference"

If consumers rely on iteration order, this is a behavioral change. If the contract does not publish ordering and nothing uses it, the difference may not matter to business logic, yet performance/memory consequences still warrant consideration.

### "Nicer API naming definitely doesn't break compatibility"

Renaming public methods or data fields can break callers or wire formats. Do not confuse an interface-semantics change with renaming an internal variable.

### "A linter warning means the program is wrong"

A formatting warning may only ask for convention compliance; a null-dereference warning might be a real runtime bug. Read **the rule, context, and execution path** before deciding severity.

### "Working code doesn't need consistency"

Code can work today yet be hard to understand, making future edits error-prone. Consistency aids maintenance, reviews, and onboarding. It is a valuable quality attribute even though it differs from correctness proof for a calculation.

## 12. Decision Diagram for a Code Review Comment

```mermaid
flowchart TD
    A["Receive code change proposal"] --> B{"Could it change behavior or contract?"}
    B -->|Yes| C["Analyze correctness, API, security, side effects"]
    B -->|Unclear| D["Read contract and test boundary cases"]
    D --> B
    B -->|No| E{"Is there a readability or convention issue?"}
    E -->|Yes| F["Improve per team standard; use formatter when appropriate"]
    E -->|No| G["Weigh cost and benefit; may leave as-is"]
    C --> H["Add evidence and describe behavioral change"]
    F --> I["Verify refactor preserves behavior"]
```

The diagram is a way of **asking questions**, not an automatic classifier. Many changes involve both branches: clarifying names while also fixing a wrong condition. In such cases, reviewers should separate **readability improvements** from **correctness proofs** in both comments and tests.

## 13. Checklist When Reviewing "Style or Correctness?"

| Question | If you cannot answer yet |
| --- | --- |
| Is there a business requirement or contract tied to this line? | Cannot conclude it is style-only yet |
| Is there a boundary input where the two versions give different outputs? | Create cases for 499,999 / 500,000 / 500,001 or equivalents |
| Does condition evaluation order change? | Check `&&`, `||`, `null`, and side effects |
| Do exception type or throw timing change? | Test failure paths and post-error state |
| Does the number or order of service calls change? | Check duplicate writes, partial failures, and idempotency |
| Does the data type change mutability or element ordering? | Check collection contract and call sites |
| Is the new name part of a public API or schema? | Check compile/runtime/serialization compatibility |
| Are style conventions agreed and automated? | Avoid subjective arguments; add clear standards if helpful |
| Can style edits be separated from the bug fix? | Shrink the diff so reviewers see which behavior changed |
| Is test evidence sufficient for the most critical comment? | Prioritize boundary, error, security, and relevant integration cases |

## 14. Practice Exercise: Classifying Comments in a Pull Request

A team is building a feature allowing an order to ship when **paid**, **not cancelled**, and **belonging to an authorized user**. Current code:

```java
boolean canShip(Order order, User user) {
    if (order != null && user != null) {
        if (order.isPaid() || !order.isCancelled()) {
            if (order.getOwnerId().equals(user.getId())) {
                return true;
            }
        }
    }
    return false;
}
```

Assume `Order` and `User` are domain types; getters only read stable state during this call. The business rule requires **all three conditions to be true**, yet the expression currently uses `||` between `isPaid()` and `!isCancelled()`.

Proposed review comments:

1. Change line wrapping and apply the team formatter.
2. Rename `canShip` to `isOrderEligibleForShipping`.
3. Change `order.isPaid() || !order.isCancelled()` to `order.isPaid() && !order.isCancelled()`.
4. Swap `order != null` and `order.isPaid()` to shorten the expression.
5. Replace `order.getOwnerId().equals(user.getId())` with `Objects.equals(order.getOwnerId(), user.getId())`.
6. Extract permission checking into `hasShippingPermission(order, user)`.
7. Allow returning `true` when `user == null` to "avoid errors during demo".

Tasks to complete:

- **Classify each proposal:** style/readability, refactor needing verification, correctness bug fix, or security-risk change. A proposal may belong to multiple categories.
- **Identify the clearest bug:** for a paid **yet cancelled** order, could the current code allow shipping? For an **unpaid yet uncancelled** order, what happens for the rightful owner?
- **Explain `Objects.equals`:** if both IDs are `null`, `Objects.equals(null, null)` returns `true` whereas calling `equals` on a `null` reference throws `NullPointerException`. Is proposal 5 still style if IDs can be `null`? How should the contract handle this?
- **Evaluate proposal 2:** can renaming the method affect callers, documentation, or public APIs?
- **Propose a more readable version** while explicitly stating which part is a behavior-preserving refactor and which part fixes the business condition.
- **Write a minimal test suite:** paid/uncancelled/rightful owner; unpaid; cancelled; wrong owner; `null` inputs. State expected results and reasons.
- **Prioritize review items:** which comments must be resolved before merge because they affect permissions and order state; which can be handled by a formatter?

**Hint:** using `||` instead of `&&` in the business condition can allow invalid orders to ship. This is not a syntax preference. For the ownership check, deciding how to handle `null` must also rely on the application's identity and authorization contract rather than a desire for "code that throws fewer errors".

## Key Takeaways

**Style** keeps code consistent and understandable; **correctness** requires behavior to satisfy the contract. Both properties matter, yet they demand different evaluations. When reviewing Java code, ask whether a change affects **results, exceptions, side effects, processing order, data, or APIs**. If it does, treat it as a behavioral change or at least prove equivalence. If it does not, apply shared conventions and automated tools to avoid subjective debates. Distinguishing the two properly helps a team keep the codebase readable while focusing evidence on defects that can truly affect users.
