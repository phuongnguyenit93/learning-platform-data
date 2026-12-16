# Preserving Compatibility and Managing Coexistence of Legacy and New Code

Refactoring a live system typically spans multiple releases. For a period of time, legacy code and new code coexist: old clients still call old APIs, some instances still run old versions, and the database still has the old schema, while new use cases have already been introduced. Changing contracts or data too early can break parts of the system even when the new code works properly.

The goal of the transition phase is to **preserve contracted behavior for callers, limit the number of data write paths, and be able to observe, halt, or reverse each step**. In Clean Architecture, compatibility facades and adapters sit in the outer rings to translate legacy contracts into new input ports; domain and application continue keeping policies independent of legacy frameworks or schemas.

This lesson belongs to the **Incremental Refactoring** chapter of the Clean Architecture module. It focuses on dimensions of compatibility, facades for legacy callers, adapters for legacy persistence, schema changes via expand–migrate–contract, feature-flag rollouts, contract testing, and safe rollbacks.

## 1. Identify What Must Remain Compatible

"Compatibility" is not merely the API still returning HTTP 200. Before editing, record the contracts callers and downstream systems depend on.

| Scope | What to Preserve or Transition Controlledly | Examples of Breaking Changes |
| --- | --- | --- |
| API/client | URL, method, required fields, status codes, error shape, semantics | Renaming `customerId`, changing 404 to 200 with an empty body |
| Business behavior | Invariants, processing order, idempotency, pricing rules | A retried request creating two orders |
| Database | Columns, data types, constraints, transactions, and existing data | Dropping a column while old instances still write to it |
| Event/message | Event name, schema, key, ordering, and semantics | Old consumers unable to parse a new required field |
| Integration | Authentication, timeouts, retries, callbacks, and rate limits | Provider callback signature no longer matching |
| Operations | Config, secrets, health checks, metrics, and deploy procedures | New release requiring an env var not yet present in production |

Compatibility must be judged from the consumer's perspective. A change that looks minor to a producer can break an old consumer. For instance, adding an optional field to JSON is generally safer than changing the type of an existing field; still, check whether consumers use strict parsers.

### 1.1. Record a Baseline Before Refactoring

Before swapping implementations, collect:

- Actual request/response payloads and error codes used by clients.
- Critical business rules, including awkward behaviors that have effectively become contracts.
- Representative sample data: nulls, legacy values, records missing new fields, and rare states.
- Application versions that may run concurrently during rolling deployments.
- Consumers of events, batch jobs, reports, and external integrations.

Use characterization tests or contract tests to record current behavior. These tests do not assert every legacy behavior is ideal; they help the team distinguish intentional changes from accidental compatibility breaks.

## 2. Preserve Old Contracts With a Compatibility Facade

A facade in the outer ring can continue accepting requests under the old contract and translate them to the new input model. Legacy callers do not need to know the use case was reorganized.

Suppose the old API accepts `LegacyCreateOrderRequest` and returns `LegacyOrderResponse`. The new use case has its own input port:

```java
package com.example.order.application.port.in;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
        String customerId,
        List<String> productIds) {}

public record PlaceOrderResult(UUID orderId, String status) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}
```

In real source code, each public type resides in its corresponding Java file. The compatibility adapter keeps the interface legacy callers already use:

```java
package com.example.order.adapters.compatibility;

public record LegacyCreateOrderRequest(
        String customerCode,
        String[] skuCodes) {}

public record LegacyOrderResponse(
        String orderNumber,
        String state) {}

public interface LegacyOrderApi {
    LegacyOrderResponse create(LegacyCreateOrderRequest request);
}
```

The facade translates the old contract into the new input port:

```java
package com.example.order.adapters.compatibility;

import com.example.order.application.port.in.PlaceOrderCommand;
import com.example.order.application.port.in.PlaceOrderUseCase;

import java.util.Arrays;

public final class LegacyOrderCompatibilityFacade implements LegacyOrderApi {
    private final PlaceOrderUseCase placeOrder;

    public LegacyOrderCompatibilityFacade(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @Override
    public LegacyOrderResponse create(LegacyCreateOrderRequest request) {
        // Request has already passed validation compatible with the legacy API.
        var command = new PlaceOrderCommand(
                request.customerCode(),
                Arrays.asList(request.skuCodes()));

        var result = placeOrder.handle(command);

        return new LegacyOrderResponse(
                result.orderId().toString(),
                result.status());
    }
}
```

The facade is an adapter: it knows both the old contract and the new input port. The use case does not import `LegacyCreateOrderRequest`, does not know old URLs, and does not maintain two API models. Once callers migrate to the new contract, routing through the facade can be retired after an announced deprecation window.

In a real system, the facade must preserve legacy validation, error mapping, and semantics; it must never silently coerce invalid data into valid data. If SKU ordering, null handling, or error representation are part of the contract, test them.

## 3. Use Adapters So New Code Works With Legacy Persistence

You do not have to change the database at the same time as the use case. You can keep the legacy schema and DAO behind a new output port. The adapter maps domain models to legacy data types.

The new domain model enforces invariants independently of the schema:

```java
package com.example.order.domain;

import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record Order(
        UUID id, String customerId, List<String> productIds, Status status) {
    public enum Status {
        PENDING, ACCEPTED, CANCELLED
    }

    public Order {
        Objects.requireNonNull(id);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(status);
        productIds = List.copyOf(productIds);
        if (customerId.isBlank() || productIds.isEmpty()) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }

    public static Order restore(
            UUID id, String customerId, List<String> productIds, Status status) {
        return new Order(id, customerId, productIds, status);
    }
}
```

Port owned by application:

```java
package com.example.order.application.port.out;

import com.example.order.domain.Order;
import java.util.Optional;
import java.util.UUID;

public interface OrderStore {
    void save(Order order);
    Optional<Order> findById(UUID id);
}
```

Legacy DAO and row are existing infrastructure details:

```java
package com.example.order.legacy.persistence;

public interface LegacyOrderDao {
    void insert(LegacyOrderRow row);
    LegacyOrderRow find(String orderNumber);
}

public record LegacyOrderRow(
        String orderNumber,
        String customerCode,
        String itemsCsv,
        String state) {}
```

In source code, `LegacyOrderDao` and `LegacyOrderRow` also live in separate files.

The adapter implements the new port using the legacy DAO:

```java
package com.example.order.adapters.persistence;

import com.example.order.application.port.out.OrderStore;
import com.example.order.domain.Order;
import com.example.order.legacy.persistence.LegacyOrderDao;
import com.example.order.legacy.persistence.LegacyOrderRow;

import java.util.Optional;
import java.util.UUID;

public final class LegacyOrderStoreAdapter implements OrderStore {
    private final LegacyOrderDao dao;

    public LegacyOrderStoreAdapter(LegacyOrderDao dao) {
        this.dao = dao;
    }

    @Override
    public void save(Order order) {
        var row = new LegacyOrderRow(
                order.id().toString(),
                order.customerId(),
                LegacyItemCodec.encode(order.productIds()),
                order.status().name());
        dao.insert(row);
    }

    @Override
    public Optional<Order> findById(UUID id) {
        var row = dao.find(id.toString());
        if (row == null) {
            return Optional.empty();
        }

        return Optional.of(Order.restore(
                UUID.fromString(row.orderNumber()),
                row.customerCode(),
                LegacyItemCodec.decode(row.itemsCsv()),
                Order.Status.valueOf(row.state())));
    }
}
```

`LegacyItemCodec` represents a legacy format converter. Do not casually use `String.join` and `split` if SKUs can contain delimiters, escapes, or Unicode characters. `Order.restore` must check invariants and handle legacy statuses that no longer exist in the new domain via an explicit mapping/exception policy.

The composition root injects `LegacyOrderStoreAdapter` into the use case. Later, when the new schema is ready, it can be swapped for `SqlOrderStoreAdapter` without changing the port or policies as long as `OrderStore` semantics are preserved.

## 4. Do Not Change API, Domain, and Database in the Same Step

When multiple boundaries change simultaneously, failures are hard to localize and rollbacks become harder. Split the migration into small slices:

1. Add new input/output ports and test policies.
2. Create a facade preserving the old API.
3. Create an adapter using legacy persistence.
4. Wire the new use case in the composition root, routing only a small cohort.
5. Monitor results, compare behavior, and expand traffic.
6. Migrate schema/database in a separate phase if truly needed.
7. Remove old facades/adapters only after no callers or data depend on them.

This applies the Strangler Fig pattern: the new system gradually takes over responsibilities across a routing boundary while the legacy system keeps serving unmigrated functionality. You do not need to replace the entire system in a single deployment.

## 5. Evolve Databases With Expand–Migrate–Contract

Schemas are typically shared by multiple application versions during rolling deployments. Therefore, migrations must remain backward-compatible while old versions are still running.

### 5.1. Expand: Extend the Schema Compatibly

For example, to replace `customer_code` with `customer_id`:

```sql
ALTER TABLE orders
    ADD COLUMN customer_id VARCHAR(64) NULL;
```

Add a nullable column or compatible default so old versions can still insert/update. Do not drop `customer_code` yet, and do not add a `NOT NULL` constraint on the new column before legacy data is backfilled.

The SQL statements below use PostgreSQL syntax for illustration; check the SQL dialect and lock behavior of your operational database.

### 5.2. Migrate: Move Data and Applications

- Backfill `customer_id` from `customer_code` in bounded batches.
- Design the job to be idempotent: re-running must not corrupt already-migrated rows.
- Record checkpoints and counts of succeeded/failed rows.
- Reconcile counts, nulls, duplicates, and unmappable cases.
- Switch readers/writers to the new column only after legacy writers have been handled.

A conditional backfill statement updates only unmigrated records:

```sql
UPDATE orders
SET customer_id = customer_code
WHERE customer_id IS NULL
  AND customer_code IS NOT NULL;
```

For large tables, chunk by primary key ranges or bounded batches to control locking and transaction duration. Use a reconciliation query to find missing records:

```sql
SELECT COUNT(*)
FROM orders
WHERE customer_code IS NOT NULL
  AND customer_id IS NULL;
```

While old and new apps coexist, know which versions still write to the old schema. If the old app does not know about the new column, it may create rows with `customer_id` still null. You can keep a compatibility adapter writing to the old schema during this phase, use controlled triggers/CDC, or wait until old writers are drained before switching the source of truth. Never assume a one-time backfill suffices if old writers keep creating or updating records.

### 5.3. Contract: Remove Old Structures Last

Drop the old column only when:

- No instances, batch jobs, or consumers read/write that column.
- Backfill and reconciliation meet defined criteria.
- New readers/writers have run stably through an observation window.
- A data recovery or forward-fix plan exists if the migration cannot be rolled back directly.

Example contract migration:

```sql
ALTER TABLE orders
    ALTER COLUMN customer_id SET NOT NULL;

ALTER TABLE orders
    DROP COLUMN customer_code;
```

This is the final step—never run it in the same initial release that adds the column. Specific constraints and syntax depend on the database; evaluate locks, migration duration, and production impact before applying.

### 5.4. Avoid Dual Writes Without a Consistency Mechanism

Writing simultaneously to two databases or tables via two independent calls can leave one succeeding while the other fails. If you must emit events or synchronize two systems, use a transactional outbox/CDC, idempotent consumers, retries, and reconciliation. If you only need to swap adapters, prefer a single authoritative write source in each phase.

## 6. Roll Out New Code With Feature Flags and Cohorts

Feature flags enable the new use case by tenant, user cohort, or traffic percentage. Flags should be evaluated at the boundary; domain must not read flags or environment variables directly.

Example router selecting exactly one implementation per request:

```java
package com.example.order.application.port.in;

public record OrderReceipt(java.util.UUID orderId, String status) {}
```

```java
package com.example.order.application.port.in;

public interface OrderFlow {
    OrderReceipt place(PlaceOrderCommand command);
}
```

`OrderFlow` and `OrderReceipt` belong to the application input contract. `OrderRolloutPolicy` and `OrderFlowRouter` are types in the routing adapter. Each public type lives in its own file. The policy only decides the cohort; it must not invoke both implementations:

```java
package com.example.order.adapters.routing;

@FunctionalInterface
public interface OrderRolloutPolicy {
    boolean useNewFlow(String customerId);
}
```

```java
package com.example.order.adapters.routing;

import com.example.order.application.port.in.OrderFlow;
import com.example.order.application.port.in.OrderReceipt;
import com.example.order.application.port.in.PlaceOrderCommand;

public final class OrderFlowRouter implements OrderFlow {
    private final OrderFlow legacyFlow;
    private final OrderFlow newFlow;
    private final OrderRolloutPolicy rollout;

    public OrderFlowRouter(
            OrderFlow legacyFlow,
            OrderFlow newFlow,
            OrderRolloutPolicy rollout) {
        this.legacyFlow = legacyFlow;
        this.newFlow = newFlow;
        this.rollout = rollout;
    }

    @Override
    public OrderReceipt place(PlaceOrderCommand command) {
        if (rollout.useNewFlow(command.customerId())) {
            return newFlow.place(command);
        }
        return legacyFlow.place(command);
    }
}
```

The legacy flow and new flow implement the same input port. The router picks one flow per request and records the cohort for comparison.

The rollout policy should be sticky for the same customer/aggregate throughout a phase; avoid routing subsequent requests for the same order to a different implementation when state is managed in one place.

Feature flags must have an owner, a review/removal date, and a safe default. When errors occur, disabling the flag can return traffic to the old flow if data and side effects remain compatible. A flag does not automatically roll back database migrations or undo committed transactions.

## 7. Shadow Reads, Side Effects, and the Single-Writer Rule

### 7.1. Use Shadow Reads Only for Safe Read Paths

You can send the same query to both old and new systems, return the old result to the user, and compare the new result in shadow mode. Emit metrics on mismatches without letting the shadow response affect the user request.

Never apply this blindly to commands. Calling two write paths can create two orders, send two emails, or charge twice.

### 7.2. Keep a Single Authoritative Writer

In each phase, clearly designate which implementation is the authoritative writer for each aggregate/dataset. If the new flow is just a facade over the legacy DAO, both old and new callers still write through one persistence path. When moving to a new store, perform a controlled cutover and ensure old writers have stopped or a well-designed synchronization mechanism is active.

### 7.3. Side Effects Should Be Idempotent

If a use case emits an event after saving an order, write the event to an outbox in the same transaction as the order data. Publishers may retry; consumers must handle duplicates safely using event IDs or idempotency keys. This allows redeploying or switching adapters without generating duplicate side effects.

## 8. Testing Compatibility Facades and Adapters

Tests must protect old contracts, mappings between models and persistence, and semantics that both old and new implementations must uphold.

### 8.1. Testing That the Facade Preserves the Old Contract

```java
package com.example.order.adapters.compatibility;

import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.order.application.port.in.PlaceOrderResult;
import com.example.order.application.port.in.PlaceOrderUseCase;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class LegacyOrderCompatibilityFacadeTest {
    @Test
    void mapsLegacyRequestAndPreservesLegacyResponseShape() {
        var expectedId = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        PlaceOrderUseCase useCase = command -> {
            assertEquals("customer-7", command.customerId());
            assertEquals(List.of("sku-1", "sku-2"), command.productIds());
            return new PlaceOrderResult(expectedId, "ACCEPTED");
        };

        LegacyOrderApi facade =
                new LegacyOrderCompatibilityFacade(useCase);

        var response = facade.create(
                new LegacyCreateOrderRequest(
                        "customer-7", new String[]{"sku-1", "sku-2"}));

        assertEquals(expectedId.toString(), response.orderNumber());
        assertEquals("ACCEPTED", response.state());
    }
}
```

This test verifies the old request maps to the new command and the response keeps old fields/semantics. In your API contract test suite, also cover status codes, validation errors, serialization, and headers relied on by clients.

### 8.2. Testing the Adapter With the Legacy DAO

```java
package com.example.order.adapters.persistence;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import com.example.order.domain.Order;
import com.example.order.legacy.persistence.LegacyOrderDao;
import com.example.order.legacy.persistence.LegacyOrderRow;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class LegacyOrderStoreAdapterTest {
    @Test
    void mapsDomainOrderToLegacyRow() {
        var dao = mock(LegacyOrderDao.class);
        var adapter = new LegacyOrderStoreAdapter(dao);
        var id = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        var order = Order.restore(
                id, "customer-7", List.of("sku-1"), Order.Status.PENDING);

        adapter.save(order);

        var captor = ArgumentCaptor.forClass(LegacyOrderRow.class);
        verify(dao).insert(captor.capture());
        assertEquals(id.toString(), captor.getValue().orderNumber());
        assertEquals("customer-7", captor.getValue().customerCode());
        assertEquals("sku-1", captor.getValue().itemsCsv());
    }

    @Test
    void restoresDomainOrderFromLegacyRow() {
        var dao = mock(LegacyOrderDao.class);
        var id = UUID.fromString(
                "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
        when(dao.find(id.toString())).thenReturn(
                new LegacyOrderRow(
                        id.toString(), "customer-7", "sku-1", "PENDING"));
        var adapter = new LegacyOrderStoreAdapter(dao);

        var restored = adapter.findById(id).orElseThrow();

        assertEquals(id, restored.id());
        assertEquals("customer-7", restored.customerId());
        assertEquals(List.of("sku-1"), restored.productIds());
    }
}
```

Beyond mapping, adapter integration tests must verify real legacy data: nulls, legacy statuses, empty list strings, encoding, and transactions. Mock-based unit tests do not prove SQL or schema behavior.

### 8.3. Testing That the Router Invokes Only One Flow

```java
package com.example.order.adapters.routing;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.order.application.port.in.PlaceOrderCommand;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderFlowRouterTest {
    @Test
    void routesRequestToNewFlowWhenCohortIsEnabled() {
        var legacy = mock(OrderFlow.class);
        var modern = mock(OrderFlow.class);
        OrderRolloutPolicy rollout = customerId -> true;
        var router = new OrderFlowRouter(legacy, modern, rollout);
        var command = new PlaceOrderCommand("customer-7", List.of("sku-1"));

        router.place(command);

        verify(modern).place(command);
        verifyNoInteractions(legacy);
    }

    @Test
    void routesRequestToLegacyFlowWhenCohortIsDisabled() {
        var legacy = mock(OrderFlow.class);
        var modern = mock(OrderFlow.class);
        OrderRolloutPolicy rollout = customerId -> false;
        var router = new OrderFlowRouter(legacy, modern, rollout);
        var command = new PlaceOrderCommand("customer-7", List.of("sku-1"));

        router.place(command);

        verify(legacy).place(command);
        verifyNoInteractions(modern);
    }
}
```

Add tests for the old cohort, default flag value when config fails to load, and cohort stickiness. Never allow both flows to run for a single command.

### 8.4. Contract Tests Across Implementations

If legacy and new adapters both implement the same port, run the identical contract test suite against both implementations. Verify save/find, not found, idempotency, ordering, and transaction semantics. Contract tests catch behavioral discrepancies before shifting traffic.

## 9. Monitor the Transition and Set Stop Conditions

Do not ramp traffic merely because a deployment succeeded. Monitor by flow/version/cohort:

- Error rate and timeout rate.
- Latency p50/p95/p99.
- Request volume through the old facade vs. new use case.
- Mismatch rate across shadow reads.
- Unbackfilled record count, mapping errors, and reconciliation mismatches.
- Event outbox backlog, retries, and duplicates.
- Business outcome rates: orders created, payments succeeded, terminal states.

Set stop thresholds upfront—for instance, if error rate or p95 exceeds baseline beyond tolerance, mismatches spike, or data fails to reconcile. When a threshold is breached, halt cohort expansion, turn off the flag if the old path is still safe, investigate, and fix before resuming.

Logs should include a correlation ID and version/route label to trace a request across facade, use case, and adapter. Never log personal or sensitive data solely to debug a migration.

## 10. Rollback and Points of No Return

Safe rollback depends on whether prior steps maintained compatibility.

- Before changing writer/schema: you can typically disable the feature flag and route back to the old flow.
- After the new flow writes data the old flow cannot understand: compatibility mapping or a forward-fix is needed; never assume toggling the flag off suffices.
- After backfill: you can keep both columns to observe and repair data before contracting.
- After dropping old columns/tables: rolling back the application may no longer be viable if the old version needs the deleted schema.

Therefore, defer destructive migrations until old callers/writers are gone. Prepare backups/restores or forward migrations for irreversible changes. A rollback plan must specify which data was written, which flow can read that data, and whether recovery actions lose recent updates.

## 11. Staged Migration Process

| Phase | Actions | Gate to Advance |
| --- | --- | --- |
| 1. Baseline | Record contracts, characterization tests, metrics, and sample data | Legacy behavior is reproducible |
| 2. Boundary | Add input/output ports, facade, and legacy adapter | New use case runs on legacy path |
| 3. Canary | Enable flag for a small cohort, single writer only | Error/latency/business metrics within thresholds |
| 4. Expand/migrate | Add compatible schema, backfill, and reconcile | Old/new readers and writers are clearly understood |
| 5. Cutover | Switch writers/readers per plan, ramp traffic | Zero mismatches and old writers drained |
| 6. Contract | Remove old facade/schema after waiting period | Zero old consumers; rollback window elapsed |

Each phase need not be a separate release, yet each step needs completion criteria and a way back. If a step fails its gate, hold traffic at the current cohort rather than expanding further.

## 12. Practice Exercises

**Exercise A — Compatibility facade:** A legacy client sends `customerCode` and expects `orderNumber`; the new API uses `customerId` and `orderId`. Design a facade translating requests/responses and write tests preserving status/error contracts.

**Exercise B — Legacy persistence adapter:** A legacy DAO stores a list of SKUs in a CSV column. Write an adapter converting the domain collection to the legacy row and restoring it back; explicitly handle empty strings, delimiters, and corrupt data.

**Exercise C — Expand–migrate–contract:** Rename `customer_code` to `customer_id`. Write the migration adding the new column, an idempotent backfill plan, reconciliation queries, and conditions for dropping the old column.

**Exercise D — Feature flag:** Write a router selecting legacy/new flow by tenant. Write tests verifying each request calls only one flow and the same tenant stays in a stable cohort.

**Exercise E — Dual-write risk:** Describe a scenario where database A commits while database B times out. Propose outbox/CDC, idempotency, and reconciliation; state the authoritative data source in each phase.

**Exercise F — Rollback:** The new flow wrote a new status that the old flow does not understand. Explain why turning off the flag is insufficient and lay out a forward-fix or compatibility-mapping plan.

### Self-Check Questions

1. Which kinds of contracts should be verified before refactoring?
2. Which layer does a compatibility facade belong to, and whom does it protect?
3. Why should a new use case not know legacy DTOs or DAOs?
4. How does a legacy persistence adapter defer database changes?
5. How do expand, migrate, and contract differ?
6. Why can an old writer leave the new column missing data after a backfill?
7. When are triggers/CDC or an outbox needed for synchronization?
8. Why is dual-writing via two independent calls dangerous?
9. Where should feature flags live and what lifecycle do they need?
10. Which queries suit shadow reads, and why shouldn't they be used for commands?
11. How do you ensure an aggregate has a single authoritative writer?
12. Which tests protect facades, adapters, and rollout routers?
13. Which metrics indicate traffic can be safely increased?
14. When is turning off a flag no longer sufficient to roll back?
15. Which conditions must be met before deleting an old API or schema?

## 13. Conclusion

**Preserving compatibility and managing coexistence of legacy and new code** requires holding contracts at boundaries, translating legacy requests via compatibility facades, and letting new adapters work with legacy persistence while policies move into domain/application. Evolving schemas via expand–migrate–contract, rolling out by cohort, and maintaining a single authoritative writer reduce risk during the transition.

Every step needs contract, mapping, and routing tests; monitoring of errors, latency, mismatches, and unmigrated data; and pre-defined stop and rollback conditions. Only remove old APIs, adapters, or schemas once no consumers/writers depend on them and data has been reconciled. This approach lets the system evolve piece by piece while keeping service stable throughout.
