# Policy Object Pattern: Encapsulating Decisions That Protect Business Rules

A refund API might check roles in a controller, check ownership in a service, and check the amount in another helper. When adding an admin API or an asynchronous consumer, one call path can easily miss a condition. Each `if` statement may look reasonable on its own, yet there is no single place expressing the complete conditions required to accept an action.

The **policy object pattern** places the decision for a specific action into an object with an explicit contract: it takes an actor, a business object, an intent, and the required facts; it returns an allow or deny result along with a reason. The pattern makes business protection rules easier to read, reuse, and test. An application still needs enforcement points, trustworthy data, transactions, and concurrency protection to turn a decision into a safe state change.

In the **Implementation Patterns** chapter of the **Business Logic Security** module, this lesson uses a customer refund-request flow to illustrate protection against unauthorized actions, amount tampering, approval bypass, and duplicate requests. The Java examples use Java 17 syntax and are framework-independent. Transaction orchestration is explicitly marked as pseudocode; this is not a complete persistence application.

## 1. Explicitly Naming the Decision to Protect

### 1.1. The Problem of Scattered Conditions

```text
Controller A: if caller has refund permission, call service
Controller B: if caller is ADMIN, call repository
Service:      if within allowed amount, create refund
Consumer:     if message contains approved=true, execute
```

This design fails to distinguish the authority to create a request, the authority to approve it, and the authority to transfer funds. It is unclear whether ADMIN may create a request on a customer's behalf or bypass all invariants; the message could originate from stale data or a call path missing checks.

Policies should be named after the action:

```text
RequestRefundPolicy          -> allowed to create a request pending approval?
ApproveRefundPolicy          -> allowed to approve this specific request?
ExecuteApprovedRefundPolicy  -> allowed to execute an approved request?
```

The three policies have different actors, facts, and consequences. Permission to create a request does not grant permission to approve it or transfer funds.

### 1.2. General Contract

```text
Decision = Policy.evaluate(Actor, ResourceFacts, Intent, EnvironmentFacts)
```

- **Actor:** system-verified identity, tenant, and authorities.
- **ResourceFacts:** authoritative data of the object and its relevant relationships.
- **Intent:** the action and parameters proposed by the caller.
- **EnvironmentFacts:** server timestamp, policy configuration, or required risk facts.
- **Decision:** the outcome for the exact action being evaluated.

In this lesson, a policy is a pure computation: given the same valid inputs and the same policy version, it produces the same result; it does not write to the database, call external providers, or implicitly read the current request. This is a design choice to make dependencies explicit, not a requirement that every authorization system use the same implementation.

A policy object is useful when there are multiple actor/object/state conditions, multiple entry points, or a need to test decision tables independently. If a small condition is used only inside a single aggregate, a clearly named domain method may be enough. There is no need for interfaces and registries just to replace a simple comparison.

## 2. The Policy and Surrounding Components

| Component | Responsibility | What It Does Not Guarantee on Its Own |
|---|---|---|
| Authentication adapter | Verifies the caller, builds actor context | That the caller may act on every object |
| Input validation | Checks request format and size | That a well-formed amount is permitted for refund |
| Fact loader/repository | Reads data within scope and consistency mechanism | That the loaded object is authorized |
| Policy object | Evaluates one action against input facts | That the result remains valid after concurrent changes |
| Application service/handler | Loads facts, enforces decision, orchestrates writes | That no other call path bypasses it |
| Aggregate/state machine | Protects state transitions and invariants | That every actor invoking a transition is authorized |
| Database constraint/concurrency | Protects conditions at the write boundary | That the database knows the full actor policy |

A policy can be structured in the spirit of the Strategy pattern: swapping decision logic via different implementations. A Specification typically expresses testable/composable predicates; the policy in this lesson also carries action semantics, reason codes, and versioning. Renaming a `Predicate` to `Policy` is not enough to create a complete authorization design.

A rule engine or external policy service can also evaluate decisions; they still require trustworthy facts and enforcement points where effects take place.

The [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) recommends deny by default and checking permissions on every request. In this lesson's design, the policy represents the decision; every path that produces state changes must enforce the corresponding decision.

## 3. Fixture: Customer Requesting a Refund

### 3.1. Scope of Action and Amounts

- Customer C-7 belongs to TENANT-A and holds authority `refund:request`.
- Payment PAY-42 belongs to TENANT-A, customer C-7, is currently CAPTURED, and has version 12.
- 1,000,000 VND was captured, 200,000 VND has been successfully refunded, and 100,000 VND is currently reserved for another request.
- The remaining amount available to reserve is 700,000 VND; the customer requests an additional 400,000 VND before the deadline.
- Creating a valid request leads to PENDING_APPROVAL and reserves the corresponding amount; no provider call or money transfer happens yet.

Monetary values in code use `long` in the smallest unit of the specified currency. For this VND fixture, the numbers represent VND. Do not assume every currency has two decimal places; conversion from input data must follow currency metadata and the API contract.

### 3.2. Invariants

| Code | Rule |
|---|---|
| PO-01 | Valid authority, customer, and tenant of the payment |
| PO-02 | State and time window allow creating a new request |
| PO-03 | Positive amount, not exceeding captured minus both refunded and reserved |
| PO-04 | Evaluated facts must match the data the transaction will update |
| PO-05 | A new request is always PENDING_APPROVAL, never bypassing approval |
| PO-06 | Retrying with the same intent does not create a second request or reservation |

An invariant on total amount alone does not prove the customer has grounds to refund a specific item or claim. A real product may require a return/claim ID, refundable quantity, and uniqueness per obligation. Two different keys for the same claim can still be abuse even when the total amount has not exceeded the payment.

The fixture has no ADMIN branch that bypasses invariants. Staff creating a request on a customer's behalf need a dedicated action/policy, rather than impersonating the customer as the actor.

## 4. Contract for Facts and Results

| Fact | Valid Source in the Fixture |
|---|---|
| Subject, tenant, authorities | Verified authentication/authorization context |
| Customer, state, version, captured/refunded/reserved, currency | Authoritative repository |
| Deadline | Server policy/facts |
| Proposed amount | Client command, subject to evaluation |
| Expected version | Client command, compared against server version |
| Evaluation timestamp | Server clock at the execution gate |

Do not accept `isOwner`, `remainingAmount`, or `approved` from the client and treat them as verified facts. Expected version is also only the caller's concurrency expectation; sending the correct version does not grant authorization.

The policy receives a snapshot containing the required facts rather than lazy-loading entities or repositories. An immutable snapshot keeps the data unchanged in memory, does not lock the database, and does not turn stale data into fresh data.

A Java record has `final` component fields, yet a component referencing a mutable collection still needs protection. The example uses `Set.copyOf` for authorities. See record structure in [Oracle Java 17: Record Classes](https://docs.oracle.com/en/java/javase/17/language/records.html).

The result includes a reason code to distinguish missing permissions, version conflicts, and exceeded limits. A `Decision` is not a permanent approval or capability reusable across other requests: it does not prove that current facts are still valid or that a transaction has committed.

## 5. Java Example: Pure Policy for Creating a Request

The types below can be placed in the same package and used together with Java 17. They implement the evaluation part of the fixture; there is no authentication adapter, repository, or transaction yet. Constructing an `Actor` does not verify identity: the application must build actors only from verified sources.

### 5.1. Actor, Facts, and Command

```java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

record Actor(
        String subjectId,
        String tenantId,
        Set<String> authorities) {
    Actor {
        Objects.requireNonNull(subjectId);
        Objects.requireNonNull(tenantId);
        authorities = Set.copyOf(authorities);
    }
}

enum PaymentState {
    CAPTURED,
    VOIDED
}

record PaymentSnapshot(
        String id,
        String tenantId,
        String customerId,
        PaymentState state,
        long version,
        long capturedMinor,
        long refundedMinor,
        long reservedMinor,
        String currency,
        Instant refundDeadline) {
    PaymentSnapshot {
        Objects.requireNonNull(id);
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(state);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(refundDeadline);

        if (version < 0
                || capturedMinor < 0
                || refundedMinor < 0
                || reservedMinor < 0
                || refundedMinor > capturedMinor
                || reservedMinor > capturedMinor - refundedMinor) {
            throw new IllegalArgumentException("Inconsistent payment facts");
        }
    }

    long availableMinor() {
        return capturedMinor - refundedMinor - reservedMinor;
    }
}

record RequestRefundCommand(
        long amountMinor,
        long expectedPaymentVersion) {
}

record RefundContext(
        Actor actor,
        PaymentSnapshot payment,
        RequestRefundCommand command,
        Instant evaluatedAt) {
    RefundContext {
        Objects.requireNonNull(actor);
        Objects.requireNonNull(payment);
        Objects.requireNonNull(command);
        Objects.requireNonNull(evaluatedAt);
    }
}
```

Identifiers must be format-validated at the appropriate boundary; the constructors here enforce non-null constraints and monetary consistency. Do not deserialize raw JSON into `PaymentSnapshot` and treat it as server data.

The check `reservedMinor > capturedMinor - refundedMinor` avoids adding two large numbers before checking the bound. For valid facts, the subtraction computes a non-negative remaining amount without overflowing `long`. Every flow that updates money must still preserve the same invariant; a constructor cannot fix an already corrupted database.

### 5.2. Decision and Implementation

```java
enum Reason {
    PERMITTED,
    TENANT_MISMATCH,
    NOT_OWNER,
    MISSING_PERMISSION,
    VERSION_CONFLICT,
    INVALID_STATE,
    WINDOW_CLOSED,
    INVALID_AMOUNT,
    ABOVE_AVAILABLE
}

record Decision(Reason reason, String policyVersion) {
    Decision {
        Objects.requireNonNull(reason);
        Objects.requireNonNull(policyVersion);
    }

    boolean allowed() {
        return reason == Reason.PERMITTED;
    }
}

interface Policy<C> {
    Decision evaluate(C context);
}

final class RequestRefundPolicy implements Policy<RefundContext> {
    static final String VERSION = "refund-request/v1";

    @Override
    public Decision evaluate(RefundContext context) {
        Objects.requireNonNull(context);
        var actor = context.actor();
        var payment = context.payment();
        var command = context.command();

        if (!actor.tenantId().equals(payment.tenantId())) {
            return deny(Reason.TENANT_MISMATCH);
        }
        if (!actor.subjectId().equals(payment.customerId())) {
            return deny(Reason.NOT_OWNER);
        }
        if (!actor.authorities().contains("refund:request")) {
            return deny(Reason.MISSING_PERMISSION);
        }
        if (command.expectedPaymentVersion() != payment.version()) {
            return deny(Reason.VERSION_CONFLICT);
        }
        if (payment.state() != PaymentState.CAPTURED) {
            return deny(Reason.INVALID_STATE);
        }
        if (!context.evaluatedAt().isBefore(payment.refundDeadline())) {
            return deny(Reason.WINDOW_CLOSED);
        }
        if (command.amountMinor() <= 0) {
            return deny(Reason.INVALID_AMOUNT);
        }
        if (command.amountMinor() > payment.availableMinor()) {
            return deny(Reason.ABOVE_AVAILABLE);
        }
        return new Decision(Reason.PERMITTED, VERSION);
    }

    private Decision deny(Reason reason) {
        return new Decision(reason, VERSION);
    }
}
```

`PERMITTED` only means “eligible to create a new request”; it does not mean “approved”. The policy does not change state, increase reservations, create a refund, or call a provider.

Tenant and owner are checked before state, version, and amount details. The API should not use internal reason codes to leak payment details to an out-of-scope actor. Only expose `VERSION_CONFLICT` or `ABOVE_AVAILABLE` at a level consistent with the caller's read permissions.

If a valid context/facts cannot be constructed, this example throws an exception. The orchestration layer must halt effects and map technical errors according to its contract; never catch all errors and default to allow. Larger systems may define an INDETERMINATE outcome, but that outcome must never be enforced as PERMIT.

### 5.3. A Concrete Evaluation

```java
class RefundPolicyDemo {
    public static void main(String[] args) {
        var actor = new Actor(
            "C-7", "TENANT-A", Set.of("refund:request")
        );
        var payment = new PaymentSnapshot(
            "PAY-42", "TENANT-A", "C-7",
            PaymentState.CAPTURED, 12L,
            1_000_000L, 200_000L, 100_000L,
            "VND", Instant.parse("2026-12-01T00:00:00Z")
        );
        var command = new RequestRefundCommand(400_000L, 12L);
        var context = new RefundContext(
            actor, payment, command,
            Instant.parse("2026-11-23T03:00:00Z")
        );

        var decision = new RequestRefundPolicy().evaluate(context);
        System.out.println(decision.allowed());
        System.out.println(decision.reason());
        System.out.println(payment.availableMinor());
    }
}
```

The output derived from the fixture is `true`, `PERMITTED`, and `700000`. The remaining amount is still 700,000 because the policy has not reserved the 400,000. Only after the service enforces the decision and the write transaction commits does the authoritative remaining amount drop to 300,000.

The timestamp in the example is a fixed fixture. In production, `evaluatedAt` comes from the server clock at the execution gate, not from a client-chosen field. The Java snippets illustrate evaluation logic; they do not describe how to authenticate or persist a real refund.

## 6. Integrating into an Application Service Without Losing Invariants

### 6.1. Evaluation and Enforcement Are Two Separate Steps

```text
decision = policy.evaluate(context)
log(decision)
repository.createRefund(command)  // bug: proceeds even when denied
```

A correct policy is still useless if the caller ignores its result. The service must turn a non-permitted decision into a hard stop before any mutation. Do not expose an effect-producing repository to multiple callers with an optional check step.

```text
HTTP / job / consumer
         |
         v
Application service
    resolve trustworthy actor
    read consistent facts within proper scope
    check access and replay
    evaluate policy for new intent
    enforce decision
    write local changes that must commit together
         |
         v
Transaction commit
```

The UI may run checks to enable or disable buttons, but the service must still re-evaluate before accepting a change. A decision displayed on screen is not a license for later execution.

### 6.2. Pseudocode for Request Creation and Retry

```text
requestRefund(paymentId, command, idempotencyKey):
    actor = trustedIdentity.currentActor()

    in database transaction:
        payment = loadAndLockPayment(actor.tenantId, paymentId)
        accessPolicy.requireMayAccessRefunds(actor, payment)

        scope = (actor.tenantId, actor.subjectId, "REFUND_REQUEST", idempotencyKey)
        intent = normalize(paymentId, command.amountMinor,
                           command.expectedPaymentVersion)
        previous = idempotency.find(scope)

        if previous exists:
            require previous.intent == intent
            return authorizedResult(previous.refundRequestId)

        facts = snapshotFromAuthoritativePayment(payment)
        context = (actor, facts, command, serverClock.now())
        decision = requestRefundPolicy.evaluate(context)
        require decision.allowed

        request = createRefundRequest(
            paymentId = payment.id,
            amount = command.amountMinor,
            currency = payment.currency,
            status = PENDING_APPROVAL,
            requestedBy = actor.subjectId
        )
        reserveRefundAmount(payment, request)
        idempotency.bindUnique(scope, intent, request.id)
        outbox.appendRefundReviewRequested(request)
        audit.appendAccepted(actor, request, decision.policyVersion)

    return committed request result
```

This is pseudocode; the helpers are not library APIs. `require decision.allowed` must cause the write path to fail and roll back properly. The request, reservation, binding, outbox, and acceptance audit must all participate in the same transaction boundary to achieve the designed atomicity guarantee.

`accessPolicy` before replay verifies current access permissions, including the appropriate functional permission, without requiring state/version/capacity to satisfy new-request creation conditions. After the first request, the version and available amount may change. Replaying with the matching key/intent must return the prior request instead of reserving funds again; reading out-of-scope results must still be disallowed.

The scope/key must have database-level uniqueness. The same key with a different payment or amount must result in a conflict, never overwriting an already accepted intent with new data. During implementation, bound key length, normalize intent data, and verify fingerprints under a stable contract.

### 6.3. A Pure Policy Does Not Solve TOCTOU on Its Own

Suppose the remaining amount is 700,000; two requests read that same snapshot and both propose 500,000. The policy returns PERMITTED for both based on the inputs provided to it. If each request reserves independently without concurrency control, total reservations can exceed the refundable limit.

You can use a payment row lock held until commit, optimistic versioning, or a conditional update checking sufficient balance at write time. With versioning or conditional updates, you must verify the update result and roll back the entire transaction on conflict. Merely comparing expected version against a snapshot in Java provides no database concurrency protection.

If the monetary total is aggregated across multiple rows, locking or versioning a single row only works when every path changing that total coordinates through that row or protocol. A non-compliant bulk update or callback can break the policy's assumptions.

After a conflict, re-read facts and re-evaluate the new intent. Do not reuse an old PERMITTED result when retrying a transaction. When it is unclear whether a commit succeeded, query the operation/request via idempotency; do not generate a new intent with a different key.

### 6.4. Do Not Use Request-Creation Permission to Bypass Approval

A new request is always PENDING_APPROVAL, even if the client sends extra fields like `approved=true` or `status=APPROVED`. The API maps only allowed fields into the command; the server determines the state.

The approval flow has its own policy covering actor, tenant/object scope, state, limits, and separation of duties. The execution flow verifies a valid approval for the exact request/revision, amount, currency, and refund destination, while also preventing duplicate execution. Modifying sensitive fields after approval must invalidate the prior approval or open a new approval cycle according to policy.

The [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) emphasizes step-order control, transaction data integrity, and pre-execution gates. In the fixture, `RequestRefundPolicy` is solely the gate for the request-creation step, not a replacement for the approval or payout gates.

A database transaction cannot roll back funds already transferred at an external provider. At the execution step, you need a stable operation ID, an idempotency/reconciliation protocol, and a state machine for uncertain outcomes. Never embed provider calls inside `evaluate`.

## 7. Composing Sub-Policies Without Creating Bypass Paths

### 7.1. Operators and Condition Scopes Must Be Explicit

If every condition is mandatory, the combinator is ALL:

```text
sameTenant
AND ownsPayment
AND hasRequestPermission
AND paymentAllowsNewRequest
AND amountWithinAvailable
```

A dangerous mistake is switching to ANY in pursuit of “flexibility”:

```text
ownsPayment OR hasRequestPermission OR amountWithinAvailable
```

A valid small amount can make the expression evaluate to allow even when the payment belongs to someone else.

When expanding object-level authorization grounds, an OR may appear inside part of the formula while preserving all other invariants:

```text
sameTenant
AND (ownsPayment OR hasExplicitDelegationForThisPayment)
AND hasRequestPermission
AND paymentAllowsNewRequest
AND amountWithinAvailable
```

This is an extension example, not the fixture's implementation. Delegation must be verified server-side by resource, action, and expiration; never from a client-supplied flag. A broad STAFF role does not automatically equate to delegation over every payment.

### 7.2. Empty Rule Sets and Non-Applicable Policies

A general-purpose composer must define outcomes when there are no rules, no matching policy, or insufficient facts. For protected actions, the absence of grounds to permit must produce no effect.

Do not let `allMatch` on an empty list accidentally default to permit, or treat NOT_APPLICABLE as PERMIT. A new action without a registered policy must be denied or halted in a controlled manner rather than falling into a permissive default policy.

If an engine uses PERMIT, DENY, NOT_APPLICABLE, and INDETERMINATE, you must specify the engine's exact combining algorithm; never assume it behaves like boolean `&&`.

### 7.3. Fail-Fast and Protecting Reason Information

The Java example stops at the first failing reason. Rule order is part of the behavior under test; denying at tenant/owner must not leak object limits or state.

Internal screens may need multiple reasons for troubleshooting, yet read permissions must still be checked first. Never return a list such as “different tenant, owner C-7, 700,000 remaining” to someone unauthorized to view the payment. Separate internal audit codes from information safe to expose via API.

## 8. Lifecycle, Caching, and Policy Versioning

### 8.1. Keep Policies Stateless

The example policy does not store `currentActor`, payment, or the latest outcome in fields. An instance can be reused without carrying data from one request to the next. Context belongs to each evaluation; any configuration dependencies must be immutable or use an explicit consistency mechanism.

A singleton policy with an `actor` field assigned before each call is a dangerous design: two threads can mix up actors or facts. Passing context as a parameter makes data ownership clear.

Time should be a fact or supplied via a controllable `Clock`. Avoid scattering system-clock calls inside individual rules, which causes a single evaluation to use multiple timestamps. In the fixture, the server captures the timestamp after reading/locking the required facts; entering a queue before the deadline does not prove execution is still within the window.

### 8.2. Caching Can Retain Expired Permissions

Caching decisions by `(actorId, paymentId)` omits tenant, action, amount, resource version, revoked permissions, and deadlines. Even a short TTL can allow stale outcomes to be used within that TTL window.

For sensitive write operations, the easiest approach to prove sound is re-evaluating against valid facts at the execution gate. If caching is required for cost reasons, you must define dependencies, versions, invalidation, and acceptable staleness as a business decision rather than treating it purely as a technical optimization.

Caching immutable policy configuration differs from caching PERMITTED for an actor/object. Even when the policy version does not change, the owner, authorities, and remaining balance can still change. Authorities embedded in a token/session can also be snapshots; requiring immediate revocation demands an appropriate authority source or protocol rather than merely checking token expiration.

### 8.3. Versioning for Traceability

`refund-request/v1` helps audits and tests identify which logic ran. It does not prove a decision committed and does not keep stale facts valid.

With dynamic configuration, a single evaluation should use a consistent configuration/version snapshot. Avoid reading limits from a new version while logging the old version in the audit. When rolling out a new policy, define how it applies to new intents, pending requests, and already-accepted operations.

If a request requires multiple sub-policies, the audit must sufficiently identify the actual combination of logic applied rather than recording a label unrelated to the evaluated configuration.

## 9. Anti-Patterns to Spot During Review

| Anti-Pattern | Why It Is Vulnerable to Abuse | Better Organization |
|---|---|---|
| `canDoAnything(user, object)` | Permission for one step gets reused for another | Name policies after specific actions |
| Facts like `isOwner`, `approved`, `remainingAmount` from JSON | Caller chooses inputs to pass checks | Load authoritative facts; commands hold only permitted intent |
| `if (ADMIN) return permit` | Bypasses tenant, state, amounts, and approval | Dedicated administrative action with its own authorization basis |
| Policy runs multiple ad-hoc queries without clear transaction | Fact timestamps are hard to control | Fact loader/context with an explicit consistency contract |
| `evaluate` reserves balance or calls provider | Checking permissions or retrying causes repeated effects | Pure policy; handler writes after the enforcement point |
| Catching all exceptions and returning PERMIT | Errors or missing facts become permission bypasses | Halt effects and report controlled errors |
| Only hiding UI buttons | Callers invoking endpoints directly still trigger effects | Enforce at the executing service |
| Storing decisions in a session for reuse | Permissions or state may have changed | Re-evaluate at the appropriate gate |
| Copying rules to admin APIs and consumers | Copies easily drift out of sync | Shared contract or clearly separated action policies |
| Logging the decision then ignoring `allowed()` | No actual enforcement | Deny path halts before mutation and is tested |

Not all I/O in authorization is wrong; an external service may be the authoritative source of permissions. What must be avoided in this lesson's pure design is hiding I/O and side effects inside `evaluate` when callers assume it is merely computing a local result.

Likewise, an aggregate should still protect its own invariants. Do not delete domain guards after introducing a policy and let arbitrary callers invoke invalid state transitions.

## 10. Testing Decisions and Business Effects

### 10.1. Unit Test Matrix

Use the fixture in Section 5.3 as the baseline. Each row alters only the stated fact, except where intentionally combining multiple errors:

| Change | Expected Outcome |
|---|---|
| Unchanged, amount 400,000 | PERMITTED |
| Actor belongs to a different tenant | TENANT_MISMATCH |
| Actor is a different customer with sufficient authority | NOT_OWNER |
| Actor is the right customer but lacks authority | MISSING_PERMISSION |
| Command version 11, payment version 12 | VERSION_CONFLICT |
| Payment VOIDED | INVALID_STATE |
| Timestamp equal to deadline | WINDOW_CLOSED |
| Timestamp after deadline | WINDOW_CLOSED |
| Amount 0 or negative | INVALID_AMOUNT |
| Amount equal to 700,000 | PERMITTED |
| Amount 700,001 | ABOVE_AVAILABLE |
| Reserved increased to 400,000, amount still 400,000 | PERMITTED because exactly 400,000 remains |
| Reserved increased to 500,000, amount still 400,000 | ABOVE_AVAILABLE because only 300,000 remains |
| Contradictory captured/refunded/reserved | Fails to construct valid snapshot; no effect |
| Missing required context | Technical error; never defaults to PERMITTED |

Also test the combined case of wrong tenant and excessive amount. With the current rule order, the result is TENANT_MISMATCH; the API must not leak limits of an out-of-scope payment.

Unit tests should supply fixed timestamps. Never use the current wall-clock date, which causes deadline tests to flip results over time.

### 10.2. Useful Properties Beyond Example-Based Tests

- The same context and policy version yield the same result without mutating facts.
- Under the fixture allowing only the owner to create requests, a different tenant or customer is always denied regardless of amount.
- Keeping other valid facts unchanged, reducing available funds cannot make an already-excessive amount valid.
- Keeping other facts unchanged, removing a required authority cannot turn a denial into an allowance.
- Under the current deadline policy, requests at or after the deadline are denied; test boundaries at the time precision used by the system.

Properties must match the specific policy. A system supporting delegation needs corresponding properties; do not mechanically copy this fixture's “non-owner always denied” rule to an authorized staff flow.

### 10.3. Integration Tests for Guarantees a Policy Cannot Provide Alone

Unit tests do not prove that a handler invokes the policy, transactions roll back properly, or real constraints hold. Integration tests must inspect persisted state after commit/rollback:

1. Unauthorized calls create no request, add no reservation, and emit no acceptance outbox event.
2. Happy path creates exactly one PENDING_APPROVAL request, currency from the server payment, and a reservation matching the amount.
3. A failure after reserving but before binding rolls back all related local changes.
4. Retrying with the same scope/key/intent returns the prior request without adding reservations or domain events.
5. The same key with a different amount/payment triggers a conflict; replay cannot be used to access another object.
6. Two independent transactions competing for remaining funds never allow refunded plus reserved to exceed captured.
7. Admin APIs, jobs, and consumers cannot bypass the appropriate gates.
8. Client-sent extra fields such as `approved=true`, a different currency, or a new refund destination cannot modify disallowed server data.

Locking per payment does not prevent races using the same scope/key across two different payments. You need binding uniqueness and rollback of the losing transaction. Preventing two different keys from targeting the same refund obligation requires a claim/return ID and dedicated business constraints.

Concurrency tests require two independent connections/transactions with controllable execution schedules using latches/barriers at appropriate points. Mock snapshots only test policy computation; they do not prove the database preserves invariants.

Do not treat a 403 response as sufficient proof. If a reservation still commits or an acceptance outbox event is still relayed, the flow violated the invariant. Read persisted state from an independent boundary after the execution transaction completes to avoid mistaking in-memory state for committed data.

## 11. Introducing the Pattern Into an Existing Codebase

### 11.1. Migrating One Concrete Action at a Time

List every path producing the same effect: customer APIs, support APIs, jobs, and consumers. Document the actor and fact sources for each path. Then pick a single named action instead of cramming the entire refund lifecycle into one class.

Write down the current decision table and known abuse scenarios. Separate fact loading from decision logic; move conditions into a policy with explicit inputs. The handler continues to own the transaction and the enforcement point before mutation.

Route relevant entry points through the controlled execution path. Only remove legacy guards after the replacement behavior is verified; locate any callers still writing equivalent effects without the proper policy or invariants. The goal is unifying rules, not merely moving `if` statements into a different file.

### 11.2. Tracking Discrepancies and Auditing

You can evaluate a new policy in observation mode alongside the currently enforced decision, provided the observed policy has no side effects. When discrepancies arise, investigate actor, action, facts/version, and reason; never automatically pick the more permissive outcome.

Audits should link actor, tenant, resource, action, intent/request ID, resource version, policy version, and outcome. Internal codes aid diagnostics; client responses still follow data-disclosure rules. Never log credentials, tokens, or full payment details for debugging convenience.

A PERMITTED decision computed before commit differs from a committed request. An acceptance audit stored in the same transaction does not exist if the transaction rolls back; pre-commit logs must clearly indicate the phase. If denial audits must survive rollback, use a dedicated mechanism designed for that purpose that creates no business side effects.

### 11.3. Avoiding Policies That Know Too Much

If `BusinessPolicy` knows every entity, repository, transaction manager, and provider, centralization has turned into tight coupling. Split by action/domain, share only genuinely meaningful rules, and keep contexts small enough that dependencies stay visible.

There is no need for a separate class per one-line expression when they have no independent lifecycle. A policy with a few clear guards is often easier to verify than a combinator chain that obscures operators, ordering, and missing-fact semantics.

## 12. Applied Exercises and Self-Check Criteria

### 12.1. Adding Authorized Staff Without Opening the Entire Tenant

Design a policy for staff creating a request on a customer's behalf. Facts include server-verified assignment/delegation scoped by payment/case, action, and expiration.

The goal is allowing only the authorized delegation relationship while still enforcing tenant, authority, state, deadline, and remaining balance. Add tests for staff with the same role not assigned to the case, expired delegation, and amounts exceeding available funds. Do not replace the customer policy with `owner OR staff` if STAFF is just a broad role.

### 12.2. Finding Bugs in a Policy With Side Effects

```text
canRequestRefund(context):
    if amount <= payment.available:
        payment.reserve(amount)
        return true
    return false
```

Analyze the consequences when the UI calls this to render buttons, the service calls it again to execute, or a request is retried. Separate the decision from reserving; place reservation after the enforcement point inside a transaction, accompanied by concurrency control and idempotency.

Then add a reservation lifecycle policy: rejected or cancelled requests must release reservations exactly once. For external payouts with uncertain outcomes, do not release solely due to timeout without reconciliation. These are rules belonging to post-decision processing steps, not side effects hidden inside a permission-checking policy.

### 12.3. Defining the Boundaries of PERMITTED

For every new policy, answer explicitly:

- Which action does it permit, and which actions still require separate gates?
- Where do actor, object relationships, amounts, state, and time come from?
- Which snapshot is the result valid for; where are races handled?
- Which caller enforces it, and do any write paths bypass that caller?
- What behavior results from missing facts or no matching policy?
- At which step does a replay differ from creating a new intent?
- Which reasons are disclosed to clients, and which facts stay internal-only?
- Which tests prove a denial leaves no committed business state changes?

A good policy object makes the decision for an action readable, explainable, and independently testable. Safety across the entire flow comes from trustworthy facts, enforcement points at execution, state machines, transactions, concurrency control, and obligation identifiers that prevent duplicates.
