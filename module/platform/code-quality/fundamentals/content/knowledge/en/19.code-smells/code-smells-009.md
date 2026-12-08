# One Change Touching Many Places or Many Changes Crowding One Place

> **Chapter:** Code Smells  
> **Module:** CODE_QUALITY_FUNDAMENTALS — Understand the properties that determine whether source code is reliable, understandable, and easy to change.

A small software bug sometimes requires editing dozens of unrelated classes. In another case, one class appears in almost every pull request: changing pricing policy touches it, changing email templates touches it, and adding an archival rule touches it too. These two phenomena often signal that code structure misaligns **reasons to change** with **places that must change**.

In *code smell* terminology, these two signs are commonly called:

- **Shotgun Surgery:** a change to one rule or responsibility forces edits across many scattered locations.
- **Divergent Change:** one class or module must change for multiple independent reasons that ought to belong to different responsibilities.

These are **signals to investigate**, not automatic conclusions that the system is wrong. A well-designed new feature may reasonably update API, backend, frontend, docs, and tests; such multi-file updates are not automatically *Shotgun Surgery*. Likewise, an order-orchestration class may change when the order flow itself changes without necessarily violating good design.

The goal is spotting **where unnecessary change coupling exists**, identifying its source, and choosing refactorings that make code clearer, easier to test, and more reliable — not minimizing edited file count at all costs.

After this lesson, you can:

1. Distinguish the two code smells through the relationship between **reasons to change** and **code locations**.
2. Identify a scattered business rule and consolidate it at the right boundary.
3. Recognize a class holding multiple independently changing responsibilities and split it along business concepts.
4. Use commit history, dependency maps, and tests to verify hypotheses instead of looking only at file length.
5. Avoid creating wrong shared abstractions or slicing classes too finely and increasing coupling.

## 1. Looking at Both Smells Along the Axis of Change

Ask two questions:

**Question A:** When **one policy** changes, how many places must be edited?

**Question B:** How many independent policies or responsibilities cause one **class** to change?

| Code Smell | Change Axis | Typical Symptom | Primary Risk |
| --- | --- | --- | --- |
| **Shotgun Surgery** | **One reason → many places** | Changing one fee threshold requires finding and editing checkout, admin, batch | Missing an edit spot, diverging implementations |
| **Divergent Change** | **Many reasons → one place** | Order class absorbs changes to fees, emails, and retention periods | Merge conflicts, wide regression scope, unclear responsibilities |

```mermaid
flowchart LR
    subgraph S["Shotgun Surgery"]
        R["One rule changes"] --> C["Checkout"]
        R --> A["Admin preview"]
        R --> B["Batch job"]
    end
    subgraph D["Divergent Change"]
        P["Pricing policy changes"] --> O["OrderOperations"]
        E["Notification template changes"] --> O
        L["Retention period changes"] --> O
    end
```

The diagram depicts **reasons code must be edited**, not method call flows. A module can have many callers without having a code smell; what matters is **when one business decision changes, how many independent copies of that decision must be edited**.

### A Code Smell Does Not Mean a Current Functional Bug

Today all three flows may calculate the exact right fee. Yet tomorrow the policy changes, one spot gets missed, and two screens show different results. Code smells warn of **future maintenance risk**, without necessarily causing an error at review time.

Conversely, a small file free of both smells can still fail on permissions, exceptions, or arithmetic. Quality cannot be inferred solely from file count, line count, or pattern names.

## 2. Shotgun Surgery: One Rule Scattered Across the System

Suppose an application has an **illustrative** policy:

- Standard shipping fee is **30,000 VND**.
- Subtotal **after discount of 500,000 VND or more** gets free standard shipping.
- Subtotal after discount must be **non-negative**.

Checkout quotes, backoffice order preview, and batch quote generation all need the same rule for **new orders**.

### 2.1. Signs Before Refactoring

```java
// CheckoutQuoteService.java
final class CheckoutQuoteService {
    long standardShippingFeeVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

```java
// BackofficePreviewService.java
final class BackofficePreviewService {
    long standardShippingFeeVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

```java
// BatchQuoteGenerator.java
final class BatchQuoteGenerator {
    long standardShippingFeeVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
    }
}
```

The three classes have **different operational purposes**, yet each independently stores the same:

- Free-shipping threshold `500_000L`.
- Fee amount `30_000L`.
- Input semantics as amount **after discount**.
- `>=` comparison rule and negative-input rejection.

If the threshold changes to 600,000 VND, one business change demands editing and verifying **three separate implementations**. Even finding those three files can be hard; a large app may also have SQL, background jobs, clients, or config files repeating the same knowledge.

### 2.2. Root Cause Deeper Than Character Similarity

The problem is not merely three copy-pasted blocks. **The same business truth has three owners**. Even if one place uses `if`, one uses a ternary operator, and one uses a condition table, it can still be Shotgun Surgery if all three policies must change together.

On the other hand, two similar-looking functions describing **two independent policies** do not necessarily need merging. For instance, retail free shipping and a partner surcharge might both happen to be 30,000 VND today, yet be decided and altered by two separate parties.

**Verification question:** if an authorized person changes the policy, must all of those locations change to remain true to the contract?

## 3. Refactor Shotgun Surgery with One Policy Owner

Once confirmed that the three flows genuinely share **the same policy**, place that policy in a clearly named component and let consumers depend on it.

### 3.1. Component Owning the Rule

```java
// StandardShippingPolicy.java
public final class StandardShippingPolicy {
    private static final long STANDARD_FEE_VND = 30_000L;
    private static final long FREE_THRESHOLD_VND = 500_000L;

    /**
     * Computes standard shipping fee for a new quote, in VND.
     *
     * @param subtotalAfterDiscountVnd subtotal after discount, non-negative
     * @return 0 if threshold met; otherwise standard fee
     * @throws IllegalArgumentException if subtotal is negative
     *
     * Reads no external data and mutates no state.
     */
    public long calculateFeeVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalAfterDiscountVnd >= FREE_THRESHOLD_VND
                ? 0L
                : STANDARD_FEE_VND;
    }
}
```

This method is a **pure calculation for a fixed policy**. There is no need for a complex interface just to wrap two constants; a small class with a clear responsibility already establishes a useful boundary in this example.

### 3.2. Flows Sharing the Policy While Keeping Separate Responsibilities

```java
// CheckoutQuoteService.java
import java.util.Objects;

final class CheckoutQuoteService {
    private final StandardShippingPolicy shippingPolicy;

    CheckoutQuoteService(StandardShippingPolicy shippingPolicy) {
        this.shippingPolicy = Objects.requireNonNull(shippingPolicy);
    }

    long standardShippingFeeVnd(long subtotalAfterDiscountVnd) {
        return shippingPolicy.calculateFeeVnd(subtotalAfterDiscountVnd);
    }
}
```

```java
// BackofficePreviewService.java
import java.util.Objects;

final class BackofficePreviewService {
    private final StandardShippingPolicy shippingPolicy;

    BackofficePreviewService(StandardShippingPolicy shippingPolicy) {
        this.shippingPolicy = Objects.requireNonNull(shippingPolicy);
    }

    long previewStandardFeeVnd(long subtotalAfterDiscountVnd) {
        return shippingPolicy.calculateFeeVnd(subtotalAfterDiscountVnd);
    }
}
```

```java
// BatchQuoteGenerator.java
import java.util.Objects;

final class BatchQuoteGenerator {
    private final StandardShippingPolicy shippingPolicy;

    BatchQuoteGenerator(StandardShippingPolicy shippingPolicy) {
        this.shippingPolicy = Objects.requireNonNull(shippingPolicy);
    }

    long standardFeeForNewQuoteVnd(long subtotalAfterDiscountVnd) {
        return shippingPolicy.calculateFeeVnd(subtotalAfterDiscountVnd);
    }
}
```

These examples keep wrapper methods to illustrate usage boundaries. **In a real project, if a wrapper merely forwards without serving an API or responsibility boundary, callers can invoke `StandardShippingPolicy` directly**. Do not replace three rule copies with three pointless delegating layers just to inflate abstraction count.

What should be centralized is **shared knowledge and the fee contract**, not all of checkout, backoffice, and batch workflows. Each flow still handles fetching data, rendering, or generating quotes within its own scope.

```mermaid
flowchart TB
    C["Checkout"] --> P["StandardShippingPolicy"]
    A["Backoffice preview"] --> P
    B["Batch quote"] --> P
    P --> R["One standard fee rule"]
```

### 3.3. Testing at Both the Owner and Call Sites

JUnit 5 example protecting the policy's boundary conditions:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class StandardShippingPolicyTest {
    private final StandardShippingPolicy policy = new StandardShippingPolicy();

    @Test
    void belowThresholdPaysStandardFee() {
        assertEquals(30_000L, policy.calculateFeeVnd(499_999L));
    }

    @Test
    void atThresholdShippingIsFree() {
        assertEquals(0L, policy.calculateFeeVnd(500_000L));
    }

    @Test
    void aboveThresholdShippingIsFree() {
        assertEquals(0L, policy.calculateFeeVnd(600_000L));
    }

    @Test
    void rejectsNegativeSubtotal() {
        assertThrows(IllegalArgumentException.class,
                () -> policy.calculateFeeVnd(-1L));
    }
}
```

An integration test or caller test is still needed if checkout includes a discount calculation step:

```java
// Assume after-discount calculation matches contract.
long subtotalAfterDiscountVnd = subtotalVnd - discountVnd;
long shippingFeeVnd =
        shippingPolicy.calculateFeeVnd(subtotalAfterDiscountVnd);
```

Unit tests on `StandardShippingPolicy` **do not prove callers pass the right after-discount subtotal**. When refactoring, tests must cover both **the shared policy** and **data handoff** from high-risk call sites.

### 3.4. Avoid Wrongly Merging Historical Data

A classic case easily confused with Shotgun Surgery: historical invoice reports may show fee logic that looks like checkout, yet **finalized invoices must keep the actual amount charged at the time**.

```java
// New quote: uses current active policy.
long quotedFeeVnd = shippingPolicy.calculateFeeVnd(newQuoteSubtotalVnd);

// Old invoice: reads fee finalized and persisted at transaction time.
long chargedFeeVnd = invoice.getShippingFeeChargedVnd();
```

Both values may match today yet serve **two distinct contracts**. Replacing every fee expression with the current policy can cause historical reports to recalculate and become wrong. This illustrates why **not every similar-looking snippet should share one computation**.

## 4. Divergent Change: One Class Pulled by Many Independent Reasons

Suppose `OrderOperations` initially bundles all order-related logic:

```java
// OrderOperations.java
import java.time.LocalDate;

public final class OrderOperations {
    public long standardShippingFeeVnd(long subtotalAfterDiscountVnd) {
        if (subtotalAfterDiscountVnd < 0L) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
    }

    public String confirmationSubject(String orderId) {
        return "Order " + orderId + " confirmed";
    }

    public boolean eligibleForArchive(
            LocalDate completedAt, LocalDate today) {
        return !completedAt.plusDays(365).isAfter(today);
    }
}
```

This is a simplified example with hypothetical decisions:

- **Delivery policy:** free-shipping threshold and fee rate.
- **Notification template:** confirmation email subject line.
- **Archival:** orders completed **365 days or more** ago are eligible for archiving.

These three decisions share neither the same owner nor the same reason to change. Changing fee threshold, email wording, or retention window all force edits to `OrderOperations`.

| New Requirement | Actually Affected Concern | If All Logic Lives in `OrderOperations` |
| --- | --- | --- |
| Fee threshold changes from 500,000 to 600,000 VND | Delivery policy | Edit same class |
| Email subject must support another language | Notification formatting | Edit same class |
| Retention window changes from 365 to 730 days | Archival policy | Edit same class |

That is the **Divergent Change** smell: a single code unit becomes home to too many **independent reasons to change**.

### 4.1. The Problem Is Not Having Three Methods

A class with many methods can still be highly cohesive if they all serve **one meaningful responsibility**. For instance, a `Money` value object has add, subtract, and compare methods enforcing one set of money rules.

Conversely, a class with just three methods owning three independent policies can still be hard to maintain. **Method count does not define responsibility.** What matters is which changes land on the same class and whether they relate through one coherent domain concept.

### 4.2. Common Consequences

- Unrelated changes constantly edit the same file, increasing merge conflicts and review scope.
- Tests for different responsibilities mix together, making independent test setups harder.
- The class accumulates many dependencies: repositories, mail clients, fee configs, clocks, and loggers.
- To use one small feature, callers may have to construct an object holding unnecessary dependencies.
- When a team wants to reuse archival policy, they pull in email and fee logic as well.

Not every merge conflict proves Divergent Change; configuration files or core orchestrators can reasonably be touched by multiple tasks. Understand the **reasons** behind changes, rather than merely counting them.

## 5. Refactor Divergent Change Along Responsibilities

In the example above, the three rules can be split into appropriately named components.

**Delivery policy** already has `StandardShippingPolicy` from the previous section. The remaining two responsibilities:

```java
// ConfirmationSubjectFormatter.java
public final class ConfirmationSubjectFormatter {
    public String format(String orderId) {
        return "Order " + orderId + " confirmed";
    }
}
```

```java
// OrderRetentionPolicy.java
import java.time.LocalDate;

public final class OrderRetentionPolicy {
    private static final long RETENTION_DAYS = 365L;

    public boolean eligibleForArchive(
            LocalDate completedAt, LocalDate today) {
        return !completedAt.plusDays(RETENTION_DAYS).isAfter(today);
    }
}
```

This extraction preserves the **illustrative rules** of the original methods:

- `ConfirmationSubjectFormatter` decides subject formatting, knowing nothing about shipping fees.
- `OrderRetentionPolicy` decides time eligibility, knowing nothing about email templates.
- `StandardShippingPolicy` decides fees, knowing nothing about archiving.

If real software allows `null` or has security rules for order IDs, adding validation must be specified and tested separately; **do not accidentally slip behavioral changes into a refactoring described as contract-preserving**.

### 5.1. Testing Each Policy in Its Own Scope

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class OrderRetentionPolicyTest {
    private final OrderRetentionPolicy policy = new OrderRetentionPolicy();

    @Test
    void beforeThreeHundredSixtyFiveDaysCannotArchive() {
        LocalDate completedAt = LocalDate.of(2026, 1, 1);

        assertFalse(policy.eligibleForArchive(
                completedAt, completedAt.plusDays(364)));
    }

    @Test
    void atThreeHundredSixtyFiveDaysCanArchive() {
        LocalDate completedAt = LocalDate.of(2026, 1, 1);

        assertTrue(policy.eligibleForArchive(
                completedAt, completedAt.plusDays(365)));
    }
}
```

Tests specify **365 elapsed days**, rather than reinterpreting it as "one calendar year" (which can differ around leap years). The tests verify one small contract without constructing email or shipping objects.

### 5.2. Do We Need an Orchestrator Class?

If a real ordering workflow must calculate fees, reserve stock, and send confirmation, one place will **orchestrate the steps**. That does not mean one class must **own and implement** every policy itself.

Conceptual example:

```java
final class OrderWorkflow {
    private final StandardShippingPolicy shippingPolicy;
    private final InventoryReservation inventory;
    private final OrderNotification notification;

    // Constructor supplies required dependencies.
    // Workflow decides execution order, while specialized components
    // own fee rules, inventory reservation, and notification.
}
```

`InventoryReservation` and `OrderNotification` are hypothetical interfaces or types not implemented in this snippet; the example illustrates **dependency direction**, not a standalone runnable file.

**Key distinction:** the orchestrator may change when **the business flow itself changes**. Yet changing notification templates should not force editing fee algorithms or orchestration code as long as the notification API keeps its contract.

In practice, orchestrating operations with side effects also requires handling transactions, partial failures, retries/idempotency, and uncertain states. Separating responsibilities does not provide those guarantees automatically.

## 6. Both Smells Can Coexist

One system can simultaneously:

- **Scatter free-shipping policy** across multiple modules — Shotgun Surgery.
- **Cram fees, emails, and archival** into one big business class — Divergent Change.

The two smells are not mutually exclusive extremes. Thoughtless refactoring can even convert one into the other:

**From Shotgun Surgery to Divergent Change:** stuffing every scattered rule into a single `CommonBusinessUtils`. Although copy count drops, that utility file must now change for every policy and becomes a major coupling bottleneck.

**From Divergent Change to Shotgun Surgery:** splitting one class into multiple files while each file still duplicates the same business condition. Responsibilities appear separated, yet one policy change still forces edits in many places.

A sound design simultaneously:

1. **Centralizes genuinely shared knowledge** in one authoritative spot.
2. **Separates independent reasons to change** into suitable responsibilities.
3. **Keeps dependency boundaries clear** so policy consumers are not forced to know one another's details.
4. **Tests contracts** to prove usage paths remain right after changes.

```mermaid
flowchart TB
    subgraph Clients["Calling flows"]
        C["Checkout"]
        A["Admin preview"]
        B["Batch quote"]
    end
    subgraph Policies["Owned responsibilities"]
        S["StandardShippingPolicy"]
        F["ConfirmationSubjectFormatter"]
        R["OrderRetentionPolicy"]
    end
    C --> S
    A --> S
    B --> S
```

The diagram only illustrates example responsibilities and dependencies. It does not mean every system must create these exact three classes or that every policy needs its own Java class.

## 7. Distinguishing Code Smells From Legitimate Multi-File Changes

Not every "multi-file edit" is Shotgun Surgery:

| Situation | Automatically Shotgun Surgery? | Reason |
| --- | --- | --- |
| Changing one fee rule requires editing three independent implementations | **Strong signal** | Same knowledge scattered in multiple places |
| Changing public API updates callers, tests, and docs | **Not automatically** | Contract change legitimately updates dependent consumers |
| Adding a feature across frontend, backend, and database | **Not automatically** | Layers have distinct roles in the same feature |
| Fixing a bug in a class while adding regression tests | **Not automatically** | Code and tests naturally change together |
| Updating the same threshold in code, SQL, and team-maintained config | **Worth investigating** | May be multiple representations of one piece of knowledge |
| Schema migration requires updating models and queries | **Not automatically** | Reasonable consequence of data change |
| Updating several copies of the same authorization rule | **High risk** | Missing one copy can create an access vulnerability |

Similarly, a frequently edited file is **not automatically** Divergent Change. An endpoint routing file may need updates whenever new routes are added; an entrypoint **wiring components together** can be touched across many legitimate changes. Ask whether it **implements multiple independent business decisions itself** or merely performs wiring.

### 7.1. File Names and Line Counts Are Only Initial Signals

A 1,000-line class may be hard to maintain, yet does not by itself prove multiple reasons to change. An 80-line class can still exhibit Divergent Change if it houses three independent policy groups. A commit touching 12 files may be an API contract update, not scattered edits.

**Counting edited files loses the semantics of reasons to change.** Read the diffs and understand business boundaries.

## 8. Using Change History to Gather Evidence

Static dependency graphs show **who calls whom**; commit history shows **which files tend to change together** and **why**.

A hypothetical table:

| Requirement / Commit | `CheckoutQuoteService` | `BackofficePreviewService` | `BatchQuoteGenerator` | `OrderOperations` |
| --- | :---: | :---: | :---: | :---: |
| Change shipping threshold | ✓ | ✓ | ✓ | ✓ |
| Change notification template |  |  |  | ✓ |
| Change archival policy |  |  |  | ✓ |
| Fix express fee calculation | ✓ | ✓ | ✓ | ✓ |

From this table, you can form **hypotheses**:

- Shipping policy is currently duplicated across multiple flows.
- `OrderOperations` has multiple reasons to change.

Yet the table **does not immediately prove** it: commits might include tests, docs, or intentional API migrations. Read the diffs to determine whether each spot **implements a rule itself** or merely consumes a shared contract.

### 8.1. History Investigation Steps

1. Pick a specific business change, e.g. "raise free-shipping threshold".
2. Find edited files and mark which edits are **policy implementation** versus **callers/tests/docs**.
3. Check similar changes across history, not a single rare commit.
4. Map the relationship between **reason to change**, **owning component**, and **usage sites**.
5. Verify by reading business contracts and consulting owners if context is unclear.
6. Only then decide whether to move a policy, extract a class, or adjust interfaces.

When searching for files that frequently change together, beware **coincidences from large features**, bulk formatting commits, or release scripts. *Co-change* is a signal, not conclusive proof.

## 9. Refactoring Must Preserve Critical Behavior

Moving a rule into a shared class can alter validation order, exceptions, and caller-supplied inputs. Splitting a large class can also alter object initialization or when side effects fire. Thus "the code looks cleaner" is not enough to declare a refactoring safe.

A contract-preservation checklist:

| Aspect | What to Check |
| --- | --- |
| **Inputs** | Units, limits, `null` values, valid states |
| **Return values** | Policy rules, boundary values, empty lists, ordering if needed |
| **Exceptions** | Error types, throw timing, whether cause is preserved |
| **Side effects** | Whether writes, events, or external calls fire extra times |
| **Ordering** | Whether guard clauses and side-effecting steps changed order |
| **Dependencies** | Any circular dependencies, UI imports, or unwanted external tools |
| **Compatibility** | Existing callers, DTOs, historical data, APIs, independent releases |
| **Testing** | Boundary tests and regression tests on consumer flows |

### 9.1. Avoid Shifting Semantics When Passing Data

Example:

```java
long afterDiscountVnd = subtotalVnd - discountVnd;
long feeVnd = shippingPolicy.calculateFeeVnd(afterDiscountVnd);
```

If a caller accidentally passes pre-discount `subtotalVnd`, the shared policy can still be **correct in isolation** while the overall flow is wrong. Hence policy tests alone are not enough: add wiring tests to verify input variables have **the right meaning**.

### 9.2. Do Not Silently Swallow Errors Into Valid Cases

Suppose a quoting API previously threw an error when connection failed. While extracting a helper, someone writes:

```java
try {
    return remoteQuoteClient.quote(order);
} catch (RuntimeException ignored) {
    return 0L;
}
```

That can turn a **service failure** into **valid free shipping**. This is a potentially wrong behavior change, not a required part of fixing code smells. Error types, retry rules, and transaction states must be preserved or intentionally changed under an explicit contract.

### 9.3. Separate Structural Changes From Business Changes When Suitable

If the threshold must simultaneously rise from 500,000 to 600,000 VND, you can structure it as:

```text
Step A: Move the 500,000 VND policy into one shared owner;
        regression tests prove callers preserve old behavior.

Step B: Update the shared policy to the 600,000 VND threshold;
        update boundary tests per the new requirement.
```

This separation lets reviewers see which part is **refactoring** and which part is **business change**. Not every project needs two separate PRs, yet diffs and verification should distinguish the two intents.

## 10. When Bad Abstractions Are Worse Than the Smell

### 10.1. "If They Look Alike, Merge Them"

```java
String normalizeCouponCode(String value) {
    return value.trim().toUpperCase(java.util.Locale.ROOT);
}

String normalizeWarehouseCode(String value) {
    return value.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Both functions look syntactically identical today, yet coupon rules and warehouse code rules may be decided by **two independent domains**. Merging them into a generic `normalizeAnyCode()` means changing one domain's rules can unintentionally break the other.

**DRY is avoiding duplication of knowledge that must stay consistent**, not deleting every repeated character sequence.

### 10.2. "Put Every Method Into Its Own Class"

A class with three methods to add, subtract, and compare amounts does not automatically have three independent reasons to change. Splitting them into three classes forces readers across too many files, increases dependency wiring, and hides shared money invariants.

Split by **responsibility and reason to change**, not method count.

### 10.3. "Create One Shared Class for Everything"

A `CommonUtil`, `BusinessHelper`, or `AppService` holding every decision can turn Shotgun Surgery into Divergent Change. Vague names also make it hard for users to tell which component owns which rule and whether editing it is safe.

Prefer names anchored to **real domain concepts** like `StandardShippingPolicy` or `OrderRetentionPolicy` rather than a "utility junk drawer".

### 10.4. "More Sharing Always Reduces Cost"

A shared policy library across multiple services can reduce rule duplication while creating an obligation for **version management and synchronized rollouts**. If service A runs the new version while B runs the old version, the system can still produce inconsistent results.

In distributed systems, you may need a policy service, versioned configuration, or authoritative data contracts. "One owner of knowledge" does not have to mean **one Java file imported by every process**, nor should you add a network call just to save three lines of code if it adds disproportionate risk.

## 11. Connection to Cohesion, Coupling, and Single Responsibility

Both smells reflect relationships among:

- **Cohesion:** do items inside one component genuinely serve a single responsibility?
- **Coupling:** when one component changes, are others forced to change because they know too many of its details?
- **Single Responsibility Principle:** a component should have **one meaningful reason to change** within its design boundary, not necessarily only one method.

With **Divergent Change**, multiple independent reasons to change live inside one component — a sign of weak cohesion.

With **Shotgun Surgery**, one responsibility or dependency is scattered across places — a sign of unclear knowledge boundaries causing changes to spread.

Yet not all coupling is bad. Components collaborating in a use case must interact. The goal is avoiding **unnecessary dependencies between decisions that could change independently**.

### When Is an Orchestrator Class Reasonable?

A `CheckoutApplicationService` can coordinate cart verification, fee quoting, inventory reservation, and payment requests. If the checkout flow changes, that class must change; that can align with its responsibility.

Problems emerge if that orchestrator itself implements **fee algorithms, email templates, inventory queries, and archival rules**, causing tiny changes in any policy to edit it.

## 12. Practical Workflow to Improve Structure

A lower-risk approach than hastily splitting or merging files:

### Step 1 — Pick One Meaningful Change

For example: raising free-shipping threshold; changing confirmation message; adding archival rule. State clearly **who has authority to decide** this change.

### Step 2 — Map Reasons and Locations of Change

List files that must change, distinguishing **policy logic** from **callers, tests, docs, and config**. Check whether one change forces editing multiple **independent implementations of the same rule**.

### Step 3 — Find Shared Conceptual Boundaries

If multiple places need the same policy, define inputs, outputs, exceptions, and effective timing. If one class holds multiple policies, group methods by **shared reason to change**.

### Step 4 — Write or Keep Regression Tests

Test boundary cases, exceptions, post-error states, call sites, and easily confused inputs. Do not use the algorithm itself as its own oracle.

### Step 5 — Refactor in Reviewable Steps

Move or extract logic, migrate callers to the new boundary, cross-check behavior, and remove old implementations when safe. Avoid simultaneously moving logic and changing policy without explanation.

### Step 6 — Check Dependencies and Operational Cost

Ensure no circular dependencies appear, no UI or infrastructure leaks into pure policy classes, and no excessive adapters/state appear. In multi-service systems, review versioning and rollout scope.

### Step 7 — Measure Outcome on the Next Change

Next time that rule changes, must multiple independent implementations still be edited? When email templates change, is the fee-calculation class untouched? Are tests and reviews more focused?

**Reducing code smells must be verified by cost of change and design clarity**, not merely fewer files or more classes.

## 13. Quick Decision Flowchart

```mermaid
flowchart TD
    A["A code change request"] --> B{"Must the same rule be edited in many places?"}
    B -->|Yes| C["Verify shared knowledge, contract, and owner"]
    C --> D{"Must they genuinely change together?"}
    D -->|Yes| E["Centralize policy / authoritative source"]
    D -->|No| F["Keep independent; avoid wrong merge"]
    B -->|No or unclear| G{"Does one class change for many independent policies?"}
    G -->|Yes| H["Split by responsibility and reason to change"]
    G -->|No| I["Insufficient signal; review context"]
    E --> J["Protect behavior with tests and dependency review"]
    H --> J
```

Do not apply the flowchart as a rigid rule. Domain documentation, module ownership, and deployment structure may make a different option more suitable.

## 14. Checklist When Reviewing Change-Axis Code Smells

| Question | Sign Worth Investigating |
| --- | --- |
| When one business policy changes, how many **implementations** must change? | Multiple places storing the same rule or constant themselves |
| Do those locations share the same owner and reason to change? | Likely knowledge duplication |
| Do any locations actually store **historical** values? | Must not recalculate using current policy |
| Must one class change independently for email, pricing, permissions, archival…? | Possible Divergent Change |
| Do methods in the class share real business invariants? | If yes, mechanical splitting can destroy cohesion |
| Is co-change history caused by one rule or simply the same feature? | Do not conclude from file/commit counts alone |
| Does the new boundary have a clear name and contract? | Avoid `CommonUtil` or `execute(Object)` |
| Were circular dependencies or synchronized rollout demands introduced? | Refactoring may have increased coupling |
| Are boundary values, errors, and side effects protected by tests? | Moving code risks altering behavior |
| Can the next change hit the right spot with less guesswork? | That is the goal of refactoring |

## 15. Applied Exercise: From a Small Change to the Right Structure

An order-management application shows two symptoms:

**Symptom A:** three components `CheckoutService`, `AdminPreviewService`, and `ScheduledQuoteJob` all contain the condition:

```java
return subtotalAfterDiscountVnd >= 500_000L ? 0L : 30_000L;
```

When raising the free-shipping threshold to 600,000 VND, one place was missed. Checkout charged differently from the admin preview tool.

**Symptom B:** class `OrderManager` has methods:

```java
long calculateShippingFeeVnd(...);
String formatConfirmationEmail(...);
boolean canArchiveOrder(...);
boolean canRefund(...);
```

Each method has its own rules. Almost every change to fees, notifications, archival, and refunds touches that class. Commit history shows changes to email templates frequently conflict with refund changes.

Perform the following:

1. **Name both likely code smells** and explain them using the **reason to change ↔ place of change** relationship, not class length.
2. For Symptom A, identify the exact **shared knowledge** being duplicated. Propose a clearly named Java API, after-discount VND input, output, and exception for negative inputs.
3. Write JUnit tests for **599,999**, **600,000**, and **600,001 VND** after the policy change. Also check whether a caller could accidentally pass pre-discount subtotal.
4. Suppose a historical invoice report stores a **charged** fee of 30,000 VND. Should it call the current policy when displaying history? Why or why not?
5. For Symptom B, propose responsibility groups to extract. What additional evidence should be read before deciding, and how does a proper orchestrator class differ from a class that "owns every rule"?
6. Draw the dependency diagram after refactoring. State where free-shipping, notification, archival, and refund rules belong; do not create an `AllBusinessUtils` holding all four.
7. If `calculateShippingFeeVnd(...)` is used by multiple independently deployed services, how will you manage policy version changes and verify consistency?
8. Explain why adding tests and updating docs in multiple files when changing the threshold **does not automatically** prove Shotgun Surgery.
9. Name one refactoring risk that alters behavior: losing exceptions, changing side-effect order, passing wrong inputs, or recalculating historical data.
10. Propose two criteria to evaluate refactoring success **after the next business change**.

**Hint:** good solutions are neither "dump all duplicates into one class" nor "every method gets its own file". Examine **knowledge ownership, reasons to change, contract boundaries, and behaviors that must be preserved**.

## Takeaways

**Shotgun Surgery** is a sign that **one reason to change forces edits to the same knowledge across many places**. **Divergent Change** is a sign that **one component is edited for multiple independent responsibilities**. Both increase comprehension, testing, and maintenance costs, yet are invitations to investigate rather than verdicts derived from file or method counts. Centralize genuinely shared rules, separate responsibilities that change independently, keep dependency boundaries clear, and protect behavior with tests. Good design lets **one decision be edited in the right place while unrelated decisions evolve with minimal entanglement**.
