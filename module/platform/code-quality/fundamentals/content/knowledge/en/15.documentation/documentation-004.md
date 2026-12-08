# Commenting Rationale Instead of Narrating Every Statement

## 1. Comments Add Value When They Provide Information Source Code Cannot Express

Readers usually understand a Java statement faster through variable names, data types, and control flow. For instance, seeing `remainingAttempts--`, they can recognize that the remaining retry count is being decremented. A comment `// Decrement remaining attempts` merely repeats what is already visible in the code. It adds words to read without adding knowledge.

What is harder are the **why** questions: why retry only twice? Why leave a timed-out transaction in a pending state instead of marking it failed? Why must one branch execute before another? Why keep accepting an old JSON field even though a new field exists? The answers may stem from business rules, compatibility constraints, incident lessons, or verified technical trade-offs. If unrecorded, someone coming later can easily "clean up" that code and accidentally break an important commitment.

In the `CODE_QUALITY_FUNDAMENTALS` module, the goal is to **understand the properties that determine whether source code is reliable, understandable, and easy to change**. Within the **Documentation** chapter, this lesson focuses on the principle: **prefer writing comments that explain rationale, assumptions, and non-obvious constraints rather than narrating each statement**.

A good comment helps readers distinguish **what can be changed freely** from **what must be preserved due to a specific commitment**. However, comments cannot rescue a tangled structure, cannot replace tests, and cannot make wrong behavior right merely by explaining it.

After this lesson, you will be able to:

- Distinguish comments that merely narrate code from comments that explain rationale and public contract docs.
- Write comments with sufficient context for unusual decisions, compatibility constraints, consistency, and error handling.
- Choose when to rename, extract a method, write a test, or write design docs instead of adding comments.
- Write Javadoc and Java comments so they do not contradict real behavior.
- Review and update comments as part of source code changes.

## 2. Distinguishing "What", "How", "Why", and "Contract"

Comments are often judged solely by length or quantity. A more useful approach is to check **what kind of information they carry and whether readers can get that information directly from the code**.

| Information Type | Question | Best Place to Express It |
| --- | --- | --- |
| **What — what it is doing** | Which check, addition, or call is this? | Method names, variable names, data types, and structure |
| **How — how it works** | What are the algorithm, data, and processing steps? | Source code, tests, algorithm docs when genuinely complex |
| **Why — why chosen** | Which constraint, trade-off, incident, or implicit rule makes this necessary? | Short comments, decision records, verified references |
| **Contract — what callers rely on** | What are valid inputs, outputs, exceptions, side effects, states? | Signatures, data types, Javadoc, API specs, and contract tests |

The "comment the why" rule **does not ban describing behavior**. Public APIs still need Javadoc stating what callers are allowed to expect, especially where Java types cannot fully express behavior. A tricky algorithm may also need annotations about invariants, phase splits, or edge cases. Yet **inside a method body**, where code clearly states every step, narrative comments quickly become noise.

Example:

```java
// Increment index by 1.
index++;

// Check if subtotal is greater than or equal to threshold.
if (subtotal.compareTo(freeShippingThreshold) >= 0) {
    // Set shipping fee to 0.
    fee = BigDecimal.ZERO;
}
```

Those sentences can be deleted without the reader losing any information. Meanwhile:

```java
// Current promo rule includes values equal to the threshold;
// changing >= to > will overcharge orders right at the boundary.
if (subtotal.compareTo(freeShippingThreshold) >= 0) {
    fee = BigDecimal.ZERO;
}
```

The second comment clarifies the **boundary that must be preserved**, though it is also worth considering: a test named `freeAtExactThreshold` can be stronger, longer-lasting evidence. Keep the comment if the boundary decision is commonly misunderstood; there is no need to repeat what tests and names already explain clearly enough.

## 3. Signs a Comment Only Narrates Source Code

### 3.1. Comments Repeating Statements Verbatim

```java
// Find user by ID.
User user = userRepository.findById(userId);

// Check if user is null.
if (user == null) {
    // Return false.
    return false;
}
```

These comments create an extra layer of text to maintain. If the implementation switches to `Optional<User>`, the old comments can become wrong or out of place. A better approach is clear naming and control flow, plus defining the "not found" contract at the appropriate boundary.

### 3.2. Comments Masking Vague Names

```java
// d is the number of days the customer has been a member.
if (d > 30 && !f) {
    // ...
}
```

If `d` can be renamed to `membershipDays` and `f` to `hasActivePromotion`, readers understand immediately at every usage site, not just at one comment line. Comments only need to retain what **cannot be accurately guessed from names**, such as "promotions cannot stack per contract terms".

### 3.3. Comments Describing Wishful Thinking Instead of Reality

```java
// Always processes payment exactly once.
gateway.charge(request);
```

This assertion does not prove the `charge` call is idempotent. If the client retries after a timeout, the gateway may execute two transactions. A comment asserting a non-existent guarantee is **more dangerous than having no comment**, because it creates false confidence.

Claims about safety, atomicity, consistency, or concurrency must be **enforced by design and verified by appropriate tests**, not merely written in a comment.

### 3.4. Redundant Comments Go Stale Easily

The more detailed line-by-line explanations exist, the more places must be updated during a refactor. Code may change while the author forgets to update the comment; later readers must choose whether to trust code or comment. Reduce duplicated information across places that have no verification check.

**Practical question:** If I delete this comment, does the reader lose an important rationale, assumption, constraint, or contract? If not, the comment should likely be deleted or its information moved into clearer names/types.

## 4. Situations Where You Should Explicitly State "Why"

Not every decision needs a comment. Prioritize places where **behavior looks unusual** or **someone editing might choose an approach that seems reasonable yet is actually wrong**.

| Situation | What a Valuable Comment Should Say | What Not to Just Say |
| --- | --- | --- |
| Hard-to-infer business rule | Who/which condition decides priority order or boundary | "Check first condition" |
| Backward compatibility | Which legacy clients/versions need this contract and when it can be removed | "For compatibility" with no scope |
| Third-party bug | Confirmed limitation and workaround | "Hack because SDK is buggy" |
| Concurrency | Invariant to preserve, why lock/transaction/unique key is needed | "Lock to avoid errors" |
| Timeout/retry | Why success or failure cannot be concluded when response is missing | "Retry on error" |
| Performance | Which measurement shows this path matters and what trade-off is made | "Use map for speed" |
| Security/authorization | Trust boundary and risk if the check is skipped | "Security check" |
| Historical data | Why old formats are still read and criteria for removing support | "Read legacy data" |
| Operations | Why state/audit must be persisted before a side effect | "Write log" |
| Time rules | Timezone, reference point, whether exact deadline is inclusive | "Check date" |

Example illustrating a compatibility constraint:

```java
// Mobile 2.x still sends "customer_id"; during the transition window,
// the API must accept both names. Remove the alias only after confirming
// supported versions no longer use the legacy field.
String customerId = firstNonBlank(
        payload.get("customerId"),
        payload.get("customer_id"));
```

Here, `firstNonBlank` is an illustrative function for the value-selection rule, with no implementation shown in the example. Production code must also define how to handle cases where **both fields are present with different values**; otherwise order-based selection can hide conflicting data. The comment explains why the alias exists; contract tests must guard reading the legacy data.

## 5. End-to-End Java Example: Commenting a Deadline Decision Instead of Narrating Comparisons

### 5.1. Requirement and Easy-to-Misunderstand Details

Suppose a system has a policy allowing **refunds within 72 hours from the moment payment is confirmed**. Under the **hypothetical business decision for this lesson**, a request created **exactly at expiration time** is still valid; after that moment, it is not.

Two non-obvious details:

1. The starting point is **when payment was captured/confirmed**, not when the user clicked the order button.
2. The boundary **includes** the exact expiration timestamp; swapping `isAfter` to `!isBefore` in the wrong place can invert the rule.

A version filled with narrative comments:

```java
// Create 72-hour duration.
Duration window = Duration.ofHours(72);
// Add duration to payment timestamp.
Instant deadline = capturedAt.plus(window);
// Check if evaluatedAt is after deadline.
return !evaluatedAt.isAfter(deadline);
```

These sentences describe syntax. They do not explain why payment capture time was chosen or why the boundary is inclusive.

### 5.2. Example With a Clear Contract and One Comment Explaining Rationale

Place the following Java 17+ code in `RefundWindowPolicy.java`:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RefundWindowPolicy {
    private static final Duration WINDOW = Duration.ofHours(72);

    private RefundWindowPolicy() {}

    /**
     * Checks whether a refund request falls within the 72-hour window
     * from when payment capture was confirmed.
     *
     * @param capturedAt timestamp of confirmed payment capture
     * @param evaluatedAt timestamp when the refund request is evaluated
     * @return true if evaluatedAt is in [capturedAt, capturedAt + 72 hours]
     * @throws NullPointerException if either timestamp is null
     * @throws IllegalArgumentException if evaluatedAt precedes capturedAt
     */
    public static boolean isRefundRequestWithinWindow(
            Instant capturedAt, Instant evaluatedAt) {
        Objects.requireNonNull(capturedAt, "capturedAt");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");

        if (evaluatedAt.isBefore(capturedAt)) {
            throw new IllegalArgumentException(
                    "Evaluation cannot precede captured payment");
        }

        Instant deadline = capturedAt.plus(WINDOW);

        // Policy applies inclusively to requests arriving right on the deadline.
        // Using isAfter excludes only requests arriving LATER than this mark.
        return !evaluatedAt.isAfter(deadline);
    }
}
```

In this example:

- The name `capturedAt` clarifies the starting point instead of a generic `createdAt`.
- The `Instant` type separates a point in time from `Duration`.
- Javadoc expresses the **public contract**: inputs, accepted interval, exceptions.
- The comment inside the method body explains **why an inclusive boundary is used**, something a modifier might otherwise change if looking only at the operator.
- The code self-expresses adding time and comparing, so statement-by-statement narration is unnecessary.

**Limitation of the example:** the `Duration.ofHours(72)` window is exactly 72 hours on a continuous timeline, which does not inherently equal "three calendar days" across all timezones and daylight saving shifts. If the business specifies working days, opening hours, or local calendar dates, a different model is required. Using `Instant.plus` with extreme values can also throw errors due to time-range overflow.

### 5.3. Tests Express the Rule More Precisely Than a Standalone Comment

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RefundWindowPolicyTest {
    private final Instant capturedAt =
            Instant.parse("2026-11-16T08:00:00Z");

    @Test
    void acceptsRequestAtExactDeadline() {
        Instant deadline = capturedAt.plus(Duration.ofHours(72));

        assertTrue(RefundWindowPolicy.isRefundRequestWithinWindow(
                capturedAt, deadline));
    }

    @Test
    void rejectsRequestImmediatelyAfterDeadline() {
        Instant afterDeadline = capturedAt.plus(Duration.ofHours(72))
                .plusNanos(1);

        assertFalse(RefundWindowPolicy.isRefundRequestWithinWindow(
                capturedAt, afterDeadline));
    }

    @Test
    void acceptsRequestBeforeDeadline() {
        Instant beforeDeadline = capturedAt.plus(Duration.ofHours(71));

        assertTrue(RefundWindowPolicy.isRefundRequestWithinWindow(
                capturedAt, beforeDeadline));
    }

    @Test
    void rejectsInvalidOrderOfTimePoints() {
        Instant beforeCapture = capturedAt.minusSeconds(1);

        assertThrows(IllegalArgumentException.class, () ->
                RefundWindowPolicy.isRefundRequestWithinWindow(
                        capturedAt, beforeCapture));
    }
}
```

Tests create executable evidence for the contract at the boundary. If someone changes `!evaluatedAt.isAfter(deadline)` to `evaluatedAt.isBefore(deadline)`, the exact-deadline case fails. Comments help readers understand the decision; tests help **detect changes that break the decision**. They complement rather than completely replace each other.

## 6. Javadoc Is Contract Documentation, Not a Place to Transcribe Code

Internal comments typically explain the rationale behind a choice. **Javadoc for public APIs** needs to provide what callers must know to use it properly. Thus Javadoc can describe *what* and *contract*, provided it gives details not already fully deducible from names and types.

Example:

```java
/**
 * Looks up a stored invoice by ID.
 *
 * <p>Not found is a normal outcome and returns Optional.empty().
 * Database access errors are never converted into Optional.empty().
 *
 * @param invoiceId invoice identifier; must not be null or blank
 * @return the invoice if it exists
 * @throws IllegalArgumentException if the ID is blank
 */
Optional<Invoice> findById(String invoiceId);
```

This snippet is a **contract outline**; `Invoice` and the implementation must be defined separately. It is helpful because it distinguishes "not found" from "data read failed". Without this, callers might treat every `Optional.empty()` as a missing invoice and silently ignore failures.

Information commonly worth documenting in Javadoc:

| API Characteristic | Valuable Information |
| --- | --- |
| Inputs | Meaning, units, valid values, whether `null` is accepted |
| Results | What is confirmed, how missing data is represented |
| Exceptions | Trigger conditions and how callers should react |
| Side effects | Database writes, event emissions, external system impact |
| Thread safety | Whether concurrent calls are safe or require synchronization |
| Asynchronous behavior | When it returns, whether the result means "accepted" or "completed" |
| Idempotency | What re-calling with the same request ID means |
| Compatibility | Which legacy behavior remains supported and its limits |

For public APIs, small usage examples can be more useful than many lines explaining internal statements. Do not turn Javadoc into a mirror of the implementation: algorithm changes that do not alter the contract should not force rewriting all documentation.

### 6.1. Notes on Java Comment Forms

- `// ...` suits a short rationale right next to a decision.
- `/* ... */` can suit multi-line notes, but should not be used to explain an entire method that could be split into meaningful parts.
- `/** ... */` is for Javadoc and carries API contract meaning; supports tags like `@param`, `@return`, `@throws`.
- Multi-line comments placed at a fixed spot can get separated from their code during refactoring; reviews must verify they still match the scope after edits.

Not every private method needs Javadoc, nor does every public API need long comments. Ask **what non-obvious commitments the caller must know**.

## 7. Recording Technical Decisions: Enough Context, Enough Evidence

Some rationales are larger than a single line of code. For instance: the team keeps an older adapter because mobile apps have long update cycles; the team picks an outbox pattern to avoid losing events between a write and a publish; or the team keeps a complex SQL query because a simpler approach caused measured load increases.

Comments should briefly explain at the point where behavior occurs, while **longer details** can live in an issue, ADR (*Architecture Decision Record*), runbook, or design document. A practical habit is creating a clear link between code and decision.

### 7.1. Structure for a Valuable Decision Comment

Consider four parts, writing only what is genuinely needed:

1. **Context:** what situation or constraint makes the current code non-obvious?
2. **Reason:** what risk or commitment needs protection?
3. **Limits:** when does this handling remain valid; which assumptions might change?
4. **Verification point:** which test, issue, metric, or document helps someone later re-verify it?

**Hypothetical** example regarding a third-party limitation:

```java
// Partner A may send duplicate callbacks within the retry window (per current
// integration contract). Must deduplicate using durably stored eventId;
// remove this logic only when a new contract guarantees different behavior with matching tests.
eventRepository.recordIfAbsent(eventId, eventPayload);
```

This example **does not prove by itself** that `recordIfAbsent` is truly atomic under concurrency: proper constraints and transactions are needed in the implementation. The comment explains why protection is needed; integration tests verify the execution boundary. In a real project, if a partner contract version number or stable internal doc link exists, link to it so later maintainers can verify.

### 7.2. Comments, Issues, and ADRs Serve Different Purposes

| Where Recorded | Suitable Information | Limitations |
| --- | --- | --- |
| Comment next to code | Rationale at the decision point, boundary conditions, edit warnings | Unsuitable for long history or multiple alternatives |
| Javadoc/API spec | Promises for callers, parameters, results, errors | Should not depend on implementation details |
| Well-named tests & fixtures | Executable examples of behavior and edge cases | Tests do not explain all business context |
| Issue / ticket | Incidents, discussion, evidence, assignee | Links can break or access permissions change |
| ADR | Architectural decisions, rejected options, trade-offs, and context | Must be linked when changes invalidate it |
| Runbook | How to observe, reconcile, recover during incidents | Must be updated alongside the running system |

Do not turn every variable assignment into an ADR. Create documentation heavy enough to match the **impact and reversibility difficulty** of the decision.

## 8. Comments Around Errors, Retries, and Concurrency Must Be Especially Accurate

Comments on code dealing with data and side effects heavily influence reliability. Careless phrasing easily causes readers to make wrong decisions during incidents.

### 8.1. Timeouts Do Not Prove Failure

Dangerous comment:

```java
// Timeout means the transaction was not processed.
catch (GatewayTimeoutException e) {
    return PaymentStatus.FAILED;
}
```

The gateway might have captured the funds and then lost the response. In a payment domain example, if the system has a reconciliation mechanism, a more accurate comment must clarify:

```java
// Timeout cannot determine whether the payment gateway processed the transaction.
// Keep pending reconciliation status; retry only via verified idempotency mechanism.
catch (GatewayTimeoutException e) {
    return PaymentStatus.PENDING_RECONCILIATION;
}
```

The snippet **illustrates a branch**; `PaymentStatus` and `GatewayTimeoutException` are assumed to exist in the application. For real safety, the pending state must be durably persisted, a reconciliation process must exist, and idempotency keys must be enforced by the receiver. A comment cannot substitute for those mechanisms.

### 8.2. Operation Order and Atomicity

Comment:

```java
// Save order before publishing event to prevent data loss.
repository.save(order);
messagePublisher.publish(order.createdEvent());
```

This sentence can mislead: if `save` succeeds and the process crashes before `publish`, **the event can still be lost**. If business requirements forbid losing events, a transactional outbox or equivalent recovery strategy may be needed, along with process-restart tests.

A valuable comment here must state the **invariant and guarantee mechanism**, rather than praising statement order as safe. For example, once an outbox is genuinely implemented:

```java
// Persist order and outbox record in the same transaction so a worker can
// republish the event after a restart. Consumers must still handle duplicates safely.
orderRepository.save(order);
outboxRepository.append(order.createdEvent());
```

The snippet above only illustrates two calls **assuming they share a single transaction**. If the transaction boundary does not exist or does not cover both, the comment becomes false. Correctness must be proven by transaction configuration, storage design, and integration tests.

### 8.3. Documenting Reasons for Security Conditions

A branch may have to check permissions **before** querying or returning data so the existence of a resource is not leaked to unauthorized users. Comments can state the protection goal, but must never contain secrets, tokens, API keys, or unnecessary exploitation details.

Example:

```java
// Check access scope before building response because both the content
// and the existence of the resource belong to the authorization boundary.
authorization.requireAccess(currentUser, documentId);
Document document = documentRepository.load(documentId);
```

Choosing between returning 403 or 404 still depends on the specific security contract; tests are needed to ensure info does not leak via other error paths. Comments only clarify the rationale; they do not prove the system has plugged all leaks.

## 9. When Code Is Hard to Read, Fix the Code Before Writing Long Comments

Comments are often used as a "band-aid" for vague names or a method doing too much.

```java
// s is subtotal before tax; f indicates promotion eligibility.
// If f then check s greater than 100 and continue ...
if (f && s.compareTo(LIMIT) > 0) {
    // ...
}
```

If this can be changed to:

```java
boolean eligibleForPromotion =
        hasActivePromotion &&
        subtotalBeforeTax.compareTo(promotionThreshold) > 0;

if (eligibleForPromotion) {
    // ...
}
```

then many comments become unnecessary. Once names are clear enough, tests are still needed, and a sentence explaining **why the threshold excludes equality** may still be worthwhile if that is an unusual decision.

### 9.1. When Is Extracting a Method Helpful?

A multi-step block can become clearer when split into methods by responsibility:

```java
validateOrder(command);
reserveInventory(command);
recordAcceptedOrder(command);
```

However, splitting into `part1()`, `part2()`, `part3()` or creating many classes merely to avoid comments does not automatically improve code. Method names must convey **real rules or intent**, and splitting must not break transactions, ordering, or consistency.

### 9.2. When Are Comments Still Necessary?

- A standard yet hard-to-recognize algorithm can benefit from naming the algorithm, invariants, and referencing a reliable source.
- A compatibility workaround may have clear names yet **why it cannot be removed yet** still needs a comment.
- A condition-priority rule might live in a decision table; a short comment linking to the table helps if the logic looks counter-intuitive.
- An optimization with a trickier structure than usual may need a link to measurements to prevent someone from "simplifying" it and hurting performance.
- A data recovery path may need to explain why an intermediate state is accepted and who owns follow-up handling.

**Do not optimize for comment length.** Information that helps the editor make the right decision is the value to optimize for.

## 10. TODO, FIXME, and Workarounds: State Completion Criteria, Not Vague Promises

`TODO` or `FIXME` notes can be useful when intentional follow-up work remains. Yet `// TODO: fix later`, `// HACK`, or `// optimize someday` fails to tell anyone which bug, how severe, or when it can be removed.

Instead of:

```java
// TODO: remove old stuff.
useLegacyCustomerField(payload);
```

You can write, if a real plan exists:

```java
// TODO(COMPAT-42): remove customer_id alias once all supported client
// versions have migrated to customerId; verify usage metrics before
// deleting and update contract tests for the transition path.
useLegacyCustomerField(payload);
```

`COMPAT-42` in the example is a **hypothetical work item ID**. Never invent fake ticket IDs in real projects; use existing links or identifiers. If no formal plan exists yet, state the risk and who must confirm directly, rather than inventing a removal date.

### 10.1. Distinguish Intentional Workarounds From Unfixed Bugs

| Note Type | When Useful | Minimum Information |
| --- | --- | --- |
| `TODO` | Controlled deferred work | Condition to act, reason for deferring, tracking reference |
| `FIXME` | Known defect needing repair | Consequence, trigger condition, bug link, and priority |
| Workaround | Forced detour due to confirmed limitation | Specific limitation, risk, removal condition |
| Compatibility note | Preserving old behavior for supported callers/data | Dependent audience, how to measure when safe to stop |
| Performance note | Complex structure due to measured bottleneck | Workload, hypothesis, results, or where to find report |

Never let a TODO substitute for fixing a critical bug causing financial or data loss. Comments can document technical debt, but **accepting risk must have an owner and proper prioritization process**.

## 11. Comments Are Data That Must Be Maintained With Behavior

Comments can go **stale** in many ways: thresholds change, legacy APIs are sunset, an SDK fixes a bug, tests change, or the original design explanation no longer holds.

A good workflow when modifying code:

1. **Read existing rationale:** identify conditions, incidents, or commitments that drove the design.
2. **Verify the rationale still holds:** check approved contracts, related tests, and operational data if the change depends on them.
3. **Update code and comments in the same change:** do not leave comments describing deleted branches or old results.
4. **Update tests and contract docs:** if behavior changed intentionally, express the change clearly.
5. **Delete unneeded comments:** when names/types/method extraction express enough or the reason no longer exists.
6. **Keep history in the right place:** if long context still has value, link to a decision doc instead of stuffing entire history into a method body.

### 11.1. Comment and Code Contradict: Which Do You Trust?

When you see:

```java
// Excludes exact deadline.
return !evaluatedAt.isAfter(deadline);
```

Current code **includes** the deadline, while the comment says the opposite. Do not pick a side by gut feeling. Check the confirmed contract, boundary tests, business decisions, and actual system behavior. Then fix the logic or fix the comment (or both) so they align.

A wrong comment can linger for a long time because the compiler does not check it. Hence **reviewing comments is reviewing part of the knowledge contract**, not just proofreading spelling.

### 11.2. When Do Comments Include Measurements?

Example:

```java
// On workloads filtering tens of thousands of records, benchmarks showed
// linear search taking substantial CPU; keep this index on the hot path.
// Check the corresponding release performance report before changing.
Map<String, Account> accountById = buildIndex(accounts);
```

This is a **comment template**, not a claim about a benchmark run in this lesson. In real code, link to a measurement report with version, dataset, environment, and concrete results. Avoid unverifiable claims like "100x faster" without knowing the workload, JVM, or measurement method.

If the optimization no longer delivers benefit or memory costs have changed, both the comment and design must be revisited.

## 12. Comment Review Process Using Concrete Questions

In a pull request, read comments as someone who will maintain the code months later.

| Review Question | How to Evaluate |
| --- | --- |
| Does the comment say something code doesn't already show? | If it just repeats syntax, consider deleting or renaming code |
| Does it explain why an unusual decision was made? | States constraints, impact of change, or exception conditions |
| Does it claim something that was verified? | If it says "atomic", "deduplicated", "always true", demand evidence |
| Is there enough context to re-verify? | When needed, links to real tests, contracts, issues, or ADRs |
| Accurate for the code version after changes? | Compare every branch and boundary against the annotation |
| Any sensitive info leaked? | No tokens, personal data, or secrets in comments |
| Is the comment long because the design is hard to follow? | Consider splitting responsibilities, meaningful names/types |
| Are boundary values and precedence described? | For error-prone logic, add tests to protect them |
| Can callers trust the Javadoc? | Parameters, results, errors, and side effects match real behavior |
| Any ownerless or open-ended TODOs? | Clarify risk, owner, or completion criteria |

A review note more actionable than "comment isn't good" is:

> "The comment says timeout means the transaction failed, but the payment gateway may have processed it before the response was lost. Clarify the unknown-state contract and add reconciliation tests; don't just reword the text."

What matters is that the reviewer spots the **design risk behind the comment**, not just polishing prose phrasing.

## 13. Practice Exercises

### Exercise 1 — Removing Narrative Comments

Given the snippet:

```java
// Set total to 0.
BigDecimal total = BigDecimal.ZERO;
// Loop through items.
for (LineItem item : items) {
    // Add item price to total.
    total = total.add(item.price());
}
```

Delete comments that add no information. Then explain why you still need to verify whether `price()` is truly the line-item subtotal or just a unit price. Should you rename or fix the calculation before writing a comment?

### Exercise 2 — Adding Rationale for a Date Boundary

An API allows cancelling a hotel booking up to 18:00 in the property's timezone. Code currently uses `localTime.isAfter(deadline)` to reject, and an editor plans to change it to `!localTime.isBefore(deadline)`.

Write a comment or Javadoc clarifying **whether exactly 18:00 can be cancelled**, distinguish `LocalTime` from an actual instant when timezones are involved, and propose two tests at the exact deadline and after the deadline.

### Exercise 3 — Comments Creating False Confidence

Snippet:

```java
// Transaction guarantees email is sent only once.
emailClient.send(message);
```

Analyze why the claim is ungrounded when network timeouts or service restarts occur. Rewrite an honest comment about **what is not yet guaranteed** and state what tests/redesign are needed to achieve deduplication.

### Exercise 4 — Long-Term API Compatibility

A serializer still outputs the field `customer_id` even though the new API uses `customerId`. A developer wants to delete the old field because it "doesn't follow naming conventions".

Write a short comment explaining the compatibility constraint and conditions to remove the old field, and propose a contract test for legacy clients. If it is unknown which clients still depend on it, how should the comment express that uncertainty?

### Exercise 5 — Actionable TODO

Given `// TODO: optimize this` next to code processing 20 records per request. Describe the evidence needed before optimizing, rewrite the note in the form of **hypothesis, measurement, and revisit threshold**, or decide to delete the TODO if no real problem exists.

### Exercise 6 — Stale Comment After Refactoring

A method changed from reading the database directly to calling a partner API, yet its Javadoc still promises "returns `Optional.empty()` when no record exists; all I/O errors are retried three times". The new API can time out with an indeterminate outcome.

Identify which documentation is wrong, what must be asked of the new provider, which states callers need to distinguish, and which tests prove the updated contract.

### Exercise 7 — Comment or Test?

Code has a comment "never allow negative inventory", yet updates are performed via a read-then-write sequence without concurrency constraints. Propose a data design change, the type of test to add, and a short comment explaining **why atomic updates/constraints are used** rather than repeating the method name.

For each exercise, answer along three criteria: **what the code already expresses**, **what rationale/contract is missing**, and **how to verify the commented claim is actually true**.

## 14. Takeaways

- **Source code should clearly state what it does** through names, types, and control flow; comments should not just narrate statements.
- **Valuable comments state why**: business constraints, compatibility, error handling, precedence order, workarounds, or technical trade-offs.
- **Public Javadoc is an important exception to the "only write why" rule**: it must also describe the input, result, error, and side-effect contract callers have a right to rely on.
- **Do not use comments to replace correctness mechanisms**: idempotency, transactions, access control, recovery, and concurrency must be enforced, tested, and observed.
- **If you have to explain every line, revisit the code**: clear names, single-purpose methods, domain types, and tests are usually more effective than a layer of long comments.
- **TODOs must be operationally meaningful**: state reason, risk, completion criteria, and tracking reference when needed, not just a "fix later" promise.
- **Comments must be maintained** alongside code and docs. A wrong annotation can harm reliability more than a missing one.
- **Tests and comments complement each other**: comments help understand choices; tests detect when committed behavior is changed.

A good comment answers the question a future maintainer will have to ask: **"If this looks strange or more complex than necessary, what will break if I change it?"** When the explanation is accurate, verifiable, and placed appropriately, documentation becomes a useful part of **reliable, understandable, and changeable** source code.
