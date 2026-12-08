# Reviewing a Change Using Contracts, Risks, and Tests

## Practice Objectives

After completing this lesson, you can:

1. Review a pull request around its **behavioral contract**, rather than merely reading line by line or checking style.
2. Identify **change scope**, callers, data, APIs, side effects, and affected teams.
3. Explicitly specify **preconditions, postconditions, invariants, error behavior, and side effects** for a change.
4. Assess risks by **impact, likelihood, detectability, blast radius, and recoverability**.
5. Select appropriate test evidence: unit, integration, contract, security, concurrency, migration, end-to-end, and operational checks.
6. Write actionable review comments, distinguish blockers from suggestions, and base conclusions on evidence.
7. Recognize when to request fixes, add tests, consult owners, narrow scope, or block merging to clarify risks.

In the **CODE_QUALITY_FUNDAMENTALS** module, we study the attributes that determine whether source code is **reliable, understandable, and changeable**. This practice lesson ties together contracts, structure, data, testing, security, performance, quality gates, and collaboration into a review workflow applicable to real changes.

**A good review answers three questions:** which behavior the change must guarantee, what could go wrong, and what evidence shows risks are controlled. Reviewers do not need to prove they can scan lines faster than the author; reviewers help the team catch assumptions, contracts, or error paths the change might break.

## 1. Running Scenario: Changing Order Cancellation Rules

Suppose a product currently lets customers cancel orders in `PENDING` status. A new requirement allows cancelling `CONFIRMED` orders as well, provided the warehouse has not started packing yet. Upon successful cancellation, the system must release inventory reservations and emit an event so downstream systems update.

A pull request opens with a brief description:

> "Allow cancellation for confirmed orders. Add status check and update tests."

Looking only at the title, the change appears simple. Yet review must clarify:
- How do we know the warehouse has not started packing?
- Who is authorized to cancel an order?
- If the warehouse starts packing concurrently with a cancel request, what happens?
- Does cancellation release inventory immediately or via event?
- If emitting the event fails after updating the order, how does the system recover?
- Does a retried cancel request trigger side effects twice?
- How do legacy mobile clients interpret any new status?
- Which tests prove the new contract?

That is why review must start from **behavior and risk** before diving into implementation details.

### Illustrative Business Context

For this exercise, temporarily assume these rules:

- Customers may only request cancellation for their own orders or orders they are authorized to manage.
- `PENDING` can be cancelled.
- `CONFIRMED` can be cancelled if the warehouse has not started packing.
- `PACKING` and `SHIPPED` cannot be cancelled via the standard flow.
- A successful cancellation produces exactly one state transition and one reservation-release request.
- Repeated requests after already cancelling must have a deterministic result without releasing inventory multiple times.
- If state changes concurrently during processing, only one valid transition wins.
- The API must return explicit errors when an order cannot be cancelled or the caller lacks authorization.

This is a **hypothetical contract for the lesson**, not a universal policy for every system. In a real project, product/domain owners must confirm rules and exceptions before reviewers treat them as standard.

## 2. First Step: Understand the Change Before Reading Code Deeply

Before inspecting the diff, read the PR description, ticket, acceptance criteria, and linked decisions supplied by the author. The goal is understanding **what problem is being solved** and **which boundaries may change**.

### 2.1. Restate the Goal in One Sentence

Example:

> "Allow order owners to cancel confirmed orders before warehouse packing begins, while keeping order state, inventory reservations, and consumer notifications consistent under concurrent or retried requests."

This sentence is far clearer than "add cancel status" because it states:
- Actor: order owner.
- Condition: warehouse not yet packing.
- Action: cancel.
- Invariants to protect: state, inventory, events.
- Risks: concurrency and idempotency.

### 2.2. Ask the Missing Questions

| Question Category | What Must Be Confirmed |
| --- | --- |
| **Actor and permissions** | Who can cancel? Order owner, support agent, or administrator? |
| **States** | Which statuses permit transitioning to `CANCELLED`? |
| **Warehouse condition** | Which service owns `PACKING`? Can it change concurrently? |
| **Inventory** | Are reservations released synchronously or via event? Can release run twice? |
| **Payment** | Do paid orders require a refund or only releasing an authorization? |
| **API** | Which HTTP status codes, error codes, and responses remain backward compatible? |
| **Retried requests** | Does retrying the same request return the prior result or conflict? |
| **Historical data** | Do legacy orders have statuses or missing fields requiring migration? |
| **Observability** | Are there metrics tracking successful cancellations, rejections, and consumer errors? |
| **Rollout** | Is tenant rollout, feature flagging, or consumer coordination needed? |

Whenever an answer affects correctness or safety, reviewers should request clarification before approving. Never silently inject business assumptions during code review just to keep a PR moving.

### 2.3. Define Scope and Out-of-Scope Boundaries

**In Scope**
- Rules allowing cancellation.
- Authorization checks.
- Concurrency-safe state transition.
- Reservation-release request.
- API responses and related tests.

**Out of Scope Unless Requested**
- Redesigning the entire payment service.
- Swapping the event broker.
- Rewriting all order statuses.
- Changing unrelated public APIs.

Clear scope helps reviewers spot scope creep and helps authors justify expansions that are genuinely required.

## 3. Reading the Contract: Preconditions, Postconditions, and Invariants

An effective review practice is writing down the contract before reading the implementation. The contract states what callers may expect and what the system must uphold.

### 3.1. Preconditions — Conditions Before the Operation

For order cancellation:
- Request has a valid order ID.
- Actor is authenticated.
- Actor is authorized to perform this action on the order.
- Order exists and is in an eligible status.
- Warehouse business conditions permit cancellation.
- Request includes required identifiers if the API uses idempotency keys.

Not every precondition must be checked in the same layer. Middleware may handle authentication; service/domain boundaries must enforce authorization and order state.

### 3.2. Postconditions — Conditions After the Operation

If cancellation succeeds:
- Order status is `CANCELLED`.
- Order version or revision is incremented.
- Reservation-release request is recorded exactly once per contract.
- Event or outbox record is created under the chosen mechanism.
- Response reflects the committed outcome.

If the operation is rejected:
- Order status remains unchanged.
- No inventory-release side effects occur.
- Caller receives an appropriate error.
- The system records enough trace data to explain rejection without leaking sensitive data.

### 3.3. Invariants — What Must Always Hold

Key invariants:
- A `SHIPPED` order must never transition backward to `CANCELLED` through this flow.
- Never release the same reservation more than once.
- Actors must never access orders outside their authorization scope.
- A transition succeeds only if current state still qualifies at write time.
- Events reflect committed transitions, never uncommitted intent.

Invariants usually matter more than implementation details. Reviewers should ask whether code protects invariants under concurrency, dependency failures, and retries.

### 3.4. Error Behavior — Behavior on Failure

| Scenario | Behavior to Specify |
| --- | --- |
| Invalid order ID | Validation error |
| Order not found | Not found or policy-compliant non-disclosing response |
| Unauthorized actor | Forbidden or resource-protecting error response |
| Status disallows cancellation | Conflict / business error |
| Concurrent state change | Conflict / retryable result per contract |
| Repository / database error | Never report success; transaction rolls back or handles per design |
| Event broker temporarily down | Outbox/retry or explicit pending state |
| Retried request | Idempotent result or explicit conflict |

Never let every error collapse into HTTP 500 or return success when an essential side effect was not durably recorded.

## 4. Mapping the Change: Who Calls It, Who Is Affected?

Once the contract is clear, trace the change across boundaries.

### 4.1. Find Callers and Consumers

A cancellation operation may be invoked from:
- Mobile/web REST APIs.
- Customer support portal.
- Scheduled job auto-cancelling expired orders.
- Partner integration consumers.
- Admin tools.

Changing a service method can impact every caller. Review must check:
- Which callers should inherit the new rule?
- Which callers need distinct permissions?
- Should any flow be forbidden from cancelling `CONFIRMED` orders?
- Do consumers understand new statuses?
- Did any API or event contract change?

### 4.2. Trace Data and Side Effects

~~~mermaid
flowchart TD
    A[Client / Job] --> B[API validation]
    B --> C[Authentication and authorization]
    C --> D[Order domain policy]
    D --> E[Atomic state transition]
    E --> F[Persist cancellation intent]
    F --> G[Outbox / event publisher]
    G --> H[Inventory consumer]
    G --> I[Other consumers]
    H --> J[Release reservation]
~~~

This diagram shows a reference flow. Real systems may use synchronous transactions or other mechanisms. The review point is knowing **where the commit point sits**, **which side effects can repeat**, and **how recovery works if any step fails**.

### 4.3. Identify Ownership Boundaries

| Component | Ownership Question |
| --- | --- |
| Order domain | Who owns the state machine and cancellation rules? |
| Authorization | Who maintains actor permissions on orders? |
| Order persistence | Who guarantees atomic transitions? |
| Inventory | Who owns reservations and release idempotency? |
| Event contract | Who decides schema and consumer compatibility? |
| API | Who owns response/error codes? |
| Operations | Who monitors errors, event lag, and rollbacks? |

If a PR touches another team's contract, require evidence of consultation or matching coordination.

## 5. Assessing Risk Before Deciding Review Depth

Not all changes require the same scrutiny. Assess risk across these dimensions:

- **Impact:** if wrong, what is the consequence?
- **Likelihood:** how frequently could the failure condition happen?
- **Detectability:** do tests, alerts, or reconciliations catch it before impact spreads?
- **Blast radius:** how many users, tenants, services, or records are affected?
- **Recoverability:** can we roll back, replay, compensate, or restore?
- **Change frequency:** does this module change often or rarely get touched?

### Qualitative Risk Matrix

| Impact | Low Likelihood | High Likelihood |
| --- | --- | --- |
| **Low** | Routine review, standard tests | Add checks if defects repeat easily |
| **High** | Needs guardrails, clear owner, and recovery plan | Prioritize deep review, multi-layer tests, and controlled rollout |

This is a triage aid, not a precise risk calculation. A security flaw with hard-to-estimate probability yet severe consequences still warrants top priority.

### Example Risk Assessment for Cancellation

| Risk | Impact | What to Look For |
| --- | --- | --- |
| Unauthorized user cancels another's order | High | Authorization check, tests with non-owner actor |
| Cancelling after warehouse started packing | High | State transition and warehouse data freshness |
| Two concurrent cancel requests | Medium/High | Atomic update, version check, concurrency test |
| Releasing inventory twice | High | Idempotency key, unique constraint, event deduplication |
| Event lost after updating order | High | Transactional outbox or recovery mechanism |
| Old API client fails on unknown status | Medium/High | Contract compatibility, consumer tests |
| Logs leak personal data | High | Logging review, data minimization |

A small risk register focuses reviewers on high-consequence paths rather than demanding equal explanation for every line.

## 6. Reading the Diff by Questions, Not Strictly Top to Bottom

When opening a diff, inspect it by question group:

1. **Entry point:** where does the operation start? Are there alternate paths?
2. **Decision logic:** where do business rules live? Are they duplicated?
3. **Data access:** did queries, transactions, locks, versioning, or constraints change?
4. **Side effects:** when do emails, events, payments, inventory updates, and audits execute?
5. **Error handling:** where are errors propagated, translated, or swallowed?
6. **Security:** at which boundary are actors and resources authorized?
7. **Compatibility:** did responses, schemas, events, or legacy data handling change?
8. **Observability:** can operators tell what happened post-deploy?
9. **Tests:** which test protects each contract and risk?
10. **Scope:** did the change touch unrelated areas?

### Red Flags Requiring Investigation

- Adding an enum status without updating every consumer.
- Pushing business conditions into controllers or repositories without justification.
- Falling back to default values when mandatory fields are missing.
- Catching exceptions and returning success.
- Emitting events before the transaction commits.
- Replacing a conditional query with a non-atomic read-then-write.
- Adding retries without verifying idempotency.
- Skipping authorization checks because "the API already checks authentication."
- Tests asserting only HTTP status codes without checking state or side effects.
- Mass-reformatting unrelated files, obscuring the real diff.

A red flag does not prove a bug by itself. It signals a point to question, verify, or request evidence.

## 7. Selecting Tests by Contract and Risk

Tests should be chosen to answer specific questions. Never ask simply "add tests" without stating what behavior needs protection.

| Test Type | Question Answered | Cancellation Example |
| --- | --- | --- |
| **Unit** | Is pure business rule logic right? | `PENDING`/`CONFIRMED` allowed, `SHIPPED` rejected |
| **Service test** | Are orchestration and side effects right? | Repository update not invoked when unauthorized |
| **Integration** | Do DB/transactions/constraints behave right? | Only one transition wins under concurrent updates |
| **Contract** | Do producer and consumer agree on the schema? | Consumer parses `OrderCancelled` event |
| **Security** | Can an actor act outside permissions? | User A cannot cancel User B's order |
| **Concurrency** | Does contention break invariants? | Cancel racing against start-packing |
| **End-to-end** | Does the user flow work end-to-end? | Mobile submits cancel and sees updated state |
| **Resilience** | How does the system react to dependency failures? | Broker down; outbox still persists intent |
| **Migration** | Does legacy data remain compatible? | Historical orders load cleanly after schema change |

Not every PR needs every layer. Yet whenever a change touches transactions, permissions, events, or critical data, unit tests alone are rarely enough.

### 7.1. Happy-Path Tests Are Not Enough

Testing successful cancellation of a `PENDING` order proves just one case. Also check:
- `CONFIRMED` order not yet packing.
- `CONFIRMED` order already packing.
- `SHIPPED` order.
- Actor is not the order owner.
- Non-existent order.
- Duplicate request.
- Two concurrent requests.
- Repository failure.
- Event publisher failure.
- Consumer receiving duplicate events.

### 7.2. Tests Must Have Meaningful Assertions

A test that merely invokes the service without checking results boosts coverage without protecting the contract.

Useful assertions:
- Post-operation state equals `CANCELLED`.
- Store executes at most one transition.
- Release is not invoked when rejected.
- Event/outbox record contains the right order ID and correlation ID.
- Error code matches conflict state.
- Retrying with the same idempotency key emits no extra side effects.

### 7.3. Test at the Right Boundary

Policy unit tests do not prove conditional SQL statements. Repository DB tests do not replace API authorization tests. Contract tests do not prove consumers process events idempotently. Reviewers must know **what each test proves and what it leaves unproven**.

## 8. Java 17 Example: Policy and Service With Clear Boundaries

The code below illustrates separating cancellation rules from storage details. It supports learning contract review rather than representing a complete production implementation.

### 8.1. Model and Policy

~~~java
import java.util.Objects;

enum OrderStatus {
    PENDING,
    CONFIRMED,
    PACKING,
    SHIPPED,
    CANCELLED
}

record Order(
        String id,
        String ownerId,
        OrderStatus status,
        long version,
        boolean warehouseStartedPacking) {
    Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(ownerId, "ownerId");
        Objects.requireNonNull(status, "status");
        if (id.isBlank() || ownerId.isBlank() || version < 0) {
            throw new IllegalArgumentException("invalid order");
        }
    }
}

@FunctionalInterface
interface CancellationPolicy {
    boolean canCancel(Order order);
}

final class DefaultCancellationPolicy
        implements CancellationPolicy {

    @Override
    public boolean canCancel(Order order) {
        Objects.requireNonNull(order, "order");

        if (order.status() == OrderStatus.PENDING) {
            return true;
        }

        return order.status() == OrderStatus.CONFIRMED
                && !order.warehouseStartedPacking();
    }
}
~~~

The policy answers only the business question based on the supplied snapshot. It reads no database, performs no actor authorization, and triggers no side effects.

Reviewers must ask: is `warehouseStartedPacking` fresh enough? If it can flip concurrently, a snapshot-based policy check can be stale. Thus the service/repository must enforce the transition condition at write time.

### 8.2. Repository and Service Contracts

~~~java
enum CancellationResult {
    CANCELLED,
    ALREADY_CANCELLED,
    STATE_CHANGED
}

interface OrderRepository {
    Order findRequired(String orderId);

    /**
     * Atomic transition contract:
     * - Actor must be authorized for this order.
     * - Current version must equal expectedVersion.
     * - Current status and warehouse condition must still allow cancellation.
     * - State transition and durable cancellation intent are committed together.
     * - Repeating the same logical request must not duplicate the intent.
     */
    CancellationResult cancelIfStillEligible(
            String orderId,
            String actorId,
            long expectedVersion);
}

@FunctionalInterface
interface CancellationAuthorization {
    boolean canCancel(String actorId, Order order);
}

final class OrderCancellationService {
    private final OrderRepository repository;
    private final CancellationPolicy policy;
    private final CancellationAuthorization authorization;

    OrderCancellationService(
            OrderRepository repository,
            CancellationPolicy policy,
            CancellationAuthorization authorization) {
        this.repository = Objects.requireNonNull(repository);
        this.policy = Objects.requireNonNull(policy);
        this.authorization = Objects.requireNonNull(authorization);
    }

    CancellationResult cancel(String actorId, String orderId) {
        if (actorId == null || actorId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("actor and order are required");
        }

        Order snapshot = repository.findRequired(orderId);

        if (!authorization.canCancel(actorId, snapshot)) {
            throw new SecurityException("not allowed to cancel this order");
        }

        if (!policy.canCancel(snapshot)) {
            throw new IllegalStateException("order cannot be cancelled");
        }

        return repository.cancelIfStillEligible(
                orderId, actorId, snapshot.version());
    }
}
~~~

The most critical area to review is **the contract of `cancelIfStillEligible`**. A method name alone never proves atomicity. Inspect the real adapter/database implementation to confirm it:
- Checks actor permission for that specific order.
- Checks unchanged version.
- Checks status and warehouse state at commit time.
- Transitions state at most once.
- Persists cancellation intent durably within the same transaction or equivalent mechanism.
- Returns `STATE_CHANGED` if the snapshot grew stale.

If the implementation simply re-reads status and runs an unconditional update, race conditions remain possible. If the order update commits while saving the intent fails, the order sits `CANCELLED` without releasing inventory. That is why reviewers walk through persistence and side-effect contracts.

### 8.3. Policy Unit Tests

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class DefaultCancellationPolicyTest {
    private final DefaultCancellationPolicy policy =
            new DefaultCancellationPolicy();

    @Test
    void allowsPendingOrder() {
        assertTrue(policy.canCancel(order(
                OrderStatus.PENDING, false)));
    }

    @Test
    void allowsConfirmedOrderBeforePacking() {
        assertTrue(policy.canCancel(order(
                OrderStatus.CONFIRMED, false)));
    }

    @Test
    void rejectsConfirmedOrderAfterPackingStarted() {
        assertFalse(policy.canCancel(order(
                OrderStatus.CONFIRMED, true)));
    }

    @Test
    void rejectsPackingAndShippedOrders() {
        assertFalse(policy.canCancel(order(
                OrderStatus.PACKING, true)));
        assertFalse(policy.canCancel(order(
                OrderStatus.SHIPPED, true)));
    }

    @Test
    void rejectsAlreadyCancelledOrder() {
        assertFalse(policy.canCancel(order(
                OrderStatus.CANCELLED, false)));
    }

    private Order order(OrderStatus status, boolean packing) {
        return new Order(
                "O-100", "U-10", status, 4L, packing);
    }
}
~~~

These tests confirm the stated policy cases. They do not prove actor permissions, atomic updates, transactions, or events. Reviewers should request corresponding tests at the right layers.

## 9. Reviewing the Service With Meaningful Interaction Tests

A service test can use a fake repository to verify orchestration. Below are two critical paths: unauthorized actor and state changed mid-flight.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class OrderCancellationServiceTest {

    @Test
    void rejectsUnauthorizedActorBeforeTransition() {
        FakeOrderRepository repository =
                new FakeOrderRepository(order(
                        OrderStatus.PENDING, false));

        var service = new OrderCancellationService(
                repository,
                new DefaultCancellationPolicy(),
                (actor, order) -> false);

        assertThrows(SecurityException.class,
                () -> service.cancel("U-OTHER", "O-100"));

        assertEquals(0, repository.transitionCalls);
    }

    @Test
    void reportsStateChangeInsteadOfAssumingSuccess() {
        FakeOrderRepository repository =
                new FakeOrderRepository(order(
                        OrderStatus.CONFIRMED, false));
        repository.nextResult = CancellationResult.STATE_CHANGED;

        var service = new OrderCancellationService(
                repository,
                new DefaultCancellationPolicy(),
                (actor, order) -> actor.equals(order.ownerId()));

        assertEquals(
                CancellationResult.STATE_CHANGED,
                service.cancel("U-10", "O-100"));
        assertEquals(1, repository.transitionCalls);
    }

    private static Order order(
            OrderStatus status, boolean packing) {
        return new Order(
                "O-100", "U-10", status, 4L, packing);
    }

    private static final class FakeOrderRepository
            implements OrderRepository {
        private final Order snapshot;
        private int transitionCalls;
        private CancellationResult nextResult =
                CancellationResult.CANCELLED;

        private FakeOrderRepository(Order snapshot) {
            this.snapshot = snapshot;
        }

        @Override
        public Order findRequired(String orderId) {
            return snapshot;
        }

        @Override
        public CancellationResult cancelIfStillEligible(
                String orderId, String actorId, long expectedVersion) {
            transitionCalls++;
            return nextResult;
        }
    }
}
~~~

Fake tests prove the service:
- Rejects unauthorized actors before requesting a transition.
- Does not assume success after reading a snapshot.
- Propagates conflict outcomes from the repository.

Yet a fake repository executes no SQL and proves no atomicity. Integration tests against a real database are required to verify conditional updates, versioning, and transactions.

## 10. Additional Tests Reviewers Should Request

For this change, a test matrix might include:

| Case | Test Layer | Expectation |
| --- | --- | --- |
| `PENDING`, order owner | Unit/service | Cancellation allowed |
| `CONFIRMED`, warehouse not packing | Unit/service | Cancellation allowed |
| `CONFIRMED`, warehouse already packing | Unit/service | Rejected |
| `PACKING` or `SHIPPED` | Unit/service | Rejected |
| Non-owner actor | Service/security | State remains unchanged |
| Non-existent order | API/service | Proper error contract |
| Two concurrent cancel requests | Integration/concurrency | At most one transition and one intent |
| Warehouse starts packing concurrently | Integration/concurrency | One valid transition wins by commit order |
| Retried request | Integration/contract | Does not release reservation twice |
| Broker down | Resilience | Cancellation intent remains durably persisted per design |
| Consumer receives duplicate event | Consumer integration | Release is idempotent |
| Legacy client reads response/event | Contract | Compatible per versioning policy |

Do not stuff all tests into one class. Place tests near the responsibility and boundary they protect.

### An Important Review Question

If policy unit tests pass while concurrency integration tests fail, **can we merge?**

No, if concurrency is a risk within the contract of the change. A right policy cannot compensate for a non-atomic state transition.

## 11. Evaluating Security During Review

Security review should examine actor, action, resource, and context together.

### Authorization Checklist

- Is the actor authenticated?
- Are permissions checked on the specific target resource rather than just a broad role?
- Is there an IDOR/BOLA vulnerability if a caller swaps resource IDs?
- Do any alternate entry points bypass the policy?
- Do internal jobs or admins hold distinct permissions that are explicitly documented?
- Can permissions change between read and write?
- Do error responses disclose unnecessary information?
- Do logs leak tokens, personal data, or sensitive fields?

### Negative Tests Are Mandatory When Permissions Are Part of the Contract

Do not test only permitted actors. Also test:
- Non-owner actor.
- Actor with a role lacking access to this specific resource.
- Expired or under-scoped token.
- Resource belonging to another tenant.
- Internal call path lacking valid identity.
- Permissions revoked or altered mid-operation if the model permits.

A passing security scanner does not replace these tests. Scanners rarely know an order's full authorization policy.

## 12. Evaluating Data, Transactions, and Concurrency

One of the hardest bug classes to spot occurs when reviewers read code purely sequentially. Production handles concurrent requests.

### Illustrative Race Condition

1. Request A reads `CONFIRMED` order.
2. Request B reads `CONFIRMED` order.
3. A checks warehouse not packing.
4. B checks warehouse not packing.
5. A cancels the order.
6. B also writes `CANCELLED` and emits a release request.
7. Reservation may be released twice.

If code uses a naive find-check-update sequence without synchronization, sequential tests will still pass.

### Mechanisms to Inspect

- Conditional update by version/status.
- Optimistic locking.
- Pessimistic locking where suitable.
- Unique constraints for logical operations/events.
- Transaction covering both state change and outbox intent.
- Idempotency keys and deduplication.
- Consumer idempotency.
- Bounded retries with backoff and error classification.

Not every system needs heavy locks. Pick mechanisms matching the consistency model, traffic, database, and cost of concurrent execution.

### Transaction Questions

- Where is the commit point?
- If updating the order succeeds and inserting the outbox row fails, what happens?
- If outbox persists yet publishing fails, what happens?
- If publishing succeeds yet marking sent fails, what happens?
- If a consumer receives the event again, does it trigger duplicate side effects?
- Is there reconciliation for orders cancelled whose reservations were never released?

Reviewers need not force distributed transactions when outbox and idempotency satisfy the contract. Still, they must understand how the system recovers from each failure point.

## 13. Reviewing APIs and Compatibility

An internal change can affect clients via:
- HTTP status codes.
- Error codes.
- JSON fields.
- Enum values.
- Event names/schemas.
- Response ordering or timing.
- Retry semantics.

For instance, adding `CANCEL_REQUESTED` to a response can cause legacy clients to:
- Crash under strict enum parsing.
- Display an unknown status.
- Enable invalid user actions.
- Fail to refresh UI because the transition is unrecognized.

### Contract Checklist

- Are new fields optional or defaulted safely?
- Are fallback values handled for legacy enums?
- Do breaking changes have versioning/deprecation plans?
- Do error codes retain published semantics?
- Which consumers depend on the event/API?
- Are there contract tests with representative consumers?
- How are historical records missing new fields read?
- Is phased rollout needed?

You cannot declare compatibility simply because the server compiles. Know **which contracts real callers depend on**.

## 14. Reviewing Observability and Operability

Important changes need ways to verify healthy behavior post-deploy.

For cancellation, useful metrics include:
- Cancellation requests by outcome.
- Rejection rate by status.
- Conflict rate due to `STATE_CHANGED`.
- Outbox backlog pending publish.
- Event delivery latency to consumers.
- Reservation-release failures.
- Deduplicated duplicate request counts.

Logs/traces may need:
- Order ID in a policy-compliant format.
- Correlation/request ID.
- Actor ID in an allowed format.
- Old status to new status transition.
- Outcome and error code.
- Outbox/event ID.

Never log secrets, tokens, or raw personal data just for debugging convenience.

### Operational Review Questions

- If cancellation rates spike abnormally, who gets alerted?
- Can an order be traced end-to-end from API to consumer?
- If event backlogs grow, is there a runbook?
- Can events be replayed safely?
- Does rolling back leave half-migrated data behind?
- Are feature flags or gradual rollout limits needed?

A PR need not build brand-new dashboards if existing ones suffice. Reviewers should ask for **appropriate observability evidence**, not mandate new infrastructure on every PR.

## 15. Writing Actionable Review Comments

A strong comment states:
1. Specific location or behavior.
2. Associated risk or contract.
3. Concrete failure scenario.
4. Evidence or change required to resolve it.

### Example Comments

**Blocker — race condition**

> This reads status and then updates without a version condition. If a cancel request and the packing worker run concurrently, both can pass the snapshot check. Protect the transition at write time with conditional update/locking and add an integration test for concurrent contention.

**Blocker — authorization**

> Checking that the actor is logged in does not guarantee they own or may cancel this `orderId`. Verify per-resource authorization and add a test using a non-owner actor.

**Question — business contract**

> When an order is already paid but not yet packed, should cancelling only release the authorization or issue a refund? The current contract leaves this open, so domain/product needs to confirm before finalizing side effects.

**Suggestion — readability**

> Consider extracting the status eligibility rule into `CancellationPolicy` so state transitions can be unit-tested independently. This is a maintainability suggestion; if keeping it inside the service has a specific reason, note it in the PR.

**Nit — style**

> This variable name could more clearly distinguish the pre-transition snapshot from the post-transition state.

### Avoid Unactionable Comments

Unhelpful:
- "Bad code."
- "Add tests."
- "Needs clean architecture."
- "Won't scale."
- "Potential concurrency bug."

Better:
- State the concrete scenario and consequence.
- Name the specific test or evidence needed.
- Distinguish mandatory blockers from optional suggestions.
- Offer one or two viable paths without dictating implementation when details remain open.

## 16. Review Decision: Approve, Request Changes, or Discuss?

### Approve

Appropriate when:
- Contract is clear.
- Key risks are controlled.
- Tests and evidence meet criteria.
- Zero blockers remain.
- Relevant owners/consumers were consulted as needed.

Approving does not mean the reviewer guarantees zero bugs exist. It confirms the change meets review standards within the inspected scope and evidence.

### Request Changes

Appropriate when:
- Contract violations exist.
- Authorization checks are missing.
- Data corruption or duplicate side effects are possible.
- Mandatory tests fail or key evidence is absent.
- APIs/schemas break compatibility.
- High risks lack controls.

Requesting changes should clearly state what conditions satisfy re-review.

### Needs Discussion / Clarification

Appropriate when:
- Business requirements are ambiguous.
- Trade-offs span multiple options needing owner approval.
- Scope crosses ownership boundaries.
- Metrics or benchmarks lack enough data.
- Affected consumers are unknown.

Never turn an open business question into a guessed technical blocker. State clearly who needs to confirm.

## 17. Pull Request Review Worksheet Template

Copy this worksheet into review notes when helpful:

~~~text
PR / CHANGE:
Goal:
Author:
Module / owner:
Affected callers and consumers:

1. CONTRACT
- Preconditions:
- Postconditions:
- Invariants:
- Error behavior:
- Side effects:
- Compatibility:

2. RISK
- Failure modes:
- Impact:
- Likelihood:
- Detectability:
- Blast radius:
- Recovery / rollback:

3. EVIDENCE
- Unit tests:
- Integration / DB tests:
- Contract tests:
- Security tests:
- Concurrency tests:
- Performance / load evidence:
- Operational checks:

4. OWNERSHIP
- Domain decision owner:
- Code/service owner:
- Consumer teams consulted:
- Security/platform/SRE consulted:

5. REVIEW FINDINGS
- Blockers:
- Questions:
- Suggestions:
- Accepted limitations:

6. DECISION
- APPROVE / REQUEST CHANGES / NEEDS DISCUSSION
- Missing conditions:
- Action owner:
- Additional evidence needed:
~~~

Not every PR needs every field filled. Shrink the worksheet for small edits. For payment, authorization, migration, or event-contract changes, fill relevant sections explicitly.

## 18. Walkthrough: Reviewing a Hypothetical Diff

Suppose an author submits:

~~~java
void cancel(String orderId) {
    Order order = repository.findRequired(orderId);

    if (order.status() == OrderStatus.PENDING
            || order.status() == OrderStatus.CONFIRMED) {
        repository.updateStatus(orderId, OrderStatus.CANCELLED);
        inventory.release(orderId);
        events.publish(new OrderCancelled(orderId));
    }
}
~~~

At a glance it looks short, clean, and hits all three steps. Yet contract review immediately raises critical issues.

### Issue 1 — No Authorization

The method neither accepts an actor nor checks order permissions.

**Risk:** callers could cancel another user's order if upstream middleware misses a check or internal callers invoke this directly.

**Evidence needed:** authorization check at trusted boundary plus non-owner negative test.

### Issue 2 — No Warehouse Packing Check

`CONFIRMED` is cancellable unconditionally, even if the warehouse already started packing.

**Risk:** order state and warehouse state diverge.

**Evidence needed:** explicit state contract and transition-time condition check.

### Issue 3 — No Concurrency Protection

Two requests can read `PENDING` simultaneously and both execute updates.

**Risk:** side effects run multiple times.

**Evidence needed:** atomic transition/version/constraint and concurrency test.

### Issue 4 — Side Effects Lack Clear Recovery

Order updates, then inventory releases, then event publishes. What if step two or three fails?

**Risk:** status changed while inventory or consumers never updated.

**Evidence needed:** transaction/outbox, idempotency, and retry/reconciliation design.

### Issue 5 — No Error Contract

If status forbids cancellation, the method silently does nothing.

**Risk:** API may return success when no transition happened.

**Evidence needed:** explicit outcomes such as `CANCELLED`, `ALREADY_CANCELLED`, `STATE_CHANGED`, or a business error.

### Review Conclusion

This cannot be approved merely because the happy path runs. Missing authorization, non-atomic state transitions, and unrecovered side effects are blockers under the confirmed contract. Payment/refund semantics also need clarification if orders can already be paid.

## 19. Separating Blockers From Separable Improvements

Reviews drag out when every suggestion turns into a merge blocker.

| Comment | Usually Appropriate Classification | Rationale |
| --- | --- | --- |
| Missing per-resource authorization | Blocker | Enables unauthorized actions |
| Non-atomic status update | Blocker when concurrency is in contract | Can break invariants |
| Event can be lost after commit | Blocker if event is a required side effect | Causes cross-service state drift |
| Unclear variable name | Suggestion or nit | Does not violate the contract |
| Could extract policy class | Suggestion if maintainability isn't severely harmed | Can improve testability |
| Formatter not run | Follow project quality gate | Easy to automate |
| Missing benchmark on non-hot path | Usually unnecessary | Unrelated to direct risk |
| Public enum change missing compatibility plan | Blocker when legacy consumers exist | Can break clients |

Classification depends on context. An ambiguous variable name inside security code raises misinterpretation risk; a style nit in generated code rarely merits blocking.

## 20. When Review Uncovers Unclear Requirements

Reviewers must not pick business behavior unilaterally just because one option is easy to code.

Examples:
- If payment was captured, do we refund?
- If the warehouse starts packing in the same millisecond, who wins?
- If a user retries after timeout, what result is returned?
- If an older consumer cannot parse a new event, must the old version remain?

How to handle:
1. Write specific questions with concrete scenarios.
2. Identify who owns the business or contract decision.
3. Hold approval on parts depending on that answer.
4. Continue reviewing independent parts in parallel.
5. Record the confirmed decision once settled.
6. Update acceptance criteria and tests.

Avoid generic "please clarify" comments. Presenting options and consequences speeds up decisions.

## 21. Reviewing Small vs. Large Changes

Review rigor should match scope and consequence.

### Small Changes

Example: renaming a local variable inside a pure function without changing logic.

Focus on:
- Clarity of the name.
- Narrow diff.
- Existing tests and formatter.
- No unintended edits.

### Medium Changes

Example: adding a status condition inside a domain service.

Check:
- Pre/post contract.
- Boundaries and error paths.
- Unit/service tests.
- Affected callers.
- Error behavior and side effects.

### Large or High-Risk Changes

Example: altering event schemas, payment transactions, or authorization.

Also require:
- Owner and consumer reviews.
- Contract/integration/concurrency/security tests.
- Migration and compatibility plan.
- Observability, rollout, and rollback plan.
- ADR or decision record when trade-offs have long-term impact.

Never measure review quality by comment count. A large PR may merit deep back-and-forth; a small PR may need only one crisp confirmation.

## 22. Reviewing Tests: What Are They Actually Protecting?

When reading a test diff, do not count test cases. Map risks to tests.

| Risk / Contract | Protecting Test | Remaining Gap |
| --- | --- | --- |
| Policy permits right statuses | Policy unit tests | Does not verify live DB state |
| Actor acts only on permitted orders | Service/security tests | Must verify all entry points |
| At most one transition succeeds | Integration concurrency test | Must run against real DB/transactions |
| Events never lost after commit | Outbox integration test | Must monitor publisher and retries |
| Consumers handle duplicates | Consumer idempotency test | Must check deduplication retention |
| Legacy clients stay compatible | Contract test | Must know active client versions |

When a major risk lacks a test, ask:
- Do other controls mitigate it?
- At which layer can a test sit?
- Can the scenario be simulated deterministically?
- Who owns adding it?
- Is deploying safe before that test exists?

Not every gap must be filled inside the same PR, yet unmitigated risks must never be treated as solved.

## 23. Reviewing Migrations and Historical Data

When adding fields or changing statuses, inspect existing data:
- What default values apply to old records?
- What does `null` mean?
- Does migration run once or repeatedly?
- Can it execute while old and new app versions run side by side?
- Is backfilling needed?
- Can schema changes roll back safely after new rows are written?
- Can consumers/reports read both legacy and new data?
- What reconciliation detects bad records?

### Expand-and-Contract Is One Useful Strategy

1. Expand the schema to support both old and new formats.
2. Deploy code reading both and writing compatibly.
3. Backfill and verify data.
4. Migrate consumers and producers in phases.
5. Monitor usage of legacy fields.
6. Remove legacy fields after consumers migrate and deprecation windows close.

Not every migration requires multiple phases. Yet whenever deployments are non-atomic and multiple versions coexist, reviewers must check transition compatibility.

## 24. Reviewing Performance Against Concrete Hypotheses

When a PR says "optimize query," ask:
- Where was the original bottleneck?
- How was the baseline measured?
- What representative workload was tested?
- How did query count, execution plan, p95/p99, and resource usage change?
- What trade-offs occur across memory, DB CPU, and network?
- Did data ordering or completeness change?

### Example: Replacing N+1 With a Join

A change may cut queries from 101 to 1, yet a one-to-many join can multiply duplicate rows and spike memory usage.

Reviewers must check:
- Join cardinality.
- Indexes and query plans.
- Skewed large datasets.
- Pagination and ordering.
- Duplicate handling.
- p99 latency and resource saturation.

**Fewer queries do not automatically mean faster or cheaper.** Measure total cost at the target scale.

## 25. Reviewing Readability and Maintainability

A change may work today yet slow down every subsequent edit.

Ask:
- Do class/method names match responsibilities?
- Does each business rule have a clear single owner?
- Are dependencies passed across testable boundaries?
- Were new abstractions added for genuine needs or speculation?
- Is there shared mutable state that is hard to reason about?
- Is error behavior hidden inside nulls or defaults?
- Do tests verify contracts or lock implementation details?
- Do comments explain "why" instead of repeating code?
- Could a newcomer find where to adjust a rule?

Maintainability comments should point to **specific modification costs**, never vague remarks like "code isn't clean."

## 26. PR Description Template That Speeds Up Review

A strong PR description gives reviewers goals and evidence before reading code.

~~~text
## Goal
Allow order owners to cancel CONFIRMED orders before warehouse packing starts.

## Contract
- PENDING: cancellable.
- CONFIRMED and not PACKING: cancellable.
- PACKING / SHIPPED: rejected.
- Actor must be authorized on the order.
- Transition succeeds at most once.
- Cancellation intent persisted durably alongside state change.

## Scope
- Order domain policy
- Atomic repository transition
- API error mapping
- Related tests and event contracts

## Risks Considered
- Authorization
- Concurrent requests
- Retry / idempotency
- Event delivery
- Consumer compatibility

## Evidence
- Unit tests: policy and boundary cases
- Service tests: permissions and orchestration
- Integration tests: conditional update / concurrency
- Contract tests: event and API responses
- Resilience tests: broker unavailable
- [Record actual CI command outputs]

## Rollout
- [Feature flag / phased rollout if needed]
- [Dashboard / alerts]
- [Rollback or forward-fix plan]

## Remaining Limitations
- [Unverified scope and owner]
~~~

Never mark tests or benchmarks as PASS unless actually run. PR descriptions must distinguish **verified**, **unverified**, and **conditionally accepted** items.

## 27. Common Mistakes During Code Review

### 27.1. Reviewing Strictly Line by Line

Reviewers miss the big picture, callers, and side effects. Start with goal, contract, and dependency map.

### 27.2. Checking Only the Happy Path

One passing success case does not protect permissions, error handling, retries, or contention. Build a risk-driven test matrix.

### 27.3. Substituting Green Tests for Domain Confirmation

Tests can encode wrong assumptions. Unclear rules need confirmation from an authorized business owner.

### 27.4. Ignoring Concurrency Because "It Rarely Happens"

Two requests can collide simultaneously in real systems. If an invariant matters, design and test synchronization properly.

### 27.5. Trusting Method Names Blindly

A method named `atomicUpdate` does not prove atomicity. Inspect implementation, transactions, and DB semantics.

### 27.6. Demanding All Tests at One Layer

Unit tests cannot prove database locking; E2E tests are inefficient for testing pure rules. Pick test layers by the question being answered.

### 27.7. Reviewing Style Instead of Risk

Formatters and linters handle mechanical style. Spend human attention on contracts, permissions, data integrity, dependencies, and recoverability.

### 27.8. Treating Every Suggestion as a Blocker

That stalls PRs and dilutes focus. Separate mandatory defects from optional improvements.

### 27.9. Neglecting Compatibility

A new server can break legacy clients even while all server unit tests pass. Identify consumers and check contracts.

### 27.10. Omitting Remaining Limitations

Approving without noting gaps misleads operators into assuming every risk was handled. Document unverified areas and owners.

## 28. Practice Exercises

### Exercise 1 — Write a Contract for a Change

An API lets users change their shipping address after placing an order. Specify:
- Preconditions.
- Postconditions.
- Invariants.
- Error behavior.
- Side effects.
- Allowed order statuses for modification.
- Questions requiring product/warehouse confirmation.

*Hint:* Can addresses change once packing starts? Must shipping fees and taxes recalculate?

### Exercise 2 — Review a Diff With a Race Condition

A method has this logic:

~~~java
Order order = repository.findRequired(id);
if (order.status() == OrderStatus.PENDING) {
    repository.updateStatus(id, OrderStatus.CANCELLED);
}
~~~

Write a blocker review comment covering:
- Concurrent two-request scenario.
- Which invariant breaks.
- Which mechanisms to consider.
- Which tests to add.

*Hint:* non-atomic read-then-write; consider conditional update/version/locking and integration tests.

### Exercise 3 — Spot an Authorization Gap

An endpoint requires login, then loads an order by ID and returns it. Explain why authentication alone is insufficient. Write tests for a non-owner actor and an internal call path.

### Exercise 4 — Side Effects and Events

Code updates order status and immediately publishes an event directly. The broker can go down temporarily. Describe failure states and propose how to persist intent durably, retry publishing, and ensure idempotent consumers.

### Exercise 5 — Choose Test Layers

A PR:
- Updates fee calculation rules.
- Adds a database column.
- Changes an event schema.
- Increases background worker concurrency.

Build a test table for each change and explain what question each layer answers. Point out what unit tests cannot prove.

### Exercise 6 — Classify Review Comments

Classify each comment as blocker, question, suggestion, or nit in a suitable context:
1. "Actor lacks permission check on the order."
2. "Variable name is a bit short."
3. "If payment was captured, does cancelling trigger a refund?"
4. "Status update lacks a version condition."
5. "Policy could be extracted for independent unit testing."
6. "Event schema changed without a consumer compatibility plan."

Explain why each comment belongs in its category.

### Exercise 7 — Rewrite a Weak PR Description

A PR says:
> "Fix cancel order. Tests pass."

Rewrite it with goal, contract, scope, risks, test evidence, rollout, and remaining limitations. Do not fabricate test runs not provided in the prompt.

### Exercise 8 — Conduct a Structured Review

Pick a change in a learning project or sample PR. Fill out the review worksheet in Section 17. Include at least:
- One contract.
- Three risks.
- One test matrix.
- One actionable review comment.
- One approve / request changes / needs discussion decision with rationale.

### Exercise 9 — Review a Migration

A PR converts order status from free-form strings to an enum. Inspect historical data, unknown values, legacy clients, migration steps, rollbacks, and dual-version deployment.

### Exercise 10 — Risk-Proportionate Review

Compare:
- A PR fixing a comment in a helper.
- A PR changing customer-data read permissions.
- A PR changing monetary calculation rules.
- A PR tuning connection pools and retries.

Determine who must review, which tests are mandatory, which gates apply, and what evidence suffices to decide.

## 29. Knowledge Self-Check

**Question 1.** Why start a review from the contract rather than reading diffs file by file?

*Answer:* The contract defines what behavior must be protected. Understanding the contract directs reviewers to callers, side effects, boundaries, and tests instead of syntactic surface comments.

**Question 2.** How do preconditions differ from postconditions?

*Answer:* Preconditions must hold before an operation runs; postconditions describe guarantees after a successful operation.

**Question 3.** Why aren't happy-path tests enough for order cancellation?

*Answer:* They skip permissions, invalid states, duplicate requests, dependency failures, and concurrent races.

**Question 4.** Do green policy unit tests prove atomic database transitions?

*Answer:* No. You need integration/concurrency tests and inspection of the real persistence implementation.

**Question 5.** Is authentication the same as authorization?

*Answer:* No. Authentication identifies the actor; authorization determines whether that actor may perform the action on that specific resource.

**Question 6.** When are contract tests needed?

*Answer:* Whenever a change affects producer/consumer contracts, APIs, events, or schemas that other components depend on.

**Question 7.** Should reviewers turn every suggestion into a blocker?

*Answer:* No. Separate contract violations and required risk fixes from separable improvements.

**Question 8.** What if updating the order succeeds while publishing the event fails?

*Answer:* The system needs a designed recovery mechanism, such as persisting an outbox intent in the same transaction with publish retries; consumers also need idempotent duplicate handling.

**Question 9.** Does approving a review mean zero bugs remain?

*Answer:* No. It confirms the change satisfies review criteria and inspected evidence within review scope; remaining limits should be stated clearly.

**Question 10.** What makes a review comment effective?

*Answer:* Specific behavior/location, concrete risk, triggering scenario, and clear evidence or action needed to resolve it.

## Key Takeaways

**Reviewing a change using contracts, risks, and tests** elevates code review from surface commentary into a systematic quality safeguard. Start by clarifying the goal, actor, preconditions, postconditions, invariants, error behavior, and side effects. Next trace callers, data flows, consumers, and owners; weigh impact, likelihood, detectability, and recoverability. Select tests matching the boundaries needing proof, distinguishing what unit tests confirm from what only integration, contract, security, or concurrency tests can verify. Keep review comments concrete and actionable; ground approve or request-changes decisions in evidence while documenting remaining gaps. This practice keeps software **reliable, understandable, and changeable**, even as multiple people collaborate on a change.
