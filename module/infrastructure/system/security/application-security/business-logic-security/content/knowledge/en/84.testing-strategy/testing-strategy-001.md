# Business rule unit tests

## 1. Which business rules do unit tests protect?

Unit tests for business rules verify that a decision or state transition occurs only when the business conditions are met. In business logic security, these conditions typically involve object-level permissions, monetary amounts, processing order, approval authority, and the identity of a command that may be resubmitted.

For example, the fact that a refund function returns a `Refund` object is not enough to conclude that the behavior is correct. It is necessary to check that the caller has permission on that payment, that the request has been approved for the right revision, that the amount is still within the refundable limit, and that the action does not reuse an already terminated command.

This lesson belongs to the **Testing Strategy** chapter of the **Business Logic Security** (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`) module. The focus is on designing unit tests to detect bypassed approvals, tampered prices or amounts, unauthorized operations, and duplicate command handling. The examples connect business invariants, state machines, object-level authorization, transactions, and idempotency, while distinguishing what can be proven at the unit level from what must be verified at the integration level.

After this lesson, the reader will be able to:

- Translate business descriptions into testable preconditions, actions, and outcomes.
- Select valid cases, rejected cases, boundary values, and combinations likely to be abused.
- Write Java unit tests with deterministic inputs and implementation-independent outcomes.
- Use test doubles in the right places, avoiding mocking the very rule being protected.
- Recognize the limits of unit tests with stale data, transactions, concurrency, and external side effects.

## 2. Defining the unit under test and the boundary of evidence

A unit does not have to be a single method or a single class. It can be a policy, a domain aggregate, or a small group of objects that together perform a business behavior. What matters is being able to test that behavior independently of the database, network, wall-clock time, and external services.

### 2.1. Three types of behavior that commonly need testing

| Behavior type | Example | What the unit test should observe |
| --- | --- | --- |
| Pure decision | Should refund execution be allowed given the current facts? | The decision, reason code, and no mutation of inputs. |
| Domain state transition | The request transitions from `APPROVED` to pending execution. | New state, revision, facts, and generated domain events. |
| Application orchestration | Fetch data, evaluate policy, persist command, or return previous result. | Returned outcome and business-meaningful interactions with collaborators. |

A pure policy that takes input data and returns a decision is a good starting point. There is no need to mock Spring, HTTP, or a database to verify a limit comparison. However, a pure policy only decides over a snapshot. It does not prove that the snapshot is still valid at transaction commit time.

### 2.2. What unit tests cannot prove on their own

| Question | What unit tests can check | Additional evidence required |
| --- | --- | --- |
| Does the requested amount exceed the remaining balance? | Formulas and comparison branches on given inputs. | Concurrency testing to protect the total amount when multiple commands run simultaneously. |
| Is execution allowed only after approval? | Policy and state machine reject invalid states. | Integration testing to check that endpoints, jobs, and write paths actually use that mechanism. |
| Is the same command prevented from executing twice? | Decision given an existing idempotency record. | Unique constraints, atomic claim of execution rights, retries, and crash recovery. |
| When rejected, is the partner called? | The service does not invoke the dispatch port on the rejection branch. | Integration testing to verify wiring and real effects. |
| Does a transaction rollback release the reservation? | The service handles error signals according to the contract. | Testing with a real database and real transaction boundaries. |

Two sequential calls in a unit test are not evidence against race conditions. A fake repository storing data in a `Map` also cannot replace database locking, isolation levels, or constraints.

## 3. Turning rules into a test contract

### 3.1. Write down clearly what must hold

Example with a refund flow:

```text
R1 — Execution permission:
  The caller has execution permission on a request belonging to their tenant.
  The request must be linked to the correct payment within the same tenant.

R2 — Approval:
  The request is in the APPROVED state.
  The approval decision belongs to the right request and the right revision.
  The approver is different from the creator; the decision is still valid.
  The amount does not exceed the limit allowed by the approval decision.

R3 — Refund limit:
  amount > 0; currency matches the payment.
  captured >= 0; refunded >= 0; reserved >= 0.
  refunded + reserved <= captured.
  amount <= captured - refunded - reserved.

R4 — Duplicate commands:
  A business command identity does not produce unauthorized extra effects on retry.
  The same idempotency key with a different payload must be handled as a conflict.
```

`captured` is money successfully collected, `refunded` is money successfully refunded, and `reserved` is money currently held for unfinished refunds. When a refund succeeds, the corresponding amount moves from the reserved portion to the refunded portion; it must not remain counted in both after the transition completes.

These rules form the contract of the example. If actual business requirements allow the creator to self-approve within a small threshold or use a custom fee calculation, that exception must be documented and explicitly tested. Unit tests should not invent a policy that the business owner has not confirmed.

### 3.2. Build a decision table before writing assertions

| Code | Change from the valid dataset | Expected outcome |
| --- | --- | --- |
| `UT-01` | No changes; amount equals the exact remaining balance. | Allow execution evaluation. |
| `UT-02` | Caller belongs to another tenant. | Reject for insufficient permission. |
| `UT-03` | Request points to a different payment. | Reject for invalid object relation. |
| `UT-04` | Request is still `DRAFT` or `SUBMITTED`. | Reject due to state. |
| `UT-05` | No approval decision exists. | Reject for missing approval. |
| `UT-06` | Amount was edited; new revision differs from the approved revision. | Reject stale approval. |
| `UT-07` | Approver is the same person as the creator. | Reject self-approval per example rules. |
| `UT-08` | Current time is exactly equal to the expiration time. | Reject per the defined validity window. |
| `UT-09` | Amount is 0 or negative. | Reject invalid amount. |
| `UT-10` | Amount exceeds remaining balance by one minor unit. | Reject for exceeding limit. |
| `UT-11` | Currency does not match. | Do not compare amounts as if they were the same currency. |
| `UT-12` | Balance data is already inconsistent. | Do not proceed to allow value movement. |
| `UT-13` | Amount exceeds the limit of the approval decision. | Reject even if the payment still has sufficient funds. |

Most tests should start from a valid dataset and change exactly one factor. This makes the rejection reason unambiguous. Afterward, add meaningful combinations, such as a stale approval combined with an increased amount, or revoked permissions before a retry.

If every case has both the wrong tenant and the wrong state, the test suite could still pass even if the state check were completely deleted: the tenant check would block everything beforehand.

## 4. Separating policy from infrastructure for testability

The example below uses Java 17 syntax and JUnit Jupiter in the test section, without depending on Spring. The policy returns a decision based on server-provided facts. The illustrative snippets omit dependency configuration or the full refund execution flow.

Assumptions of the model:

- IDs and currency are non-null and already normalized when facts are constructed. A full implementation needs to check those preconditions at the appropriate boundary.
- `Approval` comes from a trusted store of approval decisions, not from client-submitted fields. The approver's authority is checked when the decision is created and according to the validity policy chosen by the system.
- `mayExecuteRefund` is the raw permission result; the policy also checks the tenant and object links. Real systems may need additional permissions by unit, group, or individual payment.
- Monetary values use integers in the smallest unit defined for the currency. In the VND fixture, one unit represents one dong.
- The decision is valid strictly before `expiresAt`; at `expiresAt` itself, it is expired.

```java
import java.time.Instant;
import java.util.Objects;

public final class RefundPolicy {
    public enum State {
        DRAFT, SUBMITTED, APPROVED, EXECUTION_PENDING, SUCCEEDED, FAILED
    }

    public enum Decision {
        ALLOW,
        FORBIDDEN,
        INVALID_RELATION,
        INVALID_STATE,
        APPROVAL_REQUIRED,
        APPROVAL_STALE,
        SELF_APPROVAL,
        APPROVAL_EXPIRED,
        APPROVAL_LIMIT_EXCEEDED,
        INVALID_AMOUNT,
        CURRENCY_MISMATCH,
        INVALID_BALANCE,
        INSUFFICIENT_REMAINING
    }

    public record Actor(
            String userId, String tenantId, boolean mayExecuteRefund) {}

    public record Request(
            String id, String paymentId, String tenantId, String createdBy,
            long revision, State state, String currency, long amountMinor) {}

    public record Approval(
            String requestId, long approvedRevision, String approvedBy,
            long maxAmountMinor, Instant expiresAt) {}

    public record Balance(
            String paymentId, String tenantId, String currency,
            long capturedMinor, long refundedMinor, long reservedMinor) {}

    public Decision evaluate(
            Actor actor, Request request, Balance balance,
            Approval approval, Instant now) {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(request);
        Objects.requireNonNull(balance);
        Objects.requireNonNull(now);

        if (!actor.mayExecuteRefund()
                || !actor.tenantId().equals(request.tenantId())) {
            return Decision.FORBIDDEN;
        }
        if (!request.paymentId().equals(balance.paymentId())
                || !request.tenantId().equals(balance.tenantId())) {
            return Decision.INVALID_RELATION;
        }
        if (request.state() != State.APPROVED) {
            return Decision.INVALID_STATE;
        }
        if (approval == null || !request.id().equals(approval.requestId())) {
            return Decision.APPROVAL_REQUIRED;
        }
        if (request.revision() != approval.approvedRevision()) {
            return Decision.APPROVAL_STALE;
        }
        if (request.createdBy().equals(approval.approvedBy())) {
            return Decision.SELF_APPROVAL;
        }
        if (!now.isBefore(approval.expiresAt())) {
            return Decision.APPROVAL_EXPIRED;
        }
        if (request.amountMinor() <= 0) {
            return Decision.INVALID_AMOUNT;
        }
        if (!request.currency().equals(balance.currency())) {
            return Decision.CURRENCY_MISMATCH;
        }
        if (request.amountMinor() > approval.maxAmountMinor()) {
            return Decision.APPROVAL_LIMIT_EXCEEDED;
        }

        long captured = balance.capturedMinor();
        long refunded = balance.refundedMinor();
        long reserved = balance.reservedMinor();
        if (captured < 0 || refunded < 0 || reserved < 0
                || refunded > captured || reserved > captured - refunded) {
            return Decision.INVALID_BALANCE;
        }
        long remaining = captured - refunded - reserved;
        return request.amountMinor() <= remaining
                ? Decision.ALLOW
                : Decision.INSUFFICIENT_REMAINING;
    }
}
```

Checking `reserved > captured - refunded` is done after establishing that the numbers are non-negative and `refunded <= captured`. As a result, the subtraction used to compute the remaining balance avoids adding two large numbers that could overflow `long`. The operand order with `||` in Java also ensures later expressions are not evaluated once an earlier condition is true.

`ALLOW` only means the passed-in facts satisfy the policy. It is not an indefinitely reusable permit. The execution layer must still preserve the invariant when updating data through transactions, locks, conditional updates, or equivalent concurrency mechanisms.

The reason codes here are an internal contract for the domain and tests. The API layer may need to map them to more generic errors to avoid leaking data outside the caller's access scope. A policy unit test does not implicitly dictate HTTP status codes.

## 5. Writing unit tests with deterministic inputs

### 5.1. Valid fixtures and fixed time

A fixture is the dataset prepared for a test. Use a small, readable fixture that satisfies all preconditions, then vary the factor under test. Avoid hiding dozens of default values inside a builder so that readers cannot tell why a test is allowed to proceed.

The example below places `RefundPolicy` and the test in the same package. The `request` and `approval` helper methods build facts and do not call the policy to derive the expected result.

```java
import java.time.Instant;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RefundPolicyTest {
    private static final Instant NOW =
            Instant.parse("2030-01-01T00:00:00Z");

    private final RefundPolicy policy = new RefundPolicy();

    private static RefundPolicy.Actor actor() {
        return new RefundPolicy.Actor("operator-1", "tenant-a", true);
    }

    private static RefundPolicy.Request request(long amount, long revision) {
        return new RefundPolicy.Request(
                "refund-request-1", "payment-1", "tenant-a", "maker-1",
                revision, RefundPolicy.State.APPROVED, "VND", amount);
    }

    private static RefundPolicy.Approval approval(
            long revision, String approver, Instant expiresAt) {
        return new RefundPolicy.Approval(
                "refund-request-1", revision, approver, 100_000L, expiresAt);
    }

    private static RefundPolicy.Approval validApproval() {
        return approval(3L, "manager-1", NOW.plusSeconds(60));
    }

    private static RefundPolicy.Balance balance() {
        return new RefundPolicy.Balance(
                "payment-1", "tenant-a", "VND",
                100_000L, 20_000L, 30_000L);
    }

    static Stream<Arguments> amountCases() {
        return Stream.of(
                Arguments.of(-1L, RefundPolicy.Decision.INVALID_AMOUNT),
                Arguments.of(0L, RefundPolicy.Decision.INVALID_AMOUNT),
                Arguments.of(1L, RefundPolicy.Decision.ALLOW),
                Arguments.of(49_999L, RefundPolicy.Decision.ALLOW),
                Arguments.of(50_000L, RefundPolicy.Decision.ALLOW),
                Arguments.of(50_001L,
                        RefundPolicy.Decision.INSUFFICIENT_REMAINING));
    }

    @ParameterizedTest(name = "amount={0}, expected={1}")
    @MethodSource("amountCases")
    void evaluatesAmountAgainstRemaining(
            long amount, RefundPolicy.Decision expected) {
        var actual = policy.evaluate(
                actor(), request(amount, 3L), balance(), validApproval(), NOW);

        assertEquals(expected, actual);
    }

    @Test
    void rejectsExecutionByActorFromAnotherTenant() {
        var outsider = new RefundPolicy.Actor("operator-2", "tenant-b", true);

        var actual = policy.evaluate(
                outsider, request(10_000L, 3L), balance(), validApproval(), NOW);

        assertEquals(RefundPolicy.Decision.FORBIDDEN, actual);
    }

    @Test
    void rejectsChangedRevisionAfterApproval() {
        var changedRequest = request(10_000L, 4L);

        var actual = policy.evaluate(
                actor(), changedRequest, balance(), validApproval(), NOW);

        assertEquals(RefundPolicy.Decision.APPROVAL_STALE, actual);
    }

    @Test
    void rejectsApprovalByRequestCreator() {
        var selfApproval = approval(3L, "maker-1", NOW.plusSeconds(60));

        var actual = policy.evaluate(
                actor(), request(10_000L, 3L), balance(), selfApproval, NOW);

        assertEquals(RefundPolicy.Decision.SELF_APPROVAL, actual);
    }

    @Test
    void rejectsMissingApproval() {
        var actual = policy.evaluate(
                actor(), request(10_000L, 3L), balance(), null, NOW);

        assertEquals(RefundPolicy.Decision.APPROVAL_REQUIRED, actual);
    }

    @Test
    void approvalExpiresAtTheExactDeadline() {
        var expiresNow = approval(3L, "manager-1", NOW);

        var actual = policy.evaluate(
                actor(), request(10_000L, 3L), balance(), expiresNow, NOW);

        assertEquals(RefundPolicy.Decision.APPROVAL_EXPIRED, actual);
    }

    @Test
    void rejectsNonApprovedStateEvenWithAnApprovalRecord() {
        var draft = new RefundPolicy.Request(
                "refund-request-1", "payment-1", "tenant-a", "maker-1",
                3L, RefundPolicy.State.DRAFT, "VND", 10_000L);

        var actual = policy.evaluate(
                actor(), draft, balance(), validApproval(), NOW);

        assertEquals(RefundPolicy.Decision.INVALID_STATE, actual);
    }

    @Test
    void doesNotCreateRemainingValueNearLongLimit() {
        var fullyAllocated = new RefundPolicy.Balance(
                "payment-1", "tenant-a", "VND",
                Long.MAX_VALUE, Long.MAX_VALUE - 10L, 10L);

        var actual = policy.evaluate(
                actor(), request(1L, 3L), fullyAllocated, validApproval(), NOW);

        assertEquals(RefundPolicy.Decision.INSUFFICIENT_REMAINING, actual);
    }

    @Test
    void inconsistentBalanceNeverProducesAllow() {
        var inconsistent = new RefundPolicy.Balance(
                "payment-1", "tenant-a", "VND", 100L, 80L, 30L);

        var actual = policy.evaluate(
                actor(), request(1L, 3L), inconsistent, validApproval(), NOW);

        assertEquals(RefundPolicy.Decision.INVALID_BALANCE, actual);
    }
}
```

In the revision test, the amount is kept at 10,000 VND and only the revision changes. This ensures the test is not blocked earlier by another amount check that could mask a bug. A realistic attack case that increases the amount after approval can be added, but a single case with multiple invalid conditions should not be used to represent an entire rule.

The example does not list every case in the decision table. Missing branches should be added when applying this approach, such as mismatched payment relations, disabled execution permission, different currencies, and approver limits. Separating the rule table from the example helps identify untested areas rather than treating a sample snippet as a complete test suite.

### 5.2. Do not use wall-clock time in assertions

Do not test approval expiration by calling `Instant.now()` repeatedly and using `sleep` to wait for expiration. Such tests are slow, dependent on scheduling, and prone to flakiness. The policy above accepts `Instant now`, so you can check three points: just before expiration, at exact expiration, and just after expiration.

If a service retrieves the time itself, you can inject a `Clock` and use `Clock.fixed(...)` in unit tests. Time zones, business dates, and expiration timestamps must still have a clear contract. Using UTC does not by itself determine which tenant's day defines a "daily" limit.

## 6. Choosing boundary cases capable of catching security bugs

Boundaries are where off-by-one or wrong comparison operators often alter permissions or monetary values. Do not test only one small valid amount and one huge rejected amount.

### 6.1. Amounts, prices, and currencies

| Data group | Cases to include | Bugs that can be detected |
| --- | --- | --- |
| Requested amount | Negative, 0, 1, exact limit, one unit over. | Wrong sign, `<` vs `<=` error, missing positivity check. |
| Used portion | Unused, fully used, fully reserved, total exceeding captured value. | Forgetting reserved amounts or accepting inconsistent balances. |
| Large numbers | Near representation limits, valid combinations of large numbers. | Integer overflow during addition, multiplication, or unit conversion. |
| Currency | Matching currency, mismatched currency, unsupported currency at input boundary. | Comparing or transferring two currencies as if they were the same unit. |
| Decimals | Valid scale, too many fractional digits, rule-based rounding. | Values silently rounded down or losing precision during conversion. |
| Pricing inputs | Server price differs from client price; expired or ineligible coupon. | Trusting client-sent prices, applying promotions out of scope. |

If the domain uses `BigDecimal`, avoid creating money values with `new BigDecimal(0.1)` from binary floating-point numbers. Tests should demonstrate exact decimal construction and business comparison semantics. `BigDecimal.equals` considers scale as well, whereas `compareTo` compares numeric value; assertion choices must match the scale contract rather than relaxing the test to make it pass.

Do not compute the expected result by calling the exact same pricing function under test. If both use the same buggy formula, the test may pass. For example cases, calculate the expected value manually from the specification or use a small, easily verifiable independent reference model.

### 6.2. Object-level authorization

Authorization is not just a boolean role. Check independent axes:

- User in the right tenant without action permission.
- User with action permission in a different tenant.
- User with permission in the tenant who is not authorized for the specific object.
- Child object not belonging to the parent object in the request.
- Service account allowed to submit one command type but not allowed to create approval decisions itself.
- Caller with read permission on an object who is not allowed to modify amount or recipient fields.

The minimal `RefundPolicy` model covers only part of these axes. When the policy includes ownership relations or organizational unit scopes, expand the facts and corresponding tests. Do not use a `tenant-a` vs `tenant-b` test to claim you have tested object-level authorization within the same tenant.

### 6.3. Approval and revision

Include cases just below, equal to, and exceeding the authority threshold; a decision for a different request; a stale revision; an expired decision; self-approval by the creator; and a non-existent decision. If editing the recipient or price also invalidates approval, tests must show that such changes increment the revision or alter the fingerprint per contract.

The revision comparison rule in the policy does not prove that every mutation path increments the revision. That requires unit tests on the aggregate's mutation behaviors and integration tests on the write paths. For example, `changeAmount` either rejects modifications after approval or transitions back to a state requiring re-approval; never allow modified data while the old revision remains valid.

## 7. Unit tests for state machines and aggregate invariants

Returning a policy decision and mutating aggregate state are two related but distinct behaviors. A design may combine them, or the aggregate may invoke the policy before transitioning state. Regardless of organization, the test suite must verify both transition preconditions and post-transition state.

### 7.1. Verifying allowed and forbidden transitions

| Initial state | Action | What to assert |
| --- | --- | --- |
| `DRAFT` | Submit request | State becomes `SUBMITTED`; submitted data is preserved accurately. |
| `DRAFT` | Execute | Rejected; no execution event or new command data created. |
| `SUBMITTED` | Approve by authorized actor | Stores decision for the right revision and moves to `APPROVED`. |
| `APPROVED` | Edit field that alters value | Forbidden or invalidates approval per contract. |
| `APPROVED` | Valid execution | Moves to `EXECUTION_PENDING`, creates a processing intent with an identity. |
| `EXECUTION_PENDING` | Re-execute same command | Does not create an additional equivalent intent outside contract. |
| `SUCCEEDED` | Mark succeeded again | Does not add money or emit a completion event a second time. |
| `SUCCEEDED` | Receive stale pending status | Does not regress a terminal state. |

Not every system has all of these states. The test table must be derived from the product's state machine, including forbidden transitions. If you only test `DRAFT → SUBMITTED → APPROVED → EXECUTION_PENDING`, a direct call from `DRAFT` to execution might still slip through.

### 7.2. Rejected outcomes must preserve state

An exception assertion is not enough if the method already mutated data before throwing. For mutable aggregates, capture an immutable snapshot before the action and compare afterward, or explicitly assert meaningful fields and events.

```text
Given:
  Request in SUBMITTED, revision 3, no approval decision yet.
  Capture snapshot including state, amount, revision, approval, and pending events.

When:
  Invoke execute behavior on aggregate with an actor holding execution permission.

Then:
  Action is rejected because it is not yet approved.
  State remains SUBMITTED; amount and revision are unchanged.
  No event or command requesting money transfer is added.
```

If `before` and `after` point to the same mutable object, comparisons may fail to detect changes. The snapshot must be a value copy or an immutable structure. Furthermore, distinguish events already present from prior actions from newly created events; check the delta count or event identities rather than just inspecting the total list size.

### 7.3. Testing action sequences

Some bugs emerge through sequences of individually valid operations. For example: create request, submit, approve, edit recipient, and then execute. Unit tests can run the entire sequence on the aggregate and check at each step. This remains a unit test as long as all behavior lives in the domain unit and requires no external infrastructure.

Do not mutate private fields directly to build a sequence and then claim the domain API was tested. When the goal is the rule "editing the amount invalidates approval", invoke the actual amount-editing behavior. A dedicated factory may be used to set up the starting state when testing another rule, but the fixture must be consistent and must not hide preconditions under test.

## 8. Orchestration unit tests: rejection must prevent side effects

A service might invoke the policy correctly yet ignore its result, or dispatch an external command before checking permissions. Therefore, alongside policy tests, targeted orchestration tests are needed.

### 8.1. Keep real rules, replace infrastructure with test doubles

- Use the real policy when proving that the service honors the business decision on concrete data.
- Stub data readers, identity providers, and the clock to construct the desired scenario.
- Use fakes or mocks for ports that write commands, persist changes, or dispatch jobs, so meaningful side effects can be observed.
- Stub the policy only when specifically testing how the service handles each decision type, and separate tests already exist for the real policy.

Distinguishing test doubles prevents misinterpreting evidence:

| Type | Purpose | What not to infer |
| --- | --- | --- |
| Stub | Supplies deterministic inputs, such as balances or stored decisions. | That the data will always be fresh in production. |
| Fake | Simulates simple behavior, such as an in-memory queryable command store. | That the fake has the same transaction and concurrency semantics as a database. |
| Mock or spy | Observes interactions, such as not issuing commands on rejection. | That one call to a port means the external transaction happened exactly once. |

Example orchestration unit test plan:

```text
Name: reject_stale_approval_without_creating_refund_command

Arrange:
  Repository stub returns request revision 4 and approval for revision 3.
  Actor is valid; amount and balance are valid.
  Use real RefundPolicy.
  Command store is a test double recording writes.

Act:
  Call service.executeRefund(...).

Assert:
  Receives rejection result due to stale approval per service contract.
  No new refund command, no outbox event requesting execution.
  No call to transfer port if the service has such a port.
  No business data mutated; audit for the rejected attempt is still allowed.
```

This is pseudocode describing a test; repository and port names depend on the specific architecture. If the design allows only a worker to transfer funds, the command-intake service should be tested to ensure it creates no outbox command in the rejected branch. Checking a `paymentGateway` that the service does not even use will fail to detect bugs on the actual command write path.

### 8.2. Assert critical behavior, avoid locking down internal details

Valuable assertions typically verify: no command created when unauthorized, approved amount preserved, linked to the right payment, returning the existing command on retry, and no duplicate event created.

Brittle assertions typically check: repository read exactly twice, getters called in a specific order, or every helper method mocked. Code refactoring can break such tests even while the business contract remains intact.

Do not default to "no interactions whatsoever" across the entire service on rejection. The service may need to read permissions, read the request, and write an audit log. Focus on the absence of interactions that create value transfer or forbidden mutations. When ordering has security significance—such as checking permissions before revealing a cached result—test that ordering at that boundary with a dedicated test.

## 9. Unit tests for idempotency decisions and duplicate requests

Idempotency has two parts to distinguish: deciding what to do when encountering a known command identity, and the mechanism by which multiple processes contend for the right to execute that identity. Unit tests fit the decision logic; contention requires integration and concurrency testing.

### 9.1. Build a decision table based on stored state

| Fact | Outcome per sample contract |
| --- | --- |
| No key yet in the right scope | Propose claiming execution rights; do not assume the claim already succeeded. |
| Same key, same fingerprint, in progress | Return in-progress status or retry signal per contract. |
| Same key, same fingerprint, command accepted | Return identity and status of the existing command. |
| Same key, same fingerprint, final result exists | Return existing result after checking access permissions. |
| Same key, different fingerprint | Reject conflict; do not turn into a new command. |
| Different key, same business command identity | Link to existing command or reject per business deduplication rule. |
| Key belongs to another tenant or subject scope | Do not use that result to return unauthorized data. |
| Prior command timed out, partner outcome unknown | Query or reconcile per design; do not default to executing a new transaction. |

Tests must verify key scope and fingerprint. Vary each meaningful field—such as amount, currency, payment, recipient, or revision—while keeping the key unchanged to verify conflict detection. Conversely, changing JSON field ordering while preserving semantics must yield a stable fingerprint if the contract treats the two payloads as equivalent.

Do not simply mock `fingerprintOf(payload)` to always return the same string across the entire test suite. Doing so can hide a bug that omits the recipient field. The fingerprinting function should have dedicated tests using canonical representations and inputs that distinguish business meanings.

### 9.2. Access permissions still apply on replay

The initial execution may have been valid, while the result replay happens after the user loses permissions. Define the contract: who may view the old result, which permissions must be re-checked, and what data may be returned. Unit tests can use the same key with a new actor or permission scope to verify this policy.

Do not use a global idempotency cache keyed only by the key string and return the stored response before authenticating and authorizing the caller. Beyond duplicate-command logic bugs, that can leak another user's data. Tests should directly verify that results outside the caller's scope are not disclosed, rather than only checking that no new charge is triggered.

### 9.3. Distinguish retry keys from business identity

A client may change the `Idempotency-Key` for the same `refund_request_id`. If each new key creates a refund, the system still suffers duplicate refunds. Orchestration unit tests should verify that the service recognizes an existing business command and does not create a second one.

Conversely, a single payment may have multiple valid refund requests within its limit. Do not impose a rule that "each payment can only have one refund" unless that is the product contract. Fixtures should cover both scenarios: retrying the same request and two distinct requests on the same payment.

Sequential tests with a fake repository can verify these decisions. They do not prove that a "find-then-create" operation is atomic. Two instances may concurrently see no existing record and both insert; that requires real constraints and conflict handling.

## 10. Property-based testing and relationships across evaluations

Example-based tests are easy to read and suit known attack cases. For large input spaces, property-based or relational checks across multiple inputs can supplement them to uncover missed regions.

### 10.1. Business-meaningful properties

- Holding all else constant, increasing the reserved amount cannot turn an insufficient-funds decision into an allow decision.
- Holding all else constant, lowering the approval limit cannot grant additional execution permission.
- With an unchanged request, moving time from before to after expiration cannot make an expired decision valid again.
- With identical facts and identical time, a pure policy returns identical outcomes.
- On a rejected action, the aggregate produces no business mutation or new value-transfer intent.
- Re-processing a completion event does not increase the refunded total after the first time under the aggregate's contract.

These properties require exact preconditions. For instance, monotonicity over money must hold actor, currency, state, and approval validity constant. If each generated input mutates both permissions and limits, the result becomes uninterpretable.

### 10.2. Example of a finite-data monotonicity check

The method below can be added to the `RefundPolicyTest` class above. It uses a deterministic set of inputs without requiring a data-generation library:

```java
@Test
void increasingReservationCannotRestorePermissionAfterInsufficientFunds() {
    assertEquals(
            RefundPolicy.Decision.ALLOW,
            policy.evaluate(
                    actor(), request(10_000L, 3L), balance(), validApproval(), NOW));

    boolean alreadyInsufficient = false;
    for (long reserved = 0L; reserved <= 80_000L; reserved += 1_000L) {
        var current = new RefundPolicy.Balance(
                "payment-1", "tenant-a", "VND",
                100_000L, 20_000L, reserved);
        var decision = policy.evaluate(
                actor(), request(10_000L, 3L), current, validApproval(), NOW);

        if (alreadyInsufficient) {
            assertEquals(
                    RefundPolicy.Decision.INSUFFICIENT_REMAINING,
                    decision,
                    "reservation=" + reserved);
        }
        if (decision == RefundPolicy.Decision.INSUFFICIENT_REMAINING) {
            alreadyInsufficient = true;
        }
    }
    assertEquals(true, alreadyInsufficient);
}
```

The initial valid case and the requirement to observe an insufficient-funds state prevent a vacuously true monotonicity check. Even so, monotonicity still does not replace exact boundary cases and concrete expected amounts. A function that always allows or always rejects can pass weak properties if valid and invalid anchor cases are missing.

If random generation is used, save the seed or minimal failing input for reproduction. Use a generator that constructs valid states first and then mutates them purposefully, rather than letting most samples get blocked by the same structural input error. Shrinking failing inputs turns a hard-to-read failure into a concrete regression test.

## 11. Avoiding green test suites that fail to protect rules

### 11.1. Mocking the very thing under test

```text
Stub policy.evaluate(...) to always return ALLOW.
Call service.
Assert service returns success.
```

This test may be useful for a very narrow orchestration branch, but it does not verify permission, amount, or approval rules. Do not attach it to a claim that "refund safety has been tested". Use the real policy or maintain dedicated unit tests for the stubbed policy.

### 11.2. Only asserting no exception is thrown

A function can avoid throwing an exception while updating the wrong payment, rounding the amount incorrectly, or creating two events. Assert meaningful outcomes: object identity, amount, currency, state, revision, command, and side effects that must be absent.

Similarly, `assertThrows` must specify the expected error when the error is part of a stable contract, while also verifying that data was not illegally modified. An accidental `NullPointerException` should not be treated as verifying the behavior "missing approval is rejected".

### 11.3. Only happy paths or only rejections

Happy paths do not detect missing permission checks. Conversely, a suite consisting solely of rejection cases can pass against an implementation that rejects everything. Each rule group needs valid cases showing the system still allows legitimate behavior, alongside invalid cases isolating the conditions to protect.

### 11.4. Expected results that copy the algorithm

If tests compute expected values using the same formula and rounding logic as production code, the same bug can appear in both places. Prefer example tables with independently calculated results, properties from the specification, and a simple reference model when needed.

### 11.5. Shared data making tests order-dependent

Do not share a mutable aggregate, event list, or static fake store across tests without resetting. An earlier test may create an approval decision or consume a limit, making later tests depend on execution order. Each test should create its own data and produce the same result when run in isolation.

### 11.6. Treating coverage as a security guarantee

High line coverage shows that lines of code were executed, not that invariants were checked. A wrong boundary comparison can still execute in every test. Branch coverage helps reveal untraversed paths, but assertions must still distinguish right from wrong.

You can evaluate a test suite's discriminating power using hypothetical mutations: removing the tenant check, removing the revision check, changing `<=` to `<`, failing to subtract reserved funds, or returning `ALLOW` on an error branch. If the relevant tests do not fail, review the inputs and assertions. This is a way to reason about test quality, not a license to arbitrarily alter production code during normal runs.

## 12. Organizing test suites by risk and traceability

### 12.1. Behavior-oriented naming

Names like `testExecute1` do not tell you which rule broke when a test fails. Use names that express the behavior and condition, such as:

```text
rejectsExecutionWhenApprovalRevisionIsStale
rejectsActorFromAnotherTenant
allowsAmountExactlyEqualToRemaining
doesNotCreateNewCommandForRepeatedBusinessRequest
keepsAggregateUnchangedWhenExecutionIsRejected
```

Rule IDs can be placed in comments or test group names to trace back to the specification. Do not cram every detail into the name; the arrange and assertion sections should be clear enough for whoever fixes a failure to understand the contract.

### 12.2. Explicitly record missing evidence at other levels

| Rule | Core unit test focus | Follow-up verification at appropriate level |
| --- | --- | --- |
| No refunding beyond captured value | Amount boundaries, reserved amounts, inconsistent balances. | Two concurrent commands, conditional updates, and final sum checks. |
| No bypassing approval | State, revision, approver, and validity window. | Endpoints, batches, jobs, and operational tools going through controls. |
| No cross-object operations | Actor–action–resource–tenant matrix. | Repositories filter objects accurately; API does not trust client-sent IDs and tenants. |
| No duplicate execution | Replay decision table, fingerprint, and existing command. | Constraints, concurrent key contention, timeouts, and crash recovery. |
| No lost dispatch intent | Service creates command data per contract. | Atomic commit with outbox, worker redelivery, and receiver deduplication. |

A transaction annotation provides no evidence in a unit test executed directly via `new Service(...)`. If transactions are applied by a framework via proxies, verify them in an appropriately configured integration environment. Likewise, a fake repository does not prove that a unique constraint exists in the deployment schema.

### 12.3. Using regression tests when fixing logic bugs

When an approval-bypass bug occurs, describe the minimal scenario at the unit level: valid actor, unapproved request, call execution behavior, and observe no new command. When fixing a concurrency bug, unit tests are still needed for formulas or decisions if they change, but a concurrency reproduction test is the primary evidence for the race-prevention mechanism.

Do not duplicate the exact same assertion across every layer just to inflate test counts. Choose the lowest layer capable of reliably verifying a rule, then use an appropriate number of integration or cross-flow tests to verify how those rules are wired into the system.

## 13. Practical workflow for designing a unit test group

Suppose you need to add an approval-gated refund feature. You can proceed in this order:

1. **Lock down the contract:** how captured funds are defined, who may create and approve, which revision the decision binds to, and which limits are hard constraints.
2. **Select small behaviors:** start with the decision policy or state-transition behavior without HTTP or a database.
3. **Create a valid fixture:** actor, request, payment, approval, and time all consistent with one another.
4. **Write allowed cases:** a small valid amount and an amount equal to the exact limit.
5. **Vary one condition at a time:** permission, tenant, payment, state, approval, revision, expiration, currency, amount, and balance.
6. **Add abuse sequences:** approve then edit data; invoke execution repeatedly; re-receive completion events; retry with a different key for the same command.
7. **Test necessary orchestration:** rejected branches create no command or outbox record; replay branches return the existing command within the right permission scope.
8. **Add useful properties:** monotonicity of limits or reservations with clear preconditions.
9. **Record what requires testing outside units:** transactions, constraints, concurrency, partner integration, and crash recovery.

The goal is an explainable body of evidence where each test group answers a business question. You do not need to spin up the entire application just to check a comparison, nor should you use a passing comparison test to declare the entire money flow safe.

## 14. Checklist for completing business rule unit tests

- [ ] Rules clearly specify subject, object, state, amount, unit, and time.
- [ ] A valid fixture and at least one allowed case exist for each supported behavior.
- [ ] Rejection cases isolate each condition independently, avoiding one failure masking the branch under test.
- [ ] Boundary cases include exact limit, one unit over, zero, negative, and large numbers appropriate to the data type.
- [ ] Permissions are checked against the required object and tenant, not just role names.
- [ ] State machine tests cover forbidden transitions, post-approval edits, and repeated actions.
- [ ] Approval decisions bind to the right request, revision, approver, limit, and expiration per contract.
- [ ] Rejected branches do not mutate the aggregate or create unauthorized value-transfer intents.
- [ ] Idempotency tests distinguish same key, different payload, different scope, and same business command with a different key.
- [ ] Clocks and random data are controllable; tests do not depend on execution order.
- [ ] Real rules are tested; expected results do not simply copy the implementation's calculation.
- [ ] Aspects requiring real transactions, concurrency, or external systems are noted for testing at the appropriate level.

A good unit test makes a rule breakable in code yet hard to break without detection. Its value lies in pinpointing exactly which condition changed and which business behavior is no longer protected.
