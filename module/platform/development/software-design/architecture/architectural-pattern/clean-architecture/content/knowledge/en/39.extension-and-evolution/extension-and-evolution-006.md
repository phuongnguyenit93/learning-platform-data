# Evaluating Service Extraction via Deployment Requirements and Data Consistency

Extracting a module into an independent service is a decision about operations and data ownership, not merely moving code into another process. A separate service can be deployed, scaled, secured, and fault-isolated independently; in exchange, network communication introduces latency, timeouts, partial failures, contract versioning, and eventual consistency. In Clean Architecture, use cases still depend on application-owned ports; network communication and storage mechanisms live on the outside.

Extract only when deployment or ownership benefits outweigh distributed system costs. If parts still need to change together and frequently update data atomically, a modular monolith may be the better choice. Clear module boundaries are a valuable prerequisite before deciding service boundaries.

## 1. Evaluate independent deployment needs

A separate service typically has concrete practical drivers such as:

- **Different release cadences:** the owning team needs to release frequently without waiting for the whole application.
- **Different scaling needs:** one capability has markedly different load or resource characteristics.
- **Distinct operational requirements:** requires different SLOs, maintenance windows, resilience, or availability levels.
- **Security or compliance boundaries:** data and access permissions must be isolated.
- **Clear ownership:** one team is accountable end-to-end from API and data to on-call operations.

Do not split simply because a package is large, to adopt new technology, or because microservices are popular. An independent service requires build/deploy pipelines, configuration, secrets, observability, alerting, incident handling, contract management, and on-call capacity. If the team is not ready to sustain those parts, the costs can exceed the benefits.

| Question | Evidence needed before splitting |
| --- | --- |
| Does it need independent releases? | Release frequency, coordination wait time, and blast radius of full-system releases |
| Does it need independent scaling? | Load metrics, CPU, memory, throughput, and latency per capability |
| Does it need fault isolation? | Past incidents, blast radius, and separate SLOs |
| Who owns the service? | Team accountable for APIs, data, security, and on-call |
| Can it be operated reliably? | CI/CD, dashboards, alerts, tracing, backup, restore, and runbooks |

## 2. Evaluate data consistency requirements

Before splitting processes, identify which invariants must be protected and which data must change together. If an operation must update two tables in the same database and succeed or roll back together, placing them in two services eliminates that local transaction.

Distinguish three types of requirements:

| Consistency model | Characteristics | Typical approach |
| --- | --- | --- |
| Atomic within one boundary | Multiple changes must commit or roll back together | A local transaction inside the data-owning service |
| Eventual consistency | Services update independently; intermediate states are acceptable | Events, outbox, retries, idempotent consumers |
| Multi-step workflow with compensation | A later step may fail after an earlier step has committed | Saga/process manager and compensating actions |

Do not assume distributed transactions by default. Two-phase commit may fit specific systems and platforms, but it increases operational coupling and is often unavailable across independent services. For many systems, local transactions combined with outbox and sagas are easier to control.

Ask whether the business accepts intermediate states. For instance, an order might stay in `PENDING_STOCK` for a few seconds while the warehouse confirms stock reservation. If the business requires customers to see a confirmed order only after stock is reserved, the API can return a processing status and provide status polling; never pretend two databases updated atomically.

## 3. Example: should Inventory be split out from Ordering?

Suppose the current system has `Ordering` and `Inventory` modules in the same application and database. Placing an order currently runs in one transaction: write the order, deduct stock, and confirm the order. The warehouse team wants to release stock allocation algorithms independently and experiences sharp seasonal traffic spikes, while the ordering team has a different release cadence.

This is evidence supporting considering a split. However, after splitting, you can no longer rely on a single SQL transaction to create the order and reserve stock. The business flow must be redesigned:

```mermaid
sequenceDiagram
    participant O as Ordering Service
    participant OD as Order DB + Outbox
    participant B as Message Broker
    participant I as Inventory Service
    participant ID as Inventory DB + Outbox
    O->>OD: Save Order(PENDING_STOCK) + StockReservationRequested
    OD-->>B: Outbox relay publishes event
    B->>I: StockReservationRequested
    I->>ID: Reserve stock + save result + Outbox
    ID-->>B: Publish StockReserved / StockRejected
    B->>O: Reservation result
    O->>OD: Transition Order to CONFIRMED / REJECTED
```

Ordering owns orders; Inventory owns stock counts and reservations. Ordering does not directly update inventory tables. Inventory does not mutate internal order state. Events are integration contracts, not entities belonging to the publishing service.

This flow can temporarily show `PENDING_STOCK`. If Inventory rejects, Ordering transitions the order to `REJECTED`. If reservation succeeds but payment later fails, Ordering sends a request to release the reservation; Inventory processes release commands idempotently. Compensating actions are separate business operations, not cross-service database rollbacks.

## 4. Preserve Clean Architecture boundaries inside each service

Inside Ordering, the use case depends on ports to persist the order and emit the reservation request:

```java
import java.util.List;
import java.util.UUID;

record OrderId(String value) {}
record OrderLine(String sku, int quantity) {}
record PlaceOrderCommand(String customerId, List<OrderLine> lines) {
    PlaceOrderCommand { lines = lines == null ? List.of() : List.copyOf(lines); }
}
enum OrderStatus { PENDING_STOCK, CONFIRMED, REJECTED }
record StockReservationRequested(
    String eventId, String reservationId, String orderId, List<OrderLine> lines
) {
    StockReservationRequested { lines = List.copyOf(lines); }
}

interface OrderRepository {
    void save(Order order);
}

interface Outbox {
    void append(StockReservationRequested event);
}

interface TransactionBoundary {
    void run(Runnable work);
}

final class Order {
    private final OrderId id;
    private final String customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(OrderId id, String customerId, List<OrderLine> lines) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.PENDING_STOCK;
    }

    static Order pending(String customerId, List<OrderLine> lines) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Missing customer");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain line items");
        }
        for (var line : lines) {
            if (line == null || line.sku() == null || line.sku().isBlank()
                    || line.quantity() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }
        return new Order(new OrderId(UUID.randomUUID().toString()), customerId, lines);
    }

    OrderId id() { return id; }
    String customerId() { return customerId; }
    List<OrderLine> lines() { return lines; }
    OrderStatus status() { return status; }

    void stockReserved() {
        requirePendingStock();
        status = OrderStatus.CONFIRMED;
    }

    void stockRejected() {
        requirePendingStock();
        status = OrderStatus.REJECTED;
    }

    private void requirePendingStock() {
        if (status != OrderStatus.PENDING_STOCK) {
            throw new IllegalStateException("Order is no longer awaiting stock reservation");
        }
    }
}

final class PlaceOrderService {
    private final TransactionBoundary transaction;
    private final OrderRepository orders;
    private final Outbox outbox;

    PlaceOrderService(TransactionBoundary transaction, OrderRepository orders, Outbox outbox) {
        this.transaction = transaction;
        this.orders = orders;
        this.outbox = outbox;
    }

    OrderId execute(PlaceOrderCommand command) {
        Order order = Order.pending(command.customerId(), command.lines());
        String reservationId = "reservation-" + order.id().value();
        String eventId = UUID.randomUUID().toString();

        transaction.run(() -> {
            orders.save(order);
            outbox.append(new StockReservationRequested(
                eventId, reservationId, order.id().value(), order.lines()
            ));
        });
        return order.id();
    }
}
```

`OrderRepository`, `Outbox`, and `TransactionBoundary` are application ports. The database adapter implements the repository and outbox within the same local transaction; a relay reads the outbox after commit and publishes the message. `PlaceOrderService` does not depend on Kafka, RabbitMQ, JDBC, or frameworks. Inbound adapters can be REST controllers or message consumers.

In Inventory, the consumer receives the event, uses `reservationId` as an idempotency key, and writes the reservation and outcome to its outbox in a single local transaction. The broker may deliver messages more than once; the consumer must recognize an already-processed `eventId` and avoid deducting stock again. Ordering must also handle `StockReserved` or `StockRejected` idempotently before updating the order.

## 5. Testing use cases and idempotency

Ordering unit tests verify that the order and event are created within the same transaction boundary. The fakes below test the contract without a broker or database:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    static class FakeOrders implements OrderRepository {
        final List<Order> saved = new ArrayList<>();
        public void save(Order order) { saved.add(order); }
    }

    static class FakeOutbox implements Outbox {
        final List<StockReservationRequested> events = new ArrayList<>();
        public void append(StockReservationRequested event) { events.add(event); }
    }

    @Test
    void creates_pending_order_and_reservation_event() {
        var orders = new FakeOrders();
        var outbox = new FakeOutbox();
        var useCase = new PlaceOrderService(Runnable::run, orders, outbox);

        var id = useCase.execute(new PlaceOrderCommand(
            "customer-1", List.of(new OrderLine("SKU-1", 2))
        ));

        assertEquals(1, orders.saved.size());
        assertEquals(OrderStatus.PENDING_STOCK, orders.saved.get(0).status());
        assertEquals(id, orders.saved.get(0).id());
        assertEquals("customer-1", orders.saved.get(0).customerId());
        assertEquals(1, outbox.events.size());
        assertEquals(id.value(), outbox.events.get(0).orderId());
        assertEquals("SKU-1", outbox.events.get(0).lines().get(0).sku());
    }

    @Test
    void rejects_empty_order_before_persisting_or_publishing() {
        var orders = new FakeOrders();
        var outbox = new FakeOutbox();
        var useCase = new PlaceOrderService(Runnable::run, orders, outbox);

        assertThrows(IllegalArgumentException.class, () -> useCase.execute(
            new PlaceOrderCommand("customer-1", List.of())
        ));

        assertTrue(orders.saved.isEmpty());
        assertTrue(outbox.events.isEmpty());
    }
}
```

In real tests, a fake transaction should record that `orders.save` and `outbox.append` occurred inside the same callback; integration tests must confirm both roll back if writing to the outbox fails. Do not use `Runnable::run` to prove database atomicity; it only lets unit tests execute the callback synchronously.

An Inventory consumer can enforce idempotency like this:

```java
import java.util.List;

interface ProcessedEvents {
    boolean contains(String eventId);
    void mark(String eventId);
}

interface Inventory {
    boolean reserve(String reservationId, List<OrderLine> lines);
}

record StockReservationResult(
    String eventId, String reservationId, String orderId, boolean reserved
) {}

interface InventoryOutbox {
    void append(StockReservationResult result);
}

final class ReserveStockHandler {
    private final TransactionBoundary transaction;
    private final ProcessedEvents processed;
    private final Inventory inventory;
    private final InventoryOutbox outbox;

    ReserveStockHandler(TransactionBoundary transaction, ProcessedEvents processed,
                        Inventory inventory, InventoryOutbox outbox) {
        this.transaction = transaction;
        this.processed = processed;
        this.inventory = inventory;
        this.outbox = outbox;
    }

    void handle(StockReservationRequested event) {
        transaction.run(() -> {
            if (processed.contains(event.eventId())) return;
            boolean reserved = inventory.reserve(event.reservationId(), event.lines());
            outbox.append(new StockReservationResult(
                event.eventId(), event.reservationId(), event.orderId(), reserved
            ));
            processed.mark(event.eventId());
        });
    }
}
```

`ProcessedEvents.mark` and stock changes must commit in the same transaction inside Inventory. `reservationId` also needs a unique constraint to guard against two consumers processing the same reservation concurrently. If inventory lives in an external system, the adapter must use that system's idempotency key and have a reconciliation mechanism.

Test that receiving the same event twice performs the reservation only once:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.HashSet;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ReserveStockHandlerTest {
    static class FakeProcessedEvents implements ProcessedEvents {
        final Set<String> ids = new HashSet<>();
        public boolean contains(String eventId) { return ids.contains(eventId); }
        public void mark(String eventId) { ids.add(eventId); }
    }

    static class FakeInventory implements Inventory {
        int reservations;
        public boolean reserve(String reservationId, List<OrderLine> lines) {
            reservations++;
            return true;
        }
    }

    static class FakeInventoryOutbox implements InventoryOutbox {
        final List<StockReservationResult> results = new ArrayList<>();
        public void append(StockReservationResult result) { results.add(result); }
    }

    @Test
    void duplicate_delivery_does_not_reserve_stock_twice() {
        var processed = new FakeProcessedEvents();
        var inventory = new FakeInventory();
        var outbox = new FakeInventoryOutbox();
        var handler = new ReserveStockHandler(Runnable::run, processed, inventory, outbox);
        var event = new StockReservationRequested(
            "event-1", "reservation-1", "order-1", List.of(new OrderLine("SKU-1", 2))
        );

        handler.handle(event);
        handler.handle(event);

        assertEquals(1, inventory.reservations);
        assertEquals(Set.of("event-1"), processed.ids);
        assertEquals(1, outbox.results.size());
        assertEquals("order-1", outbox.results.get(0).orderId());
    }
}
```

This is a unit test for the deduplication branch. Integration tests must still verify that storing the processed event and updating stock truly occur in the same transaction, along with a unique constraint protecting against two consumers running concurrently.

## 6. Decision matrix: keep a modular monolith or extract a service

| Actual condition | Preferred option |
| --- | --- |
| Capabilities release together, share similar load, and frequently require atomic transactions | Modular monolith with clear module boundaries |
| One capability needs independent scaling or release, with its own owner and pipeline | Consider an independent service |
| Two parts share multiple tables and frequently update the same invariant | Keep within the same data boundary; do not split the service yet |
| Business accepts pending states and eventual consistency handling | Can split via events/outbox |
| Missing tracing, alerting, retries, backup/restore, and on-call | Strengthen operations before splitting |
| Only reason is a large codebase or package | Refactor modules first, re-measure, then decide |

A service extraction decision should rest on quantitative evidence: release independence, resource utilization, integration latency, error rates, and coordination overhead. Also quantify whether the new latency is acceptable and how long intermediate states are tolerable to the business.

## 7. Safe extraction roadmap

1. **Clarify ownership:** identify the module owning the data, invariants, APIs, and events; eliminate direct access to other modules' tables.
2. **Stabilize contracts:** create versioned ports/APIs or event schemas; add contract tests for consumers and providers.
3. **Split within the same application:** implement dedicated boundaries and adapters while still in the same process; verify flows and transactions.
4. **Add outbox/inbox:** guarantee events are recorded in the same local transaction, consumers deduplicate, and retries are handled.
5. **Deploy the new process:** move the module's adapters into a separate service; manage secrets, network policies, health checks, and pipelines.
6. **Shift traffic under control:** use feature flags or route by request group; avoid dual-writing in two places without a designed synchronization mechanism.
7. **Observe and reconcile:** monitor stuck pending states, message lag, duplicates, consumer errors, latency, and data drift.
8. **Remove old paths:** drop old access paths or tables only when no consumers remain and data has been reconciled.

Do not route a write flow to the new service and automatically fall back to the legacy implementation after a timeout: the new service may have committed even though the response was lost. Use idempotency keys, status queries, and reconciliation processes to determine the outcome. If compensation is needed, model it as a retryable business command.

## 8. Pre-extraction checklist

- Independent deployment need is proven by load, release, security, or operational data.
- One team owns the entire service and has on-call operational capacity.
- The service owns its own data; no direct writes to another service's database.
- Invariants and consistency requirements are classified: local atomicity, eventual consistency, or saga.
- APIs/events have versioning, timeouts, retries, idempotency, and error-handling rules.
- Outbox/inbox, deduplication, and reconciliation are tested.
- Tracing, metrics, logs, alerts, backup/restore, and runbooks are in place.
- There is a plan to shift traffic, halt expansion, and recover if drift is detected.

Extracting a service adds value when deployment autonomy and data ownership truly need to be independent. Establish clear module boundaries in Clean Architecture first, then introduce network communication only where the business accepts eventual consistency and the team can operate another service. Basing decisions on deployment needs alongside data invariants avoids premature distribution and reduces coordination costs later.
