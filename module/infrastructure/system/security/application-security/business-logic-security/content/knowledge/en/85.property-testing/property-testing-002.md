# Transition property tests — Testing properties for state transitions

This lesson belongs to the **Property Testing** chapter of the business logic security module (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`). It focuses on testing state transition steps to detect approval bypass paths, unauthorized actions, reuse of stale decisions, or repeated execution of business effects.

An order passing through valid status names is not guaranteed to be secure: the approver may belong to another tenant, the price may have changed after approval, or a payment command may be executed twice. Therefore, transition property tests must verify **transition conditions, protected data, and operation effects**, rather than only comparing the final status name.

After this lesson, you should be able to:

- Model state transitions using current state, command, subject, and trusted context.
- Write properties for allowed transitions, forbidden transitions, and invariants after every step.
- Generate command sequences containing both valid behavior and abuse scenarios.
- Cross-check the system against an independent reference model using Java/jqwik.
- Shrink failing sequences and turn them into reproducible regression tests.
- Identify parts requiring additional testing with real transactions, concurrency contention, or external system integration.

## 1. From fixed examples to properties of every state transition

### 1.1. Fixed examples and properties complement each other

An example-based test typically checks a specific scenario:

```text
Order is in PENDING_APPROVAL.
Valid approver approves the order.
Result is APPROVED.
```

A transition property expresses a more general rule:

```text
For every order awaiting approval and valid context,
if approval is accepted:
  the approver must be authorized for that specific order;
  the new status must be APPROVED;
  protected attribute data must remain unchanged;
  version must change according to contract.

For any state or subject not meeting the conditions:
  approval must be rejected;
  business data and success effects must not be produced.
```

Property-based testing creates many inputs from generators to search for counterexamples. A finite run is not a mathematical proof over the entire state space. The strength of the test suite depends on the properties, the expectation model, the input distribution, and the ability to observe effects.

### 1.2. Bugs often hide in the operation history

Consider these three sequences:

```text
SUBMIT → APPROVE → PAY
SUBMIT → CANCEL → APPROVE → PAY
SUBMIT → APPROVE → PAY → PAY
```

If you only check that the final status is `PAID`, all three might look successful. Yet the second sequence attempts to pay a cancelled order; the third attempts to execute payment twice.

OWASP recommends building misuse cases to test workflow completion when steps are skipped or executed out of order. Transition property testing brings this approach into command sequences that can be generated and executed automatically. [OWASP WSTG: Circumvention of Work Flows](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/06-Testing_for_the_Circumvention_of_Work_Flows/).

## 2. Completely modeling a transition step

A step can be described as:

```text
transition(state, command, actor, trustedContext)
    → Accepted(newState, effects)
    | Rejected(reason)
    | Replayed(previousResult)
```

Where:

- `state` is the current snapshot of the business object.
- `command` is the intended action, such as submit, approve, or pay.
- `actor` is the identity and permission attributes from an authenticated source.
- `trustedContext` includes server time, quotes, policies, or other loaded/verified data.
- `effects` are the intended side effects, such as writing the order, creating a payment intent, or recording a business event.
- `Replayed` exists only if the contract supports returning the result of a previous request.

### 2.1. Business state is larger than an enum

The observable state may be:

```text
OrderSnapshot = (
  orderId,
  tenantId,
  ownerId,
  status,
  totalMinor,
  currency,
  version,
  approvedVersion,
  paymentIntentCount
)
```

Two snapshots both having `status = APPROVED` but differing in total amount or tenant are not the same business state.

For example, if an order was approved at version 7 and then its price changed at version 8, checking `status == APPROVED` may be insufficient. The contract might require `approvedVersion == currentVersion`, or return the order to pending status when sensitive data changes. The policy must be defined before writing the property.

### 2.2. Separating transition edges and guards

An edge represents which transition can exist:

```text
PENDING_APPROVAL --APPROVE--> APPROVED
```

A guard decides when that edge may be taken:

```text
actor is in the same tenant as the order
AND actor has the approver role
AND actor is not the order creator
AND approved data is still valid
```

Checking the graph while ignoring guards misses authorization bugs. Checking guards while ignoring the current state misses step-skipping or reopening terminal states.

## 3. Illustrative contract: order requiring approval

The rules below are specific assumptions of this lesson, not mandatory rules for every system.

- The creator may submit a draft order, pay an approved order, and cancel an order before payment.
- An approver in the same tenant, other than the creator, may approve a pending order.
- A creator who also holds the approver role still cannot self-approve.
- Only an `APPROVED` order may be paid.
- `PAID` and `CANCELLED` have no outgoing transitions within the example's scope.
- A rejected command does not change status, version, or success effects.
- A valid command increments version by exactly one.
- An order creates at most one payment intent in this model.
- The core example does not yet support replay via idempotency key; repeated commands after success are re-evaluated against the current state.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: SUBMIT by creator
    PENDING_APPROVAL --> APPROVED: APPROVE by valid approver
    APPROVED --> PAID: PAY by creator
    DRAFT --> CANCELLED: CANCEL by creator
    PENDING_APPROVAL --> CANCELLED: CANCEL by creator
    APPROVED --> CANCELLED: CANCEL by creator
```

Contract table:

| Previous state | Command | Allowed subject | Next state |
|---|---|---|---|
| DRAFT | SUBMIT | Creator | PENDING_APPROVAL |
| PENDING_APPROVAL | APPROVE | Approver in same tenant, not creator | APPROVED |
| APPROVED | PAY | Creator | PAID |
| DRAFT | CANCEL | Creator | CANCELLED |
| PENDING_APPROVAL | CANCEL | Creator | CANCELLED |
| APPROVED | CANCEL | Creator | CANCELLED |
| All remaining cases | Any command in example | None | Rejected, business data unchanged |

A "terminal state" is always scope-dependent. A system with refunds may allow `PAID → REFUND_PENDING`; that requires its own model and properties. Do not apply "PAID never changes" to a different domain where the contract includes additional valid transitions.

## 4. Properties to check

### P1. Accept only allowed edges and guards

For each step:

```text
accepted
  ⇔ edge (stateBefore.status, command.action) exists
     AND actor satisfies the edge's guard
     AND data/context conditions all hold
```

The biconditional matters: the system must reject forbidden operations and still accept allowed ones. If you only write "when it succeeds, the state is right", an implementation that always rejects could pass the property.

### P2. Rejected commands produce no business changes

```text
Rejected ⇒ businessSnapshotAfter = businessSnapshotBefore
```

The snapshot should include status, version, amounts, tenant, ownership relations, and protected success effects.

Security audits for rejected attempts may be recorded if that is an intentional design. Therefore, you do not necessarily compare all logs or metrics for exact equality. You must distinguish security audit logs from "approved" events, charge commands, or success records.

### P3. Success produces exact postconditions

```text
Accepted ⇒
  statusAfter = target status in contract
  versionAfter = versionBefore + 1
  unmodified attributes remain unchanged
```

Depending on the domain, you may also check the approver, approval timestamp, and approved data version. Do not assert only that status "changed".

### P4. Preconditions must hold at the step being evaluated

In the illustrative model:

```text
PAY accepted ⇒ state immediately before PAY is APPROVED
APPROVE accepted ⇒ state immediately before APPROVE is PENDING_APPROVAL
```

In a model with price edits or permission revocations, conditions must be checked against current data. The fact that an actor previously held a permission or an order was previously approved is not enough to allow the next step.

### P5. Effects are not duplicated outside the contract

```text
0 ≤ paymentIntentCount ≤ 1
```

The first valid `PAY` command creates one payment intent; subsequent `PAY` calls must not create another. This is a safety property on the effect count within the model, not yet a guarantee of "charging exactly once" across a real payment system.

### P6. Invariants must hold after every prefix of a sequence

For a sequence `c1, c2, ..., cn`, check after each step:

```text
S0 --c1--> S1 --c2--> S2 ... --cn--> Sn
I(S0), I(S1), I(S2), ..., I(Sn)
```

If the system temporarily records an invalid effect at step 2 and corrects it at step 3, checking only `Sn` misses the bug. For a pure domain model, checking after each command suffices to observe operation boundaries; seeing partial writes inside a single command requires other tests.

## 5. Oracle: the expectation model must be independent

An **oracle** is the basis for determining the correct result. In transition property testing, the oracle is typically a small reference model.

A good model:

- Expresses the contract using an edge table or simple rules.
- Does not call production authorization, transition, or pricing functions to compute expected results.
- Maintains its own expected state.
- Compares allow/reject decisions, data, and observable effects after each command.
- Is cross-checked against agreed-upon business examples.

A weak model:

```text
expectedAllowed = production.canTransition(command)
actual = production.execute(command)
assert actual.allowed == expectedAllowed
```

If both functions share a faulty guard, the property can agree with the bug.

Sharing enum types or simple data structures is usually not an issue. Sharing business decision logic to compute both actual and expected is the main risk. Even an independently written model can be wrong due to misunderstood requirements; fixed examples and discussions with business owners are needed to validate the contract.

## 6. Designing command sequence generators

### 6.1. Generating both allowed and forbidden operations

Generators should include:

| Group | Example | Goal |
|---|---|---|
| Happy path | SUBMIT → APPROVE → PAY | System permits valid business flows |
| Step skipping | PAY directly from DRAFT | Prevent payment without approval |
| Out of order | APPROVE → SUBMIT | Prevent approving unsubmitted orders |
| Repeated step | APPROVE → APPROVE | Prevent recreating a successful decision |
| Post-cancellation | CANCEL → APPROVE → PAY | Prevent reopening cancelled orders outside contract |
| Wrong permission | Creator self-approves; someone else pays | Object-level guards are enforced |
| Cross-tenant | Tenant-B approver approves tenant-A order | Roles cannot cross tenant scope |
| Stale data | Edit price after approval then PAY | Prevent using an invalidated decision |

Do not filter out all invalid commands using generator preconditions. Doing so tests only valid paths and eliminates the exact attack behaviors you need to probe.

If using a stateful testing tool that only runs actions when preconditions hold, include dedicated actions representing forbidden requests and assert rejection, or maintain a separate property for arbitrary sequences.

### 6.2. Purely random sequences easily miss deep paths

Suppose every step chooses uniformly across many actors and actions. Sequences may be repeatedly rejected at `DRAFT`, or cancel early and spend most of the time testing `CANCELLED`.

You should combine:

1. Free-form sequences to test varied orderings and invalid operations.
2. Valid prefixes to reliably reach `PENDING_APPROVAL` or `APPROVED`, followed by an arbitrary suffix.
3. Prefixes reaching a terminal state to verify no further effects are created.
4. Valid sequences mutated in exactly one factor: actor, tenant, version, amount, or time.

Do not simply increase the number of tries when the input distribution is not reaching the areas you need to test.

### 6.3. Creating a fresh system for each try

Each sequence sample must start from a known state, such as a brand-new draft order. Do not reuse the same fake repository, event buffer, or mutable objects across multiple tries.

If stale data persists, results become run-order dependent and shrinking becomes hard to reproduce. With I/O adapters, an appropriate data isolation, reset, or transaction strategy is needed.

## 7. Java/jqwik example: step-by-step comparison against a model

The following example uses Java 17 or later. The test suite requires jqwik running on JUnit Platform and the JUnit Jupiter API for assertions. `@Property`, `@ForAll`, `Arbitrary` generators, and combinators are jqwik components; the official guide describes how to combine generators and run properties. [jqwik User Guide](https://jqwik.net/docs/current/user-guide.html#combining-arbitraries).

To remain self-contained, the snippet includes an in-memory SUT and a table-driven reference model. When applying this to a project, replace `OrderMachine` with an adapter calling real domain logic while keeping the expected model independent.

The core code checks only status, actor categories, version, and payment intent count. Amounts, quotes, time, transactions, and idempotency are extended in later sections.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;

import net.jqwik.api.Arbitraries;
import net.jqwik.api.Arbitrary;
import net.jqwik.api.Combinators;
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;
import net.jqwik.api.Provide;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TransitionProperties {
    enum Status {
        DRAFT, PENDING_APPROVAL, APPROVED, PAID, CANCELLED
    }

    enum Action {
        SUBMIT, APPROVE, PAY, CANCEL
    }

    enum Actor {
        OWNER("u-1", "tenant-a", false),
        APPROVER("u-2", "tenant-a", true),
        OWNER_WITH_APPROVER_ROLE("u-1", "tenant-a", true),
        OTHER_CUSTOMER("u-3", "tenant-a", false),
        FOREIGN_APPROVER("u-4", "tenant-b", true);

        final String userId;
        final String tenantId;
        final boolean canApprove;

        Actor(String userId, String tenantId, boolean canApprove) {
            this.userId = userId;
            this.tenantId = tenantId;
            this.canApprove = canApprove;
        }
    }

    record Command(Action action, Actor actor) {}

    record Snapshot(
            Status status,
            long version,
            int paymentIntents,
            List<Action> successfulActions) {}

    record Edge(Status from, Action action) {}

    // Illustrative SUT: decides via guards and switch.
    static final class OrderMachine {
        private final String tenantId = "tenant-a";
        private final String ownerId = "u-1";
        private Status status = Status.DRAFT;
        private long version;
        private int paymentIntents;
        private final List<Action> successfulActions = new ArrayList<>();

        boolean execute(Command command) {
            Actor actor = command.actor();

            if (!tenantId.equals(actor.tenantId)) {
                return false;
            }

            boolean authorized = switch (command.action()) {
                case APPROVE ->
                        actor.canApprove && !ownerId.equals(actor.userId);
                case SUBMIT, PAY, CANCEL -> ownerId.equals(actor.userId);
            };
            if (!authorized) {
                return false;
            }

            Status next = switch (command.action()) {
                case SUBMIT -> status == Status.DRAFT
                        ? Status.PENDING_APPROVAL : null;
                case APPROVE -> status == Status.PENDING_APPROVAL
                        ? Status.APPROVED : null;
                case PAY -> status == Status.APPROVED
                        ? Status.PAID : null;
                case CANCEL -> switch (status) {
                    case DRAFT, PENDING_APPROVAL, APPROVED ->
                            Status.CANCELLED;
                    default -> null;
                };
            };

            if (next == null) {
                return false;
            }

            status = next;
            version++;
            successfulActions.add(command.action());
            if (command.action() == Action.PAY) {
                paymentIntents++;
            }
            return true;
        }

        Snapshot snapshot() {
            return new Snapshot(
                    status, version, paymentIntents,
                    List.copyOf(successfulActions));
        }
    }

    // Oracle: edge table and actor sets derived from contract,
    // without calling SUT guards or execute.
    static final class ReferenceModel {
        private static final Map<Edge, Status> EDGES = Map.of(
                new Edge(Status.DRAFT, Action.SUBMIT),
                Status.PENDING_APPROVAL,
                new Edge(Status.PENDING_APPROVAL, Action.APPROVE),
                Status.APPROVED,
                new Edge(Status.APPROVED, Action.PAY),
                Status.PAID,
                new Edge(Status.DRAFT, Action.CANCEL),
                Status.CANCELLED,
                new Edge(Status.PENDING_APPROVAL, Action.CANCEL),
                Status.CANCELLED,
                new Edge(Status.APPROVED, Action.CANCEL),
                Status.CANCELLED);

        private static final Set<Actor> OWNERS = Set.of(
                Actor.OWNER, Actor.OWNER_WITH_APPROVER_ROLE);

        private static final Map<Action, Set<Actor>> ALLOWED_ACTORS = Map.of(
                Action.SUBMIT, OWNERS,
                Action.APPROVE, Set.of(Actor.APPROVER),
                Action.PAY, OWNERS,
                Action.CANCEL, OWNERS);

        private Status status = Status.DRAFT;
        private long version;
        private int paymentIntents;
        private final List<Action> successfulActions = new ArrayList<>();

        boolean execute(Command command) {
            Status next = EDGES.get(new Edge(status, command.action()));
            if (next == null
                    || !ALLOWED_ACTORS.get(command.action())
                            .contains(command.actor())) {
                return false;
            }

            status = next;
            version++;
            successfulActions.add(command.action());
            if (command.action() == Action.PAY) {
                paymentIntents++;
            }
            return true;
        }

        Snapshot snapshot() {
            return new Snapshot(
                    status, version, paymentIntents,
                    List.copyOf(successfulActions));
        }
    }

    @Provide
    Arbitrary<List<Command>> traces() {
        Arbitrary<Action> actions = Arbitraries.of(Action.values());
        Arbitrary<Actor> actors = Arbitraries.of(Actor.values());

        return Combinators.combine(actions, actors)
                .as(Command::new)
                .list()
                .ofMinSize(0)
                .ofMaxSize(40);
    }

    private void checkTrace(List<Command> trace) {
        OrderMachine sut = new OrderMachine();
        ReferenceModel model = new ReferenceModel();

        assertEquals(model.snapshot(), sut.snapshot());

        for (int index = 0; index < trace.size(); index++) {
            Command command = trace.get(index);
            Snapshot before = sut.snapshot();
            String context = "step=" + index
                    + ", command=" + command + ", trace=" + trace;

            boolean expectedAccepted = model.execute(command);
            boolean actualAccepted = sut.execute(command);
            Snapshot after = sut.snapshot();

            assertEquals(expectedAccepted, actualAccepted, context);
            assertEquals(model.snapshot(), after, context);

            if (!expectedAccepted) {
                assertEquals(before, after, context);
            }
            assertTrue(
                    after.paymentIntents() >= 0
                            && after.paymentIntents() <= 1,
                    context);
            assertEquals(
                    (long) after.successfulActions().size(),
                    after.version(),
                    context);
        }
    }

    @Property(tries = 600)
    void arbitraryTransitionsMatchContract(
            @ForAll("traces") List<Command> trace) {
        checkTrace(trace);
    }

    @Property(tries = 300)
    void arbitrarySuffixAfterApprovalPreservesContract(
            @ForAll("traces") List<Command> suffix) {
        List<Command> trace = new ArrayList<>(List.of(
                new Command(Action.SUBMIT, Actor.OWNER),
                new Command(Action.APPROVE, Actor.APPROVER)));
        trace.addAll(suffix);
        checkTrace(trace);
    }

    @Property(tries = 300)
    void arbitrarySuffixAfterPaymentCreatesNoSecondIntent(
            @ForAll("traces") List<Command> suffix) {
        List<Command> trace = new ArrayList<>(List.of(
                new Command(Action.SUBMIT, Actor.OWNER),
                new Command(Action.APPROVE, Actor.APPROVER),
                new Command(Action.PAY, Actor.OWNER)));
        trace.addAll(suffix);
        checkTrace(trace);
    }
}
```

### 7.1. What is the test suite checking?

- Arbitrary sequences containing both valid and invalid commands, including a cross-tenant actor and a creator holding the approver role.
- SUT and model freshly initialized for each sample.
- After every command, comparison of both the acceptance decision and the entire observable snapshot.
- Rejected commands must keep the snapshot unchanged.
- Version equals the number of accepted transitions in the illustrative contract.
- Payment intent count does not exceed one.
- Valid prefixes force the test suite to reach the approved or paid state, reducing reliance on accidentally generating a full valid path.

The try counts and length 40 are illustrative budgets, not general security thresholds. Adjust them based on runtime, workflow depth, and distribution statistics.

### 7.2. Why must snapshots copy collections?

If the snapshot keeps a reference to the SUT's mutable list, the `before` variable could also mutate after executing the command. Then, before/after comparison can mask bugs.

`List.copyOf` creates an unmodifiable snapshot of the enum action list. When elements are mutable objects, a suitably deep immutable snapshot must be designed; copying only the outer collection shell is not enough.

### 7.3. Why not check only invariants?

The invariant `paymentIntents <= 1` will not catch a system that always rejects. Comparing `expectedAccepted` against `actualAccepted` forces the system to perform valid transitions.

Conversely, comparing only the decision without observing the snapshot misses cases that return `false` yet have already incremented the version or created an effect beforehand.

### 7.4. Limitations of a finite actor fixture

The actor set in the code represents equivalence classes serving a specific contract, not every possible identity. When moving to a real system, add actors with the same user ID in different tenants, actors with revoked permissions, service principals, or delegation relationships if the domain supports them.

Do not extend the model by assuming a single role name represents all permission relationships. Subjects must be constructed from a trusted principal, not from client-supplied role/tenant fields.

## 8. Reading counterexamples and shrinking

Suppose the implementation is mutated to allow `PAY` from `PENDING_APPROVAL`. The test suite might report a long sequence; after shrinking, the counterexample might reduce to:

```text
SUBMIT(OWNER)
PAY(OWNER)

Model: rejects PAY, stays PENDING_APPROVAL, paymentIntents = 0.
Buggy SUT: accepts PAY, becomes PAID, paymentIntents = 1.
```

If the state check on approval is removed, another counterexample might be:

```text
APPROVE(APPROVER)

Model: rejects because the order is still DRAFT.
Buggy SUT: accepts and transitions to APPROVED.
```

Shrinking searches for a smaller input that still falsifies the property; the outcome depends on the generator and shrinker, not necessarily yielding the globally smallest counterexample. jqwik reporting provides the failing sample and seed for reproduction. [jqwik User Guide: Result Shrinking](https://jqwik.net/docs/current/user-guide.html#result-shrinking).

Handling workflow:

1. Read the first step where actual diverges from the model, not just the final state.
2. Identify whether the bug lies in the implementation, model, generator, or an unclear contract.
3. Save the seed, tool versions, and relevant configuration data for reproduction.
4. Convert the shrunk sequence into an explicit regression test.
5. Fix the responsible layer, then keep both the regression test and the property.

Do not rely solely on saving seeds as a long-term specification: changes to generators or tool versions can cause the same seed to produce a different sample. Concrete command sequences are more readable and durable evidence for known bugs.

When generators produce dependent relationships such as "approve the current version", shrinking must preserve or recompute that relationship according to the model. If shrinking turns a sample into invalid data from step one, the deeper bug being sought may be masked.

## 9. Extending state transitions with amounts and approval decisions

A critical bug class occurs when data changes while permission to proceed remains intact.

Suppose a `CHANGE_TOTAL` command is added. Two possible contracts are:

| Policy | When total is edited after approval | Required property |
|---|---|---|
| Lock data after approval | Reject modification | Total, status, and version stay unchanged when rejected |
| Allow edit but require re-approval | Increment version, invalidate approval, return to pending status | Cannot PAY before approving the new version |

Do not mix the two policies in the same expected model without specifying the contract.

With the re-approval policy, generate sequences such as:

```text
SUBMIT → APPROVE(version 2)
→ CHANGE_TOTAL(new price, version 3)
→ PAY
```

Property:

```text
PAY accepted
  ⇒ current approval covers the exact data version being paid
  AND payment total matches server-canonical total
  AND currency matches
```

Beyond price changes, test changing quantities, cost-affecting addresses, beneficiaries, or service tiers according to the real domain. Identify which fields invalidate approval; do not assume every edit, such as an internal note, has the same effect.

When testing integer amounts, generate data around boundaries: 0, 1, exact limit, and limit plus one. If partial refunds exist, track captured and refunded totals across the entire sequence:

```text
0 ≤ total refunded ≤ total captured
```

This property must be checked after every refund. Addition/subtraction must respect numeric representation limits; avoid using overflow-prone addition to compute wrong expected values.

## 10. Time, stale versions, and permissions changing between steps

### 10.1. Time is a controllable input

Add a current time and an `ADVANCE_TIME` command to the model, or pass an explicit timestamp to each command. Do not use `sleep` to wait for quotes or decisions to expire.

If the contract defines validity as `now < expiresAt`, generate at least three points:

```text
expiresAt - one precision unit → still valid
expiresAt                      → expired
expiresAt + one precision unit → expired
```

Precision must match the layer under test. Policies using `Instant` can test nanoseconds; adapters storing timestamps at lower precision need separate testing when data passes through the database.

### 10.2. Re-checking currently applicable data

Meaningful sequences:

```text
Load version 7 snapshot
→ object is modified to version 8
→ send command based on version 7
```

```text
Actor has permission
→ permission is revoked
→ actor sends approval command
```

Expected outcomes depend on policy: whether current permissions or permissions at the time a specific delegation was issued apply; whether stale-version commands are accepted or must conflict. Decisions must be written down clearly and applied to the right step.

In pure properties, current versions and permissions are model-controlled data. Confirming that the real system reloads permissions, handles caches, or prevents writes on stale snapshots requires testing the corresponding adapters.

## 11. Idempotency is a result category, not just a self-loop

In the core example, a second `PAY` is rejected because `PAID` is a terminal state. A real API may receive a retry with the same idempotency key and return the stored result.

In that case, distinguish:

- `Accepted`: a new operation was recorded.
- `Replayed`: returns the result of the same completed operation.
- `Rejected`: violates permissions, payload, state, or other conditions.

Illustrative property:

```text
Replayed ⇒ does not increment business version
           does not create a new payment intent
           result belongs to the proper access scope

Same key but different business payload
  ⇒ conflict, creates no new effect

New key on an already paid order
  ⇒ must still obey the order's state rules
```

Generators should include matching/different keys, matching/different payloads, and matching/different actors/tenants. Key scope, fingerprint, and retention period must follow the real contract; knowing a key string does not grant permission to read sensitive results.

Do not write a property asserting that state must change after every successful command if success can be a replay. Likewise, do not treat a self-loop as safe merely because status did not change: a charge effect might still be executed again.

If a fake stores idempotency in a `Map`, the property only tests the fake's decisions and sequential behavior. It does not prove that key acquisition is atomic or that crash recovery is correct.

## 12. Observing effects, transactions, and concurrency contention

### 12.1. Observing intent and real effects at the right layer

`paymentIntents` in the illustrative code is an in-memory business-intent counter. In a real system, you can observe:

- Stored order record and version.
- Payment intent or outbox records.
- Commands sent through a fake integration gateway in unit tests.
- Ledger or balance after the operation.
- Success events emitted per contract.

Tests should distinguish "payment intent created", "request sent to provider", and "provider captured funds". A single integer in a fake does not represent all of those stages.

### 12.2. Injecting failures at processing boundaries

At the integration layer, extend traces with scenarios such as:

```text
Validation passes → order write fails
Order write succeeds → outbox write fails in the same transaction
Send payment request → timeout with unknown result
Receive payment callback → receive the same callback again
```

Postconditions must match the design:

- Writes within the same transaction commit or roll back together.
- Do not report success based on an unpersisted snapshot.
- Duplicate callbacks do not credit/record money twice.
- Unknown payment outcomes are handled via defined reconciliation/retry mechanisms.

Do not assume a database rollback can undo a charge already executed by an external system. Tests must follow the idempotency, reconciliation, or compensation mechanism the system actually uses.

### 12.3. Sequential sequences do not prove concurrency safety

Two transactions can both read `APPROVED, version 7`, both pass policy checks, and race to execute `PAY`. Sequential properties do not automatically reproduce this situation.

You must test with real storage mechanisms or a controlled execution-schedule coordinator:

```text
A reads version 7
B reads version 7
A attempts to write PAID conditioned on version 7
B attempts to write PAID conditioned on version 7
```

The contract may require that only one update succeeds; the other receives a conflict or an appropriate replay result. For external effects, you must still confirm effects are not duplicated across the integration boundary.

A version comparison in a pure function only checks snapshot data. Compare-and-set, locking, or storage constraints must be tested where they are actually enforced.

## 13. Measuring trace distribution and coverage

The number of property tries does not tell you what the generator actually exercised. Monitor the following dimensions:

| Observation dimension | Examples that must appear |
|---|---|
| Valid edges | DRAFT/SUBMIT, PENDING_APPROVAL/APPROVE, APPROVED/PAY |
| Forbidden pairs | DRAFT/PAY, CANCELLED/APPROVE, PAID/PAY |
| Actor guards | Valid subject, self-approval, other owner, other tenant |
| Decisions | Accepted, Rejected, and Replayed if supported |
| Depth | Before submit, after approve, after pay/cancel |
| Data boundaries | Before expiry, expired, matching version, stale version |
| Effects | 0, 1, and attempts to create a second effect |

If many samples stop at `DRAFT`, increase the proportion of valid prefixes. If most traces cancel early, separate post-cancellation properties from properties exploring the payment path.

With a finite number of states and actions, you can enumerate all state/action pairs to verify basic decisions. Trace-generating properties add coverage for history, data, and multi-step interactions; there is no need to replace clear finite check tables with randomness.

A pragmatic CI strategy:

1. Run fixed regression tests and properties with a moderate budget on every change.
2. Save failing samples along with context so developers can reproduce them.
3. Run larger trace budgets or additional data combinations as workflows require.
4. Keep transaction, concurrency, and integration tests aligned with each transition's risk level.

Do not lower quality by ignoring hard-to-reproduce failures. First determine whether data was not reset, time was uncontrolled, the model was wrong, or a real bug occurred.

## 14. Common mistakes and fixes

| Mistake | Why it misses issues | Improvement |
|---|---|---|
| Assert only final state | Wrong effects may occur at intermediate steps | Check after every command |
| Generate only valid actions | Never tests step-skipping, wrong permissions, or repeated steps | Include intentionally invalid actions |
| Check only invariants | A system that always rejects can still pass | Also compare decisions against the model |
| Expected calls back into production | The same bug affects both sides | Use an independent table/model |
| Snapshot holds mutable references | Before-snapshot mutates along with SUT | Use appropriately immutable snapshots |
| Track only the status enum | Misses modified amounts, tenant, version, or effects | Expand observable state |
| Use seed as sole evidence | Generator changes invalidate old sequences | Save explicit regression traces |
| Increase tries without measuring distribution | Never reaches target state regions | Use targeted prefixes and trace groups |
| Treat a sequential fake as concurrency proof | No real transaction contention occurs | Add tests against real storage mechanisms |
| Apply monotonic properties to every domain | Refunds or reopenings may be valid | Write properties per specific graph and contract |

## 15. Practice exercises

### Exercise 1: Detecting approval bypass

In the illustrative SUT, allow `PAY` from `PENDING_APPROVAL`. Predict the short counterexample sequence, then use the property to verify it. After fixing, keep a regression test for that bypass path.

### Exercise 2: Testing creator/approver separation

Remove the condition that the approver must differ from the creator. Identify which actor in the fixture exposes the bug and what prefix is required before calling `APPROVE`.

Add a property with a `SUBMIT` prefix that tries actor groups, so finding the bug does not depend entirely on arbitrary sequences.

### Exercise 3: Data changes invalidating approval

Add `CHANGE_TOTAL` under the re-approval policy. Extend the snapshot with total amount and approved version, then verify that new data cannot be paid using an old approval.

Generate totals at and beyond boundaries; ensure quote or canonical data generators maintain valid relationships so tests reach the target guard.

### Exercise 4: Retries and idempotency

Add `Replayed`, keys, and fingerprints to the model. Verify that same key/same content creates no new effect; same key/different content is rejected; a different key does not bypass the paid state.

Explicitly note which parts are mocked by fakes and which require atomic storage testing.

### Exercise 5: Separating sequential and concurrent safety

Describe a schedule where two requests concurrently pay version 7. Write expected outcomes for both requests and for the total effect count. Identify which tests can run in memory and which require transactions or payment provider integration.

## 16. Completion criteria for a transition property test suite

- Contract has clear edge table, guards, protected data, and effects.
- Model is independent of SUT business decision logic.
- Generators cover valid paths, step-skipping, repeated steps, post-cancellation, and wrong permissions.
- Deep states are reached purposefully.
- Every sample starts from fresh data and controllable time.
- Both decisions and snapshots are compared after every step, not only at trace end.
- Rejections do not mutate business data or produce success effects.
- Replay is distinguished from new transitions and rejections if supported by contract.
- Counterexamples are reproducible and preserved as regression tests once fixed.
- Guarantee scope is documented for pure domain, transactions, concurrency, and external systems.

Transition property tests turn a business workflow into a set of rules testable across many operation histories. The quality of the suite shows in its ability to catch an invalid transition along with its associated data and effects, while still permitting valid transitions under the contract.
