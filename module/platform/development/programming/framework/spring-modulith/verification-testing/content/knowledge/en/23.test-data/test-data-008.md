# Test Data for Rollback and Retry

> **Chapter:** Test data  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — hone skills for verifying Spring Modulith architectural boundaries with `ApplicationModules` and module dependency rules; practice `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent illegal dependencies and regressions.

## 1. Why Do Rollback and Retry Require Test Data with History?

The `orders` module receives an order placement request. Inside one transaction, it inserts the order and inserts an `OrderPlaced` event into an outbox. If the outbox insert fails, the valid state is **neither the order nor the outbox record is committed**. Once the transient failure clears, a retry can create **one** order and **one** outbox record.

However, when the order already committed and the response was lost, a client retrying the same command can create duplicate effects if idempotency is missing. At the event layer, when the broker delivers the same `OrderPlaced` twice, the `billing` consumer must also avoid recording two charges.

All three scenarios mention "retry", yet their test data differs:

- **Rollback of an in-flight attempt:** verify zero partial state committed.
- **Retry of a command:** distinguish an uncommitted attempt from an already-committed request whose response was lost.
- **Redelivery of an event:** preserve the same `eventId` and payload, verifying the consumer applies side effects per deduplication policy.

A test that merely calls a service twice and asserts "does not throw" is weak. You must explicitly specify **initial state**, **fault point**, **state after rollback**, **identifiers preserved across retries**, and **final side-effect counts**.

### Learning Objectives

After this lesson, you will be able to:

1. Build a `Given–When–Then` matrix covering rollback, successful retry, retry exhaustion, and event redelivery.
2. Create fixtures with clear semantics for `orderId`, `requestId`/`idempotencyKey`, `eventId`, outbox, and receipts.
3. Verify atomic rollback of **two writes within one transaction** using database integration tests rather than merely asserting an exception.
4. Use deterministic fault injection so one attempt FAILS and the next PASSES without relying on real networks or `Thread.sleep`.
5. Distinguish retry after rollback from retry after an **already-committed** command.
6. Design consumer receipts + side effects inside the same transaction, testing duplicates and crash recovery.
7. Combine `@ApplicationModuleTest`, `PublishedEvents`, `ApplicationModules.verify()`, and CI quality gates at the right scope.

## 2. Distinguish Failure Boundaries Before Preparing Data

| Scenario | Boundary | IDs kept vs. changed | Evidence to assert |
| --- | --- | --- | --- |
| DB rollback | Writes inside **one transaction** | Keep attempt identity for lookup | Zero partial rows after failure |
| Retry after rollback | One logical command, new transaction | Keep `orderId`/`requestId`; uncommitted event ID may be re-minted | Exactly one order/outbox after retry |
| Retry after commit | Same command already succeeded, response lost | Same idempotency key and payload | No second order/event created |
| Outbox relay retry | Same **already-persisted** event | **Same `eventId` and semantic payload** | Relay does not turn it into a new event |
| Consumer redelivery | One logical event delivered multiple times | Same `eventId` per consumer scope | One committed business effect |
| Listener rollback | Receipt and business effect | Retry **same event ID** | Receipt is not committed ahead of effect |
| Retry exhaustion | Persistent failure | Keep identity per contract | Terminal outcome; no partial commit |

### 2.1. Which Errors Should and Should Not Be Retried?

| Error type | Policy to consider | Reason |
| --- | --- | --- |
| Deadlock, serialization conflict, genuine transient connection drop | **Bounded** retry if operation is safe | External conditions can clear |
| Timeout, unknown whether prior attempt committed | Requires idempotency/reconciliation before safe retry | Cannot assume rollback |
| Quantity = 0, blank SKU | Do not auto-retry | Same invalid input stays invalid |
| Permanent unique/foreign-key conflict | Handle per contract; no blind retry | Retrying does not resolve data conflicts |
| Malformed event schema or corrupt payload | Reject/quarantine/dead-letter per policy | Avoid poison-message loops |
| Transient listener network failure | Retry with timeout/backoff per infrastructure | Must guard against duplicate side effects |

Spring's `@Transactional` only protects operations joining the transaction when calls **go through a Spring proxy or matching transaction mechanism**. A test that instantiates a `@Transactional` service with `new` and calls its method does not prove DB rollback. A test that throws outside the service also fails to prove the service's own transaction works.

## 3. Before-and-After Test Data Matrix

| ID | Minimal Given | Fault / When | Then |
| --- | --- | --- | --- |
| R-01 | `O1` does not exist | Order insert fails | Neither `O1` nor outbox exists |
| R-02 | `O2` does not exist | Failure after order insert, before outbox | `O2` rolls back; 0 outbox |
| R-03 | Outbox already holds `E_USED` from another order | Insert order `O3`, then outbox colliding on `E_USED` | `O3` rolls back; prior event unchanged |
| R-04 | `O4` absent; fault triggers on attempt 1 only | Attempt 1 FAILS, attempt 2 PASSES | 1 order, 1 outbox for `O4` |
| R-05 | `K5`/payload already committed | Client retries `K5` with identical payload | No new effect; returns prior outcome |
| R-06 | `K5` tied to payload `P1` | Send `K5` with `P2 != P1` | Conflict; never silently reuse old outcome |
| R-07 | Event `E7` already processed, receipt exists | Broker redelivers `E7` | 1 receipt, 1 effect |
| R-08 | Receipt `E8` absent | Fault after receipt insert, before effect commit | Receipt/effect both roll back; retry succeeds |
| R-09 | One event `E9` | Two consumers receive concurrently | Unique + transaction keeps single effect |
| R-10 | Persistent fault | Max attempts reached | Terminal failure; no partial commit |

Each scenario should have **one primary fault point** and its own owned dataset rather than packing R-01 through R-10 into a single hard-to-diagnose integration test.

### 3.1. Three States of R-04

```text
Before attempt 1:
  customer_orders[O4] = absent
  order_outbox[orderId=O4] = empty

After attempt 1 FAILS and rolls back:
  customer_orders[O4] = absent
  order_outbox[orderId=O4] = empty

After attempt 2 COMMITS:
  customer_orders[O4] = one placed order
  order_outbox[orderId=O4] = exactly one OrderPlaced
```

```mermaid
flowchart TD
    G["Given: O4 absent"] --> T1["Attempt 1: BEGIN"]
    T1 --> W1["Insert order O4"]
    W1 --> X["Fault"]
    X --> RB["ROLLBACK"]
    RB --> CHECK["Assert: 0 orders + 0 outbox"]
    CHECK --> T2["Attempt 2: BEGIN new transaction"]
    T2 --> W2["Insert order + outbox"]
    W2 --> CM["COMMIT"]
    CM --> LAST["Assert: 1 order + 1 outbox"]
```

If a test checks only that the second attempt PASSES without inspecting state right **after rollback**, a partial row from the first attempt can slip by or cause duplicates in other scenarios.

## 4. The Identifier Triad: Request, Aggregate, Event

- `orderId`: identity of `Order`; a logical order-placement command should use an ID per the business contract.
- `requestId`: identifier of a logical request; becomes an **idempotency key** only when backed by durable storage, a unique constraint, and matching contract.
- `eventId`: identity of **one business event occurrence**. A committed event must retain its `eventId` when relayed again.

| Two operations | `orderId` | `requestId` | `eventId` |
| --- | --- | --- | --- |
| Attempt rolls back, then retry same command | Keep | Keep | May be newly minted if first attempt's event **never committed/escaped** |
| Client retries after command already committed | Keep per contract | Keep | Never mint a new logical event |
| Relay redelivers outbox event | Keep | Keep | **Keep** |
| Create a brand-new order | New ID | New key | New ID |
| `OrderCancelled` event for the same order | Keep | Per business flow | **New ID** |

**Critical mistake:** a redelivery test calling `UUID.randomUUID()` each time it builds an event simulates **two distinct logical events**, not one event delivered twice.

## 5. Sample Application and Module Scope

Suppose a Spring Boot application at `com.example.shop`:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── orders/
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   ├── EventIdGenerator.java
│   ├── OrderPlacementService.java
│   └── OrdersRuntimeConfig.java
├── inventory/
│   ├── StockQuery.java
│   └── internal/StockJpaRepository.java
└── billing/
    ├── BillingOrderListener.java
    └── internal/BillingJdbcRepository.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── orders/
│   ├── FailOnceEventIds.java
│   ├── RollbackRetryIntegrationTest.java
│   └── OrderEventModuleTest.java
└── billing/
    └── BillingRedeliveryIntegrationTest.java
```

Under Spring Modulith's default module detection, `orders`, `inventory`, and `billing` are direct application modules under the root package. `orders` owns orders and outbox; `inventory` owns stock data; `billing` owns receipts and ledger entries. `orders` should use the `inventory.StockQuery` API rather than importing `inventory.internal.StockJpaRepository` to prepare fixtures.

**Scope of the example:** the classes and tables below only illustrate techniques — they are neither mandatory structures nor schemas auto-generated by Spring Modulith. If your project uses Spring Modulith's Event Publication Registry, an outbox framework, or an event store, test that exact mechanism instead of building a second outbox just to mirror this lesson.

### 5.1. Public API of `inventory`

```java
package com.example.shop.inventory;

public interface StockQuery {
    boolean available(String sku, int quantity);
}
```

`StockQuery` is a query, **not** a reservation operation. When testing real concurrency/overselling, write integration tests against `inventory`'s reservation transactions; a fake always returning `true` never proves stock integrity.

### 5.2. Command and Event in `orders`

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, UUID requestId, String sku, int quantity
) {}
```

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID requestId,
        String sku,
        int quantity,
        Instant occurredAt
) {}
```

The event record illustrates identity/payload. The normal flow validates before building the event; consumers receiving untrusted payloads need validation per their own contract.

### 5.3. Injectable Event ID Generator

```java
package com.example.shop.orders;

import java.util.UUID;

@FunctionalInterface
interface EventIdGenerator {
    UUID nextEventId();
}
```

An injectable generator lets tests assign predictable event IDs and inject a fault right after inserting the order. Production generators mint new IDs only for **new logical events**; relaying a committed event reuses the ID stored in the persisted record.

## 6. Minimal Database Schema to Test Two-Table Rollback

PostgreSQL example created via migrations in the test database:

```sql
CREATE TABLE customer_orders (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    placed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES customer_orders(id),
    request_id UUID NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ NULL
);
```

Both tables belong to the **`orders` module** and share **the same `DataSource`/transaction manager**. If an order insert commits without the outbox row committing, the system risks an "order placed with no durable event".

| Outbox state | Meaning |
| --- | --- |
| No row | Never written or transaction rolled back |
| Row present, `published_at = NULL` | Event committed; relay may need to deliver it |
| Row present, `published_at != NULL` | Marked sent per relay contract; does not prove consumer committed |
| Redelivering that row | Still carries **the same `event_id` and payload** |

Never equate "outbox marked delivered" with "every listener finished processing". A relay can send a message and crash before updating the timestamp, needing to re-send that same event afterward.

## 7. Service with Real Transactions in `orders`

`src/main/java/com/example/shop/orders/OrderPlacementService.java`:

```java
package com.example.shop.orders;

import java.sql.Timestamp;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.shop.inventory.StockQuery;

@Service
public class OrderPlacementService {

    private final JdbcTemplate jdbc;
    private final StockQuery stock;
    private final EventIdGenerator eventIds;
    private final Clock clock;

    public OrderPlacementService(JdbcTemplate jdbc, StockQuery stock,
                                 EventIdGenerator eventIds, Clock clock) {
        this.jdbc = jdbc;
        this.stock = stock;
        this.eventIds = eventIds;
        this.clock = clock;
    }

    @Transactional
    public OrderPlaced place(PlaceOrderCommand command) {
        if (command == null
                || command.orderId() == null
                || command.requestId() == null
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid command");
        }

        if (!stock.available(command.sku(), command.quantity())) {
            throw new IllegalStateException("Out of stock");
        }

        Instant at = clock.instant();
        jdbc.update(
            "INSERT INTO customer_orders "
                + "(id, request_id, sku, quantity, placed_at) "
                + "VALUES (?, ?, ?, ?, ?)",
            command.orderId(), command.requestId(), command.sku(),
            command.quantity(), Timestamp.from(at)
        );

        // After order insert: failing here must roll back the order row too.
        UUID eventId = eventIds.nextEventId();
        OrderPlaced event = new OrderPlaced(
            eventId, command.orderId(), command.requestId(),
            command.sku(), command.quantity(), at
        );

        jdbc.update(
            "INSERT INTO order_outbox "
                + "(event_id, order_id, request_id, sku, quantity, occurred_at) "
                + "VALUES (?, ?, ?, ?, ?, ?)",
            event.eventId(), event.orderId(), event.requestId(),
            event.sku(), event.quantity(), Timestamp.from(event.occurredAt())
        );
        return event;
    }
}
```

If `nextEventId()` or the outbox insert throws an unchecked exception, the Spring-managed transaction of `place()` must roll back **the order insert as well** when both JDBC operations share the transaction. This demo focuses on **atomic rollback** — production code does not have to inline SQL inside the service; repositories/outbox writers can be extracted and still participate in the same transaction.

### 7.1. Runtime Configuration

```java
package com.example.shop.orders;

import java.time.Clock;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OrdersRuntimeConfig {

    @Bean
    EventIdGenerator eventIdGenerator() {
        return UUID::randomUUID;
    }

    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

### 7.2. Limitations of This Sample Service

- `request_id` has no unique constraint yet and **does not provide idempotency on its own**.
- No relay/broker, retry/backoff policy, or publication registry yet.
- No stock reservation or concurrency protection yet.
- `@Transactional` never rolls back an HTTP call/payment gateway outside the database.

Consequently, the upcoming test proves order/outbox rollback when a service call fails and can be retried after rollback; it does **not** yet prove post-commit command retries or system-wide delivery guarantees.

## 8. Fault Injection: Fail Exactly on the First Attempt Without Dropping Real Networks

`src/test/java/com/example/shop/orders/FailOnceEventIds.java`:

```java
package com.example.shop.orders;

import java.util.UUID;
import java.util.concurrent.atomic.AtomicBoolean;
import org.springframework.dao.TransientDataAccessResourceException;

final class FailOnceEventIds implements EventIdGenerator {

    private final AtomicBoolean failNext = new AtomicBoolean(true);
    private volatile UUID nextId;

    void startScenario(UUID eventIdAfterRetry) {
        nextId = eventIdAfterRetry;
        failNext.set(true);
    }

    @Override
    public UUID nextEventId() {
        if (failNext.compareAndSet(true, false)) {
            throw new TransientDataAccessResourceException(
                "Simulated transient fault after order insert"
            );
        }
        return nextId;
    }
}
```

This is a test double injecting a fault at **one known point** after the order insert. It does not simulate full network/driver failures or turn every `TransientDataAccessResourceException` into an unconditionally safe retry. Tests must reset `startScenario(...)` and never share this stateful bean across parallel tests; the example below has only a single test method using this stateful bean.

## 9. Integration Test: One Transaction Rolls Back, the Next Commits

To test `@Transactional`, invoke the Spring-managed service through its proxy with a real transaction manager and real database. `src/test/java/com/example/shop/orders/RollbackRetryIntegrationTest.java`:

```java
package com.example.shop.orders;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.dao.TransientDataAccessResourceException;
import org.springframework.jdbc.core.JdbcTemplate;
import com.example.shop.inventory.StockQuery;

@SpringBootTest
@Import(RollbackRetryIntegrationTest.ScenarioConfig.class)
class RollbackRetryIntegrationTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class ScenarioConfig {

        @Bean
        @Primary
        FailOnceEventIds failOnceEventIds() {
            return new FailOnceEventIds();
        }

        @Bean
        @Primary
        StockQuery availableStock() {
            return (sku, quantity) -> true;
        }

        @Bean
        @Primary
        Clock testClock() {
            return Clock.fixed(
                Instant.parse("2026-01-01T09:00:00Z"),
                ZoneOffset.UTC
            );
        }
    }

    @Autowired OrderPlacementService service;
    @Autowired FailOnceEventIds ids;
    @Autowired JdbcTemplate jdbc;

    private int orderCount(UUID orderId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM customer_orders WHERE id = ?",
            Integer.class, orderId);
    }

    private int outboxCount(UUID orderId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM order_outbox WHERE order_id = ?",
            Integer.class, orderId);
    }

    @Test
    void rollbackThenRetryCommitsExactlyOneOrderAndOutbox() {
        UUID orderId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        ids.startScenario(eventId);
        PlaceOrderCommand command =
            new PlaceOrderCommand(orderId, requestId, "SKU-001", 2);

        try {
            assertEquals(0, orderCount(orderId));
            assertEquals(0, outboxCount(orderId));

            assertThrows(TransientDataAccessResourceException.class,
                () -> service.place(command));

            // After the Spring service transaction rolled back.
            assertEquals(0, orderCount(orderId));
            assertEquals(0, outboxCount(orderId));

            // NEW invocation through proxy: fresh transaction.
            OrderPlaced result = service.place(command);
            assertEquals(orderId, result.orderId());
            assertEquals(requestId, result.requestId());
            assertEquals(eventId, result.eventId());
            assertEquals(1, orderCount(orderId));
            assertEquals(1, outboxCount(orderId));
        } finally {
            jdbc.update(
                "DELETE FROM order_outbox WHERE order_id = ?", orderId);
            jdbc.update(
                "DELETE FROM customer_orders WHERE id = ?", orderId);
        }
    }
}
```

### 9.1. Conditions for This Test to Be Meaningful

- The project has a `DataSource`, JDBC, a Spring-managed transaction manager, migrations, and a DB supporting the schema.
- The service is invoked **through its Spring proxy**, never constructed manually with `new`.
- **Do not put `@Transactional` on the test method** in this example: the two service calls need separate transactions to observe rollback vs. commit.
- Writes share the same `DataSource`/transaction manager; unchecked exceptions trigger rollback per Spring's default rules.
- The fake event ID generator is used only for this scenario; do not run parallel tests sharing this mutable bean.
- The test method must be discovered by the runner. Names ending in `*IntegrationTest` are usually picked up by Surefire because they end with `Test`, yet always verify custom build reports.

This is a **manual retry inside the test harness**, not a test of an automated retry policy. To verify Spring Retry/Resilience4j/broker policies, add tests for attempt counts, backoff, exception classification, and transaction interceptor ordering.

### 9.2. Why Assert **Between** the Two Calls?

If the first attempt's order survived, the second attempt might hit a primary-key error; if the test merely checks the exception without querying the DB, a partial-commit bug slips past. Conversely, wrapping both attempts inside an outer test transaction can create the illusion of proper rollback even when the production service's transaction setup is broken.

## 10. Failure Right at Outbox Write: Tests Need a Contrast Row

R-03 checks failure **after order insert**, when `INSERT INTO order_outbox` collides with an already-used event ID. Dataset:

```text
Given:
  EXISTING_ORDER and outbox E_USED already exist
  NEW_ORDER does not yet exist
  Test EventIdGenerator returns E_USED when creating event for NEW_ORDER

When:
  service.place(command with NEW_ORDER)

Then:
  Outbox unique key rejects E_USED
  customer_orders[NEW_ORDER] = absent (rolled back)
  order_outbox[NEW_ORDER] = empty
  EXISTING_ORDER's outbox row E_USED remains untouched
```

`NEW_ORDER` must have a **different ID** from `EXISTING_ORDER`. If you accidentally reuse the order ID, the order insert FAILS **before** reaching the outbox, so the test never exercises the intended failure point.

This tests atomicity via a **real database constraint**. Note that unique conflicts are typically permanent integrity errors, **not** errors to blindly retry forever. R-03 checks rollback; R-04 in Section 9 checks recovery after a one-time transient fault.

### 10.1. Confirm the Exception Comes from the Intended Constraint

`DataIntegrityViolationException` can include unrelated NOT NULL, FK, or unique errors. Pre-seed a valid `E_USED`, use a distinct order ID, and inspect the root cause/constraint name/SQLState per your database driver when needed. On PostgreSQL, a failing statement puts the active transaction in an aborted state: let the service's transaction roll back before querying the DB in a fresh transaction.

## 11. Retry Policies Must Open a **Fresh** Transaction per Attempt

An architecturally sound configuration:

```text
Retry wrapper / caller
  Attempt 1:
    BEGIN TX
      service.place(command)
    ROLLBACK on retryable error

  Attempt 2:
    BEGIN NEW TX
      service.place(command)
    COMMIT
```

If the retry loop sits **inside a transaction already marked rollback-only**, the next attempt cannot commit either. With Spring AOP, verify the ordering of retry and transaction interceptors under your real configuration; never assume adding `@Retryable` and `@Transactional` to any method always yields the right transaction boundaries.

### 11.1. Testing Retry Policies Differs from Testing Rollback

R-04 in Section 9 only calls the service manually twice to inspect state. To verify an **automated policy**, write dedicated tests for attempt counts, retryable exception types, and scheduling/backoff:

| Policy test | Simulated fault | Expectation |
| --- | --- | --- |
| Single transient fault | Attempt 1 FAILS, attempt 2 PASSES | Two attempts; one final outcome |
| Persistent failure | Attempts 1..`maxAttempts` FAIL | Bounded attempts; clear terminal failure |
| Validation error | Quantity 0 | Single attempt only; no retry |
| Permanent integrity error | Real unique conflict | No futile retries |
| Backoff | Consecutive retryable faults | Verify scheduler/delays per policy; avoid arbitrary sleep |
| Unknown outcome | Connection drops after server might have committed | Idempotency/reconciliation; never mint a new command |

Depending on the project, teams may use Spring Retry, Resilience4j, or messaging retries. Libraries and versions behave differently, so tests must exercise **the actual configured library API** rather than only manual retries as in Section 9.

### 11.2. Inject Clocks/Schedulers Instead of Waiting Real Wall-Clock Time

If a backoff policy waits 500 ms, tests do not have to physically call `Thread.sleep(500)`. Inject a fake scheduler/sleeper or virtual-time test support and assert **attempt counts and delay schedules**. Integration test timeouts must be finite, yet never rely on fixed delays as proof a listener ran.

### 11.3. Retries Cannot Compensate for Missing Idempotency

When a request times out, the client **cannot necessarily tell** whether the server transaction rolled back. If the server committed, blind retries create duplicate effects. A safe retry layer must distinguish **certain rollback** from **unknown commit outcome** and pair with an explicit idempotency contract.

## 12. Retry After COMMIT: Test Data for Command Idempotency

Suppose a client sends:

```text
requestId = K1
orderId   = O1
sku       = SKU-001
quantity  = 2
```

The server commits order `O1` and outbox `E1`, but the response is lost. The client re-sends **the same `K1` and same payload**. When idempotency is supported, the system must return/recover the outcome per contract without creating another order or event.

**Explicit limitation:** `OrderPlacementService` in Section 7 merely stores `request_id`; it **does not yet implement idempotency**. Adding test R-05 without durable deduplication logic will not magically PASS. Never "fix" it by catching every `duplicate key` and returning "success", which masks payload conflicts or incomplete prior transactions.

### 12.1. Model for Persisting Command Outcomes for Replay

A reference schema:

```sql
CREATE TABLE order_requests (
    request_id UUID PRIMARY KEY,
    payload_digest VARCHAR(64) NOT NULL,
    order_id UUID NOT NULL,
    outcome_event_id UUID,
    status VARCHAR(20) NOT NULL
);
```

This model can record `IN_PROGRESS`, `COMPLETED`, outcomes, or error classifications. Projects must design transactions and handle two concurrent requests sharing a key, mid-flight crashes, and key retention windows. This schema is **not** a mandatory migration or complete implementation.

### 12.2. Request Replay Matrix

| Scenario | Request key | Content | Expectation |
| --- | --- | --- | --- |
| First submission | `K1` | `P1` | Creates outcome for `O1` and `E1` |
| Retry after commit | **`K1`** | **`P1`** | Reuses stored outcome; creates no new effect |
| Same key, different payload | **`K1`** | `P2 != P1` | Conflict per policy |
| New command | `K2 != K1` | `P1` or new payload | Handled as a new request if valid |
| Two concurrent callers | Same `K3` | Same `P3` | Unique key/locking prevents two commits |

Passing `requestId` across **two attempts** does not mean idempotency exists. You need a durable unique index/receipt, payload fingerprinting, and logic returning the prior outcome. Using only `orderId` as a primary key may reject duplicate rows, yet fails to fulfill "return the prior outcome on retry" or detect key conflicts.

### 12.3. When Should a New Event ID Be Minted?

- If the prior attempt **rolled back** and no event committed/escaped externally, a fresh transaction may mint a new event ID per design because the successful logical event is occurring for the first time.
- If event `E1` **already committed in the outbox**, relay retries must preserve **`E1` and its payload**, never calling the generator to mint `E2`.
- If command `K1` **already committed successfully**, an idempotent replay must never accidentally produce an extra `OrderPlaced(E2, O1)`.

If a system publishes straight to a broker before DB commit, a DB rollback cannot "unpublish" the broker message. Tests should expose this and drive proper publication/transaction design rather than assuming external side effects roll back automatically.

## 13. Outbox Retries and Event Redelivery Preserve Logical Identity

Once `OrderPlaced(eventId=E1)` commits in the outbox:

1. Relay reads `E1` and sends it to the broker/consumer.
2. Relay may crash before updating `published_at`.
3. On restart, relay reads the same row `E1`.
4. Relay re-sends **`E1`**, never minting a new event ID.
5. Consumer recognizes the duplicate via receipt/processing state.

```mermaid
sequenceDiagram
    participant O as orders transaction
    participant X as Outbox
    participant R as Relay
    participant B as billing consumer
    O->>X: COMMIT OrderPlaced E1 / O1
    R->>X: Read E1
    R->>B: Deliver E1
    B->>B: Receipt + effect COMMIT
    Note over R: Crash before marking delivered
    R->>X: Read E1 again
    R->>B: Redeliver same E1
    B->>B: Receipt exists: no second effect
```

If an application uses **Spring Modulith's Event Publication Registry**, the framework maintains its own metadata and resubmission mechanics. **Do not assume** the registry's internal publication ID matches your business `eventId`; assert strictly against the identity contracts published by your project.

### 13.1. Test Data by Event Retry Goal

| Goal | Given | When | Then |
| --- | --- | --- | --- |
| First relay pass | One pending outbox row `E1` | Relay processes | Emits event `E1` |
| Relay retry | Still one row `E1`, ack lost | Relay runs again | Emitted event still carries `E1` |
| Consumer dedup | No receipt for `E1` yet | Deliver `E1` twice | One receipt, one effect |
| Payload conflict | Already processed `E1` with `P1` | Receive `E1` with payload `P2` | Explicit conflict/quarantine policy |
| Distinct event | `E1 != E2`, may share `orderId` | Deliver both | Never wrongly merged due to matching `orderId` |

A duplicate-event test must pass **the same `eventId` and same semantic payload** across both deliveries. Passing two random event IDs only tests two new events. Conversely, deduping by `orderId` across all event types can wrongly drop `OrderCancelled` after `OrderPlaced` for the same aggregate.

## 14. Consumer Retry: Receipts and Business Effects Must Share One Transaction

The `billing` module receives `orders.OrderPlaced` and records a ledger entry. If it:

1. Commits receipt "`E1` processed".
2. Only then writes the ledger entry and fails.

then the retry sees the existing receipt and **skips the event**, even though the business effect never happened. Writing the ledger entry first and crashing before the receipt risks double-charging on redelivery. When both states reside in the **same database**, standard design places the receipt and effect inside **the same transaction**.

### 14.1. `billing` Schema

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_entries (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    source_event_id UUID NOT NULL UNIQUE
);
```

These tables are owned by `billing`. `orders` never writes straight into `billing.internal`. `order_id` is an identity value from the `OrderPlaced` contract, requiring no import of `orders`'s internal JPA entities or repositories. The composite primary key `(consumer_name, event_id)` also lets multiple consumers track separate receipts for the same event.

### 14.2. Illustrative Consumer Transaction

`src/main/java/com/example/shop/billing/BillingOrderListener.java`:

```java
package com.example.shop.billing;

import java.sql.Timestamp;
import java.time.Clock;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.example.shop.orders.OrderPlaced;

@Service
public class BillingOrderListener {

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public BillingOrderListener(JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public void handle(OrderPlaced event) {
        if (event == null || event.eventId() == null
                || event.orderId() == null || event.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid OrderPlaced");
        }

        int claimed = jdbc.update(
            "INSERT INTO processed_events "
                + "(consumer_name, event_id, processed_at) VALUES (?, ?, ?) "
                + "ON CONFLICT (consumer_name, event_id) DO NOTHING",
            "billing", event.eventId(), Timestamp.from(clock.instant())
        );

        if (claimed == 0) {
            return; // Same event has already committed its receipt.
        }

        jdbc.update(
            "INSERT INTO billing_entries "
                + "(id, order_id, source_event_id) VALUES (?, ?, ?)",
            UUID.randomUUID(), event.orderId(), event.eventId()
        );
    }
}
```

**Conditions:** `processed_events` and `billing_entries` share the same database/transaction manager; calls to `handle` go through the Spring-managed proxy. PostgreSQL `ON CONFLICT` and the unique key handle concurrent receipt claims. If the entry insert throws an unchecked exception after the receipt insert, **both must roll back**. Never commit the receipt ahead of the business effect when atomicity is the goal.

**Limitations of the example:**

- `handle` is just a service method; wiring it to `@ApplicationModuleListener`/a broker listener is a separate step.
- Does not yet check altered payloads sharing the same `eventId`. Add payload digests/versions and conflict policy if required by contract.
- If the side effect is an external HTTP payment gateway call outside the DB, a DB transaction does not make the remote call atomic. You need a gateway idempotency key, saga/outbox, or another durable mechanism.
- `UUID.randomUUID()` for `billing_entries.id` works here because duplicates are blocked before insert; tests should query counts by `source_event_id`.

### 14.3. A Redelivery Test Must Check Both Receipt and Effect

```text
Given:
  processed_events[billing,E1] = absent
  billing_entries[source_event_id=E1] = absent

When:
  listener.handle(E1)
  listener.handle(E1) again with the SAME payload

Then:
  COUNT(processed_events for billing,E1) = 1
  COUNT(billing_entries for E1) = 1
```

This test never changes the event ID on the second call. If two new events carry distinct IDs yet share `orderId`, whether two effects are acceptable depends on the **business contract**, not event-level dedup alone.

### 14.4. Redelivery Integration Test Through Spring Transactions

Assume the Boot context configures JDBC, migrations, and beans for the started application modules. A `@TestConfiguration` supplies `inventory`'s `StockQuery` API and a fixed `Clock` if the test environment lacks matching collaborators.

```java
package com.example.shop.billing;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import com.example.shop.inventory.StockQuery;
import com.example.shop.orders.OrderPlaced;

@SpringBootTest
@Import(BillingRedeliveryIntegrationTest.TestCollaborators.class)
class BillingRedeliveryIntegrationTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class TestCollaborators {
        @Bean
        @Primary
        StockQuery availableStock() {
            return (sku, quantity) -> true;
        }

        @Bean
        @Primary
        Clock fixedClock() {
            return Clock.fixed(
                Instant.parse("2026-01-01T09:00:00Z"),
                ZoneOffset.UTC);
        }
    }

    @Autowired BillingOrderListener listener;
    @Autowired JdbcTemplate jdbc;

    @Test
    void redeliveryOfSameEventCreatesOnlyOneBillingEntry() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        OrderPlaced event = new OrderPlaced(
            eventId, orderId, requestId, "SKU-001", 2,
            Instant.parse("2026-01-01T09:00:00Z"));

        try {
            listener.handle(event);
            listener.handle(event); // Same logical event ID and payload.

            Integer receipts = jdbc.queryForObject(
                "SELECT COUNT(*) FROM processed_events "
                    + "WHERE consumer_name = ? AND event_id = ?",
                Integer.class, "billing", eventId);
            Integer effects = jdbc.queryForObject(
                "SELECT COUNT(*) FROM billing_entries "
                    + "WHERE source_event_id = ?",
                Integer.class, eventId);

            assertEquals(1, receipts);
            assertEquals(1, effects);
        } finally {
            jdbc.update(
                "DELETE FROM billing_entries WHERE source_event_id = ?",
                eventId);
            jdbc.update(
                "DELETE FROM processed_events "
                    + "WHERE consumer_name = ? AND event_id = ?",
                "billing", eventId);
        }
    }
}
```

Here **do not place `@Transactional` on the test method**, so each `listener.handle(...)` runs in its own service transaction. This test only checks **invoking the consumer twice**; it does not yet prove broker delivery/acks or retry schedulers. Adjust context setup for real package scanning, bean replacement, or multi-`DataSource` architectures before running.

## 15. When a Listener FAILS Mid-Way, the Receipt Must Roll Back Too

R-08 needs a fault **after receipt insert, before business-effect commit**. Use an entry-writing port with fault injection or a specific database constraint during the `billing_entries` insert:

```text
Given:
  receipt E8 absent
  billing entry E8 absent
  A fault is configured to trigger when writing the billing entry

When:
  listener.handle(E8) -> exception

Then:
  processed_events[billing,E8] = absent
  billing_entries[E8] = absent

When:
  Clear the fault and redeliver the EXACT SAME event E8

Then:
  receipt E8 = 1
  billing entry E8 = 1
```

If a test checks only "listener throws an exception", it misses the bug where **the receipt committed without the effect**. Data must allow querying both tables after rollback. Inject the fault right at the second write rather than letting upfront validation reject the event at method entry.

### 15.1. Testing Contention Between Two Consumer Instances

When two transactions race to claim event `E9`:

```text
TX A: INSERT receipt (billing, E9)
TX B: INSERT receipt (billing, E9)

DB unique constraint and isolation:
  Only one transaction claims E9 anew and commits the effect.

Expected:
  1 receipt + 1 billing entry for E9.
```

Two sequential calls against a local `HashSet` prove nothing about race safety. To test concurrency, use a real DB/transactions, synchronized coordination across two workers, and a finite timeout. Across multiple consumer instances, in-memory receipts in one instance cannot substitute for durable storage.

## 16. `@ApplicationModuleTest`: Verifies Publication, Not Commit

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify event contracts published inside a module. This tool excels at checking identity/payloads, yet **is not enough** to conclude orders/outbox committed or asynchronous listeners finished.

### 16.1. Illustrative Event Emitter in `orders`

```java
package com.example.shop.orders;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
public class OrderEventEmitter {

    private final ApplicationEventPublisher events;

    public OrderEventEmitter(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void emit(OrderPlaced event) {
        events.publishEvent(event);
    }
}
```

This adapter does not replace a real outbox relay or provide transactions/retries. It merely illustrates a production component publishing events via Spring.

### 16.2. Observing Real Events with `PublishedEvents`

`src/test/java/com/example/shop/orders/OrderEventModuleTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventModuleTest {

    @Autowired OrderEventEmitter emitter;

    @Test
    void publishesEventWithOriginalIdentity(PublishedEvents published) {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID requestId = UUID.randomUUID();
        Instant at = Instant.parse("2026-01-01T09:00:00Z");
        OrderPlaced event = new OrderPlaced(
            eventId, orderId, requestId, "SKU-001", 2, at);

        emitter.emit(event);

        assertThat(published.ofType(OrderPlaced.class))
            .anySatisfy(observed -> {
                assertThat(observed.eventId()).isEqualTo(eventId);
                assertThat(observed.orderId()).isEqualTo(orderId);
                assertThat(observed.requestId()).isEqualTo(requestId);
                assertThat(observed.occurredAt()).isEqualTo(at);
            });
    }
}
```

The test invokes a real component instead of merely instantiating an `OrderPlaced` and checking getters. `anySatisfy` proves **at least one matching event**, not exactly one; add a count check when the contract requires it. Module tests require a valid Spring context and test collaborators (DB/`StockQuery` if other services need them); never assume the annotation alone suffices to boot an arbitrary app.

### 16.3. `AFTER_COMMIT` Listeners and Rollback: Three Distinct Outcomes

With `@TransactionalEventListener(phase = AFTER_COMMIT)` or Spring Modulith `@ApplicationModuleListener` per matching semantics/configuration:

1. An event may have been **published to Spring's `ApplicationEventPublisher`** during the transaction.
2. The source transaction **rolled back**, so the after-commit callback **never** ran.
3. Zero consumer side effects **committed**.

Never assert "no event was published" solely because the transaction rolled back if synchronous listeners observe pre-commit publications. Verify **the right property at the right boundary**:

| Test | What it proves | What it does NOT prove |
| --- | --- | --- |
| `PublishedEvents` module test | Event published via Spring; right ID/payload | Order/outbox committed; listener processed |
| DB rollback integration test | Zero committed orders/outbox after failure | No synchronous callback ever ran |
| `AFTER_COMMIT` listener test | Callback runs only per transaction phase | All external brokers/consumers are exactly-once |
| Consumer redelivery integration test | DB receipts/side effects do not duplicate | Network never delivers duplicates |

If a test runs inside a framework-managed transaction that rolls back at test end, after-commit listeners may never fire. When testing after-commit behavior, let the test harness commit explicitly and observe side effects by ID with a timeout.

## 17. Isolation Between Rollback/Retry Scenarios

Multi-attempt tests leak state across scenarios more easily than happy-path tests:

### 17.1. Stable IDs **Within a Scenario**, Distinct **Between Scenarios**

```java
import java.util.UUID;

UUID orderId = UUID.randomUUID();
UUID requestId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
// Reuse these variables across Given, When, Then, and contracted retries.
```

`UUID.randomUUID()` reduces collisions in shared DBs, yet never replaces cleanup. For duplicate-command tests, intentionally keep `requestId` across attempts; for redelivery tests, intentionally keep `eventId`. Never regenerate an ID in the assertion phase, or it will no longer match the created records.

### 17.2. Scoped Cleanup by Table/ID in Foreign-Key Order

```sql
DELETE FROM order_outbox WHERE order_id = :scenario_order_id;
DELETE FROM customer_orders WHERE id = :scenario_order_id;
```

This is illustrative bind-placeholder SQL: the test runner/JDBC must supply matching parameters. Never wipe whole tables on a shared database. For `billing`, cleanup of receipts and billing entries must filter by the scenario's `eventId`/consumer name. If a transaction aborted, roll back fully before running cleanup on a healthy connection/transaction.

### 17.3. `@Transactional` on Test Methods Is Not Magic

A `@Transactional` Spring test usually rolls back at method end, which is convenient for repository tests. However:

- It can wrap **both attempts** inside one outer transaction, hiding production transaction boundaries.
- `REQUIRES_NEW` code commits independently.
- Async listeners on other threads do not join the test transaction.
- Brokers, HTTP, Redis, and filesystems do not roll back with DB transactions.
- After-commit tests need real commits rather than default rollback.

When using `TestTransaction`/`TransactionTemplate`, mark explicitly where each transaction begins and ends. Never reflexively annotate every integration test with `@Transactional`.

### 17.4. Testcontainers Supplies a DB, Not Automatic Data Cleanup

Even if the whole suite shares one Testcontainers PostgreSQL instance to save time, database state remains mutable. Use unique IDs, scoped rollback/cleanup, or isolated schemas/containers for parallel runs. When testing locking, constraints, and transaction semantics, match the production DB engine rather than assuming H2 behaves identically to PostgreSQL.

### 17.5. Deterministic Async Completion and Backoff

Never use `Thread.sleep(100)` to "ensure" a listener finished. Wait on an observable condition keyed by `eventId` or `orderId` with a finite timeout (bounded polling or a utility like Awaitility if available). For retry policy tests, inject fake schedulers/clocks so assertions never depend on CI CPU load.

## 18. CI Quality Gate: Guarding Both Structural and Runtime Guarantees

### 18.1. Architectural Verification Independent of DB Seeds

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void moduleBoundariesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks static dependencies/module APIs recognized by Spring Modulith: `orders` does not import `inventory.internal` against policy; `billing` uses the `orders.OrderPlaced` contract instead of `orders`'s internal repository. **No seeded orders, outbox rows, or receipts are needed** for the architectural test.

Conversely, `verify()` PASSING **does not prove rollback, retry, or consumer idempotency**. Those guarantees require unit/module/event/database/integration tests.

### 18.2. Two Quality Safeguards

```mermaid
flowchart TD
    PR["Pull request"] --> C["Compile code and tests"]
    C --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"FAIL"| RED["CI FAIL"]
    ARCH --> U["Unit: identity, invalid data, retry policy"]
    U --> TX["DB: rollback + retry after rollback"]
    TX --> MOD["@ApplicationModuleTest: event contract"]
    MOD --> REPLAY["Consumer duplicate/redelivery"]
    REPLAY --> INT["Integration: after-commit, concurrency, broker"]
    INT --> GREEN["Required checks PASS"]
    U -->|"FAIL"| RED
    TX -->|"FAIL"| RED
    MOD -->|"FAIL"| RED
    REPLAY -->|"FAIL"| RED
    INT -->|"FAIL"| RED
```

### 18.3. Maven and Gradle Commands

With Maven Wrapper configured for Surefire/JUnit Jupiter:

```bash
# Confirm structural test is discovered and executed.
./mvnw -B -Dtest=ModuleArchitectureTest test

# Run test suite per configured lifecycle.
./mvnw -B verify
```

With Gradle Wrapper where `test` uses `useJUnitPlatform()`:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

These are **two build-tool options**. Maven `verify` runs `*IT` tests only when Failsafe/matching lifecycles are configured; Gradle `check` runs custom `integrationTest` tasks only when wired into the task graph. Multi-module builds must target the subprojects containing the tests.

### 18.4. Read Reports Instead of Only `BUILD SUCCESS`

Confirm:

- `ModuleArchitectureTest` actually executed and detected the right modules.
- `RollbackRetryIntegrationTest` ran against a DB with a transaction manager; post-rollback assertions were not skipped.
- `OrderEventModuleTest` ran and observed real published events.
- `BillingRedeliveryIntegrationTest` or equivalent tests belong to a required build task.
- Tests exist for attempt exhaustion, non-retryable failures, and idempotent replay when supported by production.
- No `-DskipTests`, `-x test`, `ignoreFailures`, `continue-on-error: true`, or shell commands swallowing exit codes.
- Required checks in branch protection/rulesets reflect failures and block merges.

A green build without fault injection or proper test discovery cannot prove rollback/retry branches were verified.

## 19. Anti-Patterns and Diagnosis

| Symptom | Mistake | Remedy |
| --- | --- | --- |
| Service throws yet order remains in DB | Bypassed transactional proxy or writes on separate transactions | Inspect proxy, `DataSource`, transaction manager |
| Rollback test asserts only the exception | Misses partial commits | Query each table by scenario ID after rollback |
| Test wraps both attempts inside one outer transaction | Second attempt never opens a fresh transaction | Separate boundaries; avoid default `@Transactional` on the test |
| Duplicate error occurs during order insert | Two order IDs collide before reaching outbox | Use a fresh order ID; collide strictly on event ID |
| Permanent unique conflict retried repeatedly | Misclassified exception | Exclude permanent errors from retries |
| Post-commit command retry emits a new event | Missing durable idempotency key | Persist/reuse outcome and payload fingerprint |
| "Duplicate" test uses two distinct event IDs | Not actually redelivery | Reuse exact `eventId` and payload across deliveries |
| Receipt exists while effect is missing | Receipt committed early | Make receipt + effect atomic |
| Dedup uses only a `HashSet` | Not durable / unsafe across instances | DB unique receipt + transaction |
| Listener has not run when asserting | Uncommitted or async execution | Test after-commit and wait by ID |
| `PublishedEvents` sees event during rollback test | Conflates publication with commit | Separate publisher/DB/after-commit assertions |
| Tests pass on H2 so PostgreSQL assumed identical | Different SQL/locking semantics | Use a compatible DB engine |
| Cleanup deletes all outbox rows | Interferes with other scenarios | Delete exact IDs in FK order |
| Retry tests rely on `Thread.sleep` | Flaky | Deterministic fault injection + scheduler/clock |
| CI runs only architectural tests | Misses runtime bugs | Wire rollback/replay/integration tests into required gates |

### 19.1. Triage Workflow

1. Confirm the JUnit/test task actually ran.
2. Record scenario ID, `orderId`, `requestId`, `eventId`, attempt number, and fault point.
3. Check whether failure happened **before or after** order insert, outbox insert, commit, consumer receipt, or broker ack.
4. Query rows **by scenario ID**, never counting shared tables globally.
5. Verify actual rollback rather than inferring from exception types alone.
6. Verify retries preserve exact identities without duplicating effects.
7. Check async completion, DB locks, concurrent attempts, and cleanup.
8. Fix at the right layer, then re-run relevant tests and the full CI suite.

## 20. Hands-On Exercise: Rollback and Retry Test-Data Suite

**Context:** `ShopApplication` with `orders`, `inventory`, and `billing`; `orders` persists order/outbox in one transaction; `billing` dedups via receipts in the same transaction as ledger entries.

### Part A — Before/After Design

1. Create identifiers for order, request, and event, marking which IDs persist across retries.
2. Write `Given–When–Then` for R-02, R-03, R-04, R-05, R-07, and R-08.
3. Map initial states for `customer_orders`, `order_outbox`, `processed_events`, and `billing_entries`.
4. Define a single primary fault point and the state to assert **right after rollback**.
5. Distinguish uncommitted events from events persisted in the outbox awaiting relay.

### Part B — Atomic Rollback in `orders`

1. Use migrations to create `customer_orders` and `order_outbox` on a real test DB.
2. Implement `@Transactional` `OrderPlacementService.place(...)` with both writes in one transaction.
3. Inject `FailOnceEventIds` so the first attempt throws after inserting the order.
4. Assert **0 orders, 0 outbox rows** after the error.
5. Re-invoke via the Spring proxy and assert **1 order, 1 outbox row** after commit.
6. Trigger an outbox event-ID collision using two distinct order IDs; assert rollback and exact constraint.

### Part C — Post-Commit Retry and Request Keys

1. Build a "response lost after success" scenario with identical `requestId` and payload across two calls.
2. Define the idempotency contract and durable state to store.
3. Add a receipt/unique key and payload fingerprint if the service lacks them.
4. Assert no second order/event is created.
5. Reuse the key with a modified payload and assert conflict instead of a fake success.

### Part D — Consumer Redelivery

1. Build `OrderPlaced(E1, O1)` with fixed ID/payload within one scenario.
2. Invoke `BillingOrderListener.handle(E1)` twice through the Spring proxy.
3. Assert one receipt and one billing entry for `E1`.
4. Inject a fault during the billing write after inserting the receipt; assert both receipt and effect roll back.
5. Retry the exact same `E1` and assert a single effect.
6. For multi-instance deployments, add a concurrency test with two transactions racing on `E1`.

### Part E — Spring Modulith and CI

1. Use `@ApplicationModuleTest`/`PublishedEvents` to verify `eventId`, `orderId`, and `requestId` on really published events.
2. Separate integration tests verifying after-commit listeners and committed side effects.
3. Run `ApplicationModules.of(ShopApplication.class).verify()` and confirm `orders` never imports `inventory.internal`.
4. Introduce a cross-boundary production dependency on a test branch; confirm CI FAILS, then fix via public APIs.
5. Run full unit/module/event/DB/integration suites; inspect reports and required checks.

### Acceptance Checklist

- [ ] Every scenario specifies retry type, transaction owner, initial state, and fault point.
- [ ] Assertions check **before attempt, after rollback, and after commit/retry**.
- [ ] Order and outbox share one transaction when atomicity is required.
- [ ] Tests invoke Spring-managed proxies with no outer test transaction masking results.
- [ ] Fault injection is deterministic with isolated lifecycle.
- [ ] Certain rollbacks are strictly distinguished from unknown commit outcomes.
- [ ] Post-commit command retries are protected by durable idempotency when required by contract.
- [ ] Event redelivery preserves original `eventId` and payload.
- [ ] Receipt + business effect share one transaction in the same DB.
- [ ] DB uniqueness, concurrent claims, and retry exhaustion have dedicated tests.
- [ ] `PublishedEvents` is never used as proof of DB commit.
- [ ] Cleanup deletes only scenario-owned IDs without breaking parallel tests.
- [ ] Both `ApplicationModules.verify()` and runtime suites run on CI with non-zero exit codes on failure.

## 21. Self-Check Questions

1. Why does merely asserting an exception fail to prove a transaction rolled back?
2. Which data lets you distinguish a failure at the outbox insert from a failure at the order insert?
3. Why does a retry after guaranteed rollback differ fundamentally from a retry after a lost client response?
4. Why must R-04 query orders and outbox **between the two attempts**?
5. If a service is instantiated via `new`, does `@Transactional` take effect automatically?
6. Why is placing a retry loop inside a transaction already marked rollback-only dangerous?
7. Is having a `requestId` field enough to prevent duplicate commands? What else is needed?
8. Why must an outbox relay preserve the original `eventId` on redelivery?
9. If a receipt commits ahead of the billing entry, how can a retry silently lose the effect?
10. Why is a unique receipt key on `(consumer_name, event_id)` vital across multiple instances?
11. What does `PublishedEvents` prove, and what requires database/listener integration tests?
12. How can `@Transactional` on a test method mask a service's real rollback behavior?
13. When does a scenario require two concurrent transactions rather than just two rows?
14. Why does `ApplicationModules.verify()` PASSING not prove retry/idempotency logic is right?
15. CI reports success while integration tests are absent from the report: what must you check?

**Key Takeaway:** Test data for **rollback** must prove zero partial state survives failure; test data for **retry** must distinguish uncommitted attempts, already-committed commands, and event redeliveries. Preserve exact IDs per logical request/event, inject faults deterministically, verify committed counts of orders/outbox/receipts/effects, and isolate each scenario. With Spring Modulith, use `@ApplicationModuleTest` for event contracts, DB/integration tests for transactions/retries, and `ApplicationModules.verify()` alongside CI quality gates for both architectural boundaries and runtime behavior.
