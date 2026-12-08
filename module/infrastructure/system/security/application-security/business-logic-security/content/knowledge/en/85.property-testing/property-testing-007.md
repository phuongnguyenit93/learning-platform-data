# Property shrinking strategy — Counterexample shrinking strategy

This lesson belongs to the **Property Testing** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). The focus is on shrinking data or operation sequences that expose a bug while preserving the conditions required to reproduce the abuse: approval bypass, unauthorized actions, over-limit refunds, or duplicate effects.

A property failing on an order with hundreds of line items, many actors, and dozens of requests is not easy to investigate. You need to know what is actually necessary for the bug to appear. **Shrinking** turns a large counterexample into a smaller, understandable, reproducible scenario that can be kept as a regression test.

After this lesson, you should be able to:

- Distinguish smaller data from a smaller counterexample that still retains business meaning.
- Design generators so relations like same tenant, different owner, over-limit, and same idempotency key are preserved during shrinking.
- Shrink operation sequences without accidentally deleting preconditions or switching to a different bug.
- Use Java/jqwik to represent dependent data using shrinkable structures.
- Control determinism, execution budgets, and effect observability.
- Turn counterexamples into reproducible evidence and regression tests.

## 1. What problem does shrinking solve?

### 1.1. From a large failure to an obvious root cause

Suppose a property discovers that a refund request was accepted despite exceeding the remaining balance:

```text
Captured:           950
Previously refunded: 600
New refund request: 400
Remaining:          350

Expected: reject because 400 > 350.
Actual: accepted.
```

Smaller data might be:

```text
Captured:           2
Previously refunded: 1
New refund request: 2
Remaining:          1

Expected: reject because 2 > 1.
Actual: accepted.
```

The small counterexample clearly points to a likely cause: the implementation compares the new request against total captured funds rather than the remaining amount after prior refunds.

Numbers in this lesson are in the smallest currency unit of the illustrative domain. Shrinking amounts helps explain the bug; actual financial impact must still be evaluated from the context and original case.

### 1.2. Shrinking must re-run the property

Shrinking is not merely deleting fields from a report. For each simpler candidate, the tool must re-evaluate whether the property still fails.

```text
Initial failing sample
    → generate smaller candidate
    → rebuild fixture
    → re-run behavior and property
    → keep candidate if it still reproduces the target bug
    → continue within configured limits
```

A smaller candidate that is handled correctly cannot replace the current counterexample.

jqwik integrates shrinking with data generation and searches for smaller samples that still falsify the property. Generator structure therefore directly affects shrinking quality. [jqwik User Guide: Result Shrinking](https://jqwik.net/docs/current/user-guide.html#result-shrinking).

### 1.3. Do not assume the result is globally minimal

"No smaller candidate found" depends on:

- Which shrink moves the generator or reducer provides.
- The order in which candidates are tried.
- How simplicity is measured.
- Data constraints.
- Time and try budgets.
- Bug reproducibility.

A result may only be minimal with respect to the attempted transformations, or simply the best sample found before the budget expired. Do not call it the globally smallest counterexample without justification.

## 2. Contract of a shrinking strategy

Let:

```text
D(x): fixture x is meaningful within the property's scope
F(x): x reproduces the business violation under investigation
M(x): complexity of x
```

A shrink step is accepted when:

```text
D(candidate)
AND F(candidate)
AND M(candidate) < M(current)
```

### 2.1. A valid fixture does not mean the action must be permitted

This is a critical point in business logic security testing.

A fixture can be valid when:

- The order exists with consistent data.
- The actor is authenticated.
- Quotes are generated from a trusted source in the test environment.
- The request attempts an unauthorized approval or a refund exceeding remaining balance.

Actions intentionally violating rules are precisely what must be tested. If you treat every business-rejected request as an "invalid fixture" and filter it out, the test suite loses abuse cases.

Example with refunds:

```text
Background conditions:
  captured > 0
  0 ≤ alreadyRefunded ≤ captured
  requested > 0

Scenario condition under test:
  requested > captured - alreadyRefunded

Contract:
  request must be rejected and create no new refund effect
```

The final condition is the forbidden behavior to test, not a reason to discard the sample.

### 2.2. Preserving the violation class under investigation

If the original case exposed self-approval, yet a small candidate only triggers a `NullPointerException`, both turn the test red. However, the latter no longer explains the original security bug.

Identify failures by business meaning:

```text
BR-SELF-APPROVAL: creator can self-approve
BR-OVER-REFUND: total refunds can exceed total captured
BR-DUPLICATE-PAYMENT: same operation creates additional payment effect
BR-CROSS-TENANT: actor crosses tenant boundary
```

Do not assume frameworks automatically preserve the business root cause in every case. Separate properties by clear invariants, maintain scenario relationships in generators, and inspect actual outcomes.

Nor should you tie failure signatures to incidental details like step indices or full stack traces. Those details can shift during shrinking even while representing the exact same violation.

### 2.3. Distinguishing the target bug from environment errors

Evaluating a candidate can fall into several buckets:

| Outcome bucket | Example | Handling when investigating target bug |
|---|---|---|
| Target violation | Refund exceeding remaining balance still accepted | May keep as new counterexample |
| Property satisfied | Over-limit request properly rejected | Do not replace current counterexample |
| Unbuildable fixture | Command references an uncreated order | Discard candidate or fix generation |
| Other error | Unexpected exception in mapper | Record separately; do not treat as same bug |
| Inconclusive | External service timeout, lost connection | Investigate determinism; do not treat as proof |

Never catch every `Throwable` and return "did not reproduce". Doing so can hide real bugs, assertion failures, and test-suite defects. A custom reducer must classify outcomes explicitly; a property testing framework must still report unexpected errors visibly.

## 3. Choosing a domain-meaningful simplicity metric

For standalone integers, smaller usually means smaller magnitude. In business logic, the smallest number may not preserve the bug-triggering condition.

You can use a priority order such as:

```text
M(case) = (
  command count,
  object count,
  actor count,
  optional field count,
  numeric magnitude,
  string length
)
```

Left-to-right ordering expresses the priority of this illustrative strategy. Another domain might prioritize reducing object count before command count.

Examples:

- For duplicate-submission bugs, keep both submissions while dropping unrelated read commands.
- For self-approval bugs, preserve the actor-is-creator relation while simplifying identifiers.
- For overflow bugs, keep values large enough to overflow; shrinking to 0 can erase the bug.
- For expiration bugs, preserve the time relation at or past expiry, then reduce the offset.
- For cross-tenant bugs, reduce tenant count to two rather than collapsing them into one.

If writing a custom reducer, "simpler" must define a cycle-free ordering. Add a visited-candidate set and a finite budget to avoid oscillating between equivalent representations.

## 4. Generating data relationally instead of independent fields

### 4.1. The problem with independent generation plus heavy filtering

A naive approach:

```text
generate captured, refunded, requested independently
filter:
  captured > 0
  0 ≤ refunded ≤ captured
  requested > captured - refunded
```

Not all filtering is wrong. Yet when conditions are rare, many samples are discarded and many shrunk candidates become invalid. Increasing try counts does not solve dependent data structures.

You can express the scenario using more meaningful independent components:

```text
refunded  ≥ 0
remaining ≥ 1
excess    ≥ 1

captured = refunded + remaining
requested = remaining + excess
```

When shrinking these components and reconstructing the object:

```text
captured - refunded = remaining
requested > remaining
```

The over-remaining relationship is preserved by construction.

### 4.2. Shrinking roots and recomputing derived fields

Treat values like totals, fingerprints, or reference versions as managed relationships rather than independent fields to mutate arbitrarily.

| Scenario | Shrinkable roots | Relationship to preserve or recompute |
|---|---|---|
| Refund over remaining | Refunded, remaining, excess | Total captured and new request |
| Self-approval | Shorter identifiers | actorId = createdBy |
| Cross-tenant | Shorter tenant names | actorTenant differs from orderTenant |
| Expired quote | Time offset | now ≥ expiresAt |
| Retry same operation | Simpler key and payload | Same scope, same key, same payload meaning |
| Stale approval | Shorter edit sequence | Approved version differs from applied version |

Never "repair" data in a way that accidentally makes the forbidden action valid. For example, in a property testing stale quote versions, always overwriting quote version with order version erases the attack scenario.

## 5. Java/jqwik example: shrinking a refund bug

The example uses Java 17 or later, jqwik, and the JUnit Jupiter API for assertions. `allowsRefund` **intentionally contains a bug** for illustration: it compares the request against total captured funds, ignoring prior refunds.

All amounts are integers in the smallest currency unit. Generator bounds keep arithmetic safely inside `long`; using `Math.addExact` also guards against silent overflow if bounds are changed later.

```java
import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;
import net.jqwik.api.ShrinkingMode;

import static org.junit.jupiter.api.Assertions.assertFalse;

class RefundShrinkingProperties {
    record RefundCase(
            long captured,
            long alreadyRefunded,
            long requested) {}

    @Provide
    Arbitrary<RefundCase> overRefundCases() {
        Arbitrary<Long> refunded =
                Arbitraries.longs().between(0L, 1_000_000L);
        Arbitrary<Long> remaining =
                Arbitraries.longs().between(1L, 1_000_000L);
        Arbitrary<Long> excess =
                Arbitraries.longs().between(1L, 10_000L);

        return Combinators.combine(refunded, remaining, excess)
                .as((refundedValue, remainingValue, excessValue) ->
                        new RefundCase(
                                Math.addExact(refundedValue, remainingValue),
                                refundedValue,
                                Math.addExact(remainingValue, excessValue)));
    }

    @Property(tries = 400, shrinking = ShrinkingMode.BOUNDED)
    void rejectsEveryRequestAboveTheRemainingAmount(
            @ForAll("overRefundCases") RefundCase input) {
        assertFalse(
                allowsRefund(input),
                () -> "BR-OVER-REFUND: accepted " + input);
    }

    static boolean allowsRefund(RefundCase input) {
        if (input.captured() <= 0
                || input.alreadyRefunded() < 0
                || input.alreadyRefunded() > input.captured()
                || input.requested() <= 0) {
            return false;
        }

        // Intentionally buggy: does not subtract already refunded amount.
        return input.requested() <= input.captured();
    }
}
```

### 5.1. Why does the generator support shrinking?

All three root inputs have simple domains. When the tool tries smaller values, the `RefundCase` object is reconstructed through the combinator, preserving the designed relationships.

There is no need to mutate an object after generation to "patch" dependent fields. Nor does the generator call production policy to decide whether a sample belongs to the over-limit scenario.

A sample with `alreadyRefunded = 0` still belongs to the over-remaining domain. The buggy implementation in the example rejects that sample because `requested` exceeds `captured`, so that sample may not fail the property. Shrinking must preserve **both the scenario relation and bug reproduction**; not every sample from the generator is a counterexample.

### 5.2. A business-meaningful reduction progression

The component tuples can be interpreted as follows:

| Refunded | Remaining | Excess | Captured | Requested | Buggy function outcome |
|---:|---:|---:|---:|---:|---|
| 600 | 350 | 50 | 950 | 400 | Erroneously accepted |
| 50 | 350 | 50 | 400 | 400 | Erroneously accepted |
| 50 | 1 | 50 | 51 | 51 | Erroneously accepted |
| 1 | 1 | 1 | 2 | 2 | Erroneously accepted |

This table illustrates samples that still expose the bug, not an execution log or a guarantee about jqwik's shrinking order. The tool may try many other candidates and stop at a different result depending on configuration.

### 5.3. Fixing the guard and keeping a regression test

With background conditions already checked, the correct guard for the example is:

```java
return input.requested()
        <= input.captured() - input.alreadyRefunded();
```

An explicit regression case can be added to the same class:

```java
@net.jqwik.api.Example
void previousRefundMustReduceTheAvailableAmount() {
    RefundCase input = new RefundCase(2L, 1L, 2L);

    assertFalse(
            allowsRefund(input),
            "Cannot refund 2 when only 1 remains");
}
```

This case fails on the intentionally buggy function and is expected to pass after fixing the guard. The example describes how to construct tests; do not treat illustrative snippets as reports of runs executed in a specific project.

### 5.4. Do not let a negative property erase the valid path

The property above protects only the over-remaining scenario. An implementation that always returns `false` passes this property.

A complete test suite needs another property or example for valid requests—including the exact remaining amount—along with invalid-input checks. Also add a separate group for `remaining = 0`, because this generator intentionally covers only cases with at least one unit remaining.

Shrinking improves the counterexample of the property under test; it does not replace designing a complete set of properties.

## 6. Shrinking authorization data and object relationships

### 6.1. Preserving identity relationships

For self-approval bugs:

```text
actor.id = order.createdBy
actor has approver permission
actor.tenant = order.tenant
order is awaiting approval
```

You can shrink actor names or object numbers, but must preserve equality between the two identifiers. Generating two independent strings and hoping they collide makes both bug finding and shrinking inefficient.

For cross-tenant bugs:

```text
actor.tenant ≠ order.tenant
actor holds required role
all other conditions valid
```

If both tenants shrink to the same string, the sample no longer tests crossing tenant boundaries.

One way to represent fixtures:

```text
TenantRole = SAME_TENANT | OTHER_TENANT
Ownership  = CREATOR | DIFFERENT_USER
Permission = APPROVER | NO_APPROVAL_PERMISSION
```

From those relational roles, a test factory constructs real principals and objects. When simplifying identifiers, preserve the relational roles being tested.

### 6.2. Do not turn trusted principals into arbitrary client data

Test actors must pass through an authentication-context mechanism appropriate for the layer under test. Never change a role in an HTTP body and claim to have tested server-side authorization.

If a request carries tokens or signed data, mutating payloads can invalidate signatures and get the request blocked before business logic. To shrink an authenticated case:

- Generate identities and attributes via the test environment's fixture.
- Re-mint authentication evidence via controlled test mechanisms when needed.
- Keep client-modifiable fields as untrusted data.
- Confirm the request still reaches the layer under investigation.

Type or factory names alone do not establish trust. Creation source and authentication boundaries determine that.

### 6.3. Keeping non-target guards in a valid state

When investigating self-approval, keep tenant, status, and price valid. When investigating cross-tenant access, do not simultaneously shrink the role to unprivileged.

The goal is to prevent another guard from blocking earlier, or an earlier unrelated bug from changing the counterexample's meaning. Multi-violation cases remain valuable, but should be identified separately.

## 7. Shrinking stateful operation sequences

### 7.1. Remove noise first, keep necessary history

Suppose the initial fixture provides a draft order. A trace exposes duplicate payment intent creation:

```text
READ_ORDER
SUBMIT(owner)
READ_ORDER
APPROVE(reviewer)
READ_ORDER
PAY(owner, key-a)
READ_ORDER
PAY(owner, key-a)
```

If read commands are unrelated to the bug, it can shrink to:

```text
SUBMIT(owner)
APPROVE(reviewer)
PAY(owner, key-a)
PAY(owner, key-a)
```

You cannot blindly delete `SUBMIT` or `APPROVE`. Without preconditions, both `PAY` calls may be rejected, preventing the duplicate-effect bug from appearing.

If the bug occurs only when a read refreshes a cache or triggers specific behavior, that read command is no longer noise. Every deletion must be evaluated by re-running.

### 7.2. Choosing the boundary between fixture and trace

You could put the order directly into `APPROVED` state in the fixture and keep only the two `PAY` commands. That helps for narrowly targeted tests if the contract allows reliably constructing that state.

However, it changes the question being tested:

- The full trace tests the path to the state as well as subsequent behavior.
- An already-approved fixture tests behavior starting from a defined input state.

Do not silently move critical commands into the fixture during shrinking and then claim all characteristics of the original case were preserved. Explicitly record the initial state and pre-established conditions.

### 7.3. Preserving references with symbolic identifiers

Traces can use:

```text
CREATE_ORDER(as order-A)
SUBMIT(order-A)
APPROVE(order-A)
PAY(order-A)
```

If the create command is deleted, later commands lose their target. A reducer can:

- Reject candidates with dangling references.
- Delete dependent commands together, then test whether the bug remains.
- Reconstruct via the model under explicit rules if that is the test design.

Never silently create extra orders or ignore unexecutable commands. Doing so can alter behavior in ways the report does not reveal.

Using symbolic names mapped to real IDs on each replay is usually easier to manage than shrinking database IDs directly.

### 7.4. A suitable shrinking order for traces

One strategy is:

1. Try dropping large chunks of unnecessary commands.
2. Try dropping individual commands.
3. Reduce unrelated objects and actors.
4. Shrink payloads of remaining commands.
5. Simplify identifiers, keys, and timestamps while preserving relations.
6. Replay the entire trace from a clean state after each candidate.

Not every reducer tries this exact order. This is a design strategy prioritizing structural noise reduction before fine-grained optimization.

When a trace includes intentionally forbidden commands, do not "fix" them into valid commands merely so the model runs easily. The rejection and absence of effects may be the exact behavior the property needs to check.

## 8. Shrinking idempotency, payloads, and fingerprints

Relationships usually matter more than key length:

| Scenario | Relationship to preserve |
|---|---|
| Retry same operation | Same key scope, same key, same business content |
| Reuse key for different content | Same scope, same key, different fingerprint |
| Same key string across two tenants | Equal key string, different tenant scope |
| New operation on completed object | Different key, state invariants still apply |

For instance, shrinking a key to an empty string may get the request rejected in validation rather than reaching idempotency logic. If the property tests valid retries, the shrunk key must still satisfy format constraints.

For payloads:

- When testing same-content replay, apply every simplification consistently to both submissions.
- When testing payload conflict, keep at least one semantically meaningful business difference.
- If fingerprints derive from canonical representations, recompute them per the test environment's contract.
- Do not compare raw JSON strings if the contract permits different encodings with identical meaning.

Never use the production replay decider to compute expectations. You may share canonical fixture setup helpers, but oracles for new effects or conflicts must be independent.

A duplicate-effect counterexample must observe that effect—such as payment intent count or ledger entry count increasing. Two successful responses alone do not prove duplication; an unchanged status alone does not prove safety.

## 9. Shrinking amounts, time, and versions around boundaries

### 9.1. Using offsets relative to boundaries

Instead of generating a large amount directly, represent:

```text
requested = remaining + excess
excess ≥ 1
```

For expiration:

```text
now = expiresAt + delay
delay ≥ 0
```

If the contract expires at exact `expiresAt`, `delay = 0` remains in the expired class. If the contract uses a different condition, generators and oracles must adapt accordingly.

For stale versions:

```text
currentVersion = baseVersion + gap
gap ≥ 1
command.expectedVersion = baseVersion
```

When shrinking `gap` down to 1, the stale-version nature stays intact. Never shrink both fields to the same value and treat it as the same scenario.

### 9.2. Do not force every bug to shrink to 0

An overflow bug may appear only near type limits. A rounding bug may appear only at a specific scale or fractional part. An expiration bug may require a specific ordering across multiple timestamps.

Preserve the bug-triggering condition, such as:

- Sums exceeding representation bounds when investigating overflow.
- Currency and scale rules when investigating monetary math.
- Timestamp storage precision when investigating adapter bugs.
- Ordering of creation, expiration, and usage when investigating time-limited permissions.

jqwik lets you change a numeric generator's shrinking target with `shrinkTowards`. Picking a meaningful boundary target expresses intent, though it does not guarantee finding a unique counterexample. [jqwik User Guide: Change the Shrinking Target](https://jqwik.net/docs/current/user-guide.html#change-the-shrinking-target).

Syntax example for an illustrative limit:

```java
Arbitrary<Long> amounts = Arbitraries.longs()
        .between(0L, 1_000_000L)
        .shrinkTowards(100_000L);
```

This generator only sets a numeric target; it does not yet enforce an "exceeds limit" relation. If a property must always probe excesses, use `limit + positiveExcess` or a dedicated generator for that class.

## 10. Determinism is a prerequisite for useful shrinking

A candidate is often evaluated multiple times. If the same input sometimes fails and sometimes passes, shrinking may stall on a flaky sample or miss important ones.

Control the following:

| Source of nondeterminism | Appropriate measure |
|---|---|
| Real wall-clock time | Pass timestamps or use a controllable clock |
| Randomness inside SUT/fixture | Represent choices as test data or reproducible sources |
| Residual data from prior samples | Recreate or reset state, repositories, event buffers |
| Collection order affecting behavior | Clarify ordering contracts and data structures |
| Shared caches | Isolate or control cache state |
| External services | Use appropriate fake adapters in unit tests; separate integration tests |
| Race conditions | Coordinate execution schedules instead of relying on sleep |

Each replay must start from the exact same business initial state. Immutable inputs alone are insufficient if the SUT, singletons, caches, or fake repositories retain stale state.

If a failing case involves external systems, capture evidence before attempting repeated optimization runs. Never repeat real payment charges just to obtain a shorter trace; use test environments and mechanisms matching the designed scope.

## 11. Shrinking concurrent schedules and transaction bugs

### 11.1. Sequential traces do not replace concurrent schedules

A bug may require:

```text
A reads order APPROVED, version 7
B reads order APPROVED, version 7
A performs write/payment
B performs write/payment
```

Turning that into:

```text
A completes
B starts reading fresh data
```

may eliminate the race condition. Therefore, concurrency cases must shrink both coordination points and required ordering relations.

You can model:

```text
A.read < A.commit
B.read < B.commit
Both A.read and B.read occur before the first successful update
```

Depending on the bug, conditions on sending external calls or receiving callbacks may also be needed. Keep only necessary steps and relations, without removing the synchronization point that creates contention.

### 11.2. Distinguishing observed failures

When testing transactions, shrinking may encounter:

- Properly handled version conflicts.
- Deadlocks or infrastructure errors.
- Two transactions both committing against contract.
- Only one transaction committing while the external effect was invoked twice.

These outcomes are not equivalent. Properties must observe persisted state and relevant business effects, rather than treating any exception as proof that the invariant was protected.

A sequential fake does not prove atomicity of idempotency, isolation, or real rollbacks. Shrinking on a fake explains only the fake model; confirming storage bugs requires running against the corresponding mechanism.

When transactions interact with external payment systems, a database rollback cannot undo a charge that already happened. Keep true transaction boundaries and reconciliation/compensation mechanisms in the reproduction model.

## 12. When to use default shrinking vs. custom reducers?

Start with standard generators, explicit domain bounds, and explicitly modeled dependent data structures. Many cases do not require writing a custom shrinker.

Consider custom model/reducer-level shrinking when:

- Traces have complex references or dependencies.
- You want to preserve a specific business violation class.
- Data involves graphs, multiple objects, or concurrent schedules.
- Default deletions or numeric reductions break reproduction preconditions.
- Replay cost is high, requiring prioritization of simplifications with investigative value.

A conceptual reducer might operate as follows. This is pseudocode, not a jqwik extension API:

```text
best = original
assert evaluateFresh(best) == TARGET_FAILURE

while budget remains:
    improved = false

    for candidate in simplerCandidates(best):
        if not smaller under metric:
            continue
        if candidate already tried:
            continue
        if fixture contract not preserved:
            record INVALID_INPUT
            continue

        outcome = evaluateFresh(candidate)

        if outcome == TARGET_FAILURE:
            best = candidate
            improved = true
            break

        if outcome == OTHER_FAILURE:
            record for separate investigation

        if outcome == INCONCLUSIVE:
            record inconclusive cause

    if not improved:
        break

return best along with budget status and evaluation history
```

`evaluateFresh` must rebuild the environment for each candidate. `simplerCandidates` should be finite or explicitly bounded. After each improvement, regenerate candidates from the new best counterexample.

Do not mutate collections of `best` in place while still using it as the baseline for subsequent comparisons. Use immutable data or deep enough copies so shrinking history can be re-verified.

## 13. Budgets, shrinking modes, and execution cost

jqwik offers `BOUNDED`, `FULL`, and `OFF` shrinking modes. Bounded mode fits regular runs; full mode can consume substantial time. [jqwik User Guide: Property Attributes](https://jqwik.net/docs/current/user-guide.html#optional-property-attributes).

Tie decisions to cost:

| Situation | Strategy |
|---|---|
| Fast pure policy | Allow trying many small candidates |
| Database-backed trace | Limit replay count and measure reset cost |
| Coordinated concurrent schedule | Reduce actors/steps first, keep ordering relations |
| Hard-to-reproduce timeout | Stabilize the environment before increasing budgets |
| Need to inspect initial failing sample | Temporarily disable shrinking to diagnose, keeping the failure |

When stopping due to budget exhaustion, report "best smaller sample found" rather than claiming no further shrinking is possible. Always preserve the original sample to avoid losing evidence if the shrunk sample has issues.

If most candidates are discarded because fixtures become invalid, fix the data model or dependency construction before simply increasing timeouts. If each replay is slow, move what can be checked into the pure domain layer while keeping necessary integration tests for real guarantees.

## 14. From counterexamples to evidence and regression tests

### 14.1. Retaining both original and shrunk samples

A useful report contains:

| Field | Content |
|---|---|
| Property or BR-ID | Violated invariant |
| Original sample | Data or trace when first discovered |
| Shrunk sample | Readable version for reproduction |
| Initial fixture | Actor, object, state, timestamp |
| Expected/actual | Decision, state, and effects |
| First divergence point | First step differing from model |
| Reproduction info | Seed, tool versions, generator, and relevant config |
| Shrinking outcome | Exhausted current moves or stopped due to budget |
| Scope | Pure domain, adapter, transaction, or external system |

Use synthetic data and symbolic identifiers whenever possible. If masking IDs or data in reports, apply consistent mapping so relationships like same user, different tenant, or same key remain visible. Never put real tokens, secrets, or customer data into regression fixtures.

### 14.2. Seeds aid reproduction but do not replace regression cases

A seed alongside code and generator versions helps recreate generation in the right environment. When generators or tools change, the same seed may no longer produce the old sample.

Therefore:

1. Keep the seed to investigate the run.
2. Save the confirmed concrete trace or data.
3. Name tests after the forbidden behavior.
4. Assert meaningful data and effects, not just exceptions or HTTP status codes.
5. Keep the property running to continue discovering other variants.

Regression tests should not copy-paste huge reports, random IDs, or unrelated fields. They should clearly show why that case once failed.

### 14.3. Verifying the full scope of the fix

For a refund bug, the small counterexample might need only a single call against a previously refunded state. However, the fix must still be validated in context:

- Remaining-amount rule is right in the domain.
- Application service actually enforces the rule.
- Database prevents two concurrent requests from exceeding the total.
- Retries create no additional refund effects.

Shrinking clarifies the failure condition; it does not add defensive layers or prove the entire processing pipeline.

## 15. Common pitfalls

| Mistake | Consequence | Improvement |
|---|---|---|
| Caring only that the test stays red | Final sample may be a different bug | Clearly identify properties and violation classes |
| Shrinking every number to 0 | Erases boundary or overflow conditions | Generate via offsets and domain relations |
| Shrinking IDs independently | Breaks self-approval or same-object links | Use relational roles and factories |
| Deleting all steps before failure | PAY/APPROVE loses preconditions | Preserve dependencies or report unbuildable fixture |
| Arbitrarily "repairing" data | Accidentally repairs away the attack scenario | Specify reconstruction rules and verify witnesses |
| Overly aggressive filtering | Wastes generation time, yields few useful samples | Construct structures satisfying relations by design |
| Saving only the seed | Hard to reproduce after generators evolve | Save concrete sample as a regression test |
| Sharing state across replays | Flaky failures | Reset all required context |
| Treating timeouts as business violations | Wrong root-cause conclusions | Classify inconclusive outcomes |
| Calling results globally minimal | Overstates reducer capabilities | Report shrink moves and budget |
| Checking only status | Misses duplicate effects or wrong amounts | Observe snapshots and effects |
| Assuming shrinking proves security | Overlooks gaps in properties and generators | Combine examples, properties, and tests at the right layers |

## 16. Practice exercises

### Exercise 1: Refund exceeding remaining balance

Using the generator in the example, explain why the over-remaining relation holds as all three root components shrink.

Find a small dataset exposing the comparison against total captured amount. Then add a property for valid cases so an always-reject implementation cannot pass the suite.

### Exercise 2: Shrinking self-approval

Design a fixture where the actor is the creator, in the same tenant, with approver permission. Describe identifier simplifications that preserve this relationship.

Explain why downgrading the role to a regular user or switching tenants causes the counterexample to lose focus on self-approval.

### Exercise 3: Duplicate payment submission trace

Start with a trace containing submit, approve, two `PAY` calls with the same key, and many read commands. Propose an order for attempting to delete command groups.

Specify the initial fixture, preconditions that must not be lost, and observations proving a second payment intent occurred.

### Exercise 4: Stale approval decision

Build a sequence of submit, approve, edit total amount, then pay under a re-approval policy. Shrink total amounts and versions while preserving that the old decision does not cover the new data.

Distinguish candidates that stop reproducing the bug from candidates that trigger a different exception.

### Exercise 5: Shrinking a concurrent schedule

Describe two requests reading the same version before writing. Choose the minimal synchronization points that must stay to reproduce a specific violation you define.

State the limits of an in-memory model and what must be confirmed with real transactions/storage mechanisms.

## 17. Evaluation criteria for a shrinking strategy

- Shrunk sample still exhibits the same business violation under investigation.
- Background data is meaningful while abusive behavior is not filtered out.
- Equality, inequality, boundary-exceeding, and time-dependent relations are preserved.
- Traces do not silently lose referenced objects or preconditions.
- Every candidate replays from a clean state and is reproducible.
- Unrelated errors or timeouts are recorded separately from the target bug.
- Simplification moves have a clear, cycle-free order and a budget.
- Reports retain original sample, shrunk sample, expected/actual, and guarantee scope.
- Confirmed counterexamples are turned into readable regression tests.
- Transaction, idempotency, and concurrency guarantees are tested at the appropriate layer.

A good shrinking strategy helps engineering teams see the broken business relationship in the least noisy scenario possible. Its value lies in keeping the bug meaningful, reproducible, and directly translatable into a clear regression test.
