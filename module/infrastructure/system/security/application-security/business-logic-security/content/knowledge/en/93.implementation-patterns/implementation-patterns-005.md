# Domain Service Pattern

## 1. What Problem Does a Domain Service Solve?

A domain service expresses a business operation or decision that does not naturally belong to a single entity or value object. It speaks the language of the domain and coordinates domain concepts to enforce a rule meaningful to domain stakeholders. This definition comes from how services are described in DDD; not every class ending in `Service` is a domain service. [Eric Evans's DDD Reference](https://www.domainlanguage.com/wp-content/uploads/2016/05/DDD_Reference_2015-03.pdf).

In the business logic security module, this pattern is useful when permission to perform an action depends simultaneously on the target object, the actor, limits, state, and active policies. For example, approving a purchase order requires combining the order with the caller's approval authority; a role check in a controller does not capture that full decision.

A domain service typically does not hold conversational or per-request state in its fields. It may hold immutable dependencies, receive facts as parameters, and mutate aggregates through valid behavior. “Stateless” here does not mean the business operation makes no data changes.

Concepts to distinguish:

- **Domain service** is a component within the domain model.
- **Application service** orchestrates a use case: establishes the caller, loads data, opens a transaction, invokes the domain model, and persists results.
- **Infrastructure service** provides technical capabilities such as database access, sending emails, or calling external systems.
- **Microservice** is a deployment/communication unit. A domain service can simply be a Java object inside a single application.
- Spring's `@Service` marks a bean; that annotation does not determine whether a class's responsibility is domain or application logic.

The goal of this lesson is knowing how to place rules in the right layer, create a business execution path that is hard to bypass, and recognize where this pattern needs transactions, idempotency, or database support.

## 2. Dividing Responsibilities With Entities and Application Services

You should not strip all behavior out of entities and dump it into a giant service class. Aggregates must still protect invariants for which they hold sufficient data. The domain model should keep core rules independent of presentation and application orchestration layers. [Microsoft's DDD Layered Design Guide](https://learn.microsoft.com/en-us/dotnet/architecture/microservices/microservice-ddd-cqrs-patterns/ddd-oriented-microservice).

| Component | Primary Question | Example in Order Approval |
|---|---|---|
| Value object | How is this value valid and compared? | Non-negative amount, carries currency, compares only matching currencies |
| Entity/aggregate | How can this object change? | Only `SUBMITTED` orders may be approved; creator cannot self-approve |
| Domain service | How are multiple domain concepts combined to decide? | Does the caller's authority apply to this order's tenant and amount? |
| Application service | What steps execute the use case in the system? | Resolve trustworthy caller, load order, call domain service, save order and outbox |
| Infrastructure adapter | How are technical ports implemented? | Lock rows, map data, write outbox rows in the database |
| Controller/consumer | How is a protocol turned into an application command? | Convert path parameter into `ApproveOrderCommand` |

This boundary is a design choice that should be justified by data and business language. A rule may move back into an aggregate as the model evolves and the aggregate holds enough information. There is no need to create a domain service merely to wrap `order.submit()`.

This example places order state rules, order deadline, and no-self-approval inside `PurchaseOrder`. The domain service checks approval authority: active status, matching tenant, required capability, and sufficient limit. The application service does not recalculate those rules with separate `if` branches.

## 3. Security Problems When Rules Are Scattered

An implementation vulnerable to abuse:

```java
// Problematic example, not code to adopt.
if (currentUser.hasRole("MANAGER")) {
    order.setStatus(APPROVED);
    repository.save(order);
}
```

This snippet fails to answer:

- Does the manager have authority for the tenant owning the order?
- Is the manager the creator of the order?
- Has the order been submitted for approval, or is it still a draft?
- Does the amount exceed the limit or use a different currency?
- How will two requests reading the same stale state concurrently be handled?
- Can a generic update API assign `status = APPROVED` directly?

If a controller checks everything properly while a queue consumer or batch job updates status directly, the same invariant can still be bypassed. Therefore, centralizing decisions in the domain model only helps when all relevant write paths actually go through that model.

Authorization checks must cover specific resources and relationships and be enforced at appropriate access points; a coarse role does not replace object-level permission decisions. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 4. Rules and Fact Sources in the Example

Consider the purchase-order approval feature:

```http
POST /purchase-orders/{orderId}/approve
```

Invariants in the illustrative model:

| Invariant | Primarily Responsible Component |
|---|---|
| Actor holds an active, unexpired authority | Domain service |
| Authority includes the `purchase-order:approve` capability | Domain service |
| Authority's tenant matches the order's tenant | Domain service |
| Order currency matches the limit's currency | Value object and domain service |
| Order total does not exceed the per-order limit | Domain service |
| Order is in `SUBMITTED` state | Aggregate |
| Actor differs from the creator | Aggregate |
| Approval timestamp is before the order's deadline | Aggregate |
| No committed approved state without the mandatory outbox event | Application service and transaction |
| Concurrent requests do not produce two state transitions | Repository and database concurrency mechanism |

The limit in this lesson is a **per-order limit**, not a daily total budget. Those two concepts require different synchronization mechanisms. If a daily aggregate cap is required, you must model consumed totals and limit reservations; comparing each order in isolation cannot protect an aggregate budget.

Fact sources must be explicit:

- `orderId` is the client's resource selection; by itself it does not prove access rights.
- Active actor and tenant are established from verified authentication context and checked membership relationships.
- Capabilities, limits, and authority expiration are loaded from server-managed sources.
- Order total comes from the order already finalized under server pricing policy.
- Decision timestamp comes from a server-side `Clock`.

Never allow the client to submit an `ApprovalAuthority` and treat it as proof. It is an internal domain value, not a self-verifiable credential or capability token.

## 5. Designing the Path of a Command

```mermaid
flowchart TD
    A[Controller or consumer] --> B[Application service]
    B --> C[Establish trustworthy actor and tenant]
    C --> D[Load authority and order within proper scope]
    D --> E[Domain service verifies authority]
    E --> F[Aggregate checks and transitions state]
    F --> G[Save order and outbox in the same transaction]
    G --> H[Commit and return result]
```

An HTTP guard layer may check coarse permission to invoke the feature. The domain service continues checking business conditions against the specific order. When errors occur, the application service lets the transaction terminate per rollback policy; the controller merely maps outcomes to the protocol.

Pre-checks in the UI—such as showing an “Approve” button—serve user experience only. Authority and order state can change before submission; the execution path must re-check using sufficiently fresh facts.

## 6. Java Model: Authority, Aggregate, and Domain Service

The code below uses Java 17 or later. To keep focus on the model, types are nested in a container class `ApprovalDomain`; in a real project, they can be split into separate files within the same bounded context.

This is a domain model independent of Spring, HTTP, or JPA. It contains no persistence adapters. The domain service performs no I/O, yet intentionally invokes mutating behavior on the aggregate passed into it.

```java
package example.approval.domain;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.Objects;
import java.util.Set;

public final class ApprovalDomain {
    private ApprovalDomain() {}

    public enum OrderState {
        DRAFT, SUBMITTED, APPROVED, CANCELLED
    }

    public enum ViolationCode {
        AUTHORITY_INACTIVE,
        AUTHORITY_EXPIRED,
        APPROVE_NOT_GRANTED,
        TENANT_MISMATCH,
        CURRENCY_MISMATCH,
        LIMIT_EXCEEDED,
        INVALID_STATE,
        SELF_APPROVAL,
        APPROVAL_WINDOW_CLOSED
    }

    public static final class DomainViolation extends RuntimeException {
        private final ViolationCode code;

        public DomainViolation(ViolationCode code) {
            super(code.name());
            this.code = code;
        }

        public ViolationCode code() {
            return code;
        }
    }

    public record Money(BigDecimal amount, Currency currency) {
        public Money {
            Objects.requireNonNull(amount);
            Objects.requireNonNull(currency);
            if (amount.signum() < 0) {
                throw new IllegalArgumentException("Amount must not be negative");
            }
        }

        public boolean exceeds(Money limit) {
            Objects.requireNonNull(limit);
            if (!currency.equals(limit.currency())) {
                throw new DomainViolation(ViolationCode.CURRENCY_MISMATCH);
            }
            return amount.compareTo(limit.amount()) > 0;
        }
    }

    // Snapshot constructed from trustworthy server-side data.
    public record ApprovalAuthority(
            String actorId,
            String tenantId,
            boolean active,
            Set<String> capabilities,
            Money perOrderLimit,
            Instant validUntil) {

        public ApprovalAuthority {
            actorId = requiredText(actorId);
            tenantId = requiredText(tenantId);
            capabilities = Set.copyOf(capabilities);
            Objects.requireNonNull(perOrderLimit);
            Objects.requireNonNull(validUntil);
        }
    }

    public record OrderApproved(
            String orderId,
            String tenantId,
            String approverId,
            Instant occurredAt) {}

    public static final class PurchaseOrder {
        private final String id;
        private final String tenantId;
        private final String createdBy;
        private final Money total;
        private final Instant approvalDeadline;
        private OrderState state;
        private String approvedBy;
        private Instant approvedAt;

        private PurchaseOrder(
                String id,
                String tenantId,
                String createdBy,
                Money total,
                Instant approvalDeadline) {
            this.id = requiredText(id);
            this.tenantId = requiredText(tenantId);
            this.createdBy = requiredText(createdBy);
            this.total = Objects.requireNonNull(total);
            this.approvalDeadline = Objects.requireNonNull(approvalDeadline);
            this.state = OrderState.DRAFT;
        }

        public static PurchaseOrder draft(
                String id,
                String tenantId,
                String createdBy,
                Money total,
                Instant approvalDeadline) {
            return new PurchaseOrder(
                    id, tenantId, createdBy, total, approvalDeadline);
        }

        public void submit() {
            if (state != OrderState.DRAFT) {
                throw new DomainViolation(ViolationCode.INVALID_STATE);
            }
            state = OrderState.SUBMITTED;
        }

        public void cancel() {
            if (state != OrderState.DRAFT && state != OrderState.SUBMITTED) {
                throw new DomainViolation(ViolationCode.INVALID_STATE);
            }
            state = OrderState.CANCELLED;
        }

        // Only domain components in this example may invoke this behavior.
        private OrderApproved approveBy(String actorId, Instant now) {
            actorId = requiredText(actorId);
            Objects.requireNonNull(now);
            if (state != OrderState.SUBMITTED) {
                throw new DomainViolation(ViolationCode.INVALID_STATE);
            }
            if (createdBy.equals(actorId)) {
                throw new DomainViolation(ViolationCode.SELF_APPROVAL);
            }
            if (!now.isBefore(approvalDeadline)) {
                throw new DomainViolation(ViolationCode.APPROVAL_WINDOW_CLOSED);
            }

            var event = new OrderApproved(id, tenantId, actorId, now);
            state = OrderState.APPROVED;
            approvedBy = actorId;
            approvedAt = now;
            return event;
        }

        public String id() { return id; }
        public String tenantId() { return tenantId; }
        public String createdBy() { return createdBy; }
        public Money total() { return total; }
        public OrderState state() { return state; }
        public String approvedBy() { return approvedBy; }
        public Instant approvedAt() { return approvedAt; }
    }

    public static final class ApprovalDomainService {
        public static final String APPROVE = "purchase-order:approve";

        public OrderApproved approve(
                PurchaseOrder order,
                ApprovalAuthority authority,
                Instant now) {
            Objects.requireNonNull(order);
            Objects.requireNonNull(authority);
            Objects.requireNonNull(now);

            if (!authority.active()) {
                throw new DomainViolation(ViolationCode.AUTHORITY_INACTIVE);
            }
            if (!now.isBefore(authority.validUntil())) {
                throw new DomainViolation(ViolationCode.AUTHORITY_EXPIRED);
            }
            if (!authority.capabilities().contains(APPROVE)) {
                throw new DomainViolation(ViolationCode.APPROVE_NOT_GRANTED);
            }
            if (!order.tenantId().equals(authority.tenantId())) {
                throw new DomainViolation(ViolationCode.TENANT_MISMATCH);
            }
            if (order.total().exceeds(authority.perOrderLimit())) {
                throw new DomainViolation(ViolationCode.LIMIT_EXCEEDED);
            }

            return order.approveBy(authority.actorId(), now);
        }
    }

    private static String requiredText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing identifier");
        }
        return value;
    }
}
```

### 6.1. Why Is This a Domain Service?

`ApprovalDomainService` combines an order and an approval authority. The rule “does this authority apply to this order?” carries domain meaning, not technical persistence logic. The class takes no `HttpServletRequest`, raw JWT, or concrete JPA repository.

The class also holds no fields such as `currentOrder`, `currentActor`, or `lastDecision`. Each call receives its own facts, preventing two concurrent requests sharing the bean from mixing caller state.

Rules for which the aggregate holds enough information stay on the aggregate. `approveBy` checks state, creator, and deadline before mutating any field. A rejected invocation leaves no partially modified object in this model.

### 6.2. Decisions to Read Carefully

- `now == validUntil` or `now == approvalDeadline` are both rejected; valid windows exclude the end instant.
- Totals equal to the limit are allowed; only strictly greater amounts are rejected.
- Money comparison uses `BigDecimal.compareTo`, avoiding treating scale differences like `100.0` and `100.00` as unequal numeric values during limit checks.
- Mismatched currencies are rejected. The example does not convert currencies using a client-supplied exchange rate.
- Non-negative money is a rule of this purchasing model; another domain with negative ledger entries needs a dedicated value model.
- `OrderApproved` is an unpublished domain outcome. Constructing the event object does not mean the transaction has committed or a message reached a broker.
- `private` modifiers inside nested classes help illustrate the intended call path. When split into separate files, packages or modules can restrict state-transition APIs; Java visibility does not replace data access controls.

In production, the persistence adapter also needs a mechanism to reconstitute aggregates from persisted valid states. Never open an arbitrary client-facing state-update API merely for data-mapping convenience.

## 7. Application Service: Feeding Trustworthy Facts Into the Model

The class below illustrates the application port for the approval operation. It requires beans for the domain service, `Clock`, and adapters implementing the interfaces below; this is not a full Spring application with complete persistence mappings and authentication configuration.

```java
package example.approval.application;

import java.time.Clock;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import static example.approval.domain.ApprovalDomain.*;

@Service
public class ApproveOrderHandler {
    private final CurrentActor currentActor;
    private final AuthorityRepository authorities;
    private final OrderRepository orders;
    private final ApprovalDomainService approval;
    private final Outbox outbox;
    private final Clock clock;

    public ApproveOrderHandler(
            CurrentActor currentActor,
            AuthorityRepository authorities,
            OrderRepository orders,
            ApprovalDomainService approval,
            Outbox outbox,
            Clock clock) {
        this.currentActor = currentActor;
        this.authorities = authorities;
        this.orders = orders;
        this.approval = approval;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public ApprovalResult handle(ApproveOrderCommand command) {
        Objects.requireNonNull(command);
        Actor actor = currentActor.requireAuthenticated();
        ApprovalAuthority authority = authorities.requireFor(
                actor.actorId(), actor.tenantId());

        // Verify binding between caller context and loaded facts.
        if (!actor.actorId().equals(authority.actorId())
                || !actor.tenantId().equals(authority.tenantId())) {
            throw new SecurityException("Authority does not match caller");
        }

        PurchaseOrder order = orders.findForUpdate(
                actor.tenantId(), command.orderId())
                .orElseThrow(OrderNotVisible::new);

        var event = approval.approve(order, authority, clock.instant());
        orders.save(order);

        UUID eventId = UUID.randomUUID();
        outbox.append(eventId, event);
        return new ApprovalResult(order.id(), order.state(), eventId);
    }

    public record ApproveOrderCommand(String orderId) {
        public ApproveOrderCommand {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Missing orderId");
            }
        }
    }

    public record ApprovalResult(
            String orderId,
            OrderState state,
            UUID eventId) {}

    public record Actor(String actorId, String tenantId) {
        public Actor {
            if (actorId == null || actorId.isBlank()
                    || tenantId == null || tenantId.isBlank()) {
                throw new IllegalArgumentException("Missing caller context");
            }
        }
    }

    public interface CurrentActor {
        // Must verify identity and permission to select the active tenant.
        Actor requireAuthenticated();
    }

    public interface AuthorityRepository {
        // Server-side data; never take capabilities/limits from the request body.
        ApprovalAuthority requireFor(String actorId, String tenantId);
    }

    public interface OrderRepository {
        // Adapter must lock the relevant record until the end of the current transaction.
        Optional<PurchaseOrder> findForUpdate(String tenantId, String orderId);

        void save(PurchaseOrder order);
    }

    public interface Outbox {
        // Persist in the same database/transaction as the order mutation.
        void append(UUID eventId, OrderApproved event);
    }

    public static final class OrderNotVisible extends RuntimeException {}
}
```

Security decisions sit at the fact boundaries:

- The command carries no client-asserted `actorId`, `tenantId`, `approvedBy`, `limit`, or `total`.
- `CurrentActor` must reject anonymous identities or invalid tenant contexts. If using JWTs, the adapter must rely on verified tokens and tenant-selection policies, not merely decoding a JSON string.
- Authorities are loaded for the exact actor and tenant. The binding check prevents mapping or cache bugs from allowing someone else's authority to be used.
- Order queries include tenant in the filter condition. The domain service still checks tenant to preserve invariants if invoked from another path.
- `Outbox` must participate in the same transaction; an implementation that publishes directly does not satisfy this contract.

The domain service can be registered as a Spring bean via a `@Bean` method returning `new ApprovalDomainService()`. Use `Clock.systemUTC()` in runtime environments and a fixed clock in tests. Do not put transaction annotations on the domain service just to make it injectable.

For queue consumers, `CurrentActor` needs an identity and delegation source matching that protocol. Never assign a superuser actor to every message just to reuse a handler; system actors also need explicit scope and policy.

## 8. Transactions Are Not Inferred From Pattern Names

In the sample code, `@Transactional` is placed on the application service because the operation must save the order and outbox as one unit. A domain service does not open transactions or guarantee database rollbacks on its own.

In Spring's standard proxy mode, calls must pass through the managed bean; calling a `@Transactional` method on `this` does not create a transaction boundary as many expect. Load proper transaction configuration and invoke handlers from outside the proxy. [Documentation on `@Transactional`](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

If `orders.save` succeeds but `outbox.append` fails, all changes must roll back. `DomainViolation` in the example is a `RuntimeException`, aligning with Spring's typical default rollback behavior. If an application uses checked exceptions or customizes rollback rules, configure and test accordingly. Never catch errors and return a normal “failed” result while letting the transaction commit. [Spring Rollback Documentation](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

Storage rollbacks also do not automatically revert in-memory mutations on Java objects. Aggregates from failed transactions should be discarded from scope rather than cached or reused in subsequent requests.

Domain events should become external effects only through an appropriate delivery mechanism. A transactional outbox persists events alongside business updates and relies on a separate process to relay them; that relay can still deliver duplicates, so consumers must be idempotent. [Transactional Outbox Pattern Description](https://microservices.io/patterns/data/transactional-outbox.html).

Auditing rejected attempts requires separate durability planning. If an audit row is written inside a transaction that rolls back, that audit row may vanish as well. Preserving denial trails must never emit an “approved” event.

## 9. Protecting the Gap Between Checking and Writing

Suppose two requests concurrently load a `SUBMITTED` order, both pass the domain service, and both save `APPROVED`. Each Java object looks valid in isolation, yet the system emitted two events for a single transition.

Therefore, bind decisions to the state of the data they depended on:

| Mechanism | What Must Be Done | Limitations to Understand |
|---|---|---|
| Pessimistic locking | Read order with write lock, hold until commit, check data after acquiring lock | Introduces lock waits, timeouts, and deadlocks; requires consistent lock ordering |
| Optimistic locking | Load version, write conditionally on version, roll back on conflict | Never ignore version errors or emit external effects before commit |
| Conditional update | `UPDATE` succeeds only while state/version remain valid; check affected row count | SQL predicates alone do not replace full business decisions |
| Constraints | Prevent duplicate business records over properly scoped keys | Cannot express full authorization and state rules alone |

Jakarta Persistence supports optimistic locking via version attributes and lock modes for pessimistic locking. The adapter must implement the chosen strategy properly; naming an interface method `findForUpdate` does not acquire a lock automatically. [Jakarta Persistence Specification, Locking and Concurrency](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2).

The sample handler specifies a pessimistic locking contract for **the order**. It does not lock the authority record. If an administrator revokes permissions concurrently, define the policy: accept the snapshot at command resolution time or require revocations to take effect before any subsequent commit. Stricter policies may require locking, revision checks, or synchronization spanning authority records as well, not just the order row.

Likewise, if daily approval totals must not exceed a budget, locking individual orders does not lock the shared budget. Aggregate limits need an aggregate/ledger/reservation with an appropriate synchronization boundary.

Never retry by keeping the old aggregate and a prior `allowed = true` result. When retrying an entire transaction after a conflict, reload state and re-evaluate conditions that may have changed.

## 10. Idempotency and State Machines Work Together

In the model above, a second approval attempt fails because the order is already `APPROVED`. That protects state transitions under proper synchronization, yet it does not return the original result to a client whose response was lost.

If the API supports idempotency keys, the application service needs an additional command-handling protocol. For example:

```text
Authenticate actor and permissions within relevant scope
  -> determine key scope and command fingerprint
  -> claim key ownership atomically
  -> reload data, invoke domain service
  -> persist order, outbox, and command result in consistent boundary
  -> commit
```

Scenarios that must be defined:

- Same key and same payload within the same scope: return the recorded result per contract.
- Same key with a different `orderId` or different meaningful payload: reject as conflict.
- Two concurrent requests with the same key: at most one executes the business work.
- Same key string in another tenant: never read the prior tenant's result.
- Actor loses permission before retrying: access to prior results must still obey the chosen policy.

This capability is an extension not yet implemented in `ApproveOrderHandler` above. Never claim a handler is idempotent merely because it calls a domain service or checks `SUBMITTED`.

An unexpired idempotency record is not a license to bypass object-level authorization. When retrieving prior results, verify current scope and permissions per contract; never treat client knowledge of a key as proof of access.

## 11. When a Domain Service Needs External Data

The example has the application service load facts and pass them into the domain service to keep decisions easy to test. That is not a ban on domain services having dependencies.

A domain service can depend on an interface representing a domain concept, such as `ExchangeRatePolicy` or `CreditExposure`. Implementations hitting networks or databases live in infrastructure. Consider:

- Which point-in-time snapshot does the decision rely on?
- How are missing or stale facts handled?
- Could a timeout accidentally be treated as approval?
- Will retrying a call duplicate side effects?
- Can the facts be kept consistent with the current transaction?

If a risk-scoring or authority-checking partner fails to respond, never default to “permitted” just to keep the flow moving. You may deny, return a pending state, or route to manual review; any choice needs an explicit business state.

When checks require calling a remote system, holding database locks across network waits increases contention. One option is pre-fetching revisioned/time-bounded facts and verifying binding/version/expiry at command execution. For long-running multi-step workflows, model pending states and appropriate reservation/compensation mechanisms rather than assuming one local transaction spans every system.

Caching decisions per `actorId` alone is usually insufficient. Decisions also depend on tenant, resource, state version, action, amount, policy, and timestamp. Checks evaluated for UI rendering should never be reused unconditionally as write-time authorization decisions.

## 12. Testing the Domain Service Against Invariants

Because the sample domain service performs no I/O, it can be tested with JUnit without booting Spring. The snippet below lives in `ApprovalDomainServiceTest.java`; this is instructional code, not a report of executed tests.

```java
package example.approval.domain;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.Set;

import org.junit.jupiter.api.Test;

import static example.approval.domain.ApprovalDomain.*;
import static example.approval.domain.ApprovalDomain.ApprovalDomainService.APPROVE;
import static org.junit.jupiter.api.Assertions.*;

class ApprovalDomainServiceTest {
    private static final Instant NOW = Instant.parse("2030-01-01T00:00:00Z");
    private final ApprovalDomainService service = new ApprovalDomainService();

    @Test
    void allowsAmountEqualToPerOrderLimit() {
        var order = submittedOrder();
        var authority = authority("approver-1", "tenant-a", "1000.00");

        var event = service.approve(order, authority, NOW);

        assertEquals(OrderState.APPROVED, order.state());
        assertEquals("approver-1", order.approvedBy());
        assertEquals(NOW, order.approvedAt());
        assertEquals("po-01", event.orderId());
        assertEquals("tenant-a", event.tenantId());
    }

    @Test
    void rejectsOtherTenantWithoutChangingOrder() {
        var order = submittedOrder();
        var authority = authority("approver-1", "tenant-b", "1000.00");

        var error = assertThrows(DomainViolation.class,
                () -> service.approve(order, authority, NOW));

        assertEquals(ViolationCode.TENANT_MISMATCH, error.code());
        assertStillSubmitted(order);
    }

    @Test
    void creatorCannotApproveEvenWithSufficientAuthority() {
        var order = submittedOrder();
        var authority = authority("creator-1", "tenant-a", "5000.00");

        var error = assertThrows(DomainViolation.class,
                () -> service.approve(order, authority, NOW));

        assertEquals(ViolationCode.SELF_APPROVAL, error.code());
        assertStillSubmitted(order);
    }

    @Test
    void rejectsAmountAboveLimit() {
        var order = submittedOrder();
        var authority = authority("approver-1", "tenant-a", "999.99");

        var error = assertThrows(DomainViolation.class,
                () -> service.approve(order, authority, NOW));

        assertEquals(ViolationCode.LIMIT_EXCEEDED, error.code());
        assertStillSubmitted(order);
    }

    @Test
    void rejectsAtExactOrderDeadline() {
        var order = submittedOrder();
        var authority = authority("approver-1", "tenant-a", "1000.00");

        var error = assertThrows(DomainViolation.class,
                () -> service.approve(order, authority, NOW.plusSeconds(600)));

        assertEquals(ViolationCode.APPROVAL_WINDOW_CLOSED, error.code());
        assertStillSubmitted(order);
    }

    @Test
    void rejectsRepeatedTransitionAndPreservesFirstApproval() {
        var order = submittedOrder();
        var authority = authority("approver-1", "tenant-a", "1000.00");
        service.approve(order, authority, NOW);

        var error = assertThrows(DomainViolation.class,
                () -> service.approve(order, authority, NOW.plusSeconds(1)));

        assertEquals(ViolationCode.INVALID_STATE, error.code());
        assertEquals(OrderState.APPROVED, order.state());
        assertEquals("approver-1", order.approvedBy());
        assertEquals(NOW, order.approvedAt());
    }

    private static PurchaseOrder submittedOrder() {
        var order = PurchaseOrder.draft(
                "po-01", "tenant-a", "creator-1",
                money("1000.0"), NOW.plusSeconds(600));
        order.submit();
        return order;
    }

    private static ApprovalAuthority authority(
            String actorId, String tenantId, String limit) {
        return new ApprovalAuthority(actorId, tenantId, true,
                Set.of(APPROVE), money(limit), NOW.plusSeconds(3600));
    }

    private static Money money(String amount) {
        return new Money(new BigDecimal(amount), Currency.getInstance("USD"));
    }

    private static void assertStillSubmitted(PurchaseOrder order) {
        assertEquals(OrderState.SUBMITTED, order.state());
        assertNull(order.approvedBy());
        assertNull(order.approvedAt());
    }
}
```

When testing a rejection condition, keep all other conditions valid. For instance, an order-expiration test must use an unexpired authority; if the authority is also expired, the test may stop at a different rule.

Additional scenarios to add include inactive authority, missing capability, exact authority expiration instant, mismatched currency, `DRAFT` order, `CANCELLED` order, and amounts right below/above the limit. Parameterized tests work well for boundary values, or action-sequence generation can confirm no forbidden transition paths exist.

## 13. Integration Testing to Prove Write Paths Are Protected

Unit tests for a domain service only prove rules over passed-in facts. Separate integration tests are needed for assumptions in the application service and adapters:

| Scenario | Evidence to Observe |
|---|---|
| Client adds `actorId`, `tenantId`, `limit`, `status` to request | Privileged fields do not alter identity, authority, or state outside contract |
| Change `orderId` to another tenant's order | Cannot read or modify that order and emits no approval outbox event |
| Authority repository returns mismatched binding data | Handler stops before mutating state |
| Outbox write fails after order save | No approved order is committed on its own |
| Two transactions approve the same order concurrently | Only one transition and matching record/event count after commit |
| Retry after lost response | Follows idempotency contract with no extra business effects |
| Invoked via consumer or batch | Cannot bypass conditions enforced on the API |

For contention tests, prepare a committed fixture and two independent transactions; synchronize via latches/barriers at points matching the locking strategy. Re-read results after both finish in a fresh transaction. Tests using in-memory fake repositories do not prove database locking behavior.

Beyond HTTP responses or exceptions, inspect order state, approver, event/outbox counts, and related monetary data. Logic security cares about what actually happened in the system, not just response payloads.

Domain error codes can map to `403`, `404`, `409`, or other contracts in protocol adapters. For instance, a cross-tenant order may return the same response as a nonexistent order to limit information disclosure. Never couple the domain service directly to `HttpStatus` merely for error-mapping convenience.

## 14. Common Misuses

| Misuse | Consequence | Corrective Direction |
|---|---|---|
| Domain service only calls `repository.save` | Centralizes no domain rules | Identify genuine business decisions or remove unnecessary wrapper |
| Cramming all behavior into one `BusinessService` | Entities degrade to setters; responsibilities obscure | Move local invariants back to aggregates and split by domain concept |
| Accepting `isAdmin`, limits, or `approvedBy` from client | Client supplies grounds to bypass permissions | Resolve facts from trustworthy server-side sources |
| Returning only `boolean allowed` then writing elsewhere | Facts change between check and write | Bind checks to execution boundary and enforce versions/locks |
| Allowing a generic update API to edit `status` | Bypasses the domain service | Use action-specific commands and restrict write paths |
| Storing current actor in a singleton field | One request may use another request's state | Pass facts per invocation; keep dependencies immutable |
| Calling payment gateway directly inside domain service | Hard to roll back and prone to duplicate side effects | Model domain outcomes and reliable delivery boundaries |
| Treating `@Transactional` as locking all read data | Decisions may rest on stale snapshots | Choose isolation/locking/conditional writes matching invariants |
| Retrying after errors with old permit results | Bypasses changed state or updated policy | Reload and re-evaluate inside the fresh attempt |
| Designing domain service as a full-privilege admin API | Batches/consumers become policy bypasses | Define explicit system actors and scopes |

Domain services also cannot fix direct SQL write paths that bypass the model. Audit every writer with database write privileges: applications, jobs, admin scripts, imports, and legacy integrations. Constraints, database permissions, and operational procedures reinforce source-code boundaries.

## 15. When to Use vs. Keep Designs Simple?

Consider a domain service when a business decision combines multiple values or objects with no single natural owner, when the same decision is reused across multiple use cases, or when rules must be tested independently of frameworks and data sources.

Keep behavior inside an entity when it relies solely on that entity's own data and lifecycle. Keep orchestration steps—loading data, invoking the model, saving results, and handling transaction boundaries—in the application service. A simple CRUD use case with few rules does not automatically become safer by adding more layers.

Every domain service does not need its own interface. Interfaces help when modeling a domain port or supporting multiple policy implementations; a small concrete class suffices when there is one decision. Names should reflect domain concepts such as `ApprovalPolicy`, `TransferPolicy`, or `OrderApproval`, rather than a vague utility bag with unclear responsibility.

As rules evolve, revisit aggregate boundaries. If a domain service continually reaches deep into multiple entities and enforces all invariants itself, that may signal the model needs restructuring rather than merely splitting methods.

## 16. Applied Exercises and Self-Evaluation Criteria

Exercises extending the model:

1. Require two independent approvers for orders above a threshold. Specify where approvals are stored, non-duplicate person rules, and completion state.
2. Add a daily budget. Identify the shared reservation/locking data needed so two separate orders cannot jointly exceed the total limit.
3. Allow price changes after submission. Specify whether prior approvals are invalidated or a new order revision is created; test clients replaying commands against old versions.
4. Implement idempotency for the handler, covering same key with different content, same key across tenants, and post-commit retries.
5. Replace the authority snapshot with revisioned data, and specify a policy for permission revocation occurring concurrently with approval.

When completing a design, clearly identify: which fact sources are trustworthy; which invariants the aggregate holds; what the domain service decides; where the application service opens transaction boundaries; how adapters prevent races; and which tests prove rejected requests make no business state changes.
