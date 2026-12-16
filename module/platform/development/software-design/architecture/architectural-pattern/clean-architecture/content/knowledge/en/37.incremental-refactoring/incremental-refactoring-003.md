# Choosing a Representative Use Case and Defining a Completable Small Migration Scope

Refactoring an existing system toward Clean Architecture should start with a concrete business flow that can be tested and deployed independently. A representative use case lets the team validate how boundaries, ports, adapters, and the composition root work on real code. The scope is small enough to finish in one change cycle, yet realistic enough to surface issues around data, transactions, errors, and integrations.

The goal of the first migration is to build a vertical slice: from the request entry point, through the use case and domain, down to the persistence or external service adapter. Once this slice works, the team has an implementation pattern that can be applied to the next use case.

## 1. Choose a Use Case With Value and Controlled Risk

You do not necessarily need to pick the largest or the easiest feature. Choose a flow that matters to users, is invoked frequently enough to validate the architecture, yet can be isolated from parts not ready to migrate.

| Criterion | Evaluation Question |
| --- | --- |
| Business value | Does this flow clearly impact users or business operations? |
| Representativeness | Does it contain a business rule, a query, and a typical infrastructure boundary? |
| Dependency scope | Can involved tables, services, messages, and callers be identified? |
| Testability | Can inputs, outputs, and side effects be reproduced in tests? |
| Operational risk | Can one caller or traffic cohort be switched without double-writing data? |
| Completability | Can the team finish, observe, and roll back within one release cycle? |

A good candidate use case usually has one clear business outcome, few callers, one aggregate or small data group, and known side effects. Avoid starting with multi-step payment flows, large batch jobs, or processes spanning multiple bounded contexts if the team does not yet have ways to control consistency and retries.

For example, in a legacy order management system, you might pick `ApproveOrder`: load the order, check the credit limit, transition status, and save. This flow has a business rule, one repository, and one credit-check port, without forcing you to migrate the entire order module.

## 2. Map the Current Flow Before Modifying Code

Trace a real request from entry point to where data is persisted. Record callers, conditional branches, queries, transactions, events, logs, and possible errors. Do not infer behavior merely from method names; read callers and inspect the current execution path.

```mermaid
flowchart LR
    A[Legacy HTTP Controller] --> B[Legacy OrderService]
    B --> C[OrderDao]
    B --> D[CreditClient]
    B --> E[Database update]
    B --> F[Audit log]
```

List the contracts that must remain intact during the first migration:

- Routes, request/response payloads, and HTTP status codes used by callers.
- State rules, rejection conditions, and critical error messages.
- Records read/written, transactions, and database constraints.
- External service calls, messages, or emitted events.
- Access permissions, audit logs, and operational metrics currently monitored.

This list serves as the baseline for writing characterization tests. If any legacy behavior is unclear or looks wrong, document it and decide separately; do not silently alter business behavior in the same architectural migration.

## 3. Bound a Small Scope and Completion Criteria

For `ApproveOrder`, a completable scope is:

**In scope:**

- One inbound operation `ApproveOrder` and one existing caller.
- Order status validation rule in the domain.
- `OrderRepository` and `CreditPolicyPort` ports.
- Adapters wrapping the existing DAO and credit client.
- Tests for approval success, rejection, and order not found.

**Deferred for later:**

- Create, edit, cancel, and search order use cases.
- Schema redesign or migrating the entire ORM.
- Changing public APIs or altering response formats.
- Migrating the entire audit pipeline, message broker, or other modules.

Write completion criteria before starting. For example: the legacy caller still receives the same contract; the use case runs under unit tests without any framework; the adapter reads/writes the existing database correctly; architectural rules confirm domain/application have no infrastructure dependencies; metrics and logs allow comparing before/after behavior; and there is a way to switch the caller back to the legacy implementation if a bug is found before irreversible effects occur.

Small scope does not mean skipping transactions or security. If the flow writes to multiple places, transaction boundaries and error handling must be clearly defined before shifting traffic.

## 4. Create the Use Case and Ports First, Keep Existing Adapters

There is no need to replace the database or HTTP client immediately. Wrap them behind ports owned by the use case. The example below illustrates the core of `ApproveOrder`:

```java
import java.math.BigDecimal;
import java.util.Optional;

record OrderId(String value) {}
record CustomerId(String value) {}
record Money(BigDecimal amount) {}
record ApproveOrderCommand(OrderId orderId) {}
record ApprovalResult(OrderId orderId, String status) {}

enum OrderStatus { DRAFT, APPROVED }

final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final Money total;
    private OrderStatus status;

    Order(OrderId id, CustomerId customerId, Money total, OrderStatus status) {
        this.id = id;
        this.customerId = customerId;
        this.total = total;
        this.status = status;
    }

    void approve() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Only DRAFT orders can be approved");
        }
        status = OrderStatus.APPROVED;
    }

    OrderId id() { return id; }
    CustomerId customerId() { return customerId; }
    Money total() { return total; }
    OrderStatus status() { return status; }
}

interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}

interface CreditPolicyPort {
    boolean canApprove(CustomerId customerId, Money total);
}

interface ApproveOrderUseCase {
    ApprovalResult execute(ApproveOrderCommand command);
}

final class CreditLimitExceeded extends RuntimeException {}

final class ApproveOrderService implements ApproveOrderUseCase {
    private final OrderRepository orders;
    private final CreditPolicyPort creditPolicy;

    ApproveOrderService(OrderRepository orders, CreditPolicyPort creditPolicy) {
        this.orders = orders;
        this.creditPolicy = creditPolicy;
    }

    public ApprovalResult execute(ApproveOrderCommand command) {
        Order order = orders.findById(command.orderId()).orElseThrow();
        if (!creditPolicy.canApprove(order.customerId(), order.total())) {
            throw new CreditLimitExceeded();
        }
        order.approve();
        orders.save(order);
        return new ApprovalResult(order.id(), order.status().name());
    }
}
```

The `Order` domain protects status rules; the use case orchestrates the repository and credit policy through ports. The core code needs no knowledge of the legacy DAO, HTTP client, Spring, or table names. If the credit check is an internal rule rather than an external service, the `CreditPolicyPort` implementation can use a domain service; the port's location still reflects the use case's needs.

Existing adapters can be wrapped by a mapping layer:

```java
final class LegacyOrderRepositoryAdapter implements OrderRepository {
    private final LegacyOrderDao dao;

    LegacyOrderRepositoryAdapter(LegacyOrderDao dao) { this.dao = dao; }

    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(dao.load(id.value()))
            .map(row -> new Order(
                new OrderId(row.id()),
                new CustomerId(row.customerId()),
                new Money(row.total()),
                OrderStatus.valueOf(row.status())
            ));
    }

    public void save(Order order) {
        dao.updateStatus(order.id().value(), order.status().name());
    }
}
```

Adapters preserve legacy data access while establishing a new boundary. If the legacy DAO also performs auditing or transactions, clearly separate responsibilities or retain them inside the adapter/decorator until tests confirm equivalent behavior.

## 5. Protect Behavior With Test Layers

### Characterization Tests for the Legacy Flow

Before switching callers, capture key cases through the existing API or service: a DRAFT order within credit limit is approved; an over-limit order is rejected; an already approved order cannot be approved again; a missing order returns the contracted error. These tests record observed behavior; they do not claim every legacy behavior is good design.

### Unit Tests for the New Use Case

Use fake ports to verify policies and side effects without needing a database or framework:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class ApproveOrderServiceTest {
    static class FakeOrders implements OrderRepository {
        Order order;
        int saves;

        public Optional<Order> findById(OrderId id) { return Optional.ofNullable(order); }
        public void save(Order order) { this.order = order; saves++; }
    }

    static class FakeCreditPolicy implements CreditPolicyPort {
        boolean allowed;
        int calls;

        public boolean canApprove(CustomerId customerId, Money total) {
            calls++;
            return allowed;
        }
    }

    @Test
    void approves_draft_order_when_credit_policy_allows() {
        var orders = new FakeOrders();
        orders.order = new Order(
            new OrderId("order-1"), new CustomerId("customer-1"),
            new Money(new BigDecimal("100.00")), OrderStatus.DRAFT
        );
        var credit = new FakeCreditPolicy();
        credit.allowed = true;
        var useCase = new ApproveOrderService(orders, credit);

        var result = useCase.execute(new ApproveOrderCommand(orders.order.id()));

        assertEquals("APPROVED", result.status());
        assertEquals(OrderStatus.APPROVED, orders.order.status());
        assertEquals(1, orders.saves);
        assertEquals(1, credit.calls);
    }

    @Test
    void rejected_credit_does_not_save_order() {
        var orders = new FakeOrders();
        orders.order = new Order(
            new OrderId("order-2"), new CustomerId("customer-2"),
            new Money(new BigDecimal("900.00")), OrderStatus.DRAFT
        );
        var credit = new FakeCreditPolicy();
        credit.allowed = false;
        var useCase = new ApproveOrderService(orders, credit);

        assertThrows(CreditLimitExceeded.class,
            () -> useCase.execute(new ApproveOrderCommand(orders.order.id())));

        assertEquals(OrderStatus.DRAFT, orders.order.status());
        assertEquals(0, orders.saves);
    }
}
```

### Integration Tests for Adapters

Test `LegacyOrderRepositoryAdapter` against a test database using the same engine or production-compatible configuration. Verify mapping of status, amount, customer ID, status updates, and transactions. If the adapter calls a real or sandbox credit service, write separate contract/adapter tests to verify timeouts, error codes, and response translation.

### Architecture Tests

Use ArchUnit to ensure domain/application do not depend on legacy or framework packages. Run rules across all bytecode in scope, avoiding scanning only a small module that might let reverse dependencies go undetected.

## 6. Switch One Caller and Observe Outcomes

Once the new tests and adapter tests pass, switch exactly one entry point to the new use case. The composition root constructs `ApproveOrderService`, `LegacyOrderRepositoryAdapter`, and `CreditPolicyAdapter`; the controller only maps the request to a command and output to a response.

If phased rollout is needed, use configuration or a feature flag in the inbound adapter to select one implementation per request. Do not invoke both legacy and new flows in parallel if both can write state, emit events, or call external services. For operations that cannot be safely retried, do not automatically fall back to the legacy flow after the new flow has already produced side effects; use idempotency keys or explicit reconciliation mechanisms.

Monitor success rate, business errors, infrastructure errors, latency, adapter call counts, and data reconciliation results. Compare against the pre-migration baseline. If discrepancies appear, stop expanding traffic and resolve the root cause before migrating the next use case.

## 7. Completion Criteria for a Slice

- One use case and one caller have migrated to the new flow.
- External contracts and business rules align with characterization tests.
- Domain/use case run independently via unit tests and fake ports.
- Adapters are tested with data and technologies matching production.
- The Dependency Rule is verified automatically.
- Transactions, side effects, retries, and idempotency are defined.
- Metrics/logs are in place for observability along with a safe stop or rollback plan.
- Legacy code is no longer used by the migrated caller; it can be removed after confirming no other consumers exist.

After completion, record lessons learned: which boundaries are stable, which adapters remain tied to legacy, which tests are missing, and what next steps can be reused. Repeating use case by use case enables controlled architectural migration, keeps the system running throughout change, and avoids turning a refactoring effort into a full rewrite project.
