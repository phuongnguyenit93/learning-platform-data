# Comments Compensating for Intent Not Expressed in Code

A developer opens an order-processing method and sees:

~~~java
// Same-day delivery only for paid orders with sufficient stock,
// inside service area, not on hold, and received before 3 PM.
if (a && b && c && !d && t.isBefore(LocalTime.of(15, 0))) {
    return true;
}
~~~

If the comment is removed, the expression reduces to letters `a`, `b`, `c`, `d` and an unexplained timestamp. Maintainers wanting to update the rule must guess what each flag represents, then hunt elsewhere for explanation. The comment is doing the job that **names and code structure** should have done.

In the **CODE_QUALITY_FUNDAMENTALS** module, we explore the properties that make source code **reliable, understandable, and easy to change**. In the **Code Smells** chapter, this lesson focuses on **comments compensating for intent not expressed in code** (*comments used as deodorant*): spotting them, explaining their risks, and improving expressiveness **without treating all comments as bad**.

## Learning Objectives

After this lesson, you can:

- Distinguish comments repeating **what code is doing** from comments recording **why** a non-obvious decision was made.
- Recognize cases where comments mask vague variable names, unclear status flags, magic values, nested conditional blocks, and surprising side effects.
- Put intent into **method names, data types, API contracts, guard clauses, and responsibility structure**.
- Write tests protecting behavior before and after restructuring code, especially at boundaries and rejection paths.
- Decide which comments to delete, which to update, and which **must be kept** because they capture context uninferable from code.

## 1. A Code Smell Does Not Equal a Proven Bug

A **code smell** signals that a structure may create difficulty when reading, testing, or modifying code. It **does not automatically prove** the program runs wrongly, nor is it an automatic command to refactor immediately.

With comments, the smell appears when **code fails to express what ought to be clear to readers**, making natural-language prose a prerequisite to understand behavior.

Example:

~~~java
int n = total - used; // Remaining uses.
if (n > 0) {          // If uses remain.
    n--;              // Decrement by one use.
}
~~~

These comments nearly restate Java operators verbatim. If this belongs to service-pass logic, meaningful names help more:

~~~java
int remainingUses = totalUses - usedUses;
if (remainingUses > 0) {
    remainingUses--;
}
~~~

However, the second snippet is **not yet a complete encapsulation model**: it only shows renaming makes intent easier to spot. In a real domain class, remaining uses should update via controlled operations rather than letting arbitrary places mutate variables directly.

**The signal to investigate** is: must readers continually look at comments to know what a variable is or what a condition means? The answer depends on context, team conventions, and real problem complexity.

## 2. "What Code Does" Comments vs. "Why" Comments

| Comment Type | Example | Assessment |
| --- | --- | --- |
| Repeating syntax | `// Increment i by 1` above `i++` | Usually redundant; delete |
| Translating poor names | `// a means order is paid` next to `boolean a` | Rename `a` to a business-meaningful name |
| Masking magic values | `// 2 means shipped` next to `status == 2` | Consider an `enum` or named constant |
| Masking side effects | `// This function also writes to DB` on `checkOrder()` | Fix boundary or name/contract; a comment alone is insufficient |
| Explaining non-obvious choices | "Uses warehouse time, not client time, per receiving workflow" | Can be essential |
| Compatibility warnings | "Do not reorder fields because legacy system reads positionally" | Keep if still true; link to contract/tests |
| Security rationale | "Do not log tokens because logs export to observability platform" | Valuable when explaining constraints and scope |
| Public contract Javadoc | Inputs, outputs, errors, stability, and limits | Necessary when callers must know facts absent from signatures |

A simple question:

> **If you delete the comment, do readers still understand the code's true intent?**

If not, examine **whether the code itself can be improved to express it**. Yet do not turn this question into a rule saying "delete all comments": business rationales, external-system constraints, compatibility decisions, and engineering trade-offs often **cannot** be fully expressed through variable or method names alone.

## 3. How Can Comments Make Code Harder to Maintain?

A comment compensating for weak naming or structure introduces at least four kinds of risk.

**Risk 1 — Two sources of truth easily drift apart.** A developer edits the expression and forgets to update the explanation. The comment still says "at 15:00 exact delivery is allowed", while code uses `isBefore` and rejects exact 15:00.

**Risk 2 — Misunderstanding where responsibility lives.** A comment saying "permissions checked" in a controller can mislead someone editing a service into skipping resource-level authorization, even when a new job invokes the service without going through the controller.

**Risk 3 — Reviewers get misled.** When a comment states a reasonable intent, reviewers may skim and fail to verify whether the complex expression below actually implements that intent.

**Risk 4 — Changes rely on human memory.** Newcomers must remember what `flagA` means, which stage `status == 3` is, and which helper must run first. The more code relies on scattered notes, the harder safe maintenance becomes.

Specifically, comments **are not executed** as business rules. The Java compiler and most test tools do not automatically ensure prose explanations still match actual behavior.

## 4. Walkthrough Example: Same-Day Delivery Eligibility

Suppose a business has a **hypothetical policy for illustration**:

- The order has confirmed payment.
- Inventory has been reserved sufficiently for the order.
- The destination lies within the same-day delivery area.
- The order is not on fraud hold.
- The order is received **before 15:00 warehouse local time**. Exactly 15:00 misses the cutoff.

The method below only **evaluates eligibility**; it does not place orders, pick stock, or dispatch shipments. Time rules and policy criteria are explicitly assumed for this lesson, not inferred from a real application.

### 4.1. Version Dependent on Comments

~~~java
import java.time.LocalTime;

public final class OldSameDayRule {
    public boolean ok(
            boolean a, boolean b, boolean c, boolean d, LocalTime t) {
        // a: paid
        // b: inventory reserved
        // c: destination served
        // d: fraud hold
        // t: warehouse local received time
        // Same-day dispatch only if all conditions hold before 15:00.
        return a && b && c && !d && t.isBefore(LocalTime.of(15, 0));
    }
}
~~~

The logic is very short, yet the signature fails to express intent. A call like:

~~~java
boolean eligible = oldRule.ok(true, true, false, false,
    LocalTime.of(14, 30));
~~~

is hard to read or review on the spot. Swapping two Boolean arguments still compiles and silently breaks behavior. Comments inside the method body do not appear at call sites, so readers **must open the implementation** to learn meanings.

Moreover, if one day a rule "standard delivery orders only" is added, the method can accumulate another Boolean flag; comments balloon while the signature stays error-prone.

### 4.2. Encoding Business Concepts Into Data Types

Java 17 can represent input conditions with a `record`:

~~~java
import java.time.LocalTime;
import java.util.Objects;

public record DispatchRequest(
    boolean paymentConfirmed,
    boolean inventoryReserved,
    boolean destinationServed,
    boolean fraudHold,
    LocalTime receivedAtWarehouse
) {
    public DispatchRequest {
        Objects.requireNonNull(
            receivedAtWarehouse,
            "receivedAtWarehouse"
        );
    }
}
~~~

Fields have names matching data meaning. Callers build requests with identifiable fields:

~~~java
DispatchRequest request = new DispatchRequest(
    true,                    // paymentConfirmed
    true,                    // inventoryReserved
    true,                    // destinationServed
    false,                   // fraudHold
    LocalTime.of(14, 30)
);
~~~

This is an **improvement**, yet not foolproof against every mistake: four consecutive Booleans can still be swapped. For high-impact public APIs, consider a **named-field builder**, dedicated state types, or richer domain types. You do not have to wrap every Boolean in a class if the cost exceeds actual benefit.

### 4.3. Naming the Decision and Clarifying Rejection Paths

~~~java
import java.time.LocalTime;
import java.util.Objects;

public final class SameDayDispatchPolicy {
    private static final LocalTime EXCLUSIVE_CUTOFF =
        LocalTime.of(15, 0);

    private SameDayDispatchPolicy() {
    }

    public static boolean isEligible(DispatchRequest request) {
        Objects.requireNonNull(request, "request");

        if (!request.paymentConfirmed()
                || !request.inventoryReserved()) {
            return false;
        }
        if (!request.destinationServed() || request.fraudHold()) {
            return false;
        }
        return request.receivedAtWarehouse()
            .isBefore(EXCLUSIVE_CUTOFF);
    }
}
~~~

Now, **code structure expresses the required conditions**. Readers no longer need to memorize what `a`, `b`, `c`, `d` mean. The name `EXCLUSIVE_CUTOFF` and `isBefore` show **exact 15:00 is rejected**, while `isEligible` states this is a decision, not a dispatch side effect.

Still watch **time contracts**: `LocalTime` carries no date or timezone. This example assumes timestamps have already been converted to **warehouse local time** at a trusted boundary. If rules must handle multiple warehouses/timezones, overnight shifts, or daylight-saving transitions, real code needs proper time modeling such as `Instant` and `ZoneId`, with matching tests. Do not simply rename `t` to `receivedAtWarehouse` and assume timezone conversion is solved.

### 4.4. Which Comments Remain Useful?

Once names and structure are clear, a comment like this is no longer needed:

~~~java
// If payment not confirmed or inventory not reserved, return false.
if (!request.paymentConfirmed() || !request.inventoryReserved()) {
    return false;
}
~~~

Conversely, if the cutoff comes from an operational agreement, document the reason when it is hard to infer:

~~~java
// Carrier closes same-day pickup manifest at 15:00 warehouse time.
// Orders received at or after 15:00 move to the next wave.
private static final LocalTime EXCLUSIVE_CUTOFF =
    LocalTime.of(15, 0);
~~~

Such content **should enter production only once confirmed by the business**. If stable policy docs, requirement IDs, or decision records exist, comments can reference them. A comment explaining **why a boundary was chosen** holds more value than one merely reading the expression aloud.

## 5. Use Status Types Instead of Explaining "Magic Codes"

A common code smell:

~~~java
// 0 = new, 1 = paid, 2 = packing, 3 = shipped.
if (status == 2) {
    // Allow printing shipping label only while packing.
    printLabel();
}
~~~

If someone inserts `CANCELLED` or shifts numeric codes, comments and numeric checks can fall out of sync. Use an `enum`:

~~~java
enum OrderStatus {
    NEW,
    PAID,
    PACKING,
    SHIPPED,
    CANCELLED
}

if (order.status() == OrderStatus.PACKING) {
    printLabel();
}
~~~

The constant `PACKING` expresses intent without needing `// 2 means packing`. Yet **switching `int` to `enum` alone does not enforce valid transitions**. If a rule forbids transitioning from `SHIPPED` back to `NEW`, guard it with domain operations and transition tests.

If external storage or protocols use fixed numeric codes, map them explicitly to and from the `enum` at boundaries. Never reorder `enum` constants casually while assuming `ordinal()` is a durable protocol code.

## 6. Put Side Effects Into Names and Boundaries

A comment may try to warn:

~~~java
// Warning: this function writes to the database!
void checkCustomer(Customer customer) {
    ...
}
~~~

The name `checkCustomer` misleads readers into expecting a read-only check, while the method actually **persists state**. If someone calls it to "check beforehand", unexpected side effects happen.

It can be organized clearly:

~~~java
CustomerValidationResult validateCustomer(Customer customer);

void saveValidatedCustomer(Customer customer);
~~~

Both signatures illustrate **distinct intents**, not implementations. `validateCustomer` should uphold a check-only contract; `saveValidatedCustomer` is an imperative command that writes data. Splitting makes sense only when the workflow truly needs both duties and transaction boundaries are properly defined.

**Names cannot replace enforcement mechanisms.** If write authority requires database transactions or persistence constraints, renaming methods does not automatically provide atomicity, authorization, or idempotency. Naming helps callers **not misunderstand behavior**, while guarantees still require proper implementation.

## 7. Comments About Operation Ordering Can Signal Temporal Coupling

Consider:

~~~java
// Must call this before send(), otherwise it fails.
service.prepare();
service.send();
~~~

A newcomer does not know whether `prepare()` can run twice, who owns calling it, or what state is guaranteed after step one.

When the domain permits, design an API expressing **the complete operation**:

~~~java
service.prepareAndSend(request);
~~~

Or, when intermediate steps carry distinct meaning, express state via returned objects or controlled transition methods:

~~~java
PreparedMessage prepared = service.prepare(request);
service.send(prepared);
~~~

In the second approach, `send` accepts `PreparedMessage` rather than raw data, making some ordering bugs **harder to express at the type level**. Still, real systems must handle expiration, replays, duplicates, network failures, and resource lifecycles; do not treat types as complete guarantees.

"Do not reorder" comments may **still be necessary** if constraints stem from an external system or quirky protocol that code cannot fully enforce. Even then, strive to turn mandatory sequences into **checked contracts** rather than relying solely on caller memory.

## 8. When Are "Why" Comments Truly Necessary?

Not every reason can express itself through Java syntax alone. In several cases, comments are vital design elements:

| Context | Valuable Comment Content | Companion Actions |
| --- | --- | --- |
| **Non-obvious business rules** | Decision source, bounds, effective date | Boundary tests and policy docs |
| **Backward compatibility** | Why an unusual behavior is kept | Contract tests with legacy clients, removal plan |
| **Security** | Trust boundary assumptions, unloggable data, why auth check is needed | Negative tests and code review |
| **Performance / concurrency** | Why a specific algorithm or lock ordering was chosen | Benchmarks/concurrency tests and scope notes |
| **External protocols** | Mandatory field ordering or serialization quirks | Integration/contract tests |
| **Expiring workarounds** | Library/partner bug, scope, and removal conditions | Tracked ticket or issue with an owner |
| **Why something obvious was NOT done** | Why caching, retries, or edits are avoided at a boundary | Side-effect checks and architecture docs |

An example worth keeping once verified:

~~~java
// Do not retry money transfer solely on missing response:
// the partner may have processed it. Reconcile by requestId
// before issuing a new request.
~~~

This explanation does not replace retry/idempotency design, yet preserves **why the seemingly convenient approach is dangerous**. That knowledge is hard for readers to deduce from a bare `return` line.

A good comment should be **accurate, concise in the right place, verifiable, and loosely coupled to volatile details**. If you cannot tell who confirmed a strange comment or why it exists in a high-risk area, investigate its origin before deleting it.

## 9. Stale Comments Can Be More Dangerous Than No Comments

Suppose original code says:

~~~java
// Orders right at 15:00 still get same-day delivery.
return !receivedAt.isAfter(LocalTime.of(15, 0));
~~~

After policy changes, a developer edits:

~~~java
// Orders right at 15:00 still get same-day delivery.
return receivedAt.isBefore(LocalTime.of(15, 0));
~~~

The new code rejects exact 15:00, while the comment states the exact opposite. Reviewers reading the comment may think behavior did not change.

Right workflow:

1. **Confirm the new rule and effective time** with the authoritative owner.
2. **Update code** to match the new contract.
3. **Update tests** for before, at, and after the boundary.
4. **Update or delete stale comments**; if needed, replace with rationale for the new decision.
5. **Update API/docs** when changes impact callers.

Do not "fix" a disagreement simply by rewriting the comment to match code if **the code actually violates requirements**. When sources conflict, reconcile against the business contract rather than assuming either code or comment is right.

## 10. Post-Refactor Testing: Protect Behavior Before Deleting Comments

Refactoring aims to improve expression **without altering committed behavior**. Reading names and deleting comments hastily makes it easy to slip a condition change, such as `<` becoming `<=` or reordering calls that carry side effects.

For `SameDayDispatchPolicy`, tests should originate from the **business rule table**, not by copying the current expression:

| Paid | Reserved | Served Area | Fraud Hold | Warehouse Time | Eligible? |
| --- | --- | --- | --- | --- | --- |
| Yes | Yes | Yes | No | 14:59:59 | Yes |
| Yes | Yes | Yes | No | **15:00:00** | **No** |
| Yes | Yes | Yes | No | 15:00:01 | No |
| No | Yes | Yes | No | 14:00 | No |
| Yes | No | Yes | No | 14:00 | No |
| Yes | Yes | No | No | 14:00 | No |
| Yes | Yes | Yes | Yes | 14:00 | No |

### JUnit 5 Example

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.LocalTime;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class SameDayDispatchPolicyTest {
    @ParameterizedTest
    @CsvSource({
        "true,  true,  true,  false, 14:59:59, true",
        "true,  true,  true,  false, 15:00:00, false",
        "true,  true,  true,  false, 15:00:01, false",
        "false, true,  true,  false, 14:00:00, false",
        "true,  false, true,  false, 14:00:00, false",
        "true,  true,  false, false, 14:00:00, false",
        "true,  true,  true,  true,  14:00:00, false"
    })
    void respectsSameDayDispatchRules(
            boolean paymentConfirmed,
            boolean inventoryReserved,
            boolean destinationServed,
            boolean fraudHold,
            String warehouseTime,
            boolean expected) {
        DispatchRequest request = new DispatchRequest(
            paymentConfirmed,
            inventoryReserved,
            destinationServed,
            fraudHold,
            LocalTime.parse(warehouseTime)
        );

        assertEquals(
            expected,
            SameDayDispatchPolicy.isEligible(request)
        );
    }

    @Test
    void rejectsMissingRequestAndTime() {
        assertThrows(
            NullPointerException.class,
            () -> SameDayDispatchPolicy.isEligible(null)
        );
        assertThrows(
            NullPointerException.class,
            () -> new DispatchRequest(true, true, true, false, null)
        );
    }
}
~~~

When the new implementation differs structurally from the old one, this suite **guards meaningful behavior**. In particular, the exact 15:00 case catches boundary bugs that tests using only 14:00 and 16:00 would miss.

However, these tests **do not prove total correctness**. They assume `LocalTime` already represents valid warehouse time and do not test HTTP timestamp conversion, multiple timezones, holidays, or concurrency. If a real product requires those, add tests at the appropriate boundaries.

### Comments and Tests Serve Different Roles

A comment `// Exact 15:00 is not accepted` communicates intent, yet **never fails automatically** if code flips to `<=`. A boundary test with an assertion reports the mismatch. Conversely, tests do not automatically tell **why** the business picked 15:00. Good maintainability needs **code expressing behavior, tests verifying key cases, and docs/comments explaining reasons**.

## 11. Distinguishing Refactoring From Business Changes

Some edits look like code cleanup yet can actually change contracts:

| Change | Pure Refactoring Only If... | Risk to Watch |
| --- | --- | --- |
| `a` → `paymentConfirmed` | New name matches real data source and semantics | Did `a` actually mean "payment authorized" rather than captured? |
| `status == 2` → `OrderStatus.PACKING` | Code 2 truly means PACKING everywhere involved | Different DB/API mappings or historical rules |
| Replacing nested conditionals with guard clauses | Evaluation order and results stay identical | Side effects or exceptions thrown in old conditions |
| Extracting a block into a named helper | Inputs and side effects remain unchanged | Scope, transactions, exceptions, concurrency |
| Deleting "do not call twice" comment | Idempotency or other enforcement is already in place | Retrying could duplicate side effects |
| Changing `<` to `<=` | **Not** refactoring when altering boundary behavior | Requires confirming policy change and new tests |

In particular, if conditions invoke **functions with side effects** or exceptions, reordering clauses inside `&&` changes behavior due to Java's **short-circuit evaluation**. For example, `isAuthorized() && charge()` differs from `charge() && isAuthorized()`: the second could charge money before checking authorization. Never treat two expressions as equivalent merely because pure Boolean logic is commutative.

Safe refactoring requires knowing **which behavior is valid**, having adequate tests on critical paths, and reviewing impacts on I/O, exceptions, state, and concurrency where present.

## 12. Adding Names Does Not Always Make Code Clearer

An overreaction is wrapping every operator in a helper:

~~~java
private static boolean isBeforeFifteen(LocalTime time) {
    return time.isBefore(LocalTime.of(15, 0));
}

private static boolean isPaid(DispatchRequest request) {
    return request.paymentConfirmed();
}
~~~

Such helpers can help if they represent **reused domain concepts** with clear names. Yet if they merely wrap a simple comparison or getter, readers must jump through multiple methods to understand something already obvious.

**Good abstraction reduces how much information must be kept in mind.** A helper like `isEligibleForSameDayDispatch` makes sense if it encapsulates a complete rule; a pile of helpers wrapping single getters does not necessarily improve design.

Evaluate:

- Do readers grasp **business intent** faster?
- When the rule changes, is there one clear owner?
- Can tests verify a meaningful contract without coupling to internal helper names?
- Did extra conditions, classes, or indirection make code harder to follow?
- Do new names truly match behavior, including error and exception paths?

The goal is neither deleting all comments nor increasing method count, but helping **code express clear, verifiable intent**.

## 13. Handling This Smell in Code Review

When spotting a long comment explaining the code block below it, you can proceed as follows:

1. **Read the comment as a hypothesis about intent.** Do not immediately trust that the code does what the comment claims.
2. **Determine the actual contract.** Domain terms, inputs, outputs, side effects, boundary values, and rule owner.
3. **Compare explanation against behavior.** Is any condition inverted, omitted, or outdated?
4. **Identify the root readability barrier.** Vague names, consecutive Boolean flags, magic numbers, overloaded functions, hidden dependencies, or nested logic?
5. **Gather evidence before editing.** Write/check tests for committed behavior; for legacy code, separate tests capturing current behavior from tests confirming right requirements.
6. **Refactor in small scopes.** Rename, extract business concepts, bound side effects, move conditions to rightful owners; avoid changing too many things at once.
7. **Keep genuinely needed comments.** Preserve **why** explanations, decision sources, and external-system warnings; remove syntax-repeating or stale comments.
8. **Re-read and run appropriate verification.** Review diffs, run relevant unit/integration tests, ensure no unapproved API or state changes occurred.

### Sample Review Comment

Instead of:

> "This comment is too long, delete it."

You can comment:

> "Currently callers only see `ok(a, b, c, d, t)`, while parameter meanings require reading comments inside the body. Could we use domain names and a request object to prevent swapping flags? Before changing it, let's add tests for rejection cases and the exact 15:00 boundary. The comment explaining the cutoff reason can stay once confirmed."

A good review comment states **problem, impact, change direction, and how to preserve behavior**, rather than merely asking for cosmetic cleanup.

## 14. Commonly Misjudged Situations

| Situation | Hasty Conclusion | Better Perspective |
| --- | --- | --- |
| Code has many comments | "Code smells because of too many comments" | Check whether each comment conveys rationale or masks bad names |
| A function has no comments | "Self-documenting code so it's good" | Function may still be buggy, have hidden side effects, or lack contracts |
| Comment uses domain terms while code uses vague variables | "Newcomers can just read the comment" | Put domain terms into names/types so call sites are self-evident |
| A workaround has a long explanation | "Delete it for clean code" | Verify compatibility risk, removal criteria, and tests first |
| Formatter/linter shows zero warnings | "Comments are accurate" | Syntax tools cannot verify business semantics |
| Extracting every condition into a helper | "Lower complexity score means easier reading" | Evaluate overall tracing effort and rule scattering |
| Deleting comments after renaming | "Refactoring done" | Verify behavior, error paths, and update docs if needed |

A code smell is **an invitation to investigate a design**, not a checklist applied blindly regardless of context.

## 15. Self-Check Exercise

A service has the following method:

~~~java
boolean canClose(int s, boolean a, boolean b) {
    // s = 1 means order is processing.
    // a = paid.
    // b = unresolved dispute exists.
    // Close only processing orders that are paid with no unresolved disputes.
    return s == 1 && a && !b;
}
~~~

**Question A.** Which comments are compensating for intent missing from names and types? What signs could cause explanations to go stale?

**Question B.** Propose Java names and types so conditions are readable right from the signature and call site.

**Question C.** If the real system requires checking user permissions and updating the database in a transaction, is simply renaming `canClose` to `closeOrder` enough? Why or why not?

**Question D.** Which tests are needed before refactoring this condition?

### Suggested Answers

**A.** All three comments defining `s`, `a`, `b` are translating poor types and names. The rule comment may help understand initial requirements, yet once code is clear there is no need to restate the condition. If status code `1` changes meaning or new statuses are added, comments can easily go out of sync.

**B.** You could use:

~~~java
enum OrderStatus {
    NEW,
    PROCESSING,
    CLOSED,
    CANCELLED
}

record CloseEligibility(
    OrderStatus status,
    boolean paymentConfirmed,
    boolean unresolvedDispute
) {
    CloseEligibility {
        java.util.Objects.requireNonNull(status, "status");
    }
}

boolean canClose(CloseEligibility order) {
    return order.status() == OrderStatus.PROCESSING
        && order.paymentConfirmed()
        && !order.unresolvedDispute();
}
~~~

Here `canClose` illustrates the decision logic and will belong inside an appropriate project class. If flags permit invalid states or join complex rules, model further rather than merely renaming.

**C.** Not enough. `closeOrder` implies a **state-mutating operation**, yet the method returns a Boolean and neither checks permissions nor writes data. To actually close an order, you need a dedicated command API, authorization checks, invariants, and consistent transactions. Renaming does not replace implementation.

**D.** At minimum, test `PROCESSING`, paid, no dispute → `true`; and each rejection reason individually: status other than `PROCESSING`, unpaid, unresolved dispute → `false`. If missing values or external sources apply, test those contracts too. After restructuring, compare results across confirmed cases to ensure no unintended behavior changed.

## Takeaways

**Comments compensating for intent unexpressed in code** are a code smell: readers must rely on prose explanations to understand variables, conditions, or side effects that names and structure ought to make clear. Improvement usually comes from **domain-aligned renaming, choosing suitable data types, clarifying responsibilities, and testing behavior**, rather than adding more lines of explanation.

Yet comments remain highly valuable for recording **rationales, assumptions, trade-offs, compatibility decisions, and external-system constraints**. Good code is not comment-free code; it is code that **clearly expresses what it does**, has tests for key commitments, and preserves enough context for others to understand **why** it was designed that way.
