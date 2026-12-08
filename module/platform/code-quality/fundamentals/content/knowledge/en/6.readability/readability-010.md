# Comments Explaining Rationale, Assumptions, and Limitations

Code can be written cleanly with clear variable names and still leave maintainers asking: **“Why was it done this way?”**. For example, why must promotion deadlines be evaluated using Vietnam dates rather than UTC? Why hasn't linear search been replaced with a `HashMap`? Can a method be called concurrently, and what scope lies outside its responsibility?

In the **Readability** chapter of `CODE_QUALITY_FUNDAMENTALS`, this lesson focuses on using **code comments** to preserve information that cannot be easily deduced by reading statements alone: **rationale (why)**, **assumptions**, and **limitations**. This is part of source code quality: code that is reliable, easy to understand, and easy to change must tell readers not only *what* the program does, but also *why a choice makes sense and when that choice stops being valid*.

> **Core principle:** Prefer writing code that expresses **what it is doing**; use comments to add **context, decisions, assumptions, and boundaries** that code cannot easily convey on its own.

## 1. Comments Should Add Information, Not Restate Code

Look at this Java snippet:

```java
int feeVnd = 30_000;
// Set fee to 0 when the customer is VIP.
if (isVipCustomer) {
    feeVnd = 0;
}
```

The comment merely repeats what is obvious from the condition and assignment. Readers still do not know **why** VIP customers get free shipping: business policy, a trial campaign, or a temporary exception?

If policy confirms that **VIP customers always receive free shipping**, reflect that with clear naming and record only helpful context:

```java
// Shipping policy prioritizes VIP customers even for orders below the free-shipping threshold.
if (isVipCustomer) {
    return 0;
}
```

In this example, the comment preserves a detail someone might miss when later adding an order-threshold condition: VIP free shipping **does not depend on order total**.

Still, if a method name or policy object is already clear and the rule is formally stated in a domain contract, that comment may be unnecessary. **There is no quota saying “every block must have a comment”.**

| Low-value comment | Issue | How to improve |
| --- | --- | --- |
| `// Increment i by 1` right above `i++` | Repeats the statement | Delete the comment |
| `// Validate` above a long, cryptic condition | Does not explain actual rules | Name conditions, extract methods, describe non-obvious rules |
| `// Calculate result` | Too vague | Explain formula, units, or assumptions if needed |
| `// Do not touch this` | Forbids edits without reasons | State constraints, verification steps, and blast radius |
| `// Fix later` | Unclear what, why, or when | Record concrete issue and review criteria if needed |

A practical test: **If removing a comment leaves the code's full meaning intact, the comment may be redundant.** Conversely, if removing it loses an important business constraint or technical rationale, the comment carries knowledge worth keeping.

## 2. Three Kinds of Information That Belong in Comments

### 2.1. Rationale: Why Was This Approach Chosen?

Source code usually shows *how* something is done, not *which alternatives were considered*. Rationale comments fit well when a decision looks strange, invites risky “re-optimization”, or depends on external context.

Example:

```java
// Partner API caps requests at 20 SKUs each.
// Linear scan keeps validation simple; if this limit increases,
// re-measure latency before switching to a HashMap index.
for (String requestedSku : requestedSkus) {
    // ... compare against the small bounded catalog.
}
```

Here, the comment answers three things: **real constraint**, **reason for the choice**, and **condition to revisit**. Yet if code does not enforce or upstream layers do not guarantee the 20-SKU limit, this explanation is only an *unverified claim*. A comment never makes an assumption true.

Reasons commonly worth recording include:

- Compatibility with legacy formats or protocols during a migration window.
- Choosing a simpler algorithm because input scale is verified to be small.
- Keeping a special check for a rare business rule.
- Choosing operation order to preserve data consistency.
- Working around a confirmed quirk in an external library or service.

Never leave `// performance` or `// business requirement` as the sole explanation. Maintainers need to know *which constraint* and *the impact of changing it*.

### 2.2. Assumptions: What Must Hold True for the Code to Work?

An **assumption** is a condition that an algorithm or design relies on—for example, a sorted list, unique SKUs, bounded inputs, server-assigned timestamps rather than client-supplied ones, or a method invoked only while holding a synchronization lock.

A comment might note:

```java
// priceBySku is built from a validated catalog: each SKU appears once.
// If the data source allows duplicate SKUs, the price selection rule must be redefined.
long price = priceBySku.get(sku);
```

However, this is **unsafe if `sku` is missing**: `Map.get` can return `null`, and unboxing to `long` throws `NullPointerException`. Thus comments never replace contracts or error handling. When an input might omit a SKU, validate and fail clearly:

```java
Long price = priceBySku.get(sku);
if (price == null) {
    throw new IllegalArgumentException("Unknown SKU: " + sku);
}
long priceVnd = price;
```

Assumptions can be expressed in multiple places; pick the right mechanism:

| Assumption type | Best expressed via |
| --- | --- |
| Non-null inputs, positive quantities | Data types, input checks, validation, and tests |
| Catalog requires unique SKUs | Data constraints or validation at catalog creation; tests |
| Method checks only time window, not stock | API name, Javadoc on responsibility scope |
| Timestamps follow agreed business time zone | Named constant, rationale comment, boundary tests |
| Component is safe only for single-threaded calls | Clear concurrency contract; design enforcement where possible |

**Critical assumptions that code can check should be checked in code.** Writing “list is never `null`” without enforcement is a subtle bug source. If another layer guarantees the condition, state **which layer is responsible** rather than merely claiming “always true”.

### 2.3. Limitations: What Does This Solution Not Cover?

A **limitation** states the scope an implementation is designed to handle, unsupported cases, or conditions under which a decision expires.

Example:

```java
/**
 * Checks the date range during which a promotion code applies.
 *
 * <p>Checks timing only; customer eligibility, applicable items, and usage
 * limits must be verified in another step of the checkout flow.
 */
boolean withinPromotionWindow(Instant submittedAt) {
    // ...
}
```

This comment prevents a common misuse: callers mistaking `true` for “the order definitely qualifies for the promotion”.

Limitations are no excuse for broken behavior. If the application requires a method to be thread-safe under concurrent calls, a comment saying “concurrency not handled” **does not replace fixing the code**. Limitations that risk violating requirements must be addressed according to risk, not merely documented.

## 3. Complete Java Example: Why Evaluate Promotion Deadlines in Vietnam Time?

Suppose a store states an **illustrative business requirement**:

> Promotion applies from the start of 01/11/2026 through the end of 30/11/2026 on the Vietnam calendar. Evaluation time is when the system records the order request.

We need a Java method answering: does a given `Instant` fall inside the promotion window?

### 3.1. Version Lacking Context

```java
import java.time.Instant;

final class PromotionWindow {
    static boolean isActive(Instant submittedAt) {
        return !submittedAt.isBefore(
                    Instant.parse("2026-10-31T17:00:00Z"))
                && submittedAt.isBefore(
                    Instant.parse("2026-11-30T17:00:00Z"));
    }
}
```

This code may produce the right result for the illustrative requirement, since Vietnam uses UTC+07:00 on those dates. However, timestamps `17:00:00Z` look suspicious: why is November 1 represented as October 31? Is the end boundary inclusive? What if the campaign expands to another market?

Someone reading it might “clean it up” to `2026-11-01T00:00:00Z` and accidentally alter the business rule.

### 3.2. Version Showing Intent, Assumptions, and Limitations

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

final class PromotionWindow {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    private static final LocalDate START_DATE =
            LocalDate.of(2026, 11, 1);

    private static final LocalDate END_DATE =
            LocalDate.of(2026, 11, 30);

    /**
     * Checks whether the order submission timestamp falls within the promotion window.
     *
     * <p>Checks timing only; does not validate customer eligibility,
     * applicable products, or remaining redemption counts.
     *
     * @param submittedAt system-recorded order timestamp, must not be null
     * @return true if it falls on a date from START_DATE through END_DATE
     */
    static boolean isActive(Instant submittedAt) {
        Objects.requireNonNull(submittedAt, "submittedAt");

        // Promotion is published by CALENDAR DATE in Vietnam; evaluating UTC dates
        // would shift start/end boundaries relative to what customers see.
        LocalDate businessDate =
                submittedAt.atZone(BUSINESS_ZONE).toLocalDate();

        return !businessDate.isBefore(START_DATE)
                && !businessDate.isAfter(END_DATE);
    }
}
```

In this snippet:

- **Variable and constant names** express *what is being computed*: business date, start date, end date, business time zone.
- **Javadoc** states the method's *contract and scope*: input requirement, meaning of `true`, and checks **outside its responsibility**.
- **Inline comment** explains *why* `Instant` is converted to `LocalDate` in `BUSINESS_ZONE` before comparing—something hard to infer from syntax alone.
- **`Objects.requireNonNull`** enforces a necessary precondition rather than merely commenting “must not be null” and hoping callers obey.

`Instant` represents an absolute point in time. `LocalDate` represents a calendar date without a time zone. Calling `atZone(BUSINESS_ZONE)` answers “which **date is it for the store** at this instant?”. Thus November 1 and November 30 in the requirement are expressed exactly as users understand them.

This code does not guarantee `submittedAt` is a trusted server-assigned timestamp. If clients could supply arbitrary timestamps, the ingestion layer must validate or record the timestamp per business policy. That is a **data-source assumption**, handled at the proper boundary.

### 3.3. Boundary Tests Proving What the Comment Explains

The following JUnit 5 cases use the illustrative policy and time zone above:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class PromotionWindowTest {
    @Test
    void usesVietNamCalendarDatesIncludingBothEndpoints() {
        // 23:59:59 on Oct 31 in Vietnam: not started yet.
        assertFalse(PromotionWindow.isActive(
                Instant.parse("2026-10-31T16:59:59Z")));

        // 00:00:00 on Nov 1 in Vietnam: starts.
        assertTrue(PromotionWindow.isActive(
                Instant.parse("2026-10-31T17:00:00Z")));

        // 23:59:59 on Nov 30 in Vietnam: still active.
        assertTrue(PromotionWindow.isActive(
                Instant.parse("2026-11-30T16:59:59Z")));

        // 00:00:00 on Dec 1 in Vietnam: expired.
        assertFalse(PromotionWindow.isActive(
                Instant.parse("2026-11-30T17:00:00Z")));
    }
}
```

Comments in the test clarify the **business meaning of otherwise cryptic UTC timestamps**. They do not repeat `assertTrue` or `assertFalse`. Test outcomes supply concrete proof of the rule, alerting maintainers if an edit accidentally shifts the dates.

**Role distinction:** Comments explain *why* Vietnam calendar dates are used; tests detect whether *behavior changed unexpectedly*. Both supplement clear variable names, without replacing requirement verification.

### 3.4. What Must Change When Assumptions Change?

If the store later expands promotions to multiple regions, a fixed `BUSINESS_ZONE` may no longer fit. The team must clarify which time zone each campaign uses and turn it into configuration or a clearly contracted input. When business rules change, update **code, tests, and related comments/Javadoc in the same change**.

Leaving an outdated comment “promotions always use Vietnam time” after launching international campaigns makes documentation **contradict behavior**. A wrong comment can be worse than no comment because it leads readers to trust a constraint that no longer exists.

## 4. Choosing the Right Place for Comments

Place information as close as possible to the decision it explains, while avoiding duplicating the same rule across dozens of files.

| Location | When appropriate? | Content to prioritize |
| --- | --- | --- |
| **Inline comment** | A branch or special handling has a non-obvious reason | Context, invariants, risks of “simplifying” |
| **API Javadoc** | Callers need the contract of a class, method, or type | Parameters, returns, error cases, assumptions, scope, guarantees |
| **Class/module comment** | Readers need overall component responsibility or boundaries | Design rules, what belongs / does not belong in the module |
| **Clearly named test** | Key behavior, boundary condition, or non-obvious rule | Behavior verification; comments only explain unusual test data |
| **ADR/design doc** | Cross-component decisions, trade-offs, or operations | Considered options, impacts, evidence, revisit conditions |

For Java APIs, Javadoc is the standard way to publish information for callers:

```java
/**
 * Looks up price by SKU in a validated catalog.
 *
 * <p>The catalog must have unique SKUs. If the requested SKU is missing,
 * this method throws IllegalArgumentException rather than returning a default price.
 *
 * @param sku product SKU, non-null and non-blank
 * @return product price in VND
 * @throws IllegalArgumentException if SKU is invalid or does not exist
 */
long priceOf(String sku) {
    // ... illustrative implementation.
    throw new UnsupportedOperationException("Example only");
}
```

This is an **illustration of Javadoc structure**, not a completed pricing method. In real code, the contract must match actual validation and behavior; you cannot write thorough Javadoc and leave the method throwing `UnsupportedOperationException`.

Comments on a **public interface** should be stable and concrete enough that callers do not need to read the implementation. Conversely, for a simple local variable, good naming is usually more effective than adding Javadoc or annotations.

## 5. Comments About Assumptions Should Lead to Risk Control

Breaking certain assumptions can cause silent failures, wrong calculations, or wide user impact. In such cases, comments should accompany proper technical safeguards.

### Example A: Units of Measurement

```java
// timeoutMs is in milliseconds (partner API unit), not seconds.
long timeoutMs = 1_500L;
```

Unit information matters; however, a comment alone is not enough to prevent mix-ups. A clearer type can be used:

```java
import java.time.Duration;

Duration requestTimeout = Duration.ofMillis(1_500);
```

`Duration` reduces the risk of confusing milliseconds and seconds wherever time types are supported. A comment still helps if **1,500 ms** comes from a non-obvious external limit, such as the system's latency budget. In that case, record the source or scope of the limit rather than restating the unit conversion.

### Example B: Ordering and Concurrency

```java
// Must only be called while the caller holds the lock for orderId.
void updateState(String orderId) {
    // ...
}
```

This comment can be vital yet does not enforce concurrent access safety. If forgetting the lock corrupts state, examine API design, appropriate synchronization, transactions, or concurrency controls. An unenforced, untested contract is easily broken when maintainers edit code.

### Example C: Data Limits

```java
// Supports catalogs of at most 30 products; algorithm is O(n^2).
// Re-evaluate complexity if used for larger catalogs.
```

This limitation note is useful **only when** the 30-item cap is actually enforced somewhere and O(n²) truly meets performance targets. Without input validation or measurements, the comment makes an ungrounded claim. Add boundary validation, max-size tests, and benchmarks when needed.

## 6. Writing Comments for Workarounds and Technical Debt

Sometimes a project must keep a suboptimal implementation due to compatibility requirements, schedule constraints, or vendor dependencies. A comment saying “do not touch” fails to tell future maintainers **when the workaround can be removed**.

Suppose the system temporarily reads two event formats during a migration:

```java
// Temporarily accept both V1 and V2 events while partners still send V1 during
// migration. Revisit once monitoring confirms V1 traffic has stopped.
// Removal criteria: all producers migrated to V2 and integration tests pass.
if (eventVersion == 1) {
    return parseLegacyEvent(payload);
}
return parseCurrentEvent(payload);
```

This comment states **why the legacy branch stays**, **what situation is supported**, and **the removal condition**. The snippet assumes `parseLegacyEvent` and `parseCurrentEvent` exist and `eventVersion` is validated.

`TODO` or `FIXME` comments can help if made concrete:

- `TODO: Verify V1 event count on dashboard before removing legacy adapter. Tracked in issue PROJ-123.`
- `FIXME: Missing tests for unknown outcome when payment API times out. Add before enabling automatic retries.`

The issue ID here is just an **example of linking work**, not a real issue reference. In a real project, use actual tracked work items with owners.

**Never let comments be the sole record of project-level decisions.** High-impact issues belong in tickets, design docs, or Architecture Decision Records (ADRs). Comments should hold only the immediate context needed at the edit point and point to detailed docs when appropriate.

## 7. Biggest Risk: Outdated Comments Becoming False

Code gets compiled and tested; comments are rarely checked for truthfulness by machines. When implementation changes without updating annotations, a once-accurate comment turns into misinformation.

Example:

```java
// List is always sorted ascending by creation date.
List<Order> orders = repository.findRecentOrders();
```

If `findRecentOrders()` has no ordering guarantee in its contract, the comment creates false confidence. If the repository query later changes, a binary search relying on sorted order could silently return wrong results.

The right response is:

1. Verify whether ordering is truly a mandatory requirement.
2. If yes, make the contract explicit in the API or sort data in the responsible layer.
3. Add tests whenever ordering determines correctness.
4. Rewrite the comment to describe **why ordering is needed** and which layer guarantees it.

**A good comment must be treated as part of the code change.** When refactoring, changing rules, or removing a workaround, review related comments just as you review tests and API contracts.

Be especially skeptical of absolute claims like “always safe”, “never null”, “100% thread-safe”, or “cannot fail”. If a guarantee cannot be enforced, describe specific conditions and how violations are handled.

## 8. Security and Readability: Do Not Put Everything in Comments

Comments live inside source repositories, may be shared more broadly than operations staff, and persist long-term in Git history. Therefore:

- **Never put secrets** such as passwords, tokens, API keys, signing keys, or sensitive internal access details into comments.
- **Never copy real customer data** to illustrate bug reports or business rules.
- **Never use comments to justify dangerous behavior**. Writing “skip permission check for speed” does not turn a security vulnerability into a valid trade-off.
- **Never state assumptions as absolute guarantees** without enforcement or verification.

Risk details may need to be documented and tracked, yet storage location and detail level must follow data-protection policies. In source code, describe **necessary rules and technical impacts** without embedding sensitive data.

## 9. Workflow for Writing and Reviewing Comments

When encountering confusing code, do not immediately slap a comment on it. Check in this order:

1. **Read the code's purpose.** Can it be clarified via method names, variables, data types, or splitting a complex block?
2. **Identify missing information.** Are readers missing rationale, assumptions, boundary conditions, scope, or rule origin?
3. **Verify the explanation.** Is there evidence from requirements, API contracts, benchmarks, tests, or design constraints?
4. **Write a short comment where it helps most.** Focus on consequences of changing the decision and facts syntax cannot express.
5. **Enforce checkable assumptions.** Never use comments instead of `null` checks, validation, tests, or concurrency controls.
6. **Document limitations and review criteria if applicable.** For temporary choices, state stop criteria or migration triggers.
7. **Review comments alongside every code edit.** Update or delete stale comments; avoid keeping two conflicting sources of truth.

A constructive code review exchange might look like:

> **Reviewer:** “Why convert `Instant` to Vietnam time before checking expiration? Is that a business rule?”

> **Author:** “Yes. Customers see the promo valid through the end of Nov 30 in Vietnam time. I'll document this assumption at the date conversion and add a test at 00:00 on Dec 1.”

The outcome of that conversation is not merely an extra comment line. It clarifies the **contract**, the **behavior guarded by tests**, and **where to revisit if expanding to new markets**.

## 10. Practice Exercises

### Exercise 1: Pick the More Useful Comment

Given:

```java
if (isLegacyClient) {
    response = toVersion1Response(data);
}
```

Which comment would you choose?

A. `// Check if legacy client.`

B. `// Keep V1 format for un-upgraded clients; removing this branch depends on the published V1 support end date.`

**Hint:** B is more valuable because it states compatibility rationale and removal criteria. Still, verify the V1 support policy and how legacy clients are detected in the real system.

### Exercise 2: Spot Hidden Assumptions

```java
int median = sortedValues.get(sortedValues.size() / 2);
```

Which assumptions need clarification?

**Hint:** The list must be non-empty and sorted in the expected order. For an even number of elements, picking the upper middle item may **not** match the product's definition of median. Beyond commenting, enforce preconditions and clarify the algorithm contract.

### Exercise 3: Can a Comment Fix a Bug?

```java
// orderId will never be null.
return orderId.trim();
```

If `orderId` comes directly from an external request, is the comment sufficient?

**Hint:** No. Validate or use reliable input validation before calling `trim()`. A comment is only meaningful when stating where the contract is already enforced or why this layer can rely on it.

### Exercise 4: When Must a Comment Be Removed?

Initially the system sold only in Vietnam and had a comment: “All promotions follow Vietnam time.” Six months later, campaigns support local time zones per market.

**Hint:** Code, contracts, tests, and related comments must all be updated. A past true explanation is false for the new behavior. If a Vietnam-only promotion still exists, narrow the explanation to the exact component enforcing that rule.

### Exercise 5: Is a Temporary Decision Clear Enough?

```java
// TODO: optimize later.
return products.stream().filter(p -> p.id().equals(id)).findFirst();
```

**Hint:** No. You need list scale, performance targets, why no index is used yet, impact, and re-evaluation triggers. If data is small and there is no performance issue, you may even **delete the TODO** and keep the simple implementation rather than inventing imaginary technical debt.

## Key Takeaways

**Comments worth keeping explain what is hard to infer from code: rationale for choices, required assumptions, and scope limitations.** Variable names, structure, data types, and tests should clarify behavior; comments add context and consequences of change. Critical assumptions should be enforced or verified at the proper layer rather than merely claimed in prose.

Write comments accurately enough so colleagues know **when a change is safe**, and update them when requirements change. That way, source code is not only readable today, but remains **reliable and maintainable** through future iterations.
