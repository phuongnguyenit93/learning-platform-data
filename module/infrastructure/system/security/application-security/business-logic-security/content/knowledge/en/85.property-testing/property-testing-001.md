# Invariant property tests — Testing business invariant properties

## 1. Why should an invariant be tested as a property?

In the **Property Testing** chapter of the business logic security content, invariant property tests verify conditions that must always hold across observable business states after many purposefully generated inputs and sequences of operations.

For example, a refund system must ensure that the total accepted refunded amount does not exceed the captured amount. A test like "capture 100,000, refund 30,000, 70,000 remaining" illustrates one valid case. A stronger property is: for every sequence of refund requests within the defined domain, after each completed command, the amount used for refunds remains within budget, the records match the total, and rejected commands cause no business side effects.

Bugs such as duplicate submissions, tenant switching, negative numbers, exceeding limits across multiple refunds, or exploiting integer overflow often appear in combinations that example-based test authors have not anticipated. Property-based testing helps find counterexamples to the described rules, though its effectiveness depends on the quality of the rules, the generators, and how results are observed.

After this lesson, you will be able to:

- Write an invariant precisely enough to turn it into an assertion.
- Distinguish state invariants, command preconditions/postconditions, and multi-run relationships.
- Generate data and command sequences containing valid, invalid, repeated, and boundary cases.
- Check invariants after every step, not only at the end of a sequence.
- Use shrunk counterexamples to create understandable regression tests.
- Identify which parts need additional verification at the database, transaction, and external integration layers.

## 2. From a business statement to a testable specification

### 2.1. Related property types

| Property type | Question | Example |
| --- | --- | --- |
| State invariant | What must a valid state always satisfy? | Total refunded amount is non-negative and does not exceed captured amount |
| Precondition | When is a command eligible to be accepted? | The caller is permitted to issue refunds in the transaction's tenant |
| Postcondition | If a command succeeds or fails, what must hold? | Success increases the amount by the exact figure; rejection leaves business data unchanged |
| Cross-run relation | Does changing how a call is made alter the outcome outside the rules? | Resending the same command does not issue another refund |
| Sequence property | Does every step across multiple commands preserve the conditions? | Multiple individual refunds do not collectively exceed the budget |

Not every assertion should be called a state invariant. "The amount does not change after a rejected command" is a relationship between the state before and after the command. It helps protect the invariant, but it requires two snapshots to check.

### 2.2. Simple formal form

Let `S0` be a valid initial state, `c` be a command, and `step(S, c)` be the execution outcome. For an invariant `I`, what we want to check is:

```text
I(S0)

For every attempted command c:
    S' = observable state after the command completes
    I(S') still holds

If c is rejected:
    businessSnapshot(S') == businessSnapshot(S)
```

When running on a system with transactions, the "observable state" is usually the committed state after a command. It is not necessary to require every intermediate SQL statement inside a transaction to represent a complete aggregate for that same transaction. You must choose the observation boundary that matches the system's guarantees.

A finite run only checks the samples that were generated. A property test is not a formal proof for every possible input and execution schedule that may exist.

### 2.3. Avoiding overly vague statements

| Statement not clear enough | Testable statement |
| --- | --- |
| Refunds must be safe | For each transaction, the total budget used for refunds lies in `[0, captured]` |
| No duplicate submissions allowed | Same tenant, target object, caller, key, and command content do not create an additional logical refund |
| Wrong permissions do nothing | Does not change the total, refund records, version, or business side effects of the object |
| Approval follows the proper workflow | Every transition to APPROVED must have a source state and approver satisfying policy |
| Price cannot be modified | After the price-lock step, commands not authorized to edit price preserve the trusted price snapshot |

Statements must be grounded in an agreed-upon business specification. Do not infer "always true" solely from the current behavior of the source code, because the current code may itself be what is wrong.

## 3. Running model: refund budget

### 3.1. Example assumptions

Consider a payment transaction within a tenant that has captured a positive amount `capturedVnd`. Each refund request has a caller, an amount, and an idempotency key. The illustrative policy is:

- Only someone with refund capability in the same tenant may execute the command.
- The refund amount must be positive and must not exceed the remaining budget.
- An already accepted key only replays the result for the same caller and the same amount.
- Reusing a key for a different command causes a conflict and does not create an additional refund.
- A rejected request does not alter business data.

In the pure model of this lesson, `refundedVnd` is the **budget already claimed by accepted refunds**. It does not assert that the payment gateway has finished transferring the money. If a real system has `PENDING` and `SETTLED`, it is usually necessary to include amounts reserved for in-flight requests to avoid accepting too many concurrent refund commands. Rules for releasing budget upon failure must be specified and tested separately.

Monetary values in the example use `long` in whole VND units. For systems supporting multiple currencies or fractional units, currency, scale, and rounding rules must be added to the model and generators; never add values of different currencies directly.

### 3.2. Property list

Let `C` be the captured amount, `R` be the used refund budget, and `receipts` be the set of accepted refund records keyed by idempotency key.

| ID | Property | Primary assertion |
| --- | --- | --- |
| INV-01 | Never spend beyond budget | `0 <= R <= C` |
| INV-02 | Total and detail records match | `R == sum(receipts.amount)` |
| INV-03 | Every accepted refund has a positive amount | Every receipt has `amount > 0` |
| POST-01 | A new successful command has exactly one logical effect | Adds one receipt and increases `R` by the exact amount |
| POST-02 | A non-accepted command does not change business data | Before and after snapshots are equal |
| AUTH-01 | Different tenant or missing capability cannot execute | Result is DENIED; snapshot remains unchanged |
| IDEM-01 | Replaying the same command spends no extra budget | Result is REPLAYED; snapshot remains unchanged |
| POS-01 | A valid new command is actually accepted | Result is ACCEPTED and data is correct |

POS-01 is essential. A system that rejects every request could still satisfy `0 <= R <= C`, have no negative receipts, and have no duplicate refunds. That is an example where a safety property holds, yet the test suite is insufficient to confirm functionality.

Do not treat "record count did not increase" as complete proof of no side effects. In a real system, you also need to inspect versions, ledgers, outboxes, idempotency stores, and commands sent to external services. Snapshot scope must be explicitly defined.

## 4. Designing generators around business risks

### 4.1. Purposeful generation instead of pure randomness

| Data group | Samples to include | Bugs targeted |
| --- | --- | --- |
| Captured amount | 1, typical values, large values supported by the domain | Boundary errors and integer overflow |
| Refund amount | -1, 0, 1, exact remaining amount, remaining + 1 | Accepting negative numbers, wrong comparison operators |
| Identity | Valid actor, different user in same tenant, user in another tenant, actor lacking capability | Permission confusion and scope confusion |
| Key | New key, repeated key, same key with different actor or amount | Duplicate recording, replay to wrong subject |
| Sequence | Empty, single command, multiple commands, successes mixed with rejections | Testing only each command in isolation |
| Baseline state | Unrefunded, partially refunded, budget exhausted | Checking against initial total instead of remaining balance |

Including empty sequences is useful for checking the initial state. However, if most samples are empty or immediately rejected, branches that mutate data will be rarely exercised.

### 4.2. Generating dependent values

To test "a valid command is accepted", `amount` needs to be generated in `[1, captured]`. If you generate two independent numbers and discard most samples via preconditions, test execution time may be spent mostly filtering out samples.

To test exceeding the budget after a prior refund, you can construct it structurally:

```text
captured >= 2
first in [1, captured - 1]
remaining = captured - first
second = remaining + 1

refund(first, key-1)  -> must succeed
refund(second, key-2) -> must be rejected and leave data unchanged
```

Ensure that arithmetic inside the generator itself cannot overflow. If the domain approaches numeric type limits, use exact arithmetic or build data from explicitly bounded components.

### 4.3. Generating both valid commands and abusive behavior

A generator that only produces valid sequences can verify functionality, but misses intentional permission violations, invalid states, and repeated requests. Conversely, a generator that only produces invalid data often never drives the system into sensitive states.

You should combine both groups: properties whose premises are reliably constructed to test a single rule, and mixed sequences to uncover interactions across multiple rules. Do not filter out all unauthorized commands using generator preconditions and then conclude that the system blocks unauthorized access.

## 5. Java example: pure aggregate for testing

The following example uses Java 17+. It is an in-memory sequential execution model used for writing property tests. It does not replace transactions, database constraints, user authentication, or payment gateway integration.

`Actor` represents a server-verified permission context; `canRefund` is not a field a caller can self-submit to grant permissions. The example assumes model identifiers are valid and non-null.

Illustrative code for `RefundLedger.java`:

```java
package example.security;

import java.util.HashMap;
import java.util.Map;

public final class RefundLedger {
    public record Actor(String userId, String tenantId, boolean canRefund) {}
    public record Receipt(String actorId, long amountVnd) {}
    public record Snapshot(
            long capturedVnd,
            long refundedVnd,
            Map<String, Receipt> receipts) {}

    public enum Result {
        ACCEPTED, REPLAYED, DENIED, INVALID, CONFLICT, EXCEEDS_CAPTURE
    }

    private final String tenantId;
    private final long capturedVnd;
    private long refundedVnd;
    private final Map<String, Receipt> receipts = new HashMap<>();

    public RefundLedger(String tenantId, long capturedVnd) {
        if (capturedVnd <= 0) {
            throw new IllegalArgumentException("capturedVnd must be positive");
        }
        this.tenantId = tenantId;
        this.capturedVnd = capturedVnd;
    }

    public Result refund(Actor actor, String key, long amountVnd) {
        if (actor == null
                || !tenantId.equals(actor.tenantId())
                || !actor.canRefund()) {
            return Result.DENIED;
        }
        if (key == null || key.isBlank() || amountVnd <= 0) {
            return Result.INVALID;
        }

        Receipt previous = receipts.get(key);
        if (previous != null) {
            return previous.actorId().equals(actor.userId())
                    && previous.amountVnd() == amountVnd
                ? Result.REPLAYED
                : Result.CONFLICT;
        }

        long remainingVnd = capturedVnd - refundedVnd;
        if (amountVnd > remainingVnd) {
            return Result.EXCEEDS_CAPTURE;
        }

        long nextRefundedVnd = Math.addExact(refundedVnd, amountVnd);
        receipts.put(key, new Receipt(actor.userId(), amountVnd));
        refundedVnd = nextRefundedVnd;
        return Result.ACCEPTED;
    }

    public Snapshot snapshot() {
        return new Snapshot(
            capturedVnd, refundedVnd, Map.copyOf(receipts)
        );
    }
}
```

The aggregate holds only a single payment transaction; therefore, the key map is scoped to this object. A system-wide shared idempotency store must properly scope tenant, operation, target object, and subject. Do not copy this one-dimensional map verbatim into a global table and assume the scoping remains valid.

The authorization check runs before the result replay branch. A user from another tenant must not retrieve a stored result merely by guessing the key. In this model, a user in the same tenant who has refund capability but reuses someone else's key receives `CONFLICT`, not the other user's receipt contents.

Comparing against `capturedVnd - refundedVnd` avoids overflow-prone checks like `refundedVnd + amountVnd > capturedVnd`. `Math.addExact` still makes clear that the update does not tolerate overflow; it does not replace the budget check.

## 6. Property tests with jqwik

jqwik provides `@Property`, `@ForAll` parameters, and `@Provide` providers to generate inputs across many test tries. When it finds a sample that falsifies a property, the tool can attempt to shrink that sample. How to declare them is described in the [jqwik User Guide — Writing Properties](https://jqwik.net/docs/current/user-guide.html#writing-properties).

The project needs the `net.jqwik:jqwik` test dependency at a version compatible with the environment and JUnit Platform runner configuration. jqwik properties are executed by the jqwik engine; do not assume JUnit Jupiter lifecycle annotations control these generated tries. The snippet below creates a fresh ledger inside each property invocation and uses `AssertionError` directly, requiring no extra assertion library.

Illustrative code for `RefundInvariantProperties.java`, in the same package as the aggregate:

```java
package example.security;

import static example.security.RefundLedger.*;

import java.math.BigInteger;
import java.util.List;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.Example;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

class RefundInvariantProperties {
    private static final Actor ALICE =
        new Actor("alice", "tenant-a", true);

    record Attempt(Actor actor, String key, long amountVnd) {}
    record ValidRefund(long capturedVnd, long amountVnd) {}

    @Provide
    Arbitrary<Long> capturedAmounts() {
        return Arbitraries.longs().between(1L, 1_000_000L);
    }

    @Provide
    Arbitrary<List<Attempt>> attempts() {
        Arbitrary<Actor> actors = Arbitraries.of(
            ALICE,
            new Actor("bob", "tenant-a", true),
            new Actor("eve", "tenant-b", true),
            new Actor("auditor", "tenant-a", false)
        );
        Arbitrary<String> keys = Arbitraries.of("k0", "k1", "k2", "k3");
        Arbitrary<Long> amounts = Arbitraries.oneOf(
            Arbitraries.of(-1L, 0L, 1L, 999_999L,
                           1_000_000L, 1_000_001L, Long.MAX_VALUE),
            Arbitraries.longs().between(-2L, 1_000_001L)
        );

        return Combinators.combine(actors, keys, amounts)
            .as(Attempt::new)
            .list().ofMinSize(0).ofMaxSize(40);
    }

    @Provide
    Arbitrary<ValidRefund> validRefunds() {
        return capturedAmounts().flatMap(captured ->
            Arbitraries.longs().between(1L, captured)
                .map(amount -> new ValidRefund(captured, amount))
        );
    }

    @Provide
    Arbitrary<Actor> forbiddenActors() {
        return Arbitraries.of(
            new Actor("eve", "tenant-b", true),
            new Actor("auditor", "tenant-a", false)
        );
    }

    @Property(tries = 500)
    void invariantsHoldAfterEveryAttempt(
            @ForAll("capturedAmounts") long captured,
            @ForAll("attempts") List<Attempt> attempts) {
        RefundLedger ledger = new RefundLedger("tenant-a", captured);
        assertInvariants(ledger.snapshot());

        for (int i = 0; i < attempts.size(); i++) {
            Attempt command = attempts.get(i);
            Snapshot before = ledger.snapshot();
            Result result = ledger.refund(
                command.actor(), command.key(), command.amountVnd()
            );
            Snapshot after = ledger.snapshot();
            String context = "step=" + i + ", command=" + command;

            assertInvariants(after);
            if (result == Result.ACCEPTED) {
                check(command.actor().tenantId().equals("tenant-a")
                        && command.actor().canRefund(), context);
                check(!before.receipts().containsKey(command.key()), context);
                check(after.receipts().size() == before.receipts().size() + 1,
                      context);
                check(after.receipts().get(command.key()).equals(
                    new Receipt(command.actor().userId(), command.amountVnd())
                ), context);

                BigInteger delta = BigInteger.valueOf(after.refundedVnd())
                    .subtract(BigInteger.valueOf(before.refundedVnd()));
                check(delta.equals(BigInteger.valueOf(command.amountVnd())),
                      context);
            } else {
                check(before.equals(after), context + ", result=" + result);
            }
        }
    }

    @Property(tries = 300)
    void validRefundIsAcceptedAndRetryHasNoExtraEffect(
            @ForAll("validRefunds") ValidRefund sample) {
        RefundLedger ledger = new RefundLedger("tenant-a", sample.capturedVnd());

        check(ledger.refund(ALICE, "same-key", sample.amountVnd())
                == Result.ACCEPTED, "valid refund must be accepted");
        Snapshot once = ledger.snapshot();
        check(once.refundedVnd() == sample.amountVnd(), "wrong accepted amount");
        check(once.receipts().size() == 1, "one logical refund expected");
        assertInvariants(once);

        check(ledger.refund(ALICE, "same-key", sample.amountVnd())
                == Result.REPLAYED, "same command must be replayed");
        check(once.equals(ledger.snapshot()), "retry changed business data");
    }

    @Property(tries = 200)
    void forbiddenActorCannotReplayAnAcceptedCommand(
            @ForAll("validRefunds") ValidRefund sample,
            @ForAll("forbiddenActors") Actor forbidden) {
        RefundLedger ledger = new RefundLedger("tenant-a", sample.capturedVnd());
        check(ledger.refund(ALICE, "cached-key", sample.amountVnd())
                == Result.ACCEPTED, "setup must succeed");
        Snapshot before = ledger.snapshot();

        check(ledger.refund(forbidden, "cached-key", sample.amountVnd())
                == Result.DENIED, "authorization must precede replay");
        check(before.equals(ledger.snapshot()), "denied command mutated state");
    }

    @Property(tries = 200)
    void changedPayloadCannotReuseAnAcceptedKey(
            @ForAll("validRefunds") ValidRefund sample) {
        RefundLedger ledger = new RefundLedger("tenant-a", sample.capturedVnd());
        check(ledger.refund(ALICE, "payload-key", sample.amountVnd())
                == Result.ACCEPTED, "setup must succeed");
        Snapshot before = ledger.snapshot();

        // The generator bounds amount to 1_000_000, so +1 cannot overflow.
        check(ledger.refund(ALICE, "payload-key", sample.amountVnd() + 1)
                == Result.CONFLICT, "changed command must conflict");
        check(before.equals(ledger.snapshot()), "conflict mutated state");
    }

    @Example
    void aSecondRefundMustNotWrapAroundLong() {
        RefundLedger ledger = new RefundLedger("tenant-a", Long.MAX_VALUE);
        check(ledger.refund(ALICE, "large", Long.MAX_VALUE - 1)
                == Result.ACCEPTED, "setup must succeed");
        Snapshot before = ledger.snapshot();

        check(ledger.refund(ALICE, "extra", 2L)
                == Result.EXCEEDS_CAPTURE, "overflow must not bypass budget");
        check(before.equals(ledger.snapshot()), "overflow attempt mutated state");
        assertInvariants(ledger.snapshot());
    }

    private static void assertInvariants(Snapshot snapshot) {
        check(snapshot.capturedVnd() > 0, "invalid captured amount");
        check(snapshot.refundedVnd() >= 0, "negative refunded amount");
        check(snapshot.refundedVnd() <= snapshot.capturedVnd(), "over-refund");

        BigInteger sum = BigInteger.ZERO;
        for (Receipt receipt : snapshot.receipts().values()) {
            check(receipt.amountVnd() > 0, "non-positive receipt");
            sum = sum.add(BigInteger.valueOf(receipt.amountVnd()));
        }
        check(sum.equals(BigInteger.valueOf(snapshot.refundedVnd())),
              "receipts and total disagree");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

### 6.1. Why does the example include both properties and examples?

Properties explore many inputs, while `@Example` locks in a known boundary case. You do not need to rely on random generation always hitting the exact combination `Long.MAX_VALUE - 1` followed by adding 2. Example-based testing and property-based testing complement each other.

Bounding amounts in regular generators keeps samples readable; it also limits what those properties have checked. If the real domain supports larger values, corresponding generator groups are needed; do not infer that the entire `long` range has been verified just because there is one near-boundary example.

### 6.2. Why use BigInteger in assertions?

If the test sums receipts using the same numeric type and the same overflow-prone calculation as production, both can fail in the same way. `BigInteger` computes sums and deltas without wrap-around, providing a more independent arithmetic oracle.

However, the snapshot is still retrieved from the implementation under test. If the implementation simultaneously corrupts both the total and the receipts while keeping them consistent with each other, INV-02 may still pass. Postconditions on accepted commands, specific amounts, permissions, and before/after snapshots help catch that class of discrepancy. For larger business logic, an independent reference model may be needed.

### 6.3. Why is the number of keys small?

Four keys make key collisions occur frequently within a sequence, creating opportunities to test replay and conflict. If a fresh UUID were generated for every command, properties about duplicate requests might almost never be exercised.

This is not a rule to use few keys in production. The generator is designed to make risky interactions occur at a frequency useful for testing.

The providers do not yet generate `null`, blank keys, or malformed identifiers. Those are validation groups requiring separate properties; do not describe the illustrative test suite as covering all inputs of an API.

## 7. Checking after every step and observing coverage

### 7.1. An end-of-sequence invariant can hide mid-sequence bugs

Suppose a buggy implementation allows the amount to temporarily exceed the budget, and a later adjustment brings the amount back to a valid level. If the test only inspects the final state, it misses the invalid state that was committed and may already have triggered side effects.

Therefore, the loop in the example checks INV-01, INV-02, and INV-03 after every command. When a failure occurs, information about the step and command helps identify the prefix that led the system into the invalid state. For more complex assertions, include the property ID, step, before/after snapshots, and command result in diagnostic messages.

The snapshot must be a stable capture. If `before` points to the same mutable map that the command will modify, before/after comparison can lose its meaning. The example uses `Map.copyOf` and immutable receipts to avoid aliasing test data.

### 7.2. Avoiding properties that pass because the relevant scenario was never reached

Consider the property:

```text
If the request is in APPROVED state, then approvedBy differs from requesterId.
```

If the generator never produces a successful approval, the property above can always pass without ever testing separation between creator and approver. This is a case where the premise never occurs, often called a vacuous pass.

Practical measures:

- Include generators that reliably construct prerequisite states, such as create -> submit -> approve with a valid actor.
- Include properties asserting that valid commands must succeed, not only checking that data is uncorrupted.
- Track result categories such as ACCEPTED, REPLAYED, DENIED, CONFLICT, and EXCEEDS_CAPTURE.
- Verify that important data categories appear: exhausted budget, different tenant, repeated key, exact boundary.

Statistics are signals about what samples ran; they do not replace assertions. If you want to guarantee a scenario is tested on every CI run, use a structured property that constructs that scenario or a fixed example rather than hoping random probability is high enough.

### 7.3. Do not copy the entire implementation as the oracle

A reference model should be small and express the specification differently from the implementation. For example, the model can hold the set of accepted refund commands and sum them using `BigInteger`, while production uses a total column alongside a transaction and an outbox.

If the model calls the same policy, the same summation function, and the same mapper as production, many defects can be shared. Conversely, an overly complex model identical to the system becomes a second implementation that is hard to trust. Choose an abstraction small enough that readers can cross-check it against the business statement.

## 8. Shrinking and actionable counterexamples

### 8.1. From a long sequence to a short business bug

Suppose the code erroneously checks `amount <= captured` per command, ignoring the already refunded total. An easy-to-understand counterexample is:

```text
captured = 100
refund(60, key-a) -> ACCEPTED
refund(60, key-b) -> ACCEPTED

refunded = 120 > captured
```

After shrinking, a simpler counterexample might be:

```text
captured = 1
refund(1, key-a) -> ACCEPTED
refund(1, key-b) -> ACCEPTED   // bug: budget already exhausted
```

This is an illustrative shape, not a guarantee that jqwik will always return these exact two values or find the globally smallest sample. The generator, how smallness is measured, domain constraints, and shrinking time all affect the result. The mechanism is presented in [jqwik User Guide — Result Shrinking](https://jqwik.net/docs/current/user-guide.html#result-shrinking).

### 8.2. Preserving meaning during shrinking

If fields have dependent relationships, generators must be built so that shrunk samples still represent a meaningful scenario. For instance, a property asserting "refunding the exact allowed remaining amount" must preserve `amount == remaining`, rather than having it hold only by coincidence in the original sample.

For sequences where IDs or keys reference earlier commands, dropping a step can orphan the referenced object. You can use a symbolic command model or a structured generator that maintains the relationship between creation and usage steps. Do not catch every fixture-creation error and treat it as a passing run; doing so can swallow the counterexample itself.

### 8.3. Workflow for handling a failing property

1. Save the seed, shrunk sample, property ID, and code/generator revision.
2. Read the counterexample as a business scenario, not just a stack trace.
3. Determine whether the bug lies in the implementation, property statement, generator, or observation environment.
4. Create a fixed example test from any important counterexample.
5. Fix the root cause and keep the property to continue finding unknown cases.

You can temporarily pin a seed with `@Property(seed = "424242")` while investigating. Reproducibility also depends on generator code, tool version, and execution environment; a seed does not replace retaining a concrete counterexample. Do not leave a single seed pinned forever and assume the test suite is still exploring diverse new data.

## 9. Applying to state machines and object-level authorization

Invariants can combine business data with approval workflows and identity, rather than checking only arithmetic sums.

| Context | Invariant or relation to check | How to generate important scenarios |
| --- | --- | --- |
| Approval | Approver differs from creator | Generate users with multiple roles and attempt self-approval |
| Workflow | APPROVED can only be reached via valid steps | Generate approve before submit, resubmit after approve |
| Price lock | Locked price does not change via unauthorized commands | Inject price/total fields into edit commands after the lock step |
| Tenant isolation | Tenant-B commands do not mutate tenant-A aggregates | Use real objects belonging to another tenant |
| Permission revocation | New commands enforce permissions per freshness contract | Commit permission revocation, then execute the next command |
| Events | Business events exist only for accepted transitions | Mix rejected, replayed, and successful commands |

A stateful generator can choose commands based on the current state. For security testing, retain the ability to **attempt** invalid commands and verify they are rejected. If you define preconditions only for valid commands and skip everything outside those preconditions, you have not tested the defense against step-skipping.

Some properties are statements about history, not just the current snapshot. `approvedBy != requesterId` does not prove the object ever passed through SUBMITTED. Checking transition sources requires observing before/after versions, a trustworthy transition history, or a command-sequence model.

For real-time permission changes, clearly define the effective point in time. A permission revocation already committed before a new command starts differs from a revocation running concurrently with an already started command. Properties must accurately describe the system's guarantees rather than assuming every permission change takes effect instantaneously everywhere.

## 10. From pure aggregates to transactions and real systems

### 10.1. Sequential property tests do not prove concurrency safety

The `RefundLedger` class in the example is not thread-safe. Sequential properties do not prove that two concurrent real transactions issuing refunds will stay within budget.

For example, with `captured = 100` and `refunded = 0`, two independent commands both request a refund of 80. Each transaction can see a remaining budget of 100 before the other commits. Without protecting the read–check–write sequence, both may be accepted even though the arithmetic in each individual request is correct.

To test at the database layer:

1. Generate state and commands such that each command is valid individually, but their sum exceeds the remaining balance.
2. Use two separate transactions/connections and a deterministic synchronization mechanism to induce contention.
3. Wait for the commands to complete and commit or rollback according to the outcome.
4. Read the committed state from a fresh context.
5. Verify the total budget, receipts, outbox, and each command's result.

Do not infer external side effects solely from the total column. If a lost update overwrites the total so `refunded` stays 80 while two refund commands of 80 were sent externally, INV-01 on the total column may pass while business correctness has already failed. Cross-checking totals against detail records and side effects is essential.

Techniques such as locking, optimistic versioning, conditional updates, or appropriate serialization mechanisms must be chosen according to architecture. Property tests verify the intended guarantee of that choice; they do not create atomicity themselves.

### 10.2. Reading true state after a command completes

When using an ORM, do not merely re-read an entity cached in the test's persistence context. Observe the committed state using a new transaction/context or an appropriate cache-clearing method.

Fixtures must be created and committed where requests can read them. A test wrapped in a rolling-back transaction does not guarantee that another HTTP transaction sees the fixture or that all commit-time checks/errors have executed.

Property samples must be isolated from one another. Creating a new aggregate per try in unit tests is straightforward; with a database, you may need a test schema, namespaced data, or controlled cleanup. Choose an approach that preserves shrinking and failure reproduction.

### 10.3. Side effects and mid-step failures

If a successful refund creates a ledger entry and an outbox record, the changes must be consistent with the designed transaction. Fault-injection properties can introduce controlled failure points:

| Failure point | Guarantee to verify |
| --- | --- |
| Before writing | No new business data exists |
| After writing ledger but before commit | Rollback leaves no partial local changes |
| After commit but before response | Resending the command does not create a second logical refund |
| Worker reprocesses message | Does not create additional financial effects beyond idempotency rules |
| Payment gateway times out with unknown result | Executes reconciliation/retry workflow per contract, does not blindly refund again |

A database rollback cannot recall a command already executed at the payment gateway. Therefore, coordination and idempotency at that boundary must be tested, not just asserting the absence of local records after rollback.

The invariant "no additional logical refund is generated" also differs from "the physical message is delivered exactly once". Systems with redelivery mechanisms must test deduplication or idempotency on the receiving side.

## 11. Maintaining a valuable property suite

### 11.1. Separating properties for diagnosability

One long property checking everything can make it hard to tell what failed. You can split properties into arithmetic, authorization, replay, conflict, and mixed-sequence groups while reusing invariant assertion helpers.

Do not replace the entire authorization matrix test suite with random generators. The matrix ensures mandatory permission combinations are explicitly verified; property tests expand data ranges and operation orderings around those rules.

### 11.2. Evaluating fault-detection capability

In a development environment, use deliberate faulty mutations to evaluate the test suite:

| Faulty mutation | Property that should catch it |
| --- | --- |
| Compare each command's amount only against captured | INV-01 after a multi-refund sequence |
| Omit positive amount check | INV-03 and invariant that invalid commands do not decrease total |
| Add to budget again on replay | IDEM-01, INV-02, or POST-01 |
| Omit tenant check | AUTH-01 and principal assertion on ACCEPTED |
| Read cache before authorization | Property that forbidden actors cannot replay accepted commands |
| Always return DENIED | POS-01 |
| Use overflow-prone addition for limit check | Long.MAX_VALUE boundary example and large-value generator |
| Update only total without adding receipt | INV-02 and POST-01 |

If a faulty mutation does not fail any test, review both the generated data and the assertions. Increasing the number of tries will not fix a property that does not observe the broken behavior.

### 11.3. Choosing try counts and preserving reproducibility

In-memory unit properties usually allow many more samples than tests involving databases or networks. Choose try counts based on cost and risk; `tries = 500` in the example is an illustrative budget, not a safety threshold.

Keep boundary cases and regression counterexamples running deterministically. Dedicate data generation to exploring further. On failure, record the command sequence, seed, revision, and tool versions; never log tokens, cookies, or real customer data into test logs.

If nondeterminism arises from time, UUIDs, processing order, or external services, consider injecting controlled clocks, ID sources, or adapters. The generator's seed cannot control every source of nondeterminism in the system.

## 12. Common pitfalls

| Pitfall | Consequence | Adjustment |
| --- | --- | --- |
| Writing "does not throw exception" properties | Wrong behavior returning normally still passes | Assert business decisions and business state |
| Checking only the final state | Misses violations committed mid-sequence | Check after every command at the observation boundary |
| Generating only invalid inputs | Most requests get blocked before core logic | Reliably construct valid cases and deep workflow sequences |
| Filtering out all abusive behavior | Security guardrails go untested | Attempt invalid commands and assert proper rejection |
| Checking only the upper bound | Total could go negative or details could mismatch | Combine lower bound, total–detail match, and postconditions |
| Sharing mutable fixtures across tries | Order-dependent failures, hard to reproduce and shrink | Reset or create fresh state for each try |
| Snapshot referencing mutable maps | "Before" snapshot mutates alongside "after" | Capture immutable data or appropriate deep copies |
| Computing expected using production functions | Shared bugs leave tests green | Use an independent specification and exact arithmetic when needed |
| Equating local rollback with no external effect | Payment gateway may already have executed the command | Test both side-effect boundaries and retries |
| Treating many runs as complete proof | Misses ungenerated data ranges and schedules | State scope clearly; add integration and concurrency tests |

## 13. Practice exercise

Extend the example to support pending and settled refund requests:

```text
capturedVnd > 0
reservedVnd >= 0
settledVnd >= 0
reservedVnd + settledVnd <= capturedVnd
```

1. Define when a new command reserves budget, when reserved funds move to settled, and when budget is released.
2. Write a property asserting that `settle` on a pending request does not change the total used budget.
3. Generate sequences `request -> settle -> settle again`, `request -> fail -> new request`, and `request -> timeout -> resend`.
4. Add actors from different tenants and same-key/different-payload requests; assert decisions and snapshots after every step.
5. Use overflow-safe independent summation, and add cases confirming valid requests are accepted.
6. Identify which side effects must be verified in the database/outbox and what an in-memory model cannot prove.

Before writing code, agree on how to handle a timeout result whose success or failure is unknown. If it is not yet known whether the refund occurred, a property that automatically releases budget immediately may encourage accepting additional commands and cause over-refunding beyond captured funds. Precisely stating invariants and state boundaries is what determines the value of the test suite.
